"""Street seating, Still open. World placement in metres, props in local mm.
The local table origins sit at their top planes. W and E are the west and east
tables. Apply a table move to the root. The chopstick crock is anchored separately
to the shot survey. Check its highest tip against the S2 bowl at frame one.
Use the layouts below to move place settings and the nearby spill groups in scraps().
Independent seeds keep work on one family from rearranging the next.
Each Part batches the static surfaces of one prop. Materials may vary within a batch.
"""
import math, random
from math import pi,tau,sin,cos
from mathutils import Vector as V, Matrix
import bpy, base, shared as S, craft

SEED = 861842
FAN_SEED, SERVICE_SEED, SCRAP_SEED = SEED+31, SEED+7, SEED+17
PRODUCE_SEED, SHELF_SEED, RAIN_SEED = SEED+390, SEED+193, SEED+97
PAIR_SEED, RESIDUE_SEED = SEED+51, SEED+133
CROCK_SEED, POT_SEED, VINEGAR_SEED = 396,737,525
N_BUNDLES, N_SCALLIONS, N_TOOTHPICKS, N_SPARE_DISHES = 6,13,38,6
WEST_ANGLE = .065
N_CROCK_STICKS, N_DROPS, N_BUTTS, N_SCRAPS, N_RINGS = 25,72,13,40,20
# Placement lists also set counts. The leading zero or one chooses W or E.
CUPS = [(0,-308,-66),(0,-142,23),(0,151,-125),(1,-136,-116),(1,85,8)]
BOTTLES = [(0,26,251,'soy',-.47),(1,51,157,'glass',-.45)]
JARS = [(0,-157,237,'umber',86),(0,-63,218,'jade',72),
        (1,-50,128,'umber',66),(1,-145,94,'bone',79)]
DISHES = [(0,4,-80,'celadon','dark',-.095),(0,210,121,'bone','cerise',.58),
          (1,28,-147,'bone','blue',None)]
CROSSED = [(0,-18,105,-.17),(0,149,-239,.071),(1,-50,-24,-.228)]
N_PAIRS = len(CROSSED)
RECEIPTS = [(308,-255,3.03,True),(-125,-200,.65,False)]
COINS = [(295,-236,1.94,11),(319,-245,2,10),(301,-235,3.73,9),(375,-207,.06,11)]
CLOTHS = [(0,(-10,-340,0),-pi/2,'towel',97,201),(1,(227,-184,0),-.678,'dropcloth',122,225)]
SAUCE_TRACKS = [(45,-4,.71),(225,42,-.8),(-58,167,-.86),(-91,-100,-2.3),(-216,-146,.09),(245,-269,-.65)]
# Water above the wood only. The street rain and the open puddles belong to LIFE.
# Local positions chosen around the occupied footprints, the printed page and the rag.
PINGS=[(-401,188),(-213,-91),(-372,-110),(-81,-35),(-380,278),(-207,212),
       (110,-156),(87,-308),(221,-302),(204,-65),(376,-293),(289,32),
       (214,240),(366,117),(356,245),(164,6),(44,164),(10,25)]
EDGE_DROPS=[(-172,52,23),(-94,83,49),(87,37,17),(249,96,50),(348,57,11)]


# x y angle height width depth, index 6 is on its side
SEATS = [(-1.519,-1.971,-.224,347,296,241),
         (-.177,-1.846,.42,373,295,238),
         (-1.091,-1.248,.172,306,304,223),
         (-.805,-2.211,-.143,358,309,248),
         (1.041,-.814,-.288,327,268,225),
         (1.799,-1.354,.176,301,254,205),
         (1.225,-1.944,-.793,309,268,222)]
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
O=(0,0,0)
SIG=(-1,1)
R=random.Random(SEED)
U=R.uniform
M={}


# Scene assembly ----------------------------------------------------------

def build():
    global COL
    R.seed(SEED)
    with base.package('SEATS') as COL:
        materials()
        pantry()
        w,e=tables()
        R.seed(FAN_SEED)
        sticks()
        R.seed(SERVICE_SEED)
        service(w,e)
        R.seed(SCRAP_SEED)
        leftovers(w,e)
        for n,*args in CLOTHS:towel((w,e)[n],*args)
        umbrella(w)
        R.seed(PRODUCE_SEED)
        basket()
        R.seed(SHELF_SEED)
        undershelf(w)
        palm_fan(w)
        banding(e)
        toothpicks(w)
        carrier(e)
        peel(e)
        R.seed(RAIN_SEED)
        rain_table(w)
        R.seed(RESIDUE_SEED)
        residue(w)
        last_course(w,e)
        washup(w,e)
        last_customer(w,e)
        fruit_net(e)



# Mesh batches and local frames -------------------------------------------

def p3(v): return V(v)*.001

def xy(a): return V((cos(a),sin(a),0))

def root(name,p,rot=O,par=None):
    return S._obj('SEATS_'+name,None,p,rot,par,COL)

def local(par,name,p,yaw=0):
    return root(name,p3(p),(0,0,yaw),par)

class Part:
    """Local coordinates in mm. Smooth faces by default. Ring strips run around, then up."""
    def __init__(self,name,par):
        self.name='SEATS_'+name
        self.par=par
        self.v=[]; self.f=[]; self.m=[]; self.s=[]; self.mat=[]
    def verts(self,vs):
        j=len(self.v)
        self.v.extend(p3(p) for p in vs)
        return list(range(j,len(self.v)))
    def face(self,face,m,smooth=True):
        if m not in self.mat:self.mat.append(m)
        self.f.append(face); self.m.append(self.mat.index(m));self.s.append(smooth)
    def strip(self,a,b,m,loop=True,smooth=True):
        n=max(len(a),len(b))
        for i in range(n if loop else n-1):
            j=(i+1)%n
            self.face((a[0],b[j],b[i]) if len(a)==1 else (a[i],a[j],b[0]) if len(b)==1 else
                      (a[i],a[j],b[j],b[i]),m,smooth)
    def patch(self,rows,m,loop=False,smooth=True):
        prev=None
        for row in rows:
            r=self.verts(row)
            if prev is not None:self.strip(prev,r,m,loop,smooth)
            prev=r
    def turn(self,p,section,m,n=32,axis=Z,warp=None):
        p=V(p); w=V(axis).normalized()
        u=w.orthogonal().normalized() if abs(w.z)<.99 else Y.cross(w).normalized()
        v=w.cross(u)
        prev=None
        for j,t in enumerate(section):
            r,h=t[:2]; pts=[]
            for i in range(n if r else 1):
                a=tau*i/n
                rr,hh=warp(j,a,r,h) if warp and r else (r,h)
                pts.append(p+w*hh+(u*cos(a)+v*sin(a))*rr)
            row=self.verts(pts)
            if prev is not None:self.strip(prev,row,last)
            prev=row;last=t[2] if len(t)>2 else m
    def disk(self,p,r,h,m,n=24,axis=Z):
        d=min(.9,r*.14,h*.27)
        self.turn(p,[(0,0),(r-d,0),(r,d),(r,h-d),(r-d,h),(0,h)],m,n,axis)
    def ball(self,p,scale,m,n=9,k=5):
        p=V(p);x,y,z=scale
        self.patch([[p+V((x*cos(a)*cos(b),y*sin(a)*cos(b),z*sin(b)))
                     for a in [i*tau/n for i in range(n if 0<j<k else 1)]] for j in range(k+1)
                    for b in [pi*(j/k-.5)]],m,True)
    def tube(self,pts,r,m,n=7,loop=False):
        pts=list(map(V,pts));rows=[];u=None
        for i,p in enumerate(pts):
            w=(pts[(i+1)%len(pts)] if loop or i<len(pts)-1 else p)-(pts[i-1] if loop or i else p)
            w.normalize()
            u=w.orthogonal().normalized() if u is None else (u-u.dot(w)*w).normalized()
            v=w.cross(u)
            size=r[i] if isinstance(r,(list,tuple)) else r
            row=self.verts([p+size*(cos(a)*u+sin(a)*v) for a in [j*tau/n for j in range(n)]])
            if i:self.strip(rows[-1],row,m)
            rows.append(row)
        if loop:self.strip(rows[-1],rows[0],m)
        else:
            self.face(rows[0][::-1],m,False);self.face(rows[-1],m,False)
    def ring(self,p,r,w,m,n=32,k=6):
        self.tube([V(p)+xy(i*tau/n)*r for i in range(n)],w,m,k,True)
    def box(self,p,size,m,ang=0,lean=(0,0)):
        mat=Matrix.Rotation(ang,3,'Z')
        a=self.verts([V(p)+mat@(V(x)+V((*lean,0))*(x[2]/size[2])) for x in S._cuboid(O,size)])
        for f in S._FACES:self.face([a[i] for i in f],m,False)
    def finish(self,bevel=0):
        if not self.f:return
        ob=S._mesh(self.name,self.v,self.f,M[self.mat[0]],parent=self.par,col=COL)
        for k in self.mat[1:]:ob.data.materials.append(M[k])
        ob.data.polygons.foreach_set('material_index',self.m)
        ob.data.polygons.foreach_set('use_smooth',self.s)
        if bevel:craft.bevel(ob,bevel/1000)
        return ob



# Surfaces and hand-painted transfers -------------------------------------

def rain_film(m):
    """Tremble only the polished puddles on horizontal wood. Dry scratches stay still."""
    nt=m.node_tree
    p=craft.principled(m)
    link=nt.links.new
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    link(geo.outputs['Normal'],sep.inputs[0])
    up=craft._math(nt,'GREATER_THAN',sep.outputs['Z'],.88)
    rough=p.inputs['Roughness'].links[0].from_socket
    mask=craft._math(nt,'SUBTRACT',.19,rough,clamp=True)
    strength=craft._math(nt,'MULTIPLY',mask,up)
    wave=nt.nodes.new('ShaderNodeTexNoise')
    wave.noise_dimensions='4D'
    wave.inputs['Scale'].default_value=65.
    wave.inputs['Detail'].default_value=1.7
    wave.inputs['Roughness'].default_value=.39
    link(geo.outputs['Position'],wave.inputs['Vector'])
    craft.drift(wave.inputs['W'],'default_value',None,.039)
    ripple=nt.nodes.new('ShaderNodeBump')
    ripple.inputs['Distance'].default_value=.00063
    link(strength,ripple.inputs['Strength'])
    link(wave.outputs['Fac'],ripple.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,ripple.inputs['Normal'])
    link(ripple.outputs['Normal'],p.inputs['Normal'])


def materials():
    M.clear()
    def m(name,col,rough=.42,grain=50,depth=.00012,metal=0,coat=0,wear=None,stretch=(1,1,1),var=.38):
        a=S._mat("SEATS_"+name,col,rough,metal,grain,depth,stretch,wear,coat,var)
        M[name]=a
        return a
    for k,h in [('tea',S.TEA),('elm','A57349'),('smoke','76523C'),('stain','623525'),
                ('sun','B2875B'),('ink','456F95'),('green','42655B')]:
        a=m(k,h,.45,53,.00052,wear='956138' if k in ('ink','green') else '4B3023',stretch=(.105,1,1.9),var=.72)
        craft.vary(a,value=.32,scale=7)
        craft.wet(a,puddles=.58,scale=8)
        if k in ("tea","elm","smoke","stain"):rain_film(a)
        a=m(k+'Leg',h,.43,65,.00045,wear='88623E',stretch=(1,1,.13),var=.6)
        craft.grime(a,color=(.013,.009,.006),height=.174,amount=.91)
        craft.wet(a,.23)
    m('iron','594F45',.36,141,.0003,.67,wear='844829')
    m('brass','BC914E',.33,78,.00018,.77,wear='53432C')
    m('zinc','ABABA1',.31,90,.00014,.8,wear='635643')
    m('cane','BF914B',.45,130,.00035,wear='86592D')
    m('soaked','754934',.24,104,.0003,wear='593625')
    m('wilt','929537',.34,112,.00021,wear='895736')
    m('hemp','D9B881',.58,231,.00053,wear='8D653D')
    m('split','C28B54',.54,182,.00024)
    m('indigo','4276A2',.23,90,.000064,coat=.34)
    m('petal','D15A43',.22,74,.000061,coat=.21)
    for tint,h in [('spinach','357235'),('vein','A5C967'),('kale','417C55')]:
        a=m(tint,h,.319,88,.00018,coat=.26,var=.58)
        craft.principled(a).inputs['Subsurface Weight'].default_value=.067
        craft.principled(a).inputs['Subsurface Scale'].default_value=.0014
    m('aluminium','ACADA9',.34,103,.000077,.72,stretch=(.31,.31,3),var=.27)
    m('grey_tin','939890',.39,77,.000085,.67,stretch=(.21,.21,2.14),var=.43,wear='5A4633')
    m('bottlecap','416B67',.24,86,.00014,.13,coat=.41,wear='442F24')
    m('skin','E4C888',.294,160,.000045,coat=.58)
    craft.principled(M['skin']).inputs['Transmission Weight'].default_value=.29
    m('rind','DB7922',.38,211,.00023,coat=.24)
    m('pith','EDD099',.56,177,.00032)
    m('faded','93796B',.68,143,.00012,wear='AC9268')
    m('tea_stain','A27653',.32,144,.000081)
    m('crack','321F15',.53)
    m('pitch','241C1B',.28,110,.0001,coat=.32)
    for k,h in [('bone',S.RICE),('jade','9BB7A3'),('blue',S.INK),('wine',S.SEAL),
                ('umber','7C452E'),('celadon','BFCFB7'),('enamel','E1D6B9'),('dark',S.BOTTLE)]:
        a=m(k,h,.193,101,.000027,coat=.56,wear='866545' if k=='enamel' else None,var=.125)
        craft.vary(a,hue=.007,value=.134,rough=.084,scale=22,seed=3.8)
    for i,h in enumerate(('D7A765','E7C78D','AD7134','E0B678','88532D')):
        m('reed'+str(i),h,.31,211,.00008,coat=.13,stretch=(1,1,.066))
    a=m('bottle_glass','8EB887',.19,132,.000022,coat=.6)
    craft.principled(a).inputs['Transmission Weight'].default_value=.63
    a=m('glint','C3D5E2',.073,0,coat=.32)
    b=craft.principled(a)
    b.inputs['Transmission Weight'].default_value=.73
    b.inputs['IOR'].default_value=1.333
    a=m('rain','DFE5EB',.044,0)
    b=craft.principled(a)
    b.inputs['Transmission Weight'].default_value=.94
    b.inputs['IOR'].default_value=1.333

def pantry():
    for name,h,r in [('tea_liquid','964512',.09),('oyster','431C10',.11),('chilli','AD3419',.17),
                     ('shard','A7744B',.68),('cerise','973824',.3),('glass','344427',.12),
                     ('soy','40261A',.09),('old_paper','CDBA92',.6),('paper','E4D8C2',.59),
                     ('print','55504B',.64),('inkprint','433F3D',.67),('newsgray','A09989',.73),('ash','7B7066',.72),('filter','D8974C',.46),
                     ('chartreuse',S.SHOOT,.35),('leaf','4A7735',.42),('stem','D2DC7D',.38),
                     ('pickle','C38D3D',.31),('canvas','324363',.56),('towel','9C6253',.53),
                     ('thread','C8BCA6',.63),('flax','9C7148',.53),('dropcloth','66746C',.58)]:
        m=M[name]=S._mat('SEATS_'+name,h,r,grain=93 if r<.4 else 210,depth=.000041 if r<.4 else .00031,var=.52,coat=.3 if r<.4 else 0)
        if name in ('glass','soy'):
            craft.principled(m).inputs['Transmission Weight'].default_value=.18
        if name in ('canvas','dropcloth','towel'):
            craft.principled(m).inputs['Sheen Weight'].default_value=.25
            craft.vary(m,value=.47,scale=18)

class Painter:
    """Wrap freehand brushwork around a turned pot, s and z both in mm."""
    def __init__(self,b,profile,radius,yaw=0):
        self.b=b;self.prof=profile;self.r=radius;self.yaw=yaw
    def surface(self,s,z,top):
        prev=self.prof[0]
        for q in self.prof[1:]:
            if z<=q[1]:
                f=max(0,min(1,(z-prev[1])/(q[1]-prev[1])))
                break
            prev=q
        else:f=1
        a=self.yaw+s/self.r-pi/2
        return xy(a)*(prev[0]*(1-f)+q[0]*f+top)+Z*z
    def stroke(self,m,p,q,w,bend=0,taper=.45,layer=.5,n=8):
        p=V(p);q=V(q)
        d=q-p
        normal=V((-d[1],d[0])).normalized()
        rows=[]
        for j in range(n+1):
            u=j/n
            ctr=p+d*u+normal*(sin(pi*u)*bend)
            r=(.06+.94*sin(pi*u)**taper)*w*.5*U(.89,1.14)
            rows.append([self.surface(*(ctr+normal*r*k),layer) for k in (1,0,-1)])
        self.b.patch(rows,m)
    def dot(self,m,p,r,layer=1.08):
        pts=[self.surface(p[0]+r*cos(a),p[1]+r*sin(a),layer) for a in [tau*i/8 for i in range(8)]]
        self.b.face(self.b.verts(pts),m)
    def leaf(self,p,q,m,bend=2,w=5):
        self.stroke(m,p,q,w,bend,.73,.74,8)
    def flower(self,p,r,inks,n=6,inner='hemp'):
        for j in range(n):
            a=tau*j/n
            q=(p[0]+r*cos(a)*U(.8,1.14),p[1]+r*sin(a)*U(.86,1.13))
            self.stroke(inks[j%len(inks)],p,q,r*.48,1.45,.43,.92+.019*j,6)
        self.dot(inner,p,r*.22,1.26)
        for i in range(6):
            a=tau*i/6
            self.dot('flax',(p[0]+cos(a)*r*.29,p[1]+sin(a)*r*.29),r*.066,1.22)

def damaged(b,at,profile,m,n,chip,span,depth=3):
    # A crescent of exposed biscuit runs across both faces of a knocked rim.
    first=len(b.f)
    def warp(j,a,r,z):
        delta=math.atan2(sin(a-chip),cos(a-chip))
        k=max(0,1-abs(delta)/.153) if j in span else 0
        return r+.31*sin(5*a+1)+.13*sin(11*a)-1.8*k,z+.30*sin(4*a-.1)*(j>3)-depth*k
    b.turn(at,profile,m,n,warp=warp)
    for j in span:
        for i in range(n):
            a=tau*(i+.5)/n-chip
            if cos(a)>cos(.081+.024*sin(i*7+j*11)) and j<len(profile)-1:
                if 'shard' not in b.mat:b.mat.append('shard')
                b.m[first+j*n+i]=b.mat.index('shard')



# Stools, worktops and repairs --------------------------------------------

def tables():
    w=root('west',base.TABLE_W,(0,0,WEST_ANGLE))
    e=root('east',base.TABLE_E,(0,0,.163))
    width,depth,t=(x*1000 for x in base.TABLE_W_SIZE)
    furniture(w,width,depth,1000*(base.TABLE_W[2]-base.ROAD_Z),t)
    a=Part('round_top',e); r=base.TABLE_E_D*500
    a.turn(O,[(0,-37),(r-7,-37),(r,-32),(r,-4),(r-3,0),(r-9,0),(0,0)],'elm',84)
    a.finish()
    b=Part('trestle',e)
    h=(base.TABLE_E[2]-base.ROAD_Z)*1000
    for i in range(3):
        g=.39+tau*i/3
        b.box(xy(g)*191-Z*(h+37)*.5,(49,51,h-34),'smokeLeg',g,(-58,0))
        b.box(xy(g)*101-Z*388,(208,31,42),'smoke',g)
        b.box(xy(g)*86-Z*66,(183,38,62),'tea',g)
    b.finish(2.6)
    for i,(x,y,ang,h,ww,dd) in enumerate(SEATS):
        if i==6:
            par=root('fallen',(x-h*.0005*sin(ang),y+h*.0005*cos(ang),base.ROAD_Z+dd*.0005-.001),(-pi/2,0,ang))
        else:par=root('seat_%02d'%i,(x,y,h*.001+base.ROAD_Z),(0,0,ang))
        if i in (0,5):
            turned_stool(par,h,ww*.496,i)
            use_marks(par,i,h,ww,dd)
        else:furniture(par,ww,dd,h,32,i)
    return w,e

def furniture(par,w,d,h,t,index=-1):
    b=Part('joinery',par); a=Part('pegs',par)
    big=index==-1
    blue=index==1
    wood='ink' if blue else ('tea' if big else ['tea','smoke','stain','elm','green','tea','smoke'][index])
    r=29 if big else 17
    wx=w/2-(73 if big else 50);dy=99 if big else d/2-44
    splay=12 if big else (27 if index==6 else U(19,31))
    ct=6 if big else (3 if index in (1,4) else 2)
    for i in range(ct):
        m=['tea','elm','smoke','tea','stain','tea'][i] if big else wood
        if blue and i==1:m='elm'
        if i==0 and index==2:m='sun'
        y=d*((i+.5)/ct-.5)
        thick=d/ct-U(2.2,3.5)
        pl=Part('old_edge',par)
        if i==0 or big:
            plank(pl,m,U(-1.4,1.4),y,w+U(-2,1),thick,t,121 if big and i==0 else 33,i==0)
            if not i and index!=6:abrasion(pl,y-thick/2,w,t,blue)
            pl.finish()
        elif i==1 and blue:
            for j in SIG:b.box((j*(w*.25+24.5),y,-t/2),(w*.5-49,thick,t),m)
            for j in SIG:b.box((0,j*(thick/4+6.5),-t/2),(98,thick/2-13,t),m)
        else:
            b.box((U(-2,2),y,-t/2),(w+U(-3,1),thick,t),m)
        for i0 in SIG:
            Xp=i0*wx+U(-3,3);Yp=y+U(-14,14);rp=U(3.1,5)
            a.disk((Xp,Yp,-.7),rp,1.8,'iron',10)
            if big:
                a.tube([(Xp-rp*.75,Yp-1,1.1),(Xp+rp*.75,Yp+1,1.1)],.56,'crack',5)
                for j in range(3):
                    a.tube([(Xp,Yp,0),(Xp-i0*U(5,20),Yp+U(-2,2),.22),
                          (Xp-i0*U(22,36),Yp+U(-2,2),.19)],[.39,.71,.1],R.choice(['split','crack']),4)
    for i in SIG:
        for j in SIG:
            dz=14 if big and i==j==-1 else 0
            if dz:
                b.box((i*(wx+splay),j*(dy+splay),-h+6.5),(101,83,16),'elm',.26)
            m='sunLeg' if blue and i>0 and j<0 else wood+'Leg'
            b.box((i*(wx+splay*.5),j*(dy+splay*.5),(-h-t+dz)/2),
                  (r*2,r*2,h-t-dz+3),m,0,(-i*splay,-j*splay))
            a.disk((i*wx,j*(dy+r-1),-t-r),r*.26,4,'iron',12,j*Y)
            if j<0:
                rail_wear(a,index,i,r,wx,dy,splay,h,t,dz)
                a.disk((i*(wx+splay*.652),j*(dy+r+splay*.65-1),-h*.685),r*.28,4,'brass',10,j*Y)
                if (i<0 and index in (-1,1,2,3,4,6)) or (i>0 and index in (-1,1,3)):
                    f={-1:.786,1:.855,2:.416,3:.75,4:.88,6:.56}.get(index,.816) if i<0 else (.47 if index==1 else .348)
                    z=-t-f*(h-t)
                    tie(a,i*(wx+f*splay),j*(dy+f*splay),z,r,-i*splay/(h-t),-j*splay/(h-t),
                        'iron' if index in (2,4) else ('flax' if index in (3,6) else 'hemp'),6 if big else 4)
        b.box((0,i*dy,-t-r*1.1),(2*wx,1.32*r,2.2*r),wood)
        b.box((i*wx,0,-t-r*1.1),(1.3*r,d-61 if big else 2*dy,2.2*r),wood)
        b.box((i*(wx+splay*.67),0,-h*.685),(r*1.29,2*(dy+splay*.72),r*1.42),wood)
    b.box((0,0,-h*.682),(2*(wx+splay*.7),r*1.12,r*1.42),wood)
    if big:
        for j in SIG:
            b.box((0,j*(d*.5-53),-t-18),(2*wx,31,36),'stain')
        metalwork(par,w*.5,-d*.5+1,-21,1)
        metalwork(par,-w*.5,-d*.5+1,-21,-1)
    if blue:metalwork(par,w*.5,-d*.5+1,-16,1)
    b.finish(2.7 if big else 2.2);a.finish()
    use_marks(par,index,h,w,d,splay)

def turned_stool(par,h,r,index):
    """Three dowelled legs, two generations of steam bent seat bands."""
    a=Part('turned',par)
    m='sun' if index==0 else 'stain'
    a.turn(O,[(0,-32),(r-25,-32),(r-23,-40),(r-21,-44),(r-9,-44),(r-6,-39),(r-6,-31),
              (r-3,-30,'iron'),(r,-28,'iron'),(r,-23),(r,-6),(r-3,-2),(r-7,0),(r-11,0),
              (r-19,0),(r-29,-1),(r*.6,-2),(0,-4)],m,54,warp=lambda j,a,r,h:(r+.46*sin(9*a),h+.36*sin(4*a)))
    a.ring((0,0,-8),r,1.4,'flax',50,6)
    a.ring((0,0,-14),r,1.6,'hemp',50,6)
    points=[]
    for i in range(3):
        ang=-.81+tau*i/3
        u=xy(ang)
        p=u*(r-.022*h)-Z*(h-1.1)
        end=u*(r*.564)-Z*19
        d=end-p
        l=d.length
        a.turn(p,[(0,0),(15,0),(16,5),(16,31),(19,37,'iron'),(19,43),(17,46),
                  (18,l*.36),(22,l*.39),(22,l*.48),(18,l*.53),(17,l-88),(21,l-75),
                  (22,l-68,'cane'),(23,l-62),(22,l-55),(18,l-47),(22,l-36),(23,l),(0,l)],
                  'elmLeg' if not index else 'stainLeg',14,d)
        a.disk(u*(r*.555)-Z*1,8,1.55,'stain',15)
        points.append(p+d*.43)
    a.tube(points,11,'tea',9,True)
    for j in range(15):
        a.disk(xy(j*tau/15)*(r-.7)-Z*25,2.8,2.1,'brass',9,xy(j*tau/15))
    a.finish()

def plank(a,m,x,y,w,d,t,n,front=False):
    """Gouges on the long edges, smooth shoulders blending into exposed fibres."""
    d=d*.5
    prev=None
    chips=[(U(-w*.46,w*.46),U(6,29),U(2,9)) for _ in range(4 if front else 1)]
    xs=[-w*.5,-w*.5+1,-w*.5+3]+[(i/n-.5)*(w-10) for i in range(n+1)]+[w*.5-3,w*.5-1,w*.5]
    for j,s in enumerate(xs):
        end=max(0,abs(s)-w*.5+3)*.67
        nick=max(depth*max(0,1-abs(s-xx)/ww) for xx,ww,depth in chips)*U(.65,1.26)
        q=U(2.2,3.9)
        dy=sin(s*.029)*.47+U(-.36,.36)
        l=-d+dy+end
        r=d-dy-end
        b=-t+U(-.3,.3)+end
        profile=[(l+q,b),(r-3,b),(r-.6,b+1),(r,b+3),(r,-3-end),
                 (r-1,-.8-end),(r-3,-end),(r-8,-end),
                 (l+15,-end),(l+q+nick,-end),(l+q*.32+nick*.8,-end-.8-.31*nick),
                 (l+nick*.24,-end-q-.96*nick),(l,-end-15),(l,b+q),(l+.74,b+1)]
        row=a.verts([(x+s,y+v,z) for v,z in profile])
        if prev is None:a.face(row[::-1],m,False)
        else:
            for k in range(len(row)):
                k2=(k+1)%len(row)
                c=m
                if k in (9,10) and nick>1.61:c=R.choice(['elm','tea','smoke'])
                if k==5 and R.random()<.07:c='tea'
                a.face([prev[k],prev[k2],row[k2],row[k]],c)
        prev=row
    a.face(row,m,False)

def abrasion(a,y,w,t,blue=False):
    # narrow glints of exposed substrate under the front lip.
    for j in range(49 if w>500 else 14):
        z=U(-t+4,-6)
        size=U(.53,1.83)
        x=U(-.46,.46)*w
        half=min(.49*w-abs(x),U(4,43))
        scar=[V((x+u*half,y-.77,z+u*.68+U(-.4,.4))) for u in (-1,-.56,.13,.6,1)]
        a.patch([[p-Z*d*size,p+Z*d*size] for p,d in zip(scar,[.05,.47,.65,.26,.025])],
                R.choice(['sun','crack','split' if blue else 'tea','stain']))
    for side in SIG:
        x=w*.5*side
        z=U(-t*.73,-t*.33)
        for k in range(2):
            a.tube([(x-side*4,y-.4,z),(x-side*22,y-.9,z+1),(x-side*44,y-1,z-1.2),
                    (x-side*U(48,79),y-U(.3,4.4),z-U(-1.4,3.3))],[1.43,1.18,.74,.12],
                    'split' if not k else 'crack',4)
            z+=2.5

def tie(a,x,y,z,r,dx,dy,m,wraps=5):
    # square lashings run down the same slope as the leg
    edges=[(-r+3,-r-1),(r-3,-r-1),(r,-r+.5),(r+1,-r+4),(r+1,r-4),(r,r-.5),(r-4,r+1),
           (-r+4,r+1),(-r,r-.5),(-r-1,r-4),(-r-1,-r+4),(-r,-r+.5)]
    for i in range(wraps):
        t=(i-(wraps-1)*.5)*3.92
        a.tube([(x+u+dx*t,y+v+dy*t,z+t+u*.04+U(-.57,.57)) for u,v in edges],
               2.12,m if i else 'flax',5,True)
    a.tube([(x-5,y-r-3,z+10),(x-4,y-r-4,z-10),(x+3,y-r-4,z-11),(x+5,y-r-4,z+10)],2.25,m,6)
    a.ball((x,y-r-5,z+6),(5,4,4),m,8,4)
    for j in SIG:
        a.tube([(x,y-r-6,z+7),(x+j*9,y-r-10,z+1),(x+j*14,y-r-7,z-17),(x+j*11,y-r-9,z-24)],
                (2,2,1.85,.7),m,5)
    for j in range(4):
        u=x+U(-r*.5,r*.5)
        a.tube([(u,y-r-.5,z+5),(u-2,y-r-1,z-7),(u+U(-7,3),y-r-U(1,7),z-U(23,42))],
                (1.42,1.72,.12),'split' if j%2 else 'cane',4)

def rail_wear(a,index,i,r,wx,dy,splay,h,t,dz):
    # Brushing feet abrade the arrises of the legs. The bottom fibres split
    # along the vertical grain, with a few old nails visible below the pegs.
    rng=random.Random(SEED+4*index+i+10)
    u=rng.uniform
    def point(x,z,shift):
        f=(-z-t)/(h-dz-t)
        return V((i*(wx+splay*f)+x,-dy-r-splay*f-shift,z))
    for k in range(14):
        z=u(-h+dz+18,-t-29)
        x=rng.choice(SIG)*(r-u(1.3,6))
        g=u(5,34);size=u(.52,2.43)
        rows=[]
        for j in range(6):
            v=j/5
            q=point(x+u(-1,1),max(-h+dz+4,z+g*(v-.45)),u(.31,.71))
            d=sin(pi*(.03+.94*v))*size*u(.7,1.25)
            rows.append([q-X*d,q+X*d])
        a.patch(rows,rng.choice(['elm','tea','split','smoke','sun']))
    for j in range(4):
        x=u(-r+2,r-2)
        z=-h+dz+4
        a.tube([point(x,z,.21),point(x+1,z+11,.21),point(x+.62,z+u(18,61),.14)],
               [u(1.08,2.01),1.15,.33],'crack',4)
    for j in range(6):
        x=u(-r+4,r-4)
        p=point(x,-h+dz+u(6,57),.13)
        a.ball(p,(u(.83,2.83),.59,u(.62,3.8)),rng.choice(['flax','iron','crack']),6,3)
    # Replacement corner strip under the stretcher of the painted stool
    if index==1 and i>0:
        for z in (-223,-262):
            a.disk(point(3,z,0),5.86,2.84,'iron',12,-Y)
            a.disk(point(3,z,2),2.73,2,'zinc',9,-Y)
        a.patch([[point(x,z,.57) for x in (-5,11)] for z in (-268,-215)],'brass')
    if index==-1:
        z=-148 if i==1 else -203
        for t0,mat in [(1,'crack'),(1.39,'elm'),(1.74,'stain')]:
            rows=[]
            for k in range(21):
                t1=k*tau/20
                x=7*cos(t1)
                offset=13*sin(t1)-x*.36
                rows.append([point(x*sz,z+offset*sz,.4) for sz in (t0-.13,t0+.07)])
            a.patch(rows,mat)
        a.ball(point(0,z,.25),(6.34,.43,11),'smoke',9,4)

def metalwork(par,x,y,z,sgn):
    b=Part('mending_strap',par)
    b.box((x-36*sgn,y-1,z),(69,3,24),'iron')
    b.box((x+1*sgn,y+24,z),(3,48,24),'iron')
    b.finish(.83)
    a=Part('screws',par)
    for t in [13,34,60]:
        p=V((x-t*sgn,y-2,z+U(-2,2)))
        a.disk(p,4.8,2.5,'zinc' if t==34 else 'brass',11,-Y)
        a.tube([p-Y*2.5-X*2.6-Z,p-Y*2.5+X*2.6+Z],.67,'pitch',4)
    for t in [11,36]:
        a.disk((x+1.4*sgn,y+t,z),4.9,3.3,'brass',11,sgn*X)
    a.finish()

def banding(e):
    b=Part('table_band',e)
    r=base.TABLE_E_D*500
    b.turn(O,[(r-3,-25),(r+2,-25),(r+2,-12),(r,-12)],'iron',84)
    b.ring((0,0,-26),r+1,1.6,'cane',84,5)
    for i in range(26):
        a=i*tau/26
        b.disk(xy(a)*(r+1)-18*Z,3.98,2.6,'brass',10,xy(a))
    for j in range(3):
        a=.39+tau*j/3
        d=xy(a)
        b.disk(d*160-Z,8,1.09,'stain',13)
        b.disk(d*225-Z*388,8,8,'iron',10,d)
        for i in range(8):
            z=-107-4.4*i
            u=Z.cross(d)
            ctr=d*(162-(z+37)*.1)+Z*z
            b.tube([ctr+d*x+u*y+Z*U(-.8,.8) for x,y in [(24,25),(-24,25),(-25,-24),(24,-25)]],
                   2.65,'flax' if i in (0,7) else 'cane',5,True)
    b.finish()

def undershelf(w):
    # Narrow removable board through two mortised rails. Space outside for knees.
    p=local(w,'clearing_shelf',(0,-24,-304))
    a=Part('notched',p)
    for i in SIG:
        a.box((i*367,23,-36),(28,318,38),'tea')
    for j in range(4):
        a.box((U(-3,3),-84+j*56,-9),(703,52,18),'elm' if j in (0,2) else 'smoke',U(-.002,.002))
    a.box((0,108,11),(661,14,39),'tea')
    a.finish(1.6)
    a=Part('shelf_nails',p)
    for i in SIG:
        for j in range(4):
            a.disk((i*338,-84+j*56,-1.2),4,2,'iron',10)
        a.disk((i*367,-131,-36),6,5,'zinc',12,-Y)
    a.finish()
    # A thin stack of saucers and a dented washbasin.
    a=Part('stack',p)
    for i in range(N_SPARE_DISHES):
        ctr=V((-41+1.6*i+U(-1,1),-31+U(-3,3),i*11.6))
        band='blue' if i==4 else 'dark'
        a.turn(ctr,[(0,3),(27,3,'shard'),(28,0,'shard'),(33,0),(35,5),
                  (48,9),(66,21,band),(75,25,band),(75,28),(71,29),(62,25),(45,14),(35,10),(0,8)],
               'jade' if i==1 else 'bone',32,axis=Z+X*(.006*i))
    ctr=V((-222,6,0))
    a.turn(ctr,[(0,2),(59,0),(67,1),(78,9),(86,22),(91,51),(94,56,'dark'),(99,58,'dark'),
                (99,62,'dark'),(97,65),(93,63),(89,58),(84,24),(75,11),(62,5),(0,5)],'enamel',40,
                warp=lambda i,t,r,h:(r+sin(t*5)*.63,h+sin(t*4)*1.38*(i>4)))
    for side in SIG:
        a.tube([ctr+V((side*(86+23*sin(t)),31*cos(t),42+6*sin(t))) for t in [j*pi/14 for j in range(15)]],
               3,'iron',7)
    a.finish()
    # Small bamboo box for flatware with a tin sleeve on one corner and a lid not quite on.
    t=local(p,'box',(182,-2,0),-.053)
    b=Part('box',t)
    b.box((0,0,6),(246,155,12),'tea')
    for side in SIG:
        b.box((0,side*74,44),(246,9,76),'sun')
        b.box((side*119,0,44),(8,142,76),'elm')
    b.box((11,-6,87),(254,155,10),'elm',-.077)
    b.box((14,-2,94),(54,14,8),'tea',-.077)
    b.finish(1.73)
    a=Part('straps',t)
    for side in SIG:
        x=side*99
        a.box((x,-79,43),(14,2,77),'iron')
        for h in (14,69):
            a.disk((x,-80,h),3,1.8,'brass',10,-Y)
    a.disk((-15,-77,61),7,9,'brass',15,-Y)
    a.tube([(-15+18*cos(t),-86,42+18*sin(t)) for t in [j*tau/22 for j in range(22)]],2,'zinc',6,True)
    a.finish()



# West chopstick crock and loose pairs ------------------------------------

def sticks():
    p=root('chopstick_cup',base.CHOP_CUP)
    b=Part('crock',p)
    b.turn(O,[(0,2),(39,0),(44,0),(46,4),(47,14,'blue'),(47,17),(51,114,'blue'),(51,118),
              (51,123,'blue'),(52,125),(52,128),(50,130),(47,129),(46,126),(41,13),(0,13)],'bone',56)
    b.finish()
    clinging(p,[(4,46),(17,47),(114,51),(129,52)],CROCK_SEED,24,[(-1.11,-13,121,9),(-2.18,24,106,7)])
    crock_art(p)
    chopsticks(p)

def crock_art(par):
    a=Part('cobalt_spray',par)
    c=Painter(a,[(47,17),(51,114)],50,-.12)
    for shift in (0,-136):
        for pts in [[(-43,29),(-23,47),(-10,71),(-6,98)], [(-30,30),(-5,43),(20,57),(33,70)]]:
            for k,(p,q) in enumerate(zip(pts,pts[1:])):
                c.stroke('blue',(p[0]+shift,p[1]),(q[0]+shift,q[1]),4.1-k,.28,.19,.4,7)
                c.dot('blue',(q[0]+shift,q[1]),2.1-k*.32,.52)
        for px,py,ang in [(-21,48,2.5),(-10,71,2.29),(-7,89,.62),(22,57,1.33),(-5,43,-.12)]:
            px+=shift
            for j in range(5):
                d=ang+(j-2)*.41+U(-.14,.14);l=U(13,27)
                c.leaf((px,py),(px+cos(d)*l,py+sin(d)*l),'blue' if j!=3 else 'indigo',U(-2.8,2.8),U(2.1,5.3))
        c.flower((29+shift,78),9.5,['cerise','wine'],5)
        c.flower((42+shift,68),6,['cerise'],5)
        for i in range(5):
            c.dot('wine',(shift+U(29,54),U(67,91)),U(.74,1.6))
    for j in range(26):
        t=j*tau/26
        c.yaw=t
        c.stroke('indigo',(-4,26),(0,21),1.75,-1,.3,.52,4)
        c.stroke('blue',(0,21),(4,26),1.8,1,.3,.52,4)
    a.finish()

def chopsticks(par):
    a=Part('bamboo_fan',par)
    for i in range(N_CROCK_STICKS):
        front=i<16
        ang=-.49+tau*(i if front else i-16)/(16 if front else 9)+U(-.05,.05)
        start=xy(ang)*((17+U(-1,1)) if front else 8)+Z*13
        ht=U(229,294)
        head=xy(ang+U(-.085,.085))*((42.1-17)*(ht-13)/115+17 if front else U(23,58))+Z*ht
        if i==0:
            start=xy(ang)*2+Z*13
            head=V((88,-53,310))
        elif i in (4,6,10,13):
            head.z+=13
        if i==16:
            start=V((-3.74,-1,13))
            head=V((19,-24,296))
        # A loose pair leans along the front rim.
        if i==14:head=V((9,-69,255))
        if i==4:head=V((49,54,281))
        if i==9:head=V((-78,-4,274))
        # A few inserted the wrong way round, a short pair, and old stained hardwood.
        if i==12:head=V((-48,-68,307))
        if i==13:head=V((-15,-61,219))
        if i==11:head=V((-51,-45,263))
        if i==23:head=V((-28,-51,280))
        if i==6:head=V((-27,67,272))
        if i==20:head=V((-31,38,249))
        d=head-start
        r=U(3.35,3.92)
        m='reed'+str(R.choice([0,0,1,1,1,2,3,3,4]))
        stripe=R.choice(['cerise','pitch','dark'])
        style=i in (2,3,7,10,14,17,21,24)
        if i in (5,8,15,20):m='reed4'
        if i in (9,13,22):m='reed2'
        if i in (6,11,15,18,23):
            bamboo(a,head,-d,r*.87,m,None,False,True)
        else:
            bamboo(a,start,d,r,m,stripe if style else 'wine' if i==12 else None,i%3!=0,i%4==2 or i==12)
    a.finish()

def bamboo(a,start,d,r,m,stripe=None,square=False,old=False):
    # The handle section approaches a softened square. Small nicks expose the core.
    h=d.length
    axis=d.normalized()
    profile=[(0,0,'reed4'),(1.72,.15,'reed4'),(2.12,.77,'reed4'),
             (2.26,17,'reed4'),(2.39,39,'reed2'),(2.53,58),(2.93,112),(r-.27,h-81)]
    if stripe:
        profile.extend([(r,h-46,stripe),(r,h-43),(r,h-40,stripe),(r,h-37,'brass'),(r,h-35,stripe),
                        (r,h-34),(r,h-29,stripe),(r,h-5,'reed3'),(r,h-4)])
    profile.extend([(r,h-1.4,'reed0'),(r*.89,h-.21,'reed1'),(r*.75,h,'reed1'),(0,h)])
    def warp(j,t,q,z):
        phase=math.atan2(d.y,d.x)
        k=max(0,min(1,(z-90)/90)) if square else 0
        gain=(abs(cos(t+phase))**5+abs(sin(t+phase))**5)**(-.2)
        lean=.46*sin(t*2+phase)*max(0,1-(h-z)/3)
        return q*(1+(gain*.91-1)*k),z+lean
    a.turn(start,profile,m,16 if square else 11,axis,warp)
    if old and d.z<0:
        # Frayed, split eating ends, a little black soy up the fibres.
        for j in range(3):
            u=xy(j*2.1)
            a.tube([start+u*1.6-axis*1.6,start+axis*4+u*2,start+axis*19+2.3*u,
                    start+axis*27+u*2.3],[.32,.75,.63,.19],'oyster' if j else 'split',4)
    if old:
        u=axis.orthogonal().normalized()
        v=axis.cross(u)
        for j in range(3):
            t=d.y+j*2.09
            n=u*cos(t)+v*sin(t)
            long=h-11-4*sin(t)
            a.tube([start+axis*(long-21)+n*(r-.36),start+axis*(long-8)+n*r,
                    start+axis*long+n*(r+.23),start+axis*(long+6)+n*(r+.42)],
                   (.28,.47,.49,.23),'reed1' if j%2 else 'reed2',4)
        a.ball(start+axis*(h-48)-Y*r,(1.18,1.21,1.86),'rain',7,4)

def crossed(par,x,y,ang):
    b=Part('crossed',par)
    for side in SIG:
        d=xy(ang+side*U(.115,.32))
        l=U(106,118)
        wood='reed'+str(R.randrange(5))
        if side<0:
            start=V((x,y,2.12))-d*l
            end=V((x,y,3.85))+d*l
        else:
            start=V((x,y,2.12))-d*l
            end=V((x,y,16.12))+d*l
        bamboo(b,start,end-start,3.79,wood,'cerise' if side>0 else None,side>0,side<0)
    b.finish()



# Tea and condiments ------------------------------------------------------

def service(w,e):
    tables=(w,e)
    teapot(w,-276,83)
    for i,(n,x,y) in enumerate(CUPS):
        teacup(tables[n],x,y,i,i in (2,3))
    for n,*args in BOTTLES:
        vinegar(tables[n],*args)
    for i,(n,x,y,m,h) in enumerate(JARS):
        condiment(tables[n],x,y,m,h,i)
    for n,*args in DISHES:
        saucer(tables[n],*args)
    R.seed(PAIR_SEED)
    for n,*args in CROSSED:
        crossed(tables[n],*args)

def teapot(par,x,y):
    pot=local(par,'old_tea',(x,y,0),-.28)
    clinging(pot,[(9,65),(23,74),(42,77),(74,76),(95,73),(107,67)],POT_SEED,33,[(-.83,9,98,19)])
    pot_art(pot)
    tea_string(pot)
    b=Part('kettle',pot)
    damaged(b,O,[(0,4),(42,2,'iron'),(47,0,'iron'),(53,0),(57,3),(65,9),(74,23),(77,42),
        (76,74),(73,95),(67,107,'dark'),(63,111),(54,115),(50,118),(50,123,'dark'),
        (51,125,'dark'),(51,128,'dark'),(47,129),(45,127),(44,115),(0,115)],
        'enamel',72,-1.54,range(14,19))
    b.turn((-2,1,128),[(0,-4),(42,-4),(47,0,'dark'),(49,2),(48,4),(42,6),(33,12),(14,15),
                       (9,17,'pitch'),(8,22,'pitch'),(14,24,'pitch'),(15,30,'pitch'),(11,33,'pitch'),(0,34)],'celadon',56)
    # Tapered swan neck with open lip.
    pts=[(-57,0,41),(-74,0,49),(-88,0,60),(-94,0,72),(-98,0,92),(-106,0,109),(-119,0,119),(-127,0,123)]
    b.tube(pts,[30,27,23,19,15,11.5,10.6,12],'enamel',24)
    d=V((-8,0,4)).normalized()
    b.disk(pts[-1],12.6,3,'dark',28,d)
    b.disk(V(pts[-1])+d*2.9,9.4,.4,'pitch',24,d)
    for side in SIG:
        b.ball((side*68,0,99),(13,12,18),'dark',14,8)
        b.disk((side*74,-14,103),6,28,'brass',16,Y)
    for dy in (-8,8):
        b.tube([(81*cos(a),dy,104+122*sin(a)) for a in [i*pi/36 for i in range(37)]],2.45,'iron',8)
    b.tube([(82*cos(a),0,104+122*sin(a)) for a in [pi*(.278+i*.444/24) for i in range(25)]],10,'cane',14)
    for i in range(27):
        u=pi*(.285+i*.43/26)
        b.tube([(82*cos(u)+10*cos(v)*cos(u),10.7*sin(v),104+122*sin(u)+10*cos(v)*sin(u))
            for v in [j*tau/12 for j in range(12)]],1.54,'hemp' if i%4 else 'flax',5,True)
    b.finish()

def pot_art(par):
    a=Part('transfer',par)
    c=Painter(a,[(65,9),(74,23),(77,42),(76,74),(73,95),(67,107)],76,.28)
    for p,q,r in [((-56,33),(49,62),-5),((-39,39),(-15,82),-6),((-13,44),(49,79),8)]:
        c.stroke('dark',p,q,2.45,r,.27,.56,16)
    for p,ang in [((-31,42),2.7),((-23,56),1.98),((-5,46),-.58),((23,51),-.1),((34,63),.77),((17,68),1.09)]:
        for j in range(3):
            d=ang+(j-1)*.65;l=U(17,24)
            c.leaf(p,(p[0]+l*cos(d),p[1]+l*sin(d)),('leaf','dark','green')[j],U(-2,2),U(5,9))
    c.flower((3,63),23,['petal','wine','cerise','wine'],12)
    c.flower((3,63),12,['wine','cerise','petal'],7,'filter')
    c.flower((45,77),11,['petal','cerise'],6)
    c.flower((-28,76),8,['filter','wine'],6)
    for i in range(9):
        x=R.choice([-84,-62,46,92])+U(-8,8)
        c.stroke('tea_stain',(x,104),(x+U(-1,1),U(79,102)),U(.68,1.24),.54,.24,.62,6)
    # tea under the spout
    for x in (-119,-116,-115,-112,93):
        c.stroke('tea_stain',(x,55),(x+4,U(13,32)),U(.9,3.6),-.61,.35,.7,10)
    a.finish()

def teacup(par,x,y,i,side=False):
    r=(38,32,34,37,33)[i]
    h=(53,45,49,47,52)[i]
    blue=('dark','blue','cerise','blue','dark')[i]
    mat=('bone','celadon','bone','bone','jade')[i]
    a=Part('tea_cup',par)
    section=[(0,3),(r*.54,2,'shard'),(r*.54,0,'shard'),(r*.66,0),(r*.68,4),
             (r*.77,6),(r*.88,h*.31),(r*.94,h*.66,blue),(r*.96,h*.71),
             (r-.6,h-6,blue),(r,h-3),(r,h-1),(r-1,h),(r-2,h),(r-3,h-1),
             (r-3,h-5),(r-4,h*.65),(r-7,13),(r-10,9),(0,8)]
    damaged(a,O,section,mat,48,(-1.92,.41,-.79,2.53,-2.1)[i],range(10,15),2.72)
    cup_art(a,r,h,i)
    if not side:
        q=(.58,.32,.5,.65,.19)[i]
        a.disk((0,0,h*q-1),r-4.5-(1-q)*3,1.4,'tea_liquid',36)
    if side:
        # Pooled dregs trapped just behind the lip.
        a.patch([[xy(t)*(r-u-.6*sin(4*t))+Z*(z+sin(t*6)) for t in [j*.052 for j in range(-11,12)]]
                 for u,z in [(7,12),(5.6,22),(4.5,31),(3.5,h-6),(2.4,h-1)]],'tea_stain')
        for j in range(5):
            t=.16*j-.44
            a.tube([xy(t)*(r-u)+Z*z for u,z in [(6,17),(5.1,26),(4,34),(3.3,h-5),(2,h)]],
                   [.38,1.33,1.75,1.23,.81],'tea_liquid',5)
    ob=a.finish()
    ob.location=p3((x,y,0))
    if side:
        ob.rotation_euler=(0,pi/2-.223,-.82 if i==2 else -3.43)
        ob.location.z=.001*(-min((ob.rotation_euler.to_matrix()@p).z for p in a.v)*1000-.1)

def cup_art(a,r,h,i):
    p=Painter(a,[(r*.77,6),(r*.88,h*.31),(r*.94,h*.66)],r,.07)
    if i in (1,3):
        if i==3:p.yaw+=2.43
        for x in range(-70,78,16):
            p.leaf((x,16),(x+7,25),'blue',1,3.1)
            p.leaf((x,16),(x+1,24),'indigo',-.7,2.3)
            p.dot('blue',(x+9,19),1)
    elif i in (0,4):
        p.stroke('dark',(-45,15),(35,23),1.46,3,.18,.57,18)
        for j in range(-3,4):
            x=j*14
            p.leaf((x,21),(x+U(5,10),28),'dark',1.3,3.85)
            p.leaf((x,21),(x+7,15),'leaf',.62,3.5)
            if j%2==0:p.flower((x-4,25),5.6,['cerise','wine'],5)
    else:
        for x in range(-73,80,13):
            p.stroke('cerise',(x,16),(x+8,28),1.3,1,.34,.62,5)
            p.dot('wine',(x+8,17),1.32,.65)
    # Wick stains and a crescent of dried tea inside the rim.
    t=U(.1,2.51)
    a.tube([xy(t+j*.106)*(r-3.7)+Z*(h-8+U(-.62,.62)) for j in range(18)],.65,'tea_stain',4)
    if i==2:
        a.tube([xy(-.27+j*.11)*(r-5)+Z*(h-15+sin(j*.6)) for j in range(23)],.85,'tea_stain',5)
        a.tube([xy(-.18)*(r-4.7)+Z*(h-14),xy(-.21)*(r-3.7)+Z*(h-8),
                xy(-.19)*(r-3.2)+Z*(h-2)],(1.4,1.53,.63),'tea_liquid',5)

def vinegar(par,x,y,m,ang):
    obj=local(par,'rice_vinegar',(x,y,0),ang)
    label(obj)
    if m=='soy':seal_strip(obj)
    if m=='soy':clinging(obj,[(15,35),(116,35),(123,34),(133,30),(140,21)],VINEGAR_SEED,17,[(-1.76,31,127,19)])
    b=Part('bottle',obj)
    b.turn(O,[(0,4),(22,4),(27,0),(32,0),(35,3),(36,11),(36,15),(35,16),(35,114),
              (34,123),(30,133),(21,140),(15,148),(13,157),(12,193),(15,195),(15,201),
              (12,202),(13,207),(14,208),(14,212),(11,214),(9,214),(8,209),(8,185),(0,185)],m,48)
    b.turn(O,[(0,206),(8,207),(10,223),(11,227),(9,229),(0,229)],'cane',22)
    b.ring((0,0,190),13,1.6,'cerise')
    # water-worn patch of a paper label
    b.patch([[(35.32*sin(a),-35.32*cos(a),z+sin(a)*4+U(-1.3,1.3))
             for a in [j*.116 for j in range(-11,12)]] for z in [40,44,91,93]],'old_paper')
    for z in [46,86]:
        b.patch([[(35.6*sin(a),-35.6*cos(a),v+sin(a)*4)
                 for a in [j*.115 for j in range(-10,11)]] for v in [z,z+2.5]],'cerise')
    b.finish()

def label(obj):
    """Weathered two-ink rice field vignette, unlettered."""
    a=Part('rice_fields',obj)
    p=Painter(a,[(35,16),(35,114)],35)
    p.dot('petal',(13,73),7.7,.74)
    # ink silhouette of two ranges and a skiff
    for f in range(2):
        profile=[(-39+i*2.6,60+f*4+4*sin(.23*i+1.7*f)+U(-1.3,1.3)+6*sin(i*.56+f)) for i in range(31)]
        a.patch([[p.surface(x,53+sin(x*.03)*4,.72-.07*f),p.surface(x,z,.72-.07*f)] for x,z in profile],
                'faded' if f else 'newsgray',False,False)
    for j in range(19):
        x=U(-34,26);h=U(52,57)+sin(x*.03)*4
        p.stroke('cerise' if j%3 else 'print',(x,h),(x+U(3,11),h+.37),U(.38,1.15),-.2,.5,.91,4)
    p.stroke('print',(-19,59),(-1,60),2.62,-1,.75,1.1,6)
    p.stroke('print',(-12,59),(-9,72),1,.38,.5,1.1,5)
    p.stroke('cerise',(-7,60),(-8,71),5.8,.84,.67,1.12,6)
    for j in range(10):
        x=U(-35,36);h=U(52,81)
        p.stroke('old_paper',(x-1,h+3),(x+1,h-1),U(.4,3),1,.6,1.25,5)
    # exposed adhesive and peel curling on left edge
    a.patch([[xy(-2.82-.06*i)*(35.7+1.12*i)+Z*(z+.12*i) for i in range(5)] for z in (42,54,67,79,86)],'old_paper')
    a.ring((0,0,166),13,1.26,'hemp',24,6)
    a.ring((0,0,170),13,1.39,'flax',23,6)
    a.tube([(-4,-14,168),(-3,-15,166),(-4,-17,144),(-10,-23,138)],1.31,'flax',6)
    a.tube([(-2,-12,168),(6,-14,159),(13,-18,149)],1.48,'hemp',6)
    for j in range(9):
        c=U(-2.33,-.91)
        a.tube([xy(c)*35+Z*111,xy(c)*35.2+Z*104,xy(c)*35+Z*U(94,102)],[.5,.97,.26],'oyster',5)
    a.finish()

def condiment(par,x,y,m,h,i):
    b=Part('condiments',par)
    p=V((x,y,0))
    r=U(37,43)
    band=('wine','blue','pitch','dark')[i]
    if i==3:spice_pattern(par,x,y,r,h)
    b.turn(p,[(0,1),(r-10,0,'shard'),(r-6,0),(r-3,4),(r,22),(r+1,h*.67),(r-3,h-11),
            (r-6,h-5,band),(r-2,h-3,band),(r-2,h),(r-7,h+1),(r-9,h-2),(r-9,h-8),(0,h-9)],m,36)
    if i in (0,3):
        b.turn(p+V((-2,-1,h)),[(0,0),(r-3,0,band),(r-2,3),(r-4,6),(10,10),(7,14,band),(9,19,band),(0,21)],m,36)
    else:
        b.disk(p+Z*(h-8),r-8,3,'chilli' if i==1 else 'oyster',32)
        if i==1:relish(b,p,r,h)
        b.tube([p+V((14,0,h-6)),p+V((36,2,h+22)),p+V((62,5,h+52))],[3,2.5,5],'hemp',8)
    b.finish()

def spice_pattern(par,x,y,r,h):
    obj=local(par,'porcelain_jar',(x,y,0),-.67)
    a=Part('plum',obj)
    p=Painter(a,[(r,22),(r+1,h*.67),(r-3,h-11)],r)
    p.stroke('dark',(-46,31),(27,57),2.32,-.4,.51,.83,18)
    p.stroke('dark',(-24,39),(-8,62),1.75,-2,.56,.76,12)
    for j in range(6):
        x=j*15-36
        p.leaf((x,38+.28*x),(x+8,28+.28*x),'dark',2,4)
        p.leaf((x,38+.28*x),(x+7,50+.28*x),'leaf',-1,4)
    for x,y,n in [(-25,41,8),(8,51,11),(-6,61,6)]:
        p.flower((x,y),n,['cerise','wine','petal'],5)
    a.ring((0,0,18),r-.39,1.38,'dark')
    a.finish()

def relish(b,p,r,h):
    for j in range(32):
        ang=U(0,tau)
        at=p+xy(ang)*U(3,r-13)+Z*(h-4)
        b.ball(at,(U(1,3),U(1,4),U(1.2,2.3)),R.choice(['chilli','cerise','pickle','filter']),7,4)
    for j in range(4):
        t=-1.3+j*.067
        b.tube([p+xy(t)*(r-8)+Z*(h-4),p+xy(t)*(r-7)+Z*(h+.5),p+xy(t)*(r-2)+Z*h,
                p+xy(t)*(r-2)+Z*(h-3),p+xy(t)*(r-5)+Z*(h-6),p+xy(t)*(r-3.5)+Z*(h-11),
                p+xy(t-.03)*r+Z*(h-U(14,28))],(1.5,1.67,1.56,1.41,1.31,1.76,.76),'chilli',6)

def toothpicks(w):
    par=local(w,'picks',(134,244,0),-.31)
    a=Part('salt_glass',par)
    a.turn(O,[(0,1),(17,0),(20,1),(21,6),(21,48,'brass'),(22,51),(22,54),(20,56),
              (18,53),(17,9),(0,9)],'bottle_glass',32)
    for j in range(10):
        p=xy(j*tau/10)*21
        a.tube([p+Z*9,p+Z*14,p+Z*42,p+Z*47],(.5,1.68,1.68,.55),'bottle_glass',6)
    for j in range(N_TOOTHPICKS):
        r=U(.4,1)
        ang=j*2.4
        start=xy(ang)*r*10+Z*10
        d=xy(ang)*r*12+Z*U(62,78)
        a.tube([start,start+d*.88,start+d],(1.16,1.28,.13),'hemp' if j%4 else 'cane',5)
    a.finish()



# Clearing up -------------------------------------------------------------

def leftovers(w,e):
    ashtray(w)
    scraps(w,e)
    spills(w,e)
    newspaper(w)
    for args in RECEIPTS:receipt(w,*args)
    change(w)
    beads(w,e)

def ashtray(w):
    par=local(w,'last_smoke',(-108,-219,0),.28)
    b=Part('ashtray',par)
    def dents(j,a,r,h):
        return (r+.3*sin(6*a),h-min(1,max(0,(h-15)/8))*6*max(0,1-abs(sin(2*a))*4.2))
    b.turn(O,[(0,0),(41,0),(49,3),(55,15),(56,21,'dark'),(55,26,'dark'),(51,27),(46,25),
              (43,21),(42,12),(37,8),(32,7),(0,6)],'enamel',88,warp=dents)
    b.tube([(-23,-49,13),(-22,-51,17),(-25,-49,20),(-24,-50,25),(-21,-45,27),(-17,-41,24)],.8,'pitch',5)
    pool(b,(-7,-2,6.9),34,29,'ash')
    for i in range(N_BUTTS):
        if i==0: p=V((42,1,24)); ang=.075; pitch=.18
        elif i==1:p=V((-11,-72,4));ang=-1.9;pitch=0
        else:
            x,y,z,ang,pitch=[(-25,2,12,1.31,.07),(-6,18,12,.33,.12),
                     (15,-21,12,3.56,-.13),(-13,-17,12,5.03,.27),(19,8,12,4.89,-.14),
                     (1,-4,12,2.1,.04),(-13,-7,19,.95,.06),(6,13,20,2.25,.13),
                     (19,-4,19,.57,-.04),(-13,22,19,2.62,.11),(-4,-16,24,3.27,.12)][i-2]
            p=V((x,y,z))
        d=(xy(ang)+Z*pitch).normalized()
        b.turn(p,[(0,-11,'pitch'),(3,-11,'ash'),(4.2,-9,'crack'),(4,-7,'crack'),
                  (3.9,-5,'old_paper'),(4,1),(4.1,1.3),(4.1,2.7,'paper'),(4.1,3.4),
                  (4,U(14,18),'old_paper'),(0,16)],'filter',11,d,
                  warp=lambda j,a,r,h:(r*U(.87,1.03),h+U(-1.5,1.5) if j<5 else h))
        if i<7:
            t=i*.88+.47
            b.tube([xy(t+u*.03)*r+Z*z for u,(r,z) in enumerate([(48,25.8),(51,27.3),(54,26),(55.6,22)])],
                   [.65,1.8,1.4,.3],'umber',6)
    for i in range(48):
        pos=xy(U(0,tau))*U(12,39)
        b.ball(pos+Z*U(7.6,9.2),(U(1.6,3),U(1.8,3.4),U(.8,2.9)),R.choice(['ash','crack','print']),6,3)
    for i in range(42):
        pos=xy(U(0,tau))*U(58,83)
        if pos.x<-69:continue
        b.ball(pos+Z*.55,(U(.61,2.65),U(.55,1.96),U(.47,1.3)),R.choice(['ash','crack','paper']),6,3)
    b.finish()

def saucer(par,x,y,mat,trim,angle=None):
    b=Part('spent',par)
    damaged(b,(x,y,0),[(0,4),(30,2,'shard'),(31,0,'shard'),(36,0),(37,4),(42,7),(54,11),(63,17),
            (72,24,trim),(78,27,trim),(79,30),(77,31),(72,30),(63,24),(54,17),(38,11),(25,9),(0,9)],
            mat,72,U(4.1,5.6),range(9,12))
    b.disk((x,y,9),35,1.7,'oyster',36)
    b.finish()
    if angle is not None:
        spoon=craft.spoon('SEATS_ladle',p3((x,y,13.46)),.148,M['bone'],COL,angle)
        spoon.parent=par
        spoon.rotation_euler.rotate_axis('Y',-.061)
        spoon.modifiers.remove(spoon.modifiers[-1])

def pool(b,p,rx,ry,m,ang=0,noise=.22,n=32):
    x=xy(ang);y=Z.cross(x)
    perimeter=[]
    for i in range(n):
        a=i*tau/n
        scale=1+noise*(sin(3*a)*.36+sin(7*a+.3)*.43+U(-.4,.4))
        perimeter.append((rx*cos(a)*x+ry*sin(a)*y)*scale)
    b.patch([[V(p)+d*.98 for d in perimeter],[V(p)+d+Z*.28 for d in perimeter],
             [V(p)+d*.90+Z*.63 for d in perimeter],[V(p)+Z*.62]],m,True)

def scraps(w,e):
    groups=[(w,(4,-80,11),33),(w,(210,121,11),32),(e,(28,-147,11),32),
            (w,(185,-215,.75),28),(w,(-167,-56,0),57),(e,(-114,-160,0),33)]
    a=Part('remnants',w);b=Part('bits',e)
    for i in range(N_SCRAPS):
        par,q,r=groups[i%len(groups)]
        m=a if par==w else b
        p=V(q)+xy(U(0,tau))*U(.32*r,r)
        if i%6 in (0,1):
            ang=(-.095,.58)[i%6]+(-1 if i%2==0 else 1)*pi/2+U(-.63,.63)
            p=V(q)+xy(ang)*U(28,40)+Z*1.4
        kind=R.choice(['chilli','pickle','leaf','stem','chartreuse','bone'])
        if kind=='chartreuse':
            m.ring(p+Z*1.2,U(2,4),1.38,kind,11,5)
        elif kind=='leaf':
            m.patch([[p+V((j*3.6,k*(3-.5*j*j),1+sin(j)*.7+abs(k)*1.6))
                    for k in (1,0,-1)] for j in range(-2,3)],kind)
        else:
            m.ball(p+Z*1.4,(U(2,6),U(1.7,3.6),U(1.3,2.7)),kind,7,4)
    # Snap on a hollow stem and two fading leaves
    p=V((-167,-46,4))
    a.tube([p+V((x,8*sin(x*.03),.5*sin(x*.07))) for x in range(-45,40,7)],4.2,'stem',10)
    a.tube([p+V((34,6,0)),p+V((46,3,-.6))],[4.4,4],'chartreuse',10)
    for j in range(5):
        d=V((0,cos(j*1.26)*3,sin(j*1.26)*3))
        a.tube([p+V((44,3,0))+d,p+V((U(46,51),3,0))+d],[1.43,.51],'stem',5)
    a.finish();b.finish()

def residue(w):
    # A pinched sliver of wrapper caught on a plate rim, and shreds of pickled mustard.
    a=Part('last_bite',w)
    ctr=V((4,-80,0))
    def basepoint(t):
        r,z=[(38,11),(46,14.5),(54,17.5),(64,24.7),(72,30.7),(78,31.6),(80,27),(81,19),(80,14)][t]
        return ctr+xy(-2.175+.037*sin(t*2.5))*r+Z*z
    for n in range(2):
        rows=[]
        for j in range(9):
            v=basepoint(j)
            side=xy(-2.175+pi/2)
            normal=Z if j<4 else xy(-2.175)*.74+Z*.59
            rows.append([v+side*u*(9+3*sin(j*3.2))+
                         normal*(1.06*n+abs(u)*4+2*sin(6*u+1.6*j)) for u in (-1,-.75,-.53,-.18,.05,.27,.42,.78,1)])
        a.patch(rows,'skin' if n else 'pith')
    for j in range(4):
        q=basepoint(5)-Z*2.1+xy(-.6)*U(-7,6)
        a.tube([q,q+V((0,-5,2)),q+V((0,-7,-3)),q+V((2,-6,-7))],
               (1.3,1.62,1.71,.52),'chilli' if j==2 else 'pickle',5)
    for j in range(3):
        p=basepoint(3)+Z*(3+j)
        a.ring(p+V((U(-7,7),U(-4,4),0)),3.5,1.24,'chartreuse',12,5)
    # Sticky streaks on the waiting utensils
    for x,y,ang in [(4,-80,-.095),(210,121,.58)]:
        d=xy(ang);side=Z.cross(d)
        for i in range(6):
            u=U(48,94)
            q=V((x,y,13.46+(u-34)*.364+.061*u+3.5))+u*d-side*6.5
            a.ball(q,(U(.47,1.66),1.04,U(.6,1.54)),'rain' if i%2 else 'tea_liquid',7,4)
        c=V((x,y,14))
        pool(a,c,18,9,'tea_liquid',ang,.12,17)
        a.ball(c+Z*2,(3.61,2.43,2.34),'chilli',8,4)
    # discarded stems and red pepper by the mouth of the chopstick cup
    for j in range(12):
        p=V((U(234,314),U(-93,-61),1.46))
        d=xy(U(0,tau))
        a.tube([p,p+4*d,p+8*d+Z*2,p+10*d+Z*U(2,6)],
                (1.04,1.85,1.73,.61),R.choice(['pickle','leaf','chilli']),6)
    a.finish()

def spills(w,e):
    a=Part('tea_marks',w);b=Part('dregs',e)
    pool(a,(187,-176,.04),42,24,'tea_liquid',-.83,.33)
    pool(a,(217,-184,.09),29,10,'tea_liquid',-.14,.3)
    for i in range(N_RINGS):
        p,part=(V((U(-377,370),U(-292,290),.07)),a) if i<14 else (xy(U(0,tau))*U(45,230)+Z*.07,b)
        r=U(19,37);ang=U(0,tau);length=U(.71,6.21)
        rows=[]
        for j in range(33):
            point=xy(ang+j*length/32)
            d=U(.2,3.8)*(.4+.6*sin(j*pi/32))
            rows.append([p+point*(r+dr)+dz*Z for dr,dz in [(d,0),(.6*d,.26),(-d,.01)]])
        part.patch(rows,'tea_liquid' if i%3 else 'oyster')
    for x,y,ang in SAUCE_TRACKS:
        p=V((x,y,.08))
        for k in range(8):
            r=U(1.8,3.9)*(1.4-k*.14)
            p=p+xy(ang+U(-.44,.44))*U(4,13)
            pool(a,p,r*2.4,r,'chilli' if x>200 else 'oyster',ang,.37,11)
    a.finish();b.finish()

def carrier(e):
    # Two-storey aluminium rice tin. Rolled lips, strap hinges, folded top bail.
    p=local(e,'rice_tin',(169,110,0),-.58)
    a=Part('stepped_tin',p)
    for i in range(2):
        a.turn((0,0,i*62),[(0,1.3),(52,1.3),(56,0),(62,0),(66,4),(67,13),
               (68,44),(68.5,47,'zinc'),(69,50),(68,53),(68,58,'zinc'),(72,59,'zinc'),
               (72,62,'zinc'),(70,63),(63,63),(0,64)],'aluminium' if i else 'grey_tin',46,
               warp=lambda j,t,r,z:(r+.42*sin(3*t+z*.09)+.54*sin(7*t),z+.4*sin(2*t) if j>4 else z))
    a.turn((0,0,123),[(0,0),(66,0),(70,-3,'iron'),(72,-2,'dark'),(72,4),(70,9),(65,12),
                 (57,12),(53,10),(41,10),(33,13),(0,13)],'bottlecap',44)
    for i in SIG:
        a.disk((i*31,0,135),9,6,'iron',12)
        a.disk((i*31,-6,140),4,11,'zinc',11,Y)
        a.disk((0,69*i,111),8,6,'iron',14,i*Y)
        a.disk((0,73*i,111),5,4,'zinc',12,i*Y)
        a.tube([(0,73*i,111),(0,74*i,145),(0,70*i,150),(0,60*i,154),(0,29*i,154)],2.3,'zinc',8)
        a.tube([(i*70,0,24),(i*73,0,28),(i*73,0,117),(i*71,0,137),(i*67,0,141),(i*42,0,143)],3.3,'iron',7)
        for z in (19,81):a.disk((i*67,0,z),8,4,'brass',13,i*X)
    a.tube([(-31,0,141),(-30,26,148),(-25,31,149),(26,31,149),(31,26,148),(31,0,141)],2.7,'zinc',7)
    a.tube([(0,-36,154),(0,-31,154),(0,31,154),(0,36,154)],(5,8,8,5),'pitch',9)
    for z in (65,71):a.ring((0,0,z),67,1.72,'cerise',38,5)
    a.finish()
    b=Part('spring_clip',p)
    for i in SIG:
        b.box((i*69,0,19),(4,18,24),'iron')
        b.box((i*72,0,74),(4,14,42),'zinc')
        b.box((i*72,0,86),(7,19,12),'brass')
        b.box((0,i*71,105),(14,6,29),'aluminium')
    b.finish(1.25)

def peel(e):
    # Last section of mandarin peel and two pips.
    p=local(e,'peel',(21,-151,10),-.52)
    a=Part('tangerine',p)
    # Broad torn spirals, raised where dry and crumpling towards the plate.
    rng=random.Random(8934)
    rind=[];pith=[]
    for j in range(47):
        t=j/46;g=.49+5.51*t
        r=39+6*sin(3*g)+4*cos(5*g)
        rise=12+.43*max(r-36,0)+15*sin(1.43*g+.3)**4+5*cos(g*2.1)
        twist=.69*sin(g*2.4)-.23
        width=(9+3*sin(4*g)+3*cos(6*g))*(.62+.38*sin(pi*t)**.26)
        inner=[];outer=[]
        for u in (-1,-.71,-.22,.25,.71,1):
            s=u*width+rng.uniform(-1.8,1.8)*abs(u)**4
            q=xy(g)*(r+s*sin(twist)+2.4*(1-u*u))+Z*(rise+s*cos(twist))
            outer.append(q)
            inner.append(q-xy(g)*(2.6*cos(twist))+Z*(2.6*sin(twist)))
        rind.append(outer);pith.append(inner)
    a.patch(rind,'rind');a.patch(pith[::-1],'pith')
    for k in (0,-1):
        a.patch([[rind[j][k],pith[j][k]] for j in range(len(rind))],'pith')
        a.patch([rind[k],pith[k]],'pith')
    for u in SIG:
        a.ball((10+u*8,-16,4),(4,2,2),'pith',7,4)
    a.finish()



# Print, matches and loose change -----------------------------------------

def newspaper(w):
    par=local(w,'news',(-320,-239,.32),-.153)
    a=Part('folded_daily',par)
    def sheet(x,y,z):
        f=(1+cos(pi*(x+124)/246))*.5
        fold=math.exp(-abs(x-9+y*.027)*.12)
        q=max(0,-.006*y-.004*x)
        dz=1.3*sin(.059*x+.023*y)+.88*sin(.047*y+.4)+7*math.exp(-.048*(x+124))+f*2
        return (x,y,z+dz+1.46*fold+q*q*z*.83)
    for i in range(7):
        z=i*1.04+2.35
        shift=U(-4,4); drift=U(-3,3)
        grid=[[sheet(j*10-124+shift+U(-.7,.7),k*10-94+drift+U(-1.4,1.4),z+U(-.24,.24))
                 for j in range(25)] for k in range(20)]
        a.patch([row[::2] for row in grid[::2]+[grid[-1]]],'old_paper' if i%3==0 else 'paper')
    for j in range(3):
        a.patch([[sheet(-122-5*cos(t),y,6.4+sin(t)*(4.1-.7*j)) for y in range(-90,99,9)]
                 for t in [-pi/2+i*pi/12 for i in range(13)]],'old_paper')
    a.finish()
    a=Part('loose_leaf',par)
    a.patch([[sheet(j*6-122+U(-.3,.3),k*6-94+U(-1,1)*(k in (0,31)),10.2)
             for j in range(41)] for k in range(32)],'paper')
    # Unreadable broken slugs. Keep all marks on the turning page.
    def mark(x,y,w,h,m,z=.37):
        xx=math.ceil(w/6);yy=math.ceil(h/7)
        a.patch([[sheet(x+w*j/xx,v,10.2+z) for j in range(xx+1)]
                               for v in [y+h*k/yy for k in range(yy+1)]],m)
    for j in range(35):
        dx=j*6.1-105
        y=-83+U(-1,1)
        while y<74:
            if j<10 and y<-27:
                y=-22
                continue
            if j>=22 and y<8:
                y=13
                continue
            if 9<j<22 and 9<y<31:
                y=34
                continue
            leng=U(1.83,5.4)
            if R.random()>.091:
                mark(dx+U(-.18,.18),y,U(1.5,4.21),leng,R.choice(['print','print','ash','ash','inkprint']))
            y+=leng+U(.65,2.22)
    for x,y,sx,sy in [(-110,81,218,.7),(-107,-86,218,.6),(22,-83,.62,161),(-45,30,65,.65),
                      (-46,-84,.6,54),(26,8,81,1.35)]:
        mark(x,y,sx,sy,'print')
    for i in range(5):
        x=-44+12.6*i;y=13
        for j in range(6):
            mark(x+U(0,7),y+U(0,9),U(1.4,4.2),U(1.3,5.7),'print')
    for x0,y0,w0,h0 in [(-106,-81,55,51),(32,-81,69,76)]:
        mark(x0,y0,w0,h0,'newsgray',.35)
        for j in range(14):
            for k in range(14):
                u=j/14;v=k/14
                fade=1+.38*sin(13*u+v)+.57*sin(14*v)+U(-.76,.76)
                if fade>.78:
                    mark(x0+w0*u,y0+h0*v,w0*.068,h0*.07,'ash' if fade<1.23 else 'print',.67)
    ob=a.finish()
    def fn(p,i):
        t=max(0,(p.x-4)/114)
        side=min(1.2,abs(p.y-36)/120)
        return (-t*t*t*10,7*t**2,t*t*side*(56+12*sin(.032*p.y+.012*p.x)))
    flutter(ob,fn,'turned_page',delay=-3)
    matchbox(par)

def matchbox(par):
    p=local(par,'matches',(-54,33,14),.248)
    a=Part('drawer',p)
    a.box((0,0,7),(58,37,14),'old_paper')
    a.box((0,-18.61,7),(54,1,11),'stain')
    a.box((0,0,14.2),(53,32,.77),'wine')
    a.box((2,1,14.7),(41,25,.49),'filter')
    a.box((2,1,15),(37,22,.36),'cerise')
    a.box((36,0,1),(17,35,2),'split')
    for k in SIG:a.box((36,k*16,6),(17,2,10),'hemp')
    a.box((44,0,6),(2,34,10),'old_paper')
    a.finish(.27)
    b=Part('heads',p)
    for i in range(8):
        y=U(-12,12);x=U(32,40);z=U(5,9)
        b.tube([(27,y,7),(x,y,z)],1.33,'hemp',5)
        b.ball((x,y,z),(2,1.7,1.7),'crack',7,4)
    for j in range(9):
        d=xy(j*tau/9)
        b.tube([V((2,1,15.3))+d*2,V((2,1,15.3))+d*8],.62,'old_paper',4)
    for x,y,r in [(-21,-32,.5),(-44,-55,-.3)]:
        q=V((x,y,1.3))
        b.tube([q,q+xy(r)*28,q+xy(r)*31],1.25,'split',5)
        b.tube([q+xy(r)*31,q+xy(r)*36,q+xy(r-.08)*42+Z*3],1.31,'crack',5)
    b.finish()

def receipt(w,x,y,angle,main):
    par=local(w,'tab',(x,y,.45),angle)
    b=Part('receipt',par)
    def pos(u,v,h=0):
        t=max(0,(v-42)/95)
        return V((u,v-37,1.05+h+.4*cos(u*.18+v*.1)+.4*sin(v*.2)+t*t*(13+6*sin(u*.051+v*.1))))
    b.patch([[pos(i*4,j*5.6+U(-2,2)*(j in (0,24))) for i in range(-8,9)] for j in range(25)],'paper')
    # Close the torn perimeter with a pulp edge. Ink stays flat.
    edge=list(range(17))+[17*j+16 for j in range(1,25)]+list(range(423,407,-1))+[17*j for j in range(23,0,-1)]
    back=b.verts([b.v[k]*1000-Z*.47 for k in edge])
    b.strip(back,edge,'old_paper')
    for i in range(10):
        v=10+11.4*i
        b.patch([[pos(x,y,.31) for x in range(-28,29,4)] for y in [v,v+.64]],'cerise' if i in (1,9) else 'ash')
    for i in (-24,11,22):
        b.patch([[pos(x,y,.47) for x in [i,i+.66]] for y in range(9,118,3)],'cerise')
    tally(b,pos,main)
    ob=b.finish()
    ob.shape_key_add(name='still')
    key=ob.shape_key_add(name='gust')
    for p in key.data:
        t=max(0,(p.co.y-.006)/.092)
        p.co.z+=t*t*(.065+.011*sin(67*p.co.x-33*p.co.y))
        p.co.y-=.031*t*t*t
        p.co.x+=.011*t*t
    for frame,val in [(-6,.12),(4,.41),(12,.21),(26,.05),(34,.66),(38,.48),(42,.82),
                      (51,.13),(57,.51),(61,.39),(67,.06),(76,.42),(84,.11),(99,.86),(104,.52),(110,.73),(124,.07)]:
        key.value=val*(1 if main else .49)
        key.keyframe_insert('value',frame=frame+(0 if main else 4))

def tally(b,pos,main):
    # Smears of pencil under a thumbprint and the torn edge of the order pad.
    g=random.Random(347 if main else 717)
    for row in range(2,8):
        if g.random()<.2:continue
        y=row*11.4+14
        for x in (-18,-11,-5,3,15):
            if g.random()<.24:continue
            for i in range(g.randrange(1,4)):
                start=x+g.uniform(-2,2)
                v=y+g.uniform(-1.8,1.8)
                b.patch([[pos(start+t*3,v+g.uniform(-1.6,1.6)+k,.64)
                         for k in (0,.74)] for t in (0,.56,1)],'inkprint')
    for i in range(14):
        t=tau*i/14
        b.patch([[pos(-11+r*cos(u),97+r*sin(u),.78) for r in (7.52,8.9)]
                     for u in (t,t+.23,t+.41)],'cerise')
    for i in range(18):
        x=g.uniform(-31,31)
        b.patch([[pos(u,y,.15) for u in (x,x+g.uniform(.37,1.88))]
                for y in (132,g.uniform(134,138))],'old_paper')

def change(w):
    a=Part('change',w)
    for i,(x,y,z,r) in enumerate(COINS):
        a.disk((x,y,z),r,1.72,'zinc' if i!=2 else 'brass',24)
        a.ring((x,y,z+1.72),r-.86,.36,'zinc' if i!=2 else 'brass',22,4)
        # The relief of an ear of grain and milled edge, without lettering.
        mat='brass' if i==2 else 'zinc'
        c=V((x,y,z+1.79))
        for j in range(10):
            u=xy(j*tau/10)
            a.tube([c+u*(r-1.42),c+u*(r-.71)],.24,mat,4)
        for side in SIG:
            curve=[c+xy((j*.15)*side-pi/2)*(r-3) for j in range(16)]
            a.tube(curve,.27,mat,4)
            for j in range(2,15,3):
                a.tube([curve[j],curve[j].lerp(c,.36)+Z*.14],[.56,.19],mat,4)
    a.finish()



# Cloth and hanging props -------------------------------------------------

def towel(par,p,yaw,m,width,length):
    # Clinging to the wood down to the eased edge. Loose lower corner.
    obj=local(par,'cloth_hook',p,yaw)
    def point(u,t,offset=0):
        a=pi*.5*max(0,min(1,(t+10)/16))
        q=max(t-6,0)
        f=min(1,q/(length-9))
        lift=(4+4.2*sin(17*u+t*.026)+1.55*sin(32*u-t*.017)+
              3.3*sin(.092*t-4*u))*(.72+.68*f)
        lift+=max(0,-t-25)*.056+5*f*f*sin(7*u+.7)+2.9
        x=min(t*(.58 if m=="towel" else 1),-4)+(8+max(0,lift-4)+offset)*sin(a)+f*8
        z=-4+(6+max(0,lift-4)+offset)*cos(a)-q+f*f*(11*sin(6*u)+23*u)
        y=width*u+3.2*sin(t*.058+u*9)+8*sin(.022*t)+.04*q
        return V((x,y,z))
    a=Part('wet_wipe',obj)
    ulist=[i/30-.5 for i in range(31)]
    tlist=[-104+6*i for i in range(15)]+[-14,-10,-6,-2,2,6]+[9+(length-9)*i/26 for i in range(27)]
    for n in range(2):
        if n:tlist=[t+min(0,t)*.12-11*(t/length)**2 for t in tlist]
        rows=[]
        for t in tlist:
            row=a.verts([point(u+.022*n,t,2.6*n) for u in ulist])
            if rows:
                k=len(rows)
                for j in range(30):
                    stripe=(j in (1,3,26,28) or k in (2,5,41,44))
                    a.face([rows[-1][j+1],rows[-1][j],row[j],row[j+1]],'thread' if stripe else m)
            rows.append(row)
    for u in (-.5,.5):
        a.tube([point(u,v,2) for v in tlist],2.1,m,6)
    for j in range(24):
        u=U(-.5,.5)
        a.tube([point(u,length,1),point(u+.01,length+U(1,5),1),point(u+U(-.02,.03),length+U(6,16),2)],
                [.86,.78,.27],'thread' if j%3 else m,4)
    ob=a.finish()
    # Already folded in two, with a separate round piping on both edges.
    def fn(p,i):
        f=(max(-p.z-32,0)/length)**2
        return (f*(23+11*sin(p.y*.055+p.z*.046)),f*13,6*f)
    flutter(ob,fn,delay=2 if m=='towel' else 6)
    rip=ob.shape_key_add(name='crosswind')
    for v in rip.data:
        p=v.co*1000
        t=min(1,max(0,(-p.z-37)/(length-37)))
        wave=cos(.026*p.z+.017*p.y)
        v.co+=p3((t*t*(12+9*wave),t**1.57*(39+14*wave),t*t*(6+7*wave)))
    for f,x in [(-8,.08),(6,.48),(17,.11),(27,.03),(38,.91),(45,.53),(51,.81),(61,.12),
                (75,.43),(82,.25),(92,.17),(104,.97),(115,.25),(128,.39)]:
        rip.value=x
        rip.keyframe_insert('value',frame=f+(0 if m=='towel' else 3))

    drip_hem(ob,m=='towel')

def umbrella(w):
    # Short, steel-ribbed umbrella caught on a bent hook in the front apron.
    a=Part('hook',w)
    a.disk((301,-334,-22),11,8,'iron',16,-Y)
    a.tube([(301,-337,-22),(301,-368,-31),(301,-386,-37),(301,-395,-36),(301,-400,-18)],3.5,'iron',8)
    a.finish()
    par=local(w,'wet_umbrella',(301,-386,-23),-.24)
    par.rotation_euler.y=-.083
    a=Part('crook',par)
    path=[(34*cos(t),0,34*sin(t)-34) for t in [pi+.78-(pi+.78)*i/22 for i in range(23)]]
    a.tube(path+[(34,0,-115)],10.7,'pitch',12)
    a.disk((34,0,-117),11.6,9,'brass',16)
    a.disk((34,0,-563),6,447,'zinc',12)
    a.turn((34,0,-560),[(0,-6),(5,-6),(6,-2),(7,26),(9,28),(12,34),(12,38),(0,38)],'iron',20)
    a.finish()
    obj=local(par,'canopy',(34,0,-521))
    a=Part('gathers',obj)
    def pos(t,angle):
        g=tau*8*angle
        r=(10+39*t**.63)*(1-.32*math.exp(-((t-.69)/.14)**2))
        r+=t**.6*(6*sin(g)+2.8*sin(2*g+1)+6*sin(3*tau*angle-.4)+4*sin(t*28+angle*19))
        z=t*368+t**4*(21*sin(g)+13*sin(3*tau*angle))
        return xy(tau*angle-t*.49)*r+Z*z
    prev=None
    for j in range(30):
        row=a.verts([pos(j/29,i/80) for i in range(80)])
        if j:
            for i in range(80):
                k=(i+1)%80
                m='dropcloth' if j in (25,27) else 'canvas'
                a.face([prev[i],prev[k],row[k],row[i]],m)
        prev=row
    a.tube([pos(1,i/80) for i in range(80)],2,'dropcloth',5,True)
    for k in range(8):
        t=(k+.25)/8
        a.tube([pos(j/24,t) for j in range(25)],1.45,'canvas',5)
        a.tube([pos(1,t)-Z*4,pos(1,t)+Z*8],2.5,'brass',7)
    a.turn(O,[(0,240),(32,240),(33,241),(34,261),(32,262),(0,262)],'canvas',32)
    a.ring((0,0,241),32,1.1,'dropcloth')
    a.disk((0,-31,251),6,5,'zinc',14,-Y)
    a.finish()
    carrier_loop(par)
    buttonholes(obj,pos)
    suspended(par,True)
    drip(par,(34,0,-566),[6,26,57,71,91,119],108)

def carrier_loop(par):
    a=Part('wrist_cord',par)
    # A worn fabric thong and a rivet on the crook.
    a.disk((35,-12,-96),4.48,24,'brass',11,Y)
    for side in SIG:
        pts=[(35,-12,-96),(31,-28,-98),(25,-48,-104)]
        for j in range(15):
            f=j/14
            drape=sin(pi*f)**.72
            pts.append((23-24*f+side*11*drape,-58-10*sin(3.14*f)**.51-2*f,-110-122*f+side*4*drape))
        pts.extend([(-2,-60,-235),(1,-59,-239)])
        a.tube(pts,2.27,'flax' if side>0 else 'cane',6)
    a.disk((0,-61,-237),4.72,5,'iron',11,Y)
    ob=a.finish()
    def sway(p,i):
        f=max(0,(-p.z-134)/105)
        return (f*12,-f*5,1.7*f)
    flutter(ob,sway,'loose_loop',delay=5)

def buttonholes(p,pos):
    a=Part('hemstitch',p)
    for j in range(11):
        t=-2.49+j*.17
        a.tube([xy(t)*34.6+Z*257,xy(t+.087)*34.6+Z*257],.72,'thread',5)
        a.tube([xy(t)*33.6+Z*246,xy(t+.087)*33.6+Z*246],.7,'thread',5)
    a.disk((0,-36.5,251),4.21,.96,'brass',13,-Y)
    for i in SIG:a.disk((i*2,-37.2,251),1.13,1.2,'pitch',8,-Y)
    for j in range(26):
        t=U(-2.87,-.18)
        z=U(22,226)
        a.ball(pos(round(z/368*29)/29,round(80*t/tau)/80),(2.15,2.19,U(2,4.2)),'rain',6,4)
    a.finish()

def palm_fan(w):
    # Split palm fan on a loop at the left corner of the apron.
    hook=V((-387,-301,-61))
    a=Part('fan_pin',w)
    a.disk((-363,-286,-62),4,36,'iron',10,-X)
    a.disk((-399,-286,-62),8,3,'zinc',12,-X)
    a.finish()
    p=root('palm_fan',p3((-391,-286,-62)),(.035,.168,-.48),w)
    b=Part('fan_loop',p)
    b.tube([(0,1,5),(-5,-2,0),(-4,-10,-37),(1,-8,-52),(7,-7,-29),(5,0,2),(0,1,5)],2,'hemp',6)
    b.tube([(0,-7,-37),(0,-7,-61),(0,-7,-173),(0,-5,-262)],(10,9,6,3),'cane',9)
    for j in range(6):b.ring((0,-7,-42-j*3),9.4,1.74,'cerise' if j%3==0 else 'flax',13,5)
    def pt(a,t):
        x=107*sin(a)
        z=-268+125*cos(a)
        return V((x*t,-5+(13*cos(a*2)+5*sin(a*3))*t*t,-165+t*(z+165)))
    for i in range(42):
        a=tau*i/42
        m=R.choice(['flax','cane','split','cane','hemp'])
        b.patch([[pt(a+u*tau/42,t) for u in (0,.5,1)] for t in (.02,.29,.57,.84,1)],m,False,False)
        b.tube([pt(a,t)-Y*.75 for t in (0,.4,.71,1)],(.98,1.42,1.1,.65),'flax',5)
    b.tube([pt(j*tau/64,1) for j in range(64)],3.65,'stain',6,True)
    b.tube([pt(j*tau/64,.963) for j in range(64)],1.44,'hemp',5,True)
    b.finish()
    suspended(p,False)



# Produce -----------------------------------------------------------------

def basket():
    x,y,ang,h,_,_=SEATS[4]
    par=root('produce',(x+.018,y-.017,base.ROAD_Z+h*.001),(0,0,-.235))
    b=Part('market',par)
    def point(a,h,d=0):
        r=108+47*sin(1.59*h/205)+d+1.7*sin(7*a+h*.006)
        return V((1.15*r*cos(a),.844*r*sin(a),h+1.6*sin(a*5+h*.023)))
    b.turn(O,[(0,1),(89,1),(94,4),(92,12),(0,12)],'flax',32)
    # Interlaced split cane. Alternating reed runs are one quad across.
    for i in range(40):
        a=tau*i/40
        b.tube([point(a,t,0) for t in range(5,215,17)],3.42,'cane' if i%3 else 'flax',4)
    for j in range(20):
        def row(i,z):
            a=tau*i/80
            return point(a,z+U(-.73,.73),4.4*cos(i*pi/2+j*pi))
        rows=[[row(i,8+j*9.5+t) for i in range(80)] for t in (-4,4)]
        mat=R.choice(['cane','cane','flax','hemp'])
        if j<5:mat='soaked' if j!=3 else 'smoke'
        b.patch(rows,mat,True)
    for i,(angle,z) in enumerate([(-1.32,167),(-1.35,158),(-.78,117),(-1.73,62),(-2.66,154),(-2.71,145),(-2.12,36)]):
        path=[point(angle+t*.32,z+(-1)**i*(6*t+13*t*t),4+t**2*28) for t in (0,.23,.49,.77,1)]
        b.tube(path,[3.4,3.1,2.7,2.1,.53],'hemp' if i%2 else 'cane',4)
        b.tube([path[2],path[3]+Z*3,path[4]+Z*11],[1.4,1.58,.25],'split',4)
    for h in (7,17,193,202):
        b.tube([point(i*tau/64,h) for i in range(64)],5.9,'flax' if h>40 else 'soaked',5,True)
    for j in range(20):
        a=tau*j/20
        b.tube([point(a,197+10*sin(i*tau/10),cos(i*tau/10)*7) for i in range(10)],2.65,'hemp',5,True)
    for side in SIG:
        b.tube([(170*cos(t),22*side-9*sin(t),171+225*sin(t)) for t in [pi*j/32 for j in range(33)]],
               7.6,'cane',8)
    b.finish()
    greens(par)

def wrap_handle(par):
    b=Part('grip',par)
    for j in range(23):
        t=pi*(.398+j*.0093)
        m='hemp' if j%7 else 'cane'
        pts=[]
        for k in range(10):
            v=tau*k/10
            pts.append(((170+10*cos(v))*cos(t),-9*sin(t)+30*sin(v),171+(225+10*cos(v))*sin(t)))
        b.tube(pts,2.29,m,4,True)
    for u in SIG:
        for j in range(5):
            b.tube([((174+10*cos(t))*u,31*sin(t),191+j*4.7+sin(t)*1.75) for t in [i*tau/12 for i in range(12)]],2.7,'cane',5,True)
        b.tube([(u*171,-24,208),(u*176,-30,223),(u*190,-33,194),(u*194,-36,151)],
               (2.86,3,2.63,.62),'flax',6)
    b.finish()

def greens(par):
    for i in range(N_BUNDLES):
        a=Part('choi',par)
        angle=i*tau/N_BUNDLES+.046*sin(i*5.5)
        p=xy(angle)*U(46,66)+Z*69
        height=U(194,241)
        for k in range(6):
            d=xy(k*tau/6+angle*.57)
            sideways=Z.cross(d)
            tall=height+U(-17,45)
            rise=U(28,84)
            wilt=(i+2*k)%5==1
            curl=U(12,58)+(33 if wilt else 0)
            main=xy(angle)*U(38,74)
            def stem(t):
                return p+d*(11+t**3*rise)+main*t**1.5+Z*(tall*t+44*sin(pi*t)-curl*t**6)
            a.tube([stem(t) for t in [0,.36,.5,.6,.7,.8,.93]],(9,8,6,5,4,3,.6),'stem',7)
            phase=U(0,tau); broad=U(24,41)
            def spot(u,v):
                t=.48+.52*v
                w=(.4+broad*sin(pi*(.004+.992*v))**.49)*(1+.11*sin(v*14+phase))
                wiggle=sin(23*v+phase+2*u)
                return (stem(t)+sideways*(w*u*(1+.08*wiggle)+u*u*1.5*sin(36*t))
                     +(d-Z*t**4)*(abs(u)**.9*w*.45+3.4*wiggle*u**2+7.6*u*sin(5*t+phase)))
            rows=[[spot(u,j/15) for u in (-1,-.72,-.38,0,.38,.72,1)] for j in range(16)]
            mat=R.choice(['leaf','spinach','leaf','chartreuse','kale'])
            a.patch(rows,'wilt' if wilt else mat)
            for u in SIG:
                for j in range(4):
                    v=.175+j*.162
                    a.patch([[spot(f*u,v+f*.126+off)-d*.18 for off in (-.006,.006)]
                              for f in (0,.36,.69,.91)],'vein')
            if k%3==1:
                a.ball(spot(.15,.72),(1.75,1.85,1.68),'rain',7,4)
        a.ring(p+Z*44+xy(angle)*7,29,2.5,'cerise' if i==1 else 'hemp',17)
        ob=a.finish()
        def fn(p,j):
            f=(max(0,p.z-184)/146)**1.5
            return (f*(gust+7*sin(p.y*.053)),f*12,f*(3*sin(p.x*.041)-1))
        gust=U(18,30)
        flutter(ob,fn,'stir',delay=i-3)
    # Hollow chive leaves bend under the rain over the front rim.
    a=Part('spring_onions',par)
    for j in range(N_SCALLIONS):
        p=V((-61+U(-17,17),-35+U(-12,14),158))
        d=xy(U(-2.93,-.57))
        length=U(127,177)
        sag=U(85,192)
        pts=[p+d*(length*t**1.87)+Z*(t*U0-t**3*sag) for U0 in [U(193,258)] for t in [j/17 for j in range(18)]]
        a.tube(pts,[4.67-4.15*(k/17)**2 for k in range(18)],R.choice(['kale','chartreuse','leaf','vein']),6)
    ob=a.finish()
    flutter(ob,lambda p,i:(max(0,-p.y-71)*.139,2,8*sin(p.x*.02)*max(0,-p.y-71)*.008),delay=-4)
    wrap_handle(par)



# Wind and water ----------------------------------------------------------

def flutter(ob,fn,label='breeze',amplitude=1,delay=0):
    ob.shape_key_add(name='rest')
    key=ob.shape_key_add(name=label)
    for i,p in enumerate(key.data):
        p.co+=p3(fn(p.co*1000,i))
    for t,v in [(-10,.1),(5,.52),(17,.12),(27,.04),(39,.73),(44,.5),(49,.89),(63,.11),
                (71,.24),(82,.49),(91,.13),(101,.85),(109,.38),(118,.55),(132,.17)]:
        key.value=v*amplitude
        key.keyframe_insert('value',frame=t+delay)
    return key

def suspended(ob,heavy):
    """A gust nudges both hanging props east. They settle at different rates."""
    scale=.069 if heavy else .141
    y0=ob.rotation_euler.y
    z0=ob.rotation_euler.z
    for f,y,z in [(-11,.51,-.52),(-2,-.14,.34),(7,-.54,.81),(15,.35,.08),(22,-.19,-.38),
                  (28,.17,-.14),(36,-.43,.23),(43,-1,.88),(51,.44,.56),(58,-.39,-.32),
                  (66,.29,-.1),(75,-.55,.2),(82,.12,.52),(90,-.14,-.23),
                  (101,-.91,.89),(109,.22,.44),(116,-.4,-.41),(125,.17,-.66),(133,-.18,.3)]:
        ob.rotation_euler.y=y0+y*scale
        ob.rotation_euler.z=z0+z*scale*(2.8 if not heavy else 1.9)
        ob.keyframe_insert('rotation_euler',index=1,frame=f+(3 if heavy else 0))
        ob.keyframe_insert('rotation_euler',index=2,frame=f-4+(4 if heavy else 0))
    for fc in ob.animation_data.action.fcurves:
        n=fc.modifiers.new('NOISE');n.scale=8 if heavy else 5
        n.strength=.018 if heavy else .054;n.depth=1;n.phase=71 if heavy else 13

def cycle(ob):
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
        fc.modifiers.new('CYCLES')

def beads(w,e):
    a=Part('rain_drops',w);b=Part('rain_drops',e)
    for i in range(N_DROPS):
        r=U(1,3.7)
        if i%4: p=V((U(-414,416),U(-331,331),.21));m=a
        else:p=xy(U(0,tau))*U(21,282)+Z*.18;m=b
        m.ball(p,(r,r*U(.68,1.1),r*.63),'rain',9,4)
    a.finish();b.finish()

def drip(par,pos,times,h):
    a=Part('drip',par)
    a.turn(O,[(0,-6),(2,-5),(2.92,-2),(2.78,.27),(1.14,3.2),(0,6)],'glint',10)
    ob=a.finish()
    # Unequal intervals between drops. Gravity adds 8.5 mm times frame squared.
    for index,offset in enumerate(times):
        weight=(.91,1,.94,.75,.83,1)[index]
        for f,off,size,stretch in [(-6,1,.44,.37),(-4,2,.77,.92),(0,4,.86,1.6),
                         (1,13,.84,1.55),(2,38,.88,1.24),(3,81,.94,1.55),
                         (3.54,h-1.5,1.23,.14),(3.76,h,.001,.001),(4.3,0,.001,.001)]:
            ob.location=p3(pos)-Z*off*.001
            ob.scale=(size*weight,size*weight,stretch)
            ob.keyframe_insert('location',frame=f+offset)
            ob.keyframe_insert('scale',frame=f+offset)
    cycle(ob)

def clinging(par,section,seed,number,tracks):
    # Sparse trains gather on the windward side of the glaze.
    rg=random.Random(seed)
    a=Part('condensation',par)
    def point(z,t,offset=0):
        idx=next(i for i,(u,r) in enumerate(section) if u>=z)
        u,r=section[idx-1]; v,s=section[idx]
        f=(z-u)/(v-u)
        return xy(t)*(r+(s-r)*f+offset)+Z*z
    for j in range(number):
        t=rg.uniform(-2.89,-.41)
        z=rg.uniform(section[0][0]+3,section[-1][0]-1)
        r=rg.uniform(.53,2.04)
        a.ball(point(z,t,-r*.18),(r,r,r*rg.uniform(1,1.48)),'rain',8,4)
    a.finish()
    for t,delay,top,low in tracks:
        a=Part('slide',par)
        a.turn(O,[(0,-4.7),(1.85,-3.1),(2.54,-1),(2.16,.5),(1.33,2.7),(0,5.6)],'glint',10)
        ob=a.finish()
        for f,t0,v in [(-16,0,.09),(-2,.025,.63),(12,.17,.82),(18,.21,1.26),(25,.245,.84),
                        (32,.25,.97),(43,.42,1.18),(47,.58,1.37),(57,.62,.91),(69,.64,1.02),
                        (81,.8,1.41),(87,.99,1.12),(95,1,.13),(104,1,.001),(109,0,.001),(115,0,.09)]:
            ob.location=p3(point(top+(low-top)*t0,t+.029*sin(16*t0),.1))
            ob.scale=(min(v*1.2,1.2),min(1.2,v*1.2),v)
            ob.keyframe_insert('location',frame=f+delay)
            ob.keyframe_insert('scale',frame=f+delay)
        cycle(ob)

def rain_table(w):
    for x,period,delay in EDGE_DROPS: drop_edge(w,x,period,delay)
    a=Part('lip_beads',w)
    for i in range(36):
        x=U(-409,416)
        if -64<x<56:continue
        r=U(1.2,3.1)
        a.ball((x,-337.1,-41.3),(r*1.08,r,r*U(.65,1.41)),'rain',8,4)
    for x,period,delay in EDGE_DROPS:
        a.tube([(x+U(-1.7,1.7),-339.4,-z) for z in (4,9,12,21,30,37,39)]+[(x,-338,-41)],
               (1.8,2.15,1.26,1.57,1.8,1.61,2.9,2.3),'rain',6)
    a.finish()
    for i,(x,y) in enumerate(PINGS):
        ping(w,i,(x,y,0))

def drop_edge(par,x,period,delay):
    a=Part('runoff',par)
    # The slowly filling pendant and the falling drop share a profile.
    a.turn(O,[(0,-4.3),(1.64,-3.7),(2.2,-2),(2.15,-.5),(1.15,1.34),(.94,3),(0,4.2)],'rain',9)
    o=a.finish()
    for f,z,w,s in [(-period+10,-40,.001,.001),(-period+25,-41,.67,.4),(-8,-43,.94,.86),
                    (-2,-44,1.04,1),(0,-46,1.18,1.87),(1,-54,.96,1.51),
                    (2,-80,.93,1.15),(3,-122,.91,1.21),(4,-182,.9,1.36),(5,-259,.87,1.7),
                    (6,-353,.91,1.96),(7,-464,.94,2.31),(8,-591,.95,2.69),(8.73,-699,1,.13),
                    (9,-699,.001,.001),(10,-699,.001,.001)]:
        o.location=p3((x+max(f,0)*1.1,-338+.48*max(0,f),z))
        o.scale=(w,w,s)
        o.keyframe_insert('location',frame=f+delay)
        o.keyframe_insert('scale',frame=f+delay)
    cycle(o)

def ping(par,i,p):
    a=Part('patina_ripple',par)
    n=29;angles=[j*tau/n for j in range(n)]
    a.patch([[xy(t)*r+Z*h*(1+.32*sin(4*t)+.26*sin(t*7)) for t in angles]
             for r,h in [(14.3,-.24),(14,.02),(13.6,.26),(13,.07),(12.2,-.2)]],'rain',True)
    ob=a.finish()
    ob.location=p3(p)
    length=R.randrange(37,83)
    delay=R.randrange(-25,30)
    scale=U(.72,1.46)
    for f,w,h in [(0,.004,.001),(.38,.234,1.4),(1,.46,1.2),(2,.76,.85),(4,1.24,.5),
                  (6,1.54,.13),(8,1.72,.003),(9,.004,.001),(length,.004,.001)]:
        ob.scale=(w*scale,w*scale,h)
        ob.location.z=.00008 if h>.01 else -.00065
        ob.keyframe_insert('location',frame=f+delay)
        ob.keyframe_insert('scale',frame=f+delay)
    cycle(ob)
    a=Part('rain_impact',par)
    # Individual droplets thrown off the shallow sheet, growth then ballistic fall.
    for j in range(5):
        v=xy(tau*j/5+U(-.4,.4))*U(3,8)+Z*U(-2,3)
        r=U(.71,1.61)
        a.ball(v,(r,r,r*1.56),'glint',6,4)
    ob=a.finish()
    for f,w,z,h in [(0,.01,-2,.001),(.49,.71,9,.87),(1.04,1.19,16,1.2),
                    (1.64,1.47,16.6,.91),(2.31,1.78,9,.78),(2.81,2,.45,.42),(2.99,.01,-3,.001),(length,.01,-2,.001)]:
        ob.location=p3(V(p)+Z*z*scale)
        ob.scale=(w,w,h)
        ob.keyframe_insert('location',frame=f+delay)
        ob.keyframe_insert('scale',frame=f+delay)
    cycle(ob)


def last_course(w,e):
    """Smears follow the dish profile, a few wilted leaves still caught over the lip."""
    R.seed(431822)
    for name,tint,r in [('oil','BF4D16',.135), ('noodle','ECCA7B',.26),
                        ('pulp','F1972F',.23),('zest','CB5219',.39),('pepper','BD3115',.24)]:
        m=M[name]=S._mat('SEATS_'+name,tint,r,grain=360,depth=.00011,var=.52,coat=.29)
        if name == "pulp":
            craft.principled(m).inputs['Subsurface Weight'].default_value=.094
            craft.principled(m).inputs['Subsurface Scale'].default_value=.001
    for i,(n,x,y,_,_,_) in enumerate(DISHES[:2]):
        c=V((x,y,0))
        a=Part('chilli_slick',w)
        def seat(t,r):
            h=9+2*max(0,min(1,(r-25)/13))+6*max(0,min(1,(r-38)/16))+max(0,min(13,(r-54)*.74))
            return c+xy(t)*r+Z*(h+.59)
        # Sauce brushed up the porcelain by the last spoonful.
        for j in range(5):
            t=1.27+.63*j-.35*i
            r=U(43,62)
            length=U(.27,1.07)
            rows=[]
            for k in range(14):
                g=t+length*k/13
                wid=(sin(pi*k/13)+.11)*U(1.4,5.7)
                mid=r+4*sin(6*g+j)+U(-1,1)
                rows.append([seat(g,mid+u*wid)+Z*(.6 if u==0 else -.15) for u in (1,0,-1)])
            a.patch(rows,'oil' if j%2 else 'oyster')
            for k in range(6):
                p=seat(U(t-.16,t+length),U(42,70))
                rad=U(.68,2.43)
                a.ball(p,(rad,rad*1.22,rad*.9),R.choice(['tea_liquid','oil','chilli']),6,3)
        # Wrinkled choi and a curled pepper skin.
        for j in range(3 if i==0 else 1):
            angle=1.1+j*.38+i*1.38
            d=xy(angle); side=Z.cross(d)
            path=[];rows=[]
            for k in range(14):
                u=k/13
                radius=30+40*u
                p=seat(angle,radius)+Z*(1.7+sin(u*pi)*(8+3*cos(j+u*11)))+side*(6*sin(5*u+j))
                path.append(p)
                width=1+(10 if j!=1 else 4)*sin(pi*u)**.61
                rows.append([p+v*width*side+Z*(v*v*(2+3*sin(12*u+j))+v*2*cos(k)) for v in (-1,-.55,0,.47,1)])
            a.patch(rows,'pickle' if i else ['spinach','pepper','leaf'][j])
            a.tube(path,[.5+2.6*(1-k/13)**1.45 for k in range(14)],['stem','chilli','chartreuse'][j],6)
        for k in range(4):
            p=seat(U(1.18,2.82),U(46,64))+Z*2
            a.ring(p,U(2.9,4.45),1.49,'chartreuse' if k%2 else 'pepper',10,4)
        a.finish()

    # Wet strands hooked on the rim, their ends resting in the sauce.
    b=Part('egg_noodles',w)
    for j in range(3):
        points=[]
        for k in range(23):
            u=k/22
            r=37+44*sin(pi*u*.78)
            z=12+.48*(r-37)+sin(7*u+1)*2
            if r>66:z=max(z,27+(r-66)*.49)
            if j==1 and k>=15:
                r=82.3+2*sin(k)
                z=36-3.83*(k-15)
            points.append(V((4,-80,0))+xy(2.87+.095*j+.19*sin(u*7+j*.35))*r+Z*(z+1.5*j))
        b.tube(points,[U(1.16,1.69) for q in points],'noodle' if j!=1 else 'pickle',7)
    b.finish()
    # A smashed red chilli and a few seeds where the tea ran.
    a=Part('ginger_and_seeds',w)
    p=V((88,-167,3.7))
    a.tube([p+V((t*42,6*sin(4*t),3*sin(7*t))) for t in [i/10 for i in range(11)]],
           [3.1,5.2,5.3,4.6,4.2,3.9,3.6,3.2,2.6,1.75,.3],'pepper',8)
    a.tube([p+V((-9,6,-2)),p-X*4,p,p+X*3],[1,2,3.6,3.2],'leaf',6)
    for k in range(17):
        q=p+V((U(-9,45),U(-29,2),-3))
        a.ball(q,(2.15,1.25,.87),'pith' if k%4 else 'oil',6,3)
    a.finish()
    peeled(e)

def peeled(e):
    # Partly stripped mandarin left against the tea jar. The segments dimple at the stem.
    a=Part('mandarin',e)
    c=V((-207,-24,26))
    for j in range(10):
        t=tau*j/10
        rows=[]
        for k in range(13):
            h=-pi/2+pi*k/12
            r=2.8+32*cos(h)
            row=[]
            for u in (-1,-.91,-.48,0,.48,.91,1):
                p=c+xy(t+u*.316)*(r-(1.78 if j in (5,6) else .38)*abs(u)**8+.7*sin((t+u*.316)*3)+.39*sin(7*h+t))
                row.append(p+Z*(27*sin(h)-2*sin(h)**9+U(-.46,.46)))
            rows.append(row)
        a.patch(rows,'rind' if j in (0,1,2,8,9) else ('zest' if j in (3,4,7) else 'pulp'))
        if j in (5,6):
            a.tube([row[0] for row in rows],.93,'pith',5)
    a.disk(c+Z*24,6,2.1,'leaf',11)
    a.tube([c+Z*24,c+Z*33,c+Z*38+V((6,1,0))],[2.8,2.5,1.4],'smoke',7)
    for t,l,m in [(.36,68,'leaf'),(3.74,58,'kale')]:
        d=xy(t);s=Z.cross(d)
        rows=[]
        for k in range(14):
            v=k/13
            p=c+V((4,1,36))+d*l*v+Z*(11*sin(v*pi)-12*v)
            rows.append([p+s*u*14*sin(pi*v)**.75+Z*(u*5*v+2*abs(u)) for u in (-1,-.5,0,.5,1)])
        a.patch(rows,m)
        a.tube([row[2] for row in rows],.75,'chartreuse',4)
    a.finish()
    # Open segment and pips: one piece left in the peel.
    b=Part('segment',e)
    c=V((35,-153,10))
    for j in range(2):
        rows=[]
        for i in range(15):
            v=i/14;g=v*pi
            r=sin(g)**.7
            q=c+V(((v-.5)*44,12*j-6,7+4*sin(g)+4*j))
            rows.append([q+V((0,cos(t)*7*r,sin(t)*10*r)) for t in [k*tau/11 for k in range(11)]])
        b.patch(rows,'pulp',True)
        b.tube([row[3] for row in rows],.87,'pith',5)
    b.finish()


def washup(w,e):
    R.seed(80219)
    # The empty place settings have different last courses.
    M['broth']=S._mat('SEATS_broth','B68345',.145,grain=93,depth=.000026,var=.21,coat=.42)
    M['dregs']=S._mat('SEATS_dregs','78432A',.105,grain=74,depth=.000014,var=.43,coat=.25)
    for i,(n,x,y,_,_,_) in enumerate(DISHES[:2]):
        a=Part('cold_stock',w)
        c=V((x,y,0))
        r,z=((52,16.2),(43,12.9))[i]
        a.turn(c,[(0,9),(33,10),(r,z-.4),(r,z+.5),(r-3,z),(0,z)],'broth' if not i else 'dregs',31)
        for j in range(15):
            q=c+xy(U(.7,4.9))*U(26,r-3)+Z*z
            rad=U(1.2,4.6)
            a.ball(q,(rad,rad*.83,.51),'oil' if j%3 else 'tea_liquid',7,3)
        for j in range(4):
            ang=U(1,3.5)
            a.ring(c+xy(ang)*(r-4)+Z*(z+1),U(2.6,4.2),1.29,'chartreuse' if j%2 else 'leaf',9,4)
        # Broken tide mark and sauce dragged down outside.
        for j in range(3):
            t=U(.31,3.1)
            a.tube([c+xy(t+u*.044)*(61+U(-.81,.7))+Z*(22.6+.43*sin(u*.5)) for u in range(16)],
                   U(.66,1.18),'chilli' if j==2 else 'tea_liquid',4)
        for j in range(2):
            t=(-1.12,-1.02)[j]-.53*i
            a.tube([c+xy(t+.014*sin(k))*(rad+.44)+Z*h0 for k,(rad,h0) in enumerate(
                [(71,30),(76,31),(79,30),(78,27),(72,24),(63,17),(54,11)])],
                [1.4,2.43,1.95,2.01,1.27,1.22,.21],'chilli' if i else 'tea_liquid',6)
        a.finish()
    # In the wash basin 2 rinsed bowls, one tipped inside the other.
    p=local(w,'wash_basin',(-225,-18,-299),-.27)
    a=Part('rinse',p)
    for i in range(2):
        c=V((i*9,0,14*i))
        a.turn(c,[(0,4),(30,0,'shard'),(37,1),(40,8),(60,21),(72,39),(77,52,'blue' if i else 'dark'),
                  (78,56),(77,58),(74,58),(71,47),(57,25),(35,10),(0,9)],
               'bone' if i else 'jade',36,axis=Z+V((i*.2,-i*.11,0)))
    a.finish()
    # Spill with two lobes against the front cup, flattened wet tea leaves.
    a=Part('tea_run',w)
    for x,y,r,h,t in [(197,-180,49,20,-.47),(169,-198,35,11,-.13),(257,-182,22,9,.16)]:
        pool(a,(x,y,.34),r,h,'dregs',t,.45,24)
    for x,y in [(-197,-100),(340,56)]:
        arc=U(1.8,4.21)
        for k in range(2):
            rows=[]
            for j in range(29):
                t=arc+2.86*k+2.69*j/28
                p=V((x,y,.36))+xy(t)*39
                size=U(1.23,3.5)
                rows.append([p+xy(t)*size,p+Z*.78,p-xy(t)*size])
            a.patch(rows,'tea_liquid')
    for j in range(8):
        q=V((U(188,224),U(-188,-170),1))
        v=xy(U(-2,1))
        a.tube([q,q+v*5+Z*1.8,q+v*9+Z*.3],[.41,1.84,.77],'glass' if j%3 else 'leaf',4)
    a.finish()
    for i,par in enumerate((w,e)):
        a=Part('rice',par)
        for j in range(19):
            group=[[(91,-163),(15,44),(-196,-116),(268,-137)],
                   [(-68,-169),(117,-95),(-89,-204),(18,37)]][i]
            x,y=group[j%4]
            p=V((x+U(-22,22),y+U(-16,16),.92))
            v=xy(U(0,tau))
            if j%6==0:a.ring(p,3.2,1.32,'chartreuse',9,4)
            else:a.tube([p-v*3,p-.9*v+Z*.36,p+1.1*v+Z*.41,p+3*v],[.45,1.35,1.42,.51],
                        R.choice(['bone','pith','pickle','bone','chilli']),5)
        a.finish()
    # Two used sticks stranded diagonally on the round table.
    a=Part('forgotten_pair',e)
    for i in range(2):
        c=V((-69-13*i,-122+6*i,2.2))
        tail=V((29-54*i,-336+5*i,3.86))
        bamboo(a,c,tail-c,3.75,'reed3' if i else 'reed4','dark' if i else 'wine',i==1,True)
    a.finish()
    a=Part('second_spill',e)
    for x,y,r,h,t in [(-153,-151,52,22,.44),(-79,-185,46,17,-.34),(-45,-228,25,11,-.43),
                       (105,-87,32,18,-.64),(194,9,41,17,-.82)]:
        pool(a,(x,y,.19),r,h,'tea_liquid' if x<0 else 'rain',t,.37,25)
        for k in range(4):
            p=V((x,y,.36))+xy(U(0,tau))*U(.67*r,1.29*r)
            a.ball(p,(U(1.7,3.9),U(2,5),U(1.3,2.8)),'rain',6,3)
    a.finish()


def use_marks(par,index,h,w,d,splay=0):
    """Splash line, fretting where shoes bear on the rails and water caught at the feet."""
    state=R.getstate()
    R.seed(89003+index)
    a=Part('tide',par)
    round_seat=index in (0,5)
    fallen=index==6
    if round_seat:
        pts=[xy(-.81+tau*j/3)*(w*.496-.022*h) for j in range(3)]
        r=16
    else:
        r=29 if index==-1 else 17
        wx=w/2-(73 if index==-1 else 50);dy=99 if index==-1 else d/2-44
        pts=[V((i*(wx+splay),j*(dy+splay),0)) for i in SIG for j in SIG]
    if not fallen:
        for j,p in enumerate(pts):
            if index==-1 and j==0:continue
            q=p-Z*(h-1)
            # Narrow broken meniscus where the wet wood meets the flag.
            rows=[]
            for k in range(19):
                t=.35+tau*k/18
                radius=r if round_seat else r/max(abs(sin(t)),abs(cos(t)))
                size=U(3,11)+4*sin(3*t)
                rows.append([q+xy(t)*(radius+v)+Z*o for v,o in ((-1,1.45),(1.5,.75),(size,.28))])
            a.patch(rows,'rain')
            if p.y<0 and index in (0,1,3,-1,5):
                q=q+V((U(-10,12),-r-4,.24))
                v=xy(U(-1,1))
                side=Z.cross(v)
                rows=[]
                for k in range(9):
                    t=k/8
                    c=q+(t-.28)*v*U(43,48)+Z*(.77+2.5*sin(7*t)+11*t**6)
                    size=sin(pi*t)**.65*U(6,11)
                    rows.append([c+side*u*size+Z*abs(u)*U(1,5) for u in (-1,0,1)])
                a.patch(rows,R.choice(['leaf','smoke','pickle','flax']))
                a.tube([row[1] for row in rows],.69,'cane',4)
    if not round_seat:
        for side in SIG:
            # Worn centre and exposed short fibres on a horizontal stretcher.
            for j in range(6):
                length=U(.34,.82)
                x=side*(wx+splay*.67)+U(-.5,.5)*r
                z=-h*.685+r*.71+.19
                start=U(-.9,.7-2*length)
                path=[]
                for k in range(6):
                    v=k/5
                    p=V((x+U(-1,1),dy*(start+2*v*length),z))
                    g=U(1.4,3.2)*sin(.04+3.03*v)
                    path.append([p-X*g,p+X*g])
                a.patch(path,'split' if j<2 else 'elm')
    if index in (0,1,2,3,5):
        # Discrete shallow beads rather than one continuous clear coat.
        for j in range(13):
            if round_seat:
                p=xy(U(0,tau))*U(.38,.925)*w*.496
                p.z=-3.75+3.75*p.length/(w*.44)
            else:
                p=V((U(-w*.45,w*.45),U(-.41,.41)*d,0))
            size=U(1.84,5.13)
            a.ball(p,(size,size*U(.73,1.57),size*.53),'rain',6,3)
        if not round_seat:
            pool(a,(32,-d*.29,.16),39,16,'rain',.08,.35,25)
            pool(a,(-53,d*.28,.1),U(28,50),19,'rain',-.22,.37,23)
    if fallen:
        # The up-ended stool shows the undersides of the shoes, split end grain and a wire brace.
        for p in pts:
            q=p-Z*(h+1.38)
            a.disk(q,11.8,1.16,'stain',13,-Z)
            a.disk(q-Z,6,1.65,'iron',10,-Z)
            for k in range(4):
                a.tube([q+xy(k*1.4)*6-Z*1.3,q+xy(k*1.4+.26)*14-Z*.56],[1.65,.42],'split',4)
        # Sun bleached strips, in particular the upper edges seen end-on.
        for i in SIG:
            for j in range(8):
                t=U(.09,.66)
                rows=[]
                for k in range(6):
                    f=t+.26*k/5
                    q=V((i*(wx+splay*f-13+j*3)+U(-.5,.5),-dy-splay*f-r-.24,-32-f*(h-32)))
                    g=U(.9,2.14)*sin(.08+k*.59)
                    rows.append([q-X*g,q+X*g])
                a.patch(rows,'elm' if j%3 else 'sun')
        tie(a,wx+.73*splay,-dy-.73*splay,-32-.73*(h-32),17,-splay/(h-32),splay/(h-32),'zinc',4)
        for side in SIG:
            a.disk((side*(wx+.68*splay),-dy-.68*splay,-h*.685-12),6.3,3.7,'brass',10,-Z)
        # A corner patch to keep the split board together.
        b=Part('understrap',par)
        b.box((-76,-110,-16),(95,4,27),'iron',-.03)
        b.box((-77,-93,-33),(94,38,3),'iron',-.03)
        b.finish(.8)
        for x in (-112,-92,-45):
            a.disk((x,-85,-33),4.62,4,'zinc',10,-Z)
            a.disk((x,-111,-16),4.22,4,'brass',10,-Y)
        # Pale slivers caught in the lashing.
        for t in (.42,.56,.73):
            a.tube([(-114,-95,-184),(-96,-102,-191),(-115+t*58,-99,-205),(-107+t*68,-102,-219)],
                   (2.8,3.5,1.93,.24),'split' if t!=.56 else 'cane',5)
    a.finish()
    R.setstate(state)


def tea_string(pot):
    # Cotton keeper from the lid button to the handle lug. A short free end stirs.
    a=Part('keeper',pot)
    for z in (147.6,150.3):
        a.ring((-2,1,z),9.5,1.7,'wine',16,5)
    a.tube([(-3,-8,149),(6,-11,148),(19,-16,144),(28,-18,141),(41,-19,136),
            (53,-18,133),(62,-17,131),(71,-15,121),(74,-11,107)],2.08,'wine',6)
    for j in range(4):
        a.tube([(79+5.6*cos(t),-8+5.8*sin(t),104+j*3+1.4*sin(t))
                for t in [k*tau/10 for k in range(10)]],1.8,'cerise' if j%2 else 'wine',5,True)
    a.ball((76,-13,110),(6,6.7,4.3),'wine',9,4)
    a.finish()
    b=Part('loose_ends',pot)
    for j in range(2):
        pts=[V((77+5*j+3*sin(7*t),-14-t*(14+j*9),111-t*(42+j*21))) for t in (0,.1,.2,.4,.6,.8,1)]
        b.tube(pts,[2.4,2.5,2.4,2.2,2.2,2.3,1.86],'wine',6)
        for i in range(4):
            b.tube([pts[-1],pts[-1]+V((i-2,i, -5)),pts[-1]+V((i*2-5,1,-10+(i%3)*2))],
                   [1.1,1,.31],'flax' if i==2 else 'cerise',4)
    ob=b.finish()
    def wiggle(p,i):
        f=min(1,max(0,(111-p.z)/70))
        return (f*(23+7*sin(.14*p.z)),f*(10-6*sin(.11*p.z)),f**2*8)
    flutter(ob,wiggle,'tassel',delay=3)

def last_customer(w,e):
    R.seed(198606)
    # Crimped steel cap at the heel of the bottle, a torn paper and spent matches.
    a=Part('crown',w)
    a.turn((104,190,0),[(0,.37),(12,.47),(14,1),(15,4.8),(14,6,'wine'),
                          (13,5.7),(12,2),(11,1.73,'old_paper'),(0,1.73)],'aluminium',42,
           warp=lambda j,t,r,h:(r+.92*cos(21*t)*(2<=j<=5),h+.46*sin(4*t)))
    a.finish()
    a=Part('splints',w)
    for x,y,angle in [(-176,-297,.41),(-166,-303,-.18),(-74,-267,-.52),(-73,-276,.22)]:
        p=V((x,y,1.31));d=xy(angle)
        a.tube([p,p+d*28,p+d*34+Z*1],[1.32,1.48,1.38],'split',4)
        a.tube([p+d*33,p+d*37+Z*1.48,p+d*40+Z*3.4],[1.25,1.44,.8],'pitch',5)
        a.ball(p+d*40+Z*3.77,(2,1.7,1.6),'ash',6,3)
    for x,y,t in [(105,106,1.04),(111,114,1.49),(57,136,-.37),(-124,-147,-.64)]:
        p=V((x,y,1.04))
        a.tube([p,p+xy(t)*10,p+xy(t)*47,p+xy(t)*62],[.15,1.07,1.09,.14],'hemp',5)
    a.finish()
    # Penetrating water at one corner. Small, faceted crushed sheets in two colours.
    for table,x,y,ang,sz in [(w,-387,-32,.68,1.07),(e,-220,71,.84,.87),
                             (w,277,235,-.41,1.22)]:
        obj=local(table,'discard',(x,y,0),ang)
        b=Part('wad',obj)
        for k in range(2):
            rows=[]
            for j in range(11):
                v=j/10
                row=[]
                for i in range(16):
                    t=tau*i/16
                    u=.08+.9*v
                    radius=(7+21*sin(pi*u)**.63+U(-6,6)+4*sin(5*t+v))*sz
                    rise=3+sz*(28*v+12*v**3*sin(3*t+.7*k)+4*sin(5*t-2*v))+U(-2,1)
                    row.append(xy(t+.39*sin(5*v+k))*radius+V((7*k,7*k,max(.27,rise))))
                if rows:
                    for i in range(16):
                        h=(i+1)%16
                        m='paper' if k else 'old_paper'
                        if i in (3,4,10) and j<5:m='tea_stain'
                        ids=b.verts([rows[-1][i],rows[-1][h],row[h],row[i]])
                        b.face(ids[:3],m,False); b.face([ids[2],ids[3],ids[0]],m,False)
                rows.append(row)
        ob=b.finish()
        if x>0:
            ob.scale=(1.16,.85,.61)
            ob.rotation_euler.z=.63
        flutter(ob,lambda p,i:(max(0,p.z-22)*.39,0,max(0,p.z-21)*.42),'corner',delay=x%11)
    # The clean patch where a saucer sat. A folded, stained order chit beneath its edge.
    ob=local(w,'chit',(-31,-120,.46),-.34)
    b=Part('docket',ob)
    for i in range(2):
        b.box((i*3,0,i*.72),(102,47,.73),'old_paper' if i==0 else 'paper',.06*i)
    for j in range(4):
        b.box((-23,-13+j*6,1.18),(37,.92,.07),'faded' if j else 'cerise',.06)
    b.finish()
    # Retaining wire at an old fault in the crock. The enamel has spalled along the rim.
    a=Part('crock_wire',bpy.data.objects['SEATS_chopstick_cup'])
    t=-2.22
    a.tube([xy(t+.04*sin(j*2.3))*(47.44+(h-17)*.04)+Z*h for j,h in enumerate(
        [38,51,63,74,82,95,103,107,116,123,128])],[.21,.6,.51,.81,.76,.62,.49,.78,.56,.68,1.4],'crack',4)
    for h in (64,88):
        r=47.4+(h-17)*.042
        a.tube([xy(t+u)*(r+v)+Z*(h+u*5) for u,v in [(-.13,0),(-.115,1.5),(0,1.8),(.11,1.61),(.12,0)]],
               1.14,'brass',5)
    for t in (-2.21,-1.13):
        a.tube([xy(t+.04*j)*r+Z*h for j,(r,h) in enumerate(
            [(51,124),(52,125),(52,128),(50,130),(48,129)])],[.27,1.56,2.11,1.64,.45],'shard',6)
    a.finish()


def drip_hem(wipe,west):
    """Bake the drop onto the fraying corner. Once detached the water keeps
    the lateral velocity of the rag and falls to the low stool or the street."""
    key=wipe.data.shape_keys
    base,*shapes=list(key.key_blocks)
    idx=min(range(len(base.data)),key=lambda k:base.data[k].co.z)
    origin=base.data[idx].co.copy()
    curves=key.animation_data.action.fcurves
    def pos(f):
        p=origin.copy()
        for k in shapes:
            fc=curves.find(k.path_from_id('value'))
            p+=(k.data[idx].co-origin)*fc.evaluate(f)
        return p*1000
    a=Part('wrung_drop',wipe.parent)
    a.turn(O,[(0,-5),(1.8,-4.2),(2.5,-2.9),(2.38,-1),(1.75,.28),(.84,2.5),(0,5)],'glint',9)
    ob=a.finish()
    for t in ([6,27,45,59,83,111] if west else [14,38,51,78,99,119]):
        def frame(f,p,r,s):
            ob.location=p3(p)
            ob.scale=(r,r,s)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('scale',frame=f)
        for k,r,h in [(-6,.001,.001),(-4,.68,.44),(-2,.91,.91),(-1,1.11,1.37),(0,1,1.81)]:
            frame(t+k,pos(t+k)-Z*(4*h),r,h)
        q=pos(t)-Z*7.24
        speed=(pos(t)-pos(t-1))*.74
        speed.z=0
        bottom=-342 if west else -607
        n=math.sqrt((q.z-bottom)/8.51)
        for k in range(1,math.ceil(n)):
            frame(t+k,q+k*speed-Z*8.51*k*k,.91,1.21+.14*k)
        frame(t+n,q+n*speed-Z*8.51*n*n,1.12,.16)
        frame(t+n+.19,q+n*speed-Z*8.51*n*n,.001,.001)
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'

def seal_strip(p):
    # Cork with the torn end of a waxed-paper seal still under the neck string.
    b=Part('seal_strip',p)
    for j in range(13):
        a=tau*j/13
        b.tube([xy(a)*9.9+Z*221,xy(a)*10.7+Z*225,xy(a)*9.7+Z*228],[.81,1.1,.74],
               'stain' if j%2 else 'flax',4)
    b.finish()
    b=Part('seal_tail',p)
    for j in range(18):
        y=j/17
        row=[]
        for k in range(9):
            u=k/8-.5
            q=V((9+16*u+14*y+7*sin(5*y),-10+5*u-y*22+3*sin(8*y+u),171-67*y+2*sin(6*u+8*y)))
            q.x+=21*y*y
            if j==17:q.z+=2*sin(21*u)+1.42*cos(37*u)
            row.append(q)
        idx=b.verts(row)
        if j:
            for k in range(8):
                m='wine' if k in (0,2,3,4,5,7) else 'old_paper'
                b.face([last[k],last[k+1],idx[k+1],idx[k]],m)
        last=idx
    ob=b.finish()
    so=ob.modifiers.new('pulp','SOLIDIFY');so.thickness=.00043
    def flap(p,i):
        t=max(0,min(1,(171-p.z)/67))
        return (32*t**1.5,8*t*sin(.14*p.z),38*t**1.84)
    flutter(ob,flap,'loose_seal',delay=-6)
    sh=ob.shape_key_add(name='twist')
    for v in sh.data:
        t=max(0,min(1,(.171-v.co.z)/.067))
        v.co+=p3((-4*t*t,-18*t**2+sin(v.co.x*230)*4*t,7*t*t))
    for f,v in [(-5,.2),(12,.52),(22,.18),(34,.63),(39,.24),(44,.97),(58,.08),(70,.63),(76,.22),
                (83,.69),(96,.23),(105,.9),(111,.16),(119,.52),(128,.19)]:
        sh.value=v;sh.keyframe_insert('value',frame=f)

def fruit_net(e):
    """A string bag hung from a bent nail, the opened fruit left on the table."""
    R.seed(198633)
    q=xy(3.45)*287
    end=xy(3.45)*310
    a=Part('bag_nail',e)
    a.disk(q-Z*22,6,8,'zinc',12,xy(3.45))
    a.tube([q-Z*22,end-Z*34,end+xy(3.45)*6-Z*31,end+xy(3.45)*7-Z*18],
           (3.7,3.52,3.38,3.1),'iron',8)
    a.finish()
    p=local(e,'fruit_net',end-Z*30,.06)
    a=Part('market_fruit',p)
    for j in range(7):
        t=(j%3)*tau/3+.29+(1.04 if j>=3 else 0)
        r=U(35.8,39)
        c=xy(t)*(41 if j<6 else 0)+Z*((-136 if j<3 else -193) if j<6 else -245)
        m=['rind','pickle','zest','rind','zest','rind','pickle'][j]
        a.turn(c,[(0,-r*.82),(r*.64,-r*.68),(r*.89,-r*.43),(r,-.05*r),
                (r*.97,r*.29),(r*.81,r*.53),(r*.48,r*.73),(r*.23,.78*r),(0,.69*r)],
                m,14,axis=Z+xy(t)*.36,warp=lambda j,g,r,z:(r+U(-1.3,1.3),z+U(-1,1)))
        if j<3:
            q=c+(Z+xy(t)*.36)*27
            a.ball(q,(6,6,4),'leaf',7,3)
            a.tube([q,q+Z*8+xy(t)*6,q+Z*14+xy(t)*4],[2.43,1.8,1.27],'flax',6)
            d=xy(t+1.47);side=Z.cross(d)
            a.patch([[q+Z*(9+16*sin(v*pi))+v*d*43+side*u*12*sin(v*pi)+Z*(u*5*v)
                    for u in (-1,-.22,.17,1)] for v in (0,.15,.31,.45,.58,.74,.9,1)],'leaf' if j else 'wilt')
    a.finish()
    a=Part('knotted_cotton',p)
    # Tensioned diamonds meet at the narrow mouth and again beneath the last fruit.
    sections=[(9,58),(31,82),(56,103),(72,117),(78,137),(74,154),(74,173),
              (78,193),(68,215),(49,229),(38,245),(34,258),(20,271),(5,276)]
    def pos(t,k):
        r,h=sections[k]
        r+=2*sin(5*t+h*.031)
        if 2<=k<=8:
            phi=.29+(1.04 if k>=6 else 0)
            r-=6*(1-cos(3*(t-phi)))
        return xy(t)*r-Z*(h+1.6*cos(3*t+.7))
    for j in range(12):
        t=j*tau/12
        for direction in SIG:
            path=[pos(t+k*direction*tau/24,k) for k in range(len(sections))]
            a.tube(path,1.85,'flax' if direction<0 else ('hemp' if j%4 else 'split'),4)
        if j%2==0:
            for k in (3,6,9):
                a.ball(pos(t+k*tau/24,k),(2.8,2.74,3.33),'cane',5,3)
    for j in range(3):
        a.ring((0,0,-52-4*j),12,2.61,'cerise' if j else 'hemp',13,5)
    for j in SIG:
        a.tube([(0,0,-54),(2,j*8,-43),(-5,j*13,-14),(-5,j*7,-2),(-4,0,1)],3.46,'flax',6)
        a.tube([(0,-12,-55),(j*15,-16,-49),(j*32,-21,-64),(j*41,-46,-91)],
               (2.86,3.12,3.2,1.37),'cerise',5)
    a.finish()
    for f,v in [(-6,.1),(8,.66),(19,-.46),(30,.11),(41,.91),(54,-.37),(63,.12),
                (74,.31),(86,-.2),(98,.63),(109,.07),(118,-.29),(128,.16)]:
        p.rotation_euler.y=-.032*v
        p.rotation_euler.z=.046+.083*v
        p.keyframe_insert('rotation_euler',frame=f)
