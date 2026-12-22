"""Metre-scale stock for STALL. The generated mask records use, independently
of the much finer shader fibres. No external map or render-time Python.
"""
import math
import random
from math import sin, cos, pi, tau, exp
import bpy
import numpy as np
import base as B
import shared as S

SEED=29864
NICKS=21
JOINTS=(-.370,-.211,-.071,.086)
REAR=((.022,.018,.004),(.102,.012,.006),(.233,.011,.003),(.289,.007,.002),
      (.308,.01,.0047),(.411,.012,.0025),(.467,.008,.004))
CHECKS=57
CUTS=227
CHATTER=13
CUP_MARKS=13
PORE_CLUSTERS=41
PORES_PER_CLUSTER=48
SPILLS=32
DENTS=458
# Nonlinear UV map favours the narrow patch in focus at 4K.
WIDTH,HEIGHT=6144,2560
LIM=(B.SILL_RECT[0]-.01,B.SILL_RECT[1]+.01,B.SILL_RECT[2]-.01,B.SILL_RECT[3]+.01)
NEAR=(-.035,.485)
MAG=.535

def cut_edge(ob):
    """Work directly on the existing shared sill and retain a level bearing surface.
    Sweep the chipped profile along X. The forward lip bears the big cuts.
    """
    rng=random.Random(SEED)
    w,d,h=(q*.5 for q in B.SILL_SIZE)
    nicks=[]
    xs=set(np.linspace(-w+.004,w-.004,382).tolist())
    for i in range(NICKS):
        x=rng.uniform(-w+.059,w-.059)
        width=rng.uniform(.007,.043)
        depth=rng.uniform(.002,.009)
        nicks.append((x,width,depth,rng.uniform(-.64,.64)))
        xs.update(x+k*width/7 for k in range(-8,9))
    for x,width,depth in REAR:
        xs.update(x+k*width/8 for k in range(-8,9))
    for j in (-1,1):
        for x in (w,w-.0005,w-.0015,w-.0026): xs.add(j*x)
    v,f=[],[]
    for i,x in enumerate(sorted(xs)):
        # Faded bullnose on the customer edge, smaller round on the house side
        t=max(0,(abs(x)-w+.004)*250)
        bevel=.004*(1-math.sqrt(max(0,1-t*t)))
        waver=.0007*sin(12*x)+.00037*sin(47*x+.5)+.00025*sin(81*x)
        edge=-d+.00035+waver
        r=.0087-.0025*t+.00083*sin(9*x+.4)+.00064*sin(38*x)+.00038*sin(95*x)
        path=[(-d+.033,h),(-d+.026,h),(-d+.018,h)]
        for j in range(10):
            a=pi*j/18
            path.append((edge+r-r*sin(a),h-r+r*cos(a)))
        path.extend([(edge,h-.023),(edge,.005),(edge,-.019)])
        for j in range(6):
            a=pi*j/10
            path.append((edge+.006-.006*cos(a),-h+.006-.006*sin(a)))
        path.extend([(d-.011,-h),(d-.003,-h),(d,-h+.003),(d,h-.006)])
        for j in range(1,6):
            a=pi*j/10
            path.append((d-.006+.006*cos(a),h-.006+.006*sin(a)))
        # The house edge gets banged by pans. Preserve the lip and the
        # bearing plane while losing small pieces of the top radius.
        for j in range(25,31):
            py,pz=path[j]
            fall=sin(pi*(j-25)/6)**.91
            q=.00051*cos(91*x)+.00026*sin(332*x)
            for cx,hw,amt in REAR:
                dx=(x-cx)/hw
                if abs(dx)<1:
                    q+=amt*(1-abs(dx))**.58*(.77+.24*sin(2167*x))
            path[j]=(py-fall*q,pz-fall*q*.91)
        path.append((d-.018,h))
        # Five unequal edge-glued planks on the original continuous slab.
        # Shallow bevels with a dirty V bottom, grimed and chipped in the map.
        for k,u in enumerate(reversed(JOINTS)):
            mid=u-B.SILL_POS[1]+.00011*cos(27*x+k)+.000055*sin(193*x+7*k)
            spread=.00085+.00022*sin(18*x+k)+.000117*sin(47*x-3*k)
            path.extend([(mid+spread+.00078,h),(mid+spread*.69,h-.00016),
                         (mid,h-.00167),(mid-spread*.61,h-.00025),(mid-spread-.00069,h)])
        m=len(path)
        for j,(y,z) in enumerate(path):
            if j in range(1,15):
                for cx,hw,amt,skew in nicks:
                    q=(x-cx+(z-h)*skew)/hw
                    if abs(q)>1: continue
                    rough=1+.12*sin(q*19+cx*13)+.077*sin(q*55+z*91)
                    damage=amt*rough*(1-abs(q))**.72*max(0,1-abs(j-7)/7)**.85
                    z-=damage*min(1,(14-j)/6)
                    y+=damage*min(1,(j-1)/7)
            v.append((x,y*(1-bevel/d),z*(1-bevel/h)))
        if i:
            for j in range(m):
                a=i*m+j
                b=i*m+(j+1)%m
                f.append((a-m,b-m,b,a))
    f.extend([tuple(reversed(range(m))),tuple(range(len(v)-m,len(v)))])
    ob.modifiers.clear()
    me=ob.data
    me.clear_geometry()
    me.from_pydata(v,[],f)
    me.update()
    me.polygons.foreach_set('use_smooth',[True]*(len(f)-2)+[False]*2)

class Wear:
    """R = rubbed light/dark, G = roughness change, B = damage depth.
    Channels are biased at 0.5 and packed as data. Stamp only a tight
    bounding rectangle around each cut, not a full image per operation.
    """
    def __init__(self):
        self.buffer=np.full((HEIGHT,WIDTH,4),.5,'f')
        self.buffer[:,:,3]=1
        xmin,xmax,ymin,ymax=LIM
        u=(np.arange(WIDTH,dtype='f')+.5)/WIDTH
        x=np.array([xmin,*NEAR,xmax])
        self.x=np.interp(u,(x-xmin)*(1-MAG)/(xmax-xmin)+np.array([0,0,MAG,MAG]),x).astype('f')
        self.y=(np.arange(HEIGHT,dtype='f')+.5)*(ymax-ymin)/HEIGHT+ymin
        self.rng=random.Random(SEED+12)
    def rect(self,x,y,w,h):
        a,b=self.x.searchsorted([x-w,x+w])
        c,d=self.y.searchsorted([y-h,y+h])
        return self.x[None,a:b]-x,self.y[c:d,None]-y,self.buffer[c:d,a:b]
    def line(self,x,y,angle,l,w,light,rough,relief,bow=0,breaks=.12):
        ca,sa=cos(angle),sin(angle)
        rx,ry,img=self.rect(x,y,l*.53*abs(ca)+w*3+abs(bow),l*.53*abs(sa)+w*3+abs(bow))
        if not img.size: return
        s=2*(ca*rx+sa*ry)/l
        t=-sa*rx+ca*ry+bow*(1-s*s)
        seed=x*782+y*987
        q=t/w+(.113 if l>.01 else .027)*np.sin(s*14+seed)+.036*np.cos(s*61)
        fade=np.maximum(0,1-s*s)**.55
        # Sharp incision flanked by compressed lighter fibres.
        k=np.maximum(0,1-np.abs(q)/(.18+fade))
        grain=np.clip(1+breaks*(np.sin(s*28+seed)+np.sin(s*7+seed)+np.sin(s*86)),0,1)
        k*=fade*grain
        lip=np.maximum(0,1-np.abs(q-.23-fade)*2.4)*fade*grain
        img[:,:,0]+=light*k+.38*abs(light)*lip
        img[:,:,1]+=rough*k+.035*lip
        img[:,:,2]+=relief*k+.19*abs(relief)*lip
    def ring(self,x,y,r,width,angle,span,k):
        dx,dy,b=self.rect(x,y,r+5*width,r+5*width)
        a=np.arctan2(dy,dx)
        rad=np.sqrt(dx**2+dy**2)
        v=angle+x*36
        wrinkle=.14*np.sin(13*a+v)+.035*np.cos(37*a)+.065*np.sin(25*a+v)+.14*np.cos(6*a)
        q=(rad-r)/width+wrinkle
        mask=np.clip((span*.5-np.abs((a-angle+pi)%tau-pi))*9,0,1)
        mask*=np.clip(.69+.26*np.sin(6*a+v)+.21*np.cos(15*a)+.17*np.sin(31*a)+.36*np.sin(3*a-v),0,1)
        mask*=k
        core=np.exp(-1.38*q**2)*mask
        bloom=np.exp(-.112*q**2)*mask
        edge=np.exp(-12*(q-1.2)**2)*mask
        b[:,:,0]+=(-.178*core-.07*bloom+.096*edge)
        b[:,:,1]+=(.166*core+.063*bloom-.08*edge)
        b[:,:,2]+=(-.073*core+.073*edge)
    def blot(self,x,y,rx,ry,k):
        dx,dy,b=self.rect(x,y,rx*1.53,ry*1.53)
        a=np.arctan2(dy,dx)
        q=np.sqrt((dx/rx)**2+(dy/ry)**2)+.11*np.sin(a*4+x*221)+.06*np.cos(7*a)+.044*np.sin(a*13+11*x)+.018*np.cos(a*29)
        stain=.5+.5*np.tanh((.88-q)*8)
        ring=np.exp(-61*(1-q)**2)
        b[:,:,0]-=k*(.11*stain+.156*ring)
        b[:,:,1]-=k*(.18*stain-.041*ring)
        b[:,:,2]-=k*(.031*stain-.068*ring)
    def tack(self,x,y,r):
        # Two very old tacks were removed along with a batten. Bruised fibres
        # and dilute iron stain remain. Intentionally inconspicuous at 1K.
        dx,dy,b=self.rect(x,y,r*8,r*6)
        a=np.arctan2(dy,dx)
        d=np.sqrt((dx*dx*.84+dy*dy*1.08))/r
        d*=1+.102*np.sin(a*4)+.057*np.cos(9*a)+.08*np.cos(6*a+x*91)
        dark=.5+.5*np.tanh((.89-d)*11)
        bare=np.exp(-8*(d-1.16)**2)
        stain=np.exp(-.153*d*d)
        b[:,:,0]+=(-.405*dark+.19*bare-.14*stain)
        b[:,:,1]+=.16*dark+.069*bare
        b[:,:,2]+=-.42*dark+.169*bare-.054*stain
        for j in range(9):
            self.line(x+self.rng.gauss(0,.0027),y+self.rng.gauss(0,.0011),self.rng.uniform(-.09,.09),
                      self.rng.uniform(.004,.017),self.rng.uniform(.00021,.00048),
                      self.rng.uniform(-.207,.137),.052,-.118,.00021,.33)

    def eye(self,x,y,rx,ry):
        # End-grain at a knot, compressed annuli, darker and much less absorbent
        # at the core. Desaturate towards the pith with pin-sharp fissures.
        dx,dy,b=self.rect(x,y,rx*3.4,ry*3.4)
        yy=dy+dx*.103
        a=np.arctan2(yy/ry,dx/rx)
        d=np.sqrt((dx/rx)**2+(yy/ry)**2)
        warp=.82*np.sin(a*4)+.58*np.cos(8*a)+.11*np.sin(13*a)
        d=d*(1+.054*warp)+.019*np.cos(8*d+warp*.31)+.015*np.sin(16*d+warp*2.)
        rings=.73*np.cos(d*24)+.26*np.cos(d*41+.8)+.19*np.sin(104*d+warp)
        f=np.exp(-.62*d*d)
        edge=np.exp(-73*(d-.918)**2)
        centre=np.exp(-6*d*d)
        b[:,:,0]+=f*(.178*rings-.116)-edge*.195-.19*centre
        b[:,:,1]+=f*(.121*rings+.031)+edge*.093
        b[:,:,2]+=f*(.043*rings-.032)-edge*.087-.16*centre
        self.line(x+rx*.12,y-.00023,-.11,rx*2.4,ry*.101,-.416,.171,-.372,-.0001)
        self.line(x+rx*.88,y-.00084,-.023,rx*4.1,ry*.053,-.317,.131,-.311,.00037)
        for j in range(16):
            self.line(x+self.rng.gauss(0,rx*1.35),y+self.rng.gauss(0,ry),self.rng.uniform(-.225,.134),
                      self.rng.uniform(.0016,.013),self.rng.uniform(.00016,.00041),
                      self.rng.uniform(-.142,.168),.053,-.128,.00027,.38)

    def worn_patch(self,x,y,w,h,phase,level):
        """Scouring wear going across the grain. Interrupted light-catching lips
        of old greasy marks; no extra drops or surface sitting above the pass."""
        dx,dy,b=self.rect(x,y,w*1.51,h*1.82)
        u,v=dx/w,dy/h
        slant=.151*np.sin(phase*9)
        noise=0
        for j,(freq,weight) in enumerate(((6,.134),(11,.078),(24,.058),(64,.034),(102,.017),(189,.011))):
            noise+=weight*np.sin((v*.99+u*.31)*freq+phase*5+j*23)*np.cos((u*1.33-v*.145)*freq-phase*2)
        d=np.sqrt(u*u+(v+slant*u+.25*u**2)**2)+noise+.049*np.sin(27*v+5*u)
        edge=np.exp(-((d-1.01)*39)**2)
        inside=level*(.5-.5*np.tanh(24*(d-.994)))
        edge*=level
        b[:,:,0]+=(-.092*inside+.034*edge+.13*noise*inside)
        b[:,:,1]+=(-.151*inside-.097*edge+.45*noise*inside)
        b[:,:,2]+=(-.021*inside+.061*edge+.052*inside*noise)

    def wear_details(self):
        for x,y,r in [(.031,-.041,.00182),(.041,-.0417,.00127),(.305,.032,.00145),(.316,.0324,.00137),
                      (-.419,-.214,.002),(.533,-.411,.00287),(-.941,-.457,.0019),(1.083,-.398,.002)]:
            self.tack(x,y,r)
        for x,y,rx,ry in [(.374,-.036,.0095,.0072),(.289,.164,.0078,.0036),(.026,-.247,.0095,.0057),
                          (-.473,-.382,.032,.016),(-.651,.134,.018,.009),(1.227,-.412,.026,.011)]:
            self.eye(x,y,rx,ry)
        for x,y,w,h in [(.347,.117,.077,.026),(.384,-.106,.062,.023),(.357,-.232,.066,.016),
                         (.018,-.088,.078,.033),(.269,-.344,.052,.026),(.075,-.307,.087,.021),
                         (-.616,-.29,.137,.092),(.569,-.091,.126,.074),(-.93,-.415,.092,.035)]:
            self.worn_patch(x,y,w,h,self.rng.random(),.42 if x==.347 else .79)
        # Dense but local bands of fine, offset open pores.
        for j in range(PORE_CLUSTERS):
            x=self.rng.uniform(-.031,.472)
            y=self.rng.uniform(-.353,.205)
            for k in range(PORES_PER_CLUSTER):
                a=self.rng.gauss(x,.034)
                b=self.rng.gauss(y,.0041)+(a-x)*.026
                self.line(a,b,self.rng.uniform(-.065,.093),self.rng.uniform(.0017,.0084),
                          self.rng.uniform(.000167,.000426),self.rng.uniform(-.137,.063),
                          self.rng.uniform(-.062,.156),self.rng.uniform(-.187,-.049),0,.28)

    def service(self):
        """Staining runs with the long pores except where the flat of a blade
        takes out a divot, or a bowl foot slides across the grain. Each mark
        changes colour, gloss and height at the same location."""
        rng=random.Random(SEED+121)
        U,G=rng.uniform,rng.gauss
        # The wet working front has lost most of its lacquer in crescent swipes.
        for x,y,w,h in [(.307,-.192,.055,.012),(.329,-.269,.022,.009),(.077,-.31,.041,.018),
                         (.324,.079,.089,.029),(.278,-.057,.029,.011),(.089,-.129,.062,.016)]:
            self.worn_patch(x,y,w,h,rng.random(),1.063)
            for i in range(28):
                self.line(G(x,w*.67),G(y,h*.58),U(-.16,.11),U(.003,.021),
                    U(.00021,.0006),U(-.06,.095),U(-.24,-.09),U(-.04,.09),.00023,.34)
        # Worn edge of a foot ring and partial, slightly displaced impressions.
        for x,y,r,a,span,k in [(.378,.073,.035,4.9,4.5,1.24),(.246,-.119,.031,.49,2.4,.87),
                                 (.069,-.266,.027,2.72,1.93,1.04),(.343,-.262,.031,-1.62,2.35,1.21)]:
            self.ring(x,y,r,.0015,a,span,k)
            self.ring(x+.0018,y-.0006,r-.0016,.00067,a+.15,span*.71,k*.68)
            for i in range(38):
                t=G(a,span*.21)
                q=G(r,.0024)
                size=U(.00033,.0019)
                self.blot(x+q*cos(t),y+q*sin(t),size,size*U(.59,1.1),U(.32,.87))
        # Marks gather in groups where a prep board used to stand.
        for x,y,a,n in [(.341,-.207,1.02,19),(.338,-.228,-.74,13),(.295,-.003,-.83,22),
                        (.076,-.253,.71,22),(.422,.10,-1.14,16),(.295,-.348,-.3,9),
                        (.248,-.149,.48,8),(.066,-.13,-.51,18)]:
            for i in range(n):
                X,Y=G(x,.013),G(y,.015)
                L=U(.014,.063)
                angle=G(a,.13)
                w=U(.00014,.00037)
                p=U(-.0012,.001)
                self.line(X,Y,angle,L,w,U(-.106,-.034),U(.013,.058),-.112,p,.42)
                self.line(X+w*sin(angle)*1.45,Y-w*cos(angle)*1.45,angle,L*.98,
                         w*.65,U(.034,.128),U(-.07,.058),.059,p,.47)
        # Thin ray flecks skip down strips of the split grain, with exposed
        # cellulose on the torn side. Metres here, local frequency in mm.
        for i in range(105):
            x,y=U(.02,.448),U(-.359,.185)
            s=U(-.047,.054)
            for j in range(29):
                X=G(x,.021)
                Y=G(y,.0026)+s*(X-x)+.00073*sin(91*X+46*y)
                self.line(X,Y,G(s,.036),U(.0013,.011),U(.000187,.00051),
                     U(-.222,.113),U(-.127,.158),U(-.27,-.092),.000092,.28)
        # Bruising of the socket around a driven peg and a keyed shake.
        self.ring(.332,.132,.0075,.00083,1.92,tau,1.87)
        self.ring(.332,.132,.0087,.00154,3.15,4.96,1.32)
        self.blot(.401,-.038,.012,.022,.67)
        # Hair-thin, branching checks fed by the knot and darker work edge.
        for x,y,ang,L,w in [(.39,-.037,-.041,.16,.00163),(.32,-.239,.019,.082,.00082),
                            (.321,.132,.018,.29,.00103),(.077,-.179,-.026,.123,.00087),
                            (.064,-.335,.025,.097,.0012),(.329,-.309,-.063,.03,.00058)]:
            self.line(x,y,ang,L,w*3,-.108,.12,-.087,.0003,.12)
            for k in range(7):
                dx=U(-.35,.35)*L
                self.line(x+dx,y+dx*ang+G(0,w*1.43),ang+G(0,.041),L*U(.12,.64),
                          w*U(.26,.67),U(-.354,.225),.11,-.32,U(-.001,.001),.21)
            self.line(x,y,ang,L,w*.56,-.419,.231,-.451,.00054,.073)

    def joint_dirt(self):
        rng=random.Random(SEED+123)
        U,G=rng.uniform,rng.gauss
        for y in JOINTS:
            dx,dy,b=self.rect(0,y,1.57,.011)
            w=dy+.00009*np.sin(149*dx+y*74)
            side=np.exp(-((abs(w)-.00131)/.00074)**2)
            muck=np.exp(-((w/.00096)**2))
            b[:,:,0]+=.108*side-.33*muck-.067*np.exp(-((w/.004)**2))
            b[:,:,1]+=.17*muck-.078*side
            b[:,:,2]-=.117*muck
            for i in range(86):
                x=U(-.067,.489) if i<51 else U(-1.538,1.539)
                self.line(x,G(y,.0013),U(-.057,.063),U(.002,.037),U(.00025,.00101),
                    U(-.21,.234),U(-.127,.159),U(-.26,-.06),U(-.0005,.0007),.27)
        dx,dy,b=self.rect(0,.2,1.566,.031)
        q=np.exp(-((dy+.003*np.sin(48*dx)+.002*np.cos(dx*71))/.015)**2)
        b[:,:,0]-=.16*q
        b[:,:,1]+=.118*q
        # The bowl slides over a dull hand-wide track with crisscrossing
        # traces. Deeper rings preserve the wood stain for many services.
        for i in range(53):
            self.line(G(.189,.102),U(-.404,-.053),rng.choice([-1,1])*U(.18,.522),
                     U(.026,.098),U(.00019,.00058),U(-.125,.124),.09,-.116,U(-.003,.003),.37)
        for x,y,r,a,span in [(.318,-.078,.057,2.72,4.87),(.349,-.093,.063,1.37,3.17),
                             (.083,-.201,.068,3.49,4.78),(.28,-.303,.057,1.22,3.13),
                             (.259,.087,.061,-.41,5.91),(.431,.037,.064,-2.48,5.31)]:
            self.ring(x,y,r,U(.0011,.0022),a,span,U(.35,.69))
        # Old, dry soy freckles embedded in a dull brown tide.
        for x,y in [(.318,-.135),(.33,-.141),(.347,-.187),(.238,.076),(.097,-.297)]:
            r=U(.0011,.0031)
            self.blot(x,y,r,r*.82,1.58)
            for j in range(6):
                r=U(.00033,.00106)
                self.blot(G(x,.004),G(y,.0034),r,r*.9,U(.56,1.06))
        for x,y in [(.342,-.206),(.292,.029)]:
            self.blot(x,y,.017,.011,.77)

    def imprint(self):
        R=self.rng
        U=R.uniform
        for i in range(CUP_MARKS):
            points=[(.361,-.141,.038),(.035,-.142,.039),(.249,-.053,.032),(.461,.092,.032),
                    (.344,-.286,.029),(-.11,-.227,.044),(-.461,-.317,.055),(-.845,-.08,.084)]
            x,y,r=points[i] if i<len(points) else (U(-1.31,1.32),U(-.38,.05),U(.031,.087))
            angle=U(0,tau)
            self.ring(x,y,r,U(.00087,.0024),angle,U(3.9,6.45),U(.54,.8))
            self.ring(x+.0021,y-.001,r*.943,.00066,angle+.57,U(.65,2.9),U(.38,.82))
        for i in range(SPILLS):
            x,y=(U(-.04,.489),U(-.34,.136)) if i<10 else (U(-1.48,1.48),U(-.458,.125))
            r=U(.005,.031)
            self.blot(x,y,r*1.32,r*.86,U(.31,.76))
            for j in range(6):
                d=U(.00093,.0044)
                self.blot(x+R.gauss(0,r*1.4),y+R.gauss(0,r*.94),d*1.16,d*.88,U(.26,.69))
        for i in range(CHECKS):
            pts=[(.37,-.037,.182),(.058,-.213,.127),(.184,.089,.284),(.301,-.301,.082)]
            x,y,l=pts[i] if i<len(pts) else (U(-1.48,1.48),U(-.52,.186),U(.038,.224))
            a=U(-.047,.043)
            self.line(x,y,a,l,U(.00031,.0011),U(-.37,-.19),.131,-.313,U(-.0032,.0029),.16)
            for j in range(5):
                self.line(x+U(-.39,.39)*l,y+U(-.0026,.0025),a+U(-.027,.027),U(.19,.63)*l,
                          U(.00024,.00065),U(-.127,.174),U(-.06,.12),-.126,U(-.001,.001),.33)
        # Knife trails collect in fans about the left and right work areas.
        for i in range(CUTS):
            if i%17==0:
                centres=[(.302,-.124),(.105,-.266),(.406,.051),(.017,-.022),(.348,-.255),(.196,.133)]
                x,y=centres[i//17] if i//17<len(centres) else (U(-1.35,1.38),U(-.399,.117))
                a=U(-1.23,1.34)
            self.line(R.gauss(x,.043),R.gauss(y,.025),a+R.gauss(0,.217),
                      U(.009,.089),U(.000156,.000453),U(-.097,.132),U(.01,.068),U(-.156,-.033),U(-.0018,.0018),.19)
        # Scalloped hand-plane chatter and bruises.
        for i in range(CHATTER):
            x,y=[(.322,-.09),(.064,-.208),(.4,.014)][i] if i<3 else (U(-1.3,1.3),U(-.48,.16))
            angle=U(1.02,1.67)
            for j in range(R.randint(9,22)):
                x+=U(.001,.004)
                self.line(x,y+U(-.003,.003),angle+U(-.12,.12),U(.002,.012),U(.00016,.00043),
                          U(-.092,.094),U(-.018,.042),U(-.082,-.029),.00019,.23)
        for i in range(DENTS):
            x,y=(U(-.045,.51),U(-.335,.189)) if i<225 else (U(-1.474,1.48),U(-.49,.172))
            self.line(x,y,U(-.53,.53),U(.0013,.0045),U(.00029,.0012),U(-.177,.081),
                      U(-.041,.162),U(-.163,-.083),.0001,.04)
        self.wear_details()
        self.service()
        self.joint_dirt()
        im=bpy.data.images.new('STALL_counter impressions',WIDTH,HEIGHT,alpha=False,float_buffer=False)
        im.colorspace_settings.name='Non-Color'
        np.clip(self.buffer,0,1,out=self.buffer)
        im.pixels.foreach_set(self.buffer.ravel())
        im.update()
        im.pack()
        return im

def wear_channels(T):
    n=T.node('TexImage')
    n.image=Wear().imprint()
    n.interpolation='Linear'
    n.extension='EXTEND'
    xmin,xmax,ymin,ymax=LIM
    x,y,z=T.components(T.geo)
    u=T.add(T.remap(x,xmin,xmax,0,1-MAG),T.remap(x,*NEAR,0,MAG))
    v=T.remap(y,ymin,ymax)
    uv=T.node('CombineXYZ')
    T.link(u,uv.inputs[0])
    T.link(v,uv.inputs[1])
    T.link(uv.outputs[0],n.inputs[0])
    return [T.add(o,-128/255.) for o in T.components(n.outputs[0])]

def timber(T):
    add,mul,remap,noise,scale=T.add,T.mul,T.remap,T.noise,T.scale
    light,dry,cut=wear_channels(T)
    pos=T.geo
    x,y,z=T.components(pos)
    # Two scales of deviation in the long fibres. A buried branch bends the grain
    # around a small tight eye above the spoon.
    center=(.374,-.036,B.SILL_Z-.003)
    knot=T.dist(pos,center,(.058,.029,.026))
    bend=remap(knot,.15,2.35,.87,0)
    delta=scale(pos,center,'SUBTRACT')
    v=T.node('VectorMath')
    v.operation='SCALE'
    T.link(delta,v.inputs[0])
    T.link(mul(bend,bend),v.inputs['Scale'])
    uv=scale(pos,v.outputs[0],'SUBTRACT')
    # Offset the cut plane through the log, never the physical marks.
    board=[remap(y,q-.00031,q+.00031) for q in JOINTS]
    for gate,delta in zip(board,[(.31,-.24,.06),(-.17,.08,-.21),(-.14,.16,.15),(.15,.29,-.081)]):
        uv=scale(uv,scale(gate,delta),'ADD')
    coarse=noise(scale(uv,(1,2.5,1)),4,2,.5,True)
    uv=scale(uv,scale(coarse,(.046,.035,.03)),'ADD')
    curl=noise(scale(uv,(.47,2,1)),23,3,.54,True)
    uv=scale(uv,scale(curl,(.0075,.0043,.0041)),'ADD')
    # Flat cut tea wood: growth, finer vessels in spring bands, dark open rays.
    a,b,c=T.components(uv)
    slow=noise(scale(uv,(.19,1.7,2.5)),24,3,.61)
    wave=add(mul(b,694),mul(slow,1.76))
    s=T.node('Math')
    s.operation='SINE'
    T.link(wave,s.inputs[0])
    annual=remap(s.outputs[0],.44,.97)
    vein=noise(scale(uv,(.074,1,1)),187,2,.58)
    ray=noise(scale(uv,(.138,1.,1.)),605,2,.62)
    micro=noise(scale(uv,(.31,1.,1.)),1125,1)
    pits=remap(ray,.428,.289)
    vessel=mul(remap(vein,.49,.69),pits)
    # Finer short pores in the light growth; break up the smooth denoised sweep.
    pores=noise(scale(uv,(.306,.97,1.)),542,2,.61)
    freckles=remap(pores,.361,.195)
    # Adjacent parts of the same cut can be quite different after years of use.
    worn=noise(scale(pos,(.55,1.3,1)),11,6,.61)
    wear=remap(worn,.23,.78,-.132,.133)
    grain=add(add(mul(.28,slow),mul(.241,vein)),add(mul(.29,ray),mul(.284,micro)))
    grain=add(grain,add(wear,mul(-.103,annual)))
    grain=add(grain,add(mul(-.129,pits),mul(-.163,vessel)))
    # Hand polish at the working centre evens out the roughest part of the growth.
    polish=remap(add(vein,mul(.86,worn)),.792,1.165)
    grain=add(mul(grain,add(1,mul(-.24,polish))),mul(.112,polish))
    grain=add(grain,mul(freckles,-.143))
    grain=add(grain,add(mul(1.31,light),mul(-.051,remap(knot,.406,.094))))
    # Faded edge margin where bowls are pulled over.
    slide=remap(y,-.426,-.522)
    track=remap(add(T.dist(pos,(.18,-.35,B.SILL_Z),(.191,.45,.105)),mul(.51,worn)),.81,1.36,1.,0.)
    grain=add(grain,add(mul(slide,.066),mul(track,.066)))
    ramp=T.node('ValToRGB')
    T.link(grain,ramp.inputs[0])
    ramp.color_ramp.interpolation='EASE'
    data=[(.074,'#281B16'),(.254,'#4C2F1F'),(.411,'#70422B'),(.493,S.TEA),(.596,'#AC774D'),(.814,'#BB956C'),(.972,'#CFB790')]
    stops=ramp.color_ramp.elements
    stops.remove(stops[1])
    for i,(pt,hex_s) in enumerate(data):
        e=stops.new(pt) if i else stops[0]
        e.position=pt
        e.color=(*S.linear(hex_s),1.)
    # Fibres lifted by water bleach and lose their original saturation.
    fibre=noise(scale(uv,(.56,1.23,1)),1370,1,.55)
    fleck=remap(add(add(fibre,mul(-.42,vein)),mul(.43,dry)),.399,.579,0,.57)
    body=T.mix(fleck,ramp.outputs[0],S.linear('#B69570'))
    # Alternating wiped and soaked patches. Avoid a polished mirror under the steam.
    wipe=noise(scale(pos,(.91,2.1,1.)),22,5,.65)
    damp=remap(add(add(wipe,mul(-.96,dry)),mul(.167,vein)),.512,.694)
    back=T.dist(pos,B.WISP_BACK,(.26,.163,.23))
    shade=remap(add(back,mul(.6,worn)),1.405,.473)
    wet=mul(damp,add(1,mul(-.92,shade)))
    value=add(add(.923,mul(-.38,wet)),mul(-.64,shade))
    tint=T.node('HueSaturation')
    T.link(body,tint.inputs['Color'])
    tonality,hue=1.075,.503
    for gate,lightshift,h in zip(board,[-.137,.157,-.154,-.078],[.007,-.011,-.008,.014]):
        tonality=add(tonality,mul(gate,lightshift))
        hue=add(hue,mul(gate,h))
    T.link(mul(value,tonality),tint.inputs['Value'])
    T.link(hue,tint.inputs['Hue'])
    T.link(add(.714,mul(-.11,track)),tint.inputs['Saturation'])
    T.out('Base Color',tint.outputs[0])
    # Deeper vessels stay rough where the narrow ridges have worn smooth.
    pore_mask=add(add(mul(.29,pits),mul(.44,freckles)),mul(.27,micro))
    glint=remap(add(add(wet,mul(-1.12,dry)),mul(-.96,pore_mask)),-.084,1.13)
    rough=add(add(.523,mul(-.279,glint)),add(mul(.124,shade),mul(.11,pore_mask)))
    rough=add(rough,add(mul(1.08,dry),remap(ray,.278,.756,-.146,.132)))
    rough=add(rough,mul(.073,track))
    T.out('Roughness',remap(rough,.156,.806,.156,.806))
    T.out('Coat Weight',remap(glint,.234,.866,.012,.559))
    T.out('Coat Roughness',remap(glint,.27,.87,.37,.114))
    T.p.inputs['Coat IOR'].default_value=1.37
    T.out('Specular IOR Level',remap(glint,.13,.915,.184,.418))
    # Keep the outer film smoother than the timber below.
    relief=add(mul(.41,slow),add(mul(.23,vein),mul(-.087,annual)))
    ground=T.bump(relief,.00134,.71)
    track=T.bump(cut,.00147,.83,ground)
    med=add(add(mul(.21,ray),mul(.127,micro)),add(mul(-.112,pits),mul(-.17,vessel)))
    # Vary the degree of levelling under the wiped film.
    tooth=remap(add(wipe,mul(-.84,dry)),.36,.729,1.12,.26)
    T.out('Normal',T.bump(add(mul(med,tooth),mul(freckles,-.198)),.000914,.693,track))
    film=T.bump(add(mul(.26,ray),mul(.12,fibre)),.00038,.52,track)
    T.out('Coat Normal',film)

def finish(sill,Surface):
    cut_edge(sill)
    timber(Surface(sill.data.materials[0]))
