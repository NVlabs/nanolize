"""F | The length of a minute. The set is bolted to the aircraft.
Call sequence(owner) ONCE AFTER inserting keys dated in F frames (one through 727).
Leave shot-local animation alone. See the sightlines below.
"""
import math as m
import bpy
from mathutils import Vector, Matrix
import shared

FPS = 24
FRAMES = {'S1':112, 'S2':84, 'S3':147, 'S4':160, 'S5':112, 'S6':112, 'H':72}
START = {'S1':1, 'S2':113, 'S3':197, 'S4':344, 'S5':504, 'S6':616, 'H':656}
# H reuses the final 72 frames of the mount's motion under its own clock cue.
CLOCK_CUES = shared.CLOCK_CUES
H_CUES = ((1,12,7,25),)
CUT = CLOCK_CUES[1][0]
SHUTTER = 727
SCAN_PERIOD = (24.,264.)
# Metres from straight white nose tip, +X aft, +Y starboard, Z from tube axis.
FLOOR, CEILING = shared.FLOOR_Z, shared.LINER_Z
BORE, HEADROOM, RAD = shared.BORE, shared.HEADROOM, shared.BORE/2
XEND=(12.,45.5)
TRACK_PITCH=.527
TRACKS=tuple(i*TRACK_PITCH for i in (-1.5,-.5,.5,1.5))
FRAME_PITCH=.533
WINDOW_X, PLUGS, WINDOW_Z = shared.WINDOW_X, shared.PLUGS, shared.WINDOW_Z
WINDOW_W, WINDOW_H, WINDOW_R=shared.WINDOW_W,shared.WINDOW_H,shared.WINDOW_R
WINDOWS=tuple(x for i,x in enumerate(WINDOW_X) if i not in PLUGS)
CROWN_X=shared.CROWN_X
WELLS=tuple(round(d-.02,3) for d in shared.WELL_D) # cut diameters
CROWN_Z=1.386
QMC, IR, IAP, LANL=CROWN_X
ABER=WINDOW_X[27]
AIM_SIDE=(ABER,-1.261,WINDOW_Z)
# Nominal free distance between a rack flank and the rails on port.
AISLE=(-1.030,-.550)  # port kick panel to foot of the Paris carriage
SKIRT_TOP=-.566
# Ceiling harness centrelines. + and - Y. Clip to inner wall at R=1.315.
LOOM_Y, LOOM_Z = .876,.925
LOOM_D, LEAD_D = shared.FLIGHT_LOOM_D, shared.TEST_LEAD_D
# x0,x1,y0,y1,top. Open rack windows and AFT-facing seat back centres at floor.
BAYS=((26.2,27.5,.25,1.025,.63),(31.39,32.29,.36,1.025,.56),
      (33.63,34.36,.49,1.025,.46),(37.48,38.92,.62,1.025,.608),
      (42.4,43.35,-1.025,-.36,.43))
# Points on upper skin of five rack bays, in BAYS order
DROP_POINTS=((27.24,.919,.63),(31.68,.925,.56),(34.175,.91,.46),
             (38.79,.933,.608),(42.52,-.93,.43))
CAMERA_SOCKET=(38.42,.62,.282)
SEATS=((28.24,.56),(34.40,.73),(39.44,.58)) # base x, y, extends in +X by .64
# Queen Mary: front is port. Every face-on composition reads +X to the right.
L_X=(32.54,33.46)
FRONT, BACK = -.350,.445
L_TOP=.74
GUARD_X=(32.58,33.201)
GUARD_Z=(.036,.704)
GUARD_Y=-.345
CRYO=(32.744,-.125,.405)
SCAN=(33.115,-.265,.397) # centre of sliding mirror in green frame
SCAN_STROKE=.056 # total X excursion
PANEL_X=(33.208,33.438)
PANEL_Z=(.025,.706)
PANEL_Y=-.358
CLOCK=(33.304,-.393,.380)   # panel centre at face, glass looks toward -Y
DIGITS=(CLOCK[0],CLOCK[1]-.00208,CLOCK[2]+.019)
CLOCK_SIZE=shared.CLOCK_PLATE
METER=(33.304,-.37,.552)
# Front skins are exchanged at these rectangular cutouts, all in the same plane.
SLOT=(33.,FRONT,-.341)
SLOT_W,SLOT_H=.490,.140
TAPE_X=(32.666,33.334)
TAPE_Z=(-.562,-.253)
DECK_Z=-.423
REEL_R=.1325
REEL_TOP=-.394
REELS=((32.864,-.097,REEL_TOP),(33.136,-.097,REEL_TOP))
WIND=((.105,.058),(.088,.082))
TAPE_SPEED=.1905
TAPE_WIDTH=.00635
VU=((33.047,-.314,-.390),(33.117,-.314,-.390))
# The return is in the dark air over the deck. Leave this strip unobstructed.
RETURN_YZ=(.093,-.302)
RETURN_X=(32.75,33.21)
PLOT_X=(33.056,33.341)
PLOT_Z=(-.241,-.039)
INK=(33.135,-.387,-.151)
CHART_SPEED=.006
GRIP=(32.974,-.450,-.159)
GRIP_R=.028
WRIST=(32.852,-.578,-.114)
WATCH_NORMAL=tuple(Vector((.373,-.755,.54)).normalized())
CABLE_PIN=(33.038,-.357,-.044)
# Paris. Face the FIRST surface of the silver mirror towards both clover and lens.
CLOVER=(IR,0.,CROWN_Z)
MIRROR=(IR,0.,.888)
MIRROR_R=.166
REFLECT_EYE=(34.69,.694,.676)
def bisector(point, obj, eye):
    return ((Vector(obj)-Vector(point)).normalized()+(Vector(eye)-Vector(point)).normalized()).normalized()
MIRROR_N=tuple(bisector(MIRROR,CLOVER,REFLECT_EYE))
VESSEL=(35.63,.106,.327)
# IAP. Local -Z follows this axis. Camera box centres one metre below the pivot.
PIVOT=(38.,0.,1.143)
TUBE_R=.076
TUBE_EARLY=(.42,.13,-m.sqrt(1-.42**2-.13**2))
TUBE_LATE=(.05,.095,-m.sqrt(1-.05**2-.095**2))
SELECTOR=tuple(a+b for a,b in zip(PIVOT,TUBE_LATE))
GATE=(38.18,-.068,.116) # 6x6 port-side camera back
SERVO=(41.5,0,1.04)
CRT=(41.15,-.38,.302)

def ut_seconds(f):
    """Continuous time of day in seconds at F frame f. Jumps across the edit."""
    first,hour,minute,second=CLOCK_CUES[0 if f<CUT-.5 else 1]
    return hour*3600 + minute*60 + second + (f-first)/FPS

def scan_phase(f):
    """Cam angle in radians, in F time. Late carriage has a long stroke in S6."""
    if f<CUT-.5:
        return m.tau*(f-1)/SCAN_PERIOD[0]
    return m.tau*((f-START['S6']+1)/SCAN_PERIOD[1]-.16)

def reel_angle(f,side):
    """Unwrapped positive Z rotation. side=0 left, 1 right. Add individual phase."""
    t=min(f,CUT-.5)
    return TAPE_SPEED/FPS*(t/WIND[0][side]+(f-t)/WIND[1][side])

def sequence(owner):
    """Tag a native action on e.g. an Object, Key, Light or node tree, in F time.
    setup_shot shifts it once for each edit. No drivers or handlers.
    """
    anim=owner.animation_data
    if anim is None or anim.action is None:
        raise ValueError('Insert F keys before calling base.sequence(owner)')
    anim.action['F_first']=1
    return owner

def action_curves(action):
    """Include all 4.5 slots. An object and its light data often share an action."""
    if not action.layers:
        yield from action.fcurves
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves

def _align(frame):
    for act in bpy.data.actions:
        if 'F_first' not in act: continue
        offset=act['F_first']-frame
        if not offset: continue
        for fc in action_curves(act):
            for p in fc.keyframe_points:
                p.co_ui=(p.co.x+offset,p.co.y)
            fc.update()
        act['F_first']=frame

def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    if sid=='H' and 'CAM_H' not in bpy.data.objects:
        _cameras('H')
    sc.camera=bpy.data.objects['CAM_'+sid]
    sc.frame_start,sc.frame_end=1,FRAMES[sid]
    _align(START[sid])
    for prefix,hidden in [('UT_F.',sid=='H'),('UT_H.',sid!='H')]:
        for ob in bpy.data.objects:
            if ob.name.startswith(prefix): ob.hide_render=ob.hide_viewport=hidden
    sc.frame_set(1)

# lens, iris, then keys (frame, eye, aim, point of critical focus).
# London and tape tracks clear the operator's wrist, the steering mirror is specular.
PATHS={
 'S1':(28,5.6,[
    (1,(34.47,-.734,.49),(32.59,-.774,.207),(31.474,-1.27,.31)),
    (55,(33.932,-.887,.458),(32.925,-.57,.289),SCAN),
    (91,(33.467,-1.037,.45),(33.068,-.339,.363),SCAN),
    (112,(33.365,-1.064,.450),(33.102,-.342,.37),DIGITS)]),
 'S2':(32,7.1,[
    (1,(34.55,.606,.586),(35.58,-.024,1.084),CLOVER),
    (43,REFLECT_EYE,(35.654,.046,.866),(35.878,-.324,.987)),
    (84,(34.77,.676,.718),(35.704,.134,.741),MIRROR)]),
 'S3':(56,8,[
    (1,(33.042,-1.019,.139),(32.868,-.481,-.137),WRIST),
    (59,(33.066,-1.008,.095),(32.929,-.425,-.145),GRIP),
    (104,(33.091,-1.022,.039),(33.036,-.408,-.163),INK),
    (147,(33.124,-1.092,-.025),(33.041,-.368,-.202),(33.004,-.179,-.394))]),
 'S4':(44,11,[
    (1,(32.717,-.865,-.196),(32.995,-.13,-.386),(32.868,-.164,-.395)),
    (79,(32.873,-.800,-.194),(33.0,-.133,-.39),(32.965,-.155,-.394)),
    (160,(33.105,-.582,-.215),(33.039,-.148,-.422),(33.087,-.187,-.395))]),
 'S5':(27,5.6,[
    (1,(36.501,-.868,.101),(38.064,-.169,.589),(38.01,.04,.70)),
    (49,(36.91,-.807,.117),(38.085,-.066,.383),SELECTOR),
    (112,(37.512,-.669,.148),(38.074,-.049,.165),GATE)]),
 'S6':(72,10,[
    (1,(33.022,-1.091,.486),(33.196,-.341,.391),SCAN),
    (46,(33.105,-1.01,.468),(33.22,-.353,.392),SCAN),
    (78,(33.169,-.929,.446),(33.257,-.373,.393),DIGITS),
    (112,(33.203,-.879,.431),(33.28,-.386,.380),DIGITS)]),
 'H':(94,11,[(1,(33.288,-.745,.419),(33.303,-.394,.395),DIGITS),
            (72,(33.295,-.736,.415),(33.304,-.394,.396),DIGITS)])}

def _cameras(only=None):
    for sid,(f,stop,keys) in PATHS.items():
        if only and sid!=only: continue
        data=bpy.data.cameras.new('CAM_'+sid)
        cam=bpy.data.objects.new(data.name,data)
        bpy.context.scene.collection.objects.link(cam)
        data.sensor_fit='HORIZONTAL'
        data.sensor_width=36
        data.clip_start=.006
        data.clip_end=1.2e6
        data.lens=f
        data.dof.use_dof=True
        data.dof.aperture_fstop=stop
        data.dof.aperture_blades=8
        prev=None
        for frame,eye,aim,focus in keys:
            direction=(Vector(aim)-Vector(eye)).normalized()
            cam.location=eye
            q=direction.to_track_quat('-Z','Y')
            cam.rotation_euler=q.to_euler('XYZ',prev) if prev else q.to_euler()
            prev=cam.rotation_euler.copy()
            cam.keyframe_insert(data_path='location',frame=frame)
            cam.keyframe_insert(data_path='rotation_euler',frame=frame)
            data.dof.focus_distance=(Vector(focus)-Vector(eye)).dot(direction)
            data.keyframe_insert(data_path='dof.focus_distance',frame=frame)

def _clock():
    for which in ('F','H'):
        pfx='UT_'+which
        kwargs={} if which=='F' else dict(cues=H_CUES,last_frame=FRAMES['H'])
        shared.ut_clock(CLOCK,prefix=pfx,**kwargs)
        for mat in bpy.data.materials:
            if mat.name.startswith(pfx+'.lamp'):
                mat.name='UT_EMIT_'+mat.name
                if which=='F' and mat.node_tree.animation_data: sequence(mat.node_tree)

def _ambient():
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new('BASE_Twilight')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.042,.055,.087,1)
    bg.inputs[1].default_value=1.
    # Aircraft stays still. Rotate true vertical and north back to cabin coordinates.
    q=(Matrix.Rotation(m.radians(-190),3,'Z') @ Matrix.Rotation(m.radians(1.5),3,'Y')).inverted()
    shared.horizon(prefix='Air',phase='middle',rotation=q.to_euler())
    shared.crown(prefix='Roof',interior=True)
    _clock()
    wing=shared._Build('BASE_Wing',(0,0,0),(0,0,0),'BelowSill')
    for sign in (1,-1):
        v=[]; faces=[]
        for j in range(55):
            y=1.435+j*.21
            a=shared._wing_le(y)
            for i in range(31):
                x=a+(shared._wing_te(y)-a)*(i/30)**2
                v.append((x,sign*y,shared._wing_z(x,y)))
                k=j*31+i
                if j*i: faces.append((k-32,k-31,k,k-1)[::sign])
        wing.mesh('Skin',v,faces,'white',True)
    # Broad luminous sky above the roof glass, no solar image. Retain in look.
    wash=_mat('BASE_EMIT_Zenith','#CDDEFF',power=2.4)
    for x,d in zip(CROWN_X,WELLS):
        wing.box('SkyOverWell',(x,0,1.50),(d+.25,d+.25,.004),wash)
    # Fallback lighting. look.apply can remove BASE_LAMP_* as a group.
    for x,y,z,tx,ty,tz,w,size in [
        (32.07,-1.165,.37,33.,-.345,.08,2.3,.55),
        (33.647,-1.126,.498,32.99,-.310,.17,1.88,.38),
        (30.92,-1.125,.314,30.32,-.455,.1,.29,.32),
        (27.8,-1.157,.364,27,.2,.35,1.7,.56),
        (34.76,.91,.655,35.58,0,.71,2.35,.48),
        (35.44,-.005,1.206,35.59,0,.52,1.7,.24),
        (37.81,-1.17,.418,38,0,.24,4.4,.32),
        (38.48,-1.108,.337,38.118,-.094,.17,4.8,.16),
        (38.52,.31,1.078,38,0,.19,4.6,.35),
        (37.45,-.484,.815,38.08,-.06,.10,1.2,.14),
        (38.29,-.86,.413,38.03,-.07,.145,2.0,.12),
        (41.49,-.07,1.198,41.5,0,.3,.84,.24),
        (40.51,-1.12,.361,41.24,-.32,.44,.81,.226),
        (33,0,1.205,33,-.09,.06,1.2,.24),
        (32.86,-.63,.293,32.78,-.18,.367,.28,.25)]:
        lamp=_area('BASE_LAMP_Rim',(x,y,z),(tx,ty,tz),w,size,.14,(.57,.766,1.))
        if z>1.175 or x in (33.647,37.81): lamp.visible_glossy=False

def _area(name,at,aim,w,width,height,col,collection=None):
    d=bpy.data.lights.new(name,'AREA')
    ob=bpy.data.objects.new(name,d)
    (collection or bpy.context.scene.collection).objects.link(ob)
    d.energy=w; d.shape='RECTANGLE'; d.size=width; d.size_y=height; d.color=col
    ob.location=at
    ob.rotation_euler=(Vector(aim)-Vector(at)).to_track_quat('-Z','Y').to_euler()
    return ob

def _mat(name,hx,metal=.0,rough=.4,power=0.):
    ma=bpy.data.materials.new(name)
    ma.use_nodes=True
    p=ma.node_tree.nodes.get('Principled BSDF')
    ma.diffuse_color=shared._linear(hx)
    p.inputs['Base Color'].default_value=ma.diffuse_color
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if power:
        p.inputs['Emission Color'].default_value=ma.diffuse_color
        p.inputs['Emission Strength'].default_value=power
        ma.cycles.emission_sampling='NONE'
    return ma

# Temporary masses go into removable collections, including any practical lights.
class _P(shared._Build):
    def __init__(self,pid):
        self.collection=bpy.data.collections.new('PROXY_'+pid)
        bpy.context.scene.collection.children.link(self.collection)
        self.pid=pid
        super().__init__('BLOCK_'+pid,(0,0,0),(0,0,0),'Locator')
    def _add(self,name,data,parent):
        o=bpy.data.objects.new(self.prefix+'_'+name,data)
        self.collection.objects.link(o)
        o.parent=parent or self.root
        return o
    def slab(self,name,x0,x1,y0,y1,z0,z1,mat='rack',b=.002):
        return self.box(name,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0),mat,b)
    def disc(self,name,pos,n,r,h,mat):
        a=Vector(pos); v=Vector(n).normalized()
        return self.rod(name,a-h*v,a,r,mat,72)
    def area(self,name,*args):
        return _area(self.pid+'_LAMP_PROXY_'+name,*args,collection=self.collection)

def _key(obj,path,keys,linear=False):
    for f,v in keys:
        setattr(obj,path,v)
        obj.keyframe_insert(data_path=path,frame=f)
    sequence(obj)
    if linear:
        for c in action_curves(obj.animation_data.action):
            if c.data_path==path:
                for p in c.keyframe_points: p.interpolation='LINEAR'

def _cabin():
    from mathutils.geometry import tessellate_polygon
    p=_P('LINER')
    def path(coords):
        return [Vector((x,y,0)) for x,y in coords]
    def skin(name,outer,holes,fn):
        rings=[path(outer)]+[path(h[::-1]) for h in holes]
        ff=tessellate_polygon(rings)
        p.mesh(name,[fn(v.x,v.y) for ring in rings for v in ring],ff,'lining')
    x0,x1=XEND
    # Crown cut-outs and the two bands of glass.
    a=m.sqrt(RAD**2-CEILING**2)
    skin('Lid',[(x0,-a),(x1,-a),(x1,a),(x0,a)],
         [[(x+d*.5*m.cos(m.tau*j/72),d*.5*m.sin(m.tau*j/72)) for j in range(72)] for x,d in zip(CROWN_X,WELLS)],
         lambda x,y:(x,y,CEILING))
    for sign in (-1,1):
        z0,z1=.18,.474
        def side(x,z):
            return (x,sign*m.sqrt(RAD**2-z*z),z)
        h=[shared._perimeter(x,WINDOW_Z,WINDOW_W,WINDOW_H,WINDOW_R) for x in WINDOWS]
        skin('Band',[(x0,z0),(x1,z0),(x1,z1),(x0,z1)],h,side)
        for loop in h:
            # Very shallow returns keep the grazing sightline open.
            p.line('Seal',[side(x,z) for x,z in loop],.009,'gasket',True)
        for lo,hi in [(FLOOR,z0),(z1,CEILING)]:
            pts=[]
            for j in range(17):
                z=lo+(hi-lo)*j/16
                pts.extend([side(x0,z),side(x1,z)])
            p.mesh('Curve',pts,[(i,i+1,i+3,i+2) for i in range(0,32,2)],'lining',True)
        for x in (x0,x1):
            if sign<0:p.box('End',(x,0,.26),(.04,2.635,1.96),'rubber')
        p.box('DarkStrip',(28.75,.675*sign,1.101),(33.48,.098,.069),'seam')
        p.box('Kick',(28.75,1.064*sign,(FLOOR+SKIRT_TOP)*.5),(33.5,.068,SKIRT_TOP-FLOOR),'gasket')
    for l,r in zip((x0,33.25,35.86,38.25,41.75),(32.75,35.14,37.75,41.25,x1)):
        p.slab('Spine',l,r,-.05,.05,1.228,1.24,'rack')
    p=_P('TRACKS')
    p.slab('Floor',x0,x1,-1.101,1.101,FLOOR-.05,FLOOR,'rubber')
    for y in TRACKS:
        p.box('Track',(28.75,y,FLOOR),(33.5,.03,.005),'alloy')
    for x,y in SEATS:
        p.box('Back',(x+.058,y,-.149),(.115,.445,1.108),'rubber',.043)
        p.box('Cushion',(x+.31,y,-.295),(.5,.445,.13),'seam',.045)
        for s in (-1,1):
            p.line('Belt',[(x+.121,y+.135*s,.282),(x+.137,y+.083*s,-.156),(x+.24,y+.12*s,-.214)],.026,'ink')
    p=_P('RACKS')
    for x0,x1,y0,y1,top in BAYS:
        p.slab('Bay',x0,x1,y0,y1,FLOOR,top,'rack',.019)
        for i in range(4):
            z=top-.16-i*.21
            p.box('Door',((x0+x1)/2,y0,z),(x1-x0-.1,.013,.198),'steel',.004)
    p=_P('LOOMS')
    for s in (-1,1):
        for j in range(3):
            p.line('Harness',[(12+i*.334,s*(LOOM_Y-.028*j),LOOM_Z-.019*(i%2)) for i in range(101)],.011,'loom' if j==0 else 'testlead')
    for x,y,z in DROP_POINTS:
        s=1 if y>0 else -1
        p.line('Drop',[(x-.07,s*.867,.931),(x+.055,s*.98,.661),(x,y,z)],.02,'testlead')
    p=_P('SIDE')
    p.slab('Bench',30.01,30.83,-1.026,-.527,FLOOR,-.12)
    p.box('Cloth',(ABER,-.889,.156),(.522,.788,.35),'paper',.07).rotation_euler.x=-.397
    p.disc('Filter',AIM_SIDE,(0,-1,.5),.065,.30,'gasket')

def _london():
    p=_P('LONDON')
    p.slab('Base',*L_X,FRONT+.012,BACK,FLOOR,-.564)
    p.slab('CaseRear',*L_X,.145,BACK,-.564,.02)
    for x0,x1 in [(32.54,TAPE_X[0]),(TAPE_X[1],33.46)]:
        p.slab('LowSide',x0,x1,FRONT,.145,-.564,-.253,'rack')
    p.slab('Bulk',*L_X,FRONT+.005,.145,-.253,.027,'seam')
    p.slab('Cap',*L_X,FRONT,BACK,.706,L_TOP)
    for x0,x1 in [(L_X[0],GUARD_X[0]),(33.441,L_X[1])]:
        p.slab('Channel',x0,x1,FRONT,BACK,.027,.706)
    p.slab('GuardRear',32.58,33.438,.355,.445,.027,.706,'steel')
    for x in (32.57,33.427):
        p.line('Pull',[(x,-.35,-.22),(x,-.394,-.208),(x,-.394,-.051),(x,-.35,-.042)],.008,'chrome')
    p.slab('Head',32.826,33.174,-.160,.16,.74,1.067,'white',.016)
    p.disc('Port',(33,-.161,.914),(0,-1,0),.126,.01,'ink')
    p.disc('UpperMirror',(33,-.17,.914),(0,-1,0),.115,.006,'chrome')
    p.disc('Stop',(33,0,1.11),(0,0,1),.095,.043,'steel')
    gold=_mat('BLOCK_Brass','#E4B573',.78,.24)
    green=_mat('BLOCK_Green','#41603B',.4)
    p.disc('Brass',(32.744,-.125,.598),(0,0,1),.10,.374,gold)
    for z in (.28,.522,.615):p.disc('Band',(32.744,-.125,z),(0,0,1),.117,.022,gold)
    p.slab('BlackBox',32.86,33.005,-.252,.19,.056,.348,'ink')
    p.slab('Drive',33.012,33.191,-.296,.005,.19,.270,'steel')
    for z in (.305,.488):
        p.box('GreenRail',(33.112,-.202,z),(.183,.136,.017),green,.002)
    p.box('Upright',(33.025,-.184,.392),(.016,.114,.192),green,.002)
    p.box('BrightRod',(33.115,-.191,.397),(.173,.022,.016),'alloy',.002)
    guard=_mat('BLOCK_Perspex','#768794',.23,.23)
    guard.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.048
    p.slab('Window',*GUARD_X,GUARD_Y,GUARD_Y+.003,*GUARD_Z,guard,.0009)
    for gx in GUARD_X:
        p.box('Riser',(gx,GUARD_Y,.37),(.011,.013,.662),'rack',.0018)
        for gz in (.076,.662):
            p.disc('Nut',(gx,GUARD_Y-.01,gz),(0,-1,0),.006,.005,'steel')
    car=p.empty('Cam')
    car.location=SCAN
    glass=p.disc('Scanner',(0,0,0),(-.768,-.63,.10),.052,.017,'alloy')
    glass.parent=car
    p.disc('Facing',(-.002,-.0018,.0003),(-.768,-.63,.10),.043,.005,'chrome').parent=car
    p.box('Stage',(.02,.018,-.042),(.04,.074,.06),green,.002,parent=car)
    p.box('Sled',(.011,.012,-.082),(.089,.064,.015),'alloy',.002,parent=car)
    p.rod('Driven',(-.03,.010,-.066),(.055,.01,-.066),.005,'steel',parent=car)
    pos=[(f,(SCAN[0]+.5*SCAN_STROKE*m.sin(scan_phase(f)),*SCAN[1:]))
         for f in [*range(-2,CUT,3),CUT-.7,CUT-.3,*range(CUT+4,880,6)]]
    _key(car,'location',pos)
    eccentric=p.empty('DriveCam',(33.136,-.304,.306))
    p.rod('CamFace',(0,.009,0),(0,0,0),.030,'steel',48,parent=eccentric)
    p.rod('Follower',(0,.001,.020),(0,-.008,.020),.006,'alloy',24,parent=eccentric)
    _key(eccentric,'rotation_euler',[(f,(0,scan_phase(f),0)) for f in (-2,CUT-.7,CUT-.3,880)],True)
    p.line('Flex',[(32.59,-.256,.675),(32.936,-.162,.622),(33.033,-.204,.615),(33.114,-.178,.501)],.011,'loom')
    p=_P('PANEL')
    p.slab('Console',*PANEL_X,PANEL_Y,.17,*PANEL_Z,'rack',.006)
    p.box('Gauge',METER,(.14,.025,.078),'ink',.003)
    p.box('Light',(33.304,-.384,.552),(.12,.003,.055),_mat('PANEL_EMIT_PROXY','#FFB262',power=.37))
    needle=p.box('Needle',(33.302,-.386,.551),(.0016,.001,.049),'rubber')
    _key(needle,'rotation_euler',[(f,(0,-.29+.23*m.sin(f*.31)+.078*m.sin(f*.825),0))
                                  for f in range(0,842,3)])
    for x in (33.261,33.310,33.359):
        p.disc('Gain',(x,-.393,.197),(0,-1,0),.018,.04,'rubber')
    p.area('Warm',(33.304,-.402,.557),(33.08,-.46,.36),.25,.11,.036,(1.,.34,.107))
    p=_P('CHART')
    p.slab('Tray',*PLOT_X,-.379,-.35,*PLOT_Z,'steel',.006)
    p.slab('Paper',33.07,33.282,-.383,-.38,-.223,-.061,'paper',.0003)
    # Key a few moving proxies to check camera overlap and the cut to the deck.
    def nib(f):
        return .009*m.sin(f*.431)+.005*m.sin(f*.175)+.0018*m.cos(f*.93)
    p.box('LowerBar',(33.175,-.390,-.223),(.214,.023,.015),'gasket',.005)
    pen=p.empty('Pen')
    p.rod('Stylus',INK,(33.28,-.399,-.131),.004,'chrome',parent=pen)
    p.rod('Tip',INK,(33.135,-.402,-.151),.002,'ink',parent=pen)
    _key(pen,'location',[(f,(nib(f),0,0)) for f in range(0,842,2)])
    # Scroll an ink history between the nib and the roller.
    points=[]
    for i in range(67):
        points.append((33.135+nib(197-i*4),-.3838,-.151-i*.001))
    line=p.line('Trace',points,.00062,'navy')
    for i,pt in enumerate(line.data.splines[0].points):
        for f in range(195,351,2):
            pt.co.x=33.135+nib(f-4*i)
            pt.keyframe_insert(data_path='co',index=0,frame=f)
    sequence(line.data)
    p=_P('HAND')
    wheel=p.empty('Thumbwheel',GRIP)
    p.disc('Crank',(0,0,0),(0,-1,0),GRIP_R,.104,'rubber').parent=wheel
    p.disc('Knurl',(0,-.009,0),(0,-1,0),.023,.009,'alloy').parent=wheel
    p.box('Index',(.015,-.0095,0),(.012,.002,.002),'ink',.0002,parent=wheel)
    _key(wheel,'rotation_euler',[(222,(0,-.51,0)),(272,(0,.039,0)),(296,(0,-.031,0))])
    skin=_mat('BLOCK_Hand','#AB6748',rough=.7)
    p.rod('Cuff',(32.553,-.717,-.213),(32.731,-.614,-.164),.068,'navy',32,.047)
    p.box('Silhouette',(32.361,-.675,-.248),(.355,.411,.803),'ink',.115)
    p.rod('Sleeve',(32.397,-.769,.026),(32.555,-.717,-.212),.083,'navy',32,.068)
    p.rod('Nape',(32.31,-.55,.114),(32.447,-.491,.285),.109,'rubber',32,.117)
    p.rod('Arm',(32.731,-.614,-.164),(32.934,-.474,-.144),.048,skin,32,.035)
    p.box('Palm',(32.917,-.475,-.15),(.087,.061,.082),skin,.023)
    for j in range(4):
        p.rod('Finger',(32.925,-.469,-.183+j*.016),(32.984,-.471,-.181+j*.016),.010,skin)
    thumb=p.rod('Thumb',(32.901,-.5,-.125),(32.986,-.445,-.126),.0145,skin)
    rest=thumb.rotation_euler.copy()
    _key(thumb,'rotation_euler',[(f,(rest.x,rest.y+turn,rest.z)) for f,turn in
                                 [(220,-.11),(270,.047),(301,.015)]])
    dial=p.empty('Time',WRIST)
    dial.rotation_euler=Vector(WATCH_NORMAL).to_track_quat('Z','Y').to_euler()
    p.box('Strap',(0,0,-.016),(.018,.081,.01),'rubber',.003,parent=dial)
    p.rod('Watch',(0,0,-.017),(0,0,0),.02,'alloy',48,parent=dial)
    p.rod('Dial',(0,0,0),(0,0,.0005),.0175,'paper',48,parent=dial)
    for i in range(12):
        a=i*m.tau/12
        p.box('Hour',(.015*m.cos(a),.015*m.sin(a),.00064),(.0024,.00075,.00015),'ink',parent=dial).rotation_euler.z=a
    for label,period,reach,gauge,dz in [('Hours',43200,.009,.0017,.00088),
                                        ('Minutes',3600,.0136,.0011,.00135),
                                        ('Seconds',60,.0155,.00055,.0018)]:
        pivot=p.empty(label,parent=dial)
        tail=.005 if period==60 else .001
        p.box('Blade',(0,(reach-tail)*.5,dz),(gauge,reach+tail,.0003),'red' if period==60 else 'ink',parent=pivot)
        start=0 if period==43200 else 36000
        _key(pivot,'rotation_euler',[(f,(0,0,-m.tau*(ut_seconds(f)-start)/period))
                                     for f in (0,CUT-.7,CUT-.3,845)],True)
    cord=p.line('Cable',[CABLE_PIN,(33.05,-.403,-.107),(33.041,-.441,-.155),(33.,-.427,-.168)],.004,'loom')
    for index,at in [(1,(33.029,-.39,-.09)),(2,(33.016,-.418,-.134))]:
        pt=cord.data.splines[0].points[index]
        pt.keyframe_insert(data_path='co',frame=234)
        pt.co=(*at,1)
        pt.keyframe_insert(data_path='co',frame=296)
    sequence(cord.data)

def _slot():
    p=_P('TAPE')
    paint=_mat('BLOCK_Blue','#A8B6C3',.20,.355)
    rim=_mat('BLOCK_Reel','#D9DBD5',.73,.27)
    x,y,z=SLOT
    a,b=x-SLOT_W/2,x+SLOT_W/2
    lo,hi=z-SLOT_H/2,z+SLOT_H/2
    for u,v in [(TAPE_X[0],a),(b,TAPE_X[1])]:
        p.slab('Jamb',u,v,y,y+.007,*TAPE_Z,paint,.0017)
    for u,v in [(TAPE_Z[0],lo),(hi,TAPE_Z[1])]:
        p.slab('Sill',a,b,y,y+.007,u,v,paint,.0017)
    for xx in (32.718,33.282):
        for zz in (-.301,-.397,-.532):
            p.disc('Screw',(xx,y-.002,zz),(0,-1,0),.004,.003,'steel')
    p.box('Latch',(x,y-.007,lo-.024),(.018,.011,.042),'rubber',.005)
    p.slab('Chassis',32.693,33.307,-.34,.116,-.514,DECK_Z,_mat('BLOCK_BlackDeck','#30333A',.15,.68))
    p.slab('Top',32.672,33.328,-.341,.114,-.266,-.254,'steel')
    p.slab('End',32.672,33.328,.11,.126,-.516,-.265,'rubber')
    for j,(xx,yy,zz) in enumerate(REELS):
        root=p.empty('Turn')
        offset=j*1.04
        _key(root,'rotation_euler',[(f,(0,0,offset+reel_angle(f,j)))
                                     for f in (0,CUT-.7,CUT-.3,880)],True)
        root.location=(xx,yy,zz)
        tape=p.disc('Oxide',(xx,yy,zz-.005),(0,0,1),WIND[0][j],.015,'dark')
        val=WIND[1][j]/WIND[0][j]
        _key(tape,'scale',[(343.3,(1,1,1)),(343.7,(val,val,1))])
        def turn(ob):
            ob.parent=root
            return ob
        turn(p.disc('Hub',(0,0,.003),(0,0,1),.045,.024,rim))
        turn(p.disc('Lock',(0,0,.013),(0,0,1),.023,.013,'rubber'))
        for j2 in range(6):
            t=j2*m.tau/6
            turn(p.box('Spoke',(.082*m.cos(t),.082*m.sin(t),-.002),(.095,.024,.003),rim,.0014)).rotation_euler.z=t
        turn(p.line('Lip',[(.1285*m.cos(j*m.tau/96),.1285*m.sin(j*m.tau/96),-.003) for j in range(96)],.004,rim,True))
    p.box('Shield',(32.915,-.294,-.4),(.141,.079,.046),'gasket',.006)
    for xx in (32.798,33.206):
        p.disc('Capstan',(xx,-.283,-.382),(0,0,1),.011,.041,'chrome')
    p.line('Thread',[(32.77,-.15,-.408),(32.798,-.294,-.408),(33.206,-.294,-.408),(33.213,-.132,-.408)],.003,'dark')
    glow=_mat('TAPE_EMIT_PROXY_VU','#FFB670',power=.295)
    pilot=_mat('TAPE_EMIT_PROXY_TX','#FF1814',power=7.4)
    for i,(xx,yy,zz) in enumerate(VU):
        p.box('VU',(xx,yy+.004,zz),(.067,.019,.040),'rubber',.004)
        p.box('Scale',(xx,yy-.006,zz),(.055,.001,.032),glow,.0007)
        needle=p.box('Needle',(xx-.005,yy-.007,zz),(.001,.001,.029),'dark')
        _key(needle,'rotation_euler',[(f,(0,-.21+.14*m.sin(f*.51+i*4)+.13*m.cos(f*.218+i),0))
                                      for f in range(0,842,2)])
        p.disc('Hot',(xx,yy-.009,zz-.009),(0,-1,0),.0016,.003,pilot)
    p.area('Return',(33.,-.15,-.29),(33.,-.14,-.42),.078,.458,.121,(.69,.75,.88))
    p.area('VU',(33.09,-.325,-.35),(33.077,-.166,-.412),.047,.115,.029,(1.,.336,.097))

def _aft():
    p=_P('PARIS')
    p.slab('Mount',35.14,35.98,AISLE[1],.428,FLOOR,.097)
    p.slab('Carriage',35.065,35.88,-.364,.411,.097,.186,'white')
    copper=_mat('BLOCK_Copper','#CC8054',.69,.25)
    p.disc('Vessel',(35.63,.106,.566),(0,0,1),.148,.382,copper)
    p.disc('Lid',(35.63,.106,.608),(0,0,1),.076,.058,copper)
    for s in (-1,1):
        x=IR+s*.264+.075
        p.rod('Bracket',(x,-.17,.15),(x,-.251,.742),.034,'white')
        p.rod('Boss',(x,-.251,.742),(IR+.068,-.036,.816),.021,'alloy')
    p.line('Hose',[(35.736,.166,.523),(35.872,.175,.65),(35.977,.192,.664),(36.02,.276,.61),(35.994,.327,.489),(35.858,.342,.249),(35.735,.341,.151)],.036,'paper')
    n=Vector(MIRROR_N)
    rocker=p.empty('Steer',MIRROR)
    p.disc('Cell',-n*.009,n,MIRROR_R+.017,.058,'steel').parent=rocker
    p.disc('Surface',(0,0,0),n,MIRROR_R,.012,_mat('BLOCK_Silver','#E5E7E6',1.,.018)).parent=rocker
    _key(rocker,'rotation_euler',[(102,(-.021,.022,.006)),(155,(0,0,0)),(214,(.015,-.017,-.005))])
    _key(rocker,'location',[(f,(IR+d,0,MIRROR[2])) for f,d in ((108,-.009),(155,0),(207,.010))])
    p=_P('CAMERA')
    for sign in (-1,1):
        p.box('Pad',(38,sign*.13,1.062),(.32,.106,.12),'paper',.031)
        p.box('Rail',(38,sign*.202,1.179),(.51,.061,.096),'steel',.011)
    root=p.empty('Gimbal',PIVOT)
    _key(root,'rotation_quaternion',[(343.3,Vector((0,0,-1)).rotation_difference(Vector(TUBE_EARLY))),
                                     (343.7,Vector((0,0,-1)).rotation_difference(Vector(TUBE_LATE)))])
    root.rotation_mode='QUATERNION'
    def follow(o):
        o.parent=root
        return o
    follow(p.rod('Tube',(0,0,-.811),(0,0,.041),TUBE_R,'ink',64))
    follow(p.box('Camera',(0,0,-1),(.407,.32,.484),'ink',.029))
    follow(p.box('Back',(.129,-.184,-1),(.146,.053,.134),'alloy',.022))
    follow(p.box('6x6',(.129,-.215,-1),(.078,.011,.078),'rubber',.009))
    pin=follow(p.disc('Release',(.112,-.184,-.92),(0,0,1),.008,.02,'chrome'))
    _key(pin,'location',[(f,(.112,-.184,z)) for f,z in
                         [(SHUTTER-5,-.92),(SHUTTER,-.929),(SHUTTER+4,-.92)]])
    follow(p.disc('Selector',(-.071,-.171,-.994),(0,-1,0),.076,.018,'alloy'))
    follow(p.disc('Recess',(-.071,-.173,-.994),(0,-1,0),.065,.003,'rubber'))
    index=follow(p.empty('Indicator',(-.071,-.179,-.994)))
    p.box('Mirror',(0,0,0),(.084,.024,.012),'chrome',.002,parent=index).rotation_euler.x=.89
    p.box('Fiducial',(.061,0,0),(.052,.018,.023),'rack',.005,parent=index)
    p.box('Line',(.071,-.009,0),(.022,.002,.003),'white',.0004,parent=index)
    _key(index,'rotation_euler',[(548,(0,-1.31,0)),(586,(0,.066,0)),(602,(0,0,0))])
    for s in (-1,1):
        follow(p.rod('Handle',(-.24,s*.173,-1.19),(-.24,s*.173,-1.029),.022,'rubber'))
        follow(p.rod('Spur',(-.24,s*.173,-1.145),(-.161,s*.138,-1.145),.016,'steel'))
    p.line('Wire',[(38.212,.24,.016),(38.289,.432,-.173),(38.324,.586,-.157),CAMERA_SOCKET],.009,'loom')
    p=_P('ALAMOS')
    p.slab('ServoRack',41.052,41.926,-.342,.373,FLOOR,.677)
    p.disc('Finder',(41.5,0,.96),(0,0,1),.079,.29,'ink')
    p.disc('Mirror',SERVO,(-.64,0,.78),.11,.022,'chrome')
    p.box('Hood',CRT,(.225,.103,.172),'ink',.014).rotation_euler.z=-1.06
    p.box('Display',(41.102,-.407,.302),(.171,.012,.118),_mat('ALAMOS_EMIT_PROXY','#BECD9A',power=.16),.005).rotation_euler.z=-1.06

def _life():
    p=_P('LIFE')
    c=(.55,.8,1.)
    # Rough indication for look and camera tests. LIFE replaces these.
    g=p.area('Guard',(33.13,-.641,.50),(33.11,-.21,.384),.010,.017,.151,c)
    g.data.spread=.11
    _key(g,'location',[(f,(gx,-.641,.50)) for f,gx in
         [(1,32.77),(42,32.925),(99,33.149),(122,33.10),(616,33.045),(731,33.161)]])
    _key(g.data,'energy',[(1,.021),(89,.030),(150,.00),(573,0.),(616,.013),(684,.015),(731,.004)])
    a=p.area('Fingers',(32.963,-.715,.021),(32.969,-.46,-.151),.022,.009,.127,c)
    b=p.area('Glint',(32.94,*RETURN_YZ),(32.952,-.172,-.394),.072,.005,.092,c)
    a.data.spread=.049
    b.data.spread=.162
    b.data.diffuse_factor=.42
    _key(a,'location',[(1,(32.742,-.715,.021)),(197,(32.793,-.715,.021)),(271,(32.906,-.715,.021)),
                       (299,(32.967,-.715,.008)),(310,(32.972,-.715,-.049)),
                       (320,(32.941,-.715,-.102)),(334,(32.804,-.715,-.150))])
    _key(a.data,'energy',[(201,.008),(281,.022),(302,.022),(316,.006),(321,0.)])
    _key(b,'location',[(1,(32.75,*RETURN_YZ)),(310,(32.781,*RETURN_YZ)),
                       (344,(32.82,*RETURN_YZ)),(414,(32.942,*RETURN_YZ)),(518,(33.165,*RETURN_YZ))])
    _key(b.data,'energy',[(305,0.),(328,.023),(352,.036),(452,.030),(506,.016)])

def build_base():
    sc=bpy.context.scene
    r=sc.render
    r.engine='CYCLES'
    sc.cycles.device='GPU'
    r.resolution_x=3840
    r.resolution_y=2160
    r.resolution_percentage=100
    r.fps=FPS
    r.fps_base=1
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=.5
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.caustics_reflective=False
    sc.cycles.caustics_refractive=False
    sc.cycles.max_bounces=7
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=4
    sc.cycles.transmission_bounces=5
    sc.cycles.sample_clamp_indirect=5
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    _cameras()
    _ambient()
    _cabin()
    _london()
    _slot()
    _aft()
    _life()
    setup_shot('S1')
