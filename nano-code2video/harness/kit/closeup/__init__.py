# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""closeup: people seen close. One shared hand that every scene of a film reuses, performance layers on top of
authored animation, and contact locking. Optional: a film uses it only when a contract has a close-up of a hand
or a body. Read `~/kit/closeup/README.md` first.

    hand     numbers and kinematics of the hand, grips fitted to an object (numpy only, no Blender)
    seen     what a viewer sees of the hand and of a fitted grip, in numbers with their ranges (numpy only)
    skin     the detail of the skin as baked maps: relief, colour, nails (numpy only)
    build    the hand in Blender: mesh, bones, skin, sleeve, keyed poses and grips
    perform  performance layers on top of the keys an author wrote (works on any rig)
    contact  pin a point of a body to a target over a frame range and report the largest error (any rig)
    look     a small studio that renders the hand alone, to look at it before it goes into a scene
    extract  how the hand asset was cut from its CC0 source (run once; scenes never need it)

Sessions are pointed here by kits.py (see kit.json) when their contract tags a hand, a body or a contact. The
hand is behind the run's `closeup_hand` switch, which is off unless config.json sets it: NOT READY BY DEFAULT.
It was judged twice on 2026-12-20 (the harness's list of facts for a hand, judge/close/hand.json, five Fable
judges a card, six cards a round: knob, pen and flat hand, two views each; both tables are in the README).
Round 1, the asset as cut out: every card refused by four or five of five; fails of 30: thumb 28, lengths 24,
surfaces 15, joints 13, grip 13, digits 12, placement 6. Round 2, the thumb re-based at the wrist with its ball
and web, the fingers' profile, pads pressed flat: the open hand seen from above was refused by one of five, the
other five cards by all five (thumb 24, lengths 20, digits 18, surfaces 17, grip 16, joints 6, placement 0),
because in the closed grips and from the height of the table the digits could not be named. The switch needs
at most one refusal of five on every card, so it stays off. The numbers seen.py had for round 2 (shape, thumb
opening, pad patches) were all inside their ranges on that hand: they refuse a hand, they do not accept one.
Contact locking and the performance layers need no hand and are offered without the switch.
"""


def feasible(sites, *, root_m, links_m):
    """Before pinning a chain, test reach at the planned holds assuming free joints. The longest link
    can fold back no farther than the other links together. Yield site, distance, least and most, in m."""
    import math
    if not (isinstance(root_m, list) and len(root_m) == 3 and isinstance(links_m, list) and links_m
            and all(type(x) in (int, float) and math.isfinite(x) for x in root_m + links_m)
            and min(links_m) > 0):
        raise ValueError('give root_m as xyz and links_m as a list of positive link lengths')
    far = math.fsum(links_m)
    near = max(0., 2 * max(links_m) - far)
    for name, ball in sites.items():
        yield name, math.dist(root_m, ball[:3]), near, far
