"""Fixed side of ML-1. Coordinates in metres, F-1 datum, LUT root at identity.
The precision camera work lives in region_steel_port in axes at PORT_CHEEK.
Do not move the port with the picture. It's a fixture on the parked side.
"""
from mathutils import Vector, Matrix
import base as b, shared as s
import region_steel_port as port
import region_steel_paint as paint
import region_steel_structure as structure
import region_steel_services as services
import region_steel_east as east

PIVOTS = b.ARM_PIVOTS
# Axis of the two coaxial housings below the fixed platform. In this whole
# sequence the witness head is already against both stops with pins home.
HINGE_Y=b.PORT[1]+.116
HINGE_Z=PIVOTS[1][2]+b.ARM_DZ[1]-1.831
TUBE_SPAN=.31


def mount(k,m):
    """Two channel outriggers below arm 2. Pickup under the fixed landing
    and its inboard knee. Short bridge between tubes, gusset under camera.
    Route below the truck and riser rack first, then outside the south rail.
    """
    batch=s._Steel(k,b.LUT)
    M=batch.member
    x,y,z=PIVOTS[1]
    h=z+b.ARM_DZ[1]-.831
    a,cy,cz=b.PORT
    left=Vector(b.PORT_CHEEK)
    low=HINGE_Z
    red,iron,primer=m['red'],m['iron'],m['primer']
    # The inboard feet tuck under the landing deck, not the pivot or truck.
    # The transverse torque tube is below even the lowest truck cable tray.
    for side,yp in ((-1,1.48),(1,2.34)):
        xx=x-.61
        rear=Vector((xx,y+yp,h-.102))
        heel=Vector((xx,y+yp,low))
        u=a+side*TUBE_SPAN
        toe=Vector((u,HINGE_Y+.305,low))
        M(rear,heel,.155,primer,.18)
        M((xx-.265,rear.y,h-.128),(xx+.264,rear.y,h-.128),.32,iron,.056)
        M(heel,toe,.127,red,.233)
        for dz in (-.114,.114):
            rise=Vector((0,0,dz))
            M(heel+rise,toe+rise,.20,primer,.029)
        M(rear-Vector((0,0,.041)),heel.lerp(toe,.264),.117,red,.119)
        M(heel-Vector((0,0,.04)),(xx+.69,y+yp,h-.132),.098,red)
        # Cheek bearings, split collars and locking pins. The two arms of
        # the clevis leave space for the box upright to fold to the south.
        for sign in (-1,1):
            i=u+sign*.122
            M((i,toe.y+.091,low),(i,HINGE_Y,low),.072,red,.213)
            M((i-.045,HINGE_Y,low),(i+.045,HINGE_Y,low),.282,primer,sides=16)
            M((i-.046,HINGE_Y,low),(i+.046,HINGE_Y,low),.197,iron,sides=16)
            M((i,HINGE_Y+.246,low),(i,HINGE_Y,low+.225),.068,primer,.079)
            M((i,HINGE_Y,low+.225),(i,HINGE_Y,low+.046),.079,red,.11)
        M((u-.188,HINGE_Y,low+.207),(u+.188,HINGE_Y,low+.207),.063,m['zinc'],sides=10)
        M((u+.172,HINGE_Y,low+.207),(u+.211,HINGE_Y,low+.207),.096,iron,sides=6)
    M((a-.516,toe.y,low),(a+.517,toe.y,low),.187,primer,.23)
    M((a-.561,HINGE_Y,low),(a+.561,HINGE_Y,low),.115,m['zinc'],sides=14)
    # Reduction housing off one end. Lift complete and positively locked
    # before the first frame here. No animated transforms on fixed steel.
    M((a-.693,HINGE_Y,low),(a-.483,HINGE_Y,low),.421,iron,sides=14)
    M((a-.592,HINGE_Y,low),(a-.592,HINGE_Y+.68,low),.184,m['stove'],sides=12)
    M((a-.586,HINGE_Y+.265,low),(a-.4,HINGE_Y+.265,low),.153,primer)
    batch.flush('Underhung camera cantilever')
    batch=s._Steel(k,b.LUT)
    M=batch.member
    for side in (-1,1):
        toe=Vector((a+side*TUBE_SPAN,HINGE_Y,low))
        up=Vector((toe.x,toe.y,cz-.468))
        M(toe,up,.104,primer,.135)
        M((toe.x-.074,HINGE_Y,low),(toe.x+.074,HINGE_Y,low),.269,red,sides=16)
        M((toe.x-.13,toe.y-.131,cz-.477),(toe.x+.13,toe.y-.131,cz-.477),.39,iron,.048)
        M((toe.x,HINGE_Y,cz-.848),(toe.x,HINGE_Y-.244,cz-.477),.054,red)
    M((a-TUBE_SPAN,HINGE_Y,low+.309),(a+TUBE_SPAN,HINGE_Y,low+.309),.115,red)
    M((a-TUBE_SPAN,HINGE_Y,low+.31),(a+TUBE_SPAN,HINGE_Y,cz-.5),.06,red)
    M((a+TUBE_SPAN,HINGE_Y,low+.31),(a-TUBE_SPAN,HINGE_Y,cz-.5),.06,red)
    # Lower camera bed. In front of it the only upright is the shield edge.
    M((a-.55,cy,cz-.418),(a+.44,cy,cz-.418),.716,primer,.087)
    for sign in (-1,1):
        x1=a+sign*.289
        M((x1,cy-.26,cz-.357),(x1,cy+.326,cz-.357),.08,iron,.058)
    p=left+Matrix.Rotation(b.PORT_YAW,3,'Z')@Vector((-.148,.082,-.321))
    q=Vector((a-.496,cy,cz-.418))
    M(p,q,.104,primer,.117)
    M((a-TUBE_SPAN,HINGE_Y,low+.86),p,.102,red)
    p2=p+Vector((0,0,.655))
    M(q,(q.x,q.y,p2.z+.032),.102,primer)
    M((q.x,q.y,p2.z),p2,.096,primer,.083)
    M((q.x,q.y,p2.z-.32),p2.lerp((q.x,q.y,p2.z),.47),.053,red)
    for p1 in (p,p2):
        # Cleat on the back of the formed return.
        M((p1.x,p1.y,p1.z-.069),(p1.x,p1.y,p1.z+.069),.138,iron,.042)
    # Back shoe clamped to the two skids. Leave a hole through the lens cone.
    M((a,cy+.098,cz-.231),(a,cy+.34,cz-.231),.545,iron,.211)
    M((a,cy+.14,cz+.015),(a,cy+.348,cz+.015),.49,primer,.312)
    # Both flexes enter at the axis of a hollow trunnion. The static
    # receptacle and lift supply below stay on the outriggers.
    feed=s._Steel(k,b.LUT)
    F=feed.member
    for j in range(2):
        ma=m['cable'] if j else m['iron']
        u=a+.53+j*.051
        pts=[(a+.082,cy+.287,cz-.121),(u-.13,cy+.241,cz-.239),(u-.117,cy+.227,cz-.50),
             (u-.179,cy+.092,cz-.697),(u-.179,cy+.05,low+.58),(u-.14,cy+.012,low+.41),
             (u,cy-.012,low+.214),(u,cy+.037,low+.133),(u,HINGE_Y,low+.068)]
        for p0,p1 in zip(pts,pts[1:]):
            M(p0,p1,.045,ma,sides=8)
        start=Vector((u,HINGE_Y+.079,low-.033))
        end=Vector((x-.468+j*.058,y+2.319,low+.192))
        pts=[start,(u,HINGE_Y+.212,low-.066),(u-.062,HINGE_Y+.309,low+.154)]
        flight0=Vector(pts[-1])
        for i in range(1,13):
            t=i/12
            pts.append(flight0.lerp(end,t)-Vector((0,0,(.185+.062*j)*4*t*(1.-t))))
        pts.append((end.x,end.y,h-.094))
        for p0,p1 in zip(pts,pts[1:]):
            F(p0,p1,.045,ma,sides=8)
    F((a+.478,HINGE_Y,low),(a+.636,HINGE_Y,low),.209,iron,sides=16)
    F((a+.601,HINGE_Y,low),(a+.646,HINGE_Y,low),.166,m['zinc'],sides=12)
    feed.flush('Landing feed')
    batch.flush('Locked camera yoke')


def build():
    with b.active('STEEL'):
        k=s._Kit('STEEL_Fixed')
        m=port.materials(k)
        m.update({
            'rust':k.mat('Thick weld primer','853221',.19,.53,noise=11,bump=.00076),
            'aged':k.mat('Weathered red lead','9D4935',.11,.57,noise=14,bump=.0008),
            'tin':k.mat('Jacket aluminium','BCBCB4',.72,.36,noise=14,bump=.00031),
            'stove':k.mat('Panel green','384342',.36,.52,noise=17,bump=.00037),
            'brass':k.mat('Valve stem','866436',.62,.42,noise=20,bump=.00029),
            'cable':k.mat('Cable sheath','292B2B',.12,.58,noise=18,bump=.00014),
        })
        for name in ('rust','aged','tin','stove','red','wrap','sun'):
            s._lut_finish(m[name],1.7,.48)
        mount(k,m)
        structure.build(k,m)
        services.build(k,m)
        east.build(k,m)
        port.fittings(k,m)
        paint.tower_finish(b,m)
