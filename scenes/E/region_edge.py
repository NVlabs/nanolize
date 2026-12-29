"""Port removable leading edge outside the two close RIB panels.

All dimensions in aircraft metres. s increases outboard, u is the chord
behind LE(s). A single enamel over the permanent Ogive reflects the animated
horizon. Scales of the small service marks are reconstructions.

For a camera change, start with rolled_band() for the angular width of the
catch, SEAL_MARGIN for interruptions and BURNISH for nearby returns.
BATCHES varies clearcoat roughness and weight by section. The closest
returns are s = 3.64 to 4.35 in S2 and 9.08 to 11.41 in S5. The positions
and timing are independent of shot selection. sheet_load() is baked on
the enamel and inserts alongside the common wing flex at shot setup.
The tables below are the counts. Move a head row together with its matched
polish halo, if present. Indices in BUFFED are zero-based.
"""
import math
import random
from bisect import bisect_right
from math import sin, cos, exp, sqrt, tau
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
import base, shared

SEED = 3760623
HEAD_SEED, PIT_SEED, CHIP_SEED = SEED+8, SEED+13, SEED+15
HEAD_SEGMENTS, DISTANT_SEGMENTS = 48, 32
HALO_SEGMENTS, WIPE_STEPS = 80, 48
RUNS = ((1.50, base.HERO[0]), (base.HERO[2], base.TIP_START))
STATIONS = tuple(s for s in base.SECTION if any(a<s<b for a,b in RUNS))
RETURN = base.STRIP
# Station, distance from the join, centres along each fitted edge.
HEAD_ROWS = (
    (2.69, -.018, (.325,.380,.435,.491)),
    (3.00,  .021, (.294,.357,.421,.484)),
    (3.32,  .020, (.387,.432,.476,.522)),
    (3.98, -.017, (.171,.232,.293,.353,.414,.475)),
    (6.74, -.021, (.132,.232,.332,.433)),
    (10.88, .023, (.119,.223,.326,.427)),
    (3.64, .018, (.178,.231,.286,.340,.393,.446,.499)),
    (4.35,-.019, (.268,.331,.395,.459)),
    (9.08, .021, (.271,.336,.401,.465)),
    (9.68,-.018, (.154,.224,.292,.361,.430)),
    (10.28,.023, (.158,.229,.298,.368,.437)))
BUFFED = ((0,2),(2,2),(5,1),(3,2),(6,0),(6,4),(9,0),(10,1))
# The return is backed by a thin flange. Short runs where the heads
# still print through the filler. Arc length is measured on the sweep.
# Start station, chord setback, pitch, number, print strength.
PRINTS = ((3.560,.505,.038,6,.74), (3.687,.499,.039,8,.88),
          (3.858,.498,.040,8,.58), (4.042,.505,.041,6,.71),
          (9.348,.524,.043,9,.73), (9.791,.523,.043,6,.64))
# Ageing of the seam compound. s, centre, approximate half length in u.
BRIDGES = ((2.69,.398,.029),(10.88,.257,.021),
           (3.64,.274,.022),(3.98,.411,.030),(9.68,.343,.028))
# On a few high points enamel lapped over the long bead. Lengths here
# are in span, approximately one third the distance along the seam.
LAPS = ((3.752,.011,.86),(3.931,.015,.59),(4.216,.024,.68),
        (9.615,.032,.65),(10.174,.047,.74))
# Smooth places on the roll, worked harder by the cloth.
BURNISH = ((2.704,.509,.117,.124),(3.335,.488,.105,.115),
           (3.670,.443,.065,.130),(3.963,.264,.045,.113),
           (9.410,.362,.103,.118))
# Paint batches. Inboard station, shift in coat roughness and weight.
BATCHES = ((2.69,.012,-.051),(3.32,.014,-.047),(3.64,-.007,.041),
           (3.98,.010,-.052),(4.35,.001,.047),(9.08,.006,-.083),
           (9.68,-.003,.047),(10.28,.009,-.03))
COOL = 3.64
THIN_COAT = (10.68,.164,.078,.112)
# Difference between a replacement, the older panel in front, and
# buffed returns. Keep the same substrate as the shared enamel.
RETOUCH = {3.32:.964,3.98:.943,4.35:1.014,9.08:.962,10.28:.972}
# Width of the dull strip where sealant has been cleaned off, measured
# outboard and inboard of a join. Other joins are nearly buffed away.
SEAL_MARGIN = {2.69:(.005,.013), 3.32:(.017,.007), 3.64:(.008,.004),
               3.98:(.006,.011), 4.35:(.006,.009), 9.68:(.019,.006),
               10.28:(.007,.013), 10.88:(.015,.008), 11.41:(.014,.010)}
# Wipes trail aft from seal edges. Origin, length, width, drift in s.
TRACES = ((2.692,.409,.140,.0045,.015),(2.998,.416,.111,.004,-.009),
          (3.317,.395,.103,.005,-.012),(10.881,.164,.166,.009,.003),
          (3.663,.389,.132,.0082,.004),(3.645,.108,.123,.0044,.014),
          (3.959,.292,.198,.0093,-.006),(4.012,.097,.125,.006,-.017),
          (9.666,.154,.226,.011,-.005),(9.405,.062,.205,.013,-.014),
          (10.303,.237,.188,.008,.005),
          (3.754,.258,.158,.007,-.017),(3.831,.374,.149,.005,.010))
WIPES = ((2.648,.303,.153,.00108,.006),(2.650,.316,.124,.00061,.0051),
         (2.655,.299,.074,.0008,.0049),(3.308,.355,.136,.0011,-.014),
         (3.303,.401,.097,.00076,-.009),
         (3.765,.064,.154,.0017,.006),(3.769,.083,.105,.0011,.005),
         (3.760,.114,.162,.0023,.008),(3.758,.122,.093,.0011,.007),
         (3.686,.297,.122,.0019,-.012),(3.682,.312,.139,.0011,-.010),
         (3.951,.245,.093,.0018,-.006),
         (9.382,.081,.174,.0019,-.008),(9.386,.077,.108,.0027,-.008),
         (9.400,.068,.196,.0016,-.009),(9.384,.099,.087,.0012,-.007),
         (9.675,.196,.124,.0031,-.009),(10.315,.091,.101,.0025,.005),
         (3.758,.246,.161,.0019,-.018),(3.754,.280,.111,.0014,-.017),
         (3.698,.408,.110,.0016,.013),(3.700,.427,.081,.0012,.010),
         (9.657,.242,.179,.003,.008),(9.655,.250,.116,.0016,.008))
HALOS = ((2.672,.435,.027),(3.340,.476,.031),
         (3.658,.393,.025),(3.963,.293,.029),(9.662,.154,.031),
         (10.303,.229,.033))
CHIPS = ((2.751,.319,.00185),(3.354,.372,.00135),(10.692,.094,.0020),
         (3.708,.147,.0029),(3.826,.112,.0024),(3.936,.084,.0034),
         (4.153,.125,.0032),(9.315,.146,.0025),(9.753,.126,.0030))
# Broken-up wear. Cluster s,u, scatter in x,s, number of impacts.
PEEN = ((2.788,.326,.022,.006,47),(3.374,.381,.021,.0055,38),
        (3.816,.128,.022,.008,35),(3.932,.099,.016,.006,23),
        (9.348,.126,.028,.012,39))
PINS = ((2.699,.452,.009,.0023,8),(3.328,.458,.010,.0037,9),
        (10.86,.248,.011,.0053,11),(3.676,.427,.010,.004,11),
        (3.775,.232,.012,.0043,7),(3.944,.350,.013,.0059,14),
        (9.667,.239,.014,.007,9),(10.202,.108,.018,.008,10))
UP = Vector((0,0,1))
AXES = (Vector((1,0,0)),Vector((0,1,0)),UP)
WHITE = shared._linear(shared.ENAMEL)[:3]

def smooth(t):
    t=max(0.,min(1.,t))
    return t*t*(3.-2.*t)

def bell(x):
    return exp(-x*x)

def sweep(s):
    return (base.LE(s+.001)-base.LE(s-.001))/.002

def rolled_band(s,u):
    """Slope of the polished crown, just behind the outer nose radius.
    A few tenths of a millimetre of fairing in cross section. Its
    changing normal compresses the reflected sky without painting a line."""
    if 3.47<s<4.66:
        # Short reaches of the inner pressing are flatter across
        # the nose than the adjoining extrusions. As the crown rolls
        # away, the spanwise take-up of polish varies by a few mm.
        flat=(.012*bell((s-3.706)/.104)+.008*bell((s-3.918)/.063)
              +.011*bell((s-4.075)/.078)+.007*bell((s-4.382)/.096))
        q=(u-(.139-.081*(s-3.70)+.006*sin(22.*s)))/.036
        return -flat*q*bell(q)
    taper=smooth((s-8.65)/.44)*smooth((11.56-s)/.45)
    # A gradual take-up on the back of the bend keeps the reflection
    # single through the shallower portions of the outer wing.
    shoulder=smooth((s-10.40)/.53)
    center=.122+.006*sin(8.3*s)+.070*shoulder
    q=(u-center)/(.052+.007*sin(6.7*s))
    return taper*(.019+.004*cos(11.*s))*q/sqrt(1.+q*q)*bell(.326*q)

def sheet_load(t):
    """Small changes of local slope under varying air load. Locked
    rivet lines. The very slow changes carry into the final hold."""
    a=.64*sin(1.713*t-.21)+.27*sin(2.87*t-.40)+.13*sin(4.36*t-.47)
    return a*(1.-.64*smooth((t+9.9)/3.7))

def interp(a,b,t):
    return a+t*(b-a)

def mix(a,b,t):
    return tuple(interp(x,y,t) for x,y in zip(a,b))

def attr(mesh, name, data, domain='POINT'):
    a=mesh.attributes.new('EDGE_'+name,'FLOAT_VECTOR',domain)
    a.data.foreach_set('vector',np.asarray(data,dtype=np.float32).ravel())

class Surface:
    """Fit inserts to the triangles actually rendered, including the final
    transition to the tip grid. Analytic Z alone can miss a rolled high point
    by more than the thickness of the film of paint."""
    def __init__(self):
        self.mesh=me=bpy.data.objects[base.OGIVE].data
        self.co=[v.co.copy() for v in me.vertices]
        self.ns=[v.normal.copy() for v in me.vertices]
        top=[t for t in me.loop_triangles if t.material_index in (1,2,3)]
        self.faces=[tuple(t.vertices) for t in top]
        self.loop_map=np.array([tuple(t.loops) for t in top],np.int32)
        self.tree=BVHTree.FromPolygons(self.co,self.faces,all_triangles=True)
        rows={}
        for p in self.co:
            s=-p.y
            rows[s]=min(p.x,rows.get(s,1.e3))
        self.rows=sorted(rows)
        self.le=[rows[s] for s in self.rows]

    def sample(self,s,u):
        # Use the linear leading edge of each grid interval near its nose.
        i=max(0,min(bisect_right(self.rows,s)-1,len(self.rows)-2))
        f=(s-self.rows[i])/(self.rows[i+1]-self.rows[i])
        q=base.port(s,u)
        q.x=interp(self.le[i],self.le[i+1],f)+max(.000015,u)
        q.z+=.3
        p,_,i,_=self.tree.ray_cast(q,-UP)
        if p is None:
            raise ValueError(f'EDGE point outside parent at {s:.6f}, {u:.6f}')
        a,b,c=self.faces[i]
        w=barycentric_transform(p,self.co[a],self.co[b],self.co[c],*AXES)
        n=(self.ns[a]*w.x+self.ns[b]*w.y+self.ns[c]*w.z).normalized()
        return p,n,i,w

    def inherit(self,mesh,triangles,weights):
        """The paint at either end of a fade must match the parent exactly,
        including the cooler replacement. Transfer just the fields used
        by this region. Do it once, at build, in the undeformed coordinates."""
        corners=self.loop_map[triangles]
        weights=np.asarray(weights,np.float32)
        for name,data in self.fields.items():
            attr(mesh,name,np.einsum('ijk,ij->ik',data[corners],weights))

def shader_node(t,name,x,y,label=''):
    n=t.nodes.new('ShaderNode'+name)
    n.location=(x*210,y*220)
    n.name='EDGE_'+(label or name)
    if label:
        n.label=label
    return n

def space_nodes(tree):
    """Keep the material editable in the saved file, including the inlays."""
    columns={}
    for n in tree.nodes:
        columns.setdefault(round(n.location.x/210),[]).append(n)
    heights={'TEX_NOISE':492,'MAP_RANGE':362,'SEPARATE_XYZ':156,
             'NEW_GEOMETRY':389,'ATTRIBUTE':276,'MIX':322,'VECTOR_MATH':291}
    for x,nodes in columns.items():
        ceiling=2000.
        for n in sorted(nodes,key=lambda n:-n.location.y):
            y=min(n.location.y,ceiling)
            n.location=(260*x,y)
            ceiling=y-heights.get(n.type,250)

def color_attr(t,name,x,y):
    a=shader_node(t,'Attribute',x,y,name)
    a.attribute_name='EDGE_'+name
    return a.outputs['Vector']

def bind(t,value,socket):
    if isinstance(value,bpy.types.NodeSocket):
        t.links.new(value,socket)
    else:
        socket.default_value=value

def calc(t,op,a,b,x,y,vec=False):
    n=shader_node(t,'VectorMath' if vec else 'Math',x,y)
    n.operation=op
    bind(t,a,n.inputs[0])
    if b is not None:
        bind(t,b,n.inputs[3 if op=='SCALE' else 1])
    return n.outputs[0]

def separate(t,v,x,y):
    n=shader_node(t,'SeparateXYZ',x,y)
    bind(t,v,n.inputs[0])
    return n.outputs

def contrast(t,v,lo,hi,x,y):
    n=shader_node(t,'MapRange',x,y)
    n.inputs[3].default_value=lo
    n.inputs[4].default_value=hi
    bind(t,v,n.inputs[0])
    return n.outputs[0]

def ramp(t,v,a,b,x,y):
    n=shader_node(t,'MapRange',x,y)
    n.interpolation_type='SMOOTHSTEP'
    n.inputs[1].default_value=a
    n.inputs[2].default_value=b
    bind(t,v,n.inputs[0])
    return n.outputs[0]

def noise(t,v,scale,detail,x,y,label):
    n=shader_node(t,'TexNoise',x,y,label)
    n.inputs['Scale'].default_value=scale
    n.inputs['Detail'].default_value=detail
    n.inputs['Roughness'].default_value=.55
    bind(t,v,n.inputs['Vector'])
    return n.outputs

def lacquer_map(surface):
    """Fixed paint history. Coordinates are carried by the moving mesh."""
    me=surface.mesh
    ts,tu,tw,td=THIN_COAT
    positions=np.zeros((len(me.vertices),3),np.float32)
    finish=np.zeros((len(me.loops),3),np.float32)
    paint=np.zeros_like(finish)
    margin=np.zeros_like(finish)
    waviness=np.zeros_like(finish)
    response=np.zeros_like(finish)
    scour=np.zeros_like(finish)
    stations=(RUNS[0][0],)+tuple(s for s in base.SECTION if s<base.TIP_START)+(base.TIP_START,)
    # Use the nominal main enamel as a boundary condition at the return.
    main=me.materials[0].node_tree.nodes['Principled BSDF']
    satin=main.inputs['Coat Weight'].default_value
    gloss=main.inputs['Coat Roughness'].default_value
    slot=me.materials.find(base.skin('EDGE').name)
    for face in me.polygons:
        if face.material_index!=slot:
            continue
        sm=-face.center.y
        if sm<RUNS[0][0]:
            continue
        k=bisect_right(stations,sm)
        station,end=stations[k-1:k+1]
        left=SEAL_MARGIN.get(station,(.004,.006))[0]
        right=SEAL_MARGIN.get(end,(.003,.005))[1]
        dr,dw=next(((r,w) for ss,r,w in BATCHES if station==ss),(0.,0.))
        for index in face.loop_indices:
            vid=me.loops[index].vertex_index
            co=surface.co[vid]
            s,u=-co.y,co.x-base.LE(co.y)
            positions[vid]=(co.x,s,u)
            # Guard bands at the RIB, TIP and main enamel transitions.
            fade=smooth(max(base.HERO[0]-s,s-base.HERO[2])/.14)*smooth((s-RUNS[0][0])/.14)
            # The main grid converges to the coarser tip grid in the last
            # 60 mm. Ease the high polish off before the columns move.
            setback=smooth((RETURN-u)/.073)
            stop=smooth((base.TIP_START-.051-s)/.104)
            blend=fade*(1.-setback*stop)
            fade*=setback*stop
            roll=sum(bell((s-a)/w)*bell((u-b)/d) for a,b,w,d in BURNISH)
            outer=smooth((s-9.16)/.829)*smooth((u-.004)/.087)
            thin=bell((s-ts)/tw)*bell((u-tu)/td)
            # Local polish varies in density in the last run of panels.
            inner=smooth((s-2.45)/.58)*smooth((4.82-s)/.72)
            root=smooth((s-3.36)/.19)*smooth((4.95-s)/.53)
            toe=smooth((s-8.70)/.33)*smooth((11.5-s)/.63)
            crown=bell((u-.127)/.134)*root+bell((u-.156)/.215)*toe*(.74-.66*smooth((s-9.55)/.42))
            # Broken-down polish. Isolated broad contact and small haze
            # patches let the sky return to its original width between.
            cloudy=fade*(.80*bell((s-3.801)/.055)*bell((u-.12)/.093)
                         +.47*bell((s-4.208)/.077)*bell((u-.084)/.100)
                         +.87*bell((s-9.437)/.076)*bell((u-.141)/.091)
                         +.51*bell((s-9.928)/.051)*bell((u-.118)/.063))
            weight=.81+fade*(dw+.11*roll+.026*outer-.675*thin+.079*inner)
            rough=.036+fade*(dr-.010*roll-.009*outer+.076*thin)
            weight-=.56*cloudy+.081*toe*fade
            rough+=.072*cloudy+.009*toe*fade
            weight+=blend*(satin-.81)
            rough+=blend*(gloss-.036)
            finish[index]=(min(.986,weight),rough,fade*(.005+.006*outer+.007*inner+.025*crown))
            # The two distances are interpolated independently down to zero
            # at the ends of each panel. Their minimum is taken in the shader.
            margin[index]=((s-station)/left,(end-s)/right,fade*(.38+.35*outer+.44*inner))
            r=(s-station)/(end-station)
            # Sub-millimetre variations in fit between constrained edges.
            angle=tau*r
            depth=fade*(.00057+.00181*outer+.0021*inner+.0041*crown)
            lip=rolled_band(s,u)*fade
            spring=sin(.5*angle)**2*fade*crown
            # Flex clamped between stations. The frame webs print
            # through the clear finish in the grazing views.
            response[index]=(spring*.0077*cos(16.*u+.43*k),
                             spring*.0068*sin(angle+1.7*k),0.)
            if 3.35<s<4.95:
                # On the inboard length the rolling change of normal
                # runs across the bend of the sheet. Use the derivative
                # across the sweep dx = du + LE'(s) ds, as at the lip.
                # This is a few tenths of a millimetre of spring.
                section=(u-.121-.018*cos(11.6*s))/.052
                arc=bell(section)*fade*root*sin(.5*angle)
                lean=arc*(.00785*sin(angle+.73*k)+.0061*section)
                response[index]=(lean,lean*sweep(s),0.)
            waviness[index]=(
                lip+depth*(.67*sin(3.71*k+7.6*u)+.44*sin(angle+8.3*u)),
                lip*sweep(s)+depth*(.89*cos(angle+2.7*k)+.59*sin(u*13+1.38*k)),0.)
            tone=1.-fade*(.034*roll+.043*thin+1.-RETOUCH.get(station,1.))
            white=mix(WHITE,(.740,.783,.796),fade if station==COOL else 0)
            paint[index]=tuple(v*tone for v in white)
            # Abrasion is concentrated on the forward face. A handful
            # of places on the removable pieces were buffed through
            # before the clear finish was renewed. All masks are fixed
            # in the same coordinates as the other lacquer fields.
            if 3.45<s<4.72 or 9<s<10.8:
                hard=(.77*bell((s-3.675)/.055)*bell((u-.143)/.056)
                      +.96*bell((s-3.879)/.070)*bell((u-.094)/.084)
                      +.84*bell((s-4.035)/.063)*bell((u-.099)/.054)
                      +.41*bell((s-4.305)/.118)*bell((u-.078)/.046)
                      +.51*bell((s-9.628)/.061)*bell((u-.140)/.061))
                near=fade*(root+toe*.72)
                scour[index]=(hard*fade,near*bell((u-.085)/.118),near)
    # Other shell normals and UVs are left intact. Slot 2 continues inboard
    # under the fuselage, where it needs the original finish.
    missing=paint[:,0]==0
    paint[missing]=WHITE
    finish[missing]=(.81,.036,0.)
    # The last fraction of a joint sits on the aft side of the return.
    # Carry the parent finish under the feathered insert edges there too.
    for f in me.polygons:
        if f.material_index==3:
            finish[f.loop_start:f.loop_start+f.loop_total]=(satin,gloss,0.)
    surface.fields={'Film':finish, 'Base':paint, 'Seal margin':margin,
                    'Fit':waviness, 'Pressure':response, 'Scour':scour}
    for name,data in surface.fields.items():
        attr(me,name,data,'CORNER')
    attr(me,'Metres',positions)
    ids=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',ids)
    surface.fields['Metres']=positions[ids]
    # The existing enamel noise uses object coordinates (XYZ, not Xsu).
    # Use XYZ in the neutral flex pose all the way to the panel boundaries.
    rest=np.asarray(surface.co,dtype=np.float32)
    attr(me,'Rest',rest)
    surface.fields['Rest']=rest[ids]

def sand_haze(t,uv,grain):
    """Soft loss of gloss in the enamel surrounding the impacts.
    Compute distance here because a patch is smaller than a single quad.
    There is no second surface or lip at a transition in roughness."""
    fields=[]
    for i,(s,u,dx,ds,_) in enumerate(PEEN):
        y=5.4-2.4*i
        delta=calc(t,'SUBTRACT',uv,(base.LE(s)+u,s,0.),-15,y,True)
        scaled=calc(t,'MULTIPLY',delta,(1./dx,1./ds,0.),-14,y,True)
        dist=shader_node(t,'VectorMath',-13,y,'Frost %d'%(i+1))
        dist.operation='LENGTH'
        bind(t,scaled,dist.inputs[0])
        fields.append(dist.outputs['Value'])
    r=fields[0]
    for k,d in enumerate(fields[1:]):
        r=calc(t,'MINIMUM',r,d,-12+k,6)
    r=calc(t,'MULTIPLY',r,contrast(t,grain,.29,1.71,-12,2),-8,4)
    return ramp(t,r,1.91,.02,-7,4)

def enamel(surface):
    lacquer_map(surface)
    m=base.skin('EDGE')
    t=m.node_tree
    p=t.nodes['Principled BSDF']
    p.location=(0,550)
    t.nodes.get('Material Output').location=(450,460)
    inherited=next(n for n in t.nodes if n.type=='TEX_NOISE')
    coords=color_attr(t,'Metres',-17,-1)
    coat,rough,slope=separate(t,color_attr(t,'Film',-8,-4),-7,-4)
    # Broad pressure variation, drying lacquer and fine directional polish.
    uv=calc(t,'MULTIPLY',coords,(1.,1.,0.),-16,3,True)
    body=noise(t,uv,5.7,1.7,-9,-1,'Panel waviness')
    silk=calc(t,'MULTIPLY',coords,(.23,1.,.17),-10,-3,True)
    fine=noise(t,silk,71.,2.6,-9,-3,'Polishing grain')
    pigment=color_attr(t,'Base',-5,4)
    guard=ramp(t,slope,0.,.005,-6,5)
    # Anchor the inherited noise without blending incompatible coordinates.
    original=inherited.inputs['Vector'].links[0].from_node
    bind(t,color_attr(t,'Rest',-6,8),inherited.inputs['Vector'])
    if not any(socket.is_linked for socket in original.outputs):
        t.nodes.remove(original)
    inherited.location=(-810,1710)
    p.inputs['Roughness'].links[0].from_node.location=(-490,1710)
    frost=sand_haze(t,uv,fine[0])
    satin=calc(t,'MULTIPLY',frost,.105,-8,6)
    shared_rough=p.inputs['Roughness'].links[0].from_socket
    hard,front,service=separate(t,color_attr(t,'Scour',-14,10),-13,10)
    cut=calc(t,'MULTIPLY',coords,(.079,1.,.038),-14,8,True)
    brush=noise(t,cut,256.,2.,-13,8,'Nap of the cloth')
    level=calc(t,'ADD',brush[0],calc(t,'MULTIPLY',fine[0],.71,-12,7),-11,7)
    spec=calc(t,'MULTIPLY',ramp(t,level,.746,1.018,-10,8),hard,-9,8)
    # Patches where pale polished alloy just shows beneath the coat.
    # Keep the first few mm of the rolled edge satiny.
    under=calc(t,'MULTIPLY',spec,.30,-8,9)
    bind(t,calc(t,'ADD',under,.055,-1,9),p.inputs['Metallic'])
    shaved=calc(t,'SUBTRACT',shared_rough,calc(t,'MULTIPLY',spec,.276,-8,8),-6,9)
    base_gloss=calc(t,'MAXIMUM',shaved,.093,-4,9)
    bind(t,calc(t,'ADD',base_gloss,satin,-1,7),p.inputs['Roughness'])
    exposure=calc(t,'ADD',contrast(t,body[0],-.127,.127,-7,4),
                  contrast(t,fine[0],-.075,.075,-7,2),-4,3)
    broken_paint=calc(t,'MULTIPLY',ramp(t,level,.737,.50,-10,10),front,-8,10)
    specks=calc(t,'ADD',broken_paint,frost,-7,10)
    exposure=calc(t,'SUBTRACT',exposure,calc(t,'MULTIPLY',specks,.156,-6,10),-5,3)
    exposure=calc(t,'ADD',1.,calc(t,'MULTIPLY',exposure,guard,-3,3),-2,3)
    bind(t,calc(t,'SCALE',pigment,exposure,-1,4,True),p.inputs['Base Color'])
    # The thin oblique reflection falls away over locally hazed lacquer.
    # Use the same film of polish across these spots and both seal lips.
    d0,d1,amount=separate(t,color_attr(t,'Seal margin',-14,-6),-13,-6)
    gap=calc(t,'MINIMUM',d0,d1,-12,-6)
    trace=calc(t,'MULTIPLY',gap,contrast(t,fine[0],.5,1.53,-10,-6),-9,-6)
    edge=ramp(t,trace,1.4,.19,-8,-6)
    flat=calc(t,'MULTIPLY',coords,(.91,1.15,.42),-14,-4,True)
    bloom=noise(t,flat,31.5,2.9,-13,-4,'Lacquer bloom')
    fleck=ramp(t,bloom[0],.562,.752,-12,-4)
    stain=calc(t,'MAXIMUM',edge,calc(t,'MULTIPLY',fleck,1.11,-10,-4),-7,-6)
    wear=calc(t,'MULTIPLY',amount,stain,-6,-6)
    wear=calc(t,'MAXIMUM',wear,calc(t,'MULTIPLY',frost,.61,-9,5),-6,-7)
    wear=calc(t,'MAXIMUM',wear,calc(t,'MULTIPLY',broken_paint,.71,-7,-8),-5,-8)
    haze=calc(t,'MULTIPLY',wear,.087,-5,-6)
    veil=calc(t,'MULTIPLY',wear,.86,-5,-7)
    broken=calc(t,'SUBTRACT',coat,veil,-2,-2)
    bind(t,calc(t,'MAXIMUM',broken,.12,-1,-2),p.inputs['Coat Weight'])
    dust=calc(t,'ADD',contrast(t,body[0],-.015,.015,-6,0),
              contrast(t,fine[0],-.020,.020,-6,-2),-5,-1)
    dust=calc(t,'MULTIPLY',dust,guard,-4,0)
    clear=calc(t,'ADD',calc(t,'ADD',rough,dust,-4,-1),haze,-3,-1)
    bind(t,calc(t,'MAXIMUM',clear,.018,-2,-1),p.inputs['Coat Roughness'])
    # Low-amplitude slope changes. The sky streak is a reflection, never
    # a stripe. Keep both lobes sensitive to the keyed lattice deformation.
    low=calc(t,'SUBTRACT',body['Color'],(.5,)*3,-8,-1,True)
    high=calc(t,'SUBTRACT',fine['Color'],(.5,)*3,-8,-3,True)
    tilt=calc(t,'ADD',low,calc(t,'SCALE',high,.38,-7,-3,True),-6,-5,True)
    scuff=calc(t,'SUBTRACT',brush['Color'],(.5,)*3,-11,-8,True)
    grit=calc(t,'MULTIPLY',service,.40,-10,-9)
    tilt=calc(t,'ADD',tilt,calc(t,'SCALE',scuff,grit,-9,-9,True),-7,-5,True)
    tilt=calc(t,'SCALE',tilt,slope,-5,-5,True)
    tilt=calc(t,'ADD',tilt,color_attr(t,'Fit',-6,-8),-4,-7,True)
    pressure=shader_node(t,'Value',-7,-9,'Load').outputs[0]
    draw=calc(t,'SCALE',color_attr(t,'Pressure',-7,-10),pressure,-6,-9,True)
    tilt=calc(t,'ADD',tilt,draw,-5,-8,True)
    world=shader_node(t,'VectorTransform',-4,-5,'Fixed to panel')
    world.vector_type='VECTOR'
    world.convert_from='OBJECT'
    world.convert_to='WORLD'
    bind(t,tilt,world.inputs[0])
    ns=shader_node(t,'NewGeometry',-4,-3).outputs['Normal']
    n=calc(t,'NORMALIZE',calc(t,'ADD',ns,world.outputs[0],-3,-4,True),None,-2,-4,True)
    bind(t,n,p.inputs['Coat Normal'])
    bind(t,n,p.inputs['Normal'])

def detail_finish():
    """Expose primer, seal or alloy beneath the same lacquer."""
    m=base.skin('EDGE').copy()
    m.name='EDGE_Pressed paint and seal'
    t=m.node_tree
    p=t.nodes['Principled BSDF']
    p.location.x=1200
    t.nodes['Material Output'].location.x=1600
    rgb=color_attr(t,'Colour',1,5)
    metal,rough,coat=separate(t,color_attr(t,'Response',1,1),2,1)
    frost=calc(t,'MULTIPLY',rough,.285,2,-3)
    fraction=shader_node(t,'Attribute',1,3,'Worked area')
    fraction.attribute_name='EDGE_Opacity'
    for i,(value,name) in enumerate(((rgb,'Base Color'),(metal,'Metallic'),
                                    (rough,'Roughness'),(coat,'Coat Weight'),
                                    (frost,'Coat Roughness'))):
        old=p.inputs[name]
        under=old.links[0].from_socket if old.is_linked else old.default_value
        n=shader_node(t,'Mix',4,4-i*1.6,name)
        n.data_type='RGBA' if i==0 else 'FLOAT'
        a,b=(6,7) if i==0 else (2,3)
        bind(t,fraction.outputs['Fac'],n.inputs[0])
        bind(t,under,n.inputs[a])
        bind(t,value,n.inputs[b])
        bind(t,n.outputs[2 if i==0 else 0],old)
    return m

class Inlay:
    """Narrow mesh sections only. 'memory' controls how much of the parent
    curvature survives over an embossed shoulder or paint bridge."""
    def __init__(self,name,surface):
        self.name='EDGE_'+name
        self.surface=surface
        self.xyz,self.normals,self.memory,self.faces=[],[],[],[]
        self.rgb,self.response=[],[]
        self.triangles,self.weights,self.opacity=[],[],[]

    def vertex(self,s,u,h,color,response,memory=1.,opacity=1.):
        p,n,i,w=self.surface.sample(s,u)
        self.triangles.append(i)
        self.weights.append(w)
        self.opacity.append(opacity)
        self.xyz.append(p+n*h)
        self.normals.append(n)
        self.memory.append(memory)
        self.rgb.append(color)
        self.response.append(response)
        return len(self.xyz)-1

    def join(self,a,b,closed=False,reverse=False):
        for j in range(len(a) if closed else len(a)-1):
            k=(j+1)%len(a)
            f=(a[j],a[k],b[k],b[j])
            self.faces.append(f[::-1] if reverse else f)

    def install(self,collection,material,paint_only=False):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.xyz,[],self.faces)
        me.materials.append(material)
        me.polygons.foreach_set('use_smooth',[True]*len(self.faces))
        me.update()
        self.surface.inherit(me,self.triangles,self.weights)
        attr(me,'Colour',self.rgb)
        attr(me,'Response',self.response)
        alpha=me.attributes.new('EDGE_Opacity','FLOAT','POINT')
        alpha.data.foreach_set('value',np.array(self.opacity,np.float32))
        normals=[v.normal.lerp(n,w).normalized() for v,n,w in zip(me.vertices,self.normals,self.memory)]
        me.normals_split_custom_set_from_vertices(normals)
        ob=bpy.data.objects.new(self.name,me)
        collection.objects.link(ob)
        ob.parent=base.jet()
        if paint_only:
            # These mark gloss changes in the film of paint. A lifted
            # contact shadow around them would give them a false rim.
            ob.visible_shadow=False
        base.flex(ob)
        return ob

# Fractional distance across each joint, height in microns, opacity of
# compound, retained fraction of the continuous upper surface normal.
PROFILE=((-1.,22,.018,1.),(-.74,45,.039,.69),(-.55,54,.11,.46),
         (-.41,27,.72,.68),(-.28,22,1.,.94),(.29,23,.97,.94),
         (.43,29,.75,.66),(.56,50,.08,.49),(.78,41,.035,.75),(1.,22,.018,1.))

# The last few mm of the painted return roll down to meet the seal.
# The outer side of the join stays at its original width, on the SKIN side.
SHOULDER=((-6.,0.),(-5.42,.08),(-4.62,.55),(-3.91,.93),(-3.56,1.),
          (-3.04,.91),(-2.39,.696),(-1.80,.49),(-1.31,.32))

def return_lip(s):
    # Vary the height of the bead slightly along the polished sections.
    amp=(.00055*bell((s-2.661)/.059)+.000113*bell((s-3.03)/.044)
         +.00038*bell((s-3.32)/.05)+.00067*bell((s-3.715)/.065)
         +.00052*bell((s-3.951)/.057)+.00037*bell((s-4.24)/.11))
    return amp*(.99+.082*sin(s*77)+.065*cos(s*191)+.027*sin(s*467))

def joint(ribbon,index,path,half,along=False):
    last=None
    phase=.434+index*3.17
    for s,u in path:
        # Convert physical half width to a plan offset. Allow for sweep of
        # the curved return joint and for the last few mm of the rolled nose.
        dx=sweep(s)
        slope=(base.port(s,u+.0003).z-base.port(s,max(0.,u-.0003)).z)/.0006
        q=1./sqrt(1.+(dx*slope)**2/(1.+slope*slope))
        if along:
            q*=sqrt(1.+dx*dx)
        t=s*2.7 if along else u
        near=smooth((s-3.46)/.107)*smooth((4.71-s)/.3)+smooth((s-8.75)/.34)*smooth((11.29-s)/.47)
        wear=.89+.058*sin(phase+t*35.)+.048*sin(4.*phase-t*107.)
        wear*=1.-near*(.092+.071*sin(46*t-3*phase)+.048*cos(116*t))
        mended=0.
        if not along:
            for a,b,c in BRIDGES:
                if abs(a-s)<.001:
                    mended=.99*bell((u-b)/c)**2
                    wear*=1.-mended
        else:
            mended=sum(strength*bell((s-start)/length)
                       for start,length,strength in LAPS)
            wear*=1.-mended
        w=half*q*(.93+.13*wear+.035*sin(phase+227*t)
                  +near*(.084*cos(118*t+.33)+.05*sin(319*t-phase)))
        if along:
            w*=.88+.29*(s-RUNS[0][0])/(base.TIP_START-RUNS[0][0])
        pressure=sum(bell((s-a)/sw)*bell((u-b)/uw) for a,b,sw,uw in BURNISH)
        pressure*=1.+.10*sin(117*t+.72)+.058*cos(275*t)
        if along:
            # At T joints the two strips of compound meet, with no paint
            # bead separating them. Ease the forward shoulder down there.
            dist=min(abs(s-ss) for ss in STATIONS)
            intersect=smooth((.00179-dist)/.00124)
        else:
            # Finish under the long seal, extending the hairline into it.
            contact=smooth((u-RETURN+.010)/.0049)
        row=[]
        if along and index==50:
            amount=return_lip(s)*smooth((dist-.0019)/.006)
            for r,f in SHOULDER:
                h=.000022+amount*f
                relax=smooth(amount/.000098)*smooth((r+6.)/1.10)
                row.append(ribbon.vertex(s,u+w*r,h,WHITE,(.062,.201,.87),
                                         1.-.86*relax,0.))
        for r,h,v,mem in PROFILE:
            opacity=v*wear if along else (v**.79)*wear
            recess=intersect*smooth((.09-r)*3.) if along else 0.
            opacity=interp(opacity,.91,recess)
            rgb=mix(WHITE,(.251,.243,.235) if along else (.176,.171,.152),opacity)
            response=mix((.052,.248,.76),(.129,.435,.032),opacity)
            a=s if along else s+w*r
            b=u+w*r if along else u
            # Slight excess paint from the last pass along the exposed lip,
            # cut back fairly flat with fine compound.
            buff=pressure*bell((abs(r)-.68)/.225)*(1.-recess)
            response=mix(response,(.29,.156,.77),buff)
            relief=h+(h-22.)*(3.55 if along else 2.2)*pressure
            # A narrow turned edge holds the final coat of lacquer.
            # Only the lip on this side of the return belongs to us.
            turn=near*(1.-recess)*(.72+.24*sin(93*t+phase)+.14*cos(127*t))
            if along and r>0.: turn=0.
            relief+=turn*(h-22.)*(11.1 if r<0. else 6.4)*(1. if s<5 else .37)
            rub=turn*bell((abs(r)-.62)/.159)
            response=mix(response,(.26,.094,.93),.90*rub)
            rgb=mix(rgb,(.59,.62,.653),.49*rub)
            if along and index==50 and r==-1.:
                relief+=amount*.219e6
            memory=max(.02,mem*(1.-.8*buff)*(1.-.91*rub))
            coverage=max(recess,smooth((1.-abs(r))/.33))
            height=interp(relief,36,mended)
            height=interp(height,28.,recess) if along else interp(height,14.,contact)
            row.append(ribbon.vertex(a,b,height*1.e-6,rgb,response,
                                     interp(memory,1.,mended),coverage))
        if last is not None:
            ribbon.join(last,row,reverse=along)
        last=row

def transverse(surface,collection,mat):
    rand=random.Random(SEED)
    for i,s in enumerate(STATIONS):
        m=Inlay(f'Section {s:06.3f}',surface)
        res=120 if 3.54<s<4.51 or 9.<s<10.9 else 80 if 2.5<s<4. or s>9.6 else 40
        us=[RETURN*(j/res)**2 for j in range(res//40,res)]
        us.extend(RETURN-.011+.00055*i for i in range(21))
        path=((s,u) for u in us)
        width=rand.uniform(.00204,.00268)
        joint(m,i,path,width*(1.20 if 2.68<=s<=3.98 else 1.))
        m.install(collection,mat)

def returns(surface,collection,mat):
    for i,(a,b) in enumerate(RUNS):
        m=Inlay(('Inner return','Outer return')[i],surface)
        # Follow the real row spacing so the narrow strips never span
        # a rounded hill in the skin, even through flex.
        a+=.00005
        b-=.00005
        pts=[a]+[s for s in surface.rows if a+.0001<s<b-.0001]+[b]
        for s in STATIONS:
            if a<s<b:
                for ds in (-.0028,-.0017,-.0011,-.00049,.00049,.0011,.0017,.0028):
                    if min(abs(p-s-ds) for p in pts)>.00008:
                        pts.append(s+ds)
        pts.sort()
        path=[]
        for lo,hi in zip(pts,pts[1:]):
            # Mesh spacing changes quickly on approach to the hinge.
            step=.00075 if hi>base.TIP_START-.075 else .007
            if 2.54<hi<3.45: step=.00192
            if 3.52<hi<4.14: step=.00295
            n=math.ceil((hi-lo)/step)
            path.extend((interp(lo,hi,j/n),RETURN) for j in range(n))
        path.append((b,RETURN))
        joint(m,i+50,path,.00233,along=True)
        m.install(collection,mat)

def local(s,u,dx,ds):
    return (s+ds,u+dx+base.LE(s)-base.LE(s+ds))

def disc(m,s,u,radius,profile,n,phase,jag=0.,stretch=1.,patina=None,facet=None):
    """Radial sections (radius, microns, albedo, response, normal blend).
    Rings follow chord and span, independent of the sweep of the LE."""
    # Project a real circle on the tangent plane back into (s,u).
    _,normal,_,_=m.surface.sample(s,u)
    fore=Vector((normal.z,0.,-normal.x)).normalized()
    across=fore.cross(normal)
    rim=None
    for r,h,rgb,response,blend in profile:
        new=[]
        for j in range(n):
            angle=phase+tau*j/n
            rr=r*radius*(1.+jag*(sin(3*angle+phase)+.61*sin(7*angle-phase)))
            d=(fore*(cos(angle)*stretch)+across*sin(angle))*rr
            a,b=local(s,u,d.x,-d.y)
            height,colour,finish=(h,rgb,response)
            if patina is not None:
                height,colour,finish=patina(angle,r,h,rgb,response)
            coverage=smooth((profile[-1][0]-r)/.29)
            keep=blend
            if facet is not None and .36<r<.73:
                keep*=1.-.98*smooth((cos(angle-facet)-.34)*2.25)
            new.append(m.vertex(a,b,height*1.e-6,colour,finish,keep,coverage))
        if rim is not None:
            m.join(rim,new,closed=True)
        else:
            # Direct fan avoids unstable triangulation on minute grit pits.
            center=m.vertex(s,u,h*1.e-6,rgb,response,blend)
            for j in range(n):
                m.faces.append((center,new[(j+1)%n],new[j]))
        rim=new

def heads(surface,collection,mat):
    rand=random.Random(HEAD_SEED)
    for i,(station,ds,holes) in enumerate(HEAD_ROWS):
        m=Inlay(f'Filled heads {station:06.3f}',surface)
        segments=HEAD_SEGMENTS if station<=3.32 else DISTANT_SEGMENTS
        near=3.55<station<4.42 or 9.<station<10.48
        for j,u in enumerate(holes):
            s=station+ds+rand.uniform(-.00036,.00036)
            r=rand.uniform(.0061,.0071)*(1.12 if i in (0,2) else 1.)
            cut=(i,j) in BUFFED
            if near:
                r*=1.115 if station<4. else 1.07
            strength=.96 if cut else rand.uniform(.54,.91) if near else rand.uniform(.31,.65)
            rim=mix(WHITE,(.134,.133,.123) if near else (.207,.202,.187),strength)
            core=mix(WHITE,(.399,.407,.411) if near else (.465,.476,.478),
                     strength*(.65 if cut else .49))
            head=(.243,.224,.58) if cut else (.089,.295,.58)
            coat=(.055,.269,.79)
            profile=((.18,41,core,head,.93),(.38,43,core,head,.91),
                     (.53,47,core,head,.81),(.65,53,core,head,.70),
                     (.684,52,core,head,.54),(.745,27,rim,(.21,.39,.15),.28),
                     (.875,24,mix(rim,WHITE,.08),(.11,.363,.20),.56),
                     (.932,46,mix(rim,WHITE,.69),(.08,.294,.45),.41),
                     (.977,61,WHITE,coat,.57),(1.115,43,WHITE,coat,.69),
                     (1.32,12,WHITE,coat,1.))
            phase=rand.uniform(0,tau)
            # These small flats are on the high sides of the plugs.
            # Near the rolled nose far less metal was taken down.
            side=1.84+.235*sin(phase+1.15*i) if near else -2.
            cut_depth=(453.+1170.*smooth((u-.173)/.17)) if near else 880.
            if station>8.: cut_depth*=.40
            def patina(angle,r,h,rgb,response):
                # Some of the exposed rim is filled and painted back over.
                wave=cos(angle-phase)+.24*sin(3*angle+phase)+.13*cos(6*angle)
                edge=bell((r-.842)/.119)
                infill=smooth((wave+.37)/1.6)*edge*(.41 if cut else .81)
                shine=smooth((-wave-.4)/.87)*edge if cut else 0.
                if cut and r<.78:
                    # Cloth caught the high side. A rubbed crescent, with
                    # some enamel and filler still visible across the face.
                    score=r*cos(angle-phase+.19)
                    rub=bell((score+.511+.069*sin(7.*angle))/.224)
                    shine=max(shine,.77*rub)
                    infill+=smooth(score*1.6)*.59
                    h+=9.*rub-4.*infill
                col=mix(mix(rgb,WHITE,infill),(.52,.538,.55),shine)
                finish=mix(mix(response,coat,infill),(.74,.235,.15),shine)
                if i in (0,2) or near:
                    # A shallow dish left by the countersink. The shoulder
                    # keeps a little lacquer, thickest opposite the buff.
                    bead=bell((r-.975)/.19)
                    paint=(.92-.19*wave)*bead
                    h+=paint*(139. if cut else 88.)
                    if near:
                        # Paint and filler slope away from the high side
                        # of the countersink. A small arc still has a
                        # mirror finish, the rest is buffed flat.
                        high=smooth((sin(angle+.27*wave)-.06)/.76)
                        bevel=bell((r-1.)/.18)*(1.-.28*infill)
                        h+=(355. if station<5 else 111.)*high*bevel*(.86+.24*wave)
                        polish=high*bell((r-1.054)/.197)
                        finish=mix(finish,(.37,.107,.94),polish)
                    if cut:
                        # The file left a sloping facet on just one side
                        # of the filler. It rejoins the seal inside the rim.
                        side_cos=cos(angle-side)
                        shoulder=smooth((side_cos-.26)*2.25)
                        face=shoulder*smooth((r-.02)/.162)*smooth((.78-r)/.111)
                        # A flat pressed across a chord of the head. Keep
                        # its height below that of a bead of excess enamel.
                        h+=face*min(608.,max(0.,.693-r*side_cos)*cut_depth)
                        finish=mix(finish,(.61,.134,.65),.95*face)
                    elif j in (1,3):
                        col=mix(col,(.225,.241,.256),.27*smooth((1.-r)/.3))
                    finish=mix(finish,(.11,.173,.94),.67*paint)
                    col=mix(col,(.17,.158,.143) if near else (.37,.38,.391),
                            edge*.49*(1.-infill))
                if station==3.64 and j in (3,5):
                    # Part of each rim was skimmed with filler after refitting.
                    # Ease both the recess and the specular lip into the panel.
                    cap=cos(angle-phase+.3)+.21*cos(3.*angle-1.4*phase)
                    skim=(.89 if j==5 else .79)*smooth((cap+.81)/1.39)
                    skim*=smooth((r-.27)/.381)*smooth((1.28-r)/.201)
                    col=mix(col,WHITE,skim)
                    finish=mix(finish,coat,skim)
                    h=interp(h,36.,skim)
                return h+infill*15.+wave*6.*r*(1.3-r),col,finish
            if near:
                profile=tuple((rad,h,col,res,mem*(.12 if .915<rad<1.2 else 1.))
                              for rad,h,col,res,mem in profile)
            disc(m,s,u,r,profile,segments,phase,.009,patina=patina,
                 facet=side if cut and (near or i in (0,2)) else None)
        m.install(collection,mat)

def impressions(surface,collection,mat):
    """Paint settling into the rim of a countersink. Only a crescent of
    each perimeter is exposed. Some of the screw line was filled twice."""
    rnd=random.Random(HEAD_SEED+376)
    for i,(s,u,pitch,count,opacity) in enumerate(PRINTS):
        m=Inlay('Flange prints %02d'%(i+1),surface)
        for j in range(count):
            a=s+rnd.uniform(-.00052,.00052)
            b=u+rnd.uniform(-.0018,.0018)
            amt=opacity*rnd.uniform(.48,1.)*(.21 if j==i%4 else 1.)
            phase=rnd.uniform(0.,tau)
            bowl=(.16,.276,.57)
            satin=(.08,.312,.654)
            metal=(.252,.216,.53)
            lip=mix(WHITE,(.224,.213,.191),amt)
            center=mix(WHITE,(.352,.354,.34),amt*.60)
            structure=((.43,39,center,bowl,.89),(.62,33,center,bowl,.55),
                       (.71,25,lip,satin,.38),(.88,26,lip,satin,.45),
                       (1.,94,WHITE,metal,.27),(1.18,47,WHITE,satin,.58),
                       (1.36,18,WHITE,satin,1.))
            def enamel_mark(angle,q,h,col,finish):
                wipe=.5+.34*sin(angle-phase)+.1*sin(3*angle+.46)+.06*cos(7*angle)
                layer=wipe*bell((q-.84)/.34)
                return h*(1.14-.51*layer),mix(col,WHITE,layer),finish
            disc(m,a,b,rnd.uniform(.0045,.0054),structure,18,phase,.018,
                 patina=enamel_mark)
            s+=pitch/sqrt(1.+sweep(s)**2)
        m.install(collection,mat)

def traces(surface,collection,mat):
    for k,strokes in enumerate((TRACES,WIPES)):
        m=Inlay(('Wiped compound','Polish scratches')[k],surface)
        for i,(s,u,length,width,arc) in enumerate(strokes):
            last=None
            for j in range(WIPE_STEPS+1):
                t=j/WIPE_STEPS
                fall=sin(t*math.pi)**.61
                # The wider pickup at first contact breaks into wisps.
                fall*=1.-.64*bell((t-.54-.13*cos(i*2.7))/.032)
                drift=arc*t*(.48+.52*t)+width*.093*sin(9*t+i)
                w=width*(.12+.88*fall)*(1.+.13*sin(43*t+i)+.048*sin(79*t))
                row=[]
                for z in (-.5,-.18,.05,.32,.5):
                    a,b=local(s,u,t*length,drift+z*w)
                    fiber=.83+.12*sin(31*t+2*i+9*z)+.05*cos(83*t-i)
                    stain=fall*(1.-4*z*z)*(.68 if k else .39)*fiber
                    col=mix(WHITE,(.30,.318,.33) if k else (.224,.216,.205),stain)
                    response=mix((.06,.267,.785),(.29,.425,.128),min(1.,stain*1.74))
                    row.append(m.vertex(a,b,.000014+.000070*stain,col,response,.71,
                                        smooth(stain/.18)))
                if last is not None:
                    m.join(last,row)
                last=row
        m.install(collection,mat,paint_only=True)

def chips(m,rand):
    """Only a small facet of the alloy is exposed. One lip retains primer."""
    basecoat=(.061,.288,.63)
    primer=(.517,.44,.319)
    for s,u,r in CHIPS:
        phase=rand.uniform(0,tau)
        profile=((.31,45,(.36,.405,.441),(.73,.206,.12),.43),
                 (.52,47,(.299,.301,.291),(.61,.36,.08),.56),
                 (.62,50,primer,(.18,.49,.027),.61),
                 (.82,76,(.626,.62,.581),basecoat,.52),
                 (1.,47,WHITE,basecoat,.91))
        def fracture(angle,q,h,rgb,finish):
            front=cos(angle+.26*sin(angle*4+phase))
            blend=smooth((front-.13)*1.27)*bell((q-.56)/.27)
            ink=mix(rgb,(.286,.264,.231),blend)
            return h+8.*front,ink,mix(finish,(.22,.412,.07),blend)
        disc(m,s,u,r,profile,23,phase,.196,rand.uniform(1.03,1.48),fracture)

def impacts(surface,collection,mat):
    m=Inlay('Sand peening and small losses',surface)
    rand=random.Random(PIT_SEED)
    chips(m,random.Random(CHIP_SEED))
    def pit(s,u,r,a):
        lip=mix(WHITE,(.49,.46,.431),.56*a)
        core=mix(WHITE,(.136,.147,.151),a)
        profile=((.61,48,core,(.43,.38,.12),.58),
                 (.79,69,lip,(.26,.25,.21),.6),
                 (1.,50,WHITE,(.07,.279,.72),.98))
        disc(m,s,u,r,profile,9,rand.uniform(0,tau),.16,1.32)
    for i,(s,u,dx,ds,n) in enumerate(PEEN+PINS):
        for _ in range(n):
            a,b=local(s,u,rand.gauss(0,dx),rand.gauss(0,ds))
            r=rand.uniform(.00053,.00177) if s>3.5 else rand.uniform(.00027,.00096)
            pit(a,max(.019,b),r,
                rand.uniform(.28,.67) if i<len(PEEN) else rand.uniform(.61,.96))
    m.install(collection,mat)

def dull_rings(surface,collection,mat):
    m=Inlay('Buffing margins',surface)
    for number,(s,u,r) in enumerate(HALOS):
        # Leave the pressed impressions exposed in the centre.
        last=None
        joint_s=min(STATIONS,key=lambda ss:abs(s-ss))
        for rad,w in ((0.,0.),(.14,.33),(.29,.88),(.52,.96),(.81,.49),(1.,0.)):
            ring=[]
            for j in range(HALO_SEGMENTS):
                t=tau*j/HALO_SEGMENTS
                theta=t+number*2.612
                irregular=.943+.048*sin(2*theta)+.063*cos(3*theta)+.029*sin(7*theta)
                # Keep a clean crescent on the joint side of the head.
                width=.0131 if sin(t)*(s-joint_s)<0. else r*.79
                ds=interp(.010,width*irregular,rad)*sin(t)
                dx=interp(.010,1.13*r*irregular,rad)*cos(t)
                a,b=local(s,u,dx,ds)
                amt=w*(.51+.25*cos(theta)+.11*sin(7*theta)+.055*sin(15*theta))
                ring.append(m.vertex(a,b,.000015+.000017*max(amt,0.),(.596,.602,.606),
                                     (.165,.467,.235),1.,max(0.,amt)))
            if last is not None:
                m.join(last,ring,closed=True)
            last=ring
    m.install(collection,mat,paint_only=True)

def build():
    c=bpy.data.collections.new('EDGE')
    bpy.context.scene.collection.children.link(c)
    surface=Surface()
    enamel(surface)
    mat=detail_finish()
    # Copy first. The inlays must see exactly the same loaded sheet
    # as the surrounding paint on every frame, also on the farm.
    for enamel_mat in (base.skin('EDGE'),mat):
        base.animate(enamel_mat.node_tree.nodes['EDGE_Load'].outputs[0],
                     'default_value',sheet_load,step=2)
    space_nodes(base.skin('EDGE').node_tree)
    space_nodes(mat.node_tree)
    transverse(surface,c,mat)
    returns(surface,c,mat)
    heads(surface,c,mat)
    impressions(surface,c,mat)
    dull_rings(surface,c,mat)
    traces(surface,c,mat)
    impacts(surface,c,mat)
    base.clear_marks('EDGE')
