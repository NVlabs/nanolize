"""Two working vessels, local +Y forward, X starboard, Z from the waterplane.
The lead view from southwest is nearly straight up the tug's stern. All ageing is
in vessel space. Every animation is sampled or stored on the data it moves.

S1 at the chosen lens: vessel group at x=.42-.58 and y=.61-.74. Check f1
and f88 for the tug turning. S2 catches the supply stem at the left jamb.
Yard and Batch handle all material and mesh registration. Vessel motion
comes from pose(). The main wash and four lines are independent of their
roots, following their corresponding attachment with stored shape keys.
Edit the tuples here to adjust numbers and placement. Build entry at end.
"""
import random
from math import sin, cos, pi, tau, radians, ceil, exp, atan2
import bpy
from mathutils import Vector, Euler
import base, shared, craft

PREFIX = 'FLEET_'
SEED = 12030606
WASH_SEED = 239
SHIP_L, SHIP_B = base.SHIP_SIZE
TUG_L, TUG_B = base.TUG_SIZE
DECK = 4.26
WORK_BEAM = 14.60
WORK_LENGTH = 719. / WORK_BEAM
AFT = -SHIP_L / 2
HOUSE = AFT + WORK_LENGTH
SIDE = SHIP_B / 2
SIDES = (-1, 1)
TYRES = ((-1,-8.5),(-1,-6.7),(-1,-4.8),(-1,-2.95),(-1,-.7),
         (1,-8.4),(1,-6.1),(1,-4.26),(1,-2.0))
# x, longitudinal centre, length, width, height, finish
LOADS = ((-5.34,-29.5,11.85,2.44,2.62,'cargo'), (-5.18,-16,12.1,2.44,3.49,'slate'),
         (-5.34,-.47,13.46,2.53,2.97,'cargo'), (5.23,-30.4,12.1,2.44,2.88,'slate'),
         (5.08,-16.3,12.1,2.44,2.62,'cargo'), (5.29,-2.4,11.8,2.44,2.74,'steel'),
         (-1.84,.69,9.58,2.58,2.74,'slate'), (1.72,1.64,10.3,2.42,2.65,'slate'),
         (5.27,-16.12,10.2,2.03,1.21,'slate'))
BUNDLES = ((-1.73,-28.52,16.5),(1.67,-28.4,15.3),(-1.62,-12.14,13.4),(1.47,-11.46,12.5))
FAIRLEADS = ((-38.3,6.24,.289),(-34.7,6.09,.211),(14.1,7.6,.197),(20.3,8.27,.694))
REPAIRS = ((-1,-27.31,2.33,3.2,1.8),(-1,-13.23,3.6,1.85,.75),
           (-1,8.71,2.5,1.4,1.33),(1,-20.13,2.3,2.45,1.65))
SCOURS = ((-1,-33.4),(-1,-8.5),(1,4.1))
DRAINS = (-31.82,-20.5,-19.45,-6.4,5.61)
KEYS = range(-5,226,6)
ZERO = (0,0,0)

# Deck projectors in ship space, then line sampling and shoulder settings.
FLOOD_POINTS = ((-6.53,8.95,11.42,-.155,.43),(-.13,8.92,11.58,.054,.35),
                (6.48,8.89,11.22,-.21,.38),(-7.587,-38.09,7.67,1.151,.39),
                (7.52,-37.81,7.62,-1.53,.48))
LINE_SEGMENTS = 42
LINE_RADIUS = .074
ABRADED = (0,2)
JET_RADIUS = 23.8
JET_START = -.54
JET_LENGTH = 61.
WASH_ROWS = 254
WASH_COLS = 86
# distance along jet, cross offset, roll radius, angle of entry, spin
EDDIES = ((19.,-7.7,5.4,.6,1),(35.,7.0,6.55,1.35,-1),(46.,-6.5,5.25,1.4,1))
SMEARS = ((10.,-4.2,18.),(24.,2.4,24.),(34.,-2.94,16.8))

SUPPLY_WATCH = ((2,4),(0,4),(1,0),(4,6),(3,6))
TUG_WATCH = ((1,4),(0,5),(1,6))
DRAFT_STATIONS = (-37.,15.16)
SKID_LOADS = (1,3,6,7)
SIDE_LIGHTS = ('port','stbd')
TUG_SWING = .125     # radians on either side of mean heading
TUG_PUSH = 3.47      # metres of beamwise drift, peak
TUG_SCANNER = -tau*24./(60.*base.FPS) # 24 rpm
TURN_KEYS = range(-5,225,3)



class Yard:
    def __init__(self):
        self.c = bpy.data.collections.new('FLEET')
        bpy.context.scene.collection.children.link(self.c)
        self.rng = random.Random(SEED)
        self.mat = {}
        self.finishes()

    def obj(self,name,data=None,parent=None,loc=ZERO):
        o=bpy.data.objects.new(PREFIX+name,data)
        self.c.objects.link(o)
        o.parent=parent
        o.location=loc
        return o

    def finishes(self):
        m=self.mat
        for key in ('ivory','ink','rubber','graphite','alloy','tile','yellow'):
            m[key]=shared.material(key,PREFIX)
        for k,c,metal,r in (
          ('oxide','B9654E',.095,.425),('repair','723732',.16,.44),
          ('stain','4A2620',.09,.54),('weeping','8F3B1D',.07,.54),
          ('redlead','CF8257',.08,.55),('sanded','C1A58C',.22,.43),
          ('bloom','E1D1B3',.03,.71),('lichen','696244',.02,.69),
          ('primer','824437',.12,.53),('wire','B9AD95',.35,.36),
          ('anti','672F27',.12,.5),('boot','322D2E',.08,.51),('salt','948168',.11,.55),
          ('rust','492219',.09,.59),('tug','357582',.12,.39),('deck','656562',.27,.41),
          ('slate','596C7A',.19,.42),('cargo','705950',.13,.43),('steel','60696D',.53,.31),
          ('canvas','79857A',.01,.59),('oilskin','73685A',.02,.43),
          ('tote','989D94',.02,.49),('cedar','B8986C',0,.64),('reefer','657F8B',.13,.42),
          ('tar','2F393D',.09,.52),('glass','243A42',.37,.16),('shaded','475A5E',.43,.205),('wood','89704C',0,.56),
          ('rope','BDAC8F',.015,.67),('buoy','BD552A',.1,.44),('ochre','C4964C',.15,.39),
          ('soot','121920',.04,.52),('grey','ACB3AC',.21,.39),('foam','DEE7E3',0,.43)):
            m[k]=shared._surface(PREFIX+k,c,metal,r)
        for i,k in enumerate(('oxide','tug','ivory','anti','slate','tar','graphite','deck','cargo','grey','rubber',
                              'canvas','oilskin','tote','cedar','reefer')):
            craft.vary(m[k],hue=.006,value=.23,rough=.24,scale=.45,seed=20.+i)
        craft.wet(m['deck'],puddles=.33)
        antifouling(m['oxide'],.84,'35211E','573026','CCB59A')
        antifouling(m['boot'],.14,'251F21','534636','685E4D')
        antifouling(m['tug'],.36,'25302F','342E2A','7A7468')
        antifouling(m['salt'],.03,'46362D','58332B','BBB6A2')
        antifouling(m['ivory'],-.46,'6F5444','969384','AC9586')
        for key in ('oxide','tug','ivory','repair','rubber','primer','redlead'):
            plate_finish(m[key])
        for key,name,col,power in (
            ('flood','Flood_4400K',(1,.745,.508,1),5.),
            ('lit','Watch_2800K',(1,.425,.13,1),1.5),
            ('port','RunningPort',(1,.014,.005,1),8.),
            ('stbd','RunningStarboard',(.008,.84,.11,1),8.),
            ('nav','RunningWhite_5600K',(1,.89,.77,1),8.)):
            m[key]=shared._surface(PREFIX+'EMIT_'+name,'57574C',.12,.18)
            p=craft.principled(m[key])
            p.inputs['Emission Color'].default_value=col
            p.inputs['Emission Strength'].default_value=power
            m[key].cycles.emission_sampling='NONE'
        warm_glass(m['lit'])


def plate_finish(m):
    """Long dull spots in the rolled sheet, independent of the drips."""
    p=craft.principled(m)
    nt=m.node_tree
    co=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    scale=nt.nodes.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(.4,.4,1.7)
    nt.links.new(co,scale.inputs[0])
    mill=craft._noise(nt,.39,4.,coords=scale.outputs[0]).outputs['Fac']
    def op(kind,a,b): return craft._math(nt,kind,a,b)
    base=craft._source(nt,p.inputs['Base Color'])
    k=nt.nodes.new('ShaderNodeHueSaturation')
    nt.links.new(base,k.inputs['Color'])
    nt.links.new(op('ADD',.518,op('MULTIPLY',mill,.923)),k.inputs['Value'])
    nt.links.new(k.outputs[0],p.inputs['Base Color'])
    buckle=nt.nodes.new('ShaderNodeBump')
    nt.links.new(mill,buckle.inputs['Height'])
    buckle.inputs['Distance'].default_value=.038
    buckle.inputs['Strength'].default_value=.32
    if p.inputs['Normal'].is_linked:
        nt.links.new(p.inputs['Normal'].links[0].from_socket,buckle.inputs['Normal'])
    nt.links.new(buckle.outputs[0],p.inputs['Normal'])


def warm_glass(m):
    """Keep the nominal lamp strength. The curtain breaks up its colour."""
    p=craft.principled(m)
    nt=m.node_tree
    scale=nt.nodes.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(2.,2.,.48)
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],scale.inputs[0])
    ripple=craft._noise(nt,.96,3.,coords=scale.outputs[0]).outputs['Fac']
    color=craft._source(nt,p.inputs['Emission Color'])
    fac=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',ripple,.29),2.41,True)
    nt.links.new(craft._mix_color(nt,fac,(.24,.088,.023,1.),color),p.inputs['Emission Color'])



def antifouling(m,near,deep,dry,flake):
    """Lost gloss on the old tide mark, longer runs down the sheer plating.
    Coordinates stay with the plating as the ship rolls."""
    p=craft.principled(m)
    nt=m.node_tree
    co=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(co,xyz.inputs[0])
    def noise(stretch,freq,detail):
        st=nt.nodes.new('ShaderNodeVectorMath')
        st.operation='MULTIPLY'
        st.inputs[1].default_value=stretch
        nt.links.new(co,st.inputs[0])
        return craft._noise(nt,freq,detail,coords=st.outputs[0],rough=.61).outputs['Fac']
    def mx(op,a,b=0,clamp=False):
        return craft._math(nt,op,a,b,clamp)
    def combine(t,low,high):
        return craft._mix_color(nt,t,low,high)
    drips=noise((1.,1.,.082),1.31,3.7)
    tide=noise((.16,.16,1.),3.2,4.3)
    chips=noise((.49,.49,1.),4.1,4.)
    scum=mx('ADD',mx('MULTIPLY',chips,.64),mx('MULTIPLY',tide,.36))
    mask=mx('MULTIPLY',mx('SUBTRACT',scum,.48),8.,True)
    limit=mx('SUBTRACT',mx('MULTIPLY',tide,1.34),mx('SUBTRACT',xyz.outputs[2],near))
    damp=mx('MULTIPLY',limit,1.84,True)
    crust=mx('MULTIPLY',mask,damp)
    line=mx('MULTIPLY',mx('SUBTRACT',drips,.465),3.8,True)
    base=craft._source(nt,p.inputs['Base Color'])
    rusted=combine(mx('MULTIPLY',line,.77 if near>.8 else .53),base,shared.linear(dry))
    salt=combine(mx('MULTIPLY',crust,.87),rusted,shared.linear(flake))
    low=combine(mx('MULTIPLY',damp,.33),salt,shared.linear(deep))
    nt.links.new(low,p.inputs['Base Color'])
    nt.links.new(mx('ADD',mx('ADD',.235,mx('MULTIPLY',line,.22)),mx('MULTIPLY',crust,.235)),
                 p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    nt.links.new(mx('ADD',mx('MULTIPLY',chips,.36),crust),bump.inputs['Height'])
    bump.inputs['Distance'].default_value=.045
    bump.inputs['Strength'].default_value=.32
    nt.links.new(bump.outputs[0],p.inputs['Normal'])



class Batch:
    """Merge fittings of one assembly while keeping cylindrical sides smooth."""
    def __init__(self,yard,parent,name):
        self.y,self.parent,self.name=yard,parent,name
        self.v,self.f,self.idx,self.smooth=[],[],[],[]
        self.mats={}
    def face(self,indices,mat,smooth=False):
        self.f.append(tuple(indices))
        self.idx.append(self.mats.setdefault(mat,len(self.mats)))
        self.smooth.append(smooth)
    def quad(self,m,a,b,c,d):
        i=len(self.v)
        self.v.extend((a,b,c,d))
        self.face(range(i,i+4),m)
    def box(self,m,p,d,rot=ZERO):
        i=len(self.v)
        R=Euler(rot).to_matrix() if rot!=ZERO else None
        for s in shared._SIGNS:
            q=Vector((s[0]*d[0]*.5,s[1]*d[1]*.5,s[2]*d[2]*.5))
            self.v.append(Vector(p)+(R@q if R else q))
        for f in shared._BOX_FACES:
            self.face((i+j for j in f),m)
    def loft(self,m,rings,smooth=False,caps=True,top=None):
        i,n=len(self.v),len(rings[0])
        for ring in rings: self.v.extend(ring)
        for k in range(len(rings)-1):
            j=i+k*n
            for a in range(n):
                h=j+(a+1)%n
                self.face((j+a,h,h+n,j+n+a),m[k] if isinstance(m,list) else m,smooth)
        if caps:
            self.face(range(i+n-1,i-1,-1),m[0] if isinstance(m,list) else m)
            self.face(range(len(self.v)-n,len(self.v)),top or (m[-1] if isinstance(m,list) else m))
    def rod(self,m,a,b,r,n=8,r2=None):
        v=(Vector(b)-Vector(a)).normalized()
        u=v.orthogonal().normalized()
        w=v.cross(u)
        ds=[cos(j*tau/n)*u+sin(j*tau/n)*w for j in range(n)]
        self.loft(m,[[Vector(p)+d*q for d in ds] for p,q in ((a,r),(b,r if r2 is None else r2))],True)
    def pipe(self,m,pts,r,n=8):
        pts=list(map(Vector,pts))
        rings=[]
        u=None
        for i,p in enumerate(pts):
            v=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            if u is None: u=v.orthogonal()
            w=v.cross(u).normalized()
            u=w.cross(v)
            rings.append([p+r*(cos(tau*k/n)*u+sin(tau*k/n)*w) for k in range(n)])
        self.loft(m,rings,True)
    def cyl(self,m,x,y,z0,z1,r,n=12,r2=None):
        self.rod(m,(x,y,z0),(x,y,z1),r,n,r2)
    def finish(self,bevel=0):
        me=bpy.data.meshes.new(PREFIX+self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats: me.materials.append(self.y.mat[m])
        me.polygons.foreach_set('material_index',self.idx)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        me.set_sharp_from_angle(angle=.73)
        obj=self.y.obj(self.name,me,self.parent)
        if bevel:
            mod=obj.modifiers.new(PREFIX+'Rolled lip','BEVEL')
            mod.width=bevel
            mod.segments=2
            mod.angle_limit=.68
            mod.harden_normals=True
        return obj


def octagon(x,y,z,w,l,c):
    a,b=w*.5,l*.5
    return [(x+i,y+j,z) for i,j in ((a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c),(-a+c,-b),(a-c,-b))]


def ship_side(y):
    if y< -38.6:
        return SIDE-1.09*((y+38.6)/1.4)**2
    u=max(0,(y-17.5)/(SHIP_L*.5-17.5))
    return SIDE-(SIDE-.11)*(u**2*.64+.36*u**3)


def ship_ring(z,start=AFT,scale=1,shorten=0,sheer=0):
    ys=[y for y in (-40,-39.8,-39.55,-39.15,-38.6,-35,-15,0,9,14,17.5) if y>start]
    ys=[start]+ys+[18+i*.5 for i in range(45)]
    return [(s*ship_side(y)*scale,y-shorten*max(0,(y-18)/22)**2,z+sheer*max(0,(y-19)/21)**2)
            for s in (1,-1) for y in (ys if s==1 else ys[::-1])]


def railing(b,pts,material='grey',h=1.07,step=1.65,mid=True):
    """Stanchions from each knuckle. No break at the bends."""
    pts=list(map(Vector,pts))
    for a,c in zip(pts,pts[1:]):
        n=ceil((c-a).length/step)
        for i in range(n):
            foot=a.lerp(c,i/n)
            b.rod(material,foot,foot+Vector((0,0,h)),.043,6)
    b.rod(material,pts[-1],pts[-1]+Vector((0,0,h)),.043,6)
    b.pipe(material,[p+Vector((0,0,h)) for p in pts],.047,7)
    if mid: b.pipe(material,[p+Vector((0,0,h*.49)) for p in pts],.028,6)


def lifering(b,p,r,rot=0):
    x,yp,z=p
    def pos(a):
        return (x+r*cos(a)*cos(rot),yp+r*cos(a)*sin(rot),z+r*sin(a))
    pts=[pos(tau*i/28) for i in range(29)]
    b.pipe('buoy',pts,.106)
    for i in range(4):
        a=tau*i/4+.64
        b.rod('ivory',pos(a-.19),pos(a+.19),.111)
    b.box('steel',(x-.12*sin(rot),yp+.12*cos(rot),z),(.19,.107,r*2.27),(0,0,rot))


def ladder(b,p,h,rot=0,w=.61):
    x,yp,z=p
    v=Vector((cos(rot),sin(rot),0))
    a,c=Vector(p)-v*w*.5,Vector(p)+v*w*.5
    for start in (a,c):
        b.rod('steel',start,start+Vector((0,0,h+.6)),.047)
    for i in range(ceil(h/.34)):
        o=Vector((0,0,.12+i*.34))
        b.rod('grey',a+o,c+o,.033,6)


def sign(y,root,name,body,pos,h,rot=0,material='ivory',stretch=.92):
    """Paintwork. Rot=0 faces the stern, rot=-pi/2 faces port."""
    data=bpy.data.curves.new(PREFIX+name,'FONT')
    data.body=body
    data.size=h/.725
    data.space_character=1.12
    data.align_x='CENTER'
    data.align_y='CENTER'
    data.resolution_u=2
    data.materials.append(y.mat[material])
    ob=y.obj(name,data,root,pos)
    ob.scale.x=stretch
    ob.rotation_euler=(pi*.5,0,rot)
    return ob


def draft_marks(b,s,yp):
    """100 mm raised decimetre figures, every 200 mm on the vertical.
    Bottom of '62' aligns with the mark just over the loaded WL."""
    x=s*(SIDE+.011)
    # segmented stencil numerals in the small scale
    strokes=(((0,1),(.62,1)),((.62,1),(.62,.5)),((.62,.5),(.62,0)),((.62,0),(0,0)),
             ((0,0),(0,.5)),((0,.5),(0,1)),((0,.5),(.62,.5)))
    digits=('012345','12','01643','01623','5612','05623','056234','012','0123456','056123')
    for val in range(58,84,2):
        z=val*.1-base.SHIP_DRAFT
        mat='ink' if .63<z<.8 else 'rope' if z<.6 else 'ivory'
        for n,d in enumerate(str(val)):
            for idx in digits[int(d)]:
                (a,c),(e,g)=strokes[int(idx)]
                b.box(mat,(x,yp+s*((n-.5)*.092+(a+e-.62)*.041),z+.0065+(c+g)*.0435),
                      (.018,.013+.082*abs(e-a),.013+.087*abs(g-c)))
        if val%10==0:
            b.box(mat,(x,yp-.183*s,z+.02),(.018,.115,.041))
    # Old staff next to the small raised figures. Broad white landings
    # at the half and whole metres can still be read from the quay.
    if s<0:
        for j in range(7):
            z=6.0-base.SHIP_DRAFT+.5*j
            span=.52 if not j%2 else .28
            b.box('bloom' if j>2 else 'sanded',(s*(SIDE+.048),yp+.20+span*.5,z+.054),
                  (.014,span,.108))
        b.box('bloom',(s*(SIDE+.047),yp+.223,1.5),(.018,.09,2.94))


def rivulet(b,yp,z,width,length,s=-1,x=SIDE,rng=None):
    """Oxide feathering down from a welded seam. Widest at its source."""
    rng=rng or b.y.rng
    for j in range(10):
        u=yp+width*rng.uniform(-.48,.48)
        w=width*rng.uniform(.04,.32)
        h=length*rng.uniform(.07,1.08)
        drift=rng.uniform(-.058,.073)
        mat=rng.choice(('weeping','rust','weeping','weeping','stain'))
        x0=s*(x+.012+.0017*j)
        prev=None
        for k,t in enumerate((0.,.15,.42,.76,1.)):
            a=u+drift*t+rng.uniform(-.023,.023)
            tail=(x0,a+w*(1-.86*t),z-h*t)
            head=(x0,a,z-h*t)
            if prev is not None:
                b.quad(mat,prev[0],prev[1],tail,head)
            prev=(head,tail)


def cutout(b,center,width,height,normal=(0,-1,0),lining='ink',rim='steel',thick=.052):
    """Dark recessed fairlead + burnished lip, arbitrary horizontal bearing."""
    d=Vector(normal).normalized()
    across=Vector((-d.y,d.x,0))
    up=Vector((0,0,1))
    p=Vector(center)
    def outline(w,h,offset):
        return [p+across*i+up*j+d*offset for i,j,k in octagon(0,0,0,w,h,min(w*.22,h*.22))]
    b.loft([lining,rim],[outline(width+.07,height+.07,-.05),outline(width+.07,height+.07,.018),
                        outline(width,height,.06)],top=lining)
    if thick:
        path=outline(width,height,.062)
        b.pipe(rim,path+[path[0]],thick,6)


def stem_detail(y,root):
    """Last metres of both sides. A slice of this runs behind the hall
    jamb at the head of S2, closer than the whole of S1."""
    b=Batch(y,root,'Supply_Stem')
    tip=.5*SHIP_L
    def p(s,yp,z,out=.0):
        return (s*(ship_side(yp)+out),yp,z)
    def sheer(yp):
        return 12.54+1.49*((yp-19)/21)**2
    for s in SIDES:
        # fine seams interrupt the run of salt down the side
        for z,m,r in ((4.27,'stain',.016),(6.32,'repair',.018),(9.02,'ivory',.026),
                      (12.31,'grey',.019)):
            pts=[]
            for j in range(27):
                yp=27+j*.5
                k=(yp-19)/21
                h=z+(.48 if z<10 else 1.016)*k*k if z>8 else z
                pts.append(p(s,yp,h,.002))
            b.pipe(m,pts,r,5)
        for yp in (31.41,37.76,39.42):
            x=s*ship_side(yp)
            b.cyl('grey',x,yp,9.02+.48*((yp-19)/21)**2,sheer(yp),.017,5)
            b.cyl('stain',x,yp,.98,9.02+.48*((yp-19)/21)**2,.017,5)
        # A deep oval hawse slot with a tarnished sleeve and a broken oxide wash
        yp=38.26
        d=Vector((s,(ship_side(yp-.01)-ship_side(yp+.01))*50,0)).normalized()
        t=Vector((-d.y,d.x,0))
        middle=Vector(p(s,yp,11.87))
        cutout(b,middle,1.09,.532,d,'soot','grey',.073)
        b.rod('alloy',middle+d*.091-t*.412-Vector((0,0,.19)),
                      middle+d*.091+t*.412-Vector((0,0,.19)),.075)
        rng=random.Random(SEED+s)
        for j in range(11):
            yy=yp+rng.choice((-.32,.28))+.145*rng.uniform(-1,1)
            h=(.23+1.47*rng.random())*(.46 if yy<yp else 1.04)
            span=rng.uniform(.049,.213)*(.72 if yy<yp else 1)
            mat=rng.choice(('salt','weeping','redlead','wood')) if yy>=yp else 'wood'
            off=.011+j*.0014
            prev=None
            for k,f in enumerate((0.,.16,.32,.51,.69,.81,1.)):
                left=yy+.042*f+.021*sin(j*2.+3*k)
                right=left+span*(1.-.91*f)*(.82+.18*cos(5*j+k))
                lo,hi=p(s,left,11.67-h*f,off),p(s,right,11.67-h*f,off)
                if prev:
                    shade=mat if k<4 else ('salt' if k<6 else 'sanded')
                    b.quad(shade,prev[0],prev[1],hi,lo)
                prev=lo,hi
        for j in range(6):
            yy=37.02+j*.54
            h=sheer(yy)
            b.rod('steel' if j in (1,4) else 'ivory',p(s,yy,h+.105),p(s,yy+.28,sheer(yy+.28)+.105),.049,7)
        # scupper at the knuckle, and a worn toe rail under stanchions
        for j in range(17):
            yp=31+j*.5
            y1=yp+.497
            if j in (4,11): continue
            b.quad('grey',p(s,yp,sheer(yp)),p(s,y1,sheer(y1)),
                   p(s,y1,sheer(y1)+.181),p(s,yp,sheer(yp)+.18))
        for yp in (35,37,39):
            b.cyl('steel',s*ship_side(yp),yp,sheer(yp)-.03,sheer(yp)+.24,.083)
            b.rod('grey',p(s,yp,sheer(yp)+.79),p(s,yp-.47,sheer(yp-.47)+.06,-.069),.033,6)
    for z0,z1,mat in ((-.06,.76,'boot'),(.76,9.48,'repair'),(9.48,14.14,'ivory')):
        b.cyl(mat,0,39.859,z0,z1,.159,18)
    for z in (14.01,14.436,14.882):
        b.rod('ivory',(-.124,tip,z),(.124,tip,z),.059)
    b.cyl('alloy',0,38.44,17.56,17.79,.097,12)
    b.cyl('steel',0,38.44,16.94,17.11,.117)
    b.rod('grey',(-.046,38.40,17.01),(-.42,38.18,17.01),.048)
    hanging(b,'rope',(-.39,38.2,17.),(-.69,37.72,14.11),.099,.018,-.069)
    b.cyl('slate',0,38.44,14.38,14.46,.161)
    b.cyl('ivory',0,38.44,14.46,14.58,.117)
    b.finish()



def bow_fittings(y,root):
    b=Batch(y,root,'Supply_Anchor')
    for s in SIDES:
        sign(y,root,'Night_Tide','NIGHT TIDE',(s*(SIDE+.032),14.23,6.87 if s<0 else 6.46),.885,s*pi/2,'ivory',.89)
        # Casting on the narrowing bows, shoulders of the recessed anchor fluke.
        for yp in (32.65,):
            x=ship_side(yp)
            slope=(ship_side(yp-.1)-ship_side(yp+.1))*5
            d=Vector((s,slope,0)).normalized()
            p=Vector((s*x,yp,5.4))
            cutout(b,p,2.52,2.09,d,'soot','repair',.116)
            u=Vector((-d.y,d.x,0))
            c=p+d*.26-Vector((0,0,.61))
            b.rod('graphite',c,c+Vector((0,0,1.42)),.237)
            b.rod('steel',c-u*.83,c+u*.83,.17)
            for k in SIDES:
                b.rod('boot',c+k*u*.61,c+k*u*.96+Vector((0,0,.82)),.322,6,.117)
            if s<0:
                # The plate above the port anchor is burnished in two arcs
                # by the tips, the starboard casting still has the old paint.
                for end in SIDES:
                    a=c+u*.63*end+d*.244
                    q=c+u*.95*end+d*.102+Vector((0,0,.85))
                    b.rod('steel',a,q,.094,6,.064)
                    b.rod('sanded',q-(q-a)*.31,q,.074,6,.051)
                b.rod('alloy',c+d*.158-u*.775,c+d*.158+u*.38,.088,7)
        for yp,z in ((30.4,7.6),(33.73,7.82),(36.5,7.96),(8.1,3.18),(11.3,3.2),(18.73,3.14)):
            x=ship_side(yp)
            d=Vector((s,5*(ship_side(yp-.1)-ship_side(yp+.1)),0)).normalized()
            p=Vector((s*x,yp,z))
            b.rod('steel',p-d*.018,p+d*.04,.211,14)
            b.rod('ink',p+d*.036,p+d*.053,.155,14)
        for yp in (18.95,23.2):
            # Transverse thruster hazard symbol
            p=Vector((s*(ship_side(yp)+.035),yp,1.98))
            d=Vector((s,5*(ship_side(yp-.1)-ship_side(yp+.1)),0)).normalized()
            l=Vector((-d.y,d.x,0))
            v=Vector((0,0,1))
            path=[p+.375*(cos(a*tau/18)*l+sin(a*tau/18)*v) for a in range(19)]
            b.pipe('rope',path,.039,5)
            for i in range(4):
                b.rod('rope',p,p+.284*(cos(i*pi/2+.38)*l+sin(i*pi/2+.38)*v),.036,6,.076)
        # A shaped upstand at the shoulder of the enclosed forecastle
        pts=[23.+j*.5 for j in range(35)]
        def point(yp):
            h=12.53+1.47*max(0,(yp-19)/21)**2
            return (s*ship_side(yp),yp,h)
        rail=[point(yp) for yp in pts]
        b.pipe('ivory',rail,.117)
        railing(b,rail[::4]+[rail[-1]],'grey',.88,2.3)
        # Curved spray hood over the anchor well
        for idx,yp in enumerate((29.23,35.41)):
            x=s*ship_side(yp)
            h=12.58+1.5*max(0,(yp-19)/21)**2
            b.cyl('grey',x*.57,yp,h-.2,h+.34,.516,16)
            b.cyl('ink',x*.57,yp,h+.29,h+.46,.57,16)
    b.finish()
    b=Batch(y,root,'Supply_Jackstaff')
    b.cyl('ivory',0,38.44,13.72,17.75,.102,12,.058)
    b.cyl('steel',0,38.44,13.72,14.28,.196)
    for s in SIDES:
        b.rod('grey',(s*.74,37.2,13.64),(0,38.44,15.96),.051)
    b.finish()


def hull_history(y,root):
    b=Batch(y,root,'Supply_Alongside')
    rng=random.Random(SEED+904)
    # In line with midship draft. A rubbed load line disc and the five
    # short seasonal bars, in weathered biscuit paint.
    for s in SIDES:
        p=Vector((s*8.138,-.41,.39))
        f=Vector((0,1.,0))
        up=Vector((0,0,1.))
        b.pipe('rope',[p+.204*(cos(tau*k/24)*f+sin(tau*k/24)*up) for k in range(25)],.025,5)
        b.rod('rope',p-.32*f,p+.32*f,.027,5)
        b.rod('rope',p+.51*f-.24*up,p+.51*f+.42*up,.023,5)
        for i in range(6):
            c=p+f*.51+up*(i-2)*.122
            b.rod('rope',c,c+f*(.231 if i<4 else -.231),.019,5)
        # seam dressing, cropped below the overhang. Horizontals are quiet.
        for z,m in ((1.06,'repair'),(2.88,'stain'),(4.235,'stain')):
            b.rod(m,(s*8.101,-38.33,z),(s*8.101,17.51,z),.017,6)
        for yp in (-29.85,-9.18,6.3):
            for side in SIDES:
                x=s*8.151
                for j in range(24):
                    u=yp+side*rng.uniform(.683,1.24)
                    z=rng.triangular(.422,5.02,2.3)
                    w=rng.uniform(.067,.641)
                    h=rng.uniform(.043,.248)
                    m=rng.choice(('rust','stain','repair','boot','weeping','repair'))
                    a=x+s*.00058*j
                    b.quad(m,(a,u,z),(a,u+side*w*.56,z+h*.28),
                          (a,u+side*w,z+h*.14),(a,u+side*w*.27,z-h*.55))
                # Polished lands on the knuckle faces, chipped paint alongside
                for j in range(11):
                    h=rng.uniform(.029,.214)
                    b.box('tar' if j%4 else 'graphite',(s*8.308,yp+side*.58+rng.uniform(-.063,.078),rng.uniform(1.16,4.35)),
                          (.011,rng.uniform(.086,.152),h))
        # At the old loaded line, eroded antifouling through the paint
        for centre,count in ((-23.86,39),(-7.23,56),(8.98,68),(22.18,19)):
            for j in range(count):
                u=centre+rng.triangular(-3.79,4.57,0)
                w=rng.uniform(.14,1.89)
                z=rng.triangular(.12,1.418,.725)
                h=rng.uniform(.04,.27)
                mat=rng.choice(('rust','stain','anti','wood','salt','boot'))
                def v(f,t):
                    vp=u+w*f
                    return (s*(ship_side(vp)+.033+.00048*j),vp,z+h*t)
                b.quad(mat,v(0,.06),v(.156,-.62),v(1,.24),v(.34,.539))
        # Dark drag down from anchor and mooring openings
        for j in range(21):
            yy=32.71+rng.uniform(-.88,.87)
            w=rng.uniform(.028,.14)
            h=rng.uniform(.3,2.34)
            x=(ship_side(yy)+.021+.001*j)*s
            x1=(ship_side(yy+w)+.021+.001*j)*s
            m=rng.choice(('rust','repair','stain','weeping'))
            b.quad(m,(x,yy,4.41),(x1,yy+w,4.41),(x*.85+x1*.15,yy+.15*w,4.41-h),(x,yy,4.46-h))
        for yp in (-38.14,-28.34,-15.3,1.91,7.73):
            rivulet(b,yp,4.81,.33,rng.uniform(.67,1.72),s,rng=rng)
        # Taller rivulets at the plate ends, broken by the rubbing strake.
        for yp in (10.34,13.03,17.16):
            rivulet(b,yp,8.77,.26,rng.uniform(.63,1.22),s,rng=rng)
    b.finish()



def port_wear(y,root):
    """Port takes other boats alongside. Dry shell crust, fender scrapes,
    drain rust and previous paint show in interrupted bands of different ages."""
    b=Batch(y,root,'Supply_Rubbed_off')
    rng=random.Random(6196)
    def v(yp,z,off):
        return (-ship_side(yp)-off,yp,z)
    def chip(yp,z,width,height,material,offset,tilt=0.):
        a,b0,c,d,e=(rng.uniform(.42,1.0) for i in range(5))
        def p(u,h): return v(yp+width*u,z+height*h+tilt*u,offset)
        b.quad(material,p(-.5,0),p(-.16,.5*a),p(.22,.39*b0),p(.5,.11*c))
        b.quad(material,p(-.5,0),p(.5,.11*c),p(.09,-.47*d),p(-.38,-.3*e))
    # Built-up high-water crust and a ragged lower fringe at the old trim.
    for j in range(360):
        t=j/360.
        yp=-38.+76.*t
        z=.84+.18*sin(.39*yp)+.079*sin(2.2*yp)+.14*t
        h=.28+.16*sin(.61*yp+1.)+.06*cos(.37*yp)
        if rng.random() < .72:
            chip(yp,z-.29,rng.uniform(.23,1.2),rng.uniform(.1,.39),
                 rng.choice(('boot','lichen','salt','rust')),.063+rng.random()*.009)
        if rng.random() < .57+.21*sin(yp*.51)+.21*cos(yp*.82):
            chip(yp,z,rng.uniform(.16,1.17),rng.uniform(.15,.42)+h*.55,
                 rng.choice(('bloom','salt','sanded','lichen','sanded','redlead')),.069+rng.random()*.013)
    # Repeated landings against the chafing bars expose undercoat on the
    # outboard corners. Only the last few scrapes are through to the steel.
    for centre,z0,extent,slope in ((-32.,2.21,3.69,.09),(-10.6,3.31,4.28,-.17),
                                   (5.7,2.66,2.82,.24),(18.51,3.3,3.08,-.06)):
        for j in range(37):
            d=rng.triangular(-extent,extent,0.)
            w=rng.uniform(.31,2.41)
            m=rng.choice(('rust','repair','stain','redlead','redlead','primer','sanded','wood'))
            chip(centre+d,z0+slope*d+rng.triangular(-1.1,.9,.04),w,rng.uniform(.094,.41),
                 m,.04+rng.random()*.022,slope*w+rng.uniform(-.138,.138))
    for i in range(47):
        for e in SIDES:
            u=32.65+1.11*e+rng.uniform(-.26,.3)
            z=rng.triangular(2.92,6.53,4.39)
            m=rng.choice(('stain','rust','weeping','redlead','sanded')) if z>4.3 else 'weeping'
            chip(u,z,rng.uniform(.16,.47),rng.uniform(.12,.48),m,.042+.0004*i,e*.23)
    # Pale forward gauge on a different plate, peppered with old red lead.
    for i in range(22):
        z=.24+i*.2
        yp=29.68+z*.17
        w=.44 if i%5==4 else .216
        m='salt' if i<4 or i in (12,13,17) else 'bloom'
        b.quad(m,v(yp,z,.029),v(yp+w,z,.029),v(yp+w,z+.107,.029),v(yp,z+.107,.029))
    # Iron-rich runoff. Deep cores inside the older diffuse stain.
    drains=[(yp,4.38) for yp in DRAINS]
    drains.extend((yp,4.731) for yp in (-38.35,-36.35,-28.6,-14.9,-2.3,1.5,8.1))
    drains.extend(((10.33,9.61),(21.03,9.61),(27.09,9.61),(32.65,4.43)))
    for k,(yp,z0) in enumerate(drains):
        length=rng.uniform(1.17,3.47) if k<12 else rng.uniform(1.42,2.99)
        u=yp+rng.choice((-.34,.26,.39))
        width=rng.uniform(.18,.48) if k!=15 else .77
        for j,m in enumerate(('primer','weeping','stain','rust','redlead')):
            a=u+rng.uniform(-.17,.17)
            if k==15: a+=rng.uniform(-.53,.34)
            w=width*[1.61,1.,.51,.32,.19][j]
            h=length*rng.uniform(.64,1.12)
            dy=rng.uniform(-.12,.19)
            prev=None
            for t in (0,.21,.32,.6,.86,1.):
                e=w*(1.-.94*t)*rng.uniform(.39,.64)
                u0=a+dy*t+rng.uniform(-.05,.04)
                z=z0-t*h
                p,q=[v(u0+s*e,z,.042+.003*j) for s in SIDES]
                if prev: b.quad(m,prev[0],prev[1],q,p)
                prev=p,q
    b.finish()


def side_fenders(y,root):
    """Tyres turned out over the port rail in working pairs. Two were
    re-hung higher. Allow daylight between the iron and the transom bars."""
    b=Batch(y,root,'Supply_Standby_fenders')
    rng=random.Random(4065)
    stations=((-34.46,2.14,.79),(-32.54,2.68,.89),(-24.07,3.12,.77),
              (-17.25,2.27,.83),(-5.22,2.39,.91),(-3.18,2.97,.75),(3.72,2.8,.80))
    for i,(yp,z,r) in enumerate(stations):
        tilt=rng.uniform(-.083,.078)
        def tyre(a,d,h):
            return Vector((-SIDE-.264-h*r+tilt*cos(a),yp+r*d*sin(a),z+r*d*cos(a)))
        profile=((- .26,.48),(-.26,.84),(-.19,.98),(.14,1.),(.26,.91),(.292,.76),
                 (.26,.55),(.19,.48),(.12,.447),(-.25,.447),(-.26,.48))
        face='tar' if i in (2,5) else 'rubber'
        b.loft(['rubber']*4+[face,face,'rubber','rubber','soot','rubber'],
               [[tyre(j*tau/20,d,h) for j in range(20)] for h,d in profile],True,False)
        # Scuffed edge, faint chalk strokes and new wear on the shoulder
        b.pipe('tar',[tyre(j*tau/20,.74,.293) for j in range(21)],.032,5)
        if i in (1,3,4):
            start=rng.uniform(.43,2.)
            for j in range(3):
                a=start+.14*j
                b.rod('salt',tyre(a,.59,.284),tyre(a+.052,.82,.31),.039,5)
        offset=rng.uniform(-.42,.4)
        eye=tyre(offset*.63,.93,.17)
        hanger=Vector((-SIDE-.09,yp+offset,5.57+rng.uniform(-.16,.13)))
        b.box('primer',hanger+Vector((.074,0,-.17)),(.079,.48,.61))
        b.rod('steel',hanger+Vector((.1,0,0)),hanger-Vector((.12,0,0)),.141,10)
        b.rod('wire',eye+Vector((.12,0,0)),eye-Vector((.13,0,0)),.079)
        mid=eye.lerp(hanger,.47)+Vector((-.076,.02,-.035))
        b.pipe('wire' if i in (1,5) else 'steel',[eye,mid,hanger],.048,6)
        # The links fuse at this distance. Alternate the broad face and edge.
        for j in range(0,round((eye-hanger).length/.158),2):
            t=.158*j/(eye-hanger).length
            p=eye.lerp(mid,t*2) if t<.5 else mid.lerp(hanger,2*t-1)
            b.rod('alloy' if i%3 else 'steel',p,p+Vector((.016,.009,.123)),.071,6)
    # Short working lines secured over the side by the rubbing points,
    # below the coaming. Worn sleeves where they lead over the lip.
    for j,(a,c,dip) in enumerate(((-36.3,-30.69,1.41),(-19.9,-14.84,1.12),(-6.31,-1.66,1.62))):
        def hand(t):
            y0=a+(c-a)*t
            return Vector((-8.19-.53*sin(pi*t),y0,5.92-.29*t-4.*t*(1-t)*dip))
        b.pipe(('rope','wood','wire')[j],[hand(i/18) for i in range(19)],(.076,.085,.069)[j])
        for t in (0.,1.):
            p=hand(t)
            b.pipe('tar',[hand(t+(.116 if t==0 else -.116)),p,(-8.098,p.y,6.095),
                          (-7.79,p.y,6.13),(-7.46,p.y,6.01)],.096)
            if not t and j!=1:
                for u in (.14,.17,.183):
                    b.rod('sanded',hand(u),hand(u+.024),.109,6)
    b.finish()


def plating(y,root):
    b=Batch(y,root,'Supply_Plated')
    for i,(s,yp,z,w,h) in enumerate(REPAIRS):
        b.box(('repair','redlead','stain','primer')[i],(s*(SIDE+.012),yp,z),(.041,w,h))
        for k in SIDES:
            b.rod('stain',(s*(SIDE+.036),yp+k*w/2,z-h/2),(s*(SIDE+.036),yp+k*w/2,z+h/2),.018,5)
        rivulet(b,yp-w*.25,z-h*.5,.64,.86,s)
    for s in SIDES:
        for yp in DRAINS:
            cutout(b,(s*8.108,yp,4.47),.84,.24,(s,0,0),'ink','repair',.028)
            rivulet(b,yp,4.38,.91,y.rng.uniform(1.48,3.18),s)
        for yp in DRAFT_STATIONS:
            draft_marks(b,s,yp)
        for yp in (-28.68,-23.8,-17.46,-6.58,1.7,11.13,17.3):
            z=5.84 if yp<9 else 8.81
            b.box('stain',(s*8.11,yp,z/2+.5),(.035,.029,z-1))
        for yp in (-29.85,-9.18,6.3):
            # Plating behind chafing bars
            b.box('stain',(s*8.11,yp,3.09),(.053,1.87,4.39))
            for dy in (-.58,.58):
                b.box('rubber',(s*8.192,yp+dy,3.13),(.223,.281,4.52))
                for k in range(5):
                    b.box('graphite',(s*8.204,yp+dy,1.26+.92*k),(.25,.298,.087))
            rivulet(b,yp-.62,1.34,.4,.64,s)
    for s,yp in SCOURS:
        for j in range(48):
            x=s*(8.118+.00063*j)
            d=y.rng.uniform(-2.73,2.73)
            z=y.rng.uniform(.27,.91)
            w=y.rng.uniform(.084,1.87)*(1.-abs(d)*.16)
            h=y.rng.uniform(.02,.196)
            m=y.rng.choice(('anti','rust','stain','salt','boot','repair'))
            b.quad(m,(x,yp+d-w*.61,z-h*.4),(x,yp+d+w*.46,z-h*.18),
                   (x,yp+d+w*.61,z+h*.7),(x,yp+d-w*.31,z+h*.4))
    b.finish()


def supply_hull(y,root):
    b=Batch(y,root,'Supply_Bilge')
    b.loft(['anti','anti','anti','boot','salt','oxide','oxide'],[
        ship_ring(-base.SHIP_DRAFT,scale=.61,shorten=3.2),ship_ring(-4.4,scale=.91,shorten=1.5),
        ship_ring(-2,scale=.985,shorten=.9),ship_ring(-.26),ship_ring(.65),ship_ring(.82),
        ship_ring(1.01),ship_ring(DECK)],True,top='deck')
    b.finish()
    b=Batch(y,root,'Supply_Forecastle')
    b.loft(['oxide','oxide','grey','ivory'],[
        ship_ring(DECK-.001,HOUSE),ship_ring(6.12,HOUSE),ship_ring(8.82,HOUSE,sheer=.47),
        ship_ring(9.02,HOUSE,sheer=.48),ship_ring(12.54,HOUSE,sheer=1.49)],True,top='slate')
    for s in SIDES:
        b.box('oxide',(s*(SIDE+WORK_BEAM*.5)*.5,(HOUSE-39.65)*.5,5.09),(SIDE-WORK_BEAM*.5,HOUSE+39.65,1.67))
        b.box('grey',(s*7.68,(HOUSE-39.65)*.5,5.95),(.86,HOUSE+39.65,.092))
    b.finish()
    plating(y,root)
    hull_history(y,root)
    port_wear(y,root)
    side_fenders(y,root)
    bow_fittings(y,root)
    stem_detail(y,root)
    bridge_wings(y,root)
    supply_afterhouse(y,root)
    launch(y,root)


def louvres(b,p,w,h,rot=0,num=6):
    """Weatherproof vents. Rot=0 faces stern."""
    x,yp,z=p
    n=Vector((sin(rot),-cos(rot),0))
    b.box('steel',p,(w+.13,.154,h+.12),(0,0,rot))
    b.box('soot',Vector(p)+n*.092,(w,.08,h),(0,0,rot))
    for j in range(num):
        a=Vector(p)+n*.18+Vector((0,0,((j+.28)/num-.5)*h))
        b.box('slate',a,(w,.113,h/num*.41),(-.48,0,rot))


def watertight_door(b,p,w,h,rot=0,m='ivory'):
    x,yp,z=p
    d=Vector((sin(rot),-cos(rot),0))
    t=Vector((cos(rot),sin(rot),0))
    mid=Vector(p)+Vector((0,0,h*.5))
    b.box('ink',mid,(w+.154,.13,h+.123),(0,0,rot))
    b.box(m,mid+d*.065,(w,.114,h),(0,0,rot))
    c=mid+d*.136+Vector((0,0,h*.211))
    b.rod('steel',c-.03*d,c+.066*d,w*.248,16)
    b.rod('glass',c+.064*d,c+.071*d,w*.193,16)
    for i in (0,1,2):
        u=mid+d*.138+Vector((0,0,(i-1)*h*.37))
        b.box('steel',u-t*w*.46,(.133,.109,.157),(0,0,rot))
        b.box('grey',u+t*w*.423,(.234,.103,.095),(0,0,rot))
    b.rod('steel',mid+d*.19+t*w*.19,mid+d*.19+t*w*.43,.044)
    b.box('ink',Vector(p)+d*.074,(w+.16,.24,.096),(0,0,rot))


def stairs(b,p,q,w,m='steel',hand='grey'):
    a,c=Vector(p),Vector(q)
    vec=c-a
    d=Vector((vec.x,vec.y,0)).normalized()
    u=Vector((d.y,-d.x,0))
    z=Vector((0,0,1))
    rot=-atan2(d.x,d.y)
    count=ceil(vec.z/.245)
    for j in range(count):
        b.box(m,a.lerp(c,(j+.7)/count),(w,.276,.073),(0,0,rot))
    for s in SIDES:
        v=u*s*w*.485
        b.rod(m,a+v-z*.11,c+v-z*.11,.088,6)
        for t in (.02,.54,.99):
            o=a.lerp(c,t)+v
            b.rod(hand,o-z*.06,o+z*.99,.042,6)
        for h in (1.,.52):
            b.rod(hand,a+v+z*h,c+v+z*h,.047 if h>.65 else .03,7)


def capsule(b,x,yp,z,rot=0,scale=1):
    """Banded life raft in a cradle."""
    p=Vector((x,yp,z))
    d=Vector((cos(rot),sin(rot),0))
    w=Vector((-sin(rot),cos(rot),0))
    def pt(s):
        return p+s*scale*d
    r=.49*scale
    b.rod('ivory',pt(-.84),pt(.84),r,14)
    for s in SIDES:
        b.rod('grey',pt(s*.84),pt(s*1.01),r,14,r*.67)
        b.rod('steel',pt(s*.54),pt(s*.64),r+.027,14)
        b.box('steel',pt(s*.59)+Vector((0,0,-.467*scale)),(.15,.92*scale,.26*scale),(0,0,rot))
        for side in SIDES:
            a=pt(s*.59)+w*side*scale*.47
            b.rod('steel',a-Vector((0,0,.61*scale)),a+Vector((0,0,.036*scale)),.051)
    b.rod('buoy',pt(-.18),pt(.18),r+.012,14)


def launch(y,root):
    """Compact enclosed waterjet rescue boat stowed over the port shoulder.
    Twin fall wires land on lifting strops just inboard of the bulwark."""
    b=Batch(y,root,'Supply_PortRescue')
    x,yp,z=-6.23,10.39,13.27
    def line(w,l,h,camber):
        ring=[]
        for i in range(30):
            a=tau*i/30
            u,v=cos(a),sin(a)
            ring.append((x+w*u*(1-.17*v),yp+l*v,z+h+camber*v**3))
        return ring
    b.loft(['rubber','buoy','ink','buoy','buoy'],
        [line(.53,1.71,-.47,.1),line(.82,2.09,-.29,.17),line(1.013,2.42,.15,.17),
         line(1.013,2.42,.26,.17),line(.93,2.33,.49,.13),line(.71,1.93,.64,.14)],True)
    b.loft(['buoy','glass','buoy'],
        [octagon(x,yp+.28,z+k,w,l,.24) for k,w,l in ((.49,1.53,2.1),(.92,1.47,1.94),
          (1.43,1.29,1.46),(1.58,1.14,1.24))])
    for s in SIDES:
        b.box('buoy',(x+s*.699,yp+.25,z+1.16),(.098,.141,.68))
        yy=yp+s*1.29
        b.box('steel',(x+.18,yy,z-.57),(2.13,.34,.31))
        b.box('ivory',(x+.17,yy,12.44),(2.24,.25,.46))
        b.rod('grey',(x+1.42,yy,z-.86),(x+1.36,yy,z+1.34),.17)
        b.rod('ivory',(x+1.36,yy,z+1.34),(x-.076,yy,z+2.14),.17)
        b.rod('graphite',(x-.076,yy,z+1.94),(x-.076,yy,z+2.18),.171)
        b.rod('ink',(x-.076,yy,z+2.11),(x-.076,yy,z+1.29),.033,6)
        for k in SIDES:
            b.rod('steel',(x-.076,yy,z+1.31),(x+k*.8,yy,z+.21),.037,6)
    b.finish()


def bridge_wings(y,root):
    b=Batch(y,root,'Supply_Wings')
    for s in SIDES:
        x=s*8.71
        railing(b,[(7.14*s,14.2,13.73),(x,14.2,13.73),(x,23.51,13.73),(7.12*s,23.51,13.73)],
                'ivory',1.04,1.49)
        for yp in (14.47,16.03,18.91,21.42,23.14):
            b.rod('grey',(s*7.94,yp,12.15),(x,yp,13.32),.113,6)
        b.box('graphite',(x,21.64,14.61),(.46,1.08,.58))
        b.box('grey',(x,21.64,14.93),(.53,1.22,.12))
        b.pipe('grey',[(s*7.2,14.62,13.2),(s*8.66,14.62,13.2),(s*8.66,23.24,13.2)],.09)
        b.rod('steel',(s*7.91,17.51,13.3),(s*9.,17.51,13.3),.065)
        # Blanked and open scuttles, eyebrows, drainage holes below the frames
        for k,yp in enumerate((11.1,13.52,17.18,18.49,20.5,22.4,24.7,28.67,31.35)):
            x=ship_side(yp)
            slope=(ship_side(yp-.1)-ship_side(yp+.1))*5
            d=Vector((s,slope,0)).normalized()
            t=Vector((-d.y,d.x,0))
            p=Vector((s*x,yp,10.99))
            cutout(b,p,.86,1.06,d,'glass' if k not in (2,7) else 'tile','grey',.052)
            a=p+d*.097+Vector((0,0,.625))
            b.rod('ivory',a-t*.592,a+t*.592,.075)
            if k in (1,3,6):
                a=p+d*.07+Vector((0,0,.18))
                b.rod('grey',a-t*.442,a+t*.442,.043,6)
            if k in (1,3,4):
                rivulet(b,yp+.43,10.5,.16,1.23,s,x)
        for yy in (10.3,21.,27.15):
            xp=ship_side(yy)
            d=Vector((s,(ship_side(yy-.1)-ship_side(yy+.1))*5,0)).normalized()
            cutout(b,(s*xp,yy,9.74),1.21,.24,d,'ink','grey',.027)
        # Exhaust grilles in the short return of the bridge
        louvres(b,(s*4.47,11.84,13.56),1.67,.84)
    b.finish()


def supply_afterhouse(y,root):
    b=Batch(y,root,'Supply_Afterhouse')
    # Three tiers of access to the cargo deck
    railing(b,[(-7.98,14,12.53),(-7.98,9.38,12.53),(-3.82,9.38,12.53)],'grey')
    railing(b,[(-2.73,9.38,12.54),(7.98,9.38,12.54),(7.98,14,12.54)],'grey')
    b.box('grey',(0,8.79,8.98),(15.96,1.17,.26))
    b.box('graphite',(0,8.67,9.103),(15.32,.85,.065))
    railing(b,[(-7.87,9.23,9.08),(-7.87,8.25,9.08),(-3.89,8.25,9.08)])
    railing(b,[(-2.74,8.25,9.08),(7.89,8.25,9.08),(7.89,9.23,9.08)])
    stairs(b,(-3.26,6.11,9.10),(-3.26,9.34,12.56),.86,'steel')
    b.box('steel',(-3.26,7.27,9.),(1.18,2.49,.216))
    stairs(b,(-4.71,8.09,4.26),(-.18,8.09,9.12),.84,'slate')
    for x in (-7.72,-4.29,-1.32,1.75,4.2,7.59):
        b.rod('repair',(x,9.37,7.91),(x,8.31,8.97),.109)
    for x in (-4.9,2.06):
        watertight_door(b,(x,HOUSE,9.223),.96,2.035)
    watertight_door(b,(.53,11.84,12.59),.95,1.76)
    louvres(b,(4.78,HOUSE,10.94),1.92,1.37)
    louvres(b,(-1.85,HOUSE,11.14),1.37,.94)
    lifering(b,(-5.72,8.19,9.83),.42)
    lifering(b,(7.37,8.19,9.68),.37)
    for x in (3.79,6.06):
        capsule(b,x,10.43,13.14)
    # Stack trunks split to clear the central sightline aft
    for s in SIDES:
        x=s*4.55
        z=17.81 if s<0 else 17.54
        yp=13.41
        b.loft(['ivory','graphite','ink'],[octagon(x,yp+.5,13.87,2.14,1.72,.36),
                octagon(x,yp+.17,16.26,1.73,1.56,.34),
                octagon(x,yp,17.38,1.56,1.31,.29),octagon(x,yp,z,1.53,1.29,.27)])
        for j in range(2):
            a,bp=(x+(j-.5)*.77,yp,z-.16),(x+(j-.5)*.77,yp-.64,z+.91+.23*j)
            b.rod('graphite',a,bp,.285,12)
            b.rod('soot',bp,Vector(bp)+Vector((0,-.16,.19)),.314,12)
    ladder(b,(6.44,9.05,5.31),7.24)
    # Bundled cargo transfer risers and protective unistrut
    for j in range(4):
        x=4.95-j*.374
        z=6.06+j*.33
        b.pipe('steel' if j!=1 else 'ochre',[(x,8.66,4.21),(x,8.66,z-.26),(x-.17,8.66,z),
               (x-.38,8.66,z+.11),(-2.51,8.66,z+.11),(-2.81,9.03,z+.16),(-2.81,9.41,z+.16)],.134)
        for u in (.41,2.32):
            b.rod('grey',(u,8.66,z+.11),(u+.16,8.66,z+.11),.194)
    b.finish()



def pilothouse(y,root,tug=False):
    b=Batch(y,root,'Tug_Deckhouse' if tug else 'Supply_Bridge')
    if tug:
        cy,z,w,l,c,h=1.12,7.22,8.28,7.33,1.84,1.93
        b.loft('grey',[octagon(0,.54,k,8.67,9.93,1.32) for k in (2.13,5.29)])
        b.loft('ivory',[octagon(0,cy,k,7.52,6.61,1.43) for k in (5.16,z)])
        b.loft('ivory',[octagon(0,.54,k,8.99,10.29,1.48) for k in (5.19,5.44)],top='deck')
    else:
        cy,z,w,l,c,h=18.86,14.43,15.6,11.34,2.53,2.15
        b.loft('ivory',[octagon(0,cy,k,14.4,14,1.17) for k in (12.47,z)])
        for s in SIDES:
            b.box('ivory',(s*7.33,cy,13.47),(2.83,9.51,.51))
            b.box('ivory',(s*8.67,cy,13.97),(.12,9.4,.66))
    b.loft('ivory',[octagon(0,cy,z+h+t,w+1.41,l+1.34,c+.45) for t in (0,.28)],top='grey')
    b.loft('grey',[octagon(0,cy,z+h+t,w*.57,l*.53,c*.47) for t in (.27,1.26)])
    b.finish(.043)
    b=Batch(y,root,'Tug_Window_band' if tug else 'Supply_Window_band')
    lower=octagon(0,cy,z,w,l,c)
    upper=octagon(0,cy,z+h,w+.98,l+.92,c+.26)
    b.loft('ink',[lower,upper])
    skirt=octagon(0,cy,z-.27,w-.08,l-.08,c)
    b.loft('grey',[skirt,octagon(0,cy,z+.03,w+.12,l+.12,c)])
    b.pipe('steel',skirt+[skirt[0]],.059)
    lip=octagon(0,cy,z+h-.04,w+1.12,l+1.22,c+.34)
    b.pipe('graphite',lip+[lip[0]],.084)
    for j in range(8):
        a,b0,d,e=(Vector(r[i%8]) for r,i in ((lower,j),(lower,j+1),(upper,j),(upper,j+1)))
        n=max(1,round((b0-a).length/(1.05 if tug else 1.41)))
        normal=(b0-a).cross(d-a).normalized()*.031
        for i in range(n):
            f,g=(i+.063)/n,(i+.937)/n
            A,B,D,E=a.lerp(b0,f),a.lerp(b0,g),d.lerp(e,f),d.lerp(e,g)
            mat=('glass','tile','glass','shaded','glass')[(i*3+j)%5]
            b.quad(mat,A.lerp(D,.068)+normal,B.lerp(E,.068)+normal,B.lerp(E,.96)+normal,A.lerp(D,.96)+normal)
            frame='grey' if (not i%4 or (tug and j in (5,6,7))) else 'steel'
            b.rod(frame,A+normal,D+normal,.071 if tug else .055,6)
            if (i,j) in (TUG_WATCH if tug else SUPPLY_WATCH):
                o=normal*1.48
                # Night curtains stop half way. Mask out frame and desk clutter.
                start=.34+.083*((i+j)%3)
                end=.87-.032*((i*2+j)%3)
                b.quad('lit',A.lerp(D,start)+o,B.lerp(E,start+.026)+o,B.lerp(E,end)+o,A.lerp(D,end)+o)
                b.rod('ink',A.lerp(D,start)+o,B.lerp(E,start+.026)+o,.05,5)
                if (i+j)%2==0:
                    b.rod('steel',A.lerp(B,.686)+2*normal,D.lerp(E,.78)+2*normal,.045,6)
                # Occlusion by fittings instead of bright rectangular cut-outs.
                # Leave the largest dark portions near the chart desk.
                def pane(u,v,depth=1.81):
                    return A.lerp(B,u).lerp(D.lerp(E,u),v)+normal*depth
                if j==6:
                    b.quad('ink',pane(.12,start-.06),pane(.49,start-.06),
                           pane(.44,start+.126),pane(.18,start+.126))
                    b.rod('graphite',pane(.67,start),pane(.62,end),.033,6)
                if j==4 and i==0:
                    b.quad('slate',pane(.81,start),pane(1.,start),pane(1.,end),pane(.73,end))
                if j in (4,5):
                    b.rod('ink',pane(0,end-.058),pane(1.,end-.052),.048,6)
                    b.rod('graphite',pane(.116,.12),pane(.19,.78),.045,6)
                    b.rod('ink',pane(.122,.744),pane(.389,.796),.032,6)

            if tug:
                # Sloping skylight strip above the outward-flared vertical band.
                o=normal*1.21
                b.rod('grey',A.lerp(D,.819)+o,B.lerp(E,.819)+o,.053,6)
                b.quad('tile',A.lerp(D,.849)+o,B.lerp(E,.849)+o,B.lerp(E,.96)+o,A.lerp(D,.96)+o)
                if j>=5:
                    b.rod('grey' if j==6 else 'steel',A+o,B+o,.081,6)
            if j in (2,6) and i%2:
                # Pantograph wipers outside the flat
                b.rod('graphite',A.lerp(B,.17)+2*normal,D.lerp(E,.66)+2*normal,.028,5)
                b.rod('graphite',A.lerp(B,.26)+2*normal,D.lerp(E,.75)+2*normal,.028,5)
        b.rod('ivory',a+normal,d+normal,.082)
    b.finish()
    roof_fittings(y,root,tug)



def hanging(b,m,a,c,dip,radius,side=.0,n=14):
    pts=[]
    for i in range(n+1):
        t=i/n
        p=Vector(a).lerp(Vector(c),t)+Vector((side,0,-dip))*(4*t*(1-t))
        pts.append(p)
    b.pipe(m,pts,radius,5)


def dome(b,p,r,m='ivory'):
    x,yp,z=p
    rings=[]
    for k,sz in ((-.21,.68),(-.16,.98),(.09,1.),(.45,.91),(.73,.71),(.91,.46),(1,.14)):
        rings.append([(x+r*sz*cos(tau*i/18),yp+r*sz*sin(tau*i/18),z+k*r) for i in range(18)])
    b.loft(m,rings,True)
    b.cyl('steel',x,yp,z-.67*r,z-.14*r,.49*r)
    b.cyl('grey',x,yp,z-.19*r,z-.126*r,.992*r,18)


def nav_lamp(b,x,yp,z,body,az,sector):
    # sector in compass degrees, centred on az in boat space. Steady.
    b.cyl('ink',x,yp,z-.148,z+.148,.149,16)
    for t in (-.17,.17):
        b.cyl('steel',x,yp,z+t-.037,z+t+.037,.199,16)
    for j in range(24):
        a0=radians(az+sector*(j/24-.5))
        a1=radians(az+sector*((j+1)/24-.5))
        def pt(a,t):
            return (x+.169*sin(a),yp+.169*cos(a),z+t)
        b.quad(body,pt(a1,-.144),pt(a0,-.144),pt(a0,.144),pt(a1,.144))
    for a in (az-.5*sector,az+.5*sector):
        q=radians(a)
        b.box('ink',(x+.245*sin(q),yp+.245*cos(q),z),(.023,.205,.36),(0,0,-q))


def mast(y,root,tug):
    label='Tug' if tug else 'Supply'
    b=Batch(y,root,label+'_Signal_mast')
    cy,z,h=(1.35,10.36,6.41) if tug else (18.65,17.82,10.54)
    # Long tapered trunk. Carry drives to one side to clear sweep circle.
    b.cyl('ivory' if tug else 'graphite',0,cy,z,z+h,.38 if tug else .51,12,.11)
    b.cyl('steel',0,cy,z-.1,z+.34,.49 if tug else .64,12)
    r=1.43 if tug else 2.41
    for i,f in enumerate((.16,.49,.817)):
        u=z+f*h
        w=r*(1.05,.77,1.03)[i]
        if i==0:
            w=.75
        b.box('steel',(0,cy,u),(2*w,.73,.125))
        for s in SIDES:
            b.rod('graphite',(s*w*.82,cy,u),(0,cy,u-(.71 if tug else 1.17)),.078)
            if i:
                xp=s*w*.92
                height=(.51+1.3*y.rng.random())*(.68 if tug else 1.24)
                b.cyl('steel',xp,cy,u,u+.34,.102,10)
                b.rod('ink',(xp,cy,u+.29),(xp+y.rng.uniform(-.18,.096),cy+.094,u+height),.033,6,.019)
    b.cyl('steel',0,cy,z+h,z+h+1.69,.068,8,.025)
    b.cyl('ivory',0,cy,z+h-.168,z+h+.058,.17,12)
    # Scanner (the moored ship has isolated power and a parked scanner)
    rz=z+h*.16
    span=2.64 if tug else 4.05
    ry=cy+span*.5+.51
    b.box('grey',(0,(ry+cy)*.5,rz),(.55,ry-cy+.57,.18))
    b.rod('steel',(0,cy,rz-1),(0,ry,rz),.114)
    b.cyl('grey',0,ry,rz,rz+.39,.31)
    b.cyl('ink',0,ry,rz+.37,rz+.51,.20)
    drive=Batch(y,root,label+'_Radar_scanner')
    drive.box('ivory',(0,0,0),(span,.29,.254))
    drive.box('steel',(0,-.153,0),(.88,.062,.16))
    drive.box('ink',(span*.5-.072,0,0),(.137,.297,.25))
    spin=drive.finish(.025)
    spin.location=(0,ry,rz+.618)
    spin.rotation_euler.z=.34 if tug else -.64
    if tug: craft.drift(spin,'rotation_euler',2,TUG_SCANNER)
    # Port and starboard shrouds, two runs of individual signal halyards
    for s in SIDES:
        foot=(s*(1.82 if tug else 4.12),cy-.93,z)
        top=(0,cy,z+.806*h)
        hanging(b,'ink',foot,top,.15,.027)
        hanging(b,'steel',(s*1.19,cy-.73,z),(s*r*.813,cy,z+.818*h),.17,.021,-.15)
        b.cyl('graphite',foot[0],foot[1],z-.087,z+.29,.126)
        b.rod('ink',(0,cy,z+h*.54),(s*.63,cy-.59,z+h*.54),.063)
        b.cyl('grey',s*.63,cy-.59,z+h*.54,z+h*.54+.22,.113)
    if tug:
        # Arc screens keep the sidelights and masthead white out of the stern view.
        b.rod('grey',(0,cy,z+h-.38),(0,cy+.49,z+h-.38),.121)
        nav_lamp(b,0,cy+.44,z+h-.24,'nav',0,225)
        b.cyl('steel',0,-13.21,3.45,3.96,.112)
        nav_lamp(b,0,-13.21,4.03,'nav',180,135)
        for s in SIDES:
            b.box('graphite',(s*4.51,1.36,9.48),(.77,.83,.17))
            b.box('graphite',(s*4.13,1.36,9.71),(.082,.8,.56))
            nav_lamp(b,s*4.54,1.35,9.76,SIDE_LIGHTS[int(s>0)],s*56.25,112.5)
    else:
        # Maintenance platform, rigging and a stowed radar reflector
        u=z+h*.49
        b.box('graphite',(0,cy-.49,u),(2.75,1.56,.097))
        railing(b,[(-1.31,cy+.28,u),(-1.31,cy-1.24,u),(1.31,cy-1.24,u),(1.31,cy+.28,u)],'steel',.87,1.38)
        ladder(b,(-.03,cy-.57,z+.04),h*.47)
        b.rod('graphite',(0,cy,z+7.49),(1.44,cy-1.62,z+7.49),.081)
        for dz in (-.33,.33):
            b.cyl('grey',1.44,cy-1.62,z+7.49,z+7.49+dz,.29,10,.037)
    b.finish()


def roof_fittings(y,root,tug):
    b=Batch(y,root,'Tug_MonkeyIsland' if tug else 'Supply_MonkeyIsland')
    cy,z,w,l,c=(1.12,9.43,8.28,7.33,1.84) if tug else (18.86,16.86,15.6,11.34,2.53)
    outline=octagon(0,cy,z-.028,w+.44,l+.34,c+.13)
    railing(b,outline+[outline[0]],'grey',.94,1.54)
    for s in SIDES:
        # paired VHF whips on different feet, one visibly knocked sideways
        x=s*(3.12 if tug else 6.2)
        yp=cy+(1.45 if s>0 else -.98)
        b.cyl('ink',x,yp,z,z+.65,.098)
        b.cyl('ivory',x,yp,z+.14,z+.51,.13)
        b.rod('graphite',(x,yp,z+.55),(x+(-.31 if s<0 else .12),yp+.33,z+(2.54 if tug else 3.42)),.05,6,.018)
        if not tug or s>0:
            r=(.71 if s<0 else .93)*(.53 if tug else 1)
            xx=s*(2.78 if tug else 5.31)
            yy=cy-1.01 if s>0 else cy+1.03
            b.cyl('steel',xx,yy,z,z+.57,.23)
            dome(b,(xx,yy,z+.46+r*.47),r)
        # Dual horns under the rail
        x=s*w*.31
        yp=cy+l*.48
        b.cyl('steel',x,yp,z,z+.44,.069)
        b.rod('grey',(x,yp-.48,z+.48),(x,yp+.21,z+.48),.132,10,.24)
        b.rod('soot',(x,yp+.208,z+.48),(x,yp+.219,z+.48),.183,10)
    for j in range(2 if tug else 4):
        x=(j-.5 if tug else j-1.5)*(1.07 if tug else 1.55)
        yp=cy-l*.265
        b.box('graphite',(x,yp-.02,z+.49),(.84,.14,.66))
        for k in range(5):
            b.box('steel',(x,yp-.126,z+.24+k*.124),(.84,.112,.047))
    # Two closely spaced shielded feeders at the ladder side
    for i in range(2):
        x=w*.238+.14*i
        yp=cy-l*.27
        b.pipe('steel',[(x,yp-.49,z+.04),(x,yp-.49,z+1.04),(x,yp-.36,z+1.14),
                        (x,yp+.56,z+1.14),(0,cy,z+1.14)],.052,7)
    b.finish()



def work_lights(y,root):
    b=Batch(y,root,'Deck_floods')
    for k,(x,yp,z,yaw,pitch) in enumerate(FLOOD_POINTS):
        p=Vector((x,yp,z))
        rotation=(pitch,0,yaw)
        R=Euler(rotation).to_matrix()
        def local(v):
            return p+R@Vector(v)
        base_z=5.89 if yp<0 else 9.19
        b.cyl('steel',x,yp,base_z,z-.19,.073)
        b.cyl('ink',x,yp,base_z-.04,base_z+.26,.149)
        if k<3:
            for h in (base_z+.27,z-.63):
                b.rod('grey',(x,HOUSE,h),(x,yp,h),.091)
        b.box('graphite',p,(.819,.342,.56),rotation)
        b.box('ink',local((0,-.177,0)),(.72,.096,.469),rotation)
        b.box('flood',local((0,-.24,-.011)),(.622,.045,.349),rotation)
        b.box('steel',local((0,-.196,.291)),(.85,.272,.058),rotation)
        for side in SIDES:
            b.rod('grey',local((side*.433,0,0)),(x,yp,z-.39),.052,6)
            b.rod('slate',local((side*.38,0,0)),local((side*.483,0,0)),.092)
        b.box('ink',local((0,-.267,-.011)),(.043,.021,.353),rotation)
        hanging(b,'rubber',local((.026,.148,0)),(x,yp,z-.766),.114,.026,.151,8)
    b.finish()



def cargo_box(y,root,i,x,yp,l,w,h,m,z):
    b=Batch(y,root,'Supply_Store_%02d'%(i+1))
    rng=y.rng
    if i==0: m='reefer'
    u=w/2
    v=l/2
    b.box(m,(0,0,h*.5),(w-.099,l-.11,h-.13))
    for side in SIDES:
        # full-width steel feet and head rails
        for k in (.068,h-.061):
            b.box('steel' if i==8 else 'graphite',(side*(u-.046),0,k),(.114,l,.156))
            b.box('steel',(0,side*(v-.082),k),(w,.16,.14))
        for end in SIDES:
            b.box('graphite',(side*(u-.072),end*(v-.08),h/2),(.147,.178,h))
            for zh in (.092,h-.087):
                b.box('steel',(side*(u-.072),end*(v-.08),zh),(.178,.204,.184))
                b.box('ink',(side*(u+.024),end*(v-.08),zh),(.017,.086,.079))
        # corrugations, worn identification panel and a faded seal
        n=round(l/.307)
        for j in range(1,n):
            d=-v+l*j/n
            b.box(m,(side*(u-.026),d,h*.5),(.061,.13,h-.29))
        b.box('slate',(side*(u+.012),-v+.86,h*.72),(.063,1.26,.61))
        b.box('grey',(side*(u+.05),-v+.82,h*.74),(.031,.8,.135))
        b.box('wood',(side*(u+.05),-v+.51,h*.636),(.016,.2,.134))
        b.box('slate',(side*w*.219,-v+.034,h*.496),(w*.424,.091,h-.263))
        for xx in (.132,.69):
            b.cyl('steel',side*xx,-v-.057,.16,h-.115,.042,7)
            for k in (.39,h-.39):
                b.box('graphite',(side*xx,-v-.069,k),(.114,.111,.145))
        b.box('steel',(side*.47,-v-.136,h*.37),(.58,.068,.079),(0,rng.uniform(-.09,.09),0))
    for k in (-.41,-.26,-.11,.04,.19,.34):
        b.box(m,(0,l*k,h-.044),(w-.12,.096,.092))
    for end in SIDES:
        d=end*l*rng.uniform(.286,.378)
        # Two polyester ratchet straps travel all the way over each cover.
        b.box('tar',(0,d,h+.024),(w+.095,.137,.053))
        for s in SIDES:
            b.box('tar',(s*(u+.035),d,h*.5),(.054,.137,h+.058))
            b.box('wood',(s*(u+.065),d,h*.24),(.09,.178,.269))
            b.box('steel',(s*(u+.122),d,h*.24),(.046,.12,.138))
            b.rod('steel',(s*(u+.031),d,.06),(s*(u+.189),d,-.133),.032,5)
        b.box('wood',(rng.uniform(-.14,.18),d,-.08),(w+.24,.24,.17),(0,0,rng.uniform(-.07,.082)))
    ob=b.finish()
    ob.location=(x,yp,z)
    ob.rotation_euler.z=rng.uniform(-.016,.016)
    if i in (0,2): upper_freight(y,ob,i,w,l,h)


def upper_freight(y,container,index,w,l,h):
    """Light freight rides racks locked into the two port boxes' corner
    castings. Leave long gaps in profile between the uneven little piles."""
    b=Batch(y,container,'Supply_Return_rack_%d'%index)
    rng=random.Random(6618+index)
    z=h+.315
    for s in SIDES:
        x=s*(w*.5-.086)
        for e in SIDES:
            b.box('steel',(x,e*(l*.5-.103),h+.047),(.161,.174,.138))
        b.box('graphite',(x,0,h+.184),(.163,l,.205))
        b.box('slate',(x,0,h+.283),(.189,l,.061))
    b.box('tar',(0,0,h+.234),(w-.25,l-.08,.157))
    selvedge={}

    def tarp(cy,length,height,mat):
        # Two covered skids with an uneven crown under a folded fly.
        # The windward corner pulls taut against the pipe frame.
        sections=[]
        for k in range(12):
            t=k/11
            course=[]
            for j in range(56):
                a=tau*j/56
                ca,sa=cos(a),sin(a)
                q=(abs(ca)**10+abs(sa)**10)**(-.1)
                r=(1.-.056*t-.126*t**13)*q
                fold=.045*sin(13*a+1.37*t+index)+.018*sin(19*a-2.8*t)
                x=ca*(r+fold)
                v=sa*(r*length*.5+fold)
                dz=height*t+.048*cos(5*a+1.3*t)+.066*sa*t
                course.append((x,cy+v,z+.012+dz))
            sections.append(course)
        sections.append([(x*.67,cy+(v-cy)*.7,p+.108+.052*sin(.9*v)) for x,v,p in sections[-1]])
        first=len(b.v)
        b.loft(mat,sections,True)
        b.pipe('tar',sections[1]+[sections[1][0]],.056,6)
        b.pipe('graphite',sections[10]+[sections[10][0]],.029,6)
        # The turned-down corner beyond the last web strap catches the
        # wind. Include the cord at its foot in the same deformation.
        for n in range(first,len(b.v)):
            x0,y0,z0=b.v[n]
            t=smoothstep(((cy-y0)/length-.323)/.163)
            v=t*smoothstep((-x0-.42)/.46)*smoothstep((height+z-z0)/height)
            if v>0:
                b.v[n]=Vector((x0-.285*v,y0+.066*v,z0+.263*v))
                selvedge[n]=(v,(y0-cy)*3.2+2.4*x0+4.9*z0)
        for s in SIDES:
            yp=cy+length*(.27*s+rng.uniform(-.026,.04))
            top=z+height+.177+.046*s
            b.pipe('wire' if s<0 else 'tar',[(x,yp+rng.uniform(-.057,.048),p)
                    for x,p in ((-w*.46,z-.1),(-.977,top-.19),(-.801,top-.034),(-.66,top),
                                (.55,top+.039),(.821,top-.049),(.976,top-.218),(w*.46,z-.1))],.078,7)
            b.box('steel',(-1.096,yp,z+.291),(.117,.207,.314))
        # Bent corners tucked under the tightening bars
        b.box('wood',(0,cy,z+.061),(2.14,length+.12,.156))
    def tote(x,yp,k):
        b.box('tar',(x,yp,z+.078),(.995,1.216,.153))
        b.loft('tote' if k else 'oilskin',[octagon(x,yp,z+v,a,d,.11) for v,a,d in
               ((.13,.85,1.05),(.21,.935,1.115),(1.03,.939,1.12),(1.121,.79,1.02))],True)
        b.cyl('rust' if k else 'ink',x,yp,z+1.104,z+1.209,.17,10)
        for dz in (.35,.72,1.055):
            rail=octagon(x,yp,z+dz,.998,1.198,.071)
            b.pipe('steel',rail+[rail[0]],.025,5)
        for s in SIDES:
            for a in (-.54,-.21,.16,.54):
                b.cyl('steel',x+s*.492,yp+a,z+.124,z+1.106,.022,5)
    if index==2:
        tarp(-1.52,4.93,1.32,'canvas')
        for j in range(3):
            x=(-.52,.52,-.52)[j]
            tote(x,3.46+1.27*(j//2),j)
        for s in SIDES:
            b.pipe('tar',[(-1.11,3.46+s*.42,z),(-1.03,3.46+s*.42,z+1.156),
                          (.98,3.46+s*.42,z+1.156),(1.13,3.46+s*.42,z)],.048,6)
        b.pipe('wood',[(-1.11,4.64,z),(-1.03,4.68,z+1.171),
                       (-.01,4.72,z+1.174),(.47,4.89,z)],.064,6)
    else:
        # Staggered timber for bedding the next shipment. The landing ends
        # have split and been cut back to different lengths.
        tarp(-3.27,3.73,1.02,'oilskin')
        for j in range(6):
            x=-.34+.68*(j%2)
            d=rng.uniform(4.64,5.15)
            b.box(('cedar','wood','wood','oilskin','cedar','wood')[j],
                  (x+rng.uniform(-.058,.06),2.61+rng.uniform(-.23,.24),z+.167+.329*(j//2)),
                  (.626,d,.335),(0,0,rng.uniform(-.031,.026)))
        for yp in (1.11,3.93):
            b.pipe('graphite',[(-1.12,yp,z-.11),(-.702,yp,z+1.),(-.60,yp,z+1.052),
                                (.625,yp,z+1.052),(.769,yp,z+.996),(1.126,yp,z-.11)],.093,6)
    ob=b.finish()
    ob.shape_key_add(name=PREFIX+'Strapped')
    keys=ob.data.shape_keys
    keys.name=ob.name+'_Fly'
    for j in (0,1):
        key=ob.shape_key_add(name=PREFIX+'Flap_%d'%j,from_mix=False)
        key.slider_min=-1.
        for n,(v,phase) in selvedge.items():
            a=phase+j*pi*.5
            key.data[n].co=b.v[n]+Vector((-.158*cos(a),.062*sin(a),.191*cos(a+.45)))*v
        for f in range(-4,226,2):
            t=(f-1)/base.FPS
            phase=t*(10.33+index*1.48)+.61*sin(t*4.63+index)
            key.value=cos(phase+j*pi*.5)*(.76+.22*cos(3.*t-index))
            key.keyframe_insert('value',frame=f)
    linear(keys)


def cargo_skid(y,root,i,x,yp,l,w,h,m,z):
    """Long transport cradle with a horizontal pressure vessel."""
    b=Batch(y,root,'Supply_Cartridge_%02d'%(i+1))
    u=w/2
    v=l/2
    r=min(w*.402,h*.408)
    zc=h*.506
    for s in SIDES:
        b.box('wood',(0,v*s*.63,-.066),(w+.18,.247,.17),(0,0,y.rng.uniform(-.076,.066)))
        for k in (.105,h-.063):
            b.box('graphite',(s*(u-.097),0,k),(.173,l,.16))
        for start in (-v+.086,s*v*.57,v-.086):
            b.box('steel',(s*(u-.097),start,h*.5),(.163,.168,h))
        for j in (-1,1):
            a=(s*(u-.097),v*j*.697,.129)
            c=(s*(u-.097),v*j*.99,h-.061)
            b.rod('graphite',a,c,.081,6)
        # Dish ends, inspection flange and valve spindles
        b.rod('steel',(0,s*(v-.83),zc),(0,s*(v-.39),zc),r,16,r*.72)
        b.rod('graphite',(0,s*(v-.49),zc),(0,s*(v-.29),zc),r*.471,16)
        b.rod('slate',(0,s*(v-.31),zc),(0,s*(v-.216),zc),r*.39,16)
        b.rod('steel',(0,s*(v-.37),zc),(0,s*(v-.13),zc),.112,12)
        for k in (.105,h-.064):
            b.box('graphite',(0,s*(v-.085),k),(w,.136,.178))
        b.rod('tar',(0,s*v*.617,zc),(0,s*v*.651,zc),r+.056,16)
        b.box('tar',(0,s*v*.66,h+.012),(w,.143,.051))
        for side in SIDES:
            b.box('tar',(side*u,s*v*.66,h*.5),(.048,.142,h))
        b.rod('steel',(s*.86,-v+.19,.29),(s*.86,v-.19,.29),.074,8)
    b.rod(m,(0,-v+.828,zc),(0,v-.83,zc),r,20)
    b.cyl('steel',0,-.79,zc+r-.12,zc+r+.16,.4,14)
    b.cyl('ink',0,-.79,zc+r+.094,zc+r+.227,.44,14)
    ob=b.finish()
    ob.location=(x,yp,z)
    ob.rotation_euler.z=y.rng.uniform(-.014,.014)


def pipes(y,root):
    b=Batch(y,root,'Supply_FourSlings')
    for idx,(x,yp,l) in enumerate(BUNDLES):
        for s in SIDES:
            b.box('wood',(x,yp+s*l*.39,DECK+.119),(2.66,.32,.25),(0,0,y.rng.uniform(-.09,.09)))
            z0=DECK+.21
            # Weathered band wraps the hexagonal outside rather than spanning the gaps.
            path=[(x+u,yp+s*l*.32,z0+h) for u,h in ((-1.297,0),(-1.23,.49),
                    (-.653,1.54),(-.491,1.728),(.48,1.728),(.66,1.53),(1.24,.49),(1.298,0))]
            b.pipe('steel',path,.087,6)
            for k in SIDES:
                b.box('tar',(x+k*1.24,yp+s*l*.32,z0+.241),(.214,.26,.178))
        for row in range(3):
            for j in range(4-row):
                u=x+.62*(j-1.5+row*.5)
                z=DECK+.55+.536*row
                a=yp-l/2+y.rng.uniform(-.18,.2)
                b.rod('graphite',(u,a,z),(u,a+l,z),.304,14)
                b.rod('soot',(u,a-.016,z),(u,a,z),.26,14)
                if (row+j+idx)%4==0:
                    b.rod('rust' if row else 'steel',(u,a,z),(u,a+.14,z),.316,14)
    b.finish()


def freight(y,root):
    for i,(x,yp,l,w,h,m) in enumerate(LOADS):
        z=DECK+(.153 if i<8 else 2.931)
        make=cargo_skid if i in SKID_LOADS else cargo_box
        make(y,root,i,x,yp,l,w,h,m,z)
    pipes(y,root)


def supply_quarter(y,root):
    b=Batch(y,root,'Supply_Quarter')
    # Offloading lip, double bitts, ladder and weather deck drainage
    b.box('graphite',(0,AFT+.275,DECK+.029),(13.438,.574,.12))
    b.rod('steel',(-3.51,AFT+.046,DECK+.071),(3.51,AFT+.046,DECK+.071),.134,14)
    sign(y,root,'Stern_name','NIGHT TIDE',(.24,AFT-.016,2.852),.706,0,'grey',.945)
    sign(y,root,'Registry','WEST  PIER',(.24,AFT-.016,1.937),.376,0,'rope',1.)
    for s in SIDES:
        x=s*6.01
        b.box('oxide',(x,AFT+.35,4.96),(2.4,.64,1.45))
        cutout(b,(x,AFT+.016,5.05),1.4,.49,(0,-1,0),'ink','repair',.093)
        twin_bitt(b,x,-38.38,DECK)
        capstan(b,s*4.36,-37.68,DECK,.39)
        b.box('grey',(x,AFT+.281,5.698),(2.5,.76,.083))
        railing(b,[(s*5.07,-39.64,5.72),(s*7.19,-39.64,5.72),(s*7.62,-39.11,5.98)],'grey',.96,1.27)
        b.rod('steel',(s*4.58,AFT,4.226),(s*4.58,AFT,1.132),.106,8)
        b.box('repair',(s*6.2,AFT-.021,2.46),(.84,.064,3.21))
        b.box('rubber',(s*6.2,AFT-.097,2.36),(.48,.194,3.43))
        cutout(b,(s*4.73,AFT-.036,3.24),1.22,.342,(0,-1,0),'ink','rust',.051)
        for d in range(6):
            b.box('rust',(s*(4.73+y.rng.uniform(-.43,.4)),AFT-.043,2.798),(.078,.046,y.rng.uniform(.64,1.35)))
    ladder(b,(-3.57,-40.149,.53),3.64)
    lifering(b,(5.66,AFT-.063,5.851),.39)
    # Banded, slack spare hawser laid round the stern bitts
    for j in range(3):
        path=[(-6.01+.81*cos(tau*k/24),-38.38+.362*sin(tau*k/24),DECK+.329+.146*j+.043*sin(k*.8)) for k in range(25)]
        b.pipe('rope',path,.073,6)
    hanging(b,'rope',(-5.318,-38.414,5.006),(-4.32,-37.21,4.94),.177,.077)
    b.finish()


def bulwarks(y,root):
    b=Batch(y,root,'Supply_LoadGates')
    # Starboard lane protects the line handlers, opposite side is scuffed
    # against support craft and much saltier. Short gates break the pitch.
    for s in SIDES:
        for yp in (-38.35,-36.35,-28.6,-14.9,-2.3,1.5,8.1):
            cutout(b,(s*8.108,yp,5.038),1.41,.65,(s,0,0),'ink','repair',.063)
            if yp in (-28.6,-14.9,8.1):
                # Below the fairlead is a roller with a polished crown
                b.rod('steel',(s*8.161,yp-.724,4.799),(s*8.161,yp+.724,4.799),.071,8)
        for yp in (-26.43,-6.72,6.21):
            b.box('stain',(s*8.105,yp,5.06),(.059,1.48,1.46))
            b.box('repair',(s*8.146,yp,5.08),(.059,1.29,1.326))
            for k in SIDES:
                b.box('steel',(s*8.17,yp-.584,5.08+k*.36),(.091,.155,.224))
            b.box('graphite',(s*8.188,yp+.414,5.09),(.099,.205,.113))
        for j in range(35):
            yp=HOUSE-.47-1.39*j
            if j in (4,12,13,14,26,27,33,34):
                continue
            b.box('grey' if j not in (16,28) else 'steel',(s*7.37,yp,6.36),(.118,.104,.89))
            if j%5==0:
                b.rod('steel',(s*7.361,yp-.7,5.984),(s*7.367,yp,6.8),.058,6)
        for start,end in ((-39.46,-36.45),(-35.61,-28.276),(-26.69,-11.51),(-8.92,2.11),(3.59,9.23)):
            b.box('grey',(s*7.37,(start+end)/2,6.79),(.184,end-start,.134))
            b.rod('steel',(s*7.37,start,6.39),(s*7.37,end,6.39),.036,6)
            for t in (start,end):
                b.box('grey',(s*7.37,t,6.36),(.142,.139,.896))
                b.box('graphite',(s*7.37,t,6.03),(.186,.209,.189))
        for a,c in ((-36.45,-35.61),(-28.276,-26.69),(-11.51,-8.92),(2.11,3.59)):
            hanging(b,'steel',(s*7.37,a,6.761),(s*7.37,c,6.761),(c-a)*.195,.041)
        for yp in (-31.34,-4.57,5.91):
            lifering(b,(s*7.48,yp,6.446),.371,s*pi/2)
        # Fire main with separate couplers and a standpipe between gates
        b.pipe('repair',[(s*7.94,-39.15,5.99),(s*7.94,-38.78,6.17),(s*7.94,7.79,6.17),
                         (s*7.94,8.11,6.42),(s*7.94,8.11,7.66)],.093)
        for yp in (-37.17,-33.81,-31.11,-24.82,-18.85,-15.39,-12.08,-7.94,-4.18,-1.2,3.41,6.1):
            b.rod('steel',(s*7.94,yp-.072,6.17),(s*7.94,yp+.072,6.17),.142,8)
            b.box('repair',(s*7.94,yp,6.046),(.106,.119,.262))
        for yp in (-33.71,-18.83,-.41):
            b.cyl('stain',s*7.93,yp,6.174,6.64,.146)
            b.cyl('buoy',s*7.93,yp,6.58,6.78,.168)
            b.rod('grey',(s*7.93,yp,6.64),(s*7.6,yp,6.74),.113,8)
    b.finish()



def tug_ring(z,scale=1.):
    pts=[]
    for i in range(64):
        a=i*tau/64
        x,y=cos(a),sin(a)
        pts.append((TUG_B*.5*scale*x/(abs(x)**3.25+abs(y)**3.25)**(1/3.25),
                    TUG_L*.5*scale*y/(abs(x)**3.25+abs(y)**3.25)**(1/3.25),z+max(0,y)**3*max(0,z)*.123))
    return pts


def tug_hull(y,root):
    b=Batch(y,root,'Tug_Hull')
    b.loft(['anti','boot','tug','tug'],[tug_ring(-base.TUG_DRAFT,.57),tug_ring(-.31,.96),
           tug_ring(.46,.98),tug_ring(1.32,.992),tug_ring(2.42)],True,top='deck')
    b.loft(['tug','tug','ivory','tug'],[tug_ring(2.4),tug_ring(3.57,.981),tug_ring(3.57,.946),tug_ring(2.4,.966)],True,False)
    b.finish()
    collar(y,root)
    tyre_fenders(y,root)


def tug_half_beam(yp):
    return TUG_B*.5*(max(0.,1-abs(yp/(TUG_L*.5))**3.25))**(1/3.25)


def tug_normal(yp,s):
    return Vector((s,(tug_half_beam(yp-.01)-tug_half_beam(yp+.01))*50,0)).normalized()


def collar(y,root):
    b=Batch(y,root,'Tug_Collar')
    for level,r in ((1.31,.156),(2.49,.389)):
        line=tug_ring(level,.992)
        ring=line+[line[0]]
        # Sweep ends are tucked under a joining band outboard
        b.pipe('rubber',ring,r,14)
        for j in range(0,64,2 if level>2 else 4):
            p=Vector(line[j])
            d=(Vector(line[(j+1)%64])-Vector(line[(j-1)%64])).normalized()
            # rubber segments alternate between faded and dark.
            if j in (4,18,46,54) and level>2:
                b.rod('tar',p-d*.49,p+d*.393,r+.011,14)
            if j%8==0 or level>2:
                l=.116 if j in (4,10,30,46) else .067
                mat='graphite' if level<2 else ('ochre' if j%6 else 'steel')
                b.rod(mat,p-l*d,p+l*d,r+.023,14)
            if level>2 and j%4==0:
                v=Vector((d.y,-d.x,0)).normalized()
                # Collar lashing and thin, irregular flat rub through the skin
                b.rod('steel',p+v*.24+Vector((0,0,.282)),p-v*.167+Vector((0,0,.89)),.042,5)
                for i in range(3):
                    a=p+d*y.rng.uniform(-.47,-.149)+v*.395+Vector((0,0,y.rng.uniform(-.08,.08)))
                    b.rod('tar',a,a+d*y.rng.uniform(.14,.46),.016,5)
    crown=tug_ring(3.574,.981)
    b.pipe('steel',crown+[crown[0]],.068)
    for s in SIDES:
        for yp in (-10.1,-6.12,-4.84,-1.23,3.92,7.02,10.84):
            n=tug_normal(yp,s)
            v=Vector((s*tug_half_beam(yp),yp,1.801+.129*max(0,yp/8)))
            b.rod('graphite',v-.078*n,v+.021*n,.206)
            b.rod('soot',v+.019*n,v+.035*n,.147,12)
        # scupper slots behind the collar and old rectangular paint repairs
        for yp in (-10.23,-9.25,-7.9,-3.46,.42,5.84,6.77,7.71):
            n=tug_normal(yp,s)
            v=Vector((s*tug_half_beam(yp),yp,3.17+.323*max(0,yp/10)**3))
            cutout(b,v-n*.115,.697,.206,n,'ink','tug',.029)
    b.finish()


def chain(b,a,c,r=.017):
    a,c=Vector(a),Vector(c)
    d=(c-a).normalized()
    length=(c-a).length
    perp=Vector((d.z,0,-d.x)).normalized()
    perp2=d.cross(perp).normalized()
    n=max(3,int(length/.104))
    for i in range(n):
        p=a.lerp(c,(i+.5)/n)
        u=perp if i%2 else perp2
        pts=[p+cos(tau*j/8)*d*(length/n*.735)+sin(tau*j/8)*u*.047 for j in range(9)]
        b.pipe('steel' if i%4 else 'boot',pts,r,5)


def tyre_fenders(y,root):
    b=Batch(y,root,'Tug_Tyres')
    rng=random.Random(SEED+20)
    for i,(s,yp) in enumerate(TYRES):
        normal=tug_normal(yp,s)
        up=Vector((0,0,1))
        t=up.cross(normal).normalized()
        x=s*tug_half_beam(yp)
        point=Vector((x,yp,rng.uniform(1.16,1.45)))+normal*.424
        scale=rng.uniform(.93,1.09)
        lean=rng.uniform(-.26,.06)
        # Broad near-flat tread, a short return and an inner shadow
        profile=((- .15,.34),(-.19,.41),(-.177,.533),(-.136,.611),(-.109,.633),
                 (.107,.633),(.154,.618),(.177,.548),(.19,.397),(.159,.335),(-.15,.34))
        outward=(normal+lean*up).normalized()
        vertical=outward.cross(t)
        def tyre(a,r,h):
            return point+scale*((t*sin(a)+vertical*cos(a))*r+h*outward)
        b.loft(['rubber']*9+['soot'],[
            [tyre(j*tau/24,r,h) for j in range(24)] for h,r in profile],True,False)
        ring=[tyre(j*tau/24,.406,.19) for j in range(25)]
        b.pipe('tar',ring,.016,5)
        # Anchor eyes through coaming, each chain hung at its own angle.
        offset=rng.uniform(-.41,.34)
        hanger=Vector((x,yp,3.31))+t*offset-.116*normal
        b.rod('graphite',hanger-.07*normal,hanger+.096*normal,.139,12)
        b.rod('ink',hanger+.088*normal,hanger+.106*normal,.076)
        eye=tyre(offset*.424,.627,.104)
        b.rod('steel',eye-normal*.106,eye+normal*.072,.098)
        p=Vector((x,yp,2.54))+normal*.436+t*(offset*.79)
        chain(b,eye,p,.019)
        chain(b,p,hanger+.066*normal,.018)
        if i in (1,4,6):
            for j in range(4):
                a=.982+j*.11
                b.rod('salt',tyre(a,.427,.19),tyre(a+.037,.51,.186),.012,4)
    # Slack hose caught across two old tyres
    a=Vector((-tug_half_beam(-3.),-3.,3.42))
    c=Vector((-tug_half_beam(-6.52),-6.52,3.44))
    hanging(b,'tar',a,c,1.97,.043,-.864,22)
    b.finish()



def capstan(b,x,yp,z,r=.32,h=.86):
    b.cyl('graphite',x,yp,z-.04,z+.11,r*1.59,12)
    b.cyl('steel',x,yp,z+.09,z+h,r,14)
    b.cyl('graphite',x,yp,z+.14,z+.22,r*1.35,14)
    b.cyl('ink',x,yp,z+.39,z+h-.03,r*.97,14)
    b.cyl('grey',x,yp,z+h-.08,z+h+.04,r*1.38,14)
    b.cyl('steel',x,yp,z+h+.025,z+h+.12,r*.83,14)


def twin_bitt(b,x,yp,z,rot=0):
    p=Vector((x,yp,z))
    b.box('graphite',p+Vector((0,0,.066)),(1.53,.61,.156),(0,0,rot))
    for s in SIDES:
        xx,yy=x+.45*s*cos(rot),yp+.45*s*sin(rot)
        b.cyl('ink',xx,yy,z+.126,z+.87,.218)
        b.cyl('steel',xx,yy,z+.81,z+.91,.284)
        b.cyl('graphite',xx,yy,z+.9,z+.94,.218)
        b.cyl('steel',xx,yy,z+.137,z+.241,.27)


def tug_exhausts(y,root):
    b=Batch(y,root,'Tug_Twin_stacks')
    for s in SIDES:
        x=s*2.87
        # Flat-sided funnels grow above the engine-room vents, darkened at the top.
        b.loft(['ochre','ochre','ink','graphite'],
               [octagon(x,yp,z,w,l,.197) for yp,z,w,l in
                ((-3.17,5.23,1.61,1.91),(-3.24,6.86,1.59,1.85),
                 (-3.36,7.58,1.45,1.74),(-3.48,8.52,1.47,1.65),(-3.53,8.66,1.62,1.81))])
        louvres(b,(x,-4.195,6.48),.96,1.028)
        louvres(b,(x+s*.764,-3.13,6.51),1.04,1.21,s*pi*.5)
        b.box('ochre',(x,-4.24,7.23),(1.28,.19,.179))
        # Rolled open exhaust, internal relining is sooty; cap follows the
        # tangent of the pipe. Height differs after a starboard refit.
        p=Vector((x,-3.48,8.41))
        d=Vector((s*.029,-.469,1)).normalized()
        u=d.cross(Vector((0,1,0))).normalized()
        v=d.cross(u)
        l=2.06+.17*s
        profile=((0,.46),(.68,.46),(.69,.51),(.77,.51),(.79,.45),(l-.093,.46),
                 (l-.09,.485),(l,.485),(l,.381),(l-.046,.376),(.84,.372))
        b.loft(['steel','grey','steel','ink','graphite','steel','ink','boot','soot','soot'],
               [[p+d*r+(cos(tau*j/16)*u+sin(tau*j/16)*v)*rad for j in range(16)] for r,rad in profile],True,top='soot')
        b.pipe('steel',[(x+s*.546,-4.,5.31),(x+s*.546,-4.,8.68),(x+s*.546,-4.41,9.49)],.083)
        b.rod('graphite',(x+s*.546,-4.39,9.46),(x+s*.546,-4.57,9.81),.137)
    b.finish()


def tug_stern(y,root):
    b=Batch(y,root,'Tug_Afterdeck')
    # A tall open bitts unit and two low staggered capstans leave the stern
    # free to pass a line from the chock to the towing hook.
    twin_bitt(b,3.83,-9.96,2.44,.476)
    capstan(b,-3.91,-9.16,2.45,.41,1.06)
    capstan(b,-2.68,-8.24,2.44,.24,.72)
    b.box('graphite',(0,-6.297,2.53),(2.72,1.36,.27))
    for s in SIDES:
        b.box('steel',(s*.94,-6.33,2.97),(.33,.77,.94))
        b.rod('steel',(s*1.29,-6.41,2.58),(s*.94,-6.35,3.24),.162)
    b.rod('ink',(-1.38,-6.38,3.21),(1.38,-6.38,3.21),.194,14)
    b.cyl('ochre',0,-6.22,2.8,3.74,.47,14)
    b.pipe('graphite',[(0,-6.4,3.41),(0,-7.37,3.41),(0,-7.57,3.78),(0,-7.41,4.04)],.17,12)
    # Stern roller, rubbing points and transverse slots
    for s in SIDES:
        x=s*3.07
        yp=-TUG_L*.5*(1-abs(x/(TUG_B*.5))**3.25)**(1/3.25)
        cutout(b,(x,yp+.137,3.13),1.29,.32,(s*.43,-1,0),'soot','tug',.058)
        b.box('tug',(x,yp+.4,3.55),(1.61,.28,.14),(0,0,s*.42))
        for j in range(3):
            xx=s*(1.7+j*.49)
            b.box('ink',(xx,-13.663+.092*j,3.11),(.341,.246,.156),(0,0,.173*s))
    b.rod('graphite',(-1.4,-13.34,3.62),(1.4,-13.34,3.62),.148,12)
    for s in SIDES:
        b.cyl('tug',s*1.36,-13.226,3.24,3.91,.213)
        b.cyl('steel',s*1.36,-13.226,3.79,3.914,.24)
    b.finish()
    b=Batch(y,root,'Tug_Engine_terrace')
    # escape hatch, ladder, hydrants, reels and vents tucked in under the gallery
    watertight_door(b,(-1.21,-4.46,2.663),.91,2.09)
    louvres(b,(.51,-4.46,3.94),1.48,.88)
    b.box('graphite',(1.27,-4.522,3.02),(.962,.24,.539))
    b.rod('buoy',(1.28,-4.492,3.03),(1.28,-4.865,3.03),.217)
    for s in SIDES:
        for yp in (-2.27,.17,1.62,2.98):
            x=s*4.36
            b.rod('steel',(x,yp,4.39),(x+s*.064,yp,4.39),.265,16)
            b.rod('glass',(x+s*.047,yp,4.39),(x+s*.079,yp,4.39),.197,16)
        b.pipe('steel',[(s*4.46,3.59,2.59),(s*4.46,3.59,3.64),
                        (s*4.46,3.41,3.73),(s*4.46,-2.81,3.73),(s*3.09,-4.53,3.73)],.069)
        # lifebuoy rope hangs clear of the treads and doors
        lifering(b,(s*4.57,-1.3 if s<0 else 1.34,3.93),.357,s*pi*.5)
        b.cyl('grey',s*3.66,-4.49,2.41,3.65,.194)
        b.cyl('buoy',s*3.66,-4.49,3.54,3.83,.229)
        b.rod('grey',(s*3.66,-4.49,3.69),(s*3.66,-4.78,3.78),.092)
        b.pipe('ink',[(s*3.66,-4.78,3.78),(s*3.4,-4.86,3.51),
             (s*3.31,-4.86,2.85),(s*3.05,-4.86,2.63),(s*2.91,-4.76,2.61)],.069)
    stairs(b,(2.5,-7.38,2.42),(2.5,-4.23,5.48),.77,'steel','grey')
    railing(b,[(-2.99,-4.53,5.44),(1.89,-4.53,5.44)],'grey',1.01,1.27)
    b.box('tug',(-.14,-4.576,5.947),(2.54,.124,.837))
    sign(y,root,'Tern','TERN',(-.14,-4.644,5.939),.503,0,'ivory',.94)
    for s in SIDES:
        railing(b,[(s*3.2,-4.46,5.39),(s*4.41,-3.23,5.39),(s*4.41,3.81,5.39),(s*3.14,5.54,5.39)],'grey',1,1.2)
        watertight_door(b,(s*3.788,.68,5.46),.779,1.56,s*pi*.5,'grey')
        lifering(b,(s*4.49,2.87,5.97),.344,s*pi*.5)
    railing(b,[(-3.05,5.61,5.42),(1.49,5.61,5.42)],'grey',1.08)
    ladder(b,(2.37,5.85,2.56),2.94,pi)
    # Asymmetric hydraulic box and reel on the aft terrace
    b.box('ivory',(-.81,-2.78,5.74),(1.76,.96,.62))
    b.rod('graphite',(-1.44,-3.01,6.34),(-.23,-3.01,6.34),.326,14)
    for x in (-1.47,-.17):
        b.rod('buoy',(x-.056,-3.01,6.34),(x+.034,-3.01,6.34),.374,14)
    b.cyl('ink',1.18,-2.85,5.44,6.61,.171)
    b.cyl('grey',1.18,-2.85,6.48,6.81,.212)
    for j in range(3):
        x=-2.81+j*.142
        b.pipe('steel',[(x,-4.46,2.41),(x,-4.59,2.81),(x,-4.59,5.13),
                         (x,-4.52,5.21),(x,-3.95,5.336)],.053,7)
    capsule(b,-3.24,4.99,5.91,pi*.14,.74)
    b.finish()


def stern_gear(y,root):
    """The working side of the tug faces the lens almost square on.
    Stripped rubber on the quarters, heaving line and messengers on the rail."""
    b=Batch(y,root,'Tug_Messengers')
    # Lifering with a bagged throw line, and the bights out over the rail.
    lifering(b,(-2.146,-4.721,5.963),.414)
    b.box('ochre',(-2.74,-4.72,5.774),(.29,.234,.556),(0,.18,0))
    for i in range(3):
        x=-2.68-.077*i
        hanging(b,'rope',(x,-4.77,6.43),(x-.13,-4.784,5.87),.261+i*.092,.038,-.12)
    hanging(b,'tar',(-2.99,-4.524,5.401),(1.97,-4.545,5.392),.301,.053,-.087)
    hanging(b,'wire',(1.32,-4.65,6.42),(1.86,-4.6,5.71),.479,.046,.29)
    # The hose reel and battered stand are behind the port after capstan.
    x,yp,z=-3.64,-6.58,3.84
    for s in SIDES:
        b.box('steel',(x+.688*s,yp,3.122),(.131,.27,1.406))
        b.rod('graphite',(x+.688*s,yp-.54,2.46),(x+.688*s,yp,z),.084)
        b.rod('buoy' if s<0 else 'repair',(x+s*.51,yp,z),(x+s*.606,yp,z),.72,16)
        b.rod('steel',(x+s*.54,yp,z),(x+s*.83,yp,z),.154,10)
    b.rod('graphite',(x-.54,yp,z),(x+.54,yp,z),.427,14)
    for j in range(7):
        x0=x-.48+j*.141
        b.pipe('tar' if j<5 else 'rubber',[(x0+.14*k/16,yp+.472*cos(k*tau/16),z+.472*sin(k*tau/16))
                                            for k in range(17)],.079,6)
    b.pipe('rubber',[(x+.39,yp-.48,z),(x+.61,yp-.72,z-.24),(x+.74,yp-.92,3.01),
                      (x+.78,yp-.93,2.61),(x+.91,yp-.83,2.49),(x+1.16,yp-.35,2.48)],.078)
    # Raised rubbing band with pieces of the former cream boot paint still
    # trapped beneath it. Lacquer on the upper edge has worn through in arcs.
    rng=random.Random(SEED+807)
    def corner(a,z,rad):
        r=(abs(cos(a))**3.25+abs(sin(a))**3.25)**(-1/3.25)
        return ((TUG_B*.5*rad)*cos(a)*r,(TUG_L*.5*rad)*sin(a)*r,z)
    for start,length in ((3.66,.24),(4.03,.19),(4.29,.49),(4.8,.196),(5.3,.237)):
        for j in range(14):
            a=start+length*j/14.
            r=a+length*rng.uniform(.54,1.06)/14.
            z0=rng.uniform(.603,.697)
            z1=z0+rng.uniform(.104,.331)
            m=rng.choice(('salt','tug','lichen','sanded','tug','slate'))
            b.quad(m,corner(a,z0,.995),corner(r,z0,.995),corner(r,z1,.995),corner(a,z1-.074,.995))
    for start,length in ((3.72,.24),(4.13,.061),(4.41,.271),(5.04,.132),(5.34,.26)):
        b.pipe('grey' if start<4.42 else 'steel',[corner(start+length*j/10,3.572,.983) for j in range(11)],.081,6)
    for i in range(46):
        a=rng.choice((3.937,4.124,4.904,5.333))+rng.uniform(-.136,.12)
        z=rng.uniform(2.89,3.37)
        d=rng.uniform(.009,.063)
        b.rod(rng.choice(('salt','tar','steel','rust')),corner(a,z,.999),corner(a+d,z+rng.uniform(-.12,.1),.999),
              rng.uniform(.018,.058),5)
    b.finish()


def tug_winch(y,root):
    b=Batch(y,root,'Tug_Hydraulic_winch')
    for s in SIDES:
        b.box('steel',(2.07*s,8.04,3.28),(.49,2.39,1.77))
        b.box('graphite',(2.07*s,8.04,2.57),(.96,3.12,.196))
        for side in SIDES:
            b.rod('steel',(s*2.067,8.04+side*1.41,2.58),(s*2.067,8.04,4.147),.195)
        b.rod('graphite',(1.54*s,8.04,3.91),(1.72*s,8.04,3.91),1.36,24)
        b.rod('steel',(1.71*s,8.04,3.91),(1.773*s,8.04,3.91),1.16,24)
        b.rod('graphite',(2.22*s,8.04,3.91),(2.59*s,8.04,3.91),.63,18)
        b.rod('steel',(2.54*s,8.04,3.91),(2.71*s,8.04,3.91),.524,18)
        capstan(b,3.78*s,8.38,2.61)
        b.cyl('ink',s*1.38,11.26,2.66,4.42,.332)
        b.cyl('steel',s*1.38,11.26,4.29,4.56,.417)
        b.rod('graphite',(s*1.77,11.31,2.79),(s*1.39,11.31,4.26),.224)
    b.rod('steel',(-2.52,8.04,3.91),(2.52,8.04,3.91),.53,20)
    b.rod('tar',(-1.54,8.04,3.91),(1.54,8.04,3.91),1.10,24)
    for j in range(19):
        x=(j-9)*.156
        b.pipe('rope' if j>3 else 'wood',[(x+.155*k/24,8.04+1.087*cos(tau*k/24),3.91+1.087*sin(tau*k/24)) for k in range(25)],.086,6)
    b.rod('graphite',(-1.3,11.26,3.589),(1.3,11.26,3.589),.176,14)
    hanging(b,'rope',(0,8.04,5.032),(0,11.26,3.82),.217,.086)
    b.pipe('rope',[(0,11.26,3.82),(.27,11.7,3.56),(.71,11.78,3.21),
                    (1.41,11.73,3.14),(1.78,11.31,3.07),(1.69,10.93,2.85)],.086)
    b.finish()


def quartermaster_telltale(y,root,tug=True):
    """Salt-bleached vane and a short house pennant on the supply halyard.
    Set downwind in world space even while the tug swings through her turn."""
    label='Tug_Wind_vane' if tug else 'Supply_Pennant'
    if tug:
        attachment=(-1.43*1.03*.92,1.35,10.36+.817*6.41+.138)
    else:
        h=17.82+.817*10.54
        attachment=(-2.42,18.65,h-.918)
        rig=Batch(y,root,'Supply_Fall')
        rig.cyl('rope',-2.42,18.65,h-1.821,h,.053,6)
        rig.rod('grey',(-2.42,18.65,h),(-.21,18.65,h),.089,7)
        rig.rod('steel',(-2.42,18.65,h-.159),(-2.42,18.65,h),.111)
        hanging(rig,'rope',(-2.42,18.65,h-1.821),(-4.12,17.72,17.82),.121,.029,-.054)
        rig.finish()
    b=Batch(y,root,label)
    nx,nz=(24,6) if tug else (34,12)
    for i in range(nx+1):
        u=i/nx
        for k in range(nz+1):
            v=k/nz-.5
            if tug: b.v.append((.02*u,1.92*u,.61*v*(1-u*.67)-.264*u*u+.037*sin(u*6)))
            else:
                d=u*3.13-.57*(1-abs(v)*2)*u**7
                b.v.append((.105*u*sin(v*6+u*9),d,1.48*v*(1-.145*u)-.56*u**1.6+.104*u*sin(8*u+v)))
            if i and k:
                j=len(b.v)-1
                mat='ochre' if i<=12 or i>17 else 'rope'
                if k in (1,nz): mat='wood' if i<=12 else mat
                if not tug:
                    mat='rope' if i<=7 else ('slate' if i<=11 else 'redlead')
                    if k in (1,nz) and i>10: mat='buoy'
                b.face((j-nz-2,j-1,j,j-nz-1),mat,True)
    ob=b.finish()
    ob.location=attachment
    ob.shape_key_add(name=PREFIX+'Rest')
    ob.data.shape_keys.name=PREFIX+label+'_Cloth'
    winds=((6.79,10.56,.168),(11.1,18.61,.086),(3.71,5.61,.097)) if tug else (
        (5.71,7.19,.324),(14.78,16.83,.092),(3.18,3.71,.186))
    for m,(freq,rate,amp) in enumerate(winds):
        for j in (0,1):
            key=ob.shape_key_add(name=PREFIX+'Vane_fold_%d_%d'%(m,j),from_mix=False)
            key.slider_min=-1
            pts=[]
            for i,(x,d,z) in enumerate(b.v):
                u=(i//(nz+1))/nx
                v=(i%(nz+1))/nz-.5
                a=freq*u+v*.93+j*pi*.5+.34*sin(3*v+u*4)
                pts.extend((x+amp*u*sin(a),d-.21*u*amp*cos(a),z+amp*u*.77*cos(a+.168)))
            key.data.foreach_set('co',pts)
            for frame in range(-3,226):
                t=(frame-1)/base.FPS
                key.value=cos(rate*t+.46*sin(t*2.8)+j*pi*.5)*(.78+.21*sin(3*t+m))
                key.keyframe_insert('value',frame=frame)
    for frame in range(-3,226,3):
        t=(frame-1)/base.FPS
        rot=pose(t,tug)[1]
        gust=.085*sin(7.23*t)+.044*cos(10.5*t) if tug else .092*sin(3.81*t)+.038*cos(8.36*t)
        ob.rotation_euler.z=-radians(base.WIND_AZ)-rot[2]+gust
        ob.keyframe_insert('rotation_euler',index=2,frame=frame)
    linear(ob.data.shape_keys)
    linear(ob)



def tug_fittings(y,root):
    tug_exhausts(y,root)
    tug_stern(y,root)
    stern_gear(y,root)
    tug_winch(y,root)
    quartermaster_telltale(y,root)



def pose(t,tug):
    if tug:
        u=t-1.80
        a=radians(base.TUG_AZ)
        drift=TUG_PUSH*sin(u*.264)
        loc=Vector(base.TUG)+Vector((drift*cos(a),-drift*sin(a),.087*sin(2.19*t+.55)+.041*sin(3.7*t)))
        rot=(.0077*sin(t*1.82),.019*sin(t*1.81+.4)+.004*cos(t*3.1),-a+TUG_SWING*sin(.347*u))
    else:
        loc=Vector(base.SHIP)+Vector((.031*sin(t*.512),.066*sin(t*.582),.041*sin(t*1.58+1.3)+.014*cos(t*2.8)))
        rot=(.0014*sin(1.41*t-.93),.0041*cos(1.71*t),.0006*cos(.93*t+.24))
    return loc,rot


def animate(root,tug):
    for f in KEYS:
        root.location,root.rotation_euler=pose((f-1)/base.FPS,tug)
        root.keyframe_insert('location',frame=f)
        root.keyframe_insert('rotation_euler',frame=f)


# Mooring lines are in quay space. Three translation and one slack shape
# components transfer the ship movement to their inboard ends and belly,
# tapering to zero exactly at PORT's four connection points.
def hawser(y,i,p,quay,dip):
    a=Vector(base.SHIP)+p
    c=Vector(quay)
    line=Batch(y,None,'Hawser_%02d'%(i+1))
    coords=[]
    def along(t):
        return a.lerp(c,t)+Vector((.022,0,-dip))*(4*t*(1-t))
    def lay(points,radius,mat,num=8):
        line.pipe(mat,[p for p,t in points],radius,num)
        for _,t in points:
            coords.extend([t]*num)
    # Spliced eye and chafe sleeve at the working end
    n=LINE_SEGMENTS
    lay([(along(k/n),k/n) for k in range(n+1)],LINE_RADIUS,'rope')
    for k,l,m,r in ((0,5,'wood' if i in ABRADED else 'tar',.092),(n-4,n,'rope',.089)):
        lay([(along(j/n),j/n) for j in range(k,l+1)],r,m)
    if i in ABRADED:
        rng=y.rng
        u=(c-a).normalized()
        v=Vector((0,0,1))
        w=u.cross(v).normalized()
        for k in range(21):
            t=rng.uniform(.045,.177)
            f=k*tau/7
            q=(v*sin(f)+w*cos(f))
            r=.089 if t<.119 else .073
            lay([(along(t)+q*r,t),
                 (along(t+.004)+q*(r+.024),t+.004),
                 (along(t+.009)+q*(r+rng.uniform(.01,.09))-v*.022,t+.009)],
                 .009,'rope' if k%3 else 'grey',4)
    # The end is flattened by bearing against the bollard.
    for q,t in zip(line.v,coords):
        q[0]=min(q[0],quay[0]-.18*(1.-t))
    ob=line.finish()
    ob.shape_key_add(name=PREFIX+'Mean')
    keys=ob.data.shape_keys
    keys.name=ob.name+'_heave'
    for dim in range(4):
        key=ob.shape_key_add(name=PREFIX+('Sway','Surge','Lift','Slack')[dim],from_mix=False)
        key.slider_min=-2
        pts=[]
        for v,t in zip(line.v,coords):
            q=Vector(v)
            if dim<3:
                q[dim]+=(1-t)
            else:
                q[2]-=4*t*(1-t)
            pts.extend(q)
        key.data.foreach_set('co',pts)
        for frame in KEYS:
            t=(frame-1)/base.FPS
            xyz,rot=pose(t,False)
            delta=xyz+Euler(rot).to_matrix()@p-a
            key.value=delta[dim] if dim<3 else .014*sin(1.85*t+i)+.107*delta.y*(1 if i%2 else -1)
            key.keyframe_insert('value',frame=frame)
    linear(keys)
    return ob


def moorings(y,root):
    b=Batch(y,root,'Supply_Fairleads')
    for i,((yp,z,dip),quay) in enumerate(zip(FAIRLEADS,base.BOLLARDS)):
        x=ship_side(yp)
        if yp<0:
            b.box('repair',(x-.38,yp,5.796),(.91,1.85,.45))
        b.box('ink',(x+.04,yp,z),(.142,1.72,.846))
        for s in SIDES:
            b.cyl('steel',x+.113,yp+.704*s,z-.364,z+.366,.128)
            b.rod('steel',(x+.136,yp-.744,z+.33*s),(x+.136,yp+.744,z+.33*s),.101)
            b.rod('graphite',(x+.153,yp-.553,z+.33*s),(x+.153,yp+.553,z+.33*s),.116)
        # Leave past the roller facing the bollard, clear of the hull shoulder.
        p=Vector((x+.19,yp,z))
        hawser(y,i,p,quay,dip)
    b.finish()



# Prop wash. Position on a bent jet in metres, S follows the jet from the
# azimuth drives, R is positive outwards from the bend. The jet never carries
# on straight as a second "wake". Most wash is shallow translucent water.
def linear(owner):
    for fc in owner.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'


def bubble_shader(y):
    m=y.mat['foam']
    nt=m.node_tree
    p=craft.principled(m)
    def attr(name,output):
        a=nt.nodes.new('ShaderNodeAttribute')
        a.attribute_name=PREFIX+name
        return a.outputs[output]
    mp=nt.nodes.new('ShaderNodeMapping')
    nt.links.new(attr('Channel','Vector'),mp.inputs['Vector'])
    q=mp.inputs['Location']
    for f in (-4,224):
        q.default_value=(-1.97*(f-1)/base.FPS,0,0)
        q.keyframe_insert('default_value',frame=f)
    def boil(freq,detail,speed,stretch):
        st=nt.nodes.new('ShaderNodeVectorMath')
        st.operation='MULTIPLY'
        nt.links.new(mp.outputs[0],st.inputs[0])
        st.inputs[1].default_value=(stretch,1.,1.)
        g=craft._noise(nt,freq,detail,coords=st.outputs[0],dims='4D',rough=.61)
        g.inputs['Distortion'].default_value=.48
        w=g.inputs['W']
        for f in (-4,224):
            w.default_value=speed*(f-1)/base.FPS
            w.keyframe_insert('default_value',frame=f)
        return g.outputs[0]
    large=boil(.49,4,.33,.48)
    little=boil(3.5,3,.61,.71)
    def mx(op,a,b,limit=False): return craft._math(nt,op,a,b,limit)
    foam=attr('Aeration','Fac')
    spent=attr('Spent','Fac')
    # Crests travel along the bend. A front of entrained air arrives in
    # packets, shearing against the dark water between the two screws.
    pulse=boil(.29,2.4,.17,1.32)
    broken=mx('ADD',mx('MULTIPLY',mx('SUBTRACT',large,.5),1.95),
                    mx('MULTIPLY',mx('SUBTRACT',little,.5),.99))
    broken=mx('ADD',broken,mx('MULTIPLY',mx('SUBTRACT',pulse,.5),1.31))
    foamplus=mx('ADD',foam,broken)
    bright=mx('MULTIPLY',mx('SUBTRACT',foamplus,.26),1.65,True)
    # Pale aqua under the fresh bubbles. Let blue ripples show through
    # old foam, especially the wind-combed ends of the eddies.
    alpha=mx('MULTIPLY',mx('MULTIPLY',mx('SUBTRACT',foamplus,.143),3.3,True),mx('MULTIPLY',foam,3.,True))
    alpha=mx('MULTIPLY',alpha,mx('SUBTRACT',1.,mx('MULTIPLY',spent,.31)))
    white=craft._mix_color(nt,spent,shared.linear('F6F8F4'),shared.linear('BBC9CB'))
    pigment=craft._mix_color(nt,bright,shared.linear('365B67'),white)
    dirty=mx('MULTIPLY',attr('Silt','Fac'),mx('ADD',.48,little),True)
    pigment=craft._mix_color(nt,dirty,pigment,shared.linear('787560'))
    nt.links.new(pigment,p.inputs['Base Color'])
    nt.links.new(alpha,p.inputs['Alpha'])
    p.inputs['Roughness'].default_value=.48
    p.inputs['IOR'].default_value=1.34
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.38
    b.inputs['Distance'].default_value=.065
    nt.links.new(little,b.inputs['Height'])
    nt.links.new(b.outputs[0],p.inputs['Normal'])
    linear(nt)


def smoothstep(x):
    x=min(1.,max(0.,x))
    return x*x*(3-2*x)


def bubble_strip(y,label,rows,cols,sample):
    """sample returns world xyz, flow uvw, aeration, silt, wave height,
    cross-stream unit vector, transom attachment weight."""
    b=Batch(y,None,label)
    coords=[]
    white=[]
    dirty=[]
    spent=[]
    wave=[]
    stride=cols+1
    rng=random.Random(WASH_SEED+rows)
    for j in range(rows+1):
        for k in range(cols+1):
            u=(j+rng.uniform(-.27,.27) if j and j<rows else j)/rows
            v=2*(k+rng.uniform(-.29,.29) if k and k<cols else k)/cols-1
            p,uv,foam,silt,amp,normal,tether=sample(u,v)
            p=Vector(p)
            p.z+=amp*rng.uniform(-.4,.4)
            b.v.append(p)
            coords.extend(uv)
            white.append(foam)
            dirty.append(silt)
            if label=='Wash_Crescent':
                age=smoothstep((uv[0]-6.+.18*uv[1])/53.)
            elif label.startswith('Wash_Eddy'):
                age=.35+.49*u
            else:
                age=.11+.38*(1-u)
            spent.append(age)
            wave.append((uv[0],uv[1],amp,normal,tether))
            if j and k:
                i=len(b.v)-1
                b.face((i-1-stride,i-1,i,i-stride),'foam',True)
    ob=b.finish()
    for name,kind,field,data in (('Channel','FLOAT_VECTOR','vector',coords),('Spent','FLOAT','value',spent),
                                  ('Aeration','FLOAT','value',white),('Silt','FLOAT','value',dirty)):
        ob.data.attributes.new(name=PREFIX+name,type=kind,domain='POINT').data.foreach_set(field,data)
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.shape_key_add(name=PREFIX+'Calm')
    keys=ob.data.shape_keys
    keys.name=ob.name+'_waves'
    # Sum of two translating wave trains, using quadrature pairs of shapes.
    # Positive and negative excursions are both needed to avoid a stall.
    trains=((1.82,4.52,.89),(4.19,7.71,.51))
    if label=='Wash_Crescent' or label.startswith('Wash_Shear'):
        trains+=((.59,1.95,.94),)
    for n,(freq,rate,weight) in enumerate(trains):
        for q in (0,1):
            key=ob.shape_key_add(name=PREFIX+('Curl','Boil','Roll')[n]+str(q),from_mix=False)
            key.slider_min=-1
            pos=[]
            for pt,(s,r,amp,d,tether) in zip(b.v,wave):
                phase=freq*s+1.5*sin(.7*r+sin(.54*s))+r*(.63-.41*n)+q*pi*.5
                a=weight*amp
                if n==2:
                    phase=freq*s+.36*sin(.26*s+.41*r)+.48*r+q*pi*.5
                sideways=a*(2.31 if n==2 else .62)*cos(phase)
                pos.extend((pt.x+d[0]*sideways,pt.y+d[1]*sideways,pt.z+a*sin(phase)))
            key.data.foreach_set('co',pos)
            for f in TURN_KEYS:
                key.value=cos(rate*(f-1)/base.FPS+q*pi*.5)
                key.keyframe_insert('value',frame=f)
    if label=='Wash_Crescent':
        # Match only the youngest part of the jet onto the moving stern.
        for dim in (0,1):
            key=ob.shape_key_add(name=PREFIX+'Follow'+str(dim),from_mix=False)
            key.slider_min=-2
            key.slider_max=2
            pos=[]
            for pt,(_,_,_,_,factor) in zip(b.v,wave):
                a=pt.copy()
                a[dim]+=4*factor
                pos.extend(a)
            key.data.foreach_set('co',pos)
            stern=Vector((0,-TUG_L/2,0))
            rest=Vector(base.TUG)+Euler((0,0,-radians(base.TUG_AZ))).to_matrix()@stern
            for f in KEYS:
                xyz,rot=pose((f-1)/base.FPS,True)
                key.value=(xyz+Euler(rot).to_matrix()@stern-rest)[dim]/4
                key.keyframe_insert('value',frame=f)
    linear(keys)
    return ob


def jet(s,r):
    a=JET_START+s/JET_RADIUS
    x=base.TUG[0]-9.45+JET_RADIUS*sin(JET_START)-(JET_RADIUS+r)*sin(a)
    yp=base.TUG[1]-6.55+JET_RADIUS*cos(JET_START)-(JET_RADIUS+r)*cos(a)
    # The side thrust kicks the two fresh streams a little further
    # astern. Old aerated water folds back toward the outside of the turn.
    f=smoothstep((s-33.)/26.)
    x+=18.4*f
    yp+=10.3*f-5.9*exp(-((s-22.)/12.9)**2)*smoothstep(s/13.)
    return x,yp,(-sin(a),-cos(a))


def wake_core(u,v):
    s=u*JET_LENGTH
    # Two merging screws, scalloped outside crest, ragged old feather.
    width=8.4+8.72*smoothstep(s/26)+1.29*sin(.43*s)+.77*cos(.88*s)-4.8*smoothstep((s-37)/22)
    r=v*width
    p=r+1.32*sin(.31*s+.5*v)+.79*sin(.86*s-2*v)+.81*sin(.54*r+.49*s)
    x,yp,d=jet(s,p)
    gap=1-.85*exp(-((r+.42*sin(s*.74))/1.68)**2)*smoothstep((22-s)/13)
    envelope=smoothstep(s/2.43)*smoothstep((1-u)/.285)
    edge=smoothstep((1-abs(v))/.41)
    envelope*=edge
    crest=exp(-((v-.415-.076*sin(.935*s))/.112)**2)
    ripple=.31*sin(r*1.41+.26*s+sin(.41*s))+.18*cos(r*1.85-s*.58)
    density=.80*exp(-((v-.06)/.493)**2)*gap+.34*crest+.125
    density*=(1.+ripple)*(1+.18*smoothstep((u-.52)/.31))
    density*=1.-.65*smoothstep((u-.35)/.24)*exp(-((v+.11)/.164)**2)
    # Uneven eyes in the bubbly layer, and thinner, torn edges
    for u0,v0,sw,rw in ((16,3,2.1,6.4),(29.,-2.,4.1,4.3),(36.7,3.68,3.7,5.8),
                        (41.8,-5.3,2.7,6.3),(48.4,4.47,3.6,7.5)):
        a=(s-u0-.41*v-.36*sin(.96*r))/sw
        t=(p-v0+sin(.51*s))/rw
        density*=1.-.92*exp(-(a*a+t*t))
    density+=.36*exp(-((v-.68-.047*sin(s*.54))/.073)**2)*(.53+.46*cos(.34*s))
    dirt=0
    for start,offset,length in SMEARS:
        t=(s-start)/length
        if 0<t<1:
            dirt+=.88*sin(pi*t)*exp(-((r-offset-.91*sin(8*t))/1.18)**2)
    amp=(.172+.173*crest)*envelope*(1-.79*u)
    z=base.SEA_Z+.066+(.147+.171*crest+.078*sin(.776*r+.63*s))*envelope*(1-.69*u)
    z-=.135*(1.-edge)
    return (x,yp,z),(s,r,1.1),density*envelope,dirt,amp,d,smoothstep((22.-s)/19.5)



def wake_eddy(index,u,v):
    offset,gap,radius,start,turn=EDDIES[index]
    x,yp,_=jet(offset,gap)
    a=start+turn*u*4.73
    r=radius*(1.22-.82*u)+(1-.63*u)*(v*3.82+.54*sin(4*a))
    z=base.SEA_Z+.064+.063*cos(3*a+v)+.038*sin(9*a+4*v)
    z+=.078*(1-abs(v))
    e=smoothstep(min(u*5.5,(1-u)*3.8))*smoothstep((1-abs(v))*3.8)
    foam=e*(.61*exp(-((v+.19)/.34)**2)+.41*exp(-((v-.51)/.18)**2)+.073)
    d=cos(a),sin(a)
    return (x+r*d[0],yp+r*d[1],z),(u*radius*4.7,v*3.82,5.+index),foam,.087,.104*e,d,0


def edge_froth(u,v,side):
    """The propellers are turning differently. A short, thin trace of
    bubbles curls up each quarter, offset from the two submerged drives."""
    length=17.1 if side>0 else 13.01
    a=.15+u*1.66
    t=sin(a)
    h=cos(a)
    r=(abs(h)**3.25+abs(t)**3.25)**(-1/3.25)
    width=1.9+1.94*u+.411*sin(21*u)
    x=side*h*r*TUG_B*.5
    yp=-t*r*TUG_L*.5
    # Unit vectors for each side of the transom
    n=Vector((side*abs(h)**2.25/TUG_B,-t**2.25/TUG_L,0)).normalized()
    offset=.56+width*v+.21*sin(18.*u+v)+.12*cos(49.*u)+1.45*u**4
    x+=n.x*offset
    yp+=n.y*offset
    env=smoothstep((1-abs(v))/.43)*smoothstep(min(u/(.35 if side>0 else .49),(1-u)/.28))
    jet=exp(-((v-.12-.14*sin(u*24.+side))/.26)**2)
    e=.13+(.76+.13*side)*jet+.26*exp(-((v-.52)/.174)**2)
    e*=.85+.28*sin(1.34*v+u*18.)+.15*cos(14.*v-19*u)
    z=base.SEA_Z+.056+(.133+.17*jet)*env+.061*sin(31*u+v*7.)
    return (x,yp,z),(length*u,v*width,side*3.),env*e,.023,(.105+.121*jet)*env,(n.x,n.y),0


def shear_crest(u,v,side):
    """Short divergent tongues thrown out by the two drives as she crabs.
    Steeper on the loaded side, combed open into flecks on the other.
    Young water moves with the boat. Further astern it joins the bent jet."""
    s=(27.6 if side>0 else 24.7)*u
    yp=5.6-s
    t=smoothstep((s-11.)/9.)
    reach=2.0+1.82*t
    r=v*reach
    pull=t*(2.42 if side>0 else 1.94)
    x=6.48-.73*smoothstep((s-12.)/6.)+pull+.28*sin(s*.73+side)
    x+=r+.17*cos(1.7*s+r*.64)+.11*sin(3.17*s)
    env=smoothstep(min(u*4.4,(1-u)*5.2))*smoothstep((1-abs(v))/.5)
    forw=.36+.64*smoothstep((s-6.1)/9.2)
    eye=exp(-((v-.08-.21*sin(.52*s+side))/.263)**2)
    fringe=exp(-((v-.54+.081*cos(s))/.12)**2)
    foam=(.15+.84*eye+.46*fringe)*(.88+.21*sin(1.51*s)+.29*cos(2.35*r+s*.73))
    foam*=env*forw*(1.+side*.12)
    z=base.SEA_Z+.022+env*forw*(.092+.218*eye+.054*fringe+.051*sin(.81*s+3*v))
    z-=.11*(1-env)
    amp=env*forw*(.057+.128*eye)
    return (x*side,yp,z),(s,r,3.51*side),foam,.048,amp,(side,0.),0.


def traces(y):
    trace=y.obj('Turn_Shoulder')
    for side in SIDES:
        ob=bubble_strip(y,'Wash_Quarter_%s'%('port' if side<0 else 'stbd'),80,14,lambda u,v:edge_froth(u,v,side))
        ob.parent=trace
        ob=bubble_strip(y,'Wash_Shear_%s'%('port' if side<0 else 'stbd'),94,24,lambda u,v:shear_crest(u,v,side))
        ob.parent=trace
    # Follow only translation and heading. The hull is free to heel through it.
    for frame in KEYS:
        xyz,rot=pose((frame-1)/base.FPS,True)
        trace.location=(xyz.x,xyz.y,0.)
        trace.rotation_euler.z=rot[2]
        trace.keyframe_insert('rotation_euler',index=2,frame=frame)
        trace.keyframe_insert('location',frame=frame)
    linear(trace)



def wash(y):
    bubble_shader(y)
    traces(y)
    bubble_strip(y,'Wash_Crescent',WASH_ROWS,WASH_COLS,wake_core)
    for j in range(len(EDDIES)):
        bubble_strip(y,'Wash_Eddy_%d'%(1+j),64,18,lambda u,v:wake_eddy(j,u,v))


def build():
    y=Yard()
    supply=y.obj('Supply',loc=base.SHIP)
    tug=y.obj('Tug',loc=base.TUG)
    supply_hull(y,supply)
    quartermaster_telltale(y,supply,False)
    freight(y,supply)
    supply_quarter(y,supply)
    bulwarks(y,supply)
    work_lights(y,supply)
    moorings(y,supply)
    tug_hull(y,tug)
    tug_fittings(y,tug)
    for ob,is_tug in ((supply,False),(tug,True)):
        pilothouse(y,ob,is_tug)
        mast(y,ob,is_tug)
        animate(ob,is_tug)
    wash(y)
