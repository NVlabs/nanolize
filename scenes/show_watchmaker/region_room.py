"""Le seuil et le mur des fournitures. All dimensions in m.
Each assembly uses a batch of world-space vertices. The shader grain follows
the run of the boards, so keep untransformed meshes at the world origin.
S1 door detail lives in jamb_details, door_chain, hinge_mortises and coat.
For the east wall start with cabinet, pinboard, and apron. The handset sits
on the surface height returned by the last register in books. A draught
moves the apron, loose papers, chain, wire tools and the drawer tag.
All motion is stored as keyframes. The four contact prints and the drill
swatch are packed. The later fittings (from bell_contact on) include the
loose papers, the key ring and the calendar.
"""
import math, random
from math import pi, tau, sin, cos
import bpy
from mathutils import Vector, Euler
import base
import craft

# Main counts and random streams. The desk and pinboard re-seed separately
# so a change to the number of boards or scars leaves the still life intact.
SEED = 31764
ROWS, PATCHES, NAIL_STAINS, PRINTS, SCRAPS = 39, 3, 42, 13, 86
DRAWER_ROWS=(5,4,4)
PARCEL_STACKS=(3,3,4,2)
SEED_COUNTER, SEED_WALL, SEED_MAIL = SEED+21, SEED+23, SEED+34
SEED_NAILS, SEED_LEDGER = SEED+317, SEED+543
SWING_ARCS, CLIPS, CONDUITS, PORCELAIN = 3, 37, 12, 5
HINGES, DOOR_PANELS, BRUSHES, POLISH = 6, 6, 3, 7
DRAWERS, BOOKS, PACKAGES, TINS, BASKETS = sum(DRAWER_ROWS), 14, sum(PARCEL_STACKS), 17, 3
DRAWINGS, NOTICES, TOOLS, HOOKS, NEWS = 4, 21, 9, 9, 5
# Survey. TOP in this module is the top of the lower EAST counter.
L,R,F,B = base.ROOM_XY
Z,H = base.FLOOR,base.CEILING
Y,(J,K),T = base.DOOR_Y,base.DOOR_X,base.DOOR_TOP
E,_,S,N = base.EAST_XY
DIV = base.WINDOW_XY[0]
TOP = .864
V = Vector
rng = random.Random(SEED)
u, pick = rng.uniform, rng.choice
M = {}
C = None

def obj(name, data):
    ob=bpy.data.objects.new('ROOM_'+name,data)
    C.objects.link(ob)
    return ob

def finish_mesh(name, verts, faces, mats, ids=None, smooth=None):
    me=bpy.data.meshes.new('ROOM_'+name)
    me.from_pydata(verts,[],faces)
    for m in mats: me.materials.append(M[m])
    if ids: me.polygons.foreach_set('material_index',ids)
    if smooth: me.polygons.foreach_set('use_smooth',smooth)
    me.update()
    return obj(name,me)

class Batch:
    """Static parts with shared materials. done() returns the linked object."""
    def __init__(self,name):
        self.name=name
        self.v,self.f,self.m,self.i,self.s=[],[],{},[],[]
    def add(self,vs,fs,m,sm=False):
        a=len(self.v)
        self.v.extend(vs)
        self.f.extend(tuple(a+i for i in f) for f in fs)
        self.i.extend([self.m.setdefault(m,len(self.m))]*len(fs))
        self.s.extend(sm if isinstance(sm,list) else [sm]*len(fs))
    def done(self):
        return finish_mesh(self.name,self.v,self.f,self.m,self.i,self.s)
    def box(self,x,y,z,w,d,h,m,b=0,r=0):
        # 3 way mitre at each corner. 26 faces for a single chamfer.
        a=(w*.5,d*.5,h*.5)
        p=(x,y,z)
        b=min(b,min(a)*.82)
        rot=Euler(r if isinstance(r,tuple) else (0,0,r)).to_matrix() if r else None
        vs=[]
        for corner in range(8):
            for ax in range(3 if b else 1):
                q=tuple((1 if corner & (1<<i) else -1)*(a[i]-(b if i!=ax else 0)) for i in range(3))
                if rot: q=rot@V(q)
                vs.append(tuple(q[i]+p[i] for i in range(3)))
        self.add(vs,CHAMFER if b else CUBE,m)
    def turned(self,p,profile,m,n=16,axis=(0,0,1),cap=True):
        # profile of (height, radius) along given axis
        q=V(axis).to_track_quat('Z','Y')
        p=V(p)
        vs=[p+q@V((r*cos(tau*i/n),r*sin(tau*i/n),h)) for h,r in profile for i in range(n)]
        fs=quads(n,len(profile))
        sm=[True]*len(fs)
        if cap:
            fs.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
            sm.extend([False,False])
        self.add(vs,fs,m,sm)
    def rod(self,a,b,r,m,n=10,r1=None):
        v=V(b)-V(a)
        self.turned(a,[(0,r),(v.length,r if r1 is None else r1)],m,n,v)
    def tube(self,path,r,m,n=7,closed=False):
        pv=list(map(V,path))
        vs=[]
        for i,p in enumerate(pv):
            v=(pv[(i+1)%len(pv) if closed else min(i+1,len(pv)-1)]-pv[i-1 if i or closed else 0]).normalized()
            if not i: a=v.orthogonal().normalized()
            else: a=(a-v.dot(a)*v).normalized()
            b=v.cross(a)
            vs.extend(p+r*(a*cos(tau*j/n)+b*sin(tau*j/n)) for j in range(n))
        self.add(vs,quads(n,len(pv),closed),m,True)
    def blob(self,p,w,d,m,n=12,r=0,jit=.27):
        x,y,z=p
        vs=[]
        for i in range(n):
            a=tau*i/n
            l=u(1-jit,1+jit)
            t,s=l*w*cos(a),l*d*sin(a)
            vs.append((x+t*cos(r)-s*sin(r),y+t*sin(r)+s*cos(r),z))
        self.add(vs,[tuple(range(n))],m)

def quads(n,rows,loop=False):
    return [(i*n+j,i*n+(j+1)%n,(i+1)%rows*n+(j+1)%n,(i+1)%rows*n+j) for i in range(rows if loop else rows-1) for j in range(n)]

def box_faces():
    fs,cf=[],[]
    for i in range(3):
        j,k=(i+1)%3,(i+2)%3
        for s in (0,1<<i):
            f=[s,s+(1<<j),s+(1<<j)+(1<<k),s+(1<<k)]
            if not s: f.reverse()
            fs.append(f)
            cf.append([p*3+i for p in f])
            for p,t in zip(f,f[1:]+f[:1]):
                if (p^t)==(1<<k): cf.append([t*3+i,p*3+i,p*3+j,t*3+j])
    for i in range(8):
        cf.append([i*3+j for j in ((0,1,2) if i.bit_count()%2 else (2,1,0))])
    return fs,cf
CUBE,CHAMFER=box_faces()

def shade(key,c,rough=.5,metal=0,scale=None,relief=.0003,contrast=.52,grime=0):
    ma=M[key]=bpy.data.materials.new('ROOM_'+key)
    p=craft.principled(ma)
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if scale:
        nt=ma.node_tree
        tc=nt.nodes.new('ShaderNodeTexCoord')
        mp=nt.nodes.new('ShaderNodeVectorMath')
        mp.operation='MULTIPLY'
        nt.links.new(tc.outputs['Object'],mp.inputs[0])
        mp.inputs[1].default_value=scale
        a=craft._noise(nt,1,4,coords=mp.outputs[0],rough=.61)
        a.inputs['Distortion'].default_value=.27
        b=craft._noise(nt,5.8,2,coords=mp.outputs[0])
        fac=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',a.outputs[0],.72),craft._math(nt,'MULTIPLY',b.outputs[0],.28))
        fac=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',fac,.5),3.8)
        fac=craft._math(nt,'ADD',fac,.5,True)
        rgb=craft._mix_color(nt,fac,tuple(i*(1-contrast) for i in c),tuple(i*(1+contrast*.94) for i in c))
        nt.links.new(rgb,p.inputs['Base Color'])
        nt.links.new(craft._math(nt,'SUBTRACT',rough+.135,craft._math(nt,'MULTIPLY',fac,.27)),p.inputs['Roughness'])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.43
        bump.inputs['Distance'].default_value=relief
        nt.links.new(b.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])
    if grime: craft.grime(ma,amount=grime,height=.56)
    return p

def palette():
    shade('laiton_mat',(.556,.328,.103),.423,.445,(91,112,81),.00049,.661)
    glaze=shade('bleu_email',(.048,.198,.232),.252,.074,(57,71,77),.00012,.391)
    glaze.inputs['Coat Weight'].default_value=.582
    glaze.inputs['Coat Roughness'].default_value=.122
    shade('silvered',(.613,.582,.531),.358,.491,(77,113,86),.00037,.341)
    shade('cuivre_mat',(.601,.202,.09),.381,.546,(96,43,52),.00041,.512)
    shade('limestone',(.46,.391,.299),.8,0,(5,5,3),.003,.29,.62)
    shade('distemper',(.53,.475,.39),.77,0,(9,9,8),.002,.29)
    # Brushed down on edges and on moving hardware, against old blackened brass.
    shade('serrure',(.492,.264,.095),.307,.708,(33,72,38),.00038,.724)
    shade('ormolu',(.666,.416,.162),.302,.622,(57,76,81),.00013,.369)
    shade('nickelage',(.631,.591,.468),.265,.627,(39,77,64),.00011,.289)
    shade('jaune',(.536,.292,.112),.523,.024,(288,194,49),.00027,.471)
    shade('vertgris',(.115,.178,.116),.611,.374,(84,71,68),.00038,.721)
    shade('pitch',(.024,.017,.014),.62)
    timber('walnut',(.144,.067,.033),False,.39)
    timber('oak',(.239,.121,.055),False,.413)
    timber('moulding',(.123,.055,.028),True,.387,True)
    timber('rubbed',(.227,.123,.066),True,.414,True)
    shade('flax',(.58,.446,.26),.75,0,(56,39,57),.0004,.344)
    shade('brass',(.516,.312,.115),.35,.83,(53,64,31),.00024,.72)
    shade('bronze',(.218,.097,.04),.38,.77,(20,21,25),.0005,.77)
    shade('iron',(.086,.078,.072),.43,.66,(53,36,19),.0005,.78)
    shade('steel',(.44,.427,.38),.29,.85,(91,91,31),.00021,.52)
    shade('rust',(.111,.046,.02),.69)
    for i,v in enumerate([.76,.82,.91,.96,1,1.05,1.12,1.21]):
        shade('fir'+str(i),(.232*v,.132*v,.074*v),.442,0,(48+i,3.1+i*.17,70),.0011,.57)

def plaster():
    b=Batch('Limewash')
    for x in (L-.063,R+.063): b.box(x,(F+1.22)/2,H/2-.041,.126,1.22-F,H+.082,'limestone')
    b.box((L+DIV)/2,(B+1.22)/2,H/2-.041,DIV-L,1.22-B,H+.082,'limestone')
    b.box((L+R)/2,(F+B)/2,H+.06,R-L,B-F,.12,'distemper')
    for a,c in ((L,J-.073),(K+.073,R)):
        b.box((a+c)/2,Y,T/2,c-a,.123,T,'limestone')
    b.box((L+R)/2,Y,(T+H)*.5,R-L,.123,H-T,'limestone')
    b.box((L+R)/2,Y+.062,(T+H)*.5,R-L,.003,H-T,'distemper')
    b.box((DIV+R)/2,B-.006,-.0311,R-DIV,.012,.062,'pitch')
    b.box((L+R)/2,(F+B)/2,-.084,R-L,B-F,.086,'pitch')
    b.done()

def floorboards():
    from mathutils.geometry import tessellate_polygon
    b=Batch('Parquet')
    d=(R-L)/ROWS
    # Recessed, square-shanked nails, not decals. Triangulate only the show face.
    rd=random.Random(SEED_NAILS)
    stained=set(rd.sample(range(6*ROWS),NAIL_STAINS))
    n=0
    for i in range(ROWS):
        x=L+(i+.5)*d
        cuts=[F,u(-2.76,-1.75),u(-1.03,.44),B]
        sections=list(zip(cuts,cuts[1:]))
        # Flush oak saddle cuts across full plank widths, including under the jambs.
        if x+d/2>J and x-d/2<K:
            sections[:2]=[(F,Y-.103),(Y+.103,cuts[2])]
        for a,c in sections:
            w=d-u(.0014,.0032)
            m='fir'+str(rng.randrange(8))
            e=u(.00096,.00184)
            b.box(x,(a+c)/2,-.021,w,c-a-.002,.042,m,e)
            top=b.f.pop(-11)
            assert all(abs(b.v[idx][2]) < 1.e-8 for idx in top)
            b.i.pop(-11)
            b.s.pop(-11)
            loops=[[V(b.v[k][:2]) for k in top]]
            for y in (a+.025,c-.025):
                xx=x+rd.uniform(-.022,.022)
                yy=y+rd.uniform(-.006,.006)
                r=rd.uniform(.0042,.0056)
                turn=rd.uniform(-.267,.336)
                rim=[V((xx+r*cos(turn-tau*j/8),yy+r*sin(turn-tau*j/8))) for j in range(8)]
                loops.append(rim)
                mat=pick(['iron','bronze','pitch'])
                vs=[(q.x,q.y,0.) for q in rim]+[(xx+(q.x-xx)*.831,yy+(q.y-yy)*.832,-.00077) for q in rim]
                b.add(vs,quads(8,2),'rust' if n in stained else 'pitch')
                b.add(vs[8:],[tuple(reversed(range(8)))],mat)
                if n in stained:
                    vs=[(q.x,q.y,.000012) for q in rim]
                    vs+=[(xx+(q.x-xx)*rd.uniform(1.12,1.75),yy+(q.y-yy)*rd.uniform(1.39,2.814),.000012) for q in rim]
                    b.add(vs,quads(8,2),'rust')
                n+=1
            xy=[(p.x,p.y,0.) for g in loops for p in g]
            faces=[]
            for k,l,t in tessellate_polygon(loops):
                A,D,G=V(xy[k]),V(xy[l]),V(xy[t])
                faces.append((k,l,t) if (D-A).cross(G-A).z>0 else (k,t,l))
            b.add(xy,faces,m)
    b.done()

def doorway():
    b=Batch('Seuil')
    for x,side in ((J,-1),(K,1)):
        b.box(x+side*.052,Y,T/2,.052,.172,T,'moulding',.003)
        for face in (-1,1):
            for offset,dep,w,d,m in [(.081,.079,.118,.031,'moulding'),(.033,.095,.015,.018,'rubbed'),(.124,.096,.029,.022,'moulding'),(.143,.091,.014,.019,'walnut')]:
                b.box(x+side*offset,Y+face*dep,T*.5,w,d,T,m,.004)
    b.box((J+K)/2,Y,T+.061,K-J+.29,.19,.122,'walnut',.005)
    pitch=(R-L)/ROWS
    j=L+pitch*math.floor((J-L)/pitch)
    k=L+pitch*math.ceil((K-L)/pitch)
    b.box((j+k)*.5,Y,-.018,k-j-.001,.166,.036,'oak',.001)
    for side in (-1,1):
        b.box((j+k)*.5,Y+side*.093,-.004,k-j-.001,.019,.008,'brass',.00091)
        for i in range(9):
            xx=J+.053+i*(K-J-.106)/8
            b.rod((xx,Y+side*.093,-.003),(xx,Y+side*.093,.000015),.0031,'bronze',10)
    for face in (-1,1):
        for z,h,m in [(.023,.023,'oak'),(.088,.031,'moulding'),(.14,.044,'walnut')]:
            b.box((J+K)/2,Y+face*.101,T+z,K-J+.32,.048,h,m,.006)
    for a,c in ((L,J-.144),(K+.144,R)):
        for face in (-1,1): b.box((a+c)/2,Y+face*.076,.08,c-a,.036,.16,'walnut',.004)
    for x in (L+.017,R-.017):
        b.box(x,(F+Y-.09)*.5,.081,.034,Y-.09-F,.162,'walnut',.005)
    for z,d in ((.08,.042),(.158,.053),(H-.134,.047),(H-.077,.077),(H-.024,.132)):
        b.box(R-d/2,(S+N)*.5,z,d,N-S,.155 if z<.1 else .041,'walnut',.006)
    b.done()

def cabinet():
    b=Batch('Comptoir')
    b.box(1.929,-.398,.443,.52,1.759,.735,'moulding',.003)
    b.box(1.887,-.394,TOP-.026,.657,1.83,.052,'oak',.004)
    b.box(1.601,-.394,TOP-.062,.039,1.79,.029,'walnut',.005)
    b.box(2.216,-.441,1.646,.056,1.82,1.134,'walnut',.004)
    b.done()

def build():
    """Build into one independent collection. build.py retires the proxies."""
    global C
    M.clear()
    C=bpy.data.collections.new('ROOM')
    bpy.context.scene.collection.children.link(C)
    rng.seed(SEED)
    palette()
    extras()
    fabrics()
    plaster()
    floorboards()
    doorway()
    leaves()
    jamb_details()
    door_chain()
    scars()
    # The counter stays clear of the island, even at full drawer extension.
    rng.seed(SEED_COUNTER)
    cabinet()
    drawers()
    books()
    parcels()
    bottles()
    hook_rails()
    # Furniture, paper, and cloth are independent of the door side.
    rng.seed(SEED_WALL)
    pinboard()
    apron()
    coat()
    rag()
    electrics()
    wall_tools()
    umbrella()
    shoe_kit()
    baskets()
    newspapers()
    wear()
    scraps()
    # Fine foreground and counter dressing are built last.
    unanswered()
    left_in_lock()
    countertop_wear()
    packing_corner()
    fob()
    chips()
    hinge_mortises()
    bell_contact()
    stamp_and_change()
    board_history()
    spares_rail()
    seepage()
    corners()
    brush_tin()
    swarf()

def extras():
    shade('aerogramme',(.324,.504,.549),.78,0,(21,31,34),.00038,.26)
    shade('paille',(.658,.423,.162),.78,0,(21,41,24),.00024,.29)
    shade('buvard',(.664,.239,.202),.81,0,(29,39,21),.00027,.32)
    shade('rouille',(.346,.166,.083),.79,0,(48,58,61),.00019,.47)
    shade('milk',(.77,.718,.562),.28,0,(44,34,49),.00012,.18)
    shade('copper',(.542,.221,.088),.284,.78,(56,8,27),.0004,.51)
    shade('ink',(.036,.036,.048),.75)
    shade('oxblood',(.214,.043,.029),.425,0,(22,9,26),.00071,.76)
    shade('bottle',(.047,.111,.08),.453,0,(16,16,16),.00052,.54)
    shade('ultramarine',(.054,.114,.163),.477,0,(15,15,16),.00053,.66)
    shade('leather',(.249,.119,.059),.387,0,(14,9,21),.00073,.74)
    shade('denim',(.111,.181,.227),.713,0,(29,15,28),.00053,.42)
    shade('canvas',(.391,.31,.183),.768,0,(23,29,15),.00065,.47)
    shade('garnet',(.506,.062,.036),.36,.07)
    shade('slate',(.207,.19,.162),.75)
    shade('jute',(.342,.181,.07),.82,0,(53,38,47),.001,.67)
    shade('cord',(.694,.565,.334),.71)
    shade('kraft',(.436,.252,.12),.79,0,(36,30,42),.00054,.57)
    shade('paper',(.704,.584,.397),.79,0,(25,25,25),.00036,.205)
    shade('aged',(.534,.407,.251),.84,0,(21,27,16),.00048,.271)
    shade('rose',(.594,.327,.264),.81,0,(22,25,20),.00045,.43)
    shade('celadon',(.28,.432,.361),.76,0,(26,21,27),.00041,.37)
    shade('cork',(.214,.104,.051),.77,0,(64,108,75),.0011,.7)
    shade('sap',(.141,.099,.046),.505,0,(23,32,25),.0004,.71)
    shade('water',(.054,.034,.023),.091,.065,(13,12,6),.00024,.32)
    for k,c in [('amber',(.194,.053,.011)),('green',(.032,.148,.117)),('violet',(.045,.055,.184))]:
        p=shade(k,c,.146,.077,(13,7,12),.0002,.68)
        p.inputs['Coat Weight'].default_value=.73
        p.inputs['Coat Roughness'].default_value=.078
        p.inputs['Transmission Weight'].default_value=.22
    shade('worn',(.304,.173,.085),.504,0,(36,12,24),.00034,.54)

def label(txt,p,size,m='ink',rot=(pi/2,0,-pi/2),shear=0,align='CENTER'):
    cr=bpy.data.curves.new('ROOM_type_'+txt,'FONT')
    cr.body=txt
    cr.size=size
    cr.align_x=align
    cr.align_y='CENTER'
    cr.shear=shear
    cr.resolution_u=2
    cr.materials.append(M[m])
    ob=obj('Encre_'+txt,cr)
    ob.location=p
    ob.rotation_euler=rot
    return ob

def slotted(b,p,r,m='brass',axis=(-1,0,0),n=12):
    v=V(axis)
    p=V(p)
    h=r*.35
    b.turned(p,[(-h,r),(0,r),(h*.72,r*.85),(h,r*.69)],m,n,axis)
    a=v.orthogonal().normalized()
    t=u(0,pi)
    x=a*cos(t)+v.cross(a)*sin(t)
    b.rod(p+v*h-x*.74*r,p+v*h+x*.74*r,.115*r,'pitch',5)

def drawers():
    b=Batch('Tiroirs')
    for x in (1.692,2.148):
        for y in (-1.208,.423):
            b.box(x,y,.065,.08,.084,.13,'moulding',.005)
            b.box(x,y,.024,.092,.092,.046,'iron',.004)
    for z,h,d,m in [(.086,.041,.565,'walnut'),(.119,.026,.54,'oak'),(.146,.032,.54,'walnut'),(.765,.06,.55,'walnut')]:
        b.box(1.917,-.395,z,d,1.757,h,m,.0035)
    ys=[.486,-.048,-.682,-1.274]
    for y in ys:
        b.box(1.652,y,.464,.068,.032,.692,'moulding',.002)
    b.done()
    b=Batch('Fiches')
    num=0
    legends=['AXES','BAGUES','PIERRES','CHAÎNES','FILS','BOÎTES','OUTILS','CLÉS','LAITON','PIEDS','AIGUILLES','VIS','DIVERS']
    for a,c,t in zip(ys,ys[1:],DRAWER_ROWS):
        d=a-c-.041
        y=(a+c)/2
        h=.585/t
        for k in range(t):
            z=.75-h*(k+.5)
            dx={1:.085,4:.011,5:.031,6:.115,9:.018,12:.001}.get(num,u(0,.008))
            x=1.625-dx
            m=pick(['oak','walnut','oak','walnut','leather']) if num!=3 else 'bottle'
            if num==5:
                b.box(x+.18,y,z-.046,.311,d-.019,.017,'walnut',.002)
                for sign in [-1,1]:
                    b.box(x+.14,y+sign*(d*.5-.016),z,.273,.025,h*.732,'oak',.002)
            if dx>.04 or num==12:
                b.box(x+.183,y,z-.034,.315,d-.014,.018,'walnut',.002)
                for side in (-1,1): b.box(x+.162,y+side*(d*.5-.015),z,.292,.024,h*.68,'oak',.002)
                for j in range(4):
                    b.box(x+u(.086,.142),y+u(-.07,.07),z+j*.006,.137,u(.106,.23),.007,pick(['aged','flax','paper','kraft']),.001,u(-.4,.4))
            b.box(x+.018,y,z,.036,d,h-.007,m,.0028)
            b.box(x-.002,y,z,.008,d-.032,h-.035,m,.002)
            if num in (0,2,4,5,8,11):
                # cast cup handle, lip projects from face
                b.box(x-.01,y,z-.012,.012,.114,.037,'bronze',.003)
                vs=[]
                for j in range(15):
                    q=j*pi/14
                    for k2 in range(6):
                        t2=k2*pi/10
                        vs.append((x-.014-.038*sin(t2)*sin(q),y+.05*cos(q),z-.023+.031*sin(q)*cos(t2)))
                b.add(vs,[(j*6+k2,j*6+k2+1,j*6+k2+7,j*6+k2+6) for j in range(14) for k2 in range(5)],'brass',True)
                for s in (-1,1): slotted(b,(x-.017,y+.052*s,z-.011),.0044)
            elif num in (3,7):
                for s in (-1,1): b.rod((x-.006,y+s*.041,z),(x-.009,y+s*.041,z),.006,'pitch')
            elif num in (1,9):
                b.tube([(x-.002-.033*sin(pi*j/12),y-.052*cos(pi*j/12),z-.019*sin(pi*j/12)) for j in range(13)],.006,'steel',9)
                for s in (-1,1):
                    b.rod((x-.005,y+s*.052,z),(x-.014,y+s*.052,z),.014,'steel')
            else:
                knob=pick(['rubbed','milk','iron'])
                if num==6:
                    # A smaller enamel knob retrofitted over the old screw holes.
                    p=(x-.006,y,z)
                    axis=(-1,0,0)
                    b.turned(p,[(0,.026),(.004,.027),(.006,.026),(.008,.022),(.009,.016),(.011,.011),(.031,.009)],'ormolu',23,axis)
                    b.turned(p,[(.016,.012),(.022,.014),(.029,.022),(.039,.025),(.047,.022),(.05,.016),(.051,.011)],'bleu_email',26,axis)
                    for a,rr in [(.042,.0245),(.046,.0224),(.049,.0184)]:
                        b.turned(p,[(a,rr),(a+.0019,rr-.001)],'milk',24,axis,False)
                    b.rod((x-.054,y,z),(x-.059,y,z),.007,'ormolu',14)
                    b.rod((x-.059,y-.004,z-.003),(x-.059,y+.004,z+.003),.00091,'pitch',5)
                else:
                    b.turned((x-.004,y,z),[(0,.026),(.01,.025),(.015,.012),(.029,.012),(.039,.021),(.05,.022),(.055,.009)],knob,16,(-1,0,0))
            if num not in (3,7,10):
                y1=y+d*.295
                b.box(x-.009,y1,z+.009,.008,.124,.052,'brass' if num%4 else 'steel',.002)
                stock=pick(['flax','paper','aged'])
                angle=u(-.06,.04)
                stock={5:'aerogramme',6:'paille',9:'aged',11:'rose'}.get(num,stock)
                angle={5:-.077,6:.046,9:.092,11:-.069}.get(num,angle)
                b.box(x-.0135,y1,z+.009,.0017,.101,.037,stock,0,(angle,0,0))
                ee=Euler((pi/2,0,-pi/2))
                ee.rotate_axis('Z',-angle)
                shear=u(-.12,.12)
                label(legends[num] if num!=9 else 'Pieds',(x-.015,y1,z+.01),.0185 if num!=9 else .023,'ink',ee,.263 if num in (6,9) else shear)
            drawer_wear(b,num,x,y,z,h,d)
            if num in (5,6,7,8,9,10,11):retrofitted(b,num,x,y,z,h,d)
            num+=1
    b.done()

def books():
    b=Batch('Registres')
    colours=['ultramarine','bottle','oxblood','leather','canvas','walnut','denim']
    y=-.848
    weather=random.Random(SEED_LEDGER)
    for i in range(8):
        first=len(b.v)
        words=[]
        d=u(.037,.064)
        y+=d*.5
        h=u(.19,.317)
        w=u(.17,.23)
        x=u(1.815,1.85)
        m=pick(colours)
        if m in ('walnut','oak'): m='oxblood' if i%2 else 'leather'
        # Gather two registers around a leaning file and a stretched cloth hinge.
        if i==4: m='bottle'
        if i==5: m='canvas'
        if i==3: m='oxblood'
        if i==2: m='denim'
        b.box(x,y,TOP+h/2,w,d-.006,h-.006,'aged',.0012)
        for s in (-1,1): b.box(x,y+s*(d-.004)*.5,TOP+h*.5,w+.018,.004,h,m,.0013)
        xx=x-w*.5
        b.box(xx-.008,y,TOP+h*.5,.019,d,h,m,.006)
        for f in ([.044,.074,.132,.75,.776,.938] if i%2 else [.041,.111,.792,.831,.948]):
            b.box(xx-.017,y,TOP+h*f,.004,d-.005,.004,'brass' if i%4!=2 else 'flax',.001)
        if i%3:
            lp=TOP+h*[.61,.612,.57,.63,.606,.605,.635,.612][i]
            aa=[.01,-.036,.079,.036,-.048,.097,0,-.082][i]
            lh=.061 if i in (5,7) else .047
            stock={1:'aged',2:'rose',4:'paper',5:'celadon',7:'paper'}[i]
            b.box(xx-.019,y,lp,.003,d-.008,lh,stock,.0006,(aa,0,0))
            for sign in (-1,1):
                b.box(xx-.02061,y-sign*sin(aa)*(lh*.5-.004),lp+sign*cos(aa)*(lh*.5-.004),.00018,d-.011,.0011,'oxblood',0,(aa,0,0))
            e=Euler((pi/2,-pi/2,-pi/2))
            e.rotate_axis('Z',aa)
            words.append(label(str(1955+i),(xx-.02085,y,lp),.014 if lh>.05 else .012,'ink',e,.202 if i in (5,7) else 0))
        elif i==3:
            b.box(xx-.0196,y,TOP+h*.627,.0029,d*.777,.089,'leather',.00074)
            words.append(label('ACHATS',(xx-.0213,y,TOP+h*.626),.015,'flax',(pi/2,-pi/2,-pi/2)))
        # Author's mark and hand-tooled panels, little glints on the flyleaf
        x1=xx-.0189
        for q in (-.326,.326):
            b.box(x1,y+q*d,TOP+.316*h,.001,d*.031,.292*h,'bronze')
        for q in (.17,.46):
            b.box(x1,y,TOP+q*h,.001,d*.682,.0011,'brass')
        for q in (-1,1):
            b.box(x1,y,TOP+.315*h,.0013,d*.341,.00152,'brass',0,(q*.623,0,0))
        if i==6:
            b.box(x1,y,TOP+.612*h,.0011,d-.01,.087,'oxblood',.00045)
            words.append(label('VENTES',(x1-.001,y,TOP+.622*h),.014,'flax',(pi/2,-pi/2,-pi/2)))
        for k in range(9):
            x2=x+weather.uniform(-.32,.355)*w
            b.box(x2,y+weather.uniform(-.36,.36)*d,TOP+h-.00277,.24*w,.00071,.00081,'sap',0,weather.uniform(-.035,.035))
        for k in range(11):
            yy=y+weather.choice([-.37,.37])*d
            zz=TOP+weather.uniform(.01,.986)*h
            b.add([(x1,yy,zz),(x1,yy+.0029,zz+.0061),(x1,yy+.0017,zz-.0041)],[(0,1,2)],weather.choice(['canvas','leather','pitch']))
        spine_repairs(b,i,x1,y,TOP,h,d)
        # Rotate type, covers, tooling and page blocks around the same point
        # on the foot, each book bearing against the one to its right.
        angle=[0,0,0,0,.109,.106,.099,.091][i]
        off=[0,0,0,0,.027,.027,.029,.03][i]
        pivot=V((0,y-d*.5,TOP))
        shift=V(([-.013,.008,-.009,.004,-.006,-.02,.009,-.006][i],off,0))
        rot=Euler((angle,0,0)).to_matrix()
        def lean(p): return pivot+shift+rot@(V(p)-pivot)
        b.v[first:]=[lean(p) for p in b.v[first:]]
        for w0 in words:
            w0.location=lean(w0.location)
            w0.rotation_euler=(rot@w0.rotation_euler.to_matrix()).to_euler()
        y+=d*.5+.001
    z=TOP
    for i in range(BOOKS-8):
        d=u(.22,.29)
        w=u(.159,.209)
        h=u(.017,.043)
        x,y=u(1.743,1.799),u(-.233,-.198)
        a=u(-.19,.24)
        m=pick(colours)
        b.box(x,y,z+h/2,w,d,h-.005,'flax',.0013,a)
        for q in (.002,h-.002): b.box(x,y,z+q,w+.014,d+.013,.004,m,.0012,a)
        b.box(x-w*.5*cos(a),y-w*.5*sin(a),z+h/2,.018,d+.011,h,m,.004,a)
        for f in (-.44,-.38,.32,.42):
            b.box(x-(w*.5+.008)*cos(a)-f*d*sin(a),y-(w*.5+.008)*sin(a)+f*d*cos(a),z+h*.5,.005,.003,h-.003,'brass',.0009,a)
        # The register beneath the phone bears several generations of notes
        def local(q,t,k):
            return (x+q*cos(a)-t*sin(a),y+q*sin(a)+t*cos(a),z+k)
        if i not in (1,3,5):
            label(['JOURNAL','RETRAIT','FRAIS','COMPTES','DEVIS','ETUDE'][i],local(-w*.5-.0097,0,h*.52),.0135,'brass',(pi/2,0,a-pi/2))
        for j in range(14):
            b.box(*local(weather.uniform(-.21,.21)*w,-.502*d,weather.uniform(.16,.84)*h),w*weather.uniform(.21,.57),.00083,.00072,weather.choice(['kraft','paper','aged']),0,a)
        if i in (1,2,4):
            f={1:.217,2:-.199,4:.079}[i]
            r={1:.038,2:.061,4:.029}[i]
            m2=['flax','rose','celadon','aged','paper'][i]
            b.box(*local(-w*.5-.006,d*f,h-.0003),r+.037,.049,.001,m2,0,a+.09)
            for k2 in range(4):
                pp=local(-w*.5-.027-.004*k2,d*f,h+.00034)
                b.box(*pp,.00092,.02+.0023*k2,.0007,'slate',0,a+.09)
        # Fore-edge stripes, gilded fillets, loose scraps of tissue and silk ribbons
        r=random.Random(178+i)
        for j in range(26):
            f=r.uniform(.19,.81)
            q=r.uniform(-.29,.28)
            b.add([local((q+s)*w,-d*.5-.00015,h*f+t) for s,t in [(-.148,0),(.18,.0003),(.12,.00088)]],[(0,1,2)],r.choice(['sap','cord','aged','leather']))
        for j in (-1,1):
            b.rod(local(-w*.5-.00912,-.343*d,h*.5+.347*h*j),local(-w*.5-.00912,.304*d,h*.5+.347*h*j),.00061,'ormolu',5)
        if i in (0,3,5):
            def silk(q,t):
                coord=local(w*(q-.5)*.073+w*(.34 if i==0 else -.24),-d*.5-.016-.008*t+.035*(1-min(t*6,1))**2,h*.55-.023*max(0,t-.12)+.006*q*t**3)
                return coord
            patch(b,silk,3,11,['garnet','','','bottle','','cord'][i])
        if i in (3,5):
            b.box(*local(-w*.5-.00922,-d*.03,h*.52),.00073,.086,.017,'leather' if i==5 else 'oxblood',0,a)
            label('CAISSE' if i==5 else 'COMPTES',local(-w*.5-.00985,-d*.03,h*.527),.0142,'flax',(pi/2,0,a-pi/2))
        z+=h
    b.done()
    rotary_phone(z)

def bottles():
    b=Batch('Flacons')
    # A rusty sheet-metal step against the wall carries the taller poisons.
    b.box(2.094,-.409,TOP+.057,.179,1.709,.114,'bottle',.003)
    b.box(1.997,-.409,TOP+.114,.022,1.711,.017,'brass',.003)
    for i,(x,y) in enumerate([(u(2.064,2.076),.327-j*.153+u(-.014,.014)) for j in range(TINS-6)]+[(1.91,-.019),(1.761,.026),(1.694,.153),(1.617,.066),(1.639,-.899),(1.827,-.906)]):
        z=TOP+(.114 if i<TINS-6 else 0)
        r=u(.034,.052) if i<TINS-6 else u(.03,.048)
        g=i in (0,2,3,4,6,10,12,14,16)
        h=u(.14,.303) if g else u(.068,.172)
        t=h*.68 if g else h
        m=pick(['amber','green','amber','violet']) if g else pick(['steel','copper','bottle','garnet','ultramarine'])
        prof=[(0,r*.89),(.005,r),(.011,r),(t-.007,r)]
        prof+=([(t,r*.936),(t+.14*h,.412*r),(t+.156*h,.35*r),(.953*h,.35*r),(.96*h,.44*r),(.99*h,.44*r),(h,.38*r)] if g else [(h,r*.924)])
        b.turned((x,y,z),prof,m,24)
        if g:
            b.turned((x,y,z+h),[(-.002,r*.297),(.016,r*.338),(.019,r*.30)],pick(['cork','milk','pitch']),16)
        else:
            for a in (.002,h-.005):
                b.turned((x,y,z+a),[(0,r),(.002,r+.003),(.006,r+.003),(.008,r)],'steel' if i%3 else 'brass',22)
        if g: neck_tickets(b,i,x,y,z,r,h)
        if i%4!=2:
            q=u(.006,.099)
            w=r+.0006
            # curved paper label with a partial wrap
            def band(a,bh,m,d):
                vs=[]
                for j in range(23):
                    s=pi+q+(j/22-.5)*3.87
                    vs.extend((x+(w+d)*cos(s),y+(w+d)*sin(s),z+t*e) for e in (a,bh))
                b.add(vs,[(2*j,2*j+2,2*j+3,2*j+1) for j in range(22)],m,True)
            band(.19,.81,pick(['paper','aged','rose','flax','celadon']),0)
            for a in (.235,.72): band(a,a+.026,'oxblood' if i%2 else 'ink',.0004)
            label(['HUILE','CIRE','GLU','NO 4','ACIDE','SUIF'][i%6],(x-w-.001,y,z+t*.5),.31*r)
    b.done()

def parcels():
    b=Batch('Colis')
    for j,(x,y,z,w,d,n) in enumerate([(1.802,.342,TOP,.301,.232,PARCEL_STACKS[0]),(1.779,-1.123,TOP,.304,.236,PARCEL_STACKS[1]),(1.916,-1.514,.001,.38,.31,PARCEL_STACKS[2]),(1.977,-1.907,.001,.359,.279,PARCEL_STACKS[3])]):
        for i in range(n):
            x+=u(-.01,.01)
            y+=u(-.016,.016)
            h=u(.042,.109) if j<2 else u(.125,.209)
            a=u(-.19,.21)
            m=pick(['kraft','aged','rose','canvas','flax','kraft'])
            b.box(x,y,z+h/2,w,d,h,m,.004,a)
            def pt(x1,y1,z1):
                return x+x1*cos(a)-y1*sin(a),y+x1*sin(a)+y1*cos(a),z+z1
            for f in (-1,1):
                b.add([pt(f*(w/2+.0005),k*d,v*h) for k,v in ((-.493,.039),(-.25,.58),(.237,.592),(.49,.04))],[(0,1,2,3)],'kraft' if m=='canvas' else m)
            for X,Y1 in ((w*.5,0),(0,d*.5)):
                b.tube([pt(k*X,k*Y1,h*v) for k,v in [(-1,.015),(-1,1),(1,1),(1,.015)]],.0024,'cord' if i%3 else 'sap',6)
            b.box(*pt(.195*w,-.207*d,h+.0009),w*.296,d*.28,.0018,'paper',0,a+u(-.08,.04))
            for k in range(4):
                b.box(*pt(.195*w,(-.127-k*.048)*d,h+.002),w*u(.13,.235),.002,.0005,'slate',0,a)
            mail_details(b,i,j,x,y,z,w,d,h,a,pt)
            z+=h+.004
            w*=u(.79,.93)
            d*=u(.82,.96)
    b.done()

def leaves():
    """Pair of three panel leaves folded back against the corridor wall."""
    b=Batch('Porte_pliante')
    w=(K-J)/2-.007
    for n in range(DOOR_PANELS//3):
        y=Y-.151-.056*n
        x=J-w*.5
        b.box(x,y,T*.5,w,.036,T-.03,'walnut',.003)
        for xx in (x-w*.5+.049,x+w*.5-.049):
            b.box(xx,y,T*.5,.098,.052,T-.032,'moulding',.003)
        for a,c in zip((.131,.641,1.314),(.559,1.218,2.179)):
            b.box(x,y,(a+c)/2,w-.243,.048,c-a-.048,'oak',.005)
            for side in (-1,1):
                b.box(x+.5*side*(w-.222),y,(a+c)/2,.021,.058,c-a,'moulding',.004)
            for z in (a,c):
                b.box(x,y,z,w-.212,.057,.025,'walnut',.004)
        for z,h in ((.076,.12),(.60,.071),(1.266,.082),(2.23,.085)):
            b.box(x,y,z,w-.19,.052,h,'walnut',.003)
    for x,y in ((J-.018,Y-.103),(J-w-.006,Y-.178)):
        for z in (.272,1.15,2.013):
            for j in range(5):
                b.turned((x,y,z+.019*j),[(0,.008),(.002,.011),(.0165,.011),(.018,.009)],'brass' if j%2 else 'bronze')
            b.rod((x,y,z-.009),(x,y,z+.106),.007,'brass')
    x,y,z=J-.059,Y-.236,1.224
    b.box(x,y,z-.056,.058,.011,.226,'bronze',.005)
    for dz in (.075,-.159): slotted(b,(x,y-.006,z+dz),.0048,axis=(0,-1,0))
    b.turned((x,y,z),[(0,.031),(.009,.031),(.012,.019),(.02,.012),(.06,.011),(.071,.029),(.085,.035),(.1,.027),(.105,.012)],'brass',24,(0,-1,0))
    b.done()

def struck_plate(name,x,y,z,outline,holes,m,h=.004,bev=.00066):
    """Punched metal: use a constrained triangulation on front and rear faces."""
    from mathutils.geometry import tessellate_polygon
    b=Batch(name)
    groups=[[V(p) for p in loop] for loop in [outline]+holes]
    pts=[p for g in groups for p in g]
    vs=[(x+d,y+p.x,z+p.y) for d in (0,h) for p in pts]
    n=len(pts)
    fs=[]
    for i,j,k in tessellate_polygon(groups):
        if (pts[j]-pts[i]).cross(pts[k]-pts[i])>0: i,k=k,i
        fs.extend([(i,j,k),(k+n,j+n,i+n)])
    cursor=0
    for g in groups:
        for k in range(len(g)):
            i=cursor+k
            j=cursor+(k+1)%len(g)
            fs.append((i,j,j+n,i+n))
        cursor+=len(g)
    b.add(vs,fs,m)
    ob=b.done()
    mod=ob.modifiers.new('Bavure','BEVEL')
    mod.width=bev
    mod.segments=3
    mod.limit_method='ANGLE'
    mod.angle_limit=.284
    mod.harden_normals=True
    return ob

def round_hole(y,z,w,h,r):
    ps=[]
    for s,t,q in [(1,-1,0),(-1,-1,1),(-1,1,2),(1,1,3)]:
        for i in range(5):
            a=pi*.5*(q+i/4)
            ps.append((y+s*(w/2-r)+r*cos(a),z+t*(h/2-r)-r*sin(a)))
    return ps

def keeper_screw(b,p,r,m,a):
    """Domed, slotted screw. Two raised lips with darkened bottom of the slot."""
    p=V(p)
    d=V((-1,0,0))
    b.turned(p,[(-.00045,r*1.19),(.00015,r*1.14),(.00036,r*1.03)],'bronze',24,d)
    b.turned(p,[(.00027,r),(.00057,r*.94),(.00063,r*.83)],'pitch',24,d)
    for s in (0,pi):
        vs=[]
        for i in range(17):
            t=a+s+.121+(pi-.242)*i/16
            q=V((0,cos(t),sin(t)))
            w=V((0,cos(a+s+pi/2),sin(a+s+pi/2)))
            vs.extend([p+d*.00049+q*r,p+d*.00149+q*r*.932,p+d*.00192+q*r*.759,
                       p+d*.00223+q*r*.391+w*.00023,p+d*.00231+q*r*.166+w*.00057])
        fs=[(i*5+k,i*5+k+1,i*5+k+6,i*5+k+5) for i in range(16) for k in range(4)]
        for k in range(4):
            fs.append((k,80+k,81+k,k+1))
        fs.append(tuple(range(4,85,5)))
        b.add(vs,fs,m,[True]*64+[False]*5)

def jamb_details():
    b=Batch('Feuillure')
    for x,side in ((J,-1),(K,1)):
        for dx,dy,w,d,mat,bev in [(.0195 if side==-1 else .0185,.064,.033 if side==-1 else .035,.051,'moulding',.003),
                                   (.008,.041,.013,.008,'rubbed',.002),
                                   (.026,-.016,.009,.114,'moulding',.002),
                                   (.015,-.076,.027,.024,'rubbed',.003),
                                   (.027,-.094,.018,.009,'moulding',.002)]:
            b.box(x+dx*side,Y+dy,T/2,w,d,T,mat,bev)
        for dx,dy,r,m in [(.007,.036,.003,'rubbed'),(.019,.033,.004,'moulding'),(.012,-.064,.003,'bronze'),(.021,-.092,.004,'rubbed')]:
            b.rod((x+dx*side,Y+dy,.011),(x+dx*side,Y+dy,T-.022),r,m,16)
    b.done()
    b=Batch('Gache')
    x,y,z=K+.0158,Y-.012,1.224
    cap=[(.028,.042),(.026,.047),(.019,.049),(.018,.055),(.021,.058),(.018,.061),(.014,.062)]
    cap.extend([(.014*cos(pi*j/14),.062+.014*sin(pi*j/14)) for j in range(1,15)])
    cap.extend([(-.018,.061),(-.021,.058),(-.018,.055),(-.019,.049),(-.026,.047),(-.028,.042)])
    outline=cap+[(-.028,.029),(-.045,.026),(-.048,.023),(-.048,-.023),(-.045,-.026),(-.028,-.029)]+[(q,-.093-h) for q,h in reversed(cap)]
    holes=[round_hole(0,0,.022,.044,.0029),round_hole(0,-.093,.018,.036,.0022)]
    struck_plate('Tetiere',x,y,z,outline,holes,'serrure',.0049,.00083)
    for zz,h in [(z,.044),(z-.093,.036)]:
        b.box(x+.00532,y,zz,.00062,.024,h+.003,'pitch',.00017)
    for s in (-1,1):
        zz=z+.061 if s==1 else z-.154
        keeper_screw(b,(x,y,zz),.0066,'steel' if s==1 else 'bronze',u(0,pi))
        keeper_screw(b,(x,y+s*.018,z-.048),.0042,'bronze',u(0,pi))
        for shift in [.0218,.0234]:
            zz1=z-.134
            b.rod((x+.00014,y+s*shift,zz1),(x+.00014,y+s*shift,z-.059),.00052,'bronze',6)
            b.rod((x+.00014,y+s*shift,z-.036),(x+.00014,y+s*shift,z+.041),.00052,'bronze',6)
        b.tube([(x+.00013,y+.0094*cos(tau*i/28),zz+.0094*sin(tau*i/28)) for i in range(28)],.00053,'bronze',6,True)
    # a compressed, rolled lip and the damage made by the latch
    b.box(x+.0025,y-.049,z,.005,.011,.044,'brass',.0014,(0,0,.286))
    for i in range(56):
        t=u(-.021,.021)
        v=u(.002,.021)
        b.add([(x-.00009,y-.026,z+t),(x-.00009,y-.026-v,z+t+u(0,.00065)),(x-.00009,y-.026,z+t+.00047)],[(0,1,2)],pick(['steel','bronze','bronze','brass']))
    for zz in [1.56,1.729]:
        for j in (-1,1):
            cy=y+j*.013
            b.rod((K+.022,cy,zz),(K+.0213,cy,zz),.0049,'rubbed')
            b.rod((K+.022,cy,zz),(K+.0209,cy,zz),.0026,'pitch')
    b.done()

def door_chain():
    b=Batch('Entrebailleur')
    x,y,z=K+.0155,Y-.017,1.654
    b.box(x+.002,y,z,.0077,.048,.094,'bronze',.002)
    b.box(x,y,z,.005,.043,.087,'brass',.002)
    b.box(x-.002,y,z,.0021,.036,.082,'bronze',.00096)
    b.box(x-.0028,y,z,.002,.033,.079,'brass',.00067)
    for s in (-1,1):
        for j in (-1,1):
            keeper_screw(b,(x-.00393,y+s*.012,z+j*.031),.0046,'steel' if s+j==2 else 'bronze',u(0,pi))
    b.turned((x,y,z+.004),[(.0036,.013),(.0056,.013),(.006,.009),(.01,.009),(.0115,.006)],'bronze',22,(-1,0,0))
    b.rod((K+.009,y-.016,z+.006),(K+.009,y+.016,z+.006),.0041,'steel',16)
    b.done()
    b=Batch('Maillons')
    # Each link is bent round a mandrel and rotated around the loose chain.
    for i in range(15):
        a=i*.101+.22
        p=V((K+.0099+.00052*sin(i*.98),y+.0014*sin(i*.42),z-.004-.0147*i))
        q=V((cos(a+i*pi/2),sin(a+i*pi/2),0))
        path=[]
        for j in range(20):
            t=tau*j/20
            path.append(p+q*.0064*cos(t)+V((0,0,.011*sin(t))))
        b.tube(path,.00164,'ormolu' if i%3 else 'brass',8,True)
    p.z-=.05
    b.turned(p,[(0,.007),(.001,.009),(.004,.009),(.005,.008),(.006,.009),(.009,.009),(.011,.006),(.0115,.004),(.029,.004),(.031,.0072),(.037,.0075),(.04,.005)],'ormolu',24)
    b.rod((p.x,p.y,p.z+.03),(p.x,p.y,p.z+.031),.0074,'bronze',16)
    # Count the flex in the free links, leaving the mounting fixed.
    ob=b.done()
    ob.shape_key_add(name='Repos')
    ob.data.shape_keys.name='ROOM_Cliquetis'
    sk=ob.shape_key_add(name='Balancement')
    sk.slider_min=-1.2
    for point in sk.data:
        h=max(0,1.65-point.co.z)
        point.co.y+=.021*h
        point.co.x+=.0018*h
    for frame in range(-3,129,2):
        sk.value=.95*math.sin(.284*frame+.24)*math.exp(-frame/56)+.086*sin(.13*frame)
        sk.keyframe_insert('value',frame=frame)
    ob.data.shape_keys.animation_data.action.name='ROOM_Entrebaillement'

def scars():
    b=Batch('Chocs')
    # Chips break across the raised bead, concentrated around hands and locks
    for j,(x,y,w) in enumerate([(K+.0215,Y-.012,.093),(K+.001,Y+.063,.043),(K+.0015,Y-.076,.014),
                                (J-.0215,Y-.012,.091),(J-.003,Y+.063,.044),(J-.0015,Y-.076,.013)]):
        for i in range(66 if j<3 else 24):
            zz=u(.64,2.19) if i%3 else u(1.12,1.35)
            yy=y+u(-.45,.45)*w
            xx=x+(-1 if j<3 else 1)*u(.00006,.00032)
            l=u(.001,.012)
            d=u(.00015,.0014)
            b.add([(xx,yy+u(-.8,.8)*d,zz-l),(xx,yy+d*.61,zz-l*.15),(xx,yy+u(.05,.92)*d,zz+l*.55),(xx,yy,zz+l),(xx,yy-.87*d,zz-l*.06)],[(0,1,2,3,4)],pick(['walnut','pitch','worn','rubbed','worn']))
    for i in range(21):
        a=pick([-.051,.028])
        z=u(1.116,1.477)
        b.tube([(K+.0214,Y+a+.001*i1+u(-.001,.001),z+.00054*i1) for i1 in range(7)],u(.00011,.00048),pick(['pitch','worn']),4)
    b.done()

def hook_rails():
    b=Batch('Pateres')
    b.box(2.218,-.435,2.374,.059,1.819,.117,'moulding',.006)
    for z in (2.327,2.421): b.box(2.182,-.435,z,.02,1.819,.014,'oak',.004)
    b.box(J-.431,Y+.086,1.964,.856,.035,.108,'oak',.004)
    for i in range(HOOKS):
        if i<6:
            y=.32-.295*i
            p=V((2.193,y,2.366))
            v=V((-1,0,0))
        else:
            p=V((J-.174-.24*(i-6),Y+.104,1.968))
            v=V((0,1,0))
        b.turned(p,[(0,.029),(.009,.031),(.015,.026),(.022,.019),(.026,.012)],'bronze',14,v)
        for k in (.02,-.02): slotted(b,p+.012*v+V((0,0,k)),.0036,'steel',v,8)
        length=.135 if i==0 else .083
        pp=[p+v*(a*length)+V((0,0,z)) for a,z in ((.15,0),(.37,-.006),(.68,-.017),(.86,-.014),(.95,-.005),(1,.015))]
        b.tube(pp,.0087,'ormolu',8)
        b.turned(pp[-1],[(-.005,.009),(.002,.014),(.013,.011),(.016,.005)],'ormolu',12)
    b.done()

def patch(b,fn,n,k,m,smooth=True):
    vs=[fn(i/n,j/k) for j in range(k+1) for i in range(n+1)]
    fs=[(h,h+1,h+n+2,h+n+1) for j in range(k) for h in range(j*(n+1),j*(n+1)+n)]
    b.add(vs,fs,m,smooth)

def breathe(ob, origin, amount=1):
    """Two overlapping travelling folds. Every seam belongs to the same shape keys."""
    ob.shape_key_add(name='Repos')
    ob.data.shape_keys.name='ROOM_Pli_'+ob.name[5:]
    for n in range(2):
        sk=ob.shape_key_add(name='Souffle'+str(n))
        sk.slider_min=-1.5
        sk.slider_max=1.5
        for vert in sk.data:
            x,y,z=vert.co
            h=max(0,min(1,(origin-z)/.86))
            w=max(0,min(1,(.498-y)/.365))
            phi=2.71*h+3.31*w+pi*n/2
            vert.co+=V((.018*sin(phi)-.059*w, -.024*cos(phi)*w, .014*w*sin(phi-1.7)))*h**2*amount
        for f in range(-5,129,4):
            v=.56*sin(.095*f+1.64*n)+.189*sin(.21*f+2.5*n+.19)+.143*cos(.053*f)
            sk.value=v
            sk.keyframe_insert('value',frame=f)
    # A short delayed ripple above the frayed edge.
    sk=ob.shape_key_add(name='Reprise')
    sk.slider_min=-1.0
    for vert in sk.data:
        x,y,z=vert.co
        h=max(0,min(1,(1.73-z)/.394))
        vert.co+=V((.014*sin(33*y+16*z),.009*cos(19*y+11*z),.008*sin(21*y+3*z)))*h*h
    for f in range(-5,129,3):
        sk.value=(.265+.707*math.exp(-((f-63)/22)**2))*sin(.211*f-.635)
        sk.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name='ROOM_Courant_'+ob.name[5:]

def apron():
    drill()
    b=Batch('Tablier')
    nu,nv=98,61
    def width(v): return .087+.099*(.5+.5*math.tanh(13*(v-.292)))+.009*v
    # Stretched creases run from the waistband and eyelets. The folds
    # converge independently on the heavy tools and the pulled left strap.
    creases=[(.017,.119,.072,.084,-.011),(.209,.156,.06,.064,.014),
             (.332,-.059,.142,.052,.016),(.378,.086,.144,.058,-.011),
             (.627,.085,.119,.068,.012),(.735,-.114,.121,.054,-.011),(.818,.046,.092,.052,.012)]
    # A working apron on the first hook. Weight gathers above the pocket,
    # and the two ties have different fall and twist.
    def cloth(a,v,off=0):
        t=a*2-1
        w=width(v)
        y=.304-.056*v+w*t+.012*sin(v*7.5+.6)
        y-=.016*sin(v*4.26)**2
        y+=.008*t*sin(.76+v*14+1.5*t)
        phi=t*7.53+v*1.7+.92*sin(t*6+v*3.2)+.71*cos(9*v+2*t)
        x=2.003-.037*t+.015*sin(v*4+.27)+(.011+.008*v)*sin(phi)+.007*sin(19*t+2.6*v+1.4)+.003*sin(31*t-3*v)
        # Flatten under the stitched name patch. Ease the armhole away
        # from the adjacent photo corners as the lower folds lift.
        x-=.028*max(0,-t)*math.exp(-((v-.38)/.29)**2)
        x+=.013*sin(v*42+2.51*t)*math.exp(-((v-.34)/.145)**2)
        x+=.005*sin(v*51-3.6*t+1)*math.exp(-((v-.69)/.166)**2)
        z=2.213-.882*v+(.017+.019*v)*t*t-.028*(1-t)*v**3+.013*sin(phi+1)*v**3+.012*sin(5*t-3*v)*v
        for k,(anchor,tilt,span,sigma,amp) in enumerate(creases):
            ridge=v-anchor-t*tilt+.022*t*t+.012*sin(4.16*t+1.72*k)
            x+=amp*math.exp(-((ridge/sigma)**2)-((v-anchor)/span)**2)*sin(3.42*ridge/sigma+.29)*(.634+.43*cos(2.7*t-k))
        q=math.exp(-((v-.156)/.06)**4)*math.exp(-((a-.48)/.32)**6)
        x=x*(1-q)+(2.004-.031*t)*q
        z-=.061*(1-a)**1.35*max(0,1-v*1.37)**2
        z+=.023*t*v*v+.009*sin(7*t+2)*v**3
        return x-off,y,z
    patch(b,cloth,nu,nv,'coutil')
    for a in (.017,.981):
        patch(b,lambda s,t: cloth(a+.023*(s-.5),t,.0021),2,nv,'canvas')
    for v in (.009,.974):
        patch(b,lambda s,t: cloth(s,v+.014*t,.0027),nu,2,'canvas')
    for s in (0,1):
        A=V(cloth(.06+.88*s,.019,.006))
        P=V((2.071,.32+(s-.5)*.012,2.36))
        def strap(a,v):
            q=A.lerp(P,v)
            q.x-=.023*sin(pi*v)+.014*(a-.5)*sin(3*v)
            q.z-=.012*sin(pi*v)
            q.y+=.023*(a-.5)
            return q
        patch(b,strap,2,13,'canvas')
        # leather reinforcement at both eyelets
        patch(b,lambda q,t:cloth(.018+.884*s+.084*q,.007+.075*t,.0043),6,5,'leather')
        b.rod(A+V((.005,0,0)),A+V((-.005,0,0)),.009,'brass',16)
        b.rod(A+V((-.005,0,0)),A+V((-.006,0,0)),.005,'bronze',12)
        def tie(a,v):
            q=V(cloth(s,.318))
            m=min(1,13*v)
            q.y+=m*((s-.5)*(.056*sin(pi*v)+.026*sin(v*7))+.018*(a-.5)*cos(6*v))
            q.x+=m*(.022*sin(v*6.7+.87*s)-.041+.018*(a-.5)*sin(6*v))
            q.z-=v*(.412+.183*s)
            return q
        patch(b,tie,2,38,'canvas')
        patch(b,lambda a,v:tie(.07+.044*a,v)+V((-.0007,0,0)),1,38,'oxblood')
    def pocket(a,v,d=0):
        x,y,z=cloth(.165+.617*a,.442+v*.236)
        sag=sin(pi*a)
        x+=.0057*cos(15*a-4.18*v)*sag*(1-v)
        return x-.003-.041*(1-v**2)*sag-d,y,z-.032*sag+.012*(a-.5)
    start=len(b.v)
    patch(b,pocket,46,17,'coutil')
    patch(b,lambda a,v:pocket(a,.049*v,.0037),46,1,'canvas')
    patch(b,lambda a,v:pocket(a,.967+.019*v,.002),46,1,'denim')
    for a in (.011,.716,.983): patch(b,lambda s,v:pocket(a+.007*s,v,.002),1,17,'canvas')
    for a in (.03,.959):
        x,y,z=pocket(a,.045)
        b.rod((x+.002,y,z),(x-.005,y,z),.0056,'brass')
    ob=b.done()
    uv=ob.data.uv_layers.new(name='ROOM_Chaine_et_trame')
    # Cut the narrow bib from the centre of the bolt. The stripes stay
    # parallel on flat cloth and shift at the separate patch pocket.
    for loop in ob.data.loops:
        idx=loop.vertex_index
        if idx<(nu+1)*(nv+1):
            v=(idx//(nu+1))/nv
            a=idx%(nu+1)/nu
            uv.data[loop.index].uv=(.5+(a-.5)*width(v)/.196,v)
        elif start<=idx<start+47*18:
            a=(idx-start)%47/46
            v=(idx-start)//47/17
            uv.data[loop.index].uv=(.08+.604*a+.027*v,.426+.242*v+.017*a)
    breathe(ob,2.14)
    mod=ob.modifiers.new('Ourlets','SOLIDIFY')
    mod.thickness=.00127
    mod.offset=0
    # Seams, strap loop, tools sitting in the pocket, and a darn.
    b=Batch('Raccommodage')
    b.tube([(2.071,.32+.008*cos(pi*i/10),2.356+.01*sin(pi*i/10)) for i in range(11)],.0052,'canvas',6)
    for i in range(64):
        a=i/64
        b.rod(cloth(a,.953,.0023),cloth(a+.009,.953,.0023),.00071,'cord',4)
    for j in range(33):
        b.rod(pocket(.739,.016+j*.029,.0031),pocket(.739,.032+j*.029,.0031),.00073,'flax',4)
        b.rod(pocket(j*.03,.936,.0029),pocket(j*.03+.017,.936,.0029),.00071,'canvas',4)
    patch(b,lambda a,v:cloth(.112+.16*a+.014*v,.77+.103*v-.008*a,.0034),13,7,'ultramarine')
    for i in range(13):
        b.rod(cloth(.115+.012*i,.779-.008*i/13,.0051),cloth(.12+.012*i,.77-.008*i/13,.0051),.00086,'canvas',5)
    apron_finish(b,cloth,pocket)
    # carpenter's pencil and scale poking out, moving with the same folds
    p=V(pocket(.616,.018,-.009))
    d=V((-.233,.036,.975))
    b.rod(p-.029*d,p+.115*d,.0055,'garnet',6)
    b.rod(p+.115*d,p+.123*d,.0056,'brass',8)
    b.rod(p+.123*d,p+.13*d,.0053,'pitch',8)
    p=V(pocket(.336,.018,-.009))
    d=V((-.238,-.229,.942))
    w=V((.029,.976,.234))
    # graduated brass rule
    def units(a,t):
        return p+w*(a-.5)*.022+d*(.133*t-.028)
    patch(b,units,1,1,'laiton_mat')
    for k in range(17):
        a=k*.048+.19
        b.rod(units(0,a)+V((-.00081,0,0)),units(.64 if k%5==0 else .28,a)+V((-.00081,0,0)),.00057,'pitch',4)
    ob=b.done()
    breathe(ob,2.14)

def coat():
    """A folded indigo serge work jacket, the near cuff glimpsed past the hinge."""
    b=Batch('Vareuse')
    x,y,z=J-.174,Y+.145,1.97
    for s in (-1,0,1):
        def jacket(a,t,relief=0):
            k=tau*a
            w=math.tanh(t*15)
            if s:
                r=.036*w+.005
                p=x-.012*w+s*(.022+.107*w+.003*sin(5.6*t))
                v=y+.031*w
                h=.861
            else:
                r=.126*w+.011
                p=x+.009*sin(t*6.2)
                v=y
                h=1.091
            elbow=math.exp(-((t-.563)/.15)**2)
            f=1+.083*sin(5*k+3.6*t)+.065*sin(9*k-4*t)+(.034+elbow*.104)*sin(43*t-1.6*cos(k))+elbow*.035*cos(86*t+3.17*sin(k))
            dx=(r*f+relief)*cos(k)
            dy=((.036*w+.004)*f+relief)*sin(k)
            zz=z+.014-t*h+.011*cos(k*2)*t**5+.009*elbow*sin(4*k)
            return p+dx,v+dy,zz
        mat='serge' if s else 'ultramarine'
        n=48 if s==1 else 24
        patch(b,jacket,n,104 if s==1 else 28,mat)
        patch(b,lambda a,t:jacket(a,.91+.09*t,.0021),n,10 if s==1 else 3,mat)
        patch(b,lambda a,t:jacket(a,.999,.002-t*.003),n,1,'leather')
        patch(b,lambda a,t:jacket(a,.91,.002-t*.003),n,1,'denim')
        if s!=1: continue
        # Piped cuff, lined vent and a doubled seam reaching up the arm
        for q in (.915,.99):
            b.tube([jacket(k/48,q,.0022) for k in range(48)],.0011,'denim',6,True)
        def seam(t):
            return -.064+.026*sin(6.9*t)+.014*t
        patch(b,lambda a,t:jacket(seam(t)+.022*a,t,.0013),3,68,'serge')
        for i in (.001,.022):
            b.tube([jacket(seam(t/75)+i,t/75,.0013) for t in range(69)],.00071,'denim',6)
        for j in range(122):
            t=.183+.00591*j
            b.rod(jacket(seam(t)+.015,t,.00194),jacket(seam(t)+.015,t+.0034,.00194),.00034,'canvas',4)
        patch(b,lambda a,t:jacket(-.13+.208*a,.922+.06*t,.0034),14,6,'serge')
        for q in (.926,.979):
            for j in range(14):
                b.rod(jacket(-.126+j*.014,q,.004),jacket(-.117+j*.014,q,.004),.00051,'canvas',5)
        for a in (-.058,.026):
            t=.951
            p=V(jacket(a,t,.0034))
            d=V((cos(tau*a),sin(tau*a),.02))
            v=V((-d.y,d.x,0))
            k=V((0,0,1))
            b.turned(p,[(-.001,.007),(.001,.0083),(.003,.0082),(.004,.007),(.004,.005),(.0027,.0045),(.0027,.001)],'horn',24,d)
            for s1 in (-1,1):
                for s2 in (-1,1):
                    q=p+(v*s1+k*s2)*.0021
                    b.rod(q+d*.0023,q+d*.0031,.0011,'pitch',8)
            for s1 in (-1,1): b.rod(p+d*.00355+v*.0021+k*s1*.0021,p+d*.00355-v*.0021-k*s1*.0021,.00052,'canvas',5)
    b.tube([(x+.029*cos(tau*i/16),y+.027*sin(tau*i/16),z+.017) for i in range(16)],.005,'leather',6,True)
    b.done()

def fabrics():
    shade('horn',(.149,.086,.044),.283,.07,(123,423,121),.00014,.85)
    shade('serge',(.061,.114,.112),.69,0,(25,34,17),.00057,.56)
    shade('linge',(.59,.495,.332),.81,0,(31,28,21),.00025,.235)
    for mat in ('serge','denim','canvas','flax','linge'):
        nt=M[mat].node_tree
        p=craft.principled(M[mat])
        p.inputs['Sheen Weight'].default_value=.235 if mat=='serge' else .143
        p.inputs['Sheen Tint'].default_value=(.42,.364,.291,1)
        p.inputs['Sheen Roughness'].default_value=.49
        # Twill slubs, cut on the bias. Use world scale to preserve the pitch on the folds.
        tc=nt.nodes.new('ShaderNodeTexCoord')
        mp=nt.nodes.new('ShaderNodeVectorMath')
        mp.operation='MULTIPLY'
        mp.inputs[1].default_value=(410,410,850)
        nt.links.new(tc.outputs['Object'],mp.inputs[0])
        fiber=craft._noise(nt,1,1.5,coords=mp.outputs[0],rough=.51)
        twill=nt.nodes.new('ShaderNodeTexWave')
        twill.bands_direction='DIAGONAL'
        twill.inputs['Scale'].default_value=288
        twill.inputs['Distortion'].default_value=1.3
        twill.inputs['Detail Scale'].default_value=3
        nt.links.new(tc.outputs['Object'],twill.inputs[0])
        h=craft._math(nt,'ADD',fiber.outputs['Fac'],craft._math(nt,'MULTIPLY',twill.outputs['Fac'],.34))
        prev=p.inputs['Normal'].links[0].from_socket
        node=nt.nodes.new('ShaderNodeBump')
        nt.links.new(prev,node.inputs['Normal'])
        node.inputs['Distance'].default_value=.00038
        node.inputs['Strength'].default_value=.49
        nt.links.new(h,node.inputs['Height'])
        nt.links.new(node.outputs[0],p.inputs['Normal'])
        src=p.inputs['Base Color'].links[0].from_socket
        mix=nt.nodes.new('ShaderNodeVectorMath')
        mix.operation='SCALE'
        nt.links.new(src,mix.inputs[0])
        nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',h,.82),.469),mix.inputs['Scale'])
        nt.links.new(mix.outputs[0],p.inputs['Base Color'])

def rag():
    b=Batch('Chiffon')
    def pt(a,v,off=0):
        t=a*2-1
        phase=9.6*t+2.73*v+.71*sin(7*t-3.1*v)
        y=-.532+.106*t+.018*sin(5*v)
        # Ease around the lip and buckle where the drawer has caught it.
        turn=(.167-v)*.588
        x=1.485+.0097*sin(phase)+.53*(turn+math.hypot(turn,.027))-off
        x+=.0039*sin(19*t-6*v)+.0031*sin(11*t+7*v)+.0056*sin(v*39+9*t)*math.exp(-((v-.221)/.134)**2)
        y-=.013*sin(4*v+.98)*max(0,v-.18)
        z=.612-.338*max(0,(v-.167)/.833)+.004*sin(3*t+2*v)+.028*t*v+.012*sin(phase)*v
        z+=.008*math.exp(-((v-.166)/.081)**2)-.008*sin(t*6.3+3.4*v)*v
        x-=.0065*math.exp(-((v-.19)/.082)**2)
        return max(1.441,x),y,z
    # Local darkened finger marks are larger and oilier than the weave.
    nt=M['linge'].node_tree
    p=craft.principled(M['linge'])
    loc=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    grain=craft._noise(nt,8,5,coords=loc,rough=.584)
    tone=craft._math(nt,'MULTIPLY',5.2,craft._math(nt,'SUBTRACT',grain.outputs['Fac'],.538),True)
    src=p.inputs['Base Color'].links[0].from_socket
    nt.links.new(craft._mix_color(nt,tone,src,(.145,.086,.047)),p.inputs['Base Color'])
    patch(b,pt,47,29,'linge')
    for k in [.851,.889,.932]: patch(b,lambda a,v:pt(a,k+.017*v,.0026),47,1,'oxblood')
    for k in range(46):
        b.rod(pt(k/46,.971,.0016),pt((k+.54)/46,.971,.0016),.00068,'canvas',4)
    for k in range(65):
        t=k/65
        x,y,z=pt(t,1)
        b.rod((x,y,z+.0014),(x+.0015*cos(37*k),y+.003*sin(5*k),z-.004-.0032*sin(k*2.741)),.00065,'flax',4)
    ob=b.done()
    ob.modifiers.new('Repli','SOLIDIFY').thickness=.0013
    ob.shape_key_add(name='Repos')
    ob.data.shape_keys.name='ROOM_Ourlet'
    for n in range(2):
        sk=ob.shape_key_add(name='Fil_'+str(n))
        sk.slider_min=-1
        for vert in sk.data:
            x,y,z=vert.co
            t=max(0,min(1,(.568-z)/.305))
            a=23*y+2.29*t+n*pi*.5
            vert.co+=V((.011*cos(a)-.006,.007*sin(a)-.011,.004*cos(a+.24)))*t**2
        for f in range(-6,130,3):
            amp=.274+.612*math.exp(-((f-71)/21)**2)
            sk.value=amp*sin(.148*f+.26+1.94*n)
            sk.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name='ROOM_Fil_du_tiroir'

class Sheet:
    """Printed strokes mapped to curled stock pinned to the cork wall."""
    def __init__(self,b,x,y,z,w,h,a,mat,lift=.017):
        self.b=b
        self.x,self.y,self.z=x,y,z
        self.a,self.w,self.h=a,w,h
        self.lift=lift
        self.ink='milk' if mat in ('ultramarine','denim') else 'ink'
        self.side=pick([-1,1])
        patch(b,lambda t,q:self.p((t-.5)*w,(q-.5)*h,0),10,9,mat)
        for side in (-1,1):
            patch(b,lambda t,q:self.p((t-.5)*w,h*side*.5,-q*.001),10,1,mat)
            patch(b,lambda t,q:self.p(w*.5*side,h*(t-.5),-q*.001),9,1,mat)
        pt=self.pin=V(self.p(u(-.2,.2)*w,h*.449,0))
        pin_batch=getattr(self.b,'fixing',b)
        pin_batch.rod((2.197,pt.y,pt.z),pt,.002,'iron',6)
        pin_batch.turned(pt,[(0,.008),(.002,.0085),(.006,.007),(.008,.0035)],pick(['brass','steel','garnet','milk','brass']),10,(-1,0,0))
    def p(self,r,s,d=.001):
        w,h,a=self.w,self.h,self.a
        turn=max(0,(self.side*r/w-s/h-.44)*1.8)
        x=self.x-self.lift*turn**2-.003*max(0,.35-s/h)**2-.00051*sin((r+s*.03)*68)
        y=self.y-r*cos(a)+s*sin(a)
        z=self.z+r*sin(a)+s*cos(a)
        return x-d,y,z
    def polygon(self,ps,ink=None,dep=.001):
        self.b.add([self.p(x,y,dep) for x,y in ps],[tuple(range(len(ps)))],ink or self.ink)
    def line(self,x,y,X,Y,w=.0018,ink=None,dep=.001):
        l=math.hypot(Y-y,X-x)
        if l<1e-6: return
        dx,dy=(Y-y)*.5*w/l,(x-X)*.5*w/l
        self.polygon([(x+dx,y+dy),(X+dx,Y+dy),(X-dx,Y-dy),(x-dx,y-dy)],ink,dep)
    def ring(self,x,y,r,w=.002,ink=None,n=40,dep=.001):
        vs=[self.p(x+q*cos(tau*i/n),y+q*sin(tau*i/n),dep) for q in (r-w*.5,r+w*.5) for i in range(n)]
        self.b.add(vs,quads(n,2),ink or self.ink)
    def caption(self,txt,x,y,h,ink=None,shear=0):
        e=Euler((pi/2,0,-pi/2))
        e.rotate_axis('Z',self.a)
        label(txt,self.p(x,y,.0021),h,ink or self.ink,e,shear)
    def frame(self,x,y,w,h,wt=.0018,ink=None):
        for i in [-1,1]:
            self.line(x-.5*w,y+.5*i*h,x+.5*w,y+.5*i*h,wt,ink)
            self.line(x+.5*i*w,y-.5*h,x+.5*i*w,y+.5*h,wt,ink)
    def inscription(self,x,y,l,h,ink='ink',salt=3):
        """Joined-up pen strokes, interrupted by pen lifts at the word breaks."""
        rd=random.Random(SEED+salt)
        x0=x
        for j in range(12):
            r=h*(rd.uniform(.63,1.47) if j%5==0 else rd.uniform(.18,.48))
            d=l*rd.uniform(.067,.082)
            a=rd.uniform(-.22,.26)
            if j in (3,7):
                x+=l*.039
                continue
            v=y+.067*h*sin(2*j+salt)+.055*(x-x0)
            ps=[(x,v),(x+.16*d,v+.36*r),(x+.51*d,v+r),(x+.78*d,v+r*.76),(x+.41*d,v+h*a),(x+d,v+.081*h)]
            for t,k in zip(ps,ps[1:]): self.line(*t,*k,h*.082,ink,.00184)
            x+=d

    def dimension(self,x,y,w,t):
        ink='oxblood' if self.ink!='milk' else 'milk'
        self.line(x-w*.5,y,x+w*.5,y,.0013,ink)
        for j in (-1,1):
            q=x+j*w*.5
            self.line(q,y-.018,q,y+.009,.001,ink)
            self.polygon([(q,y),(q-.011*j,y+.003),(q-.011*j,y-.003)],ink,.0013)
        self.caption(t,x,y+.012,.014,ink,.13)

    def gear(self,x,y,r,n,spokes):
        v=self.ink
        for f in (.992,.918,.846,.249,.132,.084):
            self.ring(x,y,r*f,.00162 if f>.75 else .00117,n=56)
        for j in range(n):
            q=tau*j/n
            dq=tau/n
            a=r+(.0052 if r>.068 else .0035)
            ps=[(x+b*cos(q+d*dq),y+b*sin(q+d*dq)) for d,b in ((-.31,r),(-.149,a),(.139,a),(.29,r))]
            for q1,q2 in zip(ps,ps[1:]): self.line(*q1,*q2,.0012)
        for j in range(spokes):
            q=tau*j/spokes+.33
            for d in (-1,1):
                r1=q+.164*d
                r2=q+.061*d
                self.line(x+r*.249*cos(r1),y+r*.249*sin(r1),x+r*.846*cos(r2),y+r*.846*sin(r2),.0017)
            if r>.055:
                for n1 in range(9):
                    t=.28+.058*n1
                    a=q-.035
                    c=q+.039
                    self.line(x+r*t*cos(a),y+r*t*sin(a),x+r*(t+.045)*cos(c),y+r*(t+.045)*sin(c),.00059)
        for j in range(2):
            for k in range(11):
                a,b=r*(k/11-.5)*2.39,r*((k+.706)/11-.5)*2.39
                self.line(x+a*(1-j),y+a*j,x+b*(1-j),y+b*j,.00108,'slate')

    def drawing(self,k):
        w,h=self.w,self.h
        if k==0:
            foxing(self,81,1)
            # The shop altered the bearing on the proof in red pencil.
            self.ring(.232*w,.157*h,.049,.002,'oxblood',38,.00189)
            self.line(.291*w,.237*h,.353*w,.28*h,.00131,'oxblood',.00194)
            self.inscription(.208*w,.29*h,.196*w,.023*h,'oxblood',6)
            self.line(.112*w,-.433*h,.255*w,-.39*h,.00172,'oxblood',.00192)
        ink='oxblood' if self.ink!='milk' else 'milk'
        self.frame(0,0,w-.024,h-.024,.0021)
        self.frame(0,0,w-.031,h-.031,.00079)
        self.line(-w*.458,h*.347,w*.455,h*.347,.0017)
        self.caption(['LE ROUAGE','CAL.  36','ANCRE','BARILLET'][k],0,.419*h,.051*h)
        self.caption(['Train de finissage','Coupe A - B','Levier','Ressort moteur'][k],0,.376*h,.028*h,ink,.129)
        self.gear(-.09*w,.046*h,w*.249,46-4*k,5+k)
        self.gear(.202*w,-.118*h,w*.119,19+2*k,4)
        self.gear(.227*w,.157*h,w*.087,13,4)
        self.dimension(-.09*w,.275*h,w*.511,'18,50')
        if k==0:
            self.dimension(.216*w,-.011*h,.18*w,'6,2')
            self.line(-.091*w,.139*h,-.255*w,.216*h,.0013,ink)
            self.line(-.255*w,.216*h,-.404*w,.216*h,.0013,ink)
            self.caption('A',-.383*w,.239*h,.017,ink)
            self.caption('B',.344*w,.191*h,.017,ink)
            self.caption('C',.373*w,-.148*h,.016,ink)
        # A section of the arbor, washers and a hatched bridge
        x,y=-.092*w,-.267*h
        self.line(-.41*w,y,.408*w,y,.00081)
        for s in (-1,1):
            self.line(-.376*w,y+.008*s,.075*w,y+.008*s,.00165)
            self.line(.075*w,y+.005*s,.229*w,y+.005*s,.00165)
            self.line(.226*w,y+s*.002,.308*w,y+s*.002,.0011)
        for f,w1,h1 in [(-.347,.023,.051),(-.232,.038,.02),(-.137,.024,.051),(.042,.012,.025),(.186,.036,.025),(.354,.041,.061)]:
            self.frame(w*f,y,w1,h1,.00121)
            for j in range(4):
                start=w*f-w1*.41+w1*j*.21
                self.line(start,y-.49*h1,start+w1*.23,y+.49*h1,.00091)
        self.frame(0,-.407*h,w-.024,h*.116,.0017)
        for j in (-.316,.06,.293): self.line(w*j,-h*.35,w*j,-h*.464)
        self.caption('Fig. '+str(k+3),-.122*w,-.407*h,.036*h)
        self.caption('N° '+str(27+k),-.387*w,-.409*h,.021*h,ink)
        self.caption('10 / 1',.371*w,-.401*h,.024*h)
        self.inscription(.073*w,-.419*h,.196*w,.043*h,ink,k+2)

    def note(self,i):
        w,h=self.w,self.h
        if i%5==2:
            album_print(self,i)
        elif i%5==3:
            self.frame(0,0,w*.89,h*.852,.0024,'oxblood')
            self.caption(str(270+i*4),0,.034*h,h*.361,'oxblood')
            self.line(-.33*w,-.226*h,.33*w,-.226*h,.0027)
            self.caption('RETRAIT',0,-.323*h,h*.105,'ink')
        elif i in (1,9,15):
            # postmark over a stamp and address
            xx,yy=.31*w,.242*h
            self.frame(xx,yy,.224*w,.308*h,.0025,'bottle')
            self.line(.234*w,yy,.38*w,yy,.243*h,'bottle')
            self.caption('25',xx,yy,.125*h,'paper')
            self.ring(.182*w,.158*h,.131*h,.0024,'oxblood',26,.0021)
            self.ring(.182*w,.158*h,.098*h,.00092,'oxblood',26,.0021)
            self.line(-.052*w,.335*h,-.052*w,-.352*h,.0015,'slate')
            for j in range(4):
                self.line(-.012*w,-(.031+j*.101)*h,.42*w,-(.031+j*.101)*h,.001,'slate')
                self.inscription(.01*w,-(.029+j*.1)*h,.365*w,.074*h,salt=j*41+i)
            self.caption('CARTE POSTALE',-.254*w,.288*h,.068*h,'oxblood')
            for j in range(5): self.inscription(-.443*w,(.139-j*.097)*h,.327*w,.066*h,salt=i*10+j)
        elif i==20:
            self.frame(0,0,w*.927,h*.854,.0012,'oxblood')
            self.caption('URGENT',0,.213*h,.22*h,'oxblood')
            self.inscription(-.373*w,-.168*h,.709*w,.192*h,'ink',49)
        else:
            ink=pick(['slate','ink','oxblood'])
            self.line(-w*.409,.257*h,.408*w,.257*h,.0027,ink)
            self.caption(['PARIS','AVIS','REÇU','FICHE','DEVIS','NOTE','RAPPEL'][i%7],0,.34*h,.122*h,ink)
            if i%2:
                self.frame(-.263*w,.018*h,w*.242,h*.328,.002,'oxblood')
                self.ring(-.263*w,.018*h,.09*w,.0024,'oxblood',18)
                self.caption(str(60+i),-.26*w,.022*h,.132*h,'oxblood',.08)
            for j in range(5):
                v=h*(.166-.115*j)
                x0=(-.094 if i%2 else -.379)*w
                self.line(x0,v,w*.369,v,.0013,'slate')
                self.inscription(x0,v+.001,w*u(.233,.433),h*.094,'ink',i*16+j)

def pinboard():
    b=Batch('Liege')
    b.box(2.184,-.441,1.646,.012,1.797,1.112,'cork',.002)
    for y in (.453,-1.334):
        b.box(2.166,y,1.646,.043,.042,1.138,'moulding',.005)
        b.box(2.144,y,1.646,.01,.012,1.135,'rubbed',.002)
    for z in (1.098,2.195):
        b.box(2.167,-.441,z,.04,1.811,.04,'walnut',.005)
        b.box(2.144,-.441,z,.013,1.813,.011,'brass',.002)
    for i,(y,z) in enumerate([(-.47,1.619),(-.112,1.345),(.28,1.849),(-1.02,1.803),(-.822,1.362)]):
        b.box(2.1773,y,z,.0008,u(.12,.253),u(.147,.254),'leather',0,(u(-.112,.084),0,0))
    for i in range(112):
        y,z=u(-1.28,.397),u(1.124,2.148)
        b.rod((2.179,y,z),(2.176,y,z),u(.001,.0031),'pitch',5)
    b.done()
    b=Batch('Epures')
    for k,(y,z,w,h,a,m) in enumerate([(-.163,1.831,.381,.533,.061,'paper'),(-.578,1.923,.31,.427,-.113,'ultramarine'),(-.87,1.428,.34,.438,.112,'aged'),(-1.099,1.952,.27,.369,-.056,'celadon')][:DRAWINGS]):
        Sheet(b,2.175-.002*k,y,z,w,h,a,m,.022).drawing(k)
    b.done()
    b=Batch('Courrier')
    slips=[(.178,1.514,.24,.17),(-.092,1.378,.267,.188),(-.444,1.562,.151,.187),(-.312,1.273,.136,.079),(-.67,1.536,.172,.252),
           (-.029,1.518,.182,.121),(-.512,1.33,.216,.138),(-.225,1.434,.124,.158),(-.33,2.075,.112,.086),(-.019,2.107,.127,.097),
           (-.865,1.842,.174,.236),(-1.187,1.464,.136,.19),(.056,1.964,.138,.179),(-.764,1.218,.13,.083),(-.187,1.26,.12,.107),
           (-.631,1.26,.158,.114),(-.762,2.031,.154,.12),(-.057,1.199,.118,.105),(-1.12,1.66,.12,.093),(-.639,1.783,.102,.144),(-.139,1.547,.134,.081)]
    for i,(y,z,w,h) in enumerate(slips[:NOTICES]):
        angle=u(-.239,.208)
        mat='paper' if i%5==2 else pick(['celadon','flax','rose','paper','aged','paper'])
        # Layer the tints by stock and generation of dispatch. Leave the
        # silver prints on photographic paper with a cream rebate.
        angle={0:-.143,1:.092,3:-.123,5:-.07,7:-.202,8:.145,9:.186,12:-.133,14:-.234,17:.161,20:-.167}.get(i,angle)
        mat={0:'buvard',1:'aged',3:'rose',5:'aerogramme',8:'paille',9:'celadon',10:'paille',11:'paille',13:'paille',14:'paille',15:'aged',16:'paille',18:'aged',20:'buvard'}.get(i,mat)
        lift=u(.006,.021)
        if i in (1,5,8,9,12,14,20):lift=[.020,.017,.022,.023][i%4]
        moves=i in (12,14,20)
        if moves:
            separate=Batch('Volet_'+str(i))
            separate.fixing=b
            start=len(C.objects)
        sh=Sheet(separate if moves else b,2.158-(i//4)*.005,y,z,w,h,angle,mat,lift)
        sh.note(i)
        if i in (0,1,3,5,8,9,14,20):
            foxing(sh,19+i*4,.57)
        if i in (3,8):
            for q in range(9):
                sh.line(-.414*w,-.378*h+q*.088*h,-.414*w,-.341*h+q*.088*h,.0013,'leather')
        if i==5:
            # Red and blue postal bars
            for q in range(14):
                sh.line((-.46+q*.067)*w,-.483*h,(-.431+q*.067)*w,-.446*h,.0031,'oxblood' if q%2 else 'ultramarine')
        if i==7:
            # Folded wire photo clip. The hook straddles the actual print.
            b.tube([sh.p(a,h*.5+t,d) for a,t,d in [(-.042,-.024,.003),(-.043,-.005,.003),(-.039,-.003,.003),(-.036,-.006,.003),(-.036,-.034,.003),(-.04,-.038,.003),(-.047,-.037,.003),(-.049,-.032,.003),(-.049,.001,.002),(-.046,.004,0),(-.038,.003,-.002),(-.035,-.019,-.003)]],.00121,'ormolu',5)
        if moves:
            separate.done()
            group=list(C.objects)[start:]
            sway_paper(group,sh.pin,i)
    b.done()

def electrics():
    b=Batch('Conduites')
    # Surface electric runs fastened to the lath wall
    x=R-.018
    runs=[((.498,.2),(.498,2.267)),((.498,2.267),(.498,2.63)),
          ((.498,2.63),(-.423,2.63)),((-.423,2.63),(-1.455,2.63)),
          ((-1.455,2.63),(-2.14,2.63)),((-1.455,2.63),(-1.455,1.394)),
          ((-1.455,1.394),(-1.455,.197)),((-2.14,2.63),(-2.14,1.426)),
          ((-2.14,1.426),(-2.14,.197)),((-1.455,1.394),(-2.14,1.394)),
          ((-.423,2.63),(-.423,2.85)),((-.423,2.85),(.49,2.85))]
    for i,(a,t) in enumerate(runs[:CONDUITS]):
        p,q=V((x,*a)),V((x,*t))
        d=(q-p).normalized()
        b.rod(p,q,.0092,'bottle' if i%4 else 'iron',12)
        for s in (.036,(q-p).length-.036):
            b.rod(p+d*s,p+d*(s+.021),.0112,'bronze',10)
        count=1 if i==10 else 4 if i in (0,1,5) else 3
        for j in range(count):
            v=p.lerp(q,(.48+j+u(-.085,.085))/count)
            b.rod(v-d*.006,v+d*.006,.012,'steel',10)
            w=V((0,d.z,-d.y))
            b.box(R-.01,v.y,v.z,.019,.038 if d.z else .013,.012 if d.z else .038,'bronze',.002)
            slotted(b,v+w*.015,.0027,'steel',n=7)
        if i in (2,6):
            for j in range(8):
                s=(q-p).length*.431+.005*j
                b.rod(p+d*s,p+d*(s+.0055),u(.011,.0125),'pitch' if j not in (1,6) else 'iron',10)
    b.done()
    b=Batch('Porcelaine')
    for i,(y,z) in enumerate([(.479,2.267),(.479,2.63),(-.423,2.63),(-1.455,1.394),(-2.14,1.426)][:PORCELAIN]):
        start=len(b.v)
        a=(R,y,z)
        b.turned(a,[(0,.056),(.011,.057),(.017,.053),(.021,.049)],'walnut',24,(-1,0,0))
        b.turned(a,[(.019,.048),(.028,.049),(.031,.046),(.033,.044),(.041,.042),(.049,.037),(.051,.032)],'milk',26,(-1,0,0))
        for s in (-1,1): slotted(b,(R-.051,y+s*.026,z),.0043,'brass',n=9)
        if i in (0,3,4):
            b.turned(a,[(.049,.022),(.054,.021),(.058,.018),(.062,.011)],'bronze',14,(-1,0,0))
            b.rod((R-.056,y,z),(R-.078,y,z-.012),.006,'brass')
            b.rod((R-.075,y,z-.01),(R-.09,y,z-.018),.009,'pitch',12,.013)
        if i==0:
            b.tube([(R-.0515,y-.033,z+.002),(R-.0517,y-.021,z+.007),(R-.0517,y-.015,z+.015),(R-.0517,y-.013,z+.014),(R-.0517,y-.01,z+.03),(R-.048,y-.009,z+.037)],.0011,'iron',5)
        if i==0: b.v[start:]=[(q[0],y+.79*(q[1]-y),z+.79*(q[2]-z)) for q in b.v[start:]]
    b.done()
    b=Batch('Fil_gainé')
    for j in range(2):
        b.tube([(R-.04-.002*j,.478-.891*i/39,2.622-(.063+.016*j)*sin(pi*i/39)+.014*j) for i in range(40)],.0048,'pitch' if j else 'copper')
    b.done()

def wall_tools():
    b=Batch('Outillage')
    for i in range(1,HOOKS-3):
        y=.32-.295*i
        x=2.121
        b.tube([(x,y+.018*cos(k*tau/20),2.326+.042*sin(k*tau/20)) for k in range(20)],.0023,'nickelage' if i%2 else 'cord',6,True)
        if i in (1,4):
            # long steel watchmaker's dividers
            b.rod((x+.015,y,2.289),(x-.012,y,2.289),.018,'bronze',15)
            slotted(b,(x-.013,y,2.289),.009,'ormolu',n=12)
            for s in (-1,1):
                d=.038 if i==1 else .064
                a=(x+s*.004,y+s*.006,2.284)
                t=(x+s*.004,y+s*d,2.127)
                b.rod(a,t,.0087,'nickelage',8,.0044)
                b.rod(t,(x+s*.002,y+s*(d+.011),2.081),.0044,'nickelage',8,.0009)
            b.rod((x,y-d-.005,2.201),(x,y+d+.005,2.201),.0029,'ormolu',8)
            b.rod((x,y+d,2.201),(x,y+d+.009,2.201),.008,'bronze')
        if i in (2,5):
            # 3 clock keys sharing a split ring
            for j in range(3):
                xx=x-.011*j
                ang=[.497,.013,-.327][j]
                t=V((xx,y,2.306-.008*j))
                d=V((0,sin(ang),-cos(ang)))
                s=V((0,cos(ang),sin(ang)))
                for sign in (-1,1):
                    b.tube([t+s*(.0123*sign+.012*cos(k*tau/18))+.012*d*sin(k*tau/18) for k in range(18)],.0038,'ormolu',6,True)
                b.turned(t,[(.008,.005),(.019,.006),(.022,.009),(.028,.009),(.029,.006),(.066,.006),(.067,.008),(.078,.008)],'ormolu' if j else 'nickelage',12,d)
        if i==3:
            b.box(x,y,2.13,.024,.031,.319,'rubbed',.003,(.05,0,0))
            for j in range(30): b.box(x-.0125,y-.007-.0005*j+.008,2.261-.009*j,.001,.015 if j%5 else .024,.0013,'pitch')
    b.done()

def umbrella():
    b=Batch('Pluie')
    x,y=E+.124,-1.816
    # Foot tray and hollow tin with raised ribs
    b.turned((x,y,0),[(.001,.027),(.001,.108),(.013,.109),(.025,.093),(.396,.105),(.402,.109),(.413,.108),(.414,.1),(.407,.098),(.401,.101),(.022,.087),(.022,.001)],'bottle',28,cap=False)
    for z in (.016,.053,.364,.402):
        r=.093+.029*z
        b.turned((x,y,z),[(0,r),(.003,r+.006),(.011,r+.006),(.013,r)],'brass',26)
    for j in range(12):
        q=tau*j/12
        b.rod((x+.094*cos(q),y+.094*sin(q),.065),(x+.104*cos(q),y+.104*sin(q),.36),.002,'bronze',5)
    # Furled fabric, spine and crooked handle
    def skin(a,t):
        r=.019+.046*t**.64+.008*sin(a*tau*11)
        q=tau*(a+.082*t)
        return (x+.051*t+r*cos(q),y-.11*t+r*sin(q),.191+.59*t+.037*t**9*cos(11*q+2))
    patch(b,skin,66,13,'pitch')
    for j in range(11):
        b.tube([skin((j+.214)/11,k/12) for k in range(13)],.002,'denim',5)
    b.rod((x,y,.172),(x+.062,y-.124,.872),.008,'iron')
    for h,r in ((.871,.015),(.793,.02),(.623,.061)):
        p=(x+.051*(h-.191)/.59,y-.11*(h-.191)/.59,h)
        b.turned(p,[(0,r),(.005,r+.001),(.026,r+.001),(.031,r)],'brass' if h>.74 else 'leather',16)
    b.tube([(x+.061,y-.182+.058*cos(k*pi/18),.883+.075*sin(k*pi/18)) for k in range(19)],.014,'rubbed',10)
    b.rod((x+.061,y-.24,.886),(x+.061,y-.24,.866),.0142,'brass')
    b.blob((x,y-.064,.0006),.099,.161,'water',31,.1,.114)
    for j in range(16):
        b.blob((x+u(-.066,.061),y+u(-.303,-.141),u(.00015,.00046)),u(.002,.01),u(.002,.013),'water',9)
    b.done()

def shoe_kit():
    b=Batch('Cirage')
    for i,(x,y,z) in enumerate([(1.518,-.244,0),(1.508,-.386,0),(1.508,-.385,.038),(.477,Y+.244,0),(.524,Y+.367,0),(.418,Y+.369,0),(.417,Y+.369,.039)][:POLISH]):
        r=u(.031,.046)
        b.turned((x,y,z),[(0,r-.002),(.004,r),(.031,r),(.035,r-.003)],pick(['green','oxblood','iron','bottle','garnet']),16)
        b.turned((x,y,z+.026),[(0,r+.001),(.002,r+.003),(.009,r+.003),(.012,r)],'brass' if i%3 else 'steel',18)
        b.rod((x,y,z+.038),(x,y,z+.039),r*.832,pick(['flax','ultramarine','garnet','kraft']),18)
        b.rod((x,y,z+.039),(x,y,z+.0394),r*.527,'bronze',18)
        if i<3:
            label('CIRAGE',(x,y,z+.03968),.012,'flax',(0,0,-1.28+i*.36))
            for k in range(2):
                b.turned((x,y,z+.006+.016*k),[(0,r+.0001),(.0018,r+.00036)],'cord',20)
            b.box(x-r-.002,y,z+.026,.011,.009,.005,'brass',.001)
    for i,(x,y,a) in enumerate([(1.52,-.568,.23),(.664,Y+.329,.61),(.807,Y+.251,-.266)][:BRUSHES]):
        b.box(x,y,.042,.057,.163,.026,'oak' if i!=1 else 'oxblood',.009,a)
        if not i:
            for s in (-1,1):
                xx=x-s*.062*sin(a)
                yy=y+s*.062*cos(a)
                b.rod((xx,yy,.054),(xx,yy,.056),.0052,'brass',8)
            b.box(x,y,.055,.031,.081,.0011,'bottle',0,a)
            label('SOIE',(x,y,.05574),.015,'aged',(0,0,a-pi/2))
            for sign in (-1,1):
                for j in range(2):
                    b.rod((x+sign*.019-.046*cos(j*pi)*sin(a),y+.046*cos(j*pi)*cos(a),.054),(x+sign*.019-.046*cos(j*pi)*sin(a),y+.046*cos(j*pi)*cos(a),.058),.0038,'bronze',7)
            def grip(s,t):
                return x+.018*(2*s-1)*cos(a)-.049*cos(pi*t)*sin(a),y+.018*(2*s-1)*sin(a)+.049*cos(pi*t)*cos(a),.055+.0335*sin(pi*t)+.003*sin(t*pi*4)
            patch(b,grip,4,15,'leather')
            for s in (.068,.932): b.tube([grip(s,t/16) for t in range(17)],.0017,'rubbed',6)
        for j in range(6):
            for k in range(19):
                xx=(j-2.5)*.0084
                yy=(k-9)*.0079
                q,t=x+xx*cos(a)-yy*sin(a),y+xx*sin(a)+yy*cos(a)
                b.rod((q,t,.03),(q+u(-.002,.002),t+u(-.002,.002),0),.0035,pick(['bronze','pitch','sap']),5,.0041)
    b.done()

def baskets():
    b=Batch('Corbeilles')
    # Narrow scrap basket fitted into the return, two larger wicker hampers at threshold.
    for i,(x,y,w,d,h) in enumerate([(1.498,-.856,.047,.139,.267),(1.404,Y-.474,.151,.195,.306),(-1.773,Y+.166,.181,.043,.343)][:BASKETS]):
        def pt(q,t,dr=0):
            a=.769+.231*t
            return (x+(w*a+dr)*cos(q),y+(d*a+dr)*sin(q),h*t+.003)
        b.add([pt(tau*k/22,0) for k in range(22)],[tuple(range(22))],'leather')
        b.tube([pt(tau*k/32,.011) for k in range(32)],.0068,'iron' if not i else 'leather',6,True)
        for j in range(22):
            q=tau*j/22
            b.rod(pt(q,0),pt(q,1),.0039,'jute' if i else 'bronze',5)
        for j in range(23 if not i else 16):
            t=(j+.51)/(23 if not i else 16)
            r=(.0046 if j<22 else .006) if not i else .0068
            b.tube([pt(tau*k/44,t,.0037*cos(k*pi/2+pi*j)) for k in range(44)],r,pick(['jute','oak','worn','jute']) if i else pick(['bronze','iron','brass']),5,True)
        for s in (-1,1):
            b.tube([(x+w*.56*cos(pi*j/12),y+s*d*.952,h+h*.12*sin(pi*j/12)) for j in range(13)],.005,'leather' if i else 'iron',6)
        # Faceted paper wads, with a twisted tongue emerging from each
        rd=random.Random(SEED+i*108)
        for j in range(17 if not i else 6):
            q=rd.uniform(-.69,.69)
            a=rd.uniform(-.36,.36)
            r=rd.uniform(.016,.029)
            p=V((x+w*a,y+d*q,h*rd.uniform(.777,1.064)))
            vs=[]
            n=9
            for k in range(6):
                v=k/5*pi
                for l in range(n):
                    t=tau*(l+.27*(k%2))/n
                    radius=rd.uniform(.53,1.09)
                    vs.append(p+r*radius*V((.84*sin(v)*cos(t),1.08*sin(v)*sin(t),1.37*cos(v))))
            fs=[]
            for v,t,k,l in quads(n,6):
                if v<n: fs.append((v,k,l))
                elif v>=4*n: fs.append((v,t,k))
                else: fs.extend([(v,t,k),(v,k,l)])
            m=rd.choice(['paper','rose','aged','kraft','flax'])
            b.add(vs,fs,m)
            if j%3:
                vs=[p+V((rd.uniform(-.012,.012),.038*(t/4-.5)+.006*k,k*rd.uniform(.021,.042))) for k in range(2) for t in range(5)]
                b.add(vs,[(t,t+1,t+6,t+5) for t in range(4)],m)
        if i==0:
            # A discarded reminder folded twice and protruding through the hoop
            def scrap(a,t,r=0):
                return x-.003-.017*t+.003*sin(16*a+3*t)-r,y-.102+.088*a+.017*t,h-.046+.143*t+.016*sin(3*a)+.004*cos(14*a+t)
            patch(b,scrap,19,8,'aged')
            for j in range(5): patch(b,lambda a,t:scrap(.116+a*.659,.682+.05*j+.008*t,.00093),15,1,'slate')
            patch(b,lambda a,t:scrap(.084+a*.798,.931+.019*t,.00124),15,1,'garnet')
            # roll of tracing paper
            def trace(a,t):
                radius=.0164+a*.003
                return x+.012+.006*t+radius*cos(8.7*a),y+.036+.019*t+radius*sin(8.7*a),.127+.226*t+.008*a
            patch(b,trace,38,4,'flax')
    b.done()

def newspapers():
    b=Batch('Gazettes')
    for i,(x,y,z,w,d,r) in enumerate([(1.519,-1.159,.003,.096,.198,.125),(1.526,-1.172,.01,.101,.179,-.065),
                                        (.124,-1.725,.003,.312,.422,-.26),(.179,-1.734,.009,.304,.423,.112),(-.872,-1.814,.003,.222,.304,.52)][:NEWS]):
        def pt(a,v,h=0):
            dx=w*(a-.5)
            dy=d*(v-.5)
            return x+dx*cos(r)-dy*sin(r),y+dy*cos(r)+dx*sin(r),z+h+.0029*abs(cos(a*5))+.021*max(0,(a+v-1.57)*2)**2
        patch(b,pt,12,10,'aged' if i%2 else 'flax')
        for k in (0,1):
            patch(b,lambda a,t:pt(a,k,-.002*t),12,1,'paper')
            patch(b,lambda a,t:pt(k,a,-.002*t),10,1,'paper')
        for j in range(4):
            for k in range(23):
                a=.051+j*.23
                t=.046+k*.0331
                ww=u(.119,.196)
                b.add([pt(a+s*ww,t+v*.009,.00062) for s,v in ((0,0),(1,0),(1,1),(0,1))],[(0,1,2,3)],'slate')
        for v in (.837,.961): patch(b,lambda a,t:pt(.037+.925*a,v+.011*t,.00066),9,1,'ink')
        label('LE SOIR' if i%2 else 'LA VILLE',pt(.494,.902,.001),w*.122,'ink',(0,0,r))
    b.done()

def wear():
    b=Batch('Semelles')
    d=(R-L)/ROWS
    # Let in three dutchmen across split ends
    for i,y,h in [(9,-1.91,.245),(31,-1.717,.237),(33,-.66,.146)][:PATCHES]:
        x=L+(i+.5)*d
        b.box(x,y,-.005,d-.006,h,.01047,'worn',.0016)
        for side in (-1,1):
            for sy in (-1,1):
                b.rod((x+d*side*.321,y+sy*h*.389,-.003),(x+d*side*.321,y+sy*h*.389,.00051),.004,'iron',7)
    for j in range(PRINTS):
        x=J+.351+.38*(j%2)+.192*sin(j*.741)
        y=Y+(u(.205,.77) if j%2 else u(-.841,-.246))
        a=u(-.627,.51)
        for k in range(5):
            t=k*.023
            b.blob((x-t*sin(a),y+t*cos(a),u(.00008,.00025)),.036*(1-.066*k),u(.004,.012),'sap' if k%3 else 'water',11,a,.41)
        for k in range(9): b.blob((x+u(-.056,.057),y+u(-.052,.132),u(.000061,.000227)),u(.002,.006),u(.003,.013),'sap',6)
    for j in range(SWING_ARCS):
        r=.719+.009*j
        def arc(a,v):
            t=.146+(pi-.292)*a
            return J+(r+v*.004)*cos(t),Y-(r+v*.004)*sin(t),.00032
        patch(b,arc,46,1,'worn')
    b.done()

def scraps():
    b=Batch('Balayures')
    for i in range(SCRAPS):
        r=u(-pi,pi)
        if i<53:
            x,y=E+u(.041,.115),u(-1.27,.394)
        elif i<64:
            x,y=u(-1.353,-1.221),u(-1.95,-1.529)
        else:
            x,y=u(-1.225,1.105),u(-2.19,-1.482)
        m=pick(['kraft','slate','worn','sap','brass','paper','aged','walnut'])
        w,d=u(.003,.012),u(.004,.031)
        if i%4:
            b.blob((x,y,u(.00045,.00111)),w,d,m,8,r,.411)
        else:
            b.tube([(x+d*t*cos(r),y+d*t*sin(r),.0015+.004*sin(t*6)**2) for t in [0,.25,.5,.75,1]],.0017,m,5)
    b.done()

def timber(key,colour,vertical,rough,grip=False):
    """Pores and latewood follow the same wandering growth lines.
    Finger polish is local, along the stile between the chain and the latch.
    """
    p=shade(key,colour,rough)
    nt=M[key].node_tree
    link=nt.links.new
    new=nt.nodes.new
    xyz=new('ShaderNodeTexCoord').outputs['Object']
    geo=new('ShaderNodeNewGeometry')
    def vec(op,a,b):
        q=new('ShaderNodeVectorMath')
        q.operation=op
        link(a,q.inputs[0])
        if isinstance(b,tuple): q.inputs[1].default_value=b
        else: link(b,q.inputs[1])
        return q.outputs[0]
    def m(op,a,b,c=False): return craft._math(nt,op,a,b,c)
    def stretch(a,s,t):
        return vec('MULTIPLY',a,(s,s,t) if vertical else (s,t,s))
    def tone(val,mid,amount):
        return m('ADD',.5,m('MULTIPLY',amount,m('SUBTRACT',val,mid)),True)
    def noise(pos,detail=3): return craft._noise(nt,1,detail,coords=pos,rough=.55)
    tongue=noise(stretch(xyz,10,5),3.5)
    curl=vec('MULTIPLY',tongue.outputs['Color'],(.009,.009,.009))
    grain=vec('ADD',xyz,curl)
    tone1=noise(stretch(grain,52,2.86),3.7).outputs[0]
    late=noise(stretch(grain,343,11.6),2).outputs[0]
    fine=noise(stretch(grain,1220,48),1.5).outputs[0]
    pores=tone(fine,.654,9.)
    swath=m('ADD',m('MULTIPLY',tone1,.6),m('MULTIPLY',late,.4))
    # Long streaks interrupted by small checks and tired shellac.
    patina=craft._mix_color(nt,tone(swath,.5,3.67),tuple(.413*i for i in colour),tuple(1.651*i for i in colour))
    adj=m('ADD',m('MULTIPLY',geo.outputs['Random Per Island'],.315),.83)
    hh=new('ShaderNodeHueSaturation')
    link(adj,hh.inputs['Value'])
    link(patina,hh.inputs['Color'])
    rgb=craft._mix_color(nt,m('MULTIPLY',pores,.69),hh.outputs[0],(.023,.019,.015))
    shine=m('ADD',rough,m('MULTIPLY',-.28,m('SUBTRACT',late,.48)))
    shine=m('ADD',shine,m('MULTIPLY',.22,pores))
    if grip:
        # Directional surface wear follows the natural bevel and fades into dirt.
        sep=new('ShaderNodeSeparateXYZ')
        link(xyz,sep.inputs[0])
        z=sep.outputs[2]
        fade=m('MULTIPLY',m('ABSOLUTE',m('SUBTRACT',z,1.284),None),1.39)
        hands=m('SUBTRACT',1,fade,True)
        normal=new('ShaderNodeSeparateXYZ')
        link(geo.outputs['True Normal'],normal.inputs[0])
        edge=m('MULTIPLY',m('ABSOLUTE',normal.outputs[0],None),m('ABSOLUTE',normal.outputs[1],None))
        spots=noise(stretch(xyz,52,23),5).outputs[0]
        wear=m('ADD',m('MULTIPLY',hands,.171),m('MULTIPLY',edge,.383))
        wear=m('ADD',wear,m('ADD',m('MULTIPLY',spots,.64),m('MULTIPLY',tongue.outputs[0],.36)))
        dry=tone(wear,.76,7.2)
        pale=craft._mix_color(nt,tone(fine,.51,2.8),(.179,.104,.055),(.494,.308,.159))
        rgb=craft._mix_color(nt,dry,rgb,pale)
        shine=m('ADD',m('SUBTRACT',shine,m('MULTIPLY',.087,hands)),m('MULTIPLY',dry,.204))
        if key in ('moulding','rubbed'):
            # Fine crazing and water specks on the stile, varying in size from
            # a few millimetres to clusters around the hand-height rub.
            spots2=noise(stretch(grain,164,91),3).outputs[0]
            zone=tone(m('ADD',m('MULTIPLY',spots2,.54),m('MULTIPLY',spots,.46)),.572,5.14)
            grainwash=craft._mix_color(nt,tone(late,.511,2.81),(.066,.023,.009),(.367,.216,.105))
            wash=m('MULTIPLY',zone,m('ADD',.18,m('MULTIPLY',.345,hands)))
            rgb=craft._mix_color(nt,wash,rgb,grainwash)
            shine=m('ADD',shine,m('MULTIPLY',wash,.351))
            # The downward stroke just below the catch leaves a much darker,
            # burnished band in the recess, about a handspan in height.
            edgez=m('ABSOLUTE',m('SUBTRACT',z,1.209),None)
            span=m('SUBTRACT',1.43,m('MULTIPLY',edgez,10.73),True)
            grease=m('MULTIPLY',span,tone(m('ADD',m('MULTIPLY',spots,.61),m('MULTIPLY',tongue.outputs[0],.39)),.49,4.31))
            rgb=craft._mix_color(nt,m('MULTIPLY',grease,.733),rgb,(.021,.017,.012))
            shine=m('SUBTRACT',shine,m('MULTIPLY',grease,.097))
        p.inputs['Coat Weight'].default_value=.127
        p.inputs['Coat Roughness'].default_value=.35
    link(rgb,p.inputs['Base Color'])
    link(shine,p.inputs['Roughness'])
    dent=m('SUBTRACT',m('ADD',swath,m('MULTIPLY',.239,fine)),m('MULTIPLY',.78,pores))
    bump=new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.62
    bump.inputs['Distance'].default_value=.000519
    link(dent,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    if grip or key=='walnut': craft.grime(M[key],amount=.41,height=.46)

def rotary_phone(z):
    """Early bakelite desk telephone, perched on the invoices."""
    r=shade('bakelite',(.032,.031,.027),.241,.057,(124,94,116),.000092,.32)
    r.inputs['Coat Weight'].default_value=.552
    r.inputs['Coat Roughness'].default_value=.133
    shade('ivorine',(.682,.553,.328),.332,.038,(82,72,53),.0001,.23)
    b=Batch('Telephone')
    # Local axes, right and away, follow the skew of the base.
    a=.317
    east=V((sin(a),-cos(a),0))
    back=V((cos(a),sin(a),0))
    up=V((0,0,1))
    ctr=V((1.774,-.218,z))
    def pt(x,y,h): return ctr+east*x+back*y+up*h
    for s in (-1,1):
        for j in (-1,1):
            b.rod(pt(.061*s,.051*j,0),pt(.061*s,.051*j,.01),.014,'pitch',10)
    def casting(rows,m):
        vs=[]
        for h,w,d,r,y in rows:
            for i,(s,j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for k in range(7):
                    q=pi*.5*(i+k/6)
                    vs.append(pt(s*(w-r)+r*cos(q),y+j*(d-r)+r*sin(q),h))
        fs=quads(28,len(rows))+[tuple(reversed(range(28))),tuple(range(len(vs)-28,len(vs)))]
        b.add(vs,fs,m,[True]*(len(fs)-2)+[False,False])
    casting([(.005,.094,.083,.022,0),(.008,.099,.087,.024,0),(.016,.099,.087,.024,0),(.021,.096,.085,.023,0)],'pitch')
    casting([(.019,.095,.084,.019,0),(.023,.097,.085,.02,0),(.03,.096,.084,.02,0),(.035,.092,.082,.019,0),
             (.038,.091,.079,.019,0),(.087,.079,.046,.016,.028),(.105,.076,.034,.013,.038),(.11,.073,.029,.012,.04)],'bakelite')
    # Dial with brass finger stop and inset ivory card
    q=.656
    normal=-back*cos(q)+up*sin(q)
    upright=back*sin(q)+up*cos(q)
    hub=pt(0,-.051,.063)
    def wheel(u,v,h): return hub+east*u+upright*v+normal*h
    b.turned(hub,[(-.014,.064),(-.007,.066),(.005,.066),(.008,.064),(.011,.063),(.012,.059)],'bakelite',52,normal)
    b.turned(hub,[(.01,.059),(.013,.059),(.015,.057),(.016,.054)],'ivorine',52,normal)
    b.turned(hub,[(.013,.059),(.016,.059),(.018,.058),(.018,.056),(.015,.055)],'brass',52,normal,False)
    b.turned(hub,[(.016,.035),(.02,.034),(.023,.03),(.024,.025)],'iron',44,normal)
    b.turned(hub,[(.022,.026),(.024,.026),(.026,.025),(.026,.023)],'brass',40,normal)
    b.rod(wheel(0,0,.025),wheel(0,0,.0266),.022,'paper',36)
    from mathutils import Matrix
    dial_rot=Matrix([east,upright,normal]).transposed().to_euler()
    label('14 - 73',wheel(0,0,.0272),.0086,'ink',dial_rot)
    for t in (-1,1): b.rod(wheel(-.018,.007*t,.027),wheel(.018,.007*t,.027),.00061,'oxblood',5)
    for i in range(10):
        q=.167+i*.525
        u1,v1=.0451*cos(q),.0451*sin(q)
        b.turned(wheel(u1,v1,.016),[(0,.0108),(.003,.011),(.0051,.0096),(.0056,.0084),(.004,.0078),(.001,.0081)],'steel',18,normal,False)
        b.rod(wheel(u1,v1,.017),wheel(u1,v1,.0175),.0083,'pitch',16)
        b.rod(wheel(u1,v1,.0176),wheel(u1,v1,.018),.0067,'ivorine',16)
        label(str((i+1)%10),wheel(u1,v1,.0184),.0109,'ink',dial_rot)
    b.tube([wheel(.046,-.047,.006),wheel(.047,-.044,.022),wheel(.042,-.035,.025),wheel(.032,-.027,.025)],.0035,'steel',8)
    # Raised fork and arched receiver
    for s in (-1,1):
        b.box(*pt(.057*s,.037,.121),.068,.022,.037,'bakelite',.005,a)
        for t in (-1,1):
            b.turned(pt(.056*s,.036+.026*t,.111),[(0,.011),(.031,.009),(.038,.007),(.041,.003)],'bakelite',14)
    vs=[]
    for i in range(45):
        t=i/22-1
        for j in range(18):
            q=tau*j/18
            f=.016+.009*abs(t)**2
            vs.append(pt(.114*t,.036+f*cos(q),.162-.031*t*t+f*.748*sin(q)))
    b.add(vs,quads(18,45),'bakelite',True)
    for s in (-1,1):
        p=pt(.103*s,.036,.137)
        axis=(up+.317*east*s+.133*back).normalized()
        b.turned(p,[(-.049,.03),(-.044,.034),(-.042,.036),(-.038,.035),(-.036,.032),(-.032,.033),(-.027,.032),(-.016,.026),(.006,.025),(.013,.023),(.018,.017),(.02,.009)],'bakelite',28,axis)
        b.turned(p,[(-.039,.035),(-.037,.0355),(-.036,.034)],'nickelage',28,axis,False)
        b.turned(p,[(-.044,.0346),(-.043,.0357),(-.042,.0356)],'brass',28,axis,False)
        b.turned(p,[(-.032,.0328),(-.031,.0332),(-.03,.0326)],'iron',28,axis,False)
        b.turned(p,[(-.051,.028),(-.05,.031),(-.047,.032)],'pitch',28,axis)
    b.done()
    b=Batch('Cordon')
    start=pt(-.114,.034,.146)
    join=pt(-.09,-.027,.038)
    from mathutils.geometry import interpolate_bezier
    def spline(ps,n):
        vs=[]
        for i in range(0,len(ps)-1,3):
            vs+=interpolate_bezier(*[V(p) for p in ps[i:i+4]],n+1)[:-1]
        return vs+[V(ps[-1])]
    spine=spline([start,pt(-.161,.031,.153),(1.741,-.054,1.109),(1.679,-.071,1.084),
                  (1.571,-.111,1.029),(1.535,-.083,.962),(1.481,-.11,.806),
                  (1.469,-.129,.681),(1.462,-.139,.532),(1.476,-.087,.559),
                  (1.485,-.036,.574),(1.491,-.046,.719),(1.527,-.067,.808),
                  (1.545,-.086,.961),(1.6,-.044,1.081),join],114)
    path=[]
    for i,p in enumerate(spine):
        v=(spine[min(i+1,len(spine)-1)]-spine[max(0,i-1)]).normalized()
        if not i: d=v.orthogonal().normalized()
        else: d=(d-d.dot(v)*v).normalized()
        k=i/(len(spine)-1)
        q=tau*61*k
        path.append(p+.0087*min(1,22*k,22*(1-k))*(d*cos(q)+v.cross(d)*sin(q)))
    b.tube(path,.00259,'bakelite',7)
    b.rod(start,spine[14],.005,'bakelite',9)
    for k in range(6):
        b.rod(spine[k*2],spine[k*2+1],.0078-.00036*k,'iron',8)
    b.rod(join,spine[-12],.005,'bakelite',9)
    # A small residual swing of the heavy free loop after the receiver is
    # replaced. Both ends and the cable over the top lip remain fixed.
    ob=b.done()
    ob.shape_key_add(name='Repos')
    ob.data.shape_keys.name='ROOM_Spire'
    key=ob.shape_key_add(name='Retour')
    key.slider_min=-1
    for point in key.data:
        w=min(1,max(0,(.851-point.co.z)/.319))
        point.co+=V((.003,.024,.00157))*w**1.34
    for frame in range(-3,129,2):
        key.value=.92*math.exp(-max(0,frame)*.039)*sin(.217*frame+1.04)
        key.keyframe_insert('value',frame=frame)
    ob.data.shape_keys.animation_data.action.name='ROOM_Fil_telephone'

def album_print(sheet,i):
    """Small silver prints of the lake. Rasterised procedurally at build time,
    with atmospheric perspective, reflected ripples and grain in the emulsion.
    """
    import numpy as np
    W,H=192,240
    rnd=np.random.default_rng(SEED+339*i)
    def texture(freq):
        p=rnd.normal(size=(freq+1,freq+1))
        xp=np.arange(W)*freq/W
        yp=np.arange(H)*freq/H
        xx=xp.astype(int)
        yy=yp.astype(int)
        q=p[:,xx]*(xx+1-xp)+p[:,xx+1]*(xp-xx)
        return q[yy,:]*(yy+1-yp)[:,None]+q[yy+1,:]*(yp-yy)[:,None]
    noise=.44*texture(4)+.25*texture(9)+.15*texture(18)+.08*texture(36)+.05*texture(72)+.03*texture(144)
    y,x=np.mgrid[0:1:complex(H),0:1:complex(W)]
    a=.96-.41*y+.31*noise+.1*x
    for j in range(3):
        ridge=.785-.129*j+.079*np.sin(x*5+1.4*j+i*.59)+.119*noise
        val=.51-.142*j+.08*noise+.14*np.maximum(0,ridge-y)
        if not j: val=val+np.clip(noise,.11,.95)*.65
        a=np.where(y<ridge,val,a)
    shore=.267
    # Foreground stucco houses below the high church spire
    def fill(mask,c): a[mask]=c
    def rect(l,b,r,t,c): fill((x>l)&(x<r)&(y>b)&(y<t),c)
    for j in range(13):
        X=.086*j+.021*rnd.uniform(-1,1)
        d=rnd.uniform(.042,.077)
        z=rnd.uniform(.335,.461)
        rect(X-d,shore,X+d,z,rnd.uniform(.34,.88))
        rect(X+d*.49,shore,X+d,z,rnd.uniform(.17,.31))
        fill((abs(x-X)<1.07*d)&(y>z)&(y<z+.062-.8*abs(x-X)),.175)
        for n in (-.74,-.21,.25,.63):
            for k in range(3):
                q=shore+.025+k*.045
                if q+.018<z: rect(X+n*d-.006,q,X+n*d+.006,q+.021,.115)
    p=.369+(.466 if i in (7,17) else 0)
    if i==12: p=.663
    rect(p-.069,.352,p+.069,.619,.751)
    rect(p+.017,.352,p+.069,.619,.293)
    fill((abs(p-x)<.081)&(y>.614)&(y<.873-3.26*abs(p-x)),.118)
    rect(p-.004,.838,p+.004,.914,.119)
    rect(p-.026,.889,p+.026,.895,.12)
    for q in (-.045,-.014,.042):
        rect(p+q-.009,.558,p+q+.009,.606,.154)
    r=((x-p+.026)**2+(y-.502)**2)**.5
    fill(r<.038,.174)
    fill(r<.026,.892)
    rect(p-.029,.501,p-.023,.527,.15)
    rect(p-.026,.499,p-.008,.504,.15)
    rect(0,shore-.01,1,shore+.008,.134)
    # water
    ky=int(H*shore)
    yi=(2*ky-np.arange(ky)[:,None]+rnd.normal(0,3,(ky,1))).astype(int)
    xi=np.clip(np.arange(W)[None,:]+rnd.normal(0,4,(ky,1)),0,W-1).astype(int)
    a[:ky,:]=a[yi,xi]*.64+.204+rnd.normal(0,.053,(ky,1))
    if i in (2,7):
        # A steam train crossing a masonry viaduct on a second summer trip
        sky=.91-.287*y+.22*noise
        for j in range(3):
            edge=.773-.159*j+.222*noise+.071*np.cos(x*6+j)
            sky=np.where(y<edge,.51-.15*j+noise*.144,sky)
        a[:,:]=sky
        shade_arch=np.minimum(np.remainder(x,.284),.284-np.remainder(x,.284))
        pier=(shade_arch<.027)|(((shade_arch-.142)/.119)**2+((y-.313)/.119)**2>1)&(y>.312)
        fill(pier&(y<.492),.276)
        rect(0,.46,1,.485,.162)
        for k in range(32):
            rect(k*.032,.482,k*.032+.005,.525,.096)
        rect(0,.518,1,.524,.157)
        for k in range(4):
            p=.074+.176*k
            rect(p,.49,p+.16,.592,.082)
            for q in range(4): rect(p+.012+q*.036,.538,p+.033+q*.036,.574,.57)
        rect(.777,.49,.943,.579,.071)
        rect(.8,.51,.858,.604,.082)
        rect(.899,.58,.916,.633,.092)
        mask=((x-.83)**2/1.86+(y-.671+.164*(x-.8))**2*4)
        fill((mask<.092+.03*texture(11))&(y>.647+.05*noise),.86)
        for k in range(8):
            mask=((x-.897+k*.03)**2+(y-.633-k*.01)**2)
            fill(mask<.0024+k*.0006,.763+noise[50,k]*.087)
    # Branching trees along shoreline
    for k in range(21):
        X=rnd.uniform(-.21,.092) if (k%3) else rnd.uniform(.914,1.21)
        d=rnd.uniform(.027,.099)
        h=rnd.uniform(.22,.64)
        rect(X-.007,.204,X+.007,h,.098)
        fill(((x-X)**2+(.415*(y-h))**2)<d*d*(1+.29*texture(65)),rnd.uniform(.052,.237))
    val=np.clip(a*(1-.51*((x-.49)**2+(y-.55)**2))+.047*rnd.normal(size=(H,W)),.087,.962)**1.79
    rgba=np.ones((H,W,4),dtype=np.float32)
    rgba[:,:,:3]=val[:,:,None]*np.array([.99,.822,.631])+.021
    key='Souvenir_'+str(i)
    img=bpy.data.images.new('ROOM_'+key,width=W,height=H,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    p=shade(key,(.52,.36,.19),.401)
    nt=M[key].node_tree
    tn=nt.nodes.new('ShaderNodeTexImage')
    tn.image=img
    nt.links.new(tn.outputs[0],p.inputs['Base Color'])
    b=Batch('Tirage_'+str(i))
    stride=14
    patch(b,lambda a,t:sheet.p((a-.5)*.883*sheet.w,(t-.456)*.809*sheet.h,.00115),stride,16,key)
    ob=b.done()
    uv=ob.data.uv_layers.new(name='ROOM_Contact')
    for loop in ob.data.loops:
        idx=loop.vertex_index
        uv.data[loop.index].uv=(idx%(stride+1)/stride,idx//(stride+1)/16)
    sheet.caption(['Annecy  51','Juin  59','Le lac   54','Août  62'][i//5],-.069*sheet.w,-.425*sheet.h,.086*sheet.h,'slate',.27)

def unanswered():
    b=Batch('A_repondre')
    rng.seed(SEED_MAIL)
    z=TOP
    for i in range(9):
        a=u(-.21,.172)
        w,d=u(.087,.113),u(.156,.246)
        m=pick(['aged','paper','kraft','flax','rose'])
        x,y=1.604+u(-.023,.014),u(-.59,-.524)
        def pt(t,v,h):
            return x+w*t*cos(a)-d*v*sin(a),y+w*t*sin(a)+d*v*cos(a),z+h
        b.box(x,y,z+.00098,w,d,.00194,m,.00052,a)
        b.add([pt(k,j,.00202) for k,j in [(-.49,.494),(.123,.014),(-.49,-.494)]],[(0,1,2)],'aged')
        for s in (-1,1):
            b.rod(pt(-.49,.49*s,.00217),pt(.116,.013*s,.00217),.00038,'slate',4)
        z+=.00238
    # top page is a small ruled telephone bill
    x,y=1.591,-.547
    a=-.093
    def bp(t,v,h=0):
        return x+t*cos(a)-v*sin(a),y+t*sin(a)+v*cos(a),z+h+.0016*(1+sin(25.1*v))+.00169*max(0,(-t-.019)*25)**2
    patch(b,lambda t,v:bp((t-.5)*.095,(v-.5)*.205),5,13,'paper')
    for i in range(7):
        t=.032-.011*i
        for k in range(7):
            v=-.095+.027*k
            b.rod(bp(t,v,.0004),bp(t,v+.027,.0004),.00042,'oxblood' if not i else 'slate',4)
    for v in (-.091,-.059,.03,.091):
        b.rod(bp(.032,v,.00063),bp(-.033,v,.00063),.00057,'oxblood',4)
    for j in range(5):
        t=.026-.011*j
        for i in range(6):
            v=-.074+.026*i
            b.box(*bp(t,v,.00081),.0025,u(.007,.018),.00053,'ink',0,a)
    b.done()
    spectacles(z+.0031)
    b=Batch('Plume')
    p=V((1.61,-.741,TOP+.007))
    v=V((-.375,-.927,0))
    b.turned(p,[(-.064,.003),(-.059,.006),(.017,.0068),(.023,.007),(.024,.0084),(.064,.0084),(.072,.006),(.073,.001)],'oxblood',16,v)
    for t in (-.053,.024,.03,.064):
        b.rod(p+v*t,p+v*(t+.002),.00863 if t>0 else .00624,'brass',14)
    b.tube([(1.61-.375*t,-.741-.927*t,TOP+h) for t,h in ((.067,.008),(.059,.016),(.03,.018),(.027,.015))],.0019,'brass',6)
    b.done()

def spectacles(z):
    b=Batch('Bésicles')
    a=.176
    p=V((1.589,-.527,z+.0141))
    r=V((sin(a),-cos(a),0))
    back=V((cos(a),sin(a),0))
    up=V((0,0,1))
    v=.843*back+.538*up
    def at(x,y,h=0): return p+r*x+v*y+h*up
    ma=shade('verre',(.687,.813,.82),.086,.214)
    ma.inputs['Alpha'].default_value=.168
    ma.inputs['Coat Weight'].default_value=.53
    for j in (-1,1):
        x=.034*j
        path=[at(x+.025*cos(tau*i/40),.0214*sin(tau*i/40)) for i in range(40)]
        b.tube(path,.00204,'brass',8,True)
        b.tube([q+up*.00131 for q in path],.00065,'brass',6,True)
        b.add(path,[tuple(range(40))],'verre')
        b.rod(at(.056*j,.008),at(.064*j,.008),.0026,'brass')
        b.rod(at(.064*j,.007,-.002),at(.064*j,.007,.002),.0023,'steel')
        b.tube([at(.064*j,.007),at(.063*j,.016,-.019),at(-.039*j,.029,-.027),at(-.052*j,.019,-.024),at(-.057*j,.015,-.021)],.002,'brass',7)
        b.rod(at(.012*j,.002),at(.008*j,.006,-.009),.00126,'brass',6)
        b.rod(at(.007*j,.006,-.008),at(.007*j,.006,-.015),.0023,'milk',7)
    b.tube([at(.011*cos(pi*i/12),.006+.005*sin(pi*i/12)) for i in range(13)],.00167,'brass',7)
    b.done()

def left_in_lock():
    b=Batch('Clef')
    x,y,z=1.501,-.283,.536
    v=(-1,0,0)
    b.turned((x,y,z),[(-.011,.021),(0,.023),(.003,.021),(.004,.017)],'bronze',20,v)
    b.turned((x,y,z),[(.003,.017),(.0051,.016),(.0054,.013),(.0056,.011)],'brass',20,v)
    b.rod((x-.003,y,z),(x-.008,y,z),.0085,'pitch',18)
    b.box(x-.006,y,z-.009,.003,.009,.018,'pitch',.0006)
    b.turned((x,y,z),[(.005,.005),(.041,.005),(.043,.008),(.047,.008),(.048,.006),(.052,.006)],'steel',14,v)
    for j in (-1,1):
        b.tube([(x-.063+.014*cos(tau*i/20),y+j*.012+.012*sin(tau*i/20),z) for i in range(20)],.0033,'brass',7,True)
    b.tube([(x-.066+.019*cos(tau*i/24),y,z-.019+.02*sin(tau*i/24)) for i in range(24)],.0018,'steel',7,True)
    b.v=[(x+.59*(p[0]-x),p[1],p[2]) for p in b.v]
    b.done()
    b=Batch('Etiquette')
    p=V((x-.03953,y,z-.038))
    theta=.174
    u1=V((-.204,-.979,0))
    d=V((-.089,-sin(theta),-cos(theta)))
    n=u1.cross(d).normalized()
    def pt(t,v,h=0): return p+u1*t+d*v+n*h
    outline=[(-.019,.007),(-.009,-.006),(.009,-.006),(.019,.007),(.019,.072),(-.019,.072)]
    vs=[pt(t,v,h) for h in (0,.0021) for t,v in outline]
    b.add(vs,quads(6,2)+[(5,4,3,2,1,0),(6,7,8,9,10,11)],'celadon')
    b.rod(pt(0,.001,.003),pt(0,.001,-.001),.0053,'brass')
    b.rod(pt(0,.001,-.001),pt(0,.001,-.0015),.0023,'pitch')
    for t in [-.015,.015]: b.rod(pt(t,.011,-.0002),pt(t,.067,-.0002),.0008,'ink',4)
    # Inked '37'
    for xx,inds in [(-.007,[0,1,2,3,4]),(.007,[0,1,5])]:
        ps=[pt(t+xx,v+.026,-.00034) for t,v in [(-.004,0),(.004,0),(0,.009),(.004,.018),(-.004,.018),(-.003,.018)]]
        b.tube([ps[i] for i in inds],.0012,'ink',6)
    ob=b.done()
    for vert in ob.data.vertices: vert.co-=p
    ob.location=p
    for f in range(-2,126,3):
        ob.rotation_euler.x=.105*sin(f*.238+.33)*(.69+.31*sin(f*.11))+.017*cos(.482*f)
        ob.rotation_euler.z=.125*sin(f*.155+.861)+.08
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name='ROOM_Draught'


def drawer_wear(b,num,x,y,z,h,d):
    r=random.Random(SEED+num+740)
    rnd=r.uniform
    # thumbnail scuffs along the step. The darker field next to a pull is hand grime.
    for j in range(24):
        a=y+rnd(-.393,.424)*d
        k=z+r.choice([-1,1])*(h-.035)*.5
        l=rnd(.0021,.023)
        p=x-.00614
        b.add([(p,a,k-.0021),(p,a+l*.33,k-.0034),(p,a+l,k-.0016),(p,a+l*.77,k-.001),(p,a,k-.0016)],[(0,1,2,3,4)],r.choice(['rubbed','oak','worn','pitch']))
    for j in range(19):
        t=rnd(0,tau)
        width=rnd(.0004,.0017)
        length=rnd(.003,.019)
        a=y+cos(t)*rnd(.023,.059)
        k=z+sin(t)*rnd(.007,.031)
        b.add([(x-.00616,a,k),(x-.00616,a+length,k+length*.244),(x-.00616,a+length*.34,k+width+length*.11)],[(0,1,2)],r.choice(['sap','pitch','bronze','rubbed']))
    # polished beads and morticed drawer join
    for j in (-1,1):
        b.box(x-.004,y,z+j*(h-.036)*.5,.006,d-.044,.006,'moulding' if j<0 else 'walnut',.0018)
        b.box(x-.004,y+j*(d-.039)/2,z,.006,.005,h-.036,'moulding',.0018)
    if num not in (3,7,10):
        y1=y+d*.295
        for side in (-1,1):
            b.box(x-.0143,y1,z+.009+side*.0195,.0024,.106,.0028,'bronze',.00052)
            b.rod((x-.012,y1+side*.056,z+.009),(x-.0162,y1+side*.056,z+.009),.0036,'steel',10)
            b.box(x-.0163,y1+side*.056,z+.009,.0006,.0052,.00091,'pitch',0,(rnd(0,pi),0,0))
    if num in (3,7,10):
        y1=y+d*.295
        b.box(x-.00616,y1,z+.009,.0005,.123,.051,'leather')
        for i in (-1,1): b.rod((x-.006,y1+i*.052,z+.009),(x-.0073,y1+i*.052,z+.009),.0034,'pitch',8)
    if num in (6,10):
        for j in (-1,1):
            for s in (-1,1):
                p=y+.04*s
                k=z+.014*j
                b.rod((x-.006,p,k),(x-.007,p,k),.0037,'iron',7)
    if num in (0,2,4,5,8,11):
        b.tube([(x-.014-.038*sin(pi*k/20),y+.05*cos(pi*k/20),z-.023) for k in range(21)],.0022,'brass',6)
    if num in (1,6):
        p=y-d*.5+.002
        # dovetail ends cut into the side
        for k in range(4):
            q=z+(k-1.5)*.021
            b.add([(x+.007,p,q-.006),(x+.036,p,q-.009),(x+.036,p,q+.009),(x+.007,p,q+.006)],[(0,1,2,3)],'rubbed')

def countertop_wear():
    b=Batch('Reflets')
    rnd=random.Random(SEED+212)
    # old brass on the leading edge is worn through in the middle
    for y0,y1 in [(-1.288,-.792),(-.786,-.336),(-.328,.497)]:
        y=.5*(y0+y1)
        b.box(1.5577,y,TOP-.034,.0043,y1-y0,.009,'bronze',.0012)
        for i in range(4): slotted(b,(1.5556,y0+.021+(y1-y0-.044)*i/3,TOP-.034),.0031,'brass',n=9)
        for j in range(15):
            yy=rnd.uniform(y0,y1-.02)
            zz=TOP-.034+rnd.uniform(-.003,.001)
            b.add([(1.55541,yy,zz),(1.55541,yy+.016,zz+.001),(1.55541,yy+.01,zz+.002),(1.55541,yy,zz+.00077)],[(0,1,2,3)],'brass')
    for i in range(210):
        y=rnd.uniform(-1.004,.502)
        x=rnd.uniform(1.565,1.676)
        l=rnd.uniform(.004,.066)
        v=rnd.uniform(.00032,.00146)
        dz=rnd.uniform(-.004,.004)
        z=TOP+rnd.uniform(.00004,.00016)
        m=rnd.choice(['worn','sap','rubbed','walnut','oak','leather'])
        if i%2:
            b.add([(x,y,z),(x+l,y+dz,z),(x+.44*l,y+v,z)],[(0,1,2)],m)
        else:
            z=TOP-rnd.uniform(.003,.046)
            b.add([(1.55841,y,z),(1.55841,y-.44*l,z+v),(1.55841,y-l,z+dz)],[(0,1,2)],m)
    # Tiny, dull nail lines on the two stiles
    for y in (-.048,-.682):
        for j in range(4):
            z=.22+j*.156
            slotted(b,(1.6177,y,z),.0042,'bronze',n=10)
            for s in (-1,1):
                b.rod((1.618,y+s*.009,z-.062),(1.618,y+s*.009,z+.064),.001,'rubbed',6)
    b.done()

def mail_details(b,i,j,x,y,z,w,d,h,a,pt):
    """Separate, faded labels and solder-red sealing wax under the string."""
    silk='cord' if i%3 else 'sap'
    if i==0: silk='oxblood' if j==0 else 'cord'
    def local(t,v,f): return pt(t,v,h+f)
    for sign in (-1,1):
        b.tube([local(sign*.029*(1-cos(q*pi/10)),.015*sin(q*pi/10)+sign*.006,.003+.009*sin(q*pi/20)**2) for q in range(20)],.00156,silk,5,True)
        b.tube([local(sign*f1,sign*f2,k) for f1,f2,k in [(0,0,.005),(.011,.026,.007),(.029,.034,.005),(.044,.047,.0015),(.052,.058,.002)]],.00177,silk,5)
    b.turned(local(0,0,0),[(0,.01),(.003,.011),(.006,.008),(.008,.003)],'oxblood',16)
    if j>1: return
    # folded end and inked docket
    x0=-w*.5
    def flap(v,q,off=0): return pt(x0-off,v,h*q)
    def mark(v,q,d1,d2,m,k):
        b.box(*flap(v,q,k),.0007,d1,d2,m,0,a)
    for sign in (-1,1):
        b.tube([flap(sign*.482*d,.921,.001),flap(sign*.203*d,.491,.001),flap(sign*.021*d,.399,.001)],.00075,'leather',4)
        b.tube([flap(sign*.472*d,.081,.001),flap(sign*.201*d,.491,.001)],.00071,'sap',4)
    if i in (0,2):
        mark(.213*d,.562,.317*d,.457*h,'paper' if i==2 else 'aged',.0014)
        mark(.213*d,.562,.301*d,.37*h,'oxblood',.00191)
        mark(.213*d,.562,.287*d,.31*h,'flax',.00242)
        label('PAYÉ' if i else 'N° 129',flap(.213*d,.562,.003),.011,'oxblood',(pi/2,0,a-pi/2))
    else:
        mark(.183*d,.515,.269*d,.415*h,'celadon',.0014)
        for k in range(5): mark(.183*d,.34+k*.079,.18*d-.001*k,.0012,'ink',.0022)
    b.turned(flap(0,.565,.001),[(0,.012),(.002,.012),(.005,.011),(.006,.008)],'garnet' if i%2==0 else 'bronze',14,(-cos(a),-sin(a),0))
    b.rod(flap(0,.565,.006),flap(0,.565,.0076),.0064,'oxblood',12)

def neck_tickets(b,i,x,y,z,r,h):
    if i not in (0,2,6,10,12,14): return
    for j in range(3):
        b.turned((x,y,z+h*.85+j*.0032),[(0,.411*r),(.0014,.438*r),(.003,.411*r)],'cord' if j!=1 else 'leather',18)
    if i in (12,14):
        a=.543 if i==14 else .287
        d=V((-cos(a),-sin(a),0))
        w=V((sin(a),-cos(a),0))
        p=V((x,y,z+h*.68))+d*(r+.004)
        b.tube([V((x,y,z+h*.87))+d*r*.421,p+V((.004,0,.013)),p],.0014,'cord',6)
        def tt(x1,z1,t=0):
            return p+w*(x1-.121*z1)-V((0,0,z1))+d*(t+z1*.033)
        poly=[(-.014,.009),(-.005,-.005),(.004,-.005),(.014,.009),(.014,.051),(-.014,.051)]
        b.add([tt(k,t,.001) for k,t in poly],[(0,1,2,3,4,5)],'paper')
        b.rod(tt(0,.002,.001),tt(0,.002,.003),.0034,'bronze',8)
        for k in range(4):
            b.rod(tt(-.011,.023+k*.005,.0017),tt(.01-k*.003,.023+k*.005,.0017),.00059,'ink',4)
        b.rod(tt(-.011,.015,.0017),tt(.01,.015,.0017),.00147,'oxblood',5)
    else:
        b.turned((x,y,z+h),[(-.009,r*.41),(-.004,r*.461),(.005,r*.454),(.007,r*.346)],'oxblood' if i%3==0 else 'bronze',20)

def packing_corner():
    """The small bits one leaves after wrapping an order on the counter."""
    b=Batch('Timbres')
    p=V((1.601,.32,TOP))
    b.turned(p,[(0,.031),(.002,.032),(.007,.03),(.009,.018),(.057,.018),(.061,.029),(.067,.03),(.07,.016)],'rubbed',20)
    b.turned(p,[(.007,.024),(.012,.028),(.059,.026),(.062,.023)],'jute',18)
    for i in range(14):
        h=.012+.0032*i
        b.tube([(p.x+.0271*cos(tau*j/20),p.y+.0271*sin(tau*j/20),TOP+h+.003*sin(tau*j/20+.34*i)) for j in range(20)],.0016,'cord' if i%3 else 'canvas',5,True)
    b.rod((p.x,p.y,TOP+.07),(p.x,p.y,TOP+.0703),.008,'pitch',14)
    # A strand slipping over the edge
    b.tube([(p.x-.027,p.y,TOP+.029),(1.583,.304,TOP+.011),(1.565,.275,TOP+.003),(1.557,.257,TOP-.004),(1.549,.24,TOP-.063),(1.551,.232,TOP-.118),(1.549,.238,TOP-.127)],.00149,'cord')
    b.box(1.605,.401,TOP+.005,.056,.071,.01,'ultramarine',.002,.133)
    b.box(1.605,.401,TOP+.011,.046,.055,.002,'aged',.00076,.133)
    b.turned((1.605,.401,TOP+.011),[(0,.02),(.004,.021),(.008,.017),(.014,.018),(.019,.01)],'brass',18)
    b.turned((1.605,.401,TOP+.028),[(0,.009),(.024,.008),(.027,.013),(.035,.017),(.05,.019),(.059,.016),(.063,.009)],'oxblood',18)
    # Postage strips on the side of the top parcel below, paper fragments on oak
    for i in range(8):
        a=sin(i*14.31)
        x,y=1.586+.019*a,.185+.027*cos(5*i)
        b.box(x,y,TOP+.0008+.00012*i,.015,.023,.00037,'paper',0,a)
        b.box(x,y,TOP+.00109+.00012*i,.012,.019,.00035,'ultramarine' if i%2 else 'oxblood',0,a)
        b.rod((x,y,TOP+.00133+.00012*i),(x,y,TOP+.00146+.00012*i),.0041,'flax',10)
    b.done()

def fob():
    """Watch fob awaiting its repair. Hung from an isolated tack on the board."""
    b=Batch('Chainette')
    x,y,z=2.119,.072,1.823
    # A double Albert chain with staggered oval links
    b.rod((2.18,y,z),(x-.006,y,z),.0025,'bronze',9)
    b.turned((x,y,z),[(0,.003),(.005,.007),(.007,.0075),(.009,.005)],'brass',12,(-1,0,0))
    for k in range(2):
        for i in range(21-k*6):
            t=i/(20-6*k)
            q=V((x+.004*k,y+(.019 if k else -.012)*(1-math.exp(-10*t)),z-.0078*i))
            a=(i%2)*pi/2+.351+.635*sin(2*t)
            v=V((cos(a),sin(a),0))
            b.tube([q+.00365*v*cos(tau*j/12)+V((0,0,.00596*sin(tau*j/12))) for j in range(12)],.00117,'brass' if (i+k)%3 else 'bronze',5,True)
        if not k:
            p=q+V((0,0,-.031))
            b.tube([p+V((0,.007*cos(tau*j/16),.023+.008*sin(tau*j/16))) for j in range(16)],.00152,'brass',6,True)
            b.turned(p,[(-.004,.014),(-.002,.018),(.002,.018),(.004,.016),(.005,.014)],'brass',24,(-1,0,0))
            b.turned(p,[(.003,.013),(.0054,.012),(.006,.01)],'oxblood',24,(-1,0,0))
            for j in range(8):
                a=j*tau/8
                b.rod(p+V((-.0062,.003*cos(a),.003*sin(a))),p+V((-.0062,.008*cos(a),.008*sin(a))),.00088,'brass',6)
        else:
            b.tube([q+V((0,.006*cos(tau*j/18),.006*sin(tau*j/18)-.006)) for j in range(18)],.00149,'steel',5,True)
            b.rod(q+V((0,0,-.011)),q+V((0,0,-.028)),.0029,'brass',8)
            b.rod(q+V((0,.021,-.024)),q+V((0,-.018,-.032)),.0025,'brass',8)
    b.done()

def chips():
    """Chalked lime, plaster holidays around the coat rail, hairline cracks."""
    b=Batch('Badigeon')
    rnd=random.Random(SEED+14)
    shade('undercoat',(.328,.248,.166),.748,.01,(53,35,37),.00053,.57)
    shade('chalk',(.498,.427,.316),.815,.01,(40,84,26),.0008,.396)
    for y,z in [(.438,2.45),(.421,2.29),(.471,2.159),(.499,1.12),(-.38,2.42),(-.297,2.56)]:
        for i in range(16):
            x=R-rnd.uniform(.00013,.00049)
            q=y+rnd.uniform(-.045,.032)
            t=z+rnd.uniform(-.041,.048)
            w,h=rnd.uniform(.005,.021),rnd.uniform(.006,.044)
            vs=[(x,min(.537,q+w*cos(k*tau/11)*rnd.uniform(.59,1)),t+h*sin(k*tau/11)*rnd.uniform(.53,1)) for k in range(11)]
            b.add(vs,[tuple(range(11))],rnd.choice(['chalk','undercoat','undercoat']))
    for y,z in [(.432,2.452),(-.327,2.451),(-.077,2.68)]:
        p=V((R-.0001,y,z))
        for i in range(22):
            q=p+V((0,rnd.uniform(-.012,.009),rnd.uniform(.004,.018)))
            b.rod(p,q,.00051*(1.71-i/23),'sap' if i%5 else 'slate',5)
            if i in (4,9):
                v=p.copy()
                for j in range(6):
                    d=v+V((0,rnd.uniform(-.011,-.004),rnd.uniform(-.008,.014)))
                    b.rod(v,d,.00047,'sap',4)
                    v=d
            p=q
    for i in range(15):
        y=rnd.uniform(-.748,.41)
        z=rnd.uniform(2.454,2.614)
        b.rod((R,y,z),(R-.0006,y,z),.0047,'undercoat',9)
        b.rod((R,y,z),(R-.001,y,z),.0026,'pitch',7)
    b.done()

def hinge_mortises():
    """Scars where the inward opening hinge used to be, a screw still broken off."""
    b=Batch('Anciennes_paumes')
    r=random.Random(SEED+911)
    for z in (.364,1.493,2.083):
        x,y=J-.00261,Y+.064
        b.box(x,y,z,.0014,.036,.119,'bronze',.00051)
        b.box(x+.00043,y,z,.0011,.034,.113,'worn',.00047)
        for j in range(5):
            yy=y+r.uniform(-.014,.014)
            k=z+r.uniform(-.048,.048)
            b.add([(x+.0011,yy,k),(x+.0011,yy+.0014,k-.012),(x+.0011,yy-.0008,k-.0037)],[(0,1,2)],'leather')
        for j in (-1,0,1):
            q=y+.006*(1 if j else -1)
            t=z+.041*j
            for k in range(3):
                rad=[.0071,.0059,.0037][k]
                vs=[(x+.00104+k*.00014,q+rad*r.uniform(.836,1.126)*cos(i*tau/16),t+rad*r.uniform(.893,1.083)*sin(i*tau/16)) for i in range(16)]
                b.add(vs,[tuple(range(16))],['rust','bronze','pitch'][k])
            if j==1:
                b.rod((x+.0013,q,t),(x+.00223,q,t),.0043,'steel',16)
                b.box(x+.00227,q,t,.00021,.0075,.0013,'pitch',0,(.44,0,0))
            for k in range(17):
                a=r.uniform(0,tau)
                s=r.uniform(.003,.012)
                b.add([(x+.00141,q+.005*cos(a),t+.005*sin(a)),(x+.00141,q+.0055*cos(a+.108),t+.0055*sin(a+.108)),(x+.00141,q+s*cos(a),t+s*1.26*sin(a))],[(0,1,2)],r.choice(['bronze','rust','walnut','rubbed']))
        for j in range(32):
            t=z+r.choice([-1,1])*r.uniform(.051,.065)
            q=y+r.uniform(-.018,.018)
            s=r.uniform(-.016,.016)
            b.add([(x+.0011,q,t),(x+.00111,q+.0012,t+.001),(x+.0011,q+.00064,t+s)],[(0,1,2)],r.choice(['walnut','rust','rubbed','pitch']))
    b.done()
    b=Batch('Rebouchage')
    # Splintered and overpainted screw holes on the closing jamb
    x=K+.02078
    for z in [1.56,1.729]:
        for j in (-1,1):
            y=Y-.014+j*.013
            for i in range(20):
                t=r.uniform(0,tau)
                q=r.uniform(.004,.0079)
                b.add([(x,y+.004*cos(t),z+.004*sin(t)),(x,y+.004*cos(t+.32),z+.004*sin(t+.32)),(x,y+q*cos(t),z+q*1.69*sin(t))],[(0,1,2)],r.choice(['rust','rubbed','moulding','pitch']))
            if j==1 and z==1.729:
                b.rod((x+.001,y,z),(x-.00039,y,z),.0034,'worn',11)
    # Several generations of abrasion along the edge of the strike
    for j in range(102):
        zz=r.gauss(1.22,.031)
        v=r.uniform(.003,.013)
        yy=Y+r.uniform(-.086,-.077)
        p=K+.00127
        d=r.uniform(.00016,.00123)
        b.add([(p,yy,zz),(p,yy+v*.661,zz+d),(p,yy+v,zz+1.59*d),(p,yy+v*.738,zz+1.876*d)],[(0,1,2,3)],r.choice(['rubbed','leather','oak','walnut','pitch']))
    b.done()

def bell_contact():
    """Old wired door contact set in the stop. Oxide, shims and cloth insulation."""
    b=Batch('Contact')
    r=random.Random(1103)
    x,y,z=K+.0215,Y+.0134,1.487
    a=(-1,0,0)
    # A pair of cloth-covered wires, fixed with saddles and tapered in at the top
    for j in (-1,1):
        def lead(t):
            h=1.516+.616*t
            wobble=.00074*sin(37*t+.51)+.0008*cos(13*t)
            return (x-.00358-.00189*sin(h*82+.27)*j-.0013*sin(t*14)**2,
                    y+.005+.00232*j*cos(h*82+.27)+wobble, h)
        b.tube([lead(i/112) for i in range(113)],.00156,'oxblood' if j==1 else 'canvas',6)
    for h in [1.582,1.804,2.036]:
        b.box(x-.00368,y+.005,h,.0083,.016,.0058,'bronze',.0011,(.118,0,0))
        b.box(x-.00778,y+.005,h,.0014,.0141,.0042,'ormolu',.00048,(.118,0,0))
        for s in (-1,1):
            b.rod((x-.00772,y+.005+.0057*s,h+.00061*s),(x-.009,y+.005+.0057*s,h+.00061*s),.00155,'steel',9)
    # Frayed ends to a once black taped joint
    for i in range(7):
        h=1.695+i*.0037
        b.rod((x-.0037,y+.0048,h),(x-.0036,y+.0047,h+.0041),.00445+r.uniform(0,.0006),'pitch' if i%3 else 'iron',10)
    b.tube([(x-.007,y+.0044,1.699),(x-.009,y+.008,1.693),(x-.0094,y+.0082,1.689)],.00053,'flax',5)
    # Ebonite plinth, cast ceramic cover, brass plunger, recessed collar
    b.box(x-.0011,y,z,.0042,.032,.084,'pitch',.0018)
    b.box(x-.0033,y,z,.0033,.03,.082,'brass',.00134)
    b.box(x-.0048,y,z,.0031,.0277,.079,'bronze',.00127)
    b.box(x-.00633,y,z,.0013,.025,.076,'ormolu',.00046)
    for j in (-1,1):
        keeper_screw(b,(x-.0069,y,z+.031*j),.00335,'steel' if j>0 else 'brass',.373 if j>0 else 1.774)
    p=V((x,y,z))
    b.turned(p,[(.0059,.0162),(.008,.01662),(.0111,.0154),(.012,.014),(.014,.0135),(.0143,.012)],'ivorine',32,a)
    b.turned(p,[(.014,.011),(.0148,.0114),(.0153,.0102),(.0148,.0096),(.014,.008)],'nickelage',28,a)
    b.turned(p,[(.0139,.0094),(.015,.0094),(.016,.0086),(.016,.0073)],'pitch',24,a)
    b.turned(p,[(.0158,.0069),(.0182,.0071),(.0189,.0062),(.0192,.0042),(.01931,.002)],'ormolu',28,a)
    b.tube([(x-.01437,y+.008,z-.0068),(x-.01407,y+.0106,z-.0079),(x-.0141,y+.0103,z-.0085),
            (x-.012,y+.01084,z-.0092),(x-.0109,y+.0115,z-.01),(x-.008,y+.0128,z-.0108)],.00031,'pitch',4)
    for s in (-1,1):
        for t in (-1,1):
            b.rod((x-.00705,y+.011*t,z+.017*s),(x-.00705,y+.011*t,z+.034*s),.00037,'bronze',5)
    b.done()
    b=Batch('Vieux_vernis')
    # Losses from the arris, lying on the flat and the diagonal of the bevel.
    def flake(x,y,z,w,h,m,k=0):
        n=13
        vs=[]
        for i in range(n):
            scale=r.uniform(.48,1.26)
            d=cos(i*tau/n)*w*scale
            vs.append((x+k*d,y+d,z+sin(i*tau/n)*h*scale))
        b.add(vs,[tuple(range(n))],m)
    for j in range(95):
        f=r.choice([.0433,.0442,.0851,.047,.083])
        zz=r.uniform(.91,1.962)
        wid=r.uniform(.00039,.00188)
        h=r.uniform(.0018,.018)
        mat=r.choice(['worn','rubbed','walnut','rust','leather'])
        for i in range(3):
            flake(K+.00093-i*.00005,Y+f+r.uniform(-.001,.001),zz+r.uniform(-.008,.008),wid*r.uniform(.3,1.32),h*r.uniform(.3,1.21),mat)
        if j%3==1: flake(K+.00076,Y+f,zz,wid*.48,h*.51,'jaune')
    for j in range(76):
        zz=r.uniform(.855,1.787)
        f,k=r.choice([(.04,-1),(.088,1)])
        flake(K+.00238,Y+f,zz,.00092,r.uniform(.002,.019),r.choice(['jaune','rubbed','worn','rust']),k)
    for j in range(23):
        f=r.choice([.042,.0857])
        zz=r.choice([r.uniform(.947,1.238),r.uniform(1.348,1.865)])
        for k in range(10):
            d=r.uniform(.00052,.0039)
            center=Y+f+(d*.767 if f<.045 else -d*.767)
            flake(K+.00079-k*.00003,center,zz+r.uniform(-.024,.024),d,r.uniform(.0017,.0131),r.choice(['worn','rubbed','walnut','jaune','worn','leather']))
    # Nail stains, oxidised head, rim of wood putty, splits with a bright torn edge
    for idx,h in enumerate([1.008,1.354,1.773,1.93]):
        yy=Y+r.uniform(.056,.076)
        for j in range(13):
            flake(K+.0009-j*.000018, yy+r.uniform(-.005,.005),h+r.uniform(-.011,.009),r.uniform(.00062,.00284),r.uniform(.002,.011),r.choice(['rust','leather','walnut','rubbed']))
        q=(K+.00093,yy,h)
        b.turned(q,[(-.00091,.0048),(.00013,.0044),(.0004,.0037)],'worn',12,a)
        b.turned(q,[(.00032,.00352),(.00063,.00328),(.00067,.00274)],'pitch' if idx==2 else 'iron',12,a)
        if idx!=2:
            b.rod((K+.00032,yy-.0018,h-.0013),(K+.00032,yy+.0018,h+.0013),.00032,'bronze',4)
        for j in range(2):
            t=yy
            for i in range(7):
                z0=h+(.003+i*.006)*(1 if not j else -1)
                w=t+r.uniform(-.0013,.0011)
                b.add([(K+.00052,t,z0),(K+.00052,t+.00059,z0),(K+.00052,w+.00041,z0+(.006 if not j else -.006)),(K+.00052,w,z0+(.006 if not j else -.006))],[(0,1,2,3)],'pitch')
                t=w
    # Compression marks left by the shopkeeper's ring. Sides pick up the
    # warm corridor light, while the dent silts up at the bottom.
    for j in range(37):
        x=K+.00074
        y=Y+r.uniform(.052,.079)
        z=r.choice([r.uniform(1.099,1.329),r.uniform(1.398,1.631),r.uniform(1.724,1.862)])
        a=r.uniform(-1,1)
        w=r.uniform(.0012,.0082)
        h=r.uniform(.00031,.00137)
        v=[]
        for k in range(3):
            for i in range(9):
                t=tau*i/9
                f=(1.12-abs(k-1)*.34)*r.uniform(.47,1.28)
                v.append((x-.00017*(1-abs(k-1))+.00008*k,y+cos(t)*w*f,z+sin(t)*h*f+cos(t)*w*a*f))
        b.add(v,quads(9,3),'walnut' if j%3 else 'worn',False)
        b.add(v[:9],[tuple(range(9))],'leather' if j%3 else 'rust')
    # Buffed brass at the keeper and scratches from a returned bolt
    for j in range(142):
        h=r.choice([1.22,1.129])+r.uniform(-.024,.024)
        w=r.uniform(.003,.015)
        a=Y+r.uniform(-.039,-.025)
        m=r.choice(['ormolu','ormolu','brass','bronze','nickelage','pitch'])
        d=r.uniform(-.002,.002)
        t=r.uniform(.00017,.00061)
        b.add([(K+.01561,a,h),(K+.01561,a-w,h+d),(K+.01561,a-w*.73,h+d+t),(K+.01561,a,h+t*.51)],[(0,1,2,3)],m)
    for j in range(61):
        y=r.uniform(-.033,.01)
        z=r.choice([1.181,1.169,1.264,1.089])+r.uniform(-.007,.007)
        flake(K+.01567,Y+y,z,r.uniform(.00046,.0026),r.uniform(.0004,.00198),r.choice(['vertgris','bronze','ormolu']))
    b.done()

def spine_repairs(b,i,x,y,z,h,d):
    r=random.Random(9754+i)
    # Headcaps split open and ragged paper calendaring tabs coming out
    # between sections. The fibres of the binding show along the grooves.
    for j in range(62):
        yy=y+r.choice([-1,1])*(d*.5-r.uniform(.0055,.0084))
        zz=z+r.choice([r.uniform(.006,.031),h-r.uniform(.006,.027),r.uniform(.009,h-.009)])
        l=r.uniform(.00061,.0072)
        w=r.uniform(.0004,.0021)
        b.add([(x-.00011,yy-w,zz-l*.3),(x-.00011,yy-w*.22,zz-l),(x-.00011,yy+w,zz+l*.75),(x-.00011,yy+.00022,zz+l)],[(0,1,2,3)],r.choice(['jaune','canvas','worn','sap','leather','pitch']))
    for j in range(6):
        yy=y+(j-2.5)*(d-.015)/6
        b.rod((x+.013,yy-.002,z+h-.001),(x+.013,yy+.002,z+h-.001),.0022,'oxblood' if j%2 else 'flax',5)
    if i in [1,3,5,7]:
        for j in range([0,1,0,2,0,3,0,2][i]):
            f=x+r.uniform(.049,.131)
            a=y+(j-1)*.009
            w=r.uniform(.016,.039)
            length=r.uniform(.014,.041)
            def tab(s,t):
                return f+(s-.5)*w-.012*t,a+.004*sin(3*t)+.002*s,z+h-.007+length*t+.002*s
            patch(b,tab,2,4,r.choice(['rose','paper','celadon','kraft','aged']))
            for k in range(3):
                b.rod(V(tab(.14,.77-k*.09))+V((0,-.00021,0)),V(tab(.52+k*.112,.77-k*.09))+V((0,-.00021,0)),.00043,'slate',4)
    if i==5:
        # Repaired canvas, old purple rubber stamp, red retaining tape
        for p in [.151,.163]:
            b.box(x-.002,y,z+h*p,.00185,d,.0025,'garnet',.00062)
        for j in (-1,1):
            for k in range(4):
                zz=z+.032+.012*k
                b.rod((x-.001,y+d*.196*j,zz),(x-.002,y+d*.284*j,zz+.004),.00084,'oxblood',5)
    if i in [3,4,7]:
        # A small gilded palmette, tooled in the old gilt-ruled fields
        center=(x-.0016,y,z+.312*h)
        for j in range(8):
            q=j*tau/8
            b.add([V(center)+V((0,a*cos(q)-f*sin(q),a*sin(q)+f*cos(q))) for a,f in [(.001,0),(.0058,.0016),(.011,0),(.006,-.0016)]],[(0,1,2,3)],'ormolu')
        b.rod(center,(x-.0026,y,z+.312*h),.0023,'ormolu',8)

def stamp_and_change():
    """The violet ink pad, turned pearwood stamp and coins for the postman."""
    b=Batch('Affranchir')
    shade('violette',(.113,.046,.104),.67,0,(76,64,88),.00017,.673)
    shade('poirier',(.358,.117,.052),.295,0,(69,67,8),.00022,.712)
    a=-.237
    x,y,z=1.595,-.224,TOP
    def local(s,t,v):return (x+s*cos(a)-t*sin(a),y+s*sin(a)+t*cos(a),z+v)
    for h,w,d,t,m in [(.004,.058,.099,.008,'bottle'),(.0084,.059,.1,.0018,'nickelage'),(.011,.0594,.1,.0051,'bottle'),(.013,.053,.092,.0023,'brass'),(.0139,.05,.089,.002,'bottle')]:
        b.box(*local(0,0,h),w,d,t,m,.0017,a)
    # Violet stains on the metal pad tin, heel of rubber, slips of felt
    for j in range(22):
        b.blob(local(u(-.019,.019),u(-.037,.037),.01499),u(.0008,.0041),u(.0014,.00465),'violette',9)
    a=.201
    x,y=1.591,-.227
    for h,w,d,t,m in [(.0166,.028,.062,.004,'violette'),(.0192,.03,.067,.002,'pitch'),(.023,.034,.071,.0076,'worn'),(.0301,.036,.074,.0075,'poirier'),(.0344,.032,.068,.002,'leather')]:
        b.box(*local(0,0,h),w,d,t,m,.00142,a)
    b.turned(local(0,0,.034),[(0,.014),(.003,.015),(.006,.013),(.007,.011),(.01,.009),(.02,.0083),(.032,.0105),(.041,.016),(.05,.0189),(.055,.0191),(.061,.0184),(.067,.0158),(.071,.011),(.073,.005)],'poirier',22)
    b.turned(local(0,0,.037),[(0,.0137),(.0013,.014),(.0087,.012),(.009,.0103)],'ormolu',20)
    b.turned(local(0,0,.081),[(0,.0179),(.001,.0185),(.0015,.0181)],'bronze',20)
    b.box(*local(-.01834,0,.029),.0007,.055,.0086,'paper',.00022,a)
    label('ACQUITTÉ',local(-.019,0,.0293),.0087,'violette',(pi/2,0,a-pi/2))
    b.rod(local(-.015,0,.094),local(-.0203,0,.094),.0033,'milk',12)
    # Two coins overlap at the corner and a few sit in a loose stack.
    for j,(x,y,h) in enumerate([(1.583,-.309,0),(1.596,-.314,.0022),(1.585,-.344,0),(1.585,-.343,.0022),(1.584,-.344,.0044),(1.622,-.361,0)]):
        r=.0116 if j<2 else .01293
        p=V((x,y,z+h))
        m='nickelage' if j in (0,1,5) else 'ormolu'
        b.turned(p,[(0,r*.96),(.0004,r),(.0017,r),(.0021,r*.973),(.0022,r*.878),(.00196,r*.847)],m,18)
        for k in range(12):
            t=k*tau/12
            b.add([p+V((s*cos(t),s*sin(t),q)) for s,q in [(r,.00031),(r+.00006,.00193),(r+.00038,.0017)]],[(0,1,2)],'bronze')
        if j in (1,4,5):
            b.rod(p+V((0,0,.0019)),p+V((0,0,.0025)),.0042,m,8)
    # Two large paper clips left alongside the stack.
    for x,y,aa in [(1.574,-.379,-.389),(1.612,-.393,.234)]:
        a=aa
        b.tube([local(s,t,.00083) for s,t in [(-.004,.005),(-.004,-.012),(-.002,-.014),(.002,-.014),(.004,-.012),(.004,.011),(.002,.014),(-.002,.014),(-.003,.012),(-.003,-.006),(-.002,-.009),(.001,-.009),(.002,-.007),(.002,.006)]],.00067,'nickelage',5)
    b.done()

def foxing(sheet,seed,density):
    """Corrosion and torn pin holes. A broken coffee ring on the oldest proof."""
    r=random.Random(seed+7801)
    w,h=sheet.w,sheet.h
    for j in range(int(57*density)):
        x,y=r.uniform(-.487,.487)*w,r.uniform(-.482,.482)*h
        if j%2:x=r.choice([-1,1])*r.uniform(.418,.494)*w
        rad=r.uniform(.00056,.0031)*density
        pts=[(x+cos(k*tau/7)*rad*r.uniform(.57,1.11),y+sin(k*tau/7)*rad*r.uniform(.71,1.27)) for k in range(7)]
        sheet.polygon(pts,r.choice(['kraft','paille','rouille','kraft','aged']),.00045)
    if density==1:
        for j in range(46):
            if j in [9,10,11,12,24,32,42]:continue
            q=j*tau/48
            f=(j+1.13)*tau/48
            sheet.line(-.149+.055*cos(q),-.141+.05*sin(q),-.149+.055*cos(f),-.141+.05*sin(f),r.uniform(.001,.0033),r.choice(['kraft','paille','aged']),.00052)
        for x,y in [(-.167,.231),(.172,-.24),(.024,.233),(.03,.227)]:
            sheet.ring(x,y,.0033,.0017,'rouille',9)
            sheet.ring(x,y,.00168,.0027,'pitch',8)

def sway_paper(group,pin,i):
    parent=obj('Epingle_'+str(i),None)
    parent.location=pin
    for part in group:
        part.parent=parent
        part.location-=pin
    # A light draught creeps across the wall. Pressure lifts the lower edge.
    for f in range(-6,131,3):
        a=(f-i*1.37)
        pulse=math.exp(-((a-39)/18)**2)+.44*math.exp(-((a-82)/12)**2)
        parent.rotation_euler=(.038*sin(.214*a-i)*(.18+pulse),.012+(.132+.071*sin(a*.37+.94*i))*pulse,.01*sin(f*.217+i))
        parent.keyframe_insert('rotation_euler',frame=f)
    parent.animation_data.action.name='ROOM_Brise_'+str(i)

def board_history():
    b=Batch('Punaises')
    r=random.Random(7108)
    # torn paper corners still held by pins. Scatter thumbtack glints between papers
    for j,(y,z) in enumerate([(.089,1.736),(-.312,1.207),(.147,1.627),(.205,2.087),(.076,2.097),(-.26,1.517)]):
        x=2.1762
        if j not in (1,2,4):
            pts=[(.018,.014),(-.021,.013),(-.017,-.032),(-.011,-.022),(-.011,-.027),(-.008,-.014),(.002,-.012),(.005,-.003),(.009,-.006),(.015,-.003)]
            b.add([(x-.0028*(1-i/len(pts)),y+a,z+t) for i,(a,t) in enumerate(pts)],[tuple(range(len(pts)))],['rose','flax','cord','paper','paper','paille'][j])
        b.rod((x+.004,y,z),(x-.015,y,z+.006),.00151,'steel',7)
        b.turned((x-.011,y,z+.005),[(0,.0065),(.003,.0076),(.006,.0065),(.009,.003)],['milk','ormolu','garnet','nickelage','bottle','brass'][j],11,(-1,0,.34))
    for i in range(19):
        y,z=r.choice([(.096,1.802),(.061,1.626),(.073,2.102),(-.312,1.348),(-.189,1.178),(.148,1.466)])
        y+=r.uniform(-.041,.04)
        z+=r.uniform(-.051,.028)
        b.rod((2.178,y,z),(2.1766,y,z),.0047,'worn',7)
        b.rod((2.177,y,z),(2.1762,y,z),.00276,'pitch',7)
    b.done()

def spares_rail():
    """Oversize clock parts saved for salvage on the east wall."""
    b=Batch('Reserve')
    r=random.Random(25)
    axis=(-1,0,0)
    # Each wheel leans on a bent retaining nail above the rack.
    for j,(y,z,rad,n,m) in enumerate([(.204,2.519,.086,59,'laiton_mat'),(.058,2.511,.064,38,'cuivre_mat')]):
        x=2.166-.011*j
        p=V((x,y,z))
        b.turned(p,[(-.003,rad),(-.003,rad*.846),(.0024,rad*.846),(.0031,rad*.868),(.0031,rad*.989),(.0025,rad),(-.003,rad)],m,n,axis,False)
        b.turned(p,[(-.008,.013),(.004,.014),(.006,.011),(.009,.011),(.0094,.01)],m,15,axis)
        b.turned(p,[(.009,.0061),(.012,.0058),(.016,.0045)],'nickelage',12,axis)
        b.rod((x-.016,y,z),(x-.0165,y,z),.0028,'pitch',12)
        for k in range(n):
            a=tau*k/n
            v=p+V((0,rad*cos(a),rad*sin(a)))
            b.box(*v,.0056,.0097,.00417,m,0,(a,0,0))
        for k in range(5+j):
            a=tau*k/(5+j)+.255+j*.3
            v=p+V((0,.471*rad*cos(a),.471*rad*sin(a)))
            b.box(*v,.004,.834*rad,.0094,m,.00088,(a,0,0))
        h=z+.846*rad
        b.rod((2.248,y,h+.004),(x-.011,y,h-.003),.0036,'iron',9)
        b.rod((x-.011,y,h-.003),(x-.013,y,h+.011),.0037,'ormolu',9)
        # a strand of twine twisted through both of the spokes
        if j==1: b.tube([(x-.005,y-.019,h+.004),(x+.003,y-.017,h-.019),(x+.008,y-.015,h-.016),(x-.004,y-.021,h+.004)],.00192,'cord',5)
    # A stiff coil of mainspring steel, under a pair of folded brass clips.
    x,y,z=2.14,.181,2.299
    b.rod((2.19,y,z+.049),(x-.019,y,z+.053),.0041,'brass',10)
    b.rod((x-.018,y,z+.049),(x-.02,y,z+.066),.0043,'ormolu',9)
    def spring(a,v):
        q=-.8+tau*6.39*a
        rad=.028+.034*a+.022*max(0,(a-.922)/.078)**2
        return x-.008+.016*v+.003*sin(q),y+rad*cos(q),z+rad*sin(q)
    patch(b,spring,208,1,'silvered')
    patch(b,lambda a,t: V(spring(a,0))+V((0,.0016*t*cos(-.8+tau*6.39*a),.0016*t*sin(-.8+tau*6.39*a))),208,1,'nickelage')
    for q in (0.7,2.8,4.7):
        b.box(x-.001,y+.045*cos(q),z+.045*sin(q),.024,.041,.007,'laiton_mat',.0012,(q,0,0))
    # Spools with different diameters and amounts of wound oxidised wire
    for i,(y,rad,h) in enumerate([(-.086,.044,.069),(-.185,.037,.101),(-.258,.023,.057)]):
        x,z=2.206,2.431
        p=(x,y,z)
        b.turned(p,[(0,rad*.94),(.003,rad),(.009,rad),(.012,rad*.597),(h-.011,rad*.597),(h-.009,rad),(h-.002,rad),(h,rad*.942)],'rubbed' if i else 'bottle',13)
        for k in range(9):
            d=(h-.024)/9
            a=.012+k*d
            w=rad*(.849+.061*cos(4*k))
            b.turned(p,[(a,w-.003),(a+d*.37,w),(a+d,w-.003)],['cuivre_mat','silvered','laiton_mat'][i],11,(0,0,1),False)
        b.rod((x,y,z+h),(x,y,z+h+.008),.008,'nickelage',10)
        if not i:
            b.tube([(x-.034,y,z+.047),(x-.05,y-.007,z+.039),(x-.067,y-.005,z+.02),(x-.072,y-.029,z-.024),(x-.07,y-.012,z-.045)],.00171,'cuivre_mat',5)
    # Two independent terminal caps on the old porcelain box
    for j in [-1,1]:
        slotted(b,(R-.0517,.479+j*.025,2.63),.0047,'ormolu',n=8)
    b.tube([(R-.0515,.477,2.66),(R-.0516,.482,2.651),(R-.0517,.478,2.646),(R-.0517,.479,2.642),(R-.0517,.471,2.636),(R-.0512,.472,2.627)],.0011,'pitch',5)
    for i in range(2):
        a=.117+.349*i
        for k in range(7):
            t=a+k*.005
            def joint(s):return (R-.041,.478-.891*s,2.628-.068*sin(pi*s))
            b.rod(joint(t),joint(t+.0055),.0081,'copper' if k in (1,6) else 'iron',8)
    b.done()
    # An old double convex eye glass on a loop of tarnished chain and string
    b=Batch('Loupe_pendue')
    p=V((2.107,.114,2.357))
    b.rod((2.194,.114,2.357),p,.005,'bronze',10)
    b.rod(p,p+V((-.002,0,.013)),.0061,'ormolu',9)
    b.done()
    b=Batch('Cordon_loupe')
    loop=V((2.077,.124,2.174))
    for j in [-1,1]:
        b.tube([p.lerp(loop,k/15)+V((.006,.009*j*sin(pi*k/15)+.004*j,.005*cos(pi*k/15))) for k in range(16)],.00196,'cord' if j==1 else 'bottle',5)
    b.tube([loop+V((0,.0093*cos(q*tau/16),.0093*sin(q*tau/16))) for q in range(16)],.00261,'ormolu',5,True)
    ctr=loop+V((0,-.004,-.039))
    axis=V((-.83,-.555,.12)).normalized()
    b.turned(ctr,[(-.018,.032),(-.016,.034),(-.011,.034),(-.009,.031),(.012,.023),(.015,.025),(.021,.024),(.022,.021)],'bakelite',22,axis)
    for a,d in [(-.012,.034),(.015,.025),(.021,.022)]:
        b.turned(ctr,[(a,d),(a+.0015,d+.0007),(a+.003,d-.001)],'ormolu',20,axis,False)
    b.turned(ctr,[(.021,.019),(.024,.017),(.026,.011),(.0266,.003)],'green',22,axis)
    b.tube([ctr+axis*.025+V((.56,-.82,0))*(.014*cos(t*.13+.7))+V((0,0,.014*sin(t*.13+.7))) for t in range(10)],.00093,'silvered',4)
    swing_hook(b.done(),p,1)
    # The second ring of clock keys hangs beside the winding keys.
    b=Batch('Paneton')
    p=V((2.114,-.266,2.362))
    b.tube([p+V((-.006,.049*cos(k*tau/22)-.017,.047*sin(k*tau/22)-.043)) for k in range(22)],.0026,'nickelage',6,True)
    for j in range(2):
        h=p+V((-.006-j*.011,-.037+.019*j,-.094))
        d=V((0,-.29 if j==0 else .14,-.965)).normalized()
        a=V((0,-d.z,d.y))
        b.tube([h+a*.014*cos(k*tau/18)+d*.019*sin(k*tau/18) for k in range(18)],.0038,'ormolu' if j else 'silvered',6,True)
        b.turned(h,[(.017,.004),(.021,.008),(.024,.006),(.026,.004),(.082,.004),(.086,.006),(.089,.005)],'silvered' if j else 'ormolu',10,d)
        for k in range(3):
            t=h+d*(.061+.007*k)+a*.0082
            b.rod(t-a*.0074,t+a*(.007 if k!=1 else .004),.0031,'nickelage' if j else 'brass',6)
    swing_hook(b.done(),p,2)
    flip_calendar()

def swing_hook(ob,p,n):
    for v in ob.data.vertices:v.co-=p
    ob.location=p
    for f in range(-4,130,3):
        t=f-n*8
        w=(.67*math.exp(-max(t,0)/44)+.28*math.exp(-((t-67)/18)**2))
        ob.rotation_euler=(.089*w*sin(t*(.261+.041*n)),.038*w*sin(.217*t+n),.172*w*cos(.119*t+n))
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name='ROOM_Oscillation_'+str(n)

def flip_calendar():
    """October wall block referencing the date on the customer's ticket."""
    b=Batch('Ephemeride')
    x,y,z=2.136,-.131,2.284
    b.rod((2.19,y,2.387),(x-.002,y,2.391),.0042,'bronze',9)
    b.rod((x,y,2.391),(x-.006,y,2.391),.008,'ormolu',12)
    b.tube([(x+.006,y-.042,z+.067),(x,y,2.395),(x+.005,y+.046,z+.067)],.00272,'cord',6)
    b.box(x+.011,y,z,.009,.134,.163,'oxblood',.003)
    b.box(x+.005,y,z,.004,.121,.15,'kraft',.001)
    for j in range(5):
        b.box(x+.002-.003*j,y,z-.011,.0034,.112,.114,'aged' if j%2 else 'flax',.0007,(.018*sin(4*j),0,0))
    for j in (-1,1):
        b.tube([(x+.001+.017*cos(t*pi/8),y+.035*j,z+.047+.012*sin(t*pi/8)) for t in range(16)],.0019,'ormolu',5,True)
    label('1964',(x+.001,y,z+.061),.022,'milk')
    sheet=Sheet.__new__(Sheet)
    sheet.b,sheet.x,sheet.y,sheet.z,sheet.w,sheet.h,sheet.a,sheet.side,sheet.lift,sheet.ink=b,x-.0128,y,z-.011,.112,.114,.039,1,.007,'ink'
    patch(b,lambda a,v: sheet.p((a-.5)*.112,(v-.5)*.114,0),8,8,'paper')
    sheet.frame(0,0,.102,.103,.0014,'oxblood')
    sheet.caption('19',0,.006,.089,'oxblood')
    sheet.line(-.046,-.028,.046,-.028,.0016,'oxblood')
    sheet.caption('OCTOBRE',0,-.038,.017,'ink')
    b.done()

def seepage():
    # Old damp at the outside return, vertically dragged edges.
    ma=M['limestone']
    p=craft.principled(ma)
    nt=ma.node_tree
    xyz=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def op(mode,a,v):
        node=nt.nodes.new('ShaderNodeVectorMath')
        node.operation=mode
        nt.links.new(a,node.inputs[0])
        node.inputs[1].default_value=v
        return node.outputs[0]
    coord=op('MULTIPLY',op('SUBTRACT',xyz,(R,.613,2.534)),(12,4.8,3.3))
    dist=nt.nodes.new('ShaderNodeVectorMath')
    dist.operation='LENGTH'
    nt.links.new(coord,dist.inputs[0])
    mott=craft._noise(nt,2.3,5,coords=coord,rough=.698).outputs[0]
    def m(op,a,b,c=False): return craft._math(nt,op,a,b,c)
    fade=m('ADD',m('SUBTRACT',1.02,dist.outputs[1]),m('MULTIPLY',1.91,m('SUBTRACT',mott,.51)))
    stain=m('MULTIPLY',.706,m('MULTIPLY',3.46,fade,True))
    src=p.inputs['Base Color'].links[0].from_socket
    nt.links.new(craft._mix_color(nt,stain,src,(.139,.105,.062)),p.inputs['Base Color'])
    b=Batch('Salpetre')
    r=random.Random(997)
    for j in range(3):
        y=.537
        z=2.764-.157*j
        for i in range(18):
            q=y-r.uniform(.002,.015)
            h=z+r.uniform(-.021,.006)
            b.rod((R-.00036,y,z),(R-.0004,q,h),.00141*(1-i*.034),'pitch' if j!=2 else 'sap',4)
            y,z=q,h
    b.done()

def drill():
    """Oil, wear and broken warp stripes in one packed, deforming swatch."""
    import numpy as np
    h,w=1024,512
    v,a=np.mgrid[0:1:complex(h),0:1:complex(w)].astype('f')
    rng=np.random.default_rng(1879)
    def cloud(nx,ny):
        p=rng.standard_normal((ny+1,nx+1)).astype('f')
        x=np.arange(w,dtype='f')*nx/w
        y=np.arange(h,dtype='f')*ny/h
        xi,yi=x.astype(int),y.astype(int)
        q=p[:,xi]*(xi+1-x)+p[:,xi+1]*(x-xi)
        return (q[yi]*(yi+1-y)[:,None]+q[yi+1]*(y-yi)[:,None]).astype('f')
    mott=.14*cloud(9,16)+.086*cloud(24,41)+.065*cloud(56,137)+.04*cloud(110,215)
    nap=.055*cloud(307,106)+.07*cloud(89,487)+.116*rng.standard_normal((h,w))
    tone=.98+mott+nap+.08*np.cos(808*a+1481*v)
    # Broken fine chalk stripe, with a second thread in every third repeat.
    q=15.7*a+.008*cloud(7,15)+.004*cloud(99,271)
    stripe=np.clip(1.32-np.abs((q+.5)%1-.5)*24,0,1)
    stripe+=np.clip(1.05-np.abs((q+1.62)%3-1.5)*25,0,1)
    stripe*=np.clip(.625+nap+cloud(23,37)*.27,.13,.96)
    col=np.array([.113,.176,.197],dtype='f')[None,None,:]*tone[:,:,None]
    col+=stripe[:,:,None]*np.array([.211,.21,.148])
    # Five large stains and their splashes. Accumulated oil darkens at the
    # tide line. The smaller spots lie by the same working hand.
    for x,y,sz in [(.331,.359,.031),(.458,.562,.024),(.651,.734,.076),(.343,.898,.052),(.59,.192,.021)]:
        marks=[]
        for k in range(6):
            if not k:marks.append((x,y,sz))
            else:marks.append((x+rng.uniform(-.103,.1),y+rng.uniform(-.059,.055),rng.uniform(.0036,.011)))
        for xx,yy,diam in marks:
            span=3.42*diam
            area=np.s_[max(0,int((yy-span*.53)*h)):int((yy+span*.53)*h)+1,max(0,int((xx-span)*w)):int((xx+span)*w)+1]
            radius=np.hypot((a[area]-xx)*.389,(v[area]-yy)*.738)/(diam*.5)+mott[area]*.85+nap[area]*.19
            f=np.clip((1.07-radius)*6,0,1)
            alpha=f*(.41+.28*np.exp(-((radius-.861)/.131)**2))
            col[area]=col[area]*(1-alpha[:,:,None])+np.array([.029,.021,.009])*alpha[:,:,None]
    rgba=np.ones((h,w,4),dtype='f')
    rgba[:,:,:3]=np.clip(col,.009,.72)
    img=bpy.data.images.new('ROOM_Toile_huilee',width=w,height=h,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    p=shade('coutil',(.114,.171,.214),.741)
    nt=M['coutil'].node_tree
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=img
    tex.extension='EXTEND'
    nt.links.new(tex.outputs[0],p.inputs['Base Color'])
    p.inputs['Sheen Weight'].default_value=.177
    p.inputs['Sheen Tint'].default_value=(.322,.349,.371,1)
    p.inputs['Sheen Roughness'].default_value=.62
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00146
    bump.inputs['Strength'].default_value=.52
    nt.links.new(tex.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    nt.links.new(craft._math(nt,'ADD',.571,craft._math(nt,'MULTIPLY',tex.outputs[0],.89)),p.inputs['Roughness'])

def apron_finish(b,cloth,pocket):
    r=random.Random(461)
    # Forty year old linen threads at the frayed hem, in clumps.
    for j in range(81):
        a=r.choice([.05,.25,.44,.49,.735,.917])+r.uniform(-.043,.044)
        p=V(cloth(a,.997,.0011))
        length=r.uniform(.003,.028 if .41<a<.51 else .014)
        q=p+V((r.uniform(-.004,.005),r.uniform(-.003,.004),-.56*length))
        end=q+V((.0011,r.uniform(-.004,.003),-.44*length))
        b.tube([p,q,end],r.uniform(.00029,.00084),r.choice(['flax','denim','flax','canvas']),4)
    # Crooked repair and patches stitched through the upper chest
    def pt(a,t,d=0):
        return V(cloth(.278+a*.416+.026*t,.129+t*.052-.013*a,.0033+d))
    patch(b,pt,23,5,'aged')
    for k in range(12):
        for j in (0,1):
            a=k/12
            b.rod(pt(a,.094+.81*j,.0013),pt(a+.047,.094+.81*j,.0013),.00063,'oxblood',4)
    # Cross-stitched initials on the linen tag. The shopkeeper's laundry mark.
    for chain in [[(.18,.76),(.287,.241),(.397,.766)],[(.232,.53),(.342,.53)],
                  [(.53,.756),(.53,.236),(.66,.562),(.799,.219),(.808,.747)]]:
        for i in range(len(chain)-1):
            a,v=chain[i]
            x,t=chain[i+1]
            b.tube([pt(a+(x-a)*q/4,v+(t-v)*q/4,.0017) for q in range(5)],.00137,'oxblood',5)
    # button and loop for the removable strap
    for a in (.09,.937):
        p=V(cloth(a,.346,.0023))
        b.turned(p,[(-.001,.006),(.003,.0078),(.006,.0074),(.007,.0061),(.006,.0032)],'ormolu',14,(-1,0,0))
        b.rod(p+V((-.006,0,0)),p+V((-.007,0,0)),.0027,'bronze',9)
    # An oily white rag protruding from the corner of the pocket.
    def fold(a,t):
        p=V(pocket(.734+.209*a,.008))
        return p+V((.008-.019*t-.006*sin(14*a+2*t),-.013*sin(4*a)*t,.053*t-.020+.017*sin(7*a+3*t)*t+.009*t*cos(18*a)))
    patch(b,fold,17,6,'linge')
    patch(b,lambda a,t:V(fold(a,.822+.079*t))+V((-.0011,0,0)),17,1,'garnet')
    # Plated pen clip and stud against the blue pocket
    def clip(t): return V(pocket(.448+.013*t,t*.271,.0067))
    b.tube([clip(k/12) for k in range(13)],.00209,'silvered',6)
    b.rod(clip(1),clip(1)+V((-.002,0,0)),.0036,'ormolu',9)
    p=clip(0)
    b.tube([p,p+V((0,0,.008)),p+V((.008,0,.009)),p+V((.012,0,-.003))],.00216,'nickelage',6)
    b.turned(p+V((.011,0,0)),[(-.024,.006),(.018,.0057),(.023,.0049),(.024,.002)],'bakelite',12)
    # Hand-darned panel lower down
    for k in range(18):
        a=.132+k*.0074
        def dpoint(f):return cloth(a+f*.016,.809+.035*f+.006*sin(k*.7),.0059)
        b.rod(dpoint(0),dpoint(1),.00069,'denim' if k%2 else 'canvas',5)

def retrofitted(b,i,x,y,z,h,d):
    r=random.Random(317+i*7)
    # Ends exposed through the shoe-black, shaken label slips, old paint.
    for j in range(36):
        yp=y+d*r.uniform(-.42,.42)
        zz=z+r.choice([-1,1])*(h*.5-.006)+r.uniform(-.001,.001)
        span=r.uniform(.003,.026)
        wid=r.uniform(.00065,.0024)
        b.add([(x-.00021,yp+q*span,zz+t*wid) for q,t in [(0,0),(.48,-.71),(1.01,-.2),(.6,.86),(.27,.45)]],[(0,1,2,3,4)],r.choice(['rubbed','pitch','jaune','walnut','leather']))
    if i in [5,6,9,11]:
        off=y+d*.295
        for k in [-1,1]:
            for j in range(3):
                yy=off+k*.047+r.uniform(-.002,.002)
                zz=z+.009+r.uniform(-.013,.013)
                b.add([(x-.0145,yy,zz),(x-.0145,yy+.0035,zz-.0044),(x-.0145,yy-.003,zz-.0019)],[(0,1,2)],'kraft' if j%2 else 'bronze')
        b.rod((x-.01491,off-.041,z-.002),(x-.01491,off+.035,z+.001),.00068,'oxblood',4)
    if i==7:
        # Cord pull in place of a missing handle. Fraying knot and unravelled jute
        for j in [-1,1]:
            t=(x-.006,y+.041*j,z)
            b.turned(t,[(0,.009),(.003,.01),(.005,.008),(.006,.006)],'brass',13,(-1,0,0))
            b.rod((x-.016,y+.041*j,z),(x-.007,y+.041*j,z),.0066,'jute',9)
        b.tube([(x-.012-.038*sin(k*pi/29),y+.041*cos(k*pi/29),z-.047*sin(k*pi/29)+.006*sin(k*pi/9)) for k in range(30)],.00542,'canvas',7)
        for k in range(6):
            p=(x-.014-k*.003,y-.041,z-.004*k)
            b.rod(p,(p[0]-.002,p[1],p[2]-.0041),.008,'jute',8)
        for j in range(11):
            b.rod((x-.028,y-.041,z-.021),(x-.031+r.uniform(-.005,.005),y-.041+r.uniform(-.006,.006),z-r.uniform(.026,.047)),.00094,'canvas',4)
    if i==5:
        # worn cup pull, turned edge over blackened bronze
        for j in range(26):
            t=r.uniform(.179,2.966)
            q=r.uniform(.027,.153)
            b.rod((x-.014-.038*sin(t),y+.05*cos(t),z-.023),(x-.014-.038*sin(t+q),y+.05*cos(t+q),z-.023),r.uniform(.00092,.00191),'ormolu',5)
        # Old punched lock above the handle, brass-lined keyhole.
        p=(x-.006,y,z+.032)
        b.turned(p,[(-.001,.012),(.004,.013),(.005,.011),(.006,.009)],'ormolu',17,(-1,0,0))
        b.rod((x-.012,y,z+.033),(x-.01263,y,z+.033),.00362,'pitch',9)
        b.box(x-.0125,y,z+.029,.00066,.004,.008,'pitch')
    if i in (5,9):
        # Twisted batches of customer slips caught when the drawer was shut.
        off=y-.19*d
        for j in range(3):
            w=r.uniform(.041,.087)
            yy=off+.027*j
            length=r.uniform(.036,.082)
            def pt(q,t,dep=0):
                return (x+.017-.046*t-.012*sin(3*t)-.002*j-dep,
                        yy+w*(q-.5)+.02*t+.005*sin(q*6+t*2),
                        z+h*.5-.002-length*t*t+.017*(q-.5)*t-.0032*j)
            patch(b,pt,5,9,['kraft','flax','aged'][j] if i==5 else ['paper','rose','celadon'][j])
            if j==2:
                for k in range(6):
                    f=.68+k*.051
                    patch(b,lambda q,v:pt(.081+q*(.823 if k%2 else .643),f+.011*v,.00048),6,1,'oxblood' if k==0 else 'slate')

def corners():
    """Accumulations in the slip of floor and at the lip of the bench."""
    b=Batch('Fond_de_boutique')
    r=random.Random(64)
    # Remains of two heels, stamped mud turning dry around the brush
    for i,(x,y,a) in enumerate([(1.501,-.078,-.384),(1.509,.201,.31)]):
        def pt(t,v,h=.0002):
            return x+t*cos(a)-v*sin(a),y+t*sin(a)+v*cos(a),h
        for j in range(5):
            for k in range(4):
                if r.random()<.27:continue
                b.blob(pt((k-1.5)*.016,(j-2)*.012),.0075,.0046,'water' if k==1 else 'sap',9,a,.45)
        for j in range(25):b.blob(pt(r.uniform(-.041,.042),r.uniform(-.043,.041),.00026),.0017,r.uniform(.0008,.005),'sap',6,a)
        for j in range(20):
            t,v=j*pi/20,(j+.78)*pi/20
            b.add([pt(s*.04*cos(q),-.031*sin(q)-.015*s) for q,s in ((t,1),(v,1),(v,.925),(t,.925))],[(0,1,2,3)],'sap')
    # Charred matches, laths and a broken mainspring by the polishing kit
    for i in range(6):
        x,y=r.uniform(1.462,1.531),r.choice([-.169,-.451,-.651])+r.uniform(-.016,.015)
        a=r.uniform(-.75,.68)
        b.box(x,y,.0016,.0029,.038,.0031,'flax',.00063,a)
        b.rod((x-.019*sin(a),y+.019*cos(a),.002),(x-.023*sin(a),y+.023*cos(a),.002),.00191,'pitch' if i%2 else 'oxblood',6)
    def coil(a,v):
        t=tau*a*2.51
        d=.014+.012*a
        return 1.512+d*cos(t),-.045+d*sin(t),.0004+.009*v+.014*a**8
    patch(b,coil,61,1,'steel')
    patch(b,lambda a,v:V(coil(a,1))+V((.0011*v*cos(tau*a*2.51),.0011*v*sin(tau*a*2.51),0)),61,1,'nickelage')
    b.done()

def brush_tin():
    """Bench brushes, two graining tools and a bone burnisher in a tea caddy."""
    b=Batch('Pinceaux')
    p=V((1.849,.124,TOP))
    r=random.Random(393)
    b.turned(p,[(0,.042),(.004,.046),(.008,.046),(.012,.044),(.136,.044),(.14,.046),(.143,.044),(.143,.041),(.135,.041),(.007,.041)],'bottle',24,(0,0,1),False)
    for z in [.009,.118,.137]:
        b.turned(p,[(z,.044),(z+.0015,.0461),(z+.005,.046),(z+.0065,.044)],'laiton_mat',24,(0,0,1),False)
    for j in range(16):
        q=j*tau/16
        b.rod(p+V((.044*cos(q),.044*sin(q),.023)),p+V((.044*cos(q),.044*sin(q),.107)),.00142,'bronze',5)
    for k,(da,dd,h,w,m) in enumerate([(-.171,.177,.287,.007,'oxblood'),(-.076,.256,.253,.008,'flax'),
        (.094,.207,.348,.006,'worn'),(.191,.097,.264,.009,'bleu_email'),(.211,-.098,.307,.007,'leather'),
        (.079,-.194,.235,.006,'denim'),(-.122,-.197,.257,.005,'garnet'),(-.184,-.044,.357,.005,'pitch')]):
        d=V((da,dd,1)).normalized()
        root=p+V((.021*da,.021*dd,.005))
        b.turned(root,[(0,.006),(.127,w*.96),(h*.861,w*1.13),(h,w)],m,10,d)
        b.turned(root,[(h-.032,w*1.11),(h-.03,w*1.29),(h-.028,w*1.26),(h-.026,w*1.19),(h-.007,w*1.34),(h-.005,w*1.51),(h,w*1.53)],'ormolu' if k%2 else 'silvered',12,d)
        tip=root+d*h
        if k in [1,2,4,7,0]:
            t=[.041,.044,.05,.05,.046,.028,.05,.032][k]
            b.turned(tip,[(0,w*1.27),(.71*t,w*1.87),(.94*t,w*1.83),(t,w*1.51)],'jute' if k%3 else 'canvas',12,d)
            for i in range(17):
                q=i*tau/17
                v=V((cos(q),sin(q),-da*cos(q)-dd*sin(q)))
                b.rod(tip+.94*w*v,tip+d*t*r.uniform(.871,1.075)+v*w*r.uniform(1.5,2.38),.00117,r.choice(['jute','leather','cord','canvas','sap','worn']),4,.00058)
        elif k==3:
            b.turned(tip,[(0,.0088),(.017,.011),(.033,.0085),(.044,.004),(.047,.002)],'milk',12,d)
        else:
            b.turned(tip,[(0,.005),(.024,.0052),(.039,.0018),(.046,.0006)],'nickelage',10,d)
    b.done()

def swarf():
    """Short brass curls, shavings, lint and the last sweep of the bench brush."""
    b=Batch('Limailles')
    r=random.Random(411)
    for i in range(227):
        x,y=r.choice([(1.61,-.146),(1.575,-.296),(1.604,-.817),(1.57,.067),(1.622,-.717)])
        x+=r.uniform(-.013,.022)
        y+=r.uniform(-.04,.046)
        d=r.uniform(.00063,.00218)
        m=r.choice(['aged','worn','brass','jaune','flax','canvas','worn','paper'])
        b.blob((x,y,TOP+r.uniform(.000081,.00031)),d,d*r.uniform(.5,2.9),m,6,r.uniform(-pi,pi),.56)
    for i in range(11):
        x,y=r.choice([(1.614,-.135),(1.623,-.817),(1.598,-.728)])
        x+=r.uniform(-.027,.026)
        y+=r.uniform(-.025,.026)
        rad=r.uniform(.0011,.0036)
        def arc(t,q):
            return x+rad*math.cos(9*t),y+rad*math.sin(9*t),TOP+.00016+.00183*t+.00103*q
        patch(b,arc,13,1,'ormolu' if i%3 else 'copper')
    # Worn pale underside of the rolled lip and nicks cut into the edging.
    for j in range(113):
        y=r.uniform(-.876,.25)
        length=r.uniform(.0026,.033)
        z=TOP+r.uniform(-.005,-.004)
        b.add([(1.55835,y,z),(1.55835,y+length*.49,z+.00056),(1.55835,y+length,z-.00049),(1.55835,y+length*.358,z-.00149)],[(0,1,2,3)],r.choice(['worn','jaune','pitch','oak','walnut','rubbed']))
    # Small curl left from a broken seal and two thread offcuts
    for x,y in [(1.61,-.703),(1.577,-.818)]:
        b.tube([(x+.008*cos(j*.34),y+.00141*j,TOP+.00083+.0011*sin(.667*j)**2) for j in range(18)],.00071,'cord' if x>1.6 else 'oxblood',4)
    b.done()
