"""PAPERS | The last customer. All design dimensions in mm above the bench.
frame() nests a local coordinate system. Each batch() becomes one static mesh.
All ink is geometry. Build again with --only PAPERS to inspect isolated.
"""
import bpy, base, craft, random, math
from math import pi, tau, cos, sin, exp, sqrt, radians as rad
from contextlib import contextmanager
from mathutils import Vector, Matrix, Euler

SEED = 31764
N_CRUMBS, N_GRAINS, N_MAT_CRUMBS = 29, 13, 32
N_ENVELOPES, N_PADDED, N_PARCELS = 23, 7, 6
N_CASES, N_CLOCKS, N_BOOKS, N_REELS = 5, 3, 4, 3
N_SLIPS, N_STAMPS, N_CLIPS, N_LOOPS = 8, 9, 13, 15
N_KEYS, N_COINS, N_PENCILS, N_RINGS = 2, 6, 2, 3
N_DOG, N_CROSS, N_FRAY, N_KNOT, N_PIN = 6, 4, 6, 3, 3
NAMES = ['M. Perrin 317','Delorme','Julien','V. Sorel','B. Roux','J. Amiel','Morel','Verdier','Bodin','Barret','Duval','Garnier','Besson','Lenoir','Bailly','R. Rey','Deville','Leroy','Fabre','Grandin','Savin','Robin','P. Colin']
P = 'PAPERS_'
M = {}
R = random.Random(SEED)
u = R.uniform
def ring(n):
    return [tau*i/n for i in range(n)]

def finish_material(name,col,r=.55,met=0,bump=0,scale=35,grain=1400,sss=0):
    m=bpy.data.materials.new(P+name)
    M[name]=m
    p=craft.principled(m)
    m.diffuse_color=(*col,1)
    p.inputs['Base Color'].default_value=(*col,1)
    p.inputs['Roughness'].default_value=r
    p.inputs['Metallic'].default_value=met
    if sss:
        p.inputs['Subsurface Weight'].default_value=sss
        p.inputs['Subsurface Scale'].default_value=.0013
        p.inputs['Subsurface Radius'].default_value=(1,.68,.4)
    if bump or met:
        craft.vary(m,hue=.009,value=.24,rough=.14,scale=scale,seed=len(M)*.11)
    if bump:
        nt=m.node_tree
        noise=craft._noise(nt,grain,detail=2.5)
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=.001*bump
        b.inputs['Strength'].default_value=.52
        nt.links.new(noise.outputs[0],b.inputs['Height'])
        nt.links.new(b.outputs['Normal'],p.inputs['Normal'])
    return m

def palette():
    for k,c in [('china',(.775,.752,.626)),('smalt',(.028,.080,.174)),
            ('wash',(.145,.279,.40)),('stain',(.46,.26,.108)),('chip',(.54,.425,.295))]:
        m=finish_material(k,c,.21,0,.014,58,1600,.18 if k=='china' else 0)
        if k!='chip': craft.glaze(m,.92,.369,SEED*.001)
        if k=='china':
            p=craft.principled(m)
            p.inputs['Coat IOR'].default_value=1.645
            p.inputs['Coat Roughness'].default_value=.089
    M['tea']=craft.broth(P+'Ceylan',(.831,.357,.086),depth_tint=36.5,oil=0,ripple=.61,seed=.31)
    ceylan_material()
    for k,c,r in [('gilt',(.725,.397,.106),.285),('brass',(.47,.229,.068),.37),
                ('nickel',(.55,.56,.527),.235),('iron',(.131,.128,.123),.39),
                ('silver',(.714,.712,.645),.15),('copper',(.495,.164,.059),.345)]:
        finish_material(k,c,r,.925,.009,83,2200)
    for k,c in [('paper',(.717,.587,.385)),('bone',(.762,.724,.592)),('lilac',(.421,.287,.491)),
                ('ochre',(.464,.28,.12)),('husk',(.57,.385,.209)),('sage',(.319,.393,.296)),
                ('news',(.62,.568,.465)),('string',(.6,.425,.242)),('blue',(.149,.202,.256)),
                ('red',(.374,.051,.041)),('moss',(.038,.091,.064)),('claret',(.147,.021,.027)),
                ('hide',(.16,.063,.027)),('walnut',(.094,.038,.018)),('linen',(.571,.494,.357))]:
        finish_material(k,c,.68 if k not in ('hide','walnut','claret') else .42,0,.085,46,1340)
    for k,c in [('ink',(.027,.031,.046)),('pencil',(.081,.071,.062)),('rust',(.247,.064,.03)),
                ('pen',(.025,.018,.018)),('indigo',(.018,.021,.065))]:
        finish_material(k,c,.18 if k in ('pen','indigo') else .64)
    for k,c in [('butter',(.724,.37,.11)),('baked',(.332,.103,.019)),('toast',(.463,.194,.038)),('crumb',(.789,.552,.289)),
                ('sugar',(.834,.835,.802)),('soak',(.417,.195,.052))]:
        finish_material(k,c,.43 if k!='soak' else .26,0,.218 if k in ('sugar','soak') else .39,
                        190,1850,.243 if k in ('sugar','soak') else .115)
    for sh in ['sugar','soak','butter','toast','crumb','linen']:
        m=M[sh]; nt=m.node_tree; p=craft.principled(m)
        size=2150 if sh in ('sugar','soak') else 1340 if sh=='linen' else 2500
        noise=craft._noise(nt,size,3.1)
        cover=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',noise.outputs[0],.31),2.56,clamp=True)
        base_color=craft._source(nt,p.inputs['Base Color'])
        nt.links.new(craft._mix_color(nt,cover,base_color,
                     craft._mix_color(nt,.18 if sh=='sugar' else .49,base_color,(.242,.114,.027) if sh in ('butter','toast') else (.287,.25,.194))),p.inputs['Base Color'])
        if sh in ('sugar','soak'):
            p.inputs['Coat Weight'].default_value=.32
            p.inputs['Coat Roughness'].default_value=.14
            nt.links.new(p.inputs['Normal'].links[0].from_socket,p.inputs['Coat Normal'])
    for sh,c in [('grain',(.833,.818,.757)),('caramel',(.345,.136,.025))]:
        m=finish_material(sh,c,.146 if sh=='grain' else .118,.04)
        p=craft.principled(m)
        p.inputs['Coat Weight'].default_value=.64
        p.inputs['Coat Roughness'].default_value=.071
        p.inputs['Transmission Weight'].default_value=.153 if sh=='grain' else .27
        if sh=='grain':
            p.inputs['Subsurface Weight'].default_value=.15
            p.inputs['Subsurface Scale'].default_value=.00046
    scorched()
    for k,c,a in [('glass' ,(.47,.625,.735),.105),('tannin',(.185,.054,.006),.36),('dust',(.046,.022,.01),.29)]:
        m=finish_material(k,c,.125 if k=='glass' else .61)
        craft.principled(m).inputs['Alpha'].default_value=a

# Geometry toolkit. No operators or runtime dependencies.
@contextmanager
def frame(x=0,y=0,z=0,a=0,rx=0,ry=0):
    global T
    old=T
    T=old @ Matrix.Translation((x,y,z)) @ Euler((rad(rx),rad(ry),rad(a))).to_matrix().to_4x4()
    try: yield
    finally: T=old

class Batch:
    def __init__(self,name):
        self.name=P+name
        self.v=[]; self.f=[]; self.m=[]; self.s=[]; self.materials={}
    def mesh(self,v,f,m,s=False):
        j=len(self.v)
        self.v.extend((T@Vector(p))*.001 for p in v)
        self.f.extend(tuple(j+k for k in face) for face in f)
        mid=self.materials.setdefault(m,len(self.materials))
        self.m.extend([mid]*len(f))
        self.s.extend([s]*len(f))
    def emit(self):
        me=bpy.data.meshes.new(self.name)
        # Clamp the underside of soft contact points (thread, crumbs).
        for p in self.v:
            if base.TOP-.005<p.z<base.TOP:p.z=base.TOP
        me.from_pydata(self.v,[],self.f)
        for key in self.materials: me.materials.append(M[key])
        me.polygons.foreach_set('material_index',self.m)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        self.ob=bpy.data.objects.new(self.name,me)
        C.objects.link(self.ob)

@contextmanager
def batch(name):
    global B
    old=B; B=Batch(name)
    try:
        yield B
        B.emit()
    finally: B=old

def skin(rows,m,cap=True,smooth=True,closed=True):
    n=len(rows[0])
    v=[p for row in rows for p in row]
    f=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j)
        for i in range(len(rows)-1) for j in range(n if closed else n-1)]
    B.mesh(v,f,m,smooth)
    if cap:
        for row in (rows[0][::-1],rows[-1]): B.mesh(row,[tuple(range(n))],m)

def turn(profile,m,n=40,modify=None,paint=None,cap=True):
    rows=[]
    for i,(r,z) in enumerate(profile):
        row=[]
        for t in ring(n):
            rr,h=modify(t,r,z,i) if modify else (r,z)
            row.append((rr*cos(t),rr*sin(t),h))
        rows.append(row)
    j=len(B.f)
    skin(rows,m,cap)
    if paint:
        for i,k in enumerate(paint):
            if k: B.m[j+n*i:j+n*(i+1)]=[B.materials.setdefault(k,len(B.materials))]*n

def disc(x,y,z,r,h,m,n=24,b=0):
    with frame(x,y,z):
        b=min(b,r*.49,h*.49)
        turn([(r-b,0),(r,b),(r,h-b),(r-b,h)] if b else [(r,0),(r,h)],m,n)

def rect(w,d,r=0,n=2):
    if not r:return [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
    return [(sx*(w*.5-r)+r*cos(t),sy*(d*.5-r)+r*sin(t))
        for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
        for t in [pi*.5*(i+j/n) for j in range(n+1)]]

def box(x,y,z,w,d,h,m,b=0,a=0,r=0,n=2):
    # z is bottom
    b=min(b,h*.48,w*.22,d*.22)
    with frame(x,y,z,a):
        outline=max(r,b*1.1)
        rows=[[(X,Y,H) for X,Y in rect(w-2*k,d-2*k,outline-k,n)]
              for k,H in ([(b,0),(0,b),(0,h-b),(b,h)] if b else [(0,0),(0,h)])]
        skin(rows,m,True,False)

def spline(points,steps):
    p=list(map(Vector,points))
    out=[]
    for i in range(len(p)-1):
        a,b,c,d=p[max(i-1,0)],p[i],p[i+1],p[min(i+2,len(p)-1)]
        for j in range(steps):
            t=j/steps
            out.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return out+[p[-1]]

def wire(pts,r,m,n=6,steps=1,oval=1):
    pts=spline(pts,steps) if steps>1 else list(map(Vector,pts))
    rows=[]
    side=None
    for i,p in enumerate(pts):
        tangent=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        if side is None: side=Vector((0,0,1)) if abs(tangent.z)<.9 else Vector((0,1,0))
        normal=tangent.cross(side).normalized()
        side=normal.cross(tangent).normalized()
        radius=r(i/(len(pts)-1)) if callable(r) else r
        rows.append([p+radius*(side*cos(t)*oval+normal*sin(t)) for t in ring(n)])
    skin(rows,m)

def loop(x,y,z,w,d,r,m,n=32,c=6):
    wire([(x+w*cos(t),y+d*sin(t),z) for t in ring(n)+[0]],r,m,c)

def bead(x,y,z,w,d,h,m,n=9,k=5):
    skin([[(x+w*cos(t)*cos(s),y+d*sin(t)*cos(s),z+h*sin(s)) for t in ring(n)]
           for s in [pi*((i+.085)/(k+.17)-.5) for i in range(k+1)]],m)

def printtype(x,y,z,body,size,m='ink',a=0,shear=0):
    name=P+'type '+body[:20]
    cr=bpy.data.curves.new(name,'FONT')
    cr.body=body; cr.align_x='CENTER'; cr.align_y='CENTER'
    cr.resolution_u=2; cr.size=.001*size; cr.shear=shear
    cr.materials.append(M[m])
    ob=bpy.data.objects.new(name,cr)
    C.objects.link(ob)
    ob.location=(T@Vector((x,y,z)))*.001
    ob.rotation_euler=(T.to_3x3()@Matrix.Rotation(rad(a),3,'Z')).to_euler()
    return ob

def china():
    z=(base.TEA_RIM[2]-base.TOP)*1000
    l=(base.TEA_LEVEL[2]-base.TOP)*1000
    r=base.CUP_RADIUS*1000
    s=base.SAUCER_RADIUS*1000
    with batch('Limoges • dish'):
        turn([(30,2),(34,.45),(35,0),(37,0),(38,1.8),(40,2.55),(47,3.15),
              (56,5),(65,8.3),(74.5,12.3),(s-.7,13.65),(s,14.35),(s-.18,15.2),
              (s-1,15.65),(76,15.5),(74.9,15.19),(74.5,15.04),(72,14.17),
              (69.7,13.22),(68.4,12.66),(67.6,12.31),(62,9.85),(53,7.4),
              (44,6),(36,5.9),(32,5.65),(31.4,5.05),(30.7,4.52),(29,4.25),(12,4.25)],
              'china',128,paint=[None]*12+['gilt',None,None,'wash',None,'smalt',None,'wash']+[None]*5+['stain'])
    with batch('Limoges • cup'):
        profile=[(21,6.6),(22.7,5.8),(23,4.48),(23.6,4.24),(25.4,4.24),(26,4.65),(26.5,6.1),(26.25,7.3),
            (25.1,9.6),(25.2,10.8),(26,11.7),(28,12.8),(31,14.7),(34,17.25),(36.7,20.7),(39.2,25),
            (41.15,30),(42.7,36),(43.45,42),(43.95,49),(44.04,57),(44.1,62),
            (44.18,64),(44.225,64.6),(44.38,66.6),(44.64,69.1),(44.84,70.6),(44.97,71.3),
            (45.23,73),(45.42,74),(45.73,76.8),(45.95,79.5),(r,z-1.1),(r-.18,z-.48),(r-.64,z-.09),(r-1,z),
            (r-1.45,z-.16),(r-1.78,z-.54),(r-1.93,z-1.2),(43.83,79),(43.74,78.7),(43.4,l),(42.2,69),
            (41.55,58),(41.25,48),(40.68,40),(39.45,34),(37.1,27.2),(34.6,23),(30,18.5),(25,15.7),(20,14.1),(14,13)]
        def warp(t,R,h,i):
            notch=max(0,1-((t-4.21)*16)**2)
            return R+.105*sin(t*3+h/57)*min(1,max(0,h-12)/15,max(0,z-h-2.5)/4)-.11*notch*(31<=i<=35),h-notch*max(0,(h-78)/4)*(1.7+.25*sin(t*220))
        bands={3:'chip',6:'gilt',10:'wash',22:'wash',24:'smalt',26:'wash',28:'old gold',33:'old gold',34:'old gold',35:'old gold',39:'stain'}
        start=len(B.f)
        turn(profile,'china',192,warp,[bands.get(i) for i in range(len(profile)-1)])
        for k in [32,33,34,35,36]:
            for j in range(127,131):
                if abs(k-34)+abs(j-128.25)<2.6:
                    B.m[start+k*192+j]=B.materials.setdefault('chip',len(B.materials))
        with frame(a=-24):
            path=[(41.5,0,61),(48,0,61.8),(55,0,65.8),(62,0,67.3),(68.5,0,64.8),(71.4,0,59),
                (70,0,50),(64.5,0,41.5),(53.6,0,33.6),(46,0,30.8),(42.5,0,27.1),(40,0,27)]
            wire(path,lambda f:3.38+1.22*(abs(2*f-1)**5)+.46*cos(4*f),'china',20,6,1.14)
            handle_detail(path)
            # Porcelain fillets merge the thrown bowl into the strap.
            handle_roots()
    with batch('Ceylan • meniscus') as b:
        turn([(14,12.5),(20,13.6),(25,15.2),(30.3,18.3),(34.9,22.8),(37.45,27),(39.7,34),
              (41.12,40),(41.57,48),(41.95,58),(42.55,69),(43.87,l),(43.86,l+2.16),
              (43.66,l+1.99),(43.38,l+1.19),(43.12,l+.72),(42.52,l+.32),(41.94,l+.14),
              (41,l+.04),(40,l+.013)]+[(39-j,l) for j in range(39)],'tea',128)

    animate_tea(b.ob,l)
    transfer(profile,warp)
    tea_finish(l)
    surface_tension(l)
    chipped_saucer()

def animate_tea(ob,l):
    ob.shape_key_add(name='Basis')
    for ix in range(2):
        k=ob.shape_key_add(name='Passing ripple '+str(ix))
        k.slider_min=-1
        for p in k.data:
            x=p.co.x*1000-base.TEA[0]*1000
            y=p.co.y*1000-base.TEA[1]*1000
            r=math.hypot(x,y)
            if r>40 or p.co.z<base.TEA_LEVEL[2]-.00002: continue
            amp=.000244*min(1,(40-r)/6)
            p.co.z+=amp*(sin(math.hypot(x-18,y-29)*.353+ix*pi/2)+.53*sin(x*.286-y*.192+ix*pi/2))
        for f in range(-3,128,3):
            k.value=(.614+.218*sin(f*.105)+.16*cos(f*.158))*cos(f*.24+ix*pi/2)
            k.keyframe_insert('value',frame=f)
    ob.data.shape_keys.name=P+'ripples'

def tea_table():
    # TEA, TEA_LEVEL, TEA_RIM and radii come from base. Counter mail and
    # writing supplies use absolute mm positions in TEA_XY and PAPERS_XY.
    with frame(1000*base.TEA[0],1000*base.TEA[1]):
        china()
        spoon()
        sugar()
        linen()
        biscuit()
        cafe_paper()
        sticky_saucer()
        matched_decoration()
        darned_patch()

def build():
    global C,T,B
    R.seed(SEED)
    M.clear()
    C=bpy.data.collections.new('PAPERS')
    bpy.context.scene.collection.children.link(C)
    T=Matrix.Identity(4)
    B=None
    palette()
    old_china_materials()
    aged_paper()
    aged_stocks()
    linen_weave()
    light_tea=finish_material('spoon tea',(.425,.184,.034),.08,.06)
    craft.principled(light_tea).inputs['Alpha'].default_value=.49
    craft.principled(light_tea).inputs['Transmission Weight'].default_value=.6
    with frame(z=base.TOP*1000):
        tea_table()
        R.seed(SEED+51)
        back_counter()
        R.seed(SEED+111)
        correspondence()
        loose_letters()
        paint_pot()
        repair_accessories()
        R.seed(SEED+81)
        wrapper()
        printed_matter()
        R.seed(SEED+52)
        counter()
        R.seed(SEED+53)
        with frame(362,64,.09,7): envelope(1,136,88,"lilac",hero=True)
        with frame(352,160,.11,-6): envelope(0,123,70,"paper",True,True)
        draught()
        corner_threads()
        service_chits()
        pocket_print()

# Papers. q is a height function shared by the paper and all the ink on it.
def sheet(w,d,z,m='paper',curl=2,dog=False,thickness=.28,torn=False,detail=10,fold=0):
    ph=u(-pi,pi); side=R.choice([-1,1])
    def q(x,y):
        X=x*2/w; Y=y*2/d
        return z+thickness+curl*(.105*(1+sin(5*X+ph+2*Y))*(X**4+Y**4)
            +.33*max(0,X*side)**5*(1+.63*Y)+.16*max(0,-Y)**6*(1+sin(X*3+ph))
            +.088*exp(-abs(14*X-4*Y+ph))+.023*(1+cos(X*9+ph-3*Y))) + fold*max(0,X)**3
    def xy(i,j):
        x=w*(i/detail-.5); y=d*(j/detail-.5)
        if torn and j==0: y+=u(.05,2.2)
        if dog and i==0 and j==0: x+=w/detail; y+=.32*d/detail
        return x,y
    rows=[]
    for j in range(detail+1):
        row=[]
        for i in range(detail+1):
            x,y=xy(i,j)
            row.append((x,y,q(x,y)))
        rows.append(row)
    skin(rows,m,False,True,False)
    rim=rows[0]+[row[-1] for row in rows[1:]]+rows[-1][-2::-1]+[row[0] for row in rows[-2:0:-1]]
    skin([[(x,y,h-thickness) for x,y,h in rim],rim],m,False,False)
    skin([[(x,y,h-thickness) for x,y,h in row] for row in rows[::-1]],m,False,True,False)
    if dog:
        x=-w*.5;y=-d*.5
        tri=[(x,y+d/detail,q(x,y+d/detail)+.1),(x+w/detail,y,q(x+w/detail,y)+.14),
             (x+w/detail*.96,y+d/detail*1.18,q(x+w/detail,y+d/detail)+1.91)]
        B.mesh(tri,[(0,1,2)],'bone')
    if detail<12: return q
    def surface(x,y):
        I=max(0,min(detail-.0001,detail*(x/w+.5)))
        J=max(0,min(detail-.0001,detail*(y/d+.5)))
        i=int(I); j=int(J); a=I-i;b=J-j
        return sum(rows[j+y][i+x][2]*(a if x else 1-a)*(b if y else 1-b)
                   for y in [0,1] for x in [0,1])
    return surface

def stroke(pts,q,m='pencil',width=.36):
    # Flat printed strip with tapered pressure at its ends
    v=[]
    for i,(x,y) in enumerate(pts):
        x1,y1=pts[max(0,i-1)]; x2,y2=pts[min(len(pts)-1,i+1)]
        a=math.atan2(y2-y1,x2-x1)
        h=width*.5*(.74 if i==0 or i==len(pts)-1 else 1)
        for k in (h,-h):
            X=x+k*sin(a);Y=y-k*cos(a)
            v.append((X,Y,q(X,Y)+.095))
    B.mesh(v,[(j,j+2,j+3,j+1) for j in range(0,len(v)-2,2)],m)

def scribble(x,y,w,q,ink='pencil',h=2.85):
    pts=[]
    for k in range(int(w*.57)):
        f=k/(w*.57)
        if R.random()<.12:
            if len(pts)>1:stroke(pts,q,ink,.93 if h>3.6 else .52)
            pts=[]
        a=u(.4,1.62)*h
        pts.extend([(x+w*f,y+u(-.7,.7)+.7*f),(x+w*f+.28*a,y+a+.65*f)])
    if len(pts)>1:stroke(pts,q,ink,.98 if h>3.6 else .49)

def envelope(index,w=135,d=77,m='husk',op=False,hero=False):
    with batch('Dépôt '+NAMES[index]) as b:
        q=sheet(w,d,0,m,2.6 if hero else .63,index in (0,1,4,5,9,12),1.05,detail=29 if hero else 6)
        if op: open_flap(b,q,w,d,m)
        if hero: audit_trail(q,index)
        if index in (1,0): paper_fibres(q,w,d,index)
        for y in (d*.26,-d*.055,-d*.273):
            stroke([(w*(i/31-.435),y) for i in range(28)],q,'rust',.29)
        if op:
            write_hand(NAMES[index],-36.81,-2.35,8.76,q,'pencil',.031,.073)
            write_hand('Remontoir  /  pivot',-38,-17,5.42,q,'indigo',.024,.083)
            write_hand('19 / 10',24,-15,5.72,q,'ink',.026,.068)
            curve_type(q,-4,d*.365,'HORLOGERIE     •     RÉPARATIONS',4.7,'rust')
            for x in (-47,48):
                stroke([(x,y) for y in range(-22,27,2)],q,'rust',.32)
            curve_type(q,-42.13,6,'NOM',3.2,'rust')
            curve_type(q,-40,-10,'OBJET',3.1,'rust')
            card_details(q,w,d)
            winding_stem(q)
        elif hero:
            write_hand('Mme Delorme',-54,3,7.3,q,'indigo',.012,.079)
            write_hand('5, rue du Pont',-40,-15,6.7,q,'ink',.023,.067)
        else:
            depot_notation(q,index,w,d)
        if index==1:
            stamp(w*.171,d*.06,1.58,-6,'red')
            for r in [9.5,10.7]:
                loop(w*.084,d*.027,2.01,r,r,.23,'ink',24,4)
            printtype(w*.084,d*.027,2.27,'15.X.64',4,'ink',-11)
            for i in range(4):
                stroke([(w*.091-j*2,d*.027-4+i*2.3+sin(j*.83)) for j in range(17)],lambda x,y:2.11,'ink',.4)
    if hero: wear_envelope(b.ob,T,index)
    if op: flutter_flap(b.ob,T)
    return q

def stamp(x,y,z,a,m):
    with frame(x,y,z,a):
        box(0,0,0,18,23,.17,'bone')
        stamp_edge()
        box(0,0,.17,16,21,.096,m)
        printtype(0,-6,.31,'0,25',4.3,'bone')
        for i in (-1,1):
            box(i*6.4,0,.27,.35,18,.05,'paper')
        bead(0,3,.28,4.15,5.5,.08,'paper',10,3)

def draught():
    with frame(188,166,.12,80):
        with batch('Devis • trembling leaf') as b:
            q=sheet(130,79,0,'paper',2.65,True,.29,True,21,1.8)
            for y in range(-25,24,8):
                stroke([(x,y) for x in range(-60,64,4)],q,'blue',.34)
                if y>-20:
                    text=['Ressort','Lavage','Pivot','Spiral','Remontage','Divers'][(y+17)//8]
                    write_hand(text,-49,y+.48,5.9,q,'ink',.016,.087)
                    write_hand(str((y+27)//4)+',50',30,y+.34,5.08,q,'ink',.02,.079)
            for x in (-53,27,49):
                stroke([(x,y) for y in range(-28,29,4)],q,'rust',.49)
            curve_type(q,-16,29,'DEVIS   •   RÉVISION',6,'ink')
        ob=b.ob
        ob.shape_key_add(name='Basis')
        ob.data.shape_keys.name=P+'flutter'
        for j in (0,1):
            k=ob.shape_key_add(name='Souffle '+str(j))
            for p in k.data:
                x=(149-p.co.y*1000)/63
                y=(189-p.co.x*1000)/45
                f=max(0,x)**2.3*max(0,.95-.66*y)
                p.co.z+=f*(.005 if not j else .002*sin(3*y+2*x))
                p.co.y+=f*(.002 if not j else .0005)
            for t in range(-3,129,4):
                k.value=.5+.32*sin(t*(.172 if not j else .36)+j)+.14*sin(t*.53+1.23*j)
                k.keyframe_insert('value',frame=t)

def tray():
    with frame(606,347,0,5):
        with batch('Letter tray'):
            box(0,0,0,276,232,10,'walnut',2)
            for x in [-133,133]:
                box(x,0,8,10,232,93,'walnut',1.8)
                box(x,0,97,12,235,6,'hide',1.2)
            for y,h in [(-111,34),(111,115)]:
                box(0,y,9,264,10,h,'walnut',1.8)
                box(0,y,8+h,267,12,4,'hide',1.4)
            with frame(-15,-117,26,0,90):
                box(0,0,0,79,24,2,'brass',.8)
                box(0,0,2,65,16,.5,'paper')
                printtype(0,0,2.58,'EN ATTENTE',10)
                for x in (-36,36): disc(x,0,2,1.9,1,'gilt',10)
        for i in range(2,17):
            with frame(u(-10,8),-51+u(-5,4),10+(i-2)*1.6,u(-9,10)):
                envelope(i,u(163,194),u(69,82),R.choice(['husk','ochre','paper','news','sage']))
        for i in range(N_PADDED):
            with frame(u(-12,13),51+u(-3,3),10+i*13,u(-5,5)):
                with batch('Padded • '+str(i)):
                    m=R.choice(['husk','paper','ochre','sage'])
                    box(0,0,0,u(140,172),78,12.9,m,4,r=8,n=3)
                    box(46,0,12,17,78,1,'news',.24)
                    printtype(-13,0,13.1,NAMES[12+i],10,'ink',-4,.27)
                    box(0,-39.15,4.7,137,.45,1.3,'string')
    for i in range(17,N_ENVELOPES):
        with frame(551+u(-13,19),110+u(-11,12),.12+(i-17)*1.8,u(-18,22)):
            envelope(i,u(138,155),79,R.choice(['sage','husk','news','paper']))

def parcel(i,w,d,h):
    with batch('Expédition '+str(i)):
        m=['ochre','onion skin','paper','rose chit','husk','sage'][i]
        mailed(i,w,d,h,m)
        for s in [-1,1]:
            for k in [-1,1]:
                wire([(s*w/2,k*d*.43,h-1),(s*(w/2+.15),k*d*.20,h/2),(s*w/2,k*d*.43,1)],.76,'string',4)
            box(0,s*d*.5,3,w-4,.48,1,'string')
        with frame(18,9,h,.75):
            box(0,0,0,77,39,.3,'bone')
            printtype(0,2,.41,NAMES[i+7],10,'pencil',-4,.31)
        x=u(-w*.25,-w*.06);y=u(-d*.20,d*.23)
        for p,k in [(x,0),(y,90)]:
            with frame(a=k):
                L=(d if not k else w)*.5
                wire([(p,-L,-.08),(p,-L-.65,3),(p,-L-.9,h-2),(p,-L+.7,h+.54),(p,L-.7,h+.54),
                      (p,L+.75,h-1.5),(p,L+.8,1),(p,L,.3)],1.06,'string',7)
        parcel_marks(i,w,d,h,x,y)
        loose_binding(i,w,d,h,x)
        wire([(x+2,y+4,h+2),(x,y,h+4),(x-10,y-5,h+1),(x-15,y-21,h+2),(x-20,-d/2+6,h+1)]
            +([(x-22,-d/2-3,h-3),(x-23,-d/2-7,h*.51)] if i<N_KNOT else []),.91,'string',6,3)

def catalogues():
    z=0
    for i,(w,d,h,a,m,title) in enumerate([
            (293,223,52,2,'claret','FOURNITURES  •  1938'),
            (285,228,42,-6,'blue','MOUVEMENTS'),
            (263,206,62,5,'moss','TARIF   DES   PIÈCES'),
            (238,195,36,-13,'hide','Nº  6     PENDULES')]):
        with frame([977,944,995,951][i],340-i*7,z,a):
            with batch('Clothbound '+str(i)):
                worn_books(i,w,d,h)
                box(0,2,2,w-8,d-12,h-4,'paper',1.8)
                for H in (0,h-4): box(0,0,H,w,d,4,m,1.25)
                box(0,-d/2+3,0,w,17,h,m,6.3,r=8,n=4)
                for X in (-w*.42,-w*.39,w*.39,w*.42):
                    box(X,-d/2-5.5,3,2.3,1,h-6,'gilt',.46)
                with frame(0,-d/2-5.7,h*.51,0,90):
                    box(0,0,0,w*.64,h*.72,.7,'pen',.2)
                    printtype(0,0,.78,title,12.5,'gilt')
                for j in range(17):
                    box(1,2,u(5,h-5),w-6,d-11,.48,R.choice(['news','husk','bone']))
                for j in range(2 if i<3 else 0):
                    x=(-1)**j*(w/2-6)
                    for l in range(8):
                        wire([(x,-d/2-4,u(4,7)),(x+u(-5,5),-d/2-5,u(1,5)),(x+u(-6,6),-d/2-7,u(1,4))],.56,'string',4)
        z+=h
    return z

def moving_seconds(i,r):
    # Key the entire transform about a true pivot, with a short step and recoil.
    global T
    origin=T.copy()
    T=Matrix.Identity(4)
    with batch('Recette • test running') as b:
        box(0,r*.209,26.5,1.29,r*.958,.74,'red',.22)
        loop(0,-r*.24,26.91,3.72,3.66,.91,'red',16,5)
        box(0,r*.577,26.5,1.81,r*.15,.8,'red',.19)
    T=origin
    ob=b.ob
    ob.location=origin.translation*.001
    ob.rotation_mode='QUATERNION'
    for j in range(-1,7):
        for offset,theta in [(0,0),(1.5,-6.45),(3,-6)]:
            mat=origin.to_3x3()@Matrix.Rotation(rad(-133-j*6+theta),3,'Z')
            ob.rotation_quaternion=mat.to_quaternion()
            ob.keyframe_insert('rotation_quaternion',frame=9+24*j+offset)
    for fc in ob.animation_data.action.fcurves:
        for kp in fc.keyframe_points:kp.interpolation='LINEAR'

def movement_wheel(x,y,z,r,teeth,m):
    with frame(x,y,z):
        loop(0,0,0,r-.87,r-.87,.98,m,teeth,5)
        for a in range(5):
            with frame(a=72*a):
                box(0,r*.48,-.63,1.39,r-.9,1.26,m)
        for a in range(teeth):
            with frame(a=360*a/teeth):
                box(0,r,-.52,1.16,1.77,1.04,m)
        disc(0,0,-.76,r*.21,1.82,m,12,.29)
        disc(0,0,1,1.25,1.15,'nickel',9,.13)
        box(0,0,2.13,1.86,.38,.11,'iron',0,24)

def clock(i,r,m):
    with batch('Bench clock '+str(i)):
        if i!=1:
            for s in [-1,1]:
                wire([(s*r*.43,0,r*.36),(s*r*.62,-4,3)],2.8,'brass')
                disc(s*r*.62,-4,0,6,4,'brass',16,1)
                disc(s*r*.62,-4,4,3.67,4,'gilt',12,.6)
        with frame(0,0,r+(16 if i==1 else 7),0,90):
            # One clock lies almost on its side. Its hands and glass have come off.
            with frame(a=-83 if i==2 else 0):
                turn([(r*.9,-23),(r*.966,-21),(r,-17),(r,-12),(r*1.013,-11),
                      (r*1.013,-9.2),(r,-9),(r,11),(r*1.012,12),(r,14),(r*.966,18),(r*.91,20)],
                     m,56,paint=[None]*4+['brass']+[None]*3+['brass'])
                disc(0,0,20,r*.921,2,'brass',56,.49)
                disc(0,0,22,r*.823,1,['bone','paper','iron'][i],56)
                loop(0,0,22,r*.87,r*.87,1.79,'gilt',56)
                loop(0,0,23.19,r*.779,r*.779,.42,'brass',56,5)
                c='pen' if i!=2 else 'bone'
                for j,t in enumerate(ring(60)):
                    with frame(a=-j*6):
                        box(0,r*.739,23.02,1.55 if j%5==0 else .72,4 if j%5==0 else 2,.15,c)
                    if j%5==0 and (i!=2 or j%15==0):
                        number=str(j//5 or 12) if i!=1 else ('XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI')[j//5]
                        printtype(.588*r*sin(t),.588*r*cos(t),23.28,number,r*(.28 if i==0 else .226),c)
                if i==2:
                    disc(0,0,23.08,r*.497,1,'pen',40,.34)
                    movement_wheel(1,-4,24.66,11,28,'gilt')
                    movement_wheel(-8,8,26.12,7,18,'copper')
                    movement_wheel(8,7,25.91,5,14,'nickel')
                    wire([(-19,0,27),(-12,-1,27),(0,-4,27),(9,-3,27),(14,-6,27)],1.44,'brass',6)
                    disc(0,0,24,2.33,4.46,'gilt',13,.46)
                else:
                    for j,t in enumerate([11+i*7,89-i*6]):
                        with frame(a=t):
                            length=r*(.49+j*.212)
                            wire([(0,-r*.139,23.9+j*1.4),(0,length*.73,23.9+j*1.4),(0,length,23.89+j*1.4)],
                                 lambda f:1.36-f*.72,c,7,5)
                            if i==0:
                                loop(0,length*.63,23.9+j*1.4,2.63,4.93,1.18,'iron',14,5)
                            else:
                                bead(0,length*.69,23.9+j*1.4,2.52,6.4,.74,c,8,4)
                    disc(0,0,23.4,2.77,5.4,'gilt',16,1)
                    printtype(0,-r*.32,23.21,'8 JOURS',5.05,'pencil')
                    for s in (-1,1):
                        disc(s*r*.34,-1,23,.96,1.04,'brass',12,.33)
                    if i==0:
                        moving_seconds(i,r)
                        bead(0,0,30.8,r*.85,r*.85,2.34,'glass',42,6)
                        loop(0,0,28.72,r*.858,r*.858,2.85,'nickel',52,7)
                        turn([(r*.888,19),(r*.90,22),(r*.889,29),(r*.849,30),(r*.841,28),(r*.837,22)],'brass',48,cap=False)
        if i==0:
            wire([(-r*.55,0,r*1.7),(-r*.45,-1,r*2.28),(0,-4,r*2.47),(r*.45,-1,r*2.28),(r*.55,0,r*1.7)],2,'nickel',7,4)
            for s in (-1,1):
                with frame(s*r*.58,0,r*(1.99+s*.05),0,0,34*s+6):
                    turn([(6,-17),(4,-3),(r*.49,-3),(r*.5,0),(r*.47,6),(r*.40,11),(r*.3,15),
                          (8,17),(6,17),(4,20)],'nickel',32,paint=['brass','iron','brass'])
                    disc(0,0,19,4.49,4,'brass',16,.63)
                    box(0,0,23,6,.85,.14,'ink',0,71)
                    loop(0,0,0,r*.49,r*.49,1.17,'silver',32)
            wire([(0,15,2*r-4),(3,14,2*r+3),(5,0,2*r+9)],1.19,'iron',6)
            with frame(1,0,2*r+9,0,0,90):disc(0,0,0,3.7,8.1,'brass',14,.74)
            for s in [-1,1]:
                with frame(s*27,21,r+7,0,-90):
                    disc(0,0,0,6.38,14,'brass',16,.55)
                    box(0,0,14,17,4,8,'nickel',1.3)
        elif i==1:
            for j,(w,d,h,z) in enumerate([(2.64,69,6,0),(2.52,64,6,6),(2.38,60,9,12),(2.27,55,8,20)]):
                box(0,0,z,r*w,d,h,'brass' if j==1 else 'walnut',1.67,r=5)
            for s in (-1,1):
                box(s*r*.89,0,25,18,47,39,'hide',2.4)
                box(s*r,0,23,12,51,25,'walnut',2.5)
                for L in range(3):
                    box(s*(34.25+L*4.12),-24,28,1.22,1.3,32,'gilt',.56)
                box(s*r*.89,0,59,21,50,6,'hide',1.62)
            with frame(0,-33,10,0,90):
                box(0,0,0,54,9,1,'brass',.45)
                printtype(0,0,1.08,'12 • VI • 1928',5.2,'ink')
        else:
            with frame(r*.97,0,r+7,0,0,90):
                disc(0,0,0,5,13,'brass',18,.7)
                loop(2,0,14,8,8,1.18,'gilt',16,5)

def back_counter():
    tray()
    z=catalogues()
    for i,(x,y,Z,w,d,h,a) in enumerate([(845,86,0,182,131,78,-6),(859,93,78,158,123,61,15),
            (1078,78,0,202,138,68,7),(1092,67,68,161,100,47,-13),
            (610,391,101,185,103,70,1),(586,397,171,151,97,47,-5)]):
        with frame(x,y,Z,a):parcel(i,w,d,h)
    for i,(x,y,Z,r,a,m) in enumerate([(961,288,z,62,-23,'claret'),(576,121,10.56,48,-16,'walnut'),(1092,63,115,38,-31,'brass')]):
        with frame(x,y,Z,a):
            if i==2:
                with batch('Broken foot • service prop'):
                    with frame(-16,-7,0,11):
                        box(0,0,0,44,33,11,'husk',1.16)
                        box(0,-16.73,2,38,.6,7,'news')
                        with frame(0,-17.24,5.5,0,90):
                            printtype(0,0,0,'PIÈCES',5)
                with frame(0,0,5.6,0,0,13):clock(i,r,m)
            else:clock(i,r,m)

def spoon():
    # Sheffield plate worn through at the high spots. Oval, drawn in at the neck.
    with batch('Teaspoon • bowl, fluted stem and shell'), frame(-6,-50,6.91,-5):
        def oval(f,t):
            return (18.6*f*cos(t),(11.96-2.7*f*cos(t))*f*sin(t),6.48*f*f+.56*f*cos(t))
        bowl=[]
        for f,h in [(.08,0),(.35,0),(.55,0),(.72,0),(.88,0),(.98,0),(1,.125),(1.008,.47),
                    (1,.86),(.989,1.05),(.955,1.16),(.84,1.17),(.64,1.14),(.5,1.14),(.24,1.13),(.08,1.12)]:
            bowl.append([(x,y,z+h) for x,y,z in [oval(f,t) for t in ring(48)]])
        skin(bowl,'silver')
        path=[(16,0,7.07,3.34,1),(20,0,8.03,2.67,.94),(26,0,9,2.39,.83),(43,0,10.14,2.42,.79),
              (53,0,10.37,2.63,.86),(67,0,9.08,3.24,.91),(86,0,4.03,4.23,.93),(99,0,-.5,5.88,1.03),
              (107,0,-2.42,7.3,1.13),(114,0,-2.54,7.99,1.06),(120,0,-1.52,6.48,.96),
              (123,0,-.72,3.9,.82),(124.5,0,0,.49,.37)]
        curves=spline([p[:3] for p in path],4)
        sizes=spline([p[3:] for p in path],4)
        rows=[[(x,y+w*cos(t),z+h*sin(t)) for t in ring(16)] for (x,y,z),(w,h) in zip(curves,sizes)]
        skin(rows,'nickel')
        for s in (-1,1):
            wire([(x,y+w*s*.715,z+h*.71) for (x,y,z),(w,h) in zip(curves,sizes)],.22,'silver',6)
            wire([(108,0,-1.33),(114,s*3,-1.53),(118,s*3.26,-1.02),(120,s*1.66,-.34),(118,0,-.25),
                  (115,s*1.33,-1.27)],.38,'silver',6,4)
            for i in range(4):
                x=101+3*i
                bead(x,5*s*(1+i*.06),-1.3-1.1*sin(pi*i/5)+.93,.53,.53,.44,'silver',7,3)
        for i in range(42):
            a=u(0,tau); f=u(.15,.89)
            wire([(x,y,z+1.16) for x,y,z in [oval(f,a+.044*j) for j in range(R.randint(2,6))]],u(.014,.044),'nickel',3)
        spoon_pool()
        for i in range(9):
            x=u(-6,1);y=u(-3,3)
            h=6.48*((x/18.6)**2+(y/12)**2)+1.15+.56*x/18.6
            bead(x,y,h,u(.15,.84),u(.18,1.02),.26,'caramel',8,4)

def saucer_z(x,y):
    r=sqrt(x*x+y*y)
    path=[(0,4.25),(30,4.25),(32,5.66),(44,6),(53,7.4),(62,9.85),(76,15.5),(78,14.35),(79,0)]
    for (a,b),(c,d) in zip(path,path[1:]):
        if a<=r<c: return b+(r-a)/(c-a)*(d-b)
    return 0

def sugar():
    with batch('Deux sucres • chipped and wet'):
        for i,(x,y,a,S) in enumerate([(-49.5,-26.1,17,14.7),(-38.5,-46,-33,15.8)]):
            h=saucer_z(x,y)
            t=math.atan2(y,x)
            with frame(x,y,h,math.degrees(t),0,-14 if i==0 else -18), frame(a=a):
                sugar_cube(i,S)
        for i in range(N_GRAINS):
            t=u(3.41,4.22); r=u(48,73)
            x=r*cos(t);y=r*sin(t)
            w=u(.49,1.63)
            box(x,y,saucer_z(x,y)-.065,w,w*.82,w*.75,R.choice(('soak','sugar')),w*.12,u(0,90))
        for j in range(20):
            t=u(3.56,4.15); r=u(48,69)
            x=r*cos(t);y=r*sin(t)
            with frame(x,y,saucer_z(x,y),math.degrees(t),0,-15):
                bead(0,0,0,u(.37,2.4),u(.38,1.47),u(.09,.43),'tannin',8,3)

def linen_coord(i,j,k):
    x=i*79.4-39.7;y=j*78-39
    amp=(.63+.43*sin(7*j))*(1-i*.48)
    # Compressed under the biscuit, billows and runs out around its margins.
    load=min(1,max(.08,((i-.48)**2*6+(j-.38)**2*10)-.62))
    z=(.4+1.38*k+amp*(1.15+sin(x*.22+y*.152)+.37*sin(x*.56+y*.065))+
            1.06*(1-j)**4*(.62+sin(9*i)**2)+.43*sin(y*.29+x*.176)**2)
    z=min(z,(k+1)*1.59+load*2.9)
    if i>.83 and j>.48:
        z-=max(0,i-.83)*5*(j-.48)
    return (x+sin(y*.24)*1.1+k*1.17+.74*sin(x*.17+y*.091),y+.66*cos(x*.248)+k*1.21,z)

def linen():
    with batch('Darned linen • folded serviette'),frame(-82,-47,0,5):
        point=linen_coord
        stray_threads()
        cloth_corners()
        for k in [0,1,2]:
            rows=[[point(i/42,j/30,k) for i in range(43)] for j in range(31)]
            skin(rows,'linen',False,True,False)
            rim=rows[0]+[row[-1] for row in rows[1:]]+rows[-1][-2::-1]+[row[0] for row in rows[-2:0:-1]]
            skin([[(x,y,max(0,z-1.68)) for x,y,z in rim],rim],'linen',False,True)
            wire(rim+[rim[0]],.51,'linen',5)
        for p in (.037,.078,.092,.133,.825,.852,.913):
            for d in (0,1):
                r=1.12 if p in (.037,.133,.913) else .42
                strips=[]
                for j in range(69):
                    row=[]
                    for s in (-r,r):
                        X=p+s/80
                        x,y,z=point(*((X,j/68) if d else (j/68,X)),2)
                        row.append((x,y,z+.142))
                    strips.append(row)
                skin(strips,'red' if p<.8 else 'blue',False,False,False)
        for i in range(42):
            x,y,z=point((i+.5)/42,.013,2)
            wire([(x-.6,y,z+.29),(x+.6,y,z+.31)],.091,'string',4)
        for i in range(31):
            a=.175+i*.0058
            wire([(x,y,z+.29) for x,y,z in [point(a+.012*sin(j),.71+.02*j,2) for j in range(7)]],.31,
                'bone' if i%3 else 'string',4)
        for i in range(118):
            x,y,z=point(u(.04,.94),0,2)
            wire([(x,y,z),(x+u(-1,1),y-1,z-.4),(x+u(-1.7,1.7),y-u(1.1,2.96),z*.78)],.071,'string',3)

def biscuit():
    R.seed(SEED+32)
    with batch('Petit beurre • broken edge'),frame(-88,-59,4.78,-11):
        nx,ny=82,56
        # Map strips of baked dough into fluted edges. Three overlapping bite arcs.
        holes=[(x+u(-.36,.36),y+u(-.32,.32)) for x in (-13,-4,5,14,22) for y in (-10,10)]
        def bitten(y):
            return max(-27.45,max(-30.5+sqrt(max(0,r*r-(y-k)**2)) for k,r in [(-10,9.4),(-2,13.6),(8,11.2)]))
        def missing(x):
            return max(-18,max(-20+sqrt(max(0,r*r-(x-k)**2)) for k,r in [(-21,9),(-13,12.8),(-5,10.7),(1,7.5)]))
        def top(x,y):
            d=min(27-abs(x),17.3-abs(y))
            h=8.19-.23*cos((y+x)*.17)-.11*sin(y*.87+x*.42)+.13*sin(.49*x-.67*y)
            h+=.46*exp(-.76*(d-1.93)**2)-.41*exp(-1.52*(d-4.3)**2)
            h-=1.36*max(0,(1.5-d)/2.1)**1.75
            if abs(y)>7:
                for X,Y in holes:
                    h-=.91*exp(-.91*((x-X)**2+(y-Y)**2))
            h-=max(0,min(1,1.4-min(x-bitten(y),y-missing(x))))*.51
            return h
        rows=[]
        for j in range(ny+1):
            y=j*34/ny-17
            row=[]
            for i in range(nx+1):
                f=i/nx
                x=bitten(y)*(1-f)+27*f
                edge=max(0,abs(y)-14)
                x+=(-.145*edge*edge+.52*sin(y*1.19))*f**8+.095*edge*edge*(1-f)**7
                Y=y+.55*sin(x*1.16)*(y/17)**9-.16*max(0,abs(x)-24)**2*(y/17)**5
                if x<9:
                    Y+=max(0,missing(x)+17)*((1-y/17)/2)**3.26
                    if j==0 and x<6: Y+=u(-.75,.59)
                Z=top(x,Y)+u(-.13,.13)
                if i==0: x+=u(-.58,.46); Z+=u(-.59,.19)
                row.append((x+u(-.12,.12),Y+u(-.1,.1),Z))
            rows.append(row)
        start=len(B.f)
        skin(rows,'butter',False,True,False)
        # Thin browned ridge, broken into islands around blisters.
        for j,row in enumerate(rows[:-1]):
            for i,(x,y,z) in enumerate(row[:-1]):
                d=min(27-abs(x),17.3-abs(y))
                if ((d<1.27+.26*sin(x*3+y*1.61) or abs(d-4.1)<.37) and
                    sin(x*.87)+cos(y*1.14)+sin(x*9-y*6)<.95):
                    B.m[start+j*nx+i]=B.materials.setdefault('toast',len(B.materials))
        hairline_cracks(top)
        rim=rows[0]+[row[-1] for row in rows[1:]]+rows[-1][-2::-1]+[row[0] for row in rows[-2:0:-1]]
        sides=[]
        for z,scale in [(.08,.953),(.63,.983),(1.28,.997),(3,1.012),(5.1,1.01),(6.32,1)]:
            row=[]
            for x,y,h in rim:
                r=.77 if (x<-15 and abs(y)<16.5) or (y<-5 and x<7) else .21
                row.append((x*scale+u(-r,r),y*scale+u(-r,r),min(z,h*.95)+u(-r,r)))
            sides.append(row)
        sides.append(rim)
        for i,m in enumerate(('baked','baked','toast','toast','toast','butter')):
            j=len(B.f)
            skin(sides[i:i+2],m,False,True)
            for k,(x,y,h) in enumerate(rim):
                if x<-15 or (y<-5 and x<7): B.m[j+k]=B.materials.setdefault('crumb',len(B.materials))
        B.mesh(sides[0][::-1],[tuple(range(len(rim)))],'toast')
        for x,y in holes:
            if y<missing(x)+1:continue
            bead(x,y,top(x,y)-.04,.64,.71,.31,'baked',9,3)
        # Embossed flour stamp. Very slight contrast, tiny ridges catch the key.
        curve_type(lambda x,y:top(x,y)+.055,4.1,.68,'BEURRE',7.3,'baked')
        for j in range(180):
            x,y=u(-21,25),u(-15.7,15.7)
            if x<bitten(y) or y<missing(x): continue
            w=u(.097,.48)
            bead(x,y,top(x,y),w,w*u(.61,1.49),.228,R.choice(('baked','crumb','butter')),5,2)
        for j in range(123):
            y=u(-15,14)
            w=u(.32,1.49)
            bead(bitten(y)+u(-.51,.54),y,u(1,7.26),w,w*.82,w*.72,R.choice(('crumb','crumb','butter')),6,3)
        for j in range(156):
            x=u(-19,5.3)
            w=u(.26,1.29)
            bead(x,missing(x)+u(-.85,.72),u(1,7.15),w,w*.83,w*.69,R.choice(('toast','crumb','crumb')),6,3)
        for j in range(N_CRUMBS):
            x,y=u(-24,4),u(-20,-14)
            if j>17: x,y=u(-32,-24),u(-20,18)
            w=u(.44,1.68)
            with frame(x,y,u(-.3,.74),u(0,360)):
                bead(0,0,0,w,w*.72,w*.79,R.choice(('butter','crumb','toast')),6,3)
                for l in range(4):
                    bead(u(-w,w),u(-w,w)*.55,w*.24,w*.44,w*.42,w*.57,'crumb',5,2)
    # Fallen flakes on the mat beyond the fold
    with batch('Sweep of crumbs'):
        for i in range(N_MAT_CRUMBS):
            x,y=R.choice([(-108,-91),(-114,-90),(-49,-89),(-37,-87),(-124,-24)])
            x+=u(-3.5,8);y+=u(-2.6,3.8)
            w=u(.25,1.07)
            bead(x,y,w*.49,w,w*u(.65,1.23),w*.57,R.choice(['butter','crumb','toast']),6,3)

# The bookkeeper's end of the work top.
def ledger():
    with frame(645,-247,0,-10):
        with batch('Journal des entrées'):
            box(0,0,0,352,248,5,'claret',2)
            box(0,0,.5,24,252,9,'hide',3.8)
            for s in (-1,1):
                start=len(B.v)
                x=s*85
                box(x,0,4,164,240,21,'news',1.8)
                for h in range(6,25,2):
                    box(x,u(-.8,.8),h,u(163,165),u(240,242),.49,R.choice(['paper','news','bone']))
                with frame(x,0,25):
                    q=sheet(165,241,0,'ruled',3.8,False,.39,False,16)
                    for y in range(-96,98,12):
                        stroke([(i,y) for i in range(-78,79,6)],q,'blue',.91)
                        if y<-18 and s==1:continue
                        for j,l in [(-71,u(9,15)),(-44,u(30,48)),(14,u(12,23)),(55,u(11,20))]:
                            scribble(j,y+1,l,q,'ink' if R.random()<.76 else 'pencil',u(3.8,6.9))
                    for i in (-51,9,46,49):
                        stroke([(i,y) for y in range(-100,102,10)],q,'red',1.13)
                    ledger_ink(q,s)
                    curve_type(q,0,107,'ENTRÉES   /   OCTOBRE  1964' if s<0 else 'SORTIES   •   CAISSE',8,'rust')
                bend_pages(start)
        with frame(-84,-17,30.37,-8,0,-2.2):spectacles()
        with frame(102,-54,28.73,-21,0,3.54):pencil(1,115)
        marginalia()
        ledger_bits()

def spectacles():
    with batch('Spectacles • repaired temple'):
        for s in [-1,1]:
            x=s*33
            loop(x,0,4.68,25,21.3,1.47,'hide',40,9)
            loop(x,0,4.69,23.72,20.1,.55,'gilt',38)
            bead(x,0,4.4,24.35,20.37,1.7,'glass',32,6)
            wire([(s*56,7,4.77),(s*62,7,5),(s*62,2,3),(s*56,1,1.69),
                    (s*28,s*5,1.2),(s*4,1,1.18),(-s*25,2,1.13),(-s*44,13 if s>0 else 8,1.05)],.98,'brass',7,3)
            wire([(-s*26,2,1.28),(-s*40,11 if s>0 else 6,1.5),(-s*48,15 if s>0 else 7,1.37)],1.45,'hide',8,3)
            wire([(s*9,-3,4.58),(s*9,-9,3),(s*8,-10,1.45)],1.05,'brass',6)
            disc(s*60,7,5,1.49,1,'gilt',10)
        wire([(-10,6,4.7),(-6,8,7),(0,8,8.3),(7,7,6),(10,5,4.68)],1.45,'brass',8,5)

def pencil(i,l):
    with batch('Crayon '+str(i)),frame(-l/2,0,3.38,0,0,90):
        turn([(.2,0),(1.16,4.7),(3.82,16),(3.82,l-11),(3.57,l-6),(3.55,l-1.6),(2.74,l)],'red' if i else 'blue',6,
            paint=['pencil','husk',None,'husk',None,'husk'])
        for j in range(22):
            t=u(0,tau)
            bead(3.32*cos(t),3.32*sin(t),l-u(.7,11),.55,.55,u(.57,1.64),'husk',5,2)
        disc(0,0,l,1.03,.15,'pencil',8)
        for h in [l-23,l-21]:
            disc(0,0,h,3.86,1,'gilt',6)

def nib_pen():
    with batch('Porte-plume • celluloid'),frame(0,0,5.08,0,0,90):
        turn([(2.88,18),(3.13,19),(3.64,21),(4.18,22),(3.87,29),(4.04,37),(5,39),(5.14,43),
            (5.04,72),(4.56,100),(3.75,115),(3.49,118),(2.77,120),(1.67,121)],'pen',24,
            paint=['gilt','pen','brass',None,None,None,'gilt',None,None,None,'gilt'])
        for h in [42,44,46]:
            disc(0,0,h,5.18,.68,'brass',24)
        rows=[]
        for z,w in [(0,.24),(4,1.55),(9,3.5),(12,3.91),(16,3.11),(20,2.91)]:
            rows.append([(-2.75+(w*.36)*(i/5)**2,i*w/5,z) for i in range(-5,6)])
        skin(rows,'gilt',False,True,False)
        wire([(-2.85,0,0),(-2.85,0,10)],.146,'ink',5)
        bead(-2.82,0,9,.28,.69,.69,'ink',9,4)
        bead(-2.27,0,2,.49,.73,2.45,'indigo',10,4)
        for s in (-1,1):
            wire([(-2.69,s*.5,5),(-2.52,s*2.02,10),(-2.48,s*1.67,14),(-2.655,s*.65,16)],.183,'brass',5,3)
        wire([(-3.39,0,17),(-3.44,0,21)],.33,'gilt',5)
        pen_flourish()

def inkwell():
    # Pressed blue-black glass. The shoulder flows from a soft rectangle
    # into a threaded neck. No extra light path for most of the dark ink.
    rr=random.Random(SEED+18)
    steel=finish_material('bottle glass',(.017,.021,.047),.15,.126,.008,88,1278)
    p=craft.principled(steel)
    p.inputs['Transmission Weight'].default_value=.168
    p.inputs['IOR'].default_value=1.54
    p.inputs['Coat Weight'].default_value=.68
    p.inputs['Coat Roughness'].default_value=.071
    craft.glaze(steel,.54,0)
    mark=finish_material('leaked',(.019,.017,.035),.12)
    craft.principled(mark).inputs['Coat Weight'].default_value=.85
    halo=finish_material('blotter',(.058,.037,.073),.56)
    craft.principled(halo).inputs['Alpha'].default_value=.58
    with batch('Encrier'):
        prof=[(18,0,5),(20.2,.03,5.3),(21.7,.81,5.3),(22.83,2.12,5.3),
              (23,3.11,5.3),(22.9,3.91,5.3),(22.52,4.71,5.3),(22.38,5.61,5.3),(22.51,6.44,5.3),
              (22.77,8,5.3),(22.87,26,5.3),(22.72,30,5.21),(22.21,32.37,4.86),(21.36,33.95,4.5),
              (20.31,35.11,4.12),(19,36.22,3.27),(16.1,37.3,2.5),(13.3,38.4,2),(12.11,39.4,2),
              (11.89,40.1,2),(11.55,42,2),(11.5,46.66,2),(11.8,47.51,2),(12.66,48,2),(13.2,48.81,2),
              (13.28,50.1,2),(12.91,51.13,2),(11.65,51.81,2),(10.65,51.55,2),(9.81,50.37,2),
              (9.51,46.17,2),(9.26,44.4,2),(9.18,42.12,2)]
        def where(t,r,z,power):
            R=r/(abs(cos(t))**power+abs(sin(t))**power)**(1/power)
            return (R*cos(t),R*sin(t),z)
        rows=[[where(t,r,z,n) for t in ring(88)] for r,z,n in prof]
        skin(rows,'bottle glass')
        turn([(8.9,42),(9.38,44),(9.4,44.74),(8.8,44.4),(7.2,44.31)],'leaked',48)
        wire([(11.98*cos(t),11.98*sin(t),41.66+t*.353) for t in [i*.13 for i in range(128)]],.79,'bottle glass',7)
        loop(0,0,40.86,12.12,12.12,.53,'brass')
        for t0 in (1.79,3.34,4.17,5.64):
            wire([where(t0+.13*j,13.09,50.73,2) for j in range(7)],.39,'leaked',5)
        for t0 in (-1.93,-1.11):
            pts=[]
            run=15 if t0< -1.5 else 12
            for j,(r,z,n) in enumerate(prof[run:28]):
                t=t0+.03*sin(j*.57)
                pts.append(where(t,r+.185,z,n))
            wire(pts,lambda t:.36+.14*sin(t*9),'leaked',6,3)
        with frame(0,-22.97,19.5,0,90,-2.31):
            # A paper label with several impressions of offset type and smears.
            box(0,0,0,32.7,21,.29,'paper',.138,r=1.87,n=4)
            for w,h in [(29.9,18.7),(28.64,17.59)]:
                pts=[(x,y,.36) for x,y in rect(w,h,1.47,4)]
                wire(pts+[pts[0]],.138,'indigo',4)
            printtype(0,1.28,.41,'ENCRE',6.56,'indigo')
            printtype(0,-4.72,.42,'BLEU    NOIR',3.18,'ink')
            printtype(.3,6.62,.44,'•   30  ml   •',2.34,'ink')
            for s in (-1,1):
                stroke([(s*6,6.31),(s*12,6.31)],lambda x,y:.35,'indigo',.35)
                for x in (8,11):disc(x*s,6.36,.41,.44,.07,'indigo',8)
            for k in range(18):
                a=.31+.122*k
                stroke([(-12+(3+.08*k)*cos(t),-8+(3+.08*k)*sin(t)) for t in [a+j*.19 for j in range(6)]],
                       lambda x,y:.429,'blot bleed',.168)
            for X,Y in [(9.54,10.47),(-14.13,-8.67)]:
                for j in range(54):
                    w=rr.uniform(.1,.72)*(1 if j>3 else 2.5)
                    x=X+rr.uniform(-2.1,1.33);y=Y+rr.uniform(-2.52,.41)
                    bead(x,y,.38,w,w*rr.uniform(.7,1.4),.084,'blotter',6,2)
            wire([(9.47,10.44,.51),(9.58,9.23,.49),(9.47,6.73,.49),(9.84,4.85,.47)],
                    lambda f:.36-.24*f,'indigo',5,3)
            bead(9.79,4.78,.51,.4,.73,.27,'indigo',8,4)
        for x,y in [(-19,-19),(18,12)]:
            bead(x,y,-.25,8,5.5,.37,'leaked',12,4)
            for j in range(24):
                bead(x+rr.uniform(-7,8),y+rr.uniform(-10,8),-.19,rr.uniform(.31,1.77),rr.uniform(.43,1.3),.26,'leaked',8,3)
        # A few drips caught in the base moulding.
        for j in range(6):
            x=rr.uniform(-17,-7)
            bead(x,-22.86,rr.uniform(2.2,4.7),rr.uniform(.37,1.82),.44,.76,'indigo',9,4)
    with batch('Encrier • cap'),frame(42,3,.15,13):
        turn([(14,0),(15.4,1.5),(15.45,9),(14.81,11.15),(12.8,11.2),(12.74,3),(11.7,2.6)],'brass',32)
        disc(0,0,2.6,11.5,.45,'indigo',24)
        for t in ring(52): disc(15.36*cos(t),15.36*sin(t),2,.31,6,'gilt',4)
        for z in (5,7.5,10):loop(0,0,z,12.6,12.6,.49,'brass',27,4)
        for j in range(40):
            t=rr.uniform(0,tau)
            bead(13.7*cos(t),13.7*sin(t),11.2,rr.uniform(.15,.62),rr.uniform(.16,.55),.16,'leaked',6,3)

def newspaper():
    with batch('Gazette du soir'),frame(1016,-275,0,7):
        for j in range(9):
            with frame(u(-1,1),u(-.5,1),j*.74,u(-1.4,1.5)):
                q=sheet(268,223,0,'news',1.2,False,.67,False,6)
        printtype(0,83,7.78,'LE    COURRIER    DU    SOIR',18,'pencil')
        for Y in (64,66,99):
            stroke([(-124+4*j,Y) for j in range(63)],q,'ink',.96)
        for i in range(5):
            x=-123+i*50
            for j in range(42):
                y=55-3.65*j
                if j%16<2:stroke([(x,y),(x+40,y)],q,'pencil',2.05)
                elif not(i==1 and 4<=j<=17):
                    for k in range(3):
                        stroke([(x+15*k,y),(x+15*k+u(8,14),y)],q,'pencil',u(.39,1.4))
                else:
                    stroke([(x,y),(x+44,y)],q,'pencil',4.2)

def spike():
    with frame(610,-46,0,-3):
        with batch('Paid invoices on spike'):
            turn([(27,0),(29,2),(28,5),(18,7),(13,11),(8,13),(5,19),(5,24),(1.1,24),(1.05,144),(.12,152)],'brass')
            for i in range(N_SLIPS):
                with frame(u(-6,5),u(-5,4),24+1.49*i,u(-23,30)):
                    q=sheet(u(82,101),u(42,57),0,R.choice(['paper','news','bone','sage']),2.1,False,.53,True,9)
                    for j in range(3):
                        scribble(-32,10*j-14,u(27,54),q,'pencil')
                    if i>=N_SLIPS-N_PIN:
                        for x in (-4,0,4):
                            disc(x,0,q(x,0),.93,.079,'ink',8)

def leather(i,w,d,h,m,opened):
    with batch('Écrin '+str(i)):
        box(0,0,0,w,d,h,m,3,r=7,n=4)
        box(0,0,h-2,w+.43,d+.4,1.84,'brass',.58,r=8,n=4)
        box(0,0,h-.13,w-6,d-6,2,'claret' if i!=1 else 'paper',.9,r=6)
        case_marks(i,w,d,h)
        if opened:case_contents(w,d,h)
        with frame(0,d/2,h+1,0,-76 if opened else 0):
            box(0,-d/2,0,w,d,h*.63,m,4,r=9,n=4)
            box(0,-d/2,-.73,w-6,d-6,1.5,'linen',.68,r=7)
            if opened:
                presentation(w,d,h)
            for x in (-w*.32,w*.32):
                wire([(x-11,0,0),(x+11,0,0)],2,'brass',9)
        with frame(1,-d/2-1,h-4,0,90):
            box(0,0,0,24,13,2.2,'brass',.94,r=2)
            box(0,0,2,14.5,7,1,'pen',.48)
            box(0,0,3,10,6,3,'gilt',.94,-44 if i==2 else 0)
            for x in [-9.6,9.6]:disc(x,0,2,1.25,1.1,'gilt',9)
        for s in (-1,1):
            for j in range(int((w-17)/4)):
                box(-w/2+10+j*4,s*d/2,5,2.35,.55,.51,'string')

def spool(i,h,r):
    with batch('Bobine '+str(i)):
        turn([(r-1,0),(r,1),(r,4),(r-1,4.8),(r*.51,5),(r*.51,h-5),(r-.63,h-5),(r,h-4),(r,h-.5),
            (r-1,h),(4,h),(3,h-1),(3,3)],'husk',28)
        m=['blue','red','string'][i]
        disc(0,0,5,r-3,h-10,m,24)
        for j in range(19):
            loop(0,0,6+j*(h-12)/18,r-u(2,3),r-2.43,.83,m,14,3)
        loop(0,0,h,9,9,.61,'red',20,4)
        wire([(r-2,0,h*.44),(r+2,-5,h*.36),(r+4,-18,1),(r+6,-30,.54),(r+3,-41,.62)],.68,m,4,2)

def clip():
    path=[(1.6,-6,0),(1.6,7.5,0),(0,9,0),(-2,7.5,0),(-2,-9,.03),(0,-12,.1),(4,-10,.1),(4,9,.4),
          (2.3,12,.5),(-2,12,.44),(-4,10,.34),(-4,-4,.15)]
    wire(path,.46,R.choice(['brass','nickel','iron']),6,3)

def coin(i):
    m=('nickel','copper','brass')[i%3]
    r=[10,12.5,9.5][i%3]
    disc(0,0,0,r,1.54,m,36,.37)
    loop(0,0,1.55,r-.71,r-.71,.3,m,28,5)
    for t in ring(24):
        disc((r-1.8)*cos(t),(r-1.8)*sin(t),1.54,.245,.18,m,5)
    printtype(0,.5,1.65,['10','20','5'][i%3],8,'brass' if i%3!=2 else 'gilt')
    printtype(0,-4.65,1.67,'1962',2.51,'iron')
    coin_age(i,r)

def key(i):
    m='brass' if i else 'iron'
    with frame(z=1.97):
        loop(0,0,0,8,6.33,1.56,m,20)
        wire([(7,0,0),(40,0,0)],1.96,m,10)
        for x in [8.6,11,28,30.4]:
            with frame(x,0,0,0,0,90):disc(0,0,0,2.62,1.32,m,12,.32)
        for j in (0,1,2):
            box(33+2.5*j,-3,-1.28,2.51,7+j%2*3,2.61,m,.38)

def sundries():
    with batch('Counter • oddments'):
        for i in range(N_STAMPS):
            stamp(768+u(-37,39),-43+u(-24,23),.1+i*.42,u(-31,32),R.choice(['blue','red','moss']))
        for j in range(N_CLIPS):
            if j<3:
                x,y,a=[(135,109,45),(298,201,51),(384,113,-22)][j]
            else: x,y,a=u(471,541),u(-94,-71),u(-83,100)
            with frame(x,y,.64+(j%3)*.39,a):clip()
        for i in range(N_LOOPS):
            x,y=(u(685,712),u(87,183)) if i>3 else (u(997,1107),u(-149,-117))
            with frame(x,y,.89+.22*(i%3),u(0,360)):
                w,d=u(16,30),u(7,18)
                wire([(w*cos(t)+1.8*sin(3*t),d*sin(t)+1.3*cos(t*4),.53*sin(5*t)) for t in ring(24)+[0]],.82,
                    R.choice(['ochre','string','red']),5)
        for i,(x,y,z) in enumerate([(135,137,.12),(162,128,1.02),(143,126,2.23),(480,-151,.1),(457,-191,.1),(493,-129,.1)]):
            with frame(x,y,z,u(-50,67)):coin(i)
        for i,(x,y,z,a) in enumerate([(466,-389,.32,33),(486,-406,.07,8)]):
            with frame(x,y,z,a):key(i)
        for x,y in [(516,-51),(837,123),(1100,97),(519,371)]:
            bead(x,y,.025,38,33,.045,'dust',24,3)
        for x,y,r in [(655,13,27),(472,-277,25),(219,33,24.6)]:
            ring_marks(x,y,r)


def counter():
    ledger()
    newspaper()
    spike()
    for i,(x,y,z,a,w,d,h,m,op) in enumerate([
        (977,-243,7,12,149,76,32,'claret',True),(868,-88,0,8,126,69,33,'moss',False),
        (1041,-52,0,-7,169,65,30,'hide',False),(1035,-66,50,3,134,61,33,'pen',False),
        (855,90,140,-3,107,68,34,'blue',False)]):
        with frame(x,y,z,a):leather(i,w,d,h,m,op)
    for i,(x,y,h,r) in enumerate([(696,10,67,18),(682,89,49,15),(1160,-97,57,22)]):
        with frame(x,y):spool(i,h,r)
    with frame(719,-77,.3,18):pencil(0,118)
    with frame(151,190,.54,9):inkwell()
    with frame(331,106,1.83,-31):nib_pen()
    sundries()

# A small specimen of the owner's round hand. Coordinates in tenths of cap height.
# Width, then one or more continuous gestures. Upstrokes carry less graphite.
HAND={
'M':(11,[(-2,6),(2,10),(1,0),(.7,1),(5.7,10),(5,1),(5,2),(10,10),(9,.4),(12,1.4)]),
'P':(8,[(-1,7),(2,10),(2.1,.6),(.7,-1)],[(0,8),(3,10.4),(7.8,9.8),(8,7),(5,5),(1,4.7)]),
'D':(10,[(2,10),(1,.1)],[(-1,8),(4,10.1),(8.6,8.4),(9.2,3.3),(5,.27),(-1,0),(1,1.6)]),
'R':(9,[(1,8),(1,.2)],[(0,8.3),(3,10),(7,9.4),(7,6),(4,4.6),(.8,4.8),(4.2,4),(6,1),(9,-.2)]),
'L':(8,[(6,7),(6.5,10),(3.6,9.3),(2,3),(.5,.3),(-1,0),(2,.7),(6,0),(8,1)]),
'S':(8,[(7,7),(7.7,10),(4,10.5),(1,8),(2,6),(6.8,3.6),(6,.8),(1.5,-.3),(-.4,1.8)]),
'V':(8,[(-1,7),(1,10),(3,0),(8,10)]),
'a':(6,[(5,4.7),(3,5.6),(.4,3),(.3,.9),(2,0),(5,4.6),(5,5),(4.5,.3),(6,.8)]),
'b':(6,[(0,1),(1,8),(2,10),(3.2,9),(2.1,6),(0,2),(.8,.1),(4,1.4),(5,4.6),(3,5),(2,3),(4,2),(6,3)]),
'c':(5,[(4,3.6),(4.1,5.2),(2.2,5.2),(0,2.7),(.7,.24),(2.5,0),(5,1.5)]),
'd':(6,[(5,4.6),(2,5.3),(0,1.8),(1,.1),(3,.8),(5,5),(5.8,10),(5,7),(4.8,.3),(6,.9)]),
'e':(5,[(0,1.4),(3,3.2),(3.4,5),(2.1,5.4),(.2,3.1),(.5,.7),(2.3,0),(5,1.25)]),
'f':(5,[(-1,3),(3,7),(3.5,10),(1.2,8.7),(.8,3),(1,-5),(2.1,-6),(3,-2),(.9,.7),(5,.9)]),
'g':(6,[(5,4.7),(3,5.6),(.4,3),(.3,.9),(2,0),(5,4.6),(5,5),(4.2,-4),(2,-5),(.5,-4),(6,1.4)]),
'h':(6,[(0,.6),(2,7),(2,10),(1.4,9),(-.1,0),(2.8,5),(4.6,4.4),(4.8,.25),(6,1.5)]),
'i':(3,[(0,1.4),(1.4,5.35),(1,.8),(2,.3),(3.4,1.5)],[(1.4,7.43),(1.8,8.22)]),
'j':(3,[(0,2),(1.7,5.3),(1,-3),(-.5,-5),(-2,-4),(3,1.3)],[(1.3,7),(1.4,8)]),
'l':(3,[(0,1),(2,6),(2.5,10),(.7,8.6),(.1,3.7),(.7,.3),(3,1.3)]),
'm':(9,[(0,1),(1,5.4),(.5,.1),(3.4,5.6),(4,.1),(6.4,5.1),(7.6,4.4),(7.5,.6),(9,1.15)]),
'n':(6.5,[(0,1.17),(1.23,5.35),(.55,0),(2,3.64),(4.4,5),(4.94,3.1),(4.84,.12),(7,1.43)]),
'o':(5.4,[(4.3,4.7),(2.35,5.3),(.2,3),(.62,.48),(3,.2),(4.4,3.7),(3,5.4),(3.1,4),(5.7,3.5)]),
'p':(5,[(0,1),(1.37,5.1),(.2,-5),(.1,0),(2.9,5.1),(4.8,4),(3.4,.8),(1.4,.3),(5,1.3)]),
'q':(6,[(4.3,4.7),(2.35,5.3),(.2,3),(.62,.48),(3,.2),(4.4,4.6),(4.3,-3),(5,-4),(6,1.3)]),
'r':(4.9,[(0,1.36),(1.4,4.2),(.9,5.7),(.18,4.6),(1.4,4.0),(3.8,4.9),(3,1),(4,.3),(5.5,1.36)]),
's':(5,[(0,1.33),(3.7,5.5),(2.8,4.4),(4.1,1.3),(2,.1),(.84,.76),(5,1.9)]),
't':(4,[(0,2),(2,8),(1.2,1.7),(2.2,.2),(4.2,1.8)],[(-.4,5),(4.1,5.8)]),
'u':(6,[(0,1),(1,5.7),(.6,.7),(2,.3),(4.4,5.3),(4.4,1),(6,1.3)]),
'v':(5,[(0,1),(.7,5),(1.7,.1),(4.3,4.6),(4,5.4),(3.4,4),(5.2,3.1)]),
'x':(5,[(0,5.3),(4.3,.3)],[(4.3,5),(-.1,.1),(1,-.2)]),
'y':(6,[(1,5.5),(.5,1.7),(1.7,.1),(5,5),(4,-3),(2,-5),(.1,-3.7),(6,1.5)]),
'z':(5,[(0,4),(4,5),(.3,.7),(4.6,.7),(4,-3),(2,-4),(1.8,-3),(5.6,1)]),
'.':(2.8,[(.58,.2),(1.32,.81),(.3,.53)]),
',':(2.8,[(.81,.63),(.1,-1.06)]),
' ':(4,),
'/':(4.7,[(0,-.6),(4,10.3)]),
'-':(5,[(.3,3),(4,3.6)]),
'0':(7,[(4.3,9.6),(1,7),(.5,1.6),(3,0),(5.6,3.2),(5,9),(2.7,9.5)]),
'1':(5,[(-.36,6.6),(3.6,10),(2,.3),(2.4,-.36)]),
'2':(7,[(0,6.1),(2,9.3),(4.5,9.8),(5.6,7),(2,2.5),(.1,.2),(6,.4)]),
'3':(7,[(0,8),(2.8,10.15),(5.8,9.76),(5,7.2),(1.9,5.18),(5.5,5.16),(6,2.5),(2.48,-.26),(-.36,1.02)]),
'4':(7,[(4,10),(.1,3.6),(6,3.4)],[(5,7),(4,.1)]),
'5':(7,[(6.3,10.6),(1,9.7),(.6,5),(3.6,5.8),(5.7,4.6),(5,1.5),(2,-.1),(0,1)]),
'6':(7,[(5,10),(2.1,8.2),(.41,4.6),(.7,1.8),(3,.1),(5.3,1.9),(5,5),(2.6,5.2),(1,3.6)]),
'7':(7,[(.28,8.61),(.75,10),(6.54,10.26),(2,0)],[(1,4.48),(5.72,4.94)]),
'8':(7,[(4,5),(1,8),(2,10),(5,10),(5.6,8),(.6,2.7),(1.5,.24),(4,.14),(6,3),(3.7,5.6)]),
'9':(7,[(5,9),(3.1,10),(1,8.4),(1,5.4),(3.2,4.7),(5.4,7.6),(5,9.2),(4,1),(1,-.6)])
}
def write_hand(text,x,y,h,q,mat='pencil',rise=.024,pen=.071,seed=0):
    jitter=random.Random(seed+len(text)*47).uniform
    start=x
    for c in text:
        w,*lines=HAND[c]
        a=jitter(.22,.41)
        yy=y+(x-start)*rise+h*jitter(-.046,.046)
        H=h*.1*jitter(.88,1.1)
        for line in lines:
            pts=[(x+(X+Y*a)*h*.1,yy+Y*H) for X,Y in line]
            pts=[(p.x,p.y) for p in spline(pts,3)]
            # Separate the two edge splines for variable line weight.
            v=[]
            for i,(X,Y) in enumerate(pts):
                x1,y1=pts[max(i-1,0)];x2,y2=pts[min(i+1,len(pts)-1)]
                theta=math.atan2(y2-y1,x2-x1)
                r=h*pen*jitter(.43,.55)*(1-.35*sin(theta))*(.58 if i==0 or i==len(pts)-1 else 1)
                for k in (-r,r):
                    X1=X+k*sin(theta); Y1=Y-k*cos(theta)
                    v.append((X1,Y1,q(X1,Y1)+.086))
            B.mesh(v,[(j,j+1,j+3,j+2) for j in range(0,len(v)-2,2)],mat)
        x+=w*h*.1*jitter(.973,1.064)

def curve_type(q,x,y,text,size,ink):
    # Stamp flat lettering onto the generated folded surface.
    ob=printtype(0,0,0,text,size,ink)
    cr=ob.data
    dg=bpy.context.evaluated_depsgraph_get()
    e=ob.evaluated_get(dg)
    me=e.to_mesh()
    v=[]
    for p in me.vertices:
        X=x+p.co.x*1000;Y=y+p.co.y*1000
        v.append((X,Y,q(X,Y)+.089))
    B.mesh(v,[list(p.vertices) for p in me.polygons],ink)
    e.to_mesh_clear()
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.curves.remove(cr)

def open_flap(h,q,w,d,m):
    # Actual lifting pouch, glue strip on flap and two tucked-in gussets.
    flap=[]
    for j in range(18):
        f=j/17
        row=[]
        for i in range(33):
            X=i/16-1
            x=X*w*.498*(1-.77*f**1.14)
            y=d*.5+f*d*.442
            row.append((x,y,q(x,d*.5)+f*(9.15+2.6*X)+sin(pi*f)*1.28+f*f*1.42*sin(6*X)))
        flap.append(row)
    for j in range(len(flap)-1):
        skin(flap[j:j+2],'husk' if j==14 or j==15 else m,False,True,False)
    skin([[(x,y,h-.33) for x,y,h in row] for row in flap[::-1]],m,False,True,False)
    mouth=[]
    for j in range(9):
        f=j/8
        row=[]
        for i in range(33):
            X=i/16-1;x=X*w*.499;y=d*.5-5+f*4.7
            row.append((x,y,q(x,y)+.08+f**1.55*(.28+3.06*(1-X*X))))
        mouth.append(row)
    skin(mouth,m,False,True,False)
    back=[[(x,y+.48,h-.2) for x,y,h in mouth[-1]],[(x,y+.48,q(x,y)) for x,y,h in mouth[-1]]]
    skin(back,'hide',False,False,False)
    for i in (-1,1):
        for j in range(2):
            stroke([(i*(w*.499-3*j-f*.18),d*.5-f) for f in range(7,30)],q,'husk',.48)
    for i in range(7):
        x=R.choice((-1,1))*u(39,55)
        y=u(23,29)
        stroke([(x-1,y),(x+.19,y-.28),(x+u(1,4),y-u(1,3))],q,'husk',u(.19,.6))
    def back(x,y):
        f=(y-.5*d)/(d*.442)
        X=x/(w*.498*(1-.77*f**1.14))
        return q(x,d*.5)+f*(9.15+2.6*X)+sin(pi*f)*1.28+f*f*1.42*sin(6*X)
    for j in range(38):
        f=u(.78,.962)
        x=u(-14,14)
        y=.5*d+d*.442*f
        stroke([(x,y),(x+1.2,y+.2),(x+u(1.5,4.8),y+.4)],back,'foxing',u(.13,.82))
    reused_flap(back)
    for j in (0,1):
        y=.5*d+d*.442*(.71-.023*j)
        stroke([(-23+i*.74,y+.11*sin(i*.44)) for i in range(63)],back,'foxing',.19+.24*j)

def flutter_flap(ob,tx):
    # Transform the animation in envelope-space, preserving its crease line.
    inv=tx.inverted()
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=P+'Perrin draught'
    k=ob.shape_key_add(name='Unsealed')
    for p in k.data:
        v=inv@(p.co*1000)
        f=max(0,(v.y-35)/31)
        v.z+=f**1.46*(13+.19*v.x)
        v.y-=f**1.4*7.1
        p.co=(tx@v)*.001
    for frame_no,value in [(-3,.25),(9,.1),(21,.23),(29,.19),(47,.79),(54,.55),(59,.76),(72,.98),(84,.33),
                            (91,.52),(100,.12),(109,.2),(117,.08),(130,.17)]:
        k.value=value
        k.keyframe_insert('value',frame=frame_no)

# Fine, uneven underglaze transfer. Angles measured at the axis of the cup.
def old_china_materials():
    for name,c in [('cornflower',(.092,.19,.274)),('bleed',(.225,.352,.404)),
                   ('old gold',(.71,.384,.091)),('russet',(.592,.245,.067))]:
        m=finish_material(name,c,.249,.69 if name=='old gold' else 0,.012,110,1380)
        p=craft.principled(m)
        craft.glaze(m,.57,.09)
        nt=m.node_tree
        spots=craft._noise(nt,430,3.4,1.8)
        age=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',spots.outputs[0],.543),5.2,clamp=True)
        nt.links.new(craft._mix_color(nt,age,craft._source(nt,p.inputs['Base Color']),(.693,.627,.49)),p.inputs['Base Color'])
    m=finish_material('froth',(.573,.28,.078),.053,.086)
    p=craft.principled(m)
    p.inputs['Transmission Weight'].default_value=.61
    p.inputs['IOR'].default_value=1.34
    p.inputs['Coat Weight'].default_value=.4
    m=finish_material('tea trace',(.428,.191,.042),.335,0,.014,217,1871)
    craft.principled(m).inputs['Alpha'].default_value=.46
    m=finish_material('wet tea',(.263,.079,.007),.092)
    p=craft.principled(m)
    p.inputs['Coat Weight'].default_value=.68
    p.inputs['Alpha'].default_value=.76

def transfer(profile,warp):
    rr=random.Random(SEED+6)
    def clinging(a,h):
        for i,((r1,h1),(r2,h2)) in enumerate(zip(profile[4:36],profile[5:37])):
            if h1<=h<=h2:
                r=r1+(h-h1)*(r2-r1)/(h2-h1)
                return warp(a,r,h,4+i)[0]+.047
        return 44
    def pos(x,y):
        a=theta+x/44
        r=clinging(a,y)
        return (r*cos(a),r*sin(a),y)
    def brush(pts,width,color,steps=3):
        path=spline(pts,steps)
        rows=[]
        for i,p in enumerate(path):
            delta=path[min(i+1,len(path)-1)]-path[max(0,i-1)]
            f=i/(len(path)-1)
            w=(width(f) if callable(width) else width)*rr.uniform(.85,1.19)
            b=Vector((-delta.y,delta.x)).normalized()*w*.5
            rows.append([pos(*(p+b)),pos(*(p-b))])
        skin(rows,color,False,True,False)
    def leaf(x,y,angle,L,W,c='cornflower'):
        pts=[]
        for f in [0,.36,.61,1]:
            h=sin(pi*f)*.113*L
            pts.append((x+cos(angle)*f*L-sin(angle)*h,y+sin(angle)*f*L+cos(angle)*h))
        brush(pts,lambda f:W*(.026+sin(pi*f)**.92),c)
    with batch('Cornflower transfer • worn enamel'):
        for theta in (4.57,2.47,.35):
            brush([(-12,32.5),(-8.7,34),(-4.6,37.6),(-2.6,41),(-2,44.5),(-1,47.6),(1,50.8)],
                  lambda f:.46-.27*f,'cornflower')
            brush([(-6.2,35.7),(-1,37.9),(5,38.6),(10.65,43)],.29,'old gold')
            brush([(-3.75,39.1),(-6.9,44.6),(-10,46.65),(-12,47.4)],.29,'bleed')
            for x,y,a,l,w,c in [(-10,33.4,100,6.1,1.61,0),(-7,35.4,85,6,1.76,1),(-3,40.3,39,9.4,2.19,0),
                (-1.7,43.3,132,6,1.7,0),(-.4,38.1,63,5.9,1.08,1),(1.7,38.16,-16,8.3,2.05,0),(5.3,39.2,15,8,1.78,1),
                (-9,34.2,-9,8.5,2.47,1),(-12.5,32.26,-150,4.15,1.36,0),(-6.6,43.74,103,4.29,1.31,0)]:
                leaf(x,y,rad(a),l,w,'bleed' if c else 'cornflower')
            for x,y,sz in [(1.6,52,1),(-12.45,48.14,.48),(11,43.4,.44)]:
                for i in range(8):
                    t=tau*i/8+rr.uniform(-.23,.24)
                    leaf(x+sz*.88*cos(t),y+sz*.88*sin(t),t,rr.uniform(3.5,5.7)*sz,sz*rr.uniform(1.44,2.52),
                         'bleed' if i%3==1 else 'cornflower')
                leaf(x-.96*sz,y,0,sz*2.06,sz*1.96,'old gold')
            for j in range(19):
                a=rr.uniform(0,tau)
                leaf(1.7+6.35*cos(a),52+6.33*sin(a),a,rr.uniform(.18,.63),.39,'russet')
        # Two newly visible sprigs and the rubbed gold flourishes between them.
        for theta in (3.746,5.467):
            brush([(-8,41),(-3.5,42),(.1,44.6),(3,48.9)],lambda f:.51-.28*f,'cornflower')
            leaf(-6,41.52,rad(154),5.9,1.74,'cornflower')
            leaf(-4.5,42.08,rad(82),5.6,1.61,'bleed')
            leaf(-4.58,42.14,rad(-37),8.8,2.1,'cornflower')
            leaf(-1.8,43.64,rad(-8),6.5,1.85,'bleed')
            leaf(.9,46.1,rad(127),4.35,1.05,'cornflower')
            for j in range(7):
                a=j*tau/7
                leaf(3+.62*cos(a),49+.62*sin(a),a,rr.uniform(2.5,3.4),1.59,'cornflower' if j%3 else 'bleed')
            leaf(2.15,49.1,0,1.81,1.56,'old gold')
            brush([(3.6,41.8),(7.4,42.5),(9.1,45),(8,46.5),(7.1,45.82)],.23,'old gold')
        for i in range(18):
            theta=3.23+.1745*i
            if i in (6,14): continue
            brush([(-3.7,63.86),(-2.86,63.48),(0,62.22),(2.58,63.2),(3.7,63.86)],
                  lambda f:.49*sin(pi*f)**.6,'old gold',2)
            leaf(.12,61.86,-pi/2,rr.uniform(1.03,1.81),.96,'cornflower')
        theta=4.206
        brush([(-.5,79.02),(-.75,77.4),(-.32,73.56),(.07,71.55),(.43,66.7),(1.18,62.1),(1,58.4)],
              lambda f:1.34-1.13*f,'tea trace',5)
        brush([(1,58.88),(1.19,57.3),(1.37,56.7)],lambda f:1.79*sin(pi*f),'wet tea')
        for i in range(9):
            x=rr.uniform(-2,3)
            leaf(x,rr.uniform(76,79),-pi/2,rr.uniform(.3,1.1),.49,'tea trace')
        # Occasional wash scuffs crossing both blue stripes.
        for i in range(49):
            x=rr.uniform(-45,65)
            h=rr.choice([68,64,73,71])+rr.uniform(-.47,.86)
            brush([(x,h),(x+.66,h-.45),(x+rr.uniform(1,3),h-rr.uniform(.42,2.41))],
                  lambda f:rr.uniform(.05,.28)*sin(pi*f),'china',2)

def tea_finish(l):
    rr=random.Random(SEED+7)
    # Tiny bubbles collect at high curvature of the wet wall. Loose leaves below the surface.
    with batch('Ceylan • trapped air and fannings'):
        for start,count in [(.26,16),(1.77,37),(2.62,24),(3.09,9),(5.78,8)]:
            for i in range(count):
                t=start+i*.011
                w=rr.uniform(.136,.53)*(1.45 if i%11==0 else .81)
                radius=rr.uniform(40.34,42.57)
                h=l+.03+max(0,radius-41)*.102
                bead(radius*cos(t),radius*sin(t),h,w,w,w*.71,'froth',8,4)
        for j in range(21):
            a=rr.uniform(0,tau);r=rr.uniform(32,39)
            with frame(r*cos(a),r*sin(a),l-rr.uniform(.18,.78),rr.uniform(-180,180)):
                wire([(-.84,0,0),(-.37,-.19,-.13),(.47,-.17,-.09),(.79,0,.03)],rr.uniform(.061,.187),'hide',4)
    with batch('Last sip • tide line and pooling tea'):
        for j in range(15):
            t0=rr.uniform(0,tau); n=rr.randint(9,45)
            w=rr.uniform(.12,.64)
            pts=[]
            for i in range(n):
                t=t0+.013*i
                r=rr.uniform(26,26.44)
                pts.append((r*cos(t),r*sin(t),4.35))
            wire(pts,lambda f:w*(.26+sin(pi*f)),'wet tea' if j%3 else 'tea trace',5)
        for j in range(18):
            t0=rr.uniform(0,tau)
            pts=[]
            for i in range(rr.randint(7,31)):
                t=t0+.019*i
                r=rr.uniform(30.5,30.9)
                pts.append((r*cos(t),r*sin(t),4.66))
            wire(pts,.22,'tannin',4)
        for j in range(32):
            t=rr.choice([2.94,5.69,5.36])+rr.uniform(-.24,.26)
            r=rr.uniform(34,57)
            x=r*cos(t);y=r*sin(t)
            w=rr.uniform(.18,1.84)
            with frame(x,y,saucer_z(x,y)+.052,math.degrees(t),0,-8):
                bead(0,0,0,w,w*rr.uniform(.57,1.34),w*.23,'wet tea' if j%4==1 else 'tea trace',7,3)

# Creased correspondence in front of the padded packets. Never stack another
# high clock directly over the left-hand ready-work tray.
def correspondence():
    with frame(606,347,0,5):
        with batch('Ready work • file guides'):
            for s in (-1,1):
                box(0,-53+49*s,36,248,4,23,'walnut',1.5)
            for x in [-124,124]:
                for y in [-110,-11]:
                    box(x,y,11,9,10,40,'brass',1.26)
            for x in [-113,109]:
                with frame(x,-117.1,24,0,90):
                    box(0,0,0,24,39,1.5,'hide',.5)
                    for y in [-12,12]:
                        disc(0,y,1.5,2.87,1.83,'brass',12,.81)
                        box(0,y,3.36,4,.68,.29,'iron',0,-24)
            for x in [-80,89]:
                with frame(x,-58,36,0,89):
                    box(0,77,0,56,154,2.7,'husk',1.19)
                    box(0,161,0,42,19,2.44,'husk',1.2)
                    box(0,163,2.39,36,10,.79,'bone')
                    printtype(0,163,3.22,'A  —  H' if x<0 else 'M  —  R',7.26)
        letters=[(-9,-31,211,167,84,-4,'sage'),(-3,-36,185,207,85,2,'paper'),(-27,-41,166,147,86,-9,'husk'),
                 (38,-46,111,184,87,4,'news'),(27,-51,133,125,88,9,'ochre'),(-29,-64,169,130,90,1,'blue'),
                 (52,-70,83,148,91,-9,'bone'),(-31,-76,121,115,92,13,'news'),(51,-81,105,103,93,-7,'paper'),
                 (-52,-86,110,86,94,-6,'husk'),(4,-92,158,66,94,4,'sage')]
        for i,(x,y,w,h,rx,ry,m) in enumerate(letters):
            with batch('Filed correspondence '+str(i)) as f,frame(x,y,34.4+abs(sin(rad(ry)))*w*.51,0,rx,ry),frame(0,h*.5,0):
                q=sheet(w,h,0,m,u(1.45,4.8),i%3==0,.51,False,8)
                if i in (1,4,7,9):
                    stamp(w*.5-18,h*.5-18,.97,u(-3,1),['red','moss','blue'][i%3])
                    for r in (9.6,11.1):loop(w*.5-25,h*.5-21,1.48,r,r,.35,'pencil',18,4)
                    for j in range(3):
                        stroke([(w*.5-18-2.3*k,h*.5-20+j*3+sin(k*.81)) for k in range(19)],lambda x,y:1.7,'pencil',.48)
                    for j in range(3):
                        scribble(-w*.34,h*.18-j*12,w*.61,q,'indigo' if j else 'pencil',4)
                else:
                    ink='paper' if i==5 else 'ink'
                    printtype(-w*.041,h*.5-18,1.67,['DÉPÔT','HORLOGERIE','BULLETIN DE LIVRAISON','BORDEREAU',
                        'NOTE','PIÈCES   /   1963','DÉCLARATION','POSTE','AVIS','DEVIS','RÉVISIONS'][i],7.62,ink)
                    for j in range(5):
                        y=h*.5-29-9*j
                        if y<-h*.49:break
                        stroke([(w*(k/10-.39),y) for k in range(9)],q,ink,.38)
                        if j%3:scribble(-.37*w,y+2,.51*w,q,ink)
                if i in (3,5,6):
                    with frame(-w*.31,h*.5-3,1.56,u(-14,14)):clip()

            if i==1:file_draught(f.ob)

def bow(x,y,z,i):
    with frame(x,y,z,u(-18,18)):
        for s in (-1,1):
            w=u(17,28);h=u(4,8)
            pts=[(0,0,0),(s*w*.53,h,3.5),(s*w,h+2,6.3),(s*w*1.02,1,5),(s*w*.71,-h*.54,2.8),(0,0,1.2)]
            wire(pts,.95,'string',6,4)
            wire([(0,0,1),(s*7,-7,1.17),(s*21,-13,1.25),(s*31,-12,1.23)],.97,'string',6,3)
            for j in range(4):
                wire([(s*30,-12,1.2),(s*33,-12+u(-1,1),1.4),(s*u(34,38),-12+u(-2,3),u(.5,1.8))],.28,'string',4)
        for j in range(4):
            with frame(j-1.5,0,1.46,0,0,90):
                loop(0,0,0,2.66,2.4,.82,'string',12,5)

def parcel_marks(i,w,d,h,x,y):
    # Address tags have an eyelet and a string passing through it.
    with frame(0,-d/2-.44,h*.5,0,90):
        if i in [0,1,2,4]:
            with frame(w*.139,0,.12,u(-7,5)):
                W=w*.49;D=h*.64
                q=sheet(W,D,0,'news' if i%2 else 'paper',.81,False,.33,False,6)
                printtype(-6,D*.16,.81,'DÉPÔT   Nº  '+str([241,108,296,242,82][i]),6.91,'ink')
                for yy in (.00,-.3):
                    stroke([(-W*.43,D*yy),(W*.43,D*yy)],q,'blue',.52)
                scribble(-W*.39,-D*.22,W*.6,q,'ink',4.5)
                if i%2:
                    box(-W*.49,0,.73,11,D*.61,.48,'ochre',.16,24)
                else:
                    for j in range(2):
                        loop(W*.33,D*.11,.96,10+j*1.7,10+j*1.7,.34,'red',20,4)
                    printtype(W*.33,D*.14,1.09,'PAYÉ',5.16,'red',14)
            for j in range(11):
                X=u(-w*.43,w*.43);Y=u(-h*.44,h*.4)
                stroke([(X,Y),(X+u(-11,8),Y+u(-2,4))],lambda x,y:.04,'dust',u(.48,1.21))
        if i in (0,2,3,5):
            with frame(x-5,3,2.84,-15 if i%2 else 17,-7):
                with batch('Swing label '+str(i)) as card:
                    q=sheet(28,41,0,'husk' if i==3 else 'bone',.49,False,.64,False,6)
                    loop(0,15,1.1,3.14,3.14,.66,'brass',15,5)
                    disc(0,15,1.09,2.4,.14,'hide',12)
                    curve_type(q,0,1,str(308-i*17),11.2,'indigo')
                    scribble(-9,-11,18,q,'pencil',3.3)
                    wire([(0,15,1.3),(1.3,19,3),(0,25,2),(-3,28,-3)],.64,'string',5,3)
                if i in (0,3):tag_swing(card.ob,T,i)
    packing_scars(i,w,d,h)
    for sy in (-1,1):
        with frame(-w*.5-.47,0,h*.5,-90,90):
            for a in [-1,1]:
                stroke([(sy*d*.46,h*.46*a),(sy*d*.2,.2*a)],lambda x,y:.065,'dust',1.23)
            if sy<0:
                printtype(0,0,.24,str(24+i*3)+' / B',8,'rust',-1)
    bow(x,y,h+.96,i)

def loose_letters():
    # Additional loose slips protruding between the hard covers.
    for i,(x,y,z,a) in enumerate([(835,289,52,-11),(883,398,94,5),(1017,219,156,-6),(1032,347,192,-12)]):
        with batch('Catalogue insert '+str(i)),frame(x,y,z,a):
            q=sheet(139,101,0,['news','blue','bone','husk'][i],2.25,i==1,.26,False,7)
            for k in range(8):
                X=u(-57,-43)
                y=-38+9*k
                stroke([(-61,y),(63,y)],q,'rust',.36)
                scribble(X,y+1,u(55,82),q,'ink',2.4)

def bend_pages(start):
    inv=T.inverted()
    for i in range(start,len(B.v)):
        x,y,z=inv@(B.v[i]*1000)
        f=(z-4)/21
        d=abs(x)
        arc=6.7*exp(-((d-37)/35)**2)-10.4*exp(-(d/9)**2)
        h=z+f*(arc+.51*sin(d*.065+y*.013)+.31*sin(x*.19-y*.014))
        B.v[i]=(T@Vector((x*(1+.016*f),y,h)))*.001

def marginalia():
    with batch('Journal • carried balances'):
        for j,s in enumerate((-1,1)):
            with frame(s*85,0,25):
                for i in range(5):
                    x=s*u(71,77)
                    y=105-i*27.7+u(-4.1,4.6)
                    with frame(x,y,-4-i*2.9,u(-9,9)):
                        box(0,0,0,41,22,.71,'red' if i==1 else 'husk',.23,r=3)
                        printtype(14*s,0,.9,str(6-i+j*6),5.35,'ink',-90*s)
            for i in range(39):
                j=i/38
                d=u(12,164)
                end=min(169,d+u(19,136))
                y=-121.6+u(-.41,.49)
                points=[]
                for k in range(7):
                    D=(d+(end-d)*k/6)
                    h=5+j*(19+6.8*exp(-((D-37)/35)**2)-9.1*exp(-(D/9)**2))
                    points.append((s*D,y,h))
                wire(points,u(.12,.34),R.choice(['paper','husk','bone','news']),4)
        for j in range(3):
            with frame(-66+j*3,-106,5.3+j*1.43,-7+j*8):
                q=sheet(96,71,0,'paper' if j else 'news',1,False,.33,True,6)
                for i in range(3):
                    scribble(-32,-29+7*i,61,q,'indigo')
        for s in (-1,1):
            with frame(159*s,-119,4.72):
                box(0,0,0,33,8,.73,'brass',.21)
                for x in (-10,10):disc(x,0,.7,1.21,.52,'gilt',9)
    # Red ribbon with brass tip and a pulled thread.
    with batch('Ledger • silk bookmark'):
        rows=[]
        for i,(x,y,z) in enumerate(spline([(1,101,18.2),(-1,26,18.1),(1,-115,18.1),
                (0,-126,14),(-9,-131,3.4),(-15,-135,1.58),(-29,-148,1.2),(-34,-157,.5)],4)):
            rows.append([(x-4.1,y,z+1.04),(x,y,z+1.45),(x+4.13,y,z+.9)])
        skin(rows,'red',False,True,False)
        box(-34,-157,1.35,8.34,5,.49,'brass',.2,6)
        for i in range(4):wire([(-34+i,-157,1.22),(-36+i*2,-163,.57),(-36+i*3,-166,.44)],.21,'red',4)

def presentation(w,d,h):
    # Lid local positive Y points down in the shot.
    with frame(0,-d/2,-.88,0,180):
        box(0,0,0,w-14,d-14,2.79,'paper',1.12,r=11,n=5)
        for offs in (9,12):
            pts=[(x,y,2.88) for x,y in rect(w-2*offs,d-2*offs,7,5)]
            wire(pts+[pts[0]],.46,'brass' if offs==9 else 'string',5)
        for s in (-1,1):
            with frame(0,0,0,0 if s==1 else 180):
                wire([(24,0,3),(33,4,3),(38,15,3),(46,17,3),(51,13,3),
                      (49,8,3),(45,9,3),(45,12,3)],.61,'gilt',5,3)
                wire([(24,0,3),(30,-1,3),(38,-8,3),(46,-9,3),(51,-6,3),
                      (50,-1,3),(47,-1,3),(47,-4,3)],.65,'brass',5,3)
                for i in range(3):
                    with frame(29+4*i,4+i*3,3.03,30):
                        bead(0,0,0,3.76,1.38,.53,'gilt',9,4)
        loop(0,0,3.1,23,16,.61,'gilt',26)
        loop(0,0,3.14,21,14,.26,'brass',26)
        printtype(0,1,3.03,'GARANTIE',6.89,'hide')
        printtype(0,-5.2,3.06,'• UN AN •',3.55,'brass')
        box(0,34,1,24,8,2,'brass',.56)
        for x in [-9,9]:disc(x,34,3,1.47,.64,'gilt',12,.12)

def gold_chain():
    path=spline([(8,-7,41),(21,-2,42),(36,-5,40),(43,-28,38),(49,-40,35),
                 (47,-45,14),(55,-51,2.4),(71,-65,1.83),(62,-77,1.85),(35,-81,1.87),
                 (14,-68,1.87),(-16,-74,1.72),(-24,-85,1.74),(-12,-89,1.83),(2,-84,2)],8)
    p0=path[0];j=0
    for p in path[1:]:
        if (p-p0).length<2.47:continue
        v=(p-p0).normalized()
        with frame(*(p+p0)*.5,math.degrees(math.atan2(v.y,v.x)),74 if j%2 else 4,-math.degrees(math.asin(v.z))):
            loop(0,0,0,2.29,1.59,.61,'gilt',10,5)
        p0=p;j+=1
    with frame(0,-84,1.27,-31):
        loop(0,0,0,4.2,3.76,.82,'brass',14)
        wire([(-3,0,0),(-13,0,0)],1.14,'gilt',7)
        wire([(-13,-12.7,0),(-13,13.4,0)],1.34,'gilt',7)
        for y in [-12,12]:bead(-13,y,0,2.21,2.43,1.89,'brass',8,4)

def case_contents(w,d,h):
    for y in (-28,28):
        box(0,y,h+1.2,w-27,11,8,'claret',3.9)
    for s in (-1,1):
        wire([(s*65,23,h+2),(s*66,20,h+24),(s*65,20,h+43),(s*66,22,h+47)],1.37,'red',5,3)
    box(-7,0,h+1,102,37,7,'hide',3.09,r=9)
    with frame(z=.6):gold_chain()
    with frame(-34,0,h+7,13):
        loop(0,0,2,16.7,16.58,1.82,'gilt',32,6)
        disc(0,0,1,15.9,1.1,'paper',27)
        with frame(0,15,2):
            loop(0,5,0,4.99,4.64,1.03,'brass',14)
        for i in range(12):
            with frame(a=i*30):box(0,13,2.12,.54,2,.14,'ink')
        wire([(-7,3,2.5),(0,0,2.5),(7,-9,2.5)],.51,'iron',5)
    # Detached strap with a torn tail escaping the rim.
    rows=[]
    for j,(x,y,z) in enumerate(spline([(-30,-16,h+7),(-28,-34,h+5),(-29,-42,h+3),
              (-25,-49,h*.39),(-28,-56,1.13),(-43,-63,.88),(-64,-72,.88)],5)):
        rows.append([(x-7.12,y,z),(x+7.16,y,z+.67)])
    skin(rows,'hide',False,True,False)
    for row in [list(c) for c in zip(*rows)]:wire(row,.76,'walnut',5)
    wire([(-66,-72,1.3),(-65,-79,1.17),(-76,-81,.97),(-80,-73,.87),
          (-74,-70,1.48),(-72,-72,1.31)],1.34,'brass',6,3)
    wire([(-70,-73,.8),(-68,-80,1.86)],.7,'gilt',5)

def case_marks(i,w,d,h):
    rand=random.Random(216+i)
    for j in range(21):
        a=rand.uniform(-.412,.412)*w
        z=rand.uniform(.23,.85)*h
        wire([(a,-d*.5,z),(a+rand.uniform(1,5),-d*.5-.2,z+rand.uniform(-2,2))],
             rand.uniform(.09,.39),'hide' if j%3 else 'ochre',3)
    for s in (-1,1):
        for X in (-1,1):
            x=X*(w*.5-11)
            box(x,s*(d*.5-.59),2,13,1.2,6,'brass',.42)
            with frame(x,s*d*.5,5,0,90):
                disc(0,0,-.61,1.08,1.17,'gilt',9,.18)

def rolled_sheet(h,r,m):
    rows=[]
    for j in range(5):
        f=j/4
        row=[]
        for i in range(91):
            a=2.41+i*.15
            R1=r-3+3*i/90
            row.append((cos(a)*R1,sin(a)*R1,h*f+f*f*(1.86*sin(a+.7)+i*.0215)))
        rows.append(row)
    skin(rows,m,False,True,False)
    wire(rows[-1],.34,'paper',4)
    wire([r[-1] for r in rows],.48,'husk',5)
    for j in [h*.52,h*.526]:
        loop(0,0,j,r+.42,r+.41,.68,'red',20,5)
    for j in range(18):
        a=-2.11+u(-.17,.1)
        b=a+u(.82,2.37)
        points=[(r*cos(t),r*sin(t),h*.841+j*2) for t in [a+(b-a)*k/10 for k in range(11)]]
        wire(points,.158,'iron',3)
    loop(0,0,h-4,r,r,.21,'rust',28,4)

def paint_pot():
    with frame(1165,320,0,-5):
        with batch('Enamel tin • instrument brushes'):
            turn([(27,0),(29,1),(29,4),(28,5),(28,103),(29,104),(28,106),(26,105),(26,3)],'moss',44,
                 paint=['iron','nickel','iron',None,'brass','nickel','iron'])
            disc(0,0,68,25.9,2,'pen',24)
            for z in [11,15,54,58,82,97]:
                loop(0,0,z,27.95,27.96,.69,'brass',32)
            with frame(0,-27.87,74,0,90):
                box(0,0,0,29,14,.31,'husk')
                printtype(0,0,.39,'HUILE',6.8,'pencil')
            for i in range(27):
                a=u(2.61,5.02)
                wire([(28*cos(a+.013*k),28*sin(a+.013*k),30+i*2+.27*sin(k)) for k in range(R.randint(2,12))],
                     .33,'iron' if i%2 else 'hide',4)
        with batch('Rolled plans'):
            with frame(-7,6,70,11,-2,-7):
                rolled_sheet(222,11.3,'news')
            with frame(11,5,70,-21,-4,-1):
                rolled_sheet(176,8.29,'paper')
        with batch('Folding rule • boxwood'),frame(-5,-10,71,5,1,0):
            box(0,0,0,19,3.78,215,'ochre',1)
            for h in (3,209):
                box(0,0,h,19.2,3.93,5,'brass',.58)
            for h in range(80,210,2):
                box(-6.4 if h%10 else -4,-1.92,h,5.61 if h%10 else 10,.3,.47,'pencil')
                if h%20==0:
                    with frame(5,-2,h,0,90):
                        printtype(0,0,0,str(h//10),4.81,'pencil',90)
            with frame(0,-1.89,211,0,90):disc(0,0,0,2.22,.79,'gilt',9)
        with batch('Varnished brushes'):
            for i,(x,y,h,a) in enumerate([(8,-17,104,5),(17,-7,131,2),(-19,-9,151,-3),(0,20,142,-6)]):
                with frame(x,y,68,0,[11,6,8,-2][i],a):
                    turn([(2.15,0),(3.4,h*.7),(3,h-21),(2.9,h-20),(3,h-3),(2,h)],
                         ['red','hide','pen','blue'][i],14,paint=[None,None,'gilt','nickel','brass'])
                    turn([(2.83,h-3),(4.12,h+9),(3.44,h+17),(1.33,h+25)],'husk',14)
                    for j in range(14):
                        t=tau*j/14
                        wire([(2.32*cos(t),2.32*sin(t),h),(4.14*cos(t),4.14*sin(t),h+10),
                            (u(.86,3.33)*cos(t),u(.86,3.21)*sin(t),h+u(22,27))],.28,
                            'hide' if j%4==0 else 'string',4)

def repair_accessories():
    with batch('Keys on inventory tags'),frame(817,80,174,-13):
        # A small key trails down the stacked boxes on a knotted cord.
        wire([(14,9,22),(24,-4,22),(23,-29,22),(21,-38,19),(18,-42,10),(15,-57,-26),
              (15,-70,-31),(10,-82,-39),(11,-88,-84)],.91,'string',5,3)
        with frame(11,-89,-85,21,86):
            loop(0,0,0,5.21,4.89,.89,'iron',16)
            with frame(0,-14,0,-91):key(1)
    with batch('Old mainsprings • boxed'),frame(722,358,0,4):
        for i,(x,y,h,r) in enumerate([(54,55,0,19),(54,53,17,17),(53,53,34,18)]):
            disc(x,y,h,r,17,'iron' if i==1 else 'brass',24,.73)
            disc(x,y,h+14,r+.62,3,'brass' if i==1 else 'nickel',24,.68)
            disc(x,y,h+17,r*.87,.49,'husk',22)
            printtype(x,y,h+17.62,'Nº '+str(i+5),8,'pencil',i*37)

def aged_paper():
    # Small, irregular foxing and variations in the sizing of older stock.
    for key in ('paper','lilac','bone','news','husk','ochre','sage','linen'):
        m=M[key]; p=craft.principled(m); nt=m.node_tree
        c=craft._source(nt,p.inputs['Base Color'])
        grain=craft._noise(nt,1782,3.4)
        bleach=craft._noise(nt,132,4.52)
        spots=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',bleach.outputs[0],.605),4.43,clamp=True)
        scattered=craft._math(nt,'MULTIPLY',grain.outputs[0],spots)
        tint=(.294,.124,.044) if key!='lilac' else (.177,.073,.091)
        nt.links.new(craft._mix_color(nt,scattered,c,tint),p.inputs['Base Color'])
    for key,albedo in [('foxing',(.273,.09,.025)),('fold',(.268,.204,.129)),('carbon',(.061,.034,.022))]:
        m=finish_material(key,albedo,.79)
        craft.principled(m).inputs['Alpha'].default_value=.28 if key!='carbon' else .47

def card_details(q,w,d):
    rand=random.Random(SEED+35)
    # Fine edges of the window in the printed form.
    for z in (-22,27.72,28.86):
        stroke([(x,z) for x in range(-47,49,3)],q,'rust',.25)
    stroke([(21,y) for y in range(-20,-5,2)],q,'rust',.26)
    curve_type(q,34,-6.91,'REÇU LE',2.77,'rust')
    curve_type(q,-15,-26.43,'À  PRÉSENTER  AU  RETRAIT',2.99,'blue')
    # The original fold, ink transferred to the flap and two rusty pinholes.
    for s in (-1,1):
        stroke([(.18*y+11+s*.43,y) for y in range(-33,34)],q,'fold',.22)
    for x,y in [(40,24.2),(43.6,24.7)]:
        for r,m in [(1.24,'foxing'),(.69,'carbon'),(.39,'ink')]:
            stroke([(x-r,y),(x,y+r*.13),(x+r,y-.23)],q,m,r*1.73)
        for i in range(8):
            X=x+rand.uniform(-2.3,2.1);Y=y+rand.uniform(-1.4,1.5)
            stroke([(X,Y),(X+rand.uniform(.06,.39),Y+.1)],q,'foxing',rand.uniform(.15,.56))
    for i in range(91):
        x=rand.uniform(-55,59)
        y=rand.uniform(-28,24.8)
        if i<35:
            x=rand.uniform(37,47)
            y=rand.uniform(7.5,11)
        w=rand.uniform(.09,.48)
        stroke([(x,y),(x+w,y+.17),(x+w*1.33,y)],q,'foxing',w*rand.uniform(.87,2.4))
    for i in range(20):
        l=rand.uniform(.42,2.23)
        t=rand.uniform(0,tau)
        X=28+4*cos(t);Y=-1+sin(t)*2.71
        stroke([(X,Y),(X+l,Y-.12)],q,'fold',rand.uniform(.15,.38))
    # Half an old ring runs into the corner of the envelope.
    for j in range(13):
        t=rand.uniform(2.68,3.43)
        r=rand.uniform(21.71,23.16)
        stroke([(73+r*cos(t+k*.031),-20+r*sin(t+k*.031)) for k in range(7)],q,'tea trace',rand.uniform(.17,.81))

def coin_age(i,r):
    if i<3:
        for j in range(56):
            t=tau*j/56
            with frame(a=360*j/56):
                box(r-.24,0,.24,.61,.34,1.12,'brass' if i==2 else 'iron',0)
        for s in (-1,1):
            for j in range(5):
                t=(j-2)*.24
                with frame(s*(r-3.18)*cos(t),(r-3.18)*sin(t),1.6,42*s+j*8):
                    bead(0,0,0,.39,1.04,.24,'gilt' if i else 'nickel',6,3)
        printtype(0,4.85,1.64,'ct',2.55,'iron')

def pen_flourish():
    for s in [-1,1]:
        for j in range(4):
            z=9+j*1.17
            wire([(-2.72,s*.68,z),(-2.44,s*1.51,z+.54),(-2.29,s*2.31,z+1.14)],.094,'silver',4)
        for j in range(9):
            wire([(-3.43,s*.38,22+j*.9),(-3.61,s*1.36,22+j*.9)],.125,'iron',4)
    for j in range(12):
        a=tau*j/12
        wire([(5.12*cos(a),5.12*sin(a),43+2.53*k) for k in range(11)],.113,'iron',4)

def spoon_pool():
    # Last shallow draught, with an oval meniscus cut by the spoon's pitch.
    rows=[]
    for mul,z in [(.1,1.11),(.4,1.13),(.84,1.70),(.98,2.13),(1,2.23),(1.018,2.38),
                  (.958,2.31),(.897,2.25),(.78,2.23),(.62,2.22),(.32,2.22)]:
        row=[]
        for t in ring(39):
            b=.56*cos(t)
            f=mul*(sqrt(b*b+4*6.48*(2.22-1.14))-b)/(2*6.48)
            row.append((18.6*f*cos(t),(11.96-2.7*f*cos(t))*f*sin(t),z))
        rows.append(row)
    skin(rows,'spoon tea')
    for j in range(7):
        a=.64+.135*j
        bead(5.8*cos(a),4.11*sin(a),2.27,.28,.31,.16,'froth',6,3)

def handle_detail(path):
    p=spline(path,6)
    samples=[]
    for i,v in enumerate(p):
        f=i/(len(p)-1)
        r=3.38+1.22*(abs(2*f-1)**5)+.46*cos(4*f)
        samples.append((v.x,v.y-r*(1.0+.002*sin(i*.58)),v.z))
    for a,b in [(5,13),(13,19),(20,22),(25,52),(55,60)]:
        wire(samples[a:b],lambda f:.09+.27*abs(sin(f*2.76)), 'old gold',5)
    for j in (0,1):
        seg=samples[(9 if j==0 else 42):(16 if j==0 else 50)]
        wire([(x,y+.14,z+.78) for x,y,z in seg],lambda f:.31*sin(pi*f)+.02,'cornflower',5)

def linen_weave():
    m=M['linen']
    p=craft.principled(m)
    nt=m.node_tree
    tex=nt.nodes.new('ShaderNodeTexCoord')
    cover=[]
    for a in ('X','Y'):
        wave=nt.nodes.new('ShaderNodeTexWave')
        wave.bands_direction=a
        wave.inputs['Scale'].default_value=473
        wave.inputs['Distortion'].default_value=.54
        wave.inputs['Detail Scale'].default_value=4
        nt.links.new(tex.outputs['Object'],wave.inputs[0])
        cover.append(wave.outputs['Fac'])
    woven=craft._math(nt,'MULTIPLY',cover[0],cover[1])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00016
    bump.inputs['Strength'].default_value=.41
    nt.links.new(woven,bump.inputs['Height'])
    nt.links.new(craft._source(nt,p.inputs['Normal']),bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    color=craft._mix_color(nt,craft._math(nt,'MULTIPLY',woven,.34),
                          craft._source(nt,p.inputs['Base Color']),(.27,.203,.142))
    nt.links.new(color,p.inputs['Base Color'])

def stray_threads():
    rr=random.Random(SEED+10)
    for i in range(56):
        x,y,z=linen_coord(0,rr.uniform(.08,.88),rr.randint(0,2))
        wire([(x,y,z),(x-rr.uniform(.5,1.46),y+.39,z+.24),(x-rr.uniform(1.1,2.14),y+rr.uniform(-2,2),z-.28)],
             rr.uniform(.064,.155),rr.choice(['string','linen','bone']),3)
    for i in range(36):
        x,y,z=linen_coord(rr.uniform(.09,.75),.018,2)
        wire([(x,y,z),(x-.63,y-.67,z+.44),(x-1.34,y-1.67,z+.19)],
             rr.uniform(.076,.154),'bone',3)
    # Darned corner has its warp taken right over the edge and a mismatched red weft.
    for k in range(5):
        points=[]
        for j in range(15):
            x,y,z=linen_coord(.17+j*.014,.725+.021*k,2)
            points.append((x,y,z+.4+.16*sin(j*2.3)))
        wire(points,.206,'red' if k in (1,4) else 'string',4)

def wrapper():
    """Waxed tissue peeled away from a damaged bracelet watch on the gazette."""
    with batch('Returned watch • splayed wrapper'),frame(1107,-263,7.86,-17):
        soft=finish_material('glassine',(.57,.482,.315),.487,0,.086,55,761,.075)
        craft.principled(soft).inputs['Alpha'].default_value=.84
        def point(i,j):
            x=89*(i-.5)
            y=136*(j-.5)
            ax=max(0,abs(x)-21); ay=max(0,abs(y)-34)
            f=(ax/24)**1.4;g=(ay/34)**.71
            v=exp(-abs(.14*x-.17*y))+.68*exp(-abs(.28*x+.16*y-.5))
            t=max(ax,ay)*.11
            z=.75+f*(9+4*cos(.17*y)+3*sin(.58*y+.5*x))+g*(11+4*sin(.18*x+.23*y))+(f+g)*v*8
            z+=exp(-.63*abs(abs(x)-23))*1.51+exp(-.55*abs(abs(y)-31))*2.47
            return (x+f*1.24*cos(y*.42)-f*6*(1 if x>0 else -1),y+1.5*g*sin(.28*x)+u(-.56,.57),z+u(-.5,.57))
        rows=[[point(i/22,j/34) for i in range(23)] for j in range(35)]
        skin(rows,'glassine',False,False,False)
        rim=rows[0]+[row[-1] for row in rows[1:]]+rows[-1][-2::-1]+[row[0] for row in rows[-2:0:-1]]
        skin([[(x,y,h-.23) for x,y,h in rim],rim],'paper',False,False)
        wire(rim+[rim[0]],.24,'news',4)
        for y in [-31,32]:
            box(0,y,1.46,12,33,2.15,'iron',.85)
            for i in range(9):box(0,y+i*3.12-12,3.56,14,2.8,1.53,'gilt' if i%2 else 'brass',.52)
        box(0,0,1.43,22,36,8.63,'brass',1.56,r=5,n=4)
        box(0,0,9,18,28,1.96,'ink',.64,r=3)
        for i in range(12):
            with frame(a=30*i):
                box(0,7.23+4.9*cos(pi*i/6)**4,11.01,.51,1.6,.37,'gilt')
        wire([(-5,4,11.26),(0,0,11.29),(2,-9,11.38)],.54,'silver',5)
        box(0,0,11.42,18,28,1.81,'glass',.8,r=4)
        with frame(11,1,7,0,0,90):disc(0,0,0,2.68,3,'gilt',14,.52)
        with frame(-28,24,3,18,0,23):
            box(0,0,0,23,35,.53,'paper')
            printtype(0,2,.61,'283',8,'red',3,.17)
            loop(0,13,.62,2.15,2.15,.51,'brass',11)
            wire([(0,13,.58),(1,18,3),(12,20,8),(17,6,9),(22,-12,4)],.63,'string',5,4)

def worn_books(i,w,d,h):
    rand=random.Random(SEED+273+i)
    # Notes in the spines, bare thread and rubbed corners.
    with frame(0,-d/2-5.97,h*.5,0,90):
        for x in [-.45*w,.448*w]:
            for j in range(12):
                y=rand.uniform(-.37,.35)*h
                a=rand.uniform(-9.8,7.12)
                wire([(x+a,y,0),(x+a+rand.uniform(1.2,6.1),y+rand.uniform(-1.38,1.28),.17)],
                    rand.uniform(.19,.56),'husk' if j%4 else 'foxing',4)
        for y in (-h*.28,h*.29):
            box(0,y,.61,w*.59,.68,.51,'brass')
        if i in (1,3):
            with frame(w*.31,0,1.3,7):
                q=sheet(27,h*.805,0,'news',.43,False,.47,False,6)
                printtype(0,1,.79,'B - '+str(14+i*7),6,'indigo',-3)
                stroke([(-9,-4),(8,-4)],q,'red',.73)
    for s in (-1,1):
        for j in range(21):
            y=rand.uniform(-d*.38,d*.43)
            z=rand.uniform(6,h-5)
            length=rand.uniform(7,d*.41)
            wire([(s*(w*.5-2.85),y,z),(s*(w*.5-2.89),max(-d*.43,y-length),z+.21)],.38,'husk',4)
    if i==3:
        # bookmark tassel over the fore-edge
        wire([(-w*.32,4,h-6),(-w*.43,8,h-6),(-w*.5,7,h-6),(-w*.52,4,h-18),
              (-w*.54,-12,h-57)],1.54,'red',5,3)
        for j in range(14):
            wire([(-w*.54,-12,h-57),(-w*.54+rand.uniform(-2.61,2.72),-12,h-65),
                  (-w*.54+rand.uniform(-4.2,4.82),-12+rand.uniform(-4,4),h-rand.uniform(77,86))],
                 .53,'red' if j%3 else 'brass',4)

def printed_matter():
    # Creased till receipts beside the ledger, a box of replacement watch glasses
    # and a loose miniature winding key with a rat-tail file.
    with frame(508,-29,0,16):
        for i,(x,y,w,d,z,a,m) in enumerate([(-4,0,96,58,0,-5,'sage'),(2,1,89,49,1,7,'paper')]):
            with batch('Counterfoil '+str(i)),frame(x,y,z,a):
                q=sheet(w,d,0,m,.86,i==1,.43,True,8)
                for k in range(3):
                    y=-14+k*8
                    stroke([(-w*.41,y),(w*.41,y)],q,'blue',.5)
                    scribble(-w*.38,y+2,33,q,'pencil')
                printtype(-4,15,1.08,'QUITTANCE',6,'ink')
                stroke([(9,10),(9,-21)],q,'red',.32)
        with batch('Watch glasses • open box'),frame(0,0,2.12,13):
            turn([(18,0),(19,1),(19,12),(18.4,13),(16.6,13),(16,4)],'blue',32)
            disc(0,0,4,15.99,3,'linen',23)
            for j in range(3):
                bead(j*.26,0,7.63+j*2,15.36,15.32,1.56,'glass',24,4)
                loop(j*.26,0,7.63+j*2,15.26,15.27,.48,'silver',26,5)
            with frame(37,-14,0,14):
                disc(0,0,0,19,6,'blue',24,.92)
                disc(0,0,6,16,.49,'news',23)
                loop(0,0,6.52,14,14,.53,'red',22,4)
                printtype(0,3,6.66,'VERRES',4.89,'ink')
                printtype(0,-3.33,6.66,'32',5.45,'red')
    with batch('Cupped file and key'):
        with frame(577,-84,1.93,5,0,90):
            turn([(2.36,0),(2.48,4),(2.12,34),(1.34,37),(1.33,78),(.2,102)],
                 'iron',9,paint=['brass','hide','brass'])
        with frame(571,10,2,-4):
            loop(0,0,0,7.61,6.28,1.29,'brass',16)
            wire([(7,0,0),(36,0,0)],1.41,'iron',7)
            for j in (11,15,27):wire([(j,0,0),(j+1.34,0,0)],1.83,'gilt',8)

def file_draught(ob):
    # One sheet bows above its neighbors, another takes the load of the air below.
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=P+'Filed sheet'
    wave=ob.shape_key_add(name='Window side')
    for p in wave.data:
        f=max(0,(p.co.z-base.TOP-.213)/.036)
        x=(p.co.x-.61)/.104
        p.co.y+=.010*f**1.66*(1.07-.32*x)
        p.co.z-=.0028*f**2
    for t,value in [(-4,.3),(17,.13),(25,.47),(31,.24),(40,.7),(48,.93),(59,.41),(67,.73),(77,.32),
                    (87,.45),(91,.31),(104,.06),(119,.31),(125,.27)]:
        wave.value=value;wave.keyframe_insert('value',frame=t)
def sugar_cube(i,S):
    # Uneven compressed crystals, with a darker capillary front under the
    # dipped corner. Move each sample along its surface normal, not globally.
    rnd=random.Random(SEED+118+i)
    points=[]
    for (x,y),(X,Y) in zip(rect(S,S*.96),rect(S,S*.96)[1:]+rect(S,S*.96)[:1]):
        for j in range(17):
            a=j/17
            px=x+(X-x)*a;py=y+(Y-y)*a
            # Round the arrises where grains have broken off.
            dx=max(0,abs(px)-S*.5+2.09)
            dy=max(0,abs(py)-S*.48+2.09)
            f=max(0,1-2.09/max(.01,math.hypot(dx,dy)))
            points.append((px-math.copysign(f*dx,px),py-math.copysign(f*dy,py)))
    rows=[]
    for j,z in enumerate((.03,.94,1.85,2.86,3.8,4.68,5.58,6.61,7.54,8.51,9.44,10.36,11.32,12.36,13.11,13.88)):
        row=[]
        for k,(x,y) in enumerate(points):
            f=(.827 if j in (0,15) else .939 if j in (1,14) else .989 if j in (2,13) else .998)
            rough=rnd.uniform(-.164,.162)
            if x>S*.34 and y>S*.29 and j>11:rough-=.28*(j-11)
            row.append((x*f+math.copysign(1,x)*rough,y*f+math.copysign(1,y)*rough,z+rnd.uniform(-.17,.19)))
        rows.append(row)
    start=len(B.f)
    skin(rows,'sugar',False,True)
    for j in range(8):
        for k,(x,y) in enumerate(points):
            wet=(1.76+1.12*i+.49*sin(.46*k+i*3)+1.01*cos(k*tau/68)+rnd.uniform(-.37,.54))
            if i:wet+=4.5*max(0,cos((k-32)*tau/68))**3
            if j<wet:
                mat='soak' if j>wet-2 or rnd.random()<.57 else 'caramel'
                B.m[start+j*len(points)+k]=B.materials.setdefault(mat,len(B.materials))
    B.mesh(rows[0][::-1],[tuple(range(len(points)))],'soak')
    top=[[((j/17-.5)*S*.85,(k/17-.5)*S*.82,14.06+rnd.uniform(-.27,.21)) for j in range(18)] for k in range(18)]
    for j in range(18):
        top[0][j]=rows[-1][j]
        top[j][-1]=rows[-1][17+j]
        top[-1][17-j]=rows[-1][34+j]
        top[17-j][0]=rows[-1][(51+j)%68]
    skin(top,'sugar',False,False,False)
    for j in range(611):
        x,y,z=rnd.uniform(-S*.406,S*.406),rnd.uniform(-S*.4,S*.4),rnd.uniform(.67,13.36)
        if j<178:z=14.05
        elif j<423:x=rnd.choice((-1,1))*S*.493
        else:y=rnd.choice((-1,1))*S*.478
        w=rnd.uniform(.209,.66)
        if z<rnd.uniform(1.08,2.91)+(4.4 if i and x>S*.21 and y>0 else 0):m=rnd.choice(('soak','caramel'))
        else:m=rnd.choice(('grain','grain','sugar'))
        if j>=178:
            f=1-.088*max(0,1-min(z,14-z)/1.91)
            x*=f;y*=f
            clip=.54*max(0,abs(x)+abs(y)-S*.893)
            x-=math.copysign(clip,x)
            y-=math.copysign(clip,y)
        with frame(x,y,z,rnd.uniform(0,90),rnd.uniform(-28,28),rnd.uniform(-26,26)):
            box(0,0,-w*.34,w,w*.93,w*.89,m)
    for j in range(14):
        x=rnd.uniform(-S*.4,S*.4); y=S*.465
        bead(x,y,rnd.uniform(.8,2.61),rnd.uniform(.26,.74),.44,rnd.uniform(.28,1.02),'caramel',6,3)

def chipped_saucer():
    # Subdued tracks left by earlier spoon strokes in the glaze.
    rnd=random.Random(SEED+33)
    with batch('Limoges • cutlery marks'):
        for i in range(53):
            a=rnd.choice([3.2,4.64,5.2,5.9])+rnd.uniform(-.25,.24)
            r=rnd.uniform(32,66)
            dr=rnd.uniform(-.23,.74)
            pts=[]
            for j in range(rnd.randint(5,15)):
                x=(r+j*dr)*cos(a+j*.015)
                y=(r+j*dr)*sin(a+j*.015)
                pts.append((x,y,saucer_z(x,y)+.064))
            wire(pts,rnd.uniform(.024,.095),'fold',3)
        for j in range(44):
            a=rnd.uniform(3.76,5.76)
            r=rnd.uniform(69,77)
            with frame(r*cos(a),r*sin(a),saucer_z(r*cos(a),r*sin(a))+.134,math.degrees(a),0,-20):
                w=rnd.uniform(.09,.46)
                bead(0,0,0,w,w*1.44,.084,'tea trace',5,2)

def cloth_corners():
    # Loops of the folded selvage, opened towards the bench edge.
    rand=random.Random(SEED+100)
    for k in (0,1):
        for j in (0,1):
            rows=[]
            for t in [pi*l/10 for l in range(11)]:
                row=[]
                for i in range(49):
                    f=i/48
                    x,y,z=linen_coord(f if j else 0,0 if j else f,k)
                    X,Y,Z=linen_coord(f if j else 0,0 if j else f,k+1)
                    a=(1-cos(t))*.5
                    row.append((x+(X-x)*a-(.97*sin(t) if not j else 0),
                                y+(Y-y)*a-(1.06*sin(t) if j else 0),
                                z+(Z-z)*a))
                rows.append(row)
            skin(rows,'linen',False,True,False)
    for j in range(22):
        x,y,z=linen_coord(.79+j*.007,.144+.01*cos(j),2)
        wire([(x-.47,y,z+.21),(x-.36,y+.56,z+.35),(x+.14,y+1.42,z+.29),
              (x+.25,y+1.66,z+.12)],.16,'bone',4)


HAND.update({
'A':(9,[(-1,-.3),(1,2),(5,10.3),(6,9.9),(7,.6),(9,1.2)],[(0,3.2),(8,4.1)]),
'B':(9,[(2,10),(1,.2)],[(-.6,8.6),(3,10),(6.5,9.9),(7.8,8.4),(7,6.4),(2.2,5.2),
       (6.3,5.4),(8,3.2),(6.9,1.3),(2.1,-.2),(-1,1),(2,2.2)]),
'C':(8,[(6,6),(7.4,9.8),(4.2,10),(1,6.6),(.2,3.7),(1.42,.4),(5,.1),(7.8,2.22)]),
'F':(8,[(1,-.4),(3.4,9.7)],[(-1,8),(1,10),(8,10.5),(7.3,9)],[(-1,4),(6.1,5.2)]),
'G':(10,[(6,7.1),(7.4,9.8),(4.2,10),(1,6.6),(.2,3.7),(1.42,.4),(5,.1),(7.55,4.84),
          (7.1,-1.8),(4,-4.18),(3,-3.71),(4.4,-2.5),(9,1.55)]),
'J':(7,[(.2,8.54),(4,10),(6,9.6),(4.1,-.1),(2.3,-3.5),(-.4,-2.26),(.7,-.4),(6,1.4)]),
})

def depot_notation(q,index,w,d):
    h=7.73+.9*sin(2.35*index)
    text=NAMES[index]
    write_hand(text,-w*.24,d*.018,h,q,'pencil',.01+.04*cos(index),.081,index)
    write_hand(str(317-index),w*.21,d*.021,h*.93,q,'indigo' if index%4 else 'pencil',.03,.084,index)
    if index%3:
        write_hand(('Spiral','Lavage','Pivot','Remontoir')[index%4],-w*.27,-d*.201,5.37,q,'pencil',.017,.082,index)
    if index in (2,5,11,14):
        write_hand(NAMES[index+1],-w*.18,d*.291,5.13,q,'pencil',.015,.093,index+4)
        for n in range(2):
            stroke([(-w*.184,d*(.318+.046*n)),(-w*.03,d*.37),(w*.117,d*(.397-.045*n))],q,'ink',.68)

def ring_marks(x,y,r):
    rnd=random.Random(SEED+int(x))
    # Rims repeatedly dragged a few mm. Interrupted rather than a solid brown band.
    for j in range(43):
        t=rnd.uniform(0,tau)
        rr=r+rnd.uniform(-.87,1.06)
        d=rnd.uniform(.017,.038)
        stroke([(x+(rr+rnd.uniform(-.18,.18))*cos(t+j*d),y+(rr+rnd.uniform(-.17,.15))*sin(t+j*d))
                for j in range(rnd.randint(4,18))],lambda x,y:.007+j*.001,'fold' if j%4 else 'tannin',rnd.uniform(.14,1.07))
    for j in range(41):
        t=rnd.uniform(0,tau)
        dx=(r+rnd.uniform(-1.5,1.2))*cos(t)
        dy=(r+rnd.uniform(-1.1,1.7))*sin(t)
        bead(x+dx,y+dy,.027,rnd.uniform(.086,.673),rnd.uniform(.13,.47),.024,'foxing',5,2)

def corner_threads():
    # A faded streak left by the polishing rag, grain and odd bits of waste near the edges.
    rnd=random.Random(SEED+179)
    with batch('Loose linen fibres and brass waste'):
        for j in range(46):
            x,y=rnd.choice([(132,126),(177,105),(229,16),(383,119),(149,13)])
            X=x+rnd.uniform(-6,8);Y=y+rnd.uniform(-3,4)
            if j%3:
                a=rnd.uniform(0,tau)
                wire([(X+i*cos(a)*.68,Y+i*sin(a)*.71+.52*sin(i*1.49),.16+.065*sin(i*.66))
                      for i in range(rnd.randint(3,7))],rnd.uniform(.045,.11),'string' if j%2 else 'linen',3)
            else:
                with frame(X,Y,.07,rnd.uniform(0,180)):
                    box(0,0,0,rnd.uniform(.25,1.06),rnd.uniform(.15,.41),.19,'iron' if j%4 else 'brass')

def tag_swing(ob,tx,i):
    # Small independent response of the paper below the eyelet, in the same
    # draught as the moving counterfoil. No per-frame Python.
    inv=tx.inverted()
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=P+'suspended lot '+str(i)
    key=ob.shape_key_add(name='Tag lifts')
    for p in key.data:
        v=inv@(p.co*1000)
        f=max(0,(15-v.y)/35)
        v.x+=2.59*f
        v.z+=6.43*f**1.49
        v.y+=1.15*f**2
        p.co=(tx@v)*.001
    for frame_no,amp in [(0,.08),(17,.22),(34,.06),(46,.55),(51,.3),(61,.86),(68,.34),
                         (73,.5),(82,.09),(90,.21),(101,.09),(122,.14)]:
        key.value=amp
        key.keyframe_insert('value',frame=frame_no+i*1.72)

def packing_scars(i,w,d,h):
    r=random.Random(SEED+989+i)
    with frame(-w*.5-.56,0,h*.5,-90,90):
        for sy in (-1,1):
            for j in range(7):
                X=sy*r.uniform(d*.29,d*.47);Y=r.uniform(-.44,.44)*h
                stroke([(X,Y),(X*.9,Y+r.uniform(-1,2)),(X*.79,Y+r.uniform(-3,3))],lambda x,y:.27,
                    'foxing' if j%3 else 'fold',r.uniform(.35,1.81))
            if i in (1,4):
                box(sy*d*.27,0,.15,12,h*.82,.68,'husk',.32,sy*7)
        if i in (0,1,4):
            with frame(0,-h*.22,.89,r.uniform(-17,14)):
                turn([(7,0),(9,1.16),(8.5,2.44),(6,2.86),(4,1.43)],'claret',20,
                     lambda t,r,z,j:(r*(1+.081*sin(7*t)+.093*cos(4*t)),z+.16*cos(t*3)))
                loop(0,0,2.76,6.1,6.3,.45,'red',18,4)
                for j in range(6):
                    with frame(a=j*60):
                        bead(0,3,2.12,1.04,2.4,.68,'red',7,3)
    for s in (-1,1):
        with frame(w*.418*s,-d*.5-.31,h*.69,0,90):
            for j in range(14):
                x=r.uniform(-9,9); y=r.uniform(-h*.51,h*.24)
                stroke([(x,y),(x+r.uniform(.27,3.51),y+r.uniform(.21,1.63))],lambda x,y:.15,
                       'foxing' if j%3 else 'dust',r.uniform(.31,1.5))

def stamp_edge():
    for s in (-1,1):
        for j in range(10):
            box(-8+j*1.8,11.56*s,.01,1.22,.75,.15,'bone')
        for j in range(12):
            box(9.04*s,-10+j*1.81,.01,.68,1.22,.15,'bone')
        for i in range(3):
            stroke([(s*1.3,1+i*2),(s*2.9,2+i*2),(s*4.5,1+i*2)],lambda x,y:.41,'rust',.27)

# The little packet the two lumps came in, torn along the short side.
# Each printed strip follows the creases, including the free edge.
def cafe_paper():
    rng=random.Random(SEED+361)
    finish_material('sugar paper',(.767,.765,.652),.57,0,.051,94,1370,.048)
    finish_material('vermilion',(.464,.049,.021),.56,0,.023,108,1420)
    finish_material('printer blue',(.035,.108,.194),.59,0,.024,221,1441)
    with batch('Café • torn sugar sleeve') as wrap, frame(-58.8,7.1,0,3):
        tx=T.copy()
        nx,ny=20,28
        def p(x,y):
            a=rad(3)
            X=-58.8+x*cos(a)-y*sin(a)
            Y=7.1+y*cos(a)+x*sin(a)
            z=saucer_z(X,Y)+.36
            z+=max(0,abs(x)-7.6)**1.35*(.92+.31*sin(.49*y+.66))
            z+=max(0,y+6)*(.31+.068*cos(x*.39)+.009*x)+.41*(1+sin(.62*x-.28*y))
            z+=.44*exp(-abs(.94*y-.361*x+5))+.17*cos(x*.24+y*1.76)
            if y>12:
                z+=.205*(y-12)*sin(.29*x+.18*y)
            return z
        def top(x,y):
            return p(x,y)+.085
        rows=[]
        for j in range(ny+1):
            row=[]
            for i in range(nx+1):
                x=(i/nx-.5)*22.3
                y=(j/ny-.5)*32.4
                if j==ny: y+=rng.uniform(-.87,.83)+1.12*cos(.4*x)+x*.14
                if j==0: y+=.58*(i%2)
                if i==0 or i==nx:x+=rng.uniform(-.26,.24)
                row.append((x,y,p(x,y)))
            rows.append(row)
        skin(rows,'sugar paper',False,True,False)
        under=[[(x,y,z-.29) for x,y,z in row] for row in rows[::-1]]
        skin(under,'sugar paper',False,True,False)
        for part in (rows[0],rows[-1][::-1],[row[-1] for row in rows],[row[0] for row in rows[::-1]]):
            skin([[(x,y,z-.29) for x,y,z in part],part],'sugar paper',False,False,False)
        for y in (-12.6,-11.47,-6.34,2.1,3.27,10.9):
            stroke([(i*.51,y) for i in range(-20,21)],top,
                   'printer blue' if y in (-12.6,2.1) else 'vermilion',.74 if y in (-12.6,2.1) else .41)
        curve_type(top,0,-1.87,'SUCRE',4.62,'printer blue')
        curve_type(top,0,-9,'•  2  •',3.6,'vermilion')
        for y in (6.61,8.11):
            stroke([(j*.41, y+.7*sin(j*.43)) for j in range(-25,26)],top,'printer blue',.43)
        for j in range(10):
            x=rng.uniform(-10.8,9.77)
            y=rng.uniform(-15.43,-13.7)
            stroke([(x,y),(x+.4,y+.19),(x+.68,y+.24)],top,'tannin',rng.uniform(.27,.97))
        for i in range(1,nx-1,2):
            x,y,z=rows[-1][i]
            wire([(x,y,z),(x+.1,y+.53,z+.15),(x+rng.uniform(-.7,.4),y+1.04,z+.24)],.077,'bone',3)
    ob=wrap.ob
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=P+'torn sleeve'
    k=ob.shape_key_add(name='Rustle')
    inv=tx.inverted()
    for v in k.data:
        a=inv@(v.co*1000)
        f=max(0,(a.y-6)/11)**1.53*(1-a.x*.043)
        a.z+=2.64*f
        a.y-=1.21*f
        v.co=(tx@a)*.001
    for t,val in [(-1,.02),(18,.13),(31,.06),(39,.28),(45,.26),(50,.86),(53,.47),(61,.82),(66,.49),
                  (70,.66),(80,.14),(84,.19),(88,.13),(96,.41),(107,.06),(122,.13)]:
        k.value=val
        k.keyframe_insert('value',frame=t)

# Winding stem and a loose, worn clutch pinion on the job sheet.
def winding_stem(q):
    x,y=32.4,24.08
    h=q(x,y)
    with batch('Perrin • worn crown and stem'),frame(x,y,h+3.55,6,0,81):
        def milling(t,r,z,i):
            return r*(1+.058*cos(24*t)) if 1<=i<=5 else r,z
        turn([(2.12,-1.8),(2.86,-1.49),(3.63,-.79),(3.79,.23),(3.47,1.14),
             (3.06,1.6),(2.46,1.85),(1.94,1.93)],'gilt',96,milling,
             [None,None,None,'brass','brass',None,'nickel'])
        disc(0,0,1.91,1.38,.23,'iron',20,.08)
        disc(0,0,2.11,.97,.16,'brass',18,.06)
        turn([(.5,-19.74),(.67,-19.02),(.68,-16),(.55,-15.84),(.55,-14.97),(.94,-14.86),
              (.96,-12.23),(.77,-11.91),(.79,-7.21),(.69,-7.03),(.84,-6.61),(.82,-3.47),
              (1.62,-3.13),(1.64,-1.54)],'nickel',12,paint=[None,None,None,'iron',None,None,None,'iron'])
        for j in range(6):
            disc(0,0,-6.61+j*.46,.928,.26,'iron',10)
    with batch('Perrin • sliding pinion'),frame(9.4,24.8,q(9.4,24.8),14):
        turn([(1.42,.03),(1.7,.13),(1.71,1.85),(1.39,2.14),
              (.91,2.14),(.86,2),(.89,.02)],'nickel',20,cap=False)
        for k in range(11):
            with frame(a=k*360/11):box(1.76,0,.14,.79,.59,1.42,'brass',.079,n=1)

def reused_flap(q):
    # Offset rubber stamp, struck-through earlier owner and pencil scribble.
    rng=random.Random(SEED+362)
    def lift(x,y):return q(x,y)+.057
    write_hand('V. Sorel',-30,40.66,5.92,lift,'carbon',.081,.091)
    for i in range(2):
        stroke([(-31,42.37-i*1.6),(-21,43.37+i*.29),(-12,44.05+i*.94),(-4.2,45+i*.83)],lift,'ink',.54)
    write_hand('17 rubis',-2,43.34,5.47,lift,'indigo',.036,.079)
    for r in (1.,.884):
        for j in range(6):
            t0=j*tau/6
            stroke([(12+17.63*r*cos(t0+t*.0861),45.39+7.37*r*sin(t0+t*.0861)+.86*cos(t0+t*.0861))
                      for t in range(13)],lift,'vermilion',rng.uniform(.29,.66))
    for j in range(22):
        x=rng.uniform(21,29);y=rng.uniform(41,47)
        stroke([(x,y),(x+.38,y+.16)],lift,'rust',rng.uniform(.12,.34))
    for j in range(2):
        stroke([(-37+i*.92,37.05+j*1.18+.19*sin(.31*i)) for i in range(25)],lift,'foxing',.24)

def ceylan_material():
    # Amber in the shallow, oxygenated meniscus. Reflect the actual room,
    # including its moving lamps, on the rippled interface.
    m=M['tea']
    nt=m.node_tree
    p=craft.principled(m)
    p.inputs['Coat Weight'].default_value=.265
    p.inputs['Coat Roughness'].default_value=.066
    p.inputs['Coat IOR'].default_value=1.411
    nt.links.new(p.inputs['Normal'].links[0].from_socket,p.inputs['Coat Normal'])
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
    height=craft._math(nt,'SUBTRACT',xyz.outputs[2],base.TEA_LEVEL[2]+.00007)
    edge=craft._math(nt,'MULTIPLY',height,970,clamp=True)
    nt.links.new(craft._math(nt,'SUBTRACT',1.,craft._math(nt,'MULTIPLY',edge,.48)),p.inputs['Transmission Weight'])
    nt.links.new(craft._mix_color(nt,edge,(1.,1.,1.),(.815,.354,.097)),p.inputs['Base Color'])

def handle_roots():
    # Revolve the fillet towards the handle, following the cup taper.
    for z,x,inv in [(61.1,44.13,1),(27.3,40.17,-1)]:
        rows=[]
        for k,(dx,r) in enumerate([(-1.46,7.46),(-.32,7.18),(.23,6.2),(1.31,5.4),(2.21,5.05),(3.14,4.57),(4.52,3.82),(5.1,3.27)]):
            ringpts=[]
            for t in ring(24):
                y=r*sin(t)*1.05
                h=r*cos(t)
                Z=z+h+(dx*.09 if inv>0 else dx*.49)
                X=x+dx-y*y*.011+(Z-z)*(.029 if inv>0 else .431)
                ringpts.append((X,-y,Z))
            rows.append(ringpts)
        skin(rows,'china')
        for a,b in [(0,5),(6,16),(17,23)]:
            wire(rows[3][a:b+1],.151,'old gold',4)

def surface_tension(l):
    rng=random.Random(SEED+970)
    m=finish_material('bubble',(.735,.457,.197),.026,.156)
    p=craft.principled(m)
    p.inputs['Transmission Weight'].default_value=.76
    p.inputs['IOR'].default_value=1.335
    p.inputs['Coat Weight'].default_value=.79
    p.inputs['Coat Roughness'].default_value=.041
    with batch('Ceylan • first steep'):
        # The last high-water mark is discontinuous where the lip was wiped.
        for j in range(33):
            a=rng.uniform(.18,3.42);w=rng.uniform(.09,.37)
            rows=[]
            for i in range(11):
                t=a+i*.021
                h=l+2.9+.17*cos(t*7)+.073*sin(t*31)
                row=[]
                for s in (-w,w):
                    Z=h+s*(.33+.63*sin(i*pi/10))+.061*rng.uniform(-1,1)
                    r=43.83+.079*(Z-79)-.064
                    row.append((r*cos(t),r*sin(t),Z))
                rows.append(row)
            skin(rows,'tea trace' if j%4 else 'tannin',False,True,False)
        for j in range(35):
            t=rng.choice([.27,1.68,2.47,2.99])+rng.uniform(-.17,.16)
            h=l+rng.uniform(2.14,3.38)
            r=43.82+.079*(h-79)-.02
            with frame(r*cos(t),r*sin(t),h,math.degrees(t)):
                w=rng.uniform(.11,.36)
                bead(0,0,0,.12,w,.69*w,'tea trace',6,2)
    # A few drifting larger bubbles alongside the flecks of foam.
    for i,(a,r,w) in enumerate([(2.803,40.6,1.51),(2.74,41.5,.98),(2.888,41.72,.63),(1.561,41.45,1.16),(.387,40.87,1.2)]):
        z=l+.059+.126*max(0,r-40.66)
        with batch('Ceylan • air bead '+str(i)) as b,frame(r*cos(a),r*sin(a),z):
            turn([(.28*w,-.23),(.95*w,-.08),(1.11*w,.068),(w,.14*w),
                  (.86*w,.43*w),(.57*w,.64*w),(.19*w,.72*w)],'bubble',18)
        ob=b.ob
        for t in range(-3,126,4):
            f=.032*sin(.081*t+i*.3)+.021*sin(.158*t)
            ob.location=(.001*r*(cos(a+f)-cos(a)),.001*r*(sin(a+f)-sin(a)),.000041*sin(.26*t+i))
            ob.keyframe_insert('location',frame=t)

def scorched():
    for name in ('butter','toast','crumb'):
        m=M[name]; nt=m.node_tree
        p=craft.principled(m)
        basecol=craft._source(nt,p.inputs['Base Color'])
        n=craft._noise(nt,312,3.9,1.17)
        spots=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',n.outputs[0],.51),4.76,clamp=True)
        pores=craft._noise(nt,1146,2.5,.781)
        pores=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',pores.outputs[0],.618),7.6,clamp=True)
        dark=(.282,.084,.009) if name!='crumb' else (.543,.311,.109)
        freckles=craft._mix_color(nt,spots,basecol,dark)
        nt.links.new(craft._mix_color(nt,pores,freckles,(.202,.084,.016)),p.inputs['Base Color'])
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=.00024
        b.inputs['Strength'].default_value=.44
        b.invert=True
        nt.links.new(pores,b.inputs['Height'])
        nt.links.new(craft._source(nt,p.inputs['Normal']),b.inputs['Normal'])
        nt.links.new(b.outputs['Normal'],p.inputs['Normal'])
    finish_material('crevice',(.131,.045,.012),.72)
    m=finish_material('syrup',(.464,.168,.027),.13,0,.017,166,714)
    p=craft.principled(m)
    p.inputs['Transmission Weight'].default_value=.51
    p.inputs['Coat Weight'].default_value=.85
    p.inputs['IOR'].default_value=1.42

def hairline_cracks(q):
    rng=random.Random(SEED+521)
    for x,y,a,L in [(-8,-9.6,1.84,5.1),(5,-11.56,1.98,4.31),(19.7,15.6,-2.24,7.3),
                    (-13,14,-.87,4.61),(24,-13,2.43,8.1),(25,-2.7,2.82,4.7)]:
        px=x;py=y
        for j in range(15):
            d=rng.uniform(-1.06,1.07)+a
            X=px+L/15*cos(d);Y=py+L/15*sin(d)
            stroke([(px,py),(X,Y)],q,'crevice',rng.uniform(.076,.34)*(1-.03*j))
            if j==5:stroke([(X,Y),(X+.671,Y+.67),(X+.57,Y+1.64)],q,'baked',.16)
            px=X;py=Y

def sticky_saucer():
    rng=random.Random(SEED+871)
    def level(x,y):
        # Separate flat runs and the steeply turned rim of the saucer.
        r=math.hypot(x,y)
        if 62<r<67.6:return 9.85+.4393*(r-62)
        return saucer_z(x,y)
    with batch('Lumps • melting syrup and spilled crystals'):
        for x,y,w,d in [(-43.9,-33.4,6.86,7.64),(-31,-46.9,4.2,4.9),(-36.64,-50.81,5.49,4.21)]:
            rows=[]
            for f,h in [(1,-.25),(.97,.16),(.87,.31),(.25,.29)]:
                row=[]
                for t in ring(24):
                    k=f*(1+.081*cos(7*t)+.097*sin(3*t+1))
                    X=x+w*k*cos(t);Y=y+d*k*sin(t)
                    row.append((X,Y,level(X,Y)+h))
                rows.append(row)
            skin(rows,'syrup')
        # Granules first fall around the wrapper then skid towards the spoon.
        for j in range(42):
            x,y=rng.choice([(-46,-29),(-49,-38),(-52,-31),(-44,-48),(-31,-50),(-26,-41),(-42,-12)])
            x+=rng.uniform(-6,5);y+=rng.uniform(-5,6)
            w=rng.uniform(.46,1.37)
            with frame(x,y,level(x,y)+w*.26,rng.uniform(-165,180),rng.uniform(-28,27),rng.uniform(-23,28)):
                box(0,0,-w*.4,w,w*rng.uniform(.56,1.29),w*.8,rng.choice(['sugar','grain','grain','soak']))
        # Amber run from the last spoonful, with a sticky edge.
        for j in range(4):
            w=rng.uniform(.51,1.61)
            t=j*.57
            stroke([(28.1+i*.56, -26.84-i*.55+1.42*cos(.17*i)+t) for i in range(23-j*3)],
                   level,'tea trace' if j else 'wet tea',w)
        for j in range(16):
            x=rng.uniform(33,46);y=rng.uniform(-41,-32)
            w=rng.uniform(.24,1.47)
            with frame(x,y,level(x,y)+.027,math.degrees(math.atan2(y,x)),0,-15):
                bead(0,0,0,w,w*.66,w*.34,'syrup' if j%4 else 'tea trace',7,3)
    # A few larger broken flakes on the cloth, a smaller trail on the china.
    with batch('Biscuit • spilled flakes'):
        for j in range(42):
            if j<15:
                x=rng.uniform(-57,-46)
                y=rng.uniform(-47,-31)
                z=level(x,y)
            else:
                with frame(-82,-47,0,5):
                    a,b=rng.choice([(.12,.17),(.37,.16),(.46,.12),(.137,.591),(.19,.74)])
                    x,y,z=linen_coord(a+rng.uniform(-.074,.092),b+rng.uniform(-.066,.067),2)
                    w=rng.uniform(.39,1.82)
                    with frame(x,y,z+w*.21,rng.uniform(0,180),0,14):
                        bead(0,0,0,w,w*rng.uniform(.49,.88),w*.63,'crumb' if j%2 else 'butter',6,2)
                        bead(w*.63,0,.065,w*.56,w*.57,w*.44,'toast',5,2)
                continue
            w=rng.uniform(.28,.98)
            bead(x,y,z+w*.19,w,w*.69,w*.66,'crumb' if j%4 else 'toast',6,2)

def aged_stocks():
    for name,c in [('onion skin',(.693,.525,.267)),('duplicate',(.192,.373,.49)),
                   ('ruled',(.658,.579,.383)),('rose chit',(.611,.29,.211)),
                   ('saffron stock',(.588,.324,.078)),('raspberry',(.298,.031,.052))]:
        finish_material(name,c,.736,0,.077,34,1203)
    for name,c,a in [('tide stain',(.334,.118,.021),.391),('silt',(.307,.106,.038),.137),
                     ('blue-black',(.004,.016,.045),.82),('blot bleed',(.051,.067,.167),.41)]:
        m=finish_material(name,c,.66)
        craft.principled(m).inputs['Alpha'].default_value=a

def cup_mark(q,x,y,r,seed,arc=(0,tau)):
    # A washed inner band and darker fractured outline, repeated where the
    # foot stuck to damp paper. The path is sampled on the actual leaf.
    rand=random.Random(SEED+seed)
    for j in range(11 if seed in (77,319) else 24):
        a=rand.uniform(arc[0],arc[1]-.18)
        d=min(arc[1]-a,rand.uniform(.14,.73 if seed in (77,319) else 1.36))
        rr=r+rand.uniform(-1.15,.94)
        pts=[]
        for k in range(12):
            t=a+d*k/11
            R1=rr+.36*sin(t*27)+rand.uniform(-.31,.28)
            pts.append((x+R1*cos(t),y+R1*sin(t)))
        m=rand.choice(['tide stain','foxing','silt','silt'])
        stroke(pts,lambda x,y:q(x,y)+.041+j*.002,m,rand.uniform(.32,1.34 if m!='silt' else 3.82))
    for j in range(19):
        t=rand.uniform(*arc)
        R1=r-rand.uniform(-1,3.6)
        X=x+R1*cos(t);Y=y+R1*sin(t)
        w=rand.uniform(.29,1.72)
        stroke([(X-w,Y+.2),(X,Y),(X+w,Y+.22)],q,'tide stain' if j%5==0 else 'silt',1.35*w)

def ink_splash(q,x,y,w,seed):
    rand=random.Random(SEED+seed)
    def pool(x,y,r):
        for size,ink,z in [(1.24,'blot bleed',.121),(.94,'blue-black',.159)]:
            n=24 if r>2 else 7
            v=[(x,y,q(x,y)+z)]
            for t in ring(n):
                a=r*size*rand.uniform(.75,1.29)
                X=x+a*cos(t)
                Y=y+.67*a*sin(t)
                v.append((X,Y,q(X,Y)+z))
            B.mesh(v,[(0,j+1,(j+1)%n+1) for j in range(n)],ink)
    pool(x,y,w)
    for i in range(5):
        t=rand.uniform(0,tau);a=w*rand.uniform(.88,1.93)
        X=x+a*cos(t);Y=y+a*sin(t)
        pool(X,Y,w*rand.uniform(.082,.33))
        if i%2: stroke([(x,y),(X,Y)],q,'blot bleed',w*.129)

def wear_envelope(ob,tx,idx):
    # Warp the fibres and printed matter as one. Previous owners' folds
    # run through the ink. The split pocket is kept clear of the free tab.
    inv=tx.inverted()
    for p in ob.data.vertices:
        a=inv@(p.co*1000)
        x,y=a.xy
        if idx==0:
            curl=max(0.,(x-y-69)/27.4)
            fold=abs(.56*x+.86*y-12)
            ran=min(1.,max(0.,(x-25)/31))
            a.z+=5.89*curl**2+.61*exp(-fold*.79)*ran
            a.x-=1.6*curl**2
            a.y+=1.53*curl**2
        else:
            curl=max(0,(abs(x+8.8)-y-82)/33)
            a.z+=4.68*curl**1.92
            a.y+=1.35*curl**2
        p.co=.001*(tx@a)
    ob.data.update()

def audit_trail(q,index):
    if index==0:
        cup_mark(q,53.1,-23.4,28.1,77,(1.442,3.41))
        ink_splash(q,-28.2,26.61,2.04,51)
        for v in [0,1.4]:
            stroke([(32+j*.69,-6.83-.46*j+v) for j in range(42)],q,'fold',.36)
        # Torn outer corner and peeling back of yellow gum.
        x,y=61,-34.63
        p0=(x,y+14.36,q(x,y+14.36)+.15)
        p1=(x-12,y,q(x-12,y)+.14)
        p2=(x-11.8,y+12.91,q(x-11.8,y+12.91)+2.52)
        B.mesh([p0,p1,p2],[(0,1,2)],'onion skin')
        for k in range(3):
            stroke([(x-14+k*1.32,y+.27),(x-.23,y+14.3-k*1.75)],q,'foxing',.37)
    if index==1:
        cup_mark(q,4,-45.7,29.1,319,(.27,2.82))
        ink_splash(q,-24,19.94,3.21,52)
        for j in [-1,1]:
            stroke([(27+j*.67+.074*y,y) for y in range(-41,41,2)],q,'fold',.5)

def ledger_ink(q,s):
    if s<0:
        cup_mark(q,-37,-78,32,749)
        ink_splash(q,46,-63,7.63,755)
        ink_splash(q,22,52,4.4,81)
    else:
        cup_mark(q,42,23,32.1,752)
        ink_splash(q,-35,-66,5.47,751)
        # Dry proof of payment.
        for r in (16,18.6):
            stroke([(-9+1.53*r*cos(a),-85+r*sin(a)+5*cos(a)) for a in ring(36)+[0]],q,'raspberry',1.53)
        curve_type(q,-9,-84,'PAYÉ',13.2,'raspberry')
    # Thumb-darkened, crumpled folds at each exposed corner.
    for y in (-1,1):
        X=s*82.5;Y=y*120.5
        a=25 if s==y else 18
        b=19 if s==y else 26
        for j in range(2):
            x0=X-s*(a+j*2.42)
            y0=Y-y*(b+j*2.33)
            stroke([(x0+(X-x0)*k/12,Y+(y0-Y)*k/12) for k in range(13)],q,'fold',1.6)
        v=[(X-s*a,Y,q(X-s*a,Y)+.24),(X,Y-y*b,q(X,Y-y*b)+.24),
           (X-s*a*.59,Y-y*b*.58,q(X-s*a*.59,Y-y*b*.58)+3.26),
           (X-s*a*.86,Y-y*b*.94,q(X-s*a*.86,Y-y*b*.94)+6.82)]
        B.mesh(v,[(0,2,3),(0,1,2),(2,1,3)],'onion skin')
        wire(v[:2],.62,'husk',4)

def ledger_bits():
    with batch('Journal • graphite and gum'):
        # A pencil sharpened right down to the ferrule lies in the gutter.
        with frame(-1.3,-82,21.9,92,0,90):
            turn([(.46,0),(1.22,4),(4.2,13),(4.21,35),(4.16,43),(3.7,45)],'blue',6,
                 paint=['pencil','string',None,'nickel','brass'])
            for j in [36,38,41]: disc(0,0,j,4.27,.95,'brass',12)
            disc(0,0,45,3.86,4.34,'rose chit',9,.91)
        rand=random.Random(951)
        for j in range(17):
            x=rand.uniform(-5,6)
            y=rand.uniform(-115,-88)
            z=17.88+max(0,abs(x)-2)*.94
            with frame(x,y,z,rand.uniform(-80,40)):
                wire([(0,0,.33),(2,-.7,.46),(rand.uniform(2,5),.46,.77)],
                      rand.uniform(.51,1.1),'rose chit' if j%2 else 'string',4)
    # A creased carbon receipt with one end caught under the spectacles.
    with batch('Journal • duplicate receipt') as b, frame(-92,-72,28.32,14,0,-.77):
        tx=T.copy()
        state=R.getstate()
        q=sheet(101,66,0,'duplicate',4.3,True,.46,True,13)
        for yy in (-20,-8,4,15):
            stroke([(-46+5*i,yy) for i in range(19)],q,'pen',.87)
            if yy<10: scribble(-44,yy+2,39,q,'ink',5.1)
        curve_type(q,-2,22,'REÇU     284',10,'ink')
        for x in [6,27]:
            stroke([(x,13),(x,-22)],q,'rust',1)
        write_hand('7,60',10,-17,6.4,q,'ink',.06,.135)
        ink_splash(q,-31,-24,3.71,763)
        R.setstate(state)
    ob=b.ob
    inv=tx.inverted()
    for v in ob.data.vertices:
        a=inv@(v.co*1000)
        a.z+=4.87*max(0,(a.x-22)/29)**1.71-2.65+1.24*exp(-abs(.4*a.x-.96*a.y)*.43)
        v.co=.001*(tx@a)
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=P+'carbon corner'
    k=ob.shape_key_add(name='Loose duplicate')
    for p in k.data:
        a=inv@(p.co*1000)
        f=max(0,(-a.y-1)/32)**2*max(0,(-a.x+25)/75)**1.2
        a.z+=10.5*f
        a.y+=2.41*f
        p.co=.001*(tx@a)
    for t,val in [(-1,.09),(9,.27),(17,.08),(30,.03),(39,.42),(46,.73),(57,.41),(65,.97),
                  (72,.46),(77,.72),(84,.11),(97,.25),(109,.03),(121,.16)]:
        k.value=val
        k.keyframe_insert('value',frame=t)

def service_chits():
    # Till dockets and carbon copies tucked at several depths in the tray.
    R.seed(SEED+950)
    with frame(606,347,0,5):
        fanned=[
          (-74,-29,62,189,85,-12,'saffron stock'),(-45,-31,58,223,85,-3,'duplicate'),
          (-68,-38,67,196,87,-11,'bone'),(48,-40,74,217,88,8,'onion skin'),
          (76,-50,55,158,92,12,'rose chit'),(36,-75,49,151,92,7,'bone'),
          (-67,-86,47,157,94,-8,'onion skin'),(-92,-93,52,119,94,-5,'rose chit'),
          (79,-91,49,112,94,6,'duplicate'),(-78,-96,49,87,95,8,'paper')]
        for j,(x,y,w,d,rx,ry,m) in enumerate(fanned):
            with batch('Caisse • souche '+str(j)) as chit,frame(x,y,36+abs(sin(rad(ry)))*w*.51,0,rx,ry),frame(0,d*.5,0):
                tx=T.copy()
                q=sheet(w,d,0,m,3.91,j in (3,5,7),.55,False,7)
                Y=d*.5
                for yy in [7,23,25,38,54,67]:
                    if yy>d-4:break
                    stroke([((i/7-.5)*(w-8),Y-yy) for i in range(8)],q,'rust' if yy in (23,25) else 'pencil',.84)
                for xx in [-w*.41,w*.172,w*.41]:
                    stroke([(xx,Y-7-i*8) for i in range(9)],q,'pencil',.59)
                if j in [2,3,6,8,9]:
                    write_hand(str(130+R.randint(0,169)),-w*.25,Y-19.7,10,q,'indigo',.05,.127,j)
                    scribble(-w*.36,Y-36,w*.59,q,'ink',6.2)
                if j in [3,7,9]:
                    for r in [10.3,12.67]:
                        stroke([(.08*w+r*cos(t),Y-44+.88*r*sin(t)) for t in ring(22)+[0]],q,'raspberry',1.21)
                    for i in range(3):
                        stroke([(-9+i*4,Y-45),(-1+i*4,Y-41)],q,'raspberry',1.21)
                if j in [2,7]:
                    for k in (-1,1):
                        disc(5*k,Y-12,1.42,1.54,.18,'walnut',9)
                # Worn metal bulldog clip half pinching the carbon.
                if j==2:
                    with frame(-4,Y-4,2.6,-9):
                        box(0,0,-2,33,11,5,'iron',1.06,r=1.2)
                        box(0,-4,2.87,33.4,2,2,'nickel',.46)
                        with frame(-17,5,3.1,0,0,90):
                            disc(0,0,0,2.7,34,'brass',12,.36)
                            for k in [0,32.7]:disc(0,0,k,2.84,1.48,'nickel',10)
                        for z in [1,-4]:
                            wire([(-13,1,z),(-10,10,z),(-10,17,z),(-6,22,z),
                                (5,22,z),(9,18,z),(11,8,z),(13,1,z)],1.31,'nickel',6,2)
            if j in [3,4,7]:
                ob=chit.ob
                ob.shape_key_add(name='Basis')
                ob.data.shape_keys.name=P+'till receipt %d'%j
                k=ob.shape_key_add(name='Air from casement')
                inv=tx.inverted()
                for v in k.data:
                    p=inv@(v.co*1000)
                    f=max(0,(p.y-d*.5+64)/64)**1.74
                    p.z+=f*(9.4+p.x*.21)
                    p.y-=f*1.87
                    v.co=(tx@p)*.001
                for t,val in [(0,.07),(16,.37),(30,.09),(39,.25),(52,.87),(57,.46),
                              (64,.63),(71,.88),(84,.24),(96,.43),(109,.19),(125,.28)]:
                    k.value=val
                    k.keyframe_insert('value',frame=t+(j-5)*2)

def mailed(i,w,d,h,m):
    if i not in (0,1,3):
        box(0,0,0,w,d,h,m,1.83)
        return
    # The wrapping is blunted and accordion-folded at a crushed corner.
    rows=[]
    for k,(f,b) in enumerate([(0,2.4),(.03,.43),(.1,0),(.38,.12),(.51,.034),(.71,.15),(.82,.18),(.91,.19),(.97,.51),(1,2.35)]):
        row=[]
        for x,y in rect(w-2*b,d-2*b,3.61-b,3):
            t=min(1,max(0,(.5+(-x if i!=3 else x)/w)*(.5-y/d)))
            crush=t*t*((f if i else 1-f)**3)
            r=crush*(6.1+2.06*cos(f*47+i))
            X=x-math.copysign(r,x)
            Y=y+r*.72
            Z=f*h+(1 if i==0 else -1)*7.43*crush
            row.append((X,Y,Z))
        rows.append(row)
    skin(rows,m,True,False)
    for sign in (-1,1):
        with frame(sign*(w*.5-26),-d*.5-.64,h*.52,0,90):
            for k in range(3):
                pts=[(sign*(21-j*1.57),h*.3-k*9-j*1.53,.21+1.19*sin(j*.61)) for j in range(13)]
                wire(pts,.47,'string' if k==2 else 'foxing',3)
    # Blue postal stripe on a loosely gummed corner.
    if i==1:
        with frame(-w*.24,-d*.5-1.46,h*.41,0,90),frame(a=-11):
            box(0,0,0,35,21,.63,'duplicate',.28)
            box(0,0,.61,31,15,.22,'onion skin')
            printtype(-.3,0,.89,'R  281',8.54,'ink')
    if i==0:
        with frame(-w*.34,-d*.5-1.65,h*.55,0,90),frame(a=11):
            box(0,0,0,29,35,.83,'raspberry',.21)
            for a in [-1,1]:
                box(a*6,0,.78,2.16,23,.34,'bone')
                for b in [-1,1]:box(a*6+2*b,8,.78,1.74,8,.38,'bone',0,b*34)
            box(0,-12,.85,21,1.34,.34,'bone')
    if i in (1,3):
        # Overhanging end of a label protruding from the top fold.
        with batch('Mailed • lifting tape '+str(i)), frame(w*.296,-d/2,h,-3):
            rows=[]
            for j,(Y,Z) in enumerate([(29,.26),(5,.54),(.5,.21),(-1.8,-1.6),(-2.3,-8),
                          (-2.9,-17),(-6.77,-26),(-12,-33)]):
                rows.append([(x,Y+.61*sin(.4*x+.83*j),Z+.52*cos(.45*x)+.096*x) for x in (-7,-3,3,7)])
            skin(rows,'saffron stock' if i==1 else 'onion skin',False,True,False)
            for x in (-7,7):
                wire([p[0 if x<0 else -1] for p in rows],.38,'husk',3)
            wire([Vector(p[1])+Vector((0,-.42,.38)) for p in rows],.73,'red',4)

def loose_binding(i,w,d,h,x):
    if i not in [0,1,3]:return
    with batch('Spilled twine '+str(i)) as tw:
        tx=T.copy()
        y=-d*.5
        if i==1:
            tail=[(x-23,y-7,h*.51), (x-19,y-13,14), (x-33,y-21,3),
                  (x-46,y-29,-2),(x-49,y-37,-18),(x-40,y-43,-41),
                  (x-36,y-45,-47),(x-26,y-42,-58),(x-15,y-53,-69),
                  (x-3,y-56,-73),(x+9,y-59,-70)]
        elif i==0:
            tail=[(x-23,y-7,h*.51),(x-25,y-9,21),(x-32,y-19,6),(x-35,y-26,1.6),
                  (x-18,y-35,1.6),(x-14,y-45,1.5),(x-24,y-55,1.44)]
        else:
            tail=[(x-20,y+6,h+1),(x-31,y-2,h-.76),(x-24,y-9,h*.47),(x-31,y-17,7),(x-32,y-20,-8)]
        wire(tail,1.38,'string',6,3)
        a,b,c=tail[-1]
        for j in range(6):
            wire([(a,b,c),(a+2+j,b-4,c+1.74*cos(j)),(a+7,b-4-j,c+1.36*sin(j))],.43,'bone' if j%3 else 'husk',3)
    if i==1:
        ob=tw.ob
        ob.shape_key_add(name='Basis')
        ob.data.shape_keys.name=P+'parcel end'
        k=ob.shape_key_add(name='Free end')
        for p in k.data:
            a=tx.inverted()@(p.co*1000)
            f=max(0,(h*.51-a.z)/105)**2
            a.y-=8*f
            a.x+=13*f
            a.z+=2*f
            p.co=(tx@a)*.001
        for t in range(-3,126,4):
            k.value=.27+.21*sin(.124*t)+.057*sin(.238*t)+.32*exp(-.01*(t-59)**2)
            k.keyframe_insert('value',frame=t)

def matched_decoration():
    # Floral transfer on the sloping well, with gaps in the printed gold.
    rng=random.Random(SEED+211)
    def q(x,y):
        r=math.hypot(x,y)
        if r<62: return saucer_z(x,y)+.109
        return 9.969+(r-62)*.438
    with batch('Limoges • matching saucer posies'):
        for t in [6.019,4.439,2.85,1.277]:
            def at(u,v):
                return ((56+v)*cos(t)-u*sin(t),(56+v)*sin(t)+u*cos(t))
            def petal(x,y,a,l,w,c):
                rows=[]
                for i in range(7):
                    f=i/6
                    b=(.02+sin(pi*f)**.73)*w*.51
                    u=x+f*l*cos(a)
                    v=y+f*l*sin(a)
                    row=[]
                    for k in (-b,b):
                        X,Y=at(u+sin(a)*k,v-cos(a)*k)
                        row.append((X,Y,q(X,Y)))
                    rows.append(row)
                skin(rows,c,False,True,False)
            stroke([at(-13+i*.74,-3+4.3*sin(i*.087)) for i in range(38)],q,'cornflower',.44)
            stroke([at(-12+i*.81,-2+2.11*sin(i*.22)) for i in range(27)],q,'old gold',.39)
            for j,(x,y,a,l) in enumerate([(-11,-2,-2.46,6.4),(-9,-1.3,2.26,8.14),(-9,-1.3,-1.52,6.37),
                                           (-5,.26,2.16,7.13),(3,.67,-.37,8.74),(8,-.21,1.05,6.92),(12,-1.7,-.24,6)]):
                petal(x,y,a,l,1.87,'bleed' if j%3 else 'cornflower')
            for x,y,sz in [(0,2.1,1),(13,1,.59)]:
                for j in range(8):
                    a=j*tau/8+rng.uniform(-.19,.27)
                    petal(x+sz*.89*cos(a),y+sz*.89*sin(a),a,rng.uniform(3.1,5.13)*sz,sz*rng.uniform(1.31,2.16),
                          'bleed' if j%3==1 else 'cornflower')
                petal(x-sz,y,0,sz*2,sz*2,'old gold')
        for j in range(31):
            t=3.12+.097*j
            if j in [6,13,25,29]:continue
            a=rng.uniform(.55,.91)
            stroke([((66+a*cos(b))*cos(t+b*.004),(66+a*cos(b))*sin(t+b*.004)) for b in ring(7)],
                  q,'old gold' if j%4 else 'wash',.59)
    with batch('Spoon • edge of worn plate and tarnish'),frame(-6,-50,6.91,-5):
        for a,b in [(1.03,1.57),(1.75,3.6),(3.77,4.01),(4.2,5.7)]:
            wire([(18.51*cos(t),(11.87-2.7*cos(t))*sin(t),7.53+.56*cos(t))
                  for t in [a+(b-a)*j/22 for j in range(23)]],lambda f:.052+.13*sin(pi*f),'brass',4)
        for j in range(23):
            t=rng.uniform(2.78,4.21)
            r=rng.uniform(.67,.95)
            x=18.6*r*cos(t)
            y=(11.96-2.7*r*cos(t))*r*sin(t)
            z=6.48*r*r+.56*r*cos(t)+1.14
            w=rng.uniform(.071,.34)
            bead(x,y,z+.03,w,w*1.46,w*.39,'iron' if j%5 else 'brass',6,2)

def pocket_print():
    # A postcard tucked among the business correspondence. A village clock
    # tower, chimneys and a street of slate roofs in two-colour letterpress.
    rr=random.Random(SEED+821)
    for name,c in [('photogravure',(.111,.085,.063)),('halftone',(.281,.242,.19)),
                   ('plate sky',(.506,.458,.349)),('silver print',(.054,.045,.034))]:
        finish_material(name,c,.71,0,.034,78,1298)
    with batch('Souvenir • tour de l’horloge'),frame(606,347,0,5),frame(11,-73,128,1,92,-12):
        tx=T.copy()
        box(0,-46,-1.1,69,99,.93,'duplicate',.4)
        with frame(0,55.5,0):
            box(0,0,0,96,119,1.28,'bone',.38,r=1)
            box(0,1,1.32,88,109,.19,'plate sky')
            for x in (-43,43): box(x,1,1.54,.97,108,.14,'photogravure')
            for y in (-52,54): box(0,y,1.54,86,.97,.16,'photogravure')
            def silhouette(pts,h,m):
                B.mesh([(x,y,h) for x,y in pts],[tuple(range(len(pts)))],m)
            for j in range(31):
                x=rr.uniform(-37,35);y=rr.uniform(9,51)
                stroke([(x-3,y),(x,y+.51),(x+6,y-.18)],lambda x,y:1.56,
                        'onion skin' if j%4 else 'halftone',rr.uniform(.32,1.1))
            # Distant ridgeline, then the buildings.
            for j in range(2):
                silhouette([(-42,-49),(42,-49)]+[(42-k*3,rr.uniform(-2,8)+6*sin(k*.37)-j*10) for k in range(29)],
                    1.78+.13*j,'halftone' if not j else 'photogravure')
            box(8,-8,2.13,19,46,.2,'photogravure')
            box(4,-8,2.39,11,46,.23,'halftone')
            silhouette([(-4,15),(20,15),(16,21),(8,46),(.32,22)],2.68,'silver print')
            silhouette([(-2.5,16),(6,16),(8,46),(1,20)],2.71,'photogravure')
            box(8,45,2.73,.95,10,.25,'silver print')
            box(8,47,2.77,4,.91,.26,'silver print')
            for i in (-2,12,15):
                box(8,i,2.83,21,1.31,.15,'silver print')
            disc(5,5,3.04,5.93,.18,'silver print',20)
            disc(5,5,3.25,4.54,.17,'bone',20)
            stroke([(2,7),(5,5),(5,9)],lambda x,y:3.64,'silver print',1.11)
            for j in range(8):
                x=-36+j*10.31
                w=rr.uniform(9.75,13.7)
                y=rr.uniform(-22,-11)+(11 if j==0 else 0)
                z=3.8+.77*j
                m='plate sky' if j%3 else 'halftone'
                box(x,(y-49)*.5,z,w,49+y,.12,m)
                silhouette([(x-w*.54,y),(x+w*.54,y),(x+w*.17,y+11),(x-w*.36,y+11)],z+.19,'silver print')
                box(x+1,y+11,z+.24,2.26,6.8,.21,'photogravure')
                for row in range(2):
                    for s in [-1,1]:
                        box(x+2.67*s,y-5-row*8,z+.27,2.45,4.41,.23,'silver print')
            for i in range(7):
                a=rr.uniform(-40,35)
                stroke([(a,34),(a+1.58,32),(a+4.21,33.5)],lambda x,y:3,'photogravure',.77)
        # Compress all the relief into the inked surface.
        inv=tx.inverted()
        for j,v in enumerate(B.v):
            a=inv@(v*1000)
            if a.z>1.3:a.z=1.3+(a.z-1.3)*.068
            B.v[j]=.001*(tx@a)

def paper_fibres(q,w,d,index):
    # Ragged nicks on the near edges of the two much-handled envelopes.
    r=random.Random(1301+index)
    for xx in ([.184*w,.389*w,-.114*w] if index==0 else [-.16*w,-.286*w]):
        for j in range(12):
            x=xx+r.uniform(-4,4); y=-.5*d
            z=q(x,y)-r.uniform(.07,.59)
            wire([(x,y+.13,z),(x+r.uniform(-.62,.35),y-.29,z-.12),
                  (x+r.uniform(-1.17,.34),y-r.uniform(.45,1.36),z-.17)],
                  r.uniform(.045,.151),'onion skin' if j%2 else 'bone',3)
    if index==0:
        for j in range(13):
            x=56.14+r.uniform(-2.13,1.76)
            y=-14.76+r.uniform(-3.4,3.39)
            stroke([(x,y),(x+.381,y+.18)],q,'tannin',r.uniform(.13,.71))

def darned_patch():
    # Mismatched linen thread making a little ladder across a fraying hem.
    with batch('Serviette • herringbone repair'),frame(-82,-47,0,5):
        for j in range(21):
            a=.642+j*.0087
            path=[]
            for k in range(5):
                x,y,z=linen_coord(a+.003*sin(k*1.72),.031+k*.023,2)
                path.append((x,y,z+.31+.18*cos(j*3.1+k*3.06)))
            wire(path,.226,'string' if j%3 else 'bone',4)
        for j in range(6):
            path=[]
            for k in range(12):
                x,y,z=linen_coord(.637+k*.016,.037+j*.014,2)
                path.append((x,y,z+.411+.15*sin(k*3.1+j*3)))
            wire(path,.183,'blue' if j in (0,3) else 'bone',4)
        x,y,z=linen_coord(.637,.042,2)
        wire([(x,y,z+.41),(x-2,y-.93,z+.56),(x-3.21,y-2.7,z+.36),
              (x-2.75,y-4.1,z-.72),(x-.13,y-5.3,z-2.76)],.191,'blue',4,3)
