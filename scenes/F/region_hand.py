"""HAND for The length of a minute. Entry point is build().

Lengths in the builders are millimetres in the GRIP frame. World axes remain
parallel to base. The knob rotates about Y in drive(). EASE
feeds that knob and the hand. cable() solves the bow for the resulting travel.
BRACE rolls the wrist and watch together. LOAD adds flex against resistance.

To adjust the grip, start with RAYS and SIZES. The loft in hand() connects
all five digits directly into one skin. Its rest positions feed both the
shaders and the deformation keys, including the separate nails and fine hair.
Cuff and torso are in forearm(), cuff(), shirt(), nape() and operator().
No handlers, images or live simulations.
"""
import math
from math import sin,cos,pi,tau,exp,sqrt,radians
import random
from functools import lru_cache
import numpy as np
import bpy
from mathutils import Vector as V, Matrix as M
import base, shared, motion

SEED = 730630
# Control. Three worn sectors in (angle, axial centre, angular size, span).
N_KNURL, N_KNURL_ROWS, N_CORD = 66, 17, 113
POLISHED = ((.233,-5.,.614,12.), (1.224,6.,.258,7.), (2.194,-6.3,.416,7.3))
SCREWS=[(x,z) for x in (-48,58.3) for z in (-42,80)]
# Watch and band.
HOURS, MINUTES, CROWN_TEETH = 12, 60, 27
STRAP_ROWS, STITCHES_PER_RUN = 179, 19
CRYSTAL_SCARS = ((-8.32,-9.65,.41,6.7), (6.29,-11.4,1.,3.81),
                 (-9.21,-10.45,.58,3.79),(-6.57,-8.24,.39,1.42),
                 (-12.62,6.34,-.92,3.81),(-13.27,5.77,-.81,2.19),
                 (8.83,10.83,-.38,3.39),(6.89,-11.77,.99,1.74),
                 (-12.11,6.16,.42,2.96),(4.97,11.91,-.61,2.16))
STRAP_HOLES=(-1.015,-1.322)
# Hand topology and detailing. The thumb is last throughout.
DIGITS = ('Index','Long','Ring','Little','Thumb')
THUMB = N_FINGERS = len(DIGITS)-1
NQ, THUMB_WEB, WRIST_ROWS, DIGIT_ROWS = 14, 22, 56, 194
NAIL_U, NAIL_V = 36, 28
N_HAIRS, N_LOCKS = 1360, 736
N_SLEEVE, N_CUFF, CUFF_STITCHES = 88, 112, 102
PLACKET_STITCHES, BUTTONHOLE_STITCHES = 24, 28
SHIRT_ROWS, SHIRT_SIDES = 78, 116

# Continuous F keys. base.setup_shot() moves these once into the shot.
# Choose the direction before constructing the crank, cable and hand keys.
REVERSE = motion._shot() == 'S3'
TURN = radians(-14.8 if REVERSE else 14.8)
# The initial wind-up, roll, hold, and small reverse correction.
EASE = [(-8,-.025),(64,.00),(180,-.018),(215,0.),(225,.012),(238,.112),
        (244,.15),(253,.411),(267,.82),(280,1.025),(290,1),(317,.989),(347,.994),(850,1)]
LEAN = [(-7,0.),(16,.01),(34,.19),(60,.90),(73,1.),(97,.94),(171,.99),(212,.99),
        (258,1.07),(288,1.11),(337,1.06),(850,1.06)]
# The wrist first braces against the load, then the thumb takes it. Expressed
# independently of the wheel, so one can adjust the timing without a regrip.
BRACE=[(-8,-.118),(22,-.093),(61,.094),(82,.055),(171,-.022),
       (198,0.),(213,.052),(227,.402),(240,.451),(257,.773),(274,1.),(282,.921),
       (294,.73),(311,.714),(341,.658),(375,.668),(844,.683)]
LOAD=[(-9,.15),(80,.12),(174,.037),(193,.067),(208,.024),(214,.084),
      (222,.36),(232,.794),(237,.719),(245,1.),(253,.61),(263,.644),
      (275,.924),(281,.751),(298,.219),(324,.127),(356,.21),(845,.164)]
CAPILLARY=[(-8,.01),(204,0.),(219,.165),(233,.73),(247,.934),
                (258,.626),(276,.978),(286,.821),(309,.14),(337,.056),(845,.044)]

# Soft parts respond before the eccentric moves. The two outside fingers
# curl in a little late and hold while the thumb unloads. The slight tremor
# dies away as the pads relax. Use repeatable, sampled native keys.
CURL = [(-8,.04),(50,.15),(88,.063),(191,.0),(215,.084),(230,.35),(246,.73),
        (254,.607),(271,.968),(281,1.),(294,.744),(318,.538),(357,.541),(850,.529)]
if REVERSE:
    # S3 runs from F197. Take out the play, overcome static friction,
    # slow to read the mark, then make a short finishing adjustment.
    def local(keys):
        return [(base.START['S3']-1+f,t) for f,t in keys]
    EASE=EASE[:3]+local([(1,-.010145),(15,-.004),(25,.019),(32,.079),(40,.182),
                         (44,.214),(53,.552),(59,.683),(66,.705),
                         (70,.756),(78,.994),(82,1.025),(87,1.008),
                         (94,.994),(104,.989),(126,.992),(145,.99331)])+EASE[-2:]
    BRACE=BRACE[:5]+local([(2,-.052),(12,-.141),(24,.325),(32,.371),
                           (42,.246),(51,.792),(61,1.06),(69,.878),
                           (80,1.14),(89,.971),(102,.424),(113,.342),
                           (130,.461),(146,.401)])
    LOAD=LOAD[:4]+local([(9,.074),(22,.42),(31,.337),(42,1.),
                         (48,.819),(61,.459),(68,.524),(74,.945),
                         (82,.692),(92,.288),(105,.085),(123,.193),(146,.115)])
    CAPILLARY=[(f+3,t) for f,t in LOAD]
    CURL=CURL[:4]+local([(11,.067),(26,.39),(33,.282),(46,.886),
                         (61,.544),(78,.97),(88,.744),(106,.14),(124,.31),(147,.24)])
QUIVER = [(-8,0.),(182,0.)]
for _f in range(186,362):
    _strain=exp(-((_f-231.)/16.)**2)+.73*exp(-((_f-274.)/13.)**2)
    _v=.62*sin(_f*1.22+.59*sin(_f*.331))+.35*sin(_f*.895+1.6)
    QUIVER.append((_f,_v*(.113+.877*_strain)))
QUIVER.extend([(373,.0),(850,.0)])
del _strain,_v,_f

# Station and anatomical frame. U points along the forearm, N through the dial.
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
G=V(base.GRIP)
R=1000*base.GRIP_R
DEPTH=(base.FRONT-base.GRIP[1])*1000
PIN=(V(base.CABLE_PIN)-G)*1000
WATCH=(V(base.WRIST)-G)*1000
N=V(base.WATCH_NORMAL).normalized()
U=N.cross(Z).normalized()*-1
U=(U+0.09*N.cross(U)).normalized()
B=N.cross(U)
W=WATCH-31.5*N
ROLL=M.Rotation(radians(-5.6 if REVERSE else -1.88),3,U)
SHIFT=V((-2.5,-1.8,-8.4) if REVERSE else (1.61,.797,-1.21))
O=(0,0,0)

def mm(p): return V(p)*.001

def unit(p): return V(p).normalized()

def axes(i,j,k): return M((i,j,k)).transposed()

def saturate(t): return min(1.,max(0.,t))

def ease(t):
    t=saturate(t)
    return t*t*(3-2*t)

def bump(t): return exp(-t*t)

def mix(p,q,t): return p+(q-p)*t

def spow(x,a): return math.copysign(abs(x)**a,x)

def spline(seq,t):
    k=max(0,min(len(seq)-2,int(t)))
    f=t-k
    a,b,c,d=seq[max(0,k-1)],seq[k],seq[k+1],seq[min(len(seq)-1,k+2)]
    return b+(.5*f)*((c-a)+f*(2*a-5*b+4*c-d+f*(-a+3*b-3*c+d)))

def link(label,data,p=O,parent=None,rot=None):
    ob=bpy.data.objects.new('HAND_'+label,data)
    C.objects.link(ob)
    ob.parent=parent or origin
    ob.location=mm(p)
    if rot is not None: ob.rotation_euler=rot.to_euler() if hasattr(rot,'to_euler') else rot
    return ob

def empty(label,p=O,parent=None,rot=None): return link(label,None,p,parent,rot)

def key(ob,path,keys,linear=False):
    for f,v in keys:
        setattr(ob,path,v)
        ob.keyframe_insert(data_path=path,frame=f)
    base.sequence(ob)
    if linear:
        for fc in base.action_curves(ob.animation_data.action):
            if fc.data_path==path:
                for p in fc.keyframe_points: p.interpolation='LINEAR'

def mesh(label,v,f,m,parent=None,smooth=True,p=O,rot=None,bevel=0):
    me=bpy.data.meshes.new('HAND_'+label)
    me.from_pydata([mm(a) for a in v],[],f)
    if m: me.materials.append(mats[m] if isinstance(m,str) else m)
    if smooth or bevel: me.polygons.foreach_set('use_smooth',np.ones(len(f),np.bool_))
    ob=link(label,me,p,parent,rot)
    if bevel:
        mod=ob.modifiers.new("Radius",'BEVEL')
        mod.width=bevel*.001
        mod.segments=3
        mod.harden_normals=True
        mod=ob.modifiers.new("Broad flats",'WEIGHTED_NORMAL')
        mod.keep_sharp=True
    return ob

def box(label,p,d,m,parent=None,b=.0,rot=None):
    x,y,z=V(d)*.5
    return mesh(label,[(i*x,j*y,k*z) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],
         [(0,3,2,1),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],m,parent,False,p,rot,b)

def path(label,pts,r,m,parent=None,loop=False,detail=2):
    c=bpy.data.curves.new('HAND_'+label,'CURVE')
    c.dimensions='3D'
    c.bevel_depth=r*.001
    c.bevel_resolution=detail
    c.use_fill_caps=True
    s=c.splines.new('POLY')
    s.points.add(len(pts)-1)
    for a,p in zip(s.points,pts): a.co=(*mm(p),1)
    s.use_cyclic_u=loop
    c.materials.append(mats[m])
    return link(label,c,parent=parent)

def strips(n,rows,loop=True,cap=True,reverse=False):
    f=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j)
       for i in range(rows-1) for j in range(n if loop else n-1)]
    if cap:f.extend([tuple(reversed(range(n))),tuple(range((rows-1)*n,rows*n))])
    if reverse: f=[a[::-1] for a in f]
    return f

def lathe(label,p,rz,m,parent=None,n=72,axis=Z,cap=True):
    v=[(r*cos(j*tau/n),r*sin(j*tau/n),z) for r,z in rz for j in range(n)]
    ob=mesh(label,v,strips(n,len(rz),cap=cap),m,parent,True,p,Z.rotation_difference(axis))
    if cap:
        for i in (-2,-1): ob.data.polygons[i].use_smooth=False
    return ob

def cyl(label,p,r,h,m,parent=None,n=48,axis=Z,b=.15):
    b=min(b,.38*h,.45*r)
    return lathe(label,p,[(r-b,-h/2),(r-.27*b,-h/2+.3*b),(r,-h/2+b),
     (r,h/2-b),(r-.27*b,h/2-.3*b),(r-b,h/2)],m,parent,n,axis)

def rod(label,a,b,r,m,parent=None,n=32,edge=.15):
    return cyl(label,(V(a)+V(b))*.5,r,(V(b)-V(a)).length,m,parent,n,unit(V(b)-V(a)),edge)

def mat(label,h,metal=0.,rough=.48):
    m=base._mat('HAND_'+label,h,metal,rough)
    mats[label]=m
    return m

def shaders():
    for name,h,metal,r in [
        ('Steel','#B1B1A9',.93,.27),('Nickel','#E5E0CF',.96,.155),('Satin','#B4B6B7',.768,.329),
        ('Brass','#C29660',.85,.309),('Oxide','#534C42',.6,.46),('Charcoal','#2B2D33',.39,.344),
        ('PVC','#292627',0,.307),('Black','#141319',0,.58),('Dial','#EDE0C3',.117,.434),
        ('Lume','#CCB580',.32,.44),('Leather','#3F2922',0,.44),
        ('Edge','#654333',0,.6),('Thread','#A18459',0,.7),('Cotton','#737375',0,.72),
        ('Hair','#241C19',0,.61),('Wool','#262632',0,.75),('Nail','#CB8F79',0,.39),
        ('Skin','#B87551',0,.57)]:
        mat(name,h,metal,r)
    mat('Crystal','#E3E7EF',.08,.14)

def knurl(w):
    """Two crossing cuts leave diamonds with a flattened land. Three of the
    sectors have been finger polished, the one by the index most severely."""
    n=N_KNURL
    count=N_KNURL_ROWS
    y0,y1=-14.66,17.12
    dy=(y1-y0)/(count+1)
    vertices,faces,paint=[],[],[]
    polished=POLISHED
    patina=random.Random(SEED+12)
    for j in range(count):
        y=y0+(j+1)*dy
        for i in range(n):
            a=(i+(j%2)*.5)*tau/n
            wear=max(bump((math.remainder(a-u,tau))/da)*bump((y-v)/dh)
                     for u,v,da,dh in polished)
            wear*=rng.uniform(.81,1.2)
            top=.191+.467*wear+rng.uniform(-.047,.054)
            grime=.39+.24*cos(7.*a+.281*y)+.15*sin(14.*a-.49*y)-.217*wear
            greasy=patina.random()<grime
            flat=(.21 if patina.random()<.043 else .0)
            top=min(.749,top+flat)
            start=len(vertices)
            for frac,radius in [(1.,R-.98),(top+.096,R-.125-wear*.264-flat),(top,R-wear*.267-flat)]:
                for ds,dt in ((0,-1),(1,0),(0,1),(-1,0)):
                    angle=a+ds*frac*pi/n
                    vertices.append((radius*sin(angle),y+frac*dt*dy,radius*cos(angle)))
            for k in range(8):
                faces.append((start+k,start+(k+1)%4+4*(k//4),start+4+(k+1)%4+4*(k//4),start+4+k))
                if k<4: paint.append(3 if greasy else (2 if wear>.692 else 1))
                else: paint.append(4 if wear>.447 else (3 if greasy and k==7 else 0))
            faces.append(tuple(range(start+8,start+12)))
            paint.append(4 if wear>.36 else (3 if greasy and j%3==1 else 0))
    ob=mesh('Cross cut',vertices,faces,'Satin',w,False)
    ob.data.materials.append(mats['Knurl valley'])
    ob.data.materials.append(mats['Silvered'])
    ob.data.materials.append(mats['Carbon'])
    ob.data.materials.append(mats['Spent nickel'])
    ob.data.polygons.foreach_set('material_index',np.asarray(paint,dtype=np.int32))

def slotted(p,r,h,angle,parent=None,metal='Steel'):
    # Two solid halves on a recessed floor in place of a black stripe.
    pivot=empty('Machine screw',p,parent)
    pivot.rotation_euler=(M.Rotation(angle,3,'Y')@M.Rotation(pi/2,3,'X')).to_euler()
    cyl('Well',O,r+.26,.53,'Black',pivot,32)
    cyl('Slot bed',Z*.365,r,.37,'Oxide',pivot,32)
    for side in (-1,1):
        arc=[pi*(.043+.914*k/16) for k in range(17)]
        pts=[(r*cos(a),r*sin(a),z) for z in (.455,h) for a in arc]
        mesh('Driver face',pts,strips(17,2),metal,pivot,False,rot=(0,0,0 if side>0 else pi),bevel=.14)

def plate_finish():
    # Small concentric marks from turning a nut or washer against enamel.
    # Keep the older wipe far less legible than the edge of the actual cord.
    mat('Inspection varnish','#964031',.123,.316)
    mottling('Inspection varnish',3770,.29,.013)
    m=mottling('Plate paint',1795,.228,.037,.164)
    p=m.vm('MULTIPLY',m.node('TexCoord').outputs['Object'],(1000.,0.,1000.))
    p=m.vm('ADD',p,(8.,0.,19.))
    step=None
    for x,z,r in [(x,z,5.94) for x,z in SCREWS]+[(0.,0.,34.18)]:
        dist=m.node('VectorMath')
        dist.operation='DISTANCE'
        m.put(dist.inputs[0],p)
        m.put(dist.inputs[1],(x,0,z))
        rim=m.add(dist.outputs[1],-r)
        step=rim if step is None else m.calc('MINIMUM',step,rim)
    fleck=m.noise(p,1.66,3.)
    worn=m.noise(p,.321,2.6)
    # Distinguish a little graphite pressed into the seat from silver showing
    # through on raised flecks. Allow only a broken arc of the outer scratch.
    close=m.calc('ADD',m.mul(step,-.291),1.,True)
    halo=m.calc('ADD',m.mul(step,-1.34),.961,True)
    bite=m.calc('ADD',m.mul(m.add(fleck,worn),4.69),-5.42,True)
    metal=m.mul(close,bite)
    arc=m.calc('ABSOLUTE',m.add(step,-1.35),0)
    scratch=m.mul(m.calc('ADD',m.mul(arc,-7.),.844,True),
        m.calc('ADD',m.mul(worn,5.5),-2.178,True))
    col=m.p.inputs['Base Color'].links[0].from_socket
    cloud=m.noise(p,.0497,3.2,.34)
    spot=m.noise(p,.23,2.17,.23)
    stain=m.calc('ADD',m.mul(m.add(cloud,spot),2.44),-2.39,True)
    col=m.tint(1,col,m.remap(cloud,.821,1.195),'MULTIPLY')
    col=m.tint(stain,col,(.837,.781,.714,1.),'MULTIPLY')
    col=m.tint(close,col,m.remap(worn,.49,1.35),'MULTIPLY')
    col=m.tint(halo,col,(.541,.507,.466,1.),'MULTIPLY')
    bare=m.add(metal,scratch)
    col=m.tint(bare,col,(.401,.370,.33,1.))
    m.set(Base_Color=col,Metallic=m.add(.15,m.mul(bare,.667)),
          Normal=m.bump(bare,-.07,.62,m.p.inputs['Normal'].links[0].from_socket))

def lacquer(x,z,a):
    # A screwdriver must break the old torque witness before the plate can
    # come off. Lacquer bridges the head, washer and face, with a crack.
    a+=.98 if x<0 else -1.13
    along=V((cos(a),0,-sin(a)))
    across=V((sin(a),0,cos(a)))
    c=V((x,DEPTH,z))
    rnd=random.Random(int(x*31+z*17)+SEED)
    size=rnd.uniform(.483,.91)
    for segment in [[(2.13,8.93),(2.65,9.06),(3.27,9.11),(4.09,9.03),(4.33,8.89),(4.47,7.31)],
                  [(4.58,7.056),(4.7,7.179),(5.29,7.211),(5.86,7.124),(6.03,6.436),
                   (6.37,6.473),(7.02,6.411),(7.51,6.3)]]:
        pts=[]
        for k,(dist,h) in enumerate(segment):
            for j in (-1,0,1):
                w=size*j*rnd.uniform(.738,1.19)*(.517 if dist<2.61 or dist>7 else 1.)
                p=c+along*(dist+rnd.uniform(-.076,.052))+across*(.109*sin(3.3*dist)+w)
                pts.append(p-Y*(h+(.048 if j==0 else -.074)))
        mesh('Lock lacquer',pts,strips(3,len(segment),False,False,True),'Inspection varnish')

def hub_surface():
    mat('Grip black','#36353B',.39,.386)
    mat('Countermark','#DFD8BF',.059,.386)
    mat('Tools','#9B9787',.739,.363)
    mat('Carbon','#302724',.316,.514)
    mat('Spent nickel','#D8D2C7',.88,.226)
    mat('Edge chip','#615648',.461,.483)
    for name,scale,variation,depth in [('Countermark',3489,.27,.021),('Tools',2671,.42,.027),
                     ('Carbon',1742,.88,.067),('Spent nickel',2223,.36,.014),('Edge chip',1426,.71,.148)]:
        mottling(name,scale,variation,depth)
    # Edges of four partial prints on the hard black face. Broken arcs of oil
    # change the roughness more than the colour. Coordinates rotate with the cap.
    m=Texture('Grip black')
    xy=m.vm('MULTIPLY',m.node('TexCoord').outputs['Object'],(1000.,1000.,0.))
    pos=m.vm('ADD',xy,m.vm('MULTIPLY',m.noise(xy,.348,2.6,.12,True),(.389,.48,0.)))
    cloud=m.noise(pos,.336,3.11,.17)
    grain=m.noise(pos,3.59,1.68)
    # The whorl apices lie just beyond the contact patches. A shear in
    # the ridges and a few missing sectors suggest the thumb slid here.
    shear=m.noise(pos,.144,1.29,.347,True)
    ridgepos=m.vm('ADD',pos,m.vm('MULTIPLY',shear,(1.68,1.09,0.)))
    oil=0.
    for i,(x,y,w,h) in enumerate(((13.7,10.8,8.87,11.21),(14.26,-8.85,8.33,7.62),
                                  (-1.8,14.52,9.72,7.),(-13.,-12.,7.23,9.7))):
        d=m.node('VectorMath')
        d.operation='LENGTH'
        p=m.vm('ADD',ridgepos,(-x,-y,0.))
        p=m.vm('MULTIPLY',p,(1/w,1/h,0.))
        m.put(d.inputs[0],p)
        dist=d.outputs[1]
        mask=m.calc('ADD',m.mul(dist,-1.418),1.328,True)
        rise=m.calc('ADD',m.mul(dist,4.398),-.343,True)
        mask=m.mul(mask,rise)
        whorl=m.calc('SINE',m.mul(dist,93.+5.97*i),0.)
        oil=m.add(oil,m.mul(mask,m.remap(whorl,.17,1.)))
    oil=m.mul(oil,m.calc('ADD',m.mul(cloud,3.81),-1.367,True))
    c=m.tint(1,m.col,m.remap(grain,.625,1.463),'MULTIPLY')
    c=m.tint(1,c,m.remap(cloud,.263,1.89),'MULTIPLY')
    # A little pale, chalky residue in the older impressions.
    # Leave the newer prints dark and glossy on individual ridges.
    dry=m.calc('ADD',m.mul(cloud,4.81),-1.657,True)
    c=m.tint(oil,c,m.tint(dry,(.013,.009,.006,1.),(.111,.092,.072,1.)))
    m.set(Base_Color=c,Roughness=m.add(m.remap(cloud,.285,.597),m.mul(oil,-.237)),
          Coat_Weight=m.remap(oil,.08,.48),Coat_Roughness=.28,Normal=m.bump(grain,.041,.571))

def fiducial(w):
    # A chip on each lip of the milled bed. The warm old infill shows its
    # depth as the pointing line rolls through the light.
    base=V((14.84,-18.036,3.186))
    tilt=(0,-.211,0)
    box('Index recess',base,(13.42,.252,2.22),'Edge chip',w,.107,tilt)
    profile=[(-6.45,-.876),(-5.783,-.89),(-5.173,-.844),(-4.72,-.884),(-4.39,-.713),
             (-4.11,-.73),(-3.971,-.498),(-3.75,-.603),(-3.67,-.788),(-3.21,-.9),
             (1.56,-.876),(4.93,-.879),(5.731,-.901),(6.39,-.822),(6.512,-.692),
             (6.489,.719),(6.345,.863),(4.79,.871),(4.248,.784),(4.081,.538),
             (3.93,.699),(3.688,.416),(3.376,.314),(3.274,.404),(3.089,.37),
             (2.946,.757),(2.502,.724),(2.286,.907),(-2.41,.875),(-6.31,.886),(-6.502,.709)]
    mesh('Index',[(x,y,z) for y in (-.031,-.213) for x,z in profile],
         strips(len(profile),2),'Countermark',w,False,base,tilt,.038)
    # A few isolated glints outside the area where the bluing has worn through.
    rnd=random.Random(SEED+61)
    for j in range(14):
        radius=rnd.uniform(19.96,22.56)
        a=rnd.uniform(-.51,.89)
        extent=rnd.uniform(.037,.226)
        pts=[V((radius*cos(a+t*extent),-18.004,radius*sin(a+t*extent)))
             for t in (0.,.25,.43,.64,.79,1.)]
        scratch=path('Bright turn',pts,rnd.uniform(.031,.103),'Tools' if j%4 else 'Silvered',w,detail=0)
        for p,k in zip(scratch.data.splines[0].points,(.12,.52,.995,.794,.471,.06)):p.radius=k

def field_wear():
    """A few broken arcs at the high edges and two tool marks in the plate.
    Only the recently exposed parts have a silver centre."""
    rng2=random.Random(SEED+96)
    front=DEPTH-6.35
    def bite(x,z,a,span,depth):
        count=17
        v=[]
        for i in range(count):
            t=i/(count-1)
            u=span*(t-.5)
            scar=depth*(sin(pi*t)**.64)*rng2.uniform(.414,1.05)
            bias=.179*sin(27*t+z)+.123*sin(16*t+x)
            for j in (-1.,-.82,-.57,.04,.41,.68,1.):
                r=bias+j*scar
                v.append((x+cos(a)*u-sin(a)*r,front-.032-.056*bump(j/.58),z+sin(a)*u+cos(a)*r))
        o=mesh('Paint loss',v,strips(7,count,False,False),'Edge chip')
        o.data.materials.append(mats['Tools'])
        for poly in o.data.polygons:
            if 1<poly.index%6<5 and 6<poly.index<86 and rng2.random()<.826:poly.material_index=1
    for lesion in ((48.2,90.7,.066,9.67,.72),(54.71,91.04,-.081,2.46,.369),
                 (72.72,53.76,1.49,4.6,.528),(-55.88,90.14,.397,3.74,.613),
                 (39.71,-52.42,.026,7.14,.618),(58.84,72.87,.395,4.146,.621),
                 (53.77,74.54,-.52,1.92,.276),(27.76,22.34,-.514,4.19,.427),
                 (-44.22,74.68,.47,6.38,.533)):
        bite(*lesion)
    for r,a,span,metal in ((35.91,.371,.733,'Scored steel'),(36.33,.423,.48,'Tools'),
                            (36.97,1.52,.48,'Edge chip'),(34.812,1.097,.409,'Tools')):
        pts=[(r*cos(a+span*t/25.),front-.037,r*sin(a+span*t/25.)) for t in range(26)]
        ob=path('Wrench mark',pts,.166 if metal=='Scored steel' else .109,metal,detail=0)
        for j,p in enumerate(ob.data.splines[0].points): p.radius=sin(pi*j/25)**.53*rng2.uniform(.27,1.43)


def drive():
    # Set flush with the instrument front. All z positions relative to drive axle.
    mat('Knurl valley','#555860',.61,.336)
    mats['Plate paint']=shared.finish('rack','HAND_Plate')
    mat('Blued','#31373E',.638,.296)
    mat('Wire','#4C4544',.23,.55)
    for name,scale,amt,h in [('Blued',4523,.32,.012),
                             ('Knurl valley',3041,.38,.019),('Wire',5707,.42,.034)]:
        mottling(name,scale,amt,h)
    plate_finish()
    hub_surface()
    field_wear()
    box('Bed',(8,DEPTH-1.45,19),(133,2.9,146),'Oxide',b=1.29)
    box('Backplate',(8,DEPTH-4,19),(132,4.7,145),'Plate paint',b=1.18)
    for x,z in SCREWS:
        cyl('Countersink',(x,DEPTH-6.62,z),5.93,.94,'Satin',n=32,axis=-Y,b=.24)
        angle=rng.uniform(0,pi)
        slotted((x,DEPTH-7,z),4.35,1.92,angle)
        if z>0 or x<0: lacquer(x,z,angle)
    for y,r,h,m in [(91,34,8,'Satin'),(86,32,2,'Steel'),(82,26,12,'Charcoal'),(76,24,2,'Nickel'),
                    (74,20,2,'Oxide'),(71,14.1,6,'Brass'),(45,10,55,'Steel')]:
        cyl('Bearing',(0,y,0),r,h,m,n=64,axis=-Y,b=.48)
    w=empty('Correction')
    key(w,'rotation_euler',[(f,(0,t*TURN,0)) for f,t in EASE])
    lathe('Wheel',O,[(14,-27.16),(21,-26.97),(23,-26.41),(24,-24.2),
        (26.8,-23),(R,-21.8),(R,-18.5),(27.64,-17.75),(27.36,-17.43),
        (27.12,14.94),(27.63,15.21),(27.83,15.72),(27.84,16.3),(26.87,17),(21,17.1)],
        'Blued',w,112,-Y)
    knurl(w)
    for y,r,h,m in [(-15.29,27.55,.94,'Steel'),(-17.17,24,.86,'Nickel'),(-17.64,22.8,.69,'Grip black'),
                     (-18.11,8.06,.83,'Satin'),(-18.7,7.64,.76,'Blued')]:
        cyl('Cap',(0,y,0),r,h,m,w,96,-Y,b=.19)
    for r,t in [(19.6,.179),(18.9,.085),(11.14,.082),(10.73,.106)]:
        lathe('Turning',O,[(r+t,17.992),(r,18.062)],'Knurl valley',w,96,-Y,cap=False)
    # Short sector of the handle hub rubbed silver. Thin milled ivory fiducial.
    pts=[]
    for i in range(31):
        a=.029+i*.021
        for r in (20.43+rng.random()*.962+.417*sin(i*.539),22.85):
            pts.append((r*cos(a),-17.996,r*sin(a)))
    mesh('Chafe',pts,strips(2,31,False,False),'Steel',w)
    fiducial(w)
    cyl('Spindle seat',(0,-19.04,0),5.68,.66,'Brass',w,56,-Y,b=.21)
    slotted((0,-19.31,0),4.36,1.26,1.2,w)
    cable(w)

def wire_finish():
    """Cotton braid under a dark flexible varnish. Surface coordinates follow
    the actual length and roll of the wire in every keyed shape."""
    mat('Woven sheath','#353133',.115,.349)
    mat('Frayed tape','#957E5D',0.,.707)
    mat('Shellac line','#8D462C',.109,.409)
    mat('Old crimp','#85644E',.699,.416)
    mottling('Frayed tape',1718,.73,.094,.244)
    mottling('Shellac line',2345,.48,.026,.183)
    mottling('Old crimp',1524,.971,.063,.32)
    m=Texture('Woven sheath')
    # Stable distance and angle around the cable. The two counter-wound
    # rows run in and out of the window reflection as the line comes taut.
    tex=m.attr('Bolt',1)
    uv=m.node('SeparateXYZ')
    m.link(tex,uv.inputs[0])
    x,y=uv.outputs[:2]
    dirt=m.noise(tex,.538,2.41,.32)
    w=m.mul(x,6.)
    z=m.add(m.mul(y,2.83),m.mul(dirt,1.07))
    a=m.calc('SINE',m.add(w,z),0.)
    b=m.calc('SINE',m.calc('SUBTRACT',w,z),0.)
    cord=m.calc('MAXIMUM',a,b)
    thread=m.add(m.mul(cord,.68),m.mul(dirt,.67))
    col=m.tint(1.,m.col,m.remap(thread,.647,1.38),'MULTIPLY')
    m.set(Base_Color=col,Roughness=m.remap(dirt,.228,.613),Normal=m.bump(thread,.132,.526))

def cord_wrap(parent):
    """Short torn flag of stained, varnished linen. One edge is unraveling."""
    def fold(a,t,raise_by=0):
        z=16.74+9.79*t+.561*cos(a+.56)+.114*cos(4*a)
        z+=.46*t**7*sin(13*a+.637)+.17*sin(21*a+.32*t)
        r=2.59+.484*ease((21.61-z)/1.83)
        r+=.107*sin(a*2+1.47)+.128*bump((t-.768-.067*sin(a*2))/.103)
        r+=.241*bump(math.remainder(a-.42*t-1.97,tau)/.316)
        r+=.124*t**3*sin(3*a)+raise_by
        return V((r*cos(a),r*sin(a),z))
    n=42
    pts=[]
    rows=[(-.03,-.62),(.0,-.082),(.079,.0),(.18,0.),(.34,.04),(.41,.0),(.57,.06),
          (.709,.03),(.802,.0),(.891,.0),(.976,.0),(1.,-.053),(1.013,-.292),(1.015,-.58)]
    for t,h in rows:
        pts.extend(fold(tau*i/n,t,h) for i in range(n))
    tape=mesh('Binding',pts,strips(n,len(rows),cap=False),'Frayed tape',parent)
    tape.data.materials.append(mats['Shellac line'])
    for j in range(n): tape.data.polygons[4*n+j].material_index=1
    pts=[]
    for k in range(9):
        t=k/8
        for g in (-.14,0,.076):
            pts.append(fold(1.98+.432*t+g,t,.089 if not g else -.093))
    mesh('Lap',pts,strips(3,9,False,False),'Worn stitch',parent)
    rnd=random.Random(297)
    for j in range(9):
        a=rnd.uniform(-2.95,2.95)
        slip=rnd.uniform(-1.02,.84)
        length=rnd.uniform(1.47,3.92)
        pts=[fold(a+slip*t,.827+.164*t,.359*sin(t*2.79)+.77*t-.17)+Z*(length*t*t)
             for t in (0,.23,.51,.8,1.)]
        thread=path('Fray',pts,.084 if j%3 else .117,'Frayed tape',parent,detail=0)
        for p,r in zip(thread.data.splines[0].points,(.74,1,.84,.637,.11)):p.radius=r

def skin_cord(w,tips,eye,top):
    """Solve at build time for a bowed control line of fixed cut length.
    The unsupported span remembers two bends. There is a very small rotation
    about the chord as the load comes on. Keep the swaged ends nearly rigid.
    The output is a single mesh with native absolute shapes and timed swivels.
    """
    stock=128.05
    span=np.linspace(0.,stock,N_CORD)
    t=span[:,None]/stock
    wave=np.sin(t*pi)
    for i in (0,1):
        s=slice(0,20) if not i else slice(-20,None)
        wave[s]=np.linspace(*wave[s][[0,-1]],20)
    # Two soft, opposite bends arrested by tension.
    def memory(u):
        d=np.hypot(t-u,.039)
        return d-d[0]*(1.-t)-d[-1]*t
    kinks=5.12*memory(.341)-4.76*memory(.637)
    curve=next(c for c in base.action_curves(w.animation_data.action) if c.array_index==1)
    def shape(f):
        turn=curve.evaluate(f)
        foot=np.array(M.Rotation(turn,3,'Y')@eye)
        v=np.array(top)-foot
        rest=foot+v*t
        sec=tau*(f-225)/25.67
        sway=(.019+.059*bump((f-250)/27.))*(sin(sec)+.317*sin(1.58*sec+.63))
        axis=np.array((20.,-11.85,-5.))
        axis+=np.cross(v,axis)*(sway/np.linalg.norm(v))
        bow=wave*axis
        side=np.array((.78,.46,-.32))
        bow+=side*(kinks*.743+np.sin(t*tau)*.523)
        start=rest+side*kinks*.233
        # The cord cannot lengthen. As the eye moves away from the pin,
        # the remaining bow disappears faster, with a delay at first.
        # On the counterclockwise stroke the crank releases more slack.
        low,high=0.,1.85 if REVERSE else 1.28
        for _ in range(20):
            q=(low+high)/2
            pts=start+bow*q
            run=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
            if run[-1]<stock: low=q
            else: high=q
        return np.stack([np.interp(span,run,row) for row in pts.T],1)
    # A stable basis for oval sleeves of woven cord. Correct for the
    # unwrapped angle along the closing seam in the mesh corner attribute.
    n=16
    ang=np.arange(n)[None,:]*tau/n
    twist=.021*span[:,None]+.017*np.sin(t*14.61)
    radius=2.365+.055*np.cos(5*ang-span[:,None]*1.86)+.041*np.sin(2*ang+twist)
    A=(radius*np.cos(ang+twist))[:,:,None]
    B=(radius*np.sin(ang+twist))[:,:,None]
    def ring(pts):
        def unit(a):return a/np.linalg.norm(a,axis=1,keepdims=True)
        v=unit(np.gradient(pts,axis=0))
        y=unit(np.cross(v,(1.,0.,0.)))
        x=np.cross(y,v)
        return (pts[:,None,:]+x[:,None,:]*A+y[:,None,:]*B).reshape(-1,3)
    # Denser samples than the shutter around the point of take-up.
    dates=sorted(set([f for f,v in EASE]+list(range(184,355,3))+list(range(216,301))+
                     [f+.5 for f in range(270,289)]+list(range(-7,851,12))))
    coords=ring(shape(dates[0]))
    ob=mesh('Bow',coords,strips(n,N_CORD),'Woven sheath')
    grain(ob,[(a,s,0.) for s in span for a in ang[0]],tau)
    for i,f in enumerate(dates):
        pts=shape(f)
        k=ob.shape_key_add(name='Rest' if i==0 else 'Tension '+str(f),from_mix=False)
        keys=ob.data.shape_keys
        keys.use_relative=False
        k.interpolation='KEY_LINEAR'
        k.data.foreach_set('co',np.array(ring(pts)*.001,dtype='f').ravel())
        keys.eval_time=k.frame
        keys.keyframe_insert(data_path='eval_time',frame=f)
        for j,pivot in enumerate(tips):
            end=pts[::-1] if j else pts
            pivot.location=mm(end[0])
            pivot.rotation_mode='QUATERNION'
            pivot.rotation_quaternion=Z.rotation_difference(unit(end[18]-end[0]))
            for prop in ('location','rotation_quaternion'):
                pivot.keyframe_insert(data_path=prop,frame=f)
    keys.name='HAND_Tension'
    for owner in [keys,*tips]:
        base.sequence(owner)
        for fc in base.action_curves(owner.animation_data.action):
            for p in fc.keyframe_points:p.interpolation='LINEAR'


def cable(w):
    eye=V((36,43,6))
    cyl('Cam',(0,49,0),21,8,'Charcoal',w,64,-Y,b=1.)
    cyl('Cam seat',(0,44.88,0),18,1.2,'Steel',w,64,-Y,b=.41)
    rod('Crank',(0,49,0),(36,49,6),6.24,'Satin',w)
    box('Cam arm',(20.,48.57,3.32),(31.82,9.81,12.8),'Satin',w,1.73,(0,-.165,0))
    for off,r,h,m in [(6,8.7,9,'Steel'),(1,7.83,3,'Brass'),(-1.07,6.17,3,'Oxide'),
                      (-3.32,5.67,2,'Satin'),(-5.38,3.26,3.57,'Steel')]:
        cyl('Eye',eye+Y*off,r,h,m,w,40,-Y,b=.44)
    slotted(eye-Y*7.,3.12,1.24,.657,w)
    # Fixed end seated against a ferrule clamped into the control port.
    cyl('Bush',PIN,11,14,'Satin',axis=-Y,b=1.22)
    cyl('Grommet',PIN-Y*7,9.51,2.4,'Black',axis=-Y,b=.76)
    cyl('Passage',PIN-Y*9.5,7.91,4.42,'Oxide',n=6,axis=-Y,b=.6)
    cyl('Wire stop',PIN-Y*11.26,5.25,4.1,'Steel',axis=-Y,b=.81)
    top=PIN-11*Y
    wire_finish()
    tips=[empty('Swage'),empty('Swage')]
    for i,ob in enumerate(tips):
        cyl('Ferrule',(0,0,7.96),3.51,13.81,'Old crimp' if i else 'Steel',ob,b=.57)
        if i:
            cord_wrap(ob)
        else:
            cyl('Stripped collar',(0,0,9.33),3.56,1.97,'Old crimp',ob,n=32,b=.094)
            # A pair of angled flats left by the swaging tool.
            for j in (0,1):
                a=-1.792+j*.803
                box('Die scar',(3.51*cos(a),3.51*sin(a),10.1),(.105,1.186,4.23),
                    'Scored steel',ob,0.,(.135,0,a))
        for z in (3,10,11.74): cyl('Crimp',(0,0,z),3.68,.58,'Brass',ob,n=32)
        for z in (6.21,7.41,8.64): cyl('Grip mark',(0,0,z),3.57,.46,'Knurl valley',ob,n=32)
        cyl('Boot',(0,0,14.64),2.94,2.62,'PVC',ob,b=.48)
        for k in range(3):
            cyl('Relief',(0,0,16.5+k*1.74),2.84-.1*k,1.29,'Wire',ob,n=32,b=.31)
    skin_cord(w,tips,eye,top)

def mottling(name,scale,gain=.16,relief=0.,variation=.13,detail=3.,pos=None):
    m=Texture(name)
    if pos is None: pos=m.node('TexCoord').outputs['Object']
    fleck=m.noise(pos,scale,detail,.18)
    long=m.noise(pos,scale*.073,detail-.4)
    c=m.tint(1,m.col,m.remap(fleck,1-gain,1+gain),'MULTIPLY')
    c=m.tint(1,c,m.remap(long,1-gain,1+gain),'MULTIPLY')
    m.set(Base_Color=c,Roughness=m.add(m.p.inputs['Roughness'].default_value,
          m.remap(m.add(long,fleck),-variation,variation)))
    if relief: m.set(Normal=m.bump(fleck,relief,.41))
    return m

def metalwork():
    mat('SweepBright','#FA5124',.135,.292)
    mat('Undercoat','#72583B',.32,.54)
    mat('BandGrain','#815942',0.,.434)
    mat('Worn stitch','#98734E',0.,.58)
    mat('Scored steel','#716C64',.612,.487)
    mat('Amber shellac','#AD823D',.223,.502)
    mat('Clouded edge','#C8BFAC',.104,.438)
    mat('Tarnish','#8E7449',.122,.61)
    mat('PlexiScuff','#A4ADB1',.36,.38)
    mat('Hole','#241510',0.,.72)
    mat('Silvered','#D2CFC2',.76,.21)
    mat('Polished bevel','#D8DAD1',.52,.246)
    mat('Stamped','#353638',.13,.42)
    for name,scale,amp,h,gloss in [
            ('Nickel',6380,.09,.005,.12),('Steel',2410,.29,.007,.18),
            ('Satin',5294,.24,.013,.15),('Oxide',1800,.47,.033,.23),
            ('Brass',2809,.27,.01,.18),('Charcoal',3800,.24,.013,.13),
            ('Dial',7050,.128,.008,.094),('Lume',4310,.42,.011,.27),
            ('BandGrain',2452,.46,.078,.26),('Edge',2975,.44,.036,.26),
            ('Thread',4300,.46,.027,.22),('PVC',2333,.24,.02,.14)]:
        mottling(name,scale,amp,h,gloss)
    # Crazed old hide, polished where the strap goes round the bone.
    m=Texture('BandGrain')
    pos=m.node('TexCoord').outputs['Object']
    broken=m.vm('ADD',pos,m.vm('MULTIPLY',m.noise(pos,1415,1.92,0.,True),(.00075,.00075,.00075)))
    grain=m.node('TexVoronoi')
    grain.feature='DISTANCE_TO_EDGE'
    m.link(broken,grain.inputs[0])
    grain.inputs['Scale'].default_value=1604
    top=m.tint(1,m.p.inputs['Base Color'].links[0].from_socket,m.remap(grain.outputs[0],.6,2.29),'MULTIPLY')
    # The crowned hide has two zones discoloured by sweat and handling.
    edges=m.node('SeparateXYZ')
    m.link(pos,edges.inputs[0])
    edge=m.calc('ADD',m.mul(m.calc('ABSOLUTE',edges.outputs[0],0),641.),-4.21,True)
    top=m.tint(edge,top,(.53,.517,.498,1),'MULTIPLY')
    top=m.tint(m.attr('Calf edge',2),top,(1.96,1.75,1.38,1),'MULTIPLY')
    m.set(Base_Color=top,Normal=m.bump(grain.outputs[0],.094,.81,m.p.inputs['Normal'].links[0].from_socket))
    # A modest sunray finish under the cream enamel.
    m=Texture('Dial')
    v=m.node('TexCoord').outputs['Object']
    direction=m.node('VectorMath')
    direction.operation='NORMALIZE'
    m.link(v,direction.inputs[0])
    spokes=m.noise(direction.outputs[0],137,1.5)
    sock=m.p.inputs['Base Color']
    cream=m.tint(1,sock.links[0].from_socket,m.remap(spokes,.871,1.14),'MULTIPLY')
    # Discoloured binder by the rehaut. Keep the centre quiet for the sweep.
    d=m.node('VectorMath')
    d.operation='LENGTH'
    m.link(v,d.inputs[0])
    spot=m.noise(v,618.,3.12,.38)
    patina=m.calc('ADD',m.add(m.mul(d.outputs[1],181.),m.mul(spot,.833)),-2.354,True)
    cream=m.tint(patina,cream,(.961,.807,.592,1.),'MULTIPLY')
    specks=m.calc('ADD',m.mul(spot,9.83),-6.162,True)
    m.put(sock,m.tint(m.mul(patina,specks),cream,(.541,.291,.168,1),'MULTIPLY'))

def watch():
    # Cock the strap so the case rests off square, maintaining the dial normal.
    d=empty('Timepiece',WATCH,rot=axes(U,B,N)@M.Rotation(.064,3,'Z'))
    cyl('Caseback',(0,0,-8.04),16.5,3.54,'Steel',d,104,b=.95)
    lathe('Case',O,[(15.8,-8.45),(16.38,-8.37),(18.45,-6.54),(18.94,-6.17),(19.,-5.94),
       (19.,-3.44),(18.82,-3.16),(18.28,-2.84),(18.28,-2.32),(17.7,-2.1),(16.5,-.73)],'Steel',d,128)
    cyl('Gasket',(0,0,-1.92),18.23,.43,'Charcoal',d,112)
    lathe('Bezel',O,[(17.7,-1.85),(18.53,-1.78),(18.68,-1.59),(18.68,-1.29),
            (18.55,-.98),(17.63,-.07),(17.18,.065),(16.79,.08),(16.72,-.07),(16.64,-.67)],
          'Nickel',d,128,cap=False)
    cyl('Seal',(0,0,-.36),16.86,.59,'Black',d,128)
    cyl('Dial',(0,0,-.16),16.44,.34,'Dial',d,128,b=.04)
    lathe('Rehaut',O,[(16.79,-.41),(16.80,.21),(16.56,.36),(16.22,.04),(16.07,.01)],
          'Silvered',d,128,cap=False)
    for r,t in [(14.79,.064),(15.91,.084)]:
        lathe('Rail',O,[(r+t,.02),(r,.02)],'Stamped',d,128,cap=False)
    divisions=MINUTES//HOURS
    for j in range(MINUTES):
        a=j*tau/MINUTES
        v=V((-sin(a),cos(a),0))
        u=V((cos(a),sin(a),0))
        box('Division',15.371*v+.048*Z,(.163 if j%divisions else .37,1.088,.047),'Stamped',d,0,(0,0,a))
        if not j%divisions:
            width=1.47 if not j%15 else 1.05
            # The top pair tells twelve even when the dial is seen sideways.
            for branch in ((-.61,.61) if not j else (0.,)):
                w=.91 if branch else width
                anchor=13.06*v+u*branch
                box('Baton',anchor+.203*Z,(w,3.25,.354),'Silvered',d,.102,(0,0,a))
                if j==45:
                    # A small arc of exposed yellow base at 3 o'clock.
                    box('Rubbed',anchor+.38*Z,(w-.215,2.97,.04),'Amber shellac',d,0,(0,0,a))
                    # The end broke away on a slant, leaving two specks of enamel.
                    profile=[(-.407,-1.48),(.403,-1.48),(.402,.511),(.186,.732),(.073,.669),
                             (-.026,.946),(-.268,.957),(-.39,1.28)]
                    mesh('Enamel',[(x,y,z) for z in (.392,.426) for x,y in profile],
                         strips(8,2),'Charcoal',d,False,anchor,(0,0,a))
                    for dx,dy in ((.3,.916),(-.12,1.32)):
                        cyl('Fleck',anchor+u*dx+v*dy+Z*.402,.093,.04,'Charcoal',d,9,b=.009)
                else:
                    box('Enamel',anchor+.39*Z,(w-.228,2.97,.045),'Charcoal',d,0,(0,0,a))
            cyl('Lume dots',v*10.78+Z*.083,(.343 if j%15 else .431)*(1+.069*cos(j*1.62)),
                .17,'Lume' if j not in (25,40,55) else 'Tarnish',d,n=15,b=.069)
    for label,period,length,width,zz in [('Hours',43200,10.52,2.149,.604),
        ('Minutes',3600,14.36,1.24,.971),('Seconds',60,15.58,.437,1.326)]:
        pivot=empty(label,parent=d)
        if period==60:
            rod('Sweep', (0,-4.96,zz),(0,length,zz),width*.5,'SweepBright',pivot,n=16,edge=.022)
            cyl('Weight',(0,-3.8,zz),.749,.186,'SweepBright',pivot,40,b=.06)
            cyl('Weight core',(0,-3.8,zz+.10),.435,.09,'Charcoal',pivot,32,b=.03)
        else:
            w=width*.5
            pts=[(-w*.68,-1.83),(w*.68,-1.83),(w,1.95),(w*.71,length-.99),
                 (0,length),(-w*.71,length-.99),(-w,1.95)]
            mesh('Sword',[(x,y,z) for z in (zz-.094,zz+.094) for x,y in pts],
                 strips(7,2),'Black',pivot,False,bevel=.046)
            box('Inlay',(0,length*.53,zz+.11),(width*.465,length*.606,.027),'Lume',pivot)
            rod('Facet',(w*.893,2,zz+.086),(w*.623,length-1.14,zz+.086),
                .066 if period==3600 else .039,'Polished bevel' if period==3600 else 'Nickel',pivot,n=8)
            # Blued sword with one bevel catching the edge of the window.
            face=[(-w,1.95),(-w*.69,length-.99),(0,length),(-w*.47,length-1.3),(-w*.651,1.95)]
            mesh('Sword bevel',[(x,y,zz+.094+(.039 if i>2 else .003))
                 for i,(x,y) in enumerate(face)],[(0,4,3,2,1)],
                 'Steel' if period==3600 else 'Polished bevel',pivot,False)
        # Only the second/minute counters are reduced modulo ten hours.
        dates=[-8,base.CUT-.7,base.CUT-.3,865]
        def reading(f):
            t=base.ut_seconds(f)-(0 if period==43200 else 36000)
            if period==60 and f==int(f):
                # Six escapement impulses per second. A fraction of a
                # frame of lag first, then catch up within the same beat.
                t-=.033*sin((f-1)*pi/2)
            return (0,0,-tau*t/period)
        if period==60:
            dates=sorted(dates+list(range(-7,865)))
        key(pivot,'rotation_euler',[(f,reading(f)) for f in dates],True)
    cyl('Jewel',(0,0,.72),1.23,1.15,'Steel',d,40)
    cyl('Cap',(0,0,1.406),.894,.239,'Brass',d,40)
    cyl('Pinion',(0,0,1.544),.592,.156,'Nickel',d,40,b=.06)
    cyl('Cap seat',(0,0,1.632),.203,.077,'Black',d,20)
    cyl('Winder',(19.97,0,-4.32),2.76,2.58,'Steel',d,56,X,b=.44)
    cyl('Crown bevel',(21.19,0,-4.32),2.35,.287,'Nickel',d,48,X,b=.088)
    for j in range(CROWN_TEETH):
        a=j*tau/CROWN_TEETH
        box('Knob grip',(19.934,2.736*cos(a),-4.32+2.736*sin(a)),(1.89,.282,.286),
            'Satin',d,0,(a,0,0))
    for s in (-1,1):
        for j in (-1,1):
            # Curve the four shoulders as they turn over the arm.
            rows=[(11.74,10.99,2.17,-1.91,-7.65),(14.31,10.81,1.92,-2.01,-7.88),
                  (16.69,10.46,1.55,-2.33,-8.08),(19.95,10.32,1.39,-3.03,-8.35),
                  (21.23,10.34,1.325,-3.48,-8.56),(21.85,10.35,1.129,-3.93,-8.28),
                  (22.02,10.35,.933,-4.45,-7.79)]
            pts=[]
            for y,c,r,z1,z0 in rows:
                section=[(-r+.29,z0),(r-.29,z0),(r,z0+.412),(r,z1-.71),(r-.19,z1-.24),
                         (r-.441,z1-.045),(-r+.354,z1),(-r+.18,z1-.09),(-r,z1-.31),(-r,z0+.51)]
                pts.extend((j*(c+x),s*y,z) for x,z in section)
            mesh('Lug',pts,strips(10,len(rows),reverse=(j*s>0)),'Steel',d)
            if (j,s)!=(-1,1):
                for n in (0,1):
                    # Bright scored edge on a darker, broader scratch.
                    y=18.394+j*s*.617+n*.381
                    x=j*10.18+n*.221
                    line=[(x+.47*k,s*(y+k*.289),-2.325-.206*(y+k*.289-16.69))
                          for k in (-1.42,-.67,.24,.98,1.42)]
                    ob=path('Lug scuff',line,.047 if n==0 else .023,'Scored steel',d,detail=0)
                    for k,v in enumerate(ob.data.splines[0].points): v.radius=(.09,.86,1.,.76,.06)[k]
            cyl('Retainer',(j*11.74,s*19.9,-5.75),.75,.24,'Oxide',d,28,X)
            cyl('Pin end',(j*11.78,s*19.9,-5.75),.473,.23,'Steel',d,20,X)
        cyl('Spring',(0,s*19.9,-5.75),.88,23.61,'Nickel',d,24,X)
    original=d.rotation_euler.to_matrix()
    final=ROLL@original
    key(d,'location',[(f,mm(mix(WATCH,W+ROLL@(WATCH-W)+SHIFT,t))) for f,t in BRACE])
    key(d,'rotation_euler',[(f,original.lerp(final,t).to_euler()) for f,t in BRACE])
    crystal(d)
    strap(d)

def crystal(d):
    # Cast acrylic with polished shoulders and a fine pair of cuff scuffs.
    # Full refraction for the camera. Keep shadow rays free of specular caustics.
    m=Texture('Crystal')
    m.tree.nodes.remove(m.p)
    glass=m.node('BsdfGlass')
    glass.inputs['Roughness'].default_value=.074
    glass.inputs['IOR'].default_value=1.485
    glass.inputs['Color'].default_value=(.995,.996,.992,1.)
    clear=m.node('BsdfTransparent')
    clear.inputs['Color'].default_value=(.971,.974,.968,1)
    mixsh=m.node('MixShader')
    m.link(m.node('LightPath').outputs['Is Shadow Ray'],mixsh.inputs[0])
    m.link(glass.outputs[0],mixsh.inputs[1])
    m.link(clear.outputs[0],mixsh.inputs[2])
    m.link(mixsh.outputs[0],m.tree.nodes['Material Output'].inputs[0])
    def height(r): return 3.417-.00479*r*r
    samples=(15.82,15.32,15.,14.,13.,12.,11.,10.,9.,8.,7.,6.,4.,2.,.05)
    section=[(r,height(r)-.708) for r in samples[::-1]]
    section+=[(16.,1.357),(16.12,.994),(16.17,.238),(16.31,-.053),
        (16.65,-.084),(16.743,.164),(16.775,.659),(16.712,1.09),(16.575,1.518),
        (16.402,1.844),(16.177,2.073)]
    section+=[(r,height(r)) for r in samples]
    lathe('Acrylic',O,section,'Crystal',d,128)
    for scar,(x,y,direction,length) in enumerate(CRYSTAL_SCARS):
        points=[]
        count=16 if scar<2 else 7
        for i in range(count+1):
            k=i/count-.5
            a=x+k*length*cos(direction)
            b=y+k*length*sin(direction)+.44*k*k
            points.append((a,b,height(math.hypot(a,b))+.008))
        ob=path('Glass hairline',points,.042 if scar<2 else .021+.002*(scar%3),
                'PlexiScuff' if scar!=5 else 'Clouded edge',d,detail=0)
        for j,p in enumerate(ob.data.splines[0].points): p.radius=.123+.875*sin(j*pi/count)
    # A shallow shell-shaped bruise just inside the rolled lip.
    points=[]
    for j in range(15):
        a=tau*j/15
        x,y=13.88+.69*cos(a)+.12*sin(5*a),7.24+.283*sin(a)-.364*cos(a)
        points.append((x,y,height(math.hypot(x,y))+.012))
    points.append((13.79,7.161,height(15.54)+.041))
    mesh('Plexi chip',points,[(i,(i+1)%15,15) for i in range(15)],'Clouded edge',d,False)
    for a0,w,slope in ((2.41,.051,-.32),(2.448,.023,-.53),(4.19,.053,.37),
                       (4.24,.088,-.22),(5.73,.068,.43),(.113,.064,-.51)):
        pts=[]
        for i in range(7):
            t=i/6
            a=a0+w*t
            r=18.11+slope*(t-.37)
            pts.append((r*cos(a),r*sin(a),-.06-.989*(r-17.63)))
        ob=path('Bezel score',pts,.047,'Scored steel',d,detail=0)
        for j,p in enumerate(ob.data.splines[0].points): p.radius=.18+.81*sin(j*pi/6)

def strap(d):
    # Loop at each bar, flesh side, rolled shoulders, edge dressing and raised centre.
    # Two starts in the split leather, narrower on the underside.
    def band(a,across=0,rise=0):
        sign=1 if a>=0 else -1
        f=abs(a)
        x=across
        # Bends from taking it off, more on the buckle side.
        fold=f+.031*sin(.241*x+sign)+.0061*cos(1.12*x)
        rise-=.47*bump((fold-.744)/.0181)+.192*bump((fold-.809)/.022)+.143*bump((fold-.617)/.019)
        rise-=.26*bump((f-1.043+.0045*x)/.023)*(1+.56*sign)
        rise-=.47*bump((f-1.318)/.42)
        if sign<0:
            rise-=.363*bump((fold-.863-.0034*x)/.016)
            rise+=.23*bump((fold-.819-.007*x)/.026)
            rise-=.17*bump((fold-.914+.003*x)/.021)
        y=(31.98+rise)*spow(sin(f),.865)
        z=-31.5+(22.16+rise)*spow(cos(f),.865)
        seam=ease((1.18-f)/.60)
        y+=seam*.76
        z+=seam*5.42
        return V((x,sign*y,z))
    for s in (-1,1):
        cyl('Loop',(0,s*19.89,-5.75),1.76,17.74,'BandGrain',d,40,X,b=.22)
        cyl('Liner',(0,s*20.36,-6.66),1.67,17.24,'Edge',d,36,X,b=.23)
    cross=[(-8.88,.55),(-8.72,.21),(-8.44,.0),(0.,0.),(8.44,.0),(8.72,.21),(8.88,.55),
           (8.9,2.21),(8.76,2.6),(8.17,2.82),(7.55,2.68),(7.1,2.57),(6.65,2.7),(6.,2.91),
           (4.86,3.34),(0.,3.64),(-4.86,3.34),(-6.,2.91),(-6.65,2.7),(-7.1,2.57),(-7.55,2.68),
           (-8.17,2.82),(-8.76,2.6),(-8.9,2.21)]
    pts=[]
    rows=STRAP_ROWS
    angles=[]
    for j in range(rows):
        t=j/(rows-1)
        theta=mix(.556,tau-.556,.206*t+.794*(.5-.5*cos(t*pi)))
        angles.append(theta if theta<pi else theta-tau)
    # A punched hole at the bend needs enough surrounding leather for the
    # turned lip, including its stretched side. Redistribute the local rows.
    bores=[min(range(rows),key=lambda j:abs(angles[j]-a)) for a in STRAP_HOLES]
    for ii,j in enumerate(bores):
        for k in range(-5,6):
            angles[j+k]+=(.044 if ii==0 else .025)*math.copysign(min(abs(k),6-abs(k))/3,k)
    for a in angles:
        for x,z in cross:
            p=band(a,x*(1-.103*ease((abs(a)-1)/1.2)),z)
            p.x+=.09*cos(8*a+.3*x)*sin(14*a)
            pts.append(p)
    # Bore two worn-through, slightly oval holes. Corresponding loops are
    # cut in both the padded surface and the lining of the leather.
    nc=len(cross)
    faces,paint=[],[]
    for f in strips(nc,rows,reverse=True):
        j=min(f)//nc
        k=f[-1]%nc
        if k in (2,3,14,15) and any(ii-3<=j<ii+3 for ii in bores):continue
        faces.append(f)
        paint.append(1 if k<7 or k==23 else 0)
    for index,j in enumerate(bores):
        # From the lining up through the bore and over the rolled edge.
        def square(center,d):
            return ([nc*(j-3)+center-d,nc*(j-3)+center]+
             [nc*(j+i)+center+d for i in range(-3,4)]+
             [nc*(j+3)+center]+
             [nc*(j-i)+center-d for i in range(-3,3)])
        prev=square(3,-1)
        def join(row,material):
            nonlocal prev
            for i,a in enumerate(prev):
                faces.append((prev[i-1],a,row[i],row[i-1]))
                paint.append(material)
            prev=row
        for z,r,colour in [(0.,1.7,1),(.21,1.28,1),(.73,1.15,2),(2.65,1.16,2),
                     (3.25,1.2,2),(3.59,1.37,1),(3.72,1.54,1),(3.58,2.08,0)]:
            start=len(pts)
            for h in range(16):
                phi=math.atan2(((-3,-3,-3,-2,-1,0,1,2,3,3,3,2,1,0,-1,-2)[h]),
                         (4,0,-4,-4,-4,-4,-4,-4,-4,0,4,4,4,4,4,4)[h])
                radius=r*(1.+.028*sin(6.23*phi+index)+.036*cos(3*phi-index))
                x=radius*cos(phi)+.043*sin(2.11*z+index)
                t=angles[j]+radius*sin(phi)*(1.309-.12*index)/26.+.0017*x
                pts.append(band(t,x,z+.049*cos(4*phi+index)))
            join(list(range(start,start+16)),colour)
        join(square(15,1),0)
    used=sorted(set(j for f in faces for j in f))
    idx={j:k for k,j in enumerate(used)}
    bandob=mesh('Padded calf',[pts[j] for j in used],[tuple(idx[j] for j in f) for f in faces],'BandGrain',d)
    wear=bandob.data.attributes.new('HAND_Calf edge',type='FLOAT',domain='POINT')
    fade=[]
    for i in used:
        if i>=rows*nc:
            val=.77+.214*sin(1.612*i)
        else:
            x=pts[i].x
            a=angles[i//nc]
            fold=abs(a)+.031*sin(.241*x+(-1 if a<0 else 1))+.0061*cos(1.12*x)
            val=.626*bump((fold-.753)/.028)+.651*bump((fold-.851-.0034*x)/.021)
            val*=.72+.31*cos(.673*x)
        fade.append(val)
    wear.data.foreach_set('value',np.array(fade,dtype='f'))
    bandob.data.materials.append(mats['Edge'])
    bandob.data.materials.append(mats['Hole'])
    bandob.data.polygons.foreach_set('material_index',np.asarray(paint,np.int32))
    # Saddle stitching. Make pairs of short independent spans into one thread mesh.
    v=[];faces=[]
    for s in (-1,1):
        for side in (-1,1):
            for k in range(STITCHES_PER_RUN):
                a=.657+.085*k+.002*rng.uniform(-1,1)
                jx=7.06+rng.uniform(-.114,.114)
                start=len(v)
                for j in range(5):
                    t=j/4
                    theta=s*(a+.079*t)
                    x=(jx+.126*t)*side*(1-.103*ease((abs(theta)-1)/1.2))
                    for l in range(5):
                        w=tau*l/5
                        v.append(band(theta,x+.157*cos(w),2.462+.378*sin(pi*t)**.6+.152*sin(w)))
                faces.extend([tuple(start+i for i in f) for f in strips(5,5,cap=False,reverse=(s<0))])
    thread=mesh('Saddle thread',v,faces,'Thread',d)
    thread.data.materials.append(mats['Worn stitch'])
    for f in thread.data.polygons: f.material_index=int(f.index//20 in (1,2,8,25,39,47,61,62))
    for i in range(3):
        a=-.767-.0051*i
        pts=[band(a-t*.067,-7.07-.727*sin(pi*t+i*.52),2.62+.46*sin(pi*t)+i*.046)
              for t in (0.,.18,.41,.61,.86,1.)]
        path('Loose end',pts,.051-i*.006,'Linen',d,detail=0)
    # Free end threaded through the loop, curved over the doubled band.
    pts=[]
    rows=27
    for j in range(rows):
        t=j/(rows-1)
        a=-3.134+.926*t
        for x,z in cross:
            lift=3.194+z*.627+sin(3*pi*t)*.168
            arc=.088*math.sqrt(max(0,1-(x/9.)**2))*t**4
            pts.append(band(a+arc,x*.817,lift))
    ob=mesh('Leather tail',pts,strips(len(cross),rows,reverse=True),'BandGrain',d)
    ob.data.materials.append(mats['Edge'])
    ob.data.polygons[-1].material_index=1
    # Keeper and slim steel buckle disappear behind the ulna.
    for j in (-1,1):
        box('Buckle cheek',(j*8.47,0,-56.17),(1.33,15.,2.52),'Nickel',d,.52)
        cyl('Frame',(0,j*7.11,-56.19),1.29,18.1,'Steel',d,24,X,b=.54)
    rod('Tongue',(.24,7.09,-56.61),(.51,-7.62,-57.71),.8,'Steel',d)
    box('Keeper',(0,-15.17,-54.58),(17.8,5.32,3.09),'BandGrain',d,.8,(.34,0,0))

# In digit order, forefinger to small finger, then thumb. On the last digit the
# first row lies under the basal joint. All others start at the metacarpal heads.
RAYS=[
 [(-44,-45,21),(-9.3,-38.7,7.9),(12.8,-29.1,-9.7),(20.87,-14.5,-26.9),(20.32,-3.94,-29.4)],
 [(-48,-51,-.4),(-15,-43,-25),(-3,-24,-37),(-5,-9,-36),(-6,-3,-34)],
 [(-61,-54,-17),(-35,-40,-43),(-27,-18,-44),(-25,-6,-34),(-26,-2,-27)],
 [(-77,-55,-30),(-60,-38,-50),(-52,-22,-46),(-53,-14,-35),(-55,-12,-30)],
 [(-94,-66,49),(-55,-38,51.1),(-25,-18,46),(-6,-9,35.7),(3,-5,30)]]
SIZES=[(10.68,10.36),(10.85,10.65),(10.15,9.72),(8.65,8.34),(13.24,12.53)]
N_TIP=[(.612,-.810,-.033),(.699,-.296,-.65),(.86,.14,-.45),(.9,.13,-.3),(.23,-.8,.73)]
MT=unit((.789,.425,-.56))
MB=unit((.41,-.84,-.003)).cross(MT).normalized()
MN=MT.cross(MB)
QS=10*NQ
NP=3*NQ

def palm_edge(j):
    """Register the four sockets, including their three shared webs."""
    s=(j/NQ-1)%10
    knots=[V(RAYS[i][0]) for i in range(3,-1,-1)]
    def edge(h,sign):
        g=h+.5
        k=min(3.0,max(0.,g-1))
        cen=spline(knots,k)
        if h<.5: cen=knots[0]+MB*(h-.5)*17.9
        if h>3.5: cen=knots[3]+MB*(h-3.5)*20.8
        e=sin(pi*h)**2
        return cen+MN*(sign*((10.1 if sign>0 else 11.2)+e*1.83-.67*(k-1.72)**2))+MT*(.32*e)
    if s<=4: return edge(s,1)
    if s<5: return mix(edge(4,1),edge(4,-1),s-4)+MB*2.8*sin(pi*(s-4))
    if s<=9: return edge(9-s,-1)
    return mix(edge(0,-1),edge(0,1),s-9)-MB*2.7*sin(pi*(s-9))

def wrist(a,h=0):
    # U along arm, N outward from the flat of the radius.
    s=spow(sin(a),.865)
    c=spow(cos(a),.865)
    w=-h
    back=22.8+w*.068-1.34*bump(w/10)+.38*sin(3*a-.7)
    wid=32.+w*.068-.821*bump((w/11)**2)
    back+=.84*cos(6*a+.39)*bump((w-50)/39)*max(c,0)
    back+=1.34*bump((a-.552)/.48)*bump((w-33)/24)
    # Two shelves of flesh squeezed up at the edges of the cocked strap.
    lip=w-1.86*sin(a)+.49*cos(4*a+.5)
    back+=1.24*bump((lip-11.8)/3.46)-.46*bump((lip-9.11)/1.19)
    back-=.46*bump((w-15.56+.91*sin(6*a))/1.19)
    wid+=.766*bump((lip-11.16)/3.7)-.66*bump((lip-7.72)/2.61)
    wid+=.76*bump((w-13.61)/3.82)
    return W+U*h+N*(back*c-.00016*w*w)+B*(wid*s-.000087*w*w)+V((0,0,-.00018*w*w))

def hand_back(j,t):
    a=(j/NQ-3)*tau/10
    p=wrist(a)
    q=palm_edge(j)
    d=q-p
    u=t*t*(3-2*t)
    v=t*t*(t-1)
    c=p+u*d+U*(110*t*(t-1)**2)+MT*(d.length*v)
    kn=0
    # Raised extensor fan and dips between the tendons.
    if 0<j<6*NQ:
        h=j/NQ
        for i in range(N_FINGERS):
            arc=.49*(1-t)**1.36
            x=h-1.5-i-(1.5-i)*arc+(.068*sin(6*t+i)-.044*sin(i+2.7*t))*sin(pi*t)
            kn+=bump(x/.438)*bump((t-.923)/.131)
            height=(.58,.97,1.16,.61)[i]*(1+.46*sin(5.8*t+1.99*i))
            c+=mix(N,MN,t)*(height*bump(x/.117)*sin(pi*t)**.7+.32*bump(x/.33)*t+
                     (1.51+.52*sin(i*.92))*bump(x/.303)*bump((t-.958+.017*sin(i))/.112))
            c-=mix(N,MN,t)*(.297*bump((x-.454)/.23)*sin(pi*t))
            if i<3: c-=mix(N,MN,t)*(.65*bump((x-.49)/.161)*bump((t-.871)/.111))
        # Fleshy roll on the other side of the strap, fading at the styloid.
        c+=N*max(0,cos(a))*(1.067*bump((t-.112+.019*sin(a))/.047)-.566*bump((t-.08)/.019))
    c+=N*(max(0,cos(a))*sin(pi*t)*1.65)
    c+=B*(sin(a)*sin(pi*t)*2.6)
    c-=N*(max(0,-cos(a))**2*sin(pi*t)*3.9)
    # Radial edge rolls through the web before it rises over the index knuckle
    if 3.4<j/NQ<7.6:
        belt=bump(((j/NQ-5.26)/1.08)**2)
        c+=V((-3.6,5.3,-13.6))*belt*bump((t-.725)/.177)
    return c,kn

# Shaders use rest positions in mm, so even fine pores stick to moving skin.

def attribute(me,name,data,typ='FLOAT_COLOR'):
    vals=np.asarray(data,dtype=np.float32)
    if typ=='FLOAT_COLOR' and vals.shape[1]==3: vals=np.c_[vals,np.ones(len(vals),dtype=np.float32)]
    a=me.attributes.new('HAND_'+name,type=typ,domain='POINT')
    a.data.foreach_set('color' if typ=='FLOAT_COLOR' else 'vector',vals.ravel())

class Texture:
    def __init__(self,name):
        self.tree=mats[name].node_tree
        self.p=self.tree.nodes['Principled BSDF']
        self.col=self.p.inputs['Base Color'].default_value[:]
        self.link=self.tree.links.new
    def node(self,kind): return self.tree.nodes.new('ShaderNode'+kind)
    def put(self,sock,val):
        if hasattr(val,'is_output'): self.link(val,sock)
        else: sock.default_value=val
    def set(self,**values):
        for name,val in values.items(): self.put(self.p.inputs[name.replace('_',' ')],val)
    def attr(self,name,slot=0):
        a=self.node('Attribute')
        a.attribute_name='HAND_'+name
        return a.outputs[slot]
    def vm(self,op,u,v):
        n=self.node('VectorMath')
        n.operation=op
        self.put(n.inputs[0],u);self.put(n.inputs[1],v)
        return n.outputs[0]
    def noise(self,xyz,scale,detail=2.,dist=0.,colour=False):
        n=self.node('TexNoise')
        self.put(n.inputs[0],xyz)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Distortion'].default_value=dist
        n.inputs['Roughness'].default_value=.57
        return n.outputs[int(colour)]
    def calc(self,op,a,b,sat=False):
        n=self.node('Math');n.operation=op;n.use_clamp=sat
        self.put(n.inputs[0],a);self.put(n.inputs[1],b)
        return n.outputs[0]
    def mul(self,a,b): return self.calc('MULTIPLY',a,b)
    def add(self,a,b): return self.calc('ADD',a,b)
    def remap(self,x,a,b): return self.add(a,self.mul(x,b-a))
    def tint(self,fac,u,v,mode='MIX'):
        n=self.node('MixRGB');n.blend_type=mode
        for i,x in enumerate((fac,u,v)):self.put(n.inputs[i],x)
        return n.outputs[0]
    def bump(self,height,distance,strength,normal=None):
        n=self.node('Bump')
        self.put(n.inputs['Height'],height)
        self.put(n.inputs['Distance'],distance*.001)
        self.put(n.inputs['Strength'],strength)
        if normal:self.link(normal,n.inputs['Normal'])
        return n.outputs[0]

def perfusion(m,c,nail=False):
    """Brief blanching of the loaded thumb, fading after the pull.

    Use albedo only. The lamp pass belongs to LIFE and should be free to move.
    """
    n=m.node('Value')
    n.label='Pad pressure'
    socket=n.outputs[0]
    for f,v in CAPILLARY:
        socket.default_value=v
        socket.keyframe_insert(data_path='default_value',frame=f)
    base.sequence(m.tree)
    m.tree.animation_data.action.name='HAND_'+('Lunula' if nail else 'Grip')+'_tension'
    pressure=m.mul(socket,m.attr('Pressure',2))
    return m.tint(pressure,c,(1.093,1.382,1.425,1) if nail else (1.075,1.251,1.22,1),'MULTIPLY')

def skin_shader():
    m=Texture('Skin')
    pos=m.attr('Dermis',1)
    colour=m.attr('Flush')
    tone=m.noise(pos,.085,4.,.23)
    pool=m.noise(pos,.27,3.1,.36)
    fine=m.noise(pos,2.2,2,.12)
    # A few parallel striae bound small irregular islands of skin.
    # The sparser, longer lines over the extensor hood follow the joints.
    wrinkle=m.attr('Flexion',1)
    sep=m.node('SeparateXYZ')
    m.link(wrinkle,sep.inputs[0])
    orient=m.vm('MULTIPLY',wrinkle,(1.48,.156,0.))
    orient=m.vm('ADD',orient,m.vm('MULTIPLY',m.noise(pos,.26,2.,.2,True),(.67,.16,0.)))
    grooves=m.noise(orient,1.05,1.21,.194)
    grooves=m.mul(sep.outputs[2],m.calc('ADD',m.mul(grooves,-7.34),3.46,True))
    # Follicles are soft on the face towards the palm. Keep the fine pores
    # over dry patches, break them up in the oil around the loaded joints.
    warp=m.vm('ADD',pos,m.vm('MULTIPLY',m.noise(pos,1.11,2.,0.,True),(.48,.48,.48)))
    net=m.node('TexVoronoi')
    net.feature='DISTANCE_TO_EDGE'
    m.put(net.inputs[0],warp)
    net.inputs['Scale'].default_value=.957
    striae=net.outputs[0]
    pore=m.noise(pos,3.81,1.34)
    flecks=m.noise(pos,1.64,1.82,.51)
    follicle=m.calc('ADD',m.mul(flecks,7.34),-4.573,True)
    lines=m.calc('ADD',m.mul(striae,-9.36),.701,True)
    sun=m.noise(pos,.72,3.)
    marks=m.calc('MULTIPLY',m.calc('SUBTRACT',sun,.623),5.26,True)
    # Light shifts from warm pink to sallow, with isolated darker freckles
    c=m.tint(tone,(.82,.60,.586,1),(1.16,1.326,1.379,1))
    c=m.tint(1.,colour,c,'MULTIPLY')
    c=m.tint(1.,c,m.remap(pool,.74,1.26),'MULTIPLY')
    c=m.tint(marks,c,(.543,.402,.356,1),'MULTIPLY')
    c=m.tint(1.,c,m.remap(fine,.81,1.2),'MULTIPLY')
    c=m.tint(lines,c,(.882,.838,.811,1),'MULTIPLY')
    # Interrupted by smoother, pale islands, especially on the
    # sides and tips, where the ducts are much less prominent.
    follicle=m.mul(follicle,m.calc('ADD',m.mul(pool,1.68),-.271,True))
    c=m.tint(follicle,c,(.627,.541,.418,1),'MULTIPLY')
    c=m.tint(grooves,c,(.701,.629,.559,1),'MULTIPLY')
    # Old thin pale crescent in the web and a tiny nick on the radial side.
    wear=m.attr('Old cut',1)
    sep=m.node('SeparateXYZ')
    m.link(wear,sep.inputs[0])
    ridge=m.add(sep.outputs[0],m.remap(sun,-.327,.33))
    ridge=m.mul(m.calc('ADD',m.mul(m.calc('ABSOLUTE',ridge,0.),-1.61),1.03,True),sep.outputs[1])
    c=m.tint(ridge,c,(1.127,1.394,1.29,1),'MULTIPLY')
    depth=m.add(m.mul(lines,.143),m.add(m.mul(follicle,.322),m.mul(grooves,.621)))
    h=m.add(m.mul(striae,.33),m.add(m.mul(fine,.67),m.mul(pore,.48)))
    h=m.calc('SUBTRACT',m.add(h,m.mul(ridge,.72)),depth)
    n=m.bump(sun,.123,.673)
    n=m.bump(h,.115,.731,n)
    rough=m.add(m.remap(pool,.277,.556),m.mul(fine,.182))
    m.set(Base_Color=perfusion(m,c),Specular_IOR_Level=.327,Roughness=rough,
          IOR=1.429,Normal=n,Subsurface_Weight=.197,Subsurface_Radius=(1.,.45,.21),Subsurface_Scale=.00141)
    m=Texture('Nail')
    pos=m.attr('Dermis',1)
    speck=m.noise(pos,6.,1)
    # Fine longitudinal grooves wrap around each plate. Old transverse scuffs
    # and the thin opaque portion of the edge break this highlight.
    uv=m.attr('Nail bed',1)
    uv=m.vm('MULTIPLY',uv,(19.2,2.45,1.))
    ridges=m.noise(uv,1.22,1.72,.32)
    rough=m.noise(pos,.68,2.3)
    c=m.tint(1.,m.attr('Flush'),m.remap(speck,.89,1.12),'MULTIPLY')
    c=m.tint(1.,c,m.remap(rough,.921,1.08),'MULTIPLY')
    c=m.tint(1.,c,m.remap(ridges,.831,1.173),'MULTIPLY')
    m.set(Base_Color=perfusion(m,c,True),Specular_IOR_Level=.371,
          Roughness=m.add(m.remap(rough,.128,.294),m.mul(ridges,.137)),
          Normal=m.bump(ridges,.064,.632,m.bump(speck,.029,.51)),
          Subsurface_Weight=.215,Subsurface_Scale=.00072)

# Uniformly fine sampling at the two hinges, coarser on the shafts.
STEPS = np.interp(np.linspace(0,1,DIGIT_ROWS+1),[0,.072,.154,.394,.48,.702,.816,.943,1],
                  [0,.455,.803,1.17,1.751,2.24,2.73,3.49,4]).tolist()[1:]
HUE = np.array(shared._linear('#CE9173')[:3])

def colour_maps(ob,points,colour):
    attribute(ob.data,'Flush',colour)
    attribute(ob.data,'Dermis',points,'FLOAT_VECTOR')
    # The loaded pad and nail bed blanch. The middle and distal joints take
    # a smaller fraction of the pressure. Masks travel in the rest mesh.
    x,y,z=np.asarray(points).T
    def patch(u,v,w,a,b,d):
        return np.exp(-(((x-u)/a)**2+((y-v)/b)**2+((z-w)/d)**2))
    mask=patch(-1.,-11.,36.,11.,20.,12.)
    mask+=.36*patch(-24.,-21.,47.,8.,15.,15.)
    mask+=.61*patch(18.,-16.,-27.,11.,16.,13.)
    mask+=.47*patch(-10.,-45.,7.,12.,13.,12.)
    mask+=.42*patch(-45.,-49.,25.,17.,15.,13.)
    mask+=.36*patch(-51.,-54.,2.,14.,17.,11.)
    if ob.name.endswith(' nail'):
        # Under the central part of the nail, keeping the free edge and
        # half-moon a consistent colour.
        u=np.tile(np.linspace(-1,1,NAIL_U),NAIL_V)
        v=np.repeat(np.linspace(0,1,NAIL_V),NAIL_U)
        mask*=np.tile(np.exp(-((u+.109)/.736)**4-((v-.598-.052*u)/.274)**4),2)
    a=ob.data.attributes.new('HAND_Pressure',type='FLOAT',domain='POINT')
    a.data.foreach_set('value',np.asarray(mask,dtype='f'))

def nailshape(i,u):
    first=2.414+.245*u*u+.019*sin(4.2*u+i)+.022*u*sin(i+3)
    last=3.343-.183*u*u+.032*u*cos(i)+.012*sin(7*u+i)
    if i==THUMB:
        last-=.071*bump((u+.406)/.087)+.021*bump((u+.504)/.161)
        last+=.035*bump((u-.273)/.216)
    if i==0:
        # Trim where the plate leaves the bed. The exposed finger pad rolls
        # onto the rim under it. One side grows out just a little further.
        last-=.348-.068*u*u+.041*u+.047*bump((u+.65)/.095)
    return first,last

def folds(i,s,h,v):
    # Side creases run out at different angles and die out over the shaft.
    offset=dark=0.
    if v>.015 and (.755<s<1.246 or 1.697<s<2.37):
        one=s<1.3
        x=(s-(1 if one else 2))*(34 if one else 22)
        for l,y in enumerate((-5.44,-3.23,-1.57,-.79,.92,2.51,3.75,4.43,5.83)):
            ph=1.23*l+4.01*i+(0 if one else 2.9)
            center=y+.27*sin(ph)+.216*cos(7*h+ph)+h*(1.69*sin(ph*.56)-.48)+1.77*h*h
            amp=(.207+.17*sin(ph)**2)*bump(y/4.7)*bump((h+.384*sin(ph*1.05))/(.554+.085*sin(ph)))
            center+=.413*sin(4.79*h+ph*.68)+.118*cos(19*h+ph)
            amp*=.794+.166*sin(10.3*h+ph)+.108*cos(31*h+.68*ph)
            if i==THUMB and one:
                # The dorsal skin fans towards the saddle. Let a few
                # lines finish before the dark, compressed side of the joint.
                amp*=.477+.365*bump(h/.545)
                amp*=1.-.437*bump((h-.27*sin(ph))/.188)*sin(ph+.31)**2
                center+=.18*sin(ph-4*h)
            d=(x-center)/(.22+.186*cos(ph*.7)**2)
            offset+=amp*(-bump(d)+.449*bump((d-1.37)*.72))
            dark+=amp*.987*bump(d*.827)
            # Fork and peter out at the side of the rounded hinge.
            side=.53 if l%2 else -.51
            fine=(x-center-3.87*(h-side*.57))/.273
            offset-=.114*bump(fine)*bump((h-side)/.265)
            dark+=.124*bump(fine)*bump((h-side)/.235)
        offset+=.064*sin(19*h+i+sin(x))*bump(x/4.7)
        if i==THUMB and one:
            dark*=.924-.145*bump((h+.569)/.29)
        dark+=.125*bump((x+2.84*h-1.49*sin(5*h-.33*i))/.326)*bump((h-.42)/.36)
    if v<0:
        for j in (1,2):
            q=(s-j)*22+1.03*h*h
            offset+=.54*bump(q/.58)*bump(h/.7)
            dark+=.24*bump(q/.68)*bump(h/.7)
    return offset,dark

@lru_cache(4096)
def digit_basis(i,s):
    knots=[V(p) for p in RAYS[i]]
    ctr=spline(knots,s)
    tangent=unit(spline(knots,min(s+.222,4))-spline(knots,max(s-.222,0)))
    if i<THUMB: tangent=unit(mix(MT,tangent,ease(s*1.9)))
    n0=MN if i<THUMB else unit((.24,-.73,.76))
    n1=unit(N_TIP[i])
    n=unit(mix(n0,n1,ease((s-.25)/2.45)))
    b=unit(n.cross(tangent))
    n=tangent.cross(b)
    return ctr,n,b

def digit(i,s,a,nail=False):
    p,n,b=digit_basis(i,s)
    r,w=SIZES[i]
    # Gradual taper into each shaft and bony swelling on either side of the hinge.
    q=[1.13, .881, .971, .805, .837, .773, .788, .625, .069]
    if i==THUMB: q=[1.13,1.14,1.038,.882,.963,.881,.868,.741,.053]
    width=spline(q,s*2)
    rr=width*r
    ww=width*w
    v,h=cos(a),sin(a)
    k=1-.17*ease(1.5-s)-.08*bump((s-2.86)*1.87)
    j=bump((s-1)*4.9)+.93*bump((s-2)*6.2)
    depth=rr*spow(v,k)
    along=ww*spow(h,k)
    # Finger pulp is deep and a little square in section near the nail.
    depth-=r*.17*bump((s-2.99)*1.92)*max(0,-v)
    # Flexion puts the compact shafts in relief on either side of the bone.
    depth+=1.55*j*max(0,v)
    depth+=.412*sin(i+a*3.14)*j*max(0,v)
    depth+=.47*bump((s-.54)/.41)*bump((h-.142*sin(4*s))/ .241)*max(0,v)
    depth-=.397*bump((s-1.34)/.177)*bump((h-.228)/.46)*max(0,v)
    along+=.28*j*sin(6*s+i)
    # Asymmetrical heads of the phalanges and a shallow dip in the
    # extensor hood. Soft tissue broadens asymmetrically on the palm side.
    depth+=.212*sin(4*a+i+sin(4.77*s))*cos(7*s+i)*v
    shaft=bump((s-.704)/.366)+.82*bump((s-1.55)/.34)
    depth-=.61*shaft*bump((h+.35)/.256)*max(0.,v)
    depth+=.84*j*bump((abs(h+.085)-.39)/.252)*max(0.,v)
    along+=.6*j*h*sin(s*1.76+i*.46)+.43*shaft*sin(4*s+.81*i)
    if i==THUMB:
        along+=.813*bump((s-1.105)/.423)*min(0,h)
        depth-=1.24*bump((s-2.68)/.464)*max(0,-v)
    if i==1:
        # Round the turn under the drum and pick out the last knuckle
        # on the little stretch of skin that stays outside the rim.
        depth-=.823*bump((s-2.073)/.314)*max(.0,v)
        along+=.436*bump((s-2.19)/.476)*h
    if i==0:
        depth+=.84*bump((s-.819)/.364)*max(0,v)
        along+=.91*bump((s-.742)/.423)*max(0,h)
    offset,dark=folds(i,s,h,v)
    depth+=offset
    relief=0.
    if v>0 and s>2.16 and not nail:
        u=math.atan2(h,v)/.807
        av=abs(u)
        f,l=nailshape(i,u)
        # The proximal nail fold runs into a low raised rim on each side.
        cut=bump((s-f+.041)/.036)*bump((av/1.03)**4)
        rim=bump((av-1.037)/.084)*bump(((s-2.958)/.52)**2)
        relief=.28*cut+.319*rim
        dark+=.279*(cut+rim)
    depth+=relief
    c=p+n*depth+b*along
    if i==0 and v<0:
        # Pulp on the underside shears before it bears on the cylindrical
        # rim. Avoid rolling one strip of pad over another past the hinge.
        c.y+=.476*(p.y-c.y)*ease((s-2.35)/.696)*ease(-v/.44)
    # Flatten pad against the drum and the near rim.
    r0=math.hypot(c.x,c.z)
    if r0<R-.36 and -17.82<c.y<22:
        if r0>(R-.5)-(c.y+17.8):
            c.x*=(R-.36)/r0
            c.z*=(R-.36)/r0
        else: c.y=-17.8
    redness=(1.10*bump((s-1)/.208)+.911*bump((s-2)/.219)+.837*bump((s-3.09)/.74))
    redness*=1-.28*bump((h+.29)/.28)*max(0.,v)
    # Pale tension across a loaded knuckle, warm pads and cuticles around it.
    light=.245*j*max(0,v)**4+.51*bump((r0-28.3)/2.49)*bump(c.y/19)
    light+=.038*sin(4*a+i+sin(s*4.3))
    return c, (redness,dark,light,0.)

def flesh_motion(ob,points):
    ob.shape_key_add(name='Rest')
    keys=ob.data.shape_keys
    keys.name='HAND_'+ob.name[5:]+'_motion'
    xyz=np.asarray(points)
    x,y,z=xyz.T
    def ss(t):
        t=np.clip(t,0.,1.)
        return t*t*(3.-2.*t)
    def bell(t): return np.exp(-np.square(t))
    def cue(name,delta,table):
        k=ob.shape_key_add(name=name)
        k.data.foreach_set('co',np.asarray((xyz+delta)*.001,dtype='f').ravel())
        k.slider_min=-1.
        k.slider_max=1.2
        for f,t in table:
            k.value=t
            k.keyframe_insert(data_path='value',frame=f)
    turn=np.asarray(M.Rotation(TURN,3,'Y'))
    frac=ss((x+116+.18*y)/91)
    cue('Roll',(xyz@turn.T-xyz)*frac[:,None],EASE)
    forearm=(xyz-np.array(W))@np.asarray(U)
    # One rigid transform over the watch and its leather, blended out by the MCPs.
    brace=ss((92-forearm)/64)*ss((forearm+148)/105)
    drift=(xyz-np.array(W))@(np.asarray(ROLL)-np.eye(3)).T+np.array(SHIFT)
    cue('Brace',drift*brace[:,None],BRACE)
    # Ease the pads and cuticles together. The skin shears back from
    # the fixed line of contact. Distances are millimetres in the rest pose.
    radius=np.hypot(x,z)
    pad=bell((x+6.2)/14.)*bell((y+10)/14.4)*ss((z-23)/10)
    free=ss((radius-28.4)/6.8)
    fat=bell((radius-31.24)/3.47)*ss((z-24)/5.)*ss((x+21)/12.)
    finger=bell((x-15)/14.)*bell((y+25)/12.)*bell((z+18)/16.)*ss((-y-17.)/9.)
    bulge=(pad*free)[:,None]*[.811,-.21,-1.034]+finger[:,None]*[-.438,.753,-.335]
    bulge[:,1]+=fat*np.tanh((y+7.)/4.)*.646
    if np.max(abs(bulge))>.022:
        cue('Yield',bulge,[(f+1,v) for f,v in LOAD])
    # Knuckle quiver remains local, never displacing the rim or moving
    # the centre of the nail independently of its bed.
    flex=ss((-x-14.)/8.)*bell((x+35.)/42.)*ss((y+94.)/46.)
    shift=flex[:,None]*[.19,-.247,-.263]
    if np.max(abs(shift))>.024:cue('Resistance',shift,QUIVER)
    ring=ss((-z-18.)/19.)*ss((-x-14.)/13.)*ss((y+62.)/42.)
    curl=ring[:,None]*(np.stack([-.667+(.019*(z+32.)),.704*np.tanh((-y-10.)/7.),
                        2.453+.052*(y+17.)],axis=1))
    if np.max(abs(curl))>.028: cue('Gather',curl,CURL)
    if ob.name in ('HAND_Operator','HAND_Forearm down'):
        # Proximal flex in the thumb and index, then a small opposing curl of
        # the two free digits. The loaded pads and nail beds stay on the drum.
        thumb=bell((x+38)/22)*ss((z-25)/14)*ss((-x-16)/11)
        index=bell((x+32)/27)*bell((z-13)/19)*ss((-y-32)/11)
        tendon=bell((x+70)/23)*ss((z+26)/49)*ss((-y-44)/13)
        little=bell((x+60)/17)*bell((z+44)/16)*ss((-y-21)/20)
        delta=(thumb[:,None]*[1.58,-1.41,-1.87]+index[:,None]*[.36,.52,-.972]+
               tendon[:,None]*[.07,-1.05,.22]+little[:,None]*[.84,1.041,-.57])
        cue('Press',delta,LOAD)
        sleeve=ss((-forearm-24)/106)
        cue('Lean',sleeve[:,None]*[6.2,7.3,-1.1],[(f,.71*(t-1)) for f,t in LEAN])
    base.sequence(keys)

def plate_sample(i,u,v):
    a=.80*u*(.986+.035*sin(pi*v)-.096*abs(2*v-1)**4)
    s=mix(*nailshape(i,a/.807),v)
    p,n,b=digit_basis(i,s)
    q,_=digit(i,s,a,True)
    return q,n,b,a

def cuticle(i):
    # A thin eponychial lip over the crescent and a roll of skin along each
    # lateral edge. Join the two in plate coordinates with a rounded turn.
    n=34 if i in (0,4) else 18
    edge=[]
    for j in range(n,0,-1):
        u=j/n
        edge.append((-1+.105*(1-u)**12,.906*u))
    edge.extend((1.790*j/n-.895,0.) for j in range(n))
    for j in range(n+1):
        u=j/n
        edge.append((1-.105*(1-u)**12,.906*u))
    pts,paint=[],[]
    trim=[(-.364,-.166),(-.277,.093),(-.202,.249),(-.090,.321),
            (.181,.391),(.448,.267),(.717,.109),(.965,.041),(1.439,-.084),(1.861,-.59)]
    for j,(u,v) in enumerate(edge):
        dx,dy=V(edge[min(j+1,len(edge)-1)])-V(edge[max(j-1,0)])
        outward=V((dy/.071,-dx/.101)).normalized()
        full=ease((.862-v)/.332)
        # Dry fold with slight scalloping at the root.
        wear=.071*sin(1.48*j+3*i)+.041*cos(3.773*j+i)+.13*sin(.39*j+1.37*i)
        scar=bump((u+.591)/.089)*bump(v/.22) if i==THUMB else 0.
        for k,(w,rise) in enumerate(trim):
            d=(w+wear*.706-.334*scar)
            q,normal,side,a=plate_sample(i,u+.096*outward.x*d,v+.065*outward.y*d)
            height=(rise+.06+(wear*.308+.06*cos(j*.57))*bump((k-3.25)/2.52))*(1-.119*abs(u)**3)
            height*=1-.823*scar
            height+=.102*bump((k-3.211)/1.81)*bump((u+.702)/.173)*bump(v/.115)
            pts.append(q+normal*mix(-.352,height,full))
            red=.326+.317*bump((k-4.)/1.944)+.077*cos(j*.58)
            dry=.837*bump((k-2.97)/1.27)*(.716+.428*sin(.279*j))
            paint.append((red,.242*bump((k-1.37)/.974),dry,.0))
    # Edge runs clockwise around the nail, with the profile going outwards.
    ob=mesh(DIGITS[i]+' fold',pts,
            strips(len(trim),len(edge),False,False,True),'Skin')
    colour_maps(ob,pts,pigmentation(paint))
    flesh_motion(ob,pts)

def nail(i):
    pts,col,under,uv=[],[],[],[]
    nx,ny=NAIL_U,NAIL_V
    for l in range(ny):
        v=l/(ny-1)
        for j in range(nx):
            u=2*j/(nx-1)-1
            side=abs(u)
            q,n,b,a=plate_sample(i,u,v)
            uv.append((u,v,0.))
            lift=.273+.249*v-.165*side**4-.101*(1-v)**5+.016*sin(u*31+i)+.014*cos(45*u+i)
            lift-=.124*bump((v-.991)/.032)
            lift+=.158*bump((v-.86)/.298)*bump((u+.142)/.893)
            lift+=.024*sin(23*u+.88*v+i)*bump((u+.23)/.57)
            pts.append(q+n*lift)
            under.append(q-.346*n-.217*b*sin(a))
            pink=np.array([.619,.265,.212])
            half=ease((.203+.018*cos(i)-u*u*.253-v+.009*sin(11*u+3*i))/.079)
            line=.887+.026*sin(8*u+i)-.017*side+.009*sin(19*u+i)+.011*cos(41*u+i)
            if i==THUMB:
                line+=.052*bump((u+.44)/.126)-.046*bump((u-.096)/.178)
            if i==0:
                line-=.054*bump((u-.335)/.683)
            edge=ease((v-line)/.039)
            hue=pink+np.array([.098,.174,.172])*half
            hue-=np.array([.031,.065,.055])*bump((v-line+.059)/.082)
            hue*=1-.189*side**3+.031*sin(18*u+i)+.026*cos(5*u+v)
            hue*=1.-.193*bump(v/.053)
            hue+=np.array([.068,.061,.051])*bump((u-.19+.097*v)/.146)*bump((v-.572)/.432)
            lip=np.array([.788,.602,.432])*(1-.171*side+.023*cos(13*u))
            if i==THUMB:
                # Dirt in the nick, a small white mark under the curved part.
                lip*=1-.322*bump((u+.407)/.106)
                lip*=1-.205*bump((v-1.)/.033)
                hue+=np.array([.119,.182,.149])*bump((u+.231)/.099)*bump((v-.581+.123*u)/.048)
                hue+=np.array([.067,.076,.059])*bump((u-.29)/.17)*bump((v-.657)/.037)
            if i==0:
                hue+=np.array([.048,.051,.052])*bump((v-.61)/.29)
                lip*=1.15+.069*sin(4*u+v)
            col.append(mix(hue,lip,edge))
    count=len(pts)
    faces=strips(nx,ny,False,False,True)
    faces+=[tuple(k+count for k in face[::-1]) for face in faces]
    boundary=list(range(nx))+[j*nx+nx-1 for j in range(1,ny)]
    boundary+=[count-2-k for k in range(nx-1)]+[k*nx for k in range(ny-2,0,-1)]
    for j,k in enumerate(boundary):
        l=boundary[j-1]
        faces.append((l,k,k+count,l+count))
    pts+=under
    ob=mesh(DIGITS[i]+' nail',pts,faces,'Nail')
    colour_maps(ob,pts,col+col)
    attribute(ob.data,'Nail bed',uv+uv,'FLOAT_VECTOR')
    flesh_motion(ob,pts)
    cuticle(i)

def pigmentation(mask):
    red,crease,pale,blue=np.asarray(mask).T
    red=np.minimum(red,1.39)
    col=HUE*np.array([1.+red*.107,1.-red*.264,1.-red*.144]).T
    col+=np.array([.17*pale,.211*pale,.172*pale]).T
    col*=np.array([1.-.327*blue,1.-.127*blue,1.+.025*blue]).T
    return col*(1-np.minimum(.61,crease*1.42))[:,None]

def sculpt_knuckles(xyz,colour):
    """Carry the relief of each metacarpal over the socket seam.
    Work in the dorsal plane in mm, after the web has been relaxed.
    """
    paint=np.asarray(colour,dtype=float)
    def bell(t): return np.exp(-t*t)
    for finger,(advance,rise,span) in enumerate(((2.54,1.99,7.25),(.1,2.53,7.72),
                                                (-1.24,1.97,6.59),(.844,1.55,5.73))):
        a,b,c=((xyz-np.asarray(RAYS[finger][0]))@np.asarray(axes(MT,MB,MN))).T
        mask=bell((c-12.78)/6.12)
        a=a-advance-b*.217*np.sin(finger*1.31)+1.11*np.sin(b*.31)
        b=b+.91*np.cos(a*.241+finger)
        head=bell(a/8.32)*bell(b/span)*mask
        rim=bell((a-5.28)/9.4)*bell(b/(span*1.22))*mask
        hood=bell((a-7.27)/5.41)*bell((b-1.6)/3.17)*mask
        height=rise*head-.58*hood
        xyz+=height[:,None]*np.array(MN)
        paint[:,0]+=rim*.964
        paint[:,2]+=.466*head-.131*rim
        paint[:,1]+=rim*(.062*bell((a-6.51+.91*np.sin(.46*b))/1.136)
                             +.047*bell((a-3.16-.63*np.sin(.71*b))/1.107))
    return paint

def extensor(t,h):
    """Low branches either side of the extensor tendons. h in finger widths."""
    vein=0.
    if -1<=t<=.99 and .51<h<5.3:
        for i,(x,high,delta,amp) in enumerate(((2.23,.879,-.248,.841),(3.02,.828,.839,.905),
                                               (4.23,.609,-.071,.62),(1.49,.51,1.54,.623))):
            a=t+.08
            center=x+.054*sin(9.1*a+2.19*i)+delta*t+.078*sin(19*a+i)+.021*sin(t*44-2.23*i)
            w=.122+.022*cos(27*t+3*i)
            vein+=amp*bump((h-center)/w)*ease((high-t)*5.6)*ease(abs(t)*7.6-.59)
        # One short cross-link lower on the back of the hand.
        d=t-(.43+.076*sin(h*4.8-1.1)-.12*(h-3.26))
        vein+=.53*bump(d/.031)*bump(((h-2.82)/.714)**2)
    return min(1.,vein)

def hair_tufts(ob,points,faces):
    """The light going across the arm should break up into hairs at the edge.
    Short, swept, triangular fibres distributed on the actual deformed surface.
    """
    mat('Vellus','#824D36',0,.545)
    mat('Pale hairs','#A77F61',0,.52)
    rnd=random.Random(SEED+51)
    choices=[[],[],[]]
    for k,poly in enumerate(ob.data.polygons):
        p=points[faces[k][0]]
        if p.y>-16 or poly.normal.dot(N)<-.086 or p.x>2: continue
        if p.x<-147:
            if p.x>-226: choices[0].append(k)
        elif p.x<-55:
            if p.x>-122 and p.y<-48: choices[1].append(k)
        elif p.y<-34 and -41<p.x<-13 and p.z>-39: choices[2].append(k)
    pts,ff,light=[],[],[]
    for i in range(N_HAIRS):
        group=0 if i<N_HAIRS*.532 else (1 if i<N_HAIRS*.901 else 2)
        f=rnd.choice(choices[group])
        poly=ob.data.polygons[f]
        normal=poly.normal.copy()
        if normal.length<.75: continue
        g=faces[f]
        frac=rnd.random()
        center=mix(mix(points[g[0]],points[g[1]],frac),mix(points[g[3]],points[g[2]],frac),rnd.random())
        center-=normal*.165
        phi=rnd.gauss(-.192+.267*sin(.157*center.z+.091*center.x),.434)
        chord=U*cos(phi)+B*sin(phi)
        side=unit(normal.cross(chord))
        axis=side.cross(normal)
        span=rnd.uniform(3.91,10.97)*(1.,.736,.564)[group]
        above=rnd.uniform(.073,.211)*span
        kink=rnd.uniform(-.21,.19)*span
        width=rnd.uniform(.023,.049)*(1,.917,.811)[group]
        curl=rnd.uniform(-.244,.554)
        blond=int(rnd.random()<.25)
        start=len(pts)
        # Curve longer fibres over the wrist without an angular bend
        # at the crest of the arc where the dial first comes into focus.
        samples=(0,.201,.486,.737,1.)
        if group==0:
            samples=(0,.164,.34,.517,.687,.835,1.) if span>7.3 else (0,.186,.398,.619,.807,1.)
        for t in samples:
            c=center+axis*(span*t)+side*(kink*sin(pi*t)+.135*sin(6.38*t))+normal*(above*(sin(pi*t*.858)+curl*t))
            for j in range(3):
                a=tau*j/3
                r=width*(1-.897*t*t)
                pts.append(c+r*(normal*cos(a)+side*sin(a)))
        ff.extend(tuple(start+j for j in a) for a in strips(3,len(samples),cap=False,reverse=True))
        light.extend([blond]*((len(samples)-1)*3))
    hair=mesh('Forearm down',pts,ff,'Vellus')
    hair.data.materials.append(mats['Pale hairs'])
    hair.data.polygons.foreach_set('material_index',np.asarray(light,np.int32))
    flesh_motion(hair,pts)

def hand():
    # One wrist tube ends at the knuckles. Additional web edges split the
    # mouth into four loops. A square opening on the radial side receives
    # the thumb, keeping the saddle and palm continuously manifold.
    points,faces,weight,colour=[],[],[],[]
    folds_at=[]
    def add(p,sm=0,c=(0.,0.,0.,0.),wrinkle=(0.,0.,0.)):
        ix=len(points)
        points.append(p)
        weight.append(sm)
        colour.append(c)
        folds_at.append(wrinkle)
        return ix
    def join_rings(a,b,omit=()):
        for k in range(len(a)):
            if k in omit: continue
            j=(k+1)%len(a)
            faces.append((a[k],b[k],b[j],a[j]))
    nt=THUMB_WEB
    j0,j1=4*NQ+6,4*NQ+6+nt
    start,end=8,8+nt
    rings=[]
    for i in range(-WRIST_ROWS,NP+1):
        row=[]
        for j in range(QS):
            t=i/NP
            a=(j/NQ-3)*tau/10
            p,c=(wrist(a,2.5*i),0.) if i<0 else hand_back(j,t)
            if start<i<end and j0<j<j1:
                row.append(-1)
                continue
            sc=.60 if start-4<=i<=end+4 and j0-5<=j<=j1+5 else .05
            if i>=NP-4: sc=.51
            red=c*.86
            pale=.306*c
            # A line of irritation where the band bears.
            wh=2.5*i
            red+=.417*bump((wh+10.21-2.97*sin(a))/3.18)
            shadow=.047*bump((wh+11.11-2.97*sin(a))/2.2)
            h=j/NQ
            vein=extensor(t if i>=0 else .022*i,h)
            d=mix(N,MN,saturate(t))
            p+=d*(1.689*vein)
            if .85<h<4.6:
                # A slight hollow and the opposing styloid above the radial side.
                p+=d*(1.24*bump((t-.177)/.077)*bump((h-3.92)/.314)-
                      1.01*bump((t-.296)/.115)*bump((h-3.26)/.468))
            if c>.05:
                crease=sin(24*a+2*t)*.62+sin(4*a+.58)*1.06
                shadow+=.119*c*bump((t-.916+.006*crease)/.013)
            # Hold the last portion of the longitudinal mapping continuous at
            # the shared web, except in the valleys where the mask is zero.
            fold=(100*(t-1)+.44*sin(3.11*h),h*19.6,min(.536,c)*ease((1.-t)*13))
            row.append(add(p,sc,(red,shadow,pale,.986*vein),fold))
        if rings: join_rings(rings[-1],row,range(j0,j1) if start<i<=end else ())
        rings.append(row)
    faces.append(tuple(rings[0]))
    rings=rings[-NP-1:]
    last=rings[-1]
    web=[]
    for k in range(5):
        if k==0: web.append(last[:NQ+1][::-1])
        elif k==4: web.append(last[5*NQ:6*NQ+1])
        else:
            a,b=last[(k+1)*NQ],last[(10-k)*NQ]
            row=[a]+[add(mix(points[a],points[b],l/NQ)+MT*2.68*sin(pi*l/NQ),.55) for l in range(1,NQ)]+[b]
            web.append(row)
    for i in range(len(DIGITS)):
        k=N_FINGERS-1-i
        if i==THUMB:
            prev=[rings[start][j0+j] for j in range(nt)]
            prev+=[rings[start+j][j1] for j in range(nt)]
            prev+=[rings[end][j1-j] for j in range(nt)]
            prev+=[rings[end-j][j0] for j in range(nt)]
        else:
            prev=last[(1+k)*NQ:(2+k)*NQ]+web[k+1][:-1]
            prev+=last[(9-k)*NQ:(10-k)*NQ]+web[k][::-1][:-1]
        m=len(prev)
        sock=[points[x] for x in prev]
        for s in STEPS:
            row=[]
            for j in range(m):
                a=tau*(j/m-.125+(.118 if i==THUMB else 0.))
                v,h=cos(a),sin(a)
                p,level=digit(i,s,a)
                root=1-ease(s/(1.00 if i==THUMB else .49))
                if root:
                    if i==THUMB:
                        d=digit(i,1,a)[0]
                        # Rule the saddle out into the thumb. The web gets a
                        # concave underside while the tendon side stays taut.
                        p=mix(sock[j],d,s)+Z*(sin(s*pi)*(1.63+2.6*cos(a-.35)))
                        ridge=bump(math.remainder(a+.486+.122*sin(s*5),tau)/.233)
                        hollow=bump(math.remainder(a+.912-.094*cos(s*4),tau)/.398)
                        p+=(N*.7+Z*.6)*(sin(pi*s)*(1.89*ridge-2.06*hollow))
                        # First dorsal interosseous rises beside the thumb. A
                        # tucked web sweeps towards the base of the forefinger.
                        bulge=bump(math.remainder(a+.85,tau)/.712)
                        p+=(N*2.61-Z*.91)*bulge*sin(pi*s)
                        p+=V((1.73,.29,-.37))*sin(pi*s)*bump(math.remainder(a+1.91,tau)/.651)
                        # Radius at the underside of the MCP. Let a little
                        # tissue carry over the triangular web.
                        p-=Z*(1.86*bump((s-.914)/.197)*bump(math.remainder(a-3.57,tau)/.94)
                              *ease((1.-s)*7.93))
                    else:
                        length=(V(RAYS[i][1])-V(RAYS[i][0])).length
                        p=mix(p,sock[j]+MT*length*s*.79,root)
                        p-=MB*(.55*bump((s-.082)/.13)*h*abs(h)**4)
                axial=30*s+1.891*h*h+1.13*sin(3.7*h+.89*s+i)+.29*cos(11*h+i)
                amount=(bump((s-1)/.269)+bump((s-2)/.231)+.51*bump((s-.204)/.144))
                wrinkle=(axial,h*10+i*2.76,amount*ease(v*1.61)*ease(s*7))
                row.append(add(p,.58 if root or s>3.52 else .026,level,wrinkle))
            join_rings(prev,row)
            prev=row
        faces.append(tuple(prev[::-1]))
    # Relax across digit seams without rounding away the bottom of the folds.
    a,b=[],[]
    for f in faces:
        for k,u in enumerate(f):
            v=f[k-1]
            a.append(u); b.append(v)
    xyz=np.asarray(points,dtype=float)
    w=np.asarray(weight)[:,None]
    count=np.bincount(a,minlength=len(points)).clip(min=1)
    a,b=np.asarray(a),np.asarray(b)
    for _ in range(19):
        avg=np.array([np.bincount(a,weights=x[b],minlength=len(points))/count for x in xyz.T]).T
        xyz+=w*(avg-xyz)
    colour=sculpt_knuckles(xyz,colour)
    pts=[V(p) for p in xyz]
    ob=mesh('Operator',pts,faces,'Skin')
    ob.data.update()
    colour_maps(ob,pts,pigmentation(colour))
    attribute(ob.data,'Flexion',folds_at,'FLOAT_VECTOR')
    # Two hairline scars, one from an old diagonal cut below the thumb and
    # one hardly visible beside the watch. Keep their coordinates in mm.
    x,y,z=xyz.T
    offsets=[]
    for px,py,pz,angle,span in [(-68.,-66.73,48.94,-.42,5.47),(-149.7,-136.8,40.2,.81,2.966)]:
        dx,dy,dz=x-px,y-py,z-pz
        u=dx*cos(angle)+dz*sin(angle)
        v=dz*cos(angle)-dx*sin(angle)-.039*u*u+.169*np.sin(1.08*u)+.056*np.sin(2.81*u+.74)
        offsets.append((v,(.856+.139*np.sin(.869*u+.2))*np.exp(-(u/span)**4-(dy/8.17)**2)))
    use=x<-114.
    attribute(ob.data,'Old cut',np.stack((np.where(use,offsets[1][0],offsets[0][0]),
              np.where(use,offsets[1][1],offsets[0][1]),x*0.),axis=1),'FLOAT_VECTOR')
    flesh_motion(ob,pts)
    hair_tufts(ob,pts,faces)
    for i in range(len(DIGITS)): nail(i)
    digit_basis.cache_clear()

# Quarter view of a raised shirt sleeve. Stripes follow the grain of the pattern
# pieces, with the cuffs cut on the cross. The folds, hems and placket are solid.
NF=unit(V((U.y,-U.x,0)))
UP=unit(NF.cross(U))

def cotton():
    for key,c1,c2 in [('Poplin','#A99C89','#655E5F'),('Return','#BBAF97','#6E6665'),
                       ('Shirt','#918679','#5F5453')]:
        mat(key,c1,0,.73)
        m=Texture(key)
        uv=m.attr('Bolt',1)
        split=m.node('SeparateXYZ')
        m.link(uv,split.inputs[0])
        n=m.noise(uv,.523,3.1)
        p=m.add(split.outputs[0],m.remap(n,-.086,.086))
        if key=='Shirt':
            # Cloth cut across the grain above the back yoke seam.
            yoke=m.calc('GREATER_THAN',split.outputs[1],451.63)
            p=m.tint(yoke,p,m.add(split.outputs[1],m.remap(n,-.177,.173)))
        phase=m.calc('SINE',p,0.)
        mask=m.calc('ADD',m.mul(phase,6.),-.79,True)
        fine=m.calc('ADD',m.mul(m.calc('SINE',m.add(p,1.03),0),9.),-8.,True)
        colour=m.tint(mask,shared._linear(c1),shared._linear(c2))
        colour=m.tint(fine,colour,(.49,.46,.41,1),'MULTIPLY')
        fibre=m.noise(uv,4.22,2.27,.346)
        weave=m.mul(m.calc('SINE',m.mul(p,29),0),m.calc('SINE',m.mul(split.outputs[1],18),0))
        colour=m.tint(1,colour,m.remap(n,.753,1.24),'MULTIPLY')
        colour=m.tint(1,colour,m.remap(fibre,.59,1.37),'MULTIPLY')
        if key=='Shirt':
            wear=m.attr('Collar shade',2)
            colour=m.tint(wear,colour,(.591,.561,.532,1),'MULTIPLY')
        m.set(Base_Color=colour,Normal=m.bump(m.add(fibre,m.mul(weave,.18)),.093,.66),
              Roughness=m.remap(n,.618,.834),Sheen_Weight=.15,Sheen_Roughness=.61,
              Specular_IOR_Level=.194)
    mat('Pearl','#AAA18C',.162,.28)
    mat('Linen','#C2B5A0',0,.68)
    mat('Nape skin','#82543C',0,.59)
    mottling('Pearl',1512,.42,.011)
    mottling('Linen',5910,.34,.017)
    mottling('Hair',763,.55,.13)
    mottling('Nape skin',481,.25,.068)
    mottling('Wool',1851,.27,.089)

def grain(ob,coords,period=0,axis=0):
    # Keep UV seams off the fronts without detaching the folds.
    me=ob.data
    attr=me.attributes.new('HAND_Bolt',type='FLOAT_VECTOR',domain='CORNER')
    idx=np.empty(len(me.loops),dtype=np.int32)
    me.loops.foreach_get('vertex_index',idx)
    a=np.asarray(coords)[idx]
    if period:
        quads=a[:4*(len(me.polygons)-2)].reshape((-1,4,3))
        sel=quads[:,:,axis]
        wraps=np.max(sel,axis=1)-np.min(sel,axis=1)>period*.7
        sel[wraps[:,None] & (sel<period*.25)]+=period
    attr.data.foreach_set('vector',np.asarray(a,dtype='f').ravel())

def seam(label,coords,r,paint,par,loop=False):
    return path(label,coords,r,paint,par,loop,detail=1)

def rolled(a,t,rise=0):
    overlap=bump(math.remainder(a+.03,tau)/.46)
    opening=bump(math.remainder(a-1.67,tau)/.43)
    h=-123.75+66.2*t+7.9*sin(a-.35)+2.23*cos(3*a+1.1)+2.06*cos(5*a-2*t)+6.21*overlap*t
    width=mix(49.2,45.4,t)+opening*3.
    depth=mix(43.3,38.4,t)+4.6*overlap
    radial=2.09*sin(4*a+1.03*t)+1.028*cos(7*a+2.84*t)+.82*sin(11*a-1.5*t)
    radial+=2.2*bump((t-.27+.12*sin(5*a))/.19)-2.36*bump((t-.347+.177*sin(3*a))/.083)
    radial-=1.067*bump((t-.914)/.031)+.816*bump((t-.077)/.025)
    radial+=rise
    radial+=.226*sin(53*a+.216*t)*bump((t-.93)/.101)+.172*cos(66*a+2*t)*bump((t-.062)/.086)
    radial-=1.47*bump((t-.54)/.211)*bump(math.remainder(a+.01,tau)/.157)
    pleat=math.remainder(a-1.48+.421*(t-.51),tau)
    radial+=4.13*(bump((pleat-.196)/.172)-.81*bump(pleat/.114))*bump((t-.732)/.431)
    radial-=1.67*bump((t-.73+.082*sin(4*a))/.041)*bump(pleat/.609)
    return W+h*U+(depth+radial)*cos(a)*N+(width+radial)*sin(a)*B-UP*3.

def gather(p):
    """Take the last two cm of sleeve into the inside of the folded seam."""
    r=p-W+3*UP
    h=r.dot(U)
    if h < -163: return p
    theta=math.atan2(r.dot(B),r.dot(N))
    a=theta
    t=0.
    edge=0.
    for it in range(4):
        y=rolled(a,t,-1.86-1.86*ease(t*6.39))-W+3*UP
        if it==1: edge=y.dot(U)
        if it>=1: t=saturate(t+(h-y.dot(U))*.014)
        a+=math.remainder(theta-math.atan2(y.dot(B),y.dot(N)),tau)
    gap=h-edge
    rho=(r-h*U).length
    bound=(y-y.dot(U)*U).length
    weight=ease((gap+21.75)/20.)
    # Full pleats at the tape, then let go of the sleeve inside the cuff.
    if rho<bound: weight*=1-ease((gap-1)/14.)
    return p+unit(r-h*U)*weight*(bound-rho)

def forearm(par):
    # Centre and pitch through the elbow, then gather into the end of the sleeve.
    sections=[(-488,237,-45, 17, 15,-.89),
              (-463,218,-28, 68, 69,-.94),
              (-433,181,-21, 83, 86,-1.00),
              (-397,122,-13, 76, 79,-1.01),
              (-362, 69, -6, 72, 71,-.89),
              (-325, 29,  3, 68, 66,-.69),
              (-282,  6,  8, 64, 68,-.31),
              (-234, -4,  7, 62, 61,-.065),
              (-184, -6,  4, 56, 56, .00),
              (-146, -5,  3, 54, 54, .045),
              (-121, -3,  2, 43, 46, .04),
              (-112, -1,  1, 35, 40, .04),
              (-95,   0,  0, 36, 41, .00)]
    size=16
    m=(len(sections)-1)*size+1
    n=N_SLEEVE
    pts,attr=[],[]
    for i in range(m):
        t=i/size
        h,z,q,r,b,a=[spline(row,t) for row in zip(*sections)]
        center=W+h*U+z*UP+q*NF
        up=UP*cos(a)-U*sin(a)
        along=U*cos(a)+UP*sin(a)
        for j in range(n):
            g=tau*j/n
            v=g+.13*sin(.76*t+.9)+.25
            # Loose on the outside of the elbow, compressed to a fan inside.
            inner=bump((t-5.6)/2.15)*max(0,sin(v))
            wrist=ease((t-6.65)/2.93)
            ang=t-.66*cos(v+.57)
            fold=2.56*sin(7.14*t+3.87*sin(2*v+t*.5))*bump((t-8.91)/1.87)
            fold+=5.42*cos(6.65*t+2.67*cos(v-1.15)+.61*sin(t+v))*inner
            # Bias folds pulling away from the armhole, on the bias across the biceps.
            for z0,am,bias,phi in ((2.18,3.76,.44,.81),(2.76,5.5,.71,-.22),(3.27,3.04,.8,-.51)):
                dist=t-z0+bias*cos(v+phi)-.064*cos(5*v+z0)
                across=bump(math.remainder(v-.66-.1*z0,tau)/1.21)
                fold+=am*across*(bump((dist-.16)/.18)-.94*bump(dist/.083))
            # Small pleats at the cap compress the set-in sleeve.
            fold+=bump((t-.89)/1.14)*(2.13*cos(13*g+1.88*t)+.96*sin(18*g-.18*t))
            fold+=3.6*cos(10*g+3.83*t)*bump((t-2.21)/1.38)*bump(math.remainder(g-1.426,tau)/.62)
            fold+=4.93*bump((ang-6.69)/.345)-5.8*bump((ang-6.36)/.185)
            fold+=5.67*bump((t-8.32+.71*sin(v+2.36))/.31)-6.26*bump((t-8.71+.58*sin(v+2.16))/.161)
            fold+=2.9*bump((t-3.3)/2.1)*cos(8*v+.69*t+.45*sin(3*v))
            fold-=4.4*bump((t-3.96+.626*cos(v+.53))/.16)
            fold+=5.6*bump((t-3.7+.587*cos(v+.53))/.206)
            fold+=wrist*(1-ease(t-10.2))*(3.65*cos(11*v-1.1*t)+2*sin(13*v+.9*t))
            fold+=2.73*cos(6*v-.836*t+sin(t))+2.22*sin(9*v+1.63*sin(.73*t))+.86*sin(17*v+1.51*t)
            # Tension at the lifted elbow radiates out into the cap, with
            # a shallow return fold on just one side of each crease.
            for mid,angle,slant,ht,width in ((1.66,.482,-.613,6.3,.186),
                    (2.62,1.26,-.645,4.8,.116),(4.46,.311,.728,7.7,.136),
                    (5.16,.569,.626,7.28,.169),(5.68,1.15,-.57,6.33,.149),
                    (6.65,.411,-.79,6.01,.193),(8.08,1.231,-.646,4.73,.16)):
                side=math.remainder(v-angle,tau)
                gap=t-mid+slant*sin(side*1.56)+.032*cos(6.3*side+.52)
                d=gap/width
                fold+=ht*bump(side/.924)*(.681*bump((d-1.28)/1.184)-bump(d))
            # Broad drape over the shoulder before the tighter folds
            # raised by the elbow. Avoid razor ridges in the window light.
            fold*=1.-.383*bump((t-1.947)/1.14)*bump(math.remainder(v-1.19,tau)/1.64)
            fold*=ease(t*2.02)*(1-ease((t-9.61)/2.13))
            fold-=(2.16*bump(math.remainder(g+.571,tau)/.055))
            p=center+(r+fold)*cos(v)*NF+(b+fold)*sin(v)*up
            p+=along*(2.2*cos(6*v+t)+1.67*cos(t+7*v))*ease(t)*(1-ease(t-9.2))
            pts.append(gather(p) if t>8.2 else p)
            # Stripes running down a tapered sleeve from a join under the elbow.
            x0=g*39+.16*sin(t+.3*g)+.39*sin(5*g+.86*t)+.632*cos(3*g-1.96*t)
            x0+=.756*bump((t-5.811)/1.302)*sin(5.36*t+3.82*sin(2*v+.06*t))
            attr.append((x0,t*43.,0.))
    ob=mesh('Sleeve',pts,strips(n,m,reverse=True),'Poplin',par)
    grain(ob,attr,tau*39)
    # The shoulder stays on the yoke as the elbow advances. A pair of diagonal
    # folds relaxes and opens by a few mm on the outside of the elbow.
    def pull(k):
        t=(k//n)/size
        g=tau*(k%n)/n
        anchor=V((8.43,2.89,3.64))*(1-ease((t-1.75)/3.26))
        ang=t-.66*cos(g+.57)
        pinch=2.87*bump((ang-6.48)/.37)-1.96*bump((ang-6.92)/.28)
        return anchor+(NF*cos(g)+UP*sin(g))*pinch
    ob.shape_key_add(name='Rest')
    k=ob.shape_key_add(name='Reach')
    k.slider_min=-1.
    k.data.foreach_set('co',np.array([mm(p+pull(i)) for i,p in enumerate(pts)],dtype='f').ravel())
    keys=ob.data.shape_keys
    keys.name="HAND_Sleeve_motion"
    for f,t in LEAN:
        k.value=1-t
        k.keyframe_insert(data_path='value',frame=f)
    base.sequence(keys)
    for off in (0,1):
        inds=[k*n+n-8+off for k in range(3,m-1)]
        line=seam('Flat felled seam',[pts[j] for j in inds],.53 if not off else .29,
             'Cotton' if not off else 'Thread',par)
        for point,j in zip(line.data.splines[0].points,inds):
            d=pull(j)
            if d.length<.024: continue
            for f,t in LEAN:
                point.co=(*mm(pts[j]+d*(1-t)),1)
                point.keyframe_insert(data_path='co',frame=f)
        base.sequence(line.data)

def cuff(par):
    # Both layers turn into a continuous hem, tucked out of square at the placket.
    def topstitch(t):
        v=[];faces=[]
        count=CUFF_STITCHES
        for i in range(count):
            start=len(v)
            for k in range(3):
                q=k/2
                a=tau*(i+q*.87)/count
                for j in range(3):
                    phase=tau*j/3
                    v.append(rolled(a,t+.00224*cos(phase)+.0012*sin(i),.232*sin(q*pi)+.158*sin(phase)-.068))
            faces.extend(tuple(start+idx for idx in f) for f in strips(3,3,cap=False))
        mesh('French stitching',v,faces,'Linen',par)
    n=N_CUFF
    layers=[(-.014,-1.43),(-.012,-.712),(0.,0.)]+[(i/40,0.) for i in range(1,41)]+[
            (1.014,-.42),(1.021,-1.13),(1.014,-1.83),(1.,-2.46)]
    layers+=[(1-i/18,-2.55) for i in range(1,19)]+[(-.014,-1.43)]
    pts,attr=[],[]
    for i,(t,r) in enumerate(layers):
        for j in range(n):
            a=tau*j/n
            p=rolled(a,t,r)
            pts.append(p)
            attr.append((t*42.+.3*sin(4*a+t)+.09*sin(7*a+3*t),a*43.,0.))
    faces=[tuple(k%(len(pts)-n) for k in f) for f in strips(n,len(layers),cap=False,reverse=True)]
    pts,attr=pts[:-n],attr[:-n]
    c=mesh('Folded cuff',pts,faces,'Return',par)
    grain(c,attr,43*tau,1)
    for t in (.086,.921):
        topstitch(t)
    # Short diagonal tongue of the buttoned cuff over the underlap.
    def flap(t,q,r=.0):
        f=.041+.95*t-.067*abs(q)**5
        a=.484*q+.188-.167*t+.064*q**4
        lift=1.56+1.31*bump((q+.55)/.19)-.67*bump((t-.532)/.21)*bump((q+.248)/.29)+r
        # Tiny radial puckers where pulling the cuff shut strains the weave.
        dx,dy=t-.527,q+.144
        lift+=.324*sin(4*math.atan2(2*dx,dy)+.93)*bump(dx/.194)*bump(dy/.436)*ease(abs(dx)+abs(dy)*6.)
        lift+=.131*sin(4.75*q+47*t)*bump((t-.421)/.21)*bump((q+.32)/.61)
        lift-=.161*bump((q+.848)/.062)
        lift+=.15*sin(t*31+q*4.1)*bump((q+.925)/.39)+.056*sin(11*q+32*t)
        return rolled(a,f,lift)
    pts=[];attr=[]
    for j in range(39):
        for k in range(23):
            q=k/11-1
            pts.append(flap(j/38,q))
            attr.append((j*1.066+.26*sin(q*3.93),q*24,0))
    pl=mesh('Placket',pts,strips(23,39,False,False,True),'Return',par)
    grain(pl,attr)
    m=pl.modifiers.new('Turned hem','SOLIDIFY')
    m.thickness=.00137
    # A rolled line and a separate, much finer row of stitching.
    seam('Edge',[flap(i/38,-1,.11) for i in range(39)],.332,'Cotton',par)
    needle=[];runs=[]
    def stitch(t0,q0,t1,q1,radius=.151,height=.203):
        idx=len(needle)
        for k in range(4):
            g=k/3
            for l in range(3):
                a=tau*l/3
                t=mix(t0,t1,g)+radius*cos(a)/70. if abs(t1-t0)<.001 else mix(t0,t1,g)
                q=mix(q0,q1,g)+radius*cos(a)/22.8 if abs(q1-q0)<.05 else mix(q0,q1,g)
                needle.append(flap(t,q,radius*sin(a)+height*sin(g*pi)-.02))
        runs.extend(tuple(idx+h for h in f) for f in strips(3,4,cap=False))
    for j in range(PLACKET_STITCHES):
        t=.028+.925*j/PLACKET_STITCHES
        stitch(t,-.836+.007*sin(j),t+.815*.925/PLACKET_STITCHES,-.844+.007*cos(1.1*j),height=.274)
    for j in range(16):
        q=-.831+.103*j
        stitch(.946,q,.946,q+.088,.155,.213)
    for j in range(BUTTONHOLE_STITCHES):
        t=.391+.221*j/BUTTONHOLE_STITCHES
        for side in (-1,1):
            stitch(t,-.15+.022*side,t,-.15+.075*side,.131,.539)
    mesh('Buttonhole and hems',needle,runs,'Linen',par)
    def lip(t,q):
        return flap(t,q,.485)
    for delta in (-1,1):
        seam('Bound slit',[lip(.39+.227*i/11,-.15+delta*.039) for i in range(12)],.286,'Linen',par)
    seam('Slot',[lip(.39+.227*i/11,-.15) for i in range(12)],.44,'Hole',par)
    ex=unit(flap(.58,-.15)-flap(.487,-.15))
    ey=unit(flap(.535,.012)-flap(.535,-.312))
    ez=unit(ex.cross(ey))
    btn=empty('Buttonhole',flap(.535,-.15,.61),par,axes(ex,ez.cross(ex),ez)@M.Rotation(-.476,3,'Z'))
    cyl('Neck stitches',(0,0,.64),1.04,2.9,'Linen',btn,24)
    lathe('Shell button',O,[(3.61,1.04),(4.88,1.39),(5.28,1.73),(5.37,2.54),(5.19,3.08),
          (4.84,3.33),(4.36,3.39),(3.9,3.21),(3.32,2.71),(2.78,2.55)],'Pearl',btn,48)
    for k in (-1,1):
        for j in (-1,1):
            cyl('Button eye',(1.126*j,1.126*k,2.55),.66,.118,'Hole',btn,20)
        for j in (-1,1):
            path('Thread',[(-1.1,k*1.12,2.34),(-.89,k*1.12+j*.164,2.918),(.831,k*1.12+j*.147,2.954),
                      (1.124,k*1.12,2.09)],.171,'Linen',btn,detail=1)

def cloth(name,sections,material,parent,n=48,wave=3,step=6,cycles=70):
    verts=[];attr=[]
    ns=(len(sections)-1)*step+1
    points=[V(p[:3]) for p in sections]
    for i in range(ns):
        t=i/step
        c=spline(points,t)
        a,b=[spline([p[j] for p in sections],t) for j in (3,4)]
        for j in range(n):
            ang=j*tau/n
            d=wave*(.67*cos(7*ang+.8*t)+.4*sin(10*ang+2*t)+.74*sin(5*t+sin(4*ang)))
            d+=wave*.57*cos(4*ang-2*t+.19*sin(12*ang))
            verts.append(c+X*(b+d)*cos(ang)+Y*(a+d)*sin(ang))
            attr.append((ang*cycles+1.2*sin(3*ang+1.4*t),t*67.,.0))
    ob=mesh(name,verts,strips(n,ns),material,parent)
    if material in ('Poplin','Shirt','Return'): grain(ob,attr,tau*cycles)
    return ob

def nape(back):
    cloth('Neck',[(-649,-213,199,67,68),(-644,-175,278,73,71),
              (-630,-141,338,72,69)],'Nape skin',back,40,.615)
    # Returned collar around the nape, with its inner seam in the shade.
    n=84
    pts,coords=[],[]
    sections=[(88,237),(98,239),(99,250),(91,276),(86,293),(84.5,296),
              (82.,297),(79.5,295),(78.1,292),(81,269),(77,250),(74,239)]
    for i,(r,z) in enumerate(sections):
        for k in range(n):
            a=k*tau/n
            e=(z-240)/50.
            r0=r+(2.58*sin(4*a+e)+2.21*cos(6*a-1.6*e)+.75*sin(13*a+2*e))
            pts.append((-650.+7*e+r0*cos(a),-191+13*e+r0*sin(a),z-16*cos(a-.6)+1.53*cos(3*a+1.63)))
            coords.append((a*53+.17*i+1.31*(sin(2*a)),z-238,0.))
    c=mesh('Stand collar',pts,strips(n,len(sections),cap=False),'Shirt',back)
    grain(c,coords,53*tau)
    seam('Collar stitch',pts[4*n:5*n],.67,'Cotton',back,True)
    # Only the back of the hair and its rim are modelled above the shirt.
    # The shape leans down into the nearest side of the rack.
    head=empty('Chin tuck',parent=back)
    # Anticipate the reach by a few frames, then settle against the collar.
    h=V((-634,-168,305))
    nod=[(-8,.0),(12,.057),(36,.582),(56,1.),(74,.886),(105,.882),(215,.91),
         (246,1.),(293,.85),(410,.911),(850,.866)]
    key(head,'rotation_euler',[(f,(-.049*t,.03*t,.017*t)) for f,t in nod])
    key(head,'location',[(f,mm((h-(M.Rotation(.017,3,'Z')@M.Rotation(.03,3,'Y')@
        M.Rotation(-.049,3,'X'))@h)*t)) for f,t in nod])
    mat('Sable','#332421',0.,.57)
    mat('Strays','#4D3830',0.,.52)
    def crown(a,t):
        s,c=sin(t),cos(t)
        g=1.71*sin(12*a+t)+2.75*cos(5*a-3*t)+1.23*sin(13*a-2.11*t)
        # Combed away from an off-centre part, more flattened at the temple.
        part=s*cos(a)-.342-.079*s*sin(a)
        g+=(-3.84*bump(part/.049)+2.33*bump((part+.14)/.115))*ease(c*2.2)
        turn=bump(math.remainder(a-1.38,tau)/.868)*ease((t-1.11)/.853)
        x=(95+g)*s*cos(a)
        y=(101+g-11.1*turn)*s*sin(a)
        z=110*c-.27*x-.14*y+6.9*turn
        return V((-644+x-18*c,-132+y-11*c,345+z))
    n=84
    pts=[crown(j*tau/n,pi-.018-i*(pi-.036)/38) for i in range(39) for j in range(n)]
    mesh('Nape',pts,strips(n,39),'Hair',head)
    strands,ff,paints=[],[],[]
    r=random.Random(SEED+83)
    for j in range(N_LOCKS):
        az=r.uniform(-2.88,.65)
        t0=r.uniform(.085,1.84)
        t1=min(t0+r.uniform(.50,1.19),2.475+r.uniform(-.08,.12))
        lean=r.uniform(-.48,-.085)
        curl=r.uniform(.033,.154)
        high=r.uniform(2.29,6.86)
        bare=r.random()<.53
        if bare: high+=r.uniform(0,5.11)
        breadth=r.uniform(.195,.647) if bare else r.uniform(1.53,3.53)
        shade=int(r.random()>.319)+(1 if bare and r.random()<.123 else 0)
        first=len(strands)
        for h in range(7):
            t=h/6
            a=az+lean*t+curl*sin(4.01*t)
            lat=mix(t0,t1,t)
            p=crown(a,lat)
            out=unit(p-V((-644,-132,345)))
            p+=out*(high*sin(pi*t*.854)-1.48)
            p.z-=t*t*4.12
            across=unit(out.cross(V((0.,0.,1.))))
            for k in range(3):
                theta=tau*k/3
                rad=breadth*(1-.981*t**1.87)*(1-.591*ease((lat-1.84)/.53))
                strands.append(p+rad*(cos(theta)*across+.407*sin(theta)*out))
        ff.extend(tuple(first+l for l in f) for f in strips(3,7,cap=False))
        paints.extend([shade]*18)
    # The uncombed ends break the outline against the drape, both in front of
    # and behind the ear. Small bundles share a wave but not a length.
    wind=[]
    for i in range(28):
        az=r.uniform(.61,2.06) if i<16 else r.uniform(-2.23,-.72)
        t0=r.uniform(.591,1.598)
        lean=r.uniform(-.27,.11)
        arc=r.uniform(.389,.81)
        lift=r.uniform(4.86,10.16)
        for j in range(5):
            a0=az+r.uniform(-.065,.065)
            base_t=t0+r.uniform(-.124,.07)
            length=arc+r.uniform(-.19,.19)
            wav=lean+r.uniform(-.085,.12)
            rise=lift+r.uniform(-2.71,2.09)+(3.16 if j>=3 else 0)
            width=r.uniform(1.14,2.94) if j<3 else r.uniform(.168,.445)
            first=len(strands)
            for l in range(7):
                t=l/6
                a=a0+wav*t+.167*sin(4.22*t+i*.8)
                lat=base_t+t*length
                p=crown(a,lat)
                out=unit(p-V((-644,-132,345)))
                p+=out*(rise*sin(t*2.27)-1.57)
                p.z-=t*t*(5.2 if j<3 else 9.45)
                across=unit(out.cross(Z))
                for b in range(3):
                    phase=tau*b/3
                    rad=width*(1-.973*t**1.62)
                    strands.append(p+rad*(cos(phase)*across+.531*sin(phase)*out))
                    if j==4 and i%3==0:
                        wind.append((len(strands)-1,(2.69*across-.98*Z)*t**1.524))
            ff.extend(tuple(first+l for l in f) for f in strips(3,7,cap=False))
            paints.extend([(2 if j>=3 else i%2)]*18)
    hair=mesh('Nape strands',strands,ff,'Hair',head)
    hair.shape_key_add(name='Combed')
    drift=hair.shape_key_add(name='Follow through')
    drift.slider_min=-1.
    for j,d in wind:drift.data[j].co+=mm(d)
    for f,v in [(-8,.0),(18,.04),(31,-.412),(47,-.679),(61,.468),(70,.073),
                (82,-.14),(99,.022),(173,0.),(850,.0)]:
        drift.value=v
        drift.keyframe_insert(data_path='value',frame=f)
    hair.data.shape_keys.name='HAND_Hair follow'
    base.sequence(hair.data.shape_keys)
    for m in ('Sable','Strays'): hair.data.materials.append(mats[m])
    hair.data.polygons.foreach_set('material_index',np.asarray(paints,dtype=np.int32))

def shirt(back):
    # Tailored panels, cloth caught below the belt and pulled across the far shoulder.
    sections=[(-727,-321,-254,130,158),(-722,-317,-237,135,162),
       (-717,-314,-197,158,171),(-700,-305,-148,143,164),
       (-688,-287,-68,148,172),(-678,-274,32,151,185),
       (-671,-256,119,159,193),(-665,-236,183,156,201),
       (-657,-220,227,142,192),(-652,-200,257,116,155),(-644,-177,285,71,75)]
    rows,n=SHIRT_ROWS,SHIRT_SIDES
    pts=[];attr=[]
    for i in range(rows):
        t=10*i/(rows-1)
        cx,cy,z,y,x=[spline(d,t) for d in zip(*sections)]
        for j in range(n):
            a=tau*j/n
            v=a+.055*sin(.8*t+a)+.16*sin(.41*t+.652)
            # A few long diagonal valleys across the shoulder, crumples at the belt.
            w=1.6*sin(4*v+.377*t)+4.8*cos(8*v+1.73*sin(t*.69))+.74*sin(20*a+1.3*t)
            w+=(2.47*sin(15*v-.7*t)+6.41*cos(4.931*t+2.639*sin(3*v-.26*t)))*bump((t-2.57)/1.556)
            k=t-4.977-1.5*cos(v-.936)
            w+=9.3*bump(k/.316)-7.2*bump((k-.46)/.148)
            k=t-6.753+.72*cos(v+.154)
            w+=8.8*bump(k/.29)-6.52*bump((k+.397)/.161)
            w+=5.4*bump((t-4.35-.91*cos(v-.32))/.287)
            w+=3.11*bump((t-7.83)/.274)-3.82*bump((t-8.01)/.141)
            # The displaced shoulder fills the head of the sleeve.
            w+=10.13*bump((t-8.5)/.936)*bump(math.remainder(v+.966,tau)/.54)
            w+=3.61*bump((t-8.4)/1.55)*cos(18*v+2.55*t)*bump(math.remainder(v+.93,tau)/.633)
            # A pull from the back of the collar and two distinct ridges
            # running out towards the working shoulder.
            for pos,off,angle,high in ((8.56,-1.34,-.925,7.94),(8.112,-1.063,-.679,6.782),
                                       (7.531,-.83,1.31,7.41),(6.962,-.373,.885,6.44)):
                dev=math.remainder(v-off,tau)
                shift=t-pos+angle*sin(dev*1.69)+.059*cos(8*dev+.433)
                w+=high*bump(dev/.782)*(.691*bump((shift-.181)/.198)-.833*bump(shift/.147))
            w*=ease((10.-t)*.925)*ease(t*1.22)
            vz=z+3.71*sin(5*a+.62*t)+6.28*cos(2*a+1.43)-10.43*cos(a-.577)
            vz+=6.68*bump((t-8.34)/1.519)*bump(math.remainder(v+.82,tau)/.49)
            pts.append((cx+(x+w)*cos(v),cy+(y+w)*sin(v),vz))
            attr.append((a*99+1.83*sin(3*a+.62*t),t*57.,0))
    ob=mesh('Shirt',pts,strips(n,rows),'Shirt',back)
    grain(ob,attr,99*tau)
    seam('Shoulder yoke',pts[61*n:62*n],.936,'Cotton',back,True)
    # Patch of damp cotton across the upper back, under the collar.
    wet=[]
    movement=[]
    for k,p in enumerate(pts):
        t=(k//n)*10/(rows-1)
        a=math.remainder(tau*(k%n)/n,tau)
        broad=bump((a+1.429+.094*sin(5*t))/.471)
        wet.append(.95*broad*bump((t-7.83+.13*cos(9*a))/.96))
        travel=(bump((t-6.48)/1.78)*bump((a+.683)/1.29)*ease(abs(t-7.924)*2.41))
        movement.append(mm(V(p)+travel*V((2.31*cos(a),2.788*sin(a),1.171))))
    mask=ob.data.attributes.new('HAND_Collar shade',type='FLOAT',domain='POINT')
    mask.data.foreach_set('value',np.asarray(wet,dtype='f'))
    ob.shape_key_add(name='Relaxed')
    breath=ob.shape_key_add(name='Inhale')
    breath.data.foreach_set('co',np.asarray(movement,dtype='f').ravel())
    for f,value in [(-21,.096),(10,.45),(41,1.),(56,.903),(86,.163),
                    (99,.0),(153,.849),(198,.37),(243,.31),(335,.15),(850,.196)]:
        breath.value=value
        breath.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.name='HAND_Breathe'
    base.sequence(ob.data.shape_keys)


def operator():
    back=empty('Lean')
    hinge=V((-704,-280,-242))
    lean=M.Rotation(-.022,3,'X')@M.Rotation(.015,3,'Y')
    shift=hinge-lean@hinge-Z*5.33
    key(back,'location',[(f,mm(shift*t)) for f,t in LEAN])
    key(back,'rotation_euler',[(f,(-.022*t,.015*t,0)) for f,t in LEAN])
    shirt(back)
    nape(back)
    # The shadow under the shirt terminates on the floor. No shoes in the aisle.
    s=1000*(base.FLOOR-G.z)
    cloth('Trousers',[(-702,-279,s,122,159),(-736,-270,-416,148,168),
          (-713,-289,-300,153,170),(-696,-271,-229,130,160)],'Wool',origin)
    cloth('Belt',[(-704,-280,-268,142,164),(-700,-275,-264,143,165),(-696,-270,-231,139,163)],
          'Leather',back,48,.5,2)
    arm=empty('Elbow')
    key(arm,'location',[(f,mm((15.82*(t-1),13.03*(t-1),-2.07*(t-1)))) for f,t in LEAN])
    forearm(arm)
    cuff(arm)

def arrange_nodes():
    # Keep the editable shader graphs readable in the saved file.
    for m in mats.values():
        if not m.node_tree: continue
        depth={}
        def walk(n,i):
            if depth.get(n,-1)>=i: return
            depth[n]=i
            for inp in n.inputs:
                for link in inp.links: walk(link.from_node,i+1)
        nodes=m.node_tree.nodes
        walk(nodes['Material Output'],0)
        rows={}
        for n,layer in depth.items():
            y=rows.get(layer,0)
            n.location=(440-305*layer,360-y)
            rows[layer]=y+(640 if n.type in ('BSDF_PRINCIPLED','TEX_NOISE','TEX_VORONOI') else 366)

def build():
    global C,mats,origin,rng
    C=bpy.data.collections.new('HAND')
    bpy.context.scene.collection.children.link(C)
    origin=None
    origin=empty('Station',G*1000)
    mats={}
    rng=random.Random(SEED)
    shaders()
    metalwork()
    skin_shader()
    cotton()
    drive()
    watch()
    hand()
    operator()
    arrange_nodes()
