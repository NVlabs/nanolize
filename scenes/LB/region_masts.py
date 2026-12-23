"""ML-1. Three tail disconnects and hold-downs II, III and IV.

shared.launcher and shared.saturn supply the castings, pins, mast steelwork,
counterweights, hoods, shoes, receiver backplates and keyed release axes.
Keep the styling and the motion of the two sides of a joint separate. Mast
coordinates: +X away from vehicle, +Z up. The carrier slides in tail X but
its end plate is turned to be normal to the S-IC. See CONTRACT, LAUNCH 1.3,
E-8 and the engineering montage. Fastenings and pipe routes reconstructed.
"""
from math import cos, sin, pi, tau, radians
from random import Random
from mathutils import Vector, Quaternion
import bpy
import base
import shared as s

SEED = 50612
STATIONS = (1,2,3)
RESTRAINTS = (2,3,4)
SIDES = (-1,1)
HOOD_BOLTS = 8
FLANGE_BOLTS = 10
AXIAL = (0,pi/2,0)
LATERAL = (pi/2,0,0)
EX = Vector((1,0,0))
EY = Vector((0,1,0))
EZ = Vector((0,0,1))
RAIL_PACK = .032              # lateral plate spacing under the mast legs
TRAVEL = .215
TRAVEL_END = .535
SEAL_X = .013                 # from TAIL_CONTACTS, along the port normal
PORT_SPACING = .205
CHIPS = (3,2,2)
CHALK = ((1,-1),(2,-1),(2,1),(3,1))
VISOR = ('BDB8A5','CDC6B5','AAA99F')

def braid(k,n,colour,rough,spacing,metal=.09,ribs=0.):
    """Weave in material coordinates. The cloth and the little service
    stains remain attached to the moving section of pressure hose."""
    m=k.mat(n,colour,metal,rough)
    nt=m.node_tree
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=.32
    bs.inputs['Sheen Weight'].default_value=.038 if metal<.2 else .006
    bs.inputs['Sheen Roughness'].default_value=.52
    def node(t,x,y):
        o=nt.nodes.new('ShaderNode'+t)
        o.location=(x,y)
        return o
    uv=node('TexCoord',-1300,320).outputs['UV']
    def noise(x,y,freq,detail):
        z=node('TexNoise',x,y)
        z.inputs['Scale'].default_value=freq
        z.inputs['Detail'].default_value=detail
        z.inputs['Roughness'].default_value=.71
        link(uv,z.inputs['Vector'])
        return z.outputs[0]
    wear=noise(-1050,590,8.5,5)
    fray=noise(-1050,285,175,3)
    value=node('ValToRGB',-744,600)
    for elem,t,a in zip(value.color_ramp.elements,(.27,.72),(.48,1.62)):
        elem.position=t
        elem.color=tuple(v*a for v in m.diffuse_color[:3])+(1.,)
    link(wear,value.inputs['Fac'])
    link(value.outputs['Color'],bs.inputs['Base Color'])
    roughness=node('MapRange',-479,340)
    for i,val in enumerate((.31,.695,rough-.161,rough+.16),1):
        roughness.inputs[i].default_value=val
    link(wear,roughness.inputs[0])
    link(roughness.outputs[0],bs.inputs['Roughness'])
    # Two counter-laid yarns at a bias, with a rough spun surface over them.
    def yarn(sgn,y):
        mul=node('VectorMath',-1050,y)
        mul.operation='DOT_PRODUCT'
        mul.inputs[1].default_value=(tau/spacing,sgn*tau*.715/spacing,0)
        link(uv,mul.inputs[0])
        sn=node('Math',-838,y)
        sn.operation='SINE'
        link(mul.outputs['Value'],sn.inputs[0])
        return sn.outputs[0]
    add=node('Math',-624,-170)
    add.operation='MULTIPLY'
    link(yarn(-1,-18),add.inputs[0]); link(yarn(1,-252),add.inputs[1])
    mix=node('Math',-422,-96)
    mix.operation='MULTIPLY_ADD'
    mix.inputs[1].default_value=.155
    link(add.outputs[0],mix.inputs[0]); link(fray,mix.inputs[2])
    b=node('Bump',-203,-98)
    b.inputs['Strength'].default_value=.57
    b.inputs['Distance'].default_value=.00096
    b.inputs['Filter Width'].default_value=.6
    link(mix.outputs[0],b.inputs['Height'])
    link(b.outputs[0],bs.inputs['Normal'])
    if ribs:
        # Rolled wire and overlapped protective fabric retain coarser
        # ridges under the individual yarns. Pitch in metres, via UVs.
        lay=node('VectorMath',-1101,-566)
        lay.operation='DOT_PRODUCT'
        lay.inputs[1].default_value=(tau/ribs,0.,0.)
        link(uv,lay.inputs[0])
        w=node('Math',-844,-534)
        w.operation='MULTIPLY_ADD'
        w.inputs[1].default_value=2.95 if metal>.5 else 8.1
        link(wear,w.inputs[0])
        link(lay.outputs['Value'],w.inputs[2])
        wave=node('Math',-636,-558)
        wave.operation='SINE'
        link(w.outputs[0],wave.inputs[0])
        seam=node('MapRange',-434,-567)
        for ix,val in enumerate((-.96,-.39,.42 if metal>.5 else .69,1.03),1):
            seam.inputs[ix].default_value=val
        link(wave.outputs[0],seam.inputs[0])
        fillet=node('Bump',-67,-323)
        fillet.inputs['Strength'].default_value=.64
        fillet.inputs['Distance'].default_value=.0026 if metal>.5 else .00155
        link(seam.outputs[0],fillet.inputs['Height'])
        link(b.outputs[0],fillet.inputs['Normal'])
        link(fillet.outputs[0],bs.inputs['Normal'])
        blend=node('MixRGB',-277,641)
        blend.blend_type='MULTIPLY'
        blend.inputs[0].default_value=.84
        link(value.outputs[0],blend.inputs[1])
        link(seam.outputs[0],blend.inputs[2])
        link(blend.outputs[0],bs.inputs['Base Color'])
    return m

def weather(mat,a,b,grain=(1,1,1),scale=6.):
    """Restrained broad staining through the zinc/phosphate coat.
    Existing photographic scratch relief is left in place."""
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    prior=bs.inputs['Base Color'].links[0].from_socket
    tc=next(o for o in nt.nodes if o.type=='TEX_COORD')
    streak=nt.nodes.new('ShaderNodeVectorMath')
    streak.location=(-1110,1190)
    streak.operation='MULTIPLY'
    streak.inputs[1].default_value=grain
    nt.links.new(tc.outputs['Object'],streak.inputs[0])
    t=nt.nodes.new('ShaderNodeTexNoise')
    t.location=(-857,1210)
    t.inputs['Scale'].default_value=scale
    t.inputs['Detail'].default_value=5
    t.inputs['Roughness'].default_value=.682
    nt.links.new(streak.outputs[0],t.inputs['Vector'])
    r=nt.nodes.new('ShaderNodeValToRGB')
    r.location=(-598,1140)
    for p,v,col in zip(r.color_ramp.elements,(.36,.587),(a,b)):
        p.position=v
        p.color=(*col,1.)
    nt.links.new(t.outputs[0],r.inputs[0])
    blend=nt.nodes.new('ShaderNodeMixRGB')
    blend.blend_type='MULTIPLY'
    blend.inputs[0].default_value=.762
    blend.location=(-123,739)
    nt.links.new(prior,blend.inputs[1])
    nt.links.new(r.outputs[0],blend.inputs[2])
    nt.links.new(blend.outputs[0],bs.inputs['Base Color'])

class Shop(s._Kit):
    """Use the same palette and construction routines as ML-1."""
    def __init__(self,c):
        super().__init__('MASTS')
        self.collection = c
        self.rng = Random(SEED)
        self.photos = next((im for im in bpy.data.images if 'acg_metal007.rough' in im.name),None)
        self.paints()

    def _name(self,name):
        return self.prefix+'_'+name

    def finish(self,n,colour,metal,rough,grain=50,depth=.00032,scale=0):
        m = self.mat(n,colour,metal,rough,noise=grain,bump=depth)
        s._ml_finish(m,3.1,wear=self.photos if scale else None,repeat=scale or 1.)
        return m

    def paints(self):
        self.pin_mesh=None
        self.enamel = self.finish('Pad gasket surround','BBB9AD',.33,.451,83,.00011,.79)
        self.land = self.finish('Honed land','B3ADA1',.86,.269,125,.00006,.39)
        self.bolt = self.finish('Cadmium','96958B',.75,.33,74,.00013,.54)
        self.zinc = self.finish('Dull zinc','777875',.74,.407,63,.00019,.86)
        self.bronze = self.finish('Heated bronze','846A46',.73,.345)
        self.frame = self.finish('Oxidised steel','464B4C',.54,.485,44,.00063,.65)
        self.hot = self.finish('Darkened stainless','565555',.64,.445,33,.00031,.71)
        self.rub = self.finish('Sliding surface','887F71',.73,.283,150,.000108,.45)
        self.flex = self.finish('Pressure hose','26282B',.08,.475,215,.00031)
        self.tape = braid(self,'Repair wrap','656052',.57,.0069,.18,.028)
        self.rubber = self.mat('Compression seal','161719',.08,.61,noise=131,bump=.00021)
        self.cavity = self.mat('Annular recess','161615',.42,.59,noise=150)
        self.oil = self.finish('Graphite grease','302922',.42,.262,127,.000125)
        self.valve = self.finish('Valve enamel','425E60',.34,.407,48,.00023)
        self.paint = self.finish('Blasted enamel','BCB8AB',.32,.48,37,.00043,1.16)
        self.chalk = self.finish('Chalked panel','AFAEA1',.11,.675,21,.00061,1.74)
        self.braided=braid(self,'Woven jacket','1B2029',.56,.0095,.14)
        self.glass=braid(self,'Glass lagging','616967',.56,.0081,.22,.033)
        self.wire=braid(self,'Interlocked stainless','8E9AA2',.36,.011,.86,.014)
        self.jacket=braid(self,'Black neoprene','191E21',.47,.0057)
        self.binding=braid(self,'Mastic binding','1C2127',.43,.004)
        self.chromate=self.finish('Passivated bands','A59F73',.75,.317,84,.00018,.36)
        self.lash=braid(self,'Return flex','353941',.49,.007,.22)
        weather(self.hot,(.46,.42,.394),(1.15,1.136,1.09),(2.,2.,.67),7.4)
        weather(self.frame,(.49,.38,.331),(1.11,1.116,1.091),(1.93,1.93,.366),6.3)
        # Narrow blue-grey and brass catches survive the warm liner return.
        # Flight fittings are clean, while the carrier gets overpaint, wipe
        # marks under straps and a more broken gloss on the hot side.
        self.socket=self.finish('Pickled aluminium','919590',.53,.396,94,.00018,.57)
        self.seat=self.finish('Poppet facing','B7BFBD',.77,.293,97,.00011,.45)
        self.barrel=self.finish('Blue oxide','333F44',.77,.342,52,.00023,.81)
        self.cool=self.finish('Retouched steel','526366',.28,.42,57,.00019,.48)
        self.oxide=self.finish('Exposed undercoat','603C2C',.27,.581,45,.00031)
        self.wash=self.finish('Old sealant','282323',.18,.517,42,.0004,.73)
        self.galv=self.finish('Pickled coupling','78796B',.82,.315,79,.00009,.43)
        self.dye=self.finish('Torque dab','953E21',.05,.47,64,.00021)
        weather(self.barrel,(.24,.193,.146),(1.24,1.23,1.19),(1.,1.,3.),6.7)
        weather(self.cool,(.32,.25,.204),(1.15,1.17,1.181),(2.6,2.8,.57),11.1)
        weather(self.galv,(.35,.25,.19),(1.28,1.23,1.27),(2.,2.8,.72),12.)
        weather(self.socket,(.55,.47,.428),(1.17,1.18,1.15),(1.,2.7,.58),8.1)
        self.hoods = [self.finish('Weather side '+str(j+1),v,.24,.51,32,.00032,1.44) for j,v in enumerate(VISOR)]

    def casting(self,name,parent,section,y,width,mat,b=.004):
        return s._ml_plate(self,parent,name,section,y,width,mat,b)

    def ring(self,name,parent,p,axis,profile,m,n=32):
        """Turn a closed section (axial station, radius) about axis.
        First leg along increasing station on the outside diameter.
        """
        R=EZ.rotation_difference(Vector(axis).normalized())
        v=[(r*cos(tau*i/n),r*sin(tau*i/n),x) for x,r in profile for i in range(n)]
        f=[]; smooth=[]
        for j,(x,r) in enumerate(profile):
            a,b=j*n,((j+1)%len(profile))*n
            for i in range(n):
                u=(i+1)%n
                f.append((a+i,a+u,b+u,b+i))
                smooth.append(abs(x-profile[b//n][0])>.00001)
        ob=self.mesh(name,v,f,m,parent)
        ob.data.polygons.foreach_set('use_smooth',smooth)
        ob.location=p
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=R
        return ob

    def stud(self,steel,point,direction,size,head=None,washer=None):
        """Hex on a recessed washer. Batch all fixed fasteners on a datum."""
        a=Vector(point); d=Vector(direction).normalized()*size
        steel.member(a-.04*d,a+.126*d,size*1.34,washer or self.frame,sides=12)
        # Random stop angle of the hex and a small turned chamfer.
        shank=direction.normalized()
        X=shank.orthogonal().normalized()
        Y=shank.cross(X)
        phi=self.rng.uniform(0.,pi/3)
        ring=[X*cos(j*tau/6+phi)+Y*sin(j*tau/6+phi) for j in range(6)]
        v,f=steel.batch.setdefault(head or self.bolt,([],[]))
        q=len(v)
        for x,r in ((.12,.513),(.581,.513),(.654,.444)):
            v.extend(a+x*d+size*r*u for u in ring)
        f.append(tuple(q+h for h in (5,4,3,2,1,0)))
        f.append(tuple(q+12+h for h in range(6)))
        for row in (q,q+6):
            for h in range(6):
                j=row+h; t=row+(h+1)%6
                f.append((j,t,t+6,j+6))

def painted(ob,m):
    # Keep the original, often shared, mesh and its neighbours' materials.
    slot=ob.material_slots[0]
    slot.link='OBJECT'
    slot.material=m

def child(parent,stem):
    return next(o for o in parent.children if o.name.startswith('MASTS_'+stem))

def pose(o,t,p):
    o.location=p
    o.keyframe_insert(data_path='location',frame=base.frame_at(t))

def receiver(k,i):
    """Finish the flight side of the paired dry breaks. The shared socket
    bed and two black coupling bosses are part of STACK. Each boss ends at
    x=-4 mm (+/-6.5 mm on its skewed plane). The fixed poppet ends at +13.
    """
    port=k.empty('Flight socket '+s.ML_TSM_NAMES[i-1],base.TAIL_CONTACTS[i-1],
                 (0,0,radians(base.TAIL_ANGLES[i-1])),base.STACK)
    near=i==1
    n=48 if near else 20
    fast=s._Steel(k,port)
    # Short return on the white doubler and a dark narrow joint around it.
    for d in SIDES:
        k.box('Receiver curb',(-.039,d*.461,0),(.033,.023,.948),k.zinc,port,bevel=.003)
        k.box('Receiver curb',(-.039,0,d*.481),(.033,.94,.022),k.zinc,port,bevel=.003)
        for y in (-.472,-.276,-.106,.082,.277,.472):
            k.stud(fast,(-.0475,y,.519*d),EX,.024,k.zinc)
        for z in (-.404,-.254,.187,.364):
            k.stud(fast,(-.0475,.501*d,z),EX,.024,k.zinc)
        y=d*PORT_SPACING
        p=(0,y,0)
        k.ring('Socket flange',port,p,EX,[(-.033,.198),(-.013,.198),(-.009,.193),
               (-.009,.164),(-.022,.157),(-.033,.157)],k.frame,n)
        k.ring('Poppet ferrule',port,p,EX,[(-.016,.16),(.005,.16),(.009,.156),
               (.009,.143),(.002,.139),(-.016,.139)],k.seat,n)
        k.ring('Carbon seat',port,p,EX,[(-.013,.142),(SEAL_X,.142),(SEAL_X,.127),
               (.008,.122),(-.013,.122)],k.rubber,n)
        k.ring('Valve throat',port,p,EX,[(-.012,.122),(.005,.122),
               (.005,.116),(.002,.111),(-.012,.111)],k.rub,n)
        # Poppets close flush. Large feed and the smaller return have
        # different cages. Leave the dark space between cage and barrel.
        k.cyl('Poppet',(-.002,y,0),.091 if d<0 else .074,.018,k.socket,port,AXIAL,n,.003)
        k.cyl('Valve return',(.006,y,0),.043 if d<0 else .029,.008,k.galv,port,AXIAL,n,.001)
        for j in range(3 if d<0 else 4):
            a=tau*j/(3 if d<0 else 4)+.47
            u=Vector((0,cos(a),sin(a)))
            fast.member(Vector((.006,y,0))+.035*u,Vector((.006,y,0))+.114*u,.012,k.bolt,.021)
        for j in range(FLANGE_BOLTS):
            a=tau*(j+.25*d)/FLANGE_BOLTS
            k.stud(fast,(-.009,y+.18*cos(a),.18*sin(a)),EX,.021,k.zinc,k.cavity)
    fast.flush('Receiver studs')
    return port

def carrier(k,i,tail):
    """The back of the pressure plate rides on the ejector rails.
    Only the floating head follows the first 19 mm of vertical strain.
    """
    car=base.ML['Carrier'+str(i)]
    face=next(o for o in car.children if o.type=='EMPTY')
    for o in face.children:
        if o.name.startswith('MASTS_End plate'):
            painted(o,k.frame)
            o.modifiers[0].segments=5
        elif o.name.startswith('MASTS_Collar'):
            painted(o,k.rub)
            o.location.x=.053              # annular spigots sit proud
            o.modifiers[0].segments=4
        elif o.name.startswith('MASTS_Coupling'):
            o.location.x=SEAL_X+.0395
        elif o.name.startswith('MASTS_Connector'):
            o.location.x=SEAL_X+.0215
    if base.SID=='S6':
        z0=face.location.z
        for f,t in base.samples(18,26):
            pose(face,t,(*face.location.xy,z0+s.rise(t)))
        for t,dz in ((base.THROW,s.rise(base.THROW)),(.467,.0202),(.526,-.002),
                     (.562,.00053),(.616,0.)):
            pose(face,t,(*face.location.xy,z0+dz))
    # Raised lip has one glint in the gap. Keep the framing plate darker.
    n=40 if i==1 else 16
    fast=s._Steel(k,face)
    for d in SIDES:
        k.ring('End plate seal',face,(0,d*PORT_SPACING,0),EX,
               [(SEAL_X,.154),(.024,.154),(.024,.127),(SEAL_X,.127)],k.land,n)
        y=d*.417
        k.box('End plate joint',(.075,y,0),(.011,.009,.788),k.rubber,face,bevel=.002)
        k.box('End plate edge',(.061,d*.409,0),(.017,.02,.773),k.bolt,face,bevel=.003)
        k.casting('End plate stiffener',face,[(.091,-.292),(.114,-.337),(.168,-.337),
               (.197,-.31),(.197,.31),(.145,.352),(.116,.352),(.091,.3)],y,.016,k.hot,.005)
        for z in (-.29,-.203,.212,.304):
            k.stud(fast,(.14,.425*d,z),EY*d,.031,k.bolt if z>.3 else k.zinc,k.oil)
        k.cyl('Pintle',(.143,.443*d,.012),.081,.064,k.frame,face,LATERAL,n,.006)
        k.cyl('Bearing return',(.143,.476*d,.012),.067,.015,k.oil,face,LATERAL,n,.002)
        k.cyl('Clevis head',(.143,.489*d,.012),.049,.02,k.zinc,face,LATERAL,8,.002)
        k.box('Locking clip',(.143,.501*d,.012),(.09,.009,.016),k.rub,face,(0,.35*d,0),.003)
    fast.flush('End plate keepers')
    # Stationary side of slide. The thickness of the collar is visible
    # only after the pneumatic kick. Keep metal away from the contact line.
    for o in tail.children:
        if o.name.startswith('MASTS_Stem'):
            painted(o,k.hot)
        if o.name.startswith('MASTS_Yoke'):
            painted(o,k.frame)
            k._bevel(o,.009)
    return car,face

def crosshead(k,i,tail,car,face):
    """Full stroke clearance around the skew face. The guides run
    parallel to the actual axis of the carrier. Extend the tail cylinders
    back to the new gland position, keeping the original rig and bearings."""
    near=i==1
    n=32 if near else 16
    flange=child(tail,'Flange')
    flange.location=(-1.454,0,.226)
    flange.rotation_euler.y=0.
    painted(flange,k.frame)
    for ob in tail.children:
        if ob.name.startswith('MASTS_Yoke'):
            side=1 if ob.location.y>0 else -1
            ob.location=(-1.218,side*.302,.1384)
        if ob.name.startswith('MASTS_Stem'):
            ob.scale.z=1.498/1.937
            ob.location=(-.749,ob.location.y,.085)
        if ob.name.startswith('MASTS_Tail lines'):
            for v in ob.data.vertices:
                if v.co.x < -1.5 and abs(v.co.y)>.168 and 'Casting' in ob.name:
                    v.co.y=.74*v.co.y + (.071 if v.co.y>0 else -.071)
                v.co.x=max(-1.551,v.co.x)
    sign=radians(base.TAIL_ANGLES[i-1]-base.TAIL_AZ[i-1])
    for ob in car.children:
        if ob.name.startswith('MASTS_Slides'):
            # A plunging rod through a fixed gland and into a boot. The
            # ends are cut to staggered lengths at the skew plate.
            y=ob.location.y
            x0=(-.04+.228-y*sin(sign))/cos(sign)+face.location.x
            x1=-1.31
            ob.scale.z=(x1-x0)/.527519
            ob.rotation_quaternion=EZ.rotation_difference(EX)
            ob.location.x=(x0+x1)/2
            painted(ob,k.rub)
            z=ob.location.z
            k.cyl('Rod shoe',(x0+.05,y,z),.082,.11,k.hot,car,AXIAL,n,.007)
            k.cyl('Gland',(-1.619,y,z),.090,.065,k.zinc,tail,AXIAL,12,.004)
            k.cyl('Scraper',(-1.655,y,z),.071,.013,k.oil,tail,AXIAL,n,.002)
    for d in SIDES:
        # Shutoff at the aft end and housing for the slides.
        k.box('Ram cassette',(-1.265,d*.183,.291),(.572,.168,.231),k.frame,tail,bevel=.024)
        k.box('Cylinder cheek',(-1.487,d*.404,.215),(.186,.016,.345),k.hot,tail,bevel=.009)
        k.box('End stop',(-1.627,d*.049,.261),(.086,.084,.242),k.hot,tail,bevel=.011)
        k.box('Buffer pad',(-1.68,d*.049,.261),(.027,.082,.234),k.rubber,tail,bevel=.009)
        # Witness at the rear of the ejection travel, polished through.
        x=(.229-d*.049*sin(sign))/cos(sign)+face.location.x
        x1=-1.6935-TRAVEL
        k.box('Sliding stop shoe',((x+x1)/2,d*.049,.261),(x1-x,.08,.212),k.rub if d==-1 and i!=2 else k.zinc,car,bevel=.005)
    k.box('Distribution manifold',(-1.482,0,.448),(.221,.66,.053),k.hot,tail,bevel=.009)

def terminations(k,i,tail,car,face):
    # Compression fittings at both ends. A on the sliding head, B on
    # the boom, all five moving paths in boom coordinates.
    import region_masts_flex as flex
    ang=face.rotation_euler.z
    n=24 if i==1 else 12
    for j,(a,b,r,*_) in enumerate(flex.LINES):
        x,y,z=a
        # Cast union entering the rear face of the carrier plate.
        x0=face.location.x+(.21-y*sin(ang))/cos(ang)
        radius=r+.01
        if j==3 and y<-.38 and ang>0:
            k.box('Ear for safety eye',(x0+.019,-.346,z),(.078,.171,.092),k.frame,car,bevel=.012)
        shoulder=.52*radius
        k.rod('Plug manifold',(x0,y,z),(x-shoulder,y,z),radius,k.barrel if j in (0,3) else k.frame,car,n)
        k.cyl('Union nut',(x-.033-shoulder*.5,y,z),radius*1.24,.062-shoulder,
              k.chromate if j in (1,2,3) else k.galv,car,Quaternion(EY,pi/2) @ Quaternion(EZ,j*.391),6,.003)
        k.cyl('Union seat',(x-.072,y,z),radius*1.1,.024,k.oil,car,AXIAL,n,.002)
        x,y,z=b
        k.cyl('Line check',(x+.034+shoulder*.5,y,z),radius*1.22,.072-shoulder,k.valve if j in (0,4) else k.hot,tail,AXIAL,8,.004)
        k.cyl('Swage',(x+.007+shoulder,y,z),radius*1.111,.022,k.zinc,tail,AXIAL,n,.003)
        anchor=(x+.107, -.299 if j in (0,3) else .292 if j in (1,4) else -.254,-(x+.107)*.113)
        # Bend at the fixed end of the hose has a short rigid leg.
        u=1 if j<4 else -1
        points=[(x+.043,y,z),(x+.093,y,z),(x+.113,y,z+u*.009),
                (x+.124,y,z+u*.029),(x+.124,y,z+u*.064),anchor]
        supply_elbow(k,i,j,tail,points,radius*.89)


def worm_clips(k,tail,paths):
    """Worm drives on the four best seen band clamps of 1-2. Keep the
    small housings rigid as the hose changes curvature. Sample the same
    material section and frame as the skin, including the half-frame trip."""
    from mathutils import Matrix
    import region_masts_flex as flex
    # Clock each to leave room to get a driver onto the head.
    for j,clamp,angle,stock in ((0,0,1.18,k.galv),(0,1,2.09,k.barrel),
                                (0,2,1.46,k.galv),(1,1,2.42,k.hot)):
        u,width,_=flex.CINCHES[j][clamp]
        radius=flex.LINES[j][2]
        ref=k.empty('Band keeper',parent=tail)
        ref.rotation_mode='QUATERNION'
        previous=None
        for t,pose in paths.items():
            P=pose[0,j]
            a,c,b=map(Vector,flex.interpolate(P,[u-.001,u,u+.001]))
            X=(b-a).normalized()
            U=X.cross(EY).normalized()
            Y=X.cross(U)
            Z=U*cos(angle)+Y*sin(angle)
            R=Matrix((X,Z.cross(X),Z)).transposed().to_quaternion()
            if previous is not None and R.dot(previous)<0: R.negate()
            ref.location=c+Z*(radius+.0023)
            ref.rotation_quaternion=R
            previous=R
            if len(paths)>1:
                for prop in ('location','rotation_quaternion'):
                    ref.keyframe_insert(data_path=prop,frame=base.frame_at(t))
        if ref.animation_data:
            for fc in ref.animation_data.action.fcurves:
                for key in fc.keyframe_points: key.interpolation='LINEAR'
        w=min(.021,width*1.05)
        k.box('Clamp fold',(0,0,-.0009),(w,.032,.007),k.galv,ref,bevel=.0021)
        k.box('Swaged bridge',(0,.003,.004),(w-.003,.021,.008),stock,ref,bevel=.002)
        k.cyl('Worm sleeve',(0,.003,.008),.0067,.026,stock,ref,LATERAL,14,.001)
        k.cyl('Worm lip',(0,-.011,.008),.0063,.0035,k.oil,ref,LATERAL,14,.0006)
        k.cyl('Worm flats',(0,-.015,.008),.0055,.006,k.bolt,ref,
              (pi/2,angle*2.,0.),6,.0008)
        k.box('Driver slot',(0,-.018,.008),(.0017,.001,.009),k.wash,ref,
              (0,angle*2.,0.),.0004)
        # A short, turned-down tail of strap at the drive exit.
        k.box('Folded strap',(0,.020,-.0032),(w*.76,.014,.003),
              k.zinc,ref,(-.52,0.,0.),.001)

def hose_bake(k):
    import region_masts_flex as flex
    times=[base.THROW]
    if base.SID=='S6':
        times=sorted([base.THROW,base.MAST_LIFT,TRAVEL_END]+[t for f,t in base.samples()])
    paths=flex.solve(STATIONS,base.THROW,TRAVEL_END,base.MAST_LIFT,base.MAST_PARK,TRAVEL,times)
    for i in STATIONS: flex.bundle(k,base.ML['Tail'+str(i)],i,paths,base)
    worm_clips(k,base.ML['Tail1'],paths)

def posts(side,j,u):
    # Corners of the open lattice from shared._ml_tails
    return Vector((.296-.074*j+u*(.665-.022*j),side*(.586+RAIL_PACK-.017*j),1.54+.774*j))

def lattice(k,i,mast):
    """Flanges on the four angles, joint plates and an exposed conduit.
    Nothing across the open side of the cradle."""
    fast=s._Steel(k,mast)
    for o in mast.children:
        if o.name.startswith('MASTS_Mast iron.'):
            # Shims at the four feet spread the wings by 32 mm a side.
            # Stay inside the visor, footing and bearing clearances.
            for v in o.data.vertices:
                if v.co.z>1.41 and abs(v.co.y)>.398:
                    v.co.y+=RAIL_PACK*(1 if v.co.y>0 else -1)
            if o.name.startswith('MASTS_Mast iron.Steel web'):
                # Pull each short top post out to the cheek of the hood.
                # A 50 mm cheek pin has to pass between these two members.
                for v in o.data.vertices:
                    if 4.54<v.co.z<5.54 and .017<v.co.x<.129:
                        v.co.y+=(.055-RAIL_PACK)*(1 if v.co.y>0 else -1)
            if i==1: k._bevel(o,.0024)
            if 'Casting' in o.name: painted(o,k.frame)
    for d in SIDES:
        out=d*EY
        k.box('Mast leg sill',(.299,.571*d,1.571),(1.495,.27,.129),k.frame,mast,bevel=.008)
        for u in SIDES:
            a,b=posts(d,0,u),posts(d,4,u)
            # Each leg has a pair of rolled lips. Let the sun catch the
            # inside one on the truss at frame right.
            for e in SIDES:
                off=out*.011+u*e*.053*EX
                v=b-a
                k.box('Leg flange',.5*(a+b)+off,(.011,.146,v.length),k.hot,mast,
                      EZ.rotation_difference(v.normalized()),.0025)
            for j in range(1,5):
                x,y,z=posts(d,j,u)
                sign=1 if j==4 else -1
                plate=[(x+u*.056,z+.092*sign),(x+u*.054,z-.181*sign),
                       (x-u*.072,z-.163*sign),(x-u*.216,z-.027*sign),
                       (x-u*.205,z+.049*sign),(x-u*.077,z+.096*sign)]
                k.casting('Truss ear',mast,plate,y+d*.058,.015,k.frame,.002)
                for dx,dz in ((.143,.009),(.016,.116)):
                    k.stud(fast,(x-u*dx,y+d*.065,z-sign*dz),out,.031,k.zinc)
        y=d*.612
        x,z=.365,.908
        if (i,d) in CHALK:
            for o in mast.children:
                if o.name.startswith('MASTS_Cabinet') and o.location.y*d>0:
                    painted(o,k.chalk)
        # Hatch gasket, pull, service shutter and hinge barrels.
        for e in SIDES:
            k.box('Hatch lip',(x+e*.318,y,z),(.019,.023,.759),k.frame,mast,bevel=.004)
            k.box('Cross seam',(x,y,z+e*.367),(.62,.021,.016),k.frame,mast,bevel=.003)
            k.cyl('Piano hinge',(x-.313,y+d*.017,z+.188*e),.024,.142,k.zinc,mast,n=10,bevel=.003)
        for v in (-.051,.051):
            fast.member((x+.246,.615*d,z+v),(x+.246,.682*d,z+v),.018,k.frame,sides=8)
        fast.member((x+.246,.677*d,z-.058),(x+.246,.677*d,z+.058),.022,k.hot,sides=8)
        if d==-1:
            k.box('Louvre bezel',(x-.079,.628*d,z+.16),(.274,.023,.173),k.hot,mast,bevel=.008)
            for j in range(4):
                k.box('Louvre',(x-.079,.647*d,z+.103+j*.035),(.244,.041,.016),k.zinc,mast,(d*.39,0,0),.003)
        # Greased bearing cap, key, check paint witness at the axle.
        k.cyl('Bearing seal',(0,d*.646,3.25),.165,.027,k.oil,mast,LATERAL,24,.004)
        k.box('Hinge key',(0,d*.7,3.25),(.131,.019,.034),k.rub,mast,(0,.64*d,0),.003)
        for j in range(4):
            a=(j+.45)*pi/2
            k.stud(fast,(.09*cos(a),d*.692,3.25+.09*sin(a)),out,.028,k.valve if j in (1,2) else k.zinc)
        if d==-1 or i==2:
            # Route from backing gland to the visor actuator, outside the
            # angle, where it cannot enter the swept volume of the carrier.
            pts=[(-.228,d*.51,1.31),(-.281,d*.601,1.471)]
            for j in (0.,.98,1.83,2.88,3.946):
                p=posts(d,j,-1)+EX*.085+out*.079
                pts.append(p)
                k.box('Cable cleat',p-EX*.012-out*.019,(.085,.056,.037),k.zinc,mast,bevel=.005)
            pts.extend([(-.48,d*.583,4.712),(-.422,d*.583,4.81)])
            k.tube('Limit switch line',pts,.015,k.flex,mast,res=2)
            k.cyl('Cabinet gland',(-.247,d*.54,1.409),.058,.124,k.frame,mast,(-.39*d,-.33,0),8,.008)
            k.box('Pilot switch',(-.407,d*.603,4.839),(.159,.125,.142),k.hot,mast,bevel=.018)
    fast.flush('Mast bolts')


def heat_stain(k,i,cover,visor):
    """Local streaks and aged enamel beneath the visor. A little soot
    adheres on the hot, inboard lower side as the S3 ball rolls past.
    This colours the metal alone and follows the hood on closure."""
    m=k.finish('Hood skin '+str(i),VISOR[i-1],.22,.572,33,.00047,1.28)
    weather(m,(.61,.53,.44),(1.115,1.133,1.125),(1.87,1.82,.51),4.2+i*.54)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    paint=p.inputs['Base Color']
    tc=next(v for v in nt.nodes if v.type=='TEX_COORD')
    def node(kind,x,y):
        a=nt.nodes.new('ShaderNode'+kind)
        a.location=x,y
        return a
    link=nt.links.new
    # The flame is below and inboard in each mast's local axes.
    facing=node('VectorMath',-1160,1650)
    facing.operation='DOT_PRODUCT'
    facing.inputs[1].default_value=(-.87,.03,-.56)
    link(tc.outputs['Object'],facing.inputs[0])
    fn=node('TexNoise',-1160,1910)
    fn.inputs['Scale'].default_value=2.45+.6*i
    fn.inputs['Roughness'].default_value=.69
    fn.inputs['Detail'].default_value=5
    link(tc.outputs['Object'],fn.inputs[0])
    mix=node('Math',-910,1650)
    mix.operation='MULTIPLY_ADD'
    mix.inputs[1].default_value=1.45
    link(fn.outputs['Fac'],mix.inputs[0])
    link(facing.outputs['Value'],mix.inputs[2])
    r=node('MapRange',-695,1650)
    r.interpolation_type='SMOOTHERSTEP'
    for j,val in enumerate((.48,1.45,0.,1.),1):
        r.inputs[j].default_value=val
    link(mix.outputs[0],r.inputs[0])
    deposit=node('Math',-458,1630)
    deposit.operation='MULTIPLY'
    link(r.outputs[0],deposit.inputs[0])
    q=deposit.inputs[1]
    q.default_value=.17
    if base.SID=='S3':
        for t,val in ((-3.53,.17),(-3.32,.196),(-3.07,.416),(-2.713,.56),(-2.38,.593)):
            q.default_value=val
            q.keyframe_insert(data_path='default_value',frame=base.frame_at(t))
        nt.animation_data.action.name=k._name('Hood stain '+str(i))
    elif base.SID in ('S4','S5','S6'): q.default_value=.593
    stain=node('MixRGB',-201,1460)
    stain.blend_type='MULTIPLY'
    link(deposit.outputs[0],stain.inputs[0])
    link(paint.links[0].from_socket,stain.inputs[1])
    stain.inputs[2].default_value=(.135,.086,.056,1.)
    link(stain.outputs[0],paint)
    for ob in list(cover.children)+list(visor.children):
        if ob.name.startswith(('MASTS_Hood wall','MASTS_Hood crown',
                               'MASTS_TSM visor','MASTS_Visor cheek')):
            painted(ob,m)

def hood_iron(k,i,cover,visor):
    heat_stain(k,i,cover,visor)
    # Narrow stiffener on the moving cheek and a stationary bearing
    # underneath. No new crosspiece in the carrier's path.
    for d in SIDES:
        y=d*.678
        k.casting('Visor hat section',visor,[(-.102,.151),(-.357,.738),
                  (-.311,.752),(-.044,.167)],y,.016,k.paint if i==2 else k.chalk,.005)
        k.cyl('Hub return',(0,d*.676,0),.138,.017,k.oil,cover,LATERAL,18,.003)
        k.cyl('Hub rim',(0,d*.689,0),.102,.015,k.galv,cover,LATERAL,16,.003)
        k.box('Keeper bar',(.007,d*.725,.001),(.106,.014,.031),k.oxide,cover,
              (0,d*.42+.12*i,0),.004)
        # Fixed stop bracket over the base leg. The two doglegs of the
        # pilot line tuck under the hem on the hot face of the sheet.
        k.casting('Pivot heel',cover,[(-.068,-.63),(-.069,-.251),
                  (.009,-.148),(.109,-.243),(.135,-.63)],d*.639,.017,k.zinc,.005)
        if d<0 or i==2:
            pts=[(-.41,-.395),(-.469,-.365),(-.486,-.285),(-.425,-.218),
                 (-.162,-.185),(-.112,-.146),(-.084,-.076)]
            k.tube('Actuator feed',[(x,d*.651,z) for x,z in pts],.021,k.frame,cover)
            for a,b in ((0,1),(5,6)):
                k.rod('Pilot gland',(pts[a][0],d*.652,pts[a][1]),
                      (pts[b][0],d*.652,pts[b][1]),.038,k.galv,cover,8)
        k.box('Cheek hem',(.385,d*.626,-.66),(.648,.05,.052),k.hot,cover,bevel=.009)
        for a in (-.32,.26):
            k.cyl('Visor stop head',(a,d*.67,-.534 if a<0 else -.654),.027,.045,
                  k.frame,cover,LATERAL,6,.002)

def shell(k,i,visor):
    """Crown lap, rolled lower edges and a bronze lock at each side of
    the round cover. The bearing stays fixed when the visor comes down."""
    cover=visor.parent
    hood_iron(k,i,cover,visor)
    fast=s._Steel(k,visor)
    def arc(r,a,y=0.):
        return Vector((r*sin(radians(a)),y,r*cos(radians(a))))
    for angle,radius in ((-44.5,.896),(29.6,.891)):
        k.cyl('Visor roll',arc(radius,angle),.024,1.396,k.zinc,visor,LATERAL,16,.003)
    for d in SIDES:
        k.tube('Visor lip',[arc(.846,-44+2*j,d*.68) for j in range(38)],.009,k.zinc,visor,res=1)
        for j in range(HOOD_BOLTS):
            p=arc(.818,-42+j*9.97,d*.673)
            k.stud(fast,p,EY*d,.027,k.zinc)
        k.box('Limit plate',(-.391,d*.637,-.543),(.316,.044,.102),k.frame,cover,bevel=.01)
        k.cyl('Bearing boss',(0,.717*d,0),.042,.022,k.rub,cover,LATERAL,8,.003)
        k.tube('Crown return',[arc(.754,-88+4*j,d*.638) for j in range(45)],.009,k.hot,cover)
    # Small irregular crescent losses around the frequently serviced pivot.
    for j in range(CHIPS[i-1]):
        d=SIDES[j%2]
        edge=radians(42 if j==2 else -27+i*11)
        rim=[]
        for a in range(15):
            th=tau*a/15
            w=k.rng.uniform(.55,1.25)
            rim.append((.186*cos(edge)+.05*w*cos(th),.186*sin(edge)+.019*w*sin(th)))
        k.casting('Worn hinge enamel',cover,rim,d*.635,.003,k.hot,.0003)
    fast.flush('Shield tacks')


def mounting_flange(k,port):
    """A thin, folded surround. Fits over the outer 50 mm of the white
    shared doubler and lands on the narrow curb of the socket tray."""
    # The inner two bends clear the socket plate by 2 mm. The outer
    # countersunk flange takes the bolts through to the stage.
    v=[]; f=[]
    for x,w,h,r in [(-.0519,.524,.541,.022),(-.0475,.524,.541,.022),
                    (-.0475,.475,.496,.012),(-.041,.471,.49,.012),
                    (-.037,.466,.485,.012),(-.05,.466,.485,.012)]:
        for j,(u,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for t in range(5):
                a=pi*.5*(j+t*.25)
                v.append((x,u*(w-r)+r*cos(a),b*(h-r)+r*sin(a)))
    for j in range(6):
        for a in range(20):
            b=(a+1)%20
            m=j*20; n=(j+1)%6*20
            f.append((m+a,m+b,n+b,n+a))
    k.mesh('Mounting flange',v,f,k.enamel,port,bevel=.00084)

def scars(k,face,port):
    """Loss of the conversion coat on raised edges and old tool tracks.
    The low-contrast patches sit on physical lands, clear of the stroke."""
    def loss(parent,p,u,v,mat,n=17):
        x,y=Vector(u),Vector(v)
        center=Vector(p)
        normal=x.cross(y).normalized()
        shape=[]
        for j in range(n):
            a=tau*j/n
            shape.append(x*cos(a)*k.rng.uniform(.94,1.)+y*sin(a)*k.rng.uniform(.21,1.5))
        vs=[center+w+normal*h for h in (-.0004,.00039) for w in shape]
        fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        fs.extend((j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n))
        k.mesh('Edge abrasion',vs,fs,mat,parent)
    # Abrasion is concentrated under the sliding catch on the -Y face,
    # where it catches the warm bounce below. Not all of it has reached
    # the metal.
    for x,z,l,r,a,mat in [
            (.097,.239,.049,.004,-.03,k.rub),(.098,.295,.009,.002,-.05,k.zinc),
            (.192,-.221,.016,.003,.12,k.rub),(.179,-.323,.012,.002,-.41,k.hot),
            (.167,.33,.023,.004,-1.11,k.zinc),
            (.096,-.174,.026,.003,.018,k.zinc)]:
        loss(face,(x,-.425,z),(r*cos(a),0,-r*sin(a)),(l*sin(a),0,l*cos(a)),mat)
    for x,z,w,r,m in [(.207,.129,.036,.002,k.rub),(.206,.059,.008,.0022,k.zinc),
            (.067,.322,.02,.002,k.zinc),(.193,.178,.004,.0021,k.zinc),
            (.084,-.273,.022,.002,k.hot),(.204,-.013,.014,.003,k.hot)]:
        loss(face,(x,-.417,z),(r,0,0),(.002,0,w),m)
    for d in SIDES:
        for j in range(3):
            # Spanner sweeps on the tray round three accessible studs.
            y=d*(.332+.027*(j%2))
            z=(.263,-.257,.398)[j]
            loss(port,(-.0195,y,z),(0,.022,.006),(0,.00011,.004),k.hot)
            loss(port,(-.0195,y+.011,z-.008),(0,.015,.005),(0,0,.0018),k.rub)
    for z in (.17,.29,-.24,-.014,-.124):
        # Dark oil retained at the edge of the serrated release key.
        loss(face,(.053,-.419,z),(.0013,0,0),(.0001,0,k.rng.uniform(.01,.04)),k.oil)


def seat_trim(k,i,port):
    """Folded seal bed and instrument disconnects on the vehicle. Keep
    the two main couplers and rectangular outline from the common ship.
    Do not bridge either gap with a tie."""
    n=48 if i==1 else 16
    fast=s._Steel(k,port)
    # Seat the pressed tray on the existing 37 mm socket plate.
    k.box('Socket seal',(-.0275,0,0),(.004,.897,.936),k.rubber,port,bevel=.0018)
    k.box('Socket lining',(-.023,0,0),(.007,.872,.909),k.socket,port,bevel=.0024)
    for d in SIDES:
        k.box('Seal edge',(-.018,.418*d,0),(.006,.014,.874),k.rub,port,bevel=.002)
        for z in (-.389,-.23,-.083,.122,.263,.389):
            k.stud(fast,(-.015,.418*d,z),EX,.013,k.frame)
        # Slotted location bushes. Their contact edges are cleaner
        # than the sheet that collects residues beneath them.
        for j in SIDES:
            p=(0,d*.346,j*.337)
            k.ring('Taper bush',port,p,EX,[(-.023,.046),(-.011,.046),(-.008,.043),
                   (-.008,.036),(.002,.033),(.002,.025),(-.005,.018),(-.02,.018)],k.zinc,n)
            k.cyl('Bushing bore',(-.016,p[1],p[2]),.018,.011,k.cavity,port,AXIAL,n)
        # Two small keyed outlets: different insert diameters.
        y=.119*d
        z=.302
        r=.072 if d<0 else .048
        p=(0,y,z)
        k.box('Signal gang flange',(-.015,y,z),(.012,2.27*r,2.27*r),k.hot,port,bevel=.005)
        k.ring('Feed-through collar',port,p,EX,[(-.013,r),(-.002,r),(.002,.97*r),
               (.002,.87*r),(.007,.85*r),(.007,.748*r),(.003,.692*r),(-.015,.692*r)],k.seat,n)
        k.cyl('Bakelite insert',(-.006,y,z),r*.736,.012,k.rubber,port,AXIAL,n,.002)
        for j in range(8):
            a=tau*(j+.79)/8
            A=(0,y+.50*r*cos(a),z+.50*r*sin(a))
            fast.member(A,(.005,*A[1:]),.009 if d<0 else .006,k.bronze,sides=8)
        for u in SIDES:
            for v in SIDES: k.stud(fast,(-.009,y+u*r*.92,z+v*r*.91),EX,.012,k.frame)
        # Short return at the bottom of the tray.
        fast.member((-.017,.245*d,-.32),(-.017,.045*d,-.32),.011,k.hot,.034)
        k.stud(fast,(-.013,d*.18,-.32),EX,.018,k.bolt)
    fast.flush('Socket fasteners')

def ring_segment(k,name,parent,p,axis,radius,depth,w,a,b,mat,irregular=0.):
    """A part of a band in the plane perpendicular to axis. Broken
    lengths are narrow local burns or scuffs in the grease, not decals."""
    n=max(6,round((b-a)*11))
    M=EZ.rotation_difference(Vector(axis).normalized())
    v=[]; f=[]
    for j in range(n+1):
        t=a+(b-a)*j/n
        dz=1+k.rng.uniform(-irregular,irregular)
        radial=Vector((cos(t),sin(t),0))
        for h,x in ((-.5,0),(.5,0),(.5,1),(-.5,1)):
            v.append(Vector(p)+M@(radial*(radius+depth*x)+EZ*w*h*dz))
        if j:
            u=4*(j-1)
            for h in range(4):
                x=u+h; y=u+(h+1)%4
                f.append((x,y,y+4,x+4))
    u=4*n
    f.extend(((0,3,2,1),(u,u+1,u+2,u+3)))
    return k.mesh(name,v,f,mat,parent,True)

def carrier_lock(k,i,face):
    """Keyed collar on the pintle and its captive locking wire. The
    keeper turns on the shaft when the ground-side piston vents."""
    n=40 if i==1 else 16
    for d in SIDES:
        # The same small stack at each side, all referenced to the same
        # bearing. A locking tab across the head is retained on the fork.
        keeper=k.empty('Pintle release',(.143,0,.012),parent=face)
        for o in list(face.children):
            if o.location.y*d<=0: continue
            if o.name.startswith(('MASTS_Locking clip','MASTS_Clevis head')):
                o.parent=keeper
                o.location-=keeper.location
                if o.name.startswith('MASTS_Locking clip'): painted(o,k.bronze)
        if base.SID=='S6':
            for dt,r in ((-.006,0.),(.009,-2.),(.037,32.),(.068,37.),(.095,35.)):
                keeper.rotation_euler.y=radians(r)
                keeper.keyframe_insert(data_path='rotation_euler',index=1,frame=base.frame_at(base.THROW+dt))
        k.ring('Pintle lip',face,(.143,d*.477,.012),EY*d,
               [(-.014,.079),(.005,.079),(.009,.075),(.009,.069),(.001,.066),(-.015,.066)],k.zinc,n)
        for sign in SIDES:
            # Tags of the lock tab bent against the head.
            k.box('Bent ear',(.043*sign,d*.495,-.0157*sign*d),(.009,.018,.017),
                  k.bronze,keeper,(0,.35*d,0),.001)
        k.cyl('Cotter',(.019,d*.509,-.007*d),.006,.011,k.land,keeper,LATERAL,10,.001)
        k.cyl('Index',(-.019,d*.507,.007*d),.007,.006,k.oil,keeper,LATERAL,8,.001)
        p=(.143,d*.466,.012)
        ring_segment(k,'Hinge witness',face,p,EY*d,.079,.0016,.011,.18,1.29,k.rub,.36)
        # Bolted pressure rib broken by the socket for the swing journal.
        for top in SIDES:
            z=top*.130
            k.box('Keyway land',(.144,d*.426,z),(.062,.011,.064),k.frame,face,bevel=.005)
            k.box('Keyway',(.148,d*.433,z),(.014,.006,.041),k.oil,face,bevel=.002)
            k.cyl('Keyway screw',(.123,d*.435,z),.008,.008,k.zinc,face,LATERAL,8,.001)
            k.box('Edge lap',(.132,d*.410,top*.383),(.122,.02,.024),k.frame,face,bevel=.004)
        for a,b in ((-.29,-.203),(.212,.304)):
            monel(k,face,d,a,b,i==1)
        for z in (-.365,.385):
            k.box('Retaining dog',(.111,.421*d,z),(.039,.023,.043),k.hot,face,bevel=.006)
            k.cyl('Dog screw',(.111,.435*d,z),.011,.015,k.bolt,face,LATERAL,6,.001)
        k.box('End plate folded lip',(.039,d*.408,0),(.009,.011,.737),k.land,face,bevel=.003)
        # Shoulder of the back plate is in shadow under the shutoff block.
        k.box('Hot side gasket',(.23,d*.337,.059),(.009,.078,.551),k.rubber,face,bevel=.004)
        k.box('Strain batten',(.241,d*.337,.059),(.018,.068,.529),k.hot,face,bevel=.006)
        for z in (.297,.118,-.021,-.169):
            k.cyl('Batten screw',(.257,d*.337,z),.016,.018,k.bolt,face,AXIAL,6,.001)

def gland_details(k,i,tail,car):
    """Small mechanical details where the retracted stroke is read."""
    fast=s._Steel(k,tail)
    n=40 if i==1 else 16
    for d in SIDES:
        for z in (.12,.351):
            y=.223*d
            # Split scraper, relief and grease ring remain fixed.
            k.ring('Scraper keeper',tail,(-1.66,y,z),EX,[(-.012,.066),(-.007,.071),
                   (.008,.071),(.008,.065),(.002,.060),(-.012,.06)],k.hot,n)
            k.ring('Seat flange',tail,(-1.581,y,z),EX,[(-.024,.095),(-.013,.101),
                   (0,.101),(0,.079),(-.024,.079)],k.zinc,n)
            # Wipe line and clean land pulled toward the fixed gland.
            x0=next(o.location.x for o in car.children if o.name.startswith('MASTS_Rod shoe')
                    and abs(o.location.z-z)<.01 and o.location.y*d>0)+.049
            # The witness on the guide is short of the moving gland even
            # at full stroke.
            k.cyl('Drop lip',(x0,y,z),.082,.018,k.frame,car,AXIAL,n,.002)
            k.cyl('Rod ferrule',(x0+.015,y,z),.072,.017,k.bolt,car,AXIAL,n,.002)
            k.cyl('Wear band',(x0+.031,y,z),.0602,.014,k.oil,car,AXIAL,n,.0006)
            # The two scraper seals have worn different widths of clean
            # chrome. Turn the object's scratch grain with each rod.
            length=.078 if z<.2 else .058
            k.cyl('Exposed piston',(x0+.038+length*.5,y,z),.0597,length,k.land,car,
                  Quaternion(EY,pi/2) @ Quaternion(EZ,.87*d if z>.2 else 0.),n,.0004)
        # Oiled side seam, drain screw, shear neck and inspection plate.
        k.box('Inspection gasket',(-1.492,d*.413,.22),(.162,.008,.29),k.oil,tail,bevel=.005)
        k.casting('Inspection cover',tail,[(-1.57,.096),(-1.53,.075),(-1.422,.075),
            (-1.405,.096),(-1.405,.301),(-1.44,.357),(-1.545,.357),(-1.57,.338)],
            d*.422,.013,k.cool if d<0 else k.hot,.004)
        for a in (-1.538,-1.435):
            for z in (.111,.316):
                k.stud(fast,(a,d*.428,z),d*EY,.023,k.zinc,k.oil)
        k.cyl('Drain plug',(-1.49,d*.433,.19),.048,.014,k.zinc,tail,LATERAL,n,.004)
        k.cyl('Plug flats',(-1.49,d*.446,.19),.034,.015,k.valve,tail,LATERAL,6,.004)
        k.cyl('Bleed nipple',(-1.49,d*.457,.19),.015,.011,k.rub,tail,LATERAL,8,.003)
        k.box('Corner gusset',(-1.406,d*.39,.366),(.096,.041,.141),k.frame,tail,(0,-.27,0),.008)
        # Polished half moon and fasteners on the scuffed boom shoe.
        if i<3 and d<0:
            ring_segment(k,'Boom shoe rub',tail,(-1.492,d*.439,.19),EY*d,.044,.005,.005,-1.41,.6,k.rub,.6)
    fast.flush('Inspection cover studs')


def ties(k,i,car):
    """Retaining ties through eyes at each of the three hose roots.
    A little set in the bight as the two legs leave the union."""
    import region_masts_flex as flex
    for a,b,r,*_ in flex.LINES[:3]:
        x,y,z=a
        h=-1 if y<0 else 1
        t=r+.01
        # Crimp ears sit below the union and behind the wrench flats.
        A=Vector((x-.056,y+h*.64*t,z-.89*t))
        E=Vector((x-.118,y+h*.63*t,z-.724*t))
        k.cyl('Tie eye',E,.012,.024,k.hot,car,LATERAL,10,.002)
        q=k.rng.uniform(.017,.036)
        points=[A,A-EZ*.007, A-EX*.014-EZ*(q*.79), (A+E)*.5-EZ*q,
                E+EX*.01-EZ*q*.71,E-EZ*.007,E]
        k.tube('Safety tie',points,.0036,k.rub,car,res=1)

def pivot_feed(k,i,mast):
    """Far post of 1-2 at frame right in the shoe view. Route the line
    outboard of the yoke and re-enter the lower edge of the hood cheek."""
    d=1
    rail=s._Steel(k,mast)
    # The rear of an angle is visible here. Add the narrow inner lap to
    # the common web. Keep the bearing-side opening unobstructed.
    a=posts(d,0,-1)
    b=posts(d,4,-1)
    rot=EZ.rotation_difference((b-a).normalized())
    k.box('Mast toe strap',(a+b)*.5+Vector((-.021,-.057,0)),
          (.048,.009,(b-a).length),k.frame,mast,rot,.003)
    def point(t):return posts(d,t,-1)+Vector((-.096,.004,0))
    pts=[(-.259,.458,1.476),(-.396,.512,1.66)]
    for h in (.25,.64,1.02,1.63,2.16,2.77,3.42,3.82):
        p=point(h)
        pts.append(p)
        # Small clip with fasteners toward the inside of the base.
        x,y,z=p
        k.box('Pilot cleat',p+Vector((.021,-.004,0)),(.098,.073,.045),
              k.hot if h in (.64,2.77,3.42) else k.barrel,mast,bevel=.006)
        k.cyl('Clamp neck',p,.029,.046,k.zinc,mast,(.023,-.068,0),10,.003)
        k.stud(rail,(x+.049,y-.041,z),-EY,.023,k.zinc)
    pts.extend([(-.672,.552,4.618),(-.675,.557,4.72),(-.675,.584,4.782)])
    k.tube('Pilot return',pts,.016,k.galv,mast,res=3)
    for dz,r in ((-.035,.031),(.005,.036),(.036,.028)):
        k.cyl('Union flats',point(2.63)+EZ*dz,r,.042,k.zinc if dz==.005 else k.frame,mast,
              (.022,-.069,0),8,.004)
    for j in (1.,2.,3.):
        x,y,z=posts(d,j,-1)
        k.casting('Inside leg plate',mast,[(x-.031,z+.128),(x+.011,z+.128),
               (x+.114,z+.018),(x+.096,z-.034),(x+.015,z-.139),(x-.035,z-.141)],
               y-.058,.021,k.cool if j==2 else k.frame,.004)
        for h in (-.091,.076):
            m=(k.cool if j==3 and h<0 else k.galv if h<0 else k.hot)
            k.stud(rail,(x+.002,y-.069,z+h),-EY,.029 if h<0 else .032,m,k.oil)
        k.stud(rail,(x+.077,y-.069,z),-EY,.031,k.barrel if j==2 else k.bolt,k.oil)
    rail.flush('Inside angles')
    if i==1: dress_post(k,mast,point,rot)

def ferrules(k,i,tail,car):
    """Bell-mouth ferrules and mechanical stops ahead of the flexure.
    At the fixed end a thickened boss leads into the cylinder wall."""
    import region_masts_flex as flex
    n=24 if i==1 else 12
    for j,(a,b,r,*_) in enumerate(flex.LINES):
        rr=r+.01
        # The line moves through a large angle right at each anchor. A
        # spherical swivel in a rolled socket backs the swaged hose end.
        # Its centre is the fixed point of the corresponding rod in flex.
        ball=max(1.384*r,.928*rr)
        q=ball/rr
        lip=max(1.108,q+.09)
        for P,axis,parent in ((a,EX,car),(b,-EX,tail)):
            profile=[(-.78,lip*.95),(-.535,lip),(-.371,lip),
                     (-.26,lip-.042),(-.242,q*.981),(-.552,q*.81),(-.78,q*.787)]
            k.ring('Bell mouth',parent,P,axis,[(x*rr,y*rr) for x,y in profile],
                   k.zinc if j in (0,1) else k.frame,n)
            k.cyl('Ferrule groove',Vector(P)-axis*.438*rr,lip*1.013*rr,.068*rr,
                  k.oil,parent,AXIAL,n)
            globe=[(ball*sin(radians(deg)),ball*cos(radians(deg)))
                   for deg in range(-60,87,12)]
            k.ring('Ball swivel',parent,P,axis,globe+[(ball*.99,ball*.06),(-ball*.87,ball*.06)],
                   k.rub if j in (0,4) else k.hot,n)
        x,y,z=b
        # Curved seat on the supply elbow.
        anchor=Vector((x+.107, -.299 if j in (0,3) else .292 if j in (1,4) else -.254,-(x+.107)*.113))
        u=Vector((x+.124,y,z+(.064 if j<4 else -.064)))-anchor
        u.normalize()
        if j in (0,1,3,4):
            k.rod('Supply boss',anchor+u*.091,anchor+u*.136,rr*1.46,k.frame,tail,n,r2=rr*1.08)
            k.rod('Riser clamp',anchor+u*.127,anchor+u*.153,rr*1.287,k.zinc,tail,8)

def barrel(k,i,tail):
    """Head gland, longitudinal pressure line and split saddles on the
    paired cylinders. Use their actual rolled axes for the clamps."""
    fast=s._Steel(k,tail)
    high=i==1
    n=40 if high else 16
    for ob in list(tail.children):
        if not ob.name.startswith('MASTS_Stem'): continue
        d=1 if ob.location.y>0 else -1
        p=ob.location.copy()
        U=ob.rotation_quaternion@EZ
        def at(dist):
            return p+U*((dist-.749)/-U.x)
        V=Vector((.1136,0,1)).normalized()
        W=d*EY
        if high:
            painted(ob,k.barrel)
            clamp_wear(k,tail,at,U,d)
        k.ring('Shoulder ring',tail,at(1.314),U,[(-.043,.136),(-.038,.152),(-.03,.16),
                (-.018,.161),(-.011,.157),(-.008,.129),(.012,.125),
                (.023,.119),(.023,.111),(-.043,.111)],k.frame,n)
        k.ring('Gland seam',tail,at(1.129),U,[(-.025,.121),(-.012,.132),(.003,.132),
               (.011,.128),(.014,.112),(-.025,.112)],k.oil,n)
        k.ring('Retaining nut',tail,at(1.139),U,[(-.025,.129),(-.021,.149),
               (-.016,.153),(.007,.153),(.013,.147),(.013,.119),(-.025,.119)],k.galv,n)
        # Two rolled clamp rings are already in shared._ml_tails. Finish
        # their edges and the two lugs that tighten each split.
        for x in (.616,1.083):
            for dx,m in [(-.046,k.frame),(.047,k.zinc)]:
                k.ring('Split clamp edge',tail,at(x+dx),U,[(-.011,.12),(-.007,.128),
                       (.004,.13),(.01,.128),(.012,.113),(-.012,.113)],m,n)
            lug=at(x)+W*.131-V*.036
            for h in (-.016,.016):
                k.box('Clamp halves',lug+V*h,(.075,.063,.022),k.frame,tail,(0,.113,0),.003)
            k.rod('Clamp stem',lug-V*.044,lug+V*.042,.009,k.bolt,tail,n=10)
            if high:
                k.rod('Clamp washer',lug-V*.032,lug-V*.026,.019,k.oil,tail,n=16)
                k.rod('Clamp nut',lug-V*.043,lug-V*.031,.014,k.galv,tail,n=6)
                k.rod('Thread',lug-V*.05,lug-V*.043,.009,k.bolt,tail,n=12)
            k.stud(fast,lug+V*.027,V,.029,k.zinc)
        # Small bleeder capillary. On the camera side only one branch
        # sits above the main silhouette. The far pipe remains inboard.
        off=(.103*W+.098*V) if d==-1 else (.02*W+.144*V)
        route=[at(1.269)+off*.83,at(1.266)+off*1.1,at(1.212)+off*1.23,
               at(.464)+off*1.23,at(.435)+off*1.15,at(.428)+off*.74]
        k.tube('Bleed return',route,.012,k.zinc,tail,res=2)
        for x in (.613,1.083):
            k.rod('Saddle',at(x)+off*.731,at(x)+off*1.233,.028,k.frame,tail,10)
            k.rod('Hose stay',at(x-.022)+off*1.229,at(x+.023)+off*1.229,.025,k.bolt,tail,10)
        # A slight stepped GSE collar just proud of the discharge end.
        k.ring('Polished swage',tail,at(.381),U,[(-.036,.124),(-.028,.13),
                (-.016,.132),(.028,.132),(.03,.111),(-.036,.111)],k.rub,n)
        # Bearing surface lapped into the fork arm.
        for dx in (-.026,.021):
            k.ring('Oil track',tail,at(.338+dx),U,[(-.006,.116),(-.004,.119),
                    (.006,.119),(.006,.112),(-.006,.112)],k.oil,n)
    fast.flush('Tie-downs')

def plug_guides(k,i,face,car):
    """Taper dowels provide shear location while the poppets are loaded.
    Their tips are short enough to clear the oblique ejector stroke."""
    n=28 if i==1 else 12
    for d in SIDES:
        for h in SIDES:
            y,z=.346*d,.337*h
            k.cyl('Pilot stem',(.013,y,z),.011,.04,k.land,face,AXIAL,n,.001,r2=.0155)
            k.cyl('Dowel seat',(.023,y,z),.029,.039,k.hot,face,AXIAL,n,.003)
            k.cyl('Seal edge',(.007,y,z),.024,.007,k.rubber,face,AXIAL,n,.001)
        r=.072 if d<0 else .048
        k.cyl('Keyed plug',(.0235,d*.119,.302),r*.85,.032,k.frame,face,AXIAL,n,.002)
        k.cyl('Insert nose',(.010,d*.119,.302),r*.592,.007,k.rubber,face,AXIAL,n,.0015)
    # A one-piece shoe under the two bright piston lands. The rear
    # packing follows the head with the initial 19 mm of motion.
    ang=face.rotation_euler.z
    for d in SIDES:
        y=.223*d
        x=face.location.x+(.222-y*sin(ang))/cos(ang)
        k.box('Guide block',(x+.011,y,.237),(.047,.187,.439),k.frame,
              car,(0,0,ang),.017)
        for z in (.12,.351):
            k.cyl('Ram cushion',(x+.046,y,z),.094,.032,k.hot,car,AXIAL,n,.004)
            k.cyl('Rear seal',(x+.056,y,z),.093,.008,k.oil,car,AXIAL,n,.001)
        # Cold rolled rib under the cap of the casting.
        k.box('End plate lap',(.142,.202*d,.452),(.093,.336,.016),k.hot,face,bevel=.004)

def monel(k,face,d,z0,z1,high):
    """Wire through the pair of drilled hexes. Each leg dips into its
    anchorage at each end and twists around its mate in between."""
    if high and d<0:
        for side in SIDES:
            pts=[]
            for j in range(37):
                f=j/36
                u=f*(1-f)*4
                pts.append((.14+side*.00174*cos(tau*5*f)+.003*u,
                            d*(.442+.008*u+side*.00165*sin(tau*5*f)),z0+(z1-z0)*f))
            k.tube('Twisted monel',pts,.00164,k.rub if side>0 else k.zinc,face,res=1)
        for z in (z0,z1):
            k.cyl('Wire crimp',(.14,.443*d,z),.005,.012,k.hot,face,LATERAL,10,.0012)
    else:
        k.tube('Lockwire',[(.14,.441*d,z0),(.141,.45*d,(z0+z1)*.5),
                           (.14,.441*d,z1)],.0027,k.rub,face)

def outlet_anchors(k,i,car,face):
    import region_masts_flex as flex
    n=20 if i==1 else 12
    ang=face.rotation_euler.z
    for j,(a,b,r,*_) in enumerate(flex.LINES):
        x,y,z=a
        x0=face.location.x+(.228-y*sin(ang))/cos(ang)
        w=r+.01
        # Back-nut, anti-chafe grommet and flats. Body of each fitting
        # meets the back casting on its skew. Retain the gap to the rails.
        k.cyl('Sealing boss',(x0,y,z),w*1.517,.056,k.hot,car,AXIAL,n,.004)
        k.cyl('Riser locknut',(x0+.038,y,z),w*1.31,.028,k.rub if j==4 else k.zinc,car,AXIAL,8,.002)
        k.cyl('Boss grease',(x0+.055,y,z),w*1.091,.009,k.oil,car,AXIAL,n,.0015)

def secondary(k,i):
    """Hold-down II, III or IV. Keep both contacts at their common
    elevations and work outward from the existing anvil/castings."""
    anch=base.ANCHORS[i]
    jaw=base.ML['Clamp'+str(i)]
    shoe=base.SHOES[i]
    for ob in shoe.children:
        if ob.name.startswith('MASTS_Hold pin'):
            if k.pin_mesh is None:
                k.pin_mesh=ob.data.copy()
                k.pin_mesh.name='MASTS_Tapered pin'
                for v in k.pin_mesh.vertices:
                    if v.co.z<0:
                        v.co.x*=.83
                        v.co.y*=.83
                        v.co.z+=.006       # .150 m at the bottom of the shoe
            ob.data=k.pin_mesh
            painted(ob,k.land)
    fixed=s._Steel(k,anch)
    x0,z0=base.JAW_PIVOT[0],base.JAW_PIVOT[2]-base.DECK_Z
    x,z=x0-.194,z0+.199
    for d in SIDES:
        # Pin clears a dog on the rotating jaw. The cylinder and the
        # pneumatic line remain on the fixed cheek after release.
        k.cyl('Rotary dog',(-.194,.26*d,.199),.078,.11,k.frame,jaw,LATERAL,16,.005)
        k.cyl('Lock sleeve',(x,.504*d,z),.068,.119,k.frame,anch,LATERAL,16,.004)
        k.cyl('Lock collar',(x,.566*d,z),.063,.023,k.zinc,anch,LATERAL,12,.003)
        p=k.cyl('Cross lock',(x,.426*d,z),.042,.365,k.rub,anch,LATERAL,16,.003)
        if base.SID=='S6':
            for dt,w in ((-.007,0.),(0,.042),(.016,.127),(.031,.141)):
                pose(p,base.RELEASE+dt,(x,d*(.426+w),z))
        k.tube('Lock feed',[(x-.022,d*.516,z+.048),(x-.122,d*.511,z+.06),
               (x-.16,d*.489,z-.058),(x-.164,d*.486,z-.363),
               (x+.021,d*.484,z-.627),(6.633,d*.533,1.538),
               (6.886,d*.556,1.552),(7.101,d*.503,1.786)],.014,k.hot,anch)
        for xx,zz in ((x-.163,z-.241),(6.61,1.542)):
            fixed.member((xx,d*.344,zz),(xx,d*.538,zz),.063,k.frame,sides=8)
        # Greasy die shoulders and recessed cap screws. Never lift the
        # contact surface from its design elevation.
        p=(base.DIES[0],d*base.DIES[1],base.CONTACT_Z-base.DECK_Z)
        k.ring('Die oil groove',anch,p,EZ,[(-.115,.091),(-.115,.096),(-.110,.097),
                (-.104,.099),(-.096,.096),(-.094,.093),(-.094,.091)],k.oil,24)
        for a in (-.91,.128,1.051,2.075,3.107,4.111):
            k.stud(fixed,(p[0]+.104*cos(a),p[1]+.104*sin(a),2.896),EZ,.011,k.frame)
        # Bearing cover, dowel lock and little pressure witness on the
        # flight shoe. Nothing wraps around its bearing face.
        k.box('Shoe cleat',(5.215,d*.331,5.147),(.252,.019,.042),k.hot,shoe,bevel=.004)
        for xx in (5.147,5.284):
            k.cyl('Shoe dowel',(xx,d*.343,5.147),.012,.017,k.bolt,shoe,LATERAL,8,.002)
        k.cyl('Button',(5.364,d*.183,5.244),.041,.024,k.zinc,shoe,AXIAL,12,.004)
        k.cyl('Flush hex',(5.379,d*.183,5.244),.023,.011,k.frame,shoe,AXIAL,6,.002)
    fixed.flush('Shoulder fasteners')
    heat_hood(k,i)

def heat_hood(k,i):
    """The other three casting hoods close. The east one stays in HOLD.
    A shallow return under the enamel makes a narrow edge against the sky."""
    hinge=base.ML['Cover'+str(i)]
    body=next(c for c in hinge.children if c.type=='EMPTY')
    mat=k.hoods[i-2]
    fast=s._Steel(k,hinge)
    for ob in body.children:
        if ob.name.startswith('MASTS_Heat hood'):
            painted(ob,mat)
        if ob.name.startswith('MASTS_Shield cheek') and i==4:
            painted(ob,k.paint)
    def arc(r,a,y):
        return Vector((r*sin(radians(a)),y,r*cos(radians(a))))
    for d in SIDES:
        # Rolled gasket, doubler under the bearing and small serrations
        # along the back edge of the blast skirt.
        k.tube('Blast skirt hem',[arc(1.653,36+j*2,.669*d) for j in range(40)],.016,k.hot,hinge)
        k.cyl('Hood annulus',(0,d*.674,0),.219,.027,k.frame,hinge,LATERAL,24,.009)
        k.cyl('Hood reveal',(0,d*.694,0),.164,.032,k.zinc,hinge,LATERAL,24,.005)
        # Small bearing retainer and cotters.
        for j in range(6):
            a=tau*(j+.37)/6
            k.stud(fast,(.185*cos(a),d*.687,.185*sin(a)),EY*d,.024,k.zinc)
        for ang in (39.,112.):
            k.rod('Stop reinforcement',arc(1.349,ang,d*.664),
                  arc(1.688,ang,d*.664),.021,k.zinc,hinge,10)
        k.box('Hood key',(.003,d*.768,.012),(.086,.019,.018),k.frame,hinge,(0,.57,0),.004)
    fast.flush('Annulus retainer')


def patch(k,parent,p,u,v,m,seed,depth=.0005):
    """A narrow, ragged-edged contact print. u along the mark, v across."""
    g=Random(seed)
    u,v=Vector(u),Vector(v)
    w=u.cross(v).normalized()*depth
    edge=[]
    for j in range(14):
        a=tau*j/14
        edge.append(Vector(p)+u*cos(a)*g.uniform(.78,1.05)+v*sin(a)*g.uniform(.21,1.62))
    vs=[pt+w*q for q in (-.4,1.) for pt in edge]
    fs=[tuple(reversed(range(14))),tuple(range(14,28))]
    fs.extend((j,(j+1)%14,(j+1)%14+14,j+14) for j in range(14))
    return k.mesh('Contact print',vs,fs,m,parent)

def dry_break(k,face,port,tail):
    """S-IC end of the joint. The spring guides are proud of the poppets
    yet behind the 13 mm sealing plane. Keep the seat under the pins dark."""
    for d in SIDES:
        y=d*PORT_SPACING
        r=.043 if d<0 else .029
        # Recessed turned button, dark dished centre, bright contact notch.
        k.ring('Thrust pad',port,(0,y,0),EX,[(.007,1.27*r),(.009,1.27*r),
               (.012,1.21*r),(.012,1.01*r),(.011,.99*r),(.007,.99*r)],k.seat,36)
        k.cyl('Service spindle',(.009,y,0),r*.54,.004,k.frame,port,AXIAL,8,.0016)
        k.cyl('Spindle end',(.0113,y,0),r*.31,.002,k.bolt,port,AXIAL,16,.0007)
        k.box('Spindle slot',(.0123,y,0),(.0012,r*.11,.482*r),k.oil,port,(d*1.15,0,0),.00065)
        # Elliptical polished arcs left where the seal seats repeatedly.
        for a,b in ((.22,1.41),(2.14,2.52),(3.12,3.72)):
            ring_segment(k,'Spanner burnish',port,(.0065,y,0),EX,.158,.0016,.0026,
                         a+.39*d,b+.39*d,k.land,.51)
        for a in (.59,1.976,4.42):
            ang=a+.24*d
            p=Vector((-.009,y+.18*cos(ang),.18*sin(ang)))
            patch(k,port,p,(0,-.012*sin(a),.012*cos(a)),(0,-.002*cos(a),-.002*sin(a)),
                  k.rub,round(84*a))
        # A partial rotation of the two safety keys at carrier throw.
        # Inspection colour is a brush stroke on paint, never lettering.
        keeper=next(o for o in face.children if o.name.startswith('MASTS_Pintle release')
                    and any(v.name.startswith('MASTS_Clevis head') and v.location.y*d>0
                            for v in o.children))
        patch(k,keeper,(.032,d*.499,-.009*d),(.003,0,.012),(.003*d,0,-.001),k.dye,13)
    # The two painted ribs on the ejector get spanner scars under the
    # bleed screw, and loss along the wrench edge of its inspection cover.
    for z0,x0,length,half,ang,m in [
            (.22,-1.56,.027,.003,.03,k.bolt),(.31,-1.43,.018,.004,.15,k.oxide),
            (.106,-1.548,.016,.002,-.2,k.rub),(.088,-1.479,.025,.003,-1.45,k.bolt),
            (.136,-1.48,.019,.007,-.66,k.wash),(.142,-1.493,.02,.004,.27,k.wash),
            (.239,-1.51,.039,.003,-1.36,k.rub),(.26,-1.528,.012,.002,.8,k.rub),
            (.239,-1.468,.015,.002,.26,k.oxide),(.115,-1.42,.033,.003,.05,k.rub)]:
        u=Vector((sin(ang),0,cos(ang)))
        patch(k,tail,(x0,-.4285,z0),u*length,u.cross(EY)*half,m,int(z0*4000))
    # Safety wire passed through the opposite pair, clear of the drain.
    for x,side in ((-1.538,-1),(-1.435,1)):
        for w in SIDES:
            pts=[]
            for j in range(27):
                t=j/26
                bend=t*(1-t)*4.
                points=Vector((x+.009*bend*side,-.441-.0044*bend,.111+.205*t))
                pts.append(points+Vector((.00148*w*sin(8*pi*t),.00148*w*cos(8*pi*t),0)))
            k.tube('Cover lockwire',pts,.0015,k.galv if w==1 else k.hot,tail)
    # The casing has a folded return underneath with a drain fitting,
    # recessed strainer, gasket and staggered clinch nuts.
    k.box('Sump gasket',(-1.46,-.158,.010),(.201,.377,.012),k.wash,tail,bevel=.005)
    k.box('Sump flange',(-1.46,-.158,.001),(.183,.363,.012),k.hot,tail,bevel=.004)
    k.cyl('Sump pad',(-1.444,-.184,-.008),.052,.011,k.oil,tail,n=16,bevel=.002)
    k.cyl('Sump plug',(-1.444,-.184,-.017),.038,.019,k.galv,tail,(0,0,.27),6,.002)
    k.cyl('Sump plug seat',(-1.444,-.184,-.027),.016,.004,k.frame,tail,n=8,bevel=.001)
    for j,(x,y) in enumerate(((-1.391,-.312),(-1.529,-.281),(-1.391,.001),(-1.529,-.004))):
        k.cyl('Sump bolt',(x,y,-.012),.012,.018,k.cool if j==2 else k.zinc,tail,
              (0,0,(j+1)*.82),6,.0017)

def supply_elbow(k,i,j,tail,p,r):
    """Cold bent hard line ending in a brazed slip joint. Blend each
    knuckle through a short arc with straight runs between the bends."""
    pts=list(map(Vector,p))
    profile=[pts[0]]
    for l in range(1,len(pts)-1):
        a,b,c=pts[l-1:l+2]
        u=.49 if l!=1 else .35
        left,right=b.lerp(a,u),b.lerp(c,.18 if l==len(pts)-2 else .48)
        for h in range(6):
            v=h/5
            profile.append(left.lerp(b,v).lerp(b.lerp(right,v),v))
    profile.append(pts[-1])
    k.tube('Supply elbow',profile,r,k.galv if j in (2,3) else k.barrel,tail,res=3 if i==1 else 1)
    if i!=1: return
    end=pts[-1]
    normal=(pts[-2]-end).normalized()
    # Ferrule, spun lip and the narrow gasket under the flats.
    k.rod('Brazed collar',pts[0]+.021*EX,pts[0]+.031*EX,r*1.19,k.bronze,tail,16)
    k.rod('Crimp land',pts[0]+.031*EX,pts[0]+.039*EX,r*1.15,k.rub,tail,16)
    # Route of no. 3 lands in the space between two barrels.
    if j==2:
        k.rod('Supply boss',end+normal*.082,end+normal*.139,r*1.45,k.frame,tail,16,r2=r*1.08)
        k.rod('Riser clamp',end+normal*.13,end+normal*.151,r*1.41,k.chromate,tail,8)
    if j in (2,3,4):
        k.rod('Riser seal',end+normal*.151,end+normal*.158,r*1.12,k.oil,tail,16)
    # Angled safety wire from the return locknut to a drilled shoulder.
    if j in (2,3):
        a=pts[0]-EY*r*1.18
        b=end+normal*.138-EY*r*.86
        mid=a.lerp(b,.5)-EY*.029-EZ*(.011 if j==2 else .019)
        # Pair of drawn strands, seated below the surface of each flat.
        # A continuous polished cylinder here made a single white streak.
        axis=(b-a).normalized()
        across=axis.cross(EY).normalized()
        down=axis.cross(across)
        for side in SIDES:
            path=[]
            for h in range(49):
                u=h/48
                phase=tau*(6.25 if j==2 else 5.5)*u
                lay=across*cos(phase)+down*sin(phase)
                path.append(a.lerp(mid,u).lerp(mid.lerp(b,u),u)+lay*(side*.00129))
            k.tube('Riser safety',path,.0013,k.galv if side<0 else k.rub,tail)

def clamp_wear(k,tail,at,axis,d):
    """Oil, old clamping shadows and marks in the barrel's rubbed finish.
    Four strap edges each side and a partial ring from a shifted support."""
    for j,(x,a,b) in enumerate(((.553,.46,2.31),(.68,1.06,2.28),
                                (1.016,.39,1.88),(1.149,1.71,2.3))):
        ring_segment(k,'Clamp print',tail,at(x),axis,.1146,.0011,
                     .011 if j!=1 else .017,a+d*.53,b+d*.53,k.oil if j%2 else k.rub,.47)
    if d<0:
        ring_segment(k,'Old clamp position',tail,at(.746),axis,.1148,.0016,
                     .014,-.49,1.27,k.oxide,.26)


def dress_post(k,mast,point,rot):
    """Cable clipped outside the oil line. The backing cleats are seen
    from inside the open mast in the shot past the releasing jaw."""
    import region_masts_flex as flex
    path=[]
    axis=rot@EZ
    for j,h in enumerate((.25,.64,1.02,1.63,2.16,2.77,3.42,3.82)):
        p=point(h)
        q=p+Vector((-.053,-.007,.002 if j==5 else 0))
        path.append(q)
        # Asymmetric rolled clip, insulating sleeve, shoulder and bolt
        # at the inside end. Two straps have since been replaced.
        m=k.galv if j in (1,3,6) else k.barrel
        k.box('Saddle web',q+EX*.019,(.046,.041,.027),m,mast,rot,.003)
        k.cyl('Saddle',q,.016,.035,m,mast,rot,12,.0026)
        k.cyl('Saddle bush',q,.011,.047,k.rubber,mast,rot,12,.002)
        for sign in SIDES:
            k.cyl('Packing edge',p+axis*sign*.026,.0205,.009,k.oil,mast,rot,12,.001)
        # Binders on the back of the pilot line. Short crimp barrel and
        # a lock screw at the joint, between the pressed outer plates.
        k.cyl('Clamp shoulder',p-.038*EY,.016,.011,m,mast,LATERAL,16,.0014)
        k.cyl('Clamp head',p-.049*EY,.012,.014,k.hot if j in (3,5) else k.zinc,
              mast,(pi/2,j*.82,0.),6,.002)
    # Turn the ends back into the gland rather than leaving them in air.
    k.tube('Pilot pig tail',[path[0],path[0]-.036*axis,
           path[0]-.083*axis+.009*EX,path[0]-.127*axis+.032*EX,(-.34,.53,1.535)],.008,k.flex,mast)
    k.tube('Pilot return boot',[path[-1],path[-1]+.046*axis,
           path[-1]+.085*axis+.021*EX,(-.674,.555,4.655)],.008,k.flex,mast)
    flex.loom(k,mast,path,base)
    # Gland at the transition to hard line, old packing and the wiped tip.
    for j,(dz,rad,w,m) in enumerate(((-.076,.022,.026,k.galv),(-.054,.024,.014,k.oil),
               (-.019,.031,.008,k.oil),(.056,.023,.018,k.wash),(.071,.021,.016,k.rub))):
        k.cyl('Union land',point(2.63)+axis*dz,rad,w,m,mast,rot,16,.002)
    # Formed cheek washes catch the lower edge without tracing the entire
    # truss in light. A worn spanner print at each of the two working bays.
    for j in (2,3):
        p=posts(1,j,-1)-EY*.0685
        for h,(x,z) in enumerate(((.002,-.091),(.002,.076),(.077,0.))):
            c=p+x*EX+z*EZ
            k.cyl('Cheek washer',c-.001*EY,.0245 if h<2 else .026,.004,k.oil,mast,LATERAL,18,.001)
            if h==2 or j==2 and h==1:
                k.cyl('Stud return',c-.021*EY,.008,.01,k.bolt,mast,LATERAL,12,.0014)
                k.cyl('Witness',c-.026*EY,.004,.002,k.wash,mast,LATERAL,10,.0005)
            if h<2:
                k.tube('Washer scuff',[c+.025*(EX*cos(-.28+l*.166)+EZ*sin(-.28+l*.166))
                       for l in range(13)],.0027,k.hot if h==0 else k.rub,mast)
        # The short weld joins the doubler to the angle. Its outline
        # picks up the original heat scale, with primer showing in breaks.
        rng=Random(53*j)
        a=p-.032*EX+.008*EY
        for z0,z1 in ((-.128,-.024),(-.009,.117)):
            k.tube('Fillet weld',[a+Vector((rng.uniform(-.001,.001),
                     rng.uniform(-.0015,.001),z0+(z1-z0)*l/19))
                     for l in range(20)],.006,k.galv if j==2 else k.frame,mast)
        for h in range(10):
            q=p+EX*rng.uniform(-.028,.023)+EZ*rng.uniform(-.091,.097)
            patch(k,mast,q,EZ*rng.uniform(.005,.026),-EX*rng.uniform(.002,.01),
                  (k.oxide,k.hot,k.oil,k.rub)[(h+j)%4],h*j)
        # Paired drillings are wired on just one of the two joints.
        if j==2:
            for w in SIDES:
                pts=[]
                for l in range(22):
                    t=l/21
                    pts.append(p+Vector((.002+.009*(4*t*(1-t))+.0019*w*sin(t*18),
                                       -.017-.014*(4*t*(1-t))+.0019*w*cos(t*18),-.091+.167*t)))
                k.tube('Angle wire',pts,.0021,k.zinc if w>0 else k.rub,mast)
    # The cadmium finish is broken through on the inside edge facing
    # the working clearance of the boom. No added width to that clearance.
    for ob in list(mast.children):
        if not ob.name.startswith('MASTS_Leg flange') or ob.location.x>-.4: continue
        if ob.location.y<0: continue
        painted(ob,k.barrel if ob.location.x<-.475 else k.cool)
        rng=Random(124+int(1000*ob.location.x))
        for j in range(15):
            z=rng.choice((-.8,-.1,.38,.76,1.15))+rng.uniform(-.082,.082)
            p=(rng.uniform(-.002,.002),-.073,z)
            patch(k,ob,p,(rng.uniform(-.001,.001),0,rng.uniform(.006,.048)),
                  (-rng.uniform(.001,.0032),0,0),
                  (k.hot,k.oxide,k.rub,k.frame)[(j+1)%4],113+j)


def retouch(k,face,tail,mast):
    """Residual paint on a dozen bolt heads down the accessible sides.
    The fitted heads keep their angle. The brush never hit the same
    place twice. These do not cover the drillings or replace fasteners."""
    rng=Random(5026)
    spots=[]
    for z in (-.29,-.203,.212,.304):
        spots.append((face,(.14,-.425-.654*.031,z)))
    for x in (-1.538,-1.435):
        for z in (.111,.316):
            spots.append((tail,(x,-.428-.654*.023,z)))
    for j in (2,3):
        x,y,z=posts(1,j,-1)
        for dz,w in ((-.091,.029),(.076,.032)):
            spots.append((mast,(x+.002,y-.069-.654*w,z+dz)))
    materials=(k.oxide,k.cool,k.hot,k.dye,k.oxide,k.cool,k.frame,k.cool,
               k.barrel,k.oxide,k.cool,k.barrel)
    for j,((parent,center),m) in enumerate(zip(spots,materials)):
        a=rng.uniform(.46,2.55)
        u=Vector((cos(a),0,sin(a)))
        v=u.cross(EY)
        p=Vector(center)+v*rng.uniform(.0032,.0061)
        patch(k,parent,p,u*rng.uniform(.0041,.007),v*rng.uniform(.0016,.0033),m,123+j)

def build():
    c=base.package('MASTS')
    k=Shop(c)
    for i in STATIONS:
        mast=base.MASTS[i]
        tail=base.ML['Tail'+str(i)]
        visor=base.ML['Visor'+str(i)]
        port=receiver(k,i)
        mounting_flange(k,port)
        seat_trim(k,i,port)
        car,face=carrier(k,i,tail)
        crosshead(k,i,tail,car,face)
        plug_guides(k,i,face,car)
        outlet_anchors(k,i,car,face)
        carrier_lock(k,i,face)
        if i==1: scars(k,face,port)
        gland_details(k,i,tail,car)
        if i==1:
            dry_break(k,face,port,tail)
            retouch(k,face,tail,mast)
        terminations(k,i,tail,car,face)
        ties(k,i,car)
        barrel(k,i,tail)
        ferrules(k,i,tail,car)
        lattice(k,i,mast)
        pivot_feed(k,i,mast)
        shell(k,i,visor)
    hose_bake(k)
    for i in RESTRAINTS: secondary(k,i)
