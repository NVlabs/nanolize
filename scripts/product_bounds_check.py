# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Check the bounds of visual mode (product_visual.BOUNDS) against changes whose answer is known.

    python scripts/product_bounds_check.py <pictures> [--frames N] [--spot X,Y,W,H] [--json]
                                           [--encode ARGV ...]

``<pictures>`` is a directory of the pictures a project's encoder reads (one size, one format).
The bounds were set without a person looking at films, so this makes changes of a known kind to
those pictures and says what each of the five figures reads for them:

- changes nobody sees must be WITHIN the bounds: ``last_bit`` (every value one step of the picture's
  own depth up or down, by chance, as another order of floating-point operations leaves it) and
  ``one_level`` (two pixels in a hundred one level of 8 bits off);
- changes a person sees must be OUTSIDE: ``brighter`` (every value four levels of 8 bits up),
  ``shifted`` (the picture half a pixel to the left) and ``removed`` (a patch of the picture, 24 by
  24 pixels at its middle unless ``--spot`` names one, replaced by what is left of it).

With ``--encode`` the rest of the command line is an encoder's command, in which ``{pictures}``
stands for a directory that holds pictures under the names of the original ones and ``{film}``
for the file to write. The original pictures and each changed set are encoded with it, and the
figures are read again between the two films: what the same change looks like behind the
encoder, which is why the bounds are held at the pictures (an encoder turns one level into
several). A line for each change, the readings before and behind the encoder, and whether the
verdict is the expected one; the exit status is 1 where one is not.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nanolize import product_video, product_visual  # noqa: E402

PATCH = 24  # pixels: the side of the patch ``removed`` takes out


def _changes(levels, spot):
    """{name: (whether it must be within the bounds, the geq expression of one plane with ``V`` for the
    plane's own value function)}; ``levels``: how many steps of the picture's depth a level of 8 bits is."""
    x, y, w, h = spot
    inside = "between(X,%d,%d)*between(Y,%d,%d)" % (x, x + w - 1, y, y + h - 1)
    return {
        "last_bit": (True, "V(X,Y)+floor(random(1)*3)-1"),
        "one_level": (True, "V(X,Y)+%d*lt(random(1),0.02)" % levels),
        "brighter": (False, "V(X,Y)+%d" % (4 * levels)),
        "shifted": (False, "(V(X,Y)+V(X+1,Y))/2"),
        "removed": (False, "if(%s,V(%d,Y),V(X,Y))" % (inside, max(0, x - 1))),
    }


def _run(arguments):
    done = subprocess.run(arguments, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit("%s failed (%d): %s" % (Path(arguments[0]).name, done.returncode, done.stderr.strip()[-2000:]))


def _changed(ffmpeg, packed, expression, deep, directory, names):
    """The pictures of the packed file ``packed`` with ``expression`` applied to each of their colours,
    written into ``directory`` under ``names``, as PNG files of the same depth."""
    directory.mkdir(parents=True)
    # geq does not keep a value inside the depth (one past the top would come back as zero), and unless told
    # to take the nearest pixel it reads the last column and the last row from their neighbours.
    top = 65535 if deep else 255
    planes = ":".join("%s='clip(%s,0,%d)'" % (plane, expression.replace("V(", plane + "("), top) for plane in "rgb")
    planes += ":interpolation=nearest"
    _run([ffmpeg, "-nostdin", "-v", "error", "-i", str(packed), "-vf",
          "format=%s,geq=%s" % ("gbrp16le" if deep else "gbrp", planes), "-pix_fmt", "rgb48be" if deep else "rgb24",
          "-start_number", "0", str(directory / "%08d.png")])
    written = sorted(directory.glob("*.png"))
    if len(written) != len(names):
        raise SystemExit("%d changed pictures were written for %d pictures" % (len(written), len(names)))
    for path, name in zip(written, names):
        path.rename(directory / name)
    return [directory / name for name in names]


def _encoded(argv, pictures, film):
    _run([word.replace("{pictures}", str(pictures)).replace("{film}", str(film)) for word in argv])
    return film


def _readings(rows):
    """{figure: the largest reading among the frames} of the rows of product_visual.measure."""
    return {name: max((row[index] for row in rows), default=0.0) for index, name in enumerate(product_visual.FIGURES)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("pictures", help="a directory of the pictures an encoder reads")
    parser.add_argument("--frames", type=int, default=0, help="take only the first N pictures")
    parser.add_argument("--spot", default="", help="X,Y,W,H of the patch that 'removed' takes out")
    parser.add_argument("--json", action="store_true", help="print the answer as JSON")
    parser.add_argument("--encode", nargs=argparse.REMAINDER, default=None,
                        help="an encoder's command with {pictures} and {film}")
    args = parser.parse_args(argv)
    tools = product_video.tools()
    names = product_visual.ordered(sorted(path.name for path in Path(args.pictures).iterdir() if path.is_file()))
    names = names[:args.frames] if args.frames > 0 else names
    limits = product_visual.limits()
    with tempfile.TemporaryDirectory(prefix="bounds-check-") as scratch:
        scratch = Path(scratch)
        packed = product_visual.pack([Path(args.pictures) / name for name in names], scratch / "original.nut", tools)
        width, height = map(int, packed["picture"].split("x"))
        deep = any(mark in packed["pix_fmt"] for mark in ("48", "64", "16"))
        spot = tuple(map(int, args.spot.split(","))) if args.spot else (
            max(0, (width - PATCH) // 2), max(0, (height - PATCH) // 2), min(PATCH, width), min(PATCH, height))
        film = None
        if args.encode:
            same = scratch / "original-pictures"
            same.mkdir()
            for name in names:
                shutil.copyfile(Path(args.pictures) / name, same / name)
            film = _encoded(args.encode, same, scratch / "original.mp4")
        rows = []
        for name, (harmless, expression) in _changes(257 if deep else 1, spot).items():
            directory = scratch / name
            changed = _changed(tools["ffmpeg"], scratch / "original.nut", expression, deep, directory, names)
            product_visual.pack(changed, scratch / (name + ".nut"), tools)
            verdict = product_visual.judge(
                product_visual.measure(scratch / "original.nut", scratch / (name + ".nut"), tools), limits)
            row = {"change": name, "expected": "within" if harmless else "outside",
                   "found": "within" if verdict["within"] else "outside", "share": verdict["share"], "worst": verdict["worst"],
                   "pictures": {figure: found["reading"] for figure, found in verdict["figures"].items()}}
            if film is not None:
                other = _encoded(args.encode, directory, scratch / (name + ".mp4"))
                row["film"] = _readings(product_visual.measure(film, other, tools))
            rows.append(row)
            shutil.rmtree(directory)
            (scratch / (name + ".nut")).unlink()
    answer = {"schema_version": 1, "operation": "product_bounds_check", "bounds": product_visual.VERSION,
              "pictures": len(names), "picture": packed["picture"], "pix_fmt": packed["pix_fmt"], "spot": list(spot),
              "limits": {figure: found["bound"] for figure, found in limits.items()}, "changes": rows,
              "as_expected": all(row["expected"] == row["found"] for row in rows)}
    if args.json:
        print(json.dumps(answer, indent=1))
    else:
        print("%d pictures of %s (%s), bounds version %d: %s" % (
            answer["pictures"], answer["picture"], answer["pix_fmt"], answer["bounds"],
            ", ".join("%s %g" % pair for pair in answer["limits"].items())))
        for row in rows:
            print("%-10s expected %-7s found %-7s (%.2f of the bound of %s)" % (
                row["change"], row["expected"], row["found"], row["share"], row["worst"]))
            for where in ("pictures", "film"):
                if where in row:
                    print("    %-9s %s" % ("at the " + where if where == "pictures" else "behind the encoder",
                                           ", ".join("%s %.3f" % pair for pair in row[where].items())))
        print("as expected" if answer["as_expected"] else "NOT as expected")
    return 0 if answer["as_expected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
