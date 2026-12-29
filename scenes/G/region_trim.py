"""G / TRIM • 001 at 11:30, position lenses, flying controls and their seals.

Aircraft space in metres, y below is an absolute station (mirrored on write).
The shared meshes, hinge origins, lens transforms and emission strengths survive.
No light objects, drivers or handlers. S2's loss is optical and below only.
"""
from math import sin, cos, radians, pi, exp
from random import Random

import bpy
from mathutils import Vector

import base
import shared

SEED = 376073
SIDES = ((1, 'Starboard'), (-1, 'Port'))
STATIONS = base.CTRL_SPANS
HINGE = base.HINGE_X
TIP = base.TIP_START
LAMP = (base.LAMP_X, base.LAMP_Y, base.LAMP_Z)
GLASS_N, GLASS_ROWS, BEZEL_N = 64, 56, 48
HOOD_ROWS, HOOD_SECTORS = 24, 15
# Ends of each ground facet, then an angular trim, in 64ths of a turn.
LENS_FLATS = ((10,14,.21),(55,60,-.09))
GLASS_LENGTH = .154
LENS_SETBACK = .0155
# Tested against the chase pair. S1 stays below this sector at peak bank.
# At frame 57 dot(view, horizontal starboard) spans .10035 to .10660
# across the two permitted chase boxes. Allow another .0002 for the
# extremities of the glass and the entrance pupil. Keep the transition
# between wide and tight below the minimum focal length of the tight gate.
GRAZE = (.10302, .10357)
BANK_DEG = (.086, .241)
APPARENT_SIZE = (336./36.,443./36.)
DEFLECTION = (0., -.207, -.584)
# Small coordinated pulse at bar 58. The outer surface lags its neighbour
# by a couple of frames in the recovery, unloading once before it settles.
FOLLOW = {2: ((19,.388),(27,.995),(35,.878),(50,.318),(62,-.042),(64,-.034)),
          3: ((19,.274),(34,.974),(50,.482),(63,-.063),(65,-.043))}
# All six hinge clearances use the same physical sections.
SEAL_STEPS, RETURN_STEPS = 80, 136
TRAP_STEPS, HEM_STEPS, SHOE_STEPS = 48, 36, 45
FIXING_N = 12
END_STEPS, RELIEF_STEPS = 32, 24
# Localised shallow flats at the lap and where the end facing was dressed.
# (x in aircraft metres, falloff in metres, change in slope)
WEAR_FLATS = ((44.798,.052,.027),(44.996,.094,-.055),
              (45.273,.132,.021),(45.524,.060,.054),
              (45.975,.135,-.048),(46.357,.084,.039),
              (46.593,.060,-.061))
SHOULDER_FIXINGS = (.171,.803)
LAP_FIXINGS = (.081,.16,.28,.408,.548,.686,.804)
TIP_JOINS = (11.87,12.27,12.60)
TIP_AFT = (11.76,12.17,12.393,12.66)
# Two serviced groups. The other heads are dirtier, with no straight slot line.
NEW_HEADS = ((2, 1), (3, 0))
# Top skin trails from specific keeper heads. (panel, span fraction, length, width)
TRAILS = ((2,.171,.58,.040), (2,.803,.404,.028), (3,.476,.62,.039))
# Splices interrupt the polished edge. A longer patch has dulled with age.
SPLICES = ((7.79,7.852), (9.28,9.362), (10.89,10.942))
DULL = (9.885,10.187)
# Polishing marks in the top varnish around the serviced seats.
ARCS = ((2,.231,.220,.251), (3,.436,.213,.228))
# Tip station, offset aft of the leading edge and the two wear radii.
TIP_RUBS = ((12.276,.531,.043,.116),(12.596,.487,.024,.133))

def item(side, part):
    return bpy.data.objects[base.JET+'.'+side+'.'+part]

def pbsdf(m):
    return m.node_tree.nodes['Principled BSDF']

def lerp(a,b,t):
    return a+(b-a)*t

def samples(a,b,n):
    return [lerp(a,b,i/n) for i in range(n+1)]

def bump(x):
    return exp(-x*x)

def middle(x,y):
    return .5*(base.Z(x,y)+base.Z(x,y,False))

def point(x,y,h=0.,top=True):
    return (x,y,base.Z(x,y,top)+(h if top else -h))

def attribute(me, name, values):
    a = me.attributes.new('TRIM_'+name,'FLOAT','POINT')
    a.data.foreach_set('value', values)

class Batch:
    """One set of static formed strips or small fittings per pivot."""
    def __init__(self, sign):
        self.sign = sign
        self.v, self.f, self.ids, self.mats, self.smooth = [],[],[],[],[]

    def strip(self, rings, slots, flip=False, cyclic=False, smooth=False, endcap=None):
        n = len(rings[0])
        k = len(self.v)
        self.v.extend((x,y*self.sign,z) for ring in rings for x,y,z in ring)
        # Quads run along the section then on to the next station.
        for j in range(len(rings)-1):
            for i in range(n if cyclic else n-1):
                a,b = k+i,k+(i+1)%n
                face = (a,b,b+n,a+n)
                self.f.append(face[::-1] if flip != (self.sign<0) else face)
                m = slots(j,i) if callable(slots) else slots[i] if isinstance(slots,(tuple,list)) else slots
                if m not in self.mats:
                    self.mats.append(m)
                self.ids.append(self.mats.index(m))
                self.smooth.append(smooth)
            k += n

        if endcap is not None:
            edge=tuple(range(k,k+n))
            self.f.append(edge[::-1] if flip!=(self.sign<0) else edge)
            if endcap not in self.mats:
                self.mats.append(endcap)
            self.ids.append(self.mats.index(endcap))
            self.smooth.append(False)

    def mesh(self, name, parent):
        if not self.v:
            return
        name = 'TRIM_'+name
        me = bpy.data.meshes.new(name)
        pivot = parent.location if parent != base.jet() else Vector()
        me.from_pydata([tuple(Vector(v)-pivot) for v in self.v],[],self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        o = bpy.data.objects.new(name,me)
        base.collection('TRIM').objects.link(o)
        o.parent = parent
        return o

class Graph(shared._Graph):
    """Extend existing materials without replacing the shared Principled node."""
    def __init__(self, mat):
        self.mat = mat
        self.tree = mat.node_tree
        self.heights = {}
    def read(self, name, col):
        n=self.node('Attribute',col,'TRIM_'+name)
        n.attribute_name='TRIM_'+name
        return n.outputs['Fac']
    def scale(self, x, span, dst, col, label=None):
        n=self.node('MapRange',col,label)
        n.interpolation_type='SMOOTHSTEP'
        return self.bind(n,[(0,x),(1,span[0]),(2,span[1]),(3,dst[0]),(4,dst[1])])
    def mix(self, f, a, b, col, label=None):
        return self.bind(self.node('MixRGB',col,label),[(0,f),(1,a),(2,b)])
    def connect(self, socket, key):
        self.tree.links.new(socket,pbsdf(self.mat).inputs[key])

def finishes():
    """Use the shared metal family. The colours of the broad fields are unchanged."""
    lib={'enamel':base.skin_material('TRIM')}
    def add(name,which,rough=None,metal=None,colour=None):
        m=shared.finish(which,'TRIM_'+name)
        p=pbsdf(m)
        if colour is not None:
            p.inputs['Base Color'].default_value=shared._linear(colour)
        if metal is not None:
            p.inputs['Metallic'].default_value=metal
        if rough is not None:
            r = p.inputs['Roughness']
            if r.is_linked:
                remap=r.links[0].from_node
                remap.inputs['To Min'].default_value=rough-.046
                remap.inputs['To Max'].default_value=rough+.046
            else:
                r.default_value=rough
        lib[name]=m
    add('lining','well',.57)
    add('gland','gasket',.51)
    add('burnished','alloy',.163,.73,'#ABACAA')
    add('tin','steel',.24,.69,'#8D908F')
    add('rub','alloy',.25,.46,'#B5B3A7')
    add('dull','seam',.48,.3,'#77756F')
    add('lap','steel',.36,.37,'#989896')
    add('flush','seam',.32,.25,'#B6B6B4')
    add('bright','chrome',.093,.51,'#ADACAB')
    add('fold','alloy',.195,.21,'#D4D3CD')
    add('nickel','chrome',.080,.69,'#C4C1B5')
    add('witness','chrome',.110,.57,'#B4B9B6')
    add('keeper','alloy',.29,.205,'#BCBDBA')
    add('shoulder','steel',.205,.43,'#AEB5B8')
    add('satin','alloy',.211,.14,'#D0CFC7')
    # Rubbed peaks and patches still holding a little lacquer. Local to the
    # elevon, so the variations follow the sliding reflection as it shortens.
    g=Graph(lib['bright'])
    uv=g.node('TexCoord',-6).outputs['Object']
    f=g.bind(g.node('TexNoise',-5),[(0,uv),('Scale',5.21),('Detail',4.1),('Roughness',.61)])
    g.connect(g.scale(f,(.32,.67),(.074,.182),-4,'Uneven burnish'),'Roughness')
    g.connect(g.scale(f,(.30,.65),(.61,.36),-3),'Metallic')
    # Narrow lands where the closing tool has taken the enamel back to
    # alloy. Use the same sky that lights the fixed wing. A shallow change
    # in bevel angle wipes out the bright thread as the seal goes into shade.
    add('lip','chrome',.089,.37,'#B9BCBA')
    g=Graph(lib['lip'])
    uv=g.node('TexCoord',-6).outputs['Object']
    f=g.bind(g.node('TexNoise',-5),[(0,uv),('Scale',12.8),('Detail',3.),('Roughness',.57)])
    g.connect(g.scale(f,(.29,.673),(.067,.145),-4,'Remains of lacquer'),'Roughness')
    g.connect(g.scale(f,(.28,.68),(.51,.26),-4),'Metallic')
    add('old','gasket',.32,.49,'#656466')
    return lib

# ----- Navigation window -------------------------------------------------

def apparent_stop(g):
    """Camera-only allowance for unresolved light around the hood on the wide.

    In perspective the radial distance on the film divided by the tangent of
    the ray angle to the optical axis gives magnification, in gate widths.
    Use the 16:9 negative even for border checks. This is a single value over
    the lens, independent of aim. No camera object reference or shot switch.
    The real lower sector and bank still have to cover the lamp.
    """
    co=g.node('TexCoord',-21,'Image scale')
    cam=co.outputs['Camera']
    lateral=g.vec('LENGTH',g.vec('MULTIPLY',cam,(1.,1.,0.),-20),None,-19)
    film=g.vec('SUBTRACT',co.outputs['Window'],(.5,.5,0.),-20)
    film=g.vec('MULTIPLY',film,(1.,9./16.,0.),-19)
    radial=g.vec('LENGTH',film,None,-18)
    depth=g.node('CameraData',-18,'Optical depth').outputs['View Z Depth']
    mag=g.math('DIVIDE',g.math('MULTIPLY',depth,radial,-17),lateral,-16)
    return g.scale(mag,APPARENT_SIZE,(-.0042,.0042),-15,'Spread from the smaller image')

def optical_cutoff(g):
    """Keep the emitter on. The lower lip vignettes the direct ray as 001 rolls.
    The angle of the actual wing supplies the time dependence in any shot.
    """
    t=g.tree
    view=t.nodes['View ray'].outputs['Incoming']
    # Base's circular field now limits the grazing effect to the underside.
    cone=t.nodes['Lens hood']
    cone.inputs[1].default_value=.01
    cone.inputs[2].default_value=.045
    cone.location=(-2600,1050)
    for j,lab in enumerate(('View ray','In lamp axes','Grazing angle')):
        t.nodes[lab].location=((-13+j)*260,1050)
    r=base.R @ Vector((0,1,0))
    up=g.node('VectorTransform',-12,'Lamp vertical')
    up.vector_type='VECTOR'
    up.convert_from='OBJECT'
    up.convert_to='WORLD'
    up.inputs[0].default_value=(0,1,0)
    bank=g.vec('DOT_PRODUCT',up.outputs[0],tuple(-r),-11)
    angle=g.vec('DOT_PRODUCT',view,tuple(r),-11)
    amt=g.scale(bank,tuple(sin(radians(a)) for a in BANK_DEG),(0.,1.),-10,'Bank across the stop')
    amt.node.interpolation_type='LINEAR'
    angle=g.math('ADD',angle,apparent_stop(g),-11)
    grazing=g.scale(angle,GRAZE,(0.,1.),-10,'Inner shoulder')
    # Sweep the shade from the inboard lip across the prismatic window.
    # At partial coverage a small crescent is still bright. No change of
    # power or secondary illumination, including the underside of the seat.
    cut=g.math('SUBTRACT',amt,g.read('lip',-10),-9)
    fraction=g.scale(cut,(.345,.655),(0.,1.),-8,'Projected hood')
    covered=g.math('MULTIPLY',fraction,grazing,-7)
    covered=g.math('MULTIPLY',covered,g.math('SUBTRACT',1.,cone.outputs[0],-8),-6)
    direct=g.node('LightPath',-7).outputs['Is Camera Ray']
    covered=g.math('MULTIPLY',covered,direct,-5)
    return g.math('SUBTRACT',1.,covered,-4)

def position_glass(nav, sign, lamp, cloud):
    """A shaded reflector behind ribbed green/red glass, cloudier by the seals."""
    attribute(nav.data,'filament',lamp)
    attribute(nav.data,'haze',cloud)
    mat=nav.data.materials[0]
    g=Graph(mat)
    p=pbsdf(mat)
    tint=tuple(p.inputs['Emission Color'].default_value)
    src=g.read('filament',-4)
    cloudy=g.read('haze',-4)
    if sign>0:
        src=g.math('MULTIPLY',src,optical_cutoff(g),-3)
        # Local Y is up. The fin looks back across the glazing, into the baffle.
        split=g.node('SeparateXYZ',-7,'Back of reflector')
        g.bind(split,[(0,g.tree.nodes['In lamp axes'].outputs[0])])
        back=g.scale(split.outputs[0],(-.86,-.12),(.273,1.),-6,'Sector glass')
        src=g.math('MULTIPLY',src,back,-2)
        transmission=g.tree.nodes['Transmission']
        transmission.location=(-420,460)
        transmission.inputs[2].default_value=(tint[0]*.46,tint[1],tint[2]*.58,1.)
        g.tree.links.new(src,transmission.inputs[0])
    else:
        g.connect(g.mix(src,(0,0,0,1),tint,-2,'Transmission'),'Emission Color')
    body = '#0D483E' if sign>0 else '#561821'
    g.connect(g.mix(cloudy,shared._linear(body),shared._linear('#82A19D' if sign>0 else '#935754'),-2),'Base Color')
    g.connect(g.scale(cloudy,(0.,1.),(.058,.279),-2),'Roughness')
    p.inputs['Coat Roughness'].default_value=.076

def reshape(o, verts, faces, mats, ids):
    m=o.data
    m.clear_geometry()
    m.from_pydata(verts,[],faces)
    m.materials.clear()
    for mat in mats:
        m.materials.append(mat)
    m.polygons.foreach_set('material_index',ids)
    m.polygons.foreach_set('use_smooth',[True]*len(faces))
    m.update()

def lens_point(u,a,radius,height,offset=-LENS_SETBACK):
    # u measured fore/aft *along* the swept leading edge. Cross section in
    # the original Nav axes. Both centreline and skirt follow the droop.
    return Vector((offset+radius*cos(a),.006-.048*u+height*sin(a),u))

def glazing_flats(nav):
    """Two ground faces reflect the real rim, including with the bulb masked."""
    me=nav.data
    creases=set()
    for first,last,adjust in LENS_FLATS:
        lo,hi=(round(i*GLASS_N/64) for i in (first,last))
        bias=(.5*(first+last)+adjust)*GLASS_N/64-.5*(lo+hi)
        creases.update((lo,hi))
        for j in range(GLASS_ROWS+1):
            k=j*GLASS_N
            def shoulder(i):
                v=me.vertices[k+i].co
                return v.lerp(me.vertices[k+i+(1 if bias>0 else -1)].co,abs(bias))
            a,b=shoulder(lo),shoulder(hi)
            me.vertices[k+lo].co=a
            me.vertices[k+hi].co=b
            for i in range(lo+1,hi):
                me.vertices[k+i].co=a.lerp(b,(i-lo)/(hi-lo))
    for edge in me.edges:
        a,b=edge.vertices
        if a%GLASS_N in creases and a%GLASS_N==b%GLASS_N:
            edge.use_edge_sharp=True
    me.update()

def lamp_clamps(sh,local,m):
    """The two nickel bands bear on shoulders, not on the glass. Each
    has a relieved edge, a compressed seal and a saddle on the return.
    Follow the upper and lower skins round the nose of the wing.
    """
    rng=Random(SEED+492)
    for d in (-1,1):
        rings=[]
        for u,w,h in ((.0839,.0375,.0251),(.0849,.0387,.0261),
                      (.0863,.0386,.0268),(.0894,.0384,.0265),
                      (.0943,.0369,.0248),(.0948,.0362,.0233),
                      (.0969,.0353,.0232),(.0988,.0347,.0226),
                      (.1002,.0333,.0211)):
            ring=[]
            for j in range(BEZEL_N):
                a=j*2*pi/BEZEL_N
                window=lens_point(d*u,a,w,h)
                # Small dressed flat on each shoulder of the seat.
                # Separate inclinations, so the two clamps catch different
                # parts of the rim. Fade back to the rolled edge below.
                if 7<=j<=11 and .0849<=u<=.0943:
                    k=.333 if d>0 else .320
                    dx=window.x-.0012
                    window.y=.006-.048*d*u+.02441-dx*k-1.18*dx*dx
                    window.y+=(-.039 if d>0 else .063)*d*(u-.088)
                ring.append(tuple(local(window)))
            rings.append(ring)
        def slot(j,k):
            if 1<=j<=3 and 7<=k<=10:
                return m['nickel' if d>0 else 'witness']
            if j in (2,3) and (k+3*d)%BEZEL_N in (9,10,11,12,14):
                return m['nickel']
            return m[('gland','burnished','witness','satin','tin','old','rub','lap')[j]]
        sh.strip(rings,slot,flip=d<0,cyclic=True)
        for top in (True,False):
            # The lower fixing includes the foot of the baffle. Shorten
            # the upper flange where the removable skin join comes in.
            extent=.133 if top else .159
            a,b=.091,extent
            rows=[]
            for u in samples(a,b,16):
                tail=((u-a)/(b-a))**4
                forw=.011+.008*tail
                aft=(.046 if top else .078)-.011*tail
                row=[]
                for q,h in ((forw,-.0003),(forw+.0021,.0016),
                            (forw+.004,.0022),((forw+aft)*.5,.00225),
                            (aft-.005,.0021),(aft-.003,.0016),
                            (aft-.002,.00084),(aft,.0007),(aft+.001,-.00015)):
                    x,y,_=local(Vector((-q,0,d*u)))
                    row.append(point(x,y,h,top))
                rows.append(row)
            sh.strip(rows,[m[k] for k in ('old','rub','fold','fold','witness',
                                          'burnished','old','tin')],flip=top!=(d>0))
            seats=((.111,.0315),) if top else ((.117,.046),(.142,.052))
            for u,q in seats:
                x,y,_=local(Vector((-q,0,d*u)))
                flush_head(sh,x,y,.0067,rng.uniform(0,pi),m,True,top,h=.00226)


def navigation(side,sign,m):
    """Streamlined lamp assembly. Preserve the original object axes and power."""
    nav=item(side,'Nav')
    seat=item(side,'NavSeat')
    origin=Vector((LAMP[0],sign*LAMP[1],LAMP[2]))
    frame=nav.rotation_euler.to_matrix()
    def local(p):
        return origin+frame@Vector((p.x*sign,p.y,p.z))
    def loft(obj, sections, n, mats):
        v,f,ids=[],[],[]
        inv=obj.rotation_euler.to_matrix().transposed()
        for j,(u,w,h,dx,mat) in enumerate(sections):
            for i in range(n):
                a=2*pi*i/n
                p=lens_point(u,a,w,h,dx)
                v.append(tuple(inv@(local(p)-obj.location)))
            if j:
                for i in range(n):
                    a,b=(j-1)*n+i,(j-1)*n+(i+1)%n
                    f.append((a,b,b+n,a+n)[::sign])
                    ids.append(mat)
        if obj==seat:
            k=len(v)-n
            f.extend((tuple(range(n))[::-sign],tuple(range(k,k+n))[::sign]))
            ids.extend((0,0))
        reshape(obj,v,f,mats,ids)
    # Butt seals either side of the glass sit in relieved metal shoulders.
    ends=[(-.191,.001,.001,-.025,0),(-.179,.007,.005,-.024,0),(-.157,.014,.009,-.023,0),
          (-.135,.023,.015,-.021,0),(-.110,.031,.020,-.018,0),
          (-.087,.037,.025,-LENS_SETBACK,0),(-.084,.0377,.0257,-LENS_SETBACK,1),
          (-.080,.038,.026,-LENS_SETBACK,1),(-.079,.035,.024,-LENS_SETBACK,2),
          (-.076,.035,.023,-LENS_SETBACK,2),(-.075,.029,.018,-LENS_SETBACK,2)]
    body=ends+[(.075,.029,.018,-LENS_SETBACK,2)]
    for a,b in zip(ends[::-1],ends[-2::-1]):
        body.append((-b[0],*b[1:4],a[-1]))
    loft(seat,body,BEZEL_N,[m['rub'] if sign>0 else m['lap'],m['burnished'],m['lining']])
    lens,lum,haze,lip=[],[],[],[]
    for u in samples(-GLASS_LENGTH/2,GLASS_LENGTH/2,GLASS_ROWS):
        k=abs(u)/(GLASS_LENGTH/2)
        lens.append((u,.043-.008*k*k,.032-.009*k*k,-LENS_SETBACK,0))
        for i in range(GLASS_N):
            a=i*2*pi/GLASS_N
            beam=(.018+.33*bump((u+.008)/.029)+.085*bump((u-.044)/.009))
            beam+=.52*bump((u+.008)/.010)+.101*bump((u+.042)/.005)
            rib=1+.18*cos(2*pi*u/.012+a*.46)+.06*sin(a*7.4)
            rib+=.58*bump((a-1.535-1.4*u)/.121)
            rib+=.54*bump((a-5.03+1.3*u)/.19)
            if sign>0:
                # The top of the moulding shows prismatic ribs and the
                # return of the reflector through the cooler outer glass.
                crown=bump((a-1.66)/.71)
                rib*=1.+crown*(.27*sin(2*pi*u/.019+.2)+.166*cos(2*pi*u/.042))
                beam+=crown*(.115*bump((u-.031)/.0036)+.128*bump((u+.049)/.0061))
            front=.72+.25*cos(a)-.07*sin(a)
            lum.append(beam*rib*front*(1-.88*k**8))
            lip.append(max(-.325,min(.325,.403*(cos(a)-.36)+4.4*u)))
            haze.append((.043+.94*k**3.6)*(.82+.115*sin(7*a+27*u*sign)+.05*sin(33*a-64*u)))
    loft(nav,lens,GLASS_N,[nav.data.materials[0]])
    if sign>0:
        attribute(nav.data,'lip',lip)
    glazing_flats(nav)
    position_glass(nav,sign,lum,haze)
    # The metal back of the reflector rolls round into a short lower hood.
    sh=Batch(sign)
    rows=[]
    for u in samples(-GLASS_LENGTH/2+.0002,GLASS_LENGTH/2-.0002,HOOD_ROWS):
        k=(u/(GLASS_LENGTH/2))**2
        row=[]
        for a in samples(2.28,4.59,HOOD_SECTORS)+[4.65,4.69,4.706]:
            h=.0019 if a<4.63 else .0024 if a<4.70 else -.0005
            v=local(lens_point(u,a,.043-.008*k+h,.032-.009*k+h))
            row.append((v.x,sign*v.y,v.z))
        rows.append(row)
    # Enamel continues under the reflector, stopping at its metal lip.
    sh.strip(rows,[m['fold']]*HOOD_SECTORS+[m['keeper'],m['tin'],m['old']],smooth=True)
    # Burnished joint at each end of the gasket. The bezel follows the
    # lamp cover, including where the shoulder dies into the skin.
    for d in (-1,1):
        rings=[]
        for u,w,h in ((.078,.0351,.0232),(.079,.0386,.0262),(.081,.0391,.0268),
                      (.0825,.039,.02665),(.084,.038,.0258),(.087,.036,.024)):
            row=[]
            for j in range(BEZEL_N):
                a=j*2*pi/BEZEL_N
                v=local(lens_point(d*u,a,w,h))
                row.append((v.x,sign*v.y,v.z))
            rings.append(row)
        sh.strip(rings,lambda j,k:(m['old'],m['tin'],m['witness'],m['rub'],m['lap'])[j],
                 flip=d<0,cyclic=True)
    if sign>0:
        lamp_clamps(sh,local,m)
    sh.mesh(side+'.Recessed_surround',item(side,'Tip'))

# ----- Flying controls ----------------------------------------------------

def pressure(i):
    keys=dict(base.TRIM_CUE)
    keys.update(FOLLOW[i])
    keys[40]=.698 if i==2 else .856
    return sorted(keys.items())

def trim_motion(ctrl,i):
    """Local negative Y raises the folded edge. Symmetric, one pressure input."""
    if not DEFLECTION[i-1]:
        return
    for f,k in pressure(i):
        ctrl.rotation_euler.y=radians(DEFLECTION[i-1]*k)
        ctrl.keyframe_insert('rotation_euler',index=1,frame=f)

def seal_edge(y,polished=False):
    """Stepped facing of the spring seal. Projecting lip at the limit
    of the recess, with a slight flattening round each splice.
    """
    flat=sum(bump((y-.5*(a+b))/.067) for a,b in SPLICES)
    k=.409+.021*sin(y*8.15)+.009*sin(y*25.1)-.052*flat
    h=.00096-.00016*flat+.000077*sin(11.34*y)
    width=.003
    if polished and y>7.:
        # Where the fixed skin masks the low rim, the shallower flat
        # returns the blue sky. The last two leaves can see the horizon.
        width=.00428
        h+=.00051+.00015*cos(14.*y)
        if y<9.6:
            k=.109+.067*sin(8.1*y)+.028*cos(16.4*y)
            k+=.212*bump((y-8.069)/.21)+.273*bump((y-8.93)/.17)
        else:
            k=.413+.012*sin(8.13*y)+.014*sin(22.7*y)
            k-=.031*bump((y-11.314)/.171)+.055*bump((y-11.58)/.15)
        k-=.047*flat
    return ((-.011,-.0045),(-.0098,-.0012),(-.0085,-.00031),
            (-.0016-width,h-width*k),(-.0016,h),(-.0007,h+.00009),
            (.0034,h-.00027),(.0046,-.00016),(.0052,-.0027),
            (.0059,-.0064),(.011,-.005))

def hinge_channel(side,s,m):
    # Shared dark web at half-thickness stays as a light stop.
    seal=item(side,'HingeSeal')
    seal.data.materials[0]=m['lining']
    channel=Batch(s)
    for lo,hi in STATIONS:
        stations=sorted(set(samples(lo,hi,SEAL_STEPS)+[v for pair in (*SPLICES,DULL) for v in pair if lo<v<hi]))
        for top in (True,False):
            rows=[[point(HINGE+x,y,z,top) for x,z in seal_edge(y,top and s>0)] for y in stations]
            profile=('old','tin','fold','witness' if top else 'rub','rub',
                     'fold','keeper','old','gland','lining')
            def slots(j,i):
                y=(stations[j]+stations[j+1])/2
                if s>0 and top and 2<=i<=5:
                    if any(l<=y<=u for l,u in SPLICES): return m['gland' if i==3 else 'tin']
                    if DULL[0]<y<DULL[1]: return m['dull']
                    if i==3 and (7.55<y<7.89 or 8.344<y<8.49 or 9.154<y<9.49):
                        return m['nickel']
                    if i==3 and (8.05<y<8.12 or 10.25<y<10.46 or 11.013<y<11.15):
                        return m['shoulder']
                return m[profile[i]]
            channel.strip(rows,slots,flip=not top)
    if s>0:
        # Slightly different scarf lengths on each of the three seal
        # splices. Shallow joggles interrupt the polished return.
        for j,(a,b) in enumerate(SPLICES):
            for d,c in ((-1,a),(1,b)):
                rows=[]
                for t,h in ((-.002,-.00015),(-.0013,.00045),(.001,.00054),
                            (.0038,.00047),(.0055,-.00018)):
                    y=c+t*d
                    row=[]
                    for x,z in seal_edge(y,True)[1:9]:
                        row.append(point(HINGE+x,y+x*(.09-.065*j),z+h))
                    rows.append(row)
                def joint(t,k):
                    if t==0 or t==3: return m['gland']
                    if k==2 and ((d<0) != (j==2)): return m['nickel']
                    return m['tin' if j==1 else 'lap']
                channel.strip(rows,joint,flip=d<0)
    channel.mesh(side+'.Hinge_channel',seal)

def end_return(batch,i,y,m):
    """A narrow burnished bevel rolls down the outer shear edge of each panel.
    The neighbouring control intercepts progressively more rim light as it lifts.
    Slight variation in the fold and two shoulder radii soften the sky return.
    """
    rows=[]
    rng=Random(SEED+14*i+batch.sign)
    polish=0.
    for x in samples(HINGE+.012,base.TE(y)-.004,RETURN_STEPS):
        # Different washout on the two controls. The bevel catches real sky.
        k=(.2672 if i==2 else .1888)+.0032*sin((x-HINGE)*7.2)
        k+=.0023*cos(17.4*x+.92*i)+.0019*sin(32.1*x)+.0012*sin(51*x)
        k+=.012*bump((x-45.34)/.09)-.011*bump((x-46.115)/.114)
        k+=.0082*cos(13.7*x+.34*i)*sin(3.2*x)+.0048*sin(32.6*x)*sin(7.1*x)
        polish=.73*polish+rng.uniform(-.0026,.0026)
        k+=polish
        if i==2:
            # Oval wear patches fade back to the original milled shoulder.
            k+=.0065+sum(slope*bump((x-u)/radius) for u,radius,slope in WEAR_FLATS)
        if i==3:
            # Flatter lands on either side of a locally re-dressed patch.
            k+=.049*bump((x-45.39)/.127)-.044*bump((x-45.907)/.097)
            k+=.051*bump((x-46.302)/.14)-.039*bump((x-46.55)/.067)
        if batch.sign>0 and i==2:
            k+=.049-.007*bump((x-45.93)/.16)
        if batch.sign>0 and i==3:
            k+=.033+.032*(x-45.47)
        shoulder=.00295+.000045*sin(8.51*x)
        if i==2:
            shoulder+=.00021*bump((x-45.273)/.102)-.00036*bump((x-46.016)/.123)
        row=[(-.021,-.0003),(-.016,.00045),(-.0126,shoulder-.0003),(-.0119,shoulder)]
        # The flat is flanked by a pair of small bevels. This keeps a glint
        # when the camera gets a little higher or lower on the fin.
        for width,slope in ((.0007,k-.083),(.00135,k-.035),(.00630,k),(.00155,k+.033),(.0009,k+.08)):
            dy,h=row[-1]
            row.append((dy+width,h-width*slope))
        row.extend(((.0006,-.0012),(.00065,-.004),(-.001,-.005)))
        rows.append([point(x,y+dy,h) for dy,h in row])
    def slots(j,k):
        u=(j+.5)/RETURN_STEPS
        if 3<=k<=7:
            if batch.sign>0 and k==5 and i==2 and (.036<u<.142 or .322<u<.39 or .465<u<.583 or .886<u<.91):
                return m['lip']
            if i==2:
                # Short sections still showing a strip of bare polished metal.
                if .142<u<.187 or .594<u<.683 or .911<u<.954:
                    return m['lap']
                if .219<u<.315 or .696<u<.752 or .822<u<.864:
                    return m['nickel'] if 4<=k<=6 else m['witness']
            if u<.038 or .395<u<.442 or u>.966 or (i==2 and .715<u<.808):
                return m['shoulder']
            return m['bright'] if k==5 else m['witness']
        return m['flush'] if k==0 else m['rub'] if k<3 else (m['tin'],m['old'],m['gland'])[k-8]
    batch.strip(rows,slots,flip=True)

def flex_seal(ob, parent_index, other_index, anchor, remote):
    """Both leaves flex across the control cut. Follow each of the two
    hinge angles by the fraction of span across the seat. The shape keys
    store the small-angle terms, including the different pivot heights.
    The omitted second-order chord displacement stays under 0.13 mm.
    """
    basis=ob.shape_key_add(name='TRIM_Neutral',from_mix=False)
    data=ob.data.shape_keys
    data.name=ob.name+'.Flex'
    for i,sign in ((parent_index,-1),(other_index,1)):
        if i==0: # The tip is fixed.
            continue
        y=.5*sum(STATIONS[i-1])
        z0=middle(HINGE,y)
        a=radians(DEFLECTION[i-1])*sign
        key=ob.shape_key_add(name='TRIM_Elevon'+str(i),from_mix=False)
        key.slider_min=-.15
        for src,dest in zip(basis.data,key.data):
            x,y,z=src.co+ob.parent.location
            blend=max(0.,(abs(y)-anchor)/(remote-anchor))
            dest.co=src.co+Vector((z-z0,0.,HINGE-x))*(a*blend)
        for f,k in pressure(i):
            key.value=k
            key.keyframe_insert('value',frame=f)
    data.animation_data.action.name=ob.name+'.Pressure'

def side_seals(side,s,m):
    """Stepped light trap. Each leaf travels with its own side of the gap.
    No fixed piece running down the chord between two moving controls.
    """
    e2=item(side,'Elevon2')
    e3=item(side,'Elevon3')
    tip=item(side,'Tip')
    cuts=((STATIONS[1][1],STATIONS[2][0],e2,e3),
          (STATIONS[2][1],TIP,e3,tip))
    for j,(y0,y1,a,b) in enumerate(cuts):
        # The leaf on 3 goes above the opposing leaf at both cuts.
        for d,parent in enumerate((a,b)):
            upper=parent==e3
            leaf=Batch(s)
            anchor=y1 if d else y0
            edge=(y0+y1)*.5+(-.0037 if d else .0037)
            rows=[]
            for t in samples(0.,1.,TRAP_STEPS):
                row=[]
                for r,dz in ((-.23,.00096),(.29,.00095),(.76,.00055),
                             (1.,.00048),(1.,-.00083),(-.23,-.00094)):
                    q=lerp(anchor,edge,r)
                    # At the tail of the joint the tongues still overlap
                    # in plan but separate by several millimetres in height.
                    x=lerp(HINGE+.006,base.TE(q)-.0006,t)
                    row.append((x,q,middle(x,q)+(.00184 if upper else -.00184)+dz))
                rows.append(row)
            leaf.strip(rows,[m['lining'],m['gland'],m['old'],m['lining'],m['lining'],m['lining']],
                       flip=not d,cyclic=True)
            ob=leaf.mesh(side+'.Light_trap.'+str(j+1)+('.high' if upper else '.low'),parent)
            indices=(2,3) if j==0 else (3,0)
            flex_seal(ob,indices[d],indices[1-d],anchor,y0 if d else y1)

def hinge_keeper(batch,lo,hi,m):
    """Fold of the control nose, attached behind the break."""
    rows=[]
    for y in samples(lo+.003,hi-.003,SHOE_STEPS):
        rows.append([point(HINGE+x,y,h) for x,h in (
            (.008,-.006),(.0087,-.0017),(.0101,.00032),(.0125,.00127),
            (.0145,.0011),(.017,.00072),(.027,-.0003))])
    def mat(j,k):
        if k==2 and j in (4,5,8,20,22,24,31,39):
            return m['witness']
        return (m['old'],m['tin'],m['shoulder'],m['keeper'],m['lap'],m['fold'])[k]
    batch.strip(rows,mat)

# ----- Lacquer and local service history ---------------------------------

def control_masks(ctrl,i,s):
    """Recoat boundaries follow the real joints, also in a moving panel."""
    me=ctrl.data
    y0,y1=STATIONS[i-1]
    mid=(y0+y1)*.5
    # Face attribute means that a sharp line of differently aged lacquer
    # can disappear into the existing joint. No duplicated surface.
    varnish=[]
    # Spanwise tension between ribs leaves shallow undulations in the
    # reflected sky. Store the slopes, preserving the machined geometry,
    # contact with all the hardware and hard normals down the end faces.
    # Half waves of 0.25–0.54 m, up to 1.1 mm deep.
    slopes=[]
    for v in me.vertices:
        x,y,z=v.co+ctrl.location
        y=abs(y)
        a,b=x-HINGE,y-y0
        edge=min(b,y1-y,abs(y-mid),a,base.TE(y)-x)
        t=max(0.,min(1.,edge/.112))
        t=t*t*(3.-2.*t)
        if z<=middle(x,y) or s<0 or i==1: t=0.
        phase=.36*cos(4.3*b)+i*.841
        sag=.67+.24*cos(5.64*b+i*2.7)+.07*cos(19.*b)
        dx=sag*(.0128*sin(15.36*a+phase)+.0068*cos(8.86*a-1.5*b))
        dy=.0062*cos(13.42*b+.7*a)+.0077*sin(7.9*b-.55*a)
        slopes.extend((t*dx,t*dy,0.))
    a=me.attributes.new('TRIM_press','FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',slopes)
    for face in me.polygons:
        high=abs(face.center.y)>mid
        val=0.
        if i==2 and high:
            val=-.92 if s>0 else 0.
        if i==3 and not high:
            val=1. if s>0 else 0.
        varnish.append(val)
    a=me.attributes.new('TRIM_recoat','FLOAT','FACE')
    a.data.foreach_set('value',varnish)

    # Local map domains, later interpolated by Cycles. Avoid sampling or
    # projecting a texture across the gap and the bare ends of the returns.
    top,join=[],[]
    for v in me.vertices:
        x,y,z=v.co+ctrl.location
        top.append(float(z>middle(x,y)))
        # Give the shader a true metric distance to each joint. Absolute
        # station mirrors the coordinate correctly on the underside and port.
        join.append(min(abs(y)-y0, y1-abs(y), abs(abs(y)-mid),
                        x-HINGE, base.TE(y)-x))
    attribute(me,'margin',join)
    attribute(me,'top',top)
    attribute(me,'control',[1.]*len(top))

def tip_wear(tip,s):
    """Rubs at the aft corners of the two removable outer panels."""
    masks,polish=[],[]
    for v in tip.data.vertices:
        x,y,z=v.co
        y=abs(y)
        dx=x-base.LE(y)
        # Wear concentrated at the removable return and lamp
        # shoulder, feathered in the direction of the cleaning stroke.
        yc,xc,h,w=TIP_RUBS[int(s>0)]
        k=bump((y-yc-.052*(dx-xc))/h)*bump((dx-xc)/w)
        if s>0:
            # Worked crescent where the last two joint corners meet the
            # aft strip. Let each mark carry a different amount of oxide.
            d=base.TE(y)-x
            k+=.97*bump((y-12.607-.071*d)/.028)*bump((d-.025)/.052)
            k+=1.27*bump((y-12.741+.13*d)/.019)*bump((d-.085)/.102)
        # A tool lying on top can just brush round the folded edge.
        # The underside only picks up a trace of this.
        if s>0 and z<middle(x,y):
            k*=.31
        masks.append(k)
        wiped=bump((dx-.81)/.291)*(bump((y-12.282)/.078)+.6*bump((y-11.869)/.049))
        polish.append(wiped)
    attribute(tip.data,'rub',masks)
    attribute(tip.data,'buff',polish)

def service_map():
    """Three hinge trails, displaced polish beside two reset groups.
    A packed mask in pivot metres. R holds dry residue, G cleaned paint,
    B worn varnish. It has no light or camera information.
    """
    import numpy as np
    rng=Random(SEED+72)
    w,h=1536,3072
    m=np.zeros((h,w,4),dtype=np.float32)
    m[:,:,3]=1.
    x=(np.arange(w,dtype=np.float32)+.5)*(2.4/w)
    y=(np.arange(h,dtype=np.float32)+.5)*(4.8/h)+7.
    def patch(u,v,a,b):
        i,j=np.searchsorted(x,(u-a,u+a))
        k,l=np.searchsorted(y,(v-b,v+b))
        return x[None,i:j]-u,y[k:l,None]-v,m[k:l,i:j]
    def bell(d):
        return np.exp(-np.minimum(29.,d*d))
    def trace(u,v,length,radius,strength,skew):
        # One small stream. Heavier just inside the gap, with a narrow
        # thread left by the screw and a diffuse dusty trail behind it.
        a,b,p=patch(u,v,length*1.35,.12)
        q=a/length
        k=b-skew*a-.00065*np.sin(q*9.9)-.0019*np.sin(q*4.8)
        width=radius*(.47+q*.53+.14*np.sin(q*8.8))
        on=np.clip((a+.017)/.025,0.,1.)
        p[:,:,0]+=strength*on*bell(k/np.maximum(.001,width))*bell(q*1.55)
    for j,(i,v,length,width) in enumerate(TRAILS):
        yc=lerp(*STATIONS[i-1],v)
        u=.062 if j==2 else .042
        skew=(.022,-.021,.012)[j]
        trace(u,yc,length,width*1.43,(.204,.437,.396)[j],skew)
        for k in range(6-j):
            dy=rng.choice((-1,1))*(.026+rng.uniform(-.014,.011))
            trace(u+rng.uniform(.0,.013),yc+dy,
                  length*rng.uniform(.36,1.1),rng.uniform(.0022,.011),
                  rng.uniform(.082,.249),skew+rng.uniform(-.019,.019))
    # Shorter, much fainter traces from a few isolated attachments. Clean
    # space between the serviced areas is intentional.
    for i,f in ((2,.5),(3,.171),(3,.803),(2,.033),(3,.042)):
        yc=lerp(*STATIONS[i-1],f)
        trace(.044,yc+.023,rng.uniform(.23,.46),.017,.101,-.017)
    for i,v,u,r in ARCS:
        yc=lerp(*STATIONS[i-1],v)
        a,b,p=patch(u,yc,r+.08,r+.09)
        radius=np.sqrt(a*a+(b*1.12)**2)
        # Wrist strokes stop short of the adjacent hardware. Fine scores
        # follow the rag edge and lift off at different points.
        t=np.arctan2(a,b*(-1 if i==2 else 1))
        # The second swipe was made around the back of the outboard
        # clamp. Keep the wiped crest just clear of its compression seal.
        spread=bell((t+(.11 if i==2 else .19))/(.69 if i==2 else .85))
        rr=radius-r-.0017*np.sin(t*6.3)-.00077*np.cos(t*16)
        p[:,:,1]+=(.23 if i==2 else .46)*spread*bell((rr-.014)/.048)
        p[:,:,2]+=.22*spread*bell((rr+.017)/.026)
        for k in range(29):
            d=rng.uniform(-.025,.017)
            z=bell((t+rng.uniform(-.25,.28))/rng.uniform(.18,.69))
            z*=bell((rr-d+.0018*t*rng.uniform(-3.,3.))/rng.uniform(.0008,.0037))
            p[:,:,1]+=rng.uniform(.08,.38)*z
        p[:,:,0]+=.13*bell((t+.339)/.38)*bell((rr-.027)/.0046)
        if i==3:
            p[:,:,1]+=.317*bell((t+.18)/.49)*bell((rr+.017)/.0052)
            p[:,:,0]+=.186*bell((t+.11)/.64)*bell((rr+.023)/.0071)
    for i in (2,3):
        lo,hi=STATIONS[i-1]
        mid=(lo+hi)*.5
        # A fringe of old compound below the keepers. It breaks on the
        # side where the tool approached. Short wiping marks at the heel.
        for j,f in enumerate((.171,.5,.803)):
            centre=lerp(lo,hi,f)
            x0=(.145,.082,.110)[j] if i==2 else (.123,.083,.157)[j]
            a,b,p=patch(x0,centre,.165,.16)
            spread=.085 if j==1 else .043
            d=np.sqrt(((a+.037)/1.55)**2+(b*.95)**2)
            dust=bell((d-spread)/.028)*bell((a+.039)/.085)
            p[:,:,0]+=(.091+.031*(j==1))*dust
            p[:,:,2]+=.218*bell((a+.018)/.092)*bell((d-spread-.018)/.029)
            for k in (-1,1):
                p[:,:,0]+=.19*bell((b-spread*k+.028*a)/.0047)*bell((a+.032)/.071)
        # Residue disrupted at the split between adjoining panels.
        for end in (lo,mid,hi):
            a,b,p=patch(1.14,end,1.13,.087)
            acc=.5+.12*np.sin(17.2*a+end)+.33*np.cos(7.8*a-3*end)
            p[:,:,0]+=.163*acc*bell(b/.022)
        for j,u in enumerate(LAP_FIXINGS):
            xc=(base.TE(mid)-HINGE)*u
            for k,dy in enumerate((-.024,.024)):
                if (j+k)%3==1: continue
                a,b,p=patch(xc,mid+dy,.08,.048)
                p[:,:,2]+=rng.uniform(.08,.33)*bell(a/.032)*bell(b/.013)
                p[:,:,0]+=.285*bell(a/.012)*bell(b/.009)
        # Slight rub from the tool at the heel of the stress relief slit.
        xc=base.TE(mid)-HINGE-.237
        a,b,p=patch(xc,mid,.225,.104)
        p[:,:,2]+=.39*bell(a/.146)*bell((b-.012)/.034)
        p[:,:,0]+=.29*bell(a/.095)*bell((b+.013)/.014)
        for j in range(7):
            d=rng.uniform(.008,.041)*rng.choice((-1,1))
            p[:,:,1]+=rng.uniform(.18,.52)*bell((a-.031)/.105)*bell((b-d+.021*a)/.0027)
    np.clip(m,0,1,out=m)
    img=bpy.data.images.new('TRIM_Hinge_wipes',width=w,height=h,
                            alpha=False,float_buffer=False,is_data=True)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(m.ravel())
    img.update()
    img.pack()
    return img


def lacquer(m):
    """Dry directional wipe and a few fine trails pulled aft from the seal.
    Only the dedicated TRIM lacquer is adjusted, preserving its original tint.
    """
    p=pbsdf(m)
    g=Graph(m)
    original=p.inputs['Base Color'].default_value[:]
    p.location=(0,0)
    g.tree.nodes['Material Output'].location=(375,0)
    co=g.tree.nodes['Texture Coordinate']
    uv=co.outputs['Object']
    co.location=(-4350,590)
    for n in g.tree.nodes:
        if n.type=='TEX_NOISE':
            n.location=(-3700,1050)
        if n.type=='MAP_RANGE':
            n.location=(-3300,1080)
    base_r=p.inputs['Roughness'].links[0].from_socket
    def noise(axis,col,detail=3.):
        q=g.vec('MULTIPLY',uv,axis,col-1)
        return g.bind(g.node('TexNoise',col),[('Vector',q),('Scale',1.),('Detail',detail),('Roughness',.61)])
    broken=noise((6.,51.,27.),-14)
    grain=noise((2.1,4.7,3.),-14)
    swipe=g.scale(broken,(.27,.73),(.23,1.),-12,'Polishing grain')
    surface=g.read('control',-9)
    top=g.read('top',-9)
    fresh=g.read('recoat',-7)
    # The map moves on the same hinge as the paint. Only the uppers
    # of the two controls seen from the fin use the service detail.
    tex=g.node('TexImage',-14,'Dry hinge residue')
    tex.image=service_map()
    tex.extension='CLIP'
    pos=g.vec('SUBTRACT',uv,(0.,7.,0.),-16)
    pos=g.vec('MULTIPLY',pos,(1./2.4,1./4.8,0.),-15)
    rgb=g.node('SeparateXYZ',-12)
    g.bind(rgb,[(0,g.bind(tex,[(0,pos)]))])
    grainmask=g.scale(broken,(.27,.738),(.43,1.11),-11)
    dust=g.math('MULTIPLY',rgb.outputs[0],grainmask,-10)
    dust=g.math('MULTIPLY',dust,top,-8)
    arcs=g.math('MULTIPLY',rgb.outputs[1],g.math('MULTIPLY',top,swipe,-8),-7)
    scrub=g.math('MULTIPLY',top,rgb.outputs[2],-8)
    abrade=g.math('MULTIPLY',g.read('rub',-9),g.scale(broken,(.31,.74),(.06,1.),-9),-8)
    abrade=g.math('MULTIPLY',abrade,1.52,-7)
    # Near the returns, old polish holds a little oxide along the margin.
    # Dry, feathered and broken up in the direction of travel. Don't touch
    # the tip radius or break up the long horizon reflection on the nose.
    margin=g.scale(g.read('margin',-12),(.001,.087),(1.,0.),-11,'Worked edges')
    edge=g.math('MULTIPLY',margin,surface,-10)
    edge=g.math('MULTIPLY',edge,swipe,-9)
    edge=g.math('MULTIPLY',edge,g.scale(grain,(.375,.630),(1.27,.22),-10),-9)
    fleck=noise((58.1,122.,37.),-13,2.2)
    speck=g.scale(fleck,(.27,.60),(.063,-.029),-11,'Dry polish')
    speck=g.math('MULTIPLY',speck,surface,-10)
    # Tonal changes stay close to the shared white. Grey traces sit over it.
    age=g.scale(grain,(.234,.735),(.192,.002),-8)
    age=g.math('MULTIPLY',age,surface,-7)
    age=g.math('ADD',age,speck,-6)
    age=g.math('ADD',age,g.math('MULTIPLY',edge,.261,-7),-6)
    change=g.math('MULTIPLY',fresh,-.19,-6)
    factor=g.math('ADD',age,change,-5)
    c=g.mix(g.math('MAXIMUM',factor,0.,-4),original,shared._linear('#827D79'),-3,'Lacquer shade')
    # A washed-out, cooler blue-white on the more recent half panel.
    tone=g.vec('SCALE',(.024,.032,.043),fresh,-5)
    c=g.vec('ADD',c,tone,-4)
    c=g.mix(dust,c,shared._linear('#4A4039'),-2,'From the hinge')
    c=g.mix(arcs,c,shared._linear('#F8F9F6'),-2,'Wipe')
    c=g.mix(abrade,c,shared._linear('#B2B4AE'),-1,'Pale alloy')
    g.connect(c,'Base Color')
    metal=g.math('ADD',.055,g.math('MULTIPLY',abrade,.55,-3),-2)
    metal=g.math('ADD',metal,g.math('MULTIPLY',fresh,.028,-3),-1)
    g.connect(metal,'Metallic')
    r=g.math('ADD',base_r,g.math('MULTIPLY',grain,.09,-5),-4)
    patina=g.math('MULTIPLY',edge,.085,-5)
    r=g.math('ADD',r,g.math('ADD',patina,-.045,-4),-3)
    r=g.math('ADD',r,g.math('MULTIPLY',fresh,-.072,-4),-2)
    r=g.math('ADD',r,g.math('MULTIPLY',dust,.28,-3),-1)
    g.connect(r,'Roughness')
    cr=g.math('ADD',.05,g.math('MULTIPLY',fresh,-.022,-5),-4)
    cr=g.math('ADD',cr,g.math('MULTIPLY',abrade,.118,-5),-4)
    cr=g.math('ADD',cr,g.math('MULTIPLY',dust,.255,-5),-3)
    cr=g.math('ADD',cr,g.math('MULTIPLY',arcs,-.017,-4),-2)
    wiped=g.math('MULTIPLY',g.read('buff',-6),swipe,-4)
    cr=g.math('ADD',cr,g.math('MULTIPLY',wiped,.081,-3),-2)
    cr=g.math('ADD',cr,g.math('MULTIPLY',edge,.098,-3),-2)
    cr=g.math('ADD',cr,g.math('MULTIPLY',scrub,.217,-4),-1)
    g.connect(cr,'Coat Roughness')
    # The raking return is sky in the lacquer. Use a restrained glossy
    # lobe on the burnished panels. It breaks on the rolled faces at the
    # seal and follows the pressure of the underlying ribs.
    press=g.read('press',-9).node.outputs['Vector']
    tx=g.node('VectorTransform',-8,'Pressed sheet')
    tx.convert_from='OBJECT'
    tx.convert_to='WORLD'
    tx.vector_type='VECTOR'
    dp=g.bind(tx,[(0,press)])
    geo=g.node('NewGeometry',-7,'Enamel')
    # At the grazing mount the foreground of each small corrugation
    # hides its trough. Fade out the perturbation and extra reflection
    # together, so the far rim is carried by the actual airfoil normal.
    view=g.vec('DOT_PRODUCT',geo.outputs['Normal'],geo.outputs['Incoming'],-7)
    face=g.scale(view,(.16,.38),(0.,1.),-6,'Grazing occlusion')
    dp=g.vec('SCALE',dp,face,-5)
    normal=g.vec('NORMALIZE',g.vec('ADD',geo.outputs['Normal'],dp,-4),None,-3)
    g.connect(normal,'Normal')
    g.connect(normal,'Coat Normal')
    rake=g.vec('DOT_PRODUCT',normal,tuple(base.R@Vector((1.,0.,0.))),-5)
    d=g.math('ABSOLUTE',g.math('SUBTRACT',rake,.016,-4),0.,-3)
    lobe=g.scale(d,(.003,.037),(.067,.002),-2,'Reflection along the stiffeners')
    wear=g.scale(cr,(.041,.113),(1.,.18),-2,'Dull returns')
    w=g.math('MULTIPLY',top,wear,-1)
    w=g.math('MULTIPLY',w,g.scale(grain,(.28,.75),(.58,1.13),-1),0)
    w=g.math('MULTIPLY',w,g.scale(broken,(.25,.75),(.79,1.06),-1),0)
    w=g.math('MULTIPLY',w,lobe,1)
    w=g.math('ADD',w,g.math('MULTIPLY',arcs,.162,0),1)
    w=g.math('MULTIPLY',w,face,2)
    colour=g.vec('SCALE',(.76,.90,1.),w,2)
    gloss=g.bind(g.node('BsdfAnisotropic',3,'Blue in the turned skin'),[
        ('Color',colour),('Normal',normal),('Roughness',.137)])
    end=g.tree.nodes['Material Output']
    end.location=(1350,0)
    g.bind(end,[(0,g.bind(g.node('AddShader',4),[(0,p.outputs[0]),(1,gloss)]))])

# ----- Keeper plates, fixings and the aft lip ----------------------------

def flush_head(batch,x,y,r,angle,m,fresh=False,top=True,h=0.):
    """Countersunk edge, screw head and short dark drive. Conforms to the wing."""
    a0=[angle+2*pi*i/FIXING_N for i in range(FIXING_N)]
    def ring(scale,dz):
        return [point(x+r*scale*cos(a),y+r*scale*sin(a),h+dz,top) for a in a0]
    # Service heads have a wider, dressed countersink. The two bushes
    # pressed into a keeper sit higher than rivets set in the sheet.
    bush=top and h>0
    shine=m['nickel'] if fresh else m['shoulder']
    if bush and fresh:
        # A newly cut counterbore with its upper edge still unpainted.
        outer=ring(1.47,-.00023)
        land=ring(1.055,.00057)
        neck=ring(.918,.00046)
        head=ring(.662,.00100)
    else:
        outer=ring(1.47,-.00032) if bush else ring(1.17,-.0004)
        land=ring(1.13,.00049) if bush else ring(1.03,.00043)
        neck=ring(.93,.00035) if bush else ring(.85,.00041)
        head=ring(.66,.00105 if bush else .00091)
    if bush:
        face=m['burnished' if fresh else 'keeper']
    else:
        face=m['tin' if fresh else 'lap']
    c,d=cos(angle),sin(angle)
    # Same winding and segment count round the slot as round the head.
    # Fold an actual recess into the head. No separate black stroke.
    def slot(dx,dy,z):
        inner=[]
        for a in a0:
            u=dx*max(-1.,min(1.,cos(a-angle)/.8660254))
            v=dy*max(-1.,min(1.,sin(a-angle)*2.))
            inner.append(point(x+r*(c*u-d*v),y+r*(d*u+c*v),h+z,top))
        return inner
    mouth=slot(.51,.136,.00109) if bush else slot(.51,.121,.00102)
    rings=[outer,land,neck,head,mouth,slot(.49,.092,.00019)]
    # The freshly cut runout catches a sharper edge than the zinc oxide.
    if fresh and bush:
        # A newly turned land just wide enough to take a cold glint.
        # The small variations are differences in how far each was dressed.
        cut=.00026+.00011*sin(angle*2.6)
        rings[2]=ring(.938,cut)
        rings[3]=ring(.63,.00119+.00017*cos(angle))
        shine=m['nickel' if angle<1.28 else 'witness']
        face=m['lip' if angle<.91 else 'burnished']
    batch.strip(rings,lambda j,k:(shine,m['old'],shine,face,m['tin'])[j],
                cyclic=True,flip=not top,endcap=m['lining'])

def obround(batch,x,y,w,l,m,restored,top=True,inboard=False):
    """Low, radiused tab on one side of the centre lap."""
    def ring(dr,h):
        out=[]
        r=.010+dr
        for j,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            cx=x+a*(w/2-.010)
            cy=y+b*(l/2-.010)
            for k in range(4):
                t=(j+k/3)*pi/2
                out.append(point(cx+r*cos(t),cy+r*sin(t),h,top))
        return out
    # The exposed edge of one tab was dressed when the bush was changed.
    cut=(.00383 if inboard else .00419) if restored else (.00187 if inboard else .0023)
    rings=[ring(.003,-.0002),ring(.002,.00055),ring(.001,.00073),
           ring(-cut,.001905 if restored else .001691)]
    lip=m['nickel' if restored else 'witness' if inboard else 'tin'] if top else m['shoulder']
    # The small outer corner on the near pair has lost the finish
    # through handling. A slight flat on one returns a fleck of the rim.
    handled=top and batch.sign>0 and 8.<y<8.6
    if handled:
        corner=ring(.000413 if inboard else -.00044,.001691)
        first=0 if inboard else 1
        rings[-1][first:first+2]=corner[first:first+2]
    def slot(j,k):
        if handled and j==2 and k in (0,1,2):
            return m['nickel' if inboard else 'rub']
        return (m['lap'],m['old'],lip)[j]
    face='fold' if restored else 'keeper' if handled and inboard else 'flush'
    batch.strip(rings,slot,cyclic=True,flip=not top,endcap=m[face])

def pickup(batch,i,y,j,m,fresh,rng):
    """Tapered doublers over the hinge pickups. Only the upper face
    beside the fin resolves the stepped, nearly flush edge of the shoe.
    One pair of screws still has bare metal around the counterbores.
    """
    long={(2,1):.173,(2,2):.128,(3,1):.146,(3,2):.181}[i,j]
    toe=.024
    x=HINGE+(long+toe)*.5
    # A low pressed plate, full width over the hinge, half width at the heel.
    w=.049 if fresh else .046
    def ring(dr,h):
        a,b=(long-toe)*.5,w
        out=[]
        for k,(cx,cy,r) in enumerate(((a-.024,.005,.024),(-a+.011,b-.011,.011),
                                      (-a+.011,-b+.011,.011),(a-.024,-.005,.024))):
            for n in range(5):
                theta=(k+n*.25)*pi*.5
                u,v=cx+cos(theta)*(r+dr),cy+sin(theta)*(r+dr)
                out.append(point(x+u,y+v,h))
        return out
    pale=m['satin' if fresh else 'fold']
    rim=m['nickel' if fresh else 'shoulder']
    # A trace of squeezed packing under a relieved perimeter.
    rings=[ring(.0044,-.00016),ring(.0031,.00068),ring(.0009,.00072),
           ring(.0001,.00121),ring(-.0029,.00234),ring(-.005,.00247)]
    def sel(t,k):
        if t==3 and fresh and 5<=k<=12:
            return m['lip']
        return (m['keeper'],m['old'],m['tin'],rim,pale)[t]
    batch.strip(rings,sel,cyclic=True,endcap=pale)
    # The tongue is short of the fixed lip even at full pressure.
    rows=[]
    for dy in samples(-.023,.023,9):
        h=.00013*cos(57*dy)
        rows.append([point(HINGE+u,y+dy,dz+h) for u,dz in (
            (.0063,-.0048),(.0066,-.001),(.0096,.00066),(.0114,.00135),
            (.016,.00168),(.0192,.00136),(.025,.00112),(.027,.0004))])
    batch.strip(rows,[m[k] for k in ('gland','rub','lip' if fresh else 'witness',
                                      'tin','fold','shoulder','lap')])
    # Shallow pressed rib on the face between the two main bushes.
    # Forming marks stay shy of the heads, fading before the toe.
    rows=[]
    for u in samples(0.,1.,19):
        x=HINGE+lerp(.041,long-.038,u)
        depth=(.0022 if i==2 else .00187)*min(1.,u*6.,(1.-u)*4.)
        width=(.012-.004*u)*(.36+.64*min(1.,u*7.,(1.-u)*5.))
        row=[]
        for r,z in ((-1.,-.16),(-.89,.13),(-.73,.26),(-.34,.89),(-.24,1.),
                    (.26,.97),(.40,.90),(.73,.33),(.88,.14),(1.,-.16)):
            row.append(point(x,y+width*r,.00241+depth*z))
        rows.append(row)
    def rib(j,k):
        if k==6 and fresh and 4<j<12:
            return m['nickel']
        return m[('keeper','lap','satin','rub','fold','satin',
                  'witness' if fresh else 'rub','lap','keeper')[k]]
    batch.strip(rows,rib,flip=True)
    # Heel screw and two larger nose screws. The three never share a slot angle.
    flush_head(batch,HINGE+long-.023,y,.00655,rng.uniform(0,pi),m,fresh,h=.00247)
    for dy in (-.025,.025):
        flush_head(batch,HINGE+.049,y+dy,.0089,rng.uniform(0,pi),m,fresh,h=.00247)

def lap_edges(batch,i,mid,m,rng):
    """The two halves close against the factory seal. The finish wears
    back first at the mouth of the relief slot and on the raised land.
    """
    te=base.TE(mid)
    l=.276+.014*sin(4.5*mid)
    for sign in (-1,1):
        rows=[]
        for x in samples(HINGE+.09,te-l,66):
            shoulder=.00115+.00013*cos(19.48*x+mid)
            a=.0042+.00031*sin(21*x)
            rim=.0034+.0003*cos(35.4*x)
            rows.append([point(x,mid+sign*k,h) for k,h in (
                (.0027,-.00031),(a,.00052),(a+.0004,.00128),
                (a+rim,shoulder+.00056),(a+.007,.00076),(a+.012,-.00021))])
        def skin(j,k):
            if k==2 and sign==-1 and (j in range(8,15) or j in range(34,40)):
                return m['witness']
            return m[('old','tin','satin','fold','flush')[k]]
        batch.strip(rows,skin,flip=sign==1)
    # Retain the clean relieved opening. Two fasteners at the root, and
    # slightly offset smaller fixings by the fold.
    for sign in (-1,1):
        for d,r in ((l-.027,.0064),(.064+.006*sign,.0051)):
            y=mid+.028*sign
            flush_head(batch,base.TE(y)-d,y,r,rng.uniform(0,pi),m)
    # Countersinks along the neighbouring end face, heavier forward.
    lo,hi=STATIONS[i-1]
    for sign,y in ((1,lo+.036),(-1,hi-.034)):
        for u in ((.118,.185,.287,.595,.855,.94) if sign==1 else (.041,.085,.146,.358,.772,.944)):
            x=lerp(HINGE,base.TE(y),u)
            flush_head(batch,x,y+rng.uniform(-.001,.001),rng.uniform(.0043,.0063),rng.uniform(0,pi),m)


def keepers(batch,i,lo,hi,m,rng):
    """Split clamp at the joint, smaller shoulder fixings either side."""
    y0=(lo+hi)*.5
    for d in (-1,1):
        y=y0+.050*d
        new=(i,0) in NEW_HEADS and batch.sign==1
        x=HINGE+.054
        obround(batch,x,y,.055,.086,m,new,inboard=d<0)
        for dy in (-.021,.021):
            flush_head(batch,x,y+dy,.00845,rng.uniform(0,pi),m,new,h=.00191 if new else .00171)
    for j,v in enumerate(SHOULDER_FIXINGS,1):
        y=lerp(lo,hi,v)
        new=(i,j) in NEW_HEADS and batch.sign==1
        if batch.sign>0 and i>1:
            pickup(batch,i,y,j,m,new,rng)
            continue
        for dy in (-.026,.026):
            flush_head(batch,HINGE+.049,y+dy,.0079,rng.uniform(0,pi),m,new)
    # Sparse flush rivets run along the lap, not in a grid over the control.
    for j,u in enumerate(LAP_FIXINGS):
        x=lerp(HINGE,base.TE(y0),u)
        for dy in (-.024,.024):
            if (j+int(dy>0))%3==1: continue
            y=y0+dy+rng.uniform(-.0009,.0009)
            flush_head(batch,x,y,.0058,rng.uniform(0,pi),m)
    # Three heads at the termination. One on the port side has been changed.
    for dy in (-.028,0.,.028):
        y=lo+.084+dy
        flush_head(batch,HINGE+.045,y,.0067,rng.uniform(0,pi),m,dy==0. and i==3 and batch.sign<0)

def lower_keep(batch,i,lo,hi,m,rng):
    """Lower parts of the same joint. Broad, quiet panels seen nearly normal."""
    y0=(lo+hi)*.5
    # Flat retaining tabs to either side of the shared central lap.
    for d in (-1,1):
        y=y0+.056*d
        x=HINGE+.066
        obround(batch,x,y,.071,.088,m,False,False)
        for dy in (-.023,.023):
            flush_head(batch,x,y+dy,.0091,rng.uniform(0,pi),m,top=False,h=.00171)
    for y in (lo+.093,hi-.092):
        for dy in (-.025,.025):
            flush_head(batch,HINGE+.054,y+dy,.0087,rng.uniform(0,pi),m,top=False)
    if i==1:
        return
    # The outer return wraps under the panel then rolls back into the lacquer.
    # Keep soft metal against matt rubber where two adjoining controls meet.
    rows=[]
    for x in samples(HINGE+.017,base.TE(hi)-.014,48):
        shoulder=.0015+.00023*sin(12.7*x)
        row=[point(x,hi+q,h,False) for q,h in (
            (-.024,-.00029),(-.019,.00028),(-.006,.00062),
            (-.0026,shoulder),(.0004,-.0016),(.00043,-.004),(-.001,-.005))]
        rows.append(row)
    batch.strip(rows,[m['flush'],m['keeper'],m['rub'],m['burnished'],m['old'],m['gland']])

def hot_end(batch,y,m):
    """Two folded shoes on the engine-facing end. They stop at |y|=7.007,
    clear of the duct as the control rises. Run out the roll at the corner.
    """
    x0,x1=HINGE+.012,base.TE(y)-.033
    joint=lerp(x0,x1,.416)
    for a,b in ((x0,joint-.002),(joint+.002,x1)):
        rows=[]
        for x in samples(a,b,END_STEPS):
            t=(x-x0)/(x1-x0)
            w=.0109-.0022*bump((t-.415)/.018)-.0017*bump((t-1.)/.084)
            w-=.0042*bump(t/.041)
            upper=base.Z(x,y)
            lower=base.Z(x,y,False)
            # Section goes from the painted upper cheek round to the
            # turned-under lap. A recessed fold shows along the side wall.
            section=[point(x,y+dy,h) for dy,h in (
                (.029,-.0003),(.023,.0005),(.007,.0006),
                (.004,.0011),(.001,.0008),(-.002,-.0004))]
            section.extend((x,y+dy,z) for dy,z in (
                (-w*.81,upper-.0037),(-w*.87,upper-.0049),
                (-w*.60,upper-.0063),(-w*.54,lower+.0052),
                (-w*.94,lower+.0039),(-w,lower+.0015)))
            section.extend(point(x,y+dy,h,False) for dy,h in (
                (-w*.69,.0007),(.0048,.00125),(.011,.00089),(.023,-.0003)))
            rows.append(section)
        batch.strip(rows,[m[k] for k in (
            'flush','fold','rub','shoulder','tin','lap','old','tin',
            'gland','old','tin','rub','keeper','tin','fold')])

def expansion_joint(batch,mid,m):
    """Short dark opening in the last part of the joint. The two folded
    margins come up gently alongside the factory seam, then roll under.
    """
    length=.276+.014*sin(4.5*mid)
    for top in (True,False):
        for d in (-1,1):
            rows=[]
            for r in samples(0.,1.,RELIEF_STEPS):
                widen=min(1.,r*11.)**.58
                w=.0037+(.0021+.0005*d+.0012*r)*widen
                land=.002+.004*widen
                # Stop at the break in the hem. Height follows the adjoining
                # milling, so the two sides of the slot take different light.
                dz=.00092+.00023*sin(6.*r+mid*d)
                if d<0:
                    # Burnished edge angles over into the gap. The last few
                    # centimetres have been dressed flat against the hem.
                    dz+=.00026*bump((r-.26)/.16)
                    dz-=.00025*bump((r-.67)/.13)
                dz*=1.-.54*bump((r-1.)/.13)
                row=[]
                for dy,h in ((.003,-.0002),(w,.00061),(w+.001,.00127),
                             (w+land,.00127+dz),(w+land+.0017,.00075),
                             (w+land+.0032,-.00022)):
                    y=mid+d*dy
                    x=base.TE(y)-lerp(length,.001,r)
                    row.append(point(x,y,h,top))
                rows.append(row)
            batch.strip(rows,[m['old'],m['tin'],m['witness'] if d<0 else m['lap'],
                              m['rub'],m['flush']],flip=top==(d>0))

def hem(batch,i,lo,hi,m):
    """Slightly burnished folded trailing edge. A break at the expansion seal."""
    mid=(lo+hi)*.5
    for a,b in ((lo+.002,mid-.014),(mid+.014,hi-.020)):
        rows=[]
        dressed = i in (2,3) and batch.sign>0
        for y in samples(a,b,HEM_STEPS*3 if dressed else HEM_STEPS):
            te=base.TE(y)
            # Rounded fold with a shallow swage. The metal turns back
            # towards the underside before it reaches the silhouette.
            k=.234+.021*sin(y*8.72)+.011*sin(19.3*y)
            k+=.192*bump((y-lo-.38)/.165)+.298*bump((hi-y-.36)/.126)
            if dressed:
                # The outer hem turns more sharply, with uneven flats at
                # each end and a longer dressed patch by the split. The
                # reflected rim moves along this slight run-out with trim.
                if i==3:
                    k=.608+.009*sin(y*9.6)+.003*sin(y*24.66)
                    k+=.05*bump((y-10.17)/.053)-.063*bump((y-10.53)/.090)
                    k-=.036*bump((y-9.72)/.118)+.036*bump((y-11.17)/.23)
                    k+=.052*bump((y-11.44)/.16)-.027*bump((y-11.61)/.058)
                else:
                    k=.579+.013*cos(y*15.7)+.014*sin(y*7.58)
                    k+=.052*bump((y-8.46)/.152)+.057*bump((y-9.34)/.185)
                k+=.00165*sin(y*58.8)*sin(23*y)+.00073*cos(109.77*y)
            h=.00020+.0045*k
            k_under=1.041+.061*sin(8.14*y+.75)+.022*sin(26.17*y)
            row=[point(te-x,y,dz) for x,dz in (
                (.031,-.0002),(.028,.00032),(.009,.00047),(.0075,.00020),
                (.0030,h),(.0017,h-.00010),(-.00033,-.00048),(-.0004,-.0028))]
            row.extend(point(te-x,y,dz,False) for x,dz in (
                (-.00033,.0005-.0023*k_under),(.00197,.0005),(.009,.00047),(.013,-.00025)))
            rows.append(row)
        def slot(j,k):
            if dressed:
                y=rows[j][0][1]
                if k==3:
                    if 10.534<y<10.706 or 9.02<y<9.09 or 11.272<y<11.418:
                        return m['lap']
                    if 9.74<y<10.482 or 10.78<y<11.241 or 11.477<y<11.63:
                        return m['lip']
                    return m['shoulder']
                if k==1 and (8.46<y<8.79 or 10.12<y<10.18 or 11.447<y<11.70):
                    return m['satin']
            return m[('flush','fold','rub','satin','tin','rub',
                      'old','old','tin','flush','lap')[k]]
        batch.strip(rows,slot)

def dressed_tip(batch,m):
    """Fixed closing strip around the short after edge of the removable
    panel. Two short rubbed runs expose the alloy through remaining paint.
    Keep it well back from the leading-edge horizon reflection.
    """
    rows=[]
    for y in samples(TIP+.001,12.779,156):
        x=base.TE(y)
        d=max(0.,(y-12.68)/.10)
        taper=1.-.49*d*d
        # The last small radius sees more tool contact than the long flat.
        h=.00131+.00017*sin(21.*y)+.00014*sin(40.*y)
        h+=.00068*bump((y-12.412)/.081)+.00054*bump((y-12.732)/.038)
        rows.append([point(x-u*taper,y,z) for u,z in (
            (.027,-.0007),(.023,.00028),(.021,.00044),(.019,.00031),
            (.010,.00047),(.007,.00041),(.0043,h),(.0026,h-.00021),
            (.0003,-.00005),(-.0001,-.00118),(.0001,-.0052))])
    def slot(j,k):
        y=rows[j][0][1]
        if 4<=k<=7:
            if 12.592<y<12.637 or 12.710<y<12.753:
                if k==5 and j%8!=3: return m['witness']
                return m['rub' if k%2==1 else 'tin']
            if 12.38<y<12.432: return m['shoulder']
        return m[('flush','satin','keeper','fold','satin','fold',
                  'satin','rub','tin','old')[k]]
    batch.strip(rows,slot)
    # Remnants of old finish feather out by the screw group where the
    # closing strip has been lifted. The end of each scratch dips into it.
    rng=Random(SEED+182)
    for y0,x0,run,n in ((12.619,.057,.061,7),(12.735,.074,.052,5)):
        for j in range(n):
            dx=x0+rng.uniform(-.024,.015)
            yc=y0+rng.uniform(-.017,.017)
            width=rng.uniform(.0014,.0042)
            l=run*rng.uniform(.33,.92)
            d=rng.uniform(-.13,.16)
            points=[]
            for r in samples(-.5,.5,9):
                y=yc+r*l
                # Direction of the cloth along the edge, scratches closer
                # together at the end of the stroke.
                x=base.TE(y)-dx+r*l*d+.0007*sin(12*r)
                w=width*(1.-3.9*r*r)*rng.uniform(.67,1.3)
                points.append([point(x+v,y,h) for v,h in ((-w,-.00017),
                    (-.73*w,.00036),(.69*w,.00032),(w,-.00021))])
            batch.strip(points,[m['rub'],m['witness' if j==1 else 'satin'],m['flush']])


def tip_fixings(tip,s,side,m,rng):
    """Small serviced groups stop short of the nose reflection."""
    b=Batch(s)
    # Leading sections already have their shared transverse and aft joins.
    for y in TIP_JOINS:
        x0=base.LE(y)
        for dy in (-.025,.025):
            for dx in (.29,.485):
                if y==12.27 and dx<.4:
                    continue
                flush_head(b,x0+dx,y+dy,.0069,rng.uniform(0,pi),m,y==12.27 and s==1)
    for y in TIP_AFT:
        for i in range(2):
            d=y+.031*i
            flush_head(b,base.TE(d)-.070,d,.00585,rng.uniform(0,pi),m)
    if s>0:
        dressed_tip(b,m)
    b.mesh(side+'.Tip_fasteners',tip)

def controls(side,s,m,rng):
    hinge_channel(side,s,m)
    side_seals(side,s,m)
    for i,(lo,hi) in enumerate(STATIONS,1):
        ctrl=item(side,'Elevon'+str(i))
        trim_motion(ctrl,i)
        batch=Batch(s)
        control_masks(ctrl,i,s)
        hinge_keeper(batch,lo,hi,m)
        keepers(batch,i,lo,hi,m,rng)
        lower_keep(batch,i,lo,hi,m,Random(SEED+87*i+s))
        if i==2:
            hot_end(batch,lo,m)
        if s==1 and i>1:
            lap_edges(batch,i,.5*(lo+hi),m,Random(SEED+117*i))
        expansion_joint(batch,.5*(lo+hi),m)
        hem(batch,i,lo,hi,m)
        if i>1:
            end_return(batch,i,hi,m)
        batch.mesh(side+'.Folded_edges.'+str(i),ctrl)

def build():
    base.collection('TRIM')
    m=finishes()
    lacquer(m['enamel'])
    for s,side in SIDES:
        rng=Random(SEED+s)
        tip=item(side,'Tip')
        tip_wear(tip,s)
        tip_fixings(tip,s,side,m,rng)
        navigation(side,s,m)
        controls(side,s,m,rng)
