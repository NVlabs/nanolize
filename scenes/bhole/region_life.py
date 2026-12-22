"""TERN starboard optical tracker. Local axes match the ship. Front is -Y.
All the distance cues in S1 have to survive being integrated into one pixel.
Shaft glint is a glossy reflection. The flash and its local wash key together.
Camera rays alone integrate the two subpixel sources at S1 range.
"""
import math
from math import sin, cos, pi, tau, radians
from random import Random
from functools import lru_cache
import bpy
import bmesh
from mathutils import Matrix, Vector

import base

# Mechanical detail
SEED = 20719
YOKES, BOSSES, RIBS, SKIRTS, LOOMS, BLEACHED = 2, 6, 3, 2, 2, 3
HUB_STUDS, FINS, PATCH_STEPS = 8, 8, 12
WRAP_ROWS, WRAP_SIDES = 13, 36
SECTORS, GROOVES, CELL_CLIPS = 12, 4, 6
COOLING_RINGS, BOWL_STEPS, KNIFE_EDGES = 5, 20, 6
FOCUS, RIB_INDEX = .14575, .35
VANE_STEPS, VANE_HALF, VANE_BOW = 32, 1.34, .0045

# Photometry and timing
OPTIC_RADIUS = .325
WHITE = (.535, .782, 1.)
PEAK = 400.
GREEN = 2.05
WATTS = 35.
PULSES = tuple(range(base.ACQUIRE, sum(base.FRAMES.values()) + 1, base.FPS))
VISIBLE_PULSES = tuple(f for f in PULSES if f <= base.FRAMES['S1'])
# The leading shoulder is deliberately low. At this angular size even ten
# percent of peak can expose a third frame after pixel filtering and AgX.
ENVELOPE = ((-1.7, 0.), (-1, .006), (-.72, .009), (0, 1.), (1, .185), (1.82, 0.))

# Ship datums
FORWARD = Vector((0,-1,0))
ROOT = Vector(base.LIFE_ROOT)
PIVOT = Vector(base.BEACON)
ARM = ROOT.y - PIVOT.y
SIDES = (-1, 1)


def make_object(name, data=None, parent=None, loc=(0,0,0)):
    ob = bpy.data.objects.new('LIFE_' + name, data)
    bpy.data.collections['LIFE'].objects.link(ob)
    ob.parent = parent
    ob.location = loc
    if data is None:
        ob.empty_display_size = .12
    return ob


def key_finish(block, name):
    act = block.animation_data.action
    act.name = 'LIFE_' + name
    for curve in act.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = 'BEZIER'
            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
        curve.update()
    base.sync(block, 'S1')


def pulse(target, prop, scale):
    for frame in PULSES:
        for phase, gain in ENVELOPE:
            setattr(target, prop, scale * gain)
            target.keyframe_insert(prop, frame=frame + phase)


def finish(name, colour, metal, rough, wear=0., scale=13.):
    """Subtle mottling in the machined surfaces. Clean optical faces stay clear."""
    mat = bpy.data.materials.new('LIFE_' + name)
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (*colour, 1.)
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    mat.diffuse_color = (*colour, 1.)
    if wear:
        coords = tree.nodes.new('ShaderNodeTexCoord')
        coords.location = (-1070,40)
        noise = tree.nodes.new('ShaderNodeTexNoise')
        noise.location = (-865,40)
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = 3.
        noise.inputs['Roughness'].default_value = .62
        tree.links.new(coords.outputs['Object'],noise.inputs['Vector'])
        brushed = tree.nodes.new('ShaderNodeMapRange')
        brushed.location = (-577,40)
        for i,val in enumerate((.22,.78,rough-wear,rough+wear), start=1):
            brushed.inputs[i].default_value = val
        tree.links.new(noise.outputs['Fac'],brushed.inputs[0])
        tree.links.new(brushed.outputs[0],bs.inputs['Roughness'])
    return mat


# Far-field sample integration. At S1 the glass resolves to 0.10 px (green)
# and 0.31 px (white). Sampling the green glass directly gives about one
# camera hit per frame at 128 spp, often none. Integrate its projected area,
# and the fraction of the white light scattered out of the sharp core.
# The white kernel has a FWHM of .87 pixel on the 37 mm camera. Leave
# 79.5% of the light in the actual 650 mm Fresnel. The transparent bounds
# truncate the Gaussian near three sigma and never light other surfaces.
# Each tuple is (bound, sigma, fraction of flux, effective pupil radius) in m
# at the nominal distance. The green pupil includes foreshortening and the
# squared angular falloff integrated over its stepped cap.
GREEN_RESPONSE = (.96, .355, 1., .0878)
WHITE_RESPONSE = (2.38, .76, .205, OPTIC_RADIUS)
BOUND_ATTR = 'LIFE_integrate'


def sample_bound(parent, material, green=False):
    """Camera-only integration domain. Neither an opaque surface nor a lamp."""
    radius = (GREEN_RESPONSE if green else WHITE_RESPONSE)[0]
    name = 'Green_footprint' if green else 'White_footprint'
    centre = (1.729, -.995, .24) if green else (0., -.32, 0.)
    data = bpy.data.meshes.new('LIFE_' + name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=radius)
    bm.to_mesh(data)
    bm.free()
    mask = data.attributes.new(BOUND_ATTR, 'FLOAT', 'FACE')
    mask.data.foreach_set('value', [1.] * len(mask.data))
    data.materials.append(material)
    ob = make_object(name, data, parent, centre)
    ob.display_type = 'WIRE'
    ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = False
    ob.visible_shadow = ob.visible_volume_scatter = False


def integrate(tree, green, ray, gate, bs, geo):
    """Split the same lens radiance between the core and a normalized
    Gaussian in ray impact parameter. Integrate the near intersection once.
    Fade back to the actual aperture for any resolved view of the hardware.
    """
    bound, sigma, fraction, pupil = GREEN_RESPONSE if green else WHITE_RESPONSE
    nodes, link = tree.nodes, tree.links.new
    def node(kind, x, y):
        a = nodes.new('ShaderNode'+kind)
        a.location = (x,y)
        return a
    def calc(op, a, b, x, y, vector=False):
        n = node('VectorMath' if vector else 'Math',x,y)
        n.operation = op
        for i, v in enumerate((a,b)):
            if isinstance(v, (int,float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs['Value' if op=='DOT_PRODUCT' else 0]

    # The integrated green cap is visible from its front hemisphere.
    # The close view uses the individual curved lens normals instead.
    if green:
        view = node('VectorTransform',-2200,-1430)
        view.vector_type = 'VECTOR'
        view.convert_from, view.convert_to = 'OBJECT', 'WORLD'
        view.inputs[0].default_value = FORWARD
        cosi = calc('DOT_PRODUCT', view.outputs[0], geo.outputs['Incoming'], -1980,-1420,True)
        front = calc('MAXIMUM', cosi, 0., -1770,-1420)
        cap = calc('MULTIPLY', front, GREEN, -1550,-1420)
        source = calc('MULTIPLY',cap,ray.outputs['Is Camera Ray'],-1330,-1420)
    else:
        source = gate.outputs[0]   # already keyed, camera-only and collimated

    distance = node('MapRange',-1130,420)
    distance.label = 'Unresolved'
    distance.interpolation_type = 'SMOOTHSTEP'
    distance.inputs[1].default_value = 2900.
    distance.inputs[2].default_value = 7200.
    distance.inputs[4].default_value = fraction
    # The viewing distance is independent of any prior transparent hits.
    camera = node('CameraData',-1330,420)
    link(camera.outputs['View Distance'],distance.inputs[0])
    split = distance.outputs[0]
    keep = calc('SUBTRACT',1.,split,-895,435)
    sharp = calc('MULTIPLY',gate.outputs[0],keep,-180,400)
    link(sharp,bs.inputs['Emission Strength'])

    info = node('ObjectInfo',-2010,-800)
    # Perpendicular distance from the camera ray to the optical centre.
    delta = calc('SUBTRACT',geo.outputs['Position'],info.outputs['Location'],-1790,-825,True)
    impact = calc('CROSS_PRODUCT',delta,geo.outputs['Incoming'],-1570,-825,True)
    d2 = calc('DOT_PRODUCT',impact,impact,-1360,-825,True)
    fall = calc('MULTIPLY',d2,-.5/(sigma*sigma),-1150,-825)
    bell = calc('POWER',math.e,fall,-945,-825)
    # Ratio of the projected luminous area to the integral of the kernel.
    area = pupil*pupil / (2*sigma*sigma*(1.-math.exp(-.5*(bound/sigma)**2)))
    response = calc('MULTIPLY',bell,area,-735,-825)
    once = calc('SUBTRACT',1.,geo.outputs['Backfacing'],-1330,-1130)
    transmit = calc('MULTIPLY',once,split,-1120,-1130)
    flux = calc('MULTIPLY',source,transmit,-915,-1120)
    strength = calc('MULTIPLY',flux,response,-480,-880)
    soft = node('Emission',-175,-810)
    soft.inputs['Color'].default_value = bs.inputs['Emission Color'].default_value
    link(strength,soft.inputs['Strength'])
    clear = node('BsdfTransparent',-175,-655)
    add = node('AddShader',50,-675)
    link(clear.outputs[0],add.inputs[0])
    link(soft.outputs[0],add.inputs[1])
    domain = node('Attribute',60,500)
    domain.attribute_name = BOUND_ATTR
    mix = node('MixShader',365,165)
    link(domain.outputs['Fac'],mix.inputs[0])
    link(bs.outputs[0],mix.inputs[1])
    link(add.outputs[0],mix.inputs[2])
    output = nodes['Material Output']
    output.location = (610,160)
    link(mix.outputs[0],output.inputs['Surface'])


def signal(green=False):
    """Visible discharge or steady running lens. Don't put the beam in the light tree."""
    mat = finish('EMIT_Starboard' if green else 'EMIT_Acquisition', (.07,.15,.15), .46, .146)
    mat.cycles.emission_sampling = 'NONE'
    tree = mat.node_tree
    n,l = tree.nodes,tree.links
    bs = n['Principled BSDF']
    bs.inputs['Emission Color'].default_value = (*((.055,1.,.345) if green else WHITE),1.)
    gate = n.new('ShaderNodeMath')
    gate.operation = 'MULTIPLY'
    gate.location = (-530,-355)
    rays = n.new('ShaderNodeLightPath')
    rays.location = (-770,-260)
    surface = n.new('ShaderNodeNewGeometry')
    surface.location = (-2230,-710)
    if green:
        # The ribbed green position glass darkens at grazing angles.
        l.new(rays.outputs['Is Camera Ray'],gate.inputs[0])
        cosine = n.new('ShaderNodeVectorMath')
        cosine.operation = 'DOT_PRODUCT'
        cosine.location = (-1350,-420)
        l.new(surface.outputs['Normal'],cosine.inputs[0])
        l.new(surface.outputs['Incoming'],cosine.inputs[1])
        weight = n.new('ShaderNodeMath')
        weight.operation = 'POWER'
        weight.location = (-1160,-420)
        weight.inputs[1].default_value = 2.
        l.new(cosine.outputs['Value'],weight.inputs[0])
        fade = n.new('ShaderNodeMapRange')
        fade.location = (-966,-412)
        fade.inputs[3].default_value = .094*GREEN
        fade.inputs[4].default_value = GREEN
        l.new(weight.outputs[0],fade.inputs[0])
        l.new(fade.outputs[0],gate.inputs[1])
        bs.inputs['Coat Weight'].default_value = .61
        bs.inputs['Coat Roughness'].default_value = .081
    else:
        # Mechanical front is local -Y. Full return over the centre of the
        # tracking field, falling to zero at the edge of the 60 degree cone.
        orient = n.new('ShaderNodeVectorTransform')
        orient.location = (-1550,-475)
        orient.vector_type = 'VECTOR'
        orient.convert_from = 'OBJECT'
        orient.convert_to = 'WORLD'
        orient.inputs[0].default_value = FORWARD
        align = n.new('ShaderNodeVectorMath')
        align.operation = 'DOT_PRODUCT'
        align.location = (-1340,-483)
        l.new(orient.outputs[0],align.inputs[0])
        l.new(surface.outputs['Incoming'],align.inputs[1])
        falloff = n.new('ShaderNodeMapRange')
        falloff.interpolation_type = 'SMOOTHSTEP'
        falloff.location = (-1134,-452)
        falloff.inputs[1].default_value = cos(radians(30))
        falloff.inputs[2].default_value = cos(radians(19))
        l.new(align.outputs['Value'],falloff.inputs[0])
        product = n.new('ShaderNodeMath')
        product.operation = 'MULTIPLY'
        product.location = (-616,-201)
        rays.location = (-907,3)
        l.new(rays.outputs['Is Camera Ray'],product.inputs[0])
        l.new(falloff.outputs[0],product.inputs[1])
        l.new(product.outputs[0],gate.inputs[0])
        gate.location = (-415,-325)
        bs.inputs['IOR'].default_value = 1.462
        bs.inputs['Coat Weight'].default_value = .34
        bs.inputs['Coat Roughness'].default_value = .079
        bs.inputs['Transmission Weight'].default_value = .18
        gate.label = 'Collimated return'
        pulse(gate.inputs[1], 'default_value', PEAK)
        key_finish(tree, 'White_pulses')
    integrate(tree, green, rays, gate, bs, surface)
    return mat


def finishes():
    return dict(
        ti=finish('Titanium', (.33,.32,.30), .83, .32,.065,17.),
        pale=finish('Replacement_ceramic', (.72,.691,.619), .08, .30),
        paint=finish('Old_oxide', (.48,.439,.37), .35, .44,.098,8.),
        seal=finish('Fluoropolymer', (.03,.036,.044), .12, .57),
        body=finish('Anodised', (.131,.131,.146), .71, .33,.055,19.),
        foil=finish('Cold_blanket', (.41,.385,.45), .81, .28,.078,33.),
        silver=finish('Silver_pickoff', (.919,.906,.887), 1., .026),
        mirror=finish('Turned_return', (.84,.81,.77), .99, .063),
        gold=finish('Polyimide', (.52,.253,.057), .59, .26),
        fade=finish('Faded_tape', (.388,.305,.173), .36, .47,.12,51.),
        old=finish('Adhesive', (.204,.092,.028), .28, .48),
        hot=finish('Baked_lid', (.057,.048,.044), .52, .48,.106,11.),
        brass=finish('Brass', (.51,.284,.121), .86, .28),
        flash=signal(), nav=signal(True))


@lru_cache(None)
def chamfer(size, bevel):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector(tuple(a*b for a,b in zip(v.co,size)))
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect='EDGES')
    bm.verts.index_update()
    vs = [v.co.copy() for v in bm.verts]
    fs = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return vs,fs


class Part:
    """One mesh per mechanical subassembly, no render-time modifiers."""
    def __init__(self, name, parent, mats):
        self.name, self.parent, self.m = name, parent, mats
        self.v, self.f, self.slots, self.indices, self.smooth = [], [], [], [], []

    def add(self, vs, fs, finish, smooth=False):
        # Faces index the new vertices. Negative indices reuse the last batch
        # when flat caps or a different finish share its boundary vertices.
        if finish not in self.slots:
            self.slots.append(finish)
        i = self.slots.index(finish)
        k = len(self.v)
        self.v.extend(vs)
        for face in fs:
            self.f.append(tuple(x+k for x in face))
            self.indices.append(i)
            self.smooth.append(smooth)

    def box(self, centre, size, mat, bevel=.004, rot=None):
        vs,fs = chamfer(tuple(size),min(min(size)*.4,bevel))
        p = Vector(centre)
        self.add([p+(rot@v if rot else v) for v in vs],fs,mat)

    def rod(self, p, q, r, mat, n=16, tip=None):
        p,q = Vector(p),Vector(q)
        axis = (q-p).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        ring = [u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        verts = [p+a*r for a in ring]+[q+a*(r if tip is None else tip) for a in ring]
        self.add(verts,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],mat,n>8)
        self.add([], [tuple(range(-n*2,-n))[::-1],tuple(range(-n,0))],mat)

    def tube(self, pts, r, mat, n=10, steps=4):
        """The cable follows the set of its jacket between the attachment points."""
        points = list(map(Vector,pts))
        path = [points[0]]
        for j in range(len(points)-1):
            v,w=points[j:j+2]
            a=(w-points[max(0,j-1)])*.5
            b=(points[min(len(points)-1,j+2)]-v)*.5
            for i in range(1,steps+1):
                t=i/steps
                path.append(v.lerp(w,t*t*(3-2*t))+t*(1-t)*((1-t)*a-t*b))
        vs,fs=[],[]
        for i,p in enumerate(path):
            tangent = (path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            u = tangent.orthogonal().normalized() if i==0 else (u-tangent*tangent.dot(u)).normalized()
            v = tangent.cross(u)
            for j in range(n):
                vs.append(p+r*(cos(tau*j/n)*u+sin(tau*j/n)*v))
                if i:
                    a=i*n+j
                    b=i*n+(j+1)%n
                    fs.append((a-n,b-n,b,a))
        self.add(vs,fs,mat,True)
        self.add([], [tuple(range(-len(vs),-len(vs)+n))[::-1],tuple(range(-n,0))],mat)

    def spin(self, section, mat, n=48, arc=(0,tau), close=True, p=(0,0,0), smooth=False):
        # section follows the exterior in order of increasing distance toward -Y
        a,b = arc
        full = b-a >= tau-1e-6
        step = n if full else n+1
        vs,fs = [],[]
        for j,(r,d) in enumerate(section):
            for i in range(step):
                t = a+(b-a)*i/n
                vs.append((p[0]+r*cos(t), p[1]-d, p[2]+r*sin(t)))
                if i<n and (j<len(section)-1 or close):
                    k=(i+1)%step
                    q=j*step
                    s=(j+1)%len(section)*step
                    fs.append((q+i,q+k,s+k,s+i))
        if close and not full:
            fs += [tuple(range(0,len(vs),step)),tuple(range(step-1,len(vs),step))[::-1]]
        self.add(vs,fs,mat,smooth)

    def ring(self, r1, r2, d0, d1, mat, **kw):
        self.spin([(r2,d0),(r2,d1),(r1,d1),(r1,d0)],mat,**kw)

    def fastener(self, centre, radius=.013, metal='ti', turn=0.):
        """Chamfered setting screw on a -Y facing cover."""
        x,y,z = centre
        r=radius
        self.rod((x,y+.001,z),(x,y-.17*r,z),1.21*r,'seal',12)
        self.rod((x,y-.13*r,z),(x,y-.42*r,z),r,metal,12,.93*r)
        self.rod((x,y-.41*r,z),(x,y-.51*r,z),.93*r,metal,12,.8*r)
        self.box((x,y-.511*r,z),(1.08*r,.001,.175*r),'seal',0.,Matrix.Rotation(turn,3,'Y'))

    def band(self, ring, mat, r):
        """Closed binding on a skirt. Its centreline sits on an XZ section."""
        facets = 8
        v,f=[],[]
        for j,c in enumerate(ring):
            t = Vector(ring[(j+1)%len(ring)])-Vector(ring[j-1])
            u = t.cross(FORWARD).normalized()
            for k in range(facets):
                v.append(Vector(c)+r*(u*cos(k*tau/facets)+FORWARD*sin(k*tau/facets)))
                a,b=j*facets+k,j*facets+(k+1)%facets
                f.append((a,(a+facets)%(facets*len(ring)),(b+facets)%(facets*len(ring)),b))
        self.add(v,f,mat,True)

    def mesh(self):
        data = bpy.data.meshes.new('LIFE_'+self.name)
        data.from_pydata(self.v,[],self.f)
        for slot in self.slots:
            data.materials.append(self.m[slot])
        data.polygons.foreach_set('material_index', self.indices)
        data.polygons.foreach_set('use_smooth',self.smooth)
        data.update()
        return make_object(self.name, data, self.parent)


def saddle(root,m):
    s = Part('Saddle',root,m)
    s.box((0,-.051,0),(1.74,.102,1.93),'ti',.024)
    s.box((0,-.144,0),(1.42,.091,1.56),'seal',.015)
    s.box((0,-.213,0),(1.37,.12,1.51),'body',.021)
    # Standoffs take the cantilevered converter load back to the root.
    for k in SIDES:
        s.box((1.148,-.193,k*.276),(1.428,.139,.118),'ti',.012)
        s.rod((.68,-.161,k*.721),(1.72,-.174,k*.263),.043,'paint',8)
        s.box((1.478,-.26,k*.266),(.884,.026,.14),'seal',.005)
    s.mesh()


def bosses(root,m):
    """One flared boss, washer pair, captive bolt and tool recess per location."""
    b = Part('Bolt_bosses',root,m)
    for i in range(BOSSES):
        x,z = (-.772,.772)[i%2], (i//2-1)*.82
        b.rod((x,-.10,z),(x,-.155,z),.087,'body',16,.069)
        b.rod((x,-.154,z),(x,-.16,z),.062,'ti')
        b.rod((x,-.159,z),(x,-.168,z),.055,'gold' if i==1 else 'seal',12)
        b.rod((x,-.166,z),(x,-.203,z),.044,'paint' if i!=1 else 'ti',6)
        b.rod((x,-.202,z),(x,-.21,z),.044,'ti',6,.036)
        b.rod((x,-.209,z),(x,-.211,z),.017,'seal',6)
    b.mesh()


def yokes(root,m):
    for j in range(YOKES):
        k = SIDES[j]
        y = Part('Drive_yoke_'+('dorsal' if k>0 else 'ventral'),root,m)
        for side in SIDES:
            p = Vector((.50*side,-.226,k*.582))
            q = Vector((.091*side,-ARM,k*1.021))
            y.rod(p,q,.116,'ti',12,.079)
            for u,d in ((.288,.045),(.411,.017),(.92,.043)):
                y.rod(p.lerp(q,u),p.lerp(q,u+d),.131-.038*u,'body' if u!=.411 else 'gold',12)
        y.rod((0,-.27,.44*k),(0,-ARM*.72,k*.94),.102,'body',16,.073)
        y.box((0,-.34,k*.586),(1.24,.21,.296),'paint',.025)
        y.box((0,-ARM*.71,k*.90),(.632,.19,.232),'body',.021)
        y.box((0,-1.102,k*.709),(1.041,.105,.276),'body',.023)
        # The low side is the geared drive, the high side carries the encoder.
        def hub(a,b,r,mat,r2=None):
            y.rod((0,-ARM,k*a),(0,-ARM,k*b),r,mat,32,r2)
        hub(.892,1.157,.246,'paint')
        hub(1.154,1.169,.246,'paint',.229)
        hub(1.166,1.192,.224,'ti')
        hub(1.19,1.232,.177,'body')
        hub(.868,.907,.191,'seal')
        hub(.837,.874,.167,'ti')
        hub(.927,.953,.255,'ti')
        hub(.963,.978,.25,'seal')
        if k<0:
            hub(1.231,1.391,.162,'ti',.14)
            hub(1.389,1.412,.142,'gold')
            hub(1.407,1.563,.121,'body')
            hub(1.562,1.582,.116,'ti',.106)
            y.box((.131,-ARM,-1.487),(.153,.17,.196),'body',.01)
        for stud in range(HUB_STUDS):
            a = tau*(stud+.5)/HUB_STUDS
            x,w = .202*cos(a),-ARM+.202*sin(a)
            y.rod((x,w,k*1.19),(x,w,k*1.218),.017,'ti',6)
            y.rod((x,w,k*1.217),(x,w,k*1.22),.0083,'seal',6)
        y.mesh()


def carrier(yaw,m):
    """Azimuth bearings spin outside the sealed, hollow elevation trunnions."""
    s = Part('Rotating_cradle',yaw,m)
    for k in SIDES:
        s.rod((0,0,k*.708),(0,0,k*.839),.152,'ti',24)
        s.box((0,0,k*.753),(1.27,.207,.138),'body',.018)
        s.box((0,0,k*.702),(.864,.213,.066),'paint',.015)
        s.rod((.59*k,0,-.751),(.59*k,0,.751),.088,'paint',8)
        for side in SIDES:
            s.box((.583*k,0,side*.709),(.191,.211,.203),'ti',.023)
            s.rod((.59*k,0,.577*side),(.59*k,0,.638*side),.097,'body',8)
            s.rod((.59*k,-.105,.70*side),(.59*k,-.13,.70*side),.04,'body',6)
        def bush(a,b,r,mat,tip=None):
            s.rod((a*k,0,0),(b*k,0,0),r,mat,24,tip)
        bush(.467,.729,.167,'ti')
        bush(.43,.469,.134,'seal')
        bush(.688,.764,.137,'body')
        bush(.764,.778,.137,'ti',.116)
        bush(.777,.801,.116,'body')
        bush(.795,.805,.079,'paint')
        if k<0:
            bush(.803,.833,.077,'ti',.068)
            bush(.829,.844,.047,'seal')
        else:
            bush(.801,.852,.059,'body')
            bush(.849,.868,.058,'gold',.044)
    s.mesh()


def head(pitch,m):
    """Cooled barrel. The two half axles meet the azimuth carrier at +/- .43 m."""
    s = Part('Tracker_barrel',pitch,m)
    s.rod((0,.52,0),(0,.011,0),.298,'body',48,.396)
    s.rod((0,.578,0),(0,.49,0),.238,'ti',32)
    s.rod((0,.603,0),(0,.576,0),.202,'seal',24)
    s.spin([(.296,-.521),(.319,-.49),(.326,-.455),
            (.291,-.455),(.288,-.521)],'paint')
    for j in range(COOLING_RINGS):
        r,d = .357+.013*j,-.421+.069*j
        s.spin([(r,d),(r+.004,d+.004),(r+.004,d+.023),
                (r,d+.028),(r-.053,d+.028),(r-.053,d)],'ti')
    s.spin([(.395,-.08),(.422,-.048),(.432,-.032),
            (.432,.054),(.425,.061),(.391,.061),(.384,-.079)],'paint')
    s.ring(.389,.401,.055,.08,'seal')
    s.ring(.386,.436,.072,.142,'ti')
    s.ring(.371,.411,.14,.335,'body')
    s.ring(.408,.42,.207,.252,'brass')
    for k in SIDES:
        s.rod((.334*k,0,0),(.431*k,0,0),.121,'ti',32)
    # Return lead disappears through a hollow bearing beside the barrel.
    s.tube([(.424,0,-.061),(.463,.091,-.107),(.416,.253,-.205),
            (.267,.507,-.237),(.135,.621,-.128),(.113,.58,-.082)],.019,'seal')
    s.mesh()


def return_dish(pitch,m):
    """Turned parabolic return, 6 mm wall. Discharge capsule at the focus."""
    r = Part('Parabolic_return',pitch,m)
    rings = [.026+(.376-.026)*i/BOWL_STEPS for i in range(BOWL_STEPS+1)]
    front = [(a,.03+a*a/(4*FOCUS)) for a in rings]
    r.spin([(a,d-.006) for a,d in front]+front[::-1],'mirror',64,smooth=True)
    r.rod((0,.023,0),(0,-.064,0),.045,'seal')
    r.rod((0,-.062,0),(0,-.129,0),.028,'brass')
    r.rod((0,-.126,0),(0,-.199,0),.026,'pale')
    r.rod((0,-.195,0),(0,-.207,0),.029,'mirror')
    # Spring seats leave an outer arc of the dish visible around the Fresnel.
    for j in range(CELL_CLIPS):
        a = tau*(j+.5)/CELL_CLIPS
        r.ring(.345,.385,.276,.302,'ti',arc=(a-.075,a+.075),n=4)
        x,z = .365*cos(a),.365*sin(a)
        r.rod((x,-.301,z),(x,-.312,z),.011,'body',6)
    r.mesh()


def optic(pitch,m):
    """Twelve moulded annular sectors around a common centre button."""
    lens = Part('Fresnel',pitch,m)
    lens.rod((0,-.272,0),(0,-.318,0),.07,'seal',32)
    lens.rod((0,-.317,0),(0,-.339,0),.067,'flash',32)
    for j in range(SECTORS):
        a = tau*j/SECTORS+.002
        b = tau*(j+1)/SECTORS-.002
        section = [(OPTIC_RADIUS,.28),(OPTIC_RADIUS,.301)]
        # A thin return under each groove, never a gap between concentric steps.
        for i in range(GROOVES):
            radius = OPTIC_RADIUS-(OPTIC_RADIUS-.068)*(i+1)/GROOVES
            section.append((radius,.310+.022*(i+1)/GROOVES))
            section.append((radius,.301+.022*(i+1)/GROOVES))
        section.append((.068,.28))
        lens.spin(section,'flash',n=7,arc=(a,b))
    lens.ring(OPTIC_RADIUS-.001,.342,.274,.292,'seal',n=84)
    lens.spin([(.352,.27),(.352,.308),(.347,.315),(.329,.315),
               (.323,.307),(.323,.301),(.331,.298),(.331,.27)],'ti',n=84)
    lens.mesh()


def baffle(pitch,m):
    """Knife edges in a black cowl. A polished front roll protects the flocking."""
    b = Part('Baffle',pitch,m)
    b.spin([(.407,.284),(.451,.34),(.474,.715),(.47,.733),
            (.435,.733),(.428,.704),(.37,.312)],'seal',64)
    for i in range(KNIFE_EDGES):
        d = .359+.052*i
        outer = .373+.148*(d-.312)
        b.spin([(outer,d-.006),(outer,d+.006),(outer-.024,d+.002),
                (outer-.024,d-.002)],'body',48)
    b.ring(.447,.465,.361,.425,'paint')
    b.ring(.462,.479,.647,.674,'body')
    b.spin([(.481,.689),(.485,.695),(.485,.72),
            (.48,.725),(.464,.725),(.464,.689)],'ti',64)
    # Rolled lip turns back toward the central aperture, interrupted at the keys.
    for j in range(RIBS):
        a = tau*j/RIBS+RIB_INDEX
        b.spin([(.458,.73),(.466,.737),(.461,.75),(.434,.75),
                (.422,.738),(.416,.708),(.436,.724)],
               'ti' if j!=1 else 'paint',n=24,arc=(a+.072,a+tau/RIBS-.072))
    b.mesh()


def guards(pitch,m):
    g = Part('Impact_guard',pitch,m)
    g.spin([(.545,.756),(.556,.769),(.556,.802),(.546,.812),
            (.493,.812),(.488,.797),(.488,.756)],'body',n=72)
    for j in range(RIBS):
        angle = tau*j/RIBS+RIB_INDEX
        def point(r,d):
            return Vector((cos(angle)*r,-d,sin(angle)*r))
        mat = 'pale' if j==1 else 'ti'
        # Newer rib is thicker and seats on a packing shim.
        p = [point(.416,.105),point(.484,.161),point(.567,.359),
             point(.576,.445),point(.55,.697),point(.513,.783)]
        g.tube(p,.043 if j==1 else .032,mat,n=12,steps=4)
        g.rod(point(.569,.35),point(.576,.421),.055,'body',12)
        g.rod(point(.569,.355),point(.572,.369),.057,'brass' if j==1 else 'ti',12)
        g.rod(point(.54,.696),point(.523,.781),.058,'body',12)
        g.rod(point(.52,.783),point(.52,.835),.024,'ti',6)
        g.rod(point(.52,.834),point(.52,.837),.011,'seal',6)
        g.ring(.422,.451,.082,.148,'body',n=5,arc=(angle-.103,angle+.103))
        if j==1:
            g.ring(.472,.537,.795,.815,'pale',n=6,arc=(angle-.108,angle+.108))
    # Splice over the cracked lip. A second ply under just one edge.
    g.ring(.553,.565,.75,.811,'fade',arc=(.527,1.427),n=14)
    g.ring(.49,.568,.808,.818,'paint',arc=(.548,1.415),n=14)
    g.ring(.499,.564,.817,.824,'ti',arc=(.57,.726),n=4)
    for angle in (.608,.696,1.342):
        x,z = .53*cos(angle),.53*sin(angle)
        g.rod((x,-.816,z),(x,-.829,z),.014,'body',8)
    g.mesh()


def old_tape(part,centre,width,angle,seed):
    """Fractured amber foil over a darker adhesive bed. One loosened corner."""
    rng = Random(SEED+seed)
    rot = Matrix.Rotation(angle,3,'Y')
    lift = (.003,.001,.005)[seed]
    height = (.052,.043,.029)[seed]
    def pt(x,y,z):
        return Vector(centre) + rot @ Vector((x,y,z))
    # A darker line of adhesive survives where the edge has curled.
    part.box(pt(0.,0.,0.),(width+.001,.002,height+.003),'old',.0005,rot)
    v,faces=[],[]
    for i in range(PATCH_STEPS+1):
        u = i/PATCH_STEPS
        a = height*.5+rng.uniform(-.003,.001)
        b = -height*.5+rng.uniform(-.001,.003)
        x = (u-.5)*width
        d = -.00155-.00028*sin(12*u)
        for y in (0.,.00125):
            v.extend((pt(x,d+y,b),pt(x,d+y-lift*u**7,a)))
        if i:
            j = (i-1)*4
            faces.extend(((j,j+4,j+5,j+1),(j+3,j+7,j+6,j+2),
                          (j+1,j+5,j+7,j+3),(j+2,j+6,j+4,j)))
    j = PATCH_STEPS*4
    faces.extend(((0,1,3,2),(j+1,j,j+2,j+3)))
    part.add(v,faces,'fade')
    for i in range(seed+1):
        part.box(pt(-width*.345+.012*i,-.00181,0.),(.004,.0013,height*.52),'old',.0003,rot)


def power(root,m):
    """Offset converter. A heat-darkened cover below the unswitched lamp."""
    p = Part('Converter',root,m)
    p.box((1.392,-.501,.032),(1.192,.472,1.014),'ti',.037)
    p.box((1.392,-.736,.032),(1.153,.04,.969),'seal',.015)
    p.box((1.392,-.775,.032),(1.145,.052,.957),'body',.016)
    p.box((1.64,-.813,-.226),(.524,.034,.335),'hot',.009)
    p.box((1.064,-.806,.027),(.312,.017,.704),'paint',.006)
    for k in SIDES:
        for t in SIDES:
            x = 1.639+.226*t
            z = -.224+.134*k
            p.fastener((x,-.83,z),.015,'ti' if k<0 else 'body',turn=x+4*z)
            x,z = 1.064+.119*t,.027+.317*k
            p.fastener((x,-.8145,z),.012,'ti',turn=-x+z)
            x,z = 1.392+.528*t,.032+.435*k
            p.fastener((x,-.801,z),.016,'ti',turn=3*x+z)
        # Two differently coloured bayonet locking bands.
        z=.047+.197*k
        p.ring(.081,.11,.001,.006,'hot',p=(1.054,-.813,z),n=32)
        p.ring(.088,.101,.005,.007,'brass' if k>0 else 'ti',p=(1.054,-.813,z),
               n=12,arc=(-1.47,.04 if k<0 else 1.24))
        p.box((1.147,-.823,z),(.031,.009,.013),'body',.001)
    # The return heat sink is isolated from the cabin loop.
    for j in range(FINS):
        p.box((2.018,-.496,-.306+j*.094),(.109,.378,.022),'ti',.005)
    specs = ((1.378,-.801,.295,.186,-.094),(1.343,-.801,.214,.122,.069),
             (1.538,-.830,-.25,.124,.027))
    for j in range(BLEACHED):
        x,y,z,w,a=specs[j]
        old_tape(p,(x,y,z),w,a,j)
    # The lid lever rubs across the upper side of its curved seat.
    pivot = (1.769,-.828,-.241)
    p.rod(pivot,(1.769,-.862,-.241),.056,'seal',24)
    p.ring(.031,.056,.033,.038,'ti',n=17,arc=(.1,2.24),p=pivot)
    p.rod((1.769,-.86,-.241),(1.769,-.885,-.241),.031,'brass',16)
    p.box((1.761,-.894,-.247),(.137,.029,.033),'ti',.006,Matrix.Rotation(.451,3,'Y'))
    p.mesh()


def marker(root,m):
    l = Part('Starboard_fixed',root,m)
    c = (1.729,-.798,.24)
    l.ring(.116,.176,0,.046,'ti',n=32,p=c)
    l.ring(.109,.147,.043,.113,'body',n=32,p=c)
    l.ring(.106,.14,.109,.131,'seal',n=32,p=c)
    l.spin([(.115,.126),(.118,.133),(.112,.142),(.102,.146),(.099,.126)],'brass',n=32,p=c)
    l.spin([(.109,.115),(.108,.144),(.101,.153),(.096,.167),(.085,.181),
            (.066,.196),(.036,.205),(.011,.208),(.011,.15),
            (.079,.15),(.079,.115)],'nav',n=40,p=c,smooth=True)
    l.ring(.098,.103,.151,.155,'body',n=32,p=c)
    l.rod((c[0],c[1]-.152,c[2]),(c[0],c[1]-.209,c[2]),.012,'nav',16)
    for angle in (.12,pi+.12):
        x,z = c[0]+.157*cos(angle),c[2]+.157*sin(angle)
        l.rod((x,c[1]-.043,z),(x,c[1]-.059,z),.011,'body',6)
    l.mesh()


def blankets(root,m):
    """Two different wrappings. Doubled hems trap a corrugated foil skin."""
    def rounded(v):
        return math.copysign(abs(v)**.485,v)
    rng=Random(SEED)
    for j in range(SKIRTS):
        k = SIDES[j]
        s = Part('Skirt_'+str(j+1),root,m)
        v,f=[],[]
        rows,cols = WRAP_ROWS,WRAP_SIDES
        phase = rng.uniform(0,tau)
        for a in range(rows+1):
            u = a/rows
            pinch = sin(u*pi)**.57
            for b in range(cols):
                th = b*tau/cols
                fold = .015*sin(8*th+phase+6*u)+.009*sin(13*th-7*u)
                r = pinch*(fold+rng.uniform(-.014,.015))
                x = rounded(cos(th))*(.661-.107*u+r)
                z = rounded(sin(th))*(.202-.030*u+r)
                v.append((x,-.39-u*.73+pinch*rng.uniform(-.015,.015),k*(.602+u*.114)+z))
                if a:
                    i,t = a*cols+b,a*cols+(b+1)%cols
                    f.extend([(i-cols,t-cols,t),(i-cols,t,i)])
        # Reverse skin and close both hems, 1.6 mm effective foil thickness.
        p = len(v)
        inner = [(x*.997,y,z+(k*(.602+.114*(i//cols)/rows)-z)*.009)
                 for i,(x,y,z) in enumerate(v)]
        underside = [tuple(x+p for x in reversed(face)) for face in f]
        for b in range(cols):
            nxt = (b+1)%cols
            o = rows*cols
            underside.extend([(nxt,b,p+b,p+nxt),(o+b,o+nxt,o+nxt+p,o+b+p)])
        s.add(v+inner,f+underside,'foil')
        for end in (0,1):
            ring = v[end*rows*cols:(end*rows+1)*cols]
            dye = 'gold' if end==1 and k==1 else 'ti'
            s.band(ring,dye,.013)
            s.box((0,-.39-.73*end,k*(.602+end*.114)),
                  ((1.328,1.119)[end],.033,(.401,.343)[end]),'seal',.014)
        seam = [v[i*cols+(4 if j else 20)] for i in range(rows+1)]
        s.tube(seam,.008,'body',n=6,steps=1)
        s.mesh()


def harness(root,m):
    """Two different lengths of jacket on turned plugs. One dogleg, one cut tie."""
    w = Part('Loop_harness',root,m)
    for j in range(LOOMS):
        k = SIDES[j]
        z = .047+.197*k
        x = 1.054
        def plug(d0,d1,r,dye,n=12):
            w.rod((x,-d0,z),(x,-d1,z),r,dye,n)
        plug(.811,.874,.082,'body',8)
        plug(.867,.891,.062,'brass')
        plug(.889,.936,.057,'ti')
        plug(.933,.972,.045,'seal')
        plug(.94,.952,.051,'gold')
        first = [(x,-.969,z),(x,-1.02,z)]
        if j:
            first += [(1.034,-1.069,z-.012),(.956,-1.091,z-.048)]
        points = first + [(.889,-1.239-j*.126,.46*k),
                          (.942,-1.462-j*.119,.871*k),(.782,-1.501-j*.102,1.106*k),
                          (.587,-1.503,1.028*k),(.554,-1.468,.769*k),(.456,-1.45,.769*k)]
        w.tube(points,.024 if j==0 else .021,'seal')
        w.rod((.461,-1.45,.769*k),(.51,-1.45,.769*k),.042,'ti',12)
        w.rod((.393,-1.45,.769*k),(.468,-1.45,.769*k),.068,'body',8)
        w.rod((.425,-1.45,.769*k),(.449,-1.45,.769*k),.073,'brass',8)
        q = Vector(points[-5])
        e = (Vector(points[-4])-Vector(points[-6])).normalized()
        w.rod(q-.014*e,q+.014*e,.031,'gold',12)
        w.box(q+Vector((.021,-.022,0)),(.028,.025,.035),'fade')
        if j:
            w.rod(q+Vector((.022,-.022,0)),q+Vector((.069,-.042,.031)),.008,'fade',6)
        else:
            w.tube([q+Vector(offset) for offset in ((.021,-.021,0),(.079,-.073,.015),
                   (.12,-.126,.101),(.106,-.174,.134),(.121,-.203,.144))],.008,'fade',6,3)
    w.mesh()


def witness(yaw,m):
    """The upper shaft carries the polished pickoff above the chord of the truss.

    Near f115 the centre normal bisects S1's bearing and the bend where
    the high arch meets the approaching wing. A shallow bow moves the
    reflection down the vane. No emission or animation on the finish.
    """
    s = Part('Shaft',yaw,m)
    def spindle(a,b,r,mat,tip=None):
        s.rod((0,0,a),(0,0,b),r,mat,24,tip)
    spindle(1.23,1.30,.156,'ti')
    spindle(1.297,1.346,.136,'seal')
    spindle(1.343,1.627,.129,'body',.084)
    spindle(1.611,2.59,.073,'ti')
    spindle(1.67,1.718,.092,'gold')
    spindle(2.255,2.33,.093,'body')
    spindle(2.578,2.65,.111,'ti')
    spindle(2.643,2.69,.095,'seal')
    s.mesh()
    s = Part('Index_vane',yaw,m)
    # (normal, tangent to orbit, swept short edge)
    R = Matrix.Rotation(radians(3.23),3,'Z') @ Matrix.Rotation(radians(-39.85),3,'Y')
    centre = Vector((.09,0.,3.024))
    def point(u,z,b=0.):
        return centre + R @ Vector((b + .5*VANE_BOW*u*u,u,z))
    # The pickoff is a stack of three grazing mirrors. Two spring leaves
    # above the stiff back have slightly different sets. The 18 cm slots
    # pass the reflected ray at the ~3 degree grazing angle of acquisition.
    # The backs and cut edges are blackened. Only the fronts are silver.
    def leaf(offset, half_height, half_length, shim, gauge):
        vs,fs=[],[]
        for i in range(VANE_STEPS+1):
            u = half_length*(2*i/VANE_STEPS-1)
            h = half_height-max(0.,abs(u)-1.05)*.78
            depth = offset + shim*u
            vs += [point(u,-h,depth),point(u,h,depth),
                   point(u,h,depth-gauge),point(u,-h,depth-gauge)]
            if i:
                a = 4*i-4
                fs.append((a,a+4,a+5,a+1))
        s.add(vs,fs,'silver',True)
        back = []
        for a in range(0,VANE_STEPS*4,4):
            back.extend([(a+j,a+j+4,a+k+4,a+k) for j,k in ((1,2),(2,3),(3,0))])
        a = VANE_STEPS*4
        back += [(0,1,2,3),(a+3,a+2,a+1,a)]
        s.add([], [tuple(i-len(vs) for i in f) for f in back], 'body')

    leaf(0., .758, VANE_HALF, 0., .042)
    leaf(.182, .745, 1.31, .0038, .009)
    leaf(.357, .723, 1.26, -.0033, .007)
    for k in SIDES:
        for sign in SIDES:
            u,z = k*.985,sign*.69
            s.rod(point(u,z,-.038),point(u,z,.369),.014,'ti',10)
            s.rod(point(u,z,.347),point(u,z,.365),.028,'body',12)
            s.rod(point(u,z,.365),point(u,z,.374),.02,'brass' if k+sign==2 else 'ti',6)
    for k in SIDES:
        s.rod(point(-1.068,k*.74,-.03),point(1.068,k*.74,-.03),.019,'ti',8)
        anchor=point(.91*k,-.31,-.067)
        s.box(anchor,(.064,.168,.178),'ti',.006,R)
        s.rod((0,0,2.29),anchor,.032,'body',10)
        s.rod((0,0,2.62),anchor,.018,'ti',10)
        s.rod(point(k*1.08,-.63,-.06),point(k*1.08,.63,-.06),.024,'ti',8)
    s.rod((0,0,2.585),point(0,0,-.061),.07,'body',16)
    s.box(point(0,0,-.075),(.09,.268,.301),'paint',.009,R)
    s.mesh()


def spill(pitch):
    light = bpy.data.lights.new('LIFE_LAMP_Guard', 'POINT')
    light.color = WHITE
    light.shadow_soft_size = .068
    light.use_custom_distance = True
    light.cutoff_distance = .65
    light.cycles.max_bounces = 1
    pulse(light,'energy',WATTS)
    key_finish(light,'Guard_wash')
    make_object('LAMP_Guard',light,pitch,(.247,-.709,.179))


def track(yaw,pitch):
    """Azimuth slews first. The elevation servo settles just before lock.

    Derive the locked axes from the survey bearing in the S1 contract. They
    remain valid if the camera crew trims their path inside the allowed box.
    After S1 the yoke coasts to a hold and the beacon keeps its cadence.
    """
    p0,p1 = map(Vector,base.PATHS['S1'][:2])
    duration = base.FRAMES['S1']-1
    azimuth = [(1,-17.8),(69,-17.8),(88,-12.8),(118,11.8),(125,14.14)]
    elevation = [(1,8.),(78,8.),(102,1.82),(121,-4.65)]
    for frame in VISIBLE_PULSES + (base.FRAMES['S1']+6,):
        sight = p0 + (p1-p0)*((frame-1)/duration) - PIVOT
        azimuth.append((frame,math.degrees(math.atan2(sight.x,-sight.y))))
        elevation.append((frame,-math.degrees(math.atan2(sight.z,math.hypot(sight.x,sight.y)))))
    for ob,index,axis,values in ((yaw,2,'Azimuth',azimuth),(pitch,0,'Elevation',elevation)):
        for frame,angle in values:
            ob.rotation_euler[index] = radians(angle)
            ob.keyframe_insert('rotation_euler',index=index,frame=frame)
        key_finish(ob,'Drive_'+axis)


def build():
    c = bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(c)
    m = finishes()
    root = make_object('Shoe',loc=ROOT)
    yaw = make_object('Azimuth',parent=root,loc=PIVOT-ROOT)
    pitch = make_object('Elevation',parent=yaw)
    saddle(root,m)
    bosses(root,m)
    yokes(root,m)
    carrier(yaw,m)
    head(pitch,m)
    return_dish(pitch,m)
    optic(pitch,m)
    baffle(pitch,m)
    guards(pitch,m)
    power(root,m)
    marker(root,m)
    blankets(root,m)
    harness(root,m)
    witness(yaw,m)
    spill(pitch)
    track(yaw,pitch)
    sample_bound(pitch,m['flash'])
    sample_bound(root,m['nav'],True)
