"""Screen printed festival enamels. Paths in millimetres, +y up.
Rasterised in memory and packed in the file. Nothing is loaded from disk."""
import numpy as np
import random, math
from math import sin,cos,pi,tau

SEED=61852
SIZE=2560
SPAN=256
SCALE=SIZE/SPAN
GHOSTS=32
SCOURS=194
FRECKLES=276
GLAZE='eee1c4'
INK='452b29'
OXIDE='922c1c'
PAPRIKA='d53c1e'
FIRE='ee5228'
SUN='ff923d'
STRAW='ffe7a3'
TEA='ffecc3'
WHITE='fff4d7'
DEEP='164a49'
GREEN='207367'
JADE='41957a'
MIST='80b4a0'
BLUE='295d70'
GOLD='d18b30'

def rgb(c):return np.array(list(bytes.fromhex(c)),'f')/255

def spline(path,steps=10):
    a=np.array(path,float)
    m=np.gradient(a,axis=0)
    t=np.linspace(0.,1.,steps,endpoint=False)[:,None,None]
    r=a[None,:-1,:]+t*m[None,:-1,:]+t*t*(3*(a[1:]-a[:-1])-2*m[:-1]-m[1:])+t*t*t*(2*(a[:-1]-a[1:])+m[:-1]+m[1:])
    return np.vstack([r.transpose((1,0,2)).reshape((-1,2)),a[-1]])

class Brush:
    def __init__(self):
        self.paper=np.zeros((SIZE,SIZE,3),'f')
        self.paper[:]=rgb(GLAZE)
        self.r=random.Random(SEED)
        self.cv=lambda x,y:(x,y)
    def fill(self,points,c,alpha=1):
        x,y=self.cv(*np.transpose(points))
        xy=np.column_stack((x,y))*SCALE+SIZE/2
        # Even odd scanline fill. Work only on the sliver the mark touches.
        x0,y0=xy.T
        x1,y1=np.roll(xy,1,axis=0).T
        ix,iy=np.ceil(y0).astype(int),np.ceil(y1).astype(int)
        lo=np.minimum(ix,iy)
        hi=np.maximum(ix,iy)
        count=hi-lo
        n=count.sum()
        if n<=0:return
        row=np.arange(n)+np.repeat(lo-np.cumsum(count)+count,count)
        slope=(x1-x0)/np.where(abs(y1-y0)<1.e-7,1.,y1-y0)
        col=np.round(np.repeat(x0-y0*slope,count)+row*np.repeat(slope,count)).astype(int)
        idx=np.lexsort((col,row))
        col=np.clip(col[idx],0,SIZE)
        row=row[idx[::2]]
        left=col[::2];delta=col[1::2]-left
        cols=np.arange(delta.sum())+np.repeat(left-np.cumsum(delta)+delta,delta)
        rows=np.repeat(row,delta)
        ok=(rows>=0)&(rows<SIZE)
        rows,cols=rows[ok],cols[ok]
        if alpha==1:self.paper[rows,cols]=rgb(c)
        else:self.paper[rows,cols]=self.paper[rows,cols]*(1-alpha)+alpha*rgb(c)
    def line(self,path,w,c=INK,a=1,smooth=True):
        p=spline(path,8) if smooth else np.array(path)
        v=np.gradient(p,axis=0)
        d=np.sqrt((v*v).sum(axis=1))
        t=np.linspace(0.,1.,len(p))
        if isinstance(w,(int,float)):w=[w*.33,w*.96,w,w*.81,w*.08]
        width=np.interp(t,np.linspace(0.,1.,len(w)),w)
        width*=1+.06*np.sin(t*17+self.r.random()*6)
        norm=v[:,::-1]*[1,-1]*(.5*width/(d+.00001))[:,None]
        self.fill(np.vstack([p+norm,(p-norm)[::-1]]),c,a)
    def dot(self,x,y,r,c,a=1,aspect=1):
        t=np.arange(32)*tau/32
        self.fill(np.array([x+r*np.cos(t),y+aspect*r*np.sin(t)]).T,c,a)
    def shape(self,path,c,a=1,edge=None,w=.57):
        points=spline(path+[path[0]],10)
        self.fill(points,c,a)
        if edge:self.line(points,w,edge,smooth=False)

def fin(b,spine,trailing,base,tip,n,style):
    """Comb one curved fin from two rails. Web runs between the ray bones."""
    rr=b.r
    rays=[]
    for i in range(n+1):
        t=i/n
        arc=sin(t*pi)
        ridge=[(x*(1-t)+u*t+arc*dx,y*(1-t)+v*t+arc*dy) for (x,y),(u,v),(dx,dy) in zip(spine,trailing,base)]
        ridge[-1]=(ridge[-1][0]+rr.uniform(-.44,.44),ridge[-1][1]+rr.uniform(-.62,.62))
        rays.append(spline(ridge,12))
    pts=np.vstack([rays[0],np.array([r[-1] for r in rays]),rays[-1][::-1]])
    b.fill(pts,style[0],.93)
    b.fill(np.vstack([rays[0][:24],np.array([r[23] for r in rays]),rays[-1][23::-1]]),style[1],.52)
    for j,r in enumerate(rays):
        if j%3==0 and j<n:
            b.fill(np.vstack([r,rays[j+1][::-1]]),tip,.24)
        b.line(r,[1.17 if j==0 else .59,.86,.42,.06],style[2],rr.uniform(.74,1),False)
        if j<n:
            q=r*.54+rays[j+1]*.46
            b.line(q[7:-2],[.15,.48,.03],STRAW,.76,False)
            b.line(q[21:]+.07,[.24,.05],OXIDE,.68,False)
    b.line(rays[0],[.87,1.08,.32,.12],OXIDE,.98,False)
    b.line([r[-1] for r in rays],[.54,.25,.07],style[2],.68,False)

def carp(b,upper):
    # Hand pulled screens shift about two tenths between warm and cool inks.
    if upper:
        b.cv=lambda x,y:(70-x+.04*y-.25*np.maximum(0,x-85),36+y+21*np.sin(.026*x-.1)+.025*x+2.1*np.exp(-((x-3)/7)**2))
        red,orange,pale,outline='c93622','fc7741','ffba67','87241c'
    else:
        b.cv=lambda x,y:(x-64+.07*y+.24*np.maximum(0,x-85),-11+y-22*np.sin(.024*x)-.055*x-2.8*np.exp(-((x-3)/7)**2))
        red,orange,pale,outline='bd2f1a','ee5626','ffac48','772123'
    style=(pale,orange,red)
    # Fork, pennants and two filaments, fins curving in the current
    fin(b,[(80,4),(96,11),(111,23),(131,21)],[(82,-2),(101,1),(111,5),(117,6)],
        [(0,0),(-1,1.2),(-1,-1),(-2,-2)],FIRE,11,style)
    fin(b,[(81,-3),(97,-8),(107,-19),(126,-23)],[(82,1),(99,-.2),(107,-5),(115,-4)],
        [(0,0),(2,-1),(2,0),(1,4)],FIRE,10,style)
    b.line([(83,5),(103,21),(122,24),(134,22)],.84,red)
    b.line([(87,-4),(103,-18),(116,-24),(131,-24)],.59,outline)
    b.line([(110,0),(119,2.3),(126,6)],.65,red)
    # Spined dorsal, bright forked belly fins
    fin(b,[(22,14),(25,21),(34,29),(45,29)],[(66,4),(74,7),(75,9),(79,11)],
        [(0,1),(-3,1),(-3,-1),(-3,-2)],FIRE,16,style)
    fin(b,[(52,-9),(58,-21),(65,-25),(79,-26)],[(61,-8),(67,-12),(73,-14),(84,-17)],
        [(0,0),(-1,-1),(1,-1),(1,1)],FIRE,7,style)
    # Block in the body and an overprint down the spine.
    top=[(0,0),(3,6),(10,10.8),(22,15.9),(38,17.3),(51,15),(67,9),(79,5.7),(87,4)]
    bottom=[(87,-4),(77,-4.8),(63,-8.6),(47,-14.3),(32,-17),(19,-16.4),(9,-11.4),(4,-6),(1,-3)]
    b.shape(top+bottom,pale)
    b.shape(top+[(86,-2),(66,-3),(42,-6),(25,-7.4),(6,-5)],orange,.96)
    b.shape(top+[(87,2),(71,2.3),(46,4.4),(21,3.2),(8,2.2)],red,.97)
    b.shape([(4,-5),(16,-11),(32,-12),(55,-10),(42,-15),(25,-16.9),(12,-13)],TEA,.72)
    b.line(top,[.7,1.29,1.71,.57,.75],outline)
    b.line(bottom,[.41,.77,.73,.46,1.3],outline)
    b.line([(15,11.2),(29,14.8),(43,14.8),(59,11),(73,6)],.98,STRAW,.58)
    # Imbricated half moons. Smaller darker marks collect towards the tail.
    rr=b.r
    for col in range(12):
        x=24+col*5.1
        s=1.-.74*(col/12)**1.59
        for j in range(-3,4):
            t=(j+.5*(col%2))/3.75
            if t>.84 or t<-.81:continue
            y=15.6*t*s+.4
            u=x+1.53*t+rr.uniform(-.26,.26)
            v=y+rr.uniform(-.26,.26)
            h=2.22*s
            d=3.92*(.72+s*.28)
            pts=[(u,v-h),(u+d*.73,v-h*.73),(u+d,v),(u+d*.78,v+h*.73),(u,v+h)]
            b.shape(pts,rr.choice([pale,orange,FIRE,STRAW]),rr.uniform(.22,.57))
            b.line(pts,[.13,.49,.81,.51,.13],outline if j>=0 else red,rr.uniform(.69,.99))
            b.line([(u+.47,v-h*.57),(u+d-.68,v-.41),(u+d*.62,v+h*.64)],[.1,.65,.065],WHITE,.82)
            if j>=0 and col%3:
                b.line([(u+.18,v+h*.41),(u+d*.56,v+h*.36),(u+d-.78,v+.06)],.4,outline,.83)
    # Gill covers, cheek smears
    b.shape([(2,2),(7,7.8),(18,11.9),(23,9),(25,2),(19,-10),(10,-11),(6,-7),(1,-3)],orange,.88)
    b.shape([(11,-3),(20,1),(20,-6),(15,-10),(9,-8)],STRAW,.48)
    b.line([(17,12),(22,9),(23.7,1),(19,-8),(15,-10.4),(8,-9)],[.08,1.42,1.27,.63,.07],outline)
    b.line([(18,7),(21,2),(18.5,-4),(13.5,-7.1),(9,-6.7)],.91,STRAW)
    b.line([(17,3),(18.7,-1),(15,-4.3),(11,-4.5)],.65,red)
    b.line([(7,-3),(12,-1),(17,-2)],.8,outline)
    b.line([(15,10),(20,8),(21.7,3)],.71,pale)
    # Eye socket, double ring, coloured iris and specular glint
    for x,y,r,c in [(10,4,5,red),(10.2,4,4.38,INK),(10.25,4,3.92,WHITE),(9.75,3.95,3.08,SUN),(9.03,4,2.68,INK),(8.7,4,2.12,'202625'),(8.27,5.02,.82,WHITE),(10.45,3.1,.39,TEA)]:
        b.dot(x,y,r,c)
    b.line([(3.3,4),(7.5,9.3),(12,9.72),(16.7,7.95)],[.08,.97,1.34,.03],outline)
    b.line([(4.5,2.8),(3,1.4),(1.1,1.8)],.79,outline)
    b.dot(3.25,3.06,.64,INK)
    # Pursed mouth and trailing barbels
    b.shape([(4,1),(0,2.23),(-2.3,1.3),(-2,-.1),(1,-.7),(-1.7,-2.4),(.35,-4),(4,-3)],red,1,outline,.65)
    b.line([(-2,0),(.3,.1),(3,-.5),(6,.25)],[.8,1.1,.3],INK)
    b.line([(-1.44,1.15),(1.,1.53),(3.8,.81)],.6,TEA)
    b.line([(2,-2.7),(1,-7),(-5.6,-7.5),(-10,-4.5),(-8.5,-2),(-6,-2.6)],[1.35,.87,.66,.36,.42,.05],outline)
    b.line([(3.3,-2.6),(4.7,-11),(12,-15),(14,-19.4),(11.5,-21),(9.7,-20)],.74,red)
    b.line([(5,-2),(9,-9),(18,-14),(19,-17)],.37,OXIDE)
    # Near pectoral sweeping over the body
    fin(b,[(21,-6),(25,-17),(33,-23),(48,-22)],[(23,-4),(30,-8),(38,-10),(50,-16)],
        [(0,0),(-1,-.3),(1,-1.1),(-1,-.7)],FIRE,8,style)
    b.line([(21,-4),(23,-9),(27,-13),(38,-16)],.86,outline)
    b.line([(21,-5),(24,-15),(32,-20),(44,-21)],.94,STRAW)
    b.cv=lambda x,y:(x,y)

def weed(b,x,y,theta,length,sway,width,shade):
    # Crease catches the white ground along one side
    t=np.linspace(0,1,66)
    q=sway*np.sin(t*5.4)+.19*sway*np.sin(t*12.5)
    breadth=width*np.sin(pi*t**1.29)**.8
    u=x+t*length*cos(theta)-q*sin(theta)
    v=y+t*length*sin(theta)+q*cos(theta)
    z=np.array([u,v]).T
    off=breadth[:,None]*[-sin(theta),cos(theta)]
    b.fill(np.vstack([z+off,(z-off)[::-1]]),shade,.95)
    b.fill(np.vstack([z+.85*off,z[::-1]]),DEEP,.51)
    b.line(z-.12*off,[.17,.62,.29,.07],TEA,.9,False)
    b.line(z+off,[.27,.71,.21,.04],DEEP,.86,False)

def lotus(b,x,y,r,theta):
    b.cv=lambda a,m:(x+r*(a*cos(theta)-m*sin(theta)),y+r*(m*cos(theta)+a*sin(theta)))
    for j in range(2):
        for i in range(-3+j,4-j):
            a=i*.385
            k=13-j*4
            pts=[(0,-1),(k*.34,-2+.48*j),(k*.8,1+j),(k+1,4+j),(k*.85,4.3+j),(.48*k,5),(.19*k,3.5)]
            a=a+1.19
            p=[(u*cos(a)-v*sin(a),u*sin(a)+v*cos(a)) for u,v in pts]
            b.shape(p,('e25e51','fdb478','f4885d','fff1cb')[(i+2*j)%4],.97,'b0322c',.53)
            b.line([(0,0),p[1],p[2],p[3]],.73,'b32f27')
            b.line([(0,0),p[6],p[5],p[4]],1.14,TEA)
    b.shape([(-7,1),(-2,-3),(2,-3),(7,1),(2,.5),(-4,1)],GREEN,1,DEEP,.52)
    b.line([(-6,.71),(0,-1),(6,1)],.82,MIST)
    b.cv=lambda x,y:(x,y)

def ground(b):
    # Alternating fine broken borders, individual turned-leaf strokes
    for rad,c,w in [(114,OXIDE,.59),(112.1,GOLD,1.46),(109,DEEP,.51)]:
        for i in range(3):
            t=np.linspace(i*2*pi/3,(i+1)*2*pi/3,231)
            b.line(np.array([np.cos(t)*rad,np.sin(t)*rad]).T,[w]*2,c,.83,False)
    for j in range(16):
        a=tau*j/16+.07
        b.line([(rad*cos(a+d),rad*sin(a+d)) for rad,d in [(105,0),(103.5,.086),(105,.147),(106,.266)]],[.12,1.22,.7,.1],GREEN,.86)
        b.line([(rad*cos(a+d),rad*sin(a+d)) for rad,d in [(106,.133),(107,.21),(105,.272),(103,.32)]],[.02,.65,.8,.02],BLUE,.83)
        b.dot(105*cos(a+.36),105*sin(a+.36),.95,OXIDE,.78)
    for i,(x,y,angle,size,spread) in enumerate([(-61,-52,2.04,44,1.27),(-84,-20,1.49,38,.74),(29,-75,.98,39,1.37),(68,51,-1.6,34,.92),(-21,79,-2.5,48,1.17),(2,2,2.9,38,.91)]):
        for k in range(5):
            a=angle+(k-2)*spread*.39
            l=size*b.r.uniform(.53,1.08)
            weed(b,x,y,a,l,b.r.uniform(-4,4),b.r.uniform(1.27,3.21),b.r.choice([GREEN,JADE,MIST]))
    # Old wave motif
    for x,y,d in [(28,82,1),(-29,-71,-1),(18,10,-1),(-70,21,1),(76,-17,-1),(-2,-82,1),(-17,28,-1)]:
        for k in range(3):
            b.line([(x+d*u,y+v-k*2.37) for u,v in [(-16+k*3,2),(-4,.2),(6,4),(14-k,4.8),(20-2*k,3)]],[.11,1.1,.53,.98,.08],(DEEP,JADE,BLUE)[k],.84)
        b.dot(x-d*16,y+3,1.14,JADE)
        b.dot(x-d*18,y+5,.53,BLUE)
    b.line([(-51,51),(-48,73),(-55,72),(-58,67),(-55,65),(-52,67)],[.3,1.35,.2],GREEN)
    b.line([(80,-33),(90,-28),(85,-24),(82,-26),(84,-28)],[.1,1,.4,.2],GREEN)
    for x,y,r,d in [(4,0,.86,.14),(53,66,1.16,-.81),(-63,-56,1.41,.86),(-87,28,.81,-.67)]:
        lotus(b,x,y,r,d)
    for x,y,r in [(-81,-3,2),(-83,5,3.25),(-80,13,1.13),(83,37,1.88),(86,43,2.72),(82,48,1.12),(22,-65,2.91),(26,-59,1.23),(34,70,2.64),(29,74,1.4)]:
        b.dot(x,y,r,BLUE)
        b.dot(x-.14,y+.27,r*.78,GLAZE)
        b.dot(x-.31*r,y+.81*r,r*.35,WHITE)

def age(b):
    # Crazed dry patches and arcs left by scouring in the bottom of the tub
    r=b.r
    for i in range(GHOSTS):
        a=r.uniform(-pi,pi)
        dist=r.uniform(20,111)
        x,y=dist*cos(a),dist*sin(a)
        w=r.uniform(.98,3.99)
        b.dot(x,y,w,GLAZE,r.uniform(.13,.48),r.uniform(.32,1.74))
        for j in range(39):
            b.dot(x+r.gauss(0,w*.71),y+r.gauss(0,w*.65),r.uniform(.07,.54),GLAZE,r.uniform(.46,1.),r.uniform(.4,1.28))
    for i in range(SCOURS):
        dist=r.uniform(17,112)
        a=r.uniform(-pi,pi)
        x,y=dist*cos(a),dist*sin(a)
        end=r.uniform(3,24)
        for j in range(r.randint(1,4)):
            phi=a+pi/2+r.uniform(-.18,.18)
            q=r.uniform(.58,1.4)
            dy=r.uniform(-1,1)
            bend=r.uniform(.01,.12)
            pts=[(x+q*d*cos(phi+d*bend/end),y+dy+q*d*sin(phi+d*bend/end)) for d in [0,end*.38,end*.74,end]]
            b.line(pts,r.uniform(.115,.52),r.choice([GLAZE,GLAZE,GLAZE,'cebe9e','a89471']),r.uniform(.3,.99))
    for i in range(FRECKLES):
        a=r.uniform(-pi,pi)
        dist=r.uniform(12,114)
        x,y=dist*cos(a),dist*sin(a)
        b.dot(x,y,r.uniform(.09,.57),r.choice([OXIDE,BLUE,PAPRIKA,DEEP,GOLD,TEA]),r.uniform(.27,.8),r.uniform(.57,1.28))

def transfer():
    b=Brush()
    ground(b);carp(b,True);carp(b,False)
    age(b)
    rg=np.random.default_rng(SEED)
    out=np.ones((SIZE,SIZE,4),'f')
    # Warp screens together, register the darker pigment a fraction of a mm off
    # and lose flecks where the burnished enamel has been worn clean.
    def grain(pitch):
        g=rg.standard_normal((SIZE//pitch+3,)*2,dtype=np.float32)
        off=np.arange(SIZE,dtype='f')/pitch
        k=off.astype(int);t=off-k.astype('f')
        line=g[:,k]*(1-t)+g[:,k+1]*t
        return line[k]*(1-t[:,None])+line[k+1]*t[:,None]
    def offset():
        return np.rint(grain(8)*.81+grain(31)*1.28+grain(2)*.49).astype('i')
    x=np.clip(np.arange(SIZE)+offset(),0,SIZE-1)
    y=np.clip(np.arange(SIZE)[:,None]+offset(),0,SIZE-1)
    pic=b.paper[y,x]
    pic[:,:,0]=pic[:,:,0]*.78+b.paper[np.maximum(y-3,0),np.minimum(x+3,SIZE-1),0]*.22
    pic[:,:,2]=pic[:,:,2]*.62+b.paper[np.maximum(y-2,0),np.minimum(x+3,SIZE-1),2]*.38
    field=grain(19)*.53+grain(6)*.38+grain(3)*.36+grain(51)*.53
    wear=np.clip((field-.56)*.46+.09+np.abs(grain(2))*.069,.04,.91)
    stain=grain(81)*.017+grain(4)*.013
    out[:,:,:3]=np.clip(pic*(1-wear[:,:,None])+rgb(GLAZE)*wear[:,:,None]+stain[:,:,None],0,1)
    # Fine silt accumulated at the foot of the wall, brushed into arcs by
    # the current. Offset the low point and leave most of the fish clean.
    axis=(np.arange(SIZE,dtype='f')-SIZE/2)/SCALE
    r=np.hypot(axis[:,None],axis[None,:])
    drift=.48-.52*axis[:,None]/117+.21*axis[None,:]/117+.17*grain(91)
    shore=np.exp(-((r-99-field*3)/12)**2)
    patch=np.clip(.46*grain(37)+.34*grain(9)+.31*grain(2)+.38,0,1)
    mud=np.clip(shore*drift*(.346*patch+.337*np.maximum(0,grain(2)-.94)),0,.81)
    dest=out[:,:,:3]
    dest[:]=dest*(1-mud[:,:,None])+rgb('765336')*mud[:,:,None]
    return out

def plum_bough():
    """Worn exterior decal, three blossoms and half-open buds."""
    b=Brush()
    b.line([(-58,-13),(-39,-4),(-22,-9),(0,-3),(18,3),(34,2),(48,9)],[3.3,2.2,1.9,1.4,.4],INK)
    b.line([(-39,-4),(-33,6),(-20,10),(-12,16)],[1.65,1.25,.92,.17],INK)
    b.line([(12,1),(25,-5),(33,-14),(43,-16)],[1.33,1.12,.47,.1],OXIDE)
    b.line([(-47,-10),(-28,-13),(-13,-19),(4,-15)],[1.37,1.23,.95,.06],OXIDE)
    b.line([(28,2),(39,9),(53,11),(58,17)],[.92,.82,.65,.1],INK)
    for x,y,d,l in [(-39,-3,2.34,18),(-35,-1,1.7,13),(-26,8,.95,17),(-12,-8,-.59,14),(11,2,1.43,14),(17,2,.78,20),(31,4,.58,21),(35,-14,.17,14),(5,-4,-.45,23),(-20,-11,-2.83,16)]:
        weed(b,x,y,d,l,1.26,3.79,b.r.choice([DEEP,JADE,GREEN]))
    for i,(x,y,r) in enumerate([(-24,-5,10),(-8,11,6.3),(28,1,8.9),(5,-6,13.4),(44,11,4.4),(33,-13,3.44)]):
        for j in range(5):
            q=j*tau/5+.64*i
            b.cv=lambda u,w:(x+r*(u*cos(q)-w*sin(q)),y+r*(w*cos(q)+u*sin(q)))
            b.shape([(0,0),(.47,-.38),(.86,-.41),(.99,-.27),(.95,-.04),(1.07,.16),(.82,.43),(.49,.4)],b.r.choice(['ff7056',PAPRIKA,'f68148','ed5646']),1.,OXIDE,.101)
            b.line([(.03,.02),(.48,.24),(.82,.27)],[.053,.135,.012],STRAW)
            b.line([(.0,0),(.43,-.13),(.75,-.28)],[.176,.123,.019],OXIDE)
        b.cv=lambda u,w:(u,w)
        b.dot(x,y,r*.33,OXIDE)
        b.dot(x+.26,y+.41,r*.178,STRAW)
        for j in range(9):
            a=j*tau/9+i*.52
            u=x+cos(a)*r*.42
            v=y+sin(a)*r*.41
            b.line([(x,y),(u,v)],.37,GOLD)
            b.dot(u,v,.41+.051*r,TEA)
    for x,y,d in [(-56,2,.73),(-52,9,.51),(18,15,-.54),(25,18,-.83),(51,-4,-.92)]:
        b.line([(x,y),(x+1.88*d,y-4),(x+8*d,y-9)],[.96,1.21,.05],INK)
        b.dot(x,y,3.,OXIDE,aspect=1.33)
        b.dot(x-.29,y+.81,2.42,FIRE)
        b.dot(x-1.18,y+1.89,1.14,TEA)
    r=b.r
    for i in range(480):
        x=r.uniform(-58,58)
        y=r.uniform(-23,23)
        b.line([(x,y),(x+1.,y+.08),(x+r.uniform(1.5,6),y+r.uniform(-.66,.66))],r.uniform(.16,.65),GLAZE,r.uniform(.16,.97))
    # Scrapes and three little oxide freckles below the bough.
    for x,y,radius in [(-49,-21,3.7),(-41,-20,1.46),(55,17,2.05)]:
        for k in range(51):
            u,v=r.gauss(0,.687),r.gauss(0,.45)
            size=radius*r.uniform(.07,.49)
            b.dot(x+radius*u,y+radius*v,size,r.choice(['553629','522612','9d4c1b','6b3c2a']) if u*u+v*v<.77 else 'b8692f',r.uniform(.33,.92),.76)
    w=1280;h=640
    img=np.ones((h,w,4),'f')
    img[:,:,:3]=b.paper[(SIZE-h)//2:(SIZE+h)//2,(SIZE-w)//2:(SIZE+w)//2]
    return img
