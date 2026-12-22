"""West rail optics. Lamp frames use +Y for the beam, +X for the trunnions.
All angles and the dressing of the moving lead are baked in global time.
"""
import math
from math import sin,cos,pi,tau,radians
import bpy
import numpy as np
from mathutils import Vector as V, Matrix
import base
import shared
import craft

PREFIX = 'OPTICS_'
SEED = 4207
BAYS = 6
LAMP_K = shared.LAMP_K['inspection']
# optical centre to tail in metres, radius, wattage, field, softness, radiating radius
HEADS = dict(Flood=(.352,.309,3700,73,.68,.317),
             Graze=(.218,.152,1650,53,.60,.112),
             Task=(.414,.161,148,55,.62,.135),
             Inspect=(.935,.265,5600,74,.61,.235))
# The INSPECT casting is cantilevered under the rail. PIVOT sits below
# its reference centre to clear the 07 sightline and the rail on upward tilt.
PIVOT = V(base.INSPECT) + V((.152,.14,-.376))
THROW = .446
GIMBAL_FRAMES = tuple(range(-2,base.STOP+2))
Z = V((0,0,1))
X = V((1,0,0))
Y = V((0,1,0))
O = V((0,0,0))
I = Matrix.Identity(3)
SIDES = (-1,1)
# Door x,y are constant. The powered azimuth table stays indexed while the
# elevation stage and the coaxial harness carrier turn.
PLAN = V(base.inspect_aim(1)) - PIVOT
ANGLE = math.atan2(-PLAN.x, PLAN.y)
AZ = Matrix.Rotation(ANGLE,3,'Z')


LOUVRES = dict(Flood=7, Graze=5, Task=4, Inspect=6)
REAR_STUDS = dict(Flood=12, Graze=6, Task=6, Inspect=8)
GLASS_RINGS = 6
MAST_STRUTS = 3
ELEVATION_BOLTS = 7
FLANGE_BOLTS = 8

# Local constants of the DC return. The gland ends overlap the swept surface
# by one millimetre. Length is the neutral axis length between these points.
BOX_C = V(base.INSPECT_LAND)+V((-.157,.012,-.296))
ANCHOR = BOX_C+Y*(.155+.194)
SPOOL = -.513*X
FERRULE = SPOOL + .272*Y
CABLE_LENGTH = 2.917
CABLE_STEPS = 424
CABLE_SIDES = 40
STRANDS = 5
CROSSING_PITCH = .042
LOOM_FRAMES = tuple(range(-7,base.STOP+1,8))


# Geometry in metres and common finishes


def pitch(g):
    off=V(base.inspect_aim(g))-PIVOT
    return math.atan2(off.z,math.hypot(off.y,off.x))


def orient(direction):
    y=V(direction).normalized()
    x=y.cross(Z).normalized()
    return Matrix((x,y,x.cross(y))).transposed()


def rotz(t):
    return Matrix.Rotation(t,3,'Z')


def rotx(t):
    return Matrix.Rotation(t,3,'X')


def obj(name,data=None,loc=O,rot=I,parent=None):
    ob=bpy.data.objects.new(PREFIX+name,data)
    COL.objects.link(ob)
    ob.parent=parent
    ob.location=loc
    ob.rotation_euler=rot.to_euler()
    if data is None: ob.empty_display_size=.08
    return ob


def materials():
    m={k:shared.material(k,PREFIX) for k in ('ivory','graphite','alloy','ink','copper','rubber')}
    for k,h,met,r in (
        ('ceramic','#CCCECA',.23,.39),('nickel','#BDC4C3',.91,.24),
        ('shoe','#626C74',.75,.34),('phenolic','#473E34',.17,.48),
        ('sleeve','#AD8652',.32,.48),('braid','#ABA89A',.4,.43),
        ('patch','#857761',.43,.42),('etch','#77756B',.78,.44)):
        m[k]=shared._surface(PREFIX+k,h,met,r)
    for i,k in enumerate(('ivory','alloy','ceramic','graphite','nickel','shoe','braid','patch')):
        craft.vary(m[k],hue=.009,value=.136,rough=.145,scale=5.4,seed=(SEED+i)*.00238)
    # The braid coordinates are part of the moving mesh, so the weave
    # travels with its terminals. The cable uses no world-space mapping.
    cloth=shared._surface(PREFIX+'Interwoven', '#BCB8A9',.40,.441)
    tree=cloth.node_tree
    lay=tree.nodes.new('ShaderNodeAttribute')
    lay.attribute_name=PREFIX+'Crossings'
    tint=tree.nodes.new('ShaderNodeVectorMath')
    tint.operation='SCALE'
    tint.inputs[0].default_value=shared.linear('#BCB8A9')[:3]
    tree.links.new(lay.outputs['Fac'],tint.inputs['Scale'])
    tree.links.new(tint.outputs[0],craft.principled(cloth).inputs['Base Color'])
    m['twill']=cloth
    glass=shared._surface(PREFIX+'EMIT_FusedSilica','#9DA4A3',.29,.18)
    glass.cycles.emission_sampling='NONE'
    bs=craft.principled(glass)
    bs.inputs['Emission Color'].default_value=(1.,.703,.467,1.)
    bs.inputs['Emission Strength'].default_value=5.8
    m['glow']=glass
    edge=glass.copy()
    edge.name=PREFIX+'EMIT_Condenser'
    craft.principled(edge).inputs['Emission Strength'].default_value=4.23
    edge.cycles.emission_sampling='NONE'
    m['condenser']=edge
    return m


class Parts:
    """Batch hardware sharing a coordinate system. Cylinders run along a vector."""
    def __init__(self,name,parent=None):
        self.name,self.parent=name,parent
        self.v,self.f,self.m,self.s=[],[],[],[]
    def add(self,verts,faces,m,smooth=False):
        start=len(self.v)
        self.v.extend(verts)
        for i,f in enumerate(faces):
            self.f.append(tuple(start+j for j in f))
            self.m.append(m)
            self.s.append(smooth and i>=2)
    def box(self,p,d,m,r=I):
        self.add([V(p)+r@V((a*d[0]/2,b*d[1]/2,c*d[2]/2))
                  for a,b,c in shared._SIGNS],shared._BOX_FACES,m)
    def bar(self,a,b,w,m,t=None):
        u=V(b)-V(a)
        self.box((V(a)+V(b))*.5,(w,t or w,u.length),m,u.to_track_quat('Z','Y').to_matrix())
    def cyl(self,a,b,r,m,n=20,r2=None,spin=0):
        a,b=V(a),V(b)
        q=(b-a).to_track_quat('Z','Y')
        ring=[q@V((cos(tau*i/n+spin),sin(tau*i/n+spin),0)) for i in range(n)]
        verts=[p+v*w for p,w in ((a,r),(b,r if r2 is None else r2)) for v in ring]
        fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        fs.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
        self.add(verts,fs,m,n>=14)
    def axle(self,p,axis,length,r,m,n=20,**kw):
        delta=V(axis).normalized()*length*.5
        self.cyl(V(p)-delta,V(p)+delta,r,m,n,**kw)
    def tube(self,a,b,r,inner,m,n=32):
        a,b=V(a),V(b)
        q=(b-a).to_track_quat('Z','Y')
        ring=[q@V((cos(tau*i/n),sin(tau*i/n),0)) for i in range(n)]
        verts=[p+v*w for p,w in ((a,r),(b,r),(b,inner),(a,inner)) for v in ring]
        self.add(verts,[(j*n+i,j*n+(i+1)%n,((j+1)%4)*n+(i+1)%n,((j+1)%4)*n+i)
                        for j in range(4) for i in range(n)],m)
    def make(self,bevel=0.,segments=2):
        me=bpy.data.meshes.new(PREFIX+self.name)
        me.from_pydata(self.v,[],self.f)
        mats=list(dict.fromkeys(self.m))
        for m in mats: me.materials.append(MAT[m])
        me.polygons.foreach_set('material_index',np.array([mats.index(m) for m in self.m],dtype=np.int32))
        me.polygons.foreach_set('use_smooth',np.array(self.s,dtype=np.bool_))
        me.update()
        ob=obj(self.name,me,parent=self.parent)
        if bevel:
            mod=ob.modifiers.new(PREFIX+'Edge','BEVEL')
            mod.width=bevel
            mod.segments=segments
            mod.harden_normals=True
            mod.angle_limit=.60
        return ob


def polar(y,rad,theta):
    return Y*y+rad*(X*cos(theta)+Z*sin(theta))


def catmull(ctrl,n=6):
    """Short, preformed fixed looms. End spans end in the gland."""
    pts=list(map(V,ctrl))
    out=[]
    for i,(a,b) in enumerate(zip(pts[:-1],pts[1:])):
        u=(b-pts[max(i-1,0)])*.5
        v=(pts[min(i+2,len(pts)-1)]-a)*.5
        for j in range(n):
            t=j/n
            out.append(a+(b-a)*(t*t*(3-2*t))+u*(t*(1-t)**2)-v*t*t*(1-t))
    return out+[pts[-1]]


def transport(pts):
    """Parallel transport keeps the strands on the same side through bends."""
    out=[]
    last=None
    for i,p in enumerate(pts):
        tangent=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        if last is None:
            u=(X if abs(tangent.x)<.89 else Y).cross(tangent).normalized()
        else:
            u=last.rotation_difference(tangent)@u
        v=tangent.cross(u)
        out.append((u,v))
        last=tangent
    return out


def run(a,pts,r,m,n=10):
    verts=[]
    for pt,(u,v) in zip(pts,transport(pts)):
        verts.extend(pt+r*(u*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n))
    fs=[tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))]
    fs.extend((i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j)
              for i in range(len(pts)-1) for j in range(n))
    a.add(verts,fs,m,True)


def arc(a,center,normal,rad,thick,angle1,angle2,m,n=24):
    # A strip of exposed base metal measured from the pitch datum.
    z=V(normal).normalized()
    u=Y if abs(z.y)<.01 else X
    u=(u-z*u.dot(z)).normalized()
    v=z.cross(u)
    verts=[]
    for i in range(n+1):
        t=i/n
        angle=angle1+(angle2-angle1)*t
        vec=u*cos(angle)+v*sin(angle)
        b=thick*(.426+.21*sin(5.2*i+rad)+.12*sin(i*1.3))*min(t*14,(1.0-t)*14,1)+.00025
        verts.extend([center+(rad-b)*vec,center+(rad+b)*vec])
    a.add(verts,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(n)],m)


# Seats, fasteners and junction boxes


def screw(a,p,n,r=.012,replacement=False):
    """Washer, captive head and socket. p is surface contact."""
    n=V(n).normalized()
    p=V(p)
    a.cyl(p-r*.12*n,p+r*.21*n,1.25*r,'ink',12)
    a.cyl(p+r*.20*n,p+r*.40*n,1.12*r,'nickel',16)
    a.cyl(p+r*.39*n,p+r*.99*n,r*.84,'copper' if replacement else 'shoe',6,spin=sin(62*p.x+47*p.z))
    a.cyl(p+r*.982*n,p+r*1.014*n,r*.42,'ink',6)


def flange(a,p,up,r):
    """Shallow forged, relieved sockets for the three FRAME lands."""
    q=V(up).to_track_quat('Z','Y')
    h=r*.24
    a.cyl(p-up*.002,p+up*h*.42,r*.963,'ink',16)
    a.cyl(p+up*h*.41,p+up*h,r,'shoe',16)
    a.cyl(p+up*h,p+up*h*1.45,.69*r,'alloy',24,.58*r)
    for i in range(FLANGE_BOLTS):
        v=q@V((cos(i*tau/FLANGE_BOLTS),sin(i*tau/FLANGE_BOLTS),0))
        screw(a,p+v*r*.821+up*h,up,.069*r)


def shear_tabs(a,p):
    """Extend the fixed flange over the machined face of the inboard cross rail."""
    for s in SIDES:
        a.box(p+V((.207,.069*s,-.017)),(.157,.067,.038),'shoe')
        a.box(p+V((.247,.069*s,-.039)),(.069,.072,.011),'alloy')
        screw(a,p+V((.245,.069*s,-.044)),-Z,.018)


def junction(a,p,r,s=1.,repair=False):
    """Cast electrical backshell. The access cover faces -X of this frame."""
    p=V(p)
    def b(coords,d,m):
        a.box(p+r@V(coords)*s,V(d)*s,m,r)
    b((0,0,0),(.192,.31,.224),'graphite')
    b((-.092,.0,0),(.026,.331,.239),'alloy')
    b((-.108,.0,0),(.009,.317,.229),'rubber')
    b((-.119,.0,0),(.017,.309,.224),'ceramic' if repair else 'shoe')
    b((-.129,-.035,-.007),(.005,.105,.049),'ink')
    b((-.132,-.03,-.00),(.003,.076,.009),'alloy')
    # folded service tab, its boxed return and through-pin
    b((-.14,.102,.005),(.037,.031,.095),'patch')
    b((-.164,.106,.005),(.015,.041,.122),'sleeve')
    for y in SIDES:
        for z in SIDES:
            screw(a,p+r@V((-.124,y*.132,z*.091))*s,-(r@X),.011*s)


def witness(a,center,normal,r):
    # Three rubbed crescents and a partly wiped-out line laid out with a paint pen
    for f,begin,end,w in ((.748,.52,2.25,.041),(.855,-.78,.31,.028),(.852,2.66,3.59,.016)):
        arc(a,center,normal,r*f,r*w,begin,end,'nickel')
    for t,l in ((-.79,.087),(-.653,.044),(-.534,.009)):
        arc(a,center+normal*.0002,normal,r*.809,r*.14,t,t+l,'etch',7)


def aiming_screw(a,p,axis,r,replaced=False):
    """Clamp stud, taper seat and safety washer on the hand-set luminaires."""
    d=V(axis)
    a.cyl(p-r*.31*d,p+r*.11*d,r*1.63,'graphite',24,r*1.41)
    a.cyl(p+.105*r*d,p+.29*r*d,r*1.16,'alloy',22)
    a.cyl(p+.275*r*d,p+.45*r*d,r*.831,'shoe',22)
    screw(a,p+.413*r*d,d,r*.86,replaced)


# Four lamps and their cartridges


def lamp(name,root):
    depth,r,watt,degrees,blend,soft=HEADS[name]
    data=bpy.data.lights.new(PREFIX+'LAMP_'+name,'SPOT')
    data.energy=watt
    data.use_temperature=True
    data.temperature=LAMP_K
    data.spot_size=radians(degrees)
    data.spot_blend=blend
    data.shadow_soft_size=soft
    return obj('LAMP_'+name,data,O,Matrix.Rotation(pi/2,3,'X'),root)


def barrel(a,name,r,length):
    """Stepped pressure shell, separate milled flanges and a faceted rear cap."""
    deep=name in ('Inspect','Task')
    back=length*.77
    a.cyl(-Y*length,-Y*back,r*.606,'shoe',12,r*.77)
    a.cyl(-Y*(length-.007),-Y*back,.643*r,'graphite',12,r*.758)
    a.axle(-Y*(length-.004),Y,.014,r*.568,'ceramic',12)
    front=.835*r if deep else .642*r
    a.cyl(-Y*(back+.003),-Y*front,r*.806,'ivory' if deep else 'ceramic',12)
    a.axle(-Y*back,Y,.051*r,.848*r,'graphite',24)
    a.axle(-Y*(back-.038*r),Y,.022*r,.857*r,'alloy',24)
    if deep:
        # Saddle split along the axis. Gap between the half shells at the rails.
        for k in range(4):
            ang=.25*pi+.5*pi*k
            u=X*cos(ang)+Z*sin(ang)
            q=Matrix.Rotation(-ang,3,'Y')
            a.box(-Y*((front+back)*.5)+u*r*.79,(.057*r,back-front,.107*r),
                  'shoe' if k==3 else 'ceramic',q)
        a.axle(-Y*(front+.074*r),Y,.069*r,.826*r,'alloy',24)
    a.cyl(-Y*(front+.004),-Y*(.538*r),r*.838,'alloy',24,r*.962)
    a.cyl(-Y*(.606*r),-Y*(.475*r),.982*r,'graphite',36)
    # Mounting flange, dark socket behind the lens and retaining ring.
    a.cyl(-Y*(.531*r),-Y*(.427*r),1.017*r,'alloy',36)
    a.cyl(-Y*(.444*r),-Y*(.405*r),r*.911,'ink',32)
    prismatic_glass(a,name,r)


def prismatic_glass(a,name,r):
    """Six concentric mouldings, with the dark edge of the potting just visible."""
    # The modest emission on these faces is independent of the four spot sources.
    n=40
    a.cyl(-Y*(.411*r),-Y*(.403*r),r*.821,'rubber',n)
    a.cyl(-Y*(.404*r),-Y*(.386*r),r*.811,'glow',n)
    for j in range(GLASS_RINGS):
        ri=(j+.04)*.129+.011
        ro=ri+.118
        rings=((ri,-.387),(ri+.021,-.376),(ro-.019,-.379),(ro,-.387))
        coords=[polar(y*r,x*r,k*tau/n) for x,y in rings for k in range(n)]
        for row in range(3):
            # Maintain outward facing normals on the annular glass.
            start=row*n
            faces=[(k,(k+1)%n,(k+1)%n+n,k+n) for k in range(n)]
            finish='glow'
            if row==0: finish='condenser'
            if row==2: finish='nickel'
            a.add(coords[start:start+2*n],faces,finish,row!=1)


def hood(a,name,r):
    """Thin double wall with crimped bead, discoloured retainer at TASK."""
    a.tube(-Y*(.454*r),-Y*(.116*r),r*.964,r*.843,'ink',36)
    a.tube(-Y*(.448*r),-Y*(.172*r),r*.986,r*.96,
           'ivory' if name in ('Inspect','Graze') else 'shoe',32)
    a.tube(-Y*(.421*r),-Y*(.347*r),r*.859,r*.803,'patch' if name=='Task' else 'nickel',36)
    skew=rotx(.017)@Y if name=='Inspect' else Y
    a.tube(-skew*(.168*r),-skew*(.104*r),r*.998,r*.831,'shoe',40)
    a.tube(-skew*(.134*r),-skew*(.101*r),r*1.003,r*.949,'patch' if name=='Task' else 'nickel',40)
    count=LOUVRES[name]
    for i in range(count):
        z=(i-(count-1)*.5)*1.63*r/(count+.36)
        # The ribbon's alignment baffle is deep to shade the limb camera.
        w=.267 if name=='Graze' else .185
        blade_y=-.239 if name=='Graze' else -.254
        a.box((0,blade_y*r,z),(2*math.sqrt((.857*r)**2-z*z),w*r,.031*r),'graphite',
              rotx(.044 if name!='Flood' else -.057))
    for k in SIDES:
        a.box((k*.303*r,-.270*r,0),(.019*r,.18*r,1.572*r),'ink')
    # Uneven flaked nickel on the rolled edge opposite the latch.
    for i in range(3 if name=='Task' else 1):
        arc(a,-skew*(.099*r),-skew,.975*r,.038*r,1.13+i*1.83,1.61+i*1.81,'etch',9)


def back_fins(a,name,r,length):
    """Folded conducting strips over the controller, gaps leading out of the pack."""
    step=REAR_STUDS[name]
    for i in range(step):
        turn=(i+.5)*tau/step
        screw(a,polar(-length-.002,.451*r,turn),-Y,.042*r)
    for k in range(12):
        ang=(k+.5)*tau/12
        u=X*cos(ang)+Z*sin(ang)
        q=Matrix.Rotation(-ang,3,'Y')
        if name=='Inspect' and k in (2,3):
            continue
        if k not in (0,5,6,11):
            a.box(-Y*(length*.885)+u*r*.697,(.19*r,length*.18,.053*r),'alloy',q)
            a.box(-Y*(length*.906)+u*r*.783,(.061*r,length*.144,.191*r),'ceramic',q)
    for i in range(3):
        a.box((0,-length-.002,-.195*r+i*.184*r),(.524*r,.015,.081*r),
              'graphite' if i!=0 else 'shoe')


def saddle(a,name,r,length):
    """Trunnion through the paired lugs of the hand-adjusted fixtures."""
    y=-length*(.709 if name!='Task' else .6)
    for sign in SIDES:
        d=X*sign
        a.axle(Y*y+.864*r*d,X,.259*r,.218*r,'shoe',20)
        a.axle(Y*y+.999*r*d,X,.123*r,.268*r,'graphite',20)
        aiming_screw(a,Y*y+1.076*r*d,d,.128*r,name=='Task' and sign>0)
        # Fork returns at the backplate, clear of the cartridge joint.
        a.bar(Y*y+1.006*r*d,-Y*length+1.006*r*d,.132*r,'alloy',.226*r)
        a.bar(-Y*length+1.006*r*d,-Y*(length+.094*r)+d*(.57*r),.141*r,'shoe',.171*r)
    a.box(-Y*(length+.092*r),(1.198*r,.134*r,.206*r),'shoe')


def visor_rubs(a,name,r):
    """Wear clustered by the dogs on the outer anodised sleeve."""
    if name not in ('Inspect','Task','Graze'):
        return
    start=1.42 if name=='Inspect' else .823
    # Exposed metal has shiny centres. The two broken lines are at different
    # longitudes on each replacement hood, always on the tool side.
    for j,(y,extent,delta,width) in enumerate(((-.242,.47,-.12,.046),
                                              (-.32,.26,-.036,.027),
                                              (-.34,.12,.22,.018))):
        coords=[]
        for k in range(12):
            u=k/11
            angle=start+delta+u*extent
            off=width*(.27+.16*cos(k*2.04-j))*sin(pi*u)**.42+.001
            axial=y+u*.018+.006*sin(1.2*k)
            for side in SIDES:
                coords.append(polar((axial+off*side)*r,.9867*r,angle))
        a.add(coords,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(11)],
              'etch' if j!=1 else 'nickel')


def latches(name,root,r):
    """Toggle dogs bridge the cartridge seam and hook the pressure ring."""
    a=Parts(name+'_Dogs',root)
    visor_rubs(a,name,r)
    dirs=(.24,pi-.29,pi+.73,tau-.63) if name=='Flood' else (.81,2.79,5.07)
    for i,ang in enumerate(dirs):
        direction=V((cos(ang),0,sin(ang)))
        q=Matrix.Rotation(-ang,3,'Y')
        # low bases, bent tabs, phosphate hinge blocks and safety roll pins
        center=direction*(.992*r)-Y*(.375*r)
        a.box(center,(r*.07,r*.256,r*.15),'graphite',q)
        a.box(center+direction*r*.043-Y*(r*.053),(.052*r,.213*r,.092*r),
              'shoe' if name=='Task' else 'ceramic',q)
        a.axle(center+direction*r*.037+Y*(r*.056),q@Z,r*.167,.043*r,'alloy',12)
        a.axle(center+direction*r*.037+Y*(r*.056),q@Z,r*.192,.019*r,'ink',10)
        if i==2:
            a.box(center+direction*r*.072-Y*r*.096,(r*.013,r*.051,r*.083),'patch',q)
    a.make(.0045*r,1)


def housing(name,root):
    """Beam origin just ahead of all metalwork."""
    length,r,*_=HEADS[name]
    a=Parts(name+'_Jacket',root)
    barrel(a,name,r,length)
    a.make(.010*r,2)
    a=Parts(name+'_Visor',root)
    hood(a,name,r)
    a.make(.005*r,1)
    a=Parts(name+'_Cooling',root)
    back_fins(a,name,r,length)
    if name!='Inspect':
        saddle(a,name,r,length)
    a.make(.005*r,1)
    latches(name,root,r)
    lamp(name,root)


def static_head(name,p,t):
    rot=orient(V(t)-V(p))
    root=obj(name+'_Axis',None,p,rot)
    housing(name,root)
    return V(p)-rot@Y*(HEADS[name][0]+.092*HEADS[name][1])


# Fixed installations at MAST and TASK_LAND


def harness(foot,top):
    a=Parts('Mast_feeder')
    jump=V((-.192,-.04,0))
    box=foot+jump+.38*Z
    junction(a,box,I)
    route=[box+.081*Z,box+.203*Z,foot+jump+.795*Z,foot+jump+1.79*Z,
           foot+jump+2.94*Z,foot+jump+3.87*Z,top+jump-.591*Z,top+jump-.169*Z,
           top+jump+.116*Z,top+V((-.103,-.016,.202)),top+V((.105,-.012,.182))]
    for s in SIDES:
        pts=catmull([p+Y*.014*s+X*.009*sin(i*2+1) for i,p in enumerate(route)])
        run(a,pts,.014 if s>0 else .011,'braid' if s>0 else 'rubber')
    for i in (1,2,3,4,5,6,7):
        p=route[i]+X*.009*sin(i*2+1)
        a.axle(p,Z,.047,.037,'patch' if i in (1,6) else 'shoe',12)
        if i in (1,6):
            # Stable tabs and two uneven patches worn through the brown wrap.
            a.box(p-.038*X,(.012,.045,.032),'graphite')
            a.bar(p-.045*X-.014*Y,p-.046*X+.022*Y+.009*Z,.008,'nickel')
            a.bar(p-.045*X-.006*Y-.009*Z,p-.045*X+.012*Y-.004*Z,.005,'alloy')
        a.bar(p,p+(.108*X+.036*Y),.028,'alloy')
    a.make(.002,1)


def mast_joints(foot,top):
    """Swaged sleeves and socket blocks. Two splice courses only."""
    a=Parts('Splice_plates')
    for i in range(MAST_STRUTS):
        off=rotz(tau*i/MAST_STRUTS)@(-X*.155)
        for j in range(BAYS+1):
            p=foot.lerp(top,j/BAYS)+off
            coat='ceramic' if (j,i) in ((1,0),(4,2),(2,2),(5,1)) else 'shoe'
            a.axle(p,Z,.114,.045,coat,16)
            if j in (2,5):
                a.axle(p+.061*Z,Z,.029,.047,'alloy')
                a.axle(p-.031*Z,Z,.032,.046,'nickel',16)
                a.axle(p+.092*Z,Z,.042,.036,
                       'patch' if i==0 else 'graphite',16)
                a.box(p+off*.236,(.033,.061,.09),'shoe',rotz(tau*i/MAST_STRUTS))
        a.axle(foot+off+.149*Z,Z,.174,.056,'alloy',16,r2=.045)
        a.axle(foot+off+.211*Z,Z,.041,.049,'graphite',16)
        a.axle(top+off-.147*Z,Z,.171,.051,'ceramic',16)
        a.cyl(foot+.090*Z+off*.335,foot+off+.23*Z,.029,'ceramic',12)
    a.axle(top-.115*Z,Z,.037,.221,'graphite',20)
    a.axle(top-.078*Z,Z,.048,.217,'alloy',20)
    a.axle(top+.083*Z,Z,.055,.198,'ceramic',20)
    a.axle(top+.108*Z,Z,.031,.176,'shoe',16)
    a.axle(top+.137*Z,Z,.035,.129,'alloy',16)
    a.make(.003,1)


def head_service(top):
    """Paired feed terminators and the small crossover at the twin head."""
    a=Parts('Splitter')
    split=top+V((.083,-.027,.178))
    a.box(split,(.17,.166,.158),'graphite')
    a.box(split+.084*Z,(.179,.175,.028),'shoe')
    a.box(split+.093*Z-.006*X,(.132,.146,.022),'ceramic')
    a.axle(split-.083*X,X,.037,.045,'nickel',8)
    for j in SIDES:
        for k in SIDES:
            screw(a,split+.061*X*j+.055*Y*k+.103*Z,Z,.011)
    for name,p,t,side in (('Flood',base.FLOOD_LENS,base.FLOOD_AIM,1),
                          ('Graze',base.LINE_LENS,base.LINE_AIM,-1)):
        q=orient(V(t)-V(p))
        r=HEADS[name][1]
        landing=V(p)-q@Y*HEADS[name][0]+q@X*side*(.415*r)+q@Z*(.234*r)
        direction=-side*Y
        src=split+direction*.069-.019*Z
        a.cyl(src,src+.071*direction,.031,'shoe',12)
        a.cyl(src+.029*direction,src+.055*direction,.039,'nickel',6)
        a.cyl(landing+.009*q.col[1],landing-.053*q.col[1],.026,'ink',12)
        a.cyl(landing-.027*q.col[1],landing-.015*q.col[1],.029,'sleeve',8)
        route=[src+.055*direction,src+.136*direction,src+.211*direction+.031*Z+.059*X,
               landing-.089*q.col[1],landing-.04*q.col[1]]
        run(a,catmull(route),.017,'braid' if side==1 else 'rubber',12)
    a.make(.002,1)


def spreaders(foot,top):
    """Folded gussets take the load at the top splice and at the lifting point."""
    a=Parts('Folded_webs')
    for idx,z,coat in ((0,1,'shoe'),(2,2,'alloy'),(0,4,'ceramic'),(0,5,'alloy'),
                       (1,5,'shoe'),(2,5,'ceramic')):
        edge=rotz(tau*idx/MAST_STRUTS)@(-X*.155)
        neighbor=rotz(tau/MAST_STRUTS)@edge
        corner=foot.lerp(top,z/BAYS)+edge
        d=(neighbor-edge).normalized()
        normal=d.cross(Z)
        # Three-sided pressing, folded edges except where the diagonal lands.
        r=1 if z in (1,4) else -1
        points=[corner+.038*normal,corner+.038*normal+d*.157,
                corner+.038*normal+Z*(r*.207)]
        faces=[(0,2,1),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)]
        a.add(points+[v+normal*.010 for v in points],
              faces if r>0 else [f[::-1] for f in faces],coat)
        a.bar(points[1],points[2],.019,'ceramic',.029)
        a.bar(points[0]+Z*(r*.028),points[1]+Z*(r*.027),.012,'shoe',.057)
        for off in (.037,.101):
            screw(a,points[0]+d*off+Z*.03*r+normal*.011,normal,.01)
    # Folding stays for the heavy end and a narrow heat strap on the spare side.
    cross=top+.006*Z-.058*X
    a.bar(cross-.19*Y,top-.32*Z-.116*X,.037,'alloy',.052)
    a.bar(cross+.193*Y,top-.32*Z-.116*X,.037,'ceramic',.052)
    a.box(top-.155*X-.29*Z,(.108,.12,.077),'shoe')
    run(a,catmull([top-.159*X-.317*Z,top-.247*X-.289*Z,
                  top-.30*X-.177*Z+.014*Y,top-.284*X+.045*Z+.029*Y,
                  top-.132*X+.081*Z+.066*Y]),.015,'braid',12)
    a.make(.002,1)


def sunshield(top):
    """Cut and folded lower skirts on the controller. The gap passes the loom."""
    a=Parts('Insolation_screens')
    for j in SIDES:
        u=(X+.081*Z).normalized()
        v=(Y+.254*j*Z).normalized()
        n=u.cross(v).normalized()
        mid=top+V((-.025,j*.231,-.136))
        # pre-bent 7 mm panel and the angle at its free edge
        outline=[(-.153,-.073),(.198,-.073),(.217,.044),(.146,.112),
                 (-.130,.112),(-.176,.062)]
        if j==-1: outline.reverse()
        p=[mid+x*u+y*j*v for x,y in outline]
        m=len(p)
        a.add(p+[x+n*.007 for x in p],
              [tuple(reversed(range(m))),tuple(range(m,m*2))]+[
                  (i,(i+1)%m,m+(i+1)%m,m+i) for i in range(m)],
              'ceramic' if j==1 else 'alloy')
        a.bar(mid+v*(.107*j)-.131*u,mid+v*(.107*j)+.146*u,.015,'shoe',.032)
        for x in (-.097,.095):
            end=mid+.027*j*v+x*u
            a.bar(end,top+.145*j*Y-.009*Z+x*.64*X,.029,'shoe',.021)
            screw(a,end,-n,.014)
    a.make(.002,1)


def task_mount():
    a=Parts('Task_stalk')
    c=static_head('Task',base.TASK,base.TASK_AIM)
    land=V(base.TASK_LAND)
    flange(a,land,Z,.155)
    q=orient(V(base.TASK_AIM)-V(base.TASK))
    end=c-q@Y*.064
    knuckle=V((end.x,end.y,land.z+.127))
    a.bar(land+.059*Z,knuckle,.062,'alloy',.084)
    a.bar(knuckle,end,.068,'shoe')
    a.bar(end,c,.055,'alloy')
    a.axle(knuckle,q@X,.106,.055,'graphite',16)
    a.axle(knuckle,q@X,.114,.033,'nickel',12)
    a.axle(land+.061*Z,Z,.034,.061,'graphite',24)
    box=land+V((-.245,.021,.098))
    junction(a,box,I,s=.57)
    a.bar(box,land+.035*Z,.053,'shoe')
    end=V(base.TASK)-q@Y*HEADS['Task'][0]+q@Z*.073
    a.cyl(end-q@Y*.055,end+q@Y*.006,.031,'graphite',12)
    a.cyl(end-q@Y*.018,end,.036,'alloy',6)
    route=[box+.071*Y,box+.108*Y,box+V((-.117,.128,.013)),box+V((-.23,.063,.091)),
           box+V((-.268,-.153,.208)),end-q@Y*.089,end]
    for s in SIDES:
        run(a,catmull([p+Z*.011*s for p in route]),.009,'braid' if s<0 else 'graphite')
    for i in (1,5):
        a.axle(route[i],route[i+1]-route[i-1],.026,.023,'shoe')
    a.make(.003,1)


def fixed():
    foot,top=V(base.MAST),V(base.FLOOD)
    a=Parts('Open_mast')
    flange(a,foot,Z,.283)
    for i in range(MAST_STRUTS):
        off=V((.155*cos(i*tau/MAST_STRUTS+pi),.155*sin(i*tau/MAST_STRUTS+pi),0))
        tip=rotz(tau/MAST_STRUTS)@off
        a.cyl(foot+off,top+off,.032,'ceramic' if i==1 else 'alloy',16)
        for j in range(BAYS):
            p=foot.lerp(top,j/BAYS)
            d=(top-foot)/BAYS
            a.cyl(p+off,p+tip,.019,'shoe',10)
            left,right=(off,tip) if (j+i)%2 else (tip,off)
            a.cyl(p+left,p+right+d,.015,'ceramic' if (j+i)%3 else 'shoe',12)
    a.axle(top,Z,.19,.203,'shoe',12)
    for name,p,t in (('Flood',base.FLOOD_LENS,base.FLOOD_AIM),
                     ('Graze',base.LINE_LENS,base.LINE_AIM)):
        c=static_head(name,p,t)
        a.bar(top+.061*Z,c,.108,'graphite')
    a.make(.003,1)
    harness(foot,top)
    head_service(top)
    mast_joints(foot,top)
    spreaders(foot,top)
    sunshield(top)
    task_mount()


# Elevation stage and compensating cable carrier


def sector(g):
    """A faster coaxial carrier feeds the wire clear of the turning head."""
    return 1.42*pitch(g) + radians(27)


def boot(a,basept,direction):
    """Bonded terminal and sharp hex nut under a crushed fluoroelastomer boot."""
    p=V(basept)
    d=V(direction)
    for off,end,r,m,n in ((-.012,.027,.072,'ink',18),(.026,.052,.068,'nickel',6),
                          (.051,.074,.064,'alloy',22),(.072,.170,.053,'rubber',16),
                          (.168,.195,.045,'graphite',22)):
        a.cyl(p+off*d,p+end*d,r,m,n)
    for i in range(5):
        rho=.062-.0032*i+.002*sin(4.1*i)
        center=p+(.082+.019*i)*d+.0012*X*sin(i*2)
        a.axle(center,d+.052*Z*sin(3.8*i),.012,rho,'phenolic' if i==0 else 'ink',22,r2=rho-.004)
    a.axle(p+d*.177,d,.015,.048,'nickel',18)


def flex_points(g):
    """Two tangent cubic spans. Solve reach for constant length then re-sample by arc.
    The bight rises and rolls around the line of its terminals as the sector unwinds.
    """
    q=AZ@rotx(sector(g))
    end=PIVOT+q@FERRULE
    t=max(-.018,min(1.,(sector(g)-sector(1))/(sector(base.STOP)-sector(1))))
    lift=1-(1-t)**3.30
    v0=np.array(ANCHOR)
    v1=v0+np.array((-.026,.725,.018))
    v6=np.array(end)
    v5=v6+(.560-.120*t)*np.array(q@Y)
    normal=np.array((-.206-.054*t,-.02-.128*t,.649-.208*t))
    s=np.linspace(0,1,161)[:,None]
    w=(1-s)**3,3*s*(1-s)**2,3*s*s*(1-s),s**3
    lo,hi=.60,2.25
    for _ in range(19):
        reach=.5*(lo+hi)
        v3=np.array(PIVOT)+np.array((-.536+.034*t,reach,.061+.598*lift-.010*t*t))
        u=w[0]*v0+w[1]*v1+w[2]*(v3+normal)+w[3]*v3
        v=w[0]*v3+w[1]*(v3-normal)+w[2]*v5+w[3]*v6
        points=np.concatenate([u[:-1],v])
        arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
        if arc[-1]>CABLE_LENGTH: hi=reach
        else: lo=reach
    return [V(p) for p in np.stack([np.interp(np.linspace(0,arc[-1],CABLE_STEPS+1),arc,x)
                                    for x in points.T],axis=1)]


def flex_skin(g):
    pts=flex_points(g)
    axes=transport(pts)
    uv=np.array(axes)
    angle=np.arange(CABLE_SIDES)[None,:]*tau/CABLE_SIDES
    distance=np.linspace(0,CABLE_LENGTH,CABLE_STEPS+1)[:,None]
    # The opposing lays cross proud. A later woven sleeve covers a damaged section.
    phase=distance*tau/CROSSING_PITCH
    radius=.0358+.00215*np.cos(STRANDS*angle+phase)+.00135*np.cos(STRANDS*angle-phase)
    radius+=.00068*np.sin(phase*2-angle)+.00032*np.sin(phase+3*angle)
    radius=np.where((distance>.90)&(distance<1.16),.042+.00122*np.sin(phase*1.5+angle),radius)
    for mm in (.91,1.15):
        radius=np.where(abs(distance-mm)<.015,.0465,radius)
    verts=np.array(pts)[:,None,:]+(np.cos(angle)[:,:,None]*uv[:,0,None,:]+
                               np.sin(angle)[:,:,None]*uv[:,1,None,:])*radius[:,:,None]
    verts += np.array(pts)[:,None,:]-verts.mean(axis=1,keepdims=True)
    return verts.reshape(-1,3)


def thread_crossings(mesh):
    """Smooth albedo between strands, partly darkening each underpass."""
    x=np.linspace(0,CABLE_LENGTH,CABLE_STEPS+1)[:,None]
    phi=tau*x/CROSSING_PITCH
    a=tau*np.arange(CABLE_SIDES)[None,:]/CABLE_SIDES
    left=np.cos(STRANDS*a+phi)
    right=np.cos(STRANDS*a-phi)
    weave=.5+.5*np.sin(2*a)*np.sin(.5*phi)
    strength=.81+.395*(left*weave+right*(1-weave))+.088*np.cos(3*a+.472*phi)
    attribute=mesh.attributes.new(PREFIX+'Crossings','FLOAT','POINT')
    attribute.data.foreach_set('value',np.ascontiguousarray(strength,np.float32).ravel())


def flex_lead():
    """Bake absolute poses. The only animated property on the mesh is eval_time."""
    a=Parts('Braided_DC_return')
    n=CABLE_SIDES
    a.v=flex_skin(LOOM_FRAMES[0]).tolist()
    for i in range(CABLE_STEPS):
        pos=(i+.5)*CABLE_LENGTH/CABLE_STEPS
        for j in range(n):
            k=(j+1)%n
            a.f.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
            a.s.append(True)
            m='twill'
            if .90<pos<1.16:
                m='patch' if ((pos*17+(j+.5)/n)%1)<.17 else 'sleeve'
            if min(abs(pos-.91),abs(pos-1.15))<.015: m='graphite'
            a.m.append(m)
    ob=a.make()
    thread_crossings(ob.data)
    ob['length_metres']=CABLE_LENGTH
    ob.shape_key_add(name='Basis',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=PREFIX+'Loom'
    keys.use_relative=False
    for i,g in enumerate(LOOM_FRAMES):
        if i:
            block=ob.shape_key_add(name='Pose_%03d'%g,from_mix=False)
            block.data.foreach_set('co',np.ascontiguousarray(flex_skin(g),np.float32).ravel())
        block=keys.key_blocks[-1]
        block.interpolation='KEY_CATMULL_ROM'
        keys.eval_time=block.frame
        keys.keyframe_insert('eval_time',frame=g)
    for fc in keys.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation='LINEAR'


def gearcases(yaw):
    """Twin bearing cheeks. The outboard cable carrier turns on the pressure seal,
    the elevation motor is serviced from the opposite side."""
    a=Parts('Harmonic_drives',yaw)
    for s in SIDES:
        hand=s*X
        a.axle(.267*hand,X,.069,.115,'shoe',24)
        a.axle(.263*hand,X,.019,.126,'alloy',32)
        a.axle(.271*hand,X,.009,.127,'ink',32)
        a.axle(.354*hand,X,.056,.148,'shoe',32)
        a.axle(.388*hand,X,.024,.146,'ceramic',32)
        a.axle(.402*hand,X,.009,.142,'ink',32)
        # Raised webs, long lands and a short bent tag beside the travel stop.
        for k in SIDES:
            a.bar(.365*hand+.061*Y*k+.078*Z,
                  .368*hand+Y*(.059+k*.065)+.43*Z,.044,'alloy',.023)
        a.box(.385*hand+.039*Y+.271*Z,(.016,.116,.208),'graphite',rotx(-.141))
        a.box(.393*hand+.047*Y+.345*Z,(.011,.09,.036),'patch',rotx(-.141))
        a.box(.395*hand+.047*Y+.345*Z,(.012,.055,.009),'rubber',rotx(-.141))
        screw(a,.388*hand+.028*Y+.195*Z,hand,.016)
        screw(a,.388*hand+.066*Y+.402*Z,hand,.016)
        for i in range(ELEVATION_BOLTS):
            vec=rotx((i+.17)*tau/ELEVATION_BOLTS)@Y
            screw(a,.416*hand+vec*.115,hand,.013)
    # A long thin keeper cap over the cable gland, paler at the free end.
    # Its shoulder gives the west arm a facet visible high over the dock.
    a.box(-.258*X+.069*Y+.486*Z,(.178,.115,.073),'alloy',rotx(.07))
    a.box(-.258*X+.074*Y+.522*Z,(.159,.119,.023),'ceramic',rotx(.07))
    a.box(-.252*X+.076*Y+.536*Z,(.083,.039,.004),'ink',rotx(.07))
    for s in SIDES:
        screw(a,-.26*X+.068*Y+.532*Z+.061*X*s,Z,.013)
    # Dry gearbox cover. Small bolt heads sit down inside the raised edge.
    a.tube(.467*X,.482*X,.099,.088,'alloy',24)
    a.axle(.483*X,X,.009,.038,'ink',12)
    a.axle(.49*X,X,.012,.027,'nickel',6)
    for k in range(9):
        ang=.17+k*.281
        q=rotx(ang)
        a.box(-.427*X+.127*(q@Y),(.003,.014 if k%4==0 else .008,.004),
              'ink',q)
    a.make(.002,1)
    a=Parts('Azimuth_gearhead')
    h=PIVOT+Z*.541
    a.axle(h,Z,.027,.167,'ink',32)
    a.axle(h+.036*Z,Z,.023,.156,'alloy',32)
    a.axle(h+.052*Z,Z,.009,.16,'graphite',32)
    for i in range(9):
        vec=rotz((.27+i)*tau/9)@X
        a.axle(h+.145*vec+.021*Z,Z,.034,.018,'shoe',6)
    # The encoder sits behind the azimuth motor and feeds into its side.
    a.box(h+AZ@V((.135,-.124,.009)),(.095,.151,.096),'graphite',AZ)
    a.box(h+AZ@V((.136,-.198,.009)),(.103,.021,.102),'ceramic',AZ)
    a.make(.003,1)


def clamp_jacket(axis):
    """The two cheeks rotate inboard of the trunnions with the tilting head."""
    a=Parts('Shell_rails',axis)
    for sign in SIDES:
        d=sign*X
        a.axle(.213*d,X,.036,.121,'graphite',24)
        a.axle(.227*d,X,.023,.131,'alloy',24)
        a.box(.204*d-.122*Y,(.063,.205,.132),'ceramic')
        for dz in SIDES:
            screw(a,d*.235-Y*.187+Z*.039*dz,d,.014)
        a.box(.236*d-.143*Y,(.006,.062,.084),'shoe')
        a.box(.240*d-.142*Y,(.004,.022,.062),'ink')
    # Bonded bale supporting a replaced shield on the outer quarter, with two
    # folded returns. Keeping the underside pale makes the pitch change readable.
    rot=Matrix.Rotation(.418,3,'Y')
    for x in SIDES:
        a.box(rot@V((x*.066,.029,-.207)),(.026,.359,.047),'alloy',rot)
    a.box(rot@V((0,.020,-.225)),(.132,.337,.019),'graphite',rot)
    a.box(rot@V((0,.020,-.237)),(.128,.326,.013),'ceramic',rot)
    a.box(rot@V((0,.066,-.245)),(.101,.046,.004),'ink',rot)
    a.box(rot@V((0,.106,-.246)),(.061,.016,.004),'etch',rot)
    for x in SIDES:
        for y in (-.123,.153):
            screw(a,rot@V((x*.041,y,-.241)),rot@(-Z),.012)
    a.make(.0025,1)


def takeup(yaw):
    feed=obj('Takeup_sector',parent=yaw)
    for g in GIMBAL_FRAMES:
        feed.rotation_euler.x=sector(g)
        feed.keyframe_insert('rotation_euler',index=0,frame=g)
    a=Parts('Power_gland',feed)
    a.axle(-.467*X,X,.076,.093,'shoe',24)
    a.box(SPOOL+.025*Y,(.122,.119,.133),'graphite')
    a.axle(SPOOL-.062*X,X,.017,.061,'alloy',20)
    a.axle(SPOOL-.074*X,X,.019,.042,'shoe',12)
    a.axle(SPOOL-.085*X,X,.008,.023,'nickel',6)
    a.box(SPOOL-.09*X+.012*Y,(.005,.054,.009),'patch',rotx(.28))
    boot(a,SPOOL+.078*Y,Y)
    a.make(.0025)
    flex_lead()


def tracking():
    land=V(base.INSPECT_LAND)
    a=Parts('Control')
    flange(a,land,-Z,.179)
    shear_tabs(a,land)
    # Boxed cantilever and a shallow azimuth bearing directly under the rail.
    top=PIVOT+.641*Z
    a.bar(land-.086*Z,top,.113,'alloy',.171)
    a.bar(land-.117*Z,top-.096*Z,.071,'graphite',.11)
    a.cyl(top-.073*Z,top+.029*Z,.144,'graphite',24)
    a.cyl(top-.104*Z,top-.067*Z,.161,'shoe',24)
    a.cyl(top-.133*Z,top-.100*Z,.126,'nickel',24)
    a.bar(land-.058*Z,BOX_C,.09,'shoe')
    junction(a,BOX_C,I,repair=True)
    boot(a,BOX_C+.155*Y,Y)
    a.make(.003,1)
    yaw=obj('Bearing',None,PIVOT,AZ)
    a=Parts('Yoke',yaw)
    a.box((0,.062,.473),(.756,.143,.082),'shoe')
    a.axle(.509*Z,Z,.034,.116,'graphite',24)
    for s in SIDES:
        a.box((s*.341,.033,.224),(.082,.148,.508),'shoe')
        a.axle(s*.303*X,X,.222,.101,'graphite')
        a.axle(s*.398*X,X,.055,.137,'alloy',24)
        a.axle(s*.419*X,X,.031,.084,'ink')
    witness(a,-.4261*X,-X,.136)
    a.axle(.431*X,X,.065,.120,'graphite')
    a.axle(.467*X,X,.022,.088,'shoe')
    a.axle(.477*X,X,.014,.051,'alloy')
    a.make(.006)
    gearcases(yaw)
    axis=obj('Tilt',parent=yaw)
    for g in GIMBAL_FRAMES:
        axis.rotation_euler.x=pitch(g)
        axis.keyframe_insert('rotation_euler',index=0,frame=g)
    housing('Inspect',obj('Inspect_Axis',None,THROW*Y,I,axis))
    clamp_jacket(axis)
    takeup(yaw)


# Assembly


def build():
    """Create independent hardware, four emitters and global-time motion."""
    global COL,MAT
    COL=bpy.data.collections.new('OPTICS')
    bpy.context.scene.collection.children.link(COL)
    MAT=materials()
    with base.timeline():
        fixed()
        tracking()
