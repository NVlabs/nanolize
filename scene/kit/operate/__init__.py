from .body import (Ball, Bar, Body, Grip, Hand, Rim, Slab, Target, Unreachable, lever, mount, rim, turned,  # noqa: F401
                   GRIPS, LIMITS, MEASURES, RESPONSE)
from .plan import Motion, Plan, travel_seconds  # noqa: F401


def figure(name="Operator", body=None, **kw):
    """Build the figure in the open Blender file (see `build.figure`). Returns a `build.Figure`."""
    from . import build
    return build.figure(name, body, **kw)


def attach(name):
    """The `Figure` of that name again, in a later module of the same build or in a file that was opened
    again (see `build.attach`)."""
    from . import build
    return build.attach(name)


def grip(hand, target, kind="wrap", **where):
    """Close a hand on a thing. hand: `body.hand("R")` or (body, "R"). Returns the solved `Grip`; its `line()`
    has the worst gap and the worst penetration in millimetres."""
    b, side = (hand.body, hand.side) if isinstance(hand, Hand) else hand
    return b.grip(side, target, kind, **where)


def reach(body, side, wrist, rotation=None, **kw):
    """One arm to one place by the two-bone solution (see `Body.reach`); raises `Unreachable` with a sentence."""
    return body.reach(side, wrist, rotation, **kw)
