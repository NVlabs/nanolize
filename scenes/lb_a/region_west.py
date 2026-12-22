"""Still open / WEST. Distances in metres, facades face -Y.
Static details are batched by trade, bay and bevel size. box() takes local
coordinates about the current pivot(), curve() and mesh() do likewise.
flush() returns a list of objects if independent animation is needed.
Bay index 2 is the produce stall seen in S1 and on the left of S2.
Look in build() for the assembly sequence. All batches use absolute metres
except origin() for the beam, net, pan and running beads. The valance, paper
and vegetation use travelling wind modes baked as relative shape keys.
Keep close props in one of the last calls in build() so upstream scatter and
hinge positions remain stable. S2 sees the meter at about 800 pixels/metre.
"""
import math, random
from math import sin,cos,pi,tau,sqrt,atan2
from mathutils import Vector, Euler, Matrix
import bpy, base, shared, craft
from contextlib import contextmanager

SEED = 861842
BAYS = tuple(zip(base.WEST_BAYS,base.WEST_BAYS[1:]))
THRESHOLDS = (.145,.246,.176)
HEADS = (2.26,2.38,2.23)
BALCONIES = (base.UPPER_Z[1]-.06,base.UPPER_Z[1]+.118,base.UPPER_Z[1]-.021)
FRONTS = (-.87,-.715,base.BALCONY_Y-.047)
LEAVES = 10
PANEL_PAIRS = 4
REPLACED = {3,12,16,22,27}
PATCHED = {4,8,12,15,18,21,25,28}
DROPPED = {2,15,26}
RAIL_COUNT = 14
MISSING = {(0,4),(1,11),(2,3),(2,10)}
TIES = (6,7,9)
VINES = (4,8,15,9,6)

# Stock in local bay coordinates. Crates use bay, x, y, z, w, d, h, yaw.
# Baskets use bay, x, y, radius, height, yaw, high detail.
# Pots use bay, x, y, radius, height, finish.
NAILED={6,11,22,27,29}
CANVAS_CELLS = (224,21)
GUST_CENTRES = (25,83,132)
CRATES = (
    (0,-.421,-.784,-.001,.62,.40,.302,-.26),
    (1,.283,-1.18,-.001,.492,.324,.22,.527),
    (2,-1.022,-.766,-.001,.598,.365,.288,-.211),
    (2,-1.069,-.726,.286,.498,.371,.243,.017),
    (2,.135,-.745,-.001,.47,.335,.301,-.137))
BASKETS = (
    (0,.259,-.919,.274,.317,.05,False),
    (1,1.025,-1.163,.207,.374,.63,False),
    (2,1.231,-.966,.262,.359,.25,True),
    (2,.424,-1.195,.219,.274,-.37,True))
LOUVRES={(0,1,1),(0,0,-1),(1,1,-1),(2,1,1),(2,0,-1)}
POTS=((0,.913,-.567,.166,.314,'clay'),(1,-.74,-.401,.15,.241,'bottle'),
    (2,1.041,-.661,.197,.332,'clay'),(2,.608,-.647,.154,.24,'bottle'),(2,-.876,-.67,.179,.258,'brick'))
BEAM_ANCHOR = (.681,-.626,2.139)
BEAM_INCLINE = .337
ARM_TIP = -.199
ARM_WEIGHT = .164
DROP = .417
NET_ROWS=17
NET_SPAN=14

CROSSBARS=((1.05,),(1.32,),(.975,1.54))
TRANSOM_LIGHTS=12
OUTRIGGERS=6
CABLE_LOOPS=4
CLEATS_PER_SIDE=7
CHIP_FIELDS=(3,4,4)
LEAKS=(1,1,2)
SPLASH_COUNTS=(71,109)
# Independent local sequences allow a change to a scatter without altering other bays.
SEEDS=dict(hood=1001,canvas=984,wall=83,market=112,vines=700,roots=91,
           storage=510,rail=751,pipe=944,net=1073,notice=1652,cane=300,jars=306,leaks=456,steps=529)
ZERO = (0,0,0)
X = (1,0,0)
Y = (0,1,0)
Z = (0,0,1)
rng=random.Random()
U=rng.uniform
pick=rng.choice

def materials():
    def finish(key,col,r=.48,mt=0,n=6,d=.0009,s=(1,1,1),under=None,coat=.09,var=.47,grime=0,emit=None):
        m=shared._mat('WEST_'+key,col,r,mt,n,d,s,under,coat,var,emit)
        if grime: craft.grime(m,amount=grime,height=.89,seed=len(M)*.04)
        M[key]=m
    for i,col in enumerate(('#ABA088','#998373','#B3AD97')):
        M['lime'+str(i)] = craft.grime(shared.plaster('WEST_'+str(i)+'_',col),amount=.86,height=1.14,seed=i+2)
    for i,col in enumerate(('#624536','#77503B',shared.TEA,'#533D32','#89634C','#506C70','#958265','#92553C','#506558')):
        finish('plank'+str(i),col,.49,0,10,.00064,(3.7,3.2,.235),'#AA865F' if i!=6 else '#734A38',.17,.65,.69)
    finish('bar','#714928',.41,0,13,.00061,(.24,3,3.5),'#B5946B',.19,.57,.41)
    finish('knot','#44291B',.59,0,26,.00041)
    finish('scratch','#A2825D',.63,0,44,.00053)
    finish('enamel','#D8D0B8',.31,.29,16,.00033,(1,1,1),'#6B5946',.43)
    finish('oxide','#914D39',.42,.48,19,.00087,(3,3,.52),'#445147',.21,.63,.61)
    finish('plate','#997745',.38,.36,34,.00031,under='#59422A')
    finish('moss','#485934',.53,0,62,.0014,(2,2,.65),'#636044',.25,.69)
    finish('ricewine','#673419',.19,.16,n=9,d=.00011,coat=.71)
    finish('greenglass','#215745',.16,.22,n=13,d=.00009,coat=.73)
    finish('indigo','#304E70',.28,.34,n=17,d=.00021,under='#954D2E',coat=.46)
    finish('pepper','#9D3420',.43,0,51,.0011,(3.,3.,.72),'#C07438',.39,.7)
    finish('pepper2','#C04821',.41,0,62,.0008,(2.,2.,.91),'#975C2A',.35,.6)
    finish('pepper3','#7D271C',.47,0,57,.0009,(2.,2.,.84),'#A45737',.37,.5)
    finish('bulb','#BE9763',.51,0,17,.00035,(3,3,.29),'#7C4727',.24)
    finish('root','#D4C29B',.51,0,24,.00037,(1,1,.26),'#9F8354',.26)
    finish('straw','#B6AB60',.52,0,15,.00029,(1,1,6),'#786334',.13)
    finish('bamboo','#B18249',.36,0,21,.00032,(4,4,.18),'#81522F',.24)
    finish('cane','#BD8B52',.56,0,27,.00039,(.6,.6,3),'#62452C')
    finish('split','#DFBB79',.51,0,26,.00022,(.6,.6,4),'#885A33')
    finish('cord','#947955',.76,0,80,.00025)
    finish('tar','#282625',.4,.2,13)
    finish('shade','#262323',.81,0,8)
    finish('cast','#463D34',.43,.64,24,.00074,(1,1,1),'#935433',.25,.62,.3)
    finish('zinc','#888179',.31,.76,16,.0005,(1,1,1),'#8D5137',.23)
    finish('rust','#8A4D31',.52,.42,17,.0009,(1,1,1),'#472D21')
    finish('brass','#B28950',.32,.73,29,.0005,(1,1,1),'#594C37',.28)
    finish('bell','#B39561',.38,.59,14,.0003,(1,1,2.7),'#63503D',.31,.49)
    finish('tin',shared.SLATE,.36,.63,7,.00047,(4,.5,1),'#834032',.48,.47,.52)
    finish('bottle','#3E5C51',.39,.25,7,.00056,(2,2,.55),'#946643',.26,.47,.58)
    finish('cement','#817C6F',.7,0,4,.0023,(1,1,1),'#524F42',.18,.64,.81)
    finish('stone','#9D9787',.62,0,5,.0022,(1,1,1),'#6F6353',.3,.71,.36)
    finish('soot','#514C40',.7,0,7,.0018,(1,1,1),'#7D704F',.16)
    finish('glass','#354242',.19,.24,8,.00013,(2,2,.31),None,.49)
    finish('amber','#82593F',.3,.19,5,.00038,(2,2,.57),None,.4,emit=((1,.50,.22),.32))
    finish('dust','#6C5440',.32,.12,9,.00029,(1,1,.45),None,.31,emit=((.82,.39,.15),.125))
    finish('paper','#C8AD7E',.74,0,15,.00042,(1,1,.76),'#846046')
    finish('clay','#A55837',.66,0,12,.0008,(1,1,1),'#583C32',.24,.43,.45)
    finish('brick','#834832',.75,0,8,.0012,(1,1,1),'#B0755A',.12,.54,.57)
    finish('glue','#957C56',.72,0,29,.00031,(1,1,.5),'#735E49')
    finish('dye','#94432E',.67,0,47,.00023,(1,1,.62),'#C19063')
    finish('rind','#BB742A',.42,0,67,.00076,under='#8E642F',coat=.38)
    finish('leaf','#586F33',.43,0,23,.0003,coat=.42)
    finish('shoot','#839E43',.39,0,31,.00025,coat=.4)
    finish('bay','#405940',.48,0,18,.00037,coat=.4)
    finish('limeleaf','#9EA44D',.32,0,24,.00034,(1,1,1),'#7D6639',.51)
    finish('saffron','#BE9941',.43,0,34,.00045,(1,1,1),'#98632A',.48,.66)
    finish('drytip','#997735',.46,0,16,.0004,(1,1,1),'#614526',.22)
    finish('vein','#B4AB60',.37,0,41,.00019,coat=.27)
    finish('dew','#839AA0',.082,.19,n=0,coat=.74)
    drops=craft.principled(M['dew'])
    drops.inputs['Transmission Weight'].default_value=.47
    drops.inputs['IOR'].default_value=1.333
    drops.inputs['Coat IOR'].default_value=1.333
    drops.inputs['Coat Roughness'].default_value=.035
    for leaf in ['leaf','bay','shoot','limeleaf','drytip','saffron']:
        nt=M[leaf].node_tree
        p=craft.principled(M[leaf])
        p.inputs['Coat Roughness'].default_value=.065
        t=nt.nodes.new('ShaderNodeBsdfTranslucent')
        t.location=(120,-790)
        nt.links.new(p.inputs['Base Color'].links[0].from_socket,t.inputs['Color'])
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.location=(410,-38)
        mix.inputs[0].default_value=.37
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(t.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
    for i,h in enumerate(('#8E694B','#B59E79','#6F8172','#845246','#544535')):
        finish('duck'+str(i),h,.63,0,4,.001,(2,1,.74),'#514537',.13,.68,.36)

@contextmanager
def pivot(p,rot=ZERO):
    global T
    before=T
    T=T@Matrix.Translation(p)@Euler(rot).to_matrix().to_4x4()
    try: yield
    finally: T=before

def mesh(m,v,f,bev=0,smooth=False):
    a,b,c,ma=data.setdefault((bev,smooth),([],[],[],{}))
    k=len(a)
    a.extend(tuple(T@Vector(p)) for p in v)
    b.extend(tuple(k+i for i in q) for q in f)
    if isinstance(m,str): c.extend([ma.setdefault(m,len(ma))]*len(f))
    else: c.extend(ma.setdefault(h,len(ma)) for h in m)

def box(m,p,d,b=.002,r=None):
    if r:
        with pivot(p,r): box(m,ZERO,d,b)
    else: mesh(m,shared._cuboid(p,d),shared._FACES,b)

def curve(m,pts,r=.005,loop=False):
    # A four or six sided extrusion for small trim and wire
    wires.setdefault((m,r),[]).append(([tuple(T@Vector(q))+(1.,) for q in pts],loop))

def flush(label):
    out=[]
    name='WEST_'+label
    for (bev,smooth),(v,f,idx,mats) in data.items():
        me=bpy.data.meshes.new(name)
        me.from_pydata(v,[],f)
        for m in mats: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',idx)
        if smooth: me.polygons.foreach_set('use_smooth',[True]*len(f))
        me.update()
        o=bpy.data.objects.new(name,me)
        col.objects.link(o)
        if bev:
            mod=o.modifiers.new('WEST_worn edges','BEVEL')
            mod.width=bev
            mod.segments=1 if bev<=.002 else 2
            mod.harden_normals=True
            mod.use_clamp_overlap=False
        out.append(o)
    for (m,r),lines in wires.items():
        cu=bpy.data.curves.new(name+'_'+m,'CURVE')
        cu.dimensions='3D'
        cu.bevel_depth=r
        cu.bevel_resolution=1 if r>.008 else 0
        cu.use_fill_caps=True
        cu.materials.append(M[m])
        for pts,loop in lines:
            sp=cu.splines.new('POLY')
            sp.points.add(len(pts)-1)
            sp.points.foreach_set('co',[x for p in pts for x in p])
            sp.use_cyclic_u=loop
        o=bpy.data.objects.new(cu.name,cu)
        col.objects.link(o)
        out.append(o)
    data.clear()
    wires.clear()
    return out

def turn(m,p,prof,n=16,rot=ZERO,smooth=True):
    with pivot(p,rot):
        v=[(r*cos(tau*i/n),r*sin(tau*i/n),z) for r,z in prof for i in range(n)]
        f=[(j+i,j+(i+1)%n,j+(i+1)%n+n,j+i+n) for j in range(0,len(v)-n,n) for i in range(n)]
        mesh(m,v,f,0,smooth)

def bolt(p,r=.008,m='zinc',h=.005):
    # Front-facing slotted screws, slightly proud
    x,y,z=p
    a=U(0,pi)
    v=[(x+r*cos(a+i*tau/8)*s,y-d,z+r*sin(a+i*tau/8)*s) for d,s in ((0,1),(h,.79)) for i in range(8)]
    mesh(m,v,[(i,(i+1)%8,8+(i+1)%8,8+i) for i in range(8)]+[tuple(range(8,16))])
    if r>=.005 and m!='shade':
        # slotted heads
        mesh('shade',[(x+r*(u*cos(a)-b*sin(a)),y-h-.00018,z+r*(u*sin(a)+b*cos(a)))
             for u,b in ((-.78,-.119),(.78,-.119),(.78,.119),(-.78,.119))],[(0,1,2,3)])

def steps(i,w):
    # actual chipped stone nosings
    h=THRESHOLDS[i]
    stages=[(.47,h)] if i!=1 else [(.82,.122),(.51,h)]
    prev=-.002
    for j,(d,top) in enumerate(stages):
        lx,rx=-w/2+.018,w/2-.018
        y=-d
        a,b=U(.028,.108),U(.051,.127)
        xy=[(lx,y+a),(lx+.29*a,y+.63*a),(lx+.7*a,y+.13*a),(lx+a,y),
            (rx-b,y),(rx-.73*b,y+.23*b),(rx-.43*b,y+.37*b),(rx,y+.84*b),(rx,.28),(lx,.28)]
        if i==0: xy=xy[:4]+[(rx,y)]+xy[-2:]
        n=len(xy)
        v=[(x,t,z) for z in (prev,top) for x,t in xy]
        mesh('cement',v,[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(q,(q+1)%n,n+(q+1)%n,q+n) for q in range(n)],.006)
        prev=top-.001
    box('stone',(0,-.125,h+.029),(w-.44,.353,.06),.005)
    for y in (-.275,-.218):
        box('cast',(0,y,h+.061),(w-.39,.011,.012),.002)

def structure(i,w):
    floor=THRESHOLDS[i]
    head=HEADS[i]
    top=base.UPPER_Z[-1]+(.07,-.145,.13)[i]
    lime='lime'+str(i)
    back=base.SHOP_Y[1]
    box('shade',(0,(back+.23)/2,top/2),(w,back-.23,top),0)
    box(lime,(0,.076,(top+head+.383)/2),(w,.31,top-head-.383),.006)
    for side in (-1,1):
        x=side*(w/2-.129)
        box(lime,(x,.026,1.52),(.258,.421,3.04),.008)
        for z,th,mat in ((.24,.484,'cement'),(.495,.036,'stone'),(2.891,.11,'cement'),(3.021,.147,lime)):
            box(mat,(x,-.027,z),(.257,.379,th),.006)
        box('plank3',(side*(w/2-.29),.013,(head+floor)/2),(.088,.25,head-floor),.004)
        box('bar',(side*(w/2-.283),-.131,(head+floor)/2),(.09,.046,head-floor),.004)
    for z in (head+.04,head+.374):
        box('bar',(0,.01,z),(w-.413,.29,.09),.004)
    for j in range(TRANSOM_LIGHTS):
        pitch=(w-.495)/TRANSOM_LIGHTS
        x=(j-(TRANSOM_LIGHTS-1)*.5)*pitch
        box('dust' if i==2 and j not in (3,10) else 'glass',(x,.03,head+.207),(pitch-.016,.022,.274))
        box('plank3',(x-pitch/2,-.018,head+.21),(.029,.105,.28))
        if i==2:
            box('bar',(x,-.048,head+.223),(pitch,.038,.02))
            box('bottle',(x,-.029,head+.20),(.015,.028,.27))
    for z in (base.UPPER_Z[2]+.017*i,top-.065,top+.072):
        box('cement',(0,.006,z),(w-.002,.443,.113),.007)
    steps(i,w)

def hinges(id,span,h):
    for j,z in enumerate((.23,h-.244)+((.93,) if id%10 in (0,3,6,9) else ())):
        x=span/2-.034
        if id>=20:
            z+=.026*sin(id*3.81+1.5*j)
            if id in (24,27) and j==1:
                # One re-hung leaf and a later, longer replacement strap.
                state=rng.getstate()
                for a in (-.049,.002):
                    bolt((x+a,-.031,h-.243),.004,'shade',.003)
                    streaks(x+a,-.031,h-.251,.08,.011,'rust',3)
                rng.setstate(state)
                with pivot((x,-.036,z-(.164 if id==24 else -.081)),(0,.081 if id==24 else -.054,0)):
                    box('oxide' if id==24 else 'zinc',(-.044,0,0),(.162,.012,.039),.002)
                    curve('cast',[(.029,-.009,-.048),(.029,-.009,.048)],.012)
                    for a in (-.036,.022):
                        curve('rust',[(.029,-.009,a),(.029,-.009,a+.013)],.015)
                    for a in (-.104,-.002): bolt((a,-.006,0),.007,'brass')
                continue
        bad=id in DROPPED and j==0
        with pivot((x,-.032,z-.132*bad),(0,.17*bad,0)):
            box('plank1',(-.032,.009,0),(.068,.014,.05))
            box('cast',(-.017,0,0),(.102,.009,.054))
            curve('rust' if bad else 'zinc',[(.029,-.007,-.04),(.029,-.007,.04)],.011)
            for a in (-.049,.002): bolt((a,-.004,0),.006)
    for z in ([.37,h-.41] if id%10 in (3,7) else [.81+U(-.042,.042)]):
        with pivot((-.09,-.049,z),(0,U(-.27,.31) if id%6 else 1.19,0)):
            disk((0,.02,0),.015,.028,'cast',10)
            box('bar',ZERO,(.105,.026,.031))
            bolt((0,-.012,0))

def shutter_leaf(id,span,h):
    mat='plank'+str(pick([0,1,2,3,4] if id>=20 else ([3,4,8] if id>=10 else [2,7,4])))
    if id in REPLACED: mat='plank5' if id in (27,3,12) else 'plank6'
    mat={23:'plank7',24:'plank4',25:'plank3',26:'plank8',28:'plank0'}.get(id,mat)
    box(mat,(0,0,h/2),(span-.008,.036,h),.004)
    for side in (-1,1):
        box(mat,(side*(span/2-.025),-.019,h/2),(.043,.024,h-.002))
    for z in (.083,.646,h-.083):
        box('bar' if id%4 else mat,(0,-.024,z),(span-.091,.02,.072))
    if id in PATCHED:
        with pivot((0,-.04,U(.17,.48)),(0,U(-.11,.13),0)):
            box(pick(['plank6','bar','plank8']),ZERO,(span-.041,.019,.086))
            for side in (-1,1): bolt((side*.093,-.009,0))
    hinges(id,span,h)
    repairs(id,span,h)
    if id>=23:
        state=rng.getstate()
        closing_marks(id,span,h)
        rng.setstate(state)
    if id==29:
        global plait_hook
        state=rng.getstate()
        peppers()
        plait_hook=T@Vector((-.055,-.101,1.813))
        rng.setstate(state)

def split(x,y,z,dx,dz,width,m,steps=14):
    v=[]
    phase=U(-1,1)
    for j in range(steps):
        t=j/(steps-1)
        w=width*U(.45,1.31)*(.01+sin(t*pi)**.66)
        a=phase+t*7
        xx=x+dx*t+dz*(.004*sin(a)+U(-.003,.003))
        zz=z+dz*t+dx*(.006*cos(a)+U(-.003,.003))
        if abs(dz)>abs(dx): v.extend([(xx-w,y,zz),(xx+w,y,zz)])
        else: v.extend([(xx,y,zz-w),(xx,y,zz+w)])
    # The two banks of a wood split are coplanar. Keep one outline.
    mesh(m,v,[tuple(range(0,len(v),2))+tuple(range(len(v)-1,0,-2))])

def knot(x,z,size):
    # Oval knot with torn fibres following the grain
    v,f,ms=[],[],[]
    for k,r in enumerate((.01,.41,.63,.76,.82,.95,1.07,1.115,1.24)):
        for j in range(24):
            a=j*tau/24
            xx=x+size*r*cos(a)*(1+.16*sin(a*3))+.0028*sin(a*2)*r
            zz=z+size*(1.23+.73*r)*r*sin(a)*U(.976,1.024)
            v.append((xx,-.01839-.00021*sin(a*4)*r,zz))
            prev=(j-1)%24
            if k and not (k>4 and j%9==0):
                f.append((24*k+j,24*k+prev,24*(k-1)+prev,24*(k-1)+j))
                ms.append(('shade','knot','soot','knot','bar','knot','plank2','knot','plank4')[k])
    mesh(ms,v,f)
    split(x,-.01879,z-.006,.002,size*5,.0012,'shade')

def pull(id,x,z):
    global pull_hook
    with pivot((x,-.02,z),(0,U(-.092,.064),0)):
        # vertical strap octagon inlaid in the old face
        metal='cast' if id!=29 else 'bell'
        outline=[(-.028,-.029),(-.014,-.056),(.014,-.056),(.028,-.029),(.028,.029),(.014,.056),(-.014,.056),(-.028,.029)]
        v=[(a,y,b) for y in (.003,-.005) for a,b in outline]
        mesh(metal,v,[tuple(range(8,16)),tuple(reversed(range(8)))]+[(k,(k+1)%8,8+(k+1)%8,k+8) for k in range(8)],.001)
        for zz in (-.039,.039): bolt((0,-.005,zz),.006,'zinc')
        disk((0,-.007,0),.023,.007,'cast',18)
        disk((0,-.013,0),.016,.011,metal,18)
        ring('cast',(0,-.027,0),.017,.013,.005,pi/2)
        ring(metal,(0,-.041,-.052),.046,.052,.006,.093,24)
        if id==29: pull_hook=T@Vector((0,-.041,-.104))
        ring('rust',(0,-.014,.0),.019,.017,.002)
        for s in (-1,1):
            curve('zinc',[(s*.042,-.042,-.038),(s*.048,-.042,-.05),(s*.045,-.042,-.066)],.008)

def repairs(id,span,h):
    state=rng.getstate()
    rng.seed(SEED+id*37)
    if id in NAILED:
        # A cleat sistered over the split stile, old nail and new nail.
        z=h-.39 if id==29 else U(.501,1.39)
        with pivot((span*.5-.026,-.032,z),(0,.043,0)):
            box('plank6',ZERO,(.039,.013,.128))
            bolt((0,-.007,.049),.007,'rust')
            bolt((.003,-.006,-.036),.005,'zinc')
            curve('zinc',[(.004,-.005,-.021),(.005,-.02,-.018),(.012,-.021,-.006)],.002)
    if id>=20:
        for side in (-1,1):
            x=side*(span/2-.025)
            for z in (.083,.646,h-.083):
                bolt((x,-.031,z+U(-.006,.006)),.0055,pick(['cast','rust','zinc']),.0029)
                if id>=25:
                    bolt((x+.003,-.031,z-.018),.003,'shade',.0009)
                    streaks(x,-.0312,z,.08,.009,'knot',3)
            # rubbed edge highlights in broken groups
            for k in range(12):
                zz=U(.047,h-.184)
                split(x+side*U(.015,.019),-.03123-.00001*k,zz,.002,U(.028,.163),U(.00049,.002),pick(['scratch','knot','plank6']),7)
        for j in range(15):
            x=U(-span/2+.063,span/2-.063)
            z=U(.098,h-.28)
            split(x,-.01823-j*.00001,z,U(-.003,.003),U(.034,.322),U(.00073,.0019),pick(['knot','shade','scratch','plank6']))
        if id in (21,24,27,29):
            knot(-.033,h-.509,.017)
            knot(.055,.435,.011)
        for j in range(3):
            x=U(-span/2+.059,span/2-.059)
            z=U(.108,1.3)
            for k in range(7):
                split(x,-.01849-k*.00001,z+U(-.018,.026),U(-.049,.058),U(-.016,.013),U(.00043,.00156),pick(['scratch','knot','knot']),6)
        if id in (23,27,29):
            x=.033 if id==29 else -.027
            z=1.114 if id==29 else 1.025
            for k in range(35):
                a=U(0,pi*1.78)
                xx=x+.049*cos(a)
                zz=z-.052-.057*sin(a)
                tear(pick(['knot','scratch','plank1','plank6']), (xx,-.01862-k*.000009,zz),U(.002,.013),U(.004,.023),.5)
            pull(id,x,z)
        # pairs of slim applied beads on the two newest shutters
        if id in (27,28):
            for side in (-1,1):
                box('bottle' if id==27 else 'plank4',((span/2-.058)*side,-.024,(h+.569)/2),(.011,.019,h-.804))
    rng.setstate(state)

def shutters(i,w):
    floor=THRESHOLDS[i]+.072
    h=HEADS[i]-floor-.021
    clear=w-.589
    for j in range(17):
        box('plank'+str(pick([1,0,3,8])),((j-8)*clear/17,.092+U(-.01,.01),floor+h/2),(clear/17-.003,.045,h+.065),.003)
    depths=((.289,.069,.145,.252),(.177,.313,.243,.086),(.229,.111,.168,.271))[i]
    dx=(clear-.65)/(2*PANEL_PAIRS)
    x=-clear/2
    for j in range(LEAVES):
        if j in (4,5):
            run=.325
            start=-.084 if j==4 else -.113
            end=-.113 if j==4 else -.084
        else:
            run=dx
            d=depths[(j if j<4 else j-2)//2]
            start=-.084-d*(j%2)
            end=-.084-d*(1-j%2)
        with pivot((x+run/2,(start+end)/2,floor+U(0,.009)),(0,0,atan2(end-start,run))):
            shutter_leaf(10*i+j,math.hypot(run,end-start),h)
        x+=run

def links(a,b,sag,mat):
    start,end=Vector(a),Vector(b)
    def pos(t): return start.lerp(end,t)-Vector((0,.024,sag))*sin(t*pi)
    points=[pos(k/100) for k in range(101)]
    lengths=[0]
    for k in range(100): lengths.append(lengths[-1]+(points[k+1]-points[k]).length)
    count=max(2,round(lengths[-1]/.0245))
    k=1
    for j in range(count+1):
        distance=lengths[-1]*j/count
        while lengths[k]<distance-1e-7: k+=1
        t=(k-1+(distance-lengths[k-1])/(lengths[k]-lengths[k-1]))*.01
        o=pos(t)
        direction=(pos(t+.01)-pos(t-.01)).normalized()
        a=direction.cross(Vector(Y)).normalized()
        b=direction.cross(a).normalized()
        plane=j*pi*.5+.21+sin(t*7)*.217
        n=a*cos(plane)+b*sin(plane)
        vs=[]
        for sign in (1,-1):
            for i in range(7):
                q=pi*(i/6-.5)
                vs.append(o+sign*((.011*cos(q)+.007)*direction+.009*sin(q)*n))
        curve(mat if j%6 else 'rust',vs,.0036,True)

def lock(x,y,z,high):
    mat='brass' if not high else 'zinc'
    with pivot((x,y,z),(0,.074 if not high else -.162,0)):
        box('cast',(0,.01,.031),(.061,.026,.162))
        for a in (-1,1):
            bolt((a*.016,-.004,.094),.007,'zinc')
        ring('cast',(0,-.024,-.012),.029,.023,.008,pi/2)
        with pivot((0,-.044,-.084),(0,.053 if high else -.033,-.391 if high else .185)):
            if not high:
                box(mat,ZERO,(.098,.041,.071),.007)
                for dz in (-.027,.026): box('bell',(0,-.001,dz),(.099,.044,.004),.001)
                disk((0,-.023,0),.014,.007,'cast')
                disk((0,-.027,0),.01,.005,'bell')
                box('shade',(0,-.031,-.003),(.004,.003,.013),.001)
                for a in (-1,1):
                    bolt((a*.038,-.021,.017),.004,'brass')
            else:
                disk(ZERO,.043,.032,'cast',24)
                ring('zinc',(0,-.016,0),.033,.033,.003)
                disk((0,-.017,0),.018,.006,'brass')
                box('shade',(0,-.021,0),(.018,.003,.005),0)
            curve('zinc',[(-.023,0,.023)]+[(.023*cos(k*pi/12),0,.065+.023*sin(k*pi/12)) for k in range(12,-1,-1)]+[(.023,0,.025)],.006)
    for side in (-1,1):
        anchor=side*.251
        ring('cast',(anchor,-.077,.037),.021,.021,.005,pi/2)
        box('cast',(anchor,-.058,.038),(.031,.04,.021))
        links((anchor,-.087,.037),(x+.02*side,y-.044,-.017),(.031 if side<0 else .082) if high else (.137 if side<0 else .106),'cast' if high else 'zinc')

def bars(i,w):
    for j,z in enumerate(CROSSBARS[i]):
        with pivot((0,-.196,z),(0,-.031 if not j else .054,0)):
            box('bar' if j==0 else 'cast',ZERO,(.756 if j==0 else .635,.066,.079 if j==0 else .055),.004)
            for s in (-1,1):
                box('cast',(.251*s,.058,.004),(.056,.118,.173))
                box('zinc',(.251*s,-.04,.019),(.037,.013,.129))
                box('cast',(.251*s,-.006,.072),(.046,.099,.022))
                box('cast',(.251*s,-.006,-.047),(.046,.099,.022))
                bolt((.251*s,-.046,-.025),.009,'cast')
            lock(-.069 if j else .033,-.051,.0,j)

def awning(i,w):
    y=(-.928,-1.06,-1.247)[i]
    z=(2.548,2.672,2.56)[i]
    for j in range(OUTRIGGERS):
        x=(j/(OUTRIGGERS-1)-.5)*(w-.276)
        curve('cast',[(x,-.097,z+.22),(x,y,z-.048),(x,-.106,z-.214)],.018)
        box('cast',(x,-.133,z),(.07,.05,.554))
    for t in (.0,.48,.904):
        box('bar',(0,y*(1-t)-.1*t,z-.048+t*.265),(w-.063,.042,.054))
    for j in range(5):
        width=(w-.052)/5
        x=(j-2)*width
        v=[]
        n=60
        for k in range(n+1):
            rise=.012*sin(tau*k/10)+.005*(j%2)
            a=x+width*(k/n-.5)
            v.extend([(a,y+.021*sin(j*6.73)-.04,z+rise),(a,-.071,z+.252+rise)])
        mesh('tin' if j!=i else 'rust',v,[(k,k+2,k+3,k+1) for k in range(0,2*n,2)],smooth=True)
        # folded sheet return
        mesh('rust',v[::2]+[(x,y+.003,z-.008) for x,y,z in v[::2]],
             [(k,k+1,k+n+2,k+n+1) for k in range(n)])

    return y,z

def upper(i,w):
    top= BALCONIES[i]
    y=FRONTS[i]
    box('cement',(0,y/2,top-.094),(w-.018,-y,.188),.008)
    box('stone',(0,y,top-.147),(w-.026,.067,.043),.005)
    pitch=(w-.202)/RAIL_COUNT
    for k in range(RAIL_COUNT+1):
        x=(k-7)*pitch
        box('cast',(x,y+.064,top+.474),(.032,.035,.953))
        if k==14 or (i,k) in MISSING: continue
        with pivot((x+pitch/2,y+.064,top+.431)):
            curve('bottle' if i==2 else 'cast',[(0,0,-.32),(-pitch/2,0,.02),(0,0,.299),(pitch/2,0,.02)],.01,True)
    for dz in (.095,.76,.942):
        box('bottle' if i==2 else 'cast',(0,y+.064,top+dz),(w-.141,.063,.047),.003)
    for level,z in enumerate((top,base.UPPER_Z[2])):
        for side in (-1,1):
            x=side*w*.223
            width=w*.331
            box('plank3',(x,-.104,z+1.43),(width,.116,1.65),.004)
            casement(i,level,side,x,z,width)
            box('cement',(x,-.113,z+.59),(width+.125,.367,.094),.009)

def puff(frame):
    return .085+.08*sin(frame*.147)+sum(a*math.exp(-((frame-b)/d)**2)
        for b,a,d in zip(GUST_CENTRES,(.87,1,.48),(12,16,10)))

def wavekeys(o,offsets,functions):
    """offsets[v][k] is the displacement at vertex v for spatial mode k."""
    o.shape_key_add(name='WEST_rest')
    for j,(name,func) in enumerate(functions):
        k=o.shape_key_add(name='WEST_'+name,from_mix=False)
        k.slider_min=-1.5
        k.slider_max=1.5
        for pt,vs in zip(k.data,offsets):
            pt.co+=Vector(vs[j])
        for frame in range(-12,138,4):
            k.value=func(frame)
            k.keyframe_insert('value',frame=frame)

def tie(p,length):
    x,y,z=p
    curve('cord',[(x+.003*sin(t*.5),y+.041*cos(t*tau/16),z+.048*sin(t*tau/16)) for t in range(16)],.005,True)
    curve('cord',[(x+.016+.005*sin(t),y-.047,z+.018*cos(t)) for t in range(7)],.007)
    curve('cord',[(x+.016,y-.046,z),(x+.029,y-.054,z-.035),
          (x+.013,y-.069,z-.55*length),(x+.017,y-.072,z-length)],.004)
    for j in range(3):
        curve('split',[(x+.017,y-.072,z-length),(x+U(.007,.031),y-U(.06,.082),z-length-U(.015,.055))],.0015)

def runnels(name,socket,seed,height,radius):
    """Form, let go and stretch. The moving contact point is baked each frame."""
    roll=random.Random(seed)
    bead=Vector(socket(0))
    water_drop(bead,radius,1.12)
    obs=flush(name)
    origin(obs,bead)
    ob=obs[0]
    duration=24*math.sqrt(2*height/9.81)
    start=-roll.randint(12,22)
    while start<131:
        # Keep at least two frames at zero scale between drops so motion
        # blur sees no flying streak on the return to the hem.
        grow=roll.randint(4,10)
        release=start+grow
        v=Vector(socket(release))-Vector(socket(release-1))
        vx,vy=.23*v.x+.003,.21*v.y+.001
        for k in range(grow+1):
            f=start+k
            a=k/grow
            ob.location=T@Vector(socket(f))
            ob.scale=(a**.57,a**.57,a**.91*(.74+.74*a))
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('scale',frame=f)
        p=Vector(socket(release))
        size=roll.uniform(.82,1.1)
        for k in range(1,math.ceil(duration)+1):
            t=k/duration
            ob.location=T@(p+Vector((vx*k+.00026*k*k,vy*k+.00011*k*k,-height*t*t)))
            scale=size*max(0,1-t**4)
            ob.scale=(.88*scale,.9*scale,(1.24+t*1.49)*scale)
            ob.keyframe_insert('location',frame=release+k)
            ob.keyframe_insert('scale',frame=release+k)
        start=release+math.ceil(duration)+roll.randint(2,5)
    for fc in ob.animation_data.action.fcurves:
        for point in fc.keyframe_points: point.interpolation='LINEAR'

def valance(i,w,lip,z):
    # Bamboo rod hung from existing tin battens, cord ties cast over rod.
    width=w-(.339 if i==2 else .206)
    y=lip-.075
    z-=.055
    curve('bar',[(-w*.5+.04,y,z),(w*.5-.04,y,z)],.024)
    for j in range(TIES[i]):
        x=width*(j/(TIES[i]-1)-.5)
        tie((x,y,z),U(.051,.153))
        if j in (0,TIES[i]-1,TIES[i]//2):
            curve('cast',[(x,y-.005,z-.014),(x,y+.023,z+.031),(x,lip+.062,z+.022),(x,lip+.071,z-.017)],.012)
    flush('rain ties')
    if i!=2: return
    # Folded heavy cotton. The last two rows roll back around the weighted seam.
    nx,nz=CANVAS_CELLS
    va,fa,ma,keys=[],[],[],[]
    def point(u,v,h=0,rod_y=y):
        x=width*(u-.5)
        t=u*(TIES[i]-1)
        bay=sin(t*pi)**2
        pocket=sin(tau*(t+.105*sin(x*9)+.053*sin(x*17)))
        bunch=sin(tau*(2*t+.163*sin(x*12)-.155*v+.046*sin(x*26+v*5)))
        wrinkle=.006*sin(43*x+v*4+.4*sin(x*22))+.003*sin(73*x-v*2.5)
        folds=.023*pocket+.013*bunch+wrinkle
        sag=.308+.052*cos(x*3.79)+.023*sin(10*x)+.13*(1-u)**6+.048*u**5
        hem=min(1,max(0,(v-.925)/.075))
        xx=x+v*(.025+.009*sin(x*8+v)+.013*pocket)
        yy=rod_y-.028-.013*bay+v*(.027+.027*sin(5*x))+folds*(.24+v)+.009*hem**2
        zz=z-.024*bay-sag*v-.008*bunch*v-.019*bay*v+.004*hem**3
        # A deeper pocket where two ties have slipped, and an old vertical
        # tear. Each bank of the split flaps with a different phase.
        zz-=bay*(.027+.018*sin(8*x)+.021*cos(4.3*x))*(.49+.51*v)
        zz-=.042*math.exp(-((x-.197)/.161)**2)*v
        frayed=math.exp(-((u-.673)/.035)**2)
        zz+=.012*frayed*(sin(u*322)+.62*cos(u*527))*v**11
        slit=math.exp(-((u-.676)/.026)**2)*max(0,(v-.45)/.55)**1.5
        bank=-1 if u<.676 else 1
        yy+=bank*slit*.032
        xx+=bank*slit*.013
        zz+=bank*slit*.021
        phi=4.38*x+1.36*v+.44*pocket
        psi=8.61*x+2.63*v
        bend=v**1.45*(1+.37*slit)
        psi+=bank*slit*.94
        va.append((xx,yy-h,zz))
        keys.append([(.081*bend,.092*bend,.051*bend**1.3),
                    (.023*bend*cos(phi),.052*bend*sin(phi),.033*bend**2*sin(phi+.7)),
                    (.023*bend*sin(phi),-.052*bend*cos(phi),-.033*bend**2*cos(phi+.7)),
                    (.006*bend*cos(psi),.017*bend*sin(psi),.009*bend**2*sin(psi+.94)),
                    (.006*bend*sin(psi),-.017*bend*cos(psi),-.009*bend**2*cos(psi+.94))])
    for j in range(nz+1):
        v=j/nz
        for k in range(nx+1):
            u=k/nx
            point(u,v)
            if not j or not k: continue
            if k==152 and j>9: continue
            a=len(va)-1
            fa.append((a-1,a,a-nx-1,a-nx-2))
            # Alternating narrow ochre tramlines, sunbleached panel, one salvage strip.
            pat=(k-1)%32
            if k>185 and j>4: color=2 if pat not in (2,5) else 1
            elif k<57: color=3 if pat not in (5,7,25,26) else 0
            else: color=1 if 8<=pat<=21 else (3 if pat in (5,24) else 0)
            if j==nz or j in (2,nz-3): color=4 if j!=nz-3 else 0
            if k in (56,57,185): color=4
            ma.append('duck'+str(color))
    # Raised stitched edge, a slanted darn, and a few stray threads.
    def ribbon(u0,v0,u1,v1,du,dv,n,mat,off=.002):
        for l in range(n+1):
            t=l/n
            u,v=u0+(u1-u0)*t,v0+(v1-v0)*t
            point(u,v,off)
            point(u+du,v+dv,off)
            a=len(va)-1
            if l:
                fa.append((a-3,a-2,a,a-1))
                ma.append(mat)
    ribbon(0,.975,151/nx,.975,0,.02,151,'duck0',.004)
    ribbon(152/nx,.975,1,.975,0,.02,nx-152,'duck0',.004)
    # Open stitches at the torn edge and unravelling hem.
    for k in range(34):
        u=(151 if k%2 else 152)/nx
        v=.47+.51*(k/34)
        ribbon(u,v,u+.005*sin(k*.71),v+.034+.018*sin(k),.00068,.003,4,'duck1' if k%3 else 'cord',.004)
    for k in range(47):
        u=.635+.083*(k/47)+.002*sin(k)
        if .673<u<.679: continue
        ribbon(u,.992,u+.002*sin(k*2),1.037+.135*cos(k)**4,.00091,0,5,'split' if k%8==2 else 'duck0',.004)
    for u in (.248,.252,.821,.826):
        ribbon(u,.05,u,1,.0018,0,nz,'duck1')
    for l in range(27):
        u=pick((.25,.82,.97,.502,.63))+U(-.017,.017)
        ribbon(u,.985,u+U(-.004,.009),1+U(.021,.153),.00088,0,4,'duck'+str(pick([0,1,4])))
    # Stitched salvage cloth and a skinned corner. Keep even stitches on
    # the same animated surface as the hem.
    rng.seed(SEED+SEEDS['canvas'])
    for u0,v0,length,depth,mat in ((.874,.549,.057,.266,'duck0'),(.601,.209,.034,.182,'duck3'),(.329,.598,.068,.259,'duck2')):
        n=16
        for row in range(n+1):
            for k in range(n+1):
                ua=u0+.003*row/n+length*k/n
                vb=v0+depth*row/n+.084*k/n
                point(ua,vb,.004+.001*sin(k+.4*row))
                if row and k:
                    a=len(va)-1
                    fa.append((a-1,a,a-n-1,a-n-2))
                    ma.append(mat)
        for side in (0,1):
            for j in range(13):
                x=length*j/13
                y=side*depth+.084*j/13
                ribbon(u0+x,v0+y,u0+x+.0028,v0+y+.01,0,.009,1,'cord',.007)
                x=length*side+.003*j/13
                y=.084*side+depth*j/13
                ribbon(u0+x,v0+y,u0+x+.0005,v0+y+.012,.00091,0,1,'cord',.006)
    for j in range(160):
        u=.001+j/160
        t=.947+.003*cos(31*u)
        if j%31!=1 and abs(u-.676)>.009:
            ribbon(u,t,u+.004,t+.001,0,.0072,2,'cord',.003)
    for k in range(21):
        u=.762+.006*sin(k*.25)
        v=.61+.016*k
        ribbon(u-.004,v,u+.004,v-.018,.0007,.009,3,'split' if k%3==2 else 'duck0',.006)
    # Small hem beads take their displacement from the point of contact
    # instead of travelling with respect to the canvas.
    for j in range(36):
        u=U(.008,.994)
        if .673<u<.679: u=.682
        point(u,1.0,.002)
        center=Vector(va.pop())
        modes=keys.pop()
        r=U(.0026,.0058)
        first=len(va)
        for q,(rad,dz) in enumerate(((.027,-1.82),(.82,-1.43),(1,-.76),(.7,-.16),(.03,.41))):
            for l in range(6):
                va.append(tuple(center+r*Vector((rad*cos(tau*l/6),rad*sin(tau*l/6),dz))))
                keys.append(modes)
                if q>0:
                    a=first+6*q+l
                    b=first+6*q+(l+1)%6
                    fa.append((a-6,b-6,b,a))
                    ma.append('dew')
    mesh(ma,va,fa,smooth=True)
    o=flush('waxed valance')[0]
    # Run-off below old nail holes in the tin soaks into the fabric. Keep
    # the stain coordinate on the rest mesh through all five shape keys.
    attr=o.data.attributes.new('WEST_soak','FLOAT','POINT')
    tracks=[(.024,.018),(.258,.011),(.542,.018),(.566,.009),(.723,.014),(.862,.013),(.973,.023)]
    for q,(cx,cy,cz) in enumerate(va):
        u=cx/width+.5
        v=(z-cz)/.36
        wet=0.
        for j,(centre,spread) in enumerate(tracks):
            a=(u-centre-.007*sin(5*v+j)-.0026*sin(21*v+3*j))/spread
            wet+=math.exp(-a*a)*(.74+.24*cos(j+4*v))
        attr.data[q].value=min(1,wet+.48*min(1,max(0,(v-.79)*3)))
    modes=[('gust',puff),
          ('lift A',lambda f:(.40+.59*puff(f-4))*cos(.166*f)),
          ('lift B',lambda f:(.40+.59*puff(f-4))*sin(.166*f)),
          ('fray A',lambda f:(.36+.57*puff(f-7))*cos(.318*f)),
          ('fray B',lambda f:(.36+.57*puff(f-7))*sin(.318*f))]
    wavekeys(o,keys,modes)
    mod=o.modifiers.new('WEST_double duck','SOLIDIFY')
    mod.thickness=.0015
    for index,bay in enumerate((2,3,4,5,6,7)):
        # Find the local low point, then bake its exact motion into the bead.
        q=nz*(nx+1)+28*bay
        q=min(range(q+6,q+24),key=lambda k:va[k][2])
        def socket(f):
            p=Vector(va[q])
            for vec,(_,fn) in zip(keys[q],modes): p+=Vector(vec)*fn(f)
            return p+Vector((0,-.002,-.002))
        runnels('drops off the canvas',socket,905+index,.76+.11*(index%3),.0048+.0004*(index%3))

# Service column. A ferrule-clamped soil pipe and one rewired cutout on the
# shutter jamb. All cables end on cleats, in the meter, or in the masonry.
def disk(p,r,h,m,n=16):
    x,y,z=p
    with pivot(p,(pi/2,0,0)):
        v=[(r*cos(tau*k/n),r*sin(tau*k/n),t*h) for t in (-.5,.5) for k in range(n)]
        mesh(m,v,[(k,(k+1)%n,n+(k+1)%n,n+k) for k in range(n)]+[tuple(range(n,2*n))])

def chain_cable(m,start,end,sag,r=.007):
    a,b=Vector(start),Vector(end)
    curve(m,[a.lerp(b,j/18)+Vector((0,-sag*.15,-sag))*sin(pi*j/18) for j in range(19)],r)

@contextmanager
def pipe_rake(active=True):
    global T
    orig=T
    if active:
        shear=Matrix.Identity(4)
        shear[0][2]=-.018
        shear[0][3]=.018*1.293
        T=T@shear
    try: yield
    finally: T=orig

def wiring(i,w):
    top=BALCONIES[i]
    front=FRONTS[i]
    for s in (-1,1):
        # offset one line around the end of the projecting slab
        x=(w/2-.06)*s if i!=2 else (w/2-(.246 if s>0 else .094))*s
        rad=.034 if s==1 else .042
        color='bottle' if i==2 and s>0 else ('cast' if i==1 else 'tin')
        y=-.268
        with pipe_rake(i==2 and s>0):
            curve(color,[(x,-.464,.072),(x,-.401,.074),(x,-.312,.093),(x,-.275,.135),
                         (x,y,.197),(x,y,2.695),(x,y-.024,2.74),(x,front+.15,2.97),
                         (x,front+.104,3.018),(x,front+.096,top+.08)],rad)
            for k,z in enumerate((.265,.612,1.293,2.195,2.583)):
                turn(color if k%2==0 else 'rust',(x,y,z),[(rad,-.037),(rad+.008,-.029),(rad+.008,.016),(rad+.011,.02),
                    (rad+.011,.03),(rad,.031)],16)
                box('cast',(x,-.219,z),(.095,.099,.029))
                for a in (-1,1): bolt((x+.04*a,-.269,z),.006,'rust')
            for j in range(2):
                turn('zinc',(x,y,2.33+.011*j),[(rad-.001,-.003),(rad+.003,-.002),(rad+.003,.002),(rad,.0025)])
            curve('cast',[(x,-.447,.072),(x,-.471,.072)],rad+.008)
            disk((x,-.472,.072),rad*.83,.003,'shade')
        # Cleats screwed at top and underside
        for j in range(CLEATS_PER_SIDE):
            xx=s*(w-.195)*(j+.41)/(2*CLEATS_PER_SIDE)
            yy=-.405 if s<0 else front+.24
            box('cast',(xx,yy,top-.212),(.035,.054,.063))
            box('zinc',(xx,yy,top-.237),(.014,.068,.013))
            bolt((xx,yy-.027,top-.219),.005)
    for j in range(CABLE_LOOPS):
        x0=(-1 if j%2 else 1)*(w/2-.242-.149*(j//2))
        y0=front+.17+j*.036
        r=U(.052,.126)
        z0=top-.267-r
        curve('tar' if j!=1 else 'bottle',[(x0+r*cos(a)*.82,y0+.028*cos(a)+.007*k/20,z0+r*sin(a)) for k in range(43) for a in [k*tau/21+pi/2]],.006)
        curve('zinc',[(x0-.008,y0,top-.163),(x0-.008,y0-.021,top-.294),(x0+.008,y0-.019,top-.294),(x0+.01,y0,top-.164)],.003)
    for j in range(4):
        # cable bundles rising and sagging independently
        m='tar' if j!=0 else 'bottle'
        xa,xb=-w/2+.046,w/2-.048
        ya=-.405-.008*j
        yb=front+.24+.009*j
        z=top-.221-.01*j
        points=[(xa,-.157,z-.061),(xa,ya,z),(-.23,ya,z),(.185,yb,z),(xb,yb,z),(xb,-.14,z-.13)]
        for k,(a,b) in enumerate(zip(points,points[1:])):
            chain_cable(m,a,b, (.01,.018,.12,.039,.023)[k]*U(.63,1.56),.008 if j==1 else .005)
    flush('rainheads and communication')

def meter(i,w):
    if i==0: return
    x=w/2-.109 if i==2 else -w/2+.189
    z=1.801 if i==2 else 1.433
    y=-.185
    with pivot((x,y,z),(0,.027 if i==2 else -.076,0)):
        # unpainted backboard, worn steel weather hood
        box('plank3', (0,-.018,0),(.178,.039,.392),.006)
        box('bottle',(0,-.069,.025),(.157,.086,.223),.01)
        box('tar',(0,-.101,.047),(.152,.05,.145),.009)
        box('cast',(0,-.126,.048),(.141,.014,.127),.005)
        dial()
        clip_detail()
        for j in (-1,1):
            bolt((j*.062,-.133,.102),.005,'brass')
            bolt((j*.071,-.037,.173),.007)
            bolt((j*.071,-.037,-.167),.008)
        box('tar',(0,-.09,-.06),(.155,.064,.062),.006)
        for j in (-1,1):
            bolt((j*.057,-.122,-.055),.006,'brass')
        for k in range(4):
            box('cast',(-.017,-.123,-.077+.011*k),(.058,.006,.005),.001)
            a=(k-1.5)*.031
            curve('tar' if k!=2 else 'rust',[(a,-.078,-.084),(a,-.085,-.114),(a+U(-.011,.01),-.071,-.142),
                  (a*.53,-.043,-.17),(a*.44,-.011,-.178)],.006)
            turn('paper',(a,-.078,-.106),[(.008,0),(.009,.016)],10)
        curve('zinc',[(.056,-.124,-.056),(.066,-.129,-.115),(.042,-.127,-.082),(.056,-.124,-.056)],.002)
        disk((.064,-.132,-.112),.012,.005,'rust',10)
        for j in (-1,1):
            curve('tar',[(j*.04,-.06,.132),(j*.055,-.058,.228),(j*.048,-.055,.278),(.02+j*.011,-.052,.36),(.017+j*.012,-.045,.413),(.015+j*.012,-.046,.469),
                         (.013+j*.012,-.042,.515),(.017+j*.012+(.027 if j>0 else 0),-.041,.606),(.017+j*.012,-.044,.68),
                         (.017+j*.012,-.045,.765),(.012+j*.011,-.024,.893),(.015+j*.011,.086,.989)],.009)
        for dz in (.396,.695):
            box('zinc',(.017,-.026,dz),(.082,.066,.022))
            bolt((-.01,-.059,dz),.007,'cast')
        for j in (-1,1):
            box('bottle',(j*.088,-.10,.151),(.007,.181,.099),.002, (.145,0,0))
        box('tin',(0,-.103,.207),(.189,.213,.01),.002,(.145,0,0))
        box('rust',(0,-.208,.178),(.19,.009,.026))
        # plain old porcelain cutout beneath the main meter
        box('plank1',(0,-.018,-.334),(.116,.041,.167),.006)
        box('enamel',(0,-.055,-.329),(.082,.048,.115),.009)
        box('tar',(0,-.082,-.326),(.053,.026,.088),.006)
        box('cast',(.002,-.115,-.313),(.032,.064,.024),.003,(-.43,0,0))
        for j in (-1,1):
            bolt((0,-.04,-.333+j*.069),.006,'brass')
            curve('tar',[(.022*j,-.051,-.252),(.023*j,-.04,-.199),(.021*j,-.018,-.169)],.005)
    flush('kilowatt hour meter')

def railgrilles(i,w):
    # Hand welded squares set into the transom, bent into scallops by old knocks
    if i==0: return
    span=w-.53
    z=HEADS[i]+.21
    for j in range(25):
        x=(j/24-.5)*span
        dent=.049 if j in (19,20) else U(-.005,.006)
        curve('cast',[(x,-.092,z-.141),(x-dent*.62,-.092-dent,z-.04),(x-dent,-.093-.58*dent,z+.052),(x,-.092,z+.144)],.005)
    for dz in (.083,-.068):
        curve('cast',[(span*(j/20-.5),-.093,z+dz+U(-.004,.004)-.015*math.exp(-.5*(j-16)**2)) for j in range(21)],.006)
    flush('forged transom grilles')

def tear(m,p,w,h,amplitude=.12,lip=0):
    # Four independent torn edges. Large tears include an intact cut edge.
    x,y,z=p
    v=[]
    n=max(3,min(51,int((w+h)*130)))
    for side,(u,b,a,c) in enumerate(((-.5,-.5,1,0),(.5,-.5,0,1),(.5,.5,-1,0),(-.5,.5,0,-1))):
        d=U(-.4,.4)
        amount=amplitude*(.094 if side==2 and m=='paper' else .65)
        for k in range(n):
            t=k/n
            d=.82*d+.18*U(-1,1)
            offset=(d+U(-.214,.214))*amount*min(1,sin(t*pi)*3)
            xx=u+a*t+c*offset
            zz=b+c*t-a*offset
            lift=lip*max(0,-.87*xx-zz)**6
            v.append((x+w*xx,y-lift,z+h*zz))
    mesh(m,v,[tuple(range(len(v)))])

def streaks(x,y,z,length,w,m,count=9):
    for j in range(count):
        cx=x+U(-w,w)
        start=z+U(-.01,.01)
        fall=length*U(.27,1.15)
        vs=[]
        for k in range(12):
            t=k/11
            u=cx+.003*sin(t*6+j)+.002*t
            width=.043*w*(1-.93*t)*U(.35,1.75)
            vs.extend([(u+s*width,y-.000018*j,start-t*fall) for s in (-1,1)])
        mesh(m,vs,[tuple(range(0,24,2))+tuple(range(23,0,-2))])

def plaster_crack(x,y,z,dx,dz,depth=0):
    # ragged split in the render with short branches
    points=[]
    for j in range(17):
        t=j/16
        x+=dx/16+U(-.007,.009)
        z+=dz/16+U(-.005,.002)
        w=U(.92,1.7)*(.0015 if depth==0 else .00075)*(1-.92*t)
        points.extend([(x-w,y,z),(x+w,y,z)])
        if j in (3,9,13) and not depth: plaster_crack(x,y-.00007,z,-dx*U(.13,.56),dz*.38,1)
    mesh('soot',points,[(k,k+1,k+3,k+2) for k in range(0,32,2)])

def paste(i,x,z,side):
    with pivot((x,-.1853,z),(0,U(-.064,.063),0)):
        tear('cement',ZERO,.156,.255,.23)
        tear('glue',(.0,-.0005,.008),.147,.235,.17)
        tear('paper',(-.002,-.0012,.075),.129,.09,.21,.003)
        tear('dye',(-.013,-.0017,.087),.109,.061,.08,.003)
        # Old torn stripe at the top is the only place where the red print survives.
        for k in range(7):
            tear('paper',(-.044+.014*k,-.0024,.051+U(.002,.012)),U(.012,.029),U(.014,.039),.46,.003)
        for k in range(48):
            xx=U(-.065,.067)
            zz=U(-.126,.085)
            size=U(.004,.033)
            tear(pick(['paper','glue','stone','glue','cement']), (xx,-.0026-.00003*k,zz),size*U(.19,.76),size,.46,.004)
        streaks(.02,-.0011,-.107,.141,.046,'glue')
        # delaminating lower corner
        if i==2 and side:
            bolt((-.046,-.003,.106),.005,'rust',.002)
            streaks(-.046,-.0036,.108,.055,.007,'rust',3)
            return
        v=[]
        for k in range(21):
            a=k/20
            for e in (0,1):
                b=e*U(.723,1.)
                v.append((.009+.061*a-.014*b,-.005-.012*a*a*b,-.011-.044*a-.038*b+.012*a*b))
        mesh('paper',v,[(k,k+1,k+3,k+2) for k in range(0,40,2)],smooth=True)

def masonry(i,w):
    rng.seed(SEED+SEEDS['wall']+i)
    for j in range(CHIP_FIELDS[i]):
        x,z=((-w/2+.134,1.39), (w/2-.126,.71), (-.13,BALCONIES[i]+.427),(.04,6.53))[j]
        y=-.1854 if j<2 else -.08
        with pivot((x,y,z)):
            width=.151 if j<2 else .325
            tear('cement',ZERO,width*1.06,.294,.25)
            tear('cement',(-.008,-.00045,-.005),width*1.046,.282,.375)
            for k in range(4):
                count=1+int(k in (1,2))
                for r in range(count):
                    dx=(r-.5*(count-1))*width*.51+.012*sin(k*5)
                    dz=.067*(k-1.5)
                    tear(pick(['brick','brick','clay']),(dx,-.001-U(0,.0004),dz),width*.477,.057,.18)
                    for l in range(6):
                        tear(pick(['cement','brick','stone']),(dx+U(-.029,.029),-.0017-l*.00003,dz+U(-.025,.025)),
                            U(.003,.018),U(.001,.009),.395)
            for k in range(48):
                a=U(0,tau)
                tear(pick(['lime'+str(i),'stone','cement']),(cos(a)*width*U(.391,.56),-.0021-.00003*k,sin(a)*.131),U(.006,.035),U(.009,.045),.43)
            if j<2: plaster_crack(.018,-.00035,.179,.012,.141)
    for j in range(2):
        paste(i,(w/2-.116)*(1 if j else -1),1.028 if j else 1.762,j)
    if i==2:
        with pivot((w/2-.115,-.1858,1.405)):
            streaks(.022,-.0001,.02,.218,.062,'soot')
            plaster_crack(.012,-.0004,.038,.048,-.19)
            for j in range(8):
                tear('lime2',(U(-.065,.081),-.00067-.00003*j,-U(.012,.15)),U(.002,.009),U(.003,.025),.36)
    for j in range(LEAKS[i]):
        x=(.29,-.99,1.24)[i] if j==0 else -.433
        top=BALCONIES[i]
        for k in range(27):
            dx=U(-.152,.142)
            run=.169*U(.42,1.05)-abs(dx)*.35
            # Thin rivulets and old efflorescence behind the drip mould.
            v=[]
            for n in range(9):
                a=n/8
                xx=x+dx+.004*sin(n*2+k)+.006*a
                zz=top-a*run
                width=U(.005,.023)*(1-a*.92)
                for sign in (-1,1):
                    v.append((xx+width*sign,FRONTS[i]-.0012-.00004*k,zz))
            mesh(pick(['soot','soot','cement','stone']),v,[(n,n+1,n+3,n+2) for n in range(0,16,2)])
    flush('plaster scars')

def fittings(i,w):
    wiring(i,w)
    meter(i,w)
    railgrilles(i,w)
    masonry(i,w)

# Closing time. The basket cloth is folded back, revealing late fruit and stems.

def crate(idx,w,d,h):
    for j in range(5):
        box('bar' if j==2 else 'plank6',(0,d*(j/5-.4),.011),(w,d*.18,.022))
    for a in (-1,1):
        for b in (-1,1):
            box('plank'+str(pick([4,6,6,8,2])),(a*(w/2-.022),b*(d/2-.022),h*.49),(.043,.043,h*.98),.003)
    slats=4 if idx not in (1,3) else 3
    for side in range(4):
        length,depth=(w,d) if side%2==0 else (d+.025,w)
        with pivot(ZERO,(0,0,side*pi/2)):
            for j in range(slats):
                y=-depth*.5-.008
                z=(j+.51)*h/slats
                mat=pick(['bar','plank6','cane','plank4'] if idx!=1 else ['plank5','bottle','bar'])
                thick=h/slats*U(.77,.858)
                if j==slats-1 and side%2:
                    # gap for fingers
                    for s in (-1,1):
                        box(mat,(s*(length+.123)*.25,y,z),((length-.123)/2,.018,thick),.003)
                    box(mat,(0,y,z+thick/2-.011),(.128,.017,.022))
                elif idx in (1,2,4) and j==slats-2 and side==0:
                    # a splintered side, hanging by the left nail
                    box(mat,(-.19*length,y-.013,z-.009),(.624*length,.015,thick),.002,(0,.123,.011))
                    box(mat,(.39*length,y,z),(.217*length,.016,thick),.002,(0,-.056,.021))
                    for _ in range(8):
                        box('split',(.136*length,y-.016,z+U(-thick*.51,thick*.44)-.034),(U(.014,.059),.008,.004),0,(0,.121,U(-.12,.14)))
                else:
                    box(mat,(0,y,z),(length,.016,thick),.002,(0,U(-.018,.017),0))
                if side in (0,1):
                    for a in (-1,1):
                        bolt(((length/2-.026)*a,y-.007,z+U(-.009,.009)),.005,'cast',.003)
            if side==0 and idx in (0,4):
                with pivot((-.084,-depth/2-.017,.057),(0,.073,0)):
                    tear('paper',ZERO,.091,.034,.08,.004)
    if idx==4:
        # fraying packing cord
        for dx in (0,.007):
            curve('cord',[(.115+dx,-d/2-.021,.006),(.113+dx,-d/2-.021,h-.012),(.128+dx,0,h),
                          (.16+dx,d/2+.021,h-.009),(.165+dx,d/2+.021,.008)],.003,True)
        curve('split',[(.12,-d/2-.021,.193),(.132,-d/2-.085,.149),(.121,-d/2-.087,.079)],.003)

def woven(r,h,hero):
    # Split reed weft, alternately in front of and behind the bent stakes.
    n=40 if hero else 26
    rows=int(h/.016) if hero else 13
    def point(t,a,offset=0):
        rad=r*(.739+.264*t+.086*sin(t*pi)+.024*sin(3*a+.75)+.012*sin(8*a+t))+offset
        return (rad*cos(a),rad*sin(a)*.921,h*t*(1+.014*sin(a-.77)+.013*sin(3*a+.6)))
    for j in range(n):
        a=tau*j/n
        curve(pick(['bar','split','cane']),[point(k/9,a,.0) for k in range(10)],.006)
    pitch=.44/rows
    for j in range(rows):
        vs,fs=[],[]
        for k in range(n*2):
            a=tau*k/(n*2)
            off=(-1)**j*.007*cos(n/2*a)
            t=(j+.5)/rows+.006*sin(5*a+j*.31)
            for s in (-1,1):
                vs.append(point(t+s*pitch,a,off))
            q=2*k
            fs.append((q,(q+2)%(4*n),(q+3)%(4*n),q+1))
        mesh(pick(['bar','cane','cane','split','plank4','cane']),vs,fs,smooth=True)
    for t,rr,m in [(0,.008,'bar'),(.044,.007,'cane'),(.948,.006,'bar'),(.99,.012,'cane')]:
        curve(m,[point(t,k*tau/(2*n)) for k in range(n*2)],rr,True)
    for k in range(n):
        a=tau*k/n
        if k%3==0 or k%7==0:
            for delta in (0,.023):
                curve('split',[point(t,a+delta+d,off) for t,d,off in
                    [(.905,0,.006),(.946,.014,.014),(1.013,.027,.014),(1.034,.03,0),(.993,.04,-.014),(.93,.04,-.013)]],.003)
    for s in (-1,1):
        for off in (-.005,.004):
            a=0 if s==1 else pi
            curve('cord',[point(.872,a+t*.234,off) for t in (-1,1)]+[
                (s*(r+.023+off),r*.19,.987*h),(s*(r+.035+off),r*.123,1.117*h),
                (s*(r+.033+off),-.067*r,1.135*h),(s*(r+.022+off),-.185*r,1.059*h),
                point(.926,a-.214,off)],.007,True)

def linen_cover(idx,r,h):
    # Loose folded sacking draped over one side of a mouth
    vs,fs,ms=[],[],[]
    n,m=34,17
    for k in range(n+1):
        a=k*pi/n-.176
        crease=sin(a*11+.31)+.37*sin(a*19+.15)
        for j in range(m+1):
            t=j/m
            f=min(1,t*1.36)
            hang=max(0,t*1.36-1)
            rad=r*(1+.042*sin(a*5))+.007*crease
            x=(cos(a)*(rad+.014))*f + cos(a)*r*(1-f)*.93
            y=(sin(a)*(rad+.017)*.925)*f+(.064+.024*sin(a*7))*(1-f)
            z=h+.021+.014*sin(3*a+t)+.012*sin(5*t+1.7*a)+.01*crease-.54*hang*(1+.24*sin(6*a+.37))
            vs.append((x,y,z))
            if j and k:
                b=len(vs)-1
                fs.append((b-m-2,b-1,b,b-m-1))
                ms.append('duck1' if j in (1,3,16) else ('duck3' if idx==2 else 'duck2'))
    mesh(ms,vs,fs,smooth=True)

def citrus(r):
    # A depressed blossom end and faint asymmetrical segment seams
    phase=r*719.
    n=22
    v,f=[],[]
    for j in range(13):
        theta=pi*(j/12-.5)
        for k in range(n):
            a=k*tau/n
            s=.011*cos(9*a+phase)+.022*sin(3*a+phase)
            radius=r*max(.01,cos(theta))**.923*(1+s)
            z=.91*r*sin(theta)*(1+.015*sin(6*a+phase))-.0047*sin(theta)**15
            v.append((radius*cos(a),radius*sin(a),z))
            if j:
                q=j*n+k
                b=j*n+(k+1)%n
                f.append((q-n,b-n,b,q))
    mesh('rind',v,f,smooth=True)
    curve('leaf',[(0,0,r*.782),(.001,0,r*.909),(.006,-.002,r+.003*sin(phase))],.002)
    for k in range(5):
        a=k*tau/5+phase
        mesh('leaf',[(0,0,r*.83),(.007*cos(a-.54),.007*sin(a-.54),r*.883),
             (.012*cos(a),.012*sin(a),r*.879),(.007*cos(a+.54),.007*sin(a+.54),r*.883)],[(0,1,2,3)])
    for a in (phase,phase+2.74):
        water_drop((.865*r*cos(a),.865*r*sin(a),.48*r),.0024,.86)

def groceries(r,h,idx):
    turn('shade',ZERO,[(r*.932,h-.106),(.0001,h-.106)],28)
    if idx==2:
        for j in range(10):
            a=pi+(j%6+.5)*pi/6
            rad=r*(.738 if j<6 else .356)
            with pivot((cos(a)*rad,sin(a)*rad*.88,h-U(.018,.062)),(U(-.24,.16),U(-.2,.28),a)):
                citrus(U(.041,.051))
    for j in range(15 if idx==3 else 6):
        a=U(.92*pi,2*pi)
        radius=U(.31,.89)*r
        with pivot((cos(a)*radius,.84*sin(a)*radius,h-.106),(0,U(.18,.65),a+U(-.55,.55))):
            # loose vegetable leaves, thick ribs and crinkled margins
            l=U(.193,.308) if idx==3 else U(.118,.215)
            wid=U(.024,.058)
            v,f=[],[]
            for k in range(11):
                t=k/10
                x=.501*l*t**2.8
                z=l*(t-.45*t**4)
                for j in range(5):
                    u=(j-2)*.5
                    v.append((x+wid*abs(u)*.28*sin(t*pi)+.004*cos(k*4)*u*u,wid*u*sin(t**1.6*pi)**.6,z+.004*sin(t*29+u)*u*u))
                    p=len(v)-1
                    if k and j: f.append((p-6,p-1,p,p-5))
            mesh(pick(['shoot','leaf','bay','shoot']),v,f,smooth=True)
            curve('split',[v[k*5+2] for k in range(8)],.002)

def broom(idx,p,length,rot):
    with pivot(p,rot):
        # thick bamboo shaft, knots, lacquer, hook hole, snapped cane
        curve('bamboo',[(0,0,.161),(.009,0,length*.5),(0,0,length)],.017)
        for j in range(1,int(length/.235)+1):
            a=.235*j
            turn('bar',(.009*sin(a*pi/length),0,a),[(.016,-.013),(.02,-.01),(.021,-.004),(.017,.002)],12)
        if idx==0:
            for j in range(8):
                a=j*tau/8
                curve('split',[(.011*cos(a),.011*sin(a),length-.02),(.021*cos(a),.021*sin(a),length+U(.014,.07))],.003)
        else:
            turn('plank7',ZERO,[(.016,length-.176),(.018,length-.172),(.019,length-.009),(.016,length+.002),(.0001,length+.002)])
            ring('cord',(0,-.008,length+.029),.022,.051,.004,.774)
            # The upper ferrule splintered off. Strand ends poke through the wrap.
            for k in range(11):
                a=k*2.399
                r=.014+.002*sin(k)
                curve('split' if k%4==1 else 'cane',[(r*cos(a),r*sin(a),length-.019),
                    (r*cos(a),r*sin(a),length),((r+.004)*cos(a),(r+.004)*sin(a),length+.019+.011*sin(7*a))],.002)
            curve('cord',[(.019*cos(a),.019*sin(a),length-.021+.00082*a) for a in (j*.43 for j in range(52))],.0025)
            for dz in (0,.009,.019,.034):
                turn('cord',ZERO,[(.018,length-.181+dz),(.021,length-.177+dz),(.018,length-.174+dz)],14)
        # Splayed split whisk. Cut lengths against actual ground so the
        # sagging fan carries the handle weight across several uneven tips.
        xrow=T.to_3x3()[2]
        def path(sx,sy,t):
            return (sx*(.018+.146*(1-t)**2.12),sy*(.019+.038*(1-t)**2))
        for j in range(285 if idx else 71):
            a=U(-pi,pi)
            sx=sin(a)*U(.51,1) if j%2 else U(-1,1)
            sy=cos(a)*sqrt(max(0,1-sx*sx))
            x,y=path(sx,sy,0)
            foot=(.0027-p[2]-x*xrow[0]-y*xrow[1])/xrow[2]
            foot+=U(.0,.009)+.008*(sx**4)+(.015 if j%9==2 else 0)
            pts=[]
            for k in range(8):
                t=k/7
                xx,yy=path(sx,sy,t)
                pts.append((xx+U(-.002,.002),yy+U(-.003,.003),foot+(.416-foot)*t))
            curve(pick(['cane','bar','split','cord','straw']),pts,pick([.0015,.002,.003,.003]))
        for k in range(4):
            for dz in (0,.008,.016):
                t=.368+k*.161
                wide,deep=path(1,1,t)
                curve('dye' if k%2 else 'cord',[((wide+.005)*cos(a),(deep+.004)*sin(a),.408*t+dz+.004*cos(2*a))
                    for a in [j*tau/28 for j in range(28)]],.005,True)
        if idx:
            for x in (-.064,-.022,.017,.045):
                curve('cord',[(x,-.041,.155),(x*.72,-.036,.206),(x*.56,-.031,.237)],.004)
            # windings around the split shaft
            curve('split',[(.021*cos(a)+.009,.021*sin(a),.511+a*.00086) for a in [k*.41 for k in range(116)]],.002)
            curve('cord',[(.014,-.021,.534),(.043,-.033,.486),(.029,-.068,.441),(.035,-.076,.436)],.002)

def market(i):
    rng.seed(SEED+SEEDS['market']+i)
    for idx,(bay,x,y,z,w,d,h,yaw) in enumerate(CRATES):
        if i==bay:
            with pivot((x,y,z),(0,0,yaw)):
                crate(idx,w,d,h)
    flush('pine produce crates')
    for idx,(bay,x,y,r,h,yaw,hero) in enumerate(BASKETS):
        if i!=bay: continue
        with pivot((x,y,.0063),(0,0,yaw)):
            woven(r,h,hero)
            linen_cover(idx,r,h)
            if hero: groceries(r,h,idx)
        flush('reed basket%d'%idx)
    if i==1: broom(0,(-.739,-1.023,.017),.551,(.344,.161,-.171))
    if i==2: broom(1,(.787,-.849,.023),1.636,(-.264,.256,.064))
    flush('bamboo sweeps')
    if i==2: extra_market()

# Upstairs. A shallow ledge, hand forged diamonds, pinned hinges and a
# jalousie for ventilation where the open transom is no longer weatherproof.
def casement(i,level,side,x,z,width):
    metal='bottle' if i==2 else 'cast'
    for j in (-1,1):
        for k in (-1,1):
            mat='amber' if i==2 and side==1 and level==0 else 'glass'
            if mat=='glass' and (j+k+level)%3==0: mat='tin'
            box(mat,(x+j*width*.23,-.171,z+1.43+k*.383),(width*.45-.026,.034,.707))
        box(metal,(x+j*width*.469,-.183,z+1.428),(.042,.067,1.61))
        box('bar',(x+j*.021,-.19,z+1.428),(.039,.064,1.58))
        for off in (-.01,.422,.738):
            box('bar',(x,-.185,z+1.426+off*j),(.909*width,.059,.042))
        box('cast',(x+j*width*.452,-.216,z+.851),(.052,.038,.103))
        bolt((x+j*width*.454,-.237,z+.883))
    if (i,level,side) in LOUVRES:
        with pivot((x-.458*width,-.222,z+1.41),(0,0,-(.87,.24,.49)[i])):
            for s in (0,1):
                box(metal,(.438*width*s,0,0),(.046,.048,1.513))
            for j in range(19):
                box('plank8' if j%7 else 'plank3',(.223*width,0,.078*(j-9)),(.43*width,.021,.091),.002,(-.51+U(-.08,.09),0,0))
    for side in (-1,1):
        curve('brass',[(x+.058*side,-.216,z+1.22),(x+.054*side,-.258,z+1.209),
               (x+.054*side,-.257,z+1.147),(x+.058*side,-.216,z+1.139)],.008)

def balcony(i,w):
    top=BALCONIES[i]
    front=FRONTS[i]
    pitch=(w-.202)/RAIL_COUNT
    for j in range(RAIL_COUNT+1):
        x=pitch*(j-RAIL_COUNT/2)
        for dz in (.055,.913):
            box('cast',(x,front+.064,top+dz),(.054,.054,.048))
        if (i,j) in MISSING:
            curve('rust',[(x,front+.061,top+.43),(x+.036,front+.043,top+.502),(x+.044,front+.039,top+.511)],.008)
            continue
        if j==RAIL_COUNT: continue
        x+=pitch/2
        y=front+.065
        if i==2:
            curve('bottle',[(x+.072*cos(a),y,top+.443+.084*sin(a)) for a in (k*tau/24 for k in range(24))],.008,True)
            box('cast',(x,y,top+.83),(.011,.013,.163))
            for dz in (.097,.754):
                box('cast',(x,y-.007,top+dz),(.036,.065,.035))
                bolt((x,y-.039,top+dz),.007,'zinc')
        elif i==1:
            box('plank6',(x,y,top+.406),(.053,.062,.66))
            box('bar',(x,y,top+.423),(.093,.092,.146))
        else:
            curve('rust',[(x+.069*cos(a),y,top+.837+.057*sin(a)) for a in (k*tau/12 for k in range(12))],.01,True)
    for sign in (-1,1):
        x=sign*pitch*7
        for dz in (.095,.76,.942):
            box('bottle',(x,front/2,top+dz),(.049,-front-.073,.046))
        for j in range(1,5):
            box('cast',(x,front*(1-j/5),top+.464),(.027,.031,.931))
        for j in range(2):
            xx=sign*(w/2-.24-j*.657)
            box('cement',(xx,front*.47,top-.244),(.128,-front*.84,.142),.007)
            curve('cast',[(xx,-.092,top-.479),(xx,front+.089,top-.185),(xx,-.104,top-.185)],.025)
    # One old pegged slat as a repair. Rotted wire turns at the splice.
    if i==2:
        x=pitch*3.43
        with pivot((x,front+.033,top+.457),(0,.193,0)):
            box('plank6',ZERO,(.042,.019,.798))
            for sign in (-1,1):
                for j in range(4):
                    z=sign*.336+j*.009
                    curve('rust' if j%3 else 'zinc',[(-.033,-.012,z),(.026,-.013,z+.006),(.031,.067,z+.014),(-.035,.068,z-.006)],.004,True)
    flush('handrails')

def planter(r,h,m):
    turn(m,ZERO,[(r*.47,-.003),(r*.63,-.002),(r*.69,.012),(.692*r,.035),(.75*r,.043),
        (.936*r,h*.68),(.929*r,h*.77),(r,h*.794),(r,h-.013),(.99*r,h-.003),(.953*r,h),
        (.863*r,h-.001),(.866*r,h-.028)],32)
    turn('soot',ZERO,[(r*.88,h-.032),(.00001,h-.032)],24)
    for dz in (.751,.85):
        turn('stone' if m=='bottle' else 'plank7',ZERO,[(r*.946,h*dz-.012),(r*1.006,h*dz-.005),
            (r*1.006,h*dz+.004),(r*.946,h*dz+.009)],28)
    for j in range(6):
        a=j*tau/6
        curve('cord',[(r*.59*cos(a),r*.59*sin(a),h-.04),(r*.57*cos(a),r*.565*sin(a),h+.036)],.003)

def foliage(idx,x,y,h):
    # Baked wind modes sampled on the branches and their leaves. All sprays
    # share the wind envelope with the canvas, with a phase delay out to tip.
    rng.seed(SEED+SEEDS['vines']+idx)
    count=VINES[idx]
    offsets=[]
    phase=idx*1.853
    def sprig(m,v,f,weights):
        mesh(m,v,f,smooth=True)
        for (a,p,q) in weights:
            offsets.append([(.073*a,.03*a,.021*a),
                (.032*a*sin(p),.017*a*cos(p),.014*a*cos(p)),
                (-.032*a*cos(p),.017*a*sin(p),.014*a*sin(p)),
                (.023*q*sin(p*2),.011*q*cos(p*2),.025*q*cos(p*2)),
                (.019*q*cos(p*2),-.009*q*sin(p*2),.023*q*sin(p*2))])
    for j in range(count):
        trailing=(j%3!=0)
        sign=1 if j%2 else -1
        u=sign*U(.095,.397)
        if idx==2 and sign>0: u*=.85
        length=U(.467,.94)
        if idx==2 and j==7: length=.957
        reach=U(.49,.687)
        peak=U(.125,.316)
        offs=U(-.036,.036)
        root=Vector((x+U(-.055,.055),y+U(-.054,.054),h-.057))
        angle=U(-1.1,1.1)
        def pos(t):
            if trailing:
                f=1-(1-min(1,t*1.6))**1.94
                return root+Vector((t*u+.054*sin(t*6)*t,-reach*f+offs*t*sin(9*t),peak*sin(pi*t*1.26)-length*t**2*.72+.024*t*sin(t*22+j)))
            return root+Vector((t*u,-t*reach*.53+.056*sin(t*5),t*length*.62-.16*t**3))
        def weight(t,flex=0):
            return (t**1.8*(.85+.15*length),phase+.46*j+t*1.82+angle,flex*t)
        points=[pos(k/18) for k in range(19)]
        v,f,weights=[],[],[]
        for k,o in enumerate(points):
            t=k/18
            tangent=(pos(t+.001)-pos(t-.001)).normalized()
            normal=tangent.cross(Vector(X)).normalized()
            side=tangent.cross(normal).normalized()
            for l in range(4):
                a=l*tau/4
                v.append(o+(.0047-.003*t)*(normal*cos(a)+side*sin(a)))
                weights.append(weight(t))
                if k:
                    q=4*k+l
                    q2=4*k+(l+1)%4
                    f.append((q-4,q2-4,q2,q))
        sprig('shoot' if j%4 else 'leaf',v,f,weights)
        if idx==2 and j in (4,8):
            # Snapped runners, bark fibres trailing from the end
            for r in range(3):
                v,f,wts=[],[],[]
                for k in range(9):
                    t=k/8
                    stage=.693+.20*t
                    p=pos(.693)+Vector(((-1 if j==4 else 1)*.086*t+.009*sin(4*t),
                        -.068*t,-.224*t**1.68+.016*sin(7*t)))+Vector((.005*r,-.003*r,.021*r))*t**4
                    for s in (-1,1):
                        v.append(p+Vector((s*(.003-.0024*t),0,0)))
                        wts.append(weight(stage,t*.19))
                    if k: f.append((2*k-2,2*k-1,2*k+1,2*k))
                sprig('drytip' if r==0 else 'straw',v,f,wts)
        for l in range(2,10):
            t=l/9
            start=pos(t)
            size=U(.084,.189)*(.67+.36*sin(pi*t))
            az=angle+(-1)**l*1.155+U(-.44,.44)
            tilt=U(-1.18,.176) if trailing else U(-.87,.71)
            direction=Vector((sin(az)*cos(tilt),-cos(az)*cos(tilt),sin(tilt)))
            side=Vector((cos(az),sin(az),U(-1,1))).normalized()
            normal=direction.cross(side).normalized()
            side=normal.cross(direction).normalized()
            v,f,weights=[],[],[]
            wide=U(.222,.43)*size
            bend=U(.041,.36)
            close=idx>=2 and trailing
            seg=9 if close else 6
            across=(-1,-.49,0,.49,1) if close else (-1,0,1)
            blade=pick(['leaf','leaf','shoot','bay','shoot','leaf','limeleaf'])
            if l>6 and (l+j*3)%14==0: blade='drytip'
            oldleaf=(idx,j,l) in {(2,2,8),(2,5,7),(2,11,9),(3,2,9),(3,7,7),(4,5,8)}
            if oldleaf:
                blade='saffron'
                bend+=.22
            for k in range(seg+1):
                d=k/seg
                for m in across:
                    # heart at the base, creased ribs, weathered point
                    s=max(0,sin(d**.676*pi))**.817
                    waviness=.057*sin(k*2.5+m+j)*m*m
                    off=size*((.093+.061*cos(4*d))*s*abs(m)+.085*sin(d*pi)+waviness*s)
                    sp=max(.0006,wide*(s+waviness*s))
                    if oldleaf:
                        off+=size*(.17*m*m*s+.044*sin(d*13+m)*s+.137*d**4)
                        sp*=.74
                    v.append(start+d*size*direction+side*(sp*m)+normal*off-Vector((0,0,bend*d*d*size)))
                    weights.append(weight(t,d*(1+.18*m)))
                    if k and m!=across[0]:
                        q=len(v)-1
                        f.append((q-len(across)-1,q-len(across),q,q-1))
            sprig(blade,v,f,weights)
            if not close: continue
            # Twinned buds at a few nodes, along with young, nearly transparent
            # expanding leaves that are still folded sharply along the midrib.
            if l>=7 and (j+l)%3==1 and idx in (2,3):
                bud,fl,wt=[],[],[]
                for k in range(9):
                    d=k/8
                    arm=Vector(((-1)**j*.049*d,-.034*d,.039*d-.064*d*d))
                    for i in (-1,0,1):
                        bud.append(start+arm+Vector((.011*i,-.008*abs(i),.009*i))*sin(d*pi))
                        wt.append(weight(t,.36*d))
                        if k and i!=-1:
                            q=len(bud)-1
                            fl.append((q-4,q-1,q,q-3))
                sprig('limeleaf' if l==8 else 'shoot',bud,fl,wt)
            # Midvein and two pairs of side veins, following the same leaf modes
            vein,quads,wts=[],[],[]
            for k in range(1,seg):
                q=5*k+2
                for s in (-1,1):
                    vein.append(v[q]+.00079*normal+side*s*.0021*(1-k/seg))
                    wts.append(weights[q])
                if k>1:
                    a=len(vein)-1
                    quads.append((a-3,a-2,a,a-1))
            for k in (2,4):
                for s in (-1,1):
                    a=5*k+2
                    b=a+5+s
                    q=len(vein)
                    vein.extend([v[a]+normal*.00083+direction*.0012,v[a]+normal*.00083-direction*.0012,v[b]+normal*.0009])
                    wts.extend((weights[a],weights[a],weights[b]))
                    quads.append((q,q+1,q+2))
            sprig('vein',vein,quads,wts)
            if l>5 and j%2:
                sprig('vein',[vtx-.00176*normal for vtx in vein],quads,wts)
            if (j+l)%4==0:
                center=v[-3]-Vector((0,0,.003))
                dew=[]
                for radius,dz in ((.0001,-.0048),(.0039,-.0023),(.00335,.0021),(.0001,.0062)):
                    for n in range(6):
                        dew.append(center+Vector((radius*cos(tau*n/6),radius*sin(tau*n/6),dz)))
                df=[(k+m,k+(m+1)%6,k+6+(m+1)%6,k+6+m) for k in (0,6,12) for m in range(6)]
                sprig('dew',dew,df,[weights[-3]]*24)
    o=flush('balcony creeper %s'%idx)[0]
    wavekeys(o,offsets,[('wind',lambda fr:puff(fr-5)),
              ('branch A',lambda fr:(.5+.54*puff(fr-5))*cos(fr*.179)),
              ('branch B',lambda fr:(.5+.54*puff(fr-5))*sin(fr*.179)),
              ('tips A',lambda fr:(.6+.4*puff(fr))*sin(fr*.356)),
              ('tips B',lambda fr:(.6+.4*puff(fr))*cos(fr*.356))])

def terrace(i,w):
    balcony(i,w)
    for k,(bay,x,y,r,h,m) in enumerate(POTS):
        if i!=bay: continue
        with pivot((x,y,BALCONIES[i])):
            planter(r,h,m)
        flush('pottery')
        foliage(k,x,y,BALCONIES[i]+h)

def patina(key,kind):
    """Layer a material-specific surface over the shared substrate.
    Object coordinates are already in metres. Deforming cloth uses rest
    space, so the smaller flecks travel with the weave.
    """
    mat=M[key]
    nt=mat.node_tree
    p=craft.principled(mat)
    link=nt.links.new
    def node(typ,x,y):
        q=nt.nodes.new('ShaderNode'+typ)
        q.location=(x,y)
        return q
    coords=node('TexCoord',-1850,-2010).outputs['Object']
    if kind=='cloth': coords=coords.node.outputs['Generated']
    def noise(scale,detail,j,rough=.64,dist=0.):
        mult=node('VectorMath',-1570,-1180-410*j)
        mult.operation='MULTIPLY'
        link(coords,mult.inputs[0])
        mult.inputs[1].default_value=scale
        n=node('TexNoise',-1360,-1180-410*j)
        link(mult.outputs[0],n.inputs['Vector'])
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=detail
        n.inputs['Distortion'].default_value=dist
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']
    def ramp(f,stops,j):
        r=node('ValToRGB',-865,-1180-310*j)
        link(f,r.inputs[0])
        e=r.color_ramp.elements
        for k,(t,value) in enumerate(stops):
            a=e[k] if k<2 else e.new(t)
            a.position=t
            a.color=(*((value,)*3 if isinstance(value,(int,float)) else shared.linear(value)),1)
        return r.outputs[0]
    def mix(f,a,b,op,j):
        n=node('MixRGB',-440+170*j,-1300-242*j)
        n.blend_type=op
        for s,x in zip(n.inputs,(f,a,b)):
            if isinstance(x,(int,float)): s.default_value=x
            elif isinstance(x,str): s.default_value=(*shared.linear(x),1)
            else: link(x,s)
        return n.outputs[0]
    orig=p.inputs['Base Color'].links[0].from_socket
    oldrough=p.inputs['Roughness'].links[0].from_socket
    normal=p.inputs['Normal'].links[0].from_socket
    def bump(f,amt,d,j):
        nonlocal normal
        b=node('Bump',400+200*j,-1400-290*j)
        link(normal,b.inputs['Normal'])
        link(f,b.inputs['Height'])
        b.inputs['Strength'].default_value=amt
        b.inputs['Distance'].default_value=abs(d)
        b.invert=d<0
        normal=b.outputs[0]
    if kind=='wood':
        horizontal=key=='bar'
        g=noise((7,47,169) if horizontal else (187,152,6.9),3,0,.53,.39)
        w=noise((10,35,51) if horizontal else (41,58,10),6,1,.71,.65)
        long=noise((2,15,10) if horizontal else (12,9,1.9),5,2,.68,.17)
        flake=mix(.23,w,g,'MIX',0)
        tint=ramp(g,[(.3,.27),(.441,.66),(.465,.55),(.528,1.19),(.576,1.43),(.631,1.15),(.74,1.59)],0)
        stain=ramp(long,[(.31,.24),(.415,.53),(.522,1.21),(.658,1.46)],1)
        mask=ramp(flake,[(.338,1),(.37,.93),(.379,.018),(.621,0),(.644,.56),(.72,.92)],2)
        dry=ramp(flake,[(.345,.63),(.392,.33),(.512,.27),(.573,.44),(.685,.67)],3)
        c=mix(.89,orig,tint,'MULTIPLY',1)
        c=mix(.84,c,stain,'MULTIPLY',2)
        c=mix(mask,c,'#AE8E6C' if key not in ('plank6','plank4') else '#503023','MIX',3)
        link(mix(.69,oldrough,dry,'MIX',4),p.inputs['Roughness'])
        # Splash line broken by timber grain on the lowest boards.
        pos=node('NewGeometry',-1560,-3070)
        axis=node('SeparateXYZ',-1350,-3100)
        link(pos.outputs['Position'],axis.inputs[0])
        tide=node('Math',-1090,-3030)
        tide.operation='MULTIPLY_ADD'
        tide.inputs[1].default_value=-.36
        link(w,tide.inputs[0])
        link(axis.outputs['Z'],tide.inputs[2])
        basedamp=ramp(tide.outputs[0],[(.118,.81),(.207,.54),(.245,.27),(.285,0)],6)
        c=mix(basedamp,c,'#293128','MIX',5)
        bump(g,.39,.0012,0)
        bump(mask,.44,-.00072,1)
    elif kind in ('plaster','iron'):
        iron=kind=='iron'
        grain=noise((98,108,98) if iron else (69,69,69),3,0,.67,.31)
        wear=noise((21,21,14) if iron else (11,11,7),6,1,.77,.46)
        run=noise((24,17,1.29),4,2,.66,.11)
        edge=mix(.24,wear,grain,'MIX',0)
        if iron:
            mask=ramp(edge,[(.321,1),(.389,.98),(.405,.48),(.421,0),(.624,.03),(.641,.78)],0)
            bloom=ramp(grain,[(.341,'#32291F'),(.463,'#67402A'),(.562,'#A46740'),(.63,'#E2B784')],1)
        else:
            mask=ramp(edge,[(.374,.96),(.421,.67),(.432,.07),(.557,0),(.597,.11),(.626,.97)],0)
            bloom=ramp(grain,[(.28,'#463E2E'),(.49,'#786954'),(.64,'#C1B6A3')],1)
        streak=ramp(run,[(.261,.26),(.404,.54),(.415,.83),(.563,1.063),(.67,1.39)],2)
        fine=ramp(grain,[(.29,.31),(.42,.61),(.51,1),(.593,1.41),(.635,1.61)],3)
        c=mix(.76,orig,streak,'MULTIPLY',1)
        c=mix(mask,c,bloom,'MIX',2)
        c=mix(.56,c,fine,'MULTIPLY',3)
        if iron:
            dry=ramp(mask,[(0,.29),(.3,.4),(.7,.62),(1,.8)],4)
            link(mix(.6,oldrough,dry,'MIX',4),p.inputs['Roughness'])
            link(ramp(mask,[(0,.33),(.56,.08),(.94,.015)],5),p.inputs['Coat Weight'])
        bump(grain,.52,.00082 if iron else .0028,0)
        bump(mask,.45,-.00098 if iron else -.0025,1)
    elif kind=='cloth':
        stain=noise((21,2,4),6,0,.61,.6)
        g=noise((690.,17,153),2,1,.65,.05)
        tint=ramp(stain,[(.272,.16),(.347,.49),(.37,.51),(.47,.739),(.62,1.46),(.72,1.72)],0)
        c=mix(.79,orig,tint,'MULTIPLY',1)
        c=mix(.54,c,ramp(g,[(.341,.39),(.54,1),(.699,1.72)],1),'MULTIPLY',2)
        streak=node('Attribute',-922,-2280)
        streak.attribute_name='WEST_soak'
        mark=mix(.77,streak.outputs['Fac'],stain,'MULTIPLY',3)
        c=mix(mark,c,'#25282A','MIX',4)
        link(mix(mark,oldrough,ramp(g,[(.28,.138),(.72,.319)],6),'MIX',5),p.inputs['Roughness'])
        bump(g,.39,.0015,0)
        p.inputs['Sheen Weight'].default_value=.21
        p.inputs['Coat Weight'].default_value=.25
        p.inputs['Sheen Roughness'].default_value=.51
    elif kind=='light':
        slub=noise((14,12,1.1),4,0,.58,.31)
        dirt=noise((35,18,18),5,1,.71,.23)
        warp=noise((2.03,3,1.84),4,2,.55,.14)
        streak=ramp(slub,[(.27,.19),(.38,.589),(.572,1.05),(.68,1.17)],0)
        fine=ramp(dirt,[(.256,.08),(.395,.54),(.473,1),(.612,1.17)],1)
        glow=ramp(warp,[(.307,.074),(.472,.379),(.55,.89),(.649,1.15)],2)
        c=mix(.61,orig,streak,'MULTIPLY',0)
        b=mix(1,streak,glow,'MULTIPLY',1)
        b=mix(.57,b,fine,'MULTIPLY',2)
        b=mix(1,b,'#FFC48D' if key=='amber' else '#EDAE76','MULTIPLY',3)
        link(b,p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value=.49 if key=='amber' else .196
        bump(dirt,.22,.00072,0)
    link(c,p.inputs['Base Color'])
    link(normal,p.inputs['Normal'])
    if kind in ('wood','iron'): link(normal,p.inputs['Coat Normal'])

def weather():
    for j in range(9): patina('plank'+str(j),'wood')
    patina('bar','wood')
    for m in ['lime2','cement','stone','brick','soot']: patina(m,'plaster')
    for m in ['bottle','cast','rust','zinc','tin','oxide']: patina(m,'iron')
    for m in ['amber','dust']: patina(m,'light')
    for j in range(5): patina('duck'+str(j),'cloth')

# A small balance hanging from the canopy stay, packed up at closing.
# Masses hang vertically from the inclined beam. The beam and pan move at
# different frequencies around two short cloth slings.

def ring(m,p,rx,rz,section,twist=0,n=20):
    with pivot(p,(0,0,twist)):
        curve(m,[(rx*cos(a),0,rz*sin(a)) for a in (k*tau/n for k in range(n))],section,True)

def origin(objects,p):
    # recenter pretransformed data for rigid motion
    center=T@Vector(p)
    for ob in objects:
        ob.data.transform(Matrix.Translation(-center))
        ob.location=center

def metalpan():
    # three hemp guys, fastened into pierced rolled ears
    a0=.292
    with pivot((0,0,-DROP),(.218,-.045,-.331)):
        turn('bell',ZERO,[(.0001,-.066),(.058,-.066),(.083,-.065),(.099,-.061),(.124,-.052),(.146,-.039),
          (.172,-.014),(.179,-.008),(.18,-.004),(.179,.003),(.177,.004),(.173,.003),(.176,-.005),(.169,-.012),
          (.146,-.035),(.124,-.049),(.098,-.058),(.083,-.061),(.061,-.062),(.0001,-.062)],64)
        turn('brass',ZERO,[(.108,-.059),(.11,-.059),(.111,-.056)],56)
        curve('brass',[(.178*cos(a),.178*sin(a),.001+.0017*sin(a*4)) for a in (k*tau/72 for k in range(72))],.004,True)
        for j in range(3):
            a=j*tau/3+a0
            with pivot((.178*cos(a),.178*sin(a),-.003),(0,.21,a)):
                ring('brass',(.002,0,.005),.012,.015,.004)
                box('bell',(-.005,0,-.008),(.011,.023,.026),.002,(0,.58,0))
        for k in range(11):
            a=U(0,tau)
            r=U(.022,.103)
            pz=-.061+.004*(r/.105)**4
            curve('brass',[(r*cos(a+j*.02),r*sin(a+j*.02),pz) for j in range(5)],.001)
    rot=Euler((.218,-.045,-.331)).to_matrix()
    for j in range(3):
        a=j*tau/3+a0
        start=rot@Vector((.18*cos(a),.18*sin(a),.012))+Vector((0,0,-DROP))
        end=Vector((0,0,-.013))
        for s in (-1,1):
            curve('cord',[start.lerp(end,k/6)+Vector((.0018*s+.003*sin(k*pi/6),.001*s,0)) for k in range(7)],.002)
        for t in (.022,.034,.054):
            curve('split',[start.lerp(end,t)+Vector((.005*cos(a),.005*sin(a),0)) for a in (k*tau/10 for k in range(10))],.002,True)
    ring('cast',(0,0,-.008),.011,.018,.004,.049)
    for j in range(3):
        turn('cord',(0,0,-.057-.008*j),[(.019,0),(.018,.004)],16)

def arm():
    with pivot(ZERO,(0,pi/2-BEAM_INCLINE,0)):
        # worn tapering bamboo, silver plugs, pin-head graduations
        turn('plank4',ZERO,[(.001,-.24),(.02,-.237),(.018,-.196),(.016,.0),(.013,.233),(.009,.547),(.001,.552)],20)
        for z,r,length,mat in [(-.241,.022,.055,'bell'),(-.172,.019,.011,'brass'),(-.133,.019,.013,'brass'),
                              (-.011,.019,.022,'zinc'),(.514,.013,.037,'bell')]:
            turn(mat,ZERO,[(.001,z),(r-.001,z),(r,z+.003),(r,z+length-.002),(r-.002,z+length),(.001,z+length)],20)
        for j in range(86):
            z=-.099+j*.007
            r=.016-.012*z
            for x in ([-.005,.0,.005] if j%10==0 else [.0]):
                disk((x,-r,z),.0027 if j%5==0 else .00127,.0017,'split' if j%5==0 else 'brass',7)
        for dz in (-.056,.036,.163,.179,.328):
            turn('cord',ZERO,[(.016-dz*.011,dz),(.018-dz*.011,dz+.005),(.016-dz*.011,dz+.009)],16)
    for j in (0,1):
        ring('brass',(0,0,.004),.025,.023,.003,pi/2-.15*j)
    ring('cast',(ARM_TIP*cos(BEAM_INCLINE),0,ARM_TIP*sin(BEAM_INCLINE)-.012),.024,.029,.005,pi/2)
    with pivot((ARM_WEIGHT*cos(BEAM_INCLINE),0,ARM_WEIGHT*sin(BEAM_INCLINE))):
        ring('cord',ZERO,.021,.028,.005,pi/2)
        for j in (-1,1):
            curve('cord',[(0,.012*j,-.017),(.004,.013*j,-.167),(0,0,-.193)],.004)
        ring('brass',(0,0,-.20),.017,.028,.005,.39)
        # Faceted cast iron poise
        turn('cast',ZERO,[(.001,-.318),(.038,-.317),(.044,-.312),(.044,-.253),(.032,-.24),(.022,-.236),
             (.02,-.219),(.009,-.217),(.0001,-.217)],8,smooth=False)
        turn('bell',ZERO,[(.045,-.305),(.046,-.302),(.046,-.291),(.045,-.289)],8,smooth=False)
    for s in (-1,1):
        curve('cord',[(s*.006,0,.29),(.002*s,.027*s,.132),(.009*s,.018*s,.018),(.004*s,0,-.007)],.005)
    for j in range(5):
        ring('split',(0,0,.269-j*.007),.011,.007,.002,pi/2 if j==2 else 0)

def steelyard():
    x,y,z=BEAM_ANCHOR
    with pivot(BEAM_ANCHOR):
        # hooked stay from lintel to the nearest outrigger
        curve('cast',[(0,.51,.172),(0,.255,.189),(0,.025,.216),(0,0,.027),(0,0,0),(0,-.012,-.017),
                      (0,-.029,-.018),(0,-.041,-.006),(0,-.042,.011)],.01)
        curve('cast',[(0,.496,.173),(0,.047,.048),(0,.0,.038)],.009)
        box('cast',(0,.48,.168),(.073,.109,.067),.004)
        bolt((0,.421,.167),.008)
        # wrap to anchor on the neighbouring metal canopy hanger
        curve('cast',[(0,.023,.21),(.191,.049,.287),(.236,.039,.375),(.241,.031,.477)],.012)
        ring('brass',(0,0,-.042),.022,.034,.005,.17)
    flush('hook for scales')
    fulcrum=(x,y,z-.337)
    with pivot(fulcrum): arm()
    beam=flush('balance beam')
    origin(beam,BEAM_ANCHOR)
    pan_anchor=(x+ARM_TIP*cos(BEAM_INCLINE),y,fulcrum[2]+ARM_TIP*sin(BEAM_INCLINE)-.048)
    with pivot(pan_anchor): metalpan()
    pan=flush('scale pan')
    origin(pan,pan_anchor)
    for frame in range(-9,136,6):
        a=-.052*puff(frame-4)+.025*sin(frame*.127)
        b=.024*sin(.123*frame+1.93)+.012*puff(frame-3)
        mat=Euler((b,a,.047*sin(frame*.099))).to_matrix()
        delta=(mat@ (Vector(pan_anchor)-Vector(BEAM_ANCHOR)))-(Vector(pan_anchor)-Vector(BEAM_ANCHOR))
        for ob in beam:
            ob.rotation_euler=mat.to_euler()
            ob.keyframe_insert('rotation_euler',frame=frame)
        for ob in pan:
            ob.location=(T@Vector(pan_anchor))+delta
            ob.rotation_euler=(.063*sin(frame*.17+1.3)+.02*puff(frame-7),.058*sin(frame*.186)-.049*puff(frame-7),.159*cos(frame*.078))
            ob.keyframe_insert('location',frame=frame)
            ob.keyframe_insert('rotation_euler',frame=frame)

def lantern_leaf(start,direction,length,width,bend,mat):
    # loose radish greens, overhanging the rim
    axis=Vector(direction).normalized()
    side=axis.cross(Vector((.42,-.19,1))).normalized()
    v,f,rib=[],[],[]
    phase=U(0,tau)
    for k in range(16):
        t=k/15
        o=Vector(start)+length*t*axis+Vector((0,0,-bend*t**2.8))
        o+=side*(.018*sin(7*t+phase)*t)
        rib.append(o)
        for j in range(7):
            s=(j-3)/3
            folded=abs(s)*(.008+.011*cos(t*14+phase))+.008*sin(33*t+s+phase)*s*s
            lobe=(.78+.21*sin(t*29+.81*s+phase))
            off=width*s*max(.012,sin(t**1.29*pi))**.61*lobe
            v.append(o+side*off+Vector((.005*sin(12*t),.003*sin(7*t),folded)))
            q=len(v)-1
            if j and k: f.append((q-8,q-1,q,q-7))
    mesh(mat,v,f,smooth=True)
    curve('straw',rib[:12],.002)
    for k in (5,7,10):
        for j in (-1,1):
            curve('straw',[rib[k],v[(k+1)*7+3+j],v[(k+2)*7+3+j*2]],.001)

def radish(x,y,z,angle,pitch,length):
    with pivot((x,y,z),(.063,pitch,angle)):
        with pivot(ZERO,(0,pi/2,0)):
            # Neck to root tip
            r=.048
            prof=[(.001,-.009),(.032,-.006),(.042,.003),(.047,.019),(.047,.061),(.044,length*.5),
                  (.036,.76*length),(.022,.89*length),(.012,.95*length),(.004,length),(.0005,length+.006)]
            turn('root',ZERO,prof,22)
            turn('straw',ZERO,[(.017,-.012),(.027,-.006),(.025,.003)],16)
            curve('cord',[(0,0,length),(.003,.011,length+.013),(.004,.013,length+.038),(.005,.003,length+.053)],.0015)
            for j in range(13):
                d=U(.045,length*.64)
                r=.047-abs(d-.058)*.075
                a=U(0,tau)
                curve('cord',[(r*cos(a+t*.038),r*sin(a+t*.038),d+.0009*sin(t*2.35)) for t in range(6)],.001)
        for j in range(8):
            lantern_leaf((-.007,.0,0),(-U(.46,1),U(-1,1),U(.11,1)),U(.142,.252),U(.027,.069),U(.068,.19),pick(['bay','leaf','shoot','leaf']))

def extra_market():
    rng.seed(SEED+SEEDS['roots'])
    # one root on the open half of the small hamper
    radish(.415,-1.152,.318,-.415,.306,.217)
    for k in range(4):
        a=.613+k*1.11
        with pivot((1.228+.104*cos(a),-.973+.108*sin(a),.376+U(-.023,.017)),(U(-.46,.47),U(-.3,.36),a)):
            citrus(U(.039,.057))
    for j in range(5):
        lantern_leaf((1.302,-1.037,.34),(.32,-.78,U(.24,1)),U(.119,.197),U(.024,.039),U(.042,.101),'leaf')
    # leafy trimmings caught under the top edge of the battered crate
    for j in range(9):
        lantern_leaf((U(-.014,.127),-.728,.216),(-.5,U(-1,1),U(.412,1)),U(.226,.341),U(.035,.068),U(.16,.285),pick(['bay','leaf','shoot']))
    # shavings and grit trapped on the step (loose street litter belongs to ROAD)
    for j in range(41):
        x=pick((U(-.75,-.156),U(.39,1.36)))
        y=U(-.452,-.32)
        z=THRESHOLDS[2]+.002
        with pivot((x,y,z),(0,0,U(-pi,pi))):
            if j%4:
                curve(pick(['cord','split','straw']),[(0,0,0),(.019,.005,.004),(U(.027,.071),.007,.001)],.0015)
            else:
                box('soot',ZERO,(.016,.008,.006),.001)
    # reinforcing hoops, split weavers trailing from one rim
    for k in range(5):
        x=.373+.011*k
        curve('split',[(x,-1.392,.27),(x+.012,-1.406,.242),(x+.039,-1.411,.20),
             (x+.061,-1.413,.164+U(-.04,.054))],.002)
    flush('remnants of market day')

def tray(r):
    # A woven drying screen set on edge. Hexagonal over-under rushes.
    n=41
    for j in range(4):
        curve('bar' if j%2 else 'cane',[((r-.011*j)*cos(a),(r-.011*j)*sin(a),.014-.006*j)
              for a in (i*tau/80 for i in range(80))],.008,True)
    for j in range(16):
        a=tau*j/16
        with pivot((r*cos(a),r*sin(a),0),(0,0,a)):
            for k in range(3):
                curve('split',[(.008,k*.008,.024),(-.019,k*.008,.021),(-.044,k*.008,.004),(-.039,k*.008,-.013),(.006,k*.008,-.009)],.002,True)
    for side in (0,1):
        with pivot(ZERO,(0,0,pi*side*.5)):
            for j in range(-n//2+1,n//2+1):
                pitch=(r-.035)*2/n
                x=j*pitch
                radius=sqrt((r-.021)**2-x*x)
                vs,fs=[],[]
                knots=math.ceil(radius/pitch)
                for k in range(-knots,knots+1):
                    y=max(-radius,min(radius,pitch*k))
                    z=.0025*(-1)**(j+k+side)-.008
                    for s in (-1,1): vs.append((x+.434*pitch*s,y,z))
                    if k>-knots:
                        q=len(vs)-1
                        fs.append((q-3,q-2,q,q-1))
                mesh(pick(['cane','cane','split','cord','plank4']),vs,fs,smooth=True)
    for j in range(3):
        a=j*tau/3
        curve('bar',[(0,0,.008),(r*cos(a),r*sin(a),.008)],.009)

def washbasin():
    turn('enamel',ZERO,[(.001,.001),(.143,.001),(.157,.013),(.177,.061),(.192,.103),(.221,.151),
          (.245,.152),(.248,.155),(.245,.161),(.216,.158),(.187,.101),(.171,.061),(.151,.014),(.001,.013)],48)
    turn('bottle',ZERO,[(.244,.146),(.25,.152),(.251,.158),(.246,.164),(.238,.163)],48)
    for j in range(2):
        turn('bottle',ZERO,[(.173+j*.004,.048+j*.012),(.174+j*.004,.051+j*.012)],48)
    for a in (.273,2.51,3.55,4.45,5.67):
        curve('rust',[(.251*cos(a+k*.018),.251*sin(a+k*.018),.155) for k in range(rng.randint(2,6))],.004)
    # coarse towel over the basin, stitched bands
    v,f,c=[],[],[]
    for i in range(29):
        u=i/28
        x=.134*(u-.5)*2
        for k,(r,z) in enumerate(((.06,.043),(.112,.067),(.153,.109),(.181,.136),(.215,.159),
              (.24,.169),(.25,.166),(.262,.149),(.264,.125),(.266,.072),(.265,.026),(.279,.017),(.288,.017))):
            fold=.014*sin(5*pi*u+k*.18)+.007*sin(16*pi*u-k*.24)
            v.append((x,-r-fold*.38,z+fold*(1 if k<5 else .71)))
            if k>0 and i:
                q=len(v)-1
                f.append((q-14,q-1,q,q-13))
                c.append('duck1' if i in (4,6,21,24,27) or k in (9,11) else 'duck3')
    mesh(c,v,f,smooth=True)

def upstairs_things():
    rng.seed(SEED+SEEDS['storage'])
    z=BALCONIES[2]
    front=FRONTS[2]
    with pivot((-.34,-.504,z+.334),(1.218,.089,-.17)):
        tray(.346)
    with pivot((.123,-.573,z-.002),(0,0,-.19)):
        washbasin()
    # Narrow open stand for two stoneware jars
    with pivot((1.304,-.51,z)):
        for s in (-1,1):
            for d in (-1,1):
                box('plank3',(s*.121,d*.187,.179),(.031,.039,.36))
        for j in range(5):
            box('bar',(0,.08*(j-2),.368),(.31,.076,.026))
        for j in range(2):
            with pivot((0,.179-.212*j,.378)):
                turn('enamel' if j else 'clay',ZERO,[(.001,0),(.068,0),(.068,.111),(.061,.128),(.058,.145),(.059,.162),(.06,.166),(.001,.167)],26)
                turn('bottle',ZERO,[(.061,.152),(.065,.165),(.064,.17),(.001,.171)],26)
                turn('brass',ZERO,[(.013,.17),(.019,.18),(.001,.181)],16)
    # wood screen strip, curled on the sill, some slats have broken away
    for i in range(18):
        if i in (4,13): continue
        x=1.129+i*.014
        h=.551+.066*sin(i*1.53)
        box('cane' if i%3 else 'bar',(x,-.225,z+.685+h/2),(.012,.009,h),.001,(.016,.006*sin(i),0))
    for dz in (.71,.859,1.108):
        curve('cord',[(1.11,-.244,z+dz),(1.26,-.24,z+dz-.01),(1.38,-.22,z+dz)],.004)
    flush('upstairs storage')

def masonry_wear():
    rng.seed(SEED+SEEDS['rail'])
    z=BALCONIES[2]
    y=FRONTS[2]
    for j in (-.74,-.27,.231,1.42):
        with pivot((j,y-.001,z-.054)):
            tear('soot',ZERO,.094,.055,.32)
            for k in range(12):
                tear(pick(['cement','stone','cast','soot']),(U(-.057,.064),-.00018*k,U(-.023,.033)),U(.004,.023),U(.004,.017),.31)
            streaks(0,-.0003,-.01,.084,.072,'soot',5)
    for j in range(12):
        x=(j-5.5)*.258+.01
        with pivot((x,y-.001,z-.008)):
            streaks(0,-.00004,0,.106,.021,'rust' if j in (3,9) else 'soot',5)
    # mortar fissures from corner joints
    with pivot((0,y-.0007,z)):
        for j in (-1.22,-.02,1.309): plaster_crack(j,0,-.004,.057,-.111)
    # Spliced run of external conduit, clipped over the drip ledge
    for j in range(2):
        m='tin' if j else 'tar'
        x=1.405+j*.047
        curve(m,[(x,-.171,z-.329),(x,y+.047,z-.247),(x,y-.046,z-.195),(x,y-.05,z-.129),
                 (x+.012,y-.047,z+.216),(x+.071,y+.019,z+.31),(x+.082,-.117,z+.362)],.011)
    for off in (-.073,.037,.171):
        box('rust',(1.431,y-.038,z+off),(.109,.012,.022))
        box('zinc',(1.431,y-.059,z+off),(.076,.014,.023))
        bolt((1.43,y-.067,z+off),.006)
    # drops collected on casting, not airborne
    for j in range(SPLASH_COUNTS[0]):
        x=U(-1.42,1.59)
        r=U(.0027,.0063)
        dz=z-.166
        turn('dew',(x,y-.032,dz),[(.0001,-1.881*r),(.81*r,-1.49*r),(r,-.996*r),(.64*r,.17*r),(.001,1.17*r)],6)
    flush('wet parapet')

def hood_detail(i,w,lip,z):
    rng.seed(SEED+SEEDS['hood']+i)
    for side in (-1,1):
        x=side*(w/2-.14)
        # flat return plates at either end, countersunk wall anchors
        box('bottle',(x,-.208,z-.135),(.092,.039,.437),.003)
        for h in (.044,-.061,-.242,-.308):
            bolt((x,-.23,z+h),.012,'zinc')
        for j in range(3):
            t=.057+.426*j
            y=lip+(-lip-.071)*t
            height=z+.252*t
            turn('zinc',(x,y,height),[(.013,-.011),(.014,.012),(.001,.013)],10)
        # scarf joint on the rod and a strut with wrapped ends
        curve('cast',[(x,-.237,z-.241),(x,lip+.001,z-.068),(x,lip-.086,z-.072)],.016)
        for j in range(9):
            xx=x+side*j*.009
            curve('cord',[(xx,lip-.075+.027*cos(a),z-.055+.027*sin(a)) for a in (n*tau/12 for n in range(12))],.004,True)
        if i==2:
            # threaded eye plates and rusted safety wire
            for j in range(3):
                t=j*.023
                ring('zinc',(x-.02*side,lip+.013+t,z-.074-.007*t),.035,.04,.004,.0)
            chain_cable('cord',(x,lip-.096,z-.063),(x,-.262,z-.316),.051,.006)
            ring('cast',(x,-.246,z-.31),.023,.024,.005,pi/2)
            curve('split',[(x,lip-.107,z-.072),(x-.006,lip-.11,z-.196),(x+.005,lip-.088,z-.248)],.002)
            for k in range(7):
                curve('cord',[(x+.005,lip-.088,z-.234),(x+U(-.006,.024),lip-.096+U(-.01,.01),z-U(.251,.313))],.0015)
    if i==2:
        y=lip-.075
        z-=.055
        width=w-.339
        for k in range(9):
            x=width*(k/8-.5)
            # rolled eyelets and cord loop
            x+=.021 if k<8 else -.02
            ring('brass',(x,y-.041,z-.037),.013,.012,.003)
            disk((x,y-.04,z-.037),.012,.004,'shade',14)
            curve('cord',[(x,y-.03,z-.037),(x,y-.047,z-.041),(x-.006,y-.046,z-.013),(x-.007,y-.017,z+.027),
                (x-.007,y+.021,z+.019),(x,y+.03,z-.024),(x,y-.021,z-.037)],.003,True)
            ring('cord',(x,y-.049,z-.032),.009,.012,.003,.46)
    flush('canopy mending')

def dial_finish():
    # Replacement cover glass on the meter. Index marks are ticks, no text.
    gl=shared._mat('WEST_cloudy cover','#C3B293',.223,grain=31,depth=.00012,coat=.29)
    nt=gl.node_tree
    p=craft.principled(gl)
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    mix=nt.nodes.new('ShaderNodeMixShader')
    tr.location=(10,-871)
    mix.location=(318,12)
    mix.inputs[0].default_value=.069
    nt.links.new(tr.outputs[0],mix.inputs[1])
    nt.links.new(p.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
    M['cover']=gl

def dial():
    box('enamel',(0,-.134,.052),(.119,.009,.092),.003)
    box('shade',(0,-.14,.07),(.104,.005,.027),.001)
    for k in range(6):
        x=(k-2.5)*.0159
        turn('tar' if k!=5 else 'dye',(x,-.133,.07),[(.001,-.0068),(.013,-.0067),(.013,.0067),(.001,.0068)],14,(0,pi/2,0))
        box('paper',(x,-.146,.069+U(-.004,.004)),(.007,.0012,.002),0)
        box('stone',(x,-.145,.064),(.005,.002,.001),0)
    for j in (-1,1):
        box('cast',(0,-.143,.07+j*.013),(.102,.004,.003),.001)
        box('brass',(.053*j,-.14,.07),(.004,.004,.025),.001)
        bolt((.052*j,-.14,.032),.0036,'zinc',.003)
    # rotating disc window and a small arc
    box('shade',(0,-.14,.034),(.071,.003,.014),.001)
    box('zinc',(0,-.143,.035),(.068,.003,.005),.001)
    box('dye',(-.018,-.145,.035),(.008,.002,.005),0)
    for k in range(17):
        box('cast',((k-8)*.0041,-.139,.022),(.0015,.002,.007 if k%4==0 else .003),0)
    for j in (-1,1):
        box('zinc',(0,-.148,.052+.047*j),(.128,.008,.005),.001)
        box('cast',(.061*j,-.146,.052),(.005,.012,.096),.001)
        for s in (-1,1):
            bolt((j*.064,-.141,.052+.05*s),.004,'cast',.003)
    # Crown in the cover, so glints taper around the edge.
    v,f=[],[]
    for k in range(17):
        x=k/8-1
        for j in range(13):
            z=j/6-1
            v.append((x*.061,-.15-.006*(1-x*x)*(1-z*z),.052+.047*z))
            q=len(v)-1
            if j and k: f.append((q-14,q-1,q,q-13))
    mesh('cover',v,f,smooth=True)

def clip_detail():
    # cable clips, worn porcelain saddles, thumb grip ridges
    for s in (-1,1):
        a=.017+s*.012
        for k in range(6):
            turn('tar' if k>0 else 'cord',(a,-.05,.496+k*.009+.059*s),[(.009,-.004),(.011,.003),(.011,.006)],9)
        for z in (.395,.695):
            turn('paper',(a,-.043,z),[(.011,-.021),(.015,-.019),(.015,.018),(.012,.024)],10)
    with pivot((.002,-.115,-.313),(-.43,0,0)):
        for k in range(4):
            box('tar',(0,-.031,-.009+.006*k),(.036,.007,.0035),.001)
        disk((0,-.034,-.003),.004,.003,'rust',10)
    for j in (-1,1):
        disk((0,-.078,-.329+j*.049),.007,.009,'brass',10)
        box('shade',(0,-.083,-.329+j*.049),(.011,.002,.002),0,(0,.471*j,0))
    # Bent hood lip with an isolated strip of primer
    for j in range(25):
        x=U(-.086,.086)
        tear(pick(['zinc','rust','cast']),(x,-.213-j*.00001,.18+U(-.01,.01)),
            U(.002,.014),U(.004,.011),.34)
    for s in (-1,1):
        curve('zinc',[(.089*s,-.185,.129),(.089*s,-.164,.112),(.089*s,-.048,.127),(.089*s,-.039,.163)],.003)
        bolt((.083*s,-.213,.178),.006,'cast')

def water_drop(p,r,ratio=1):
    turn('dew',p,[(.0001,-1.7*r*ratio),(.697*r,-1.4*r*ratio),(r,-.64*r*ratio),
        (.93*r,.05*r),(.57*r,.538*r*ratio),(.0001,1.362*r*ratio)],6 if r<.0041 else 9)

def downpipe_wet(w):
    rng.seed(SEED+SEEDS['pipe'])
    x=w/2-.246
    y=-.268
    # a shim under the third ferrule, packing twine and two turns of rusty tie
    for z in (1.293,2.195,.612):
        for j in (-1,1):
            dx=j*.038
            box('rust',(x+dx,y-.024,z),(.021,.036,.041),.002)
            disk((x+dx,y-.045,z),.008,.011,'cast',6)
            bolt((x+dx,y-.051,z),.005,'zinc')
        turn('cast',(x,y,z-.032),[(.034,0),(.042,.002),(.041,.007)],18)
        for j in range(11):
            a=U(-1.37,1.37)
            water_drop((x+.041*sin(a),y-.041*cos(a),z-.028),U(.0016,.0051))
    for k in range(11):
        with pivot((x,y,.88+.008*k),(.17,.1,0)):
            turn('cord' if k<9 else 'tar',ZERO,[(.034,-.006),(.037,-.004),(.038,.003),(.034,.007)],18)
    curve('rust',[(x+.034*cos(i*.42),y+.035*sin(i*.42),.855+.0008*i+.006*sin(i*.42)) for i in range(93)],.002)
    curve('cord',[(x-.01,y-.036,.921),(x+.032,y-.044,.84),(x+.031,y-.049,.801),(x+.027,y-.048,.773)],.003)
    for j in range(2):
        p=x+(-.004+.008*j)
        curve('zinc',[(p,y-.039,2.195),(p-.004,y-.043,2.146),(p-.011,y-.036,2.109)],.002)
    for j in range(SPLASH_COUNTS[1]):
        angle=U(-1.3,1.37)
        a=U(.293,2.529)
        r=U(.0012,.0046)
        rad=.037 if 1.332<a<1.69 else .034
        water_drop((x+rad*sin(angle),y-rad*cos(angle),a),r,U(.67,1.81))
    flush('downpipe fastenings')
    runnels('pipe collar drip',lambda fr:(x+.014,y-.041,.577),620,.376,.0054)
    # Rainwater weeps from a bad socket. Stops at the next casting.
    for j,(a,z0,z1,off) in enumerate(((.64,2.152,1.34,-13),(.993,2.152,1.34,24),
               (.47,1.238,.967,14),(.828,.818,.66,-27))):
        p=(x+.034*sin(a),y-.034*cos(a),z0)
        water_drop(p,.0058 if j==0 else .0046,1.73)
        obs=flush('run on pipe')
        origin(obs,p)
        ob=obs[0]
        loc=ob.location.copy()
        for fr,t,scale in [(0,0,.24),(12,.01,.89),(25,.06,1.05),(38,.239,.97),(47,.28,.91),
                            (53,.284,.87),(72,.686,.94),(84,.725,.81),(96,.979,.77),(102,1,.12),(110,1,.01)]:
            angle=a+.032*sin(19*t)
            z=z0+t*(z1-z0)
            rad=.034+.004*min(1,max(0,(1.726-z)/.019))*min(1,max(0,(z-1.31)/.017))
            ob.location=loc+T.to_3x3()@Vector((rad*sin(angle)-.034*sin(a),.034*cos(a)-rad*cos(angle),z-z0))
            ob.scale=(scale,scale,scale*(1+.21*sin(14*t)))
            ob.keyframe_insert('location',frame=fr+off)
            ob.keyframe_insert('scale',frame=fr+off)
        for fc in ob.animation_data.action.fcurves: fc.modifiers.new('CYCLES')

def closing_marks(id,span,h):
    """Repairs and old paste on individual leaves, all in leaf space."""
    global chained
    rng.seed(198600+id)
    if id==27:
        chained=T@Vector((-.026,-.063,.925))
    if id==28:
        # The chain drops from the blue ring to a staple on the next leaf.
        start=T.inverted()@chained
        end=Vector((.092,-.069,.896))
        mid=start.lerp(end,.59)+Vector((-.038,-.107,-.18))
        box('cast',(.092,-.028,.896),(.046,.022,.131),.004,(0,.097,0))
        ring('zinc',(.092,-.051,.896),.025,.018,.006,pi/2)
        for s in (-1,1): bolt((.092+s*.005,-.04,.896+.046*s),.007,'brass')
        links(start,mid,.013,'zinc')
        links(mid,end,.026,'cast')
        # Turn the lock back to face the street, with a slipping key cover.
        with pivot(mid,(.07,.18,.637)):
            curve('zinc',[(-.02,0,-.031)]+[(.02*cos(k*pi/12),0,.019*sin(k*pi/12)) for k in range(12,-1,-1)]+[(.02,0,-.031)],.006)
            box('bell',(0,0,-.054),(.077,.038,.064),.005)
            for off in (-.081,-.027):
                box('brass',(0,-.001,off),(.078,.041,.005),.001)
            disk((0,-.022,-.052),.013,.006,'cast',13)
            box('shade',(0,-.026,-.054),(.005,.004,.016),.001)
            disk((.016,-.027,-.059),.014,.003,'brass',14)
            bolt((.009,-.03,-.048),.003)
    # Short strips of fibre and dust lodged in an open tongue and groove.
    slits={23:(-.028,),24:(.032,),25:(-.034,.047),26:(.017,),27:(.036,),28:(-.028,),29:(-.114,.071)}
    for k,x in enumerate(slits.get(id,())):
        m=pick(['knot','shade'])
        with pivot((x,-.01848,.015),(0,U(-.007,.008),0)):
            box(m,(0,0,h*.489),(.0041,.0011,h*.976),.00028)
            for j in range(18):
                split(.0028,-.00057,U(.013,h-.209),U(-.003,.002),U(.034,.186),U(.00052,.0028),pick(['plank4','plank6','scratch','knot']),10)
        # Thin raised splinters come away at the groove
        for j in range(3):
            z=U(.14,h-.2)
            curve(pick(['plank4','knot','scratch']),[(x,-.018,z),(x+.003,-.021,z+.022),(x+.005,-.025,z+.039)],.0015)
    if id in (23,24,25,26,27,29):
        x,z,w,d,tilt={23:(.019,1.505,.105,.079,.064),24:(-.025,1.814,.083,.096,-.12),
                      25:(-.011,1.331,.14,.113,.097),26:(.012,.73,.109,.151,-.06),
                      27:(.001,1.281,.12,.127,-.16),29:(-.059,.51,.134,.116,-.139)}[id]
        with pivot((x,-.01876,z),(0,tilt,0)):
            tear('glue',ZERO,w,d,.36)
            tear(pick(['dye','paper','stone']),(-.005,-.00028,.006),w*.88,.8*d,.39,.003)
            if id in (23,27,29):
                tear('paper',(.002,-.00068,d*.24),w*.87,.47*d,.28,.004)
                tear('dye',(.002,-.00091,d*.31),w*.78,.137*d,.17,.005)
            for k in range(28):
                xx,zz=U(-.48,.48),U(-.49,.38)
                tear(pick(['paper','glue','glue','stone','knot','plank4']),
                     (xx*w,-.00117-.000032*k,zz*d),U(.001,.013),U(.004,.023),.68,.003)
            if id in (25,27):
                bolt((-.032,-.002,.036),.005,'rust',.004)
                streaks(-.032,-.0024,.03,.073,.014,'rust',3)
            streaks(.011,-.00003,-d*.4,.09,.026,'glue',4)
    # Thin broken edges of water staining around the tongue-and-groove joint.
    for k in range(25):
        x=U(-span*.5+.012,span*.5-.012)
        y=-.0317 if abs(x)>span*.5-.044 else -.0187
        z=U(.013,.16)+.042*cos(x*47+id)
        tear(pick(['soot','knot','moss','plank8']), (x,y-.00002*k,max(z,.024)),U(.004,.021),U(.006,.036),.51)
    if id==25:
        # A proud spline bridging a cracked board, still a little off plumb.
        with pivot((-.074,-.034,h/2),(0,.032,0)):
            box('plank8',ZERO,(.048,.031,h-.134),.002)
            for z in (.87,.058,-.761):
                bolt((.006,-.016,z),.007,'rust')
                split(.006,-.0157,z,.001,-.156,.0017,'knot')
    if id in (24,27,29):
        x=.062 if id==29 else -.063
        with pivot((x,-.034,h-.08),(0,U(-.09,.07),0)):
            box('rust' if id!=29 else 'zinc',ZERO,(.073,.007,.028),.0015)
            for sx in [-1,1]: bolt((sx*.025,-.004,0),.006,'cast')

def service_pier(w):
    rng.seed(198698)
    x=w/2-.246
    # Pipe is sleeved at a failed section with recycled iron and wire.
    y=-.268
    with pipe_rake():
        turn('oxide',(x,y,1.303),[(.034,.002),(.037,.022),(.036,.388),(.044,.392),(.044,.409),(.038,.411)],16)
        for k,z in enumerate([1.336,1.373,1.407,1.649,1.696,1.72]):
            with pivot((x,y,z),(.024,.051*sin(k*1.8),0)):
                curve('rust' if k<4 else 'zinc',[(.0379*sin(a),-.0379*cos(a),.002*cos(a*3)) for a in (j*tau/21 for j in range(21))],.003,True)
        for z in (.265,.612,1.293,1.713,2.195,2.583):
            # Mineral salts and rust on the face below the casting.
            for j in range(12):
                a=U(-1.47,1.35)
                drop=U(.053,.253)
                rad=.0368 if z==1.713 else .0345
                with pivot((x+rad*sin(a),y-rad*cos(a),z-.016),(0,0,a)):
                    split(0,0,0,U(-.003,.003),-drop,U(.001,.0037),pick(['cast','rust','soot','zinc']),13)
            streaks(x+.046,-.1853,z-.015,U(.15,.37),.022,'soot',7)
            streaks(x+.042,-.1856,z-.011,U(.11,.21),.013,'rust',3)
    # Pair of ceramic cleats and a slack length of faded cloth-insulated wire
    # loops back from the top of the canopy to the fixer above the meter.
    with pivot((w/2-.109,-.185,1.801),(0,.027,0)):
        for j,(a,b) in enumerate(((-.045,.521),(.018,.775))):
            with pivot((a,-.014,b),(pi/2,0,0)):
                turn('enamel',ZERO,[(.013,-.017),(.021,-.006),(.022,.012),(.014,.019),(.014,.029),
                      (.021,.031),(.02,.038),(.016,.042),(.004,.042)],12)
            bolt((a,-.056,b),.008,'rust')
        for n in range(3):
            points=[]
            for k in range(41):
                a=k*tau/40+pi*.48
                points.append((-.035+(.063+.007*n)*cos(a)+.011*sin(2*a),
                   -.073-.007*n+.014*sin(2*a),.389+(.157-.004*n)*sin(a)+.012*cos(a*3+n*.7)))
            curve('tar' if n!=1 else 'bottle',points,.005)
        curve('tar',[(.041,-.054,.171),(.058,-.06,.217),(.054,-.065,.246),(.011,-.071,.27),
                      (-.003,-.077,.262),(-.027,-.074,.241)],.0055)
        curve('tar',[(-.043,-.084,.537),(-.061,-.066,.567),(-.049,-.047,.623),(-.012,-.044,.705),(-.001,-.036,.774),(.009,-.044,.796),(.041,-.043,.799),(.047,-.026,.86),(.041,.036,.89)],.006)
        for z,a in ((.539,-.045),(.25,-.021)):
            for k in range(4):
                ring('split' if k==3 else 'cord',(a+k*.005,-.069,z),.037,.017,.0025,pi/2,12)
            curve('cord',[(a,-.096,z),(a+.009,-.101,z-.03),(a+.018,-.106,z-.041)],.002)
        # Mottled paint, a tamper seal on twisted wire and a smudge below
        # the black lever where the keeper's fingers touch the ceramic.
        disk((.064,-.136,-.111),.01,.004,'bell',10)
        ring('rust',(.064,-.139,-.111),.007,.007,.0015)
        for k in range(19):
            a=U(0,tau)
            tear(pick(['glue','soot','plate']),(.032*cos(a),-.0796-k*.00001,-.327+.045*sin(a)),U(.002,.009),U(.002,.007),.44)
        for j in range(28):
            a=U(-.074,.075)
            z=pick([-.089,-.032])+U(-.003,.003)
            tear(pick(['plate','cast','soot','rust']), (a,-.1223-.00004*j,z),U(.003,.015),U(.002,.005),.29)
        # Scab of earlier cream paint below the switchboard and failed screws
        with pivot((-.014,-.001,-.445),(0,-.147,0)):
            tear('glue',ZERO,.092,.098,.41)
            tear('stone',(.008,-.0006,.008),.08,.082,.51)
            for k in range(14):
                tear(pick(['lime2','glue','paper','stone']), (U(-.04,.045),-.001-k*.00004,U(-.052,.03)),U(.002,.021),U(.003,.027),.41)
            bolt((-.019,-.0005,-.027),.006,'shade',.003)
            bolt((.018,-.002,-.031),.005,'rust',.007)
            streaks(.018,-.002,-.032,.107,.008,'rust',3)
        for k in range(13):
            x0=U(-.084,.065)
            water_drop((x0,-.212,.165),U(.0019,.0043),U(.9,1.26))
    flush('meter service and pipe sleeve')


def peppers():
    """A cord of last season's dried chillies put up by the ring pull."""
    rng.seed(SEED+3021)
    # Work on the shutter in its own coordinates. Nail slopes upwards.
    with pivot((-.065,-.018,1.79)):
        tear('knot',(.002,-.0009,-.009),.025,.036,.47)
        split(.001,-.0011,.026,-.008,-.194,.002,'shade')
        curve('cast',[(0,.004,0),(.005,-.048,.008),(.011,-.092,.024)],.0047)
        bolt((.011,-.092,.024),.010,'rust',.007)
        bolt((.011,-.099,.024),.006,'zinc',.002)
        streaks(-.001,-.001,-.005,.09,.011,'rust',4)
    # The nail stays in the same static batch as the shutter.

def braid(anchor):
    rng.seed(SEED+3022)
    with pivot(anchor):
        # Plaited raffia brought back to the hook
        for s in (-1,1):
            curve('straw' if s==1 else 'split',[(.005*s,-.004,.003),(.013*s,.004,.001),
                (.022*s,.008,-.017),(.019*s,.004,-.044),(.003*s,-.003,-.091)],.003)
        for j in range(3):
            curve(('bamboo','split','cord')[j],[(
                .005*cos(n*.64+j*2.09)+.008*sin(n*.13),
                .005*sin(n*.64+j*2.09),-.074-n*.004) for n in range(91)],.003)
        for j in range(6):
            ring('cord' if j<4 else 'split',(0,0,-.084+j*.004),.013,.007,.0025,pi/2)
        for j in range(12):
            a=U(-pi,pi)
            curve(pick(['cane','split','straw']),[(0,0,-.076),(.018*sin(a),.013*cos(a),-.055),
                (.039*sin(a),.02*cos(a),U(-.088,-.031))],.0015)
        # Each pod has a shrivelled shoulder, ribs and a curled-off tip.
        for j in range(27):
            a=j*2.397+U(-.32,.32)
            z=-.076-j*.0117+U(-.004,.004)
            spread=U(.026,.061)*(1-.56*(j/27)**3)
            reach=U(.014,.038)
            skin=pick(['pepper','pepper','pepper2','pepper3'])
            with pivot((.007*sin(.13*j*3),0,z),(0,0,a)):
                curve(pick(['straw','drytip','split']),[(0,0,.007),(.013,.006,.002),(spread*.67,.003,-.008),(spread*.72,0,-.023)],.0024)
                with pivot((spread*.72,0,-.021)):
                    turn('drytip' if j%4 else 'straw',ZERO,[(.011,-.009),(.009,-.003),(.004,.002),(.002,.004)],7)
                    l=U(.077,.146)
                    thick=U(.009,.015)
                    curl=U(-.039,.031)
                    v,f=[],[]
                    for k in range(12):
                        t=k/11
                        r=thick*(.035+(1-t)**.66*min(1,.38+5*t))*U(.87,1.08)
                        x=reach*sin(t*2.61)+.016*t**4
                        y=curl*t*t+.0029*sin(6*t)
                        for b in range(8):
                            th=tau*b/8+.38*t
                            rr=r*(1+.21*sin(th*3+.55*k))*U(.9,1.09)
                            v.append((x+rr*cos(th),y+rr*sin(th),-.004-l*t+U(-.002,.002)))
                            if k:
                                q=8*k+b
                                h=8*k+(b+1)%8
                                f.append((q-8,q,h,h-8))
                    mesh(skin,v,f,smooth=True)
    objs=flush('chilli plait')
    origin(objs,anchor)
    for ob in objs:
        for fr in range(-12,140,4):
            ob.rotation_euler=(.015*sin(.193*fr)+.019*puff(fr-7),
              -.068*puff(fr-4)+.036*sin(.181*fr+.17),.11*sin(.143*fr)+.119*puff(fr-6))
            ob.keyframe_insert('rotation_euler',frame=fr)

def sprouted():
    # Scallions, crooked tips bent under their own weight, still tied for sale.
    with pivot((.012,-.121,-.435),(0,-.104,.08)):
        for j in range(5):
            a=j*tau/5
            x,y=.017*cos(a),.015*sin(a)
            h=U(.153,.204)
            with pivot((x,y,0)):
                turn('root',ZERO,[(.001,.003),(.014,.011),(.014,.054),(.01,.123),(.008,h)],9)
                curve('split',[(.009,-.006,.019),(.012,-.008,.076),(.008,-.007,.107)],.0015)
                for k in range(3):
                    r=U(.0045,.0085)
                    v,f=[],[]
                    phase=U(0,tau)
                    tilt=U(.025,.11)
                    lng=U(.135,.28)
                    bend=U(.01,.203)
                    if k==1: bend*=.28
                    for p in range(11):
                        t=p/10
                        az=a+.63*(k-1)+.27*sin(4*t+phase)
                        reach=.004+tilt*t**1.66
                        for n in range(6):
                            ang=n*tau/6
                            rr=r*(1-.94*t**3)
                            v.append((reach*cos(az)+rr*cos(ang),reach*.64*sin(az)+rr*sin(ang),
                                      h-.022+lng*t-bend*t**3.8+.003*sin(ang)))
                            if p:
                                b=p*6+n
                                c=p*6+(n+1)%6
                                f.append((b-6,c-6,c,b))
                    green=pick(['leaf','shoot','limeleaf','bay','shoot'])
                    mesh(['straw']*6+[green]*48+(['drytip'] if j+k==2 else [green])*6,v,f,smooth=True)
        for z in (.115,.122,.131):
            curve('dye',[(.031*cos(a),.028*sin(a),z+.006*cos(a)) for a in (j*tau/17 for j in range(17))],.003,True)
        curve('dye',[(0,-.031,.124),(.023,-.036,.105),(.058,-.045,.094)],.003)


def provision_net():
    """Soft cotton string bag on the iron pull. Two onion bulbs stretch it."""
    rng.seed(SEED+SEEDS['net'])
    anchor=T.inverted()@pull_hook
    with pivot(anchor):
        def point(t,angle):
            # draw the net down and around two last bulbs
            wave=sin(angle*3+t*4)
            x=.012*sin(4*t)-.012*t
            y=-.098-.038*t
            r=.052+.007*wave+.043*t+.029*math.exp(-((t-.66)/.22)**2)
            a=angle+.13*sin(2*t)
            taper=1-.92*max(0,(t-.794)/.206)**2.33
            z=-.203-.328*t+.051*cos(a*2)*(1-t)**2+.009*wave
            return (x+r*taper*cos(a)+.0033*cos(7*angle+t*37),
                    y+r*taper*.646*sin(a)+.0027*sin(9*angle+t*59),
                    z+.0033*sin(11*angle-49*t)+.005*sin(5*angle+12*t))
        for s in (-1,1):
            for k in range(NET_SPAN):
                a=k*tau/NET_SPAN
                pts=[]
                for j in range(NET_ROWS+1):
                    t=j/NET_ROWS
                    angle=a+j*s*pi/NET_SPAN
                    pts.append(point(t,angle))
                curve('cord' if k%5 else 'bamboo',pts,.0019)
        for j in (0,NET_ROWS):
            curve('cord',[point(j/NET_ROWS,k*tau/NET_SPAN/2) for k in range(NET_SPAN*2)],.003,True)
        for j in range(1,NET_ROWS,2):
            for k in range(NET_SPAN):
                a=(k*2+j)*pi/NET_SPAN
                p=point(j/NET_ROWS,a)
                ring('split' if (k+3*j)%13==7 else 'cord',p,.0037,.0033,.0018,a+.24,6)
                if (k*9+j)%17==2:
                    with pivot(p):
                        curve('split',[(0,0,0),(.006,-.003,-.004),(.011,-.002,-.015)],.001)
                        curve('cord',[(0,0,0),(.005,-.004,-.005),(.005,-.002,-.017)],.0015)
        for a in (0,pi):
            foot=Vector(point(0,a))
            for j in (-1,1):
                curve('cord',[foot,(foot.x*.54,foot.y*.47-.009,-.074),
                              (.012*j,-.006,-.008),(.01*j,.0,.011),(.003*j,.01,.009),
                              (-.004,.014,-.009),(-.006,-.015,-.046),foot],.003,True)
        for j in range(6):
            ring('bottle',(0,-.008-j*.002,-.017-j*.005),.015,.005,.003,pi/2)
        for k in range(3):
            curve('cord',[(0,-.136,-.528),(.014,-.133,-.553),(.024+U(-.009,.011),-.131,-.574+U(-.012,.012))],.002)
        for s in (-1,1):
            with pivot((.047*s-.007,-.123,-.465+s*.014),(.15,.63*s,.15)):
                turn('bulb' if s>0 else 'rind',ZERO,[(.001,-.043),(.029,-.041),(.04,-.033),
                        (.048,-.011),(.047,.012),(.041,.029),(.024,.039),(.01,.048),(.008,.059),(.001,.06)],19)
                for j in range(5):
                    curve('straw',[(0,0,.053),(.007*cos(j*1.3),.008*sin(j*1.3),U(.064,.086))],.001)
        sprouted()
    obs=flush('produce net')
    origin(obs,anchor)
    for ob in obs:
        for fr in range(-12,135,5):
            ob.rotation_euler=(.009*sin(fr*.165),-.049*puff(fr-6)+.028*sin(fr*.168),.092*cos(fr*.135)+.048*puff(fr-2))
            ob.keyframe_insert('rotation_euler',frame=fr)

def paper_corner(w):
    # Linen-backed fragment lifting along one edge of a soaked notice
    rng.seed(SEED+SEEDS['notice'])
    x=w/2-.107
    with pivot((x,-.193,1.071),(0,-.148,0)):
        v,f,c,offsets=[],[],[],[]
        for j in range(16):
            t=j/15
            for k in range(19):
                a=k/18
                r=t**2*(.12+.88*a)
                v.append(((a-.5)*.117+.009*t,.00735*(1-t)**6-.003*t*sin(3*a*pi+.4*t)-.029*r,
                         -.108*t-.019*sin(a*9)*t**3+.011*r+U(-.003,.003)*t**3))
                q=len(v)-1
                if j and k and not (j>=13 and k in (6,7)):
                    f.append((q-20,q-19,q,q-1))
                    c.append('glue' if j<3 or k<3 else 'paper' if k%17!=0 else 'dye')
                offsets.append([(.018*r,-.031*r,.022*r),(.003*r,.012*r*sin(4*a),.008*r*cos(4*a))])
        mesh(c,v,f,smooth=True)
    o=flush('old notice curl')[0]
    wavekeys(o,offsets,[('pull',lambda fr:.68*puff(fr-5)+.174*sin(fr*.235)),('release',lambda fr:sin(.422*fr)*(.3+.59*puff(fr-6)))])
    o.modifiers.new('WEST_matted pulp','SOLIDIFY').thickness=.0006

def cane_dealer(w):
    # Off to the west, a palm mat and cane dealer. Square lattice lights
    # over short maroon shutters and bundled poles drying upright.
    rng.seed(SEED+SEEDS['cane'])
    for s in (-1,1):
        for k in range(9):
            x=s*(k+.51)*(w-.51)/18
            z=HEADS[0]+.205
            box('plank7',(x,-.11,z),(.018,.027,.257),.001,(0,.528,0))
            box('bar',(x,-.134,z),(.018,.027,.257),.001,(0,-.528,0))
        for k in range(7):
            x=s*(w/2-.134)
            box('plank7',(x,-.219,.246+.166*k),(.219,.029,.161),.003)
    with pivot((.979,-.738,.02),(-.11,.144,.155)):
        for j in range(16):
            a=tau*j/16
            p=Vector((cos(a)*.085,sin(a)*.085,.014))
            length=U(1.58,2.07)
            radius=pick([.014,.017,.021])
            curve(pick(['bar','bamboo','cane']),[p,p*.911+Vector((0,0,length*.416)),p*1.282+Vector((0,0,length))],radius)
        for z in (.23,.842,1.51):
            for j in range(4):
                curve('cord',[(.106*cos(a),.106*sin(a),z+j*.013+.012*cos(a+.6)) for a in (k*tau/24 for k in range(24))],.008,True)
    curve('cord',[(1.1,-.18,1.425),(1.26,-.622,1.44),(1.049,-.682,1.446),(.943,-.256,1.47)],.006)
    for j in range(4):
        with pivot((-1.169,-.684+.023*j,.114+j*.143),(.02,j*.018,.217)):
            for k in range(6):
                r=.087-.009*k
                turn('cane' if k%2==0 else 'split',ZERO,[(r,-.311),(r,.309),(r-.004,.309)],14,(0,pi/2,0))
            for x in (-.244,.177):
                turn('cord',(x,0,0),[(.092,-.011),(.092,.011)],20,(0,pi/2,0))
    flush('split bamboo and rolled mats')

def pickle_dealer(w):
    rng.seed(SEED+SEEDS['jars'])
    # recessed cream ceramic pier courses and a later steel reinforcing gate
    for side in (-1,1):
        for j in range(9):
            for k in range(2):
                x=side*(w/2-.062-k*.119)
                box('bottle' if j in (2,7) else 'enamel',(x,-.221,.167+j*.119),(.115,.019,.114),.003)
        for j in range(4):
            x=side*(w/2-.28-.072*j)
            curve('cast',[(x,-.472,.336),(x-.06*side,-.47,.782),(x,-.47,1.269),
                          (x-.06*side,-.47,1.766),(x,-.472,2.331)],.012)
        for z in (.336,.782,1.269,1.766,2.331):
            box('tin',(side*(w/2-.414),-.472,z),(.411,.031,.035))
    for j in range(4):
        x=(-1.419,-1.023,-.61,-.213)[j]
        y=(-1.064,-1.292,-1.281,-1.104)[j]
        r=U(.144,.177)
        h=U(.357,.514)
        color=pick(['plank1','bottle','brick'])
        with pivot((x,y,.002),(0,0,U(-.71,.69))):
            turn(color,ZERO,[(.001,-.003),(.67*r,-.003),(.71*r,.009),(.948*r,.29*h),
                (r,.63*h),(.93*r,.845*h),(.83*r,.91*h),(.68*r,.923*h),(.68*r,.99*h),
                (.758*r,.992*h),(.724*r,h),(.001,h)],24)
            for dz in (.27*h,.675*h,.722*h):
                rr=r*(.95 if dz<.31*h else 1.)
                turn('tin',ZERO,[(rr-.01,dz-.012),(rr+.003,dz-.007),(rr+.003,dz+.007),(rr-.01,dz+.011)],24)
            turn('clay' if j%2 else 'plank7',ZERO,[(.812*r,h-.008),(.813*r,h+.019),(.619*r,h+.041),(.03,h+.057),
                (.029,h+.067),(.001,h+.073)],24)
            for k in (-1,1):
                ring('bar',(k*r*.875,0,h*.794),.049,.032,.012,pi/2)
    flush('glazed provision jars')

def rooflines(i,w):
    # Shallow raised parapet coping, repairs with reused half tiles
    h=base.UPPER_Z[-1]+(.07,-.145,.13)[i]
    n=23+i*2
    for j in range(n):
        pitch=(w-.03)/n
        x=(j+.5-n/2)*pitch
        with pivot((x,-.013,h+.121),(U(.043,.176),0,U(-.014,.014))):
            v=[(.483*pitch*cos(a),y,.056*sin(a)) for a in (k*pi/6 for k in range(7)) for y in (-.24,.21)]
            mesh(pick(['brick','cement','tin','clay']),v,[(k,k+1,k+3,k+2) for k in range(0,12,2)],smooth=True)
    flush('coping')

def old_seepage(i,w):
    # The dark bloom starts directly under a failed joint in the coping.
    # Several winters of it reach down to the window jamb. Each one has a
    # separate short return on the exposed balcony slab in masonry().
    rng.seed(SEED+SEEDS['leaks']+i)
    top=base.UPPER_Z[-1]+(.07,-.145,.13)[i]-.107
    for j in range(LEAKS[i]):
        x=(w*.416,-w*.424,w*.433)[i] if not j else -.029
        height=U(1.245,2.614)
        for k in range(21):
            offset=U(-.077,.077)
            fall=height*(1-abs(offset)*7.7)*U(.43,1.17)
            v=[]
            for row in range(20):
                t=row/19
                cx=x+offset+.007*sin(row*.72+k*.27)+.007*t
                width=U(.009,.019)*(1-.89*t)
                z=top-fall*t
                for side in (-1,1):
                    v.append((cx+width*side,-.07961-.00004*k,z))
            mesh(pick(['soot','cement','soot','stone']),v,[(k,k+1,k+3,k+2) for k in range(0,38,2)])
    flush('old roof leaks')

def step_finish():
    rng.seed(SEED+SEEDS['steps'])
    z=THRESHOLDS[2]
    for x in (-1.456,-.369,.37,1.356):
        with pivot((x,-.471,z-.033)):
            for n in range(14):
                a=U(-.067,.056)
                tear(pick(['cement','soot','stone']), (a,-.000031*n,U(-.013,.012)),U(.003,.024),U(.006,.019),.34)
            streaks(.004,-.0001,.003,.11,.054,'soot',4)
    # Ends of the shutter track and chocks, rust at the fixing bolts
    for sign in (-1,1):
        x=sign*1.397
        box('rust',(x,-.273,z+.095),(.053,.073,.062))
        box('zinc',(x,-.282,z+.123),(.056,.07,.008))
        bolt((x,-.311,z+.099),.009)
    for j in range(16):
        x=U(-1.349,1.348)
        turn('cast',(x,-.276,z+.062),[(.012,0),(.011,.008),(.001,.008)],8)
    for j in range(52):
        x=U(-1.498,1.518)
        vx=U(.005,.022)
        with pivot((x,U(-.449,-.39),z+.0002),(0,0,U(-1.39,1.39))):
            mesh(pick(['soot','cement','stone']),[(-vx,0,0),(.005,.006,0),(vx,-.008,0),(.004,-.002,U(.004,.011))],
                 [(0,2,1),(0,3,2),(0,1,3),(1,2,3)])
    flush('threshold residue')

def pier_finish(w):
    # Broken arrises, rough aggregate and the surviving raised islands of
    # lime along the edge of the nearest patch of exposed running bond.
    rng.seed(184206)
    with pivot((w/2-.126,-.1854,.71)):
        for j in range(4):
            count=1+int(j in (1,2))
            for k in range(count):
                x=.012*sin(5*j)+(k-.5*(count-1))*.077
                z=(j-1.5)*.067
                with pivot((x,-.0016,z),(0,U(-.025,.025),0)):
                    # Spalled faces, a nearly flat centre and four irregular slopes
                    v,f,ms=[],[],[]
                    n=6
                    for q in range(3):
                        for side in range(4):
                            for p in range(n):
                                t=p/n-.5
                                u,d=((-1,2*t),(2*t,1),(1,-2*t),(-2*t,-1))[side]
                                s=(1,.91,.56)[q]
                                v.append((u*.036*s+U(-.002,.002),(.00043,-.0023,-.0029)[q]+U(-.00066,.00066),
                                          d*.0275*s+U(-.0023,.0023)))
                                if q:
                                    a=q*n*4+side*n+p
                                    b=q*n*4+(side*n+p+1)%(4*n)
                                    f.append((a-4*n,a,b,b-4*n))
                                    ms.append(pick(['clay','brick','brick','brick']) if q==1 else 'brick')
                    f.append(tuple(reversed(range(8*n,12*n))))
                    ms.append('brick')
                    mesh(ms,v,f)
                    for r in range(34):
                        with pivot((U(-.032,.032),-.00359-r*.00002,U(-.024,.024)),(0,U(-1,1),0)):
                            tear(pick(['clay','brick','clay','soot','stone']),ZERO,U(.001,.007),U(.001,.004),.49)
                    for r in range(6):
                        split(U(-.033,.019),-.0037,U(-.024,.024),.012,.002,.0012,'soot',7)
        for k in range(58):
            a=U(0,tau)
            x=.078*cos(a)
            z=.129*sin(a)
            with pivot((x,-.0024,z),(0,U(-.37,.31),0)):
                r=U(.002,.012)
                vs=[(-r,0,0),(-.18*r,0,-.88*r),(.87*r,0,-.33*r),(.87*r,0,.44*r),(.41*r,0,r),(-.51*r,0,.63*r),(.12*r,-U(.001,.005),.12*r)]
                mesh(pick(['cement','soot','lime2','stone']),vs,[(m,(m+1)%6,6) for m in range(6)])
    # A strain relief loop, cloth tape unravelling at the splice.
    with pivot((w/2-.109,-.185,1.801),(0,.027,0)):
        for side in (-1,1):
            for k in range(4):
                x=.021*side-.001*k
                ring('cord' if k==0 else 'cast',(x,-.044,-.226+k*.005),.009,.004,.0025,pi/2,10)
        for j in range(2):
            curve('cord' if j else 'tar',[(.022,-.058,-.216),(.026,-.062,-.224),(.036+j*.005,-.065,-.239),
                        (.039+j*.007,-.071,-.233)],.002)
        # A folded bill held by the backplate. Faint ruling survives, no text.
        with pivot((.054,-.009,-.333),(0,.203,0)):
            for layer in range(3):
                off=.004*layer
                with pivot((-.005*layer,-off,.006*layer),(0,.045*layer,0)):
                    tear('paper' if layer==1 else 'glue',ZERO,.083,.119,.14,.006)
            for k in range(14):
                x=U(.009,.03)
                z=U(-.042,.048)
                tear(pick(['glue','paper','soot']), (x,-.0082-.00002*k,z),U(.002,.012),U(.002,.008),.24)
            for k in range(4):
                box('dye' if k==3 else 'plate',(.015,-.0091,.047-.012*k),(.031,.0005,.002),0)
        # Split washer hung in an eye on the lid, one frayed, stranded end.
        for j in range(8):
            ring('brass' if j%5 else 'oxide',(.045+.005*sin(j),-.121,-.092-.002*j),.004,.006,.001,pi/2,8)
        curve('rust',[(.047,-.121,-.093),(.06,-.133,-.1),(.064,-.135,-.113)],.002)
        for r in range(3):
            curve('zinc',[(.064,-.136,-.117),(.068,-.133,-.125),(.074+.006*r,-.137,-.127-.003*r)],.001)
    flush('salt spalls and cutout service')

def parapet_finish():
    rng.seed(184215)
    with pivot((0,FRONTS[2],BALCONIES[2])):
        # Long blooms and interrupted run-off where metal stains the lime.
        for k,x in enumerate((-.182,.15,.493,.57,1.086,1.428)):
            width=U(.024,.096)
            for j in range(27):
                dz=U(.014,.113)
                p=x+U(-width,width)*(.9-dz*3)
                with pivot((p,-.0012-.000065*j,-dz),(0,U(-.29,.246),0)):
                    tear(pick(['soot','cement','moss','stone','rust'] if k==5 else ['cement','soot','stone','moss']),
                        ZERO,U(.002,.021),U(.003,.027),.54)
                if j%8==0:
                    split(p,-.0022-j*.00007,-.014,U(-.006,.003),-U(.07,.119),U(.001,.003),'soot',14)
            for j in range(11):
                t=x+U(-width,width)
                tear(pick(['stone','soot','cement','moss']), (t,-.034-j*.0001,-.149+U(-.011,.011)),
                     U(.003,.032),U(.002,.017),.52)
        # Kinked soft iron wire in place of two lost welds
        y=.064
        pitch=(BAYS[2][1]-BAYS[2][0]-.202)/RAIL_COUNT
        for x,sgn in ((.0,1),(pitch*4,-1)):
            for j in range(6):
                zz=.112+.008*j
                curve('rust' if j%3 else 'zinc',[(x-.023,y-.023,zz),(x+.028,y-.024,zz+.007*sgn),
                    (x+.034,y+.023,zz+.015),(x-.017,y+.022,zz+.013)],.0035,True)
            for j in range(2):
                curve('rust',[(x+.028,y-.021,.141),(x+.043,y-.033,.184),
                    (x+.045+j*.013,y-.045,.201)],.002)
    flush('stained cornice and last welds')

def line_and_pegs():
    """Spare wash line gathered on an open S hook outside the balcony."""
    rng.seed(1986)
    anchor=(-.081,FRONTS[2]-.066,BALCONIES[2]+.032)
    # S hook over the lowest horizontal rail, clearing the cement lip.
    with pivot(anchor):
        curve('cast',[(0,.168,.036),(0,.167,.086),(0,.141,.102),(.002,.088,.096),
               (.003,.031,.075),(.004,.008,.037),(0,0,.009),(0,-.01,0),(-.008,-.028,0),
               (-.017,-.038,.018),(-.017,-.036,.039)],.006)
        for j in range(3):
            ring('rust',(.002,.064+j*.008,.09),.011,.011,.002,0,10)
    flush('line hook')
    with pivot(anchor):
        for k in range(6):
            length=.181+.019*sin(k*1.3)
            width=.072+U(-.012,.009)
            def coil(a):
                t=(1-cos(a))/2
                x=sin(a)*width*(.67+.47*t)+.026*t+.013*sin(3*a+k)*t
                return (x,-.021+.005*k+.012*t*sin(3*a+k),-length*(1-cos(a))+.012*t*sin(4*a+k))
            curve('cord' if k%3 else 'cane',[coil(j*tau/48) for j in range(48)],.004,True)
            if k in (0,1,2,4):
                a=(2.47,3.039,3.694,0,4.109)[k]
                with pivot(coil(a),(-.07*(k+1),a-pi+U(-.23,.117),U(-.68,.64))):
                    # Split bamboo jaws and wire spring.
                    for s in (-1,1):
                        box(('split','cane','duck3','bar','plank6')[k],(0,s*.005,-.029),(.014,.008,.074),.0015,(s*.083,0,0))
                        box('bamboo',(0,s*.007,-.023),(.014,.005,.013),.001)
                    for j in range(4):
                        ring('zinc',(-.004+.003*j,0,-.026),.008,.008,.0015,pi/2,10)
                    curve('cast',[(-.006,.006,-.023),(-.005,.012,-.036),(.002,.012,-.036)],.0015)
        for j in range(5):
            curve('bottle',[(-.034*cos(a),-.006-.025*sin(a),-.044-j*.005+.005*cos(a)) for a in (i*tau/15 for i in range(15))],.003,True)
        curve('cord',[(0,-.023,-.059),(.032,-.037,-.12),(.048,-.043,-.202),
                      (.037,-.052,-.36),(.061,-.069,-.435)],.0045)
        for j in range(7):
            curve(pick(['split','cord']),[(.06,-.069,-.429),(.058+U(-.009,.01),-.068,-.448),
                 (.065+U(-.012,.016),-.072,-.475+U(-.012,.023))],.0015)
    obs=flush('line and pegs')
    origin(obs,anchor)
    for ob in obs:
        for fr in range(-12,137,5):
            ob.rotation_euler=(.014*sin(.143*fr),-.055*puff(fr-6)+.021*sin(.186*fr),.061*cos(.122*fr+.1))
            ob.keyframe_insert('rotation_euler',frame=fr)


def foot_goods():
    rng.seed(861828)
    z=THRESHOLDS[2]-.001
    # Two reused bottles, one plugged with a twist of paper, by the pier.
    for i,(x,y,m) in enumerate(((1.532,-.275,'ricewine'),(1.61,-.302,'greenglass'))):
        with pivot((x,y,z),(0,0,(-.24,.366)[i])):
            h=.223 if i else .277
            turn(m,ZERO,[(.002,.004),(.028,0),(.034,.003),(.036,.014),(.035,h*.559),
                     (.034,h*.618),(.03,h*.657),(.016,h*.73),(.013,h*.808),(.012,h-.018),
                     (.015,h-.015),(.016,h-.005),(.013,h),(.009,h),(.009,h-.026),(.001,h-.027)],19)
            for dz in (.016,.025,.033):
                turn(m,(0,0,dz),[(.035,-.001),(.0365,0),(.035,.002)],18)
            if i:
                turn('glue',(0,0,h),[(.009,-.011),(.012,.008),(.007,.019),(.002,.019)],8)
                for k in range(8):
                    curve('paper',[(0,0,h+.007),(U(-.013,.013),U(-.013,.013),h+U(.018,.035))],.002)
            else:
                for k in range(19):
                    a=(k-9)*.173
                    with pivot((.036*sin(a),-.036*cos(a),.101+.004*sin(a)),(0,0,a)):
                        tear('paper' if k>3 else 'glue',ZERO,.0068,U(.055,.075),.16)
                        if k>5: tear('dye',(0,-.0005,.017),.0069,.006,.19)
    # Enamel tea mug, crescent chips through the rolled lip.
    with pivot((1.549,-.397,z),(0,0,-.31)):
        turn('enamel',ZERO,[(.002,.002),(.042,0),(.047,.006),(.048,.088),(.05,.091),
              (.05,.096),(.046,.096),(.045,.093),(.044,.011),(.001,.009)],25)
        for j in (.012,.018,.093):
            turn('indigo',(0,0,j),[(.047,-.003),(.051 if j>.09 else .0487,.001),(.047,.004)],23)
        curve('indigo',[(.043,0,.079),(.069,0,.081),(.078,0,.074),(.079,0,.043),(.069,0,.028),(.047,0,.026)],.006)
        for a in (1.33,-.88,.43,.52,.6):
            with pivot((.05*sin(a),-.05*cos(a),.093),(0,0,a)):
                tear('rust',ZERO,.009,U(.003,.021),.45)
        turn('ricewine',(0,0,.035),[(.044,0),(.001,0)],20)
    # A bundle of torn wrapping sheets saved against tomorrow.
    with pivot((.447,-.368,z+.004),(0,0,.058)):
        for j in range(9):
            box(pick(['glue','paper','stone','duck1']),(U(-.015,.017),U(-.008,.002),.007*j),(.257,.14,.009),.001,(0,0,U(-.096,.094)))
        for dx in (-.077,.069):
            for k in (0,.005):
                a=dx+k
                curve('cord',[(a,.067,0),(a,.079,.054),(a,.076,.063),(a-.006,-.067,.063),(a-.008,-.078,.052),(a-.005,-.078,0)],.0025,True)
    # Galvanized water pail, resting bail and uneven chipped rim
    with pivot((.545,-.663,-.001),(0,0,.41)):
        turn('tin',ZERO,[(.003,.003),(.099,.002),(.106,.006),(.106,.018),(.128,.193),(.134,.213),
            (.132,.217),(.127,.218),(.102,.022),(.003,.021)],31)
        for r,dz in [(.108,.019),(.116,.078),(.119,.102),(.134,.215)]:
            turn('zinc',(0,0,dz),[(r-.004,-.005),(r,0),(r-.001,.004),(r-.006,.005)],29)
        turn('dew',(0,0,.135),[(.117,.001),(.001,0)],24)
        for side in (-1,1):
            ring('cast',(side*.131,0,.186),.021,.024,.004,pi/2)
            with pivot((side*.127,0,.183),(0,0,side*pi/2)):
                box('zinc',ZERO,(.039,.008,.056),.002)
                bolt((0,-.004,0),.008,'rust')
        curve('rust',[(.147*cos(a),-.133*sin(a),.199-.071*sin(a)) for a in [pi*i/24 for i in range(25)]],.004)
        curve('bar',[(-.057,-.127,.13),(0,-.134,.128),(.057,-.127,.13)],.011)
        # A checked rag straddles the rim. Raised warp lines follow its folds.
        v,f,m=[],[],[]
        for j in range(21):
            u=j/20
            for k,(r,h) in enumerate(((.089,.137),(.114,.182),(.12,.214),(.128,.223),(.139,.222),(.144,.199),(.137,.15),(.128,.1),(.127,.074))):
                a=-.73+u*1.15+.049*sin(k*.65+u*4)
                radius=r+.004*sin(22*u-.6*k)+.006*cos(31*u)
                v.append((radius*sin(a),-radius*cos(a),h+.004*cos(u*24+k)+(.027*u+.011*sin(u*6))*max(0,(k-5)/3)))
                if j and k:
                    q=len(v)-1
                    f.append((q-10,q-1,q,q-9))
                    m.append('duck1' if k==7 or j in (3,5,16) else 'duck3' if j in (4,17) else 'plank8')
        mesh(m,v,f,smooth=True)
    # A mandarin rolled against the basket, rind, leaf litter and a spent cap.
    with pivot((1.493,-1.104,.037),(.59,.91,-.1)):
        citrus(.041)
    with pivot((1.565,-.922,.003),(.04,.02,.89)):
        turn('oxide',ZERO,[(.016,.007),(.015,.001),(.001,.001)],16)
        for j in range(16):
            a=j*pi/8
            curve('zinc',[(.015*cos(a),.015*sin(a),0),(.0167*cos(a),.0167*sin(a),.007)],.0015)
    for k in range(15):
        x,y=pick([(1.528,-.70),(1.435,-1.175),(.791,-1.162)])
        x+=U(-.062,.083)
        y+=U(-.082,.062)
        with pivot((x,y,.0032),(0,0,U(-pi,pi))):
            v,f=[],[]
            l=U(.039,.094)
            for j in range(7):
                t=j/6
                for s in (-1,0,1):
                    v.append((t*l,.016*sin(pi*t)*s+.011*t*t,.003*sin(pi*t)*(1-abs(s))+.009*t**4))
                    if s!=-1 and j:
                        q=len(v)-1
                        f.append((q-4,q-1,q,q-3))
            mesh(pick(['drytip','leaf','rind','limeleaf','bay']),v,f,smooth=True)
            curve('straw',[(l*.6,.004,.003),(0,0,0),(-.017,.003,.002)],.0015)
    flush('wrapping paper pail and tea break')
    with pivot((1.556,-.47,.152)):
        for k in range(117):
            x=U(-.185,.038)
            depth=U(.001,.021)
            y=-.0003-k*.00001
            dz=U(-.128,.015)
            tear(pick(['soot','moss','cement','moss','stone']),(x,y,dz),U(.003,.021),depth,.53)
            if k%11==0: streaks(x,y,dz,.043,.012,'moss',3)
    for j in range(17):
        with pivot((U(1.477,1.611),-.186-j*.00002,U(.525,.591)),(0,U(-.79,.67),0)):
            tear(pick(['moss','soot','cement']),ZERO,U(.005,.022),U(.007,.029),.69)
            streaks(0,-.00017,0,.049,.026,'soot',4)
    flush('moss on the nosing')

def build():
    global col,M,T,data,wires
    rng.seed(SEED)
    M,data,wires={},{},{}
    T=Matrix.Identity(4)
    with base.package('WEST') as col:
        materials()
        dial_finish()
        weather()
        for i,(a,b) in enumerate(BAYS):
            w=b-a
            with pivot(((a+b)/2,base.WALL_Y,base.ROAD_Z)):
                structure(i,w)
                upper(i,w)
                flush('building%d'%i)
                shutters(i,w)
                bars(i,w)
                flush('folding doors%d'%i)
                lip,z=awning(i,w)
                flush('rain hood%d'%i)
                valance(i,w,lip,z)
                hood_detail(i,w,lip,z)
                fittings(i,w)
                market(i)
                terrace(i,w)
                prior=rng.getstate()
                rooflines(i,w)
                if i==0:
                    cane_dealer(w)
                elif i==1:
                    pickle_dealer(w)
                else:
                    steelyard()
                    upstairs_things()
                    masonry_wear()
                    with pipe_rake(): downpipe_wet(w)
                    provision_net()
                    paper_corner(w)
                    braid(T.inverted()@plait_hook)
                    service_pier(w)
                    foot_goods()
                    pier_finish(w)
                    parapet_finish()
                    line_and_pegs()
                old_seepage(i,w)
                if i==2: step_finish()
                rng.setstate(prior)
