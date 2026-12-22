"""The last drops | LANE. U runs up the lane on either wall, V projects
outwards. At the turning U is X, V points towards the camera. Static
assemblies are batched per trade and wall. All lengths in metres.
"""
import math, random
from math import sin, cos, pi, tau
import bpy, base, craft
from mathutils import Vector

SEED=41187
L,R=base.LANE_X
END=base.LANE_END
TRIM=base.LANE_TRIM
TURN=END+2.55
MID=(L+R)/2
DOORS=((1.37,4.45,7.5,10.48,12.12,14.42,16.85,19.02,21.23),
       (1.72,4.03,6.27,8.97,11.16,14.14,16.54,18.94,21.17))
PIPES=((.27,2.56,5.93,8.63,9.5,13.04,15.7,17.88,20.24),
       (.54,2.82,5.28,7.54,9.92,12.43,15.56,17.9,20.47))
BALCS=((4.42,7.64,10.84,14.39,16.96,20.32),(3.84,6.5,9.15,11.62,14.3,18.94))
SIGN_SITES=(((.725,3.865),(3.283,3.66),(6.45,2.93),(9.9,3.1),(12,3.8),(15.42,2.82),(19.14,3.32)),
            ((.722,3.836),(3.236,4.019),(7.83,3.11),(10.28,4.02),(13.01,2.88),(17.613,2.717),(20.1,3.52)))
# Baseline placement counts including the extras in the service shop.
# Change the placement tables themselves for a different layout.
N_LINES=17
N_WASH=34
N_CAGES=10
N_WALL_LIGHTS=14
N_NOTICES=26
N_POTS=26
N_FERNS=8
N_BARRELS=6
N_BASKETS=38
N_METERS=12
N_BROOMS=10
N_RAGS=11
N_SACKS=46
N_VENTS=16
N_AERIALS=24

COLORS={
 'soot':(.026,.023,.021),'iron':(.048,.064,.06),'tar':(.033,.032,.04),
 'oxide':(.24,.084,.039),'zinc':(.36,.39,.37),'rust':(.13,.056,.034),
 'reed':(.485,.294,.107),'cedar':(.23,.101,.048),'wood':(.096,.046,.026),
 'going':(.09,.153,.131),'jade':(.062,.229,.186),'jadeite':(.2,.333,.281),
 'milk':(.68,.606,.46),'lime':(.462,.40,.29),'brick':(.283,.135,.081),
 'pink':(.396,.252,.184),'moss':(.096,.12,.075),'grey':(.225,.224,.214),
 'slate':(.103,.116,.119),'tin':(.186,.215,.23),'linen':(.52,.423,.263),
 'red':(.49,.044,.021),'rose':(.403,.103,.116),'wine':(.199,.022,.03),
 'blue':(.05,.124,.245),'ink':(.025,.043,.061),'peach':(.56,.28,.144),
 'leaf':(.075,.183,.04),'olive':(.215,.276,.072),'yellow':(.655,.365,.033),
 'glass':(.065,.103,.121),'amber':(.318,.165,.049),'celadon':(.299,.406,.34)}
GLOWS={'cream_sign':((1,.821,.528),1.489),'opal':((.8,.975,.85),.56),'curry':((1,.546,.181),.76),
       'nectar':((1,.325,.083),1.31),'pearl':((.94,.73,.455),.38),
       'stair':((1,.512,.19),2.4),'shop':((1,.543,.221),1.8),
       'paper':((1,.238,.062),.74),'tube':((.8,1,.84),2.3)}
TIMBER=('cedar','wood','going','jade','wine','slate')
WALL=('lime','pink','grey','jadeite','brick','celadon')
TIN=('tin','slate','going','oxide','zinc')
rng=random.Random(SEED)
U=rng.uniform
pick=rng.choice
V=Vector
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))

def material(key):
    if key in mats: return mats[key]
    emit=key in GLOWS
    m=bpy.data.materials.new('LANE_'+('EMIT_' if emit else '')+key)
    m.use_nodes=True
    sh=craft.principled(m)
    if emit:
        color,power=GLOWS[key]
        sh.inputs['Emission Color'].default_value=(*color,1)
        sh.inputs['Emission Strength'].default_value=power
        m.cycles.emission_sampling='NONE'
    else: color=COLORS[key]
    m.diffuse_color=(*color,1)
    sh.inputs['Base Color'].default_value=(*color,1)
    metal=key in ('zinc','tin','iron','oxide','rust')
    sh.inputs['Metallic'].default_value=.55 if metal else 0
    sh.inputs['Roughness'].default_value=.36 if metal else .16 if key=='glass' else .68
    if not emit:
        craft.vary(m,hue=.018,value=.19,rough=.14)
        if key in WALL+TIMBER+('slate','tin','iron','zinc','rust','oxide'):
            craft.grime(m,amount=.69,height=.54)
    if key in COTTON:fabric(m,color)
    if key in ('rainpipe','ironbite','seal','patina','brass','enameled','soup')+TIMBER+WALL+('oxide','zinc','slate','tin','rust','iron'):
        patina(m,key)
    if key=='drip':glaze_bead(m)
    if key in ('pool','run'):
        sh.inputs['Coat Weight'].default_value=.83
        sh.inputs['Coat Roughness'].default_value=.07
        sh.inputs['Metallic'].default_value=.53
        sh.inputs['IOR'].default_value=1.333
        sh.inputs['Roughness'].default_value=.11
        for link in list(sh.inputs['Roughness'].links):m.node_tree.links.remove(link)
    if key=='rainpipe':
        sh.inputs['Metallic'].default_value=.26
        sh.inputs['Coat Weight'].default_value=.51
        sh.inputs['Coat Roughness'].default_value=.129
    if emit and key not in ('stair','tube'):old_glass(m,key,color)
    mats[key]=m
    return m

def obj(name,data):
    ob=bpy.data.objects.new('LANE_'+name,data)
    col.objects.link(ob)
    return ob

class Batch:
    def __init__(self,name,side=None):
        self.name=name
        self.side=side
        self.verts=[]
        self.faces=[]
        self.mi=[]
        self.keys={}
    def world(self,p):
        u,v,z=p
        if self.side==0:return (L+v,base.FRONT_Y+u,z)
        if self.side==1:return (R-v,base.FRONT_Y+u,z)
        if self.side==2:return (u,TURN-v,z)
        return tuple(p)
    def add(self,c,verts,faces):
        ix=len(self.verts)
        self.verts.extend((x,y,max(0,z)) if 0>z>-.03 and self.name!='Trickle' else (x,y,z) for x,y,z in verts)
        k=self.keys.setdefault(c,len(self.keys))
        for f in faces:
            self.faces.append(tuple(ix+i for i in f))
            self.mi.append(k)
    def finish(self,pivot=None):
        if not self.verts:return
        me=bpy.data.meshes.new('LANE_'+self.name)
        p=V(self.world(pivot)) if pivot!=None else V()
        points=[self.world(v) for v in self.verts]
        if pivot!=None:points=[V(q)-p for q in points]
        fs=[f[::-1] for f in self.faces] if self.side in (0,2) else self.faces
        me.from_pydata(points,[],fs)
        for k in self.keys:me.materials.append(material(k))
        me.polygons.foreach_set('material_index',self.mi)
        me.update()
        ob=obj(self.name,me)
        ob.location=p
        return ob
    def box(self,c,p,d,a=0):
        x,y,z=p
        w,b,h=[t*.5 for t in d]
        co,si=cos(a),sin(a)
        radius=EDGE_SIZES.get(self.name)
        if radius and min(d)>.009 and max(d)>.074 and (
                self.name not in ('Upper_floors','Housekeeping','Back_stairs','Accounts') or x<8):
            radius=min(radius,min(d)*.26)
            pts=[]
            for (f,g,t),axis in EDGE_POINTS:
                i=f*(w-(radius if axis!=0 else 0))
                j=g*(b-(radius if axis!=1 else 0))
                k=t*(h-(radius if axis!=2 else 0))
                pts.append((x+i*co-j*si,y+j*co+i*si,z+k))
            self.add(c,pts,EDGE_FACES)
            return
        pts=[(x+i*co-j*si,y+j*co+i*si,z+k) for k in (-h,h) for i,j in ((-w,-b),(w,-b),(w,b),(-w,b))]
        self.add(c,pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    def rod(self,c,a,b,r,n=7,r2=None):
        a,b=V(a),V(b)
        d=(b-a).normalized()
        e=d.cross(X if abs(d.z)>.91 else Z).normalized()
        g=d.cross(e)
        ring=[e*cos(tau*i/n)+g*sin(tau*i/n) for i in range(n)]
        # Pipe interiors and ends wholly buried in a joining segment.
        caps=[] if self.name in ('Wiring','Silk_lines','Coil','Woven_repairs') else [tuple(reversed(range(n))),tuple(range(n,2*n))]
        self.add(c,[p+j*w for p,w in ((a,r),(b,r if r2==None else r2)) for j in ring],
                 caps+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
    def turn(self,c,p,profile,n=14,dent=0):
        x,y,z=p
        pts=[]
        for j,(r,h) in enumerate(profile):
            for i in range(n):
                t=tau*i/n
                w=r*(1+dent*(.41*sin(2*t)+.22*sin(4*t+3*h)-.9*max(0,cos(t+6*h))**9))
                pts.append((x+w*cos(t),y+w*sin(t),z+h))
        self.add(c,pts,[(i+b,b+(i+1)%n,b+(i+1)%n+n,i+b+n) for b in range(0,len(pts)-n,n) for i in range(n)])
    def wire(self,c,p,q,r,sag,n=12):
        last=V(p)
        for j in range(1,n+1):
            t=j/n
            pt=V(p).lerp(V(q),t)-4*t*(1-t)*sag*Z
            self.rod(c,last,pt,r,5)
            last=pt

def wings():
    b=Batch('Party_walls')
    for side in (0,1):
        x0,x1=sorted((base.LANE_WALLS[side],base.LANE_X[side]))
        for j,(y0,y1,h) in enumerate(base.LANE_ROW):
            if side:y0=max(y0,base.LANE_EAST_START);h+=base.LANE_EAST_RISE
            b.box(WALL[j+side*3],((x0+x1)/2,(y0+y1)/2,h/2),(x1-x0,y1-y0,h))
            b.box('slate',((x0+x1)/2,(y0+y1)/2,h-.04),(x1-x0,y1-y0,.115))
    b.finish()

def windows(b,u,z,w,h,i,lit=False):
    c=pick(TIMBER)
    b.box('soot',(u,.018,z),(w+.15,.044,h+.14))
    b.box(c,(u,.058,z),(w+.092,.06,h+.096))
    color=pick(('curry','opal','pearl','nectar')) if lit else pick(('glass','ink','tar'))
    if b.side==2 and z<6:color='upstairs' if i==0 else 'mercury' if i==-1 else 'glass'
    cols=pick((2,3,4))
    window_trim(b,u,z,w,h,i,lit,cols)
    for j in range(cols):
        x=u+w*((j+.5)/cols-.5)
        b.box(color if j or i%3 else 'glass',(x,.089,z),(w/cols-.033,.016,h))
    for t in [-.48,.27,.48]:
        b.box(c,(u,.116,z+h*t),(w,.06,.055))
    b.box(pick(('lime','grey','slate')),(u,.107,z-h*.5-.087),(w+.25,.233,.077))
    if i%3!=1 and (u>3 or b.side==2):
        # Louvered shutter left half open.
        f=pick((-1,1))
        a=-f*U(.37,1.34)
        d=w*.43
        p=V((u+f*w*.5,.133,z+U(-.064,.021)))
        axis=V((cos(a),sin(a),0))
        for t in (0,-f*d):
            b.box(c,p+t*axis,(.057,.046,h),a)
        for j in range(13):
            b.box(c,p-f*d*.5*axis+Z*h*((j+.5)/13-.5),(d,.044,h*.062),a)


def threshold(b,u,w,i):
    for j in range(9):
        length=.348-U(.02,.116) if i%2 and j in (0,1,7) else .35+U(-.009,.008)
        c=pick(('grey','slate','tin','grey')) if j in (1,2,6,7) else 'grey'
        b.box(c,(u+(w+.26)*(j-4)/9,length*.5,.058),((w+.26)/9-.002,length,.113+U(-.003,.003)))
        if i%2 and j in (0,1,7):
            for k in range(3):
                pos=(u+(w+.26)*(j-4)/9+U(-.04,.041),length+U(.011,.046),.001)
                b.turn(c,pos,[(.023,0),(.018,U(.009,.026)),(.002,.029)],5,.38)

def door(b,u,i):
    side=b.side
    variant=i+side*9
    w=U(.905,1.093)
    h=U(1.89,2.096)
    c=('going','jade','cedar','ink','wood','wine','slate','going','cedar',
       'wine','wood','jadeite','going','wood','red','cedar','iron','oxide')[variant]
    lit=('pearl','ink','soot','curry','tar','soot','opal','soot','soot',
         'glass','soot','curry','pearl','ink','pearl','tar','soot','pearl')[variant]
    b.box(lit,(u,.055,h/2+.119),(w+.04,.076,h+.01))
    threshold(b,u,w,variant)
    jamb=pick(('lime','grey','brick','going','wood'))
    # Profiles on the side of each jamb face towards S1
    for k in (-1,1):
        x=u+k*(w*.5+.073)
        b.box(jamb,(x,.085,h/2+.103),(.129,.169,h+.196))
        b.box('wood',(x-.041,.177,h/2+.136),(.047,.037,h+.096))
        b.box('slate',(x,.107,.217),(.166,.213,.421))
        b.box('grey',(x,.117,.421),(.177,.233,.056))
        if variant%4==0:
            for t in range(9):
                b.box('jadeite' if t%4 else 'celadon',(x,.178,.564+t*.172),(.115,.026,.161))
        if variant%3==1:
            b.box('wine',(x,.202,1.267),(.091,.012,1.318))
            for q in range(7):
                b.box('reed',(x,.213,.773+.151*q),(.05,.012,.06))
        a=-k*U(.32,.474) if k==(-1)**variant and variant%6!=5 else 0
        axis=V((cos(a),sin(a),0))
        out=V((-sin(a),cos(a),0))
        p=V((u+k*w*.5,.115,h/2+.136))
        mid=p-k*w*.25*axis
        # Timber kick panel, muntins and brass hinges.
        glazed=variant in (0,3,5,10,11,14,17)
        for j in range(5):
            pc=p-k*w*(j+.5)/10*axis
            material=c if j!=0 or variant%4 else 'wood'
            if glazed:
                b.box(material,pc-Z*h*.24,(w/10-.006,.035,h*.51),a)
            else:b.box(material,pc,(w/10-.005,.032,h),a)
        if glazed:
            inside_glazing(b,mid,axis,out,w,h,a,c,variant)
            pane=lit if variant not in (5,10) else 'glass'
            b.box(pane,mid+Z*h*.221,(w*.427,.021,h*.419),a)
            for j in (-1,0,1):
                b.box(c,mid+axis*w*j*.108+Z*h*.23+.021*out,(.018,.035,h*.412),a)
                b.box(c,mid+Z*h*(.212+j*.116)+.021*out,(w*.44,.037,.021),a)
        elif i<5:
            door_ornament(b,mid,axis,out,w,h,a,c,variant)
        for j in (.043,.466):
            b.box(c,p-k*w*j*axis+.013*out,(.041,.051,h),a)
        for j in (-.413,.007,.451):
            b.box(c,mid+h*j*Z+.027*out,(w*.487,.035,.092),a)
        if variant%3==2:
            for j in range(6):
                b.box('tin' if j%2 else c,mid+Z*(-.759+.132*j)+out*.019,(w*.433,.027,.088),a)
        for t in (-.377,.365):
            q=p+Z*t*h
            b.box('ironbite',q-k*.076*axis+.037*out,(.166,.034,.055),a)
            b.rod('rust',q-Z*.075+.047*out,q+Z*.075+.047*out,.022)
            b.rod('brass',q-axis*(k*.126)+.043*out,q-axis*(k*.126)+.061*out,.009)
        q=p-axis*(k*w*.407)+.018*out-.115*Z
        b.box('iron',q,(.066,.024,.111),a)
        b.rod('brass',q,q+.044*out,.017)
        b.rod('patina',q+.039*out,q+.061*out,.031,10)
    # Some glazed transoms, other doors topped with a smoke vent.
    b.box('wood',(u,.087,h+.31),(w+.264,.171,.352))
    count=3+variant%4
    for j in range(count):
        x=u+w*((j+.5)/count-.5)
        b.box('curry' if variant%3==1 else lit,(x,.175,h+.31),(w/count-.031,.03,.227))
        if variant%4==1:
            for t in (-1,1):
                b.rod('going',(x-t*w*.43/count,.195,h+.193),(x+t*w*.43/count,.195,h+.428),.012,4)
    b.box(pick(('slate','grey','cedar')),(u,.11,h+.51),(w+.355,.239,.092))
    if variant%4==2:
        for j in range(4):
            b.box('iron',(u,.224,h+.198+j*.061),(w,.064,.021))

def door_streetface(side):
    # Narrow fixed side panes in two service bays. Seen grazing along the wall.
    b=Batch('Borrowed_light',side)
    for i in ((1,6) if side==0 else (1,3)):
        x=DOORS[side][i]-.665
        p=V((x,.168 if i==1 and not side else .231,1.418))
        b.box('wood',p,(.087,.339,1.161))
        pane=('pearl' if i==1 else 'curry') if not side else ('shellac' if i==1 else 'opal')
        b.box(pane,p-.045*X,(.018,.265,1.047))
        for g in (-1,1):
            b.box('going',p+Y*g*.149-X*.053,(.034,.042,1.147))
        for g in (-.44,-.19,.04,.365,.469):
            b.box('ink',p+g*Z-X*.065,(.026,.321,.024))
        b.box('iron',p+Y*.044-X*.064,(.025,.019,1.072))
        b.box('cedar',p-Z*.581,(.183,.372,.053))
        b.box('going',p+Z*.574,(.222,.361,.047))
        for j in range(4):
            b.box('reed',p+Z*(.427-j*.04)-X*.074,(.017,.302,.023))
    b.finish()

def balcony_z(i,side):
    return base.FLOORS[1]+(.034,-.046,.018,-.097,.056,.067)[(i+side)%6]


# A different builder made each landing. Wrap the return railing since
# this is the silhouette from across the street.
def balcony(b,u,z,w,i):
    d=U(.52,.82)
    if b.side==2:d=.883+.114*i
    c=pick(('iron','going','rust','jade'))
    style=(i+b.side)%4
    b.box(pick(('grey','slate','lime')),(u,d/2,z),(w,d,.134))
    for j in (-1,1):
        x=u+j*(w*.5-.076)
        b.rod(c,(x,0,z-.44),(x,d-.058,z-.048),.041,5)
        for a in (.26,.88):b.box(c,(x,d/2,z+a),(.044,d,.047))
        for t in range(5):
            b.box(c,(x,.19*t*d,z+.46),(.024,.023,.81))
        b.box('wood' if style in (1,3) else 'tin',(x,d/2,z+.913),(.067,d,.026))
        for y in (.09,d-.05):
            b.box(c,(x,y,z+.467),(.061,.064,.911))
            b.box('zinc',(x,y,z+.936),(.075,.078,.031))
        b.box('slate',(x+j*.076,d*.5,z-.031),(.026,d+.066,.051))
        b.box('grey',(x+j*.054,d/2,z+.046),(.061,d+.023,.059))
        b.box('tin',(x,.041,z-.297),(.089,.089,.672))
        if style==1:
            b.box('jadeite',(x,d/2,z+.328),(.043,d,.517))
            for t in range(3):b.box('celadon',(x+j*.029,d*(t+.5)/3,z+.324),(.035,d*.264,.348))
        if style==0:
            for t in range(4):
                for s in (-1,1):
                    b.rod('jade',(x+j*.01,(t+.064)*.19*d,z+.49),(x+j*.01,(t+.918)*.19*d,z+.49+s*.223),.013,5)
    for a in (.194,.763,.88):b.box(c,(u,d-.023,z+a),(w,.054,.041))
    b.box('slate',(u,d,z-.031),(w+.032,.034,.061))
    b.box('wood',(u,d-.015,z+.91),(w,.078,.042))
    if style==2:
        for j in range(8):
            x=u+(j/7-.5)*(w-.133)
            b.box(c,(x,d-.024,z+.46),(.045,.044,.824))
            if j!=7:
                for k in (-1,1):
                    b.rod('tin',(x,d-.023,z+.47+.257*k),(x+(w-.133)/7,d-.023,z+.47-.257*k),.014,5)
    else:
        for t in range(18):
            x=u+(t/17-.5)*(w-.125)
            b.box(c,(x,d-.023,z+.46),(.022,.024,.81))
            if style==0 and t%2:b.box('jade',(x,d,z+.491),(.052,.049,.055))
    if b.side==2 or i<2:
        ledge_detail(b.side,u,z,w,d,i)
    if b.side!=2 and i in (0,1,3):
        iron_roses(b.side,u-w*.5+.046,.12,z+.539,.084)

def ledge_detail(side,u,z,w,d,i):
    b=Batch('Concrete_repairs',side)
    # Missing tiles and repairs on the edge towards the street.
    src=rng.getstate()
    for j in range(round(w/.102)):
        if j%7==2:continue
        b.box(pick(('jadeite','grey','lime','pink')),(u-w*.5+.056+j*.101,d+.012,z+.021),(.096,.026,.072))
    for j in range(round(d/.102)):
        if j==4:continue
        b.box('lime' if not i else 'slate',(u-w/2-.015,.06+.101*j,z+.022),(.018,.094,.071))
    for j in range(39):
        x=u-w/2-.026
        y=U(.028,d)
        h=U(.016,.079)
        g=U(.003,.013)
        b.add(pick(('grey','moss','slate')),[(x,y-g,z+.033),(x,y+g,z+.034),(x,y,z-h)],[(0,1,2)])
    # Bamboo poles are tied to the railings.
    x=u-w/2+.112
    y=d-.043
    for j in range(2):
        p=V((x+j*.063,y-.04*j,z+.118))
        q=p+V((.16+j*.217,.042,U(1.613,2.114)))
        b.rod('reed' if j==0 else 'going',p,q,.021)
        for k in range(5):
            r=p.lerp(q,k/5)
            b.rod('wood',r,r+.021*Z,.024)
    b.finish()
    rng.setstate(src)

def iron_roses(side,u,y,z,r):
    b=Batch('Iron_roses',side)
    for k in range(3):
        c=V((u,y+k*r*2.24,z))
        for j in range(16):
            a=tau*j/16
            b.rod('jade',c+(Y*cos(a)+Z*sin(a))*r,c+(Y*cos(a+tau/16)+Z*sin(a+tau/16))*r,.011,5)
        for j in (-1,1):b.rod('going',c+Z*j*r,c+Z*j*.224,.012,5)
    b.finish()

# Hanging fishbone fern. Petioles crease the blade along its length.
COLORS.update({'chartreuse':(.32,.406,.064),'sprout':(.108,.279,.09),
               'frond':(.048,.172,.071),'clay':(.358,.112,.052)})
def fern(side,u,v,z,scale,index):
    p=V((u,v,z))
    b=Batch('Hanging_planters',side)
    b.turn('clay' if index%2 else 'jade',p,[(.116,0),(.193,.221),(.207,.226),(.205,.264),(.174,.265),(.172,.239)],18,.074)
    b.turn('soot',p,[(.177,.241),(.001,.24)],15)
    b.turn('oxide',p,[(.18,.19),(.191,.197),(.187,.211)],16)
    b.box('cedar',p-.016*Z,(.38,.387,.057))
    b.rod('iron',p-.024*Z,p-Y*v-.026*Z,.032,5)
    b.rod('going',p-.045*Z,p-Y*v-Z*.39,.018)
    b.finish()
    root=p+Z*.241
    b=Batch('Fern',side)
    for j in range(11):
        a=U(0,tau)
        axis=V((sin(a),cos(a),0))
        off=V((-cos(a),sin(a),0))
        reach=U(.222,.447)*scale
        lift=U(.15,.292)*scale
        fall=U(.10,.709)*scale
        c=pick(('olive','frond','sprout','leaf','olive'))
        def point(t):
            return root+axis*reach*sin(1.777*t)+Z*(lift*sin(pi*t)-fall*t*t)+off*.04*sin(t*6)
        for k in range(10):
            t=k*.091
            q=point(t)
            nxt=point(t+.091)
            tangent=(nxt-q).normalized()
            b.rod('moss',q,nxt,.005,4)
            for s in (-1,1):
                m=.09*(1-.52*t)*scale
                mid=q+off*s*m*.52+Z*.013+tangent*m*.19
                tip=q+off*s*m+tangent*m*.59-Z*.017
                b.add('chartreuse' if j==1 else c,[q,mid+tangent*m*.25,mid+Z*.007,mid-tangent*m*.24,tip],[(0,1,2),(0,2,3),(1,4,2),(2,4,3)])
    ob=b.finish(root)
    for f in range(-2,128,5):
        g=math.exp(-((f-36-index)/10.4)**2)+math.exp(-((f-94-index)/10.2)**2)
        ob.rotation_euler.y=-.219*g+.055*sin(f*.27+index)
        ob.rotation_euler.x=-.116*g+.067*sin(f*.186+index*2)
        ob.rotation_euler.z=.166*g+.053*cos(f*.317-index)
        ob.keyframe_insert('rotation_euler',frame=f)

def planting():
    for i,(side,u,d,z,scale) in enumerate(((0,3.626,.296,4.397,.858),(1,3.487,.364,4.628,.796),
                     (1,6.266,.588,4.493,1.22),(0,7.154,.661,4.408,.953),
                     (2,MID+.857,.931,4.44,.86),(2,MID-.764,.896,7.538,1.16),
                     (0,4.016,.279,6.821,1.095),(1,4.84,.223,5.884,.936))):
        fern(side,u,d,z,scale,i)


def tin(b,u,z,w,d,i):
    # Two purlins under a corrugated patched sheet. Buckled valleys,
    # missing fingers, flashings and an open folded rain-channel.
    n=round(w/.114)
    skip=rng.randrange(n)
    color=pick(TIN)
    slope=U(.196,.289)
    bias=U(-.027,.026)
    depth=6 if i<3 else 3
    zfront=z-slope*d
    def ht(x,t):return z-slope*t*d+.0187*cos(tau*x)+bias*(x/n-.5)-.015*sin(pi*t)
    for j in range(n):
        if j==skip:continue
        length=d+U(-.041,.014)
        x=u-w/2+j*w/n
        ps=[]
        segments=8 if i<3 else 6
        for f in range(depth+1):
            for k in range(segments+1):
                t=f/depth
                u0=j+k/segments
                zz=ht(u0,t)+U(-.004,.004)+(.017*t*t if j==skip+1 else 0)
                ps.append((x+w/n*(k/segments),t*length,zz))
        c=color if j%8 or j==0 else pick(TIN)
        b.add(c,ps,[(k,k+1,k+2+segments,k+1+segments) for k in range(depth*(segments+1)) if k%(segments+1)!=segments])
        mouth=ps[-(segments+1):]
        b.add('ironbite',mouth+[(x,y+.003,z-.009) for x,y,z in mouth],
              [(k,k+1,k+segments+2,k+segments+1) for k in range(segments)])
        if j%3==0:
            for t in (.199,.82):
                p=V((x,t*length,ht(j,t)))
                b.rod('iron',p-Z*.011,p+Z*.012,.012,6)
    for f in (-1,1):
        x=u+w*.417*f
        b.rod('iron',(x,.015,z-.554),(x,d*.86,z-slope*.86*d-.031),.024)
        b.rod('wood',(x,0,z-.043),(x,d*.979,z-slope*d-.031),.035,5)
        b.rod('seal',(x,.167,z-.311),(x,.167,z-.081),.014,5)
        b.box('ironbite',(x,.035,z-.377),(.083,.092,.406))
    for t in (.156,.841):
        b.box('rust',(u,t*d,z-slope*t*d-.05),(w,.048,.052))
    if i%3==1 or i==0:
        # Gutter hangs off hooks. Its dark inner strip gives a real cut edge.
        vs=[]
        for x in (u-w*.527,u+w*.527):
            for j in range(9):
                a=pi*j/8
                vs.append((x,d-.041*cos(a),zfront-.044-.044*sin(a)+bias*(x-u)/w))
        b.add('zinc' if i==0 else 'going',vs,[(k,k+1,k+10,k+9) for k in range(8)])
        for f in (-1,1):
            b.rod('iron',(u-w*.529,d+.041*f,zfront-.044-bias*.53),(u+w*.529,d+.041*f,zfront-.044+bias*.53),.009,6)
        for j in range(4):
            x=u+w*(j-.5*3)*.282
            b.box('ironbite',(x,d+.038,zfront-.051),(.027,.019,.103))
            b.box('ironbite',(x,d-.039,zfront-.089),(.028,.166,.021))
        b.rod('ironbite',(u+w*.496,d,zfront-.072),(u+w*.496,d,zfront-.192),.037,8)
    elif i%3==2:
        for k in range(24):
            x=u+w*((k+.5)/24-.5)
            h=U(.09,.121)
            b.box('going' if k%3 else 'jadeite',(x,d-.016,zfront-h*.5-.028),(w/24-.002,.031,h))
    b.box('slate',(u,.043,z+.016),(w+.052,.096,.121))

def lamp(b,u,z,live=False):
    style=round(u*.863+b.side)%4
    d=.644 if live else U(.238,.366)
    p=V((u,d,z))
    b.rod('iron',p+.198*Z,p+.198*Z-Y*d,.021)
    b.box('ironbite',(u,.041,z+.14),(.114,.08,.242))
    b.rod('iron',p+.052*Z,p+.21*Z,.035)
    b.turn('brass',p,[(.035,.013),(.048,.041),(.047,.119),(.032,.14)],11)
    r=.204 if live else (.119,.17,.166,.128)[style]
    c=('jade','going','oxide','ink')[style]
    b.turn(c,p,[(r,.044),(r+.007,.05),(r,.057),(r*.91,.061),(.064,.132),(.038,.135)],19)
    b.turn('milk',p,[(r,.043),(.05,.099)],18)
    if style%2 or live:
        for j in range(4):
            d1=V((cos(j*pi/2+.241),sin(j*pi/2+.241),0))
            b.rod('iron',p+d1*.085+Z*.059,p+d1*.061-Z*.078,.005)
        b.turn('iron',p,[(.069,-.072),(.069,-.081),(.057,-.081)],12)
    c='stair' if live else ('opal','milk','curry','pearl')[style]
    b.turn(c,p,[(0,-.058),(.028,-.054),(.041,-.041),(.05,-.017),(.049,.012),(.031,.041),(.03,.055)],14)
    if live:
        b.turn('stair',p,[(.06,.093),(.167,.051),(.189,.047)],24)
        la=bpy.data.lights.new('LANE_LAMP_half_landing','POINT')
        la.color=(1,.56,.205)
        la.shadow_soft_size=.092
        ob=obj('LAMP_half_landing',la)
        ob.location=b.world(p-.124*Z+Y*.026)
        sock=craft.principled(material('stair')).inputs['Emission Strength']
        for frame,factor in [(1,1),(27,1),(29,.22),(31,.83),(34,.37),(38,1),(78,.96),(79,.3),(81,.95),(84,.22),(87,.46),(92,1),(120,.95)]:
            la.energy=25*factor
            la.keyframe_insert('energy',frame=frame)
            sock.default_value=2.4*factor
            sock.keyframe_insert('default_value',frame=frame)
        la.animation_data.action.name='LANE_Dropout'
        sock.id_data.animation_data.action.name='LANE_Edison'

def pipe(b,u,top,i):
    c=pick(('iron','tin','going','oxide','slate'))
    h=top-.47
    b.rod(c,(u,.112,.205),(u,.112,h),.063,12)
    b.rod(c,(u,.112,.213),(u,.25,.082),.067,10)
    b.turn(c,(u,.112,h),[(.061,-.03),(.128,.142),(.128,.241),(.14,.25),(.14,.28),(.122,.28)],10)
    for z in (.46,1.87,3.18,h-.23):
        b.rod('rust',(u,.112,z),(u,.112,z+.069),.077,12)
        b.box('iron',(u,.051,z+.028),(.201,.092,.069))
    if i%3==0:
        for j in range(15):
            p=V((u+U(-.071,.071),.116+U(-.073,.071),h+.226))
            b.rod(pick(('wood','moss','reed')),p,p+V((U(-.116,.116),U(-.055,.076),U(.064,.26))),.012,4)
    b.box('lime',(u+.087,.012,h-.726),(.025,.027,1.85))


# Brush skeletons, in tenths of a printing square. Left to right on the sign
# shop, top to bottom on the alley boards. Tapered strokes and uneven baselines.
STROKES={
'\u65e5':['21 29','21 81 89','25 85','29 89'],
'\u7528':['11 16 08 09','11 91 99 89','14 94','16 96','51 59'],
'\u767e':['01 91','51 43','23 29','23 83 89','26 86','29 89'],
'\u8d27':['41 23 04','23 25','61 64 75 95 94','92 83 63','25 28','25 85 88','56 57 48 19','68 99'],
'\u7c73':['51 59','11 33','91 73','04 94','54 27 08','54 77 98'],
'\u8336':['02 92','31 33','71 73','53 35 06','53 75 96','36 76','55 59 49','37 19','77 99'],
'\u6c34':['50 59 39','14 34 26 08','51 65 78 99','93 65'],
'\u5e03':['02 92','40 34 16 07','35 38','35 85 88 78','53 59'],
'\u6cb9':['11 22','04 15','08 26','44 49','44 94 99','60 69','47 97','49 99'],
'\u4e94':['11 81','41 29','14 74 79','09 99'],
'\u91d1':['50 33 05','50 73 95','34 74','16 86','54 59','27 38','87 78','09 99'],
'\u5f00':['11 91','05 95','31 36 28 19','71 79'],
'\u8863':['40 51','02 92','52 35 07','35 39 57','52 66 78 99','94 65'],
'\u4e2d':['23 27','23 83 87','26 86','50 59'],
'\u5fc3':['15 08','34 38 49 79 87','41 63','85 97'],
'\u6728':['04 94','50 59','54 37 09','54 77 99'],
'\u5de5':['11 91','51 59','09 99'],
'\u5c0f':['51 59 39','24 07','74 97'],
'\u98df':['50 22 04','50 72 94','52 53','33 39 58','33 73 76 36','35 75','56 68 99','87 68'],
'\u9762':['01 91','51 43','13 19','13 93 99','19 99','33 39','73 79','35 75','37 77'],
'\u82b1':['02 92','31 33','71 73','44 25 07','26 29','64 68 79 99 98','95 66'],
'\u7c89':['21 29','03 14','43 34','05 45','25 07','26 47','61 55 45','71 94','55 85 89 79','65 67 49'],
'\u5341':['04 94','51 59'],
'\u4e00':['05 95'],
'\u4e8c':['12 82','08 98'],
'\u4e09':['11 81','25 75','09 99'],
'\u95e8':['10 21','13 19','41 91 99 79'],
'\u5357':['01 91','50 53','13 19','13 93 99 89','34 45','74 65','35 75','37 77','55 59'],
'\u5317':['04 34','31 39','08 37','61 68 79 99 97','94 65'],
'\u5df7':['02 92','31 35','71 75','05 95','35 17 07','75 87 97','36 76 77 37','36 38 49 89 88'],
'1':['23 51 59','29 89'],
'2':['13 22 41 71 82 84 16 19 89'],
'3':['12 31 71 82 84 55 85 97 88 69 39 18'],
'4':['70 16 96','70 79'],
'5':['91 21 15 34 74 95 97 89 29 18'],
'6':['81 41 23 16 28 49 79 88 86 75 45 16'],
'7':['11 91 54 49'],
'8':['21 71 83 75 25 13 21','25 17 29 79 87 75'],
'9':['74 45 25 13 21 61 82 86 78 59 39'],
'0':['31 71 83 87 79 39 18 12 31']}
def letter(b,c,p,axis,glyph,w,h=None,ink=.089):
    h=h or w
    layer=0
    for stroke in STROKES[glyph]:
        pts=[V(p)+axis*(int(s[0])-4.75)*w*.1+Z*(5-int(s[1]))*h*.1 for s in stroke.split()]
        thickness=w*ink*U(.82,1.18)
        for j,(a,d) in enumerate(zip(pts,pts[1:])):
            tangent=(d-a).normalized()
            cross=(Z*tangent.dot(axis)-axis*tangent.z)*thickness*.5
            layer+=.000049
            rise=layer*(Y if b.side==2 else -X)
            start=a-tangent*thickness*.41+rise
            end=d+tangent*thickness*.4+rise
            pen=U(.77,1.2)
            b.add(c,[start-cross,start+cross,end+cross*pen,end-cross*pen],[(0,1,2,3)])

def signs(side):
    # Hot water, rice, flour, carpentry, Gate 2, cloth and hardware
    names=(('\u5f00\u6c34','\u7c73','\u9762\u7c89','\u6728\u5de5','\u4e8c\u95e8','\u5e03','\u4e94\u91d1'),
           # Tea, flowers, South Alley, snacks, oil, Gate 3 and clothing
           ('\u8336','\u82b1','\u5357\u5df7','\u5c0f\u98df','\u6cb9','\u4e09\u95e8','\u8863'))[side]
    for j,(u,z) in enumerate(SIGN_SITES[side]):
        b=Batch('Blade',side)
        w=((.284,.46,.391,.347,.386,.411,.445),(.381,.542,.368,.359,.423,.281,.457))[side][j]
        v=.254 if j==0 else (.31,.499,.515,.903,1.024,.557,.492)[j]
        if j==1:v=.884 if side else .83
        if side and j==0:v=.364
        if not side and j==0:v=.301
        if side and j==4:z+=.174
        if side and j==3:v=.968
        if side and j==5:v,w=.377,.265
        label=names[j]
        h=w*(1.169 if len(label)==1 else 1.958)
        if side and j in (0,1):h=w*(1.02 if j==0 else 1.047)
        if j==3:h*=1.168 if side else .957
        top=z+h/2+.151
        b.rod('iron',(u,0,top),(u,v+w*.54,top),.023)
        b.rod('iron',(u,.01,top+.224),(u,v,top),.016)
        b.box('rust',(u,.042,top+.099),(.128,.106,.356))
        b.finish()
        b=Batch('Hanging_board',side)
        b.rod('patina',(u-.041,v,top),(u+.044,v,top),.024,8)
        for q in [-.36,.36]:
            b.rod('rust',(u,v,top),(u,v+q*w,z+h/2),.009)
        bg,ink=(('blue','milk'),('paper','milk'),('linen','wine'),('jade','pearl'),('wood','linen'),('wine','curry'),('milk','ink'))[j]
        if j==0:ink='newsprint' if not side else 'pearl'
        if j==1:bg,ink=('porcelain','wine') if side else ('ricebox','ink')
        if not side and j==2:bg,ink='linen','wine'
        if side and j==4:bg,ink='jadeite','ink'
        enamel(b,u,v,z,w,h,j,bg,ink,label)
        ob=b.finish((u,v,top))
        ob.rotation_euler.z=(-1)**(j+side)*U(.079,.213)
        ob.rotation_euler.y=(.063,-.124,-.105,.071,.102,-.088,.059)[j]*(1-2*side)
        ob.rotation_euler.x=(-1)**(j+side)*(.097 if j else .048)
        if j in (1,3,5):
            sign_wind(ob,side,j)

def provisions(b,x,v,z,i):
    # Keep the existing stream of draws for the neighbouring architecture.
    rng.randrange(10)
    U(.126,.223)
    return shop_stock(b,x,v,z,i)
def emporium():
    b=Batch('Sundries',2)
    # A pool of light in a cluttered passage, cooler spill from the tube.
    b.box('going',(MID+.07,.016,1.542),(2.728,.089,3.06))
    b.box('shop',(MID+.012,.063,1.355),(2.337,.033,2.335))
    b.box('curry',(MID-.548,.083,1.26),(.501,.033,2.251))
    b.box('pearl',(MID-.137,.087,1.27),(.231,.032,2.19))
    b.box('wood',(MID-.354,.11,1.28),(.042,.066,2.343))
    b.box('reed',(MID-.144,.123,1.983),(.357,.052,.516))
    b.box('paper',(MID-.143,.154,2.139),(.328,.016,.167))
    b.box('milk',(MID-.143,.156,1.901),(.314,.015,.292))
    letter(b,'wine',(MID-.198,.166,1.902),X,'2',.099,.137)
    letter(b,'wine',(MID-.089,.166,1.902),X,'7',.099,.137)
    b.box('brick',(MID-.262,.276,.078),(1.172,.615,.121))
    b.box('slate',(MID-.169,.506,.054),(1.046,.387,.069))
    for x in (-1.256,-.818,.91,1.23):
        b.box('going',(MID+x,.335,1.338),(.113,.48,2.65))
        b.box('wood',(MID+x,.584,1.338),(.081,.044,2.65))
        for j in range(4):
            b.box('oxide',(MID+x,.614,.442+.58*j),(.113,.02,.077))
    for i in range(7):
        b.box('jade',(MID-.799-i*.072,.56,1.31),(.064,.097,2.41),.216)
    # Back shelves
    for i in range(4):
        z=1.103+i*.309
        b.box('cedar',(MID+.696,.243,z),(1.201,.289,.039))
        for j in range(11):
            if j in (4,9) and i%2:continue
            provisions(b,MID+.174+.098*j,.289+U(-.044,.036),z+.018,i+j)
    b.box('wood',(MID+.633,.556,.416),(1.292,.482,.777))
    b.box('going',(MID+.633,.841,.369),(1.291,.143,.629))
    b.box('oxide',(MID+.628,.921,.202),(1.38,.051,.131))
    b.box('nectar',(MID+.624,.788,.856),(1.198,.017,.426))
    for i in range(6):
        b.box('wood',(MID+.062+i*.227,.89,.841),(.022,.092,.439))
        if i!=5:
            provisions(b,MID+.162+i*.227,.874,.682,i)
            provisions(b,MID+.244+i*.227,.874,.682,i+2)
    b.box('zinc',(MID+.611,.633,1.067),(1.397,.643,.059))
    for i in range(4):
        b.turn('wood' if i%2==0 else 'amber',(MID+.319+.201*i,.629,1.095),[(.07,0),(.094,.08),(.091,.14),(.07,.176),(.01,.183)],12)
        b.rod('reed',(MID+.319+.201*i,.629,1.257),(MID+.319+.201*i,.629,1.302),.079,10)
    for i in (0,1,2,3):
        x=MID-.975+i*.633
        b.box('wine',(x,.603,2.803),(.644,.163,.558))
        b.box('paper',(x,.692,2.783),(.56,.018,.462))
        # Household goods
        letter(b,'cream_sign',(x,.705,2.764+U(-.01,.02)),X,'\u65e5\u7528\u767e\u8d27'[i],.351,.409,.092)
    b.rod('tube',(MID-.364,.74,2.415),(MID+.525,.74,2.415),.032,12)
    b.box('wood',(MID+.075,.733,2.474),(1.05,.137,.06))
    for j in (-1,1):b.rod('iron',(MID+.46*j,.734,2.46),(MID+.46*j,.65,2.617),.012)
    b.finish()
    shopfront()

def side_height(side,u):
    for y0,y1,h in reversed(base.LANE_ROW):
        if u>=max(y0,base.LANE_EAST_START if side else 0):
            return h+side*base.LANE_EAST_RISE
    return base.EAST_ROW[0][2] if side else base.HOUSE_TOP

def sides(side):
    rng.seed(SEED+50+side)
    door_streetface(side)
    b=Batch('Back_stairs',side)
    for i,u in enumerate(DOORS[side]):
        rng.seed(SEED+233+side*11+i)
        door(b,u,i)
        if i not in (4,7):
            tin(b,u,2.993+U(-.04,.121),U(1.433,1.687),.356 if u<3 else U(.541,.881),i)
            live=side==1 and i==2
            lamp(b,u+(.17 if live else U(-.374,.39)),2.486 if live else U(2.541,2.671),live)
    for i,u in enumerate(PIPES[side]):
        if i:pipe(b,u,side_height(side,u),i)
    b.finish()
    rng.seed(SEED+41+side)
    b=Batch('Upper_floors',side)
    for i,u in enumerate(BALCS[side]):balcony(b,u,balcony_z(i,side),min(U(1.77,2.34),2*(u-(3.59 if side==0 else 3.024))),i)
    for i,u in enumerate((1.52,3.81,5.01,6.98,8.02,10.62,11.99,14.49,16.76,19.13,21.17)):
        for j,z in enumerate(base.FLOORS[1:3]):
            if side_height(side,u)>z+2.59:
                windows(b,u,z+(1.237 if i==0 and j==0 else 1.41),1.17 if i not in (1,2,3,4) else .89,min(U(1.35,1.71),1.382 if i==0 and j==0 else 1.71),i+j,(i+side+2*j)%3==0)
    b.finish()
    rng.seed(SEED+45+side)
    signs(side)

def turning():
    a,d=base.STOP_BOX
    b=Batch('Last_shop',2)
    b.box('slate',((a[0]+d[0])/2,(TURN-a[1]+TURN-d[1])/2,.007),(d[0]-a[0],d[1]-a[1],.016))
    for x0,x1,v,h,c in [(a[0],L+.38,.72,7.6,'grey'),(L+.38,R-.03,0,d[2],'pink'),(R-.03,d[0],-.5,8.65,'lime')]:
        b.box(c,((x0+x1)/2,(v+TURN-d[1])/2,h/2),(x1-x0,v+d[1]-TURN,h))
    for j in (0,1):
        z=base.FLOORS[j+1]
        balcony(b,MID+.128,z,3.14,j)
        for i in (-1,0,1):
            windows(b,MID+.149+.929*i,z+1.425,.756,1.65,i+j,(j==0 and i!=1) or (j==1 and i==1))
    pipe(b,R-.205,10.61,3)
    emporium()
    tin(b,MID+.08,3.44,3.09,1.038,0)
    b.finish()

# Laundry. A line's entries give Y, attachment heights, offset of east
# hook in Y, and garment type and position across the span.
LINES=(
 (3.67,4.65,4.884,.612,(('shirt',.352,.664,.775,'rice'),('pants',.626,.371,.876,'indigo'))),
 (4.94,6.24,6.73,-.651,(('towel',.282,.281,.449,'melon'),('pants',.404,.367,.774,'coal'),('shirt',.69,.659,.687,'rain'))),
 (5.27,8.24,6.21,.85,()),
 (6.035,5.115,4.964,-.608,(('towel',.268,.31,.473,'rain'),('sheet',.499,.795,1.013,'plum'),('towel',.677,.232,.418,'rice'))),
 (6.88,7.65,6.558,-.995,()),
 (7.916,4.33,4.672,.215,(('pants',.323,.41,.824,'coal'),('rag',.48,.205,.313,'rice'),('shirt',.632,.583,.684,'bottle'))),
 (8.443,6.226,5.78,1.23,(('towel',.283,.363,.61,'bottle'),('towel',.461,.422,.691,'rice'),('shirt',.648,.51,.537,'melon'))),
 (9.337,5.77,6.26,-.916,()),
 (10.29,5.19,5.629,.868,(('rag',.302,.24,.37,'plum'),('shirt',.463,.651,.805,'rice'),('towel',.661,.423,.802,'rain'))),
 (11.38,4.11,4.62,-.336,()),
 (12.279,5.671,5.93,-.672,(('rag',.22,.19,.364,'melon'),('shirt',.378,.652,.693,'bottle'),('pants',.593,.396,.776,'coal'),('rag',.735,.204,.368,'rice'))),
 (13.75,7.85,8.26,.667,(('sheet',.319,.858,.927,'melon'),('shirt',.567,.543,.595,'plum'),('towel',.711,.22,.405,'rain'))),
 (14.946,4.14,4.622,.652,(('towel',.347,.379,.507,'rice'),('pants',.55,.412,.863,'indigo'),('rag',.717,.217,.349,'melon'))),
 (15.588,6.66,5.988,-.826,()),
 (16.967,6.22,6.015,.479,(('towel',.28,.312,.639,'plum'),('shirt',.43,.614,.684,'rice'),('shirt',.646,.604,.681,'rain'))),
 (18.517,4.931,4.66,-.674,()),
 (20.16,5.887,6.043,.332,(('rag',.29,.191,.378,'rice'),('rag',.403,.228,.338,'plum'),('shirt',.567,.587,.655,'rain'),('rag',.728,.226,.4,'coal'))))
COTTON={'rice':(.755,.654,.511),'rain':(.24,.388,.439),'plum':(.451,.065,.07),'coal':(.067,.086,.096),
        'indigo':(.045,.087,.19),'melon':(.578,.29,.142),'bottle':(.10,.248,.18)}
COLORS.update(COTTON)

def fabric(m,color):
    nt=m.node_tree
    bs=craft.principled(m)
    bs.inputs['Sheen Weight'].default_value=.22
    bs.inputs['Sheen Roughness'].default_value=.48
    tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
    tr.inputs['Color'].default_value=(*color,1)
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.29 if color==COTTON['rice'] else .17
    nt.links.new(bs.outputs[0],mix.inputs[1])
    nt.links.new(tr.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])

def wash_item(b,line,j,k,kind,t,w,h,c):
    # Pinned shoulders or cuffs. Build the folded rest shape and two modes
    # of cloth movement on shared coordinates, preserving the pegged seam.
    seed=SEED+j*71+k*17
    r=random.Random(seed)
    phase=r.uniform(0,tau)
    nx,ny=(24,22) if j<7 else (16,16)
    clip=.263 if kind=='shirt' else .399
    for f in (-1,1):
        q=line(t+f*clip*w/(R-L))
        b.box(pick(('reed','wine','blue','jade','linen')),q+Z*.023,(.02,.021,.104),U(-.3,.3))
        b.rod('rust',q-X*.017+Z*.021,q+X*.017+Z*.021,.008,5)
    rest=[];gust=[];flutter=[]
    fs=[];idx=[]
    trim='indigo' if c=='rice' else 'rice'
    for m in range(ny+1):
        v=m/ny
        for i in range(nx+1):
            s=i/nx-.5
            x=s
            if kind=='shirt':
                x*=.752+.266*min(1,v*5) if v<.32 else .959-.068*v
            elif kind=='pants':
                x*=.924+.094*sin(v*4)
                if abs(s)<.146:x*=1+v*.19
            neck=.091*max(0,1-abs(6*s))**.62*(1-v)**6 if kind=='shirt' else 0
            sag=(.027*h*sin(6.99*(s+clip))**2)*(1-v)**4
            head=line(t+w*x/(R-L))
            offset=h*(v-.012)+neck+sag+v**2*(.038*sin(s*3+phase)+.009*sin(22*s+phase))
            if kind=='shirt':
                # Gravity pulls the unpegged sleeve corners down.
                offset+=.111*max(0,abs(s)*3.12-1)*max(0,1-v*2.82)
                offset+=.024*v**3*sin(s*12+phase)
                if j<7:
                    offset+=.14*max(0,abs(s)-.28)*(max(0,1-abs(v-.276)*4))
                    offset+=.014*v**2*sin(s*21+phase)-.273*max(0,abs(s)-.24)*v**7
                    x+=.023*sin(v*6+phase)*v
                    head=line(t+w*x/(R-L))
            if j<6 and kind=='pants':
                offset+=v**2*(.029*sin(s*9+phase)+.008*cos(v*3+s*25))
            if j==3 and kind=='sheet':
                offset+=.032*sin(5*s-.48)*v+.011*cos(33*s-v)*v**3
            fold=sin(22*s+phase+2*v)+.39*sin(41*s-3*v+phase)+.367*sin(10*s+4*v)
            if j<7:
                fold+=.243*sin(46*s+6*v+phase)+.157*sin(58*s-13*v+phase)+.168*sin(34*v+7*s)
                if kind=='shirt':fold+=.469*cos(22*v-17*abs(s))*(1-v)**3
            point=head+V((v*.052*h*sin(phase)+.022*v*sin(v*4+phase+s*3),
                       (.007+.038*v)*fold+.047*h*sin(phase+v*3)*v,-offset))
            rest.append(point)
            gust.append(point+V((h*v*(.244+.053*sin(4*v+phase+s*5)),
                                  -h*v*(.273+.093*sin(3*v-phase+6*s))+.017*v*fold,
                                  h*v*v*(.081+.042*sin(4*s+phase)))))
            flutter.append(point+V((.046*v*sin(6*v+s*5+phase),.079*v*sin(6*v-s*7+phase),.036*v*.8*sin(4*v+8*s))))
            if i==nx or m==ny:continue
            if kind=='shirt' and m>=ny//3 and (i<nx//6 or i>=nx-nx//6):continue
            if kind=='pants' and abs((i+.5)/nx-.5)<(.076 if m>ny*.78 else .041) and m>ny*.28:continue
            a=m*(nx+1)+i
            fs.append((a,a+nx+1,a+nx+2,a+1))
            stripe=(kind=='shirt' and ((m==0 and abs(s)<.163) or (m==ny//3-2 and abs(s)>.34))) or (
                 kind=='towel' and m in (2,ny-4,ny-2)) or (kind=='sheet' and (i in (2,4) or m in (3,ny-3))) or (
                 kind=='shirt' and j%5==2 and m in (8,10,12,14))
            if kind=='sheet' and 6<i<nx-5 and 5<m<ny-5:
                stripe=stripe or (i%5==2 and m%6==3)
            idx.append(int(stripe))
    me=bpy.data.meshes.new('LANE_'+kind)
    me.from_pydata(rest,[],fs)
    me.materials.append(material(c))
    me.materials.append(material(trim))
    me.polygons.foreach_set('material_index',idx)
    me.polygons.foreach_set('use_smooth',[True]*len(fs))
    me.update()
    print_cotton(me,nx,ny,kind,j,c)
    ob=obj(kind,me)
    ob.shape_key_add(name='Still')
    keys=ob.data.shape_keys
    keys.name='LANE_'+kind+'_breeze'
    for n,(name,pts) in enumerate((('Wind',gust),('Ripple',flutter))):
        key=ob.shape_key_add(name=name)
        key.slider_min=-1
        key.slider_max=1.1
        key.data.foreach_set('co',[f for q in pts for f in q])
        for f in range(-5,129,4):
            t0=f-j*.487-k*1.28
            pulse=math.exp(-((t0-35)/10.1)**2)+.86*math.exp(-((t0-94)/10.85)**2)
            key.value=(.87*pulse+.113*sin(t0*.148+phase)+.032*sin(t0*.46)) if n==0 else (
                 (.345+pulse*.413)*sin(t0*.268+phase)+.149*sin(t0*.457+phase-.75))
            key.keyframe_insert('value',frame=f)
    keys.animation_data.action.name='LANE_'+kind+'_wind'
    if j<7:
        sol=ob.modifiers.new('Cotton hem','SOLIDIFY')
        sol.thickness=.0013
        sol.use_rim_only=True

def washing():
    b=Batch('Silk_lines')
    for j,(y,z1,z2,dy,load) in enumerate(LINES):
        a=V((L,y,z1))
        q=V((R,y+dy,z2))
        sag=U(.128,.244) if load else U(.069,.148)
        def line(t):return a.lerp(q,t)-Z*(4*t*(1-t)*sag)
        b.wire('iron' if not load else 'wood',a,q,.007 if load else .009,sag,24)
        for pt,d in ((a,1),(q,-1)):
            b.rod('iron',pt,pt+X*d*.122,.017)
            b.rod('milk',pt+.044*d*X,pt+.077*d*X,.038)
        for k,item in enumerate(load):
            wash_item(b,line,j,k,*item)
    b.finish()

def build():
    global mats,col
    rng.seed(SEED)
    mats={}
    col=bpy.data.collections.new('LANE')
    bpy.context.scene.collection.children.link(col)
    wings()
    sides(0)
    sides(1)
    rng.seed(SEED+72)
    turning()
    rng.seed(SEED+2)
    washing()
    rng.seed(SEED+3)
    skyline()
    for side in range(2):
        utilities(side)
        household(side)
        patches(side)
    deliveries()
    rng.seed(SEED+6)
    for side in range(2):
        cast_pipe(side)
        quoins(side)
        garter(side)
        looped_wire(side)
        runoff(side)
    rng.seed(SEED+127)
    breakers()
    rooflife()
    rng.seed(SEED+144)
    planting()
    for side in (0,1):
        rng.seed(SEED+159+side)
        floor_clutter(side)
        doorway_clutter(side)
    entrance()
    extractor()
    rng.seed(SEED+219)
    for side in (0,1):oxidation(side)
    mended_gate()
    counter_light()
    wire_repairs()
    flight()
    listener()
    for side in (0,1):bills_and_fuses(side)
    offerings()
    for side in (0,1):
        stores(side)
        ogee(side)

# Rooftop service enclosures, header tanks, television aerials.
def skyline():
    b=Batch('Roosts')
    for i in range(N_CAGES):
        side=i%2
        u=(11.924,14.16,16.56,19.03,21.09)[i//2]
        z=side_height(side,u)
        x=base.LANE_X[side]+(1 if side else -1)*U(.57,.89)
        c=pick(('tin','rust','going','iron'))
        w,d,h=U(.8,1.07),U(1.1,1.59),U(.79,1.53)
        for f in (-1,1):
            for g in (-1,1):
                b.box(c,(x+f*w/2,u+g*d/2,z+h/2),(.038,.038,h))
            for j in range(11):
                b.box(c,(x+f*w/2,u+d*(j/10-.5),z+h/2),(.015,.015,h))
                b.box(c,(x+w*(j/10-.5),u+f*d/2,z+h/2),(.015,.015,h))
            for k in (.06,h*.5,h):
                b.box(c,(x+f*w/2,u,z+k),(.032,d,.034))
                b.box(c,(x,u+f*d/2,z+k),(w,.032,.034))
        if i%3:
            b.box(pick(TIN),(x,u,z+h),(w+.141,d+.14,.047))
            b.turn(pick(('oxide','ink','jade','zinc')),(x,u,z),[(.32,.04),(.321,.58),(.28,.64),(.007,.65)],16)
    for j in range(N_AERIALS):
        side=j%2
        u=U(base.LANE_EAST_START+.34,END-.46)
        z=side_height(side,u)
        x=base.LANE_X[side]+(1 if side else -1)*U(.2,2.38)
        p=V((x,u,z-.02))
        if j%4==1:
            b.turn('brick',p,[(.195,.0),(.186,.76),(.226,.772),(.216,.84),(.13,.84),(.13,1.22),(.175,1.22),(.175,1.25)],10)
        else:
            q=p+V((U(-.14,.14),U(-.19,.19),U(1.12,2.04)))
            b.rod('tin',p,q,.024)
            axis=V((U(-.36,.36),1,.025))
            perp=V((1,-axis.x,U(-.06,.06)))
            b.rod('iron',q-axis*.47,q+axis*.47,.019,5)
            for t in range(6):
                pt=q+axis*(t/6-.408)
                b.rod('tin',pt-perp*(.46-.042*t),pt+perp*(.46-.042*t),.012,5)
    b.finish()

def vent(b,u,z,i):
    b.box('grey',(u,.048,z),(.439,.104,.369))
    b.box('soot',(u,.111,z),(.393,.03,.317))
    c=pick(TIN)
    if i%2:
        for j in range(6):
            b.box(c,(u,.156,z+(j-2.5)*.052),(.378,.088,.025))
    else:
        b.rod('rust',(u,.125,z),(u,.26,z),.141,14)
        b.rod('soot',(u,.258,z),(u,.267,z),.129,14)
        for t in (-.087,-.029,.029,.087):
            b.rod(c,(u+t,.274,z-.09),(u+t,.274,z+.09),.009)
        b.box(c,(u,.19,z+.14),(.378,.25,.039))

def meter(b,u,z):
    c=pick(('slate','iron','wood','going'))
    b.box(c,(u,.067,z),(.318,.159,.443))
    b.box('tin',(u,.153,z),(.281,.023,.379))
    b.box('tar',(u,.17,z+.089),(.201,.021,.119))
    b.box('milk',(u,.181,z+.092),(.159,.016,.072))
    for k in range(5):b.box('soot',(u+.028*(k-2),.192,z+.09),(.018,.016,U(.025,.053)))
    b.rod('iron',(u,.164,z-.056),(u,.219,z-.056),.069,12)
    b.rod('glass',(u,.205,z-.056),(u,.241,z-.056),.051,12)
    for t in (-.081,.083):
        b.rod('iron',(u+t,.071,z+.12),(u+t,.071,3.207),.017)
        for h in (z+.318,2.3,2.84):
            b.box('tin',(u+t,.047,h),(.053,.102,.043))

def notice(b,u,z,i):
    h=U(.17,.409)
    w=h*U(.55,.88)
    v=.041+.004*(i%4)
    c=pick(('milk','rose','peach','linen','lime'))
    b.box(c,(u,v,z),(w,.004,h))
    b.box('red' if i%3 else 'ink',(u,v+.003,z+h*.341),(w*.83,.003,h*.132))
    for j in range(5):
        t=U(.21,.41)*w
        b.box('slate',(u-w*.38+t,v+.003,z+(.18-.102*j)*h),(t*2,.003,h*.037))

def utilities(side):
    b=Batch('Accounts',side)
    us=((.616,3.29,5.51,6.349,9.023,13.44,15.295,19.931),
        (.918,3.143,4.945,7.942,10.262,12.94,15.146,18.188))[side]
    for i,u in enumerate(us):
        z=U(2.16,2.47)
        vent(b,u,z,i+side)
        if not i%2:smoke(b,u,z,i)
        if i<N_METERS//2:meter(b,u,U(1.509,1.746))
    for i in range(N_NOTICES//2):
        u=us[i%8]+U(-.047,.047)
        notice(b,u,U(.8,1.177) if i<8 else U(.48,.751),i)
    for i in range(3):
        line=[V((u,.187,3.23+.083*i+U(-.051,.062))) for u in PIPES[side]]
        for p,q in zip(line,line[1:]):
            b.wire('tar',p,q,.013 if i==0 else .009,U(.05,.151),6)
    b.finish()

# Domestic storage. Keep everything below the first lintel within TRIM.
def barrel(b,u,v,z,i):
    r=.172
    h=U(.513,.781)
    c=('blue','rust','jade','going','tin','slate')[i]
    dent=U(.048,.125)
    p=(u,v,z)
    b.turn(c,p,[(r-.01,-.001),(r,.024),(r,h-.03),(r+.009,h),(r-.006,h+.009),(r-.006,h-.034),(.002,h-.034)],19,dent)
    for t in (.041,h*.33,h*.706,h-.043):
        b.turn('iron' if i%2 else c,p,[(r-.002,t-.018),(r+.009,t-.013),(r+.007,t+.008),(r-.003,t+.011)],19,dent)
    if i in (0,1,3,4):
        # Curved remnants of a painted hazard lozenge.
        for j in range(16):
            pts=[]
            for k in (j,j+1):
                a=pi-.345+(k-8)*.066
                for level in (0,1,2,3):
                    hh=h*.50+(level-1.5)*.047
                    rr=(r+.002)*(1+dent*(.41*sin(2*a)+.22*sin(4*a+3*hh)-.9*max(0,cos(a+6*hh))**9))
                    pts.append((u+rr*cos(a),v+rr*sin(a),hh))
            if j not in (1,5):b.add('egg',pts,[(0,4,5,1),(2,6,7,3)])
            if j!=3:b.add('tangerine' if i==3 else 'wine',pts,[(1,5,6,2)])
    b.rod('rust',(u+.074,v+.01,z+h-.04),(u+.074,v+.01,z+h-.006),.036,9)
    return h

def basket(b,p,i):
    x,y,z=p
    c=pick(('reed','cedar','wood','oxide','going','red','jade'))
    w,d,h=U(.304,.349),.292,U(.213,.295)
    a=U(-.188,.171)
    if i%3==2:
        b.turn('reed',p,[(w*.312,0),(w*.48,h),(.405*w,h)],13)
        for j in range(7):
            t=j/7
            r=w*(.324+.168*t)
            b.turn('cedar' if j%3 else 'wood',p,[(r-.01,h*t),(r+.006,h*t+.009),(r-.003,h*t+.018)],13)
        b.turn('soot',p,[(.41*w,h-.008),(0,h-.013)],13)
        return h
    axis=V((cos(a),sin(a),0))
    towards=V((-sin(a),cos(a),0))
    p=V(p)
    for j in (-1,1):
        for k in (-1,1):b.box('wood',p+j*(w/2-.024)*axis+k*(d/2-.024)*towards+Z*h/2,(.034,.031,h),a)
        for t in range(4):
            q=p+Z*h*(t+.5)/4
            b.box(c,q+j*w*.5*axis,(.018,d,h*.18),a)
            b.box(c,q+j*d*.5*towards,(w,.018,h*.18),a)
    b.box('slate',p+Z*.018,(w-.024,d-.024,.03),a)
    return h

def shrub(b,p,i):
    c=pick(('oxide','brick','wine','blue','jade','celadon','grey'))
    r=U(.089,.142)
    h=U(.151,.226)
    b.turn(c,p,[(r*.61,0),(r*.94,h-.034),(r,h-.032),(r,h),(r*.89,h),(r*.89,h-.021)],13,.045)
    x,y,z=p
    b.rod('soot',(x,y,z+h-.024),(x,y,z+h-.015),r*.91,12)
    root=V(p)+Z*(h-.02)
    for k in range(6):
        angle=tau*(k+U(-.25,.25))/6
        d=V((sin(angle),cos(angle),0))
        perp=V((-d.y,d.x,0))
        q=root+Z*U(.067,.413)+d*U(.034,.071)
        b.rod('moss',root,q,.005,4)
        for j in range(6):
            a=U(-1.48,1.48)
            dx=d*cos(a)+perp*sin(a)
            dy=d*sin(a)-perp*cos(a)
            start=root.lerp(q,.28+j*.144)
            mid=start+dx*U(.053,.075)+Z*U(.021,.06)
            end=mid+dx*.052+Z*U(-.071,.037)
            c=pick(('leaf','olive','moss','leaf'))
            b.add(c,[start,mid-dy*.032,mid+Z*.019,mid+dy*.032,end],[(0,1,2),(0,2,3),(1,4,2),(2,4,3)])

def broom(b,u,v,z):
    a=U(-.172,.172)
    q=V((u,v,z))
    r=V((u+a,.033,z+U(1.16,1.58)))
    b.rod('reed',q.lerp(r,.18),r,.017)
    for j in range(19):
        t=U(-.111,.112)
        b.rod(pick(('reed','cedar','linen')),q+V((t,U(-.033,.035),0)),q.lerp(r,.235)+X*t*.191,.012,4)
    for t in (.148,.204):
        b.rod('wine',q.lerp(r,t),q.lerp(r,t+.019),.049,10)

def rag(b,p):
    c=pick(('linen','blue','wine','jadeite','rose'))
    pts=[V(p)+V((i*.031-.09,j*.024-.054,U(.001,.026)+.025*(1-abs(i-3)/3))) for i in range(7) for j in range(6)]
    b.add(c,pts,[(k,k+6,k+7,k+1) for k in range(36) if k%6!=5])

def sack(b,p,i):
    c=pick(('linen','reed','lime','milk','oxide','going'))
    h=U(.204,.418)
    r=U(.096,.134)
    b.turn(c,p,[(.77*r,0),(r,h*.21),(.93*r,h*.63),(.31*r,h*.88),(.21*r,h*.92),(.43*r,h),(.11*r,h)],9,.228)
    b.turn('wine',p,[(r*.24,h*.89),(r*.31,h*.922)],9)

def household(side):
    b=Batch('Housekeeping',side)
    for i,u in enumerate(((2.984,6.445,13.419),(.259,7.956,12.91))[side]):
        h=barrel(b,u,TRIM*.52,base.ROAD_Z,i+3*side)
        washstand(b,u,TRIM*.52,h,i+3*side)
    for i,u in enumerate(((3.497,5.51,9.041,15.306,18.187),(4.958,7.216,10.289,12.067,13.327))[side]):
        z=base.ROAD_Z
        for j in range((3,1,2,1,2)[i]):
            z+=basket(b,(u+U(-.018,.018),TRIM*.52+U(-.012,.012),z),i*4+j+side)
        b.box('wood',(u,TRIM*.52,z),(.335,.319,.024),.06)
        shrub(b,(u,TRIM*.55,z+.012),i)
    for i,u in enumerate(((.605,2.298,3.801,8.387,15.989),(.833,3.166,7.742,12.61,18.374))[side]):
        broom(b,u,.209,0)
        rag(b,(u,.302,.001))
    for i,u in enumerate(BALCS[side]):
        z=balcony_z(i,side)+.118
        b.box('cedar',(u,.304,z-.028),(1.596,.302,.054))
        basket(b,(u-.523,.306,z),i)
        shrub(b,(u+.511,.326,z),i)
        if i%3==0:shrub(b,(u+.233,.348,z),i)
        for k in range(2):sack(b,(u-.191+.264*k,.304,z),k)
    for i in range(2):
        u=(6.4,14.12)[i]
        b.box('wood',(u,.228,5.913),(1.48,.407,.066))
        for j in range(4):sack(b,(u-.52+.333*j,.236,5.945),j)
    b.finish()

# Turning deliveries. Wheels are built in the local UZ plane.
def rim(b,c,p,r,t,n=32,m=6,start=0,arc=tau):
    vs=[]
    for i in range(n+1):
        ang=start+arc*i/n
        axis=X*cos(ang)+Z*sin(ang)
        for j in range(m):
            a=tau*j/m
            vs.append(p+axis*(r+t*cos(a))+Y*t*sin(a))
    b.add(c,vs,[(k+j,k+j+m,k+m+(j+1)%m,k+(j+1)%m) for k in range(0,n*m,m) for j in range(m)])

def wheel(b,p,r,cycle=False):
    rim(b,'tar',p,r-.024,.025,44,8)
    rim(b,'zinc',p,r-.052,.011,40,5)
    b.rod('tin',p-.062*Y,p+.062*Y,.028,10)
    for j in range(24 if cycle else 12):
        k=tau*j/(24 if cycle else 12)
        b.rod(('mercury' if j%3==1 else 'zinc') if cycle else 'cedar',p+Y*(.039*(-1)**j),p+(r-.046)*(X*cos(k)+Z*sin(k)),.0035 if cycle else .012,4)
    if cycle:rim(b,'newsprint',p,r+.011,.018,24,6,.28,pi-.28)

def bicycle():
    b=Batch('Pigeon_roadster',2)
    p=V((MID-.35,1.542,.014))
    f=p+V((.553,0,.346))
    r=p+V((-.539,0,.346))
    wheel(b,r,.346,True)
    wheel(b,f,.346,True)
    crank=p+V((-.085,0,.285))
    seat=p+V((-.219,0,.784))
    fork=p+V((.397,0,.786))
    for a,d in ((crank,seat),(crank,fork),(seat,fork),(seat,r),(r,crank),(fork,f)):
        b.rod('ink',a,d,.019,9)
    for t in (-1,1):
        a=V((0,t*.046,0))
        b.rod('tin',r+a,seat+a*.34,.011,6)
        b.rod('iron',f+a,fork+a*.36,.013,7)
        b.rod('iron',r+a,r+a+V((-.127,0,.439)),.008,6)
    b.box('going',r+Z*.448,(.51,.197,.032))
    b.rod('zinc',seat-Z*.04,seat+Z*.157,.015)
    b.box('wood',seat+Z*.144,(.231,.162,.071),.055)
    b.rod('tin',fork,fork+V((-.084,0,.252)),.017)
    handle=fork+V((-.061,0,.256))
    for t in (-1,1):
        elbow=handle+V((.041,t*.235,.063))
        b.rod('zinc',handle,elbow,.014)
        b.rod('tar',elbow,elbow-.122*X,.023)
        b.wire('iron',elbow,fork-.104*Z,.005,.083,9)
    b.rod('zinc',fork+X*.049,fork+X*.176,.061,14)
    b.rod('pearl',fork+X*.175,fork+X*.186,.054,14)
    rim(b,'tin',crank+.061*Y,.094,.011,24,6)
    for t in (-1,1):
        b.rod('iron',crank+.059*t*Y,crank+.059*t*Y+.142*t*Z,.014)
        b.box('tar',crank+.135*t*Y+.145*t*Z,(.076,.129,.029))
        b.rod('iron',crank+.061*Y+t*Z*.096,r+.061*Y+t*Z*.037,.007)
    b.rod('iron',crank,crank+Y*.227-.286*Z,.013)
    # A carrier basket and a cloth tied across it.
    basket(b,r+Z*.463,2)
    rag(b,r+Z*.739)
    ob=b.finish(p)
    ob.rotation_euler.z=-.179

def handcart(b,u,v,i):
    p=V((u,v,.015))
    c='going' if i else 'cedar'
    for sign in (-1,1):
        wheel(b,p+Y*sign*.31+Z*.302,.3)
        b.rod('rust',p+Y*sign*.31+Z*.304,p+Y*sign*.19+Z*.427,.026)
        for f in (-1,1):
            b.box('wood',p+X*f*.488+Y*sign*.225+Z*.656,(.059,.058,.498))
            b.box('iron',p+X*f*.361+Y*sign*.189+Z*.213,(.045,.049,.426))
        b.rod(c,p+Y*sign*.21+Z*.398,p+Y*sign*.21+Z*.646+X*(1.27 if i else -1.27),.032)
        for j in range(4):
            b.box(c,p+Y*sign*.243+Z*(.47+.115*j),(1.071,.025,.089))
            b.box('cedar',p+X*sign*.495+Z*(.47+.115*j),(.027,.46,.089))
    b.box('wood',p+Z*.396,(1.09,.51,.055))
    for k in range(3):
        x=p+X*(k-1)*.29+Z*.421
        h=basket(b,x,k)
        sack(b,x+Z*h,k)

def deliveries():
    bicycle()
    b=Batch('Barrows',2)
    handcart(b,L+.046,1.931,0)
    handcart(b,R-.178,1.443,1)
    b.finish()

def smoke(b,u,z,i):
    # residual soot around a flue, patch of cement roughcast and mineral leaching
    for j in range(24):
        x=u+U(-.171,.177)
        h=U(.161,.708)
        w=U(.011,.072)
        v=U(.022,.032)
        b.add(pick(('tar','slate','soot','moss')),[(x-w,v,z-.06),(x+w,v,z-.09),(x+w*.51,v,z+h*.59),(x,v,z+h),(x-w*.7,v,z+h*.42)],[(0,1,2,3,4)])

def patches(side):
    b=Batch('Tarp_repairs',side)
    for i,u in enumerate(((4.797 if side==0 else 4.438),14.554)):
        h=base.FLOORS[1]+.9
        d=.794 if side else .842
        c=pick(('going','blue','jade','rose'))
        ps=[]
        for k in range(19):
            x=u-.631+k*.068
            for j in range(9):
                ps.append((x,d+.03*sin(k*1.226+j*.26),h-j*.094+.056*sin(k*.476)))
        for k in range(18):
            for j in range(8):
                q=9*k+j
                b.add('linen' if 3<=k<9 and 2<=j<6 else c,[ps[q],ps[q+1],ps[q+10],ps[q+9]],[(0,1,2,3)])
        b.rod('iron',(u-.646,d,h),(u+.642,d,h),.019)
        for off in (-.595,.595):
            b.rod('rust',(u+off,d,h),(u+off,.045,h),.018)
    b.finish()

# The few inches at camera right in S2. Cast iron rising main on a sleeper
# bolted to the limewash. A new enamel plate over an older household number.
COLORS.update({'rainpipe':(.115,.225,.194),'ironbite':(.227,.068,.021),
               'seal':(.037,.034,.027),'patina':(.324,.387,.331),
               'brass':(.4,.234,.083),'enameled':(.019,.063,.161),
               'drip':(.073,.105,.127),'soup':(.264,.112,.048)})
def patina(m,key):
    nt=m.node_tree
    bs=craft.principled(m)
    geo=nt.nodes.new('ShaderNodeTexCoord')
    coords=geo.outputs['Object']
    def noise(scale,detail,stretch=None):
        n=nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Roughness'].default_value=.641
        n.inputs['Detail'].default_value=detail
        src=coords
        if stretch:
            mp=nt.nodes.new('ShaderNodeVectorMath')
            mp.operation='MULTIPLY'
            mp.inputs[1].default_value=stretch
            nt.links.new(coords,mp.inputs[0])
            src=mp.outputs[0]
        nt.links.new(src,n.inputs['Vector'])
        return n.outputs['Fac']
    def ramp(inp,levels):
        n=nt.nodes.new('ShaderNodeValToRGB')
        nt.links.new(inp,n.inputs[0])
        r=n.color_ramp
        for i,(pos,c) in enumerate(levels):
            e=r.elements[i] if i<2 else r.elements.new(pos)
            e.position=pos
            e.color=(*c,1)
        return n.outputs[0]
    def mix(a,b,f):
        n=nt.nodes.new('ShaderNodeMixRGB')
        for s,v in zip(n.inputs,(f,a,b)):
            if isinstance(v,(tuple,float,int)):s.default_value=v
            else:nt.links.new(v,s)
        return n.outputs[0]
    coarse=noise(5.8,7,(1.49,1.49,.622))
    fine=noise(96,3.4)
    small=noise(28,4.3,(2.6,2.6,.293))
    msk=mix(mix(coarse,small,.32),fine,.15)
    if key in ('rainpipe','ironbite','seal','patina','brass','enameled'):
        basecolor=COLORS[key]
        base2=tuple(min(.77,a*1.57+.013) for a in basecolor)
        f=.338 if key=='enameled' else .41 if key=='rainpipe' else .444
        hue=ramp(msk,[(.21,(.056,.023,.016)),(f-.034,(.31,.103,.04)),(f,(.144,.049,.021)),
                      (f+.009,(.046,.047,.042)),(f+.017,basecolor),(.69,base2)])
        nt.links.new(mix(hue,(.024,.028,.027,1),ramp(small,[(.516,(0,0,0)),(.663,(.67,.67,.67))])),bs.inputs['Base Color'])
        rough=ramp(msk,[(f-.041,(.632,)*3),(f+.032,(.252,)*3),(.625,(.213,)*3)])
        nt.links.new(mix(rough,fine,.189),bs.inputs['Roughness'])
        bs.inputs['Metallic'].default_value=.44 if key!='enameled' else .23
        bs.inputs['Coat Weight'].default_value=.349 if key in ('rainpipe','enameled') else .196
        bs.inputs['Coat Roughness'].default_value=.191
        height=mix(ramp(msk,[(f,(0,0,0)),(f+.014,(1,1,1))]),fine,.469)
        strength,dist=.43,.0027
    else:
        # Paint loss and little ridged veins over the plaster, timber and zinc.
        orig=bs.inputs['Base Color'].links[0].from_socket
        woody=key in ('cedar','wood','going','wine','soup')
        rough=key in WALL or key in ('grey','brick')
        level=.374 if woody else .405
        lower=(.256,.13,.066,1) if woody else (.08,.09,.082,1) if rough else (.194,.061,.024,1)
        edge=ramp(msk,[(level-.069,(.914,)*3),(level,(.61,)*3),(level+.011,(.025,)*3)])
        hue=mix(orig,lower,edge)
        nt.links.new(hue,bs.inputs['Base Color'])
        height=mix(mix(edge,small,.68 if woody else .287),fine,.284)
        strength,dist=(.37,.012) if rough else (.26,.006)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=dist
    bump.inputs['Strength'].default_value=strength
    nt.links.new(height,bump.inputs['Height'])
    nt.links.new(bump.outputs[0],bs.inputs['Normal'])

def glaze_bead(m):
    sh=craft.principled(m)
    sh.inputs['IOR'].default_value=1.334
    sh.inputs['Roughness'].default_value=.055
    sh.inputs['Transmission Weight'].default_value=.53
    sh.inputs['Coat Weight'].default_value=.52

def bevel(ob,r):
    # Single hard chamfer. Kept to a few dedicated batches.
    mod=ob.modifiers.new('edge chips','BEVEL')
    mod.width=r
    mod.segments=1
    mod.angle_limit=.61
    mod.use_clamp_overlap=False
    mod.harden_normals=True

def number_plate(b,u,v,z,w,h,num):
    p=V((u,v,z))
    axis=Y if b.side==0 else -Y
    weather_face(b,u,v,z,w,h,num)
    b.box('enameled',p,(.012,w,h))
    for f in (-1,1):
        b.box('milk',p-X*.0064+axis*f*(w*.5-.011),(.0015,.0035,h-.024))
        b.box('milk',p-X*.0064+Z*f*(h*.5-.011),(.0015,w-.022,.0035))
        for k in (-1,1):
            q=p+axis*(w*.5-.021)*f+Z*(h*.5-.021)*k
            b.rod('ironbite',q-X*.01,q-X*.005,.0069,9)
            b.rod('brass',q-X*.014,q-X*.01,.0058,6)
            b.box('seal',q-X*.0141,(.001,.008,.0016))
    for k,t in enumerate(num):
        letter(b,'milk',p-.007*X+axis*(k-(len(num)-1)/2)*.071-Z*.026,axis,t,.068,.085,.129)
    for k,t in enumerate('\u5357\u5df7'):  # South Alley
        letter(b,'milk',p-.0071*X+axis*(k-.5)*.053+Z*.046,axis,t,.044,.044,.085)

def pipe_beads(b,u,v,r,z0,z1,count):
    for i in range(count):
        theta=U(1.862,3.866)
        rad=U(.0019,.0056)
        p=V((u+r*cos(theta),v+r*sin(theta),U(z0,z1)))
        b.turn('drip',p,[(.0002,-rad),(rad,-.3*rad),(.821*rad,.51*rad),(.0001,U(1.13,2.4)*rad)],6)

def cast_pipe(side):
    b=Batch('Cast_couplings',side)
    u=PIPES[side][0]
    v=.135
    r=.0645
    ztop=side_height(side,u)-.505
    # Long hollow pipe with a tilted shoe at the bottom.
    b.turn('ironbite' if side else 'rainpipe',(u,v,0),[(r,.178),(r,ztop-.039),(r+.019,ztop-.014),(r+.023,ztop+.044),
                               (.14,ztop+.19),(.138,ztop+.283),(.145,ztop+.285),(.146,ztop+.313),
                               (.13,ztop+.315),(.124,ztop+.209),(.061,ztop+.114)],30)
    for ang in (2.28,4.56):
        dx=r*cos(ang);dy=r*sin(ang)
        b.rod('patina',(u+dx,v+dy,.209),(u+dx,v+dy,ztop),.0031,7)
    for i,z in enumerate((.423,1.284,2.291,3.13,4.99,6.53,8.88)):
        if z>ztop-.17:continue
        b.turn('ironbite' if i%3==1 else 'seal',(u,v,z),
            [(.064,-.068),(.074,-.063),(.078,-.057),(.079,-.043),(.076,-.04),
             (.078,.043),(.081,.047),(.082,.06),(.077,.066),(.069,.067),(.065,.065)],20)
        b.turn('patina' if i%2 else 'rainpipe',(u,v,z),
            [(.077,-.021),(.082,-.019),(.082,.021),(.078,.025)],22)
        for f in (-1,1):
            x=u+f*.093
            b.box('ironbite',(x,v,z),(.055,.029,.043))
            b.rod('seal',(x,.012,z),(x,v+.031,z),.013,8)
            b.rod('zinc',(x,v+.018,z),(x,v+.045,z),.018,6)
            b.rod('ironbite',(x,.02,z),(x,.064,z),.024,10)
        for f in (-1,1):
            q=V((u-.079,v+f*.027,z))
            b.rod('brass',q+.02*X,q-.002*X,.0091,8)
        if i==1:
            for t in range(8):
                q=V((u,v,z+.083+t*.004))
                b.turn('seal' if t<6 else 'reed',q,[(r-.002,0),(r+.003,.002),(r,.006)],19)
    b.rod('rainpipe',(u,v,.209),(u,v+.12,.075),r,19)
    b.rod('ironbite',(u,v+.115,.081),(u,v+.139,.053),.07,19)
    b.rod('tar',(u,v+.139,.053),(u,v+.141,.051),.058,19)
    for j in range(17):
        p=V((u+U(-.09,.09),v+U(-.082,.081),ztop+.255))
        b.rod(pick(('wood','moss','reed')),p,p+V((U(-.116,.116),U(-.055,.076),U(.064,.175))),.011,4)
    b.rod('slate',(u,.041,.046),(u,.041,ztop),.042,9)
    for k in range(9):
        w=U(.007,.031)
        length=U(.33,1.97)
        x=u+U(-.19,.152)
        z=U(1.7,ztop)
        b.add(pick(('lime','milk','moss')),[(x-w,.022,z),(x+w,.022,z),(x+w*.51,.022,z-.611*length),(x,.022,z-length)],[(0,1,2,3)])
    b.finish()
    b=Batch('Runoff',side)
    pipe_beads(b,u,v,r+.001,.19,3.19,117)
    b.finish()
    b=Batch('Rescue_bracket',side)
    # Front plate sits ahead of the downpipe rather than on the shopfront.
    plate_z=(1.852,2.059)[side]
    plate_v=.156 if side==0 else .196
    plate_u=u-.232 if side==0 else u-.137
    for f in (-1,1):
        b.box('ironbite',(plate_u+.024,.139,plate_z+f*.053),(.029,.266,.019))
        b.box('patina',(plate_u+.039,.031,plate_z+f*.053),(.115,.034,.042))
    bevel(b.finish(),.002)
    b=Batch('Enamel_numbers',side)
    number_plate(b,plate_u,plate_v,plate_z,.21,.175,('12','9')[side])
    ob=b.finish((plate_u,plate_v,plate_z))
    ob.rotation_euler.y=.073 if side else -.067
    wire=Batch('Wiring',side)
    for k in range(4):
        x=.063+.016*k
        v=.071+U(-.011,.011)
        last=V((x,v,.014))
        for i in range(1,49):
            z=i*.123
            p=V((x+.007*sin(z*6+k)+.017*sin(z*4.1),v+.014*sin(z*5+.2*k),z))
            wire.rod(('iron','rust','seal','tar')[k],last,p,(.006,.007,.009,.005)[k],7)
            last=p
        wire.rod('seal',last,(x,.016,6.033),.007)
    for j,z in enumerate((.355,.824,1.494,2.484,3.021,3.685,4.731,5.713)):
        wire.box('oxide' if j!=1 else 'tin',(.079,.037,z),(.136,.099,.027))
        wire.rod('brass',(.03,.085,z),(.03,.102,z),.011,6)
    wire.finish()

def spall(b,x0,x1,v,z,h,c):
    # relief with corners chipped across all three faces
    cut=U(.004,.028)
    if x0<.008 and (int(z*13)%5 in (1,2) or z<.48):cut=min(h*.424,cut+.012)
    def cap(d):
        return [(d,.0002,z),(d,v-cut*.41,z),(d,v,z+cut),
                (d,v+U(-.003,.004),z+h*.52),(d,v-.003,z+h-cut),
                (d,v-cut,z+h),(d,.0002,z+h)]
    points=cap(x0)+cap(x1)
    if x0<.008:
        if int(z*13)%6==2:c='grey'
        if z<.51:c='slate' if int(z*13)%4 else 'moss'
        rr=random.Random(int(222*z))
        points=[(x+rr.uniform(.001,.014) if k in (1,2,3,4) else x,y,zz+rr.uniform(-.006,.006) if k in (2,3,4,5) else zz) for k,(x,y,zz) in enumerate(points)]
    b.add(c,points,[(6,5,4,3,2,1,0),(7,8,9,10,11,12,13)]+[
        (i,(i+1)%7,7+(i+1)%7,7+i) for i in range(7)])

def quoins(side):
    b=Batch('Salt_burn',side)
    # A patched column of rendered brick at the first return.
    z=0
    while z<3.48:
        h=U(.066,.09)
        spall(b,.009,U(.152,.206),U(.034,.041),z,h+.003,'grey')
        if z<.61 or 1.85<z<2.206 or 2.646<z<2.989:
            spall(b,U(.003,.007),U(.123,.169),U(.039,.049),z+.004,h-.007,pick(('brick','oxide','pink','rust')))
        else:
            spall(b,U(.001,.004),.158,U(.041,.048),z-.001,h+.002,'lime' if not side else 'jadeite')
        z+=h
    b.finish()
    # Edges of old advertising paper, worn down into scraps by the weather.
    b=Batch('Flakes',side)
    for i in range(31):
        v=U(.011,.035)
        z=pick((.564,1.473,2.701))+U(-.145,.14)
        h=U(.004,.056)
        w=U(.003,.014)
        u=U(.0002,.001)
        b.add(pick(('lime','linen','milk','pink','brick')),[(u,v-w*.5,z),(u,v+w*.5,z),(u,v+w*.41,z+h*.66),(u,v+w*.21,z+h),(u,v-w*.7,z+h*.53)],[(0,1,2,3,4)])
    b.finish()

def garter(side):
    u=PIPES[side][0]
    v=.135
    # A strip of torn red rag doubles as a tie on the service cable.
    c='wine' if side else 'red'
    b=Batch('Old_tape',side)
    for t in range(3):
        for j in range(26):
            pts=[]
            for k in (j,j+1):
                a=tau*k/26
                r=.0655+.0019*t
                z=1.368+t*.014-.031*cos(a-.76*t)
                pts.extend([(u+r*cos(a),v+r*sin(a),z+dz) for dz in (-.011,.011)])
            b.add(c if t!=1 else 'rose',pts,[(0,2,3,1)])
    root=V((u-.039,v+.062,1.398))
    b.rod('wine',root-.024*Y,root+.017*Y,.02,9)
    b.finish()
    for j in range(2):
        b=Batch('Rag_ends',side)
        pts=[]
        h=U(.114,.188)*1.18
        for k in range(17):
            t=k/16
            center=root+Y*(.036*sin(2.62*t)+.02*t+.05*j*t)-Z*h*t+X*.029*sin(7*t+j)
            axis=Y*cos(4*t+j)+X*sin(4*t+j)
            pts.extend([center+axis*.011,center-axis*.011+Z*.016*t**12])
        b.add(c if j==0 else 'rose',pts,[(k,k+1,k+3,k+2) for k in range(0,32,2)])
        ob=b.finish(root)
        for f in range(0,125,4):
            v1=math.exp(-((f-34)/11)**2)+math.exp(-((f-93)/10)**2)
            ob.rotation_euler.y=-.232*v1+.053*sin(f*.31+j)+.052*sin(f*.57+j)
            ob.rotation_euler.x=-.281*v1+.062*sin(f*.26+j)
            ob.keyframe_insert('rotation_euler',frame=f)

def flex(b,c,ctrl,r,m=12,n=6):
    p,a,d,q=map(V,ctrl)
    last=p
    for i in range(1,m+1):
        t=i/m
        pt=p*(1-t)**3+3*a*t*(1-t)**2+3*d*t*t*(1-t)+q*t**3
        b.rod(c,last,pt,r,n)
        last=pt

def looped_wire(side):
    b=Batch('Coil',side)
    u=PIPES[side][0]
    p=V((u-.11,.147,2.293))
    for j in range(2):
        ph=j*.191
        last=None
        for i in range(55):
            t=tau*i/27
            q=p+V((.013*sin(2.5*t+ph)+.01*j,.077*sin(t)+.013*sin(2*t+ph)+.007*j,.142*(cos(t)-.95)+.008*cos(4.5*t+j)))
            if last!=None:b.rod('seal' if j else 'rust',last,q,.0042,6)
            last=q
    flex(b,'seal',[p,p+Y*.21,(.64,.211,2.131),(.657,.232,1.724)],.007)
    flex(b,'tar',[p,p+Y*.24,(.815,.192,3.096),(.682,.112,3.19)],.006)
    b.finish()

def runoff(side):
    # Beads travelling under gravity down the camera-facing seams. Keeping
    # the path definite makes the image independent of evaluation order.
    u=PIPES[side][0]
    spans=((1.196,.546),(1.717,1.459),(2.216,1.981),(2.946,2.383))
    for i,(top,bot) in enumerate(spans):
        for k in range(2):
            a=U(2.162,3.458)
            x=u+.0652*cos(a)
            v=.135+.0652*sin(a)
            b=Batch('Trickle',side)
            b.turn('drip',(0,0,0),[(.0003,-.0042),(.0049,0),(.0054,.005),(.0029,.014),(.001,.036),(.0004,.047)],8)
            ob=b.finish((0,0,0))
            dur=U(43,79)
            start=U(-dur,0)
            for t,fac in [(0,0),(.13,.998),(.47,.863),(.61,1.035),(.89,.874),(1,0)]:
                ob.location=b.world((x,v,top-(top-bot)*t**1.57))
                ob.scale=(fac,fac,fac*(1+.49*t))
                for p in ('location','scale'):
                    ob.keyframe_insert(p,frame=start+dur*t)
            for fc in ob.animation_data.action.fcurves:fc.modifiers.new('CYCLES')

def parapet(b,x0,x1,h,v):
    dx=x1-x0
    cx=.5*(x0+x1)
    for z,w,d,c in ((h-.705,.124,.146,'grey'),(h-.643,.061,.124,'slate'),(h-.174,.143,.154,'pink'),(h-.073,.043,.194,'grey')):
        b.box(c,(cx,v+d*.42,z),(dx,d,w))
    for i in range(13):
        x=x0+dx*(i+.5)/13
        if i in (3,8):continue
        for k in (-1,1):
            b.rod('lime',(x+.095*k,v+.051,h-.593),(x-.095*k,v+.051,h-.249),.037,4)
    for x in (x0+.114,x1-.114):
        b.box('pink',(x,v+.061,h-.358),(.225,.184,.753))
        b.box('slate',(x,v+.067,h+.006),(.258,.21,.073))

def breakers():
    # Exposed gable at the change in roof height; the rear wings step
    # above the line of the first two-storey annexe.
    b=Batch('Blind_returns',2)
    for side in range(2):
        x=base.LANE_X[side]
        f=2*side-1
        y=base.LANE_ROW[1][0]
        z=base.LANE_ROW[1][2]+base.LANE_EAST_RISE*side
        v=TURN-y
        x0=x+f*.12
        last=base.LANE_ROW[0][2]+side*base.LANE_EAST_RISE
        for k in range(3):
            h=z-.111*k-.069
            b.box('grey' if k==1 else 'lime',(x+f*1.583,v+.061,h),(3.144,.208-.051*k,.113))
        # pair of ventilating screens with small masonry rosettes
        for i in range(2):
            a=x+f*(.832+i*1.141)
            t=z-1.33
            b.box('grey',(a,v+.024,t),(.901,.066,.835))
            b.box('soot',(a,v+.06,t),(.808,.081,.747))
            for k in range(4):
                for j in range(4):
                    cx=a+(k-1.5)*.201
                    cz=t+(j-1.5)*.179
                    if i==0 and k==2 and j==2:continue
                    for dx,dz in ((0,.081),(.092,0)):
                        b.box('jadeite',(cx+dx,v+.107,cz+dz),(.182 if dz else .036,.061,.031 if dz else .174))
                    for f1 in (-1,1):
                        b.rod('celadon',(cx-.081,v+.112,cz+f1*.069),(cx+.081,v+.112,cz-f1*.069),.017,4)
            b.box('slate',(a,v+.144,t-.462),(1,.316,.082))
            b.box('oxide',(a,v+.106,t+.453),(.957,.227,.058))
        b.box('grey',(x+f*.121,v+.041,(z+last)*.5),(.202,.139,z-last))
        p=V((x0+f*.093,v+.124,last+.062))
        q=p+Z*(z-last-.063)
        b.rod('oxide',p,q,.053,12)
        b.rod('ironbite',q,q-Y*.401,.060,12)
        for i in range(4):
            pt=p+Z*(.239+.702*i)
            b.rod('ironbite',pt,pt+Z*.051,.071,11)
        # Flashings and exposed, damaged tiles in front of the change.
        for j in range(31):
            x1=x+f*(j+.5)*.108
            if j in (1,9,14):continue
            b.rod(pick(('oxide','rust','slate','grey')),(x1,v+.03, last+.19),(x1,v+1.052,last+.078),.056,8)
        b.box('wood',(x+1.65*f,v+1.008,last+.066),(3.314,.082,.074))
    parapet(b,L+.39,R-.033,base.STOP_BOX[1][2],0)
    b.finish()

def antenna(p,scale,angle):
    b=Batch('Herringbone')
    axis=V((cos(angle),sin(angle),-.069))
    perp=V((-sin(angle),cos(angle),.08))
    tip=p+V((.103,.068,scale))
    b.rod('rust',p,tip,.023,8)
    b.rod('zinc',p+Z*scale*.73,tip,.024,8)
    for j in range(3):
        b.rod('seal',p+Z*(.096+.51*j),p+Z*(.166+.51*j),.041)
    b.rod('tin',tip-axis*.776,tip+axis*.936,.024,6)
    for j in range(9):
        c=tip+axis*(.194*j-.713)
        r=.608-.048*j
        b.rod('zinc' if j!=3 else 'iron',c+perp*r,c-perp*r,.013,6)
        b.box('iron',(c.x,c.y,c.z),(.087,.077,.069),angle)
    b.wire('tar',tip+.261*axis,tip-axis*.073-Z*.473,.011,.274)
    b.wire('tar',tip-axis*.073-Z*.473,p+V((.34,.03,.042)),.011,.395)
    b.finish()

def rooflife():
    # The eastern silhouette as seen above the lane.
    ledge=base.LANE_ROW[0][2]+base.LANE_EAST_RISE
    y=base.LANE_EAST_START+.22
    b=Batch('Tank_tower')
    x=R+.639
    p=V((x,y+.383,ledge))
    for i in (-1,1):
        for k in (-1,1):
            q=p+V((i*.381,k*.394,0))
            b.rod('ironbite',q,q+Z*1.122,.033,5)
            b.rod('iron',q+Z*.106,q+V((-.762*i,0,1.012)),.016,5)
            b.rod('iron',q+Z*.104,q+V((0,-.788*k,1.017)),.016,5)
    b.box('wood',p+Z*1.121,(1.062,1.076,.127))
    b.turn('patina',p,[(.447,1.179),(.468,1.221),(.474,2.121),(.453,2.168),(.502,2.178),(.499,2.218),(.111,2.327),(.016,2.343)],25)
    for t in range(6):
        z=1.23+t*.171
        b.turn('ironbite' if t in (0,5) else 'zinc',p,[(.464,z),(.491,z+.009),(.489,z+.027),(.465,z+.035)],24)
    b.rod('rust',p-.51*X+Z*.113,p-.51*X+Z*2.434,.021)
    b.rod('ironbite',p-.51*X+Z*2.421,p-.16*X+Z*2.421,.029)
    b.rod('ironbite',p-.169*X+Z*2.421,p-.169*X+Z*2.26,.027)
    b.finish()
    antenna(V((R+.244,base.LANE_ROW[1][0]+1.173,base.LANE_ROW[1][2]+base.LANE_EAST_RISE)),2.037,2.825)
    antenna(V((L-.347,base.LANE_ROW[1][0]+.721,base.LANE_ROW[1][2])),2.66,-.453)
    b=Batch('Feeder')
    for a,q,sag in (
            ((L,3.42,9.44),(R,5.53,6.831),.21),
            ((L,8.27,8.904),(R+.104,13.141,9.892),.292),
            ((L,8.312,8.992),(R+.133,13.161,9.961),.338)):
        b.wire('iron',a,q,.0078,sag,18)
        for p in (a,q):
            b.rod('ironbite',p,V(p)+Z*.085,.026)
            b.rod('milk',V(p)+Z*.03,V(p)+Z*.056,.038,9)
    b.finish()


def old_glass(m,key,color):
    # Amber, nicotine stain across old paper and the cooler edges of glass.
    nt=m.node_tree
    bs=craft.principled(m)
    nodes,links=nt.nodes,nt.links
    coords=nodes.new('ShaderNodeTexCoord').outputs['Object']
    def noise(scale,detail):
        node=nodes.new('ShaderNodeTexNoise')
        node.inputs['Scale'].default_value=scale
        node.inputs['Detail'].default_value=detail
        node.inputs['Roughness'].default_value=.577
        links.new(coords,node.inputs['Vector'])
        return node.outputs['Fac']
    def math_node(op,a,b):
        n=nodes.new('ShaderNodeMath');n.operation=op
        for i,value in enumerate((a,b)):
            if isinstance(value,float):n.inputs[i].default_value=value
            else:links.new(value,n.inputs[i])
        return n.outputs[0]
    def mul(a,b):return math_node('MULTIPLY',a,b)
    def add(a,b):return math_node('ADD',a,b)
    fine=noise(31,3)
    coarse=noise(1.151,4)
    q=add(mul(coarse,.782),mul(fine,.217))
    if key in ('porcelain','ricebox'):
        s=nodes.new('ShaderNodeSeparateXYZ')
        links.new(coords,s.inputs[0])
        d=math_node('POWER',mul(s.outputs['X'],3.3),2.)
        h=math_node('POWER',mul(add(s.outputs['Z'],.398),3.04),2.)
        q=add(q,add(.064,mul(add(d,h),-.219)))
    if key in ('shop','curry','opal','pearl','nectar'):
        s=nodes.new('ShaderNodeSeparateXYZ')
        links.new(coords,s.inputs[0])
        if key=='shop':
            falloff=math_node('MINIMUM',1.,mul(s.outputs['Z'],.428))
            q=mul(q,add(.56,mul(falloff,.474)))
        else:
            freq=7.811 if key=='opal' else 9.69
            rip=add(mul(s.outputs['Y'],freq),mul(s.outputs['X'],freq))
            shade=math_node('SINE',add(rip,mul(coarse,3.1)),0.)
            q=add(q,mul(shade,.076))
    ramp=nodes.new('ShaderNodeValToRGB')
    links.new(q,ramp.inputs[0])
    curve=ramp.color_ramp
    for i,(loc,fac,hue) in enumerate(((.173,.076,(1,.54,.36)),(.423,.496,(1,.858,.77)),(.677,.966,(1,1,1)))):
        e=curve.elements[i] if i<2 else curve.elements.new(loc)
        e.position=loc
        if key=='cream_sign':fac=.55+fac*.404
        e.color=(*(v*fac*u for u,v in zip(color,hue)),1)
    links.new(ramp.outputs[0],bs.inputs['Emission Color'])
    bs.inputs['Roughness'].default_value=.286 if key not in ('paper','cream_sign') else .479
    bump=nodes.new('ShaderNodeBump')
    links.new(fine,bump.inputs['Height'])
    bump.inputs['Strength'].default_value=.212
    bump.inputs['Distance'].default_value=.0036
    links.new(bump.outputs[0],bs.inputs['Normal'])

def garlands(b,x,v,h,seed):
    c='red' if seed%2 else 'linen'
    root=V((x,v,h))
    b.rod('reed',root,root-Z*.677,.007)
    for i in range(20):
        s=tau*i/2.65
        q=root+V((.048*cos(s),.045*sin(s),-.207-.022*i))
        b.rod('cedar',q,q-X*.046*cos(s)+Z*.041,.004,4)
        b.turn(c,q,[(.004,-.072),(.031,-.036),(.035,-.007),(.01,.028)],7,.295)

def shopfront():
    b=Batch('Sundries_jamb',2)
    # Saw-horse trusses supporting the shelves, a handful of retail packets.
    for i in (0,1):
        x=MID+.117+i*1.064
        b.box('cedar',(x,.226,1.535),(.046,.159,1.386))
        for t in range(4):
            p=V((x,.151,1.083+.309*t))
            b.rod('jade',p-.136*Z,p+Y*.197,.012,5)
    for j in range(2):
        garlands(b,MID+(.736 if j==0 else .824),.565,2.587,j)
    for j in range(4):
        p=V((MID+.122+j*.111,.483,2.492))
        b.rod('rust',p,p-Z*.341,.005)
        for k in range(2):
            b.box(('red','yellow','blue','linen')[j],p-Z*(.193+k*.111),(.088,.024,.116),U(-.31,.31))
    for j in range(5):
        p=V((MID+.035+j*.235,.918,.345))
        b.box('wood',p,(.195,.021,.286))
        b.box('brick' if j in (0,3) else 'jade',p+Y*.023,(.153,.031,.197))
    # Threshold mats and stool below till.
    for k in range(14):
        b.box(pick(('reed','cedar','linen')),(MID-.338,.791+.025*k,.038),(.686,.022,.038),-.027)
    c=V((MID+.865,1.187,.015))
    for a in (-1,1):
        for e in (-1,1):
            b.rod('jade',c+X*a*.165+Y*e*.123,c+X*a*.121+Y*e*.097+Z*.407,.026,5)
        b.box('going',c+Y*a*.121+Z*.158,(.304,.033,.037))
    b.box('jade',c+.436*Z,(.371,.299,.066),.05)
    basket(b,c+.464*Z,2)
    for j in range(4):
        x=MID-.975+j*.633
        for g in (-1,1):
            b.box('ironbite',(x+g*.292,.712,2.781),(.019,.041,.478))
            b.box('tin',(x,.709,2.78+g*.244),(.61,.041,.019))
        for k in range(11):
            dx=U(-.272,.27)
            b.box('wine',(x+dx,.713,2.78+pick((-1,1))*U(.209,.237)),(U(.011,.064),.008,.022),U(-.111,.144))
    # Handbills, turned-up corners, a red thermos and worn bamboo shade.
    for k in range(4):
        b.box(pick(('rose','linen','milk')),(MID-.766,.626,1.014+.23*k),(.094,.02,.192))
    b.turn('red',(MID+.041,.574,1.092),[(.092,0),(.099,.023),(.092,.257),(.071,.305),(.061,.353),(.008,.355)],13)
    for z in (1.146,1.364,1.419):
        b.rod('zinc',(MID+.041,.574,z),(MID+.041,.574,z+.017),.095 if z<1.39 else .077,12)
    b.finish()
    mosquito()

def mosquito():
    # A pulled-aside bamboo strip curtain over the step.
    b=Batch('Lifted_curtain',2)
    b.rod('cedar',(MID-.781,.566,2.456),(MID+.076,.566,2.456),.025)
    b.finish()
    for i in range(20):
        b=Batch('Bamboo_strings',2)
        p=V((MID-.754+i*.041,.556,2.453))
        h=U(.235,.381)+.923*(1-i/19)**3
        last=p
        for j in range(9):
            t=(j+1)/9
            q=p+V((-.102*sin(i*.163)*t+.037*sin(6*t+i*.16)*t,.026*sin(8*t+3*i)*t,-h*t))
            b.rod('jade' if (j+i//3)%5 else 'reed',last,q,.013,5)
            if i%3==1 or j==8:b.rod('tin',q-.019*Z,q+.009*Z,.017,6)
            last=q
        ob=b.finish(p)
        for f in range(-4,129,6):
            t=f-1.07*i
            pulse=.277*math.exp(-((t-39)/12)**2)+.198*math.exp(-((t-96)/11)**2)
            ob.rotation_euler.y=-pulse-.069*sin(t*.212)
            ob.rotation_euler.x=.155*sin(t*.18)-pulse
            ob.keyframe_insert('rotation_euler',frame=f)

def washstand(b,u,v,z,i):
    # Shiny basin on a butt lid, and a wet rag over the near side.
    c=('milk','jadeite','tin','milk','celadon','tin')[i]
    b.turn('tin',(u,v,z),[(.117,-.012),(.158,-.009),(.169,.005),(.165,.012),(.001,.012)],19,.048)
    p=V((u,v,z+.011))
    b.turn(c,p,[(.102,0),(.112,.013),(.163,.114),(.168,.122),(.163,.126),(.115,.035),(.092,.008),(.001,.008)],25)
    b.turn('red' if i%2 else 'blue',p,[(.158,.115),(.173,.118),(.174,.126),(.166,.13),(.157,.122)],26)
    b.turn('drip',p,[(.149,.092),(.004,.092)],22)
    if i in (3,5):
        rag=Batch('Washcloth',b.side)
        c=('plum','rain','rice','melon','bottle','rain')[i]
        pts=[]
        for k in range(15):
            t=k/14
            for j in range(11):
                s=(j/10-.5)
                a=2.684+.816*s
                r=.148+min(t*5,1)*.042+.008*cos(18*s+t*3)
                pt=p+V((r*cos(a),r*sin(a),.14-.414*max(0,t-.205)-.061*max(0,1-t*6)+.022*cos(5*s+1.6*t)*t))
                pts.append(pt)
        for k in range(14):
            for j in range(10):
                a=k*11+j
                rag.add('rice' if k in (9,11) else c,pts[a:a+2]+pts[a+11:a+13],[(0,1,3,2)])
        ob=rag.finish(p+Z*.134)
        craft.sway(ob,'rotation_euler',0,.05,frames_per_swing=32+i,seed=130+i)
    if i in (3,0):
        for j in range(2):
            start=p+V((-.024+j*.067,.032,.039))
            q=start+V((.133+j*.089,-.164,1.159-j*.185))
            b.rod('reed' if j==0 else 'going',start,q,.018,9)
            for t in (.34,.67,.84):
                r=start.lerp(q,t)
                b.rod('wood',r,r+Z*.017,.022)
            b.rod('ironbite',q-Z*.017,q+Z*.018,.022)
        b.rod('cedar',p+X*.019,p+X*.088+Y*.111+Z*.216,.021)

def handle(b,p,r):
    last=None
    for j in range(15):
        a=pi*j/14
        delta=X*.313*cos(a)+Y*.949*cos(a)+Z*sin(a)
        q=p+r*delta
        if last!=None:b.rod('wood' if 5<j<10 else 'iron',last,q,.014 if 5<j<10 else .006,6)
        last=q
    for f in (-1,1):
        q=p+Y*r*.941*f
        b.rod('tin',q-X*.057,q+X*.063,.014,7)

def floor_clutter(side):
    b=Batch('Buckets',side)
    for i,u in enumerate(((2.314,8.391,15.913,19.912),(.834,3.157,12.605,18.311))[side]):
        # bucket and rubbed enamel label
        p=V((u,.249,.001))
        r=U(.112,.134)
        h=U(.218,.329)
        b.turn(pick(('tin','blue','jadeite','oxide','patina')),p,
             [(.094,0),(.098,.013),(.092,.03),(r,h-.028),(r+.003,h-.019),(r,h),(r-.008,h),(r*.879,.044),(.001,.043)],17,.059)
        b.turn('zinc',p,[(r,h-.014),(r+.012,h-.011),(r+.012,h-.003),(r,h+.001)],17)
        b.turn('ironbite',p,[(r*.914,.036),(r*.885,.051)],18)
        b.turn('drip',p,[(r*.91,h*.722),(.001,h*.722)],16)
        handle(b,p+Z*(h-.029),r+.004)
        if i%3==1:
            b.box('linen',p+X*.017+Z*(h+.004),(.175,.157,.059),.23)
    b.finish()

def rice_hat(b,p,r):
    for j in range(13):
        t=j/12
        q=p-X*r*.635*t
        b.rod('cedar' if j%4==1 else 'reed',q,q-X*r*.061,r*(1-.957*t),19,max(r*(1-.957*t-.063),.002))
    for j in range(12):
        a=tau*j/12
        b.rod('linen',p+r*(Y*cos(a)+Z*sin(a))-X*.006,p-X*r*.649,.005,4)
    flex(b,'wine',[p+Y*.111,p+Y*.087-.411*Z,p-.052*Y-.433*Z,p-.105*Y],.008,12,4)

def doorway_clutter(side):
    b=Batch('After_closing',side)
    for j,u in enumerate(((5.818,9.349,15.58), (2.951,7.341,18.068))[side]):
        p=V((u,.204,1.959-U(0,.326)))
        b.rod('ironbite',p-Y*.204,p+Y*.167,.014)
        b.box('wood',p+X*.034,(.039,.38,.446))
        if j==(1-side):rice_hat(b,p,.19)
    # Ceramic isolators and thick black service drops.
    for j,u in enumerate(PIPES[side][1:5]):
        p=V((u,.206,2.744))
        b.rod('iron',p-Y*.178,p+Y*.189,.013)
        for k in range(3):
            q=p+Y*k*.078
            b.turn('milk',q,[(.02,0),(.036,.016),(.026,.027),(.04,.034),(.026,.061),(.006,.061)],11)
            flex(b,'tar',[q+.019*Z,q+X*.193-Z*.041,q+X*.208+Z*.42,(u+.117,.141,3.27+.08*k)],.009,9,5)
            if k==1:flex(b,'iron',[q,q-.263*X-.18*Z,p-.314*X+.417*Z,p+Y*.096],.009,11,5)
    b.finish()

def inside_glazing(b,mid,axis,out,w,h,a,c,variant):
    # Inner beads and muntins are seen through the opening. The exterior
    # grid alone would leave a bright uninterrupted rectangle.
    for j in (-1,0,1):
        b.box(c,mid+axis*w*j*.11+Z*h*.226-.017*out,(.019,.026,h*.414),a)
        b.box(c,mid+Z*h*(.224+j*.116)-.018*out,(w*.44,.03,.017),a)
    for f in (-1,1):
        b.box('wood',mid+axis*w*f*.207+Z*h*.22-.017*out,(.026,.036,h*.448),a)
        b.box('wood',mid+Z*h*(.219+f*.212)-.016*out,(w*.434,.032,.045),a)
    if variant in (0,11,14):
        for j in range(5):
            center=mid+Z*h*.407-.043*out
            b.box('reed' if j in (1,3) else 'wood',center-Z*.033*j,(.446*w,.023,.024),a)
            for f in (-1,1):
                p=center+f*.143*w*axis
                b.rod('tar',p,p-Z*.167,.006,4)
    if variant in (5,10):
        for j in (-.14,0,.14):
            q=mid+Z*h*.226+Z*j+.046*out
            b.rod('iron',q-.187*w*axis-.066*Z,q+.185*w*axis+.066*Z,.009,6)

def door_ornament(b,mid,axis,out,w,h,a,c,variant):
    # Weatherboards, brass latch, red calendar and a hand-painted paper.
    panel=mid+Z*h*.209+.03*out
    if variant in (2,4,9,13):
        for t in (-1,1):
            b.box(c,panel+axis*w*t*.196,(.035,.042,.727),a)
            b.box('wood',panel+Z*t*.344,(w*.426,.041,.048),a)
        for j in range(9):
            b.box('going' if variant==9 else c,panel+Z*(.267-j*.067),(w*.358,.049,.042),a)
    if variant in (1,7,9,15):
        p=panel+Z*.011+out*.04
        b.box('red',p,(w*.223,.012,.251),a)
        b.box('peach',p+Z*.014+out*.007,(w*.176,.008,.142),a)
        b.box('wine',p+Z*.021+out*.011,(w*.124,.01,.087),a)
    for f in (-1,1):
        q=mid+axis*f*.163*w+out*.039-Z*.818
        b.rod('brass',q,q+out*.023,.012)

def folding_grille(side,u,h):
    b=Batch('Folding_grille',side)
    n=6
    step=.056
    for i in range(n):
        x=u+(i-2.5)*step
        v=.338+.019*(-1)**i
        b.box('patina',(x,v,h*.512+.117),(.031,.051,h),.132*(-1)**i)
        for t in (.207,h+.073):b.box('ironbite',(x,v,t),(.046,.061,.073))
        if i>=n-1:continue
        for j in range(5):
            z=.326+.368*j
            for t in (-1,1):
                b.rod('iron',(x,v+.033,z-.172*t),(x+step,v+.033,z+.172*t),.012,4)
            b.rod('zinc',(x+step*.5,v+.029,z),(x+step*.5,v+.052,z),.015,8)
    for z in (.163,h+.103):
        b.box('ironbite',(u,.33,z),(.401,.093,.047))
    b.box('iron',(u,.354,1.057),(.288,.069,.093))
    b.rod('patina',(u-.123,.363,1.062),(u-.123,.402,1.062),.033,9)
    ob=b.finish()
    bevel(ob,.0012)

def entrance():
    folding_grille(1,2.147,2.018)
    folding_grille(0,7.931,1.875)
    # Old letter box and a row of spent bamboo fan handles leaning into it.
    b=Batch('Letters',1)
    p=V((.851,.269,1.289))
    b.box('going',p,(.21,.258,.369))
    b.box('jade',p-X*.104,(.028,.219,.321))
    b.box('tar',p-X*.121+.084*Z,(.015,.146,.031))
    b.box('tin',p-X*.124-.029*Z,(.013,.151,.067))
    b.box('linen',p-X*.132-.03*Z,(.007,.127,.049))
    b.box('jadeite',p-X*.009+Z*.192,(.26,.278,.027))
    b.box('oxide',p+Y*.049-.212*Z,(.11,.156,.076))
    for f in (-1,1):
        b.box('patina',p+f*Z*.133-Y*.121,(.093,.292,.036))
        b.rod('brass',p-X*.115+Y*.079+f*Z*.134,p-X*.127+Y*.079+f*Z*.134,.008)
    bevel(b.finish(),.002)
    b=Batch('Notes',1)
    for k in range(2):
        letter(b,'ink',p-X*.137-Y*(k-.5)*.049-.029*Z,-Y,'09'[k],.028,.038,.113)
    for j in range(2):
        x=p+Z*.088-X*.121
        b.add('linen' if j else 'milk',[x-.059*Y,x+.039*Y,x+.061*Y-X*.069-Z*(.033+j*.024),x-.042*Y-X*.067-Z*(.039+j*.028)],[(0,1,2,3)])
    b.finish()

def sign_wind(ob,side,j):
    # The pivot sits on the eye rivet, so both wires stay on the bracket.
    sign=1-2*side
    for f in range(-4,129,3):
        t=f-j*1.24-side*8.3
        gust=math.exp(-((t-34)/8.63)**2)+.773*math.exp(-((t-95)/8.76)**2)
        after=math.exp(-((t-47)/8.31)**2)+.71*math.exp(-((t-107)/8.4)**2)
        amount=(.94 if not side else .743) if j==1 else .49
        yaw=.131*sin(t*.143+j)+.048*cos(t*.24+.871*side)
        pitch=.053*sin(t*.183+.51*side)
        ob.rotation_euler.z=(.187 if side else -.204)+amount*sign*(yaw+.641*gust-.286*after)
        ob.rotation_euler.y=(-.087 if side else .064)+amount*(pitch-.268*gust+.135*after)
        ob.rotation_euler.x=(.035*sin(t*.196)-.083*gust)*amount+(.091 if side else -.07)
        ob.keyframe_insert('rotation_euler',frame=f)

def sign_trim(b,u,v,z,w,h,j):
    r=random.Random(SEED+j*57+b.side*2)
    for f in (-1,1):
        for k in range(15 if j<2 else 6):
            x=r.uniform(-w*.449,w*.45)
            size=r.uniform(.002,.013)
            dx=-.0381-.00012*k
            b.add(r.choice(('wood','cedar','grey','slate')),[(u+dx,v+x,z+h*.45*f),(u+dx,v+x+size*1.3,z+h*.46*f),
                   (u+dx,v+x+.387*size,z+f*(h*.442-size*1.511))],[(0,1,2)])
        b.box('patina',(u,v+w*.497*f,z),(.073,.015,h+.023))
        b.box('ironbite',(u,v,z+h*.487*f),(.082,w+.029,.02))
        b.box('ironbite',(u,v+w*.361*f,z+h*.507),(.034,.062,.041))
        b.rod('brass',(u-.038,v+w*.36*f,z+h*.47),(u-.056,v+w*.36*f,z+h*.47),.012,8)
        for q in (-1,1):
            b.box('brass',(u-.027,v+w*.457*f,z+h*.437*q),(.047,.033,.049))
            b.rod('iron',(u-.051,v+w*.457*f,z+h*.437*q),(u-.057,v+w*.457*f,z+h*.437*q),.008,6)
    if j==1:
        # a loose, cabled fitting on the underside
        flex(b,'seal',[(u,v-.16,z-h/2),(u,v-.19,z-h/2-.076),(u,v-.03,z-h/2-.121),(u,v-.057,z-h/2)],.007,9,5)
# Small single bevels, built into the selected larger millwork. For each
# corner, three vertices on the three broad faces and a triangular end.
def edge_topology():
    from itertools import product
    signs=list(product((-1,1),repeat=3))
    vertices=[(v,k) for v in signs for k in range(3)]
    pts=[V([v[a]*(1 if k==a else .89) for a in range(3)]) for v,k in vertices]
    faces=[]
    def face(ids):
        p,q,r=(pts[k] for k in ids[:3])
        if (q-p).cross(r-q).dot(p)<0:ids=ids[::-1]
        faces.append(tuple(ids))
    for v in signs:
        face([vertices.index((v,k)) for k in range(3)])
    for k in range(3):
        i,j=(k+1)%3,(k+2)%3
        for f in (-1,1):
            ids=[]
            for a,b in ((-1,-1),(1,-1),(1,1),(-1,1)):
                vals=[1,1,1]
                vals[k]=f
                vals[i]=a
                vals[j]=b
                ids.append(vertices.index((tuple(vals),k)))
            face(ids)
        for a,b in product((-1,1),repeat=2):
            ids=[]
            for f,t in ((-1,i),(1,i),(1,j),(-1,j)):
                vals=[1,1,1]
                vals[k]=f
                vals[i]=a
                vals[j]=b
                ids.append(vertices.index((tuple(vals),t)))
            face(ids)
    return vertices,faces

EDGE_POINTS,EDGE_FACES=edge_topology()
EDGE_SIZES={'Upper_floors':.004,'Back_stairs':.004,'Enamel_numbers':.0019,
            'Cast_couplings':.0018,'Wiring':.0019,'Door_jamb':.003,'Hanging_board':.002,
            'Borrowed_light':.003,'Housekeeping':.002,'Accounts':.002,'Sundries':.003,
            'Last_shop':.003,'Blade':.003,'Tank_tower':.006}

def window_trim(b,u,z,w,h,i,lit,cols):
    # Sashes, split outer beads, snapped bars, and bamboo shade drawn short.
    for k in range(cols+1):
        x=u+w*(k/cols-.5)
        b.box('iron',(x,.126,z),(.027,.044,h))
        if k in (0,cols):
            for a in (-1,1):
                b.rod('rust',(x,.154,z+a*h*.366-.066),(x,.154,z+a*h*.366+.058),.015,6)
    if lit or i%4==2:
        for t in (-.312,-.045,.13):
            b.box('wood' if i%2 else 'going',(u,.143,z+h*t),(w,.044,.019))
        if i%2==1 or b.side==2:
            for t in range(4+(i%4)*2):
                b.box('cedar' if t%3 else 'reed',(u,.17,z+h*.427-.041*t),(w*.991,.029,.026))
            for f in (-1,1):
                b.rod('tar',(u+w*.317*f,.177,z+h*.436),(u+w*.317*f,.177,z+h*.437-.041*(4+(i%4)*2)),.007,5)
    if i%4==0 and b.side<2:
        # A few bars in profile, staggering the exposed offsets
        for k in range(6):
            x=u+w*(k/5-.5)
            b.rod('going',(x,.182,z-h*.5),(x,.182,z+h*.178),.011,6)
        for g in (-.443,.177):
            b.box('iron',(u,.183,z+g*h),(w+.058,.041,.029))
            for f in (-1,1):b.box('iron',(u+w*f*.5,.09,z+g*h),(.047,.19,.036))
    if i==0 and b.side<2:
        # Pipe brackets, a broken shelf end and cable below the first window
        for f in (-1,1):
            p=V((u+f*w*.419,.193,z-h*.5-.127))
            b.rod('iron',p,p-.19*Y-Z*.21,.024,6)
            b.box('oxide',p,(.056,.084,.038))
        b.wire('iron',(u-w*.511,.155,z-h*.5-.17),(u+w*.511,.152,z-h*.5-.197),.011,.149,12)

def extractor():
    # An old exhaust fan turns in the upper transom at the dogleg.
    x=MID+.149+.929
    z=base.FLOORS[2]+1.565
    p=V((x,.246,z))
    b=Batch('Fan_box',2)
    for t in (-1,1):
        b.box('iron',p+Z*.264*t,(.576,.199,.049))
        b.box('going',p+X*.266*t,(.043,.196,.551))
    rim(b,'going',p,.222,.026,29,6)
    for j in range(4):
        a=j*pi/2+.752
        b.rod('iron',p+.086*Y,p+.086*Y+.264*(X*cos(a)+Z*sin(a)),.009)
    b.rod('oxide',p-.066*Y,p+.121*Y,.056,13)
    b.finish()
    b=Batch('Fan',2)
    for j in range(4):
        a=tau*j/4
        pts=[]
        for k in range(8):
            q=a+k*.076
            r=.031+.023*k
            axis=X*cos(q)+Z*sin(q)
            perp=X*sin(q)-Z*cos(q)
            edge=.013+.044*sin(k*.412)
            center=p+axis*r
            pts.extend([center-perp*edge-Y*.024,center+perp*edge+Y*.021])
        b.add('going' if j%2 else 'iron',pts,[(i,i+1,i+3,i+2) for i in range(0,14,2)])
    ob=b.finish(p)
    for f in (1,121):
        ob.rotation_euler.y=.139*f
        ob.keyframe_insert('rotation_euler',index=1,frame=f)
    for k in ob.animation_data.action.fcurves[0].keyframe_points:k.interpolation='LINEAR'

def oxidation(side):
    # Fine end-grain on the mortar, old paint blisters, edge salts and
    # runoff beads placed on the upper lips of the collars.
    b=Batch('Oxide_scales',side)
    u=PIPES[side][0]
    v=.135
    for i in range(42):
        h=U(.316,2.971)
        t=U(1.86,3.976)
        r=.06468
        a=V((cos(t),sin(t),0))
        d=V((-a.y,a.x,0))
        center=V((u,v,h))+a*r
        for k in range(5):
            p=center+Z*U(-.021,.018)+d*U(-.006,.006)
            w=U(.001,.006)
            l=U(.004,.018)
            b.add(pick(('ironbite','patina','ironbite','seal')),
                  [p-d*w,p+d*w*.67+Z*.0014,p+Z*l+d*.0003,p+Z*l*.74-d*w*.71,p+a*.0013+Z*l*.46],
                  [(0,1,4),(1,2,4),(2,3,4),(3,0,4)])
    for z in (.423,1.284,2.291):
        for j in range(16):
            r=U(.0016,.0041)
            a=U(1.46,4.54)
            p=(u+.077*cos(a),v+.077*sin(a),z+.065)
            b.turn('drip',p,[(r,0),(.87*r,r*.349),(.51*r,.7*r),(.001*r,.8*r)],7)
        for q in (-1,1):
            x=u-.118
            p=V((x,v+q*.017,z))
            b.rod('ironbite',p-X*.006,p+X*.02,.014,8)
            b.rod('patina',p-X*.016,p-X*.006,.009,6)
            b.box('tar',p-X*.0167,(.0014,.011,.0018))
    b.finish()

def mended_gate():
    # Crooked cord bound over the split top of the accordion gate.
    b=Batch('Woven_repairs',1)
    p=V((2.221,.335,1.692))
    for j in range(6):
        for k in range(12):
            a=j*.4+tau*k/12
            r=.062+j*.0016
            q=p+Z*.009*j
            b.rod('reed' if j%2 else 'wood',q+r*(X*cos(a)+Y*sin(a)),q+r*(X*cos(a+tau/12)+Y*sin(a+tau/12)),.004,4)
    b.finish()

# Unlit film glass is nearly black in the scatter at the turn. These are
# slivers of tube light seen in the curved shoulders of the jars, paper
# labels passing a little light and amber medicine bottles seen in transmission.
GLOWS.update({
    'shellac':((.55,.168,.048),.39),
    'newsprint':((.735,.476,.235),.43),
    'aquaglass':((.097,.358,.215),.39),
    'cherry':((.67,.054,.018),.445),
    'upstairs':((.78,.625,.374),.615),
    'silk':((.425,.215,.033),.414),
    'tiles':((.287,.608,.573),.453),
    'mercury':((.37,.546,.604),.385),
})

def shop_stock(b,x,v,z,i):
    # Keep a few empty spots. Chipped paper labels, perforated boxes of
    # soap, tinned tea, squat bottles with stoppers and sauce in tall glass.
    r=random.Random(int(x*9103)+i*81+int(z*311))
    a=r.random()
    if a<.13:return
    x+=r.uniform(-.008,.008)
    p=V((x,v,z))
    h=r.uniform(.11,.241)
    w=r.uniform(.029,.046)
    c=r.choice(('shellac','aquaglass','tar','ink','iron','wood','brass','wine','jade'))
    trim=r.choice(('newsprint','cherry','silk','tiles','reed','wine'))
    if i%3:
        if a>.48:
            b.turn(c,p,[(w,0),(w,h*.62),(.014,h*.78),(.014,h)],8)
            b.rod('wood' if a<.72 else 'cherry',p+Z*(h-.024),p+Z*h,.018,7)
        else:
            h*=.67
            b.rod(c,p,p+Z*h,w,8)
            b.rod('tin' if a<.36 else 'silk',p+Z*(h-.017),p+Z*h,w+.003,9)
        b.turn(trim,p,[(w+.002,h*.19),(w+.002,h*.53)],8)
        if a>.34:b.rod('newsprint',p+Y*w*.87+X*w*.32+Z*h*.52,p+Y*w*.87+X*w*.32+Z*h*.67,.006,4)
    else:
        angle=r.uniform(-.167,.217)
        b.box(c,p+Z*h*.5,(.084,.096,h),angle)
        b.box(trim,p+Z*h*.47,(.086,.098,h*.553),angle)
        b.box('ink',p+Z*h*.566,(.087,.099,h*.088),angle)
        if h<.17:b.box('silk' if a<.46 else 'jade',p+Z*(h+.023),(.083,.095,.046),angle+.166)

def counter_light():
    rng.seed(SEED+300)
    b=Batch('Glints',2)
    # Lower glass showcase, with reflected floor and layered mouldings.
    for i in range(5):
        x=MID+.035+i*.235
        b.box(('silk','newsprint','shellac','silk','aquaglass')[i],(x,.966,.399),(.196,.012,.46))
        b.box('wood',(x,.979,.233),(.21,.018,.027))
        for j in range(2):
            b.box('wood',(x+(j-.5)*.192,.985,.389),(.022,.032,.458))
        if i%2:
            b.box('red',(x,.983,.462),(.139,.018,.161),.061)
    for i in range(3):
        z=1.103+i*.309
        for j in range(4):
            if j==2 and i==1:continue
            x=MID+.197+.231*j+U(-.061,.065)
            b.box('newsprint' if i+j!=3 else 'cherry',(x,.402,z-.013),(.134,.015,.063),U(-.2,.2))
            b.box('ink',(x-.013,.416,z-.01),(.071,.014,.014))
    for i in range(4):
        p=V((MID+.319+.201*i,.629,1.095))
        b.turn(('newsprint','cherry','tiles','silk')[i],p,[(.095,.044),(.097,.115)],11)
        b.box('wood',p+.097*Y+.083*Z,(.06,.008,.028),.19)
        b.rod('pearl',p+.084*Y-.041*X+.111*Z,p+.078*Y-.045*X+.139*Z,.009)
        b.rod('silk',p+.202*Z,p+.217*Z,.04,7)
    b.turn('cherry',(MID+.041,.574,1.092),[(.101,.079),(.101,.218)],13)
    b.rod('newsprint',(MID+.003,.664,1.206),(MID+.003,.664,1.341),.011,6)
    # Front of tear-off calendar is turned towards the sunlit door.
    b.box('newsprint',(MID-.143,.172,1.901),(.311,.009,.288))
    for j,k in enumerate('27'):
        letter(b,'wine',(MID-.195+j*.111,.18,1.9),X,k,.106,.158,.161)
    # Slatted vent, leaning paper bills and a low kickboard.
    for i in range(6):
        b.box('cedar',(MID-.588,.361,2.417-i*.036),(.464,.032,.017))
    for k in range(3):
        p=V((MID-.774,.644,1.241+.249*k))
        b.box(('cherry','silk','newsprint')[k],p,(.11,.012,.216),U(-.2,.2))
        for j in range(3):
            b.box('wood',p+Y*.014+Z*(.049-.047*j),(.057,.009,.022))
    b.box('wood',(MID-.514,.23,.269),(.602,.106,.094))
    # Glints on the ragged painted shop fascia.
    for i in range(4):
        x=MID-.975+i*.633
        for j in (-1,1):
            b.box('shellac',(x,.706,2.783+j*.201),(.522,.007,.012))
        for j in range(8):
            p=V((x+U(-.273,.27),.715,3.008))
            b.add(pick(('red','cedar','shellac')), [p,p+X*U(.011,.042),p-Z*U(.012,.071)],[(0,1,2)])
    b.finish()
    # Hanging scale with a cocked wooden beam, brass weight and steel pan.
    p=V((MID-.374,.698,2.453))
    b=Batch('Weighing',2)
    b.rod('ink',p,p-Z*.87,.009)
    q=p-Z*.866
    b.rod('wood',q-X*.135+Z*.007,q+X*.356-Z*.031,.015,6)
    b.rod('iron',q+X*.246-Z*.021,q+X*.242-Z*.147,.008)
    b.turn('iron',q+X*.242-Z*.224,[(.052,0),(.044,.06),(.019,.084)],8)
    q-=X*.117
    for j in range(3):
        a=tau*j/3+.19
        b.rod('iron',q,q-.267*Z+.147*(X*cos(a)+Y*sin(a)),.006,4)
    b.turn('brass',q-Z*.267,[(.15,.006),(.152,-.008),(.091,-.053),(.01,-.054)],16)
    b.turn('newsprint',q-Z*.267,[(.152,.005),(.152,-.009)],16)
    ob=b.finish(p)
    for f in range(-4,130,4):
        ob.rotation_euler.y=.057*sin(f*.115+.3)-.013*cos(f*.24)
        ob.rotation_euler.z=.236*sin(f*.079)
        ob.keyframe_insert('rotation_euler',frame=f)
    # One pale blind pulled up above the wet tin. Uneven slats,
    # tangled pot plants behind the balustrade, broken lamp lead.
    b=Batch('Tenement',2)
    x=MID+.149
    for j in (-1,0,1):
        x0=x+j*.929
        b.box(('mercury','upstairs','aquaglass')[j+1],(x0,.077,3.974),(.713,.024,.724))
        for g in (-1,1):
            b.box('wood',(x0+g*.367,.11,3.982),(.049,.072,.749))
        b.box('cedar',(x0-.035,.116,3.932),(.032,.062,.758))
        if j!=1:
            b.box('ink',(x0+.196,.161,4.085),(.022,.033,.973))
        for i in range(6+(4 if j==1 else 0)):
            n=x0-.359
            z=5.12-i*.069
            b.rod('reed',(n,.207,z),(n+.718,.207,z-.073),.024,4)
    b.wire('tar',(MID-1.34,1.089,3.518),(MID+.983,1.104,3.436),.014,.202,14)
    b.wire('wood',(MID-1.33,1.102,3.486),(MID+.992,1.104,3.372),.009,.241,14)
    for j in range(4):
        x0=x+(-.781,-.539,.493,1.118)[j]
        p=V((x0,.576,3.615))
        b.turn('oxide' if j%2 else 'jade',p,[(.103,0),(.147,.224),(.154,.228),(.157,.26),(.015,.257)],9)
        p+=Z*.247
        for k in range(14):
            a=tau*k/14
            d=X*cos(a)+Y*sin(a)
            q=p+d*U(.11,.317)+Z*U(.164,.538)
            mid=q.lerp(p,.412)+Z*.111
            b.add(pick(('leaf','olive','going')),[p,mid-X*.041,mid+Y*.037,q,mid+X*.038],[(0,1,2),(1,3,2),(2,3,4),(4,0,2)])
    b.finish()


GLOWS.update({'porcelain':((.43,.694,.59),.356),'ricebox':((1,.294,.067),.86)})
def enamel(b,u,v,z,w,h,j,bg,ink,label):
    side=b.side
    alt=side and j in (0,1,5) or j==6
    chipped=(side,j) in ((0,2),(1,4))
    p=V((u,v,z))
    r=random.Random(SEED+side*444+j)
    if alt or chipped:
        # Spun tea sign, painted octagon or old splintered wooden board.
        if chipped:
            coords=[(-.5,.5),(-.5,-.219),(-.434,-.335),(-.365,-.281),(-.413,-.401),
                    (-.233,-.454),(-.259,-.389),(-.178,-.495),(.5,-.5),(.5,.5)]
        else:
            n=8 if j in (1,5) else 32
            coords=[(.5*cos(tau*(t+.5)/n)/cos(pi/n),.5*sin(tau*(t+.5)/n)/cos(pi/n)) for t in range(n)]
        ring=[Y*(y*w)+Z*(dz*h) for y,dz in coords]
        n=len(ring)
        b.add(bg,[p-X*.029+t for t in ring]+[p+X*.029+t for t in ring],
                [tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
        for i,k in enumerate(ring):
            a=ring[(i+1)%n]
            if chipped and i in range(1,7):
                b.rod('cedar',p+k-X*.026,p+a-X*.026,.007,4)
                continue
            b.rod('brass' if i%6 else 'rust',p+k-X*.026,p+a-X*.026,.016 if j else .01,6)
            b.rod('milk' if j==0 else 'soup',p+k*.87-X*.032,p+a*.87-X*.032,.0055,5)
            b.rod('seal',p+k+X*.019,p+a+X*.019,.011,5)
            if j==1 or i%4==0:
                q=p+k*.942-X*.034
                b.rod('iron',q,q-X*.009,.012,8)
                b.rod('patina',q-.009*X,q-X*.012,.007,6)
        if not chipped:
            # Eye and cross bar for the two converging wires.
            b.rod('iron',p+Z*h*.5-Y*w*.381,p+Z*h*.5+Y*w*.381,.017)
            for f in (-1,1):
                q=p+Z*h*.5+Y*(f*w*.23)
                b.rod('patina',q,q-Z*.117,.012)
            if j==1:
                for f in (-1,1):
                    for s in (-1,1):
                        center=p+Y*(f*w*.278)+Z*(s*h*.28)-X*.033
                        for k in range(5):
                            a=tau*k/5
                            b.rod('cherry',center,center+.021*(Y*cos(a)+Z*sin(a)),.0064,4)
                        b.rod('linen',center,center-X*.007,.007)
        scale=.642 if j==1 else .627
    else:
        b.box(bg,p,(.058,w,h))
        for k in (-1,1):
            b.box('reed',(u-.026,v+k*w*.459,z),(.035,.02,h))
            b.box('rust',(u-.026,v,z+k*h*.473),(.038,w,.023))
            for m in (-1,1):
                b.rod('zinc',(u-.039,v+k*w*.412,z+m*h*.422),(u-.046,v+k*w*.412,z+m*h*.422),.009)
        sign_trim(b,u,v,z,w,h,j)
        scale=.727
        if j==1:
            for k in (-1,1):
                b.box('shellac',p-X*.031+Z*(h*.419*k),(.004,w*.832,.01))
                b.box('shellac',p-X*.031+Y*(w*.415*k),(.004,.009,h*.841))
                for f in (-1,1):
                    q=p-X*.032+Y*(w*.381*k)+Z*(h*.388*f)
                    b.rod('cedar',q,q-.001*X,.014,8)
    # Worm-eaten edge of the lightbox and old brushstroke overprints.
    for i,g in enumerate(label):
        q=p-X*.034+Z*(len(label)*.5-.5-i)*w*(.791 if not alt else .706)
        if j==1:
            state=rng.getstate()
            letter(b,'silk' if not side else 'linen',q+Y*.009-Z*.008+X*.002,Y*(1-2*side),g,w*scale,w*scale*1.044,.114)
            rng.setstate(state)
        letter(b,ink,q,Y*(1-2*side),g,w*scale,w*scale*1.044,.104 if not j else .095)
    for i in range(44 if j<2 else 13):
        if alt:
            theta=r.random()*tau
            a=r.uniform(.329,.45)
            dy,dz=a*sin(theta),a*cos(theta)
        else:
            dy,dz=r.uniform(-.414,.42),r.choice((-1,1))*r.uniform(.34,.46)
            if chipped and dz<0 and dy<-.17:continue
        q=p-X*r.uniform(.035,.038)+Y*dy*w+Z*dz*h
        h0=r.uniform(.006,.034)
        b.add(r.choice(('rust','going','cedar','oxide','ink','jadeite')),
              [q,q+Y*r.uniform(.004,.018),q-Z*h0+Y*.002],[(0,1,2)])
    if j==1 and side:
        q=p-Z*(h*.5)
        b.rod('brass',q,q-Z*.062,.012)
        b.rod('cherry',q-.051*Z,q-.087*Z,.024,9)
        for k in range(14):
            f=r.uniform(-.03,.026)
            b.rod(r.choice(('wine','rose','oxide','red')),q-Z*.085+Y*f*.45,q-Z*r.uniform(.18,.215)+Y*(f+.016)+X*r.uniform(-.02,.02),.005,4)
    if bg=='ricebox':
        glow=craft.principled(material(bg)).inputs['Emission Strength']
        for frame,gain in ((1,1),(14,1),(16,.43),(17,.61),(19,1),(69,.95),(71,.44),(74,.53),(76,.96),(120,1)):
            glow.default_value=.86*gain
            glow.keyframe_insert('default_value',frame=frame)
        glow.id_data.animation_data.action.name='LANE_Mains'

# Tight stores on both margins. Project only to the edge of the step.
COLORS.update({'duck':(.125,.315,.266),'tangerine':(.668,.147,.035),
               'egg':(.728,.629,.385),'cobalt':(.08,.187,.513),'banana':(.773,.466,.064)})
def stores(side):
    rng.seed(SEED+406+side)
    b=Batch('Stooping',side)
    def crate(p,a,c):
        axis=V((cos(a),sin(a),0))
        out=V((-sin(a),cos(a),0))
        for i in (-1,1):
            for j in (-1,1):
                b.box('wood',p+axis*i*.134+out*j*.121+Z*.133,(.037,.033,.268),a)
            for k in range(3):
                q=p+Z*(.042+.088*k)
                b.box(c if k!=1 else 'cedar',q+out*i*.146,(.313,.019,.063),a)
                b.box(c,q+axis*i*.158,(.017,.277,.067),a)
        b.box('iron',p+Z*.014,(.302,.274,.028),a)
        b.box('egg',p-axis*.169+Z*.115,(.009,.164,.104),a)
        for k in (-1,0,1):
            b.box('wine' if k else 'red',p-axis*.175+Z*(.116+k*.028),(.005,.111 if k else .073,.012),a)
    def jar(p,i):
        c=('cobalt','soup','milk','jadeite','soup')[i%5]
        b.turn(c,p,[(.081,0),(.114,.12),(.11,.162),(.068,.206),(.073,.233),(.063,.235)],12,.067)
        b.turn('tin',p,[(.072,.215),(.079,.236),(.004,.254)],11)
        b.turn('egg' if i%2 else 'red',p,[(.109,.079),(.116,.133)],11)
        b.rod('wood',p+Z*.247,p+Z*.274,.024)
    def stool(p,a,c):
        for i in (-1,1):
            for j in (-1,1):
                b.rod(c,p+X*i*.121+Y*j*.128,p+X*i*.094+Y*j*.101+Z*.278,.024,4)
            b.box(c,p+Y*.119*i+Z*.103,(.229,.023,.036))
        for i in range(3):
            b.box('brick' if i==0 else c,p+Y*(i-1)*.096+Z*.283,(.298,.091,.041),a)
    def gas(p,c):
        b.turn(c,p,[(.127,0),(.125,.05),(.156,.088),(.16,.161),(.16,.424),(.151,.492),(.107,.541),(.039,.559)],13,.036)
        b.turn('tin',p,[(.161,.33),(.166,.343),(.159,.36)],13)
        b.rod('brass',p+Z*.549,p+Z*.612,.029)
        b.rod('red',p+Z*.601,p+Z*.621,.044)
        for j in (-1,1):
            b.box(c,p+X*.092*j+Z*.568,(.018,.066,.104))
        b.box(c,p+Z*.627,(.206,.089,.019))
        b.box('egg',p-X*.159+Z*.252,(.012,.097,.114))
        b.box('red',p-X*.167+Z*.279,(.009,.071,.036))
    def mop(p,tilt):
        q=p+X*tilt-Y*.147+Z*1.48
        b.rod('egg',p+.126*Z,q,.018)
        for j in range(20):
            t=tau*j/20
            end=p+X*(.105*sin(t))+Y*(.084*cos(t))
            b.rod(pick(('milk','linen','jadeite','oxide','grey')),p+.162*Z,end,.012,4,.021)
        b.rod('red',p+.152*Z,p+.192*Z,.034)
        b.rod('wine',q,q-Z*.093,.021)
    def coals(p):
        for j in range(2):
            for i in range(3-j):
                q=p+X*.017*i+Y*(j-.5)*.129+Z*.094*i
                b.rod('slate' if i==2 else 'soot',q,q+Z*.092,.065,10)
                if i==2-j:
                    for t in range(6):
                        a=t*tau/6
                        x=q+.093*Z+.041*(X*cos(a)+Y*sin(a))
                        b.rod('tar',x,x+.002*Z,.009,5)
    def ladder(u):
        # a narrow rickety bamboo ladder leaning against the jamb
        p=V((u,.366,.002))
        up=V((.119,-.154,2.509))
        across=V((.209,-.052,0))
        for f in (-1,1):
            q=p+across*f*.5
            b.rod('reed',q,q+up,.025,9,.018)
            for j in range(8):
                r=q+up*(.058+.121*j)
                b.rod('brass' if j%2 else 'cedar',r,r-.024*Z,.027)
        for k in range(8):
            q=p+up*(.163+.103*k)
            b.rod('going' if k==5 else 'reed',q-across*.568,q+across*.568,.024,7)
            for f in (-1,1):
                r=q+across*.5*f
                b.rod('wine' if k==3 else 'wood',r-Z*.031,r+.023*Z,.028)
    if side:
        ladder(2.522)
        crate(V((3.496,.218,0)),.124,'banana')
        crate(V((3.508,.207,.267)),-.11,'red')
        jar(V((3.562,.205,.535)),1)
        coals(V((1.307,.247,.111)))
        stool(V((4.568,.235,.114)),-.051,'tangerine')
        jar(V((4.569,.245,.416)),2)
        mop(V((5.586,.287,.001)),-.196)
        gas(V((6.853,.229,.113)),'duck')
        crate(V((8.379,.22,.111)),.22,'milk')
        jar(V((8.394,.205,.378)),4)
        crate(V((10.749,.222,.112)),.087,'red')
        crate(V((10.725,.213,.378)),-.181,'egg')
        stool(V((13.641,.234,.11)),.012,'egg')
        coals(V((15.821,.262,0)))
        gas(V((18.45,.231,.113)),'cobalt')
    else:
        ladder(2.102)
        stool(V((.935,.248,.112)),.041,'cobalt')
        jar(V((.922,.253,.415)),4)
        coals(V((1.867,.227,.112)))
        jar(V((2.722,.273,0)),0)
        mop(V((4.981,.288,.112)),.143)
        gas(V((5.244,.228,0)),'tin')
        crate(V((7.038,.229,.113)),.171,'duck')
        crate(V((7.079,.21,.381)),-.164,'tangerine')
        jar(V((7.109,.218,.65)),3)
        stool(V((9.835,.236,0)),-.032,'red')
        jar(V((9.837,.231,.301)),0)
        gas(V((11.267,.211,0)),'tangerine')
        coals(V((12.832,.219,0)))
        mop(V((14.929,.254,.112)),.154)
        crate(V((16.396,.234,.112)),-.059,'egg')
        crate(V((16.367,.224,.379)),.181,'wood')
    for j,u in enumerate(((2.73,6.051,8.987),(2.937,7.062,11.915))[side]):
        # Empty bottles left on their sides wedged beside the drain.
        p=V((u,.348,.039))
        d=V((.98,(-1)**j*.16,0))
        b.rod('going',p,p+d*.153,.039,10)
        b.rod('jade',p+d*.153,p+d*.191,.039,10,.016)
        b.rod('jade',p+d*.19,p+d*.251,.016,7)
        b.rod('linen' if j else 'red',p+d*.031,p+d*.109,.04,10)
    b.finish()

def ogee(side):
    # Narrow return lights on charcoal brazier cupboards. The one at
    # mid-depth carries a wire grille and unevenly pulled wood shutters.
    b=Batch('Return_lights',side)
    for i,u in enumerate(((6.255,9.681,14.939),(5.984,11.935,19.571))[side]):
        p=V((u,.259,[1.225,.734,1.612][i]+(.240 if not side and not i else 0)))
        w=.284
        h=(.957,.724,.867)[i]
        b.box('wood',p,(.108,w+.021,h+.074))
        b.box(('curry','pearl','mercury','curry','tiles','pearl')[i+3*side],p-X*.056,(.021,w,h))
        for k in (-1,1):
            b.box('wood',p+Y*.5*k*w-X*.063,(.034,.025,h))
            b.box('going',p+Z*.5*k*h,(.196,w+.033,.041))
            b.box('tin',p-Y*.107+Z*.354*k*h,(.093,.303,.046))
        if i==0 and side==0:
            b.box('wood',p-X*.126-Z*.493,(.324,.317,.031))
            b.box('patina',p-X*.279-Z*.482,(.018,.318,.017))
            for f in (-1,1):
                q=p+.116*Y*f-.512*Z
                b.rod('iron',q-.147*Z,q-X*.242,.014,5)
            for k in range(7):
                q=p-X*.082+Z*(.449*h-k*.047)
                b.rod('wood',q-Y*.141,q+Y*.145-Z*.032,.017,4)

        elif i==0:
            # Painted timber lozenges and scraps of yesterday's papers.
            for k in range(4):
                q=p-X*.076+Z*(k-1.5)*.233
                for a in (-1,1):
                    for d in (-1,1):
                        b.rod('iron',q+Y*(a*.117),q+Z*(d*.118),.009,5)
                b.rod('jade',q+Y*.136-Z*.116,q-Y*.135-Z*.116,.012,5)
            b.box('wood',p-X*.087-.024*Y-.251*Z,(.026,.231,.319),-.051)
            b.box('pink',p-X*.107-.024*Y-.261*Z,(.008,.193,.269),-.051)
            for k in range(5):
                b.box('red' if k==0 else 'wood',p-X*.116-.034*Y-Z*(.179+.037*k),(.006,.133 if k%2 else .104,.019),-.051)
        else:
            for k in ((-.36,0,.33) if side else (-.21,.199,.317)):
                b.box('cedar',p-X*.069+Z*(k*h),(.019,w,.023))
            b.box('iron',p-X*.073+Y*(.052 if side else -.025),(.023,.016,h))
            if i==2:
                for k in range(9 if side else 3):
                    q=p-X*.081+Z*(.467*h-k*.044)
                    b.rod('going',q-Y*.13,q+Y*.144-Z*.018,.016,4)
        for j in range(3):
            q=p+Y*.135+Z*(.319*h-.182*j)
            b.box(('pink','milk','rose')[j],q,(.079,.02,.149),.031)
    b.finish()


STROKES.update({'\u4fee':['31 23 05','23 29','34 38','60 42 33','52 82 73 54 35','52 64 95','75 66 46','86 77 58','98 79 49'],
                '\u4f1e':['50 33 05','50 73 95','34 45','74 65','16 86','53 59']})
# A neighbourhood umbrella repair man's handbill curled around the iron
# pipe. Coordinates are arc length and height on a slightly wrinkled wrap.
def bill(z0,side=0):
    b=Batch('Umbrella_repairs',side)
    center=V((PIPES[side][0],.135,z0))
    def curl(x,z,d=0):
        t=x/.067+.167
        edge=max(0,(x-.049)*56)
        r=.0667+d+edge**2*(.008+.005*cos(z*34))+.0006*sin(x*201+11*z)
        return center+V((-r*cos(t),r*sin(t),z-.123*x))
    for i in range(22):
        x=-.073+.0066*i
        h=U(-.172,-.145)
        points=[]
        for j in range(10):
            z=h if j==0 else -.12+.033*(j-1)
            points.extend([curl(x0,z) for x0 in (x,x+.0066)])
        b.add('egg' if i not in (0,21) else 'linen',points,[(j,j+1,j+3,j+2) for j in range(0,18,2)])
        if i%4==0:
            b.add('pink',[points[0],points[1],points[2]],[(0,1,2)])
    def printed(c,x0,x1,z,h):
        n=max(1,int((x1-x0)*160))
        pts=[curl(x0+(x1-x0)*j/n,z+g,.0013) for j in range(n+1) for g in (0,h)]
        b.add(c,pts,[(j,j+1,j+3,j+2) for j in range(0,2*n,2)])
    for g in (-1,1):printed('wine',g*.061-.002,g*.061+.002,-.128,.264)
    for j in (-.132,-.06,.129):printed('wine',-.063,.063,j,.004)
    # Refine every brushstroke before wrapping to keep ink on the paper.
    ink=Batch('Trickle',side)
    for j,s in enumerate('\u4fee\u4f1e'):  # Umbrella repair
        letter(ink,'ink' if j else 'red',(0,0,.083-.091*j),Y,s,.085,.082,.082)
    for j,s in enumerate('3159'):
        letter(ink,'ink',(0,(j-1.5)*.027,-.101),Y,s,.022,.029,.121)
    for f,k in zip(ink.faces,ink.mi):
        p,q,d,a=[V(ink.verts[i]) for i in f]
        n=1+int(abs(d.y-q.y)*170)
        pts=[]
        for j in range(n+1):
            for r in (p.lerp(a,j/n),q.lerp(d,j/n)):pts.append(curl(r.y,r.z,.0018-r.x))
        b.add(list(ink.keys)[k],pts,[(i,i+1,i+3,i+2) for i in range(0,n*2,2)])
    for k in range(46):
        x=U(-.061,.056)
        z=U(-.138,.117)
        b.add(pick(('pink','linen','lime','egg')), [curl(x,z,.0031),curl(x+U(.001,.008),z,.0031),
              curl(x+.002,z+U(.002,.014),.0031)],[(0,1,2)])
    ob=b.finish()
    mod=ob.modifiers.new('paper edge','SOLIDIFY')
    mod.thickness=.0006
    mod.use_rim_only=True

def weather_face(b,u,v,z,w,h,num):
    # Vitreous chips bloom around rusting screws and the lower folded lip.
    r=random.Random(231+int(num))
    for i in range(54):
        a=r.choice([-1,1])
        k=r.choice([-1,1])
        x=v+r.uniform(-.101,.101)
        t=z+a*(h/2-r.uniform(.002,.012))
        if i%2:
            x=v+a*.084+r.uniform(-.012,.011)
            t=z+k*.066+r.uniform(-.009,.009)
        q=V((u-r.uniform(.0081,.0092),x,t))
        b.add(r.choice(('ironbite','oxide','seal','brass')),[q,q+Y*r.uniform(.001,.006),q-Z*r.uniform(.002,.011)+Y*.001],[(0,1,2)])
    for t in (-1,1):
        p=V((u-.006,v+t*.083,z+.069))
        for j in range(7):
            q=p+Y*r.uniform(-.006,.006)-X*r.uniform(.002,.003)
            b.add('ironbite',[q,q+Y*.0026,q-Z*r.uniform(.007,.03)-Y*.0004],[(0,1,2)])

def fortune():
    # Worn brass cash strung on red thread through the split in the clamp.
    # Three pierced coins have distinct inner and outer rims.
    p=V((.152,.174,1.297))
    b=Batch('Knotted_cord',0)
    flex(b,'red',[(.222,.186,1.412),(.176,.223,1.384),(.169,.168,1.308),p],.004,12,5)
    flex(b,'wine',[(.211,.181,1.404),(.178,.205,1.392),(.158,.145,1.319),p],.004,9,5)
    b.finish()
    b=Batch('Good_fortune',0)
    last=p
    for j in range(3):
        q=p+Y*(.011*(-1)**j)-Z*(.049+j*.064)+X*(j*.002)
        b.rod('red',last,q,.0047,5)
        pts=[]
        for k in range(16):
            a=tau*k/16+j*.15
            ax=Y*cos(a)+Z*sin(a)
            for r0,dx in ((.0095/max(abs(sin(a)),abs(cos(a))),-.0034),(.023,-.0034),(.025,-.0046),
                          (.027,-.0046),(.028,-.002),(.028,.001),(.01,.001)):
                pts.append(q+ax*r0+X*dx)
        fs=[(7*i+k,7*((i+1)%16)+k,7*((i+1)%16)+k+1,7*i+k+1) for i in range(16) for k in range(6)]
        b.add('brass' if j!=1 else 'patina',pts,fs)
        for k in range(4):
            a=tau*k/4+j*.15
            v=q+(Y*cos(a)+Z*sin(a))*.017
            b.box('seal',v-.0035*X,(.001,.006,.007))
        b.rod('red',q,q-Z*.041,.0046,5)
        b.turn('tangerine',q-.034*Z,[(.004,-.008),(.009,-.003),(.009,.004),(.005,.008)],8)
        last=q-Z*.04
    b.rod('wine',last,last-Z*.028,.012)
    b.rod('banana',last-.017*Z,last-.022*Z,.014)
    for i in range(26):
        a=tau*i/26
        d=X*sin(a)+Y*cos(a)
        b.rod(pick(('red','red','wine','rose','tangerine')),last-Z*.021+d*.009,
              last-Z*U(.133,.166)+d*U(.015,.026)+Y*.017,.0036,4,.002)
    ob=b.finish(p)
    for f in range(-5,129,3):
        gust=math.exp(-((f-32)/9)**2)+.82*math.exp(-((f-94)/8)**2)
        ob.rotation_euler.x=.055+.278*gust+.106*sin(.267*f)+.045*sin(.401*f+1.55)
        ob.rotation_euler.y=.079+.052*sin(.233*f)+.053*gust
        ob.rotation_euler.z=.129+.325*sin(.126*f)+.434*gust
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name='LANE_Gust_at_the_door'

def wire_repairs():
    rng.seed(SEED+433)
    b=Batch('Rewired',0)
    p=V((.155,.191,2.336))
    # Double porcelain bobbin, one broken strap and the electrician's knots.
    for i in (0,1):
        q=p+X*.017*i+Y*(.027+.039*i)+Z*.03*i
        b.rod('iron',p-.079*Y,q,.009)
        for k in range(3):
            a=q+X*.011*k
            b.rod('linen' if i==1 else 'milk',a,a-X*.011,.024 if k!=1 else .014,11)
            if k==0:
                b.rod('patina',a-X*.011,a-X*.013,.017,11)
                b.rod('ironbite',a-X*.013,a-X*.017,.009,6)
                b.box('seal',a-X*.017,(.0014,.012,.002))
        flex(b,'seal' if i else 'rust',[q,q+Y*.093-Z*.429,(.081,.069,2.066),(.063,.055,2.473)],.005,16,5)
    b.rod('oxide',p-.111*Y,p+.105*Y-Z*.031,.014,5)
    b.rod('ironbite',p+.105*Y-Z*.031,p+.092*Y-Z*.101,.013,5)
    q=V((.138,.127,2.301))
    for k in range(4):
        a=q+Z*(k*.009)
        b.rod('reed' if k%3 else 'oxide',a,a+Y*.059-Z*.017,.004,5)
    # Thin rigid bleed lines flushed with rust below the pipe seams.
    for z in (.423,1.284,2.291):
        for i in range(17):
            a=U(-.82,.856)
            def point(t,h):return V((.27-.065*cos(t),.135+.065*sin(t),z-h))
            h=U(.075,.186)
            b.add(pick(('oxide','rust','ironbite','patina')),[point(a,.056),point(a+.071,.056),point(a+.036,h),point(a+.017,h+.049)],[(0,1,2,3)])
    # Loose corner of an older vermilion notice, only gum left below.
    for i in range(32):
        x=U(-.791,.749)
        z=U(1.534,1.621)
        if z<1.572 and abs(x)<.241:continue
        def point(t,h):return (.27-.0656*cos(t),.135+.0656*sin(t),h-.017*t)
        b.add(pick(('linen','rose','red','pink','peach')),[point(x,z),point(x+.113,z),point(x+.143,z+.017),point(x+.021,min(1.659,z+U(.018,.096)))],[(0,1,2,3)])
    b.finish()
    bill(2.762)
    fortune()


def print_cotton(me,nx,ny,kind,j,c):
    # Sewn details are defined in the loom's coordinates, pinned to every
    # face through both wind modes. Only the foremost pieces get a print.
    import numpy as np
    if not (j==0 or (j==3 and kind=='sheet') or (j==5 and kind=='shirt') or (j==6 and kind=='shirt')):return
    uv=me.uv_layers.new(name='LANE_Cut')
    for loop in me.loops:
        t,i=divmod(loop.vertex_index,nx+1)
        uv.data[loop.index].uv=(i/nx,1-t/ny)
    n=448
    seed=493+j*564+len(c)
    r=np.random.default_rng(seed)
    v,u=np.mgrid[:n,:n].astype(np.float32)
    x=(u+.5)/n-.5
    y=1-(v+.5)/n
    x+=.0025*np.sin(27*y+4*x)
    y+=.0021*np.sin(57*x+9*y)
    rgb=np.full((n,n,3),COLORS[c],dtype=np.float32)
    milk=(.814,.712,.539)
    gold=(.787,.409,.089)
    scarlet=(.547,.068,.028)
    blue=(.056,.123,.194)
    brown=(.167,.079,.026)
    def ink(mask,col):
        rgb[mask]=col
    def dots(t,pitch,rad):
        return abs((t+.5*pitch)%pitch-.5*pitch)<rad
    if kind=='shirt':
        dark=blue if j==0 else brown
        if j==0:
            ink(dots(x,.087,.011),(.22,.409,.507))
            ink(dots(x-.021,.087,.003),blue)
            ink(dots(x+.029,.087,.003),(.423,.3,.122))
            rgb*=np.where(dots(y,.146,.004),.75,1.)[:,:,None]
        else:
            ink(dots(y,.081,.014),(.408,.212,.154) if j==6 else (.322,.514,.391))
        ink((abs(x)>.32)&(y>.244)&(y<.305),milk)
        ink((abs(x)>.32)&(abs(y-.283)<.011),dark)
        ink(abs(x)<.029,milk if j==0 else (.4,.243,.14))
        ink((abs(abs(x)-.029)<.004)|(abs(y-.97)<.005),dark)
        ink((abs(abs(x)-.02)<.002)&dots(y,.021,.005),brown)
        for t in (.141,.278,.413,.551,.689,.815,.929):
            ink(x*x+(y-t)**2<.014**2,dark)
            ink((x-.002)**2+(y-t+.002)**2<.009**2,milk)
        lapel=(abs(x)<.19-y*.57)&(y<.14)&(abs(x)>y*.68)
        ink(lapel,milk)
        ink(lapel&((y>.109)|(abs(x)<y*.69+.017)|(abs(x)>.183-y*.57)),dark)
        ink((abs(x)<y*.689)&(y<.108),dark)
        pocket=(abs(x-.18)<.096)&(y>.235)&(y<.427-.46*abs(x-.18))
        ink(pocket, milk if j==0 else COLORS[c])
        ink(pocket&dots(x+.037,.068,.01),(.236,.357,.326))
        ink(pocket&((abs(x-.18)>.088)|(y<.268)|(y>.417-.46*abs(x-.18))),dark)
        ink((x-.181)**2+(y-.252)**2<.009**2,milk)
    elif kind=='sheet':
        rgb[:]=(.612,.096,.054)
        # Wood-block flowers: eight pale petals, ochre inner ring,
        # small angular leaves and a folded striped selvedge.
        margin=np.minimum(.5-abs(x),.812*np.minimum(y,1-y))
        interior=margin>.065
        ink(margin<.071,brown)
        ink((margin<.061)&(margin>.012),milk)
        ink((margin<.043)&(margin>.027),scarlet)
        ink((margin<.044)&(margin>.025)&dots(x+y,.042,.008),gold)
        dx=(x+.12+.12*(np.floor((y+.087)/.177)%2))%.24-.12
        dy=((y+.0885)%.177-.0885)*1.237
        rho=np.hypot(dx,dy)
        ang=np.arctan2(dy,dx)+.038*np.sin(21*x)
        a=np.cos(8*ang)
        ink(interior&(rho<.095+.018*np.cos(4*ang)),(.448,.034,.042))
        ink(interior&(abs(rho-.095-.018*np.cos(4*ang))<.0047),gold)
        ink(interior&(rho<.064+.019*a),(.807,.419,.19))
        ink(interior&(rho<.057+.014*a),milk)
        ink(interior&(rho<.038+.017*np.sin(8*ang)),(.598,.066,.037))
        ink(interior&(rho<.023),gold)
        ink(interior&(rho<.012),blue)
        ink(interior&(rho>.083)&(rho<.102)&(a>.792),(.165,.35,.285))
    else:
        rgb[:]=(.088,.129,.202)
        seam=(.416,.377,.286)
        ink((abs(x)>.414)|(abs(x)<.079),(.052,.068,.102))
        ink((abs(y-.068)<.007)|(abs(y-.947)<.006)|(abs(abs(x)-.422)<.007),seam)
        ink((y<.078)&dots(x,.223,.023),(.252,.244,.213))
        for f in (-1,1):
            u=abs(x-.231*f)
            mask=(u<.129)&(y>.101)&(y<.281-.34*u)
            ink(mask,(.164,.191,.229))
            ink(mask&((u>.119)|(y<.114)|(y>.274-.34*u)),seam)
        patch=(abs(x+.251+y*.063)<.093)&(abs(y-.656-x*.073)<.063)
        ink(patch,(.162,.224,.268))
        ink(patch&(abs(y-.656-x*.073)>.052)&dots(x,.021,.005),milk)
    rgb*=np.clip(.936+.087*r.standard_normal(x.shape)+.042*np.sin(177*x+11*y)+.072*np.cos(42*x-15*y),.59,1.131)[:,:,None]
    rgba=np.ones((n,n,4),np.float32)
    rgba[:,:,:3]=np.clip(rgb,0,1)
    name='LANE_'+kind+'_print_'+str(j)
    image=bpy.data.images.new(name,n,n,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    m=material(c).copy()
    m.name=name
    nt=m.node_tree
    sh=craft.principled(m)
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=image
    tex.extension='EXTEND'
    nt.links.new(tex.outputs[0],sh.inputs['Base Color'])
    for node in nt.nodes:
        if node.type=='BSDF_TRANSLUCENT':
            nt.links.new(tex.outputs[0],node.inputs[0])
    bump=nt.nodes.new('ShaderNodeBump')
    nt.links.new(tex.outputs[0],bump.inputs['Height'])
    bump.inputs['Distance'].default_value=.0012
    bump.inputs['Strength'].default_value=.21
    nt.links.new(bump.outputs[0],sh.inputs['Normal'])
    me.materials[0]=m
    me.materials[1]=m

COLORS.update({'pool':(.028,.043,.028),'scum':(.054,.073,.018),'run':(.127,.201,.21)})
def drain(side,idx):
    u=PIPES[side][idx]
    v=.307 if idx==0 else .281
    h=.061 if idx==0 else .076
    # Raised wet line and patch of cut-up algae on the flagstones.
    b=Batch('Overflow',side)
    p=V((u,v,.0022))
    for j in range(2):
        pts=[]
        for k in range(43):
            a=tau*k/43
            r=U(.833,1.095)
            x=.211*cos(a)*r
            y=.133*sin(a)*r-.032
            pts.append(p+V((x*(1-.25*j),y*(1-.34*j),.00045*j)))
        b.add('pool' if j else 'scum',pts,[tuple(range(len(pts)))])
    for k in range(31):
        a=U(0,tau)
        p0=p+X*U(-.176,.177)+Y*U(-.141,.081)
        b.add('moss' if k%3==0 else 'pool',[p0,p0+X*.013,p0+X*.016+Y*.02,p0+Y*.009],[(0,1,2,3)])
    b.finish()
    for j in range(2):
        # Side by side threads swell at different rates.
        b=Batch('Seep',side)
        start=V((u+.013*j,v-.028,h))
        end=p+Y*(.024+.013*j)+X*.011*j
        points=[]
        for t in range(9):
            w=t/8
            pos=start+(end-start)*w+Z*(h*.74*w*(1-w))
            r=(.008 if j==0 else .0037)*(1.27-.42*w+.12*sin(22*w+j))
            points.extend([pos+r*(X*cos(k*tau/7)+(Y+Z*.37)*sin(k*tau/7)) for k in range(7)])
        b.add('run',points,[(k*7+t,k*7+(t+1)%7,k*7+(t+1)%7+7,k*7+t+7) for t in range(7) for k in range(8)])
        ob=b.finish(start)
        for f in range(-3,126,3):
            t=f+idx*9+side*5+j*.73
            ob.scale.x=.87+.351*sin(.57*t)+.19*cos(.73*t)
            ob.scale.y=.928+.186*sin(t*.598)
            ob.keyframe_insert('scale',frame=f)
        b=Batch('Pulse',side)
        pts=[]
        for t in range(24):
            a=tau*t/24
            d=V((cos(a),.735*sin(a),0))
            pts.extend([end+rad*d+Z*dz for rad,dz in ((.074,.0006),(.08,.004),(.084,.0001))])
        b.add('pool',pts,[(k*3+t,k*3+t+1,(k+1)%24*3+t+1,(k+1)%24*3+t) for k in range(24) for t in (0,1)])
        ob=b.finish(end)
        startf=-j*8+idx*2
        for t,r,s in ((0,.1,.01),(4,.386,1),(10,.739,.75),(16,1,.01)):
            ob.scale=(r,r,s)
            ob.keyframe_insert('scale',frame=startf+t)
        for fc in ob.animation_data.action.fcurves:fc.modifiers.new('CYCLES')
    for j in range(3):
        b=Batch('Spritz',side)
        q=p+Y*.027+X*.003*j
        b.rod('run',q,q+.012*Z,.004,5,.003)
        ob=b.finish(q)
        t0=U(-9,1)
        d=(X*U(-.05,.053)+Y*U(-.013,.032))
        for t in (0,.35,.71,1,1.31):
            ob.location=b.world(q+d*min(1,t)+Z*(max(0,t*(1-t))*.166))
            ob.scale=(1,1,1) if 0<t<1 else (0,0,0)
            ob.keyframe_insert('location',frame=t0+t*(6+j))
            ob.keyframe_insert('scale',frame=t0+t*(6+j))
        for fc in ob.animation_data.action.fcurves:fc.modifiers.new('CYCLES')

def flight():
    rng.seed(SEED+459)
    for side,idx in ((0,0),(1,0),(1,5)):drain(side,idx)
    # Warm window into the passage at the far turn, hanging caged lamp.
    b=Batch('Porch',2)
    p=V((MID+1.074,.649,2.251))
    b.box('upstairs',p,(.214,.043,.317))
    b.box('wood',p+X*.013+Y*.039,(.022,.033,.342))
    for j in (-1,1):
        b.box('going',p+Z*j*.079+Y*.041,(.222,.027,.022))
    p=V((MID+.64,.961,2.263))
    b.rod('iron',p+.054*Z,p+.428*Z,.008)
    b.turn('jade',p,[(.153,.033),(.151,.044),(.05,.103),(.031,.128)],14)
    b.turn('cream_sign',p,[(.005,-.064),(.041,-.05),(.055,-.012),(.046,.031),(.02,.06)],11)
    for f in (-1,1):
        b.rod('tin',p+X*.091*f+Z*.058,p+X*.063*f-Z*.059,.006)
    b.finish()
    # Tiny pale shapes alternately edge-on or visible in silhouette.
    for j in range(7):
        b=Batch('Millers')
        deep=j>3
        c='newsprint' if j%3 else 'silk'
        q=V(b.world((MID+.566,TURN-1.36,2.161)) if deep else (R-.754,6.083,2.358))
        b.rod('wood',q-.015*X,q+.014*X,.004,5)
        for f in (-1,1):
            b.add(c,[q,q-X*.017,q+X*.015+Y*.014*f+.021*Z,q+Y*.024*f+.011*Z],[(0,1,3,2)])
        ob=b.finish(q)
        phase=U(0,tau)
        for f in range(-2,125,2):
            t=f*(.138+j*.012)+phase
            ob.location=q+V((.166*sin(t)+.041*sin(3.23*t),.135*cos(t),.093*sin(2.31*t)+.088*cos(.45*t)))
            ob.rotation_euler.z=t
            ob.rotation_euler.x=sin(t*2.27)
            ob.scale.z=.21+.79*abs(sin(f*1.72+phase))
            for key in ('location','rotation_euler','scale'):ob.keyframe_insert(key,frame=f)

# A little black cat perched inside the cross-lit return, listening to
# the street. The narrow sill carries the paws and base of the tail.
COLORS.update({'fur':(.031,.024,.023),'stripe':(.075,.054,.043),'bib':(.464,.368,.251)})
def listener():
    rng.seed(SEED+500)
    p=V((6.066,.217,1.008))
    b=Batch('Watcher',0)
    def loft(batch,c,root,rings,n=12):
        pts=[]
        for x,y,z,r,s in rings:
            for j in range(n):
                a=tau*j/n
                pts.append(root+V((x+r*cos(a),y+s*sin(a),z)))
        batch.add(c,pts,[tuple(reversed(range(n)))]+[(k+j,k+(j+1)%n,k+(j+1)%n+n,k+j+n) for k in range(0,len(pts)-n,n) for j in range(n)]+[tuple(range(len(pts)-n,len(pts)))])
    # Rounded lumbar rise tapering to a narrow high shoulder.
    loft(b,'fur',p,[(0,-.016,0,.063,.092),(0,-.018,.032,.077,.102),
                     (0,-.016,.084,.076,.102),(0,.003,.148,.068,.089),
                     (0,.036,.221,.058,.079),(0,.058,.263,.058,.064),
                     (0,.077,.31,.046,.046),(0,.088,.326,.042,.035)],14)
    for i in (-1,1):
        x=i*.045
        loft(b,'fur',p,[(x,-.018,.002,.036,.077),(x,-.03,.041,.043,.081),
                         (x,-.012,.079,.047,.075),(x,.006,.114,.041,.057),(x,.003,.145,.012,.023)],10)
        loft(b,'fur',p,[(x,.092,.013,.014,.016),(x,.084,.065,.017,.019),
                         (x,.073,.128,.022,.024),(x,.069,.184,.025,.031),
                         (.88*x,.057,.229,.023,.036),(.73*x,.054,.261,.021,.025)],9)
        loft(b,'bib' if i<0 else 'stripe',p,[(x,.104,0,.019,.032),(x,.104,.014,.023,.032),(x,.089,.032,.014,.017)],9)
    loft(b,'bib',p,[(-.023,.111,.202,.01,.009),(-.014,.115,.243,.024,.013),
                     (-.009,.119,.281,.031,.009),(-.004,.111,.31,.038,.016)],9)
    ob=b.finish()
    ob.data.polygons.foreach_set('use_smooth',[True]*len(ob.data.polygons))
    # Ears interrupt the silhouette and turn with the muzzle. The head
    # rotates about the poll, leaving the neck inside the chest volume.
    b=Batch('Cat_profile',0)
    root=p+V((0,.082,.302))
    loft(b,'fur',root,[(0,.012,-.009,.039,.042),(0,.011,.014,.063,.061),
                       (0,.007,.045,.078,.071),(0,.001,.074,.071,.065),
                       (0,-.004,.097,.053,.047),(0,-.003,.107,.031,.03)],15)
    loft(b,'stripe',root,[(0,.047,.006,.022,.02),(0,.072,.018,.033,.021),(0,.069,.042,.028,.027),(0,.054,.057,.026,.021)],10)
    b.rod('tar',root+Y*.091+Z*.038,root+Y*.099+Z*.039,.009,4)
    for i in (-1,1):
        q=root+X*(i*.044)
        loft(b,'fur',q,[(0,-.007,.077,.031,.034),(.004*i,-.009,.099,.026,.024),
                         (.017*i,-.014,.141,.012,.014),(.022*i,-.013,.16,.003,.003)],8)
        b.add('oxide',[q+V((-.018,.013,.098)),q+V((.019,.012,.096)),q+V((.018*i,-.001,.151))],[(0,1,2)])
        eye=root+V((i*.038,.062,.058))
        b.rod('brass',eye,eye+.007*Y,.008,9)
        b.rod('newsprint',eye+.007*Y,eye+.009*Y,.004,6)
        b.rod('tar',eye+.009*Y,eye+.011*Y,.002,6)
        for j in range(3):
            q=root+V((i*.025,.083,.024+.004*j))
            b.rod('lime',q,q+V((i*.041,.003,.011*j-.016)),.00086,3,.00024)
    ob=b.finish(root)
    for frame,yaw,pitch,tilt in ((1,.281,-.16,0),(19,.325,-.139,.014),(26,.436,-.081,.062),
                           (32,1.189,.024,.024),(46,1.214,.048,-.054),(55,1.133,.037,-.032),
                           (68,1.191,.018,.013),(73,1.012,-.063,0),(80,.163,-.131,.032),
                           (94,.096,-.183,.032),(102,.199,-.275,.079),(120,.238,-.19,.036)):
        ob.rotation_euler=(pitch,tilt,yaw*1.173)
        ob.keyframe_insert('rotation_euler',frame=frame)
    ob.animation_data.action.name='LANE_Eavesdropper'
    ob.data.polygons.foreach_set('use_smooth',[True]*len(ob.data.polygons))
    b=Batch('Tip',0)
    for i in range(15):
        t=i/15
        q=p+V((-.063-.145*sin(min(t*5.12,1.58))+.024*t,-.077-.021*sin(t*4)-.068*t,.069-.338*t*t))
        if i:b.rod('stripe' if i%4==0 else 'fur',prev,q,.021-t*.008,7)
        prev=q
    b.finish()
    b=Batch('Tail',0)
    start=q
    for i in range(10):
        t=(i+1)*.1
        d=q+V((-.003,.016*(t-.67),-.011+.004*t))
        b.rod('stripe' if i in (2,6) else 'fur',q,d,.014-.006*t,8,.013-.007*t)
        q=d
    ob=b.finish(start)
    for f in range(0,125,4):
        ob.rotation_euler.x=.131*sin(f*.109)+.567*math.exp(-((f-36)/7)**2)-.397*math.exp(-((f-91)/5)**2)
        ob.keyframe_insert('rotation_euler',frame=f)

def bills_and_fuses(side):
    # Camera-facing ends of the patched service piers. Irregular bills
    # overlap their neighbours. The low one has been shredded by rain.
    rng.seed(SEED+357+side)
    b=Batch('Service_patches',side)
    for i,u in enumerate(((2.679,5.462,11.617),(2.344,7.523,13.717))[side]):
        p=V((u,.269,(1.933,1.896 if not side else 1.174,1.949)[i]))
        b.box('wood' if i else 'iron',p,(.077,.247,.57),-.029)
        for f in (-1,1):
            b.box('rust',p-Y*.124+Z*.2*f,(.061,.264,.036))
            b.rod('brass',p+Y*.094+Z*.24*f-X*.038,p+Y*.094+Z*.24*f-X*.057,.013,6)
        for j in range(2):
            q=p-X*(.041+.01*j)+Z*(j-.5)*.197+Y*U(-.015,.013)
            ink='red' if j else 'ink'
            col0=('pink','milk','egg','linen','rose','lime')[(2*i+j+side)%6]
            width=.087 if j else .069
            steps=17
            verts=[]
            for k in range(steps):
                t=2*k/(steps-1)-1
                edge=q+Y*width*t+Z*(t*.012*(-1)**i)
                verts.extend((edge+Z*.132,edge-.098*Z,edge-Z*U(.107,.189)-X*U(.001,.022)))
            b.add(col0,verts,
                  [(k,k+3,k+4,k+1) for k in range(0,3*(steps-1)) if k%3!=2])
            for k in range(6):
                t=q+Z*(.091-k*.034)-X*.002
                b.box(ink if not k else 'slate',t,(.003,width*U(.961,1.64),.027 if not k else .006))
            b.rod('wine',q-X*.003+Y*.038-Z*.081,q-X*.006+Y*.038-Z*.081,.016,9)
        if i==2:continue
        # Lime wet patch below the cable cleats.
        verts=[]
        for k in range(28):
            a=tau*k/28
            verts.append((u+U(.078,.177)*cos(a),.022,1.953+U(.21,.344)*sin(a)))
        b.add('lime' if i else 'grey',verts,[tuple(range(28))])
        for k in range(21):
            q=V((u+U(-.115,.12),U(.022,.028),U(1.831,2.011)))
            b.add(pick(('lime','milk','moss','slate')),[q,q+X*.021,q+X*.015-Z*U(.23,.48)],[(0,1,2)])
        q=V((u+.067,.264,2.534))
        b.box('slate',q,(.181,.234,.248))
        b.box('patina',q-.092*X,(.014,.216,.217))
        b.box('iron',q-.101*X+.033*Z,(.016,.163,.082))
        b.box('milk',q-.111*X+.033*Z,(.01,.126,.045))
        for k in range(5):
            b.box('tar',q-.119*X+.033*Z+Y*(k-2)*.024,(.011,.016,.03))
        b.box('wine',q-.107*X-.064*Z,(.022,.107,.042))
        for k in (-1,1):
            r=q+Y*.073*k
            flex(b,'tar',[r+.079*Z,r+Z*.501,r-Y*.153+Z*.326,r-Y*.17+Z*.872],.008,8,5)
            b.rod('tin',r,r-Y*.241,.019)
        for k in range(6):
            q=V((u+.156+.011*sin(k*2),.136,.472+.39*k))
            b.box('ironbite',q-.064*Y,(.061,.166,.031))
            b.rod('zinc',q,q+.032*Y,.012,6)
            if k:b.rod('tar',prev,q,.014)
            prev=q
    b.finish()

def offerings():
    # Sheltered alcove for incense and tea at the base of the door jamb.
    # Tiny shaded red votives pick out the scuffed lower step.
    rng.seed(SEED+830)
    b=Batch('Incense',1)
    p=V((9.857,.235,.002))
    b.box('slate',p+Z*.059,(.264,.354,.116),-.038)
    b.box('going',p+Z*.109,(.299,.362,.044))
    b.box('oxide',p+.088*X+.321*Z,(.077,.307,.411))
    b.box('cherry',p+.044*X+.325*Z,(.013,.265,.374))
    for i in (-1,1):
        b.box('cedar',p+.145*Y*i+.296*Z,(.189,.024,.361))
        for k in range(5):
            b.box('silk',p+.036*X+.091*Y*i+Z*(.246+.051*k),(.011,.031,.023))
        q=p-X*.077+Y*.109*i+Z*.131
        b.turn('red',q,[(.037,0),(.041,.008),(.039,.033),(.031,.038)],10)
        b.turn('nectar',q,[(.031,.032),(.039,.048),(.031,.094),(.025,.099)],10)
        b.turn('cream_sign',q,[(.008,.099),(.011,.112),(.001,.14)],7)
    for j in range(3):
        b.box(('cedar','oxide','wood')[j],p+Z*(.502+.033*j),(.285-.043*j,.363-.042*j,.037))
    q=p-X*.043+.131*Z
    b.turn('brass',q,[(.037,0),(.059,.042),(.043,.073),(.049,.081),(.003,.081)],11)
    for j in range(5):
        r=q+.078*Z+Y*U(-.018,.016)
        t=r+Y*U(-.071,.071)+Z*U(.108,.181)
        b.rod('reed',r,t,.003,4)
        b.rod('paper',t,t+.012*Z,.004,4)
    b.finish()
