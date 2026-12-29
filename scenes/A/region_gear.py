"""F-WTSS underwing equipment. All dimensions in apron coordinates, metres.
S2 from low, forward and port. All new meshes. No changes to JET.

Each cover has a continuous front across both mouths. Its inner and outer
returns are anchored to the fences. The trailing skirt is a second mesh,
registered to the lower welt of the front, with folded side pieces. Separate
boots fit the lowered auxiliary doors in shared._wing_pod. Deformations are
relative shape keys. They need no frame handler or cache.

One wedge mesh per side of each wheel group, including the forged staple
and a floor-conforming rope. Alter dimensions in wedge(), paint and edge
loss in timber_shader(), timing in GUSTS and skirt_motion().
"""
from math import pi, tau, cos, sin, exp, sqrt, hypot
import random

import bpy
from mathutils import Vector
import numpy as np

import shared
import base

PREFIX = 'GEAR_'
SIDES = (-1, 1)
LIP_STEPS = (160, 78)
FACING_W = .143
RETURN_STEPS = (40, 78)
SKIRT_STEPS = (160, 29)
AUX_STEPS = (42, 26)
# Amount of spare fabric left at each of the four bottom turns.
AUX_LAPS = (.163, .236, .178, .129)
GORE_STEPS = 23
TACKS = (0., 1.)
CLIP_H = (base.NOSE_WHEELS[0][2]+.762, base.AXIS_H-3.707, base.AXIS_H-2.798)
SEED = 30061973
CHOCK_STEPS = (38,54)
BOGIES = ('N', 'P', 'S')
# Wedge indices are nose fore/aft, port fore/aft, starboard fore/aft.
CHOCK_HEIGHTS = (.198,.193,.267,.246,.253,.249)
CHOCK_HALVES = (.412,.427,.604,.576,.573,.589)
PULL_HEIGHTS = (.42,.49,.54,.415,.48,.44)
PULL_SWEEP = (-.06,.171,.146,.201,-.13,.062)
BROKEN_EDGES = (0,2,3,4)
SPLIT_ENDS = (0,3)
MUD_ON_FACE = (0,2,4)
LONG_CORD, BENT_STAPLE = 3,2
FRAME_KEYS = range(-4,223)
# (peak frame in S2, amplitude, width). Two stronger pulls around beats
# 29 and 99, with the least motion under the change on the roof at 71.
GUSTS = ((1,.72,5.8), (8,.22,2.9), (29,.95,4.5), (36,.43,4.1), (57,.66,6.5),
         (82,.27,4), (99,.88,5.1), (119,.53,6), (149,.92,9),
         (178,.52,5), (200,.89,6), (218,.4,5))
TOP_X, TOP_H = base.INLET_TOP
LOW_X, LOW_H = base.INLET_BOTTOM
IN_X, IN_H = base.AUX[0]
OUT_X, OUT_H = base.AUX[1]
MID = sum(abs(y) for y in base.INLET_Y)/len(base.INLET_Y)
HALF = base.INLET_RETURN_T - MID
# The gear fairing ends at MAIN_X + .04 + 1.15/2. Only 43 mm
# between fairing and inboard fence there. Hold the return flat until clear.
FAIRING_END = base.MAIN_X+.04+1.15/2


def name(s):
    return PREFIX+s


def sat(t):
    return min(1.,max(0.,t))


def inboard_slack(s):
    u = sat((s-FAIRING_END-.028)/.31)
    return u*u*(3.-2.*u)


def bell(x, w):
    return exp(-(x/w)**2)


def lerp(a, b, u):
    return a+(b-a)*u


def mix_rgb(a,b,t):
    return tuple(lerp(x,y,t) for x,y in zip(a,b))


def weathering(mesh, rest):
    """Exposure on the shouldered edge, ingrained oil where hands take hold.

    Store these broad marks in the cut of each piece of canvas. No world
    projections, including on the pull tabs when they move into the light.
    """
    x,y,z = rest.T
    # Distance along the inclined face. Use the full 3D position for marks
    # so the traces break round the returns without repeating on the back.
    r = .79*(x-TOP_X)+.61*(TOP_H-z)
    s = np.abs(y)
    def ramp(v):
        a = np.clip(v,0.,1.)
        return a*a*(3.-2.*a)
    # Chalky high spots of the exposed panel, giving way to deeper dye.
    nap = np.sin(13*y+4.*r)*np.cos(11*r+4*y)
    fade = (.156+.031*nap)*ramp((.965-r+.092*np.sin(8*y))/.75)
    # Folds are rubbed pale along the ridges when the covers are stowed.
    relief = -.61*(x-TOP_X)-.79*(z-TOP_H)
    fade += .065*ramp((relief-.156)/.113)*ramp((1.96-r)/.39)
    fade *= np.where(y>0.,.94,1.)
    # Dragging the boots over each scoop bleaches the folded edges first.
    # Handling polishes the piping at the scoop mouths. The hidden
    # cloth behind it still has its dye.
    jaw = ramp((x-37.86)/.45)*ramp((2.68-z+.032*nap)/.241)
    fade += (.116+.059*nap)*jaw*ramp((38.86-x)/.44)
    # Oil from handling the lower jaw. Soft lobes with a broken tide line.
    crepe = .24*np.sin(32*y+23*r+np.cos(38.*y))*np.cos(24*r-9*y)
    crepe += .17*np.cos(41*r+49*y)*np.cos(33*y-27*r)
    def rub(t,d,w,h,slope):
        a,b = (y-t)/w,(r-d+slope*(y-t))/h
        return ramp((1.-a*a-b*b+crepe)*.92)
    oil = np.maximum.reduce((
        .75*rub(-4.64,1.57,.248,.144,-.41),
        .57*rub(-4.87,1.68,.149,.08,-.17),
        .72*rub(-6.13,1.82,.124,.218,.58),
        .68*rub(-7.03,1.17,.109,.227,-.21),
        .67*rub( 6.57,1.26,.217,.114,-.43)))
    # Tallow at the centre buckle and the bottom turn, dirtier on the
    # older far cover. The boot lining is dark where the tape doubles back.
    soil = .18*ramp((3.19-z+.06*nap)/.45)+.38*ramp((.31-abs(s-MID))/.25)*ramp((3.38-z)/.48)
    soil += np.where(y>0.,.112,0.)
    soil += .12*ramp((x-37.4)/.8)*ramp((2.59-z)/.18)
    attr = mesh.attributes.new(name('Wear'),'FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.column_stack((fade,oil,soil)).astype(np.float32).ravel())


def fabric_shader(mat, ink=False):
    """Dyed drill, washed on the exposed face and rubbed on the folds.
    Persist undeformed coordinates with each piece so the dye moves with it.
    The cloth passes a little light diffusely through from the other side.
    """
    t = mat.node_tree
    bsdf = next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    out = next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
    col = tuple(mat.diffuse_color)
    def node(kind,x,y):
        n = t.nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        return n
    def wire(a,b):
        t.links.new(a,b)
    ref = node('Attribute',-1380,0)
    ref.attribute_name = name('Rest')
    def noise(hz,top,detail=3.):
        n = node('TexNoise',-1080,top)
        wire(ref.outputs['Vector'],n.inputs['Vector'])
        n.inputs['Scale'].default_value = hz
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .64
        return n.outputs['Fac']
    # Weather and bleach over a hand's breadth. Ink is only partly opaque.
    stain = noise(28. if ink else 3.6,490)
    ramp = node('ValToRGB',-861,490)
    wire(stain,ramp.inputs[0])
    deep, sun = ramp.color_ramp.elements
    deep.position,sun.position = ((.39,.58) if ink else (.244,.733))
    deep.color = (col[0]*.67,col[1]*.73,col[2]*.76,1.)
    sun.color = mix_rgb(col,shared._linear('#B96954'),.135)
    tag = mat.name[len(PREFIX):]
    swatches = {
        'Blank':('#84162A','#BD343E'),
        'Facing':('#861C2D','#A9343A'),
        'Return':('#661628','#A93142'),
        'Pocket':('#751529','#AA2A39'),
        'Cuff':('#96212B','#D94037'),
        'Turn':('#9B232B','#D0503E'),
        'Web':('#9A4630','#E89B69'),
        'Darning':('#5F172A','#7A2E34'),
        'Bleached':('#A83E2E','#E3835A'),
        'Stencil':('#954644','#E9D5BF')}
    if tag in swatches:
        deep.color,sun.color = map(shared._linear,swatches[tag])
    dye = ramp.outputs[0]
    if not ink:
        patina = node('Attribute',-1160,858)
        patina.attribute_name = name('Wear')
        factors = node('SeparateXYZ',-874,829)
        wire(patina.outputs['Vector'],factors.inputs[0])
        for i,code in enumerate(('#E68A65','#421721','#391C24')):
            layer = node('MixRGB',-553+i*190,603)
            wire(factors.outputs[i],layer.inputs[0])
            wire(dye,layer.inputs[1])
            layer.inputs[2].default_value = shared._linear(code)
            dye = layer.outputs[0]
    bsdf.location = 96,268
    wire(dye,bsdf.inputs['Base Color'])
    tooth = noise(14.,94)
    m = node('MapRange',-753,48)
    rough = bsdf.inputs['Roughness'].default_value
    for i,r in enumerate((.29,.74,rough-.145,rough+.11),1):
        m.inputs[i].default_value = r
    wire(tooth,m.inputs[0])
    wire(m.outputs[0],bsdf.inputs['Roughness'])
    if ink:
        bsdf.inputs['Specular IOR Level'].default_value = .11
        out.location = 438,298
        return
    grain = noise(117.,-230,2.)
    bump = node('Bump',-436,-170)
    wire(grain,bump.inputs['Height'])
    bump.inputs['Distance'].default_value = .0011
    bump.inputs['Strength'].default_value = .34
    wire(bump.outputs[0],bsdf.inputs['Normal'])
    bsdf.inputs['Sheen Weight'].default_value = .18
    bsdf.inputs['Sheen Tint'].default_value = shared._linear('#D9AAA2')
    if mat.name==name('Return'):
        bsdf.inputs['Sheen Weight'].default_value = .16
        bsdf.inputs['Specular IOR Level'].default_value = .13
    if mat.name==name('Facing'):
        bsdf.inputs['Sheen Weight'].default_value = .24
        bsdf.inputs['Sheen Tint'].default_value = shared._linear('#ED9399')
        bsdf.inputs['Specular IOR Level'].default_value = .26
    if tag in ('Cuff','Turn'):
        bsdf.inputs['Sheen Weight'].default_value = .42 if tag=='Cuff' else .59
        bsdf.inputs['Sheen Tint'].default_value = shared._linear('#E7AAA0')
    if tag=='Blank':
        bsdf.inputs['Sheen Weight'].default_value = .395
        bsdf.inputs['Sheen Roughness'].default_value = .605
        bsdf.inputs['Specular IOR Level'].default_value = .21
        bsdf.inputs['Sheen Tint'].default_value = shared._linear('#D9AAA8')
    x = node('BsdfTranslucent',96,544)
    wire(dye,x.inputs[0])
    mix = node('MixShader',462,359)
    mix.inputs[0].default_value = .075 if tag=='Blank' else .04
    wire(bsdf.outputs[0],mix.inputs[1])
    wire(x.outputs[0],mix.inputs[2])
    out.location = 708,332
    wire(mix.outputs[0],out.inputs[0])


def timber_shader(mat,nose):
    """Per-point channels hold brush direction, edge damage and tyre pressure.
    Break the paint where the wood has been hit. Keep marks of the airfield
    rubber on the bearing slopes, mud on the bottom edges and around staples.
    """
    t = mat.node_tree
    p = next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    def node(kind,x,y,values=(),out=0,**props):
        n = t.nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        for k,v in props.items():
            setattr(n,k,v)
        for i,v in enumerate(values):
            if isinstance(v,bpy.types.NodeSocket):
                t.links.new(v,n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[out]
    def mathnode(op,x,y,*args):
        return node('Math',x,y,args,operation=op)
    def remap(f,a,b,x,y,c=0.,d=1.):
        return node('MapRange',x,y,(f,a,b,c,d))
    def mix(w,a,b,x,y):
        return node('MixRGB',x,y,(w,a,b))
    def col(code):
        return shared._linear('#'+code)
    data = node('Attribute',-2520,1010,out='Vector',attribute_name=name('Timber'))
    stripe,wear,stain = node('SeparateXYZ',-2320,1010,(data,)).node.outputs
    co = node('TexCoord',-2510,218,out='Object')
    sc = node('VectorMath',-2320,130,(co,(1.,.203,1.)),operation='MULTIPLY')
    texture = node('TexNoise',-2100,170,(sc,))
    texture.node.inputs['Scale'].default_value = 62.
    texture.node.inputs['Roughness'].default_value = .68
    texture.node.inputs['Detail'].default_value = 5.
    scrape = node('TexNoise',-2110,-219,(co,))
    scrape.node.inputs['Scale'].default_value = 10.
    scrape.node.inputs['Detail'].default_value = 4.
    pattern = mathnode('MULTIPLY_ADD',-1870,1425,texture,.32,stripe)
    phase = mathnode('PINGPONG',-1650,1425,pattern,1.)
    bar = remap(phase,.482 if nose else .446,.553 if nose else .509,-1430,1425)
    grain = remap(texture,.265,.72,-1820,983)
    yellow = mix(grain,col('A75C19' if nose else 'A9701F'),col('F5AE41' if nose else 'EFBF55'),-1450,1096)
    dark = mix(grain,col('571319' if nose else '191B21'),col('992C17' if nose else '3D372D'),-1440,876)
    stripe = mix(bar,dark,yellow,-1190,1225)
    wood = mix(grain,col('603823'),col('C79865'),-1230,520)
    # Long chips along the grain on top of broader knocks and heel marks.
    flakes = mix(.42,texture,scrape,-1865,572)
    wear = mathnode('MULTIPLY_ADD',-1630,503,wear,.59 if nose else .64,flakes)
    chips = remap(wear,.777,.854,-1420,526)
    paint = mix(chips,stripe,wood,-946,1030)
    smudge = mathnode('MULTIPLY_ADD',-1540,-243,scrape,.91,stain)
    soil = remap(smudge,.499,1.378,-1240,-200,0.,.96)
    coat = mix(soil,paint,col('302624'),-700,825)
    rough = remap(wear,.26,1.05,-940,258,.456,.82)
    scratch = mathnode('MULTIPLY_ADD',-935,-172,chips,-.43,texture)
    normal = node('Bump',-652,-75)
    normal.node.inputs['Distance'].default_value = .0026
    normal.node.inputs['Strength'].default_value = .52
    t.links.new(scratch,normal.node.inputs['Height'])
    t.links.new(coat,p.inputs['Base Color'])
    p.inputs['Specular IOR Level'].default_value = .23
    t.links.new(rough,p.inputs['Roughness'])
    t.links.new(normal,p.inputs['Normal'])


def rope_shader(mat):
    t = mat.node_tree
    p = next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    co = t.nodes.new('ShaderNodeTexCoord')
    co.location = -1020,80
    n = t.nodes.new('ShaderNodeTexNoise')
    n.location = -795,80
    t.links.new(co.outputs['Object'],n.inputs['Vector'])
    n.inputs['Scale'].default_value = 116.
    n.inputs['Roughness'].default_value = .75
    shades = t.nodes.new('ShaderNodeValToRGB')
    shades.location = -504,279
    t.links.new(n.outputs['Fac'],shades.inputs[0])
    for stop,v,col in zip(shades.color_ramp.elements,(.31,.7),('#33241A','#B59873')):
        stop.position = v
        stop.color = shared._linear(col)
    t.links.new(shades.outputs[0],p.inputs['Base Color'])
    bump = t.nodes.new('ShaderNodeBump')
    bump.location = -473,-117
    bump.inputs['Distance'].default_value = .0023
    bump.inputs['Strength'].default_value = .48
    t.links.new(n.outputs[0],bump.inputs['Height'])
    t.links.new(bump.outputs[0],p.inputs['Normal'])
    p.inputs['Sheen Weight'].default_value = .29
    p.inputs['Sheen Tint'].default_value = shared._linear('#C1A887')


def palette():
    """A different finish on the handled binding and tightly drawn webbing."""
    mats = {}
    for tag in ('rubber', 'steel', 'alloy', 'chrome', 'gasket'):
        mats[tag] = shared.finish(tag, name('Fittings'))
    def pigment(tag, col, r, metal=0., cloth=False):
        m = mats[tag] = bpy.data.materials.new(name(tag))
        m.diffuse_color = shared._linear('#'+col)
        m.use_nodes = True
        t = m.node_tree
        p = next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
        p.inputs['Roughness'].default_value = r
        p.inputs['Base Color'].default_value = m.diffuse_color
        p.inputs['Metallic'].default_value = metal
        if cloth:
            p.inputs['Sheen Roughness'].default_value = .63
            p.inputs['Specular IOR Level'].default_value = .29
        if cloth or tag=='Stencil':
            fabric_shader(m,tag=='Stencil')
        return m
    pigment('Blank',shared.TEST_RED[1:],.755,cloth=True)
    pigment('Facing',shared.TEST_RED[1:],.71,cloth=True)
    pigment('Return',shared.TEST_RED[1:],.71,cloth=True)
    pigment('Binding','7B1F2A',.62,cloth=True)
    pigment('Web','B8614A',.65,cloth=True)
    pigment('Darning','5B1929',.79,cloth=True)
    pigment('Bleached','B74E49',.84,cloth=True)
    pigment('Pocket','942033',.73,cloth=True)
    pigment('Cuff','B43B36',.77,cloth=True)
    pigment('Turn','A73A2A',.79,cloth=True)
    pigment('Stencil','ECE0CD',.72)
    pigment('Twist','473930',.79)
    pigment('Fray','C09A6F',.86)
    pigment('Pitch','252222',.55)
    rope_shader(mats['Twist'])
    timber_shader(pigment('Main paint','DFA537',.49),False)
    timber_shader(pigment('Nose paint','D58F39',.57),True)
    pigment('Galvanized','938672',.42,.72)
    pigment('Eyelet','C69754',.38,.67)
    pigment('Lash','C79A73',.78)
    pigment('Repair plate','AEA38A',.51,.49)
    return mats


class Piece:
    """Join small static details by assembly. Sheets are parametric patches,
    with the heavier rolled edges made of swept polygons."""
    def __init__(self):
        self.v, self.f, self.ids, self.sm, self.tags = [], [], [], [], []

    def face(self, verts, mat, smooth=True, flip=False):
        if mat not in self.tags:
            self.tags.append(mat)
        self.f.append(verts[::-1] if flip else verts)
        self.ids.append(self.tags.index(mat))
        self.sm.append(smooth)

    def sheet(self, at, nu, nv, tag, flip=False):
        first = len(self.v)
        for j in range(nv+1):
            for i in range(nu+1):
                self.v.append(at(i/nu,j/nv))
                if i*j:
                    a = first+(j-1)*(nu+1)+i-1
                    mat = tag((i-.5)/nu,(j-.5)/nv) if callable(tag) else tag
                    self.face((a,a+1,a+2+nu,a+1+nu),mat,flip=flip)

    def tube(self, path, radius, mat, n=8, smooth=True):
        """Parallel transported section, circular or hexagonal stock."""
        pts = [Vector(a) for a in path]
        start = len(self.v)
        x = None
        for i,p in enumerate(pts):
            axis = (pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            if x is None:
                x = axis.orthogonal().normalized()
            else:
                x = (x - axis*x.dot(axis)).normalized()
            y = axis.cross(x)
            r = radius[i] if isinstance(radius,(tuple,list)) else radius
            a = len(self.v)
            self.v.extend(p+r*(cos(tau*j/n)*x+sin(tau*j/n)*y) for j in range(n))
            if i:
                for j in range(n):
                    b, c = a+j, a+(j+1)%n
                    self.face((b-n,c-n,c,b),mat,smooth)
        self.face(tuple(range(start,start+n)),mat,False,True)
        self.face(tuple(range(a,a+n)),mat,False)

    def rail(self, at, steps, radius, mat, n=7):
        self.tube([at(i/steps) for i in range(steps+1)],radius,mat,n)

    def emit(self, label, ctx):
        coll, root, mats = ctx
        me = bpy.data.meshes.new(name(label))
        me.from_pydata(self.v,[],self.f)
        for tag in self.tags:
            me.materials.append(mats[tag])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth', self.sm)
        me.update()
        if 'Blank' in self.tags or 'Cuff' in self.tags:
            rest = me.attributes.new(name('Rest'),'FLOAT_VECTOR','POINT')
            cut = np.asarray(self.v,dtype=np.float32)
            rest.data.foreach_set('vector',cut.ravel())
            weathering(me,cut)
        ob = bpy.data.objects.new(name(label),me)
        coll.objects.link(ob)
        ob.parent = root
        return ob


def skirt_motion(xyz, side, fields, gust, mode):
    """Roll up each strip of material through a fixed arc. Use 3 samples
    along the arc to keep length between poses. Superpose travelling folds
    by integrating small changes of slope from the fixed edge. Identical
    displacements for the welts and the free edges of the side gores.
    """
    nu,nv = SKIRT_STEPS
    fabric = xyz[:(nv+1)*(nu+1)].reshape(nv+1,nu+1,3)
    weights, edges = fields
    grid, influence, gather = np.array(weights).T
    grid = grid.astype(int)
    travel = np.zeros((len(FRAME_KEYS),2,3))
    def apply(label,dx,dy,dz,fn):
        def offsets(d):
            return np.broadcast_to(d,(nv+1,nu+1)).ravel()[grid]*influence
        disp = [offsets(d) for d in (dx,dy,dz)]
        ends = np.array(disp)[:,[nv*(nu+1),(nv+1)*(nu+1)-1]].T
        travel[:] += np.asarray([fn(f) for f in FRAME_KEYS])[:,None,None]*ends
        mode(label,*disp,fn)
    x,_,z = (fabric-fabric[:1]).transpose((2,0,1))
    dev = side*fabric[0,:,1]-MID
    v = np.linspace(0.,1.,nv+1)[:,None]
    outer = np.clip((dev+.69)/1.38,0.,1.)
    outer = outer*outer*(3.-2.*outer)
    pull = (1.-outer,outer)
    # Desired stroke measured vertically, from the resting lower welt.
    lo,hi = (.252,.298) if side<0 else (.251,.274)
    kick = np.minimum(-z[-1]-.053,lerp(lo,hi,outer))
    length = np.hypot(z[-1],x[-1])
    angle = np.arcsin((z[-1]+kick)/length)-np.arctan2(z[-1],x[-1])
    def rotate(a):
        return (x*(np.cos(a)-1.)-z*np.sin(a),x*np.sin(a)+z*(np.cos(a)-1.))
    dx,dz = rotate(angle)
    hx,hz = rotate(angle*.5)
    cx,cz = 4.*hx-2.*dx,4.*hz-2.*dz
    def lift(f, j):
        return gust(f+.72+(5.3+.4*side)*(1-j))+.051*sin(f*.45+j+side)
    def slope(dtheta):
        # Linearized arc over each short element, i.e. normal * ds * angle.
        def integrate(a):
            return np.cumsum(np.diff(a,axis=0,prepend=a[:1])*dtheta,axis=0)
        return -integrate(z),integrate(x)
    bx,bz = slope(.295*np.cos(v*pi))
    for j,w in enumerate(pull):
        apply('Lift %d'%j,dx*w,dx*w*base.WIND[1],dz*w,lambda f:lift(f,j))
        apply('Radius %d'%j,cx*w,0.,cz*w,lambda f:lift(f,j)*(1.-lift(f,j)))
        apply('Draw %d'%j,bx*w,.012*side*w*np.sin(v*pi),bz*w,
              lambda f:lift(f+2.,j)-lift(f-1.5,j))
    # Gust reaches the inboard cloth a little earlier. Interpolate across
    # the whole skirt, including the second-order term of the arc.
    blend = pull[0]*pull[1]
    apply('Crosswind',blend*cx,0.,blend*cz,lambda f:(lift(f,0)-lift(f,1))**2)
    a = v*4.9+dev*3.34+.83*np.sin(4.1*dev)+.45*side
    for i,wave in enumerate((np.sin(a),np.cos(a))):
        fx,fz = slope(.152*wave*(.49+.53*v))
        apply('Curl %d'%i,fx,-side*.017*wave*v,fz,
              lambda f:(.81+.22*gust(f-2.))*sin(f*.72+pi*.5*i+side+1.1*sin(.093*f)))
    # At each sample find the depth of the fold that will use up the slack
    # between the two hems. Solve on the bias binding at the trailing edge.
    for j,ids in enumerate(edges):
        tuck = gather*pull[j][grid%(nu+1)]
        shape = np.stack((-.10*tuck,(2*j-1)*side*tuck,-.11*tuck),axis=1)
        seam = xyz[ids]+travel[:,j,None,:]*influence[ids,None]
        def length_at(amount):
            d = np.diff(seam+amount[:,None,None]*shape[ids],axis=1)
            return np.linalg.norm(d,axis=2).sum(axis=1)
        lo = np.zeros(len(travel))
        hi = np.ones(len(travel))
        cut_length = np.max(length_at(lo))+.002
        for _ in range(14):
            mid = .5*(lo+hi)
            short = length_at(mid)<cut_length
            lo,hi = np.where(short,mid,lo),np.where(short,hi,mid)
        mode('Gather %d'%j,*shape.T,dict(zip(FRAME_KEYS,lo)).__getitem__)


def animate(ob, side, kind, pocket=0, fields=None):
    """Store gusts and travelling wrinkles in relative shape keys. A sewn
    edge and its neighbouring patch sample the very same displacement field."""
    ref = ob.shape_key_add(name='Basis')
    keys = ob.data.shape_keys
    keys.name = ob.name + '.cloth'
    xyz = np.empty(3*len(ref.data),dtype=np.float32)
    ref.data.foreach_get('co',xyz)
    xyz = xyz.reshape((-1,3)).astype(float)
    x,y,h = xyz.T
    t = side*y
    dev = t-MID
    def mode(key, dx, dy, dh, fn):
        k = ob.shape_key_add(name=key,from_mix=False)
        k.slider_min, k.slider_max = -1.5,1.5
        co = np.ascontiguousarray(xyz+np.stack(np.broadcast_arrays(dx,dy,dh),axis=1),dtype=np.float32)
        k.data.foreach_set('co',co.ravel())
        for f in FRAME_KEYS:
            k.value = fn(f)
            k.keyframe_insert(data_path='value',frame=f)
    def gust(f):
        if side>0:
            f -= 6.2+1.2*sin(.143*f+2.4)+.8*sin(.056*f)
        return sum(height*bell(f-centre,width) for centre,height,width in GUSTS)
    if kind=='cover':
        q = np.clip((TOP_H-h)/(TOP_H-LOW_H),0.,1.)
        panel = np.sin(pi*q) * np.sin(np.clip(np.abs(dev)/HALF,0.,1.)*pi)
        # Pressure rounds the exposed corner first. The slack of the return
        # follows it aft, inside the web. Fade off the ferrules and welt.
        run = x-(TOP_X+(LOW_X-TOP_X)*q)
        turns = np.clip(6.3*np.minimum(q,1.-q)-.90,0.,1.)
        turns = turns*turns*(3.-2.*turns)
        seam = np.clip((dev-HALF+.36)/.38,0.,1.)*turns
        seam *= np.exp(-((run+.13)/.295)**2)
        ret = np.clip(run/(.44+.84*q),0.,1.)
        cheek = np.sin(pi*ret)*np.sin(q*pi)*np.clip((abs(dev)-1.24)/.16,0.,1.)
        cheek *= np.clip((abs(dev)-HALF)/.042,0.,1.)*turns
        cheek *= np.where(dev<0.,np.clip((x-FAIRING_END-.035)/.31,0.,1.),1.)
        panel *= np.clip(8.*np.minimum(q,1.-q)-.37,0.,1.)
        panel *= np.clip((HALF-np.abs(dev)-.055)/.112,0.,1.)
        panel *= np.clip((np.abs(dev)-.068)/.093,0.,1.)
        mode('Pressure',.068*panel+.030*seam,.069*side*seam,.045*panel+.018*seam,
             lambda f:gust(f+3.3)+.13*sin(f*.29+side)-.21)
        # A broad pressure front takes longer to cross these two cut
        # panels than the little snaps under the lip. It rolls outboard,
        # slackening the lower bias fold after the upper one is taut.
        a = 2.85*q + dev*1.53 + .18*np.sin(6*dev)
        def breath(f):
            return .107*(f-4.*(side+1))+.46*sin(.072*f+side)+.23
        for i,osc in enumerate((np.cos,np.sin)):
            swell = panel*osc(a)
            mode('Swell %d'%i,.041*swell,0.,.045*swell,
                 lambda f:osc(breath(f)))
        # The two bias folds keep their set but lose depth as the cloth
        # draws tight. Project onto the raked lip, including the stencil.
        down = (.79*(x-TOP_X)-.61*(h-TOP_H))/1.90
        for j in (-1.,1.):
            bias = j*dev-HALF+(.087 if j>0. else .064)
            bias += (1.98 if j>0. else 1.78)*down+.039*np.sin(7.*down)
            width = .051+.083*down
            pinch = (np.exp(-(bias/width)**2)-.62*np.exp(-((bias-.13)/.11)**2))
            pinch *= panel*np.exp(-((down-.27)/.24)**2)
            mode('Tension %d'%j,.027*pinch,0.,.035*pinch,
                 lambda f:gust(f+3.9-2.*j)-.29+.32*sin(.163*f+j+side))
            # A longer fold loads the web at the bottom of the splitter.
            # As pressure builds the slack slides sideways out of this
            # fold into the next one. Keep the corner and web pinned.
            runout = 1.-down
            line = j*dev-(.78+.16*j)*runout-.054*np.sin(10*down+j)
            b = (.064+.096*runout)
            line /= np.maximum(b,.055)
            envelope = panel*np.exp(-((down-.68)/.319)**2)
            roll = (np.exp(-(line**2))-.74*np.exp(-((line-1.48)/1.23)**2))*envelope
            mode('Bias roll %d'%j,-.039*roll,0.,-.05*roll,
                 lambda f:.44+.48*sin(.192*f+side+2.*j+.8*sin(.348*f))-.35*gust(f+j))
        # The span goes almost flat under head pressure. A diagonal
        # compression wave travels down to the hem as the pull relaxes.
        a = 13.1*down+6.9*abs(dev)+.92*np.sin(5.*dev+3.2*down)
        weight = (1.-.42*np.exp(-((down-.44)/.12)**2))*panel
        for j,wave in enumerate((np.cos(a),np.sin(a))):
            fold = wave*weight
            mode('Slack %d'%j,.024*fold,0.,.031*fold,
                 lambda f:(.85-.52*gust(f+3.))*cos(.333*f+.86*sin(.21*f+side)-j*pi*.5))
        mode('Back draught',0.,.052*side*np.sign(dev)*cheek,.013*cheek,
             lambda f:gust(f+1.0)+.12*sin(f*.35+side)-.18)
        # A tuck below the upper clew snaps taut, then the slack crosses
        # to the next fold. Both ends stay tied down to the fence.
        hem = turns*np.clip((dev-HALF+.12)/.16,0.,1.)*np.clip(ret*1.5,0.,1.)
        mode('Luff',.025*hem,.062*side*hem,.021*hem,
             lambda f:.5*gust(f+1)+.22+.17*cos(f*.43+side))
        fold = ret-.81+1.12*(q-.173)+.051*np.cos(11*q+side)
        tension = cheek*np.clip((dev-1.3)/.07,0.,1.)
        for j,delta in enumerate((-.073,.102)):
            tuck = tension*np.exp(-((fold-delta)/.094)**2)
            mode('Reef %d'%j,0.,.060*side*tuck,0.,
                 lambda f:.39+.36*sin(.40*f+side-j*2.+.72*cos(.158*f))+.22*gust(f+1.3))
        a = q*6.2+3.4*dev
        b = q*15.1+run*8.8+.62*np.cos(13*q)
        for i, wave in enumerate((np.sin,np.cos)):
            ripple = wave(b)*(.024*cheek*np.sign(dev)+.029*seam)
            mode('Ripple %d'%i,.016*panel*wave(a),side*ripple,.011*panel*wave(a),
                 lambda f:sin(f*.53+side-pi/2*i+.61*cos(f*.131)))
    elif kind=='skirt':
        skirt_motion(xyz,side,fields,gust,mode)
    else:
        # Each auxiliary boot has a short length of free cloth below
        # the scoop. The elasticated top edge remains against the lip.
        edge = np.clip((IN_H+.138-h)/.27,0.,1.)*np.clip((x-IN_X+.22)/.33,0.,1.)
        edge *= np.clip((OUT_X-x)/.59,0.,1.)
        phase = pocket*2.71+side
        mode('Scoop',.037*edge,.007*edge,.059*edge,
             lambda f:.69*gust(f-5.-1.6*cos(phase))+.18*sin(f*.51+phase)+.12*cos(f*.81+side))
        angle = (y-base.INLET_Y[pocket])*4.9+(x-IN_X)*6.6+phase
        for j,osc in enumerate((np.sin,np.cos)):
            roll = edge*osc(angle)
            mode('Cuff %d'%j,.012*roll,0.,.019*roll,
                 lambda f:sin(f*.49+phase-j*pi/2+.36*cos(.217*f+side)))
    keys.animation_data.action.name = ob.name+'.Trade wind'


def ridge(q,w):
    """One sharp wrinkle running into a broad trough on its slack side."""
    return bell(q,w) - .56*bell(q-w*1.31,w*1.27)


def front(side, u, v, lift=0.):
    """Continuous sheet across the two raked lips. u runs outboard, v down.
    Restraints at the middle batten, the two upper and two lower corners.
    """
    d = (u*2-1)*HALF
    throat = abs(d)/HALF
    sag = sin(pi*u)
    arch = sin(v*pi)
    pull = sin(pi*throat)*arch
    # The long keeper is carried slightly off centre between the clews.
    take = .038*arch*sin(5.*v+side)+.013*arch*cos(13.*v)
    centre = bell(d+.011*sin(6*v),.063+.021*sin(pi*v))
    z = lerp(TOP_H+.012,LOW_H-.047,v)
    x = lerp(TOP_X-.037,LOW_X-.04,v)
    # Creases flowing off opposing corners and the slight residual fold
    # left after use. Width dissipates with distance from the attachment.
    bias = .025*side
    fan = (.052*ridge(u-.971+.73*v+bias*(v-.7)+.028*sin(7*v),.012+.023*v)*bell(v,.37)
          +.031*ridge(u-.978+.37*v+.03*sin(2.8*v),.009+.012*v)*bell(v,.51)
          +.061*ridge(u-.021-.64*v+bias*v-.028*sin(6*v),.013+.026*v)*bell(v,.44)
          +.042*ridge(u-.018-.30*v,.011+.019*v)*bell(v,.48)
          +.013*ridge(u-.85+.59*v+.025*cos(5*v),.02)*bell(v,.48))
    from_bottom = (.048*ridge(u-.111-.5*(1.-v),.021+.025*(1-v))
                  +.07*ridge(u-.975+.58*(1.-v),.015+.024*(1.-v))
                  +.022*ridge(u-.91+.26*(1-v),.009+.021*(1-v)))
    # Puckering on the bias, strongest close to the two sewn edges.
    folds = .019*ridge(d+.375*v-.208,.05)*arch
    for sign in (-1,1):
        q = sign*d-.09-.38*v-.037*sin(7*v+sign)
        folds += .044*ridge(q,.048+.047*v)*bell(v-.125,.27)
        q = sign*d-.164-.9*(1-v)+.036*cos(14*v+sign)
        folds += .045*ridge(q,.069+.032*(1-v))*bell(v-.86,.173)
    lower = .041*ridge(v-.89+.043*cos(10*u+side)+.021*cos(20*u),.043)
    flutter = ( .018*sin(17*u+side+3*v)
             +.012*cos(37*u-7*v)+.006*cos(69*u+.63*sin(14*v)) ) * (arch+.73*v**4)
    puff = (.112+.019*sin(4.3*u+side))*pull
    falloff = sat(12*throat)*sat(5*(1-throat))
    # Stiffer where the old marking was brushed into the weave. Diagonal
    # tension folds pick up again as they leave this strip of the cloth.
    marked = bell(d,.62)*bell(v-.41,.133)
    dist = ((fan+from_bottom*v*v+lower+folds)*falloff*sat(v*7)*(1.-.67*marked)
             +flutter*sag+puff+lift+.019*sag-.029*centre*arch)
    # Short compression folds at the inboard return give the silhouette
    # a little body where the apron sky can be seen beyond it.
    dist += (.061+.039*cos(14*v+side)+.022*sin(24*v))*arch*bell(u,.071)
    # Both taped turns are held fast on the metal edge.
    dist = max(-.014+lift,dist)
    roll = (.016*sin(12*v+side)+.013*sin(21*v))*(d/HALF)**8*arch
    edge = .024*d/HALF*arch*arch*(1.+.32*sin(v*30+side))
    if u<.5:
        edge *= .10+.90*inboard_slack(x)
    p = Vector((x-.61*dist-.67*roll,
                side*(MID+d+edge+take*bell(d,.44)),
                z-.79*(dist+roll)-.021*sag*(1-v)))
    # Slump of the over-turned edge between the two clews and the strap.
    # The heavy canvas on the port lip has taken a longer set.
    droop = v**4*abs(sin(tau*u))*(.051-.014*side+.021*sin(17*u+side))
    p.z -= droop
    p.x += droop*.31
    if u>.80:
        # The corner has spare material to get the blanket past the knife
        # edge. Round it over in section, with the selvage gathered up
        # between the two fastened corners. Do not round the pinned ends.
        r = HALF-d
        arc = .168+.036*sin(12*v+side)
        wrap = sat(1.-r/arc)
        slack = arch*(.83+.19*sin(15*v-.5)+.13*cos(23*v+side))
        p.y += side*(.139*bell(r,.204)-.49*arc*wrap*wrap)*slack
        p.x -= .131*(bell(r,.238)-wrap*wrap)*slack
        p.z -= .070*(bell(r,.212)-wrap*wrap)*slack
    return p


def sidewall(side, edge, a, v, lift=0.):
    """Lapped return round a fence. Creases gather into two corner hooks."""
    p = front(side,edge,v)
    k = side*(2*edge-1)
    arch = sin(pi*v)
    w = lerp(.365,1.067,v**1.33)+.096*arch+.049*sin(7*v+.7*side)*arch
    if edge==0.:
        w += .47*(1.-v)**2
    else:
        w += .176+.213*arch+.055*sin(11*v+side)*arch
    # Irregular tension from top clew to bottom corner. Keep the centre
    # of the folds proud of the fence even at the bottom of the cycle.
    phase = .07*side+.055*edge
    pleat = (.029*ridge(a-.83+.78*v+.04*sin(6*v),.078)*bell(v,.71)
             +.032*ridge(a-.87+.29*v+.06*sin(v*5+phase),.042+.051*v)
             +.032*ridge(a-.30-.49*v+.065*cos(4*v),.085)
             +.019*ridge(a-.04-.22*v,.042+.064*v)
             +.038*ridge(v-.91+.49*(1.-a)-phase,.034)
             +.022*ridge(v-.88-.18*(a-.51),.023)
             +.009*sin(17*a+4*v)*sin(15*v+phase))
    if edge:
        pleat += (.036*ridge(a-.11-.81*v+.056*cos(9*v),.095)
                 +.027*ridge(a-.71+.46*v-.16*cos(6*v),.085)
                 +.034*ridge(v-.57-.34*(a-.5),.051))
    drape = sin(pi*a)*(.033*sin(pi*v)+.011+pleat)*sat(.51+5*arch)
    dip = .014*sin(13*a+side)*sin(pi*a)
    p.x += a*w + dip
    p.z += a*(.009-.022*v)+dip-.019*sin(a*pi)*v*v
    slack = (1. if edge else .045+.955*inboard_slack(p.x))
    # Pull the trailing edge down to the fairing between the two hooks.
    under = (p.y*k-base.INLET_RETURN_T)*a if edge else 0.
    p.y += k*(lift+slack*(drape+.009*a*sin(17*v+phase)*arch)-under)
    return p


def tack(part, side, edge, end):
    """Reinforcement tab, brass-bound eye and cropped hook around the lip."""
    sign = side*(2*edge-1)
    def at(a,v,lift):
        return sidewall(side,edge,a,v,lift)
    a = .868
    v = .074+end*.837
    def tab(i,j):
        return at(a+(i-.5)*(.27-.085*end),v+(j-.5)*.12,.013)
    part.sheet(tab,6,7,'Binding',sign<0)
    p = at(a,v,.015)
    axis = Vector((0,sign,0))
    part.tube([p-axis*.009,p+axis*.008,p+axis*.012],(.048,.051,.041),'Eyelet',14)
    part.tube([p+axis*.011,p+axis*.013],.027,'Pitch',11)
    # Short bent hook closing around the return, anchored in the shadow.
    foot = at(1.,v,0.)
    foot.x += .048
    r = Vector((.019,0,.019*(end*2-1)))
    path = span([p-axis*.029,p+axis*.03,p+r+axis*.045,
                 foot-r+axis*.014,foot,foot-axis*.03],3)
    part.tube(path,.011,'steel')
    part.tube([foot,foot-axis*.025],.028,'Galvanized',10)
    # Short double turns mouse the hooks shut. Only the two exposed clews
    # have a few inches of cord after the hitch. No free safety streamers.
    z = Vector((0.,0.,.017))
    mid = p.lerp(foot,.55)+axis*.055
    for j in (-1.,1.):
        line = [p+z*j*.55, p+axis*.036+z*j, mid+z*(j-.18),
                foot+axis*.021+z*j,foot+axis*.005+z*.75*j]
        if j<0 and edge and end==(side<0):
            line += [foot+axis*.031-z*.82,foot+axis*.054-z*1.6+Vector((.055,0.,0.)),
                     foot+axis*.04-z*3.7+Vector((.192,0.,0.))]
        part.tube(span(line,3),.0044,'Lash',5)


def fastening(part, side, edge):
    sign = side*(2*edge-1)
    def strip(a,v):
        w = (.094 if edge else .073)/lerp(.42,1.,v)
        mid = .868-.147*sin(v*pi)+.041*sin(v*8.)
        mid += .017*cos(v*16+side)
        return sidewall(side,edge,mid+(a-.5)*w,v,.009+.006*sin(pi*a))
    part.sheet(strip,5,68,'Web',sign<0)
    for a in TACKS:
        part.rail(lambda v:strip(a,v),68,.0035,'Binding',5)
    for end in TACKS:
        tack(part,side,edge,end)
    def keep(a,v):
        return strip(a,.586+.038*v)+Vector((0,sign*.007,0))
    part.sheet(keep,5,4,'Binding',sign<0)
    for v in TACKS:
        part.rail(lambda a:keep(a,v),6,.009,'Galvanized')


def repair(part,side):
    """Oversewn corner patch. Use the actual grid of both panels for the
    backing, lifting the new canvas by the thickness of the folded seam.
    One old reinforcement has bleached where the cover folds for storage."""
    nu,nv = LIP_STEPS
    count,start,stop = (24,48,73) if side<0 else (19,9,29)
    depth = 14 if side<0 else 10
    material = 'Darning' if side<0 else 'Bleached'
    def backing(i,j):
        return (front(side,1.+i/nu,j/nv) if i<=0 else
                sidewall(side,1.,i/RETURN_STEPS[0],j/nv))
    grid = np.array([[backing(i,j) for i in range(-count,depth+1)]
                     for j in range(start,stop+1)])
    du = np.gradient(grid,axis=1)
    dv = np.gradient(grid,axis=0)
    normals = np.cross(du,dv)
    normals *= side/np.maximum(np.linalg.norm(normals,axis=-1,keepdims=True),1e-8)
    j,i = np.indices(grid.shape[:2])
    hem = np.minimum.reduce((i,j,count+depth-i,stop-start-j))
    thickness = .006+.003*np.cos(.64*i+.31*j)*np.sin(.43*j)
    thickness += .005*np.exp(-(hem-1.)**2)
    thickness += .012*np.exp(-((i-3.)/2.8)**2-(j/2.7)**2)
    patch = grid+normals*thickness[:,:,None]
    rows,cols = patch.shape[:2]
    part.sheet(lambda u,v:patch[round(v*(rows-1)),round(u*(cols-1))],
               cols-1,rows-1,material,side<0)
    for seam in (patch[0],patch[-1],patch[:,0],patch[:,-1]):
        part.tube(seam,.007,'Binding',5)
    # A line of old ochre thread inside the darker repair.
    if side<0:
        for seam in (patch[1,1:-1],patch[-2,1:-1],patch[1:-1,1]):
            part.tube(seam,.0031,'Lash',4)


def warning(part,side):
    """Small narrow hand-cut stencil. Follow the drape across both mouths."""
    glyph = {
        'A':[(0,7,2,0),(2,0,4,7),(1.1,4.6,2.9,4.6)],
        'V':[(0,0,2,7),(2,7,4,0)],
        'N':[(0,7,0,0),(0,0,4,7),(4,7,4,0)],
        'T':[(0,0,4,0),(2,.1,2,7)],
        'I':[(2,0,2,7)],
        'E':[(4,0,0,0),(0,0,0,7),(0,7,4,7),(0,3.5,3.5,3.5)],
        'R':[(0,0,0,7),(0,0,3.1,0),(3.1,0,4,1),(4,1,4,2.2),
             (4,2.2,3.,3.4),(3.,3.4,1.,3.4),(1.5,3.45,4,7)],
        'O':[(0,1,1,0),(1,0,1.55,0),(2.45,0,3,0),(3,0,4,1),
             (4,1,4,6),(4,6,3,7),(3,7,2.45,7),(1.55,7,1,7),(1,7,0,6),(0,6,0,1)],
        'L':[(0,0,0,7),(0,7,4,7)],
    }
    for line,s in enumerate(('A RETIRER','AVANT VOL')):
        size = (.0177,.0136)[line]
        for i,letter in enumerate(s):
            for j,(x0,y0,x1,y1) in enumerate(glyph.get(letter,())):
                mag = hypot(x1-x0,y1-y0)
                dx,dy = (x1-x0)/mag,(y1-y0)/mag
                def at(a,b):
                    width = 1.22+.106*sin(i*5.9+j*3.2+side)
                    x = (i-(len(s)-1)/2)*6.85 - 5.425 + lerp(x0,x1,a) - width*(b-.5)*dy
                    x += 2.35 if i>=5 else -2.35
                    y = lerp(y0,y1,a) + width*(b-.5)*dx
                    return front(side,.5-side*x*size/(2*HALF),.375+.078*line+(.87*y+.012*x)*size/1.9,.006+j*.0001)
                part.sheet(at,max(1,int(mag)),1,'Stencil',True)


def centre_clasp(body,side):
    """A keeper on the centre web. Seat the web around the lower lip
    so it can take the load when both halves of the canvas fill together."""
    half = .0116
    root = front(side,.5,.904)
    n = Vector((-.61,0.,-.793)).normalized()
    z = Vector((.793,0.,-.61)).normalized()
    y = Vector((0.,1.,0.))
    def at(u,v,w):
        return root+u*y+v*z+w*n
    # Bent bar keeper with smooth bearing edges.
    path = [(-.035,-.042),(-.049,-.039),(-.054,-.024),(-.054,.027),
            (-.045,.043),(-.022,.044),(.027,.044),(.047,.042),(.053,.029),
            (.053,-.026),(.047,-.041),(.033,-.042),(-.037,-.042)]
    body.tube([at(a,b,.022) for a,b in path],.009,'Galvanized')
    body.tube([at(-.056,0.,.024),at(.056,0.,.024)],.009,'steel')
    def keeper(u,v):
        a = (2.*u-1.)*.035
        b = lerp(-.123,.075,v)
        return at(a,b,.013+.023*bell(b,.027)+.0025*cos(u*pi))
    body.sheet(keeper,4,16,'Web',True)
    def end(u,v):
        x = .5+half*(2.*u-1.)
        return front(side,x,lerp(.942,1.,v),.012+.009*sin(v*pi))
    body.sheet(end,4,10,'Binding',side<0)
    body.rail(lambda a:keeper(a,.11),6,.005,'Binding')
    def under(u,v):
        q = end(u,1.)
        return q.lerp(Vector((LOW_X+.086,q.y,LOW_H-.009)),v)+n*(.018*sin(pi*v))
    body.sheet(under,4,9,'Web',side<0)


def panel(ctx,side,tag):
    body = Piece()
    # The doubled facing continues a hand's breadth around the outer lip.
    def canvas(u,v):
        return 'Facing' if (1.-u)*2.*HALF<FACING_W else 'Blank'
    body.sheet(lambda u,v: front(side,u,v),*LIP_STEPS,canvas,side<0)
    # Draw the middle down on the hard splitter, with the free hem
    # rolling over the back of the jaw and the top staying below the slot.
    body.sheet(lambda a,v:front(side,.488+a*.024,v,.0035),4,76,'Binding',side<0)
    for k in TACKS:
        body.rail(lambda v:front(side,.488+k*.024,v,.004),72,.0046,'Web',5)
        body.rail(lambda u:front(side,u,k),LIP_STEPS[0],.014 if k else .009,'Binding')
        # A short tucked facing seats on the steel. The lower turn is
        # inside the skirt. The upper one stops short of the diverter.
        def facing(u,a):
            p = front(side,u,k)
            end = (Vector((LOW_X+.069,p.y,LOW_H-.002)) if k else
                   Vector((TOP_X+.026,p.y,TOP_H+.009)))
            return p.lerp(end,a)
        body.sheet(facing,LIP_STEPS[0],4,'Binding',k==(side<0))
    for edge in TACKS:
        def at(a,v):
            return sidewall(side,edge,a,v)
        body.sheet(at,*RETURN_STEPS,'Return',side*(2*edge-1)<0)
        for a in TACKS:
            body.rail(lambda v:at(a,v),RETURN_STEPS[1],.012,'Binding')
        for v in TACKS:
            body.rail(lambda a:at(a,v),RETURN_STEPS[0],.01,'Binding')
        if edge:
            repair(body,side)
        fastening(body,side,edge)
    centre_clasp(body,side)
    warning(body,side)
    animate(body.emit(tag+'.Blank',ctx),side,'cover')


def tail(side,u,v):
    """Skirt streams aft from the lower lip. Shallow asymmetric gathering
    by both throats, pressed along the centre and fuller on the port side."""
    start = front(side,u,1.)
    d = u*2.-1.
    depth = (.353+.044*(side<0)+.031*d-.041*bell(d,.176)
             +.054*bell(d+.73,.221)+.040*sin(6*d+side))
    length = .492+.068*d+.044*sin(11*u+side)+.037*cos(9*u)
    run = v*length-.054*v*sin(v*pi)+.021*v*sin(5*v+22*u+side)
    dart = (.061*ridge(d-.145+.23*(1.-v),.23)
            -.038*ridge(d+.743-.28*v,.174)+.019*cos(21*u+1.6*sin(4*u+side)+.6*v)
            +.072*ridge(d-.872+.095*v,.123)+.028*cos(7*u+v*6+side))
    fall = depth*v*(1.49-.49*v)+dart*v*.79
    # The bias tape shortens on the panel beside the repair and cups the
    # loose edge back towards the casing. Preserve the two long corners.
    cup = (.092 if side<0 else .046)*bell(d-.45,.363)*v*v
    fall -= cup
    run += cup*.54
    return start+Vector((run, (.018*sin(14*u+v*3)+side*.027*d)*v,-fall))


def skirt(ctx,side,tag):
    part = Piece()
    fields = []
    edges = []
    nu,nv = SKIRT_STEPS
    # Deform seams using the vertex motion of the cloth they bind.
    def idx(u,v):
        return int(v)*(nu+1)+int(u)
    at = lambda a,b:tail(side,a,b)
    part.sheet(at,nu,nv,'Blank',side<0)
    fields.extend((idx(u,v),1.,0.) for v in range(nv+1) for u in range(nu+1))
    part.rail(lambda u:at(u,1.),nu,.013,'Binding')
    fields.extend((idx(u,nv),1.,0.) for u in range(nu+1) for _ in range(7))
    for u in (0.,.5,1.):
        part.rail(lambda v:at(u,v),nv,.012,'Binding')
        fields.extend((idx(u*nu,v),1.,0.) for v in range(nv+1) for _ in range(7))
    # Folded side gores transmit strain to the clews. The top seam stays
    # on the side panel throughout, including during a full upward kick.
    for u in TACKS:
        k = side*(2*u-1)
        def tuck(v,g):
            phase = g+.16*(1.-v)-.045*sin(8*v+side)
            return v*sin(pi*g)*(.044+.139*cos(8.85*(phase-.43))+.019*sin(17.*phase))
        def gore(v,g):
            loose = at(u,v)
            held = sidewall(side,u,v*.955,1.)
            p = held.lerp(loose,g)
            warp = .067*sin(pi*g)*sin(pi*v*.64)
            p.y += k*(warp*(.82+.55*sin(7*v-4*g)+.23*cos(17*v+3*g))+.29*tuck(v,g))
            p.x -= .021*sin(g*pi)*v
            return p
        ng = GORE_STEPS
        edges.append(len(part.v)+nv+np.arange(ng+1)*(nv+1))
        part.sheet(lambda v,g:gore(max(.006,v),g),nv,ng,'Pocket',k<0)
        fields.extend((idx(u*nu,v),g/ng,tuck(v/nv,g/ng)) for g in range(ng+1) for v in range(nv+1))
        part.rail(lambda g:gore(1.,g),ng,.011,'Binding')
        fields.extend((idx(u*nu,nv),g/ng,tuck(1.,g/ng)) for g in range(ng+1) for _ in range(7))
    animate(part.emit(tag+'.Skirt',ctx),side,'skirt',fields=(fields,edges))


def pocket(ctx,y,i):
    """Separate short boot over each hinged auxiliary door. Elastic hems
    return into the dark recess, front and aft seams folded over the ends."""
    side = 1 if y>0 else -1
    part = Piece()
    phase = i*1.617
    nu,nv = AUX_STEPS
    nh = 13
    def round_end(u,v):
        # Turn the cloth round both edges of the door, sharing a 45°
        # tangent where the side gusset and the front meet.
        return Vector((.036*(1.-2.*v)*sat(1.-15.*min(u,1.-u))**2,
                       .036*(1.-2.*u)*sat(1.-15.*min(v,1.-v))**2,0.))
    def hood(u,v):
        d = u*2.-1.
        end = sin(v*pi)
        gravity = .065+.021*cos(9*d+v*3+phase)+.029*ridge(u-.82+.47*v,.069)
        wrinkle = (.008*cos(19*u+phase)+.006*cos(31*u-1.3*v))*(1.-v)
        # Different gathers under the four door hinges. A long fold holds
        # the weight at the bottom, with a tighter tuck at each corner.
        # The covers have boxed seams with a little give between
        # them. The lower folds are squarer than the loose forward skirt.
        hang = AUX_LAPS[i]*(1.-v)**1.53*(1.-.48*d**10)
        hang *= 1.+.252*d*cos(phase+.95)
        hang += (.017*sin(4.*u+phase)+.012*cos(8.*u-4.*v+phase))*(1.-v)
        hang += .016*ridge(v-.21+.048*cos(5.*u+phase),.057)
        return round_end(u,v)+Vector((lerp(IN_X-.046,OUT_X+.034,v)-.021*(1.-d*d)*(1.-v),
                y+d*(.598+.018*end),
                lerp(IN_H-.079,OUT_H-.043,v)-gravity*(1.-.68*d*d)*end+wrinkle-hang))
    def seat(v):
        # 37.255 .. 39.55 in shared._wing_pod, then the rounded aft sleeve.
        x = lerp(IN_X-.083,OUT_X+.046,v)
        z = base.AXIS_H-2.300+.030*(x-37.255)/2.295
        blend = sat((x-39.31)/.16)
        return x,lerp(z,base.AXIS_H-2.307,blend)-.006
    def wrap(u,v,b):
        """b=0 on the cloth below the scoop. b=1 under the metal lip."""
        p = hood(u,v)
        sign = 2*u-1.
        x,h = seat(v)
        crest = sin(pi*b)
        q = p.lerp(Vector((x,y+sign*.624,h))+round_end(u,v),b)
        wrinkles = (.029*ridge(v-.071-.18*b,.061)
                   +.022*ridge(v-.31+.141*b,.067)+.011*sin(v*19+3*b+phase))
        q.y += sign*crest*(.022+wrinkles+.019*ridge(v-.48+.32*b,.085))
        q.x += (2*v-1)*crest*(.046-.055*b+.053*ridge(u-.206-.33*b,.067)
                              +.028*ridge(u-.951+.083*b,.056))
        q.x -= .051*bell(b-.135,.099)*cos(4*u+phase)*(1.-v)*crest
        # Short, opposing pleats under the two boxed corners. Keep
        # the front and side seams registered everywhere they meet.
        pleat = .043*ridge(u-.064-.43*b-.019*sin(phase),.051+.047*b)
        pleat += .048*ridge(1.-u-.09-.33*b+.037*sin(phase),.083)
        q.x -= (pleat+.025*ridge(b-.26-.12*cos(6*u+phase),.083))*(1.-v)*crest
        q.z += .022*crest*ridge(v-.34-.063*sign,.138)*(1.-v)
        return q
    part.sheet(hood,nu,nv,'Pocket')
    for v in TACKS:
        part.sheet(lambda u,b:wrap(u,v,b),nu,nh,'Cuff',v==0.)
        part.rail(lambda u:hood(u,v),nu,.014,'Binding')
        part.rail(lambda u:wrap(u,v,1.),nu,.011,'Binding')
    # Heavy return, pulled tight round each opening, turning up at the
    # corners. This little ridge is often all that clears the flying skirt.
    def edging(u,b):
        p = wrap(u,0.,.012+.154*b)
        p.x -= .004+.014*sin(pi*b)
        return p
    part.sheet(edging,nu,4,'Turn',True)
    part.rail(lambda u:edging(u,1.),nu,.008,'Binding',5)
    for u in TACKS:
        part.sheet(lambda v,b:wrap(u,v,b),nv,nh,'Pocket',u==1.)
        part.rail(lambda v:hood(u,v),nv,.014,'Binding')
        part.rail(lambda v:wrap(u,v,1.),nv,.011,'Binding')
        def side_fold(a,b):
            v = .126+.046*a-.057*b+.05*sin(pi*b)
            return wrap(u,v,b)+Vector((0.,(2*u-1)*.0035,-.004*(1-b)**4))
        part.sheet(side_fold,4,nh,'Binding',u==1.)
        for v in TACKS:
            part.rail(lambda b:wrap(u,v,b),nh,.011,'Web')
    # Seamed bias strip over the lower fold, with a shallow trough alongside it.
    def turn(a,v):
        p = hood(a,.126+.046*v)
        p.z -= .005+.003*sin(v*pi)
        return p
    part.sheet(turn,nu,3,'Binding')
    animate(part.emit('Scoop.%02d'%i,ctx),side,'pocket',i)


def span(path,steps=4):
    """Interpolating spline for a rope or a bent length of stock."""
    nodes = [Vector(p) for p in path]
    pts = []
    for i in range(len(nodes)-1):
        a,b,c,d = (nodes[max(0,min(len(nodes)-1,j))] for j in range(i-1,i+3))
        for j in range(steps):
            t = j/steps
            pts.append(b + (c-b)*(t*t*(3-2*t)) + .5*t*(1-t)*((1-t)*(c-a)-t*(d-b)))
    return pts+[nodes[-1]]


def backing_plate(part,point,bend):
    """A single piece of punched strap spread across the bruised end grain."""
    # The local x coordinate points forward at the port leading chock.
    ring = [(-.080,-.026),(-.066,-.04),(.055,bend-.038),(.076,bend-.026),
            (.076,bend+.023),(.060,bend+.04),(-.067,.036),(-.08,.027)]
    n = len(part.v)
    for r,t in ((1.,-.003),(1.,.005),(.94,.009)):
        for x,h in ring:
            part.v.append(point(r*x,t,r*h))
    part.face(tuple(range(n+16,n+24)),'Repair plate',False,True)
    for a in range(16):
        b = a-a%8+(a+1)%8
        part.face((n+a,n+b,n+b+8,n+a+8),'steel' if a<8 else 'alloy',flip=True)


def pull(part, at, pt, i, rng):
    """Bent rod and its ferrules. The first part of the rope wraps the rod,
    passes through the seizing and flattens onto the slab under its own weight.
    The outboard ends are clear of the tyres and of the incoming ground line.
    """
    x,t,h = pt
    def point(a,b,c):
        return at(x+a,t+b,h+c)
    bend = -.036 if i==BENT_STAPLE else .0
    if i==BENT_STAPLE:
        backing_plate(part,point,bend)
    anchors = [(-.044,-.014,0),(-.044,.027,0),(-.037,.044,.002),
               (-.025,.049,.002),(.025,.049+bend*.46,bend),(.041,.033,bend),(.041,-.012,bend)]
    part.tube(span([point(*p) for p in anchors],3),.013 if i==BENT_STAPLE else .0105,'Galvanized')
    for a,z in ((-.044,0.),(.041,bend)):
        offset = .009 if i==BENT_STAPLE else 0.
        part.tube([point(a,-.004,z),point(a,.004+offset,z),point(a,.007+offset,z)],
                  (.028,.028,.022),'steel',9)
        part.tube([point(a,.006+offset,z),point(a,.013+offset,z)],.017,'Galvanized',6,False)
    reach = .614 if i==LONG_CORD else rng.uniform(.258,.358)
    sweep = PULL_SWEEP[i]
    yrest = .125+.2*h
    d = lerp(yrest,reach,.36)
    width = .045+rng.uniform(-.009,.013)
    radius = .0124 if i<2 else .016
    floor = radius-.0014-h
    # Coplanar on the dry slab beyond yrest. Vary which way the bight falls.
    pts = [(-.008,.064,-.037),(-.012,.032,-.02),(-.014,.028,.006),
           (-.015,.046,.021),(-.014,.066,.007),(-.012,.084,-.034),
           (-.015,.105,-h*.652),(-.027,yrest,floor),
           (-.053+.37*sweep,d,floor),(sweep-width,reach-.044,floor),
           (sweep-.021,reach-.006,floor),(sweep+.012,reach+.004,floor),
           (sweep+width,reach-.026,floor),(.062+.44*sweep,d+.005,floor),
           (.031,yrest+.011,floor),(.018,.109,-h*.68),(.014,.082,-.037),
           (.013,.067,-.001),(.014,.05,.019),(.013,.029,.003),
           (.01,.033,-.02),(.01,.064,-.044)]
    if i==0:
        # A compressed turn pressed across the return line. At the nose
        # both loops lie clear of the supply hose and the tyre shoulder.
        pts[8:15] = [(-.072,.202,floor),(-.134,.269,floor+.011),
                     (-.119,.312,floor+.029),(-.072,.337,floor+.023),
                     (-.039,.297,floor),(-.041,.228,floor),(.002,.151,floor+.008)]
    if i==1:
        # The second bight still holds a little of its coil.
        pts[8:15] = [(-.03,.209,floor),(.008,.301,floor+.005),
                     (.066,.334,floor+.029),(.109,.317,floor+.061),
                     (.151,.266,floor+.026),(.126,.207,floor),(.068,.159,floor)]
    if i==BENT_STAPLE:
        # Trapped sideways after the wedge was kicked home. The bite in
        # the line is alongside the foot, out of the tyre footprint.
        pts[6:16] = [(-.036,.12,-h*.55),(-.094,.145,floor+.036),
                     (-.125,.192,floor),(-.147,.334,floor+.044),(-.106,.397,floor+.019),
                     (-.045,.402,floor),(.016,.357,floor),(.023,.247,floor),
                     (.026,.166,floor),(.043,.121,-h*.74)]
    pts = [Vector((a,b,c+bend*.5*sat(.5+a*17.)*sat(2.-b*16.))) for a,b,c in pts]
    points = span(pts,4)
    cord = [point(p.x,p.y,max(floor,p.z)) for p in points]
    # The longer replacement line still has its tarred wrapping. A shallow
    # kink in the return describes its weight without lifting the whole rope.
    if i==LONG_CORD:
        for j in range(48,62):
            cord[j].z += .075*bell(j-53.4,2.78)
        part.tube(cord[50:56],(.016,.023,.023,.023,.023,.016),'Fray',8)
    part.tube(cord,radius,'Twist',8)
    # Two binding turns, two worn ends shedding their core.
    def turn(v):
        a = -tau*2.28*v+.34
        return point(.027*cos(a),.075+.019*sin(a)+.024*v,-.041+.009*sin(a)-.019*v)
    part.rail(turn,34,.0066,'Fray' if i in (1,2,3) else 'Twist',6)
    if i in SPLIT_ENDS:
        for j in range(6):
            q = j/5.
            fray = point(.019*q+.012,.072,-.037)
            # Two unravelled bundles. The cut yarn lies back against the
            # binding on one side. The other three strands reach the floor.
            branch = -1. if j<3 else 1.
            tip = point(branch*.066+rng.uniform(-.018,.019),.173+rng.uniform(-.023,.035),
                        max(floor-.009,(-.045 if j<3 else -.113)+rng.uniform(-.019,.006)))
            mid = fray.lerp(tip,.52)+Vector((.014*cos(tau*q),.01*sin(tau*q),.016))
            part.tube(span([fray,mid,tip],2),(.005,.005,.0045,.0034,.0016),'Fray',5)


def wedge(ctx, axle, pos, group, i):
    """The inclined face is tangent to the loaded tyre on each side.
    pos=-1 fore chock, +1 aft. One timber spans both tyres on this axle.
    In the x,z section the tangent has equation x - slope*z = toe.
    """
    rng = random.Random(SEED+71*i)
    nose = group=='N'
    tag = 'Nose paint' if nose else 'Main paint'
    r = base.NOSE_R if nose else base.MAIN_R
    slope = .86 if nose else .89
    height = CHOCK_HEIGHTS[i]
    sign = 1 if group=='S' else -1
    x0, y, h0 = axle[0]
    y0 = (y+axle[1][1])*.5+rng.uniform(-.026,.026)
    if nose:
        y0 -= .031 if pos<0 else .017
    toe = r*sqrt(1.+slope**2)-h0*slope-.0012
    back = toe+height*slope+(.145 if nose else .176)
    # The seating face stays tangent along both footprints. The saw cut on
    # the free side runs off true, and one outside corner has been dressed.
    taper = (.019,-.023,.041,.034,-.037,.026)[i]
    half = CHOCK_HALVES[i]
    def at(x,y,h):
        return Vector((x0+pos*x,y0+sign*y,h))
    part = Piece()
    # Long edge roundover, broken in short sections, and heavier bruising
    # on one corner where they have been thrown on the van.
    sections = CHOCK_STEPS[0 if nose else 1]
    levels = (-.0016,.001,.004,.011,.024,.21*height,.35*height,.48*height,.62*height,
              .73*height,.80*height,height-.029,height-.018,height-.011,height-.004,height)
    n = len(levels)
    ends = [0.,.004,.012,.022]
    ys = [-half+q for q in ends]
    ys += [lerp(-half+.022,half-.022,k/sections) for k in range(1,sections)]
    ys += [half-q for q in reversed(ends)]
    data = []
    def profile(a,z,s):
        yy = ys[a]
        u = .5+.5*yy/half
        end = min(a,len(ys)-1-a)
        bevel = (.026,.012,.003,.0)[min(3,end)]
        upper = bell(1-u,.037)
        chip = 0.
        if i in BROKEN_EDGES:
            chip = .042*bell(u-(.69+.047*i),.061)
            chip += .034*bell(u-(.165+.099*i),.045)+.047*upper
            if i==BENT_STAPLE:
                chip += .046*bell(u-.287,.073)
            chip *= .87+.18*sin(72*u+i)+.12*cos(99*u-2*i)
            if nose:
                chip *= .72
        h = levels[z]
        height01 = sat(h/height)
        # End grain softens independently of the long edges.
        crest = bell(height01-1.,.136 if nose else .147)
        sole = bell(height01,.089)
        # At a three-way corner roll one radius into the other to retain
        # solid end grain even where the back has been cut short.
        setback = hypot((.019 if nose else .022)*crest**2+.016*sole**3,bevel)
        if s:
            xx = back+taper*(2.*u-1.)*(1.-.34*crest)-.19*h-setback-chip*crest*.42
            xx += .00095*sin(46*u+4*height01+i)
        else:
            xx = toe+slope*h+setback+chip*sole*.43
        # Keep the bearing ramp intact: cuts recede into the heel.
        loss = chip*crest**.29*(.42+.22*s)
        hh = h+bevel*.62*(sole-crest)-loss+.002*sole*upper
        if not s:
            xx -= .87*slope*loss
        if h>.7*height:
            hh += .0011*crest*cos(25*u+i)
        pt = at(xx,yy,hh)
        # Position along the alternating bars of old paint. Slightly
        # different masking angles on face and end.
        if nose:
            phase = (4.61+.16*i)*height01+.065*sin(8*u+i)+.22*(u-.53)-.045
        else:
            lean = (.71,-.53,-.33,.27)[i-2]
            pitch = (6.33,6.72,8.41,8.26)[i-2]
            phase = (pitch*u+lean*height01+.61+.16*(i%3)+.099*sin(12*u+i)
                     +.056*cos(22*u-1.38*i)+.035*sin(6*height01+2*i))
        across = (.64,.47,.31,.16)[min(end,3)]
        damaged = sat(.74*max(sole,crest)+across+.58*chip/.043*bell(height01-1.,.43)-.12+.114*cos(u*16+i))
        # Abrasion at slab level continues across the paint. The heaviest
        # transfer is by the end grain, where the wood drags as it turns.
        line = .016+.006*sin(u*12+i)+.003*cos(u*27-i)
        scuff = .84*bell(h-line*.43,.039 if nose else .056)
        scuff += (.076,.12,.069,.103,.18,.09)[i]
        scuff += .28*bell(u-(.17+.112*i),.235)*bell(height01-.14,.22)
        if s and i in BROKEN_EDGES:
            # The striking face takes a heel when the wedge goes under
            # load. Leave an irregular thumb of timber on the top edge.
            bruise = bell(u-.19-.139*i+.063*(1-height01),.116)*bell(height01-.76,.28)
            damaged = sat(damaged+.67*bruise)
            scuff += .52*bruise
        if s and i in MUD_ON_FACE:
            # Previous sets, backed over and flipped. A crescent is left
            # on the outward face by the edge of an older, narrower tyre.
            q = u-(.75 if nose else (.68 if i==2 else .29))+.115*(height01-.77)
            smut = bell(q,.114)*bell(height01-.39-.09*cos(28*u),.27)
            scuff += (.81 if nose else 1.04)*smut
            damaged += smut*.27
        if (not s) and i in MUD_ON_FACE:
            tread = min(abs(pt.y-j[1]) for j in axle)
            scuff += .83*bell(tread,.079 if nose else .12)*bell(height01-.638,.33)
        if end==0 and a:
            scuff += (.46 if nose else .74)*bell(height01-PULL_HEIGHTS[i],.22)
        # Brush stops on the sawn ends. A strip of paint rubbed through
        # by a boot wraps back over the heel, below the staple.
        if end<3:
            knocked = (1.,.71,.39)[end]
            damaged = max(damaged,knocked*(.86+.12*sin(9*height01+2*i)))
            scuff += knocked*(.21+.31*bell(height01-.27,.26))
        if nose and s:
            worn = bell(u-.82+.11*(height01-.3),.084)*bell(height01-.49,.35)
            scuff += .51*worn
            damaged += .31*worn
        if nose:
            damaged *= .97
        data.append((phase,damaged,scuff))
        return pt
    for a in range(len(ys)):
        for z in range(n):
            for s in range(2):
                part.v.append(profile(a,z,s))
    def k(a,z,s):
        return (a*n+z)*2+s
    for a in range(len(ys)-1):
        for z in range(n-1):
            for s in range(2):
                part.face((k(a,z,s),k(a+1,z,s),k(a+1,z+1,s),k(a,z+1,s)),tag,
                          True,(pos*sign>0)!=(s==1))
        for z in (0,n-1):
            part.face((k(a,z,0),k(a,z,1),k(a+1,z,1),k(a+1,z,0)),tag,
                      True,(pos*sign>0)!=(z>0))
    for a in (0,len(ys)-1):
        for z in range(n-1):
            part.face((k(a,z,0),k(a,z+1,0),k(a,z+1,1),k(a,z,1)),tag,
                      True,(pos*sign>0)!=(a>0))
    staple_h = height*PULL_HEIGHTS[i]
    pull(part,at,((toe+back+taper+.7*staple_h)*.5,half,staple_h),i,rng)
    ob = part.emit(group+('.Fore' if pos<0 else '.Aft'),ctx)
    colors = np.zeros((len(part.v),3),dtype=np.float32)
    colors[:len(data),:] = data
    attr = ob.data.attributes.new(name('Timber'),'FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',colors.ravel())


def chocks(ctx):
    for j,group in enumerate(BOGIES):
        tyres = base.NOSE_WHEELS if j==0 else [
            p for p in base.MAINS if (p[1]<0)==(j==1)]
        for k,sign in enumerate(SIDES):
            s0 = (max if k else min)(p[0] for p in tyres)
            axle = [p for p in tyres if p[0]==s0]
            wedge(ctx,axle,sign,group,2*j+k)


def steering(ctx):
    """Two hard returns down the forward face, flexible at the bottom
    to clear the sliding piston. Approach the swivel from ahead, keeping
    the port side above it free around base.PLUG for the ground crew.
    """
    part = Piece()
    def at(x,y,h):
        return Vector((base.NOSE_X+x,y,h))
    h0, h1, h2 = CLIP_H
    pivot = base.AXIS_H-.9363-2.61
    def line(s, points, r, tag, seg=10):
        part.tube([at(x,s*y,h) for x,y,h in points],r,tag,seg,seg!=6)
    for s in SIDES:
        # A rigid tube and its union, then a short oil-resistant hose
        # with the protective boot bent back into the steering head.
        rot = .032 if s<0 else -.014
        y = .032
        feed = [(-.048,.127,h2+.311),(-.126,.070,h2+.241),
                (-.135,y,h2+.193),(-.135,y,h2),
                (-.129,y,base.PLUG[2]+.018),(-.148,y,pivot+.167),
                (-.145,.051,pivot+.116),(-.105,.125,pivot+.065),
                (-.069,.173,pivot+.053),(-.036,.173,pivot+.025)]
        part.tube(span([at(x,s*t,z) for x,t,z in feed],4),.0095,'steel',8)
        line(s,[(-.085,.157,pivot+.061),(-.047,.178,pivot+.038)],.018,'alloy',6)
        line(s,[(-.085,.172,pivot),(-.11,.172,pivot)],.022,'steel',6)
        line(s,[(-.11,.172,pivot),(-.116,.172,pivot)],.017,'chrome')
        hose = [(-.087,.172,pivot),(-.13,.172,pivot-.01),
                (-.154,.120,pivot-.041),(-.156,.059,h1+.035),
                (-.15,.032,h1),(-.162+rot,.038,h1-.083),
                (-.147+rot,.041,h0+.065),(-.135,.032,h0),
                (-.131,.040,h0-.043),(-.089,.094,h0-.098),(-.045,.081,h0-.105)]
        part.tube(span([at(x,s*t,z) for x,t,z in hose]),.012,'rubber',9)
        line(s,[(-.106,.077,h0-.082),(-.067,.088,h0-.102)],.019,'alloy',6)
        line(s,[(-.082,.086,h0-.094),(-.044,.082,h0-.106)],.016,'steel')
    # Narrow polished edges and oxidised fasteners. The clips clear the
    # chrome portion of the oleo and sit on the three larger diameters.
    for h,r,d in zip(CLIP_H,(.109,.123,.100),(.135,.15,.135)):
        def band(low,high,r0,material):
            part.tube([at(0,0,h+low),at(0,0,h+high)],r0,material,28)
        band(-.019,.019,r-.002,'gasket')
        band(-.013,.014,r,'steel')
        band(.008,.014,r+.001,'chrome')
        part.tube([at(-r+.011,0,h),at(-d-.001,0,h)],.021,'steel',10)
        part.tube([at(-d,-.048,h),at(-d,.048,h)],.019,'alloy',12)
        for s in SIDES:
            line(s,[(-d,.043,h),(-d,.056,h)],.014,'steel',6)
            line(s,[(-d,.032,h-.016),(-d,.032,h+.016)],.015,'gasket')
        part.tube([at(-d-.014,0,h),at(-d-.025,0,h)],.012,'Galvanized',6,False)
    part.emit('Steering',ctx)


def build():
    """Install the GEAR collection at the apron datum."""
    coll, root = base.package('GEAR')
    ctx = (coll,root,palette())
    for side,tag in zip(SIDES,('P','S')):
        panel(ctx,side,tag)
        skirt(ctx,side,tag)
    for i,y in enumerate(base.INLET_Y):
        pocket(ctx,y,i)
    chocks(ctx)
    steering(ctx)
