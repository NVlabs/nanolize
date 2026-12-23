"""Held at full thrust | colour negative in morning light.
One sun, one photographic sky, bounced daylight in the opening, and
the keyed ignition sources. All units linear before the print.
"""
import random
import bpy
from mathutils import Vector
import base
import shared as s
import filmlook

# Fixed meter readings by magazine. The very fast engineering camera
# looking directly into five running engines has its own neutral filter.
#               EV    flare
METER = {'S1': (1.78, 1.22), 'S2': (1.58, .90),
         'S3': (1.00, 1.06), 'S4': (1.00, 1.40),
         'S5': (-.26,  .42), 'S6': (.295, 1.08)}
WASH = {'Ridge': 1.10, 'Lips': 1.06, 'South': 1.16, 'North': .94}
EMISSION = {'SPARK':1., 'JETS':1., 'CHANNEL':1., 'BURST':1.,
            'SOUTH':1.06, 'NORTH':.94}

def _rng(name):
    return random.Random('AS506.39A.69.'+name)

def _scale(data, path, factors, socket=None):
    """Trim keyed watts or RGB in place, retaining the builders' timing."""
    if isinstance(factors, (float,int)):
        factors = (factors,)
    anim = data.animation_data
    curves = anim.action.fcurves if anim and anim.action else ()
    keyed=set()
    for fc in curves:
        if fc.data_path != path or fc.array_index >= len(factors): continue
        i=fc.array_index
        keyed.add(i)
        for p in fc.keyframe_points:
            p.co.y *= factors[i]
            p.handle_left.y *= factors[i]
            p.handle_right.y *= factors[i]
        fc.update()
    if len(factors)==1:
        if 0 not in keyed:
            if socket is not None: socket.default_value *= factors[0]
            else: setattr(data,path,getattr(data,path)*factors[0])
    else:
        v=getattr(data,path)
        for i,g in enumerate(factors):
            if i not in keyed: v[i]*=g

def _morning(scene):
    # Keep the photographic map, sun vector, 0.525 degree disc and
    # graduated density in shared.morning. Cool the sky return on silver.
    tree=scene.world.node_tree
    bg=tree.nodes.get('Background')
    if bg and bg.inputs[0].is_linked:
        tint=bg.inputs[0].links[0].from_node
        if tint.type=='VECT_MATH' and tint.operation=='MULTIPLY':
            tint.inputs[1].default_value=(.785,.969,1.245)
            bg.inputs['Strength'].default_value=.403
    for n in tree.nodes:
        if n.type=='MIX_RGB' and n.inputs[0].is_linked:
            n.inputs[1].default_value=(.374,.454,.515,1.)
            n.inputs[2].default_value=(.114,.167,.231,1.)

def _practicals():
    seen=set()
    for ob in bpy.data.objects:
        if ob.type!='LIGHT' or '_LAMP_' not in ob.name: continue
        light=ob.data
        if light in seen: continue
        seen.add(light)
        owner,kind=ob.name.split('_LAMP_',1)
        if owner=='BASE' and light.type=='SUN':
            light.energy=2.96
            continue
        if owner=='BASE' and kind in base.WASH:
            _scale(light,'energy',WASH.get(kind,1.))
            light.cycles.max_bounces=3
            continue
        rng=_rng(ob.name)
        dk=rng.uniform(-1.,1.)
        g=rng.uniform(.68,1.32)
        if owner=='SPARK':
            # Pyro mixture varies a little from chamber to chamber.
            _scale(light,'color',(1.,1.+.20*dk,1.+.48*dk))
            # In the start sequence the central powerhead lights first.
            # Give its much smaller reflection some extra prominence.
            trim=1.34 if base.SID=='S1' else 1.66
            if base.SID=='S2' and kind=='Extension.5': trim*=1.63
            _scale(light,'energy',trim*g)
            light.cycles.max_bounces=1
        elif owner in EMISSION:
            _scale(light,'color',(1.,1.+.17*dk,1.+.36*dk))
            _scale(light,'energy',g*EMISSION[owner])
        elif any(x in kind.lower() for x in ('flood','bank','pole','work')):
            light.color=(1.,.44,.16)
            _scale(light,'energy',0.)  # morning, banks off
        else:
            tube=any(x in kind.lower() for x in ('tube','strip','fluor'))
            if light.animation_data is None:
                light.color=((1.,.68+.04*dk,.41+.08*dk) if tube else
                             (1.,.44+.052*dk,.16+.060*dk))
            _scale(light,'energy',g)
            light.cycles.max_bounces=1

def _combustion(nt, volume):
    """Separate the orange radiant cores from the much colder smoky cap.
    Use the builder's burn fraction as the control. Do not touch extinction
    or the timing, extent or velocity of the flow.
    """
    power=volume.inputs['Emission Strength']
    colour=volume.inputs['Emission Color']
    field=next((n for n in nt.nodes if n.type=='ATTRIBUTE' and
                n.attribute_name=='flame'),None)
    if not (field and power.is_linked and colour.is_linked): return
    curve=nt.nodes.new('ShaderNodeMapRange')
    curve.name='LOOK_Radiant fraction'
    curve.interpolation_type='SMOOTHERSTEP'
    nt.links.new(field.outputs['Fac'],curve.inputs[0])
    # The material already raises flame to a power. Lift the weaker
    # incandescent pockets more than the bright centre. Pure soot remains
    # unlit since the product is still zero wherever the fuel is cold.
    for i,v in enumerate((.19,.92,2.36,1.60),1): curve.inputs[i].default_value=v
    master=nt.nodes.new('ShaderNodeMath')
    master.name='LOOK_Hot soot'
    master.operation='MULTIPLY'
    nt.links.new(power.links[0].from_socket,master.inputs[0])
    nt.links.new(curve.outputs[0],master.inputs[1])
    nt.links.new(master.outputs[0],power)
    tint=nt.nodes.new('ShaderNodeVectorMath')
    tint.name='LOOK_Kerosene'
    tint.operation='MULTIPLY'
    tint.inputs[1].default_value=(1.,1.31,.67)
    nt.links.new(colour.links[0].from_socket,tint.inputs[0])
    nt.links.new(tint.outputs[0],colour)

def _emitters():
    for mat in bpy.data.materials:
        if not mat.use_nodes or '_EMIT_' not in mat.name: continue
        owner,kind=mat.name.split('_EMIT_',1)
        gain=EMISSION.get(owner,1.)
        if owner=='SPARK':
            mat.cycles.emission_sampling='NONE'
        elif owner not in EMISSION:
            if any(k in kind.lower() for k in ('flood','bank','pole','work')):
                gain=0.
            else:
                gain=_rng(mat.name).uniform(.72,1.28)
        nt=mat.node_tree
        if owner=='BURST':
            for volume in [n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME']:
                _combustion(nt,volume)
        if gain==1.: continue
        # Preserve VDB temperature, density, animation and the gate on the
        # film-cooled section. Only the final radiance gets a printer trim.
        for node in list(nt.nodes):
            if node.type not in ('EMISSION','BSDF_PRINCIPLED','PRINCIPLED_VOLUME'): continue
            sock=node.inputs['Strength' if node.type=='EMISSION' else 'Emission Strength']
            if sock.is_linked:
                master=nt.nodes.new('ShaderNodeMath')
                master.name='LOOK_Emission'
                master.operation='MULTIPLY'
                master.inputs[1].default_value=gain
                nt.links.new(sock.links[0].from_socket,master.inputs[0])
                nt.links.new(master.outputs[0],sock)
            elif sock.default_value or nt.animation_data:
                _scale(nt,sock.path_from_id('default_value'),gain,socket=sock)

def _return(name, origin, aim, wh, rgb, watts, reach):
    """Finite, shadowed patches of reflected light at physical openings."""
    name='LOOK_'+name
    lamp=bpy.data.lights.new(name,'AREA')
    ob=bpy.data.objects.new(name,lamp)
    bpy.context.scene.collection.objects.link(ob)
    ob.location=origin
    ob.rotation_euler=(Vector(aim)-Vector(origin)).to_track_quat('-Z','Y').to_euler()
    lamp.shape='RECTANGLE'
    lamp.size,lamp.size_y=wh
    lamp.color=rgb
    lamp.energy=watts
    lamp.use_custom_distance=True
    lamp.cutoff_distance=reach
    lamp.cycles.max_bounces=1
    return lamp

def _spill():
    # The south opening below the deck and the sky slot east of engine 1.
    # Short indirect paths miss these grazing reflections in the deep well.
    _return('South opening',(.21,-11.9,-8.86),(0,1.,-1.4),
            (14.,3.7),(.64,.795,1.),176.,29.)
    _return('Apron',(9.61,.36,-10.94),(1.,2.,-.5),
            (9.,2.4),(.78,.87,1.),132.,23.)
    _return('Trench abutment',(1.13,-5.85,-5.60),(0.,4.84,2.18),
            (7.2,3.6),(.64,.83,1.),104.,20.)
    _return('East slot',(6.27,3.86,2.82),(2.36,2.,.06),
            (2.76,.86),(.59,.79,1.),18.,10.)
    # Light turned back up off the hot liner, below the two end stops.
    if base.T(base.N+1) > -4.9:
        far=_return('Throat',(5.87,1.95,2.54),(5.28,-.18,5.83),
                    (1.4,1.16),(1.,.405,.083),0.,9.)
        near=_return('SE liner',(5.96,-2.35,2.84),(5.21,-.09,5.84),
                     (1.56,.97),(1.,.421,.082),0.,7.8)
        # The cropped opening in the dies cannot see the fire directly.
        # A grazing return from the lower silver belt on the D fairing
        # catches the polished shafts only as the shoe clears them.
        glint=_return('D fairing',(5.64,-2.53,5.51),(5.21,-.09,5.84),
                      (.79,.156),(1.,.337,.051),0.,5.4)
        glint.diffuse_factor=.55
        bpy.data.objects[glint.name].parent=base.STACK
        def rise(x):
            x=min(1.,max(0.,x))
            return x*x*(3.-2.*x)
        for f,t in base.samples(0,base.N+2):
            power=.032*rise((t+4.9)/1.6)+.968*rise((t+3.5)/1.62)
            for lamp,e in ((far,346.),(near,211.),(glint,84.)):
                lamp.energy=e*power
                lamp.keyframe_insert('energy',frame=f)

def _paths(scene):
    c=scene.cycles
    size='wide' if base.SID=='S4' else 'close' if base.SID in ('S1','S6') else 'medium'
    saved=c.samples
    filmlook.quality(scene,size)
    c.samples=saved
    c.diffuse_bounces=2
    c.glossy_bounces=4
    c.transmission_bounces=6
    c.max_bounces=max(c.max_bounces,10)
    c.volume_bounces=max(c.volume_bounces,8)
    c.sample_clamp_direct=165.
    c.sample_clamp_indirect=9.
    c.blur_glossy=.65

def _print(scene):
    scene.view_settings.view_transform='AgX'
    ev,glare=METER[base.SID]
    scene.view_settings.exposure=ev
    metric=base.CAMERAS[base.SID][3]=='metric'
    # Restore the long negative's toe after looking through the humid air.
    # Close mounts have no such veil and keep more separation in the blacks.
    scene.view_settings.look='AgX - High Contrast' if metric else 'AgX - Medium High Contrast'
    scene.render.compositor_device='CPU'
    veil=s.film_print('LOOK_Print',scene=scene,engineering=not metric,
                      glare=glare,air_m=396. if metric else 0.)
    if base.SID=='S5':
        # White flame fills the bottom of the gate. Limit only the light
        # scattered back across the ice, leaving the core free to saturate.
        for n in scene.node_tree.nodes:
            if n.type=='GLARE' and n.name.startswith('LOOK_Print'):
                n.inputs['Maximum'].default_value=4.2 if n==veil else 5.5
    if metric:
        for n in scene.node_tree.nodes:
            if n.label=='Low altitude scattering':
                n.inputs[2].default_value=(.122,.166,.225,1.)
        if base.SID=='S4':
            veil.inputs['Size'].default_value=.43
            # The sunlit heads hide the halo faster than the black cap.
            veil.inputs['Strength'].default_value*=1.51

def apply():
    scene=bpy.context.scene
    _morning(scene)
    _practicals()
    _emitters()
    _spill()
    _paths(scene)
    _print(scene)
