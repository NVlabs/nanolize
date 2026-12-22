"""Secondary movement in The Last Reel.
All distances are metres. Functions of g (the continuous show frame) are
sampled here, never by the player. base.story handles the six edit offsets.
"""
import math
import random
from math import cos, sin, pi, tau, exp
import bpy
from mathutils import Vector
import base as b

LAST = b.TOTAL + 226                  # handles, even if a cut is extended
FPS = b.FPS


def _static(name, types):
    ob = bpy.data.objects.get(name)
    if ob is None or ob.type not in types or ob.hide_render:
        return None
    if ob.data and (ob.data.animation_data or getattr(ob.data,'shape_keys',None)):
        return None
    p = ob
    while p:
        if p.animation_data or p.constraints:
            return None
        p = p.parent
    return ob


def _done(owner, title):
    a = owner.animation_data.action
    a.name = 'MOTION_' + title
    b.story(a)


def _pulse(g, centre, width):
    return exp(-((g-centre)/width)**2)


def _samples(owner, field, frames, values, index=-1):
    # Ask Blender for the correctly slotted action. Fill the curve in one
    # operation so that the editor does not need to re-sort it for every key.
    # Blender otherwise puts a new lamp and its object in two slots of
    # one action. Each must own a separate action for base.story to shift.
    ad=owner.id_data.animation_data_create()
    if ad.action is None:
        ad.action=bpy.data.actions.new('MOTION_'+owner.id_data.name)
    owner.keyframe_insert(data_path=field,frame=frames[0],index=index)
    action=owner.id_data.animation_data.action
    f=action.fcurves.find(owner.path_from_id(field),index=max(index,0))
    points=f.keyframe_points
    points.add(len(frames)-1)
    points.foreach_set('co',[a for pair in zip(frames,values) for a in pair])
    for point in points:
        point.interpolation='BEZIER'
        point.handle_left_type=point.handle_right_type='AUTO_CLAMPED'
    f.update()


def _curve(owner, field, profile, step=3):
    frames=range(-18,LAST,step)
    _samples(owner,field,frames,[profile(g) for g in frames])


def _practical(light_names, materials, strength):
    # Multiplying energy leaves exposure free for the lighting crew. Animate
    # the visible bulbs too, but only on an unkeyed, unlinked emission input.
    n = 0
    for name in light_names:
        lamp = _static(name, ('LIGHT',))
        if not lamp or lamp.data.users != 1:
            continue
        ld = lamp.data
        e = ld.energy
        _curve(ld, 'energy', lambda g:e*strength(g),2)
        _done(ld, name)
        n += 1
    if n:
        for name in materials:
            m = bpy.data.materials.get(name)
            if not m or not m.use_nodes or m.node_tree.animation_data:
                continue
            for node in m.node_tree.nodes:
                s = node.inputs.get('Emission Strength' if node.type=='BSDF_PRINCIPLED' else 'Strength') if node.type in ('BSDF_PRINCIPLED','EMISSION') else None
                if not s or s.is_linked or s.default_value <= 0:
                    continue
                e = s.default_value
                _curve(s, 'default_value', lambda g:e*strength(g),2)
                _done(m.node_tree, name)
                break
    return n


def _landing():
    # The old stair tube drops to its dimmer state, falters and recovers.
    def output(g):
        a = .984 + .024*sin(g*.121) + .012*sin(g*.68)
        for f,dep,w in ((56,.17,4),(78,.59,18),(99,.16,5),(192,.08,4),
                        (211,.41,19),(370,.127,5),(539,.16,16),(594,.29,9),(661,.22,21)):
            a -= dep*_pulse(g,f,w)
        return a
    return _practical(['ROOM_LAMP_stairs'],['ROOM_EMIT_stair_diffuser'],output)


def _threading():
    # The little screw-in work lamp is in its own socket. A bad contact
    # stutters, then the filament takes several frames to return to white.
    def filament(g):
        a = .96 + .056*cos(.099*g+.6) + .017*sin(.42*g+1)
        return (a - .18*_pulse(g,154,9) - .14*_pulse(g,232,9)
                - .22*_pulse(g,283,5) - .47*_pulse(g,299,12)
                - .16*_pulse(g,315,4) - .13*_pulse(g,439,8)
                - .22*_pulse(g,546,5) - .16*_pulse(g,621,11))
    return _practical(['GATE_LAMP_thread_I'],['GATE_EMIT_thread_I'],filament)


def _inspection():
    # The two inspection lamps share their low voltage supply.
    def voltage(g):
        return (1.006 + .056*sin(g*.088+.73) - .048*sin(g*.151)
                - .19*_pulse(g,52,16) - .31*_pulse(g,159,17)
                - .116*_pulse(g,241,7) - .12*_pulse(g,355,10)
                - .223*_pulse(g,533,8) - .288*_pulse(g,563,11)
                - .085*_pulse(g,585,5) - .171*_pulse(g,689,14))
    return _practical(['REELS_LAMP_I_observation','REELS_LAMP_I_service'],
                      ['REELS_EMIT_wick'],voltage)


def _bend(ob, modes, step=4):
    # 'delta' is a displacement from the common rest pose, in object space.
    # A second running machine may instance the first one's mesh.
    if ob.data.users > 1:
        ob.data = ob.data.copy()
    ref = ob.shape_key_add(name='Basis',from_mix=False)
    sk = ob.data.shape_keys
    sk.name = 'MOTION_' + ob.name
    for title, delta, profile in modes:
        key = ob.shape_key_add(name=title,from_mix=False)
        key.slider_min = -1.
        for src,dst in zip(ref.data,key.data):
            dst.co = src.co + Vector(delta(*src.co))
        _curve(key,'value',profile,step)
    _done(sk, ob.name)


def _clamp(x):
    return min(1.,max(0.,x))


def _wrapper():
    paper = _static('BREAK_Unfolded wax paper',('MESH',))
    edge = _static('BREAK_Feathered edge',('CURVE',))
    if not (paper and edge and paper.parent == edge.parent and
            .20 < paper.dimensions.x < .32 and .18 < paper.dimensions.y < .28):
        return 0
    # A cross current catches the unsupported corner nearest the operator.
    # The hand-pressed centre and the crumbs stay planted. Keep the torn
    # perimeter curve with the sheet by evaluating the same bend on both.
    def corner(x,y,z):
        r = max(0.,(.75*x+y-.118)/.097)
        return (-.007*r*r,-.014*r*r,.041*r*r)
    def ripple(x,y,z):
        r = max(0.,(y-.072)/.04)**2
        return (0,-.002*r,.008*r*(.72+.28*cos(49*x)))
    def air(g):
        return (.086+.073*sin(.202*g-.6)+.63*_pulse(g,26,8)+.69*_pulse(g,74,13)
                +.206*_pulse(g,88,5)+.38*_pulse(g,137,12)+.35*_pulse(g,536,34))
    for ob in (paper,edge):
        _bend(ob,[('Lift',corner,air),
                  ('Across the crease',ripple,lambda g:air(g-4)*(.72+.22*cos(.57*g)))],2)
    return 2


def _drive():
    # Clamp both ferrules. One slow bow in the metal sheath with a much
    # smaller returning wave. A little extra kick with each loose-end impact.
    n = 0
    for tag,lo,hi,amp,phase in (('Flexible_drive',.275,.702,.0058,.55),
                                ('Return_lead',.163,.821,.0034,1.91)):
        ob = _static('STAND_I_'+tag,('MESH',))
        if not ob or not .45 < ob.dimensions.z < 1.15:
            continue
        def bow(x,y,z):
            t = _clamp((z-lo)/(hi-lo))
            e = amp*sin(pi*t)**2
            return (.29*e,e,0.)
        def recoil(x,y,z):
            t = _clamp((z-lo)/(hi-lo))
            e = amp*sin(pi*t)**2*cos(pi*t)
            return (.1*e,e,.085*e)
        def vibration(g):
            a = .47+.10*sin(g*.186)+.26*sum(_pulse(g,f+3,4.9) for f in b.SLAP_FRAMES)
            return a*sin(tau*3.11*g/FPS+phase+.37*sin(.27*g)) + .19*cos(.153*g+phase)
        _bend(ob,[('Pinned ferrules',bow,vibration),
                  ('Return',recoil,lambda g:.68*sin(1.39*g+phase)+.22*vibration(g-2))],1)
        n += 1
    return n


def _velour():
    # Pressure from the air return reaches the two wings at different times.
    # Long billows low down, no travel of the carriers or the floor contact.
    n = 0
    for side,name in ((-1,'left'),(1,'right')):
        ob = _static('HALL_House '+name+' traveller',('MESH',))
        if not ob or ob.dimensions.z < 4.:
            continue
        mn,mx = (min(v.co.z for v in ob.data.vertices),max(v.co.z for v in ob.data.vertices))
        def weights(x,y,z):
            u = _clamp((abs(x)-b.SCREEN_W/2-.21)/1.28)
            t = _clamp((z-mn)/(mx-mn))
            e = (1-u*.76) * sin(pi*t**.71)**1.3
            return u,t,e
        def belly(x,y,z):
            u,t,e = weights(x,y,z)
            return (.089*side*e, -.134*e*(.87+.13*sin(9*u+3*t)), .005*e)
        def furl(x,y,z):
            u,t,e = weights(x,y,z)
            wave = e*sin(13*u+3.55*t+side)
            return (.032*wave,-.068*wave,.002*wave)
        def gust(g):
            s = g/FPS
            return (.59*cos(1.087*s+side*1.91)+.22*sin(2.72*s+.3*side)
                    +.175*sin(.485*s-1.1))
        _bend(ob,[('Suspended weight',belly,gust),
                  ('Later folds',furl,lambda g:.62*gust(g-14)+.34*sin(.121*g+side))],7)
        n += 1
    return n



def _return_light():
    """Soft reflection of the lit turning flange on the inside of each lid.

    Trace back to the lamp's virtual image in the face of the aluminium.
    Approximate its broad penumbra with the first angular harmonic of the
    four openings. The diffuse return is local to the cream enamel. This
    avoids both a caustics solve and another pair of sampled lights.
    """
    n = 0
    for where in ('lower','upper'):
        prefix = 'REELS_I_'+where+'_'
        lid = _static(prefix+'panel',('MESH',))
        rotor = bpy.data.objects.get(prefix+'reel')
        if not lid or not rotor or not rotor.animation_data or not rotor.animation_data.action:
            continue
        case = rotor.parent
        if case is None or not lid.parent or lid.parent.parent != case:
            continue
        turn = rotor.animation_data.action.fcurves.find('rotation_euler',index=0)
        if turn is None:
            continue
        low = where=='lower'
        source = bpy.data.objects.get('REELS_LAMP_I_'+('service' if low else 'observation'))
        if not source or source.parent != case:
            continue
        x,y,z = source.location
        gap = x - .0238
        if not .06 < gap < .2:
            continue
        slot = next((s for s in lid.material_slots if 'eggshell' in s.name.lower()),None)
        if not slot or not slot.material or not slot.material.use_nodes:
            continue
        src = slot.material
        if src.node_tree.animation_data or src.animation_data:
            continue
        mat = src.copy()
        mat.name = 'MOTION_Flange light '+where
        nt = mat.node_tree
        p = next((q for q in nt.nodes if q.type=='BSDF_PRINCIPLED'),None)
        if not p or p.inputs['Emission Strength'].is_linked or p.inputs['Emission Strength'].default_value>0 or p.inputs['Emission Color'].is_linked:
            bpy.data.materials.remove(mat)
            continue
        mat.cycles.emission_sampling='NONE'
        N,L = nt.nodes.new,nt.links.new
        tc = N('ShaderNodeTexCoord')
        tc.object = case
        tc.location = (-2580,-1160)
        xyz = N('ShaderNodeSeparateXYZ')
        L(tc.outputs['Object'],xyz.inputs[0])
        xyz.location = (-2380,-1160)
        px,py,pz = xyz.outputs
        rows = {}
        def m(col,op,*args):
            q = N('ShaderNodeMath')
            q.location = (-2210+177*col,-1100-182*rows.get(col,0))
            rows[col]=rows.get(col,0)+1
            q.operation=op
            for i,v in enumerate(args):
                if isinstance(v,(int,float)):
                    q.inputs[i].default_value=v
                else:
                    L(v,q.inputs[i])
            return q.outputs[0]
        # Fraction of the segment from mirrored bulb to lid, at the reel.
        u = m(1,'DIVIDE',gap,m(0,'ADD',px,gap-.0238))
        hy = m(2,'MULTIPLY_ADD',m(0,'SUBTRACT',py,y),u,y)
        hz = m(2,'MULTIPLY_ADD',m(0,'SUBTRACT',pz,z),u,z)
        rr = m(4,'ADD',m(3,'MULTIPLY',hy,hy),m(3,'MULTIPLY',hz,hz))
        rim = m(5,'MULTIPLY_ADD',rr,-70,2.64)
        rim.node.use_clamp=True
        hub = m(5,'MULTIPLY_ADD',rr,116,-.245)
        hub.node.use_clamp=True
        a = N('ShaderNodeValue')
        a.name = a.label = 'Reflected spoke angle'
        a.location=(-1600,-1700)
        _curve(a.outputs[0],'default_value',turn.evaluate,3)
        _done(nt,where+' spoke return')
        az = m(3,'ARCTAN2',hz,hy)
        phase = m(5,'MULTIPLY',4,m(4,'SUBTRACT',az,a.outputs[0]))
        ripple = m(7,'MULTIPLY_ADD',m(6,'COSINE',phase),.466,.534)
        roll = m(8,'MULTIPLY',ripple,m(6,'MULTIPLY',rim,hub))
        # Projected bulb subtends a broader angle on the racing upper flange.
        flux = m(9,'MULTIPLY',roll,.060 if low else .028)
        p.inputs['Emission Color'].default_value=(1.,.70,.44,1.) if low else (1.,.45,.14,1.)
        L(flux,p.inputs['Emission Strength'])
        slot.link='OBJECT'
        slot.material=mat
        n += 1
    return n



def _moving_collection():
    if 'MOTION' not in bpy.data.collections:
        c=bpy.data.collections.new('MOTION')
        bpy.context.scene.collection.children.link(c)
    return bpy.data.collections['MOTION']


def _chip_material():
    m=bpy.data.materials.new('MOTION_Catching the inspection light')
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    nt=m.node_tree
    nt.nodes.clear()
    info = nt.nodes.new('ShaderNodeObjectInfo')
    info.location=(-530,60)
    emission=nt.nodes.new('ShaderNodeEmission')
    emission.location=(-250,40)
    out=nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(info.outputs['Color'],emission.inputs['Color'])
    nt.links.new(info.outputs['Alpha'],emission.inputs['Strength'])
    nt.links.new(emission.outputs[0],out.inputs[0])
    return m


def _mesh(name,verts,faces,material):
    me=bpy.data.meshes.new('MOTION_'+name)
    me.from_pydata(verts,[],faces)
    me.materials.append(material)
    me.update()
    return me


def _piece(name,me):
    ob=bpy.data.objects.new('MOTION_'+name,me)
    _moving_collection().objects.link(ob)
    # None of these submillimetre surfaces is a sampled light source.
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False
    ob.visible_glossy=False
    return ob


def _shavings():
    """Loose chips entrained in warm air. Confined to the service lights,
    well outside the projection frusta. Several depths at the high bend."""
    sites = [
        # Anchor, light pool in machine I space, radii, number, half-size,
        # colour and gain. The two groups either side of the gate stay clear
        # of the travelling strip. Coarser dust below the lamphouse.
        ('GATE_I_datum',(-.005,-.018,.116),(.014,.010,.022),6,.000145,(1.,.65,.33),2.65),
        ('GATE_I_datum',(.036,.013,.114),(.014,.019,.018),8,.000176,(1.,.77,.51),2.21),
        ('REELS_I_lower_case',(.122,-.163,-.649),(.067,.099,.136),16,.00065,(1.,.67,.39),1.24),
        ('REELS_I_lower_case',(.113,.095,-.617),(.051,.068,.099),10,.00052,(.74,.85,1.),1.54),
        ('ARC_LAMP_I_Side',(.289,-.747,.134),(.083,.338,.199),31,.00103,(.80,.88,1.),1.53),
    ]
    rng=random.Random(760781)
    rand=rng.uniform
    variants=[]
    count=0
    for s,(anchor,centre,extents,num,radius,rgb,gain) in enumerate(sites):
        if not bpy.data.objects.get(anchor):
            continue
        if not variants:
            mat=_chip_material()
            for j in range(7):
                v=[]
                f=[]
                for i in range(5):
                    t=(i-2)*.54
                    width=rand(.18,.90)*(1-.68*t*t)
                    dz=rand(-.17,.17)+.24*t*t
                    v.extend([(t,-width,dz),(t,width,dz+.13)])
                    if i:
                        f.append((2*i-2,2*i,2*i+1,2*i-1))
                variants.append(_mesh('Abraded stock '+str(j),v,f,mat))
        for j in range(num):
            ob=_piece('Draft %d.%02d'%(s,j),rng.choice(variants))
            size=radius*rand(.47,1.23)
            ob.scale=(size*rand(.85,1.47),size,size*.62)
            a,c,d,e=[rand(-pi,pi) for i in range(4)]
            v=rand(.54,1.08) if s<2 else rand(.42,1.12)
            tilt=rand(1.4,4.15)
            bias=rand(.17,.75)
            x,y,z=centre
            w,h,l=extents
            frames=range(-14,LAST+14,7)
            turns,points,glints=[],[],[]
            for g in frames:
                t=g/FPS
                u=t*v
                # Shared upwelling with eddies in quadrature.
                dx=.67*sin(.73*u+a)+.176*sin(1.61*u+d)+.09*sin(.94*t)
                dy=.78*cos(.64*u+c)+.123*cos(1.27*u+e)
                dz=.88*sin(.61*u+d)+.10*sin(1.43*u+e)
                points.append(b.M(0,x+w*dx,y+h*dy,z+l*dz))
                turns.append((u*tilt+a,1.16*u+c,d+cos(u+e)))
                light=bias*(.20+.80*cos(u*tilt+a)**2)*exp(-.68*(dx*dx+dy*dy+dz*dz))
                glints.append(min(1.,light))
            for i in range(3):
                _samples(ob,'location',frames,[p[i] for p in points],i)
                _samples(ob,'rotation_euler',frames,[q[i] for q in turns],i)
            ob.color=(*(k*gain for k in rgb),1)
            _samples(ob,'color',frames,glints,3)
            _done(ob,ob.name[7:])
            count+=1
    return count



def _flight(g):
    # Heading into the projector draught, ducking below and circling back.
    # Keep the moth off the sightline to the screen throughout the cue.
    t=(g-608)/FPS
    swing=sin(1.06*t+.42)
    y=2.53+.87*cos(.759*t+.12)+.106*sin(3.8*t-.21)
    x=-.802+.148*sin(1.571*t+1.3)+.049*sin(4.15*t+.77)
    z=b.ray(0,y).z+.164*swing+.058*cos(4.14*t+1.22)+.022*sin(7.7*t+.39)
    return Vector((x,y,z))


def _visitor():
    # One modest night flyer. Its scatter is keyed from the known dimensions
    # and flux, not a light or an edit to the LIFE volume.
    if not (bpy.data.collections.get('LIFE') and bpy.data.collections.get('HALL')):
        return 0
    frames=range(-12,LAST+4)
    path=[_flight(g) for g in frames]
    bright=[]
    tilt=[]
    beat=[]
    prev=0
    for g,p in zip(frames,path):
        dx,dy,dz=_flight(g+2)-_flight(g-2)
        yaw=math.atan2(-dx,dy)
        prev+=math.remainder(yaw-prev,tau)
        pitch=.22+.68*math.atan2(dz,.035+math.hypot(dx,dy))
        t=(g-608)/FPS
        tilt.append((pitch,.45*sin(2.97*t+.91)+.18*sin(6.66*t),prev))
        # Narrower glides between bursts, wing roots in opposition.
        stroke=tau*7.24*t+.91*sin(2.14*t)+.55*sin(4.76*t)
        beat.append(.19+(.704+.178*cos(3.46*t))*sin(stroke))
        w,h=b.beam_size(p.y)
        d=p-b.ray(0,p.y)
        r=max(abs(2*d.x/w),abs(2*d.z/h))
        u=_clamp((1.03-r)/.29)
        v=u*u*(3.-2.*u)
        bright.append((b.light_level(g)**.71)*v*2.59/(.9+.39*p.y))
    def fabric(label,col,albedo):
        m=bpy.data.materials.new('MOTION_'+label)
        m.use_nodes=True
        m.cycles.emission_sampling='NONE'
        nt=m.node_tree
        p=nt.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*[a*.16 for a in col],1.)
        p.inputs['Roughness'].default_value=.84
        p.inputs['Emission Color'].default_value=(*[a*albedo for a in col],1.)
        _samples(p.inputs['Emission Strength'],'default_value',frames,bright)
        _done(nt,label)
        return m
    dark=fabric('Fawn body',(.68,.45,.32),.197)
    pale=fabric('Underwing',(1.,.844,.622),.84)
    tawny=fabric('Forewing',(.81,.67,.52),.73)
    v,f=[],[]
    for j,(y,r) in enumerate(((-11,.27),(-8,1.3),(-3,1.6),(.7,2.1),(3,1.73),(4.4,1.1),(5.2,.18))):
        for k in range(10):
            a=tau*k/10
            v.append((r*cos(a)*.001,y*.001,(r*sin(a)+.11*min(0,y))*.001))
            if j:
                h=10*j+k
                l=10*j+(k+1)%10
                f.append((h-10,l-10,l,h))
    body=_piece('A night moth',_mesh('Abdomen',v,f,dark))
    for i in range(3):
        _samples(body,'location',frames,[p[i] for p in path],i)
        _samples(body,'rotation_euler',frames,[p[i] for p in tilt],i)
    _done(body,'Leaning turns')
    for side in (-1,1):
        # A broad hindwing under the long, sloping leading edge.
        outline=[(1,2),(7,4.3),(14,5.9),(19.5,6.4),(19.96,5.34),(19,1.4),
                 (17.3,-1.72),(14.3,-3.32),(13.86,-6.28),(12.2,-7.9),
                 (10.14,-8.57),(6.43,-8.12),(4.9,-6.74),(1,-1.46)]
        v=[(.008*side,-.001,.00136)]
        f=[]
        for i,(x,y) in enumerate(outline):
            v.append((x*side*.001,y*.001,(.45+.08*y-.005*x*x)*.001))
            f.append((0,i+1,1+(i+1)%len(outline)))
        wing=_piece('Scalloped wing',_mesh('Wing',v,f,tawny))
        wing.data.materials.append(pale)
        wing.data.materials.append(dark)
        for i,q in enumerate(wing.data.polygons):
            q.material_index=1 if i>=7 else 2 if i==5 else 0
        wing.parent=body
        _samples(wing,'rotation_euler',frames,[-side*a for a in beat],1)
        _done(wing,'Downstroke')
    return 3



def _scatter():
    # The shaft is a volume emitter visible to the eye only. Approximate
    # the much weaker, wide-angle backscatter on the plaster and seat tops.
    # Light moves with the circulating haze, not the other way round.
    if not bpy.data.collections.get('HALL') or not bpy.data.collections.get('LIFE'):
        return 0
    ld=bpy.data.lights.new('MOTION_Dust return','AREA')
    ld.energy=0.
    ld.color=(.665,.824,1.)
    ld.shape='RECTANGLE'
    ld.size=.42
    ld.size_y=.77
    ld.cycles.max_bounces=0
    ld.specular_factor=.12
    ob=bpy.data.objects.new(ld.name,ld)
    _moving_collection().objects.link(ob)
    ob.visible_glossy=False
    ob.visible_volume_scatter=False
    ob.rotation_euler=Vector((0,-.73,-.69)).to_track_quat('-Z','Y').to_euler()
    def eddy(g):
        t=g/FPS
        return .69*sin(.62*t+1.87)+.31*sin(1.85*t+.98)
    def location(g):
        t=g/FPS
        return b.ray(0,1.11+.37*eddy(g))+Vector((.075*cos(.96*t),0,.042*sin(.62*t)))
    frames=range(-14,LAST,6)
    coords=[location(g) for g in frames]
    for i in range(3):
        _samples(ob,'location',frames,[v[i] for v in coords],i)
    _curve(ld,'energy',lambda g:b.light_level(g)**.86*(5.66+3.29*eddy(g-20)),1)
    _done(ld,'Scatter')
    _done(ob,'Moving pocket')
    return 1


def _street():
    # Grazing light from the lower return of the stair as a car turns below.
    # Keep it in the stairwell and use the rail/door leaf for occlusion.
    if not bpy.data.objects.get('ROOM_Pipe handrail'):
        return 0
    ld=bpy.data.lights.new('MOTION_Street through stair','SPOT')
    ld.energy=0.
    ld.spot_size=.59
    ld.spot_blend=.94
    ld.shadow_soft_size=.14
    ld.color=(1.,.597,.302)
    ld.cycles.max_bounces=0
    ob=bpy.data.objects.new(ld.name,ld)
    _moving_collection().objects.link(ob)
    ob.location=(-4.22,-2.74,-.51)
    ob.scale=(1.63,.54,1.)
    ob.visible_glossy=False
    q0=Vector(ob.location)
    times=range(-12,LAST,4)
    directions=[]
    for g in times:
        a=(g-63)/51
        z=1.13+.92*math.tanh(a)
        aim=Vector((-4.32+.43*math.tanh(1.82*a),-.14,z))
        directions.append((aim-q0).to_track_quat('-Z','Y').to_euler())
    for i in range(3):
        _samples(ob,'rotation_euler',times,[v[i] for v in directions],i)
    _curve(ld,'energy',lambda g:254*_pulse(g,67,27)+81*_pulse(g,90,21))
    _done(ld,'Street')
    _done(ob,'Lower turn')
    return 1



def _water_return():
    # The screen's existing broad return tracks the frame average. The
    # narrow silver streak also throws a moving highlight onto the curved
    # arm caps and the turned hems. It vanishes with the last picture.
    src=bpy.data.objects.get('PRINT_LAMP_return')
    if not src or src.type!='LIGHT' or not bpy.data.collections.get('HALL'):
        return 0
    ld=bpy.data.lights.new('MOTION_Silver on the seat backs','AREA')
    ld.shape='RECTANGLE'
    ld.energy=0.
    ld.size=.84
    ld.size_y=1.74
    ld.color=(1.,.879,.723)
    ld.cycles.max_bounces=0
    ob=bpy.data.objects.new(ld.name,ld)
    _moving_collection().objects.link(ob)
    ob.visible_volume_scatter=False
    ob.location=src.location
    ob.rotation_euler=src.rotation_euler
    first=b.OFFSETS['S4']+1
    def position(g):
        t=(g-first)/FPS
        return .18+t*.122+.021*sin(t*1.9)
    def power(g):
        if g>=b.PICTURE_END or g<first-25:
            return 0.
        # The same two uprights interrupt the reflected column.
        x=position(g)
        u=g-first
        occ=1-.8*exp(-((x-.82+.0158*u)/.063)**2)-.86*exp(-((x-1.66+.01555*u)/.082)**2)
        return 26.*occ*_clamp((u+25)/21)*(.9+.08*sin(.34*u)+.042*cos(.726*u))
    frames=range(first-25,b.PICTURE_END+2)
    _samples(ob,'location',frames,[b.SCREEN_W*(position(g)-.5) for g in frames],0)
    _samples(ld,'energy',frames,[power(g) for g in frames])
    _done(ld,'Reflected glint')
    _done(ob,'Across the auditorium')
    return 1


def apply():
    """Make the set that is in the scene move."""
    for name,fn in (
        ('landing tube',_landing),
        ('threading bulb',_threading),
        ('inspection lights',_inspection),
        ('wax paper and edge',_wrapper),
        ('flexible leads',_drive),
        ('house velour',_velour),
        ('silver light across the stalls',_water_return),
        ('street in stairwell',_street),
        ('light carried back to the house wall',_scatter),
        ('night moth',_visitor),
        ('air at the service lights',_shavings),
        ('reflected light on lids',_return_light),
    ):
        try:
            print('MOTION',name,fn())
        except Exception as exc:
            print('MOTION',name,'skipped',str(exc))
