"""Local paper and transfer printing. Original stroke drawings in millimetres.
Masks are built once, packed in the blend and mapped with UVs on the bending skins.
"""
import bpy
import numpy as np
from math import sin,cos,pi
from random import Random

DRAW_SEED=2758
N_STIPPLES=155
RECORD_TIMES=(0,2,5,7,10,12,15,18)
TENSION_N=('0.36','.47','.52','.49','.51','.52','.53','.53')
PAPER_RES=10  # texels/mm

# Compact engraved capitals and numerals. Paths run from lower left.
SANS={
    'A':'003960/1555','B':'00094968665404/044463614000','C':'6759290702205062',
    'D':'00093967624000','E':'69090060/0444','F':'000969/0444','G':'67591907022050626434',
    'H':'0009/0464/6069','I':'0929/1910/0020','J':'096962501002',
    'K':'0900/0369/2460','L':'090060','M':'0009346960','N':'00096069',
    'O':'205062675919070220','P':'00094968655404','Q':'205062675919070220/3160',
    'R':'00094968655404/3460','S':'6759290715446361501002','T':'0969/3930',
    'U':'090220506269','V':'093069','W':'0910345069','X':'0960/0069','Y':'093469/3430',
    'Z':'09690060','0':'205062675919070220/0267','1':'072920/0040','2':'0719596865040060',
    '3':'096934546361501002','4':'50590363','5':'690905456361501002',
    '6':'5859190702205062543504','7':'096910','8':'2907152464675929/24646250100224',
    '9':'1020506768592907154565','/':'0069','-':'0565','+':'0565/3832',
    '.':'0011',':':'0112/0617','|':'0900',' ':''
}
# A second, loose hand. Explicit strokes with baselines, pen lifts and descenders.
HAND={
 '0':[[(.49,.89),(.37,1.06),(.12,.88),(-.05,.27),(.07,-.03),(.32,.02),(.54,.46),(.54,.87),(.4,1)]],
 '1':[[(-.04,.71),(.28,1.01),(.26,.62),(.19,-.05)]],
 '2':[[(-.03,.63),(.08,.94),(.46,1.08),(.56,.83),(.29,.46),(-.06,.02),(.09,0),(.44,.14),(.65,.1)]],
 '3':[[(-.1,.84),(.36,1.09),(.57,.93),(.47,.72),(.17,.5),(.49,.6),(.62,.38),(.42,.1),(.14,-.04),(-.01,.04)]],
 '4':[[(.25,1.05),(.07,.65),(-.05,.32),(.13,.29),(.72,.39)],[(.5,.83),(.4,-.1)]],
 '5':[[(.61,1.08),(.08,.99),(.015,.48),(.45,.67),(.6,.39),(.43,.11),(.09,-.06),(-.06,.04)]],
 '6':[[(.52,1.06),(.24,.86),(.01,.32),(.04,.04),(.24,-.03),(.51,.12),(.51,.43),(.36,.56),(.01,.34)]],
 '7':[[(-.06,.79),(-.04,.94),(.7,1.03),(.31,.48),(.13,-.05)],[(.13,.47),(.56,.53)]],
 '8':[[(.39,1.03),(.08,.93),(.07,.71),(.54,.29),(.43,.03),(.04,-.04),(-.04,.13),(.16,.4),(.56,.83),(.43,1.05),(.25,1.01)]],
 '9':[[(.53,.86),(.37,1.08),(.09,.95),(-.05,.67),(.03,.47),(.32,.5),(.56,.87),(.46,.33),(.25,-.12)]],
 'A':[[(-.07,-.03),(.33,1.04),(.43,1.04),(.64,-.02)],[(.02,.33),(.63,.4)]],
 'B':[[(.05,-.07),(.02,1)],[(-.11,.94),(.54,1.09),(.66,.8),(.29,.56),(.06,.52),(.62,.58),(.63,.21),(.18,-.07),(-.06,.05)]],
 'P':[[(.02,1.05),(.01,-.12)],[(-.15,.85),(.35,1.15),(.67,.93),(.62,.64),(.11,.41)]],
 'T':[[(-.1,.93),(.92,1.05)],[(.35,.96),(.29,-.07)]],
 'R':[[(.11,1.05),(.02,.0)],[(-.12,.91),(.49,1.09),(.65,.85),(.47,.59),(.06,.42),(.68,-.01)]],
 'H':[[(-.03,1.04),(.01,.02)],[(.65,1),(.64,-.03)],[(-.12,.43),(.75,.58)]],
 'N':[[(0,0),(.06,1.05),(.24,.55),(.64,-.06),(.7,1.12)]],
 'a':[[(.46,.35),(.28,.65),(-.03,.28),(.03,.01),(.27,.08),(.45,.62),(.42,.13),(.63,.07)]],
 'c':[[(.51,.42),(.4,.67),(.03,.44),(-.01,.04),(.27,-.03),(.51,.13)]],
 'd':[[(.42,.45),(.25,.59),(-.02,.32),(.02,-.02),(.39,.12),(.47,1.2),(.42,.24),(.55,-.02)]],
 'e':[[(-.11,.24),(.32,.31),(.45,.49),(.21,.64),(-.03,.37),(.02,.1),(.2,-.04),(.54,.17)]],
 'f':[[(.52,.88),(.37,1.13),(.13,.91),(.16,-.52),(-.07,-.24),(.16,.35)],[(-.08,.48),(.49,.55)]],
 'g':[[(.44,.4),(.23,.67),(-.04,.29),(.02,0),(.38,.1),(.47,.63),(.39,-.32),(.2,-.51),(-.12,-.43)]],
 'h':[[(.03,1.05),(.03,.01),(.22,.52),(.43,.62),(.46,.13),(.64,.05)]],
 'i':[[(.09,.59),(.09,.1),(.21,.05)],[(.1,.86),(.12,.93)]],
 'k':[[(.02,1.06),(.02,0)],[(.48,.6),(.07,.31),(.21,.25),(.55,0)]],
 'l':[[(.01,.2),(.23,.84),(.15,1.08),(-.01,.79),(.04,.05),(.28,.11)]],
 'm':[[(-.02,.63),(.04,-.02),(.13,.44),(.38,.66),(.38,.02),(.53,.56),(.82,.62),(.81,.11),(.97,.01)]],
 'n':[[(.02,.62),(.04,.01),(.13,.41),(.44,.68),(.48,.17),(.59,.01)]],
 'o':[[(.36,.56),(.14,.56),(-.05,.3),(.09,-.02),(.41,.07),(.5,.49),(.28,.62)]],
 'p':[[(.02,.55),(.02,-.41)],[(0,.33),(.25,.62),(.54,.52),(.43,.16),(.03,.01)]],
 'r':[[(-.02,.56),(.04,0),(.11,.42),(.41,.65),(.5,.51)]],
 's':[[(.51,.5),(.41,.65),(.03,.47),(.02,.3),(.41,.21),(.31,.03),(-.04,.01)]],
 't':[[(.15,.92),(.14,.27),(.15,.01),(.47,.09)],[(-.09,.55),(.47,.61)]],
 'u':[[(0,.65),(.02,.04),(.16,-.03),(.39,.25),(.49,.7),(.43,.11),(.64,.04)]],
 'v':[[(0,.62),(.18,-.02),(.51,.67)]],
 'w':[[(0,.67),(.15,-.02),(.43,.58),(.53,-.03),(.85,.61)]],
 'y':[[(-.02,.61),(.03,.04),(.24,.01),(.52,.55),(.33,-.41),(-.11,-.48)]],
 'z':[[(.01,.5),(.51,.61),(-.02,.03),(.53,.04)]],
 '?':[[(-.03,.79),(.31,1.16),(.62,.91),(.53,.7),(.22,.49),(.22,.31)],[(.2,.01),(.21,.1)]],
 '+':[[(-.01,.43),(.61,.52)],[(.28,.19),(.32,.83)]],
 '-':[[(-.02,.37),(.58,.46)]],
 '.':[[(.02,.01),(.04,.075)]],
 '/':[[(-.03,-.14),(.5,1.16)]],
 ' ':[]}

def soften(pts,times=1):
    for _ in range(times):
        q=[pts[0]]
        for a,b in zip(pts,pts[1:]):
            q.extend([(.72*a[0]+.28*b[0],.72*a[1]+.28*b[1]),(.28*a[0]+.72*b[0],.28*a[1]+.72*b[1])])
        pts=q+[pts[-1]]
    return pts

class Print:
    def __init__(self,w,h,r,bg):
        self.w,self.h,self.r=w,h,r
        self.a=np.empty((round(h*r),round(w*r),4),dtype='f')
        self.a[:]=(*bg,255)
        self.rng=Random(DRAW_SEED)
    def xy(self,x,y):
        return (x+self.w*.5)*self.r,(y+self.h*.5)*self.r
    def rect(self,x,y,w,h,c):
        i,j=self.xy(x,y)
        self.a[round(j):round(j+h*self.r),round(i):round(i+w*self.r),:3]=c
    def stroke(self,pts,c,width,opacity=1,jitter=False):
        d=self.r*width*.5
        r=self.rng.uniform
        for k,(a,b) in enumerate(zip(pts,pts[1:])):
            x,y=self.xy(*a)
            X,Y=self.xy(*b)
            rad=d*(r(.73,1.25)*(.95+.19*sin(2.7*k+a[0]*.28+a[1]*.9)) if jitter else 1)
            i=max(0,int(min(x,X)-rad-1));l=int(max(x,X)+rad+2)
            j=max(0,int(min(y,Y)-rad-1));t=int(max(y,Y)+rad+2)
            if l<=i or t<=j:continue
            paper=self.a[j:t,i:l,:3]
            dx,dy=X-x,Y-y
            sx=np.arange(paper.shape[1],dtype='f')+i-x
            sy=np.arange(paper.shape[0],dtype='f')[:,None]+j-y
            proj=np.clip((sx*dx+sy*dy)/max(.0001,dx*dx+dy*dy),0.,1.)
            m=np.clip(rad+.53-np.sqrt((sx-dx*proj)**2+(sy-dy*proj)**2),0,1)*opacity
            paper+=(np.asarray(c,'f')-paper)*m[:,:,None]
    def type(self,x,z,s,h,c,width=.12,spacing=.25):
        for ch in s:
            a=SANS[ch].split('/')
            maxx=.38
            for seg in a:
                pts=[(int(u)/9,int(v)/9) for u,v in zip(seg[::2],seg[1::2])]
                if pts:maxx=max(maxx,max(q[0] for q in pts))
                self.stroke([(x+u*h,z+v*h) for u,v in pts],c,width*h)
            x+=h*(maxx+spacing)
    def write(self,x,z,s,h,c=(38,53,76),width=.086,tilt=.04,slant=.16):
        u=self.rng.uniform
        l=x
        for ch in s:
            sz=h*u(.855,1.15)
            shift=u(-.076,.061)*h
            k=slant+u(-.16,.16)
            aspect=u(.85,1.12)
            adv={' ': .46,'1':.53,'.':.32,'i':.32,'l':.33,'m':1.02,'T':.93}.get(ch,.665 if ch.islower() else .79)
            for path in HAND[ch]:
                pts=[]
                for a,b in path:
                    xpos=x+sz*(a*aspect+b*k+u(-.048,.048))
                    pts.append((xpos,z+shift+sz*(b+u(-.022,.022))+(xpos-l)*tilt))
                self.stroke(soften(pts),c,h*width*u(.9,1.34),u(.81,.997),True)
            x+=adv*h*aspect*u(.89,1.07)
        return x
    def pack(self,name,material,texture=0.):
        a=self.a
        if texture:
            rng=np.random.default_rng(DRAW_SEED)
            a[:,:,:3]+=rng.standard_normal((*a.shape[:2],1),dtype='f')*texture
        im=bpy.data.images.new('LOG_'+name,width=a.shape[1],height=a.shape[0],alpha=False)
        im.pixels.foreach_set(np.clip(a*(1/255.),0.,1.).ravel())
        im.update()
        im.pack()
        t=material.node_tree
        n=t.nodes.new('ShaderNodeTexImage')
        n.name='LOG_'+name
        n.image=im
        n.location=(-550,500)
        n.extension='EXTEND'
        t.links.new(n.outputs[0],t.nodes.get('Principled BSDF').inputs['Base Color'])

def record(m):
    p=Print(146,197,PAPER_RES,(225,218,195))
    blue=(21,39,71)
    pencil=(72,81,95)
    red=(157,52,28)
    die=(56,95,98)
    faint=(126,150,138)
    u=p.rng.uniform
    # a stock numbered watch form with the same frame for whichever shift
    p.rect(-59,83,25,7,die)
    p.type(-56.5,85.1,'TERN',3,(222,224,198),.154,.57)
    p.type(-29,85,'FLIGHT RECORD',2.95,die,.126,.27)
    p.type(23,85,'LEAF',2,die,.118)
    p.type(36,84.8,'047',3.1,red,.142)
    for j in range(32):
        p.rect(49+.5*j,84,.1*p.rng.choice([1,2,2,3,4]),p.rng.choice([4,4.4]),die)
    p.rect(-59,80,124,.52,die)
    p.rect(-59,79.2,124,.21,die)
    for j in range(20):
        p.rect(-59,71-8*j,124,.206,(145,167,161))
        p.rect(-59,71-8*j,1.4,.36,die)
    for x in [-55,-31,-2,30,65]: p.rect(x,-81,.16,160,faint)
    p.rect(-59,-84.3,124,.29,die)
    p.type(-50,-90,'INITIALS',1.67,die,.14,.3)
    p.type(19,-90,'CONTINUED ON',1.67,die,.12,.35)
    p.rect(43,-90.5,21,.17,faint)
    # Written after payout started. The controller is 1.0 m out at T zero.
    p.write(-51,64,'P',9.25,blue,.094)
    p.write(-43.,64.3,'0',9.25,blue,.094)
    p.write(-35.,64.8,'1',9.25,blue,.094)
    p.write(-23.3,64.2,'out',7.5,blue,.078,.067)
    p.stroke([(-53,61.1),(-46,61.6),(-29,62.5),(-23,62.5)],blue,.53,.87,True)
    p.stroke([(-51,60),(-44,61),(-29,61.7)],blue,.23,.8)
    p.write(-51,48,'T + s',5.3,pencil)
    p.write(-26,48,'m',5.35,pencil)
    p.write(2,48,'N',4.8,pencil)
    for j,k in enumerate(RECORD_TIMES):
        z=39-8*j+u(-.23,.57)
        p.write(-50+u(-1.,1.),z,'T+'+str(k).rjust(2,'0'),5.05,blue,.09,u(-.012,.083))
        x=-24+u(-1.,1.)
        p.write(x,z,('5.0' if j==3 else '%.1f'%(1+k*.4))+(' m' if j in (0,5) else ''),5.14,blue,.094,u(-.031,.065))
        p.write(3+u(-1.,.85),z,TENSION_N[j],4.64,pencil,.09,u(-.014,.08))
        if j==3:
            p.stroke([(x-1,z+.42),(x+3,z+5.45),(x+10,z+.9),(x+8,z+4.64),(x+2,z-.3),(x+9,z+2.8),(x-1,z+2.6),(x+10,z+3.85)],blue,.51,.91,True)
            p.write(-12,z,'3.8',4.52,blue,.095,.15)
    # Patient and imperfect stippling. A faint construction circle is still visible.
    center=(41.5,56.8)
    def arc(r,a):
        return (center[0]+r*cos(a),center[1]+.85*r*sin(a)+.11*r*cos(a))
    p.stroke([arc(15.7,i*pi/39) for i in range(81)],pencil,.24,.57,True)
    p.stroke([(17.,52),(32,54.4),(49,56.4),(65,60.1)],pencil,.24,.64)
    p.stroke([(41,54.3),(41.8,61.1)],pencil,.32,.86)
    p.stroke([(38.8,57.5),(45.1,57.9)],pencil,.32,.76)
    for _ in range(N_STIPPLES):
        a=u(-.13,3.37) if _<95 else u(1.72,3.58)
        x,z=arc(p.rng.gauss(16.45,1.3),a)
        p.stroke([(x,z),(x+u(-.14,.15),z+u(-.13,.18))],blue,u(.28,.91),u(.53,1.))
    p.stroke([(51,64),(58,68),(62.5,72.2)],red,.42,.96)
    p.stroke([(52,66.3),(51,64),(54.1,64)],red,.39,.94)
    p.write(49,36,'A/B',4.8,blue)
    p.write(37,15,'check',4.6,red,.097,.055)
    p.stroke([(37,14.5),(55,15.4)],red,.38,.8)
    p.stroke([(33.7,20),(33,0.6),(35,-.1),(23,-1)],red,.34,.87)
    p.stroke([(25,0),(23,-1),(25,-2)],red,.38,.87)
    p.stroke([(-17+11.42*cos(i*.19),1.57+4.45*sin(i*.19)+.95*cos(.19*i)) for i in range(38)],red,.46,.9,True)
    p.write(-47,-34.7,'phase drift',5.7,blue,.074,.041)
    p.stroke([(-5,-32),(10,-31.6)],blue,.41,.83)
    p.stroke([(7.8,-30.4),(10,-31.6),(7.2,-33.1)],blue,.46,.87)
    p.write(15,-33,'0.02',5.52,blue,.076,.05)
    # A second pass in graphite. Small tick marks note the telemetry samples
    # taken on the same watch, with a wet pen dragged along one edge.
    for x,z in [(-55,40),(-56,32),(-54,16),(-55,.15)]:
        p.stroke([(x-1,z+1.3),(x,z-.3),(x+2.6,z+3.8)],red,.39,.75,True)
    p.write(-49,-49,'60 /',4.81,pencil,.07,-.022)
    p.write(-35,-49,'5.6',4.45,pencil,.082,.019)
    p.stroke([(-37,-46),(-22,-47.3),(-31,-45),(-26,-48)],pencil,.41,.87,True)
    p.write(-23,-48.5,'5.8',4.73,pencil,.087,.046)
    p.stroke([(-14,-46.1),(-11,-46.1)],pencil,.35,.78,True)
    p.stroke([(-14,-47.4),(-10.3,-47.3)],pencil,.37,.78,True)
    p.write(-9,-48.7,'10.3',4.92,pencil,.084,.057)
    # The edge of a check note turns up the margin, away from the taped strip.
    p.write(25,-41,'hold',5.72,red,.081,.218,.08)
    p.stroke(soften([(43,-37.2),(49.6,-33.7),(52,-28.4),(51.3,-21.1),(49.2,-16.9)]),red,.45,.84,True)
    p.stroke([(48.4,-21.2),(49.2,-16.9),(52.9,-19.3)],red,.41,.85,True)
    for j in range(18):
        x=u(31,37)
        z=u(-39,-35.5)
        p.stroke([(x,z),(x+u(1,6),z+u(.35,1.8))],red,u(.15,.58),u(.04,.16),True)
    # Pencil sketch of the peak and recovery in the N column.
    p.stroke([(-49,-54.1),(-49.6,-73.2),(-2,-72.8)],pencil,.27,.81,True)
    p.stroke(soften([(-49,-70),(-46,-67),(-43,-61),(-40,-58),(-38,-56),
                     (-36,-60.4),(-33,-63),(-31,-62.2),(-27,-59.4),
                     (-22,-58.6),(-17,-59.2),(-12,-56.9),(-5,-57.4)]),blue,.44,.95,True)
    for j in range(1,6):
        x=-49+j*8.3+u(-.7,.21)
        p.stroke([(x,-72),(x-.31,-74.1)],pencil,.28,.86,True)
    p.write(-55,-57,'N',3.4,pencil)
    p.write(-5,-78,'s',3.75,pencil)
    p.write(-44,-80,'0.50',3.8,pencil,.076,.06)
    p.stroke([(-44,-79.6),(-33,-77.7),(-38,-77),(-32,-79)],blue,.37,.88,True)
    p.write(-29,-79,'0.52',4.1,blue,.089,.08)
    p.write(-35,-92,'RH',5.02,pencil,.07,.158,.35)
    # Pressure marks, ink rubs and a few inclusions in the paper. Ink has
    # transferred under the heel of a hand at the last correction.
    for j in range(24):
        x=u(-31,-12)
        z=u(15,18.25)
        p.stroke([(x,z),(x+u(1,3),z-u(.01,.71))],pencil,u(.11,.49),u(.035,.158))
    for j in range(62):
        x=u(-58,71);z=u(-97,94)
        p.stroke([(x,z),(x+u(-1.03,1.21),z+u(-.61,.93))],(99,76,33),u(.09,.22),u(.08,.38))
    # Rubbed margin and pulp, matt at the punched edge, brighter in the fold.
    shape=p.a.shape[:2]
    z,x=np.indices(shape,dtype='f')
    x=x/PAPER_RES-73
    z=z/PAPER_RES-98.5
    prng=np.random.default_rng(DRAW_SEED+5)
    def field(k):
        # Soft random field at physical pitch, with no tiling on the leaf.
        g=prng.standard_normal((shape[0]//k+2,shape[1]//k+2),dtype='f')
        iy,ix=(np.arange(n)//k for n in shape)
        fy,fx=((np.arange(n)%k/k).astype('f') for n in shape)
        gx=g[:,ix]*(1-fx)+g[:,ix+1]*fx
        return gx[iy,:]*(1-fy[:,None])+gx[iy+1,:]*fy[:,None]
    mottling=field(7)*3.95+field(37)*3.04+field(165)*2.16
    edge=np.minimum(98.5-abs(z),73-abs(x))
    thumb=np.exp(-((x-68)**2/86+(z+56)**2/223))
    crease=np.exp(-((x+z-151)/1.76)**2)
    stain=(np.exp(-edge/3.8)*.61+thumb*.84+.46*np.exp(-((x+66)/7)**2)
           +np.exp(-((x-45.)**2/17+(z+72.)**2/33))*.21+crease*.52)
    # The old curl catches little flecks of pigment where the tip rubbed.
    stain*=np.clip(1+.33*field(11)+.35*field(51),.15,1.8)
    # Greasy finger trails. The broken ridges only transfer near the
    # outer heel of the print, where the thumb bears down on the edge.
    fuzz=field(6)*.19+field(28)*.31
    for cx,cz,ang,w,h in [(63,-77,.42,8,12),(70,-19,-.6,7,15)]:
        a=((x-cx)*cos(ang)+(z-cz)*sin(ang))/w
        b=((z-cz)*cos(ang)-(x-cx)*sin(ang))/h
        r=np.sqrt((a+.16*np.sin(b*3))**2+b*b)
        ridges=(np.cos(79*r+fuzz*4)+1.)*.5
        stain+=np.maximum(0,.94+fuzz)*np.exp(-r*r*1.3)*(.82+.62*ridges)
    # A partial contact line from a bead once pressed between the leaves.
    dx=x-8; dz=z+71
    theta=np.arctan2(dz,dx)
    d=np.hypot(dx,dz*1.156)-17.8-.44*np.sin(5*theta)-.21*np.cos(13*theta)-.19*fuzz
    dry=np.clip(.73+fuzz+.67*np.sin(theta*3)+.27*np.cos(theta*11),0.,1.)
    dry*=np.exp(-(d/.42)**2)+.37*np.exp(-((d+.86)/1.05)**2)+.11*(d<0)
    p.a[:,:,:3]-=dry[:,:,None]*np.asarray([37,60,79],dtype='f')
    p.a[:,:,:3]+=mottling[:,:,None]-stain[:,:,None]*np.asarray([28.,36.,52.],dtype='f')
    for j in range(33):
        a=u(2.7,5.1); R=u(16.3,21.6)
        i,k=8+R*cos(a),-71+.86*R*sin(a)
        p.stroke([(i,k),(i+.13,k+.04)],(116,56,20),u(.11,.91),u(.15,.57))
    # Scored hinge in the dog ear, ink reduced at the crushed fibres.
    for x0,z0,x1,z1 in [(46.1,98.4,73,69.3),(51,98.4,71,76.7),(53,-98,73,-69)]:
        p.stroke([(x0,z0),(x0*.63+x1*.37,z0*.63+z1*.37+.41),(x1,z1)],(94,63,36),.41,.28,True)
        p.stroke([(x0,z0+.52),(x1,z1+.62)],(254,247,218),.42,.5,True)
    # Small particles remain embedded in the torn pulp along the punch.
    for _ in range(134):
        a=u(0,6.28)
        i=-66+3.5*cos(a);k=-77+p.rng.randrange(16)*11+4.1*sin(a)
        p.stroke([(i,k),(i+u(-.8,.7),k+u(-.57,.6))],(96,75,45),u(.15,.68),u(.12,.42))
    p.pack('Watch 047',m,6.2)

def stock_uv(ob,uvs):
    me=ob.data
    if not me.uv_layers: me.uv_layers.new(name='LOG_Die')
    idx=np.empty(len(me.loops),'i')
    me.loops.foreach_get('vertex_index',idx)
    me.uv_layers.active.data.foreach_set('uv',np.asarray(uvs,'f')[idx].ravel())
