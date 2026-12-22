"""Delivery car 07. All relief on shared hardware travels with its original root.
Local +X south, +Y east. Front-facing lathe recipes use D=-Y, out towards
the camera west of the joint. Distances in metres.

The common root owns all motion. Shop batches fine work by material.
CAR_07_ and CAR_Line_ come from base.incoming. CAR_K2_ contains the
close-up hardware, CAR_Cap_ the crown, CAR_Drive_ the ten rotating sets
of returned paint and CAR_Face_ the door and receiver work.

For a lighting change, see enamel, satin, aged_nut, weather_cap and pigment.
All image samplers share three private, non-colour roughness images.
The wire sweep follows the original SW fastener centres in car space.
"""
import math
from math import sin, cos, pi, tau
import random

import bpy
import bmesh
from mathutils import Vector
import base
import shared

SEED = 73211
LACQUER_SEED = SEED - 67
SCORE_SEED = SEED + 25
CHIP_SEED = SEED + 91
WIRE_MASTER_VERTS = 45 * 7  # original centreline samples and radial divisions
THREAD_SAMPLES = 246
THREAD_PITCH = .0042
RIM_DIVISIONS = 72
SLEEVE_BANDS = 15
STRING_PITCH = .16
CELLS_PER_STRING = 4
WIRE_TURNS = 11
WIRE_SECTIONS = WIRE_TURNS*22
WIRE_RADIUS = .00235
PLATE_RIVETS = 2
CHEEKS = 4
RUBS = 2
BOLTS_PER_EDGE = 11
FLAT_SCARS = 2
PX, PD, PZ = -base.SW[1], -base.SW[0], base.SW[2]
FX, FZ = PX-.277, .262
EAR = PD+.624

class Shop(shared._Build):
    """Use shared dimensions, bevels and batching under the 07 pivot."""
    def __init__(self,col,c):
        self.p='CAR_K2_'
        self.root=c
        self.collection=col
        self.m={m.name[7:]:m for m in bpy.data.materials if m.name.startswith('CAR_07_')}
        self.f=shared._Fittings(self)
        self.random=random.Random(SEED)
        self.textures={}

    def parts(self,label):
        return [o for o in self.collection.objects if o.name.startswith('CAR_07_'+label)]

    def turn(self,mat,x,z,profile,n=64,phase=0.,flat=False):
        """Open section from the buried back, over bevels, in toward bore.
        Each (D, radius) pair is a station in the profile. Keep flats flat.
        """
        ring=[(cos(i*tau/n+phase),sin(i*tau/n+phase)) for i in range(n)]
        v=[(x+r*u,-d,z+r*w) for d,r in profile for u,w in ring]
        faces=[]; norm=[]
        for k,((d,r),(e,s)) in enumerate(zip(profile,profile[1:])):
            for i in range(n):
                a=k*n+i; b=k*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
                norm.append((not flat) and abs(e-d)>1.e-6)
        self.f.add(mat,v,faces,norm)

    def end(self,mat,x,z,d,r,n=48):
        self.f.rod(mat,(x,-d+.001,z),(x,-d,z),r,n)

    def flush(self,group):
        for mat,(v,f,s) in self.f.groups.items():
            o=self.mesh(group+' '+mat.name.removeprefix(self.p).removeprefix('CAR_K2_'),v,f,mat)
            o.data.polygons.foreach_set('use_smooth',s)
            o.data.set_sharp_from_angle(angle=.53)
        self.f.groups.clear()


def stock(b):
    """Keep replacement metals slightly different from older forgings."""
    for name,col,m,r in [
        ('Nickel','#CED0C7',.84,.235),('Cold steel','#99A5AA',.73,.30),
        ('Lead grey','#53585C',.68,.38),('Blued','#343B40',.62,.355),
        ('Groove','#201F20',.26,.48),('Lockwire','#E2DFD3',.89,.185),
        ('Tie end','#BCC4C2',.72,.235),
        ('Lacquer','#E44727',.09,.365),('Undercoat','#A87434',.19,.53),
        ('Bright cut','#D5D7CF',.78,.24),('Strike','#6E6A64',.60,.47)]:
        b.m[name]=b.mat(name,col,m,r)


def detail_shared(b):
    """Refinish selected loose pieces of the shared fittings batch. Identify
    the *complete* islands by size and bounds to leave unrelated pieces alone.
    The SW anchors, wire sweep, K2 backing and witness get closer tooling below.
    """
    for o in b.parts('Small fittings'):
        mat=o.active_material.name[7:]
        if mat not in ('alloy','ink','red','Titanium forgings'): continue
        me=bmesh.new(); me.from_mesh(o.data)
        remove=[]; rims=[]
        for seed in me.verts:
            if seed.tag: continue
            if seed.co.x<3.39 or seed.co.z<3.95 or seed.co.y>-2.34: continue
            seed.tag=True; island=[seed]
            for p in island:
                for e in p.link_edges:
                    q=e.other_vert(p)
                    if not q.tag:
                        q.tag=True
                        island.append(q)
            x,y,z=sum((v.co for v in island),Vector())/len(island)
            if not (x>3.44 and y<-2.48 and 4.<z<4.84): continue
            count=len(island)
            if ((mat=='alloy' and count==WIRE_MASTER_VERTS and y<-2.66)
                or (mat=='ink' and (count==12 or count==8))
                or (mat=='red' and count==8)):
                remove.extend(island)
            elif mat in ('alloy','Titanium forgings') and count in (8,12,36):
                rims.extend({e for v in island for e in v.link_edges})
        if remove: bmesh.ops.delete(me,geom=remove,context='VERTS')
        if rims:
            bmesh.ops.bevel(me, geom=rims, offset=.0026, segments=3, profile=.5,
                            affect='EDGES',clamp_overlap=True)
        me.to_mesh(o.data); me.free(); o.data.update()
    for o in b.parts('Clevis ear'):
        if o.location.x>0 and o.location.y<0:
            o.modifiers[0].segments=12
    for o in b.parts('Lock nut'):
        if o.location.x>0 and o.location.y<0:
            o.modifiers[0].segments=6
            for p in o.data.polygons: p.use_smooth=False
            o.active_material=b.m['Cold steel']
    for o in b.parts('Wear band'):
        if o.location.x>0 and o.location.y<0:
            o.modifiers[0].segments=5

def washers(b):
    """Raised lands, slight fresh crescent where the socket slipped, black
    centre caps drilled to receive both strands of 4.7 mm lockwire.
    """
    m=b.m
    for sign in (-1,1):
        x,z=FX,PZ+sign*FZ
        b.turn(m['Groove'],x,z,[(2.621,.083),(2.625,.083),(2.627,.081),(2.627,.075)])
        b.turn(m['Lead grey'],x,z,[(2.624,.078),(2.626,.080),(2.630,.080),
                (2.631,.079),(2.631,.076)])
        b.turn(m['Cold steel'],x,z,[(2.630,.0777),(2.631,.0793),(2.637,.0793),
                (2.639,.0784),(2.639,.07724),(2.642,.07724),(2.644,.07825),
                (2.646,.07825),(2.648,.0759),(2.648,.057),(2.647,.056),(2.646,.049)])
        b.turn(m['Groove'],x,z,[(2.6455,.0559),(2.648,.0559),(2.6487,.0544),
               (2.6487,.036)])
        b.turn(m['Bright cut'],x,z,[(2.6479,.0695),(2.6483,.0695),(2.6483,.0682),(2.6479,.0682)])
        b.turn(m['Groove'],x,z,[(2.668,.029),(2.6695,.029),(2.6695,.021)],48)
        b.turn(m['Blued'],x,z,[(2.667,.0225),(2.6695,.024),(2.675,.024),
                (2.677,.0215),(2.677,.011)],6,flat=True)
        b.turn(m['Nickel'],x,z,[(2.676,.013),(2.6774,.012),(2.6774,.0092),
               (2.6756,.0074)],40)
        b.turn(m['Groove'],x,z,[(2.677,.00755),(2.669,.00755)],40)
        b.end(m['Groove'],x,z,2.6696,.0084,32)
    b.flush('Anchor')

def wire(b):
    """Same centreline and turn count as shared. Closed-up final twists,
    unequal short tails tucked back against the flats. No free wires in the nip.
    """
    for j in (-1,1):
        pts=[]
        for i in range(WIRE_SECTIONS+1):
            u=i/WIRE_SECTIONS
            a=tau*WIRE_TURNS*u + .44*sin(3*pi*u)+.13*sin(17*pi*u)+.29
            h=sin(pi*u)
            x=FX-.034*h+.0013*sin(4*pi*u)*h
            d=2.6745+.012*sin(pi*min(1,u*7)/2)*sin(pi*min(1,(1-u)*7)/2)
            r=.00256+.00016*sin(4*pi*u)
            pts.append((x+j*r*cos(a),-(d+j*r*sin(a)),PZ+(2*u-1)*FZ))
        b.f.tube(b.m['Lockwire' if j==1 else 'Tie end'],pts,WIRE_RADIUS,12)
        # Returned wire runs through a cross-hole, re-twisted hard on the head.
        z=PZ+j*FZ
        trail=[]
        for i in range(58):
            u=i/57
            a=2.25*tau*u
            trail.append((FX+j*(.002+.033*u),-(2.674+.005*sin(pi*u)+.0012*sin(a)-.008*u**4),
                          z+j*(.001+.010*sin(u*pi*.86)+.0016*cos(a))))
        b.f.tube(b.m['Tie end'],trail,.00185,10)
    b.flush('Safety wire')

def plate(b):
    """Rolled edge under the original stamp, two dished rivet beds."""
    m=b.m
    b.box('K2 bedding',(3.756,-2.625,4.08),(.282,.005,.096),m['Groove'],.0022)
    b.box('Shoe plate rolled rim',(3.756,-2.629,4.08),(.277,.009,.092),m['Cold steel'],.0036)
    b.box('Shoe plate ink',(3.756,-2.63325,4.08),(.270,.0015,.085),m['ink'],.00065)
    for ob in b.parts('Plate text'):
        if ob.data.body.startswith('K2'):
            ob.location.y=-2.6341
            ob.data.extrude=.00036
            ob.data.bevel_depth=.00018
            ob.data.resolution_u=10
    for i in range(PLATE_RIVETS):
        x,z=3.756+(i-.5)*.239,4.08+(.0006 if i else -.0007)
        b.turn(m['Groove'],x,z,[(2.633,.011),(2.6344,.011),(2.6344,.006)],32)
        b.turn(m['Nickel'],x,z,[(2.634,.009),(2.6348,.009),(2.6356,.0084),
                  (2.6364,.0078),(2.6373,.0055),(2.6375,.0038),
                  (2.6375,.0024),(2.636,.0014)],32)
        b.end(m['Lead grey'],x,z,2.6363,.002,24)
    for i in (-1,1):
        # Keep the two diagonal stripes flush in the baked enamel.
        b.box('Slash',(3.7785+i*.0435,-2.62447,4.732),(.038,.0012,.114),
              m['ink'],.00048,rot=(0,.4,0))
    b.flush('K2 rivets')

def locknut(b):
    """Several visible lands separate the journal, thrust washer and hex.
    Keep the shared bevel width and nominal wrench size."""
    m=b.m
    x,z=PX,PZ
    b.turn(m['Groove'],x,z,[(2.618,.1799),(2.631,.1799),(2.634,.1795),(2.634,.172)],96)
    b.turn(m['Lead grey'],x,z,[(2.632,.1796),(2.639,.1796),(2.647,.1796),
        (2.651,.1794),(2.652,.176),(2.652,.162)],96)
    b.turn(m['Cold steel'],x,z,[(2.651,.1705),(2.654,.171),(2.656,.170),
        (2.657,.168),(2.657,.165)],96)
    b.turn(m['Blued'],x,z,[(2.656,.1685),(2.658,.1695),(2.663,.1695),
        (2.664,.168),(2.664,.166)],96)
    b.turn(m['Groove'],x,z,[(2.663,.1685),(2.670,.1685),(2.670,.167)],96)
    b.turn(m['Lead grey'],x,z,[(2.670,.168),(2.671,.1695),(2.675,.1695),
        (2.676,.168),(2.676,.166)],96)
    b.turn(m['Cold steel'],x,z,[(2.708,.1585),(2.712,.1615),(2.716,.1615),
          (2.719,.159),(2.719,.150),(2.718,.1485),(2.718,.140),
          (2.719,.139),(2.719,.132),(2.717,.130),(2.714,.124),(2.714,.095)],112)
    b.turn(m['Groove'],x,z,[(2.713,.1265),(2.72,.1265),(2.72,.097)],96)
    b.turn(m['Groove'],x,z,[(2.774,.061),(2.7755,.061),(2.7755,.044)])
    b.turn(m['Nickel'],x,z,[(2.775,.0595),(2.776,.059),(2.776,.0565),
               (2.775,.0555)])
    b.turn(m['Blued'],x,z,[(2.7745,.054),(2.7775,.054),(2.7785,.0525),
        (2.7785,.031),(2.7775,.030),(2.775,.030)],6,flat=True)
    b.end(m['Groove'],x,z,2.7755,.031,48)

    b.flush('Nut lands')

def paint(b):
    """Torque lacquer follows the rolled front lip of the hex. An uneven
    stripe of dried paint, thinning over the chamfer and at the brush lift."""
    rg=random.Random(LACQUER_SEED)
    m=b.m
    # Each D,H vertex rides the local contour then gets a fine raised meniscus.
    face=[(2.7785,.042),(2.7785,.045),(2.7775,.0467),(2.776,.047),
          (2.7755,.053),(2.7755,.0555),(2.7761,.0565),(2.776,.059),
          (2.7755,.061),(2.775,.062),(2.775,.099253)]
    for i in range(1,12):
        a=i*pi/22
        face.append((2.766+.009*cos(a),.099253+.009*sin(a)))
    face += [(2.76,.108253),(2.735,.108253),(2.72,.108253)]
    washer=[(2.72,.10885),(2.72,.1258),(2.719,.127),(2.719,.136),(2.719,.139),
            (2.718,.14),(2.718,.1485),(2.719,.15),(2.719,.1545)]
    for contour in (face,washer):
        pieces=[]
        for (d,w),(d2,w2) in zip(contour,contour[1:]):
            n=math.ceil(math.hypot(d-d2,w-w2)/.0018)
            pieces.extend([(d+(d2-d)*k/n,w+(w2-w)*k/n) for k in range(n)])
        pieces.append(contour[-1])
        v=[]; f=[]
        across=22
        for i,(d,w) in enumerate(pieces):
            u=i/(len(pieces)-1)
            va=pieces[min(i+1,len(pieces)-1)]
            vb=pieces[max(i-1,0)]
            L=max(.000001,math.hypot(va[1]-vb[1],vb[0]-va[0]))
            out=(va[1]-vb[1])/L,(vb[0]-va[0])/L
            dx=.0014*sin(6*u)+.0007*sin(17*u)+(-.00028 if contour is washer else 0)
            width=.0094+.0015*cos(5*u)+.001*sin(22*u)+rg.uniform(-.0007,.0007)
            end=min(1,i/3.,(len(pieces)-i-1)/3.)
            for j in range(across+1):
                a=2*j/across-1.
                clump=1-.18*math.exp(-((u-.58)/.039)**2)*(1-a)
                radius=width*(.71+.29*end)*(a+.027*sin(i*.58+j))*clump
                texture=sin(j*2.75+.12*i)+.38*cos(j*1.9-.21*i)
                h=.00008+(.00094+.00018*texture+.00058*cos(3.5*u))*(1-abs(a)**4)*(.24+.76*end)
                h+=rg.uniform(-.00008,.00008)
                shift=min(.0019,.00066*(1-end)*(1+texture))
                v.append((PX+dx+radius,-d-h*out[0]+shift*out[1],PZ+w+h*out[1]+shift*out[0]))
            if i>0:
                for j in range(across):
                    k=(i-1)*(across+1)+j
                    f.append((k,k+1,k+across+2,k+across+1))
        o=b.mesh('Witness',v,f,m['Lacquer'])
        mod=o.modifiers.new('CAR_film','SOLIDIFY')
        mod.thickness=.00048
        for p in o.data.polygons:p.use_smooth=True

def scrape(b,origin,U,V,length,width,depth,metal,shadow=None,count=18):
    """Tapered, irregular scoring with one lifted lip and a darker trough.
    U and V span the worked flat and specify the scratch's direction."""
    p=Vector(origin); u=Vector(U).normalized(); v=Vector(V).normalized()
    n=u.cross(v).normalized()
    r=b.random
    a=[]; c=[]; f=[]
    for k in range(count+1):
        t=k/count
        h=sin(pi*t)**.53
        mid=p+u*((t-.5)*length)+v*width*(.11*sin(t*10)+r.uniform(-.11,.11))
        w=width*h*r.uniform(.20,.68)
        a += [mid+v*w + n*depth*.33,mid-v*w+n*depth*.39]
        c += [a[-1],mid-v*(w+width*.27*h)+n*(depth*h*r.uniform(.75,1.35))]
        if k:
            i=k*2
            f.append((i-2,i-1,i+1,i))
    b.f.add(shadow or b.m['Strike'],a,f)
    b.f.add(metal,c,f)

def spanner(b):
    """Work two cuts into the near flat and kick up the toe of the nut."""
    m=b.m
    center=Vector((PX+.09375,-2.742,PZ+.125*sin(pi/3)/2))
    u=Vector((.5,0,-sin(pi/3))); v=Vector((0,1,0))
    for a,offset,w,l in ((.225,.003,.00175,.061),(-.424,-.007,.00145,.037))[:FLAT_SCARS]:
        s=u*cos(a)+v*sin(a); t=-u*sin(a)+v*cos(a)
        p=center+u*.008+v*offset
        scrape(b,p,s,t,l,w,.00064,m['Bright cut'],m['Strike'])
        scrape(b,p+t*.003,s,t,l*.65,w*.27,.00036,m['Nickel'])
    # Hand slipped while the jaw was on the lower vertex of the flat.
    # Radius of the centre of the 9 mm blend is R - 9 / cos(30) mm.
    x0=PX+.125-.009/cos(pi/6)
    paths=[]
    for k in range(27):
        t=k/26
        a=-.51+.98*t
        reach=.009+.0018*sin(pi*t)*b.random.uniform(.33,1.1)
        for j in range(4):
            d=2.754+(j-2)*.0036*sin(pi*t)+.002*sin(4*t)+b.random.uniform(-.001,.001)
            rad=reach*(1 if j in (1,2) else .91)
            paths.append((x0+rad*cos(a),-d,PZ+rad*sin(a)))
    for j,metal in enumerate(('Groove','Bright cut','Nickel')):
        b.f.add(m[metal],paths,[(k+j,k+j+4,k+j+5,k+j+1) for k in range(0,104,4)])
    scrape(b,(PX-.062,-2.775,PZ-.043),(.61,0,-.792),(.792,0,.61),.034,.0015,.00076,m['Nickel'])
    b.flush('Tool marks')


class Finish:
    """Metric surface work. Each field follows the metal it was cut into."""
    def __init__(self,b,mat):
        self.b=b
        self.tree=mat.node_tree
        self.p=self.tree.nodes.get('Principled BSDF')
        self.count=0
        self.P=self.new('TexCoord').outputs['Object']
    def new(self,kind):
        node=self.tree.nodes.new('ShaderNode'+kind)
        self.count+=1
        node.location=(-2200+(self.count%8)*228, -600-(self.count//8)*355)
        return node
    def link(self,value,sock):
        if isinstance(value,bpy.types.NodeSocket):self.tree.links.new(value,sock)
        else:sock.default_value=value
    def math(self,op,*values):
        n=self.new('Math'); n.operation=op
        for i,x in enumerate(values): self.link(x,n.inputs[i])
        return n.outputs[0]
    def v(self,op,a,b=None):
        n=self.new('VectorMath'); n.operation=op
        self.link(a,n.inputs[0])
        if b is not None:self.link(b,n.inputs[1])
        return n.outputs['Value' if op in ('LENGTH','DISTANCE','DOT_PRODUCT') else 'Vector']
    def mul(self,x,y):return self.math('MULTIPLY',x,y)
    def add(self,x,y):return self.math('ADD',x,y)
    def inv(self,x):return self.math('SUBTRACT',1,x)
    def fit(self,v,a,b,x=0,y=1):
        n=self.new('MapRange')
        n.clamp=True
        for i,val in enumerate((v,a,b,x,y)):self.link(val,n.inputs[i])
        return n.outputs[0]
    def mix(self,a,x,y):
        n=self.new('MixRGB')
        for i,val in enumerate((a,x,y)):
            self.link(shared.linear(val) if isinstance(val,str) else val,n.inputs[i])
        return n.outputs[0]
    def noise(self,freq,detail=3,pos=None):
        n=self.new('TexNoise')
        self.link(self.P if pos is None else pos,n.inputs[0])
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.61
        return n.outputs['Fac']
    def photo(self,asset,key,repeat,origin):
        import assets
        ix=(asset,key)
        if ix not in self.b.textures:
            # Private image ID. Never rename or recolour another region's data.
            img=bpy.data.images.load(assets.path(asset,key),check_existing=False)
            img.name='CAR_'+asset+'_'+key
            img.colorspace_settings.name='Non-Color'
            self.b.textures[ix]=img
        im=self.new('TexImage')
        im.image=self.b.textures[ix]
        im.projection='BOX'; im.projection_blend=.20
        coord=self.v('ADD',self.v('MULTIPLY',self.P,(1/repeat,)*3),origin)
        self.link(coord,im.inputs['Vector'])
        lum=self.new('RGBToBW')
        self.link(im.outputs['Color'],lum.inputs[0])
        return lum.outputs[0]
    def set(self,key,value):self.link(value,self.p.inputs[key])
    def bump(self,val,distance,strength):
        n=self.new('Bump')
        n.inputs['Distance'].default_value=distance
        n.inputs['Strength'].default_value=strength
        self.link(val,n.inputs['Height'])
        self.set('Normal',n.outputs['Normal'])

def metalwork(b):
    for j,name in enumerate(('Cold steel','Nickel','Lead grey','Blued')):
        m=b.m[name]
        s=Finish(b,m)
        brush=s.photo('acg_metal009','rough',.328+.049*j,(.244,.19+.145*j,.37))
        patina=s.photo('acg_metal011','rough',.286+.088*j,(.128,.33,.47+.108*j))
        age=s.add(s.mul(brush,.56),s.mul(patina,.44))
        hi=m.roughness
        s.set('Roughness',s.fit(age,.29,.57,max(.11,hi-.157),hi+.19))
        tone=tuple(m.diffuse_color[:3])
        s.set('Base Color',s.mix(s.fit(age,.27,.58),tuple(t*1.33 for t in tone)+(1.,),tuple(t*.49 for t in tone)+(1.,)))
        s.bump(s.add(brush,s.mul(.6,patina)),.00062,.44)
    for name in ('Lacquer','Strike','Undercoat','Tie end','Lockwire'):
        shared._finish(b.m[name],(1,1,3),.19)
    # Very fine polish on the two independently wound sides of the tie.
    for name in ('Lockwire','Tie end'):
        p=b.m[name].node_tree.nodes.get('Principled BSDF')
        p.inputs['Coat Weight'].default_value=.16
        p.inputs['Coat Roughness'].default_value=.095

def enamel(b):
    """Abrasion near fastener seats and the projecting edge changes both
    the colour and the tight reflection. Flat field is mostly intact."""
    for o in b.parts('Clevis ear'):
        if o.location.y>=0 or o.location.x<0:continue
        near=o.location.y<-2
        mat=shared.material('yellow',b.p+('Near ' if near else 'Back '))
        o.active_material=mat
        s=Finish(b,mat)
        field=s.noise(5.55,5.)
        stipple=s.noise(296,2.)
        mottling=s.noise(57,4.)
        rub=s.photo('acg_paintedmetal004','rough',1.13,(.34,.52 if near else .13,.72))
        # XZ radial clearances to the wire anchors and to the boss.
        point=s.v('MULTIPLY',s.P,(1.,0.,1.))
        az=s.v('ABSOLUTE',point)
        anchors=s.v('DISTANCE',az,(.102,0,.262))
        boss=s.v('DISTANCE',point,(.175,0,0))
        bolt=s.fit(anchors,.082,.136,1,0)
        hub=s.fit(boss,.183,.228,1,0)
        ext=s.v('LENGTH',s.v('MAXIMUM',s.v('SUBTRACT',az,(.259,0,.376)),(0,0,0)))
        edge=s.fit(ext,.012,.078)
        wear=s.math('MAXIMUM',edge,s.math('MAXIMUM',bolt,hub))
        exposed=s.mul(s.fit(field,.34,.59,.23,1),wear)
        cuts=s.mul(s.fit(rub,.105,.56),s.add(.12,s.mul(.58,wear)))
        pit=s.add(s.add(s.mul(.69,mottling),s.mul(.31,stipple)),s.mul(.154,exposed))
        chip=s.fit(pit,.716,.752)
        basecoat=s.mix(s.fit(field,.28,.77),'#C08120',shared.MARIGOLD)
        shade=s.mix(s.mul(s.add(hub,bolt),.48),basecoat,'#644325')
        abraded=s.mix(cuts,shade,'#78624D')
        primer=s.mix(s.fit(pit,.669,.719),abraded,'#755239')
        s.set('Base Color',s.mix(chip,primer,'#9A9D96'))
        s.set('Metallic',s.add(.155,s.mul(.556,chip)))
        texture=s.add(s.fit(field,.28,.74,.30,.49),s.mul(.13,rub))
        s.set('Roughness',s.add(texture,s.fit(mottling,.26,.76,-.094,.077)))
        height=s.add(s.mul(stipple,.25),s.add(s.mul(.39,mottling),s.inv(s.add(s.mul(.47,cuts),chip))))
        s.bump(height,.00093,.52)

def satin(b):
    """Asymmetric bearing wipe on the shared cylinder. This is exclusively
    a finish, so the full middle 340 mm is geometrically untouched."""
    m=b.mat('Pickup burnish','#D7D8CB',.84,.21)
    for ob in b.parts('Wear band'):
        if ob.location.x>0 and ob.location.y<0:ob.active_material=m
    s=Finish(b,m)
    # Shaft in local Z due to cylinder orientation. Local -Y is car up.
    sep=s.new('SeparateXYZ');s.link(s.P,sep.inputs[0])
    x,y,d=sep.outputs
    coarse=s.noise(13,4.)
    brushed=s.noise(4,4.,s.v('MULTIPLY',s.P,(1.8,1.8,36)))
    grain=s.noise(6,3.,s.v('MULTIPLY',s.P,(2.4,2.4,87)))
    fine=s.noise(151,3.)
    w=s.add(s.math('ABSOLUTE',s.add(d,s.mul(.06,s.add(coarse,-.45)))),s.mul(.041,brushed))
    arc=s.add(s.add(x,s.mul(-.62,y)),s.mul(.032,coarse))
    track=s.mul(s.fit(w,.145,.191,1,0),s.fit(arc,.009,.128))
    scuff=s.add(s.mul(.67,brushed),s.mul(.33,grain))
    mottle=s.add(s.mul(.63,scuff),s.mul(.37,coarse))
    # Hook seating leaves two brilliant narrow arcs and fine dragged traces.
    accent=s.noise(3.0,2.5,s.v('MULTIPLY',s.P,(2.,2.,410.)))
    rings=s.fit(accent,.635,.767)
    mark=s.mul(rings,s.fit(coarse,.29,.68))
    rolled=s.add(d,s.mul(.008,s.add(coarse,-.5)))
    lip=s.math('ABSOLUTE',s.add(s.math('ABSOLUTE',rolled),-.122))
    glint=s.mul(s.fit(lip,.002,.013,1,0),s.fit(arc,.04,.091))
    use=s.add(s.mul(track,.103),s.mul(glint,.058))
    rough=s.add(s.fit(mottle,.23,.70,.129,.392),s.mul(mark,.113))
    s.set('Roughness',s.math('MAXIMUM',s.math('SUBTRACT',rough,use),.092))
    s.set('Metallic',s.fit(scuff,.25,.76,.683,.86))
    s.set('Base Color',s.mix(track,s.mix(scuff,'#D5DAD8','#716C64'),s.mix(mottle,'#F8F5E6','#B8BBB8')))
    s.bump(s.add(s.mul(grain,.65),s.add(s.mul(.24,fine),s.mul(-.25,mark))),.00064,.38)

def roof_touch(b):
    m=b.m
    # Four scuffed outer edges on the load-bearing cheeks.
    for i in range(CHEEKS):
        e=1 if i&1 else -1
        s=1 if i&2 else -1
        x=e*2.748
        y=s*(1.63+b.random.uniform(-.12,.38))
        scrape(b,(x,y,5.68),(0,1,0),(-1,0,0),.53,.014,.0012,m['Nickel'])
        scrape(b,(x-e*.019,y-.13,5.68),(0,1,0),(-1,0,0),.26,.005,.00092,m['Strike'])
    # A matte rub on the red shoulder and another on its roof return.
    worn=b.mat('Scuff on sash','#D45635',.08,.65)
    shared._finish(worn,(1.8,1.,.22),.16)
    flat=b.mat('Dull vermilion','#D94B2C',.1,.55)
    for p,u,v in [((1.965,-3.175,3.215),(.235,0,.975),(-.975,0,.235)),
                  ((1.674,-1.94,5.966),(.391,.92,0),(-.92,.391,0))][:RUBS]:
        scrape(b,p,u,v,.42,.046,.0004,flat,worn)
        scrape(b,Vector(p)+Vector(v)*.029,u,v,.245,.014,.0004,worn,flat)
    b.flush('Access wear')


def thrust_covers(b):
    """A keyed wear liner on the inside of each fork, with a dust seal and
    shoulder cut. All faces start >= 265 mm from centre, outboard of hook."""
    m=b.m
    for side in (-1,1):
        def collar(mat,p):
            profile=[(PD+side*d,r) for d,r in p]
            b.turn(m[mat],PX,PZ,profile[::side],96)
        collar('Lead grey',[(.266,.168),(.268,.172),(.272,.1735),
                            (.274,.1735),(.275,.172),(.275,.167)])
        collar('Groove',[(.275,.168),(.276,.17),(.282,.17),(.284,.168)])
        collar('Cold steel',[(.284,.1678),(.285,.170),(.287,.171),
                      (.299,.171),(.300,.1693),(.300,.168)])
        collar('Nickel',[(.301,.168),(.302,.1693),(.303,.170),(.305,.170),(.306,.168)])
        collar('Blued',[(.306,.168),(.307,.169),(.309,.171),(.375,.171),
                      (.38,.172),(.386,.1745),(.390,.1745),(.391,.174),(.391,.168)])
        collar('Groove',[(.390,.168),(.391,.176),(.394,.177),(.401,.177),(.402,.170)])
        collar('Lead grey',[(.400,.171),(.401,.1789),(.404,.1795),(.413,.1795),
                        (.415,.1778),(.415,.175),(.416,.175),(.416,.1785),
                        (.417,.1798),(.425,.1798),(.426,.1792),(.426,.168)])
        collar('Nickel',[(.412,.1793),(.413,.17966),(.414,.17966),(.414,.1785)])
    b.flush('Pin bushings')

def pad_fasteners(b):
    """Contact faces on the south edges of the ears. The visible 10 mm
    plates are recessed in the original T-shaped backing. 3.999 m maximum."""
    m=b.m
    for back in (False,True):
        d=PD+(-.525 if back else .525)
        x=3.993
        for z,sign in ((4.239,-1),(4.54,1)):
            # Dark isolation shoe with machined clearance around centre pad.
            b.box('Runner seat',(3.9927,-d,z),(.002,.068,.115),m['Groove'],.00085)
            b.box('Runner',(3.9969,-d,z),(.0018,.057,.100),m['Lead grey'],.0008)
            # A thin rubbed silver strike mostly confined to the raised land.
            scrape(b,(3.99784,-d+.001*sign,z+.009*sign),(0,.027,1),(0,-1,.027),.046-sign*.018,.0034,.00025,
                        m['Cold steel'],m['Strike'])
            for j in range(7+2*sign):
                scrape(b,(3.99784,-d+b.random.uniform(-.023,.023),z+b.random.uniform(-.012,.012)),
                        (0,.01,1),(0,-1,.01),b.random.uniform(.022,.060),.0015,
                        .00026,m['Cold steel'],m['Blued'],9)
            for off in (-.034,.034):
                h=z+sign*.095
                y=-d+off
                # Flush retainers outside the impact rectangle.
                for radius, tip, mat, seg in ((.0106,.00055,'Groove',20),(.008,.0014,'Cold steel',24),
                                              (.0062,.00155,'Nickel',20),(.0035,.0017,'Blued',6)):
                    b.f.rod(m[mat],(x-.00025,y,h),(x+tip,y,h),radius,seg)
            # Plated upper and lower ends of the rub strip are eased.
            scrape(b,(3.99308,-d,z+sign*.061),(0,-1,0),(0,0,-1),
                        .078,.0021,.00034,m['Cold steel'],m['Lead grey'])
    b.flush('Runner wear')

def back_bolts(b):
    """Visible end of the opposing cheek bolts, plus the smaller socket on
    the bearing retainer under the wire. Locally dull as the head turns away."""
    m=b.m
    for sign in (-1,1):
        z=PZ+sign*FZ
        x=FX
        b.turn(m['Groove'],x,z,[(1.567,.070),(1.575,.081),(1.579,.081),
                                 (1.579,.071)],48)
        b.turn(m['Lead grey'],x,z,[(1.576,.0779),(1.579,.079),(1.594,.079),
              (1.598,.078),(1.599,.072),(1.599,.050)],64)
        b.turn(m['Cold steel'],x,z,[(1.595,.052),(1.616,.053),(1.621,.047),
                                    (1.621,.019),(1.618,.016)],6,flat=True)
        b.end(m['Groove'],x,z,1.620,.017,6)
        # Distinct small punch made on each west-facing hex.
        for i in range(2 if sign>0 else 1):
            off=.037
            a=.56+i*.265+(pi if sign<0 else 0.)
            u=x+off*cos(a); w=z+off*sin(a)
            b.turn(m['Lead grey'],u,w,[(2.6689,.0036),(2.66945,.0031),(2.6691,.0021)],16)
            b.end(m['Groove'],u,w,2.66919,.0021,16)
    b.flush('Opposite anchor')

def ink_wear(b):
    """Little edge losses and lower adhesion on the rubbed-out diagonal.
    Keep the white K2 stamp above the old paint but pressed into the rim."""
    m=b.m
    dark=shared.material('ink',b.p+'Painted ')
    s=Finish(b,dark)
    wipe=s.photo('acg_paintedmetal004','rough',.37,(.62,.37,.25))
    spots=s.noise(222,2.5)
    grain=s.noise(43,4.)
    loss=s.add(s.mul(.53,wipe),s.mul(.80,spots))
    s.set('Base Color',s.mix(s.fit(loss,.62,.83),s.mix(grain,'#101923','#33383A'),'#8D7243'))
    s.set('Roughness',s.fit(grain,.26,.78,.35,.62))
    s.bump(loss,.00055,.45)
    for ob in b.collection.objects:
        if ob.name.startswith(b.p+'Slash'):
            ob.active_material=dark
            # A hairline nick fades out inside each numeral stroke.
            for p in ob.data.vertices:
                if p.co.z>0:
                    p.co.x+=b.random.uniform(-.00095,.00082)
        if ob.name.startswith(b.p+'Shoe plate ink'): ob.active_material=dark
    # The printing plate carries a few edge dings, especially at the rivets.
    for u,h,w in ((3.644,4.12,.018),(3.681,4.0388,.031),(3.73,4.038,.011),
                  (3.872,4.115,.026),(3.828,4.12,.014)):
        scrape(b,(u,-2.6342,h),(1,0,.08),(-.08,0,1),w,.0011,.00034,m['Nickel'],m['Strike'],11)
    # The brushed-out enamel at the two factory strokes is worn into them.
    scrape(b,(3.746,-2.62519,4.753),(.965,0,.225),(-.225,0,.965),
             .043,.0033,.00025,m['Cold steel'],m['Strike'])
    b.flush('Edge nicks')


def weather_cap(b):
    """Age follows the removable cover's edges, the gloved areas around
    the captive screws, and the cable access ends, leaving a clean field."""
    m=shared.material('ivory','CAR_Cap_')
    for ob in b.parts('Cap plate'):
        if ob.location.z>0: ob.active_material=m
    s=Finish(b,m)
    abs_pos=s.v('ABSOLUTE',s.P)
    split=s.new('SeparateXYZ')
    s.link(abs_pos,split.inputs[0])
    x,y,_=split.outputs
    split_x=s.new('SeparateXYZ')
    s.link(s.P,split_x.inputs[0])
    # Distance to hazes left by the captive bolt seats, along +/-Y.
    pitch=.468
    a=s.math('FLOORED_MODULO',s.add(split_x.outputs[0],2.36+.5*pitch),pitch)
    dx=s.add(a,-.5*pitch)
    dy=s.add(y,-1.023)
    d=s.math('SQRT',s.add(s.mul(dx,dx),s.mul(dy,dy)))
    dist=s.math('MINIMUM',s.math('SUBTRACT',2.47,x),s.math('SUBTRACT',1.105,y))
    fastener=s.fit(d,.033,.122,1,0)
    field=s.noise(1.6,4)
    pigment=s.noise(36,4)
    fleck=s.noise(63,3)
    scuff=s.photo('acg_paintedmetal004','rough',3.46,(.21,.67,.18))
    film=s.fit(field,.27,.68)
    edge=s.fit(dist,.025,.173,1,0)
    rub=s.math('MAXIMUM',edge,fastener)
    hand=s.mul(rub,s.fit(field,.31,.69,.26,1))
    under=s.mix(film,'#CAC0A9','#EFE7D3')
    dark=s.mul(s.add(s.mul(.40,fastener),s.mul(.28,edge)),s.fit(pigment,.23,.75,.43,1.0))
    old=s.mix(dark,under,'#73634F')
    score=s.mul(s.fit(scuff,.175,.58),s.add(.105,s.mul(hand,.82)))
    p=s.add(s.add(s.mul(.6,fleck),s.mul(.4,pigment)),s.mul(.185,hand))
    chip=s.fit(p,.733,.792)
    paint=s.mix(score,old,'#846F5F')
    s.set('Base Color',s.mix(chip,paint,'#635F55'))
    s.set('Metallic',s.add(.14,s.mul(chip,.51)))
    s.set('Roughness',s.add(s.fit(pigment,.25,.73,.27,.47),s.mul(.21,scuff)))
    s.bump(s.add(pigment,s.inv(s.add(score,chip))),.00091,.52)

def pigment(b):
    """Protect the ink. Very sparse ragged pick-off in the paint, mostly
    where a strap slid up the lifting side. No new graphics."""
    for label,key,threshold in (('Fleet 07','ink',.724),('End stripe','red',.712),('Broken sash','red',.701)):
        mat=shared.material(key,'CAR_UV_'+label+' ')
        for ob in b.parts(label):
            ob.active_material=mat
        s=Finish(b,mat)
        broad=s.noise(1.54,5)
        grain=s.noise(68,3)
        tooth=s.noise(23,4)
        patch=s.photo('acg_paintedmetal004','rough',3.96,(.42,.45,.33))
        chip=s.add(s.add(s.mul(grain,.58),s.mul(tooth,.30)),s.mul(.4,patch))
        f=s.fit(chip,threshold-.044,threshold+.059)
        if key=='ink':
            coat=s.mix(s.fit(broad,.29,.71),'#111B24','#28323A')
            coats=s.mix(s.mul(.12,patch),coat,'#6C6860')
            s.set('Roughness',s.add(s.fit(tooth,.19,.81,.36,.54),s.mul(.095,patch)))
        else:
            coat=s.mix(s.fit(broad,.25,.72),'#C7331D','#EB5332')
            coats=s.mix(s.mul(.33,patch),coat,'#CD8561')
            s.set('Roughness',s.add(s.fit(tooth,.19,.81,.24,.43),s.mul(.25,patch)))
        s.set('Base Color',s.mix(f,coats,'#D5CEB6'))
        s.bump(s.add(s.mul(patch,.5),grain),.00052,.42)

def roof_edges(b):
    """Sunk bolt cups, an intermittent reveal at either end and two small
    retrofit stays on the older roof. Cover top Z=5.964, upper limit 5.981."""
    m=b.m
    def screw(x,y,z,r,mat,n=16,h=.004):
        b.f.rod(m[mat],(x,y,z-.001),(x,y,z+h),r,n)
    for s in (-1,1):
        center=s*1.94
        for j in (-1,1):
            y=center+j*1.023
            for k in range(BOLTS_PER_EDGE):
                x=-2.36+k*.468
                replace=(s==-1 and (j,k) in ((-1,1),(1,7),(1,8)))
                cup='Nickel' if replace else 'Cold steel'
                # Inset dark perimeter, seating cone and original head.
                screw(x,y,5.964,.036 if replace else .033,'Strike',20,.0013)
                screw(x,y,5.965,.033 if replace else .030,cup,20,.003)
                if replace:
                    screw(x,y,5.975,.022,'Nickel',6,.0027)
                    screw(x,y,5.977,.010,'Blued',6,.0012)
                if b.random.random()<.23:
                    # Tangential smears at the washer lip.
                    a=b.random.uniform(.23,2.9)
                    t=Vector((cos(a),sin(a),0)); v=Vector((-sin(a),cos(a),0))
                    scrape(b,Vector((x,y,5.9645))+v*.038,t,v,.091,.011,.0006,
                            m['Nickel'],m['Strike'],10)
            # Slim channel down each short end, fasteners at the corners.
            x=j*2.406
            b.box('Cap caulk',(x,center,5.9642),(.015,1.943,.0018),m['Strike'],.0006)
            b.box('Cap welt',(x+j*.011,center,5.96423),(.011,1.936,.0024),m['Nickel'],.0009)
            for offset in (-.465,.457):
                screw(x-j*.033,center+offset,5.964,.018,'Lead grey')
                screw(x-j*.033,center+offset,5.968,.011,'Cold steel',6)
        # Thin interrupted grounding straps over the rebate, away from type.
        for side in (-1,1):
            y=center+side*.785
            flip=1 if side<0 else -1
            if s>0: flip=-flip
            for t in (-1,1):
                x=flip*2.453
                b.box('Edge bond',(x,y+t*.029,5.965),(.174,.029,.010),m['Lead grey'],.003)
                screw(flip*2.381,y+t*.029,5.969,.010,'Nickel',8)
                b.box('Staked end',(flip*2.529,y+t*.029,5.92),(.022,.030,.098),m['Lead grey'],.003)
                b.box('Fold around lip',(flip*2.533,y+t*.029,5.883),(.028,.034,.047),m['Cold steel'],.003)
        # A broken edge of paint where a driver has skipped off the screw.
        scrape(b,(-1.86,center-.94,5.9642),(.914,.405,0),(-.405,.914,0),
                .255,.014,.00045,m['Nickel'],m['Strike'])
    b.flush('Cap hardware')

def service_cheeks(b):
    """Three leads on each long side of the load. Retain tie points and
    add crimped glands, retaining clips, and a repaired insulating sleeve."""
    m=b.m
    for i in range(CHEEKS):
        e=1 if i&1 else -1
        s=1 if i&2 else -1
        for y in (1.339,2.574):
            b.box('Saddle',(e*2.633,s*y,5.844),(.306,.086,.018),m['Lead grey'],.006)
            for x in (2.508,2.757):
                b.f.rod(m['Groove'],(e*x,s*y,5.852),(e*x,s*y,5.857),.024,12)
                b.f.rod(m['Nickel'],(e*x,s*y,5.854),(e*x,s*y,5.867),.016,6)
            for x in (2.590,2.68):
                b.f.block(m['Cold steel'],(e*x,s*y,5.854),(.012,.07,.008))
        def sleeve(x,a,h,r,mat):
            b.f.rod(m[mat],(e*x,s*(a-h/2),5.8),(e*x,s*(a+h/2),5.8),r,16)
        for k in (0,1,2):
            x=2.547+k*.086
            q=1.465+.102*k+.02*b.random.uniform(-1,1)
            sleeve(x,q,.080,.042,'Blued')
            sleeve(x,q-.026,.014,.043,'Cold steel')
            sleeve(x,q+.025,.011,.043,'Nickel')
            sleeve(x,2.40-k*.016,.095,.04,'Lead grey')
            sleeve(x,2.42-k*.016,.018,.042,'Cold steel')
            if k==2 and s<0:
                # Woven glass abrasion sleeve, one end held by repair tape.
                sleeve(x,2.015,.521,.036,'ink')
                for t in range(SLEEVE_BANDS):
                    sleeve(x,1.774+t*.034,.011,.038,'Lead grey')
                sleeve(x,1.79,.056,.0395,'Strike' if e<0 else 'ivory')
                sleeve(x,2.254,.045,.039,'Cold steel')
            if k==0 and s*e<0:
                for t in range(2):sleeve(x,1.94+.056*t,.027,.034,'yellow')
        # Hardware peeks past the outer lifting cheek.
        for y in (1.056,1.79,2.227,2.748):
            x=e*2.787
            b.f.rod(m['Groove'],(x,s*y,5.601),(x,s*y,5.682),.036,16)
            b.f.rod(m['Cold steel'],(x,s*y,5.668),(x,s*y,5.691),.029,6)
            b.f.rod(m['Blued'],(x,s*y,5.678),(x,s*y,5.693),.013,6)
    b.flush('Cheek fittings')

def landing_optics(b):
    """Anti-reflection glass with slit retainer and a narrow catching rim.
    The existing glass remains the highest surface in its assembly."""
    m=b.m
    for s in (-1,1):
        for e in (-1,1):
            x,y=e*1.755,s*.687
            def ring(r0,r1,z0,z1,mat,n=48):
                v=[(x+r*cos(tau*j/n),y+r*sin(tau*j/n),z) for r,z in ((r0,z0),(r1,z1)) for j in range(n)]
                b.f.add(m[mat],v,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
            ring(.130,.126,5.956,5.972,'Lead grey')
            ring(.126,.119,5.972,5.978,'Nickel')
            ring(.119,.096,5.978,5.979,'Blued')
            ring(.096,.091,5.979,5.9805,'Cold steel')
            ring(.084,.078,5.9804,5.9807,'ink')
            for j in range(4):
                a=.489+j*pi/2
                p=(x+.107*cos(a),y+.107*sin(a),5.979)
                b.f.block(m['Groove'],p,(.024,.014,.003),rot=(0,0,a))
    b.flush('Optic rim')
    for name in ('tile','PV slate','PV violet'):
        mtl=m[name]
        p=mtl.node_tree.nodes.get('Principled BSDF')
        p.inputs['Coat Weight'].default_value=.36
        p.inputs['Coat Roughness'].default_value=.11

def laminate(r):
    """Tight longitudinal burnish. Suppress coarse normal breakup when the
    viewing axis runs almost along the ribbon. Keep shared paints and seams."""
    mats=r.children[0].data.materials
    for m in mats:
        if 'Track' not in m.name and 'Lay' not in m.name:continue
        track='Track' in m.name
        for n in m.node_tree.nodes:
            if n.type=='BUMP':
                n.inputs['Distance'].default_value=.000088 if track else .00017
                n.inputs['Strength'].default_value=.17 if track else .21
            if n.type=='VECT_MATH' and n.operation=='MULTIPLY':
                n.inputs[1].default_value=(22.,1.,.068 if track else .085)
            if n.type=='VALTORGB' and n.outputs[0].links:
                to=n.outputs[0].links[0].to_socket
                if to.name=='Roughness':
                    for item in n.color_ramp.elements:
                        val=item.color[0]
                        val=(val-.275)*.51+.29 if track else (val-.435)*.78+.43
                        item.color=(val,val,val,1.)


def shoe_root(b):
    """The dark forging behind the tie wire receives the folded radiator's
    fixed pipe. Swage and seat it in the casting. Keep the space directly
    behind the lockwire simple and dark."""
    m=b.m
    x,d=3.285,2.71
    # Dark graphite paint on the casting, worn more at the exposed radius.
    mat=shared.material('ink','CAR_Socket_')
    for ob in b.parts('Shoe root'):
        if ob.location.x>0 and ob.location.y<0:
            ob.active_material=mat
            ob.modifiers[0].segments=9
    s=Finish(b,mat)
    peen=s.noise(149,3)
    skin=s.noise(8,4)
    polish=s.photo('acg_metal011','rough',.603,(.27,.64,.47))
    scratch=s.photo('acg_paintedmetal004','rough',1.42,(.79,.75,.47))
    edge=s.v('LENGTH',s.v('MAXIMUM',s.v('SUBTRACT',s.v('ABSOLUTE',s.P),
                          (.124,.671,.510)),(0,0,0)))
    raised=s.fit(edge,.056,.079)
    relief=s.add(s.mul(.50,scratch),s.mul(.50,peen))
    damage=s.mul(s.fit(relief,.41,.73),s.add(.11,s.mul(.40,raised)))
    s.set('Base Color',s.mix(damage,s.mix(skin,'#111920','#273139'),'#858988'))
    s.set('Metallic',s.add(.11,s.mul(.55,damage)))
    s.set('Roughness',s.add(s.fit(polish,.30,.56,.28,.57),s.mul(.08,peen)))
    s.bump(s.add(peen,s.mul(.64,scratch)),.00074,.36)

    def vert(title,z,r,l,mat,bevel=.0017,n=40):
        return b.cyl(title,(x,-d,z),r,l,m[mat],'Z',bevel,n)
    # Terminate in a rounded manifold with a turned and swaged gland.
    b.box('Manifold bed',(x,-2.730,4.192),(.148,.032,.179),m['Groove'],.014)
    b.box('Manifold casting',(x,-2.742,4.192),(.145,.109,.156),m['Blued'],.029)
    vert('Pipe socket',4.136,.074,.063,'Lead grey',.006)
    vert('Gland edge',4.101,.078,.013,'Cold steel')
    vert('O ring',4.092,.074,.009,'Groove')
    vert('Back nut',4.061,.079,.055,'Lead grey',.003,10)
    vert('Return seat',4.031,.067,.011,'Blued')
    vert('Cleaned ferrule',4.021,.066,.011,'Nickel')
    vert('Visible return',3.941,.0636,.153,'Lead grey',.0011)
    vert('End bell',3.846,.071,.041,'Lead grey',.0024)
    vert('Seat',3.823,.077,.011,'Blued')
    vert('Plain washer',3.814,.077,.009,'Cold steel')
    # Maintain the orientation of the octagonal union on the supplied pipe.
    sleeve=vert('Pipe union',3.725,.094,.18,'Lead grey',.0044,8)
    # Shared fitting uses to_track_quat('Z','Y') for the up-axis.
    sleeve.rotation_euler=Vector((0,0,1)).to_track_quat('Z','Y').to_euler()
    vert('Union ferrule',3.628,.073,.018,'Blued')
    for h in (3.952,3.961):
        vert('Cable identification',h,.0645,.004,'Blued',.0007,32)
    b.turn(m['Groove'],x,4.202,[(2.793,.044),(2.798,.044),(2.799,.033)],48)
    b.turn(m['Lead grey'],x,4.202,[(2.797,.039),(2.804,.039),(2.806,.036),
                                  (2.806,.017),(2.804,.016)],48)
    b.end(m['Groove'],x,4.202,2.8047,.019,48)
    b.end(m['Blued'],x,4.202,2.805,.016,6)
    # Dress the two small fasteners into the same casting.
    for z in (4.144,4.705):
        u=3.166
        b.turn(m['Groove'],u,z,[(2.705,.047),(2.731,.047),(2.732,.043),
                                    (2.732,.028)],48)
        b.turn(m['Lead grey'],u,z,[(2.731,.044),(2.737,.044),(2.739,.042),
                                    (2.739,.029)],48)
        b.turn(m['Lead grey'],u,z,[(2.734,.0367),(2.774,.0367),
                                (2.777,.0337),(2.777,.0154),(2.7754,.013),(2.773,.013)],6,flat=True)
        b.end(m['Groove'],u,z,2.7732,.0138,6)
    b.flush('Socket')

def rotor_bands(b):
    """Extension of each existing ivory rotation index over the corner of
    the outer rim, where the overhead camera can see it. No tread paint."""
    for pivot in b.root.children:
        if 'roll_sign' not in pivot:continue
        verts=[]; faces=[]
        for index in pivot.children:
            if 'Rotation index' not in index.name: continue
            phi=index.rotation_euler.x
            e=math.copysign(1,index.location.x)
            cx=abs(index.location.x)-.049
            # Actual turned profile of shared._drive outer guard.
            profile=((-.025,.2163),(.0255,.2163),(.0298,.212),(.0298,.211),
                (.0378,.211),(.0378,.187),(.0469,.187),(.047,.17))
            o=len(verts)
            for dx,r in profile:
                for j in range(5):
                    a=phi+.039*(j-2)
                    verts.append((e*(cx+dx),r*cos(a),r*sin(a)))
            for i in range(len(profile)-1):
                for j in range(4):
                    k=o+i*5+j
                    faces.append((k,k+1,k+6,k+5)[::int(e)])
        b.mesh('Wheel witness',verts,faces,b.m['ivory'],parent=pivot)


def stud(b):
    """Threaded stub of the draw bolt inside the shared dark hex cap.
    Turned run-out, three full pitches of thread and a recessed hex broach."""
    m=b.m
    # Roll thread over the stock. Fade the runout inside the lead-in.
    b.turn(m['Blued'],PX,PZ,[(2.775,.0282),(2.778,.0285),(2.778,.0262),
                            (2.793,.0262),(2.794,.0258)],72)
    profile=[(0,.0261),(.19,.0267),(.48,.0285),(.63,.0285),(.88,.0266),(1.,.0261)]
    v=[]; f=[]
    p=THREAD_PITCH
    for i in range(THREAD_SAMPLES+1):
        a=tau*i/RIM_DIVISIONS
        fade=min(1,i/15,(THREAD_SAMPLES-i)/17)
        for dz,r in profile:
            radius=.02605+(r-.02605)*fade
            d=2.7758+p*(i/RIM_DIVISIONS+dz)
            v.append((PX+radius*cos(a),-d,PZ+radius*sin(a)))
        if i>0:
            for j in range(5):
                k=(i-1)*6+j
                f.append((k,k+6,k+7,k+1))
    b.f.add(m['Cold steel'],v,f,[True]*len(f))
    b.turn(m['Lead grey'],PX,PZ,[(2.792,.0261),(2.793,.02635),(2.7943,.0251),
                     (2.7948,.0238),(2.7948,.015)],72)
    b.turn(m['Nickel'],PX,PZ,[(2.7936,.02585),(2.79445,.0251),
                              (2.79451,.0248)],72)
    # Hexagonal socket edge and the broached wall. Close at its recessed base.
    b.turn(m['Cold steel'],PX,PZ,[(2.794,.0184),(2.7949,.0178),(2.7949,.0136),
                                (2.7934,.012)],6,.32,True)
    b.turn(m['Blued'],PX,PZ,[(2.79345,.012),(2.782,.012)],6,.32,True)
    b.end(m['Groove'],PX,PZ,2.782,.014,28)
    # bridge from true circle to socket with 12 samples per flat
    v=[]; f=[]
    for i in range(72):
        a=.32+i*tau/72
        t=(i%12)/12.
        contact=.32+(i//12)*tau/6
        v += [(PX+.0178*((1-t)*cos(contact)+t*cos(contact+pi/3)),-2.7949,
               PZ+.0178*((1-t)*sin(contact)+t*sin(contact+pi/3))),
              (PX+.020*cos(a),-2.79482,PZ+.020*sin(a))]
        j=i*2
        f.append((j,j+1,(j+3)%144,(j+2)%144))
    b.f.add(m['Lead grey'],v,f)
    b.flush('Thread')

def aged_nut(b):
    """A stripped, work-hardened face and one old socket-tool arc."""
    m=b.m
    mat=b.mat('Ground locknut','#A6B1B7',.765,.315)
    ob=next(o for o in b.parts('Lock nut') if o.location.x>0 and o.location.y<0)
    ob.active_material=mat
    s=Finish(b,mat)
    brush=s.photo('acg_metal009','rough',.32,(.67,.42,.06))
    stain=s.photo('acg_metal011','rough',.22,(.26,.32,.56))
    scratch=s.photo('acg_paintedmetal004','rough',.449,(.32,.42,.44))
    fac=s.add(s.mul(.32,stain),s.mul(.68,brush))
    grain=s.noise(138,3)
    pick=s.mul(s.fit(scratch,.135,.565),s.fit(grain,.22,.59))
    face=s.mix(s.fit(fac,.31,.56),'#C0C6C7','#707C85')
    s.set('Base Color',s.mix(s.mul(.68,pick),face,'#625E58'))
    s.set('Metallic',s.add(.79,s.mul(-.19,pick)))
    s.set('Roughness',s.add(s.fit(fac,.31,.60,.138,.47),s.mul(.215,pick)))
    s.bump(s.add(brush,s.add(s.mul(.41,stain),s.inv(pick))),.00054,.46)
    # Sockets leave interrupted arcuate scores tangent to the insert, with
    # shallow raised lips. A short mark has a second pass beside it.
    rg=random.Random(SCORE_SEED)
    for a0,span,r,w in ((3.72,.675,.087,.0008),(3.84,.298,.085,.0005),
                         (4.76,.517,.091,.0017),(1.85,.26,.079,.0008),
                         (5.35,.16,.091,.0006)):
        for side,name in ((-1,'Nickel'),(1,'Strike')):
            v=[]; f=[]
            for i in range(31):
                a=a0+span*i/30
                rr=r+.0009*cos(a*8)+.00042*sin(a*19)
                t=rg.uniform(.48,1.08)*w*sin(pi*i/30)**.54
                for h in (0,1):
                    rad=rr+h*side*t
                    v.append((PX+rad*cos(a),-2.77512-h*.00022,PZ+rad*sin(a)))
                if i>0:
                    k=i*2
                    f.append((k-2,k-1,k+1,k)[::side])
            b.f.add(m[name],v,f)
    b.flush('Socket scores')


def west_door(b):
    """Glove and driver abrasion at the locks, uneven fade underneath the
    lifting lugs. Livery, return marks and wipe in the shared stencil stay put."""
    mat=shared.material('ivory','CAR_Freight_')
    o=next(o for o in b.parts('Freight door') if o.data.vertices[0].co.y<0)
    o.active_material=mat
    s=Finish(b,mat)
    split=s.new('SeparateXYZ')
    s.link(s.P,split.inputs[0])
    x,_,z=split.outputs
    # Distance to the straight edges and 45 degree clipped corners.
    u=s.math('ABSOLUTE',x)
    v=s.math('ABSOLUTE',s.add(z,-2.9975))
    edge=s.math('MINIMUM',s.math('SUBTRACT',2.795,u),s.math('SUBTRACT',2.5025,v))
    corner=s.mul(.707,s.math('SUBTRACT',4.7875,s.add(u,v)))
    sep=s.math('MINIMUM',edge,corner)
    perimeter=s.fit(sep,.025,.19,1,0)
    glove=s.fit(s.math('ABSOLUTE',s.add(u,-1.83)),.22,.57,1,0)
    lift=s.mul(glove,s.fit(v,1.82,2.21))
    cam=s.math('MINIMUM',s.math('ABSOLUTE',s.add(z,-1.41)),s.math('ABSOLUTE',s.add(z,-3.97)))
    dog=s.mul(s.fit(cam,.07,.53,1,0),s.fit(u,2.31,2.67))
    grain=s.noise(52,3)
    old=s.noise(3.5,4)
    coat=s.noise(1.05,5)
    abrasion=s.photo('acg_paintedmetal004','rough',5.5,(.56,.44,.2))
    contact=s.math('MAXIMUM',dog,s.math('MAXIMUM',perimeter,lift))
    film=s.mul(s.fit(old,.23,.74,.06,.44),contact)
    damage=s.mul(s.fit(abrasion,.13,.47),s.add(.13,s.mul(.72,contact)))
    speck=s.fit(s.add(s.mul(.51,old),s.add(s.mul(.49,grain),s.mul(.16,contact))),.736,.79)
    ground=s.mix(s.fit(coat,.30,.73),'#C8C0A9','#F0EAD9')
    face=s.mix(film,ground,'#847661')
    s.set('Base Color',s.mix(s.math('MAXIMUM',speck,damage),face,'#665F58'))
    s.set('Roughness',s.add(s.fit(old,.27,.74,.27,.472),s.mul(abrasion,.15)))
    s.bump(s.add(grain,s.inv(s.add(speck,damage))),.00072,.54)
    m=b.m
    # Driver scuff at the top right and short scrapes at lower corners.
    for x,z,l,a in ((2.59,3.926,.23,.51),(-2.51,1.431,.16,-.13),(-2.648,1.269,.19,-.36),
                    (1.944,5.082,.14,.141),(-1.759,5.202,.225,-.426)):
        scrape(b,(x,-3.1734,z),(cos(a),0,sin(a)),(-sin(a),0,cos(a)),l,.020,
              .0006,m['Nickel'],m['Strike'],12)
    # Worn alloy seen inside the old scrape. Preserve its leading silhouette.
    scrape(b,(-1.836,-3.1773,2.008),(.95,0,.315),(-.315,0,.95),.222,.011,.00055,
            m['Cold steel'],m['Strike'])
    # Inset lock seats, marked shoulder on the reworked starboard fastener.
    for sign in (-1,1):
        for z in (1.41,3.97):
            for side in (-1,1):
                u=sign*2.815
                b.turn(m['Lead grey'],u,z+.182*side,[(3.187,.034),(3.203,.034),(3.205,.022)],16)
                b.end(m['Cold steel'],u,z+.182*side,3.21,.024,6)
            for r,high,stock in ((.116,3.282,'Lead grey'),(.114,3.288,'ink'),(.106,3.291,'Cold steel'),
                                (.094,3.292,'Groove')):
                b.turn(m[stock],sign*2.806,z,[(high-.008,r),(high,r),(high,r-.012)],32)
            if sign>0 and z>2.:
                b.f.block(m['ivory'],(2.862,-3.323,z+.036),(.031,.004,.02),rot=(0,.47,0))
    b.flush('Freight detail')

def receiver(b):
    """Dark GaAs. Pick up only a few percent of reflected colour. Small
    string tabs and a faded group of tiles break up the disc at 4K in S1."""
    m=b.m
    for name,lo,hi,rough in (
            ('tile','#17283F','#233552',.258),
            ('PV slate','#18324B','#344863',.266),
            ('PV violet','#222944','#323B61',.225)):
        s=Finish(b,m[name])
        random_island=s.new('NewGeometry').outputs['Random Per Island']
        s.set('Base Color',s.mix(random_island,lo,hi))
        s.set('Roughness',s.fit(random_island,0,1,rough-.042,rough+.087))
        s.set('Metallic',s.fit(random_island,0,1,.21,.38))
    silver=b.mat('Cell tab','#AB997A',.55,.37)
    braze=b.mat('Cell interconnect','#6A503F',.61,.42)
    # End bonds on the two copper margins of each four-cell group.
    # Touch the existing conductors. Chamfered corners just expose the lands.
    for j in range(-12,13,CELLS_PER_STRING):
        u=j*STRING_PITCH
        a=math.sqrt(2.36**2-u*u)-.013
        for rot in (0,1):
            def tab(t,width,height,mat,d):
                x,z=(t,u) if rot else (u,t)
                w,h=(height,width) if rot else (width,height)
                b.f.block(mat,(x,-d,-2.67+z),(w,.0036,h))
            tab(0,.0044,2*a,braze,3.3167+.0018*rot)
            for sign in (-1,1):
                # Finger to the edge bezel. Stay inside the gasket.
                tab(sign*(a-.042),.034,.106,silver,3.319)
                tab(sign*(a-.045),.019,.102,braze,3.321)
            for k in range(-14,15):
                t=(k+.5)*STRING_PITCH
                if abs(t)>a-.112:continue
                tab(t,.016,.039,silver,3.3185+.0019*rot)
    b.flush('Receiver contacts')



def broken_paint(b):
    """Three existing losses in the yellow coating and the wipe under the
    diagonal. Keep the master shapes but break up the hard triangular points
    along the gouges at this distance. A separate, very thin primer lip."""
    rng=random.Random(CHIP_SEED)
    for label in ('Enamel losses','Rubbed edge'):
        pieces=b.parts(label)
        o=next(p for p in pieces if p.data.vertices[0].co.x>0 and p.data.vertices[0].co.y<0)
        top=label=='Rubbed edge'
        o.active_material=b.m['Strike' if top else 'Lead grey']
        # At full scale seat each print closer to the paint, preserving the
        # three original separate islands and all of their endpoints.
        for v in o.data.vertices:
            v.co.y=-EAR-.00022
        for poly in o.data.polygons:
            pts=[o.data.vertices[i].co.copy() for i in poly.vertices]
            for a,c in zip(pts,pts[1:]+pts[:1]):
                dv=c-a
                if dv.length<.012:continue
                normal=Vector((dv.z,0,-dv.x)).normalized()
                v=[];f=[]
                n=max(6,int(dv.length/.00165))
                for j in range(n+1):
                    t=j/n
                    p=a+t*dv
                    # Overlap the hard contour with exposed metal.
                    q=normal*max(.00015,(rng.random()**2)*.0029*sin(pi*t))
                    v.append(p+Vector((0,-.00014,0))-normal*.00052)
                    v.append(p+Vector((0,-.00006,0))+q)
                    if j:
                        k=2*j
                        f.append((k-2,k-1,k+1,k))
                    if j>2 and rng.random()<.14:
                        # Isolated chips sit just outside the original edge, with primer
                        # visible only at one side of the impact.
                        t0=p+q+normal*.0027
                        width=rng.uniform(.0005,.002)
                        v0=t0+normal*width
                        v1=t0-normal*width
                        v2=t0+dv.normalized()*rng.uniform(.0009,.005)
                        b.f.add(b.m['Undercoat'],[v0,v1,v2],[(0,2,1)])
                b.f.add(b.m['Cold steel' if top else 'Strike'],v,f)
    b.flush('Enamel edges')


def pack_retainer(b):
    """Top of the folded leaf pack. A dark folded strap bridges the two
    inner ceramic leaf backs below the pin and protects their free edges.
    Two open ends leave the hinge fittings visible. Within the old stack."""
    m=b.m
    for x in (-1,1):
        for y in (-1,1):
            b.box('Leaf edge restraint',(x*3.575,y*2,3.629),
                  (.180,1.827,.025),m['Blued'],.006)
            for j in (-1,1):
                b.box('Rebate on leaf restraint',(x*3.575,y*2+j*.858,3.642),
                     (.189,.062,.013),m['Lead grey'],.004)


def seat_grooves(b):
    """The existing grooves are in the shared fittings batch. Assign a
    rolled, burnished leading edge just to these six channels. Dimensions
    and the seat/roller clearance stay exactly as supplied."""
    mat=b.mat('Turned groove','#747574',.765,.287)
    slots=(-.246,-.216,-.181,.181,.216,.246)
    for o in b.parts('Small fittings'):
        if o.active_material!=b.m['Titanium forgings']:continue
        o.data.materials.append(mat)
        idx=len(o.data.materials)-1
        for poly in o.data.polygons:
            x,y,z=poly.center
            if abs(x-PX)>.181 or abs(z-PZ)>.181:continue
            if min(abs(y+PD+d) for d in slots)<.0021:poly.material_index=idx
    s=Finish(b,mat)
    sep=s.new('SeparateXYZ');s.link(s.P,sep.inputs[0])
    y=s.math('ABSOLUTE',s.add(sep.outputs[1],PD))
    d=s.math('ABSOLUTE',s.add(y,-.181))
    for z in (.216,.246):d=s.math('MINIMUM',d,s.math('ABSOLUTE',s.add(y,-z)))
    texture=s.noise(56,3)
    lip=s.fit(s.add(d,s.mul(.00044,texture)),.00128,.00196)
    hue=s.mix(texture,'#343333','#757779')
    s.set('Base Color',s.mix(lip,hue,'#BCC1BB'))
    s.set('Roughness',s.add(s.fit(texture,.24,.75,.275,.43),s.mul(-.153,lip)))
    s.bump(s.add(s.mul(.25,texture),lip),.00032,.51)

def seat_root_heads(b):
    """Recess the old flat ends beneath their chamfered socket inserts.
    They used to show twice at extreme grazing angles on the left."""
    for o in b.parts('Small fittings'):
        if o.active_material==b.m['graphite']:
            # The cut end above the gland is in the same close focal plane.
            me=bmesh.new()
            me.from_mesh(o.data)
            end_edges=[e for e in me.edges if all(
                abs(v.co.z-4.318)<.0001 and abs(v.co.x-3.116)<.130
                and abs(v.co.y+2.64)<.130 for v in e.verts)]
            if end_edges:
                bmesh.ops.bevel(me,geom=end_edges,offset=.0065,segments=3,
                                affect='EDGES',clamp_overlap=True)
                me.to_mesh(o.data)
                o.data.update()
            me.free()
        if o.active_material!=b.m['alloy']:continue
        for v in o.data.vertices:
            x,y,z=v.co
            if abs(x-3.166)<.037 and abs(y+2.776)<.00001 and min(abs(z-4.144),abs(z-4.705))<.037:
                v.co.y=-2.772
        o.data.update()

def build():
    col=bpy.data.collections.new('CAR')
    bpy.context.scene.collection.children.link(col)
    c,r=base.incoming(col,'CAR_')
    b=Shop(col,c)
    # Order matters for the seeded marks. Keep each section's work together.
    stock(b)
    detail_shared(b)
    washers(b)
    wire(b)
    plate(b)
    locknut(b)
    paint(b)
    spanner(b)
    metalwork(b)
    enamel(b)
    satin(b)
    seat_grooves(b)
    seat_root_heads(b)
    b.p='CAR_Cap_'
    roof_touch(b)

    b.p='CAR_K2_'
    thrust_covers(b)
    pad_fasteners(b)
    back_bolts(b)
    ink_wear(b)
    shoe_root(b)
    stud(b)
    aged_nut(b)
    broken_paint(b)

    b.p='CAR_Cap_'
    weather_cap(b)
    pigment(b)
    roof_edges(b)
    service_cheeks(b)
    landing_optics(b)
    laminate(r)

    b.p='CAR_Drive_'
    rotor_bands(b)
    b.p='CAR_Face_'
    west_door(b)
    receiver(b)
    pack_retainer(b)
