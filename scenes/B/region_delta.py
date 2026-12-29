"""Flight 376 • fixed and moving detail on the permanent BASE_AIR prototype.

Aircraft metres. Fin and side charts use (x,z) at the skin. Wing charts use
(x,abs(y)), including for the port wing. Elevon detail is drawn at zero command,
then placed in the existing local hinge space. No evaluation code on the farm.
"""
from math import sin, cos, pi, tau, sqrt, hypot, ceil, atan2
import random
import numpy as np
import bpy
from mathutils import Vector
import base
import shared

SEED = 3760921
CONTROL_MAP = 1536
FIN_MAP = 1536
OGIVE_MAP = 1536
FIN_LAPS = ((46.77,1.608,2.592),(48.44,1.60,2.59),(51.194,1.61,2.59),
            (50.715,5.12,6.167))
SIDES = ((-1,'Port'), (1,'Starboard'))
# Stations match shared._wing_shell() and shared._fin().
CONTROLS = ((.70,4.182),(7.018,9.59),(9.61,11.703))
PINS = ((1.92,3.83),(7.43,),(10.22,))
TIP_STATION = 11.72
END_SECTIONS = 33
POLISH = {(-1,1),(-1,2),(-1,3),(1,1),(1,2)}
JOINS = ((1,7.88),(-1,10.28))
ROOT_SPLICES = (44.38,46.51,48.62,51.0,53.27)
BEARINGS = (1.342,2.466,5.209,6.096)
FIN_SCARFS = (2.118,2.901,3.738,4.702,5.502,6.176)
RUDDER = (1.23,3.973,6.194)
COVERS = ((1.77,.310,.194),(2.43,.238,.145),(5.86,.267,.186))
HATCH_BOLTS = 6
RUN_LENGTHS = (.214,.129,.278)
CORNER_SCARS = ((.021,.006,.021,.0034),(.045,.005,.013,.0021),(.089,.011,.012,.0031))
CHIPS = ((.914,-1,.039),(1.276,-1,.057))
ACCESS = (40.86,42.72,44.20)
COWL_STATIONS = (39.655,40.328,41.944,43.974,44.636,45.169)
AERIALS = ((16,1),(23,1),(23,-1))
PANE_STEP = shared.WINDOW_X[2]-shared.WINDOW_X[1]
PANE_BEAD = ((.0128,.0065),(.0102,.011),(.0044,.0123),(.0022,.0093))
BANDS = base.FIN_BANDS
REG_X,_,REG_Z = base.FIN_REG
HINGE = base.WING_HINGE
TE = shared._wing_te
LE = shared._wing_le
WZ = shared._wing_z

# New finishes belong to DELTA only. Colours in sRGB.
FINISHES = {
    'skin':     ('white',shared.ENAMEL,.276),
    'chalk':    ('white','#EBEDE9',.387),
    'ivory':    ('white','#E2E1D8',.323),
    'lace':     ('white','#B6B5B0',.392),
    'seal':     ('gasket','#4C4947',.49),
    'splice':   ('gasket','#716B65',.405),
    'line':     ('seam','#908F88',.439),
    'dark':     ('dark','#242325',.490),
    'blue':     ('navy',shared.FIN_BLUE,.305),
    'deep':     ('navy','#0F1C36',.387),
    'indigo':   ('navy','#1D385C',.33),
    'dural':    ('alloy','#B0AFA7',.326),
    'edge':     ('alloy','#D5D6D1',.202),
    'wear':     ('chrome','#E6E5E1',.163),
    'nickel':   ('steel','#8B8890',.298),
    'fe':       ('steel','#605E5B',.39),
    'vane':     ('steel','#544A45',.489),
    'blued':    ('scorch','#39353A',.551),
    'hotrim':   ('scorch','#7D6548',.402),
    'temper':   ('steel','#716270',.316),
    'dirt':     ('white','#C8C1B3',.427),
    'smear':    ('white','#D6D2C9',.402),
    'shield':   ('steel','#ABA59F',.35),
    'grip':     ('alloy','#84776A',.428),
    'retainer': ('alloy','#A3A49F',.388),
}

# ---- Assembly, local finishes and packed scalar masks ----

class Kit:
    def __init__(self):
        self.coll = bpy.data.collections.new('DELTA')
        bpy.context.scene.collection.children.link(self.coll)
        self.rng = random.Random(SEED)
        self.mats = {}

    def mat(self, key):
        if key in self.mats:
            return self.mats[key]
        kind, color, rough = FINISHES[key]
        m = shared.finish(kind, 'DELTA_'+key, lit=False)
        m.diffuse_color = shared._linear(color)
        nt = m.node_tree
        p = nt.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value = m.diffuse_color
        p.inputs['Roughness'].default_value = rough
        if p.inputs['Roughness'].is_linked:
            remap = p.inputs['Roughness'].links[0].from_node
            remap.inputs['To Min'].default_value = rough-.107
            remap.inputs['To Max'].default_value = rough+.112
        if kind == 'white':
            p.inputs['Coat Roughness'].default_value = rough*.4
            if rough > .34:
                p.inputs['Coat Weight'].default_value = .17
        self.mats[key] = m
        return m


def assign(ob,idx,m):
    """Local material overrides. Preserve every BASE mesh and shared material."""
    slot = ob.material_slots[idx]
    slot.link = 'OBJECT'
    slot.material = m


class Finish:
    """All patterns locked to the part, including while the elevon turns."""
    def __init__(self,m):
        self.m = m
        self.nt = m.node_tree
        self.p = self.nt.nodes['Principled BSDF']
        self.link = self.nt.links.new
        self.co = self.node('TexCoord',-6).outputs['Object']
        self.ax = self.node('SeparateXYZ',-5,self.co).outputs

    def node(self,kind,col,*args):
        n = self.nt.nodes.new('ShaderNode'+kind)
        n.location = (col*225-100,-230 - 300*sum(abs(o.location.x-(col*225-100))<10
                                                     for o in self.nt.nodes if o!=n))
        for i,arg in enumerate(args):
            if hasattr(arg,'node'):
                self.link(arg,n.inputs[i])
            else:
                n.inputs[i].default_value = arg
        return n

    def op(self,code,x,*args,col=-2):
        n = self.node('Math',col,x,*args)
        n.operation = code
        return n.outputs[0]

    def remap(self,x,a,b,c,d,col=-1):
        return self.node('MapRange',col,x,a,b,c,d).outputs[0]

    def noise(self,scale,depth=3.,texture=None):
        coord = self.co if texture is None else texture
        if isinstance(scale,tuple):
            mult = self.node('VectorMath',-5,coord,scale)
            mult.operation = 'MULTIPLY'
            coord = mult.outputs[0]
            scale = 1.
        n = self.node('TexNoise',-4,coord)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = depth
        n.inputs['Roughness'].default_value = .59
        return n.outputs['Fac']

    def paint(self,f,colour0,colour1):
        def rgb(c):
            return shared._linear(c) if isinstance(c,str) else c
        mix = self.node('MixRGB',-1,f,rgb(colour0),rgb(colour1))
        self.link(mix.outputs[0],self.p.inputs['Base Color'])
        return mix.outputs[0]

    def bump(self,broad,amplitude):
        n = self.node('Bump',-1)
        self.link(broad,n.inputs['Height'])
        n.inputs['Strength'].default_value = .68
        n.inputs['Distance'].default_value = amplitude
        self.link(n.outputs['Normal'],self.p.inputs['Normal'])
        self.link(n.outputs['Normal'],self.p.inputs['Coat Normal'])


class Wear:
    """Small packed scalar masks. R is dirt, G is rubbed enamel, B is relief.
    Stamp in physical metres, before the panel is moved by its parent. No UV
    changes to BASE, no transparent cutouts, no ray-visible scratch cards.
    """
    def __init__(self, size, x0,y0,w,h,seed):
        self.size, self.x0, self.y0 = size,x0,y0
        self.w,self.h = w,h
        self.grid = np.zeros((size,size,4),dtype=np.float32)
        self.grid[:,:,3] = 1.
        self.rng = random.Random(seed)

    def stroke(self, x,z,dx,dz,width,strength,channel=0):
        """Soft tapered mark. Length can be shorter than width for a thumbprint."""
        s = self.size
        def bounds(a,d,o,w):
            return max(0,int((min(a,a+d)-width-o)*s/w)),min(s,1+ceil((max(a,a+d)+width-o)*s/w))
        x0,x1 = bounds(x,dx,self.x0,self.w)
        z0,z1 = bounds(z,dz,self.y0,self.h)
        if x1<=x0 or z1<=z0:
            return
        u = (np.arange(x0,x1)+.5)*self.w/s+self.x0-x
        v = (np.arange(z0,z1)[:,None]+.5)*self.h/s+self.y0-z
        t = np.clip((dx*u+dz*v)/(dx*dx+dz*dz+1e-12),0.,1.)
        q = ((u-t*dx)**2+(v-t*dz)**2)/(width*(1.-.51*t))**2
        self.grid[z0:z1,x0:x1,channel] += strength*(1.-t)**1.31*np.maximum(0.,1.-q)**2

    def run(self,x,z,dx,dz,w,opacity):
        r = self.rng
        norm = max(.00001,hypot(dx,dz))
        self.stroke(x,z,dx,dz,w,opacity*.62)
        # Narrower streaks in the grain of the long one.
        for j in range(6):
            d = r.uniform(-.63,.63)*w/norm
            t = r.uniform(.34,1.17)
            self.stroke(x-dz*d,z+dx*d,dx*t,dz*t,w*r.uniform(.085,.32),opacity*r.uniform(.13,.43))

    def arc(self,x,z,radius,a,b,strength):
        r = self.rng
        for i in range(4):
            rad = radius+r.uniform(-.009,.009)
            start = a+r.uniform(0,.21)
            end = b+r.uniform(-.12,.06)
            n = max(8,ceil((end-start)*rad/.0035))
            w = r.uniform(.003,.006)
            for j in range(n):
                t = start+(end-start)*(j+.5)/n
                q = sin(pi*(j+.5)/n)
                self.stroke(x+rad*cos(t),z+rad*sin(t),.0,.0,w,q*strength*r.uniform(.29,.85),1)

    def store(self,name):
        img = bpy.data.images.new('DELTA_'+name,width=self.size,height=self.size,
                                  alpha=False,float_buffer=False,is_data=True)
        img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(np.clip(self.grid.ravel(),0.,1.))
        img.update()
        img.pack()
        return img

    def bind(self,f,image,x,y,gate=None,deposit='#756453',wash='#EFF0EC',polish=.22):
        uv = f.node('CombineXYZ',-3,f.remap(x,self.x0,self.x0+self.w,0.,1.,-4),
                     f.remap(y,self.y0,self.y0+self.h,0.,1.,-4))
        t = f.node('TexImage',-2,uv.outputs[0])
        t.image = image
        t.extension = 'CLIP'
        split = f.node('SeparateXYZ',-1,t.outputs[0])
        dirt,wear = split.outputs[0],split.outputs[1]
        if gate is not None:
            dirt = f.op('MULTIPLY',dirt,gate)
            wear = f.op('MULTIPLY',wear,gate)
        def incoming(name):
            return f.p.inputs[name].links[0].from_socket
        old = incoming('Base Color')
        washed = f.paint(f.op('MULTIPLY',wear,polish),old,wash)
        f.paint(dirt,washed,deposit)
        # Dry dirt raises roughness. The rubbed patch cuts through it.
        old = incoming('Roughness')
        extra = f.op('SUBTRACT',f.op('MULTIPLY',dirt,.20),f.op('MULTIPLY',wear,.095))
        f.link(f.op('ADD',old,extra),f.p.inputs['Roughness'])
        old = incoming('Coat Roughness')
        extra = f.op('SUBTRACT',f.op('MULTIPLY',dirt,.082),f.op('MULTIPLY',wear,.041))
        f.link(f.op('ADD',old,extra),f.p.inputs['Coat Roughness'])
        return split.outputs[2]


def wing_wear():
    """Grit behind a few screws, short sweeps where the end covers are wiped."""
    m = Wear(CONTROL_MAP,-.07,-1.5,2.60,3.,SEED+405)
    r = m.rng
    for index in (1,2):
        side = -1 if index==1 else 1
        edge = CONTROLS[index-1][1 if index==1 else 0]
        y = side*(.261 if index==1 else .232)
        x = TE(edge)-HINGE-(.654 if index==1 else .528)
        for a,b in ((-.94,-.24),(-.11,.65),(.80,1.81)):
            m.arc(x+.017,y,.192,a,b,.41)
        m.stroke(x+.081,y,.061,-.017,.046,.21)
        m.stroke(x-.076,y,-.04,.021,.038,.12)
        for i in range(7):
            m.run(x+.152,y+r.uniform(-.081,.081),r.uniform(.066,.254),r.uniform(-.012,.012),.009,.087)
        # Clear joint film, with an uneven runout rather than a dark rule.
        m.run(.034,side*.074,2.08,.0,.082,.142)
        for j in range(9):
            xx = .117+(TE(edge+.146*side)-HINGE-.954)*j/8
            m.run(xx,side*.124,r.uniform(.05,.206),r.uniform(-.005,.005),
                  r.uniform(.006,.014),r.uniform(.061,.19))
        for y in PINS[index-1]:
            v = y-edge
            for j in range(8):
                m.run(.303,v+r.uniform(-.062,.06),r.uniform(.04,.41),
                      r.uniform(-.01,.012),r.uniform(.009,.024),r.uniform(.04,.16))
            m.run(.27,v+.074,.73,.024,.067,.09)
        for j in range(28):
            xx = r.uniform(.12,1.97)
            yy = side*r.uniform(.085,.69)
            m.stroke(xx,yy,r.uniform(.047,.354),r.uniform(-.023,.026),
                     r.uniform(.003,.023),r.uniform(.02,.11),j%2)
    # The same wipe passes across the lid and the surrounding skin. Patches
    # here are a few mm across, where a dirty hand turned the release.
    for index in (1,2):
        edge = CONTROLS[index-1][1 if index==1 else 0]
        x = TE(edge)-HINGE-(.654 if index==1 else .528)
        y = -.261 if index==1 else .232
        for u in (-.071,.071):
            for j in range(5 if u>0 else 3):
                v = r.uniform(-.019,.014)
                m.run(x+u,y+v,r.uniform(.023,.069),r.uniform(-.013,.019),
                      r.uniform(.008,.017),r.uniform(.052,.21))
            for a in (-1.22,1.96):
                m.arc(x+u,y,.032,a,a+r.uniform(.57,1.72),.59)
        for sign in (-1,1):
            m.run(x-.103,y+.078*sign,r.uniform(.145,.223),r.uniform(-.005,.005),
                  r.uniform(.008,.017),.145)
            m.run(x-.109,y+sign*.06,.077,.006,.009,.28)
        # Stipple the narrow area just inside the folded rim.
        for j in range(76):
            m.stroke(x+r.uniform(-.135,.133),y+r.choice((-1,1))*r.uniform(.070,.085),
                     r.uniform(.001,.011),.0006,r.uniform(.0017,.0046),r.uniform(.07,.32))
    return m, m.store('Control wear')


def wing_transfer(f,mask,lid):
    # Two adjacent edges share a small texture. No decal on the upper surface.
    m,image = mask
    ay = f.op('ABSOLUTE',f.ax[1],col=-5)
    pivot = f.op('GREATER_THAN',ay,5.60,col=-4)
    y = f.op('SUBTRACT',ay,f.op('ADD',4.182,f.op('MULTIPLY',pivot,2.836)))
    if lid:
        # New metal lives in the airframe chart, its parent in hinge space.
        m.bind(f,image,f.op('SUBTRACT',f.ax[0],HINGE),y)
        return
    normal = f.node('NewGeometry',-5).outputs['Normal']
    obj = f.node('VectorTransform',-4,normal)
    obj.vector_type = 'NORMAL'
    obj.convert_from = 'WORLD'
    obj.convert_to = 'OBJECT'
    lower = f.op('LESS_THAN',f.node('SeparateXYZ',-3,obj.outputs[0]).outputs[2],-.33)
    m.bind(f,image,f.ax[0],y,lower)



def fin_film(m):
    """Three disturbed edges on the split rudder. The film is thinnest where
    a cloth or a tool rubs across the surrounding enamel."""
    r=random.Random(SEED+720)
    for j,(z,w,h) in enumerate(COVERS):
        x=hinge(z)-w*.5-.064
        # Distinct traces from the other lower screw on each hatch.
        k=(1,-1,1)[j]
        u,v=x-k*(.5*w-.03),z-h*.5+.014
        m.run(u,v,.011,-(.113,.208,.172)[j],.022,(.32,.39,.28)[j])
        m.run(u+.004,v,.034,-(.128,.185,.148)[j],.009,.31)
        for d in (-1,1):
            m.stroke(x-w*.14,z+d*h*.49,.46*w,.0,.062,.23)
            m.run(x+w*.46,z+d*h*.37,.093,.008,.032,.16)
        if j==1:
            continue
        # The last wipe leaves a cleaner crescent beside the hatch, a wider
        # dull line where polish dried. It breaks before the hinge strip.
        for a,b in ((2.67,3.17),(3.36,4.18)):
            a+=.13*j
            b+=.081*j
            for i in range(34):
                angle=a+(b-a)*i/33
                fade=sin(pi*i/33)
                for t,key,width,amt in ((.73,1,.023,.42),(.81,0,.018,.125)):
                    rad=w*t+r.uniform(-.009,.009)
                    m.stroke(x+rad*cos(angle),z+rad*sin(angle),.0,.0,width,fade*amt,key)
    # Wiped actuator fairing, grime in the crease immediately behind it.
    for s in (-1,1):
        m.run(51.27,3.94+.058*s,.89,.075*s,.051,.41)
        m.run(52.08,3.94+.113*s,1.31,-.086*s,.074,.57)
        for i in range(11):
            u=51.23+i*.18
            v=3.94+s*(.045+.087*sin((u-51.1)*pi/2.164))
            m.stroke(u,v,r.uniform(.034,.27),-.009,.016,r.uniform(.07,.28),1)
    for x,z in ((46.709,1.83),(48.444,1.724),(51.226,6.545)):
        m.run(x+.031,z-.018,.016,-.14,.032,.32)
        m.run(x+.045,z,.264,.005,.022,.24)
    # Lower panel takes spray at the corner. Keep the large registration bay clean.
    for i in range(18):
        u=r.uniform(52.08,52.64)
        m.run(u,1.24+r.uniform(-.027,.037),r.uniform(.19,1.14),
              r.uniform(-.03,.047),r.uniform(.013,.045),r.uniform(.048,.18))
    # A few fretted paint edges on the forward strips of the navy band.
    for z in (3.37,3.385,4.166,4.24,4.317,4.749):
        x=shared._hermite(shared._FIN,z)[0]
        m.stroke(x+.034,z,r.uniform(.048,.172),.002,.015,r.uniform(.21,.54),1)


def fin_bay(m,j,x,z,h,nose,root,c):
    """A shallow ripple through adjacent bays. Anchor it in the skin joints.
    Distinct ribs on the two rudders. Microrelief also changes the reflection
    in the blue paint where colour differences are very small."""
    G=m.grid[j]
    def gauss(u,w):
        return np.exp(-(u/w)**2)
    def ramp(t,w=.021):
        return np.clip(.5+t/w,0.,1.)
    # Compression between leading edge screws. Rivets are visible only on
    # the cover joins, the rest show through in the grazing reflection.
    gap=x-nose
    if z>1.68:
        sheet=np.searchsorted(FIN_SCARFS,z)
        k=(.063,.008,.057,.019,.036,.104,.056)[sheet]
        G[:,0] += k*ramp(-gap)
        G[:,1] += .30*gauss(gap+.049,.037)
        h += .083*gauss(gap+.12,.112)-.068*gauss(gap-.055,.071)
        for t in FIN_SCARFS:
            if abs(z-t)<.12:
                h-=.131*gauss(z-t,.034)*ramp(-gap)
                G[:,0]+=.133*gauss(z-t,.014)*ramp(-gap)
    # The primary spar runs from the leading lower joint to the cap joint.
    if 2.57<z<5.15:
        line=48.44+(50.715-48.44)*(z-2.59)/2.53
        h-=.055*gauss(x-line,.056)+.023*gauss(x-line+.048,.167)
        G[:,0] += .061*gauss(x-line,.018)
    if 1.22<z<6.21:
        # Sparser pressure waves between the outer skin and the rear spar.
        tail=ramp(x-root-.061)*ramp(c-x-.079)
        h+=tail*(.066*gauss(x-root-.28,.18)-.063*gauss(x-root-.471,.051))
        for v,k in ((1.715,.029),(2.349,.063),(2.96,.022),(3.513,.057),
                    (4.391,.079),(4.981,.023),(5.572,.05),(6.056,.033)):
            if abs(z-v)>.29:
                continue
            shape=gauss(z-v,.061)+.71*gauss(z-v,.142)
            h-=k*shape*tail
        G[:,0]+=tail*(.029 if z<3.973 else .011)
        G[:,0]+=.19*gauss(c-x-.09,.032)
        G[:,1]+=.42*gauss(c-x-.038,.027)
        G[:,0]+=.17*gauss(x-root+.113,.051)
        G[:,1]+=.51*gauss(x-root-.057,.031)
        if not blue(z):
            # Wipe marks in the lee of each rolled gasket.
            for v in (1.23,6.194):
                h-=.078*tail*gauss(z-v,.113)
                G[:,0]+=.238*tail*gauss(z-v,.071)
    if 1.5<z<2.606:
        # Lower bay was removed twice, leaving chalkier finish ahead of it.
        G[:,0]+=.071*ramp(48.44-x)*ramp(x-46.77)*ramp(z-1.58)
        G[:,0]+=.046*ramp(x-51.19)*ramp(root-x)
    if 5.11<z<6.18:
        G[:,0]+=.044*ramp(50.715-x)
    return h


def fin_surface():
    """Local pillowing of the sheet between fastened edges, in aircraft metres.

    Use the third channel of the existing packed image. Let the blue and white
    paint follow the same shallow curvature across the spar and the lip.
    """
    m = Wear(FIN_MAP,43.,.4,12.,7.,SEED+88)
    r = m.rng
    fin_film(m)
    for k,(z,w,h) in enumerate(COVERS):
        x = hinge(z)-w*.5-.064
        u,v = x+(.5*w-.031)*(-1 if k==2 else 1),z-h*.5
        length = RUN_LENGTHS[k]
        m.run(u,v,.022,length*-.93,.029,.33)
        m.run(u+.002,v,.034,-length*1.13,.013,.24)
        # Cleaning fluid caught in the gap bleeds a little aft before drying.
        m.run(u-.007,v+.011,.018,-length*1.24,.015,.30)
        m.run(u-.024,v+.017,.199,-.033,.026,.19)
        if k!=1:
            for a,b in ((-.81,-.28),(-.14,.51)):
                m.arc(x,z,w*.70,pi+.44+a,pi+.44+b,.367)
        m.stroke(x-.068,z,.135,.017,.048,.15)
    # Runoff broken by occasional new caulking; no grime on the lettering.
    for z in (1.6,2.4,5.31,6.18):
        x = hinge(z)
        m.run(x-.007,z,.023,-.38,.044,.121)
        m.run(x+.036,z,.10,-.243,.036,.083)
    for z in (1.231,6.194):
        m.run(hinge(z)+.009,z-.013,1.024,.003,.055,.15)
        m.run(hinge(z)+.048,z-.023,1.466,-.019,.031,.31)
    for j,v in enumerate(BEARINGS):
        m.run(hinge(v)+.162,v-.012,(.51,.28,.14,.39)[j],-.021,.029,.215)
        m.run(hinge(v)+.169,v-.021,.046,-.093,.017,.15)
    for i in range(19):
        x = r.uniform(45.,51.4)
        m.run(x,1.577,.082,-.196,r.uniform(.022,.073),r.uniform(.013,.094))
    for x in (46.77,48.44,51.194):
        m.run(x,1.611,.018,-.203,.042,.087)
    x = m.x0+(np.arange(m.size)+.5)*m.w/m.size
    for j in range(m.size):
        z = m.y0+(j+.5)*m.h/m.size
        if z<.75 or z>6.99:
            continue
        a,c,_ = shared._hermite(shared._FIN,z)
        root = hinge(z)
        nose = a+.212+.089*(6.96-z)/4
        def fall(d,w):
            return np.exp(-(d/w)**2)
        # A shallow dish behind the cap strip. The forward spar is stiffer.
        h = .63-.15*fall(x-nose,.040)-.11*fall(x-nose+.09,.113)
        h -= .12*fall(x-c+.092,.033)
        h -= np.clip((z-1.16)/.09,0.,1.)*(.29*fall(x-root,.054)+.092*fall(x-root+.147,.201))
        for u,lo,hi in FIN_LAPS:
            if lo-.16 < z < hi+.16:
                h -= taper((z-lo+.16)/(hi-lo+.32),.23)*(
                    .098*fall(x-u,.037)+.067*fall(x-u-.043,.148))
        # Narrow compression where each skin runs into the horizontal seal.
        t = np.clip((x-root+.10)/.16,0.,1.)
        for v in RUDDER:
            h -= t*(.18*fall(z-v,.031)+.095*fall(z-v,.099))
        h -= .12*fall(z-6.802,.036)+.075*fall(z-1.581,.039)
        for v in BEARINGS:
            h -= .086*fall(x-root-.12,.118)*fall(z-v,.066)
        h=fin_bay(m,j,x,z,h,nose,root,c)
        m.grid[j,:,2] = h
        # Traces at the bottom of a lap and a cleaner wiped path alongside.
        m.grid[j,:,0] += np.maximum(0.,.601-h)*.51
        if 1.44<z<6.93 and not blue(z):
            m.grid[j,:,0] += .159*fall(x-root+.032,.019)
            m.grid[j,:,1] += .40*fall(x-root-.075,.037)
    return m, m.store('Fin wear')



def upper_control_finish(f,span):
    """A little heel polish, soot on each side of the cutout and the
    pressure of the rows of fasteners as far as the first lower skin."""
    m=Wear(1024,-.06,1.1,2.60,10.80,SEED+543)
    rng=m.rng
    x=m.x0+(np.arange(m.size)+.5)*m.w/m.size
    def near(u,w):
        return np.exp(-(u/w)**2)
    for i in range(m.size):
        y=m.y0+(i+.5)/m.size*m.h
        if 4.182<y<7.018:
            continue
        u=TE(y)-HINGE
        h=x-u
        grip=near(h+.064,.034)
        edge=near(x-.049,.058)
        G=m.grid[i]
        bay=0 if y<=4.182 else 1 if y<=9.60 else 2
        a,c=CONTROLS[bay]
        mid=(a+c)*.5
        sides=min(abs(y-a),abs(y-c))
        G[:,0]=(.193*grip+.31*edge+.131*near(y-mid,.044)+.39*near(sides,.081)
                 +((.083,.015,.055) if y<mid else (.048,.077,.011))[bay])
        G[:,1]=.44*near(h+.133,.052)+.56*near(sides-.097,.038)
        G[:,2]=.127*grip+.251*edge+.104*near(sides,.085)+.087*near(y-mid,.047)
    for j,pins in enumerate(PINS):
        for y in pins:
            for i in range(5):
                m.run(.274,y+rng.uniform(-.05,.05),rng.uniform(.2,.87),
                      rng.uniform(-.037,.029),rng.uniform(.017,.073),rng.uniform(.08,.23))
        a,c=CONTROLS[j]
        for u,v in ((a,1),(c,-1)):
            for i in range(6):
                m.run(rng.uniform(.09,.16),u+v*rng.uniform(.048,.151),rng.uniform(.68,2.61),
                      v*rng.uniform(.017,.083),rng.uniform(.022,.093),rng.uniform(.041,.144))
        for y in (a+.081,c-.091,(a+c)*.5):
            m.run(TE(y)-HINGE-.18,y,.19,.0,.032,.29)
    n=f.node('NewGeometry',-5).outputs['Normal']
    direction=f.node('VectorTransform',-4,n)
    direction.vector_type='NORMAL'
    direction.convert_from='WORLD'
    direction.convert_to='OBJECT'
    top=f.remap(f.node('SeparateXYZ',-3,direction.outputs[0]).outputs['Z'],.18,.69,0.,1.)
    pressed=m.bind(f,m.store('Elevon surface'),f.ax[0],span,top,deposit='#686058',polish=.48)
    broad=f.noise((3.7,8.6,5.),2.)
    f.bump(f.op('SUBTRACT',f.op('MULTIPLY',broad,.081),f.op('MULTIPLY',pressed,top)),.014)


def flex_wipers(ob,s,travel):
    """Bending of the light rolled return between its clamped ends.
    A millimetre of flex changes the glint without moving the control."""
    nm='DELTA_'+('Port' if s<0 else 'Starboard')+'.Hinge lip'
    ob.shape_key_add(name=nm+' seat',from_mix=False)
    key=ob.shape_key_add(name=nm+' flex',from_mix=False)
    data=ob.data.shape_keys
    data.name=nm
    for idx,dz in travel.items():
        key.data[idx].co.z+=dz
    for b in range(-2,284,2):
        # Clamp at the rivets. A slow variation in pressure on the run,
        # peaking just as the elevons reach the end of the first movement.
        deflection=base.smooth(95,126,b)-.45*base.smooth(167,215,b)
        flutter=.097*sin(.581*b+s*.65)+.083*sin(.953*b+.84*s)+.075*sin(.214*b)
        key.value=.22+.534*deflection+flutter*(.43+.52*base.smooth(72,131,b))
        key.keyframe_insert('value',frame=b)
    data.animation_data.action.name=nm+' pressure'
    base.master(data,linear=True)


def upper_retainers(b,s,index,a,c):
    """Intermittent strips on the fixed ends of the folded corners. Their
    parent is a control and the real change in angle supplies the light."""
    p=wing(b,s,1)
    for end,way in ((a,1),(c,-1)):
        if index==1 and way>0:
            continue
        # These two knuckles sit clear of the heat shield and its rivets.
        edge=end+.091*way
        for x in (HINGE+.111,HINGE+.273):
            rivet(p,x,edge,.010,.002,'fe','retainer')
            rivet(p,x+.032,edge,.0083,.002,'ivory','line')
        # Fold over by the tip screw and two faint marks along the flow.
        x=TE(edge)
        p.bead((x-.223,edge),(x-.062,edge-.016*way),.011,'line',.0022,.023)
        for j in range(4):
            y=edge+way*j*.067
            rivet(p,TE(y)-.067,y,.009,.0019,'retainer' if not j else 'ivory','line')
    # Rounded glancing edge at the folded return. A narrow bright start and
    # a longer run-out on each of the five worn corners.
    if (s,index) in POLISH:
        u,sign=(c-.063,-1) if index==1 else (a+.064,1)
        for j in range(19):
            t=j/18
            y=u+sign*t*(.225 if index==2 else .168)
            x=TE(y); top=WZ(x,y)
            fillet=.0038+.0014*sin(t*pi)
            row=b.row([(x+dx,s*y,top+v) for dx,v in
                       ((-.039,.0004),(-.026,fillet*.77),(-.017,fillet),(-.009,.0026))])
            if j:
                for k,mat in enumerate(('ivory','edge' if j<11 else 'dural','retainer')):
                    b.face((prev[k],row[k],row[k+1],prev[k+1]),mat,-s*sign,True)
            prev=row


def control_paint(kit):
    """Fine brown grey exhaust film. At its thickest beside a hot duct."""
    m = shared.finish('white','DELTA_Elevon',lit=False)
    f = Finish(m)
    # Separate hot metal from white by distance to the side of either pair.
    r = f.op('ABSOLUTE',f.ax[1],col=-4)
    d = f.op('ABSOLUTE',f.op('SUBTRACT',r,5.6,col=-3))
    brush = f.noise((1.79,21.,6.),4.)
    shadow = f.remap(d,1.416,1.886,.94,.0)
    wet = f.op('MULTIPLY',shadow,f.remap(brush,.25,.72,.088,.67))
    swept = f.noise((4.1,145.,29.),2.)
    wet = f.op('MULTIPLY',wet,f.remap(swept,.21,.71,.74,1.29))
    f.paint(wet,shared.ENAMEL,'#958676')
    f.link(f.remap(brush,.27,.74,.221,.368),f.p.inputs['Roughness'])
    f.link(f.remap(swept,.16,.72,.052,.159),f.p.inputs['Coat Roughness'])
    upper_control_finish(f,r)
    mask = wing_wear()
    wing_transfer(f,mask,False)
    lid = shared.finish('white','DELTA_Service lid',lit=False)
    kit.mats['lid'] = lid
    g = Finish(lid)
    course = g.noise((14.,71.,11.),2.9)
    g.paint(g.remap(course,.24,.76,.27,.86),'#E4E3DA','#CFCBC1')
    g.link(g.remap(course,.2,.75,.292,.418),g.p.inputs['Roughness'])
    g.link(g.remap(course,.2,.81,.087,.165),g.p.inputs['Coat Roughness'])
    g.bump(course,.00009)
    wing_transfer(g,mask,True)
    return m


def ogive_lacquer():
    """Weather on the fixed upper skin only. The original seam geometry stays.

    Carry a change in gloss along the polished leading edge and between the
    fastened panels over the two engines. Local depressions ease into the
    adjacent sheet. Keep the underside free of this map in the pipe closeup.
    """
    m = Wear(OGIVE_MAP,30.,.6,17.25,12.4,SEED+208)
    x = m.x0+(np.arange(m.size)+.5)*m.w/m.size
    y = m.y0+(np.arange(m.size)+.5)*m.h/m.size
    def ridge(d,w):
        return np.exp(-(d/w)**2)
    for j,v in enumerate(y):
        # Offset just behind the stainless leading edge. Cleaning follows
        # this sweep. Shorter streaks coming off drains follow the airflow.
        k = taper((v-1.3)/11.58,.09)
        dx = x-LE(v)-.575
        lead = np.clip(1.-dx/.064,0.,1.)
        wash = .072*ridge(dx,.068)+.039*ridge(dx-.078,.24)
        rub = .47*lead+.21*ridge(dx+.14,.085)
        height = -.16*ridge(dx,.075)
        for u in (35.90,40.05,43.28):
            wash += .057*ridge(x-u,.047)
            height -= .096*ridge(x-u,.067)
        if v>4.:
            # Colour of one less polished bay aft of the wing inspection walk.
            bay = np.clip((v-4.16)/.18,0.,1.)*np.clip((7.-v)/.23,0.,1.)
            wash += bay*(.047*ridge(x-42.06,1.94)+.09*ridge(x-44.38,.36))
        for line in (3.95,7.95,8.04,10.75):
            wash += .121*ridge(v-line,.024)
            height -= .119*ridge(v-line,.034)
        fade = np.clip((x-30.)/2.,0.,1.)*k
        m.grid[j,:,0] = wash*fade*2.52
        m.grid[j,:,1] = rub*fade
        m.grid[j,:,2] = .62+height*fade
    r = m.rng
    for v in (6.74,7.3,7.88,8.49,9.08,9.68,10.28,10.88,11.41,11.87,12.27):
        m.run(LE(v)+.51,v,r.uniform(.24,.91),.013,.045,.165)
    for v in (3.47,5.07,6.76,8.43,9.98):
        for j in range(12,25):
            u = 20.3+j*.975
            if u<LE(v)+1.1 or u>43.8 or r.random()<.42:
                continue
            m.run(u+.071,v+.041,r.uniform(.16,.61),-.009,.054,r.uniform(.09,.28))
            m.stroke(u,v,.361,0.,.186,.071)
    img = m.store('Ogive finish')
    f = Finish(shared.finish('white','DELTA_Wing',lit=False))
    ay = f.op('ABSOLUTE',f.ax[1],col=-5)
    normal = f.node('NewGeometry',-5).outputs['Normal']
    t = f.node('VectorTransform',-4,normal)
    t.vector_type = 'NORMAL'
    t.convert_from = 'WORLD'
    t.convert_to = 'OBJECT'
    top = f.remap(f.node('SeparateXYZ',-3,t.outputs[0]).outputs[2],.14,.65,0.,1.)
    grain = f.noise((1.58,3.8,3.11),2.45)
    f.paint(f.remap(grain,.17,.81,.01,.88),shared.ENAMEL,'#E3E3DB')
    f.p.inputs['Coat Weight'].default_value = .85
    f.link(f.remap(grain,.14,.76,.225,.302),f.p.inputs['Roughness'])
    f.link(f.remap(grain,.23,.81,.056,.120),f.p.inputs['Coat Roughness'])
    pressed = m.bind(f,img,f.ax[0],ay,top)
    h = f.op('MULTIPLY',f.op('SUBTRACT',pressed,.62),top)
    f.bump(f.op('ADD',h,f.op('MULTIPLY',grain,.059)),.0136)
    return f.m


def heat_strap_paint(kit):
    m = kit.mat('shield')
    f = Finish(m)
    # Titanium corner plate, wiped lengthwise and slightly blued at the joint.
    coarse = f.noise((2.,19.,24.))
    rubbed = f.noise((16.,228.,265.),2.)
    cold=f.paint(f.remap(coarse,.21,.78,.05,.92),'#84796C','#B4AFAA')
    # Warm reflection of the nearest jet in the moving returns, including
    # the soft upper right of S1. The same steel on the windows stays cold.
    cycle=f.node('Value',-6)
    cycle.label='Glancing reheat'
    for frame in (-2,283):
        cycle.outputs[0].default_value=frame*.113
        cycle.outputs[0].keyframe_insert('default_value',frame=frame)
    f.nt.animation_data.action.name='DELTA_Heat shield reflection'
    base.master(f.nt,linear=True)
    n=f.node('TexNoise',-4,f.co)
    n.noise_dimensions='4D'
    f.link(cycle.outputs[0],n.inputs['W'])
    n.inputs['Scale'].default_value=3.94
    n.inputs['Detail'].default_value=2.7
    side=f.op('ABSOLUTE',f.op('SUBTRACT',f.op('ABSOLUTE',f.ax[1]),5.6))
    weight=f.op('MULTIPLY',f.remap(f.ax[0],44.94,46.78,.0,.43),
                f.remap(side,1.49,1.74,1.,0.))
    weight=f.op('MULTIPLY',weight,f.remap(n.outputs[0],.26,.73,.13,1.))
    f.paint(weight,cold,'#D98E55')
    f.link(f.remap(rubbed,.23,.73,.243,.477),f.p.inputs['Roughness'])
    f.bump(rubbed,.000056)


# ---- Mesh batches and pressure-skin charts ----

class Part:
    """Batch one assembly, with lofts and rings sharing their vertices."""
    def __init__(self, kit, name, parent=None, pivot=(0,0,0)):
        self.kit = kit
        self.name = 'DELTA_'+name
        self.parent = parent or base.jet()
        self.pivot = Vector(pivot)
        self.verts,self.faces,self.keys,self.ids,self.sm = [],[],[],[],[]

    def row(self, points):
        start = len(self.verts)
        self.verts.extend(points)
        return list(range(start,len(self.verts)))

    def face(self, ids, key, hand=1, smooth=False):
        if key not in self.keys:
            self.keys.append(key)
        self.ids.append(self.keys.index(key))
        self.sm.append(smooth)
        self.faces.append(ids[::hand])

    def bridge(self, r, t, key, hand=1, closed=True, smooth=True):
        for i in range(len(r) if closed else len(r)-1):
            j = (i+1)%len(r)
            self.face((r[i],r[j],t[j],t[i]),key,hand,smooth)

    def mesh(self):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.verts,[],self.faces)
        for key in self.keys:
            me.materials.append(self.kit.mat(key))
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        ob = bpy.data.objects.new(self.name,me)
        self.kit.coll.objects.link(ob)
        ob.parent = self.parent
        ob.location = -self.pivot
        return ob

    def rod(self, p, q, radius, key, end=None, n=12):
        p,q = Vector(p),Vector(q)
        axis = (q-p).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        dirs = [cos(tau*i/n)*u+sin(tau*i/n)*v for i in range(n)]
        a = self.row([tuple(p+radius*d) for d in dirs])
        b = self.row([tuple(q+(end if end is not None else radius)*d) for d in dirs])
        self.bridge(a,b,key)
        self.face(a,key,-1)
        self.face(b,key)


class Skin:
    """Small curved components in a local UV chart, h outward in metres."""
    def __init__(self, part, mapping, hand):
        self.b, self.at, self.hand = part,mapping,hand

    def bead(self, a, b, w, mat, h=.0015, w1=None, step=.061):
        x,z = a
        dx,dz = b[0]-x,b[1]-z
        l = hypot(dx,dz)
        n = max(1,ceil(l/step))
        for j in range(n+1):
            t = j/n
            u,v = x+t*dx,z+t*dz
            r = .5*(w if w1 is None else w+(w1-w)*t)/l
            row = self.b.row([self.at(u+dz*i*r,v-dx*i*r,h) for i in (1,-1)])
            if j:
                self.b.bridge(prev,row,mat,-self.hand,False)
            prev = row

    def panel(self, x,z,w,h,r, layers, fill=None, n=4):
        # (inset, elevation, material of the band just crossed).
        # Straight runs are also sampled; a chord can sink into the fairing.
        nx = max(1,ceil((w-2*r)/.092))
        nz = max(1,ceil((h-2*r)/.054))
        for j,(d,e,key) in enumerate(layers):
            rim = shared._perimeter(x,z,w-2*d,h-2*d,max(.0002,r-d),n)
            pts = []
            for k,((u,v),(a,c)) in enumerate(zip(rim,rim[1:]+rim[:1])):
                steps = (nx if k//(n+1)%2==0 else nz) if k%(n+1)==n else 1
                pts.extend((u+(a-u)*i/steps,v+(c-v)*i/steps) for i in range(steps))
            row = self.b.row([self.at(u,v,e) for u,v in pts])
            if j:
                self.b.bridge(prev,row,key,self.hand,smooth=False)
            prev = row
        if fill:
            for t in (.74,.47,.23):
                row = self.b.row([self.at(x+t*(u-x),z+t*(v-z),e) for u,v in pts])
                self.b.bridge(prev,row,fill,self.hand)
                prev = row
            self.b.face(row,fill,self.hand,True)

    def lid(self,x,z,w,h,r,colour='ivory',height=.005):
        self.panel(x,z,w,h,r,[(0,.0005,None),(.003,.002,'line'),
                   (.008,.002,'seal'),(.010,height-.001,'dural'),(.013,height,colour)],colour)

    def screw(self,u,v,r,h=.002,key='dural',n=10):
        # Countersunk collar, turned sloping head, screwdriver recess.
        at = self.at
        for j,(s,d,m) in enumerate(((1.,0,''),(.79,.0001,'seal'),(.67,.0015,key))):
            row = self.b.row([at(u+r*s*cos(tau*i/n),v+r*s*sin(tau*i/n),h+d) for i in range(n)])
            if j:
                self.b.bridge(prev,row,m,self.hand,smooth=False)
            prev = row
        self.b.face(row,key,self.hand)
        a = self.b.kit.rng.uniform(-pi,pi)
        c,s = cos(a)*r,sin(a)*r
        self.b.face(self.b.row([at(u+i*c-j*s,v+i*s+j*c,h+.0018)
                        for i,j in ((-.49,-.092),(.49,-.092),(.49,.092),(-.49,.092))]),'dark',self.hand)


def fin(b,s):
    return Skin(b,lambda x,z,h:base.fin_point(x,z,s,h),-s)

def hull(x,z,s,h=0):
    w,k,t = shared._hermite(shared._BODY,x)
    v = (2*z-t-k)/(t-k)
    return (x,s*(w*sqrt(max(0.,1-v*v))+h),z)

def wing(b,s,d):
    return Skin(b,lambda x,y,h:(x,s*y,WZ(x,y,d>0)+d*h),s*d)

def hinge(z):
    return 52.054-.019*(z-5.)

def blue(z):
    return any(a<=z<=b for a,b in zip(BANDS[::2],BANDS[1::2]))


# ---- Fixed enamel and control surfaces of the fin ----

def lacquer(prefix,kind,tail=None,body=None):
    """Broad change of curvature before a joint resolves. Preserve the base hues."""
    m = shared.finish(kind,'DELTA_'+prefix,lit=False)
    f = Finish(m)
    p = f.p
    u,_,v = f.ax
    tone = f.noise((1.73,3.44,3.11),3.45)
    # The high-gloss enamel does not have a uniformly flat reflecting surface.
    # Low pressure ripple, different on the rear spar and the two rudders.
    if tail:
        left = f.op('ADD',u,f.op('MULTIPLY',v,.019,col=-4),col=-3)
        split = f.remap(left,52.135,52.168,0.,1.)
        # Upper rudder and lower rudder have slightly different finish.
        joint = f.op('MULTIPLY',f.remap(v,3.958,3.987,.56,.98),
                     f.op('MULTIPLY',f.remap(v,1.22,1.245,0.,1.),f.remap(v,6.181,6.202,1.,0.)))
        split = f.op('MULTIPLY',split,joint)
        stain = f.op('ADD',f.remap(tone,.24,.74,.015,.242),f.op('MULTIPLY',split,.71))
        broad = f.noise((.85,1.12,1.16),1.)
        coat = f.op('ADD',f.remap(broad,.27,.74,.038,.084),f.op('MULTIPLY',split,.108))
        p.inputs['Coat Weight'].default_value = .94 if kind=='white' else .71
        p.inputs['Metallic'].default_value = .012
        f.link(coat,p.inputs['Coat Roughness'])
        if kind=='white':
            f.paint(stain,shared.ENAMEL,'#CDD3D3')
        else:
            f.paint(stain,shared.FIN_BLUE,'#283F67')
        f.link(f.remap(tone,.29,.72,.224,.327),p.inputs['Roughness'])
        mask,img = tail
        if kind=='white':
            pressed = mask.bind(f,img,u,v,deposit='#60574D',wash='#FAFBF9',polish=.68)
        else:
            pressed = mask.bind(f,img,u,v,deposit='#090F1C',wash='#6F819B',polish=.25)
        f.bump(f.op('ADD',pressed,f.op('MULTIPLY',broad,.158)),.023)
    else:
        f.paint(f.remap(tone,.22,.75,.08,.93),shared.ENAMEL,'#E6E5DE')
        p.inputs['Coat Weight'].default_value = .52
        broad = f.noise((2.05,2.93,3.52),2.25)
        f.link(f.remap(tone,.22,.75,.203,.326),p.inputs['Roughness'])
        f.link(f.remap(broad,.24,.75,.073,.105),p.inputs['Coat Roughness'])
        pressure,img=body
        dish=pressure.bind(f,img,u,v,deposit='#675E50',wash='#F5F5F0',polish=.50)
        f.bump(f.op('SUBTRACT',f.op('MULTIPLY',broad,.084),dish),.017)
    return m



def aft_enamel():
    """Film from the last cabin bay to the hinge line of the bumper.
    The red band and the white below it are on the same stressed skin."""
    m=Wear(1792,31.8,-1.58,24.72,3.16,SEED+180)
    r=m.rng
    x=m.x0+(np.arange(m.size)+.5)*m.w/m.size
    z=m.y0+(np.arange(m.size)+.5)*m.h/m.size
    def g(d,w):
        return np.exp(-(d/w)**2)
    def ramp(d,w):
        return np.clip(.5+d/w,0.,1.)
    def active(x0,z0,w,h):
        left=max(0,int((x0-.5*w-m.x0)*m.size/m.w))
        right=min(m.size,ceil((x0+.5*w-m.x0)*m.size/m.w))
        low=max(0,int((z0-.5*h-m.y0)*m.size/m.h))
        high=min(m.size,ceil((z0+.5*h-m.y0)*m.size/m.h))
        return m.grid[low:high,left:right],x[None,left:right]-x0,z[low:high,None]-z0
    # Different lacquer ages on adjacent courses and a shallow trough
    # where each narrow circumferential butt strap supports the two skins.
    stations=(31.58,34.79,37.98,41.18,*ROOT_SPLICES)
    for j,(lo,hi) in enumerate(zip(stations,stations[1:])):
        bay=ramp(x-lo,.039)*ramp(hi-x,.043)
        wear=(.04,.009,.036,.004,.051,.023,.009,.043)[j]
        m.grid[:,:,0]+=bay[None,:]*(wear+.034*ramp(-z[:,None]-.43,.059))
        m.grid[:,:,1]+=bay[None,:]*r.uniform(.031,.19)*g(z[:,None]-.96,.31)
    for u in stations[1:]:
        sel,xs,zs=active(u,0.,.78,3.16)
        sel[:,:,0]+=(.128*g(xs,.038)+.048*g(xs+.031,.127))*(.82+.18*np.cos(zs*6.+u))
        sel[:,:,2]+=(.168*g(xs,.045)+.081*g(xs-.056,.157))*(.7+.2*np.cos(zs*4.3+u))
        sel[:,:,1]+=.091*g(xs+.044,.022)
    # Raised lips, door seats and small changes of curvature in the paint.
    for u,v,w,h,rad in ((48.5,.052,1.226,.535,.055),(46.723,.46,.367,.235,.047),
                        (52.583,.319,.386,.214,.052),(49.71,.516,.106,.106,.052)):
        sel,xs,zs=active(u,v,w+.69,h+.63)
        a=np.abs(xs)-w*.5+rad
        c=np.abs(zs)-h*.5+rad
        d=np.hypot(np.maximum(a,0),np.maximum(c,0))+np.minimum(np.maximum(a,c),0)-rad
        sel[:,:,0]+=.224*g(d,.021)+.073*g(d-.009,.063)
        sel[:,:,1]+=.67*ramp(-d,.032)+.23*g(d+.062,.03)
        sel[:,:,2]+=.309*g(d,.021)+.137*g(d-.017,.067)
    # Set down the proud airbrake door on its seal. Wipe the forward heel.
    sel,xs,zs=active(48.5,.052,1.21,.51)
    sel[:,:,0]*=.21
    for x0,z0 in ((47.902,-.10),(47.906,.203),(48.99,-.104),(48.99,.21)):
        m.run(x0,z0,.40,-.014,.051,.22)
        m.run(x0,z0,.014,-.16,.023,.24)
    for i in range(12):
        m.run(49.105,r.uniform(-.196,-.104),r.uniform(.27,1.42),
              r.uniform(.007,.078),r.uniform(.011,.034),r.uniform(.052,.25))
    for i in range(11):
        m.run(49.734,.516+r.uniform(-.035,.033),r.uniform(.106,.89),
              r.uniform(-.028,.021),r.uniform(.006,.046),r.uniform(.06,.24))
    # Spray along the lower skin, blown aft along the rising keel. The air
    # above it stays clean. Residue gathers about the tail bumper mounting.
    for i in range(46):
        x0=r.uniform(46.95,50.82)
        z0=shared._hermite(shared._BODY,x0)[1]+r.uniform(.097,.41)
        length=r.uniform(.48,2.78)
        m.run(x0,z0,length,length*r.uniform(.145,.199),
              r.uniform(.019,.077),r.uniform(.038,.124))
    for i in range(18):
        x0=r.uniform(51.59,52.97)
        z0=shared._hermite(shared._BODY,x0)[1]+r.uniform(.011,.093)
        length=r.uniform(.19,1.07)
        m.run(x0,z0,length,length*r.uniform(.15,.26),
              r.uniform(.011,.044),r.uniform(.09,.245))
    for u in (46.734,49.710,52.457,52.747):
        v=.452 if u<48. else .466 if u<51. else .247
        m.run(u,v,.02,-r.uniform(.148,.35),r.uniform(.021,.039),r.uniform(.32,.52))
    # Narrow wiping paths outside the latches.
    for u,v in ((46.723,.46),(52.583,.319)):
        for a in (2.03,2.85,4.88):
            m.arc(u,v,.247,a,a+r.uniform(.45,.81),.63)
    # Old colour under the plugs undisturbed by the polishing cloth.
    for i,u in enumerate(shared.WINDOW_X):
        if u<32.2:
            continue
        for d in (-1,1):
            m.run(u+d*.077,.224,.033,-r.uniform(.141,.41),.021,r.uniform(.225,.51))
        m.run(u+.082,.417,.36,.009,.034,.117)
        m.run(u+.077,.239,.22,.004,.012,.16)
        m.stroke(u-.092,.39,.23,.023,.091,.073,1)
    for u in (34.79,37.98,41.18,44.38):
        m.stroke(u+.237,.618,.68,-.005,.19,.107,1)
    # Lacquer nicks along the masking line and around seal corners, not
    # screen-space marks. Only a few corners have gone through to primer.
    for k,u in enumerate((33.21,34.75,35.003,36.992,38.44,39.089,41.20,41.23,43.77,
                          44.354,44.375,45.05)):
        v=.636 if k in (1,3,4,7,8,11) else .018
        m.stroke(u,v,r.uniform(.018,.069),.001,.012 if k%3 else .019,.86,1)
    for v in (.11,.145,.533):
        u=45.06+.33*(v-.017)/.62
        m.stroke(u,v,-.013,.013,.014,.77,1)
    # Ease out the first bay lest the projection end on a horizontal ledge.
    m.grid[:,:,:3]*=ramp(x[None,:,None]-32.46,1.13)
    return m,m.store('Pressure hull and stripe')


def stripe_paint(aft):
    f=Finish(shared.finish('red','DELTA_Test red',lit=False))
    streak=f.noise((.98,5.2,8.35),2.7)
    broad=f.noise((.86,.93,1.55),1.7)
    shade=f.remap(streak,.237,.716,.013,.62)
    f.paint(shade,shared.TEST_RED,'#AE323E')
    f.p.inputs['Coat Weight'].default_value=.53
    f.link(f.remap(streak,.18,.73,.221,.329),f.p.inputs['Roughness'])
    f.link(f.remap(broad,.22,.77,.069,.128),f.p.inputs['Coat Roughness'])
    m,img=aft
    recessed=m.bind(f,img,f.ax[0],f.ax[2],deposit='#4B1B21',wash='#D78768',polish=.47)
    f.bump(f.op('SUBTRACT',f.op('MULTIPLY',broad,.092),recessed),.016)
    for suffix in ('','.001'):
        assign(base.jet('Cheatline'+suffix),0,f.m)
        assign(base.jet('Windows'+suffix),1,f.m)


def coat_001():
    stabilizer = base.jet('Vertical.stabilizer')
    tail = fin_surface()
    assign(stabilizer,0,lacquer('Fin enamel','white',tail))
    assign(stabilizer,1,lacquer('Fin navy','navy',tail))
    # F-WTSS is a single coat, on the two original tessellated outlines.
    # The satin paint keeps its density while the camera overtakes the fin.
    ink=Finish(shared.finish('ink','DELTA_Registration',lit=False))
    n=ink.noise((6.,4.,11.),2.1)
    ink.paint(ink.remap(n,.28,.71,.0,.89),shared.INK,'#222733')
    ink.link(ink.remap(n,.24,.71,.297,.46),ink.p.inputs['Roughness'])
    ink.p.inputs['Specular IOR Level'].default_value=.24
    ink.p.inputs['Metallic'].default_value=.018
    ink.p.inputs['Coat Weight'].default_value=.056
    for ob in bpy.data.collections['BASE_AIR'].objects:
        if ob.name.startswith(base.PREFIX+'.Fin.reg'):
            assign(ob,0,ink.m)
    aft=aft_enamel()
    stripe_paint(aft)
    shell = lacquer('RR58 lacquer','white',body=aft)
    assign(base.jet('Monocoque'),0,shell)
    ogive = ogive_lacquer()
    for _,name in SIDES:
        for component in ('Ogive','Tip'):
            assign(base.jet(name+'.'+component),0,ogive)
    # A station seam terminates against the upper and lower airbrake seals.
    # Limit the change to one curve. Do not cut the pressure hull.
    for ob in bpy.data.collections['BASE_AIR'].objects:
        if ob.type!='CURVE' or not ob.name.startswith(base.PREFIX+'.Frame'):
            continue
        if abs(ob.data.splines[0].points[0].co.x-48.62)>.0005:
            continue
        m = shared.finish('seam','DELTA_Frame',lit=False)
        f = Finish(m)
        v = f.op('ABSOLUTE',f.op('SUBTRACT',f.ax[2],.052))
        gate = f.op('GREATER_THAN',v,.268)
        air = f.node('BsdfTransparent',0)
        pick = f.node('MixShader',1,gate,air.outputs[0],f.p.outputs[0])
        f.link(pick.outputs[0],m.node_tree.nodes['Material Output'].inputs[0])
        assign(ob,0,m)


def rivet(p,x,z,r=.008,h=.0011,metal='ivory',seat='line',n=8):
    """Painted-over flush head with a narrow discoloured rim."""
    ring = [(r*cos(tau*i/n),r*sin(tau*i/n)) for i in range(n)]
    a,c = [p.b.row([p.at(x+dx*k,z+dz*k,h+t) for dx,dz in ring])
           for k,t in ((1.,0),(.70,.00048))]
    p.b.bridge(a,c,seat,p.hand)
    p.b.face(c,metal,p.hand)


def taper(t,run=.14):
    a = max(0.,min(t/run,(1.-t)/run,1.))
    return a*a*(3.-2.*a)



def fin_hardware(kit,s,name):
    """Flush head groups on the covers and two longitudinal splices.
    Put the denser runs on the port side that the apron camera follows."""
    b=Part(kit,name+'.Fin cover fastenings')
    p=fin(b,s)
    rng=random.Random(SEED+s*133)
    for j,z in enumerate(BEARINGS):
        x=hinge(z)
        # Hinge pins and a small steel keeper across the rubber.
        p.panel(x-.043,z,.058,.061,.011,[(0,.001,None),
                (.004,.003,'seal'),(.008,.007,'retainer')],'ivory',3)
        p.screw(x-.045,z,.011,.0073,'fe',9)
        b.rod(p.at(x+.008,z-.027,.011),p.at(x+.008,z+.028,.011),.013,'nickel',n=10)
        b.rod(p.at(x+.008,z-.011,.011),p.at(x+.008,z+.016,.011),.014,
              'edge' if j in (0,2) else 'grip',n=12)
        # A single catch button pressed into the bearing strip.
        p.bead((x+.11,z-.004),(x+.152,z+.002),.014,'line',.0067,.009)
    # Two long, shallow saddles locate the halves of the actuator fairing.
    for d in (-1,1):
        for x0,x1 in ((51.119,52.049),(52.152,53.261)):
            for j in range(32):
                u=x0+(x1-x0)*j/31
                t=(u-51.10)/2.164
                h=.019+.098*sin(t*pi)
                row=b.row([p.at(u,3.94+d*(h+a),v) for a,v in
                           ((-.043,.003),(-.019,.012),(.001,.007),(.005,.002),(.014,.0005))])
                if j:
                    for i,key in enumerate(('blue','indigo','blue','deep')):
                        b.face((prev[i],row[i],row[i+1],prev[i+1]),key,-s*d,i<2)
                prev=row
    # Main collar on the linkage. A tool flat, four short ears and an
    # irregularly burnished centre on the little cap.
    x=52.112
    z=3.94
    b.rod(p.at(x,z,.112),p.at(x,z,.127),.048,'deep',.041,n=18)
    b.rod(p.at(x,z,.126),p.at(x,z,.131),.031,'indigo',.028,n=12)
    b.rod(p.at(x,z,.130),p.at(x,z,.133),.018,'nickel',.015,n=6)
    p.bead((x-.013,z+.003),(x+.012,z-.003),.006,'dural',.1334)
    for u,d in ((-.037,1),(.035,-1),(-.036,-1),(.035,1)):
        b.rod(p.at(x+u,z+d*.035,.096),p.at(x+u,z+d*.035,.114),.011,'retainer',n=8)
    # Inner lip of the tracking pin against the target. Metal stays inside
    # the footprint of the shared boss, short of the aerial itself.
    x,z=51.417,6.553
    b.rod(p.at(x,z,.003),p.at(x,z,.012),.060,'deep',.056,n=24)
    b.rod(p.at(x,z,.011),p.at(x,z,.021),.053,'nickel',.045,n=24)
    for j in range(3):
        u=51.248-.137*j
        rivet(p,u,6.604,.010,.0019,'ivory','line')
    if s<0:
        # Fitted in sections. Vary the setback on the two repaired joints.
        for j,z in enumerate(FIN_SCARFS):
            for u in (-.14,-.077,.07,.138):
                v=z+u
                a,_,_=shared._hermite(shared._FIN,v)
                x=a+.212+.089*(6.96-v)/4-.041
                blue_ink=blue(v)
                rivet(p,x,v,.0095,.0023,'indigo' if blue_ink else 'dural',
                      'deep' if blue_ink else 'line')
            if j in (0,4):
                # Small scarf returns at the two forward panel joints.
                a=shared._hermite(shared._FIN,z)[0]
                for i in range(26):
                    u=a+.025+(.248 if j==0 else .211)*i/25
                    row=b.row([p.at(u,z+d,h) for d,h in
                               ((-.02,.001),(-.013,.004),(-.007,.0047),(.004,.003),(.017,.001))])
                    if i:
                        for k,m in enumerate(('ivory','dural','lace','ivory')):
                            b.face((prev[k],row[k],row[k+1],prev[k+1]),m,-s,k<2)
                    prev=row
        # Occasional exposed heads in clusters. Remaining heads are filled
        # and painted over. Do not put a row through the registration.
        for x,lo,hi in FIN_LAPS:
            step=(hi-lo)/12
            for j in range(12):
                if j in (1,4,5,6) and x<50.:
                    continue
                z=lo+step*(j+.51)
                rivet(p,x-.026,z,.0088,.0015,
                      'dural' if rng.random()<.24 else 'ivory','line')
        for i,(x,count) in enumerate(((45.26,6),(46.63,9),(48.221,7),(50.88,11),(51.842,3))):
            for j in range(count):
                u=x+.067*j
                if 51.185<u<51.227:
                    continue
                metal='nickel' if j==count-1 and i in (1,3) else 'ivory'
                rivet(p,u,1.629+.0015*sin(j*2),.009,.0017,metal,'line')
        # End returns on the rudder are fastened to the rear spar. A few
        # fasteners are still bright under the paint.
        for v in (1.292,2.171,4.641,5.854,6.34):
            for i in range(5):
                z=v+.068*i
                x=shared._hermite(shared._FIN,z)[1]
                rivet(p,x-.118,z,.009,.0019,
                      'indigo' if blue(z) else 'ivory','deep' if blue(z) else 'line')
        for z in (1.23,6.194):
            end=shared._hermite(shared._FIN,z)[1]
            d=1 if z<2. else -1
            for j in range(4):
                rivet(p,hinge(z)+.27+.073*j,z+.067*d,.011,.0018,'dural','line')
            for j in range(6):
                rivet(p,end-.133-.081*j,z+.067*d,.0097,.0017,'ivory','line')
    b.mesh()


def fin_joints(kit,s,name):
    """Removable nose sections and a few locks. Clear the cine target and name."""
    b = Part(kit,name+'.Fin leading edge and cap')
    p = fin(b,s)
    # Leading-edge stop line. Use the same loft as the common fin.
    def line(z):
        a,c,t = shared._hermite(shared._FIN,z)
        return a+.212+.089*(6.96-z)/4
    levels = sorted(set((1.69,*BANDS,*FIN_SCARFS,6.94)))
    for a,c in zip(levels,levels[1:]):
        key = 'indigo' if blue((a+c)*.5) else 'lace'
        n = ceil((c-a)/.075)
        for i in range(n):
            u,v = a+(c-a)*i/n,a+(c-a)*(i+1)/n
            p.bead((line(u),u),(line(v),v),.0066,key,.0019)
    for z in FIN_SCARFS:
        x = line(z)
        a = shared._hermite(shared._FIN,z)[0]
        colour,key = ('indigo','blue') if blue(z) else ('line','ivory')
        p.bead((a+.022,z),(x,z),.007,colour,.0022,step=.012)
        for dz in (-.036,.036):
            for dx in (-.063,.044):
                rivet(p,x+dx,z+dz,.008,.0024,key,colour)
    # The upper skin and the heel of the rudder are capped separately.
    for z,x0,x1 in ((6.802,52.08,53.651),(6.802,line(6.802),51.292),
                    (6.176,line(6.176),51.989),(1.581,43.82,hinge(1.581)-.019),
                    (1.10,52.15,54.76)):
        if z<1.6 and x0<REG_X:
            x0 = max(x0,line(z))
        p.bead((x0,z),(x1,z),.0064,'lace',.0015)
        for i in range(3):
            rivet(p,x1-.074-i*.107,z-.025,.0078,.001,'ivory','lace')
    # Fine chordwise lap joins away from the registration.
    for x,a,c in FIN_LAPS:
        p.bead((x,a),(x,c),.0068,'lace',.0011)
    # Inspection tabs at the root spar; a pair near the target bracket.
    for x,z in ((46.709,1.83),(48.444,1.724),(51.226,6.545)):
        p.panel(x,z,.105,.076,.013,[(0,.0006,None),(.006,.0016,'line'),
                    (.010,.0029,'dural')],'ivory',3)
        for dx in (-.027,.027):
            p.screw(x+dx,z,.009,.0031,'fe',8)
    b.mesh()


def rudder_bearings(kit,s,name):
    """Compressed rubber with a rolled edge and two rows of hinge cheeks."""
    b = Part(kit,name+'.Hinge shoes and rudder edge')
    p = fin(b,s)
    # Shallow curved return turns a little sky into the long gap as we pan.
    zones = sorted((1.23,*BANDS,6.194,6.937))
    for a,c in zip(zones,zones[1:]):
        navy = blue((a+c)*.5)
        count = max(3,ceil((c-a)/.082))
        for i in range(count+1):
            z = a+(c-a)*i/count
            x = hinge(z)
            row = b.row([p.at(x+dx,z,h) for dx,h in (
                (.010,.001),(.017,.0068),(.029,.0076),(.046,.006),(.069,.0012))])
            if i:
                for k,m in enumerate(('splice','indigo','blue','blue') if navy
                                     else ('line','lace','ivory','ivory')):
                    b.face((prev[k],prev[k+1],row[k+1],row[k]),m,-s,True)
            prev = row
    # Bearing fastenings sit in white, just past the soft lips.
    for idx,z in enumerate(BEARINGS):
        x = hinge(z)
        p.panel(x+.119,z,.179,.074,.031,[(0,.00073,None),(.006,.003,'lace'),
               (.013,.006,'ivory')],'skin',4)
        for u in (.089,.178):
            p.screw(x+u,z,.0108,.0062,'nickel' if idx in (0,3) else 'dural')
        for dz in (-.018,.018):
            p.bead((x-.026,z+dz),(x+.047,z+dz),.010,'splice',.012)
        p.bead((x-.025,z),(x+.051,z),.029,'fe',.0118)
    # At the split the fairing on this prototype was blue, with a short
    # rubbed line of light on it. Rivets stop on either side of the cover.
    for d in (-1,1):
        for k in range(11):
            x = 51.205+k*.184
            z = 3.94+d*(.045+.087*sin((x-51.1)*pi/2.164))
            rivet(p,x,z,.0103,.0034,'indigo' if k%4 else 'retainer','deep')
    fairing_join(b,s)
    p.panel(hinge(1.201),1.201,.116,.077,.023,[(0,.0005,None),
                    (.004,.002,'lace'),(.009,.004,'ivory')],'skin',4)
    for i in (-1,1):
        p.screw(hinge(1.201)+.034*i,1.201,.009,.004)
    # The end cap and its few small flush fixings.
    for a,c in zip((1.255,*BANDS,6.217),(*BANDS,6.171,6.840)):
        n = ceil((c-a)/.064)
        def at(z):
            return shared._hermite(shared._FIN,z)[1]-.086
        m = 'indigo' if blue(.5*(a+c)) else 'lace'
        for j in range(n):
            z,t = a+(c-a)*j/n,a+(c-a)*(j+1)/n
            p.bead((at(z),z),(at(t),t),.0064,m,.0013)
    for z in (1.31,1.41,2.36,2.48,5.19,6.027,6.104,6.762):
        x = shared._hermite(shared._FIN,z)[1]
        rivet(p,x-.060,z,.008,.0014,'ivory','line')
    b.mesh()


def fairing_join(b,s):
    """Follow the two common tapered shells, not the skin hidden below them."""
    z = 3.94
    a = Vector(base.fin_point(51.10,z,s,.002))
    c = Vector(base.fin_point(52.11,z,s,.021))
    e = Vector(base.fin_point(53.264,z,s,.002))
    up = Vector((0,0,1))
    for u,v,r0,r1,t0,t1 in ((a,c,.011,.095,.28,.945),(c,e,.091,.009,.051,.82)):
        tangent = (v-u).normalized()
        out = s*up.cross(tangent)
        for i in range(32):
            t = t0+(t1-t0)*i/31
            centre = u.lerp(v,t)
            radius = r0+(r1-r0)*t
            # Overlap lip, with one worn edge. The unpolished gaps continue
            # round the hinge rather than drawing a line through the joint.
            row = b.row([tuple(centre+(radius+h)*(cos(q)*out+sin(q)*up)) for q,h in
                        ((-.158,.0003),(-.103,.0024),(-.04,.0043),(.211,.0046),
                         (.272,.0035),(.336,.0004))])
            if i:
                bright = 'dural' if i in (1,2,7,16,17,29,31) else 'wear'
                for k,key in enumerate(('blue','indigo',bright,'nickel','blue')):
                    b.face((prev[k],row[k],row[k+1],prev[k+1]),key,-s)
            prev = row
        for t in (.36,.764):
            m = u.lerp(v,t)
            r = r0+(r1-r0)*t
            b.rod(m-.008*tangent,m+.008*tangent,r+.0024,'indigo',n=24)
            b.rod(m+.006*tangent,m+.012*tangent,r+.0028,'seal',n=24)
            b.rod(m+out*r,m+out*(r+.004),.010,'nickel',n=10)


def root_strip(kit,s,name):
    """Blend the concave radius into both real surfaces, end it before the lamp."""
    b = Part(kit,name+'.Dorsal fillet')
    stations = [43.06+(54.71-43.06)*j/144 for j in range(145)]
    for sx in ROOT_SPLICES:
        stations = [x for x in stations if abs(x-sx)>.077]
        stations.extend(sx+dx for dx in (-.069,-.041,-.034,-.006,.006,.034,.041,.069))
    for j,x in enumerate(sorted(stations)):
        w,k,t = shared._hermite(shared._BODY,x)
        def body(y):
            return (k+t)/2+(t-k)/2*sqrt(max(0.,1-(y/w)**2))
        def side(z):
            return abs(base.fin_point(x,z,s)[1])
        z = t
        for _ in range(8):
            z = body(side(z))
        y = side(z)
        f = .17+.83*min(1.,(x-43.06)/1.20,(54.71-x)/1.39)
        width = f*min(.155,(w-y)*.65)
        near = min(abs(x-q) for q in ROOT_SPLICES)
        proud = .0023 if near<.035 else 0.
        def at(a):
            yy = y+width*a*a
            zz = z+.147*f*(1-a)**2
            return (x,s*(yy+side(zz)-y+.0026+proud),zz+body(yy)-z+.0026+proud)
        steps = (0,.012,.038,.093,.18,.31,.48,.65,.79,.893,.948,.978,1)
        row = b.row([at(a) for a in steps])
        if j:
            dx = min(abs(.5*(last+x)-q) for q in ROOT_SPLICES)
            for i in range(len(row)-1):
                key = 'line' if i in (0,11) else 'ivory' if i in (1,10) else 'skin'
                if dx<.007:
                    key='line'
                elif dx<.04:
                    key='ivory'
                b.face((prev[i],row[i],row[i+1],prev[i+1]),key,s,True)
        if abs(near-.034)<.0005:
            # Leave the captured upper contour t intact when mapping each head.
            for a in (.122,.70):
                pt = Vector(at(a))
                direction = Vector((0,s*(1-a),a)).normalized()
                b.rod(pt-.0028*direction,pt+.0013*direction,.013,'line',.012,n=10)
                b.rod(pt+.0013*direction,pt+.0021*direction,.009,'dural',n=10)
        prev,last = row,x
    b.mesh()


def break_lips(p,s,k,z):
    """Opposed, rolled margins, with the dark common seal between them."""
    b = p.b
    u = hinge(z)+.032
    v = shared._hermite(shared._FIN,z)[1]-.057
    n = ceil((v-u)/.041)
    for d in (-1,1):
        for j in range(n+1):
            x = u+(v-u)*j/n
            t = taper(j/n,.083)
            row = b.row([p.at(x,z+d*dz,.00074+h*t) for dz,h in
                         ((.009,.002),(.013,.006),(.021,.0066),(.032,.0045),(.051,0))])
            if j:
                keys = ('splice','indigo','blue','blue') if k==1 else (
                    'splice','dural' if d>0 else 'ivory','ivory','skin')
                for i,key in enumerate(keys):
                    b.face((prev[i],row[i],row[i+1],prev[i+1]),key,-s*d,i>=2)
            prev = row
    if k!=1:
        # Flush attachments of the two short corner returns.
        for x0,sign in ((u+.112,1),(v-.116,-1)):
            for i in range(3):
                rivet(p,x0+.094*i*sign,z+(.067 if k else -.067),.009,.0019,'ivory','line')


def rudder(kit,s,name):
    b = Part(kit,name+'.Rudder stops and covers')
    p = fin(b,s)
    for k,(z,w,h) in enumerate(COVERS):
        x = hinge(z)-w*.5-.064
        key = 'chalk' if (s,k) in ((-1,0),(1,2)) else 'ivory'
        p.lid(x,z,w,h,.045,key)
        for j in range(HATCH_BOLTS):
            u = x+(.5*w-.031)*((j%3)-1)
            v = z+(.5*h-.029)*(1 if j<3 else -1)
            p.screw(u,v,.0105,.0051,'dural' if j%3 else 'fe')
        if k==0 or (s<0 and k==2):
            p.bead((x-.059,z-.009),(x+.078,z+.020),.052,'dirt',.0053,.019)
        p.panel(x,z,.103,.043,.018,[(0,.0054,None),(.006,.006,'seal'),(.01,.008,'nickel')],'fe')
        d=(.002,-.004,.001)[k]
        b.rod(p.at(x-.031,z+d,.008),p.at(x+.03,z-d,.008),.0079,'dural',.0068,n=10)
        b.rod(p.at(x-.03,z+d,.008),p.at(x-.03,z+d,.012),.0105,'nickel',n=10)
    # Low compression lips, starting just outside the existing rubber joint.
    for k,z in enumerate(RUDDER):
        v = shared._hermite(shared._FIN,z)[1]-.022
        break_lips(p,s,k,z)
        if s<0:
            x = v-(.58,.38,.23)[k]
            w=(.087,.061,.077)[k]
            p.bead((x,z),(x+w,z),.028,'splice',.0128,.022)
            p.bead((x+.009,z-.012),(x+.016,z+.012),.008,'dark',.0132)
            p.bead((x+w-.021,z-.011),(x+w-.017,z+.011),.007,'retainer',.0132)
    for l,r in zip((1.23,*BANDS),(*BANDS,6.94)):
        for d in (-1,1):
            p.bead((hinge(l)+d*.019,l),(hinge(r)+d*.019,r),.016,
                   'indigo' if blue(.5*(l+r)) else 'lace',.002)
    # Forward and aft collars meet across the raised navy actuator fairing.
    for x,r,key in ((52.084,.095,'indigo'),(52.111,.097,'seal'),(52.13,.094,'blue')):
        m = base.fin_point(x,3.94,s,.021)
        b.rod((x-.011,m[1],m[2]),(x+.012,m[1],m[2]),r,key,n=24)
    b.mesh()


# ---- Cone, airbrakes and the deployed tail bumper ----

def polar(x,t,h=0):
    """Pressure hull, t from the crown toward starboard."""
    w,k,v = shared._hermite(shared._BODY,x)
    return (x,(w+h)*sin(t),(k+v)/2+(.5*(v-k)+h)*cos(t))


def airbrake(kit,s,name):
    b = Part(kit,name+'.Airbrake and cone hardware')
    p = Skin(b,lambda x,z,h:hull(x,z,s,h),-s)
    # Retain the single perimeter supplied in shared. Slightly rolled door
    # return, flush latches and little lock ears at the forward corners.
    x0 = 48.5
    for d in (-1,1):
        z = .052+.246*d
        p.bead((x0-.56,z),(x0+.547,z),.013,'lace',.002)
        z = .052+.158*d
        p.panel(x0-.595,z,.138,.105,.019,[(0,.001,None),(.007,.003,'lace'),
                   (.011,.006,'ivory')],'skin',3)
        x = x0-.614
        b.rod(hull(x,z-.047,s,.011),hull(x,z+.047,s,.011),.014,'nickel')
        b.rod(hull(x,z-.028,s,.013),hull(x,z+.027,s,.013),.015,'dural')
        p.screw(x0-.557,z,.009,.0062)
        for i in range(5):
            rivet(p,x0-.428+i*.225,z+.05*d,.009)
        p.panel(x0+.49,z,.115,.056,.017,[(0,.001,None),(.005,.0015,'line'),
                        (.008,.003,'dural')],'ivory',3)
        p.screw(x0+.49,z,.011,.0034)
    # A few broad streaks aft of the door's lower catch, fading toward the seam.
    for v,w,l in ((-.092,.020,.24),(-.148,.023,.53),(-.151,.007,.27)):
        p.bead((49.115,v),(49.115+l,v+.045*l),w,'smear',.0011,.001)
    # Little socket aft of the last hatch, visible in look_restored_upper_wing.
    u,v = 49.71,.516
    p.panel(u,v,.105,.105,.052,[(0,.001,None),(.008,.002,'lace'),
                      (.014,.005,'nickel'),(.019,.004,'fe')],'dark',5)
    p.bead((u+.046,v-.01),(u+.245,v-.004),.026,'smear',.0011,.002)
    # Rounded inspection panel on the taper. Its rim sits inboard of the root.
    x,z = 52.583,.319
    p.panel(x,z,.386,.214,.052,[(0,.00062,None),(.007,.002,'line'),(.012,.003,'ivory')])
    for dx in (-.148,.15):
        for dz in (-.068,.068):
            rivet(p,x+dx,z+dz,.0093,.002,'dural')
    p.bead((51.028,.50),(53.226,.519),.005,'lace',.0014)
    p.bead((53.30,.52),(55.388,.548),.005,'line',.0015)
    # Aft release catch is already a rod: add its keeper and two screws.
    p.panel(46.723,.46,.367,.235,.047,[(0,.001,None),(.006,.001,'lace')])
    for dz in (-.081,.081):
        p.screw(46.749,.46+dz,.009,.002,'dural')
    for x in (46.553,51.045,53.314):
        for j,t in enumerate((.692,.941,1.878,2.066,2.241)):
            pt = polar(x,s*t)
            rivet(p,x,pt[2],.009 if j==0 else .007,.0018,'dural' if j==0 else 'ivory')
    b.mesh()



def aft_joints(kit,s,name):
    """Close the pressure frame laps beside the airbrake. These are small
    groups of unfilled fasteners, mostly new heads on the service side."""
    b=Part(kit,name+'.Keel and service joints')
    p=Skin(b,lambda x,z,h:hull(x,z,s,h),-s)
    rng=random.Random(SEED+67*s)
    if s<0:
        # Stay clear of the red livery and of the two door openings.
        for x,start,count,step in (
                (37.98,.723,6,.064),(41.18,-.298,5,.053),(41.18,.81,7,.065),
                (44.38,.735,9,.066),(44.38,-.29,4,.073),
                (46.51,.633,8,.067),(46.51,-.121,7,.061),
                (48.62,.353,9,.06),(48.62,-.611,6,.063),
                (51.0,.576,6,.054),(51.0,-.187,6,.073),
                (53.27,.206,6,.053)):
            for k in range(count):
                d=-.031 if start>.45 else .029
                m='dural' if k==0 or rng.random()<.21 else 'ivory'
                rivet(p,x+d,start+k*step,rng.uniform(.0078,.0099),.0016,m,'line')
        # Particularly shallow joint between the last frame and the tail cap.
        for x0,x1,z0,z1 in ((46.559,48.595,.873,.794),
                            (48.649,50.984,.794,.669)):
            p.bead((x0,z0),(x1,z1),.005,'lace',.0011,.004)
            for j in range(4):
                f=.048+.033*j
                rivet(p,x0+(x1-x0)*f,z0+(z1-z0)*f-.024,.0088,.0016,'ivory','line')
    # Two raised pin angles at the airbrake heel. Close the ends against
    # the common gasket and put a safety catch over each inset tab.
    for d in (-1,1):
        z=.052+.158*d
        for dz in (-.034,.035):
            u=47.886
            b.rod(p.at(u,z+dz-.009,.011),p.at(u,z+dz+.008,.011),.018,
                  'fe' if d>0 else 'grip',.016,n=10)
        p.bead((48.957,z-.014),(49.023,z-.014),.009,'fe',.0045)
        b.rod(p.at(48.955,z,.004),p.at(48.983,z,.004),.007,'retainer',n=9)
        b.rod(p.at(49.0,z,.004),p.at(49.026,z,.004),.006,'edge',n=9)
        for j in range(6):
            u=48.12+j*.147
            rivet(p,u,.052+d*.306,.0086,.0015,'ivory','line')
    # Chamfer the inspection socket rather than leaving a black dot.
    p.panel(49.71,.516,.085,.085,.042,[(0,.0052,None),
            (.004,.0072,'retainer'),(.009,.008,'edge'),(.014,.0061,'grip')],n=5)
    p.bead((49.681,.501),(49.731,.491),.0068,'nickel',.0087,.004)
    for u in (52.459,52.705):
        for v in (.247,.394):
            p.screw(u,v,.0105,.0024,'retainer',9)
    p.bead((52.506,.324),(52.638,.324),.012,'line',.0014,.007)
    # Doubler around the tail skid. The keel curves beyond the door line,
    # so sample the panel using angular coordinates from the belly.
    def near(x,v,h):
        return polar(x,s*(pi-v),h)
    for x0,x1 in ((51.317,51.584),(51.603,52.788),(52.804,53.176)):
        for i in range(21):
            x=x0+(x1-x0)*i/20
            a=.399+.142*(x-51.317)
            row=b.row([near(x,a+v,h) for v,h in
                       ((-.095,.001),(-.083,.002),(-.043,.004),(.004,.004),(.019,.002))])
            if i:
                for k,key in enumerate(('line','ivory','lace','line')):
                    b.face((prev[k],row[k],row[k+1],prev[k+1]),key,-s,k in (1,2))
            if i%4==2 and x0>51.59:
                point=Vector(near(x,a-.041,.0037))
                n=Vector((-.194,s*sin(a-.041),-cos(a-.041))).normalized()
                b.rod(point-.002*n,point+.0023*n,.012,'retainer',.009,n=8)
            prev=row
    b.mesh()


def tail_lens(kit):
    b = Part(kit,'Tail light bezel')
    # No power on the navigation lights at launch. Terminate the spun cone
    # against the existing clear lens, with just a trace of burnish.
    for x,w,h,m in ((55.494,.007,.0015,'line'),(55.978,.017,.0021,'ivory'),
                    (56.159,.012,.0016,'fe'),(56.172,.027,.0021,'dural')):
        a,c = [b.row([polar(xx,tau*j/40,h) for j in range(40)]) for xx in (x,x+w)]
        b.bridge(a,c,m,-1)
    b.rod((56.189,0,.61),(56.209,0,.61),.0385,'nickel',.038,24)
    b.mesh()


def skid_recess(kit):
    b = Part(kit,'Bumper slot')
    # Longitudinal opening on the warm underside. The ground crew reach
    # and grease the pivot from the removable pair of narrow covers.
    # Parameter v is angular; use real width divided by local radius.
    def slot(x,y,h):
        w = shared._hermite(shared._BODY,x)[0]
        return polar(x,pi-y/w,h)
    p = Skin(b,slot,-1)
    # Double lips along the recess fit the ellipsoid, so the seal doesn't
    # cut across the shadow when the camera looks right up the taper.
    for j in range(47):
        x = 51.558+1.545*j/46
        side = .185-.028*j/46
        row = b.row([slot(x,v*side,h) for v,h in ((-1.29,.001),(-1.24,.005),
                     (-1.06,.009),(-.99,.002),(-.8,.002),(0,.002),
                     (.8,.002),(.99,.002),(1.06,.009),(1.24,.005),(1.29,.001))])
        if j:
            for i,m in enumerate(('line','ivory','nickel','seal','dark','dark',
                                  'seal','nickel','ivory','line')):
                b.face((prev[i],prev[i+1],row[i+1],row[i]),m)
        prev = row
    for s in (-1,1):
        for j in range(6):
            x = 51.642+j*.264
            p.screw(x,s*(.213-.005*j),.0105,.009)
        # Sliding shoe's attachment cradle.
        b.rod((51.859,.132*s,-.361),(51.923,.132*s,-.429),.043,'dural')
        b.rod((51.881,.087*s,-.404),(51.881,.17*s,-.404),.047,'fe',n=16)
        b.rod((51.881,.166*s,-.404),(51.881,.182*s,-.404),.032,'edge',n=6)
    b.mesh()


def skid_ram(kit):
    b = Part(kit,'Bumper piston and slipper',base.jet('TailSkid'))
    # Trace the actual strut centrelines so all ferrules sit against the leg.
    def ram(t,y=0):
        return (.825+.307*t,y,.161-1.414*t)
    def arm(t,y=0):
        return (1.137*t,y,-1.265*t)
    for t0,t1,r,key in ((.204,.256,.082,'nickel'),(.47,.496,.081,'nickel'),
                        (.534,.562,.085,'fe'),(.553,.584,.073,'edge'),
                        (.578,.602,.068,'dark'),(.601,.884,.0605,'wear'),
                        (.856,.895,.067,'nickel'),(.884,.954,.076,'fe')):
        b.rod(ram(t0),ram(t1),r,key,n=18)
    for s in (-1,1):
        # Paired ears either side of the pin, each peened over its own collar.
        b.rod(arm(.84,s*.066),arm(.963,s*.082),.044,'dural',.049,14)
        b.rod((1.122,.148*s,-1.233),(1.122,.159*s,-1.233),.032,'grip',n=6)
        b.rod((1.122,.157*s,-1.233),(1.122,.162*s,-1.233),.018,'edge')
        b.rod((1.109,.162*s,-1.239),(1.137,.162*s,-1.227),.004,'fe')
    # The hard-wearing plate is slightly narrower than its carrier and
    # radiused at both ends. Polish concentrated at the aft edge.
    section = ((.841,-1.312),(.86,-1.352),(.897,-1.372),(1.379,-1.373),
               (1.418,-1.357),(1.436,-1.33),(1.429,-1.315),(1.402,-1.344),
               (1.372,-1.355),(.904,-1.354),(.874,-1.343),(.85,-1.312))
    a,c = [b.row([(x,y,z) for x,z in section]) for y in (-.074,.074)]
    b.bridge(a,c,'dural',-1,smooth=False)
    b.face(a,'fe')
    b.face(c,'fe',-1)
    # Service line secured against the side of the sleeve, with a shallow bend.
    route = [ram(.134,-.062),ram(.211,-.094),ram(.304,-.093),
             ram(.373,-.089),ram(.47,-.087),ram(.502,-.079)]
    for a,c in zip(route,route[1:]):
        b.rod(a,c,.009,'grip',n=8)
    for t in (.208,.461):
        b.rod(ram(t,-.088),ram(t+.021,-.088),.016,'nickel',n=8)
    b.mesh()


def skid(kit):
    b = Part(kit,'Shoe',base.jet('TailSkid'))
    for s in (-1,1):
        for y,r,m in ((.119,.070,'fe'),(.132,.060,'dural'),(.14,.039,'nickel')):
            b.rod((1.122,s*y,-1.233),(1.122,s*(y+.014),-1.233),r,m,n=16)
        p = Skin(b,lambda x,z,h:(x,s*(.0825+h),z),-s)
        for x in (.944,1.076,1.205,1.332):
            p.screw(x,-1.315,.011,.0004)
    # Rubbed hard-facing visible along the runner. Small peened-over flakes
    # and a few horizontal scores on the two corners of the port shoe.
    rng=random.Random(SEED+76)
    for x0,s,length in CHIPS:
        for j in range(18):
            t=j/17
            x=x0+length*t
            touch=sin(pi*t)**.57
            z=-1.329+rng.uniform(-.004,.003)
            row=b.row([(x,s*y,z+touch*v) for y,v in
                       ((.0826,.008),(.0838,.005),(.0839,-.007),(.0828,-.012))])
            if j:
                for k,key in enumerate(('dural','wear' if j in (6,11) else 'edge','retainer')):
                    b.face((prev[k],row[k],row[k+1],prev[k+1]),key,s)
            prev=row
    for s in (-1,1):
        # A shallow flange narrows into the two radiused ends.
        for j in range(31):
            t=j/30
            x=.881+.516*t
            a=taper(t,.09)
            row=b.row([(x,s*(.074+y*a),-1.353+z*a) for y,z in
                       ((.0,.014),(.005,.01),(.004,.001),(-.002,-.009))])
            if j:
                for k,key in enumerate(('fe','dural','grip')):
                    b.face((prev[k],row[k],row[k+1],prev[k+1]),key,s,k==1)
            prev=row
        # Sliding ferrule and serrated stop collar under the lower pivot.
        b.rod((1.122,s*.14,-1.233),(1.122,s*.146,-1.233),.048,'fe',.045,n=20)
        b.rod((1.122,s*.146,-1.233),(1.122,s*.149,-1.233),.042,'edge',.039,n=16)
    for t,r,w,m in ((.274,.132,.103,'nickel'),(.401,.13,.028,'edge'),(.807,.109,.052,'fe')):
        b.rod((t*1.137,0,-t*1.265),((t+w)*1.137,0,-(t+w)*1.265),r,m,r-.003,20)
    b.mesh()


# ---- Elevons, engine fairings, ducts and nozzle linkage ----

def heat_strap(b,s,index):
    """Tapered U-channel on the inboard and outboard engine cutouts only."""
    if index==3:
        return
    a,c = CONTROLS[index-1]
    y0,way = (c,-1) if index==1 else (a,1)
    tip = TE(y0)
    def side(x,z,h):
        return x,s*(y0-way*h),z
    p = Skin(b,side,s*way)
    start,stop = HINGE+.026,tip-.027
    spans = 43
    for j in range(spans+1):
        u = j/spans
        x = start+(stop-start)*u
        width = .079-.029*u+.004*sin(pi*u)
        # Rolled return with a narrow witness of the compressed seal.
        section = ((width,.00035),(width-.002,.0017),(width-.005,.0017),
                   (width-.009,.0026),(.0021,.0026),(-.0011,.0019),(-.0025,.0002))
        pts = []
        for d in (1,-1):
            for yy,h in section[::d]:
                y = y0+way*yy
                pts.append((x,s*y,WZ(x,max(y0,y) if way==1 else min(y0,y),d>0)+d*h))
        row = b.row(pts)
        if j:
            mats = ('line','fe','dural','shield','edge','dural','shield',
                    'dural','edge','shield','dural','fe','line')
            for i,key in enumerate(mats):
                b.face((prev[i],row[i],row[i+1],prev[i+1]),key,-s*way,i not in (2,6,10))
        else:
            b.face(row,'dural',-s*way)
        prev = row
    b.face(row,'dural',s*way)

    # A few turned side fasteners extend around the corner.
    for j in range(11):
        x = start+.07+j*(stop-start-.155)/10
        z = (WZ(x,y0)+WZ(x,y0,False))*.5
        p.screw(x,z,.006,.0028,'fe' if j%4==0 else 'dural',10)
    for d in (-1,1):
        p = wing(b,s,d)
        for i in range(15):
            x = start+.066+i*(stop-start-.13)/14
            y = y0+way*(.046-.024*i/14)
            p.screw(x,y,.007,.00278,'grip' if i in (5,12) else 'dural',12 if s>0 else 8)
            if d<0 and i in (7,11,13):
                p.bead((x+.002,y),(x+.081,y+.003*way),.012,'grip',.0027,.0004)
        if d>0:
            continue
        # Access panel in the end rib, soft wipe mark and two quarter-turn catches.
        y = y0+way*(.232 if index==2 else .261)
        x = tip-(.528 if index==2 else .654)
        p.panel(x,y,.302,.189,.044,[(0,.00037,None),
                (.002,.0015,'lace'),(.007,.0017,'splice'),(.008,.0019,'edge'),
                (.010,.0021,'ivory')],'lid',6)
        for dx,dy in ((-.113,-.060),(-.113,.060),(.114,-.06),(.114,.06)):
            p.screw(x+dx,y+dy,.008,.00255,'nickel')
        for j in (-1,1):
            p.screw(x+j*.071,y,.013,.00268,'dural',16)
        # Hairline scuffs confined to the catch. Vary direction and reach.
        for j in range(12):
            r = b.kit.rng
            u = x+.071
            v = y+r.uniform(-.015,.015)
            p.bead((u+.014,v),(u+r.uniform(.029,.071),v+r.uniform(-.01,.029)),
                   r.uniform(.0008,.0025),'lace' if j%3==0 else 'smear',.00232,.0003)

def hem_fasteners(b,s,index,a,c):
    """Flush hardware on the narrow lower return; a cleaner upper face."""
    if index==3:
        return
    p = wing(b,s,-1)
    # The two halves meet at the existing trim joint.
    mid = sum(CONTROLS[index-1])*.5
    for y0,y1 in ((a+.09,mid-.05),(mid+.05,c-.09)):
        count = max(3,round((y1-y0)/.142))
        for i in range(count+1):
            y = y0+(y1-y0)*i/count
            x = TE(y)-.058
            p.screw(x,y,.0064,.00056,('dural','ivory','ivory','ivory','dural')[i%5],10)
    for j in range(48):
        y0 = a+.085+(c-a-.17)*j/48
        y1 = a+.085+(c-a-.17)*(j+1)/48
        p.bead((TE(y0)-.086,y0),(TE(y1)-.086,y1),.0025,'lace',.00088)
    for y in (mid-.021,mid+.021):
        for j in range(11):
            x = HINGE+.127+j*(TE(y)-HINGE-.287)/10
            p.screw(x,y,.00552,.00065,'dural' if j%6==0 else 'ivory',8)


def returned_corner(b,s,index,a,c):
    """An abrasion at the fold, a couple of staggered scratches at its ends."""
    if index>2:
        return
    sign = -1 if index==1 else 1
    end = c if index==1 else a
    r = random.Random(SEED+index*100+s)
    def mark(y,z,h):
        # z here is height above the lower edge of the formed section.
        return (TE(y)+h,s*y,WZ(TE(y),y,False)+z)
    q = Skin(b,mark,s)
    for idx,(span,height,length,w) in enumerate(CORNER_SCARS):
        u = end+span*sign
        v = height+r.uniform(-.00081,.00081)
        # A tight taper at either end of the chip in the paint.
        for j in range(18):
            t = j/17
            y = u+sign*length*t
            z = v+.0015*sin(t*3.44)+.00054*r.uniform(-1.,1.)
            width = w*(.15+.85*sin(t*pi))*(1.+.42*r.uniform(-1.,1.))
            row = b.row([mark(y,z+width*a,h) for a,h in
                         ((-.62,.00366),(-.37,.00369),(.23,.00359),(.56,.00365))])
            if j:
                for k,m in enumerate(('dirt','dural' if j%7 else 'nickel','lace')):
                    b.face((prev[k],row[k],row[k+1],prev[k+1]),m,s*sign,True)
            prev = row
        for j in range(4):
            y = u+sign*length*r.uniform(-.4,1.28)
            start = max(.004,min(.012,v+r.uniform(-.003,.003)))
            q.bead((y,start),(y+sign*r.uniform(.003,.015),start+.0012),
                   r.uniform(.00045,.0013),'dural' if j%3==0 else 'lace',.00381,.00025)


def hinge_retainer(kit,s,name):
    """The exposed fixed lip below the existing flexible hinge seal.

    A folded angle and intermittent clips on the stationary skin. The rear
    return is only 4 mm proud of the fixed wing inside a 20 mm opening.
    """
    b = Part(kit,name+'.Lower seal retainers')
    p = wing(b,s,-1)
    x = HINGE-.010
    for index,(a,c) in enumerate(CONTROLS):
        a = max(1.48,a)
        width = c-a
        for section in range(3):
            left = a+width*section/3+.004
            right = a+width*(section+1)/3-.004
            n = ceil((right-left)/.046)
            trim = 'dural' if index!=1 or section else 'shield'
            for j in range(n+1):
                y = left+(right-left)*j/n
                z = WZ(x,y,False)
                # Turned lip at the aft end of the cover, fine reveal at front.
                section_pts = ((x-.072,WZ(x-.072,y,False)-.0004),
                               (x-.069,WZ(x-.069,y,False)-.0014),
                               (x-.065,WZ(x-.065,y,False)-.0016),
                               (x-.003,z-.0016),(x+.001,z-.0014),(x+.003,z+.0008),
                               (x+.004,z+.0036),(x+.004,z+.009),(x+.001,z+.013),
                               (x+.001,z+.023))
                row = b.row([(u,s*y,v) for u,v in section_pts])
                if j:
                    for k,m in enumerate(('line','splice','ivory',trim,'dural',
                                           'nickel','splice','line','seal')):
                        b.face((prev[k],row[k],row[k+1],prev[k+1]),m,s,
                               k in (3,4,5,6))
                prev = row
            count = ceil((right-left)/.190)
            for j in range(count+1):
                y = left+.046+(right-left-.092)*j/count
                p.screw(x-.036,y,.0069,.00174,'nickel' if j in (0,count) else trim,10)
        for y in PINS[index]:
            # Stops held with two shouldered collars.
            def at(d):
                return x+.001,s*(y+d),WZ(x,y+d,False)+.003
            b.rod(at(-.071),at(.071),.009,'fe')
            for way in (-1,1):
                b.rod(at(way*.037),at(way*.057),.010,'dural')
                p.screw(x-.109,y+way*.051,.009,.0019,'nickel')
            p.bead((x-.162,y-.039),(x-.073,y-.039),.018,'smear',.0018,.025)
    b.mesh()


def upper_wiper(kit,s,name):
    """Three lengths of fixed cover just ahead of each moving surface.

    Keep the metal forward of x44.630. The upper corner of No.3 passes
    within a millimetre of that plane at full command. The last turn rolls
    down against the shadow of the common flexible seal.
    """
    b = Part(kit,name+'.Upper hinge strips')
    travel={}
    p = wing(b,s,1)
    for index,(a,c) in enumerate(CONTROLS):
        a = max(1.39,a)
        for j in range(3):
            left = a+(c-a)*j/3+.005
            right = a+(c-a)*(j+1)/3-.005
            n = ceil((right-left)/.053)
            finish = 'chalk' if (s,index,j)==(-1,1,1) else 'ivory'
            for i in range(n+1):
                y = left+(right-left)*i/n
                section = ((-.142,.0007),(-.132,.0014),(-.122,.0027),
                           (-.073,.0032),(-.044,.0038),(-.030,.0043),
                           (-.020,.0038),(-.011,.00036))
                row = b.row([(HINGE+dx,s*y,WZ(HINGE+dx,y)+h) for dx,h in section])
                lift=.00174*sin(pi*i/n)**2*(.78+.22*cos(7.8*y))
                for k,factor in ((4,.21),(5,.82),(6,1.)):
                    travel[row[k]]=lift*factor
                if i:
                    for k,key in enumerate(('line','dural',finish,finish,'lace','edge','seal')):
                        b.face((prev[k],prev[k+1],row[k+1],row[k]),key,s,k in (2,3,4))
                prev = row
            count = ceil((right-left)/.236)
            for i in range(count+1):
                y = left+.049+(right-left-.098)*i/count
                rivet(p,HINGE-.091,y,.0081,.0034,'dural' if i in (0,count) else finish,'line')
    flex_wipers(b.mesh(),s,travel)


def end_channel(b,s,y0,way,stationary=False):
    """Folded ends of the outer controls and the matching stationary tip.

    Positive way puts the return on the side of increasing absolute span.
    The aft end stops at the rolled trailing edge. The titanium web comes
    into view only when the control lifts off the fixed wingtip.
    """
    x0 = HINGE+.042
    x1 = TE(y0)-.028
    for j in range(END_SECTIONS+1):
        x = x0+(x1-x0)*j/END_SECTIONS
        width = .069-.028*j/END_SECTIONS
        # Make the curled top of the web face the sky briefly when the
        # pilot raises the trailing edge. Taper before the thin aft corner.
        t=taper(j/END_SECTIONS,.127)
        section = ((width,.00048),(width-.009,.00129),(.020,.00206+.0023*t),
                   (.009,.00237+.0029*t),(.0005,.00162),(-.0028,-.0019))
        points = []
        for d in (1,-1):
            for dy,h in section[::d]:
                y = y0+way*dy
                z = WZ(x,y0+way*max(0.,dy),d>0)
                points.append((x,s*y,z+d*h))
        row = b.row(points)
        if j:
            web = 'grip' if stationary else 'shield'
            edge = 'edge' if stationary or j in (1,6,7,21,22) else 'wear'
            keys = ('line','ivory','dural',edge,'dural',web,'nickel','dural','dural','ivory','line')
            for k,key in enumerate(keys):
                b.face((prev[k],row[k],row[k+1],prev[k+1]),key,-way*s,k in (1,2,3,7,8,9))
        else:
            b.face(row,'fe',-s*way)
        prev = row
    b.face(row,'dural',s*way)
    # Fasteners on the web, visible through the opening under the raised blade.
    p = Skin(b,lambda x,z,h:(x,s*(y0-way*h),z),s*way)
    for j in range(9):
        x = x0+.068+(x1-x0-.14)*j/8
        z = (WZ(x,y0,True)+WZ(x,y0,False))*.5
        rivet(p,x,z,.0057,.00298,'fe' if j in (3,8) else 'dural','nickel')


def tip_finish(kit,s,name):
    b = Part(kit,name+'.Fixed tip flange')
    end_channel(b,s,TIP_STATION,1,True)
    # Held back from the tight radius of the short, fixed tip.
    for i in range(21):
        y = TIP_STATION+.71*i/20
        x = TE(y)
        top,bottom = WZ(x,y),WZ(x,y,False)
        row = b.row([(x+dx,s*y,z) for dx,z in ((-.026,top+.0006),(-.004,top+.0017),
            (.002,top),(.003,top-.003),(.003,bottom+.003),(.001,bottom),(-.006,bottom-.0017),
            (-.026,bottom-.0006))])
        if i:
            for k,key in enumerate(('ivory','edge','dural','ivory','nickel','dural','ivory')):
                b.face((prev[k],row[k],row[k+1],prev[k+1]),key,-s,True)
        prev = row
    b.mesh()


def actuating_covers(b,s,index,a,c):
    """An overlapped row by the load fittings, a few pull marks at the catches."""
    if index>2:
        return
    p = wing(b,s,-1)
    for y in PINS[index-1]:
        for sign in (-1,1):
            yp = y+.042*sign
            p.screw(HINGE+.077,yp,.0088,.0053,'nickel')
        p.panel(HINGE+.151,y,.091,.05,.021,[(0,.0055,None),(.004,.0057,'line'),
                   (.007,.0063,'nickel')],'dural')
        p.bead((HINGE+.126,y),(HINGE+.176,y),.007,'dark',.0067)
    # Only on the lower face alongside the duct wall. Most of the painted
    # field has neither a seam nor fasteners on the exposed surface.
    sy = 1 if index==2 else -1
    end = a if index==2 else c
    y = end+.146*sy
    x0,x1 = HINGE+.088,TE(y)-.794
    p.bead((x0,y),(x1,y),.0025,'lace',.0006)
    for j in range(9):
        x = x0+.029+(x1-x0-.072)*j/8
        rivet(p,x,y-.022*sy,.0059,.00079,'ivory','line')


def trailing_edges(kit,s,name):
    for index,(a,c) in enumerate(CONTROLS,1):
        parent = base.jet(name+'.Elevon'+str(index))
        b = Part(kit,name+'.Elevon%d hem'%index,parent,parent.location)
        assign(parent,0,kit.control)
        a = max(a,1.25)
        heat_strap(b,s,index)
        if index==3:
            end_channel(b,s,a,1)
        if index>=2:
            end_channel(b,s,c,-1)
        hem_fasteners(b,s,index,a,c)
        returned_corner(b,s,index,a,c)
        actuating_covers(b,s,index,a,c)
        upper_retainers(b,s,index,a,c)
        for j in range(49):
            y = a+(c-a)*j/48
            x = TE(y)
            t = WZ(x,y,True)
            z = WZ(x,y,False)
            row = b.row([(x+u,s*y,v) for u,v in ((-.022,t+.002),(-.002,t+.0023),
                (.002,t+.001),(.0034,t-.002),(.0034,z+.002),(.002,z-.001),(-.002,z-.0023),(-.022,z-.002))])
            if j:
                for i,key in enumerate(('ivory','edge','edge','ivory','dural','edge','ivory')):
                    b.face((prev[i],row[i],row[i+1],prev[i+1]),key,-s,True)
            if j in (0,48):
                b.face(row,'ivory',s if j else -s)
            prev = row
        for d in (-1,1):
            p = wing(b,s,d)
            for i in range(28):
                u,v = a+(c-a)*i/28,a+(c-a)*(i+1)/28
                p.bead((TE(u)-.024,u),(TE(v)-.024,v),.0025,'line',.0023)
            if (s,index) in POLISH:
                y = a+.005 if index>1 else c-.087
                p.bead((TE(y)-.009,y),(TE(y+.081)-.009,y+.081),.016,'wear',.0029,.005)
        for y in PINS[index-1]:
            for d in (-1,1):
                p = wing(b,s,d)
                p.lid(HINGE+.161,y,.269,.148,.037)
                for j in (-1,1):
                    p.screw(HINGE+.221,y+.042*j,.009,.005)
            z = .5*(WZ(HINGE,y)+WZ(HINGE,y,False))
            # Only the moving cheek of each bearing. Allow for the 8 mm
            # forward excursion when the outboard panel is at full deflection.
            r = .203*(WZ(HINGE,y)-WZ(HINGE,y,False))
            xc = HINGE+r+.003
            b.rod((xc,s*(y-.054),z),(xc,s*(y+.054),z),r,'fe',n=18)
            if (s,y)!=(1,1.92):
                b.rod((xc,s*(y+.042),z),(xc,s*(y+.053),z),r+.0018,'wear',n=18)
        b.mesh()



def cowl_wear():
    """Two scales of drag in the air stream behind the hot access doors.
    Shared projection in aircraft metres for the white cheek and the aft bays."""
    m=Wear(1280,34.85,-2.69,12.35,2.14,SEED+593)
    r=m.rng
    # Staining in the lee of the vent and the quarter-turn releases. Two
    # chipped corners run deeper than the other louvers.
    for i in range(6):
        z=-1.817+.044*i
        m.run(39.181,z,r.uniform(.27,.69),-.042,.024,.14 if i<4 else .071)
    for x,z in ((37.26,-2.071),(38.487,-2.097),(39.224,-2.079)):
        m.run(x,z,r.uniform(.13,.31),-.043,.031,.30)
        m.run(x,z,.02,-.09,.016,.38)
    for x in (37.36,38.41,39.33,39.47,*COWL_STATIONS):
        m.run(x,-1.107,.012,-1.219,.056,.32)
        m.run(x,-2.08,.0,.61,.035,.33)
        for i in range(r.randint(2,6)):
            m.run(x+r.uniform(-.01,.057),-2.042+r.uniform(-.091,.04),
                  r.uniform(.18,.58),-.036,r.uniform(.004,.026),r.uniform(.10,.31))
    # Twelve distinct paths. The high ones run nearly flat with the flow.
    # Two that start low leave a darker droplet residue below the catches.
    for j,x in enumerate(ACCESS):
        for k,z in enumerate((-1.48,-1.722,-1.793,-2.003)):
            u=x+(.247 if k!=3 else .13)
            w=r.uniform(.018,.068)
            d=r.uniform(.42,1.44)
            density=((.28,.12,.52,.13),(.17,.39,.11,.27),(.26,.14,.37,.29))[j][k]
            m.run(u,z,d,(-.012,-.043,-.077,-.112)[k],w,density)
            m.run(u,z+.002,d*.76,-.029,w*.25,density*.63)
        m.run(x-.243,-1.79,.56,-.018,.054,.27)
        m.run(x-.241,-1.44,.012,-.46,.036,.32)
    for x in (39.994,42.284,44.979):
        m.run(x,-1.946,.023,-.21,.037,.52)
        m.run(x,-1.946,.91,-.025,.069,.38)
    # Grey-brown wash behind the two top and two lower cascade apertures.
    for z in (-2.175,-.882):
        for u in (45.32,46.21):
            m.run(u,z,1.41,.01,.149,.61)
            for j in range(7):
                m.run(u,z+r.uniform(-.12,.12),1.08,r.uniform(-.057,.059),
                      r.uniform(.014,.059),r.uniform(.13,.49))
    # Rubber seal seat and faint scuffs from opening the lower cowls.
    for x,X in zip(COWL_STATIONS,COWL_STATIONS[1:]):
        m.stroke(x,-2.007,X-x,0,.021,.51)
        m.stroke(X,-2.007,x-X,0,.025,.50)
        for i in range(3):
            m.stroke(x+.071,-2.031-.039*i,X-x-.055,-.008,.03,.38,1)
    return m,m.store('Olympus access and drains')


def inlet_finish(kit):
    m=shared.finish('white','DELTA_Diverter',lit=False)
    f=Finish(m)
    n=f.noise((2.73,11.,8.),2.5)
    cold=f.paint(f.remap(n,.25,.73,.07,.82),shared.ENAMEL,'#D7D6CC')
    lip=f.remap(f.ax[2],-1.79,-2.27,.0,.22)
    f.paint(lip,cold,'#827463')
    f.link(f.remap(n,.23,.73,.233,.361),f.p.inputs['Roughness'])
    f.link(f.remap(n,.21,.76,.064,.126),f.p.inputs['Coat Roughness'])
    t,img=kit.cowl
    t.bind(f,img,f.ax[0],f.ax[2],deposit='#594C42')
    return m


def cheek_finish(kit,me,keys,s):
    """The inlet doors, inlet fence and titanium inspection lids of the
    shared pair have separate finishes. Pick faces only on the outside."""
    start=len(me.materials)
    me.materials.append(kit.inlet)
    me.materials.append(kit.hot)
    me.materials.append(kit.cool)
    me.materials.append(kit.mat('fe'))
    me.materials.append(kit.mat('edge'))
    for q in me.polygons:
        x,y,z=q.center
        side=s*y
        if x>45.19 or (4.2<=side<6.99):
            continue
        k=keys[q.material_index]
        if side<4.2:
            if not 39.67<x<44.49:
                continue
            # The three recessed panels on the inside cheek are separate
            # from the rectangular to round transition in the common loft.
            if k=='scorch' and side<4.196:
                j=min(range(3),key=lambda i:abs(x-ACCESS[i]))
                q.material_index=start+(1,2,2)[j]
            if k=='steel' and side<4.19:
                q.material_index=start+(3 if z<-1.62 else 4)
            continue
        if k=='white' and x<39.57:
            q.material_index=start
        if k=='scorch' and s*y>7.004:
            idx=min(range(3),key=lambda i:abs(x-ACCESS[i]))
            q.material_index=start+(2,1,2)[idx]
        if k=='steel' and s*y>7.01:
            q.material_index=start+(3 if z<-1.62 else 4)



def inner_doors(kit,s,name):
    """The inside of the opposite pair appears under the tail in S2.
    Recess each return against the original panel. Stop ahead of x45.19."""
    b=Part(kit,name+'.Inboard cowl catches')
    p=Skin(b,lambda x,z,h:(x,s*(4.191-h),z),s)
    q=Skin(b,lambda x,z,h:(x,s*(4.201-h),z),s)
    for i,x in enumerate(ACCESS):
        p.panel(x,-1.62,.473,.331,.015,[(0,-.004,None),
                (.004,.002,'fe'),(.013,.003,'nickel'),(.015,.001,'grip')],n=3)
        p.panel(x,-1.628,.128,.051,.021,[(0,.001,None),(.005,.003,'seal'),
                (.009,.004,'retainer')],'grip',3)
        b.rod(p.at(x-.042,-1.625,.004),p.at(x+.042,-1.625,.004),.009,'dural',n=10)
        for d in (-1,1):
            u=x+d*.151
            b.rod(p.at(u-.034,-1.444,-.003),p.at(u+.034,-1.444,-.003),
                  .013,'grip' if i==1 else 'retainer',n=10)
    for i,(x,X) in enumerate(zip(COWL_STATIONS,COWL_STATIONS[1:])):
        q.bead((x,-2.008),(X,-2.008),.013,'seal',.002)
        q.bead((x,-2.037),(X,-2.037),.024,'grip' if i%2 else 'fe',.0022)
        if i in (0,2,4):
            xx=min(x+.344,X-.168)
            q.panel(xx,-1.917,.179,.068,.018,[(0,.001,None),(.006,.003,'fe'),
                    (.011,.004,'retainer')],'dark',3)
            q.bead((xx-.061,-1.916),(xx+.061,-1.916),.013,'nickel',.006)
    b.mesh()


def door_jambs(b,s):
    """Subtle folds on the six doors. The dark rectangles in the BASE mesh
    are inspection lids, separate from the grille ahead on the white fence."""
    p=Skin(b,lambda x,z,h:(x,s*(7.009+h),z),-s)
    for j,x in enumerate(ACCESS):
        p.panel(x,-1.62,.471,.328,.017,[(0,-.003,None),(.004,.002,'fe'),
                (.013,.003,'retainer' if j!=1 else 'grip'),(.016,.001,'dural')],n=3)
        # Heat witness off the bottom of the return. Leave the lower third
        # of the centre door dirty and give the aft door one new pin.
        p.bead((x-.196,-1.761),(x+.189,-1.758),.019,'grip' if j!=1 else 'fe',.002,.008)
        for d in (-1,1):
            u=x+d*.143
            for k in (-1,1):
                b.rod((u+.011*k,s*7.017,-1.444),(u+.046*k,s*7.017,-1.444),
                      .016,'dural' if (j,d,k)==(2,-1,-1) else 'retainer',n=10)
        p.bead((x-.068,-1.641),(x+.068,-1.641),.012,'nickel',.0057,.008)
    q=Skin(b,lambda x,z,h:(x,s*(6.999+h),z),-s)
    for j,(x,X) in enumerate(zip(COWL_STATIONS,COWL_STATIONS[1:])):
        # Long return on the access ledge, interrupted at each latch line.
        for i in range(14):
            u=x+.029+(X-x-.055)*i/13
            row=b.row([(u,s*(6.999+h),-2.003+dz) for dz,h in
                [(-.057,.001),(-.047,.004),(-.02,.005),(-.011,.003),(.001,.001)]])
            if i:
                for k,key in enumerate(('fe','grip' if j!=1 else 'nickel','retainer','seal')):
                    b.face((prev[k],row[k],row[k+1],prev[k+1]),key,-s,k==2)
            prev=row
        for z in (-1.136,-1.876):
            q.bead((x+.015,z),(x+.131,z-.003),.013,'grip',.0017,.004)
    # Quarter-turn bolts and half-round corner extrusions on the intake vent.
    p=Skin(b,lambda x,z,h:(x,s*(7.+h),z),-s)
    for d in (-1,1):
        for v in (-1,1):
            p.screw(38.918+d*.247,-1.709+.151*v,.010,.005,'dural',8)
    for x in (37.398,38.367,39.362):
        for j in range(8):
            z=-1.235-.122*j
            rivet(p,x,z,.0093,.0015,'nickel' if j in (0,6) else 'dural','line')
    # Lower hinge: visible beyond the edge of the delta during the pan.
    b.rod((36.657,s*6.99,-2.228),(37.208,s*6.99,-2.273),.016,'dural',.014,12)
    for x in (36.695,36.87,37.149):
        z=-2.228-.082*(x-36.657)
        b.rod((x-.037,s*6.997,z+.003),(x+.037,s*6.997,z-.003),.017,'fe',n=12)


def titanium(code, fresh, kit):
    """A cooler removable door beside darker fixed skin. Scale along the flow."""
    m = shared.finish('steel','DELTA_'+code,lit=False)
    f = Finish(m)
    p = f.p
    oxide = f.noise((1.73,7.2,7.2),3.8)
    fibre = f.noise((5.,74.,74.),2.3)
    p.inputs['Metallic'].default_value = .65 if fresh else .57
    p.inputs['Coat Weight'].default_value = .11
    p.inputs['Coat Roughness'].default_value = .24
    c1,c2 = ('#978871','#AEAFBA') if fresh else ('#6F6660','#8992A5')
    base_metal = f.paint(f.remap(oxide,.25,.73,0.,1.),c1,c2)
    aft = f.remap(f.ax[0],40.,47.1,.035,.48)
    rub = f.op('MULTIPLY',aft,f.remap(fibre,.28,.72,.74,1.26))
    f.paint(rub,base_metal,'#383130')
    f.link(f.remap(oxide,.23,.71,.274,.535),p.inputs['Roughness'])
    f.link(f.remap(fibre,.24,.71,.141,.298),p.inputs['Coat Roughness'])
    t,img=kit.cowl
    t.bind(f,img,f.ax[0],f.ax[2],deposit='#261E21')
    f.bump(fibre,.00019)
    return m



def pipe_finishes(kit, me, keys):
    """Dress the existing two sets of twenty port leaves. Keep their exact
    cutouts, knuckles, screw centres and both live reheat sheets."""
    # Face values keep the two halves of a bent leaf the same colour.
    leaf = Finish(shared.finish('steel','DELTA_Tempered leaves',lit=False))
    f = leaf
    p = f.p
    a = f.node('Attribute',-5)
    a.attribute_name = 'DELTA_Alloy'
    age = a.outputs['Fac']
    anneal = f.noise((6.,10.,10.),3.)
    drag = f.noise((3.7,92.,92.),2.)
    centre = f.op('ADD',f.ax[0],f.remap(anneal,.18,.82,-.10,.10),col=-3)
    steel = f.paint(f.remap(centre,46.85,47.39,0.,1.),'#AA9276','#5E6387')
    blued = f.paint(f.remap(centre,47.25,47.595,0.,1.),steel,'#785747')
    smoke = f.op('ADD',f.remap(age,.10,.92,.60,-.11),f.remap(drag,.2,.79,0.,.26))
    f.paint(smoke,blued,'#322C30')
    p.inputs['Metallic'].default_value=.63
    f.link(f.op('ADD',f.remap(age,0.,1.,.43,.26),f.remap(anneal,.2,.8,-.092,.132)),
           p.inputs['Roughness'])
    f.bump(drag,.00027)

    # The sightline from the apron skims the liner. Partly polished steel
    # picks up the running reheat behind it. No light or new flame surface.
    liner = Finish(shared.finish('steel','DELTA_Cooled liner',lit=False))
    f = liner
    swarf = f.noise((3.2,56.,56.),2.5)
    clock = f.node('Value',-6)
    clock.label = 'Port liner reflection'
    for frame in (-2,283):
        clock.outputs[0].default_value=.104*frame
        clock.outputs[0].keyframe_insert('default_value',frame=frame)
    f.nt.animation_data.action.name = 'DELTA_Gas reflection'
    base.master(f.nt,linear=True)
    current = f.node('TexNoise',-4,f.co)
    current.noise_dimensions='4D'
    f.link(clock.outputs[0],current.inputs['W'])
    current.inputs['Scale'].default_value=4.6
    current.inputs['Detail'].default_value=2.7
    sector=f.node('Attribute',-5)
    sector.attribute_name='DELTA_Alloy'
    ash=sector.outputs['Fac']
    fleck=f.remap(current.outputs[0],.29,.705,.14,1.)
    gleam=f.op('MULTIPLY',fleck,f.remap(ash,.04,.88,1.,.48))
    hot=f.op('MULTIPLY',gleam,f.remap(f.ax[0],46.84,47.61,.98,.09))
    oxide=f.paint(f.remap(swarf,.22,.78,0.,1.),'#54505A','#ADA29C')
    marked=f.paint(f.op('MULTIPLY',ash,.79),oxide,'#483838')
    f.paint(hot,marked,'#F79E66')
    gloss=f.op('ADD',f.remap(swarf,.24,.75,.157,.39),f.op('MULTIPLY',hot,-.091))
    f.link(f.op('ADD',gloss,f.op('MULTIPLY',ash,.143)),f.p.inputs['Roughness'])
    f.p.inputs['Metallic'].default_value=.76
    f.bump(swarf,.00019)
    kit.mats['liner']=liner.m

    lip = Finish(shared.finish('alloy','DELTA_Burnished lips',lit=False))
    f = lip
    nitride=f.noise((19.,28.,28.),2.8)
    f.paint(f.remap(nitride,.23,.74,.05,1.),'#594B47','#ACA8A5')
    f.link(f.remap(nitride,.23,.69,.395,.206),f.p.inputs['Roughness'])
    kit.mats['rolled']=lip.m
    idx=len(me.materials)
    for m in (leaf.m,liner.m,lip.m):
        me.materials.append(m)
    alloy=me.attributes.new('DELTA_Alloy','FLOAT','FACE')
    rng=random.Random(SEED+702)
    patina = [rng.uniform(.17,.82) for j in range(2*base.PETALS)]
    patina[1]=.98
    patina[18]=.15
    deposits=[rng.uniform(.03,.37) for _ in patina]
    for k in (1,4,7,9,12,16,19,23,28,29,33,39):
        deposits[k]=rng.uniform(.48,.94)
    for q in me.polygons:
        # Original liner and edges only. Leave all external mechanisms alone.
        xx=[me.vertices[i].co.x for i in q.vertices]
        x0,x1=min(xx),max(xx)
        if x1<46.87:
            continue
        cy=q.center.y
        j=int(cy>-5.6)
        _,y,z=base.PIPES[j]
        u,v=cy-y,q.center.z-z
        r=hypot(u,v)
        k=keys[q.material_index]
        if 46.869<x0<46.881 and 47.508<x1<47.512 and k=='scorch':
            n=round(atan2(v,-u)*base.PETALS/tau)%base.PETALS
            alloy.data[q.index].value=patina[j*base.PETALS+n]
            q.material_index=idx
        elif x0>47.504 and k in ('steel','alloy') and x1>47.62:
            q.material_index=idx+2
        elif r<.603 and x0>46.2 and x1<47.612 and k in ('scorch','steel'):
            n=round(atan2(v,-u)*base.PETALS/tau)%base.PETALS
            alloy.data[q.index].value=deposits[j*base.PETALS+n]*(.6 if x0>47.4 else 1.)
            q.material_index=idx+1


def port_returns(kit):
    """Form the inside turn behind each BASE lip, in deep shade. The fingers
    are discontinuous, with a small reveal between adjacent leaves."""
    b=Part(kit,'Port.Inner nozzle rolls')
    rng=random.Random(SEED+91)
    for j,(_,y,z) in enumerate(base.PIPES[:2]):
        for k in range(base.PETALS):
            def at(x,r,v):
                theta=tau*(k+.5*v)/base.PETALS
                return (x,y-r*cos(theta),z+r*sin(theta))
            # 21 mm outer lip plus the 19 mm liner seat immediately behind.
            # Return the heat shield into the bore in three shallow steps.
            roll = rng.uniform(-.0004,.0004)
            section=((47.621,.6148,None),(47.617,.611,'rolled'),(47.614,.606,'grip'),
                     (47.613,.597,'temper'),(47.611,.593,'rolled'),
                     (47.601,.591,'liner'),(47.568,.590,'liner'),
                     (47.56,.591,'fe'),(47.55,.594,'grip'))
            for i,(x,r,key) in enumerate(section):
                row=b.row([at(x+roll-.002*abs(v)**8,r,v) for v in (-.946,-.84,-.44,0,.44,.84,.946)])
                if i:
                    b.bridge(prev,row,key,-1,False,i not in (3,7))
                prev=row
            # The lap on the common inner leaf continues into the rear
            # cooling groove. An exposed edge catches the reflection.
            for i,(x,r,key) in enumerate(((46.988,.5852,None),(46.967,.583,'liner'),
                   (46.94,.572,'grip'),(46.89,.572,'fe'),(46.855,.584,'liner'),
                   (46.82,.584,'liner'),(46.732,.583,'fe'))):
                row=b.row([at(x,r+h,v) for v,h in
                           ((-.96,.002),(-.931,-.001),(-.891,-.0015),(-.87,.001))])
                if i:
                    b.bridge(prev,row,key,-1,False,True)
                prev=row
            # Interrupted split collar at the translating end of the linkage.
            a = rng.uniform(.0018,.0037)
            for i,(x,r,key) in enumerate(((46.817,.694,None),(46.822,.701,'fe'),
                      (46.848,.702+a,'grip' if k%3 else 'temper'),
                      (46.853,.702+a,'rolled'),(46.865,.693,'nickel'))):
                row=b.row([at(x,r,v) for v in (-.955,-.64,-.33,0,.33,.64,.955)])
                if i:
                    b.bridge(prev,row,key,1,False,True)
                prev=row
            # A rounded contact at the end of the working rod and lock washer.
            for x,r in ((47.033,.718),(47.382,.687)):
                b.rod(at(x,r-.008,0),at(x,r+.005,0),.021,'grip',.018,n=10)
                b.rod(at(x,r+.005,0),at(x,r+.009,0),.012,
                      'nickel' if (k+3*j)%6 else 'rolled',.010,n=6)
    b.mesh()


def nacelle_metal(kit,s,name):
    """Reassign only outside sheet metal on this side of the RIM boundary."""
    pod = base.jet(name+'.OlympusPair')
    me = pod.data
    idx = len(me.materials)
    me.materials.append(kit.hot)
    me.materials.append(kit.cool)
    x = [v.co.x for v in me.vertices]
    keys = [slot.material.name.split('.')[-1] if slot.material else '' for slot in pod.material_slots]
    for q in me.polygons:
        k = keys[q.material_index]
        # Smooth bands are the loft from rectangular ducts to round pipes.
        if not q.use_smooth or k not in ('scorch','steel'):
            continue
        xx = [x[i] for i in q.vertices]
        if min(xx)<39.45 or max(xx)>(46.859 if s<0 else 45.19):
            continue
        q.material_index = idx+int(k=='steel')
    cheek_finish(kit,me,keys,s)
    if s<0:
        pipe_finishes(kit,me,keys)
        port_returns(kit)
        # The port cascade flashes between the two elevons. Carbon darkens
        # alternate beds of blades most strongly beside the outer cheeks.
        n=len(me.materials)
        for key in ('vane','blued','fe'):
            me.materials.append(kit.mat(key))
        for q in me.polygons:
            if q.use_smooth or q.material_index>=idx or keys[q.material_index]!='steel':
                continue
            x,y,z=q.center
            if not 45.38<x<46.267:
                continue
            side=int(y>-5.6)
            h=abs(z-base.PIPES[side][2])-.739
            if not .065<h<.126:
                continue
            blade=round((x-45.822)*10)
            patina=((1,0,0,1,2,0,0,1,1),(0,1,1,0,0,1,0,2,0))
            q.material_index=n+patina[side][blade+4]


def intake_cheek(kit,s,name):
    """Divider above the aluminium intake, vent, hinges and flush catches."""
    b = Part(kit,name+'.Intake vent and door latches')
    p = Skin(b,lambda x,z,h:(x,s*(7+h),z),-s)
    p.bead((35.22,-1.133),(39.447,-1.133),.012,'line')
    p.bead((36.62,-2.125),(39.45,-2.152),.008,'line')
    p.bead((37.36,-1.14),(37.36,-2.288),.007,'lace')
    p.bead((38.419,-1.139),(38.397,-2.28),.010,'lace')
    p.bead((39.33,-1.082),(39.33,-2.22),.017,'dural')
    # Low rectangle in facts_mains_inlets, cut into the side skin.
    x,z = 38.918,-1.709
    p.panel(x,z,.531,.330,.027,[(0,.00019,None),(.005,.004,'nickel'),
            (.022,.004,'grip'),(.027,.002,'dark')],'dark')
    # Six blades bend outward at the trailing fold. Reflect the sky as
    # individual slivers even in the shade of the leading edge.
    for i in range(6):
        v=z-.111+.044*i
        for j,xx in enumerate((x-.234,x+.234)):
            row=b.row([(xx,s*(7.+h),v+dz) for h,dz in
                    ((.004,.016),(.014,.007),(.016,-.001),(.011,-.008),(.004,-.008))])
            if j:
                for k,key in enumerate(('retainer','nickel','fe','dark')):
                    b.face((prev[k],row[k],row[k+1],prev[k+1]),key,s,False)
            prev=row
    for i in (-1,0,1):
        p.bead((x+.16*i,z-.135),(x+.16*i,z+.135),.014,'dural',.0165)
    for x,z in ((37.26,-2.071),(38.487,-2.097),(39.224,-2.079)):
        p.screw(x,z,.016,.001,'nickel')
    p.panel(37.815,-1.881,.522,.256,.052,[(0,.001,None),(.008,.001,'line')])
    for i in (-1,1):
        p.screw(37.815+i*.205,-1.881,.014,.001,'dural')
    # The bare titanium skins sit a millimetre inboard of the intake.
    q = Skin(b,lambda x,z,h:(x,s*(6.999+h),z),-s)
    access = Skin(b,lambda x,z,h:(x,s*(7.009+h),z),-s)
    for j,x in enumerate(ACCESS):
        # Use the existing recessed rectangles. Quarter-turn latch on the door.
        access.panel(x,-1.628,.149,.058,.024,[(0,.001,None),(.007,.002,'dark'),
                   (.011,.004,'fe')],'grip')
        access.bead((x-.048,-1.626),(x+.048,-1.626),.014,'dural',.006)
        for a in (-1,1):
            for d in (-1,1):
                access.screw(x+a*.195,-1.62+d*.121,.009,.008,'nickel',8)
        q.bead((x-.159,-1.421),(x+.154,-1.421),.012,'fe')
        for a in (-1,1):
            xx = x+a*.142
            b.rod((xx-.036,s*7.006,-1.444),(xx+.036,s*7.006,-1.444),
                  .013,'nickel',n=10)
    for j,(x,X) in enumerate(zip(COWL_STATIONS,COWL_STATIONS[1:])):
        q.bead((x,-2.003),(X,-2.003),.012,'dark',.0022)
        q.bead((x,-1.112),(X,-1.112),.009,'fe',.0021)
        for i in range(max(2,round((X-x)/.462))):
            xx = x+.134+i*.462
            if xx>X-.08:
                break
            q.screw(xx,-2.045,.012,.001,'dural' if i==0 else 'nickel',8)
        for z in (-1.063,-1.299,-1.832,-2.098):
            q.screw(x+.047,z,.011,.001,'nickel',8)
        q.bead((x+.008,-1.08),(x+.008,-2.078),.011,'fe')
        if j in (0,2,4):
            xx = min(x+.34,X-.19)
            q.panel(xx,-1.919,.207,.075,.020,[(0,.001,None),(.006,.003,'fe'),
                       (.010,.005,'nickel')],'dark',3)
            q.bead((xx-.064,-1.913),(xx+.066,-1.913),.016,'nickel',.007)
    door_jambs(b,s)
    # Flushed hinge knuckles in the recessed auxiliary air scoop.
    for _,ys,z in base.PIPES:
        if ys*s<0:
            continue
        for side in (-1,1):
            y = ys+side*.418
            b.rod((39.409,y-.069,-2.345),(39.409,y+.069,-2.345),.023,'fe')
            b.rod((39.409,y-.039,-2.345),(39.409,y+.039,-2.345),.026,'dural')
    b.mesh()


def port_linkage(kit):
    """Small pivot fittings at both ends of the existing nozzle operating links."""
    b = Part(kit,'Port.Nozzle bellcranks')
    for _,y,z in base.PIPES[:2]:
        for j in range(base.PETALS):
            a = tau*j/base.PETALS
            def lug(x,r,w):
                return (x,y-r*cos(a)+w*sin(a),z+r*sin(a)+w*cos(a))
            for x,r,half,rad in ((47.029,.713,.038,.017),(47.383,.682,.024,.012)):
                b.rod(lug(x,r,-half),lug(x,r,half),rad,'fe',n=10)
                b.rod(lug(x,r,-half*.6),lug(x,r,half*.6),rad+.002,
                      'temper' if j%4==0 else 'grip',n=10)
            # A shallow strap links each bellcrank to its neighbouring petal.
            b.rod(lug(46.935,.703,.017),lug(46.942,.696,.084),.007,'grip',n=8)
            b.rod(lug(46.935,.703,-.017),lug(46.942,.696,-.084),.007,'fe',n=8)
    b.mesh()


def engine_detail(kit,s,name):
    b = Part(kit,name+'.Auxiliary air doors')
    for _,ys,z in base.PIPES:
        if ys*s<0:
            continue
        y = abs(ys)
        p = Skin(b,lambda x,v,h:(x,s*v,-2.536+.203*(x-38.399)/1.077-h),-s)
        p.lid(39.086,y+.38,.222,.145,.031,'ivory')
        for k in (-1,1):
            p.screw(39.086+.072*k,y+.38,.010,.0055,'nickel')
        if s>0:
            continue  # RIM owns the other pair aft of station 45.19
        for d in (-1,1):
            p = Skin(b,lambda x,v,h:(x,s*v,z+d*(.739+.0335+h)),s*d)
            p.panel(45.823,y,1.078,1.237,.057,[(0,.001,None),(.009,.004,'fe'),
                  (.044,.004,'hotrim'),(.048,.007,'temper'),(.055,.015,'fe')])
            p.bead((45.337,y+.578),(46.318,y+.589),.041,'temper',.005,.005)
        # A rolled rail hides the square ends of the upper vanes. Two
        # staggered runs of pin heads sit just below the lip of each one.
        for side in (-1,1):
            v=ys+side*.551
            for a,c in ((45.361,45.776),(45.782,46.287)):
                b.rod((a,v,z+.821),(c,v,z+.821),.021,'vane',n=10)
                b.rod((a,v,z+.839),(c,v,z+.839),.012,'grip',n=8)
            for i in range(-4,5):
                u=45.821+.1*i
                key='nickel' if i in (-4,-1,3) else 'blued'
                b.rod((u,v,z+.835),(u,v,z+.856),.012,key,.010,n=8)
    b.mesh()


def leading_edges(kit,s,name):
    b = Part(kit,name+'.Ogive repairs')
    for side,y in JOINS:
        if s!=side:
            continue
        for d in (-1,1):
            p = wing(b,s,d)
            x = LE(y)
            p.bead((x+.088,y),(x+.564,y),.022,'dural',.0027,.012,.02)
            for k in range(5):
                p.screw(x+.158+k*.087,y+.025,.008,.002)
    b.mesh()


# ---- Forward hull, aerials and ogive ----

def glazing_beads(kit,s,name):
    """Small turned edge over the outer part of the existing rubber surround.
    Blanked windows keep their flush red plugs, with no added bead.
    """
    b = Part(kit,name+'.Window retaining beads')
    p = Skin(b,lambda x,z,h:hull(x,z,s,h),-s)
    for i,x in enumerate(shared.WINDOW_X):
        if i in shared.PLUGS:
            continue
        outer = PANE_BEAD[0][0]
        metal = 'shield' if i in (3,14,28,38) else 'retainer'
        layers = [(outer-width,h,key) for (width,h),key in
                  zip(PANE_BEAD,(None,'fe',metal,'nickel'))]
        p.panel(x,shared.WINDOW_Z,shared.WINDOW_W+2*outer,shared.WINDOW_H+2*outer,
                shared.WINDOW_R+outer,layers,n=5)
    b.mesh()


def sightline(f):
    """A unit vector from the glass to the observer in airframe axes."""
    eye = f.node('NewGeometry',-7).outputs['Incoming']
    view = f.node('VectorTransform',-6,eye)
    view.vector_type = 'VECTOR'
    view.convert_from = 'WORLD'
    view.convert_to = 'OBJECT'
    return f.node('SeparateXYZ',-5,view.outputs[0]).outputs


def side_glass():
    """An opaque optical approximation. Inside the laminated pane the seal sits
    a little further back. Its apparent width changes with the line of sight.
    """
    f = Finish(shared.finish('glass','DELTA_Cabin',lit=False))
    island = f.node('NewGeometry',-4).outputs['Random Per Island']
    x = f.op('SUBTRACT',f.ax[0],shared.WINDOW_X[0]-PANE_STEP*.5,col=-4)
    dx = f.op('SUBTRACT',f.op('FLOORED_MODULO',x,PANE_STEP),PANE_STEP*.5)
    dz = f.op('SUBTRACT',f.ax[2],shared.WINDOW_Z)
    vx,_,vz = sightline(f)
    def inset(a,b,r):
        u = f.op('ABSOLUTE',f.op('SUBTRACT',a,f.op('MULTIPLY',b,.036)))
        return f.op('MAXIMUM',0.,f.op('SUBTRACT',u,r-shared.WINDOW_R))
    a,c = inset(dx,vx,shared.WINDOW_W*.5),inset(dz,vz,shared.WINDOW_H*.5)
    corner = f.op('ADD',f.op('MULTIPLY',a,a),f.op('MULTIPLY',c,c))
    reveal = f.remap(corner,.052**2,.068**2,0.,1.)
    z = f.remap(dz,-.111,.083,.01,.63)
    mix = f.op('ADD',z,f.op('MULTIPLY',island,.49))
    tint = f.paint(mix,'#101823','#4D5D63')
    # A few blinds sit part way down, with their bottom edges at different levels.
    lowered = f.op('ADD',dz,f.remap(island,.865,1.,-.025,.072))
    blind = f.op('MULTIPLY',f.remap(island,.865,.938,0.,1.),f.remap(lowered,-.014,.013,0.,.44))
    depth = f.paint(blind,tint,'#8B8980')
    f.paint(reveal,depth,'#171616')
    f.link(f.remap(island,.08,.91,.085,.213),f.p.inputs['Roughness'])
    f.link(f.remap(island,0.,1.,.35,.08),f.p.inputs['Metallic'])
    f.p.inputs['Coat Weight'].default_value = .94
    f.link(f.remap(island,.03,.72,.05,.119),f.p.inputs['Coat Roughness'])
    # The pressure pane bows very slightly inside its frame.
    r2 = f.op('ADD',f.op('MULTIPLY',dx,dx),f.op('MULTIPLY',dz,dz))
    f.bump(f.op('SUBTRACT',.031,r2),.34)
    return f.m


def glass_coordinates(ob):
    """Use the common 18 by 24 flight-deck patch. No change to its normals."""
    me = ob.data
    if len(me.vertices)!=19*25:
        return
    uv = me.attributes.new('DELTA_Pane','FLOAT_VECTOR','POINT')
    uv.data.foreach_set('vector',[v for j in range(25) for i in range(19)
                                  for v in (i/18,j/24,0.)])


def triplex():
    """Slightly warmer cast in the sliding pane. The dark reveal is inside
    the glass, with a small return of light from the lower metal channel.
    """
    glass = side_glass()
    for serial,kind in enumerate(('Windscreen','SlidingLight','AftLight')):
        m = shared.finish('glass','DELTA_'+kind,lit=False)
        g = Finish(m)
        p = g.p
        attr = g.node('Attribute',-7)
        attr.attribute_name = 'DELTA_Pane'
        u,v,_ = g.node('SeparateXYZ',-6,attr.outputs['Vector']).outputs
        vx,_,vz = sightline(g)
        x = g.op('SUBTRACT',u,g.op('MULTIPLY',vx,.149))
        z = g.op('ADD',v,g.op('MULTIPLY',vz,.129))
        side = g.op('ABSOLUTE',g.op('SUBTRACT',x,.5))
        width = g.op('MAXIMUM',side,g.op('ABSOLUTE',g.op('SUBTRACT',z,.5)))
        gasket = g.remap(width,.405,.456,0.,1.)
        depth = g.remap(g.op('ADD',v,g.op('MULTIPLY',x,.34)),.29,.976,.95,.03)
        col = g.paint(depth,'#11131A',('#486474','#626568','#323D48')[serial])
        if serial==1:
            # A glimpse of the inside jamb and lower rail in the sliding light.
            # They sit behind the glazing. Mask both with the near rubber seal.
            along = g.op('ADD',x,g.op('MULTIPLY',z,.167))
            jamb = g.op('MULTIPLY',g.remap(along,.763,.880,0.,.405),
                        g.remap(along,.909,.945,1.,0.))
            rail = g.op('MULTIPLY',g.remap(z,.701,.86,0.,.265),g.remap(x,.41,.21,0.,1.))
            col = g.paint(g.op('MAXIMUM',jamb,rail),col,'#898782')
        g.paint(gasket,col,'#16151B')
        p.inputs['Metallic'].default_value = (.30,.20,.33)[serial]
        p.inputs['Roughness'].default_value = (.099,.139,.092)[serial]
        p.inputs['Coat Weight'].default_value = .97
        p.inputs['Coat Roughness'].default_value = .048
        # A narrow roll into the outer seal bends the specular reflection.
        plain = g.op('MAXIMUM',g.op('ABSOLUTE',g.op('SUBTRACT',u,.5)),
                      g.op('ABSOLUTE',g.op('SUBTRACT',v,.5)))
        g.bump(g.remap(plain,.371,.495,1.,0.),.0024)
        for suffix in ('','.001'):
            pane = base.jet(kind+suffix)
            glass_coordinates(pane)
            assign(pane,0,m)
    for suffix in ('','.001'):
        assign(base.jet('Windows'+suffix),0,glass)


def screen_sill(b,s):
    """Curved clamping strip between the exposed windscreen and stowed visor."""
    def fixed(x,t,h):
        w,k,hi = shared._hermite(shared._LOW,x)
        return (x,s*(w+h)*sin(t),(k+hi)/2+((hi-k)/2+h)*cos(t))
    # The windscreen and its existing rounded gasket are on the stationary
    # cheek. Match the front of the common glass patch, away from its corners.
    n = 42
    for j in range(n+1):
        a = .031+.921*j/n
        u = 5.63+.1*a
        theta = .040+.994*a
        h = taper(j/n,.077)
        row = b.row([fixed(u-d,theta,.001+v*h) for d,v in
                     ((.021,.001),(.029,.007),(.041,.009),(.068,.005),(.074,0))])
        if j:
            for k,key in enumerate(('nickel','dural','ivory','line')):
                b.face((prev[k],prev[k+1],row[k+1],row[k]),key,-s,k==2)
        prev = row
    p = Skin(b,fixed,s)
    for i in range(6):
        a = .16+.134*i
        rivet(p,5.63+.1*a-.052,.040+.994*a,.008,.009,'dural','line')


def deck(kit,s,name):
    """Metal at the sill, the two pressure taps and the frame ahead of the door."""
    b = Part(kit,name+'.Flight deck')
    screen_sill(b,s)
    p = Skin(b,lambda x,z,h:hull(x,z,s,h),-s)
    # Two narrow ledges beneath the cockpit side panes. The seals and corner
    # fasteners already exist on 001, as do the long visor tracks.
    for x0,x1 in ((6.326,7.031),(7.213,7.888)):
        z = .196+.02*(x0-6.294)
        a = (x0,z-.027)
        c = (x1,z+.02*(x1-x0)-.027)
        p.bead(a,c,.016,'nickel',.006)
        p.bead((x0,a[1]-.008),(x1,c[1]-.008),.006,'edge',.0082)
    p.bead((7.926,.342),(10.936,.342),.0048,'lace',.0008)
    p.bead((6.04,-.259),(7.934,-.23),.009,'lace',.0018)
    for x in (6.193,6.38,7.102,7.278,7.706,7.838):
        rivet(p,x,-.206,.0102,.002,'dural')
    # Small service catches in the blank below the windows.
    for x,z in ((7.63,-.82),(9.57,-.94),(10.70,-.863)):
        for u in (-.185,.185):
            p.screw(x+u,z,.011,.002,'nickel')
    # Access lever on the quieter side. Port door already carries its handle.
    if s>0:
        p.panel(11.32,.231,.242,.088,.038,[(0,.001,None),
                (.009,.002,'line'),(.013,.004,'ivory')],'lace')
        p.bead((11.237,.230),(11.398,.23),.026,'dural',.005)
        p.screw(11.38,.23,.012,.0057,'fe')
    for z in (-.356,.728):
        p.panel(11.956,z,.081,.141,.024,[(0,.002,None),(.009,.004,'lace')],'ivory')
        p.screw(11.949,z,.009,.005)
    # Static taps remain aligned with the five degree dropped nose.
    from mathutils import Matrix
    pivot = Vector((shared.NOSE_JOINT,0,-1.30))
    drop = Matrix.Rotation(-nose_droop(),3,'Y')
    def nose(x,t,h):
        w,k,hi = shared._hermite(shared._LOW,x)
        point = Vector((x,s*(w+h)*sin(t),(k+hi)/2+((hi-k)/2+h)*cos(t)))
        return tuple(pivot+drop@(point-pivot))
    q = Skin(b,nose,s)
    for x,t in ((3.41,1.402),(4.809,.635)):
        q.panel(x,t,.133,.095,.044,[(0,.001,None),(.007,.0015,'line'),(.014,.002,'ivory')])
        for u in (-.043,.043):
            rivet(q,x+u,t,.007,.003,'nickel')
    q.bead((2.192,1.715),(5.449,1.701),.005,'lace',.0011)
    for t in (1.35,1.49,1.63,1.77,2.21):
        rivet(q,5.44,t,.009,.0013,'dural')
    b.mesh()


def nose_droop():
    return pi*base.jet('Monocoque')['nose_down_degrees']/180


def outer_exits(kit,s,name):
    b = Part(kit,name+'.Exit levers')
    p = Skin(b,lambda x,z,h:hull(x,z,s,h),-s)
    for k in ((29,) if s<0 else (29,36)):
        x = 13.885+k*.533
        p.panel(x,-.059,.201,.072,.031,[(0,.001,None),(.005,.003,'line'),
                (.009,.004,'ivory')],'dural')
        p.bead((x-.066,-.06),(x+.066,-.06),.021,'ivory',.0068)
        for i in (-1,1):
            rivet(p,x+i*.16,-.047,.009,.002,'dural')
    # Recesses under the red band, well forward of the wing fillet.
    for x,z in ((13.96,-.305),(18.13,-.293)):
        p.panel(x,z,.438,.297,.061,[(0,.001,None),(.006,.001,'lace')])
        for j in (-1,1):
            p.screw(x+j*.176,z-.081,.012,.002,'dural')
    b.mesh()


def aerials(kit):
    """The three swept blades themselves remain in BASE. Add their feet and tips."""
    b = Part(kit,'Aerial feet')
    for x,d in AERIALS:
        root = Skin(b,lambda u,v,h:polar(u,(0 if d>0 else pi)+d*v/1.44,h),d)
        root.panel(x+.127,0,.701,.151,.072,[(0,.001,None),(.008,.004,'splice'),
                      (.018,.009,'ivory'),(.031,.017,'skin')],'skin',6)
        for u in (-.15,.075,.385):
            for v in (-.049,.049):
                rivet(root,x+u,v,.009,.011,'dural','line')
        for s in (-1,1):
            blade = Skin(b,lambda u,v,h:(x+u,s*(.027+h),d*(1.417+v)),-d*s)
            blade.bead((.202,.260),(.431,.260),.012,'line',.0009)
            blade.bead((.265,.292),(.441,.292),.014,'ivory',.0017)
    b.mesh()


def wing_fillet(kit,s,name):
    """Fixed root radius. Stop short of the moving surface at station 44.64."""
    b = Part(kit,name+'.Wing root')
    station0 = 18.40
    n = 171
    for d in (-1,1):
        for j in range(n+1):
            x = station0+(HINGE-.026-station0)*j/n
            def side(z):
                return abs(hull(x,z,s)[1])
            def height(y):
                return WZ(x,y,d>0)
            y = 1.12
            for _ in range(8):
                y = side(height(y))
            z = height(y)
            scale = (.022+.98*taper(j/n,.073))*(1 if d>0 else .65)
            # Keep every point aft of the knife edge of the ogive.
            width = min(.199*scale,.205*max(.001,x-LE(y)))
            pts = []
            for a in (0,.025,.069,.13,.24,.39,.56,.73,.86,.951,.985,1):
                yy = y+width*a*a
                zz = z+d*(1-a)**2*.102*scale
                pts.append((x,s*(yy+side(zz)-y+.0012),zz+height(yy)-z+.0011*d))
            row = b.row(pts)
            if j:
                for i in range(len(pts)-1):
                    key = 'lace' if i in (0,10) else 'skin'
                    b.face((prev[i],row[i],row[i+1],prev[i+1]),key,s*d,True)
            prev = row
    b.mesh()


def build():
    kit = Kit()
    coat_001()
    kit.control = control_paint(kit)
    kit.cowl = cowl_wear()
    kit.inlet = inlet_finish(kit)
    kit.hot = titanium('Weathered titanium',False,kit)
    kit.cool = titanium('Cool titanium',True,kit)
    heat_strap_paint(kit)
    for s,name in SIDES:
        deck(kit,s,name)
        outer_exits(kit,s,name)
        wing_fillet(kit,s,name)
        root_strip(kit,s,name)
        airbrake(kit,s,name)
        aft_joints(kit,s,name)
        rudder(kit,s,name)
        rudder_bearings(kit,s,name)
        fin_joints(kit,s,name)
        fin_hardware(kit,s,name)
        trailing_edges(kit,s,name)
        hinge_retainer(kit,s,name)
        upper_wiper(kit,s,name)
        tip_finish(kit,s,name)
        nacelle_metal(kit,s,name)
        intake_cheek(kit,s,name)
        inner_doors(kit,s,name)
        engine_detail(kit,s,name)
        leading_edges(kit,s,name)
        glazing_beads(kit,s,name)
    triplex()
    aerials(kit)
    port_linkage(kit)
    skid(kit)
    tail_lens(kit)
    skid_ram(kit)
    skid_recess(kit)
