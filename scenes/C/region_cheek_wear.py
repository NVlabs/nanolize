"""Starboard service wear. A single packed plate of offsets in object space.

The front 1.92 m uses one texel per mm. Aft of the flight deck the visible
parts are much farther from the lens, so the horizontal scale changes there.
R = pigment loss / deposit. G = change in gloss. B = height of the finish.
"""
from math import sin, cos, pi, hypot
from random import Random
import numpy as np
import bpy
import base

LEFT, SPLIT, LAST = 6.2, 8.12, 12.20
BOTTOM, WIDTH, HEIGHT = -.71, 2880, 1920
CELL = .001
FAR = (LAST-SPLIT)/(WIDTH-1920)
CLEAR = np.array([0.,64/255.,128/255.], dtype=np.float32)


def smooth(q):
    f = np.clip(q, 0., 1.)
    return f*f*(3.-2.*f)


def bell(q):
    return np.exp(-q*q)


class Plate:
    def __init__(self):
        self.rng = Random(376203)
        gen = np.random.default_rng(19730630)
        index = np.arange(WIDTH,dtype=np.float32)+.5
        self.x = np.minimum(index,1920)*CELL+LEFT+np.maximum(index-1920,0)*FAR
        self.z = (np.arange(HEIGHT,dtype=np.float32)+.5)*CELL+BOTTOM
        self.data = np.empty((HEIGHT,WIDTH,4),np.float32)
        self.data[...,:3] = CLEAR
        self.data[...,3] = 1.
        self.grain = gen.normal(0.,.29,(HEIGHT,WIDTH)).astype(np.float32)
        # Clumps break up the fine edge of interruptions in the paint.
        for n,strength,high in ((4,.26,.011),(15,.22,.014),(40,.18,.028),(86,.07,.046)):
            values = gen.standard_normal((HEIGHT//n+2,WIDTH//n+2),dtype=np.float32)
            u,v = np.arange(WIDTH)//n,np.arange(HEIGHT)//n
            t = smooth(np.arange(WIDTH,dtype=np.float32)%n/n)
            q = smooth(np.arange(HEIGHT,dtype=np.float32)%n/n)[:,None]
            a = values[:,u]*(1-t)+values[:,u+1]*t
            wave = a[v]*(1-q)+a[v+1]*q
            self.grain += strength*wave
            # Measured in fractions of a mm. Longer waviness in the sheet,
            # fine orange peel in the lacquer. Bake once for both materials.
            self.data[...,2] += wave*high
            if n>20:
                self.data[...,1] += .034*wave

    def patch(self,x,z,w,h=None):
        if h is None: h=w
        i,j = np.searchsorted(self.x,(x-w,x+w))
        a,b = np.searchsorted(self.z,(z-h,z+h))
        return np.s_[a:b,i:j], self.x[i:j]-x, self.z[a:b,None]-z

    def dab(self,sl,weight,colour,dull,height):
        a = self.data[sl]
        a[...,0] += weight*colour
        a[...,1] += weight*dull
        a[...,2] += weight*height

    def line(self,x,z,dx,dz,r,amplitude,phase,tear=.3):
        # Surface wash starts in a fitting. Airflow draws its centre along
        # the streamline. The edge splits into thin, differently dried tails.
        span = hypot(dx,dz)
        sl,u,v = self.patch(x+.5*dx,z+.5*dz,.52*abs(dx)+r*4,.52*abs(dz)+r*4)
        t = (u*dx+v*dz)/(span*span)
        g = self.grain[sl]
        v = (v*dx-u*dz)/(span*r) + .13*g + .288*np.sin(6.*t+phase)*t
        v += .136*np.sin(18.*t+phase)
        fall = smooth((1.-t)/.85)*smooth((t+.015)/.139)
        body = bell(v/(1.08-.32*np.clip(t,0.,1.)))
        thread = bell((v-.76-.36*t)/.201) + .39*bell((v+1.44)/.22)
        breaks = np.clip(.70+tear*np.sin(t*17+phase)+.56*g,0.,1.16)
        self.dab(sl,fall*breaks*(body+.85*thread),amplitude,amplitude*1.28,-.006)

    def screw_seats(self,w):
        rnd = self.rng
        for i,(p,r,worked) in enumerate(w.holes):
            x,y,z = p
            sl,u,v = self.patch(x,z,.018)
            v = v*w.stretch
            g = self.grain[sl]
            rad = np.sqrt(u*u+v*v)
            half = r*(1.30+g*.087)
            halo = bell((rad-half)/.00228)
            side = np.clip(.79+g*.88-.21*v/r,.03,1.27)
            self.dab(sl,halo*side,.242 if worked else rnd.uniform(.062,.148),.186,-.047)
            self.dab(sl,bell(rad/.0085),.021,.021,-.166)
            if worked or i in (1,6,13,23):
                # Slipped driver and a partial crescent of bare primer.
                a = rnd.uniform(-pi,pi)
                s,t = u*cos(a)+v*sin(a), v*cos(a)-u*sin(a)
                flank = bell((rad-half-.0008)/.00106)*smooth((s-.001)/.003)
                score = bell((t+.1*s-.001)/.00071)*bell((s-.009)/.005)
                self.dab(sl,(.74*flank+score)*side,.52,.26,-.122)
            if i in (0,6,8,14,19,25):
                self.line(x+.004,z-.003,rnd.uniform(.018,.039),-.006,.0019,.094,i)

    def rim(self,w):
        """True signed distance from the rounded aperture, in its chart.
        Pool residue near the lower caulking and in the outer hairline."""
        d = np.full((HEIGHT,WIDTH),.099**2,dtype=np.float32)
        for i,(p,n) in enumerate(w.outline):
            q = w.outline[i-1][0]
            dx,dz = q-p
            sl,u,v = self.patch(p.x,p.y/w.stretch,.116)
            v = v*w.stretch
            t = np.clip((u*dx+v*dz)/(dx*dx+dz*dz),0.,1.)
            np.minimum(d[sl],(u-t*dx)**2+(v-t*dz)**2,out=d[sl])
        sl,x,z = self.patch(w.mid.x,w.mid.z,.58,.39)
        g = self.grain[sl]
        a = np.sqrt(d[sl]) + .00084*g
        bottom = smooth((-z-.079)/.103)
        side = np.clip(.86+.79*g,.14,1.39)
        grime = (.069+.068*bottom)*bell((a-.019)/.005)
        grime += (.145+.152*bottom)*bell((a-.046)/.0036)
        grime += (.012+.046*bottom)*bell((a-.05)/.014)
        self.dab(sl,grime*side,1.,1.02,-.213)
        # Fill on one of the two frames is a touch warmer than its mate.
        self.dab(sl,smooth((.049-a)/.007),.037 if w.k else .008,.043,-.012)
        # Thirty small chips in all, clustered on the exposed jambs and corners.
        groups = ((.018,5),(.835,7),(.952,6),(.514,4)) if not w.k else ((.943,4),(.781,4))
        line = w.outline
        ds = np.cumsum([0.]+[(line[(i+1)%len(line)][0]-p).length for i,(p,n) in enumerate(line)])
        rnd = self.rng
        for centre,count in groups:
            for j in range(count):
                s = (centre+rnd.uniform(-.019,.019))%1 * ds[-1]
                i = np.searchsorted(ds,s)-1
                p,n = line[i]
                q,m = line[(i+1)%len(line)]
                t = (s-ds[i])/(ds[i+1]-ds[i])
                pt = p.lerp(q,t)+n.lerp(m,t)*rnd.uniform(.0186,.046)
                sl,u,v = self.patch(pt.x,pt.y/w.stretch,.007)
                r = rnd.uniform(.00078,.00215)
                dent = bell((u-.34*v)/(1.13*r))*bell(v*w.stretch/r)
                edge = bell((u+.73*r)/(.63*r))*bell((v-.19*r)/(1.24*r))
                crust = np.clip(1.+self.grain[sl],.46,1.4)
                self.dab(sl,dent*crust,.71,.31,-.263)
                self.dab(sl,edge*crust,.158,.07,.105)

    def structure(self):
        rnd = self.rng
        # Filler over a butt strap. Slightly uneven flush heads show only
        # locally in reflected light at the outer edges of the window bay.
        for row,(start,end,b,slope) in enumerate(((6.58,8.018,.111,.02),
                                                  (6.62,8.018,.636,.072))):
            sl,x,z = self.patch((start+end)/2,b+.055,(end-start)/2,.155)
            x = x+(end+start)/2
            d = z+.055-(x-6.294)*slope
            g = self.grain[sl]
            fade = smooth((x-start)/.11)*smooth((end-x)/.008)
            sweep = np.clip(.71+.55*g,.16,1.1)*fade
            hair = bell((d+.00016*g)/.00116)
            self.dab(sl,hair*sweep,.235,.12,-.153)
            self.dab(sl,bell((d+.0025)/.0016)*fade,.0,.014,.095)
            self.dab(sl,bell((d-.0004)/.015)*sweep,.019,.036,-.026)
            for j in range(round((end-start)/.028)):
                a = start+.019+j*.028+rnd.uniform(-.00075,.00075)
                h = b+(a-6.294)*slope+(-.011 if row else .011)+rnd.uniform(-.00048,.00048)
                strength = rnd.uniform(.30,.83)
                if j in (0,1,19,35): strength *= .13
                sl,u,v = self.patch(a,h,.009)
                rad = np.sqrt(u*u+(1.35 if row else 1.02)*v*v)
                rim = bell((rad-.00198)/.00092)
                self.dab(sl,rim*strength,.326,.21,-.13)
                self.dab(sl,bell(rad/.0036)*strength,.028,.047,-.119)
        # A few traces of wash split off from the sill into the airflow.
        for i,(x,z,l,drop,r,k) in enumerate((
                (6.598,.153,.077,.036,.0041,.143),(6.614,.152,.042,.038,.0018,.124),
                (6.834,.16,.091,.024,.0042,.093),(6.959,.159,.141,.041,.0058,.205),
                (6.974,.159,.084,.034,.0019,.139),(7.058,.17,.064,.03,.0058,.167),
                (7.211,.173,.095,.033,.0053,.187),(7.249,.177,.066,.042,.002,.121),
                (7.787,.182,.144,.081,.009,.173),(7.879,.192,.101,.044,.005,.172),
                (6.616,.611,.154,-.013,.0038,.116),(7.112,.638,.076,-.004,.0058,.119))):
            self.line(x,z,l,-drop,r,k*1.18,i*3.06)
        # Continue the fine longitudinal return visible above the name
        # in the strake photograph. Meet the transverse joints flush.
        sl,u,v = self.patch(9.495,.790,1.474,.158)
        d = v-.0182*u
        g = self.grain[sl]
        line = np.clip(.72+.55*g,.26,1.31)
        self.dab(sl,bell(d/.00176)*line,.372,.234,-.181)
        self.dab(sl,bell((d+.006)/.011)*line,.034,.048,-.022)
        self.dab(sl,bell((d-.0023)/.00196),.0,.029,.147)
        # Light catches the sheet as it rises from the clamped edge.
        self.dab(sl,bell((d-.021)/.025),.0,.0,.109)
        self.dab(sl,bell((d+.021)/.016),.0,.0,-.162)
        # Slight difference between polished sheets at the two circumferential
        # joints. The door on this side is only a faint return in the reference.
        for j,x in enumerate((8.02,10.97)):
            sl,u,v = self.patch(x,.21,.17,.966)
            dust = bell((u-.008)/.021)*np.clip(.82+.55*self.grain[sl],0.,1.42)
            self.dab(sl,dust,.075,.126,-.067)
            self.dab(sl,bell(u/.052),0.,.03,-.157)
            for k in range(6):
                z = rnd.uniform(-.147,.916)
                l = rnd.uniform(.101,.42)
                self.line(x+.001,z,l,-l*rnd.uniform(.051,.173),
                          rnd.uniform(.007,.022),rnd.uniform(.078,.158),1.84*k)
        x,z,w,h = base.DOOR
        sl,u,v = self.patch(x,z,.57,.956)
        dx,dy = abs(u)-w/2+.152,abs(v)-h/2+.152
        d = np.sqrt(np.maximum(dx,0.)**2+np.maximum(dy,0.)**2)-.152
        scuff = (1.-smooth((v+.874)/.158))*np.clip(.8+self.grain[sl],.01,1.6)
        self.dab(sl,smooth(-d/.005),.037,.087,-.012)
        self.dab(sl,bell(d/.011),.073,.053,-.125)
        self.dab(sl,scuff*bell((d+.017)/.021),.113,.26,-.034)
        for i in (0,1,2):
            self.line(11.985,.82-.312*i,.12,-.034,.009,.12,i*.8)

    def finish(self):
        # Leave the ends of the plate neutral where the other owners meet.
        x = self.x[None,:]
        z = self.z[:,None]
        pad = smooth((x-LEFT)/.034)*smooth((base.CHEEK_END-x)/.054)
        fade = pad*smooth((z-BOTTOM)/.046)*smooth((1.203-z)/.091)
        for k in range(3):
            a = self.data[...,k]
            a[:] = CLEAR[k]+(a-CLEAR[k])*fade
        np.clip(self.data,0.,1.,out=self.data)
        image = bpy.data.images.new('CHEEK_Sill and jambs',WIDTH,HEIGHT,alpha=False,float_buffer=False)
        image.colorspace_settings.name = 'Non-Color'
        image.pixels.foreach_set(self.data.ravel())
        image.update()
        image.pack()
        return image


def bake(windows):
    plate = Plate()
    for w in windows:
        plate.rim(w)
        plate.screw_seats(w)
    plate.structure()
    return plate.finish()


def apply(g,image,body):
    pos = next(n for n in g.tree.nodes if n.type=='TEX_COORD').outputs['Object']
    x,y,z = g.node('SeparateXYZ',pos).outputs
    near = g.math('SUBTRACT',g.math('MINIMUM',SPLIT,x),LEFT)
    far = g.math('MAXIMUM',0.,g.math('SUBTRACT',x,SPLIT))
    u = g.math('MULTIPLY_ADD',far,1./(FAR*WIDTH),g.math('MULTIPLY',near,1./(CELL*WIDTH)))
    v = g.math('MULTIPLY_ADD',z,1./(CELL*HEIGHT),-BOTTOM/(CELL*HEIGHT))
    coord = g.node('CombineXYZ',u,v,0.).outputs[0]
    tex = g.node('TexImage',coord,image=image,extension='EXTEND',label='Service at the two side lights')
    shadow,gloss,height = g.node('SeparateXYZ',tex.outputs[0]).outputs
    use = g.remap(y,.12,.52)
    if body:
        use = g.math('MULTIPLY',use,g.remap(x,base.SLIDER_END,base.SLIDER_END+.047))
    def old(key):
        socket = g.p.inputs[key]
        return socket.links[0].from_socket if socket.is_linked else socket.default_value
    soil = g.math('MULTIPLY',shadow,use)
    dull = g.math('MULTIPLY',g.math('SUBTRACT',gloss,float(CLEAR[1])),use)
    paint = old('Base Color')
    if body:
        # Vary by sheet rather than by noise. Both paint cut rings remain neutral.
        late = g.remap(x,10.968,10.972)
        join = g.remap(x,8.018,8.022)
        patch = g.math('SUBTRACT',join,late)
        tint = g.mix(patch,paint,(.97,.985,.999,1.),'MULTIPLY')
        paint = g.mix(use,paint,tint)
    g.put(g.p.inputs['Base Color'],g.mix(soil,paint,(.143,.117,.088,1.)))
    g.put(g.p.inputs['Coat Roughness'],g.math('MULTIPLY_ADD',dull,.218,old('Coat Roughness')))
    g.put(g.p.inputs['Roughness'],g.math('MULTIPLY_ADD',dull,.181,old('Roughness')))
    pressed = g.math('MULTIPLY',g.math('SUBTRACT',height,float(CLEAR[2])),use)
    bump = g.node('Bump',label='Depressions in filled rivets')
    g.put(bump.inputs['Height'],pressed)
    g.put(bump.inputs['Distance'],.00059)
    g.put(bump.inputs['Strength'],.86)
    g.put(g.p.inputs['Normal'],bump.outputs[0])
    g.put(g.p.inputs['Coat Normal'],bump.outputs[0])
    g.layout()
