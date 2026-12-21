"""Print which frames a preview would show: a helper the render command never runs."""
import sys

frames = int(sys.argv[1]) if len(sys.argv) > 1 else 48
print("preview frames:", ", ".join(str(n) for n in range(0, frames, 12)))
