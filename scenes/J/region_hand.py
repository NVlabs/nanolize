"""The last nudge. Coordinates here are mm in the wrist frame unless noted.
Right hand advances along -Y, palm toward +X. The ACA is the contact lock.
"""
import math, random
from math import sin, cos, pi, tau, exp, sqrt, radians
import bpy
from mathutils import Vector, Euler
import base as B
import shared

# Dimensions are in mm. Density and tailoring controls for the S5 close-up.
SEED = 1024545
PREFIX = 'HAND_Glove'
FINGERS = ('Index', 'Middle', 'Ring', 'Little')
SLEEVE_N, SLEEVE_RINGS = 100, 91
COUNTER = Euler(tuple(radians(v) for v in (*B.NUDGE[2][1:],0.))).to_matrix().transposed()
# Timing relative to first movement out of detent. Keep the remainder still.
FOLLOW = ((-1,0), (6,.88), (11,1), (22,-.05), (30,0))
EASE = ((-2,0), (4,.68), (10,1), (23,.29), (35,.07), (52,0))

# The shared digit pivots are retained. Paths are given in the ACA frame so
# that each distal pad can be formed directly against the controller casting.
# Each row gives the centre XYZ, half breadth and thickness to the pad.
FINGER_N = (48,44,40,40,56)  # Index through little, then the opposed thumb
DIGIT_STEP = 1.02
DIGIT_ROUTES = (
    [(-52,57,137,13,18),(-59.6,38,139,12.7,16.7),(-56.5,15,139.8,12.3,14.1),
     (-45.8,-4,139.5,11.1,12.3),(-34,-22,138.6,11.4,12.3),
     (-19,-31.7,137,11.1,11.5),(-3,-31.9,136.5,10.9,11.2),
     (13,-29.2,134,10.8,11.5),(24,-19,134.8,10.4,11.55),
     (30.4,-5,134.25,10.3,11.9),(31,2,133.2,10,11)],
    [(-54,54,114,13.1,21),(-64.7,33,114,12.5,17),(-59.2,11,113.5,11.9,14.4),
     (-47,-9,113.5,11.8,12.6),(-35,-26,112.9,11.9,13.1),
     (-19,-32.5,112,11.41,12.51),(-1,-33.8,111.2,11.5,11.75),
     (15,-29.8,110.5,11.3,11.85),(26,-18,110,11.1,12.1),
     (30.5,-3.5,109.5,10.8,12.35),(30.1,6.5,108.8,10.4,11.8)],
    [(-53,55,90,12.8,20),(-62.5,34,89.4,12,17),(-56.4,13,88.7,11.4,14),
     (-46,-8,88.5,11.25,12.3),(-34,-24,88.1,11.5,12.4),
     (-20,-31.65,87.6,11.18,11.9),(-2,-33.6,87,11.05,11.8),
     (14,-29.9,86.4,10.75,11.4),(24.5,-20,85.6,10.5,11.55),
     (30,-7,84.8,10.2,11.95),(31.,1.,84.6,9.9,11.0)],
    [(-47,57,68,11.6,14),(-55.4,36,67.2,10.85,14.2),(-51.3,17,65.1,10.32,12.64),
     (-41.5,-1.8,64.5,10.3,11.5),(-33.4,-18,64,10.5,11.35),
     (-23,-28.4,63.5,10.2,10.8),(-11,-31.8,63.3,10,10.25),
     (2,-31.3,63,9.7,10.4),(12,-27.7,62.9,9.4,10.55),
     (19.5,-21.2,62.1,9.3,10.6),(24.5,-15.9,61.8,9.,10.35)])
THUMB_ROUTE = [
    (-41,78,114,17,17),(-27,65,130,22,22),(-11,50,148,21.7,19),
    (2,41,165,16.1,16.45),(13,31,177,14.8,15),
    (23,20,184,13.6,14.2),(29,8,183.7,13.4,14.1),
    (31.5,-4,179.9,13.1,13.7),(32,-15,174.3,12.1,13.2)]
RUBBER_LOAD = ((-3,.22),(0,.24),(5,.94),(10,1),(19,.68),(28,.35),(38,.12),(58,0))
THUMB_LOAD = ((-5,.39),(-1,.42),(6,.89),(12,1),(20,.81),(30,.57),(47,.23),(70,0))
TAIL_LOAD = ((0,0),(5,.38),(10,1.),(14,.87),(23,-.102),(31,.028),(44,0.))
CLOTH_RETURN = ((1,0.),(8,.30),(15,.93),(19,1.),(28,.62),(43,.23),(64,0.))
UP = Vector((0,0,1))
WR = Vector(B.WRIST)*1000

PALM_N, PALM_ROWS = 104,85
# Heights in mm along the centre of the back of the hand. Bias the rolling
# creases to the origins of the web tension, keeping the strap itself smooth.
TUCKS = ((106.1,3.22,.76,-12.2,2.1,1.28), (113.2,3.48,.4,-11.7,1.38,.88),
       (119.6,2.45,.54,12.2,2.25,1.61), (128.6,2.69,.415,-4.31,1.45,.677))

BUCKLE_ANGLE = 2.89
BELT_WIDTH = 14.8
BELT_ARC = (1.17,5.53)

# A condensed cloth-marking stamp. The paths below are in cap-height units
# of one mm, with round ink spread at their joins.
TAPE_WIDTH, TAPE_HEIGHT = 68.,20.6
INK_W, INK_H = 1360,412
MARKING = 'ARMSTRONG'

CUFF_N, CUFF_ROWS = 184,118
GORE_ANGLES = (.31,1.62,2.57,3.84)
CUFF_DELAY = ((-2,0),(5,.71),(11,1.),(18,.49),(25,-.095),(32,.046),(44,0))
# Darts at the intersection of the wide band and the vertical seaming.
GATHER = ((2.413,44.5,-.55,.354,11.,2.39),(3.685,68.,.71,.33,15.,2.22))

HEMS = ((19.45,5.4),(35.92,4.74),(94.34,5.5))
STAIN_CENTRES = ((27.8,2.804,6.7,6.2),(80.4,2.226,7.7,9.6))
GORE_WIDTHS = (9.1,10.9,16.9,12.7)

SCUFFS = ((2.28,2.728,-8.59,57.5),(2.986,3.394,-1.23,57.5))

# Short twisted ends only along cut edges. Most lie back in the weave.
COTTON_FIBRES = 117
NYLON_FIBRES = 63
KNURL_SIDES, KNURL_ROWS = 18, 32
LABEL_N, LABEL_ROWS = 103, 17
THUMB_WEB_N, THUMB_WEB_ROWS = 50, 10
CLOSING_TACKS = (2.336,2.443,2.492,2.789)
DARK_RUBS = ((39.2,2.157),(42.7,2.752),(40.4,3.57))
GUSSETS = ((23.46,-36.94,7.1,40),(-2.36,-41.,6.58,42),(-26.7,-37.2,6.6,34))
WEB_ROWS, WEB_STEPS = 54, 16
WEB_CASTS = (16,17,14)
SPRING_PINS = ((6.04,-2.74),(-7,-.61),(-1.44,-1.65))
STRAP_TACKS = 5
RING_SCRATCHES = 16
KEEPER_SCRATCHES = 3


def mm(xyz):
    return Vector(xyz)*.001

def part(name):
    return B.ob(PREFIX+'.'+name)

def material(name):
    return bpy.data.materials[PREFIX+'.'+name]

def smooth(t):
    t=min(1.,max(0.,t))
    return t*t*(3-2*t)

def add_flex(o,name,offsets,timing):
    """One Blender key with either an offset field (mm) or per-vertex values.
    Batch writes keep bound stitching and the main cloth cheap to build."""
    import numpy as np
    if o.data.shape_keys is None:
        o.shape_key_add(name='Basis')
        o.data.shape_keys.name=o.name+' flex'
    key=o.shape_key_add(name=name,from_mix=False)
    key.slider_min=-.3
    pts=np.empty((len(key.data),3),np.float32)
    key.data.foreach_get('co',pts.ravel())
    if callable(offsets):
        offsets=[offsets(Vector(p)) for p in pts*1000]
    pts+=np.asarray(offsets,dtype=np.float32)*.001
    key.data.foreach_set('co',pts.ravel())
    for t,v in timing:
        key.value=v
        key.keyframe_insert('value',frame=B.DETENT+t)
    B.on_J(o.data.shape_keys)

def skin_faces(count,n,reverse=False):
    faces=[(i*n+j,i*n+n+j,i*n+n+(j+1)%n,i*n+(j+1)%n)
           for i in range(count-1) for j in range(n)]
    return [f[::-1] for f in faces] if reverse else faces

def sleeve_point(y,a,depth=0):
    """Slacker outer sleeve, gathered onto the lock and tucked over itself
    in two broad pleats. The outboard end is beyond the entire S5 view."""
    t=(y-14)/200
    w=smooth((y-17.)/25)
    r=53.04+5.13*smooth((y-16)/13)+5.64*w+13*t
    r+=3.1*bell((y-52)/46.)*smooth((y-17)/21.)
    d=0.
    dy=.58*w*(cos(7*a-.047*y)+sin(4*a+.03*y))
    # Long creases biased toward the end of the arm opposite the wrist.
    d+=1.7*cos(4*a-y*.031+sin(2*a+y*.043))
    d+=1.37*cos(7*a+.027*y+cos(3*a-y*.074))+.87*sin(10*a-.09*y)
    d+=.58*cos(14*a+.043*y)+.32*sin(21*a+y*.077)
    d+=.31*sin(y*.26+.6*sin(9*a)+3*a)+.17*sin(27*a+y*.103)
    # Staggered ridges begin at the strap seam. Change depth across it and
    # taper this away at the locked edge.
    ease=bell((a-2.74)/.47)
    waves=((43.4+3.1*sin(4*a-.7),3.76,1.95+1.1*sin(3*a+2),1),
           (63.1+13.3*sin(2*a+.96)+4.1*cos(4*a-1),5.77,(3.73+1.68*sin(3*a+.05))*(1.-.69*ease),-1),
           (100.6+11.1*sin(2*a-1.34)+4.7*cos(5*a),6.1,(4.7-1.79*cos(4*a))*(1.-.58*ease),-1),
           (129+12.4*sin(3*a+.1)+6.3*cos(a),8.9,4.1+2.42*cos(3*a),1),
           (162.1+10*sin(2*a-1)+9.6*cos(3*a),8.47,4.23+1.17*sin(a+.31),1))
    for c,width,height,orientation in waves:
        v=(y-c)*orientation/width
        d+=height*(-1.42*bell(v)+1.32*bell((v-1.26)/1.16)+.68*bell((v+1.5)/1.22))
        dy-=orientation*height*.81*bell((v-1.03)/1.16)*w
    v=(a-2.84+.0052*(y-61.))*6.9
    d+=.87*bell((y-56)/18)*sin(5*v+sin(.2*y))*bell(v)
    # Two long, offset drag folds run from the underarm seam to the band.
    # One opens near the wrist, the other disappears into the outer pleat.
    g=(a-2.46)*64.
    q=y-67.-.81*g+1.6*sin(7*a)-.0039*g*g
    s=bell((g+1.4)/33)
    d+=s*(3.96*bell((q+4.61)/5.7)-4.39*bell((q-1.)/3.46))
    dy+=s*2.42*bell((q+3.1)/5.3)
    q=y-55.2+.49*g-1.56*sin(9*a)
    s=bell((g-8.41)/22.)
    d+=s*(2.92*bell((q+1.93)/3.8)-2.06*bell((q-2.33)/2.7))
    dy+=s*1.25*bell((q+1.5)/3.47)
    d+=.41*sin(22*a+y*.36+1.47*cos(12*a-.11*y))
    d+=.27*cos(14*a+.4*y+2.3*sin(y*.14))
    r+=d*w
    # At the edge of the binding the folded fabric bunches a little.
    r+=.87*bell((y-24.)/1.86)-.51*bell((y-28.)/1.26)
    r+=.68*bell((y-38.5)/2.31)-.55*bell((y-41.)/1.54)
    r+=.44*bell((y-29)/10)*sin(19*a+y*.13)
    r+=.26*bell((y-27)/11)*sin(13*a-y*.12)
    r+=depth
    return Vector((r*cos(a)+41.5*t*t,y+dy,(r+2.4*w)*sin(a)-19*t*t))

def sleeve_flex(p):
    # The upper forearm lags the wrist and is supported beyond the frame.
    weight=smooth((p.y-18)/178)
    q=p+WR
    return weight*(COUNTER@q-q)

def sleeve_ease(p):
    a=math.atan2(p.z,p.x)
    lift=bell((p.y-76)/34.)*smooth((p.y-18)/41)
    return lift*(radial(a)*(1.98*sin(.132*p.y+2.8*sin(a)))+
                 Vector((.11,1.16*cos(.092*p.y+2*a),.6)))

def brace(o):
    add_flex(o,'Brace',sleeve_flex,FOLLOW)
    add_flex(o,'Ease',sleeve_ease,EASE)

def sleeve(k,root):
    n=SLEEVE_N
    material_sleeve=material('Beta cloth')
    twill(material_sleeve,'ABA596','FCFAF0',.547,.065,.24)
    vs=[];uv=[]
    for i in range(SLEEVE_RINGS):
        # Denser near the ring and the first couple of folds.
        t=i/(SLEEVE_RINGS-1)
        y=14+200*t*(.70+.30*t)
        for j in range(n):
            a=tau*j/n
            vs.append(mm(sleeve_point(y,a)))
            uv.append((y,a*63))
    o=k.mesh('Pressure sleeve',vs,skin_faces(SLEEVE_RINGS,n),material_sleeve,root,True)
    UV(o.data,uv)
    unwrap_tube(o.data,n,tau*63)
    brace(o)
    # Turned edge on the joint. The differential drags all the stitch lines
    # by exactly the same amount as the surrounding sleeve.
    panel=k.mat('Folded restraint','D8D5C9',rough=.71)
    twill(panel,'B4AFA0','EBE9DC',.55,.065,.24)
    thread=k.mat('Backstitch','A8A290',rough=.75,noise=870,bump=.000086)
    def binding(u,v,h=0):
        a=tau*v
        y=20.1+18.36*u+.52*sin(5*a-1.4)+.33*u*cos(13*a)
        edge=abs(2*u-1)
        r=.79+.4*bell((edge-.81)/.11)-1.46*edge**16
        r+=.15*sin(21*a+u*4)+.14*sin(13*a-3*u)
        return sleeve_point(y,a,r+h)
    o=sheet(k,root,'Sleeve binding',panel,binding,14,128,lambda u,v:(u*18.36,v*364),closed=True)
    brace(o)
    def patch(u,v,h=0):
        y=36+u*152
        a=2.82+.23*(v-.5)+.052*sin(4*u+1.7)-.12*u+.017*sin(18*u+v*.6)
        g=2*v-1
        dep=.65+.38*bell((abs(g)-.78)/.14)-1.42*g**14
        dep+=.11*sin(40*u+11*v)-1.22*(abs(2*u-1)**53)
        return sleeve_point(y,a,dep+h)
    seam=sheet(k,root,'Sleeve panel',panel,patch,90,10,lambda u,v:(u*152,v*14.53))
    brace(seam)
    rows=[]
    for u in (.174,.83):
        rows.extend(stitch_run(lambda v,h:binding(u,.21+.50*v,h+.064),61,.211,seed=24))
    for v in (.19,.84):
        rows.extend(stitch_run(lambda u,h:patch(u,v,h+.16),48,.21,seed=12))
    for a in (2.87,3.13,3.18):
        rows.extend(stitch_run(lambda u,h:binding(u,a/tau,h+.07),8,.205,seed=int(89*a)))
    o=strands(k,root,'Sleeve backstitch',thread,rows,4)
    brace(o)

def mount():
    collection=bpy.data.collections.new('HAND')
    bpy.context.scene.collection.children.link(collection)
    root=shared.iva_glove('HAND_Glove',location=B.WRIST,right=True,grip=True)
    root.parent=B.ob(B.ACA)
    k=shared._Kit(PREFIX)
    k.collection=collection
    for o in [root]+list(root.children_recursive):
        for c in list(o.users_collection):
            c.objects.unlink(o)
        collection.objects.link(o)
    return k,root


def bell(u):
    return exp(-u*u)

def members(root,name):
    prefix=PREFIX+'.'+name
    return sorted([o for o in root.children_recursive
                   if o.name==prefix or o.name.startswith(prefix+'.')],key=lambda o:o.name)

def remove(objs):
    for o in objs:
        data=o.data
        typ=o.type
        bpy.data.objects.remove(o,do_unlink=True)
        if data and not data.users:
            if typ=='CURVE': bpy.data.curves.remove(data)
            if typ=='MESH': bpy.data.meshes.remove(data)

def recut(o,verts,faces,uv=None):
    m=o.data
    m.clear_geometry()
    m.from_pydata(verts,[],faces)
    m.polygons.foreach_set('use_smooth',[True]*len(faces))
    m.update()
    if uv: UV(m,uv)
    return o

def UV(mesh,uv):
    # UV values in mm unless normalised on a printed panel.
    import numpy as np
    vi=np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get('vertex_index',vi)
    layer=mesh.uv_layers.new(name="Cloth")
    layer.data.foreach_set("uv",np.array(uv,dtype=np.float32)[vi].ravel())

def unwrap_tube(mesh,n,span):
    # Share geometric vertices at the join, preserving unrolled UV distances
    # on the last quad around each row. Ignore any end caps.
    data=mesh.uv_layers.active.data
    for i in range(len(mesh.vertices)//n-1):
        b=4*((i+1)*n-1)
        for j in range(b,b+4):
            if data[j].uv.y<.001:data[j].uv.y=span

def controller():
    """Actual bevels and finger rests in pivot coordinates, including CHECK
    revisions to the casting if present. This only reads the shared meshes."""
    from mathutils.bvhtree import BVHTree
    graph=bpy.context.evaluated_depsgraph_get()
    aca=B.ob(B.ACA)
    found=[]
    # CHECK hides the shared primitives when it installs the continuous
    # casting. A thumb fitted against the hidden head misses the new one.
    for ob in aca.children:
        if ob.type!='MESH' or ob.hide_render:continue
        if not ob.name.startswith(('CAB_Core.Grip','CAB_Core.Lower','CAB_Core.Rest',
              'CAB_Core.Head','CAB_Core.Trigger','CHECK_CDR.Cream grip')):continue
        o=ob.evaluated_get(graph)
        m=o.to_mesh()
        mat=o.matrix_local
        verts=[(mat@p.co)*1000 for p in m.vertices]
        found.append(BVHTree.FromPolygons(verts,[tuple(f.vertices) for f in m.polygons]))
        o.to_mesh_clear()
    return found

def seat(v,solids):
    """Round the change into a flattened contact patch. Stop all secondary
    motion on the seated side of the glove, including the edge of the pad."""
    clearance=15.
    for t in solids:
        p,n,idx,d=t.find_nearest(v,11.0)
        if p is None: continue
        if (v-p).dot(n)<0:d=-d
        clearance=min(d,clearance)
        if d<1.05:
            v+=n*(max(-.06-d,0) if d<-1.05 else ((1.05-d)**2/4.2-.06))
    return v,smooth((clearance-.9)/6.8)

def hermite(a,b,c,d,ab,bc,cd,t):
    m=bc*(c-a)/(ab+bc)
    n=bc*(d-b)/(bc+cd)
    return b+t*(m+t*(3*(c-b)-n-2*m+t*(2*(b-c)+m+n)))

def resample(path):
    dist=[(Vector(a[:3])-Vector(b[:3])).length for a,b in zip(path,path[1:])]
    rows=[]
    marks=[0.]
    for i,l in enumerate(dist):
        a,b,c,d=[path[max(0,min(i+j,len(path)-1))] for j in (-1,0,1,2)]
        steps=math.ceil(l/DIGIT_STEP)
        for j in range(steps):
            t=j/steps
            vals=[hermite(*q,dist[max(i-1,0)],l,dist[min(len(dist)-1,i+1)],t)
                  for q in zip(a,b,c,d)]
            rows.append((Vector(vals[:3]),*vals[3:],marks[-1]+t*l))
        marks.append(marks[-1]+l)
    rows.append((Vector(path[-1][:3]),*path[-1][3:],marks[-1]))
    return rows,marks

def joint_roll(d,a,span):
    # Expanded on the outside of a bend, tightly bunched towards the palm.
    u=d/span+.79*cos(a+.5)+.27*cos(2*a-.44)
    bow=.5+.5*sin(a)
    # Rolled joint with a narrow flange on either lip. The overfold at
    # the root is steeper, and the distal lip opens out with the curl.
    swell=4.95*bell(u/4.63)-1.47*bell((u+5.6)/1.47)-1.19*bell((u-5.25)/1.53)
    swell+=1.05*bell((u+7.9)/1.33)+.77*bell((u-7.65)/1.21)
    valley=-.98*bell((u-1.1)/1.23)-.6*bell((u+2.65)/1.04)
    return swell*pow(bow,1.28)+valley*pow(1-bow,2.5)

def digit(k,o,id,route,solids,thumb=False):
    n=FINGER_N[id]
    origin=WR+o.parent.location*1000
    rows,s=resample(route)
    verts=[]; pressure=[]; uv=[]; glaze=[]; bloom=[]
    # Rub marks in the vulcanised finish. A few broad strokes follow
    # each bend and the outside edge that brushes the web.
    rng=random.Random(SEED+827+33*id)
    rubs=[]
    for sector in (.77,1.26,2.06,.89,1.67):
        polar=sector+rng.uniform(-.17,.17)+(.91 if thumb else 0.)
        distance=rng.uniform(30.,78.)+(34 if thumb else 0.)
        rubs.append((polar,distance,rng.uniform(.108,.245),rng.uniform(2.71,6.82),
                     rng.uniform(-.036,.029)))
    joints=[(s[3]+2,1.49),(s[5]+2,1.14)] if thumb else [
        (s[3]+(-6.8,-.4,-4.7,-7.4)[id],(1.09,1.18,1.06,.91)[id]),
        (s[5]+(-2.64,1.92,-3.19,-5.79)[id],(1.06,1.13,1.025,.915)[id])]
    for i,(p,rz,rx,d) in enumerate(rows):
        tangent=(rows[min(i+1,len(rows)-1)][0]-rows[max(0,i-1)][0]).normalized()
        # Fingers curl about the post, thumb saddles the crown in opposition.
        axis=Vector((.8,.48,-.25)) if thumb else UP
        out=tangent.cross(axis).normalized()
        up=out.cross(tangent).normalized()
        tip=s[-1]-d
        scale=1
        end=12.8 if thumb else (9.55,9.95,9.85,9.)[id]
        if tip<end:
            scale=sqrt(max(.002,1-(1-tip/end)**2.3))
        for j in range(n):
            a=tau*j/n
            ang=(id-1.15)*.72
            bend=1.32*cos(a+ang+.24*sin(a*3))+.68*sin(a*2+.25*id)
            roll=sum(joint_roll(d-joint+bend,a,span) for joint,span in joints)
            # A stretched bladder meets a bellows, giving a soft lip and a
            # short second buckle towards the inside of the bend.
            closest=min(joints,key=lambda it:abs(it[0]-d))
            fwd=(d-closest[0]+bend)/closest[1]
            roll+=.49*bell((fwd+8.)/1.45)*cos(a*2.-ang)
            roll-=.32*bell((fwd-9.2)/1.12)*max(0.,sin(a))
            if thumb:
                roll*=.87
                roll+=.78*bell((d-s[2]+2+2*cos(a))/2.)-.49*bell((d-s[2]+4.7+2*cos(a))/1.24)
            ripple=.13*sin(3*a+id+.23*d)+.12*sin(2*a-.12*d)+.072*cos(5*a-.063*d)
            ripple+=.048*sin(9*a+d*.42+id)
            ripple+=.131*sin(6*a+.34*d+id+.75*sin(.61*d+3*a))
            # The folds do not run right round the finger. Short oblique
            # pleats bite into the lower half of the raised rubber joint.
            wrinkle=fwd-1.73*sin(a+id*.55)-.49*cos(4.1*a)
            ripple+=max(0.,sin(a-.36))*(.33*bell((wrinkle-7.9)/1.48)
                         -.32*bell((wrinkle-9.95)/1.23))
            ripple+=.138*sin(1.53*wrinkle+sin(4*a))*bell((fwd+5.)/6.8)*max(0.,sin(a))
            if thumb:
                ripple+=.48*bell((d-s[2]+5.+3.4*cos(a))/1.3)*max(0.,sin(a))
                # The thumb flexure has a fan of short creases on the side
                # that closes against the head, a smooth stretch outside.
                q=d-s[4]-.8-5.6*(a-2.84)-1.7*cos(a*3)
                m=bell((a-2.853)/.612)
                ripple+=m*(.71*bell((q-1.4)/1.93)-.56*bell((q+.97)/1.21)
                        +.52*bell((q+3.26)/1.61)-.44*bell((q+4.98)/1.23))
                q+=6.47-1.85*cos(a*3.72)
                ripple-=m*.37*bell((q+2.47)/1.46)
            if not thumb:
                ripple+=.59*bell((d-s[2]+5.4)/4.5)*max(0.,sin(a))
                # Small crinkles across the stretched hinge flange.
                ripple+=.17*cos(3.1*d+1.5*a)*bell((d-s[3]-8)/4.1)*sin(a)**2
            # A real finger narrows between the MCP and first hinge. The
            # flat on the side continues to the web of the next finger.
            back=max(0.,sin(a))
            neck=bell((d-joints[0][0]+17.8)/(12.8 if thumb else 12.))
            waist=bell((d-joints[0][0]-19.)/12.5)
            flank=.59+back*.41
            dy=-(2.24*neck+1.21*waist)*back
            dz=-(1.42*neck+1.21*waist)*flank
            if thumb:
                dy*=.57
                dz*=.63
            else:
                # The joint does not run exactly across the mould. Three
                # small diagonal compression folds ease into the taut side.
                pull=d-joints[0][0]+cos(a+.3)*3.56+.95*sin(4*a+.8*id)
                drag=.71*bell((pull+11.)/1.56)-.49*bell((pull+13.2)/1.39)
                drag+=.54*bell((pull+15.3)/1.25)-.35*bell((pull+17.3)/1.39)
                drag+=.62*bell((pull-10.)/1.63)-.31*bell((pull-12.3)/1.33)
                dy+=drag*back*(.94+.29*cos(a+id))
                dz+=drag*.44*back
                # Taut high side and a less regular lower corner, pulled
                # down at the seam by the heavy web between the fingers.
                dy+=.53*sin(.45*d+ang+sin(a*3))*back**2*neck
                dy+=1.07*bell((d-32.)/6.51)*back
                # Tension radiates diagonally across the doubled edge.
                u=pull+1.51*cos(a+ang)-.53*sin(3*a+.4*d)
                dy+=back*(.85*bell((u+4.12)/1.33)-.97*bell((u+6.42)/1.37))
                dy+=back*(.68*bell((u-3.58)/1.58)-.41*bell((u-5.02)/1.1))
                dz+=.32*bell((d-33.)/7.04)*cos(a+ang)
            v=p+scale*((rz+.53*roll+ripple+dz)*cos(a)*up+(rx+roll+ripple+dy)*sin(a)*out)
            # Round the dorsal base into the knuckle and spread its toe
            # under the edge of the restraint.
            if not thumb:
                curve=(.56,.77,.96,1.23)[id]
                v.x-=max(0.,sin(a))*(1.02+curve)*bell((v.y-27.4)/7.34)
                v.z-=.228*cos(a)*bell((v.y-37.)/5.22)
                v.z+=(.76,-.58,.52,-.93)[id]*bell((d-39.)/14.4)
                v.x+=(.14,-1.32,.26,1.58)[id]*bell((d-70.)/11.)
                # The shorter fingers meet the same post but do not all
                # project the same distance past it. Keep the flats pinned.
                v.y+=(3.1,1.26,3.67,5.01)[id]*bell((d-s[5]+9.)/25.)*smooth((-v.y-24.)/12.)
                v.z+=(-.76,.7,-.37,.54)[id]*smooth((-v.y-29.)/11.)*bell((d-s[4])/18.)
                # Quarter-millimetre relief where the index would pinch the
                # middle finger at the side of the distal joint.
                if id==0:
                    v.z+=.27*bell((v.z-124.7)/4.1)*bell((v.y+32.)/6.)*bell((v.x+20.)/7.6)
                # Close the soft pad over its cast finger rest. The local
                # pressure flattens the ribbing where it meets the ivory.
                v.y+=1.73*bell((v.x+9.)/11.6)*bell((v.y+22.)/6.48)
            if thumb:
                # The thumb hooks the far shoulder of the casting. Draw only
                # its pulp inwards and down to give a full contact patch.
                pad=bell((d-s[-1]+14.)/14.)*smooth((32.-v.x)/9.)
                v.x-=pad*1.49
                v.z-=pad*1.1
                saddle=bell((v.x-4.)/9.27)*bell((v.y-22.)/8.73)*bell((v.z-170.)/7.83)
                v.y-=1.54*saddle
                v.z-=.47*saddle
            v,mobility=seat(v,solids)
            verts.append(mm(v-origin))
            uv.append((d+id*36.847,(j/n)*76.))
            # The moulded joint stretches and scuffs on the high point.
            shoulder=(.86,.953,.813,.77,.872)[id]*bell((fwd+.52)/5.3)*(.68+.32*sin(a))
            shoulder+=.24*bell((fwd+12.+1.3*cos(a))/3.8)*max(0.,sin(a+id*.32))
            if not thumb:
                # Where the fold is repeatedly drawn out, the wax wears
                # down over a wider area. The lower fingers take more load.
                pullback=d-joints[0][0]+1.54*cos(a+ang)
                shoulder*=1.-(.1,.57,.16,.045)[id]*bell((pullback-.6)/7.1)
                shoulder+=(.24,.18,.34,.52)[id]*bell((pullback+17.)/9.73)*back
                shoulder+=(.14,.23,.27,.31)[id]*bell((pullback-9.4)/6.18)*back
                shoulder+=(.05,.08,.17,.32)[id]*back
            contact=.79*(1-mobility)*smooth(d/s[-1])
            glaze.append(min(1.,shoulder+contact+.42*bell((tip-7.5)/8.)))
            score=0.
            for polar,station,wd,ht,skew in rubs:
                if abs(d-station)<ht*2.:
                    score+=bell((d-station)/ht)*bell((a-polar+skew*(d-station))/wd)
            bloom.append(min(1.,score))
            if thumb:
                # Press into the head, roll back under the releasing pressure.
                w=smooth(d/68)
                delta=Vector((-1.18,-2.88,-1.62))*w
                delta+=out*(sin(a)*1.03*bell((d-s[5])/14))
                delta.z-=.47*bell((d-s[5]-4.)/28.)
            else:
                w=bell((d-joints[0][0]+13)/27)
                # Finger pads stay seated. The outside of the hinge rolls
                # over the joint and the ribbing opens on the knuckle.
                delta=Vector((.15,-(.97,.85,1.1,.81)[id],-.19+id*.106))*w
                delta+=out*(.73*sin(a)*w+.3*bell((d-joints[1][0])/8))
                delta+=out*(back*w*(.48*bell((pull+4.1)/2.43)-.36*bell((pull+9.38)/1.97)))
            pressure.append(mobility*delta)
    faces=skin_faces(len(rows),n,True)+[tuple(range(n-1,-1,-1)),tuple(range(len(verts)-n,len(verts)))]
    recut(o,verts,faces,uv)
    mask=o.data.attributes.new('Polish','FLOAT','POINT')
    mask.data.foreach_set('value',glaze)
    mask=o.data.attributes.new('Dry rub','FLOAT','POINT')
    mask.data.foreach_set('value',bloom)
    unwrap_tube(o.data,n,76.)
    # The load starts as one. Release first at the index and last on
    # the two bearing fingers. Bonded edges follow the same key times.
    timing=THUMB_LOAD if thumb else tuple(
        (t+round((1,6,8,3)[id]*smooth((t-5.)/21.)),v) for t,v in RUBBER_LOAD)
    add_flex(o,'Grip pressure',pressure,timing)
    bonded_edge(k,o,id,rows,verts,pressure,n,joints[0][0],timing)


def bonded_edge(k,o,id,rows,verts,pressure,n,station,timing):
    # Shallow seam at the side of a moulded finger. Tie it into the
    # stitched gusset, then let it die into the smooth hinge.
    thumb=id==4
    start=44 if thumb else 17
    stop=132 if thumb else (88,91,85,78)[id]
    vs=[];fs=[];motion=[];uv=[]
    section=((-1.06,-.25),(-.81,.12),(-.56,.35),(-.04,.13),(.47,.34),(.72,.18),(.98,-.27))
    for i in range(start,stop+1):
        d=rows[i][-1]
        phase=.51*id+.079*d
        a=(2.742 if thumb else 2.068+.14*cos(id))+.093*sin(phase)
        a+=.038*sin(.21*d+.81*id)+.052*bell((d-station-1)/5.38)
        taper=smooth((i-start)/10)*smooth((stop-i)/23)
        if thumb:a-=.0047*(d-80.)+.064*sin(d*.081)
        flat=.61 if thumb else .84
        for ix,(ds,h) in enumerate(section):
            g=(a+flat*ds*(.35+.65*taper)/13.)*n/tau
            j=int(g)
            l=i*n+j
            f=g-j
            p=verts[l].lerp(verts[l+1],f)
            m=pressure[l].lerp(pressure[l+1],f)
            tang=verts[l+1]-verts[l]
            axis=verts[l+n].lerp(verts[l+n+1],f)-verts[l-n].lerp(verts[l-n+1],f)
            normal=tang.cross(axis).normalized()
            rise=flat*h+.031*sin(.87*d+id)+.047*sin(d*2.64-ix*.45)+.047*cos(2.95*d)
            rise-=.07*bell((d-station+1.)/7.)
            # Bonding teeth leave a faint irregular 2.2 mm impression.
            line=cos(2.87*d+.87*id+.63*sin(.19*d)+ds*.26)
            rise+=(.03+.124*line)*bell(ds/.78)
            vs.append(p+mm(normal)*(rise*taper-.28*(1-taper)))
            motion.append(m)
            uv.append((d,ds))
            if i>start and ix:
                b=len(vs)-1
                fs.append((b-8,b-7,b,b-1))
    welt=k.mesh('Vulcanised edge',vs,fs,k.mat('Latex welt','424441',rough=.427,
                 noise=935,bump=.000122),o.parent,True)
    UV(welt.data,uv)
    add_flex(welt,'Hinge roll',motion,timing)

def fingers(k,root,solids):
    remove(members(root,'Finger web'))
    for id,name in enumerate(FINGERS):
        o=members(part(name),'Moulded finger')[0]
        digit(k,o,id,DIGIT_ROUTES[id],solids)
    digit(k,part('Thumb bladder'),4,THUMB_ROUTE,solids,True)


def tex_noise(m, coord, scale, detail=3., rough=.59):
    node=m.node_tree.nodes.new('ShaderNodeTexNoise')
    node.inputs['Scale'].default_value=scale
    node.inputs['Roughness'].default_value=rough
    node.inputs['Detail'].default_value=detail
    m.node_tree.links.new(coord,node.inputs[0])
    return node.outputs[0]

def maths(m,op,a,b=None):
    node=m.node_tree.nodes.new('ShaderNodeMath')
    node.operation=op
    for i,v in enumerate([a,b]):
        if v is None:continue
        if isinstance(v,(int,float)):node.inputs[i].default_value=v
        else:m.node_tree.links.new(v,node.inputs[i])
    return node.outputs[0]

def mix(m,f,a,b):
    node=m.node_tree.nodes.new('ShaderNodeMixRGB')
    m.node_tree.links.new(f,node.inputs[0])
    for j,v in enumerate([a,b]):
        if isinstance(v,str):node.inputs[j+1].default_value=shared._rgba(v)
        elif isinstance(v,tuple):node.inputs[j+1].default_value=v
        else:m.node_tree.links.new(v,node.inputs[j+1])
    return node.outputs[0]

def ramp(m,f,a,b,c=0.,d=1.):
    node=m.node_tree.nodes.new('ShaderNodeMapRange')
    node.inputs[1].default_value=c
    node.inputs[2].default_value=d
    node.inputs[3].default_value=a
    node.inputs[4].default_value=b
    m.node_tree.links.new(f,node.inputs[0])
    return node.outputs[0]

def emboss(m,f,strength,distance,prior=None):
    node=m.node_tree.nodes.new('ShaderNodeBump')
    node.inputs['Strength'].default_value=strength
    node.inputs['Distance'].default_value=distance*.001
    m.node_tree.links.new(f,node.inputs['Height'])
    if prior:m.node_tree.links.new(prior,node.inputs['Normal'])
    return node.outputs[0]

def fresh(m):
    nd=m.node_tree.nodes
    for node in list(nd):
        if node.type not in ('OUTPUT_MATERIAL','BSDF_PRINCIPLED'):nd.remove(node)
    return nd.get('Principled BSDF'),m.node_tree.links.new,nd.new('ShaderNodeTexCoord').outputs

def separate(m,v):
    n=m.node_tree.nodes.new('ShaderNodeSeparateXYZ')
    m.node_tree.links.new(v,n.inputs[0])
    return n.outputs['X'],n.outputs['Y'],n.outputs['Z']

def rubber(m,ribbed=False):
    bs,link,coord=fresh(m)
    bs.inputs['Metallic'].default_value=.014
    bs.inputs['IOR'].default_value=1.62 if ribbed else 1.47
    bs.inputs['Sheen Weight'].default_value=.047 if ribbed else .018
    bs.inputs['Sheen Roughness'].default_value=.48 if ribbed else .59
    bs.inputs['Coat Weight'].default_value=.24 if ribbed else .043
    bs.inputs['Coat Roughness'].default_value=.23 if ribbed else .39
    if ribbed:
        x,y,z=separate(m,coord['UV'])
        n=m.node_tree.nodes.new("ShaderNodeCombineXYZ")
        link(x,n.inputs[0])
        a=maths(m,'MULTIPLY',y,tau/76)
        link(maths(m,'MULTIPLY',maths(m,'COSINE',a),12.1),n.inputs[1])
        link(maths(m,'MULTIPLY',maths(m,'SINE',a),12.1),n.inputs[2])
        space=n.outputs[0]
        large=tex_noise(m,space,.083,3.1)
        noise=tex_noise(m,space,.68,2.8)
        grain=tex_noise(m,space,3.1,1.9)
        phase=maths(m,'ADD',maths(m,'MULTIPLY',x,tau/.684),
                    maths(m,'ADD',maths(m,'MULTIPLY',large,10.9),maths(m,'MULTIPLY',noise,1.41)))
        wave=maths(m,'SINE',phase)
        ridges=maths(m,'MULTIPLY',ramp(m,wave,0,1,-1,.85),ramp(m,large,.18,.94,.26,.69))
        # Worn-in ridges under the satin topcoat. Avoid a perfect comb.
        normal=emboss(m,ridges,.56,.058)
        attr=m.node_tree.nodes.new('ShaderNodeAttribute')
        attr.attribute_name='Polish'
        wax=attr.outputs['Fac']
        spec=maths(m,'ADD',ramp(m,noise,-.052,.052),ramp(m,large,.24,.552,.257,.753))
        spec=maths(m,'SUBTRACT',spec,maths(m,'MULTIPLY',wax,.119))
        link(ramp(m,wax,.14,.33),bs.inputs['Coat Weight'])
        link(ramp(m,wax,.304,.181),bs.inputs['Coat Roughness'])
        tint=mix(m,ramp(m,large,0,1,.264,.76),'171A1C','4C4A45')
        # Slight chalking in the stretched material immediately beside the
        # polished high point. It follows the rolled bends on every digit.
        stress=maths(m,'MULTIPLY',wax,maths(m,'SUBTRACT',1.,wax))
        chalk=maths(m,'MULTIPLY',stress,ramp(m,noise,.17,.82,.15,.85))
        tint=mix(m,chalk,tint,'67635B')
        scuff=m.node_tree.nodes.new('ShaderNodeAttribute')
        scuff.attribute_name='Dry rub'
        rub=maths(m,'MULTIPLY',scuff.outputs['Fac'],ramp(m,noise,0.,1.,.31,.61))
        rub=maths(m,'MULTIPLY',rub,ramp(m,grain,.14,.68,.31,.67))
        spec=maths(m,'ADD',spec,maths(m,'MULTIPLY',rub,.33))
        # Drier film on the raised fold, slightly broken by the weave
        # underneath. Only the high spots carry this paler bloom.
        tint=mix(m,rub,tint,'827969')
        # On the near side the stretched fine ribs show even between glints.
        tint=mix(m,maths(m,'MULTIPLY',ridges,.203),tint,'63615E')
    else:
        space=coord['Generated']
        large=tex_noise(m,space,9,3.5)
        noise=tex_noise(m,space,64,2.4)
        grain=tex_noise(m,space,371,2.2)
        normal=emboss(m,large,.64,.329)
        spec=maths(m,'ADD',ramp(m,noise,-.115,.138),ramp(m,large,.37,.548,.283,.726))
        tint=mix(m,ramp(m,large,0.,1.,.26,.74),'1C1F20','484743')
    # A thin bloom where the rubber has stretched over the reinforcement.
    speck=tex_noise(m,space,1.51 if ribbed else 177,2.14)
    tint=mix(m,maths(m,'MULTIPLY',speck,.099),tint,'5A5854')
    link(spec,bs.inputs['Roughness'])
    link(tint,bs.inputs['Base Color'])
    normal=emboss(m,noise,.62,.122,normal)
    link(normal,bs.inputs['Coat Normal'])
    normal=emboss(m,grain,.56,.042,normal)
    link(normal,bs.inputs['Normal'])


def radial(a):return Vector((cos(a),0,sin(a)))

def rounded(x,p):
    return math.copysign(abs(x)**p,x)

def palm_point(t,a):
    u=smooth((t-87)/57)
    v=smooth((t-134)/60)
    q=smooth((t-151)/37)
    center=Vector((-7.6*u+5*q,-t,1.3*v+1.25*sin(.055*t)))
    rx=42.85-8.25*u-24.7*v
    rz=48.8+4.44*u-9*q
    power=1.-.19*u+.04*q
    x=rx*rounded(cos(a),power)
    z=rz*rounded(sin(a),power)
    # The web of the thumb and the pad on the far side close against the
    # post, leaving the fingertips opposed, instead of wrapping a hollow.
    outside=max(cos(a),0)
    x+=outside*21.5*bell((t-169)/15.5)
    center.y-=3.1*outside*bell((t-170)/16)
    z+=6*bell((a-1.17)/.62)*bell((t-145)/19)
    if t>176:
        x*=1.-.96*smooth((t-176)/14)
        z*=1.-.48*smooth((t-176)/15)
    tension=smooth((t-86)/12)*(1-smooth((t-129)/9))
    lip=bell((t-131.5-.9*sin(3*a))/2.55)*1.15-.73*bell((t-136.)/3.2)
    fold=0.
    for c,b,f,s,w,h in TUCKS:
        dz=a-b
        d=(t-c-dz*s+1.4*sin(dz*7+t*.063))/w
        fold+=h*bell(dz/f)*(bell((d-1.9)/1.68)-.94*bell(d))
    fold+=.42*cos(9*a+t*.25+sin(7*a-t*.13))+.27*cos(16*a-t*.19)
    fold+=.54*cos(7*a-t*.084)+.48*sin(3*a-.05*t)
    fold+=.12*sin(12*a+t*.83)+.14*cos(19*a+t*.44)
    # Little longitudinal buckles feeding into the folded edge of cloth.
    fold+=1.15*bell((t-99.)/11)*cos(19*a+.31*cos(11*a)+t*.13)
    # Two shallow drawn creases cross the back of the hand. The first
    # forks at the cloth seam. The second disappears under the keeper.
    seam=(t-109.)
    u=(a-3.109)*52.+.78*seam-.009*seam**2+.42*sin(t*.48)
    pulled=bell((seam-3.)/15.)*(1.55*bell((u-2.4)/3.65)-1.23*bell((u+2.18)/2.87))
    v=(a-3.36)*52.+.28*seam+.48*sin(t*.37)
    pulled+=bell((seam-9.)/14.)*(1.24*bell((v-3.)/4.74)-1.16*bell((v+.8)/2.87))
    pulled+=.45*bell((t-107.)/9.2)*bell((u-9.)/6.2)*sin(u*1.32)
    # A faint pair of marks where the tighter webbing has pressed in.
    tuck=(a-2.69)*47.-.31*seam
    pulled+=.65*bell((t-124.)/8.31)*bell(tuck/9.1)*sin(tuck*1.18+.47*cos(.57*t))
    fold+=.23*bell((a-2.75)/.48)*sin(.91*t-13.*a+1.66*cos(11*a+t*.26))
    if 138.<t<173. and 1.23<a<2.78:
        # Two short folds feed into the web between index and thumb.
        b=(a-1.989)*46.
        q=t-153.44+.461*b-.014*b*b+.45*sin(b*.49)
        w=smooth((t-141.)/8.8)*smooth((173.-t)/9.)*bell((b-1.4)/12.2)
        lip+=w*(.92*bell((q+1.45)/2.04)-.71*bell((q-1.19)/1.83))
        lip+=w*(.46*bell((q-3.39)/1.43)-.34*bell((q-5.71)/1.61))
    return center+Vector((x,0,z))+radial(a)*(tension*(fold*.64+pulled)+lip)

def palm_flex(p):
    t=-p.y
    w=bell((t-116)/12.)*smooth((136.-t)/10.)
    return Vector((w*(.59+.52*cos(.41*t+.049*p.z)),w*.59,w*.18))

def palm(solids):
    verts=[];uv=[]
    for i in range(PALM_ROWS):
        t=86.+104*i/(PALM_ROWS-1)-5.8*sin(pi*i/(PALM_ROWS-1))
        for j in range(PALM_N):
            a=tau*j/PALM_N
            a+=.487*sin(a)
            v=palm_point(t,a)
            if t>143 and v.x>1:v=seat(v+WR,solids)[0]-WR
            verts.append(mm(v))
            uv.append((t,a*42))
    fs=skin_faces(PALM_ROWS,PALM_N,True)
    fs.extend([tuple(range(PALM_N-1,-1,-1)),tuple(range(len(verts)-PALM_N,len(verts)))])
    o=recut(part('Palm'),verts,fs,uv)
    unwrap_tube(o.data,PALM_N,tau*42)
    add_flex(o,'Dorsal tension',palm_flex,RUBBER_LOAD)
    rubber(material('Hand bladder'))
    rubber(material('Ribbed rubber'),True)
    part('Thumb bladder').data.materials[0]=material('Ribbed rubber')


def sheet(k,root,name,mat,func,nu,nv,uv,reverse=False,existing=None,closed=False):
    """Regular rectangular surface, UV in mm of actual warp and weft."""
    vs=[];fs=[];tex=[]
    for i in range(nu+1):
        for j in range(nv if closed else nv+1):
            u,v=i/nu,j/nv
            vs.append(mm(func(u,v)))
            tex.append(uv(u,v))
            if i and j and not closed:
                m=len(vs)-1
                f=(m-nv-2,m-1,m,m-nv-1)
                fs.append(f[::-1] if reverse else f)
    if closed:fs=skin_faces(nu+1,nv,reverse)
    if existing:return recut(existing,vs,fs,tex)
    o=k.mesh(name,vs,fs,mat,root,True)
    UV(o.data,tex)
    if closed:unwrap_tube(o.data,nv,uv(0,1)[1])
    return o

def strands(k,root,name,mat,lines,n=5):
    """A batch of small three-dimensional threads. Ends are sewn into cloth."""
    vs=[];fs=[]
    for path,radius in lines:
        start=len(vs)
        prev=UP
        for i,p in enumerate(path):
            along=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            if abs(prev.dot(along))>.976:prev=Vector((1.,0,0)) if abs(along.x)<.88 else Vector((0,1,0))
            side=along.cross(prev).normalized()
            prev=side.cross(along).normalized()
            r=radius[i] if isinstance(radius,(list,tuple)) else radius
            for j in range(n):
                a=tau*j/n
                vs.append(mm(p+prev*(r*cos(a))+side*(r*sin(a))))
            if i:
                for j in range(n):
                    m=start+(i-1)*n+j
                    nx=start+(i-1)*n+(j+1)%n
                    fs.append((m,nx,nx+n,m+n))
    return k.mesh(name,vs,fs,mat,root,True)

def stitch_run(fn,count,rad=.165,skip=(),seed=0):
    r=random.Random(SEED+seed)
    result=[]
    for j in range(count):
        if j in skip:continue
        a=(j+.035+r.uniform(-.023,.018))/count
        b=(j+.96+r.uniform(-.05,.012))/count
        h=rad*r.uniform(.69,1.02)
        p=[fn(a,-rad*.57),fn(.80*a+.20*b,h),fn(.23*a+.77*b,h),fn(b,-rad*.57)]
        result.append((p,rad*r.uniform(.84,1.04)))
    return result

def twill(m,c1,c2,pitch=.57,height=.076,sheen=.18):
    bs,link,coord=fresh(m)
    bs.inputs['Sheen Weight'].default_value=sheen
    bs.inputs['Metallic'].default_value=.017
    bs.inputs['Sheen Roughness'].default_value=.53
    bs.inputs['IOR'].default_value=1.47
    space=coord['UV']
    x,y,_=separate(m,space)
    grain=tex_noise(m,space,3.62,2.3)
    fray=tex_noise(m,space,.59,3)
    mottling=tex_noise(m,space,.078,4)
    a=maths(m,'ADD',maths(m,'MULTIPLY',x,tau/pitch),maths(m,'MULTIPLY',fray,1.24))
    b=maths(m,'ADD',maths(m,'MULTIPLY',y,tau/(pitch*.72)),maths(m,'MULTIPLY',mottling,2.31))
    if sheen>.16:
        # Cambers in the cloth. Diffuse the specular grid that otherwise
        # appears on the raised side of a folded strip of cotton.
        b=maths(m,'ADD',b,maths(m,'MULTIPLY',fray,2.17))
        a=maths(m,'ADD',a,maths(m,'MULTIPLY',mottling,4.31))
    warp=maths(m,'SINE',a)
    weft=maths(m,'COSINE',b)
    bias=maths(m,'MULTIPLY',maths(m,'SINE',maths(m,'MULTIPLY',a,.5)),
                maths(m,'SINE',maths(m,'MULTIPLY',b,.5)))
    relief=maths(m,'ADD',maths(m,'ADD',warp,maths(m,'MULTIPLY',weft,.62)),bias)
    normal=emboss(m,fray,.46,.092)
    normal=emboss(m,relief,.44,height,normal)
    normal=emboss(m,grain,.48,.035,normal)
    link(normal,bs.inputs['Normal'])
    link(ramp(m,grain,.48,.84,.18,.8),bs.inputs['Roughness'])
    v=maths(m,'ADD',maths(m,'ADD',maths(m,'MULTIPLY',mottling,.68),maths(m,'MULTIPLY',fray,.32)),
            maths(m,'MULTIPLY',relief,.091))
    color=mix(m,ramp(m,v,0,1,.12,.87),c1,c2)
    link(color,bs.inputs['Base Color'])
    return bs,link,coord,color

def trims(k,root):
    # Three bound gussets in the shallow wells between finger roots. The
    # material continues into the web under two close staggered stitch rows.
    gum=material('Hand bladder')
    rubberthread=k.mat('Bound web thread','595A56',rough=.295,noise=823,bump=.000065)
    # The dipped thread is wet-looking on the outside of each pick.
    thread_finish=rubberthread.node_tree.nodes['Principled BSDF']
    thread_finish.inputs['Coat Weight'].default_value=.29
    thread_finish.inputs['Coat Roughness'].default_value=.218
    for i,(z,x,w,length) in enumerate(GUSSETS):
        def pp(u,v,h=0):
            t=146.+length*u
            slope=(.44,-.11,-1.36)[i]
            splay=1.03+.59*bell(u/.22)-.28*bell((u-.69)/.22)
            splay+=.101*cos(i*.7+u*11.)
            zz=z+v*w*.5*splay+slope*u+.41*sin(5.6*u+i)
            zz+=(-1.25,1.71,-1.1)[i]*smooth((u-.53)/.45)
            yy=-t+3.5*u**5*max(0.,1-v*v)
            yy+=1.47*v*v*(1-smooth(u/.29))
            xx=x+((21,24,19)[i])*u**1.49-1.11*bell((u-.58)/.22)
            xx-=.78*bell((u-.26)/.13)+.14*sin(t*2)+.25*sin(u*11+i)
            xx+=.54*v*v+.149*bell(v/.24)
            # Double the gusset back into the palm between the two roots.
            # The mid web is deeper near the belt, shallower near its toe.
            xx+=i%2*(1.59+1.07*u)
            xx+=.18*cos(v*6.+u*31.1)
            xx+=.36*bell((u-.78)/.27)
            xx-=.83*bell((u-.063)/.141)+.42*bell((abs(v)-.53)/.16)
            xx+=.32*sin(t*1.98+5*v+i)*cos(v*3.39-u*11.4)
            # A short row of rubberised overcasting down the centre.
            xx-=.155*sin(2.5*t+v*2)*bell(v/.64)
            xx+=(-1.43,-.25,1.26)[i]*v*smooth(u/.23)-h
            xx+=6.6*u**8+1.13*u**3*v
            return Vector((xx,yy,zz))
        def strip(u,v):
            flank=2*v-1
            p=pp(u,flank)
            p.x+=9.74*abs(flank)**8+10*u**24+2.14*(1-u)**20
            p.y+=2.21*u**22
            return p
        def flex(p):
            g=smooth((-p.y-149.)/25.)
            return Vector((-.27,-.49,-.15+i*.117))*g
        o=sheet(k,root,'Finger web',gum,strip,WEB_ROWS,WEB_STEPS,lambda u,v:(u*length,v*w))
        add_flex(o,'Welt load',flex,RUBBER_LOAD)
        lines=[]
        for j in range(2):
            s=[-.47,.47][j]
            lines.extend(stitch_run(lambda u,h:pp(.115+.738*u,s+.035*cos(41*u+i),.188+h),
                          WEB_CASTS[i],.274,seed=i*2+j))
        rng=random.Random(SEED+29+i)
        for n in range(WEB_CASTS[i]):
            u=.109+n*(.745/WEB_CASTS[i])+rng.uniform(-.0036,.0036)
            # Slightly diagonal picks of the overcast, nearly swallowed
            # by the shiny latex. Widen the mouth at the knuckle.
            r=.273+rng.uniform(-.055,.054)
            a=rng.uniform(.01,.0325)
            b=rng.uniform(-.14,.39)
            lines.append(([pp(u,-.514,-.23),pp(u+.002,-.29,.116+b),
                           pp(u+a*.61,.012,.17+b),pp(u+a,.313,.091+b*.95),
                           pp(u+a*1.36,.491,-.2)],r))
        o=strands(k,root,'Gusset stitch',rubberthread,lines,4)
        add_flex(o,'Stitch load',flex,RUBBER_LOAD)


def belt_point(x,a,h=0):
    """x transverse in mm, a about the wrist. Surface swelling at the rails."""
    t=142.4+x+.98*sin(3*a+.27)+.65*sin(5*a+.45)+.31*x*cos(a)*.06
    normal=radial(a)
    p=palm_point(t,a)
    lift=1.71+.14*cos(1.87*x)+.12*cos(18*a+.42*x)
    lift+=.87*bell((a-2.74)/.14)+.75*bell((a-3.07)/.08)
    lift+=1.64*bell((a-2.48)/.24)+.24*sin(x*.36)*sin(a*11-.59)
    lift+=1.2*bell((a-3.72)/.19)
    return p+normal*(lift+h-6.8*(1.-smooth((a-BELT_ARC[0])/.147))-6.2*smooth((a-BELT_ARC[1]+.22)/.22))

def return_flap(u,v,h=0):
    a=BUCKLE_ANGLE-.026-u*.976
    x=(v-.5)*14.2-.5*u-.42*sin(u*3)
    height=1.29+.33*cos(6*u+v)+1.6*bell((u-.089)/.095)
    height+=u**9*(1.2+1.36*v+.48*sin(9*v+.45))
    height+=.38*bell((u-.735+.127*v)/.057)-.26*bell((u-.61+.078*v)/.049)
    return belt_point(x,a,height+h)

def strap_edges(k,root):
    thread=k.mat('Leno thread','484C44',rough=.64,noise=1203,bump=.00006)
    lines=[]
    for x in (-6.55,6.55):
        path=[belt_point(x,BELT_ARC[0]+i*(BELT_ARC[1]-BELT_ARC[0])/133,.02) for i in range(134)]
        lines.append((path,.32))
    strands(k,root,'Strap edge',thread,lines,5)
    lines=[]
    for v in (.041,.965):
        path=[return_flap(j/45,v,.075) for j in range(46)]
        lines.append((path,.27))
    strands(k,root,'Flap edge',thread,lines,5)
    tacks=[]
    for row in range(3):
        u=.731+.027*row
        tacks.extend(stitch_run(lambda v,h:return_flap(u+.006*sin(v*3.75+row),
                                 .066+.883*v,.169+h),6,.209,seed=59+row))
    strands(k,root,'Flap lockstitch',thread,tacks,5)
    # Staggered bar tacks with a slight bend; narrow cut selvage binding.
    rows=[]
    for i in range(STRAP_TACKS):
        a=3.36+i*.035
        rows.extend(stitch_run(lambda u,h:belt_point(-5.95+11.9*u,a+.007*sin(pi*u),.22+h),
                               6,.18,seed=i))
    strands(k,root,'Box tack',thread,rows,5)
    # The lengthwise woven band is edged in the faded blue backing visible
    # along the turned end in the flown-glove photograph.
    lining=k.mat('Backing tape','546875',rough=.76,noise=1215,bump=.0002)
    sheet(k,root,'Backing selvage',lining,
          lambda u,v:return_flap(.42+.46*u,1.003+.112*v+.017*sin(17*u),-1.03+.28*sin(pi*v)),
          22,4,lambda u,v:(u*18,v*1.12),True)
    strands(k,root,'Edge thread',thread,[([return_flap(.42+.46*i/22,1.114+.017*sin(17*i/22),-1.08) for i in range(23)],.246)],5)

def tail_response():
    """Free end of the narrow transverse strap. The roller and the
    overcast part of the webbing carry the load without sliding."""
    anchor=return_flap(.21,.5)
    tip=return_flap(1.,.5)
    direction=tip-anchor
    def shift(p):
        u=smooth((p-anchor).dot(direction)/direction.length_squared)
        roll=Vector((p.x,0.,p.z)).normalized()
        return u**1.53*(roll*(1.39+.039*(p.y-tip.y))+Vector((.11,-.46,.53)))
    for name in ('Tail','Flap edge','Flap lockstitch','Backing selvage','Edge thread','Cut web ends'):
        add_flex(part(name),'Tip follows',shift,TAIL_LOAD)

def knurl(k,buckle,m):
    """Diamond-cut tension barrel. Axis local X, relieved at the races."""
    n,rings=KNURL_SIDES,KNURL_ROWS
    verts=[];fs=[]
    for i in range(rings+1):
        for j in range(n):
            a=tau*(j+(i%2)*.5)/n
            r=2.172 if i%2==0 else 2.102
            verts.append(mm((-7.25+i*14.5/rings,-2.74+r*cos(a),6.04+r*sin(a))))
    for i in range(1,rings):
        for j in range(n):
            a=i*n+j
            b=i*n+(j+1)%n
            c=(i-1)*n+(j+(i%2))%n
            d=(i+1)*n+(j+(i%2))%n
            center=(verts[a]+verts[b]+verts[c]+verts[d])*.25
            angle=tau*(j+.5+(i%2)*.5)/n
            bite=.238+.056*cos(1.35*i+j*.73)+.036*sin(6*j-.83*i)
            center+=mm((0.,bite*cos(angle),bite*sin(angle)))
            apex=len(verts);verts.append(center)
            for x,y in ((a,d),(d,b),(b,c),(c,a)):
                fs.append((y,x,apex))
    k.mesh('Knurled roller',verts,fs,m,buckle)
    k.cyl('Barrel core',mm((0,-2.74,6.04)),.00203,.0167,m,buckle,(0,pi/2,0),n=32,bevel=.00022)

def folded_return(k,buckle):
    """A 14 mm wide loop under load, tucked under the leaf spring."""
    def surface(u,v,h=0):
        x=14.13*(u-.5)
        if v<.21:
            a=.5*pi*(1.-v/.21)
            y=-1.65-1.971*cos(a)
            z=-1.44+1.971*sin(a)
        elif v<.74:
            t=(v-.21)/.53
            y=-3.621+.743*t-.14*sin(pi*t)
            z=-1.44-5.56*t
        else:
            a=pi*.54*(v-.74)/.26
            y=-.61-2.268*cos(a)
            z=-7.-2.268*sin(a)
        y+=.34*abs(u*2-1)**10+.08*sin(31*u+v*2)-h
        z+=.064*sin(17*u+2*v)+.16*(u-.5)
        return Vector((x,y,z))
    flap=sheet(k,buckle,'Return',material('Woven strap'),surface,16,24,
               lambda u,v:(14.13*u,12.8*v),True)
    flap.modifiers.new('Loop thickness','SOLIDIFY').thickness=.00056
    rows=[]
    for v in (.36,.429):
        rows.extend(stitch_run(lambda u,h:surface(.019+.965*u,v,h),7,.18,seed=63))
    strands(k,buckle,'Loop tack',material('Leno thread'),rows,4)

def buckle_work(k,root):
    from mathutils import Matrix
    chrome=material('Chrome')
    pewter=k.mat('Scuffed nickel','BEBAA8',.82,.37,noise=870,bump=.000027)
    side=k.mat('Keeper sides','646865',.77,.36,noise=498,bump=.000016)
    a=BUCKLE_ANGLE
    o=part('Buckle')
    p=belt_point(0,a)
    x=(belt_point(6,a)-belt_point(-6,a)).normalized()
    z=(belt_point(0,a-.126)-belt_point(0,a+.126)).normalized()
    y=z.cross(x).normalized()
    z=x.cross(y)
    o.location=mm(p)
    o.rotation_euler=Matrix([x,y,z]).transposed().to_euler()
    # The ends of the stampings are round at the retaining pin.
    for s in (-1,1):
        rail=k.box('Keeper rail',mm((s*8.18,-1.34,0)),(.00125,.00473,.0202),
                   chrome,o,(.13,0,0),bevel=.00057)
        k.box('Rail underside',mm((s*7.76,-1.12,.42)),(.00053,.00301,.01675),side,o,
               (.13,0,0),bevel=.00022)
        for zz,yy in SPRING_PINS:
            k.cyl('Peened pin',mm((s*8.875,yy,zz)),.00113,.00065,pewter,o,
                  (0,pi/2,0),n=15,bevel=.00026)
        for j in range(KEEPER_SCRATCHES):
            if s>0:continue
            p=Vector((s*(8.709-.031*j),-3.34+j*.184,8.31+j*.29))
            k.rod('Abraded keeper',mm(p),mm(p+Vector((0,-.13,.87+j*.107))),.00015,pewter,o,n=5)
        if s<0:
            light=k.mat('Exposed nickel','CFCEC6',.76,.294,noise=923,bump=.000046)
            for j in range(2):
                p=Vector((-8.12+j*.114,-4.812,8.77-j*.79))
                k.rod('Corner nick',mm(p),mm(p+Vector((.26-j*.41,-.1,.77-j*.18))),
                       .000179,light,o,n=6)
    # The dulled facets broaden the barrel glint at working focus.
    nickel=k.mat('Worn roller','A7A69B',.81,.414,noise=1149,bump=.000049)
    knurl(k,o,nickel)
    k.cyl('Return bar',mm((0,-.61,-7)),.00135,.0167,side,o,(0,pi/2,0),n=20,bevel=.00022)
    k.cyl('Spring pin',mm((0,-1.65,-1.44)),.00123,.0167,pewter,o,(0,pi/2,0),n=16)
    k.box('Spring leaf',mm((0,-1.34,-4.51)),(.014,.001,.0052),side,o,(.09,0,0),bevel=.00037)
    folded_return(k,o)

def belt(k,root):
    # Keep the transverse restraint, refit it over the dressed palm and
    # replace the very simple buckle rails with the pinned assembly.
    for obj in ('Strap edge','Keeper rail','Box tack','Roller','Return'):
        remove(members(root,obj))
    t=material('Woven strap')
    twill(t,'090B0C','484A45',1.034,.172,.103)
    def band(u,v):
        a=BELT_ARC[0]+v*(BELT_ARC[1]-BELT_ARC[0])
        return belt_point((u-.5)*BELT_WIDTH,a,-1.94*abs(u*2-1)**18)
    sheet(k,root,'Webbing',t,band,20,152,lambda u,v:(u*BELT_WIDTH,211*v),True,part('Webbing'))
    flap=sheet(k,root,'Tail',t,lambda u,v:return_flap(u,v,-.71*abs(v*2-1)**11),
               36,16,lambda u,v:(v*14.2,-u*48),True)
    mod=flap.modifiers.new('Turned end','SOLIDIFY')
    mod.thickness=.00085
    strap_edges(k,root)
    buckle_work(k,root)


def stamp():
    import numpy as np
    rng=np.random.default_rng(SEED)
    def arc(x,z,rx,rz,a,b):
        return [(x+rx*cos(t),z+rz*sin(t)) for t in np.linspace(a,b,14)]
    bowl=arc(1.68,5.45,1.72,1.68,pi/2,-pi/2)
    roundtop=arc(1.75,5.25,1.75,1.92,0,pi)
    roundbase=arc(1.75,1.89,1.75,1.98,pi,2*pi)
    glyphs={
       'A':[[(0,0),(1.77,7.13),(2.16,7.13),(4,0)],[(.72,1.9),(3.2,1.9)]],
       'R':[[(0,0),(0,7.13)]+bowl+[(0,3.77)],[(1.69,3.8),(3.55,0)]],
       'M':[[(0,0),(0,7.13),(.16,7.13),(2.12,2.92),(4.06,7.13),(4.22,7.13),(4.22,0)]],
       'S':[arc(1.64,5.56,1.59,1.64,.03,pi*1.315)+
            arc(1.53,1.85,1.76,1.91,pi*.318,-pi*.93)],
       'T':[[(0,7.13),(4.13,7.13)],[(2.04,7),(2.04,0)]],
       'O':[roundtop+roundbase+[roundtop[0]]],
       'N':[[(0,0),(0,7.13),(.16,7.13),(3.52,0),(3.7,0),(3.7,7.13)]],
       'G':[roundtop+roundbase+[(3.5,3.1),(2.11,3.1)]]}
    # A hand-applied impression with a few dry spots on the weave.
    mask=np.zeros((INK_H,INK_W),np.float32)
    pitch=5.918
    for j,ch in enumerate(MARKING):
        x0=(TAPE_WIDTH-(len(MARKING)-1)*pitch)*.5+j*pitch-1.88
        left=int((x0-1.5)*20);right=int((x0+5.62)*20)
        yy,xx=np.mgrid[:INK_H,left:right]
        z=(yy*.05-6.89)*1.006+rng.uniform(-.098,.108)+(j-4)*.042
        x=xx*.05-x0+rng.uniform(-.076,.1)+.024*z+rng.uniform(-.013,.016)*z
        x+=.039*np.sin(z*4+x*.3)+rng.normal(0,.025,x.shape)
        z+=.032*np.cos(x*6-z)+rng.normal(0,.023,x.shape)
        d=50.
        for run in glyphs[ch]:
            for (ax,az),(bx,bz) in zip(run,run[1:]):
                vx,vz=bx-ax,bz-az
                t=np.clip(((x-ax)*vx+(z-az)*vz)/max(vx*vx+vz*vz,1.e-5),0,1)
                d=np.minimum(d,(x-ax-t*vx)**2+(z-az-t*vz)**2)
        edge=.573+rng.uniform(-.049,.037)
        density=np.clip((edge-np.sqrt(d))/.087+.38,0,1)
        opacity=.937+.041*np.sin(7.4*z+1.35*x)+.062*np.cos(x*15.3)
        opacity-=rng.exponential(.032,x.shape)
        # A dry skipped pick and a weak rolled edge to the impression.
        dx=xx*.05
        opacity-=.37*np.exp(-((dx-15.78-.38*z)/1.32)**2-((z-3.1)/3.81)**2)
        opacity-=.23*np.exp(-((dx-47.51+.18*z)/2.93)**2-((z-1.1)/1.82)**2)
        opacity-=.26*np.exp(-((z-5.65+.013*dx+.035*x)/.159)**2)
        opacity-=.061*np.exp(-((x-.81)/1.5)**2-((z-5.9)/1.3)**2)
        opacity-=.15*np.exp(-((z-1.74+.041*x)/.074)**2)
        mask[:,left:right]=np.maximum(mask[:,left:right],density*np.clip(opacity,0,1))
    im=bpy.data.images.new(PREFIX+'.Cotton stamp',width=INK_W,height=INK_H,alpha=False)
    im.colorspace_settings.name='Non-Color'
    rgba=np.ones((INK_H,INK_W,4),np.float32)
    rgba[:,:,:3]=mask[:,:,None]
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im

def tape_mat(k):
    m=k.mat('Laundry ink','D8CEB5',rough=.69)
    bs,link,coord,ground=twill(m,'B9B09D','EDE5D4',.526,.091)
    tree=m.node_tree
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=stamp()
    tex.interpolation='Linear'
    tex.extension='EXTEND'
    sc=tree.nodes.new('ShaderNodeVectorMath')
    sc.operation='MULTIPLY'
    sc.inputs[1].default_value=(1/TAPE_WIDTH,1/TAPE_HEIGHT,1)
    link(coord['UV'],sc.inputs[0])
    link(sc.outputs[0],tex.inputs[0])
    link(mix(m,tex.outputs[0],ground,'2B2C2C'),bs.inputs['Base Color'])
    return m


def cuff_point(t,a):
    """Pattern from bearing seam (t=16.5) towards the knuckles (t=96).
    Offset ridges and asymmetric valleys gather alternately at the two darts.
    The rear 19mm band stays in tension, the cut edge turns inside the palm."""
    u=smooth((t-22)/80)
    band=smooth((t-16.5)/4)
    w=smooth((t-26)/14)*(1.-smooth((t-80)/12))
    x0=-1.3*u-.76*w*cos(2*a+.7)
    z0=-.99*u+.89*w*sin(a*3)
    rx=54.15+4.14*band-11.74*u
    rz=54.4+4.07*band-5.26*u
    dr=0.;dt=0.
    # The spacing varies around the wrist, with one diagonal lap on the top.
    waves=((39.4+3.1*cos(a*3+.2)+1.5*sin(6*a-.1),2.65,1.55+.57*sin(a*4),1),
           (51.3+5.7*sin(a*2+.5)+3.16*cos(a*4+.2),3.86,2.96+1.8*sin(3*a-1.45),1),
           (64.8-6.8*cos(a*2-.69)+2.7*sin(5*a),3.41,2.4+1.65*cos(3*a-.25),-1),
           (78.9+4.5*cos(a*3-1.3)+2.6*cos(4*a-.5),3.03,2.1+1.4*sin(a*4-1.),-1))
    for c,width,h,direction in waves:
        d=(t-c)*direction/width
        dr+=h*(-1.07*bell(d*.99)+.85*bell((d-1.54)*.79)+.44*bell((d+1.67)*.92))
        dt-=direction*h*.61*bell((d-1.08)*.83)
    for b,c,s,sigma,width,height in GATHER:
        g=(a-b)/sigma
        z=(t-c)/width
        dr+=height*bell(z)*bell(g)*sin(5.*g+9*z*s)
        dt+=1.21*bell(z)*bell(g)*cos(4.*g+4.13*z)
    dr+=1.1*sin(7*a+.13*t+1.73*cos(2*a-t*.16))+.56*cos(10*a-.15*t+1.2*sin(.29*t))
    dr+=.61*sin(15*a+.152*t)+.39*cos(21*a-.19*t)
    dr+=.24*cos(.665*t+13.*a+sin(5*a))+.124*sin(27*a-.63*t)
    dr+=.33*sin(2.2*a+.49*t)*bell((a-2.98)/.62)
    dt+=.46*cos(a*8+t*.14)+.58*cos(4*a+.41*t)
    taped=bell(((a-3.119)/.246)**2)
    # Cross-grain folds converge at the edge of the less compliant band.
    diag=(a-2.46)*54.
    d=(t-54.4-.49*diag-3.2*sin(a*6.)-.7*sin(a*11))
    fulness=bell((diag+6.)/34.)
    dr+=fulness*(2.52*bell((d+2.7)/3.24)-2.11*bell((d-1.13)/2.31))
    d=t-68.1+.67*diag-2.69*sin(a*4.)
    dr+=bell((diag-4.)/25.)*(2.24*bell((d+1.97)/2.38)-1.6*bell((d-1.69)/2.52))
    d=t-76.-.40*diag+1.28*sin(a*7)
    dr+=bell((diag+24.)/22.)*(1.7*bell((d+.3)/2.3)-1.53*bell((d-2.8)/1.89))
    dr+=.34*cos(.96*t+sin(24*a+t*.1)+1.82*sin(9*a))*bell((diag+2.)/58.)
    dr*=w*(1.18-.847*taped)*(1.-.49*bell((a-4.17)/.64))
    dt*=w*(1.16-.81*taped)*(1.-.59*bell((a-3.836)/.39)*bell((t-75.)/12.))
    # The cloth folds down from the exposed seam into the taped panel.
    # Pull the outer lip down and let the shadow roll under its crest.
    s=t-58.
    q=(a-2.663)*53.-.46*s+.0075*s*s+.54*sin(.35*s)
    lap=bell((s-2.)/17.3)*w*(1.-.89*taped)
    dr+=lap*(4.16*bell((q+2.49)/3.63)-2.54*bell((q-2.41)/2.34))
    dt-=lap*1.78*bell((q+1.43)/3.2)
    a+=lap*.049*bell((q+1.87)/3.21)
    # The doubled material is stiffer under the stamp. A smaller, broader
    # wave crosses it, anchored just below the nearer end of the hem.
    q=t-71.8+(a-3.09)*19.-1.53*sin(10*a)
    dr+=taped*w*(1.49*bell((q+2.87)/4.2)-1.09*bell((q-1.8)/2.54))
    # Bias lines from the felled edges pull into the gathered width.
    # These folds roll over at an angle, then feather away at a seam.
    for b,c,slope,length,width,depth in (
            (2.39,76.3,-.67,19.,1.66,1.31),
            (2.821,48.7,-.81,12.6,1.54,1.18),
            (2.19,49.8,.42,21.,1.47,1.75),
            (3.471,68.1,.83,15.1,1.7,1.43),
            (3.644,43.7,-.82,20.7,1.84,1.56)):
        h=(a-b)*55.
        q=(t-c-h*slope-.61*sin(.41*h)-.007*h*h)/width
        g=w*bell(h/length)*depth
        dr+=g*(bell(q+1.1)-.95*bell((q-.58)/.89)+.41*bell((q-2.61)/1.13))
        dt-=g*.68*bell(q+.91)
    # A small angular break travels through the doubled cloth.
    fold=t-42.4+34.*(a-3.12)+1.13*cos(a*12)
    dr+=taped*w*(.69*bell((fold+2.57)/2.91)-.51*bell((fold-.84)/2.19))
    dr+=w*.23*bell((a-2.84)/1.04)*sin(.73*t+23*a+1.4*sin(31*a-.16*t))
    dr+=.28*w*sin(19*a-.44*t+1.3*sin(t*.18+11*a))
    # Small circumferential fullness where the folded outer binder is sewn.
    dr+=band*(.56*cos(3*a-.6)+.25*sin(8*a)+.07*cos(15*a))
    dr+=.84*bell((t-20.)/1.85)+.57*bell((t-36.5)/1.6)+.78*bell((t-93.8)/2.18)
    dr-=.38*bell((t-22.15)/.93)+.39*bell((t-34.71)/.95)+.4*bell((t-91.6)/.86)
    dr+=.13*sin(a*30+.18*t)*bell((t-33.)/14.)
    dr+=.20*band*cos(17.*a+.054*t)+.09*sin(22*a+t*.53)
    dr-=7.25*smooth((t-95.1)/2.61)
    dt+=.88*sin(4*a-.82)+.55*cos(7*a+1.18)+.17*cos(15*a)
    dt*=.39+.64*band
    dt+=u*(1.45*sin(3*a-.32)+.65*cos(7*a))
    # Broad seam puckering under the visible panel, easing towards its turn.
    for b in (2.448,2.689,3.704):
        seam=a-b-.012*sin(.053*t)
        dr+=.239*bell(seam/.059)*sin(2.26*t+7*a)*band
        dr+=band*(.72*bell((seam-.047)/.049)-.61*bell(seam/.038))
        dr+=band*.29*bell(seam/.17)*sin(.879*t+13*a+1.28*sin(.29*t))
    x=x0+(rx+dr)*cos(a)
    z=z0+(rz+dr)*sin(a)
    return Vector((x,-t-dt,z))

def cuff_flex(p):
    # Shortening is gathered just to the hand side of the rigid band. The
    # variations along the cylinder continue onto all attached trim and ink.
    t=-p.y
    w=smooth((t-19)/24)*smooth((94-t)/22)
    a=math.atan2(p.z,p.x)
    d=w*(1.43*sin(.289*t-2*a+sin(3*a))+.44*sin(6*a+.22*t)+.66*cos(a))
    return d*radial(a)+Vector((w*.45,w*(1.12+.56*sin(a*4+.16*t)),w*-.64))

def cuff_relax(p):
    # A smaller delayed strain is taken by the bias folds, tapering
    # away before either binding to keep the tape and seam locked.
    t=-p.y
    w=smooth((t-27)/24.)*smooth((91-t)/26.)
    a=math.atan2(p.z,p.x)
    g=sin(t*.251+.89*sin(4.*a)+2*a)
    return w*(radial(a)*(.74*g+.23*cos(.37*t+6*a))+
              Vector((.08,.64+.26*sin(t*.15+3.*a),-.43*cos(a))))

def ease_cuff(o):
    add_flex(o,'Gather at the ferrule',cuff_flex,CUFF_DELAY)
    add_flex(o,'Bias relaxes',cuff_relax,CLOTH_RETURN)

def cuff(k,root):
    for n in ('French seam','Folded hem','Seam tape','Stitch'):
        remove(members(root,n))
    remove([o for o in root.children if '.Stamped ' in o.name])
    cloth=k.mat('Restraint cloth','D9D3C3',rough=.67)
    twill(cloth,'A89D8B','F4EEDD',.471,.069,.214)
    verts=[];uv=[]
    for i in range(CUFF_ROWS):
        t=16.51+(97.72-16.51)*i/(CUFF_ROWS-1)
        for j in range(CUFF_N):
            a=tau*j/CUFF_N
            a+=.429*sin(a)
            verts.append(mm(cuff_point(t,a)))
            uv.append((t,56*a))
    o=recut(part('Cuff'),verts,skin_faces(CUFF_ROWS,CUFF_N,True),uv)
    unwrap_tube(o.data,CUFF_N,tau*56)
    o.data.materials[0]=cloth
    ease_cuff(o)
    mat=tape_mat(k)
    def face(u,v,h=0):
        t=22.79+u*TAPE_WIDTH+.6*sin(pi*v)+.19*sin(11*v-6*u)
        a=3.109-(v-.5)*.347+.017*sin(u*6.2)+.035*u
        a+=.004*sin(19*u+v*2.1)+.0034*cos(36*u)*abs(v*2.-1.)**2
        a+=.014*bell((u-.36)/.054)-.021*bell((u-.691)/.078)
        a+=.006*sin(38*u+v*2.)+.0031*sin(72*u+3.71*v)*abs(v*2.-1.)**2
        lip=abs(v*2.-1.)
        depth=.494-.16*lip**5-.11*abs(u*2-1)**10
        depth+=.081*cos(u*39.-v*2.1)+.065*sin(u*71.-v*7.)
        depth+=.62*u**22*v**5+.13*sin(21*u+.83)*lip**9
        depth+=.074*cos(2.64*t+v*3.91)*lip**4
        # Gentle tension at stitches, opening out under one end. Keep
        # the turn-under smooth around the tight crease below the R.
        depth+=lip**3*(.061*sin(17.6*u+4.86*v)-.045)
        depth+=.18*bell((u-.87)/.037)*(1-v)**8
        return cuff_point(t,a)+radial(a)*(depth+h)
    tape=sheet(k,root,'Name tape',mat,face,LABEL_N,LABEL_ROWS,
               lambda u,v:(u*TAPE_WIDTH,v*TAPE_HEIGHT),False,part('Name tape'))
    tape.data.materials[0]=mat
    ease_cuff(tape)
    tape.modifiers.new("Turn-under","SOLIDIFY").thickness=.00055
    lines=[]
    for j,v in enumerate((.055,.945)):
        lines.extend(stitch_run(lambda u,h:face(u,v,.048+h),30,.183,seed=6+j))
    for u in (.018,.98):
        lines.extend(stitch_run(lambda v,h:face(u,v,.025+h),8,.173))
    seam=strands(k,root,'Name stitch',material('Topstitch'),lines,4)
    ease_cuff(seam)

    # Short ends of picked cotton on the turned tape and a few longer
    # strays near the last stitches. Tether both ends of the snagged loops.
    rng=random.Random(SEED+731)
    fibres=[]
    for i in range(37):
        u=rng.uniform(.075,.975)
        v=rng.choice((0.,1.))
        length=rng.uniform(.7,1.83) if i>5 else rng.uniform(3.25,5.23)
        du=length/68.*(-1 if u>.91 else 1)
        dv=(.039 if v else -.049)*rng.uniform(.45,1.54)
        loop=0 if i%3 else 1
        h=rng.uniform(.37,1.12)
        path=[face(u+du*f,v+dv*(sin(f*pi) if loop else f),h*sin(f*pi*.91)-.07)
              for f in (0,.23,.59,.83,1.)]
        fibres.append((path,[.091,.08,.074,.06,.028]))
    flyaway=strands(k,root,'Picked cotton',material('Topstitch'),fibres,3)
    ease_cuff(flyaway)


def cotton_marks(mat):
    b=mat.node_tree.nodes['Principled BSDF']
    link=mat.node_tree.links.new
    uv=next(n for n in mat.node_tree.nodes if n.type=='TEX_COORD').outputs['UV']
    x,y,_=separate(mat,uv)
    color=b.inputs['Base Color'].links[0].from_socket
    lint=tex_noise(mat,uv,.33,3.45)
    for t,a,u,v in STAIN_CENTRES:
        dx=ramp(mat,x,-1,1,t-u,t+u)
        dy=ramp(mat,y,-1,1,a*56-v,a*56+v)
        rr=maths(mat,'ADD',maths(mat,'MULTIPLY',dx,dx),maths(mat,'MULTIPLY',dy,dy))
        strength=ramp(mat,maths(mat,'ADD',rr,lint),.47,0,.48,1.26)
        color=mix(mat,strength,color,'846449')
    # Three muted rubs at the inside of the compressed cloth.
    for t,a in DARK_RUBS:
        dx=ramp(mat,x,-1,1,t-3.6,t+3.6)
        dy=ramp(mat,y,-1,1,a*56-13,a*56+13)
        rr=maths(mat,'ADD',maths(mat,'MULTIPLY',dx,dx),maths(mat,'MULTIPLY',dy,dy))
        color=mix(mat,ramp(mat,maths(mat,'ADD',rr,lint),.29,0.,.53,1.32),color,'796958')
    link(color,b.inputs['Base Color'])

def tailor_panels(k,root,cotton,cord):
    stitches=[]
    for i,a in enumerate(GORE_ANGLES):
        width=GORE_WIDTHS[i]
        def surf(u,v,h=0):
            t=18.47+76.8*u
            angle=a+(.012+.002*i)*sin(u*5+i*1.83)+.024*(u-.5)
            angle+=(v-.5)*width/56
            lip=abs(2*v-1)
            layer=.78+.42*bell((lip-.843)/.113)-1.06*lip**18
            layer-=.21*bell((lip-.67)/.083)+.32*bell((t-36.3)/2.4)
            layer+=.072*sin(t*2.6)*lip+.09*cos(v*10-u*11)
            return cuff_point(t,angle)+radial(angle)*(layer+h)
        o=sheet(k,root,'French seam',cotton,surf,78,12,
                lambda u,v:(u*76.8,v*width),True)
        ease_cuff(o)
        for j in range(2):
            v=(.124,.869)[j]
            skip=(6+i*3 if j==0 else 18+i,) if i in (2,3) else ()
            stitches.extend(stitch_run(lambda u,h:surf(.017+.965*u,v,h+.024),
                   29-i%2,.214,skip=skip,seed=8*i+j))
    o=strands(k,root,'Double felled topstitch',cord,stitches,4)
    ease_cuff(o)

def tailor_bindings(k,root,hem,cord):
    stitches=[]
    for i,(mid,width) in enumerate(HEMS):
        # Binder at the second join runs under the sewn stamp, and the
        # last binding returns down to the black bladder.
        def surf(u,v,h=0):
            a=tau*v
            t=mid+(u-.5)*width+.22*sin(6*a+1.42*i)
            x=abs(u*2-1)
            lip=.82+.72*bell((x-.697)/.263)-1.21*x**14
            lip+=.11*cos(42*a+.52*i)+.11*sin(13*a)
            if i==1:
                lip-=1.63*bell(((a-3.131)/.234)**3)
            if i==2:
                lip+=.19*bell((u-.84)/.14)
            return cuff_point(t,a)+radial(a)*(lip+h)
        o=sheet(k,root,'Folded hem',hem,surf,7,164,
                lambda u,v:(u*width,v*340),True,closed=True)
        ease_cuff(o)
        runs=(((.208,.731),),((.25,.46),(.541,.738)),((.214,.74),))[i]
        for lo,hi in runs:
            count=round((hi-lo)*131)
            stitches.extend(stitch_run(lambda v,h:surf(.43,lo+(hi-lo)*v,.109+h),
                                        count,.228,seed=23+i))
            if i==1:
                stitches.extend(stitch_run(lambda v,h:surf(.765,lo+(hi-lo)*v,.136+h),
                                        count,.189,seed=56+i))
    o=strands(k,root,'Binder stitch',cord,stitches,4)
    ease_cuff(o)

def tailoring(k,root):
    hem=k.mat('Folded cotton','C8C1AE',rough=.78)
    twill(hem,'A1947E','F0EAD9',.465,.069)
    cotton=material('Cotton tape')
    twill(cotton,'AA9F8F','F0ECDC',.453,.065)
    cord=k.mat('Waxed linen','CABFA5',rough=.61,noise=870,bump=.00009)
    cotton_marks(material('Restraint cloth'))
    tailor_panels(k,root,cotton,cord)
    tailor_bindings(k,root,hem,cord)


def metal_finish(mat, low, high, r0, r1, brush=True):
    bs,link,coord=fresh(mat)
    space=coord['Object']
    oil=tex_noise(mat,space,92.,3.1)
    fine=tex_noise(mat,space,595.,2.9)
    grain=tex_noise(mat,space,2810.,1.43)
    if brush:
        vector=mat.node_tree.nodes.new('ShaderNodeVectorMath')
        vector.operation='MULTIPLY'
        vector.inputs[1].default_value=(1,1,13.2)
        link(space,vector.inputs[0])
        brushing=tex_noise(mat,vector.outputs[0],311.,1.87)
        detail=maths(mat,'MULTIPLY',maths(mat,'ADD',brushing,grain),.5)
    else:detail=grain
    sf=maths(mat,'ADD',maths(mat,'MULTIPLY',fine,.23),maths(mat,'MULTIPLY',oil,.54))
    sf=maths(mat,'ADD',sf,maths(mat,'MULTIPLY',detail,.23))
    link(ramp(mat,sf,r0,r1,.27,.73),bs.inputs['Roughness'])
    link(mix(mat,ramp(mat,oil,0.,1.,.22,.78),low,high),bs.inputs['Base Color'])
    normal=emboss(mat,fine,.37,.019)
    link(emboss(mat,detail,.36,.014,normal),bs.inputs['Normal'])

def rub_discoloration(m):
    """A dull pink bloom, confined to the same arcs as the tool marks.
    The wrist bearing's local Z axis points back toward the hand."""
    tree=m.node_tree
    bs=tree.nodes['Principled BSDF']
    link=tree.links.new
    color=bs.inputs['Base Color'].links[0].from_socket
    rough=bs.inputs['Roughness'].links[0].from_socket
    space=next(n for n in tree.nodes if n.type=='TEX_COORD').outputs['Object']
    x,y,z=separate(m,space)
    wear=tex_noise(m,space,371,3.45)
    for a,b,axis,radius in SCUFFS:
        mid=(a+b)/2
        # Signed distance along the local tangent and the cylinder axis.
        dot=maths(m,'ADD',maths(m,'MULTIPLY',x,cos(mid)),maths(m,'MULTIPLY',y,sin(mid)))
        arc=ramp(m,dot,0,1,(radius-2.96)*.001,radius*.001)
        dy=maths(m,'ABSOLUTE',maths(m,'ADD',z,(axis+5.)*.001))
        coverage=maths(m,'MULTIPLY',arc,ramp(m,dy,1.,0.,.0003,.00337))
        intensity=maths(m,'MULTIPLY',coverage,ramp(m,wear,.095,.58,.18,.86))
        color=mix(m,intensity,color,'CD756B')
        rough=maths(m,'ADD',rough,maths(m,'MULTIPLY',intensity,.22))
    link(color,bs.inputs['Base Color'])
    link(rough,bs.inputs['Roughness'])

def ring_wear(k,root,steel):
    # Broken arcs in the opening direction and small scratches confined to
    # the two sides of the spring shoe. The colour coat is otherwise intact.
    rng=random.Random(SEED+43)
    worn=k.mat('Polished anodization','D17A70',.71,.346,noise=476,bump=.000017)
    scars=[]
    for a,b,y,r in SCUFFS:
        pts=[Vector(((r+.029)*cos(t),y+.18*sin(17*t), (r+.029)*sin(t)))
             for t in (a+(b-a)*j/34 for j in range(35))]
        scars.append((pts,[.014+.206*abs(sin(pi*j/34))**1.12*max(0.,.81+.33*sin(j*.55)) for j in range(35)]))
        for i in range(RING_SCRATCHES):
            start=a+rng.random()*(b-a)
            v=y+rng.uniform(-.89,.84)
            angle=rng.uniform(-.61,.61)
            diff=rng.uniform(.025,.086)
            points=[]
            for j in range(5):
                t=start+diff*j/4.
                points.append(Vector((cos(t)*(r+.029),v+angle*j/4+sin(i+j)*.03,sin(t)*(r+.029))))
            w=rng.uniform(.077,.161)
            scars.append((points,[.012,w,w*1.14,w*.87,.013]))
    strands(k,root,'Wear arcs',worn,scars,4)
    # A long bright slip off the locking shoe and a much shorter rub across
    # the brushed grain. Leave the ends below the colour coat.
    for a,y,arc,dy,width in ((2.28,-3.83,.041,-.92,.141),(2.84,-5.64,.017,1.48,.107)):
        p=Vector((57.478*cos(a),y,57.478*sin(a)))
        q=Vector((57.485*cos(a+arc),y+dy,57.485*sin(a+arc)))
        nick=[p,p.lerp(q,.38)+radial(a)*.031,p.lerp(q,.73)+radial(a)*.038,q]
        strands(k,root,'Bright nick',steel,[(nick,[.023,width,width*.61,.012])],4)

    # The lug is turned with a tool. A few of the small chips have gone
    # through the dye. The rest are still red at their centres.
    satin=k.mat('Abated oxide','C99E8E',.63,.432,noise=684,bump=.000048)
    slips=((2.309,-6.77,2.53,.48),(2.368,-8.09,.92,.29),(2.609,-9.34,1.49,.44),
           (2.722,-9.51,1.51,.62),(3.069,-.741,1.72,.354),(3.2,-1.04,2.61,.31),
           (3.47,-2.91,1.71,.49))
    for i,(a,y,length,width) in enumerate(slips):
        tilt=rng.uniform(-.57,.57)
        def nick(u,v):
            d=(u-.5)*length
            phi=a+d/57.50
            overhang=abs(u-.5)*2
            z=(v-.5)*width*(1.-.61*overhang**2)
            z+=.088*sin(i*1.25+16*u+v*.3)+d*tilt
            x=57.553-.052*overhang**3+.024*sin(11*u+7*v)
            return Vector((x*cos(phi),y+z,x*sin(phi)))
        sheet(k,root,'Lock rub',steel if i in (0,2,4) else satin,nick,7,2,
              lambda u,v:(u*length,v*width),True)
    # Hard contact with the stationary bearing leaves short radial lines
    # on the revealed part of the race, away from the dark seal.
    lines=[]
    for angle in (2.419,2.91,3.286):
        for _ in range(3):
            c=angle+rng.uniform(-.043,.019)
            y=rng.uniform(1.1,3.6)
            s=rng.uniform(-.014,.008)
            length=rng.uniform(1.75,3.47)
            line=[Vector((56.516*cos(c+s*t),y+length*t,56.516*sin(c+s*t)))
                  for t in (0,.26,.76,1.)]
            w=rng.uniform(.065,.11)
            lines.append((line,[.029,w,w*.786,.019]))
    strands(k,root,'Bearing flecks',steel,lines,4)

def disconnect(k,root):
    red=material('Anodized wrist')
    seal=material('Seal')
    steel=material('Chrome')
    metal_finish(red,'741D28',shared.IVA_COUPLING_RED,.285,.49)
    rub_discoloration(red)
    metal_finish(seal,'12151A','262A2E',.31,.48)
    metal_finish(steel,'858889','DADFDE',.241,.362)
    race=k.mat('Bearing race','878884',.806,.398)
    metal_finish(race,'626663','B4B8B7',.315,.546)
    for o in members(root,'Wrist bearing'):
        if o.data.materials[0]==steel:o.data.materials[0]=race
    b=red.node_tree.nodes.get('Principled BSDF')
    b.inputs['Coat Weight'].default_value=.08
    b.inputs['Coat Roughness'].default_value=.23
    accent=k.mat('Socket recess','39242B',.44,.54)
    plum=k.mat('Cut back anodization','7B1221',.63,.374,noise=283,bump=.000026)
    titanium=k.mat('Snap pin','A2A49B',.78,.37,noise=590,bump=.000018)
    # Reflecting faces remain 115 mm in diameter. The steps at the joint
    # are small enough to read as a single disconnect in a wide view.
    for name,y,r,w,m,bevel in (
          ('Rear seal',16.6,55.58,1.92,seal,.32),
          ('Race',10.22,55.41,1.87,accent,.19),
          ('Seat',8.49,56.12,.99,seal,.15),
          ('Witness edge',7.47,56.545,.56,titanium,.12),
          ('Carrier',.43,56.78,.96,plum,.23),
          ('Detent groove',-9.84,56.77,1.01,accent,.21),
          ('Collar lip',-14.96,56.47,1.02,plum,.22)):
        k.cyl(name,mm((0,y,0)),r*.001,w*.001,m,root,(pi/2,0,0),n=112,bevel=bevel*.001)
    # Three lugs share an indexed collar. The outward one has the locking
    # shoe, small guard, spring recess and tool marks by the case screw.
    for i,lug in enumerate(members(root,'Spring lock')):
        k.box('Lock shadow',mm((2.05,0,0)),(.001,.0196,.0166),accent,lug,bevel=.00048)
        k.cyl('Spring washer',mm((4.6,0,0)),.00333,.00057,plum,lug,(0,pi/2,0),n=30,bevel=.00017)
        k.cyl('Pin shoulder',mm((4.95,0,0)),.00271,.00063,titanium,lug,(0,pi/2,0),n=24,bevel=.00024)
        k.cyl('Crown',mm((5.89,0,0)),.00228,.00095,steel,lug,(0,pi/2,0),n=24,bevel=.00041)
        k.box('Driver recess',mm((6.378,0,0)),(.00019,.00393,.00063),accent,lug,(.88*i-.62,0,0),bevel=.00007)
        if i!=1:continue
        # The sprung end is rolled up slightly to admit the glove.
        k.box('Keeper tongue',mm((3.15,10.65,0)),(.00291,.0046,.0128),plum,lug,(0,0,-.09),bevel=.00056)
        k.box('Locking tab',mm((4.42,9.41,0)),(.00182,.00687,.0134),red,lug,(0,0,-.13),bevel=.00055)
        for j in range(4):
            k.box('Rib',mm((5.54-.13*j,7.48+1.19*j,0)),(.00068,.00061,.0113),red,lug,bevel=.000283)
        k.box('Leaf edge',mm((3.61,-8.89,0)),(.00101,.00361,.0138),plum,lug,(0,0,.11),bevel=.00032)
    ring_wear(k,root,titanium)


def thumb_web(k,root):
    """Curved crotch reinforcement. Seat it on the two adjoining
    bladders in both states, then key it to carry the load with the thumb."""
    from mathutils.bvhtree import BVHTree
    palm=part('Palm')
    thumb=part('Thumb bladder')
    index=members(part('Index'),'Moulded finger')[0]
    def make_shell(o,idx):
        delta=WR+(o.parent.location*1000 if o.parent!=root else Vector())
        vs=[p.co*1000+delta for p in o.data.shape_keys.key_blocks[idx].data]
        return BVHTree.FromPolygons(vs,[tuple(f.vertices) for f in o.data.polygons])
    shells=[[make_shell(o,i) for o in (palm,thumb,index)] for i in (0,1)]
    def point(u,v,idx,h=0):
        # The two curved lips trail well underneath the transverse webbing.
        x=-50.6+34.42*u
        y=32.73+12.6*(u-.32)**2+7.13*(v-.5)+9.*(1.-u)**4
        y-=1.03*idx*smooth((u-.49)/.46)
        p=Vector((x,y,229))
        z=130.
        for mesh in shells[idx]:
            hit=mesh.ray_cast(p,(0,0,-1))[0]
            if hit:z=max(z,hit.z)
        g=2*v-1
        # Narrow rubber fillet, pressed and rolled over the stitch line.
        dz=.72+.21*bell((abs(g)-.56)/.19)-2.28*g**8
        dz-=2.3*(1-u)**12+2.61*u**7+1.92*smooth((u-.679)/.132)
        dz+=.106*cos(102*u+2.3*v)+1.02*bell((u-.711+.074*(v-.5))/.077)
        return Vector((x,y,z+dz+h))-WR
    n,m=THUMB_WEB_N,THUMB_WEB_ROWS
    web=sheet(k,root,'Thumb gusset',material('Hand bladder'),lambda u,v:point(u,v,0),
              n,m,lambda u,v:(35*u,6.4*v))
    delta=[point(i/n,j/m,1)-point(i/n,j/m,0) for i in range(n+1) for j in range(m+1)]
    add_flex(web,'Web tension',delta,THUMB_LOAD)
    def runs(step):
        return stitch_run(lambda u,h:point(.11+.63*u,.59,step,h),11,.204,seed=26)
    base=runs(0)
    peak=runs(1)
    thread=strands(k,root,'Thumb overcast',material('Bound web thread'),base,4)
    delta=[]
    for (a,r),(b,_) in zip(base,peak):
        delta.extend([y-x for x,y in zip(a,b) for j in range(4)])
    add_flex(thread,'Web tension',delta,THUMB_LOAD)


def yarns(k,root):
    rng=random.Random(SEED+253)
    cotton=k.mat('Ivory fibre','DED4BD',rough=.88)
    nylon=k.mat('Charcoal fibre','3C403D',rough=.76)
    def tuft(p,t,n,l,h,w):
        d=t.normalized()*l
        normal=n.normalized()
        b=normal.cross(d.normalized())
        off=rng.uniform(-.55,.55)*l
        samples=[]
        for f in (0,.23,.47,.82,1.):
            height=h*sin(pi*f*.91)-w*(1-f)
            samples.append(p+f*d+normal*height+b*(off*f*f))
        return samples,[w,w*.91,w*.94,w*.68,w*.19]
    ivory=[]
    for i in range(COTTON_FIBRES):
        a=rng.choice([2.2,2.58,3.4,3.63,1.82])+rng.normalvariate(0,.24)
        n=radial(a)
        if i%4==1:
            c=rng.choice([2.446,2.683])
            t=rng.uniform(38.7,87.6)
            a=c+rng.uniform(-.006,.006)
            p=cuff_point(t,a)+n*.68
            tg=Vector((.26,1.,rng.uniform(-.4,.4)))
        else:
            t=rng.choice([17.7,21.44,37.41,92.32,96.14])
            n=radial(a)
            p=cuff_point(t,a)+n*.79
            tg=Vector((-sin(a),rng.uniform(-.47,.47),cos(a)))
        length=rng.uniform(.63,2.24)*rng.choice([-1,1])
        h=rng.uniform(.25,.85)
        ivory.append(tuft(p,tg,n,length,h,rng.uniform(.039,.088)))
    seam=strands(k,root,'Turned ends',cotton,ivory,3)
    ease_cuff(seam)
    dark=[]
    for i in range(NYLON_FIBRES):
        if i%4:
            u=rng.uniform(.31,1.0)
            v=rng.choice([.021,.986])
            p=return_flap(u,v,.18)
            tg=return_flap(u+.03,v)-p
        else:
            u=rng.uniform(.96,1.)
            v=rng.uniform(.05,.95)
            p=return_flap(u,v,.08)
            tg=return_flap(u+.03,v)-p
        normal=Vector((p.x,0,p.z))
        dark.append(tuft(p,tg,normal,rng.uniform(.67,1.97),rng.uniform(.13,.52),rng.uniform(.05,.109)))
    strands(k,root,'Cut web ends',nylon,dark,3)
    # The broad band is sewn down twice beside the name patch. Between
    # runs the line detours slightly at the overlap, as on the flown cuff.
    tacks=[]
    for i,a in enumerate(CLOSING_TACKS):
        def lock(u,h):
            angle=a+.004*sin(u*6.3+i)+.002*sin(u*17)
            t=20.2+u*16.45
            lift=.079+.7*bell((t-20.1)/2.7)+.99*bell((t-35.17)/2.1)
            if i in (1,2):lift+=.54
            return cuff_point(t,angle)+radial(angle)*(lift+h)
        tacks.extend(stitch_run(lock,7,.216,seed=i+53))
    seam=strands(k,root,'Short tacks',material('Waxed linen'),tacks,5)
    ease_cuff(seam)

def lay_out_materials():
    """Keep custom shader graphs legible for the integrated look pass."""
    from collections import defaultdict
    for m in bpy.data.materials:
        if not m.name.startswith(PREFIX+'.') or not m.use_nodes:continue
        tree=m.node_tree
        if len(tree.nodes)<8:continue
        depth={}
        def visit(node,d):
            if depth.get(node,-1)>=d:return
            depth[node]=d
            for socket in node.inputs:
                for link in socket.links:
                    visit(link.from_node,d+1)
        visit(next(node for node in tree.nodes if node.type=='OUTPUT_MATERIAL'),0)
        columns=defaultdict(list)
        for node in tree.nodes:
            columns[depth.get(node,0)].append(node)
        for d,col in columns.items():
            sizes=[395 if node.type in ('TEX_NOISE','MAP_RANGE','TEX_IMAGE') else
                   322 if node.type in ('ATTRIBUTE','MIX_RGB','TEX_COORD') else
                   725 if node.type=='BSDF_PRINCIPLED' else 268 for node in col]
            top=sum(sizes)/2
            for node,dy in zip(col,sizes):
                node.location=(480-337*d,top)
                top-=dy


def build():
    k,root=mount()
    solids=controller()
    sleeve(k,root)
    fingers(k,root,solids)
    palm(solids)
    trims(k,root)
    belt(k,root)
    cuff(k,root)
    tailoring(k,root)
    disconnect(k,root)
    thumb_web(k,root)
    yarns(k,root)
    tail_response()
    lay_out_materials()
