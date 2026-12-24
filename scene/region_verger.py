"""Build the right verge and its instanced ground cover."""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))):
    if _p not in sys.path:
        sys.path.append(_p)
import base
import world as W
from flora import scatter, trees, under, wind

ID = "VERGER"
SEED = 41
HW = 1.8
R_OUT = HW + W.VERGE_REACH              # 10.8 m: where TREES and the forest floor take over
R_VERGE, R_BANK = HW + 1.0, HW + 2.5    # the verge ends at 2.8 m, the bank's top is at 4.3 m


N_MOSS_SHEETS = 520
N_ROOTS = 130
N_SCARS = 14
N_SLUMPS = 5
N_TORN_ROOTS = 6
N_RUTS = 4
N_BRASH = 28
BRANCHES_PER_HEAP = 60                  # kit branches (with their twigs) instanced into every heap
N_STUMPS = 16
N_FUNGI = 14
N_BARK = 32
N_TRUNKS = 4                            # fallen trunks left at the clear-cut's edge (added)
N_RIBBONS = 2
N_ROAD_STONES = 9
N_FLAT_FERNS = 16
WIND = dict(strength=0.45, gust=0.7, direction_deg=70.0, speed=7.0)

# ---- the rooms of the right side: (s from, s to, habitat) (world.ROOMS, right column; the clear-cut from s 800) ---
ROOMS_R = (
    (0.0, 90.3, 'spruce'), (90.3, 142.0, 'gap'), (142.0, 203.5, 'fern'), (203.5, 243.3, 'bush'),
    (243.3, 302.8, 'heath'), (302.8, 436.3, 'spruce'), (436.3, 485.2, 'thicket'), (485.2, 535.7, 'spruce'),
    (535.7, 618.5, 'birch'), (618.5, 755.6, 'mossy'), (755.6, 800.0, 'gap'), (800.0, 963.5, 'clearcut'),
    (963.5, 1045.7, 'broadleaf'), (1045.7, 1400.0, 'spruce'))


CLIP_LEAD = 12.0
CLIP_TAIL = 2.5
CLIP_RIGHT = (
    (None, 0.8, 'bush'),          # 0 s: light green broadleaf bushes 3-5 m high right at the edge
    (0.8, 2.8, 'spruce'),         # 1-2 s: a tall dark spruce wall with a narrow grass strip
    (2.8, 6.9, 'bush'),           # 3-6 s: bushes (bright green at 4 s, lighter at 6 s), dead fern low under them at 3 and 5 s
    (6.9, 7.6, 'grassback'),      # 7.0-7.5 s: a flat grass verge 3-4 m wide, low spruce behind: the one wide low place
    (7.6, 8.4, 'spruce'),         # 8 s: dark spruce close
    (8.4, 10.5, 'brow'),          # 8.4-10.5 s (an open tawny bank with low shrubs to about 10.5 s): a BROAD band of tawny grass and orange-brown dead fern from the tarmac out, a dark low shrub or two in it, green bushes and young conifers only behind it from 3.5 m (clip 8.27 s, 8.67 s, 9.2 s)
    (10.5, 12.6, 'spruce'),       # 10-12 s: plantation floor; dead fern at 10 s
    (12.6, 13.6, 'lowfern'),      # 12-13 s: grass and ferns, nothing tall at the edge (clip 12.5 s: a grass verge, then the dark wall)
    (13.6, 16.6, 'grassy'),       # 14-16 s: short grass on the outside of the bend, clean: nothing tall
    (16.6, 18.6, 'tunnel'),
    (18.6, 19.3, 'lightbush'),    # 19 s: low green shrubs, the sky over them
    (19.3, W.T_JOIN + CLIP_TAIL, 'closebush'),
)
RG_TINT = (0.55, 0.95, 1.05)
RG_TINT_WAS = (0.74, 0.94, 0.86)
RGL_TINT = (0.60, 0.96, 1.04)
RGL_TINT_WAS = (0.82, 0.98, 0.84)                                 # the knee-high ones a little lighter
DEEP_TINT = (0.55, 0.95, 1.05)
GRASS_DEEP = (0.66, 0.93, 0.96)
FERN_DEEP = (0.68, 0.90, 0.98)                               # a fern's own green is purer than a bush's: with more blue it went teal (seen at 8.7 s)
DEEP_ALPHA = 0.6
YG_TINT = (1.3, 1.1, 0.7)
LEAF_TINT = (0.80, 0.86, 0.78)                                # the cast on the bushes' own leaves, as on the left (region_vergel.LEAF_TINT)
LIKE_R = dict(brow='fern', lowfern='fern', lightbush='bush', tunnel='spruce', closebush='bush')
CLIP_RUST = ((2.9, 3.5), (8.4, 9.7), (10.1, 10.45))
PLANT_ROOMS = ROOMS_R                                            # until build() has read the data


CLIP_GREEN = (11.3, 12.6)
GREEN_ROOMS = ROOMS_R
RUST_ROOMS = ((0.0, 1400.0, 'other'),)


CLIP_STRAW = ((3.1, 3.9, 'strawlite'), (8.4, 9.6, 'brow'), (9.6, 10.0, 'strawlite'), (19.4, W.T_JOIN + CLIP_TAIL, 'strawlite'))
STRAW_ROOMS = ROOMS_R

# ---- the instanced layers: per m2, band across (r from, r to, factor), weight per habitat ---------------------
SCRUB_ROOMS = dict(bush=1.0, fern=1.0, spruce=0.1, birch=1.0, mossy=0.8, gap=0.7, clearcut=0.3, broadleaf=0.5, brow=0.35, lowfern=0.5, tunnel=0.5, lightbush=0.4, closebush=0.25)
LAYERS = {
    'turf':     dict(per_m2=30.0, band=[(1.78, 2.9, 1.0), (2.9, 4.4, 0.3)], fade=0.25, noise=(30, 3, 0.10), size=(1.1, 2.3),
                     rooms=dict(spruce=0.3, gap=1.0, fern=1.0, bush=1.0, heath=0.6, thicket=1.0, birch=1.0, mossy=0.8, clearcut=0.8, broadleaf=0.5, grassy=1.2, grassback=1.2, brow=0.5, lightbush=0.8, closebush=0.6)),
    'rank':     dict(per_m2=5.5, band=[(HW + 0.45, 4.6, 1.0), (4.6, 10.8, 0.45)], fade=0.4, noise=(35, 4, 0.18), size=(0.7, 1.35),
                     rooms=dict(spruce=0.10, gap=1.0, fern=0.8, bush=1.0, heath=0.5, thicket=1.0, birch=1.1, mossy=0.6, clearcut=1.2, broadleaf=0.3, grassy=0.4, grassback=0.3, brow=0.4, lightbush=0.6, closebush=0.4)),
    'dead':     dict(per_m2=0.04, band=[(1.9, 10.8, 1.0)], fade=0.4, noise=(40, 6, 0.3), size=(0.8, 1.3),
                     rooms=dict(gap=1.0, fern=0.6, bush=1.0, heath=1.0, thicket=0.6, birch=0.6, mossy=0.3, clearcut=1.6, broadleaf=0.2)),
    'fern':     dict(per_m2=5.6, band=[(2.5, 2.9, 0.4), (2.9, 4.6, 1.0), (4.6, 10.8, 0.2)], fade=0.4, noise=(22, 3.5, 0.45), size=(0.7, 1.3),
                     rooms=dict(spruce=0.08, gap=0.9, fern=1.4, bush=0.8, heath=0.15, thicket=0.7, birch=0.6, mossy=1.0, clearcut=0.5, broadleaf=0.7, brow=0.6, lowfern=0.7, tunnel=0.6, lightbush=0.4, closebush=0.3)),
    'heath':    dict(per_m2=6.0, band=[(2.6, 3.0, 0.3), (3.0, 10.8, 1.0)], fade=0.4, noise=(20, 3, 0.35), size=(0.7, 1.3),
                     rooms=dict(heath=1.5, gap=0.15, bush=0.2, clearcut=0.25, thicket=0.15, mossy=0.08, fern=0.05)),
    'moss':     dict(per_m2=2.6, band=[(2.6, 4.6, 1.0), (4.6, 10.8, 0.3)], fade=0.4, noise=(18, 2.5, 0.3), size=(0.8, 2.4),
                     rooms=dict(spruce=0.2, mossy=1.6, broadleaf=0.6, gap=0.4, fern=0.4, bush=0.2, heath=0.2, thicket=0.2, birch=0.2, clearcut=0.2)),
    'needles':  dict(per_m2=3.2, band=[(1.8, 10.8, 1.0)], fade=0.3, noise=(22, 3, 0.2), size=(0.8, 1.6),
                     rooms=dict(spruce=1.0, gap=0.3, mossy=0.25, thicket=0.15)),
    'birchleaf': dict(per_m2=2.5, band=[(1.8, 10.8, 1.0)], fade=0.3, noise=(16, 2.5, 0.15), size=(0.65, 1.5),
                      rooms=dict(birch=1.0, thicket=0.35, mossy=0.15, bush=0.1)),
    'oakleaf':  dict(per_m2=8.0, band=[(1.8, 10.8, 1.0)], fade=0.3, noise=(16, 2.5, 0.12), size=(0.65, 1.5),
                     rooms=dict(broadleaf=1.0, mossy=0.12)),
    'twig':     dict(per_m2=1.1, band=[(1.8, 10.8, 1.0)], fade=0.3, noise=(20, 3, 0.2), size=(0.6, 1.8),
                     rooms=dict(spruce=1.0, gap=0.6, fern=0.5, bush=0.5, heath=0.2, thicket=0.7, birch=0.7, mossy=0.9, clearcut=1.6, broadleaf=1.0)),
    'branch':   dict(per_m2=0.055, band=[(HW + 4.2, 10.8, 1.0)], fade=0.4, noise=(30, 5, 0.2), size=(0.45, 1.1),
                     rooms=dict(spruce=1.2, gap=0.6, fern=0.5, bush=0.5, heath=0.2, thicket=0.7, birch=0.6, mossy=1.0, clearcut=1.8, broadleaf=1.0)),
    'stone':    dict(per_m2=0.085, band=[(1.85, 2.8, 0.8), (2.8, 4.4, 1.6), (4.4, 10.8, 0.5)], fade=0.4, noise=(30, 4, 0.3), size=(0.6, 1.5),
                     rooms=dict(spruce=0.6, gap=0.6, fern=0.6, bush=0.6, heath=1.2, thicket=0.7, birch=0.5, mossy=1.2, clearcut=0.7, broadleaf=2.6)),
    'boulder':  dict(per_m2=0.012, band=[(2.6, 4.4, 1.5), (4.4, 10.8, 0.7)], fade=0.4, noise=(40, 6, 0.35), size=(0.12, 0.3),
                     rooms=dict(spruce=0.5, gap=0.6, fern=0.6, bush=0.5, heath=1.6, thicket=0.6, birch=0.4, mossy=1.4, clearcut=0.8, broadleaf=2.2)),
    'oldbracken': dict(per_m2=0.07, band=[(5.0, 10.8, 1.0)], fade=0.5, noise=(30, 6, 0.4), size=(0.5, 0.9),
                       rooms=dict(gap=0.8, fern=1.0, bush=0.8, heath=0.4, thicket=0.6, mossy=0.5, clearcut=1.0)),
    'seedling': dict(per_m2=0.056, band=[(2.3, 2.8, 0.4), (2.8, 10.8, 1.0)], fade=0.4, noise=(26, 4, 0.35), size=(0.7, 1.2),
                     rooms=dict(gap=1.5, fern=0.8, bush=1.2, heath=1.5, thicket=3.0, birch=0.5, mossy=0.6, clearcut=1.2)),
    'bush':     dict(per_m2=0.035, band=[(3.7, 10.8, 1.0)], fade=0.6, noise=(40, 7, 0.25), size=(0.7, 1.35),
                     rooms=dict(gap=0.6, fern=1.2, bush=2.2, heath=0.15, thicket=1.6, birch=1.2, mossy=0.4, clearcut=0.15, broadleaf=0.3)),
    'stalks':   dict(per_m2=0.10, band=[(2.9, 10.8, 1.0)], fade=0.4, noise=(22, 4, 0.4), size=(0.8, 1.6),
                     rooms=dict(gap=0.6, fern=0.5, bush=0.8, thicket=0.5, clearcut=1.5, heath=0.2)),


    'strip':    dict(per_m2=70.0, band=[(HW - 0.02, HW + 0.6, 1.0), (HW + 0.6, HW + 1.1, 0.45)], fade=0.1, noise=(6, 0.9, 0.25), size=(0.9, 1.9),
                     rooms=dict(spruce=1.0, bush=0.6, fern=0.6, grassy=0.5, grassback=0.5, birch=0.5, mossy=0.6, gap=0.4, clearcut=0.4, broadleaf=0.7)),
    'scrub':    dict(per_m2=1.7, band=[(HW + 2.0, HW + 9.0, 1.0)], fade=0.3, noise=(9, 2.0, 0.12), size=(0.8, 1.45),
                     rooms=SCRUB_ROOMS),
    'bushes':   dict(per_m2=0.45, band=[(HW + 0.9, HW + 1.6, 0.6), (HW + 1.6, HW + 9.0, 1.0)], fade=0.3, noise=(11, 3.0, 0.15), size=(0.75, 1.45),
                     rooms=dict(bush=1.0, fern=0.45, birch=0.9, mossy=0.5, gap=0.5, broadleaf=0.4, spruce=0.04, clearcut=0.08, brow=0.12, lowfern=0.04, lightbush=0.2, tunnel=0.0, closebush=0.15)),
    'skirt':    dict(per_m2=0.10, band=[(HW + 1.6, HW + 9.0, 1.0)], fade=0.4, noise=(12, 3.5, 0.2), size=(0.8, 1.2),
                     rooms=dict(spruce=1.0, bush=0.12, fern=0.15, mossy=0.2, gap=0.3, brow=0.0, lightbush=0.0, tunnel=0.3, closebush=0.0)),
    'backspruce': dict(per_m2=0.12, band=[(HW + 3.8, HW + 9.0, 1.0)], fade=0.4, noise=(12, 3.5, 0.2), size=(0.8, 1.2),
                       rooms=dict(grassback=1.0)),
    'rust':     dict(per_m2=2.2, band=[(HW + 0.9, HW + 5.0, 1.0)], fade=0.4, noise=(5.5, 2.2, 0.55), size=(0.55, 1.3),
                     rooms=dict(rust=1.0, other=0.04)),

    'edgegrass': dict(per_m2=10.0, band=[(HW + 0.12, HW + 0.4, 0.5), (HW + 0.4, HW + 1.6, 1.0), (HW + 1.6, HW + 2.8, 0.5)], fade=0.15, noise=(8, 1.5, 0.15), size=(0.6, 1.1),
                      rooms=dict(spruce=0.9, bush=1.0, fern=1.0, grassy=0.7, grassback=0.9, birch=0.9, mossy=0.7, gap=0.8, clearcut=0.5, broadleaf=0.6, lightbush=0.8, closebush=0.6)),


    'hedge':    dict(per_m2=1.0, band=[(HW + 0.8, HW + 1.4, 0.6), (HW + 1.4, HW + 4.5, 1.0)], fade=0.3, noise=(10, 3.0, 0.1), size=(0.85, 1.15),
                     rooms=dict(bush=1.0, fern=0.35, birch=0.9, mossy=0.5, gap=0.5, broadleaf=0.5, spruce=0.06, clearcut=0.08, brow=0.0, lowfern=0.0, lightbush=0.05, tunnel=0.0, closebush=0.0)),
    # 14-16 s: the grass at the edge stays clean; the bushes stand behind it (pair f0360: bushes of 2-3 m from about 4 m off the edge)
    'backbush': dict(per_m2=0.5, band=[(HW + 3.5, HW + 9.0, 1.0)], fade=0.4, noise=(10, 3.0, 0.15), size=(0.85, 1.15),
                     rooms=dict(grassy=1.0, brow=0.35)),


    'tawny':    dict(per_m2=0.35, band=[(HW + 0.3, HW + 0.9, 0.5), (HW + 0.9, HW + 3.4, 1.0), (HW + 3.4, HW + 6.5, 0.4)], fade=0.2, noise=(9, 1.6, 0.5), size=(0.8, 1.35),
                     rooms=dict(brow=2.2, strawlite=1.2, clipgreen=0.04, bush=0.7, fern=2.4, spruce=0.4, grassy=0.9, grassback=1.1, birch=0.9, mossy=0.5, gap=1.1, clearcut=1.7, broadleaf=0.35, heath=0.9, thicket=0.7)),
    'tawnysward': dict(per_m2=0.9, band=[(HW + 0.6, HW + 2.4, 1.0), (HW + 2.4, HW + 6.5, 0.45)], fade=0.1, noise=(9, 1.6, 0.45), size=(0.8, 1.25),
                       rooms=dict(brow=2.2, strawlite=1.0, clipgreen=0.04, bush=0.7, fern=2.4, spruce=0.4, grassy=0.9, grassback=1.1, birch=0.9, mossy=0.5, gap=1.1, clearcut=1.7, broadleaf=0.35, heath=0.9, thicket=0.7)),
    'weeds':    dict(per_m2=0.22, band=[(HW + 0.35, HW + 1.0, 0.6), (HW + 1.0, HW + 4.5, 1.0)], fade=0.3, noise=(14, 2.5, 0.45), size=(0.75, 1.25),
                     rooms=dict(bush=1.0, fern=1.6, spruce=0.25, grassy=0.5, grassback=0.8, birch=1.0, mossy=0.6, gap=1.2, clearcut=1.8, broadleaf=0.6, heath=0.4, thicket=0.8)),
    'rushes':   dict(per_m2=0.5, band=[(HW + 0.55, HW + 1.5, 1.0)], fade=0.15, noise=(12, 2.0, 0.6), size=(0.6, 1.0),
                     rooms=dict(bush=0.8, fern=0.8, spruce=0.6, grassy=1.0, grassback=1.0, birch=0.8, mossy=1.2, gap=1.0, clearcut=1.2, broadleaf=0.4, thicket=0.8)),
    'edgelitter': dict(per_m2=3.6, band=[(HW - 0.45, HW - 0.1, 0.5), (HW - 0.1, HW + 0.25, 1.0)], fade=0.08, noise=(7, 1.2, 0.4), size=(0.7, 1.6),
                       rooms=dict(bush=1.0, fern=0.8, spruce=1.0, grassy=0.4, grassback=0.5, birch=1.4, mossy=1.0, gap=0.7, clearcut=0.6, broadleaf=1.6, thicket=1.0, heath=0.4)),
    # bushes that are bare or have turned among the green ones: a closed even hedge of one leaf is a planted thing
    'bare':     dict(per_m2=0.07, band=[(HW + 1.1, HW + 6.5, 1.0)], fade=0.3, noise=(13, 3.0, 0.4), size=(0.8, 1.25),
                     rooms=dict(bush=1.0, fern=1.3, birch=1.0, mossy=0.6, gap=0.8, broadleaf=0.6, spruce=0.1, clearcut=0.5, grassy=0.25, thicket=0.8, lowfern=0.3, brow=0.6, lightbush=0.3, closebush=0.15)),
    # (19-20 s): yellow-green shrubs of 0.7 to 2.6 m behind the grass strip, a turned one among six
    'yshrub':   dict(per_m2=0.5, band=[(HW + 2.2, HW + 3.2, 0.5), (HW + 3.2, HW + 7.5, 1.0)], fade=0.3, noise=(9, 2.5, 0.2), size=(0.8, 1.25),
                     rooms=dict(lightbush=1.0)),

    'yshrublow': dict(per_m2=0.7, band=[(HW + 0.7, HW + 1.2, 0.5), (HW + 1.2, HW + 3.4, 1.0)], fade=0.3, noise=(8, 2.0, 0.2), size=(0.8, 1.25),
                      rooms=dict(lightbush=1.0, closebush=1.4)),
    # s7 (19.3 s on): green shrubs of 0.8 to 2.7 m from edge + 1.6 m: the right side closes again; canopy's young trees stand behind them
    'closeshrub': dict(per_m2=0.9, band=[(HW + 1.6, HW + 2.6, 0.5), (HW + 2.6, HW + 6.5, 1.0)], fade=0.3, noise=(9, 2.5, 0.12), size=(0.8, 1.25),
                       rooms=dict(closebush=1.0)),


    'scrubnear': dict(per_m2=1.33, band=[(HW + 1.4, HW + 1.9, 1.0)], fade=0.3, noise=(9, 2.0, 0.12), size=(0.8, 1.45),
                      rooms=SCRUB_ROOMS),

    'browbush': dict(per_m2=0.42, band=[(HW + 2.5, HW + 3.4, 0.6), (HW + 3.4, HW + 7.5, 1.0)], fade=0.3, noise=(8, 2.5, 0.22), size=(0.8, 1.2),
                     rooms=dict(brow=1.0)),


    'deepgrass': dict(per_m2=6.0, band=[(HW + 0.45, HW + 0.8, 0.6), (HW + 0.8, HW + 2.6, 1.0), (HW + 2.6, HW + 5.0, 0.4)], fade=0.15, noise=(7, 1.5, 0.12), size=(0.7, 1.25),
                      rooms=dict(lightbush=1.0, closebush=1.0, tunnel=0.35, sprucegreen=0.8, lowfern=0.6, brow=0.3)),
    # the same green knee-high (fern, bilberry, low leaf) behind it: roots 1.1 m and more off the edge, as the scrub's low kinds (the note's rule for the car's line)
    'deeplow':  dict(per_m2=2.4, band=[(HW + 1.4, HW + 1.9, 0.7), (HW + 1.9, HW + 5.0, 1.0), (HW + 5.0, HW + 7.0, 0.4)], fade=0.3, noise=(8, 1.8, 0.15), size=(0.75, 1.3),
                     rooms=dict(lightbush=1.0, closebush=1.0, tunnel=0.35, sprucegreen=0.7, lowfern=0.5, brow=0.45)),
}
SWAY = ('turf', 'rank', 'dead', 'fern', 'heath', 'seedling', 'bush', 'stalks', 'scrub', 'edgegrass', 'scrubnear', 'deepgrass', 'deeplow')     # the layers the wind moves
SWAY_TALL = ('bushes', 'hedge', 'backbush', 'skirt', 'backspruce', 'rust', 'tawny', 'tawnysward', 'weeds', 'rushes', 'strip', 'bare', 'yshrub', 'yshrublow', 'closeshrub', 'browbush')
TINT = dict(hue=0.03, value=0.28, saturation=0.2)


# ================================================================== small tools
def _rng(*key):
    return np.random.default_rng([SEED] + [int(k) for k in key])


def _coll():
    c = bpy.data.collections.get(ID)
    if c is None:
        c = bpy.data.collections.new(ID)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def _pts(C, s, r, lift=0.0):
    """World points on the ground at arc length s, r metres RIGHT of the centre line (arrays), lifted by `lift`."""
    s = np.clip(np.atleast_1d(np.asarray(s, float)), 1.0, C.length - 1.0)
    r = np.broadcast_to(np.atleast_1d(np.asarray(r, float)), s.shape)
    p = np.array(C.offset(s, -W.place_d(r, 0.0)), float)
    a = np.asarray(C.at(s).pos, float)
    p[:, 2] = np.where(np.isfinite(p[:, 2]), p[:, 2], a[:, 2])
    p[:, 2] += lift
    return p


def _pose(C, s, r, yaw=0.0, scale=1.0, sink=0.0, upright=True, tilt=(0.0, 0.0)):
    """A 4x4 world matrix at (s, r) on the ground: x along the route, turned by yaw, sunk by `sink` metres."""
    M = Matrix(np.asarray(C.frame(float(np.clip(s, 1.0, C.length - 1.0)), -float(W.place_d(float(r), 0.0)), upright=upright), float).reshape(4, 4).tolist())
    R = Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(tilt[0], 4, 'X') @ Matrix.Rotation(tilt[1], 4, 'Y')
    sc = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
    return M @ Matrix.Translation((0, 0, -sink)) @ R @ Matrix.Diagonal((*sc, 1.0))


class _Acc:
    """Gathers pieces (vertices, faces) of one kind into one mesh."""

    def __init__(self):
        self.V, self.F, self.n = [], [], 0

    def add(self, V, F):
        V = np.asarray(V, float).reshape(-1, 3)
        self.F += [tuple(int(i) + self.n for i in f) for f in F]
        self.V.append(V)
        self.n += len(V)

    def object(self, name, coll, mat, smooth=True):
        if not self.V:
            return None
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.concatenate(self.V).tolist(), [], self.F)
        me.update()
        if smooth:
            me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


def _rough(ob, clod=(0.22, 0.06), grit=(0.05, 0.018), levels=2, simple=False):
    """Earth is not smooth: the sheet is cut finer when it is rendered and moved by two sizes of noise (size m, depth m)."""
    if ob is None:
        return
    if levels:
        sub = ob.modifiers.new('fine', 'SUBSURF')
        sub.levels = sub.render_levels = levels
        sub.subdivision_type = 'SIMPLE' if simple else 'CATMULL_CLARK'
    for nm, (size, depth) in (('clod', clod), ('grit', grit)):
        if depth <= 0:
            continue
        tex = bpy.data.textures.new('%s_tex_%s_%s' % (ID, ob.name[len(ID) + 1:], nm), 'CLOUDS')
        tex.noise_scale, tex.noise_depth = size, 2
        d = ob.modifiers.new(nm, 'DISPLACE')
        d.texture, d.texture_coords, d.strength, d.mid_level = tex, 'GLOBAL', depth * 2.0, 0.5


def _tube(path, radii, sides=6, cap=True):
    """A tube along `path` (n, 3) with radius `radii` (n,). Returns vertices and faces."""
    P = np.asarray(path, float)
    n = len(P)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    ref = np.where(np.abs(T[:, 2:3]) > 0.9, np.array([[1.0, 0.0, 0.0]]), np.array([[0.0, 0.0, 1.0]]))
    U = np.cross(T, ref)
    U /= np.maximum(np.linalg.norm(U, axis=1, keepdims=True), 1e-9)
    Vv = np.cross(T, U)
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    ring = (np.cos(a)[None, :, None] * U[:, None, :] + np.sin(a)[None, :, None] * Vv[:, None, :]) * np.asarray(radii, float)[:, None, None]
    V = (P[:, None, :] + ring).reshape(-1, 3)
    F = [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j)
         for i in range(n - 1) for j in range(sides)]
    if cap:
        F.append(tuple(range(sides - 1, -1, -1)))
        F.append(tuple((n - 1) * sides + j for j in range(sides)))
    return V, F


def _smooth_noise(rng, n, k=3):
    """n values around 0 with k slow waves (for ragged outlines)."""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    out = np.zeros(n)
    for i in range(1, k + 1):
        out += rng.normal(0, 1.0 / i) * np.cos(i * a + rng.uniform(0, 6.28))
    return out / 1.6


def _patch(C, s0, r0, length, width, rng, rings=5, seg=20, lift=0.025, dome=0.05, ragged=0.3, lump=0.4, r_min=None, r_max=None):
    """A ragged sheet draped on the ground round (s0, r0): `length` along the route, `width` across. Its rim is tucked
    into the ground. Returns vertices, faces."""
    out = 1.0 + ragged * _smooth_noise(rng, seg, 4)
    ang = np.linspace(0, 2 * math.pi, seg, endpoint=False) + rng.uniform(0, 6.28)
    t = (np.arange(1, rings + 1) / rings)[:, None]
    ss = s0 + t * out[None, :] * np.cos(ang)[None, :] * length / 2
    rr = r0 + t * out[None, :] * np.sin(ang)[None, :] * width / 2
    if r_min is not None:
        rr = np.maximum(rr, r_min)
    if r_max is not None:
        rr = np.minimum(rr, r_max)
    h = lift + dome * (1 - t ** 2) * (1 + lump * rng.normal(0, 1, (rings, seg))).clip(0.2, 2.5)
    h[-1, :] = -0.04                                                   # the rim goes under
    h[-2, :] = np.minimum(h[-2, :], lift + 0.012) if rings > 2 else h[-2, :]
    P = _pts(C, np.concatenate([[s0], ss.ravel()]), np.concatenate([[r0], rr.ravel()]))
    P[0, 2] += lift + dome
    P[1:, 2] += h.ravel()
    F = [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]
    for k in range(rings - 1):
        a, b = 1 + k * seg, 1 + (k + 1) * seg
        F += [(a + j, b + j, b + (j + 1) % seg, a + (j + 1) % seg) for j in range(seg)]
    return P, F


def _room_of(s):
    for s0, s1, hab in ROOMS_R:
        if s0 <= s < s1:
            return hab
    return 'spruce'


def _pick_s(rng, n, habitats, lo=20.0, hi=1300.0, gap=4.0):
    """n places along the route inside rooms of these habitats (weights), no two closer than `gap` metres."""
    spans = [(max(s0, lo), min(s1, hi), habitats[h]) for s0, s1, h in ROOMS_R if h in habitats and min(s1, hi) > max(s0, lo)]
    w = np.array([(b - a) * k for a, b, k in spans])
    out = []
    for _ in range(n * 40):
        if len(out) >= n:
            break
        a, b, _k = spans[rng.choice(len(spans), p=w / w.sum())]
        s = rng.uniform(a, b)
        if all(abs(s - o) > gap for o in out):
            out.append(s)
    return out


def _clip_s():
    """(s_of, source): s_of(t) is the car's station at film second t (0 to the join), read from the data (channel
    `path`, beside base.py in data/). A build that has no data takes the plan of world.VT and says so."""
    t = np.arange(0.0, W.T_JOIN + CLIP_TAIL + 1e-6, 0.1)
    try:
        import channels
        D = channels.load(os.path.join(os.path.dirname(os.path.abspath(base.__file__)), 'data'))
        s = np.asarray(D.at('path', t), float).reshape(len(t), -1)[:, 0]
        src = 'the data (channel path)'
    except Exception as e:
        vt = np.asarray(W.VT, float)
        v = np.interp(t, vt[:, 0], vt[:, 1])
        s = W.S_START + np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) * np.diff(t))])
        src = 'world.VT, NO DATA (%s)' % str(e)[:90]
    return (lambda q: float(np.interp(float(q), t, s))), src


def _clip_rooms():

    s_of, src = _clip_s()
    rows = []
    for t0, t1, hab in CLIP_RIGHT:
        a = 0.0 if t0 is None else s_of(t0) + CLIP_LEAD
        b = s_of(t1) + CLIP_LEAD
        if b > a:
            rows.append((round(a, 1), round(b, 1), hab))
    join = rows[-1][1]
    rows += [(max(s0, join), s1, hab) for s0, s1, hab in ROOMS_R if s1 > join]
    rust, at = [], 0.0
    for t0, t1 in CLIP_RUST:
        a, b = round(s_of(t0) + CLIP_LEAD, 1), round(s_of(t1) + CLIP_LEAD, 1)
        if a > at:
            rust.append((at, a, 'other'))
        rust.append((a, b, 'rust'))
        at = b
    rust.append((at, max(at + 1.0, max(r[1] for r in ROOMS_R)), 'other'))
    straw, at = [], 0.0
    for t0, t1, hab in CLIP_STRAW:
        a, b = round(s_of(t0) + CLIP_LEAD, 1), round(s_of(t1) + CLIP_LEAD, 1)
        if a > at:
            straw.append((at, a, 'clipgreen'))
        straw.append((a, b, hab))
        at = b
    if join > at:
        straw.append((at, join, 'clipgreen'))
    straw += [(max(s0, join, at), s1, hab) for s0, s1, hab in ROOMS_R if s1 > max(join, at)]
    return tuple(rows), tuple(rust), src, tuple(straw)


# ================================================================== materials
def _earthy(name, c1, c2, wet, rough_wet=(0.25, 0.6), rough_dry=0.9, big=2.5, fine=60.0, bump=0.4, bump_mm=12.0,
            dark=0.55, island=0.0, sheen=0.0, backface=None, top=None, spec=0.3, into=None):
    """A worn natural surface: two colours mixed by a slow noise in world space, a finer darkening, bump, and a
    roughness that is uneven when wet. island: how much every separate piece differs; top: (rgb, amount): what lies
    on upward faces (moss on a root); backface: rgb of the inner side of a sheet (bark)."""
    m = into if into is not None else bpy.data.materials.get(name)
    if m is not None and into is None:
        return m
    if m is None:
        m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N.get("Principled BSDF")
    if b is None:                                                   # an empty slot material: give it a surface
        b = N.new('ShaderNodeBsdfPrincipled')
        outn = [n_ for n_ in N if n_.type == 'OUTPUT_MATERIAL'] or [N.new('ShaderNodeOutputMaterial')]
        L.new(b.outputs[0], outn[0].inputs['Surface'])
    geo = N.new('ShaderNodeNewGeometry')
    k = dark if wet else 1.0
    n1 = N.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value, n1.inputs['Detail'].default_value = big, 5.0
    n2 = N.new('ShaderNodeTexNoise')
    n2.inputs['Scale'].default_value, n2.inputs['Detail'].default_value = fine, 8.0
    L.new(geo.outputs['Position'], n1.inputs['Vector'])
    L.new(geo.outputs['Position'], n2.inputs['Vector'])
    ramp = N.new('ShaderNodeMapRange')
    ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value = 0.32, 0.68
    L.new(n1.outputs[0], ramp.inputs['Value'])
    mix = N.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (c1[0] * k, c1[1] * k, c1[2] * k, 1)
    mix.inputs[7].default_value = (c2[0] * k, c2[1] * k, c2[2] * k, 1)
    L.new(ramp.outputs[0], mix.inputs[0])
    col = mix.outputs[2]
    if island:
        hsv = N.new('ShaderNodeHueSaturation')
        mr = N.new('ShaderNodeMapRange')
        mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1.0 - island, 1.0 + island
        L.new(geo.outputs['Random Per Island'], mr.inputs['Value'])
        L.new(mr.outputs[0], hsv.inputs['Value'])
        mh = N.new('ShaderNodeMapRange')
        mh.inputs['To Min'].default_value, mh.inputs['To Max'].default_value = 0.5 - 0.06 * island, 0.5 + 0.06 * island
        fr = N.new('ShaderNodeMath')
        fr.operation = 'FRACT'
        mu = N.new('ShaderNodeMath')
        mu.operation = 'MULTIPLY'
        mu.inputs[1].default_value = 7.31
        L.new(geo.outputs['Random Per Island'], mu.inputs[0])
        L.new(mu.outputs[0], fr.inputs[0])
        L.new(fr.outputs[0], mh.inputs['Value'])
        L.new(mh.outputs[0], hsv.inputs['Hue'])
        L.new(col, hsv.inputs['Color'])
        col = hsv.outputs['Color']
    grain = N.new('ShaderNodeMix')
    grain.data_type = 'RGBA'
    grain.blend_type = 'MULTIPLY'
    grain.inputs[0].default_value = 0.55
    gm = N.new('ShaderNodeMapRange')
    gm.inputs['From Min'].default_value, gm.inputs['From Max'].default_value = 0.25, 0.75
    gm.inputs['To Min'].default_value, gm.inputs['To Max'].default_value = 0.45, 1.25
    L.new(n2.outputs[0], gm.inputs['Value'])
    L.new(col, grain.inputs[6])
    L.new(gm.outputs[0], grain.inputs[7])
    col = grain.outputs[2]
    if top is not None:
        sep = N.new('ShaderNodeSeparateXYZ')
        L.new(geo.outputs['Normal'], sep.inputs[0])
        tm = N.new('ShaderNodeMapRange')
        tm.inputs['From Min'].default_value, tm.inputs['From Max'].default_value = 0.25, 0.8
        tm.inputs['To Max'].default_value = top[1]
        L.new(sep.outputs['Z'], tm.inputs['Value'])
        tn = N.new('ShaderNodeMath')
        tn.operation = 'MULTIPLY'
        L.new(tm.outputs[0], tn.inputs[0])
        L.new(ramp.outputs[0], tn.inputs[1])
        tmix = N.new('ShaderNodeMix')
        tmix.data_type = 'RGBA'
        tmix.inputs[7].default_value = (top[0][0] * k, top[0][1] * k, top[0][2] * k, 1)
        L.new(tn.outputs[0], tmix.inputs[0])
        L.new(col, tmix.inputs[6])
        col = tmix.outputs[2]
    if backface is not None:
        bmix = N.new('ShaderNodeMix')
        bmix.data_type = 'RGBA'
        bmix.inputs[7].default_value = (backface[0] * k, backface[1] * k, backface[2] * k, 1)
        L.new(geo.outputs['Backfacing'], bmix.inputs[0])
        L.new(col, bmix.inputs[6])
        col = bmix.outputs[2]
    L.new(col, b.inputs['Base Color'])
    b.inputs['Specular IOR Level'].default_value = spec          # porous things: seen at 3 degrees from a car they must not mirror the sky
    if wet:
        rm = N.new('ShaderNodeMapRange')
        rm.inputs['From Min'].default_value, rm.inputs['From Max'].default_value = 0.35, 0.7
        rm.inputs['To Min'].default_value, rm.inputs['To Max'].default_value = rough_wet
        L.new(n1.outputs[0], rm.inputs['Value'])
        L.new(rm.outputs[0], b.inputs['Roughness'])
    else:
        b.inputs['Roughness'].default_value = rough_dry
    if sheen:
        b.inputs['Sheen Weight'].default_value = sheen
        b.inputs['Sheen Roughness'].default_value = 0.6
    bp = N.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = bump
    bp.inputs['Distance'].default_value = bump_mm / 1000.0
    L.new(n2.outputs[0], bp.inputs['Height'])
    L.new(bp.outputs[0], b.inputs['Normal'])
    return m


def materials(wet):
    M = {}
    M['soil'] = _earthy(ID + '_soil', (0.030, 0.020, 0.013), (0.105, 0.058, 0.027), wet, rough_wet=(0.6, 0.9), big=1.7, fine=45.0, bump=1.0, bump_mm=30.0,
                        dark=0.6, spec=0.25)
    M['moss'] = _earthy(ID + '_moss', (0.066, 0.078, 0.026), (0.055, 0.105, 0.018), wet,
                        rough_wet=(0.8, 0.95), rough_dry=0.95, big=3.5, fine=110.0,
                        bump=1.0, bump_mm=28.0, dark=0.8, spec=0.18)
    M['root'] = _earthy(ID + '_rootwood', (0.060, 0.042, 0.030), (0.120, 0.090, 0.065), wet, rough_wet=(0.45, 0.7), big=6.0, fine=150.0, bump=0.6, bump_mm=6.0,
                        island=0.35, top=((0.07, 0.11, 0.02), 0.7), spec=0.35)
    M['brash'] = _earthy(ID + '_brash', (0.200, 0.180, 0.155), (0.125, 0.062, 0.034), wet, rough_wet=(0.5, 0.8), big=1.3, fine=180.0, bump=0.5, bump_mm=4.0,
                         island=0.5, dark=0.6, spec=0.3)
    M['bark'] = _earthy(ID + '_bark', (0.055, 0.042, 0.034), (0.110, 0.078, 0.055), wet, rough_wet=(0.45, 0.7), big=9.0, fine=70.0, bump=1.0, bump_mm=10.0,
                        island=0.3, backface=(0.33, 0.17, 0.075), spec=0.35)
    M['fungus'] = _earthy(ID + '_fungus', (0.42, 0.27, 0.12), (0.20, 0.10, 0.045), wet, rough_wet=(0.35, 0.55), rough_dry=0.7, big=38.0, fine=300.0,
                          bump=0.3, bump_mm=2.0, island=0.25, dark=0.8, spec=0.4)
    M['mud'] = _earthy(ID + '_mud', (0.030, 0.021, 0.013), (0.058, 0.038, 0.022), wet, rough_wet=(0.75, 0.95), rough_dry=0.92, big=2.2, fine=30.0,
                       bump=0.9, bump_mm=22.0, dark=0.6, spec=0.3)
    if wet and not M['mud'].get('wetfloor'):                            # a film of brown water in the hollows of the ruts
        nt = M['mud'].node_tree
        b = nt.nodes.get("Principled BSDF")
        at = nt.nodes.new('ShaderNodeAttribute')
        at.attribute_name = 'wetfloor'
        for sock, lo in (('Roughness', 0.07), ('Base Color', 0.55)):
            src = b.inputs[sock].links[0].from_socket
            mr = nt.nodes.new('ShaderNodeMapRange')
            mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.35, 0.8
            mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1.0, lo
            nt.links.new(at.outputs['Fac'], mr.inputs['Value'])
            if sock == 'Roughness':
                mu = nt.nodes.new('ShaderNodeMath')
                mu.operation = 'MULTIPLY'
                nt.links.new(src, mu.inputs[0])
                nt.links.new(mr.outputs[0], mu.inputs[1])
                nt.links.new(mu.outputs[0], b.inputs[sock])
            else:
                mx = nt.nodes.new('ShaderNodeMix')
                mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
                mx.inputs[0].default_value = 1.0
                nt.links.new(src, mx.inputs[6])
                nt.links.new(mr.outputs[0], mx.inputs[7])
                nt.links.new(mx.outputs[2], b.inputs[sock])
        M['mud']['wetfloor'] = 1
    M['twig'] = _earthy(ID + '_twigwood', (0.070, 0.050, 0.036), (0.150, 0.125, 0.100), wet, big=20.0, fine=200.0, bump=0.3, bump_mm=2.0, island=0.3)
    m = bpy.data.materials.get(ID + '_ribbon')
    if m is None:
        m = bpy.data.materials.new(ID + '_ribbon')
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs['Base Color'].default_value = (0.62, 0.30, 0.25, 1) if not wet else (0.50, 0.22, 0.19, 1)     # a hi-vis pink gone pale
        b.inputs['Roughness'].default_value = 0.35 if wet else 0.6
        b.inputs['Subsurface Weight'].default_value = 0.0
        b.inputs['Transmission Weight'].default_value = 0.15
    M['ribbon'] = m

    M['silt'] = _earthy(ID + '_silt', (0.080, 0.068, 0.052), (0.036, 0.029, 0.021), wet, rough_wet=(0.3, 0.85), rough_dry=0.9, big=1.1, fine=70.0, bump=0.6, bump_mm=8.0,
                        dark=0.7, spec=0.35)
    M['needlemat'] = _earthy(ID + '_needlemat', (0.085, 0.048, 0.024), (0.040, 0.027, 0.016), wet, rough_wet=(0.6, 0.9), rough_dry=0.95, big=2.0, fine=220.0, bump=0.9,
                             bump_mm=6.0, dark=0.75, spec=0.25)
    g = bpy.data.materials.get('COURSE_grass')
    empty = g is not None and not g.get('made_by') and (not g.use_nodes or len(g.node_tree.nodes) <= 2)
    if g is None or empty:                                              # VERGEL's is missing: fill the course's empty slot material in place
        g = _earthy('COURSE_grass', (0.040, 0.046, 0.018), (0.070, 0.058, 0.028), wet, rough_wet=(0.7, 0.95), big=0.6, fine=35.0, bump=0.9, bump_mm=30.0,
                    dark=0.7, spec=0.2, into=g)
        g['made_by'] = ID                                               # a plain stand-in: VERGEL's own replaces it
    M['grass'] = g
    return M


# ================================================================== the ground when the course's mesh is not there
def ground_fallback(C, coll, M):
    """ROADA / ROADB make the ground (course.mesh). Built alone (`--only VERGER`), or when theirs failed, the strip
    gets a plain ground of its own so that nothing floats. Never made beside the course's own pieces."""
    if any(o.get('part') in ('right', 'land', 'left', 'road') for o in bpy.context.scene.objects):
        return None
    cols = np.array([HW, 1.95, 2.15, 2.45, 2.8, 2.95, 3.2, 3.55, 3.9, 4.15, 4.3, 4.5, 5.0, 5.8, 7.0, 8.5, R_OUT])
    s = np.arange(2.0, C.length - 1.0, 0.5)
    S, R = np.meshgrid(s, cols, indexing='ij')
    P = _pts(C, S.ravel(), R.ravel(), lift=-0.004)
    n, k = len(s), len(cols)
    idx = np.arange(n * k).reshape(n, k)
    F = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(ID + '_ground')
    me.from_pydata(P.tolist(), [], F.tolist())
    me.update()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.materials.append(M['grass'])
    ob = bpy.data.objects.new(ID + '_ground', me)
    ob['fallback'] = 1
    coll.objects.link(ob)
    return ob


# ================================================================== made things (real meshes)
def scars(C, coll, M, keepout):
    """Slipped bare-soil scars on the bank face, and banks slumped onto the verge (soil lobes that reach the tarmac)."""
    rng = _rng(1)
    acc = _Acc()
    places = _pick_s(rng, N_SCARS, dict(gap=1.5, fern=1.5, bush=1.0, heath=1.5, thicket=1.0, birch=0.8, mossy=1.5, clearcut=1.0, broadleaf=0.8, spruce=0.5), 80, 1180, gap=14)
    made = []
    for i, s in enumerate(places):
        L, Wd = rng.uniform(1.6, 4.2), rng.uniform(1.1, 1.7)
        r0 = rng.uniform(3.35, 3.75)
        V, F = _patch(C, s, r0, L, Wd, rng, rings=6, seg=26, lift=0.02, dome=0.035, ragged=0.35, lump=0.8, r_min=2.75, r_max=4.45)
        acc.add(V, F)
        made.append((s, r0, L, Wd))
        keepout.append((s, r0, max(L, Wd) * 0.42))
        for _ in range(rng.integers(2, 5)):                         # clods that came down with it
            cs, cr, cl = s + rng.uniform(-L / 2, L / 2), rng.uniform(2.3, 3.0), rng.uniform(0.12, 0.35)
            V, F = _patch(C, cs, cr, cl, cl * rng.uniform(0.6, 1.0), rng, rings=3, seg=9, lift=0.0, dome=cl * 0.2, ragged=0.3, lump=0.5)
            acc.add(V, F)
    slumps = _pick_s(rng, N_SLUMPS, dict(gap=1.0, fern=1.2, heath=1.0, mossy=1.5, thicket=1.0, clearcut=0.8), 100, 1000, gap=40)
    for i, s in enumerate(slumps):
        L = rng.uniform(2.6, 4.5)
        V, F = _patch(C, s, 3.55, L, 1.7, rng, rings=6, seg=26, lift=0.02, dome=0.03, ragged=0.3, lump=0.8, r_min=2.75, r_max=4.5)
        acc.add(V, F)
        V, F = _patch(C, s + rng.uniform(-0.3, 0.3), 2.42, L * 0.9, 1.55, rng, rings=7, seg=28, lift=0.01, dome=rng.uniform(0.07, 0.12), ragged=0.45, lump=0.4, r_min=1.62)
        acc.add(V, F)                                               # the lobe on the verge, its toe on the tarmac
        for _ in range(7):
            cs, cr, cl = s + rng.uniform(-L / 2, L / 2), rng.uniform(1.75, 2.9), rng.uniform(0.1, 0.3)
            V, F = _patch(C, cs, cr, cl, cl * rng.uniform(0.6, 1.0), rng, rings=3, seg=9, lift=0.0, dome=cl * 0.22, ragged=0.3, lump=0.5)
            acc.add(V, F)
        made.append((s, 3.0, L, 2.6))
        keepout.append((s, 3.55, L * 0.42))
        keepout.append((s, 2.42, L * 0.38))
    _rough(acc.object(ID + '_scars', coll, M['soil']), clod=(0.25, 0.05), grit=(0.06, 0.02))
    return made


def moss_sheets(C, coll, M):
    """Moss sheets on the bank face: thick where the wood is mixed and wet, thin on the open stretches."""
    rng = _rng(2)
    acc = _Acc()
    w = dict(spruce=1.0, mossy=2.2, broadleaf=1.2, gap=0.6, fern=0.8, bush=0.4, heath=0.4, thicket=0.5, birch=0.4, clearcut=0.3)
    spans = [(max(s0, 15.0), min(s1, 1340.0), w[h]) for s0, s1, h in ROOMS_R]
    p = np.array([(b - a) * k for a, b, k in spans])
    for i in range(N_MOSS_SHEETS):
        a, b, _k = spans[rng.choice(len(spans), p=p / p.sum())]
        s = rng.uniform(a, b)
        if rng.uniform() < 0.78:                                    # on the bank's face
            r0, L, Wd, dome = rng.uniform(2.75, 4.45), rng.uniform(0.35, 1.7), rng.uniform(0.3, 1.0), rng.uniform(0.012, 0.045)
        else:                                                       # the moss line where the tarmac's edge has broken: long, thin, low
            r0, L, Wd, dome = rng.uniform(1.76, 1.9), rng.uniform(0.8, 3.2), rng.uniform(0.12, 0.32), rng.uniform(0.006, 0.018)
        V, F = _patch(C, s, r0, L, Wd, rng, rings=3, seg=13, lift=0.01, dome=dome, ragged=0.45, lump=0.7, r_min=1.7)
        acc.add(V, F)
    ob = acc.object(ID + '_moss_sheets', coll, M['moss'])
    _rough(ob, clod=(0.13, 0.022), grit=(0.035, 0.008), levels=1)       # cushions
    return ob


def roots(C, coll, M, scar_places):
    """Roots laid bare in the cut bank: they leave the face, run along it and go back in. Most at the scars and under
    the tall trees. Then the root wads torn out and left on the verge."""
    rng = _rng(3)
    acc = _Acc()
    places = [(s + rng.uniform(-L / 2, L / 2), rng.uniform(3.2, 4.2)) for s, r0, L, Wd in scar_places for _ in range(3)]
    more = _pick_s(rng, max(0, N_ROOTS - len(places)), dict(spruce=1.5, mossy=1.5, broadleaf=1.5, gap=0.6, fern=0.6, thicket=0.5, birch=0.6, bush=0.3), 20, 1330, gap=1.5)
    places += [(s, rng.uniform(3.0, 4.35)) for s in more]
    for s, r in places[:N_ROOTS]:
        n = 9
        L = rng.uniform(0.45, 1.7)
        t = np.linspace(0, 1, n)
        ss = s + (t - 0.5) * L * rng.choice([-1, 1])
        rr = r + rng.uniform(-0.25, 0.25) * (t - 0.5) + 0.05 * np.sin(t * rng.uniform(4, 9) + rng.uniform(0, 6))
        P = _pts(C, ss, rr)
        Nn = np.asarray(C.normal(P[:, :2], step=0.15), float).reshape(-1, 3)
        rad = rng.uniform(0.012, 0.045) * (1 - 0.55 * t)
        h = np.sin(math.pi * t) ** 0.7 * rng.uniform(0.03, 0.16) - 0.035
        P = P + Nn * (h + rad * 0.3)[:, None]
        acc.add(*_tube(P, rad, sides=6))
        if rng.uniform() < 0.4:                                     # a side root that hangs free
            k = rng.integers(2, 6)
            m = 5
            u = np.linspace(0, 1, m)
            Q = P[k] + np.outer(u, Nn[k] * rng.uniform(0.05, 0.2) + np.array([rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), -rng.uniform(0.1, 0.35)])) \
                + np.outer(np.sin(u * 3.1), rng.normal(0, 0.03, 3))
            acc.add(*_tube(Q, rad[k] * 0.6 * (1 - 0.8 * u), sides=5))
    acc.object(ID + '_roots', coll, M['root'])
    # ---- torn out and left
    wad, soil = _Acc(), _Acc()
    for s in _pick_s(rng, N_TORN_ROOTS, dict(clearcut=2.0, mossy=1.0, thicket=1.0, gap=1.0, fern=0.8, spruce=0.4), 90, 1150, gap=50):
        r = rng.uniform(2.75, 3.5)                                  # at the bank's foot: no arm reaches the tarmac
        o = _pts(C, [s], [r])[0]
        yaw = rng.uniform(0, 6.28)
        ax = np.array([math.cos(yaw), math.sin(yaw), 0.0])
        side = np.array([-ax[1], ax[0], 0.0])
        Rs = rng.uniform(0.07, 0.12)
        Ls = rng.uniform(0.3, 0.6)
        tt = np.linspace(0, 1, 6)
        core = o + np.array([0, 0, Rs * 0.8])
        stub = core + np.outer(tt, ax * Ls) + np.outer(tt ** 2, [0, 0, -Rs * 0.4])
        wad.add(*_tube(stub, Rs * np.array([1.7, 1.3, 1.05, 1.0, 0.95, 0.9]) * (1 + 0.06 * rng.normal(0, 1, 6)), sides=10))      # the butt, flared where the roots left it
        for k in range(rng.integers(10, 15)):                       # the arms of the root plate: splayed, drooping, broken off short
            a = rng.uniform(0, 6.28)
            d = -ax * rng.uniform(0.1, 0.7) + (side * math.cos(a) + np.array([0, 0, 1.0]) * math.sin(a)) * rng.uniform(0.6, 1.0)
            d /= np.linalg.norm(d)
            La = rng.uniform(0.3, 1.0)
            u = np.linspace(0, 1, 8)
            Q = core + np.outer(u, d * La) + np.outer(u ** 2, np.array([rng.normal(0, 0.15), rng.normal(0, 0.15), -rng.uniform(0.15, 0.5)])) \
                + np.outer(np.sin(u * rng.uniform(3, 8)), rng.normal(0, 0.02, 3))
            Q[:, 2] = np.maximum(Q[:, 2], o[2] + 0.01)
            ra = Rs * rng.uniform(0.25, 0.5) * (1 - 0.8 * u) + 0.004
            wad.add(*_tube(Q, ra, sides=6))
            for _ in range(rng.integers(1, 4)):                      # rootlets
                j = rng.integers(2, 7)
                w = np.linspace(0, 1, 5)
                dr = rng.normal(0, 1, 3)
                dr[2] = -abs(dr[2]) * 0.6
                Qr = Q[j] + np.outer(w, dr / np.linalg.norm(dr) * rng.uniform(0.12, 0.4)) + np.outer(w ** 2, [0, 0, -0.08])
                Qr[:, 2] = np.maximum(Qr[:, 2], o[2] + 0.004)
                wad.add(*_tube(Qr, ra[j] * 0.4 * (1 - 0.8 * w) + 0.0015, sides=4, cap=False))
        V, F = _patch(C, s - math.cos(0) * 0.0, r, rng.uniform(0.6, 1.0), rng.uniform(0.5, 0.8), rng, rings=4, seg=12, lift=0.0, dome=rng.uniform(0.1, 0.2), ragged=0.35, lump=0.6)
        soil.add(V, F)                                              # the earth that came up with it
    wad.object(ID + '_torn_roots', coll, M['root'])
    _rough(soil.object(ID + '_torn_root_soil', coll, M['soil']), clod=(0.15, 0.04), grit=(0.04, 0.015))
    return places


def ruts(C, coll, M, keepout, wet):
    """A forwarder left the road here, four times: two wheel tracks across the verge and up the bank, mud squeezed up
    at their sides, the prints of the lugs. When it rains the hollows between the lugs' bars hold a film of brown water:
    the point attribute `wetfloor` (0..1) tells the mud's material where (no plate of water hovers over the track)."""
    rng = _rng(4)
    mud = _Acc()
    floor = []
    made = []
    for i, s0 in enumerate(W.place_rows((818.0, 866.0, 903.0, 946.0))[:N_RUTS]):
        s0 += rng.uniform(-4, 4)
        ang = rng.uniform(0.45, 0.8) * rng.choice([1, 1, -1])            # the angle to the road
        half = rng.uniform(1.2, 1.4)                                    # half the machine's track
        for side in (-1, 1):
            n = int(rng.uniform(8.2, 9.3) / math.sin(abs(ang)) / 0.14)
            u = np.arange(n) * 0.14                                     # metres along the track
            cs = s0 + side * half / abs(math.sin(ang)) + u * math.cos(ang) + 0.25 * np.sin(u * 0.5 + side)
            cr = 1.75 + u * abs(math.sin(ang))
            ok = cr < R_OUT - 0.4
            cs, cr, u = cs[ok], cr[ok], u[ok]
            n = len(u)
            sm = lambda w: np.convolve(rng.normal(0, 1, n + w - 1), np.ones(w) / w, 'valid') * math.sqrt(w)
            wob = np.clip(1 + 0.3 * np.sin(u * 0.9 + rng.uniform(0, 6)) + 0.35 * sm(5), 0.25, 1.7)
            wob2 = np.clip(1 + 0.3 * np.sin(u * 0.7 + rng.uniform(0, 6)) + 0.35 * sm(5), 0.25, 1.7)
            offs = np.array([-0.70, -0.54, -0.41, -0.30, 0.0, 0.30, 0.41, 0.54, 0.70])
            prof = np.array([-0.045, 0.035, 0.095, 0.028, 0.014, 0.028, 0.095, 0.035, -0.045])
            ps, pr = -abs(math.sin(ang)), math.cos(ang)                 # across the track, in (s, r)
            wide = np.ones((n, len(offs)))
            wide[:, :3] *= (1 + 0.14 * sm(7))[:, None]                  # the squeezed-up mud is no ruled line
            wide[:, 6:] *= (1 + 0.14 * sm(7))[:, None]
            S = cs[:, None] + offs[None, :] * wide * ps
            R = cr[:, None] + offs[None, :] * wide * pr
            H = np.repeat(prof[None, :], n, axis=0)
            H[:, 1:3] *= wob[:, None]
            H[:, 6:8] *= wob2[:, None]
            bar = ((np.arange(n) // 2) % 2).astype(float)               # the lugs' bars, 28 cm apart
            bar *= np.clip(0.75 + 0.5 * sm(3), 0.15, 1.2)                # some pressed deep, some washed out
            H[:, 3:6] += bar[:, None] * 0.032 * np.array([0.6, 1.0, 0.6])[None, :]
            H[:, 4] += 0.006 * rng.normal(0, 1, n)
            ends = np.clip(u / 0.9, 0, 1) * np.clip((u[-1] - u) / 1.2, 0, 1)   # it starts and dies away, it has no cut end
            edge = np.clip((R - HW - 0.03) / 0.4, 0, 1)                 # and nothing of it lies on the tarmac
            fade = ends[:, None] * edge
            fade = fade * fade * (3 - 2 * fade)
            H = H * fade - 0.05 * (1 - fade)
            wf = np.zeros_like(H)
            flat = np.clip((cr - 1.95) / 0.3, 0, 1) * np.clip((2.9 - cr) / 0.3, 0, 1) + np.clip((cr - 4.6) / 0.5, 0, 1)   # level enough to hold water
            pool = np.clip(0.8 + 0.45 * sm(9), 0, 1) * flat * (1 - 0.5 * np.clip(bar, 0, 1)) * ends
            wf[:, 4] = pool
            wf[:, 3] = pool * np.clip(0.55 + 0.4 * sm(5), 0.1, 1.0)     # a ragged shore, not a ruled one
            wf[:, 5] = pool * np.clip(0.55 + 0.4 * sm(5), 0.1, 1.0)
            P = _pts(C, S.ravel(), R.ravel())
            P[:, 2] += H.ravel()
            k = len(offs)
            F = [(a * k + b, a * k + b + 1, (a + 1) * k + b + 1, (a + 1) * k + b) for a in range(n - 1) for b in range(k - 1)]
            mud.add(P, F)
            floor.append(wf.ravel())
            for j in range(0, n, 6):
                keepout.append((cs[j], cr[j], 0.75))
        made.append(s0)
    ob = mud.object(ID + '_ruts', coll, M['mud'])
    ob.data.attributes.new('wetfloor', 'FLOAT', 'POINT').data.foreach_set('value', np.concatenate(floor) if wet else np.zeros(len(ob.data.vertices)))
    _rough(ob, clod=(0.18, 0.038), grit=(0.045, 0.013), levels=2)
    return made


def _heap_mesh(rng, a, b, H, n_big=170, n_fine=460):
    """One brash heap: branches thrown together, lying mostly one way, their side twigs still on, on a mat of needles
    and broken twigs."""
    acc = _Acc()
    lay = rng.uniform(0, math.pi)
    seg, rings = 18, 4                                                # the mat under it
    ang = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    out = 1.0 + 0.25 * _smooth_noise(rng, seg, 4)
    V = [(0.0, 0.0, 0.3 * H)]
    for k in range(1, rings + 1):
        q = k / rings
        V += [(a * q * out[j] * math.cos(ang[j]), b * q * out[j] * math.sin(ang[j]),
               -0.03 if k == rings else 0.3 * H * (1 - q * q) * rng.uniform(0.6, 1.4)) for j in range(seg)]
    F = [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]
    for k in range(rings - 1):
        p, q = 1 + k * seg, 1 + (k + 1) * seg
        F += [(p + j, q + j, q + (j + 1) % seg, p + (j + 1) % seg) for j in range(seg)]
    acc.add(V, F)
    big = []
    for i in range(n_big):
        q = rng.uniform(0, 1) ** 0.6
        th = rng.uniform(0, 6.28)
        x, y = a * q * math.cos(th), b * q * math.sin(th)
        z = H * (1 - q ** 2) * rng.uniform(0.25, 1.0) + 0.01
        yaw = lay + rng.normal(0, 0.45)
        pitch = rng.normal(0, 0.14)
        Ls = rng.uniform(0.6, 2.4)
        rad = float(np.clip(rng.lognormal(math.log(0.007), 0.5), 0.003, 0.02))
        d = np.array([math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)])
        u = np.linspace(-0.5, 0.5, 4)
        bend = np.array([rng.normal(0, 0.06), rng.normal(0, 0.06), -abs(rng.normal(0, 0.05))]) * Ls
        P = np.array([x, y, z]) + np.outer(u, d * Ls) + np.outer(u ** 2 * 4 - 1, bend) * 0.5
        P[:, 2] = np.maximum(P[:, 2], rad)
        acc.add(*_tube(P, rad * (1.25 - 0.7 * (u + 0.5)), sides=5))
        big.append((P, d, rad))
    for i in range(n_fine):                                           # side twigs: they leave a branch at an angle, towards its thin end
        P0, d, rad = big[rng.integers(len(big))]
        k = rng.uniform(0.2, 1.0)
        o = P0[0] + (P0[-1] - P0[0]) * k
        side = np.cross(d, rng.normal(0, 1, 3))
        side /= max(np.linalg.norm(side), 1e-6)
        dd = d * rng.uniform(0.4, 0.9) + side * rng.uniform(0.4, 0.9)
        Lt = rng.uniform(0.12, 0.55)
        u = np.linspace(0, 1, 3)
        Q = o + np.outer(u, dd * Lt) + np.outer(u ** 2, [0, 0, -0.06 * Lt])
        Q[:, 2] = np.maximum(Q[:, 2], 0.003)
        acc.add(*_tube(Q, rng.uniform(0.0015, 0.0035) * (1.2 - 0.6 * u), sides=3, cap=False))
    return acc


def _instances(name, sources, pts, rots, scls, picks, coll):
    """One object that puts a chosen source on each point, turned and sized by the point's attributes (Geometry Nodes:
    stored in the file, no Python at render time). The sources are kept in a collection that is in no scene."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in pts], [], [])
    for an, kind, key, vals in (('rot', 'FLOAT_VECTOR', 'vector', np.asarray(rots, float).ravel()), ('scl', 'FLOAT', 'value', np.asarray(scls, float)),
                                ('pick', 'INT', 'value', np.asarray(picks, np.int32))):
        me.attributes.new(an, kind, 'POINT').data.foreach_set(key, vals)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    src = bpy.data.collections.new(name + '_src')
    for o in sources:
        src.objects.link(o)
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    inst, info = N.new('GeometryNodeInstanceOnPoints'), N.new('GeometryNodeCollectionInfo')
    info.inputs['Collection'].default_value = src
    info.inputs['Separate Children'].default_value = True
    info.inputs['Reset Children'].default_value = True
    inst.inputs['Pick Instance'].default_value = True
    L.new(gi.outputs[0], inst.inputs['Points'])
    L.new(info.outputs[0], inst.inputs['Instance'])
    for an, kind, sock in (('rot', 'FLOAT_VECTOR', 'Rotation'), ('scl', 'FLOAT', 'Scale'), ('pick', 'INT', 'Instance Index')):
        na = N.new('GeometryNodeInputNamedAttribute')
        na.data_type = kind
        na.inputs['Name'].default_value = an
        L.new(na.outputs[0], inst.inputs[sock])
    L.new(inst.outputs[0], go.inputs[0])
    ob.modifiers.new('instances', 'NODES').node_group = ng
    return ob


def _surface_at(co, th, z0, z1):
    """How far the surface of a mesh (its vertices co, local) reaches from its axis in direction th, between two heights."""
    a = np.arctan2(co[:, 1], co[:, 0])
    da = np.abs((a - th + math.pi) % (2 * math.pi) - math.pi)
    sel = (da < 0.22) & (co[:, 2] > z0) & (co[:, 2] < z1)
    if not sel.any():
        return None
    return float(np.percentile(np.hypot(co[sel, 0], co[sel, 1]), 80))


def brash(C, coll, M, keepout, wet, wetv):
    """Brash heaps and stumps along the clear-cut's edge (s 800 to 960), a few old mossy stumps elsewhere, and
    bracket fungi on some of the stumps."""
    rng = _rng(5)
    heaps = []
    for k in range(6):
        a, b, H = rng.uniform(1.0, 1.8), rng.uniform(0.55, 1.0), rng.uniform(0.3, 0.65)
        ob = _heap_mesh(rng, a, b, H, n_big=70, n_fine=240).object('%s_brash_heap_src%d' % (ID, k), coll, M['brash'], smooth=True)
        coll.objects.unlink(ob)                                      # a source: only its copies are in the scene
        heaps.append((ob, a, b, H))
    out = []
    pts, rots, scls, picks = [], [], [], []
    n_src = 9
    for i, s in enumerate(_pick_s(rng, N_BRASH, dict(clearcut=1.0), 800, 962, gap=3.0)):
        src, a, b, H = heaps[i % len(heaps)]
        sc = rng.uniform(0.7, 1.2)
        r = rng.uniform(1.8 + a * sc + 1.3, 9.8)                     # nothing of it reaches the tarmac
        o = src.copy()
        o.name = '%s_brash_heap_%02d' % (ID, i)
        coll.objects.link(o)
        Mw = _pose(C, s, r, yaw=rng.uniform(0, 6.28), scale=(sc, sc, sc * rng.uniform(0.7, 1.2)), upright=False)
        o.matrix_world = Mw
        keepout.append((s, r, max(a, b) * sc * 0.6))
        out.append(o)
        lay = rng.uniform(0, math.pi)
        for _ in range(BRANCHES_PER_HEAP):                           # the heap's real branches (kit individuals), as instances
            q, th = rng.uniform(0, 1) ** 0.6, rng.uniform(0, 6.28)
            Ml = Mw @ Matrix.Translation((a * q * math.cos(th) * 0.8, b * q * math.sin(th) * 0.8, H * (1 - q * q) * rng.uniform(0.1, 0.9) + 0.03)) \
                @ Matrix.Rotation(lay + rng.normal(0, 0.5), 4, 'Z') @ Matrix.Rotation(rng.normal(0, 0.2), 4, 'Y') @ Matrix.Rotation(rng.uniform(0, 6.28), 4, 'X')
            pts.append(tuple(Ml.translation))
            rots.append(tuple(Ml.to_euler('XYZ')))
            scls.append(rng.uniform(0.35, 0.8))
            picks.append(int(rng.integers(n_src)))
    branches = [under.make('branch', seed=SEED + 70 + k, wet=wetv) for k in range(n_src)]
    out.append(_instances('%s_brash_branches' % ID, [m['lods'][0] for m in branches], pts, rots, scls, picks, coll))
    stumps = [under.make('stump', seed=SEED + k, wet=wetv) for k in range(6)]
    scan = _scans('scan_stump', 2, wetv)
    stumps = [s_ for pair in zip(stumps, scan * 3) for s_ in pair] if scan else stumps      # every other one a photographed stump
    where = _pick_s(rng, N_STUMPS - 4, dict(clearcut=1.0), 802, 960, gap=4.0) + _pick_s(rng, 4, dict(mossy=1.0, thicket=1.0, gap=1.0, broadleaf=0.6), 95, 1040, gap=60)
    fung = _Acc()
    nf = 0
    for i, s in enumerate(where):
        ind = stumps[i % len(stumps)]
        src = ind['lods'][1 if ind['tris'][0] > 20000 else 0]            # a scan's second level is plenty at 3 m and 100 km/h
        r = rng.uniform(3.1, 9.0) if i % 3 else rng.uniform(4.4, 6.0)
        sc = rng.uniform(0.75, 1.25) * (0.7 if ind['tris'][0] > 20000 else 1.0)
        o = src.copy()
        o.name = '%s_stump_%02d' % (ID, i)
        coll.objects.link(o)
        o.hide_render = o.hide_viewport = False
        Mw = _pose(C, s, r, yaw=rng.uniform(0, 6.28), scale=sc, sink=0.03)
        o.matrix_world = Mw
        keepout.append((s, r, 0.45 * sc))
        out.append(o)
        if nf < N_FUNGI and i % 3 != 1:                              # brackets on the side, in a tier
            co = np.empty(len(src.data.vertices) * 3)
            src.data.vertices.foreach_get('co', co)
            co = co.reshape(-1, 3)
            top = float(co[:, 2].max())
            th0 = rng.uniform(0, 6.28)
            for j in range(rng.integers(2, 5)):
                th = th0 + rng.normal(0, 0.5)
                zc = top * rng.uniform(0.3, 0.8)
                rho = _surface_at(co, th, zc - 0.05, zc + 0.05)
                if rho is None or nf >= N_FUNGI:
                    continue
                Rf, tf = rng.uniform(0.035, 0.085), rng.uniform(0.012, 0.03)
                a = np.linspace(-math.pi / 2, math.pi / 2, 11)
                rim = np.column_stack([Rf * np.cos(a) * (1 + 0.12 * rng.normal(0, 1, 11)), Rf * 1.25 * np.sin(a), np.zeros(11) - 0.2 * tf])
                Vf = np.vstack([[[0.15 * Rf, 0, tf * 0.8]], rim, [[0.1 * Rf, 0, -tf]], rim * np.array([0.55, 0.6, 1]) + np.array([0, 0, tf * 0.55])])
                Ff = [(0, 12 + 1 + k, 12 + 2 + k) for k in range(10)] + [(12 + 1 + k, 1 + k, 2 + k, 12 + 2 + k) for k in range(10)] \
                    + [(12, 2 + k, 1 + k) for k in range(10)]
                Ml = Mw @ Matrix.Translation(((rho - 0.012) * math.cos(th), (rho - 0.012) * math.sin(th), zc)) @ Matrix.Rotation(th, 4, 'Z') \
                    @ Matrix.Rotation(rng.normal(0, 0.15), 4, 'Y')
                A = np.array(Ml)
                fung.add(Vf @ A[:3, :3].T + A[:3, 3], Ff)
                nf += 1
    fung.object(ID + '_fungi', coll, M['fungus'])
    logs = [under.make('log', seed=SEED + 40 + k, size=sz, wet=wetv) for k, sz in enumerate((2.4, 3.1, 3.6))]
    for j, s in enumerate(_pick_s(rng, N_TRUNKS, dict(clearcut=2.0, mossy=1.0, spruce=0.4), 70, 1250, gap=40)):
        o = logs[j % len(logs)]['lods'][0].copy()                    # what the felling left: a length not worth hauling
        o.name = '%s_trunk_%02d' % (ID, j)
        coll.objects.link(o)
        o.hide_render = o.hide_viewport = False
        r = rng.uniform(4.7, 8.5)
        o.matrix_world = _pose(C, s, r, yaw=rng.normal(0, 0.5), scale=rng.uniform(0.9, 1.15), sink=0.04, upright=False)
        keepout.append((s, r, 0.6))
        out.append(o)
    return out, nf


def bark(C, coll, M, wetv, key=6, n=N_BARK, first=0, rooms=None):
    """Sheets of bark the harvester stripped and the wind carried on to the verge: curled, the inner side orange."""
    rng = _rng(key)
    srcs = []
    for k in range(5):
        Rb, arc, Lb = rng.uniform(0.07, 0.2), rng.uniform(0.9, 2.6), rng.uniform(0.3, 1.1)
        na, nl = 15, 11
        a = np.linspace(-arc / 2, arc / 2, na)
        u = np.linspace(-0.5, 0.5, nl)
        A, U = np.meshgrid(a, u, indexing='ij')
        rr = Rb * (1 + 0.05 * rng.normal(0, 1, A.shape) + 0.12 * np.sin(U * rng.uniform(3, 7) + rng.uniform(0, 6)))
        X = U * Lb * (1 + 0.1 * np.sin(np.linspace(0, rng.uniform(4, 9), na) + rng.uniform(0, 6)))[:, None] + 0.008 * rng.normal(0, 1, A.shape)
        V = np.stack([X, rr * np.sin(A), Rb - rr * np.cos(A) + 0.004], -1).reshape(-1, 3)
        F = [(i * nl + j, i * nl + j + 1, (i + 1) * nl + j + 1, (i + 1) * nl + j) for i in range(na - 1) for j in range(nl - 1)]
        acc = _Acc()
        acc.add(V, F)
        ob = acc.object('%s_bark_src%d_%d' % (ID, key, k), coll, M['bark'])
        md = ob.modifiers.new('thick', 'SOLIDIFY')
        md.thickness, md.offset = 0.007, 1.0
        coll.objects.unlink(ob)
        srcs.append(ob)
    out = []
    scan = []          # the library's scanned bark is 75,000 to 118,000 triangles a piece: too dear for 30 scraps; `_scans('scan_bark', 3, wetv)` brings it back
    for i, s in enumerate(_pick_s(rng, n, rooms or dict(clearcut=2.5, spruce=0.5, gap=1.0, mossy=0.4, broadleaf=0.3), 60, 1200, gap=2.5)):
        if scan and i % 3:                                           # two of three are photographed bark, laid as it fell
            o = scan[i % len(scan)].copy()
            o.name = '%s_bark_%02d' % (ID, i + first)
            coll.objects.link(o)
            o.hide_render = o.hide_viewport = False
            o.matrix_world = _pose(C, s, rng.uniform(1.9, 2.8) if rng.uniform() < 0.55 else rng.uniform(2.8, 7.0), yaw=rng.uniform(0, 6.28),
                                   scale=rng.uniform(0.9, 1.8), sink=0.005, upright=False)
            out.append(o)
            continue
        o = srcs[i % len(srcs)].copy()
        o.name = '%s_bark_%02d' % (ID, i + first)
        coll.objects.link(o)
        r = rng.uniform(1.9, 2.8) if rng.uniform() < 0.55 else rng.uniform(2.8, 7.0)
        o.matrix_world = _pose(C, s, r, yaw=rng.uniform(0, 6.28), scale=rng.uniform(0.8, 1.3), upright=False,
                               tilt=(math.pi if rng.uniform() < 0.4 else rng.normal(0, 0.2), 0.0))
        if o.matrix_world.to_3x3().col[2][2] < 0:                    # lying on its back: lift it by its own depth
            o.matrix_world.translation.z += 0.06
        out.append(o)
    return out


def ribbons(C, coll, M):
    """Two survey ribbons, tied years ago to a thin stem at the edge of the felling, gone pale. The tails flutter."""
    rng = _rng(7)
    out = []
    for i, (s, r) in enumerate(W.place_rows(((811.5, 3.25), (449.0, 3.6)))[:N_RIBBONS]):
        o = _pts(C, [s], [r])[0]
        lean = np.array([rng.normal(0, 0.08), rng.normal(0, 0.08), 1.0])
        t = np.linspace(0, 1, 9)
        Hs = rng.uniform(1.25, 1.6)
        P = o + np.outer(t * Hs, lean) + np.outer(np.sin(t * 2.5), [0.03, -0.02, 0]) - np.array([0, 0, 0.05])
        acc = _Acc()
        acc.add(*_tube(P, 0.009 * (1 - 0.6 * t) + 0.002, sides=6))
        for k in (3, 5, 6):                                          # dead side twigs
            Q = P[k] + np.outer(np.linspace(0, 1, 4), np.array([rng.normal(0, 0.15), rng.normal(0, 0.15), 0.12]))
            acc.add(*_tube(Q, 0.003 * np.array([1, 0.8, 0.6, 0.4]), sides=4))
        acc.object('%s_ribbon_twig_%d' % (ID, i), coll, M['twig'])
        # the ribbon: a turn round the stem and two tails of different length
        k = 6
        base_p = P[k]
        V, F, Wt = [], [], []
        for tail, (Lt, yaw) in enumerate(((0.36, rng.uniform(0, 6.28)), (0.21, rng.uniform(0, 6.28)))):
            nseg = 14
            u = np.linspace(0, 1, nseg)
            out_d = np.array([math.cos(yaw), math.sin(yaw), 0.0])
            sidev = np.array([-out_d[1], out_d[0], 0.0])
            c = np.outer(1 - np.exp(-u * 3.0), out_d * 0.07) + np.outer(u, [0, 0, -Lt]) + np.outer(np.sin(u * 5.0) * u, sidev * 0.012)
            tw = u * rng.uniform(1.0, 2.5)                            # the tail twists as it hangs
            wv = np.cos(tw)[:, None] * sidev[None, :] + np.sin(tw)[:, None] * out_d[None, :]
            b0 = len(V)
            for j in range(nseg):
                V += [c[j] - wv[j] * 0.0125, c[j] + wv[j] * 0.0125]
                Wt += [u[j], u[j]]
            F += [(b0 + 2 * j, b0 + 2 * j + 1, b0 + 2 * j + 3, b0 + 2 * j + 2) for j in range(nseg - 1)]
        a = np.linspace(0, 2 * math.pi, 9)
        b0 = len(V)
        for j in range(9):                                           # the band round the stem
            V += [np.array([0.012 * math.cos(a[j]), 0.012 * math.sin(a[j]), -0.012]), np.array([0.012 * math.cos(a[j]), 0.012 * math.sin(a[j]), 0.012])]
            Wt += [0.0, 0.0]
        F += [(b0 + 2 * j, b0 + 2 * j + 1, b0 + 2 * j + 3, b0 + 2 * j + 2) for j in range(8)]
        me = bpy.data.meshes.new('%s_ribbon_%d' % (ID, i))
        me.from_pydata([tuple(map(float, v)) for v in V], [], F)
        me.update()
        me.materials.append(M['ribbon'])
        ob = bpy.data.objects.new('%s_ribbon_%d' % (ID, i), me)
        coll.objects.link(ob)
        ob.location = base_p.tolist()
        vg = ob.vertex_groups.new(name='tail')
        for vi, wgt in enumerate(Wt):
            vg.add([vi], float(wgt) ** 1.3, 'REPLACE')
        for axis, (hgt, wid, spd, off) in enumerate(((0.035, 0.22, 0.05, 0.0), (0.02, 0.13, 0.083, 11.0))):
            md = ob.modifiers.new('flutter%d' % axis, 'WAVE')            # lives in the file: frames, not Python
            md.use_x, md.use_y, md.use_cyclic = (axis == 0), (axis == 1), True
            md.use_normal = False
            md.height, md.width, md.narrowness, md.speed = hgt, wid, 3.0, spd
            md.time_offset, md.lifetime, md.damping_time = -200.0 - off, 0.0, 0.0
            md.vertex_group = 'tail'
        sm = ob.modifiers.new('thick', 'SOLIDIFY')
        sm.thickness = 0.0006
        out.append(ob)
    return out


def loose_stones(C, coll, wetv, key=8, n=N_ROAD_STONES, first=0, size=(0.8, 1.3), rooms=None):
    """Stones that rolled off the bank on to the edge of the tarmac (clear of the wheel lines)."""
    rng = _rng(key)
    src = [under.make('stone', seed=SEED + 30 + k, size=sz, wet=wetv) for k, sz in enumerate((0.07, 0.11, 0.15, 0.09))]
    out = []
    for i, s in enumerate(_pick_s(rng, n, rooms or dict(gap=1, fern=1, heath=1.5, mossy=1.5, thicket=1, clearcut=1, broadleaf=2.0, bush=1), 90, 1100, gap=25 if not first else 9)):
        ind = src[i % len(src)]
        o = ind['lods'][0].copy()
        o.name = '%s_road_stone_%02d' % (ID, i + first)
        coll.objects.link(o)
        o.hide_render = o.hide_viewport = False
        o.matrix_world = _pose(C, s, rng.uniform(1.6, 1.76) if not first else rng.uniform(1.58, 1.95), yaw=rng.uniform(0, 6.28), scale=rng.uniform(*size), sink=0.004, upright=False)
        out.append(o)
    return out


def flat_ferns(C, coll, wetv, key=9, n=N_FLAT_FERNS, first=0):
    """Ferns pressed flat: where something drove over the verge's edge or lay on it."""
    rng = _rng(key)
    src = [under.make('fern', seed=SEED + 60 + k, trodden=tr, wet=wetv) for k, tr in enumerate((1.0, 0.85, 0.7))]
    out = []
    for i, s in enumerate(_pick_s(rng, n, dict(fern=2.0, gap=1, mossy=1.5, thicket=1, clearcut=1, broadleaf=0.7, birch=0.6), 95, 1100, gap=6)):
        o = src[i % len(src)]['lods'][0].copy()
        o.name = '%s_fern_flat_%02d' % (ID, i + first)
        coll.objects.link(o)
        o.hide_render = o.hide_viewport = False
        o.matrix_world = _pose(C, s, rng.uniform(2.5, 3.6), yaw=rng.normal(0, 0.5), scale=rng.uniform(0.9, 1.3), sink=0.02, upright=False)
        out.append(o)
    return out


N_WASH_STEP = (3.0, 22.0)               # metres between two fans of silt or needles on the tarmac's edge
N_SLIPS2 = 10                           # more slips of the bank (4 of 10 reach the verge and the tarmac)
SLIPS2_FROM = 640.0
N_BARK2, N_ROAD_STONES2, N_FLAT_FERNS2 = 22, 14, 16


def edge_wash(C, coll, M):
    """The tarmac's edge is no ruled line. Rain carries silt off the verge and needles off the trees and leaves them on
    the edge of the road in thin fans and long tongues, matt on the shining tarmac; some are moss by now. Clear of the
    wheel lines: nothing reaches farther than 0.6 m on to the road."""
    rng = _rng(21)
    acc = dict(silt=_Acc(), needlemat=_Acc(), moss=_Acc())
    n, s = 0, 30.0
    end = min(C.length - 30.0, 1340.0)
    while s < end:
        L = float(np.clip(rng.lognormal(math.log(2.2), 0.6), 0.6, 9.0))
        Wd = rng.uniform(0.22, 0.75) * (1.0 if L < 4.0 else 1.25)
        r0 = HW - 0.02 + rng.uniform(-0.16, 0.12)
        V, F = _patch(C, s, r0, L, Wd, rng, rings=4, seg=18, lift=0.006, dome=rng.uniform(0.006, 0.02), ragged=0.5, lump=0.6, r_min=HW - 0.62)
        u = rng.uniform()
        hab = _room_of(s)
        kind = 'moss' if u < 0.12 else ('needlemat' if u < (0.75 if hab in ('spruce', 'mossy', 'thicket') else 0.3) else 'silt')
        acc[kind].add(V, F)
        n += 1
        s += rng.uniform(*N_WASH_STEP)
    for kind, a in acc.items():
        _rough(a.object('%s_edge_%s' % (ID, kind), coll, M[kind]), clod=(0.3, 0.008), grit=(0.03, 0.004), levels=1)
    return n


def more_slips(C, coll, M, keepout):
    """More places where the bank has slipped, in the stretch the film drives: bare soil on the face with the clods
    that came down, and at four of them the bank lies on the verge with its toe on the tarmac."""
    rng = _rng(22)
    acc = _Acc()
    for i, s in enumerate(_pick_s(rng, N_SLIPS2, dict(gap=1.5, fern=1.5, bush=1.2, heath=1.2, thicket=1.0, birch=1.0, mossy=1.5, clearcut=1.0, spruce=0.6), SLIPS2_FROM, 1100, gap=22)):
        L = rng.uniform(1.8, 4.6)
        V, F = _patch(C, s, rng.uniform(3.4, 3.7), L, rng.uniform(1.2, 1.7), rng, rings=6, seg=26, lift=0.02, dome=0.035, ragged=0.4, lump=0.8, r_min=2.75, r_max=4.5)
        acc.add(V, F)
        keepout.append((s, 3.55, L * 0.42))
        if i % 5 < 2:                                                   # onto the verge
            V, F = _patch(C, s + rng.uniform(-0.3, 0.3), 2.4, L * 0.9, 1.5, rng, rings=7, seg=28, lift=0.01, dome=rng.uniform(0.07, 0.13), ragged=0.45, lump=0.4, r_min=1.55)
            acc.add(V, F)
            keepout.append((s, 2.42, L * 0.38))
        for _ in range(int(rng.integers(3, 8))):
            cs, cr, cl = s + rng.uniform(-L / 2, L / 2), rng.uniform(1.7, 3.0), rng.uniform(0.1, 0.34)
            V, F = _patch(C, cs, cr, cl, cl * rng.uniform(0.6, 1.0), rng, rings=3, seg=9, lift=0.0, dome=cl * 0.22, ragged=0.3, lump=0.5)
            acc.add(V, F)
    _rough(acc.object(ID + '_slips2', coll, M['soil']), clod=(0.25, 0.05), grit=(0.06, 0.02))
    return N_SLIPS2


# ================================================================== the instanced cover
def _scans(kind, n, wetv, first=0):
    """Up to n different scanned individuals of a kind from the library (scene/assets, CC0); none where it is not there."""
    out, seen = [], set()
    for i in range(first, first + n * 3):
        try:
            m = under.make(kind, seed=i, wet=wetv)
        except Exception as e:                                          # no library on this machine: the made kinds stand alone
            print('VERGER no scan %s: %s' % (kind, e), flush=True)
            break
        if m['name'] not in seen:
            seen.add(m['name'])
            out.append(m)
        if len(out) >= n:
            break
    return out


def individuals(wetv):
    """The individuals of every layer (kit/flora/under.py): 3 to 8 of each kind, wet or dry as the weather says."""
    mk = under.make
    I = {}
    I['turf'] = [mk('turf', seed=SEED + i, wet=wetv, dry=d) for i, d in enumerate((0.0, 0.05, 0.1, 0.2, 0.0, 0.3))]
    I['rank'] = dict(
        tussock=([mk('tussock', seed=SEED + i, size=sz, wet=wetv, dry=d) for i, (sz, d) in enumerate(((0.28, 0.0), (0.36, 0.1), (0.45, 0.2), (0.32, 0.3), (0.5, 0.05), (0.4, 0.4)))], 3.0),
        seedgrass=([mk('seedgrass', seed=SEED + i, wet=wetv, dry=d) for i, d in enumerate((0.1, 0.25, 0.4, 0.15))], 2.0),
        rush=([mk('rush', seed=SEED + i, size=sz, wet=wetv, dry=0.3) for i, sz in enumerate((0.45, 0.55, 0.65))], 0.5))
    I['dead'] = [mk('tussock', seed=SEED + 20 + i, size=sz, wet=wetv, dry=1.0) for i, sz in enumerate((0.3, 0.42, 0.5))] \
        + [mk('seedgrass', seed=SEED + 20 + i, wet=wetv, dry=1.0) for i in range(2)]
    I['fern'] = dict(
        fern=([mk('fern', seed=SEED + i, wet=wetv) for i in range(6)], 3.0),
        bracken=([mk('bracken', seed=SEED + i, wet=wetv, season='summer') for i in range(4)], 0.5))
    I['oldbracken'] = [mk('deadbracken', seed=SEED + i, wet=wetv) for i in range(3)]      # collapsed fronds: only well back from the road
    I['heath'] = dict(
        heather=([mk('heather', seed=SEED + i, wet=wetv) for i in range(6)], 3.0),
        bilberry=([mk('bilberry', seed=SEED + i, wet=wetv) for i in range(4)], 1.4))
    I['moss'] = [mk('moss', seed=SEED + i, size=sz, wet=wetv) for i, sz in enumerate((0.15, 0.22, 0.3, 0.4, 0.26, 0.18))]
    I['needles'] = dict(
        needles=([mk('needles', seed=SEED + i, wet=wetv) for i in range(5)], 4.0),
        cone=([mk('cone_spruce', seed=SEED + i, wet=wetv) for i in range(5)], 0.8))
    I['birchleaf'] = [mk('litter_birch', seed=SEED + i, wet=wetv) for i in range(6)]
    I['oakleaf'] = dict(
        oak=([mk('litter_oak', seed=SEED + i, wet=wetv) for i in range(4)], 2.0),
        beech=([mk('litter_beech', seed=SEED + i, wet=wetv) for i in range(4)], 1.5))
    I['twig'] = [mk('twig', seed=SEED + i, wet=wetv) for i in range(8)]
    I['branch'] = dict(
        branch=([mk('branch', seed=SEED + i, wet=wetv) for i in range(7)], 4.0),
        scanbranch=(_scans('scan_branch', 3, wetv), 1.5),
        log=([mk('log', seed=SEED + i, size=sz, wet=wetv) for i, sz in enumerate((1.6, 2.2, 2.8))], 0.5))      # s7: no log longer than the band keeps off the tarmac
    I['stone'] = dict(
        stone=([mk('stone', seed=SEED + i, size=sz, wet=wetv) for i, sz in enumerate((0.08, 0.12, 0.17, 0.1))], 2.0),
        scanstone=(_scans('scan_stone', 2, wetv, first=1), 2.0))
    rocks = _scans('scan_rock', 3, wetv)                                               # photographed rock: angular, lichened (made ones read as eggs)
    I['boulder'] = rocks if rocks else [mk('boulder', seed=SEED + i, size=2.0, wet=wetv, moss=0.6) for i in range(4)]
    I['seedling'] = [mk('seedling_conifer', seed=SEED + i, size=sz, wet=wetv) for i, sz in enumerate((0.2, 0.3, 0.42, 0.55, 0.68, 0.8, 0.95, 0.35))]
    I['bush'] = dict(
        bush=([mk('bush', seed=SEED + i, size=sz, wet=wetv) for i, sz in enumerate((0.9, 1.3, 1.7, 2.2, 1.1))], 3.0),
        shrub=(_scans('scan_shrub', 3, wetv), 1.2),
        bramble=([mk('bramble', seed=SEED + i, wet=wetv) for i in range(2)], 0.6))
    I['stalks'] = [mk('stalks', seed=SEED + i, wet=wetv) for i in range(4)]

    I['strip'] = [mk('turf', seed=SEED + 40 + i, wet=wetv, dry=0.0) for i in range(8)]
    I['scrub'] = dict(
        fern=([mk('fern', seed=SEED + 40 + i, wet=wetv) for i in range(6)], 2.0),
        bracken=([mk('bracken', seed=SEED + 40 + i, wet=wetv, season='summer') for i in range(5)], 1.4),
        bilberry=([mk('bilberry', seed=SEED + 40 + i, wet=wetv) for i in range(5)], 1.0),
        nettle=([mk('nettle', seed=SEED + 40 + i, wet=wetv) for i in range(4)], 0.7),
        tussock=([mk('tussock', seed=SEED + 40 + i, wet=wetv, dry=0.1) for i in range(5)], 0.9),
        sapling=([mk('seedling_broadleaf', seed=SEED + 40 + i, wet=wetv) for i in range(4)], 0.5))
    I['scrubnear'] = {k: v for k, v in I['scrub'].items() if k != 'bracken'}
    I['bushes'] = dict(
        bush=([mk('bush', seed=SEED + 40 + i, size=sz, wet=wetv, season='summer') for i, sz in enumerate((1.2, 1.6, 2.0, 2.4, 1.4, 1.8))], 3.0),
        shrub=(_scans('scan_shrub', 3, wetv), 0.8),
        bramble=([mk('bramble', seed=SEED + 40 + i, size=0.7, wet=wetv) for i in range(3)], 0.6))
    I['skirt'] = [trees.make('spruce_sapling', seed=SEED + 40 + i, height=h, wet=wetv) for i, h in enumerate((1.3, 1.8, 2.3, 2.8, 1.5, 2.0))]
    I['backspruce'] = I['skirt']
    I['rust'] = dict(
        bracken=([mk('bracken', seed=SEED + 60 + i, wet=wetv, season='autumn') for i in range(4)], 1.7),
        old=([mk('deadbracken', seed=SEED + 60 + i, wet=wetv) for i in range(3)], 1.5))      # as much lying as standing
    _cast(I['rust']['bracken'][0] + I['rust']['old'][0], 0.4, 'rust')
    I['edgegrass'] = dict(
        tussock=([mk('tussock', seed=SEED + 80 + i, size=sz, wet=wetv, dry=d) for i, (sz, d) in enumerate(((0.3, 0.0), (0.38, 0.1), (0.46, 0.15), (0.34, 0.05), (0.5, 0.1), (0.42, 0.2)))], 2.0),
        seedgrass=([mk('seedgrass', seed=SEED + 80 + i, wet=wetv, dry=d) for i, d in enumerate((0.05, 0.1, 0.0, 0.2, 0.3))], 1.5))
    I['hedge'] = dict(
        bush=([mk('bush', seed=SEED + 100 + i, size=sz, wet=wetv, season='summer') for i, sz in enumerate((1.8, 2.2, 2.6, 3.0, 2.0, 2.4))], 2.0),
        spruce=([trees.make('spruce_sapling', seed=SEED + 120 + i, height=h, wet=wetv) for i, h in enumerate((1.6, 2.2, 2.8, 3.2, 1.9, 2.5))], 2.0),
        bramble=(I['bushes']['bramble'][0], 0.3))
    I['backbush'] = I['hedge']
    I['yshrub'] = dict(
        yg=([mk('bush', seed=SEED + 300 + i, size=sz, wet=wetv, season='summer') for i, sz in enumerate((0.9, 1.3, 1.7, 2.1, 1.1, 1.5))], 3.0),
        turned=([mk('bush', seed=SEED + 320 + i, size=sz, wet=wetv, season='autumn') for i, sz in enumerate((0.8, 1.2, 1.6))], 0.5))
    _cast(I['yshrub']['yg'][0], 0.0, 'yg', RG_TINT, DEEP_ALPHA)                # s7: green (was the yellow-green cast)
    I['yshrublow'] = dict(
        yg=([mk('bush', seed=SEED + 340 + i, size=sz, wet=wetv, season='summer') for i, sz in enumerate((0.5, 0.65, 0.8, 0.95, 0.6))], 3.0),
        turned=([mk('bush', seed=SEED + 360 + i, size=sz, wet=wetv, season='autumn') for i, sz in enumerate((0.5, 0.7, 0.9))], 0.5))
    _cast(I['yshrublow']['yg'][0], 0.0, 'ygl', RGL_TINT, DEEP_ALPHA)
    I['closeshrub'] = dict(
        g=([mk('bush', seed=SEED + 380 + i, size=sz, wet=wetv, season='summer') for i, sz in enumerate((1.0, 1.35, 1.75, 2.15, 1.2, 1.55))], 3.0),
        turned=([mk('bush', seed=SEED + 400 + i, size=sz, wet=wetv, season='autumn') for i, sz in enumerate((0.85, 1.25))], 0.25))
    _cast(I['closeshrub']['g'][0], 0.0, 'rg', RG_TINT, DEEP_ALPHA)
    _cast(I['closeshrub']['turned'][0], 0.25, 'rgt')
    _cast(I['yshrublow']['turned'][0] + I['yshrub']['turned'][0], 0.25, 'ygt')      # a turned shrub in the rain: rust brown, not orange
    _cast(I['bushes']['bush'][0] + I['hedge']['bush'][0], 0.0, 'leaf', LEAF_TINT)

    def some(kind, n, first, **kw):                                     # a kind this kit may not have: then the layer does without it
        try:
            return [mk(kind, seed=SEED + first + i, wet=wetv, **kw) for i in range(n)]
        except Exception as e:
            print('VERGER no %s: %s' % (kind, e), flush=True)
            return []
    I['tawny'] = dict(                                                  # straw, tan and gold: sward has wide blades that still read from a car
        tussock=([mk('tussock', seed=SEED + 140 + i, size=sz, wet=wetv, dry=d) for i, (sz, d) in enumerate(((0.3, 1.0), (0.4, 0.85), (0.5, 1.0), (0.36, 0.7), (0.46, 0.95), (0.55, 0.8)))], 2.0),
        seedgrass=([mk('seedgrass', seed=SEED + 140 + i, wet=wetv, dry=d) for i, d in enumerate((1.0, 0.8, 0.9, 0.7, 1.0))], 1.6))
    I['tawnysward'] = some('sward', 6, 130, size=0.5, across=1.1, dry=0.9, tawny=0.35) or some('sward', 5, 130, dry=0.9, tawny=0.35) or I['tawny']['tussock'][0]      # 1.1 m patches: their blades hang over the tarmac's edge by a hand at most
    I['bare'] = dict(
        bare=([mk('bush', seed=SEED + 230 + i, size=sz, wet=wetv, season='winter') for i, sz in enumerate((1.3, 1.8, 2.3, 1.6))], 2.0),
        turned=([mk('bush', seed=SEED + 240 + i, size=sz, wet=wetv, season='autumn') for i, sz in enumerate((1.2, 1.7, 2.1))], 0.4))
    I['weeds'] = dict(
        dock=(some('dock', 4, 160), 1.5),
        umbel=(some('umbel', 4, 170, season='autumn'), 1.0),
        stalks=([mk('stalks', seed=SEED + 180 + i, wet=wetv) for i in range(4)], 1.3))
    I['rushes'] = [mk('rush', seed=SEED + 190 + i, size=sz, wet=wetv, dry=d) for i, (sz, d) in enumerate(((0.5, 0.2), (0.65, 0.35), (0.8, 0.25), (0.95, 0.4), (0.6, 0.5)))]


    deep_low = [mk('bush', seed=SEED + 640 + i, size=sz, wet=wetv, season='summer') for i, sz in enumerate((0.4, 0.55, 0.7, 0.9))]
    deep_tus = [mk('tussock', seed=SEED + 600 + i, size=sz, wet=wetv, dry=0.0) for i, sz in enumerate((0.26, 0.34, 0.42, 0.5, 0.3))]
    deep_seed = [mk('seedgrass', seed=SEED + 610 + i, wet=wetv, dry=d) for i, d in enumerate((0.0, 0.05, 0.1))]
    deep_fern = [mk('fern', seed=SEED + 620 + i, wet=wetv) for i in range(4)]
    deep_bil = [mk('bilberry', seed=SEED + 630 + i, wet=wetv) for i in range(4)]
    _cast(deep_low, 0.0, 'dgl', DEEP_TINT, DEEP_ALPHA)
    _cast(deep_tus + deep_seed, 0.0, 'dg', GRASS_DEEP, 0.75)      # grass keeps more of its light: at 12.5 s the first cast read grey
    _cast(deep_fern + deep_bil, 0.0, 'dgf', FERN_DEEP, 0.75)
    I['browbush'] = dict(
        bush=([mk('bush', seed=SEED + 500 + i, size=sz, wet=wetv, season='summer') for i, sz in enumerate((1.5, 1.9, 2.3, 2.8, 1.7, 2.1))], 3.0),
        spruce=(I['skirt'][:4], 0.8),
        turned=(I['yshrub']['turned'][0], 0.3))
    _cast(I['browbush']['bush'][0], 0.0, 'bb', DEEP_TINT, DEEP_ALPHA)
    I['deepgrass'] = dict(tussock=(deep_tus, 2.4), seedgrass=(deep_seed, 0.7))
    I['deeplow'] = dict(fern=(deep_fern, 1.3), bilberry=(deep_bil, 1.0), low=(deep_low, 0.9))
    I['edgelitter'] = dict(
        birch=([mk('litter_birch', seed=SEED + 200 + i, wet=wetv) for i in range(4)], 1.6),
        beech=([mk('litter_beech', seed=SEED + 200 + i, wet=wetv) for i in range(3)], 0.7),
        needles=([mk('needles', seed=SEED + 200 + i, wet=wetv) for i in range(4)], 1.5),
        twig=([mk('twig', seed=SEED + 200 + i, wet=wetv) for i in range(4)], 0.5))
    return I


BOUNDS = (W.PLACES['line_box'][0] - 12.0 - (W.ROAD_WIDTH / 2.0 - 1.8), W.PLACES['line_box'][1] - 9.0 - (W.ROAD_WIDTH / 2.0 - 1.8), W.PLACES['line_box'][2] + 10.0 + (W.ROAD_WIDTH / 2.0 - 1.8), W.PLACES['line_box'][3] + 12.0 + (W.ROAD_WIDTH / 2.0 - 1.8))
MASK_CELL = 0.2


TALL_OFF = (227.0, 239.0)


def _mask(xyzr):
    """A map of the strip (row 0 in the south) that is 0 inside the circles (x, y, z, r) and 1 elsewhere: where plants
    may stand. A painted rule reads it in no time; a rule of distances to hundreds of points took 20 s a layer."""
    x0, y0, x1, y1 = BOUNDS
    nx, ny = int((x1 - x0) / MASK_CELL), int((y1 - y0) / MASK_CELL)
    m = np.ones((ny, nx), np.float32)
    for x, y, _z, r in np.asarray(xyzr, float).reshape(-1, 4):
        i0, i1 = max(0, int((x - r - x0) / MASK_CELL)), min(nx, int((x + r - x0) / MASK_CELL) + 2)
        j0, j1 = max(0, int((y - r - y0) / MASK_CELL)), min(ny, int((y + r - y0) / MASK_CELL) + 2)
        if i1 <= i0 or j1 <= j0:
            continue
        X = x0 + (np.arange(i0, i1) + 0.5) * MASK_CELL
        Y = y0 + (np.arange(j0, j1) + 0.5) * MASK_CELL
        inside = (X[None, :] - x) ** 2 + (Y[:, None] - y) ** 2 < r * r
        m[j0:j1, i0:i1][inside] = 0.0
    return m


def _noise_map(seed, big, small, opn, cell=0.5):
    """Clumps and clearings as a painted map (mean 1): smooth noise at two sizes (metres), a share `opn` of the ground
    left empty. The kit's own noise rule costs 15 s for a dense layer of this strip; a map costs 0.2 s."""
    x0, y0, x1, y1 = BOUNDS
    nx, ny = int((x1 - x0) / cell), int((y1 - y0) / cell)
    rng = np.random.default_rng([SEED, 77, int(seed)])
    fy, fx = np.fft.fftfreq(ny, d=cell)[:, None], np.fft.rfftfreq(nx, d=cell)[None, :]

    def smooth(scale):
        f = np.fft.irfft2(np.fft.rfft2(rng.normal(0, 1, (ny, nx))) * np.exp(-2 * (math.pi * scale * 0.3) ** 2 * (fx ** 2 + fy ** 2)), s=(ny, nx))
        return f / f.std()
    n = 0.8 * smooth(big) + 0.55 * smooth(small)
    u = 0.5 * (1 + np.tanh(0.9 * n / n.std()))
    f = np.clip((u - opn) / (1 - opn), 0, 1) ** 0.6
    return (f / f.mean()).astype(np.float32)


def _cast(inds, amount, tag, tint=None, alpha=None):
    """individuals of a layer weathered towards a grey brown and / or given a cast, as region_vergel does it:
    each level of detail gets its own copy of the mesh with its vertex colours changed; nothing else is touched."""
    done = 0
    for n, ind in enumerate(inds):
        for k, ob in enumerate(ind.get('lods', ()) if isinstance(ind, dict) else ()):
            try:
                me = ob.data.copy()
                me.name = '%s_%s_%d_%d' % (ID, tag, n, k)
                for att in me.color_attributes:
                    m = len(att.data)
                    col = np.empty(m * 4, 'f')
                    att.data.foreach_get('color', col)
                    col = col.reshape(m, 4)
                    if amount > 0.0:
                        lum = (0.3 * col[:, 0] + 0.55 * col[:, 1] + 0.15 * col[:, 2])[:, None]
                        col[:, :3] = col[:, :3] * (1.0 - amount) + lum * np.array([1.1, 1.0, 0.88], 'f') * 0.4 * amount
                        col[:, 3] *= 0.55                                 # sodden, not bleached (the kit's material pales a frond by its alpha)
                    if tint is not None:
                        col[:, :3] = np.clip(col[:, :3] * np.asarray(tint, 'f'), 0.0, 1.0)
                    if alpha is not None:
                        col[:, 3] *= alpha
                    att.data.foreach_set('color', col.ravel())
                me.update()
                ob.data = me
                done += 1
            except Exception as e:
                print('VERGER cast: %s left as it is (%s)' % (ob.name, str(e)[:80]), flush=True)
    print('VERGER cast %s: %d meshes of %d individuals' % (tag, done, len(inds)), flush=True)


def _room_rule(C, weights):
    rule = None
    for s0, s1, hab in (RUST_ROOMS if 'rust' in weights else STRAW_ROOMS if 'clipgreen' in weights else GREEN_ROOMS if 'sprucegreen' in weights else PLANT_ROOMS):
        w = float(weights.get(hab, weights.get(LIKE_R.get(hab), 0.0)))
        if w > 0:
            term = w * scatter.along(C, s0, min(s1, C.length))
            rule = term if rule is None else rule + term
    return rule


def fields(C, coll, wetv, keepout_xyzr, marks_xyzr):
    """One instancing object per layer of LAYERS, placed by rules: a band across the strip, the rooms along it,
    clumps and clearings, and nothing through a scar, a rut, a heap, a stump or a thing of FURNI."""
    G = scatter.Ground(C, bounds=BOUNDS)
    import time
    t0 = time.time()
    mask_marks = scatter.painted(_mask(marks_xyzr), BOUNDS, outside=1.0)
    mask_all = scatter.painted(_mask(np.vstack([marks_xyzr, keepout_xyzr])), BOUNDS, outside=1.0)
    tall_marks = np.array(marks_xyzr, float).reshape(-1, 4).copy()
    tall_marks[:, 3] += 1.2
    Kt = np.array([(s_, HW + 0.9, 1.05) for s_ in np.arange(TALL_OFF[0], TALL_OFF[1] + 0.5, 1.0)], float)
    tall_off = np.column_stack([_pts(C, Kt[:, 0], Kt[:, 1]), Kt[:, 2]])
    mask_tall = scatter.painted(_mask(np.vstack([tall_marks, keepout_xyzr, tall_off])), BOUNDS, outside=1.0)
    I = individuals(wetv)
    t0 = _tick('  individuals', t0)
    out = {}
    for li, (name, Ld) in enumerate(LAYERS.items()):
        big, small, opn = Ld['noise']
        rule = Ld['per_m2'] * scatter.band(C, [(W.place_d(a_, 0.0), W.place_d(b_, 0.0), f_) for a_, b_, f_ in Ld['band']], fade=Ld['fade'], side='right') * _room_rule(C, Ld['rooms']) \
            * scatter.painted(_noise_map(li, big, small, opn), BOUNDS, outside=1.0)
        r_in, r_out = min(b_[0] for b_ in Ld['band']), max(b_[1] for b_ in Ld['band'])
        zone = scatter.along(C, 2.0, C.length - 2.0, -W.place_d(min(R_OUT, r_out + Ld['fade']), 0.0), -W.place_d(r_in - Ld['fade'], 0.0))
        small_thing = name in ('needles', 'birchleaf', 'oakleaf', 'twig', 'moss', 'edgelitter', 'edgegrit')
        rule = rule * (mask_marks if small_thing else (mask_tall if name in ('hedge', 'bushes', 'skirt', 'backspruce', 'backbush', 'bare', 'yshrub', 'closeshrub', 'browbush') else mask_all))
        kw = dict(turf=dict(align=1.0, sink=0.01, lean=4), rank=dict(align=0.6, sink=0.03, lean=7, spacing=0.3), dead=dict(align=0.6, sink=0.03, lean=12),
                  fern=dict(align=0.6, sink=0.03, lean=8, spacing=0.35), heath=dict(align=0.7, sink=0.04, lean=6), moss=dict(align=1.0, sink=0.028, lean=0),
                  needles=dict(align=1.0, sink=0.0, lean=0), birchleaf=dict(align=1.0, sink=0.0, lean=0), oakleaf=dict(align=1.0, sink=0.0, lean=0),
                  twig=dict(align=1.0, sink=0.0, lean=3), branch=dict(align=1.0, sink=0.02, lean=6), stone=dict(align=0.8, sink=0.07, lean=25),
                  boulder=dict(align=0.5, sink=0.55, lean=14, spacing=1.2), oldbracken=dict(align=1.0, sink=0.02, lean=4),
                  seedling=dict(align=0.1, sink=0.03, lean=6, spacing=0.4), bush=dict(align=0.0, sink=0.08, lean=5, spacing=1.5),
                  stalks=dict(align=0.2, sink=0.02, lean=10),
                  strip=dict(align=1.0, sink=0.012, lean=6), scrub=dict(align=0.4, sink=0.02, lean=8), bushes=dict(align=0.0, sink=0.06, lean=5, spacing=0.8),
                  skirt=dict(align=0.0, sink=0.05, lean=3, spacing=1.5), backspruce=dict(align=0.0, sink=0.05, lean=3, spacing=1.5),
                  rust=dict(align=0.6, sink=0.03, lean=10), edgegrass=dict(align=0.7, sink=0.02, lean=8, spacing=0.25),
                  hedge=dict(align=0.0, sink=0.06, lean=5, spacing=0.9), backbush=dict(align=0.0, sink=0.06, lean=5, spacing=0.9),
                  tawny=dict(align=0.6, sink=0.03, lean=14), tawnysward=dict(align=0.8, sink=0.03, lean=6, spacing=0.6), weeds=dict(align=0.2, sink=0.03, lean=12, spacing=0.5), rushes=dict(align=0.4, sink=0.04, lean=8, spacing=0.4),
                  edgelitter=dict(align=1.0, sink=0.0, lean=0), bare=dict(align=0.0, sink=0.06, lean=9, spacing=1.0), yshrub=dict(align=0.0, sink=0.06, lean=5, spacing=0.7), yshrublow=dict(align=0.0, sink=0.04, lean=6, spacing=0.5), closeshrub=dict(align=0.0, sink=0.06, lean=5, spacing=0.8),
                  scrubnear=dict(align=0.4, sink=0.02, lean=8), browbush=dict(align=0.0, sink=0.06, lean=6, spacing=0.9),
                  deepgrass=dict(align=0.7, sink=0.02, lean=8, spacing=0.25), deeplow=dict(align=0.5, sink=0.03, lean=8, spacing=0.4))[name]
        src = I[name]
        if isinstance(src, dict):                                       # kinds with weights
            src = [dict(name=k_, of=v_[0], weight=v_[1]) for k_, v_ in src.items() if v_[0]]
        ob = scatter.field('%s_%s' % (ID, name), src, G, rule, zone=zone, course=C, seed=SEED, layer='%s_%s' % (ID, name),
                           size=Ld['size'], collection=coll, **kw)
        out[name] = ob
        t0 = _tick('  ' + name + ' %d' % len(ob.data.vertices), t0)
    return out


NOD = dict(rank=0.2, edgegrass=0.2, tawnysward=0.22, tawny=0.2, dead=0.22, rushes=0.14, fern=0.16, scrub=0.14, rust=0.14, weeds=0.12, stalks=0.12, heath=0.07,
           oldbracken=0.1, seedling=0.06, bushes=0.045, hedge=0.04, bare=0.05, bush=0.045, backbush=0.04, skirt=0.03, backspruce=0.03, yshrub=0.045, yshrublow=0.06, closeshrub=0.045,
           scrubnear=0.14, browbush=0.045, deepgrass=0.2, deeplow=0.15)


def nod(F):
    """Grass, ferns and weeds nod, bushes rock a little: every plant of these layers turns about its own root by an
    angle read from a noise that drifts with Scene Time (patches of about 3 m, a swing in one to two seconds; the
    number is the largest lean in radians, the usual one is half of it). Measured before this: the kit's sway turned
    the plants of these layers by under 0.1 degree. Geometry Nodes only: it lives in the file, no Python at render time.
    The nod is left out of the motion blur (the car's own speed is the blur here; a tip moves 2 mm in a frame)."""
    ng = bpy.data.node_groups.new(ID + '_nod', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    amp = ng.interface.new_socket('Amplitude', in_out='INPUT', socket_type='NodeSocketFloat')
    amp.default_value = 0.1
    N, L = ng.nodes, ng.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    tm, pos = N.new('GeometryNodeInputSceneTime'), N.new('GeometryNodeInputPosition')
    w = N.new('ShaderNodeMath')
    w.operation = 'MULTIPLY'
    w.inputs[1].default_value = 0.55
    L.new(tm.outputs['Seconds'], w.inputs[0])
    nz = N.new('ShaderNodeTexNoise')
    nz.noise_dimensions = '4D'
    nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 0.3, 2.0
    L.new(pos.outputs[0], nz.inputs['Vector'])
    L.new(w.outputs[0], nz.inputs['W'])
    sub = N.new('ShaderNodeVectorMath')
    sub.operation = 'SUBTRACT'
    sub.inputs[1].default_value = (0.5, 0.5, 0.5)
    L.new(nz.outputs['Color'], sub.inputs[0])
    sca = N.new('ShaderNodeVectorMath')
    sca.operation = 'SCALE'
    L.new(sub.outputs[0], sca.inputs[0])
    L.new(gi.outputs['Amplitude'], sca.inputs['Scale'])
    flat = N.new('ShaderNodeVectorMath')
    flat.operation = 'MULTIPLY'
    flat.inputs[1].default_value = (2.0, 2.0, 0.0)                    # lean, no spin
    L.new(sca.outputs[0], flat.inputs[0])
    e2r = N.new('FunctionNodeEulerToRotation')
    L.new(flat.outputs[0], e2r.inputs[0])
    rot = N.new('GeometryNodeRotateInstances')
    rot.inputs['Local Space'].default_value = True
    L.new(gi.outputs[0], rot.inputs['Instances'])
    L.new(e2r.outputs[0], rot.inputs['Rotation'])
    L.new(rot.outputs[0], go.inputs[0])
    n = 0
    for name, a in NOD.items():
        o = F.get(name)
        if o is None:
            continue
        md = o.modifiers.new(ID + '_nod', 'NODES')
        md.node_group = ng
        md[amp.identifier] = float(a)
        o.cycles.use_motion_blur = False
        n += 1
    return n


# ================================================================== build
def _tick(what, t0):
    import time
    print('VERGER %-12s %.1f s' % (what, time.time() - t0), flush=True)
    return time.time()


def build():
    import time
    t0 = time.time()
    C = base.course_of()
    coll = _coll()
    wet = bool(base.wet())
    wetv = 0.7 if wet else 0.0
    global PLANT_ROOMS, RUST_ROOMS, STRAW_ROOMS, GREEN_ROOMS
    PLANT_ROOMS, RUST_ROOMS, src, STRAW_ROOMS = _clip_rooms()
    GREEN_ROOMS = PLANT_ROOMS
    try:
        s_of = _clip_s()[0]
        ga, gb = round(s_of(CLIP_GREEN[0]) + CLIP_LEAD, 1), round(s_of(CLIP_GREEN[1]) + CLIP_LEAD, 1)
        rows = []
        for s0, s1, hab in PLANT_ROOMS:
            if hab == 'spruce' and s0 < gb and s1 > ga:
                rows += [r for r in ((s0, max(s0, ga), 'spruce'), (max(s0, ga), min(s1, gb), 'sprucegreen'), (min(s1, gb), s1, 'spruce')) if r[1] > r[0]]
            else:
                rows.append((s0, s1, hab))
        GREEN_ROOMS = tuple(rows)
    except Exception as e:
        print('VERGER green rooms left as the plant rooms: %s' % e, flush=True)
    print('VERGER green rooms: %s' % ([r for r in GREEN_ROOMS if r[2] == 'sprucegreen'],), flush=True)
    print('VERGER plant rooms along the course, stations from %s: %s; rust %s' % (src, PLANT_ROOMS, [r[:2] for r in RUST_ROOMS if r[2] == 'rust']), flush=True)
    M = materials(wet)
    ground_fallback(C, coll, M)
    t0 = _tick('ground', t0)
    keep = []                                                           # (s, r, radius): where no plant may stand
    scar_places = scars(C, coll, M, keep)
    t0 = _tick('scars', t0)
    moss_sheets(C, coll, M)
    t0 = _tick('moss', t0)
    roots(C, coll, M, scar_places)
    t0 = _tick('roots', t0)
    ruts(C, coll, M, keep, wet)
    t0 = _tick('ruts', t0)
    _heaps, n_fungi = brash(C, coll, M, keep, wet, wetv)
    t0 = _tick('brash', t0)
    bark(C, coll, M, wetv)
    ribbons(C, coll, M)
    loose_stones(C, coll, wetv)
    flat_ferns(C, coll, wetv)
    t0 = _tick('small', t0)
    n_wash = edge_wash(C, coll, M)
    more_slips(C, coll, M, keep)
    bark(C, coll, M, wetv, key=26, n=N_BARK2, first=N_BARK,
         rooms=dict(clearcut=1.0, spruce=1.0, gap=1.0, mossy=0.6, broadleaf=0.4, fern=0.8, bush=0.8, thicket=0.8, birch=0.6, heath=0.5))
    loose_stones(C, coll, wetv, key=28, n=N_ROAD_STONES2, first=N_ROAD_STONES, size=(0.8, 1.4),
                 rooms=dict(gap=1, fern=1, heath=1.5, mossy=1.5, thicket=1, clearcut=1, broadleaf=2.0, bush=1.2, spruce=0.6, birch=0.8))
    flat_ferns(C, coll, wetv, key=29, n=N_FLAT_FERNS2, first=N_FLAT_FERNS)
    t0 = _tick('detail layers', t0)
    K = np.array(keep, float).reshape(-1, 3)
    P = _pts(C, K[:, 0], K[:, 1])
    keep_xyzr = np.column_stack([P, K[:, 2]])
    marks = []
    for name, ms, md, pk in W.MARKS:                                    # FURNI's places on this side: half a metre clear, more at the gate
        if pk != 'FURNI' or md > 0.5:
            continue
        md = md + (W.ROAD_WIDTH / 2.0 - HW)
        if 'gate' in name:
            marks += [(ms + ds, -md + dr, 1.6) for ds in (-3.0, 0.0, 3.0) for dr in (-1.5, 1.0, 3.5)]
        elif 'marker_posts' in name:
            marks += [(s_, -md, 0.6) for s_ in np.arange(W.place_s(456.0), W.place_s(484.0), 1.5)]
        elif 'culvert' in name:
            marks += [(s_, 2.7, 0.75) for s_ in np.arange(1015.0, 1050.0, 1.2)]
        elif 'red_posts' in name:
            marks += [(ms + ds, -md, 0.6) for ds in np.arange(-6.0, 6.1, 1.5)]
        else:
            marks.append((ms, -md, 1.0))
    Km = np.array(marks, float).reshape(-1, 3)
    marks_xyzr = np.column_stack([_pts(C, Km[:, 0], Km[:, 1]), Km[:, 2]]) if len(Km) else np.zeros((0, 4))
    F = fields(C, coll, wetv, keep_xyzr, marks_xyzr)
    t0 = _tick('fields', t0)
    wind.sway([F[k] for k in SWAY if k in F], seed=SEED, **WIND)
    try:
        wind.sway([F[k] for k in SWAY_TALL if k in F], seed=SEED + 1, blur=False, **dict(WIND, strength=0.38))
    except Exception as e:
        print('VERGER sway of the tall layers left out: %s' % e, flush=True)
    try:
        print('VERGER nod on %d layers' % nod(F), flush=True)
    except Exception as e:
        print('VERGER nod left out: %s' % e, flush=True)
    try:
        mats = set()
        for o in F.values():
            for so in wind._sources(o)[1]:
                if getattr(so, 'type', '') == 'MESH':
                    mats.update(m_ for m_ in so.data.materials if m_ is not None)
        scatter.tint(sorted(mats, key=lambda m_: m_.name), **TINT)
        print('VERGER tint on %d materials' % len(mats), flush=True)
    except Exception as e:
        print('VERGER tint left out: %s' % e, flush=True)
    import json
    counts = {k: len(o.data.vertices) for k, o in F.items()}
    counts.update(moss_sheets=N_MOSS_SHEETS, roots=N_ROOTS, scars=N_SCARS, slumps=N_SLUMPS, torn_roots=N_TORN_ROOTS, ruts=N_RUTS, brash_heaps=N_BRASH,
                  stumps=N_STUMPS, fungi=int(n_fungi), bark=N_BARK, ribbons=N_RIBBONS, road_stones=N_ROAD_STONES, flat_ferns=N_FLAT_FERNS, trunks=N_TRUNKS,
                  heap_branches=N_BRASH * BRANCHES_PER_HEAP, edge_fans=int(n_wash), slips2=N_SLIPS2, bark2=N_BARK2, road_stones2=N_ROAD_STONES2, flat_ferns2=N_FLAT_FERNS2)
    coll['inventory'] = json.dumps(counts)
    print('VERGER built ' + json.dumps(counts), flush=True)
    for o in bpy.context.scene.objects:
        if o.name.startswith(ID + '_') and coll not in o.users_collection:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
    if os.environ.get('VERGER_DEBUG'):                                  # false colours, to tell the made things apart in a test render
        for nm, rgb in (('soil', (1, 0, 0)), ('mud', (0, 0, 1)), ('moss', (0, 1, 0)), ('grass', (0.3, 0.3, 0.3)),
                        ('brash', (1, 1, 0)), ('root', (1, 0, 1)), ('bark', (1, 0.5, 0))):
            m = M.get(nm)
            if m is None:
                continue
            nt = m.node_tree
            e = nt.nodes.new('ShaderNodeEmission')
            e.inputs[0].default_value = (*rgb, 1)
            out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
            nt.links.new(e.outputs[0], out.inputs['Surface'])
    return coll


ROOMS_R = W.place_rows(ROOMS_R, (0, 1))
