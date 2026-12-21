"""Painted by construction history, without external assets.
Packed RGB = value in linear light, iron / mineral tint, relief in the casting.
The pixel centres project in wall metres. All runoff starts from actual geometry.
"""
import numpy as np
from math import ceil, pi, sin, cos, tau
from random import Random
import bpy
import base as B
import craft

RES_F=624
RES_R=270
SNOW_TIES=(1,5,6,8,10,13,17,19,24,27)
N_POCKS=1800
N_PATCHES=19
N_FISSURES=23
SEED=451913
clamp=lambda x: np.clip(x,0,1)
# Old hand-floated repairs and later hydraulic grout. (u,z,width/2,height/2)
PATCHES=(
    (-3.278,2.035,.166,.246),(-2.81,2.672,.245,.079),(-2.094,2.09,.104,.151),
    (-2.012,1.598,.167,.364),(-1.82,.464,.13,.126),(-1.381,2.709,.116,.162),
    (-.662,2.589,.175,.05),(-.164,2.308,.176,.113),(-.265,1.815,.054,.224),
    (-.155,.948,.114,.108),(.357,.534,.162,.153),(.929,.507,.188,.06),
    (1.542,.395,.256,.122),(2.138,1.865,.096,.219),(2.56,2.746,.244,.132),
    (3.064,.726,.121,.154),(3.132,2.527,.08,.24),
    (1.393,.686,.153,.103),(-1.828,1.226,.102,.151))
FISSURES=(
    (-3.33,2.48,-1.32,.68),(-3.38,1.147,-1.68,.71),(-2.56,2.959,-1.02,.671),
    (-2.09,.523,-1.88,.378),(-1.781,1.183,1.86,.41),(-1.599,2.459,2.18,.604),
    (-1.177,3.033,-1.915,.46),(-.4,2.46,.59,.505),(-.292,.479,1.425,.312),
    (-.015,1.86,-1.38,.662),(-.141,1.008,-1.751,.514),(-.356,2.021,-.51,.326),
    (.15,.939,-.845,.57),(.572,.17,1.104,.519),(.93,.33,.789,.319),
    (1.26,.933,-1.151,.68),(1.975,.938,-2.464,.541),(1.971,2.53,.6,.535),
    (2.176,.951,-1.154,.421),(2.71,2.76,-2.474,.476),(3.23,.688,1.611,.807),
    (3.299,2.742,-2.703,.635),(.839,2.53,1.94,.429))

class Cast:
    def __init__(self,side,layout):
        self.side=side
        self.rects,self.wounds,self.ties,self.anchors=layout
        self.rng=Random(SEED+side)
        self.np=np.random.default_rng(SEED+side)
        self.s=RES_R if side else RES_F
        start,end=B.HUT_Y if side else B.HUT_X
        self.x0=start-.02
        self.z0=B.FLOOR-.02
        self.w=ceil((end-start+.04)*self.s)
        self.h=ceil((B.WALL_TOP-self.z0+.02)*self.s)
        self.x=(np.arange(self.w,dtype='f')+.5)/self.s+self.x0
        self.z=(np.arange(self.h,dtype='f')+.5)/self.s+self.z0
        self.fill()

    def noise(self,dx,dz=None):
        """Zero mean, standard deviation about 0.68. Metres per lattice cell."""
        s=self.s; w,h=self.w,self.h
        x=np.arange(w,dtype='f')/(s*dx)+self.rng.random()
        z=np.arange(h,dtype='f')/(s*(dz or dx))+self.rng.random()
        a=x.astype(np.int32); b=z.astype(np.int32)
        u=(x-a).astype('f'); v=(z-b).astype('f')[:,None]
        u=u*u*(3.-2.*u);v=v*v*(3.-2.*v)
        v0=self.np.standard_normal((b.max()+2,a.max()+2),dtype='f')
        q=v0[:,a]*(1-u)+v0[:,a+1]*u
        q=np.ascontiguousarray(q)
        return q[b,:]*(1.-v)+q[b+1,:]*v

    def window(self,u,z,a,b):
        x=int((u-self.x0)*self.s); y=int((z-self.z0)*self.s)
        w=ceil(a*self.s)+1;h=ceil(b*self.s)+1
        xs=slice(max(0,x-w),max(0,x+w+1)); ys=slice(max(0,y-h),max(0,y+h+1))
        return (ys,xs),self.x[xs][None,:]-u,self.z[ys][:,None]-z

    def fill(self):
        r=self.rng
        z=self.z[:,None]
        dust=self.np.standard_normal((self.h,self.w),dtype='f')
        chips=self.noise(.004)
        grit=self.noise(.009)
        pebbles=self.noise(.018)
        self.chips=chips*.43+grit*.58+dust*.22
        self.flake=pebbles*.52+self.chips*.65+self.noise(.036)*.55
        self.stone=self.noise(.123)+.61*self.noise(.049)
        wash=self.noise(.35,.497)
        vertical=.38*self.noise(.088,.79)+.45*self.noise(.021,.4)+.28*self.noise(.005,.176)
        self.vert=vertical
        self.val=.365+.038*wash+.029*self.stone+.039*self.flake+.037*vertical+.031*dust+.024*chips
        self.tint=.37+.049*wash-.033*self.stone+.019*self.flake+.024*vertical
        self.relief=.53+.054*self.stone+.045*self.flake+.057*grit+.025*dust+.051*chips
        # Negative capillaries and pale lime blooms in patches, crushed gravel nearby.
        pits=clamp((-chips-.37*grit+.14*dust-1.014)*2.95)
        pits*=clamp(.726+.301*self.stone+.254*wash+.126*vertical)
        self.val*=1-.466*pits
        self.relief-=.224*pits
        calc=clamp((.57*self.flake+.33*self.stone-.19*wash-.576)*2.02)
        self.val+=.074*calc
        self.tint-=.061*calc
        self.relief+=.029*calc
        del dust,chips,grit,pebbles,pits,calc
        self.formwork()
        # Roof shadow, vertical leaching, then accumulated splash from shovelling.
        dark=clamp((z-2.62+.12*wash+.057*self.stone+.042*self.flake)*2.02)
        self.val*=1.-.39*dark
        bleed=clamp((vertical-.2)*1.2)*clamp((z-1.924)*1.25+self.stone*.34+wash*.38)
        self.val*=1.-.431*bleed
        self.tint+=.036*bleed
        soak=.47-z+.104*wash+.053*self.stone+.041*self.flake+.034*vertical
        splash=clamp(.51+soak*3.13)
        self.val*=1.-splash*.575
        self.tint+=splash*.086
        self.relief-=splash*.029
        salt=clamp(1.-abs(soak+.068)*9.7)*clamp(.73+.41*wash-.26*self.flake)
        self.val+=salt*.129;self.tint-=.094*salt
        del vertical,splash,wash,soak,bleed,dark
        self.repairs()
        self.sites()
        self.history()
        self.fracture()
        self.porosity()
        self.crust()
        if not self.side:
            self.cold_face()
            self.driving_snow()

    def cold_face(self):
        """The water follows individual sill weeps and gutter joints.
        A dense, broken rim of carbonates springs up along the edge
        of the slower plumes. The lighter fringes remain when dry."""
        r=Random(SEED+727)
        for j,(x,z,w,h) in enumerate((
                (.248,.948,.065,.412),(.397,.911,.101,.346),(.596,.808,.036,.34),
                (.973,.94,.044,.282),(1.117,.929,.069,.421),(1.642,.916,.043,.21),
                (1.812,.937,.108,.604),(1.95,.91,.049,.358),
                (-2.582,3.059,.15,.541),(-1.653,3.058,.091,.561),
                (-.251,3.034,.162,.617),(.145,3.049,.081,.486),
                (1.123,3.051,.099,.46),(1.468,3.033,.067,.491),
                (2.229,3.061,.135,.563),(2.834,3.036,.059,.38),
                (3.138,3.041,.075,.597),(-1.78,1.976,.045,.575))):
            k,u,v=self.window(x,z-.5*h,w*2.05,h*.57)
            t=.5-v/h
            q=self.flake[k];s=self.stone[k];c=self.chips[k];m=self.vert[k]
            dx=u+.004*q+.007*s+t*r.uniform(-.015,.019)
            d=abs(dx)/w+.21*c+.28*q-.29*m+.12*s+.6*t
            stop=clamp((1.05-t+.102*s+.109*q+.144*m)*2.16)*clamp(t*28)
            rim=clamp(1-abs(d-1.025)*4.8)*clamp(.67+.52*m+.412*s)*stop
            self.val[k]*=1.-clamp((1.024-d)*1.521)*stop*.589
            self.val[k]+=.292*rim
            self.tint[k]-=.109*rim
            self.relief[k]+=.14*rim
            for i in range(r.randrange(3,8)):
                a=r.uniform(-.81,.81)
                self.runoff(x+a*w,z,r.uniform(.003,.014),h*r.uniform(.55,1.33),r.uniform(.4,.851),
                            .388 if j%3 else .126,1.1 if i%4==3 else 0.)
        # Spitting iron, expanding from the crack, has discoloured the edges
        # immediately under the exposed bar. Fracture tracks oxidation.
        for x,z,a,b in [(.437,.644,.166,.066),(-2.312,2.506,.149,.061),(-.283,.516,.071,.121),
                          (1.778,.582,.082,.133),(-1.793,1.03,.102,.114)]:
            k,u,v=self.window(x,z,a*1.95,b*2.2)
            d=(abs(u/a)**2.46+abs(v/b)**2.46)**.406+.141*self.flake[k]+.08*self.chips[k]
            fade=clamp((1.44-d)*2.56)*clamp(.77+self.stone[k]*.44-self.vert[k]*.116)
            stain=clamp((1.06-d+.225*self.vert[k])*2.03)*clamp(.64-v/b)
            self.tint[k]+=fade*.27+.298*stain
            self.val[k]+=(.214+.133*self.chips[k]-self.val[k])*fade
            self.relief[k]-=.174*stain
            for _ in range(6):
                self.runoff(x+r.uniform(-a*.77,a*.77),z,r.uniform(.004,.028),r.uniform(.082,.243),r.uniform(.56,.959),1.289)
        # Raggier failed pointing at the old glued-in sleeves. A few thin
        # trowelled flanges survive in the rain shadow of the upper cone.
        for x,z,w,h in ((-.266,3.026,.017,.525),(-1.797,2.976,.028,.463),(-2.556,2.908,.021,.649),
                       (1.417,3.03,.027,.455),(2.142,3.008,.023,.656),(.994,.918,.021,.427),(1.944,.918,.023,.478)):
            self.runoff(x,z,w,h,.864,0,1.64)
            self.runoff(x-.023,z-.027,w*.38,h*.77,.707,0,1.37)
        for j,(x,z,radius,mode) in enumerate(self.ties):
            if x<-.6 and z<1.38:continue
            k,u,v=self.window(x,z,.103,.105)
            d=np.hypot(u+v*r.uniform(-.25,.34),v*r.uniform(.77,1.2))
            d+=.0073*self.flake[k]+.0034*self.chips[k]
            blade=clamp((radius*r.uniform(1.51,2.73)-d)*214)
            d2=clamp((d-radius*1.127)*218)
            blade*=d2*clamp(.49+self.stone[k]*.37+self.chips[k]*.22)
            self.val[k]+=(r.uniform(.146,.58)+.071*self.chips[k]-self.val[k])*blade
            self.tint[k]+=(.251-self.tint[k])*blade
            self.relief[k]+=blade*(.071+.064*self.chips[k])
            if mode in (1,3) and j%3:
                self.runoff(x-radius*.84,z,.016,.281,.68,.37,1.38)
        # Uneven density at the casting seams. Rubbed, darker form oil,
        # broken cement fins and thin chalk ghost lines.
        for x,z,h in [(-2.697,2.67,.4),(-1.6,2.734,.312),(-.4,2.722,.319),(.15,2.633,.411),
                      (1.486,2.779,.251),(1.97,2.574,.468),(.15,.561,.391),(1.068,.562,.393),(1.97,.561,.397)]:
            k,u,v=self.window(x,z,.074,h)
            d=abs(u)+self.flake[k]*.0052+self.chips[k]*.0032
            rim=clamp((.019-d)*85)*clamp(.51+.28*self.stone[k]+.42*self.vert[k])
            self.val[k]*=1.-.654*rim
            self.relief[k]+=.18*rim*self.chips[k]
            self.val[k]+=.168*clamp(1-abs(d-.014)*231)*rim
        # Salt-laden needle ice and splashback, now up above the bank.
        k,x,y=self.window(1.051,.507,1.131,.378)
        border=.019+.087*self.stone[k]+.038*self.vert[k]+.043*self.flake[k]-y
        dry=clamp(.15+self.chips[k]*.83+.39*self.flake[k])
        frost=clamp(border*8.)*dry
        self.val[k]+=(.64+.064*self.chips[k]-self.val[k])*frost*.813
        self.tint[k]-=.168*frost
        self.relief[k]+=.186*frost
        # Worn patch where the old gasket sat, and the inspection date
        # scrawled on the replacement grout under the sill.
        for i,(x,z,radius) in enumerate(((.437,.653,.221),(-.16,2.65,.123))):
            points=[]
            for q in range(31):
                a=6.81*q/30+.59
                u=x+radius*cos(a)*(1+.068*cos(5*a))
                v=z+radius*.537*sin(a)+.14*(u-x)
                points.append((u,v))
            self.trace(points,.0038 if i==0 else .0026,.784 if i==0 else .561,.19,.843 if i==0 else .47)
        self.trace([(.634,.741),(.695,.766),(.719,.77)],.0031,.759,.237,.913)
        self.trace([(.665,.733),(.64,.745),(.658,.762)],.0039,.729,.219,.881)
        # Grease pencil on rough mortar, shallow and very broken.
        glyphs=[[(.92,.82),(.68,1),(.24,.971),(.07,.68),(.66,.44),(.83,.32),(.76,.09),(.32,.02),(.02,.147),(.09,.348),(.92,.82)],
                [(.11,-.17),(.8,1.08)],[(.06,.75),(.26,.99),(.696,1),(.85,.72),(.03,.054),(.88,.09)],
                [(.04,1),(.83,.96),(.31,.58),(.679,.49),(.849,.26),(.591,.09),(.09,.05)]]
        for j,pts in enumerate(glyphs):
            self.trace([(.724+.044*j+.036*x+.009*z,.737+.067*z+.0026*j) for x,z in pts],.00428,.818,.136,.983)
        # A much older survey mark, partly buried below the repair.
        self.trace([(1.456,.486),(1.63,.481),(1.748,.489)],.0044,.541,.953,.887)
        self.trace([(1.522,.554),(1.573,.486),(1.627,.554),(1.522,.554)],.008,.526,.902,.87)
        self.trace([(1.537,.546),(1.573,.5),(1.612,.546),(1.537,.546)],.009,.479,.887,.76)
        self.trace([(1.574,.432),(1.574,.514)],.0043,.523,.866,.841)

    def driving_snow(self):
        """Wind packs ice on the upstream edge of the trim and switchgear.
        Wet concrete shows through inside the drier, taller islands."""
        r=Random(14871)
        sites=[
            (-3.4,2.66,.111,.29),(-3.18,2.481,.127,.16),(-3.312,2.143,.163,.211),
            (-3.295,1.711,.119,.31),(-3.224,1.301,.108,.234),(-3.248,.761,.134,.311),
            (-2.84,2.572,.155,.138),(-2.686,2.25,.122,.149),(-2.541,2.784,.09,.238),
            (-2.406,2.404,.116,.142),(-2.377,1.636,.082,.26),(-2.26,1.207,.172,.128),
            (-2.387,.75,.155,.209),(-2.097,.577,.1,.171),(-2.17,2.751,.192,.122),
            (-1.964,2.311,.149,.124),(-1.901,1.37,.097,.216),(-1.789,.824,.074,.234),
            (-1.753,1.871,.083,.223),(-1.693,2.311,.077,.192),(-1.764,2.839,.197,.104),
            (-.349,2.653,.065,.19),(-.187,2.028,.099,.194),(-.192,1.647,.109,.07),
            (-.252,.756,.11,.244),(.057,.94,.091,.15),(.087,1.788,.055,.255),
            (.113,2.347,.073,.255),(.229,2.62,.151,.111),(.745,2.637,.23,.106),
            (1.45,2.718,.111,.176),(1.873,2.721,.121,.225),
            (2.055,2.177,.112,.229),(2.09,1.816,.093,.232),(2.098,1.423,.084,.197),
            (2.164,.881,.12,.219),(2.216,2.526,.13,.188),(2.592,2.578,.149,.132),
            (2.782,2.72,.081,.173),(3.04,2.591,.133,.099),(3.155,2.44,.163,.256),
            (3.195,1.881,.126,.263),(3.126,1.323,.071,.187),(3.181,.866,.095,.193),
            (2.677,1.497,.093,.167),(2.627,.78,.146,.148),
            (.196,.688,.085,.183),(.477,.456,.174,.112),(.837,.526,.161,.098),
            (1.077,.694,.071,.177),(1.482,.378,.263,.141),(1.966,.532,.103,.191)]
        def rime(x,z,w,h,gain,angle):
            k,u,v=self.window(x,z,w*1.57,h*1.65)
            c=self.chips[k];n=self.flake[k];s=self.stone[k];p=self.vert[k]
            d=(abs((u+.004*n)/w)**1.63+abs((v+angle*u+.004*s)/h)**1.72)**.59
            dr=.846-d+.193*n+.185*c+.193*s-.123*p
            mask=clamp(dr*3.72+.06)
            edges=clamp((dr+.32)*2.8)*clamp(c*1.41+n*.39-.14)
            m=clamp(mask+edges)*clamp(.988+.384*c+.192*s)*gain
            self.val[k]*=1.-.23*clamp((dr+.21)*4.27)
            self.val[k]+=(.732+.047*n+.032*p+.078*c-self.val[k])*m
            self.relief[k]+=(.252+.104*c+.072*n)*m
            self.tint[k]+=(.115-self.tint[k])*m
        for i,(x,z,w,h) in enumerate(sites):
            g=r.uniform(.67,1.)
            if -1.64<x<-.35 and z>2.36:g*=.34
            rime(x,z,w,h,g,r.uniform(.053,.252))
        for i,(x,z,radius,mode) in enumerate(self.ties):
            if i in SNOW_TIES:
                rime(x-.016,z-.015,.075,.041,.967,.18)
        for z in (.785,2.186):
            for lo,hi in ((-3.496,-1.603),(-.395,.149),(1.976,3.291)):
                for j in range(int((hi-lo)*7.6)+1):
                    x=lo+.04+.128*j+r.uniform(-.052,.064)
                    rime(x,z,r.uniform(.086,.211),r.uniform(.009,.024),r.uniform(.49,1.),.008)
        # Snow melted, absorbed then frozen into a black tide at the foot.
        k,x,z=self.window(-.1,.43,3.42,.344)
        height=.093+.063*self.stone[k]+.043*self.flake[k]+.022*self.vert[k]
        mask=clamp((height-z)*7.32)*clamp((.68-self.val[k])*2.633)
        self.val[k]*=1.-mask*.314
        self.relief[k]-=.046*mask

    def trace(self,points,r,value,tint,strength):
        """Broken lines of old setting-out paint, with a little displaced chalk."""
        for (x,z),(a,b) in zip(points,points[1:]):
            dx=a-x;dz=b-z
            k,u,v=self.window(x,z,abs(dx)+r*3,abs(dz)+r*3)
            t=clamp((u*dx+v*dz)/(dx*dx+dz*dz))
            d=np.sqrt((u-t*dx)**2+(v-t*dz)**2)
            d+=r*(self.chips[k]*.32+self.flake[k]*.194)
            dry=clamp(.69+self.stone[k]*.182+self.chips[k]*.402)
            mark=clamp((r-d+.0013)*563)*dry*strength
            self.val[k]+=(value-self.val[k])*mark
            self.tint[k]+=(tint-self.tint[k])*mark
            self.relief[k]+=.049*mark

    def history(self):
        # Wiped trowel edges on the plugged cones and fading brush repairs.
        for j,(x,z,r,mode) in enumerate(self.ties):
            if mode<4 or j%4==1:continue
            k,u,v=self.window(x,z,.093,.084)
            t=u+v*(j*.376%1-.5)
            mark=(abs(t-.006)**4+abs(v*.896+.003)**4)**.25
            smear=mark+.008*self.flake[k]+.0032*np.sin(t*379+v*75+self.stone[k]*2.1)
            m=clamp((.041-smear)*260)*.741
            self.val[k]+=(.303+.053*(mode-5)+.055*self.chips[k]-self.val[k])*m
            self.tint[k]+=(.313-self.tint[k])*m
            self.relief[k]+=m*.058
        if self.side:return
        # Survey witness cut, faded red-oxide level line and an old white
        # paint-pen cross at a removed terminal. Flat marks on the casting.
        self.trace([(1.136,.367),(1.254,.363),(1.371,.365),(1.436,.36)],.0057,.52,.776,.84)
        self.trace([(1.209,.435),(1.256,.365),(1.297,.436),(1.209,.435)],.0065,.57,.835,.92)
        self.trace([(1.222,.428),(1.257,.378),(1.284,.423),(1.222,.428)],.007,.55,.801,.65)
        self.trace([(1.253,.302),(1.253,.415)],.0037,.53,.701,.86)
        self.trace([(-.283,1.339),(-.251,1.335),(-.174,1.336)],.0023,.683,.238,.74)
        self.trace([(-.227,1.308),(-.224,1.393)],.0027,.672,.216,.68)
        self.trace([(-.059,1.452),(.011,1.503)],.003,.655,.284,.793)
        self.trace([(-.051,1.498),(.006,1.451)],.0027,.671,.272,.695)
        # A snapped chalk line where the older waterproofing was ground off.
        self.trace([(-.291,.291),(.566,.289),(1.262,.278),(1.868,.274),(2.344,.27)],.0045,.377,.144,.445)
        self.trace([(-2.118,.298),(-1.666,.292)],.0037,.359,.146,.39)
        # An isolated drip in the latex patch.
        self.trace([(-1.966,1.26),(-1.962,1.211),(-1.964,1.193)],.0041,.523,.319,.835)

    def crust(self):
        # Fine snow driven up from the lower joint. The plaster stays warm at
        # the centre. Crystalline salt remains above the lowest rim of frost.
        k,x,y=self.window(self.x0+self.w/(2*self.s),B.FLOOR+.133,self.w/(2*self.s),.165)
        z=y+.133
        edge=clamp(.476+1.17*self.stone[k]-.233*self.vert[k])
        rim=.009+.064*edge+.014*self.flake[k]+.012*self.chips[k]
        frost=clamp((rim-z)*86)*clamp(.7+.25*self.stone[k]+.28*self.chips[k])
        chalk=clamp((.11+.054*self.stone[k]+.039*self.flake[k]-z)*31)*clamp(.285+self.chips[k]*.558)
        frost=clamp(frost+.447*chalk)
        self.val[k]+=(.603+.051*self.flake[k]-self.val[k])*frost
        self.tint[k]+=(.218-self.tint[k])*frost
        self.relief[k]+=frost*.214
        # On the return, deposits lodge on the cold corner and around the leaders.
        edgepos=.015 if self.side else B.HUT_X[0]+.014
        k,x,y=self.window(edgepos,1.572,.207,1.475)
        grit=clamp(.37+.502*self.stone[k]+.401*self.chips[k]+.18*self.vert[k])
        frost=clamp((.069+.034*self.flake[k]+.029*self.stone[k]-abs(x))*39)*grit
        self.val[k]+=(.564-self.val[k])*frost
        self.tint[k]+=(.248-self.tint[k])*frost
        self.relief[k]+=frost*.128

    def formwork(self):
        r=self.rng
        for j,(x,x1,z,z1) in enumerate(self.rects):
            a=(x1-x)/2;b=(z1-z)/2
            k,u,v=self.window(x+a,z+b,a+.009,b+.009)
            bx=a-abs(u);bz=b-abs(v)
            mask=np.minimum(bx,bz)
            inside=mask>=0
            self.val[k]+=r.uniform(-.032,.028)*inside
            self.tint[k]+=r.uniform(-.017,.033)*inside
            uneven=.0011*self.flake[k]+.00082*self.chips[k]
            d=mask+uneven
            # Form oil soaked at the edge, fine ragged fins of cement past the ply.
            self.val[k]*=1-clamp(.77-d*26)*.276*inside
            lip=clamp(1.-abs(d-.0045)*248)
            self.val[k]+=.072*lip
            self.relief[k]+=.177*lip
            # Ghost of shuttering boards inside a few reused forms.
            if j%4==3:continue
            period=r.uniform(.117,.194)
            t=(v if j%4==2 else u)+r.uniform(.044,.132)
            c=abs((t+uneven*.5)%period-period*.5)
            score=clamp(1-c*445)*clamp(.471+.45*self.stone[k]+.128*self.flake[k])*inside
            self.val[k]*=1.-.228*score
            self.relief[k]-=.117*score
            grain=(.57*np.sin(1732*t+2.28*self.vert[k]+.87*self.stone[k])+.39*np.cos(421*t+3.3*self.stone[k]))*inside
            self.relief[k]+=.029*grain
            self.val[k]+=.013*grain

    def repairs(self):
        r=self.rng
        sites=PATCHES[:N_PATCHES] if not self.side else [(.419,1.39,.33,.426),(1.737,.647,.472,.162),(3.36,2.066,.302,.284),(4.433,.836,.227,.477)]
        for j,(u,z,a,b) in enumerate(sites):
            k,x,y=self.window(u,z,a*1.45,b*1.45)
            x=x+y*r.uniform(-.082,.052)
            m=self.stone[k]
            n=self.flake[k]
            f=self.chips[k]
            p=4 if j%3==0 else 9 if j%3==1 else 2
            radius=((abs(x)/a)**p+(abs(y)/b)**p)**(1./p)
            d=(1-radius)*min(a,b)+.013*n+.008*m+.004*f
            if j in (3,8,9,11,16):
                d+=np.sin(y*421+x*98)*.006
            patch=clamp(d*610+.44)
            value=r.uniform(.161,.225) if j in (0,2,4,6,7,9,11,13,14,16) else r.uniform(.39,.485)
            if j>=17:value=.568 if j==17 else .483
            trowel=.49*np.sin(741*y+x*98+51*x*x+4*m)+.33*np.cos(160*y+13*m)
            self.val[k]+=(value+.026*n+.025*m+.024*f+.027*trowel-self.val[k])*.864*patch
            self.tint[k]+=(r.uniform(.234,.421)-self.tint[k])*.79*patch
            self.relief[k]+=patch*(.056+.046*trowel-.059*n)
            edge=clamp(1-abs(d)*318)
            self.relief[k]+=.117*edge
            self.val[k]+=edge*.042
            self.val[k]*=1-.241*clamp(1-abs(d+.0032)*190)

    def runoff(self,u,z,w,length,amount,iron=0,white=0):
        """Feathered, jagged traces of mineral, rust or moisture down from a single source."""
        r=self.rng
        k,x,y=self.window(u,z-.5*length,w*2+.028,.5*length+.018)
        t=(.5-y/length)
        dx=x+t*r.uniform(-.009,.012)+.0022*self.stone[k]+.00126*self.flake[k]
        shape=abs(dx)/w+.196*self.chips[k]+.139*self.flake[k]-.19*self.vert[k]
        fac=clamp(1.17-shape-.386*t)*clamp((1.05-t+.163*self.flake[k]+.11*self.stone[k])*1.46)*clamp((t*length+.009)*107)
        fac*=amount
        self.val[k]*=1-fac*(.661 if not white else .18)
        self.tint[k]+=fac*iron*.54
        if white:
            self.val[k]+=fac*white*.314
            self.tint[k]-=fac*white*.166
            self.relief[k]+=fac*white*.098
        if iron:
            self.val[k]+=fac*.033*iron

    def sites(self):
        r=self.rng
        if not self.side:
            for j,(u,z,w,h) in enumerate(((-.116,1.418,.284,.356),(-2.03,1.604,.304,.722),(.626,.52,.74,.23),(1.453,.521,.688,.236))):
                k,x,y=self.window(u,z,w*.5+.072,h*.5+.086)
                d=np.minimum(w*.5-abs(x+y*.012),h*.5-abs(y-x*.012))+.004*self.flake[k]
                self.val[k]*=1.-.24*clamp(1-abs(d)*75)
                self.val[k]+=.049*clamp(d*155)
                self.tint[k]-=.089*clamp(d*80)
            for u in (*B.DOOR_X,*B.WIN_X):
                for j in range(4):
                    du=r.uniform(-.095,.098)
                    self.runoff(u+du,B.WIN_Z[0] if u>0 else 2.53,r.uniform(.012,.075),r.uniform(.355,.84),r.uniform(.31,.56))
            for j in range(47):
                self.runoff(r.uniform(.099,2.02),.943,r.uniform(.004,.044),r.uniform(.047,.66),r.uniform(.173,.481),white=r.random()<.218)
            k,x,y=self.window(1.06,.93,1.047,.211)
            self.val[k]*=1.-.506*clamp(1.013-abs(y)*8+.235*self.flake[k])*clamp(29*(.993-abs(x)))
            # Dark leakage to either side of hinges. Old runoff under expansion gaps.
            for u in (-1.68,-.308):
                for z in (2.376,1.328,.534):
                    self.runoff(u,z,.041,r.uniform(.184,.38),.47,.57)
            for u in (-2.49,-.292,1.127,2.228):
                self.runoff(u,3.035,.081,r.uniform(.56,1.132),.531)
                for j in range(7):
                    self.runoff(u+r.uniform(-.083,.095),3.023,r.uniform(.006,.027),r.uniform(.086,.879),r.uniform(.25,.44),.279,r.random()<.22)
        else:
            for u in (.282,.438):
                for z in (.322,.706,1.104,1.501,1.903,2.31):
                    self.runoff(u,z,.044,.297,.925,.957)
            for j in range(24):
                self.runoff(r.uniform(1.2,2.881),.856,r.uniform(.028,.144),r.uniform(.267,.685),.436)
        for x,z,w,h in self.wounds:
            k,u,v=self.window(x,z,w*2.15,h*2.15)
            d=np.sqrt((u/w)**2+(v/h)**2)+.132*self.flake[k]
            self.val[k]*=1.-.48*clamp((1.354-d)*2.18)
            self.tint[k]+=.169*clamp(1.352-d)
            self.relief[k]-=.307*clamp((1.354-d)*2.85)
            self.relief[k]+=.148*clamp(1-abs(d-1.08)*3.57)*self.chips[k]
            for j in range(4):
                self.runoff(x+r.uniform(-.647,.647)*w,z-.38*h,r.uniform(.006,.035),r.uniform(.073,.276),r.uniform(.16,.33),.17,.59)
        for x,z,radius,mode in self.ties:
            k,u,v=self.window(x,z,.094,.094)
            dist=np.sqrt(u*u+v*v)+.0031*self.flake[k]
            self.val[k]*=1.-.48*clamp(1.44-(dist-radius)*64)
            self.relief[k]-=.287*clamp(1.-(dist-radius)*117)
            self.tint[k]+=.204*clamp(1.-(dist-radius)*32)
            if mode in (1,2,3,5):
                self.runoff(x,z,.037,r.uniform(.161,.491),.53,.62)
                self.runoff(x+r.uniform(-.016,.017),z,.009,r.uniform(.131,.329),.78,1.)
        for x,z,mode in self.anchors:
            k,u,v=self.window(x,z,.11,.112)
            dist=np.sqrt(u*u+v*v)+.0052*self.flake[k]
            self.val[k]*=1.-.48*clamp(1.24-dist*29.)
            self.relief[k]-=.165*clamp(1.05-dist*48)
            self.tint[k]+=.382*clamp(1.31-dist*36)
            if mode!=3:
                self.runoff(x,z,.023,r.uniform(.076,.296),.57,.689)
                self.runoff(x+.004,z,.008,r.uniform(.09,.337),.89,1)
                self.runoff(x-.01,z,.003,r.uniform(.06,.131),.73,.982)

    def fracture(self):
        r=self.rng
        def crack(x,z,a,l,w,depth=0):
            n=max(5,int(l/.016))
            tilt=0; split=False
            for j in range(n):
                tilt=tilt*.64+r.uniform(-.434,.413)
                angle=a+tilt+r.uniform(-.387,.38)
                length=l/n*r.uniform(.51,1.5)
                dx=length*cos(angle);dy=length*sin(angle)
                if depth==0 and j==n//2:fork=(x,z,angle-.82)
                if depth<2 and j>2 and j<n*.73 and r.random()<.143:
                    split=True
                    crack(x,z,angle+r.choice((-1,1))*r.uniform(.52,1.09),l*r.uniform(.18,.39),w*.55,depth+1)
                k,u,v=self.window(x,z,length+.018,length+.018)
                d=clamp((u*dx+v*dy)/length**2)
                delta=np.sqrt((u-d*dx)**2+(v-d*dy)**2)+self.chips[k]*.00051
                width=w*(1.-j*.77/n)*r.uniform(.67,1.41)
                m=clamp((width+.00089-delta)*681)
                self.val[k]*=1-.804*m-.099*clamp(1-delta*124)
                self.relief[k]-=.252*m
                self.relief[k]+=.052*clamp(1.-abs(delta-width-.0011)*676)
                self.tint[k]+=.102*m
                x+=dx;z+=dy
            if not split and depth==0:
                state=r.getstate()
                crack(*fork,l*.246,w*.615,1)
                r.setstate(state)
        for x,z,a,l in (FISSURES[:N_FISSURES] if not self.side else [(u,v,-1.22,.567) for u,v,_,_ in self.wounds]):
            crack(x,z,a,l,r.uniform(.00085,.00271))

    def porosity(self):
        # Isolated air voids and clusters of honeycomb around frozen delamination.
        r=self.rng
        for j in range(N_POCKS if not self.side else 368):
            if j%4:
                x=r.uniform(self.x0,self.x[-1]);z=r.uniform(B.FLOOR,B.WALL_TOP)
            else:
                x,z,w,h=r.choice(self.wounds)
                a=r.uniform(0,tau)
                d=r.uniform(.856,1.68)
                x+=d*w*cos(a);z+=d*h*sin(a)
            rx=r.uniform(.0014,.0059)
            ry=rx*r.uniform(.456,1.38)
            k,u,v=self.window(x,z,rx*2,ry*2)
            d=np.sqrt((u/rx)**2+(v/ry)**2)+.185*self.chips[k]
            mask=clamp((1.1-d)*3.61)
            self.val[k]*=1.-mask*r.uniform(.37,.847)
            self.relief[k]-=mask*.31
            self.val[k]+=.062*clamp(1.-abs(1.19-d)*3.19)

    def image(self,key):
        a=np.ones((self.h,self.w,4),dtype='f')
        a[:,:,0]=clamp(self.val); a[:,:,1]=clamp(self.tint);a[:,:,2]=clamp(self.relief)
        im=bpy.data.images.new(key,width=self.w,height=self.h,alpha=False,is_data=True)
        im.pixels.foreach_set(a.ravel())
        im.update(); im.pack()
        return im

def render_finish(side,layout):
    cast=Cast(side,layout)
    key='SHELL_'+('return' if side else 'front')
    im=cast.image(key+'_water_history')
    m=bpy.data.materials.new(key+'_concrete')
    p=craft.principled(m)
    nt=m.node_tree; new=nt.nodes.new; l=nt.links.new
    vec=new('ShaderNodeVectorMath')
    vec.operation='MULTIPLY_ADD'
    xyz=new('ShaderNodeNewGeometry')
    l(xyz.outputs['Position'],vec.inputs[0])
    vec.inputs[1].default_value=(cast.s/cast.w,cast.s/cast.w,cast.s/cast.h)
    vec.inputs[2].default_value=(-cast.x0*cast.s/cast.w,-cast.x0*cast.s/cast.w,-cast.z0*cast.s/cast.h)
    sep=new('ShaderNodeSeparateXYZ'); l(vec.outputs[0],sep.inputs[0])
    co=new('ShaderNodeCombineXYZ')
    l(sep.outputs[int(side)],co.inputs[0]); l(sep.outputs[2],co.inputs[1])
    tx=new('ShaderNodeTexImage');tx.image=im;tx.extension='EXTEND'
    l(co.outputs[0],tx.inputs[0])
    ch=new('ShaderNodeSeparateXYZ');l(tx.outputs[0],ch.inputs[0])
    value,tint,h=ch.outputs
    ramp=new('ShaderNodeValToRGB');l(tint,ramp.inputs[0])
    rc=ramp.color_ramp
    rc.elements.remove(rc.elements[1])
    for i,(v,c) in enumerate(((0,(.87,.916,.94)),(.28,(.892,.912,.9)),(.395,(1,.933,.817)),(.507,(1.0,.84,.65)),(.659,(1.026,.642,.39)),(.86,(1.019,.381,.157)),(1,(.764,.227,.061)))):
        e=rc.elements.new(v) if i else rc.elements[0]
        e.color=(*c,1)
    base=new('ShaderNodeVectorMath');base.operation='SCALE'
    l(ramp.outputs['Color'],base.inputs[0]);l(value,base.inputs[3])
    l(base.outputs[0],p.inputs['Base Color'])
    grain=craft._noise(nt,224.,2.7,coords=xyz.outputs['Position']).outputs[0]
    def op(a,b,c):
        return craft._math(nt,a,b,c)
    rough=op('ADD',.111,op('ADD',op('MULTIPLY',value,1.38),op('MULTIPLY',grain,.344)))
    l(rough,p.inputs['Roughness'])
    bump=new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.753
    bump.inputs['Distance'].default_value=.0066
    l(op('ADD',h,op('MULTIPLY',grain,.263)),bump.inputs['Height'])
    l(bump.outputs[0],p.inputs['Normal'])
    return m
