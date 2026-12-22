"""Perrin, repair 317. Local dimensions in mm from the centre of the case at the mat.
Batches follow actual parts. No dependency on other packages, render scripts or fonts.
The drawing is rotated so the baseline rises slightly on the S3 screen.
The case and pendant use CASE axes. Mechanism and mat parts use ROOT axes.
Part buffers use (x, y) centres and absolute heights, with a local XY origin on each arbor.
Use a separate Part per moving organ. Add finishing passes to build() after the
part they decorate. Engraving collected by inscriptions() instead joins each bridge
at finish(), indexed by face height. Rotate levers with index() and oscillators
with rotate_balance(). Spring poses are relative shape keys.
"""
import base, bpy, math, random
from math import tau, pi, sin, cos, atan2, hypot, radians
from mathutils import Vector

SEED = 1964317
ANGLE = -.27
RADIUS = base.CASE_RADIUS*1000
Z = round((base.MOVEMENT_Z-base.TOP)*1000,6)
BZ = round((base.BALANCE[2]-base.TOP)*1000,6)
B = tuple(round(1000*((base.BALANCE[0]-base.HEART[0])*c+(base.BALANCE[1]-base.HEART[1])*s),6)
          for c,s in [(cos(ANGLE),sin(ANGLE)),(-sin(ANGLE),cos(ANGLE))])
O = (0,0)
BARREL, WIND = (-7.4,10),(-6.4,22.35)
THIRD, FOURTH, ESC = (10.2,3.9),(15,-4.6),(8.5,-10.7)
FORK = (-1.12,-8.35)
TURNS, TEETH = 10,15
CENTRE_N,THIRD_N,FOURTH_N=80,75,64
THIRD_P,FOURTH_P,ESC_P=10,10,8
BAL_AMP = radians(192)
COIL_SAMPLES, COIL_POSES = 1120, 24
SPRING_R0, SPRING_R1 = 1., 8.2
TIMING_ANGLES=(9,28,51,77,104,131,155)
TIMING_RADII=(.571,.461,.61,.425,.558,.412,.529)
PERLAGE_STEP=1.682
MASK_RES=2048
RIM_DINGS=((.294,.453,.356),(2.991,.779,.228),(3.807,.58,.168),(4.527,.631,.273),(5.7,.23,.085))
MILLED,BEAD_COUNT = 396,254
MAT_FLAKES, LINT = 71, 13
RUBBED={10.82:[(-21.53,0),(-15.88,18.51)],
        10.938:[(2.18,9.27),(9.72,14.)],
        11.285:[(11.13,1.64),(16.71,10.46)],
        11.555:[(14.8,-7.01),(20.48,-11.696)],
        11.95:[(10.60,-11.09),(-1.,-20.35)],
        11.25:[(-10.32,-19.48)]}
PREFIX='HEART_'
def offset(p,r,a): return p[0]+r*cos(a),p[1]+r*sin(a)
def shift(p,x,y,a=0): return p[0]+x*cos(a)-y*sin(a), p[1]+x*sin(a)+y*cos(a)
def arc(p,r,a,b,n): return [offset(p,r,a+(b-a)*i/n) for i in range(n+1)]
def cubic(p,q,r,s,n=18):
    return [tuple((1-t)**3*x+3*t*(1-t)**2*y+3*t*t*(1-t)*z+t**3*w for x,y,z,w in zip(p,q,r,s)) for t in (i/n for i in range(n+1))]
def path(p,*args,n=46):
    a=[p]
    for pt in args:
        if isinstance(pt[0],tuple): a.extend(cubic(a[-1],*pt,n=n)[1:])
        else: a.append(pt)
    return a
def unit(x,y):
    l=max(.000001,hypot(x,y))
    return x/l,y/l
def dot(a,b):return a[0]*b[0]+a[1]*b[1]
def inside(poly,d):
    # Miter the arris of a milled profile, restricting individual cuts at sharp corners.
    A=[]
    for i,p in enumerate(poly):
        q,r=poly[i-1],poly[(i+1)%len(poly)]
        a=unit(q[1]-p[1],p[0]-q[0])
        b=unit(p[1]-r[1],r[0]-p[0])
        k=d/max(.40,1+dot(a,b))
        A.append((p[0]+(a[0]+b[0])*k,p[1]+(a[1]+b[1])*k))
    return A
def new_obj(name,data,parent=None,pos=O):
    o=bpy.data.objects.new(PREFIX+name,data)
    COL.objects.link(o)
    o.parent=parent
    o.location=(pos[0]*.001,pos[1]*.001,0)
    return o

def metal(key,col,rough=.3,met=.84,grain=1.,stretch=1.,coat=0.):
    m=bpy.data.materials.new(PREFIX+key)
    M[key]=m
    m.use_nodes=True
    nt=m.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Metallic'].default_value=met
    bs.inputs['Base Color'].default_value=(*col,1.)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=.116
    def node(name,x,y):
        a=nt.nodes.new('ShaderNode'+name)
        a.location=(x,y)
        return a
    link=nt.links.new
    if not grain:return
    mm=node('VectorMath',-1110,10)
    mm.operation='SCALE'
    mm.inputs['Scale'].default_value=1000.
    link(node('TexCoord',-1320,10).outputs['Object'],mm.inputs[0])
    tc=mm.outputs[0]
    def noise(v,scale,x,y,detail):
        a=node('TexNoise',x,y)
        a.inputs['Scale'].default_value=scale
        a.inputs['Detail'].default_value=detail
        a.inputs['Roughness'].default_value=.62
        link(v,a.inputs['Vector'])
        return a.outputs[0]
    stains=noise(tc,.412,-840,350,5)
    brushed=key in ('ormolu','maillechort','frost','lemon','champagne','rose_gold','damas','sterling','nickel')
    temper=key in ('steel','straw','plum','storm','blue','peacock','indigo','spring','brass','honey')

    vec=node('VectorMath',-870,-90)
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(1/stretch,1,.8)
    link(tc,vec.inputs[0])
    fine=noise(vec.outputs[0],14.85 if brushed or temper else 21,-650,-80,2)
    tint=node('ValToRGB',-480,520)
    for e,v,f in zip(tint.color_ramp.elements,(.28,.69),((.60,.46,.38),(1.24,1.27,1.3))):
        e.position=v
        e.color=(*(min(1,c*(1+grain*(i-1))) for c,i in zip(col,f)),1)
    if brushed or temper:
        mix=node('MixRGB',-655,660)
        mix.inputs[0].default_value=.442 if brushed else .292
        link(fine,mix.inputs[1])
        link(stains,mix.inputs[2])
        link(mix.outputs[0],tint.inputs[0])
    else:link(stains,tint.inputs[0])
    link(tint.outputs[0],bs.inputs['Base Color'])
    mix=node('MixRGB',-400,85)
    mix.inputs[0].default_value=.48
    link(fine,mix.inputs[1])
    link(stains,mix.inputs[2])
    a=node('MapRange',-185,80)
    a.inputs[1].default_value=.28
    a.inputs[2].default_value=.72
    a.inputs[3].default_value=rough+.19*grain
    a.inputs[4].default_value=max(.065,rough-.15*grain)
    link(mix.outputs[0],a.inputs[0])
    link(a.outputs[0],bs.inputs['Roughness'])
    bump=node('Bump',-235,-200)
    bump.inputs['Strength'].default_value=(.57 if brushed else .43 if temper else .32)*grain
    bump.inputs['Distance'].default_value=.000009
    link(fine,bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
def metallurgy():
    metal('brightcut',(.942,.727,.352),.118,.955,.29,11)
    metal('sterling',(.412,.469,.527),.218,.898,1.156,3.61)
    metal('nickel',(.417,.469,.522),.286,.89,.87,9)
    metal('silver',(.75,.789,.847),.18,.94,.55,6)
    metal('gun',(.105,.114,.126),.31,.86,.8,5)
    metal('frost',(.576,.395,.19),.32,.881,1.12,2.36)
    metal('rose_gold',(.567,.294,.141),.295,.873,.949,6.28)
    metal('lemon',(.622,.492,.24),.33,.84,1.146,1.38)
    metal('champagne',(.546,.422,.271),.304,.865,.978,8.6)
    metal('steel',(.289,.304,.327),.24,.907,1.31,5)
    metal('straw',(.301,.141,.063),.209,.831,1.01,5.337,.096)
    metal('plum',(.099,.038,.084),.236,.797,1.05,3.157,.21)
    metal('storm',(.022,.043,.086),.197,.736,1.21,4.269,.13)
    metal('ormolu',(.459,.268,.087),.36,.86,1.15,3.41)
    metal('maillechort',(.372,.419,.42),.275,.882,1.162,12.41)
    metal('index_sector',(.524,.353,.148),.302,.886,1.156,6.1)
    metal('brass',(.76,.405,.095),.31,.83,.85,5)
    metal('honey',(.94,.61,.195),.225,.88,.7,6)
    metal('edge',(.99,.741,.378),.172,.91,.45,6)
    metal('copper',(.69,.265,.109),.27,.83,.94,4)
    metal('antique',(.28,.134,.049),.44,.74,1.2)
    metal('well',(.078,.052,.038),.465,.79,1.18)
    metal('blue',(.014,.043,.161),.201,.78,1.09,5,.162)
    metal('peacock',(.024,.106,.192),.238,.735,1.06,6,.132)
    metal('indigo',(.061,.034,.135),.235,.728,.93,3,.144)
    metal('spring',(.023,.054,.131),.242,.824,.814,8)
    metal('azure',(.105,.268,.53),.19,.83,.25,10)
    metal('polish',(.238,.393,.617),.124,.928,.472,13)
    metal('crystal',(.267,.004,.036),.095,.041,0,1,.158)
    gem=M['crystal'].node_tree.nodes.get('Principled BSDF')
    gem.inputs['Transmission Weight'].default_value=.862
    gem.inputs['IOR'].default_value=1.758
    for key,tint,rough,ior,t in [('rose',(.376,.022,.103),.086,1.755,.83),
            ('cassis',(.245,.014,.134),.081,1.755,.845),('pigeon',(.191,.001,.015),.096,1.753,.947),('oxblood',(.238,.008,.024),.128,1.75,.789),('essence',(.83,.56,.269),.102,1.468,.87)]:
        metal(key,tint,rough,.018,0,1,.073)
        stone=M[key].node_tree.nodes.get('Principled BSDF')
        stone.inputs['Transmission Weight'].default_value=t
        stone.inputs['IOR'].default_value=ior
    metal('ruby',(.192,.003,.017),.148,.28,0,1,.66)
    metal('wine',(.032,.0015,.009),.18,.37,0,1,.7)
    metal('garnet',(.484,.013,.062),.23,.4,0,1,.44)
    metal('amber',(.403,.175,.041),.154,.499,0,1,.869)
    metal('oil',(.155,.06,.015),.12,.49,0,1,.83)
    metal('ink',(.027,.013,.009),.536,.127,0)
    metal('niello',(.231,.169,.111),.341,.792,.69,3.47)
    metal('slot',(.008,.011,.021),.43,.57,0)
    metal('silk',(.501,.41,.278),.65,.07,0)
    metal('oxide',(.105,.092,.051),.63,.44,0)

class Part:
    """Mesh buffer. Profiles are turned counterclockwise in a radius/height section."""
    def __init__(self, name,p=O,parent=None):
        self.name,self.p,self.parent=name,p,parent
        self.v,self.f,self.mi,self.sm,self.mats=[],[],[],[],{}
    def top(self,z):
        self.plateface=len(self.f)-1
        self.top_z=z
        self.bores=[]
        self.cap_points=[self.v[i][:2] for i in self.f[self.plateface]]
    def drill(self,p,r,z,h):
        if abs(z-getattr(self,'top_z',-200))>.001:return False
        # Keep a narrow land around reamed holes.
        P=self.cap_points
        c=False
        for j,u in enumerate(P):
            v=P[j-1]
            if (u[1]>p[1])!=(v[1]>p[1]) and p[0]<(v[0]-u[0])*(p[1]-u[1])/(v[1]-u[1])+u[0]:c=not c
            d=v[0]-u[0],v[1]-u[1]
            t=min(1,max(0,dot(d,(p[0]-u[0],p[1]-u[1]))/max(.00001,dot(d,d))))
            if hypot(p[0]-u[0]-d[0]*t,p[1]-u[1]-d[1]*t)<r+.07:return False
        if not c or any(math.dist(q,p)<r+R+.03 for q,R in self.bores):return False
        self.bores.append((p,r))
        self.turn(p,[(r+.001,z,'edge'),(r-.082,z-.083,'antique'),(r-.106,z-h*.81,'slot'),(r-.144,z-h,'gun'),(.31*r,z-h)],'well',64)
        return True
    def sink(self):
        from mathutils.geometry import tessellate_polygon
        z=self.top_z
        loops=[self.cap_points]+[arc(p,r,tau,0,64)[:-1] for p,r in self.bores]
        mat=list(self.mats)[self.mi[self.plateface]]
        for buf in (self.f,self.sm,self.mi):buf.pop(self.plateface)
        k=len(self.v)
        self.v.extend((*p,z) for loop in loops for p in loop)
        for a,b,c in tessellate_polygon([[Vector(v) for v in loop] for loop in loops]):
            p,q,r=(self.v[k+i] for i in (a,b,c))
            det=(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
            if abs(det)>1e-10:self.face((k+a,k+b,k+c) if det>0 else (k+c,k+b,k+a),mat)
    def incise(self,engraving):
        """Triangulate through letter strokes, with the cut's ridge at full depth
        and bevel clean to the land. Resolve cross strokes by retaining the deeper cut.
        Work in millimetres here to preserve the arris of a 30 micron line.
        """
        from mathutils.geometry import delaunay_2d_cdt
        loops=[self.cap_points]+[arc(p,r,0,tau,64)[:-1] for p,r in self.bores]
        mat=list(self.mats)[self.mi[self.plateface]]
        for buf in (self.f,self.sm,self.mi):buf.pop(self.plateface)
        z=self.top_z
        faces=[]
        P=[]
        for loop in loops:
            faces.append(list(range(len(P),len(P)+len(loop))))
            P.extend(loop)
        cap=len(faces)
        depth=[None]*cap
        kinds=[mat]*cap
        start=len(P)
        P.extend(pt[:2] for pt in engraving.v)
        for idx,f in enumerate(engraving.f):
            m=list(engraving.mats)[engraving.mi[idx]]
            for corners in ((f[0],f[1],f[2]),(f[2],f[3],f[0])):
                a,b,c=[engraving.v[i] for i in corners]
                dx,dy=b[0]-a[0],b[1]-a[1]
                ex,ey=c[0]-a[0],c[1]-a[1]
                area=dx*ey-dy*ex
                if abs(area)<.000001:continue
                x1=((b[2]-a[2])*ey-(c[2]-a[2])*dy)/area
                y1=((c[2]-a[2])*dx-(b[2]-a[2])*ex)/area
                depth.append((x1,y1,a[2]-x1*a[0]-y1*a[1]))
                kinds.append(m)
                faces.append([start+i for i in (corners if area>0 else corners[::-1])])
        coords,_,tris,_,_,ids=delaunay_2d_cdt([Vector(p) for p in P],[],faces,1,1.e-8)
        # A nearly collapsed constraint may be returned as the outside of a
        # stroke by CDT. A triangle centroid must be inside its source stroke.
        for ii,(f,labels) in enumerate(zip(tris,ids)):
            x,y=(sum(coords[j][i] for j in f)/len(f) for i in (0,1))
            def match(q):
                if q<cap:return True
                a,b,c=[P[e] for e in faces[q]]
                for u,v in ((a,b),(b,c),(c,a)):
                    if (v[0]-u[0])*(y-u[1])-(v[1]-u[1])*(x-u[0]) < -.0000003:return False
                return True
            ids[ii]=[q for q in labels if match(q)]
        dz=[0.]*len(coords)
        st=len(self.v)
        for tri,labs in zip(tris,ids):
            if 0 not in labs or any(0<x<cap for x in labs):continue
            strokes=[i for i in labs if i>=cap]
            for i in strokes:
                a,b,c=depth[i]
                for j in tri:
                    x,y=coords[j]
                    dz[j]=max(-.21,min(dz[j],a*x+b*y+c))
            self.face(tuple(j+st for j in tri),kinds[strokes[-1]] if strokes else mat)
        # Make the outer end walls flush, including overlapping cuts and burrs.
        for tri,labs in zip(tris,ids):
            if 0 in labs and not any(i>=cap for i in labs):
                for j in tri:dz[j]=0
        self.v.extend((pt[0],pt[1],z+d) for pt,d in zip(coords,dz))
    def finish(self):
        cuts=LETTERS.get(getattr(self,'top_z',0))
        if cuts:self.incise(cuts)
        elif getattr(self,'bores',[]):self.sink()
        me=bpy.data.meshes.new(PREFIX+self.name)
        me.from_pydata([(x*.001,y*.001,z*.001) for x,y,z in self.v],[],self.f)
        for mat in self.mats:me.materials.append(M[mat])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        if self.name not in ('Spiral_bleui','Perlage','Rinceaux','Rinceaux_sur_coq','Derages','Traces_de_couteau','Huile_fine'):
            me.shade_smooth()
            me.set_sharp_from_angle(angle=.187)
        return new_obj(self.name,me,self.parent or ROOT,self.p)
    def face(self,f,m,s=False):
        self.f.append(f)
        self.mi.append(self.mats.setdefault(m,len(self.mats)))
        self.sm.append(s)
    def strip(self,i,j,n,m,s=False,closed=True):
        for k in range(n if closed else n-1):
            l=(k+1)%n
            self.face((i+k,i+l,j+l,j+k),m,s)
    def turn(self,p,P,m,n=64,angles=None,axis=None,flute=None):
        # axis=(bearing,height) turns work horizontally for stem, hinge, timing nuts.
        a,b=angles if angles else (0,tau)
        count=n+int(bool(angles))
        tr=[(cos(a+(b-a)*i/n),sin(a+(b-a)*i/n)) for i in range(count)]
        v0=len(self.v)
        for j,row in enumerate(P):
            r,z=row[:2]
            k=len(self.v)
            for i,(u,v) in enumerate(tr):
                R=r if flute is None else flute(i,j,r)
                if axis:
                    ang,h=axis
                    self.v.append((*shift(p,z,R*u,ang),h+R*v))
                else:self.v.append((p[0]+u*R,p[1]+v*R,z))
            if j:
                pm=P[j-1][2] if len(P[j-1])>2 else m
                self.strip(k-count,k,count,pm,abs(r-P[j-1][0])<.00001 and not flute,not angles)
        if angles:
            self.face(tuple(v0+count*i for i in range(len(P))),m)
            self.face(tuple(v0+count*i-1 for i in range(len(P),0,-1)),m)
    def disc(self,p,r,z,h,m,b=.05,n=56,e=None,axis=None):
        b=min(h*.45,b,r*.3)
        P=[(r-b,z),(r,z+b),(r,z+h-b,e or m),(r-b,z+h)] if b else [(r,z),(r,z+h)]
        k=len(self.v)
        self.turn(p,P,m,n,axis=axis)
        self.face(tuple(range(k+n-1,k-1,-1)),m)
        self.face(tuple(range(len(self.v)-n,len(self.v))),m)
    def ring(self,p,r,R,z,h,m,b=.04,n=96,e=None,angles=None,axis=None):
        b=min(h*.45,(R-r)*.35,b)
        P=[(r,z),(R-b,z),(R,z+b),(R,z+h-b,e or m),(R-b,z+h),(r+b,z+h,e or m),(r,z+h-b),(r,z)] if b else [(r,z),(R,z),(R,z+h),(r,z+h),(r,z)]
        self.turn(p,P,m,n,angles,axis)
    def mill(self,poly,z,h,m,b=.055,e=None):
        if sum(poly[i-1][0]*v[1]-poly[i-1][1]*v[0] for i,v in enumerate(poly))<0:poly=poly[::-1]
        n=len(poly)
        b=min(b,.42*h)
        k=len(self.v)
        self.v.extend((*p,z) for p in poly)
        self.face(tuple(range(k+n-1,k-1,-1)),m)
        self.v.extend((*p,z+h-b) for p in poly)
        self.strip(k,k+n,n,m)
        if b:
            self.v.extend((*p,z+h) for p in inside(poly,b))
            self.strip(k+n,k+2*n,n,e or m)
        self.face(tuple(range(len(self.v)-n,len(self.v))),m)
    def bar(self,p,l,w,z,h,a,m,b=.04,e=None):
        self.mill([shift(p,u*l,v*w,a) for u,v in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]],z,h,m,b,e)
    def cut(self,pts,z,w,m='ink',glint='edge',taper=.2):
        # Pair of opposing facets in imitation of a graver's changing attack.
        k=len(self.v)
        if self.name=='burin':
            def mid(a,b):
                factor=min(.28,.015/max(.0001,math.dist(a,b)))
                return a[0]*(1-factor)+b[0]*factor,a[1]*(1-factor)+b[1]*factor
            pts=[pts[0],mid(pts[0],pts[1])]+pts[1:-1]+[mid(pts[-1],pts[-2]),pts[-1]]
        for j,p in enumerate(pts):
            l,r=pts[max(0,j-1)],pts[min(len(pts)-1,j+1)]
            x,y=unit(l[1]-r[1],r[0]-l[0])
            d=w*.5*(taper+(1-taper)*max(0,sin(pi*j/(len(pts)-1)))**.55)
            if self.name=='burin':
                self.v.extend([(p[0]-d*x,p[1]-d*y,0),(*p,-.584*d if j and j<len(pts)-1 else 0),(p[0]+d*x,p[1]+d*y,0)])
            else:
                self.v.extend([(p[0]-d*x,p[1]-d*y,z+.002+d*.205),(*p,z+.001),(p[0]+d*x,p[1]+d*y,z+.002+d*.204)])
            if j:
                i=k+3*j
                self.face((i-3,i,i+1,i-2),m)
                self.face((i-2,i+1,i+2,i-1),glint)
    def line(self,p,q,z,w,m='ink',glint='edge'):
        self.cut([p,q],z,w,m,glint,1)
    def grooves(self,p,r,z,count,pitch=.073,m='antique',n=128):
        for i in range(count):
            R=r+i*pitch
            self.turn(p,[(R+.015,z+.003,m),(R,z+.004,'edge'),(R-.011,z+.014)],m,n)

def watchcase():
    q=Part('Boite_argent',parent=CASE)
    R=RADIUS
    q.disc(O,27.4,0,5.29,'sterling',.67,200)
    q.turn(O,[(26,.2),(27.4,.26),(28.6,.83),(29.4,1.8),(29.89,2.38,'silver'),(30.1,2.55),(30.16,2.82,'gun'),(30.,3.03),(30.18,3.23),(30.71,3.95),(R-.05,4.81),(R-.05,6.2),(30.74,7.05),(30.3,7.62,'gun'),(30.19,7.72),(30.22,8.07,'silver'),(30.5,8.28),(30.46,8.54),(30.16,8.83),(29.6,9.08,'silver'),(29.38,9.14),(28.39,9.14,'gun'),(28.16,8.95),(28.13,8.33),(27.91,8.17),(27.81,5.02),(26,.2)],'sterling',849)
    q.turn(O,[(30.75,4.65),(R,4.84),(R,6.12),(30.75,6.36)],'nickel',MILLED*3,flute=lambda i,j,r:r-[0,0,.17][i%3])
    q.grooves(O,28.61,9.14,4,.17,'gun',640)
    q.ring(O,27.47,28.12,7.81,.76,'honey',.096,225,'edge')
    worn_edge(q)
    q.finish()
    lid=Part('Cuvette', (63,0),CASE)
    lid.disc(O,28,0,1.69,'damas',.55,180)
    lid.turn(O,[(26,.18),(28.3,.23),(29.42,.69),(30.1,1.38),(30.6,2.55),(30.6,3.45,'silver'),(30.31,3.88),(29.68,4.13),(29.3,4.19),(28.77,4.19,'gun'),(28.54,4.02),(28.51,3.51),(28.11,3.45),(27.51,2.14),(26.65,1.69),(26,.18)],'sterling',395)
    lid.turn(O,[(30.48,2.34),(30.73,2.63),(30.73,3.36),(30.48,3.59)],'sterling',900,flute=lambda i,j,r:r-.16*(i%3==1))
    lid.grooves(O,28.99,4.19,3,.145,'gun',211)
    lid.grooves(O,24.6,1.69,4,.29,'gun',185)
    lid.finish()
    k=Part('Charniere',parent=CASE)
    ax=(pi/2,4.8)
    k.disc((31.45,0),.71,-7.6,15.2,'gun',.15,32,axis=ax)
    for i in range(3):
        k.ring((31.45,0),.76,1.52,-7.36+4.94*i,4.81,'sterling',.15,48,'silver',axis=ax)
        k.bar((32.65 if i==1 else 30.46,(i-1)*4.94),2.1,4.8,3.4,1.45,0,'sterling',.18,'silver')
    for i,(x,y,z) in enumerate(k.v):
        if -7.5<y<-6.49 and z>5.91:
            s=max(0,1-abs(x-31.081)*1.688-abs(y+7.225))
            k.v[i]=(x,y+.281*s,z-.361*s)
    k.finish()

def pendant():
    k=Part('Couronne',parent=CASE)
    ax=(pi*.5,5.9)
    k.turn(O,[(1.9,29),(3.17,30.55),(3.33,30.84),(3.32,31.53,'gun'),(2.79,31.81),(2.39,32.24),(2.51,33.45),(2.86,33.62),(2.86,34.08),(1.13,34.24),(1.13,35.85)],'sterling',64,axis=ax)
    k.turn(O,[(1,35),(2.51,35),(3.76,35.5),(4.37,36.68),(4.45,38.21),(3.92,39.48),(2.89,40.3),(1,40.6)],'sterling',160,axis=ax,flute=lambda i,j,r:r-(.27 if i%4==1 else .04))
    k.disc(O,1.79,40.38,.49,'honey',.18,48,axis=ax)
    k.disc((0,32.76),.87,-4.65,9.3,'gun',axis=(0,5.9))
    for s in (-1,1):
        k.disc((0,32.76),1.52,2.53,2.23,'silver',.19,36,axis=(0 if s==1 else pi,5.9))
    k.finish()
    # Freely pivoted bow lying with the far edge resting on the mat.
    q=Part('Belieres',(0,32.76),CASE)
    q.turn((0,9.24),[(8.74,0),(9.05,-.81),(10.02,-1.14),(10.91,-.83),(11.23,0),(10.91,.83),(10.02,1.14),(9.05,.81),(8.74,0)],'sterling',144,(-1.199,pi+1.199))
    bow=q.finish()
    bow.location.z=.0059
    bow.rotation_euler.x=-.251

def build():
    global M,COL,ROOT,CASE,rng,LETTERS,EDGES
    EDGES=[]
    LETTERS={}
    M={}
    rng=random.Random(SEED)
    COL=bpy.data.collections.new('HEART')
    bpy.context.scene.collection.children.link(COL)
    ROOT=new_obj('Ebauche',None)
    ROOT.location=(*base.HEART[:2],base.TOP)
    ROOT.rotation_euler.z=ANGLE
    ROOT.empty_display_size=.025
    CASE=new_obj('Case_axes',None,ROOT)
    CASE.rotation_euler.z=-ANGLE
    CASE.empty_display_size=.018
    metallurgy()
    turned_finish('damas',(.396,.445,.498),.342)
    turned_finish('pearls',(.392,.338,.201),.375,True)
    turned_finish('smoked',(.249,.253,.242),.345,True)
    satin('damas')
    inscriptions()
    watchcase()
    pendant()
    plate()
    pearlwork()
    recesses()
    train()
    engine_turning()
    bridges()
    escapement()
    balance()
    cock()
    swan_neck()
    ornament()
    patina()
    lubricate()
    oily_rims()
    residues()
    bench_litter()
    fitments()
    tissue_spares()
    worn_silver()
    loose_hands()
    crown_work()
    setting_yoke()

# Horological cuts and bearings
def toothring(k,p,r,z,h,N,m='brass',e='edge',a=0,kind='train',inner=None):
    # r is the pitch radius. One tooth is aligned with a.
    module=2*r/N
    if kind=='escape':
        section=[(-.5,-.82),(-.22,-.8),(.065,-.36),(.069,.235),(.19,.365),(.435,.345),(.435,.204),(.273,.14),(.245,-.45),(.352,-.73)]
    elif kind=='click':
        section=[(-.5,-1.04),(-.32,-1.03),(.08,-.31),(.23,.93),(.42,.85),(.42,-.73)]
    else:
        section=[(-.5,-1.15),(-.36,-1.15),(-.31,-1.03),(-.22,.26),(-.15,.74),(-.065,.9),(.065,.9),(.15,.74),(.22,.26),(.31,-1.03),(.36,-1.15)]
    def pos(i,d):return offset(p,r+d*module,a+i*tau/N)
    outline=[pos(i+u,v) for i in range(N) for u,v in section]
    if not inner:
        k.mill(outline,z,h,m,min(.046,module*.12),e)
        return
    # Hollow wheel, wall and two shoulders. Concentric inner loop spans full tooth.
    b=min(.056,module*.171,h*.24)
    count=len(outline)
    start=len(k.v)
    for loop,H,mat in [(outline,z,m),(outline,z+h-b,e),(inside(outline,b),z+h,m)]:
        k.v.extend((*v,H) for v in loop)
    k.strip(start,start+count,count,m)
    k.strip(start+count,start+count*2,count,e)
    # Fan caps down to a simpler inner drill.
    c=6 if N<45 else 3
    for j,(R,H) in enumerate([(inner+b,z+h),(inner,z+h-b),(inner,z)]):
        idx=len(k.v)
        k.v.extend((*offset(p,R,a+tau*(i/c-.5)/N),H) for i in range(N*c))
        if j:k.strip(idx-N*c,idx,N*c,e if j==1 else m,j==2)
        if j==1:continue
        if kind=='escape':
            for i in range(N):
                face=[start+(0 if j else 2*count)+(i*len(section)+u)%count for u in range(len(section)+1)]
                face.extend(idx+(i*c+u)%(N*c) for u in range(c,-1,-1))
                k.face(tuple(face[::-1] if j else face),m)
            continue
        for i in range(N*c):
            l=round(i*len(section)/c)
            t=round((i+1)*len(section)/c)
            face=[start+(0 if j else 2*count)+u%count for u in range(l,t+1)]
            face.extend((idx+(i+1)%(N*c),idx+i))
            k.face(tuple(face[::-1] if j else face),m)

def spoke(k,r,hub,z,h,a,w,m,e='edge',bend=.0):
    # Graceful concave cutouts, heads swollen around the boss.
    contour=path((hub*.75,-w*.97),((hub+.4,-w*.34),(r-.94,-w*.3+bend),(r,-w*.97+bend)),
                 (r,w*.97+bend),((r-.86,w*.26+bend),(hub+.3,w*.27),(hub*.75,w*.97)),n=16)
    k.mill([shift(O,x,y,a) for x,y in contour],z,h,m,min(.045,w*.22),e)

def driver(k,p,r,z,shade='blue',a=None,chew=False,mount=True):
    if a is None:a=rng.uniform(-pi,pi)
    rnd=random.Random(int((p[0]+27)*57272+(p[1]+38)*1976+r*4733+z*3764))
    # Aging in the tempering tray. Spare screws have different slot widths,
    # polishing, lip wear and a different state of oxidation.
    shades={(-21.61,4.86):'plum', (-14.63,18.55):'straw',(5.34,22.64):'storm',
            (14.24,18.59):'indigo',(23.49,4.29):'plum',(23.472,-3.204):'storm',
            (22.73,-10.08):'straw',(14.886,-18.417):'steel',(-8.321,-22.629):'storm',
            (-22.42,-10.408):'plum',(-14.606,-1.788):'steel',(-18.33,8.96):'storm'}
    shade=shades.get(p,shade)
    if mount and k.drill(p,r*1.302,z,.31*r+.086):
        k.turn(p,[(1.259*r,z-.116,'honey'),(1.148*r,z-.207*r,'gun'),(1.07*r,z-.32*r,'slot'),(.855*r,z-.311*r)],'slot',72)
        z-=.292*r
    elif mount:
        k.turn(p,[(1.38*r,z+.002,'antique'),(1.31*r,z+.006,'edge'),(1.23*r,z+.08,'honey'),(1.10*r,z+.08,'gun'),(1.003*r,z+.005),(.87*r,z+.005)],'slot',64)
    k.disc(p,r*.987,z-.04,r*.17+.04,shade,.035,56)
    k.disc(p,r*.958,z+.157*r,.019,'slot',0,48)
    width=rnd.uniform(.092,.139)
    bias=rnd.uniform(-.013,.013)
    bevel='azure' if shade in ('blue','peacock','indigo') else ('brightcut' if shade=='straw' else 'silver' if shade=='steel' else 'gun')
    fine='nickel' if shade in ('indigo','steel','storm','peacock') else 'steel'
    # Two halves separated down to the floor of the milling cut.
    for j in range(2):
        b=a+j*pi
        w=width+bias*(-1)**j
        pts=arc(p,r,b+math.asin(w),b+pi-math.asin(w),56 if r>.7 else 27)
        # Indents driven into the cheeks of an old screw by an ill-fitting blade.
        marks=[]
        if chew or (r>.78 and rnd.random()<.55):
            for x in [rnd.uniform(-.743,-.528),rnd.uniform(-.29,.232),rnd.uniform(.414,.727)]:
                d=rnd.uniform(.034,.126) if chew else rnd.uniform(.013,.051)
                e=rnd.uniform(.044,.095)
                marks.append((x,d))
                pts.extend(shift(p,r*(x+u*e),r*(w+v*d),b)
                           for u,v in [(-1,0),(-.46,.36),(.12,1),(.41,.91),(1,0)])
        # Two-stage radius on the top and the sides of the slot.
        start=len(k.v)
        N=len(pts)
        t=z+.415*r
        lip=rnd.uniform(.047,.087)*r
        k.v.extend((*q,z+.136*r) for q in pts)
        k.face(tuple(range(start+N-1,start-1,-1)),shade)
        for P,H,mat in [(pts,t-lip,shade),(inside(pts,lip*.69),t-lip*.207,bevel),(inside(pts,lip),t,shade)]:
            v=len(k.v)
            k.v.extend((*q,H) for q in P)
            k.strip(v-N,v,N,mat)
        k.face(tuple(range(v,v+N)),shade)
        for x,d in marks:
            def point(u,v):return shift(p,(x+u)*r,(w+d+v)*r,b)
            k.cut([point(-.052,.019),point(-.004,.078),point(.048,.027)],t,.038*r,'gun',fine,.071)
            k.mill([point(-.046,.071),point(.037,.065),point(.028,.113),point(-.031,.121)],t-.015,.016+d*r*.41,bevel,.013,'silver')
            if d>.063:
                for l in range(2):
                    dx=rnd.uniform(-.19,.12)
                    k.cut([point(dx*u+.015*l,.03+.18*u) for u in (0,.31,.52,1)],t,.023,'gun',fine,.07)
        if r>.69:
            rm=rnd.uniform(.777,.837)
            k.cut(arc(p,rm*r,b+.3,b+2.857,39),t,.029,'gun',bevel)
            # Broken spindle marks, offset from the reworked centre.
            cc=shift(p,rnd.uniform(-.035,.035),rnd.uniform(-.05,.04),b)
            for l in range(rnd.randrange(4,13)):
                R=rnd.uniform(.46,.872)*r
                aa=rnd.uniform(.71,1.96)
                end=rnd.uniform(aa+.11,2.47)
                k.cut(arc(cc,R,b+aa,b+end,21),t,rnd.uniform(.009,.021),'gun',fine if l%3==1 else bevel,.027)
            for l in range(rnd.randrange(4,11) if chew else rnd.randrange(1,4)):
                x=rnd.uniform(-.58,.53)
                y=rnd.uniform(.22,.49)
                dx=rnd.uniform(-.19,.29)
                dy=rnd.uniform(.054,.218)
                k.cut([shift(p,r*(x+dx*t),r*(y+dy*t+.018*t*t),b) for t in (0,.152,.438,.677,.911,1)],
                      z+.415*r,rnd.uniform(.011,.025),'slot',fine,.09)

def jewel(k,p,r,z,cap=False,wet=False):
    """Pressed-in hole jewel. A low table over a polished oil sink, a steel
    pivot reaching the oil and the burnished edge of a separate gold setting."""
    rot=rng.uniform(-pi,pi)
    if wet:a=rng.uniform(-pi,pi)
    premium=z>9
    def profile(P,m,n=76):
        k.turn(p,[(x*r,z+y*r,c) for x,y,c in P],m,n if premium else 40)
    # A chaton is fitted to its plate. A smaller replacement stone takes
    # another brass bush inside the same seat.
    size=1. if cap else (.74 if p in (THIRD,(5.52,15.67)) else .89 if p in (O,FOURTH) else .96)
    body='rose' if p in (THIRD,ESC) else ('oxblood' if p in (FOURTH,O) and not cap else 'crystal')
    if p==THIRD:body='cassis'
    elif p==ESC:body='crystal'
    elif p==(5.52,15.67):body='pigeon'
    lip='silver' if p==THIRD else ('honey' if p==ESC else 'edge')
    profile([(1.78,-.106,'copper'),(1.74,.034,'edge'),(1.61,.115,'honey'),
              (1.542,.12,'antique'),(1.51,.074,'brass'),(1.396,.039,'edge'),
              (1.34,.108,'honey'),(1.29,.124,lip),(1.203,.119,'antique'),
              (1.174,.102,'gun'),(1.16,.06,'brass'),(1.124*size,.062,'wine'),
              (1.055*size,.016,'wine')],'brass',92)
    if size<1.:
        profile([(1.183,.089,'edge'),(1.145,.133,'copper'),(1.089,.15,'honey'),
                 (1.086*size,.151,lip),(1.013*size,.116,'antique'),(.997*size,.043,'wine')],'brass')
        if size<.8:
            k.grooves(p,r*.908,z+.151*r,2,.075*r,'copper',80)
    r*=size
    # Red return in the recess under a polished, transparent corundum table.
    ret='wine' if p in [FOURTH,(5.52,15.67)] else 'garnet' if p==ESC else 'ruby'
    profile([(1.17,-.019,'wine'),(1.04,.025,'ruby'),(.881,.02,'garnet'),(.837,.032,'ruby'),
             (.73,.014,'wine'),(.56,.012,ret),(.409,.029,'garnet'),(.35,.041,'wine'),
             (.25,.019,'slot'),(.006,.021,'wine')],'wine',56)
    for j in range(3):
        h=rot+2.091*j
        k.turn(p,[(.965*r,z+.028*r,'garnet'),(.87*r,z+.04*r,'ruby'),(.775*r,z+.028*r)],'ruby',21,(h,h+1.19))
    if cap:
        profile([(1.15,.022,body),(1.12,.141,body),(1.018,.198,body),(.88,.243,body),
                 (.707,.292,body),(.51,.326,body),(.306,.35,body),(.003,.369,body),
                 (.003,.063,body),(1.15,.022,body)],body,88)
        k.disc(p,.197*r,z+.018*r,.041*r,'gun',.014,28,'silver')
    else:
        # The hole, oil cup and table have deliberately different slopes.
        profile([(1.06,.027,body),(1.034,.162,body),(.955,.207,body),(.887,.218,body),
                 (.65,.213,body),(.599,.208,body),(.54,.182,body),(.442,.106,body),
                 (.353,.078,body),(.219,.065,body),(.208,.025,body),(1.06,.027,body)],body,90)
        R=.164+.035*cos(rot*2)
        profile([(.252,.031,'slot'),(.203,.102,'gun'),(R,.163,'silver'),(R*.823,.196,'gun'),
                 (.017,.199,'gun')],'gun',36)
        k.disc(p,R*.64*r,z+.193*r,.015*r,'silver',.006,32)
        if wet:
            k.turn(p,[(.522*r,z+.164*r),(.397*r,z+.129*r),(.261*r,z+.126*r),
                      (.181*r,z+.165*r),(.181*r,z+.04*r),(.522*r,z+.164*r)],'essence',55)
            k.turn(p,[(.452*r,z+.147*r),(.396*r,z+.138*r),(.345*r,z+.132*r)],'amber',28,(a,a+.98))
    if wet:
        k.turn(p,[(1.536*r/size,z+.091*r/size),(1.433*r/size,z+.086*r/size),
                  (1.34*r/size,z+.117*r/size)],'oil',40,(a,a+2.42))
    if premium and not cap:
        # The pierced upper table catches a sliver of reflection in its edge.
        t=rot+1.22
        k.turn(p,[(.946*r,z+.211*r,'wine'),(.915*r,z+.222*r,'garnet'),(.879*r,z+.219*r)],'wine',31,(t,t+1.613))
        k.turn(p,[(.605*r,z+.211*r,'wine'),(.578*r,z+.214*r,'ruby'),(.561*r,z+.195*r)],'garnet',25,(t+2.73,t+4.546))
    if premium and p in (THIRD,(5.52,15.67),ESC):
        # Tiny punch marks remain from swaging the lip back over the stone.
        for i in range(3 if p!=ESC else 4):
            t=rot+i*tau/(3 if p!=ESC else 4)
            q=offset(p,1.077*r,t)
            k.cut(arc(p,1.069*r,t-.099,t+.099,9),z+.151*r/size,.052,'well',lip,.13)
            k.cut(arc(p,1.094*r,t-.057,t+.067,8),z+.153*r/size,.034,'copper',lip,.17)

def index(o,step,lever=False):
    for n in range(-2,23):
        t=base.BEAT_ZERO+base.BEAT_FRAMES*n
        for d,v in [(-.75,0),(-.38,-.067),(0,.59),(.34,1.107),(.74,.977),(1.2,1)]:
            value=(-1)**n*(v*2-1) if lever else n+v
            o.rotation_euler.z=value*step
            o.keyframe_insert('rotation_euler',index=2,frame=t+d)
    for fc in o.animation_data.action.fcurves:
        for kp in fc.keyframe_points:kp.interpolation='LINEAR'

def plate():
    k=Part('Platine')
    k.disc(O,27.65,4.94,.72,'well',.18,192,'edge')
    k.ring(O,25.12,27.54,5.59,2.95,'brass',.11,225,'edge')
    k.ring(O,25.34,27.34,8.49,.38,'frost',.068,256,'edge')
    k.grooves(O,26.88,8.87,3,.127,'antique',216)
    for p in [THIRD,FOURTH,ESC,B,FORK,O,BARREL]:
        k.disc(p,2.14,5.65,.2,'antique')
        k.ring(p,1.11,1.86,5.78,.22,'honey',.051,48,'edge')
        jewel(k,p,.68,5.86,wet=True)
    k.finish()

# Rounding at the roots leaves clearance for the tips of mating wheels.
def bearing(k,z,t,r=.48):
    k.disc(O,r,5.85,t-5.8,'gun',.05,38,'silver')
    k.disc(O,r*1.74,z-.24,.84,'copper',.064,44,'edge')
    k.disc(O,r*1.33,z+.59,.14,'silver',.035,40)
def wheel(name,p,r,n,z,pr,pn,pz,delta,step,top,arms=5,m='brass',rib=.65,phase=.0):
    k=Part(name,p)
    a=atan2(delta[1]-p[1],delta[0]-p[0])
    inner=r-2.8*r/n-rib
    toothring(k,O,r,z,.435,n,m,'edge',phase,'train',inner)
    for i in range(arms):
        spoke(k,inner+.2,1.14,z,.397,tau*i/arms+.3,.74,m,bend=.16)
    k.disc(O,1.33,z-.036,.532,m,.06,64,'edge')
    bearing(k,z,top)
    toothring(k,O,pr,pz,.725,pn,'nickel','silver',a+pi/pn)
    k.grooves(O,inner+.109,z+.435,2,.118,'antique',n*2)
    k.disc(offset(O,inner+.32,.3),.13,z+.432,.022,'antique',.009,24)
    burnish_wheel(k,inner,r,z,n,arms,m)
    o=k.finish()
    if step:index(o,step)
def train():
    # Stack from dial side upwards. Fourth makes one turn/minute, escape
    # advances half a tooth each impulse (4 impulses/sec, 15 teeth).
    step=-pi/TEETH
    Fstep=-step*ESC_P/FOURTH_N
    Tstep=-Fstep*FOURTH_P/THIRD_N
    Cstep=-Tstep*THIRD_P/CENTRE_N
    d=math.dist(O,BARREL)
    k=Part('Barillet',BARREL)
    k.disc(O,10.46,5.72,1.09,'antique',.18,128,'edge')
    toothring(k,O,d*76/88,6.16,.48,76,'brass',a=atan2(-BARREL[1],-BARREL[0]))
    k.disc(O,10.22,6.70,.23,'brass',.056,142,'edge')
    k.ring(O,9.19,10.15,6.84,.09,'honey',.04,126,'edge')
    k.grooves(O,8.35,6.93,5,.14,n=114)
    k.disc(O,1.31,6.85,4.65,'nickel')
    index(k.finish(),Cstep*(-12/76))
    d1,d2,d3=math.dist(O,THIRD),math.dist(THIRD,FOURTH),math.dist(FOURTH,ESC)
    m1,m2,m3=d1/(CENTRE_N+THIRD_P),d2/(THIRD_N+FOURTH_P),d3/(FOURTH_N+ESC_P)
    wheel('Grande_moyenne',O,m1*CENTRE_N,CENTRE_N,6.98,d*12/88,12,6.04,BARREL,Cstep,10.6,5,'honey',.86,atan2(THIRD[1],THIRD[0]))
    wheel('Petite_moyenne',THIRD,m2*THIRD_N,THIRD_N,8.02,m1*THIRD_P,THIRD_P,6.84,O,Tstep,10.65,6,'brass',.82,atan2(-8.5,4.8))
    wheel('Secondes',FOURTH,m3*FOURTH_N,FOURTH_N,9.08,m2*FOURTH_P,FOURTH_P,7.87,THIRD,Fstep,10.85,5,'honey',.76,atan2(-6.1,-6.5))
    k=Part('Echappement',ESC)
    toothring(k,O,5.73,10.11,.42,TEETH,'nickel','silver',.17125,'escape',4.31)
    for i in range(5):
        spoke(k,4.46,.85,10.13,.349,tau*i/5+.3,.45,'nickel','silver',.36)
    k.disc(O,1.08,10.07,.52,'nickel',.07,48,'silver')
    bearing(k,10.11,11.21,.377)
    toothring(k,O,m3*ESC_P,8.95,.719,ESC_P,'gun','silver',atan2(6.1,6.5)+pi/8)
    k.disc(offset(O,4.7,.38),.169,10.53,.028,'copper',.012,28)
    escape_finish(k)
    index(k.finish(),step)
    # Pivot ends and their eccentric lapping marks are inside the oil sinks.
    for p,z,r,rate in [(ESC,11.95,.887,step),(FOURTH,11.555,1.048,Fstep),(THIRD,11.285,.913,Tstep)]:
        k=Part('Pivot_poli',p)
        h=z-.064*r+.203*r*{ESC:.96,FOURTH:.89,THIRD:.74}[p]
        w=r*(.083 if p==THIRD else .126)
        k.disc(O,w,h-.035,.052,'steel',.011,28,'silver')
        k.cut(arc(O,w*.61,.1,2.526,16),h+.017,.024,'gun','silver')
        k.disc(offset(O,.032,-1.67),.033,h+.017,.012,'silver',.005,16)
        index(k.finish(),rate)
    # Setting work. Sliding clutch disengaged, wheels motionless with stem in.
    s,t=(5.52,15.67),(15.65,12.48)
    d4=math.dist(s,t)
    wheel('Renvoi',s,d4*42/80,42,8.90,1.33,10,7.96,WIND,0,10.48,4,'copper',.6,atan2(-3.19,10.13))
    wheel('Minuterie',t,d4*38/80,38,8.90,1.021,9,7.96,s,0,11.14,5,'honey',.52,atan2(3.19,-10.13)+pi/38)
    winding()
def winding():
    d=math.dist(WIND,BARREL)
    bearingangle=atan2(WIND[1]-BARREL[1],WIND[0]-BARREL[0])
    for p,n,r,a in [(BARREL,54,d*54/86,bearingangle),(WIND,32,d*32/86,bearingangle+pi+pi/32)]:
        k=Part('Rochet' if n==54 else 'Roue_couronne',p)
        k.disc(O,r-.46,10.856,.39,'gun',.065,100,'silver')
        toothring(k,O,r,11.17,.73,n,'damas','silver',a)
        k.ring(O,r-1.28,r-.59,11.878,.106,'silver',.037,128,'gun')
        k.grooves(O,r-1.178,11.984,4,.117,'gun',130)
        k.ring(O,1.46,2.27,11.85,.174,'gun',.04,84,'silver')
        driver(k,O,1.391,11.94,'blue' if n==54 else 'indigo',chew=True)
        k.finish()

def escapement():
    # Double roller with an upright impulse stone, between the horns.
    p=Part('Plateau',B)
    p.disc(O,1.955,10.87,.44,'gun',.065,68,'silver')
    p.disc(O,1.43,11.25,.315,'honey',.08,52,'edge')
    p.disc(offset(O,1.74,-.24),.239,10.13,.88,'ruby',.067,28,'garnet')
    rotate_balance(p.finish())
    k=Part('Ancre',FORK)
    A=atan2(ESC[1]-FORK[1],ESC[0]-FORK[0])
    def local(x,y):return shift(O,x,y,A)
    contour=path((-6.42,-.84),((-5.73,-.78),(-5.18,-.59),(-4.73,-.4)),((-3.39,-.15),(-1.24,-.28),(-.69,-.685)),
                 ((.07,-1.33),(.76,-.89),(.94,-.51)),(1.18,-.47),
                 ((2.14,-.47),(2.38,-4.3),(4.35,-4.19)),(4.42,-3.32),
                 ((3.37,-3.18),(3.01,-1.05),(2.29,.03)),
                 ((2.92,1.22),(3.29,3.34),(4.57,3.32)),(4.53,4.26),
                 ((2.31,4.33),(2.31,.25),(.995,.53)),((.09,1.3),(-.48,.958),(-.725,.64)),
                 ((-2,.21),(-4.83,.19),(-6.46,.9)),(-6.18,.436),(-5.46,.287),(-5.46,-.302),(-6.23,-.51),n=8)
    k.mill([local(x,y) for x,y in contour],10.14,.528,'peacock',.075,'silver')
    # Individual inclinations, lock faces set to within 10 microns of
    # the tooth perimeter at the two opposing banking positions.
    for sign,x,y,phi in [(1,4.703,4.100,.461),(-1,4.801,-4.052,.5114)]:
        c=local(x,y)
        k.bar(c,1.568,.76,10.03,.715,A+phi,'wine',.085,'garnet')
        k.bar(c,1.401,.617,10.717,.107,A+phi,'ruby',.046,'wine')
        k.bar(c,1.35,.536,10.778,.077,A+phi,'crystal',.034,'crystal')
        pallet_finish(k,c,A+phi)
        k.disc(local(3.922,3.82*sign),.146,10.667,.09,'honey',.016,24)
    k.disc(O,.34,7.649,3.801,'silver')
    k.disc(O,.69,10.62,.157,'copper')
    index(k.finish(),radians(4.15),True)

def rotate_balance(ob):
    for i in range(-4,base.FRAMES*2+6):
        t=i*.5
        ob.rotation_euler.z=BAL_AMP*sin((t-base.BEAT_ZERO)*pi/base.BEAT_FRAMES)
        ob.keyframe_insert('rotation_euler',index=2,frame=t)

def balance():
    k=Part('Balancier_compense',B)
    k.disc(O,.486,6.01,8.74,'gun',.067,56,'silver')
    k.disc(O,1.36,12.05,1.55,'honey',.12,66,'edge')
    k.disc(O,1.026,13.59,.66,'copper',.114,52,'edge')
    k.ring(O,.38,.82,14.22,.178,'gun',.043,45,'silver')
    for side in (0,pi):
        a=side+.41
        # Split brass lamina riveted to the inner steel rim.
        arc_end=(a-.115,a+pi-.167)
        k.ring(O,10.09,10.52,BZ-.886,1.656,'nickel',.068,120,'silver',arc_end)
        k.ring(O,10.508,11.11,BZ-.89,1.618,'copper',.057,132,'edge',arc_end)
        k.ring(O,10.553,11.05,BZ+.672,.114,'honey',.037,122,'edge',arc_end)
        k.ring(O,10.667,10.71,BZ+.784,.013,'antique',0,125,angles=arc_end)
        # Hairlines and witness marks on the bimetallic strip.
        for ai in (a+.064,a+.813,a+1.893,a+2.667):
            k.cut(arc(O,10.365,ai,ai+.19,12),BZ+.77,.061,'gun','silver',.131)
        for n in range(36):
            ai=a+.0815*n
            k.line(offset(O,10.779,ai),offset(O,10.971,ai+.011),BZ+.786,.044,'antique','edge')
        # Counterpoised arms taper to let the scale and the spiral read.
        arm=path((.51,-1.11),((1.64,-.41),(9.58,-.27),(10.197,-1.115)),(10.197,.889),((9.12,.32),(1.57,.48),(.51,1.11)))
        k.mill([shift(O,x,y,a) for x,y in arm],BZ-.24,.622,'honey',.099,'edge')
        for s in (-1,1):
            k.cut([shift(O,1.5+6.8*i/16,s*(.265-.121*sin(pi*i/16)),a) for i in range(17)],BZ+.382,.087,'antique')
        for i,an in enumerate(TIMING_ANGLES):
            theta=a+radians(an)
            length=.32+(.18 if i in (0,4) else .051)
            r=TIMING_RADII[i]
            m='silver' if i==4 else ('copper' if side and i==6 else 'honey')
            axis=theta,BZ-.053
            k.disc(O,r*.64,10.742,.96,'gun',.063,22,axis=axis)
            k.ring(O,r*.42,r*.91,11.045,.19,'nickel',.026,32,'silver',axis=axis)
            k.disc(O,r,11.21,length,m,.064,32,'edge',axis=axis)
            k.disc(O,r*.97,11.20+length,.07,'well',.015,32,axis=axis)
            v=len(k.v)
            for s in (0,pi):
                k.mill(arc(O,r,s+.147,s+pi-.147,16),11.24+length,.2,m,.05,'edge')
            twist=sin(theta*13.472)*1.62
            for j in range(v,len(k.v)):
                x,y,z=k.v[j]
                u,w=shift(O,x,y,twist)
                k.v[j]=(*shift(O,z,u,theta),axis[1]+w)
        for i in range(5):
            theta=a+.31+.53*i
            k.disc(offset(O,10.832,theta),.123,BZ+.78,.045,'gun',.016,16,'silver')
    # Asymmetrical poising mark and small weights for tracking the beat.
    k.disc(offset(O,9.4,.41),.342,BZ+.373,.125,'blue',.049,38,'azure')
    k.disc(offset(O,9.38,pi+.41),.27,BZ+.373,.123,'silver',.031,32)
    poising(k)
    poise_detail(k)
    rotate_balance(k.finish())
    hairspring()

ANCHOR=2.18
def spiral_points(twist):
    # Hold both end radii. The local angular change diminishes out to the fixed
    # stud. Solve for the small radial correction which keeps ribbon length
    # constant as the free terminal curve bends.
    import numpy as np
    t=np.linspace(0.,1.,COIL_SAMPLES+1)
    z=BZ+.94
    dtheta=tau*TURNS-twist
    angles=ANCHOR+dtheta*(t-1)
    rest=SPRING_R0+(SPRING_R1-SPRING_R0)*t
    ease=np.minimum(1.,np.minimum((1-t)*9,t*18))
    r=rest+rest*twist/dtheta*ease*ease*(3-2*ease)
    normals=np.column_stack((np.cos(angles),np.sin(angles)))
    def length(v):
        return np.linalg.norm(np.diff(v,axis=0),axis=1).sum()
    restlen=length(rest[:,None]*np.column_stack((np.cos(t*tau*TURNS),np.sin(t*tau*TURNS))))
    for _ in range(3):
        delta=restlen-length(r[:,None]*normals)
        r+=np.sin(t*pi)*delta*pi/(2*dtheta)
    profile=np.array([[-.058,-.18],[.058,-.18],[.058,.162],[.04,.188],[-.04,.188],[-.058,.162]])
    pts=np.empty((len(t),6,3))
    pts[:,:,:2]=normals[:,None,:]*(r[:,None,None]+profile[None,:,0:1])
    pts[:,:,2]=z+profile[:,1]
    return pts.reshape(-1,3).tolist()

def hairspring():
    k=Part('Spiral_bleui',B)
    k.v=spiral_points(0.)
    for i in range(COIL_SAMPLES):
        j=i*6
        for s,m in enumerate(('gun','spring','polish','blue','azure','spring')):
            t=(s+1)%6
            k.face((j+s,j+s+6,j+t+6,j+t),m,s in (1,5))
    k.face(tuple(range(5,-1,-1)),'blue')
    k.face(tuple(range(COIL_SAMPLES*6,COIL_SAMPLES*6+6)),'blue')
    ob=k.finish()
    ob.shape_key_add(name='HEART_Neutral')
    ob.data.shape_keys.name='HEART_Respiration'
    # Align the shape grid exactly with all integer-frame twists. Intermediate
    # poses prevent the spring from collapsing between exposures during blur.
    import numpy as np
    grid=np.arange(-COIL_POSES,COIL_POSES+1)
    poses=grid/COIL_POSES
    for i in range(2*base.BEAT_FRAMES):
        phase=sin(i*pi/base.BEAT_FRAMES)
        poses[COIL_POSES+round(COIL_POSES*phase)]=phase
    states={}
    for i in range(-COIL_POSES,COIL_POSES+1):
        if i==0:continue
        s=ob.shape_key_add(name=PREFIX+'Etat_%+d'%i,from_mix=False)
        pts=spiral_points(BAL_AMP*poses[i+COIL_POSES])
        s.data.foreach_set('co',(np.asarray(pts,dtype=np.float32)*.001).ravel())
        states[i]=s
    for i in range(-6,base.FRAMES*4+8):
        t=.25*i
        x=np.interp(sin(pi*(t-base.BEAT_ZERO)/base.BEAT_FRAMES),poses,grid)
        for j,s in states.items():
            if abs(j-x)<2.1+COIL_POSES*pi/(4*base.BEAT_FRAMES):
                s.value=max(0,1-abs(j-x))
                s.keyframe_insert('value',frame=t)
    for fc in ob.data.shape_keys.animation_data.action.fcurves:
        for key in fc.keyframe_points:key.interpolation='LINEAR'

# --- Load-bearing structure -------------------------------------------------
def scallop(a,b,r=26.42):
    return arc(O,r,radians(a),radians(b),max(12,round(abs(b-a)*1.92)))
def bridge(k,P,z,h=1.285,m='frost',edge='edge',border=True):
    if sum(P[i-1][0]*v[1]-P[i-1][1]*v[0] for i,v in enumerate(P))<0:P=P[::-1]
    # Polished anglage in three cuts, separated from the frosted top face.
    n=len(P)
    start=len(k.v)
    k.v.extend((*q,z-h) for q in P)
    k.face(tuple(range(start+n-1,start-1,-1)),m)
    for inset,H,mat in ((0,z-.212,m),(.012,z-.172,edge),(.152,z-.018,edge),(.176,z,'brightcut' if edge=='edge' else 'silver')):
        v=len(k.v)
        k.v.extend((*q,H) for q in (inside(P,inset) if inset else P))
        k.strip(v-n,v,n,mat)
    k.face(tuple(range(v,v+n)),m)
    k.top(z)
    EDGES.append(P)
    wear_bridge(k,P,z)
    if border:
        for d,w in [(.326,.051),(.428,.104)]:
            line=inside(P,d)
            k.cut(line+line[:1],z,w,'antique',edge,1)
def foot(k,p,h,r=1.826):
    k.disc(p,r,5.53,h-5.53,'antique',.14,56,'edge')
    k.ring(p,r*.86,r*1.14,h-.61,.413,'copper',.066,48,'edge')
    k.ring(p,r*.85,r*1.125,5.87,.322,'brass',.072,44,'edge')
def pin(k,p,z,r=.374):
    k.disc(p,r*1.13,z-.02,.046,'antique',.021,32)
    k.disc(p,r,z+.011,.126,'silver',.046,30,'nickel')
    k.ring(p,r*.22,r*.573,z+.132,.021,'gun',.007,22)
def seat(k,p,r,z,cap=False,wet=True):
    if k.drill(p,r*1.963,z,.34*r):
        k.turn(p,[(1.91*r,z-.105,'gun'),(1.808*r,z-.193*r,'copper'),(1.64*r,z-.24*r)],'antique',64)
        k.disc(p,r*1.808,z-.341*r,.302*r,'brass',.039,66,'edge')
        jewel(k,p,r,z-.064*r,cap,wet)
    else:
        k.disc(p,r*1.843,z-.068,.149,'honey',.034,66,'edge')
        jewel(k,p,r,z+.084,cap,wet)

def bridges():
    k=Part('Pont_du_barillet')
    # Hood of barrel with a cusp at the centre arbor, relieved for the crown wheel.
    p=scallop(88,178)
    p+=path(p[-1],((-25.54,-1.07),(-21.37,.42),(-17.44,-.32)),
             ((-12.19,-1.32),(-9.82,2.04),(-6.83,1.606)),
             ((-2.58,1.08),(-.1,3.52),(.59,6.9)),
             ((1.69,12.36),(-2.37,15.3),(.15,20.5)),((1.44,22.48),(2.38,24.91),p[0]))[1:-1]
    bridge(k,p,Z-.18,1.48,'ormolu')
    for q,r in [((-21.61,4.86),1.22),((-14.63,18.55),1.033),((-1.135,20.14),.499)]:
        if q[0]!=-1.135:foot(k,q,9.48)
        driver(k,q,r,10.82,chew=q[0]==-21.61)
    pin(k,(-23.83,2.52),10.82)
    pin(k,(-17.47,17.28),10.82)
    pin(k,(-10.78,22.85),10.82)
    k.disc(WIND,2.75,8.08,3.13,'nickel')
    k.finish()
    click()
    k=Part('Pont_de_centre')
    p=scallop(44,86)
    p+=path(p[-1],((3.38,23.07),(2.35,19.74),(1.95,17.45)),
             ((1.1,13.93),(4.67,8.37),(-.914,2.12)),
             ((-3.93,-.53),(-.41,-3.56),(1.66,-1.54)),
             ((3.75,.528),(2.55,6.11),(6.94,10.54)),
             ((9.4,13.04),(12.38,16.02),(15.21,14.42)),
             ((17.71,12.55),(20.72,15.86),p[0]))[1:-1]
    bridge(k,p,10.938,1.234)
    for q in [(5.34,22.64),(14.24,18.59)]:
        foot(k,q,9.91,1.24)
        driver(k,q,1.015,10.938,'blue' if q[0]<6 else 'peacock')
    seat(k,O,.883,10.938)
    seat(k,(5.52,15.67),.98,10.938)
    seat(k,(17.053,16.048),.697,10.938)
    pin(k,(3.35,20.94),10.938,.285)
    k.finish()
    k=Part('Pont_de_minuterie')
    p=scallop(9.85,32.38)
    p+=path(p[-1],((18.52,14.66),(17.99,14.06),(16.54,14.163)),
             ((12.58,14.454),(13.17,10.21),(15.75,10.44)),
             ((20.52,10.26),(20.99,8.74),(20.45,6.97)),
             ((18.65,2.24),(13.29,5.29),(10.94,5.757)),
             ((7.49,6.652),(6.96,1.5),(10.28,1.684)),
             ((14.18,2.015),(17.82,.5),(21.47,1.631)),
             ((23.41,2.4),(25.25,2.19),p[0]))[1:-1]
    bridge(k,p,11.285,1.144,'maillechort','silver')
    for q in [(22.28,8.31),(23.49,4.29)]:
        foot(k,q,10.27,1.21)
        driver(k,q,.897,11.285)
    seat(k,THIRD,.913,11.285)
    bearing_burnish(k,THIRD,11.285,.928,"nickel")
    seat(k,(15.65,12.48),.827,11.285)
    pin(k,(21.087,11.25),11.285,.284)
    k.finish()
    k=Part('Pont_des_secondes')
    p=scallop(-34,2.5)
    p+=path(p[-1],((24.47,1.88),(22.71,-.3),(19.86,-1.77)),
             ((15.77,-3.97),(14.94,-.59),(12.99,-3.17)),
             ((11.46,-5.43),(13.7,-7.32),(15.53,-6.966)),
             ((19.47,-6.26),(22.32,-8.65),(20.46,-12.71)),
             ((20.01,-13.79),(20.55,-15.1),p[0]))[1:-1]
    bridge(k,p,11.555,1.20,'lemon')
    foot(k,(24.09,-2.62),10.5,1.26)
    foot(k,(21.899,-10.591),10.5,.93)
    driver(k,(23.472,-3.204),1.17,11.555,chew=True)
    driver(k,(22.73,-10.08),.744,11.555,'indigo')
    seat(k,FOURTH,1.048,11.555)
    cap_clips(k,FOURTH,11.555)
    pin(k,(23.16,-7.263),11.555)
    k.finish()
    k=Part('Pont_dechappement')
    p=scallop(-100,-43)
    p+=path(p[-1],((18.02,-14.85),(17.2,-14.45),(15.12,-16.04)),
             ((11.83,-18.39),(10.38,-14.42),(10.604,-11.227)),
             ((11.013,-7.25),(5.61,-7.72),(6.233,-11.367)),
             ((7.17,-16.65),(8.13,-19.09),(1.285,-19.622)),
             ((-2.706,-19.967),(-6.01,-22.32),p[0]))[1:-1]
    bridge(k,p,11.95,1.057,'rose_gold')
    foot(k,(14.878,-18.35),11.16)
    foot(k,(3.0,-22.46),11.16)
    driver(k,(14.886,-18.417),1.112,11.95,'peacock')
    driver(k,(1.491,-22.986),1.026,11.95)
    seat(k,ESC,.887,11.95)
    bearing_burnish(k,ESC,11.95,.957,'blue')
    pin(k,(4.027,-20.659),11.95)
    pin(k,(17.51,-17.24),11.95,.301)
    k.finish()
    k=Part('Coq_ancre')
    p=path((-5.21,-20.091),((-2.16,-16.6),(-.51,-13.93),(-2.31,-9.13)),
           ((-3.14,-6.66),(.297,-6.01),(.39,-8.11)),
           ((.63,-15.54),(.06,-15.57),(-1.48,-18.432)),
           ((-2.49,-20.05),(-3.91,-20.9),(-5.21,-20.091)))[:-1]
    bridge(k,p,11.564,.68,'nickel','silver',False)
    foot(k,(-2.617,-18.594),10.98,1.12)
    seat(k,FORK,.636,11.564)
    driver(k,(-2.834,-18.316),.688,11.564,'blue')
    for x,y in [(-4.86,-8.441),(-4.396,-6.728)]:
        k.disc((x,y),.315,8.1,3.02,'honey',.064,32,'edge')
        pin(k,(x,y),11.12,.18)
    k.finish()
    k=Part('Pont_inferieur_dancre')
    k.mill(path((-5.31,-6.331),((-4.91,-5.093),(-2.88,-6.542),(-.66,-7.19)),
                ((.05,-7.454),(.72,-9.426),(-1.17,-9.611)),
                ((-4.32,-9.46),(-4.09,-14.56),(-5.764,-15.66)),(-7.606,-15.351),
                ((-5.665,-11.235),(-6.6,-8.95),(-5.31,-6.331)))[:-1],7.592,.644,'brass',.079,'edge')
    k.disc((-6.481,-14.391),1.021,5.644,2.075,'gun')
    driver(k,(-6.502,-14.31),.614,8.236)
    jewel(k,FORK,.58,8.236)
    k.finish()
    rim_bridge()
def rim_bridge():
    k=Part('Sautoir')
    p=scallop(-176,-103)
    p+=path(p[-1],((-3.83,-25.41),(-5.58,-19.67),(-8.36,-19.49)),
             ((-19.13,-18.86),(-20.22,-10.38),(-20.865,-5.981)),
             ((-21.506,-1.97),(-24.61,-1.1),p[0]))[1:-1]
    bridge(k,p,Z+.25,2.55,'champagne')
    for q in [(-16.421,-17.342),(-8.321,-22.629),(-22.42,-10.408)]:
        foot(k,q,9.21,1.455)
        driver(k,q,.966,11.25)
    seat(k,(-19.72,-13.33),.831,11.25,True)
    pin(k,(-13.73,-18.588),11.25,.348)
    k.finish()
def click():
    k=Part('Cliquet')
    p=path((-19.95,9.42),((-19.04,12.471),(-18.88,14.36),(-15.93,14.269)),
           (-14.467,13.51),(-14.57,12.78),(-16,13.031),
           ((-17.674,13.02),(-17.051,10.939),(-16.719,9.939)),
           ((-15.821,6.42),(-20.782,6.883),(-19.95,9.42)))[:-1]
    k.mill(p,11.066,.722,'nickel',.099,'silver')
    k.disc((-18.33,8.96),1.405,10.801,.44,'gun')
    driver(k,(-18.33,8.96),.958,11.788,'blue')
    q=path((-22.11,8.23),((-22.91,10.95),(-22.85,14.46),(-18.82,13.02)),
           (-18.75,12.566),((-21.604,13.816),(-22.244,11.72),(-21.11,9.006)),
           ((-20.634,8.213),(-21.71,7.394),(-22.11,8.23)))[:-1]
    k.mill(q,10.828,.651,'blue',.069,'azure')
    driver(k,(-21.624,8.61),.574,11.479)
    k.finish()

# --- Balance support and index ------------------------------------------------
def cock():
    k=Part('Coq_ajoure',B)
    # The heel is stepped away from the swing clearance.
    pad=path((-12.68,-3.33),((-13.04,-1.73),(-13.31,2.22),(-12.18,4.18)),
             ((-13.56,7.12),(-16.3,7.91),(-17.335,5.72)),((-18.15,2.44),(-16.72,-1.66),(-15.42,-3.88)),
             ((-14.51,-4.95),(-13.16,-4.07),(-12.68,-3.33)))[:-1]
    k.mill(pad,11.04,3.42,'brass',.21,'edge')
    k.top(14.46)
    for s in (-1,1):
        # Duplex slender curved bars leave two long windows for the coil.
        P=path((-12.843,.33),((-9.62,.13),(-7.69,4.51),(-4.214,2.021)),
            ((-3.041,1.255),(-2.98,1.14),(-1.267,1.458)),(-1.51,.53),
            ((-3.55,.015),(-4.021,1.045),(-5.16,1.698)),
            ((-7.64,3.075),(-9.09,-.34),(-12.8,-.47)),n=20)
        k.mill([(x,y*s+.06) for x,y in P],14.406,.844,'honey',.1,'edge')
        pts=cubic((-10.45,1.07*s),(-8.37,1.77*s),(-7.04,3.662*s),(-4.794,1.945*s),25)
        k.cut(pts,15.25,.061,'antique','edge')
    k.disc(O,2.12,14.435,.846,'brass',.079,92,'edge')
    # Stud arm reaches the stationary end of the terminal curve.
    e=offset(O,8.2,ANCHOR)
    L=path((-11.53,2.2),((-10.06,5.74),(-7.313,8.031),(-4.18,7.841)),
           ((-2.31,7.31),(-3.091,5.025),(-4.81,5.732)),((-8.24,6.29),(-8.73,2.97),(-9.9,1.61)))
    k.mill(L,14.429,.767,'nickel',.084,'silver')
    for i in range(3):
        d=.124*i
        k.cut(cubic((-10.46,2.79+d),(-9.608,5.202+d),(-7.81,6.43+d),(-5.624,6.762+d)),15.196,.064 if i==0 else .028,'gun','nickel')
    k.disc(e,.627,13.67,1.661,'honey',.044,48,'edge')
    k.bar(e,1.767,.386,15.208,.237,ANCHOR,'copper',.039,'edge')
    driver(k,e,.536,15.445,'blue',1.209)
    # Pins sit about the outer ribbon, under the arm.
    for d in (-.186,.186):
        k.disc(offset(O,8.163+d,ANCHOR-.209),.087,13.696,1.156,'honey',.016,16)
    # Fan for the A / R graduations.
    k.ring(O,10.213,13.71,14.41,.95,'index_sector',.126,98,'edge',(pi-.492,pi+.339))
    for r in (10.528,10.684,12.846,13.266):
        k.cut(arc(O,r,pi-.445,pi+.308,58),15.36,.079,'antique','edge',.8)
    for i in range(-7,8):
        theta=pi-.083+i*.034
        le=1.18 if i%4==0 else (.948 if i%2==0 else .654)
        k.line(offset(O,10.779,theta),offset(O,10.779+le,theta),15.36,.10 if i%4 else .148,'ink')
    # Hand-cut A and R.
    for i in (0,1):
        ang=pi-.398+i*.635
        c=offset(O,12.071,ang)
        def g(x,y):return shift(c,x,y,ang-pi/2)
        if i:
            k.line(g(-.382,-.57),g(-.382,.57),15.36,.16)
            k.cut(path(g(-.382,.57),g(.174,.57),(g(.63,.57),g(.63,-.045),g(.08,-.034)),g(-.38,-.034)),15.36,.154,taper=.91)
            k.line(g(-.03,-.031),g(.44,-.62),15.36,.184)
        else:
            k.line(g(-.473,-.61),g(0,.65),15.36,.141)
            k.line(g(.012,.65),g(.47,-.62),15.36,.193)
            k.line(g(-.327,-.233),g(.262,-.233),15.36,.148)
    # Base fixings and pin.
    driver(k,(-15.04,2.87),1.124,14.46,'indigo',-.53,True)
    driver(k,(-14.606,-1.788),.824,14.46,'blue',1.46)
    pin(k,(-14.95,5.29),14.46,.285)
    k.finish()
    regulator()
def regulator():
    k=Part('Raquette',B)
    a=pi-.041
    k.ring(O,1.524,2.267,15.256,.483,'spring',.065,104,'silver')
    pointer=path((1.943,-.62),((2.811,-.144),(3.66,-.235),(4.93,-.378)),
               ((7.5,-.535),(9.2,-.224),(11.741,-.096)),(12.056,0),
               ((9.57,.243),(7.32,.527),(4.93,.378)),((3.668,.234),(2.996,.18),(1.943,.62)))
    k.mill([shift(O,x,y,a) for x,y in pointer],15.546,.28,'blue',.062,'azure')
    k.line(offset(O,2.641,a),offset(O,11.56,a),15.826,.087,'silver','azure')
    collet_en_lyre(k)
    jewel_spring(k)
    regulator_detail(k)
    # Curb with a stepped micro-adjusting screw bearing on the index blade.
    k.bar((-8.88,2.539),1.986,.84,15.123,.985,.153,'honey',.12,'edge')
    driver(k,(-9.42,2.385),.367,16.108,'blue',-.81,False,False)
    k.disc((-8.44,0),.218,.595,3.762,'silver',.058,28,axis=(pi/2,15.702))
    for i in range(12):
        k.disc((-8.44,0),.295,2.95+i*.111,.087,'gun',.029,26,'silver',axis=(pi/2,15.702))
    k.disc((-8.44,0),.456,4.247,.386,'blue',.064,34,'azure',axis=(pi/2,15.702))
    k.finish()

# --- Finishing on the lathe -------------------------------------------------
def turned_finish(key,col,rough,attr=False):
    metal(key,col,rough,.904,.839,1.2)
    tree=M[key].node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Anisotropic'].default_value=.87
    l=tree.links.new
    def add(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    if attr:
        a=add('Attribute',-1360,-470)
        a.attribute_name=PREFIX+'TurnCentre'
        source=a.outputs['Vector']
    else:
        a=add('VectorMath',-1230,-480)
        a.operation='SCALE'
        a.inputs['Scale'].default_value=1000
        l(add('TexCoord',-1430,-456).outputs['Object'],a.inputs[0])
        source=a.outputs[0]
    d=add('VectorMath',-981,-569)
    d.operation='CROSS_PRODUCT'
    l(source,d.inputs[0])
    d.inputs[1].default_value=(0,0,1)
    tr=add('VectorTransform',-773,-556)
    tr.vector_type='VECTOR'
    tr.convert_from='OBJECT'
    tr.convert_to='WORLD'
    l(d.outputs[0],tr.inputs[0])
    l(tr.outputs[0],bs.inputs['Tangent'])
    w=add('TexWave',-915,-892)
    w.wave_type='RINGS'
    w.rings_direction='Z'
    l(source,w.inputs['Vector'])
    w.inputs['Scale'].default_value=8.622 if attr else 11.82
    w.inputs['Distortion'].default_value=.544
    w.inputs['Detail'].default_value=2.6
    w.inputs['Detail Scale'].default_value=1.8
    bump=add('Bump',-271,-632)
    bump.inputs['Strength'].default_value=.387 if attr else .224
    bump.inputs['Distance'].default_value=.000009
    l(w.outputs['Fac'],bump.inputs['Height'])
    l(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    l(bump.outputs[0],bs.inputs['Normal'])

def pearlwork():
    # Overlapping circular damascening from a small spinning peg of boxwood.
    # Each step leaves the previous crescent showing and carries local polishing coordinates.
    k=Part('Perlage')
    uv=[]
    rnd=random.Random(SEED-84)
    for j in range(-14,15):
        for i in range(-15,16):
            c=shift(O,(i+(j%2)*.51)*PERLAGE_STEP,j*PERLAGE_STEP*.89,.242)
            if hypot(*c)>24.02:continue
            r=1.345+rnd.uniform(-.054,.068)
            n=38
            mat='pearls' if c[0]<.2 and c[1]<2. else 'smoked'
            v0=len(k.v)
            # A sloping cut replaces artificial stepped Z offsets.
            for u in range(n):
                a=tau*u/n
                x,y=r*cos(a),r*sin(a)
                k.v.append((c[0]+x,c[1]+y,5.704-.003*x-.011*y))
                uv.extend((x,y,.0))
            k.face(tuple(range(v0,v0+n)),mat)
    ob=k.finish()
    coords=ob.data.attributes.new(name=PREFIX+'TurnCentre',type='FLOAT_VECTOR',domain='POINT')
    coords.data.foreach_set('vector',uv)
    # Rim of the balance recess and its lower endstone.
    k=Part('Cuvette_de_balancier',B)
    k.ring(O,11.58,12.262,5.684,.63,'antique',.097,148,'edge',(2.325,5.116))
    k.ring(O,10.93,11.525,5.686,.316,'nickel',.089,144,'silver',(2.321,5.143))
    k.ring(O,2.18,3.329,5.681,.514,'brass',.11,84,'edge')
    for i in (-1,1):
        driver(k,offset(O,2.748,.76+i*pi/2),.438,6.195,'indigo',.77*i,False,False)
    k.finish()

def guilloche(k,z,r,R,times,pitch,width=.041,m='gun',edge='silver',lobes=13):
    for i in range(times):
        pts=[]
        for j in range(lobes*20+1):
            u=j*tau/(lobes*20)
            a=u+i*pitch
            h=r+(R-r)*(.5+.5*cos(lobes*u))
            pts.append(offset(O,h,a+.0103*sin(lobes*u)))
        k.cut(pts,z,width,m,edge,.998)
def engine_turning():
    # Running rosettes in a band on the rochet.
    k=Part('Rose_sur_rochet',BARREL)
    z=11.9
    guilloche(k,z,2.87,5.981,8,.0174,.037,'gun','silver',15)
    for r in (2.447,2.61,6.142,6.343):
        k.cut(arc(O,r,0,tau,186),z,.064,'gun','silver',.973)
    for i in range(15):
        a=tau*i/15+pi/15+.061
        k.disc(offset(O,5.34,a),.149,11.901,.022,'gun',.009,16,'silver')
        k.disc(offset(O,5.34,a),.071,11.922,.015,'silver',.006,12)
    k.finish()
    k=Part('Rose_sur_couronne',WIND)
    guilloche(k,11.9,2.444,3.048,5,.039,.046,'gun','silver',18)
    k.finish()
    # Diagonal file passes on the outer satin band.
    k=Part('Moletage',parent=CASE)
    for j in range(256):
        a=tau*j/256
        k.cut([offset(O,29.012+.289*i/4,a+.007*i/4) for i in range(5)],9.14,.078,'gun','silver',.581)
    worn_edge(k)
    k.finish()

# --- Letter punches and the hand-cut number ---------------------------------
# Stroke centre lines are in hundredths of a cap height. Weight of cut varies
# between upstrokes, hair serifs, round bowls and the foot of the downstroke.
def alphabets():
    def L(*v):return list(zip(v[::2],v[1::2]))
    def foot(x,y,d=17):return (.062,L(x-d,y,x+d,y))
    vert=(.145,L(10,0,10,100))
    fine=(.073,L(10,0,10,100))
    stem=[vert,foot(10,100),foot(10,0)]
    P=path((10,100),(38,100),((78,100),(78,52),(36,52)),(10,52),n=12)
    C=cubic((69,81),(51,117),(6,102),(6,51),13)[:-1]+cubic((6,51),(6,1),(45,-20),(71,16),13)
    S=path((57,81),((47,116),(4,100),(6,76)),((7,50),(61,58),(61,26)),((61,-3),(11,-11),(5,14)),n=10)
    return {
        ' ':(33,[]),
        '1':(52,[(.108,L(0,82,30,102)),(.184,L(30,104,30,0)),foot(31,0,25)]),
        '3':(65,[(.126,path((3,82),((24,118),(89,96),(47,61)),(26,49),n=16)),(.184,path((23,48),((73,60),(75,4),(40,1)),((22,-3),(11,-2),(3,19)),n=17)),(.22,L(4,18,4,25)),(.139,L(4,79,7,87))]),
        '5':(63,[(.154,L(13,98,60,98)),(.088,L(13,100,6,55)),(.149,path((6,55),((79,91),(81,-25),(15,3)),(2,13)))]),
        '6':(64,[(.134,path((59,92),((18,117),(-1,60),(6,24)),((11,-10),(61,-8),(59,29)),((59,64),(16,65),(6,29))))]),
        '7':(67,[(.093,L(0,75,4,100)),(.174,path((2,98),(60,98),((50,77),(22,34),(20,-2)))),(.084,L(12,52,53,52))]),
        '9':(64,[(.136,path((9,5),((45,-15),(62,49),(56,80)),((50,110),(6,107),(6,78)),((5,46),(49,44),(56,68))))]),
        'A':(77,[(.084,L(3,0,38,103)),(.158,L(38,103,74,0)),(.073,L(20,38,56,38)),foot(4,0,14),foot(71,0)]),
        'N':(76,[fine,(.144,L(9,100,69,-2)),(.076,L(69,0,69,100)),foot(10,0),foot(9,100,15),foot(69,100)]),
        'C':(73,[(.129,C),(.073,L(69,74,69,103))]),
        'R':(72,stem+[(.119,P),(.143,path((33,53),((56,49),(48,-12),(76,3))))]),
        'E':(69,stem+[(.074,L(10,100,60,100,65,83)),(.091,L(10,0,61,0,68,20)),(.074,L(10,52,45,52)),(.078,L(46,36,46,69))]),
        'U':(74,[(.132,L(9,100,9,32)),(.096,path((9,33),((9,-11),(66,-10),(66,32)),(66,100))),foot(8,100),foot(66,100)]),
        'B':(70,stem+[(.126,P),(.136,path((10,52),(39,52),((84,52),(78,0),(37,0)),(9,0)))]),
        'I':(25,stem),
        'S':(66,[(.126,S),(.063,L(57,75,57,104)),(.058,L(5,20,5,-3))]),
        '°':(43,[(.112,arc((21,78),18,0,tau,24)),(.079,L(0,49,44,49))]),
        '.':(15,[(.197,L(7,1,7,12))]),
        '/':(40,[(.091,L(-1,-13,42,110))]),
        '-':(53,[(.107,L(2,45,49,45))])
    }

def script(k,word,p,h,z,a=0,space=28,curve=0,rough=.0,col='ink',edge='edge',factor=1.0,slant=.034):
    chars=alphabets()
    cursor=-(sum(chars[c][0]+space for c in word)-space)*.5
    rnd=random.Random(SEED+len(word))
    for i,c in enumerate(word):
        w,strokes=chars[c]
        dy=rnd.uniform(-1.14,1.1)*(1+rough*2)
        shear=slant+rnd.uniform(-.01,.01)*(1+rough)
        for wid,pts in strokes:
            mark=[]
            for x,y in pts:
                x,y=(x+cursor+y*shear)*h*.01,(y-50+dy)*h*.01
                if curve:
                    t=x/curve
                    x,y=(curve-y)*sin(t),curve-(curve-y)*cos(t)
                mark.append(shift(p,x,y,a))
            m='antique' if col=='ink' and rnd.random()<rough else col
            width=wid*h*rnd.uniform(.895,1.134)*factor
            k.cut(mark,z,width,m,edge,.64 if len(pts)>2 else 1.)
        cursor+=w+space
def inscriptions():
    k=LETTERS[11.95]=Part('burin')
    # Space reserved for the case number on the lower bridge.
    p=(8.63,-21.496)
    t=.39
    script(k,'317',shift(p,.967,.01,t),2.672,11.95,t,space=19,curve=23.02,rough=.12,edge='antique',factor=.923,slant=.074)
    script(k,'N°',shift(p,-3.253,.433,t),1.293,11.95,t-.169,space=29,rough=.146,factor=1.21)
    k.cut(cubic(shift(p,-4.56,-.44,t),shift(p,-4.15,.39,t),shift(p,-2.83,-1.138,t),shift(p,-2.436,-.495,t)),11.95,.128)
    k.cut(arc(O,25.12,-1.418,-.954,31),11.95,.116,'antique','edge')
    k.cut(arc(O,25.271,-1.376,-.961,32),11.95,.059)
    k=LETTERS[10.938]=Part('burin')
    script(k,'ANCRE',offset(O,23.412,1.135),1.327,10.938,1.135-pi/2,space=27,curve=-23.412,rough=.069,edge='antique',factor=1.28)
    k=LETTERS[11.285]=Part('burin')
    script(k,'15 RUBIS',(16.381,3.258),1.045,11.285,.021,space=27,rough=.082,col='ink',edge='niello',factor=1.32)
    k=LETTERS[11.25]=Part('burin')
    script(k,'SUISSE',offset(O,24.33,-2.125),.995,11.25,-2.125+pi/2,space=24,curve=24.33,rough=.18,factor=1.13)
    k=Part('Revisions',(63,0),CASE)
    script(k,'III.39 / 56',(-17.121,-6.28),1.87,1.69,-1.202,space=13,rough=1,col='slot',edge='nickel',factor=.66,slant=.32)
    script(k,'317',(-14.58,-7.46),1.653,1.69,-1.15,space=15,rough=1,col='slot',edge='nickel',factor=.53,slant=.173)
    script(k,'N° 317',(-.516,-4.4),3.29,1.69,-.123,space=26,rough=.32,col='slot',edge='steel',factor=1.38)
    k.finish()

# --- Repair in progress ------------------------------------------------------
def cord(k,pts,r,m,n=8,close=False):
    """Sweep a round section along a 3D line. Used for lint, threaded shanks and links."""
    st=len(k.v)
    points=[Vector(p) for p in pts]
    for i,p in enumerate(points):
        tangent=(points[(i+1)%len(points) if close else min(i+1,len(points)-1)]-points[i-1 if close else max(i-1,0)]).normalized()
        if i==0:
            axis=Vector((0,0,1)) if abs(tangent.z)<.86 else Vector((0,1,0))
            axis=tangent.cross(axis).normalized()
        else:
            axis=(axis-tangent*axis.dot(tangent)).normalized()
        norm=tangent.cross(axis)
        h=r(i/(len(pts)-1)) if callable(r) else r
        k.v.extend(tuple(p+h*(cos(tau*j/n)*axis+sin(tau*j/n)*norm)) for j in range(n))
        if i:k.strip(st+n*(i-1),st+n*i,n,m,True)
    if close:k.strip(st+n*(len(pts)-1),st,n,m,True)
    else:
        k.face(tuple(range(st+n-1,st-1,-1)),m)
        k.face(tuple(range(len(k.v)-n,len(k.v))),m)
def screw_spare(p,a,m,h=1.):
    k=Part('Vis_de_rechange',p)
    driver(k,O,h,0,m,.84,True,False)
    k.disc(O,h*.492,-2.16*h,2.193*h,'gun',.082,48,'silver')
    k.disc(O,h,-.302*h,.387*h,m,.037,48,'azure')
    cord(k,[(*offset(O,.479*h,tau*j/24),(-1.998+j*.156/24)*h) for j in range(24*10)],.067*h,'silver',6)
    o=k.finish()
    o.rotation_euler=(0,pi/2-.255,a)
    o.location.z=.001035*h
def bench_litter():
    # All loose items are in drawing coordinates. The chain has its own world-aligned axis.
    screw_spare((-35.485,4.47),.39,'blue',1.041)
    screw_spare((-37.51,1.36),-2.25,'indigo',.8)
    k=Part('Contre_pivot_depose')
    for q,s in [((-33.23,.12),.787),((-35.45,-12.84),.552)]:
        k.disc(q,s*1.715,0,.319,'honey',.087,54,'edge')
        jewel(k,q,s,.292,True,True)
    k.ring((-39.21,-9.51),1.393,2.33,.012,.614,'gun',.107,68,'silver',(1.34,7.11))
    k.ring((-39.21,-9.51),1.72,1.943,.576,.097,'silver',.034,69,'edge',(1.49,6.98))
    k.finish()
    k=Part('Poussiere_de_laiton')
    rnd=random.Random(SEED+621)
    centers=[(-34.41,1.58),(-35.49,-11.2),(-23.53,24.37),(-36.4,17.37),(32.54,-14.6)]
    for j in range(MAT_FLAKES):
        cx,cy=rnd.choice(centers)
        p=(cx+rnd.gauss(0,2.37),cy+rnd.gauss(0,2.16))
        if hypot(*p)<31.2:continue
        r=rnd.uniform(.034,.193)
        if j%6==3:
            theta=rnd.random()*tau
            pts=[(*offset(p,.48*rnd.uniform(.85,1),theta+t*.31),.047+.086*(.5+.5*sin(t*.45))) for t in range(12)]
            cord(k,pts,r*.21,'copper' if j%2 else 'silver',5)
        else:
            k.mill([offset(p,r*rnd.uniform(.51,1.6),tau*i/5) for i in range(5)],.001,r*.714,rnd.choice(('honey','edge','antique','nickel')),.027)
    for j in range(LINT):
        cx,cy=centers[j%len(centers)]
        p=cx+rnd.uniform(-3,2.43),cy+rnd.uniform(-3.22,4.21)
        if hypot(*p)<31.6:continue
        a=rnd.uniform(0,tau)
        R=rnd.uniform(.045,.013)
        for l in range(1+j%3):
            pts=[(*shift(p,t*rnd.uniform(.106,.109),sin(t*.271)*.146+.19*cos(.29*t+l)+rnd.gauss(0,.02),a),R+.03+.029*sin(.54*t)) for t in range(12+j*2)]
            cord(k,pts,lambda u:R*(1-.835*u),'silk' if j%3 else 'gun',5)
    k.finish()
    chain()
def chain():
    k=Part('Chaine_de_gousset',parent=CASE)
    # Swivel clasp with a ribbed gate at the pendant end of the chain.
    p=(-1.61,55.53)
    a=2.01
    k.ring(p,1.674,2.672,1.063,1.041,'sterling',.242,72,'silver',(a-2.32,a+3.71))
    k.bar(shift(p,0,-2.089,a),2.689,.531,1.311,.517,a,'gun',.124,'silver')
    k.disc(shift(p,-1.384,-1.692,a),.329,1.412,.521,'honey')
    b=2.706
    for r,start,H,m in [(.63,1.8,4.57,'gun'),(1.231,2.346,1.83,'sterling'),(.98,5.15,1.394,'silver')]:
        k.disc(p,r,start,H,m,.18,32,'silver',axis=(b,1.568))
    for i in range(4):k.disc(p,1.271,2.501+i*.404,.191,'silver',.045,30,axis=(b,1.568))
    pts=path(offset(p,6.58,b),((-18.42,63.494),(-27.9,52.1),(-34.306,49.69)),
             ((-42.2,45.115),(-45.809,41.81),(-45.914,32.754)),
             ((-46.348,23.713),(-38.198,16.139),(-32.472,19.77)),n=80)
    dist=[0.]
    for v,w in zip(pts,pts[1:]):dist.append(dist[-1]+math.dist(v,w))
    n=int(dist[-1]/2.386)
    for j in range(n):
        t=(j+.36)*dist[-1]/n
        i=next(i for i,d in enumerate(dist) if d>=t)
        c,d=pts[i-1],pts[i]
        theta=atan2(d[1]-c[1],d[0]-c[0])
        phi=(-1)**j*(.75+.186*sin(j*.731))
        h=.385+.947*abs(sin(phi))+.64*max(0,1-j*.3)
        p=offset(c,t-dist[i-1],theta)
        points=[(*shift(p,1.842*cos(a),.944*sin(a)*cos(phi),theta),h+.943*sin(a)*sin(phi)+.122*sin(2*a)) for a in (tau*i/38 for i in range(38))]
        cord(k,points,.342,'sterling' if j%5 else 'silver',10,True)
    k.finish()

# --- Engraver's bench ------------------------------------------------------
def vine(k,p,sz,rot,z,invert=False,fade=False,light='edge',dark='ink'):
    """Foliated scroll. Local coordinates span roughly x -1 .. 1 and y -.5 .. .5."""
    if fade:dark='antique'
    def tr(q):return shift(p,q[0]*sz,q[1]*sz*(-1 if invert else 1),rot)
    def line(points,w,material=dark,glint=light):
        k.cut([tr(pt) for pt in points],z,w*min(2.273,sz),material,glint,.037)
    # Long stems paired with a fine line, recurrent curl on the tip.
    line(path((-1.05,-.08),((-.53,-.534),(-.23,-.01),(.227,.239)),
        ((.714,.51),(1.183,.075),(.785,-.211)),((.477,-.421),(.29,-.022),(.54,.077)),
        ((.697,.158),(.808,-.084),(.654,-.083)),n=16),.063)
    line(path((-.917,-.238),((-.336,-.46),(.139,.501),(.637,.382)),((.871,.337),(1.037,.176),(.932,-.041))),.022)
    line(path((-.51,-.201),((.178,-.31),(.189,-.524),(.437,-.405)),((.596,-.322),(.29,-.202),(.361,-.356))),.048)
    line(path((-.851,-.174),((-.506,.06),(-.656,.422),(-.244,.382)),((-.118,.35),(-.082,.194),(-.207,.164)),
         ((-.327,.141),(-.321,.311),(-.274,.254)),n=10),.047)
    # Paired leaves with fine internal hatching.
    for x,y,a,L in [(-.77,-.183,1.29,.499),(-.588,-.17,.72,.401),(-.205,-.031,.773,.529),
                   (.087,.139,.553,.482),(-.39,-.195,-.416,.521),(-.027,-.238,.076,.352)]:
        def leaf(x1,y1):return shift((x,y),x1*L,y1*L,a)
        line(cubic(leaf(0,0),leaf(.32,.23),leaf(.51,.43),leaf(1,.18),12),.044)
        line(cubic(leaf(0,0),leaf(.49,-.154),leaf(.803,.239),leaf(1,.18),13),.071)
        for j in range(3):
            line(cubic(leaf(.136+.103*j,.08),leaf(.353,.101),leaf(.41,.122+j*.036),leaf(.738+j*.074,.188+j*.037),7),.017,'antique')
    for pt,r in [((.659,-.075),.045),((-.266,.24),.028),((.978,-.181),.031),((.894,-.268),.016)]:
        line(arc(pt,r,0,tau,12),.029)
def wheatrose(k,p,r,z,theta,petals=8,squish=1.,metal='edge',dark='antique'):
    for j in range(petals):
        ang=tau*j/petals
        shape=path((.094,0),((.4,.104),(.655,.277),(1,0)),((.794,-.229),(.572,-.159),(.094,0)),n=11)
        for pts,w in [(shape,.054),([(.19,0),(.45,-.032),(.911,.005)],.049)]:
            local=[shift(O,x*r,y*r,ang) for x,y in pts]
            k.cut([shift(p,x,y*squish,theta) for x,y in local],z,min(w*r*1.151,.103),dark,metal,.133)
    k.disc(p,r*.123,z+.001,.017,dark,.008,24,metal)

SCROLLS=(
 # x y  size  angle  bridge z  mirror  burnished
 (-18.39,4.386,1.468,-.71,10.82,0,0),
 (-23.048,2.086,1.374,.064,10.82,1,1),
 (-13.762,1.676,1.776,.19,10.82,1,0),
 (-17.531,15.409,2.075,.363,10.82,0,0),
 (-12.322,20.511,1.36,.528,10.82,1,0),
 (3.78,24.68,.76,.13,10.938,0,1),
 (8.793,18.767,2.46,-.227,10.938,0,0),
 (10.521,16.379,1.294,.496,10.938,1,0),
 (4.901,11.715,1.575,1.084,10.938,1,1),
 (2.403,5.321,1.346,1.364,10.938,0,0),
 (19.463,11.517,1.543,-.463,11.285,0,0),
 (21.894,6.563,.983,-.316,11.285,1,1),
 (17.923,-4.975,1.435,-.012,11.555,1,0),
 (20.38,-4.184,1.408,.931,11.555,0,0),
 (21.86,-6.558,1.422,-.865,11.555,0,0),
 (24.563,-.564,1.324,.371,11.555,1,1),
 (-1.718,-23.369,1.795,-.711,11.95,0,0),
 (8.632,-15.462,1.761,1.535,11.95,1,0),
 (10.279,-17.998,1.167,.489,11.95,1,0),
 (4.346,-24.288,.878,.284,11.95,0,1),
 (-20.675,-11.736,.828,-.92,11.25,0,1),
 (-18.491,-16.163,.77,-.683,11.25,0,0),
 (-11.498,-20.115,1.163,-.421,11.25,1,0),
 (-6.33,-24.109,.85,1.224,11.25,0,0))
def ornament():
    k=Part('Rinceaux')
    for x,y,r,a,z,s,f in SCROLLS:
        vine(k,(x,y),r,a,z,s,f)
    for p,r,z,a in [((-19.68,1.956),1.075,10.82,.15),((7.884,15.931),.693,10.938,.221),
                   ((12.478,16.893),.876,10.938,1.071),((22.314,11.213),.613,11.285,.064),
                   ((19.885,-5.886),.741,11.555,.815),((6.483,-19.479),.706,11.95,.546),
                   ((-2.831,-24.673),.686,11.95,.78)]:
        wheatrose(k,p,r,z,a,7)
    k.finish()
    k=Part('Rinceaux_sur_coq',B)
    vine(k,(-15.26,.257),1.284,.164,14.46,True)
    vine(k,(-16.029,5.119),.845,-1.118,14.46,False,True)
    for j in range(28):
        a=pi-.455+.0274*j
        k.line(offset(O,13.02,a-.006),offset(O,13.194,a+.0045),15.36,.075,'antique','edge')
    k.finish()
    dedication()
def dedication():
    k=Part('Dedicateur',(63,0),CASE)
    guilloche(k,1.69,21.41,23.98,9,.013,.064,'gun','silver',41)
    for R in (18.72,18.914,20.872,21.19,24.291):
        k.cut(arc(O,R,0,tau,256),1.69,.098,'gun','silver',1.)
    for i in range(28):
        a=tau*i/28
        c=offset(O,19.833,a)
        wheatrose(k,c,.816,1.69,a,6,.866,'silver','gun')
    # Flowing copperplate M. Perrin, hand-engraved in the inside silver.
    def pt(x,y):return shift((.25,3.257),x*1.11+.32*y,1.124*y,-.123)
    def hand(pts,w):
        k.cut([pt(*p) for p in pts],1.69,w*1.33,'slot','gun',.164)
    hand(path((-12.52,2.9),((-14.701,1.8),(-10.527,1.02),(-10.14,3.62)),((-10.06,1.05),(-10.8,-1.639),(-12.43,-1.71)),((-13.37,-1.72),(-13.44,-.739),(-12.69,-.946))),.171)
    hand(path((-10.17,3.623),((-10.31,2.3),(-9.29,-.6),(-9.252,-1.155))),.43)
    hand(path((-9.252,-1.155),((-8.51,.23),(-7.007,2.994),(-5.773,3.613))),.163)
    hand(path((-5.773,3.613),((-6.901,1.264),(-7.86,-3.041),(-5.051,-.921))),.386)
    hand(arc((-4.5,-.841),.189,0,tau,18),.252)
    hand(path((-1.39,3.38),((-2.266,.792),(-2.471,-4.016),(-6.05,-2.014))),.394)
    hand(path((-3.891,2.312),((-4.217,4.866),(2.626,5.81),(2.143,2.656)),((1.924,1.092),(-1.831,.374),(-1.228,1.783))),.233)
    hand(path((-.85,-.039),((.05,-.876),(2.749,1.274),(1.55,1.099)),((.319,.838),(.286,-2.26),(2.86,-.426))),.193)
    for x in (2.86,4.669):
        hand(path((x,-.419),((x+.921,.537),(x-.624,1.531),(x+.016,1.09)),((x+1.049,.51),(x+.046,-1.657),(x+1.809,-.419))),.182)
    hand(path((6.488,-.419),((7.115,.468),(7.142,1.031),(7.459,1.03)),((7.103,-.62),(6.873,-1.506),(8.566,-.257))),.231)
    hand(arc((7.673,2.194),.156,.1,tau,16),.222)
    hand(path((8.566,-.257),((9.154,.64),(9.175,1.589),(9.27,.788)),(9.23,-.946),
            ((9.79,.284),(11.232,1.936),(11.45,.827)),((11.487,-1.286),(10.904,-2.007),(13.029,.199))),.189)
    hand(path((13.092,.142),((14.3,-1.241),(10.781,-2.287),(6.804,-2.351)),((3.141,-2.507),(-1.856,-2.992),(-1.181,-4.496))),.089)
    for side in (-1,1):
        vine(k,(side*6.767,-9.33),4.754,.446*side,1.69,side<0,False,'silver','gun')
        vine(k,(side*6.77,11.36),4.534,-.497*side,1.69,side>0,False,'silver','gun')
    k.finish()

# --- Years of service -------------------------------------------------------
# A mask in plate coordinates handles the work too thin to cast individual shadows.
# R is tarnish, G a film of oil and B interrupted tracks of a polishing stick.
SCARS=(
    (-21.61,4.86,1.22,10.82,3.554),(-14.63,18.55,1.033,10.82,1.433),
    (5.34,22.64,1.015,10.938,-1.201),(14.24,18.59,1.015,10.938,-1.445),
    (22.28,8.31,.897,11.285,3.356),(23.49,4.29,.897,11.285,-1.164),
    (23.472,-3.204,1.17,11.555,2.863),(22.73,-10.08,.744,11.555,.728),
    (14.886,-18.417,1.112,11.95,3.223),(1.491,-22.986,1.026,11.95,2.875),
    (-16.421,-17.342,.966,11.25,2.358),(-8.321,-22.629,.966,11.25,1.381))
def patina_map():
    import numpy as np
    rnd=np.random.default_rng(SEED+482)
    n=MASK_RES
    f=n/64.
    def noise(freq):
        # Bilinear interpolation of a sparse random grid.
        x=np.arange(n,dtype=np.float32)*(freq/n)
        i=x.astype(np.int32)
        v=(x-i).astype(np.float32)
        buf=rnd.random((freq+1,freq+1),dtype=np.float32)
        b=buf[:,i]*(1-v)+buf[:,i+1]*v
        return b[i,:]*(1-v[:,None])+b[i+1,:]*v[:,None]
    coords=((np.arange(n,dtype=np.float32)+.5)/f-32.)
    X,Y=coords[None,:],coords[:,None]
    pixels=np.zeros((n,n,4),dtype=np.float32)
    pixels[:,:,3]=1
    mottling=noise(79)*.43+noise(227)*.28+noise(512)*.23+noise(1033)*.06
    # Atmospheric sulphide in the minute pores of rolled metal.
    base_patina=np.maximum(0,(noise(21)*.34+mottling*.66-.517)*1.08)
    pixels[:,:,0]=base_patina
    def area(x,y,r):
        j=max(0,int((y-r+32)*f))
        i=max(0,int((x-r+32)*f))
        rows=slice(j,j+int(2*r*f+2))
        cols=slice(i,i+int(2*r*f+2))
        return X[:,cols]-x,Y[rows,:]-y,mottling[rows,cols],pixels[rows,cols]
    around=[(x,y,r*1.291) for x,y,r,z,a in SCARS]+[(10.2,3.9,1.84),(15,-4.6,2.056),(8.5,-10.7,1.809),
               (5.52,15.67,1.92),(15.65,12.48,1.471),(-19.72,-13.33,1.531),(-23.608,-3.666,1.431)]
    for i,(x,y,r) in enumerate(around):
        dx,dy,m,patch=area(x,y,r+1.927)
        d=np.sqrt(dx*dx+dy*dy)
        # Displaced oil slowly oxidises the metal, lifting tiny flakes near the old reaming.
        k=.714 if i in (0,3,6,9,10,13,15) else .344
        a=np.arctan2(dy,dx)+i*1.467
        edge=d-r-(m-.5)*.974
        cloudy=np.clip(m*1.55+.38*np.sin(a*2+.4)+.35*np.sin(a*3.0)-.241,0,1)
        patch[:,:,0]+=k*np.exp(-np.abs(edge)*1.63)*cloudy
        patch[:,:,1]+=np.exp(-np.abs(d-r+.046)*3.57)*np.clip(m*3.11-.46,0,1)*(.51+.5*np.sin(a+.811))
        patches=18 if k>.5 else 6
        for j in range(patches):
            theta=rnd.uniform(-1,1)*1.348-i*1.67
            dist=r+rnd.random()**2*1.14
            rad=.031+rnd.random()**2*.166
            den=[.097,.16,.21,.226,.435][j%5]
            patch[:,:,0]+=den*np.maximum(0,1-((dx-cos(theta)*dist)**2+(dy-sin(theta)*dist)**2)/(rad*rad))
    # A dull, nearly invisible sulphide band along the walls of each bridge.
    # Keep the polished outer strip bright.
    edgeMask=np.zeros((n,n),dtype=np.float32)
    for L in EDGES:
        for u,v in zip(L,L[1:]+L[:1]):
            N=max(1,math.ceil(math.dist(u,v)*11.))
            for h in range(N):
                x,y=[a+(b-a)*h/N for a,b in zip(u,v)]
                j=int((y+32)*f)-18
                i=int((x+32)*f)-18
                rr,cc=slice(j,j+38),slice(i,i+38)
                d=np.sqrt((X[:,cc]-x)**2+(Y[rr,:]-y)**2)
                old=edgeMask[rr,cc]
                np.maximum(old,np.clip(1.-abs(d-.282)*4.3,0,1),out=old)
    pixels[:,:,0]+=edgeMask*np.clip(mottling*1.19-.219,0,.83)
    pixels[:,:,0]+=np.clip((mottling-.707)*3.4,0,.721)
    # Fragments of a thumbprint, fine and partly wiped away.
    for x,y,rot,scale in [(19.83,-3.778,.535,1.295),(-16.93,6.214,-1.12,1.479),(6.885,21.47,-.187,.907),(26.19,9.28,.309,.788),
        (16.44,4.516,.68,1.117),(-11.,-20.,-.52,.886),(3.009,10.47,1.325,.93),
        (11.361,-20.213,-.65,1.18)]:
        dx,dy,m,p=area(x,y,5.7)
        u=dx*cos(rot)+dy*sin(rot)
        v=dy*cos(rot)-dx*sin(rot)
        distance=np.hypot(u*.69,(v+3.86)*1.141)
        wave=np.sin((distance+.152*np.sin(1.22*u)+.071*np.sin(2.3*v+u)+.108*(m-.5))*16.813*scale)
        envelope=np.clip((1-u*u/16-v*v/8)*1.032,0,1)
        residue=np.clip(wave*1.04+.131,0,1)*envelope*np.clip(m*2.338-.535,0,1)
        p[:,:,1]+=residue*.489
        p[:,:,0]+=residue*.151
    # Scratch groups favour the edges, screw heads and a few specific polishing directions.
    for cx,cy,theta,sz in [(20,-4,-.3,1.72),(8,-22,.326,2.237),(-20,7,1.231,1.65),
                                (4,19,.67,2.24),(-12,-21,-.45,2.18),(22,7,-1.04,1.62),
                                (-21,2,-.36,2.21),(-16,15,.619,1.9),(14,-2.7,.34,1.8),
                                (-2,-22,-.13,2.01),(6,13,-1.365,2.3),(-1,0,1.55,1.909)]:
        Xs,Ys,m,patch=area(cx,cy,sz*1.91)
        for j in range(31):
            a=theta+rnd.normal(0,.109)
            d=(Xs*cos(a)+Ys*sin(a))
            s=(Ys*cos(a)-Xs*sin(a))
            dx=d-rnd.normal(0,.41)
            dy=s-rnd.normal(0,.796)+rnd.normal(0,.017)*dx*dx
            length=rnd.uniform(.26,sz*1.45)
            width=rnd.uniform(.008,.034)
            opacity=rnd.uniform(.13,.46)
            patch[:,:,2]+=opacity*np.clip(1.16-(dx/length)**2-abs(dy/width),0,1)
    # A second, finer pass of partly blackened scratches scattered over
    # the work, including the clutch of the winding mechanism and caseback.
    for j in range(1100):
        x,y=rnd.uniform(-29.3,29.3,size=2) if j>390 else rnd.uniform(-7.6,7.6,size=2)
        sz=rnd.uniform(.124,.951)
        angle=rnd.uniform(0,tau)
        Xs,Ys,m,patch=area(x,y,sz+.163)
        d=Xs*cos(angle)+Ys*sin(angle)
        b=Ys*cos(angle)-Xs*sin(angle)
        w=rnd.uniform(.008,.032)
        y1=b+rnd.uniform(-.11,.11)*d*d+w*(m-.5)
        amount=rnd.uniform(.114,.54)
        patch[:,:,2]+=amount*np.clip(1-(d/sz)**2-abs(y1/w),0,1)
        patch[:,:,0]+=amount*np.clip(1-(d/sz)**2-abs(y1/w-1.71),0,1)
    img=bpy.data.images.new(PREFIX+'Oxydation' ,width=n,height=n,alpha=True,float_buffer=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(np.clip(pixels,0,1).ravel())
    img.update()
    img.pack()
    return img
def use_mask(mat,img,intensity=1.):
    nt=M[mat].node_tree
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    def node(key,x,y):
        ob=nt.nodes.new('ShaderNode'+key)
        ob.location=(x,y)
        return ob
    def mix(fact,first,col,x,y,blend='MIX'):
        n=node('MixRGB',x,y)
        n.blend_type=blend
        link(fact,n.inputs[0])
        link(first,n.inputs[1])
        n.inputs[2].default_value=(*col,1.)
        return n.outputs[0]
    coords=node('VectorMath',-1170,1209)
    coords.operation='MULTIPLY_ADD'
    coords.inputs[1].default_value=(15.625,15.625,0)
    coords.inputs[2].default_value=(.5,.5,0)
    link(node('TexCoord',-1366,1211).outputs['Object'],coords.inputs[0])
    t=node('TexImage',-951,1227)
    t.image=img
    link(coords.outputs[0],t.inputs[0])
    chan=node('SeparateXYZ',-651,1211)
    link(t.outputs['Color'],chan.inputs[0])
    dirt,grease,line=chan.outputs
    def old(k):return bs.inputs[k].links[0].from_socket
    col=mix(dirt,old('Base Color'),(.043,.029,.017),-395,1488)
    col=mix(grease,col,(.57,.495,.396),-144,1486,'MULTIPLY')
    col=mix(line,col,(.731,.583,.412),50,1497)
    link(col,bs.inputs['Base Color'])
    rough=mix(dirt,old('Roughness'),(.67,)*3,-376,1146)
    rough=mix(grease,rough,(.126,)*3,-162,1136)
    rough=mix(line,rough,(.173,)*3,56,1114)
    link(rough,bs.inputs['Roughness'])
    bump=node('Bump',24,793)
    bump.inputs['Strength'].default_value=.59*intensity
    bump.inputs['Distance'].default_value= .000011
    bump.invert=True
    link(line,bump.inputs['Height'])
    link(old('Normal'),bump.inputs['Normal'])
    link(bump.outputs[0],bs.inputs['Normal'])
    bs.location=(307,316)
    nt.nodes.get('Material Output').location=(609,316)
def worn_edge(k):
    # Dings from a case knife. Depress both faces of the rolled edge together.
    for i,(x,y,z) in enumerate(k.v):
        r=hypot(x,y)
        if r<28.25 or z<6.55:continue
        a=atan2(y,x)%tau
        for t,w,d in RIM_DINGS:
            dist=abs(a-t)*29.2
            if dist>=w:continue
            m=(1-(dist/w)**2)**2*min(1,(z-6.51)/1.782)
            k.v[i]=(x*(1-.467*d*m/r),y*(1-.467*d*m/r),z-d*m)
def patina():
    img=patina_map()
    use_mask('frost',img)
    use_mask('maillechort',img,.847)
    use_mask('ormolu',img)
    for mat in ('lemon','champagne','rose_gold'):use_mask(mat,img)
    pat=silver_oxide(img)
    use_mask('damas',pat,.667)
    use_mask('sterling',pat,.84)
    use_mask('index_sector',pat,.91)
    k=Part('Derages')
    rr=random.Random(SEED+282)
    for x,y,r,z,a in SCARS:
        p=x,y
        for j in range(3):
            m=r*(1.538+.063*j)
            span=rr.uniform(.161,.646)
            arcpts=[offset(p,m+rr.uniform(-.007,.009),a+span*(i-9)/9) for i in range(19)]
            k.cut(arcpts,z,rr.uniform(.023,.084),'antique' if j else 'ink','edge',.035)
        q=offset(p,1.51*r,a)
        k.cut([shift(q,j*.061,j*.024+(j*.061)**2*.219,a+.78) for j in range(10)],z,.069,'well','edge',.153)
    k.finish()
    k=Part('Traces_de_couteau',parent=CASE)
    for idx in range(43):
        a=rr.random()*tau
        for j in range(rr.randint(4,14)):
            r=rr.uniform(28.564,29.282)
            t=rr.uniform(-.09,.09)
            if any(abs(t+a-q)<.092 for q,_,_ in RIM_DINGS):continue
            w=rr.uniform(.006,.036)
            l=rr.uniform(.005,.152)
            k.cut([offset(O,r+sin(i/9)*t,a+t+l*i/16) for i in range(17)],9.14,w,'gun','silver',.08)
    k.finish()
def collet_en_lyre(k):
    # Old-style screwed endpiece and two steel fixing tabs on the index.
    k.ring(O,1.031,1.612,15.234,.663,'brass',.086,100,'edge')
    jewel(k,O,.898,15.882,True,True)
    k.turn(O,[(1.541,15.89),(1.563,15.977,'edge'),(1.524,16.003,'antique'),
                (1.427,16.001,'edge'),(1.351,15.97)],'honey',96)
    k.turn(O,[(1.211,15.998,'copper'),(1.133,16.03,'edge'),(1.077,16.001,'wine'),(1.019,15.922)],'brass',92)
    for i in (-1,1):
        a=.11+i*1.526
        p=offset(O,2.039,a)
        k.disc(p,.533,15.408,.366,'silver',.06,52,'gun')
        k.ring(p,.307,.497,15.741,.105,'copper',.032,40,'edge')
        driver(k,p,.354,15.781,'blue' if i>0 else 'peacock',i*.794,False,False)
        k.cut(arc(O,1.83,a+.382,a+2.686,47),15.739,.058,'slot','silver')
    # Half a tool slip caught the rim of the upper jewel.
    k.cut(arc(O,1.423,-1.9,-.88,18),16.005,.049,'antique','edge')
def cap_clips(k,p,z):
    k.turn(p,[(2.189,z+.005,'gun'),(2.104,z+.119,'silver'),
              (2.021,z+.183,'gun'),(1.876,z+.193,'silver'),(1.782,z+.124,'honey'),
              (1.534,z+.153,'edge'),(1.437,z+.168,'copper'),(1.333,z+.118)],'gun',96)
    # Gold holding screws and their small turned wells over dark steel.
    for n in range(3):
        a=.227+n*tau/3
        c=offset(p,1.851,a)
        k.disc(c,.36,z+.124,.125,'copper',.021,36,'edge')
        driver(k,c,.295,z+.211,'blue',a*.56,False,False)
        k.cut(arc(p,1.904,a+.228,a+1.844,26),z+.194,.054,'gun','silver')
def bearing_burnish(k,p,z,r,key):
    # Rolled setting lip with a thin, coloured reflection inside the oil cup.
    P=[(1.739*r,z+.041,'edge'),(1.648*r,z+.181,key),(1.513*r,z+.242,'silver'),
       (1.442*r,z+.223,'gun'),(1.377*r,z+.174,key),(1.244*r,z+.198,'edge'),(1.16*r,z+.118)]
    k.turn(p,P,key,80)
    k.turn(p,[(1.636*r,z+.173,'edge'),(1.59*r,z+.222,key),(1.54*r,z+.243,'silver')],key,64)
    for n in range(3):
        a=.48+n*tau/3
        k.cut(arc(p,1.494*r,a,a+.241,16),z+.24,.068,'gun','silver',.5)

def albert_bar():
    k=Part('Barrette',parent=CASE)
    c=(-33.412,22.756)
    a=.348
    ax=a,1.151
    k.disc(c,.733,-6.978,13.956,'sterling',.242,50,'silver',axis=ax)
    k.ring(c,.589,1.151,-1.169,2.339,'silver',.157,56,'gun',axis=ax)
    for sign in (-1,1):
        t=a if sign>0 else a+pi
        axis=t,1.151
        k.disc(c,.957,5.079,1.864,'honey',.211,60,'edge',axis=axis)
        k.disc(c,.453,6.889,.207,'gun',.087,32,'silver',axis=axis)
        for i in range(4):
            k.disc(c,1.056,5.325+i*.341,.248,'nickel',.062,40,'silver',axis=axis)
        for i in range(2):
            k.disc(c,.874,1.59+i*.411,.331,'gun',.041,32,'silver',axis=axis)
    k.ring(shift(c,0,-1.263,a),.768,1.383,.542,1.094,'sterling',.225,60,'silver')
    # One upright split ring through the last link and the eye of the T.
    cord(k,[(-33.072+.104*cos(t),20.452+1.116*cos(t),1.422+1.132*sin(t)) for t in (tau*i/58 for i in range(58))],.286,'silver',12,True)
    cord(k,[(-33.356+.104*cos(t),20.452+1.116*cos(t),1.422+1.132*sin(t)) for t in (1.06+i*.146 for i in range(14))],.189,'gun',9)
    k.finish()

def bezel():
    # Matching chisel cuts in the lock and lid, a wide thumb recess opposite the hinge.
    k=Part('Verrou',parent=CASE)
    k.ring(O,27.608,28.208,8.375,.716,'gun',.066,109,'silver',(2.799,3.431))
    k.ring(O,27.78,28.51,8.911,.447,'nickel',.091,64,'silver',(3.054,3.227))
    k.ring(O,28.07,29.671,9.055,.323,'sterling',.077,56,'silver',(3.081,3.19))
    k.ring(O,28.16,29.074,9.36,.103,'gun',.039,48,'silver',(3.098,3.171))
    for a in (2.92,3.31):
        pin(k,offset(O,28.86,a),9.14,.255)
    k.ring((63,0),28.761,30.696,4.019,.384,'silver',.067,42,'nickel',(-.113,.113))
    k.ring((63,0),30.616,31.379,3.793,.617,'sterling',.134,42,'silver',(-.082,.082))
    k.ring((63,0),27.647,28.918,3.563,.806,'gun',.186,36,'silver',(-.053,.053))
    for i in range(8):
        a=-.053+i*.0143
        k.line(offset((63,0),30.449,a),offset((63,0),31.161,a),4.413,.047,'gun','silver')
    k.finish()
    # Case screws are half-heads. Turn the flat outwards to free the movement.
    k=Part('Vis_de_boitier')
    for a in (.669,2.294,3.957,5.611):
        p=offset(O,26.919,a)
        k.disc(p,1.028,8.648,.544,'antique',.074,64,'edge')
        k.ring(p,.353,.983,9.058,.193,'nickel',.076,60,'silver')
        k.disc(p,.442,9.125,1.126,'gun',.068,36,'silver')
        k.turn(p,[(.421,9.662),(.834,9.971),(.942,10.121),(.821,10.173)],'silver',48)
        k.mill(arc(p,1.117,a-1.759,a+1.765,52),10.131,.415,'nickel',.081,'silver')
        # Recessed key slot through the chamfered head.
        driver(k,offset(p,.233,a),.547,10.548,'gun',a+.196,False,False)
    k.finish()
    k=Part('Taille_douce')
    # A double running bead on the visible copper fillet, including a few polished-off beads.
    for j in range(BEAD_COUNT):
        a=tau*j/BEAD_COUNT
        p=offset(O,27.818,a)
        if j%41 in (24,25) or 2.48<a<3.2:continue
        r=.104+.018*sin(21.6938*j)
        k.turn(p,[(r*1.07,8.562,'antique'),(r,8.608,'edge'),(.69*r,8.672,'honey'),(.036,8.682)],'brass',10)
    k.finish()

def chased_hinge():
    k=Part('Goupille',parent=CASE)
    # A slip of the pin punch on the near shoulder and fretting under each knuckle.
    for i in range(3):
        start=-7.36+4.94*i
        for s in (.241,.477,4.311,4.568):
            k.turn((31.45,0),[(1.508,start+s-.047,'gun'),(1.539,start+s,'silver'),(1.52,start+s+.052)],'sterling',46,axis=(pi/2,4.8))
    for theta in (pi/2,-pi/2):
        k.disc((31.45,0),.799,7.38,.222,'sterling',.045,52,'silver',axis=(theta,4.8))
        k.disc((31.45,0),.539,7.598,.092,'gun',.031,42,'silver',axis=(theta,4.8))
        k.ring((31.45,0),.176,.367,7.679,.053,'silver',.023,40,'nickel',axis=(theta,4.8))
    k.finish()

def fitments():
    albert_bar()
    bezel()
    chased_hinge()

def swan_neck():
    # Blued leaf spring pushes the index against the screw on its opposite side.
    # The curved fingers frame the spiral instead of covering the active turns.
    k=Part('Col_de_cygne',B)
    anchor=(-6.124,-2.171)
    k.disc(anchor,.748,15.13,.381,'honey',.059,51,'edge')
    curl=path((-8.384,-.016),
        ((-8.83,-.901),(-8.922,-1.732),(-8.197,-2.493)),
        ((-7.415,-3.288),(-6.12,-3.246),(-5.218,-2.836)),
        ((-4.043,-2.302),(-4.128,-1.085),(-5.423,-1.322)),
        ((-6.517,-1.522),(-7.725,-2.084),(-6.211,-2.729)),
        ((-5.842,-2.861),(-5.386,-2.4),(-5.063,-2.261)),
        ((-5.628,-3.061),(-7.147,-3.057),(-7.919,-2.276)),
        ((-8.623,-1.557),(-8.61,-.921),(-7.95,-.113)),n=16)
    k.mill(curl,15.459,.311,'peacock',.048,'silver')
    k.cut(cubic((-8.34,-.144),(-9.177,-1.307),(-8.031,-3.254),(-6.325,-2.979)),15.774,.053,'blue','silver')
    driver(k,anchor,.423,15.769,'blue',.818)
    k.disc((-5.224,-1.749),.283,15.743,.117,'silver',.032,32,'gun')
    k.disc((-5.224,-1.749),.119,15.857,.026,'gun',.01,22,'steel')
    k.disc((-5.224,-1.749),.064,15.877,.029,'copper',.011,18,'edge')
    k.finish()

def poising(k):
    # Two unequal plugs and a relieved foot on one side mark the rotating balance.
    a=.41
    q=offset(O,9.365,a)
    k.ring(q,.322,.539,BZ+.365,.136,'copper',.021,44,'edge')
    k.disc(q,.328,BZ+.455,.123,'blue',.041,38,'azure')
    k.line(shift(q,-.248,0,a),shift(q,.248,0,a),BZ+.578,.068,'gun','silver')
    for i,pitch in enumerate((2.067,2.655,3.228,3.784,4.328,4.857)):
        ang=a+pi
        k.cut([shift(O,pitch+dx,dy,ang) for dx,dy in ((-.19,0),(0,.103),(.175,0),(0,-.106),(-.19,0))],BZ+.382,.055,'gun','edge',.517)
    for i in range(4):
        theta=.41+.064+i*.093
        k.cut(arc(O,10.335,theta,theta+.068,16),BZ+.771,.178,'antique','silver')
    # Blue steel counterweight dovetailed into an old brass lamina.
    k.ring(O,10.119,11.043,BZ+.774,.113,'peacock',.039,31,'silver',(.613,.879))
    for a in (.649,.847):
        p=offset(O,10.568,a)
        k.disc(p,.174,BZ+.883,.063,'honey',.018,24,'edge')
        k.line(shift(p,-.114,0,a),shift(p,.114,0,a),BZ+.946,.039,'well','edge')
def wear_bridge(k,poly,z):
    # Burnished arrises, concentrated around exposed ends of the fingers.
    # Individual rubs follow the bevel itself, tapering into the surrounding metal.
    for i,H in enumerate(RUBBED.get(round(z,3),())):
        near=min(range(len(poly)),key=lambda j:math.dist(poly[j],H))
        inn=inside(poly,.176)
        points=[]
        for direction in (1,-1):
            j=near
            length=0.
            for _ in poly:
                a=j%len(poly)
                b=(j+direction)%len(poly)
                length+=math.dist(poly[a],poly[b])
                j+=direction
                if length>2.35:break
                if direction==1:points.append(b)
                else:points.insert(0,b)
        points=sorted(set(points+[near]),key=lambda a:(a-near+len(poly)//2)%len(poly))
        for d in (.29,.48,.61,.81):
            prev=None
            count=len(points)
            for t,j in enumerate(points):
                w=.086*max(.01,sin(pi*t/max(1,count-1)))**.65
                start=len(k.v)
                for v in (d-w,d+w):
                    k.v.append((poly[j][0]*(1-v)+inn[j][0]*v,
                                poly[j][1]*(1-v)+inn[j][1]*v,
                                z-.1852+.194*v+.005))
                if prev is not None:
                    k.face((prev,start,start+1,prev+1),'brightcut' if d!=.48 else 'silver')
                prev=start
    # Fine polished bevel along the lower edge of the cut, a second level
    # of dress on the wall of the stamped plate.
    if z in (10.938,11.285,11.555,11.95):
        R=inside(poly,-.025)
        n=len(poly)
        u=len(k.v)
        for pts,h in [(poly,z-.871),(R,z-.855),(R,z-.802),(poly,z-.781)]:
            k.v.extend((*q,h) for q in pts)
        for i,m in enumerate(('antique','copper','edge')):
            k.strip(u+i*n,u+(i+1)*n,n,m)

def lubricate():
    # Excess oil left at the edges of the settings when the oiler was lifted.
    # Small wedges wet the chaton and wick into the shoulder. The outer edge
    # drops all the way back to the plate, with an uneven circumference.
    k=Part('Huile_fine')
    items=[
        (FOURTH,2.183,11.555,1.953,1.493,.112),
        (THIRD,1.794,11.285,3.63,1.082,.072),
        (ESC,1.746,11.95,1.05,1.276,.094),
        ((5.52,15.67),1.922,10.938,3.46,1.42,.073),
        ((15.65,12.48),1.56,11.285,.32,1.42,.086),
        ((-19.72,-13.33),1.559,11.25,3.212,.874,.071)]
    for j,(p,r,z,start,span,w) in enumerate(items):
        N=46
        for i in range(N+1):
            t=i/N
            u=max(0,sin(pi*t))**.43
            a=start+t*span
            reach=1.43*w*u*(1+.188*sin(t*17+j)+.31*cos(t*11))
            v=len(k.v)
            for dr,dz in [(-.274,.574),(.148,.332),(.58,.176),(.731,.165),(1.264,0.)]:
                k.v.append((*offset(p,r+dr*reach,a),z+.002+reach*dz))
            if i:
                for g,m in enumerate(('oil','essence','amber','essence')):
                    k.face((v-5+g,v-4+g,v+1+g,v+g),m,True)
    k.finish()

def recesses():
    # Lands machined between the jewelled seats on the dial side. The great
    # wheel passes at 6.98 and its barrel encroaches in the NW quadrant.
    k=Part('Fraisures')
    for p,R,a,b,high in [(THIRD,6.42,-2.95,1.985,6.02),(FOURTH,7.42,-.74,1.175,6.22),
            (ESC,5.99,3.17,5.82,6.19),(O,8.91,-1.96,-.25,6.08),(B,9.63,3.43,4.94,6.17)]:
        k.turn(p,[(R+.48,5.631,'antique'),(R+.438,high-.084,'edge'),(R+.31,high,'brass'),
                  (R+.241,high,'copper'),(R+.188,high-.033,'edge'),(R+.152,high,'honey'),
                  (R+.053,high,'edge'),(R,high-.062,'gun'),(R-.015,5.65)],'brass',96,(a,b))
        k.turn(p,[(R-.153,5.696,'gun'),(R-.173,5.786,'silver'),(R-.29,5.779,'gun'),
                  (R-.327,5.694)],'nickel',92,(a+.037,b-.04))
    for i,(p,r,a) in enumerate([((5.68,6.77),.65,1.35),((11.34,-1.119),.74,.414),
            ((6.36,-4.51),.56,-.8),((14.74,-10.37),.737,-.453),((4.36,-14.6),.536,-1.1),
            ((-13.13,-12.8),.729,2.15),((17.54,7.44),.587,1.64)]):
        k.disc(p,r*1.73,5.63,.421,'brass',.067,56,'edge')
        k.ring(p,r*1.09,r*1.55,6.028,.114,'gun',.036,48,'silver')
        driver(k,p,r,6.041,('indigo','nickel','blue')[i%3],a,False,False)
    # Two-part bridge, recessed banking pins and steel spring visible
    # in the well under the escape wheel.
    for p in [ESC,FOURTH,THIRD]:
        k.turn(p,[(2.76,5.61,'gun'),(2.67,6.013,'silver'),(2.57,6.074,'nickel'),
                  (2.36,6.074,'silver'),(2.26,5.967,'gun'),(2.24,5.69)],'gun',72)
    P=path((2.23,-15.18),((4.54,-16.29),(6.63,-14.75),(7.45,-13.07)),(7.04,-12.78),
            ((5.99,-14.1),(5.01,-14.33),(4.61,-13.88)),((3.97,-13.56),(2.61,-14.43),(2.23,-15.18)))[:-1]
    k.mill(P,5.64,.378,'nickel',.057,'silver')
    k.finish()

def jewel_spring(k):
    # The leaf clip locks in the two slots of the upper balance chaton.
    # It catches the edge of the cap stone, keeping its centre uncovered.
    for s in (-1,1):
        def at(pt):
            return shift(O,pt[0],s*pt[1],.21)
        L=path((-1.61,.115),((-1.554,.438),(-1.266,.643),(-.91,.558)),
               ((-.66,.519),(-.511,.764),(-.338,.872)),
               ((.046,1.117),(.731,1.301),(1.205,.748)),(1.469,.813),(1.53,.631),
               (1.127,.476),((.571,1.335),(.024,.799),(-.219,.685)),
               ((-.562,.532),(-.542,.298),(-.948,.341)),
               ((-1.191,.362),(-1.269,.276),(-1.298,.113)),n=14)
        k.mill([at(u) for u in L],16.035,.091,'honey',.027,'brightcut')
        k.bar(at((1.352,.642)),.327,.324,15.917,.139,.21+.37*s,'gun',.039,'silver')
        k.bar(at((1.37,.654)),.123,.36,16.076,.096,.21+.37*s,'brass',.024,'edge')
    k.bar(shift(O,-1.455,0,.21),.32,.31,16.031,.094,.21,'honey',.022,'brightcut')
    k.bar(shift(O,-1.455,0,.21),.151,.44,15.944,.217,.21,'blue',.035,'silver')

def satin(key):
    # A ground sunburst and a very light circular lapping on the steel wheels.
    # The two components retain separate roughness and optical directions.
    tree=M[key].node_tree
    bs=tree.nodes.get('Principled BSDF')
    link=tree.links.new
    def op(typ,x,y):
        n=tree.nodes.new('ShaderNode'+typ)
        n.location=(x,y)
        return n
    coord=op('TexCoord',-1673,1644)
    ang=op('SeparateXYZ',-1488,1724)
    link(coord.outputs['Object'],ang.inputs[0])
    az=op('Math',-1230,1809)
    az.operation='ARCTAN2'
    link(ang.outputs[1],az.inputs[0])
    link(ang.outputs[0],az.inputs[1])
    radial=op('VectorMath',-1214,1496)
    radial.operation='LENGTH'
    link(coord.outputs['Object'],radial.inputs[0])
    def source(X,Y,y):
        s=op('Math',-976,y)
        s.operation='MULTIPLY'
        link(az.outputs[0],s.inputs[0])
        s.inputs[1].default_value=X
        t=op('Math',-976,y-158)
        t.operation='MULTIPLY'
        link(radial.outputs[1],t.inputs[0])
        t.inputs[1].default_value=Y
        j=op('CombineXYZ',-747,y)
        link(s.outputs[0],j.inputs[0])
        link(t.outputs[0],j.inputs[1])
        n=op('TexNoise',-553,y)
        n.noise_dimensions='2D'
        link(j.outputs[0],n.inputs[0])
        n.inputs['Detail'].default_value=2.8
        n.inputs['Scale'].default_value=1.
        return n.outputs[0]
    bands=source(127,724,1950)
    rings=source(2,17563,1530)
    blend=op('MixRGB',-312,1777)
    blend.inputs[0].default_value=.342
    link(bands,blend.inputs[1])
    link(rings,blend.inputs[2])
    ramp=op('MapRange',-140,1602)
    for j,v in enumerate([.236,.77,.458,.127]):ramp.inputs[j+1].default_value=v
    link(blend.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],bs.inputs['Roughness'])
    b=op('Bump',28,1194)
    b.inputs['Distance'].default_value=.000014
    b.inputs['Strength'].default_value=.52
    link(blend.outputs[0],b.inputs['Height'])
    link(bs.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    link(b.outputs[0],bs.inputs['Normal'])
    mix=op('MixRGB',102,1823)
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=.82
    link(bs.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    link(blend.outputs[0],mix.inputs[2])
    link(mix.outputs[0],bs.inputs['Base Color'])

def oily_rims():
    # An oxidised rim marks the old limit of the oil. Fresh oil has climbed
    # one side of each cup. A long wipe on two settings ends in a bead.
    k=Part('Epaulements')
    rr=random.Random(SEED+644)
    items=[(O,1.734,10.938,1.77),((5.52,15.67),1.927,10.938,3.63),
       ((17.053,16.048),1.368,10.938,2.33),(THIRD,1.80,11.285,4.33),
       ((15.65,12.48),1.58,11.285,1.36),(FOURTH,2.17,11.555,-.22),
       (ESC,1.75,11.95,-1.73),(FORK,1.245,11.564,3.34),
       ((-19.72,-13.33),1.57,11.25,-1.8)]
    for i,(p,R,z,a) in enumerate(items):
        N=96
        for j in range(N+1):
            t=j/N
            phi=a+t*tau
            w=.07*(1+.38*sin(4*phi)+.203*cos(3*phi+i)+.15*cos(7*phi-i))
            w*=rr.uniform(.89,1.13)
            h=.07+.024*cos(phi-1)
            if j==N:w=wfirst
            if j==0:wfirst=w
            m='oil' if sin(phi+i)>.16 else 'well'
            v=len(k.v)
            for off,d in [(-.112,.08),(-.039,.593),(.007,.654),(.35*w,.373),(.767*w,.144),(w,-.14)]:
                k.v.append((*offset(p,R+off,phi),z+h*d))
            if j:
                for n,mat in enumerate(('well',m,'amber' if j>76 else m,m,'antique')):
                    k.face((v-6+n,v+n,v+1+n,v-5+n),mat,True)
        # Sediment, glittering metallic flakes and oil on the low side.
        for j in range(13):
            phi=a+rr.gauss(0,.537)
            q=offset(p,R+rr.uniform(.014,.142),phi)
            w=rr.uniform(.019,.069)
            k.disc(q,w,z-.002,w*.59,rr.choice(('well','oxide','copper','antique')),.01,8,'oil')
        if p in (ESC,(5.52,15.67),FOURTH):
            pts=[]
            for j in range(39):
                t=j/38
                pts.append((R-.05+1.263*t,.06*sin(3.94*t)-.09*t))
            for j,(u,v) in enumerate(pts):
                t=j/38
                width=.122*(1-t)**1.6*(1+.31*sin(t*11))+.074*math.exp(-((t-.93)*19)**2)
                h=.025*(1-t)+.057*math.exp(-((t-.94)*17)**2)
                start=len(k.v)
                for n in range(9):
                    b=n*pi/8
                    k.v.append((*shift(p,u,v-width*cos(b),a),z-.002+h*sin(b)))
                if j:
                    for n in range(8):
                        k.face((start-9+n,start+n,start+1+n,start-8+n),'oil' if n==0 or n==7 else 'essence',True)
            for j in range(3):
                q=shift(p,rr.uniform(.4,1.4)+R,rr.uniform(-.22,.22),a)
                w=rr.uniform(.04,.102)
                k.turn(q,[(w*1.12,z-.008),(w,z+.007),(.77*w,z+w*.47),(.417*w,z+w*.62),(.012*w,z+w*.71)],'essence',17)
    # Two little shouldered clamps on the third-wheel inset bushing.
    for n in range(2):
        a=1.071+pi*n
        p=offset(THIRD,1.453,a)
        k.disc(p,.289,11.285,.253,'copper',.046,30,'edge')
        driver(k,p,.224,11.488,'indigo' if n else 'storm',a+.54+.89*n,False,False)
    k.finish()

def residues():
    # Dust captured on the inner plate when last assembled. A few tiny
    # scraped curls and strands in the recesses are only seen between spokes.
    k=Part('Residus_de_polissage')
    rr=random.Random(SEED+7881)
    groups=[(5.57,4.55),(7.54,7.74),(14.402,-1.4),(17.3,7.35),
            (6.431,-2.77),(9.68,-5.14),(5.11,-12.64),(-13.42,-11.43),
            (-7.4,-13.53),(-13.73,-4.41)]
    def shard(p,z,w):
        a=rr.random()*tau
        outline=[shift(p,w*rr.uniform(.71,1.34)*cos(j*tau/6),w*rr.uniform(.33,.85)*sin(j*tau/6),a) for j in range(6)]
        k.mill(outline,z-.011,w*rr.uniform(.4,.957),rr.choice(['silk','oxide','well','brass','copper','gun']),.009)
    for n,p in enumerate(groups):
        for j in range(rr.randint(7,14)):
            q=shift(p,rr.gauss(0,.44),rr.gauss(0,.405))
            shard(q,5.716,rr.uniform(.03,.12))
        a=rr.random()*tau
        pts=[(*shift(p,t*.063,.19*sin(t*.243)+.024*sin(t*.93),a),
              5.721+.041*(1+sin(t*.37))) for t in range(rr.randint(12,24))]
        cord(k,pts,lambda t:.026*(1-.75*t),rr.choice(['silk','gun','copper']),5)
    # Flecks and fine batting caught near the shoulder of the setting.
    for n,(p,z,a) in enumerate([((12.569,4.381),11.285,-.628),((5.32,13.305),10.938,-1.6),
        ((15.746,-19.542),11.95,.427),((18.851,-3.962),11.555,-.812),
        ((-18.739,15.719),10.82,-.129),((-22.561,5.894),10.82,1.4),
        ((-12.202,-21.23),11.25,.781),((7.349,-17.542),11.95,-.851),
        ((10.28,20.078),10.938,-1.572)]):
        for j in range(rr.randrange(3,8)):
            q=shift(p,rr.gauss(0,.245),rr.gauss(0,.14),a)
            shard(q,z,rr.uniform(.021,.078))
        if n in (0,1,4,6,7):
            for j in range(1+(n%2)):
                pts=[(*shift(p,t*.075,.147*sin(t*.339+j*.206)+.014*cos(t*.829)+rr.gauss(0,.005),a),
                       z+.015+.067*sin(t*.234)**2) for t in range(14+j*6)]
                cord(k,pts,lambda t:.018*(1-.791*t),('silk','oxide','silk')[n%3],5)
    # Half-moon marks trail into a straight slip of the turnscrew.
    for x,y,r,z,a in (SCARS[j] for j in (0,1,2,3,4,6,8,10,11)):
        p=x,y
        u=offset(p,r*1.436,a)
        b=a+1.191
        for j in range(3):
            span=rr.uniform(.65,1.942)
            w=rr.uniform(.017,.049)
            pts=[shift(u,t*span,.089*t*t+.006*sin(6*t)+.042*j*(1-.7*t),b) for t in (i/11 for i in range(12))]
            k.cut(pts,z,w,'well','brightcut',.041)
    k.finish()

def burnish_wheel(k,R,r,z,num,arms,mat):
    # Concentric turning lines just inside the foot of the teeth,
    # interrupted where a gear was cleaned. One spoke carries the punch.
    rr=random.Random(SEED+num)
    top=z+.435
    for j in range(11):
        rad=rr.uniform(R+.092,r-2.87*r/num-.051)
        a=rr.uniform(0,tau)
        b=rr.uniform(.35,1.944)
        k.cut(arc(O,rad,a,a+b,55),top,rr.uniform(.009,.028),'antique',rr.choice(('edge','honey','copper')),.043)
    for j in range(arms):
        a=.3+tau*j/arms
        # Draw-filed sheen at the shoulder and a little taper to the centre.
        q=shift(O,R-.49,.137,a)
        if j==1:
            k.disc(q,.149,z+.389,.022,'well',.009,28,'edge')
            k.disc(q,.072,z+.408,.032,'copper',.014,18,'edge')
        length=R-1.921
        if length>1:
            s=.147*(-1)**j
            for m in range(2):
                pts=[shift(O,1.5+length*t,.113*t+s+.052*m+.043*sin(pi*t),a)
                     for t in (i/16 for i in range(17))]
                k.cut(pts,z+.397,.025 if m==0 else .017,'antique' if not m else mat,'honey',.015)
    for j in range(num):
        if rr.random()<.65:
            # Abrasions end short of the tip. Dark residue collects in the roots.
            phi=tau*j/num+({80:atan2(3.9,10.2),75:atan2(-8.5,4.8),64:atan2(-6.1,-6.5),
                  42:atan2(-3.19,10.13),38:atan2(3.19,-10.13)+pi/38}[num])
            m=r*2/num
            for l in range(rr.randint(1,3)):
                rr1=r+m*rr.uniform(-1.53,-.673)
                delta=rr.uniform(-.052,.052)
                k.cut([shift(O,rr1+(r+m*.531-rr1)*t,delta*(1-.534*t),phi) for t in (0,.24,.54,.86,1)],
                        top,rr.uniform(.008,.021),'antique','honey',.069)
    k.ring(O,.806,1.18,z+.47,.101,'copper',.027,52,'edge')
    k.ring(O,.844,1.005,z+.558,.039,'silver',.015,48,'gun')

def escape_finish(k):
    # A dry bright band interrupted by the index punch makes the silver
    # escape wheel legible even while it is at rest on one of the pallets.
    rr=random.Random(SEED+317)
    for j in range(9):
        r=4.392+j*.048
        a=rr.uniform(-pi,pi)
        k.cut(arc(O,r,a,a+rr.uniform(1.8,5.9),112),10.53,
              rr.uniform(.011,.032),'gun' if j!=2 else 'slot','nickel' if j%2 else 'silver',.064)
    for i in range(15):
        a=.17125+(i+.126)*tau/15
        pts=[offset(O,R,a+t) for R,t in [(4.47,0),(4.618,.003),(4.83,.001),(5.087,-.012),(5.503,-.013)]]
        k.cut(pts,10.53,.034,'gun','nickel',.029)
        k.cut(arc(O,4.947,a-.136,a+.021,11),10.53,.021,'steel','silver',.106)
        # Wiped metal on the impulse plane just behind the toe.
        ang=a+( .435-.126)*tau/15
        k.cut([offset(O,R,ang+u) for R,u in [(5.93,-.078),(5.938,-.058),(5.931,-.023),(5.925,-.014)]],
              10.53,.029,'gun','nickel',.117)
        if i in (0,5,10):
            q=offset(O,4.692,a)
            if i!=0:
                k.turn(q,[(.17,10.52,'gun'),(.143,10.551,'silver'),(.106,10.554,'well'),(.073,10.538,'slot'),(.002,10.537)],'gun',22)
    # Fitted copper plug and blue witness dot on one side only.
    q=offset(O,4.7,.38)
    k.ring(q,.125,.244,10.524,.048,'copper',.013,35,'edge')
    k.disc(q,.104,10.545,.028,'indigo',.009,24,'azure')
    k.cut(arc(O,4.486,.235,.486,18),10.54,.081,'gun','silver',.11)

def pallet_finish(k,c,a):
    # Narrow brass bed, shed shellac on the backs, and polished bevelled
    # transparent top. Leave the working faces completely clear.
    tr=lambda x,y:shift(c,x,y,a)
    k.bar(tr(-.437,0),.673,.864,10.595,.067,a,'gun',.019,'silver')
    k.bar(tr(-.45,.369),.494,.076,10.621,.107,a,'brass',.026,'edge')
    k.bar(tr(-.45,-.369),.494,.076,10.621,.107,a,'brass',.026,'edge')
    for y in (-.205,.205):
        q=tr(-.667,y)
        k.turn(q,[(.131,10.792,'oil'),(.121,10.833,'amber'),(.09,10.874,'essence'),(.015,10.902)],'amber',21)
    for i in range(4):
        y=.061*i-.081
        k.cut([tr(-.628,y-.07),tr(-.347,y-.038),tr(.543,y+.024)],10.826,.019,'wine','garnet',.042)
    k.bar(tr(.024,0),1.32,.51,10.826,.075,a,'rose',.029,'crystal')

def poise_detail(k):
    # Thin relief filings, slit sink marks, re-riveted bimetal and plugs.
    # Rotor work is paired by mass. The two repaired heads are different.
    rr=random.Random(714)
    for i in (0,1):
        a=.41+pi*i
        for n in range(2):
            r=10.232+.167*n
            k.cut(arc(O,r,a+.029,a+2.955,214),BZ+.77,.028,'gun','nickel',.951)
        for j in range(17):
            ang=a+rr.uniform(.05,2.717)
            r=rr.uniform(10.743,10.96)
            k.cut(arc(O,r,ang,ang+rr.uniform(.012,.232),16),BZ+.786,.024,'copper','honey',.057)
        for j in range(3):
            t=a+(.494,1.113,2.234)[j]
            q=offset(O,10.533,t)
            k.turn(q,[(.269,BZ+.75,'gun'),(.233,BZ+.832,'silver'),(.19,BZ+.842,'gun'),
                      (.138,BZ+.823,'well'),(.014,BZ+.804)],'gun',30)
            k.disc(q,.119,BZ+.812,.052,'blue' if i and j==1 else 'copper',.019,28,'edge')
        for j in range(3):
            ang=a+2.793+.037*j
            k.line(offset(O,10.16,ang),offset(O,10.464,ang+.011),BZ+.772,.051,'gun','nickel')
        # Lightened end of the balance arm and a hand-burnished contact.
        q=offset(O,8.62,a)
        k.turn(q,[(.293,BZ+.379,'edge'),(.235,BZ+.408,'antique'),(.179,BZ+.39,'well'),(.012,BZ+.389)],'brass',34)
        for t in (-.48,.48):
            k.cut(cubic(shift(O,7.126,t*.489,a),shift(O,8.57,t*.711,a),shift(O,9.814,t*.543,a),
                  shift(O,9.992,t*1.469,a),19),BZ+.384,.071,'antique','brightcut',.024)
    # The old poise correction is captive under the blued half-link.
    for j in range(9):
        t=.677+j*.0171
        k.cut([offset(O,R,t+.029*(R-10.56)) for R in (10.288,10.451,10.533,10.815)],BZ+.887,.026,'spring','nickel',.093)

def regulator_detail(k):
    # Chased stem, arrowhead, and short file marks. The temper has been
    # ground off the ridge of the index. The stud block has a split collet.
    a=pi-.041
    for s in (-1,1):
        k.cut([shift(O,x,y*s,a) for x,y in [(3.82,.058),(4.822,.121),(5.824,.182),(6.51,.165),(8.96,.084)]],
              15.827,.037,'spring','azure',.019)
        k.cut([shift(O,x,y*s,a) for x,y in [(1.725,.832),(2.11,.348),(2.413,.243),(2.884,.117)]],
              15.739,.039,'gun','silver',.041)
    k.bar((-8.44,.51),.432,.367,15.585,.219,-.03,'steel',.048,'silver')
    for j in range(4):
        k.disc((-8.44,0),.238,.633+j*.094,.065,'gun',.019,30,'silver',axis=(pi/2,15.702))
    for s in (-1,1):
        alpha=s*1.077+.186
        for n in range(4):
            k.cut(arc(O,1.721+.055*n,alpha-.24,alpha+.148,17),15.74,.025,'gun','nickel')
    # The spring stud is clamped in a circular recess on the fixed arm.
    c=offset(O,8.2,ANCHOR)
    k.turn(c,[(.965,15.174,'gun'),(.924,15.232,'silver'),(.796,15.245,'gun'),(.664,15.22,'copper'),
              (.561,15.174)],'gun',62)
    k.grooves(c,.836,15.241,2,.054,'gun',57)
    k.disc(offset(O,7.152,ANCHOR+.009),.156,15.173,.067,'copper',.022,23,'edge')
    for q in (-1,1):
        p=offset(O,2.039,.11+q*1.526)
        for n in range(3):
            t=q*1.5+n*.41
            k.cut(arc(p,.446,t,t+.303,12),15.846,.021,'antique','brightcut',.036)

def tissue_spares():
    # Folded watch paper in the narrow margin below the chain. The wheel,
    # its damaged cock and the fixing screws came out together.
    metal('papier',(.487,.401,.286),.724,.02,1.03,1.32)
    metal('fibres',(.617,.55,.434),.744,.034,.78,1.82)
    rng=random.Random(SEED+412)
    center=(-42.68,-15.38)
    axis=-.133
    def place(u,v):return shift(center,u,v,axis)
    k=Part('Papier_de_soie',parent=CASE)
    nx,ny=59,83
    motion=[]
    for j in range(ny):
        for i in range(nx):
            u=i/(nx-1)
            v=j/(ny-1)
            x=(u-.5)*14.86
            y=(v-.5)*20.32
            edge=(abs(u-.5)*2)**18+(abs(v-.5)*2)**19
            x+=edge*(rng.random()-.5)*.318
            y+=edge*(rng.random()-.5)*.516
            ridge=math.exp(-((x-.158*y+4.968)/.46)**2)
            pinch=max(0,(-x+y-9.94)*.147)**2
            ht=.129+.014*sin(x*3.648+sin(y*.677))+.027*ridge+.006*sin(y*5+x)
            ht+=.22*edge*(.616+.26*sin(x*2+y)+.20*cos(x-y))+.945*pinch
            k.v.append((*place(x,y),ht))
            motion.append(pinch)
            v=len(k.v)-1
            if i and j:k.face((v-nx-1,v-nx,v,v-1),'papier',True)
    # Thin return on all four torn edges.
    outline=list(range(nx))+list(range(nx*2-1,nx*ny,nx))+list(range(nx*ny-2,nx*(ny-1)-1,-1))+list(range(nx*(ny-2),0,-nx))
    n=len(k.v)
    k.v.extend((x,y,z-.067) for x,y,z in k.v[:n])
    motion+=motion[:]
    for j in range(1,ny):
        for i in range(1,nx):
            v=j*nx+i+n
            k.face((v-1,v,v-nx,v-nx-1),'papier',True)
    for i,m in enumerate(outline):
        q=outline[i-1]
        k.face((q,m,m+n,q+n),'fibres')
    ob=k.finish()
    ob.shape_key_add(name='HEART_Tissu')
    ob.data.shape_keys.name='HEART_Papier'
    tip=ob.shape_key_add(name='HEART_Coin')
    for pt,amount in zip(tip.data,motion):
        pt.co.z+=amount*.000716
        pt.co.y-=amount*.000232
    for frame,value in [(1,.14),(24,.36),(31,.142),(41,.839),(51,.566),(68,.21),(79,.292),(96,.088),(120,.193)]:
        tip.value=value
        tip.keyframe_insert('value',frame=frame)
    k=Part('Roue_deposee',place(.31,3.927),CASE)
    toothring(k,O,4.305,.114,.409,36,'brass','edge',.017,'train',3.518)
    for i in range(5):
        spoke(k,3.689,.839,.118,.378,.219+i*tau/5,.468,'brass',bend=.134)
    k.ring(O,.341,1.082,.119,.466,'copper',.056,52,'edge')
    k.ring(O,.241,.722,.437,.401,'gun',.054,37,'silver')
    k.grooves(O,3.607,.523,2,.139,'copper',104)
    k.finish()
    k=Part('Coq_de_rechange',place(-.693,-3.46),CASE)
    L=path((-5.462,-.591),((-4.543,-1.93),(-3.213,-2.121),(-1.714,-1.159)),
           ((.075,-.159),(3.36,-2.168),(4.824,-.965)),((6.027,.073),(4.601,1.82),(3.446,1.31)),
           ((.955,.408),(-.631,.938),(-2.377,1.466)),((-4.153,2.26),(-6.422,1.137),(-5.462,-.591)),n=21)[:-1]
    P=[shift(O,x,y,-.276) for x,y in L]
    k.mill(P,.121,.842,'steel',.074,'silver')
    k.top(.963)
    for x,y,r in [(-3.892,.033,.796),(3.83,.07,.581)]:
        q=shift(O,x,y,-.276)
        k.drill(q,r,.963,.772)
        k.disc(q,r*.854,.147,.083,'well',.013,48)
        k.grooves(q,r+.077,.963,2,.106,'gun',48)
    vine(k,(-.174,-.054),1.538,-.225,.963,False,True,'silver','gun')
    k.finish()
    for ii,(x,y,t,r) in enumerate([(-4.93,-7.57,1.872,.911),(4.753,-.69,2.183,.767),(-5.335,.79,-.862,.591)]):
        k=Part('Vis_sur_papier',place(x,y),CASE)
        driver(k,O,r,0,['plum','storm','blue'][ii],1.248+ii*.421,ii==1,False)
        k.disc(O,r*.921,-r*.315,r*.377,'gun',.05,34,'silver')
        k.disc(O,r*.433,-2.31*r,2.112*r,'steel',.053,34,'silver')
        cord(k,[(*offset(O,r*.421,tau*j/18),(-2.245+j*.193/18)*r) for j in range(18*10)],.054*r,'silver',6)
        ob=k.finish()
        ob.rotation_euler=(0,pi/2-.196,t)
        ob.location.z=.001*(r*1.018+.118)
    k=Part('Bagues_sur_papier',parent=CASE)
    for j in range(2):
        p=place(3.701+j*.615,-7.425-j*.709)
        k.ring(p,.464,.862,.135+.156*j,.164,'steel' if j else 'honey',.033,38,'edge')
    for i in range(24):
        x,y=rng.uniform(-5.44,5.61),rng.uniform(-7.85,8.18)
        if y>-.276*x-5.24 and y<.63:continue
        k.disc(place(x,y),rng.uniform(.028,.142),.123,.048,rng.choice(['oxide','copper','steel']),.019,8)
    k.finish()

def worn_silver():
    k=Part('Frottements',(63,0),CASE)
    rr=random.Random(9236)
    # Edge scuffing favours the side opposite the pivot. Some lines have
    # been buffed down almost to invisibility.
    for j in range(74):
        r=rr.uniform(5.1,25.81)
        a=rr.uniform(0,tau)
        pts=[offset(O,r+rr.uniform(-.009,.009)+.103*sin(i*.081),a+.0041*i) for i in range(rr.randrange(17,66))]
        k.cut(pts,1.69,rr.uniform(.014,.069),'steel','nickel',.059)
    for j in range(38):
        a=rr.gauss(2.81,.662)
        r=rr.uniform(28.97,29.665)
        k.cut(arc(O,r,a,a+rr.uniform(.01,.088),16),4.19,rr.uniform(.02,.064),'gun','silver',.048)
    k.finish()
    k=Part('Oxydes_de_charniere',parent=CASE)
    for i in range(3):
        a=pi/2
        for j in range(7):
            v=-7.124+4.94*i+rr.uniform(.062,4.275)
            k.turn((31.45,0),[(1.51,v-.033,'gun'),(1.534,v,'nickel'),(1.519,v+.029)],'steel',18,
                   (1.04,2.676),axis=(a,4.8))
    k.finish()

def loose_hands():
    # A blued moon hand and the shorter hour hand slipped off the cannon
    # pinion. Both lie in the bend of the chain, clear of the movement.
    for i,p,a,le,r in [(0,(-15.13,39.674),3.818,20.02,1.297),
                       (1,(-25.17,43.061),4.032,14.79,1.479)]:
        k=Part('Aiguille_des_minutes' if i==0 else 'Aiguille_des_heures',p,CASE)
        m='storm' if i==0 else 'blue'
        h=.229+i*.048
        d=.102+i*.098
        end=le-(4.13 if not i else 3.167)
        q=(end,0)
        # Turned eye swaged over a tubular brass collar.
        k.ring(O,.641+.193*i,1.008+.259*i,.002,h+.137,'copper',.024,96,'edge')
        k.ring(O,.998+.242*i,1.326+.307*i,.009,h,m,.062,102,'azure')
        k.ring(O,.744+.19*i,.935+.19*i,h+.094,.083,'steel',.024,76,'silver')
        # The hand tapers from the shoulder to the pierced moon.
        P=path((1.075+i*.317,-.514),((1.58,-.281),(end-1.99,-d),(end-r+.113,-d-.044)),
               (end-r+.113,d+.044),((end-2.47,d),(1.54,.282),(1.075+i*.317,.514)),n=20)
        k.mill(P,.004,h,m,.052,'polish')
        k.cut([(1.396+.183*i,0),(.41*end,.014),(.76*end,.021),(end-r,0)],h+.004,.058,'blue','azure')
        # Off-centre piercing instead of a concentric ring.
        n=86
        start=len(k.v)
        for c,R,z in [(q,r-.034,.003),(q,r,.057),(q,r,h-.044),(q,r-.064,h+.004),
                 ((end-.161,0),.718*r,h+.004),((end-.161,0),.667*r,h-.038),
                 ((end-.161,0),.667*r,.003),(q,r-.034,.003)]:
            v=len(k.v)
            k.v.extend((*offset(c,R,j*tau/n),z) for j in range(n))
            if v>start:k.strip(v-n,v,n,'polish' if z in (h-.038,h+.004) and c!=q else m)
        k.mill([(end+r-.131,-d*1.394),(le-.327,-.078),(le,.009),(le-.456,.081),(end+r-.131,d*1.394)],
               .002,h,m,.05,'azure')
        for j in range(4):
            k.cut(arc(q,r-.124,j*1.145,j*1.145+.87,19),h+.006,.025,'gun','silver')
        for j in range(7):
            t=.331*j
            k.cut(arc(O,1.162+i*.349,t,t+.232,9),h+.009,.019,'gun','steel',.041)
        for j in range(4):
            k.cut([(1.406+i*.242,.255-.022*j),(1.713+i*.344,.147-.021*j),(2.283+i*.212,.053-.021*j)],
                  h+.004,.018,'gun','nickel',.024)
        o=k.finish()
        o.rotation_euler.z=a

def crown_work():
    # The seat and polished retaining washer above the ratchet have
    # picked up screwdriver slips and shallow concentric lapping marks.
    rr=random.Random(SEED+513)
    for j,p in enumerate((BARREL,WIND)):
        k=Part('Portee_de_rochet',p)
        for n in range(2):
            R=1.647+.471*n
            k.turn(O,[(R+.039,12.022,'steel'),(R+.018,12.049,'silver'),(R,12.051,'gun'),
                      (R-.023,12.025)],'gun',124)
        for n in range(13):
            R=rr.uniform(1.748,2.052)
            a=rr.random()*tau
            k.cut(arc(O,R,a,a+rr.uniform(.33,2.73),44),12.025,rr.uniform(.009,.024),'slot','steel')
        for n in range(3):
            a=1.787+j*.843+n*2.0944
            # Nick of a forked key in the retaining collar.
            q=offset(O,1.878,a)
            k.turn(q,[(.126,12.019,'steel'),(.112,12.047,'silver'),(.081,12.052,'slot'),(.048,12.032,'well'),
                     (.003,12.03)],'gun',20)
        for n in range(11):
            a=rr.choice((1.146,4.392,2.859))+rr.uniform(-.169,.134)
            pts=[offset(O,1.573+t*.071,a+.004*t+.001*t*t) for t in range(8)]
            k.cut(pts,12.026,rr.uniform(.013,.045),'well','steel')
        k.finish()

def silver_oxide(img):
    # The silver case carries its own patina and a partly erased print.
    # Keep impressions of the pierced plate off the inside of the cover.
    import numpy as np
    rnd=np.random.default_rng(SEED+716)
    n=MASK_RES
    f=n/64
    v=(np.arange(n,dtype=np.float32)+.5)/f-32.
    x,y=v[None,:],v[:,None]
    a=np.arctan2(y,x)
    d=np.hypot(x,y)
    b=np.empty((n,n,4),np.float32)
    img.pixels.foreach_get(b.ravel())
    ox=np.clip(.56*np.exp(-abs(d-28.54)*3.9)+.37*np.exp(-abs(d-26.614)*4.84)
         +.48*np.exp(-abs(d-30.36)*5.14)+.14*np.exp(-abs(d-22.14)*1.86),0,1)
    layer=rnd.uniform(-.22,.28,(n,n)).astype(np.float32)+.71+.42*np.cos(12*a)+.166*np.cos(41*a+np.sin(4*d))
    b[:,:,0]=ox*layer+np.minimum(b[:,:,0],.13)*.51
    b[:,:,1]=.11*np.cos(d*1.513+np.cos(2*a)*.513)**4
    for u,w,t in [(-11,5,.303),(17,-13,1.11),(-22.61,-9,.641),(4.27,3.393,-.331)]:
        dx=(x-u)*cos(t)+(y-w)*sin(t)
        dy=(y-w)*cos(t)-(x-u)*sin(t)
        env=np.maximum(0,1-dx*dx/31-dy*dy/13)
        b[:,:,1]+=.46*env*layer*np.clip(np.cos(np.hypot(.762*dx,dy+5.386)*19.23+np.cos(dx+.617*dy)),0,1)
    pat=bpy.data.images.new(PREFIX+'Sulfure',width=n,height=n,alpha=True)
    pat.colorspace_settings.name='Non-Color'
    pat.pixels.foreach_set(np.clip(b,0,1).ravel())
    pat.update()
    pat.pack()
    return pat

def setting_yoke():
    # Sliding work under the bridge, seen between the crown wheel and the
    # copper setting wheel. Stem axis passes through the pendant.
    k=Part('Bascule')
    c=(.789,21.483)
    P=path((-3.412,23.218),((-1.991,23.624),(-.307,23.523),(.899,22.935)),
           ((1.598,22.629),(2.43,22.197),(2.141,21.022)),
           ((2.012,20.548),(.765,20.24),(.376,19.925)),
           ((-.788,18.97),(-.241,17.454),(-.416,16.37)),
           (-1.019,16.071),((-1.735,18.122),(-1.635,19.477),(-.91,20.975)),
           ((-.529,21.528),(-1.763,22.469),(-3.545,22.443)),n=16)
    k.mill(P,8.272,.756,'nickel',.093,'silver')
    k.disc(c,.427,5.711,2.801,'gun',.037,32,'silver')
    k.ring(c,.471,.94,9.011,.121,'honey',.039,58,'edge')
    driver(k,c,.55,9.118,'indigo',-.406,False,False)
    k.cut(cubic((-2.84,22.888),(-1.724,22.974),(-.826,22.758),(.226,22.277),23),9.029,.036,'gun','silver')
    k.disc((-.758,17.913),.567,7.278,1.066,'brass',.058,48,'edge')
    pin(k,(-.758,17.913),9.023,.241)
    k.ring((5.52,15.67),5.742,6.162,7.764,.388,'brass',.051,86,'edge',(2.139,3.778))
    k.finish()
