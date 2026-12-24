"""region_vergel.py: VERGEL, the left verge of "Rain stage": the strip from the tarmac's edge (d = +1.8 m) to 9 m out
(d = +10.8 m) over the whole route, what grows and lies on it, and the material COURSE_grass (shared with VERGER).

How it is built (one function per kind of thing; counts, seeds and places are the constants below):
  _material_grass()   COURSE_grass: wet thatch, soil, needle carpet and moss; the rooms come from one packed picture
                      VERGEL_rooms (world x, y -> R needle carpet, G bare mud, B moss) that _Maps paints from HABITATS.
  _ground_fallback()  only where ROADA / ROADB have not made the course's ground: the same strip on C.height.
  _fields()           every plant and every lying thing as scatter.field objects (kit/flora: instances, three levels
                      of detail; the shot's module culls them with scatter.keep(scatter.fields(), [cam], on=...)).
                      Where a layer grows = LAYERS[..]['hab'] (by habitat) x its bands across the strip x clump noise.
  _ditch_water()      standing water behind small dams in the ditch (DITCH_DAMS), 3 of them fallen branches.
  _disorder()         chewed verge, clods on the tarmac's edge, molehills, pipe ends, a can and a feed-bag scrap,
                      flattened bracken, grass combed flat by runoff, puddles at the junction.
  _wind()             kit/flora/wind.py on the fields within reach of the eye (Geometry Nodes, Scene Time).
Weather: base.wet() (settings 'weather'): wet look, ditch water and puddles only in rain; dry: matt, silt in the ditch.
Everything stands on C = base.course_of(); nothing here needs a neighbour's object.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

import base
import world as W

if os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit") not in sys.path:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"))
from flora import scatter, trees, under, wind

ID = "VERGEL"
SEED = 41
HW = W.ROAD_WIDTH / 2.0                       # 1.8: the tarmac's edge
D_IN, D_OUT = HW, HW + W.VERGE_REACH          # the strip: d from 1.8 to 10.8
D_DITCH0, D_DITCH, D_DITCH1 = HW + 1.2, HW + 1.8, HW + 2.4     # the ditch: lips at 3.0 and 4.2, bottom at 3.6
MAP_CELL = 0.5                                # metres per cell of the habitat maps
WIND_STRENGTH, WIND_GUST, WIND_DIR = 0.5, 0.85, 70.0
WIND_LEAN = 20.0                              # the kit tilts a trunk by 1 % of its height; grass, rushes and fronds lean this many times as far
WAKE_REACH, WAKE_ANGLE = 2.6, 0.5             # the car's wake: metres to the side over which it fades, radians of lean beside the car

# ---- the rooms of the left side (world.ROOMS, left column, cut a little finer) -------------------------------
HABITATS = (
    (0.0, 142.0, 'fen'),          # rushes and wet moor-grass by the wire fence, heather beyond it
    (142.0, 176.0, 'mown'),       # the junction: a mown strip, gravel apron (FURNI), puddles
    (176.0, 243.3, 'needle'),     # dark spruce wall: needle carpet and moss, no grass
    (243.3, 302.8, 'heath'),      # the open bank: heather, bilberry, bracken by the white block
    (302.8, 436.3, 'needle'),     # the tall plantation: bare and quiet
    (436.3, 485.2, 'felled'),     # the felled bank: bracken, boulders, stumps, foxglove stalks
    (485.2, 535.7, 'needle'),     # spruce tunnel
    (535.7, 618.5, 'birch'),      # yellow birches: grass, rust bracken, leaf drifts
    (618.5, 700.0, 'mixed'),      # mixed wood falling to the hollow: ferns, bramble
    (700.0, 755.6, 'alder'),      # the ford: rushes, ferns, wet
    (755.6, 842.0, 'needle'),     # tall spruce
    (842.0, 963.5, 'brash'),      # the log stack and brash: stalks, bracken, branches
    (963.5, 1045.7, 'broadleaf'),  # old broadleaves, stone wall: ivy-dark, leaf litter, ferns
    (1045.7, 1400.0, 'needle'),   # the spruce tunnel to the bright slot
)
RIGHT_NEEDLE = ((0.0, 142.0), (302.8, 436.3), (485.2, 535.7), (1075.0, 1400.0))   # the right side's spruce floors (for the shared material)


CLIP_LEAD = 12.0
CLIP_TAIL = 2.5
CLIP_LEFT = (
    (None, 0.8, 'skirt'),         # 0 s: grass strip, then the spruce wall's skirt at 2-3 m (branches to the ground)
    (0.8, 1.9, 'openfen'),
    (1.9, 3.9, 'scrub'),          # 2 s: bushes and young trees 2-4 m high at 3-6 m (3 s: the apron: 'mown' at the mark)
    (3.9, 4.7, 'fen'),            # 4 s: grass strip 1.5 m, the wire fence, tall grass behind it
    (4.7, 6.9, 'skirt'),          # 5-6 s: grass strip, then the dark spruce skirt at 3 m
    (6.9, 7.6, 'brink'),          # 7.0-7.5 s: GREEN: grass, ferns, round light bushes of 1-2.5 m, grey rock; the tawny band begins after it
    (7.6, 9.3, 'heath'),
    (9.3, 11.7, 'plantation'),    # 9.5-11.5 s: GREEN: ferns and grass under the wood's edge, no straw
    (11.7, 13.2, 'woodverge'),    # 12-12.7 s: rough olive and TAWNY grass 2-3 m wide with a few low dark shrubs before the boles | 9-13 s: plantation floor: dark needle litter, moss, few ferns; a band of rough olive and straw grass 2-3 m wide before the boles (clip 12.2-12.7 s)
    (13.2, 15.4, 'bank'),         # 13.5-15.5 s: GREEN: an open grass slope, a clump of 3-4 m shrubs and young birch; no straw | 14-15 s: an open bank of grass and green ferns on the inside of the left bend
    (15.4, 16.7, 'scrubgreen'),   # GREEN, no straw | 16 s: bushes and ferns thick up to the tarmac
    (16.7, 17.6, 'woodverge'),    # 17.0 s: olive-tawny tall grass 1-2 m under the tunnel's wall
    (17.6, 18.6, 'tunnelend'),    # as 'needle', with the shrubs at the tarmac's edge | 17-18 s: the tunnel, dark floor
    (18.6, 19.15, 'lowscrub'),    # 19 s: grass and low bushes in the light
    (19.15, W.T_JOIN + CLIP_TAIL, 'shrubbank'),
)
JUNCTION_MARK, JUNCTION_ROOM = 'junction_left_taped', (-9.6, 16.4)   # 'mown' lies at FURNI's junction (world.MARKS), from/to in metres round the mark
CLIP_RIGHT_NEEDLE = ((0.8, 2.8), (7.6, 8.4), (10.5, 12.6), (16.6, 18.6))
HABITATS_TYPED, RIGHT_NEEDLE_TYPED = HABITATS, RIGHT_NEEDLE           # the rooms as they were typed: they go on after the join

LIKE = dict(skirt='needle', scrub='mixed', lowscrub='fen', plantation='needle', woodverge='needle', brink='heath', bank='felled', scrubgreen='mixed', openfen='fen', shrubbank='mixed', tunnelend='needle')


LEAF_TINT = (0.80, 0.86, 0.78)
MID_TINT = (1.02, 1.0, 0.8)                   # the mid green of the shrubs at the tarmac's edge (between the kit's leaf and the yellow-green)
BANK_TINT = (0.62, 0.82, 0.7)
BANK2_TINT = (0.7, 0.88, 0.78)                # s7b: red at 0.8 of green or less, the blue kept: measured green hue
YG_TINT = (1.2, 1.1, 0.7)
BROW_TINT = (1.1, 1.02, 0.72)                 # the light yellow-green of the brow's low shrubs (clip 8.0 s, 8.5 s)
DULL_TINT = (0.8, 0.78, 0.9)                  # a turned shrub in the rain: rust brown, not orange

# ---- what grows: one entry a field. per_m2 x hab[habitat] x bands (d from the centre line, factor) x noise ---------
#      kinds: (kind of kit/flora/under, how many individuals, weight[, extra for under.make])
LAYERS = (
    dict(name='turf', per_m2=110.0, kinds=(('turf', 8, 1.0),), size=(0.8, 1.6), align=1.0, sink=0.012, lean=6.0,
         bands=((1.8, 3.05, 1.0), (3.05, 3.4, 0.55), (3.8, 4.4, 0.6), (4.4, 5.6, 0.22)), fade=0.2,
         hab=dict(fen=1.0, mown=1.15, needle=0.07, heath=0.3, felled=0.7, birch=1.0, mixed=0.75, alder=0.8, brash=0.7, broadleaf=0.5),
         noise=None, wind=False),          # a verge's turf is one sward: the holes in it are the chews, molehills and silt, not noise
    dict(name='lip', per_m2=30.0, kinds=(('turf', 5, 2.0, dict(trodden=0.25)), ('moss', 6, 0.3, dict(size=0.13)), ('needles', 4, 0.7)), size=(0.3, 0.75), align=1.0, sink=0.004,
         lean=10.0, land=False, d0=1.45, bands=((1.5, 1.64, 0.2), (1.64, 1.84, 1.0)), fade=0.08,
         hab=dict(fen=0.9, mown=0.6, needle=0.7, heath=0.8, felled=0.8, birch=0.9, mixed=0.9, alder=0.7, brash=0.6, broadleaf=0.9),
         noise=(5.0, 0.8, 0.5, 0.0), wind=False),
    dict(name='longgrass', per_m2=11.0, kinds=(('seedgrass', 5, 1.0, dict(dry=0.05)), ('seedgrass', 4, 0.5, dict(dry=0.3))),
         size=(0.7, 1.25), align=0.8, sink=0.01, lean=9.0,
         bands=((2.5, 3.2, 0.7), (3.9, 6.0, 1.0), (6.0, 10.8, 0.45)), fade=0.5,
         hab=dict(fen=1.0, mown=0.25, needle=0.02, heath=0.15, felled=0.8, birch=1.0, mixed=0.7, alder=0.8, brash=0.9, broadleaf=0.3),
         noise=(14.0, 2.2, 0.3, 0.3), wind=True),
    dict(name='tussock', per_m2=1.5, kinds=(('tussock', 8, 1.0, dict(dry=0.15)),),
         size=(0.7, 1.35), align=0.7, sink=0.02, lean=5.0,
         bands=((2.3, 3.2, 0.6), (3.9, 10.8, 1.0)), fade=0.4,
         hab=dict(fen=1.5, mown=0.15, needle=0.03, heath=0.2, felled=0.7, birch=0.6, mixed=0.3, alder=0.4, brash=0.6, broadleaf=0.1),
         noise=(18.0, 3.0, 0.25, 0.4), wind=True),
    dict(name='rush', per_m2=1.9, kinds=(('rush', 7, 1.0),), size=(0.6, 1.2), align=0.5, sink=0.02, lean=7.0,
         bands=((2.7, 3.35, 0.8), (3.35, 3.85, 1.0), (3.85, 4.6, 0.9), (4.6, 10.8, 0.28)), fade=0.2,
         hab=dict(fen=1.5, mown=0.35, needle=0.05, heath=0.25, felled=0.2, birch=0.3, mixed=0.5, alder=1.2, brash=0.3, broadleaf=0.1),
         noise=(11.0, 1.8, 0.35, 0.5), wind=True),
    dict(name='bracken', per_m2=3.65, kinds=(('bracken', 6, 1.0, dict(season='summer')), ('bracken', 3, 0.07, dict(season='autumn'))),
         size=(0.7, 1.2), align=0.3, sink=0.02, lean=14.0,
         bands=((3.0, 3.4, 0.35), (4.0, 10.8, 1.0)), fade=0.5,
         hab=dict(fen=0.035, mown=0.0, needle=0.015, heath=0.04, felled=0.25, birch=0.8, mixed=0.7, alder=0.3, brash=0.7, broadleaf=0.45),
         noise=(13.0, 4.0, 0.5, 0.0), wind=True),
    dict(name='oldbracken', per_m2=0.08, kinds=(('deadbracken', 8, 1.0),), size=(0.7, 1.1), align=1.0, sink=0.03, lean=3.0,
         bands=((4.2, 10.8, 1.0),), fade=0.5,
         hab=dict(fen=0.03, mown=0.0, needle=0.02, heath=0.75, felled=1.0, birch=0.8, mixed=0.7, alder=0.3, brash=0.8, broadleaf=0.5),
         noise=(13.0, 4.0, 0.45, 0.0), wind=False),
    dict(name='heath', per_m2=6.2, kinds=(('heather', 6, 3.0, dict(flower=0.0)), ('bilberry', 5, 1.2, dict(season='summer'))),
         size=(0.75, 1.35),
         align=0.6, sink=0.02, lean=6.0, bands=((2.6, 3.2, 0.35), (4.0, 4.6, 1.0), (4.6, 10.8, 0.8)), fade=0.3,
         hab=dict(fen=0.45, mown=0.0, needle=0.0, heath=1.0, felled=0.35, birch=0.12, mixed=0.0, alder=0.0, brash=0.2, broadleaf=0.0),
         noise=(10.0, 2.6, 0.38, 0.0), wind=False),
    dict(name='moss', per_m2=6.0, kinds=(('moss', 5, 1.0, dict(size=0.17)), ('moss', 4, 0.55, dict(size=0.27))), size=(0.6, 1.45), align=0.95, sink=0.008, lean=0.0,
         bands=((1.8, 2.3, 0.4), (2.3, 3.1, 0.25), (3.1, 4.3, 1.0), (4.3, 10.8, 0.35)), fade=0.2,
         hab=dict(fen=0.2, mown=0.3, needle=1.0, heath=0.35, felled=0.4, birch=0.3, mixed=0.6, alder=0.6, brash=0.3, broadleaf=0.6),
         noise=(7.0, 1.4, 0.5, 0.0), wind=False),
    dict(name='needles', per_m2=9.0, kinds=(('needles', 7, 4.0), ('cone_spruce', 5, 0.25), ('twig', 6, 0.5)), size=(0.8, 1.7), align=1.0, sink=0.0,
         lean=0.0, bands=((1.8, 4.6, 1.0), (4.6, 10.8, 0.3)), fade=0.3,
         hab=dict(fen=0.0, mown=0.03, needle=1.0, heath=0.03, felled=0.1, birch=0.0, mixed=0.25, alder=0.0, brash=0.3, broadleaf=0.0),
         noise=(8.0, 1.6, 0.25, 0.3), wind=False),
    dict(name='fern', per_m2=0.55, kinds=(('fern', 6, 1.0),), size=(0.7, 1.25), align=0.5, sink=0.02, lean=6.0,
         bands=((3.0, 4.4, 1.0), (4.4, 10.8, 0.6)), fade=0.3,
         hab=dict(fen=0.05, mown=0.05, needle=0.22, heath=0.03, felled=0.3, birch=0.5, mixed=1.0, alder=1.0, brash=0.3, broadleaf=1.0),
         noise=(9.0, 2.5, 0.4, 0.0), wind=True),
    dict(name='bramble', per_m2=0.15, kinds=(('bramble', 5, 1.0),), size=(0.8, 1.3), align=0.2, sink=0.03, lean=5.0, spacing=1.6, big=True,
         bands=((4.5, 10.8, 1.0),), fade=0.4,
         hab=dict(fen=0.15, mown=0.0, needle=0.02, heath=0.3, felled=1.0, birch=0.8, mixed=1.0, alder=0.5, brash=1.0, broadleaf=1.0),
         noise=(20.0, 5.0, 0.3, 0.3), wind=False),
    dict(name='stalks', per_m2=0.10, kinds=(('stalks', 9, 1.0),), size=(0.8, 1.25),
         align=0.2, sink=0.02, lean=8.0, bands=((2.6, 3.2, 0.5), (4.0, 10.8, 1.0)), fade=0.4,
         hab=dict(fen=0.5, mown=0.3, needle=0.02, heath=0.6, felled=1.3, birch=0.6, mixed=0.5, alder=0.4, brash=1.3, broadleaf=0.3),
         noise=(12.0, 2.5, 0.45, 0.0), wind=True),
    dict(name='stones', per_m2=0.095, kinds=(('stone', 8, 2.0, dict(moss=0.7, rounded=0.2)), ('pebble', 5, 2.0)), size=(0.7, 1.3),
         align=1.0, sink=0.15, lean=8.0, bands=((1.85, 3.2, 0.3), (3.2, 4.2, 1.0), (4.2, 10.8, 0.9)), fade=0.3, big=True,
         hab=dict(fen=0.5, mown=0.8, needle=0.45, heath=1.0, felled=3.2, birch=0.6, mixed=0.9, alder=1.2, brash=0.8, broadleaf=1.5),
         noise=(15.0, 3.0, 0.4, 0.3), wind=False),
    dict(name='boulders', per_m2=0.011, kinds=(('boulder', 7, 1.0, dict(moss=0.9, rounded=0.08)),), size=(0.6, 1.1), align=0.6, sink=0.32, lean=14.0,
         spacing=1.4, big=True, bands=((3.1, 4.1, 0.5), (4.3, 10.8, 1.0)), fade=0.3,
         hab=dict(fen=0.4, mown=0.0, needle=0.35, heath=1.0, felled=4.5, birch=0.5, mixed=1.0, alder=1.2, brash=0.6, broadleaf=1.6),
         noise=(18.0, 4.0, 0.45, 0.3), wind=False),
    dict(name='wood', per_m2=0.075, kinds=(('branch', 8, 3.0, dict(sizes=(0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 0.85, 1.05))), ('twig', 6, 3.0)), size=(0.7, 1.2), align=1.0,
         sink=0.01, lean=4.0, bands=((HW + 2.1, HW + 8.4, 1.0),), fade=0.1,
         hab=dict(fen=0.2, mown=0.15, needle=1.2, heath=0.4, felled=1.6, birch=0.9, mixed=1.2, alder=1.0, brash=2.6, broadleaf=1.2),
         noise=(12.0, 3.0, 0.35, 0.3), wind=False),         # s7: twigs and branches of 1.6 m at the most, from edge + 2.1 m: none reaches the edge line + 0.3 m
    dict(name='bigwood', per_m2=0.03, kinds=(('branch', 8, 2.0), ('log', 4, 0.5), ('root', 4, 1.0)), size=(0.7, 1.2), align=1.0,
         sink=0.01, lean=4.0, bands=((HW + 5.4, HW + 8.4, 1.0),), fade=0.1,
         hab=dict(fen=0.2, mown=0.15, needle=1.2, heath=0.4, felled=1.6, birch=0.9, mixed=1.2, alder=1.0, brash=2.6, broadleaf=1.2),
         noise=(12.0, 3.0, 0.35, 0.3), wind=False),         # s7: long branches (to 3.6 m), logs (to 4.8 m), roots: on the wood's floor, from edge + 5.4 m (geom 11:43: a log of 'wood' lay 1.45 m over the tarmac)
    dict(name='stumps', per_m2=0.035, kinds=(('stump', 8, 1.0),), size=(0.8, 1.3), align=0.4, sink=0.05, lean=3.0, spacing=1.9, big=True,
         bands=((4.5, 10.8, 1.0),), fade=0.3,
         hab=dict(fen=0.0, mown=0.0, needle=0.05, heath=0.1, felled=1.6, birch=0.0, mixed=0.1, alder=0.0, brash=0.8, broadleaf=0.05),
         noise=None, wind=False),
    dict(name='leaves', per_m2=2.4, kinds=(('litter_birch', 6, 1.0),), size=(0.8, 1.6), align=1.0, sink=0.0, lean=0.0,
         bands=((1.8, 4.4, 1.0), (4.4, 10.8, 0.7)), fade=0.3,
         hab=dict(birch=0.4, mixed=0.2, scrub=0.05), noise=(7.0, 1.5, 0.45, 0.0), wind=False),
    dict(name='oakleaves', per_m2=2.6, kinds=(('litter_oak', 5, 1.0), ('litter_beech', 5, 1.2), ('litter_maple', 4, 0.5)), size=(0.8, 1.6),
         align=1.0, sink=0.0, lean=0.0, bands=((1.8, 4.4, 1.0), (4.4, 10.8, 0.7)), fade=0.3,
         hab=dict(broadleaf=1.0, mixed=0.5, alder=0.45, scrub=0.1), noise=(7.0, 1.5, 0.4, 0.0), wind=False),
    dict(name='seedlings', per_m2=0.045, kinds=(('seedling_conifer', 9, 1.0),), size=(0.7, 1.4), align=0.0, sink=0.02,
         lean=4.0, spacing=0.9, big=True, bands=((3.0, 3.3, 0.4), (4.1, 10.8, 1.0)), fade=0.3,
         hab=dict(fen=0.8, mown=0.1, needle=0.1, heath=1.2, felled=1.2, birch=0.6, mixed=0.6, alder=0.3, brash=1.0, broadleaf=0.4, woodverge=3.0),
         noise=(16.0, 3.0, 0.4, 0.3), wind=True),
)


GREEN_LAYERS = (
    dict(name='strip', per_m2=85.0, kinds=(('turf', 8, 1.0, dict(dry=0.0)),), tint=(1.14, 1.2, 0.82), size=(0.9, 1.9), align=1.0, sink=0.012, lean=6.0,
         land=False, d0=HW - 0.25, bands=((HW - 0.14, HW + 0.02, 0.35), (HW + 0.02, HW + 0.6, 1.0), (HW + 0.6, HW + 1.2, 0.45)), fade=0.1,
         hab=dict(needle=1.0, skirt=1.0, scrub=0.5, lowscrub=0.3, fen=0.25, heath=0.3, felled=0.4, birch=0.3, mixed=0.4, alder=0.3, brash=0.4, broadleaf=0.6, mown=0.0, shrubbank=0.8),
         noise=(6.0, 0.9, 0.3, 0.0), wind=False),          # the grass strip at the tarmac: all the way, 0.5 m under the spruce where LAYERS' turf has none
    dict(name='edgegrass', per_m2=10.0, kinds=(('tussock', 6, 2.0, dict(dry=0.1)), ('seedgrass', 5, 1.3, dict(dry=0.05)), ('seedgrass', 3, 0.3, dict(dry=0.3))),
         size=(0.6, 1.1), align=0.8, sink=0.015, lean=9.0,
         bands=((HW + 0.12, HW + 0.4, 0.5), (HW + 0.4, HW + 1.25, 1.0), (HW + 2.3, HW + 3.4, 0.45)), fade=0.15,
         hab=dict(needle=0.8, skirt=1.0, scrub=1.0, lowscrub=1.0, fen=0.6, heath=0.15, felled=1.0, birch=0.8, mixed=0.8, alder=0.7, brash=0.6, broadleaf=0.7, mown=0.0, brink=1.0, shrubbank=0.6),
         noise=(8.0, 1.5, 0.15, 0.2), wind=True),
    dict(name='scrub', per_m2=1.7, kinds=(('fern', 6, 2.0), ('bracken', 5, 1.4, dict(season='summer')), ('bilberry', 5, 1.0), ('nettle', 4, 0.7),
                                          ('tussock', 5, 0.9, dict(dry=0.1)), ('seedling_broadleaf', 4, 0.5)),
         size=(0.8, 1.45), align=0.4, sink=0.02, lean=8.0,
         bands=((HW + 0.45, HW + 1.2, 0.6), (HW + 1.2, HW + 2.4, 0.4), (HW + 2.4, HW + 9.0, 1.0)), fade=0.3,
         hab=dict(scrub=1.0, lowscrub=0.75, felled=0.35, skirt=0.3, fen=0.2, heath=0.03, birch=1.0, mixed=0.8, alder=0.6, brash=0.5, broadleaf=0.6, needle=0.06, mown=0.0, brink=0.5, plantation=0.3, bank=0.25, shrubbank=0.5),
         noise=(9.0, 2.0, 0.12, 0.3), wind=True),           # knee to waist: ferns, green bracken, bilberry, nettles, fresh tussocks
    dict(name='bushes', per_m2=0.42, kinds=(('bush', 6, 3.0, dict(season='summer', sizes=(1.2, 1.6, 2.0, 2.4, 1.4, 1.8), tint=LEAF_TINT)), ('bramble', 3, 0.6)),
         size=(0.75, 1.4), align=0.0, sink=0.06, lean=5.0, spacing=0.8, big=True, tall=True,
         bands=((HW + 0.9, HW + 1.3, 0.5), (HW + 2.3, HW + 9.0, 1.0)), fade=0.3,
         hab=dict(scrub=1.0, lowscrub=0.3, birch=0.9, mixed=0.6, alder=0.5, brash=0.25, broadleaf=0.4, skirt=0.15, felled=0.05, heath=0.0, brink=0.3, plantation=0.1, shrubbank=0.4),
         noise=(11.0, 3.0, 0.15, 0.3), wind='leaf'),         # 1 to 3.3 m: leafy shrubs and bramble closing the gap up to the trees (not in the ditch)
    dict(name='hedge', per_m2=1.0, kinds=(('bush', 6, 2.0, dict(season='summer', sizes=(1.8, 2.2, 2.6, 3.0, 2.0, 2.4), tint=LEAF_TINT)),
                                          ('tree:spruce_sapling', 6, 2.0, dict(heights=(1.6, 2.2, 2.8, 3.2, 1.9, 2.5))), ('bramble', 3, 0.3)),
         size=(0.85, 1.15), align=0.0, sink=0.06, lean=5.0, spacing=0.9, big=True, tall=True,
         bands=((HW + 0.8, HW + 1.3, 0.6), (HW + 1.3, HW + 2.3, 0.35), (HW + 2.3, HW + 5.0, 1.0)), fade=0.3,
         hab=dict(scrub=1.0, lowscrub=0.2, birch=0.9, mixed=0.7, alder=0.6, broadleaf=0.5, brash=0.2, skirt=0.2, felled=0.04, heath=0.0, needle=0.0, shrubbank=0.05),
         noise=(10.0, 3.0, 0.1, 0.3), wind=False),
    dict(name='saplings', per_m2=0.11, kinds=(('tree:spruce_sapling', 6, 1.0, dict(heights=(1.3, 1.8, 2.3, 2.8, 1.5, 2.0))),),
         size=(0.8, 1.2), align=0.0, sink=0.05, lean=3.0, spacing=1.5, big=True, tall=True,
         bands=((HW + 2.4, HW + 9.0, 1.0),), fade=0.4,
         hab=dict(skirt=1.0, heath=0.0, scrub=0.3, needle=0.1, mixed=0.2, brash=0.15, lowscrub=0.1, shrubbank=0.0),
         noise=(12.0, 3.5, 0.2, 0.3), wind=False),          # young spruce of 1 to 3.4 m, branches to the ground: the wall's skirt, the bank's young conifers
    dict(name='tawny', per_m2=18.0, kinds=(('tussock', 6, 2.0, dict(dry=0.9)), ('seedgrass', 5, 1.3, dict(dry=0.95)), ('tussock', 3, 0.6, dict(dry=1.0, trodden=0.35))), tint=(1.36, 1.12, 0.9),
         size=(0.7, 1.25), align=0.8, sink=0.015, lean=9.0,
         bands=((HW + 0.05, HW + 0.3, 0.6), (HW + 0.3, HW + 1.25, 1.0), (HW + 1.25, HW + 2.3, 0.5), (HW + 2.3, HW + 9.0, 1.0)), fade=0.2,
         hab=dict(heath=1.0, lowscrub=0.8, brink=0.06, shrubbank=0.3),
         noise=(9.0, 2.0, 0.15, 0.2), wind=True),
    dict(name='rust', per_m2=2.0, kinds=(('bracken', 4, 1.7, dict(season='autumn', trodden=0.02)), ('deadbracken', 3, 1.5, dict(trodden=0.02))), grey=0.4,
         size=(0.55, 1.35), align=0.6, sink=0.03, lean=10.0,
         bands=((HW + 0.5, HW + 0.9, 0.5), (HW + 0.9, HW + 6.0, 1.0)), fade=0.4,
         hab=dict(heath=1.0, brink=0.0, shrubbank=0.45),
         noise=(5.5, 2.2, 0.55, 0.4), wind=False),

    dict(name='turned', per_m2=0.16, kinds=(('bush', 5, 1.0, dict(season='autumn', sizes=(1.5, 2.1, 2.4, 1.8, 1.2))),),
         size=(0.8, 1.35), align=0.0, sink=0.06, lean=5.0, spacing=1.7, big=True, tall=True,
         bands=((HW + 1.0, HW + 1.3, 0.4), (HW + 2.3, HW + 9.0, 1.0)), fade=0.3,
         hab=dict(lowscrub=1.0, birch=0.4, scrub=0.07, mixed=0.05, brash=0.05, shrubbank=0.6),
         noise=(9.0, 3.0, 0.3, 0.3), wind='leaf'),
    dict(name='thatch', per_m2=2.2, kinds=(('tussock', 5, 2.0, dict(dry=0.95, trodden=0.3)), ('seedgrass', 4, 1.0, dict(dry=1.0, trodden=0.45)), ('stalks', 4, 0.25)), tint=(1.3, 1.15, 0.9),
         size=(0.55, 1.0), align=0.8, sink=0.02, lean=16.0,
         bands=((HW + 0.08, HW + 1.25, 1.0), (HW + 2.3, HW + 4.0, 0.5)), fade=0.15,
         hab=dict(needle=0.5, skirt=0.6, scrub=0.9, lowscrub=1.2, fen=1.0, heath=0.6, felled=1.0, birch=1.0, mixed=0.8, alder=0.6, brash=1.0, broadleaf=0.6, mown=0.3,
                  openfen=0.15, brink=0.1, plantation=0.1, woodverge=0.9, bank=0.0, scrubgreen=0.1, shrubbank=0.7),
         noise=(6.0, 1.3, 0.62, 0.5), wind=True),           # last year's grass, straw-pale and leaning every way, in patches in the green sward: no verge is one colour
    dict(name='greybracken', per_m2=0.3, kinds=(('deadbracken', 6, 1.0),), grey=0.8, size=(0.7, 1.15), align=1.0, sink=0.035, lean=3.0,
         bands=((HW + 2.5, HW + 9.0, 1.0),), fade=0.4,
         hab=dict(felled=1.0, scrub=0.8, lowscrub=0.5, heath=0.5, birch=0.8, mixed=0.7, alder=0.3, brash=0.8, broadleaf=0.6, fen=0.1),
         noise=(13.0, 4.0, 0.5, 0.0), wind=False),          # last year's bracken, weathered grey, lying under this year's green (same clump noise as 'bracken': it lies where bracken stands)

    # Field-edge vegetation
    dict(name='browshrub', per_m2=0.4, kinds=(('bush', 6, 3.0, dict(season='summer', sizes=(0.8, 1.0, 1.3, 1.6, 0.9, 1.2), tint=BROW_TINT)),
                                               ('tree:birch_sapling', 3, 0.5, dict(heights=(1.8, 2.4, 2.1)))),
         size=(0.85, 1.2), align=0.0, sink=0.05, lean=5.0, spacing=1.2, big=True,
         bands=((HW + 2.0, HW + 3.5, 0.5), (HW + 3.5, HW + 9.0, 1.0)), fade=0.4,
         hab=dict(heath=1.0, brink=0.25),
         noise=(12.0, 4.0, 0.3, 0.3), wind=False),          # the brow (7-9.5 s): LOW shrubs of 0.7 to 1.9 m and a few young birch, wide apart, behind the tawny band (clip 8.3 s, 8.7 s); nothing else stands above the knee there
    dict(name='youngbirch', per_m2=0.03, kinds=(('tree:birch_sapling', 4, 1.0, dict(heights=(2.4, 3.0, 3.6, 2.7))),
                                                ('bush', 3, 1.2, dict(season='summer', sizes=(2.8, 3.4, 3.1), tint=LEAF_TINT))),
         size=(0.9, 1.15), align=0.0, sink=0.05, lean=3.0, spacing=2.2, big=True, tall=True,
         bands=((HW + 3.0, HW + 9.0, 1.0),), fade=0.4,
         hab=dict(bank=1.0, felled=0.0),
         noise=(16.0, 6.0, 0.6, 0.5), wind=False),          # the bend's bank (13.5-15.4 s): single young birch on the grass bank in place of the closed hedge (clip 14.97 s)
    dict(name='woodgrass', per_m2=9.0, kinds=(('tussock', 6, 2.0, dict(dry=0.55)), ('seedgrass', 5, 1.3, dict(dry=0.7)), ('tussock', 3, 0.6, dict(dry=0.9, trodden=0.3))), tint=(1.2, 1.12, 0.86),
         size=(0.6, 1.15), align=0.8, sink=0.015, lean=10.0,
         bands=((HW + 0.1, HW + 0.4, 0.5), (HW + 0.4, HW + 1.25, 1.0), (HW + 1.25, HW + 2.3, 0.5), (HW + 2.3, HW + 3.6, 1.0), (HW + 3.6, HW + 4.6, 0.35)), fade=0.2,
         hab=dict(woodverge=1.0),
         noise=(8.0, 1.8, 0.2, 0.3), wind=True),            # the plantation's verge (9.5-13.5 s): rough olive and straw grass 2 to 3 m wide before the dark boles (clip 12.2-12.7 s), in that room alone
    dict(name='edgeshrub', per_m2=1.2, kinds=(('bush', 6, 2.0, dict(season='summer', sizes=(0.45, 0.55, 0.65, 0.75, 0.85, 0.7), tint=YG_TINT)),
                                              ('bush', 5, 2.0, dict(season='summer', sizes=(0.5, 0.62, 0.72, 0.82, 0.95), tint=MID_TINT))),
         size=(0.88, 1.15), align=0.0, sink=0.04, lean=6.0, spacing=0.5, big=True,
         bands=((HW + 0.1, HW + 0.3, 0.6), (HW + 0.3, HW + 0.9, 1.0)), fade=0.05,
         hab=dict(tunnelend=0.6, lowscrub=1.0, shrubbank=0.0),
         noise=(7.0, 2.0, 0.2, 0.3), wind='leaf'),
    dict(name='edgeshrubtall', per_m2=0.6, kinds=(('bush', 3, 1.0, dict(season='summer', sizes=(1.22, 1.36, 1.5), tint=MID_TINT)),),
         size=(0.92, 1.1), align=0.0, sink=0.05, lean=5.0, spacing=1.0, big=True,
         bands=((HW + 0.2, HW + 0.7, 1.0),), fade=0.05,
         hab=dict(tunnelend=0.4, lowscrub=1.0, shrubbank=0.0),
         noise=(9.0, 2.5, 0.3, 0.3), wind='leaf'),
    dict(name='edgebank', per_m2=1.3, kinds=(('bush', 5, 2.0, dict(season='summer', sizes=(0.52, 0.64, 0.74, 0.84, 0.97), tint=BANK_TINT)),),
         size=(0.88, 1.15), align=0.0, sink=0.04, lean=6.0, spacing=0.5, big=True,
         bands=((HW + 0.1, HW + 0.3, 0.6), (HW + 0.3, HW + 0.9, 1.0)), fade=0.05,
         hab=dict(shrubbank=1.0),
         noise=(7.0, 2.0, 0.15, 0.3), wind='leaf'),
    dict(name='edgebanktall', per_m2=0.7, kinds=(('bush', 3, 1.0, dict(season='summer', sizes=(1.3, 1.45, 1.6), tint=BANK_TINT)),),
         size=(0.92, 1.08), align=0.0, sink=0.05, lean=5.0, spacing=1.0, big=True,
         bands=((HW + 0.2, HW + 0.7, 1.0),), fade=0.05,
         hab=dict(shrubbank=1.0),
         noise=(9.0, 2.5, 0.2, 0.3), wind='leaf'),          # s7: to head height, 0.2 to 0.7 m off the tarmac: their leaves over the edge line by 0.87 m at the most (car's mirror line: 1.27 m inside at the least)
    dict(name='bankshrub', per_m2=0.9, kinds=(('bush', 5, 2.0, dict(season='summer', sizes=(1.12, 1.27, 1.42, 1.57, 1.72), tint=BANK_TINT)),
                                              ('bush', 3, 0.8, dict(season='summer', sizes=(1.24, 1.47, 1.67), tint=BANK2_TINT))),
         size=(0.88, 1.15), align=0.0, sink=0.05, lean=5.0, spacing=0.7, big=True,
         bands=((HW + 0.9, HW + 1.4, 0.6), (HW + 1.4, HW + 5.6, 1.0)), fade=0.2,
         hab=dict(shrubbank=1.0),
         noise=(9.0, 2.5, 0.12, 0.3), wind='leaf'),         # s7: the bank between the edge shrubs and the wood (canopy: from 5 m off the edge): no bare strip, the ditch grown over
    dict(name='bankbush', per_m2=0.5, kinds=(('bush', 5, 1.0, dict(season='summer', sizes=(1.95, 2.35, 2.75, 3.15, 2.15), tint=BANK_TINT)),),
         size=(0.9, 1.12), align=0.0, sink=0.06, lean=5.0, spacing=1.0, big=True, tall=True,
         bands=((HW + 2.4, HW + 6.2, 1.0),), fade=0.3,
         hab=dict(shrubbank=1.0),
         noise=(10.0, 3.0, 0.1, 0.3), wind=False),          # s7: bushes of 1.8 to 3.5 m behind the ditch: the solid mass to the pane's top beside the car
    dict(name='lowshrub', per_m2=0.55, kinds=(('bush', 6, 3.0, dict(season='summer', sizes=(0.6, 0.8, 1.0, 1.2, 1.4, 0.9), tint=YG_TINT)),
                                              ('bush', 4, 0.8, dict(season='autumn', sizes=(0.6, 0.9, 1.2, 0.8), tint=DULL_TINT))),
         size=(0.8, 1.25), align=0.0, sink=0.05, lean=5.0, spacing=0.7, big=True,
         bands=((HW + 0.9, HW + 1.3, 0.5), (HW + 2.3, HW + 7.5, 1.0)), fade=0.3,
         hab=dict(shrubbank=0.3, lowscrub=0.5),
         noise=(9.0, 2.5, 0.2, 0.3), wind='leaf'),          # (19-20 s): yellow-green low shrubs, knee to chest, a rust-brown one among four, between the grass strip and the bank of bushes
)

# ---- the ditch's standing water: (s of a dam, depth of the water behind it, what dams it) ----------------------
DITCH_DAMS = ((34.0, 0.10, 'silt'), (78.0, 0.12, 'silt'), (118.0, 0.13, 'silt'), (139.5, 0.10, 'leaves'), (201.0, 0.11, 'leaves'),
              (258.0, 0.10, 'silt'), (336.0, 0.12, 'leaves'), (372.0, 0.17, 'branch'), (414.0, 0.10, 'leaves'), (516.0, 0.11, 'leaves'),
              (592.0, 0.17, 'branch'), (668.0, 0.11, 'leaves'), (716.0, 0.14, 'silt'), (742.0, 0.13, 'silt'), (823.0, 0.10, 'leaves'),
              (938.0, 0.16, 'branch'), (1004.0, 0.10, 'leaves'), (1088.0, 0.11, 'leaves'), (1160.0, 0.10, 'leaves'))
POOL_MAX_M = 22.0

# ---- what is out of order: (s, ...) ----------------------------------------------------------------------------
CHEWS = ((229.0, 5.5), (296.0, 4.0), (441.0, 3.5), (474.5, 7.0), (566.0, 4.0), (641.0, 5.0), (905.0, 4.5), (1001.0, 6.0), (1098.0, 4.0), (1022.5, 5.0))
JUNCTION_PUDDLES = ((149.6, 2.35, 1.5, 0.7), (165.2, 2.5, 1.9, 0.8), (168.4, 2.2, 1.0, 0.5))          # (s, d, length, width)
MOLEHILLS = ((146.0, 2.45), (146.7, 2.9), (147.9, 2.6), (166.5, 2.75), (167.4, 2.3), (169.9, 2.8), (171.2, 2.5), (552.0, 2.5), (553.1, 2.9),
             (554.6, 2.4), (556.0, 2.75), (601.0, 2.6), (602.3, 2.3), (48.0, 2.6), (49.3, 2.85))
PIPES = ((152.5, 0.25, -1.0), (160.0, 0.25, 1.0))        # (s, diameter, which way it looks along the route): the culvert under the side road
CANS = ((171.0, 2.2, 0.4), (583.5, 2.35, 2.1))            # (s, d, turn): in the short grass, where they were thrown from a window
BAG = (881.0, 2.8)                                       # a feed-bag scrap blown against the ditch's lip by the log stack
FLAT_BRACKEN = ((262.0, 4.5), (263.5, 5.0), (288.0, 4.6), (452.0, 4.6), (453.4, 5.1), (468.0, 4.4), (469.0, 4.9), (571.0, 4.6), (572.2, 5.0),
                (640.0, 4.6), (899.0, 4.7), (900.5, 5.2), (1024.0, 4.6), (1025.4, 5.1))
COMBED = ((22.0, 1), (61.0, 1), (97.0, 1), (128.0, 1), (247.0, 1), (271.0, 1), (291.0, 1), (447.0, 1), (463.0, 1), (541.0, 1), (559.0, 1),
          (583.0, 1), (606.0, 1), (629.0, 1), (655.0, 1), (694.0, 1), (735.0, 1), (852.0, 1), (911.0, 1), (990.0, 1))     # (s, _): runoff leaves the road here
CLODS_PER_CHEW = 5
CHEW_W = 0.85                                            # how far into the verge the wheel went

JUNCTION_S, JUNCTION_HALF_W = 155.2, 2.6                 # the side road leaves at about 60 degrees from here
FENCE = (58.0, 152.0, 4.0)                               # the wire fence: s from, s to, d


def _coll():
    c = bpy.data.collections.get(ID) or bpy.data.collections.new(ID)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def _rng(*key):
    return np.random.default_rng([SEED] + [_stable(k) if not isinstance(k, (int, np.integer)) else int(k) for k in key])


def _stable(text):
    """A number from a word that is the same in every run (hash() is not)."""
    return sum((i + 1) * ord(ch) for i, ch in enumerate(str(text))) % 100003


def _smooth(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _pt(C, s, d, dz=0.0):
    """World place of (s, d) on the ground."""
    a = C.at(np.array([float(s)]))
    p, l = np.asarray(a.pos, float)[0], np.asarray(a.left, float)[0]
    xy = p[:2] + l[:2] * d
    z = float(np.asarray(C.height(xy[None, :]), float)[0])
    if not math.isfinite(z):
        z = float(p[2])
    return Vector((float(xy[0]), float(xy[1]), z + dz))


def _pts(C, s, d):
    """World places (N, 3) of arrays s, d on the ground."""
    s, d = np.broadcast_arrays(np.asarray(s, float), np.asarray(d, float))
    a = C.at(s.ravel())
    p, l = np.asarray(a.pos, float), np.asarray(a.left, float)
    xy = p[:, :2] + l[:, :2] * d.ravel()[:, None]
    z = np.asarray(C.height(xy), float)
    z = np.where(np.isfinite(z), z, p[:, 2])
    return np.column_stack([xy, z]).reshape(s.shape + (3,))


def _heading(C, s):
    a = C.at(np.array([float(s)]))
    t = np.asarray(a.tan, float)[0]
    return math.atan2(t[1], t[0])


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


def _clip_rooms(table, after, lead=CLIP_LEAD, mark=None):

    s_of, src = _clip_s()
    rows = []
    for t0, t1, hab in table:
        a = 0.0 if t0 is None else s_of(t0) + lead
        b = s_of(t1) + lead
        if b > a:
            rows.append((a, b, hab))
    join = rows[-1][1]
    rows += [(max(s0, join), s1, hab) for s0, s1, hab in after if s1 > join]
    if mark is not None:
        ms = [m[1] for m in W.MARKS if m[0] == mark[0]]
        if ms:
            a, b = ms[0] + mark[1][0], ms[0] + mark[1][1]
            cut = []
            for s0, s1, hab in rows:
                if s0 < a:
                    cut.append((s0, min(s1, a), hab))
                if s1 > b:
                    cut.append((max(s0, b), s1, hab))
            rows = sorted([r for r in cut if r[1] > r[0]] + [(a, b, mark[2])])
    return tuple((round(a, 1), round(b, 1), h) for a, b, h in rows), src, s_of


# ================================================================== the maps: where each habitat is ==========
class _Maps:
    """s and d of every cell of a grid over the strip, and factor maps painted from them (for scatter.painted)."""

    def __init__(self, C):
        self.C = C
        st = np.arange(0.0, C.length - 0.05, 0.2)
        a = C.at(st)
        pos, left = np.asarray(a.pos, float)[:, :2], np.asarray(a.left, float)[:, :2]
        self.x0, self.y0 = pos[:, 0].min() - 14.0, pos[:, 1].min() - 14.0
        x1, y1 = pos[:, 0].max() + 14.0, pos[:, 1].max() + 14.0
        self.nx, self.ny = int(math.ceil((x1 - self.x0) / MAP_CELL)), int(math.ceil((y1 - self.y0) / MAP_CELL))
        self.bounds = (self.x0, self.y0, self.x0 + self.nx * MAP_CELL, self.y0 + self.ny * MAP_CELL)
        mask = np.zeros((self.ny, self.nx), bool)
        for d in np.arange(-12.6, 12.61, MAP_CELL * 0.5):
            q = pos + left * d
            ix = np.clip(((q[:, 0] - self.x0) / MAP_CELL).astype(int), 0, self.nx - 1)
            iy = np.clip(((q[:, 1] - self.y0) / MAP_CELL).astype(int), 0, self.ny - 1)
            mask[iy, ix] = True
        iy, ix = np.nonzero(mask)
        xy = np.column_stack([self.x0 + (ix + 0.5) * MAP_CELL, self.y0 + (iy + 0.5) * MAP_CELL])
        s, d = C.locate(xy)
        self.iy, self.ix = iy, ix
        self.s, self.d = np.nan_to_num(np.asarray(s, float), nan=-1e3), np.nan_to_num(np.asarray(d, float), nan=-1e3)
        self.xy = xy
        # habitat factors along s, 1 m steps, softened at the rooms' borders
        n = int(C.length) + 2
        self.sgrid = np.arange(n, dtype=float)
        names = sorted({h for _, _, h in HABITATS})
        self.hab = {}
        ker = np.hanning(9)
        ker /= ker.sum()
        for h in names:
            v = np.zeros(n)
            for s0, s1, hh in HABITATS:
                if hh == h:
                    v[(self.sgrid >= s0) & (self.sgrid < s1)] = 1.0
            self.hab[h] = np.convolve(np.pad(v, 4, mode='edge'), ker, mode='valid')
        self.clear_all, self.clear_big = self._clearings()
        self.clear_tall = np.ones(len(self.s))
        for _name, ms, md, pk in W.MARKS:
            if pk == 'FURNI' and md >= 0.5:
                self.clear_tall *= _smooth(np.hypot(self.s - ms, self.d - md), 1.6, 2.4)

    def _clearings(self):

        s, d = self.s, self.d
        allv, big = np.ones(len(s)), np.ones(len(s))
        # the side road at the junction: a lane leaving at 60 degrees, splayed at its mouth
        t = (d - HW) / math.sin(math.radians(60.0))
        off = np.abs(s - (JUNCTION_S + t * math.cos(math.radians(60.0)))) * math.sin(math.radians(60.0))
        half = JUNCTION_HALF_W + 1.6 * np.clip(1.0 - (d - HW) / 2.5, 0.0, 1.0)
        allv *= _smooth(off, half - 0.2, half + 0.5)
        for name, ms, md, pk in W.MARKS:
            if pk != 'FURNI' or md < 0.5:
                continue
            r = math.hypot(1.0, 1.0)
            dist = np.hypot(s - ms, d - md)
            if 'log_stack' in name:
                box = np.maximum(np.abs(s - ms) - 4.6, np.abs(d - md) - 1.7)
                allv *= _smooth(box, 0.3, 0.7)
            elif 'block' in name:
                allv *= _smooth(dist, 0.9, 1.2)
            elif 'fence' in name or 'junction_left' in name:
                pass
            else:
                allv *= _smooth(dist, 0.5, 0.7)
        fs0, fs1, fd = FENCE
        big *= 1.0 - (((s > fs0) & (s < fs1)) * (np.abs(d - fd) < 0.45))
        big *= 1.0 - (((s > W.place_s(1014.0)) & (s < W.place_s(1050.0))) * (d < W.place_d(3.3)))          # the culvert parapet and wall foot
        for cs, cl in CHEWS:                                               # where a wheel ran wide nothing is left standing
            lens = np.sqrt(np.clip(1.0 - ((s - cs) / (cl * 0.5)) ** 2, 0.0, 1.0))
            allv *= 1.0 - _smooth(0.08 + CHEW_W * 0.85 * lens - (d - HW), -0.05, 0.2) * (lens > 0.05) * (d > 0)
        for ms, md in MOLEHILLS:
            allv *= _smooth(np.hypot(s - ms, d - md), 0.16, 0.26)
        for ps, pd, pl, pw in JUNCTION_PUDDLES:
            allv *= _smooth(np.hypot((s - ps) / (pl * 0.5), (d - pd) / (pw * 0.5)), 0.95, 1.25)
        big *= allv
        return allv, big

    def along(self, values_by_habitat):
        """Factor along s (per cell) from a dict habitat -> factor."""
        v = np.zeros(len(self.sgrid))
        for h, along_s in self.hab.items():                  # a habitat the dict does not name: what its LIKE gets, else nothing
            f = values_by_habitat.get(h, values_by_habitat.get(LIKE.get(h), 0.0))
            if f:
                v += along_s * f
        return np.interp(self.s, self.sgrid, v)

    def grid(self, cells):
        g = np.zeros((self.ny, self.nx))
        g[self.iy, self.ix] = cells
        return g


# ================================================================== the shared ground material ================
def _rooms_image(M):
    """One packed picture over the strip's box: R needle carpet, G bare mud, B moss (2 m per pixel is enough)."""
    name = ID + "_rooms"
    img = bpy.data.images.get(name)
    k = 2                                                    # cells per pixel
    ny, nx = M.ny // k, M.nx // k
    s, d = M.s, M.d
    needle_left = M.along(dict(needle=1.0, brash=0.25, mixed=0.3, broadleaf=0.15))
    right = np.zeros(len(M.sgrid))
    for s0, s1 in RIGHT_NEEDLE:
        right[(M.sgrid >= s0) & (M.sgrid < s1)] = 1.0
    needle = np.where(d >= 0.0, needle_left, np.interp(s, M.sgrid, right))
    mud = np.zeros(len(s))
    for cs, cl in CHEWS:
        mud = np.maximum(mud, _smooth(cl * 0.5 + 0.6 - np.abs(s - cs), 0.0, 1.0) * _smooth(3.1 - d, 0.0, 0.8) * (d > 0))
    mud = np.maximum(mud, 0.8 * M.along(dict(mown=1.0)) * _smooth(3.2 - np.abs(d), 0.0, 1.2))
    mud = np.maximum(mud, 0.55 * M.along(dict(alder=1.0, brash=0.6)) * (d > 0))
    moss = np.clip(M.along(dict(needle=0.8, mixed=0.5, alder=0.5, broadleaf=0.6, fen=0.15, heath=0.2, birch=0.2, felled=0.2, brash=0.2, mown=0.2)), 0, 1)
    moss = np.where(d >= 0.0, moss, 0.4 + 0.4 * np.interp(s, M.sgrid, right))
    px = np.zeros((ny, nx, 4), np.float32)
    px[..., 3] = 1.0
    for c, v in enumerate((needle, mud, moss)):
        g = M.grid(np.clip(v, 0.0, 1.0))[:ny * k, :nx * k].reshape(ny, k, nx, k).max(axis=(1, 3))
        px[..., c] = g
    if img is None or tuple(img.size) != (nx, ny):
        if img is not None:
            bpy.data.images.remove(img)
        img = bpy.data.images.new(name, nx, ny, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()
    return img, (M.x0, M.y0, nx * k * MAP_CELL, ny * k * MAP_CELL)


def _material_grass(M):
    """COURSE_grass: the made ground of both verges and of the ditch. Wet in rain, matt when dry."""
    rain = base.wet()
    mat = bpy.data.materials.get("COURSE_grass") or bpy.data.materials.new("COURSE_grass")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    img, (x0, y0, wx, wy) = _rooms_image(M)

    def node(kind, x, y, **kw):
        n = N.new(kind)
        n.location = (x, y)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def rgb(c):
        return (c[0], c[1], c[2], 1.0)

    def mix(fac, a, b, x, y, blend='MIX'):
        n = node('ShaderNodeMix', x, y, data_type='RGBA', blend_type=blend)
        for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if hasattr(v, 'is_linked'):
                L.new(v, sock)
            elif isinstance(v, (tuple, list)):
                sock.default_value = rgb(v)
            else:
                sock.default_value = v
        return n.outputs[2]

    def mth(op, a, b=None, x=0, y=0, clamp=False):
        n = node('ShaderNodeMath', x, y, operation=op, use_clamp=clamp)
        for sock, v in ((n.inputs[0], a), (n.inputs[1], b)):
            if v is None:
                continue
            if hasattr(v, 'is_linked'):
                L.new(v, sock)
            else:
                sock.default_value = v
        return n.outputs[0]

    def noise(scale, detail, x, y, rough=0.55):
        n = node('ShaderNodeTexNoise', x, y)
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Roughness'].default_value = scale, detail, rough
        L.new(geo.outputs['Position'], n.inputs['Vector'])
        return n.outputs['Fac']

    def ramp(v, lo, hi, x, y):
        n = node('ShaderNodeMapRange', x, y, interpolation_type='SMOOTHSTEP')
        L.new(v, n.inputs[0])
        n.inputs[1].default_value, n.inputs[2].default_value = lo, hi
        return n.outputs[0]

    geo = node('ShaderNodeNewGeometry', -1500, 0)
    # the rooms picture, by world x and y
    mp = node('ShaderNodeMapping', -1300, 300)
    mp.inputs['Location'].default_value = (-x0 / wx, -y0 / wy, 0.0)
    mp.inputs['Scale'].default_value = (1.0 / wx, 1.0 / wy, 1.0)
    L.new(geo.outputs['Position'], mp.inputs['Vector'])
    tex = node('ShaderNodeTexImage', -1100, 300, image=img, interpolation='Cubic', extension='EXTEND')
    L.new(mp.outputs[0], tex.inputs['Vector'])
    sep = node('ShaderNodeSeparateColor', -850, 300)
    L.new(tex.outputs['Color'], sep.inputs[0])
    n_big, n_mid, n_fine, n_grain = noise(0.35, 3.0, -1300, -100), noise(2.2, 4.0, -1300, -300), noise(11.0, 5.0, -1300, -500), noise(75.0, 3.0, -1300, -700, 0.7)
    # how steep the face is (ditch sides, the right bank): bare soil shows there
    sn = node('ShaderNodeSeparateXYZ', -1300, 600)
    L.new(geo.outputs['Normal'], sn.inputs[0])
    steep = ramp(sn.outputs['Z'], 0.93, 0.72, -1100, 600)
    # the ditch's bottom, from the course's own attribute d (0 where a mesh has none)
    att = node('ShaderNodeAttribute', -1300, 800, attribute_name='d')
    bottom = mth('SUBTRACT', 1.0, ramp(mth('ABSOLUTE', mth('SUBTRACT', att.outputs['Fac'], D_DITCH, -1100, 800), None, -950, 800), 0.12, 0.42, -800, 800), -650, 800, True)
    k = 1.0 if rain else 2.4                                 # a dry ground is paler
    thatch = mix(n_mid, (0.036 * k, 0.050 * k, 0.014 * k), (0.054 * k, 0.062 * k, 0.022 * k), -700, -100)
    thatch = mix(ramp(n_fine, 0.35, 0.7, -900, -500), thatch, (0.028 * k, 0.047 * k, 0.012 * k), -500, -100)
    soil = mix(n_fine, (0.016 * k, 0.012 * k, 0.008 * k), (0.040 * k, 0.029 * k, 0.019 * k), -700, -300)
    needles = mix(n_fine, (0.021 * k, 0.014 * k, 0.008 * k), (0.044 * k, 0.030 * k, 0.017 * k), -700, -500)
    needles = mix(ramp(n_mid, 0.42, 0.75, -900, -700), needles, (0.014 * k, 0.010 * k, 0.007 * k), -500, -500)
    needles = mix(ramp(n_grain, 0.55, 0.8, -900, -850), needles, (0.065 * k, 0.047 * k, 0.028 * k), -350, -500)
    moss = mix(n_mid, (0.020 * k, 0.040 * k, 0.008 * k), (0.060 * k, 0.085 * k, 0.016 * k), -700, -700)
    # needle carpet where the rooms say so, torn by noise
    f_needle = ramp(mth('ADD', sep.outputs[0], mth('MULTIPLY', mth('SUBTRACT', n_mid, 0.5, -700, 200), 0.5, -600, 200), -500, 200), 0.38, 0.62, -350, 200)
    col = mix(f_needle, thatch, needles, -200, -100)
    f_moss = mth('MULTIPLY', ramp(n_big, 0.42, 0.62, -700, 0), mth('MULTIPLY', sep.outputs[2], ramp(n_fine, 0.3, 0.6, -700, 100), -500, 100), -350, 0)
    col = mix(f_moss, col, moss, 0, -100)
    # the ditch's bed is sodden leaf mould: dark, with wet glints in patches. One even sheen along it reads as a
    # cast concrete gutter (seen at 100 %, frame 240).
    bed_wet = mth('MULTIPLY', mth('MULTIPLY', bottom, ramp(n_mid, 0.40, 0.68, -700, 500), -550, 500), 0.7, -450, 500)
    f_shine = mth('MAXIMUM', mth('MULTIPLY', sep.outputs[1], ramp(n_mid, 0.3, 0.62, -700, 400), -500, 400), bed_wet, -350, 400)
    f_mud = mth('MAXIMUM', mth('MAXIMUM', f_shine, bottom, -280, 450), mth('MULTIPLY', steep, 0.8, -500, 600), -200, 400)
    col = mix(f_mud, col, soil, 200, -100)
    col = mix(mth('MULTIPLY', n_grain, 0.55, 200, -400), col, (0.0, 0.0, 0.0), 400, -100, 'MULTIPLY')
    bs = node('ShaderNodeBsdfPrincipled', 800, 0)
    L.new(col, bs.inputs['Base Color'])
    if rain:
        # wet is uneven: mud and the ditch's bottom shine, thatch and needles are damp and dull
        r0 = mth('SUBTRACT', 0.80, mth('MULTIPLY', f_shine, 0.48, 300, 300), 450, 300)
        r1 = mth('SUBTRACT', r0, mth('MULTIPLY', ramp(n_big, 0.5, 0.75, 300, 500), 0.16, 450, 500), 600, 300, True)
        L.new(mth('MAXIMUM', r1, 0.09, 700, 300), bs.inputs['Roughness'])
        L.new(mth('ADD', mth('MULTIPLY', f_shine, 0.4, 500, 500), 0.07, 600, 500), bs.inputs['Specular IOR Level'])      # a carpet of needles or thatch drinks: it does not mirror the sky
    else:
        bs.inputs['Roughness'].default_value = 0.93
        bs.inputs['Specular IOR Level'].default_value = 0.25
    bmp = node('ShaderNodeBump', 600, -300)
    bmp.inputs['Strength'].default_value, bmp.inputs['Distance'].default_value = 0.6, 0.03
    L.new(mth('ADD', mth('MULTIPLY', n_fine, 0.7, 300, -600), mth('MULTIPLY', n_grain, 0.3, 300, -750), 450, -650), bmp.inputs['Height'])
    L.new(bmp.outputs[0], bs.inputs['Normal'])
    out = node('ShaderNodeOutputMaterial', 1100, 0)
    L.new(bs.outputs[0], out.inputs['Surface'])
    mat["kind"] = 'soil'
    mat["made_by"] = ID
    return mat


def _mat(name, rgb, rough=0.6, **kw):

    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs['Base Color'].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    b.inputs['Roughness'].default_value = rough
    for k, v in kw.items():
        b.inputs[k].default_value = v
    return m


def _noisy(mat, scale=30.0, amount=0.5, bump=0.4, dist=0.01, rough_var=0.2):
    """Give a plain material grain: value noise on colour and roughness, a bump."""
    nt = mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    if nt.nodes.get("VG_noise"):
        return mat
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.name = "VG_noise"
    n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, 5.0
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    nt.links.new(geo.outputs['Position'], n.inputs['Vector'])
    base_col = tuple(b.inputs['Base Color'].default_value)
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    mx.inputs[6].default_value = tuple(c * (1.0 - amount) for c in base_col[:3]) + (1.0,)
    mx.inputs[7].default_value = tuple(min(1.0, c * (1.0 + amount)) for c in base_col[:3]) + (1.0,)
    nt.links.new(n.outputs['Fac'], mx.inputs[0])
    nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    r = b.inputs['Roughness'].default_value
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs[3].default_value, mr.inputs[4].default_value = max(0.02, r - rough_var), min(1.0, r + rough_var)
    nt.links.new(n.outputs['Fac'], mr.inputs[0])
    nt.links.new(mr.outputs[0], b.inputs['Roughness'])
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = bump, dist
    nt.links.new(n.outputs['Fac'], bp.inputs['Height'])
    nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return mat


def _mesh(name, verts, faces, mats, coll, smooth=True, attrs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(f) for f in faces])
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    for k, v in (attrs or {}).items():
        a = me.attributes.new(k, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.asarray(v, np.float32))
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


# ================================================================== the ground, only where nobody made it =====
def _course_has_ground():
    """(first stretch, second stretch): has a road package made the course's ground there?"""
    a = b = False
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.get("part") not in ('left', 'land'):
            continue
        at = ob.data.attributes.get('s')
        if at is None or not len(at.data):
            a = b = True
            continue
        s = at.data[len(at.data) // 2].value
        if s < base.S_SPLIT:
            a = True
        else:
            b = True
    return a, b


def _ground_fallback(C, coll, grass):
    """The strip's ground on C.height, for a build in which ROADA or ROADB is missing (their mesh is the real one)."""
    has_a, has_b = _course_has_ground()
    made = []
    cols = W.place_d(np.array([1.8, 2.1, 2.4, 2.7, 3.0, 3.15, 3.3, 3.45, 3.6, 3.75, 3.9, 4.05, 4.2, 4.5, 5.0, 5.7, 6.6, 7.8, 9.2, 10.8]), 0.0)
    for tag, s0, s1, has in (('a', 0.0, base.S_SPLIT, has_a), ('b', base.S_SPLIT, C.length - 0.3, has_b)):
        if has:
            continue
        s = np.arange(s0, s1 + 0.01, 0.5)
        S, D = np.meshgrid(s, cols, indexing='ij')
        P = _pts(C, S, D)
        P[..., 2] -= 0.004
        n, k = P.shape[:2]
        idx = np.arange(n * k).reshape(n, k)
        faces = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
        ob = _mesh("%s_ground_%s" % (ID, tag), P.reshape(-1, 3), faces.tolist(), grass, coll, attrs=dict(s=S.ravel(), d=D.ravel()))
        ob["fallback"] = True
        made.append(ob)
    return made


# ================================================================== what grows and lies: the fields =========
def _individuals(kind, count, wetv, extra=None):
    out = []
    for i in range(count):
        kw = dict(extra or {})
        seed = SEED + 7 * i + _stable(kind) % 50 + 3 * (_stable(sorted(kw.items())) % 17)
        sizes, heights = kw.pop('sizes', None), kw.pop('heights', None)
        if kind.startswith('tree:'):                          # a young tree of kit/flora/trees
            if heights:
                kw['height'] = float(heights[i % len(heights)])
            out.append(trees.make(kind[5:], seed=seed, wet=wetv, **kw))
            continue
        if sizes:
            kw['size'] = float(sizes[i % len(sizes)])
        out.append(under.make(kind, seed=seed, wet=wetv, **kw))
    return out


def _weather_grey(inds, amount, tag, tint=None):
    """Individuals of a layer weathered grey: each level of detail gets its own copy of the mesh with its vertex
    colours pulled towards a grey brown (the kit's individual stays as it is for every other layer)."""
    for n, ind in enumerate(inds):
        for k, ob in enumerate(ind.get('lods', ())):
            try:
                me = ob.data.copy()
                me.name = "%s_%s_%d_%d" % (ID, tag, n, k)
                for att in me.color_attributes:
                    m = len(att.data)
                    col = np.empty(m * 4, 'f')
                    att.data.foreach_get('color', col)
                    col = col.reshape(m, 4)
                    lum = (0.3 * col[:, 0] + 0.55 * col[:, 1] + 0.15 * col[:, 2])[:, None]
                    grey = lum * np.array([1.1, 1.0, 0.88], 'f') * 0.4
                    col[:, :3] = col[:, :3] * (1.0 - amount) + grey * amount
                    if amount > 0.0:                                      # sodden, not bleached: the kit's material pales a frond by its alpha
                        col[:, 3] *= 0.55
                    if tint is not None:                                  # a layer's own cast (the strip's yellow green, the straw of old grass)
                        col[:, :3] = np.clip(col[:, :3] * np.asarray(tint, 'f'), 0.0, 1.0)
                    att.data.foreach_set('color', col.ravel())
                me.update()
                ob.data = me
            except Exception as e:
                print("VERGEL grey: %s left as it is (%s)" % (ob.name, str(e)[:80]), flush=True)


def _fields(C, M, coll, G):
    wetv = 0.7 if base.wet() else 0.0
    made = {}
    for k, Ld in enumerate(tuple(LAYERS) + tuple(GREEN_LAYERS)):
        t0 = time.time()
        srcs = []
        for spec in Ld['kinds']:
            kind, count, weight = spec[0], spec[1], spec[2]
            extra = spec[3] if len(spec) > 3 else None
            ktint = None
            if extra and 'tint' in extra:                             # a cast on this kind alone
                extra = dict(extra)
                ktint = extra.pop('tint')
            inds = _individuals(kind, count, wetv, extra)
            if Ld.get('grey') or Ld.get('tint') or ktint:
                _weather_grey(inds, Ld.get('grey', 0.0), Ld['name'] + str(len(srcs)), ktint or Ld.get('tint'))
            srcs.append((inds, weight))
        cells = M.along(Ld['hab']) * (M.clear_big if Ld.get('big') else M.clear_all)
        if Ld.get('tall'):
            cells = cells * M.clear_tall
        rule = Ld['per_m2'] * scatter.painted(M.grid(cells), M.bounds) * scatter.band(C, Ld['bands'], fade=Ld['fade'], side='left')
        if Ld.get('noise'):
            big, small, opn, sharp = Ld['noise']
            rule = rule * scatter.noise(big, small, open=opn, sharp=sharp, seed=SEED + _stable(Ld['name']) % 331)
        zone = scatter.along(C, 0.0, C.length - 0.2, Ld.get('d0', D_IN - 0.05), D_OUT)
        ob = scatter.field("%s_%s" % (ID, Ld['name']), srcs, G, rule, spacing=Ld.get('spacing'), zone=zone, seed=SEED + _stable(Ld['name']) % 977, course=C,
                           align=Ld['align'], size=Ld['size'], lean=Ld['lean'], sink=Ld['sink'], collection=coll, land=Ld.get('land', True))
        made[Ld['name']] = ob
        try:
            n = len(ob.data.vertices)
        except Exception:
            n = -1
        print("VERGEL field %-10s %7d things, %.1f s" % (Ld['name'], n, time.time() - t0), flush=True)
    return made


def _wake_group():
    """Geometry Nodes: every plant of a field leans away from RIG_car as it passes and shivers behind it."""
    name = ID + "_wake"
    ng = bpy.data.node_groups.get(name)
    if ng is not None:
        return ng
    car = bpy.data.objects.get("RIG_car")
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for label, v in (('Reach', WAKE_REACH), ('Angle', WAKE_ANGLE)):
        ng.interface.new_socket(label, in_out='INPUT', socket_type='NodeSocketFloat').default_value = v
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links

    def new(kind, **kw):
        n = N.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def put(sock, v):
        if hasattr(v, 'is_linked'):
            L.new(v, sock)
        elif isinstance(v, (tuple, list)):
            sock.default_value = tuple(v)
        else:
            sock.default_value = v

    def mth(op, a, b=None, c=None):
        n = new('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                put(n.inputs[i], v)
        return n.outputs[0]

    def vec(op, a, b=None, scale=None):
        n = new('ShaderNodeVectorMath', operation=op)
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        if scale is not None:
            put(n.inputs['Scale'], scale)
        return n.outputs['Value' if op in ('LENGTH', 'DOT_PRODUCT') else 'Vector']

    gi, go = new('NodeGroupInput'), new('NodeGroupOutput')
    t = new('GeometryNodeInputSceneTime').outputs['Seconds']
    pos = new('GeometryNodeInputPosition').outputs[0]
    me = new('GeometryNodeObjectInfo', transform_space='ORIGINAL')
    L.new(new('GeometryNodeSelfObject').outputs[0], me.inputs['Object'])
    world = new('FunctionNodeTransformPoint')
    put(world.inputs['Vector'], pos)
    put(world.inputs['Transform'], me.outputs['Transform'])
    rig = new('GeometryNodeObjectInfo', transform_space='ORIGINAL')
    if car is not None:
        rig.inputs['Object'].default_value = car
    v = vec('SUBTRACT', world.outputs[0], rig.outputs['Location'])
    inv = new('FunctionNodeInvertRotation')
    put(inv.inputs[0], rig.outputs['Rotation'])
    loc = new('FunctionNodeRotateVector')                    # the plant's place in the car's frame: x ahead, y left
    put(loc.inputs['Vector'], v)
    put(loc.inputs['Rotation'], inv.outputs[0])
    sep = new('ShaderNodeSeparateXYZ')
    put(sep.inputs[0], loc.outputs[0])
    x, y = sep.outputs[0], sep.outputs[1]
    # strongest beside the rear wheels and for some metres behind; nothing ahead of the nose
    along = mth('POWER', 2.718, mth('MULTIPLY', mth('POWER', mth('DIVIDE', mth('ADD', x, 3.0), 4.5), 2.0), -1.0))
    across = mth('POWER', 2.718, mth('MULTIPLY', mth('POWER', mth('DIVIDE', y, gi.outputs['Reach']), 2.0), -1.0))
    amount = mth('MULTIPLY', along, across)
    nz = new('ShaderNodeTexNoise', noise_dimensions='4D')
    put(nz.inputs['Vector'], world.outputs[0])
    put(nz.inputs['W'], mth('MULTIPLY', t, 5.0))
    nz.inputs['Scale'].default_value = 0.9
    nz.inputs['Detail'].default_value = 1.0
    shiver = mth('ADD', 0.45, mth('MULTIPLY', nz.outputs['Fac'], 1.1))
    angle = mth('MULTIPLY', mth('MULTIPLY', gi.outputs['Angle'], amount), shiver)
    # which way: outwards from the car's side and along with it
    side = vec('NORMALIZE', vec('MULTIPLY', v, (1.0, 1.0, 0.0)))
    fwd = new('FunctionNodeRotateVector')
    put(fwd.inputs['Vector'], (1.0, 0.0, 0.0))
    put(fwd.inputs['Rotation'], rig.outputs['Rotation'])
    way = vec('NORMALIZE', vec('ADD', vec('SCALE', side, scale=0.7), vec('SCALE', vec('MULTIPLY', fwd.outputs[0], (1.0, 1.0, 0.0)), scale=0.7)))
    axis = vec('CROSS_PRODUCT', (0.0, 0.0, 1.0), way)
    minv = new('FunctionNodeInvertRotation')
    put(minv.inputs[0], me.outputs['Rotation'])
    ax = new('FunctionNodeRotateVector')
    put(ax.inputs['Vector'], axis)
    put(ax.inputs['Rotation'], minv.outputs[0])
    rot = new('FunctionNodeAxisAngleToRotation')
    L.new(ax.outputs[0], rot.inputs['Axis'])
    L.new(angle, rot.inputs['Angle'])
    ri = new('GeometryNodeRotateInstances')
    ri.inputs['Local Space'].default_value = False
    L.new(gi.outputs['Geometry'], ri.inputs['Instances'])
    L.new(rot.outputs[0], ri.inputs['Rotation'])
    L.new(pos, ri.inputs['Pivot Point'])
    L.new(ri.outputs[0], go.inputs[0])
    return ng


def _wind(fields):
    """Wind (kit/flora/wind.py) and the car's wake on what is long enough to bend. Both live in the file."""
    obs = [fields[Ld['name']] for Ld in tuple(LAYERS) + tuple(GREEN_LAYERS) if Ld.get('wind') is True and Ld['name'] in fields]
    if not obs:
        return obs
    mods = wind.sway(obs, strength=WIND_STRENGTH, gust=WIND_GUST, seed=SEED, direction_deg=WIND_DIR, speed=7.0, blur=False)

    leafy = [fields[Ld['name']] for Ld in tuple(LAYERS) + tuple(GREEN_LAYERS) if Ld.get('wind') == 'leaf' and Ld['name'] in fields]
    if leafy:
        try:
            for md in wind.sway(leafy, strength=WIND_STRENGTH, gust=WIND_GUST, seed=SEED + 1, direction_deg=WIND_DIR, speed=7.0, blur=False):
                if md.id_data in leafy and md.node_group is not None:
                    for it in md.node_group.interface.items_tree:
                        if getattr(it, 'item_type', '') == 'SOCKET' and it.in_out == 'INPUT' and it.name == 'Trunk':
                            md[it.identifier] = 8.0
        except Exception as e:
            print("VERGEL wind on the bushes left out (%s)" % str(e)[:120], flush=True)
    for md in mods:                                         # grass and fronds lean far more than a trunk: the kit's Trunk is theirs to raise
        if md.id_data in obs and md.node_group is not None:
            for it in md.node_group.interface.items_tree:
                if getattr(it, 'item_type', '') == 'SOCKET' and it.in_out == 'INPUT' and it.name == 'Trunk':
                    md[it.identifier] = WIND_LEAN
    if bpy.data.objects.get("RIG_car") is not None:
        ng = _wake_group()
        for ob in obs:
            md = ob.modifiers.get(ID + "_wake") or ob.modifiers.new(ID + "_wake", 'NODES')
            md.node_group = ng
    return obs


# ================================================================== the ditch's water ========================
def _water_material(rain):
    if rain:
        m = _mat(ID + "_ditchwater", (0.012, 0.009, 0.006), 0.03)
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs['Specular IOR Level'].default_value = 0.6
        nt = m.node_tree
        if not nt.nodes.get("VG_rings"):
            # rain on the water: rings as a bump (their cells drift with Scene Time by the W of the noise)
            geo = nt.nodes.new('ShaderNodeNewGeometry')
            vo = nt.nodes.new('ShaderNodeTexVoronoi')
            vo.name = "VG_rings"
            vo.feature = 'F1'
            vo.inputs['Scale'].default_value = 5.0
            nt.links.new(geo.outputs['Position'], vo.inputs['Vector'])

            def _m(op, a, b=None, c=None):
                n = nt.nodes.new('ShaderNodeMath')
                n.operation = op
                for sock, v in zip(n.inputs, (a, b, c)):
                    if v is None:
                        continue
                    if hasattr(v, 'is_linked'):
                        nt.links.new(v, sock)
                    else:
                        sock.default_value = v
                return n.outputs[0]

            def _fall(v, lo, hi):
                n = nt.nodes.new('ShaderNodeMapRange')
                n.interpolation_type = 'SMOOTHSTEP'
                nt.links.new(v, n.inputs[0])
                n.inputs[1].default_value, n.inputs[2].default_value = lo, hi
                n.inputs[3].default_value, n.inputs[4].default_value = 1.0, 0.0
                return n.outputs[0]

            # (the Voronoi's distance is in cells, not metres: a cell is 0.2 m)
            # a drop's ring is one short wave packet at its own radius (its age), in fewer than half of the cells:
            # rings that fill every cell to its border read as an engraved pattern (seen from above the pool at s 190)
            age = _m('MULTIPLY', vo.outputs['Color'], 1.0)
            off = _m('SUBTRACT', vo.outputs['Distance'], _m('MULTIPLY_ADD', age, 0.75, 0.03))
            packet = _m('MULTIPLY', _m('SINE', _m('MULTIPLY', off, 45.0)), _fall(_m('ABSOLUTE', off), 0.0, 0.10))
            sn = nt.nodes.new('ShaderNodeMath')
            sn.operation = 'MULTIPLY'
            nt.links.new(packet, sn.inputs[0])
            nt.links.new(_fall(age, 0.42, 0.56), sn.inputs[1])
            no = nt.nodes.new('ShaderNodeTexNoise')
            no.inputs['Scale'].default_value = 3.0
            nt.links.new(geo.outputs['Position'], no.inputs['Vector'])
            ad = nt.nodes.new('ShaderNodeMath')
            ad.operation = 'MULTIPLY_ADD'
            ad.inputs[1].default_value = 0.35
            nt.links.new(sn.outputs[0], ad.inputs[0])
            nt.links.new(no.outputs['Fac'], ad.inputs[2])
            bp = nt.nodes.new('ShaderNodeBump')
            bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = 0.25, 0.004
            nt.links.new(ad.outputs[0], bp.inputs['Height'])
            nt.links.new(bp.outputs[0], b.inputs['Normal'])
            # what floats on a forest ditch in autumn: rafts of needles and leaves, matt, in patches; single
            # leaves between them. Without them the water is one clean band of sky.
            big = nt.nodes.new('ShaderNodeTexNoise')
            big.inputs['Scale'].default_value = 1.15
            big.inputs['Detail'].default_value = 5.0
            big.inputs['Roughness'].default_value = 0.68
            nt.links.new(geo.outputs['Position'], big.inputs['Vector'])
            raft = nt.nodes.new('ShaderNodeMapRange')
            raft.interpolation_type = 'SMOOTHSTEP'
            raft.inputs[1].default_value, raft.inputs[2].default_value = 0.49, 0.57
            nt.links.new(big.outputs['Fac'], raft.inputs[0])
            fine = nt.nodes.new('ShaderNodeTexNoise')
            fine.inputs['Scale'].default_value = 42.0
            fine.inputs['Detail'].default_value = 1.0
            nt.links.new(geo.outputs['Position'], fine.inputs['Vector'])
            fleck = nt.nodes.new('ShaderNodeMapRange')
            fleck.interpolation_type = 'SMOOTHSTEP'
            fleck.inputs[1].default_value, fleck.inputs[2].default_value = 0.64, 0.68
            nt.links.new(fine.outputs['Fac'], fleck.inputs[0])
            cover = nt.nodes.new('ShaderNodeMath')
            cover.operation = 'MAXIMUM'
            nt.links.new(raft.outputs[0], cover.inputs[0])
            nt.links.new(fleck.outputs[0], cover.inputs[1])
            cell = nt.nodes.new('ShaderNodeTexVoronoi')
            cell.inputs['Scale'].default_value = 36.0
            nt.links.new(geo.outputs['Position'], cell.inputs['Vector'])
            pw = nt.nodes.new('ShaderNodeMath')
            pw.operation = 'POWER'
            pw.inputs[1].default_value = 2.6
            nt.links.new(cell.outputs['Color'], pw.inputs[0])
            leaf = nt.nodes.new('ShaderNodeMix')
            leaf.data_type = 'RGBA'
            leaf.inputs[6].default_value = (0.032, 0.021, 0.012, 1.0)      # sodden needles
            leaf.inputs[7].default_value = (0.20, 0.115, 0.032, 1.0)       # a birch leaf, face up
            nt.links.new(pw.outputs[0], leaf.inputs[0])
            col = nt.nodes.new('ShaderNodeMix')
            col.data_type = 'RGBA'
            col.inputs[6].default_value = (0.012, 0.009, 0.006, 1.0)
            nt.links.new(cover.outputs[0], col.inputs[0])
            nt.links.new(leaf.outputs[2], col.inputs[7])
            nt.links.new(col.outputs[2], b.inputs['Base Color'])
            ro = nt.nodes.new('ShaderNodeMapRange')
            ro.inputs[3].default_value, ro.inputs[4].default_value = 0.03, 0.62
            nt.links.new(cover.outputs[0], ro.inputs[0])
            nt.links.new(ro.outputs[0], b.inputs['Roughness'])
            sp = nt.nodes.new('ShaderNodeMapRange')
            sp.inputs[3].default_value, sp.inputs[4].default_value = 0.6, 0.18
            nt.links.new(cover.outputs[0], sp.inputs[0])
            nt.links.new(sp.outputs[0], b.inputs['Specular IOR Level'])
        return m
    return _noisy(_mat(ID + "_ditchsilt", (0.115, 0.095, 0.068), 0.95), 40.0, 0.35, 0.5, 0.006)


def _ditch_water(C, coll):
    """Water standing behind small dams in the ditch (in rain); the same places as pale dried silt when dry."""
    rain = base.wet()
    mat = _water_material(rain)
    step = 0.4
    ds = np.linspace(D_DITCH0 + 0.02, D_DITCH1 - 0.02, 41)
    made, dams = [], []
    for k, (sd, depth, what) in enumerate(DITCH_DAMS):
        if sd > C.length - 30:
            continue
        zb = lambda s: float(_pts(C, np.array([s]), np.array([D_DITCH]))[0, 2])
        up = 1.0 if zb(sd + 3.0) > zb(sd - 3.0) else -1.0
        level = zb(sd) + depth if rain else zb(sd) + 0.25 * depth
        st = sd + up * np.arange(-0.6, POOL_MAX_M, step)
        S, Dd = np.meshgrid(st, ds, indexing='ij')
        P = _pts(C, S, Dd)
        rng = _rng('pool', k)
        V, F, rows = [], [], []
        for i in range(len(st)):
            h = P[i, :, 2]
            under_w = h < level
            if i > 2 and not under_w.any():
                break
            if not under_w.any():
                continue
            j = np.nonzero(under_w)[0]
            j0, j1 = j[0], j[-1]
            wob = rng.normal(0.0, 0.012, 2)
            a = P[i, j0].copy()
            b = P[i, j1].copy()
            if j0 > 0:
                f = (level - P[i, j0, 2]) / max(1e-6, P[i, j0 - 1, 2] - P[i, j0, 2])
                a = P[i, j0] + (P[i, j0 - 1] - P[i, j0]) * min(1.0, f + wob[0])
            if j1 < len(ds) - 1:
                f = (level - P[i, j1, 2]) / max(1e-6, P[i, j1 + 1, 2] - P[i, j1, 2])
                b = P[i, j1] + (P[i, j1 + 1] - P[i, j1]) * min(1.0, f + wob[1])
            m = (a + b) / 2
            for p in (a, (a + m) / 2, m, (b + m) / 2, b):
                V.append((p[0], p[1], level))
            rows.append(i)
        if len(rows) < 3:
            continue
        n = len(rows)
        for r in range(n - 1):
            for c in range(4):
                F.append((r * 5 + c, r * 5 + c + 1, (r + 1) * 5 + c + 1, (r + 1) * 5 + c))
        ob = _mesh("%s_ditch_%s_%02d" % (ID, 'water' if rain else 'silt', k), V, F, mat, coll)
        ob["level"] = level
        ob["dam"] = what
        made.append(ob)
        dams.append((sd, up, what, level))
    return made, dams


def _dams(C, coll, dams, wetv):
    """What holds the water back: a fallen branch across the ditch, a wad of leaves and twigs, a bar of silt."""
    made = []
    silt = _noisy(_mat(ID + "_silt", (0.045, 0.034, 0.024) if base.wet() else (0.20, 0.165, 0.12), 0.62 if base.wet() else 0.95), 45.0, 0.4, 0.6, 0.008)
    for k, (sd, up, what, level) in enumerate(dams):
        rng = _rng('dam', k)
        p = _pt(C, sd - up * 0.15, D_DITCH)
        yaw = _heading(C, sd)
        if what == 'branch':
            br = under.make('branch', seed=SEED + 100 + k, size=2.2 + 0.5 * rng.random(), wet=wetv)
            o = bpy.data.objects.new("%s_dam_branch_%02d" % (ID, k), br['lods'][0].data)
            coll.objects.link(o)
            o.location = (p.x, p.y, level + 0.02)
            o.rotation_euler = (rng.normal(0, 0.06), rng.normal(0.05, 0.05), yaw + math.pi / 2 + rng.normal(0, 0.35))
            made.append(o)
            for j in range(2):
                tw = under.make('twig', seed=SEED + 120 + 3 * k + j, wet=wetv)
                o = bpy.data.objects.new("%s_dam_twig_%02d_%d" % (ID, k, j), tw['lods'][0].data)
                coll.objects.link(o)
                q = _pt(C, sd + up * (0.1 + 0.25 * j), D_DITCH + rng.normal(0, 0.12))
                o.location = (q.x, q.y, level + 0.004)
                o.rotation_euler = (0, 0, rng.uniform(0, 6.28))
                made.append(o)
        if what in ('leaves', 'branch'):
            for j in range(4):
                lf = under.make('litter_beech' if (k + j) % 2 else 'litter_birch', seed=SEED + 140 + k * 5 + j, wet=wetv)
                o = bpy.data.objects.new("%s_dam_leaves_%02d_%d" % (ID, k, j), lf['lods'][0].data)
                coll.objects.link(o)
                q = _pt(C, sd - up * (0.05 + 0.12 * j) + rng.normal(0, 0.05), D_DITCH + rng.normal(0, 0.14))
                o.location = (q.x, q.y, max(q.z, level - 0.03) + 0.012 * j)
                o.rotation_euler = (rng.normal(0, 0.12), rng.normal(0, 0.12), rng.uniform(0, 6.28))
                o.scale = (1.0 + 0.5 * rng.random(),) * 3
                made.append(o)
        # a bar of silt across the bottom
        V, F = [], []
        nu, nv = 9, 7
        for i in range(nu):
            for j in range(nv):
                u, v = i / (nu - 1) - 0.5, j / (nv - 1) - 0.5
                q = _pt(C, sd - up * 0.25 + u * 0.7, D_DITCH + v * 0.75)
                hump = math.cos(u * math.pi) ** 2 * math.cos(v * math.pi) ** 1.2
                z = max(q.z - 0.01, min(level + 0.012, q.z + 0.3) * hump + (q.z - 0.01) * (1 - hump)) + 0.008 * rng.random()
                V.append((q.x, q.y, z))
        for i in range(nu - 1):
            for j in range(nv - 1):
                F.append((i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1))
        made.append(_mesh("%s_dam_silt_%02d" % (ID, k), V, F, silt, coll))
    return made


# ================================================================== what is out of order ====================
def _soil_materials():
    rain = base.wet()
    k = 1.0 if rain else 2.6
    mud = _noisy(_mat(ID + "_mud", (0.034 * k, 0.023 * k, 0.014 * k), 0.44 if rain else 0.9, **{'Specular IOR Level': 0.3 if rain else 0.2}), 55.0, 0.5, 0.8, 0.014, 0.2)
    soil = _noisy(_mat(ID + "_soil", (0.028 * k, 0.019 * k, 0.012 * k), 0.55 if rain else 0.95), 90.0, 0.5, 0.9, 0.015, 0.2)
    return mud, soil


def _chews(C, coll, mud):
    """The verge chewed by a wheel that ran wide: a lens of pressed mud with lug prints between squeezed-up, lumpy shoulders."""
    made = []
    for k, (cs, cl) in enumerate(CHEWS):
        rng = _rng('chew', k)
        s = np.arange(cs - cl / 2, cs + cl / 2, 0.035)
        vcol = np.linspace(0.0, 1.0, 15)                              # across the patch, from the tarmac side outwards
        S, Vv = np.meshgrid(s, vcol, indexing='ij')
        u = (S - cs) / (cl / 2)
        lens = np.sqrt(np.clip(1.0 - u * u, 0.0, 1.0))               # the wheel comes in and goes out again: a lens, not a strip
        rag = 1.0 + 0.18 * np.sin(S * 4.3 + k) + 0.10 * np.sin(S * 11.7 + 2 * k)
        width = (0.2 + (CHEW_W + 0.1) * lens) * rag                   # metres across at this station
        inner = HW - 0.08 - 0.14 * lens                               # how far it smears onto the tarmac
        D = inner + Vv * width
        P = _pts(C, S, D)
        tc = 0.42                                                     # the tyre's line, as a share of the width
        track = np.exp(-((Vv - tc) / 0.16) ** 2) * lens
        ridge = (np.exp(-((Vv - 0.16) / 0.07) ** 2) * 0.6 + np.exp(-((Vv - 0.72) / 0.10) ** 2)) * lens
        lugs = 0.008 * np.abs(np.sin(S * math.pi / 0.085 + np.where(Vv > tc, 1.2, 0.0)))
        lumps = 0.02 * np.sin(S * 7.3 + D * 5.1 + k) * np.sin(S * 3.1 - D * 9.7) + 0.012 * np.sin(S * 17.0 + D * 13.0)
        edge = _smooth(Vv, 0.0, 0.1) * _smooth(1.0 - Vv, 0.0, 0.14) * _smooth(lens, 0.0, 0.3)
        z = (0.010 + ridge * (0.05 + lumps) + 0.5 * np.abs(lumps) + track * (lugs - 0.006)) * edge - 0.012 * (1.0 - edge)
        z = np.where(D < HW, np.minimum(z, 0.004 + 0.008 * ridge * edge), z)      # on the tarmac only a smear
        P[..., 2] += z + rng.normal(0.0, 0.002, z.shape) * edge
        n, m = P.shape[:2]
        idx = np.arange(n * m).reshape(n, m)
        F = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
        made.append(_mesh("%s_chew_%02d" % (ID, k), P.reshape(-1, 3), F.tolist(), mud, coll))
    return made


def _lump(name, rng, size, flat, mats):
    """A clod: a lumpy ball, flat below."""
    nu, nv = 12, 7
    V0 = [(0.0, 0.0, 1.0)] + [(math.sin(math.pi * a / nv) * math.cos(2 * math.pi * b / nu), math.sin(math.pi * a / nv) * math.sin(2 * math.pi * b / nu),
                                math.cos(math.pi * a / nv)) for a in range(1, nv) for b in range(nu)] + [(0.0, 0.0, -1.0)]
    F0 = [(0, 1 + b, 1 + (b + 1) % nu) for b in range(nu)]
    for a in range(nv - 2):
        F0 += [(1 + a * nu + b, 1 + (a + 1) * nu + b, 1 + (a + 1) * nu + (b + 1) % nu, 1 + a * nu + (b + 1) % nu) for b in range(nu)]
    F0 += [(len(V0) - 1, 1 + (nv - 2) * nu + (b + 1) % nu, 1 + (nv - 2) * nu + b) for b in range(nu)]
    V = np.asarray(V0, float)
    ph = rng.uniform(0, 6.28, 6)
    r = 1.0 + 0.22 * np.sin(V[:, 0] * 3.1 + ph[0]) * np.sin(V[:, 1] * 2.7 + ph[1]) + 0.16 * np.sin(V[:, 2] * 5.3 + ph[2]) * np.sin(V[:, 0] * 6.1 + ph[3]) \
        + 0.08 * rng.normal(0, 1, len(V))
    V = V * r[:, None] * np.array([size * rng.uniform(0.8, 1.3), size * rng.uniform(0.7, 1.1), size * flat])
    V[:, 2] = np.maximum(V[:, 2], -size * flat * 0.35)
    V[:, 2] += size * flat * 0.35
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], F0)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update()
    return me


def _linked(name, data, coll, loc, rot=(0, 0, 0), scale=1.0):
    o = bpy.data.objects.new(name, data)
    coll.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    o.scale = (scale,) * 3 if not isinstance(scale, (tuple, list)) else scale
    return o


def _clods(C, coll, soil, wetv):
    """Clods of turf thrown onto the tarmac's edge where a wheel ran wide (and a few elsewhere)."""
    rng = _rng('clods')
    lumps = [_lump("%s_clod_%d" % (ID, i), _rng('clod', i), 0.03 + 0.012 * i, 0.55, [soil]) for i in range(6)]
    tufts = [under.make('turf', seed=SEED + 300 + i, wet=wetv, trodden=0.5)['lods'][0].data for i in range(4)]
    places = []
    for cs, cl in CHEWS:
        for j in range(CLODS_PER_CHEW):
            places.append((cs + rng.uniform(-cl / 2, cl / 2 + 2.5), W.place_d(rng.uniform(1.25, 1.85), 0.0)))
        places.append((cs + rng.uniform(-1, 3), W.place_d(rng.uniform(0.7, 1.2), 0.0)))
    made = []
    for n, (s, d) in enumerate(places):
        p = _pt(C, s, d)
        i = int(rng.integers(0, len(lumps)))
        made.append(_linked("%s_clod_%03d" % (ID, n), lumps[i], coll, (p.x, p.y, p.z + 0.001), (rng.normal(0, 0.15), rng.normal(0, 0.15), rng.uniform(0, 6.28)),
                            rng.uniform(0.7, 1.5)))
        if n % 2 == 0:
            made.append(_linked("%s_clod_tuft_%03d" % (ID, n), tufts[n % len(tufts)], coll, (p.x, p.y, p.z + 0.02), (rng.uniform(-1.3, 1.3), rng.uniform(-0.9, 0.9),
                                rng.uniform(0, 6.28)), rng.uniform(0.35, 0.6)))
    return made


def _molehills(C, coll, soil):
    rng = _rng('moles')
    meshes = []
    for i in range(4):
        r0, h0 = 0.17 + 0.03 * i, 0.10 + 0.02 * i
        V, F = [(0.0, 0.0, h0)], []
        rings, seg = 7, 16
        g = _rng('mole', i)
        for a in range(1, rings + 1):
            rr = a / rings
            for b in range(seg):
                th = 2 * math.pi * b / seg
                wob = 1.0 + 0.12 * math.sin(3 * th + i) + 0.06 * g.normal()
                z = h0 * (math.cos(rr * math.pi / 2) ** 1.3) * (1.0 + 0.12 * g.normal() * rr) - (0.012 if a == rings else 0.0)
                V.append((r0 * rr * wob * math.cos(th), r0 * rr * wob * math.sin(th), z))
        F += [(0, 1 + b, 1 + (b + 1) % seg) for b in range(seg)]
        for a in range(rings - 1):
            for b in range(seg):
                p, q = 1 + a * seg + b, 1 + a * seg + (b + 1) % seg
                F.append((p, p + seg, q + seg, q))
        me = bpy.data.meshes.new("%s_molehill_%d" % (ID, i))
        me.from_pydata(V, [], F)
        me.materials.append(soil)
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        meshes.append(me)
    made = []
    for n, (s, d) in enumerate(MOLEHILLS):
        p = _pt(C, s, d)
        made.append(_linked("%s_molehill_%02d" % (ID, n), meshes[n % len(meshes)], coll, (p.x, p.y, p.z), (0, 0, rng.uniform(0, 6.28)), rng.uniform(0.8, 1.25)))
    return made


def _pipes(C, coll, wetv):
    """The ends of the plastic pipe that carries the ditch under the side road, each with a few stones packed round it."""
    rain = base.wet()
    pl = _noisy(_mat(ID + "_pipe", (0.012, 0.012, 0.013), 0.32 if rain else 0.5), 140.0, 0.3, 0.15, 0.002, 0.1)
    inner = _mat(ID + "_pipe_inside", (0.004, 0.004, 0.004), 0.9)
    made = []
    rng = _rng('pipes')
    for n, (s, dia, way) in enumerate(PIPES):
        r, length, seg = dia / 2, 1.3, 28
        V, F = [], []
        xs = np.arange(0.0, length + 1e-6, 0.0125)
        for i, x in enumerate(xs):
            rib = 0.011 * (0.5 + 0.5 * math.cos(2 * math.pi * x / 0.05))          # the ribs of a twin-wall pipe
            for b in range(seg):
                th = 2 * math.pi * b / seg
                V.append((x, (r + rib) * math.cos(th), (r + rib) * math.sin(th)))
        nr = len(xs)
        for i in range(nr - 1):
            for b in range(seg):
                F.append((i * seg + b, i * seg + (b + 1) % seg, (i + 1) * seg + (b + 1) % seg, (i + 1) * seg + b))
        base_i = len(V)
        for x, rr in ((0.0, r - 0.006), (length * 0.9, r - 0.006)):                # the smooth inner wall, seen at the mouth
            for b in range(seg):
                th = 2 * math.pi * b / seg
                V.append((x, rr * math.cos(th), rr * math.sin(th)))
        me = bpy.data.meshes.new("%s_pipe_%d" % (ID, n))
        lip = [(b, (b + 1) % seg, base_i + (b + 1) % seg, base_i + b) for b in range(seg)]
        bore = [(base_i + b, base_i + (b + 1) % seg, base_i + seg + (b + 1) % seg, base_i + seg + b) for b in range(seg)]
        me.from_pydata(V, [], F + lip + bore)
        me.materials.append(pl)
        me.materials.append(inner)
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.polygons.foreach_set('material_index', [0] * (len(F) + len(lip)) + [1] * len(bore))
        me.update()
        p = _pt(C, s, D_DITCH + 0.03)
        yaw = _heading(C, s) + (0.0 if way < 0 else math.pi) + rng.normal(0, 0.06)     # the mouth (x = 0) looks along the ditch, the body runs under the lane
        o = _linked("%s_pipe_%d" % (ID, n), me, coll, (p.x, p.y, p.z + r * 0.62), (rng.normal(0, 0.03), 0.03 + 0.02 * rng.random(), yaw))
        made.append(o)
        for j in range(4):                                                           # stones packed beside the mouth, half sunk
            st = under.make('stone', seed=SEED + 400 + 10 * n + j, wet=wetv, size=0.16 + 0.1 * rng.random(), moss=0.8, rounded=0.2)
            q = _pt(C, s - way * rng.uniform(0.2, 0.5), D_DITCH + (0.30 + 0.08 * rng.random()) * (1 if j % 2 else -1))
            made.append(_linked("%s_pipe_stone_%d_%d" % (ID, n, j), st['lods'][0].data, coll, (q.x, q.y, q.z - 0.03 + 0.04 * (j // 2)),
                                (rng.normal(0, 0.3), rng.normal(0, 0.3), rng.uniform(0, 6.28))))
    made.append(_crossing(C, coll))
    return made


def _crossing(C, coll):
    """The earth the side road crosses the ditch on, between the two pipe mouths (FURNI's apron lies on top of it)."""
    grass = bpy.data.materials.get("COURSE_grass")
    s0, s1 = PIPES[0][0] + 0.12, PIPES[1][0] - 0.12
    s = np.arange(s0, s1 + 0.01, 0.125)
    dcol = np.linspace(D_DITCH0 - 0.18, D_DITCH1 + 0.18, 13)
    S, D = np.meshgrid(s, dcol, indexing='ij')
    P = _pts(C, S, D)
    lip = P[:, [0], 2] + (P[:, [-1], 2] - P[:, [0], 2]) * ((D - dcol[0]) / (dcol[-1] - dcol[0]))      # a straight line from lip to lip
    ends = _smooth(np.minimum(S - s0, s1 - S), 0.0, 0.32)                                        # the two ends fall to the ditch's bed
    rng = _rng('crossing')
    top = lip - 0.035 + 0.012 * np.sin(S * 3.7 + D * 2.9) + rng.normal(0, 0.004, S.shape)
    P[..., 2] = np.where(ends > 0, np.maximum(P[..., 2] - 0.012, P[..., 2] * (1 - ends) + top * ends), P[..., 2] - 0.012)
    n, m = P.shape[:2]
    idx = np.arange(n * m).reshape(n, m)
    F = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    return _mesh(ID + "_crossing", P.reshape(-1, 3), F.tolist(), grass, coll)


def _rubbish(C, coll):
    """A bleached drinks can (two of them) and a scrap of a woven feed bag: what gets left beside a stage."""
    rain = base.wet()
    rng = _rng('rubbish')
    made = []
    can_m = _noisy(_mat(ID + "_can", (0.55, 0.50, 0.47), 0.42, Metallic=0.6), 160.0, 0.25, 0.2, 0.0015, 0.15)
    can_p = _noisy(_mat(ID + "_can_paint", (0.62, 0.36, 0.33), 0.55), 60.0, 0.35, 0.1, 0.001, 0.15)       # sun-bleached red gone pink, no name on it
    for n, (s, d, turn) in enumerate(CANS):
        r, h, seg = 0.033, 0.116, 20
        V, F, mi = [], [], []
        zs = [0.0, 0.004, 0.012, 0.03, 0.05, 0.07, 0.09, 0.104, 0.112, 0.116]
        rs = [0.024, 0.031, r, r, r, r, r, r, 0.029, 0.026]
        for i, (z, rr) in enumerate(zip(zs, rs)):
            crush = 1.0 - 0.45 * math.exp(-((z - 0.055 - 0.01 * n) / 0.022) ** 2)     # trodden in the middle
            for b in range(seg):
                th = 2 * math.pi * b / seg
                V.append((rr * math.cos(th), rr * math.sin(th) * crush + 0.004 * math.sin(3 * th + z * 60) * (1 - crush) * 4, z))
        for i in range(len(zs) - 1):
            for b in range(seg):
                F.append((i * seg + b, i * seg + (b + 1) % seg, (i + 1) * seg + (b + 1) % seg, (i + 1) * seg + b))
                mi.append(1 if 2 <= i <= 6 else 0)
        F.append(tuple(range(seg - 1, -1, -1)))
        F.append(tuple(range((len(zs) - 1) * seg, len(zs) * seg)))
        mi += [0, 0]
        me = bpy.data.meshes.new("%s_can_%d" % (ID, n))
        me.from_pydata(V, [], F)
        me.materials.append(can_m)
        me.materials.append(can_p)
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.polygons.foreach_set('material_index', mi)
        me.update()
        p = _pt(C, s, d)
        made.append(_linked("%s_can_%d" % (ID, n), me, coll, (p.x, p.y, p.z + 0.024), (math.pi / 2 + rng.normal(0, 0.1), rng.normal(0, 0.2), turn)))
    # the feed-bag scrap: woven white plastic with what is left of a blue band, crumpled, half in the brash
    bag_w = _noisy(_mat(ID + "_bag", (0.22, 0.215, 0.19) if not rain else (0.13, 0.125, 0.105), 0.62 if rain else 0.8), 420.0, 0.5, 0.5, 0.0012, 0.12)
    bag_b = _noisy(_mat(ID + "_bag_band", (0.16, 0.26, 0.42), 0.55), 420.0, 0.3, 0.5, 0.0012, 0.12)
    s, d = BAG
    nu, nv = 26, 18
    L, Wd = 0.62, 0.41
    yaw = _heading(C, s) + 0.7
    c, sn = math.cos(yaw), math.sin(yaw)
    p0 = _pt(C, s, d)
    V, F, mi = [], [], []
    ph = rng.uniform(0, 6.28, 8)
    for i in range(nu):
        for j in range(nv):
            u, v = i / (nu - 1) - 0.5, j / (nv - 1) - 0.5
            x, y = u * L * (1 - 0.12 * abs(v)), v * Wd * (1 - 0.3 * max(0.0, u)) + 0.03 * math.sin(u * 7 + ph[0])
            wx, wy = p0.x + c * x - sn * y, p0.y + sn * x + c * y
            zg = float(np.asarray(C.height(np.array([[wx, wy]])), float)[0])
            cr = 0.035 * math.sin(u * 11 + ph[1]) * math.sin(v * 9 + ph[2]) + 0.02 * math.sin(u * 23 + v * 17 + ph[3]) + 0.05 * max(0.0, u) ** 2 * 8
            V.append((wx, wy, zg + 0.03 + abs(cr) + 0.012 * math.sin(v * 31 + ph[4])))
    for i in range(nu - 1):
        for j in range(nv - 1):
            if (i > nu - 6 and j < 4 and (i + j) % 3 == 0) or (i < 2 and j > nv - 4):       # torn
                continue
            F.append((i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1))
            mi.append(1 if 5 <= i <= 8 or i == 11 else 0)
    me = bpy.data.meshes.new(ID + "_feedbag")
    me.from_pydata(V, [], F)
    me.materials.append(bag_w)
    me.materials.append(bag_b)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.polygons.foreach_set('material_index', mi)
    me.update()
    o = bpy.data.objects.new(ID + "_feedbag", me)
    coll.objects.link(o)
    so = o.modifiers.new("thick", 'SOLIDIFY')
    so.thickness = 0.0015
    made.append(o)
    return made


def _flat_bracken(C, coll, wetv):

    rng = _rng('flatbracken')
    inds = [under.make('bracken', seed=SEED + 500 + i, wet=wetv, season='autumn', trodden=0.58 + 0.06 * i) for i in range(3)]
    made = []
    for n, (s, d) in enumerate(FLAT_BRACKEN):
        p = _pt(C, s, d)
        made.append(_linked("%s_flatbracken_%02d" % (ID, n), inds[n % 3]['lods'][0].data, coll, (p.x, p.y, p.z + 0.01),
                            (rng.normal(0, 0.05), rng.normal(0, 0.05), _heading(C, s) + rng.normal(0.25, 0.3)), rng.uniform(0.85, 1.15)))
    return made


def _combed(C, coll, wetv, silt):
    """Grass combed flat where runoff leaves the road for the ditch, with the fan of silt it carried."""
    rng = _rng('combed')
    inds = [under.make('seedgrass', seed=SEED + 600 + i, wet=wetv, trodden=0.8 + 0.05 * i) for i in range(3)]
    tuss = [under.make('tussock', seed=SEED + 620 + i, wet=wetv, dry=0.5, trodden=0.75) for i in range(2)]
    made = []
    for n, (s, _) in enumerate(COMBED):
        yaw = _heading(C, s) + math.pi / 2 - 0.35 * (1 if float(np.asarray(C.at(np.array([s])).grade)[0]) > 0 else -1)   # across to the ditch, a little downhill
        for j in range(6):
            q = _pt(C, s + rng.normal(0, 0.28) + 0.12 * j, HW + 0.25 + 0.17 * j + rng.normal(0, 0.05))
            src = (tuss[j % 2] if j == 4 else inds[(n + j) % 3])['lods'][0].data
            made.append(_linked("%s_combed_%02d_%d" % (ID, n, j), src, coll, (q.x, q.y, q.z + 0.005), (0, 0, yaw + rng.normal(0, 0.22)), rng.uniform(0.6, 1.0)))
        # the silt fan at the ditch's lip
        nu, nv = 9, 11
        V, F = [], []
        for i in range(nu):
            for j in range(nv):
                u, v = i / (nu - 1) - 0.5, j / (nv - 1)
                wdt = 0.10 + 0.42 * v ** 0.8
                q = _pt(C, s + 0.5 + u * wdt + 0.07 * math.sin(v * 5 + n), HW + 0.62 + v * 0.72)
                edge = (1 - (2 * u) ** 2) * math.sin(min(1.0, v * 1.15) * math.pi) ** 0.6
                V.append((q.x, q.y, q.z - 0.012 + 0.022 * max(0.0, edge) + 0.003 * rng.random()))
        for i in range(nu - 1):
            for j in range(nv - 1):
                F.append((i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j))
        made.append(_mesh("%s_siltfan_%02d" % (ID, n), V, F, silt, coll))
    return made


def _junction_puddles(C, coll, mud):
    """Three puddles in the verge at the junction, in the hollows turning wheels have pressed (dry: cracked mud pans)."""
    rain = base.wet()
    water = _water_material(True) if rain else None
    made = []
    for n, (s, d, pl, pw) in enumerate(JUNCTION_PUDDLES):
        rng = _rng('puddle', n)
        yaw = _heading(C, s)
        c0 = _pt(C, s, d)
        cs, sn = math.cos(yaw), math.sin(yaw)
        rings, seg = 12, 36
        wob = [1.0 + 0.16 * math.sin(2 * b * 2 * math.pi / seg + n) + 0.09 * math.sin(5 * b * 2 * math.pi / seg + 2 * n) for b in range(seg)]
        ring_xy = lambda rr, b: (c0.x + cs * (pl / 2 * rr * wob[b] * math.cos(2 * math.pi * b / seg)) - sn * (pw / 2 * rr * wob[b] * math.sin(2 * math.pi * b / seg)),
                                 c0.y + sn * (pl / 2 * rr * wob[b] * math.cos(2 * math.pi * b / seg)) + cs * (pw / 2 * rr * wob[b] * math.sin(2 * math.pi * b / seg)))
        edge = np.array([ring_xy(1.0, b) for b in range(seg)])
        level = float(np.nanmax(np.asarray(C.height(edge), float))) + 0.004
        V, F = [(c0.x, c0.y, level - 0.02)], []
        for a in range(1, rings + 1):
            rr = 1.45 * a / rings
            for b in range(seg):
                x, y = ring_xy(rr, b)
                zg = float(np.asarray(C.height(np.array([[x, y]])), float)[0])
                if rr < 0.9:
                    z = level - 0.02 + 0.004 * rng.random()
                elif rr < 1.18:
                    z = level + 0.016 * math.sin((rr - 0.9) / 0.28 * math.pi / 2) + 0.006 * rng.random()
                else:
                    t = (rr - 1.18) / 0.27
                    z = (level + 0.016) * (1 - t) + (zg - 0.012) * t + 0.004 * rng.random()
                V.append((x, y, z))
        F += [(0, 1 + b, 1 + (b + 1) % seg) for b in range(seg)]
        for a in range(rings - 1):
            for b in range(seg):
                p, q = 1 + a * seg + b, 1 + a * seg + (b + 1) % seg
                F.append((p, q, q + seg, p + seg))
        made.append(_mesh("%s_puddle_bed_%d" % (ID, n), V, F, mud, coll))
        if rain:
            Vw = [(c0.x, c0.y, level)] + [(x, y, level) for x, y in (ring_xy(1.04, b) for b in range(seg))]
            Fw = [(0, 1 + b, 1 + (b + 1) % seg) for b in range(seg)]
            ob = _mesh("%s_puddle_%d" % (ID, n), Vw, Fw, water, coll)
            ob["level"] = level
            made.append(ob)
    return made


def _disorder(C, coll, wetv):
    mud, soil = _soil_materials()
    silt = bpy.data.materials.get(ID + "_silt") or _noisy(_mat(ID + "_silt", (0.045, 0.034, 0.024) if base.wet() else (0.20, 0.165, 0.12), 0.62 if base.wet() else 0.95), 45.0, 0.4, 0.6, 0.008)
    out = {}
    for name, fn, args in (('chews', _chews, (C, coll, mud)), ('clods', _clods, (C, coll, soil, wetv)), ('molehills', _molehills, (C, coll, soil)),
                           ('pipes', _pipes, (C, coll, wetv)), ('rubbish', _rubbish, (C, coll)), ('flat_bracken', _flat_bracken, (C, coll, wetv)),
                           ('combed', _combed, (C, coll, wetv, silt)), ('puddles', _junction_puddles, (C, coll, mud))):
        out[name] = fn(*args)
    return out


def _counts(coll, fields):
    """What stands in the collection, by kind of thing (for the inventory and the report)."""
    out = {'field_' + k: len(o.data.vertices) for k, o in fields.items()}
    kinds, meshes = {}, {}
    for o in coll.objects:
        if o.name.startswith(ID + "_") and o not in fields.values():
            key = o.name[len(ID) + 1:].rstrip('0123456789_')
            kinds[key] = kinds.get(key, 0) + 1
        if o.type == 'MESH' and o not in fields.values():
            meshes[o.data.name] = len(o.data.polygons)
    out.update({'n_' + k: v for k, v in sorted(kinds.items())})
    out['own_polygons'] = int(sum(v for k, v in meshes.items() if k.startswith(ID)))
    out['linked_kit_polygons'] = int(sum(v for k, v in meshes.items() if not k.startswith(ID)))
    out['instances'] = int(sum(len(o.data.vertices) for o in fields.values()))
    return out


def build():
    global HABITATS, RIGHT_NEEDLE
    t0 = time.time()
    C = base.course_of()
    coll = _coll()

    HABITATS, src, s_of = _clip_rooms(CLIP_LEFT, HABITATS_TYPED, mark=(JUNCTION_MARK, JUNCTION_ROOM, 'mown'))
    join = s_of(W.T_JOIN) + CLIP_LEAD
    RIGHT_NEEDLE = tuple((round(s_of(a) + CLIP_LEAD, 1), round(s_of(b) + CLIP_LEAD, 1)) for a, b in CLIP_RIGHT_NEEDLE) \
        + tuple((max(a, join), b) for a, b in RIGHT_NEEDLE_TYPED if b > join)
    print("VERGEL rooms along the course, stations from %s: %s" % (src, json.dumps(HABITATS)), flush=True)
    M = _Maps(C)
    grass = _material_grass(M)
    print("VERGEL maps and material %.1f s" % (time.time() - t0), flush=True)
    _ground_fallback(C, coll, grass)
    G = scatter.Ground(C, bounds=M.bounds)
    wetv = 0.7 if base.wet() else 0.0
    fields = _fields(C, M, coll, G)
    pools, dams = _ditch_water(C, coll)
    _dams(C, coll, dams, wetv)
    _disorder(C, coll, wetv)
    _wind(fields)
    counts = _counts(coll, fields)
    print("VERGEL counts " + json.dumps(counts), flush=True)
    print("VERGEL built in %.1f s: %d objects" % (time.time() - t0, len(coll.objects)), flush=True)


CHEWS, FLAT_BRACKEN, COMBED = W.place_rows(CHEWS), W.place_rows(FLAT_BRACKEN), W.place_rows(COMBED)
JUNCTION_PUDDLES, MOLEHILLS, PIPES, CANS = W.place_rows(JUNCTION_PUDDLES), W.place_rows(MOLEHILLS), W.place_rows(PIPES), W.place_rows(CANS)
BAG = W.place_rows((BAG,))[0]
HABITATS, RIGHT_NEEDLE = W.place_rows(HABITATS, (0, 1)), W.place_rows(RIGHT_NEEDLE, (0, 1))
JUNCTION_S = W.place_rows(JUNCTION_S)
FENCE = W.place_rows((FENCE,), (0, 1))[0]
DITCH_DAMS = W.place_rows(DITCH_DAMS)


LAYERS = tuple(dict(_l, bands=tuple((W.place_d(_a, 0.0), W.place_d(_b, 0.0), _f) for _a, _b, _f in _l['bands']),
                    **({'d0': W.place_d(_l['d0'], 0.0)} if 'd0' in _l else {})) for _l in LAYERS)
MOLEHILLS, FLAT_BRACKEN = W.place_rows(MOLEHILLS, (), d=(1,)), W.place_rows(FLAT_BRACKEN, (), d=(1,))
JUNCTION_PUDDLES, CANS = W.place_rows(JUNCTION_PUDDLES, (), d=(1,)), W.place_rows(CANS, (), d=(1,))
BAG = W.place_rows((BAG,), (), d=(1,))[0]
FENCE = W.place_rows((FENCE,), (), d=(2,))[0]
