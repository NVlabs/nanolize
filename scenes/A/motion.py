"""Gando. Wind from 020 true, towards the tail, all distances in metres.

Each part is independent. Only data made here is animated. Positions below
are in the aircraft's apron frame. No callbacks or run-time Python.
"""
from math import sin, cos, radians
import numpy as np
import bpy
from mathutils import Vector
import base


def _linear(idblock):
    anim = idblock.animation_data
    strip = anim.action.layers[0].strips[0]
    for curve in strip.channelbag(anim.action_slot).fcurves:
        for point in curve.keyframe_points:
            point.interpolation = 'LINEAR'


def _item(name, data, parent=None):
    ob = bpy.data.objects.new('MOTION_' + name, data)
    bpy.data.collections['MOTION'].objects.link(ob)
    ob.parent = parent
    return ob


def _mesh(name, points, faces, parent=None):
    data = bpy.data.meshes.new('MOTION_' + name)
    data.from_pydata(points.reshape((-1, 3)).tolist(), [], faces)
    data.update()
    return _item(name, data, parent)


def _grid(m, n):
    i = (np.arange(m-1)[:, None] * n + np.arange(n-1)).ravel()
    return np.column_stack((i, i+1, i+1+n, i+n)).tolist()


def _ease(a):
    a = np.clip(a, 0., 1.)
    return a*a*(3.-2.*a)


def _has(prefix):
    return any(ob.type == 'MESH' and ob.name.startswith(prefix)
               for ob in bpy.context.scene.objects)


def _passing_lamp():
    """Combined spill of the two sealed beams of a tender rounding the
    corner on the terminal side, off screen left. The low angle keeps the
    light mostly on the slab and along the curved underside of the nose.
    """
    if not _has(('NOSE_', 'APRON_')):
        return 0
    light = bpy.data.lights.new('MOTION_Turning tender', 'SPOT')
    light.color = (1., .555, .283)
    light.energy = 3000.
    light.spot_size = radians(33.)
    light.spot_blend = .92
    light.shadow_soft_size = .44
    light.volume_factor = .12
    light.cycles.max_bounces = 0
    ob = _item('Turning tender', light)
    s, t = -21., -30.
    last = None
    keys = ((-15,18.), (3,25.), (49,43.), (78,51.),
            (101,55.), (131,64.), (177,86.), (236,90.))
    for f in range(-8, 226, 2):
        yaw = radians(base._spline(keys, f)[0])
        v = 2.94 + .28*sin(.041*f-.5)
        s += sin(yaw)*v/12
        t += cos(yaw)*v/12
        bounce = .52*sin(.17*f-.3)+.21*sin(.34*f+1.7)+.27*sin(.08*f)
        ob.location = base.W(s, t, .87+.012*bounce)
        direction = base.W(sin(yaw), cos(yaw), -.024+.0035*bounce)
        q = direction.to_track_quat('-Z', 'Y')
        ob.rotation_euler = q.to_euler('XYZ', last) if last else q.to_euler('XYZ')
        last = ob.rotation_euler.copy()
        ob.keyframe_insert(data_path='location', frame=f)
        ob.keyframe_insert(data_path='rotation_euler', frame=f)
    _linear(ob)
    return 1


def _sky_break():
    """The cooler edge of a high opening, seen in reflection.

    Model only the residual radiance over the more uniform dome. Wind
    carries the torn edge towards the tail. The panes see different parts
    of it by parallax and by the different normals of their tangent seats.
    """
    if not _has(('GLASS_', 'BACK_')):
        return 0
    height = 490.
    u, v = np.meshgrid(np.linspace(-.04,1.56,221), np.linspace(.08,1.62,207))
    def smooth(seed, n, m):
        rng = np.random.default_rng(seed)
        grid = rng.standard_normal((m+1,n+1))
        x = (u-u.min()) / np.ptp(u) * (n-.001)
        y = (v-v.min()) / np.ptp(v) * (m-.001)
        i, j = x.astype(int), y.astype(int)
        a, b = _ease(x-i), _ease(y-j)
        return ((1-b)*((1-a)*grid[j,i]+a*grid[j,i+1]) +
                b*((1-a)*grid[j+1,i]+a*grid[j+1,i+1]))
    w = smooth(609,9,6)
    n = .56*smooth(511,16,7)+.31*smooth(32,57,21)+.13*smooth(35,122,55)
    x = u - .287 - .398*(v-.60) + .023*w + .014*n
    stripes = (.78*np.exp(-((x+.032)/.051)**2)+
               .62*np.exp(-((x-.033)/.023)**2)+
               .46*np.exp(-((x+.110)/.030)**2))
    strength = stripes*_ease((v-.18)/.28)*_ease((1.-v)/.35)
    strength *= np.clip(1.04+.24*w+.33*n, .22, 1.53)
    strength *= _ease((u+.04)/.115)*_ease((.82-u)/.14)
    # The next, broader break shows on the starboard wing in the high
    # view. It reaches the walk first, softer on the rubbed enamel.
    d = u-.935+.41*(v-.98)+.033*w+.025*n
    silver = np.exp(-(d/.094)**2)+.26*np.exp(-((d+.144)/.035)**2)
    silver *= _ease((v-.676)/.23)*_ease((1.44-v)/.38)
    strength += 2.06*silver*np.clip(1.+.32*w+.41*n,.15,1.57)
    pts = np.stack((u,v,np.zeros_like(v)),axis=-1)*height
    band = _mesh('Trade haze', pts, _grid(*v.shape))
    att = band.data.attributes.new('Radiance','FLOAT','POINT')
    att.data.foreach_set('value', strength.astype('f').ravel())
    band.rotation_euler = base.ROT
    for f in (-10, 226):
        travel = (f-1)*base.WIND_SPEED/base.FPS
        band.location = base.W(base.CLOVER_X+travel*base.WIND[0],
                               travel*base.WIND[1], base.CROWN_H+height)
        band.keyframe_insert(data_path='location',frame=f)
    _linear(band)
    for ray in ('camera','shadow','transmission','diffuse','volume_scatter'):
        setattr(band,'visible_'+ray,False)
    mat = bpy.data.materials.new('MOTION_Dawn opening')
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    nt = mat.node_tree
    nt.nodes.clear()
    def node(kind, x, y):
        q = nt.nodes.new('ShaderNode'+kind)
        q.location = x,y
        return q
    field = node('Attribute',-540,20)
    field.attribute_name = att.name
    emission = node('Emission',-280,0)
    emission.inputs[0].default_value = (.154,.249,.361,1.)
    nt.links.new(field.outputs['Fac'],emission.inputs[1])
    add = node('AddShader',-35,60)
    nt.links.new(node('BsdfTransparent',-280,140).outputs[0],add.inputs[0])
    nt.links.new(emission.outputs[0],add.inputs[1])
    nt.links.new(add.outputs[0],node('OutputMaterial',175,60).inputs[0])
    band.data.materials.append(mat)
    return 1


def _bake(ob, shape, frames):
    """Sample evenly. Catmull-Rom between the keys gives the shutter a
    continuous velocity, even on the fast little wrinkles at the tip."""
    for frame in frames:
        key = ob.shape_key_add(name='Wind %03d'%frame, from_mix=False)
        key.interpolation = 'KEY_CATMULL_ROM'
        key.data.foreach_set('co', np.asarray(shape(frame), dtype='f').ravel())
    keys = ob.data.shape_keys
    keys.name = ob.name + ' in wind'
    keys.use_relative = False
    for frame, k in ((frames[0],keys.key_blocks[0]), (frames[-1],key)):
        keys.eval_time = k.frame
        keys.keyframe_insert(data_path='eval_time',frame=frame)
    _linear(keys)


def _unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1.e-8)


def _cotton_material():
    mat = bpy.data.materials.new('MOTION_Washed cambric')
    mat.use_nodes = True
    tree = mat.node_tree
    p = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Sheen Weight'].default_value = .22
    p.inputs['Roughness'].default_value = .73
    col = tree.nodes.new('ShaderNodeAttribute')
    col.attribute_name = 'Yarn'
    col.location = (-370,300)
    tree.links.new(col.outputs['Color'],p.inputs['Base Color'])
    uv = tree.nodes.new('ShaderNodeTexCoord')
    uv.location = (-1020,-70)
    n = tree.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 181.
    n.inputs['Detail'].default_value = 2.
    n.location = (-785,-65)
    tree.links.new(uv.outputs['Generated'],n.inputs[0])
    bump = tree.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .16
    bump.inputs['Distance'].default_value = .00012
    bump.location = (-460,-55)
    tree.links.new(n.outputs[0],bump.inputs['Height'])
    tree.links.new(bump.outputs[0],p.inputs['Normal'])
    return mat


def _hip():
    """The folded corner of a washed handkerchief tucked through the
    belt. The spine carries the pin. Draw the curve out from it along
    unit tangents, so the length of fabric stays put as the gust relaxes.
    """
    belt = next((o for o in bpy.context.scene.objects
                 if o.name.startswith('CREW_Belt') and o.type == 'MESH'
                 and o.get('CREW_member')=='Chalk' and o.parent
                 and o.parent.name.startswith('CREW_Spine')
                 and o.matrix_basis.is_identity and not o.data.shape_keys
                 and o.animation_data is None), None)
    if belt is None:
        return 0
    # The pin sits between two of the belt loops, on the outboard hip.
    a = Vector((.077,-.160,.060))
    if min((v.co-a).length for v in belt.data.vertices) > .009:
        return 0
    rows, cols = 61, 33
    u = np.linspace(0.,1.,rows)[:,None]
    v = np.linspace(-1.,1.,cols)[None,:]
    x = u*(1.-.103*(v+1.))  # a corner, pulled out on the bias
    edge = (.00091*np.exp(-((abs(v)-.94)*21)**2) +
            .00107*np.exp(-((u-.979)*55)**2))
    def flutter(f):
        # A lull as the nearby shoulder bears down, then a pull before
        # the front arrives at the other cleaner. The fold reacts late.
        age = f-u[:,0]*4.1
        draw = (.47+.115*np.sin(.177*age-.5)+.086*np.sin(.385*age+1.3)+
                .25*np.exp(-((age-9)/5.2)**2)-.38*np.exp(-((age-39)/7.)**2)+
                .41*np.exp(-((age-60)/6.6)**2)+.22*np.exp(-((age-92)/5.)**2))
        draw = np.clip(draw,.04,1.)
        s = u[:,0]
        # Roll round the leather, then unfold outboard of the trousers.
        lip = _ease(s/.21)
        release = _ease((s-.17)/.48)
        a = -.94+1.32*lip+(.19+.70*draw)*release
        a += s*(.21*np.sin(.71*f-7*s)+.081*np.sin(13*s-.98*f))
        b = -.40+(.16+.12*draw)*lip+(-.65+1.18*draw)*release
        b += s*(.36*np.sin(.83*f-8*s+.74*np.sin(.309*f))+.146*np.cos(.55*f-13*s))
        d = np.stack((np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)),axis=-1)
        center = np.array([.081,-.152,.0675])+np.cumsum(d,axis=0)*(.221/rows)
        side = _unit(np.cross(d,[0,0,1]))
        up = np.cross(side,d)
        # Skew the point of the kerchief. Interpolate the moving triad
        # down the centre at the material coordinate of each thread.
        i = np.minimum((x*(rows-1)).astype(int),rows-2)
        w = (x*(rows-1)-i)[...,None]
        def spread(p):
            return p[i]*(1-w)+p[i+1]*w
        twist = (-.32+.76*np.sin(4*x-1.)+.67*x*np.cos(.52*f-5*x)
                 +.34*np.sin(f*.137-2.1*x)*x+.23*np.sin(11*x-.75*f)*x)
        twist *= _ease(x/.29)
        reach = .017+.043*_ease(x/.68)
        dip = .0039*np.sin(v*8.41+.71*np.cos(4*x)+x)
        dip += .0056*np.sin(3.31*v+1.83*x+.92*np.sin(x*5-.30*f)*x)
        dip += .0024*np.sin(8*x-2*v-.59*f)*x + edge
        t = np.sin(twist)*v*reach+np.cos(twist)*dip
        h = np.cos(twist)*v*reach-np.sin(twist)*dip
        return spread(center)+t[...,None]*spread(side)+h[...,None]*spread(up)
    ob = _mesh('Belt fold', flutter(-3), _grid(rows,cols), belt)
    ob.data.polygons.foreach_set('use_smooth', np.ones(len(ob.data.polygons),dtype=bool))
    # Woven pair of indigo lines, darker in the turned edge.
    thread = (.59*np.exp(-((u-.918)*39)**2)+.39*np.exp(-((u-.842)*56)**2)
              +.37*np.exp(-((abs(v)-.81)*15)**2)+.21*np.exp(-((abs(v)-.68)*16)**2))
    dye = np.array([.284,.36,.40]) - thread[...,None]*[.393,.439,.416]
    dye *= (.91+.095*np.sin(v*23+u*6)+.05*np.cos(u*27+v*8))[...,None]
    attr = ob.data.attributes.new('Yarn','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector', np.maximum(.03,dye).astype('f').ravel())
    ob.data.materials.append(_cotton_material())
    _bake(ob, flutter, range(-3,221))
    mod = ob.modifiers.new('Turned cotton', 'SOLIDIFY')
    mod.thickness = .0014
    mod.offset = 0.
    return 1


def _dry_air():
    """A thin layer of shell sand, seen in the grazing light.
    Integrated scattering across each of the shallow curls is stored at
    its vertices. Interleave the curls in depth and shear as they lift.
    """
    m = bpy.data.materials.new('MOTION_Hardstand fines')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    def node(kind, x, y):
        n = t.nodes.new('ShaderNode'+kind)
        n.location = x,y
        return n
    density = node('Attribute', -160,420)
    density.attribute_name = 'Column'
    # Forward scattering from the low beam at the edge of the stand.
    # Use a single-scatter source function, modulated by optical thickness.
    # The source has a cold sky component as well as tungsten.
    scatter = node('Emission',-160,-50)
    scatter.inputs['Color'].default_value = (.281,.201,.139,1.)
    m.cycles.emission_sampling = 'NONE'
    mix = node('MixShader', 80,80)
    t.links.new(density.outputs['Fac'],mix.inputs[0])
    t.links.new(node('BsdfTransparent',-160,176).outputs[0],mix.inputs[1])
    t.links.new(scatter.outputs[0],mix.inputs[2])
    t.links.new(mix.outputs[0],node('OutputMaterial',320,80).inputs[0])
    return m


def _eddies():
    """Dust just clear of the ground, where the joints meet the edge of
    a light pool. A little goes a long way in this raking view. The much
    heavier individual grains in the tar cuts belong to APRON.
    """
    if not _has('APRON_'):
        return 0
    mat = _dry_air()
    rng = np.random.default_rng(2047)
    # Centre frame, along and across the slab, m/s, height, density, life.
    puffs = [(-2, .35,-26.81, 2.42,.179,.22,65),
             (56, 4.2,-28.52, 3.25,.242,.231,72),
             (91, 7.0,-23.13, 3.67,.141,.163,51),
             (134, 6.3,-26.42, 3.06,.199,.211,58),
             (197, 2.1,-27.91, 2.79,.193,.176,65)]
    m,n = 13,69
    u,v = np.meshgrid(np.linspace(-1.,1.,n),np.linspace(0.,1.,m))
    faces = [[idx+j*m*n for idx in f] for j in range(4) for f in _grid(m,n)]
    for k,(center,x,y,speed,h,tint,life) in enumerate(puffs):
        stagger = np.array([0.,-.73,-1.52,.93])[:,None,None]
        theta = rng.uniform(0,6.28,(4,1,1))
        ripple = rng.normal(0.,.11,(4,m,n))
        seed = 11.*u + theta + v*2.3 + .32*np.sin(u*19+v*5)
        weight = (1-u*u)**1.68 * (1.-v)**1.24 * _ease(v*11.)
        weight = weight*(.42+.28*np.cos(seed)+.16*np.cos(2.26*seed)+
                         .13*np.sin(u*42+theta+v*1.46)+ripple)
        weight = np.maximum(0.,weight)*tint
        length = rng.uniform(1.07,2.63,(4,1,1))
        depth = np.array([.14,-.14,.53,-.56])[:,None,None]
        def roll(f):
            age = (f-center)/base.FPS
            zt = _ease((1-abs(f-center)/life)*1.52)
            lift = .51+.33*np.sin(seed*.43-4.4*age)+.16*np.cos(seed*.85-6.42*age)
            wave = .22*np.sin(4.25*u+theta+age*3.23)+.057*np.sin(12.*u+age*4.63)
            travel = speed*age+.114*sin(age*3.7)
            s = travel + u*length*(1.+.125*age) + stagger*(.83-.16*age)
            s += .25*wave + zt*(.15*v**2 + v*(.14*age+.09*np.sin(seed*.45)))
            t = depth+travel*base.WIND[1]+wave+zt*.19*v
            z = .004+zt*(.002+h*((.04+v)*(.31+1.07*lift)+.038*np.cos(seed+age*9)))
            return np.stack((s,t,np.maximum(z,.003)),axis=-1)
        start, end = center-life-3,center+life+3
        ob = _mesh('Wind off the joint %d'%k, roll(start), faces)
        ob.rotation_euler = base.ROT
        ob.location = base.W(x,y,0.)
        att = ob.data.attributes.new('Column','FLOAT','POINT')
        att.data.foreach_set('value',weight.astype('f').ravel())
        ob.data.materials.append(mat)
        ob.data.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
        for ray in ('shadow','glossy','diffuse','transmission','volume_scatter'):
            setattr(ob,'visible_'+ray,False)
        _bake(ob,roll,range(max(-5,start),min(end,224)+1,3))
    return len(puffs)


def apply():
    """Make the set that is in the scene move."""
    if bpy.data.collections.get('MOTION'):
        return
    bpy.context.scene.collection.children.link(bpy.data.collections.new('MOTION'))
    for label, fn in (('terminal turn', _passing_lamp), ('clearing sky', _sky_break),
                      ('cotton at waist', _hip), ('apron curls', _eddies)):
        try:
            count = fn()
            print('MOTION', label, count)
        except Exception as e:
            print('MOTION', label, 0, str(e))
