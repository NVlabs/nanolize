"""Sounding | secondary motion, in metres. All clocks are baked by base.sync."""
from math import sin, cos, pi, radians, exp
import bpy
from mathutils import Vector as V
import base

X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))

def _items(prefix, part, kind='MESH'):
    return [ob for ob in bpy.context.scene.objects if ob.type==kind and
            ob.name.startswith(prefix+'_') and part in ob.name.lower()
            and not ob.hide_render]

def _idle(ob):
    while ob:
        if ob.animation_data or ob.constraints:
            return False
        d=ob.data
        if d and (d.animation_data or getattr(d,'shape_keys',None)):
            return False
        ob=ob.parent
    return True

def _finish(block, shot):
    if not block.animation_data or not block.animation_data.action:
        return
    ac=block.animation_data.action
    for fc in ac.fcurves:
        for p in fc.keyframe_points:
            p.interpolation='BEZIER'
            p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
        fc.update()
    base.sync(block,shot)

def _curve(target, prop, keys):
    for f,v in keys:
        setattr(target,prop,v)
        target.keyframe_insert(data_path=prop, frame=f)

def _part(name, data, p, parent=None):
    col=bpy.data.collections.get('MOTION')
    if not col:
        col=bpy.data.collections.new('MOTION')
        bpy.context.scene.collection.children.link(col)
    ob=bpy.data.objects.new('MOTION_'+name, data)
    col.objects.link(ob)
    ob.parent=parent
    ob.location=p
    return ob

def _finish_mat(name, col, metal=.55, rough=.34, glow=0):
    name='MOTION_'+name
    m=bpy.data.materials.get(name)
    if m: return m
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*col,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if glow:
        p.inputs['Emission Color'].default_value=(*col,1)
        p.inputs['Emission Strength'].default_value=glow
        m.cycles.emission_sampling='NONE'
    return m

def _housing(name, p, boxes, parent=None, bevel=.003):
    # A few folded metal parts in one mesh. Box tuples give centre, spans, finish.
    v=[]; faces=[]; mats=[]; slots=[]
    for c,s,m in boxes:
        n=len(v)
        if m not in mats: mats.append(m)
        for a in (-.5,.5):
            for b in (-.5,.5):
                for d in (-.5,.5):
                    v.append(V(c)+V((a*s[0],b*s[1],d*s[2])))
        for face in ((0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)):
            faces.append(tuple(n+i for i in face))
            slots.append(mats.index(m))
    data=bpy.data.meshes.new('MOTION_'+name)
    data.from_pydata(v,[],faces)
    for m in mats: data.materials.append(m)
    data.polygons.foreach_set('material_index',slots)
    data.update()
    ob=_part(name,data,p,parent)
    b=ob.modifiers.new('Rolled edge','BEVEL')
    b.width=bevel; b.segments=2; b.harden_normals=True
    return ob

def _spot(name,p,parent,color,width,soft):
    d=bpy.data.lights.new('MOTION_'+name,'SPOT')
    d.color=color
    d.spot_size=radians(width)
    d.spot_blend=.81
    d.shadow_soft_size=soft
    d.cycles.max_bounces=1
    return _part(name,d,p,parent)

def _power(lamp,lens,keys,shot):
    """The diffuser and the pool behind the louvres use the same circuit."""
    _curve(lamp.data,'energy',keys)
    _finish(lamp.data,shot)
    nt=lens.node_tree
    s=nt.nodes['Principled BSDF'].inputs['Emission Strength']
    ratio=s.default_value/max(v for f,v in keys)
    _curve(s,'default_value',[(f,v*ratio) for f,v in keys])
    _finish(nt,shot)

def _instrument(head,black,white,silver,brass):
    """Turned pivot, inspection marks and the back of the small scan head."""
    pts=[]; faces=[]; indices=[]; smooth=[]
    mats=[black,white,silver,brass]
    def push(face,index,is_round=False):
        faces.append(face)
        indices.append(index)
        smooth.append(is_round)
    def turn(p,u,v,rings,n=32):
        # rings give axial shift, radius, and finish arriving from previous ring.
        w=u.cross(v)
        for k,(z,r,m) in enumerate(rings):
            i=len(pts)
            pts.extend(p+z*w+r*(cos(2*pi*j/n)*u+sin(2*pi*j/n)*v) for j in range(n))
            if k:
                for j in range(n):
                    a=i+j; b=i+(j+1)%n
                    push((a-n,b-n,b,a),m,n>10 and abs(z-rings[k-1][0])>.0001)
            else:
                push(tuple(range(i+n-1,i-1,-1)),m)
        push(tuple(range(i,i+n)),rings[-1][-1])
    back=-.054*Y
    turn(back,X,Z,[(0,.031,0),(.002,.030,2),(.003,.028,2),(.003,.024,0),
                    (.0036,.023,2),(.004,.020,3),(.004,.017,2),(.001,.016,0)])
    for i in range(6):
        a=.2+i*pi/3
        c=back+.003* -Y+.026*(X*cos(a)+Z*sin(a))
        turn(c,X,Z,[(-.0004,.00193,0),(.00085,.0017,2),(.00088,.0009,0)],8)
    pivot=.041*X-.002*Y
    turn(pivot,Y,Z,[(-.002,.029,0),(.002,.029,0),(.004,.027,2),(.004,.026,2),
                    (.005,.025,0),(.005,.022,0),(.0054,.021,3),(.0056,.017,3),
                    (.0056,.014,2),(.004,.013,0),(.004,.010,0)])
    turn(pivot,Y,Z,[(.002,.01,0),(.006,.01,2),(.0067,.008,2),(.0067,.0046,0)],6)
    for k in range(16):
        a=k*pi/8+.03
        u=Y*cos(a)+Z*sin(a)
        v=Z*cos(a)-Y*sin(a)
        r=.0154 if k%4==0 else .0172
        i=len(pts)
        pts.extend(pivot+u*d+v*s+.00579*X for d,s in
                   [(r,-.00051),(.021,-.00051),(.021,.00051),(r,.00051)])
        push((i,i+1,i+2,i+3),1 if k==12 else 0)
    data=bpy.data.meshes.new('MOTION_Optic pivot')
    data.from_pydata(pts,[],faces)
    for m in mats: data.materials.append(m)
    data.polygons.foreach_set('material_index',indices)
    data.polygons.foreach_set('use_smooth',smooth)
    data.update()
    _part('Inspection pin',data,(0,0,0),head)

def _rail():
    """A low inspection sled on the underside rail. Its louvred head looks
    into the open truss, so the braces successively occult the light."""
    ways=_items('SPINE','rail_port')
    if not ways or not _idle(ways[0]): return 0
    way=ways[0]
    if way.dimensions.x<100: return 0
    black=_finish_mat('graphite',(.043,.057,.081))
    silver=_finish_mat('alloy',(.37,.372,.341),.78)
    ochre=_finish_mat('anodized',(.45,.199,.039),.45)
    lens=_finish_mat('Track lens',(1.,.57,.21),.24,.23,2.42)
    shoe=_housing('Runner', (0,way.location.y,-2.166), [
        ((0,0,0),(.86,.467,.074),black),
        ((0,-.264,.01),(.68,.23,.081),silver),
        ((-.098,-.291,-.048),(.452,.211,.034),ochre),
        ((0,-.301,.074),(.56,.156,.073),black),
        ((0,-.301,.113),(.531,.145,.017),lens),
        *[((a*.304,b*.16,.117),(.18,.089,.174),silver) for a in (-1,1) for b in (-1,1)],
        *[((i*.093,-.291,.122),(.034,.149,.037),ochre) for i in range(-2,3)]
    ],bevel=.009)
    path=[(-73,-200.28),(-34,-200.16),(8,-198.79),(75,-194.07),
          (130,-190.28),(161,-189.25),(185,-189.07)]
    _curve(shoe,'location',[(f,(x,way.location.y,-2.166)) for f,x in path])
    _finish(shoe,'S2')
    lamp=_spot('Rail survey',(0,-.316,.214),shoe,(1.,.39,.119),98,.20)
    lamp.rotation_euler=V((.35,-1,.69)).to_track_quat('-Z','Y').to_euler()
    _power(lamp,lens,[(-84,0),(-68,310),(-42,1700),(-4,2310),(88,2350),
                                (150,2320),(183,1070),(215,0)],'S2')
    return 2

def _inspection():
    """A steerable flood on the upper leg of the mast scans the capture shoe.
    The hinge axes and source live in the same local frame throughout."""
    lips=_items('REEL','capture_lip')
    legs=_items('REEL','lattice')
    if not lips or not legs or not _idle(legs[0]): return 0
    origin=V(base.DRUM)
    p=origin+V((.291,-.874,.404))
    black=_finish_mat('graphite',(.043,.057,.081))
    white=_finish_mat('ceramic',(.60,.59,.484),.16)
    silver=_finish_mat('alloy',(.37,.372,.341),.78)
    brass=_finish_mat('anodized',(.45,.199,.039),.45)
    glass=_finish_mat('Inspection glass',(.58,.82,1.),.18,.19,1.9)
    _housing('Collar',p,[
        ((-.061,0,-.174),(.062,.119,.064),black),
        ((-.064,0,-.089),(.033,.054,.144),silver),
        ((-.062,0,-.011),(.022,.134,.052),white),
        ((-.036,0,0),(.051,.031,.031),brass),
        ((-.086,0,0),(.031,.025,.031),silver),
        ((-.062,.046,.017),(.025,.014,.018),black),
        ((-.062,-.046,.017),(.025,.014,.018),black)
    ],bevel=.0026)
    head=_housing('Shoe inspection',p,[
        ((0,-.012,0),(.081,.082,.087),black),
        ((0,.031,0),(.064,.011,.068),glass),
        ((0,-.012,-.044),(.059,.065,.007),white),
        *[((k*.039,.046,0),(.008,.056,.091),silver) for k in (-1,1)],
        *[((0,.047,k*.042),(.074,.062,.007),black) for k in (-1,1)],
        *[((0,-.051+.009*k,0),(.087,.004,.092),silver) for k in range(4)],
        ((-.042,0,0),(.021,.042,.038),brass)
    ],bevel=.0016)
    _instrument(head,black,white,silver,brass)
    poses=[(-20,-6),(8,-3),(39,6.5),(66,13.5),(81,13.2),(115,2.1),(155,-5)]
    _curve(head,'rotation_euler',[(f,(radians(angle),0,0)) for f,angle in poses])
    _finish(head,'S3')
    lamp=_spot('Lip reader',(0,.102,0),head,(.56,.787,1.),32,.032)
    lamp.rotation_euler=(pi/2,0,0)
    _power(lamp,glass,[(-28,0),(-4,10),(28,13),(57,18),(80,17),(113,10),(137,0)],'S3')
    return 2

def _leads():
    """Slack service lines above the powered drum. Two bending modes,
    with both gland ends still. Excitation follows the tension transient."""
    n=0
    if _items('REEL','flex_lead_'): return 0
    for ob in _items('REEL','service_loops'):
        if not _idle(ob) or ob.data.users!=1: continue
        frame=ob.matrix_world
        rig=frame.inverted_safe().to_3x3()
        origin=V(base.DRUM)
        offsets=[]
        for vertex in ob.data.vertices:
            x,y,z=frame@vertex.co-origin
            t=min(1.,max(0.,(y+.43)/.54))
            # Leave supports, plugs and strain reliefs exactly in place.
            a=min(1.,max(0.,(z-.402)/.044))
            w=sin(pi*t)**1.5*a*a*(3-2*a)
            q=min(1.,max(0.,(x+.12)/.36))
            offsets.append((rig@(w*V((.010+.008*q,-.002,.004-.008*q))),
                            rig@((2*cos(pi*t)*w)*V((.007,-.003,.004)))))
        if not offsets or max(a.length for a,b in offsets)<.005: continue
        ob.shape_key_add(name='MOTION_Both ends clamped')
        for mode,xyz in enumerate(zip(*offsets)):
            key=ob.shape_key_add(name=('MOTION_Recoil','MOTION_Pickup')[mode],from_mix=False)
            key.slider_min=-1.
            for pt,d in zip(key.data,xyz):
                pt.co+=d
            for f in range(-47,238,3):
                t=f-27-5*mode
                kick=exp(-max(0.,t)/30.)/(1+exp(-t/2.1))
                value=(.83*kick*sin(t*(.184+.109*mode)+.72)+
                       .151*sin(f*(.166+.083*mode)-1.32)+.061*cos(f*.245+.8))
                key.value=value
                key.keyframe_insert('value',frame=f)
        _finish(ob.data.shape_keys,'S3')
        n+=1
    return n

def _card():
    """Curl below the taped edge. The lettering, folded corner and both
    surfaces follow the same isometric bend, including the short rebound."""
    n=0
    for ob in _items('PANEL','shutter_reminder'):
        if not _idle(ob) or ob.data.users!=1: continue
        coords=[v.co.copy() for v in ob.data.vertices]
        if not coords or not (-.23 < min(p.y for p in coords) < -.18): continue
        ob.shape_key_add(name='MOTION_Taped')
        key=ob.shape_key_add(name='MOTION_Edge lifts',from_mix=False)
        # Panel local axes in metres, y up the page, z towards the crew.
        for pt,p in zip(key.data,coords):
            x,y,z=p
            d=max(0.,-.147-y+.17*(x+.18))
            if d>0:
                r=.080+.29*(x+.18)
                theta=d/r
                h=z-.025
                pt.co=(x,y+d-(r-h)*sin(theta),z+(r-h)*(1-cos(theta)))
        _curve(key,'value',[(-60,.12),(-20,.33),(11,.65),(37,.29),(53,.42),
                            (71,.25),(102,.935),(125,.4),(148,.17),(168,.29),(222,.48)])
        _finish(ob.data.shape_keys,'S5')
        n+=1
    return n

def _flag(name):
    """Soft silhouette only, cut from the work light. View from the lamp,
    cuff approaching from the outside edge of the recorder."""
    v=[]; fs=[]
    def ellipse(x,z,a,b,angle):
        i=len(v)
        for k in range(32):
            t=k*pi/16
            v.append((x+a*cos(t)*cos(angle)-b*sin(t)*sin(angle),0,
                      z+b*sin(t)*cos(angle)+a*cos(t)*sin(angle)))
        fs.append(tuple(range(i,len(v))))
    ellipse(-.122,.004,.119,.048,.05)
    ellipse(-.028,0,.066,.046,-.092)
    ellipse(.016,.037,.05,.014,.49)
    for x,z,w,a in ((.051,.024,.047,.115),(.056,.003,.052,-.035),
                    (.049,-.017,.049,-.13),(.034,-.034,.043,-.222)):
        ellipse(x,z,w,.011,a)
    me=bpy.data.meshes.new('MOTION_'+name)
    me.from_pydata(v,[],fs)
    me.update()
    ob=_part(name,me,(0,0,0))
    # Only cut direct illumination. Never put a flat image of a person into
    # the optical path or in the glossy return off the pressure windows.
    ob.visible_camera=False
    ob.visible_diffuse=False
    ob.visible_glossy=False
    ob.visible_transmission=False
    ob.visible_volume_scatter=False
    ob.display_type='WIRE'
    return ob

def _hand():
    lights=_items('RACK','lamp_recorder','LIGHT')
    if not lights or not _idle(lights[0]): return 0
    l=lights[0]
    if l.data.type!='AREA' or l.parent: return 0
    ob=_flag('Cassette shadow')
    # Move across the upper recorder slot, hesitate, draw back. The thumb
    # breaks the edge of the shadow before the wider cuff reaches the beam.
    keys=[(-20,-.36,-.13,-.3),(5,-.25,-.12,-.18),(24,-.108,-.126,-.11),
          (43,.021,-.105,.12),(56,.052,-.092,.32),(68,.028,-.114,.04),
          (88,-.157,-.127,-.19),(114,-.351,-.172,-.34)]
    _curve(ob,'location',[(f,l.location+V((x,-.026,z))) for f,x,z,a in keys])
    _curve(ob,'rotation_euler',[(f,(0,a,0)) for f,x,z,a in keys])
    _finish(ob,'S4')
    return 1

def _sleeve():
    lights=_items('RACK','lamp_reading','LIGHT')
    if not lights or not _idle(lights[0]): return 0
    l=lights[0]
    if l.data.type!='AREA' or l.parent: return 0
    ob=_flag('Reading shadow')
    # The unseen arm moves past the lamp hood. Catch just the lower edge
    # of the log and the socket. Withdraw in advance of the keeper tug.
    keys=[(-34,-.34,-.13,.56),(5,-.267,-.11,.4),(23,-.145,-.074,.16),
          (42,-.027,-.042,-.12),(56,.032,-.002,-.065),
          (68,.018,-.014,.06),(92,-.13,-.089,.4),(114,-.32,-.104,.66)]
    _curve(ob,'location',[(f,l.location+V((x,.113,z))) for f,x,z,a in keys])
    _curve(ob,'rotation_euler',[(f,(0,a,0)) for f,x,z,a in keys])
    _finish(ob,'S5')
    return 1

def _gain(ob,slot,keys,shot):
    m=slot.material
    if not m or not m.use_nodes or m.animation_data or m.node_tree.animation_data:
        return False
    p=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if not p: return False
    # Keep the worn lens and phosphor texture. The keyed multiplier belongs
    # to just this socket on this one panel, even if the paint was shared.
    dup=m.copy()
    nt=dup.node_tree
    dest=nt.nodes[p.name].inputs['Emission Strength']
    mult=nt.nodes.new('ShaderNodeMath')
    mult.operation='MULTIPLY'
    mult.label='Activity'
    mult.location=p.location+V((-380,-510))
    if dest.is_linked:
        nt.links.new(dest.links[0].from_socket,mult.inputs[0])
    else:
        mult.inputs[0].default_value=dest.default_value
    nt.links.new(mult.outputs[0],dest)
    _curve(mult.inputs[1],'default_value',keys)
    _finish(nt,shot)
    slot.link='OBJECT'
    slot.material=dup
    return True

def _keys():
    n=0
    for ob in _items('PANEL','key_bank'):
        if not _idle(ob): continue
        for slot in ob.material_slots:
            m=slot.material
            if not m or not m.name.lower().startswith('panel_emit_'): continue
            if ob.location.x<0 and 'warmglow' in m.name.lower():
                # As long as payout is armed the physical ARM cap winks.
                times=[(-24,.94),(-6,.94),(1,.16),(12,.17),(17,1.17)]
                for f in (48,99,150,201):
                    times.extend(((f-6,1.07),(f,.16),(f+10,.16),(f+16,1.14)))
            elif ob.location.x>0 and any(t in m.name.lower() for t in ('lit_pad','diode')):
                # The reference relay is intermittently sampled on the way
                # in. Steady before lock. Do not touch the lock lamp itself.
                times=[(-15,.88),(2,.97),(6,.19),(13,.19),(16,.94),(23,.88),
                       (26,.3),(29,.36),(32,.96),(62,.88),(67,.23),(78,.19),
                       (82,.96),(89,.81),(97,1.15),(158,.94),(234,1.)]
            else: continue
            n+=_gain(ob,slot,times,'S5')
    return n

def _buffers():
    n=0
    for ob in _items('RACK','run_'):
        if not _idle(ob): continue
        for slot in ob.material_slots:
            m=slot.material
            if not m or not m.name.lower().startswith('rack_emit_ready'): continue
            # Separate latches for each drive. Short acknowledgement,
            # long hold and release, between the existing write pulses.
            keys=[(-41,.4),(-3,.53),(4,2.55),(20,2.4),(25,.31),(32,.34),
                  (35,1.4),(40,.5),(61,.44),(66,2.28),(96,2.11),(117,.58)]
            d=(0,28,49)[n%3]
            n+=_gain(ob,slot,[(f+d,a) for f,a in keys],'S4')
    return n

def apply():
    """Make the set that is in the scene move."""
    bpy.context.view_layer.update()
    for fn in (_rail,_inspection,_leads,_card,_hand,_sleeve,_keys,_buffers):
        try:
            count=fn()
            print('MOTION',fn.__name__[1:],count,'objects')
        except Exception as e:
            print('MOTION',fn.__name__[1:],0,'objects |',e)
