"""Draw and optically print the film title and credits."""
from __future__ import annotations

from pathlib import Path
import subprocess as sp

import numpy as np
from PIL import Image, ImageDraw, ImageFont, features as pil_features
import master

ROOT = Path(__file__).resolve().parents[1]
W, H = 3840, 2160
FPS = 24
APPEND_FRAMES = 292

INK_HEX = '#E8E5D9'
INK_RGB_TUPLE = (232.0, 229.0, 217.0)  # Porcelain #E8E5D9
SOFTEN_SIGMA = 0.8
SUPERSAMPLE = 2

FONT_INTER_MEDIUM = ROOT / 'assets/fonts/Inter/Inter-Medium.ttf'

CARD1_LINE1 = 'CONCORDE CHASES THE SUN'
CARD1_LINE2_RUNS = [
    ('CONCORDE ', False),
    ('001', True),
    (' · ', False),
    ('30 JUNE 1973', True),
]
CARD2_LINES = [
    'A film made from code',
    'Written, designed, built, lit, animated and cut by AI agents: GPT',
    'Every picture computed in Blender Cycles',
    'Eclipse data, terrain and maps: NASA GSFC, GEBCO and Library of Congress',
    'Motion capture data: mocap.cs.cmu.edu, created with funding from NSF EIA-0196217',
    'Made with the code2video swarm harness',
]


def cubic_ease(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def frame_schedule(t_frame: int) -> tuple[str, float]:
    """Exact 1-based ending frame schedule for T=1..292 (292 frames = 12.167 s)."""
    assert 1 <= t_frame <= APPEND_FRAMES
    if t_frame <= 16:
        return 'black', 0.0
    if t_frame <= 86:
        # Card 1: T=17..23 (7f ease-in), T=24..79 (56f hold), T=80..86 (7f ease-out -> 0.0 on T=86)
        if t_frame <= 23:
            return 'card1', cubic_ease((t_frame - 16) / 7.0)
        if t_frame <= 79:
            return 'card1', 1.0
        return 'card1', cubic_ease((86 - t_frame) / 7.0)
    if t_frame <= 92:
        return 'black', 0.0
    if t_frame <= 286:
        # Card 2: T=93..99 (7f ease-in), T=100..272 (173f hold), T=273..286 (14f linear fade -> 0.0 on T=286)
        if t_frame <= 99:
            return 'card2', cubic_ease((t_frame - 92) / 7.0)
        if t_frame <= 272:
            return 'card2', 1.0
        return 'card2', (286 - t_frame) / 14.0
    return 'black', 0.0


def _render_run_line_hi(runs: list[tuple[str, ImageFont.FreeTypeFont, list[str] | None]],
                        baseline_y: int, hi_w: int, hi_h: int) -> np.ndarray:
    """Render a single line of runs onto an alpha canvas at 2x resolution, optically centered horizontally."""
    # Draw onto a temporary scratch band first so we measure true rendered ink horizontal bounds.
    band_h = 360
    band = Image.new('L', (hi_w, band_h), 0)
    draw = ImageDraw.Draw(band)
    y_local = 240
    pen = 200.0
    for text, font, feats in runs:
        kw = dict(anchor='ls', font=font, fill=255)
        if feats:
            kw['features'] = feats
        draw.text((pen, y_local), text, **kw)
        pen += draw.textlength(text, font=font, **({'features': feats} if feats else {}))

    arr = np.asarray(band, dtype=np.uint8)
    xs = np.nonzero(arr.any(axis=0))[0]
    assert len(xs) > 0, f'Empty line render for {runs}'
    ink_left, ink_right = int(xs[0]), int(xs[-1]) + 1
    shift_x = int(round((hi_w - (ink_left + ink_right)) * 0.5))

    canvas = Image.new('L', (hi_w, hi_h), 0)
    top_y = baseline_y - y_local
    # Paste cropped ink strip centered optically on hi_w / 2
    ys = np.nonzero(arr.any(axis=1))[0]
    iy0, iy1 = int(ys[0]), int(ys[-1]) + 1
    strip = band.crop((ink_left, iy0, ink_right, iy1))
    dst_x = ink_left + shift_x
    dst_y = top_y + iy0
    canvas.paste(strip, (dst_x, dst_y))
    return np.asarray(canvas, dtype=np.float32) / 255.0


def _separable_gaussian(cov: np.ndarray, sigma: float) -> np.ndarray:
    """Match Apollo 11 shots.js separable Gaussian soften (rad = round(3*sigma))."""
    rad = int(round(3.0 * sigma))
    d = np.arange(-rad, rad + 1, dtype=np.float32)
    weights = np.exp(-0.5 * (d / sigma) ** 2).astype(np.float32)
    weights /= weights.sum()
    # Horizontal pass
    h_pad = np.pad(cov, ((0, 0), (rad, rad)), mode='constant')
    tmp = np.zeros_like(cov, dtype=np.float32)
    for k, w in enumerate(weights):
        tmp += w * h_pad[:, k:k + cov.shape[1]]
    # Vertical pass
    v_pad = np.pad(tmp, ((rad, rad), (0, 0)), mode='constant')
    out = np.zeros_like(cov, dtype=np.float32)
    for k, w in enumerate(weights):
        out += w * v_pad[k:k + cov.shape[0], :]
    return out


def _static_grain_field(h: int, w: int) -> np.ndarray:
    """Exact Apollo 11 shots.js Murmur3-finalizer triangular neutral grain in [-2, +2) (~+-0.43% after /232)."""
    j = np.arange(h * w, dtype=np.uint32)
    u = (j ^ (j >> np.uint32(16))) * np.uint32(0x7FEB352D)
    u = (u ^ (u >> np.uint32(15))) * np.uint32(0x846CA68B)
    u = u ^ (u >> np.uint32(16))
    lo = (u & np.uint32(0xFFFF)).astype(np.int64)
    hi = (u >> np.uint32(16)).astype(np.int64)
    grain = ((lo + hi - 65535).astype(np.float32) / 32768.0).reshape(h, w)
    return grain


def build_card_coverage(card_kind: str) -> tuple[np.ndarray, dict]:
    """Render 4K coverage map [0..1] for Card 1 or Card 2 with 2x supersampling,
    exact optical ink-bounds centering (|cx-1920|<=1, |cy-1080|<=1), and 0.8 px optical soften."""
    hi_w, hi_h = W * SUPERSAMPLE, H * SUPERSAMPLE
    assert FONT_INTER_MEDIUM.is_file(), f'Missing font {FONT_INTER_MEDIUM}'

    inter_89 = ImageFont.truetype(str(FONT_INTER_MEDIUM), 89 * SUPERSAMPLE)
    inter_58 = ImageFont.truetype(str(FONT_INTER_MEDIUM), 58 * SUPERSAMPLE)
    num_feats = ['tnum'] if pil_features.check('raqm') else None

    hi_cov = np.zeros((hi_h, hi_w), dtype=np.float32)
    if card_kind == 'card1':
        # Two lines separated by exact 108 px baseline pitch (216 px at 2x)
        base_y1 = 1058 * SUPERSAMPLE
        base_y2 = (1058 + 108) * SUPERSAMPLE
        hi_cov = np.maximum(hi_cov, _render_run_line_hi([(CARD1_LINE1, inter_89, None)], base_y1, hi_w, hi_h))
        runs2 = [
            (txt, inter_58, num_feats if is_num else None)
            for txt, is_num in CARD1_LINE2_RUNS
        ]
        hi_cov = np.maximum(hi_cov, _render_run_line_hi(runs2, base_y2, hi_w, hi_h))
        font_note = 'Inter-Medium (+tnum on numerals)' if num_feats else 'Inter-Medium'
    elif card_kind == 'card2':
        # 6 centered lines at uniform 108 px baseline pitch (216 px at 2x)
        for i, line in enumerate(CARD2_LINES):
            y_base = (832 + i * 108) * SUPERSAMPLE
            hi_cov = np.maximum(hi_cov, _render_run_line_hi([(line, inter_58, None)], y_base, hi_w, hi_h))
        font_note = 'Inter-Medium'
    else:
        raise ValueError(card_kind)

    # Exact vertical optical ink-bounds centering at 2x before downsample
    ys_hi = np.nonzero(hi_cov.any(axis=1))[0]
    xs_hi = np.nonzero(hi_cov.any(axis=0))[0]
    shift_y = int(round((hi_h - (int(ys_hi[0]) + int(ys_hi[-1]) + 1)) * 0.5))
    shift_x = int(round((hi_w - (int(xs_hi[0]) + int(xs_hi[-1]) + 1)) * 0.5))
    if shift_y or shift_x:
        centered = np.zeros_like(hi_cov)
        sy0, sy1 = int(ys_hi[0]), int(ys_hi[-1]) + 1
        sx0, sx1 = int(xs_hi[0]), int(xs_hi[-1]) + 1
        centered[sy0 + shift_y:sy1 + shift_y, sx0 + shift_x:sx1 + shift_x] = hi_cov[sy0:sy1, sx0:sx1]
        hi_cov = centered

    # Box-filter 2x -> 1x (exact 2x2 area average preserves anti-aliased optical coverage)
    cov_4k = hi_cov.reshape(H, SUPERSAMPLE, W, SUPERSAMPLE).mean(axis=(1, 3)).astype(np.float32)

    # Separable 0.8 px Gaussian soften at 4K (matching Apollo 11)
    cov_soft = _separable_gaussian(cov_4k, SOFTEN_SIGMA)
    # Zero out sub-threshold numerical dust so background stays bit-exact 0
    cov_soft[cov_soft < 1e-4] = 0.0

    # Measure optical ink bounds on core ink (cov > 0.45, matching Apollo 11 press.py > 115/255)
    core = cov_soft > 0.45
    ys = np.nonzero(core.any(axis=1))[0]
    xs = np.nonzero(core.any(axis=0))[0]
    x0, x1 = int(xs[0]), int(xs[-1]) + 1
    y0, y1 = int(ys[0]), int(ys[-1]) + 1
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)

    # Verify 90% title-safe margins (192..3648, 108..2052) and optical centering <= 1.0 px
    assert x0 >= 192 and x1 <= 3648 and y0 >= 108 and y1 <= 2052, (card_kind, x0, x1, y0, y1)
    assert abs(cx - W * 0.5) <= 1.0, (card_kind, 'cx off:', cx)
    assert abs(cy - H * 0.5) <= 1.0, (card_kind, 'cy off:', cy)

    metrics = dict(
        card=card_kind,
        font=font_note,
        ink=INK_HEX,
        soften_sigma=SOFTEN_SIGMA,
        bbox=[x0, y0, x1, y1],
        width=x1 - x0,
        height=y1 - y0,
        cx=round(cx, 2),
        cy=round(cy, 2),
        max_cov=round(float(cov_soft.max()), 4),
    )
    print(f"[card] {card_kind}: {metrics['width']}x{metrics['height']} bbox={metrics['bbox']} "
          f"center=({metrics['cx']}, {metrics['cy']}) font={font_note}", flush=True)
    return cov_soft, metrics


def tint_card_uint8(cov: np.ndarray, grain: np.ndarray, opacity: float) -> np.ndarray:
    """Tint coverage map with Porcelain #E8E5D9 and static ink grain; #000000 stays bit-exact 0."""
    ink_rgb = np.array(INK_RGB_TUPLE, dtype=np.float32)
    rgb = np.zeros((H, W, 3), dtype=np.uint8)
    if opacity <= 0.0:
        return rgb
    nz = cov > 0.0
    if not np.any(nz):
        return rgb
    # Apollo 11 shots.js: k = opacity * a * (1 + grain / ink[0]), leaving a==0 untouched (exact 0)
    k = (opacity * cov[nz] * (1.0 + grain[nz] / ink_rgb[0])).astype(np.float32)
    vals = np.clip(np.rint(k[:, None] * ink_rgb[None, :]), 0.0, 255.0).astype(np.uint8)
    rgb[nz] = vals
    return rgb


def generate_ending_pngs(seq_dir: Path) -> dict:
    """Generate the 292 deterministic 4K RGB PNG ending frames (reusing cached pure-black & hold frames)."""
    seq_dir.mkdir(parents=True, exist_ok=True)
    cov1, m1 = build_card_coverage('card1')
    cov2, m2 = build_card_coverage('card2')
    grain = _static_grain_field(H, W)

    # Pre-render reusable static plates (black, card1 full hold, card2 full hold) to disk once
    cache_dir = seq_dir / '_cache'
    cache_dir.mkdir(exist_ok=True)

    black_p = cache_dir / 'black.png'
    Image.fromarray(np.zeros((H, W, 3), dtype=np.uint8), mode='RGB').save(black_p, compress_level=1)

    hold1_rgb = tint_card_uint8(cov1, grain, 1.0)
    assert int(hold1_rgb[0, 0].max()) == 0 and int(hold1_rgb.max()) in range(230, 236)
    hold1_p = cache_dir / 'card1_hold.png'
    Image.fromarray(hold1_rgb, mode='RGB').save(hold1_p, compress_level=1)

    hold2_rgb = tint_card_uint8(cov2, grain, 1.0)
    assert int(hold2_rgb[0, 0].max()) == 0 and int(hold2_rgb.max()) in range(230, 236)
    hold2_p = cache_dir / 'card2_hold.png'
    Image.fromarray(hold2_rgb, mode='RGB').save(hold2_p, compress_level=1)

    for t in range(1, APPEND_FRAMES + 1):
        kind, op = frame_schedule(t)
        dst = seq_dir / f'{t:06d}.png'
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        if op <= 0.0 or kind == 'black':
            dst.symlink_to(black_p)
        elif op >= 1.0:
            dst.symlink_to(hold1_p if kind == 'card1' else hold2_p)
        else:
            arr = tint_card_uint8(cov1 if kind == 'card1' else cov2, grain, op)
            # Confirm corners stay bit-exact #000000 on every single fade frame
            assert int(arr[0, 0].max()) == 0 and int(arr[-1, -1].max()) == 0
            Image.fromarray(arr, mode='RGB').save(dst, compress_level=1)

    print(f'[ending] Generated {APPEND_FRAMES} 4K RGB PNGs in {seq_dir}', flush=True)
    return dict(card1=m1, card2=m2)


def encode_ending_video(ff: Path, seq_dir: Path, dst_mp4: Path):
    """Encode 292 ending frames with H.264 and BT.709 color tags."""
    vf = master.picture_filter().replace('format=yuv420p', 'setsar=0,format=yuv420p')
    cmd = [
        str(ff), '-xerror', '-y', '-nostdin', '-loglevel', 'error',
        '-framerate', str(FPS), '-start_number', '1', '-threads', '6',
        '-i', str(seq_dir / '%06d.png'),
        '-frames:v', str(APPEND_FRAMES),
        '-vf', vf,
        '-c:v', 'libx264', '-preset', 'medium', '-threads:v', '12',
        '-crf', '16',
        '-pix_fmt', 'yuv420p',
        *master.TAGS,
        '-movflags', '+faststart',
        str(dst_mp4),
    ]
    sp.run(cmd, check=True)
    print(f'[encode] {dst_mp4.name}: {dst_mp4.stat().st_size / 1e6:.2f} MB', flush=True)
