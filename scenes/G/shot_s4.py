"""Panel 4 • One caution, five positive strokes, empty glass.

The set has already been retimed to S4. The wrist can pivot around each
contact without changing the pressure curve. Cap springs, compressed pads
and computer keep their shared clock. Everything is baked into the shot.
"""
from math import atan, radians, sin
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
import base
import filmlook
import look

# Coordinates on the face. Right towards Aldrin, -Y towards the lens.
face = base.face
UP = Euler(base.DSKY_ROT).to_matrix().col[2].copy()
Z = Vector((0., 0., 1.))
LENS = 50.
GATE = 36.
# A fixed lens shift keeps the film plane closer to parallel with the keys
# while looking across them. Offset in mm on the horizontal 36 mm gate.
SHIFT = Vector((9.36, -2.84))
OFFSET = Quaternion((-SHIFT.y, SHIFT.x, 0), atan(SHIFT.length / LENS))


def _ease(frame, a, b):
    t = min(1., max(0., (frame-a)/(b-a)))
    return t*t*(3.-2.*t)


def _pose(f):
    glide = _ease(f, -28, 152)
    dip = _ease(f, 21, 51)
    cross = _ease(f, 74, 124)
    # Start low, with the dark tile close to the last position of Earth.
    # Rise over the wrist as the readback crosses from VERB to NOUN.
    eye = face(-.342+.079*glide, -.551+.049*glide+.009*_ease(f,25,90), -.004+.180*_ease(f,29,96))
    x = .026-.017*dip+.005*cross
    z = .0096-.0228*dip+.0088*cross
    # Very small motion through the mount under continuous braking.
    x += .00013*sin(.137*f+1.7) + .000044*sin(1.14*f)
    z += .00010*sin(.182*f) + .00005*sin(1.31*f+.3)
    aim = face(x,-.009,z)
    roll = radians(-3.40 + 1.55*glide)
    back = (eye-aim).normalized()
    right = UP.cross(back).normalized()
    rotation = Matrix((right,back.cross(right),back)).transposed().to_quaternion()
    rotation = rotation @ Quaternion(Z,roll) @ OFFSET

    # Share the field between the ink, pressed cap and the skin of the
    # glove. Return towards the glass on the way out. Use axial distance.
    focus = face(-.008,-.008,.032)
    focus = focus.lerp(face(-.020,-.016,-.047),_ease(f,23,42))
    focus = focus.lerp(face(.031,-.014,-.042),_ease(f,71,112))
    focus = focus.lerp(face(.008,-.009,.037),_ease(f,112,132))
    distance = (eye-focus).dot(rotation @ Z)
    distance -= .016*_ease(f,23,40)*(1.-_ease(f,78,102))
    return eye, rotation, distance


def _camera(cam):
    d = cam.data
    cam.animation_data_clear()
    cam.constraints.clear()
    d.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    d.lens = LENS
    d.sensor_fit, d.sensor_width = 'HORIZONTAL', GATE
    d.shift_x, d.shift_y = SHIFT / GATE
    d.dof.focus_object = None
    d.dof.aperture_blades = 8
    filmlook.dof(cam, 'close', fstop=11.)
    old = None
    for f in range(-10,135):
        eye, q, dist = _pose(f)
        if old is not None and old.dot(q) < 0:
            q.negate()
        old = q
        cam.location, cam.rotation_quaternion = eye, q
        d.dof.focus_distance = dist
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        d.dof.keyframe_insert('focus_distance', frame=f)
    for owner in (cam,d):
        for curve in owner.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'


def _strip(name, at, to, width, height, spread, energy, temp, colour, diffuse=None):
    name = 'S4_' + name
    d = bpy.data.lights.new(name,'AREA')
    obj = bpy.data.objects.new(name,d)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = face(*at)
    back = (obj.location-face(*to)).normalized()
    tangent = UP.cross(back).normalized()
    obj.rotation_euler = Matrix((tangent,back.cross(tangent),back)).transposed().to_euler()
    d.shape = 'RECTANGLE'
    d.size, d.size_y = width, height
    d.spread = radians(spread)
    d.energy = energy
    d.use_temperature = True
    d.temperature, d.color = temp, colour
    d.cycles.max_bounces = 1
    if diffuse is not None:
        obj.rotation_euler.rotate_axis('Z',radians(diffuse))
        look._diffuser(obj)


def _light():
    for name,scale in [('Brow',.46),('Recess',.40),('Scale_return',.34),('Quilt',1.08)]:
        lamp = bpy.data.lights.get('LOOK_'+name)
        if lamp is not None:
            lamp.energy *= scale
    # Narrow light from the crew-right task lamp, through its louvre.
    _strip('Key bed', (.201,-.248,.179), (-.026,-.01,-.042),
           .098,.025,33,.019,3200,(.485,.64,1))
    # Light returned by the pale lip of panel 3 into the starboard bay.
    # Rake from the left to pick up the lacing and clamps behind the switches.
    _strip('Wing return', (.146,-.16,.061), (.247,.045,.009),
           .032,.124,58,.0107,4800,(.49,.685,1))
    # Two low returns from the pilot's scales and the lip above the keys.
    # These put a glint on the rubber without filling in its contact shadow.
    _strip('Control scale', (-.183,-.086,.079), (-.029,-.040,-.067),
           .083,.016,31,.0132,4800,(.47,.722,1),0)
    _strip('Glass sill', (-.004,-.014,-.018), (-.004,-.042,-.066),
           .156,.0042,106,.00176,4800,(.61,.79,1))
    # A brighter patch on the left lip rakes the pad crossing to ENTR.
    _strip('Task trim', (-.039,-.021,-.021), (.055,-.024,-.047),
           .018,.008,40,.00117,4800,(.58,.75,1))
    # The cover sees two faint, interrupted reflections of sleeved light.
    _strip('Liner', (.277,-.308,-.024), (.062,-.01,.014),
           .154,.043,152,.0027,4800,(.50,.721,1),45)
    _strip('Scale rim', (.047,-.245,.072), (-.081,-.01,.054),
           .162,.049,143,.00126,4800,(.56,.708,1),79)
    # Trim the lamp strengths with the look's animated-socket helper.
    # In particular zero stays zero up to and including frame 19.
    for m in bpy.data.materials:
        if not m.use_nodes or not m.name.startswith(('DSKY_EMIT_', 'MOUNT_EMIT_', 'DIALS_EMIT_')):
            continue
        node = m.node_tree.nodes.get('Principled BSDF')
        if node is None:
            continue
        name = m.name.rsplit('.',1)[-1]
        if m.name.startswith('DSKY_EMIT_'):
            gain = {'PROG':1.46,'Digits':.82,'EL':.78,'Divider':.86,'Activity':.88}.get(name,1.)
            if name in ('Digits','Divider','Activity'):
                look._filter(node.inputs['Emission Color'],(1.18,1.,1.44))
        else:
            gain = .82 if m.name.startswith('MOUNT_EMIT_') else .38
        look._level(node,node.inputs['Emission Strength'],gain)
    for mat in bpy.data.materials:
        if mat.name.startswith('MOUNT_') and mat.name.endswith(('Silicone boot','Fresh seal','Silicone crease')):
            color = mat.node_tree.nodes['Principled BSDF'].inputs['Base Color']
            look._filter(color,(1.58,1.05,.86))


def _folds():
    """Local tucks in the dorsal rubber at the two joints.

    Work in the existing moulding's ring coordinates. Apply the same offsets
    to every shape, well clear of the pad, so the loaded area and the timing
    of compression are unchanged.
    """
    tip = bpy.data.objects.get('GLOVE_IVA.Index moulding')
    if tip is None:
        return
    import region_glove as glove
    import numpy as np
    me = tip.data
    rows,cols = glove.SECTIONS[0],glove.SIDES[0]
    if not me.shape_keys or len(me.vertices)!=rows*cols:
        return
    # Longitudinal position along the finger in mm, azimuth from the back.
    s = np.r_[np.linspace(0.,92.,rows-22),np.full(22,103.)][:,None]
    phi = np.arange(cols)*2*np.pi/cols
    c, h = np.cos(phi), np.sin(phi)
    def lobe(x):
        return np.exp(-x*x)
    rise = np.zeros((rows,cols))
    ridge = np.zeros_like(rise)
    for end,angle,width,slope,depth,arc in (
            (30.,-.23,1.72, 4.2,.33,.40),
            (34., .10,1.28, 5.7,.61,.54),
            (37., .33,1.01, 3.3,.37,.32),
            (49.,-.29,1.15,-5.1,.60,.47),
            (52.,-.17,1.12,-4.3,.43,.37),
            (63., .24,1.69,-3.4,.34,.51),
            (68., .03,1.05,-2.9,.56,.35),
            (78.,-.26,1.43, 2.7,.38,.37)):
        strand = (s-end-slope*(h-angle)-.36*np.sin(phi*6+end))/width
        fade = lobe((h-angle)/arc)*np.maximum(c,0.)
        rise += depth*(.70*lobe(strand+.97)-lobe(strand-.33))*fade
        ridge += lobe(strand+1.)*fade
    # Flatten the used face of the first bead and pinch the neck above it.
    rise -= (.82*lobe((s-43.+2*h)/5.)+.64*lobe((s-60.-2*h)/10.))*np.maximum(c,0.)
    rise *= np.clip((s-26.)*.2,0.,1.)*np.clip((84.-s)*.25,0.,1.)
    xyz = np.empty(rows*cols*3,'f')
    for shape in me.shape_keys.key_blocks:
        shape.data.foreach_get('co',xyz)
        verts = xyz.reshape(rows,cols,3)
        radial = verts-verts.mean(axis=1,keepdims=True)
        radial /= np.maximum(np.linalg.norm(radial,axis=-1,keepdims=True),1.e-6)
        verts += radial*(.001*rise[:,:,None])
        shape.data.foreach_set('co',xyz)
        if shape==me.shape_keys.reference_key:
            me.vertices.foreach_set('co',xyz)
    # A rubbed high spot carries less sharp ribs and a little grey bloom.
    values=np.empty(rows*cols,'f')
    for name,gain in (('bloom',.25),('rib',-.22),('scrub',.058)):
        attr=me.attributes['GLOVE_'+name]
        attr.data.foreach_get('value',values)
        values += gain*ridge.ravel()
        attr.data.foreach_set('value',values)
    me.update()


def _swing():
    """Turn about the loaded pad, leaving the full cap spring curve intact."""
    wrist = bpy.data.objects.get('GLOVE_IVA.Wrist')
    ad = wrist.animation_data if wrist else None
    if not ad or not ad.action or not bpy.data.objects.get('GLOVE_IVA.Index moulding'):
        return
    import region_glove as rubber
    # Clock the loose cloth and all its seams together around the ring.
    # The stitched name is briefly visible on the first reach.
    for part in wrist.children:
        if part.type=='MESH' and part.data.attributes.get('GLOVE_handling') is not None:
            part.rotation_euler.y -= radians(10.)
    curves = ad.action.fcurves
    loc = [curves.find('location',index=i) for i in range(3)]
    ori = [curves.find('rotation_quaternion',index=i) for i in range(4)]
    normal = rubber.D.col[1].copy()
    # At each stroke, load the lower-right quadrant. Leave the upper rail
    # of the key visible against the inset and keep the whole compressed
    # patch on the cap. Turn the wrist during the free part of each arc.
    strokes = [(22,0.,0.,0.), (43,1.5,2.7,-2.5), (60,10.,3.55,-2.8),
               (78,1.,2.6,-2.4), (96,4.,3.3,-2.6), (113,10.,3.6,-2.7),
               (141,0.,0.,0.)]
    for i,k in enumerate(loc[0].keyframe_points):
        f = k.co.x
        if f < 22 or f > 141:
            continue
        for (a,*p),(b,*q) in zip(strokes,strokes[1:]):
            if f <= b:
                break
        t = _ease(f,a+3,b-2)
        tilt,dx,dz = (x+(y-x)*t for x,y in zip(p,q))
        g = f + base.START['S4']-1
        key,d,_ = rubber.beats(g)
        pivot = base.key_point(key) if -2 <= d <= 3 else rubber.passage(g)[0]
        r = Quaternion(normal,radians(tilt))
        pos = Vector([c.keyframe_points[i].co.y for c in loc])
        rot = Quaternion([c.keyframe_points[i].co.y for c in ori])
        pos = pivot + r @ (pos-pivot)
        rot = r @ rot
        # Retract before traversing. Give each new key a clear lead-in.
        lift = 16*t*t*(1.-t)*(1.-t)
        dz -= {43:11.,60:4.,78:7.,96:10.}.get(a,0.)*lift
        dy = -{43:9.,60:10.,78:9.,96:11.}.get(a,0.)*lift
        # Keep withdrawing past the frame edge at the cut.
        away = _ease(f,116,126)*(1.-_ease(f,126,141))
        pos += rubber.D @ Vector((.001*dx+.043*away,.001*dy,.001*dz-.077*away))
        for c,v in zip(loc+ori,(*pos,*rot)):
            c.keyframe_points[i].co.y = v
    for c in loc+ori:
        c.update()


def apply():
    sc = bpy.context.scene
    _folds()
    _swing()
    _camera(sc.camera)
    _light()
    filmlook.quality(sc,'close',threshold=.033)
    filmlook.motion_blur(sc,.5)
    sc.frame_set(sc.frame_current)
