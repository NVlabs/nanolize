"""S2 · H99–224. A white needle draws clear of the bank over Niger."""
from math import atan2, sin, cos, pi
import bpy
import bmesh
import numpy as np
from mathutils import Vector
import base
import shared
import filmlook
import shot_s2_air

LENS = 139.
FSTOP = 6.3
# This small climb keeps the fin tip just clear of the cream band.
START = (171.75, 209.8, 22.45)
END = (206.3, 280.9, 27.04)


def _aim(ray, x, y):
    """Keep world Z vertical, with the sighted station at x,y in the gate."""
    az = atan2(ray.x, ray.y)
    alt = atan2(ray.z, ray.xy.length)
    for _ in range(5):
        q = Vector((sin(az)*cos(alt), cos(az)*cos(alt), sin(alt))).to_track_quat('-Z','Y')
        c = q.inverted() @ ray
        az += c.x/-c.z - (x-.5)*36./LENS
        alt += c.y/-c.z - (.5-y)*20.25/LENS
    return q


def _flight(cam):
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36.
    cam.data.clip_start = 1.
    cam.data.clip_end = 1200000.
    cam.data.lens = LENS
    cam.data.dof.focus_object = None
    # Constant relative velocity. Let the aeroplane gain a little on the
    # pan in bar 63 and carry the last drift through the optional clock.
    # An inertial correction of the head only, at most a few pixels.
    station = base.world((30.,0.,0.))
    for frame in range(1,127):
        t = (frame-1.)/125.
        pos = Vector(START).lerp(Vector(END),t)
        x = .610 - .145*t - .009*sin(pi*t) + .0007*sin(3.8*pi*t)
        y = .548 - .074*t - .006*sin(pi*t) + .0012*sin(3.1*pi*t+.47) - .0006*sin(5.7*pi*t)
        aim = _aim(station-pos,x,y)
        cam.location = pos
        cam.rotation_quaternion = aim
        cam.data.dof.focus_distance = (station-pos).dot(aim @ Vector((0,0,-1)))
        cam.keyframe_insert('location',frame=frame)
        cam.keyframe_insert('rotation_quaternion',frame=frame)
        cam.data.dof.keyframe_insert('focus_distance',frame=frame)
    for owner in (cam, cam.data):
        anim = owner.animation_data
        for curve in base._curves(anim.action,anim.action_slot):
            curve.extrapolation = 'LINEAR'
            for pt in curve.keyframe_points:
                pt.interpolation = 'LINEAR'
            curve.update()
    filmlook.dof(cam,'wide',fstop=FSTOP)


def _trim(light, ev):
    obj = bpy.data.objects.get(light)
    if obj and obj.type == 'LIGHT':
        obj.data.exposure += ev


def _gain(material, node, factor):
    m = bpy.data.materials.get(material)
    if m and m.use_nodes:
        n = m.node_tree.nodes.get(node)
        if n and n.type == 'VALUE':
            n.outputs[0].default_value *= factor
        elif n and n.type == 'MATH' and not n.inputs[1].is_linked:
            n.inputs[1].default_value *= factor


def _clear_lane():
    """Carry the scoured side of the existing dust lane across the flats.
    Cut away just the air-free centre, with zero density at the cut.
    All distances are in km on the moving 218 degree chart.
    """
    ob = bpy.data.objects.get('DUST_Suspended')
    if not ob:
        return
    me = ob.data
    tree = ob.active_material.node_tree
    fall = next(n for n in tree.nodes if n.type == 'MATH' and n.operation == 'EXPONENT')
    bm = bmesh.new()
    bm.from_mesh(me)
    load = bm.verts.layers.float.new('S2_Suspension')
    for vert in bm.verts:
        u,v = vert.co.x*.001-9.5, vert.co.y*.001-99.
        v -= .35*u + 1.38*sin(.37*u)
        rad = ((u/7.8)**2 + (v/5.3)**2)**.5
        p = min(1.,max(0.,(rad - .85)/.95))
        vert[load] = p*p*(3.-2.*p)
    bare = [f for f in bm.faces if all(v[load] == 0. for v in f.verts)]
    bmesh.ops.delete(bm, geom=bare, context='FACES')
    bm.to_mesh(me)
    bm.free()
    me.update()
    a = tree.nodes.new('ShaderNodeAttribute')
    a.attribute_name = a.name = 'S2_Suspension'
    a.location = (fall.location.x-460,fall.location.y-275)
    k = tree.nodes.new('ShaderNodeMath')
    k.name = 'S2_Clear lane'
    k.operation = 'MULTIPLY'
    k.location = (fall.location.x-215,fall.location.y-195)
    tree.links.new(fall.inputs[0].links[0].from_socket,k.inputs[0])
    tree.links.new(a.outputs['Fac'],k.inputs[1])
    tree.links.new(k.outputs[0],fall.inputs[0])


def _tangent_ice():
    """Extend RIM's fine outflow above the copper. Two broken, very thin
    paths through distant ice. The upper air over the aircraft stays clear.
    """
    col = bpy.data.collections.get('RIM')
    if not col:
        return
    mat = bpy.data.materials.new('RIM_EMIT_Far ice')
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    tree = mat.node_tree
    tree.nodes.clear()
    def node(kind,label,x,y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = 'RIM_'+label
        n.location = x,y
        return n
    field = node('Attribute','Ice column',-580,0)
    field.attribute_name = 'RIM_Outflow'
    shade = node('BsdfTransparent','Clear',-270,0)
    lit = node('Emission','High scatter',-270,-165)
    for f,v in [(-15,.65),(15,.86),(57,1.),(140,1.15)]:
        lit.inputs[1].default_value = v
        lit.inputs[1].keyframe_insert('default_value',frame=f)
    mix = node('MixShader','Extinction',-20,140)
    out = node('OutputMaterial','Far air',220,140)
    tree.links.new(field.outputs['Color'],lit.inputs[0])
    tree.links.new(field.outputs['Alpha'],mix.inputs[0])
    tree.links.new(shade.outputs[0],mix.inputs[1])
    tree.links.new(lit.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],out.inputs[0])
    # Along the tangent 1 mrad is about a quarter kilometre. Resolve
    # streaks down to about 45 m in height, without volume sampling.
    rng = np.random.default_rng(730630)
    for name,dist,az,asl,width,depth,tilt,level in (
            ('Shear',247000.,217.2,13300.,13.,1040.,-80.,.105),
            ('Anvil',314000.,228.7,12050.,11.,1210.,61.,.094)):
        x,y = np.meshgrid(np.linspace(-1.,1.,323),np.linspace(-1.,1.,42))
        def eddies(dx,dy):
            u,v = (x+1)*dx,(y+1)*dy
            grid = rng.normal(size=(2*dy+2,2*dx+2))
            i,j = u.astype(int),v.astype(int)
            a,b = u-i,v-j
            a,b = a*a*(3-2*a),b*b*(3-2*b)
            return ((1.-b)*((1.-a)*grid[j,i]+a*grid[j,i+1])+
                    b*((1.-a)*grid[j+1,i]+a*grid[j+1,i+1]))
        large,small = eddies(4,2),eddies(19,5)
        curl = .09*eddies(5,1)+.032*small+.019*eddies(44,4)
        fold = y + curl + .13*np.sin(5.7*x)
        peak = np.exp(-((fold+.05)/.21)**2) + .47*np.exp(-((fold-.31+.2*x)/.092)**2)
        density = peak * np.clip(.45+.34*large+.22*small+.14*eddies(86,12),0.,1.15)
        taper = np.minimum(1.,np.minimum(1.-abs(x),1.-abs(y))*5.)
        alpha = level*density*taper*taper*(3.-2.*taper)
        bearing = np.radians(az+x*width*.5)
        height = asl + y*depth + x*tilt*width*.5
        xyz = np.stack((dist*np.sin(bearing),dist*np.cos(bearing),
                        height-base.ALTITUDE-base.sag(dist)),axis=-1)
        brightness = np.clip(.76+.18*x+.42*fold+.07*small,.29,1.12)
        rgba = np.stack((brightness*.45,brightness*.53,brightness*.63,alpha),axis=-1)
        ids = np.arange(x.size).reshape(x.shape)
        quads = np.stack((ids[:-1,:-1],ids[1:,:-1],ids[1:,1:],ids[:-1,1:]),-1).reshape(-1,4)
        quads = quads[np.any(alpha.ravel()[quads] > 0.,axis=1)]
        used,remap = np.unique(quads,return_inverse=True)
        ob = base._mesh(col,name,xyz.reshape(-1,3)[used].tolist(),remap.reshape(-1,4).tolist())
        a = ob.data.attributes.new('RIM_Outflow','FLOAT_COLOR','POINT')
        a.data.foreach_set('color',rgba.reshape(-1,4)[used].astype('f').ravel())
        ob.data.materials.append(mat)
        base._camera_only(ob)
        for frame in (-12,144):
            ob.location = base.deck_offset(frame+98,'BANK')
            ob.keyframe_insert('location',frame=frame)
        for fc in base._curves(ob.animation_data.action,ob.animation_data.action_slot):
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def _shoulder():
    """Catch the low sky *after* its animation, along the port window sill."""
    mat = bpy.data.materials.get('HULL_EMIT_Keel')
    if not mat or not mat.use_nodes:
        return
    tree = mat.node_tree
    source = tree.nodes.get('Low sky')
    if not source or source.type != 'VALUE':
        return
    value = source.outputs[0]
    scale = tree.nodes.new('ShaderNodeMath')
    scale.name = scale.label = 'S2_Reflected horizon'
    scale.operation = 'MULTIPLY'
    scale.location = (source.location.x,source.location.y-170)
    # Leading end meets the weaker physical reflection on the moving
    # nose joint. Let the brighter section develop past the front door.
    for frame,gain in ((-15,1.35),(1,1.82),(15,3.40),(29,4.75),(57,4.82),(144,4.15)):
        scale.inputs[1].default_value = .72*gain
        scale.inputs[1].keyframe_insert('default_value',frame=frame)
    for link in list(value.links):
        tree.links.new(scale.outputs[0],link.to_socket)
    # The separate flight deck finish ends at station 8.02. Ease in
    # the extra sky over a whole bay so it never starts on that seam.
    coords = tree.nodes.new('ShaderNodeTexCoord')
    coords.name = 'S2_Lacquer'
    coords.location = (source.location.x-675,source.location.y-435)
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    split.name = 'S2_Station'
    split.location = (source.location.x-450,source.location.y-435)
    fade = tree.nodes.new('ShaderNodeMapRange')
    fade.name = 'S2_Cheek light'
    fade.location = (source.location.x-225,source.location.y-435)
    fade.interpolation_type = 'SMOOTHSTEP'
    fade.inputs[1].default_value = 8.02
    fade.inputs[2].default_value = 11.48
    fade.inputs[3].default_value = .13
    fade.inputs[4].default_value = 1.
    tree.links.new(coords.outputs['Object'],split.inputs[0])
    tree.links.new(split.outputs[0],fade.inputs[0])
    shading = tree.nodes.new('ShaderNodeMath')
    shading.name = 'S2_Forebody return'
    shading.location = (source.location.x+210,source.location.y-425)
    shading.operation = 'MULTIPLY'
    tree.links.new(value,shading.inputs[0])
    tree.links.new(fade.outputs[0],shading.inputs[1])
    tree.links.new(shading.outputs[0],scale.inputs[0])


def _horizon():
    """Keep the southern paths towards the axis darker than the west.
    Meter the angular field, including its reflection in the jet. Retain
    the same moving horizon, phase, drift and gain curves as the set.
    """
    mat = bpy.data.materials.get(base.RIM_MAT)
    if not mat or not mat.use_nodes:
        return
    tree = mat.node_tree
    rim = tree.nodes.get('RIM_Tangent light')
    emission = next((n for n in tree.nodes if n.type=='EMISSION'), None)
    if not rim or not emission or not emission.inputs[1].is_linked:
        return
    direction = rim.inputs.get('Direction')
    if not direction or not direction.is_linked:
        return
    def node(kind,name,x):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = n.label = 'S2_'+name
        n.location = (emission.location.x + x, emission.location.y-480)
        return n
    west = node('VectorMath','West of the shadow',-720)
    west.operation = 'DOT_PRODUCT'
    west.inputs[1].default_value = base.bearing(310)
    tree.links.new(direction.links[0].from_socket,west.inputs[0])
    rise = node('MapRange','Twilight',-486)
    rise.interpolation_type = 'SMOOTHSTEP'
    for i,val in enumerate((-.18,.17,.452,.88),1):
        rise.inputs[i].default_value = val
    tree.links.new(west.outputs[1],rise.inputs[0])
    meter = node('Math','Air',-230)
    meter.operation = 'MULTIPLY'
    tree.links.new(emission.inputs[1].links[0].from_socket,meter.inputs[0])
    # Near the horizon preserve the cream. Lift the dark paths under
    # it by .45 stop so a little of the layered air reaches the eye.
    deep = node('MapRange','Lower air',-712)
    deep.location.y -= 366
    deep.interpolation_type = 'SMOOTHSTEP'
    for i,v in enumerate((.002,-.012,1.,1.37),1):
        deep.inputs[i].default_value = v
    tree.links.new(rim.inputs['Height'].links[0].from_socket,deep.inputs[0])
    shade = node('Math','Shadow',-470)
    shade.location.y -= 366
    shade.operation = 'MULTIPLY'
    tree.links.new(rise.outputs[0],shade.inputs[0])
    tree.links.new(deep.outputs[0],shade.inputs[1])
    tree.links.new(shade.outputs[0],meter.inputs[1])
    tree.links.new(meter.outputs[0],emission.inputs[1])


def _return(sc,name,az,el,point,distance,size,tint,watts,parts=None,fill=False,ev=0.):
    """Resolved patches of sky in the lacquer, glazing and rolled edges."""
    lamp = bpy.data.lights.new('S2_'+name,'AREA')
    obj = bpy.data.objects.new(lamp.name,lamp)
    sc.collection.objects.link(obj)
    lamp.shape = 'ELLIPSE'
    lamp.size,lamp.size_y = size
    lamp.color = tint
    lamp.exposure = ev
    obj.visible_diffuse = fill
    offset = distance * base.bearing(az,el)
    obj.location = base.world(point) + offset
    obj.rotation_euler = (-offset).to_track_quat('-Z','Y').to_euler()
    if parts:
        receivers = bpy.data.collections.new(obj.name+' receivers')
        sc.collection.children.link(receivers)
        for part in base.jet().children_recursive:
            if part.type in ('MESH','CURVE') and part.name.startswith(parts):
                receivers.objects.link(part)
        obj.light_linking.receiver_collection = receivers
    for f,w in watts:
        lamp.energy = w
        lamp.keyframe_insert('energy',frame=f)
    return obj


def _slant_light():
    """Direct and hemispheric light on the distant layers. Same incident
    ray, angular radius, moving filter and Oren-Nayar limit as the scene
    (zero diffuse roughness). Integrate the partial cover in one path."""
    cone=bpy.data.objects.get(base.CONE+'.Filter')
    if not cone:
        return
    for mat in ['DUNES_Sand and reg','SILK_EMIT_High ice']:
        if mat not in bpy.data.materials:
            continue
        m=bpy.data.materials[mat]
        nt=m.node_tree
        old=next((n for n in nt.nodes if n.type=='BSDF_DIFFUSE'),None)
        if not old or not old.inputs[0].is_linked:
            continue
        s=old.inputs[0].links[0].from_socket
        out=old.outputs[0].links[0].to_socket
        x0,y0=old.location
        def bind(kind,tag,xy,*args,op=None,port=0):
            n=nt.nodes.new("ShaderNode"+kind)
            n.name=n.label='S2_'+tag
            n.location=x0+xy[0]*214,y0-580-xy[1]*264
            if op: n.operation=op
            for i,a in enumerate(args):
                if a is None: continue
                if isinstance(a,bpy.types.NodeSocket): nt.links.new(a,n.inputs[i])
                else: n.inputs[i].default_value=a
            return n.outputs[port]
        axis=bind('TexCoord','Footprint',(-11,0),port='Object')
        axis.node.object=cone
        xy=bind('VectorMath','Solar plane',(-10,0),axis,(1.,1.,0.),op='MULTIPLY')
        length=bind('VectorMath','Radius',(-9,0),xy,op='LENGTH',port=1)
        r=bind('Math','Outside umbra',(-8,0),length,float(cone.parent['radius_m']),op='SUBTRACT')
        dist=bind('Math','Penumbra',(-7,0),r,shared.SHADOW_RANGE,op='DIVIDE')
        frac=bind('ValToRGB','Visible fraction',(-6,0),dist)
        ref=cone.active_material.node_tree.nodes['Direct fraction'].color_ramp
        ramp=frac.node.color_ramp
        for i,stop in enumerate(ref.elements):
            e = ramp.elements[i] if i<2 else ramp.elements.new(stop.position)
            e.position,e.color=stop.position,stop.color
        normal=bind('NewGeometry','Slope',(-6,2),port='Normal')
        cos=bind('VectorMath','Incidence',(-5,2),normal,base.U,op='DOT_PRODUCT',port=1)
        cos=bind('Math','Lit slope',(-4,2),cos,0.,op='MAXIMUM')
        daylight=bind('Math','Daylight',(-4,0),frac,base.SUN_POWER/pi,op='MULTIPLY')
        intensity=bind('Math','Direct light',(-3,0),daylight,cos,op='MULTIPLY')
        sun=bind('VectorMath','Sun',(-2,0),(1.,.975,.93),None,None,intensity,op='SCALE')
        air=bind('RGB','Sky on the deck',(-2,2))
        for f,k in ((-1,.94),(71,1.),(132,1.034)):
            air.default_value=(k*.028,k*.048,k*.087,1.)
            air.keyframe_insert('default_value',frame=f)
        total=bind('VectorMath','Incident',(-1,0),sun,air,op='ADD')
        rad=bind('VectorMath','Scattered radiance',(0,0),s,total,op='MULTIPLY')
        if mat.startswith('DUNES'):
            cross=out.node
            # Main range dissolve. Remove only the sub-pixel stochastic
            # dither used to change guides between opaque and transparent.
            fade=cross.inputs[0].links[0].from_socket
            if fade.node.operation=='ADD' and fade.node.inputs[0].is_linked:
                fade=fade.node.inputs[0].links[0].from_socket
            rem=bind('Math','Ground fraction',(0,1),1.,fade,op='SUBTRACT')
            rad=bind('VectorMath','Haze',(1,0),rad,None,None,rem,op='SCALE')
            tr=bind('BsdfTransparent','To far rim',(1,1),fade)
            emit=bind('Emission','Sand return',(2,0),rad)
            mix=bind('AddShader','Long view',(3,0),emit,tr)
            out=cross.outputs[0].links[0].to_socket
            nt.links.new(mix,out)
        else:
            emit=bind('Emission','Sky on ice',(1,0),rad)
            nt.links.new(emit,out)
        m.cycles.emission_sampling='NONE'


def _resolve(sc):
    # The measured RIM maps already include the atmospheric fluctuations
    # along the whole SW sightline. Keep only the broad component in the
    # shared sky outside these maps, seen here in paint and glass.
    tree=bpy.data.materials[base.RIM_MAT].node_tree
    rim=tree.nodes.get('RIM_Tangent light')
    if rim:
        tree.links.new(tree.nodes['Air'].outputs[0],rim.inputs['Shared'])
    # Slant lookup. Linear tent filtering per tap instead of a cubic
    # reconstruction at each of the five levels through the dust.
    def nodes(name):
        m = bpy.data.materials.get(name)
        return m.node_tree.nodes if m else ()
    for n in nodes('DUST_EMIT_Scatter'):
        if n.type=='TEX_IMAGE':
            n.interpolation='Linear'
    for label in ('SILK_EMIT_High ice','SILK_EMIT_Falling ice'):
        for n in nodes(label):
            if n.type=='TEX_NOISE':
                n.inputs['Detail'].default_value=min(3.,int(n.inputs['Detail'].default_value))
                if n.name not in ('Shreds','Erosion'):
                    n.inputs['Distortion'].default_value=0.
    for n in nodes('DUNES_Sand and reg'):
        if n.type=='TEX_NOISE':
            n.inputs['Detail'].default_value=min(3.,int(n.inputs['Detail'].default_value))
    # In the open sky and analytically shaded ice the samples converge
    # early. The moving airframe still gets the full adaptive budget.
    sc.cycles.adaptive_min_samples=16
    sc.cycles.max_bounces=3
    sc.cycles.diffuse_bounces=1
    sc.cycles.glossy_bounces=2


def _bank_light(sc):
    """Inside totality most of the light comes from beyond the tail.
    Roll that warm light over the crown, preserving the cool underside.
    The original energy keys open the bank during bar 63.
    """
    tree = sc.world.node_tree if sc.world else None
    bg = tree.nodes.get('LOOK_Return') if tree else None
    if bg:
        k = tree.nodes.new('ShaderNodeVectorMath')
        k.name = 'S2_Diffuse skylight'
        k.operation = 'MULTIPLY'
        k.location = (bg.location.x-210,bg.location.y-120)
        k.inputs[1].default_value = (.45,.56,.68)
        tree.links.new(bg.inputs[0].links[0].from_socket,k.inputs[0])
        tree.links.new(k.outputs[0],bg.inputs[0])
    ice = bpy.data.objects.get('LOOK_Southern ice')
    if ice:
        ice.data.color = (1.,.49,.20)
        ice.data.size,ice.data.size_y = 126.,27.
        az = base.bearing(225.,10.)
        ice.location = base.world((33,0,0)) + 140.*az
        ice.rotation_euler = (-az).to_track_quat('-Z','Y').to_euler()
        # Let the edge go round the joins onto the hardware, too.
        receivers = ice.light_linking.receiver_collection
        for part in base.jet().children_recursive:
            if part.name.startswith(('H01.Nose.','H01.AftLight','H01.HighLight',
                                     'H01.SlidingLight','H01.Strake','GLASS_',
                                     'H01.Probe','H01.Aerial')):
                if part.type in ('MESH','CURVE') and part.name not in receivers.objects:
                    receivers.objects.link(part)
    _trim('LOOK_Southern ice',1.53)
    _trim('LOOK_Northern horizon',1.2)
    _trim('H_LAMP_Warm',-2.84)
    _trim('H_LAMP_Cool',-.20)
    bpy.data.objects['H_LAMP_Warm'].visible_diffuse = False


def _panels():
    """Re-use the registered panel charts and the heat stain in each
    trunk. Increase sheen differences across the lap seams. The front
    shield and trim retain their own surface treatments."""
    def grade(mat,source,limits,channels):
        m = bpy.data.materials.get(mat)
        if not m:
            return
        tree = m.node_tree
        tex = tree.nodes.get(source)
        if tex and tex.type == 'TEX_IMAGE':
            tex = next((l.to_node for l in tex.outputs['Color'].links
                        if l.to_node.type=='SEPXYZ'),None)
        if not tex:
            return
        signal = tex.outputs['Fac'] if tex.type=='TEX_NOISE' else tex.outputs[0]
        bs = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        for i,(channel,weight) in enumerate(channels):
            x,y = bs.location
            socket = bs.inputs[channel]
            n = tree.nodes.new('ShaderNodeMapRange')
            n.name = 'S2_'+channel
            n.location = x-520,y-930-i*390
            n.interpolation_type = 'SMOOTHSTEP'
            for j,v in enumerate((*limits,1.-weight,1.+weight),1):
                n.inputs[j].default_value = v
            tree.links.new(signal,n.inputs[0])
            color = socket.type=='RGBA'
            scale = tree.nodes.new('ShaderNodeVectorMath' if color else 'ShaderNodeMath')
            scale.location = n.location.x+245,n.location.y
            scale.name = 'S2_Polish '+channel
            scale.operation = 'SCALE' if color else 'MULTIPLY'
            if socket.is_linked:
                tree.links.new(socket.links[0].from_socket,scale.inputs[0])
            else:
                scale.inputs[0].default_value = tuple(socket.default_value)[:3] if color else socket.default_value
            tree.links.new(n.outputs[0],scale.inputs[3 if color else 1])
            tree.links.new(scale.outputs[0],socket)
    # Measured neutral of the 8-bit surface charts is 128/255.
    grade('HULL_EMIT_Keel','SF_SF_Pressure shell',(.400,.604),
          [('Roughness',-.11),('Base Color',.095)])
    for part in ('steel','scorch','alloy'):
        grade('HULL_EMIT_Heat_'+part,'SF_Heat stain',(.32,.68),
              [('Roughness',.095),('Base Color',-.19)])
        _gain('HULL_EMIT_Heat_'+part,'LOOK_meter',1.24)
    _gain('HULL_EMIT_Intake cheek','LOOK_meter',1.28)


def _relief():
    # Four distant lobes sweep past each other. Keep the first lip
    # catching, put a little more shadow in the folds underneath.
    mat = bpy.data.materials.get('BANK_EMIT_Penumbra')
    if not mat: return
    tree=mat.node_tree
    for name,tint in [('Outflow',(.93,.92,1.06)),('Windward',(1.,1.04,1.02)),
                      ('Tumbling',(.82,1.15,.74)),('Undercut',(.76,.81,.76))]:
        n = tree.nodes.get('BANK_'+name)
        if n is None: continue
        signal = n.outputs[0]
        target = [link.to_socket for link in signal.links]
        k=tree.nodes.new('ShaderNodeVectorMath')
        k.operation='MULTIPLY'
        k.name='S2_'+name+' light'
        k.inputs[1].default_value=tint
        k.location=n.location.x+210,n.location.y-110
        tree.links.new(signal,k.inputs[0])
        for dest in target: tree.links.new(k.outputs[0],dest)
    tree.nodes['BANK_Warmth'].inputs[2].default_value=(1.,.63,.37,1.)


def _catch():
    # Use the low-angle light predominantly where the upwind rim
    # faces the break. Read the adjacent optical depth in the same
    # coordinates as the ice, downhill of the little crests.
    m=bpy.data.materials.get('SILK_EMIT_High ice')
    if not m:
        return
    t=m.node_tree
    main=t.nodes['Optical properties']
    coords=main.inputs[0].links[0].from_socket
    x,y=main.location
    def calc(kind,name,op,l,i,*args,output=0):
        n=t.nodes.new('ShaderNode'+kind)
        n.name='S2_'+name
        n.location=x+l*220,y-3550-i*245
        if op: n.operation=op
        for j,k in enumerate(args):
            if k is None: continue
            if isinstance(k,bpy.types.NodeSocket): t.links.new(k,n.inputs[j])
            else: n.inputs[j].default_value=k
        return n.outputs[output]
    w,h=main.image.size
    # The two sampled columns lie toward and away from the west.
    def look(u,v,j):
        co=calc('VectorMath','Across the crest','ADD',0,j,coords,(u/w,v/h,0.))
        s=calc('TexImage','Ice beside','',1,j,co,output=1)
        s.node.image=main.image
        return s
    a=look(2.,3.7,0)
    b=look(-3.,-4.,2)
    d=calc('Math','Into the light','SUBTRACT',3,0,b,a)
    k=calc('MapRange','Shade','',4,0,d,-.38,.53,.51,1.96)
    k.node.interpolation_type='SMOOTHSTEP'
    src=t.nodes['Cloud scatter'].inputs[1]
    v=calc('Math','Western light','MULTIPLY',5,0,k,src.links[0].from_socket)
    t.links.new(v,src)
    # Reduce the brightness of the longest falls in the distance.
    _gain('SILK_EMIT_Falling ice','LOOK_meter',.66)


def _lighting(sc):
    sc.view_settings.exposure += .10
    _horizon()
    _bank_light(sc)
    _gain('BANK_EMIT_Penumbra','BANK_Crest',.65)
    _gain('SILK_EMIT_High ice','LOOK_meter',1.154)
    _gain('DUST_EMIT_Scatter','Column density',.8)
    _gain('DUST_EMIT_Scatter','LOOK_meter',1.318)
    _gain('DUNES_Sand and reg','DUNES_Crosswind detail',1.34)
    _gain('DUNES_Sand and reg','DUNES_Fold detail',1.88)
    _gain('DUNES_Sand and reg','DUNES_Land level',1.94)
    _shoulder()
    _gain('HULL_EMIT_Daylight on red','LOOK_meter',1.28)
    # Broad raking light above the thin copper. Only a little cold
    # fill below the window line. Nothing direct from the Sun yet.
    _return(sc,'Western blue',227.5,17.7,(35,-7,-1),120,(19,4.5),
            (.55,.81,1.),[(-32,1030),(1,1890),(43,3090),(80,3160),(150,3310)],
            ('H01.Port.','HULL_Port'),ev=-.57)
    _return(sc,'Pearl',341,32,(16,0,0),56,(34,22),
            (.55,.79,1.),[(-24,2060),(43,3560),(83,3870),(168,4020)],ev=.58)
    _return(sc,'High scatter',250,41,(30,0,0),91,(99,62),
            (1.,.765,.525),[(-46,16160),(1,19540),(57,24230),(145,26940)],fill=True,ev=.05)
    _return(sc,'Flight deck sky',345,59,(7,-1,.4),79,(21,8),
            (.46,.68,1.),[(-32,410),(29,820),(92,885),(160,912)],
            ('H01.AftLight','H01.HighLight','H01.SlidingLight','GLASS_'),ev=.7)
    _return(sc,'Low copper',5,-3.5,(4,0,-.5),115,(19,4.4),
            (1.,.57,.28),[(-21,8990),(15,11220),(57,12900),(140,13180)],
            ('H01.Monocoque','H01.Probe','H01.Strake','H01.Nose.'),ev=-.73)
    _return(sc,'Cloud fill',63,-3,(4,0,-.25),38,(45,8),
            (.52,.78,1.),[(-25,1750),(43,2130),(146,2400)],fill=True,ev=-2.45)


def apply():
    sc = bpy.context.scene
    _flight(sc.camera)
    _clear_lane()
    _tangent_ice()
    _lighting(sc)
    _panels()
    _relief()
    _catch()
    _slant_light()
    filmlook.motion_blur(sc,.5)
    grain = sc.node_tree.nodes.get('FILM_lens_grain') if sc.node_tree else None
    if grain:
        grain.inputs[0].default_value = .47
    samples = sc.cycles.samples
    filmlook.quality(sc,'wide',threshold=.027)
    sc.cycles.samples = samples
    sc.cycles.use_light_tree = False
    sc.cycles.filter_width = 1.82
    _resolve(sc)
    # The cruise flame at the exits, and smooth air on the
    # camera and on the aircraft (seeded noise, keyed into the file).
    shot_s2_air.flames(sc)
    shot_s2_air.smooth_air(sc, sc.camera)
    sc.frame_set(sc.frame_current)
