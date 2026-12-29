"""Paths shared by the Blender build and render stages."""

import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[2]
mode, directory, *args = sys.argv[sys.argv.index("--") + 1 :]
folder = Path(directory)
sys.dont_write_bytecode = True
sys.path.insert(0, str(root / "kit"))
