"""Before the bell. A slow track over the seaward face of the ring."""
from math import atan2, cos, degrees, radians, sin, pi
import bpy
from mathutils import Vector
import sky
import filmlook
import base


def _track(sc):
    cam = sc.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0.
    data.lens = 51.15
    data.clip_start, data.clip_end = .1, 1.e7
    data.dof.focus_object = None
    data.dof.focus_distance = 910.
    data.dof.aperture_blades = 9
    filmlook.dof(cam, 'wide', fstop=5.6)
    # Move through the cut. The floating mount sidles right as the head
    # compensates for the tower's bearing. Take up a touch of elevation.
    a = Vector((-762.87,-500.55,46.97))
    b = Vector((-760.13,-504.45,47.45))
    for frame in range(0,90):
        t = (frame-1.)/87
        p = a.lerp(b,t)
        p.z += .068*sin(1.65*pi*t)
        pan = degrees(atan2(-p.x,-p.y)) - 4.57 + .023*sin(2.18*pi*t+.24)
        tilt = .475 + .45*t + .044*sin(1.61*pi*t+.28)
        cam.location = p
        cam.rotation_euler = (radians(90+tilt),0.,-radians(pan))
        cam.keyframe_insert('location',frame=frame)
        cam.keyframe_insert('rotation_euler',frame=frame)
    for curve in cam.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation='LINEAR'


def _light(sc, name, loc, target, color, watts, width, height, spread, parent=None):
    follow = bpy.data.objects.get(parent) if parent else None
    if parent and not follow:
        return
    d = bpy.data.lights.new('S1_'+name,'AREA')
    ob = bpy.data.objects.new(d.name,d)
    sc.collection.objects.link(ob)
    ob.parent = follow
    ob.location = loc
    ob.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    d.shape = 'RECTANGLE'
    d.size, d.size_y = width, height
    d.energy = watts
    d.spread = radians(spread)
    d.color = color
    d.cycles.max_bounces = 1
    return ob


def _expose(sc):
    sc.view_settings.exposure += .158
    for name, stops in [('LOOK_Port flood', .89), ('LOOK_Aft flood', .96),
                        ('LOOK_South quay',.74), ('PAD_LAMP_Sock 4400K',.3),
                        ('LOOK_Eastern cloud bank',-.68), ('LOOK_North transfer',.84),
                        ('LOOK_Lower platform',2.6), ('LOOK_Fitter stair',2.75),
                        ('LOOK_Upper return',2.5), ('HALL_LAMP_Inspect_West',3.),
                        ('HALL_LAMP_Inspect_East',3.), ('LOOK_Inspection reflection',3.)]:
        obj = bpy.data.objects.get(name)
        if obj and obj.type == 'LIGHT':
            obj.data.exposure += stops
    sun = bpy.data.objects.get('LOOK_First rim')
    if sun and sun.type == 'LIGHT':
        sun.data.color = (1., .278, .047)
        sun.data.exposure -= .52
    # Allow the navigation lenses to throw a little of the coded light
    # back onto their cages. Keep the six transitions and repeat untouched.
    white = bpy.data.materials.get('RING_EMIT_Marine white')
    if white and white.use_nodes:
        tree = white.node_tree
        emitter = next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if emitter and tree.animation_data and tree.animation_data.action:
            path = emitter.inputs['Emission Strength'].path_from_id('default_value')
            power = tree.animation_data.action.fcurves.find(path)
            if power:
                white.cycles.emission_sampling='AUTO'
                for key in power.keyframe_points:
                    key.co.y *= 3.8
                power.update()
    # Cool reflected sky from the western rain picks out white paint.
    _light(sc, 'Rain bank return', (-340,-148,147), (-20,0,40),
           (.66,.78,1.), 66800., 270., 111., 59.)
    # A paired work flood on the west crane and a small lamp in the
    # recessed doorway beneath the corrugated siding.
    _light(sc, 'Crane to west bay', (-68,-32,25),(-29,-8,12),
           (1.,.61,.31), 4690., 1.4,.6, 50.)
    _light(sc, 'Sill', (-17.3,-23.89,9.15),(-17.3,-28.,6),
           (1.,.447,.155), 695., 1.24,.28, 103.)
    # An oblique beam off the port quarter catches the inside of the curl.
    # As the tug swings, a broken streak of reflection comes into view.
    _light(sc, 'Tug work deck',(-1.79,-3.25,8.97),(-10.8,-18.5,.45),
           (1.,.705,.53), 1200., .56,.23, 82.,'FLEET_Tug')

    # Pick up the long opening near the horizon only in reflection.
    slit = _light(sc, 'Eastern slit', (295,30,49), (-321,-196,1),
                  (1.,.382,.137), 2890.,143.,4.45,57.)
    slit.data.shape = 'ELLIPSE'
    slit.visible_diffuse = False
    flank = _light(sc, 'Over the wall', (-388,-470,83), (-512,-355,1),
                   (1.,.743,.553), 109000.,164.,29.,82.)
    flank.data.shape = 'ELLIPSE'


def _flock():
    # Bring the near flight across the shaded bank. Offset the lane as a
    # whole in depth with some stagger so the last bird stays on the print.
    for i, (downrange, across, height) in enumerate((
            (-32.,8.65,-1.95), (-22.,6.4,-1.85), (-13.,5.8,-1.25),
            (-30.,9.,-1.55), (-23.,7.45,-1.84))):
        ob=bpy.data.objects.get('LIFE_Outer tern %d' % i)
        if ob:
            ob.delta_location += Vector((.866*downrange+.5*across,
                                        .5*downrange-.866*across, height))


def _turn():
    # See the tug change heading in the short time available. Work on
    # the authored curves, including the partly entrained end of the jet.
    def curve(owner, path, axis=0):
        anim = getattr(owner, 'animation_data', None)
        if anim and anim.action:
            return anim.action.fcurves.find(path,index=axis)

    tug = bpy.data.objects.get('FLEET_Tug')
    froth = bpy.data.objects.get('FLEET_Turn_Shoulder')
    jet = bpy.data.objects.get('FLEET_Wash_Crescent')
    vane = bpy.data.objects.get('FLEET_Tug_Wind_vane')
    if not all((tug,froth,jet)) or jet.type != 'MESH':
        return
    roots = [[curve(o,'location',0),curve(o,'location',1),
              curve(o,'rotation_euler',2)] for o in (tug,froth)]
    follow = [curve(jet.data.shape_keys,'key_blocks["FLEET_Follow%d"].value'%i)
              for i in range(2)]
    if not all(roots[0]+roots[1]+follow):
        return
    yaw = roots[0][2]
    turn = abs(yaw.evaluate(1)-yaw.evaluate(88))
    if turn < radians(6.) or turn > radians(11.):
        return
    boost = radians(13.8) / turn
    drift_gain = 1.39
    mid = (*base.TUG[:2], -radians(base.TUG_AZ))
    flag = curve(vane,'rotation_euler',2)
    if flag:
        for key in flag.keyframe_points:
            key.co.y -= (boost-1.)*(yaw.evaluate(key.co.x)-mid[2])
        flag.update()
    # Preserve the four-metre shape-key calibration at the stern. The
    # outside of the arc remains free to drift, as in the original wake.
    r = .5*base.TUG_SIZE[0]
    for i, axis in enumerate(follow):
        for key in axis.keyframe_points:
            f = key.co.x
            a = yaw.evaluate(f)
            b = mid[2]+boost*(a-mid[2])
            swing = r * (sin(b)-sin(a), cos(a)-cos(b))[i]
            push = (drift_gain-1.)*(roots[0][i].evaluate(f)-mid[i])
            key.co.y += (push+swing)/4.
        axis.update()
    for root in roots:
        for axis, zero, gain in zip(root,mid,(drift_gain,drift_gain,boost)):
            for key in axis.keyframe_points:
                key.co.y = zero+gain*(key.co.y-zero)
            axis.update()


def apply():
    sc = bpy.context.scene
    _track(sc)
    _expose(sc)
    _flock()
    _turn()
    _shelf(sc)
    _harbour(sc)
    _chords()
    _canopies(sc)
    _maintenance()
    _second_flight(sc)
    filmlook.motion_blur(sc, .5)
    samples = sc.cycles.samples
    filmlook.quality(sc,'wide')
    sc.cycles.samples = samples
    # Exterior. The second diffuse return inside the buildings cannot
    # resolve at this distance. Keep direct, reflected and transmitted light.
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 2
    sc.cycles.max_bounces = 5


def _shelf(sc):
    # Widen the scatter under the scud, retaining the low central glint
    # and the true compass bearing of the sun. The sea sees the same sky.
    if sc.world and sc.world.use_nodes:
        nt = sc.world.node_tree
        for n in list(nt.nodes):
            if n.type == 'MAP_RANGE':
                bounds = tuple(round(p.default_value, 3) for p in n.inputs[1:3])
                ramps = {(.753,.983):(.672,.994), (.62,1.):(.492,1.),
                         (.823,.611):(.807,.539), (.15,.015):(.177,.018)}
                if bounds in ramps:
                    n.inputs[1].default_value,n.inputs[2].default_value = ramps[bounds]
            if n.type == 'TEX_ENVIRONMENT' and n.label == 'belfast_sunset_puresky':
                recipients = [l.to_socket for l in n.outputs[0].links]
                contrast = nt.nodes.new('ShaderNodeGamma')
                contrast.label = 'Rain shelf'
                contrast.location = n.location + Vector((245,0))
                contrast.inputs[1].default_value = 1.17
                nt.links.new(n.outputs[0],contrast.inputs[0])
                for target in recipients:
                    nt.links.new(contrast.outputs[0],target)
    bank = bpy.data.objects.get('LOOK_Eastern cloud bank')
    if bank:
        # Let a narrow opening to the southeast rake the forward flange
        # instead of landing square in the specular lobe of every chord.
        bank.location = (258.,-224.,178.)
        bank.rotation_euler = (Vector((14.,-6.,159.))-bank.location).to_track_quat('-Z','Y').to_euler()
        bank.data.size,bank.data.size_y = 159.,48.
        bank.data.color = (1.,.271,.024)
    # Reduce print grain without softening any image detail.
    if sc.use_nodes:
        grain = sc.node_tree.nodes.get('FILM_lens_grain')
        if grain:
            grain.inputs[0].default_value = .59


def _filter(mat, multiplier):
    if not mat or not mat.use_nodes:
        return
    nt=mat.node_tree
    p=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if not p:
        return
    src=p.inputs['Base Color']
    tint=nt.nodes.new('ShaderNodeVectorMath')
    tint.operation='MULTIPLY'
    tint.location=p.location+Vector((-201.,-45.))
    if src.is_linked:
        nt.links.new(src.links[0].from_socket,tint.inputs[0])
    else:
        tint.inputs[0].default_value=src.default_value[:3]
    if isinstance(multiplier, bpy.types.NodeSocket):
        nt.links.new(multiplier,tint.inputs[1])
    else:
        tint.inputs[1].default_value=multiplier
    nt.links.new(tint.outputs[0],src)


def _harbour(sc):
    # A line of light under the lintel, through the two sliding leaves.
    _light(sc,'Loading threshold',(-26.,-1.,19.6),(-39.,-6.,6.),
           (1.,.55,.252), 5100., 10.5,1.42,101.)
    # Diffuse transmission of the lamps through rain-dulled clerestories.
    # Preserve the original dirt, transparency and framing of the glass.
    for i in range(4):
        m=bpy.data.materials.get('HALL_pane%d'%i)
        if not m:
            continue
        m.cycles.emission_sampling='NONE'
        nt=m.node_tree
        p=nt.nodes.get('Principled BSDF')
        t=sky._T(nt,'S1_Lit glass')
        g=t.new('ShaderNodeNewGeometry')
        point=g.outputs['Position']
        intensity=.0
        for x,y,r in ((-28.,6.,14.),(-25.,-20.,16.),(7.,-23.,11.),(18.,-23.,6.)):
            d=t.vmath('DISTANCE',point,(x,y,27.4))
            intensity=t.math('MAXIMUM',intensity,t.ramp(d,r,1.))
        variation=t.math('MULTIPLY_ADD',g.outputs['Random Per Island'],.97,.34)
        p.inputs['Emission Color'].default_value=(1.,.493,.195,1.)
        level=t.math('MULTIPLY',intensity,variation)
        t.link(t.math('MULTIPLY',level,(1.12,.7,1.24,.47)[i]),p.inputs['Emission Strength'])
    # Keep the aged paint texture under changes of pigment.
    for name,rgb in [('FLEET_oxide',(1.42,.87,.78)),('FLEET_tug',(.82,1.21,1.17)),
                     ('PORT_boom',(1.53,1.20,.65)), ('PORT_hoist',(1.4,1.1,.63)),
                     ('PLANT_ochre',(1.4,1.06,.73)),('PLANT_oxide',(1.47,1.,.75)),
                     ('PLANT_old_clad',(.77,1.24,.93)),('PLANT_cargo',(1.44,.85,.64)),
                     ('PLANT_salt',(1.48,1.04,.55)),('PLANT_cool',(.78,1.19,1.09)),
                     ('RING_Ferrous leachate',(1.68,1.02,.71)),
                     ('RING_Wash',(1.5,1.03,.86)),('RING_Scale',(1.52,1.38,1.18))]:
        _filter(bpy.data.materials.get(name),rgb)

    # The outer prisms throw light seaward. Concentrate the specular
    # return on the moving facets. The original mesh lights the cage.
    for az,point in zip(base.BEACON_AZ,base.BEACONS):
        if az not in (235,245) or not bpy.data.objects.get('RING_Marine U %d'%az):
            continue
        out=Vector((*base.bearing(az),0))
        pos=Vector(point)+out*.22
        lamp=_light(sc,'Seaward prism %d'%az,pos, pos+out*100-Vector((0,0,15)),
                    (1.,.91,.87),0.,.28,.23,62.)
        lamp.visible_diffuse=False
        for f,w in ((1,2850.),(13,0.),(25,2850.),(37,0.),(49,2850.),(85,0.),(361,2850.)):
            lamp.data.energy=w
            lamp.data.keyframe_insert('energy',frame=f)
        fc=lamp.data.animation_data.action.fcurves[0]
        for k in fc.keyframe_points:
            k.interpolation='CONSTANT'
        fc.modifiers.new('CYCLES')


def _maintenance():
    import region_ring as ring
    import numpy as np
    col=bpy.data.collections.get('RING')
    wall=bpy.data.materials.get('RING_Breakwater face')
    if not col or not wall:
        return
    # Pour batches and replacement plugs. Preserve the original 3D lips
    # and wave run-up. Use the tangent coordinates of the moulds.
    table=np.array([(1.05,1.07,1.),(1.95,1.47,.95),(.64,.74,.75),
                    (1.63,1.62,1.43),(1.,1.26,1.07),(1.43,.96,.76)])
    sets={245:[0,2,1,3,0,4,2,5,0,3],235:[2,0,3,0,1,5,4,0,2,1],
          225:[4,1,5,2,4,0,4,1,2,3]}
    closures={245:((2,3),(1,4),(0,9),(2,16),(2,17),(1,17),(1,28),(0,29),(2,38)),
              235:((0,6),(2,10),(1,10),(1,11),(0,20),(2,27),(2,28),(1,32),(0,33)),
              225:((1,37),(2,35))}
    mats={k:bpy.data.materials['RING_'+v] for k,v in
          dict(bleed='Ferrous leachate',oxide='Wash',steel='graphite',boot='Ballast black',
               alloy='Zinc',throat='Damp bore',salt='Scale',ochre='Faded safety',
               upper='Faded topside paint',grout='Grout repairs').items()}
    pitch=(ring.PITCH-2.65)/ring.SLOTS
    for az,rows in sets.items():
        ob=bpy.data.objects.get('RING_Cassette %03d'%az)
        if not ob:
            continue
        me=ob.data
        xyz=np.empty(len(me.vertices)*3,dtype=np.float32)
        me.vertices.foreach_get('co',xyz)
        x,y,z=xyz.reshape((-1,3)).T
        u=ring.OUTER*np.arctan2(x,base.WALL_R+y)
        r=np.hypot(x,base.WALL_R+y)
        bay=np.clip(np.floor(u/pitch+20.0).astype(int),0,39)
        panel=table[np.take(rows,bay//4)].copy()
        # Mineral salts washed down to a shifting line above the green.
        tide=np.clip((2.52+.38*np.sin(.59*u+az)+.19*np.sin(2.1*u)-z)*1.05,0.,1.)
        panel=panel*(1.-tide[:,None])+tide[:,None]*np.array((1.61,1.57,1.05))
        att=me.attributes.new('S1_aggregate','FLOAT_VECTOR','POINT')
        att.data.foreach_set('vector',(panel-1.).astype(np.float32).ravel())
        # Local losses around some mouths. Cut only the outer bevel ring.
        rng=np.random.default_rng(984+az)
        dx=u-(bay-19.5)*pitch
        for row,(h,d) in enumerate(ring.HOLES):
            dz=z-h
            radius=np.hypot(dx,dz)
            lip=(abs(radius-d*.5-.078)<.002)&(abs(r-599.81)<.002)
            angle=np.arctan2(dz,dx)
            phase=rng.uniform(-pi,pi,40)[bay]
            loss=np.maximum(0.,np.cos(angle-phase)-.52)*rng.uniform(.026,.31,len(x))
            loss*=lip*(rng.random(40)[bay]<.48)
            x+=loss*np.cos(angle)
            z+=loss*np.sin(angle)
        me.vertices.foreach_set('co',xyz)
        me.update()
        b=ring.Batch((col,mats))
        for j,(row,i) in enumerate(closures[az]):
            x=(i-19.5)*pitch
            h,d=ring.HOLES[row]
            # New zinc and old primer, with rust trails at weeping bolts.
            skin=('grout','ochre','boot','upper','bleed','oxide','steel')[j%7]
            start=len(b.mi)
            ring.blind(b,x,h,d/2,az*83+i+37*row)
            slot=b.slots.setdefault(skin,len(b.slots))
            for k in range(start,len(b.mi)):
                if b.mi[k] in (b.slots.get("bleed"),b.slots.get("boot")):
                    b.mi[k]=slot
        for j in (1,4,5,8):
            x=(j-5)*4*pitch
            ring.drip_patch(b,x+.41,7.2,az,.54,3.87,j)
            ring.drip_patch(b,x-.44,7.27,az,.28,2.28,j+5)
        b.save('S1 service plugs %d'%az,ob.location,ob.rotation_euler.z,True)
    t=sky._T(wall.node_tree,'S1_Weather')
    a=t.new('ShaderNodeAttribute',attribute_name='S1_aggregate')
    _filter(wall,t.vmath('ADD',a.outputs['Vector'],(1.,1.,1.)))


def _second_flight(sc):
    # A loose file following farther out over the tide race. Reuse the
    # articulated birds with their original independent beats and banks.
    for i,(depth,side,high) in enumerate(((58.,-24.,7.8),(51.,-16.,9.6),
                                          (80.,-32.,5.8),(69.,-20.,3.4),(89.,-11.,9.3))):
        src=bpy.data.objects.get('LIFE_Outer tern %d'%i)
        if not src:
            continue
        def duplicate(ob,parent):
            dup=ob.copy()
            sc.collection.objects.link(dup)
            dup.parent=parent
            for child in ob.children:
                duplicate(child,dup)
            return dup
        bird=duplicate(src,None)
        bird.name='S1_Outer flight %d'%i
        bird.delta_location=(.866*depth+.5*side,.5*depth-.866*side,high)


def _canopies(sc):
    import region_plant as plant
    if not bpy.data.collections.get('PLANT'):
        return
    # Weatherproof lights inside the steel brows above the switchroom doors.
    for i,k,w in ((0,(1.,.675,.46),124.), (2,(1.,.405,.139),179.)):
        az,x,r,width,depth,*_=plant.PUMP_HOUSES[i]
        door=plant.Part('S1_shelter',az,x,r)
        u,v=width*.35,depth*.5+.87
        door.box((u,v,3.11),(1.18,.30,.105),'graphite')
        door.box((u,v,3.036),(.99,.23,.066),'EMIT_recess')
        ob=door.finish()
        _light(sc,'Pump room %d'%az,(u,v,2.98),(u-.27,v+.41,.03),
               k,w,1.02,.21,127.,ob.name)
    foot=bpy.data.materials.get('RING_EMIT_Footlights')
    if foot:
        t=sky._T(foot.node_tree,'S1_Foot')
        p=foot.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
        if p.is_linked:
            t.link(t.math('MULTIPLY',p.links[0].from_socket,3.35),p)


def _chords():
    # The older north pair have chalked and lost the gloss of the
    # seaward steel. Keep the weather maps and the weld collars intact.
    for name in ('shell','cloud','mist'):
        m=bpy.data.materials.get('TOWER_'+name)
        if not m:
            continue
        t=sky._T(m.node_tree,'S1_Chalk')
        y=t.sep(t.new('ShaderNodeNewGeometry').outputs['Position'])[1]
        rear=t.ramp(y,-1.5,1.5)
        _filter(m,t.mix(rear,(1.,.96,.93),(.47,.445,.42)))
        p=m.node_tree.nodes.get('Principled BSDF')
        rough=p.inputs['Roughness']
        if rough.is_linked:
            t.link(t.math('MULTIPLY_ADD',rear,.19,rough.links[0].from_socket),rough)
