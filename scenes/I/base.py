"""Scene I • Fort-Lamy, 30 June 1973.
Distances are metres. Functions of F use the continuous 1..280 landing clock.
Only setup_shot maps that clock to local frame numbers, before save.
"""
import math
from math import radians as rad, sin, cos, exp, tan
import bpy
from mathutils import Vector, Matrix
import shared
import sky

FPS=24
FRAMES={'S1':84, 'S2':84, 'S3':112}
OFFSET={'S1':0, 'S2':84, 'S3':168}
FILM_IN=3971
REAR, FRONT, LOADED, NOSE_TOUCH, NOSE_LOADED=113,117,127,211,224
ALTITUDE, TEMP_C, CEILING = 295.,33.,4500.
HEADING, SUN_AZ, SUN_EL, MASK = 226.,296.,61.,.40
SUN_SCALE=2**(-.75)
WIND_FROM, WIND_SPEED=200.,3.
YAW=rad(270-HEADING)                       # +X points northeast (aft)
WIND=(WIND_SPEED*cos(rad(26)),WIND_SPEED*sin(rad(26)),0.)
V0=172.*1852/3600-WIND[0]                  # ground speed, m/s
SINK_AT_CONTACT=1.04
SINK_AT_LEVEL=.51
DECEL=1.44                                # staged, m/s²
# FIELD LOCAL. Station x=0 below the bogies on contact. x decreases along strip.
RUN_LENGTH, RUN_WIDTH = 2800.,45.
TD_STATION=440.                           # reconstruction from glide path
THRESHOLD=TD_STATION
END=THRESHOLD-RUN_LENGTH
EDGE=RUN_WIDTH/2
BED_Z, PAINT_Z, RUBBER_Z = 0., .00035,.00072
EDGE_LINE,EDGE_WIDTH=22.12,.72
FINGER_Y=(2.4,5.4,8.4,11.4,14.4,17.4)
FINGER_L, FINGER_W=30.,1.8
FINGER_X=(THRESHOLD-21.,END+21.)
POST_Y=23.5
SHOULDER_Z, PLAINS_Z=-.012,-.035
CENTER_WIDTH=.60
DASH_STARTS=tuple(THRESHOLD-123-i*60 for i in range(43))  # starts, run -X
DASH_LENGTH=30.
BLOCK_Y=11.
BLOCKS=(150,300,450,600,750,900)
BLOCK_SIZE={d:((43.,5.) if d==300 else (22.,2.85)) for d in BLOCKS}
VERGE_OUT, TREE_IN=110.,135.
FIELD_X=(-3400.,1600.)
FIELD_Y=(-1800.,1800.)
RIVER_X=-2720.
APRON=(-680.,-170.)                       # two hardstands, port
STANDS=((-693.,-185.),(-629.,-152.))
EDGE_POSTS=tuple(THRESHOLD-20-60*k for k in range(47))
# aircraft axes and hardware, shared.py is the dimensional master
LENGTH, SPAN, HEIGHT, DIAMETER = shared.LENGTH,shared.SPAN,shared.HEIGHT,shared.DIAMETER
MAIN_X, HALF_TRACK, NOSE_X=shared.MAIN_X,shared.MAIN_TRACK/2,shared.NOSE_X
PITCH, SPACING=shared.MAIN_PITCH,shared.MAIN_SPACING
R, RN, TRAVEL=shared.MAIN_RADIUS,shared.NOSE_RADIUS,shared.OLEO_TRAVEL
TYRE_W, RIM_R = .40005,.2667
PIVOT_Z, AXLE_DROP=.86,.2885
POST_Z, HANG, LOAD, WIPER, PISTON_R= -.94,-3.56,-3.35,-2.753,.119
SLEEVE_TOP=-2.508
CLEVIS_Z, SCISSOR_KNEE=.315,(-.382,0.,.377)
LINE_UNION={'S':(.112,-.16,.32),'P':(.112,.16,.32)}   # Oleo.* local
UPPER_LUG=(-.16,.10,-2.66)              # Gear.* local, mirror y for other cheek
LOWER_LUG=(-.10,.10,.08)                # Oleo.* local, mirror y for other cheek
LINK_LENGTH=.50
CHEEK=shared.NOSE_JOINT
OUTLETS=tuple((47.623,s*y,-1.494-.032*(y-4.90))
              for s in (-1,1) for y in shared._WING_PIPES)  # in airframe axes
OUTLET_R=.573
DROOP=17.5
TIP=tuple(Vector((CHEEK,0,-1.3))+Matrix.Rotation(rad(-DROOP),3,'Y') @ Vector((-CHEEK,0,.389)))
PROBE_TIP=tuple(Vector((CHEEK,0,-1.3))+Matrix.Rotation(rad(-DROOP),3,'Y') @ Vector((-CHEEK-1,0,.389)))
MAINS={'P':-HALF_TRACK, 'S':HALF_TRACK}
CONTACT_X=PITCH*.5*cos(rad(9.1))-AXLE_DROP*sin(rad(9.1))
CONTACT_Y={k+u:y+(1 if y>0 else -1)*s*SPACING/2 for k,y in MAINS.items()
           for u,s in [('I',-1),('O',1)]}
PREFIX='I001'
FIELD='BASE_Field'
LEVEL='BASE_Level'
REGIONS=('OLEO','LINES','BOGIE','WHEELS','BAY','NOSE','TARMAC','PAINT','RUBBER','VERGE','HORIZON','LIFE')

def rw(x,y,z):
    """Level runway axes -> world. No offset for speed or sink. Returns a Vector."""
    return Vector((x*cos(YAW)-y*sin(YAW), x*sin(YAW)+y*cos(YAW), z))
def part(suffix='F-WTSS'):
    return bpy.data.objects[PREFIX+'.'+suffix]
def field():
    return bpy.data.objects[FIELD]
def level():
    return bpy.data.objects[LEVEL]
def _sat(t):
    return max(0.,min(1.,t))
def smooth(t):
    u=_sat(t)
    return u*u*(3-2*u)
def _hermite(t,a,b,m,n):
    u=_sat(t)
    return a+(b-a)*smooth(u)+u*(1-u)*((1-u)*m-u*n)
def speed(F):
    t=max(0.,(F-FRONT)/FPS)
    return V0-DECEL*(t-.75*(1-exp(-t/.75)))
def travel(F):
    """Rolling distance since REAR, positive forward."""
    t=max(0.,(F-FRONT)/FPS)
    return V0*(F-REAR)/FPS-DECEL*(.5*t*t-.75*t+.75**2*(1-exp(-t/.75)))
def drift(F):
    """S3 the nose edges ahead of the tracking vehicle, left across the negative."""
    return -10.5*smooth((F-168)/136)
def gap(F):
    """Rear tread clearance. Nearly 3 degrees, taking off only the sink."""
    t=max(0.,(REAR-F)/FPS)
    return SINK_AT_CONTACT*t+(V0*tan(rad(3))-SINK_AT_CONTACT)*(t-.95*(1-exp(-t/.95)))
def pitch(F):
    """Radians, nose high. Final fraction of a degree taken on the twin wheels."""
    # Solve for free radius touching the plane before stroke begins.
    d=.4663+TRAVEL
    p_touch=math.atan(d/shared.WHEELBASE)-math.asin(.4663/math.hypot(shared.WHEELBASE,d))
    if F < REAR:
        return rad(9.+.1*smooth((F-82)/31)+.043*sin(.105*(F-REAR))*(1-smooth((F-86)/27)))
    if F < 132:
        return rad(9.1-.26*smooth((F-REAR)/19))
    if F < NOSE_TOUCH:
        return _hermite((F-132)/(NOSE_TOUCH-132),rad(8.84),p_touch,0.,rad(-7.8))
    if F < NOSE_LOADED:
        return _hermite((F-NOSE_TOUCH)/(NOSE_LOADED-NOSE_TOUCH),p_touch,0.,rad(-7.8*13/79),0.)
    return rad(.033*sin((F-224)*.30)**2*exp(-(F-224)/14))
def rock(F):
    """Truck pitch in level axes. Rear pair hits first, then forward pair."""
    if F<=REAR: return pitch(F)
    if F>=FRONT: return 0.
    # Match sink rate at contact and as the front axle takes weight.
    dt=(FRONT-REAR)/FPS
    return _hermite((F-REAR)/(FRONT-REAR),pitch(REAR),0.,
                    -dt*SINK_AT_CONTACT/CONTACT_X, -dt*SINK_AT_LEVEL/(PITCH*.5))
def surface(F):
    a=rock(F)
    return -(gap(F)+.5*PITCH*sin(a)+AXLE_DROP*(cos(a)-1))
def extension(F):
    """Main leg extension above ramp length in m. First stroke, small damped recoil."""
    t=max(0.,F-LOADED)
    stroke=_hermite((F-FRONT)/(LOADED-FRONT),TRAVEL,0.,
                    -SINK_AT_LEVEL*(LOADED-FRONT)/(FPS*cos(pitch(FRONT))),0.)
    recoil=.041*sin(.173*t)**2*exp(-t/15)*(1-smooth((F-160)/36))
    return stroke+recoil
def nose_extension(F):
    p=pitch(F)
    if F<=NOSE_TOUCH: return TRAVEL
    e=min(TRAVEL,extension(F)+shared.WHEELBASE*tan(p)+.4663*(1/cos(p)-1))
    # The twins flatten in shaft space. Keep the leading edge of the
    # pitched footprint on the ground too (28% shoulder in shared._footprint).
    d=.72*shared.NOSE_SQUASH*(1-e/TRAVEL)
    half_patch=math.sqrt(max(0.,(2*RN-d)*d))
    return max(0.,e-half_patch*tan(p)+RN*(1/cos(p)-1))
def field_pos(F):
    return rw(travel(F)+drift(F),0,surface(F))
def jet_pos(F):
    p=pitch(F)
    l=4.29+extension(F)
    return rw(drift(F)-MAIN_X*cos(p)+l*sin(p),0,PIVOT_Z+l*cos(p)+MAIN_X*sin(p))
def air(F,x,y,z):
    """A point measured on F-WTSS -> world."""
    p=pitch(F)
    return jet_pos(F)+rw(x*cos(p)+z*sin(p),y,z*cos(p)-x*sin(p))
def piston(F,key,x=0.,y=0.,z=0.):
    return air(F,MAIN_X+x,MAINS[key]+y,z-4.29-extension(F))
def contact(F,wheel='S.A.I'):
    """Field-local point directly below one main tyre. E.g. 'S.A.I', 'P.F.O'.
    Valid for positioning fresh deposits from REAR or FRONT onwards."""
    side,end,io=wheel.split('.')
    ang=rock(F)
    x=PITCH*(.5 if end=='A' else -.5)*cos(ang)
    x-=(AXLE_DROP+shared.MAIN_SQUASH*(1-extension(F)/TRAVEL))*sin(ang)
    return Vector((x-travel(F),CONTACT_Y[side+io],BED_Z))
def _roll(F,f0,duration,r):
    t=max(0.,F-f0)
    # Integrate smoothstep spin-up. Use ground speed for steady rolling.
    u=min(1.,t/duration)
    slip=(u-u**3+.5*u**4)*duration*speed(f0)/FPS
    return -(travel(f0+t)-travel(f0)-slip)/r
def spin(F,wheel):
    if wheel.startswith('N'): return _roll(F,NOSE_TOUCH,5.3,RN)
    rear='.A.' in wheel
    return _roll(F, REAR if rear else FRONT,7.2 if rear else 6.8,R)

# Register one independent active action in continuous landing time. No runtime code.
_actions={}
def sync(datablock):
    """Call AFTER keyframing in F: base.sync(ob), base.sync(mat.node_tree), base.sync(key_data).
    No need for ordinary loops or cameras. Do not share one action across clocks."""
    a=datablock.animation_data.action
    _actions[a.as_pointer()]=(a,0)
def _retime(offset):
    for ptr,(action,old) in list(_actions.items()):
        if old==offset: continue
        try:
            delta=old-offset
            # Blender 4.5 puts e.g. object + lamp or spline data in distinct
            # slots of one action. The fcurves view only sees slot zero.
            for fc in (fc for layer in action.layers for strip in layer.strips
                       for bag in strip.channelbags for fc in bag.fcurves):
                for pt in fc.keyframe_points:
                    pt.co.x+=delta
                    pt.handle_left.x+=delta
                    pt.handle_right.x+=delta
                fc.update()
            _actions[ptr]=(action,offset)
        except ReferenceError:
            _actions.pop(ptr,None)

def _keys(obj,path,index,pts,absolute=True):
    """Fast linear F-curve. Separate channels on the same action."""
    if not obj.animation_data:
        obj.animation_data_create()
    if not obj.animation_data.action:
        obj.animation_data.action=bpy.data.actions.new(obj.name+'_motion')
    a=obj.animation_data.action
    curve=a.fcurves.new(path,index=index)
    obj.animation_data.action_slot=a.slots[0]
    v=[v for f,x in pts for v in (f,x)]
    curve.keyframe_points.add(len(v)//2)
    curve.keyframe_points.foreach_set('co',v)
    for k in curve.keyframe_points:
        k.interpolation='LINEAR'
    curve.update()
    if absolute: sync(obj)
def _run(obj,path,index,fn):
    _keys(obj,path,index,((f,fn(f)) for f in range(-2,390)))

def _rig(scene):
    jet=shared.concorde(prefix=PREFIX,state='approach')
    c=bpy.data.collections.new('BASE_001')
    scene.collection.children.link(c)
    for ob in list(bpy.data.objects):
        if ob.name.startswith(PREFIX+'.'):
            for col in list(ob.users_collection): col.objects.unlink(ob)
            c.objects.link(ob)
    jet.rotation_euler.z=YAW
    for k in range(3):
        _run(jet,'location',k,lambda f:jet_pos(f)[k])
        _run(field(),'location',k,lambda f:field_pos(f)[k])
    _run(jet,'rotation_euler',1,pitch)
    for key in MAINS:
        _run(part('Oleo.'+key),'location',2,lambda f:LOAD-extension(f))
        _run(part('Truck.'+key),'rotation_euler',1,lambda f:rock(f)-pitch(f))
    _run(part('Oleo.N'),'location',2,lambda f:-3.82-nose_extension(f))
    # Thin grey dust on the tyre. Keep the moulding just legible as
    # it passes into the shade under the wing. WHEELS can refine it.
    rubber=bpy.data.materials.get(PREFIX+'.Tyre.rubber')
    if rubber:
        for n in rubber.node_tree.nodes:
            if n.type=='VALTORGB':
                for e,col in zip(n.color_ramp.elements,('#2D2E33','#534D49')):
                    e.color=shared._linear(col)
    for ob in c.objects:
        suffix=ob.name[len(PREFIX)+1:]
        # Edge-split shading on shared capped rods. Without explicit sharp
        # edges Cycles imports a cap contribution into the tube normals.
        if ob.type=='MESH':
            m=ob.data
            n=len(m.polygons)-2
            if (n>=6 and len(m.vertices)==n*2 and
                len(m.polygons[-1].vertices)==n and len(m.polygons[-2].vertices)==n):
                m.set_sharp_from_angle(angle=rad(48))
        if suffix.startswith('Wheel.'):
            _run(ob,'rotation_euler',1,lambda f:spin(f,suffix[6:]))
        if suffix.startswith('Tyre.'):
            ob.cycles.motion_steps=3
        if 'Elevon' in suffix:
            side=-1 if 'Port.' in suffix else 1
            _run(ob,'rotation_euler',1,lambda f:rad(-2.6+.32*side*sin(f*.084)*(1-smooth(f/122))
                  -1.1*smooth((f-80)/26)+4.3*smooth((f-120)/25)-.66*smooth((f-190)/40)))

# Lens, stop, camera endpoints in level axes, targets in level axes, shutter.
CAM_PATH={
    'S1':(37,7.1, (-7.50,1.51,4.13),(-7.21,1.52,3.92),
          (.37,3.19,1.68),(.64,3.32,.37),.27),
    'S2':(28,6.3, (1.88,.84,.39),(-.213,2.74,1.362),
          (.244,3.83,.58),(.102,3.84,1.374),.19),
    'S3':(111,5.6,(-151,-66,4.56),(-149,-66,4.24),
          (-16,0,5.19),(-21.50,0,3.64),.43),
}
SUBJECT_LOCAL={'S1':(.08,3.84,1.46),'S2':(.05,3.68,1.14),'S3':(-23,0,5.1)}
def cam_pose(sid,f):
    lens,stop,a,b,c,d,sh=CAM_PATH[sid]
    t=(f-1)/(FRAMES[sid]-1)
    F=OFFSET[sid]+f
    step=t
    tilt=smooth(t)
    if sid=='S2':
        # Keep low to read both contacts. Let the eye get to the wiper
        # slightly ahead of the dolly, easing out as it comes into focus.
        step=.067*t+.933*(1-(1-smooth((t-.395)/.615))**1.36)
        tilt=.026*t+.974*smooth((t-.385)/.546)
    pos=rw(*a).lerp(rw(*b),step)
    aim=rw(*c).lerp(rw(*d),tilt)
    if sid=='S2':
        pos.z-=.102*smooth(t/.33)*(1-smooth((t-.4)/.49))
        j=max(0,F-REAR)
        aim.z+=.03*sin(j*.92)*exp(-j/8)
    return pos,aim
def _camera(scene,sid):
    name='CAM_'+sid
    data=bpy.data.cameras.new(name)
    obj=bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    data.lens,data.dof.aperture_fstop=CAM_PATH[sid][:2]
    data.sensor_width=36.
    data.sensor_fit='HORIZONTAL'
    data.clip_start=.023
    data.clip_end=80000.
    data.dof.use_dof=True
    data.dof.aperture_blades=8
    for f in range(0,FRAMES[sid]+2):
        pos,aim=cam_pose(sid,f)
        F=OFFSET[sid]+f
        if sid=='S1': focus=piston(F,'S',-.08,-.085,.53)
        elif sid=='S2': focus=rw(.67,3.37,.62).lerp(piston(F,'S',.04,-.14,.49),smooth((F-119)/38))
        else: focus=air(F,13.,-.9,0.)
        obj.location=pos
        obj.rotation_euler=(aim-pos).to_track_quat('-Z','Y').to_euler()
        obj.keyframe_insert(data_path='rotation_euler',frame=f)
        obj.keyframe_insert(data_path='location',frame=f)
        data.dof.focus_distance=(focus-pos).dot((aim-pos).normalized())
        data.dof.keyframe_insert(data_path='focus_distance',frame=f)
    return obj

def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+sid]
    sc.frame_start,sc.frame_end=1,FRAMES[sid]
    sc['I_offset']=OFFSET[sid]
    _retime(OFFSET[sid])
    sc.render.motion_blur_shutter=CAM_PATH[sid][-1]
    sc.frame_set(1)
    bpy.context.view_layer.update()

CATCH='BASE_FleckRecipients'
def catch(ob):
    """Keep substituted S piston surfaces in the reflection set."""
    col=bpy.data.collections.get(CATCH)
    if col and ob.name not in col.objects:
        col.objects.link(ob)

def _reflected_strip(sc):
    # A small high patch in the reflected runway, on the metal alone.
    bpy.data.collections.new(CATCH)
    for ob in bpy.data.collections['BASE_001'].objects:
        if ob.parent==part('Oleo.S') and ob.name.startswith(PREFIX+'.Main.piston') and ob.location.z>.30:
            catch(ob)
    name='BASE_LAMP_Fleck'
    data=bpy.data.lights.new(name,'AREA')
    data.shape='RECTANGLE'
    data.size=.33
    data.size_y=.095
    data.diffuse_factor=0.
    data.volume_factor=0.
    data.color=(1.,.925,.79)
    data.energy=42.
    ob=bpy.data.objects.new(name,data)
    sc.collection.objects.link(ob)
    ob.light_linking.receiver_collection=bpy.data.collections[CATCH]
    q=piston(1,'S',-.073,-.094,.649)
    ob.location=q+rw(-.78,-3.,-.426)
    ob.rotation_euler=(q-ob.location).to_track_quat('-Z','Y').to_euler()
    # Apparent width rises as we come down onto the strip.
    for f,h,w,t,p in [(1,1.085,.33,.095,42.),(20,.77,.39,.11,16.),
                      (82,.66,.51,.18,18.),(116,.98,.64,.32,24.),
                      (137,1.32,.68,.49,29.),(168,1.407,.75,.58,32.)]:
        ob.location.z=h
        ob.keyframe_insert(data_path='location',index=2,frame=f)
        data.size=w
        data.size_y=t
        data.energy=p
        for k in ('size','size_y','energy'): data.keyframe_insert(data_path=k,frame=f)
    sync(ob)
    sync(data)

def _proxies(sc):
    # Shared aircraft is permanent, only additive dressing disappears.
    cols={}
    for k in REGIONS:
        cols[k]=bpy.data.collections.new('PROXY_'+k)
        sc.collection.children.link(cols[k])
    mats={}
    # Large changes of value moving past the lens read as speed, even
    # in blockout. Attach the shading to the strip, including in motion blur.
    def swaths(colour,low,high,sx,sy):
        nt=mats[colour].node_tree
        co=nt.nodes.new('ShaderNodeTexCoord')
        sca=nt.nodes.new('ShaderNodeVectorMath')
        sca.operation='MULTIPLY'
        sca.inputs[1].default_value=(sx,sy,1)
        nt.links.new(co.outputs['Object'],sca.inputs[0])
        tex=nt.nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value=1.
        tex.inputs['Detail'].default_value=5
        tex.inputs['Roughness'].default_value=.67
        nt.links.new(sca.outputs[0],tex.inputs['Vector'])
        r=nt.nodes.new('ShaderNodeValToRGB')
        for e,t,c in zip(r.color_ramp.elements,(.31,.69),(low,high)):
            e.position=t
            e.color=shared._linear('#'+c)
        nt.links.new(tex.outputs[0],r.inputs[0])
        nt.links.new(r.outputs[0],nt.nodes.get('Principled BSDF').inputs['Base Color'])
    def box(k,what,p,dims,colour,parent=None,metal=0.):
        name='PROXY_'+k+'_'+what
        if colour not in mats:
            m=mats[colour]=bpy.data.materials.new('BASE_'+colour)
            m.use_nodes=True
            b=m.node_tree.nodes.get('Principled BSDF')
            b.inputs['Base Color'].default_value=shared._linear('#'+colour)
            b.inputs['Metallic'].default_value=metal
            b.inputs['Roughness'].default_value=.2 if metal else .75
        m=bpy.data.meshes.new(name)
        v=[(i*dims[0]*.5,j*dims[1]*.5,l*dims[2]*.5) for l in (-1,1)
           for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        m.from_pydata(v,[],[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)])
        m.materials.append(mats[colour])
        ob=bpy.data.objects.new(name,m)
        cols[k].objects.link(ob)
        ob.parent=field() if parent is None else parent
        ob.location=p
        return ob
    for s,y in MAINS.items():
        leg=part('Gear.'+s)
        if s=='S':
            box('OLEO','Seal',(0,0,WIPER+.012),(.337,.325,.025),'63594D',leg,.77)
        box('LINES','Clip',(.11,-.198*(1 if y>0 else -1),-2.56),(.15,.047,.052),'586778',leg,.57)
        box('BOGIE','Boss',(0,0,-.164),(.38,.196,.087),'564A42',part('Axle.'+s))
        box('BAY','Plate',(-.04,-.133*(1 if y>0 else -1),-1.069),(.15,.044,.15),'636462',leg,.55)
        for a in ('F','A'):
            wh=part('Wheel.'+s+'.'+a+'.I')
            box('WHEELS','Witness',(0,(-1 if y>0 else 1)*.198,.045),(.07,.005,.016),'BD9464',wh)
    box('NOSE','Inset',(8.3,-1.23,-.43),(.153,.032,.075),'827D77',part())
    box('TARMAC','Strip',((THRESHOLD+END)/2,0,-.13),(RUN_LENGTH,RUN_WIDTH,.26),'A5A09A')
    for x in DASH_STARTS:
        box('PAINT','Dash',(x-DASH_LENGTH/2,0,PAINT_Z/2),(DASH_LENGTH,CENTER_WIDTH,PAINT_Z),'E2DFD1')
    import random
    rng=random.Random(376)
    for s in (-1,1):
        box('PAINT','Edge',((END+THRESHOLD)/2,s*EDGE_LINE,PAINT_Z/2),(RUN_LENGTH,EDGE_WIDTH,PAINT_Z),'E2DFD1')
        for y in FINGER_Y:
            for x in FINGER_X:
                box('PAINT','Threshold',(x,s*y,PAINT_Z/2),(FINGER_L,FINGER_W,PAINT_Z),'DAD7C8')
        for st in BLOCKS:
            for x in (THRESHOLD-st,END+st):
                box('PAINT','Zone',(x,s*BLOCK_Y,PAINT_Z/2),(*BLOCK_SIZE[st],PAINT_Z),'D7D5C7')
        for j in range(38):
            y=s*rng.uniform(.62,5.62)
            x=rng.uniform(-190,134)
            length=rng.uniform(22,205)
            if 2.69<y<4.94 and abs(x)<length/2+16:
                x=(-1 if x<0 else 1)*(length/2+rng.uniform(17,39))
            mark=box('RUBBER','Skid',(x,y,RUBBER_Z+j*.000042),
                (length,rng.uniform(.055,.385),.000035),rng.choice(('85847F','797574','837B77','6C6C69')))
            mark.rotation_euler.z=rng.uniform(-.003,.003)
            mark.visible_shadow=False
        box('VERGE','Dust',((THRESHOLD+END)/2,s*(EDGE+VERGE_OUT)/2,SHOULDER_Z-.145),(RUN_LENGTH,VERGE_OUT-EDGE,.29),'B47B54')
        box('HORIZON','Land',(-900,s*(1800+VERGE_OUT)/2,PLAINS_Z-.285),(5000,1800-VERGE_OUT,.57),'B3946A')
        for x in EDGE_POSTS:
            box('VERGE','EdgeLight',(x,s*POST_Y,.158),(.17,.17,.34),'988253')
        for i in range(135):
            x,y=rng.uniform(-1270,770),s*rng.uniform(155,310)
            h=rng.uniform(4.7,9.)
            w=rng.uniform(5,22)
            box('HORIZON','Copse',(x,y,h*.406-.12),(w,8,h*.812),
                rng.choice(('606C54','757A5E','656F52','5E6756')))
            box('HORIZON','Crown',(x+w*.125,y,h*.8),(w*.66,6,h*.4),
                rng.choice(('839172','858F6E','7E885F')))
    for a,b in ((END,FIELD_X[0]),(FIELD_X[1],THRESHOLD)):
        box('HORIZON','End',((a+b)/2,0,-.32),(a-b,VERGE_OUT*2,.57),'BA8A68')
    for x,y in STANDS:
        box('HORIZON','Transport',(x,y,3),(32,3,3),'BCBEB9')
        box('HORIZON','Fin',(x+13,y,6.1),(4,.6,6),'9EA3A9')
    box('HORIZON','Chari',(RIVER_X,0,-.025),(180,2700,.01),'858988')
    swaths('A5A09A','898582','B8B1A5',.24,1.45)
    swaths('B47B54','855A3D','CA9663',.075,.16)
    swaths('B3946A','82764F','C19D6B',.04,.07)
    swaths('BA8A68','946044','C99B6D',.071,.124)
    # Small volume boxes showing where the tyre wake can be read. The
    # envelope is renewed for the duration of slip, then left behind.
    smoke=bpy.data.materials.new('BASE_Smoke')
    smoke.use_nodes=True
    nt=smoke.node_tree
    nt.nodes.clear()
    co=nt.nodes.new('ShaderNodeTexCoord')
    dist=nt.nodes.new('ShaderNodeVectorMath')
    dist.operation='DISTANCE'
    dist.inputs[1].default_value=(0,0,0)
    nt.links.new(co.outputs['Object'],dist.inputs[0])
    fade=nt.nodes.new('ShaderNodeMapRange')
    fade.inputs[1].default_value=.1
    fade.inputs[2].default_value=.49
    fade.inputs[3].default_value=2.7
    fade.inputs[4].default_value=0.
    nt.links.new(dist.outputs['Value'],fade.inputs[0])
    vol=nt.nodes.new('ShaderNodeVolumeScatter')
    vol.inputs['Color'].default_value=(.78,.84,.91,1)
    nt.links.new(fade.outputs[0],vol.inputs['Density'])
    nt.links.new(vol.outputs[0],nt.nodes.new('ShaderNodeOutputMaterial').inputs['Volume'])
    for s in (-1,1):
        for start,x in ((REAR,CONTACT_X),(FRONT,-PITCH*.5)):
            o=box('LIFE','Puff',(x,s*HALF_TRACK,.17),(1.,1.,1.),'A6A8A7',level())
            o.data.materials[0]=smoke
            def state(f):
                t=max(0,f-start)
                age=max(0,t-7)
                g=smooth(t/6)*(1-smooth(age/27))
                w=.001+g*(3.45+.55*age)
                h=.001+g*(.72+age*.064)
                return ((x+w*.32+age*3.42,s*(HALF_TRACK-.23)+age*.055,h*.39), (w,.001+g*1.82,h))
            for i in range(3):
                for j,path in enumerate(('location','scale')):
                    _keys(o,path,i,[(f,state(f)[j][i]) for f in range(start-1,start+36)])

def build_base():
    _actions.clear()
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.021
    sc.cycles.max_bounces=6
    sc.cycles.volume_bounces=1
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.transmission_bounces=5
    sc.cycles.transparent_max_bounces=10
    sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage=3840,2160,100
    sc.render.fps=FPS
    sc.render.fps_base=1.
    sc.render.compositor_device='CPU'
    sc.render.use_motion_blur=True
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=1.25
    sc.unit_settings.system='METRIC'
    sky.daylight(sc,SUN_EL,SUN_AZ,altitude_m=ALTITUDE,strength=1.15,turbidity=3.,sun_scale=SUN_SCALE,sky_scale=2.66,sun_disc=False)
    for name in (FIELD,LEVEL):
        o=bpy.data.objects.new(name,None)
        o.rotation_euler.z=YAW
        sc.collection.objects.link(o)
    _rig(sc)
    _proxies(sc)
    _reflected_strip(sc)
    for sid in FRAMES: _camera(sc,sid)
    setup_shot('S1')
