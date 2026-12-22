"""The last drops | back kitchen and cold side of the pass.
Metres. build() lists the assemblies in creation order. B.place() changes the
local transform for subsequent mesh primitives. B.flush() links the full batch
and resets the local transform. The third component of B.place()'s position
is usually an absolute shelf height or Z = TOP_Z. Use separate batches for
moving parts. The per-assembly seed offsets keep edits from changing the rest
of the dressing. No operators, modifiers, external data, lights or drivers.
"""
import bpy, base, random, math
from math import sin,cos,pi,tau,sqrt
from mathutils import Vector as V, Matrix
from base import RACK_X,RACK_Y,SHELF_Z,PLANK,FAN_CENTER,FAN_R,TOP_Z,CASE_BOX,GOODS_X,COUNTER_Y
SEED=45629
NESTS=14
GREENS=8
ROASTS=4
TRAYS=3
POTS=5
CRUETS=4
STICK_COUNTS=(19,16,18)
COINS=19
TICKETS=13
PRICES=6
STACKS=(7,5,6,8,4,7,5,6)
BOTTLES=(5,4,3,6)
TINS=(4,3,4,3)
JARS=(5,4,5)
PARCELS=9
DRIED=6
THERMOSES=4
BASKETS=7
CAGE=40
CAGE_CLIPS=12
CLAMPS=14
CRUMBS=165
DROPS=83
SPILLS=15
GREASE=6
FALLEN=3
TEA_CUPS=8
SPOONS_IN_MUG=5
SIDE_COINS=7
RAIN_BEADS=126

R=random.Random(SEED)
u=R.uniform
choice=R.choice
O=(0,0,0)
Z=TOP_Z
left=CASE_BOX[0][0]+.094
right=CASE_BOX[1][0]-.006
front=CASE_BOX[0][1]+.012
back=CASE_BOX[1][1]-.006
C=(left+right)/2
D=(front+back)/2
W=right-left
H=CASE_BOX[1][2]-.008
depth=back-front
M={}

def build():
    global col
    M.clear()
    B.__init__()
    R.seed(SEED)
    col=bpy.data.collections.new('GOODS')
    bpy.context.scene.collection.children.link(col)
    palette()
    cabinet()
    roasts()
    trays()
    fan()
    reuses()
    pantry()
    dried()
    cloths()
    counter()
    orders()
    price_strips()
    case_hardware()
    case_glass()
    tray_pickles()
    alarm_clock()
    transistor()
    wrapped_dry_goods()
    ledger()
    wiping_rag()
    pickle_plate()
    caddy_nicks()
    reserve_stock()
    fresh_details()
    meat_finish()
    cold_cuts()
    fat_pan()
    shelf_life()
    glass_flies()
    last_serving()
    tea_spill()
    order_tin()

def rot(a,axis='Z'): return Matrix.Rotation(a,3,axis)

def mat(name,rgb,rough=.34,metal=0,scale=0,amp=.32,bump=.00025,coat=0,sss=0):
    m=bpy.data.materials.new('GOODS_'+name)
    M[name]=m
    m.diffuse_color=(*rgb,1)
    m.use_nodes=True
    t=m.node_tree
    n=t.nodes.new
    L=t.links.new
    p=t.nodes.get('Principled BSDF')
    def put(k,v): p.inputs[k].default_value=v
    put('Base Color',(*rgb,1))
    put('Roughness',rough)
    put('Metallic',metal)
    put('Coat Weight',coat)
    put('Coat Roughness',.145)
    if sss:
        put('Subsurface Weight',sss)
        put('Subsurface Scale',.002)
    if scale:
        tex=n('ShaderNodeTexCoord')
        noise=n('ShaderNodeTexNoise')
        L(tex.outputs['Object'],noise.inputs[0])
        noise.inputs['Scale'].default_value=scale
        noise.inputs['Detail'].default_value=4
        noise.inputs['Roughness'].default_value=.64
        ramp=n('ShaderNodeValToRGB')
        for k,e in enumerate(ramp.color_ramp.elements):
            e.position=.31+.36*k
            e.color=tuple(min(.95,c*(1+amp*(2*k-1))) for c in rgb)+(1,)
        L(noise.outputs[0],ramp.inputs[0])
        L(ramp.outputs[0],p.inputs['Base Color'])
        rr=n('ShaderNodeMapRange')
        rr.inputs[1].default_value=.26
        rr.inputs[2].default_value=.73
        rr.inputs[3].default_value=max(.058,rough-.14)
        rr.inputs[4].default_value=rough+.16
        L(noise.outputs[0],rr.inputs[0])
        L(rr.outputs[0],p.inputs['Roughness'])
        if bump:
            b=n('ShaderNodeBump')
            b.inputs['Strength'].default_value=.48
            b.inputs['Distance'].default_value=bump
            L(noise.outputs[0],b.inputs['Height'])
            for k in ['Normal','Coat Normal']: L(b.outputs[0],p.inputs[k])
    return m

def palette():
    for key,rgb,rough,metal,scale in [
      ('tin',(.44,.435,.395),.285,.81,46),('zinc',(.255,.284,.287),.355,.72,25),
      ('steel',(.56,.54,.486),.20,.9,106),('wire',(.158,.126,.084),.36,.83,67),
      ('brass',(.56,.285,.093),.29,.77,62),('iron',(.05,.043,.04),.38,.68,40),
      ('wood',(.165,.059,.021),.48,0,30),('bamboo',(.52,.29,.103),.47,0,78),
      ('tea',(.173,.052,.008),.095,0,41),('soy',(.04,.013,.007),.19,.13,33),
      ('bottle',(.017,.064,.032),.145,.18,38),('amber',(.12,.039,.008),.18,.24,26),
      ('ink',(.027,.019,.016),.59,0,0),('clay',(.265,.065,.024),.45,0,35),
      ('sea',(.056,.232,.18),.26,.19,28),('sage',(.25,.403,.318),.30,.21,27),
      ('red',(.54,.033,.018),.32,.16,52),('maroon',(.22,.016,.016),.29,.22,33),
      ('cobalt',(.02,.071,.201),.215,0,0),('mustard',(.73,.379,.051),.46,0,30),
      ('paper',(.77,.625,.407),.67,0,61),('buff',(.454,.26,.105),.64,0,39),
      ('rose',(.77,.30,.221),.63,0,36),('parcel',(.385,.23,.118),.76,0,74),
      ('ivory',(.72,.709,.585),.235,0,68),('celadon',(.49,.575,.483),.21,0,54),
      ('milk',(.728,.77,.73),.205,0,64),('rope',(.24,.125,.048),.58,0,86)]:
        mat(key,rgb,rough,metal,scale,.10 if key in ('ivory','milk','celadon') else .32,
            .00005 if rough<.28 else .00031)
    mat('roast',(.33,.048,.009),.36,0,26,.86,.0039,.54,.28)
    mat('lacquer',(.477,.084,.012),.33,0,41,.84,.0026,.51,.23)
    mat('burn',(.071,.016,.005),.42,0,91,.82,.002,.25)
    mat('egg',(.756,.48,.162),.43,0,92,.21,.00041,.12,.27)
    mat('noodle',(.807,.637,.344),.41,0,59,.19,.00047,.11,.38)
    mat('green',(.053,.219,.021),.37,0,54,.72,.0013,.25,.23)
    mat('choy',(.142,.358,.028),.34,0,49,.61,.001,.24,.32)
    mat('rib',(.46,.635,.188),.33,0,78,.42,.00065,.19,.34)
    mat('soup',(.55,.238,.038),.102,0,92,.49,.00045,.57)
    mat('chili',(.57,.045,.007),.38,0,158,.83,.002,.46)
    mat('water',(.284,.268,.209),.085,.51)
    m=mat('glass',(.84,.91,.858),.075,1,18,.1,.000042)
    t=m.node_tree
    mix=t.nodes.new('ShaderNodeMixShader')
    tr=t.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.994,.992,.982,1)
    mix.inputs[0].default_value=.032
    t.links.new(tr.outputs[0],mix.inputs[1])
    t.links.new(t.nodes.get('Principled BSDF').outputs[0],mix.inputs[2])
    t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs[0])

class Batch:
    def __init__(self):
        self.v=[]; self.f=[]; self.m=[]; self.s=[]; self.slots={}
        self.place()
    def place(self,p=O,r=None): self.p=V(p); self.r=r
    def geo(self,vs,fs,m,s=True):
        i=len(self.v)
        if self.r is None: self.v.extend([self.p+V(v) for v in vs])
        else: self.v.extend([self.p+self.r@V(v) for v in vs])
        self.f.extend(tuple(i+k for k in face) for face in fs)
        self.s.extend([s]*len(fs))
        if isinstance(m,str): self.m.extend([self.slots.setdefault(m,len(self.slots))]*len(fs))
        else: self.m.extend(self.slots.setdefault(a,len(self.slots)) for a in m)
    def flush(self,name,p=O,parent=None):
        me=bpy.data.meshes.new('GOODS_'+name)
        me.from_pydata(self.v,[],self.f)
        for a in self.slots: me.materials.append(M[a])
        me.polygons.foreach_set('material_index',self.m)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        ob=bpy.data.objects.new(me.name,me)
        col.objects.link(ob)
        if parent: ob.parent=parent
        ob.location=p
        self.__init__()
        return ob
B=Batch()

def grid(rows,m,closed=True,cap=False,s=True):
    n=len(rows[0]); l=len(rows)
    fs=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(l-1) for j in range(n if closed else n-1)]
    if cap: fs += [tuple(reversed(range(n))),tuple(range(n*(l-1),n*l))]
    if type(m) in (list,tuple):
        m=[a for a in m for _ in range(n if closed else n-1)]+([m[0],m[-1]] if cap else [])
    B.geo([v for row in rows for v in row],fs,m,s)

def box(p,d,m,b=0,r=None):
    x,y,z=(k*.5 for k in d)
    def row(a,h):
        return [(sx*(x-a),sy*(y-a),h) for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    rows=[row(0,-z),row(0,z)]
    if b:
        b=min(b,x*.85,y*.85,z*.85)
        rows=[]
        for h,j in [(-z,b),(-z+b,0),(z-b,0),(z,b)]:
            vs=[]
            for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                pair=[(sx*(x-j),sy*(y-b-j*.42),h),(sx*(x-b-j*.42),sy*(y-j),h)]
                vs.extend(pair if sx*sy>0 else pair[::-1])
            rows.append(vs)
    grid([[V(p)+(r@V(v) if r else V(v)) for v in row] for row in rows],m,True,True,False)

def circle(n): return [(cos(j*tau/n),sin(j*tau/n)) for j in range(n)]

def turn(p,profile,m,n=24,cap=True,r=None,sy=1):
    q=circle(n)
    rows=[]
    for a,h in profile:
        if r: rows.append([V(p)+r@V((a*x,sy*a*y,h)) for x,y in q])
        else: rows.append([(p[0]+a*x,p[1]+sy*a*y,p[2]+h) for x,y in q])
    grid(rows,m,True,cap)

def can(p,a,h,m,n=20,b=.001,r=None):
    turn(p,[(a-b,0),(a,b),(a,h-b),(a-b,h)],m,n,True,r)

def oval(p,d,m,n=10,l=5,r=None):
    a,b,c=d
    turn(p,[(a*max(.025,sin(pi*i/l)),-c*cos(pi*i/l)) for i in range(l+1)],m,n,True,r,b/a)

def tube(points,radius,m,n=6,cap=True):
    q=circle(n)
    rows=[]
    ps=list(map(V,points))
    ref=V((0,0,1))
    for i,p in enumerate(ps):
        t=(ps[min(i+1,len(ps)-1)]-ps[max(i-1,0)]).normalized()
        a=t.cross(ref)
        if a.length<.00001: a=t.cross(V((1,0,0)))
        a.normalize()
        ref=a.cross(t)
        r=radius if isinstance(radius,(int,float)) else radius[i]
        rows.append([p+(r*x)*a-(r*y)*ref for x,y in q])
    grid(rows,m,True,cap)

def hoop(p,a,r,m,n=24,axis='Z',k=5):
    x,y,z=p
    tube([(x+a*i,y+a*j,z) if axis=='Z' else (x+a*i,y,z+a*j) for i,j in circle(n)+[(1,0)]],r,m,k,False)

def pin(p,r,m):
    x,y,z=p
    can((x,y+.001,z),r,r*.62,m,10,r*.16,rot(pi/2,'X'))

def action(ob,axis,keys,linear=False):
    for f,v in keys:
        ob.rotation_euler[axis]=v
        ob.keyframe_insert(data_path='rotation_euler',index=axis,frame=f)
    ac=ob.animation_data.action
    ac.name=ob.name+'_action'
    if linear:
        for fc in ac.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'

def cabinet():
    for x in (left+.016,right-.016):
        for y in (front+.016,back-.016):
            box((x,y,(Z+H)/2),(.029,.03,H-Z),'zinc',.002)
            box((x,y-.014,(Z+H)/2),(.023,.005,H-Z-.03),'tin',.001)
            for z in (Z+.024,H-.026):
                box((x,y,z),(.032,.032,.04),'sea',.002)
                pin((x,y-.016,z),.004,'brass')
    for z in [Z+.024,H-.018]:
        for y in [front+.014,back-.014]:
            box((C,y,z),(W-.04,.024,.034),'tin',.002)
            box((C,y-.012,z-.009),(W-.062,.003,.004),'wire',.0008)
        for x in (left+.013,right-.013):
            box((x,D,z),(.024,depth-.03,.036),'zinc',.002)
    box((C,D,Z+.026),(W-.012,depth-.015,.025),'tin',.002)
    box((C,D,H-.011),(W-.028,depth-.028,.004),'glass')
    for x in (left+.014,right-.014):
        box((x,D,(H+Z)/2),(.003,depth-.035,H-Z-.066),'glass')
    for y in (front+.015,back-.018):
        box((C,y,(H+Z)/2),(W-.044,.003,H-Z-.065),'glass')
    tube([(left+.014,-2.033,H-.054),(right-.014,-2.033,H-.054)],.008,'steel',12)
    B.flush('cabinet')

def roast_materials():
    mat('ham',(.776,.335,.217),.42,0,157,.53,.00056,.23)
    mat('albumen',(.88,.789,.548),.32,0,81,.14,.0004,.18)
    # Colour breaks on two different lengths, fat just catching on the blisters.
    mat('duck',(.532,.119,.021),.325,0,22,.80,.0026,.49,.31)
    mat('crackle',(.48,.187,.038),.405,0,138,.82,.0029,.29,.28)
    mat('fat',(.791,.463,.196),.38,0,59,.44,.0019,.29,.49)
    mat('loin',(.522,.204,.102),.42,0,83,.61,.0017,.22,.38)
    mat('rededge',(.318,.024,.008),.329,0,63,.80,.0027,.54,.24)
    mat('honey',(.623,.172,.012),.29,0,63,.69,.0018,.58,.32)
    for m in ('roast','duck','lacquer','rededge','burn','crackle'):
        t=M[m].node_tree
        p=t.nodes.get('Principled BSDF')
        n=t.nodes.new
        L=t.links.new
        pebbles=n('ShaderNodeTexVoronoi')
        pebbles.inputs['Scale'].default_value=255 if m!='crackle' else 151
        L(n('ShaderNodeTexCoord').outputs['Object'],pebbles.inputs[0])
        bumps=n('ShaderNodeBump')
        bumps.inputs['Distance'].default_value=.00062
        bumps.inputs['Strength'].default_value=.36
        L(pebbles.outputs[0],bumps.inputs['Height'])
        L(p.inputs['Normal'].links[0].from_socket,bumps.inputs['Normal'])
        L(bumps.outputs[0],p.inputs['Normal'])
        L(bumps.outputs[0],p.inputs['Coat Normal'])

def hook(x,y,z,offset):
    tube([(x,y+.016,z-.007),(x,y+.016,z+.005),(x,y+.01,z+.011),(x,y,z+.014),(x,y-.01,z+.01),(x,y-.014,z+.003),(x,y-.012,z-.018),(x+offset,y-.01,z-.04),(x+offset,y+.006,z-.076),(x+offset,y+.022,z-.079),(x+offset,y+.028,z-.056)],.0031,'steel',9)
    for i in [-1,1]:
        can((x+i*.018,y,z),.0093,.004,'brass',14,.0007,rot(pi*.5,'Y'))

def roast_surface(sections,m,n=20,jitter=.035,expo=1,split=False):
    # Cross sections in ascending Z, each with centre, transverse radii and rind colour.
    phase=u(0,6)
    rows=[]
    for k,(z,x,y,a,b) in enumerate(sections):
        row=[]
        for i,(dx,dy) in enumerate(circle(n)):
            f=1+jitter*(u(-1,1)+.81*cos(5*tau*i/n+phase+.42*k)+.4*sin(13*tau*i/n+phase+.27*k))
            row.append((x+a*f*math.copysign(abs(dx)**expo,dx),y+b*f*math.copysign(abs(dy)**expo,dy),z+u(-1,1)*jitter*.039))
        rows.append(row)
    if not split:
        grid(rows,m,True,True)
        return
    # A duck sold by the half. Cut the breast longitudinally, build up the
    # rind, yellow fat, lean muscle and the hollows under the exposed ribs.
    skin=[row[n//4:3*n//4+1] for row in rows]
    grid(skin,m,False)
    faces=[]
    for i,row in enumerate(skin):
        a,b=V(row[-1]),V(row[0])
        surface=[]
        for f,t in enumerate([0,.048,.126,.27,.35,.41,.52,.68,.77,.86,.93,.979,1]):
            p=a.lerp(b,t)
            if f not in (0,12):
                p.x+=.0032*sin(2.5*i+.7*f)+.0019*cos(4*f)-(.008 if 5<=f<=8 else 0)
                p.z+=.003*sin(f*1.8+i)
                p.y+=.0018*sin(i*7+f)
            surface.append(p)
        faces.append(surface)
    for j,band in enumerate(['honey','fat','ham','ham','loin','roast','burn','roast','loin','ham','fat','rededge']):
        grid([row[j:j+2] for row in faces],band,False)
    for i in (0,-1):
        side=skin[i]+faces[i][1:-1]
        B.geo(side,[tuple(range(len(side)))[::(-1 if not i else 1)]],'burn',False)
    for i in range(4,10):
        path=[faces[i][9]+V((.002,0,0)),faces[i][8]+V((.006,.001,-.003)),faces[i][7]+V((.008,0,-.007)),faces[i][6]+V((.008,-.002,-.008)),faces[i][5]+V((.005,0,-.013))]
        if i%3==0:path=path[:-1]
        tube(path,[.0038,.003,.0026,.002,.0012][:len(path)],'fat' if i%3 else 'loin',6)
        p=faces[i][3]
        oval((p.x+.002,p.y,p.z),(.0038,.0042+.003*sin(i),.015),'ham' if i%2 else 'loin',9,5,rot(.17*sin(i),'X'))
        oval(path[0],(.0036,.004,.0046),'albumen',8,4)
    for j in [2,3,10]:
        tube([faces[i][j]+V((.002,0,0)) for i in range(3,11)],.0017,'fat' if j!=3 else 'rededge',5)

def roast_duck(s,m,flip):
    # Smoked duck hung by the base of its neck with shanks clipped, tips tucked.
    def surface(a,ms,n=20,j=.033):
        roast_surface([(s*z*.001,s*x*.001*flip,s*y*.001,s*rx*.001,s*ry*.001) for z,x,y,rx,ry in a],ms,n,j,split=flip<0 and n==36)
    def v(p): return (p[0]*s*.001*flip,p[1]*s*.001,p[2]*s*.001)
    def d(p): return tuple(r*.001*s for r in p)
    def cord(points,r,a,k=8): tube([v(p) for p in points],[j*s*.001 for j in r],a,k)
    surface([(-308,5,8,12,16),(-301,5,5,20,24),(-288,4,1,37,42),(-273,3,4,48,52),(-253,1,5,55,57),(-227,-1,2,63,61),(-211,-1,0,66,64),(-181,0,-3,64,63),(-147,-1,-2,65,58),(-120,-5,0,61,52),(-103,-9,2,52,43),(-88,-9,5,41,36),(-74,-5,7,26,24),(-66,0,9,21,19),(-52,0,11,15,16)],['burn','roast',m,m,m,m,m,m,m,m,m,'roast',m,'roast'],36)
    # Split keel crease, breast sheen and leg quarters
    cord([(-4,-51,-125),(-5,-59,-148),(-2,-66,-184),(-2,-65,-210),(-3,-59,-229),(-1,-54,-252)],[2,3,3,4,2,1],m,6)
    for side in (-1,1):
        if flip<0 and side<0:continue
        def mirror(a): return [(z,side*x,y,rx,ry) for z,x,y,rx,ry in a]
        surface(mirror([(-341,52,-63,6,7),(-338,51,-61,11,10),(-329,48,-57,9,9),(-315,47,-53,8,10),(-299,48,-51,13,13),(-286,46,-48,17,17),(-269,47,-42,21,22),(-249,50,-33,23,23),(-233,54,-23,21,25),(-212,54,-18,14,18),(-196,53,-12,5,7)]),['burn','burn','roast','roast',m,m,m,m,m,m],19,.048)
        oval(v((52*side,-65,-340)),d((5,4,3)),'fat',8,4)
        surface(mirror([(-219,57,19,4,7),(-200,58,13,8,22),(-179,64,5,13,32),(-169,68,8,14,31),(-154,70,14,12,31),(-142,65,15,13,27),(-121,60,2,15,22),(-104,52,0,18,22),(-92,46,-2,16,17),(-82,43,3,6,9)]),['burn','roast','roast',m,m,m,'roast',m,m],16,.044)
        cord([(72*side,2,-155),(70*side,-15,-175),(61*side,-21,-158),(56*side,-26,-127),(51*side,-21,-111)],[6,8,6,10,5],'roast')
        cord([(69*side,20,-156),(66*side,27,-182),(55*side,37,-213),(52*side,36,-237)],[10,9,6,2],'burn')
    # Neck curling away from the hook, a mahogany head and a dark tapered bill
    cord([(1,8,-71),(-1,7,-53),(-9,4,-43),(-25,1,-43),(-38,-4,-51),(-43,-11,-63),(-47,-23,-73)],[17,16,14,13,12,12,15],'roast',15)
    oval(v((-50,-27,-78)),d((16,17,21)),'roast',17,10,rot(.62*flip,'Y'))
    oval(v((-50,-42,-77)),d((3.3,2.7,3.6)),'burn',9,5)
    cord([(-55,-29,-86),(-63,-32,-94),(-72,-35,-106),(-73,-36,-116)],[11,9,6,2],'burn',10)
    # A trussing knot with the loose ends scorched, loops tight around the hocks.
    for side in (-1,1):
        if flip<0 and side<0:continue
        for k in range(2 if side==flip else 1):
            tube([v(((48+10.1*a)*side,-53+11*b,-317+1.7*a+2*b-3*k)) for a,b in circle(12)+[(1,0)]],.00132,'rope' if k else 'bamboo',5,False)
        if side==flip:
            cord([(47*side,-63,-320),(51*side,-64,-319),(58*side,-65,-325),(61*side,-64,-331)],[2,2.1,1.4,.9],'bamboo',5)
    # Little blisters and toasted spots follow the breast surface.
    for i in range(65):
        angle=u(-2.8,-.25)
        z=u(-217,-133)
        x=(63+sin(z*.1))*cos(angle)
        y=-2+(63-.13*max(z+171,0))*sin(angle)
        a=u(.8,2.6)
        if flip>0 or x>0: oval(v((x,y,z)),d((a,2.6,a*1.3)),choice(['roast',m,m,'burn']),6,3)

def char_siu():
    # two unequal loin strips on the same fork, edges singed
    for i in (-1,1):
        h=u(.244,.274)
        sections=[]
        for j in range(23):
            t=j/22
            w=(.025+.005*sin(14*t-i)+u(-.004,.004))*(.63 if j in (0,22) else 1)
            x=i*(.024+.012*(1-t)+.005*sin(8*t))+.004*cos(t*12)
            y=i*.014+.007*sin(11*t)
            z=-.055-(1-t)*h
            sections.append((z,x,y,w,w*1.25))
        roast_surface(sections,['burn' if j in (0,21) else choice(['rededge','roast','rededge','lacquer']) for j in range(22)],19,.088,.76)
        path=[(x-i*w*.75,y-w*.86,z) for z,x,y,w,b in sections]
        tube(path,[u(.002,.006) for _ in path],'burn',6)
        # Caramelised ridges and islands of pale rendered fat along a ragged seam.
        for start,end in [(1,6),(9,14),(15,20)]:
            strip=[]
            for j in range(start,end+1):
                zz,xx,yy,w,b=sections[j]
                x1=xx+.008*sin(.74*j+i)+i*.005
                t=.001 if j in (start,end) else .005+.002*sin(4*j)
                strip.append([(x1-t,yy-b+.001,zz),(x1,yy-b-.004,zz+.001),(x1+t,yy-b+.0005,zz-.002)])
            grid(strip,'honey' if (start+i)%3 else 'fat',False)
        for k in [2,6,11,16]:
            z,x,y,w,b=sections[k]
            oval((x+i*.007,y-b,z),(.017,.002,.005),choice(['crackle','honey','roast']),8,4,rot(u(-.72,.72),'Y'))
    tube([(-.039,.021,-.056),(-.033,.02,-.073),(0,.014,-.067),(.041,.009,-.079),(.04,.001,-.053)],.003,'steel')

def belly():
    # Crackled skin toward street, showing fat bands along the cut.
    n=36
    rows=[]; ms=[]
    for i in range(24):
        f=i/23
        z=-.325+f*.266
        w=(.059+u(-.003,.003))*(1-.11*sin(f*7.7))*(.82 if not i or i==23 else 1)
        row=[]
        for j,(x,y) in enumerate(circle(n)):
            row.append((w*math.copysign(abs(x)**.43,x)+.009*sin(f*5)+u(-.0012,.0012),.042*math.copysign(abs(y)**.56,y)+.008*cos(f*6)+u(-.001,.001),z+u(-.002,.002)))
            if i<23:
                m='lacquer' if y<-.62 else 'fat' if y<-.28 or .24<y<.53 else 'loin'
                if m=='lacquer': m=choice(['crackle','crackle','duck'])
                ms.append(m if i not in (0,22) else 'roast')
        rows.append(row)
    grid(rows,'crackle',True,True)
    B.m[-len(ms)-2:]=[B.slots.setdefault(m,len(B.slots)) for m in ms+['loin','burn']]
    for i in range(2,22,3):
        tube([rows[i][j] for j in range(22,33)],u(.0009,.00175),'roast',5)
    for i in [3,7,12,19]:
        z=rows[i][0][2]
        a=.009*sin(5*i/23)
        oval((a+.02,-.045+.008*cos(i/23*6),z),(.014,.0025,.0026),'roast',8,5)

def roasts():
    roast_materials()
    mat('tallow',(.777,.321,.042),.106,.105,141,.43,.00027,.39)
    for x in (1.206,1.372):
        hook(x,-2.033,H-.054,.006)
    B.flush('empty_hooks')
    for i,x in enumerate([1.108,1.288,1.457,1.615][:ROASTS]):
        y=-2.033
        z=H-.054
        hook(x,y,z,0)
        B.flush('butchers_hook')
        if i in (0,2): roast_duck(1.03 if i==0 else .911,'duck' if i==0 else 'lacquer',1 if i==0 else -1)
        elif i==1: char_siu()
        else: belly()
        # The long drips catch the moving pear light.
        drips=[[(.053,-.066,-.35),(-.053,-.065,-.349),(.006,.008,-.315)],
               [(-.021,-.035,-.244),(.021,-.015,-.184)],
               [(-.047,-.059,-.309),(-.011,.007,-.277)],
               [(-.021,-.026,-.323),(.023,-.027,-.323)]][i]
        for k,(dx,dy,dz) in enumerate(drips):
            if i==1:
                # Pick a lower contour vertex on each of the two strips.
                p=min((p for p in B.v if p.x*dx>0),key=lambda p:p.z+.4*p.y)
                dx,dy,dz=p
            d=.011+.004*sin(i*4+k)
            tube([(dx,dy,dz+.005),(dx,dy,dz),(dx+.001,dy,dz-d*.8),(dx+.001,dy,dz-d)],[.003,.003,.0014,.002],'tallow',6)
            oval((dx+.001,dy,dz-d),(.0029,.0032,.0042),'tallow',7,4)
        ob=B.flush(['roast_goose','char_siu','small_duck','crackling'][i],(x,y,z))
        ob.rotation_euler.y=[-.043,.047,.054,-.067][i]
        a=[.145,-.13,-.596,-1.124][i]
        action(ob,2,[(f,a+.083*sin(f/19+i)+.023*sin(f/6.3+i*2)) for f in range(-8,134,9)])

def perforations(p,w,m,angle=0):
    # punched through folded steel returns at the tray edges
    seg=int(w/.018)
    Rz=rot(angle)
    def pos(x,y,z):return V(p)+Rz@V((x,y,z))
    def strip(dims,b):
        a,y,z=dims
        box(pos(0,0,z),(w,.003,a),m,b,Rz)
    step=w/seg
    for i in range(seg):
        x=-w/2+step*(i+.5)
        for j in range(8):
            def q(k): return cos(k*pi*.25),sin(k*pi*.25)
            def roundpoint(k,y): return pos(x+q(k)[0]*.0042,y,q(k)[1]*.0042)
            def corner(k,y):
                a,b=q(k); d=max(abs(a),abs(b))
                return pos(x+a/d*step*.5,y,b/d*.009)
            pts=[corner(j,-.0015),corner(j+1,-.0015),roundpoint(j+1,-.0015),roundpoint(j,-.0015),roundpoint(j,.0015),roundpoint(j+1,.0015),corner(j+1,.0015),corner(j,.0015)]
            B.geo(pts,[(0,1,2,3),(3,2,5,4),(4,5,6,7)],[m,'wire','zinc'],False)
    strip((.006,0,-.0115),.0006)
    strip((.005,0,.011),.0006)
    tube([pos(-w/2,0,.014),pos(w/2,0,.014)],.0023,'steel',7)

def nest(a,b,h,m,k):
    # Several coils folded over on one another. A loose tag hangs off the end.
    m2='egg' if m=='noodle' else 'noodle'
    oval((0,0,-.003),(a*.817,b*.783,h*.84),m,14,7)
    phase=u(0,6.28)
    for j in range(28):
        f=j/28
        shift=u(-.19,.19)
        p=u(-.18,.18)
        lift=u(-.16,.13)
        if j<17:
            q=j/16*2-1
            sc=sqrt(max(.095,1-.9*q*q))
            rx=a*sc*u(.942,1.035); ry=b*sc*u(.916,1.04)
            tr=rot(shift)@rot(u(-.164,.192),'Y')@rot(p,'X')
            center=V((u(-.002,.002),u(-.002,.002),q*h*.932))
        else:
            q=(j-17)/10*2-1
            sc=sqrt(max(.13,1-.85*q*q))
            rx=a*sc*1.014; ry=h*sc
            tr=rot(phase*.68+shift)@rot(pi/2+lift,'X')
            center=rot(phase*.68+shift)@V((0,q*b*.86,0))
        pts=[]
        for v in range(21):
            t=v*tau/20+phase
            r=1+.063*sin(4*t+j*.68)+.085*sin(3*t+j*.24)+u(-.022,.022)
            pts.append(center+tr@V((rx*r*cos(t),ry*r*sin(t),.0023*sin(5*t+j*.6)+.0022*sin(3*t+j*.54))))
        if k in (0,1,2,8,9,10):
            rope=[]
            for idx in range(len(pts)-1):
                pb,pc=pts[idx:idx+2]
                pa,pd=pts[idx-1 if idx>0 else -2],pts[idx+2 if idx<len(pts)-2 else 1]
                rope.extend([pb,(9*(pb+pc)-pa-pd)*.0625])
            rope.append(pts[-1])
            pts=rope
        thickness,shade=u(.00171,.00254),choice([m,m,m,m2])
        # Buried coils behind the front four nests still give a broken profile.
        if k in (0,1,8,9) or j%3==0 or (k in (2,3,10,11) and j%3==1):
            if k not in (0,1,8,9) and len(pts)>30: pts=pts[::2]
            tube(pts,thickness,shade,5 if k in (0,1,8,9) else 4,False)
    if k%3:
        sign=1 if k%2 else -1
        tube([(sign*a*(1-.05*cos(i*.63))*cos(i*.107),-b*(sin(i*.107)+.07*cos(i*.779)),h*(.5-1.39*i/20)) for i in range(21)],.0021,m,5)

def bok_choy(k):
    # Central blanching and deeply cupped blades; lighter ribs protrude
    # at the cut end in the front row, darker leaves lie atop the pile.
    for j in range(8):
        a=(j-3.5)*.154+u(-.07,.065)
        length=u(.122,.167)
        height=u(.067,.105)+.017*(1-abs(a))+(k//2)*.009
        w=u(.027,.047)
        m=choice(['choy','green','green']) if k%2 else choice(['green','choy','choy'])
        color=choice(['rib','choy','rib']) if not k%2 else choice(['choy','green'])
        phase=u(0,pi)
        def center(t):
            return V((a*(.033+.136*t)+.007*sin(5*t+phase),length*(t-.39)-.027*a*a,height*(.24+(.73+.2*sin(j*2.1))*sin(t*1.95))-.01*cos(3*t)))
        rows=[]; rib=[]
        tilt=u(-1.17,1.17)
        for i in range(12):
            t=i/11
            c=center(t)
            factor=max(.05,.18*(1-t)+sin(t**1.76*pi)**.61)
            side=rot(tilt+t*.54,'Y')@V((1,-a*.64,.23*sin(5*t+j)))
            row=[]
            for f in [-1,-.72,-.34,0,.34,.72,1]:
                ripple=sin(27*t+j*1.7+f*5)
                p=c+side*(f*w*factor*(1+.19*ripple))
                p.z+=w*factor*f*f*(.53+ .31*sin(17*t+f*3)+.18*ripple)+u(-.0013,.0013)
                row.append(p)
            rows.append(row)
            rib.append(c+V((0,0,.0008)))
        grid(rows,[color if i<4 else m for i in range(11)],False)
        tube(rib,[.001+.0058*(1-j/11)**1.58 for j in range(12)],color,5)
        if j%2==1 and k<4:
            for i in (4,5,7,9):
                for d in (-2,2): tube([rows[i][3],rows[i+1][3+d//2],rows[i+2][3+d]],[.0011,.0007,.0003],color,4,False)
        if k in (0,1,2,3):
            state=R.getstate()
            for q in range(4):
                a=u(.00076,.00218)
                v=rows[R.randint(4,10)][R.randint(1,5)]
                oval(v,(a,a,a*1.35),'water',7,4)
            R.setstate(state)
        if k<2: oval(rib[0],(.0067,.0069,.0073),'rib',7,4)
    if k<2:
        tube([(.024*cos(t),-.037+.012*sin(t),.023+.014*sin(t)) for t in [j*pi/10 for j in range(21)]],.00165,'rope',5)

def trays():
    for i,x in enumerate([1.134,1.372,1.58][:TRAYS]):
        w=[.260,.20,.2][i]
        z=Z+.0422
        y=D+[-.011,.006,-.004][i]
        B.place((x,y,z),rot([-.015,.009,.027][i]))
        box(O,(w,.46,.009),'zinc',.002)
        perforations((0,-.228,.015),w,'tin')
        for s in (-1,1):
            box((s*(w/2-.002),0,.014),(.004,.455,.027),'tin',.001)
            tube([(s*(w/2-.002),-.228,.029),(s*(w/2-.002),.228,.029)],.00225,'steel',7)
        box((0,.228,.014),(w,.005,.028),'tin',.0012)
        for j in range(4):
            for s in [-1,1]:
                t=s*(w/2-.006)
                tube([(t,.15-j*.099,.017),(t,.144-j*.099,.017)],.003,'iron',5)
        for j in range(3):
            a=(j-1)*w*.27
            box((a,-.229,.002),(.034,.004,.009),'zinc',.001)
        B.flush('drip_tray')
    for i in range(NESTS):
        x=1.072+.118*(i%2)+u(-.005,.005)
        y=-2.168+i//2%4*.109+u(-.006,.006)+(.023 if i>=8 else 0)
        z=Z+.09+.061*(i//8)
        B.place((x,y,z),rot(u(-.9,.9))@rot(u(-.24,.23),'Y')@rot(u(-.19,.18),'X'))
        nest(u(.051,.064),u(.047,.054),u(.034,.044),'egg' if i in (0,2,9,10,11,13) else 'noodle',i)
    B.flush('fresh_egg_noodles')
    for i in range(GREENS):
        x=1.366+.217*(i%2)+u(-.006,.006)
        y=-2.121+.079*(i//2)-.024*(i%2)
        B.place((x,y,Z+.039),Matrix.Diagonal((.893 if i%2 else .964,1,.875 if i>=2 else 1))@rot(u(-.145,.145))@rot(u(-.133,.133),'Y'))
        bok_choy(i)
    # The soft tips turn down where they brush the metal gutter.
    for v in B.v:
        if v.z>Z+.178 and -2.143<v.y<-1.95:
            v.z=Z+.178+.019*(1-math.exp(-(v.z-Z-.178)/.019))
    B.flush('choy_sum')

def fan():
    R.seed(SEED+85)
    # centre of oscillation at the bearings, cage in front, heavy vented motor aft
    x,y,z=FAN_CENTER
    za=SHELF_Z[3]
    for dx in (-.071,.071):
        box((x+dx,(y+RACK_Y[0])/2,za-.021),(.026,RACK_Y[0]-y+.083,.028),'iron',.003)
        box((x+dx,RACK_Y[0]-.005,za-.093),(.034,.015,.181),'sea',.002)
        tube([(x+dx,RACK_Y[0]-.014,za-.175),(x+dx,y-.02,za-.032)],.009,'zinc')
        pin((x+dx,RACK_Y[0]-.012,za-.022),.009,'tin')
    turn((x,y,za-.008),[(.103,0),(.112,.01),(.108,.03),(.093,.038),(.079,.042),(.038,.066),(.028,.086),(.022,.098)],'sea',30)
    can((x,y,za+.084),.029,.018,'steel')
    fan_power(x,y,za)
    for i in range(4):
        box((x+i*.025-.037,y-.076,za+.033),(.021,.028,.017),'red' if i==0 else 'ivory',.003)
    B.flush('cantilever')
    r=FAN_R-.004
    for a,d,w,m in [(r,-.025,.004,'steel'),(r,.001,.003,'wire'),(.2,-.057,.002,'tin'),(.136,-.086,.0018,'tin'),(.079,-.098,.0015,'tin'),(.043,-.102,.003,'brass'),(.116,.036,.002,'wire'),(.065,.042,.003,'zinc')]:
        hoop((0,d,0),a,w,m,68,'Y',6)
    for i in range(CAGE):
        a=tau*i/CAGE
        q=.009 if i in (7,8,21,34) else u(-.001,.001)
        pts=[(.038,-.103),(.1,-.097),(.158,-.08),(.198,-.058),(.211,-.03),(.211,.002),(.201,.018),(.155,.029),(.065,.042)]
        tube([(j*cos(a+q*7*sin(k*pi/4)),d+q*sin(k*pi/4),j*sin(a+q*7*sin(k*pi/4))) for k,(j,d) in enumerate(pts)],.00124,'tin' if i%11 else 'wire',5)
    for i in range(CAGE_CLIPS):
        a=tau*i/CAGE_CLIPS+.034
        box((.211*cos(a),-.015,.211*sin(a)),(.007,.04,.015),'zinc' if i%5 else 'brass',.001,rot(-a,'Y'))
        pin((.21*cos(a),-.035,.21*sin(a)),.003,'wire')
    ax=rot(-pi/2,'X')
    turn(O,[(.058,.019),(.071,.035),(.073,.042),(.072,.13),(.064,.16),(.045,.176),(.01,.178)],'sage',32,True,ax)
    can((0,.119,.056),.009,.033,'tin')
    can((0,.119,.088),.014,.013,'ink')
    turn(O,[(.015,-.117),(.037,-.113),(.046,-.106),(.043,-.094)],['red','brass','iron'],32,True,ax)
    motor_details()
    fan_lint()
    head=B.flush('oscillator',FAN_CENTER)
    head.rotation_euler.x=.125
    action(head,2,[(-4,-.525),(29,.127),(56,.746),(68,.715),(100,-.081),(123,-.526),(131,-.49)])
    alpha=fan_blades()
    rotor=B.flush('blades',O,head)
    fade=rotor.data.attributes.new('GOODS_exposure','FLOAT','POINT')
    for i,v in alpha.items(): fade.data[i].value=v
    action(rotor,1,[(0,0),(125,18.4)],True)
    fan_ribbon(head)

def blue_bands(prof,j,i,band):
    # Individual rice-grain, petal and wave borders. Paint follows the rim.
    r,h=prof[14]
    for k in range(14):
        t=k*.223-.91+.021*j
        f=ceramic_map(prof,t)
        col=band if k%6 else 'maroon'
        if i%3==0:
            for side in [-1,1]:
                mark_disc(f,col,.0035*side,-h*.724,.0026,h*.043,5)
            mark_disc(f,col,0,-h*.65,.0014,h*.033,5)
        elif i%3==1:
            paint([(-.011,-h*.731),(-.005,-h*.669),(.001,-h*.646),(.006,-h*.685),(.01,-h*.715)],f,col,.0011)
            mark_disc(f,'maroon',0,-h*.727,.0022,h*.026,6)
        else:
            if k%2==0:
                paint([(-.009,-h*.73),(.009,-h*.73),(.009,-h*.634),(-.008,-h*.634),(-.008,-h*.688),(.002,-h*.688)],f,col,.0014)
            else:
                mark_disc(f,col,0,-h*.696,.0031,.004,7)

def stack(x,y,z,i):
    # Keep the other pantry assemblies independent of decoration detail.
    state=R.getstate()
    R.seed(SEED+130+i)
    dx=[-.0035,.0045,-.002,.004,.005,-.0023,.0047,.001][i]
    r=[.101,.097,.091,.106,.102,.097,.091,.106][i]
    m=['ivory','celadon','milk','ivory','celadon','ivory','milk','ivory'][i]
    band=['cobalt','maroon','sea','cobalt','maroon','cobalt','maroon','sea'][i]
    h=r*[.78,.63,.735,.876,.63,.786,.845,.62][i]
    for j in range(STACKS[i]):
        a=u(-.035,.038) if j else 0
        if j==STACKS[i]-1:a+=.061 if i%2 else -.058
        xp=x+dx*j+u(-.005,.004)
        if j>0:
            xp+=.007*sin(.83*j+1.23*i)+(.009 if j==STACKS[i]-1 else 0)*(-1 if i%2 else 1)
            a+=.044*sin(.93*j+1.34*i)
        if i in (3,4,6) and j>=STACKS[i]-2:a+=.048
        yp=y+u(-.006,.006)+.0024*j
        height=z+(h*.282)*j
        B.place((xp,yp,height-.0008),rot(a,'Y')@rot(.029*sin(j),'X'))
        b=band if j%4!=3 else choice(['cobalt','sea','maroon'])
        chip=(21+(i+j*2)%6 if j in (1,STACKS[i]-1) or j==3 and i==3 else 0)
        if (i,j) in ((2,4),(3,3),(4,1),(3,6),(6,2)): b='maroon' if i==2 else 'sea'
        glaze=m if j!=3 else 'ivory'
        if j==1 or j==5:glaze=['pearl','clotted','ivory','pearl','glaze'][i%5]
        prof=crockery(r*u(.973,1.023),h,glaze,b,30,chip)
        if j==0 and i in (0,3,5):
            # Adapt the motif to vessels of different depths.
            if h>.075 and r>.098:rooster(prof)
            else: blue_bands(prof,j,i,b)
        else: blue_bands(prof,j,i,b)
        if j==0:
            f=ceramic_map(prof,.3)
            for k in range(9):
                mark_disc(f,'buff',u(-.054,.045),-h*u(.26,.33),u(.0004,.002),u(.0006,.0023),6)
    B.flush('bowls')
    R.setstate(state)

def drying_cloth(x,z,width,drop,i):
    # Striped cotton at the lip of the board, interleaved with the bowl feet.
    y=RACK_Y[0]
    rows=[];marks=[]
    start=.234
    for n in range(33):
        v=n/32
        row=[]
        for j in range(37):
            a=j/36
            side=2*a-1
            f=sin(23*a+1.7*v+i)+.54*sin(41*a-2*v+i)+.23*sin(61*a+9*v)
            if n<12:
                b=(11-n)/11
                posx=x+side*.5*width+.012*b
                posy=y+b*start
                h=z+.00255+.00082*f+.004*side*side
            else:
                b=(n-11)/21
                posx=x+side*.5*width+.008*f*b+.023*b*b
                posy=y-.0115-.0014*b-.009*f*b-.013*b*side**2-.002*cos(6*b)
                h=z+.002-drop*b+(.008*sin(8*a)+.005*f+.026*side)*b-.0055*(1-b)
            row.append((posx,posy,h))
        rows.append(row)
        if n:
            for j in range(36):
                m='dirty_cotton' if i==0 else 'flax'
                if j in (0,35) or n==32:m='rope'
                elif j in (3,5,30,32) or n in (26,29):m='maroon' if i==0 else 'cobalt'
                elif j%8==0 or n%6==1:m='flax' if i==0 else 'dirty_cotton'
                marks.append(m)
    grid(rows,'flax',False)
    B.m[-len(marks):]=[B.slots.setdefault(m,len(B.slots)) for m in marks]
    for j in (0,-1):
        tube([row[j] for row in rows],.0015,'rope',4,False)
    for j in range(1,36):
        a,b,c=rows[-1][j]
        tube([(a,b,c),(a+u(-.005,.004),b-.002,c-u(.002,.007)),(a+u(-.004,.004),b+u(-.003,.003),c-u(.009,.022))],[.0016,.0011,.00054],'dirty_cotton',4,False)
    ob=B.flush('dishcloth')
    ob.shape_key_add(name='GOODS_rest')
    key=ob.shape_key_add(name='GOODS_lift')
    for v in key.data:
        f=max(0,(z-v.co.z)/drop)
        v.co.x+=.017*f*f
        v.co.y-=.024*f*f*(1+.36*sin(48*v.co.x+f*2))
        v.co.z+=.007*f**3
    for frame in range(-5,127,5):
        key.value=.34+.21*cos(frame*.193+i*2)+.13*cos(frame*.52+i)+.31*math.exp(-((frame-96)/14)**2)
        key.keyframe_insert(data_path='value',frame=frame)
    ob.data.shape_keys.name=ob.name+'_shape'
    ob.data.shape_keys.animation_data.action.name=ob.name+'_draft'

def cloths():
    mat('dirty_cotton',(.474,.431,.329),.728,0,65,.58,.00126)
    mat('flax',(.713,.659,.515),.709,0,113,.28,.0012)
    drying_cloth(-.79,SHELF_Z[2],.323,.13,0)
    drying_cloth(-1.648,SHELF_Z[3],.209,.197,1)

# Hand drawn strokes on a 10x10 em, decoded xy pairs in reading direction.
GLYPHS={
'\u6708':'21251609 2252919958 246484 266686',
'\u5409':'135293 5155 255584 2729 268689 2989',
'\u4e00':'1756 5695',
'\u4e8c':'235282 185897',
'\u4e09':'135282 255584 195898',
'\u56db':'1219 1251918879 4898 43452517 63667886',
'\u4e94':'125282 4138 23648478 195898',
'\u516d':'4152 145494 45362719 657689',
'\u4e03':'164584 31374778698796',
'\u516b':'33452709 51658798',
'\u4e5d':'3134251709 14537376889896',
'\u5341':'145493 5159',
'\u5206':'312314 517394 256584687857 45462718',
'\u89d2':'211303 236342 15163819 2474848948 2686 1887 5459',
'\u4e91':'225282 155494 53423618285887 657689',
'\u541e':'215081 145494 51533416 536495 2629 268689 2989',
'\u9762':'115191 5143 1319 1352939989 1999 3339 7379 3575 3777',
'\u767d':'4133 1319 13528289 1685 1988',
'\u7c73':'5159 155594 122334 827364 54361708 55667898',
'\u5c0f':'51585839 241608 748698',
'\u83dc':'125291 3133 7173 235383 1425 4455 9375 165696 5559 563708 567798',
'\u52a0':'21251509 0343434829 5359 539298 5898',
'\u86cb':'11519183 5154 23241505 23548595 3655 1628 269698 5659 195988 7799',
'\u53c9':'124281 82653719 2335588799 4354',
'\u70e7':'21251409 0426 4224 253748 425381 5153749483 467596 566749 76788999',
'\u5364':'5053 5282 1419 139399 1999 34466778 745638 5556',
'\u5473':'1317 134347 1747 536392 457595 7079 756748 758798',
'\u6cb9':'1122 0325 073619 4349 439399 4696 4999 6069',
'\u9152':'0112 0324 2719 316191 3439 349499 3999 52554636 72768696 3898',
'\u751f':'222314 135283 255585 195898 5158',
'\u62bd':'1252 21292818 052534 4349 439399 4696 4999 7079',
'\u76d0':'1232 2125 052534 5155 5384 1619 168689 3639 6669 095999',
'\u918b':'1141 1419 144449 191949 222516 323646 1747 5392 6195 6164 8184 5594 5659 569699 5797 5999',
'\u8fa3':'1122 0333 0415 332605 072646 2529 5191 7079 5456 54949656 756749 758798',
'\u9171':'1122 0323 3134 5143 528193 537487 826445 055595 4546 656676 1619 168689 1989 47463717 1888',
'\u59dc':'2132 7162 125282 235383 145494 5354 4556472889 065696 76675829',
'\u8336':'125291 3133 7173 52432506 537496 265686 555938 3719 7789',
'\u7cd6':'2129 0123 422303 142444 241608 253648 6051 548398 525719 7595 7479 5594 6696 5659 579799 5999',
'\u9999':'225181 045493 5156 443506 547596 2729 268689 2787 2989',
'\u8c46':'115191 2326 238286 2686 2738 7768 195898',
'\u7ea2':'210434 42261747 0938 527292 7378 497999',
'\u82b1':'125291 3133 7173 332506 2529 5358789896 936657',
'\u6625':'225282 135383 045494 51443708 547598 2629 268689 2787 2989',
'\u5c71':'5158 1419 19889993',
'\u6c34':'515839 1344331608 827365 54667899',
'\u6885':'1333 2129 241608 243647 6144 5393 65576897 55958778 4696 6575 6587 4898',
'\u5357':'125291 5053 1319 13939979 3445 7465 255585 275787 5559',
'\u8089':'1319 1352939989 51543625 5475 565738 5778',
'\u6c64':'1122 0324 361809 41719154 44949978 655748 846748',
'0':'31517287895829151331','1':'235159 2989','2':'123161837528198999',
'3':'11316283548678582918 3454','4':'7479 716126178797','5':'822224547588692918',
'6':'7251231729588776543425','7':'1141915659','8':'3151826476886919173545231331 4564',
'9':'394866826131132535647573',
}

def paint(path,fn,m,w=.0004):
    # A polygonal brush nib, tapered at both ends and following the surface.
    if len(path)<2: return
    # Subdivide long brush marks so they don't cut through the vessel.
    sampled=[path[0]]
    for (a,b),(c,d) in zip(path,path[1:]):
        if abs(c-a)+abs(d-b)<1e-7:continue
        ns=1+int(max(abs(c-a)/.009,abs(d-b)/.024))
        for k in range(ns):
            t=(k+1)/ns
            sampled.append((a*(1-t)+t*c,b*(1-t)+t*d))
    if len(sampled)<2:return
    path=sampled
    row=[]
    for j,(x,y) in enumerate(path):
        a=V(path[max(j-1,0)])
        b=V(path[min(j+1,len(path)-1)])
        tangent=(b-a).normalized()
        if not tangent.length: tangent=V((1,0))
        h=w*(.87 if j==0 else 1.12 if j+1<len(path) else .82)
        dx,dy=-tangent.y*h,tangent.x*h
        row.append([fn(x+dx,y+dy),fn(x-dx,y-dy)])
    grid(row,m,False,s=False)

def glyph(code,fn,m,x,y,size,pen=.065,slant=.036):
    for s in GLYPHS[code].split():
        path=[]
        for j in range(0,len(s),2):
            a,b=int(s[j])*.1-.5,int(s[j+1])*.1-.5
            path.append((x+(a-slant*b+u(-.018,.016))*size,y+(b+u(-.021,.017))*size))
        paint(path,fn,m,size*pen*u(.76,1.24))

def writing(txt,fn,m,y,size,vertical=False,pen=.058):
    for i,k in enumerate(txt):
        j=(i-(len(txt)-1)*.5)*size*1.054
        glyph(k,fn,m,0 if vertical else j,y+(j if vertical else 0),size,pen)

def mark_disc(fn,m,x,y,rx,ry,n=14):
    B.geo([fn(x+rx*a,y+ry*b) for a,b in circle(n)],[tuple(range(n))],m,False)

def rect(fn,m,x,y,w,h,s=1):
    s=max(s,1+int(w/.012))
    rows=[[fn(x+w*(j/s-.5),y+h*k*.5) for j in range(s+1)] for k in [-1,1]]
    grid(rows,m,False,s=False)

def border(fn,m,x,y,w,h,r):
    for sign in [-1,1]:
        rect(fn,m,x,y+sign*h/2,w,r,6)
        rect(fn,m,x+sign*w/2,y,r,h)

def label(a,z,h,m,txt='\u8336',style=0,peel=False,theta=None,variant=None):  # Tea by default
    # Paper pasted to a cylinder, ink follows lifted corners.
    t=u(-.29,.79) if theta is None else theta
    w=min(a*u(2.25,2.95),h*[1.22,1.59,1.24,1.21,1.39][style])
    if style==3: w=h*.96
    tilt=u(-.084,.105)
    curl=choice([-1,1])
    if variant!=None:
        # A much used bottle loses one corner of its label under wet hands.
        t+=(-.61,.19,-.35,.12,-.12,.66)[variant%6]
        tilt+=(.128 if variant%2 else -.089)
        peel=variant%3!=2 or peel
    def layer(depth):
        def fn(x,y):
            da=(x+tilt*y)/a
            if variant in (1,3,7,9,11,14,16):
                tear=max(0,-curl*x/w-y/h-.51)
                y+=h*tear*(.42+.13*sin(321*x)+.162*cos(817*x))
            f=max(0,curl*x/w-y/h-.383)**2 if peel else 0
            r=a+.00066+depth+f*.48*h
            return (r*sin(t+da),-r*cos(t+da),z+h/2-y+x*tilt+f*h*.08)
        return fn
    p=layer(0)
    rows=[[p(w*(i/16-.5),h*(j/5-.5)) for i in range(17)] for j in range(6)]
    grid(rows,m,False)
    col='paper' if m in ('red','maroon','cobalt') else 'maroon' if m=='rose' else 'red'
    if variant!=None:
        col=['cobalt','maroon','paper','ink','butter','paper','lake','vermilion','paper','sea','maroon','butter','ink','maroon','paper','night','paper','milk'][variant]
        if style==1 or style==3:col='ink'

    d='ink' if col=='red' or m in ('butter','paper','rose','flaxpaper','buff','mustard','news') else 'paper'
    if style==0: # tobacco tin
        border(layer(.0003),col,0,0,w*.924,h*.88,h*.032)
        rect(layer(.0005),col,0,0,w*.84,h*.54,10)
        writing(txt,layer(.0012),m,-.021*h,min(h*.402,w*.357))
        for i in (-1,1): rect(layer(.00047),col,0,i*h*.351,w*.67,h*.025,7)
    elif style==1: # condiment
        border(layer(.0004),col,0,0,w*.889,h*.88,h*.036)
        writing(txt,layer(.0011),'ink' if m!='red' else 'paper',0,h*.762,False,.067)
    elif style==2: # two-colour lithographed label
        rect(layer(.0003),col,0,-h*.307,w*.998,h*.296,14)
        for j in range(-3,4):
            rect(layer(.00063),m,j*w*.103,-h*.304,w*.055,u(.09,.176)*h)
        writing(txt,layer(.0012),d if m!='red' else col,.051*h,min(h*.389,w*.41),False,.071)
        for j in range(3):
            rect(layer(.00045),col,0,(.293+.055*j)*h,w*[.95,.74,.39][j],h*.021,9)
    elif style==3:
        writing(txt,layer(.0011),'ink' if m!='red' else 'paper',.008*h,min(h*.8,w*.75),False,.054)
        for fy in [-.425,.426]:rect(layer(.00043),col,0,fy*h,w*.88,h*.022,10)
    else:
        rect(layer(.00035),col,0,0,w*.577,h*.98,9)
        writing(txt,layer(.0011),m,0,min(h*.403,w*.49),True,.062)
        for sign in (-1,1):
            for j in range(6):
                rect(layer(.00047),col,sign*w*.378,(-.31+j*.124)*h,w*u(.06,.157),h*.054)
    if peel:
        # Return on the separated corner, sun-faded glue, wrinkles.
        for edge in (0,1):
            pts=[((.15+.035*i)*w*curl,-.5*h) if edge else (.5*w*curl,-h*(.15+.035*i)) for i in range(11)]
            grid([[layer(q)(*v) for q in (-.00039,.00011)] for v in pts],'buff',False,False,False)
        for i in range(2):
            c=layer(.00026)
            paint([(curl*(.23+j*.032)*w,(-.42+i*.12+.027*sin(j))*h) for j in range(9)],c,'buff',h*.011)

def bottle(h,m,n=18,batch=None):
    a=h*u(.113,.149)
    cap=choice(['red','brass','paper','tin'])
    color=choice(['red','paper','paper','mustard','buff'])
    # Rice wine, baijiu, light soy sauce, sesame oil and rice vinegar
    text=choice(['\u7c73\u9152','\u767d\u9152','\u751f\u62bd','\u9999\u6cb9','\u7c73\u918b'])
    style=choice([2,2,4,0])
    peel=R.random()<.44
    profile=[(.88,0),(.965,.012),(1,.049),(1,.613),(.93,.68),(.52,.75),(.392,.788),(.36,.92),(.413,.93),(.41,.97)]
    mm=m
    if batch!=None:
        k=batch
        # Different local glassworks, refilled with vinegar or clear liquor.
        family=[2,1,0,3,4,1,3,0,4,2,0,1,0,2,1,4,1,3][k]
        fill=[.38,.24,.54,.9,.2,.58,.8,.1,.46,.69,.34,.82,.75,.27,.0,.54,.71,.845][k]
        color=['paper','butter','maroon','flaxpaper','lake','vermilion','butter','paper','night','news','rose','lake','mustard','news','maroon','butter','vermilion','night'][k]
        h*= [1,.9,1.12,1,1,.97,1.09,.88,1,1,.85,1.18,.89,1,.85,1.12,1,.94][k]
        a*= [.93,.95,.9,1,.98,1.06,.96,.94,.94,1,1,.92,1.05,.9,.89,.92,1.09,.96][k]
        if k==14:
            B.place((-.682,-.744,SHELF_Z[4]+a+.0011),rot(-.019)@rot(pi*.5,'Y')@rot(-.46))
        elif k in (5,15):
            # Base on one edge, shoulder against the next bottle.
            if k==15:B.p.x+=.0126
            slant=.113 if k==5 else .144
            B.p.z+=sin(slant)*a-.001
            B.r=rot(slant,'Y')@B.r
        elif k==16:
            B.p.y=-.593
            B.p.x-=.0038
        elif k==6:
            B.p.y=-.631
            B.p.x+=.01345
        elif k==10:
            B.p.x-=.025
        elif k in (12,17):
            B.r=B.r@rot(.57 if k==12 else -.931)
        m=['green_glass','brown_glass','soda_glass','blue_glass','milky_glass'][family]
        wet=['bottle','soy','oolong','indigo','amber'][family]
        profile[3]=(1,[.547,.658,.619,.571][k%4])
        profile[4]=([.997,.947,.803,.966][k%4],.695)
        profile[5]=([.755,.49,.392,.55][k%4],.75)
        if fill:
            for j in range(1,len(profile)):
                r1,d1=profile[j-1];r2,d2=profile[j]
                if d1<=fill<d2:
                    r=r1+(r2-r1)*(fill-d1)/(d2-d1)
                    profile[j:j]=[(r,fill-.005),(r+.004,fill),(r,fill+.003)]
                    mm=[wet]*j+['tea',m]+[m]*(len(profile)-j-3)
                    break
        else:mm=m
    opened=batch in (6,10,14,15)
    if not opened:
        bottle_finish(a,h,m)
        can((0,0,.951*h),.413*a,h*.046,cap,n)
    else:
        hoop((0,0,h*.955),.397*a,.0023,m,16,'Z',5)
        can((0,0,h*.969),.329*a,.0011,'ink',16,.0002)
        hoop((0,0,h*.97),.376*a,.00137,m,16,'Z',4)
    turn(O,[(a*r,h*t) for r,t in profile],mm,n)
    low,span=(.112,.382) if batch==None else [(.122,.34),(.075,.36),(.169,.329),(.116,.415),(.234,.292)][batch%5]
    label(a,h*low,h*span,color,text,style,peel,variant=batch)
    if batch in (5,6,10,13,15,17):
        state=R.getstate()
        def f(x,y):
            t=.38+x/(a*.39)
            return a*.428*sin(t),-a*.428*cos(t),.856*h-y
        rect(f,'rose' if batch%2 else 'paper',0,0,.043,.023,8)
        glyph(str(batch%9),f,'ink',0,0,.017,.081,.18)
        R.setstate(state)

def jar(a,h,i):
    m=choice(['soy','tea','amber','celadon','clay','maroon'])
    turn(O,[(r*a,t*h) for r,t in [(.72,0),(.82,.039),(1,.28),(1,.70),(.935,.79),(.69,.86),(.7,.924),(.77,.94)]],m,22)
    lid=choice(['sea','tin','red','brass']) if i%3==0 else m
    can((0,0,.91*h),a*.785,h*.08,lid,22,.002)
    if i in (1,4) and h<.311: tied_cap(a,h,i)
    if lid==m: can((0,0,.99*h),a*.19,h*.055,m,16,.002)
    label_color=choice(['rose','mustard','paper','red'])
    txt=choice(['\u7c73','\u59dc','\u8336','\u7cd6','\u76d0'])  # Rice, ginger, tea, sugar and salt
    if B.p.z>2: txt=['\u59dc','\u8336','\u7c73','\u7cd6','\u76d0'][i]  # Ginger, tea, rice, sugar and salt
    label(a,.335*h,h*.314,label_color,txt,3,i%2==0)

def tin(h,m):
    a=.052
    can(O,a,h,m,22,.003)
    for z in [0,h-.006]: can((0,0,z),a+.0018,.006,'tin',22)
    # Mountains and Rivers, Red Plum, Nanshan, Spring and flower tea
    label(a,.107*h,h*.777,choice(['red','paper','mustard']),choice(['\u5c71\u6c34','\u7ea2\u6885','\u5357\u5c71','\u6625','\u82b1\u8336']),choice([0,4,2]),R.random()<.48)

def thermos(h,m):
    flasks_painted(h,m)
    a=.071
    turn(O,[(r*a,t*h) for r,t in [(.85,0),(.994,.029),(1,.1),(1,.735),(.96,.788),(.71,.848),(.694,.906),(.65,.91)]],[m,'tin',m,m,'tin',m,'brass'],24)
    can((0,0,h*.875),a*.675,h*.124,'ivory',24,.004)
    tube([(.06,0,h*.735),(.106,0,h*.698),(.117,0,h*.61),(.111,0,h*.34),(.095,0,h*.291),(.061,0,h*.29)],.01,m,10)
    hoop((0,0,h*.715),a,.0027,'brass')

def ginger(p,rr,k):
    # Rhizomes, cross cut pale faces at the end of each knuckle.
    def f(x,y,z):return V(p)+rr@V((x,y,z))
    for i in range(k):
        a=u(-.98,1.2)
        w=u(.011,.021)
        dx,dy=u(-.029,.026),u(-.022,.023)
        m=choice(['bamboo','buff','parcel'])
        tube([f(dx-w*cos(a),dy-w*sin(a),-.013),f(dx,dy,0),f(dx+w*cos(a),dy+w*sin(a),.004),f(dx+1.4*w*cos(a),dy+1.4*w*sin(a),.018)],[w*.49,w,w*.94,w*.58],m,8)
        oval(f(dx+1.4*w*cos(a),dy+1.4*w*sin(a),.018),(w*.53,w*.53,.004),'noodle',8,4,rr)

def garlic(p,r,rotation,n=14):
    rows=[]
    for d,h in [(.23,-.75),(.64,-.65),(.924,-.45),(1,-.12),(.866,.29),(.51,.594),(.16,.822),(.101,1.518)]:
        row=[]
        for i,(a,b) in enumerate(circle(n)):
            f=(1+.123*sin(6*tau*i/n+.63)+u(-.042,.054))*r
            row.append(V(p)+rotation@V((a*d*f,b*d*f,h*r)))
        rows.append(row)
    grid(rows,['buff','ivory','ivory','paper','ivory','paper','buff'],True,True)
    for j in range(5):
        tube([V(p)+rotation@V((u(-.27,.25)*r,u(-.27,.25)*r,-.72*r)),V(p)+rotation@V((u(-.43,.43)*r,u(-.43,.43)*r,u(-1.2,-.76)*r))],.00068,'bamboo',4,False)

def pepper(p,h,r,rotation):
    def f(x,y,z): return V(p)+rotation@V((r*x,r*y,h*z))
    tube([f(.74,0,.02),f(.23,.34,-.05),p,f(-.05,.09,.16)],[.001,.0015,.003,.004],'rope',5)
    row=[]
    curve=u(-1.32,1.57)
    for k,d in [(0,.27),(.062,.89),(.164,1),(.37,.824),(.58,.68),(.827,.392),(.952,.191),(1,.01)]:
        row.append([f(x*d*u(.84,1.17)+curve*sin(k*3.38),y*d*u(.78,1.26)+k*k,k) for x,y in circle(8)])
    m=choice(['chili','rededge','maroon','roast','red'])
    grid(row,['buff',m,m,m,m,m,m],True,True)

def dried():
    R.seed(SEED+333)
    sites=[(-1.289,3,True,8),(-1.138,3,False,16),(-1.024,3,True,5),(-.645,4,False,15),(-1.267,4,True,6),(.023,4,False,9)]
    for k,(x,j,bulbs,n) in enumerate(sites[:DRIED]):
        z=SHELF_Z[j]-PLANK
        y=RACK_Y[0]+[.091,.135,.086,.079,.093,.094][k]
        tube([(x-.005,y,z+.011),(x-.007,y,z-.011),(x-.002,y,z-.019),(x+.005,y,z-.014),(x+.005,y,z-.009)],.00265,'brass',6)
        B.flush('vine_hook')
        chain=.028 if bulbs else .012
        tube([(0,0,.003),(.002,-.005,-.021),(-.004,.004,-.049),(.005,.001,-.045-chain*(n-1)),(.002,0,-.069-chain*(n-1))],.003,'rope',6)
        for i in range(n):
            t=2.41*i+2*k
            z0=-.059-chain*i
            if bulbs:
                p=(.022*cos(t),.022*sin(t),z0)
                a=u(.024,.031)
                garlic(p,a,rot(t+pi/2)@rot(u(.72,1.13),'X'),18)
            else:
                p=(.009*cos(t),.009*sin(t),z0)
                pepper(p,u(.071,.101),u(.009,.015),rot(t+pi/2)@rot(pi-u(.417,.867),'X'))
            tube([(0,0,z0+.022),p],.0022,'buff',5)
        ob=B.flush('braided_garlic' if bulbs else 'dry_chillies',(x,y,z-.016))
        action(ob,1,[(f,.041*sin(f*.118+k)+.02*sin(f*.164+k*2)+.07*math.exp(-((f-37+k)/11)**2)) for f in range(-2,129,6)])
        action(ob,2,[(f,.136*sin(f*.096+k*1.6)) for f in range(-2,129,10)])

def basket(a,h,i):
    # Rattan warp and over-under reed ribbons with a bound lip
    turn(O,[(a*.729,.002),(a*.773,.019),(a*.978,h-.014),(a*.976,h),(a*.945,h),(a*.711,.013)],'parcel',22)
    count=[9,8,8,14,11,14,10][i]
    n=26 if i in (3,5) else 18
    def rad(t): return a*(.748+.25*t)
    def f(t,b,d):
        r=rad(t)+d
        return r*cos(b),r*sin(b),h*t
    for k in range(count):
        rows=[]
        col=choice(['parcel','bamboo','buff','bamboo'])
        for j in range(n*2+1):
            b=tau*j/(n*2)
            dh=.013*cos(3*b)*sin(k)
            d=.0046*cos(pi*(j*.5+k))
            rows.append([f((k+.5+s)/count+dh,b,d) for s in [-.5,-.438,.422,.5]])
        grid(rows,['buff' if j%7==1 else col for j in range(n*2)],False,s=False)
    for j in range(n):
        t=tau*j/n
        rows=[]
        for q in range(count+1):
            d=.0046*(-1)**(j+q)+.001
            rows.append([f(q/count,t+.077*s,d) for s in (-.7,.7)])
        grid(rows,choice(['buff','bamboo','parcel']),False)
    hoop((0,0,h-.003),a,.007,'bamboo',40)
    hoop((0,0,h-.014),a*.985,.003,'rope',36)
    hoop((0,0,.009),a*.768,.006,'rope',36)
    for j in range(n):
        t=tau*j/n
        tube([f(1.02,t,-.006),f(1.006,t,.006),f(1-.12,t,.004),f(.87,t,-.012)],.0023,'buff',4,False)
    for s in (-1,1):
        tube([(s*(a-.018+.022*sin(j*pi/14)),.056*cos(j*pi/14),h-.041+.089*sin(j*pi/14)) for j in range(15)],.006,'bamboo',7)
    oval((0,0,h-.039),(a*.924,a*.933,.043),'parcel',16,5)
    # Different consignments. An already picked-over one nearest the stove.
    if i in (3,5):
        for j in range(12):
            t=j*2.399
            d=sqrt(j/12)*a*.66
            p=(d*cos(t),d*sin(t),h+.064-.062*d/a+u(-.007,.004))
            if i==3:
                ginger(p,rot(u(0,6))@rot(u(-.64,.61),'Y'),3)
            else:
                oval(p,(u(.029,.042),.036,.036),choice(['honey','mustard','clay','maroon']),11,6)
                oval((p[0],p[1],p[2]+.034),(.007,.008,.003),'green',6,3)
    elif i in (1,4):
        for j in range(11):
            d=sqrt(j/11)*a*.64
            oval((d*cos(j*2.4),d*sin(j*2.4),h+.044-.041*d/a),(u(.029,.042),.036,.032),choice(['paper','buff','parcel']),8,5)
    else:
        for j in range(10):
            a0=tau*j/10
            d=a*.71
            tube([(0,0,h-.016),(d*cos(a0),d*sin(a0),h+.036)],[.025,.012],choice(['green','choy','rib']),7)

def parcel(a,h,m):
    # Kraft-paper parcels cinched with a cord and folded over at the top
    rings=[]
    phase=u(-.45,.46)
    for f,j,r in [(.828,0,.986),(.932,.031,1),(1,.115,1),(.956,.328,1),(.947,.545,.94),(1,.661,.884),(.913,.761,.641),(.892,.881,.174),(.91,.977,.124),(.913,1,.084)]:
        row=[]
        for k,(x,y) in enumerate(circle(22)):
            tx=math.copysign(abs(x)**.366,x)
            ty=math.copysign(abs(y)**.345,y)
            x1=a*(tx*f*(1+.031*sin(k*4+j*6)+u(-.039,.031))+.118*j*phase)
            y1=a*(ty*f*r*u(.92,1.08)+.113*sin(j*6+phase))
            z1=h*j*(1+.028*sin(6*j+3*k)+u(-.018,.016)+phase*.15*tx)
            row.append((x1,y1,z1))
        rings.append(row)
    grid(rings,[m,m,m,m,m,m,m,'parcel',m],True,True,False)
    for k in [5,16]:
        path=[(x,y*1.054,z+.001) for x,y,z in [row[k] for row in rings]]
        tube(path,.0024,'rope',5)
    for j in [3,4]:
        tube([(x*1.009,y*1.009,z) for x,y,z in rings[j]+[rings[j][0]]],.00185,'bamboo',5)
    tube([rings[-1][16],rings[-1][5]],.0027,'rope',5)
    for k in range(11,22):
        a1=rings[-1][k]
        b=rings[-1][(k+1)%22]
        tube([a1,b],.0026,'buff',4)
    for s in (-1,1):
        tube([(0,0,h),(.035*s,-.017,h+.012),(.041*s,0,h+.029),(.023*s,.006,h+.021),(0,0,h),(-.062*s,.02,h-.049)],.002,'rope',6)

def pantry():
    R.seed(SEED+237)
    # Item groups, x origins, depth staggered to open views through the rack.
    for l,z in enumerate(SHELF_Z):
        z=max(z,.4625)
        for j in range(CLAMPS):
            x=RACK_X[0]+.094+(RACK_X[1]-RACK_X[0]-.188)*j/(CLAMPS-1)+u(-.018,.018)
            if j%3==0:
                box((x,RACK_Y[0]-.002,z-.017),(.033,.008,.031),'zinc',.001)
            pin((x,RACK_Y[0]-.006,z-.016),.005,choice(['iron','brass','wire']))
    B.flush('hardware')
    for i,(l,x) in enumerate([(1,-1.69),(1,-1.437),(2,-.86),(2,-.618),(2,-.341),(3,-1.68),(3,-1.436),(4,.692)]):
        stack(x,u(-.666,-.509),SHELF_Z[l]+(.0034 if i in (2,5) else 0),i)
    for i,(l,x) in enumerate([(1,-.79),(2,.106),(3,-1.108),(4,-.873)]):
        for j in range(BOTTLES[i]):
            y=u(-.701,-.5)
            # A broken double rank. Short bottles are pulled forward.
            if i==1: y=[-.652,-.571,-.7,-.602][j]
            if i==2: y=[-.58,-.675,-.57][j]
            if i==3: y=[-.59,-.68,-.607,-.635,-.682,-.598][j]
            x0=x+j*(.105 if i<3 else .091)+.014*sin(i+j*4)
            B.place((x0,y,SHELF_Z[l]),rot(u(-.33,.24)))
            bottle(u(.223,.329),choice(['amber','soy','bottle','bottle']),batch=sum(BOTTLES[:i])+j)
        B.flush('vinegar')
    for i,(l,x) in enumerate([(0,-.384),(1,.713),(4,-1.81)]):
        for j in range(JARS[i]):
            B.place((x+(.204 if i<2 else .184)*j,u(-.657,-.468),SHELF_Z[l]),rot(u(-.56,.39)))
            jar(u(.068,.089),u(.175,.321),j)
        B.flush('storage')
    for i,(l,x) in enumerate([(1,-.148),(2,.62),(3,-.493),(4,1.204)]):
        for j in range(TINS[i]):
            tip=j==2 and i in (2,3)
            yc=u(-.696,-.57)
            if i==2: yc=[-.673,-.614,-.719,-.637][j]
            B.place((x+j*.126,yc,SHELF_Z[l]+(.0538 if tip else 0)),rot(u(-.19,.3))@rot(-pi*.5 if tip else 0,'X'))
            tin(u(.095,.171),choice(['red','maroon','cobalt','sea','brass']))
        B.flush('tobacco')
    for i,(l,x) in enumerate([(3,.173),(3,.403),(4,.114),(4,.369)][:THERMOSES]):
        yc=u(-.66,-.506)
        if i==2: yc=-.523
        B.place((x,yc,SHELF_Z[l]),rot(u(-.73,.35)))
        thermos(u(.295,.354),['red','sage','maroon','cobalt'][i])
        B.flush('vacuum')
    for i,(l,x) in enumerate([(0,-1.652),(0,-1.287),(0,.948),(2,-1.574),(3,1.44),(4,-.178),(4,.979)][:BASKETS]):
        a=[.172,.164,.177,.174,.162,.147,.116][i]
        yc=u(-.596,-.54)
        if i==4: yc=-.511
        B.place((x,yc,SHELF_Z[l]),rot(u(-.5,.5)))
        basket(a,a*u(.89,1.26),i)
        B.flush('wicker')
    for l,x in [(0,-.96),(0,-.712),(1,-1.139),(1,1.517),(2,1.096),(2,1.35),(2,1.58),(3,.671),(3,1.146)][:PARCELS]:
        yc=u(-.641,-.51)
        if l==3 and x>1:yc=-.485
        B.place((x,yc,SHELF_Z[l]),rot(u(-.38,.32)))
        parcel(u(.07,.095),u(.167,.285),choice(['paper','parcel','buff','rose']))
        B.flush('groceries')

def sticks(x,y,i):
    state=R.getstate()
    R.seed(SEED+731+i)
    B.place((x,y,Z-.00065),rot([.57,-.21,.54][i]))
    a=.044
    m=['red','sea','bamboo'][i]
    turn(O,[(a*.88,0),(a,.006),(a,.115),(a+.002,.123),(a+.002,.129),(a-.004,.13),(a-.004,.027)],m,36)
    for h in [.014,.11]:
        hoop((0,0,h),a,.002,'brass',36)
        hoop((0,0,h+.006),a,.0012,'wire',36)
    if i==2:
        for j in range(23):
            t=tau*j/23
            box((a*cos(t),a*sin(t),.063),(.0025,.0108,.104),choice(['bamboo','buff','bamboo']),.00083,rot(t))
        for j in range(4):
            hoop((0,0,.022+.003*j),a+.001,.0019,'rope',32)
    else:
        def art(x,y):
            theta=x/.044
            return (.04484*sin(theta),-.04484*cos(theta),.064-y)
        for sign in (-1,1):
            mark_disc(art,'mustard',.044*sign,.003,.0024,.0023)
            for j in range(5):
                a0=tau*j/5
                mark_disc(art,'paper',.044*sign+.008*cos(a0),.003+.009*sin(a0),.0036,.005,8)
        if not i:
            # Hand painted good-fortune diamond
            paint([(0,-.034),(.031,0),(0,.034),(-.031,0),(0,-.034)],art,'mustard',.00156)
            writing('\u5409',art,'paper',0,.039,False,.063)  # Good luck
        else:
            for j in range(8):
                paint([(-.023+j*.004,.031),(-.019+j*.004,-.015),(-.025+j*.007,-.026)],art,'sage',.00087)
        for j in range(21):
            t=u(-1.37,1.26)
            z=choice([u(.005,.021),u(.098,.123)])
            oval((a*cos(t-pi/2),a*sin(t-pi/2),z),(.00056,u(.001,.004),u(.001,.0036)),choice(['wire','brass','tin']),7,3,rot(t-pi/2))
    for j in range(STICK_COUNTS[i]):
        t=j*2.4
        d=.037*sqrt((j+.5)/STICK_COUNTS[i])
        h=u(.217,.292)
        p=V((d*cos(t)*.364,d*sin(t)*.364,.022))
        q=V((d*cos(t)*1.62-.003,d*sin(t)*1.63,h))
        m=choice(['bamboo','wood','maroon','wood','wood'])
        tube([p,p.lerp(q,.5),p.lerp(q,.987),q],[.0022,.0031,.00371,.00337],m,8)
        if m in ('maroon','wood') and j%3:
            for g in [.901,.922,.93]:
                tube([p.lerp(q,g),p.lerp(q,g+.007)],.00378,'brass' if j%4 else 'ink',8)
        elif j%4==0:
            tube([p.lerp(q,.775),p.lerp(q,.945)],.00365,'red',7)
    B.flush('chopsticks')
    R.setstate(state)

def spoon(p,heading=0,lift=0,m='milk',size=1):
    # Single folded profile from heel of the spoon to the upturned shank.
    rr=rot(heading)@rot(-lift,'Y')
    rows=[]
    prof=[(-32,3,11,2),(-29,11,4,9),(-21,18,1,14),(-10,21,0,16),(4,20,0,15),(14,17,1,13),(23,12,4,11),(31,9,8,8),(42,8,14,4),(61,7,23,2),(92,9,32,2),(103,11,34,2),(110,9,37,2),(114,3,41,2)]
    for x,w,z,h in prof:
        row=[]
        for s in [0,1]:
            for j in range(-5,6):
                t=j/5 if not s else -j/5
                row.append(V(p)+rr@V((x,w*t,z+h*t*t+3*s))*size*.001)
        rows.append(row)
    grid(rows,m,True,True)
    def line(p1,p2,mat,w):
        tube([V(p)+rr@V(q)*size*.001 for q in (p1,p2)],w,mat,6)
    for x,z in [(90,37),(95,38)]:
        line((x,-8,z),(x,8,z),'cobalt',.00086*size)
    oval(V(p)+rr@V((.104,0,.039))*size,(.003*size,.002*size,.00096*size),'cobalt',8,3,rr)

def bowlprofile(r,h):
    return [(r*a,h*j) for a,j in [(.385,0),(.41,.016),(.412,.09),(.45,.107),(.51,.129),(.61,.19),(.725,.32),(.817,.473),(.887,.645),(.938,.804),(.945,.827),(.959,.867),(.971,.889),(.991,.948),(1,.978),(.992,.999),(.972,1.008),(.952,.987),(.918,.879),(.794,.523),(.683,.358),(.542,.24),(.364,.191),(.02,.186)]]

def crockery(r,h,m,band,n=36,chip=0):
    prof=bowlprofile(r,h)
    if n==30:
        prof[-3:]=[(r*.536,h*.319),(r*.39,h*.276),(r*.02,h*.274)]
    rows=[]
    for i,(radius,z) in enumerate(prof):
        row=[]
        for j,(a,b) in enumerate(circle(n)):
            w=0
            if chip and i in (13,14,15,16,17,18):
                k=min(abs(j-chip),abs(j-chip-n),abs(j-chip+n))
                if k<2: w=(.124 if k==0 else .022)*[.19,.54,1,.98,.79,.16][i-13]
            row.append((a*(radius-w*r*.34),b*(radius-w*r*.34),z-h*w+r*.0035*sin(j*tau*3/n+.3)))
        rows.append(row)
    grid(rows,[band if j in (2,10,14,17) else m for j in range(len(prof)-1)],True,True)
    if chip:
        offset=len(B.m)-n*(len(prof)-1)-2
        for i in [13,14,15,16,17]:
            for j in (chip-1,chip):
                B.m[offset+i*n+j]=B.slots.setdefault('rope' if i==14 else 'buff',len(B.slots))
        if n>=30:
            # Expose dark clay in the notched lip and a narrow food-stained fault.
            if n==30:
                for idx in [13,14]:
                    for step in (chip-1,chip):
                        face=[rows[idx][step],rows[idx][step+1],rows[idx+1][step+1],rows[idx+1][step]]
                        pt=V(rows[14][chip])
                        points=[V(v).lerp(pt,.42)+V((0,-.0009,0)) for v in face]
                        B.geo(points,[(0,1,2,3)],'soy',False)
            path=[V(rows[i][chip])+V((.0006,-.0013,0)) for i in [13,12,11,10,9]]
            path[-2].x+=.002
            tube(path,[.0016,.00094,.0007,.00062,.00036],'rope',4)
    return prof

def ceramic_map(prof,theta):
    def fn(x,y):
        h=max(-y,.001)
        for i in range(1,16):
            if prof[i][1]>=h: break
        r1,z1=prof[i-1]; r2,z2=prof[i]
        r=r1+(r2-r1)*(h-z1)/(z2-z1)+.00065
        t=theta+x/prof[9][0]
        return (r*sin(t),-r*cos(t),h)
    return fn

def rooster(prof):
    # Painted in underglaze, brush strokes mapped onto the actual turned profile.
    fn=ceramic_map(prof,.526)
    def stroke(p,m,w):
        paint([(a*.001,-b*.001) for a,b in p],fn,m,w*.001)
    for i in range(8):
        x=-76+i*21
        stroke([(x,29+sin(i*.9)*3),(x+6,31+cos(i)*2),(x+14,30)],'sea',1.1)
    for d in [-1,1]:
        stroke([(4*d,41),(7*d,33),(7*d-5,32)],'mustard',1.3)
        stroke([(7*d,33),(7*d+5,32)],'mustard',1)
    for i in range(6):
        stroke([(9,44),(25,53+i*1.5),(37+i*3,56+i*.67),(46+i*3,52-i*.83),(46+i*3,45-i*1.63)],['cobalt','sea','ink'][i%3],2.6)
    for i in range(5):
        stroke([(-21,55-i*2),(-11,49-i*1.8),(5,46-i*1.74),(17,49-i*2.1),(25,53-i*1.8)],'ink' if i%2 else 'cobalt',2.9)
    for i in range(5):
        stroke([(-22+i*1.8,59),(-22+i*2.3,53),(-18+i*2.6,47),(-11+i*3,43)],'red',2.9)
    stroke([(-20,59),(-24,61),(-22,63),(-18,60),(-16,63),(-16,59),(-12,62)],'maroon',2)
    stroke([(-24,55),(-30,54),(-24,53)],'mustard',1.4)
    mark_disc(fn,'ink',-.021,-.056,.0015,.0015,8)
    for i in range(3):
        stroke([(-7,48+i),(4,45+i),(13,47+i*2)],'sea',1.1)
    for i in range(7):
        stroke([(-62,31),(-65+i*3,38+i),(-72+i*8,43+18*sin(i*.51))],choice(['sea','cobalt']),1.47)
    for a in [-1.1,2.19,3.46]:
        f=ceramic_map(prof,a)
        for j in range(3):
            paint([(-.018+.009*j,-.031),(.004,-.045),(.014+.006*j,-.058)],f,'sea',.0018)
        for j in range(4):
            mark_disc(f,'red',-.016+.007*j,-.054-.003*sin(j),.004,.005,9)

def scallion(p,r,n):
    x,y,z=p
    for j in range(n):
        t=u(0,tau)
        w=u(.0023,.0041)
        d=u(.001,r)
        points=[]
        for i in range(9):
            a=i*.78
            points.append((x+d*cos(t)+w*cos(a),y+d*sin(t)+w*sin(a)*.73,z+.0014*sin(a)+.0003*cos(3*a)))
        tube(points,u(.00075,.00132),choice(['choy','rib','green']),4,False)

def served():
    B.place((.028,-2.383,Z-.0006))
    prof=crockery(.119,.096,'ivory','cobalt',78,60)
    rooster(prof)
    turn(O,[(.082,.044),(.107,.079),(.111,.085),(.107,.083),(.1,.082),(.001,.082)],'soup',60)
    for i in range(13):
        a=u(-.032,.019)
        b=u(-.025,.029)
        rx,ry=u(.031,.063),u(.032,.053)
        tube([(a+rx*cos(t),b+ry*sin(t)+.006*sin(i+t*3),.083+.004*cos(t*5+i)+.003*sin(3*t+i)) for t in [j*.287+i for j in range(22)]],.0017,'noodle',5)
    for i in range(4):
        rr=rot(-.45)@rot(.24,'Y')
        x=-.058+.019*i
        y=-.007-.012*i
        oval((x,y,.089),(.024,.027,.008),'rededge',11,6,rr)
        oval((x,y,.091),(.021,.024,.007),'loin',13,6,rr)
        oval((x-.01,y+.009,.096),(.005,.013,.002),'fat',8,4,rr)
    scallion((.038,.023,.091),.041,22)
    for i in range(47):
        a=u(0,tau)
        d=u(.051,.1)
        w=u(.0009,.0031)
        oval((cos(a)*d,sin(a)*d,.08235),(w,w,.00048),choice(['honey','soup','chili','tea']),7,3)
    spoon((-.059,.022,.072),2.38,.31,'milk',1.12)
    for x in [-1,1]:
        tube([(-.09+.002*x,-.059+x*.005,.099),(.152+.001*x,.029+.008*x,.103)],[.00255,.00375],'wood',8)
        for k in [0,1]:
            tube([(.126+.006*k,.019+.008*x+.002*k,.1025),(.128+.006*k,.020+.008*x+.002*k,.1025)],.00381,'brass',8)
    B.flush('chicken_bowl')

def dipping_pot(i):
    a=[.045,.047,.046,.044,.048][i]
    h=[.083,.102,.096,.085,.091][i]
    m=['celadon','amber','ivory','celadon','maroon'][i]
    l=['sea','brass','cobalt','red','brass'][i]
    turn(O,[(a*r,h*j) for r,j in [(.73,0),(.78,.022),(.8,.099),(.91,.118),(1,.212),(1,.668),(.977,.74),(.91,.802),(.892,.868),(.942,.91),(.942,.94),(.85,.946),(.82,.898),(.81,.785),(.87,.609),(.85,.205),(.32,.136)]],[m,m,l,m,m,m,m,m,l,l,m,m,m,m,m,m],34)
    # Salt, chili, ginger, sauce and oil
    label(a,h*.232,h*.412,['paper','red','paper','rose','mustard'][i],['\u76d0','\u8fa3','\u59dc','\u9171','\u6cb9'][i],1,i==2,.28)
    if i in (0,3):
        turn((.002,0,.928*h),[(a*.95,0),(a*.968,.005),(a*.918,.009),(.021,.014),(.009,.017),(.008,.023),(.012,.026),(.009,.031)], [m,l,m,m,m,l,l],30)
    else:
        can((0,0,h*.763),a*.82,h*.052,['ivory','chili','rib','soy','soup'][i],26)
        spoon((0,0,.774*h),[0,1,1.83,0,.48][i],u(.46,.79),'tin' if i!=2 else 'ivory',.835)
        for j in range(18):
            t=u(-pi,pi)
            d=u(.018,.034)
            box((d*cos(t),d*sin(t),.821*h),(.005,.003,.005),choice(['honey','chili','egg']) if i==1 else choice(['rib','green','choy']) if i==2 else 'soup',0,rot(t))
        if i==1:
            for t in [-.67,-.622,.81]:
                tube([(r*sin(t),-r*cos(t),h*k) for r,k in [(.041,.94),(.045,.92),(.044,.845),(.045,.795),(.047,.738),(.048,.665),(.048,.508)]],[.003,.003,.002,.0012,.0013,.0017,.0024],'chili',5)

def cruet(i):
    h=[.207,.236,.19,.209][i]
    m=['soy','bottle','amber','celadon'][i]
    a=[.037,.039,.041,.036][i]
    fin=['red','brass','ivory','sea'][i]
    turn(O,[(r*a,t*h) for r,t in [(.88,0),(.91,.009),(1,.025),(1,.485),(.98,.511),(.89,.565),(.61,.625),(.499,.68),(.42,.808),(.456,.85),(.426,.871)]],m,32)
    for f in [.044,.465]: hoop((0,0,h*f),a,.0013,fin,30)
    # Light soy sauce, rice vinegar, sesame oil and soybean oil
    label(a,h*.079,h*.344,['red','paper','mustard','paper'][i],['\u751f\u62bd','\u7c73\u918b','\u9999\u6cb9','\u8c46\u6cb9'][i],4,i==2,.25)
    turn((0,0,h*.85),[(.017,0),(.019,.005),(.018,.016),(.012,.017),(.008,.019)],fin,24)
    tube([(0,0,h*.857+.015),(-.006,0,h*.915+.011),(-.022,0,h*.976),(-.034,0,h)],[.008,.006,.005,.005],fin if i%2 else 'tin',10)
    oval((-.034,0,h),(.004,.004,.002),'ink',8,3)
    if i in (2,3):
        tube([(.019,0,.708*h),(.051,0,.717*h),(.061,0,.675*h),(.059,0,.527*h),(.036,0,.46*h)],.0055,m,8)

pot_centers=[]

def condiments():
    pot_centers.clear()
    B.place((.546,-2.352,Z),rot(-.039))
    box((0,0,.012),(.565,.262,.024),'wood',.004)
    for y in [-.127,.127]:
        box((0,y,.03),(.568,.013,.033),'wood',.0027)
        box((0,y-.006,.04),(.569,.0016,.004),'brass',.0004)
        for x in [-.265,-.101,.114,.269]:
            pin((x,y-.007,.021),.0038,'brass')
    for x in [-.278,.278]:
        box((x,0,.028),(.013,.253,.046),'wood',.0026)
        tube([(x,-.067,.043),(x,-.067,.062),(x,-.061,.071),(x,.059,.07),(x,.067,.064),(x,.067,.042)],.004,'brass',7)
        for y in [-.113,.113]:
            box((x,y,.041),(.016,.029,.018),'brass',.0012)
    B.flush('caddy')
    for i in range(POTS):
        B.place((.326+i*.107+u(-.003,.004)+[-.002,.004,-.003,.005,.001][i],-2.407-i*.005+u(-.006,.011)+[.011,-.006,.012,-.008,.007][i],Z+.0235),rot(u(-.23,.36)+[-.376,.204,-.128,.325,-.514][i]))
        pot_centers.append((B.p,B.r))
        dipping_pot(i)
    B.flush('dipping_sauces')
    for i in range(CRUETS):
        B.place((.359+i*.12+u(-.005,.007),-2.282-i*.004+u(-.019,.016),Z+.0233),rot(u(-.45,.54)))
        cruet(i)
    B.flush('cruets')

def ring_stain(x,y,r,z,m):
    a=u(0,tau)
    points=[]
    for j in range(37):
        f=a+j*tau/36*u(.917,.971)
        d=r*u(.95,1.055)
        points.append([(x+(d+w)*cos(f),y+(d+w)*sin(f),z+.00023) for w in [-u(.0003,.0027),u(.0007,.0029)]])
    grid(points,m,False,s=False)
    for i in range(3):
        oval((x+r*cos(a+i),y+r*sin(a+i),z+.00024),(u(.002,.008),u(.002,.006),.00022),m,7,3)

def teapot():
    B.place((.476,-1.876,Z),rot(.22))
    turn(O,[(.056,0),(.057,.007),(.061,.009),(.077,.018),(.088,.037),(.093,.073),(.092,.096),(.082,.123),(.068,.136),(.06,.14),(.06,.151)],'clay',37)
    for z in (.132,.148):
        hoop((0,0,z),.072 if z==.132 else .06,.002,'brass' if z==.132 else 'tea',37)
    turn((0,0,.151),[(.059,0),(.061,.004),(.056,.009),(.04,.017),(.015,.021),(.01,.029),(.015,.036),(.01,.04)],['tea','clay','clay','clay','clay','clay','tea'],28)
    tube([(-.069,0,.032),(-.099,0,.043),(-.115,0,.061),(-.122,0,.091),(-.13,0,.118),(-.143,0,.135),(-.154,0,.14)],[.028,.024,.022,.017,.012,.011,.013],'clay',14)
    oval((-.154,0,.141),(.008,.009,.002),'soy',12,4,rot(.51,'Y'))
    for side in (-1,1):
        tube([(side*.031,.001,.126),(side*.059,.0,.159),(side*.068,0,.161),(side*.078,0,.157),(side*.082,0,.114)],.008,'clay',9)
        hoop((side*.07,-.001,.155),.012,.0024,'brass',12,'Y')
    def arc(t): return (.081*cos(t),-.016*sin(t),.164+.099*sin(t))
    tube([arc(j*pi/26) for j in range(27)],.007,'bamboo',9)
    tube([arc(j*pi/26) for j in range(6,21)],.009,'rope',10)
    for i in range(28):
        a=(6+i*.52)*pi/26
        tube([V(arc(a-.017))+V((.009*cos(a)*x,.009*y,.009*sin(a)*x)) for x,y in circle(10)+[(1,0)]],.0017,'bamboo',4,False)
    f=lambda x,y:(.0935*sin(x/.093),-.0935*cos(x/.093),.083-y)
    writing('\u8336',f,'buff',0,.053)  # Tea
    B.flush('yixing')

def tea_service():
    teapot()
    B.place((.765,-1.909,Z),rot(.12))
    box((0,0,.011),(.306,.334,.022),'wood',.004)
    for i in range(13):
        box((.021*(i-6),0,.022),(.017,.31,.005),'bamboo' if i%3 else 'buff',.001)
    for s in [-1,1]:
        box((.142*s,0,.026),(.014,.338,.019),'wood',.003)
        box((0,.162*s,.026),(.299,.012,.018),'wood',.002)
    B.flush('tea_board')
    for j in range(TEA_CUPS):
        i=[0,1,3,4,5,7,8,6][j]
        xy=rot(.12)@V((.092*(i%3-1)+u(-.004,.004),.104*(i//3-1)+u(-.007,.008),0))
        x=.765+xy.x; y=-1.909+xy.y
        r=u(.035,.043)
        h=u(.043,.057)
        if i in [5,6]:
            B.place((x,y,Z+.024+h),rot(pi,'X'))
            crockery(r,h,'celadon','sea',21,0)
        else:
            B.place((x,y,Z+.024))
            crockery(r,h,'milk' if i%2 else 'ivory',choice(['maroon','cobalt']),23,17 if i in (0,3) else 0)
            turn(O,[(r*.71,h*.42),(r*.88,h*.737),(r*.86,h*.701),(.001,h*.69)],'tea',21)
    B.flush('oolong_cups')
    for j,(x,y) in enumerate([(.612,-2.141),(.552,-2.137),(.49,-2.062),(.893,-2.237),(.926,-2.331),(.2,-2.227),(-.142,-2.462),(.145,-2.47)]):
        ring_stain(x,y,u(.022,.039),Z,'tea' if j%3==0 else 'wet_mark')
    B.flush('tea_rings')

def cleaver():
    # One blade still stuck in the block. Scaled wood tang, three flush pins.
    B.place((-.089,-1.883,Z+.051),rot(.181)@rot(-.087,'Y'))
    box((-.043,0,.055),(.186,.0048,.102),'steel',.0015)
    box((-.043,0,.006),(.186,.0037,.012),'tin',.0012)
    box((-.044,0,.105),(.188,.006,.005),'zinc',.001)
    pin((-.117,-.002,.088),.006,'iron')
    pin((-.117,-.005,.088),.004,'ink')
    tube([(.037,0,.085),(.086,0,.084),(.17,0,.089)],.009,'iron',9)
    tube([(.058,0,.085),(.067,0,.084),(.09,0,.084),(.167,0,.09),(.178,0,.09)],[.013,.018,.016,.019,.016],'wood',14)
    for i in range(3):
        pin((.077+i*.039,-.016,.084+i*.002),.004,'brass')
    for i in range(33):
        x=u(-.128,.032)
        tube([(x,-.00245,.011),(x+.008,-.00245,u(.015,.06))],u(.0001,.00047),choice(['zinc','tin']),4)
    B.flush('chopper')

def tongs():
    B.place((-.169,-2.088,Z+.064),rot(.391))
    for sign in [-1,1]:
        path=[(0,0,.003),(.026,sign*.006,.003),(.158,sign*.013,.012),(.197,sign*.018,.007),(.218,sign*.013,.004)]
        rows=[]
        for i,p in enumerate(path):
            width=.012 if i>=3 else .008
            rows.append([(p[0],p[1]+b*.001,p[2]+a*width) for a,b in circle(8)])
        grid(rows,'tin',True,True)
        for j in range(7):
            box((.199+.003*j,sign*.014,.004+.003*j),(.004,.005,.008),'zinc',.0012)
        box((.082,sign*.01,.007),(.093,.006,.021),'maroon',.002,rot(sign*.049))
    B.flush('tongs')

def chopping():
    x,y=-.075,-1.943
    B.place((x,y,Z-.0007))
    turn(O,[(.169,0),(.181,.003),(.188,.012),(.189,.051),(.185,.057),(.178,.059)],['wood','bamboo','buff','bamboo','bamboo'],50)
    hoop((0,0,.018),.189,.003,'iron',52)
    for j in range(44):
        a=u(-.065,.1); b=u(-.125,.1)
        tube([(a,b,.059),(a+u(-.02,.018),b+u(.013,.065),.059)],.00062,'parcel',4)
    for j in range(6):
        rr=rot(-.615)@rot(.19,'Y')
        oval((-.106+j*.012,.018-j*.005,.063+j*.002),(.037,.034,.011),'rededge',12,6,rr)
        oval((-.106+j*.012,.018-j*.005,.065+j*.002),(.035,.032,.011),'loin',12,6,rr)
    scallion((.069,.016,.061),.043,21)
    B.flush('chopping_block')
    cleaver()
    tongs()
    # Rinsed china soup spoons in an old enamel beaker.
    B.place((.235,-1.836,Z-.0007))
    turn(O,[(.05,0),(.055,.005),(.056,.013),(.055,.095),(.058,.101),(.058,.105),(.054,.105),(.052,.101),(.051,.007)],['cobalt','ivory','ivory','ivory','cobalt','cobalt','cobalt','ivory'],32)
    for j in range(SPOONS_IN_MUG):
        t=j*2.4
        spoon((.02*cos(t),.02*sin(t),.035),t,1.003+u(-.11,.22),'milk' if j%3 else 'celadon',1.25)
    B.flush('rinsed_spoons')

def money(p,r,m):
    x,y,z=p
    can(p,r,.0023,m,18,.00036)
    hoop((x,y,z+.00225),r*.895,.00043,'brass' if m=='tin' else 'tin',18,'Z',4)
    def f(a,b):return (x+a,y-b,z+.00249)
    writing(choice(['1','2','5']),f,'wire',0,.011,False,.063)

def till():
    B.place((1.198,-2.406,Z-.0002),rot(-.073))
    # Old biscuit tin, lid under it. Red and gold miniature of mountains.
    box((0,.004,.009),(.291,.189,.018),'maroon',.004)
    box((0,0,.016),(.284,.178,.008),'brass',.003)
    for s in [-1,1]:
        box((0,s*.088,.043),(.283,.004,.061),'red',.0012)
        box((s*.14,0,.043),(.004,.177,.061),'maroon',.0014)
        box((s*.141,0,.073),(.005,.181,.005),'brass',.0014)
        box((0,s*.088,.073),(.283,.005,.004),'tin',.0011)
    for x in [-.089,.072]:
        box((x,0,.04),(.004,.17,.051),'zinc',.0011)
    def face(x,y): return x,-.09034,.043-y
    border(face,'mustard',0,0,.265,.045,.0016)
    writing('\u5c71\u6c34',face,'paper',-.002,.032,False,.057)  # Mountains and Rivers
    for s in [-1,1]:
        for i in range(3):
            path=[(s*(.042+j*.004),-.008*sin(.54*j+i)-.003*cos(j*.97)+.004*i) for j in range(22)]
            paint(path,face,'mustard' if i==0 else 'maroon',.0019)
    box((0,-.092,.012),(.036,.004,.015),'tin',.001)
    box((0,-.095,.011),(.013,.003,.004),'iron',.001)
    for i in range(15):
        x=u(-.131,.131)
        rect(face,choice(['tin','maroon','wire']),x,u(-.026,.022),u(.002,.012),u(.0007,.0019))
    for j in range(12):
        x=u(-.021,.009); y=u(-.04,.029); a=u(-.14,.17)
        rows=[]
        for i in range(10):
            row=[]
            for k in range(5):
                dx=(i/9-.5)*.105;dy=(k/4-.5)*.051
                row.append((x+dx*cos(a)-dy*sin(a),y+dx*sin(a)+dy*cos(a),.021+.0026*j+.004*sin(i*.7+j*.05)+.003*cos(k*1.1)+.014*(i/9)**5))
            rows.append(row)
        grid(rows,choice(['paper','sage','rose','parcel']),False)
    for j in range(COINS):
        if j<14:
            k=j//4
            p=(.102+u(-.003,.003),-.064+.042*k+u(-.002,.002),.0194+(j%4)*.00235)
        else:
            p=(-.114,u(-.056,.065),.0193)
        money(p,u(.009,.014),choice(['tin','brass','brass']))
    B.flush('biscuit_tin')
    for j in range(SIDE_COINS):
        money((1.391+.042*(j%4)+u(-.005,.005),-2.522+(j//4)*.024+u(-.003,.003),Z-.00014),u(.009,.014),choice(['brass','tin']))
    B.flush('change')

def counter_dirt():
    # Dark soy runs, ginger and three lost chopsticks at the near lip.
    for j in range(3):
        x,y,a=[(-.24,-2.496,-.097),(-.247,-2.514,.205),(.848,-2.502,.99)][j]
        choice(['wood','bamboo','maroon'])  # keep the spill seed independent of the finish
        offset=.005 if j==1 else 0
        tube([(x,y,Z+.003+offset),(x+.218*cos(a),y+.218*sin(a),Z+.003)],[.0038,.0022],['bamboo','maroon','bamboo'][j],7)
        for k in range(3):
            l=.009+k*.005
            tube([(x+d*cos(a),y+d*sin(a),Z+.003+offset*(1-d/.218)) for d in (l,l+.002)],.00384,'red' if j!=1 else 'butter',7)
    for i in range(CRUMBS):
        x,y=choice([(-.169,-2.374),(.155,-2.409),(.854,-2.373),(.512,-2.505),(.236,-2.15),(.013,-2.153),(1.492,-2.39)])
        x+=u(-.093,.087)
        y+=u(-.053,.057)
        if y<COUNTER_Y[0]+.009: y+=.052
        a=u(.0011,.0036)
        oval((x,y,Z+.00073),(a*.794,a*1.475,.00128),choice(['green','egg','rib','clay','chili','noodle']),6,3,rot(u(0,pi)))
    for i in range(GREASE):
        x,y=choice([(-.169,-2.394),(.191,-2.431),(.89,-2.344),(.29,-2.182),(.061,-2.148)])
        oval((x+u(-.04,.04),y+u(-.05,.05),Z+.00013),(u(.017,.048),u(.008,.029),.00017),'wet_mark',13,3)
    for i in range(SPILLS):
        x,y=choice([(-.109,-2.358),(.169,-2.392),(.888,-2.413),(.203,-2.179),(.07,-2.205)])
        x+=u(-.047,.04)
        y+=u(-.038,.04)
        a=u(-pi,pi)
        d=u(.022,.087)
        rows=[]
        for j in range(9):
            w=u(.0009,.005)
            rows.append([(x+j/8*d*cos(a)+side*w*sin(a),max(-2.537,y+j/8*d*sin(a)-side*w*cos(a)),Z+.00028) for side in [-1,1]])
        grid(rows,choice(['tea','wet_mark','soup','tea']),False)
    for i in range(DROPS):
        x,y=choice([(-.141,-2.402),(.206,-2.441),(.896,-2.405),(.207,-2.151),(.021,-2.215),(1.498,-2.44)])
        a=u(.00086,.0034)
        oval((x+u(-.089,.082),y+u(-.079,.081),Z+.0003),(a,a*u(.96,1.37),a*.74),'water',7,4)
    B.flush('splashes')

def counter():
    R.seed(SEED+381)
    mat('wet_mark',(.142,.107,.064),.149,.58,121,.54,.00018)
    for i,p in enumerate([(GOODS_X[0]+.093,-2.313),(.195,-2.084),(GOODS_X[1]-.138,-2.43)]): sticks(*p,i)
    served()
    condiments()
    tea_service()
    chopping()
    till()
    counter_dirt()

# Paper forms. All ink and ruled lines share the paper's deformation.

def rustle(ob,h,index,amount):
    basekey=ob.shape_key_add(name='GOODS_flat')
    keys=ob.data.shape_keys
    keys.name=ob.name+'_deform'
    for mode in range(2):
        key=ob.shape_key_add(name=['GOODS_draft','GOODS_corner'][mode])
        phase=index*.83
        for j,v in enumerate(basekey.data):
            x,y,z=v.co
            f=min(1,max(0,-z/h))
            if mode==0:
                key.data[j].co.y-=amount*(f**1.67)*(1+.14*cos(4*f+phase))
                key.data[j].co.z+=amount*.22*f*f
                key.data[j].co.x+=amount*.546*f*f
            else:
                key.data[j].co.y+=amount*f**2*(x*12+.41*sin(f*7+phase))*.69
                key.data[j].co.z+=amount*f**3*.32*sin(f*8+phase+x*21)
                key.data[j].co.x+=amount*.19*f*f*sin(3*f+phase)
        for f in range(-4,130,3 if mode else 4):
            gust=math.exp(-((f-37)/11)**2)+math.exp(-((f-93)/12)**2)
            if mode:
                key.value=.49+.263*sin(.4*f+phase*2)+.176*cos(f*.56+phase)
            else:
                key.value=.331+.173*sin(.242*f+phase)+.154*cos(.512*f+phase)+.334*gust+.066*cos(f*.87+index)
            key.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name=ob.name+'_flutter'

def order_ticket(x,y,z,i,standing=False):
    w=u(.067,.082)
    h=u(.127,.197) if not standing else u(.073,.118)
    sign=choice([-1,1])
    curl=u(-.006,.006)
    def layer(d):
        def f(X,Y):
            v=Y/h
            fold=max(0,(.64*sign*X/w+v-.922))**2
            return (X+v*.008*sign,-d+curl*sin(7*v+i)*v-.017*v**4*(.64+sign*X/w)-.0024*cos(31*X)*v-.081*fold,-Y+.0025*sin(37*X+i)*v+.042*fold)
        return f
    m=['flaxpaper','rose','news','old_order','paper','news','rose','old_order','paper','flaxpaper','rose','news','paper'][i]
    if not standing:
        h*= [1.08,.92,.88,1,1.21,1.014,1,.9,1.06,1.19][i]
        sign=1 if i in (0,2,5,7,9) else -1
    sheet=layer(0)
    rows=[]
    for j in range(17):
        row=[]
        for k in range(13):
            u1=w*(k/12-.5)
            v=h*j/16
            if j==16:v+=u(-.003,.002)
            row.append(sheet(u1,v))
        rows.append(row)
    grid(rows,m,False)
    rule=layer(.00055)
    ink=layer(.0011)
    for k in range(7):
        rect(rule,'maroon',0,(.234+.11*k)*h,w*.9,.00119)
    for k in [-.455,.128,.45]:
        paint([(k*w,(.234+j*.11)*h) for j in range(7)],rule,'maroon',.00081)
    writing(str([12,14,16,17,19,22,31,36,38,41,45,47,52][i]),ink,'maroon',h*.143,w*.246,False,.079)
    for j in range(R.randint(1,4)):
        y1=h*(.297+j*.11)
        # Fragments of the menu lettering
        pt=choice(['\u4e09','\u4e94','\u4e8c','\u9762','\u6c64','\u52a0','\u53c9','\u8089','\u5c0f'])
        glyph(pt,ink,'ink',-w*.287,y1,.118*w,.064,.16)
        paint([(-w*.164+k*.0025,y1+u(-.004,.004)) for k in range(7)],ink,'ink',.00122)
        glyph(choice(['1','2','3']),ink,'ink',w*.278,y1,.163*w,.08,.26)
    if i%3!=1:
        paint([(-.006,h*.72),(.003,h*.799),(.024,h*.493)],ink,'maroon',.0012)
    for j in range(4):
        mark_disc(rule,'buff',u(-.032,.028),u(.23,.94)*h,u(.0007,.004),u(.0006,.004),7)
    if standing:
        # faded stamp on the back of the order forms
        def reverse(x,y):
            return layer(-.001)(x,.54*h-y)
        for x1 in [-.025,.025]:
            paint([(x1,.03),(x1,.017),(x1,-.018),(x1,-.032)],reverse,'buff',.0006)
        writing(str(31+i),reverse,'maroon',.006,w*.266,False,.067)
        rect(reverse,'maroon',0,.023,w*.61,.0012,6)
    if i in (1,6,8):
        # Three old orders filed on the spike. Their clips stay on the shelf.
        B.__init__()
        u(-.139,.138); u(-.138,.149); u(-.11,-.013)
        return
    if i in (0,2,5,7,10,11,12):
        state=R.getstate()
        stamp=layer(-.00155) if standing else layer(.00147)
        yy=.263*h if standing else h*.788
        xx=.015 if standing else -.012
        paint([(xx+.011*a,yy+.011*b) for a,b in circle(15)+[(1,0)]],stamp,'red',.00144)
        glyph('\u5409',stamp,'red',xx,yy,.014,.08,.16)  # Good luck
        R.setstate(state)
    ob=B.flush('order_%02d'%i,(x,y,z))
    ob.rotation_euler.y=u(-.139,.138)
    ob.rotation_euler.z=u(-.138,.149)
    ob.rotation_euler.x=u(-.11,-.013) if not standing else pi+.084
    ob.rotation_euler.y=[.155,0,-.096,-.06,.059,.168,0,.163,0,-.192,-.21,.033,.247][i]
    if not standing:ob.rotation_euler.x=-.098-.038*sin(i*1.15)
    rustle(ob,h,i,.068 if not standing else .017)

def orders():
    mat('old_order',(.481,.337,.116),.764,0,77,.49,.00042)
    R.seed(SEED+45)
    # Old spring clips under two of the shelves. The fan washes the loose ends.
    for i,(x,l) in enumerate([(-.29,3),(-.212,3),(-.138,3),(-.042,3),(.055,3),(-.837,4),(-.75,4),(-.478,4),(-.382,4),(-.313,4)]):
        z=SHELF_Z[l]-.009
        y=RACK_Y[0]-.009-(.006 if i in [1,9] else 0)
        order_ticket(x,y,z,i)
        box((x,y+.008,z-.01),(.016,.033,.015),'iron',.0014)
        box((x,y-.003,z-.004),(.018,.006,.032),'tin' if i%3 else 'brass',.001)
        pin((x,y-.005,z-.01),.003,'wire')
        tube([(x-.007,y,z-.003),(x-.007,y-.01,z+.008),(x-.004,y-.011,z+.012),(x+.004,y-.011,z+.012),(x+.007,y-.01,z+.008),(x+.007,y,z-.003)],.0012,'wire',5)
        B.flush('spring')
    for i in range(10,TICKETS):
        order_ticket(1.147+(i-10)*.037,-2.427+.029*(i-10),Z+.034,i,True)

def price_strips():
    R.seed(SEED+96)
    # Six hand-cut slips, two vertical specials, four smaller items on the lintel.
    # Roast pork, braised meats, flour, wontons, side dishes and an extra egg
    txt=['\u53c9\u70e7','\u5364\u5473','\u767d\u9762','\u4e91\u541e','\u5c0f\u83dc','\u52a0\u86cb']
    price=['\u516d\u89d2','\u516b\u89d2','\u4e09\u89d2','\u4e94\u89d2','\u4e00\u89d2','\u4e8c\u89d2']  # Prices in jiao
    for i in range(PRICES):
        vertical=i<2
        if vertical:
            x=[left+.028,right-.034][i]
            w=u(.047,.052)
            h=u(.19,.212)
        else:
            x=left+.128+(i-2)*.161
            w=.149
            h=u(.037,.041)
        z=H-.002-u(.001,.007)
        B.place(O,rot(u(-.045,.045),'Y'))
        m=choice(['paper','paper','rose','buff']) if i else 'paper'
        def fn(d):
            def p(a,b):
                edge=(b/h)**4
                return (a,-.0006-d-.0025*edge*(1+sin(a/w*4))-.00031*cos(8*b/h)-.0007*sin(a/w*8),-b)
            return p
        rows=[]
        for j in range(13):
            rows.append([fn(0)((k/6-.5)*w,h*j/12+u(-.0012,.0012)) for k in range(7)])
        grid(rows,m,False)
        f=fn(.00094)
        if vertical:
            for s in [-1,1]:
                rect(f,'red',0,h*(.5+s*.425),w*.82,.0018,5)
            writing(txt[i],f,'ink',h*.284,w*.76,True,.055)
            writing(price[i],f,'maroon',h*.712,w*.728,True,.059)
        else:
            for j,a in enumerate(txt[i]+price[i]):
                glyph(a,f,'ink' if j<2 else 'maroon',(j-1.5)*.034,h*.515,.031,.063)
            rect(f,'red',0,h*.928,w*.963,.001,6)
        for j in range(4):
            mark_disc(f,'buff',u(-.44,.44)*w,u(.02,.91)*h,u(.001,.004),u(.001,.003),7)
        pin((0,-.0026,-.006),.0034,choice(['steel','red','brass']))
        tube([(0,-.0027,-.006),(0,.009,-.008)],.00155,'wire',6)
        slip=B.flush('price_'+txt[i],(x,front-.003,z))
        if vertical:
            rustle(slip,h,21+i,.025)

def fan_power(x,y,z):
    for s in [-1,1]:
        # Bracket bolts with washers on the underside of the foot
        for t in [-1,1]:
            can((x+s*.071,y+t*.046,z-.043),.013,.005,'wire',12)
            can((x+s*.071,y+t*.046,z-.049),.008,.008,'brass',6)
    # Braided rubber lead loops down once and passes over the board
    path=[(x+.071,y+.047,z+.012),(x+.106,y+.082,z+.006),(x+.137,y+.121,z-.028),(x+.157,y+.161,z-.084),(x+.191,y+.209,z-.112),(x+.226,y+.231,z-.103),(x+.241,y+.268,z-.043),(x+.241,y+.295,z-.001),(x+.248,y+.326,z+.017),(x+.255,y+.379,z+.014),(x+.23,y+.416,z+.007)]
    tube(path,.0047,'iron',8)
    tube(path[:2],.008,'wire',10)
    box((x+.248,y+.381,z+.01),(.032,.022,.018),'zinc',.002)
    # Tie point and grommet, cable goes into hole in the shelf
    can((x+.221,y+.419,z-.001),.021,.007,'iron')
    tube([path[-1],(x+.221,y+.419,z+.006),(x+.221,y+.419,z-.004)],.0058,'ink',7)
    hoop((x,y,z+.033),.101,.0026,'brass',33)
    for i in range(4):
        x1=x+i*.025-.037
        box((x1,y-.076,z+.024),(.024,.033,.005),'wire',.001)
    for i in range(35):
        a=u(0,tau)
        v=u(.003,.024)
        d=.111+.0028*sin(pi*(v/.022))
        oval((x+d*cos(a),y+d*sin(a),z+v),(u(.0009,.004),.0006,u(.001,.0029)),choice(['wire','sage','iron']),6,3,rot(a+pi/2))

def motor_details():
    ax=rot(-pi/2,'X')
    # Yoke swept clear of the blade disc. Tilt with the whole head.
    rr=rot(-.125,'X')
    path=[(0,0,-.258),(0,.001,-.245),(0,.015,-.239),(0,.056,-.23),(0,.082,-.206),(0,.097,-.169),(0,.097,-.098),(0,.094,-.068)]
    tube([rr@V(p) for p in path],[.022,.024,.023,.021,.019,.018,.018,.021],'sea',14)
    for s in [-1,1]:
        tube([(0,.088,-.106),(s*.058,.088,-.09),(s*.077,.088,-.06),(s*.078,.088,0)],.009,'zinc',8)
        can((s*.066,.088,0),.016,.022,'brass',12,.002,rot(s*pi/2,'Y'))
    for i in range(24):
        a=tau*i/24
        box((.0725*cos(a),.093,.0725*sin(a)),(.002,.044,.009),'iron',.00074,rot(-a,'Y'))
        box((.0724*cos(a),.058,.0724*sin(a)),(.002,.015,.009),'wire',.0007,rot(-a,'Y'))
    hoop((0,.129,0),.073,.0029,'brass',40,'Y')
    hoop((0,.039,0),.073,.0031,'zinc',40,'Y')
    for i in range(9):
        a=tau*i/9
        pin((.068*cos(a),.038,.068*sin(a)),.0045,'tin')
    # Old two-colour enamel badge with gold swallow motif.
    turn(O,[(.002,-.124),(.031,-.123),(.037,-.118),(.038,-.114)],['maroon','brass','ink'],48,True,ax)
    hoop((0,-.123,0),.03,.00138,'mustard',36,'Y')
    def f(x,y): return (x,-.1247,-y)
    for s in [-1,1]:
        B.geo([f(x*s*.001,y*.001) for x,y in [(0,-7),(11,-12),(25,-13),(11,-6),(7,1),(0,4)]],[(0,1,2,3,4,5)],'paper',False)
        paint([(0,0),(.005*s,.009),(.012*s,.015)],f,'mustard',.0018)
    mark_disc(f,'paper',0,-.007,.004,.006)
    for i in range(3):
        paint([(-.012,.011+i*.003),(.0,.01+i*.003),(.012,.011+i*.003)],f,'mustard',.00064)

def fan_blades():
    # Feather the two swept edges of each paddle over its exposure arc.
    m=mat('propeller',(.077,.415,.301),.291,.18,19,.21,.00013,.23)
    tree=m.node_tree
    attr=tree.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='GOODS_exposure'
    tree.links.new(attr.outputs['Fac'],tree.nodes.get('Principled BSDF').inputs['Alpha'])
    alpha={}
    for i in range(3):
        B.place(O,rot(tau*i/3,'Y'))
        prof=[(.026,.013),(.046,.026),(.071,.04),(.097,.054),(.128,.064),(.151,.072),(.166,.071),(.176,.064),(.186,.049),(.192,.034),(.194,.014),(.195,.003)]
        rows=[]
        for k,(a,w) in enumerate(prof):
            row=[]
            for j in range(17):
                d=j/8-1
                angle=d*(w/a+.11)-.51*a/.19
                coverage=min(1,(1-abs(d))*(w/a+.11)/.24,w/a/.11)
                alpha[len(B.v)+17*k+j]=.93*coverage
                row.append((a*cos(angle),-.017+d*.015-.009*d*d-.004*sin(a*pi/.19),a*sin(angle)))
            rows.append(row)
        grid(rows,'propeller',False)
        tube([r[6] for r in rows[:5]],.00186,'sea',5)
        for j in range(4):
            tube([rows[j+1][5],rows[j+1][8]],.001,'tin',4)
        for j in range(3):
            p=V(rows[1+j][5])
            pin(p,.0045,'brass')
    B.place()
    ax=rot(-pi/2,'X')
    turn(O,[(.018,-.074),(.044,-.051),(.042,-.021),(.03,.0202)],'sage',24,True,ax)
    hoop((0,-.038,0),.042,.0025,'tin',32,'Y')
    return alpha

def case_hardware():
    R.seed(SEED+816)
    # Sliding back panels and the fine brass gauze stretched across them.
    for x,sign in [(left+.024,1),(right-.024,-1)]:
        y=back-.026
        for z in [Z+.045,H-.042]:
            box((x+sign*(W-.048)*.25,y,z),((W-.048)*.5,.014,.016),'wire',.002)
        for xp in (x,C-.008*sign):
            box((xp,y,(H+Z)/2),(.016,.016,H-Z-.075),'zinc',.0014)
        tube([(C-.009*sign,y,(Z+H)/2-.053),(C-.009*sign,y+.013,(Z+H)/2-.037),(C-.009*sign,y+.013,(Z+H)/2+.045),(C-.009*sign,y,(Z+H)/2+.057)],.0033,'brass',6)
    for j in range(113):
        x=left+.027+j*.0062
        tube([(x,back-.024,Z+.046),(x,back-.024,H-.042)],.00057,'wire',4,False)
    for j in range(86):
        z=Z+.052+j*.00632
        tube([(left+.024,back-.025,z),(right-.024,back-.025,z)],.00058,'wire',4,False)
    # The narrow beading around the old panes, oxidised rivets and stops.
    for s in [-1,1]:
        x=C+s*(W/2-.032)
        box((x,front+.012,(Z+H)/2),(.006,.008,H-Z-.068),'iron',.001)
        box((x-s*.002,front+.007,(Z+H)/2),(.004,.004,H-Z-.081),'steel',.001)
        for j in range(6):
            z=Z+.072+j*.097
            pin((x+s*.019,front+.0005,z),.0038,'wire')
            tube([(x+s*.019-.002,front-.0014,z-.001),(x+s*.019+.002,front-.0014,z+.001)],.00064,'tin',4)
        for z in [Z+.051,H-.044]:
            for j in (0,1):
                d=.024*j
                box((x-s*d,front+.004,z),(.037,.008,.016),'brass' if s<0 else 'zinc',.001)
                pin((x-s*d,front-.0007,z),.004,'steel')
        # Separate rolled hinge knuckles on right and the external friction catch at left.
        if s>0:
            for z in (Z+.097,H-.155):
                for j in range(3):
                    can((x+.019,front+.001,z+j*.018),.0056,.0175,'zinc' if j%2 else 'tin',13)
                can((x+.019,front+.001,z+.054),.0065,.003,'brass',12)
        else:
            box((x,front+.001,Z+.225),(.048,.009,.039),'sea',.002)
            pin((x-.014,front-.005,Z+.227),.006,'steel')
            pin((x+.016,front-.004,Z+.227),.005,'brass')
            tube([(x+.017,front-.005,Z+.226),(x-.018,front-.005,Z+.215),(x-.021,front-.006,Z+.202)],.0038,'tin',8)
            # Discoloured thumb catch
            box((x+.005,front-.002,Z+.19),(.013,.011,.031),'iron',.0014)
        # panel carrying handle
        y=front+.16
        tube([(x+s*.013,y,H-.079),(x+s*.022,y,H-.063),(x+s*.024,y+.016,H-.052),(x+s*.024,y+.143,H-.052),(x+s*.023,y+.159,H-.079)],.004,'steel',7)
        for q in [y,y+.159]:
            box((x+s*.013,q,H-.079),(.018,.026,.027),'zinc',.002)
        for q in [front+.074,back-.072]:
            box((x+s*.002,q,Z+.009),(.055,.048,.018),'iron',.003)
        # rod fasteners
        can((x+s*.009,-2.033,H-.054),.015,.023,'brass',16,.001,rot(-s*pi/2,'Y'))
    for z in (Z+.043,H-.036):
        tube([(left+.028,front+.013,z),(right-.028,front+.013,z)],.0031,'iron',7)
        tube([(left+.026,front+.01,z+.002),(right-.026,front+.01,z+.002)],.0021,'steel',7)
    box((C,front+.0015,Z+.023),(W-.057,.005,.025),'sea',.0016)
    for j in range(11):
        pin((left+.05+j*.065,front-.001,Z+.025),.0037,'brass' if j%3 else 'tin')
    for j in range(71):
        x=u(left+.041,right-.041)
        z=Z+choice([.013,.032,.016,.029])+u(-.002,.002)
        oval((x,front-.0011,z),(u(.0014,.011),.00032,u(.0006,.0021)),choice(['zinc','wire','steel']),7,3)
    for j in range(7):
        x=left+.071+.089*j+u(-.018,.018)
        box((x,D,H-.006),(.004,depth-.03,.003),'wire',.00075)
    B.flush('cabinet_fittings')

def case_glass():
    # Thin panes, greasy finger swipes, intermittent edge condensation
    m=M['glass']
    t=m.node_tree
    n=t.nodes.new
    L=t.links.new
    mixture=next(k for k in t.nodes if k.type=='MIX_SHADER')
    co=n('ShaderNodeTexCoord')
    vec=n('ShaderNodeVectorMath');vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(19,9,1.53)
    L(co.outputs['Object'],vec.inputs[0])
    streak=n('ShaderNodeTexNoise')
    streak.inputs['Scale'].default_value=6.32
    streak.inputs['Detail'].default_value=3
    streak.inputs['Distortion'].default_value=1.4
    L(vec.outputs[0],streak.inputs[0])
    fac=n('ShaderNodeMapRange')
    fac.inputs[1].default_value=.347
    fac.inputs[2].default_value=.71
    fac.inputs[3].default_value=.007
    fac.inputs[4].default_value=.034
    L(streak.outputs[0],fac.inputs[0])
    L(fac.outputs[0],mixture.inputs[0])
    fog=mat('smear',(.46,.42,.316),.36,.5,75,.46,.00042)
    t=fog.node_tree
    n=t.nodes.new
    L=t.links.new
    mix=n('ShaderNodeMixShader')
    mix.inputs[0].default_value=.13
    L(n('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
    L(t.nodes.get('Principled BSDF').outputs[0],mix.inputs[2])
    L(mix.outputs[0],t.nodes.get('Material Output').inputs[0])
    for i in range(47):
        x=u(left+.049,right-.049)
        z=choice([Z+.061,Z+.057,Z+.073,H-.048,H-.062])
        length=u(.019,.153)
        w=u(.0003,.007)
        rows=[]
        for j in range(8):
            d=j/7
            height=z+length*d*(-1 if z>1.35 else 1)
            rows.append([(x+side*w*(1-d*.88)+.002*cos(d*6+i),front+.01323,height) for side in [-1,1]])
        grid(rows,'smear',False)
    for i in range(RAIN_BEADS):
        x=u(left+.037,right-.037)
        z=Z+.048+u(0,.312)**1.63
        if i%3==0:z=H-.052-u(0,.27)**1.57
        a=u(.00071,.00206)
        oval((x,front+.01332,z),(a,.67*a,a*u(1.1,2.16)),'water',6,4)
        if i%8==0 and z>1.37:
            tube([(x,front+.0132,z),(x+.001,front+.01332,z+.009),(x,front+.0133,z+.036)],[a*.61,.00045,.00012],'smear',4)
    B.flush('glass_haze')

def tray_pickles():
    # Scraps of cut stem, beancurd and pickled daikon between the long leaves.
    R.seed(SEED+71)
    for i in range(47):
        r=u(.005,.016)
        x=u(1.304,1.65)
        if 1.459<x<1.49: x+=.046
        y=u(-2.19,-2.038)
        z=Z+.047
        col=choice(['rib','choy','rib','egg','noodle'])
        turn((x,y,z),[(r*.59,0),(r,.004),(r*.84,u(.01,.032))],col,7)
    for j in range(12):
        x=u(1.323,1.43) if j%2 else u(1.542,1.623)
        y=-2.172+u(-.01,.08)
        h=u(.046,.072)
        tube([(x,y,Z+.046),(x+.003,y+.012,Z+.07),(x-.003,y+.028,Z+h+.049)],[.009,.007,.004],choice(['rib','choy']),6)
    for i in range(16):
        x=u(1.02,1.231)
        y=u(-2.197,-2.165)
        tube([(x,y,Z+.047),(x+.012,y-.012,Z+.055),(x+.022,y+.01,Z+.062)],.0021,choice(['egg','noodle']),5)
    B.flush('stem_ends')

def flasks_painted(h,m):
    # Screen-printed camellias or carp on steel. Worn transfers
    # left of the handle and two brass ribs at the neck.
    state=R.getstate()
    R.seed(SEED+int(h*500))
    def f(x,y):
        theta=.24+x/.071
        return (.07159*sin(theta),-.07159*cos(theta),-y)
    pos=h*.305
    if m in ('maroon','sage'):
        flask_transfer(f,h,m)
    else:
        paint([(-.045,-pos),(-.02,-pos-.018),(.018,-pos-.067),(.053,-pos-.078)],f,'mustard',.0019)
        for i in range(8):
            x=-.039+i*.011
            y=pos+.013+i*.008
            s=1 if i%2==0 else -1
            paint([(x,-y),(x+s*.014,-y+.002*s),(x+s*.019,-y+.01*s)],f,'sea',u(.003,.0056))
            paint([(x,-y),(x+s*.012,-y+.006*s)],f,'celadon',.00071)
        for i,(x,y,r) in enumerate([(-.021,-pos-.064,.027),(.026,-pos-.035,.023),(.034,-pos-.094,.014)]):
            for j,(a,b) in enumerate(circle(6)):
                m1=choice(['paper','rose']) if m in ('red','maroon') or i==2 else choice(['red','rose'])
                d=r*.55
                pts=[]
                for k,(q,t) in enumerate(circle(10)):
                    pts.append(f(x+d*a+(a*q-b*t)*r*.45,y+d*b+(a*t+b*q)*r*.55))
                B.geo(pts,[tuple(range(10))],m1,False)
            mark_disc(f,'mustard',x,y,r*.38,r*.41,10)
            for a,b in circle(5):
                mark_disc(f,'maroon',x+r*.252*a,y+r*.257*b,.0012,.0012,5)
    for d in (.124,.145,.676,.695):
        hoop((0,0,d*h),.0713,.0011,'brass',28,'Z',4)
    for i in range(22):
        mark_disc(f,choice(['buff','tin','wire']),u(-.095,.095),-h*choice([.117,.657,.649,.157]),u(.0005,.003),u(.0006,.004),6)
    for j in range(24):
        a=tau*j/24
        x=.04789*cos(a)
        y=.04789*sin(a)
        tube([(x,y,h*.901),(x,y,h*.968)],.0012,'celadon',4,False)
    for sign in (-1,1):
        oval((.068,0,h*(.509+.22*sign)),(.009,.017,.018),'tin',10,5)
    R.setstate(state)

def alarm_clock():
    # Someone is keeping time by a kitchen alarm clock with one replacement bell.
    R.seed(SEED+689)
    x,y,z=-.095,-.651,SHELF_Z[2]
    rr=rot(.192)
    ax=rot(-pi/2,'X')
    B.place((x,y,z),rr)
    for side in [-1,1]:
        tube([(side*.051,0,.036),(side*.061,0,.012),(side*.067,0,.003)],[.008,.006,.008],'brass',12)
        can((side*.067,0,0),.011,.004,'iron',12)
    body=(x,y,z+.098)
    B.place(body,rr)
    turn(O,[(.069,-.028),(.0835,-.026),(.087,-.022),(.088,.019),(.086,.026),(.073,.034),(.024,.036)],['brass','sea','sea','sea','wire','sage'],52,True,ax)
    can((0,-.031,0),.079,.004,'paper',56,.00072,ax)
    turn(O,[(.077,-.036),(.081,-.034),(.084,-.028),(.084,-.021),(.079,-.021),(.076,-.029),(.077,-.036)],['brass','tin','sea','brass','iron','brass'],54,False,ax)
    hoop((0,-.033,0),.076,.0017,'iron',54,'Y')
    hoop((0,-.0316,0),.057,.00067,'maroon',50,'Y',4)
    def f(a,b):return a,-.03168,-b
    for i in range(60):
        t=tau*i/60
        long=i%5==0
        r=.068 if long else .071
        paint([(r*sin(t),-r*cos(t)),(.074*sin(t),-.074*cos(t))],f,'ink',.00105 if long else .00044)
        if long:
            num=str(12 if i==0 else i//5)
            for j,c in enumerate(num):
                glyph(c,f,'ink',.062*sin(t)+.008*(j-.5*(len(num)-1)),-.062*cos(t),.011,.077,0)
    writing('\u5c71\u6c34',f,'maroon',-.034,.009,False,.071)  # Mountains and Rivers
    for t,d,w,m in [(tau*6.784/12,.038,.0047,'ink'),(tau*47/60,.059,.0024,'ink')]:
        def point(rad,off):return rad*sin(t)+off*cos(t),-.0327,rad*cos(t)-off*sin(t)
        B.geo([point(-.012,0),point(-.002,w),point(d*.7,w*.71),point(d,0),point(d*.7,-w*.71),point(-.002,-w)],[(0,1,2,3,4,5)],m,False)
    # Bent carry handle, hammer, two bells on a slope
    for s in (-1,1):
        tube([(s*.037,0,.076),(s*.057,0,.11)],.0035,'wire',8)
        r=rot(.53*s,'Y')
        pos=(s*.052,0,.097)
        turn(pos,[(.037,0),(.037,.003),(.034,.014),(.028,.021),(.014,.029),(.006,.03),(.005,.037)],['wire']+(['tin'] if s==1 else ['brass'])*5,26,True,r)
        can(V(pos)+r@V((0,0,.028)),.005,.011,'wire',8,.001,r)
    tube([(.029*cos(t),.018,.084+.061*sin(t)) for t in [pi*j/22 for j in range(23)]],.0026,'steel',7)
    tube([(0,0,.075),(-.003,0,.111)],.003,'iron',7)
    box((-.004,0,.113),(.026,.014,.012),'brass',.002)
    for i in range(17):
        a=u(0,6.28)
        pos=(.085*cos(a),-.024,.085*sin(a))
        oval(pos,(u(.001,.004),.0014,.0014),choice(['sage','brass','iron']),7,3,rot(-a,'Y'))
    # Pane covers time hands, rim proud
    turn(O,[(.001,-.039),(.044,-.0384),(.076,-.035)],'glass',58,False,ax)
    pin((0,-.034,0),.005,'brass')
    B.flush('wind_up_clock')
    B.place()
    box((0,-.034,.02),(.00187,.0013,.091),'red',.00032)
    pin((0,-.034,-.021),.0046,'red')
    ob=B.flush('second_hand',body)
    # Keep rotation in the clock's plane. The shaft has the same yaw as the case.
    ob.rotation_mode='XYZ'
    ob.rotation_euler.z=.192
    keys=[]
    for i in range(6):
        t=i*24-4
        a=(49+i)*tau/60
        keys.extend([(t,a+.009),(t+2,a),(t+22,a)])
    action(ob,1,keys,True)

def transistor():
    R.seed(SEED+42)
    # Family radio pushed to the rear. Little chromed telescopic aerial folded.
    B.place((-.366,-.425,SHELF_Z[3]-.0003),rot(.079))
    for x in [-.147,.147]:box((x,0,.006),(.032,.069,.012),'iron',.002)
    box((0,0,.126),(.387,.113,.231),'wood',.009)
    box((0,-.056,.126),(.378,.011,.226),'zinc',.0036)
    box((0,-.062,.126),(.37,.006,.218),'iron',.0026)
    box((-.034,-.066,.099),(.284,.006,.139),'wire',.002)
    # old grille with staggered slots and a pair of press-in knobs
    for j in range(31):
        box((-.034,-.069,.033+j*.0044),(.278,.004,.00234),'rope' if j%3 else 'brass',.00054)
    for j in range(4):
        box((-.162+j*.082,-.07,.098),(.002,.003,.132),'zinc')
    for j in range(2):
        z=.065+j*.082
        pin((.149,-.064,z),.032,'wire')
        pin((.149,-.078,z),.023,'ivory')
        pin((.149,-.09,z),.019,'zinc')
        tube([(.149,-.10,z),(.139,-.102,z+.016)],.0015,'milk',5)
        for k in range(14):
            a=tau*k/14
            pin((.149+.028*cos(a),-.08,z+.028*sin(a)),.00118,'tin')
    # MW/SW strip with three rows of stations
    box((-.016,-.069,.2),(.313,.005,.049),'bottle',.0015)
    for j in range(3):
        z=.185+.013*j
        box((-.015,-.072,z),(.308,.001,.00089),'buff')
        for k in range(38):
            x=-.158+k*.0076+u(-.002,.002)
            box((x,-.0724,z+.004),(.0014,.0014,.008 if k%3==0 else .004),'paper' if k%2 else 'buff')
        for k in range(6):
            def face(a,b):return -.139+k*.053+a,-.0734,z+.005-b
            writing(str(66+k*4+j*2),face,'ivory',0,.0079,False,.074)
    box((.038,-.075,.2),(.0024,.002,.041),'red')
    box((-.018,-.076,.2),(.312,.0018,.047),'glass')
    for x in [-.181,.178]:
        pin((x,-.066,.223),.0035,'tin')
        pin((x,-.066,.025),.0035,'tin')
    for s in [-1,1]:
        box((s*.144,0,.263),(.013,.025,.083),'zinc',.003)
        pin((s*.144,-.011,.255),.006,'brass')
    box((0,0,.304),(.303,.026,.016),'iron',.004)
    box((0,-.014,.304),(.256,.002,.004),'tin')
    for i in range(5):
        box((.019+i*.022,-.028,.245),(.019,.028,.017),'maroon' if not i else 'ivory',.002)
    tube([(-.161,.034,.236),(-.161,.034,.256),(.175,.034,.258)],.0041,'tin',8)
    for x in [.069,.145,.171]:
        oval((x,.034,.257),(.006,.006,.006),'brass',8,4)
    B.flush('shortwave')

def paper_sleeve(x,y,z,w,d,h,m,a,txt):
    # Rectangle wrapped with folded gusset ends
    B.place((x,y,z),rot(a))
    box((0,0,h/2),(w,d,h),m,.003)
    for s in (-1,1):
        rows=[[(s*w*.50,sy*d/2,k*h) for sy in (-1,1)] for k in (0,1)]
        grid(rows,'paper',False,s=False)
        tube([(s*w*.503,-d/2,0),(s*w*.503,0,h*.4),(s*w*.503,d/2,0)],.0016,'buff',4)
        tube([(s*w*.503,-d/2,h),(s*w*.503,0,h*.4),(s*w*.503,d/2,h)],.0016,'buff',4)
    def f(a,b):return a,-d*.501-.0004,h*.52-b
    border(f,'red',0,0,w*.91,h*.774,.0016)
    writing(txt,f,'maroon' if m!='red' else 'paper',0,min(.47*h,.35*w))
    for s in (-1,1):
        tube([(s*w*.352,-d*.5,.001),(s*w*.352,-d*.5,h+.0005),(s*w*.352,d*.5,h+.0005),(s*w*.352,d*.5,.001)],.0019,'rope',5)
    B.flush('cake_wrap')

def skewers(x,y,z):
    B.place((x,y,z))
    can(O,.053,.12,'sea',22,.0024)
    for h in (0,.113):hoop((0,0,h+.003),.053,.003,'tin',24)
    for i in range(32):
        a=i*2.4; d=.039*sqrt(i/32)
        h=u(.182,.299)
        tube([(0,0,.075),(d*cos(a),d*sin(a),.127),(1.43*d*cos(a),1.53*d*sin(a),h),(1.5*d*cos(a),1.58*d*sin(a),h+.016)],[.0025,.0024,.002,.00027],choice(['bamboo','bamboo','paper','buff']),5)
    B.flush('satay_skewers')

def wrapped_dry_goods():
    R.seed(SEED+494)
    # Light stock piled just inside the shelf front
    for j in range(3):
        # Rice, flour and wontons
        paper_sleeve(-1.201-.007*j,-.477,SHELF_Z[2]+.045*j,.236,.122,.045,['paper','buff','parcel'][j],u(-.101,.126),['\u7c73','\u767d\u9762','\u4e91\u541e'][j])
    for j in range(3):
        # Fragrance, Nanshan and flour
        paper_sleeve(.451+u(-.007,.011),-.544,SHELF_Z[1]+.063*j,.273,.173,.063,choice(['paper','buff','rose']),u(-.21,.23),['\u9999','\u5357\u5c71','\u767d\u9762'][j])
    paper_sleeve(.15,-.683,SHELF_Z[4],.211,.086,.042,'parcel',-.094,'\u5c71\u6c34')  # Mountains and Rivers
    paper_sleeve(1.323,-.737,SHELF_Z[3],.244,.073,.043,'buff',-.019,'\u767d\u9762')  # Flour
    skewers(-.992,-.43,SHELF_Z[3])
    skewers(1.658,-.508,SHELF_Z[4])
    for i in range(3):
        B.place((.169+.082*i,-.409,SHELF_Z[2]),rot(u(-.37,.35)))
        bottle(u(.301,.358),choice(['bottle','soy','amber']))
    B.flush('reserves')
    for i,(x,y,z,a,h) in enumerate([(-.811,-.467,4,.042,.096),(-.718,-.495,4,.038,.124),(-.487,-.496,4,.04,.142),(-1.765,-.697,4,.045,.11)]):
        B.place((x,y,SHELF_Z[z]),rot(u(-1.2,.31)))
        can(O,a,h,choice(['maroon','mustard','sea','brass']),19,.002)
        for j in (0,h-.006):can((0,0,j),a+.002,.006,'tin',20,.0014)
        label(a,.108*h,h*.732,choice(['red','paper','mustard']),'\u82b1\u8336',4,i==1)  # Flower tea
    B.flush('tea_tins')

def ledger():
    # Thumb-worn ruled daybook supports the upper rail of a small suanpan.
    R.seed(SEED+311)
    B.place((1.495,-2.319,Z),rot(-.067)@Matrix.Diagonal((1,.697,.694)))
    box((0,0,.004),(.234,.128,.008),'maroon',.0017)
    box((0,0,.021),(.231,.123,.031),'paper',.0022)
    for k in range(7):
        box((0,-.0616,.008+k*.004),(.229,.001,.00087),'buff')
    box((0,0,.038),(.235,.129,.004),'sea',.001)
    box((-.106,0,.023),(.024,.132,.043),'bottle',.002)
    for j in range(3):
        box((.044,-.031,.04+j*.0007),(.117,.099,.00068),'paper',0,rot(.071*j))
    for j in range(11):
        box((.001+j*.008,-.039,.042),(.0007,.075,.00057),'red')
    for j in range(4):
        box((.038,-.063+j*.014,.042),(.093,.00067,.00054),'red')
    B.flush('daybook')
    B.place((1.502,-2.418,Z+.0253),rot(-.067)@rot(.252,'X'))
    for x in [-.107,.107]:
        box((x,0,0),(.012,.132,.019),'wood',.0015)
        for y in [-.055,.055]:
            box((x,y,0),(.013,.018,.02),'brass',.001)
            can((x,y,.009),.0025,.002,'zinc',8,.00037)
    for j in [-.061,.019,.061]:
        box((0,j,0),(.211,.008,.017),'wood' if j!=.019 else 'maroon',.0015)
    for i in range(11):
        x=(i-5)*.0181
        tube([(x,-.059,0),(x,.057,0)],.00163,'brass',6)
        l=R.randint(0,5)
        for j in range(7):
            if j<5:
                y=-.052+j*.0101+(.021 if j>=l else 0)
            else:
                y=.041+(j-5)*.0101-(.012 if j==5 and i in (0,1,5,7,8) else 0)
            turn((x,y,0),[(.003,-.0049),(.007,-.003),(.0082,.0001),(.007,.003),(.004,.0049)],choice(['soy','wood','amber','wood','clay']),10,True,rot(-pi/2,'X'))
        pin((x,-.065,0),.0021,'brass')
    B.flush('abacus')
    # Blue and red accounting pencil
    B.place((1.188,-2.478,Z+.068),rot(-.065))
    tube([(-.095,0,0),(-.077,0,0)],[.00066,.005],'bamboo',6)
    tube([(-.083,0,0),(-.01,0,0)],.00477,'red',6)
    tube([(-.01,0,0),(.063,0,0)],.00477,'cobalt',6)
    tube([(.063,0,0),(.079,0,0)],[.0047,.00083],'bamboo',6)
    tube([(-.099,0,0),(-.095,0,0)],[.00073,.0016],'red',6)
    tube([(.079,0,0),(.083,0,0)],[.00162,.00081],'cobalt',6)
    B.flush('account_pencil')

def wiping_rag():
    # Cotton squeezed out, doubled over and abandoned against the corner of the caddy.
    R.seed(SEED+499)
    B.place((.198,-2.386,Z+.00091),rot(.087))
    for k in range(3):
        rows=[]; colors=[]
        for j in range(25):
            v=j/24
            row=[]
            for i in range(18):
                u1=i/17
                x=(u1-.5)*(.082-k*.012)*(.99+.16*cos(8*v))+.004*sin(18*v+k)
                y=(v-.5)*(.165-k*.007)+.007*cos(u1*11+v*5)+k*.004
                f=.73+.312*sin(u1*13+3*v)
                z=.002+(.007+.009*k)*f*(.46+.54*sin(v*pi))+.004*cos(18*v+4*u1)*sin(pi*u1)+.007*sin(4*v+5)*cos(16*u1)
                if i in (0,17) or j in (0,24): z*=.45
                row.append((x,y,max(.0003,z)))
            rows.append(row)
            if j:
                for i in range(17):
                    colors.append('cobalt' if i in (2,14) or j in [18,21] else 'sage' if i in [4,12] or j in [2,7] else 'dirty_cotton')
        grid(rows,'dirty_cotton',False)
        B.m[-len(colors):]=[B.slots.setdefault(m,len(B.slots)) for m in colors]
        for j in [0,-1]:
            tube(rows[j],.00124,'flax',5)
        for i in [0,-1]:
            tube([r[i] for r in rows],.00146,'flax',5)
    for i in range(15):
        a,b,c=rows[0][i]
        tube([(a,b,c),(a,b-.003,.002),(a+u(-.003,.003),b-u(.005,.009),.0007)],.0007,'dirty_cotton',4)
    B.flush('wrung_out')

def pickle_plate():
    R.seed(SEED+642)
    B.place((-.065,-2.199,Z-.0005))
    crockery(.057,.022,'milk','cobalt',34)
    for i in range(23):
        t=2.394*i
        d=.043*sqrt(i/23)
        pos=(d*cos(t),d*sin(t),.032-.013*d/.04+u(-.003,.004))
        s=rot(t)@rot(u(-.2,.78),'Y')
        box(pos,(u(.019,.031),u(.009,.014),u(.005,.01)),choice(['noodle','mustard','egg','rib','chili']),.0014,s)
    scallion((0,0,.034),.021,9)
    B.flush('pickles')

def caddy_nicks():
    R.seed(SEED+88)
    B.place((.546,-2.352,Z),rot(-.039))
    for i in range(39):
        x=u(-.278,.278)
        z=choice([u(.002,.012),u(.019,.024),u(.031,.045)])
        d=.131 if z<.017 else .1335
        oval((x,-d,z),(u(.001,.006),.00063,u(.00052,.00172)),choice(['buff','bamboo','ink','soy']),7,3,rot(u(-.21,.21),'Y'))
    for i in range(11):
        x=u(-.264,.264)
        z=.043
        tube([(x,-.134,z),(x+.001,-.134,z-.009),(x-.001,-.134,z-.014),(x-.001,-.134,z-u(.018,.026))],[.0028,.0016,.0011,.0014],choice(['soy','chili','amber']),5)
    for x in (-.216,.178):
        box((x,-.134,.026),(.018,.004,.039),'brass',.00165)
        for z in [.015,.039]:pin((x,-.137,z),.003,'wire')
    B.flush('condiment_wear')

def onion_pot():
    # Last bunch standing in an enamel mug, leaves moving in the fan's wake
    R.seed(SEED+376)
    x,y,z=1.688,-.644,SHELF_Z[3]
    B.place((x,y,z))
    turn(O,[(.06,0),(.067,.005),(.068,.013),(.065,.141),(.07,.144),(.071,.151),(.064,.154),(.062,.146),(.06,.017)],['cobalt','milk','celadon','milk','cobalt','cobalt','cobalt','celadon'],32)
    tube([(-.056,0,.03),(-.088,0,.028),(-.103,0,.041),(-.107,0,.107),(-.092,0,.121),(-.061,0,.121)],.005,'cobalt',7)
    label(.067,.052,.061,'red','\u8336',1,False,.32)  # Tea
    B.flush('enamel_mug')
    mat('onion',(.083,.301,.044),.387,0,93,.48,.0009,.142,.28)
    for j in range(46):
        angle=j*2.4
        d=sqrt(j/46)
        top=u(.226,.347)
        bend=u(.041,.116)*d
        path=[]
        for k in range(9):
            f=k/8
            t=angle+.16*cos(f*2)
            dist=.015*d+.021*f*d+bend*f*f
            path.append((dist*cos(t)*.71-.021*f*f,dist*sin(t)*.78,.064+(top-.064)*f-.027*d*f**5))
        tube(path[:4],[.005,.0048,.0042,.004],'rib',6)
        tube(path[3:],[.004,.0042,.004,.0036,.0027,.001],choice(['green','onion','choy','onion']),6)
    ob=B.flush('chives',(x,y,z))
    ob.shape_key_add(name='GOODS_rest')
    key=ob.shape_key_add(name='GOODS_fan')
    for v in key.data:
        a,b,c=v.co
        f=max(0,c-.153)
        v.co.x+=.127*f*(1+.5*sin(64*b+c*19))
        v.co.z-=.9*f*a
    for f in range(-3,130,3):
        key.value=.33+.172*sin(f*.212)+.145*sin(.389*f)+.29*math.exp(-((f-63)/16)**2)
        key.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.name=ob.name+'_bend'
    ob.data.shape_keys.animation_data.action.name=ob.name+'_ruffle'

def lunch_carrier(x,y,z,levels):
    # Nested enamel lunch pail, turned steel bands cinched in a hinged bail.
    B.place((x,y,z),rot(.12))
    for j in range(levels):
        m=choice(['sage','ivory','celadon'])
        turn((0,0,j*.069),[(.085,0),(.091,.006),(.096,.018),(.097,.059),(.098,.065),(.098,.071),(.092,.072)],[m,m,m,m,'tin','zinc'],28)
        for s in [-1,1]:
            can((s*.093,0,j*.069+.042),.012,.009,'brass',10,.001,rot(s*pi/2,'Y'))
    h=levels*.069
    turn((0,0,h),[(.089,0),(.099,.004),(.099,.012),(.085,.021),(.032,.027),(.027,.035),(.017,.038)],'tin',28)
    tube([(-.103,0,.018),(-.103,0,h+.014),(-.08,0,h+.038),(.081,0,h+.038),(.103,0,h+.014),(.103,0,.018)],.005,'wire',8)
    tube([(-.064,0,h+.037),(-.064,0,h+.077),(-.053,0,h+.088),(.053,0,h+.088),(.064,0,h+.077),(.064,0,h+.037)],.006,'wire',8)
    tube([(-.048,0,h+.088),(.048,0,h+.088)],.012,'wood',10)
    B.flush('tiffin')

def reserve_stock():
    R.seed(SEED+81)
    onion_pot()
    lunch_carrier(1.302,-.565,SHELF_Z[0],3)
    lunch_carrier(1.609,-.673,SHELF_Z[0],2)
    # Paper-wrapped bricks behind the handover gap.
    for j in range(4):
        # Flour, wontons, flour and fragrance
        paper_sleeve(.162+.014*cos(j),-.415,SHELF_Z[1]+j*.072,.247,.104,.072,choice(['parcel','paper','buff']),u(-.126,.086),['\u767d\u9762','\u4e91\u541e','\u767d\u9762','\u9999'][j])
    for t in [-.195,-.061]:
        B.place((t,-.432,SHELF_Z[1]),rot(u(-.4,.39)))
        bottle(u(.259,.338),'bottle')
    B.flush('spare_bottles')
    # Parcel strings wrapped over flattened notes, and two wax seals
    for i,x in enumerate([1.072,1.291,1.585]):
        z=SHELF_Z[2]
        B.place((x,-.744,z-.00032),rot(.052))
        box((0,0,.021),(.167,.074,.042),'paper',.0026)
        for s in (-1,1):
            t=.061*s
            tube([(t,-.039,0),(t,-.039,.044),(t,.039,.044),(t,.038,.002)],.0016,'rope',5)
        def f(a,b):return a,-.03753,.021-b
        writing(['\u5c0f\u83dc','\u7c73','\u4e91\u541e'][i],f,'red',0,.026)  # Side dish, rice and wontons
        B.flush('tied_packet')

def fresh_details():
    # Individual chilli slivers, rinsing beads and bean sprouts low in the trays
    R.seed(SEED+59)
    for ix in range(2):
        x0=1.373+.205*ix
        for i in range(57):
            x,y=x0+u(-.076,.073),u(-2.178,-2.115)
            if i%3==0:x=x0+choice([-.056,.057])+u(-.012,.012)
            r=u(.005,.012)
            h=u(.018,.056)
            path=[]
            for k in range(7):
                t=k/6
                path.append((x+r*sin(4*t+i),y+.024*t,Z+.047+h*t+.013*sin(3*t)))
            tube(path,[.0017,.0018,.0019,.0022,.0022,.002,.0017],'noodle' if i%3 else 'rib',5)
            oval(path[-1],(.0038,.0036,.00568),choice(['egg','rib','mustard']),7,4,rot(u(-.8,.7),'Y'))
        for i in range(12):
            x,y=x0+u(-.07,.063),u(-2.167,-2.133)
            h=u(.043,.084)
            dx=u(-.041,.032)
            tube([(x+dx*k/8,y+.015*sin(k*.44),Z+.064+h*k/8) for k in range(9)],[.001,.002,.003,.003,.003,.003,.003,.002,.0008],choice(['rededge','chili','green','choy']),5)
    B.flush('chilli_and_sprouts')

def meat_finish():
    # Fine mottling at the roast-fat boundary. Thin leaf transmittance
    # lifts the leaves under the hanging meat without an extra light.
    for name in ('duck','rededge','roast','lacquer','crackle'):
        m=M[name]
        tree=m.node_tree
        p=tree.nodes.get('Principled BSDF')
        p.inputs['Coat Weight'].default_value=.41 if name!='crackle' else .29
        p.inputs['Coat Roughness'].default_value=.158
        p.inputs['Specular IOR Level'].default_value=.47
        ramp=next(q for q in tree.nodes if q.type=='VALTORGB')
        for elem in ramp.color_ramp.elements:
            a,b,c,w=elem.color
            elem.color=(min(.983,a*1.34+.076),min(.835,b*1.43+.018),c*1.26+.003,1)
        # Slowly varying hot and cool patches across the skin, darker at the hocks.
        sep=tree.nodes.new('ShaderNodeSeparateXYZ')
        tc=next(q for q in tree.nodes if q.type=='TEX_COORD')
        tree.links.new(tc.outputs['Generated'],sep.inputs[0])
        fall=tree.nodes.new('ShaderNodeValToRGB')
        for v,c in zip(fall.color_ramp.elements,[(.39,.225,.14,1),(.56,.28,.17,1)]):
            v.color=c
        for val,c in [(.23,(1,.78,.59,1)),(.69,(1,1,.95,1))]:
            fall.color_ramp.elements.new(val).color=c
        mix=tree.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=.78
        tree.links.new(sep.outputs['Z'],fall.inputs[0])
        tree.links.new(ramp.outputs[0],mix.inputs[1])
        tree.links.new(fall.outputs[0],mix.inputs[2])
        # Dried patches have a broken glaze, with blackened low spots at the folds.
        noise=next(q for q in tree.nodes if q.type=='TEX_NOISE')
        scald=tree.nodes.new('ShaderNodeValToRGB')
        for k,e in enumerate(scald.color_ramp.elements):
            e.position=.391+.065*k
            e.color=[(.163,.063,.031,1),(1,1,1,1)][k]
        scorch=tree.nodes.new('ShaderNodeMixRGB')
        scorch.blend_type='MULTIPLY'
        scorch.inputs[0].default_value=.93
        tree.links.new(noise.outputs[0],scald.inputs[0])
        tree.links.new(mix.outputs[0],scorch.inputs[1])
        tree.links.new(scald.outputs[0],scorch.inputs[2])
        tree.links.new(scorch.outputs[0],p.inputs['Base Color'])
        glazing=tree.nodes.new('ShaderNodeMapRange')
        for idx,v in enumerate((.45,.585,.74,.028)):glazing.inputs[idx+1].default_value=v
        tree.links.new(noise.outputs[0],glazing.inputs[0])
        tree.links.new(glazing.outputs[0],p.inputs['Coat Weight'])
    for name in ('choy','green','rib'):
        t=M[name].node_tree
        n=t.nodes.new
        L=t.links.new
        p=t.nodes.get('Principled BSDF')
        tr=n('ShaderNodeBsdfTranslucent')
        mix=n('ShaderNodeMixShader')
        mix.inputs[0].default_value=.38
        L(p.inputs['Base Color'].links[0].from_socket,tr.inputs['Color'])
        L(p.outputs[0],mix.inputs[1])
        L(tr.outputs[0],mix.inputs[2])
        L(mix.outputs[0],t.nodes.get('Material Output').inputs[0])

def bottle_finish(a,h,m):
    # Wrinkled neck foil, rolled glass heel, missing crown caps, old wax seals.
    state=R.getstate()
    R.seed(SEED+int(h*100000))
    hoop((0,0,.049*h),a,.0015,m,21,'Z',4)
    hoop((0,0,.601*h),a,.0011,m,21,'Z',4)
    foil=choice(['red','maroon','brass','paper','buff'])
    if R.random()<.56:
        rows=[]
        for k,(r,f) in enumerate([(.473,.773),(.413,.836),(.39,.895),(.411,.936),(.441,.974)]):
            row=[]
            for j,(x,y) in enumerate(circle(20)):
                radius=a*r*u(.97,1.061)
                row.append((x*radius,y*radius,h*(f+(.016*cos(j*1.32)+.021*x if not k else 0))))
            rows.append(row)
        grid(rows,[foil,foil,'mustard' if foil!='brass' else 'maroon',foil],True,False,False)
        for i in range(8):
            t=i*tau/8
            tube([(.412*a*cos(t),.412*a*sin(t),.824*h),(.419*a*cos(t),.419*a*sin(t),.915*h)],.00063,'buff',4,False)
    if R.random()<.33:
        can((0,0,h*.987),a*.352,.012,'parcel',14,.0012)
        for j in range(4):
            r=.42*a
            ang=u(-2.47,-.21)
            tube([(r*cos(ang),r*sin(ang),h*.977),(r*cos(ang),r*sin(ang),h*.926),(.39*a*cos(ang),.39*a*sin(ang),h*u(.858,.92))],[.003,.0024,.0014],'maroon',5)
    else:
        for j in range(13):
            t=tau*j/13
            r=.417*a
            tube([(r*cos(t),r*sin(t),h*.958),(r*cos(t),r*sin(t),h*.984)],.00082,'tin',4,False)
    R.setstate(state)

def tied_cap(a,h,idx):
    state=R.getstate()
    R.seed(SEED+int(h*10000))
    # A square of red or oiled paper held down by cotton string.
    m='maroon' if idx%2 else 'parcel'
    rows=[]
    for k,(d,f) in enumerate([(.999,.783),(.794,.889),(.819,.921),(.811,.992),(.682,1.011),(.31,1.013),(.163,1.058),(.02,1.06)]):
        row=[]
        for j,(x,y) in enumerate(circle(36)):
            r=d*a*(1+sin(9*j/36*tau+k*.5)*(.063 if k==0 else .023)+u(-.017,.02))
            z=h*f
            if k==0:z+=a*(cos(j*tau/9)*.139+.031*sin(j))
            row.append((r*x,r*y,z))
        rows.append(row)
    grid(rows,m,True,False,False)
    for n in range(2):
        hoop((0,0,h*.89+n*.005),a*.813,.0018,'bamboo',32,'Z',4)
    for s in [-1,1]:
        tube([(0,-a*.825,h*.895),(.026*s,-a*.879,h*.917),(.034*s,-a*.917,h*.943),(.017*s,-a*.898,h*.958),(0,-a*.825,h*.897),(.021*s,-a*1.044,h*.73),(.033*s,-a*1.078,h*.665)],.00182,'bamboo',5)
    R.setstate(state)

def flask_transfer(f,h,m):
    # Worn transferware. Carp on two later vacuum bottles, flowers on the others.
    y=-.407*h
    for i in range(2):
        t=-.44+.83*i
        a=.011-.028*i
        b=y-.036+.058*i
        def fish(x,z):
            s=1 if i else -1
            return f(a+s*x*cos(t)-z*sin(t),b+s*x*sin(t)+z*cos(t))
        body='mustard' if not i else ('paper' if m=='maroon' else 'red')
        pts=[(-.043,-.018),(-.036,-.002),(-.044,.014),(-.026,.008),(-.015,.001),(-.027,-.01)]
        B.geo([fish(x,z) for x,z in pts],[(0,1,2,3,4,5)],body,False)
        rows=[]
        for j in range(17):
            d=(j/16-.5)*2
            X=.01+.027*d
            w=.014*sqrt(max(.02,1-d*d))
            rows.append([fish(X,w*v) for v in (-1,0,1)])
        grid(rows,body,False,s=False)
        mark_disc(fish,'ink',.028,-.004,.0027,.0027,8)
        for j in range(4):
            x=.011-j*.005
            paint([(x,-.009),(x+.003,0),(x,.009)],fish,'maroon',.00074)
        paint([(.019,-.011),(.004,-.021),(-.011,-.019),(-.017,-.011)],fish,body,.0025)
        for j in range(3):
            mark_disc(fish,'celadon',.039+j*.006,-.008-j*.01,.0026,.0028,6)
    for k in range(3):
        paint([(-.054+j*.007,y+.071+k*.004+.003*sin(j*.716+k*.3)) for j in range(16)],f,'brass',.0009)

def cold_cuts():
    # Small enamel plate clipped to the tray dividers, just behind the glass.
    R.seed(SEED+822)
    mat('yolk',(.961,.45,.037),.47,0,176,.34,.00086,.1)
    mat('mint',(.28,.533,.064),.37,0,117,.66,.00056,.31)
    center=(1.428,-2.18,Z+.153)
    for x in (1.275,1.479):
        for y in (-2.205,-2.148):
            tube([(x,y,Z+.067),(x,y,Z+.139),(x+.006,y,Z+.15),(x+.04,y,Z+.156)],.0031,'steel',7)
            box((x,y,Z+.072),(.015,.014,.02),'zinc',.002)
        tube([(x,-2.207,Z+.091),(x,-2.143,Z+.132)],.0021,'wire',6)
    B.place(center,rot(-.012))
    turn(O,[(.134,0),(.142,.003),(.159,.012),(.165,.021),(.164,.024),(.161,.024),(.16,.021),(.14,.007),(.129,.006)],['celadon','milk','milk','cobalt','cobalt','milk','ivory','ivory'],42,True,None,.30)
    B.flush('enamel_salver')
    # Slice edges in a loose fan, lean and white marbling under the rind.
    for j in range(9):
        x=center[0]-.115+j*.0147+.002*sin(j*2.23)
        y=center[1]+u(-.004,.004)
        angle=u(.58,.99) if j>0 else .34
        B.place((x,y,center[2]+.035+u(-.004,.004)),rot(u(-.17,.17))@rot(angle,'Y')@rot(u(.08,.29),'X'))
        rows=[]
        for i in range(9):
            v=i/8
            w=.025+u(-.002,.002)-.006*abs(v*2-1)**5
            rows.append([(w*a+.001*b+.003*cos(4*v),.035*b+u(-.001,.001),.065*(v-.5)+u(-.001,.001)) for a,b in [(-.19,-.87),(-.16,-1),(.169,-1),(.2,-.916),(.2,.898),(.17,1),(-.17,1),(-.19,.97)]])
        grid(rows,['rededge','ham','loin','fat','ham','loin','fat','crackle'],True,True,False)
        for k in range(3):
            z=u(-.029,.029)
            oval((u(-.002,.003),-.035,z),(.0013,.0012,.0029),choice(['fat','roast','ham']),6,3)
    B.flush('belly_slices')
    # Soy-braised eggs, halves propped against whole eggs.
    for i in range(3):
        x=center[0]+.048+i*.039
        oval((x,-2.168,center[2]+.028),(.021,.021,.028),'honey' if i!=1 else 'roast',13,8,rot(.34*i,'Y'))
    for i,(dx,a,angle) in enumerate([(.029,.72,.92),(.081,-.88,1.43),(.121,-.12,.62)]):
        B.place((center[0]+dx,-2.206+u(-.004,.006),center[2]+.035-.005*(i==1)),rot(u(-.14,.32))@rot(a,'Y')@rot(angle,'X'))
        turn(O,[(.002,-.02),(.014,-.016),(.019,-.01),(.021,-.003),(.021,0),(.018,.0004),(.005,.00047)],['roast','honey','honey','fat','albumen','albumen'],21,True,None,1.313)
        turn((0,-.004,.00044),[(.013,0),(.012,.001),(.009,.0014),(.006,.0013)],['fat','yolk','yolk'],18,True,None,1.052)
        # A streak of the soy liquor and a broken edge to the yolk.
        for k in range(3):
            theta=2*i+.24*k
            tube([(.019*cos(theta),.025*sin(theta),0),(.015*cos(theta+.18),.02*sin(theta+.18),.00069),(.012*cos(theta+.33),.016*sin(theta+.33),.00073)],[.0013,.00077,.00024],'tea',4)
        for j in range(7):
            oval((u(-.007,.007),u(-.011,.002),.00189),(.0014,.0016,.00085),'yolk',6,3)
    B.flush('soy_eggs')
    for i in range(23):
        x=choice([1.307,1.435,1.563])+u(-.018,.018)
        y=u(-2.204,-2.157)
        a=u(-1.3,1.2)
        h=u(.031,.074)
        B.place((x,y,center[2]+.012),rot(u(-.6,.6))@rot(a,'Y'))
        rows=[]
        for j in range(7):
            w=.0086*(1 if j%2==1 else .51)*(1 if j else .21)
            if j==6:w=.0003
            rows.append([(s*w,.005*sin(j*.7)+.003*abs(s),h*j/6) for s in (-1,0,1)])
        grid(rows,choice(['green','mint','choy']),False)
        tube([r[1] for r in rows],.00081,'rib',4)
    B.flush('herb_frill')
    # Noodle ends pulled across the front of two nests, loose floury curls
    # sag between the strands and come to rest on the tray lip.
    for j in range(8):
        x=1.13+.059*(-1 if j<3 else 1)+.024*sin(6.1*j+.97*j)
        a=.026*cos(j*4.7)
        path=[]
        for k in range(25):
            t=k/24
            path.append((x+a*sin(7*t+j)+.005*sin(16*t+j),-2.183-.045*sin(2.21*t+.114)-.006*sin(7*t+j),Z+.168-.087*t+(.017+.007*sin(3*j))*sin(7*t+j*.91)*(1-t**3)))
        tube(path,.00176 if j%2 else .0021,'noodle' if j%3 else 'egg',5)
    B.flush('stray_noodles')

def fat_pan():
    # Rolled zinc channel under the rail, clear of the trays and hooks.
    R.seed(SEED+517)
    z=Z+.202
    for x,s in [(left+.021,1),(right-.021,-1)]:
        box((x,-2.046,z-.002),(.014,.157,.014),'iron',.001)
        for y in [-2.1,-1.994]:
            tube([(x,-2.047,H-.054),(x+.003*s,-2.048,z+.079),(x+s*.004,y,z+.001)],.0028,'zinc',7)
    p=[(-2.126,.01),(-2.12,0),(-2.117,-.002),(-1.979,-.002),(-1.976,0),(-1.97,.01),(-1.972,.01),(-1.979,.001),(-2.117,.001),(-2.124,.01)]
    grid([[(x,y,z+d) for y,d in p] for x in (left+.019,right-.019)],'tin',True,True,False)
    for y in (-2.126,-1.97):
        tube([(left+.018,y,z+.01),(right-.018,y,z+.01)],.0023,'steel',7)
    for x in [left+.021,right-.021]:box((x,-2.048,z+.005),(.004,.151,.011),'tin',.001)
    for i in range(17):
        x=u(1.046,1.65)
        y=u(-2.093,-2.018)
        oval((x,y,z+.0014),(u(.014,.055),u(.009,.021),.0016),choice(['tallow','tea','honey']),11,3)
    for i in range(27):
        a=u(.001,.004)
        x=u(1.019,1.66)
        oval((x,-2.128,z+.006),(a,.0013,u(.002,.005)),choice(['tea','tallow','iron']),6,3)
    B.flush('dripping_channel')
    for i,(x,y,d) in enumerate([(1.11,-2.022,.255),(1.432,-2.053,.283),(1.629,-2.028,.239)]):
        oval(O,(.0026,.0027,.0043),'tallow',8,5)
        ob=B.flush('dripping_fat',(x,y,Z+d))
        f=[26,104,56][i]
        for key,size,ht in [(-3,0,d),(f-7,.03,d),(f,.9,d),(f+2,1,d-.023),(f+3,1,.205),(f+4,0,.204),(128,0,.204)]:
            ob.location.z=Z+ht
            ob.scale=(size,size,size*(1.5 if key==f+2 else 1))
            ob.keyframe_insert(data_path='scale',frame=key)
            ob.keyframe_insert(data_path='location',index=2,frame=key)
        ob.animation_data.action.name=ob.name+'_fall'
    # Short arcs of grease in overlapping thumb pads next to the catch.
    for j in range(9):
        x=choice([1.065,1.092,1.119,1.625,1.649])+u(-.008,.008)
        y=front+.01293-.000018*j
        z=Z+u(.08,.223)
        a=u(.19,1.31)
        for i in range(4):
            r=.005+.0021*i
            rows=[]
            for k in range(11):
                t=k*.355+a
                w=.00077*sin(k*pi/10)
                rows.append([(x+cos(t)*(r+d),y,z+1.42*(r+d)*sin(t)) for d in (-w,w)])
            grid(rows,'smear',False)
    B.flush('greasy_thumbprints')


def reuses():
    for name,rgb in [('pearl',(.62,.66,.605)),('clotted',(.752,.592,.39)),('glaze',(.369,.611,.529))]:
        mat(name,rgb,.25,0,124,.137,.00018,.2)
    for name,rgb in [('butter',(.839,.527,.164)),('flaxpaper',(.51,.356,.184)),('news',(.455,.493,.396)),('lake',(.036,.247,.192)),('vermilion',(.649,.091,.033)),('night',(.023,.068,.157))]:
        mat(name,rgb,.61,0,57,.31,.00039)
    for name,rgb in [('green_glass',(.049,.216,.115)),('brown_glass',(.253,.092,.021)),('soda_glass',(.333,.437,.356)),('blue_glass',(.054,.163,.206)),('milky_glass',(.202,.216,.143)),('oolong',(.305,.146,.036)),('indigo',(.021,.046,.085))]:
        mat(name,rgb,.244 if name=='milky_glass' else .16,.19,34,.258,.00013,.46)

def fan_lint():
    mat('soot',(.14,.107,.068),.832,0,175,.761,.00117)
    state=R.getstate()
    R.seed(SEED+52)
    for i in range(32):
        # Small wads of dust gather at wire intersections.
        t=tau*choice([3,7,9,13,18,21,23,25,26,29,32,35,38])/40
        a,y=choice([(.136,-.086),(.203,-.05),(.08,-.101)])
        p=(a*cos(t),y,a*sin(t))
        oval(p,(u(.0016,.0041),.0029,u(.004,.012)),'soot',6,3,rot(-t,'Y'))
        tube([p,(p[0]+.002,y-.003,p[2]-.007),(p[0]+.006,y-.004,p[2]-.015)],[.0013,.00072,.00021],'rope',4)
    # A wire splice holding the failing rim clip.
    for i in range(4):
        t=.62+i*.016
        tube([((.21+.006*x)*cos(t),-.012+.02*y,(.21+.006*x)*sin(t)) for x,y in circle(8)+[(1,0)]],.0017,'brass',5,False)
    R.setstate(state)

def fan_ribbon(head):
    # A scrap of bias tape tied to the lower ring. Coordinates and motion
    # are relative to the head so it travels with the outgoing jet.
    mat('tape',(.743,.116,.044),.66,0,178,.42,.00079)
    anchor=(.0962,-.087,-.0962)
    for k in range(3):
        tube([(.003*k+.004*x,.006*y,.003*k-.004*x) for x,y in circle(9)+[(1,0)]],.0029,'tape',5)
    tube([(0,0,0),(.006,-.01,-.006),(.009,-.018,-.021),(.018,-.017,-.04)],[.005,.006,.005,.004],'tape',5)
    B.flush('tied_loop',anchor,head)
    def fabric(phase,angle):
        p=V(O)
        rows=[]
        for j in range(25):
            t=j/24
            bend=.64+.34*sin(6.6*t+phase)+angle*.35
            swing=.073+.252*sin(8*t+phase*.96)+angle
            if j:p+=.00625*V((sin(swing),-cos(swing)*cos(bend),-cos(swing)*sin(bend)))
            twist=.4*sin(7*t+phase)+t*.8
            side=V((cos(twist),sin(twist)*sin(bend),-sin(twist)*cos(bend)))
            row=[]
            for k,v in enumerate([-1,-.79,-.61,.59,.84,1]):
                pt=p+side*v*(.009+.002*sin(2.7*t))
                pt.y+=.0021*abs(v)*sin(9*t+phase)
                if j==24:pt.z+=.003*sin(4*k)
                row.append(pt)
            rows.append(row)
        return rows
    for k in range(3):
        rows=fabric(k*tau/3,[-.26,.042,.312][k])
        if k==0:
            grid(rows,'tape',False)
            for n in range(24):
                for j in (1,3): B.m[n*5+j]=B.slots.setdefault('paper',len(B.slots))
            ob=B.flush('wind_tape',anchor,head)
            ob.shape_key_add(name='GOODS_flying')
            keys=ob.data.shape_keys
            keys.name=ob.name+'_draft'
        else:
            key=ob.shape_key_add(name='GOODS_winding'+str(k))
            for v,p in zip(key.data,[pt for row in rows for pt in row]):v.co=p
            for f in range(-4,131,2):
                w=.414*f+.36*sin(f*.212)+.44*sin(.145*f)
                key.value=(1+cos(w-k*tau/3))/3
                key.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name=ob.name+'_wave'

def receipt_spike():
    B.place((.034,-.72,SHELF_Z[2]))
    turn(O,[(.029,0),(.032,.003),(.032,.007),(.027,.012),(.012,.015),(.007,.018)],['iron','brass','iron','wire','brass'],20)
    turn(O,[(.0031,.012),(.0021,.135),(.0003,.151)],'steel',8)
    for i in range(20):
        # Filed paper, irregular slopes with a dark red ink rule
        a=u(-.68,.66)
        Rz=rot(a)
        rows=[]
        for j in range(8):
            t=j/7
            row=[]
            for k in range(5):
                x=(k-2)*.013
                y=.071*(t-.5)
                z=.0176+i*.00125+.009*(2*t-1)**4*sin(.58*i+2*t)+x*.15*cos(i*.62)*t
                row.append(Rz@V((x,y,z)))
            rows.append(row)
        grid(rows,choice(['news','paper','old_order','rose']),False)
        if i%2:
            tube(rows[0],.00054,'maroon' if i%3 else 'rope',4)
    oval((0,0,.13),(.005,.005,.004),'brass',8,4)
    B.flush('spent_orders')

def matches(x,y,z,angle,open_by,style):
    B.place((x,y,z),rot(angle))
    box((0,0,.009),(.062,.039,.018),['maroon','lake','night'][style],.001)
    box((open_by,0,.009),(.061,.037,.015),'flaxpaper',.001)
    box((0,-.0198,.009),(.058,.0008,.012),'soot',.0002)
    for i in range(9):
        box((-.024+i*.006,-.02027,.009),(.003,.00024,.009),'rope',0,rot(.17,'Y'))
    def plane(a,b):return a,-b,.01816
    border(plane,'mustard',0,0,.055,.032,.001)
    writing('\u7ea2\u6885' if style==0 else '\u5c71\u6c34',plane,'paper',0,.018)  # Red Plum or Mountains and Rivers
    if open_by:
        box((open_by+.023,0,.016),(.015,.032,.002),'soy')
        for j in range(6):
            ly=(j-2.5)*.0045
            tube([(.027,ly,.017),(.027+open_by,ly,.017)],.00136,'bamboo',5)
            oval((open_by+.025,ly,.017),(.0029,.0021,.0021),'red' if j%2 else 'clay',6,3)

def shop_keys():
    x,y,z=-.397,-.817,SHELF_Z[3]-.017
    tube([(x,-.78,z),(x,y,z),(x,y-.007,z+.004)],.0038,'wire',8)
    oval((x,y-.006,z+.004),(.005,.005,.006),'tin',7,5)
    B.flush('nail')
    hoop((0,0,-.021),.022,.002,'steel',22,'Y')
    for j in range(3):
        a=[-.57,.13,.494][j]
        m=['tin','brass','zinc'][j]
        B.place((.012*j-.012,-.004*j,-.035+.004*abs(j-1)),rot(a,'Y')@rot(-.4+j*.498))
        hoop((0,0,-.013),.011,.0038,m,14,'Y')
        h=.061-.008*j
        box((0,0,-.025-h/2),(.011,.004,h+.006),m,.001)
        box((.002,-.002,-.025-h/2),(.002,.0019,h+.002),'iron',.0005)
        for k in range(4):
            box((-.006,0,-h-.025+.005*k),(u(.005,.014),.004,.0049),m,.00048)
    B.place((.004,-.018,-.081),rot(-.087,'Y'))
    tube([(0,.014,.041),(.002,0,.024),(0,0,.021)],.00155,'red',5)
    box(O,(.035,.005,.035),'maroon',.0014,rot(pi/4,'Y'))
    glyph('\u5409',lambda x,y:(x,-.00276,-y),'mustard',0,0,.022,.066)  # Good luck
    for j in range(8):
        a=u(-.007,.008)
        tube([(0,0,-.021),(a*.6,0,-.031),(a,u(-.004,.003),u(-.066,-.049))],.00185,'red' if j%3 else 'rope',4)
    ob=B.flush('shop_keys',(x,y,z))
    action(ob,1,[(f,.063*sin(f*.241)+.038*sin(f*.219)+.106*math.exp(-((f-46)/14)**2)) for f in range(-4,131,4)])
    action(ob,2,[(f,.26+.34*cos(.119*f)+.176*sin(.151*f)) for f in range(-4,131,4)])

def calendar_block():
    # Small tear-off block in the space behind the fan.
    x,y,z=1.165,-.807,SHELF_Z[4]-.016
    pin((x,y+.009,z),.006,'brass')
    tube([(x,y+.022,z),(x,y-.004,z)],.0023,'wire',6)
    B.flush('calendar_pin')
    tube([(-.043,0,-.044),(0,0,0),(.041,0,-.043)],.0015,'rope',5)
    box((0,0,-.121),(.134,.003,.18),'maroon',.0017)
    box((0,-.003,-.12),(.124,.003,.169),'butter',.001)
    box((.001,-.012,-.13),(.105,.018,.136),'flaxpaper',.001)
    for j in range(7):
        box((u(-.001,.002),-.021-.0006*j,-.128),(.106,.0006,.133+u(-.003,.003)),choice(['paper','news']))
    def page(a,b):return a,-.0259,-.126-b
    rect(page,'paper',0,0,.103,.131)
    def ink(a,b):return a,-.0263,-.126-b
    writing('\u4e03\u6708',ink,'maroon',-.046,.022)  # July
    writing('17',ink,'red',-.004,.046,False,.081)
    for j in range(2):
        rect(ink,'rope',0,.029+.019*j,.092,.00091)
        for k in range(7):
            glyph(str((k+7*j+1)%10),ink,'maroon' if k==6 else 'ink',.0127*(k-3),.038+j*.017,.008,.093)
    for d in [-.027,.027]:
        box((d,-.024,-.065),(.019,.01,.006),'tin',.0015)
    ob=B.flush('daily_calendar',(x,y,z))
    action(ob,1,[(j,.033+.039*sin(j*.17)) for j in range(-4,131,6)])
    action(ob,0,[(j,-.071-.052*cos(j*.139)) for j in range(-4,131,6)])

def shelf_life():
    R.seed(SEED+519)
    receipt_spike()
    shop_keys()
    calendar_block()
    for i,(x,y,l) in enumerate([(.047,-.622,3),(.567,-.697,3),(-.364,-.727,4),(-1.253,-.727,2)]):
        B.place((x,y,SHELF_Z[l]),rot([-.23,.37,.25,-.54][i]))
        a=[.043,.051,.037,.044][i]
        h=[.132,.103,.119,.082][i]
        m=['amber','indigo','celadon','tea'][i]
        turn(O,[(a*f,h*d) for f,d in [(.886,0),(.98,.042),(1,.084),(1,.711),(.977,.772),(.723,.842),(.742,.927)]],m,17)
        lid=['sea','mustard','maroon','tin'][i]
        tilt=rot(.035+.027*i,'Y')
        can((.002,0,h*.884),a*.902,.016,lid,17,.001,tilt)
        hoop((.002,0,h*.924),a*.895,.0018,'brass',18,'Z',4)
        # Ginger, sugar, chili and salt
        label(a,.189*h,.448*h,['rose','paper','paper','red'][i],['\u59dc','\u7cd6','\u8fa3','\u76d0'][i],3,True)
        for j in range(7):
            t=-2.27+.31*j
            tube([(.906*a*cos(t)+.002,.906*a*sin(t),h*.9),(.908*a*cos(t)+.002,.908*a*sin(t),h*.9+.009)],.00115,'wire',4)
    B.flush('borrowed_lids')
    matches(-.155,-.741,SHELF_Z[2],-.192,.021,0)
    matches(-.157,-.739,SHELF_Z[2]+.018,.30,0,1)
    matches(.195,-.73,SHELF_Z[3],.205,0,2)
    matches(.197,-.729,SHELF_Z[3]+.018,-.161,.015,0)
    matches(-.642,-.689,SHELF_Z[3],-.35,0,0)
    B.flush('matchboxes')
    # Failed bulbs put aside without their cartons.
    mat('opal',(.59,.588,.47),.22,.19,37,.44,.00025,.24)
    for i,(x,y,l) in enumerate([(.081,-.733,3),(.633,-.712,4)]):
        B.place((x,y,SHELF_Z[l]+.0297),rot(.22 if i else -.174)@rot(1.827 if i else -1.827,'Y'))
        turn(O,[(.004,-.031),(.019,-.025),(.029,-.011),(.031,.001),(.027,.015),(.017,.033),(.014,.047),(.014,.051)],'opal',19)
        can((0,0,.051),.013,.019,'zinc',16)
        for j in range(4):
            hoop((0,0,.051+.0044*j),.013,.0012,'brass',13,'Z',4)
        can((0,0,.07),.008,.004,'iron',10)
    B.flush('dead_bulbs')
    for i,(x,y,l) in enumerate([(-.316,-.731,2),(-.995,-.716,2),(-.384,-.698,3),(.467,-.742,4),(.714,-.739,3),(-1.341,-.723,4)]):
        for j in range(2):
            m=choice(['maroon','tin','mustard','vermilion','brass'])
            B.place((x+.032*j,y-.013*j,SHELF_Z[l]+.0002),rot(u(-.8,.8)))
            if j:
                turn(O,[(.014,.004),(.013,.003),(.013,0),(.015,0),(.015,.006)],m,13)
                can((0,0,.005),.012,.0017,'news',12,.0002)
            else:
                turn(O,[(.014,0),(.016,.002),(.016,.005),(.014,.006)],m,14)
                can((0,0,.006),.009,.002,'paper',12)
        for k in range(3):
            pts=[(u(.002,.017),-.002,.00057),(u(.016,.035),u(-.036,-.022),.00057)]
            tube(pts,.00087,'bamboo',4)
            tube([pts[1],V(pts[1])+V((.002,-.004,0))],.00133,'ink',4)
    B.flush('spent_matches_and_caps')
    # Used rubber bands on the shelf and a grey film along the lip.
    for j in range(6):
        x,y,z=choice([(.294,-.709,SHELF_Z[4]),(-.596,-.731,SHELF_Z[3]),(.281,-.744,SHELF_Z[2])])
        B.place((x+u(-.022,.014),y-u(0,.017),z+.0015),rot(u(-.76,.76)))
        tube([(.032*a,.018*b+.006*sin(4*a),.001*sin(5*a)) for a,b in circle(20)+[(1,0)]],.0014,'clay' if j%2 else 'butter',4,False)
    B.place()
    for i in range(49):
        x=u(-1.82,1.71)
        z=SHELF_Z[4]
        oval((x,u(-.765,-.624),z+.00019),(u(.009,.057),u(.007,.019),.00029),choice(['soot','wet_mark','rope']),8,3)
    B.flush('bands_dust')

def glass_flies():
    # Houseflies outside the case, with brief rests on the pane.
    R.seed(SEED+911)
    for i,x in enumerate([1.086,1.349,1.627]):
        z=Z+[.313,.484,.356][i]
        oval(O,(.00235,.0023,.00461),'iron',8,5)
        oval((0,0,.0039),(.0024,.00168,.0021),'soy',8,4)
        for s in (-1,1):
            oval((.0026*s,-.0014,-.0017),(.00192,.00072,.0044),'zinc',7,3,rot(.612*s,'Y'))
            for j in range(3):
                tube([(0,0,.001),(.003*s,.001,.003-j*.002),(.0041*s,.003,.004-j*.004)],.00033,'wire',4)
        ob=B.flush('glass_fly')
        dests=[(-3,0,0,0),(16,0,0,0),(23,.054,-.033,.049),(33,.014,-.103,-.014),(40,-.073,-.085,.011),(48,-.018,-.014,.068),(51,.008,0,.075),(83,.008,0,.075),(88,-.031,-.041,.047),(97,.039,-.085,.016),(105,.072,-.062,.052),(113,.036,-.02,.031),(119,.023,0,-.028),(136,.023,0,-.028)]
        for f,dx,dy,dz in dests:
            ob.location=(x+dx*(-1 if i==1 else 1),front+.009+dy,z+dz*(-1 if i else 1))
            ob.keyframe_insert(data_path='location',frame=f+i*14-12)
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.handle_left_type='AUTO_CLAMPED'; k.handle_right_type='AUTO_CLAMPED'
        ob.animation_data.action.name=ob.name+'_skitter'
        action(ob,1,[(f,1.85*sin(i*2+f*.123)) for f in range(-5,136,8)])

def last_serving():
    # Hand-folded wontons, protruding above the stock. Stretched corners
    # tuck over each other on the crimped side rather than closing evenly.
    R.seed(SEED+256)
    mat('wrapper',(.816,.584,.255),.325,0,177,.343,.00079,.28)
    mat('scallion',(.166,.41,.036),.234,0,148,.76,.0005,.37)
    for i,(x,y,h,ang) in enumerate([(.025,.009,.02,.44),(.063,-.023,.018,-.56),(-.086,.022,.012,.81)]):
        B.place((.028+x,-2.383+y,Z+.087),rot(ang)@rot(.216*sin(i),'Y'))
        oval(O,(.022,.021,h),'wrapper',14,8)
        for s in [-1,1]:
            rows=[]
            for j in range(13):
                v=(j-6)/6
                row=[]
                for k in range(6):
                    f=k/5
                    dx=.029*v+.005*cos(v*4+f)
                    dy=s*((1-f)*.014+.005+.004*sin(9*v+i)*f)+.006*cos(3*v+i)
                    dz=-.003+f*(h+.01+.006*sin(7*v+i)+.006*sin(12*v+s))
                    row.append((dx,dy,dz))
                rows.append(row)
            grid(rows,'wrapper' if s==1 else 'noodle',False)
            tube([row[-1] for row in rows],.0014,'wrapper',4)
        for k in range(2):
            a=.007*(k-1)
            hoop((a,-.001,h+.004),.0039,.00149,'scallion',8,'Z',4)
    B.flush('wonton_folds')
    for j in range(21):
        y=u(-2.401,-2.362)
        x=u(.007,.093)
        z=Z+.087+(.014 if .035<x<.072 else .007)
        B.place((x,y,z),rot(j*.729)@rot(u(.06,.58),'Y'))
        d=u(.003,.0051)
        turn(O,[(d,0),(d,.005),(d-.0012,.0051),(d-.0011,.0002)],'rib' if j%5==0 else 'scallion',8,False)
    B.flush('chopped_onion')
    # The caddy has sticky shoulders and condiment runs on the near faces.
    for i,(a,h) in enumerate([(.045,.083),(.047,.102),(.046,.096),(.044,.085),(.048,.091)]):
        # Set by the actual pot centres recorded in condiments().
        p,r=pot_centers[i]
        B.place(p,r)
        for j in range([2,3,1,2,4][i]):
            b=choice([-.6,.84])+u(-.26,.17)
            length=[.29,.52,.43,.36,.32][i]
            pts=[]
            for q,d in [(.924,.944),(.901,.912),(.85,.901),(.784,.953),(.721,.993),(.646,1.008),(.52,1.012),(length,1.018)]:
                t=b+.033*sin(22*q+2*i)
                pts.append((a*d*sin(t),-a*d*cos(t),h*q))
            m=['wet_mark','chili','honey','soy','tea'][i]
            tube(pts,[.0026,.0024,.0018,.0015,.0017,.0013,.0017,.0024],m,5)
            oval(pts[-1],(.0027,.0026,.0039),m,7,3)
    # A white pot mended with bronze staples straddling the hairline.
    B.place(*pot_centers[2])
    tube([(.033,-.031,.018),(.034,-.032,.034),(.035,-.031,.049),(.034,-.031,.058),(.033,-.031,.064),(.03,-.03,.079),(.031,-.031,.09)],.00076,'wire',4)
    for h in (.032,.056,.074):
        d=.002 if h>.07 else 0
        tube([(.029-d,-.035+d,h),(.029-d,-.038+d,h+.002),(.038-d,-.029+d,h+.004),(.035-d,-.028+d,h+.005)],.00115,'brass',6)
    B.flush('sauce_runs')

def tea_spill():
    R.seed(SEED+245)
    B.place((.931,-2.163,Z),rot(-.669)@rot(1.235,'X'))
    crockery(.042,.049,'celadon','maroon',30,24)
    # Stain on the inside glaze and two painted bands at the foot.
    # The tea line is a partial deposit on the inner wall.
    tube([(.03542*cos(t),.03542*sin(t),.031+.00042*cos(5*t)) for t in [-2.8+j*.13 for j in range(19)]],.00096,'tea',4)
    for z,r in ((.006,.021),(.009,.025)):
        hoop((0,0,z),r,.00108,'maroon',23)
    for j in range(9):
        a=j*.23-2.3
        oval((.037*cos(a),.037*sin(a),.041),(.002,.0016,.003),'tea' if j%3==1 else 'wet_mark',6,3)
    # Settle the turned profile, including its chip, onto the counter.
    dz=Z-.00051-min(v.z for v in B.v)
    for pt in B.v:pt.z+=dz
    B.flush('knocked_cup')
    for x,y,r in [(.227,-2.486,.03),(.873,-2.45,.038),(.987,-2.477,.039),(1.559,-2.505,.023),(-.009,-2.486,.042),(.194,-2.333,.041),(.944,-2.39,.03)]:
        ring_stain(x,y,r,Z+.00032,choice(['tea','wet_mark','tea']))
    for i in range(8):
        x,y=choice([(.928,-2.246),(.907,-2.38),(.913,-2.458),(.171,-2.454)])
        dx=u(-.038,.045)
        dy=u(-.079,-.03)
        pts=[]
        for k in range(10):
            f=k/9
            w=.0026+u(.0004,.006)*sin(pi*f)**2
            pts.append([(x+dx*f+.004*sin(f*8+i)+s*w,max(-2.538,y+dy*f),Z+.00077) for s in (-1,1)])
        grid(pts,'wet_mark' if i%3 else 'tea',False)
    for i in range(28):
        x,y=choice([(.91,-2.482),(.921,-2.313),(.172,-2.475)])
        x+=u(-.065,.074); y+=u(-.041,.029)
        r=u(.0019,.005)
        oval((x,y,Z+.0008),(r,r*.83,r*.45),'tea' if i%4==0 else 'water',6,3)
    for x,y,rx,ry in [(.898,-2.203,.042,.031),(.913,-2.241,.033,.04),(.903,-2.316,.027,.064)]:
        rows=[]
        for j in range(4):
            row=[]
            for k,(a,b) in enumerate(circle(18)):
                v=[.06,.79,.96,1][j]*(1+.135*sin(2.3*k)+.193*sin(1.5*k))
                row.append((x+rx*a*v,y+ry*b*v,Z+[.00128,.00133,.00116,.00021][j]))
            rows.append(row)
        grid(rows,['tea','tea','wet_mark'],True,True)
    B.flush('cup_splash')

def order_tin():
    R.seed(SEED+759)
    B.place((1.198,-2.406,Z-.0002),rot(-.073))
    for i in range(43):
        # Scratches, bare zinc at the upper lip, scuffed rubbed lid.
        x=choice([-.13,.127,.055,-.052])+u(-.01,.009)
        z=choice([.019,.067,.072,.023,.032])+u(-.003,.003)
        w=u(.001,.008)
        oval((x,-.09059,z),(w,.00059,u(.00063,.0021)),choice(['iron','tin','wire','maroon']),6,3,rot(u(-.25,.25),'Y'))
    # Pencil stub wedged across the divider.
    tube([(.078,-.021,.022),(.082,-.018,.043),(.111,-.002,.145)],.005,'mustard',7)
    tube([(.111,-.002,.145),(.113,-.001,.154)],.00513,'tin',7)
    tube([(.113,-.001,.154),(.115,0,.161)],.00494,'rose',7)
    B.flush('scarred_tin')
