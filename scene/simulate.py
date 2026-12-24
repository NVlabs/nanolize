"""Drive a four-wheel vehicle over the road surface, sampling motion and events at 480 Hz."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import numpy as np
import channels
import course
import world as W

RATE = 480.0
G = 9.81
SUB = 14  # coupled substeps per record
DS = 0.05                                    # the grid of the ground tables along the route, metres
D0, DD, ND = -2.6, 0.2, 27                   # ... and across it: 27 lines from 2.6 m right to 2.6 m left of the centre line
T_WARM = -1.5                                # the model starts here and settles before the data begins


I_YAW = 1900.0                               # kg m2 ([1] 1810, [2] 2050)
C_BUMP = (3460.0, 2000.0)    # low and high speed slopes at wheel, N s/m
C_REB = (4740.0, 2640.0)
V_KNEE, REAR_DAMP = 0.22, 0.92               # knee speed m/s ([1], [F] 0.2-0.4); rear dampers against front ([2])
K_BAR = tuple(W.K_ROLLBAR * x / W.TRACK**2 for x in (.56, .44))  # per axle, N/m
C_TYRE = 400.0                               # tyre damping N s/m ([2])
C_ALPHA = (50000.0, 47000.0)    # per wheel, N/rad at 3300 N
RELAX = 0.45                                 # lateral relaxation length, m

LAMBDA_MAX = 0.115

C_LAMBDA = 65000.0                           # longitudinal stiffness N per unit slip
N_REF = 3300.0
MU_DEEP = (0.56, 0.017, 0.30, 0.60)          # grip in water over 5 mm: 0.56 - 0.017 (U - 20), within 0.30..0.60 ([1], [F] aquaplaning from 85 km/h)
C_WATER = 120.0                              # water drag per wheel, c in c D U^2, kg/m2 ([F] 88, [1] 260): capped at 32 percent of normal load
C_AIR, ROLL_RES = 0.47, 0.015                # air drag kg/m ([1]); rolling resistance
ETA = 0.91                                   # driveline
TQ_PEAK, TQ_AT, TQ_FALL, TQ_MIN = 425.0, 4200.0, 1.0e-5, 150.0   # engine N m ([F] 420-430 near 4000 rpm), a parabola about its peak
BRAKE_MAX, BRAKE_FRONT = 1.15 * W.MASS * G, 0.61   # brake force at full pedal N; share of the front axle ([F] 61 %)
CUT = 0.04                                   # the torque is cut this long either side of a change ([F] 0.03-0.08 s)
HAND_GAP = 0.10                              # continuation preview target updated every tenth of a second ([2] 0.10 s at least, [1] decides 24 times a second)
PULL, RELEASE = 0.080, 0.120                  # seconds, trialdata §4 and PADDLES §5
# D8. Zero-based 30 Hz frame numbers for opening, first arch, low at plate,
# start and centre of second arch, wrapping and closed. Flip is between frames.
UP_FRAMES = {8.65: (245, 249.5, 252, 264, 265.5, 268, 271),
             17.85: (522, 524.5, 527, 538, 540, 543, 547),
             19.35: (563, 567, 570, 586, 588.5, 592, 595)}
DOWN_FRAMES = ((75, 79, 81, 96, 104), (387, 392, 398, 424, 430))
# Same phases on the continuation, in seconds from the flip per shift index.
UP_LATE = {7: (-.51,-.35,-.27,.11,.20,.27,.38), 11: (-.48,-.36,-.28,.08,.16,.25,.36),
           12: (-.53,-.39,-.30,.12,.21,.29,.40), 13: (-.56,-.43,-.32,.14,.23,.32,.43)}
DOWN_LATE = {6: (-.54,-.45,-.37,.14,.36), 8: (-.57,-.46,-.39,.11,.20),
             9: (-.43,-.37,-.30,.10,.17), 10: (-.36,-.32,-.26,.14,.34)}


HAND = (
    -17.3, -17.6, -20.5, -20.5, -18.5, -16.5, -14.4, -12.4, -10.3, -8.3, -6.5, -6.9, -8.8, -10.8, -12.5,
    -11.5, -8.7, -6.6, -3.7, -0.8, 1.8, 3.0, 3.0, -0.0, -1.0, -0.8, -1.4, -1.7, -1.2, -1.6,
    -4.7, -4.4, -2.6, -1.5, -3.2, -5.1, -2.6, 1.8, 5.6, 6.3, 5.1, 3.1, 2.0, 1.5, 3.0,
    6.4, 11.8, 18.7, 22.7, 25.2, 25.7, 24.8, 20.7, 12.8, 12.8, 20.2, 29.7, 35.6, 35.5, 28.5,
    9.9, -11.1, -33.1, -47.4, -48.4, -43.5, -37.4, -35.0, -31.6, -23.9, -8.6, 10.9, 26.6, 36.4, 39.4,
    40.2, 37.2, 29.3, 21.7, 19.1, 21.2, 24.0, 24.4, 18.1, 7.4, -1.8, -9.1, -15.8, -19.6, -20.7,
    -22.1, -21.3, -17.9, -16.4, -18.0, -21.5, -29.7, -31.7, -31.5, -30.1, -26.2, -20.2, -22.4, -29.0, -36.2,
    -40.2, -36.5, -35.9, -36.0, -35.2, -36.8, -38.1, -35.2, -29.0, -23.7, -22.6, -24.3, -28.2, -32.9, -34.8,
    -32.2, -26.0, -19.6, -16.2, -19.0, -23.3, -23.2, -20.9, -18.3, -16.8, -11.5, -7.9, -5.8, -3.7, -1.5,
    1.8, 9.5, 16.6, 22.6, 25.0, 25.6, 23.8, 21.2, 15.7, 11.6, 10.3, 18.8, 18.3, 22.5, 32.8,
    13.7, 5.4, 2.4, 1.1, 1.9, 4.1, 6.0, 8.8, 9.1, 8.6, 8.8, 8.9, 7.8, 6.7, 8.1,
    10.8, 12.4, 15.1, 16.6, 17.2, 17.5, 20.9, 21.5, 20.1, 15.7, 7.5, 4.4, 7.2, 10.8, 17.1,
    24.5, 24.7, 25.5, 27.4, 27.8, 28.2, 29.0, 30.4, 31.8, 30.7, 29.0, 27.5, 25.9, 25.0, 24.2,
    23.5, 21.2, 18.6, 15.6, 10.0, 9.1, 9.4, 10.0, 6.2, 1.2, -1.0, 1.3, 3.2, 1.6, -1.1,
    -3.8, -1.5, 12.2, 27.6, 31.6, 22.1, 2.2, -18.8, -33.7, -46.7, -43.3, -42.2, -45.5, -40.9, -36.9,
    -33.1, -17.9, -3.5, 10.3, 18.4, 35.4, 46.9, 52.1, 53.1, 53.1, 51.3, 43.8, 39.7, 39.8, 42.0,
    35.1, 22.4, 13.5, 4.0, -3.5, -12.1, -19.1, -23.0, -25.1, -26.4, -27.9, -28.8, -29.4, -28.6, -26.0,
    -23.3, -17.4, -9.7, -11.0, -13.9, -15.7, -14.5, -12.4, -8.9, -4.6, -2.3, -3.4, -3.3, -0.0, 2.8,
    5.5, 5.9, 6.3, 6.1, 6.8, 8.7, 12.4, 13.3, 10.1, 8.1, 5.8, 1.3, -5.5, -6.1, -3.1,
    -0.0, -0.2, -4.2, -7.8, -5.4, 1.0, 4.7, 4.7, 2.7, 0.3, -1.8, 0.4, 5.5, 8.3, 11.5,
    12.3,
)
# Small, piecewise linear changes to rim intention for the fitted course.
# KNOTS are time and additional degrees left. HAND remains right positive.
KNOTS = (
    (0.0, 0.90956),
    (0.4, -3.64759),
    (0.8, -3.83705),
    (1.2, -1.7726),
    (1.6, -5.88653),
    (2.0, -6.44022),
    (2.4, -1.87046),
    (2.6, 0.23404),
    (2.8, -1.5703),
    (3.0, -8.72236),
    (3.2, -9.75693),
    (3.4, -7.54238),
    (3.6, -4.31365),
    (3.8, -1.66742),
    (4.0, 0.76077),
    (4.2, 0.65687),
    (4.4, 1.58445),
    (4.55, 1.94907),
    (4.8, 6.7311),
    (4.95, -0.04168),
    (5.2, -0.99509),
    (5.45, 0.69288),
    (5.6, -0.97241),
    (6.0, -4.77865),
    (6.4, -11.78534),
    (6.8, -0.6226),
    (7.2, -3.58912),
    (7.6, -2.85097),
    (7.8, -16.31919),
    (8.0, -16.05363),
    (8.2, -14.06817),
    (8.4, -7.3558),
    (8.6, -14.61743),
    (8.8, -4.81661),
    (9.0, -9.6148),
    (9.2, -8.05345),
    (9.45, 2.43642),
    (9.6, 4.61697),
    (10.0, 1.62978),
    (10.2, 1.09709),
    (10.4, 0.49892),
    (10.8, -3.16411),
    (11.2, -2.66818),
    (11.6, -3.40465),
    (12.0, -2.1909),
    (12.4, 3.8565),
    (12.8, 8.23397),
    (12.95, 9.59249),
    (13.2, 9.37449),
    (13.4, 7.95357),
    (13.6, 6.82574),
    (14.0, 5.35937),
    (14.2, 5.51709),
    (14.4, 3.43444),
    (14.6, 1.29003),
    (14.8, 2.04401),
    (15.0, 4.91538),
    (15.2, 4.48214),
    (15.4, 3.76222),
    (15.6, 4.20721),
    (15.8, 5.50518),
    (16.0, 6.53157),
    (16.2, 4.2919),
    (16.4, -1.16225),
    (16.65, -2.49542),
    (16.8, -1.11561),
    (17.2, 0.31498),
    (17.6, 0.07231),
    (18.0, 0.40452),
    (18.4, -1.53524),
    (18.8, -1.55414),
    (19.2, 0.11372),
    (19.6, -2.07626),
    (19.70, -0.56),
    (19.82, 1.83),
    (20.0, 6.45),
)
AIM = tuple(float(a) - h for a,h in zip(np.interp(np.arange(len(HAND))/15., *zip(*KNOTS)), HAND))
# Speed targets. These are integrated to form a spatial plan. The driver sees the plan, not future grip.
VT = W.VT
A_BRAKE, A_GAIN = 7.6, 2.2                   # the plan's hardest braking m/s2; the driver's gain on a speed error 1/s


RACING_LINE = (
    (0, -0.59),
    (161, -0.59),
    (201, -0.31),
    (229, -0.85),
    (246, -0.75),
    (289, 0.5),
    (308, 0.21),
    (330, 0.21),
    (374, -0.76),
    (432, -0.76),
    (480, 0.13),
    (502, 0.18),
    (539, -0.51),
    (578, 0.0),
    (610, -0.985),
    (635, -0.42),
    (671, 0.32),
    (706, 0.2),
    (735, 0),

)
E_MAX, LINE_GAIN = 0.38, 40.0    # maximum apex offset and curvature gain
GRIP = 1.61    # reference load, see the wet coefficients in W.COURSE
GRIP_LEAVES = 0.55                           # wet leaves on asphalt ([F] dirty 0.3-0.6)
# ---- the driver's body ([1], [2]: a team's choices inside what a strapped-in driver does) -------------------------
# Harness supports 37 kg plus head, neck supports 6.4 kg. Each row X,Y,Z:
# harness Hz and damping, neck Hz and damping, share of sustained force braced.
RIDER = ((5.2, 0.55, 5.1, 0.425, 0.31), (5.15, 0.34, 3.0, 0.33, 0.22), (8.5, 0.755, 9.0, 0.755, 0.25))
NECK = .22

MOUNT_HZ, MOUNT_ZETA = W.MOUNT_HZ, W.MOUNT_ZETA
MOUNT_TILT = 0.305847334     # the soft axis from Y towards Z, radians

MOUNT_STIFF = ((4.155646, 0.33), (5.069381, 0.33))   # frequency multiples and damping ratios
MOUNT_S0, MOUNT_P3, MOUNT_HARD = math.radians(1.52), 0.20, 4.0   # rubber: a cubic that adds 20 % at s0, beyond s0 four times the stiffness more ([1])
MOUNT_EPS, MOUNT_SLIDE = math.radians(0.005), 0.72   # stiction angle and kinetic fraction
# ---- loose things, wiper ------------------------------------------------------------------------------------------
STRAP_ZETA, CABLE_ZETA = 0.14, 0.20          # webbing in air; a curly lead held at both ends
WIPER_PHASE = 0.0
WASH_DELAY, WASH_RISE, WASH_RUNOFF, WASH_WIPE = 0.10, 0.07, 3.0, 0.45   # the sheet reaches the glass, builds, runs off (s), is left by one stroke (share)

# What the proof may expect (kit/proofs.py)
PROOF = dict(seconds=20, rates=(240, 480, 960),
             ringdown=[dict(change=dict(bench=0.004, friction=None), channel='mount[4]', seconds=2.0, expect=dict(hz=(MOUNT_HZ-.20, MOUNT_HZ+.20), zeta=(MOUNT_ZETA-.02, MOUNT_ZETA+.02))),
                       dict(change=dict(bench=0.035), channel='mount[4]', seconds=2.0, expect=dict(hz=(MOUNT_HZ-.20, MOUNT_HZ+1.40), zeta=(MOUNT_ZETA-.04, MOUNT_ZETA+.20)))],
             cause=[dict(change=dict(brow=None), at=7.28, moves=['mount', 'head', 'susp', 'load'], still=['wiper'],
                         what='the brow near 8 s taken away: continue the uphill grade here and drain downstream hollows'),
                    dict(change=dict(relief=None), at=0.0, moves=['mount', 'susp', 'head', 'strap'], still=['wiper'],
                         what='take away relief bands and drain the first three hollows (basins, ford, grades and class roughness stay): what is left of the camera\'s swing is those, pedals, gears and bends')],
             ranges=[dict(channel='steer', measure='absmax', between=(0.2, 2.44), unit='rad', what='rim angle'),
                     dict(channel='speed', measure='absmax', between=(20, 40), unit='m/s'),
                     dict(channel='speed', measure='min', between=(11, 20), unit='m/s'),
                     dict(channel='susp', index=0, measure='max', between=(0.04, 0.10), unit='m', what='front left travel at the hardest hit'),
                     dict(channel='mount', index=4, measure='absmax', between=(0.01, 0.07), unit='rad', what='the joint at its hardest hit'),
                     dict(channel='seat_acc', index=2, measure='max', between=(8, 40), unit='m/s2', what='the hardest hit at the seat'),
                     dict(channel='slip', measure='absmax', between=(0.05, 0.35), unit='rad', what='body yaw relative to road, at most')])


APPROACH_PLAN = W.COURSE['points'][:126] + [[541.177694, -53.349595],
    [545.824193, -55.196125],
    [549.532362, -56.695971],
    [555.094795, -58.945271],
    [560.657237, -61.194542],
    [566.219667, -63.443852],
    [571.782106, -65.693133],
    [577.344545, -67.942414],
    [582.908535, -70.187832],
    [588.489456, -72.390758],
    [594.108673, -74.493812],
    [599.779859, -76.452251],
    [605.501374, -78.258387],
    [611.268758, -79.912287],
    [617.070029, -81.443424],
    [622.888125, -82.909591],
    [628.709467, -84.362876],
    [634.530811, -85.816119],
    [640.352158, -87.269384],
    [646.173496, -88.722646],
    [651.994846, -90.175902],
    [657.816187, -91.629154],
    [663.637527, -93.082408],
    [669.458878, -94.535663],
    [675.280218, -95.988916],
    [681.101564, -97.44219],
    [686.922902, -98.895453],
    [692.744245, -100.348696],
    [698.565595, -101.801952],
    [704.386936, -103.255205],
    [710.208283, -104.70847],
    [716.029624, -106.161722],
    [721.850971, -107.614987],
    [727.672313, -109.06824],
    [733.490945, -110.532274],
    [739.295547, -112.050852],
    [745.071769, -113.673725],
    [750.802612, -115.44985],
    [756.4671, -117.426915],
    [762.042111, -119.643534],
    [767.513603, -122.104614],
    [772.870898, -124.805275],
    [778.103463, -127.7403],
    [783.201096, -130.90387],
    [788.156667, -134.285773],
    [792.983656, -137.84905],
    [797.707471, -141.548213],
    [802.357157, -145.340279],
    [806.964179, -149.184124],
    [811.559453, -153.04203],
    [816.154581, -156.900124],
    [820.749698, -160.758215],
    [825.344815, -164.616306],
    [829.939948, -168.474381],
    [834.535062, -172.332481],
    [839.130189, -176.190575],
    [843.725308, -180.048665],
    [848.320428, -183.906747],
    [852.915555, -187.76484],
    [857.510669, -191.622941],
    [862.105801, -195.481016],
    [866.700919, -199.339106],
    [871.296036, -203.197198],
    [875.891166, -207.055281],
    [880.486284, -210.913373],
    [885.081411, -214.771466],
    [889.676531, -218.629548],
    [894.271646, -222.487648],
    [898.866763, -226.345739],
    [903.461891, -230.203832],
    [908.057038, -234.061891],
    [912.65204, -237.920095],
    [917.234787, -241.792246],
    [921.395778, -246.104311],
    [924.503073, -251.22068],
    [925.658044, -254.202862],
    [926.439639, -257.303888],
    [926.836152, -260.477145],
    [926.855724, -263.675661],
    [926.634185, -266.867719],
    [926.354641, -270.055488],
    [926.074744, -273.243219],
    [925.794918, -276.430959],
    [925.532165, -279.620128],
    [925.34311, -282.814399],
    [925.277616, -286.013496],
    [925.344235, -289.212575],
    [925.533808, -292.406823],
    [925.795607, -295.596068],
    [926.073441, -298.78398],
    [926.351335, -301.971899],
    [926.629222, -305.159805],
    [926.907096, -308.347718],
    [927.810225, -318.708436],
    [936.494112, -418.33067],
    [952.828474, -605.720102]]

_GROUND = {}


def _smooth(a, metres):
    n = max(1, int(metres / DS))
    k = np.hanning(2 * n + 1)
    k /= k.sum()
    return np.convolve(np.pad(a, n, mode='edge'), k, mode='valid')


def ground(relief=True, brow=True):
    """The route as tables every DS metres along s: centre line, heading, curvature, grade, the driver's line; and on
    ND lines across it the height (mean of a contact patch), the kind, the grip and the standing water."""
    key = (bool(relief), bool(brow))
    if key in _GROUND:
        return _GROUND[key]
    spec = dict(W.COURSE)
    if not relief:
        spec['relief'] = []


        spec['features'] = [{k:v for k,v in f.items() if k!='water'} if f['s'] in (182.,261.,380.0) else f
                            for f in spec['features']]
    if not brow:                              # a test may take the brow away: the grade stays at the climb's
        spec['grades'] = [g for g in spec['grades'] if not (298 < g[0] < 351.9)]      # the brow through its foot
        spec['features'] = [f if f['s'] < 298 or f['kind'] != 'hollow' else {k: v for k, v in f.items() if k != 'water'}
                            for f in spec['features']]             # beyond it the hollows lie on other grades: dry
    C = course.Course(spec)
    s = np.arange(0.0, C.length - 0.5, DS)
    a = C.at(s)
    pos, left = np.asarray(a.pos, float), np.asarray(a.left, float)
    tan = np.asarray(a.tan, float)
    curv = np.asarray(a.curv, float)
    T = dict(n=len(s), C=C, x=pos[:, 0].tolist(), y=pos[:, 1].tolist(), psi=np.unwrap(np.arctan2(tan[:, 1], tan[:, 0])).tolist(),
             curv=curv.tolist(), lx=left[:, 0].tolist(), ly=left[:, 1].tolist(), s=s, curv_np=curv)
    T['sight'] = _smooth(np.array(T['psi']), 28.0).tolist()
    prior = course.Course(dict(points=APPROACH_PLAN)).at(s).tan
    T['expected'] = _smooth(np.unwrap(np.arctan2(prior[:, 1], prior[:, 0])), 28.).tolist()
    T['grade'] = _smooth(np.gradient(pos[:, 2], DS), 1.0).tolist()
    mudlike = [i for i, k in enumerate(C.kinds) if k in ('mud', 'leaves')]
    H = np.zeros((len(s), ND)); Wa = np.zeros((len(s), ND)); K = np.zeros((len(s), ND)); M = np.zeros((len(s), ND)); Gr = np.zeros((len(s), ND))
    for j in range(ND):
        xy = pos[:, :2] + left[:, :2] * (D0 + DD * j)
        u = C.under(xy)
        H[:, j] = C.height(xy, cut=0.3)
        Wa[:, j] = np.nan_to_num(np.asarray(u.water, float))
        K[:, j] = np.asarray(u.kind, float)
        M[:, j] = np.isin(np.asarray(u.kind), mudlike)
        Gr[:, j] = GRIP * np.nan_to_num(np.asarray(u.grip, float), nan=0.45)
        Gr[:, j][np.asarray(u.kind) == C.kinds.index('leaves')] = GRIP_LEAVES
    T['H'], T['Wa'], T['K'], T['M'], T['Gr'] = H.tolist(), Wa.tolist(), K.tolist(), M.tolist(), Gr.tolist()
    # the driver's line: towards the inside where the road bends more than around it, towards the outside before and after
    raw = LINE_GAIN * (_smooth(curv, 6.0) - _smooth(curv, 40.0))
    et = _smooth(E_MAX * np.tanh(raw / E_MAX), 6.0)
    et = _smooth(et, 3.0) * np.clip((s - 578.0) / 15.0, 0, 1)
    # Smooth lateral transitions. Only the driver's aim is affected.
    target = np.full_like(s, RACING_LINE[0][1])
    for (a, left0), (b, left1) in zip(RACING_LINE, RACING_LINE[1:]):
        f = np.clip((s - a) / (b - a), 0., 1.)
        target += (left1 - left0) * f * f * (3. - 2. * f)
    et += _smooth(target, 4.)
    d1 = np.gradient(et, DS)
    d2 = _smooth(np.gradient(d1, DS), 3.0)
    T['et'], T['et1'], T['kp'] = et.tolist(), d1.tolist(), (curv + d2).tolist()
    _GROUND[key] = T
    return T


def ramp(x, lo, hi):
    z = min(1., max(0., (x - lo) / (hi - lo)))
    return z * z * (3. - 2. * z)


def look(a, s):
    """A table at s metres, between two grid points."""
    i = s / DS
    if i < 0.0:
        i = 0.0
    k = int(i)
    if k > len(a) - 2:
        k = len(a) - 2
    f = i - k
    return a[k] * (1.0 - f) + a[k + 1] * f


def plan(T, speed):
    """Convert the planned speeds into targets by station. The braking
    envelope is a backwards pass. Shift cues in the continuation are
    stations on this plan. The first six flips use film time directly.
    """
    ts = np.arange(-6.0, 47.0, 0.005)
    v = np.interp(ts, [r[0] for r in VT], [r[1] * speed for r in VT])
    sp = W.S_START + np.concatenate(([0.0], np.cumsum((v[1:] + v[:-1]) * 0.5 * np.diff(ts))))
    sp -= np.interp(0.0, ts, sp) - W.S_START


    lead = np.clip((ts - 19.25) / 1.95, 0., 1.)
    sp += 1.7364 * lead * lead * (3. - 2. * lead)
    s = T['s']
    vp = np.interp(s, sp, v)
    # Against the base plan in m/s, by station. Ease off in the right
    # and its return, then accelerate out of the ford.
    wet_turn = ((594.5, 0), (611, -1.6), (640, -1.72), (670, -1.95),
                (689, -1.7), (708, -0.17), (725, 0), (749, 1.48),
                (771, 1.7), (798, 0))
    vp += np.interp(s, *zip(*wet_turn))
    for i in range(len(vp) - 2, -1, -1):
        lim = math.sqrt(vp[i + 1] ** 2 + 2 * A_BRAKE * DS)
        if vp[i] > lim:
            vp[i] = lim
    vp = _smooth(vp, 6.0)                                                      # a foot comes off a pedal over a fifth of a second, not at once
    ap = vp * np.gradient(vp, DS)
    tp = np.concatenate(([0.0], np.cumsum(DS / (0.5 * (vp[1:] + vp[:-1])))))
    tp -= np.interp(W.S_START, s, tp)                                          # the plan's own clock: second 0 at S_START
    # The station clock above assumes a centred car. Correct the odometer
    # by the observed time advantage from taking the inside line.
    tp -= .068 * np.clip((s - 500.) / 90., 0., 1.)
    shifts, prev = [], W.GEAR_START
    for t, g in W.SHIFTS:
        shifts.append((float(np.interp(t, tp, s)), g, g > prev))
        prev = g
    return vp.tolist(), ap.tolist(), shifts, float(np.interp(T_WARM, tp, s))


def _rot(rx, ry, rz):
    """The matrix of Blender's Euler XYZ: Rz Ry Rx."""
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    return np.array(((cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz),
                     (cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz),
                     (-sy, sx * cy, cx * cy)))


def _quat(m, last):
    """w, x, y, z of a rotation matrix, on the same side as the one before (no jump of sign)."""
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = [0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = [(m[2, 1] - m[1, 2]) / s, 0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s]
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = [(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s]
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = [(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s]
    if last is not None and sum(a * b for a, b in zip(q, last)) < 0:
        q = [-a for a in q]
    return q


CAM_LOCAL = _rot(math.pi / 2 + W.CAM_PITCH, 0.0, -math.pi / 2 + W.CAM_YAW) @ _rot(0., 0., W.CAM_ROLL)    # CAM_S1 on RIG_mount, as base.py hangs it


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    return (a[0] / n, a[1] / n, a[2] / n)


ARM = tuple(W.CAM_POS[k] - W.MOUNT_PIVOT[k] for k in range(3))                 # from the joint to the lens
AX1 = _unit((0.05965902, math.cos(MOUNT_TILT), math.sin(MOUNT_TILT)))
# The second principal hinge axis, made perpendicular to the soft axis.
_bearing = (0.699410251, 0.175046481, -0.692953122)
_d = sum(x*y for x,y in zip(AX1, _bearing))
AX2 = _unit(tuple(x - _d*y for x,y in zip(_bearing, AX1)))
AX3 = _cross(AX1, AX2)
AXES = (AX1, AX2, AX3)

MOUNT_COM = W.MOUNT_COM                       # vector from joint to payload CG, car axes
MOUNT_RHO = W.MOUNT_RHO                       # radius of gyration, m
ARM2 = sum(c * c for c in MOUNT_COM)
MOUNT_I = tuple(ARM2 - sum(MOUNT_COM[k] * a[k] for k in range(3)) ** 2 + MOUNT_RHO ** 2 for a in AXES)   # inertia per kg about each axis
LF, LR = W.WHEELBASE / 2 - W.CG_X, W.WHEELBASE / 2 + W.CG_X                    # the axles from the centre of gravity
KN0 = tuple((W.MASS * G * (LR if i < 2 else LF) / W.WHEELBASE / 2 / N_REF) ** 0.68 for i in (0, 2))
CF0, CR0 = 2 * C_ALPHA[0] * KN0[0], 2 * C_ALPHA[1] * KN0[1]                    # the axles' cornering stiffness at rest load
K_US = W.MASS / W.WHEELBASE * (LR / CF0 - LF / CR0)                            # understeer: rad of road wheel per m/s2
B_0 = W.MASS * LF / (CR0 * W.WHEELBASE)                                        # steady side slip of the body: curvature (LR - B_0 u2)


def torque(n, gas):
    """Engine torque N m at n rpm: a parabola about its peak, the limiter, and the drag of a closed throttle."""
    full = TQ_PEAK - TQ_FALL * (n - TQ_AT) ** 2
    if full < TQ_MIN:
        full = TQ_MIN
    lim = (W.RPM_LIMIT - n) / 230.0
    full *= 0.0 if lim < 0.0 else 1.0 if lim > 1.0 else lim
    return gas * full - (1.0 - gas) * (19.0 + 0.004 * n)


class State:
    pass


def make(rate=480.0, **changes):
    """A fresh run at t=0 by default, or at start in seconds (including the file's lead-in). changes: relief=None (the road without its relief bands), brow=None (no brow), mount_hz, mount_zeta,
    speed (a factor on the planned speed), wiper=None (the wiper parked), bars (a factor on the anti-roll bars),
    grip (a factor on every surface's grip), friction=None (the joint of the mount without dry friction),
    bench=angle (the car stands and the mount's joint is let go from this angle, rad: its own frequency and damping)."""
    S = State()
    S.T = T = ground(changes.get('relief', True) is not None, changes.get('brow', True) is not None)
    S.speed = float(changes.get('speed') or 1.0)
    S.mount_w = 2 * math.pi * float(changes.get('mount_hz') or MOUNT_HZ)
    S.mount_z = float(changes.get('mount_zeta') or MOUNT_ZETA)
    S.mount_eps = MOUNT_EPS if changes.get('friction', True) is not None else 0.0
    S.bars = float(changes.get('bars') or 1.0)
    S.mu = float(changes.get('grip') or 1.0)
    S.wiper_on = changes.get('wiper', True) is not None
    S.vp, S.ap, S.shifts, s0 = plan(T, S.speed)
    S.t = T_WARM
    S.s, S.e, S.psi = s0, look(T['et'], s0), look(T['et1'], s0)
    S.u, S.v, S.r = look(S.vp, s0), 0.0, 0.0
    S.xw = [W.WHEELS[k][0] - W.CG_X for k in W.WHEEL_ORDER]                     # from the centre of gravity
    S.yw = [W.WHEELS[k][1] for k in W.WHEEL_ORDER]
    S.h = [0.0] * 4; S.wat = [0.0] * 4; S.kind = [0.0] * 4; S.grip = [0.9] * 4; S.mudf = [0.0] * 4
    S.q = [0.0] * 4; S.qd = [0.0] * 4; S.F = [0.0] * 4; S.wd = [0.0] * 4; S.ix = [0] * 16
    S.fs = [W.SPRUNG * G * (LR if i < 2 else LF) / W.WHEELBASE / 2 for i in range(4)]
    S.n0 = [S.fs[i] + W.M_UNSPRUNG * G for i in range(4)]
    S.alpha = [0.] * 4
    S.spin = [S.u / W.TYRE_R] * 4
    S.F = list(S.n0)
    _wheels(S, 1.0)
    S.uz = list(S.h); S.uzd = [0.0] * 4
    S.th = ((S.h[0] + S.h[1]) - (S.h[2] + S.h[3])) / 2 / W.WHEELBASE          # pitch, nose up
    S.ph = ((S.h[0] + S.h[2]) - (S.h[1] + S.h[3])) / 2 / W.TRACK              # roll, left side up
    S.Z = sum(S.h) / 4 + W.CG_H + W.CG_X * S.th
    S.Zd = S.thd = S.phd = S.Zdd = S.thdd = S.phdd = S.rd = 0.0
    S.st = S.std = S.goal = S.kick = S.kslow = 0.0; S.goal_t = None; S.next_rim = 0.0
    S.ma = [0.0] * 3; S.mad = [0.0] * 3                                       # the mount: small turns about its joint's three axes
    S.hd = [0.0] * 3; S.hdd = [0.0] * 3; S.brace = [0.0] * 3; S.gaze = 0.0    # the helmet: travel from rest, m
    S.unload = 0.
    S.chin = 0.
    S.torso = [0.] * 3; S.torsod = [0.] * 3
    S.strap = [0.0] * 2; S.strapd = [0.0] * 2; S.cable = [0.0] * 2; S.cabled = [0.0] * 2
    S.gear = W.GEAR_START; S.lever = 0.0; S.gas = 0.3; S.brake = 0.0
    S.rpm = S.u / W.TYRE_R * W.GEAR_RATIOS[S.gear - 1] * 30.0 / math.pi
    S.pending = None; S.nshift = 0; S.cut = False
    S.wash = 0.0; S.wash_to = 0.0; S.wash_t = 1e9; S.wash_deep = 0.0; S.wash_new = False
    S.wphase = 2 * math.pi * (T_WARM + WIPER_PHASE) / W.WIPER_PERIOD; S.wiper = 0.0
    S.light = False; S.fz = S.fz0 = S.fzs = 1.0; S.low = 0.0; S.light_t = 0.0; S.spl = [None] * 4; S.mud = 0.0
    S.events = []; S.last = {}; S.marks = sorted((m[1], m[0], m[2]) for m in W.MARKS); S.nmark = 0
    while S.nmark < len(S.marks) and S.marks[S.nmark][0] <= S.s:
        S.nmark += 1
    S.f = [0.0, 0.0, 0.0]; S.om = [0.0] * 3; S.omd = [0.0] * 3
    S.fseat = [0.0] * 3
    S.qcam = None
    S.bench = changes.get('bench')
    if S.bench is not None:                                                   # bench=angle: the car stands, the joint is let go from this angle (rad)
        S.ma[0] = float(S.bench)
        return S, step, record
    dt = 1.0 / rate
    start = float(changes.get("start", 0.0))
    for k in range(int(round((start - T_WARM) * rate))):                 # settle before the data begins
        step(S, dt, T_WARM + k * dt)
    S.events = [e for e in S.events if e['t'] >= start]
    return S, step, record


def _event(S, t, kind, gap=0.0, **more):
    if gap and t - S.last.get((kind, more.get('wheel')), -99.0) < gap:
        return
    S.last[(kind, more.get('wheel'))] = t
    S.events.append(dict(t=round(t, 5), kind=kind, **more))


def _wheels(S, dt):
    """Where each tyre is on the route, and what lies under it there."""
    T = S.T
    kap = look(T['curv'], S.s)
    c, s_ = math.cos(S.psi), math.sin(S.psi)
    H, Wa, K, M, Gr = T['H'], T['Wa'], T['K'], T['M'], T['Gr']
    nmax = T['n'] - 2
    S.mud = 0.0
    for i in range(4):
        a = S.xw[i] * c - S.yw[i] * s_
        b = S.xw[i] * s_ + S.yw[i] * c
        si = (S.s + a / (1.0 - kap * (S.e + b))) / DS
        ei = (S.e + b - 0.5 * kap * a * a - D0) / DD
        k = int(si)
        k = 0 if k < 0 else nmax if k > nmax else k
        f = si - k
        m = int(ei)
        m = 0 if m < 0 else ND - 2 if m > ND - 2 else m
        g = ei - m
        g = 0.0 if g < 0.0 else 1.0 if g > 1.0 else g
        w00, w01, w10, w11 = (1 - f) * (1 - g), (1 - f) * g, f * (1 - g), f * g
        r0, r1 = H[k], H[k + 1]
        h = r0[m] * w00 + r0[m + 1] * w01 + r1[m] * w10 + r1[m + 1] * w11
        S.qd[i] = (h - S.h[i]) / dt                                           # how fast the ground rises under the tyre
        S.h[i] = h
        r0, r1 = Wa[k], Wa[k + 1]
        S.wat[i] = r0[m] * w00 + r0[m + 1] * w01 + r1[m] * w10 + r1[m + 1] * w11
        r0, r1 = Gr[k], Gr[k + 1]
        S.grip[i] = r0[m] * w00 + r0[m + 1] * w01 + r1[m] * w10 + r1[m + 1] * w11
        r0, r1 = M[k], M[k + 1]
        S.mudf[i] = r0[m] * w00 + r0[m + 1] * w01 + r1[m] * w10 + r1[m + 1] * w11
        S.mud += S.mudf[i] / 4
        S.kind[i] = K[k + (1 if f > 0.5 else 0)][m + (1 if g > 0.5 else 0)]


def step(S, dt, t):
    """Subdivide both controls and dynamics. The proof halves this step too."""
    h = dt / SUB
    if S.bench is not None:                                                   # the mount alone, the car standing: a test of the joint
        for k in range(SUB):
            _riders(S, h, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        S.t += dt
        return
    for k in range(SUB):
        _driver(S, h)
        _advance(S, h)


def _shift(S, t, gear, up):
    """D8."""
    def put(*times):
        return tuple(round(x, 5) for x in times)
    info = dict(gear=gear, was=S.gear, dir='up' if up else 'down', plate='R' if up else 'L', up=up,
                t_flip=t, t_pull=round(t-PULL,5), t_release=round(t+RELEASE,5), finger='index')
    i = S.nshift - 1
    if up:
        if t in UP_FRAMES:
            a, b, c, d, e, f, g = put(*(v / 30.0 for v in UP_FRAMES[t]))
            src = 'DIGIT v2 Q1, f0=0, arch centres estimated'
        else:
            # The later stage uses a shorter first lift on the quicker exits.
            a, b, c, d, e, f, g = put(*(t + v for v in UP_LATE[i]))
            src = 'driver estimate from D8, two lifts'
        aa, dd, ee, ff, gg = put(a-t, d-t, e-t, f-t, g-t)
        info.update(t_unhook=a, t_first=b, t_low=c, t_out=d, t_up=e, t_hook=f, t_back=g,
                    digit_unhook=aa, digit_out=dd, digit_up=ee, digit_hook=ff, digit_hooked=gg, digit_from=src)
    else:
        if i < 6:
            # The two successive downshifts at f406 and f419 share one extension.
            a, b, c, d, e = put(*(v / 30.0 for v in DOWN_FRAMES[0 if i == 0 else 1]))
            src = 'DIGIT v2 Q2, f0=0, small opening and return estimated'
        else:
            a, b, c, d, e = put(*(t + v for v in DOWN_LATE[i]))
            src = 'driver estimate from D8, small left pull'
        info.update(t_unhook=a, t_first=b, t_low=c, t_hook=d, t_back=e, digit_from=src,
                    linked=i in (2,3))
    _event(S, t, 'shift', side=0.15 if up else -0.15, strength=0.7, shows='switch', sound=True, **info)
    S.gear = gear


def _driver(S, dt):
    T = S.T
    t0, t1 = S.t, S.t + dt
    u = S.u
    # ---- pedals: hold the plan's speed at this place (he knows the road and the car, not the grip) ---------------
    a = look(S.ap, S.s) + A_GAIN * (look(S.vp, S.s) - u)
    want = W.MASS * (a + G * look(T['grade'], S.s)) + C_AIR * u * u + ROLL_RES * W.MASS * G
    k = ETA * W.GEAR_RATIOS[S.gear - 1] / W.TYRE_R
    full, zero = k * torque(S.rpm, 1.0), k * torque(S.rpm, 0.0)
    if want >= zero:
        gas, brake = min(1.0, (want - zero) / (full - zero)), 0.0
    else:
        gas, brake = 0.0, min(1.0, (zero - want) / BRAKE_MAX)
    S.gas += (gas - S.gas) * min(1.0, dt / 0.07)
    S.brake += (brake - S.brake) * min(1.0, dt / 0.06)
    # ---- first six are the driver's measured timing. Then initiate on approach to the planned station.
    if S.pending is None and S.nshift < len(S.shifts):
        ss, g, up = S.shifts[S.nshift]
        cue = W.SHIFTS[S.nshift][0]
        ts = cue if cue < W.T_JOIN else t0 + (ss - S.s) / u
        if ts - t1 <= .58:
            S.nshift += 1
            S.pending = (round(ts, 5), g, up)
    S.cut = False
    S.lever = 0.0
    if S.pending is not None:
        ts, g, up = S.pending
        z = t1 - ts
        if z >= -1e-10 and S.gear != g:
            _shift(S, ts, g, up)
        S.cut = -CUT <= z < CUT
        if -PULL + 1.e-10 < z < RELEASE - 1.e-10:
            # PADDLES §5. Quintic ease of finger pull and spring return to the seat.
            f = 1.0 + z / PULL if z < 0. else 1.0 - z / RELEASE
            p = f**3 * (10.0 + f * (-15.0 + 6.0 * f))
            S.lever = (-1.0 if up else 1.0) * W.LEVER_THROW * p
        if z >= RELEASE:
            S.pending = None
    # ---- engine speed: the wheels' through the gear; it flares when the wheels carry nothing ---------------------
    n = u / W.TYRE_R * W.GEAR_RATIOS[S.gear - 1] * 30.0 / math.pi * (1.0 + 0.15 * S.gas * max(0.0, 1.0 - 2.0 * S.fz))
    S.rpm += (max(W.RPM_IDLE, min(W.RPM_LIMIT, n)) - S.rpm) * min(1.0, dt / 0.05)
    # ---- the hands: the line ahead, the tail, in separate corrections -------------------------------------------
    kp = T['kp']
    ks = 0.6 * look(kp, S.s + 0.10 * u) + 0.4 * (look(kp, S.s + 0.05 * u) + look(kp, S.s + 0.20 * u) + look(kp, S.s + 0.35 * u)) / 3.0
    beta, beta0 = math.atan2(S.v, u), ks * (LR - B_0 * u * u)
    d = ((W.WHEELBASE + K_US * u * u) * ks - 0.030 * (S.e - look(T['et'], S.s)) - 0.40 * (S.psi - look(T['et1'], S.s) + beta0)
         - 0.034 * (S.r - u * ks) + 0.26 * (beta - beta0))
    rim = max(-W.STEER_MAX, min(W.STEER_MAX, d * W.STEER_RATIO))


    blend = min(1.0, max(0.0, (t1 - W.T_JOIN) / 0.29))
    blend = blend * blend * (3 - 2 * blend)
    p = max(0.0, min(15 * (t1 + 0.067), len(HAND) - 1.00001))
    j = int(p)
    feed = math.radians(AIM[j] + (p - j) * (AIM[j + 1] - AIM[j]))
    correction = (-0.01 * (S.e - look(T['et'], S.s)) - 0.31 * (S.psi + beta - look(T['et1'], S.s))
                  - 0.025 * (S.r - u * look(T['curv'], S.s)) + 0.01 * beta
                  + 0.45 * (beta - max(-0.245, min(0.245, beta))))
    aim = feed * min(1.0, max(0.0, (t1 + 1.3) / 0.6)) + W.STEER_RATIO * correction
    k = math.floor(t1 / HAND_GAP + 1e-6)
    if k != S.goal_t:
        S.goal_t = k
        if S.fzs > 0.5:
            S.next_rim = rim
    S.goal = max(-W.STEER_MAX, min(W.STEER_MAX, (1 - blend) * aim + blend * S.next_rim))
    S.std += (484.0 * (S.goal - S.st) - 33.0 * S.std) * dt                    # the hand follows: 22 rad/s, damping 0.75
    S.std = max(-12.2, min(12.2, S.std))                                      # 700 degrees a second at the rim
    S.st += S.std * dt
    kick = W.STEER_RATIO * (1.0e-6 * ((S.F[0] - S.n0[0]) - (S.F[1] - S.n0[1])) + 4.0e-6 * (S.wd[0] - S.wd[1]))
    S.kslow += (kick - S.kslow) * dt / 0.25                                   # his arms bring the rim back within a quarter second
    S.kick += (kick - S.kslow - S.kick) * min(1.0, dt / 0.03)
    # ---- where he looks: into the bend ---------------------------------------------------------------------------
    # Sight line. Aim at the next apex with persistence through small
    # corrections. Use a longer arc through an opening bend on power.
    # The opening is the assumed recognition point for the driver.
    # Blend the preview angles. The neck always uses its ordinary dynamics.
    sight = T['sight']
    seen = ramp(S.s, 573.2, 576.6)
    near = look(sight, S.s + .80*u) - look(sight, S.s)
    wide = look(sight, S.s + 1.42*u) - look(sight, S.s - .32*u)
    beyond = look(sight, S.s + 1.48*u) - look(sight, S.s + .43*u)
    past = look(sight, S.s) - look(sight, S.s - .43*u)
    if seen < 1.:
        expected = T['expected']
        pn = look(expected, S.s + .80*u) - look(expected, S.s)
        pw = look(expected, S.s + 1.42*u) - look(expected, S.s - .32*u)
        pb = look(expected, S.s + 1.48*u) - look(expected, S.s + .43*u)
        pp = look(expected, S.s) - look(expected, S.s - .43*u)
        near = pn + seen*(near-pn)
        wide = pw + seen*(wide-pw)
        beyond = pb + seen*(beyond-pb)
        past = pp + seen*(past-pp)
    drive = ramp(S.gas, .41, .82)
    slowing = ramp(S.brake, .12, .39)
    quick = ramp(u, 25., 29.5)
    turn = .75*near + .25*wide - .35*S.psi
    # Only the eyes lead a shallow approach. Let the head follow
    # once the bend fills the view, waiting longer under braking.
    shallow = ramp(abs(near), .037, .116)
    entry = ramp(abs(near), .095 + .105*quick, .159 + .105*quick)
    turn *= (1.-slowing)*(.16+.84*shallow) + slowing*(.04+.96*entry)
    # On the power, track the road opening out. In a reversal or
    # over a crest we can already see the next arc.
    leave = drive * ramp(abs(past)-.42*abs(near), .001, .048)
    eyes = .77*beyond - .20*S.psi
    slow = 1.-ramp(u, 15., 21.)
    eyes *= 1.-.60*slow
    eyes *= .48 + .52*ramp(abs(beyond), .078, .177)
    turn = turn*(1.-leave) + eyes*leave
    clear = ramp(-past*beyond, .003, .015)
    bend = ramp(abs(beyond), .13, .285)
    swap = quick*clear*bend*ramp(abs(beyond), .275, .355)
    turn = turn*(1.-swap) + .49*beyond*swap
    # Ease back to the road immediately ahead on fast, open sections
    # and when the tyres lose support. Allow time to refocus.
    turn *= 1.-quick*(1.-drive)*(1.-bend)*.91
    turn *= 1.-.74*ramp(-past*beyond, .0, .004)*(1.-drive)*(1.-quick)*(1.-slowing)
    S.unload = max(0., 1.-S.fzs/.52, S.unload - dt / 1.22)
    target = .39 * math.tanh(1.98*turn/.39) * (1.-min(.94,1.6*S.unload))
    S.gaze += (target - S.gaze) * min(1., dt/.163)
    # Posture against the belts: draw in the chin when carrying
    # lateral load, straighten and see further down the straights.
    brace = min(1., .089*abs(S.brace[1]) + 1.95*abs(S.gaze))
    S.chin += (brace - S.chin) * dt / .20
    # ---- the wiper's motor (loaded by a sheet of water), the dirty water on the glass ------------------------------
    dph = 2 * math.pi * dt / W.WIPER_PERIOD * (1.0 - 0.10 * S.wash)
    if S.wiper_on:
        if (math.cos(S.wphase + dph) > 0) != (math.cos(S.wphase) > 0):
            a = W.WIPER_HALF * math.sin(S.wphase + dph)
            _event(S, t1, 'wipe', side=0.5 if a > 0 else -0.3, strength=0.4, sound=True)
        S.wphase += dph
        S.wiper = W.WIPER_HALF * math.sin(S.wphase)
        S.wash *= math.exp(math.log(WASH_WIPE) / math.pi * dph)              # one stroke leaves this share
    else:
        S.wiper = W.WIPER_HALF
    S.wash -= S.wash * dt / WASH_RUNOFF
    both = min(S.wat[0], S.wat[1])
    if both > 0.012 and u > 15.0 and S.wash_t > 1e8 and S.wash < 0.5:          # both front wheels into deep water at speed
        S.wash_t, S.wash_deep, S.wash_new = t1 + WASH_DELAY, both, True
    if S.wash_t < 1e8 and t1 < S.wash_t and both > S.wash_deep:
        S.wash_deep = both
    if t1 >= S.wash_t:
        if S.wash_new:                                                        # the sheet reaches the glass: as strong as the water was deep
            S.wash_new = False
            S.wash_to = min(1.0, (0.4 + 0.6 * min(1.0, S.wash_deep / 0.03)) * min(1.0, (u / 25.0) ** 2))
            _event(S, S.wash_t, 'wash', side=0.0, strength=round(S.wash_to, 2), shows='impact', sound=True, depth=round(S.wash_deep, 4),
                   what='a sheet of dirty water over the bonnet onto the glass')
        S.wash += (S.wash_to - S.wash) * min(1.0, dt / WASH_RISE)
        if t1 > S.wash_t + 4 * WASH_RISE:
            S.wash_t = 1e9
    # ---- events of the road ---------------------------------------------------------------------------------------
    for i in range(4):
        sp = S.spl[i]                                                         # a wheel in standing water: [since, deepest]
        if S.wat[i] > 0.008:
            if sp is None:
                S.spl[i] = [t1, S.wat[i]]
            elif S.wat[i] > sp[1]:
                sp[1] = S.wat[i]
        if sp is not None and sp[0] > -90.0 and (S.wat[i] <= 0.008 or t1 - sp[0] > 0.15):   # said once its depth is known, at the moment it entered
            _event(S, sp[0], 'splash', gap=0.3, wheel=W.WHEEL_ORDER[i], side=0.6 if S.yw[i] < 0 else -0.6,
                   strength=round(min(1.0, sp[1] / 0.04), 2), depth=round(sp[1], 4), sound=True)
            sp[0] = -99.0
        if S.wat[i] <= 0.008:
            S.spl[i] = None
    fz = S.fz
    if fz < 0.35:                                                              # light: the tyres carry under 35 percent of weight for 0.08 s or more
        S.low += dt
        if S.low >= 0.08 and not S.light:
            S.light = True
            S.light_t = t1
            _event(S, t1 - 0.08, 'light', side=0.0, strength=round(1 - fz, 2), sound=False)
    elif S.light and fz > 1.2:                                                # it comes down on its springs
        _event(S, t1, 'land', side=0.0, strength=round(min(1.0, S.low / 0.3), 2), shows='impact', sound=True)
        S.light = False
        S.low = 0.0
    elif S.light and t1 - S.light_t > 0.8:                                    # it came back gently
        S.light = False
        S.low = 0.0
    elif not S.light:
        S.low = 0.0
    if fz > 1.7 and S.fz0 <= 1.7:
        _event(S, t1, 'bump', gap=0.3, side=0.0, strength=round(min(1.0, (fz - 1) / 1.5), 2), sound=True)
    S.fz0 = fz
    if S.mud > 0.2:
        _event(S, t1, 'mud', gap=5.0, side=0.0, strength=0.5, sound=True, what='mud' if S.s < 800 else 'wet leaves')
    so = S.s - W.CG_X
    while S.nmark < len(S.marks) and S.marks[S.nmark][0] <= so:
        ms, name, d = S.marks[S.nmark]
        S.nmark += 1
        _event(S, t1, 'pass', side=round(-0.9 if d > 0.5 else 0.9 if d < -0.5 else 0.0, 2), strength=0.4, what=name, sound=abs(d) > 0.5)
    S.t = t1


def _advance(S, dt):
    T = S.T
    _wheels(S, dt)
    u, v, r = S.u, S.v, S.r
    delta = (S.st + S.kick) / W.STEER_RATIO
    cd, sd = math.cos(delta), math.sin(delta)
    drive = 0.0 if S.cut else ETA * W.GEAR_RATIOS[S.gear - 1] / W.TYRE_R * torque(S.rpm, S.gas) / 4.0     # four driven wheels
    bf, br = BRAKE_MAX * S.brake * BRAKE_FRONT / 2, BRAKE_MAX * S.brake * (1 - BRAKE_FRONT) / 2
    # ---- travel of the four suspensions -------------------------------------------------------------------------
    for i in range(4):
        S.q[i] = S.uz[i] - (S.Z + S.xw[i] * S.th + S.yw[i] * S.ph - W.CG_H)   # compression beyond rest
    Fz = Mth = Mph = Ftz = SX = SY = Mz = 0.0
    for i in range(4):
        front = i < 2
        q = S.q[i]
        qd = S.uzd[i] - (S.Zd + S.xw[i] * S.thd + S.yw[i] * S.phd)
        lo, hi = C_BUMP if qd > 0 else C_REB
        c = qd if -V_KNEE < qd < V_KNEE else (V_KNEE if qd > 0 else -V_KNEE)
        Fd = (hi * qd + (lo - hi) * c) * (1.0 if front else REAR_DAMP)        # softer over the knee
        F = max(0.0, S.fs[i] + W.K_WHEEL[i] * q) + Fd + S.bars * K_BAR[0 if front else 1] * (q - S.q[i ^ 1])
        if q > W.BUMP_TRAVEL:
            F += W.K_BUMPSTOP * (q - W.BUMP_TRAVEL)                           # on the bump stop: a stiff spring, not a clamp
        elif q < -W.DROOP_TRAVEL:
            F += W.K_BUMPSTOP * (q + W.DROOP_TRAVEL)                          # the wheel hangs on its droop stop
        N = S.n0[i] + W.K_TYRE * (S.h[i] - S.uz[i])                           # the tyre is a spring that cannot pull
        if N > 0.0:
            N += C_TYRE * (S.qd[i] - S.uzd[i])
        if N < 0.0:
            N = 0.0
        S.uzd[i] += ((N - F) / W.M_UNSPRUNG - G) * dt                         # the wheel and hub between tyre and spring
        S.uz[i] += S.uzd[i] * dt
        S.F[i] = N
        Ftz += N
        Fz += F; Mth += F * S.xw[i]; Mph += F * S.yw[i]
        # ---- the tyre in the plane: slip angle, one circle of grip for steering, drive and brake ------------------
        ux, vy = u - r * S.yw[i], v + r * S.xw[i]
        if front:
            U, V = ux * cd + vy * sd, -ux * sd + vy * cd
        else:
            U, V = ux, vy
        w = S.wat[i]
        mu = S.grip[i] * S.mu
        if w > 0.0:
            deep = w / 0.005 if w < 0.005 else 1.0
            mw = MU_DEEP[0] - MU_DEEP[1] * (U - 20.0)
            mw = MU_DEEP[2] if mw < MU_DEEP[2] else MU_DEEP[3] if mw > MU_DEEP[3] else mw
            if mw < mu:
                mu += (mw - mu) * deep
        ls = (max(N, 350.0) / N_REF) ** -0.085                                # a loaded tyre grips a little less per newton
        mu *= 0.85 if ls < 0.85 else 1.12 if ls > 1.12 else ls
        kn = N / N_REF
        kn = (0.05 if kn < 0.05 else 2.0 if kn > 2.0 else kn) ** 0.68
        slip = (W.TYRE_R * S.spin[i] - U) / max(U, 8.)
        S.alpha[i] += min(1., dt * abs(U) / RELAX) * (math.atan2(V, max(U, 8.)) - S.alpha[i])
        Py = -C_ALPHA[0 if front else 1] * kn * S.alpha[i]
        Px = C_LAMBDA * kn * slip
        lim = mu * N
        p2 = Px * Px + Py * Py
        k = lim / max(1.0, (lim ** 4 + p2 * p2) ** 0.25)
        Px *= k; Py *= k
        tr = drive * max(0., min(1., (.21 - slip) / .11))
        tr -= (bf if front else br) * max(0., min(1., (LAMBDA_MAX + slip) / .09))
        S.spin[i] += (tr - Px) * W.TYRE_R * dt / 2.05
        wd = C_WATER * w * U * abs(U)
        if wd > 0.32 * N:
            wd = 0.32 * N
        S.wd[i] = wd
        Px -= ROLL_RES * N + wd
        if front:
            X, Y = Px * cd - Py * sd, Px * sd + Py * cd
        else:
            X, Y = Px, Py
        SX += X; SY += Y; Mz += S.xw[i] * Y - S.yw[i] * X
    S.fz = Ftz / (W.MASS * G)
    S.fzs += (S.fz - S.fzs) * dt / 0.05                                       # what the seat tells him, a twentieth of a second late
    # ---- the body on its springs ---------------------------------------------------------------------------------
    share = W.SPRUNG / W.MASS
    S.Zdd = Fz / W.SPRUNG - G
    S.thdd = (Mth + W.CG_H * SX * share) / W.I_PITCH
    S.phdd = (Mph + W.CG_H * SY * share) / W.I_ROLL
    S.Zd += S.Zdd * dt; S.thd += S.thdd * dt; S.phd += S.phdd * dt
    S.Z += S.Zd * dt; S.th += S.thd * dt; S.ph += S.phd * dt
    # ---- the car in the plane ------------------------------------------------------------------------------------
    kap = look(T['curv'], S.s)
    bank = ((S.h[0] + S.h[2]) - (S.h[1] + S.h[3])) / 2 / W.TRACK
    ax = (SX - C_AIR * u * abs(u)) / W.MASS - G * look(T['grade'], S.s)
    ay = SY / W.MASS - G * bank
    S.rd = Mz / I_YAW
    S.u += (ax + r * v) * dt; S.v += (ay - r * u) * dt; S.r += S.rd * dt
    c, s_ = math.cos(S.psi), math.sin(S.psi)
    sdot = (S.u * c - S.v * s_) / (1.0 - kap * S.e)
    S.e += (S.u * s_ + S.v * c) * dt
    S.psi += (S.r - kap * sdot) * dt
    S.s += sdot * dt
    # ---- what the cabin feels: specific force less the level 1 g, in the car's axes, at the centre of gravity ------
    fx, fy, fz = ax + G * S.th, ay + G * S.ph, S.Zdd
    S.f[0], S.f[1], S.f[2] = fx, fy, fz
    ox, oy, oz = S.phdd, -S.thdd, S.rd                                        # the shell's angular acceleration
    S.om[0], S.om[1], S.om[2] = S.phd, -S.thd, S.r
    S.omd[0], S.omd[1], S.omd[2] = ox, oy, oz
    _riders(S, dt, fx, fy, fz, ox, oy, oz, S.r * S.r)


def _riders(S, dt, fx, fy, fz, ox, oy, oz, r2):


    def at(p):                                                                # ... and at a place p of the shell (car frame)
        px, py, pz = p[0] - W.CG_X, p[1], p[2] - W.CG_H
        return (fx + oy * pz - oz * py - r2 * px, fy + oz * px - ox * pz - r2 * py, fz + ox * py - oy * px)
    # ---- the soft mount: a mass on the arm, a hinge that gives about AX1 and little about the two others ------------
    f = at(W.MOUNT_PIVOT)
    lev = _cross(MOUNT_COM, f)
    for k in range(3):
        a = AXES[k]
        drive_k = -(lev[0] * a[0] + lev[1] * a[1] + lev[2] * a[2]) / MOUNT_I[k] - (ox * a[0] + oy * a[1] + oz * a[2])
        q = S.ma[k]
        if k == 0:
            w, z = S.mount_w, S.mount_z
            w2 = w * w
            over = q - MOUNT_S0 if q > MOUNT_S0 else q + MOUNT_S0 if q < -MOUNT_S0 else 0.0
            net = drive_k - w2 * (q + MOUNT_P3 * q * q * q / (MOUNT_S0 * MOUNT_S0) + MOUNT_HARD * over)
            hold = w2 * S.mount_eps
            if S.mad[0] == 0.0 and -hold <= net <= hold:
                continue                                                      # dry friction holds the joint
            qd = S.mad[0] + (net - 2 * z * w * S.mad[0]) * dt
            fr = MOUNT_SLIDE * hold * dt
            if -fr <= qd <= fr and -hold <= net <= hold:
                qd = 0.0
            elif qd > 0.0:
                qd = qd - fr if qd > fr else 0.0
            else:
                qd = qd + fr if qd < -fr else 0.0
            S.mad[0] = qd
        else:
            w, z = S.mount_w * MOUNT_STIFF[k - 1][0], MOUNT_STIFF[k - 1][1]
            S.mad[k] += (drive_k - 2 * z * w * S.mad[k] - w * w * q) * dt
        S.ma[k] += S.mad[k] * dt
    # ---- the driver: helmet on neck and torso, braced against what lasts ---------------------------------------------
    f = at(W.HELMET_C)
    base = at(W.SEAT_H)
    S.fseat[0], S.fseat[1], S.fseat[2] = base
    for k, (fh, zh, fn, zn, braced) in enumerate(RIDER):
        w, v = 2. * math.pi * fh, 2. * math.pi * fn
        # The driver inclines his head slightly into the corner as he
        # looks there. The rest of the lean is forced by seat motion.
        aim = 0.023 * S.gaze if k == 1 else 0.
        if k == 2:
            aim = .006 - 0.017*S.chin
        S.brace[k] += (f[k] - S.brace[k]) * dt / .35
        x = S.torso[k]
        y = S.hd[k] - x - aim
        o1 = x - .017 if x > .017 else x + .017 if x < -.017 else 0.
        o2 = y - .028 if y > .028 else y + .028 if y < -.028 else 0.
        pull = v*v*(y + 4.*o2) + 2.*zn*v*(S.hdd[k] - S.torsod[k]) - braced*S.brace[k]
        belts = w*w*(x + 3.*o1) + 2.*zh*w*S.torsod[k]
        S.torsod[k] += ((6.4*pull - 43.4*belts) / 37. - base[k]) * dt
        S.hdd[k] += (-f[k] - pull) * dt
        S.torso[k] += S.torsod[k] * dt
        S.hd[k] += S.hdd[k] * dt
    # ---- what is loose: a strap end and the intercom lead, pendulums in the car's field ------------------------------
    for ang, angd, L, z, p in ((S.strap, S.strapd, W.STRAP_LEN, STRAP_ZETA, W.STRAP_PIVOT), (S.cable, S.cabled, W.CABLE_LEN, CABLE_ZETA, W.CABLE_PIVOT)):
        f = at(p)
        w2 = (G + f[2]) / L                                                   # light over a brow: the strap floats
        c = 2 * z * math.sqrt(G / L)
        for k, a in enumerate((-f[1], f[0])):
            q = ang[k]
            # Planar pendulums with a compliant check to bending at large angles.
            over = q - .85 if q > .85 else q + .85 if q < -.85 else 0.
            drive = (a * math.cos(q) - 6.*G*over) / L - w2 * math.sin(q)
            angd[k] += (drive - c * angd[k]) * dt
            ang[k] += angd[k] * dt


def record(S, t):
    T = S.T
    chi = look(T['psi'], S.s)
    yaw = chi + S.psi
    c, s_ = math.cos(yaw), math.sin(yaw)
    gx = look(T['x'], S.s) + look(T['lx'], S.s) * S.e                         # the centre of gravity over the ground
    gy = look(T['y'], S.s) + look(T['ly'], S.s) * S.e
    fwd, lft = W.CG_H * S.th - W.CG_X, W.CG_H * S.ph                          # the origin lies under it, CG_X behind
    x = gx + c * fwd - s_ * lft
    y = gy + s_ * fwd + c * lft
    z = S.Z - W.CG_X * S.th - W.CG_H
    ax_, ay_, az_ = (S.ma[0] * AX1[k] + S.ma[1] * AX2[k] + S.ma[2] * AX3[k] for k in range(3))
    M = _rot(ax_, ay_, az_)                                                   # the arm's turn about its joint
    cam = np.array(W.MOUNT_PIVOT) + M @ np.array(ARM)
    Rc = _rot(S.ph, -S.th, yaw)
    Rw = Rc @ M @ CAM_LOCAL
    pw = Rc @ cam
    S.qcam = _quat(Rw, S.qcam)
    return dict(
        car=(x, y, z, S.ph, -S.th, yaw),
        mount=(cam[0], cam[1], cam[2], ax_, ay_, az_),
        head=(W.HELMET_C[0] + S.hd[0], W.HELMET_C[1] + S.hd[1], W.HELMET_C[2] + S.hd[2],
              (S.torso[1] - S.hd[1]) / NECK, (S.hd[0] - S.torso[0]) / NECK, S.gaze),
        steer=S.st + S.kick, lever=S.lever, wiper=S.wiper, strap=(S.strap[0], S.strap[1]), cable=(S.cable[0], S.cable[1]),
        gear=float(S.gear), revs=S.rpm,
        speed=S.u, throttle=0.0 if S.cut else S.gas, brake=S.brake, seat_acc=(-S.fseat[1], S.fseat[0], S.fseat[2]),
        susp=tuple(S.q), load=tuple(S.F), tyre_z=tuple(S.h), tyre_kind=tuple(S.kind), tyre_water=tuple(S.wat),
        slip=S.psi, drift=math.atan2(S.v, S.u), yaw_rate=S.r, torque=0.0 if S.cut else torque(S.rpm, S.gas), path=(S.s - W.CG_X * math.cos(S.psi), S.e - W.CG_X * math.sin(S.psi)), wash=S.wash,
        cam=(x + pw[0], y + pw[1], z + pw[2], S.qcam[0], S.qcam[1], S.qcam[2], S.qcam[3]))


if __name__ == '__main__':
    P = channels.plan(HERE)
    S, step, record = make(P['rate'], start=P['t0'])
    ch = channels.run(step, S, P['rate'], P['seconds'], record, t0=P['t0'])
    events = sorted(S.events, key=lambda e: e['t'])
    channels.save(HERE + '/data', P['rate'], ch, events, meta=dict(program='simulate.py', seed=5), fps=P['fps'],
                  frames=P['frames'], t0=P['t0'])
    channels.extra(HERE + '/data', 'course_ground.json', W.COURSE,
                   'the description of the ground this run was computed on (kit/course.py): load it with course.Course',
                   fixed=True)
    sp = np.asarray(ch['speed'])
    print('simulate.py: %d steps at %g a second; speed %.1f to %.1f m/s; s %.1f to %.1f m; %d events'
          % (len(sp), P['rate'], sp.min(), sp.max(), np.asarray(ch['path'])[0, 0], np.asarray(ch['path'])[-1, 0], len(events)))
    print('simulate.py: peak upward acceleration %.2f g at the seat, travel up to %.0f mm, joint up to %.2f deg, yaw against the road up to %.1f deg'
          % (np.asarray(ch['seat_acc'])[:, 2].max() / G, 1000 * np.asarray(ch['susp']).max(),
             math.degrees(np.abs(np.asarray(ch['mount'])[:, 3:]).max()), math.degrees(np.abs(np.asarray(ch['slip'])).max())))
