"""Camera animation for F shots S1 and S3 in local frames."""
from math import atan, atan2, asin, hypot, pi
import bpy
from mathutils import Vector, Euler
import base

DIGITS, MIRROR, GRIP = base.DIGITS, base.MIRROR, base.GRIP
# Fixed framing references from the contract, independent of instrument motion.
SELECTOR = (38.05, .095, .194)
RECORDER = (33.058, -.178, -.394)

# Centre of the virtual image behind the steering flat, at alignment.
_through_flat = (Vector(MIRROR) - Vector(base.REFLECT_EYE)).normalized()
REFLECTED_CLOVER = tuple(Vector(MIRROR) + _through_flat * (base.CROWN_Z - MIRROR[2]))

# Each mark gives a frame, lens position, a fixed point in the set, its position
# across/down the gate, and a point on the plane of sharp focus.
_PATHS = {
    # The broken line of daylight becomes the row of digits.
    'S1': (23, 6.3, [
        (1,   (34.871,-.694,.438), DIGITS, (.837,.352), (32.54,-1.262,.316)),
        (23,  (34.598,-.715,.452), DIGITS, (.848,.365), (32.697,-1.224,.317)),
        (46,  (33.983,-.779,.493), DIGITS, (.851,.439), (33.342,-.389,.398)),
        (56,  (33.741,-.811,.503), DIGITS, (.842,.496), DIGITS),
        (81,  (33.405,-.880,.485), DIGITS, (.714,.523), (33.125,-.315,.397)),
        (112, (33.304,-.885,.450), DIGITS, (.644,.520), DIGITS),
    ]),
    # Find the sky in the silver. Let the tube lean into the clear left edge.
    'S2': (39, 6.3, [
        (1,  (34.484,.789,.533), MIRROR, (.620,.765), base.CLOVER),
        (15, (34.505,.774,.560), MIRROR, (.625,.670), REFLECTED_CLOVER),
        (32, (34.585,.719,.638), MIRROR, (.641,.438), REFLECTED_CLOVER),
        (43, (34.651,.674,.675), MIRROR, (.653,.393), REFLECTED_CLOVER),
        (58, (34.727,.613,.704), MIRROR, (.669,.365), REFLECTED_CLOVER),
        (84, (34.792,.562,.722), MIRROR, (.680,.332), MIRROR),
    ]),
    # The pressure reaches the stylus and leaves the hand.
    'S3': (60, 9.5, [
        (1,   (33.106,-.935,.127), GRIP, (.711,.526), base.WRIST),
        (21,  (33.110,-.952,.120), GRIP, (.691,.529), base.WRIST),
        (54,  (33.137,-1.061,.073), GRIP, (.565,.535), (32.944,-.508,-.128)),
        (74,  (33.145,-1.142,.039), GRIP, (.493,.534), (32.953,-.497,-.138)),
        (94,  (33.141,-1.174,.018), GRIP, (.409,.470), (33.132,-.393,-.150)),
        (103, (33.135,-1.180,.011), GRIP, (.396,.445), base.INK),
        (132, (33.099,-1.183,-.012), GRIP, (.350,.152), (32.842,-.162,-.394)),
        (147, (33.092,-1.183,-.018), GRIP, (.338,.112), (32.82,-.155,-.394)),
    ]),
    # Look past the black head cover, catching the light on the moving alloy.
    'S4': (56, 7.1, [
        (1,   (32.752,-.926,-.159), RECORDER, (.650,.497), (32.822,-.155,-.394)),
        (45,  (32.813,-.920,-.154), RECORDER, (.647,.488), (32.876,-.181,-.394)),
        (80,  (32.910,-.896,-.144), RECORDER, (.638,.476), (32.959,-.145,-.394)),
        (112, (32.981,-.842,-.141), RECORDER, (.605,.455), (33.054,-.155,-.394)),
        (132, (33.014,-.800,-.144), RECORDER, (.582,.445), (33.082,-.204,-.394)),
        (160, (33.034,-.773,-.149), RECORDER, (.561,.439), (33.094,-.326,-.389)),
    ]),
    # The camera hangs clear of the floor. Come up to the back as it seats.
    'S5': (31, 5.6, [
        (1,   (36.144,-.688,-.006), SELECTOR, (.444,.788), (38.,.02,.852)),
        (22,  (36.453,-.628,-.024), SELECTOR, (.417,.755), (38.,.01,.666)),
        (44,  (37.002,-.535,-.041), SELECTOR, (.365,.581), (38.012,-.008,.178)),
        (57,  (37.245,-.475,-.031), SELECTOR, (.346,.506), (38.022,-.009,.156)),
        (84,  (37.518,-.467,.083), SELECTOR, (.362,.414), (38.076,-.034,.136)),
        (112, (37.570,-.486,.132), SELECTOR, (.375,.391), (38.128,-.062,.130)),
    ]),
    # One last stroke behind the glass. Let focus make the cut to UT.
    'S6': (77, 5.6, [
        (1,   (32.989,-1.075,.500), DIGITS, (.798,.469), (33.124,-.306,.400)),
        (27,  (32.999,-1.071,.497), DIGITS, (.792,.466), (33.138,-.307,.400)),
        (49,  (33.040,-1.055,.485), DIGITS, (.778,.452), (33.152,-.306,.400)),
        (76,  (33.201,-.965,.444), DIGITS, (.602,.400), DIGITS),
        (89,  (33.234,-.946,.434), DIGITS, (.551,.384), DIGITS),
        (112, (33.240,-.942,.430), DIGITS, (.540,.379), DIGITS),
    ]),
}


def _angle(eye, mark, uv, lens):
    """Level the camera and pin a mark at u,v without shifting the lens."""
    d = (Vector(mark)-Vector(eye)).normalized()
    x, h = (uv[0]-.5)*36/lens, (.5-uv[1])*20.25/lens
    # (x, h, -1) is the mark's ray in camera space. Resolve its elevation
    # first so the yaw correction holds the same gate position at any pitch.
    ray_length = hypot(1, x, h)
    pitch = asin(d.z * ray_length / hypot(1, h)) - atan(h)
    turn = atan2(-d.x, d.y) + asin(x / (ray_length * hypot(d.x, d.y)))
    return Euler((pi/2+pitch,0,turn),'XYZ')


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if isinstance(shots, str):
        shots = [shots]
    for sid in (_PATHS if shots is None else shots):
        if not isinstance(sid, str) or sid not in _PATHS:
            continue
        ob = bpy.data.objects.get('CAM_'+sid)
        if ob is None:
            continue
        cam = ob.data
        ob.animation_data_clear()
        cam.animation_data_clear()
        ob.constraints.clear()
        ob.rotation_mode = 'XYZ'
        lens, iris, marks = _PATHS[sid]
        cam.sensor_fit, cam.sensor_width = 'HORIZONTAL', 36
        cam.lens = lens
        cam.shift_x = cam.shift_y = 0
        dof = cam.dof
        dof.use_dof, dof.focus_object = True, None
        dof.aperture_fstop, dof.aperture_blades = iris, 8
        # Each focus mark is a point in space. Use its distance perpendicular
        # to the sensor so off-axis details stay sharp.
        for f, eye, mark, uv, focus in marks:
            rot = _angle(eye,mark,uv,lens)
            ob.location, ob.rotation_euler = eye, rot
            ray = rot.to_matrix() @ Vector((0,0,-1))
            dof.focus_distance = (Vector(focus)-Vector(eye)).dot(ray)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
            cam.keyframe_insert('dof.focus_distance',frame=f)
