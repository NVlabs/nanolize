"""001, right Mach indicator. The glass is the datum.

All shop dimensions are in mm. Origin at the centre of the cover, XY in the
panel, +Z to the crew. Meshes baked in metres. Only the hand (pointer) and
hundredths drum turn. Each has its own action for base.setup_shot.

Surface controls
- GLOSS sets the one true reflection. Keep the centre of optic() flat.
- WIPE_STRENGTH=0 omits both packed CC0 opacity maps.
- finishes() sets surface colours and pump levels. patina() adds spatial
  variation without linking the strength sockets. guide_map() describes
  the three dim feeds to the light pipe. There are no lamp objects.
- correction() samples the keyed spindle once per frame for the detent
  and bakes the small end play of the free wheel.
- CUTS is the artwork for the gauge, in hundredths of a cap height.
- hood() sets the light across the counter. The stock and figures
  pass through the same stationary pool. spun_trim() sets the narrow
  catch around the glass, independently of the newer screw.
- heel() and bearing() are children of the indicating spindle. The
  folded clamp sits over the paint, clear of the glass.
"""
import math
import random
from math import sin, cos, pi, tau, radians, hypot, sqrt
import bpy
from mathutils import Matrix, Vector
import base
import shared
import craft
import assets

SEED = 19730630
N_GRIT = 179
N_MOTES = 84
WIPE_CENTRE = (7.6,8.2)
# A few clumps of dust at the edge of the wiping stroke. Angle, radius
# from the cloth's centre of rotation, number of grains.
WIPE_ENDS = ((209.7,39.41,7),(218.6,35.54,4),(221.5,36.16,3),
             (233.4,42.16,6),(238.2,42.4,3))
BEZEL_NICKS = ((217.84,.778,.157),(252.27,.523,.089))
GASKET_FLECKS = ((205.27,.171,.069),(235.58,.149,.092),(262.36,.101,.058))
N_CASE = 336
MOUNT_POSITIONS=((47.5,47.5),(-47.5,47.5),(-47.5,-47.5),(47.5,-47.5))
RETAINER_POSITIONS=((-49.,21.),(-49.,-21.),(-20.,-49.),(20.,-49.),(49.,-21.),(49.,21.))
SLOTS=(1.1,-.45,-.21,.36,.45,1.76,-.99,.66,1.76,.116)
N_RETAINERS = len(RETAINER_POSITIONS)
N_MOUNTS = len(MOUNT_POSITIONS)
CASE_HEAD_R, RETAINER_R = 3.31, 2.13
# Positions relative to the window centre, wheel widths and figure at zero rotation.
BARRELS = ((-8.68,7.46,2),(.60,7.11,0),(8.18,7.62,5))
N_DRUMS = len(BARRELS)
WHEEL_R = 16.52
N_FLUTES = 40
N_DIGITS = 10
PRINT_PITCH = .066
INDEX_PITCH = .049
SCALE = (5, 50)    # twentieths of Mach, inclusive
RGLASS = 1000 * base.MACH_R
BACK = -1000 * (base.MACH_D + .095)
HALF = 500 * base.MACH_BOX - .30
ZERO = 1000 * base.SCALE_D
CARD = ZERO - .055
WINDOW = tuple(1000 * x for x in base.MACH_WINDOW)
DIAL_NUMBERS = ((.5,'0.5'), (1.,'1'), (1.5,'1.5'), (2.,'2'))
KNOB = (44.,-36.9)
WIPE_STRENGTH = .069
GLOSS = .111
GLASS_ROUGH = .011
MM = .001
ORIGIN = (0.,0.,0.)


def _xyz(v):
    return tuple(a*MM for a in v)


def part(name, mesh=None, at=ORIGIN, parent=None):
    ob = bpy.data.objects.new('MACH_' + name, mesh)
    collection.objects.link(ob)
    if mesh is None: ob.empty_display_size=.002
    ob.parent = parent or root
    ob.location = _xyz(at)
    return ob


def make(name, vs, fs, mat, at=ORIGIN, *, parent=None, smooth=False, bevel=0., indices=None):
    me = bpy.data.meshes.new('MACH_' + name)
    me.from_pydata([_xyz(p) for p in vs], [], fs)
    me.update()
    ob = part(name,me,at,parent)
    for m in mat if isinstance(mat,(list,tuple)) else [mat]:
        me.materials.append(materials[m])
    if indices is not None:
        me.polygons.foreach_set('material_index',indices)
    if smooth:
        me.polygons.foreach_set('use_smooth',[True]*len(fs))
    if bevel:
        mod = ob.modifiers.new('MACH_Fillet','BEVEL')
        mod.width = bevel * MM
        mod.segments = 3
        mod.harden_normals = True
    return ob


def roundrect(w,h,r,n=10, centre=(0,0)):
    return [(centre[0]+i*(w/2-r)+r*cos(a),centre[1]+j*(h/2-r)+r*sin(a))
            for k,(i,j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for a in (pi/2*(k+l/n) for l in range(n+1))]


def stripfaces(n, count, reverse=False):
    fs=[]
    for j in range(count-1):
        for i in range(n):
            a,b = j*n+i, j*n+(i+1)%n
            fs.append((b,a,a+n,b+n) if reverse else (a,b,b+n,a+n))
    return fs


def lathe(name, profile, mat, at=ORIGIN, n=128, *, bands=None, parent=None, wave=None, reverse=False):
    # Trace outer wall from the back, then work inwards across the lip.
    pts=[]
    for r,z in profile:
        for i in range(n):
            a=tau*i/n
            rr=r+(wave(i,a,r,z) if wave else 0.)
            pts.append((rr*cos(a),rr*sin(a),z))
    fs=stripfaces(n,len(profile),reverse)
    ids = [v for v in bands for _ in range(n)] if bands else None
    if ids: assert len(ids)==len(fs), name
    return make(name,pts,fs,mat,at,smooth=True,indices=ids,parent=parent)


def cap(name,r,z0,z1,mat,xy=(0.,0.),n=80,bevel=.03,parent=None):
    shape=[(r*cos(tau*i/n),r*sin(tau*i/n)) for i in range(n)]
    return solid(name,shape,z0,z1,mat,(*xy,0),bevel,parent)


def solid(name,shape,z0,z1,mat,at=ORIGIN,bevel=0.,parent=None):
    n=len(shape)
    pts=[(x,y,z) for z in (z0,z1) for x,y in shape]
    fs=stripfaces(n,2)+[tuple(reversed(range(n))),tuple(range(n,2*n))]
    return make(name,pts,fs,mat,at,bevel=bevel,parent=parent)


def mount(name, outline, hole, z0, z1, mat, bevel=0.):
    """Front plate through bore. Both outlines wound anticlockwise."""
    n=len(outline)
    assert len(hole)==n
    vs=[(x,y,z) for shape,z in ((outline,z0),(outline,z1),(hole,z1),(hole,z0)) for x,y in shape]
    fs=stripfaces(n,5)
    fs=[tuple(i%(4*n) for i in f) for f in fs]
    return make(name,vs,fs,mat,bevel=bevel)


def bore(outer,r):
    return [(x*r/hypot(x,y),y*r/hypot(x,y)) for x,y in outer]


def paint(tag,col,rough,metal=0.,glow=0.,spec=.38,coat=0.,light=None):
    m=bpy.data.materials.new(('MACH_EMIT_' if glow else 'MACH_')+tag)
    m.use_nodes=True
    p=craft.principled(m)
    m.diffuse_color = (*col,1.)
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Specular IOR Level'].default_value=spec
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.26
    if glow:
        p.inputs['Emission Color'].default_value=(*(light or col),1)
        p.inputs['Emission Strength'].default_value=glow
        m.cycles.emission_sampling='NONE'
    materials[tag]=m
    return m


def finishes():
    materials['Satin'] = shared.finish('alloy','MACH_Passivated')
    materials['Spun'] = shared.finish('alloy','MACH_Turned')
    materials['Bright head'] = shared.finish('alloy','MACH_Replacement')
    paint('Case head',(.185,.18,.157),.35,.76)
    paint('Retainer',(.076,.081,.088),.31,.53)
    paint('Old retainer',(.108,.101,.082),.38,.68)
    paint('Paint',(.18,.219,.24),.39,.12,coat=.10)
    paint('Ground coat',(.411,.404,.327),.57,.12)
    paint('Saw cut',(.134,.134,.141),.55,.38)
    paint('Diecast',(.129,.154,.173),.40,.14,coat=.11)
    paint('Undercoat',(.065,.081,.088),.54,.23)
    paint('Steel',(.179,.175,.149),.31,.77)
    paint('Parkerised',(.069,.066,.057),.43,.70)
    paint('Nickel',(.4,.38,.33),.22,.90)
    paint('Cellulose',(.243,.470,.414),.36,coat=.18)
    paint('Polished',(.30,.535,.46),.29,coat=.37)
    paint('Rubber',(.016,.015,.017),.68,spec=.24)
    paint('Oxide',(.061,.068,.075),.27,.44,spec=.43)
    paint('Lip',(.381,.308,.229),.48,.25,.091,light=(.853,.691,.403))
    paint('Rolled edge',(.634,.619,.509),.34,.47,.189,light=(.844,.803,.611))
    paint('Spindle',(.192,.183,.148),.324,.81)
    paint('Dished head',(.225,.208,.167),.302,.78)
    paint('Bronze',(.302,.179,.078),.344,.765)
    paint('Slot',(.004,.005,.006),.76,.11,spec=.17)
    paint('Bluing',(.021,.025,.029),.31,.58)
    paint('Baffle',(.009,.010,.012),.58,.15,spec=.20)
    paint('Guide',(.106,.08,.043),.47,.25,.069)
    paint('Lacquer',(.019,.021,.023),.73,glow=.0105,spec=.165,light=(1.,.704,.48))
    paint('Scale',(.735,.703,.579),.66,glow=.106,light=(1.,.771,.464))
    paint('Hairline',(.660,.646,.55),.64,glow=.107,light=(1.,.775,.52))
    paint('Legend',(.60,.59,.51),.62,glow=.087,light=(1.,.808,.563))
    paint('Binder',(.513,.468,.323),.61,glow=.056,light=(.96,.685,.364))
    paint('Ink',(.79,.734,.581),.51,glow=.143,light=(1.,.798,.518))
    paint('OldInk',(.762,.616,.351),.55,glow=.128,light=(1.,.692,.372))
    paint('Drum',(.052,.043,.031),.36,.20,.020,spec=.34,light=(.90,.636,.392))
    paint('Wheel',(.037,.040,.047),.42,.21,.016,spec=.35,light=(.819,.685,.529))
    paint('IndexBridge',(.023,.027,.03),.39,.38,.012,spec=.35,light=(.74,.67,.562))
    paint('Inner bevel',(.138,.125,.106),.41,.6,.021,spec=.32,light=(.965,.638,.397))
    paint('Eyelet',(.174,.165,.143),.32,.79)
    paint('Burnished',(.352,.308,.246),.34,.68,.026,light=(.90,.63,.354))
    paint('Blade',(.865,.845,.743),.46,glow=.55,light=(.99,.966,.839))
    paint('Side',(.355,.339,.291),.39,.24)
    paint('Dust',(.216,.176,.125),.84)
    paint('Sheared',(.361,.34,.282),.371,.68)
    paint('Chalk',(.535,.467,.327),.655)
    paint('Grime',(.113,.101,.078),.77)
    paint('Fluff',(.289,.247,.172),.75,spec=.19)
    paint('Graphite',(.083,.078,.062),.81,spec=.16)
    paint('Sleek',(.124,.142,.146),.27,.16,spec=.49)
    paint('Gum',(.043,.033,.023),.74,spec=.19)
    cover_finish()


class Finish:
    """Small shader vocabulary in object space. `board` stays fixed even
    when a wheel turns under the hood. `co` follows the pigment."""
    def __init__(self,key):
        m=materials[key]
        self.t=m.node_tree
        self.bs=craft.principled(m)
        self.co=self.new('TexCoord','Surface').outputs['Object']
        self._board=None

    @property
    def board(self):
        if not self._board:
            o=self.new('TexCoord','Panel coordinates')
            o.object=root
            self._board=o.outputs['Object']
        return self._board

    def new(self,kind,tag=''):
        node=self.t.nodes.new('ShaderNode'+kind)
        if tag: node.label=tag
        return node

    def link(self,src,dst):
        if isinstance(src,(int,float,tuple,list)):
            dst.default_value=src
        else:
            self.t.links.new(src,dst)

    def op(self,func,a,b=None,c=None,tag=''):
        n=self.new('Math',tag)
        n.operation=func
        for i,v in enumerate((a,b,c)):
            if v is not None: self.link(v,n.inputs[i])
        return n.outputs[0]

    def distance(self,p,coord=None):
        n=self.new('VectorMath')
        n.operation='DISTANCE'
        self.link(coord or self.board,n.inputs[0])
        self.link(_xyz(p),n.inputs[1])
        return n.outputs['Value']

    def axis(self,k,coord=None):
        n=self.new('SeparateXYZ')
        self.link(coord or self.board,n.inputs[0])
        return n.outputs[k]

    def scale(self,p,s,tag=''):
        n=self.new('VectorMath',tag)
        n.operation='SCALE'
        self.link(p,n.inputs[0])
        self.link(s,n.inputs['Scale'])
        return n.outputs[0]

    def add(self,a,b): return self.op('ADD',a,b)
    def mul(self,a,b): return self.op('MULTIPLY',a,b)
    def mad(self,a,b,c): return self.op('MULTIPLY_ADD',a,b,c)
    def offset(self,a,b): return self.op('SUBTRACT',a,b)
    def absolute(self,a): return self.op('ABSOLUTE',a)
    def clamp(self,a,x0,x1,y0=0.,y1=1.,smooth=False,tag=''):
        n=self.new('MapRange',tag)
        n.clamp=True
        if smooth: n.interpolation_type='SMOOTHSTEP'
        for i,x in enumerate((a,x0,x1,y0,y1)): self.link(x,n.inputs[i])
        return n.outputs[0]

    def stock(self):
        # Object-local grain stays on a rotating part. Break the common
        # phase between the three drums and between identical screw heads.
        if not hasattr(self,'_offset'):
            phase=self.new('ObjectInfo','Separate blanks').outputs['Random']
            add=self.new('VectorMath','Material origin')
            add.operation='ADD'
            self.link(self.co,add.inputs[0])
            self.link(self.scale((.124,.211,.081),phase),add.inputs[1])
            self._offset=add.outputs[0]
        return self._offset

    def noise(self,freq,detail=2.,tag='',coord=None):
        n=self.new('TexNoise',tag)
        self.link(coord or self.stock(),n.inputs['Vector'])
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.555
        return n.outputs['Fac']

    def bump(self,fac,microns,strength):
        n=self.new('Bump','Surface relief')
        self.link(fac,n.inputs['Height'])
        n.inputs['Distance'].default_value=microns*1.e-6
        n.inputs['Strength'].default_value=strength
        self.link(n.outputs[0],self.bs.inputs['Normal'])

    def tint(self,fac,key='Base Color'):
        sock=self.bs.inputs[key]
        col=tuple(sock.default_value)[:3]
        self.link(self.scale(col,fac,key),sock)

    def multiply(self,u,v):
        n=self.new('VectorMath')
        n.operation='MULTIPLY'
        self.link(u,n.inputs[0])
        self.link(v,n.inputs[1])
        return n.outputs[0]

    def layout(self):
        # Lay out these small trees left to right for lighting.
        layers={}
        def layer(n,k):
            if layers.get(n,-1)>=k: return
            layers[n]=k
            for socket in n.inputs:
                for l in socket.links:
                    layer(l.from_node,k+1)
        layer(self.t.nodes.get('Material Output'),0)
        y={}
        for n,k in layers.items():
            n.location=(380-234*k,y.get(k,340))
            y[k]=n.location.y-(450 if n.type.startswith('TEX_') else 285)


def enamel(key,microns,coarse=.18,micro=.24,polish=False):
    f=Finish(key)
    cast=f.noise(211,4.2,'Die and undercoat')
    grain=f.noise(3690,1.85,'Stoved enamel')
    var=f.mad(cast,coarse,f.mad(grain,micro,1.-.5*(coarse+micro)))
    rough=f.mad(cast,.28,f.mad(grain,.31,f.bs.inputs['Roughness'].default_value-.295))
    if polish:
        # Hand contact near the setting knob vs oxidised lacquer in the
        # sheltered scallop and grime held under the inner ring.
        wear=f.clamp(f.distance((*KNOB,0)),.007,.023,1.,0.,True,'Thumb arc')
        rough=f.mad(wear,-.115,rough)
        bloom=f.distance((-44.67,-36.58,.57))
        glaze=f.clamp(f.mad(cast,.0032,bloom),.0028,.0086,1.,0.,True,'Protected corner')
        haze=f.noise(804.,3.6,'Clear coat')
        glaze=f.mul(glaze,f.clamp(f.mad(haze,.44,cast),.41,.875))
        rough=f.mad(glaze,.226,rough)
        var=f.mad(glaze,.427,var)
        # Oil rubbed off the hand onto the faceplate round the adjuster.
        knob=f.distance((*KNOB,.568))
        oil=f.clamp(f.mad(cast,.0016,knob),.00968,.0145,1.,0.,True)
        var=f.mul(var,f.mad(oil,-.296,1.))
        shoulder=f.clamp(f.absolute(f.offset(knob,.00882)),.00017,.00071,1.,0.,True)
        var=f.mul(var,f.mad(shoulder,-.46,1.))
        r=f.distance((0.,0.,.54))
        shoulder=f.clamp(r,.0466,.0479,.53,1.,True,'Bezel shadow')
        var=f.mul(var,shoulder)
    if polish or key=='Diecast':
        var,rough=seat_wear(f,var,rough,cast,grain,polish)
    f.tint(var)
    f.link(rough,f.bs.inputs['Roughness'])
    f.bump(grain,microns,.56)
    f.layout()


def seat_wear(f,var,rough,cast,grain,cover):
    """A few fractions of a mm of exposed primer and oil by the slot.
    This follows the screw seats, independent of the direction of light.
    """
    if cover:
        x,y=RETAINER_POSITIONS[1]
        r=f.distance((x,y,.55))
        outer=1.23*RETAINER_R*MM
    else:
        x,y=MOUNT_POSITIONS[2]
        r=f.distance((x,y,-2.7))
        outer=1.23*CASE_HEAD_R*MM
    at_rim=f.offset(r,outer)
    edge=f.mad(grain,.000217,at_rim)
    wiping=f.clamp(edge,.0001,.0019,1.,0.,True,'Tool contact')
    line=f.clamp(edge,.000123,.000452,1.,0.,True,'Under washer')
    palm=f.clamp(f.mad(grain,.49,cast),.523,.87,0.,1.,True)
    oil=f.mul(palm,wiping)
    var=f.mul(var,f.mad(line,-.54,f.mad(oil,-.25,1.)))
    rough=f.mad(oil,-.13,rough)
    if cover:
        # Distance from the scallop near the lower fastener. The board
        # coordinate difference is linear along this edge of the stamping.
        u,v=f.axis(0),f.axis(1)
        t=f.mad(f.offset(u,v),1./.0344,.5)
        curve=f.op('SINE',f.mul(t,pi))
        inset=f.mad(curve,-.001626,f.add(f.add(u,v),.0868))
        along=f.clamp(f.absolute(f.offset(t,.283)),.103,.302,1.,0.,True)
        bare=f.clamp(f.mad(grain,.000741,inset),.00083,.00126,1.,0.,True)
        contact=f.mul(along,f.mul(bare,f.clamp(palm,.08,.75,0.,1.,True)))
        # A dark border to the worn area and chips of the lighter primer
        # inside it. Interruptions keep the glancing edge from drawing a line.
        chips=f.clamp(f.mad(grain,.61,cast),.754,.983,0.,1.,True)
        var=f.mad(contact,f.mad(chips,1.91,-.63),var)
        f.link(f.mad(contact,.13,.12),f.bs.inputs['Metallic'])
        rough=f.mad(contact,-.098,rough)
    return var,rough


def guide_map(f):
    """Buried light guide with three feeds. Calibrated on the ink surface."""
    beam=.16
    for x,y,strength,reach in ((-22,-42,1.18,29.), (35,29,1.,41.), (-43,17,.76,31.)):
        dist=f.distance((x,y,CARD))
        beam=f.mad(f.clamp(dist,.003,.001*reach,1.,0.,True),strength,beam)
    return beam


def bevel_dings(a,r):
    # A hit from outside and a smaller scrape from inside. Their margins
    # taper away across the bevel rather than cutting all the way across it.
    height=0.
    for k,(deg,span,h) in enumerate(BEZEL_NICKS):
        cx=46.40 if k==0 else 45.965
        spread=.43 if k==0 else .318
        w=(a-radians(deg))*46/span
        b=(r-cx)/spread
        t=w+(.436 if k==0 else -.62)*b
        core=1.-(t*t+.64*b*b)
        if core>0.0:
            height=h*core*(.9+.18*sin(12.*t+7.*b)+.063*cos(17.*w))
    return height


def shadow_of_blade(f,spindle):
    # Light leaking back through the black silkscreen is suppressed where
    # the moving hand masks it. Use the true spindle in the saved file,
    # with a penumbra that closes to 0.07 mm at the toe of the pointer.
    frame=f.new('TexCoord','Shaft datum')
    frame.object=spindle
    local=frame.outputs['Object']
    x=f.axis(0,local)
    y=f.axis(1,local)
    lift=f.clamp(y,0.,base.TIP_R,base.NEEDLE_D-base.SCALE_D,base.TIP_D-base.SCALE_D)
    foot=f.mad(lift,.87,x)
    half=f.mad(y,-.021,.001153)
    half=f.offset(half,f.clamp(y,.03595,base.TIP_R,.0,.000294))
    distance=f.offset(f.absolute(foot),half)
    axial=f.op('MAXIMUM',f.offset(y,base.TIP_R),f.offset(.002,y))
    dist=f.op('MAXIMUM',distance,axial)
    edge=f.mad(lift,.72,.000064)
    shade=f.clamp(dist,f.mul(edge,-.36),edge,.047,1.,True,'Leakage in pointer gap')
    # Phosphor light reaching the matte card is strongest on the lamp
    # side of the blade. Near the toe the gap practically disappears.
    near=f.absolute(f.offset(x,f.mul(half,.76)))
    halo=f.clamp(near,.00022,f.mad(lift,2.81,.00038),1.,0.,True,'Return from pointer')
    strength=f.mul(f.clamp(y,.003,.011),f.clamp(y,.024,.039,1.,0.,True))
    return shade,f.mul(halo,strength)


def blade_finish(f):
    # Variation in thickness of the luminous compound along the rolled
    # edges. The central stroke is kept intact from hub to toe.
    x=f.axis(0,f.co)
    y=f.axis(1,f.co)
    norm=f.clamp(y,.0042,.0359,.001112,.000389)
    norm=f.mul(norm,f.clamp(y,.03595,base.TIP_R,1.,.048))
    s=f.op('DIVIDE',x,norm)
    trough=f.clamp(s,-.83,.46,.287,1.232,True)
    width=f.absolute(s)
    roll=f.clamp(width,.54,.908,1.,.283,True)
    # Interrupted meniscus along the edge of the hand. Full brightness
    # returns across the width of the hairline at the very end.
    thick=f.noise(1352.,2.2,'Edge of the phosphor')
    bead=f.clamp(f.absolute(f.offset(s,.611)),.042,.191,1.,0.,True)
    roll=f.mad(f.mul(bead,thick),.91,roll)
    # Wear and a pair of fine brush sweeps along the raised paint.
    bristles=f.multiply(f.co,(1.,.047,1.))
    striae=f.noise(5410.,2.05,'Radial application of paint',bristles)
    roll=f.mul(roll,f.mad(striae,.728,.633))
    body=f.mul(roll,trough)
    body=f.mad(f.offset(body,1.),f.clamp(y,.0338,.0401,1.,0.,True),1.)
    # The shaft datum is at the glass, several mm in front of the paint.
    # Use distance down the shaft for the shadow of the folded clamp.
    near=f.clamp(y,.00461,.00737,.126,.961,True,'Under the heel')
    taper=f.mad(f.clamp(y,.0085,.033),.278,near)
    return f.mul(body,taper)


def compound_edge(key,ratio):
    # The trough narrows and fills towards the toe. Let the same paint
    # carry around the side progressively, with no seam in the white.
    f=Finish(key)
    y=f.axis(1,f.co)
    spread=f.noise(1932.,2.42,'At the rolled edge')
    along=f.mad(spread,.00067,y)
    coat=f.clamp(along,.0339,.0395,1.,ratio,True,'Return of the phosphor')
    f.tint(f.mul(coat,f.mad(spread,.482,.759)),'Emission Color')
    f.layout()



def dial_finish(spindle):
    f=Finish('Lacquer')
    beam=guide_map(f)
    r=f.distance((0.,0.,CARD))
    skirt=f.clamp(r,.043,.0442,1.,.27,True,'Shaded return')
    hot=f.mul(beam,skirt)
    hub=f.clamp(r,.0039,.009,.32,1.,True,'Boss')
    level=f.mad(hot,.985,.289)
    shade,spill=shadow_of_blade(f,spindle)
    level=f.mul(shade,f.mad(spill,1.01,level))
    field=f.noise(729,3.6,'Orange peel')
    fleck=f.noise(6810,1.8,'Flatting powder')
    dust=f.mad(fleck,1.12,f.mad(field,.79,.071))
    # Light scattered in the dial stock.
    f.tint(f.mul(hub,f.mul(dust,level)),'Emission Color')
    f.tint(f.mul(dust,shade))
    f.link(f.mad(field,.38,.443),f.bs.inputs['Roughness'])
    f.link(f.mad(shade,.125,.021),f.bs.inputs['Specular IOR Level'])
    f.bump(fleck,17.,.51)
    f.layout()


def hood(f):
    """Light from the slot behind the mask, fixed as the wheel rolls.
    Illumination falls off across the curve. A narrower reflection of
    the opening itself grazes the shoulders of the barrels.
    """
    u=f.offset(f.axis(0),WINDOW[0]*MM)
    v=f.offset(f.axis(1),WINDOW[1]*MM)
    # The slot shades the two ends differently, including the pigment.
    # A stationary occlusion passes over the figures as they rotate.
    top=f.clamp(f.mad(u,.016,v),.0023,.00488,1.,.013,True,'Shadow of hood')
    foot=f.clamp(v,-.0048,-.00255,.035,1.,True,'Return below slot')
    cut=f.mul(top,foot)
    # The narrow slit is seen in three convex surfaces. Each shoulder
    # turns a fraction away from it and the older varnish diffuses it.
    # Work in the aperture frame, shared by the ink and its substrate.
    left=f.clamp(u,-.0048,-.00265,1.,0.,True)
    right=f.clamp(u,.00413,.0044,0.,1.,True)
    centre=f.mad(left,-.00928,f.mad(right,.00758,.00060))
    across=f.offset(u,centre)
    edge=f.absolute(across)
    vignette=f.clamp(edge,.00182,.00372,1.,.29,True,'Wheel shoulder')
    cut=f.mul(cut,vignette)
    # A narrow polished reflection sits inside the broad hood light.
    crown=f.mul(across,f.mad(across,-29.,.039))
    high=f.mad(left,.000313,f.mad(right,-.00038,.00168))
    slit=f.absolute(f.offset(v,f.add(crown,high)))
    broad=f.clamp(slit,.0,.00327,1.,0.,True,'Wrap of light')
    narrow=f.clamp(slit,.0,.00104,1.,0.,True,'Slot')
    thread=f.clamp(f.absolute(f.offset(slit,.00052)),.000035,.00019,1.,0.,True)
    rubbed=f.add(f.mul(left,.68),right)
    gloss=f.mad(rubbed,1.12,.58)
    sheen=f.mad(thread,f.mul(rubbed,.63),f.mad(narrow,gloss,f.mul(broad,.83)))
    return v,cut,sheen


def lip_return():
    # A small amount of the edge light reaches the inside of the lower
    # chamfer. The original protective finish has worn through in places.
    f=Finish('Inner bevel')
    _,y,_,h=WINDOW
    v=f.axis(1)
    lower=f.clamp(v,MM*(y-h*.35),MM*(y-h*.5),.17,1.,True)
    soft=f.noise(391,2.75,'Tarnish')
    cut=f.noise(5160,2.1,'Edges of the plating')
    bare=f.clamp(f.mad(cut,.40,soft),.54,.90,.22,1.19,True,'Polish')
    burnish=f.noise(1703.,2.31,'Crimped edge')
    pressure=f.clamp(f.mad(burnish,.74,soft),.619,1.036,.711,1.24,True)
    wear=f.mul(bare,pressure)
    # Small pooling at the rolled lip and an interrupted line of polish
    # on the inboard edge of its return.
    z=f.axis(2)
    fold=f.absolute(f.offset(z,f.mad(cut,.000072,MM*(CARD+.022))))
    bright=f.clamp(fold,.000019,.000109,1.,0.,True)
    wear=f.mul(wear,f.mad(bright,1.62,.683))
    f.tint(f.mul(f.mul(lower,wear),1.86),'Emission Color')
    f.tint(f.mad(wear,.705,.563))
    f.link(f.mad(wear,-.17,.505),f.bs.inputs['Roughness'])
    f.bump(cut,8.,.47)
    f.layout()


def scuff(f,figures):
    # A very narrow rubbed track on the old wheel. The printed film and
    # its stock have different local axes, but the abrasion crosses both.
    cross=f.axis(0 if figures else 2,f.co)
    wear=f.noise(560.,2.62,'Interrupted contact',f.co)
    line=f.absolute(f.offset(cross,f.mad(wear,.000084,.002083)))
    track=f.clamp(line,.000021,.000093,1.,0.,True)
    other=f.clamp(f.absolute(f.offset(cross,.001941)),.000004,.000043,.58,0.,True)
    return f.mul(f.add(track,other),f.clamp(wear,.314,.605,0.,1.,True))


def roll_wear(f,figures):
    # The leading edge of the rapidly advancing wheel has brushed
    # the guide. Track and two thinner satellites, in wheel coordinates.
    u=f.axis(0 if figures else 2,f.co)
    contact=f.noise(377.,2.7,'Travel',f.co)
    right=f.clamp(f.axis(0),-.016,-.015)
    x=f.mad(contact,.000057,u)
    streak=f.clamp(f.absolute(f.offset(x,-.00243)),.000021,.000071,.79,0.,True)
    streak=f.add(streak,f.clamp(f.absolute(f.offset(x,-.002285)),.000011,.000048,.62,0.,True))
    streak=f.add(streak,f.clamp(f.absolute(f.offset(x,.00284)),.000024,.000148,1.,0.,True))
    return f.mul(f.mul(streak,right),f.clamp(contact,.355,.638,0.,1.,True))


def drum_finish():
    lip_return()
    for key in ('Wheel','Drum','IndexBridge'):
        f=Finish(key)
        v,cut,sheen=hood(f)
        p=f.noise(5700,1.55,'Cast cellulose')
        f.bump(p,9.,.34)
        f.link(f.mad(p,.3,.26),f.bs.inputs['Roughness'])
        if key=='IndexBridge':
            side=f.absolute(f.offset(f.axis(0),(WINDOW[0]-3.62)*MM))
            bevel=f.clamp(side,.000683,.000868,.66,1.86,True)
            brightness=f.mad(cut,bevel,.15)
            edge=f.clamp(f.absolute(f.offset(side,.00073)),.000015,.000094,1.,0.,True)
            patina=f.noise(614.,2.4,'Wear near rivets')
            brightness=f.mad(f.mul(patina,edge),1.45,brightness)
        else:
            barrel=f.clamp(v,-.0047,.002,.141,.786,True,'Roll off')
            # The last cylinder is slightly glossier at the rubbed shoulder.
            tilt=f.clamp(f.axis(0),-.016,-.0076,.0,1.,True)
            shoulder=f.mad(tilt,.77,1.39)
            brightness=f.mul(cut,f.mad(sheen,shoulder,barrel))
            # Outer bands are rubbed at the edges of the rotating wheels.
            cross=f.axis(2,f.co)
            tracks=f.noise(3290,1.67,'Bearing scuff',cross)
            # Tangential patches of gloss and slightly oval draw marks.
            rubbed=f.noise(921.,3.2,'Lacquer on the drums',f.co)
            lap=f.noise(6270.,1.52,'Cut edges',cross)
            gap=.003321 if key=='Wheel' else .003108
            dist=f.absolute(f.offset(cross,gap))
            hairline=f.clamp(dist,.000014,.000076,1.,0.,True)
            edge=f.clamp(f.absolute(cross),gap-.00047,gap+.00013,0.,1.,True)
            streak=f.mad(tracks,1.95,.53)
            stain=f.mad(edge,f.offset(streak,1.),1.)
            brightness=f.mul(brightness,f.mad(hairline,.72,stain))
            # The machined shoulder turns away into the divider.
            roll=f.clamp(f.absolute(cross),gap+.000016,gap+.000272,1.,.19,True)
            brightness=f.mul(brightness,roll)
            brightness=f.mul(brightness,f.mad(tracks,.84,f.mad(lap,.53,f.mad(p,.55,.056))))
            brightness=f.mul(brightness,f.mad(rubbed,.85,.585))
            if key=='Drum':
                score=scuff(f,False)
            else:
                score=roll_wear(f,False)
            brightness=f.mul(brightness,f.mad(score,1.38,1.))
            polish=f.mad(hairline,-.113,f.mad(score,-.17,f.mad(rubbed,.32,.225)))
            f.link(f.mad(p,.226,f.offset(polish,.105)),f.bs.inputs['Roughness'])
        f.tint(f.mul(brightness,f.mad(p,.37,.815)),'Emission Color')
        f.layout()


def light_print():
    for key in ('Hairline','Legend','Scale','Ink','OldInk','Blade','Binder'):
        f=Finish(key)
        flake=f.noise(5390.,2.15,'Pigment')
        large=f.noise(1000.,3.1,'Binder')
        # Variations in the binder are fine but survive the lens at 4K.
        weight=f.mad(flake,.644,f.mad(large,.482,.428))
        # fine voids in the screen where large phosphor particles lifted
        skip=f.clamp(flake,.184,.321,.074,1.,True,'Pinholes')
        if key=='Blade':
            weight=f.mad(flake,.63,f.mad(large,.32,.525))
        level=f.mul(skip,weight)
        f.bump(flake,14.,.43)
        sepia=None
        if key in ('Ink','OldInk','Scale','Legend','Hairline'):
            # Different print runs on the same instrument. The face
            # attribute is continuous across each letter and its return.
            dye=f.new('Attribute','Screen batch')
            dye.attribute_name='MACH_varnish'
            old=f.mad(dye.outputs['Fac'],.68,f.mul(large,.32))
            tint=f.new('CombineXYZ','Oil yellowing')
            for i,(slope,bias) in enumerate(((.03,.992),(-.103,1.006),(-.266,.986))):
                f.link(f.mad(old,slope,bias),tint.inputs[i])
            sepia=tint.outputs[0]
            pores=f.noise(2495.,1.76,'Porosity')
            hole=f.clamp(f.mad(large,.23,pores),.282,.395,.077,1.,True,'Holidays in the screen')
            level=f.mul(level,hole)
            f.link(f.mad(large,.44,.322),f.bs.inputs['Roughness'])
        if key in ('Ink','OldInk'):
            v,cut,sheen=hood(f)
            fall=f.clamp(v,-.00437,.00277,.195,1.12,True)
            illumination=f.mul(f.mad(cut,.969,.031),f.mad(sheen,.352,fall))
            score=scuff(f,True) if key=='OldInk' else roll_wear(f,True)
            level=f.mul(level,f.mad(score,-.71,1.))
            # The printed ivory sits under the same varnish as the stock.
            # Let the lower ends of the numbers fall into the opening.
            level=f.mul(level,f.mad(cut,.48,.52))
        elif key in ('Hairline','Scale'):
            illumination=f.mad(guide_map(f),.52,.625)
            # Light enters from the outside of the dial stock. Each long
            # index has a brighter foot just inboard of the mask.
            radius=f.distance((0.,0.,ZERO))
            base_gain=f.clamp(radius,.0378,.0423,.91,1.48,True,'Feed at foot')
            lip=f.clamp(radius,.0421,.0432,1.,.36,True,'Rim return')
            illumination=f.mul(illumination,f.mul(base_gain,lip))
            # A little loss of phosphor in the screen, on the scale only.
            granules=f.noise(8147.,1.8,'Sintered grains')
            level=f.mul(level,f.mad(granules,.71,.645))
            level=f.mul(level,f.clamp(large,.192,.338,.35,1.,True,'Thin binder'))
        elif key=='Blade':
            # White paint lit through the centre bearing.
            illumination=blade_finish(f)
        else:
            illumination=1.
        for slot,v in (('Base Color',level),('Emission Color',f.mul(illumination,level))):
            if sepia is None:
                f.tint(v,slot)
            else:
                inp=f.bs.inputs[slot]
                f.link(f.multiply(f.scale(tuple(inp.default_value)[:3],v),sepia),inp)
        f.layout()


def turned(key,base_rough,wave):
    # Faint concentric marks from the turning tool.
    f=Finish(key)
    r=f.distance(ORIGIN,coord=f.multiply(f.co,(1.,1.,0.)))
    cut=f.noise(4740.,1.85,'Tool feed',r)
    stain=f.noise(590.,3.52,'Oil haze')
    tooth=f.noise(5210.,1.65,'Alloy')
    stock=f.mad(cut,.133,f.mad(stain,.217,f.mad(tooth,.098,.776)))
    rough=f.mad(stain,.112,f.mad(cut,.117,base_rough-.114))
    if key in ('Spindle','Oxide','Bronze','Dished head','Burnished'):
        # Interrupted score from parting off, and small pores in the blue.
        feed=f.clamp(cut,.509,.705,0.,1.,True,'Tool chatter')
        tooth=f.noise(3756.,1.83,'Crystalline nickel')
        spots=f.clamp(f.mad(stain,.53,tooth),.813,1.,0.,1.,True)
        stock=f.mad(feed,-.284,f.mad(spots,.54,stock))
        rough=f.mad(stain,.311,f.mad(feed,.154,f.mad(spots,-.142,base_rough-.154)))
        if key=='Dished head':
            # Polished shoulders and a trace of crushed oxide at the
            # diagonal corners where the driver bore against the slot.
            x,y=f.axis(0,f.co),f.axis(1,f.co)
            side=f.clamp(f.mul(x,y),.0,.00000029)
            lip=f.clamp(f.absolute(y),.000241,.000457,1.,0.,True)
            mark=f.mul(f.mul(side,lip),f.clamp(tooth,.32,.52))
            stock=f.mad(mark,1.16,stock)
            # One turn of the cutting tool is still visible in grazing
            # light on the crown. Stop where the burnishing wiped it.
            ring=f.absolute(f.offset(r,f.mad(tooth,.000039,.001185)))
            scratch=f.clamp(ring,.000014,.000073,1.,0.,True)
            scratch=f.mul(scratch,f.clamp(stain,.33,.59))
            stock=f.mul(stock,f.mad(scratch,-.57,1.))
            rough=f.mad(scratch,.22,rough)
            rough=f.mad(mark,-.129,rough)
        elif key=='Spindle':
            # Narrow annulus of unblackened metal just inside the step.
            ridge=f.clamp(f.absolute(f.offset(r,.002735)),.000019,.000087,1.,0.,True)
            flank=f.mul(ridge,f.clamp(stain,.284,.584))
            stock=f.mad(flank,.809,stock)
            rough=f.mad(flank,-.146,rough)
    f.tint(stock)
    if key=='Satin':
        # At the mouth of a slot the driver rubs the plating smooth.
        edge=f.absolute(f.axis(1,f.co))
        wear=f.clamp(edge,.00046,.00083,1.,0.,True)
        rough=f.mad(wear,-.083,f.mad(stain,.247,f.mad(cut,.192,base_rough-.219)))
    f.link(rough,f.bs.inputs['Roughness'])
    f.bump(f.mad(tooth,.32,cut),wave,.31)
    f.layout()


def screw_finish(key,radius,rough):
    """Directional machining left on the head. Compression beside the
    slot smooths a patch of it. A driver turns against opposite flanks.
    Keep the texture finer than the threads of the tool marks in the paint.
    """
    f=Finish(key)
    x,y=f.axis(0,f.co),f.axis(1,f.co)
    stock=f.distance(ORIGIN,f.co)
    cut=f.noise(3860.,1.68,'Fine feed',stock)
    tooth=f.noise(5910.,1.41,'Plating')
    smear=f.noise(860.,3.45,'Handling',f.board)
    R=radius*MM
    lip=f.clamp(f.absolute(y),.151*R,.326*R,1.,0.,True,'Beside slot')
    side=f.clamp(f.mul(x,y),0.,.066*R*R,0.,1.,True)
    gall=f.clamp(f.mad(tooth,.36,smear),.512,.886,0.,1.,True)
    burnish=f.mul(f.mul(side,lip),gall)
    turning=f.mad(cut,.315,f.mad(tooth,.47,f.mad(smear,.376,.4195)))
    f.tint(f.mad(burnish,.59,turning))
    satin=f.mad(smear,.355,f.mad(cut,.221,f.mad(tooth,.156,rough-.366)))
    f.link(f.clamp(f.mad(burnish,-.21,satin),.153,.67,.153,.67),f.bs.inputs['Roughness'])
    f.bump(f.mad(tooth,.42,cut),7.5,.6)
    f.layout()


def spun_trim():
    """A rolled metal edge between the finish paint and the rubber.
    Leave a bright thread on the outside, with cloudy patches inboard
    where the cleaning pad misses the foot of the bevel.
    """
    f=Finish('Spun')
    r=f.distance(ORIGIN,coord=f.co)
    pad=f.noise(134.,3.25,'Cloth pressure')
    haze=f.noise(661.,3.6,'Oxidation')
    grain=f.noise(3810.,1.8,'Roller')
    tool=f.noise(3560.,1.5,'Turning marks',r)
    skirt=f.clamp(r,.04568,.0461,1.,0.,True,'At the rubber')
    patina=f.mad(pad,.72,f.mad(haze,.54,f.mul(grain,.19)))
    cloudy=f.clamp(patina,.619,.838,0.,1.,True)
    rough=f.mad(skirt,.09,f.mad(cloudy,.202,f.mad(tool,.134,.25)))
    stock=f.mad(cloudy,-.398,f.mad(skirt,-.21,f.mad(grain,.602,.714)))
    streaks=f.noise(5760.,1.51,'Feed grooves',r)
    ridge=f.clamp(f.mad(streaks,.51,haze),.796,.977,0.,1.,True)
    stock=f.mul(stock,f.mad(ridge,-.472,1.))
    rough=f.mad(ridge,.158,rough)
    # Traces of darkened metal extending along the lip from a nick.
    for deg,span,_ in BEZEL_NICKS:
        a=radians(deg)
        d=f.distance((46.06*cos(a),46.06*sin(a),.477))
        zone=f.clamp(d,span*.0011,span*.0052,1.,0.,True)
        film=f.mul(zone,f.clamp(f.mad(grain,.39,haze),.54,.861,0.,1.,True))
        rough=f.mad(film,.142,rough)
        stock=f.mul(stock,f.mad(film,-.41,1.))
    f.tint(stock)
    f.link(rough,f.bs.inputs['Roughness'])
    f.bump(f.mad(grain,.42,tool),5.1,.49)
    f.layout()


def grip_finish(key):
    # The edge of a moulded resin wheel has been burnished by the
    # thumb. Dust and dark oil collect where the flutes become shallow.
    f=Finish(key)
    u,v,z=(f.axis(i,f.co) for i in range(3))
    rad=f.distance(ORIGIN,coord=f.multiply(f.co,(1.,1.,0.)))
    muck=f.noise(433.,3.58,'Hand grease')
    grain=f.noise(3126.,2.32,'Cellulose filler')
    draw=f.noise(1954.,2.51,'Mould marks',rad)
    blotch=f.noise(226.,3.15,'Marbled colour')
    val=f.mad(blotch,.57,f.mad(grain,.33,.556))
    gloss=f.mad(muck,.36,f.mad(grain,.19,.135))
    valley=f.clamp(f.absolute(f.offset(rad,.004676)),.000044,.00028,1.,0.,True)
    ring=f.mul(valley,f.clamp(z,.01711,.01746))
    gum=f.mul(ring,f.clamp(f.mad(blotch,.46,muck),.402,.836,.018,.64,True))
    if key=='Cellulose':
        angle=f.op('ARCTAN2',v,u)
        knurl=f.op('COSINE',f.mul(angle,N_FLUTES))
        high=f.clamp(rad,.00536,.00587,0.,1.,True)
        groove=f.mul(high,f.clamp(knurl,-.94,.51,1.,0.,True))
        dark=f.clamp(f.mad(grain,.237,muck),.48,.755,.08,.48,True)
        # A handful of grooves hold considerably more grime than
        # their neighbours, especially where two fingers oppose.
        contact=f.op('SINE',f.mad(angle,6.,-.38))
        group=f.clamp(f.mad(contact,.54,blotch),.46,.92,.0,.446,True)
        gum=f.mad(groove,f.add(dark,group),gum)
        tip=f.clamp(z,.01437,.01746,.13,1.,True)
        crest=f.mul(f.clamp(knurl,.04,.979),f.mul(high,tip))
        val=f.mad(crest,.315,val)
        gloss=f.mad(crest,-.171,gloss)
    else:
        # Pressure and the edge of the thumbnail draw an oval across
        # the cap. It fades into a polished band at the outer shoulder.
        centre=f.distance((-1.1,.82,17.93),coord=f.co)
        print_=f.clamp(f.mad(muck,.00173,centre),.00245,.00525,1.,0.,True)
        rim=f.clamp(rad,.00491,.00527,0.,1.,True)
        val=f.mad(rim,.21,f.mad(print_,-.127,val))
        gloss=f.mad(rim,-.133,f.mad(print_,-.201,gloss))
        # Interrupted thumbnail nick with a pale lip.
        axis=f.mad(u,-.467,v)
        a=f.clamp(f.absolute(f.offset(axis,-.00156)),.000031,.000147,1.,0.,True)
        span=f.clamp(f.distance((.591,-1.29,17.87),f.co),.00072,.00222,1.,0.,True)
        score=f.mul(f.mul(a,span),f.clamp(grain,.192,.616))
        val=f.mad(score,-.461,val)
        gum=f.mad(score,.29,gum)
    val=f.mul(val,f.mad(gum,-.903,1.))
    amt=f.mad(gum,.235,gloss)
    f.link(f.clamp(amt,.158,.718,.158,.718),f.bs.inputs['Roughness'])
    f.link(f.clamp(f.mad(gum,.41,gloss),.17,.534,.141,.446,True),f.bs.inputs['Coat Roughness'])
    f.tint(val)
    f.bump(f.mad(draw,.48,grain),14.5,.519)
    f.layout()


def patina(spindle):
    enamel('Sheared',32.,.16,.31)
    screw_finish('Bright head',CASE_HEAD_R,.351)
    screw_finish('Case head',CASE_HEAD_R,.385)
    screw_finish('Old retainer',RETAINER_R,.421)
    screw_finish('Retainer',RETAINER_R,.356)
    turned('Satin',.357,2.7)
    turned('Eyelet',.298,5.5)
    turned('Dished head',.323,12.3)
    turned('Spindle',.279,10.6)
    turned('Bronze',.372,7.6)
    turned('Rolled edge',.337,5.4)
    enamel('Lip',17.,.4,.36)
    turned('Burnished',.374,5.8)
    spun_trim()
    enamel('Paint',33.,.47,.61,True)
    enamel('Diecast',34.,.4,.32)
    enamel('Undercoat',38.)
    turned('Steel',.342,1.6)
    turned('Parkerised',.425,3.4)
    turned('Oxide',.32,8.4)
    turned('Bluing',.355,1.5)
    grip_finish('Cellulose')
    grip_finish('Polished')
    enamel('Rubber',22.,.42,.51)
    enamel('Gum',27.,.81,.63)
    enamel('Sleek',2.,.56,.65)
    enamel('Fluff',13.,.79,.45)
    dial_finish(spindle)
    drum_finish()
    light_print()
    compound_edge('Lip',6.54)
    compound_edge('Rolled edge',3.13)
    f=Finish('Guide')
    # A thin amber edge is seen on the dark return under the glass.
    # Less light reaches the inside edge of this aged light pipe.
    z=f.axis(2,f.co)
    coat=f.noise(641.,3.01,'Ageing lacquer')
    granules=f.noise(5164.,1.78,'Fine ground edge')
    column=f.clamp(z,-.00748,-.00677,.293,1.22,True)
    edge=f.clamp(f.absolute(f.offset(z,-.006928)),.000021,.000122,.527,0.,True)
    hot=f.mul(f.add(column,edge),f.mad(guide_map(f),1.13,.17))
    texture=f.mad(granules,.667,f.mad(coat,.889,.227))
    f.tint(f.mul(hot,texture),'Emission Color')
    f.tint(f.mul(texture,column))
    f.bump(granules,10.,.38)
    f.layout()


def prints(f,rim,grain):
    # Two incomplete touches outside the cloth's reach, one beside the
    # adjuster, the other at the opposite edge where the instrument was
    # lifted out. Use only the ridge density from the CC0 plate. The
    # central field and the reading are completely clear of these traces.
    img=bpy.data.images.load(assets.path('acg_fingerprints009','opacity'),check_existing=False)
    img.colorspace_settings.name='Non-Color'
    img.name='MACH_Skin_oil'
    img.pack()
    u,v=f.axis(0,f.co),f.axis(1,f.co)
    oil=0.
    for x,y,rot,scale,i,j,strength in (
            (-40.43,8.77,-.93,.078,.154,.901,.65),
            (29.45,-31.37,.521,.079,.364,.366,.83)):
        du,dv=f.offset(u,x*.001),f.offset(v,y*.001)
        uv=f.new('CombineXYZ','Thumb')
        ux=f.mad(du,cos(rot)/scale,f.mad(dv,sin(rot)/scale,i))
        vy=f.mad(dv,cos(rot)/scale,f.mad(du,-sin(rot)/scale,j))
        f.link(ux,uv.inputs[0])
        f.link(vy,uv.inputs[1])
        tex=f.new('TexImage','Traces of skin oil')
        tex.image=img
        f.link(uv.outputs[0],tex.inputs['Vector'])
        pressure=f.clamp(f.distance((x,y,0.),f.co),.00137,.00639,strength,0.,True)
        activity=f.clamp(f.mad(grain,.00029,rim),.03767,.04385,.0,1.,True)
        oil=f.mad(f.mul(pressure,activity),tex.outputs[0],oil)
    return oil


def wipe(f,gl,mix):
    """A cloth has left a little haze at the outside of its sweep. Bend
    a dry wipe mask with the stroke and break it down close to the seal.
    The mask changes roughness and scattered light, never the glass normal.
    """
    r=f.distance((*WIPE_CENTRE,0.))
    u=f.mad(r,13.61,-.078)
    tang=f.mad(f.axis(0),-.68,f.mul(f.axis(1),.733))
    v=f.mad(tang,9.68,.57)
    uv=f.new('CombineXYZ','Arc length')
    f.link(u,uv.inputs[0])
    f.link(v,uv.inputs[1])
    photo=f.new('TexImage','Wipe density')
    img=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
    img.colorspace_settings.name='Non-Color'
    img.name='MACH_Cloth_residue'
    img.pack()
    photo.image=img
    f.link(uv.outputs[0],photo.inputs['Vector'])
    # A single pass along the lower left. A hand span on the far side of
    # the pane is clean. Even the near side fades out before the toe.
    broken=f.noise(252,4.1,'Pressure')
    drift=f.mad(broken,.00064,r)
    crescent=f.mul(f.clamp(drift,.024,.040,0.,1.,True),
                   f.clamp(drift,.041,.047,1.,0.,True))
    length=f.clamp(f.absolute(f.offset(tang,.002)),.010,.027,1.,0.,True)
    length=f.mul(length,f.clamp(f.axis(1),.004,-.006,0.,1.,True))
    crescent=f.mul(crescent,length)
    rad=f.distance(ORIGIN,coord=f.co)
    rim=f.clamp(rad,.0411,.0448,0.,.55,True)
    film=f.mad(crescent,.831,f.add(.087,rim))
    grain=f.clamp(photo.outputs[0],.024,.414,0.,1.)
    # The inner margin of the cloth leaves broken, nearly parallel traces.
    # Long fibres show mainly as a local loss in the *moving reflection*.
    # The actual pane and its specular normal are unchanged.
    lint=f.new('CombineXYZ','Along the wipe')
    f.link(f.mad(f.noise(136.,2.),.00031,r),lint.inputs[0])
    f.link(f.mul(tang,.062),lint.inputs[1])
    strands=f.noise(3460.,1.5,'Cloth weave',lint.outputs[0])
    drag=f.clamp(strands,.581,.768,0.,1.,True)
    hem=f.clamp(f.absolute(f.offset(drift,.0337)),.0004,.0046,1.,0.,True)
    fibres=f.mul(f.mul(drag,hem),f.mul(length,f.clamp(broken,.25,.61)))
    wipe_mark=f.mad(fibres,.435,f.mul(grain,film))
    oil=prints(f,rad,broken)
    # Cleaning fluid migrates to the groove, leaving a cloudy meniscus.
    silt=f.noise(1721.,2.61,'At the gasket')
    lip=f.clamp(f.mad(broken,.00076,rad),.04371,.04492,0.,1.,True)
    trace=f.mul(lip,f.clamp(f.mad(silt,.56,broken),.485,1.073,.035,.48,True))
    residue=f.add(f.mad(oil,1.64,wipe_mark),trace)
    f.link(f.mad(residue,.151,GLASS_ROUGH),gl.inputs['Roughness'])
    attenuation=f.clamp(residue,0.,1.25,GLOSS,GLOSS*.353)
    f.link(attenuation,mix.inputs[0])
    diffuse=f.new('BsdfDiffuse','Traces on the cover')
    scatter=f.mad(f.mad(oil,.54,residue),WIPE_STRENGTH,.0007)
    f.link(f.scale((.895,.939,.964),scatter),diffuse.inputs['Color'])
    combo=f.new('AddShader')
    f.link(diffuse.outputs[0],combo.inputs[1])
    f.link(mix.outputs[0],combo.inputs[0])
    return combo.outputs[0]


def cover_finish():
    m=bpy.data.materials.new('MACH_Plate_glass')
    materials['Glass']=m
    m.use_nodes=True
    f=Finish('Glass')
    f.t.nodes.remove(f.bs)
    mix=f.new('MixShader','Reflected fraction')
    mix.name='Reflected fraction'
    mix.inputs[0].default_value=GLOSS
    tr=f.new('BsdfTransparent')
    tr.inputs[0].default_value=(.967,.986,.978,1.)
    gl=f.new('BsdfAnisotropic','Single reflection')
    gl.inputs['Roughness'].default_value=GLASS_ROUGH
    gl.inputs['Color'].default_value=(1.,.99,.984,1.)
    f.link(tr.outputs[0],mix.inputs[1])
    f.link(gl.outputs[0],mix.inputs[2])
    output=wipe(f,gl,mix) if WIPE_STRENGTH else mix.outputs[0]
    f.link(output,f.t.nodes.get('Material Output').inputs[0])
    f.layout()


def housing():
    z=-base.MACH_D*1000
    solid('Instrument case',roundrect(104.,104.,9.),BACK,-52.,'Undercoat',bevel=1.1)
    front = spaced(roundrect(HALF*2, HALF*2, 3., 12),2.45)
    mount('Square chassis',front,bore(front,46.),-54.,z+2.8,'Diecast',.68)
    mount('Packing strip',front,bore(front,46.),z+2.5,z+3.2,'Rubber')
    mount('Grey frame',front,bore(front,46.),z+3.1,-2.7,'Diecast',.52)
    # Broad flats and clipped corners of the machined cover plate.
    outline=[]
    for k in range(4):
        edge=[(52.45,33.8),(52.,34.8)]
        for i in range(1,32):
            t=i/32
            relief=.813*sin(pi*t)
            edge.append((52.-17.2*t-relief,34.8+17.2*t-relief))
        edge.extend([(34.8,52.),(33.8,52.45)])
        for x,y in edge:
            a=k*pi/2
            outline.append((x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)))
    # resample long edges to keep the round opening circular
    arr=spaced(outline,.94)
    gasket=spaced(outline,2.3)
    mount('Bezel seating',gasket,bore(gasket,46.1),-3.0,-2.21,'Slot',.075)
    mount('Clipped cover',arr,bore(arr,46.25),-2.3,.55,'Paint',.23)
    bezel()


def bezel():
    # A folded lip of bare aluminium under the paint line. Add sampling at
    # two impacts to keep their torn paint and folded edge in silhouette.
    profile=[(46.82,-.75),(46.84,.466),(46.79,.56),(46.69,.639),(46.48,.695),
             (46.37,.697),(46.29,.688),(46.245,.669),(46.205,.655),
             (46.15,.611),(46.054,.524),(46.044,.508),(46.026,.498),
             (45.83,.331),(45.69,.219),(45.61,.153),(45.58,.096),(45.56,-.87)]
    bands=[0,0,0,0,0,1,1,1,2,2,3,2,2,2,2,1,1]
    angles=[tau*i/N_CASE for i in range(N_CASE)]
    for deg,span,_ in BEZEL_NICKS:
        angles.extend(radians(deg)+span*i/(46.*22) for i in range(-24,25))
    angles.sort()
    vs,ids=[],[]
    for j,(r,z) in enumerate(profile):
        for i,a in enumerate(angles):
            k=bevel_dings(a,r)
            relief=sin(215*a)*.0033+sin(23*a+.331)*.009
            d=k
            rr=r+relief+d*(.45 if j<8 else .18)
            vs.append((rr*cos(a),rr*sin(a),z-d*.76))
            if j<len(bands):
                damaged=k>.021
                ids.append((2 if j<8 else 4) if damaged else bands[j])
    make('Alloy chamfer',vs,stripfaces(len(angles),len(profile)),
         ['Paint','Steel','Spun','Bluing','Sheared'],indices=ids,smooth=True)
    # rubber is slightly proud of the glass at the compressed seat
    def squeeze(i,a,r,z):
        return .025*cos(a*5.1-.6)+.012*sin(a*19.)+.008*cos(a*43.)
    lathe('Seal',[(45.77,-1.2),(45.77,.04),(45.67,.16),(45.49,.245),
        (45.28,.265),(45.17,.248),(45.12,.267),(45.04,.26),(44.83,.20),
        (44.71,.07),(44.65,-.08),(44.64,-.38),(44.81,-.74)],'Rubber',
        n=N_CASE,wave=squeeze)
    # Delicate stepped return below the glass. One tiny bare thread.
    lathe('Inner barrel',[(46.8,-21.),(46.8,-.49),(44.9,-.44),(44.61,-.53),
        (44.30,-.78),(44.25,-1.12),(44.29,-3.6),(44.45,-5.3),(44.3,-7.65),
        (44.24,-7.97),(44.2,-19.)],'Baffle',n=N_CASE)
    lathe('Retaining lip',[(44.6,-3.35),(44.6,-2.11),(44.38,-1.987),(44.13,-1.987),
             (44.,-2.11),(43.97,-2.19),(43.958,-2.74),(44.44,-3.02)],
             ['Bluing','Baffle','Parkerised'],n=N_CASE,bands=[1,1,0,2,0,1,1])
    lathe('Guide pipe',[(44.43,-7.78),(44.44,-6.74),(44.27,-6.67),
        (44.12,-6.80),(44.02,-7.20),(43.97,-7.58)],'Guide',n=N_CASE)


def scrape(name,path,width,rng,depth=.018,z=.55,metal='Sheared'):
    """An interrupted score with a burr of folded paint on the far side."""
    sample=trace(path,.068)
    pts=[]
    fs=[]
    ids=[]
    for i,p in enumerate(sample):
        v=(sample[min(i+1,len(sample)-1)]-sample[max(i-1,0)]).normalized()
        normal=Vector((v.y,-v.x))
        t=i/(len(sample)-1)
        w=width*(.62+.19*sin(t*19.2)+.26*rng.random())*sin(.002+3.135*t)**.6
        bias=normal*rng.uniform(-.039,.057)*width
        h=depth*(.52+rng.uniform(-.43,.34)+.57*sin(.2+t*16.))
        if width<.064 and len(sample)>42:
            # A slip lifts and skips before biting in again.
            h-=depth*(.88 if .238<t<.294 or .598<t<.676 else 0.)
            if t>.808: h*=.43
        for across,height in ((-1.22,-depth),(-.75,h),(-.40,h*.34),(.52,h*.42),(.84,.72*h+.11*depth),(1.1,-depth)):
            q=p+normal*(across*w)+bias
            pts.append((*q,z+height))
        if i:
            a=(i-1)*6
            for j,m in enumerate((0,1,2,3,0)):
                b=a+j
                fs.append((b,b+1,b+7,b+6))
                ids.append(m)
    # A lip of old, pale ground coat torn up beside a deeper score.
    for i in range(1,len(sample)):
        k=i*5-5
        flake=sin(.481*i)+.57*cos(1.82*i)+.46*sin(.136*i)
        if flake>.16 and metal=='Sheared':
            ids[k+1]=4
            if flake>.875:
                ids[k+2]=4
    make(name,pts,fs,['Undercoat','Parkerised',metal,'Satin','Ground coat'],smooth=True,indices=ids)


def scratches():
    rng=random.Random(SEED+240)
    scrape('Screwdriver skip', [(-49.41,-18.55),(-49.54,-17.4,-49.87,-17.24,-49.6,-16.3)],
             .136,rng)
    scrape('Screwdriver bruise', [(-21.26,-46.92),(-21.91,-46.55),(-22.07,-46.32),(-22.44,-46.19)],
             .183,rng,.026)
    scrape('Score along clip',[(-48.20,-31.93),(-47.47,-34.58,-42.61,-38.17,-39.11,-40.33)],
             .056,rng,.011)
    scrape('Second pass',[(-47.34,-34.36),(-46.89,-35.75,-44.64,-37.45,-41.87,-39.56)],
             .037,rng,.009,metal='Undercoat')
    for deg,span,h in BEZEL_NICKS:
        if h<.1: continue
        a=radians(deg)
        pts=[(r*cos(a+b/46),r*sin(a+b/46)) for r,b in ((46.38,-.94*span),(46.63,-.15*span),
              (46.81,.13*span),(46.94,.07*span),(47.+h,-.17*span))]
        scrape('Nick in the face paint',pts,span*.37,rng,.044)
    # A crescent of ground coat in the protected lower corner.
    scrape('Rubbed lip',[(-46.95,-38.59),(-46.45,-38.93,-46.11,-39.46,-45.96,-39.52)],
           .163,rng,.034)
    # Small scuffs beside the scores and under the setting knob.
    for x,y,a,dist in ((-49.67,-18.26,1.868,1.45),(-48.77,-35.37,-.885,1.30),
                       (-45.92,-36.01,-.685,1.75),(-41.5,-38.27,-.51,1.02),
                       (43.84,-26.56,-2.37,1.83),(42.8,-27.01,-2.11,1.23)):
        vec=Vector((cos(a),sin(a)))
        p=Vector((x,y))
        scrape('Handling mark',[tuple(p),tuple(p+vec*dist)],rng.uniform(.025,.054),
               rng,.018,metal='Undercoat')


def deposits():
    """Three larger trapped fragments and fine grit collected along the
    tongue of the gasket. Bright grains are sparse and mostly below 0.1 mm."""
    rng=random.Random(SEED+15)
    vs,fs,ids=[],[],[]
    def fleck(u,v,d,size,width,height,turn,mat,n=8):
        k=len(vs)
        for level,z in ((.76,-.87),(1.,-.03),(.56,.69)):
            for i in range(n):
                a=tau*i/n
                s=rng.uniform(.68,1.18)*level
                x,y=s*size*cos(a),s*width*sin(a)
                vs.append((u+x*cos(turn)-y*sin(turn),v+x*sin(turn)+y*cos(turn),
                           d+height*(z+rng.uniform(-.18,.18))))
        fs.extend(tuple(j+k for j in p) for p in stripfaces(n,3))
        fs.append(tuple(k+i for i in range(2*n,3*n)))
        ids.extend([mat]*(2*n+1))
    for deg,l,w in GASKET_FLECKS:
        a=radians(deg)
        fleck(44.59*cos(a),44.59*sin(a),-.061,l,w,.11,a+1.29,1)
        for i in range(9):
            b=a+rng.uniform(-.024,.023)
            r=rng.uniform(44.25,44.59)
            fleck(r*cos(b),r*sin(b),-.036,rng.uniform(.023,.087),.036,.05,b+1.58,0,5)
    for i in range(N_GRIT):
        a=radians(rng.triangular(154.,345.,231.))
        r=44.64-rng.expovariate(1.7)
        z=-.084*max(0.,(r-43.63))
        s=.016+.075*rng.random()**4
        fleck(r*cos(a),r*sin(a),z,s,s*.5,s*.61,a+rng.random()*pi,
              rng.choice((0,2,2,2,0)),5)
    for i in range(N_MOTES):
        # individual particles on the cover, fewest over the wiped centre
        a=rng.uniform(0,tau)
        r=42.72*rng.uniform(.04,1.)**.4
        s=.015+.049*rng.random()**5
        fleck(r*cos(a),r*sin(a),s*.31,s*1.22,s*.69,s*.53,rng.random()*pi,
              rng.choice((0,0,0,2,1)),5)
    if WIPE_STRENGTH:
        for deg,r,count in WIPE_ENDS:
            for j in range(count):
                a=radians(deg)-rng.uniform(-.007,.009)*j
                d=r+rng.uniform(-.073,.11)*j
                s=rng.uniform(.043,.094)/(1.+j*.56)
                fleck(WIPE_CENTRE[0]+d*cos(a),WIPE_CENTRE[1]+d*sin(a),s*.23,s*1.39,s*.7,s*.58,
                      a+1.62+rng.uniform(-.47,.35),0 if j else 1,7)
    # A few coarser fragments from the matting and brown residue settling
    # in the V of the gasket. Density rises sharply in the lower quadrant.
    for i in range(54):
        a=radians(rng.uniform(147.,185.) if i<16 else rng.triangular(187.,345.,262.))
        r=44.57-rng.expovariate(.38 if i%4==0 else 1.57)
        if r<34.: continue
        z=glass_roll(r)
        s=rng.uniform(.032,.126)
        fleck(r*cos(a),r*sin(a),z+s*.17,s,rng.uniform(.022,.058),
              s*.609,a+rng.uniform(.9,2.22),rng.choice((0,0,2,2,1)),7)
    for i in range(219):
        a=radians(rng.triangular(145.,337.,247.))
        r=44.56-rng.expovariate(6.81)
        s=rng.uniform(.013,.065)
        fleck(r*cos(a),r*sin(a),glass_roll(r)+s*.131,s*1.75,s*.72,
              s*.53,a+rng.uniform(1.045,1.985),rng.choice((2,2,2,3,3,3,0)),5)
    make('Trapped particles',vs,fs,['Dust','Chalk','Grime','Gum'],indices=ids,smooth=True)
    cover_traces()


def glass_roll(r):
    # Keep individual grains and lint embedded in the curved lip.
    profile=((43.46,0.),(43.76,-.006),(44.14,-.029),(44.43,-.064),(44.59,-.108),
             (44.72,-.153),(RGLASS,-.219))
    if r<=43.46: return 0.
    for (a,h),(b,z) in zip(profile,profile[1:]):
        if r<=b: return h+(z-h)*(r-a)/(b-a)
    return -.219


def cover_traces():
    # At 30 pixels/mm a 30-micron tool score is just legible in
    # reflection. Taper these with their pressure and pick out a few
    # bright broken edges, not a drawn line across the instrument.
    rng=random.Random(SEED+795)
    for k,(pt,reach,radius,extent,width) in enumerate((
            ((2.7,3.85),161.7,44.31,12.59,.026),
            ((2.7,3.85),163.4,44.54,5.46,.014),
            ((-4.26,-4.1),236.57,33.12,11.63,.019))):
        pts,fs,ids=[],[],[]
        n=round(radius*radians(extent)*16)
        for i in range(n+1):
            t=i/n
            a=radians(reach+extent*t)
            w=width*(.31+.65*sin(pi*t))*rng.uniform(.46,1.12)
            r=radius+.045*sin(7.53*t+.62*k)+rng.uniform(-.005,.005)
            for ofs,h in ((-1.,-.005),(-.51,.006),(.21,.0043),(.53,-.007)):
                x=pt[0]+(r+w*ofs)*cos(a)
                y=pt[1]+(r+w*ofs)*sin(a)
                pts.append((x,y,glass_roll(hypot(x,y))+h))
            if not i: continue
            factor=.55+.16*sin(t*16.+k)+.37*cos(t*27.+.39*k)+.085*sin(t*101.)
            if factor<.32 or rng.random()<.082: continue
            for j,style in enumerate((0,1,2)):
                b=(i-1)*4+j
                fs.append((b,b+1,b+5,b+4))
                ids.append(2 if factor<.62 else style)
        make('Cleaning sleek',pts,fs,['Graphite','Sleek','Gum'],indices=ids,smooth=True)

    # Short cotton snags in the compressed seal. One end is trapped
    # under the rubber, the other unravels onto the edge of the glass.
    for a,length,w,phase in ((168.4,2.19,.022,.84),(195.9,.975,.023,2.13),
                             (249.4,1.23,.027,-1.97),(279.6,2.23,.019,4.56),
                             (332.,1.67,.015,1.22)):
        pts,fs,ids=[],[],[]
        n=round(length*28)
        for i in range(n+1):
            t=i/n
            theta=radians(a)+length*(t-.136)*.0221
            r=44.72-.506*t+.108*sin(7.31*t+phase)+.081*cos(8.96*t+phase)
            r+=.014*sin(42.*t)
            h=glass_roll(r)+.013+.047*sin(9.*t+phase)**2*sin(pi*t)
            rad=w*(.67+.23*sin(t*21.+phase)+rng.uniform(-.21,.24))*(1.-t**7)
            for j in range(6):
                phi=tau*j/6
                rr=r+cos(phi)*rad
                pts.append((rr*cos(theta),rr*sin(theta),h+sin(phi)*rad))
            if i:
                for j in range(6):
                    b=(i-1)*6+j
                    c=(i-1)*6+(j+1)%6
                    fs.append((b,b+6,c+6,c))
                    ids.append(0 if sin(12.*t+phase)>.25 else 1)
        make('Cotton filament',pts,fs,['Fluff','Grime'],smooth=True,indices=ids)


def optic():
    # A single continuous sheet; no second reflection off the back.
    n=N_CASE
    prof=[(42.8,0.),(43.46,0.),(43.76,-.006),(44.14,-.029),(44.43,-.064),
          (44.59,-.108),(44.72,-.153),(RGLASS,-.219)]
    pts=[(r*cos(i*tau/n),r*sin(i*tau/n),z) for r,z in prof for i in range(n)]
    fs=stripfaces(n,len(prof),True)
    fs.append(tuple(range(n)))
    make('Cover',pts,fs,'Glass',smooth=True)


def slotted(name,at,r,angle,metal,parent=None,sec=46,wear=False):
    """Two crown halves with a real slot cut through the dome.
    Edges roll a little into the slot. A slipped tool can take the oxide off.
    The base plane is the surface of the piece being fastened."""
    x,y,z=at
    cap(name+' bed',r,z-.021*r,z+.105*r,'Slot' if parent else 'Saw cut',(x,y),sec*2,0.,parent)
    pts,fs,ids=[],[],[]
    width=.137
    if parent is not None:
        # The slot in the little arbor screw was tightened once after
        # balancing. Give the loaded edges enough stations to show the
        # narrow raised lip left by the blade and its broken chamfer.
        shape=[(1.,.085),(.997,.156),(.979,.196),(.953,.224),(.923,.245),
               (.881,.269),(.847,.286),(.806,.300),(.775,.311),(.726,.323),
               (.690,.332),(.651,.339),(.593,.346),(.549,.35),(.465,.355),
               (.383,.36),(.28,.363),(.22,.364)]
    else:
        # A small lip raised on the tool side, flatter across the crown.
        # The central screw on the moving arbor is a different, domed type.
        shape=[(1.,.085),(.997,.156),(.979,.203),(.955,.239),(.929,.263),
               (.894,.278),(.839,.298),(.798,.310),(.744,.32),(.682,.329),
               (.588,.336),(.457,.342),(.345,.345),(.229,.346)]
    for sign in (-1,1):
        k=len(pts)
        for row,(radius,height) in enumerate(shape):
            start=math.asin(width/radius)
            gap=math.asin((width+.042)/radius)
            for i in range(sec+1):
                u=min(i,sec-i)
                a=(start if not u else (start*.75+gap*.25 if u==1 else
                        gap+(pi-2*gap)*(u-2)/(sec-4)))
                if i>sec//2: a=pi-a
                nick=0.
                if parent is None and wear and i<4 and row in (3,4,5):
                    nick=(.037,.028,.006,0.)[i]
                if parent is None and wear and i>=sec-3 and row in (4,5,6) and sign<0:
                    nick=(.021,.014,.006,-.003)[sec-i]
                lift=height if row==0 else height-(.031,.008,0.)[min(u,2)]-nick
                dy=0.
                if parent is not None and wear:
                    # Opposite corners take the torque. A shallower
                    # scrape catches the edge of the reverse flank.
                    if i<5:
                        press=max(0.,1.-((radius-(.74 if sign<0 else .68))/.209)**2)
                        press*=.82+.12*sin(row*3.75+sign)+.08*cos(row*8.49)
                        dy=press*(.067,.069,.067,.041,.012)[i]
                        lift+=press*(-.068,-.037,.019,.026,.009)[i]
                    elif u<3 and sign<0:
                        press=max(0.,1.-((radius-.864)/.106)**2)
                        dy=press*(.019,.023,.012)[u]
                        lift+=press*(-.043,-.013,.006)[u]
                if parent is None and wear and i<4 and 3<=row<=10:
                    # The outside corner of a flat blade bit here. Cut into
                    # this lip, pushing out a small burr at the back of it.
                    crush=(.06,.48,.75,.97,.39,.29,.16,.04)[row-3]
                    crush*=.91 if sign<0 else .68
                    lift+=crush*(-.041,-.013,.021,.004)[i]
                    dy=crush*(.026,.032,.018,.004)[i]
                pts.append((sign*r*radius*cos(a),sign*r*(radius*sin(a)+dy),r*lift))
        for row in range(len(shape)-1):
            a=k+row*(sec+1)
            for i in range(sec):
                b=a+i
                fs.append((b,b+1,b+sec+2,b+sec+1))
                if parent is not None:
                    rubbed=(row in (6,7,8,9,10,11,12) and i<2) or (row in (8,10) and i==2)
                    rubbed|=sign<0 and 4<=row<=6 and i>=sec-2
                else:
                    rubbed=(row in (3,4,5,6,7,8) and i<2) or (row in (5,6) and i==2)
                ids.append(2 if wear and rubbed else (1 if row==0 else 0))
        tip=k+(len(shape)-1)*(sec+1)
        fs.append(tuple(range(tip,tip+sec+1)))
        ids.append(0)
        # Vertical tool cut. Separate normals keep the bottom in shadow.
        ends=([k+j*(sec+1) for j in range(len(shape))]+
              [k+sec+j*(sec+1) for j in reversed(range(len(shape)))])
        if parent is not None:
            # The broach leaves a tapered wall. Its polished first cut
            # picks up a trace of the light along one side of the slot.
            a=len(pts)
            for idx in ends:
                px,py,pz=pts[idx]
                pts.extend([(px,py,pz),(px,sign*.122*r,max(.098*r,pz-.076)),
                            (px,sign*.104*r,.094*r)])
            for i in range(len(ends)-1):
                b=a+3*i
                fs.extend([(b,b+3,b+4,b+1),(b+1,b+4,b+5,b+2)])
                gleam=i in (5,6,7,8,10,11) or (sign<0 and i in (28,29,30))
                ids.extend([4 if gleam else 2,3])
            continue
        a=len(pts)
        for idx in ends:
            p=pts[idx]
            pts.extend([p,(p[0],p[1],.094*r)])
        for i in range(len(ends)-1):
            b=a+2*i
            fs.append((b,b+2,b+3,b+1))
            ids.append(3)
    finishes=[metal,'Parkerised','Satin','Saw cut']
    if parent is not None:
        finishes.append('Burnished')
    ob=make(name,pts,fs,finishes,at,parent=parent,smooth=True,indices=ids)
    ob.rotation_euler.z=angle
    return ob


def screws():
    # The film still shows corner screws below the clipped plate. The
    # recently disturbed one on the lower left is noticeably brighter.
    assert len(SLOTS)==N_MOUNTS+N_RETAINERS
    for i,(x,y) in enumerate(MOUNT_POSITIONS+RETAINER_POSITIONS):
        big=i<N_MOUNTS
        z=-2.69 if big else .552
        r=CASE_HEAD_R if big else RETAINER_R
        # Washer sizes are set by the bore. The replacement bolt has
        # a flatter shoulder and marginally wider head.
        r*=(.974,1.,1.029,.982,1.021,1.013,.994,.982,1.012,.991)[i]
        metal='Bright head' if i==2 else ('Case head' if big else ('Old retainer' if i==5 else 'Retainer'))
        a=SLOTS[i]
        lathe('Seat',[(r*s,z+r*h) for s,h in
              ((1.23,-.07),(1.23,.01),(1.205,.038),(1.14,.077),(1.091,.092),
               (1.057,.093),(1.022,.070),(.977,.064),(.931,.063))],
              ['Slot','Parkerised','Satin' if i==2 else 'Steel'],
              (x,y,0),72,bands=[0,0,1,1,2,2,0,0])
        slotted('Case bolt' if big else 'Retaining screw',(x,y,z+.047*r),r,a,metal,
                wear=i in (2,5,6),sec=82)


def knob():
    x,y=KNOB
    at=(x,y,0.)
    lathe('Setting socket',[(8.42,-3.01),(8.42,.32),(8.4,.61),(8.34,.7),(7.84,1.07),(7.62,1.21),
        (6.72,1.25),(6.54,1.09),(6.44,.81),(6.1,.72),(6.0,.6)],
        ['Bluing','Slot','Parkerised'],at,144,bands=[0,1,1,0,0,2,2,1,1,1])
    cap('Escutcheon foot',8.36,-2.89,.492,'Bluing',KNOB,128,.142)
    lathe('Boss',[(6.62,.15),(6.61,3.04),(6.48,3.26),(6.26,3.40),(5.18,3.46),
                  (4.83,3.17),(3.68,3.22)],['Steel','Nickel','Slot'],at,
                  bands=[0,0,1,0,1,2])
    cap('Adjuster spindle',3.78,2.7,10.63,'Nickel',KNOB,100,.22)
    lathe('Friction ring',[(4.17,5.47),(5.51,5.49),(5.67,5.68),(5.68,6.73),
                           (5.51,6.93),(5.51,7.04),(5.73,7.31),(5.6,8.66)],
                            ['Rubber','Steel'],at,bands=[0,0,0,0,1,1,0])
    def knurl(i,a,r,z):
        # Flutes taper into the mould parting line. One edge near the
        # thumb and two below it have small flats from handling.
        o=.264*cos(a*N_FLUTES)-.061*cos(2*a*N_FLUTES)
        o*=max(0,min(1,(r-5.47)*2.6))*(.932+.068*cos(a*3.)+.09*sin(a*7.-.43))
        d=.028*sin(2.*a+.52)+.012*cos(a*27.)
        for centre,sz,level,slope in ((.471,.081,15.43,.252),
                                     (1.09,.105,16.31,.249),(5.96,.112,14.47,.134)):
            wear=max(0,1.-((a-centre)/sz)**2)
            d-=slope*wear*max(0.,min(1.,(z-level)*1.58))*max(0.,o+.14)*2.67
        return o+d
    lathe('Celadon thumbwheel',[(3.,7.71),(5.3,7.71),(5.57,7.81),(5.95,8.33),
         (6.,8.86),(6.01,13.84),(6.,15.17),(6.,16.18),(6.,16.54),(5.94,16.83),
         (5.77,17.24),(5.50,17.49),(5.22,17.66)],
         'Cellulose',at,n=12*N_FLUTES,wave=knurl)
    lathe('Polished crown',[(5.55,17.28),(5.52,17.49),(5.25,17.69),(4.95,17.74),
                    (4.81,17.7),(4.70,17.60),(4.64,17.568),(4.54,17.59),(4.36,17.71),
                    (4.11,17.77),(3.57,17.83),(2.13,17.91),(.69,17.95),(.12,17.96)],
                    ['Polished','Cellulose'],at,144,bands=[0,0,0,0,1,1,1,1,0,0,0,0,0])
    cap('Mould pip',.20,17.82,17.958,'Cellulose',KNOB,32,.018)
    # A fine unpolished mould line lies just below the crown.
    lathe('Parting bead',[(5.51,17.402),(5.59,17.46),(5.56,17.498),(5.453,17.496)],
          ['Cellulose','Polished'],at,196,bands=[0,1,0])


def spaced(outline, step):
    arr=[]
    for p,q in zip(outline, outline[1:]+outline[:1]):
        n=max(1,round(hypot(q[0]-p[0],q[1]-p[1])/step))
        arr.extend([(p[0]+(q[0]-p[0])*i/n,p[1]+(q[1]-p[1])*i/n) for i in range(n)])
    return arr


def dial_plate():
    # Project each point on the eccentric opening to the ID of the case.
    x,y,w,h=WINDOW
    hole=spaced(roundrect(w+.23,h+.23,.73,15,(x,y)),.069)
    out=[]
    for u,v in hole:
        a,b=u-x,v-y
        d=(a*a+b*b)
        k=(x*a+y*b)
        t=(sqrt(k*k+d*(44.45**2-x*x-y*y))-k)/d
        out.append((x+t*a,y+t*b))
    mount('Matte dial',out,hole,CARD-.33,CARD,'Lacquer')
    prof=[(1.8,1.42,-.045),(1.71,1.38,.071),(1.60,1.27,.128),(1.36,1.18,.196),
          (.83,.98,.21),(.62,.92,.199),(.31,.82,.136),(.012,.69,-.113),(-.15,.625,-.30),
          (-.20,.58,-.46),(-.19,.58,-.62)]
    vs=[]
    # Interpolate a few isolated tool impressions along the swaged
    # frame. Keep its rolled edges straight between the impressions.
    rng=random.Random(SEED+17)
    waviness=[rng.uniform(-.014,.014) for i in range(53)]
    def edge_height(u,v):
        def sample(t):
            k=math.floor(t)
            s=t-k
            a=waviness[k%len(waviness)]
            b=waviness[(k+1)%len(waviness)]
            return a+(b-a)*s*s*(3.-2.*s)
        t=.678*u+.849*v
        return sample(t)+.346*sample(2.047*t)+.092*sample(5.1*t)
    for row,(e,r,d) in enumerate(prof):
        rect=roundrect(w+e,h+e,r,12,(x,y))
        loop=[]
        for i,(p,q) in enumerate(zip(rect,rect[1:]+rect[:1])):
            k=round(w/.194) if i in (12,38) else (round(h/.195) if i in (25,51) else 1)
            loop.extend((p[0]+(q[0]-p[0])*t/k,p[1]+(q[1]-p[1])*t/k) for t in range(k))
        for i,(u,v) in enumerate(loop):
            along=u-x
            defect=max(0.,1.-((along-6.12)/1.27)**2) if v<y-4.8 else .0
            undulation=edge_height(u,v)
            wear=undulation*min(1.,row*.34)-defect*.037
            vs.append((u+.006*cos(2.364*v),v+wear*.43,CARD+d+wear))
    n=len(loop)
    mids=[i for i in (0,0,0,0,1,1,4,2,3,3) for j in range(n)]
    for j,(u,v) in enumerate(loop):
        # One interrupted thread of bright metal at the dressed edge.
        if v<y-4.71 and (5.46<(u-x)<5.78 or 5.95<(u-x)<6.53 or 6.84<(u-x)<6.99):
            mids[5*n+j]=5
        if v>y+4.65 and -10.2<(u-x)<-8.5 and sin(10.72*u)>.12:
            mids[4*n+j]=4
    make('Counter mask',vs,stripfaces(n,len(prof)),
         ['Bluing','Steel','Parkerised','Slot','Inner bevel','Burnished'],smooth=True,indices=mids)
    cap('Light trap',44.34,CARD-38.5,CARD-37.0,'Slot',bevel=.4)


# Working drawings for the screen-printed lettering. Units are hundredths
# of cap height. Two coordinates mean a line, six mean a cubic Bezier.
# Windings are set by stamp(), first path is the outside of the letter.
CUTS={
'0':[
    [(0,50),(26,50,36,35,36,4),(36,-4),(36,-34,26,-50,0,-50),
        (-26,-50,-36,-34,-36,-4),(-36,4),(-36,35,-26,50,0,50)],
    [(0,36),(16,36,21,26,21,4),(21,-4),(21,-26,16,-36,0,-36),
        (-16,-36,-21,-26,-21,-4),(-21,4),(-21,26,-16,36,0,36)]],
'1':[
    [(-20,33),(-1,49),(11,49),(11,-49),(-4,-49),(-4,28),(-20,16),(-20,33)]],
'2':[
    [(-36,19),(-35.4,38.5,-20.6,50,0,50),(20.6,50,35,39,35,21.5),
     (35,6,27,-1,7,-12),(-12,-22.45,-17.7,-26,-19,-35),
     (36,-35),(36,-49),(-36,-49),(-36,-45),(-36,-23,-26,-13,0,1),
     (14.3,8.7,20,13,20,21.5),(20,30.8,12.3,36,0,36),(-12.3,36,-20.4,29,-21,19),(-36,19)]],
'3':[
    [(-35,21),(-34,41,-20,50,0,50),(22,50,34,39,34,23),(34,11,29,5,22,2),
     (30,0,36,-8,36,-21),(36,-40,21,-50,0,-50),(-24,-50,-35,-39,-36,-19),
     (-21,-19),(-19,-31,-13,-36,0,-36),(14,-36,21,-31,21,-20),(21,-9,14,-5,0,-5),
     (-9,-5),(-9,9),(0,9),(13,9,19,12,19,23),(19,31,12,36,0,36),
     (-12,36,-20,32,-21,21),(-35,21)]],
'4':[
    [(9,49),(27,49),(27,-9),(39,-9),(39,-23),(27,-23),(27,-49),(12,-49),
     (12,-23),(-38,-23),(-38,-9),(9,49)],
    [(-20,-9),(12,-9),(12,30),(-20,-9)]],
'5':[
    [(-31,49),(33,49),(33,35),(-18,35),(-20,11),(-15,15,-8,17,1,17),
     (23,17,36,5,36,-15),(36,-37,23,-50,0,-50),(-21,-50,-33,-40,-36,-25),
     (-21,-22),(-18,-32,-11,-36,0,-36),(14,-36,21,-29,21,-16),
     (21,-3,13,4,0,4),(-10,4,-15,1,-21,-6),(-35,-5),(-31,49)]],
'6':[
    [(34,28),(19,24),(17,32,11,36,2,36),(-14,36,-21,26,-21,7),
     (-15,13,-8,16,1,16),(23,16,36,4,36,-16),(36,-37,23,-50,1,-50),
     (-25,-50,-36,-36,-36,-5),(-36,4),(-36,35,-23,50,2,50),(19,50,31,42,34,28)],
    [(0,3),(13,3,21,-4,21,-16),(21,-29,14,-36,1,-36),
     (-12,-36,-20,-29,-20,-16),(-20,-4,-13,3,0,3)]],
'7':[
    [(-34,49),(35,49),(35,35),(15,15,0,-19,-2,-49),(-19,-49),
     (-17,-21,-2,15,16,35),(-34,35),(-34,49)]],
'8':[
    [(0,50),(21,50,34,40,34,23),(34,12,30,6,22,2),(31,-2,36,-9,36,-21),
     (36,-39,23,-50,0,-50),(-23,-50,-36,-39,-36,-21),(-36,-9,-31,-2,-22,2),
     (-30,6,-34,12,-34,23),(-34,40,-21,50,0,50)],
    [(0,36),(13,36,19,31,19,22),(19,13,13,8,0,8),(-13,8,-19,13,-19,22),(-19,31,-13,36,0,36)],
    [(0,-5),(14,-5,21,-10,21,-20),(21,-30,14,-36,0,-36),(-14,-36,-21,-30,-21,-20),(-21,-10,-14,-5,0,-5)]],
'M':[
    [(-44,-49),(-44,49),(-25,49),(0,-6),(25,49),(44,49),(44,-49),(30,-49),
     (30,27),(5,-27),(-5,-27),(-30,27),(-30,-49),(-44,-49)]],
'a':[
    [(-31,4),(-29,19,-17,26,1,26),(22,26,31,18,31,1),(31,-36),
     (31,-42,32,-45,34,-49),(20,-49),(18,-43),(13,-48,6,-50,-5,-50),
     (-23,-50,-33,-42,-33,-28),(-33,-12,-23,-6,-3,-4),(12,-2,17,0,17,4),
     (17,12,9,14,0,14),(-9,14,-16,11,-17,3),(-31,4)],
    [(17,-11),(11,-14,1,-14,-7,-16),(-14,-17,-19,-20,-19,-27),
     (-19,-34,-14,-38,-4,-38),(9,-38,17,-32,17,-22),(17,-11)]],
'c':[
    [(33,2),(19,0),(16,10,11,14,1,14),(-13,14,-20,4,-20,-12),(-20,-28,-13,-38,1,-38),
     (11,-38,17,-34,20,-23),(34,-25),(31,-41,19,-50,1,-50),
     (-21,-50,-34,-37,-34,-12),(-34,13,-21,26,1,26),(18,26,29,18,33,2)]],
'h':[
    [(-30,49),(-16,49),(-16,17),(-10,23,-3,26,6,26),(22,26,30,17,30,1),
     (30,-49),(16,-49),(16,-1),(16,9,12,13,3,13),(-9,13,-16,6,-16,-7),
     (-16,-49),(-30,-49),(-30,49)]],
'.':[
    [(0,8.6),(5,8.6,8.6,5,8.6,0),(8.6,-5,5,-8.6,0,-8.6),
     (-5,-8.6,-8.6,-5,-8.6,0),(-8.6,5,-5,8.6,0,8.6)]]
}
CUTS['9']=[[tuple(-v for v in row) for row in path] for path in CUTS['6']]


def trace(path, pitch):
    pts=[Vector(path[0])]
    for t in path[1:]:
        p=pts[-1]
        if len(t)==2:
            q=Vector(t)
            steps=max(1,round((p-q).length/pitch))
            pts.extend(p.lerp(q,i/steps) for i in range(1,steps+1))
        else:
            b,c,d=Vector(t[:2]),Vector(t[2:4]),Vector(t[4:])
            steps=max(4,round(((p-b).length+(b-c).length+(c-d).length)*.88/pitch))
            for i in range(1,steps+1):
                u=i/steps
                pts.append(p*(1-u)**3+3*b*u*(1-u)**2+3*c*u*u*(1-u)+d*u**3)
    return pts[:-1]


def stamp(vs,fs,mids,letters,lift,thickness=.046,feather=False,rng=None,chips=()):
    """Developed contours to a printed film of pigment.

    The sheet is cut parallel to the axis at each vertex so even a wide
    stroke or a long straight sits flush on a moving drum. Slight spread
    on drying. The yellow binder shows through along the shoulder.
    """
    edges=[]
    levels=set()
    for ic,ring in enumerate(letters):
        is_ccw = sum(p.x*q.y-p.y*q.x for p,q in zip(ring,ring[1:]+ring[:1]))>0
        if is_ccw!= (ic==0):
            ring.reverse()
        rim=[]
        for i,p in enumerate(ring):
            a,b=ring[i-1],ring[(i+1)%len(ring)]
            tangent=((p-a).normalized()+(b-p).normalized()).normalized()
            normal=Vector((tangent.y,-tangent.x))
            v=rng.uniform(-.012,.012) if rng else 0.
            if ic==0:
                for at,width,depth in chips:
                    # Shallow nibbles where screen emulsion lifted. Use
                    # distance along the outer contour, preserving corners.
                    t=(i/len(ring)-at)*len(ring)/width
                    if abs(t)<1.:
                        v-=depth*sqrt(1.-t*t)*(.8+.42*rng.random())
            if feather:
                # Slight bleed follows the mesh of the screen. A few
                # pinpricks are longer than the general edge variation.
                v+=.008*sin(19.5*p.x+13.64*p.y)+rng.uniform(-.007,.007)
                if rng.random()<.019:
                    v+=rng.uniform(-.037,.039)
            pt=p+v*normal
            rim.append(pt)
            # narrow meniscus outside the design line
            vs.extend((lift(*pt,0),lift(*(pt+(.033+v*.27)*normal),-thickness*.34),
                       lift(*(pt+.050*normal),-thickness)))
        start=len(vs)-3*len(ring)
        for i,p in enumerate(rim):
            a=start+i*3
            b=start+((i+1)%len(ring))*3
            fs.extend(((a+1,b+1,b,a),(a+2,b+2,b+1,a+1)))
            mids.extend((1,2))
            q=rim[(i+1)%len(rim)]
            if abs(p.y-q.y)<1e-9: continue
            if p.y>q.y: p,q=q,p
            levels.update((p.y,q.y))
            edges.append((p.y,q.y,p.x,(q.x-p.x)/(q.y-p.y)))
    # Scan the interior by contour events, including holes in 0, 4 and 6.
    levels=sorted(levels)
    edges.sort(reverse=True)
    active=[]
    for y0,y1 in zip(levels,levels[1:]):
        active=[e for e in active if e[1]>y0]
        while edges and edges[-1][0]<=y0:
            active.append(edges.pop())
        if y1-y0<2.e-6: continue
        spans=sorted([(x+s*(y0-y),x+s*(y1-y)) for y,_,x,s in active],key=lambda a:sum(a))
        for (a,b),(c,d) in zip(spans[::2],spans[1::2]):
            k=len(vs)
            vs.append(lift(a,y0,0))
            if c-a>1.e-7: vs.append(lift(c,y0,0))
            vs.append(lift(d,y1,0))
            if d-b>1.e-7: vs.append(lift(b,y1,0))
            if len(vs)-k<3: continue
            fs.append(tuple(range(k,len(vs))))
            mids.append(0)


def varnish(obj,values):
    attr=obj.data.attributes.new(name='MACH_varnish',type='FLOAT',domain='FACE')
    attr.data.foreach_set('value',values)
    return obj


def lettering(name,letters,height,ink,at,width=1.,radius=None,parent=None):
    vs,fs,mids,batches=[],[],[],[]
    def lift(x,y,z):
        if radius:
            t=y/radius
            return (x,(radius+z)*sin(t),(radius+z)*cos(t))
        return (x,y,z)
    for ch,mid,cy in letters:
        active=not radius or abs(cy)<radius*.91
        step=(INDEX_PITCH if ch=='2' and not radius else PRINT_PITCH) if active else .40
        rng=random.Random(SEED+int(cy*100)+ord(ch))
        cuts=[[Vector((mid+p.x*width*height*.01,cy+p.y*height*.01))
               for p in trace(path,100*step/height)] for path in CUTS[ch]]
        flaw=()
        if abs(cy)<.01:
            if ch=='2': flaw=((.167,2.63,.090),(.838,1.32,.082))
            elif ch=='0' and radius: flaw=((.458,1.81,.073),)
            elif ch=='5' and radius: flaw=((.238,2.18,.109),(.83,1.73,.069))
            elif ch=='a': flaw=((.743,2.24,.094),)
        stamp(vs,fs,mids,cuts,lift,.068,feather=(
            (ch=='2' and not radius) or (ch=='5' and radius and not cy) or ch=='M'),rng=rng,chips=flaw)
        age=rng.uniform(.28,.94)
        if radius:
            age=.86 if ink=='OldInk' else (.53 if ch=='2' else .17)
        batches.extend([age]*(len(mids)-len(batches)))
    return varnish(make(name,vs,fs,[ink,'Binder','Side'],at,parent=parent,indices=mids),batches)


def scale():
    # 0.05 divisions. Clear radius to the *inside* edge of each short mark
    # is 40.50 mm. Leave a fine line of black to the tip at exact register.
    rng=random.Random(SEED+917)
    verts,faces,mids,batches=[],[],[],[]
    # Register the complete print ring 0.028 mm clockwise at the
    # short marks. This compensates the last 0.07 mm of tip clearance
    # seen obliquely, with all 0.05 intervals unchanged.
    register=.028/40.5
    for tick in range(SCALE[0],SCALE[1]+1):
        a=base.mach_angle(tick/20)+register
        u,v=sin(a),cos(a)
        major=tick%10==0
        fine=tick%2==1
        r0=37.23 if major else (40.50 if fine else 38.8)
        thick=(.788 if major else (.359 if fine else .518))+rng.uniform(-.018,.017)
        if tick in (38,44): thick*=1.036
        r1=43.03+rng.uniform(-.036,.036)
        # Keep the stopped end of the short graduations in register.
        shape=spaced(roundrect(thick,r1-r0,.056,4,(0,(r0+r1)*.5)),.143)
        def lift(x,r,z):
            return (u*r+v*x,v*r-u*x,ZERO+z)
        cuts=[[Vector(p) for p in shape]]
        first=len(mids)
        blemish={34:(.083,1.65,.097),38:(.439,1.45,.121),
                 42:(.917,1.37,.136),45:(.686,1.48,.079)}.get(tick)
        stamp(verts,faces,mids,cuts,lift,thickness=.064,rng=rng,chips=(blemish,) if blemish else ())
        age=.12 if tick in (38,44) else rng.uniform(.26,.94)
        batches.extend([age]*(len(mids)-first))
        for j in range(first,len(mids)):
            if mids[j]==0 and fine:
                mids[j]=3
    varnish(make('Twentieths',verts,faces,['Scale','Binder','Side','Hairline'],indices=mids),batches)
    for val,text in DIAL_NUMBERS:
        a=base.mach_angle(val)+register
        r=32.62 if len(text)==1 else 31.79
        if text=='1.5':
            letters=[('1',-2.62,0),('.',-1.01,-2.17),('5',1.83,0)]
        elif text=='0.5':
            letters=[('0',-2.71,0),('.',0.,-2.17),('5',2.71,0)]
        else:
            letters=[(text,0,0)]
        lettering('Graduation '+text,letters,5.08,'Scale',(r*sin(a),r*cos(a),ZERO),.976)
    lettering('Unit',[('M',-5.04,0),('a',-1.24,0),('c',2.01,0),('h',5.29,0)],
              4.30,'Legend',(7.52,-14.26,ZERO),.945)


def drums():
    x,y,w,h=WINDOW
    r=WHEEL_R
    z=CARD-.97-r
    pivot=None
    for j,(cx,ww,read) in enumerate(BARRELS):
        wheel=part(('Units','Tenths','Hundredths')[j],at=(x+cx,y,z))
        shell='Drum' if j==1 else 'Wheel'
        b=ww*.5
        rim=lathe('Counter barrel',[(r-.6,-b),(r-.236,-b),(r-.115,-b+.042),
             (r-.037,-b+.129),(r,-b+.278),(r,b-.278),(r-.037,b-.129),
             (r-.115,b-.042),(r-.236,b),(r-.6,b)], [shell,'Parkerised','Slot'], n=288,
             parent=wheel,bands=[2,1,0,0,0,0,0,1,2])
        rim.rotation_euler.y = pi*.5
        # Slight mismatch in the two seated stops. The last index is
        # calibrated separately and always follows the indication.
        if j<2: wheel.rotation_euler.x=(.183,-.122)[j]/r
        # Rolled wheel shoulders. A glint of turned metal is exposed on
        # the inboard edge at the last two wheels, recessed from the print.
        s=(-1.,1.,-1.)[j]
        def profile(d,h):
            return (r+h, s*(b-d))
        flute=lathe('Rim of reel',[profile(d,h) for d,h in
                  ((.035,-.129),(.102,-.040),(.128,-.019),(.164,-.008),
                   (.199,-.011),(.221,-.029),(.26,-.034))],
                  ['Steel','Burnished','Oxide','Bluing'],n=148,
                  bands=[2,0,1,0,3,3],parent=wheel,reverse=s>0)
        flute.rotation_euler.y=pi*.5
        letters=[(str(i),0,r*tau*(i-read)/N_DIGITS) for i in range(N_DIGITS)]
        lettering('Numerals',letters,7.56,'OldInk' if j==1 else 'Ink',ORIGIN,.946,
                  radius=r+.057,parent=wheel)
        if j==N_DRUMS-1:
            pivot=wheel
    # Centre-height decimal stays fixed as the register turns.
    solid('Divider',roundrect(1.48,h+.19,.09),CARD-3.8,CARD-.54,'Slot',(x-3.94,y,0),.053)
    solid('Decimal bridge',roundrect(1.74,h+.15,.12),CARD-.64,CARD-.024,'IndexBridge',(x-3.62,y,0),.063)
    # Rolled bead and two dark, peened pins keep the fixed
    # radix bridge in front of the spinning rims.
    for i in (-1,1):
        ax=x-3.62+.019*i
        ay=y+(3.82 if i>0 else -3.95)
        cap('Bridge stud seat',.315,CARD-.075,CARD-.007,'Slot',(ax,ay),36,.011)
        cap('Bridge stud',.225,CARD-.027,CARD+.091,'Eyelet',(ax,ay),36,.048)
        cap('Centre punch',.067,CARD+.074,CARD+.094,'Parkerised',(ax-.024,ay+.011),16,0)
    lathe('Raised pip seat',[(.832,-.068),(.83,-.011),(.79,.016),(.725,.027)],
          ['Bluing','Burnished'],(x-3.62,y,CARD),64,bands=[0,0,1])
    cap('Decimal',.734,CARD-.04,ZERO+.026,'Ink',(x-3.62,y),64,.044)
    return pivot


def pointer():
    spindle=part('Indication')
    # The top line of the raked hand goes exactly through pointer_depth.
    # Rolled white paint, a cut edge and an unpainted back. Keep the nose
    # of the hand clear of the applied paint on the scale even at 2.05.
    stations=[(0.,1.121),(4.2,1.112),(6.,1.086),(19.2,.759),(29.,.552),
              (35.95,.388),(37.7,.266),(39.64,.096),(40.13,.04),(base.TIP_R*1000,.012)]
    # A phosphor-filled trough with a rolled return along each edge.
    # A tall shoulder on the shadow side exposes a fine line of alloy.
    section=[(-1.,-.71),(-1.,-.56),(-.992,-.39),(-.971,-.259),
             (-.902,-.173),(-.817,-.156),(-.776,-.169),(-.731,-.106),
             (-.55,-.046),(-.173,0.),(.172,0.),(.613,-.031),
             (.777,-.079),(.831,-.147),(.869,-.203),(.941,-.175),
             (.981,-.219),(1.,-.371),(1.,-.82),(.938,-.99),(-.91,-.99)]
    bands=[2,3,3,4,1,1,0,0,0,0,0,0,0,1,1,4,3,2,2,2,2]
    # Real paint runs slightly thin in places on the sheared edges.
    # Preserve the sight line and the profile of the supporting stock.
    rng=random.Random(SEED+844)
    segments=[]
    for (r1,w1),(r2,w2) in zip(stations,stations[1:]):
        n=max(1,round((r2-r1)/.098))
        segments.extend([(r1+(r2-r1)*i/n,w1+(w2-w1)*i/n) for i in range(n)])
    stations=segments+stations[-1:]
    vs,ids=[],[]
    for along,w in stations:
        z=1000*base.pointer_depth(along*MM)
        t=min(.413,.76*(z-ZERO),w*1.7)
        l,r=(rng.uniform(-.018,.016) for _ in range(2))
        # A 2 mm scrape at the right edge where the retaining tab
        # was folded with pliers. Paint thins out to a ragged tip.
        chip=max(0.,1.-((along-6.663)/1.05)**2)*rng.uniform(.45,1.09)
        for u,dz in section:
            bleed=(l if u<0 else r)*min(1.,w*1.77) if .69<abs(u)<1. else 0.
            if -.976<u<-.41:
                bleed+=chip*.136*(1.-abs(u+.712)*2.7)
                dz-=chip*.072
            vs.append((u*w+bleed,along,z+dz*t))
        row=bands.copy()
        if chip>.122:
            row[4]=5
            row[5]=4 if chip<.45 else 5
            if chip>.46: row[6]=1
        if along>39.95:
            for i in (3,4,5,13,14,15,16): row[i]=0
        ids.extend(row)
    n=len(section)
    fs=stripfaces(n,len(stations))+[tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))]
    make('White hand',vs,fs,['Blade','Lip','Bluing','Side','Rolled edge','Satin'],parent=spindle,
         indices=ids[:-n]+[2,1],smooth=True)
    heel(spindle)
    balance(spindle)
    bearing(spindle)
    return spindle


def heel(spindle):
    """Rolled tabs on the shoe of the blade. The back follows the rake.
    A single swaged lip at the arbor covers the first fraction of a mm.
    """
    def z(y):
        return 1000*base.pointer_depth(y*MM)
    path=[(-1.53,3.52),(1.53,3.52),(1.42,4.21),(1.29,4.57),
          (1.22,4.68),(-1.22,4.68),(-1.29,4.57),(-1.42,4.21)]
    vs=[(x,y,z(y)+dz) for dz in (-.49,.154) for x,y in path]
    n=len(path)
    fs=stripfaces(n,2)+[tuple(reversed(range(n))),tuple(range(n,n*2))]
    make('Heel clamp',vs,fs,'Oxide',bevel=.089,parent=spindle)
    # Narrow lozenge of worked metal on each side of the blade.
    sections=((4.21,1.41,.09),(4.47,1.362,.116),(4.75,1.29,.09),
              (5.03,1.246,.053),(5.29,1.203,.024),(5.69,1.14,-.036))
    for sign in (-1,1):
        vs=[]
        for y,w,h in sections:
            vs.extend((sign*x,y,z(y)+dh) for x,dh in
                      ((.997,-.36),(.997,h-.05),(1.027,h),(w-.055,h+.008),
                       (w-.012,h-.019),(w,h-.077),(w,-.337),(w-.033,-.386)))
        fs=stripfaces(8,len(sections),sign<0)
        fs.append(tuple(range(len(vs)-8,len(vs)))[::sign])
        make('Folded edge',vs,fs,['Bluing','Steel','Satin'],parent=spindle,
             smooth=True,indices=[0,1,1,2,1,0,0,0]*(len(sections)-1)+[1])


def balance(spindle):
    # Blued counterweight. Only two small arcs catch the coaming lamp.
    path=[(-1.22,-12.40),(1.22,-12.40),(1.61,-12.18),(1.79,-11.77),
          (1.81,-9.86),(1.49,-9.37),(1.33,-8.90),(1.33,-5.21),(2.23,-3.44),
          (2.23,.16),(-2.23,.16),(-2.23,-3.44),(-1.33,-5.21),(-1.33,-8.90),
          (-1.49,-9.37),(-1.81,-9.86),(-1.79,-11.77),(-1.61,-12.18)]
    solid('Balance arm',path,-6.19,-5.50,'Bluing',bevel=.133,parent=spindle)
    cap('Balance bob',1.92,-6.83,-5.72,'Parkerised',(0,-10.88),72,.16,spindle)
    cap('Balance collar',1.11,-5.64,-5.42,'Slot',(0,-10.88),64,.076,spindle)
    cap('Peened stud',.863,-5.44,-5.18,'Oxide',(0,-10.88),64,.115,spindle)
    lathe('Peening',[(.79,-5.238),(.692,-5.155),(.484,-5.121),(.321,-5.137),(.269,-5.196)],
          ['Oxide','Steel','Parkerised'],(0,-10.88,0),72,bands=[0,1,0,2],parent=spindle)
    cap('Peening pit',.324,-5.218,-5.166,'Slot',(.019,-10.88),48,.013,spindle)


def bearing(spindle):
    cap('Ferrule',3.51,-7.86,-6.3,'Bluing',bevel=.22)
    cap('Shoulder washer',4.15,-6.39,-6.06,'Parkerised',bevel=.085,parent=spindle)
    lathe('Arbor',[(4.16,-5.97),(4.25,-5.87),(4.26,-5.33),(4.21,-5.19),
        (4.09,-5.06),(4.05,-4.58),(4.00,-4.34),(3.91,-4.10),(3.71,-3.953),
        (3.636,-3.913),(3.601,-3.938),(3.58,-3.985),(3.518,-3.981),(3.481,-3.894),
        (3.33,-3.856),(3.22,-3.88),(3.19,-3.99),(3.14,-4.02),(3.058,-3.898),
        (2.975,-3.811),(2.927,-3.805),(2.875,-3.849),(2.849,-3.826),
        (2.807,-3.793),(2.32,-3.76),(2.18,-3.778),(2.08,-3.89),(1.69,-3.99)],
        ['Oxide','Bluing','Slot','Spindle','Satin','Bronze'],n=172,
        bands=[0,0,3,3,1,0,3,3,0,0,1,2,4,0,0,2,2,0,4,3,0,0,3,3,3,4,2],parent=spindle)
    cap('Arbor bush',1.97,-4.22,-3.77,'Parkerised',bevel=.105,parent=spindle)
    lathe('Phosphor bronze sleeve',[(2.059,-3.944),(2.022,-3.79),(1.943,-3.742),
           (1.889,-3.764),(1.818,-3.856)],['Bluing','Bronze','Oxide'],n=128,
           bands=[0,1,1,2],parent=spindle)
    slotted('Pin screw',(0.,0.,-3.854),1.736,.754,'Dished head',parent=spindle,sec=86,wear=True)
    for sign in (-1,1):
        pos=(2.49*sign,-.88*sign)
        cap('Pin spanner recess',.305,-3.96,-3.755,'Slot',pos,40,.047,spindle)
        lathe('Spanner chamfer',[(.369,-3.789),(.355,-3.748),(.311,-3.728),
              (.294,-3.732),(.257,-3.755)],['Steel','Oxide'],(*pos,0.),
              n=48,bands=[1,1,0,0],parent=spindle)


def correction(hand, drum):
    # A simple local angle is continuous through seven o'clock. No Euler
    # decomposition around an oblique world axis is required.
    for f,v in base.MACH_VALUES:
        hand.rotation_euler.z=-base.mach_angle(v)
        hand.keyframe_insert('rotation_euler',index=2,frame=f)
    angle=hand.animation_data.action.fcurves[0]
    # The long blade shows a little compliance when the movement loads
    # and when each detent releases. Sample the nominal curve first.
    # Preserve every authored stop, particularly exact register at 43.
    keys=base.MACH_VALUES
    nominal=[(f,angle.evaluate(f)) for f in range(keys[0][0],keys[-1][0]+1)]
    axle=drum.location.x
    for f,a in nominal:
        interval=next((l,h) for (l,_),(h,_) in zip(keys,keys[1:]) if l<=f<=h)
        t=(f-interval[0])/(interval[1]-interval[0])
        load=sin(pi*t)**2
        impulse=0.
        for beat,force in ((20,.021),(35,.041),(57,.039),(71,.023)):
            lag=f-beat
            if lag>0:
                impulse+=force*math.exp(-lag/3.56)*sin(1.67*lag)
        # About one pixel of travel at the toe, well below a scale line.
        flex=.016*sin(1.206*f+.538)+.012*cos(1.738*f-.647)+impulse
        hand.rotation_euler.z=a+radians(flex*load)
        hand.keyframe_insert('rotation_euler',index=2,frame=f)
        v=.5-hand.rotation_euler.z/base.mach_angle(1.5)
        reading=base.drum_reading(v)
        drum.rotation_euler.x=(reading-2.05)*tau*10
        drum.keyframe_insert('rotation_euler',index=0,frame=f)
        # A slight thrust along the shaft as each tooth engages the pawl.
        # 0.215 mm between rims. Even under load >0.16 mm remains clear.
        phase=(reading-2.04)*100.
        travel=sin(phase*pi)**2
        flank=.061 if phase<=1. else -.042
        drum.location.x=axle+MM*travel*(flank+.012*sin(phase*tau+.96))
        drum.keyframe_insert('location',index=0,frame=f)
    base.s3_action(hand)
    base.s3_action(drum)


def build():
    global collection,root,materials
    collection=bpy.data.collections.new('MACH')
    bpy.context.scene.collection.children.link(collection)
    materials={}
    root=None
    root=part('Datum')
    root.location=base.dial()
    root.rotation_euler=Matrix((base.MACH_RIGHT,base.UP,base.MACH_N)).transposed().to_euler()
    finishes()
    housing()
    screws()
    knob()
    optic()
    scratches()
    deposits()
    dial_plate()
    scale()
    spindle=pointer()
    correction(spindle,drums())
    patina(spindle)
