"""Paths shared by the Blender passes and command-line tools."""

from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCENE = ROOT / "scene"
CHANNELS = SCENE / "data" / "channels.npz"
OUTPUT = ROOT / "output" / "clay"
PLATES = ROOT / "output" / "rainy" / "graded"


def water_cache():
    folder = SCENE / "wet" / "cache"
    candidates = [p for p in folder.glob("wet_glass_*.npz") if not p.stem.endswith("_hits")]
    if len(candidates) != 1:
        raise RuntimeError(
            "Expected one pane simulation in scene/wet/cache. Run water/precompute.py "
            "first, or select a simulation with --water-cache."
        )
    return candidates[0]
