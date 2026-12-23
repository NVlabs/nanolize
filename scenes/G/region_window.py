"""Eagle • fixed panes, bar and high descent camera. LM metres, scene G keys.
The four optical paths are single thin coated surfaces. No duplicated scenery.
Build additions in LM space, or in the fixture frames described below.
"""
from math import sin,cos,pi,exp,radians

import bpy
from mathutils import Vector as V, Matrix, Quaternion
import base, shared
import region_window_rim as rims
import region_window_cord as cord
import region_window_optics as optics
import region_window_wear as wear
import region_window_metal as metal
from region_window_form import turn,spindle
from region_window_motion import SAMPLES,kick,response

SEED=1023305
NUTS_PER_SIDE=12
CLAMP_SCREWS=4
INBOARD_TURNS, OUTBOARD_TURNS=30,41
LEAD_RADIUS=.0034
COIL_RADIUS=.0117
TURN_STEPS=42
BAR_A,BAR_B=map(V,base.LM_BAR)
DAC=V(base.DAC)
UP=V((0,0,1))
AFT=V((0,1,0))
IN=V((1,0,0))

def find(parent,tag):
    return next(o for o in parent.children if o.name.endswith('.'+tag))

def erase(*objs):
    data=set(o.data for o in objs if o.data)
    bpy.data.batch_remove(ids=tuple(objs))
    bpy.data.batch_remove(ids=tuple(d for d in data if not d.users))

def palette(k):
    return dict(
        frame=k.mat('Satin edge enamel','515450',.33,.46,noise=115,bump=.00011),
        hardware=k.mat('Blued socket steel','494A46',.64,.38,noise=215,bump=.000027),
        black=k.mat('Graphite enamel','27292C',.29,.45,noise=171,bump=.000067),
        rubber=k.mat('Neoprene','1A1A19',.035,.49,noise=280,bump=.000052),
        alloy=k.mat('Satin Dural','9EA09A',.78,.305,noise=169,bump=.000029),
        nickel=k.mat('Burnish',shared.DURAL,.93,.21,noise=262,bump=.000011),
        lead=k.mat('Red vinyl','A34C45',.04,.307,noise=225,bump=.000032),
        tape=k.mat('Lacing tape','C1B49B',.07,.57,noise=480,bump=.000087),
        body=k.mat('Brown grey lacquer','615F57',.27,.45,noise=206,bump=.000043),
        case=k.mat('Magnesium casting','84847B',.36,.412,noise=210,bump=.000063),
        flock=k.mat('Black velvet','17181A',.015,.85,noise=493,bump=.000102),
        optic=k.mat('Coated objective','141F29',.46,.075),
        roller=k.mat('Glossy roller','242428',.78,.172,noise=221,bump=.000017))

def normal(v):
    a,b,c=map(V,v)
    n=(b-a).cross(c-a).normalized()
    return n if n.y>0 else -n

def basis(y):
    x=y.cross(UP).normalized()
    return Matrix((x,y,x.cross(y))).transposed().to_quaternion()

def frame(k,m,win,s):
    rim=rims.Rim(s)
    optics.coat(win,rim)
    optics.scale(k,win,rim)
    erase(*(find(win,name) for name in ('Frame','Seal','Wire','Heater','Heater.001')))
    rims.seals(k,m,win,rim)
    rims.captives(k,m,win,rim,NUTS_PER_SIDE,SEED)
    rims.returns(k,m,win,rim,SEED)
    rims.fence(k,m,win,rim)

def roller(k,m,win,n):
    _,b,c=map(V,base.PANE_R)
    d=(c-b).normalized()
    out=d.cross(n)
    a=b.lerp(c,.092)+out*.032+n*.087
    z=b.lerp(c,.793)+out*.032+n*.087
    k.rod('Shade roller',a,z,.022,m['roller'],win,n=72)
    k.rod('Hem',a+out*.017+n*.014,z+out*.017+n*.014,.0012,m['rubber'],win,n=10)
    for p,s in ((a,1),(z,-1)):
        q=Matrix((d*s,-out*s,n)).transposed().to_quaternion()
        k.box('Roller fork',p-n*.028,(.017,.034,.055),m['hardware'],win,q,.0036)
        turn(k,m,'Roller bushing',p,d*s,[(-14,20,'black'),(-13.6,22,'black'),
            (-12.3,23.7,'black'),(-10.4,24,'black'),(8,24,'black'),
            (10,23.8,'black'),(11,23.1,'black'),(11.5,22.4,'black')],win,44)
        turn(k,m,'Polished roller shoulder',p,d*s,[(11.4,22.5,'alloy'),(12,23,'nickel'),
            (14.1,23,'nickel'),(14.9,22.81,'nickel'),(15.4,22.15,'alloy')],win,56)
        k.rod('Roller axle',p-d*s*.018,p,.0067,m['black'],win,n=8)
    strap=a+d*.043
    k.rod('Pull tape anchor',strap,strap+d*.014,.0227,m['tape'],win,n=48)

def sleeve_surface(k,m):
    """Dark moulded sheath with a slightly shinier and flatter lower face.
    Its contact attribute is tied to the squeeze in the actual cross section."""
    mat=k.mat('Hand formed rubber','343331',.046,.395,noise=137,bump=.000076)
    m['sheath']=mat
    bs=mat.node_tree.nodes['Principled BSDF']
    bs.inputs['Coat Weight'].default_value=.16
    bs.inputs['Coat Roughness'].default_value=.236
    tree=mat.node_tree
    att=tree.nodes.new('ShaderNodeAttribute')
    att.attribute_name='contact'
    att.location=(-782,-440)
    amp=tree.nodes.new('ShaderNodeMath')
    amp.operation='MULTIPLY'
    amp.inputs[1].default_value=.19
    tree.links.new(att.outputs['Fac'],amp.inputs[0])
    amp.location=(-542,-440)
    rough=tree.nodes.new('ShaderNodeMath')
    rough.location=(-302,-350)
    rough.operation='SUBTRACT'
    lk=tree.links.new
    lk(bs.inputs['Roughness'].links[0].from_socket,rough.inputs[0])
    lk(amp.outputs[0],rough.inputs[1])
    lk(rough.outputs[0],bs.inputs['Roughness'])
    m['seatline']=k.mat('Rubbed underside','AEACA5',.99,.145,noise=193,bump=.000014)
    m['shaft']=k.mat('Oxidised aluminum','61615E',.68,.38,noise=74,bump=.000038)
    m['cuff']=k.mat('Gunmetal','444844',.54,.365,noise=185,bump=.000053)
    m['stain']=k.mat('Old locking varnish','80391F',.32,.42,noise=178,bump=.000066)

def form_grip(k,m,o,parent):
    """Flats are thumb and finger wear. The worn underside catches the moving
    grey from the window at a grazing angle. Local Z is the bar axis."""
    d=BAR_B-BAR_A
    u=d.normalized()
    x=u.cross(UP).normalized()
    y=u.cross(x)
    length=d.length*.68
    # Rounded lip at either end and two shallow changes at the moulded bead.
    lips=[(0,13.65),(.16,14.29),(.57,14.98),(1.2,15.38),(2.4,15.52),
          (5.65,15.48),(6.2,15.35),(6.44,15.23),(6.66,15.05),(7.5,15.02),
          (8.58,15.11),(9.2,15.09),(10.2,15.)]
    zmm=length*1000
    cuts=lips+[(12+i*(zmm-24)/104,15.) for i in range(105)]+[(zmm-z,r) for z,r in reversed(lips)]
    phi=sorted([i*360/96 for i in range(96) if not 38<i*360/96<68]+
               [38.,40.,41.8,42.5,43.2,43.7,44.,44.4,45.,47.,50.,53.,
                56.,59.,61.,61.6,62.,62.3,62.65,63.,63.5,64.,65.5,67.5])
    vertices,faces,values,slots=[],[],[],[]
    n=len(phi)
    for j,(t,r) in enumerate(cuts):
        for i,ang in enumerate(phi):
            a=radians(ang)
            # Pressure burnishing ends smoothly, at hand rather than noise scale.
            finger=sum(exp(-((t-ctr)/w)**2) for ctr,w in ((37,13),(69,17),(102,15)))
            load=(.54*exp(-((t-83)/54)**2)+.55*finger)*(.6+.4*cos(a-1.17))
            load+=.44*exp(-((t-260)/42)**2)*(.5+.5*cos(a-.64))
            load*=base.smooth(min(t,zmm-t)/9.)
            runout=.039*sin(1.1*a+.078*t)+.028*sin(.133*t+3*a)
            rr=r-.203*load+runout
            # Former sliding camera shoe wore through the bottom land.
            # Keep this face planar enough for a true moving lunar reflection.
            if 42.3<ang<63.7:
                w=base.smooth(min(t,zmm-t)/12.)
                w*=base.smooth((10.7-abs(ang-53.))*.85)
                rr=rr*(1-w)+w*((r-.102)*cos(radians(10.))/cos(a-radians(53.))-.054*load+.5*runout)
            h=(.001*rr)
            vertices.append((h*cos(a),h*sin(a),.001*(t-zmm/2)))
            values.append(min(load,1.))
            if j:
                b=(j-1)*n+i
                c=(j-1)*n+((i+1)%n)
                faces.append((b,c,c+n,b+n))
                slots.append(1 if 44.<=ang<62. and 12.<t<zmm-12. else 0)
    faces.extend((tuple(reversed(range(n))),tuple(range(len(vertices)-n,len(vertices)))))
    slots.extend((0,0))
    data=k._geo('Grip',vertices,faces,m['sheath'],True)
    data.materials.append(m['seatline'])
    data.polygons.foreach_set('material_index',slots)
    data.polygons[-1].use_smooth=data.polygons[-2].use_smooth=False
    att=data.attributes.new('contact','FLOAT','POINT')
    att.data.foreach_set('value',values)
    o.data=data
    o.parent=parent
    o.rotation_mode='QUATERNION'
    o.rotation_quaternion=Matrix((x,y,u)).transposed().to_quaternion()
    # Keep the nominal sleeve length and position of shared.lm_window.
    for a,s in ((.17,1),(.85,-1)):
        p=BAR_A+d*a
        turn(k,m,'Sheath ferrule',p,u*s,[(-7.76,12.25,'cuff'),(-7.57,12.59,'cuff'),
            (-7.2,12.63,'cuff'),(-5.94,12.7,'toe'),(-5.62,13.45,'cuff'),
            (-5.17,14.32,'cuff'),(-4.62,14.61,'brushed'),(-4.16,14.64,'cuff'),
            (-2.64,14.68,'cuff'),(-2.46,14.72,'cuff'),(-1.81,14.98,'cuff'),
            (-1.1,15.03,'cuff'),(-.41,14.77,'toe'),(.15,14.12,'toe')],parent,52)
        turn(k,m,'Crimp seat',p,u*s,[(-8.96,12.12,'alloy'),(-8.71,12.69,'alloy'),
            (-7.99,12.71,'alloy'),(-7.7,12.31,'black')],parent,52)
        # A blind transverse staking hole, dark where the die touches.
        v=(x*.8+y*.6)
        k.rod('Staked dimple',p-u*s*.0037+v*.0144,p-u*s*.0037+v*.01484,.00095,m['toe'],parent,n=12)

def socket(k,m,win,truss,n,p,side):
    """Pinned bar end on the window rebate. Bushings follow the bar inside the cup."""
    d=(BAR_B-BAR_A).normalized()*side
    facing=d.cross(UP).normalized()*side
    theta=radians(-15 if side==1 else 9)
    outward=Quaternion(d,theta)@facing
    # A cast, tapered pedestal matching the two unequal offsets from the glass.
    h=.067 if side>0 else .026
    off=V((.006,-.003,-.001)) if side>0 else V((.003,.003,-.005))
    foot=p-n*h+off
    plane=n.cross(UP).normalized()
    q=Matrix((plane,n.cross(plane),n)).transposed().to_quaternion()
    k.box('Foot',foot,(.027,.052,.010),m['cuff'],win,q,.0034)
    k.rod('Bearing support',foot,p,.016,m['frame'],win,n=30,r2=.014)
    for sign in (-1,1):
        c=foot+n.cross(plane)*(.019*sign)+n*.005
        k.rod('Pedestal bolt',c,c+n*.0026,.004,m['nut'],win,n=6)
    turn(k,m,'Bar socket',p,d,[(-13.6,15,'frame'),(-13.3,16.55,'frame'),
        (-12.5,17.8,'frame'),(-11.7,18.32,'frame'),(-10.33,18.64,'frame'),
        (-8.49,18.65,'frame'),(-7.4,18.4,'frame'),(-3.1,18.35,'frame'),
        (6.8,18.36,'frame'),(7.62,18.41,'frame'),(8.55,19.1,'frame'),
        (9.75,19.48,'frame'),(14.6,19.49,'frame'),(15.58,19.33,'brushed'),
        (16.3,18.86,'frame'),(16.9,18.19,'frame'),(17.12,17.53,'frame'),
        (17.15,16.08,'toe'),(16.85,15.25,'toe'),(15.6,14.89,'toe')],win,64)
    turn(k,m,'Bar collar',p,d,[(16.1,16.24,'cuff'),(17.57,16.4,'cuff'),
        (18.84,16.22,'cuff'),(19.26,15.93,'toe'),(19.43,15.95,'toe'),
        (19.66,16.1,'alloy'),(19.93,16.16,'alloy'),(20.34,16.26,'alloy'),
        (21.32,16.24,'alloy'),(21.93,15.6,'cuff'),(22.06,14.6,'cuff'),
        (22.06,13.93,'toe'),(22.2,12.85,'toe')],truss,64)
    # Recessed shoulder screw with a real skirt, hex, peening and driver slot.
    hub=p+d*.00025
    stud=turn(k,m,'Pivot',hub,outward,[(16.62,8.63,'toe'),(18.52,8.7,'toe'),
        (18.96,8.45,'nut'),(19.02,7.55,'nut'),(19.16,7.22,'nut','hex'),
        (19.69,7.26,'nut','hex'),(21.77,7.24,'nut','hex'),(22.09,6.84,'nut','hex'),
        (22.52,5.95,'nut'),(22.52,4.4,'cuff'),(22.42,4.1,'toe'),
        (21.84,3.85,'toe'),(21.76,3.63,'brushed'),(22.34,3.54,'brushed'),
        (22.37,3.25,'toe'),(22.42,3.19,'toe')],win,30)
    q=outward.to_track_quat('Z','Y') @ Quaternion((0,0,1),-.86*side)
    if side>0:
        metal.spring_ring(k,m,truss,p,d,facing)
        cap=metal.cap(k,m,stud)
        cap.location=(0,0,.02047)
        cap.scale=(.577,.577,.57)
        cap.rotation_euler.z=-.86
    else:
        k.box('Driver slot',hub+outward*.02245,(.00622,.00078,.00016),m['toe'],win,q,.00007)
    # Witness varnish, brushed across one flat edge. No labels.
    path=[]
    for j,(r,h) in enumerate(((5.3,22.56),(6,22.4),(6.38,22.28),(6.81,21.9),
            (6.96,19.3),(7.49,19.05),(8.31,18.84),(8.88,18.64),(9.9,18.37),
            (10.4,18.44),(11.2,18.58))):
        path.append(hub+outward*(.001*h)-d*(.001*r)+outward.cross(d)*(.00019*cos(j*.92)))
    varnish=k.tube('Security lacquer',path,.00058,m['stain'],win,res=2)
    for pt,width in zip(varnish.data.splines[0].points,(.41,.89,1.13,1.3,.73,.88,1,1.27,.74,.81,.28)):
        pt.radius=width

def crash_bar(k,m,win,n):
    """Damped displacement at the inboard end, pivot under the far bushing."""
    sleeve_surface(k,m)
    rod=find(win,'Crash bar')
    sleeve=find(win,'Grip')
    pivot=k.empty('Outboard pivot',BAR_B,parent=win)
    truss=k.empty('Bar compliance',-BAR_B,parent=pivot)
    rod.parent=truss
    rod.data.materials[0]=m['shaft']
    d=BAR_B-BAR_A
    # More radial resolution on the shaft where the exposed end fills the frame.
    a=d.length*500
    rod.data=spindle(k,m,'Crash bar',[(-a,11.9,'shaft'),(-a+18,11.97,'shaft'),
            (-a+24,12,'shaft'),(a-24,12,'shaft'),(a-18,11.97,'shaft'),(a,11.9,'shaft')],64)
    form_grip(k,m,sleeve,truss)
    for p,s in ((BAR_A,1),(BAR_B,-1)):
        socket(k,m,win,truss,n,p,s)
    for g in SAMPLES:
        a=response(g,2.2,.31,.61)
        b=response(g,1.94,.24,.41)
        # A slower bending mode rings beyond the first thruster train.
        # The second pair of corrections acts through the same bushing.
        c=response(g,1.043,.089,.54,delay=.81)
        pivot.rotation_euler=(.00151*b,.00432*a+.00136*c,.00095*b)
        pivot.keyframe_insert('rotation_euler',frame=g)
    base._linear(pivot)

def slot(k,m,name,c,axis,r,parent,roll=0.,finish='alloy',dark='toe'):
    """Captive cheese head screw, planted at the mount surface."""
    q=axis.to_track_quat('Z','Y') @ Quaternion((0,0,1),roll)
    k.cyl('Screw seat',c,r*1.21,r*.18,m[dark],parent,q,n=18,bevel=r*.062)
    k.cyl(name,c+axis*(r*.273),r,r*.47,m[finish],parent,q,n=22,bevel=r*.127)
    k.box('Recess',c+axis*r*.501,(r*1.72,r*.22,r*.076),m[dark],parent,q,bevel=r*.028)

def lens(k,m,win,fixture):
    obj=find(win,'Objective')
    obj.parent=fixture
    obj.location=(-.024,.0035,-.032)
    obj.rotation_euler=(pi/2,0,0)
    obj.data=spindle(k,m,'10 mm objective',[
        (-6,25,'black'),(0,25,'black'),(2.45,25.11,'cuff'),(3.4,26.09,'hardware'),
        (4.2,26.45,'brushed'),(5.3,26.48,'brushed'),(6.1,26.34,'hardware'),
        (7.78,25.3,'hardware'),(8.57,23.5,'black'),(37,22.08,'black'),
        (41,21.95,'rubber'),(42.05,22.77,'rubber'),(46.1,22.88,'rubber'),
        (47.45,22.28,'rubber'),(48.35,21.68,'rubber'),(48.81,20.2,'black'),
        (48.9,19.05,'black'),(48.31,18.62,'black'),(47,18.5,'black'),
        (41,18.5,'black'),(40.05,17.43,'black'),(39.5,16.74,'black')],64)
    turn(k,m,'Lens seat',V((0,0,0)),UP,[(-19.2,25.9,'body'),(-18.7,27.2,'body'),
        (-17.29,28.82,'body'),(-15.97,29.04,'body'),(-3.57,29.04,'body'),
        (-2.76,29.12,'body'),(-1.22,30.18,'body'),(1.27,30.19,'body'),
        (2.2,29.65,'body'),(3.22,28.83,'cuff'),(3.41,27.23,'cuff'),
        (3.42,24.5,'toe')],obj,56)
    turn(k,m,'Objective collar',V((0,0,0)),UP,[
        (9,24.2,'hardware'),(9.24,24.68,'hardware'),(10,25.25,'cuff'),
        (11,25.3,'cuff',64),(19,25.3,'cuff',64),(19.89,25.25,'cuff'),
        (20.6,24.66,'hardware'),(20.7,23.61,'black')],obj,192)
    turn(k,m,'Aperture ring',V((0,0,0)),UP,[
        (21.26,22.3,'brushed'),(21.77,23.22,'brushed'),(22.08,23.48,'foil'),
        (22.75,23.41,'foil'),(23.58,22.7,'black'),(24,23.9,'black'),
        (24.9,24.3,'black'),(25.99,24.3,'black'),(29,24.27,'rubber'),
        (31.4,24.2,'black'),(32.22,23.86,'black'),(33.03,22.42,'black')],obj,64)
    k.ball('Coated crown',(0,0,.0396),.0176,m['optic'],obj,scale=(1,1,.176),n=36)
    # Enameled lines in shallow cuts on the lower face, readable from
    # the right station with the camera on its high inboard mounting.
    for j in range(13):
        a=3.287+j*.115
        r=V((cos(a),sin(a),0))
        h=.00432 if j%4==0 else .00304 if j%2==0 else .00192
        q=Matrix((UP.cross(r),-r,UP)).transposed().to_quaternion()
        # Seat each mark into the barrel. Height above the cut is 45 microns.
        center=.024216*r+(.02492+h*.5)*UP
        k.box('Iris tick',center,(.00074 if not j%4 else .00053,.00022,h),
            m['tape' if not j%4 else 'tin'],obj,q)
    a=3.287+.115*8
    r=V((cos(a),sin(a),0))
    k.rod('Index',r*.02543+UP*.01434,r*.02548+UP*.01955,.000645,m['tape'],obj,n=10)
    # A dark recessed pin inside its polished seat.
    a=3.533
    r=V((cos(a),sin(a),0))
    c=r*.02534+UP*.0147
    turn(k,m,'Focus stop',c,r,[(-.8,2.41,'toe'),(-.2,2.38,'cuff'),(.04,2.22,'brushed'),
         (.19,1.97,'brushed'),(.21,1.69,'toe'),(.04,1.34,'black'),(-.3,1.28,'black')],obj,18)

def magazine(k,m,win,fixture):
    case=find(win,'Camera mount')
    case.parent=fixture
    case.location=(0,.046,0)
    case.rotation_euler=(0,0,0)
    case.scale=(.79,.932,.88)
    case.modifiers[0].width=.005
    case.modifiers[0].segments=4
    case.data.materials[0]=m['case']
    k.box('Magazine',(-.008,.079,.002),(.086,.046,.098),m['black'],fixture,bevel=.006)
    k.box('Light trap',(-.008,.102,.002),(.078,.003,.09),m['rubber'],fixture,bevel=.0012)
    k.box('Camera door',(-.008,.104,.002),(.079,.0049,.091),m['brushed'],fixture,bevel=.00235)
    k.box('Magazine inset',(-.008,.10665,.002),(.071,.00135,.082),m['body'],fixture,bevel=.00063)
    for j in range(5):
        k.rod('Hinge barrel',(.029,.105,-.033+j*.014),(.029,.105,-.0194+j*.014),.00284,
              m['hardware' if j%2 else 'foil'],fixture,n=12)
    k.rod('Hinge pin',(.029,.105,-.0355),(.029,.105,.040),.00182,m['brushed'],fixture,n=12)
    for x,z in ((-.038,.034),(-.038,-.03),(.019,.034),(.019,-.03)):
        slot(k,m,'Captive screw',V((x,.1074,z)),AFT,.00215,fixture,x*66+z*24,'brushed')
    # Counter aperture with a recessed mechanical dial, just the exposed arc.
    k.box('Meter housing',(-.007,.108,.024),(.041,.003,.0137),m['toe'],fixture,bevel=.00123)
    k.box('Meter glass',(-.007,.10955,.024),(.033,.00068,.0091),m['optic'],fixture,bevel=.00031)
    for i in range(14):
        k.box('Footage mark',(-.020+i*.00193,.109914,.0215),(.00037,.000085,.0028 if not i%5 else .0041),
              m['bus'],fixture)
    k.box('Run indicator',(-.002,.109931,.026),(.0016,.00014,.0035),m['stain'],fixture)
    # Low-profile D bail folds back against the magazine.
    p=V((-.009,.1095,-.007))
    turn(k,m,'Magazine lock',p,AFT,[(-3,12,'toe'),(-.6,12,'toe'),(.3,11.2,'hardware'),
        (.4,9.3,'brushed'),(1.65,8.7,'brushed'),(2,8.2,'brushed')],fixture,36)
    bail=[p+V((.0114*cos(i*pi/20),.00125,-.006-.013*sin(i*pi/20))) for i in range(21)]
    k.tube('D bail',[p-IN*.007]+list(reversed(bail))+[p+IN*.007],.00117,m['alloy'],fixture,res=2)
    k.rod('Bail shaft',p-IN*.008,p+IN*.008,.00229,m['cuff'],fixture,n=16)
    k.box('Door spring',(-.047,.101,-.004),(.014,.013,.025),m['brushed'],fixture,bevel=.002)
    slot(k,m,'Latch',V((-.047,.10755,-.004)),AFT,.0037,fixture,.29)

def shoe(k,m,fixture):
    """Bottom socket plate and two lips of the quick-release shoe. Seen
    grazing from below when looking through the pilot's glass."""
    at=V((-.003,.055,-.0528))
    k.box('Shoe gasket',at,(.059,.062,.0014),m['rubber'],fixture,bevel=.00064)
    k.box('Mount shoe',at-UP*.00128,(.058,.060,.0026),m['hardware'],fixture,bevel=.001)
    for s in (-1,1):
        k.box('Shoe lip',at+IN*(s*.023)-UP*.003,(.0048,.042,.0035),m['brushed'],fixture,
              (0,-s*.21,0),.00063)
    # Recessed 1/4 inch threaded mounting point and a separate antirotation pin.
    turn(k,m,'Shoe bushing',at-UP*.00242,-UP,[
        (-1.42,8,'toe'),(.21,7.84,'toe'),(.33,7.43,'nut'),(.43,6.32,'alloy'),
        (.55,6.04,'alloy'),(.55,4.07,'alloy'),(.31,3.29,'hardware'),(.11,3.11,'black')],fixture,36)
    k.rod('Keyway',at-AFT*.016-UP*.00248,at-AFT*.016-UP*.00274,.0031,m['black'],fixture,n=18)
    for j in range(4):
        contact=at+V(((-1)**j*.022,(-1)**(j//2)*.0245,-.00253))
        slot(k,m,'Shoe rivet',contact,-UP,.00194,fixture,j*1.8,'nut')

def strut(k,m,name,a,b,width,depth,mat,parent):
    d=b-a
    z=d.normalized()
    y=z.cross(IN).normalized()
    q=Matrix((y.cross(z),y,z)).transposed().to_quaternion()
    return k.box(name,(a+b)*.5,(width,depth,d.length),m[mat],parent,q,min(width,depth)*.22)

def knurled_wheel(k,m,spindle_base,direction,parent):
    """Finger wheel on its short angled stem, with a captive hex and a witness."""
    q=direction.to_track_quat('Z','Y')
    wheel=k.empty('Lock wheel',spindle_base,q,parent)
    turn(k,m,'Spigot',V((0,0,0)),UP,[(-16,8.6,'toe'),(-14,8.9,'hardware'),
        (-6,8.9,'hardware'),(-5.65,10,'cuff'),(1,10,'cuff')],wheel)
    turn(k,m,'Knurl',V((0,0,0)),UP,[(-4,11.45,'hardware'),(-4,17.85,'hardware'),
        (-3,19.2,'hardware'),(-1.86,19.63,'alloy'),(-1.24,19.67,'alloy',46),
        (6.96,19.67,'alloy',46),(7.58,19.61,'alloy'),(8.57,18.87,'alloy'),
        (8.76,18.25,'alloy'),(8.79,17.66,'toe'),(8.05,16.33,'toe'),
        (7.95,16.29,'brushed'),(7.95,9.23,'cuff'),(8.36,8.7,'cuff'),
        (9.61,8.29,'brushed'),(9.82,7.88,'brushed'),(9.85,7.38,'toe')],wheel,138)
    turn(k,m,'Lock boss',V((0,0,0)),UP,[(9.5,6.9,'nut','hex'),(12.3,6.95,'nut','hex'),
        (13.12,6.04,'nut'),(13.24,4.8,'toe'),(12.5,4.6,'toe')],wheel,24)
    slot(k,m,'Lock screw',UP*.0127,UP,.00362,wheel,-.21,'alloy')
    k.box('Wheel witness',(.001,.0131,.00799),(.0024,.0061,.00014),m['tape'],wheel,(0,0,-.05),.00005)
    return wheel

def clamp(k,m,win,n,fixture):
    """Shear mount beneath the brow and two cheek links on the inboard side.
    Fixed base and elastomer pads stay on the hull."""
    parent=k.empty('Dovetail',DAC,basis(n),win)
    k.box('Inboard foot',(.081,-.017,.006),(.053,.048,.066),m['frame'],parent,bevel=.004)
    k.box('Isolator pad',(.082,.008,.006),(.043,.013,.057),m['rubber'],parent,bevel=.0043)
    k.box('Slide',(.082,.02,.005),(.048,.017,.064),m['body'],fixture,bevel=.00254)
    for s in (-1,1):
        k.box('Slide cheek',(.082+s*.018,.044,.005),(.0092,.044,.057),m['brushed'],fixture,bevel=.002)
        k.rod('Pivot boss',(.082+s*.016,.056,-.006),(.082+s*.025,.056,-.006),.0116,m['hardware'],fixture,n=28)
    k.box('Clamp',(.074,.070,.0005),(.072,.014,.053),m['brushed'],fixture,bevel=.0036)
    k.box('Clamp rebate',(.074,.076,0),(.041,.003,.0275),m['black'],fixture,bevel=.0014)
    for j in range(CLAMP_SCREWS):
        x=.074+(-1)**j*.027
        z=.0005+(-1)**(j//2)*.018
        slot(k,m,'Clamp screw',V((x,.077,z)),AFT,.00425,fixture,(.88,.21,-1.53,-.37)[j])
    # The centre bearing carries the moving fork. Keep both pin faces
    # between the screw seats so the witness slots remain serviceable.
    pivot=V((.074,.091,-.009))
    k.box('Pivot foot',pivot-AFT*.009,(.010,.015,.0234),m['hardware'],fixture,bevel=.00152)
    turn(k,m,'Bearing',pivot,IN,[(-5.6,10.32,'brushed'),(-5,11.35,'hardware'),
        (-4.3,11.88,'hardware'),(4.3,11.88,'hardware'),(5,11.35,'brushed'),
        (5.6,10.35,'nut')],fixture,32)
    end=V((.057,.137,-.078))
    arm=k.empty('Clamp arm',pivot,parent=fixture)
    local=end-pivot
    d=V((0,.915,-.403)).normalized()
    basepin=local-d*.0196
    k.rod('Pivot shaft',-IN*.0198,IN*.0198,.0082,m['hardware'],arm,n=28)
    for s in (-1,1):
        offset=IN*(s*.012)
        strut(k,m,'Link',offset,basepin+offset,.0094,.024,'case',arm)
        k.rod('Pin head',offset+IN*(s*.0046),offset+IN*(s*.0084),.01025,m['nut'],arm,n=28)
        strut(k,m,'Rib',offset+d*.008,basepin+offset+d*.009,.0044,.0082,'alloy',arm)
    k.rod('Clamp axle',basepin-IN*.018,basepin+IN*.018,.014,m['brushed'],arm,n=28)
    knurled_wheel(k,m,local,d,arm)
    # A second, slower mode at the lock end relative to the camera body.
    for g in SAMPLES:
        arm.rotation_euler.x=.024*response(g,1.52,.237,.21,.25)
        arm.keyframe_insert('rotation_euler',index=0,frame=g)
    base._linear(arm)

def camera(k,m,win,n,carrier):
    """The 16 mm body sits high on the inboard bracket. +Y points into cabin."""
    fixture=k.empty('16 mm',DAC,basis(n),carrier)
    magazine(k,m,win,fixture)
    shoe(k,m,fixture)
    lens(k,m,win,fixture)
    clamp(k,m,win,n,fixture)
    for g in SAMPLES:
        carrier.location=kick(g)
        carrier.keyframe_insert('location',frame=g)
    base._linear(carrier)

def build():
    with base.package('WINDOW') as col:
        before=set(bpy.data.materials)
        meshes=set(bpy.data.meshes)
        cabin=base.seed('WINDOW')
        k=shared._Kit('WINDOW_LM')
        k.collection=col
        mats=palette(k)
        rims.finishes(k,mats)
        left=find(cabin,'Left')
        right=find(cabin,'Right')
        frame(k,mats,left,1)
        frame(k,mats,right,-1)
        n=normal(base.PANE_R)
        crash_bar(k,mats,right,n)
        roller(k,mats,right,n)
        moving=k.empty('Isolator',parent=right)
        camera(k,mats,right,n,moving)
        erase(find(right,'Lead'))
        cord.vinyl(mats)
        for guide,turns in ((cord.INNER,INBOARD_TURNS),(cord.OUTER,OUTBOARD_TURNS)):
            cord.coil(k,mats,right,guide,turns,TURN_STEPS,COIL_RADIUS,LEAD_RADIUS)
        cord.attachments(k,mats,right,n,moving)
        wear.finish(mats,(BAR_B-BAR_A).length)
        wear.grip_finish(mats,(BAR_B-BAR_A).length)
        # Retire only our replaced seed meshes and temporary finishes.
        spent=[me for me in set(bpy.data.meshes)-meshes if not me.users]
        if spent:bpy.data.batch_remove(ids=tuple(spent))
        unused=[mat for mat in set(bpy.data.materials)-before if not mat.users]
        if unused:bpy.data.batch_remove(ids=tuple(unused))
