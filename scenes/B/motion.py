"""Gando • wind low over the field, glints on water, activity on the apron.

B is the time of the complete run. All moving parts use the same offset as
BASE_FIELD. Paths and optical density are analytic and baked at build time.
"""
from math import sin, cos, exp, pi, radians, sqrt
from random import Random
import bpy
import base

_PREFIX = 'MOTION_'
_HDG = radians(base.WIND_FROM - base.HEADING)


def _match(prefix, parent=None):
    return [ob for ob in bpy.context.scene.objects
            if ob.type == 'MESH' and ob.name.startswith(prefix)
            and (parent is None or ob.parent == parent)]


def _collection():
    col = bpy.data.collections.get('MOTION')
    if col is None:
        col = bpy.data.collections.new('MOTION')
        bpy.context.scene.collection.children.link(col)
    return col


def _mesh(name, verts, faces, mat, coords, opacity, parent=None):
    """Local single scattering. Neither the dust nor the sea glints light the set."""
    me = bpy.data.meshes.new(_PREFIX+name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(mat)
    field = me.attributes.new('MOTION_wind', 'FLOAT_VECTOR', 'POINT')
    field.data.foreach_set('vector', [v for pt in coords for v in pt])
    me.attributes.new('MOTION_density','FLOAT','POINT').data.foreach_set('value', opacity)
    ob = bpy.data.objects.new(me.name, me)
    _collection().objects.link(ob)
    ob.parent = parent
    ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False
    ob.visible_volume_scatter = False
    return ob


def _keys(block, data, prop, pairs):
    for frame, val in pairs:
        setattr(data, prop, val)
        data.keyframe_insert(data_path=prop, frame=frame)
    base.master(block, linear=True)


class _Optics:
    """Depth-integrated linear radiance and transmission for thin, moving layers."""
    def __init__(self, label):
        self.mat = bpy.data.materials.new(_PREFIX+label)
        self.mat.use_nodes = True
        self.mat.cycles.emission_sampling = 'NONE'
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.coords = self.node('Attribute', attribute_name='MOTION_wind').outputs['Vector']
        self.density = self.node('Attribute', attribute_name='MOTION_density').outputs['Fac']

    def wire(self, value, slot):
        if isinstance(value, bpy.types.NodeSocket):
            self.nt.links.new(value, slot)
        elif value is not None:
            slot.default_value = value

    def node(self, kind, *values, **kwargs):
        n = self.nt.nodes.new('ShaderNode' + kind)
        for k, v in kwargs.items():
            setattr(n, k, v)
        for i, value in enumerate(values):
            self.wire(value, n.inputs[i])
        return n

    def calc(self, op, *a):
        return self.node('Math', *a, operation=op).outputs[0]

    def mul(self, v, *factors):
        for a in factors:
            v = self.calc('MULTIPLY', v, a)
        return v

    def add(self, a, b):
        return self.calc('ADD', a, b)

    def ramp(self, fac, x, y, lo=0, hi=1):
        return self.node('MapRange',fac,x,y,lo,hi,interpolation_type='SMOOTHSTEP').outputs[0]

    def key(self, name, pairs):
        sock = self.node('Value', label=name).outputs[0]
        _keys(self.nt, sock, 'default_value', pairs)
        return sock

    def noise(self, vec, freq, octaves, warp=0.):
        n = self.node('TexNoise', vec)
        n.inputs['Scale'].default_value = freq
        n.inputs['Detail'].default_value = octaves
        n.inputs['Roughness'].default_value = .54
        n.inputs['Distortion'].default_value = warp
        return n.outputs[0]

    def finish(self, rgb, tau, gain=1.):
        transmitted = self.calc('EXPONENT',self.mul(tau, -1.))
        scatter = self.calc('SUBTRACT',1.,transmitted)
        tr = self.node('BsdfTransparent', transmitted)
        light = self.node('Emission', rgb, self.mul(scatter, gain))
        total = self.node('AddShader',tr.outputs[0],light.outputs[0])
        out = self.node('OutputMaterial',total.outputs[0])
        # Place connected inputs one step to the left of their consumers.
        depth, yc = {}, {}
        def place(node, i):
            if i <= depth.get(node,-1):
                return
            depth[node] = i
            for inp in node.inputs:
                for link in inp.links:
                    place(link.from_node, i+1)
        place(out,0)
        for node, i in depth.items():
            node.location = 440-240*i, yc.get(i, 0)
            yc[i] = node.location.y-(510 if node.type in ('TEX_NOISE','LIGHT_PATH') else 355)
        return self.mat


def _dust_shader(close):
    f = _Optics('Windrow' if not close else 'Dust in the tyre boundary layer')
    u,v,w = f.node('SeparateXYZ',f.coords).outputs
    # Fine matter unresolved during an exposure is already stretched in the
    # streamwise direction. Pass the smaller ridges faster than their envelope.
    t = f.key('Seconds', ((-4,-4/24), (440,440/24)))
    if close:
        slip = f.key('Distance swept past wheel', [(b, -.069*(base.station(b)-1570))
                     for b in range(-4,445,8)])
        load = f.key('Loose deposits on the pavement',
                     [(b, (.52+.22*sin(.117*b)+.26*cos(.224*b-.51)+
                           .36*exp(-((b-146)/5)**2)+.62*exp(-((b-175)/5)**2)+
                           .37*exp(-((b-191)/3)**2)) *
                      (1.-base.smooth(190,198,b))) for b in range(-4,205)])
        warp = f.mul(t,1.12)
    else:
        slip = f.mul(t,-.41)
        warp = f.mul(t,.28)
        load = 1.
    a = f.node('CombineXYZ',f.add(u,slip), v, f.add(w,warp)).outputs[0]
    curl = f.noise(a, 1.02, 2.4, .35)
    cross = f.add(v, f.mul(.82, curl))
    detail = f.node('CombineXYZ',f.add(u,f.mul(1.49,slip)),cross,w).outputs[0]
    strands = f.noise(detail, 2.85, 2.75, .31)
    clouds = f.add(f.mul(curl,.57),f.mul(strands,.43))
    # Smaller velocity gradients pulled into thin striations. Retain the
    # low-frequency rolling shadow of the bigger eddies underneath.
    if close:
        channel = f.add(v,f.add(f.mul(.27,curl), f.mul(.107,strands)))
        fines = f.node('CombineXYZ',f.add(f.mul(1.34,u),f.mul(1.29,slip)),
                       f.mul(1.76,channel), f.add(w,f.mul(t,.43))).outputs[0]
        grain = f.noise(fines, 7.09, 2.6, .17)
        mass = f.ramp(clouds,.336,.696,.042,1.92)
        wisps = f.ramp(grain,.32,.69,.46,1.51)
        depth = f.mul(f.density,load,mass,wisps)
    else:
        depth = f.mul(f.density,f.ramp(clouds,.325,.677,.008,2.24))
    # Slight forward scattering into the lens looking out to sea. On the
    # inland side the red basalt fines stay darker, close to the ground.
    az = radians(base.SUN_AZ)
    sun = (sin(az),cos(az),0.)
    incoming = f.node('NewGeometry').outputs['Incoming']
    dot = f.node('VectorMath',sun,incoming,operation='DOT_PRODUCT').outputs['Value']
    glancing = f.ramp(dot,.82,-.93)
    top = f.ramp(v,.11,1.07)
    colour = f.node('MixRGB',top,(.20,.137,.092,1.),(.588,.470,.338,1.)).outputs[0]
    gain = f.add(.84,f.mul(.93,glancing))
    return f.finish(colour,depth,gain)


def _trail():
    """A film of sand and old tyre dust pulled up from the leeward edge.

    Keep bare ground at both points of contact. Release the supply a few
    frames before the wheels leave. No change to tyre geometry or travel.
    """
    if not _match('STRIP_') or not _match('GEAR_'):
        return 0
    mat = _dust_shader(True)
    count = 0
    for side in (-1,1):
        verts, faces, uv, depth = [],[],[],[]
        for bogie in (-1,1):
            for layer in (0,1):
                a = (.323 if bogie<0 else .137) * (1 if not layer else .5)
                phase = 4.41*bogie + 1.07*side + 4.31*layer
                x0 = side*(base.TRACK/2+base.SPACING/2 + (.191 if not layer else .024))
                y0 = base.PITCH*.5*bogie - .108
                n = 34
                for i in range(n+1):
                    r = i/n
                    d = (.113+.041*layer + r*(1.76 if bogie<0 else 1.13))
                    h = (.021+.171*r**.77)*(1+.16*sin(10*r+phase)+.48*layer)
                    env = base.smooth(.0,.117,r)*base.smooth(1.,.37,r)
                    for j in range(10):
                        v = j/9
                        z = .002+v*h
                        verts.append((x0+side*(.132*d+.082*v+.042*sin(4*d+phase+v)), y0-d,z))
                        uv.append((d*.72, v*.96+.11*sin(3*d+phase),phase))
                        depth.append(a*env*base.smooth(0,.21,v)*base.smooth(.99,.246,v))
                        if i and j:
                            k = len(verts)-1
                            faces.append((k-11,k-10,k,k-1))
        ob = _mesh('Leeward grains '+('P' if side<0 else 'S'),verts,faces,mat,uv,depth)
        ob.rotation_euler.z = base.YAW
        # The last little patch is swept away. Have it completely out of
        # the shot before the shadow separates, even through the shutter.
        _keys(ob,ob,'location',[(b, base.world(0,-.26*max(0,b-193)**2,0))
                                for b in range(191,200)])
        for curve in ob.animation_data.action.fcurves:
            curve.extrapolation='CONSTANT'
        count += 1
    return count


def _scud():
    """Isolated patches of loose mineral dust on the stony shoulders.

    Seeds are field coordinates of the *head* of each gust at time B. Each
    parcel has a leaning section, a stronger nose, a thinner spreading tail.
    Heights differ between exposed ground and the lee of the short brush.
    """
    field = bpy.data.objects.get(base.FIELD)
    if field is None or not _match('VERGE_'):
        return 0
    material = _dust_shader(False)
    rng = Random(730630)
    # t, s, B, length, height, maximum optical depth, advection speed
    banks = (
        # Beyond the right-hand lamps, looking through the slot under the wing.
        (32,1404,34,38,1.49,.34,10.7), (47,1548,38,24,.83,.21, 8.4),
        (36,1684,47,48,1.32,.31,12.0), (57,2091,51,58,1.76,.17, 9.8),
        # A little loose sand crossing the open hardpan below the sea.
        (44,1237,73,45,1.17,.41, 9.3), (76,1212,80,53,1.72,.19,11.3),
        (93,1307,93,33,1.45,.21, 8.8), (53,1389,104,27,1.14,.39,10.4),
        (88,1428,111,41,1.55,.29, 9.2), (35,1497,133,35,1.27,.31,10.2),
        (122,1687,141,52,1.52,.36, 9.4), (-42,1441,141,28,.74,.36, 9.8),
        # Out past the paved shoulder inland, then the much closer foreground.
        (-62,1763,217,65,1.25,.25, 9.7), (-43,1887,237,36,.68,.21,10.3),
        (-89,2148,282,55,1.94,.28,11.6),
        (58,1749,211,29,1.06,.28,10.4), (103,1774,212,21,.65,.53, 8.4),
        (84,1791,225,17,.92,.28,10.8), (117,1809,241,15,.82,.54, 8.2),
        (49,1844,250,41,1.52,.39,10.7), (76,1899,277,34,1.12,.24, 9.4),
        (93,1858,278,29,1.46,.63,11.5), (124,1840,276,14,.63,.38, 8.4),
    )
    for i, (x,y,b,length,h,strength,velocity) in enumerate(banks):
        points, polys, uv, depth = [],[],[],[]
        phase = rng.uniform(-pi,pi)
        for j in range(3):
            scale = (1.,.61,.38)[j]
            dx = (0,1.74,-1.34)[j]*h
            start = (0,.06,.44)[j]
            w = rng.random()*26.
            p = phase+j*1.43
            for k in range(29):
                u = k/28.
                s = -length*(start+u*scale)
                hump = .57+.22*sin(8*u+p)+.16*sin(u*18+2*p)+.07*cos(p-35*u)
                z = h*(.36+hump)*(.43+.75*base.smooth(0,.37,u))*sqrt(scale)
                env = base.smooth(.0,.16,u)*base.smooth(1.,.42,u)*scale
                for l in range(9):
                    q = l/8.
                    # A bowed top carried downwind ahead of the material in
                    # the friction layer. Sections turn gently across the wind.
                    ds = s-z*(1.46*q+.54*q*q)
                    t = dx+h*(.54*cos(11*u+p)+.21*sin(24*u-2*q+p)+.37*q*q)
                    points.append((ds*sin(_HDG)+t*cos(_HDG), ds*cos(_HDG)-t*sin(_HDG),
                                   z*(1.25*q-.08)))
                    uv.append((-ds*.29,1.24*q+.19*hump, w))
                    depth.append(strength*env*base.smooth(0.,.22,q)*base.smooth(.99,.16,q))
                    if k and l:
                        m = len(points)-1
                        polys.append((m-10,m-9,m,m-1))
        ob = _mesh('Blowing sand %02d'%i,points,polys,material,uv,depth,field)
        def blown(f):
            dt = (f-b)/base.FPS
            travel = velocity*dt + .6*(cos(1.67*dt+phase)-cos(phase))
            return x-sin(_HDG)*travel,y-cos(_HDG)*travel,0.
        _keys(ob, ob, 'location', [(f,blown(f)) for f in range(-4,445,6)])
    return len(banks)


def _glints():
    """Short catches of sunlight on steep faces of the Atlantic swell.

    The subpixel images are integrated over little ribbons of water. It is
    their slope that changes fast. The swell itself moves relatively slowly.
    """
    field = bpy.data.objects.get(base.FIELD)
    if field is None or not _match('COAST_Atlantic',field):
        return 0
    f = _Optics('Salt light')
    phase, period, along = f.node('SeparateXYZ',f.coords).outputs
    t = f.key('Wave seconds',((-4,-.167),(440,440/24)))
    a = f.add(phase,f.mul(t,period))
    slope = f.add(f.calc('SINE',a),f.mul(.48,f.calc('SINE',f.add(f.mul(a,1.81),along))))
    shine = f.ramp(slope,.47,1.43)
    # The path broadens and breaks up away from the solar bearing.
    sun = radians(base.SUN_AZ)
    ray = f.node('NewGeometry').outputs['Incoming']
    mu = f.node('VectorMath',ray,(-sin(sun),-cos(sun),0),operation='DOT_PRODUCT').outputs['Value']
    gain = f.add(.91,f.mul(1.91,f.ramp(mu,.54,.995)))
    mat = f.finish((1.,.963,.87,1.),f.mul(f.density,shine),gain)
    rng = Random(18600)
    for j in range(3):
        verts, faces, coords, depth = [], [], [], []
        for k in range(137):
            angle = rng.uniform(-.98,1.10)
            dist = rng.triangular(1250,4700,1930)
            x,y = -104+cos(angle)*dist, 1345+sin(angle)*dist
            for repeat in range(rng.randint(3,8)):
                t,s = x+rng.gauss(0,62), y+rng.gauss(0,43)
                z = base.SEA_Z - (t*t+(s-.5*base.RUNWAY_L)**2)/(2*6371000.)
                yaw = _HDG+rng.gauss(0,.47)
                length = rng.uniform(2.1,9.8)
                height = rng.uniform(.34,1.31)
                far = base.smooth(4700.,1870.,dist)
                seed, rate = rng.uniform(0,441), rng.uniform(4.13,13.61)
                for l in range(6):
                    u = l/5
                    v = length*(u-.5)
                    lip = height*sin(pi*u)*rng.uniform(.67,1.1)
                    for side in (0,1):
                        # A thin inclined facet on the near flank of the wave.
                        verts.append((t+cos(yaw)*v+lip*side,s-sin(yaw)*v,
                                      z+lip*(side+.09)-.022))
                        coords.append((seed+.55*u,rate,6*u))
                        depth.append(far*1.21*rng.uniform(.62,1.27))
                    if l:
                        m = len(verts)-1
                        faces.append((m-3,m-2,m,m-1))
        ob = _mesh('Spindrift glints %d'%j,verts,faces,mat,coords,depth,field)
        speed = (3.4,4.68,5.93)[j]
        _keys(ob,ob,'location',[(b,tuple((110-b)*speed*v/base.FPS for v in (sin(_HDG),cos(_HDG),0)))
                                 for b in (-4,440)])
    return 3


def _prisms():
    """Scintillation along the narrow axial lobe of the edge-light prisms.

    Ripples in the long sight line modulate the little pupil. Across the
    runway this gain goes to unity. Leave transverse lamp images, the
    separate mirage geometry and every animated material as they came.
    """
    roots = _match('SIGNS_Edge.')
    static = [o for o in roots if not o.animation_data and not o.data.animation_data]
    sockets = {}
    for ob in static:
        for mat in ob.data.materials:
            if not mat or not mat.name.startswith(('SIGNS_EMIT_Filament',
                            'SIGNS_EMIT_Replacement','SIGNS_EMIT_Tired')):
                continue
            tree = mat.node_tree
            if not tree or mat.animation_data or tree.animation_data:
                continue
            for bsdf in tree.nodes:
                if bsdf.type != 'BSDF_PRINCIPLED':
                    continue
                strength = bsdf.inputs['Emission Strength']
                if strength.is_linked or not 0 < strength.default_value < 8:
                    continue
                sockets.setdefault(mat,(strength,[]))[1].append(ob)
    objects = set()
    for mat,(slot,obs) in sockets.items():
        if any(ob not in static and mat.name in ob.data.materials for ob in roots):
            continue
        nt = mat.node_tree
        def node(kind,x,y):
            n = nt.nodes.new('ShaderNode'+kind)
            n.location = slot.node.location.x+240*x, slot.node.location.y+350*y
            return n
        def link(v,inp):
            if isinstance(v,bpy.types.NodeSocket):
                nt.links.new(v, inp)
            else:
                inp.default_value = v
        def fn(op,a,b,x,y):
            n = node('Math',x,y)
            n.operation = op
            link(a,n.inputs[0])
            link(b,n.inputs[1])
            return n.outputs[0]
        vec = node('VectorMath',-6,-5)
        vec.operation = 'DOT_PRODUCT'
        link(node('NewGeometry',-7,-5).outputs['Incoming'],vec.inputs[0])
        vec.inputs[1].default_value = tuple(base.world(0,-1,0))
        align = node('MapRange',-4,-5)
        align.interpolation_type = 'SMOOTHSTEP'
        link(vec.outputs['Value'],align.inputs[0])
        for i,x in enumerate((.946,.991,0.,1.)):
            align.inputs[i+1].default_value = x
        seed = node('ObjectInfo',-9,-7).outputs['Random']
        time = node('Value',-9,-6).outputs[0]
        time.node.label = 'Cells crossing the axial beam'
        _keys(nt,time,'default_value',[(-4,-.63),(440,69.30)])
        uv = node('CombineXYZ',-7,-7)
        link(time,uv.inputs[0])
        link(fn('MULTIPLY',seed,41.7,-8,-7),uv.inputs[1])
        noise = node('TexNoise',-6,-7)
        link(uv.outputs[0],noise.inputs['Vector'])
        noise.inputs['Scale'].default_value = 1.
        noise.inputs['Detail'].default_value = 2.
        gain = node('MapRange',-5,-7)
        gain.interpolation_type = 'SMOOTHSTEP'
        link(noise.outputs['Fac'],gain.inputs[0])
        for i,x in enumerate((.304,.692,.18,7.8)):
            gain.inputs[i+1].default_value = x
        pulse = fn('MULTIPLY',align.outputs[0],gain.outputs[0],-3,-6)
        extra = fn('ADD',1.,pulse,-2,-6)
        link(fn('MULTIPLY',extra,slot.default_value,-1,-6),slot)
        objects.update(obs)
    return len(objects)


def _beacon():
    """A rotating amber reflector on the remote service van. No new lamps."""
    field = bpy.data.objects.get(base.FIELD)
    if field is None:
        return 0
    for van in _match('APRON_Pistachio', field):
        if not van.animation_data or van.hide_render:
            continue
        if any(any(word in child.name.lower() for word in ('beacon','lamp','amber','flasher'))
               for child in van.children):
            continue
        z = max(v.co.z for v in van.data.vertices)
        if not 2.045 < z < 2.09:
            continue
        # Small Fresnel cover seen at over 400 metres in the climb pan.
        verts, polys = [], []
        n = 18
        profile = ((.118,-.01),(.121,.019),(.114,.044),(.109,.045),(.108,.061),
                   (.102,.076),(.101,.167),(.105,.175),(.103,.183),(.085,.201),
                   (.045,.207),(.004,.208))
        for i,(radius,h) in enumerate(profile):
            for k in range(n):
                u = 2*pi*k/n
                verts.append((radius*cos(u),radius*sin(u),h))
                if i:
                    j = n*i+k
                    l = n*i+(k+1)%n
                    polys.append((j-n,l-n,l,j))
        me = bpy.data.meshes.new(_PREFIX+'Amber cover')
        me.from_pydata(verts,[],polys)
        me.update()
        foot = bpy.data.materials.new(_PREFIX+'Crimp ring')
        foot.diffuse_color = (.06,.048,.038,1)
        foot.metallic = .74
        foot.roughness = .36
        me.materials.append(foot)
        m = bpy.data.materials.new(_PREFIX+'EMIT_Beacon')
        m.use_nodes = True
        m.cycles.emission_sampling = 'NONE'
        nt = m.node_tree
        p = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        p.inputs['Base Color'].default_value = (.48,.14,.009,1.)
        p.inputs['Roughness'].default_value = .21
        p.inputs['Emission Color'].default_value = (1.,.361,.041,1.)
        ray = nt.nodes.new('ShaderNodeNewGeometry')
        ray.location = -1040,-370
        local = nt.nodes.new('ShaderNodeVectorTransform')
        local.location = -780,-370
        local.convert_from, local.convert_to = 'WORLD','OBJECT'
        local.vector_type = 'VECTOR'
        nt.links.new(ray.outputs['Incoming'],local.inputs[0])
        x = nt.nodes.new('ShaderNodeSeparateXYZ')
        x.location = -550,-370
        nt.links.new(local.outputs[0],x.inputs[0])
        lobe = nt.nodes.new('ShaderNodeMapRange')
        lobe.interpolation_type = 'SMOOTHSTEP'
        lobe.location = -310,-370
        nt.links.new(x.outputs[0],lobe.inputs[0])
        for i,v in enumerate((.52,.994,.25,11.8)):
            lobe.inputs[i+1].default_value = v
        nt.links.new(lobe.outputs[0],p.inputs['Emission Strength'])
        me.materials.append(m)
        for face in me.polygons:
            face.material_index = int(face.index>=n*3)
            face.use_smooth = True
        ob = bpy.data.objects.new(me.name,me)
        _collection().objects.link(ob)
        ob.parent = van
        ob.location = (1.181,-.056,z-.002)
        _keys(ob,ob,'rotation_euler',[(b, (0.,0., -1.87+(b-245.)*.379))
                                       for b in (-4,440)])
        return 1
    return 0


def apply():
    """Make the set that is in the scene move."""
    passes = (
        ('dust swept off the strip', _trail),
        ('shoulder gusts', _scud),
        ('Atlantic sun glints', _glints),
        ('axial scintillation', _prisms),
        ('apron beacon', _beacon),
    )
    for name, operation in passes:
        try:
            print('MOTION', name, operation(), 'objects')
        except Exception as ex:
            print('MOTION', name, 'skipped', str(ex)[:125].replace('\n',' '))
