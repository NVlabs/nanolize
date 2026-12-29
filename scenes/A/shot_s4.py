"""Gando, S4. Follow the pressed fold, hold the screw, rise to the catch.

All positions in the two camera tables are apron offsets in millimetres
from the crown of the fuselage at Paris / Kitt Peak. Distances to the film
plane are measured on the optical axis. No animation needs this module
after the build.
"""
from math import radians, exp, cos, sin
from mathutils import Vector, Quaternion
import bpy
import numpy as np
import base
import filmlook

# Frame, lens XYZ, aim XYZ, camera roll in degrees.
_TRACK = (
    (-14, -158, -546, 244,  -78,    11, 26,     7),
    (  1, -174, -558, 252,  -51,   -20, 24,     7),
    ( 16, -184, -598, 268,   -1,   -58, 14,   6.5),
    ( 30, -201, -643, 294,   29,   -45, 14,   5.5),
    ( 43, -226, -668, 338,   12,   -13, 12,   4.5),
    ( 57, -260, -673, 391,  -18,    -7, 11,     4),
    ( 70, -294, -646, 441,  -43,    -7, 12,     4),
    ( 84, -345, -596, 487,  -23,   -20,  9,   5.3),
    ( 98, -417, -507, 514,   10,   -30,  6,   8.2),
    (112, -484, -374, 524,   23, -30.8,  4, 13.35),
    (126, -506, -301, 520, 25.7, -31.5,  4, 16.45),
    (135, -507, -296, 519, 25.7, -31.5,  4,  16.6),
    (150, -507, -296, 519, 25.7, -31.5,  4,  16.6),
)

# The plane cuts through the working thumb. Dip to the adjacent slot on
# the turn, follow the seam again, then let the material lift past focus.
_FOCUS = (
    (-14, -111,   13, 33),
    (  1, -100,  -49, 29),
    ( 15,  -49, -121, 25),
    ( 26,   30, -106, 25),
    ( 31,   40,  -77, 25),
    ( 36,   30,  -51, 24),
    ( 43,    6,  -39, 11),
    ( 49,  -26,  -25, 17),
    ( 59,  -82,   26, 26),
    ( 70, -122,    0, 32),
    ( 84, -100,  -38, 31),
    ( 98,   15,  -70, 25),
    (104,   31,  -52, 26),
    (115,   80,  -44,  5),
    (126,   82,  -45,  3),
    (145,   82,  -45,  3),
)
_LENS = 76.0


def _point(x, y, z):
    a, b, h = base.CLOVER
    return base.W(a + x*.001, b + y*.001, h + z*.001)


def _move(camera):
    data = camera.data
    camera.animation_data_clear()
    camera.constraints.clear()
    data.animation_data_clear()
    camera.rotation_mode = 'QUATERNION'
    data.lens = _LENS
    data.sensor_width = 36.
    data.sensor_fit = 'HORIZONTAL'
    data.shift_x = data.shift_y = 0.
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    filmlook.dof(camera, 'close', fstop=11.)
    for frame in range(-1, 142):
        x, y, z, u, v, w, roll = base._spline(_TRACK, frame)
        # Walk across the reflection without panning past the fastener.
        # The carriage keeps rising while the turn slows in screen space.
        k = (frame - 43.) * exp(-((frame - 43.) / 8.2) ** 2)
        u += 1.54 * k
        v -= 1.09 * k
        z += 3.9 * (frame - 43.) * exp(-((frame - 43.) / 13.8) ** 2)
        pos = _point(x, y, z)
        axis = (_point(u, v, w) - pos).normalized()
        rot = axis.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), radians(roll))
        camera.location = pos
        camera.rotation_quaternion = rot
        focus = _point(*base._spline(_FOCUS, frame))
        data.dof.focus_distance = (focus - pos).dot(axis)
        camera.keyframe_insert('location', frame=frame)
        camera.keyframe_insert('rotation_quaternion', frame=frame)
        data.keyframe_insert('dof.focus_distance', frame=frame)
    # Sample the smooth path on both sides of the shutter interval.
    # In 4.5 an action can have a separate slot for the camera data.
    for obj in (camera, data):
        anim = obj.animation_data
        for curve in anim.action.layers[0].strips[0].channelbag(anim.action_slot).fcurves:
            for p in curve.keyframe_points:
                p.interpolation = 'LINEAR'


def _trim(name, scale, color=None):
    ob = bpy.data.objects.get(name)
    if ob is None or ob.type != 'LIGHT':
        return
    ob.data.energy *= scale
    if color is not None:
        ob.data.color = color


def _light(label, xyz, aim, w, h, watts, col, links, angle=0.):
    name = 'S4_' + label
    data = bpy.data.lights.new(name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size = w
    data.size_y = h
    data.energy = watts
    data.color = col
    data.volume_factor = 0.
    data.cycles.max_bounces = 1
    beam = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(beam)
    beam.location = base.W(xyz)
    q = (base.W(aim) - beam.location).to_track_quat('-Z', 'Y')
    beam.rotation_euler = (q @ Quaternion((0, 0, 1), radians(angle))).to_euler()
    if links:
        rec = bpy.data.collections.new(name + '_receivers')
        for ob in bpy.context.scene.objects:
            if ob.type in ('MESH', 'CURVE') and ob.name.startswith(links):
                rec.objects.link(ob)
        beam.light_linking.receiver_collection = rec
    return beam


def _wink():
    # The cut on the port fastener has two very narrow polished facets.
    # Read it from this build. The direction of the return is fixed in
    # space. It will only be visible as the lens moves past the slot.
    boss = bpy.data.objects.get('JET_A.IR.Retainer.Heads.003')
    if not boss or boss.type != 'MESH':
        return
    mesh = boss.data
    slots = {i for i, m in enumerate(mesh.materials) if m and 'Polished flute' in m.name}
    lip = [p for p in mesh.polygons if p.material_index in slots]
    if not lip:
        return
    M = boss.matrix_world
    centre = M @ (sum((p.center for p in lip), Vector()) / len(lip))
    normal = M.to_quaternion() @ sum((p.normal for p in lip), Vector()).normalized()
    eye = _point(*base._spline(_TRACK, 43.)[:3])
    ray = (centre - eye).normalized().reflect(normal)
    _light('Hood edge', base.local(centre + 2.5 * ray), base.local(centre),
           .135, .128, 26., (1., .54, .24),
           ('JET_A.IR.Retainer.Heads.003', 'GLASS_Port.Broken crescent', 'GLASS_Port.Flakes'))


def _dawn(sc):
    _trim('LOOK_Reflected sky', .66, (.78, .8, 1.))
    _trim('LOOK_Breaking blue', .60)
    _trim('LOOK_High window', .75)
    _trim('RAMP_LAMP_Crown', .83, (1., .49, .218))
    key = bpy.data.objects.get('RAMP_LAMP_Crown')
    if key and key.type == 'LIGHT' and key.data.type == 'SPOT':
        key.data.shadow_soft_size = 1.12
        key.data.specular_factor = .4
    sc.view_settings.exposure -= .13

    # Atlantic sky at the knuckles and enamel bounce into the lower fold.
    _light('Window edge', (36.55, 2.14, 7.27), (35.5, 0, 6.62),
           2.80, 1.20, 28., (.42, .63, 1.), ('TOUCH_',))
    _light('Cotton', (36.1, -.52, 6.77), (35.47, -.04, 6.61),
           .44, .27, 5.05, (1., .73, .50), ('TOUCH_Double', 'TOUCH_Turned'))

    # Use the same feather and sky texture as the broad fill in look.py.
    import look
    sky = _light('Cloud slit', (38.41, 2.18, 8.96), (35.5, 0., 6.59),
                 3.20, .77, 4.0, (.39, .74, 1.), ('JET_A.IR.',), -19.)
    look._soft(sky, broken=True)
    _wink()

    # Cooler return from the roof, up into the shadow along the nail.
    gloss = _light('Nail', (35.64, -.92, 7.19), (35.49, -.05, 6.619),
                   .76, .329, 2.85, (.975, .91, .91),
                   ('TOUCH_Five nails', 'TOUCH_Cuticles', 'TOUCH_From cuff'), 13.)
    gloss.data.diffuse_factor = .91

    # Return from the pool of lamp light on the far side of the glass.
    # The fixed patch only enters the aperture as the eye rises past
    # the clearing cloth. The practical itself is in the turned bevel.
    final_eye = _point(*_TRACK[-1][1:4])
    bounce = _point(85, -46, 3.6)
    ray = (bounce - final_eye).normalized().reflect(Vector((0., 0., 1.)))
    ghost = _light('Return', base.local(bounce + .75 * ray), base.local(bounce),
                   .051, .0225, .048, (1., .287, .052), ('JET_A.IR.Pane',), 12.)
    ghost.data.shape = 'ELLIPSE'


def _ease(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def _hill(t):
    return np.exp(-t*t)


def _envelope(p, x, y):
    """Sole of the fold in the grip's frame, mm. Keep the five different
    tangent planes, including the small drop onto the enamel in between."""
    c, s = cos(p['yaw']), sin(p['yaw'])
    u = (p['pad'].x - base.CLOVER_X)*1000. + c*x - s*y
    v = p['pad'].y*1000. + s*x + c*y
    r = base.RADIUS*1000.
    shell = np.sqrt(r*r-v*v)
    h = shell
    for i, (a, b) in enumerate(base.PANES):
        a, b = a*1000., b*1000.
        d = np.sqrt((u-a)**2+(v-b)**2) - (16. if i == 4 else 50.)
        plane = (r*(r+3.6)-b*v)/(r*r-b*b)**.5
        h = np.maximum(h, shell+(plane-shell)*np.clip(1.-d/(5. if i==4 else 11.),0.,1.))
    return h + 1000.*(base.AXIS_H - p['pad'].z)


def _dorsum(x,y,z):
    # Reduce both the positive and negative relief, keeping the veins
    # and the excursion of the knuckles. Same field on the fine hairs.
    ridge = np.zeros_like(x)
    for j, b in enumerate((-26.4,-4.4,17.1,36.)):
        axis = b*(.31+.69*_ease((x+162.)/138.))+.83*np.sin(.12*x+.8*j)
        d = y-axis
        ridge += (.89 if j<3 else .62)*_hill(d/3.8)-.40*_hill((d-6.)/5.)
    return ridge*_ease((z-43.)/10.)*_hill((x+68.)/49.)*_ease((-x-13.)/28.)


def _nail_tips(points):
    # The plate is a set of 18 by 29 lofts. Fair across the clipped
    # distal margin, leaving the lips and cuticles at their actual roots.
    nails = points.reshape(5,18,29,3)
    weight = _ease((np.arange(18)-6.)/7.)[None,:,None,None]
    for _ in range(9):
        nails[:,:,1:-1] += .28*weight*(nails[:,:,2:]+nails[:,:,:-2]-2.*nails[:,:,1:-1])


def _press(f, xyz, cloth):
    """Warp all the moving layers together at the grip. At low height
    the nap yields, higher up the hand translates with the cotton.
    The last few mm of loose return can stick independently of the palm.
    """
    p = base.polish(f)
    hold = float(_ease((111.-f)/8.))
    if not hold:
        return
    x,y,z = xyz.T
    hit = exp(-((f-28.8)/6.)**2) + exp(-((f-98.)/5.)**2)
    turn = exp(-((f-71.)/6.)**2)
    free = exp(-((f-61.)/7.)**2)
    load = .12+.185*p['pressure']+.115*hit+.15*turn-.098*free
    # The long loose corner checks as the index starts round. A diagonal
    # tuck rolls towards the open end. On the return the short end catches.
    if cloth:
        heel = _ease((-y-48.)/22.)*_ease((26.-z)/11.)
        corner = _ease((x-39.)/42.)*_ease((y+12.)/46.)
        tug = exp(-((f-32.)/7.)**2)+.93*exp(-((f-101.)/6.)**2)
        drag = exp(-((f-69.)/8.)**2)
        lag = hold*(.32+.68*_ease((16.-z)/15.))
        x += hold*corner*(4.4-15.8*tug) + heel*lag*(6.*drag-4.3*hit+2.*np.sin(.12*x+.09*f))
        y += hold*(corner*(-5.9*tug+3.4*turn) -
                   heel*(2.2+3.5*turn+3.*np.sin(.085*x-.079*f)+1.6*np.sin(.169*x+.87)))

    floor = _envelope(p,x,y)
    h = np.maximum(0., z-floor-.36)
    # A soft limit on the shortening keeps the phalanges round.
    seat = h+(z-h)*_ease((z-6.)/13.)
    amount = 13.-.5*(13.-seat+np.sqrt((13.-seat)**2+5.))
    z -= hold*load*np.maximum(0.,amount)*_ease((x+113.)/74.)
    if not cloth:
        # The thumb rolls into the returned edge ahead of the forefinger.
        z -= hold*(1.04+.58*hit+.38*turn)*_hill((x+16.)/26.)*_hill((y+57.)/14.)
        return
    # Compress the open mouth against the pane, leaving gaps at the
    # seam ends. The little sewn loops ride the same deformation.
    h = np.maximum(0.,z-floor-.39)
    edge = np.maximum(_ease((-y-47.)/20.), _ease((x-48.)/24.)*_ease((19.-y)/36.))
    slope = .74+.19*np.cos(.094*x+.058*f)+.09*np.sin(.25*x-.04*f)
    z -= hold*edge*slope*h*(.82-.61*_ease((h-3.)/11.))
    z -= hold*_ease((-y-52.)/12.)*(.95+.3*hit)*_ease(h/3.)*_ease((12.-h)/8.)
    # Give under the first finger. The high point rolls into the web as
    # load comes on, then unfurls with the change in direction.
    tuck = _hill((x-3.-6.*free+5.*turn)/19.)*_hill((y+41.+.07*x)/10.)
    z -= hold*tuck*(5.3+6.7*hit+4.1*turn-3.2*free)*_ease((h-5.)/19.)
    roll_in = _hill((x-8.-.33*(y+33.))/17.)*_hill((y+33.)/10.)*_ease((h-11.)/17.)
    z += hold*roll_in*(.42-3.8*hit-1.2*turn)
    x += hold*roll_in*(3.35*turn-3.3*hit+1.3*np.sin(f*.163))
    roll = _hill((x-.42*y-51.+7.*tug)/8.)
    z += hold*corner*(11.8*tug*roll+3.*turn-3.9*tug)*_ease(h/6.)
    z += hold*heel*_ease(h/8.)*(2.8*_hill((x-20.+26.*turn)/8.) -
                               2.3*_hill((x+2.-10.*hit)/11.))
    # The tucked end angles in towards the index, away from the long
    # selvedge. Push its underside flat without closing the mouth above.
    under = _ease((x-18.)/14.)*_ease((83.-x)/21.)*_ease((-y-22.)/18.)
    gap = np.maximum(z-floor-.38,0.)
    pin = (.72+.16*turn+.08*hit-.30*free)*hold
    z -= pin*under*np.minimum(3.35,.86*gap)*_ease((16.-gap)/10.)
    z += hold*np.maximum(floor+.38-z,0.)


def _cotton_and_hand():
    # Edit the absolute keys in situ. The farm needs only the original
    # key timing, parent transforms and subdivision, in any frame order.
    for ob in bpy.context.scene.objects:
        if ob.type!='MESH' or not ob.parent or ob.parent.name!='TOUCH_Stroke':
            continue
        keys=ob.data.shape_keys
        if not keys or keys.use_relative:
            continue
        cloth=ob.name.startswith(('TOUCH_Double','TOUCH_Turned'))
        nail=ob.name.startswith('TOUCH_Five nails')
        skin=ob.name.startswith(('TOUCH_From cuff','TOUCH_Fine hairs'))
        points=np.empty((len(ob.data.vertices),3),dtype='f')
        for key in keys.key_blocks:
            frame=int(key.name.rsplit('_',1)[1])
            if frame>112 and cloth:
                break
            key.data.foreach_get('co',points.ravel())
            points*=1000.
            if skin:
                points[:,2]-=_dorsum(*points.T)
            if nail and len(points)==5*18*29:
                _nail_tips(points)
            _press(frame,points,cloth)
            points*=.001
            key.data.foreach_set('co',points.ravel())
        ob.data.update()


def _read(image):
    w,h=image.size
    pixels=np.empty((h,w,4),dtype='f')
    image.pixels.foreach_get(pixels.ravel())
    return pixels


def _pack(src, pixels):
    # Pack fresh data rather than leaving a dirty buffer whose previous
    # contents could reappear when the render machine opens the file.
    w,h=src.size
    im=bpy.data.images.new('S4_'+src.name,width=w,height=h,alpha=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(pixels,0.,1.).ravel())
    im.update()
    im.pack()
    src.user_remap(im)


def _clear_panes():
    # The original lapping maps contain fixed salt, mobile salt, and the
    # instant the cloth arrives. Shift material between the first two.
    # Full dirt before contact, preserve dry corners and the gasket ledge.
    for im in list(bpy.data.images):
        if not im.name.startswith(('GLASS_Lapping','GLASS_First oval')):
            continue
        pix=_read(im)
        w=im.size[0]
        xy=((np.arange(w,dtype='f')+.5)/w-.5)*104.
        r=np.hypot(xy[:,None],xy[None,:])
        inset=(16. if 'Centre' in im.name else 50.)-r
        loose=.65*pix[:,:,0]*(pix[:,:,2]>0.)*_ease(inset/2.9)
        pix[:,:,0]-=loose
        pix[:,:,1]+=loose
        _pack(im,pix)

    for mat in bpy.data.materials:
        if not mat.name.startswith('GLASS_Irtran II'):
            continue
        gloss=next(n for n in mat.node_tree.nodes if n.type=='BSDF_GLOSSY')
        ramp=gloss.inputs['Roughness'].links[0].from_node
        ramp.inputs['To Min'].default_value=.036
        if 'Starboard' in mat.name:
            gloss.inputs['Color'].default_value=(.83,1.,.817,1.)
        elif 'Forward' in mat.name:
            gloss.inputs['Color'].default_value=(1.,.84,.928,1.)

    # Leave the missing portions of the arc broken. Raise only the salt
    # trapped against the packing at the replacement fastener.
    for ob in bpy.context.scene.objects:
        if ob.name.startswith(('GLASS_Port.Broken crescent','GLASS_Port.Lip of the seat')):
            att=ob.data.attributes.get('GLASS_trace')
            if att:
                density=np.empty(len(att.data),'f')
                att.data.foreach_get('value',density)
                att.data.foreach_set('value',2.4*density)


def _mottle(rng,n,m,p,q):
    """Soft irregularities in a grid of samples, at p by q grid steps."""
    row,col=np.arange(n,dtype='f')/p,np.arange(m,dtype='f')/q
    i,j=row.astype('i'),col.astype('i')
    a=rng.standard_normal((i[-1]+2,j[-1]+2),dtype='f')
    u,v=_ease(row-i.astype('f'))[:,None],_ease(col-j.astype('f'))
    b=a[:,j]*(1.-v)+a[:,j+1]*v
    return b[i]*(1.-u)+b[i+1]*u


def _apron_light():
    # Resolve the torn edges of the moving slot in the marine layer.
    # The lower pair reflect a thin outlying wisp at the end of the rise.
    ob=bpy.data.objects.get('MOTION_Trade haze')
    if not ob:
        return
    a=ob.data.attributes.get('Radiance')
    count=len(ob.data.vertices)
    pos=np.empty((count,3),'f')
    ob.data.vertices.foreach_get('co',pos.ravel())
    u,v,_=pos.T/490.
    col=np.unique(u).size
    rng=np.random.default_rng(631)
    def field(p,q):
        return _mottle(rng,count//col,col,p,q).ravel()
    soft=field(9.,16.)
    detail=.55*field(3.2,6.8)+.21*field(1.6,3.7)
    rad=np.empty(count,'f')
    a.data.foreach_get('value',rad)
    d=v-.512+.764*(u-.75)+.028*soft+.012*detail
    torn=_hill((d+.014)/.033)+.42*_hill((d-.062)/.022)+.28*_hill((d+.08)/.079)
    trail=_hill((u-.804)/.294)*_ease((v-.09)/.23)
    rad*=np.clip(.95+.25*soft+.44*detail,.38,1.5)
    rad+=torn*trail*np.clip(.94+.41*soft+.74*detail,0.,1.8)
    low=v-.306+.91*(u-.9)+.016*soft+.011*detail
    rad+=_hill((u-.903)/.158)*_ease((v-.1)/.12)*_hill(low/.023)*np.clip(1.2+.59*soft+.96*detail,0.,2.)
    a.data.foreach_set('value',rad)


def _paint():
    # Dry margin spans 416 mm, centred on the clover. R is the deposit,
    # G is bright abraded enamel, B the change in gloss under handling.
    im=bpy.data.images.get('Finish · Dry margin')
    if not im:
        return
    pix=_read(im)
    n=im.size[0]
    line=((np.arange(n,dtype='f')+.5)/n-.5)*416.
    x,y=line[None,:],line[:,None]
    rng=np.random.default_rng(197306)
    grit=_mottle(rng,n,n,2.6,1.74)
    blot=_mottle(rng,n,n,22.,31.)
    tooth=rng.standard_normal((n,n),dtype='f')
    pix[:,:,0]*=1.42
    pix[:,:,1]*=1.52
    pix[:,:,2]*=1.4
    # Three overlapping interrupted rubs where a tool pouch was dragged
    # past the rim. Most of the impression only changes the reflection.
    for cx,cy,angle,length,bend in ((125,-98,.88,79,.0014),
                                     (137,-86,.71,75,.0021),
                                     (133,-103,1.02,69,.0012)):
        j,i=np.searchsorted(line,[-198.,23.])
        s=(slice(j,n//2+90),slice(i,n-1))
        xx=x[:,s[1]]-cx
        yy=y[s[0],:]-cy
        u=xx*cos(angle)+yy*sin(angle)
        v=yy*cos(angle)-xx*sin(angle)+bend*u*u+.24*blot[s]+.064*grit[s]
        fade=_ease((length-np.abs(u))/(length*.55))*_ease((198.-np.abs(xx+cx))/28.)*_ease((198.-np.abs(yy+cy))/28.)
        fade*=np.clip(.59+.36*blot[s]+.32*grit[s]+.29*tooth[s],0.,1.58)
        rub=_hill(v/6.)*fade
        pix[s][...,2]+=.28*rub
        pix[s][...,0]+=.067*rub
        for k in range(11):
            dv=v+rng.normal(0.,3.8)+rng.normal(0,.018)*u
            w=rng.uniform(.109,.33)
            mark=fade*_hill((u-rng.uniform(-29.,29.))/rng.uniform(14.,58.))
            pix[s][...,0]+=rng.uniform(.125,.36)*mark*_hill(dv/w)
            pix[s][...,1]+=rng.uniform(.26,.78)*mark*_hill((dv-.29)/(.81*w))

    # Film in the countersinks is just slightly greener than the broad
    # turned surfaces. Use the same map, so there is no extra texture tap.
    for (a,b),phase in zip(base.PANES,(-8.8,21.9,9.6,0.)):
        for k in range(8):
            theta=radians(phase+22.5+45.*k)
            cx,cy=1000.*a+56.1*cos(theta),1000.*b+56.1*sin(theta)
            i,j=np.searchsorted(line,(cx-12.,cx+12.))
            m,l=np.searchsorted(line,(cy-12.,cy+12.))
            s=(slice(m,l),slice(i,j))
            r=np.hypot(x[:,i:j]-cx,y[m:l,:]-cy)
            pix[s][...,2]+=_hill((r-2.3)/2.45)*rng.uniform(.5,1.)*np.clip(.91+.23*grit[s]+.25*blot[s],0.,1.)
    _pack(im,pix)
    for mat in bpy.data.materials:
        if not mat.name.startswith('GLASS_') or 'spun face' not in mat.name:
            continue
        nt=mat.node_tree
        bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        mix=bs.inputs['Base Color'].links[0].from_node
        if mix.parent and mix.parent.name=='Gando finish' and mix.type=='MIX_RGB':
            mix.inputs[2].default_value=(.142,.266,.182,1.)
            mix.inputs[0].links[0].from_node.inputs[1].default_value=.59


def _salt():
    """A few crumbs of compound blown from the lee of the cloth.
    Individual short paths in mm. Three brief releases behind the hem.
    """
    rng=np.random.default_rng(7343)
    data=[]
    for f,x,y,count in ((39,35,-73,13),(64,-98,-16,7),(105,53,-65,8)):
        for _ in range(count):
            data.append((f+rng.normal(0,1.65),x+rng.normal(0,12.),y+rng.normal(0,7.),
                         rng.uniform(.08,.28),rng.uniform(1.,3.),rng.uniform(.74,1.36),
                         rng.uniform(-1.6,1.6),rng.uniform(0.,6.28)))
    start,x0,y0,r,up,speed,sway,phase=np.asarray(data).T
    shape=np.array(((1.34,0,0),(0,.93,.17),(-1,0,0),(0,-1,-.03),(.15,.11,.92),(0.,.25,-.86)))
    def path(f):
        t=np.clip(f-start,0.,17.)
        dist=speed*(1.6*t+.54*t*t+.057*t**3)
        x=x0+dist
        y=y0+dist*base.WIND[1]+sway*t+.23*t*np.sin(phase+.45*t)
        z=3.8+t*(up+.32*np.sin(.5*t+phase))+.061*t*t
        radius=r*_ease(t/1.65)*_ease((17.-t)/4.)
        p=np.stack((x,y,z),axis=1)
        return ((p[:,None,:]+shape*radius[:,None,None])*.001).reshape(-1,3)
    faces=[]
    for j in range(0,6*len(data),6):
        for k in range(4):
            a,b=j+k,j+(k+1)%4
            faces.extend(((a,b,j+4),(b,a,j+5)))
    me=bpy.data.meshes.new('S4_Fines')
    me.from_pydata(path(42).tolist(),[],faces)
    me.update()
    obj=bpy.data.objects.new(me.name,me)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=base.W(base.CLOVER)
    obj.rotation_euler=base.ROT
    mat=bpy.data.materials.new('S4_Chalk')
    mat.use_nodes=True
    bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=(.86,.69,.43,1.)
    bs.inputs['Roughness'].default_value=.63
    me.materials.append(mat)
    for name in ('LOOK_Dust return', 'S4_Hood edge'):
        lamp=bpy.data.objects.get(name)
        if lamp and lamp.light_linking.receiver_collection:
            lamp.light_linking.receiver_collection.objects.link(obj)
    for f in range(31,128):
        key=obj.shape_key_add(name='S4_Slip %03d'%f,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',path(f).astype('f').ravel())
    keys=me.shape_keys
    keys.name='S4_Downwind'
    keys.use_relative=False
    for k,f in ((0,31),(-1,127)):
        keys.eval_time=keys.key_blocks[k].frame
        keys.keyframe_insert('eval_time',frame=f)
    for fc in keys.animation_data.action.fcurves:
        for point in fc.keyframe_points:
            point.interpolation='LINEAR'


def apply():
    sc = bpy.context.scene
    _move(sc.camera)
    _cotton_and_hand()
    _clear_panes()
    _apron_light()
    _paint()
    _dawn(sc)
    _salt()
    # Keep the cap and farm time budget. look.py already has the lens stack.
    cap = sc.cycles.samples
    filmlook.quality(sc, 'close', threshold=.030)
    sc.cycles.samples = cap
    # At this magnification a half-frame shutter loses the returning hem.
    filmlook.motion_blur(sc, shutter=.24)
    sc.frame_set(sc.frame_current)
