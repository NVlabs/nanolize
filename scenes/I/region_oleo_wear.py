"""Service history of the two metal sleeves, laid out in mm from the lathe.

Bake the small masks once. One unrolled chart per piece, the seam outboard.
R = plating breaking through, G = grease & ingrained dirt, B = tooth of the
turned surface. The soil follows joints and tools, even at subframe times.
"""
import math
import bpy
import numpy as np
import assets
import shared

W,H = 4096,1024
ETCHES = 235
SPECKS = 830
TWO_PI = 2*math.pi
UV_LAYER = 'OLEO_Turning'


def uv(mesh, slides, stop=315.):
    # Per-loop for the seam. All charts share the same centreline.
    v = np.empty(len(mesh.vertices)*3, 'f')
    mesh.vertices.foreach_get('co',v)
    x,y,z = v.reshape(-1,3).T
    u = np.arctan2(x,-y) / TWO_PI + .5
    z=z*1000
    if slides:
        # Fold the chart over the top so a full turn on a horizontal face
        # spans more than one row. The joint behind the stop is invisible.
        radius=1000*np.sqrt(x*x+y*y)
        z=z+unit((z-stop+6)/3)*unit((147-radius)/28)*11.5
    else:
        # Bottom of the scraper, including the near edge of the grease groove.
        radius=1000*np.sqrt(x*x+y*y)
        z=z-unit((16-z)/3.)*unit((154-radius)/20.)*3.8
    t = .5*np.clip((z+8)/(336 if slides else 256),.001,.999)
    if slides:
        t += .5
    idx = np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',idx)
    pairs = np.stack((u,t),axis=-1)[idx]
    # Unwrap the few faces crossing atan's branch.
    start = np.empty(len(mesh.polygons),'i')
    mesh.polygons.foreach_get('loop_start',start)
    shortcut = np.repeat(pairs[start,0],np.diff(np.append(start,len(idx))))
    pairs[:,0]-=np.round(pairs[:,0]-shortcut)
    layer = mesh.uv_layers.new(name=UV_LAYER,do_init=False)
    layer.data.foreach_set('uv',pairs.ravel())


def photo(set_name,map_name):
    # Own the temporary datablock. No changes to any other package's image.
    im=bpy.data.images.load(assets.path(set_name,map_name),check_existing=False)
    try:
        im.name='OLEO_Source_'+set_name
        im.colorspace_settings.name='Non-Color'
        pixels = np.empty(len(im.pixels),dtype='f')
        im.pixels.foreach_get(pixels)
        return pixels.reshape(im.size[1],im.size[0],4)[:,:,0].copy()
    finally:
        bpy.data.images.remove(im)


def unit(a):
    return np.clip(a,0.,1.)


class Marks:
    def __init__(self, source, seed, sliding):
        self.rng = np.random.default_rng(seed)
        self.circ = TWO_PI*170
        self.height = 336 if sliding else 256
        self.dx = self.circ/W
        self.dy = self.height/H
        self.x=((np.arange(W,dtype='f')+.5)-W/2)[None,:]*self.dx
        self.z=(np.arange(H,dtype='f')+.5)[:,None]*self.dy-8
        # The source maps cover about the visible half. Put the join on the back.
        def take(img, off):
            row = (np.arange(H)+off+(H if sliding else 0))%len(img)
            col = (np.arange(W)+W//4)%len(img)
            return img[row[:,None],col]
        turn,streak,scale,print_ = source
        self.lap = take(turn,356)
        self.grunge = take(scale,96)
        self.drag = take(streak,19)
        self.print_ = print_
        self.wear = np.zeros((H,W),'f')
        self.soil = unit((self.grunge-.136)*1.03+(self.drag-.153)*.84)
        self.relief = unit(.52+(self.lap-.575)*.69+(self.grunge-.131)*1.24-
                           .49*(self.drag-.134)+.038*self.rng.standard_normal((H,W),dtype='f'))
        self.grain = unit(1.1-1.7*self.grunge+.9*(self.lap-.54)-1.98*self.drag)
        self.bite = unit(3.9*self.grunge+2.2*self.drag-.43)

    def patch(self,x,y,w,h):
        a=max(0,int((x-w)/self.dx+W/2))
        b=min(W,int((x+w)/self.dx+W/2+1.99))
        c=max(0,int((y+8-h)/self.dy))
        d=min(H,int((y+8+h)/self.dy+1.99))
        return np.s_[c:d,a:b],self.x[:,a:b]-x,self.z[c:d,:]-y

    def rings(self,items,channel):
        for z,half,coverage in items:
            s,_,y=self.patch(0,z,self.circ*.5,half*1.9)
            body=unit(1-abs(y+half*(self.grunge[s]-.13)*3.1)/half)
            alpha=body*(.23+1.09*channel[s])*abs(coverage)
            (self.wear if coverage>0 else self.soil)[s]+=alpha

    def oval(self,x,y,w,h,amount,slope=0):
        s,u,v=self.patch(x,y,w*1.8,h*1.6+w*abs(slope))
        d = np.sqrt((u/w)**2+((v-u*slope)/h)**2)
        a = unit(1.68*(1-d)+(self.lap[s]-.5)*.91)
        if amount>0:
            self.wear[s]+=amount*a*self.grain[s]
        else:
            self.soil[s]+=(-amount)*a*(.47+1.09*self.bite[s])

    def scratch(self,x,z,length,slope,thick,amount,curve=.0):
        s,u,v=self.patch(x,z,length*.61,length*abs(slope)+abs(curve)+thick+1)
        if not u.size or not v.size:
            return
        t = u*(2./length)
        p = abs(v-slope*u-curve*(1-t*t)+thick*(self.grunge[s]-.13))
        a = unit((1.-p/thick)*1.7)*unit((1.-abs(t))*3)
        if amount<0:
            self.soil[s] -= amount*a
            self.relief[s] -= .1*a
        else:
            self.wear[s] += amount*a*self.grain[s]
            self.relief[s] -= .23*amount*a

    def abrasions(self,z0,z1):
        # Short sets of parallel scoring from the same tool, some long tangents.
        rng=self.rng
        for j in range(ETCHES):
            x=rng.uniform(-self.circ*.5,self.circ*.5)
            z=rng.uniform(z0,z1)
            slope=rng.normal(0,.27) if j%3==0 else rng.normal(0,.048)
            length=rng.uniform(2,19)*(2.3 if j%13==3 else 1)
            for k in range(3 if j%6==0 else 1):
                self.scratch(x+rng.normal(),z+k*rng.uniform(.39,1.4),length*rng.uniform(.6,1.31),
                             slope,rng.uniform(.14,.39),rng.uniform(.18,.77)*(-1 if j%4==0 else 1),
                             rng.uniform(-.32,.44))
        for j in range(SPECKS):
            x=rng.uniform(-.49*self.circ,.49*self.circ)
            z=rng.uniform(z0,z1)
            size=rng.uniform(.16,.86)
            self.oval(x,z,size,rng.uniform(.41,1.2)*size,rng.uniform(-.88,-.22))
            if j%3==0:
                self.oval(x,z-.41*size,size*.81,.36*size,.74)

    def flank(self,az,stations):
        """Displaced grease and burnishing from the removal of the ring.
        Keep a clear expanse of the turned shoulder. The bright arcs only
        occur on the side the tool approaches from.
        """
        rng=np.random.default_rng(7294)
        # One flattened track left by the hook spanner on the inboard land.
        self.oval(-56.,28.,18.,7.85,-.61,-.27)
        self.oval(-58.,27.6,19.,7.,.57,-.27)
        for j in range(13):
            u=-48.6+rng.uniform(-3.,7.)
            v=28.75+rng.normal(0,2.45)
            length=rng.uniform(6.,22.)
            self.scratch(u,v,length,-.24,.18+rng.uniform(0,.33),
                         (1.39 if j%3 else -.69),-.36)
        for a,z,q in [(-50.3,31.4,1.),(-49.2,29.9,.5),(-61.2,32.5,.4)]:
            self.scratch(a,z,9.,-.29,.7*q,1.67,.68)
            self.scratch(a,z+.69,9.,-.29,.37*q,-1.07,.68)

        # Coked oil packed under the screw heads. A small radial fan at the
        # bottom of each counterbore, rubbed back at the replacement head.
        for j in (0,1,2,9):
            x=stations[j]*170
            s,u,v=self.patch(x,40.5,29,24)
            d=np.hypot(u,v)
            phi=np.arctan2(-u,v)
            lower=unit((-v-1)/8.)
            q=rng.uniform(1.8,3.5)
            old=.33 if j==1 else 1.
            fan=unit(.5+.32*np.cos(phi*3+q)+.21*np.sin(phi*9-q))
            self.soil[s]+=unit(1.-abs(d-15.)/5.)*(.15+lower*fan)*old*(.73+self.bite[s])
            self.soil[s]+=unit(1.-abs(d-10.03)/1.6)*(.26+.94*lower)*old
            self.soil[s]+=unit(1.-abs(d-6.9)/1.13)*(.45+fan)*old
            self.soil[s]+=unit(1.-d/4.48)*.86*old
            self.wear[s]+=unit(1.-abs(d-5.5)/.91)*fan*self.grain[s]*1.5
            scrape=unit(1.-abs(d-17.92+.49*np.sin(3*phi))/.53)
            self.wear[s]+=scrape*unit((-u+v-4)/12)*self.grain[s]*old
            self.relief[s]-=.23*scrape*unit((-u+v-4)/12)*old
            for _ in range(28):
                theta=rng.normal(-1.48,.72)
                radius=rng.normal(16.58,2.1)
                sz=rng.uniform(.2,.97)
                self.oval(x+radius*math.cos(theta),40.5+radius*math.sin(theta),sz,
                          sz*rng.uniform(.8,1.59),-old*rng.uniform(.32,1.24))
        for u,z,r in [(-91.,10.3,4.1),(-37.,12.6,6.8),(15.,9.32,3.5),(29.,9.1,2.1),
                      (67.,12.8,4.8),(166.,10.1,12.6)]:
            self.oval(u,z,2.2*r,1.86,-.66)
            for _ in range(13):
                self.oval(rng.normal(u,r),rng.normal(z,1.45),rng.uniform(.15,.94),
                          rng.uniform(.17,.7),rng.uniform(-1.14,.37))
        # Shank of the key skated along one quadrant, a nick in the rim.
        self.scratch(-19.7,45.78,5.,.45,.64,1.43,-.2)
        self.scratch(-20.2,46.43,5.2,.45,.32,-1.2,-.2)
        self.scratch(-25.4,54.43,6.25,.51,.37,1.48,.56)
        self.scratch(-26.03,55.19,7.8,.44,.26,1.46,.31)
        # A crease and two drags left on the edge by a rag.
        for j in range(7):
            self.scratch(-31.+rng.normal(0,4),98.8+rng.normal(0,.89),rng.uniform(13,31),
                         -.285+rng.normal(0,.012),rng.uniform(.13,.47),rng.uniform(.61,1.01),.67)
        self.oval(-33.2,97.6,32.,6.8,.296,-.285)
        self.oval(-44.,101.1,20.,4.,-.42,-.285)
        # Dust hemmed in around the lacquer and a few remnants of a former
        # reading, mostly scraped off before the current mark was made.
        self.oval(6.6,40,8.3,19.4,-.41,.12)
        self.oval(10,73.2,6.2,11.8,-.39)
        self.scratch(8.5,44.8,26.7,.42,.59,1.81,.77)
        self.scratch(10.4,44.04,21.,.44,.32,1.05,.81)
        self.scratch(9.24,45.56,23.,.43,.31,-1.01,.72)
        # Slight seep from the split. Dirt and oil are carried aft.
        s,u,v=self.patch(24.65,40,24.,20.5)
        bleed=unit(1.-abs(u)/(3.6+.58*np.sin(3*v)+1.15*np.cos(.37*v)))
        self.soil[s]+=bleed*(.18+1.1*self.bite[s])
        self.oval(25.,22.5,9.,2.,-.94,-.09)
        for x,z,w,h in [(52,21,11,1.9),(-25,63,13,2.51),(91,26,4,2.8),(-73,66,25,2.11)]:
            self.oval(x,z,w,h,-.71,-.11)
        # A thin dark crescent on one side of the charging port. Its wet
        # tail winds down to the edge, interrupted by the turned bead.
        self.oval(-71.,138.,5.,13.,-.52,-.28)
        self.oval(-58.,131.,18.,2.81,-.85,-.17)
        self.oval(-41.,124.1,6.,10.,-.63)
        for _ in range(39):
            x=rng.normal(-44.,8.75)
            z=rng.normal(124.,2.7)
            r=rng.uniform(.23,1.01)
            self.oval(x,z,r*.67,r,-rng.uniform(.22,.95),-.18)
        # Drag from seating the link, only the very edge escapes the lug.
        self.oval(-123,100,21,19,-.57,.27)
        self.oval(-127,94,21,14,.58,.27)
        for i in range(8):
            self.scratch(-112+rng.normal(0,3),93+i*1.5,17,.25,.28,.88,-.22)

    def pin_wear(self,pin):
        # At the lower collar, a round bar levers against one flank of
        # the cross-hole and slides away with a small spray of scoring.
        x=pin*170
        rng=np.random.default_rng(73)
        self.oval(x-9,272,12.,5.,-.65,.42)
        self.oval(x+2,268,9.,3.8,-.54)
        self.oval(x-11,272,6.,2.,1.16,.42)
        for i in range(9):
            self.scratch(x-10+rng.normal(),271+rng.normal(0,1.9),rng.uniform(5,18),
                         .42+rng.normal(0,.05),rng.uniform(.18,.49),rng.uniform(.67,1.46),-.42)
        self.scratch(x-14.,272.7,12.,.47,.38,-.86,-.68)
        self.scratch(x+14.,283.6,21.,.29,.49,1.35,-.83)
        self.scratch(x+16.,283.4,24.,.289,.23,1.02,-.81)
        self.scratch(x+4.,265.3,8.,.49,.44,-.83)
        for _ in range(41):
            u=x+rng.normal(3.9,4.68)
            v=rng.normal(266,3.43)
            r=rng.uniform(.19,1.07)
            self.oval(u,v,r*.91,r*.77,rng.uniform(-1.4,-.43))
        self.oval(-42.,280.,9.,17.,-.4,.74)
        self.oval(-39.,283.,7.,13.,.25,.79)
        self.oval(76.,298.,15.,5.,-.42,-.17)
        self.oval(-51.,254.,26.,1.6,-.68,.045)

    def gland(self,az,count,port,stations):
        # A satin forging above the turned neck. Less linear grain here.
        satin = unit((self.z-125)/14.)*unit((227-self.z)/10.)
        self.relief += satin*(.59*(self.lap-.575)*-1.+.76*(self.drag-.136)
                               +.22*(self.grunge-.13))
        self.soil += satin*unit((self.drag-.14)*2.8)

        self.rings([(6,9,-1.2),(14,5.6,-.82),(17.9,7,-.57),(64.5,4.7,-.56),
                    (77.5,2.85,-.74),(108,11,-.21),(119,5,-.55),
                    (135,9,-.33),(218,9,-.32),(242,6,-.37)],self.bite)
        self.rings([(10,1.6,.64),(22,2.1,.61),(59.9,1.8,.47),(62.7,.78,.53),
                    (69,2.5,.51),(79.56,.89,.42),(127,2.1,.7),(132,2.4,.48),
                    (223,1.5,.3),(230,2.7,.6)],self.grain)
        for j in range(count):
            x=((stations[j]+math.pi)%TWO_PI-math.pi)*170
            s,u,v=self.patch(x,40.5,22,23)
            d=np.hypot(u,v)
            self.wear[s]+=unit(1-abs(d-15.4)/1.72)*self.grain[s]*.92
            self.soil[s]+=unit(1-abs(d-13.63)/3.1)*(.52+self.bite[s])*.57
            self.oval(x+1,26,6.4,5.87,-.48,-.31)
            self.oval(x-26.4,22.6,6.,1.64,.9)
        # Nicks in the flats run to feather ends in the surrounding oxide.
        for a,z,length,rake in [(az-.149,22.63,5.7,-.33),(az-.126,22.25,4.9,.16),
                                (stations[count-1]+.185,60.65,5.1,.44)]:
            self.scratch(a*170,z,length,rake,.84,1.36,-.36)
            self.scratch(a*170,z+.92,length*.79,rake,.31,.84)
            self.scratch(a*170+1.3,z-1.02,length*.67,rake,.25,-.61)
            if z>40:
                self.scratch(a*170+3.5,z-2.51,10.8,-.66,.46,1.56,-.6)
                self.scratch(a*170+3.1,z-3.5,7.8,-.67,.24,.93,-.38)
                self.scratch(a*170-1.,z+1.18,5.8,-.7,.37,.66)

        for slot in [az-.243,az-.243+math.pi]:
            self.oval(slot*170,31.88,9.9,3.7,-.85)
            self.scratch(slot*170-6.6,30.53,4.9,1.42,.52,.85,.55)
            self.scratch(slot*170-5.,32.61,9.,.24,.27,.8,-.51)
            self.scratch(slot*170+5.1,32.94,6.,-.66,.38,1.21,.82)
            self.scratch(slot*170+9.08,28.4,6.5,.92,.47,.65,.94)
            self.scratch(slot*170+9.42,29.8,5.2,.78,.4,.59,1.04)
        # Lug pads, two pressured rubs with the burnish inside a grime halo.
        for x in (-172,-362):
            self.oval(x,92,40,23,-.82)
            self.oval(x-3,92,37,18,.98)
            for j in range(7):
                self.scratch(x+self.rng.normal()*4,81+j*3,39,-.08,.59,.75)
        # Grease port. A little bleed below the plug and an old wrench arc.
        s,u,v=self.patch(port*170,163,45,42)
        dist=np.hypot(u,v)
        self.soil[s]+=unit(1-abs(dist-15.5)/6.)*(.68+.7*self.bite[s])
        self.wear[s]+=unit(1-abs(dist-20.1)/1.84)*self.grain[s]*unit((-u-v)/10)
        a = unit((-v-13)/19.7)
        path = 4.+4.9*a+24*a**2.75
        self.soil[s]+=unit(1.-abs(u-path)/(6.+12*a))*unit((1-a)*4)*unit(a*5)*(
                       .35+self.bite[s]*.8)
        self.oval(-48,137,16,2.4,-.37,-.16)
        self.oval(-65,130,12,1.9,-.35,-.04)
        self.scratch(-91.3,147.4,16.5,-.53,.38,.81,-1.35)
        self.scratch(-92.8,146.4,14.3,-.56,.21,.52,-.97)
        self.thumb()
        self.abrasions(17,245)
        self.flank(az,stations)
        self.retainers(stations)

    def retainers(self,stations):
        """The old socket has shed oxide along the path of a slipped key.
        Break the light on the chamfer below where the tool bore down."""
        rng=np.random.default_rng(10376)
        x=stations[0]*170
        s,u,v=self.patch(x,40.5,30,24)
        r=np.hypot(u,v)
        a=np.arctan2(v,u)
        freckle=rng.random(r.shape,dtype='f')
        sector=unit((np.cos(a+1.17)-.38)*2.3)
        # The residue is heaviest in the bight behind the washer.
        lip=unit(1-abs(r-14.27)/3.37)
        oil=lip*sector*unit(.69+4.*(self.drag[s]-.13)+.44*freckle)
        self.soil[s]+=oil
        self.wear[s]*=1.-oil
        self.relief[s]+=oil*(.32*freckle-.04)
        # Abraded arc on the outer land facing the tool.
        arc=unit((np.cos(a-2.39)-.71)*5.4)
        for rad,width,amt in [(16.48,.53,.59),(17.08,.42,1.3),(18.47,.25,.74)]:
            track=arc*unit(1.-abs(r-rad-.34*np.sin(5*a)-.18*freckle)/width)
            self.wear[s]+=amt*track
            self.relief[s]-=.27*track
        for i in range(17):
            angle=rng.uniform(-2.36,-.58)
            rad=rng.normal(16.5,1.32)
            q=rng.uniform(.19,.81)
            self.oval(x+rad*math.cos(angle),40.5+rad*math.sin(angle),q,q*1.7,-1.1)
        for a,b,c in [(x-12,47.6,14.7),(x-14.1,48.9,9.2),(x-11.7,46.3,7.7)]:
            self.scratch(a,b,c,-.43,.39,1.48,.48)
            self.scratch(a,b+.46,c*.92,-.43,.25,-1.19,.46)

        # Patches of bluing remain between the rubbed sections of the rim.
        for start,z,width in [(-97.,21.5,23.),(-77.,23.2,9.),(-11.,21.7,13.),
                              (40.,22.,6.),(66.,21.8,17.),(117.,21.,7.),
                              (47.,61.,14.),(-53.,60.2,11.)]:
            s,u,v=self.patch(start,z,width*1.4,4.6)
            mark=unit(2.2-2*(u/width)**2-abs(v-.036*u)/1.35)
            mark*=unit(.46+2.27*(self.grunge[s]-.11)+.4*rng.random(mark.shape))
            self.wear[s]*=1.-mark
            self.soil[s]+=.84*mark
            self.relief[s]-=.18*mark
            for i in range(11):
                size=rng.uniform(.22,.79)
                self.oval(start+rng.normal(0,width*.52),z+rng.normal(0,1.32),
                          size*1.8,size, rng.choice((-1.,-.8,1.23)))

    def thumb(self):
        # The pad has curved through the dust immediately aft of the service port.
        s,u,v=self.patch(-35,184,39,28)
        d = v-.18*u+.0108*u*u
        trail = unit((u+26)/33.)
        arc = d + 1.56*np.sin(.14*u)+1.11*(self.drag[s]-.19)
        edge = np.hypot((u-1)/30.4,arc/(7.6+5.25*trail))
        a = unit(5.2*(1-edge)+self.lap[s]-.45+1.65*(self.grunge[s]-.14))
        a *= (.31+.76*trail) * (.74+.26*np.cos(.87*arc+.8*np.cos(1.71*arc))**2)
        ix = ((u+17)*9.4+464).astype('i')
        iy = np.clip((d*9.4+805).astype('i'),0,2047)
        ridge = self.print_[iy,ix]
        a*=unit(.71+.25*np.sin(arc*.886+.27*np.cos(u*.43))+.54*self.grain[s]-.35*self.bite[s])
        self.wear[s]+=a*(.088+.438*ridge)
        # Dust dragged out behind the thumb in a few broken streaks.
        drag=unit((u+35)/11)*unit((-u-3)/14)*unit(1-abs(arc)/10)
        self.soil[s]+=drag*(.24+.11*np.cos(arc*3))+drag*.42*self.bite[s]
        self.wear[s]+=drag*(.18+.09*np.cos(arc*2.7))*self.grain[s]
        self.soil[s]=self.soil[s]*(1-.91*a)+a*.15*ridge
        self.soil[s]+=unit(1-abs(edge-1.)*4.16)*.48*self.bite[s]*trail
        self.soil[s]+=unit(1.-abs(arc+8.7)/1.9)*unit((u+26)/14.)*unit((25-u)/18.)*.37*self.bite[s]
        self.relief[s]+=a*(.96*ridge-.235)

    def socket(self):
        """Displaced dirt at the transverse bearing and on the turned neck."""
        # Darkening fades away from the nominal 126 mm hinge. A wider
        # bloom at the very top where expelled grease can collect grit.
        s,u,v=self.patch(0,76,276,76)
        x=142*np.sin(u/170)
        d=np.hypot(x,v+76)
        hood=unit((v+76)/73.)*unit((148-v-76)/14.)
        self.soil[s]+=unit(1-abs(d-128)/16)*hood*(.42+self.bite[s]*.82)
        self.wear[s]+=unit(1-abs(d-139)/8.7)*hood*.26*self.grain[s]
        self.rings([(139.7,6.1,-.39),(146.,1.2,.26),(151.,1.5,-.16),
                    (202.,.83,.2),(211.,6.,-.28),(219.,1.18,.64)],self.grain)

        # Dried wash from the shoulder. A scuffed spot inside that stain.
        s,u,v=self.patch(25,181,125,42)
        sweep = unit((38.-v)/70.)
        drip = u-24.*sweep**1.68-1.68*np.sin(v/12)
        stain = unit(1.-abs(drip+33.)/(17.-11*sweep))*unit(2.12-2.54*sweep)
        stain+=.46*unit(1.-abs(drip-54.)/25.)*unit(2.2-2.17*sweep)
        stain+=.5*unit(1.-abs(drip-3.74)/1.6)*unit(1.7-2.7*sweep)
        self.soil[s]+=stain*(.21+self.bite[s]*.64)
        self.oval(-12,182,24,8,-.34,-.19)
        self.oval(-9,183,18.8,5,.47,-.21)
        for k in range(5):
            self.scratch(-11+1.5*k,181+1.19*k,19+k*1.76,-.21,.45,.53,-1.1)
        self.scratch(41,175,33,.48,.59,-.46,.58)
        self.scratch(41.5,174.44,31.8,.48,.31,.77,.58)
        for j in range(46):
            x=self.rng.normal(-4,21)
            z=self.rng.normal(161,7)
            r=self.rng.uniform(.34,1.63)
            self.oval(x,z,.74*r,r,-self.rng.uniform(.23,.78),.19)

    def stop(self,pin):
        satin = unit((224-self.z)/15)
        self.relief += satin*((self.lap-.575)*(-.51)+.62*(self.drag-.136))
        for x in (pin*170,(pin+math.pi)*170):
            s,u,v=self.patch(x,276,24,21)
            d=np.hypot(u,v)
            self.wear[s]+=unit(1-abs(d-9.4)/1.72)*self.grain[s]*.84
            self.soil[s]+=unit(1-abs(d-7.0)/4.1)*(.45+self.bite[s])*.8
            self.oval(x+2,265,5.9,7.1,-.53,-.51)
        self.rings([(23,21,-.74),(129,18,-.27),(220,9,-.34),(236,5,-.74),
                    (253,4.3,-.83),(301,6.5,-.69),(314,4.7,-.55)],self.bite)
        self.rings([(139,11,.3),(228,4,.43),(243,4,.85),(255,1.7,.54),
                    (297,2.8,.5),(308,3.5,.71),(311,1.7,.71)],self.grain)
        self.oval(-104,282,32,13,.44,.14)
        self.oval(-24,257,20,8,-.45)
        self.oval(-38,302,32,6,-.34)
        self.oval(47,298,21,7,.77)
        for j in range(7):
            self.scratch(-97+self.rng.normal()*4,278+j*1.94,
                         self.rng.uniform(9,36),.14,.29,.8,.33)
        self.abrasions(12,314)
        self.pin_wear(pin)
        self.socket()
        # The annular face turns inward. A few grind rings, one nearly
        # polished through, and dust retained under the chamfer of the ram.
        self.rings([(315.,.86,.85),(317.45,.82,.36),(321.35,.57,.88),
                    (322.66,.47,.53),(324.24,.45,.44)],self.grain)
        self.rings([(316.27,.62,-.46),(319.11,1.,-.61),(325.5,1.6,-1.05)],self.bite)
        self.oval(-146,321,38,3.6,-.47,.035)
        self.oval(112,323,37,3.7,-.57,-.02)

    def write(self,dst):
        dst[:,:,0]=unit(self.wear)
        dst[:,:,1]=unit(self.soil)
        dst[:,:,2]=unit(self.relief)
        dst[:,:,3]=1.


def atlas(seed,az,retainers,port=-.478,pin=-.621,stations=None):
    source = (photo('acg_metal009','disp'),photo('acg_surfaceimperfections003','opacity'),
              photo('acg_metal063','rough'),photo('acg_fingerprints009','opacity'))
    data = np.empty((H*2,W,4),'f')
    fixed=Marks(source,seed,False)
    fixed.gland(az,retainers,port,stations or [az+TWO_PI*j/retainers for j in range(retainers)])
    fixed.write(data[:H])
    del fixed
    slide=Marks(source,seed+21,True)
    slide.stop(pin)
    slide.write(data[H:])
    del slide,source
    image=bpy.data.images.new('OLEO_Service_history',width=W,height=H*2,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(data.ravel())
    image.update()
    image.pack()
    return image


def apply(m,im,amount=1.):
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    p.location=(520,100)
    t.nodes.get('Material Output').location=(840,100)
    def new(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def plug(socket,x):
        if isinstance(x,bpy.types.NodeSocket):
            t.links.new(x,socket)
        else:
            socket.default_value=x
    def linear(x,y,value,factor,bias):
        n=new('Math',x,y)
        n.operation='MULTIPLY_ADD'
        for i,val in enumerate([value,factor,bias]):
            plug(n.inputs[i],val)
        return n.outputs[0]
    def mix(x,y,weight,a,b,mode='MIX'):
        n=new('MixRGB',x,y)
        n.blend_type=mode
        for i,val in enumerate([weight,a,b]):
            plug(n.inputs[i],val)
        return n.outputs[0]
    u=new('UVMap',-1740,720)
    u.uv_map=UV_LAYER
    img=new('TexImage',-1520,720)
    img.image=im
    plug(img.inputs[0],u.outputs[0])
    sep=new('SeparateColor',-1190,720)
    plug(sep.inputs[0],img.outputs[0])
    wear,soil,tooth=sep.outputs[:3]
    wear=linear(-966,1140,wear,.86*amount,0)
    soil=linear(-966,911,soil,.96*amount,0)
    value=linear(-966,682,tooth,1.29*amount,1.04-.64*amount)
    polished=mix(-730,1120,wear,tuple(m.diffuse_color),shared._linear('#C0C3C3'))
    dirty=mix(-481,1040,soil,polished,shared._linear('#503D2E'))
    plug(p.inputs['Base Color'],mix(-260,940,1.,dirty,value,'MULTIPLY'))
    plug(p.inputs['Metallic'],linear(-440,730,soil,-.55,p.inputs['Metallic'].default_value))
    rough=linear(-693,490,tooth,.53*amount,-.255*amount)
    rough=linear(-473,497,wear,-.133,rough)
    rough=linear(-255,474,soil,.119,rough)
    rough=linear(-32,460,rough,1.,p.inputs['Roughness'].links[0].from_socket)
    plug(p.inputs['Roughness'],rough)
    b=new('Bump',29,-355)
    b.inputs['Distance'].default_value=.00021*amount
    b.inputs['Strength'].default_value=.58
    plug(b.inputs['Height'],tooth)
    plug(b.inputs['Normal'],p.inputs['Normal'].links[0].from_socket)
    plug(p.inputs['Normal'],b.outputs[0])


# One revolution of the sliding surface. Unlike the lathe work on the
# nut, this finish is longitudinal. No mapping in camera or world space.
def ram_chart(mesh, radius, height, seed, tracks):
    """Bake the last pass of the scraper into a 1/4 mm chart on the ram.
    R = solids retained by oil, G = scuff / wiped film, B = surface relief.
    Distances are in mm along and across the ram. The centres of both the
    faint torn print and the raised edge of actual oil share a datum.
    """
    w, h, bottom, top = 3072, 2048, 308., 820.
    span = TWO_PI*radius
    dx, dy = span/w, (top-bottom)/h
    rng = np.random.default_rng(seed)
    verts = np.empty(3*len(mesh.vertices),'f')
    mesh.vertices.foreach_get('co',verts)
    x,y,z = verts.reshape(-1,3).T
    uv = np.column_stack((np.arctan2(x,-y)/TWO_PI + .5,unit((1000*z-bottom)/(top-bottom))))
    loops = np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',loops)
    pairs = uv[loops]
    idx = np.empty(len(mesh.polygons),'i')
    mesh.polygons.foreach_get('loop_start',idx)
    first = np.repeat(pairs[idx,0],np.diff(np.append(idx,len(loops))))
    pairs[:,0] -= np.round(pairs[:,0]-first)
    mesh.uv_layers.new(name='OLEO_Travel',do_init=False).data.foreach_set('uv',pairs.ravel())

    x = ((np.arange(w,dtype='f')+.5-w/2)*dx)[None,:]
    y = (bottom+(np.arange(h,dtype='f')+.5)*dy)[:,None]
    dust = np.zeros((h,w),'f')
    film = np.zeros_like(dust)
    relief = np.zeros_like(dust)
    phi = x/radius
    def ribbon(origin,lo,hi):
        # Broken tide marks around the seating end, easing into a clean mirror.
        sl=slice(int((lo-bottom)/dy),int((hi-bottom)/dy))
        p=phi if origin<400 else phi+2.1
        a=(.39*np.sin(4*p)+.19*np.sin(15*p-.6)+.061*np.sin(119*p))
        meniscus=y[sl]-origin-a
        tooth=rng.standard_normal((meniscus.shape[0],w),dtype='f')
        pool=unit(.43+.18*np.cos(7*p-.32)+.24*np.sin(14*p)+.13*np.cos(39*p)
                  +.093*np.sin(128*p)+.13*rng.standard_normal((1,w),dtype='f'))
        if origin>400:
            # Old residue follows the original contact and fades up the ram.
            ridge=unit(1-abs(meniscus+.13+.13*tooth)/(.41+1.61*pool))
            halo=unit(1-abs(meniscus-.74)/(.78+4.4*pool))
            dust[sl]+=unit((ridge*1.18+halo*.24)*(pool+.14*tooth))
            film[sl]+=halo*(.16+.42*pool+.086*tooth)
            relief[sl]+=ridge*.72+halo*.15
        else:
            # Grit held in the sheltered radius at the socket.
            wind=unit(1-abs(phi-.29)/2.3)
            soil=unit(1-meniscus/(5.8+pool*24.))*wind
            crust=unit(1-abs(meniscus-1.32)/(.65+2.3*pool))
            dust[sl]+=unit(soil*(.45+pool*.59+.164*tooth)+.29*crust)
            film[sl]+=soil*(.53+.12*tooth)
            relief[sl]+=soil*(.32+.18*tooth)+.27*crust
    ribbon(315.,bottom,356.)
    ribbon(height,563.,607.)

    # Keep the small satellites independent of the eight axial wipes.
    ejecta=np.random.default_rng(seed+376)
    def dab(u,v,rx,ry,amount,smear=.1,tilt=0.):
        # Coarse agglomerates leave little clear centres under the oil.
        w0=rx+abs(tilt)*ry
        i=max(0,int((u-w0)/dx+w/2))
        j=min(w,int((u+w0)/dx+w/2+1.5))
        k=max(0,int((v-ry-bottom)/dy))
        l=min(h,int((v+ry-bottom)/dy+1.5))
        if k>=l or i>=j: return
        s=np.s_[k:l,i:j]
        d=y[k:l]-v
        along=(x[:,i:j]-u-d*tilt)/rx
        up=d/ry
        q=along**2+up**2
        if rx>.34 and ry<4.:
            # Fused particles and broken rims of evaporated splash marks.
            # Only disturb the spots resolved at the lower end of the ram.
            ang=np.arctan2(up,along)
            q*=1.+.23*np.cos(3*ang+u)+.22*np.sin(5*ang-v)+.11*np.cos(7*ang-u)
            q+=ejecta.normal(0,.071,q.shape)
            rim=unit(1-abs(q-.64)*3.15)
            body=unit((1.-q)*1.94)*(.44+.49*rim+.1*up)
            relief[s]+=.38*rim*amount
        else:
            body=unit((1-q)*1.85)
        dust[s]+=amount*body
        film[s]+=smear*body
        relief[s]+=amount*(body-.45*unit(1-abs(q-.58)*4))
    for n in range(1420):
        if n<840:
            u=rng.uniform(-212,245)
            v=316+rng.exponential(6)
            r=.10+rng.exponential(.38)
        else:
            u=rng.choice((-.58,-.22,.087,.394,.841))*radius+rng.normal(0,6.)
            v=height+rng.normal(0,1.66)
            r=.09+rng.exponential(.21)
        dab(u,v,r,r*rng.uniform(.53,1.38),rng.uniform(.15,.99),.28)
        if r>.79 and v<385:
            for _ in range(ejecta.integers(4,11)):
                a,b=ejecta.normal((.61,.29),(.85,.61),2)
                s=ejecta.uniform(.1,.32)*r
                dab(u+r*a,v+r*b,s,1.14*s,ejecta.uniform(.15,.75),.21)
    # Wind shears a little slurry around the inner toe of the stop.
    for u,v,r in [(-93,317.8,4.6),(-39,316.2,2.),(28,316.3,5.6),(81.,317.9,3.1)]:
        for _ in range(34):
            a=u+r*ejecta.normal()
            z=v+ejecta.normal(0,.84)+.07*(a-u)
            f=ejecta.uniform(.24,1.08)
            dab(a,z,f,f*.74,ejecta.uniform(.19,.66),.26,-.17)
    # A few motes blown against the exposed flanks, off the clean middle.
    for u,v,size in [(-77,410,.53),(-98,365,1.),(89,454,.59),(21,348,.43),
                      (132,542,.62),(61,536,.29),(-33,570,.37)]:
        for _ in range(19):
            a,b=rng.normal(0,4),rng.normal(0,3)
            r=size*rng.uniform(.24,1.07)
            dab(u+a,v+b,r,r*rng.uniform(.68,1.22),rng.uniform(.18,.71),.18,.3)
    # Striae in the ground finish with a few brighter, paired edges where
    # the scraper displaces the haze of oil. Almost all end in the metal.
    for _ in range(116):
        a=rng.uniform(-184,182)
        v=rng.uniform(338,741)
        dab(a,v,rng.uniform(.12,.44),rng.uniform(9.,88.),.018,rng.uniform(.065,.31),rng.normal(0,.0007))
    for az,(low,high,strength) in tracks:
        u=az*radius
        dab(u,(high+low)/2,.58,(high-low)/2,.026,.23*strength)
        for n in range(6):
            v=rng.uniform(low+9,high-9)
            dab(u+rng.normal(0,.36),v,rng.uniform(.18,.45),rng.uniform(2,22),
                rng.uniform(.04,.16),rng.uniform(.18,.44))
            dab(u+rng.normal(0,.12),v,.18,5.,.021,-.19)
    # Narrow bundles of axial wipes where a particle scored
    # the wet film. They open into a softer fan towards the old stop.
    drag=np.random.default_rng(seed+184)
    for u,v,drift in [(-51.,561.,-.012),(-34.,461.,.004),(-23.,568.,-.018),
                      (10.,538.,.012),(38.,574.,.023),(65.,380.,-.006)]:
        for k in range(17):
            start=v+drag.normal(0,12.)
            length=drag.uniform(8,66)
            off=drag.normal(0,2.95)
            dab(u+off,start-length,drag.uniform(.14,.78),length,
                drag.uniform(.006,.055),drag.uniform(.1,.46),drift+.002*off)
            if k%3==0:
                dab(u+off+drift*length,start,.44,drag.uniform(.54,1.7),
                    drag.uniform(.09,.34),.33)
    # Very little of the previous film survives away from the seal.
    # A shallow scalloped runout where it did, along the brightest edge.
    for u,v in [(-30.,height),(-15.,height),(19.,height),(43.,height)]:
        for k in range(50):
            off=drag.normal(0,4.5)
            length=drag.exponential(3.1)+.69
            dab(u+off,v-length,drag.uniform(.16,.84),length+.64,
                drag.uniform(.021,.116),drag.uniform(.09,.45),.006*off)
    data=np.empty((h,w,4),'f')
    data[:,:,0]=unit(dust)
    data[:,:,1]=unit(film)
    data[:,:,2]=unit(.5+.42*relief)
    data[:,:,3]=1.
    image=bpy.data.images.new('OLEO_Wiped_chrome',width=w,height=h,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(data.ravel())
    image.update()
    image.pack()
    return image


def ram_layers(mat,chart):
    t=mat.node_tree
    p=t.nodes.get('Principled BSDF')
    normal=p.inputs['Normal'].links[0].from_socket
    colour=p.inputs['Base Color'].links[0].from_socket
    rough=p.inputs['Roughness'].links[0].from_socket
    def node(name,x,y):
        n=t.nodes.new('ShaderNode'+name)
        n.location=(x,y)
        return n
    def connect(src,dst):
        if isinstance(src,bpy.types.NodeSocket):
            t.links.new(src,dst)
        else:
            dst.default_value=src
    def madd(x,y,a,b,c):
        n=node('Math',x,y)
        n.operation='MULTIPLY_ADD'
        for i,v in enumerate((a,b,c)):
            connect(v,n.inputs[i])
        return n.outputs[0]
    uv=node('UVMap',-934,1240)
    uv.uv_map='OLEO_Travel'
    img=node('TexImage',-707,1240)
    img.image=chart
    connect(uv.outputs[0],img.inputs[0])
    sep=node('SeparateColor',-356,1240)
    connect(img.outputs[0],sep.inputs[0])
    dust,film,relief=sep.outputs[:3]
    m=node('MixRGB',671,859)
    connect(madd(387,938,dust,.92,madd(111,943,film,.14,0.)),m.inputs[0])
    connect(colour,m.inputs[1])
    connect(shared._linear('#59452F'),m.inputs[2])
    connect(m.outputs[0],p.inputs['Base Color'])
    connect(madd(697,471,dust,.203,madd(404,450,film,.118,rough)),p.inputs['Roughness'])
    connect(madd(690,1154,dust,-.69,.964),p.inputs['Metallic'])
    bump=node('Bump',692,-174)
    connect(relief,bump.inputs['Height'])
    connect(normal,bump.inputs['Normal'])
    bump.inputs['Strength'].default_value=.51
    bump.inputs['Distance'].default_value=.000081
    connect(bump.outputs[0],p.inputs['Normal'])
    p.location=(961,600)
    t.nodes.get('Material Output').location=(1271,600)
