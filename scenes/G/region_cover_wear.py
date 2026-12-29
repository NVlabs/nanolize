"""Wear in the cover's tangent frame. All dimensions here are in millimetres.

An 80 micron sample preserves the irregular edge of enamel at a countersink.
R = dirt caught in hollows, G = depth into the finish, B = handling of the
clearcoat. Baked on assembly, no render-time generation.
"""
from math import cos, sin, pi, tau, radians, hypot, atan2
from random import Random
import bpy
import numpy as np

SIZE, STEP = 3840, .08
SPAN = SIZE*STEP/1000.


class Wear:
    def __init__(self):
        self.r = Random(19370376)
        self.rand = np.random.default_rng(737)
        self.coord = (np.arange(SIZE,dtype='f')+.5-SIZE/2)*STEP
        self.m = np.zeros((SIZE,SIZE,4),dtype='f')

    def patch(self,x,y,rx,ry):
        def segment(c,r):
            return slice(max(0,int((c-r)/STEP+SIZE/2)),max(0,int((c+r)/STEP+SIZE/2)+1))
        a,b = segment(x,rx),segment(y,ry)
        return self.coord[None,a]-x,self.coord[b,None]-y,self.m[b,a]

    @staticmethod
    def apply(p,i,k):
        np.maximum(p[...,i],k,out=p[...,i])

    def dot(self,i,x,y,width,height,theta,strength,jag=0.):
        d = 1.48*max(width,height)+STEP
        u,v,p = self.patch(x,y,d,d)
        X,Y = (u*cos(theta)+v*sin(theta))/width,(v*cos(theta)-u*sin(theta))/height
        r = np.sqrt(X*X+Y*Y)
        if jag:
            s = self.r.random()*tau
            r += jag*(.52*np.cos(8*X+3*Y+s)+.46*np.sin(6*Y-2*X-s)+.34*np.sin(Y*9-X*16))
        fall = 2.2 if i==1 else 1.
        self.apply(p,i,strength*np.minimum(1.,1.+fall*(.63-r)))

    def swipe(self,i,x,y,angle,length,w,depth,bend=.05,rag=.17):
        # Local pressure, curved path, an interrupted feather edge.
        dx,dy = length*cos(angle),length*sin(angle)
        pad = w+abs(bend)+.35
        u,v,p = self.patch(x+dx*.5,y+dy*.5,abs(dx*.5)+pad,abs(dy*.5)+pad)
        t = np.clip(.5+(u*cos(angle)+v*sin(angle))/length,0.,1.)
        a = t*(1.-t)*4.
        s = self.r.random()*tau
        z = (v*cos(angle)-u*sin(angle))-a*(bend+min(.11,.36*w)*np.sin(8*t+s))
        k = 1.+rag*(.6*np.cos(17*t+s)+.6*np.sin(51*t)+.44*np.sin(125*t+2*s))
        profile = np.maximum(0.,1.-np.abs(z)/(w+.016))
        self.apply(p,i,depth*a**.38*profile*k)

    def socket(self,i,x,y,r,clock):
        rng = self.r
        u,v,p = self.patch(x,y,r+8.,r+8.)
        q = np.hypot(u,v)
        d = q-r
        t = np.arctan2(v,u)
        # A collar of compacted dirt interrupted where the tool scraped
        # it bare. The longer tail below the washer collects polishing dust.
        phase = 1.93*i+1.56
        f = np.cos(t*4+phase)+.56*np.sin(t*7-phase)+.27*np.cos(13*t+phase)+.14*np.sin(23*t)
        chips = np.sin(18*t+phase)+.6*np.sin(36*t)+.44*np.cos(58*t+phase)
        grain = self.rand.random(q.shape,dtype='f')-.5
        amt = (.78,.45,1.24,.98,.65,1.11,.56,.89,.94)[i]
        tip = 2.17 if i==2 else -.43 if i==7 else phase+.64
        wedge = np.exp(-6*(1.-np.cos(t-tip)))
        tight = d+.095*chips+.24*grain
        soot = np.exp(-np.abs(tight+.28)/(.56+.18*f))
        oil = np.exp(-np.abs(tight+.04)/(1.15+.47*f))
        self.apply(p,0,amt*(soot*.57+oil*(.15+.25*wedge))*(1.+.31*grain))
        edge = np.exp(-np.abs(d-.04)/(.69+.16*f))*(.61-.17*f+.16*chips+.13*grain)
        self.apply(p,1,edge*amt*1.15)
        # Brass brush, boundary chips, loose specks of oxide.
        for j in range((3,2,6,3,2,4,2,2,5)[i]):
            a = rng.uniform(-pi,pi)
            length = rng.uniform(.37,1.36)
            w = rng.uniform(.26,.83)
            R = r+rng.uniform(.13,.56)
            X,Y = x+R*cos(a),y+R*sin(a)
            self.dot(0,X,Y,length*1.36,w*1.36,a+pi/2,.61,.14)
            self.dot(1,X,Y,length,w,a+pi/2,rng.uniform(.77,1.32),.23)
            for _ in range(rng.randint(3,7)):
                b = a+rng.gauss(0,.135)
                R = r+rng.expovariate(1.15)
                self.dot(0,x+R*cos(b),y+R*sin(b),rng.uniform(.12,.43),rng.uniform(.08,.31),
                         b,rng.uniform(.33,.93),.25)
        # A few comma-shaped blemishes. Different lengths on the two sides of a slot.
        if i in (0,2,3,5,8,7):
            a = clock+pi*int(i%2==0)
            for j in range(rng.randint(2,4)):
                b = a+rng.uniform(-.17,.14)
                R = r+rng.uniform(.0,1.2)
                length = rng.uniform(3.2,10.)
                w = rng.uniform(.093,.195)
                off = rng.uniform(-.42,.38)
                X,Y = x+R*cos(b),y+R*sin(b)
                self.swipe(0,X,Y,b+off,length,w,rng.uniform(.28,.54),.15)
                self.swipe(1,X-.1*sin(b+off),Y+.1*cos(b+off),b+off,length,w*.88,.65,.15)
        if i in (2,7):
            self.apply(p,0,np.exp(-np.abs(d-.06)/1.85-6.*(1.-np.cos(t-tip)))*(1.18+grain*.48))
        # Small isolated grains at tool contact on the face itself.
        for j in range(24):
            a = rng.gauss(clock+pi*(j%2),.25)
            R = r*rng.uniform(.43,.9)
            self.dot(0,x+R*cos(a),y+R*sin(a),rng.uniform(.08,.39),
                     rng.uniform(.07,.24),a,rng.uniform(.37,1.),.17)

    def scuffs(self):
        # Thin paired scores from dust in the cloth. The direction changes
        # between passes, but neighbouring tracks travel as a family.
        r = self.r
        for x,y,angle,n,reach,scatter in (
            (-97.,26.,144,17,24.,11.),(-52.,81.,37,25,34.,9.),
            (28.,76.,-28,15,24.,5.),(58.,49.,-85,11,33.,6.),
            (36.,-43.,83,7,21.,7.),(69.,-85.,-61,9,38.,4.),
            (-45.,-86.,-32,16,36.,8.),(-30.,-24.,67,16,21.,2.8),
            (-106.,-17.,247,12,16.,4.),(-87.,-65.,233,9,28.,6.),
            (-4.,22.,176,13,25.,4.),(5.,-60.,33,6,47.,7.),
            (64.,74.,23,9,22.,6.),(108.,-5.,25,12,17.,5.)):
            for j in range(n):
                a = radians(angle+r.gauss(0,7.2))
                L = r.uniform(5.,reach)
                u,v = x+r.gauss(0,scatter),y+r.gauss(0,scatter)
                X,Y = u-.5*L*cos(a),v-.5*L*sin(a)
                w = r.uniform(.04,.132)
                pressure = min(1.,r.expovariate(4.4)+.06)
                bend = r.uniform(-.042,.077)*L
                self.swipe(0,X,Y,a,L,w*1.038,pressure*.788,bend,.794)
                self.swipe(1,X-.094*sin(a),Y+.094*cos(a),a,L,.96*w,
                           pressure*.415,bend,.622)
        # Most dust has rubbed away, except for a few pits where the
        # cloth has drawn it out into narrow, low contrast marks aft.
        for x,y,a,L in ((-83,84,.021,36),(-114,-10,-.019,47),(-79,-91,-.036,32),
                        (-12,-14,.02,48),(-8,121,.033,26),(78,-81,-.035,26)):
            for j in range(8):
                k = r.gauss(0.,1.1)
                self.swipe(0,x+r.uniform(-4.,5.),y+k,a+r.gauss(0.,.013),L*r.uniform(.56,1.23),
                           r.uniform(.12,.97),r.uniform(.031,.168),.16,.34)
        for x,y in ((-65,70),(-96,9),(-39,-54),(33,96),(99,49),
                    (22,-34),(55,-83),(-50,21),(0.,78.)):
            for _ in range(r.randrange(11,41)):
                X,Y = r.gauss(x,9.64),r.gauss(y,8.72)
                w = r.uniform(.065,.39)
                self.dot(0,X,Y,1.46*w,w,r.uniform(-.35,.35),r.uniform(.086,.534),.38)
                if w>.312:
                    self.swipe(0,X,Y,.03,r.uniform(1.1,4.4),w*.72,.229,.03)
        # A few distinct tool traces near the lifting point.
        for x,y,a,L,w,k,b in ((-16,12,2.35,13,.105,.71,1.16),(-17,12,2.43,8,.083,.43,.52),
                             (9,-13,-.17,12,.122,.51,-.41),(12,-14,-.26,9,.08,.44,-.19),
                             (19,5,.83,24,.13,.43,.74),(-96,45,1.9,25,.135,.58,-.85)):
            self.swipe(0,x,y,a,L,w,k*.71,b,.31)
            self.swipe(1,x-.136*sin(a),y+.136*cos(a),a,L,w,k*.61,b,.42)

    def handling(self):
        # Three fragments of the supplied CC0 print, flattened
        # by shear. Only a small part of the contact is visible under raking light.
        import assets
        img = bpy.data.images.load(assets.path('acg_fingerprints009','color'),check_existing=False)
        img.name = 'COVER_Ridge source'
        img.colorspace_settings.name = 'Non-Color'
        w,h = img.size
        data = np.empty((h,w,4),'f')
        img.pixels.foreach_get(data.ravel())
        bpy.data.images.remove(img)
        for x,y,a,m,n,rx,ry,pressure in (
               (-25.7,7.75,.223,202.,398.,11.4,13.7,.648),
               (-20.,-13.,.336,416.,371.,9.1,11.27,.54),
               (7.,24.,-1.82,462.,169.,11.1,11.6,.489)):
            u,v,p = self.patch(x,y,15.,15.)
            X,Y = u*cos(a)+v*sin(a),v*cos(a)-u*sin(a)
            edge = np.maximum(0.,1.-((X/rx)**2+(Y/ry)**2))
            U = m*w/620.+12.48*(X+.012*Y*Y)
            V = h*(1.-n/620.)+12.7*Y
            def sample(u,v):
                return data[np.rint(v).astype(int),np.rint(u).astype(int),0]
            val = sample(U,V)+.37*sample(U+.47,V+1.22)
            avg = sum(sample(U+u,V+v) for u in (-4.,0.,4.) for v in (-4.,0.,4.))/9
            # A sideways drag breaks up the ridges at the heel of the
            # thumb. Most of the grease shows as sheen only.
            slip = .51+.37*np.sin(Y*.59+X*.37)+.37*np.sin(X*.75+1.02)
            rub = sample(U+2.7*slip,V+1.9*slip)
            diff = .81*val+.241*rub-1.037*avg
            k = np.clip(diff*9.6,0.,1.)*pressure*edge**.73
            self.apply(p,2,k+.047*edge**1.2)
            self.apply(p,0,k*.521)

    def perimeter(self):
        # Two passes of the scraper under the lacquer edge and a few
        # islands of primer. Local dust and a slurry of fine alloy fragments
        # follow the joint. Protect the band that mirrors the far horizon.
        r = self.r
        for j in range(56):
            angle = j*tau/56
            X,Y = 140.*cos(angle),140.*sin(angle)
            x,y,p = self.patch(X,Y,12.,12.)
            q,t = np.hypot(X+x,Y+y),np.arctan2(Y+y,X+x)
            k = np.cos(t*7+.49)+.62*np.sin(18*t)+.51*np.cos(t*29-.84)+.31*np.cos(83*t)+.17*np.sin(157*t)
            grain = self.rand.random(q.shape,dtype='f')-.5
            nick = .27*np.sin(50*t+q)+.13*np.cos(149*t+q*.51)+.11*np.sin(347*t+q*1.3)+.082*grain
            d = q-138.46+nick
            m = np.exp(-np.abs(d)*np.maximum(.35,1.25-.48*k))
            damage = np.maximum(0.,np.minimum(1.,.28-k*.19+grain*.66))
            self.apply(p,0,(.53+.16*k+.22*grain)*m)
            self.apply(p,1,m*damage)
            # Enamel crowning the spinning is abraded by broken lengths.
            rubbed = (.42+.27*np.sin(t*8)+.28*np.sin(16*t+d)+.31*np.sin(t*39+.5*d)+.14*grain)
            self.apply(p,0,rubbed*np.exp(-((d-1.27)/.79)**2))
        for a in (18.,37.,94.,131.,135.,138.,150.,159.,159.4,163.,164.,167.,
                  193.,194.,194.7,198.,220.,230.,243.,264.,269.,270.,281.,308.,328.,353.):
            b = radians(a)
            radius = r.uniform(137.28,138.57)
            X,Y = radius*cos(b),radius*sin(b)
            w = r.uniform(.25,.85)
            l = r.uniform(.48,2.1)
            self.dot(0,X,Y,l*1.4,w*1.47,b+pi/2,.62,.21)
            self.dot(1,X,Y,l,w,b+pi/2,1.22,.25)
            for _ in range(r.randint(3,8)):
                X,Y = r.gauss(X,.79),r.gauss(Y,.6)
                self.dot(0,X,Y,r.uniform(.11,.56),r.uniform(.1,.31),b+pi/2,r.uniform(.24,.85),.16)

    def index(self):
        # Small rubbed location mark. D for the starboard side and 18
        # for the station in the shared row. A reconstruction, 4.6 mm high.
        u,v,p = self.patch(-88.,-6.,14.,6.)
        a = radians(-2.4)
        X,Y = u*cos(a)+v*sin(a),v*cos(a)-u*sin(a)
        lines = (
            ((-5.,-.04),(-10.7,-.04)),((-8.48,1.12),(-10.79,0.),(-8.55,-1.29)),
            ((-2.39,1.21),(-1.33,1.99),(-1.33,-1.96)),
            ((1.98,2.),(1.16,2.),(.66,1.48),(.66,.62),(1.26,.035),(2.27,.035)),
            ((2.65,2.),(3.1,1.49),(3.1,.6),(2.48,0.),(3.18,-.59),(3.18,-1.39),(2.66,-2.),(2.42,-2.)),
            ((1.8,-2.),(1.05,-2.),(.52,-1.52),(.52,-.57),(1.26,.035)),
            ((7.4,-1.97),(6.67,-1.97),(6.67,2.),(7.4,2.)),
            ((8.3,2.),(9.26,1.16),(9.26,-1.04),(8.3,-1.97)))
        dist = np.full_like(X,10.)
        for trace in lines:
            for (x,y),(xx,yy) in zip(trace,trace[1:]):
                dx,dy = xx-x,yy-y
                t = np.clip(((X-x)*dx+(Y-y)*dy)/(dx*dx+dy*dy),0.,1.)
                d = np.hypot(X-x-t*dx,Y-y-t*dy)
                dist = np.minimum(dist,d)
        alpha = np.clip((.386-dist)*9.,0.,1.)
        grain = self.rand.random(X.shape,dtype='f')
        rub = (.85+.102*np.sin(2.8*X-Y)+.089*np.cos(7.*X+4*Y)+.29*(grain-.5))
        # Patches that came off with the masking tape.
        for j in range(39):
            x,y = self.r.uniform(-10.8,9.3),self.r.uniform(-2.31,2.31)
            d = np.hypot((X-x)/self.r.uniform(.21,1.09),(Y-y)/self.r.uniform(.08,.44))
            rub -= np.maximum(0.,1.-d)
        self.apply(p,0,np.maximum(0.,.79*alpha*rub))

    def pad_edge(self):
        # Two folds of a chamois have left a broken deposit on the near
        # return. Keep a broad space open between this and the far wipes.
        r = self.r
        for x,y,radius,ang,half,width in ((11.,26.,121.,-111.,.402,6.1),
                                           (12.,22.,119.,-126.,.24,2.24)):
            t = radians(ang)
            X,Y = x+radius*cos(t),y+radius*sin(t)
            u,v,p = self.patch(X,Y,54.,40.)
            U,V = u+X-x,v+Y-y
            q = np.hypot(U,V)
            a = np.arctan2(V,U)-t
            d = q-radius+.26*np.sin(a*21.)+.08*np.cos(a*44.)+.06*np.sin(a*94.+1.46*q)
            fade = np.clip((1.-(a/half)**2),0.,1.)**1.44
            mask = np.exp(-(d/width)**2)*fade
            grain = self.rand.random(q.shape,dtype='f')-.5
            rag = .7*np.cos(d*3+.29*np.sin(a*14))+.57*np.sin(d*6.2)+.34*np.sin(d*12+.38*np.cos(a*6))
            rag += .41*np.cos(d*.93+1.77)+.73*grain+.27*np.sin(d*25)
            src = (.077+.086*rag)*mask
            self.apply(p,0,src)
            self.apply(p,2,src*1.78)
            for k in range(6):
                v = r.uniform(-.006,.008)
                f = r.uniform(.41,.87)
                line = np.exp(-((d+width*.51+.112*k)/r.uniform(.061,.144))**2)
                g = np.clip((1.-((a+v*k)/(.93*half))**2),0.,1.)
                self.apply(p,0,line*f*g*g*(.48+grain*.82))
        # A skim, then a deeper score just as the screw was seated.
        for x,y,a,L,w,depth,bend in ((-39.,-49.,-.46,34.,.17,.38,-2.4),
                                     (-37.,-51.,-.46,25.,.083,.46,-1.49),
                                     (32.,-67.,1.01,11.,.127,.344,.62),
                                     (32.,-64.,1.08,6.3,.106,.328,.36)):
            self.swipe(0,x,y,a,L,w,depth,bend,.36)
            self.swipe(1,x-.173*sin(a),y+.173*cos(a),a,L,w*.7,depth*1.77,bend,.49)

    def key_sweep(self):
        # A bit of grit on the key has drawn an intermittent arc round
        # the lifting point. The end breaks into two fine, shallower cuts.
        u,v,p = self.patch(0.,0.,43.,43.)
        t = np.arctan2(v,u)
        r = np.hypot(u,v)
        jag = .121*np.sin(11*t+.4)+.034*np.cos(54*t)
        grain = self.rand.random(r.shape,dtype='f')-.5
        for radius,mid,half,w,force in ((29.64,-.942,.656,.144,.426),
                                   (30.29,-1.176,.323,.137,.339),
                                   (31.12,-1.375,.229,.139,.283),
                                   (32.3,-.198,.379,.106,.21)):
            d = r-radius+jag+(.382-.376*(t-mid)**2)
            fade = np.clip(1.-((t-mid)/half)**2,0.,1.)**.72
            grade = .82+.22*np.sin(23*t)+.19*np.cos(65*t)+.56*grain
            pressure = force*fade*grade*np.clip(.89+.44*np.cos(14.*t)+.249*np.sin(36.*t),.0,1.)
            self.apply(p,0,pressure*np.exp(-(d/w)**2))
            self.apply(p,1,1.23*pressure*np.exp(-((d-.321)/w)**2))
            self.apply(p,2,pressure*np.exp(-(d/.91)**2)*.64)
        # A softer residue on the right side of the plug.
        for j in range(12):
            t = self.r.gauss(.031,.013)
            x,y = self.r.uniform(14.4,19.9),self.r.gauss(-5.42,2.37)
            length = self.r.uniform(14.,38.)
            w = self.r.uniform(.2,.96)
            self.swipe(2,x,y,t,length,w,.133,.622,.42)
            self.swipe(0,x,y,t,length,w*.36,.151,.503,.46)

    def key_marks(self):
        # The edge of the driver just reaches the plug face on the pull
        # stroke. Scored steel shows through the oxide along one bank.
        a = atan2(-1.,2.)
        c,s = cos(a),sin(a)
        def score(x,y,t,length,width,depth,bend):
            X,Y = c*x-s*y,s*x+c*y
            self.swipe(0,X,Y,t+a,length,width,depth,bend,.45)
            self.swipe(1,X-.22*sin(a+t),Y+.22*cos(a+t),t+a,length,
                       width*.65,depth*.93,bend,.56)
            self.swipe(2,X,Y,t+a,length,width,depth,bend,.17)
        for params in ((9.45,-2.48,-2.19,6.6,.22,1.,.81),
                       (8.97,-2.91,-2.21,5.1,.107,.76,.45),
                       (9.04,-3.89,-2.28,3.2,.125,.93,.42),
                       (-9.81,2.54,1.24,4.05,.197,.937,-.47),
                       (-10.17,2.71,1.2,3.3,.12,.8,-.54),
                       (-3.14,5.62,.23,9.94,.11,.41,-.358)):
            score(*params)
        x,y,p = self.patch(0.,0.,18.,18.)
        a = np.arctan2(y,x)
        r = np.hypot(x,y)
        f = np.cos(5*a)+.80*np.cos(9*a-.38)+.64*np.sin(a*19)+.33*np.cos(51*a)
        g = self.rand.random(r.shape,dtype='f')
        dust = np.exp(-((r-13.211+.137*f)/.886)**2)
        self.apply(p,0,dust*np.maximum(0.,.16+.166*f+.328*(g-.47)))
        # A few pits, mostly at one end of the slot.
        for j in range(27):
            u,v = self.r.gauss(5.4,2.23),self.r.gauss(-7.27,1.19)
            w = self.r.uniform(.081,.269)
            self.dot(0,c*u-s*v,s*u+c*v,1.18*w,w,-.379,self.r.uniform(.33,.794),.21)

    def socket_edge(self,x,y,r,angle,arc,loss):
        # The primer breaks along the edge where a wrench was levered
        # against the painted aperture. The steel lip shines through.
        X,Y,p = self.patch(x,y,r+6.,r+6.)
        a = radians(angle)
        u,v = X*cos(a)+Y*sin(a),Y*cos(a)-X*sin(a)
        t = np.arctan2(v,u)
        f = np.clip(1.-(t/arc)**2,0.,1.)
        d = np.hypot(u,v)-r
        rag = .22*np.cos(v*2.9+u)+.17*np.sin(v*4.8-u*2.3)+.13*np.cos(v*7.+u*4.57)
        grit = self.rand.random(t.shape,dtype='f')-.5
        w = loss*(.79+.21*np.cos(v*1.14)+.32*np.cos(v*.72)+.21*np.sin(3.11*v))
        depth = d + rag + .287*grit - f*w
        dark = np.exp(-np.abs(depth)/(.451+.164*np.cos(1.18*v)))
        self.apply(p,0,(.889+.41*grit)*dark*f**.31)
        self.apply(p,1,np.clip(.81-depth*2.7,0.,1.)*np.clip((d+.211)*1.8,0.,1.)*
                   (.961+.29*grit+.139*np.sin(v*2.31))*f**.21)
        for j in range(17):
            b = a+self.r.gauss(.0,arc*.73)
            r0 = r+loss+self.r.expovariate(1.43)
            self.dot(0,x+r0*cos(b),y+r0*sin(b),self.r.uniform(.086,.36),
                     self.r.uniform(.083,.22),b+pi/2,self.r.uniform(.4,.92),.2)

    def image(self):
        im = bpy.data.images.new('COVER_Service',width=SIZE,height=SIZE,alpha=False)
        im.colorspace_settings.name = 'Non-Color'
        self.m[:,:,3] = 1.
        np.clip(self.m,0,1,out=self.m)
        im.pixels.foreach_set(self.m.ravel())
        im.update()
        im.pack()
        return im


def bake(bolts,angles):
    wear = Wear()
    for i,((x,y),angle) in enumerate(zip(bolts,angles)):
        wear.socket(i,x,y,8.08,radians(angle))
    wear.socket(8,0.,0.,15.83,atan2(-1.,2.))
    wear.scuffs()
    wear.handling()
    wear.perimeter()
    wear.index()
    wear.pad_edge()
    wear.key_marks()
    wear.socket_edge(0.,0.,15.87,34.,.293,1.49)
    wear.socket_edge(0.,0.,15.87,143.,.225,1.02)
    for index,ang,span,depth in ((2,212.,.419,1.417),(3,303.,.353,.92),
                                 (5,35.,.51,1.24),(0,112.,.39,1.13)):
        wear.socket_edge(*bolts[index],8.11,ang,span,depth)
    wear.key_sweep()
    return wear.image()
