"""F  /  001    Shoulder harnesses and instrument drops.

All fabrication dimensions below in millimetres. X increases aft. Across a rail
T goes up the wall and D points into the cabin. Anchors are read from base in
metres. Coordinates are converted back to metres when a mesh is committed.
"""
from math import asin, atan2, cos, sin, pi, tau, exp, hypot
from random import Random
from bisect import bisect_right

import bpy
from mathutils import Vector as V
import base
import shared

SEED = 37673
PREFIX = 'LOOMS_'
FIRST, LAST = base.XEND[0]*1000 + 56, base.XEND[1]*1000 - 84
TRUNK_SIDES, LEAD_SIDES = 14, 9
CLIPS = 39                       # along each shoulder
PITCH = {-1:868, 1:866}
FIRST_CLIP = {-1:1000*base.XEND[0]+210, 1:1000*base.XEND[0]+310}
RESEATED = {(-1,27):110, (-1,30):78, (1,30):-68}
WIDER = {(-1,27):24.5,(1,30):21.5}
DOUBLES = {-1:{20,24,27,30}, 1:{17,22,27,30}}
# The bands at the camera and steering mirror have a rolled highlight
# along each edge. Extra sections at their throats ease the cable curvature.
DRESSED = {-1:(26,27,29,30),1:(29,30)}
THROATS = {-1:(22,23,27,29,30),1:(29,30,31)}
# At both ends of the corridor the folded strap and its screw head are
# seen in silhouette. Keep the half-round slot for the lit shoulder only.
SLOT_DETAIL = {-1:(22,23,26,27,29,30),1:(29,30,31)}
GREY, TEST = base.LOOM_D*500, base.LEAD_D*500
# T, D, radius and jacket. The three PVC lines sit in a triangle under
# the coaxial return. Their exact section and angle of lay vary along X.
SECTION = ((0,0,GREY,'loom'),(0,0,TEST,'testlead'),(0,0,TEST,'testlead'),
           (0,0,TEST,'testlead'),(13.65,4.65,3.1,'ivory'),(-20.79,4.31,5.0,'jacket'))
RUBS = {-1:((23,.792),(23,.13),(27,.34),(29,.78)),1:((29,.735),(30,.106),(31,.45))}
# side -> start/end support indices, tone
IVORY = {-1:((17,25,'ivory'),(25,35,'pearl')),1:((16,32,'ivory'),)}
# Only move a rail attachment by changing its span number and fractional station.
# The field harness has short pulls of waxed linen, with a black bind
# on the replacement section and two ends that didn't get trimmed flush.
REBOUND = {1: ((29,.137),(29,.412),(29,.897),(30,.106),(30,.741),(31,.176)),
          -1: ((27,.21),(29,.919),(30,.096),(30,.813),(31,.248),(31,.783))}
LACING = {-1:((17,.76),(20,.84),(21,.61),(22,.25),(26,.77),(27,.34),(29,.78),(31,.38)),
           1:((17,.33),(20,.22),(21,.72),(22,.81),(25,.42),(28,.67),(29,.73),(31,.45))}
REPAIRS = {-1:((19,.82),(21,.32),(24,.90),(27,.60),(29,.49)),
            1:((20,.79),(22,.38),(26,.68),(29,.47))}
TAGS = {-1:((21,.65),(26,.72),(29,.71)),1:((21,.65),(29,.697))}
TAPE_ENDS = {(-1,21),(-1,27),(-1,29),(1,29)}
LOOSE = {(-1,21),(-1,29)}
# span, fraction along, length. Short boots protect the test bundle where
# it runs against the other cable or an edge of the raceway.
CHAFE = {-1:((19,.21,115),(22,.68,94),(26,.57,98),(28,.86,106),(29,.351,177),
             (29,.673,68),(30,.25,135),(32,.81,102)),
          1:((17,.76,92),(22,.28,148),(24,.39,93),(29,.28,179),
             (30,.184,96),(30,.641,115),(32,.33,174),(33,.86,79),(31,.624,147))}
# 5 racks, 14 branch wires in addition to the main drop at each rack.
BRANCHES = (2,3,3,3,3)
DROP_TIES = ((.44,),(.36,.68),(.42,),(.307,.76),(.40,.65))
DROP_TAGS = (1,3,4)
TAKEOFF = (-425,256,-320,-233,320)
IAP = 3
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
# Looser runs of the small return just clear the new sleeving at repairs.
# span, fraction, half length, extra lateral slack, extra inward slack.
PEARL_BOWS = {-1:((21,.41,319,6,6.4),(24,.865,87,2.1,1.1),
                  (26,.50,199,8,4),(26,.876,106,-4,10),
                  (29,.14,116,2.9,6.7),(29,.44,271,5,13)),
               1:((22,.43,181,9,5),(26,.68,154,1.4,1.5),(29,.35,236,19,7),
                  (29,.586,110,-8,13),(30,.20,109,5,4),(31,.236,166,9.7,8.3))}
COAX_BOWS = {-1:((21,.38,218,-4,2),(26,.57,206,-7,2),(29,.31,186,-11,1),
                 (29,.451,143,5,2),(29,.611,154,-17,3),(30,.54,319,-5,6)),
             1:((21,.29,199,-8,3),(22,.41,210,-1.5,3),(29,.53,194,-17,5),
                (30,.75,242,-6,4),(31,.267,147,-13,7),
                (31,.60,172,5,4),(33,.86,119,-2.5,3.6))}

# Local slack on individual jackets. Distance from supports and the free
# length, in mm, are different on the two sides of the aircraft.
UNBOUND = {
    (1,1):((29,.551,137,-8.9,4.5),(31,.397,93,2.,4.3)),
    (1,2):((30,.83,114,-9.6,2.8),(31,.845,76,-8.6,1.4)),
    (1,4):((29,.548,143,-38.,8.3),(30,.635,211,12.4,3.5),
           (31,.489,204,-23.9,16.8)),
    (1,5):((29,.86,93,17.,16.6),(30,.245,79,-7.8,6.)),
    (-1,1):((30,.663,169,-16.7,-1.4),),
    (-1,2):((23,.272,146,-9.8,2.),(31,.62,166,-11.7,4.7),(27,.176,93,-8.2,-1.3)),
    (-1,4):((23,.586,287,-18.5,16.),(30,.46,279,-29.,24.),(30,.284,158,0.,6.2),(31,.73,174,14.,7.8)),
    (-1,5):((22,.529,304,-9.9,2.3),(23,.413,337,-11.6,5.7),
            (23,.767,191,1.6,2.2),(31,.64,174,-9.,5.6)),
}

# Number of intervals along each drop, and radial samples of the lone return.
BENDS, FREE_SIDES = 56, 12
# Keep the end tangents, both bends and every tie on the distant loops.
DROP_STRIDE = (3,3,3,1,3)
# Socket packing, in a cross section normal to the flight harness centreline.
CORE = ((0,2.25),(-6.8,-5.16),(8.2,-4.75),(-9.73,4.1))
WIRE_RADII=(6.12,3.,TEST,3.5)
WIRE_TONES=('jacket','ivory','testlead','boot')
THROAT=(.35,.46,.41,.33,.54)
BELLY=(990,1014,1032,1007,1035)
CORE_CONDUCTORS=9
SKIRT_RIBS=15
FAN_LENGTH=.297
FAN_HALF_WIDTH=21.5
IAP_CORE_R=3.19
IAP_STRAND_R=1.52
GLAND_DEPTH=10
IAP_COVER_WIDTH=184


class Stock:
    """Batch small static parts into one mesh per kind and per run/rack."""
    def __init__(self):
        self.vertices, self.faces, self.smoothing, self.index, self.keys = [], [], [], [], []

    def face(self, f, key, smooth=False):
        if key not in self.keys:
            self.keys.append(key)
        self.faces.append(f)
        self.index.append(self.keys.index(key))
        self.smoothing.append(smooth)

    def loft(self, loops, key, smooth=False, caps=True):
        # Loops in increasing axial order, winding points along that axis.
        start = len(self.vertices)
        n = len(loops[0])
        # A closed sweep repeats the first loop. Share its vertices so there
        # is no split shading seam on the bands or through the bores.
        for loop in (loops if caps else loops[:-1]):
            self.vertices.extend(loop)
        for j in range(len(loops)-1):
            a = start + j*n
            mat = key[j] if type(key)!=str else key
            sm = smooth[j] if type(smooth)!=bool else smooth
            step=n if caps or j+2<len(loops) else start-a
            for k in range(n):
                i,h = a+k,a+(k+1)%n
                self.face((i,h,h+step,i+step),mat,sm)
        if caps:
            self.face(tuple(range(start+n-1,start-1,-1)),key if type(key)==str else key[0])
            b = len(self.vertices)-n
            self.face(tuple(range(b,b+n)),key if type(key)==str else key[-1])

    def commit(self, name, collection, materials):
        name = PREFIX + name
        me = bpy.data.meshes.new(name)
        for key in self.keys:
            me.materials.append(materials[key])
        me.from_pydata([p*.001 for p in self.vertices], [], self.faces)
        me.polygons.foreach_set('material_index', self.index)
        me.polygons.foreach_set('use_smooth', self.smoothing)
        if hasattr(self,'handled'):
            patches,d=self.handled
            attr=me.attributes.new(PREFIX+'touch','FLOAT','POINT')
            # Directional polish on the part of the jacket nearest the aisle.
            weights=[]
            r=TRUNK_SIDES
            for i in range(0,len(self.vertices),r):
                ring=self.vertices[i:i+r]
                axis=sum(ring,V())/r
                amount=max(exp(-((axis.x-x)/29)**2) for x in patches)
                weights.extend(amount*max(0,(v-axis).dot(d)/GREY) for v in ring)
            attr.data.foreach_set('value',weights)
        me.update()
        ob = bpy.data.objects.new(name,me)
        collection.objects.link(ob)
        return ob


class Shop(dict):
    def __missing__(self,name):
        self[name] = Stock()
        return self[name]


def cross_frame(axis, guide=X):
    n = axis.normalized()
    if abs(guide.dot(n)) > .985:
        guide = Z if abs(n.z)<.95 else Y
    b = n.cross(guide).normalized()
    return b.cross(n), b


def circle(p,u,v,r,n,phase=0):
    return [p + u*(r*cos(i*tau/n+phase)) + v*(r*sin(i*tau/n+phase)) for i in range(n)]


def tube(m, pts, radius, mat, n=10, guide=Z):
    loops = []
    for i,p in enumerate(pts):
        tangent = (pts[min(i+1,len(pts)-1)] - pts[max(i-1,0)]).normalized()
        guide,v = cross_frame(tangent,guide)
        loops.append(circle(p,guide,v,radius if isinstance(radius,(float,int)) else radius[i],n))
    m.loft(loops,mat,True)


def turn(m,p,axis,profile,mat,n=12,smooth=True,phase=0):
    u,v = cross_frame(axis)
    loops = [circle(p+axis*h,u,v,r,n,phase) for h,r in profile]
    sm = [smooth and abs(b[0]-a[0])>.01 for a,b in zip(profile,profile[1:])]
    m.loft(loops,mat,sm)


def section(m,p,u,v,w,profile,w0,w1,key):
    area = sum(a*d-b*c for (a,b),(c,d) in zip(profile,profile[1:]+profile[:1]))
    if area*u.cross(v).dot(w)<0:
        profile = profile[::-1]
    m.loft([[p+u*a+v*b+w*h for a,b in profile] for h in (w0,w1)],key)


def block(m,p,u,v,w,length,width,height,key,b=0):
    """Rectangular pressing, clipped corners and chamfered edges."""
    a, c, h = length*.5,width*.5,height*.5
    if b<=0:
        section(m,p,u,v,w,[(-a,-c),(a,-c),(a,c),(-a,c)],-h,h,key)
        return
    def ring(y,r):
        x1,x2 = a-r,a-r-1.32*(b-r*.57)
        z1,z2 = c-r,c-r-1.32*(b-r*.57)
        q = [(x1,-z2),(x1,z2),(x2,z1),(-x2,z1),(-x1,z2),(-x1,-z2),(-x2,-z1),(x2,-z1)]
        if u.cross(v).dot(w)<0:
            q.reverse()
        return [p + u*x + v*z + w*y for x,z in q]
    m.loft([ring(-h,b),ring(-h+b,0),ring(h-b,0),ring(h,b)],key)


def soften(m, rough=.1, scale=25, tone=.12, grain=0.):
    """Slight cloudy colour and uneven gloss in object space, no baked light."""
    t=m.node_tree
    p=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    co=t.nodes.new('ShaderNodeTexCoord')
    co.location=(-1070,260)
    noise=t.nodes.new('ShaderNodeTexNoise')
    noise.location=(-840,260)
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=3
    noise.inputs['Roughness'].default_value=.63
    t.links.new(co.outputs['Object'],noise.inputs['Vector'])
    val=p.inputs['Roughness'].default_value
    remap=t.nodes.new('ShaderNodeMapRange')
    remap.location=(-460,100)
    remap.inputs['To Min'].default_value=max(.12,val-rough*1.4)
    remap.inputs['To Max'].default_value=val+rough*1.4
    t.links.new(noise.outputs['Fac'],remap.inputs['Value'])
    t.links.new(remap.outputs[0],p.inputs['Roughness'])
    ramp=t.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-490,390)
    for a,fac in zip(ramp.color_ramp.elements,(1-tone,1+tone)):
        a.color=tuple(fac*x for x in m.diffuse_color[:3])+(1.,)
        a.position=.26 if fac<1 else .74
    t.links.new(noise.outputs['Fac'],ramp.inputs[0])
    t.links.new(ramp.outputs[0],p.inputs['Base Color'])
    if grain:
        bump=t.nodes.new('ShaderNodeBump')
        bump.location=(-380,-200)
        bump.inputs['Distance'].default_value=grain
        bump.inputs['Strength'].default_value=.21
        t.links.new(noise.outputs['Fac'],bump.inputs['Height'])
        t.links.new(bump.outputs[0],p.inputs['Normal'])



def surface_tooth(m, cord):
    """Extrusion grain on insulation and pooled paint on the alloy edge.
    A second octave only breaks the highlights, never changes the silhouette."""
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    tex=next(n for n in t.nodes if n.type=='TEX_COORD')
    mapping=t.nodes.new('ShaderNodeVectorMath')
    mapping.operation='MULTIPLY'
    mapping.location=(-1030,-175)
    mapping.inputs[1].default_value=(.38,1,1) if cord else (.84,1,1)
    t.links.new(tex.outputs['Object'],mapping.inputs[0])
    wear=t.nodes.new('ShaderNodeTexNoise')
    wear.location=(-786,-125)
    wear.inputs['Scale'].default_value=490 if cord else 325
    wear.inputs['Detail'].default_value=1.62
    wear.inputs['Roughness'].default_value=.55
    t.links.new(mapping.outputs['Vector'],wear.inputs[0])
    bump=next(n for n in t.nodes if n.type=='BUMP')
    t.links.new(wear.outputs[0],bump.inputs['Height'])
    bump.inputs['Strength'].default_value=.33 if cord else .24
    if cord:
        # The glazed skin has dulled, except on the high points of the loom.
        p.inputs['Coat Weight'].default_value*=.73
        finish=t.nodes.new('ShaderNodeMapRange')
        finish.location=(-480,-450)
        finish.inputs['To Min'].default_value=.16
        finish.inputs['To Max'].default_value=.34
        t.links.new(wear.outputs[0],finish.inputs['Value'])
        t.links.new(finish.outputs[0],p.inputs['Coat Roughness'])


def finishes():
    out={}
    for key in ('loom','testlead','rack','alloy','steel','gasket'):
        out[key]=shared.finish(key,PREFIX+'aircraft')
    # Same vermilion insulation. The exposed side of the outside lead has
    # dulled and darkened where it was drawn through the chafe protection.
    out['drawn']=shared.finish('testlead',PREFIX+'drawn')
    drawn=out['drawn']
    drawn.diffuse_color=tuple(k*v for k,v in zip((.78,.59,.62,1),drawn.diffuse_color))
    p=drawn.node_tree.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value=.526
    p.inputs['Coat Weight'].default_value=.072
    # A replacement reel, still wearing its waxy skin, and an older exposed
    # jacket that has gone salmon. Share the aircraft's orange PVC under both.
    for name,hx,rough,coat in (('salmon','#D57651',.415,.13),
                               ('fresh','#DF622D',.35,.28)):
        m=out[name]=shared.finish('testlead',PREFIX+name)
        m.diffuse_color=shared._linear(hx)
        bs=m.node_tree.nodes['Principled BSDF']
        bs.inputs['Roughness'].default_value=rough
        bs.inputs['Coat Weight'].default_value=coat
    for key,hue,gloss,metal in (
        ('ivory','#C5B69D',.44,.0), ('pearl','#DED8C8',.34,.0),
        ('porcelain','#EAE8DC',.285,0.), ('tracer','#46576B',.42,.0),
        ('cold','#797B79',.46,.37), ('pad','#383536',.69,0.),
        ('satin','#9F998C',.474,.58), ('washed','#BAB8AD',.34,.46),
        ('duck','#D3BD92',.54,.0), ('alloy_edge','#BFB9A8',.33,.62),
        ('skirt','#D7D1BD',.345,.12), ('tin','#D9D8CB',.292,.42),
        ('lace','#AD9E81',.60,0.), ('bind','#30323A',.52,0.),
        ('tape','#393331',.35,0.), ('cad','#A6A18D',.35,.78),
        ('canvas','#C1AC7E',.54,0.), ('boot','#242529',.52,0.),
        ('faded','#635444',.64,0.), ('fibre','#544137',.61,.05),
        ('jacket','#575B60',.47,.0), ('stamp','#4F4437',.61,.0),
        ('stripe','#946050',.52,.0), ('dust','#9D9686',.63,.08)):
        out[key]=base._mat(PREFIX+key,hue,metal,gloss)
    for key in ('loom','testlead','drawn','ivory','pearl','jacket','salmon','fresh','porcelain','tracer'):
        soften(out[key],.138,47,.162,.000138 if key!='pearl' else .000067)
        surface_tooth(out[key],True)
    for key in ('rack','cad','cold','tape','boot','canvas','pad','lace','skirt','satin','washed','duck','alloy_edge','tin'):
        soften(out[key],.14,96,.149,.00012)
    for key in ('bind','fibre','stripe','faded'):
        soften(out[key],.134,77,.153,.00023)
    for key in ('rack','cad','cold','tape','boot','canvas','fibre','bind','skirt','satin','washed','duck','alloy_edge'):
        surface_tooth(out[key],False)
    # The hand-polished patches soften into untouched PVC over 30 mm.
    t=out['loom'].node_tree
    p=t.nodes['Principled BSDF']
    wear=t.nodes.new('ShaderNodeAttribute')
    wear.attribute_name=PREFIX+'touch'
    wear.location=(-790,-370)
    gain=t.nodes.new('ShaderNodeMath')
    gain.operation='MULTIPLY_ADD'
    gain.inputs[1].default_value=-.193
    gain.location=(-220,46)
    t.links.new(wear.outputs['Fac'],gain.inputs[0])
    t.links.new(p.inputs['Roughness'].links[0].from_socket,gain.inputs[2])
    t.links.new(gain.outputs[0],p.inputs['Roughness'])
    # The bloom on aged PVC rubs off on the high surface, leaving a
    # clearer specular streak and a slightly deeper grey underneath.
    coat=t.nodes.new('ShaderNodeMapRange')
    coat.location=(-460,-725)
    coat.inputs['To Min'].default_value=.095
    coat.inputs['To Max'].default_value=.53
    t.links.new(wear.outputs['Fac'],coat.inputs['Value'])
    t.links.new(coat.outputs['Result'],p.inputs['Coat Weight'])
    fade=t.nodes.new('ShaderNodeMixRGB')
    fade.blend_type='MULTIPLY'
    fade.location=(-205,459)
    fade.inputs[2].default_value=(.65,.62,.59,1.)
    t.links.new(wear.outputs['Fac'],fade.inputs[0])
    t.links.new(p.inputs['Base Color'].links[0].from_socket,fade.inputs[1])
    t.links.new(fade.outputs[0],p.inputs['Base Color'])
    return out


class Rail:
    def __init__(self, s):
        self.s=s
        self.name='P_' if s<0 else 'S_'
        self.o=V((0,s*base.LOOM_Y,base.LOOM_Z))*1000
        self.D=-self.o.normalized()
        self.T=V((0,-s*base.LOOM_Z,base.LOOM_Y)).normalized()
        self.skin=self.o.length-base.RAD*1000
        rng=Random(SEED+91*s)
        self.xs=[FIRST]+[FIRST_CLIP[s]+i*PITCH[s]+rng.uniform(-2.8,2.8)+
                         RESEATED.get((s,i),0) for i in range(CLIPS)]+[LAST]
        # Hard anchors at the takeoff boxes. Keep the bus inside the reliefs.
        self.nodes=sorted(self.xs+[v[0]*1000+TAKEOFF[i] for i,v in enumerate(base.DROP_POINTS)
                                   if s*v[1]>0])
        self.sag=[(rng.uniform(.012,.0245),rng.uniform(-2.5,2.5),rng.uniform(0,tau),
                   rng.uniform(.3,3.7)) for x in self.nodes]
    def at(self,x,t=0,d=0):
        return self.o+X*x+self.T*t+self.D*d
    def anchor(self,k,t=0):
        return self.xs[1+k]+(self.xs[2+k]-self.xs[1+k])*t
    def cross_section(self,x,j):
        k=max(0,min(len(self.nodes)-2,bisect_right(self.nodes,x)-1))
        a,b=self.nodes[k:k+2]
        f=(x-a)/(b-a)
        # The cable is seated flat in the small section under a padded clip.
        # Ease back to the curve over the next few centimetres.
        distance=min(x-a,b-x)
        broad=(self.s<0 and any(a==self.anchor(i) or b==self.anchor(i) for i in (22,23,29,30,31)))
        reach=129 if broad else 63
        if distance<reach and b-a>2.5*reach:
            z=max(0.,(distance-9)/(reach-9))
            f=z*z*(2-z)*reach/(b-a)
            if b-x<x-a:
                f=1-f
        sag,drift,phase,slack=self.sag[k]
        # Parabolic term of a shallow catenary. Wobble, twist and slack vanish
        # at the shoes. Four stretched spans have been pulled tight at one end.
        w=4*f*(1-f)
        t,d,_,_=SECTION[j]
        q=sin(phase+tau*f)
        fall=(b-a)*sag*w*(1+.063*q)
        if self.s<0:
            for i,amount in ((21,.2),(22,-.25),(27,-.3),(29,.32)):
                if self.anchor(i)==a:
                    fall*=1+amount*(1.4*f-.3)
        if j in (1,2,3):
            # A little lay comes back between the saddles. Stagger the
            # glints by allowing the three leads to roll in the tray.
            # With four divisions use a gentler lay. At a larger roll the
            # chords joining our cross-sections pinch the insulation.
            lay=.433 if b-a<400 or not 28500<a<40400 else 1.
            angle=1.72+tau*(j-1)/3+lay*w*(sin(phase*4)*1.41+.33*q)
            radius=5.55+w*(.54+.50*cos(2*pi*f+.67*j))
            # The short length re-served alongside the aft splice has taken
            # a quarter turn. The coax crosses in front before the knot.
            twist=0
            if self.s<0 and a==self.anchor(29):
                t0=(f-.445)/.335
                twist=sin(pi*min(1.,max(0.,t0)))**2
                angle+=1.69*twist
                radius+=.95*twist
            t=-18.78+radius*cos(angle)-w*(1+slack+q*1.5)
            d=-12.15+radius*sin(angle)+w*(1.8*q+.2*slack)
            if self.s<0 and a==self.anchor(29):
                t-=1.9*twist+2.85*exp(-((f-.49)/.087)**2)
                d+=3.45*twist
        elif j==4:
            t+=w*(2.35+2.3*q)
            d+=w*(2.5+2.5*q)
        elif j==5:
            t+=w*(4.65*cos(phase*2+pi*f*.65)-1.86*slack)
            d+=w*(1.9+2.18*q+2*sin(phase+f*pi))
        if j in (4,5):
            for span,ratio,length,lateral,inward in (PEARL_BOWS if j==4 else COAX_BOWS)[self.s]:
                dx=(x-self.anchor(span,ratio))/length
                if abs(dx)<1:
                    yoke=(1-dx*dx)**2
                    t+=lateral*yoke
                    d+=inward*yoke
        # One staggered pull at the two stations in view. A single lead
        # bows outside the triangle, clear of ties and taped sections.
        for span,ratio,reach,up,proud in UNBOUND.get((self.s,j),()):
            u=(x-self.anchor(span,ratio))/reach
            if abs(u)<1:
                lift=(1-u*u)**2
                # Drag the middle of the free length aft. The return comes
                # off the saddle more gradually than it meets the next tie.
                if self.s<0 and span==30 and j==4 and up<0:
                    lift*=1+.56*u
                t+=up*lift
                d+=proud*lift
        y=w*drift*self.s
        t-=self.T.z*fall+abs(self.T.y)*y
        d+=-self.D.z*fall+w*drift*.43*sin(2*phase+pi*f)-abs(self.D.y)*y
        return t,d
    def wire(self,x,j=0):
        t,d=self.cross_section(x,j)
        return self.at(x,t,d)
    def tangent(self,x,j=0):
        return (self.wire(x+2,j)-self.wire(x-2,j)).normalized()


def splice_plate(m,rail,x,rng):
    """Riveted lap at a channel joint. Scuffed hems at the removal points."""
    u,v=X,rail.T
    n=rail.D
    block(m,rail.at(x,-6,-29.2),u,v,n,38,96,1.34,'cold',.49)
    faceted=x<33600 or x>40500
    for s in (-1,1):
        for t in (-44,32):
            p=rail.at(x+s*11+rng.uniform(-.55,.55),t,-28.73)
            turn(m,p,n,[(-.13,3.82),(.64,3.76),(1.56,2.88),(1.98,1.43)],'cold',6 if faceted else 9)
            turn(m,p,n,[(1.81,1.2),(2.01,1.02)],'steel',5 if faceted else 7)
        y,d=(45,-18.22) if s>0 else (-57,-11.92)
        for j in range(rng.randint(2,4)):
            w=rng.uniform(1.1,10)
            p=rail.at(x+rng.uniform(-16,15),y+rng.uniform(-.42,.42),d)
            path=[p-X*w,p+.43*n+u*.5,p+X*w+n*.27]
            tube(m,path,[.11,.49,.08],'cad',4,n)


def tray(shop, rail):
    m=shop[rail.name+'channel']
    # Bent alloy channel, returns curled back for chafe protection.
    profile=[(-59,-12),(-59,-28.7),(-56.5,-31.3),(44,-31.3),(46,-29.3),(46,-18),
             (45,-17),(43,-17),(43,-18.6),(44.4,-19),(44.4,-28),(43,-29.7),
             (-56,-29.7),(-57.3,-28.1),(-57.3,-14),(-55.5,-13),(-55.5,-11.5),(-58,-11.5)]
    joints=list(range(1,CLIPS-1,3))
    joints[joints.index(28)]=29
    edges=[FIRST]+[rail.anchor(i,.17) for i in joints]+[LAST]
    for j,(a,b) in enumerate(zip(edges,edges[1:])):
        key='cold' if j%6 else 'rack'
        x=rail.anchor(27 if rail.s<0 else 29,.8)
        if a<x<b:
            # Leave the web open for the abandoned pair of screw holes.
            start=a+.6
            for centre in (x-42,x+42):
                section(m,rail.o,rail.T,rail.D,X,profile,start,centre-10.5,key)
                low=profile[:3]+[(20.5,-31.3),(20.5,-29.7)]+profile[12:]
                high=[(41.5,-31.3)]+profile[3:12]+[(41.5,-29.7)]
                for part in (low,high):
                    section(m,rail.o,rail.T,rail.D,X,part,centre-10.5,centre+10.5,key)
                start=centre+10.5
            section(m,rail.o,rail.T,rail.D,X,profile,start,b-.6,key)
        else:
            section(m,rail.o,rail.T,rail.D,X,profile,a+.6,b-.6,key)
    rng=Random(SEED+rail.s+34)
    for x in edges[1:-1]:
        if 26000<x<42000:
            splice_plate(shop[rail.name+'laps'],rail,x,rng)
        block(m,rail.at(x,-7,-32),X,rail.T,rail.D,32,89,2,'gasket')
    for x in (FIRST+30,LAST-30):
        block(m,rail.at(x,-8,-6),X,rail.T,rail.D,60,82,66,'gasket',2)
        block(m,rail.at(x,-8,25.4),X,rail.T,rail.D,45,78,6,'cold',1.2)


def saddle_screws(m,rail,x,at,detail,rng):
    p=rail.at(x,at,-25.6)
    n=rail.D
    a=rng.uniform(-1.52,1.52)
    u=X*cos(a)+rail.T*sin(a)
    if not detail:
        if 29000<x<40100:
            rng.random()
            rng.random()   # Preserve the screw orientations on the next rack.
        turn(m,p,n,[(-2,5.9),(.1,5.9),(.1,4.35),(2.4,4.3),(3.3,3.5)],
             ['steel','cad','cad','alloy'],6)
        return
    # Shallow domed slotted screw. The dark floor of the cut is recessed.
    turn(m,p,n,[(-2,6.12),(-.63,6.12),(-.35,5.68),(-.35,4.36),(1.79,4.36)],
             ['steel','cad','cad','cad','alloy'],14)
    v=n.cross(u)
    block(m,p+n*1.83,u,v,n,8.57,1.54,.13,'pad')
    mtl='cad' if rng.random()>.27 else 'alloy'
    for sign in (1,-1):
        loops=[]
        for h,r in ((1.75,4.36),(2.92,4.23),(3.48,3.58)):
            arc=asin(.67/r)
            loops.append([p+n*h+(u*cos(t)+v*sin(t))*(sign*r)
                          for i in range(9) for t in (arc+(pi-2*arc)*i/8,)])
        m.loft(loops,mtl)
    if rng.random()<.34:
        # Remains of a paint witness mark from tightening.
        block(m,p+n*3.49+v*2.23,u,v,n,1.36,2.42,.12,'stripe')
        block(m,p-n*.31+v*5.1+u*.28,u,v,n,1.14,1.5,.12,'stripe')


def die(m,rail,x,pts,w,key,offset,rake):
    """Form a thin strip around the cluster. The edges of the cushioning
    project slightly beyond the metal. Smooth only in the bend direction."""
    def parallel(i,d):
        a,b=pts[max(i-1,0)],pts[min(i+1,len(pts)-1)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        r=hypot(dx,dy)
        t,h=pts[i]
        return (t-d*dy/r,h+d*dx/r)
    lo,hi=offset
    profile=[parallel(i,lo) for i in range(len(pts))]
    profile+=[parallel(i,hi) for i in reversed(range(len(pts)))]
    start=len(m.faces)
    section(m,rail.at(x),rail.T+X*rake,rail.D,X,profile,-w*.5,w*.5,key)
    for i in range(len(profile)):
        if (i+1)%len(pts)!=0:
            m.smoothing[start+i]=True


def rolled_band(m,rail,x,pts,width,key,rake):
    """Rolled and burnished rim of the close metal clips, over the anti-chafe
    pad. The exposed edge has picked up small flats from the forming die."""
    h=width/2
    u=rail.T+X*rake
    rings=[]
    for i,(t,d) in enumerate(pts):
        a,b=pts[max(i-1,0)],pts[min(i+1,len(pts)-1)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        n=(rail.D*dx-u*dy)/hypot(dx,dy)
        q=rail.at(x+t*rake,t,d)
        v=.11*cos(x+t*1.2+d*.9)
        profile=((-h,0),(h,0),(h,.85+v),(h-.13,1.122+v),
                 (h-.46,1.28),(h-1.12,1.28),(-h+1.12,1.28),
                 (-h+.45,1.28),(-h+.11,1.17-v*.45),(-h,.91-v))
        rings.append([q+X*z+n*r for z,r in profile][::-rail.s])
    start=len(m.faces)
    m.loft(rings,key,True)
    if key in ('satin','washed'):
        # A matt conversion coating remains across the face. Tool contact
        # during assembly brightened the two turned edges in short sections.
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            t=(a[0]+b[0])*.5
            for j in (3,7):
                if (j==3 and -26<t<-16) or (j==7 and -9<t<12):
                    if 'cad' not in m.keys:m.keys.append('cad')
                    m.index[start+10*i+j]=m.keys.index('cad')


def saddles(shop,rail):
    m=shop[rail.name+'shoes']
    b=shop[rail.name+'cushion']
    c=shop[rail.name+'bands']
    screw=shop[rail.name+'fasteners']
    rnd=Random(SEED*3+rail.s)
    for i,x in enumerate(rail.xs[1:-1]):
        wide=WIDER.get((rail.s,i),14.8+rnd.uniform(-.48,.48))
        detail=i in SLOT_DETAIL[rail.s]
        rake=rnd.uniform(-.024,.024)
        # Conformal foot behind the tray. Arc chords keep it just within RAD.
        r=base.RAD*1000
        back=[(y,rail.o.length-(r*r-y*y)**.5+.01) for y in (-39,-22,0,21,34)]
        section(m,rail.at(x),rail.T,rail.D,X,back+[(34,-31),(-39,-31)],
                -wide*.5-6,wide*.5+6,'cold')
        # Shaped fibre chafe block tongue under the trailing pair.
        pad=[(-29.9,-29.88),(18,-29.88),(17.4,-17.8),(13.5,-13.6),(9,-12.1),
             (4.5,-10.53),(-5.2,-9.8),(-9,-16),(-10.5,-20.85),(-22,-22.65),(-29,-21.3)]
        section(b,rail.at(x),rail.T,rail.D,X,pad,-wide*.5-2,wide*.5+2,'pad')
        # Annealed clip follows the lower core then the main jacket.
        arch=[(-52,-28.36),(-39,-28.36),(-35.6,-27.4),(-33.2,-24),
              (-28.5,-5.8),(-27.3,4.95),(-26.4,7.9),(-23.5,10.55),
              (-19.5,10.85),(-10,10.39),(-3,12.29),(.4,12.52),
              (14.9,9),(18.1,7.3),(19.6,3.2),(21.8,-23.8),(23,-27.1),
              (25.7,-28.36),(39,-28.36)]
        if detail:
            mid=[(a[0]*.67+b0[0]*.33,a[1]*.67+b0[1]*.33)
                 for pair in zip(arch,arch[1:]) for a,b0 in (pair,pair[::-1])]
            arch=[arch[0]]+mid+[arch[-1]]
        elif x<26000 or x>41800:
            # In the far ends only the silhouette of the strap is resolved.
            arch=[arch[j] for j in (0,1,3,5,7,9,11,12,14,15,17,18)]
        die(b,rail,x,arch,wide+2.38,'pad',(-1.55,.08),rake)
        alloy='cad' if i%5!=1 else 'alloy'
        if (rail.s,i) in ((1,30),(-1,30)):
            alloy='washed'
        if rail.s<0 and i==29:
            alloy='satin'
        if i in DRESSED[rail.s]:
            rolled_band(c,rail,x,arch,wide,alloy,rake)
            if rail.s<0 and i==30:
                # The bend bears two scratches where the jaw slipped.
                for z,t0,w in ((-5.76,-26.8,.32),(-3.53,-25.6,.19)):
                    pts=[rail.at(x+z+t*rake+.38*j,t,d)
                         for j,(t,d) in enumerate(((t0,9.09),(t0+.37,9.93),
                             (t0+1.17,10.67),(t0+2.7,11.92),(t0+4,12.16)))]
                    tube(c,pts,[.04,w,w,w*.89,.03],'alloy',5)
        else:
            die(c,rail,x,arch,wide,alloy,(0,1.28),rake)
        saddle_screws(screw,rail,x+rake*31,31,detail,rnd)
        if i in DOUBLES[rail.s]:
            saddle_screws(screw,rail,x-rake*44,-44,detail,rnd)
        else:
            # Single-bolt P clip. Retaining tongue engages under the folded lip.
            section(c,rail.at(x),rail.T+X*rake,rail.D,X,
                    [(-57,-24.8),(-57,-29),(-48,-29),(-48,-27.3),(-55.5,-27.3),
                     (-55.5,-24.8)],-wide*.47,wide*.47,'cold')


def trunks(shop,rail):
    for j,(_,_,radius,key) in enumerate(SECTION):
        if j in (1,2,3):
            key=(('salmon','testlead','drawn') if rail.s>0 else
                 ('fresh','drawn','testlead'))[j-1]
        intervals = [(FIRST+8,LAST-8,key)] if j!=4 else [
            (rail.anchor(a),rail.anchor(b),tone) for a,b,tone in IVORY[rail.s]]
        caps=set()
        for start,stop,tone in intervals:
            m=shop[rail.name+('main','test1','test2','test3','return_'+tone,'coax')[j]]
            # An insulating cap covers the cut. Allow clearance at the butt
            # joint where the later pearl line takes over from the old one.
            if j==4 and tone=='pearl':
                start+=1.35
            xs=[]
            for x0,x1 in zip(rail.nodes,rail.nodes[1:]):
                x0,x1=max(x0,start),min(x1,stop)
                if x1<=x0:continue
                steps=11 if 34500<x0<40400 else 5 if 28500<x0<34500 else 4
                if x1<26000 or x0>41800:
                    steps=3
                if 34500<x0<39400 and j in (4,5):steps=19
                if x1-x0<400:steps=4
                if rail.s<0 and x0==rail.anchor(29) and j in (1,2,3,5):
                    steps=36
                if rail.s>0 and x0==rail.anchor(29) and j in (4,5):
                    steps=32
                if rail.s<0 and x0==rail.anchor(26) and j==4:
                    steps=34
                if rail.s<0 and 31100<x0<33000:
                    steps=25 if j in (2,4,5) else 12
                if rail.s<0 and x0==rail.anchor(21) and j in (4,5):
                    steps=16
                if rail.s<0 and x0==rail.anchor(30) and j==4:
                    steps=41
                if rail.s>0 and 32100<x0<32400 and j in (1,2,3):
                    steps=8
                if 37000<x0<40000 and j in (1,2,3,4,5):
                    steps=max(steps,round((x1-x0)/(25 if j in (1,4,5) else 40)))
                xs.extend(x0+(x1-x0)*k/steps for k in range(steps))
            xs.append(stop)
            # Keep the changing lay smooth as it leaves the aft shoe.
            if rail.s<0 and j in (1,2,3):
                xs.extend(rail.anchor(31)+d for d in (8,19,31))
            # Sample the actual attachment section so ties touch all jackets.
            if rail.s>0 and j==5:
                xs.extend(rail.anchor(33,f) for f in (.793,.841,.902))
            for i in THROATS[rail.s]:
                for side in (-1,1):
                    for step in ((10,38,67,106) if rail.s<0 and i==29 else (10,37)):
                        x=rail.anchor(i)+step*side
                        if start<x<stop and min(abs(x-v) for v in xs)>2:
                            xs.append(x)
            if rail.s<0 and start<rail.anchor(23)<stop:
                for f in (.13,.476,.792):
                    x=rail.anchor(23,f)
                    if min(abs(x-v) for v in xs)>1:
                        xs.append(x)
            for i,f in LACING[rail.s]+REBOUND[rail.s]:
                x=rail.anchor(i,f)
                if start<x<stop and min(abs(x-v) for v in xs)>1:
                    xs.append(x)
            if j==0:
                patches=[rail.anchor(i,f) for i,f in RUBS[rail.s]]
                for x in patches:
                    for d in (-46,-19,3,24,40):
                        if min(abs(x+d-v) for v in xs)>1:xs.append(x+d)
                m.handled=(patches,rail.D)
            points=[rail.wire(x,j) for x in sorted(xs)]
            tube(m,points,radius,tone,TRUNK_SIDES if j==0 else LEAD_SIDES)
            if j==4:
                for p in (points[0],points[-1]):
                    if not any(abs(c-p.x)<6 for c in caps):
                        turn(shop[rail.name+'terminations'],p,X,[(-16,3.1),(-15,3.85),(15,3.85),(16,3.1)],'boot')
                        caps.add(p.x)


# Serving and repair details -------------------------------------------------

def lace(m, centres, radii, axis, face, key, loose=False, width=1.0):
    """Waxed tape pulled around the actual outline of the bundle.
    Only the short tails are free. Two restraints have come partly unlaid.
    """
    p=centres[0]
    f,g=cross_frame(axis,face)
    rel=[q-p for q in centres]
    rim=[]
    close=(p.y<0 and (31100<p.x<33200 or 35200<p.x<40000)) or (p.y>0 and 37100<p.x<39900)
    samples=20 if close else 13
    for i in range(samples):
        normal=f*cos(tau*i/samples)+g*sin(tau*i/samples)
        j=max(range(len(rel)),key=lambda k:rel[k].dot(normal)+radii[k])
        rim.append(centres[j]+normal*(radii[j]+.24))
    for y in (-1.02*width,1.04*width):
        m.loft([[q+axis*(y-.83*width),q+axis*(y+.83*width),q+axis*(y+.83*width)+(q-p).normalized()*.56,
                 q+axis*(y-.83*width)+(q-p).normalized()*.56] for q in rim+[rim[0]]],key,False,False)
    knot=rim[0]
    turn(m,knot-f*.42,f,[(0,2.5),(1.25,2.8),(2.46,1.6)],key,7)
    for h in (-1,1):
        a=knot+f*1.2
        pts=[a,a+axis*3*h+f*1.25,a+axis*6*h+f*.72-g*.83,a+axis*9*h-g*2.1]
        if loose and h>0:
            pts += [a+axis*15+f*1.2-Z*3,a+axis*20+f*3-Z*9,
                    a+axis*27+f*3-Z*13,a+axis*32+f*3.2-Z*15]
        tube(m,pts,.73*width,key,5)
    return knot


def tag(m,p,across,down,number,skew):
    """Small folded service tally with two inked figures."""
    u=across.normalized()
    v=(down-u*down.dot(u)).normalized()
    n=u.cross(v)
    u0,v0=u*cos(skew)+v*sin(skew),v*cos(skew)-u*sin(skew)
    a=p+v*.92
    b=a+v0*4+n*1.7
    # The tag bends away from the trunk. The chamfer at the foot
    # is uneven where the corners were cut off by hand.
    bend={42:-.17,25:.17,31:-.22}.get(number,.1+.088*sin(number*1.7))
    n,v0=n*cos(bend)-v0*sin(bend),n*sin(bend)+v0*cos(bend)
    e=b+v0*15.75
    k='pearl' if number==25 else 'ivory' if number==34 or number%3==0 else 'canvas'
    def fold(q,width,kick=0):
        offset=kick*v0+.59*kick*n
        return [q-u0*width-n*.32+offset,q-u0*width+n*.32+offset,
                q+u0*width+n*.32-offset,q+u0*width-n*.32-offset]
    rough=1.85 if number==25 else .88*sin(number*1.01)
    m.loft([fold(p-v,2.6),fold(a,3.8),fold(b,9.8),fold(e,9.8),
            fold(e+v0*1.64+n*.24,9.72,.41*rough),
            fold(e+v0*3.23+n*.89,8.23,rough)],k)
    block(m,b+v0*1.8,u0,v0,n,19.5,1.7,.73,'stripe')
    # Blackened staple eye at the little neck of the fold.
    turn(m,a+v0*1.66+n*.47,n,[(-.92,1.58),(.41,1.56),(.82,1.28),
                              (.77,.68),(.27,.58)],['faded','cad','cad','bind'],9)
    # Inked by hand. The paper is turned so it can be read from the aisle.
    outlines=(
        ((.1,1),(.7,.27),(2.2,.07),(3.5,.49),(4.1,2),(4.28,5.8),(3.6,7.4),(2,8),
         (.53,7.61),(-.02,6.2),(.1,1)),
        ((0,2.2),(1.75,1),(2.2,.2),(2.06,8)),
        ((0,1.6),(.7,.41),(2.33,.02),(3.81,.64),(4.2,2),(3.6,3.8),(.12,7.48),(.23,7.86),(4.6,7.98)),
        ((0,.45),(4,.07),(1.94,3.38),(3.62,3.93),(4.11,5.27),(3.74,6.96),(2,7.97),(.7,7.6),(-.18,6.54)),
        ((2.9,0),(-.03,5.32),(4.78,5.16)),
        ((4.06,0),(.35,.25),(.11,3.5),(1.62,3.13),(3.01,3.37),(3.91,4.24),(4.12,6.03),(3.1,7.58),(1.63,8),(.32,7.58),(-.43,6.23)),
        ((3.2,.02),(1,.7),(.1,2.9),(0,5.57),(.87,7.62),(2.44,7.97),(3.64,7.37),(4.18,5.82),
         (3.77,4.2),(2.38,3.61),(1.07,3.99),(.1,5.09)),
        ((-.13,0),(4.54,0),(1.07,8)),
        ((2.12,3.69),(.29,3.1),(-.04,1.5),(1.02,.18),(2.89,.1),(4,1.24),(3.71,2.88),(2.12,3.69),
         (.35,4.39),(-.17,6.1),(.74,7.66),(2.4,8),(3.85,7.46),(4.18,5.71),(3.59,4.39),(2.12,3.69)),
        ((.9,7.9),(2.83,7.12),(3.95,4.85),(4.05,2.39),(3.23,.52),(1.94,.13),(.74,.71),(.01,2.55),
         (.44,3.9),(1.3,4.61),(2.77,4.41),(4,3.48)))
    for i,ch in enumerate(str(number)):
        r=b-u0*(i*7-5.96)+v0*(5.75+.41*sin(number+i))+n*.33
        for outline in [outlines[int(ch)]]+([((3.45,2.6),(3.54,8.04))] if ch=='4' else []):
            pts=[r+u0*(y*.089-x)+v0*(y+x*.027) for x,y in outline]
            # The raised ink is only 35 microns thick.
            loops=[]
            for j,q in enumerate(pts):
                delta=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
                w=n.cross(delta)*(.474+.05*sin(4*j+number))
                loops.append([q-w-n*.064,q+w-n*.064,q+w+n*.025,q-w+n*.025])
            m.loft(loops,'stamp')


def spare_lead(shop,rail,x):
    """Spare patch cord laid in a single turn. Tied up in front of the
    fixed loom on the approach to the camera station. Both tips are capped.
    Return the two top sections to include in the common lashing."""
    m=shop[rail.name+'spare']
    cord=3.05
    path=[]
    for j in range(-10,75):
        a=tau*j/60
        # Limited bend radius at each end of the coil. Gravity pulls the
        # lower turn a little aft of the knot and into the cabin.
        dx=57.8*sin(a)+12*(1-cos(a))+3.52*sin(a*2)+.063*max(0,j-69)**2
        t=-21+30*cos(a)+1.82*sin(a*3)-6.84*sin(a)+1.21*cos(a*2)
        d=22.9+.17*j+3.2*(1-cos(a))+1.9*sin(a*2-.41)
        path.append(rail.at(x+dx,t,d))
    tube(m,path,cord,'jacket',9,rail.D)
    for k in (0,-1):
        tangent=(path[k]-path[1 if k==0 else -2]).normalized()
        p=path[k]
        # Cloth sleeve under a shoulder and dust cap, with a telltale
        # vermilion ring around just the aft one.
        turn(m,p,tangent,[(-14,2.96),(-13,3.75),(-7.1,3.93),(-6.5,4.16),
                          (-1,4.27),(.12,4.85),(7,4.94),(7.63,4.22),
                          (8.92,4.23),(9.55,4.87),(13.2,4.83),(14.3,4.1)],
             ['jacket','canvas' if k==0 else 'faded','boot','pad','cad',
              'boot' if k==0 else 'drawn','alloy_edge','cad','pad','boot','bind'],10)
    # Limit the small oscillation to the open bight below the bindings.
    m.bight=(path[10]+path[70])*.0005
    # Bind round the free sides of the turn only. Each tail has been
    # pulled back alongside its neighbour under a short linen lashing.
    for j,k in ((4,64),(16,76)):
        axis=(path[j+1]-path[j-1]).normalized()
        lace(m,[path[j],path[k]],[cord,cord],axis,rail.D,
             'bind' if j==4 else 'ivory',False,1.24)
    return [path[10],path[70]],[cord,cord]


def servings(shop,rail):
    m=shop[rail.name+'serving']
    for i,(span,f) in enumerate(LACING[rail.s]):
        x=rail.anchor(span,f)
        has_ivory=any(rail.anchor(a)<=x<=rail.anchor(b) for a,b,tone in IVORY[rail.s])
        # A later repair is threaded outside the waxed ties on this span.
        bypass=rail.s>0 and span==31
        js=list(range(5 if has_ivory and not bypass else 4))+[5]
        lace(m,[rail.wire(x,j) for j in js],[SECTION[j][2] for j in js],
             rail.tangent(x),rail.D,'lace' if i%3 else 'bind',(rail.s,span) in LOOSE)
    # Lacing is pulled at a slight rake. Where it holds just a pair
    # leave the adjacent loose jumper out of the knot.
    for k,(span,f) in enumerate(REBOUND[rail.s]):
        x=rail.anchor(span,f)
        jset=(0,4,5) if k==0 else (0,1,2,3,5) if k==1 else range(6)
        guide=rail.D-rail.T*(.58 if k in (0,1,4) else .27)
        axis=rail.tangent(x)+rail.T*(.077*sin(k*8+rail.s))
        pts=[rail.wire(x,j) for j in jset]
        radii=[SECTION[j][2] for j in jset]
        if rail.s>0 and k==3:
            clipped,sizes=spare_lead(shop,rail,x)
            pts.extend(clipped)
            radii.extend(sizes)
        cord='lace' if rail.s>0 and k==3 else ('ivory','duck','lace','bind','pearl','bind')[k]
        lace(m,pts,radii,axis.normalized(),guide,cord,
             (rail.s,k) in ((1,1),(-1,3)),(1.18,1.69,1.41,1.4,1.38,1.06)[k])
    if rail.s<0:
        # The opening view grazes these jackets almost end-on. Bind the
        # two ranks separately at first, then take them up under one knot.
        for f,js,material,width in ((.13,range(6),'duck',1.59),(.476,(0,1,2,3),'bind',1.91),
                                      (.792,range(6),'ivory',1.47)):
            x=rail.anchor(23,f)
            lace(m,[rail.wire(x,j) for j in js],[SECTION[j][2] for j in js],
                 rail.tangent(x),rail.D-rail.T*.48,material,f<.15,width)
        # Two new lashings on the bound group behind the loose wire.
        for span,f,js,mat,tilt in ((30,.304,(0,1,2,3,5),'pearl',-.12),
                                   (30,.72,(0,4,5),'duck',.064)):
            x=rail.anchor(span,f)
            lace(m,[rail.wire(x,j) for j in js],[SECTION[j][2] for j in js],
                 (rail.tangent(x)+rail.T*tilt).normalized(),rail.D-rail.T*.58,mat,False,1.96)
    else:
        x=rail.anchor(31,.728)
        lace(m,[rail.wire(x,j) for j in range(6)],[r[2] for r in SECTION],
             (rail.tangent(x)+rail.T*.134).normalized(),rail.D,'pearl',False,1.47)
    for i,(span,f) in enumerate(TAGS[rail.s]):
        x=rail.anchor(span,f)
        p=rail.wire(x)
        axis=rail.tangent(x)
        turn(m,p,axis,[(-4,10.7),(-3.5,11.7),(3.5,11.7),(4,10.7)],'bind',14)
        across=-axis*rail.s
        down=-Z
        if (rail.s,span)==(-1,29):
            across+=Y*.66
            down-=Y*.18
        # A tally pinned against the lead twists differently from one
        # dangling freely under it.
        number=17+11*i-3*rail.s
        skew={25:-.32,31:.25}.get(number,.17-.185*i)
        if number==25:
            across+=.16*Y
        fold=p+rail.D*11.15
        paper=shop[rail.name+('tab' if span==29 else 'tags')]
        tag(paper,fold,across,down,number,skew)
        if span==29:
            paper.tab=(fold*.001,rail.s)


def chafe_cover(shop,rail):
    """Soft split loom sleeves over the three test leads. These are shorter
    sacrificial pieces at joints and turns. Wrap the triangle with a little
    ridge of stocking showing past each taped end."""
    m=shop[rail.name+'chafe']
    for i,(span,f,length) in enumerate(CHAFE[rail.s]):
        x=rail.anchor(span,f)
        tone='jacket' if i%3==0 else 'fibre' if i%4==0 else 'bind'
        patched = rail.s<0 and span==29 and length<100
        served = rail.s<0 and span==29 and length>100
        if patched:
            tone='faded'
        front=rail.s>0 and 29<=span<=32
        # The trailing boots are seen nearly end-on over the film back.
        # A slightly unravelled rim of the cloth shows past the black tape.
        trailing=front and span>=31
        if trailing:
            tone='canvas' if span==31 else 'jacket'
        if front and span==30:
            tone='fibre' if f<.4 else 'jacket'
        if rail.s<0 and span==30:
            tone='faded'
        # The boot follows the lay of the three cables.
        count_arc=6 if span in (26,29,30) else 3 if span<26 else 4
        def ring(k,extra):
            centres=[rail.wire(x+k,j) for j in (1,2,3)]
            bary=(centres[0]+centres[1]+centres[2])/3
            points=[]
            for c in centres:
                d=(c-bary).normalized()
                g=rail.s*X.cross(d)
                for j in range(count_arc):
                    a=pi/3*(2*j/(count_arc-1)-1.)
                    axis=d*cos(a)+g*sin(a)
                    r=TEST+extra+.09*sin(i+k*.44+3*a)
                    bias=.68*axis.dot(rail.T)
                    if front and not trailing:
                        # The boot has a slant cut. Let the three cores show
                        # in succession as they emerge from the split.
                        bias+=3.45*axis.dot(rail.D)-2.24*axis.dot(rail.T)+.51*cos(4*a+i)
                    if trailing:
                        bias+=3.7*axis.dot(rail.D)-2.1*axis.dot(rail.T)+.54*cos(3*a)
                        edge=max(0.,(abs(k)-h+5.)/5.)
                        r+=.26*cos(3*a+.44*k)+edge*(.57+.43*sin(4*a))
                        bias+=edge*(.95*cos(7*a)+.33*sin(3.4*a))
                    if served:
                        # The slit sleeve has been cut obliquely. Just past
                        # the last turn of thread it opens up on the split.
                        end=max(0,(k-h+9)/9)
                        bias+=axis.dot(rail.D*2.75-rail.T*1.31)
                        r+=.14*sin(6*a+k*.05)+.16*sin(2*a+.8*k)
                        bias+=end*(.81*sin(4*a+1.2)+.46*sin(8*a+.6))
                        r+=end*max(.0,axis.dot(-Z))**4*1.1
                        r+=.26*max(0,axis.dot(rail.D))**3
                    if patched:
                        bias+=2.21*axis.y+1.36*axis.z+.6*sin(5*a)
                        r+=.28*cos(2.45*a+.85*k)+.13*sin(7.2*a)
                    points.append(c+axis*r+X*bias)
            return points[::rail.s]
        h=length/2
        steps=[(-h,.04),(-h,.76),(-h+1.48,.93),(-h+3,.72)]
        keys=[tone,tone,tone]
        if length>60:
            steps.extend([(-h+4,1.31),(-h+12,1.28),(-h+12.5,.92),(-h+16,.78)])
            yarn='porcelain' if trailing else 'lace'
            keys.extend((['pad',yarn,'faded'] if front and f>.4 else ['tape']*3)+[tone])
        count=11 if patched else 4
        for j in range(1,count+1):
            steps.append(((h-16)*(2*j/(count+1)-1),.84+.13*sin(1.3*j)))
            keys.append(tone)
        if served:
            # Staggered tension of the four final turns. The last crosses
            # back over the first three so the tuck lies under the crossing.
            for j in range(4):
                k=h-15.7+2.7*j
                steps.extend([(k,.81),(k+.48,1.64),(k+1.9,1.58),(k+2.4,1.)])
                keys.extend([tone,'faded','canvas' if j==2 else 'lace','faded'])
            steps.extend([(h-4,.95),(h-1.4,1.13),(h-.5,1.02),(h,.85),(h,.03)])
            keys.extend([tone,tone,'fibre','fibre','faded'])
            turn_rings=[]
            outer=ring(h-10.2,1.72)
            inner=ring(h-10.2,.72)
            for j,(q,inside) in enumerate(zip(outer,inner)):
                n=(q-inside).normalized()
                q=q+X*(4*sin(tau*j/len(outer)-1.72))
                turn_rings.append([q-X*.96-n*.87,q+X*.96-n*.87,q+X*.76+n*.58,q-X*.76+n*.58])
            m.loft(turn_rings+turn_rings[:1],'lace',True,False)
        else:
            overlap=14.5 if front and not trailing else 11.
            steps.extend([(h-overlap,.75),(h-overlap+.84,1.37),(h-5,1.18),(h-4,.84),
                          (h-.55,.78),(h,.62),(h,.03)])
            edge=('bind' if trailing else 'ivory' if f<.4 else 'duck') if front else 'tape'
            keys.extend([tone,'tape',edge,'tape',tone,'faded' if front else tone,tone])
        inside=5 if served or patched or length>125 else 2
        for j in range(1,inside+1):
            steps.append((h*(1-2*j/inside),-.11))
            keys.append(tone)
        m.loft([ring(k,b) for k,b in steps],keys,
               [abs(s[0]-r[0])>.42 for r,s in zip(steps,steps[1:])],False)


def helical_seam(m,p,axis,guide,h,key):
    """Pressed overlap across the turns of the electrical tape."""
    a,b=cross_frame(axis,guide)
    turns=(2*h-17)/10.8
    rings=[]
    count=round(16*turns)
    for i in range(count+1):
        f=i/count
        angle=turns*tau*f-.83
        n=a*cos(angle)+b*sin(angle)
        along=axis*((h-8.5)*(2*f-1))
        q=p+along+n*12.51
        r=.38+.12*sin(angle*1.18)
        rings.append([q-axis*.46-n*.44,q+axis*.48-n*.44,
                      q+axis*.39+n*r,q-axis*.33+n*(r*.46)])
    m.loft(rings,key)


def rub_trace(m,wire,x,guide,length,width,tone,n=LEAD_SIDES):
    """Transfer from the edge of a ferrule drawn along the insulation.
    Interpolate the finished jacket mesh, including its sag and twist."""
    loops=[wire.vertices[i:i+n] for i in range(0,len(wire.vertices),n)]
    xs=[sum(v.x for v in loop)/n for loop in loops]
    def sample(y):
        k=bisect_right(xs,y)-1
        f=(y-xs[k])/(xs[k+1]-xs[k])
        return [a.lerp(b,f) for a,b in zip(loops[k],loops[k+1])]
    section=sample(x)
    c=sum(section,V())/n
    corner=max(range(n),key=lambda j:(section[j]-c).dot(guide))
    a,b=corner,(corner+1)%n
    rings=[]
    for k in range(6):
        f=k/5
        loop=sample(x+length*f)
        side=(loop[b]-loop[a]).normalized()
        out=X.cross(side)
        centre=loop[a].lerp(loop[b],.32+.107*sin(k*.61))
        w=width*(.96+.21*sin(k*5.3))*(.19 if k in (0,5) else 1)
        rings.append([centre-side*w-out*.10,centre+side*w-out*.10,
                      centre+side*w+out*.065,centre-side*w+out*.065])
    m.loft(rings,tone)


def old_binding(m,rail,wire):
    """Broken gum left by an earlier piece of adhesive tape. The two edges
    are all that collected dust. Use the actual section of the grey jacket."""
    starboard=rail.s>0
    x=rail.anchor(29,.415) if starboard else rail.anchor(26,.884)
    n=TRUNK_SIDES
    loops=[wire.vertices[i:i+n] for i in range(0,len(wire.vertices),n)]
    axes=[sum(v,V())/n for v in loops]
    stations=[v.x for v in axes]
    guide=rail.D+rail.T*.32
    k=bisect_right(stations,x)-1
    index=max(range(n),key=lambda j:(loops[k][j]-axes[k]).dot(guide))
    def surface(x0,sector):
        u=bisect_right(stations,x0)-1
        f=(x0-axes[u].x)/(axes[u+1].x-axes[u].x)
        h=int(sector+n)
        def point(i):
            return loops[i][h%n].lerp(loops[i][(h+1)%n],sector+n-h)
        p=point(u).lerp(point(u+1),f)
        return p,(p-axes[u].lerp(axes[u+1],f)).normalized()
    # Each trace stops well short of a complete machine-made ring.
    for start,stop,offset,width,mat in (
            (-3,1.2,0,2.35,'faded'),(1.7,3.04,.1,1.1,'fibre'),
            (-1.54,2.4,-9 if starboard else -14,1.46,'faded')):
        loops2=[]
        for i in range(13):
            f=i/12
            h=(1-f)*start+f*stop
            y=x+offset+.85*sin(1.44*h)+.3*sin(i*1.8)+.44*h
            w=width*(.76+.29*sin(i*2.48))*sin(pi*f)**.41+.06
            p,u=surface(y,index+h)
            q,v=surface(y+w,index+h)
            loops2.append([p-u*.3,p+u*.14,q+v*.11,q-v*.3])
        m.loft(loops2,mat)
    rub_trace(m,wire,x-27,guide,24,.31,'dust',n)
    rub_trace(m,wire,x-38,guide+rail.T*.72,31,.45,'faded',n)


def cable_rubs(shop,rail):
    """A few dark pressure marks and fine pale rubs close to the boots."""
    m=shop[rail.name+'wear']
    old_binding(m,rail,shop[rail.name+'main'])
    orient=-Z if rail.s<0 else rail.D
    rng=Random(SEED+39*rail.s)
    positions=((-1,29,.573,1),(-1,29,.813,2),(-1,26,.854,1),
               (1,29,.49,1),(1,30,.115,3))
    for s,i,f,j in positions:
        if rail.s!=s:continue
        x=rail.anchor(i,f)
        src=shop[rail.name+'test'+str(j)]
        if s<0 and i==29:
            # Scuffed lacquer where the test bundle was pulled through the
            # sleeve. Only one short strip of the old black print survives.
            if j==1:
                rub_trace(m,src,x-96,orient,23,.45,'faded')
                rub_trace(m,src,x-84,orient-Y*.5,19,.22,'dust')
            else:
                for dx,w in ((-6,1.4),(3,3.5),(12,2.4),(23,6.7)):
                    rub_trace(m,src,x+dx,orient,w,.91,'fibre')
            continue
        for r in range(5):
            rub_trace(m,src,x+r*11+rng.uniform(-1,1),orient,
                      rng.uniform(4,10),rng.uniform(.48,.88),'fibre' if r!=1 else 'faded')
        rub_trace(m,src,x-17,orient-Y*.47,19,.23,'dust')


def canvas_cuff(m,p,axis,guide,h):
    """Cloth tally sleeve. Raised overlap and broken old inspection lines."""
    u,v=cross_frame(axis,guide)
    n=20
    def pos(a,z,r):
        lift=.22*cos(3*a+.24*z)+.14*sin(5*a-.12*z)+.45*exp(-((a-.62)/.17)**2)
        return p+axis*(z+.84*sin(2*a-.5)+.46*cos(a+.65))+(
            u*cos(a)+v*sin(a))*(r+lift)
    profile=((-h,10.39),(-h+.9,11.61),(-h+4,12.15),
             (-h+7,12.08),(-h+9,12.51),(-13,12.45),(-4,12.49),
             (6,12.58),(h-6,12.39),(h-3,11.97),(h,11.96),(h+.43,10.52))
    m.loft([[pos(tau*j/n,z,r) for j in range(n)] for z,r in profile],'canvas',True)
    # The gaps pass over the creased side facing the aisle.
    for start,stop,z,w,k in ((-.91,1.8,-15,2.81,'faded'),(-1.83,-.31,-9,1.6,'fibre'),
                           (-.14,.71,-8,1.68,'stamp'),(.9,2.4,-8,1.21,'faded'),
                           (-2.3,-.65,11,.83,'fibre'),(-.57,1.47,11,.9,'faded'),
                           (-1.6,-.28,15,2.08,'stamp'),(.16,1.16,15,1.93,'faded')):
        loops=[]
        for j in range(12):
            a=start+(stop-start)*j/11
            b=z+.74*cos(a*1.3+1)+.35*sin(a*4)
            width=w*(1+.16*cos(a*11.58))
            loops.append([pos(a,b,11.38),pos(a,b+width,11.38),
                          pos(a,b+width,12.73),pos(a,b,12.7)])
        m.loft(loops,k)


def wire_mark(m,rail,x,j,length,ink,tone,style):
    """Painted ID bands on rolled cloth tubes. The open edge follows
    the jacket, the cut is on a bias and the two ends are compressed."""
    r=SECTION[j][2]
    n=14 if j==0 else 10
    marks=[(0.,-.35),(.012,.74),(.085,1.19),(.19,1.13),(.31,1.16),(.67,1.14),
           (.698,1.21),(.81,1.17),(.86,1.1),(.954,1.06),(.995,.73),(1.,-.35)]
    keys=['faded',tone,tone,ink if style!=2 else tone,tone,tone,
          ink,'faded' if style==1 else tone,tone,tone,'fibre']
    rings=[]
    for f,h in marks:
        a=x+length*(f-.5)
        p=rail.wire(a,j)
        guide,cross=cross_frame(rail.tangent(a,j),rail.D)
        ring=[]
        for k in range(n):
            b=tau*k/n
            normal=guide*cos(b)+cross*sin(b)
            axial=(1.2+.86*style)*cos(b+.28*style)+.23*sin(3*b+8*f)
            radius=r+h+.11*sin(2*b+f*3+.57*style)+.15*cos(3*b-f*18)
            ring.append(p+X*axial+normal*radius)
        rings.append(ring)
    m.loft(rings,keys,True)


def marked_ends(shop,rail):
    m=shop[rail.name+'collars']
    if rail.s<0:
        wire_mark(m,rail,rail.anchor(30,.481),0,47,'tracer','porcelain',0)
    else:
        wire_mark(m,rail,rail.anchor(31,.333),0,31,'stamp','ivory',1)
    # A pair either side of a splice shares an ink. Other gauges were
    # identified independently, some before the harness went in.
    for span,f,j,length,ink,tone,style in (
        ((29,.332,5,17,'tracer','duck',1),(29,.658,5,12,'stripe','ivory',2),
         (30,.044,4,23,'stamp','canvas',2),(30,.268,0,31,'tracer','ivory',0),
         (30,.508,5,20,'tracer','duck',1),(31,.304,4,26,'fibre','ivory',1))
         if rail.s>0 else
        ((22,.79,5,31,'stamp','canvas',1),(23,.353,0,48,'stripe','duck',1),
         (27,.42,0,23,'tracer','duck',1),(29,.856,0,34,'fibre','ivory',2),
         (29,.619,5,21,'faded','pearl',1),(30,.17,5,28,'stamp','duck',2),(30,.763,0,29,'tracer','pearl',0),
         (31,.273,4,18,'fibre','duck',1))):
        wire_mark(m,rail,rail.anchor(span,f),j,length,ink,tone,style)


def rewrapped(m,p,axis,rail,h):
    """Several passes with a roll of rubberised cloth. The ridge is the
    overlapping edge, with one rising crease under tension on the far lip."""
    u,v=cross_frame(axis,rail.D)
    # Wide first pull, a short overlapping third pass around the split.
    steps=(0,.247,.549,.721,1.)
    n=22
    def loop(z,r,progress):
        points=[]
        for j in range(n):
            a=tau*j/n
            shift=sin(.16*z+.25)+.6*sin(2*a-.06*z)+.45*cos(5*a-.01*z)
            # The seam leans towards the duct, steepest in the middle.
            axial=z+shift+cos(a+.84+progress*1.9)*(1.37+5.06*sin(pi*progress)**2)
            radius=r+.15*sin(.36*z+.4+2*a)+.094*sin(5*a+.83)+.11*cos(a*4+.18*z)
            radius+=.58*exp(-((sin(a+.52+.019*z))/.17)**2)*exp(-((z+14)/10)**2)
            points.append(p+axis*axial+(u*cos(a)+v*sin(a))*radius)
        return points
    loops=[loop(-h,10.63,0),loop(-h+.2,11.59,0)]
    keys=['tape']
    for begin,end in zip(steps,steps[1:]):
        for k,(fraction,r) in enumerate(((.044,12.54),(.292,12.39),(.79,12.14),(.91,12.1),(.99,12.02))):
            f=begin+(end-begin)*fraction
            loops.append(loop((2*h-.65)*f-h,r,f))
            keys.append('bind' if k==0 else 'tape')
    loops.append(loop(h,10.63,1))
    keys.append('bind')
    m.loft(loops,keys,True)


def tape_tail(m,p,rail,axis,key):
    """A little lift at the last turn. Narrowing tear on the outboard edge."""
    loops=[]
    # At the port repair the pull was from above. Let the loose corner
    # curl into the gap below the pearl wire, clear of the crossed coax.
    winding=-1 if rail.s<0 and abs(p.x-rail.anchor(29,.49))<1 else 1
    for j in range(11):
        f=j/10
        angle=(-.94 if winding<0 else -.39)+1.61*f
        n=rail.D*cos(angle)-rail.T*(winding*sin(angle))
        h=12.34+8.46*f**2.55
        side=(axis+n*(.19*f*f)).normalized()
        q=p+n*h+axis*(3.51-4.15*f**1.5+(18.3 if winding<0 else 0))
        w=5.6-1.13*f**2-.35*sin(j*2.9)
        tear=(-rail.D*sin(angle)-rail.T*(winding*cos(angle)))*(2.9*f**6)
        loops.append([q-side*w-n*.24+tear,q+side*w-n*.24,
                      q+side*w+n*.24,q-side*w+n*.24+tear][::rail.s*winding])
    m.loft(loops,key)


def sleeves(shop,rail):
    m=shop[rail.name+'sleeves']
    for i,(span,f) in enumerate(REPAIRS[rail.s]):
        x=rail.anchor(span,f)
        p=rail.wire(x)
        axis=rail.tangent(x)
        marked=(rail.s,span) in ((-1,21),(1,29))
        key='canvas' if marked else ('tape' if i!=1 else 'fibre')
        h=22+2*i
        steps=[(-h,10.7),(-h+.75,12.1),(-h+6,12.1),(-h+6.5,12.5),
               (h-6,12.5),(h-5.7,11.93),(h,11.93),(h+.32,10.9)]
        if marked:
            canvas_cuff(m,p,axis,rail.D,h)
        elif rail.s<0 and span==29:
            rewrapped(m,p,axis,rail,h)
        else:
            turn(m,p,axis,steps,key,16)
            if 29000<x<40000:
                helical_seam(m,p,axis,rail.D,h,key)
        if (rail.s,span) in TAPE_ENDS:
            tape_tail(m,p,rail,axis,key)


def old_mount(shop,rail):
    """Two actual holes in an unoccupied part of the web. The face of the
    sheet is a little duller where the old U clip used to sit."""
    x=rail.anchor(27 if rail.s<0 else 29,.8)
    m=shop[rail.name+'vacated']
    for a in (-42,42):
        p=rail.at(x+a,31,-29.7)
        n=rail.D
        u,v=X,rail.s*rail.T
        h=10.5
        # Thin sheet between a round hole and square perimeter, with a dark
        # inner bore and a narrow chamfer. No painted discs on an uncut tray.
        dirs=[u*cos(i*tau/24)+v*sin(i*tau/24) for i in range(24)]
        box=[p+d*(h/max(abs(d.dot(u)),abs(d.dot(v)))) for d in dirs]
        loops=[[b-n*1.6 for b in box],box]
        loops+=[[p+n*height+d*(r+.099*cos(j*.83))
                 for j,d in enumerate(dirs)] for height,r in
                ((0,7.95),(.047,6.02),(.04,3.51),(-.24,3.23),(-1.6,3.19))]
        loops.append(loops[0])
        # Dust stops in the old washer footprint, leaving just the
        # crescent of bright alloy where the head bit through the finish.
        m.loft(loops,['cold','cold','dust','washed','cad','pad','cold'],False,False)
        # Broken edge of the pale outline left by the old two-hole plate.
        if rail.s>0:
            for sign in (-1,1):
                strip=[]
                for j in range(9):
                    y=j*3.92+10.2
                    width=5.3+1.6*cos(j*1.61+sign)
                    c=p+u*(y*sign)+v*(sin(j*.61)+a*.024)+n*.046
                    strip.append([c-width*v-n*.23,c+width*v-n*.23,
                                  c+width*v+n*.07,c-width*v+n*.07][::sign])
                m.loft(strip,'satin')
        # Rub marks, half a turn of the old washer.
        for k in range(3):
            pts=[p+n*.073+(u*cos(f)+v*sin(f))*(6.4+.5*k)
                 for j in range(8) for f in (1.05*k-.5*a+j*.107,)]
            tube(m,pts,.103,'faded' if k==1 else 'cad',4,n)


# Rack drops ---------------------------------------------------------------

def cable_entry(m,rail,x,side):
    """A stamped end cheek folded around the cutout. Three eyelets take
    the through lines, the orange group passes through the bottom notch.
    The ferrule on the bigger jacket bears on the soft bush, not the wire."""
    t,d=rail.T,rail.D
    along=X*side
    rim=[(-40,-22),(21,-22),(25,-18),(25,16),(21,20),
         (-32,20),(-38,17),(-40,11)]
    section(m,rail.at(x),t,d,along,rim,-3,.92,'pad')
    strip=[(-47,-25),(28,-25),(30,-22),(30,20),(27,24),
           (-30,24),(-36,21),(-37,18),(22,18),(23,17),
           (23,-20),(21,-21),(-47,-21)]
    section(m,rail.at(x),t,d,along,strip,-4,2,'cold')
    # Rolled outer bead, lip seating against the panel and the narrow
    # compression step. Flare angles differ with the entry of each lead.
    for j in (0,4,5):
        r=SECTION[j][2]
        p=rail.wire(x,j)
        axis=rail.tangent(x,j)*side
        if j==0:
            step=[(-2,r+3.2),(2,r+4.3),(4.5,r+4.3),(6,r+2.8),(13,r+2.35),
                  (13.4,r+2.97),(17.1,r+2.94),(17.65,r+2.04),(21,r+1.96),
                  (23,r+1.15),(23.5,r-.3)]
            turn(m,p,axis,step,['boot','pad','pad','boot','steel','cad',
                                'steel','boot','pad','boot'],16)
        else:
            turn(m,p,axis,[(-1,r+2),(3,r+2.43),(5,r+1.47),(8,r+1.4),(9,r-.33)],
                 ['boot','pad','boot','pad'],10)
    h=rail.at(x,33,-7)
    turn(m,h,along,[(-1,4.6),(1,4.6),(1.8,3.45),(3,2.2)],'cad',10)
    screw_slot(m,h+along*3.01,along,.79*side)


def pressed_ribs(m,rail,x):
    """Rounded swages taper out into the thin removable cover. The first
    pair of ribs by the quarter-turn fastener have been pressed almost flat
    at the lip, where the cover has been pried off."""
    for i in range(SKIRT_RIBS):
        j=i-(SKIRT_RIBS-1)/2
        offset=x+j*11.24
        length=22-.39*sin(j*39)
        half=3.49+.16*cos(j*1.6)
        rows=[]
        # The side fillet runs into the flat sheet tangentially.
        section_xz=((-1,-.25),(-.86,.08),(-.73,.21),(-.62,.79),(-.47,.94),(-.27,1),
                    (.27,1),(.47,.94),(.62,.79),(.73,.21),(.86,.08),(1,-.25))
        for f,width,height in ((-1,.38,.04),(-.97,.72,.52),(-.91,.95,.92),
                               (-.79,1,1),(-.21,1,1),(.8,1,1),(.93,.93,.9),
                               (.975,.71,.53),(1,.34,.04)):
            dent=exp(-((f+.8)/.39)**2)*(.92 if j==-6 else .5 if j==-5 else 0.)
            rise=height*(3.91+.14*sin(j*2.8))*(1-dent)
            rows.append([rail.at(offset+u*width*half+.84*dent,6.5+length*f,
                                 29.56+(h*rise if h>0 else h))
                         for u,h in section_xz])
        start=len(m.faces)
        m.loft(rows,'skirt',True)
        for k in range(len(rows)-1):
            m.smoothing[start+(k+1)*len(section_xz)-1]=False


def keeper(m,rail,x):
    """Repaired captive fastener at the forward lower corner of the cover.
    Swivel eye lies against the sheet. The little folded reinforcing strip
    fits over the rim below it. All dimensions are local to the raceway."""
    n,t=rail.D,rail.T
    p=rail.at(x-85,-17.9,29.49)
    # The old punch has been taken out to fit a larger flanged bush.
    turn(m,p,n,[(-.62,8.7),(.52,8.49),(.97,7.06),(.97,6.34),
                (1.63,6.17),(1.63,5.4),(2.28,5.31),(4.22,4.29)],
         ['fibre','washed','steel','steel','pad','cad','alloy_edge'],18)
    # The eye is folded down and a little over centre.
    pivot=p+n*5.15
    a=(X*.842+t*.54).normalized()
    b=n.cross(a)
    turn(m,pivot,a,[(-6.82,1.35),(-6.48,2.46),(-3.35,2.46),
                    (3.35,2.55),(6.48,2.46),(6.82,1.35)],
         ['alloy_edge','cad','cold','cad','alloy_edge'],11)
    path=[]
    for i in range(21):
        angle=pi*i/20
        w=sin(angle)**.71
        path.append(pivot+a*(7.03*cos(angle)*(1+.31*w))-b*(21.2*w)+n*(2.37*w))
    tube(m,path,1.97,'tin',10,n)
    # Doubler wrapped around the bent hem beside the lock. Gasket visible
    # as a dark line on the inside of its return.
    section(m,rail.at(x-79),t,n,X,
            [(-25,24),(-29,24),(-32,22.5),(-42,22.5),(-44,21),(-44,18.9),
             (-46,18.9),(-46,21.7),(-43.1,25),(-33,25),(-29,27.5),(-25,28)],
            -10,10,'washed')
    for side in (-1,1):
        a=rail.at(x-79+side*6,-38,24.85)
        turn(m,a,n,[(-.2,3.27),(.82,3.1),(1.42,2.38),(1.63,1.03)],'cad',9)
    # A tear in the tightening mark extends over the edge of the washer.
    pts=[p+X*u+t*v+n*h for u,v,h in ((2.8,4.7,1.46),(3.28,5.2,1.56),
                  (3.87,6,1.05),(4.25,6.64,.68),(4.86,8.35,.03),(6.55,10.2,.1))]
    tube(m,pts,[.16,.61,.92,1.08,1.12,.19],'stripe',6,t)


def catch_tape(m,rail,x):
    """A pass of yellowing cloth over the other end of the turned lip.
    It rides over a swage and the edge bead. The last turn creases
    and lifts where the mechanic tore the tape with a fingernail."""
    t,n=rail.T,rail.D
    profile=[(6.,30.07),(2.,30.13),(-6.,30.04),(-11.1,30.),(-14.2,30.06),
             (-16,30.07),(-18.5,30.21),(-23.2,31.82),(-26,32.09),
             (-28,31.79),(-31,30.46),(-35.4,28.25),(-39.7,26.55),
             (-43.8,25.87),(-45.3,24.72),(-46.2,21.9),(-46.1,16.13)]
    rows=[]
    for i,(a,b) in enumerate(profile):
        f=i/(len(profile)-1)
        c=rail.at(x+55.4+f*8.1,a,b)
        low,high=profile[max(0,i-1)],profile[min(len(profile)-1,i+1)]
        along=(t*(high[0]-low[0])+n*(high[1]-low[1])).normalized()
        normal=along.cross(X).normalized()
        row=[]
        for k in range(7):
            v=k/6
            w=(v-.5)*(18.7-f*2.38)
            crease=.28*sin(6*v+i*.72)+.28*sin(21*v)+.09
            tear=(3.01*sin(5*v)+1.27*cos(18*v))*f**9+(3.6*v+1.1*sin(18.5*v))*(1-f)**10
            # Follow the end of the fifth swage, with an air pocket on
            # one side and an uneven pressure crease on the other.
            rise=0.
            if i<5:
                r=abs(w+f*8.1-.8)
                rise=(4.47*exp(-(r/4.1)**2)+4.56*exp(-((11.24-r)/3.83)**2))
                rise*=1 if i<4 else .9
            row.append(c+X*w+normal*crease+along*tear+n*rise)
        rows.append([p-.33*normal for p in row]+[p+.25*normal for p in row[::-1]])
    m.loft(rows,['duck']*14+['canvas','faded'],True)


def lid_hardware(m,rail,x):
    """Two hinge pins trapped between the folded edges of the lid and
    the channel. The old pin is dark in its centre, bright at the knuckles."""
    t,n=rail.T,rail.D
    for offset,finish in ((-55.2,'washed'),(42.9,'cold')):
        p=rail.at(x+offset,39.9,31.7)
        block(m,p-t*6.6-n*.05,X,t,n,14,9.8,3.25,finish,.97)
        block(m,p-t*5.44-n*2.0,X,t,n,17,10.2,1.95,'pad',.48)
        block(m,p-n*5.65-t*.53,X,n,t,29,8.6,3.1,'cold',.86)
        turn(m,p,X,[(-16.7,1.9),(-16,2.42),(15.6,2.42),(16,1.95)],'steel',10)
        for a,b,k in ((-14.8,-7.69,'cad'),(-7.33,7.33,finish),(7.7,14.77,'cad')):
            turn(m,p,X,[(a,3.5),(a+.65,4.35),(b-.73,4.35),(b,3.57)],
                 ['alloy_edge',k,'tin'],12)
        turn(m,p-8.74*t,X.cross(t),[(.94,2.97),(1.82,3.04),(2.66,2.31)],'cad',10)
    # The cream return passes through a cloth-cored insulating bush.
    a=rail.wire(x-92,4)
    turn(m,a,-rail.tangent(x-92,4),[(4.2,4.57),(5,6.18),(7.1,6.17),(8.3,5.51),
         (9.2,5.28),(15.3,4.98),(15.6,4.52),(17.28,4.42),(18.4,2.91)],
         ['pad','washed','tin','fibre','canvas','stripe','faded','boot'],12)


def breakout(shop,rail,i,x):
    """Four terminal boxes. At IAP the flight-test conductors come through
    a longer lined opening in the ribbed skirt of the raceway instead."""
    m=shop['tap_%d'%(i+1)]
    t,d=rail.T,rail.D
    slot=(i==IAP)
    w=IAP_COVER_WIDTH if slot else 110+4*i
    p=rail.at(x,-5,-4)
    q=rail.at(x,-53,-2.6)
    if slot:
        # The lip is cut away on the inboard lower corner. Black rubber edging,
        # folded sheet returns and a row of short stiffening flutes.
        profile=[(-53,-32),(41,-32),(41,26),(39.5,28),(-24,28),
                 (-26,26),(-26,19),(23,19),(24,18),(24,-22),
                 (22,-24),(-53,-24)]
        section(m,rail.o,t,d,X,profile,x-w/2,x+w/2,'cold')
        block(m,rail.at(x,7,28),X,t,d,w-1,65,3.2,'skirt',1.12)
        block(m,rail.at(x,-42,.8),X,d,t,w-23,34,12,'boot',1.66)
        pressed_ribs(m,rail,x)
        lid_hardware(m,rail,x)
        catch_tape(m,rail,x)
        block(m,rail.at(x,-29.8,24.45),X,t,d,w-42,3.1,2.45,'boot',.78)
        # Exposed metal where the painted edge has been levered back.
        for a,b in ((-82,-64),(-50,-38),(-33,-24),(26,31),(49,61)):
            pts=[rail.at(x+a+(b-a)*j/7,-22.88+.44*sin(j*3.27),29.58) for j in range(8)]
            tube(m,pts,[.15,.69,.57,.94,.65,.76,.35,.048],'alloy',6,t)
        for side in (-1,1):
            cable_entry(m,rail,x+side*w/2,side)
            block(m,q+X*81.6*side+d*7+t*6.7,X,d,t,20,43,18,'cold',1.7)
            block(m,q+X*70.9*side+d*7+t*7,X,d,t,3.5,43,20,'pad',.9)
            block(m,rail.at(x+side*83,-34,22),X,t,d,18,26,7,'skirt',1.64)
            for k in (-1,1):
                a=rail.at(x+side*86,k*25+6,29.36)
                # A broader washer under the repaired corner.
                repaired=side<0 and k<0
                if repaired:
                    keeper(m,rail,x)
                    continue
                r=4.35
                turn(m,a,d,[(0,r),(.83,r-.04),(.95,3.48),(1.74,3.42),(2.4,2.78)],
                     ['alloy','alloy','cad','alloy'],14)
                screw_slot(m,a+d*2.45,d,1.4*cos(side+2*k))
                if k>0 and side>0:
                    block(m,a+d*2.37+t*1.54,X,t,d,1.52,2.84,.23,'stripe')
                    block(m,a+d*.89+t*4.54,X,t,d,1.61,2.32,.24,'stripe')
        for k in (-1,1):
            block(m,rail.at(x,k*32+6.5,30.23),X,t,d,w-15,2.3,2.6,'cold',.81)
        # A short turned return on the thin slot edge. Scars in the finish
        # run with the extraction direction and break up the glint.
        section(m,rail.at(x),t,d,X,[(-26,26),(-28,26),(-32,23),
                (-40,23),(-42,21.5),(-42,19.5),(-39,18.9),(-39,20.4),
                (-31.5,20.4),(-25,24.4)],-80,80,'skirt')
        block(m,rail.at(x,-42,20.8),X,t,d,w-35,4.6,6.2,'pad',1.76)
        # Rolled edge above the rubber grommet, brightened where cables
        # have been pulled across it. Keep the seam irregular near the bolts.
        for a,b,k in ((-68,-43,'washed'),(-42,6,'alloy_edge'),(6,62,'cold')):
            pts=[rail.at(x+a+(b-a)*j/10,-39.45+.19*cos(j+1),23.2+.09*sin(j+a))
                 for j in range(11)]
            tube(m,pts,1.12,k,8,t)
        for a,b in ((-77,-61),(-53,-48),(-38,-14),(23,37),(43,50)):
            pts=[rail.at(x+a+(b-a)*j/6,-38.1+.67*cos(a+j),23) for j in range(7)]
            tube(m,pts,[.16,.89,.61,.94,.82,.44,.08],'cad',5,t)
        block(m,rail.at(x,-52,-16),X,d,t,w-22,5,4.5,'boot',1.6)
    else:
        block(m,p,X,t,d,w,94,57,'cold' if i==2 else 'rack',3.5)
        block(m,p+d*28.7,X,t,d,w-2,91,3,'gasket',.9)
        block(m,p+d*31.6,X,t,d,w-1.4,92,4.9,'cold' if i%2 else 'rack',1.65)
        for k in (-1,1):
            for h in (-1,1):
                a=p+X*(w*.5-9)*k+t*36*h+d*33.8
                turn(m,a,d,[(-.3,4.4),(1.2,4.4),(2.4,3.2)],'cad',10)
                screw_slot(m,a+d*2.45,d,cos(h*i+k*6)*1.64)
            # Chafe rubbers around the two passing looms
            block(m,rail.at(x+k*(w*.5),-8,-4),t,d,X,58,41,10,'pad',4.1)
        turn(m,q,-t,[(-2,21),(2.8,21),(5,19),(10,18),(11.4,16)],'boot',16)
        turn(m,q,-t,[(2.2,20.46),(3.6,20.46),(5.2,19.4)],'cad',16)
    return q


def screw_slot(m,p,n,angle):
    a,b=cross_frame(n)
    u=a*cos(angle)+b*sin(angle)
    block(m,p,u,n.cross(u),n,5.8,.97,.14,'pad')

def plug(shop,i,p):
    m=shop['plug_%d'%(i+1)]
    # Most of this fitting sits behind the edge of the top drawer.
    boss=24 if i==IAP else 16
    # The compressed gasket bears down on the rack's socket at p.
    turn(m,p,Z,[(-.48,19.2),(3,19.2),(3,20.1),(5.2,21.5),(16,21.5),
                (17.6,20),(17.6,16.8),(23.5,16.8),(26,15.1)],
         ['pad','alloy','alloy','cad','alloy','steel','steel','cad'],boss)
    turn(m,p,Z,[(24,16.1),(27,17),(34,16.7),(35,16.1)],'cold',8,False,.22*i)
    turn(m,p,Z,[(34,16),(37,16),(39,15.4),(41,14.1),(44,14.8),(45,14.8),
                (47,13.6),(49.5,14.25),(51,14),(54.4,12.9)],'boot',16 if i==IAP else 12)
    for j in range(20):
        a=tau*j/20+.74*i
        normal=X*cos(a)+Y*sin(a)
        block(m,p+normal*21.46+Z*10.6,Z,normal.cross(Z),normal,9,2.1,1.08,'cold')
    for h in (-1,1):
        a=p+Z*29+X*16*h
        turn(m,a,X*h,[(-1,3),(1,3),(1.5,2.7)],'cad',10)
    return p+Z*51


def cubic(p,a,b,q,t):
    s=1-t
    return p*s**3+a*(3*t*s*s)+b*(3*t*t*s)+q*t**3


def sag_path(i,rail,p,q):
    """Two cubic bends. Equal tangent on the shoulder and a straight run into
    the bottom boot. The length of the spare bight differs at each rack."""
    dx,h=q.x-p.x,p.z-q.z
    to_wall=rail.s*Y
    mid=V((p.x+dx*THROAT[i],rail.s*BELLY[i],p.z-h*(.51+.064*cos(i*4))))
    travel=X*(dx*.276)-Z*(h*.181)-to_wall*13
    a=p-rail.T*(h*.47)
    if i==IAP:
        # A broad bend through the first lashing. Bring the bundle off the
        # liner gradually, leaving the tighter turn for the rack end.
        travel=X*(dx*.325)-Z*(h*.247)-to_wall*5
        a=p-rail.T*(h*.386)
    b=q+Z*min(121,h*.51)
    pts=[]
    for k in range(BENDS+1):
        f=k/BENDS
        if f<.5:
            pts.append(cubic(p,a,mid-travel,mid,f*2))
        else:
            pts.append(cubic(mid,mid+travel,b,q,f*2-1))
    return pts


def follow_frame(path,rail):
    """Carry the socket section around a curved cable without a twist jump."""
    # Transport a section normal along the centreline. Correct the slight
    # accumulated roll along the length to square both boots with their seats.
    u=X.copy()
    frames=[]
    for k in range(BENDS+1):
        tangent=(path[min(k+1,BENDS)]-path[max(0,k-1)]).normalized()
        u,v=cross_frame(tangent,u)
        frames.append((u,-rail.s*v,tangent))
    a=atan2(X.dot(frames[-1][1]),X.dot(frames[-1][0]))
    for k,(u,v,tg) in enumerate(frames):
        f=k/BENDS
        t=a*f*f*(3-2*f)
        yield (u*cos(t)+v*sin(t),v*cos(t)-u*sin(t),tg)


def fan_weight(f):
    t=min(1.,f/FAN_LENGTH)
    return 1-t*t*(3-2*t)


def drop_paths(rail,i,start,top):
    path=sag_path(i,rail,start,top)
    frames=list(follow_frame(path,rail))
    arms=[[] for j in range(BRANCHES[i]+1)]
    for k,(p,(u,v,tg)) in enumerate(zip(path,frames)):
        f=k/BENDS
        w=sin(pi*f)**2
        # Spare slack taken out by knots, not by a single common sweep.
        loosen=w
        for restraint in DROP_TIES[i]:
            loosen*=1-exp(-((f-restraint)/.094)**2)
        for j,arm in enumerate(arms):
            a,b=CORE[j]
            mult=1+loosen*(.29+.22*cos(j*3+i))
            if i==IAP:
                # Short fan above the first lashing. Leave the ivory return
                # independent of the bound group and proud of the wall.
                fan=fan_weight(f)
                if j==2:
                    # The stiffer orange branch turns towards its neighbours
                    # early, leaving a longer straight length at the knot.
                    g=min(1.,f/FAN_LENGTH)
                    a+=41*(1-g)**3*(1+3*g)+.44*w
                    # Leave a little room for the insulation to turn about
                    # the lashing. The shoulder of the bend spans the knot.
                    a+=3.6*exp(-((f-.239)/.098)**2)
                elif j==3:
                    a-=28*fan+.42*(1-fan)
                # The black branch carries more spare length, riding away
                # from the lighter conductors in the turn then closing up.
                interval=(f-DROP_TIES[i][0])/(DROP_TIES[i][1]-DROP_TIES[i][0])
                if 0<interval<1:
                    bow=sin(pi*interval)**2
                    if j==3:
                        a-=12.2*bow
                        b+=2.5*bow
                    elif j==2:
                        a+=7.25*bow
                        b-=5.5*bow
                if j==1:
                    # Reach in X is relative to the tube, so the bend
                    # stays clear as the normal rolls below it.
                    # The free arc parts from the black return soon
                    # after the gland. Keep both end tangents captive.
                    kick=w*(1-f)**2
                    lead=p+u*a+v*b-X*(48*(1-f)**4*(1+4*f)+63*w+73*kick)-Y*w*18-Z*w*19
                    arm.append(lead)
                    continue
            arm.append(p+(u*a+v*b)*mult)
    return arms,frames


def gather(m,p,axis,rad):
    turn(m,p,axis,[(-9.7,rad+2.1),(-7,rad+2.1),(-5,rad+1.48),
                   (2,rad+1.36),(3.2,rad+.83)],'boot',12)
    turn(m,p,axis,[(-7,rad+2.9),(-4.5,rad+2.9),(-4,rad+2)],'cad',12)
    # Split insulating collars on the branches as they clear the edging.
    if rad>=3.5:
        turn(m,p,axis,[(1.8,rad+1.23),(3.6,rad+1.11),(5.8,rad+.76),
                       (6.5,rad+1.29),(8.7,rad+1.28),(9.8,rad-.25)],
             ['pad','boot','cold','cad','pad'],10)


def slot_gland(m,p,rail):
    """Soft elongated grommet under the lip of the IAP takeoff. Its flat
    sides allow the stripped harness to pass in two loose ranks."""
    t=-rail.T
    loops=[]
    for h,r in ((-GLAND_DEPTH,9.7),(-6.1,10),(-2.2,10),(-1.4,11.3),(2.95,11.3),
                (4.23,10.55),(4.55,9.02),(4.19,8.21),(2.89,7.98),(-GLAND_DEPTH,7.98)):
        ring=[]
        for side in (-1,1):
            for j in range(9):
                a=pi*(j/8-.5)
                ring.append(p+t*h+(X*(FAN_HALF_WIDTH-5+r*cos(a))+rail.D*(r*sin(a)))*side)
        loops.append(ring)
    m.loft(loops+loops[:1],['cad','boot','boot','pad','pad','pad','boot','boot','boot','boot'],
           [True,False,True,True,True,True,True,True,True,False],False)


def iap_bundle(m,arm,frames):
    """Unjacketed core at the cutaway. Thin conductors fanned at the lips,
    laced in situ like the IAP installation."""
    # Continue through the open grommet into the boot behind the skirt.
    inward=frames[0][2]*GLAND_DEPTH
    tube(m,[arm[0]-inward]+arm,IAP_CORE_R,'ivory',9)
    gather_at=5
    gathered=[]
    for j in range(CORE_CONDUCTORS):
        strand=[]
        for k,(p,(u,v,t)) in enumerate(zip(arm,frames)):
            f=k/BENDS
            open_out=fan_weight(f)
            a=tau*(j+.17)/CORE_CONDUCTORS
            a+=(1-open_out)*(.83*sin(5.1*f)-.41*f)+.014*sin(j*12.1+f*6)
            r=4.81+.041*sin(j*1.8+f*17)
            # A hand-arranged fan at the grommet. After the first lashing,
            # the small exposed conductors keep some of their original lay.
            pinch=exp(-((k-gather_at)/2.85)**2)
            lateral=(FAN_HALF_WIDTH+1.4*cos(j*3.1)-r)*open_out*(1-.64*pinch)
            # A group pulled through the opening together lies proud of
            # the rest between the lashings. Splay it towards the aisle,
            # letting the soft white conductor hang lowest on the turn.
            h=min(1.,max(0.,(k-17)/26))
            part=sin(pi*h)**2
            spread=part if j in (5,6) else 0.
            du=cos(a)*(r+lateral)-spread*(16.2 if j==5 else 10.9)
            dv=sin(a)*(r+1.17*open_out)-spread*(10.3 if j==5 else 15.6)
            strand.append(p+u*du+v*dv)
        # The fan at the slot takes the close view. Below, only the
        # tied cross sections and the outside of the bend need full sampling.
        kept=[p for k,p in enumerate(strand) if k<=gather_at or k%2==0 or
              k in (17,43,55)]
        tube(m,[strand[0]-inward]+kept,IAP_STRAND_R,
             ('porcelain','loom','ivory','pearl','porcelain','porcelain','pearl','ivory','tracer')[j],7,X)
        gathered.append(strand[gather_at])
    lace(m,gathered,[IAP_STRAND_R]*len(gathered),frames[gather_at][2],-Y,'bind')


def branch_wrap(m,path,centre,width,tone):
    """Cloth identification sleeve with a slightly angled overlapping turn."""
    rows=[]
    for f,r in ((-.5,.98),(-.47,1.18),(-.38,1.22),(-.21,1.17),(-.18,1.28),
                (.13,1.26),(.16,1.17),(.41,1.16),(.48,1.13),(.5,.98)):
        row=[]
        for j in range(10):
            a=tau*j/10
            k=centre+width*f+.145*sin(a+.77)+.047*sin(3*a+f)
            q=int(k)
            t=path[q+1]-path[q]
            u,v=cross_frame(t,X)
            row.append(path[q].lerp(path[q+1],k-q)+(u*cos(a)+v*sin(a))*(3.5*r))
        rows.append(row)
    m.loft(rows,['fibre',tone,tone,'faded',tone,'faded',tone,tone,'fibre'],True)


def drops(shop,rail,i):
    end=V(base.DROP_POINTS[i])*1000
    start=breakout(shop,rail,i,end.x+TAKEOFF[i])
    top=plug(shop,i,end)
    main=shop['drop_%d'%(i+1)]
    arms,frames=drop_paths(rail,i,start,top)
    rings=sorted(set(range(0,BENDS+1,DROP_STRIDE[i]))|{1,BENDS-1}|
                 {round(f*BENDS) for f in DROP_TIES[i]})
    for j,arm in enumerate(arms):
        if i==IAP:
            if j==0:
                slot_gland(main,arm[0],rail)
                iap_bundle(main,arm,frames)
                continue
            gather(main,arm[0],-rail.T,WIRE_RADII[j])
            if j==3:
                branch_wrap(main,arm,24.1,2.37,'duck')
            if j==2:
                # Pale, narrow chafe sleeve, partly slipped off the orange boot.
                p=arm[2]
                axis=(arm[3]-arm[1]).normalized()
                turn(main,p,axis,[(-8,4.38),(-7,5.46),(-4,5.65),(-1,5.61),
                                   (6,5.57),(7,5.12),(7.42,4.31)],
                     ['canvas','ivory','stripe','canvas','canvas','faded'],12)
        free=i==IAP and j==1
        dest=shop['IAP_free_return'] if free else main
        tube(dest,[arm[k] for k in rings],WIRE_RADII[j],'porcelain' if free else WIRE_TONES[j],
             FREE_SIDES if free else (9 if i==IAP or j==0 else 7),X)
        if free:
            flylead_marker(dest)
    for k,f in enumerate(DROP_TIES[i]):
        u=round(BENDS*f)
        js=[j for j in range(len(arms)) if (i,j)!=(IAP,1)]
        positions=[arms[j][u] for j in js]
        axis=frames[u][2]
        if i==IAP:
            # Lay the second knot over the actual outer ranks. Turn it
            # away from the first so its ends clear the free return.
            axis=(axis+frames[u][0]*(.09 if k==0 else -.16)).normalized()
        p=lace(main,positions,[WIRE_RADII[j] for j in js],axis,-rail.s*Y,
               'bind' if k==0 else 'lace',width=(1.53 if k==0 else 1.37) if i==IAP else 1.)
        if k==0 and i in DROP_TAGS:
            tag(main,p,-X,-Z+X*.18,25+3*i,-.12)

def bending_modes(centres):
    """Small-displacement modes of the free return, in metres.
    Project the prescribed motion to motions preserving the lengths of
    individual segments. Minimise curvature in the correction to keep the
    soft jacket from forming kinks. The two end rings are held at their seats.
    """
    import numpy as np
    p=np.array(centres)
    n=len(p)
    diff=np.diff(np.eye(n),axis=0)
    seg=diff@p
    # G @ displacement is the first-order change in squared length / 2.
    g=(diff[:,:,None]*seg[:,None,:])[:,1:-1,:].reshape(n-1,-1)
    lap=(diff.T@diff)[:,1:-1]
    w=np.eye(n-2)+54.*lap.T@lap
    b=np.linalg.solve(np.kron(w,np.eye(3)),g.T)
    project=b@np.linalg.solve(g@b,np.eye(n-1))
    def correction(dist):
        return np.pad((project@dist).reshape(-1,3),((1,1),(0,0)))
    def constrained(target):
        return target-correction(g@target[1:-1].ravel())
    f=np.linspace(0,pi,n)[:,None]
    # The broad upper bend moves most. Bias it to roll away from
    # the black return, with a delayed small torsional wave on the way back.
    a=constrained(np.sin(f)**2*(1+1.47*np.cos(f))*np.array([.004,-.006,-.003]))
    b=constrained(np.sin(f)**2*np.cos(f)*np.array([-.0035,-.004,.003]))
    # Store the second-order terms as well so the loose length does not
    # visibly stretch when both modes reach their peaks together.
    def second(u,v):
        return -.5*correction(((diff@u)*(diff@v)).sum(axis=1))
    return (a,b,second(a,a),second(b,b),2*second(a,b))


def flylead_marker(m):
    """A short glass-cloth tube on the free return. Keep each marker vertex
    attached to an interpolated jacket ring, including under deformation."""
    n=FREE_SIDES
    rings=[m.vertices[j:j+n] for j in range(0,len(m.vertices),n)]
    p=[sum(ring,V())/n for ring in rings]
    m.follows=[]
    for k,length,contrast in ((7.45,3.66,'tracer'),(30.7,1.39,'faded')):
        rows=[]
        for f,w in ((0,.93),(.033,1.22),(.08,1.37),(.23,1.36),(.34,1.32),
                    (.66,1.34),(.845,1.4),(.96,1.28),(1,.93)):
            row=[]
            for j in range(n):
                angle=tau*j/n
                t=k+length*f+.109*sin(angle+.44)+.04*sin(4*angle+.8*f)
                u=int(t)
                v=t-u
                gain=w+.033*cos(2*angle+.52*f)+.027*sin(5*angle+2.3*f)
                pt=p[u].lerp(p[u+1],v)
                q=rings[u][j].lerp(rings[u+1][j],v)
                row.append(pt+(q-pt)*gain)
                m.follows.append((u,v,j,gain))
            rows.append(row)
        colors=(['fibre','canvas','duck','faded','duck',contrast,'ivory','fibre']
                if k<20 else ['bind','tracer','tracer','tracer','tracer','tracer','tracer','bind'])
        m.loft(rows,colors,True)


def tab_flex(ob,fold,side):
    """The free foot of a linen marker stirs. The staple and turn stay put."""
    ob.shape_key_add(name=PREFIX+'Still',from_mix=False)
    data=ob.data.shape_keys
    data.name=ob.name+'_fold'
    axis=(Y*side+X*(.18 if side<0 else -.33)).normalized()
    # Signed angle and its shortening term let the label pass through
    # centre at full speed, with no ease or hold on the neutral pose.
    for term in ('Bend','Lift'):
        key=ob.shape_key_add(name=PREFIX+term,from_mix=False)
        key.slider_min=-1.
        for j,v in enumerate(ob.data.vertices):
            q=v.co-fold
            # Use a gradual bend across the crease, rigid movement below.
            n=axis.cross(q)
            amount=max(0.,min(1.,(-q.z-.002)/.006))
            a=.183*amount
            delta=sin(a)*n if term=='Bend' else (1-cos(a))*axis.cross(n)
            key.data[j].co=v.co+delta
        for f in range(-8,851,3):
            t=f/base.FPS
            v=.61*cos(tau*t*(1.21+.18*side)+side*.72+.23*sin(4.6*t))+.24*sin(tau*t*2.41+side*2.1)
            key.value=v if term=='Bend' else v*v
            key.keyframe_insert(data_path='value',frame=f)
    data.animation_data.action.name=ob.name+'_response'
    base.sequence(data)


def quiver(ob,p):
    """Movement of the unsupported cable only. Both tied ends and their
    dust caps stay with the harness at the shoulder."""
    ob.shape_key_add(name=PREFIX+'Still',from_mix=False)
    data=ob.data.shape_keys
    data.name=ob.name+'_loop'
    key=ob.shape_key_add(name=PREFIX+'Turn',from_mix=False)
    key.slider_min=-1.
    for j in range(17,64):
        # The unconstrained run between the two knots.
        a=(j-16)/(64-16)
        h=sin(pi*a)**2*.052
        for i in range(j*9,j*9+9):
            q=ob.data.vertices[i].co-p
            key.data[i].co+=X.cross(q)*sin(h)+X.cross(X.cross(q))*(1-cos(h))
    for f in range(-8,851,2):
        a=f/base.FPS
        key.value=.62*cos(tau*a*2.17+.34*sin(2*a))+.23*sin(tau*a*3.41+.73)+.10*sin(tau*a*.47)
        key.keyframe_insert(data_path='value',frame=f)
    data.animation_data.action.name=ob.name+'_response'
    base.sequence(data)


def shake(ob,follows):
    """The aircraft is very steady. Within the drop only the return quivers.
    Five ordinary shape keys, with continuous F handles before and after S5."""
    ob.shape_key_add(name=PREFIX+'Neutral',from_mix=False)
    data=ob.data.shape_keys
    data.name=PREFIX+'Free_return'
    r=FREE_SIDES
    vtx=[v.co.copy() for v in ob.data.vertices]
    end=(BENDS+1)*r
    centres=[sum(vtx[j:j+r],V())/r for j in range(0,end,r)]
    keys=[]
    for name,mode in zip(('Trailing','Roll','First','Second','Couple'),bending_modes(centres)):
        key=ob.shape_key_add(name=PREFIX+name,from_mix=False)
        keys.append(key)
        key.slider_min=-1.
        for j in range(1,len(centres)-1):
            # Rotate the ring about its centre with the displaced tangent.
            old=centres[j+1]-centres[j-1]
            new=old+V(mode[j+1]-mode[j-1])
            rot=old.rotation_difference(new)
            for k in range(j*r,j*r+r):
                key.data[k].co=centres[j]+V(mode[j])+rot@(vtx[k]-centres[j])
        for vertex,(u,f,j,gain) in enumerate(follows,end):
            centre=(centres[u]+V(mode[u])).lerp(centres[u+1]+V(mode[u+1]),f)
            a=u*r+j
            q=key.data[a].co.lerp(key.data[a+r].co,f)
            key.data[vertex].co=centre+(q-centre)*gain
    for frame in range(-8,850,2):
        t=frame/base.FPS
        a,b=[.55*sin(tau*t*(1.68+.14*i)+1.6*i+.38*sin(2.6*t))+
             .24*cos(tau*t*2.33+.3*i)+.135*sin(tau*t*4.3+i) for i in range(2)]
        for kb,value in zip(keys,(a,b,a*a,b*b,a*b)):
            kb.value=value
            kb.keyframe_insert(data_path='value',frame=frame)
    data.animation_data.action.name=PREFIX+'Airframe'
    base.sequence(data)


def build():
    collection=bpy.data.collections.new('LOOMS')
    bpy.context.scene.collection.children.link(collection)
    materials=finishes()
    shop=Shop()
    for s in (-1,1):
        rail=Rail(s)
        tray(shop,rail)
        saddles(shop,rail)
        trunks(shop,rail)
        servings(shop,rail)
        sleeves(shop,rail)
        marked_ends(shop,rail)
        cable_rubs(shop,rail)
        chafe_cover(shop,rail)
        old_mount(shop,rail)
        for i,point in enumerate(base.DROP_POINTS):
            if point[1]*s>0:
                drops(shop,rail,i)
    for name,m in shop.items():
        ob=m.commit(name,collection,materials)
        if name=='IAP_free_return':
            shake(ob,m.follows)
        elif hasattr(m,'tab'):
            tab_flex(ob,*m.tab)
        elif hasattr(m,'bight'):
            quiver(ob,m.bight)
