"""The uninterrupted C.S1 sea exterior. All public frame numbers are one-based."""

FIRST, LAST = 776, 831
OFFSET = 720  # C.S1 frame 1 is film frame 721.


def layers(frame):
    """Return the full-scene volume passes required at this instant of the shot."""
    if not FIRST <= frame <= LAST:
        raise ValueError(f"Expected a sea frame in {FIRST}–{LAST}, got {frame}")
    if not 811 <= frame <= 825:
        return ()
    if frame <= 814 or frame == 817 or frame >= 823:
        inner = "bell"
    else:
        inner = "sheet"
    return (inner, "fringe") if 817 <= frame <= 822 else (inner,)
