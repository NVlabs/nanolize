"""Two small movements around the AIR GND switch, July 1969.

Profiles and path samples are in millimetres. Blender coordinates, sockets
and the base.py survey are in metres. No external maps, caches or handlers.

Reframe the pull with DRAW, TAKE and _path. STRIP_APERTURE is the position of
the visible bit of a fixed diffuser, in fractions of its width. Tune it after
locking the optics. No lights, no camera edits, no dependencies on other builders.
"""
import bpy
import base
import shared
import math
import random
import numpy as np
from math import pi, tau, sin, cos, radians

SEED = 233853
RIBS = 6
KNURLS = 60
WIRE_RADIUS = 2.18
WIRE_SIDES = 56
WIRE_RINGS = 418
TAPE_STEPS = 180
TAPE_TURNS = 2.38
TAPE_PITCH = 4.92
TAPE_WIDTH = 7.5
TAPE_AT = 72.
TAPE_SECTION = [(-.5,.022),(-.497,.129),(-.49,.184),(-.46,.2),
           (-.375,.195),(-.31,.19),(-.27,.18),(-.238,.18),
           (-.201,.19),(-.165,.19),(-.112,.18),(-.04,.18),
           (.05,.19),(.15,.19),(.28,.18),(.385,.18),
           (.453,.17),(.488,.166),(.498,.135),(.5,.05)]
DRAW = (-13.8, -2.7, 11.3)           # mm at the unseen shoulder
# S3 performance, including the little mechanical recoil before he settles.
TAKE = ((1,0.), (3,0.), (13,1.), (18,.899), (23,.935),
        (30,.923), (38,.925), (87,.925))
# The loop kicks once across the pull, returns, and quickly damps.
TWITCH = ((9,0.),(13,-.87),(17,.51),(22,-.227),(27,.109),(32,-.032),(38,0.))
MATTING = ((53.,5.8,.9), (97.,6.7,1.07), (149.,5.9,1.76))
PRESS_SIDES = 960
FLUTES = 30
RESTS = 4
REST_ORIENTATION = -101.
REST_WEAR = (.128, .267, .111, .078)
STUB_SITE = (-15.72,10.51)
STUB_ANGLE = .939
CINDERS = ((-7.1,16.47,1.83,1.95,-.36), (-9.34,11.34,1.7,1.26,1.1),
           (-4.29,15.81,1.19,1.49,-.63), (-6.91,9.43,1.28,1.13,.57))
ASH_MARK = (-6.79,11.38)
GRAINS = 236
POCKET_GRAINS = 17
DUST = ((-82.,.74,.221),(-80.5,1.45,.123),(-44.2,-.32,.207),(-118.,.85,.154))
POCKETS = ((-96.5,1.45),(-15.,.72))
SEAM_ANGLE = -33.75
BRUISES = ((-54.1,-3.36,1.03,.79,.375), (-132.4,-1.36,.91,.68,.29))
# Azimuth in degrees, distance over rim in mm, angle in radians, size in mm.
GRIPS = ((-118.6,-3.98,.57,9.1), (-45.3,-5.87,-.29,9.3))
HAIRLINES = ((-110.8,-2.55,-.61,3.32),(-77.2,-3.71,.32,4.15),(-23.5,-1.97,-.32,3.43))
# Tiny air seeds trapped during the press. Azimuth, radius, height, size, aspect.
SEEDS = ((-85.7,47.5,37.9,.156,1.45), (-84.56,47.14,37.75,.083,1.55),
         (-73.07,46.25,39.17,.142,1.23),(-50.98,47.77,34.2,.224,1.19),
         (-42.37,48.07,39.74,.129,1.63),(-112.8,46.26,34.97,.205,1.45))
STRIP_POWER = 1.3
STRIP_APERTURE = ((1,.222),(15,.372),(36,.61),(53,.766),
                  (62,.783),(73,.791),(87,.791))
# At the end of the lean the last bit of visible diffuser slips into
# shadow. Power, location and shape of the practical stay constant.
STRIP_COVER = ((1,.5),(43,.5),(53,.534),(66,.795),(77,1.017),(87,1.049))

def mesh(name, verts, faces, mat, center, smooth=True):
    name = 'LIFE_' + name
    me = bpy.data.meshes.new(name)
    me.from_pydata((np.asarray(verts).reshape(-1,3)*.001).tolist(), [], faces)
    me.update()
    me.materials.append(mat)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=np.bool_))
    ob = bpy.data.objects.new(name, me)
    ob.location = center
    bpy.data.collections['LIFE'].objects.link(ob)
    return ob

def loft(name, rings, mat, center, ribbon=False):
    # Start under the part. Increasing azimuth, then up the outside and in.
    rows, n, _ = rings.shape
    j = np.arange(n*(rows-1))
    k = np.where(j%n==n-1, j-n+1, j+1)
    faces = np.stack((j,k,k+n,j+n),axis=1).tolist()
    if ribbon:
        # Follow the torn edge right around the wire. One flat ngon across
        # the whole end would cut through the folds of the outer ply.
        end=n*(rows-1)
        for i in range(n//2):
            q=list(dict.fromkeys(((i-1)%n,i,n-i-2,n-i-1)))
            faces.extend((q[::-1],[end+j for j in q]))
    else:
        faces += [list(reversed(range(n))), list(range(n*(rows-1),n*rows))]
    return mesh(name, rings, faces, mat, center)

def lathe(name, profile, mat, center, n=80, relief=None):
    theta = np.arange(n)[None,:]*tau/n
    r,z = np.array(profile).T[:,:,None]
    if relief is not None:
        r,z = relief(r,z,theta)
    return loft(name, np.stack(np.broadcast_arrays(r*np.cos(theta),r*np.sin(theta),z),axis=-1), mat, center)

def color(name, tint, rough=.4, metal=0., scale=0., bump=0., rest=False):
    m = bpy.data.materials.new('LIFE_'+name)
    m.use_nodes = True
    m.diffuse_color = shared._rgba(tint)
    m.roughness = rough
    m.metallic = metal
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if scale:
        if rest:
            co = nt.nodes.new('ShaderNodeAttribute')
            co.attribute_name='LIFE_Rest'
        else:
            co = nt.nodes.new('ShaderNodeTexCoord')
        co.location=(-960,20)
        grime = nt.nodes.new('ShaderNodeTexNoise')
        grime.name='LIFE_Wear'
        grime.location=(-760,20)
        grime.inputs['Scale'].default_value = scale
        grime.inputs['Detail'].default_value = 3.
        nt.links.new(co.outputs['Vector' if rest else 'Object'],grime.inputs['Vector'])
        wear = nt.nodes.new('ShaderNodeMapRange')
        wear.location=(-340,70)
        wear.inputs[1].default_value = .24
        wear.inputs[2].default_value = .76
        wear.inputs[3].default_value = max(.01,rough-.12)
        wear.inputs[4].default_value = rough+.12
        nt.links.new(grime.outputs[0],wear.inputs[0])
        nt.links.new(wear.outputs[0],p.inputs['Roughness'])
        if bump:
            b = nt.nodes.new('ShaderNodeBump')
            b.location=(-350,-240)
            b.inputs['Distance'].default_value = bump*.001
            b.inputs['Strength'].default_value = .5
            nt.links.new(grime.outputs[0],b.inputs['Height'])
            nt.links.new(b.outputs[0],p.inputs['Normal'])
    return m

def _collar_metal():
    band=color('Dulled_plating','958570',.39,.9,260.,.033)
    nt=band.node_tree
    age=nt.nodes.new('ShaderNodeValToRGB')
    age.location=(-491,434)
    ramp=age.color_ramp
    ramp.elements[0].position=.288
    ramp.elements[0].color=shared._rgba('BAAE99')
    ramp.elements[1].position=.681
    ramp.elements[1].color=shared._rgba('55544D')
    ramp.elements.new(.56).color=shared._rgba('99856F')
    nt.links.new(nt.nodes['LIFE_Wear'].outputs[0],age.inputs[0])
    nt.links.new(age.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])
    return band

def plug():
    pin = color('Worn_nickel',shared.DURAL,.26,.94,660,.009)
    barrel = color('Black_phenolic',shared.CARBON,.29,0.,280,.016)
    boot = color('Chalked_neoprene','302E2C',.46,0.,930,.031)
    band = _collar_metal()
    center = base.cue(*base.JACK)
    height = (base.LEAD[0][2]-base.JACK[2])*1000.
    lathe('Shoulder',[(3.1,0),(4.92,0),(5.08,.17),(5.08,1.93),(4.91,2.13),(4.31,2.31)],pin,center)
    lathe('Barrel',[(4.5,2.06),(6.26,2.06),(6.61,2.19),(6.79,2.47),(6.79,3.3),(6.55,3.51),
                     (6.55,9.6),(6.76,9.83),(6.75,10.13),(6.66,10.32),(6.55,10.36),
                     (6.52,14.7),(6.32,15.58),(5.77,16.51),(4.84,17.08),(4.41,17.16)],barrel,center)
    def knurl(r,z,t):
        facets = np.abs(np.cos(t*KNURLS*.5))
        return r + .29*facets*((z>=4.1)&(z<=9.1)), z
    lathe('Collar',[(6.46,3.58),(6.78,3.58),(7.02,3.84),(7.05,4.1),(7.05,9.1),(7.,9.34),
                    (6.72,9.53),(6.46,9.53)],band,center,KNURLS*4,knurl)
    # The narrow flexible throat is locked, even at maximum draw.
    lathe('Gaiter',[(3.87,16.8),(4.59,16.87),(4.66,17.3),(4.58,18.14),(4.09,18.54),
                    (3.53,18.8),(2.69,height-.56),(2.51,height-.08),(2.28,height)],boot,center)
    for i in range(RIBS):
        z = 19.+(height-20.55)*i/(RIBS-1)
        r = 4.46-.244*i
        def chip(rad,v,t):
            if i in (1,4):
                loss = np.exp(-((np.sin((t+1.+i*.14)/2)/.109)**2+((v-z-.94)/.45)**2))
                rad = rad - .46*loss
            return rad,v
        lathe('Rib_%02d'%(1+i),[(r-1,z),(r-.22,z),(r-.05,z+.08),(r,z+.21),
                                 (r-.04,z+1.07),(r-.12,z+1.24),(r-.34,z+1.33),(r-1,z+1.33)],
              boot,center,72,chip)

def _spline(ctrl):
    # Uniform cubic B-spline. Extra points at each end give a clamped span.
    p = np.concatenate(([ctrl[0]]*2,ctrl,[ctrl[-1]]*2))
    t = np.arange(56)[:,None]/56.
    b = np.hstack(((1-t)**3, 4-6*t*t+3*t**3,1+3*t+3*t*t-3*t**3,t**3))/6.
    q = np.stack([p[i:i+4] for i in range(len(p)-3)])
    pts = np.vstack(((b@q).reshape(-1,3),ctrl[-1]))
    s = np.r_[0.,np.linalg.norm(np.diff(pts,axis=0),axis=1).cumsum()]
    return pts,s

def _path(draw, pull, flutter=0.):
    A,B,C,D,E,F,G = np.array(base.LEAD)*1000
    # Cord has taken a set where it bends away from its rubber sleeve.
    pts,s = _spline(np.array([A-[0,0,.25], A+[0,0,6], A+[4,4,11], A+[13,12,10],
             B+[0.,3.5,11.7+1.5*draw], C+[-1.,5.,2.+4.15*draw],
             D+[3.-pull*.8,0.,-6.+2.64*draw], E+[4.-pull,-1.5,0.],
             F+[-pull*.8,0.,6.*draw], G+np.array(DRAW)*draw]))

    # Memory of the cable clip, the rigid taped section, and the old coil.
    # Put the bends on the elastic length, never at the curve's control
    # points. Each relaxes a little under strain. Then remeasure the path.
    for c,w,delta in ((53.,5.85,(.22,-.44,.62)),(83.6,6.92,(-.1,.51,-.96)),
                      (106.1,9.72,(.38,.48,.95)),(151.,9.6,(1.18,-.84,.28))):
        pts += (1.-.23*draw)*np.exp(-((s-c)/w)**2)[:,None]*delta
    if flutter:
        # A soft secondary wave across the loop, small enough to die away
        # just after the mechanical contact. Both ends are exactly fixed.
        delta = np.exp(-((s-122.)/24.)**2)[:,None]*[.16,-1.27,-.34]
        delta += np.exp(-((s-165.)/27.)**2)[:,None]*[-.52,.74,.43]
        delta[:8]=delta[-8:]=0.
        pts += flutter*delta
    return pts,np.r_[0.,np.linalg.norm(np.diff(pts,axis=0),axis=1).cumsum()]

def _stations(draw, length, flutter=0.):
    # The pulled end travels 18 mm as the open loop tightens.
    # Solve on arc length, then keep the same material at every station.
    pull = draw*10.
    for _ in range(4):
        _,s = _path(draw,pull,flutter)
        jac = _path(draw,pull+.04,flutter)[1][-1] - s[-1]
        pull -= .04*(s[-1]-length)/jac
    pts,s = _path(draw,pull,flutter)
    u = np.linspace(0., length, WIRE_RINGS)
    return np.array([np.interp(u,s,v) for v in pts.T]).T, u

def _section(pos, u, s, a, extra):
    # Carry oval cross sections along the rubber, with one extrusion ridge.
    tang = np.gradient(pos,axis=0)
    tang /= np.linalg.norm(tang,axis=1,keepdims=True)
    ax = np.cross(tang,[.15,1,0])
    ax /= np.linalg.norm(ax,axis=1,keepdims=True)
    ay = np.cross(tang,ax)
    def sample(v):
        return np.stack([np.interp(s,u,component) for component in v.T],axis=-1)
    phi = a + .006*s + .12*np.sin(.042*s)
    r = WIRE_RADIUS*(1.+.014*np.sin(2*phi)+.006*np.cos(.17*s))
    r += (.032+.009*np.cos(s*.85))*np.cos(phi-.674)**146
    # Set at the old clamp, and slight gathering under the repair.
    r -= .091*np.exp(-((s-51.8+1.54*np.cos(a))/1.36)**2)
    r -= .089*np.exp(-((s-TAPE_AT)/9.48)**6)
    r += .017*np.sin(s*.99+2*a)+.012*np.cos(s*2.+6.*a)
    # Two compressed bites of a few tenths of a millimetre at an old clip.
    for arc,offset in ((97.5,1.62),(99.15,1.58)):
        r-=.163*np.exp(-((s-arc-.71*np.sin(2.*a+.72))/.69)**2
                       - (np.sin((a-offset)/2.)/.49)**2)
    r-=.112*np.exp(-((s-147.5+1.8*np.cos(a))/.92)**2-(np.sin((a-2.29)/2.)/.42)**2)
    return sample(pos) + (sample(ax)*np.cos(a)[...,None]+sample(ay)*np.sin(a)[...,None])*(r+extra)[...,None]

def _rings(pos,u):
    a = np.arange(WIRE_SIDES)[None,:]*tau/WIRE_SIDES
    return _section(pos,u,u[:,None],a,0.)

def _wrap(path,u):
    # One piece of overlapping tape, laid on the diagonal. Its edge is
    # embedded against the jacket. On the last turn the overlap rides up
    # onto the first ply and one torn corner is just starting to lift.
    t = np.linspace(0.,1.,TAPE_STEPS)[:,None]
    top=TAPE_SECTION
    back = [(w,-.033) for w,b in reversed(top[1:-1])]
    v,b = np.array(top+back).T
    turns=(t-1.)*TAPE_TURNS
    torn=.54*v+.188*np.sin(18*v+.42)+.063*np.cos(32*v)+.097*np.cos(54*v)
    a = -.29+turns*tau+torn*np.exp(-((t-1.)/.05)**2)
    s = TAPE_AT + TAPE_PITCH*(turns+.5*TAPE_TURNS) + TAPE_WIDTH*v
    s += .238*np.sin(a-.36)+.103*np.sin(7*a+.3)+.042*np.cos(14*a)
    # Measure from the previous turn with the ragged end accounted for.
    # Lift the facing ply over it, including the adhesive at the join.
    prev=v+(TAPE_PITCH/TAPE_WIDTH)*(1.-(a+.29-turns*tau)/tau)
    under=np.clip((t*TAPE_TURNS-.932)/.059,0.,1.)*np.clip((.649-prev)/.117,0.,1.)
    def wrinkle(x):
        return .039*np.sin(a*3.+25.*x)+.024*np.sin(a*8.-x)+.026*np.cos(4*a+38.*x)
    corner=1.18*np.exp(-((v-.31)/.247)**2)*np.clip(1.-(1.-t)/.085,0.,1.)**2
    corner+=.321*np.exp(-((v+.08)/.158)**2)*np.clip(1.-(1.-t)/.04,0.,1.)**2
    raised=under*(.286+wrinkle(prev))
    offset=b+raised+wrinkle(v)*(1.-.83*under)+corner
    return _section(path,u,s,a,offset)[:,::-1,:]

def _threads(data):
    """Broken cotton yarns in the tacky end of the spiral repair.
    Use the two faces of the last ply for attachment and every pose.
    """
    rng=random.Random(SEED+54)
    n=5
    a=tau*np.arange(n)/n
    rows=11
    u=np.linspace(0.,1.,rows)[:,None]
    thread_sets=[[] for frame in data]
    faces=[]
    def unit(v):
        return v/np.linalg.norm(v)
    for k in range(19):
        j=rng.choice([4,6,9,10,12,13,13,14,14,15,15,15,16,16,17])
        across=rng.uniform(.07,.96)
        reach=rng.uniform(.39,1.4) if k<16 else rng.uniform(1.43,2.62)
        width=rng.uniform(.029,.083)
        slant=rng.uniform(-.26,.55)
        flex=rng.uniform(-.19,.35)
        freq=rng.uniform(.63,1.69)
        phase=rng.uniform(0.,tau)
        if k==17:
            j,across,width=14,.63,.058
        if k==18:
            j,across,width=13,.24,.048
        s=reach*u
        rr=width*(1.-.72*u**4)
        h=flex*s+.118*np.sin(s*freq*pi+phase)*u
        w=slant*s-.103*np.sin(s*freq*pi+.24)*u
        if k==17:
            # One broken strand lifts and curls back onto the sticky edge.
            s=.52*np.sin(3.3*u)+.35*u
            h+=.72*np.sin(2.8*u)
            w+=.54*u
        if k==18:
            s=.64*s
            h+=.44*np.sin(3.8*u)
            w-=.51*u
        # Transport each strand's cross section around its own curl.
        line=np.column_stack((w,h,s-.041))
        directions=np.gradient(line,axis=0)
        directions/=np.linalg.norm(directions,axis=1)[:,None]
        dx=np.array([1.,0.,0.])
        axes=[]
        for d in directions:
            dx=unit(dx-d*dx.dot(d))
            axes.append(dx)
        strip=np.asarray(axes)
        verts=(line[:,None,:]+strip[:,None,:]*(rr*np.cos(a))[:,:,None]+
               np.cross(directions,strip)[:,None,:]*(rr*np.sin(a))[:,:,None])
        for variant,pose in zip(thread_sets,data):
            # After loft reversal, visible face is the second half.
            lo=pose[-1,j-1]*(1.-across)+pose[-1,j]*across
            hi=pose[-1,-1-j]*(1.-across)+pose[-1,-2-j]*across
            prev=pose[-2,-1-j]*(1.-across)+pose[-2,-2-j]*across
            norm=unit(hi-lo)
            tangent=unit(hi-prev)
            side=unit(np.cross(norm,tangent))
            tangent=unit(np.cross(side,norm))
            variant.append((lo+hi)/2.+verts@np.stack((side,norm,tangent)))
        start=k*n*rows
        for i in range((rows-1)*n):
            v=start+i
            p=v+1 if (i+1)%n else v-n+1
            faces.append((v,p,p+n,v+n))
        faces.append(list(reversed(range(start,start+n))))
        faces.append(list(range(start+(rows-1)*n,start+rows*n)))
    arrays=[np.array(curls) for curls in thread_sets]
    lint=color('Seized_fibres','918174',.83)
    ob=mesh('Cord_Fray',arrays[0],faces,lint,base.cue())
    _take(ob,arrays)

def _take(ob, data):
    # Couple the repair to the same motion. A second shape corrects the
    # tiny shortening caused by interpolating the chord of a curved path.
    ob.shape_key_add(name='Rest')
    full = ob.shape_key_add(name='Draw', from_mix=False)
    flex = ob.shape_key_add(name='Bend', from_mix=False)
    keys = ob.data.shape_keys
    keys.name=ob.name+'_Shape'
    full.data.foreach_set('co',(data[2]*.001).astype(np.float32).ravel())
    correction = data[1] - .5*(data[2]-data[0])
    flex.data.foreach_set('co',(correction*.001).astype(np.float32).ravel())
    for f,x in TAKE:
        full.value=x
        full.keyframe_insert('value',frame=base.insert_frame(f))
    act=keys.animation_data.action
    act.name=ob.name+'_Listen'
    fc=act.fcurves[0]
    for k in fc.keyframe_points:
        k.interpolation='BEZIER'
        k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
    fc.update()
    for f in range(TAKE[0][0],TAKE[-2][0]+1):
        frame=base.insert_frame(f)
        v=fc.evaluate(frame)
        flex.value=4.*v*(1.-v)
        flex.keyframe_insert('value',frame=frame)

    # Signed shape pair sampled about the loaded state. Keep the quadratic
    # term too, so the slack in the bend provides the length for the recoil.
    shake = ob.shape_key_add(name='Tremor',from_mix=False)
    curl = ob.shape_key_add(name='Tremor bend',from_mix=False)
    shake.slider_min=-1.
    shake_pos = data[0]+.5*(data[5]-data[3])
    curl_pos = data[0]+.5*(data[3]+data[5])-data[4]
    shake.data.foreach_set('co',(shake_pos*.001).astype(np.float32).ravel())
    curl.data.foreach_set('co',(curl_pos*.001).astype(np.float32).ravel())
    for f,v in TWITCH:
        shake.value=v
        shake.keyframe_insert('value',frame=base.insert_frame(f))
    wf=act.fcurves.find(shake.path_from_id('value'))
    for k in wf.keyframe_points:
        k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
        k.interpolation='BEZIER'
    wf.update()
    for f in range(TWITCH[0][0],TWITCH[-1][0]+1):
        frame=base.insert_frame(f)
        curl.value=wf.evaluate(frame)**2
        curl.keyframe_insert('value',frame=frame)

def _attr(me,name,values):
    vec=values.ndim==2
    a=me.attributes.new('LIFE_'+name,'FLOAT_VECTOR' if vec else 'FLOAT','POINT')
    a.data.foreach_set('vector' if vec else 'value',values.astype(np.float32).ravel())

def _tape():
    # Lampblack friction tape. Dirt collects in the adhesive on the edge.
    m=color('Friction_tape','42413B',.528,0.,1390.,.136,rest=True)
    nt=m.node_tree
    p=nt.nodes['Principled BSDF']
    tex=nt.nodes['LIFE_Wear']
    fibers=nt.nodes.new('ShaderNodeAttribute')
    fibers.attribute_name='LIFE_Tape_edge'
    fibers.location=(-860,399)
    dark=nt.nodes.new('ShaderNodeMath')
    dark.location=(-583,446)
    dark.operation='MULTIPLY_ADD'
    dark.inputs[1].default_value=2.58
    dark.inputs[2].default_value=-.56
    dark.use_clamp=True
    nt.links.new(tex.outputs[0],dark.inputs[0])
    edge=nt.nodes.new('ShaderNodeMath')
    edge.location=(-402,485)
    edge.operation='MULTIPLY'
    nt.links.new(dark.outputs[0],edge.inputs[0])
    nt.links.new(fibers.outputs['Fac'],edge.inputs[1])
    ink=nt.nodes.new('ShaderNodeMixRGB')
    ink.location=(-204,528)
    ink.inputs[1].default_value=shared._rgba('49443F')
    ink.inputs[2].default_value=shared._rgba('A69378')
    nt.links.new(edge.outputs[0],ink.inputs[0])
    # Very shallow canvas grain remaining under the sealing compound.
    # Both directions are anchored to the unwound strip, across the tear.
    node=_new_node(nt)
    phase=node('Attribute',-1698,-833)
    phase.attribute_name='LIFE_Grain'
    th=node('VectorMath',-1073,-532)
    th.operation='SINE'
    link=nt.links.new
    slub=node('VectorMath',-1338,-610)
    slub.operation='MULTIPLY_ADD'
    link(tex.outputs['Color'],slub.inputs[0])
    slub.inputs[1].default_value=(4.63,3.9,0.)
    link(phase.outputs['Vector'],slub.inputs[2])
    link(slub.outputs['Vector'],th.inputs[0])
    ridge=node('VectorMath',-894,-519)
    ridge.operation='DOT_PRODUCT'
    ridge.inputs[1].default_value=(.181,.122,0.)
    link(th.outputs['Vector'],ridge.inputs[0])
    weave=node('Math',-692,-554)
    weave.operation='MULTIPLY_ADD'
    link(tex.outputs[0],weave.inputs[0])
    weave.inputs[1].default_value=.84
    link(ridge.outputs['Value'],weave.inputs[2])
    tint=node('Math',-405,-562)
    tint.operation='ADD'
    tint.inputs[1].default_value=.66
    link(weave.outputs[0],tint.inputs[0])
    tooth=node('VectorMath',-148,-501)
    tooth.operation='SCALE'
    link(ink.outputs[0],tooth.inputs[0])
    link(tint.outputs[0],tooth.inputs['Scale'])
    link(tooth.outputs[0],p.inputs['Base Color'])
    b=node('Bump',68,-410)
    b.inputs['Strength'].default_value=.52
    b.inputs['Distance'].default_value=.000028
    link(weave.outputs[0],b.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    link(b.outputs[0],p.inputs['Normal'])
    return m

def _new_node(nt):
    def node(typ,x,y):
        n=nt.nodes.new('ShaderNode'+typ)
        n.location=x,y
        return n
    return node

def _rubber():
    # All mottling is embedded in the unstrained jacket coordinates. The
    # carbon-filled rubber is polished along its length, grey at old bends.
    m=color('Buffed_black_jacket','222123',.32)
    nt=m.node_tree
    p=nt.nodes['Principled BSDF']
    node=_new_node(nt)
    link=nt.links.new
    old=node('Attribute',-1170,400)
    old.attribute_name='LIFE_Dry'
    co=node('Attribute',-1170,90)
    co.attribute_name='LIFE_Rest'
    col=node('MixRGB',-315,475)
    col.inputs[1].default_value=shared._rgba('262528')
    col.inputs[2].default_value=shared._rgba('635F57')
    # Powder in the fine cracks follows the rubber, broken at two scales.
    abrasion=node('TexNoise',-888,716)
    abrasion.inputs['Scale'].default_value=1197.
    abrasion.inputs['Detail'].default_value=3.4
    # Light fretting leaves fine streaks along the jacket as it slides
    # in the clip. Keep their axis tied to material length throughout.
    drag=node('VectorMath',-1136,865)
    drag.operation='MULTIPLY'
    drag.inputs[1].default_value=(.38,1.82,1.82)
    link(co.outputs['Vector'],drag.inputs[0])
    link(drag.outputs[0],abrasion.inputs[0])
    fraction=node('MapRange',-662,710)
    for i,val in enumerate((.36,.66,.018,.96)):
        fraction.inputs[i+1].default_value=val
    link(abrasion.outputs[0],fraction.inputs[0])
    patches=node('Math',-485,524)
    patches.operation='MULTIPLY'
    link(fraction.outputs[0],patches.inputs[0])
    link(old.outputs['Fac'],patches.inputs[1])
    link(patches.outputs[0],col.inputs[0])
    link(col.outputs[0],p.inputs['Base Color'])
    gloss=node('TexNoise',-895,160)
    gloss.inputs['Scale'].default_value=516.
    gloss.inputs['Detail'].default_value=2.35
    link(co.outputs['Vector'],gloss.inputs[0])
    basegloss=node('Math',-635,240)
    basegloss.operation='MULTIPLY_ADD'
    link(gloss.outputs[0],basegloss.inputs[0])
    basegloss.inputs[1].default_value=.414
    basegloss.inputs[2].default_value=.087
    dry=node('Math',-327,220)
    dry.operation='MULTIPLY_ADD'
    link(old.outputs['Fac'],dry.inputs[0])
    dry.inputs[1].default_value=.186
    link(basegloss.outputs[0],dry.inputs[2])
    # The belly of the loop rubs on the desk. Soften the isolated
    # image of the lamp in it, keeping the polish along the sides.
    scuff=node('Attribute',-604,-17)
    scuff.attribute_name='LIFE_Heel'
    rolloff=node('Math',-167,208)
    rolloff.operation='ADD'
    link(scuff.outputs['Fac'],rolloff.inputs[0])
    link(dry.outputs[0],rolloff.inputs[1])
    link(rolloff.outputs[0],p.inputs['Roughness'])
    stretch=node('VectorMath',-921,-251)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(.41,1.34,1.34)
    link(co.outputs['Vector'],stretch.inputs[0])
    tooth=node('TexNoise',-645,-202)
    tooth.inputs['Scale'].default_value=2610.
    tooth.inputs['Detail'].default_value=2.
    link(stretch.outputs[0],tooth.inputs[0])
    b=node('Bump',-316,-170)
    b.inputs['Strength'].default_value=.54
    b.inputs['Distance'].default_value=.000067
    link(tooth.outputs[0],b.inputs['Height'])
    link(b.outputs[0],p.inputs['Normal'])
    return m

def cord():
    length = _path(0.,0.)[1][-1]
    stations=[_stations(d,length) for d in (0.,.5,1.)]
    stations.extend(_stations(.942,length,q) for q in (-1.,0.,1.))
    data = [_rings(*v) for v in stations]
    ob = loft('Cord_Headset',data[0],_rubber(),base.cue())
    u,a=np.meshgrid(np.linspace(0.,length,WIRE_RINGS),np.arange(WIRE_SIDES)*tau/WIRE_SIDES,indexing='ij')
    s,a=u.ravel(),a.ravel()
    dry = np.zeros_like(s)
    for c,w,az in MATTING:
        d = s - c - .21*w*np.sin(2*a+s*.085)
        side = np.sin(.5*(a-az+.17*np.sin(d*1.28)))
        dry += np.exp(-(d/w)**2-(side/.69)**2)*(.55+.147*np.sin(4.*a+.24*d)+.063*np.cos(11.*a+.82*d))
    # A broken grey trace of fretting where a clip once pinched the line.
    for c,w,az in ((52.,.76,.58),(97.9,1.2,.93),(145.7,.68,1.91),
                   (149.,.98,2.61),(150.1,.72,1.87)):
        d=s-c+1.18*np.sin(2.*a+.42*c)
        dry+=.53*np.exp(-(d/w)**2-(np.sin((a-az)/2.)/.35)**2)
    # Short matted crescent on the outside of the sag and tiny scuffs at
    # the contact point of an old cable clip.
    dry+=.61*np.exp(-((s-103.7+1.62*np.cos(a+.5))/.94)**2)*np.clip(np.cos(a-.2),0.,1.)
    dry+=.29*np.exp(-((s-51.7+1.66*np.cos(a))/1.25)**2)
    _attr(ob.data,'Dry',np.clip(dry,0.,1.))
    _attr(ob.data,'Heel',.119*np.exp(-((s-128.3+1.36*np.sin(a))/12.55)**2))
    _attr(ob.data,'Rest',np.column_stack((s,WIRE_RADIUS*np.cos(a),WIRE_RADIUS*np.sin(a)))*.001)
    _take(ob,data)
    data = [_wrap(*v) for v in stations]
    tape = _tape()
    ob = loft('Cord_Repair',data[0],tape,base.cue(),ribbon=True)
    a,v=np.meshgrid(np.linspace(0.,1.,TAPE_STEPS),np.arange(data[0].shape[1]),indexing='ij')
    half=data[0].shape[1]//2
    i=(data[0].shape[1]-1-v)%half
    v=np.minimum(i,half-i)
    edge=np.maximum(np.clip((4.21-v)/3.81,0.,1.),np.clip((a-.973)*46.,0.,1.))
    _attr(ob.data,'Tape_edge',np.clip(edge.ravel(),0.,1.))
    w=np.array([x for x,_ in TAPE_SECTION])
    width=np.r_[w,w[-2:0:-1]][::-1]*TAPE_WIDTH
    across=width+.035*np.sin(62.*a+.71*width)
    unwound=a*TAPE_TURNS*math.hypot(TAPE_PITCH,tau*(WIRE_RADIUS+.16))
    along=unwound+.293*width+.057*np.sin(17.*a+1.41*width)
    _attr(ob.data,'Grain',np.stack((along*tau/.366,across*tau/.327,
                                    np.zeros_like(along)),axis=-1).reshape(-1,3))
    _attr(ob.data,'Rest',data[0].reshape(-1,3)*.001)
    _take(ob,data)
    _threads(data)

def glass():
    """Pressed, faintly smoke-coloured soda lime. The wear coordinates are
    interpolated on the actual section so they follow over the rounded lip."""
    m=bpy.data.materials.new('LIFE_Smoked_glass')
    m.use_nodes=True
    m.diffuse_color=shared._rgba('C5C1AF')
    nt=m.node_tree
    nt.nodes.clear()
    node=_new_node(nt)
    link=nt.links.new
    def op(code,x,y,*args,clamp=False):
        n=node('Math',x,y)
        n.operation=code
        n.use_clamp=clamp
        for i,val in enumerate(args):
            if isinstance(val,(int,float)):
                n.inputs[i].default_value=val
            else:
                link(val,n.inputs[i])
        return n.outputs[0]
    def attr(name,y):
        a=node('Attribute',-2450,y)
        a.attribute_name='LIFE_'+name
        sep=node('SeparateXYZ',-2250,y)
        link(a.outputs['Vector'],sep.inputs[0])
        return sep.outputs

    co=node('TexCoord',-2450,-40)
    tooth=node('TexNoise',-2240,-38)
    tooth.inputs['Scale'].default_value=925.
    tooth.inputs['Detail'].default_value=2.1
    link(co.outputs['Object'],tooth.inputs[0])
    pore=tooth.outputs[0]
    phase,pressure,satin=attr('Grip',465)
    dist,weight,frost=attr('Marks',-535)
    tar,grit,scour=attr('Residue',-967)
    # Broken wisps of a print, visible by the change in gloss.
    wave=op('MULTIPLY_ADD',-2020,490,pore,2.1,phase)
    wave=op('SINE',-1840,520,wave)
    ridges=op('MULTIPLY_ADD',-1650,520,wave,.43,.52,clamp=True)
    film=op('MULTIPLY_ADD',-2010,133,pore,2.79,-.84,clamp=True)
    oil=op('MULTIPLY',-1460,490,ridges,pressure)
    oil=op('MULTIPLY',-1250,463,oil,film)
    cut=op('ABSOLUTE',-2010,-500,dist)
    cut=op('MULTIPLY_ADD',-1810,-490,cut,-5.74,1.,clamp=True)
    cut=op('MULTIPLY',-1620,-535,cut,weight)
    frost=op('ADD',-1430,-440,frost,cut)
    tooth_rough=op('MULTIPLY_ADD',-1590,75,pore,.067,satin)
    prints=op('MULTIPLY_ADD',-1050,268,oil,.094,tooth_rough)
    rough=op('MULTIPLY_ADD',-865,212,frost,.23,prints,clamp=True)
    # Dull scouring on the outer shoulder and heel. Browned film in
    # the two used grooves. Split both with the pressure of the grain.
    deposits=op('MULTIPLY_ADD',-1810,-872,film,grit,scour)
    chalk=op('MULTIPLY_ADD',-1180,-504,frost,.389,deposits)
    haze=op('MULTIPLY_ADD',-963,-413,oil,.046,chalk,clamp=True)
    g=node('BsdfGlass',-575,218)
    g.distribution='GGX'
    link(rough,g.inputs['Roughness'])
    g.inputs['IOR'].default_value=1.521
    dust=node('BsdfDiffuse',-570,-40)
    stain=node('MixRGB',-843,-662)
    stain.inputs[1].default_value=shared._rgba('D4D1C6')
    stain.inputs[2].default_value=shared._rgba('79432A')
    link(tar,stain.inputs[0])
    link(stain.outputs[0],dust.inputs[0])
    surface=node('MixShader',-340,90)
    link(haze,surface.inputs[0])
    link(g.outputs[0],surface.inputs[1])
    link(dust.outputs[0],surface.inputs[2])
    # No glossy caustic paths onto the desktop. Keep true reflection,
    # refraction and internal reflections on the image-forming rays.
    # Apply the absorption once per internal ray segment at its end.
    # Surface reflections stay neutral. Thick parts of the casting and
    # multiply reflected edges pick up the colour of the glass.
    rays=node('LightPath',-1970,1120)
    geom=node('NewGeometry',-1985,1475)
    airless=op('MULTIPLY',-1725,1010,rays.outputs['Ray Length'],geom.outputs['Backfacing'])
    cm=op('MULTIPLY',-1525,1110,airless,100.)
    absorption=node('VectorMath',-1260,1000)
    absorption.operation='POWER'
    absorption.inputs[0].default_value=(.761,.728,.625)
    link(cm,absorption.inputs[1])
    link(absorption.outputs[0],g.inputs['Color'])
    block=op('MAXIMUM',-368,562,rays.outputs['Is Shadow Ray'],rays.outputs['Diffuse Depth'],clamp=True)
    through=node('BsdfTransparent',-295,-135)
    through.inputs['Color'].default_value=shared._rgba('E2DDD6')
    mix=node('MixShader',-55,150)
    link(block,mix.inputs[0])
    link(surface.outputs[0],mix.inputs[1])
    link(through.outputs[0],mix.inputs[2])
    link(mix.outputs[0],node('OutputMaterial',170,145).inputs[0])
    return m

def _press(r,z,a):
    # The scallop is pressed through the entire top section. The floor
    # of the scallop inclines towards the well, with a rolled shoulder.
    groove = np.abs(np.sin((a-radians(REST_ORIENTATION))*RESTS/2))*45./(RESTS/2)
    slot = np.exp(-(.197*groove)**2.7)
    roll = np.clip((z-23.)/16.,0.,1.)
    roll = roll*roll*(3.-2.*roll)
    fa = .5+.5*np.cos(a*FLUTES+.65+.151*np.cos(7*a)+.09*np.sin(z*.32))
    flute = fa**1.03*np.sin(pi*np.clip((z-3.)/29.,0.,1.))**1.77
    edge = np.clip((r-40.)/5.,0.,1.)
    # One faint mould split under the lip, and small waves from the press.
    part = np.exp(-((np.sin(a-radians(SEAM_ANGLE))+.0011*np.sin(.39*z))*211.)**2)
    split = part*np.sin(np.clip((z-2.)/38.4,0.,1.)*pi)**.38
    wavy = np.sin(4*a+.067*z)+.42*np.cos(13*a+.41*z)+.161*np.sin(27*a-.79*z)
    wall = np.clip((z-3.)/4.,0.,1.)
    body = np.clip((34.-z)/9.,0.,1.)
    rad = r + edge*(.192*split-.936*flute) + wall*(.035+.054*body)*wavy
    h = z-(4.81+.086*(45.-r))*slot*roll+roll*(.068*np.sin(a*5)+.033*np.sin(a*13)+.009*np.sin(27.*a))
    return rad,h

def _section_uv(profile,a):
    s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(profile,axis=0),axis=1))]
    s-=s[profile[:,1].argmax()]
    return np.broadcast_arrays(s[:,None],a)

def _delta(a,deg):
    return 49.*np.arctan2(np.sin(a-radians(deg)),np.cos(a-radians(deg)))

def _tool_marks(ob,s,a,bruise):
    # s=0 at the crown, negative towards the photographer on the near side.
    # Outer edge is thumb-polished in places, dullest around the foot.
    satin=.032+.006*np.cos(11*a+.7*s)+.013*np.sin(5*a-.12*s)
    # Fine abrasive haze accumulates on the high rolled shoulder.
    rub = .121+.036*np.cos(3.*a+4.12)+.007*np.sin(a*13.)
    scuffs = (.5+.5*np.cos(3.*a+3.93+.125*np.sin(4.*a)))**4
    rub += scuffs*(.056+.016*np.sin(17.*a+.2*s))
    band = (s+4.11+.15*np.cos(6.*a)+.08*np.sin(23.*a))/1.71
    satin+=rub*np.exp(-band*band)+.068*np.clip((abs(s)-6.)/9.,0.,1.)
    # Repeated tapping leaves a soft surface in each trough. The wear
    # stops before the crown on either side, which remains fire polished.
    spent=np.sin((a-radians(REST_ORIENTATION))*RESTS/2)*45./(RESTS/2)
    slot=np.rint((a-radians(REST_ORIENTATION))*RESTS/tau).astype(int)%RESTS
    wear=np.asarray(REST_WEAR)[slot]
    satin+=wear*np.exp(-(spent/6.13)**4-(s/7.8)**4)
    satin+=.071*np.exp(-((s-23.5)/7.4)**2)
    # Polished where a thumb runs outside, hazy in the basin from
    # rinsing and tapping out the last fragments. Keep a clear inner
    # bevel on the near lip to pass the narrow moving reflection.
    heel=np.exp(-((s-35.3+.57*np.sin(6.*a))/5.86)**2)
    satin+=heel*(.156+.032*np.cos(9.*a+.36*s))
    # Ash ground into the curved bottom leaves a broad, dull arc when
    # wiped out. It breaks the second image of the key light in the heel.
    wipe=np.exp(-(_delta(a,103.)/30.)**4-((s-34.4+.64*np.cos(6.*a))/4.6)**4)
    satin+=wipe*(.217+.034*np.sin(11.*a+.79*s))
    shoulder=np.exp(-((s+.38+.38*np.sin(8.*a))/2.71)**2)
    satin+=shoulder*(.074+.037*np.cos(7.*a+.11*s)+.014*np.sin(21.*a))
    shoulder_ends=1.-np.exp(-(_delta(a,-67.)/51.)**4)
    satin+=.058*np.exp(-((s+1.67)/3.64)**2)*(1.-np.exp(-(_delta(a,-67.)/20.)**2))
    satin+=.126*shoulder_ends*np.exp(-((s-.48)/3.94)**2)
    # Two troughs carry interrupted brown deposits. Mottled patches are
    # strongest at the edge of a stub and along its axis of contact.
    resin=np.zeros_like(a)
    for az,left,right,depth in ((-101.,-1.4,1.9,.78),(-11.,.5,1.34,.61)):
        ds=s-left
        d=_delta(a,az)+.28*np.sin(.91*s)+.11*ds
        load=np.exp(-((d+1.56)/right)**2-(ds/4.72)**4)
        load+=.59*np.exp(-((d-1.25)/1.61)**2-((ds-1.)/3.8)**2)
        resin+=depth*load*(.95+.21*np.sin(1.94*d+.82*ds)+.113*np.cos(3.94*d-1.76*ds))
    satin+=.172*resin
    tar=np.clip(resin*3.4,0.,1.)
    grit=resin+.039*heel+.019*scuffs*shoulder
    seam=np.exp(-(np.sin(a-radians(SEAM_ANGLE))*196.)**2)
    seam*=np.clip((-s-4.)/6.,0.,1.)*np.clip((42.+s)/7.,0.,1.)
    scour=.18*resin+.083*seam
    # Faint irregular, interrupted arcs along the inside floor radius.
    for i in range(17):
        az=40.+i*7.64+14.*sin(i*2.1)
        dx=_delta(a,az)
        ds=s-35.43-3.08*sin(i*3.78)-.14*dx
        mark=np.exp(-(ds/.76)**2-(dx/(4.7+1.6*cos(3.18*i)))**4)
        scour+=mark*(.034+.021*sin(i*2.2))
    _attr(ob.data,'Residue',np.stack((tar,grit,scour),axis=-1).reshape(-1,3))
    phase=np.zeros_like(a)
    pressure=np.zeros_like(a)
    for az,ds,lean,size in GRIPS:
        dx=_delta(a,az)
        dy=s-ds
        q=dx*cos(lean)+dy*sin(lean)
        v=dy*cos(lean)-dx*sin(lean)
        envelope=np.exp(-2.*((q/(size*1.23))**2+(v/(size*.76))**2))
        distance=np.sqrt((q*.87)**2+(v+size*1.37)**2)
        ripple=.079*np.sin(.73*q+.29*v)+.051*np.cos(.97*v-.91*q)
        phase+=np.where(envelope>.0001,(distance+ripple)*(tau/.466),0.)
        # The index print is partly wiped across the side of the bowl.
        pressure+=envelope*(.66+.28*np.sin(.72*q-.43*v)+.18*np.cos(2.4*q+.17*v))
        satin+=envelope*.103
    _attr(ob.data,'Grip',np.stack((phase,pressure,satin),axis=-1).reshape(-1,3))
    dist=np.zeros_like(a)
    wt=np.zeros_like(a)
    for az,ds,tilt,extent in HAIRLINES:
        x=_delta(a,az)
        y=s-ds
        u=x*cos(tilt)+y*sin(tilt)
        v=y*cos(tilt)-x*sin(tilt)+.042*u*u+.038*np.sin(2.27*u)
        mask=(np.abs(u)<extent+2.) & (np.abs(v)<4.)
        dist=np.where(mask,v,dist)
        wt+=mask*np.clip((extent-np.abs(u))*.85,0.,1.)*(.71+.23*np.sin(u*2.97))
    _attr(ob.data,'Marks',np.stack((dist,wt,bruise),axis=-1).reshape(-1,3))


def _seeds(m,center):
    """Elongated pin bubbles in the heavy casting, each a closed inner
    boundary. Normals point into the cavity. No haze or volumes."""
    rings=9
    n=16
    a=np.arange(n)[None,:]*tau/n
    lat=np.linspace(-1.48,1.48,rings)[:,None]
    vs=[]
    fs=[]
    for az,rad,z,size,stretch in SEEDS:
        t=radians(az)
        # Rotate into the tangential direction of flow at the rim.
        x=rad+size*np.cos(lat)*np.cos(a)
        y=stretch*size*np.cos(lat)*np.sin(a)
        h=z+size*np.sin(lat)+.17*y
        points=np.stack((x*cos(t)-y*sin(t), x*sin(t)+y*cos(t), h),axis=-1)
        start=len(vs)
        vs.extend(points.reshape(-1,3))
        for j in range((rings-1)*n):
            p,q=start+j,start+j+1-(n if j%n==n-1 else 0)
            fs.append((p,p+n,q+n,q))
        fs.append(list(range(start,start+n)))
        fs.append(list(reversed(range(start+(rings-1)*n,start+rings*n))))
    ob=mesh('Seeds',vs,fs,m,center)
    ob.cycles.is_caustics_caster=False

def tray():
    x,y,r,h=base.TRAY
    center=base.cue(x,y)
    # Return under the base, level foot, fluted skirt, rolled lip, well.
    profile = [(3,2.4),(27,2.2),(32,2.18),(33.6,2.03),(34.1,1.6),(34.6,.7),(35, .2),(35.5,0),
              (37.9,0),(38.6,.27),(39.,.65),(39.5,1.6),(40.,2.2),(42.,2.74),
              (43.5,3.4),(44.5,4.25),(45.14,5.5),(45.5,7.3),(45.7,9.4),(46.1,12.3),
              (46.6,15.8),(47.1,19.2),(47.52,22.),(48.01,25.),(48.44,28.),(48.9,30.8),
              (49.4,33.),(50.2,34.9),(50.77,36.4),(50.97,37.4),(51.,38.23),
              (50.96,38.75),(50.85,39.25),(50.69,39.70),(50.47,40.14),(50.21,40.52),
              (49.98,40.8),(49.67,41.06),(49.3,41.29),(48.87,41.49),(48.38,41.67),
              (47.3,41.87),(46.1,42.),(45.58,41.963),(45.22,41.90),(44.62,41.763),(43.6,41.515),
              (42.10,41.136),(41.68,41.025),(40.85,40.66),(40.,40.02),(39.58,39.12),
              (39.3,37.4),(39.,34.4),(38.5,30.),(38.,26.),(37.7,22.),(37.21,18.25),
              (36.5,15.9),(35.37,14.),(33.4,12.1),(30.6,10.85),(28.4,10.32),(25,10.),(3,10.)]
    profile=np.asarray(profile)*[r*1000/51.,h*1000/42.]
    theta=np.arange(PRESS_SIDES)*tau/PRESS_SIDES
    # Resolve the almost hair-width seam without subdividing the whole glass.
    delta=np.sin(theta-radians(SEAM_ANGLE))
    theta-=.66*delta*np.exp(-(delta/.011)**2)*np.cos(theta-radians(SEAM_ANGLE))
    s,a=_section_uv(profile,theta)
    r,z=_press(profile[:,0,None],profile[:,1,None],a)
    chip=np.zeros_like(a)
    for az,ds,w,h,depth in BRUISES:
        u,v=_delta(a,az),s-ds
        edge=np.abs(.89*u/w)**1.43+np.abs((v+.37*u)/h)**1.68
        dent=np.maximum(1.14-edge,0.)*(.89+.14*np.sin(9.*u-3.*v)+.19*np.cos(5.*u+7.*v))
        r-=depth*dent
        z-=.83*depth*dent
        chip+=.31*dent+.59*np.exp(-((edge-.8)/.32)**2)
    rings=np.stack((r*np.cos(a),r*np.sin(a),z),axis=-1)
    ob=loft('Rim_Pressed_glass',rings,glass(),center)
    _seeds(ob.data.materials[0],center)
    _tool_marks(ob,s,a,chip*1.44)
    ob.cycles.is_caustics_caster=False
    return center,rings,s

def _crumbs(name, sites, mat, center, rng):
    # A handful of irregular flattened grains. Each sits in a local frame
    # tangent to the landing surface, with its lowest edge bedded into it.
    vs,fs=[],[]
    placed=[]
    for pos,ex,ey,norm,rad,height in sites:
        if any(np.linalg.norm(pos-p)<1.19*(r+rad) for p,r in placed):
            continue
        placed.append((pos,rad))
        m=rng.randint(5,9)
        angle=rng.random()*tau
        v0=len(vs)
        aspect=rng.uniform(.36,.86)
        for i in range(m):
            rr=rad*rng.uniform(.65,1.16)
            a=tau*(i+rng.uniform(-.16,.16))/m
            x,y=rr*cos(a),rr*aspect*sin(a)
            dx=x*cos(angle)-y*sin(angle)
            dy=x*sin(angle)+y*cos(angle)
            off=ex*dx+ey*dy
            vs.append(pos+off-.008*norm)
            vs.append(pos+off*rng.uniform(.36,.88)+norm*height*rng.uniform(.28,1.02))
            j=v0+2*i
            k=v0+2*((i+1)%m)
            fs += [(j,k,k+1,j+1),(j+1,k+1,v0+2*m)]
        vs.append(pos+norm*height)
        fs.append(tuple(reversed(range(v0,v0+2*m,2))))
    return mesh(name,vs,fs,mat,center,False)

def _rim_grain(rings, section, angle, cross):
    # Use a real vertex of the press as datum, even in the soft notch.
    x,y,_=rings[0].T
    i=np.argmin(abs(section[:,0]-cross))
    j=np.argmin(abs(_delta(np.arctan2(y,x),angle)))
    u=rings[i,(j+1)%PRESS_SIDES]-rings[i,j-1]
    u/=np.linalg.norm(u)
    v=rings[i+1,j]-rings[i-1,j]
    v-=u*np.dot(u,v)
    v/=np.linalg.norm(v)
    return rings[i,j],u,v,np.cross(u,v)

def _ash_chunk(index,mat,other,center,rng):
    # Pale flaky shell with exposed charcoal in the breaks.
    cx,cy,r,h,rot=CINDERS[index]
    n=32
    angles=np.arange(n)*tau/n
    outline=np.array([rng.uniform(.75,1.14) for _ in range(n)])
    contour=np.array([rng.uniform(.90,1.08) for _ in range(n)])
    rows=[]
    for k,(rr,z) in enumerate(((.35,-.008),(.82,-.005),(.98,.15),(1.,.33),(.89,.55),
                                (.75,.67),(.78,.78),(.55,.94),(.38,1.),(.24,1.02),(.09,1.03))):
        radius=r*rr*(outline+.102*np.sin(7*angles+k*.85)+.077*np.cos(3*angles+.5*k))
        a=angles+.016*k
        x=radius*np.cos(a)+.17*z
        y=radius*np.sin(a)*.723-.36*z
        hgt=contour*z*h
        rows.append(np.stack((cx+x*cos(rot)-y*sin(rot),cy+x*sin(rot)+y*cos(rot),10.+hgt),axis=-1))
    if index%2:
        mat,other=other,mat
    ob=loft('Ash_shell_%d'%(index+1),np.asarray(rows),mat,center)
    ob.data.materials.append(other)
    for f in ob.data.polygons:
        f.use_smooth=False
        if rng.random()<.11 or (f.index//n>6 and sin(.44*f.index)<-.42):
            f.material_index=1

def _stain(center,rng):
    # Non-uniform partial crescent of chalk from an earlier stub, on the
    # flat inside bottom. The little broken arcs never extend up the wall.
    m=color('Ash_bloom','D4D0C1',.84,0.,1630.,.018)
    nt=m.node_tree
    p=nt.nodes['Principled BSDF']
    clip=nt.nodes.new('ShaderNodeMixShader')
    clip.location=(290,320)
    air=nt.nodes.new('ShaderNodeBsdfTransparent')
    air.location=(48,440)
    a=nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name='LIFE_Chalk'
    soot=nt.nodes.new('ShaderNodeAttribute')
    soot.attribute_name='LIFE_Carbon'
    soot.location=(-711,428)
    flake=nt.nodes.new('ShaderNodeMixRGB')
    flake.location=(-487,401)
    flake.inputs[1].default_value=m.diffuse_color
    flake.inputs[2].default_value=shared._rgba('756C61')
    nt.links.new(soot.outputs['Fac'],flake.inputs[0])
    nt.links.new(flake.outputs[0],p.inputs['Base Color'])
    a.location=(-301,518)
    nt.links.new(a.outputs['Fac'],clip.inputs[0])
    nt.links.new(air.outputs[0],clip.inputs[1])
    nt.links.new(p.outputs[0],clip.inputs[2])
    out=nt.nodes['Material Output']
    out.location=(530,250)
    nt.links.new(clip.outputs[0],out.inputs[0])
    vs=[]
    fs=[]
    mask=[]
    for lo,hi in ((-2.7,-2.22),(-2.08,1.54),(1.85,2.98)):
        steps=int(37.*(hi-lo))
        for i,t in enumerate(np.linspace(lo,hi,steps)):
            r=4.11+.27*cos(5.*t)+rng.uniform(-.18,.18)
            w=(1.35+.51*cos(4*t))*rng.uniform(.67,1.2)
            fac=min(i/4.,(steps-i-1)/4.,1.)*rng.uniform(.54,.92)
            fac*=.72+.26*cos(3.8*t+.4)+.09*sin(7.1*t)
            for k,rho in enumerate((r-w,r,r+.76*w)):
                level=10.046 if k==1 else 10.027
                vs.append((ASH_MARK[0]+rho*cos(t),ASH_MARK[1]+rho*sin(t),level))
                mask.append(fac if k==1 else 0.)
                j=len(vs)-1
                if i and k:
                    fs.append((j-4,j-3,j,j-1))
    _dusting(center,random.Random(SEED+8),m)
    ob=mesh('Residue_ring',vs,fs,m,center,False)
    _attr(ob.data,'Chalk',np.array(mask))

def _dusting(center,rng,mat):
    # A washed-out smear, denser where the end was crushed. It catches a
    # true contact shadow on the otherwise transparent bottom of the well.
    vs,fs,weight,soot=[],[],[],[]
    axis=np.array([cos(STUB_ANGLE),sin(STUB_ANGLE),0.])
    lateral=np.array([-axis[1],axis[0],0.])
    origin=np.array([*STUB_SITE,10.012])
    for i,u in enumerate(np.linspace(-11.,15.,38)):
        for j,v in enumerate(np.linspace(-8.,8.,24)):
            s=u+rng.uniform(-.281,.281)
            t=v+rng.uniform(-.257,.257)
            p=origin+s*axis+t*lateral
            tip=np.exp(-.5*(((s-7.)/4.7)**2+((t-.37)/3.1)**2))
            body=np.exp(-.5*(((s+.45)/7.6)**4+((t+.48)/2.51)**2))
            soot.append(min(1.,body*1.33*rng.uniform(.82,1.17)))
            alpha=min(.96,(tip*.84+.81*body)*rng.uniform(.72,1.42))
            if np.linalg.norm(p[:2])>24.6 or i in (0,37) or j in (0,23):
                alpha=0.
            k=len(vs)
            vs.append(p)
            weight.append(alpha)
            if i and j:
                fs.append((k-25,k-1,k,k-24))
    ob=mesh('Crushed_dust',vs,fs,mat,center,False)
    _attr(ob.data,'Chalk',np.array(weight))
    _attr(ob.data,'Carbon',np.array(soot))

def _cold_remnant(center,rng,ash,shell):
    """One old, short, tamped-out end at the edge of the little ash patch.
    Cross sections start at the exposed end and collapse into a split
    paper cone at the burn. The dark, pinched side beds into the dust.
    """
    cork=color('Speckled_cork','9C693E',.67,0.,1482.,.081)
    nt=cork.node_tree
    freckles=nt.nodes.new('ShaderNodeValToRGB')
    freckles.location=(-427,404)
    ramp=freckles.color_ramp
    ramp.elements[0].position=.315
    ramp.elements[0].color=shared._rgba('625042')
    ramp.elements[1].position=.66
    ramp.elements[1].color=shared._rgba('BE9767')
    ramp.elements.new(.605).color=shared._rgba('97673E')
    nt.links.new(nt.nodes['LIFE_Wear'].outputs[0],freckles.inputs[0])
    nt.links.new(freckles.outputs[0],nt.nodes['Principled BSDF'].inputs[0])
    paper=color('Browned_paper','D7CBB7',.82,0.,720.,.11)
    end=color('Spent_filter','9A907D',.86,0.,1350.,.24)
    nte=end.node_tree
    fleck=nte.nodes.new('ShaderNodeValToRGB')
    fleck.location=(-368,388)
    for point,pos,col in zip(fleck.color_ramp.elements,(.312,.646),('524734','DBD6C9')):
        point.position=pos
        point.color=shared._rgba(col)
    nte.links.new(nte.nodes['LIFE_Wear'].outputs[0],fleck.inputs[0])
    # In the recessed fibres the smoke stain is strongest at centre.
    # A narrow crescent of the lighter plug wrap survives next to it.
    centre=nte.nodes.new('ShaderNodeAttribute')
    centre.attribute_name='LIFE_Filter'
    centre.location=(-384,625)
    stain=nte.nodes.new('ShaderNodeMixRGB')
    stain.location=(-161,449)
    stain.inputs[2].default_value=shared._rgba('796048')
    nte.links.new(centre.outputs['Fac'],stain.inputs[0])
    nte.links.new(fleck.outputs[0],stain.inputs[1])
    nte.links.new(stain.outputs[0],nte.nodes['Principled BSDF'].inputs[0])
    singe=color('Singe','805035',.93)
    carbon=color('Cold_char','2C2622',.89,0.,1213.,.11)
    materials=(end,paper,cork,singe,carbon,ash,shell)
    # Axial mm, cross section radius, material of strip to next ring.
    section=((-7.33,.57,0),(-7.35,1.49,0),(-7.39,2.35,0),(-7.45,2.76,0),(-7.56,3.26,0),(-7.65,3.63,1),
             (-7.72,3.74,1),(-7.62,3.83,2),(-7.32,3.87,2),(-6.7,3.86,2),
             (-5.8,3.8,2),(-4.2,3.75,2),(-3.32,3.75,2),(-2.1,3.84,2),
             (-1.4,3.81,2),(-.15,3.81,2),(.42,3.84,2),(.63,3.84,1),(.67,3.72,1),
             (.79,3.75,1),(1.24,3.77,1),(1.56,3.76,1),(2.06,3.73,1),
             (2.69,3.71,1),(3.21,3.72,1),(3.78,3.64,1),(4.36,3.68,1),
             (4.85,3.53,3),(5.36,3.6,3),(5.75,3.53,4),(6.1,3.58,4),
             (6.27,3.29,4),(6.83,3.44,5),(7.59,3.07,5),(8.44,2.45,5),
             (8.53,1.84,5),(8.43,1.19,4),(8.07,.92,4),(7.93,.35,4))
    theta=STUB_ANGLE
    n=48
    a=np.arange(n)*tau/n
    rings=[]
    halo=[]
    ragged=np.array([rng.uniform(-.53,.45) for i in range(n)])+.42*np.cos(4*a)+.43*np.sin(7*a)
    for s,r,_ in section:
        halo.append(.84*np.exp(-((r+.58*np.sin(a+.23)+.26*np.cos(4*a))/2.09)**2))
        bend=np.clip((s-1.2)/6.9,0.,1.)
        fold=np.clip((s-2.9)/2.2,0.,1.)
        bite=np.exp(-((s+6.78)/2.42)**2)
        u=s+.077*np.sin(4*a+.9*s)+fold*ragged+.49*fold*np.sin(a+.71)
        wave=.34*np.sin(3*a+.9*s)+.22*np.cos(7*a+2*s)+.21*np.cos(8*a-s)
        rr=r*(1+.013*np.sin(3*a+.61*s)-.222*bite*np.sin(a-.21)**2)+(.056+fold)*wave
        # Shallow diagonal buckles where the paper was twisted against
        # the glass. The far side carries most of the collapsing wrapper.
        pinch=np.exp(-((s-2.86)/2.15)**4)
        crease=s-2.16+.95*np.sin(a-.8)+.42*np.sin(2.*a+.2)
        rr+=pinch*(.14*np.sin(5.*a+.51*s)-.61*np.exp(-(crease/.46)**2)
                   +.21*np.cos(2.87*crease-.57))
        rr+=bite*(.125*np.cos(5*a+.21*s)+.092*np.sin(3*a))
        u+=.212*bite*np.cos(4.*a+.6*s)
        w=rr*np.cos(a)*(1+.12*bend+.043*bite)-1.73*bend*bend
        z=3.726-.032*s+.039*np.sin(.68*s)
        z+=rr*np.sin(a)*(1.-.375*bend)-bend*bend*1.05-.78*bite
        z=np.maximum(z,-.023+.015*np.sin(a*4.))
        rings.append(np.stack((STUB_SITE[0]+u*cos(theta)-w*sin(theta),
                               STUB_SITE[1]+u*sin(theta)+w*cos(theta),10.+z),axis=-1))
    ob=loft('Cold_end',np.asarray(rings),end,center)
    _attr(ob.data,'Filter',np.asarray(halo).ravel())
    for m in materials[1:]:
        ob.data.materials.append(m)
    for f in ob.data.polygons[:-2]:
        k,j=divmod(f.index,n)
        mat=section[k][2]
        if mat == 1 and section[k][0]>2.:
            # The heat line creeps into the paper ahead of the black edge.
            hot=section[k][0]+.46*sin(a[j]*3+.6)+.32*sin(a[j]*7-.13)
            if hot>4.29:
                mat=3
        if mat in (4,5):
            f.use_smooth=False
            q=rng.random()+.23*sin(a[j]*7-k)
            if q>.76: mat=6
            elif q<.28: mat=4
        f.material_index=mat
    ob.data.polygons[-1].material_index=4


def debris(center,rings,s):
    rng=random.Random(SEED)
    ash=color('Spent_tobacco','4A423C',.85,0.,1850.,.19)
    shell=color('Grey_ash','CEC8BC',.79,0.,1670.,.16)
    dust=color('Paper_fibre','968E80',.69,0.,2620.,.088)
    _cold_remnant(center,random.Random(SEED+17),ash,shell)
    _stain(center,rng)
    for i in range(len(CINDERS)):
        _ash_chunk(i,shell,ash,center,rng)
    # Cinder scales, with a few dislodged grains caught in two hollows.
    axes=np.eye(3)
    scales=[[],[]]
    for i in range(GRAINS):
        angle=rng.random()*tau
        rho=abs(rng.gauss(5.3,3.84))
        x,y=ASH_MARK[0]+rho*cos(angle)*1.22,ASH_MARK[1]+rho*sin(angle)*.84
        if math.hypot(x,y)>24.5:
            continue
        r=rng.uniform(.37,1.37) if i<60 else rng.uniform(.086,.46)
        if any(math.hypot(x-a,y-b)<r+1.22*size for a,b,size,_,_ in CINDERS):
            continue
        if any(math.hypot(x-p[0],y-p[1])<1.19*(r+rr) for group in scales for p,_,_,_,rr,_ in group):
            continue
        scales[int(rng.random()>.59)].append((np.array([x,y,10.]),*axes,r,rng.uniform(.38,1.32)*r))
    for j,(sites,mat) in enumerate(zip(scales,(shell,ash))):
        _crumbs('Scales_%d'%j,sites,mat,center,rng)
    # The grooves caught the coarser flakes on the shoulders of the
    # stained glass. Tuck the broken side of each into the little valley.
    catches=[]
    for az,cross,r in ((-98.2,1.6,.43),(-98.9,.85,.27),(-97.7,.32,.33),
                        (-99.7,1.22,.17),(-99.35,2.58,.58),(-98.15,3.,.24),
                        (-13.75,.9,.34),(-13.55,.15,.26),(-12.8,.1,.29),
                        (-14.34,1.51,.41),(-13.,2.55,.18)):
        pos,u,v,n=_rim_grain(rings,s,az,cross)
        catches.append((pos-.026*n,u,v,n,r,r*rng.uniform(.5,.84)))
    _crumbs('Notch_ash',catches,shell,center,rng)
    dusts=[]
    for ang,c,r in DUST:
        dusts.append((*_rim_grain(rings,s,ang,c),r,.53*r))
    _crumbs('Lip_dust',dusts,dust,center,rng)
    for i,(az,cross) in enumerate(POCKETS):
        sites=[]
        for j in range(POCKET_GRAINS):
            a,c=az+rng.gauss(0.,1.03),cross+rng.uniform(-.9,.8)
            pos,u,v,n=_rim_grain(rings,s,a,c)
            r=rng.uniform(.037,.157)
            sites.append((pos+u*rng.uniform(-.15,.15)+v*rng.uniform(-.1,.1),u,v,n,r,.74*r))
        _crumbs('In_rest_%d'%(i+1),sites,ash,center,rng)

def diffuser():
    """A fixed virtual image of the cool opal panel under the hood.
    A soft aperture passes in front as the listener leans across it.
    Only reflected rays see it, no illumination, cast shadow or movement.
    """
    m=bpy.data.materials.new('LIFE_EMIT_Silk')
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    nt=m.node_tree
    nt.nodes.clear()
    node=_new_node(nt)
    link=nt.links.new
    tex=node('TexCoord',-1300,20)
    xy=node('SeparateXYZ',-1090,20)
    link(tex.outputs['Generated'],xy.inputs[0])
    def feather(which,center,half,soft,y):
        a=node('Math',-880,y)
        a.operation='SUBTRACT'
        link(xy.outputs[which],a.inputs[0])
        if isinstance(center,tuple):
            for frame,x in center:
                a.inputs[1].default_value=x
                a.inputs[1].keyframe_insert('default_value',frame=base.insert_frame(frame))
        else:
            a.inputs[1].default_value=center
        b=node('Math',-700,y)
        b.operation='ABSOLUTE'
        link(a.outputs[0],b.inputs[0])
        f=node('MapRange',-500,y)
        f.interpolation_type='SMOOTHERSTEP'
        link(b.outputs[0],f.inputs[0])
        for i,val in enumerate((half,half+soft,1.,0.)):
            f.inputs[i+1].default_value=val
        return f.outputs[0]
    long=feather('X',STRIP_APERTURE,.018,.109,270)
    short=feather('Y',STRIP_COVER,.212,.248,-120)
    s=node('Math',-240,170)
    s.operation='MULTIPLY'
    link(long,s.inputs[0])
    link(short,s.inputs[1])
    e=node('Emission',-200,-170)
    e.inputs['Color'].default_value=(.716,.935,1.,1.)
    e.inputs['Strength'].default_value=STRIP_POWER
    t=node('BsdfTransparent',-200,-50)
    mix=node('MixShader',100,90)
    link(s.outputs[0],mix.inputs[0])
    link(t.outputs[0],mix.inputs[1])
    link(e.outputs[0],mix.inputs[2])
    out=node('OutputMaterial',340,90)
    link(mix.outputs[0],out.inputs[0])
    nt.animation_data.action.name='LIFE_Passing_shadow'
    # Virtual image plane just beyond the top of the picture, over the
    # distant lip. Its lower edge clears the glass by more than 4 mm.
    x,y,r,z=base.TRAY
    w,h=26.,6.4
    ob=mesh('Diffuser_image',[(-w,-h,0),(-w,h,0),(w,h,0),(w,-h,0)],[(0,1,2,3)],m,
            base.cue(x-.014,y+r-.003,z+.0108),False)
    ob.visible_camera=ob.visible_diffuse=ob.visible_transmission=False
    ob.visible_volume_scatter=ob.visible_shadow=False
    ob.rotation_euler=(-1.464,0,.0)

def build():
    col=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(col)
    plug()
    debris(*tray())
    if base.shot_id()=='S3':
        cord()
        diffuser()
