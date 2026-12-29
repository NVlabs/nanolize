"""West hardstand at Gando. Apron coordinates in metres, relative to the nose.
Bays are individual pours with a shared low centre line at each tar joint.
The surface stays put, so that light from passing equipment can travel over it.

For another pass start at cement() and exposed_paste() for dry reflectance,
traffic() for use patterns, last_coat() for the enamel on the active guide
and seam_plan() for the local breaks.
Detail falls away outside the two camera footprints but the grid, texture,
alignment, service lane and contact heights belong to the set at all times.
"""
import math
import random
from math import pi, sin, cos, tau, floor
import numpy as np
import bpy
from mathutils.geometry import tessellate_polygon
from mathutils.bvhtree import BVHTree
import assets
import base

# Independent streams for the slab batches, the traffic and local dressings.
SEED_POURS = 70306
SEED_TRAFFIC, SEED_BURNISH = SEED_POURS+128, SEED_POURS+262
SEED_TRACKS = SEED_POURS+793
SEED_CHALK, SEED_COAT = SEED_POURS+1149, SEED_POURS+1231
SEED_RIBS, SEED_GRIT = SEED_POURS, SEED_POURS+67
SEED_STONE, SEED_CRACKS = SEED_POURS+77, SEED_POURS+150
BAY, (GX, GY) = base.BAY, base.GRID
S0, S1, T0, T1 = base.APRON
NS, NT = round((S1-S0)/BAY), round((T1-T0)/BAY)
I0, J0 = round((S0-GX)/BAY), round((T0-GY)/BAY)
N_LINES, N_TICKS, N_TRACES, N_TURNS, N_RUBS = 2, 2, 5, 3, 8
N_SAND, N_STAIN, N_SOCKETS, N_CORES, N_CHIPS = 22, 4, 2, 6, 48
N_SPALLS, N_RECAST, N_TAR, N_CRACKS, N_GAPS = 8, 3, 5, 5, 3
N_HEELS, N_GHOST, N_OIL, N_RECESSED, N_NICKS = 7, 2, 6, 11, 2
N_STONE_PATCH = (4,9,6,3,7,5,6,8)
GRIT_PER_DRIFT = (19,49)
N_WEAR_PASSES = 5
N_CORNER_PATCHES = 33
N_EXIT_STREAKS = 12
N_RUNOUTS, N_TUG_MARKS = 4, 2
WHEEL_TURN = (-8.35,-18.30)
OUTER_JOINT = -1
N_SCRAPES = (9,28)
# The three most recent pours have a blue cast. Older lightly used
# repairs still show the paler quarry sand at the west boundary.
RECAST = {(1,-6): (1.09,1.22,1.35), (5,-3): (1.17,1.29,1.42), (9,4): (1.05,1.18,1.32)}
REPAIRED = {(-1,-5): (1.26,1.17,1.06), (2,-7): (1.15,1.19,1.24),
            (1,-2): (1.29,1.21,1.12)}
PREFIX = 'APRON_'


class Mesh:
    """Batch geometry with face materials and optional per-point float attributes."""
    def __init__(self, name, *materials, attributes=()):
        self.name = PREFIX + name
        self.mats = materials
        self.verts, self.faces, self.indices = [], [], []
        self.attr = {k:[] for k in attributes}

    def vert(self, p, *values):
        i = len(self.verts)
        self.verts.append(p)
        for a,v in zip(self.attr.values(), values):
            a.append(v)
        return i

    def face(self, indices, material=0):
        self.faces.append(indices)
        self.indices.append(material)

    def ring(self, a, b, material=0):
        # Both rings CCW, a is outside, b inside.
        for i in range(len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]), material)

    def finish(self, context):
        coll, root = context
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.verts, [], self.faces)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', np.asarray(self.indices,np.int32))
        for key, values in self.attr.items():
            vector = isinstance(values[0],tuple)
            at = me.attributes.new(PREFIX+key, 'FLOAT_VECTOR' if vector else 'FLOAT','POINT')
            at.data.foreach_set('vector' if vector else 'value',
                                np.asarray(values,np.float32).ravel())
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        coll.objects.link(ob)
        ob.parent = root
        return ob


class Shader:
    def __init__(self, label, rgb, roughness=.72, metal=0):
        self.mat = bpy.data.materials.new(PREFIX+label)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*rgb,1.)
        self.tree = self.mat.node_tree
        self.bs = self.tree.nodes.get('Principled BSDF')
        self.set('Base Color', (*rgb,1.))
        self.set('Roughness', roughness)
        self.set('Metallic', metal)
        self.xyz = self.node('TexCoord').outputs['Object']

    def plug(self, target, arg):
        if isinstance(arg,bpy.types.NodeSocket):
            self.tree.links.new(arg,target)
        else:
            target.default_value = arg

    def set(self, key, arg):
        self.plug(self.bs.inputs[key], arg)

    def node(self, kind, *inputs, **params):
        node = self.tree.nodes.new('ShaderNode'+kind)
        for k,v in params.items():
            setattr(node,k,v)
        for k,v in enumerate(inputs):
            if v is not None:
                self.plug(node.inputs[k],v)
        return node

    def math(self, op, *args, clamp=False):
        return self.node('Math',*args,operation=op,use_clamp=clamp).outputs[0]

    def mad(self, a, b, c, clamp=False):
        return self.math('MULTIPLY_ADD',a,b,c,clamp=clamp)

    def mul(self, a,b):
        return self.math('MULTIPLY',a,b)

    def add(self, a,b):
        return self.math('ADD',a,b)

    def mix(self, f, a, b):
        return self.node('MixRGB',f,a,b).outputs[0]

    def vec(self, op, a, b):
        return self.node('VectorMath',a,b,operation=op).outputs[0]

    def attr(self, key, vector=False):
        return self.node('Attribute',attribute_name=PREFIX+key).outputs['Vector' if vector else 'Fac']

    def noise(self, scale, detail=3., co=None):
        n = self.node('TexNoise')
        n.noise_dimensions = '2D'
        self.plug(n.inputs['Vector'], self.xyz if co is None else co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .59
        return n.outputs['Fac']

    def photo(self, source, key, uv):
        name = PREFIX+source+'_'+key
        im = bpy.data.images.get(name)
        if im is None:
            im = bpy.data.images.load(assets.path(source,key),check_existing=False)
            im.name = name
            im.colorspace_settings.name = 'sRGB' if key=='color' else 'Non-Color'
        return self.node('TexImage',uv,image=im,label=source+'  '+key).outputs['Color']

    def warp(self, co, amplitude):
        # Break up any straight read through a repeating grout-free photograph.
        n = self.node('TexNoise',co,noise_dimensions='2D')
        n.inputs['Scale'].default_value = 1.73
        n.inputs['Detail'].default_value = 1.4
        shift = self.vec('MULTIPLY',n.outputs['Color'],(amplitude,amplitude,0.))
        return self.vec('ADD',co,shift)

    def bump(self, height, deep):
        n = self.node('Bump')
        n.inputs['Distance'].default_value = deep
        self.plug(n.inputs['Height'],height)
        self.set('Normal', n.outputs[0])

    def finish(self):
        # Keep graphs legible for the look team.
        output = next(n for n in self.tree.nodes if n.type=='OUTPUT_MATERIAL')
        depth = {}
        def walk(n,i):
            if depth.get(n,-1)>=i:
                return
            depth[n] = i
            for socket in n.inputs:
                for link in socket.links:
                    walk(link.from_node,i+1)
        walk(output,0)
        y = {}
        for n,i in depth.items():
            n.location = (500-i*300,y.get(i,0))
            y[i] = n.location.y - (520 if n.type in {'TEX_IMAGE','TEX_NOISE'} else 285)
        return self.mat


# --------------------------------------------------------------------------
# A single, non-repeating 64 m x 64 m record of the traffic round this stand.
# Packed at build time. R = rubber, G = dried stains, B = white paint.
# At S2 angles the 18 mm footprint of one texel is usually subpixel in depth.
MAP_MIN = (-9.,-44.)
MAP_SIZE = 64.
DPM = 56
NPIX = int(MAP_SIZE*DPM)
RUBBER, OIL, WHITE = 0, 1, 2


class History:
    def __init__(self):
        self.rng = np.random.default_rng(SEED_TRAFFIC)
        self.img = np.zeros((NPIX,NPIX,4),dtype=np.float32)
        self.img[:,:,3] = 1.

    def patch(self,channel,x,y,rx,ry):
        """Local views for brush work. X,Y in the plane of the apron."""
        def window(c,r,low):
            i = max(0,floor((c-r-low)*DPM))
            j = min(NPIX,math.ceil((c+r-low)*DPM))
            return slice(i,j),low+(.5+np.arange(i,j,dtype=np.float32))/DPM
        i,X = window(x,rx,MAP_MIN[0])
        j,Y = window(y,ry,MAP_MIN[1])
        return self.img[j,i,channel],X[None,:],Y[:,None]

    def pack(self):
        im = bpy.data.images.new(PREFIX+'Stand history',width=NPIX,height=NPIX,
                                 alpha=False,is_data=True)
        im.pixels.foreach_set(self.img.ravel())
        im.update()
        im.pack()
        return im


def ease(x):
    a = np.clip(x,0.,1.)
    return a*a*(3-2*a)


def stroke(hist, channel, pos, r, length, heading, strength, softness, power=2):
    """A feathered print, centred on pos, major *radius* length."""
    x,y = pos
    u,v = cos(heading),sin(heading)
    dest,X,Y = hist.patch(channel,x,y,abs(length*u)+abs(r*v),abs(length*v)+abs(r*u))
    s,t = X-x,Y-y
    dist = abs((u*s+v*t)/length)**power+abs((v*s-u*t)/r)**power
    add = ease((1-dist)/softness)*strength
    dest += add*(1-dest)


def tyre_tread(dest, along, across, length, width, weight, phase):
    """Faint lead-in, then more grip and displaced carbon on the outside rib.
    The different lengths and cross-sections keep the grooves from reading
    as painted tramlines in a wide view.
    """
    t = along/length
    lateral = across/width + .016*np.sin(along*1.87+phase)
    coverage = ease(t*4.3)*ease((1.-t)*7.)
    # Pressure varies with the turn and the unevenness of the bed.
    press = (.81+.14*np.sin(2.3*along+phase)+.099*np.sin(5.76*along+phase*1.3)
             +.195*np.sin(.89*along-phase+.72*np.cos(3.5*along)))
    # Unequal shoulders, occasional side-slip through a loaded turn.
    bite = ease((press-.73)*3.4)*ease((lateral+.47)*1.76)
    lateral += .023*bite*np.sin(14.1*along+phase)
    rub = ease((.61-abs(lateral))*4.1)
    # Broad, almost invisible outlying burnish under narrow circumferential ribs.
    groove = np.clip(.71+.23*np.sin(24.2*lateral+.4)+.13*np.sin(68*lateral),.25,1.)
    rub = rub*groove*.82+.17*ease((1.24-abs(lateral)))
    drag = np.sin(47*lateral+.32*np.sin(.28*along*along))
    rub += ease((.24-abs(lateral-.502))*5.2)*(.126+.082*drag)
    # At a loaded shoulder the edge of one rib bites while the next
    # skates off the dry paste. Two thin lines of clean stone are left.
    shoulder = lateral-.359-.016*np.sin(4.91*along)
    rub += .29*ease((.085-abs(shoulder))*27.)*ease(.76+1.3*np.sin(.97*along))
    rub *= 1.-.71*ease((.046-abs(lateral-.206))*36.)
    rub *= 1.-.52*ease((.059-abs(lateral+.057))*33.)
    rub *= (press+.26*bite)*coverage*weight
    rub = np.minimum(.88,rub)
    dest += rub*(1-dest)


def diagonal_traces(hist):
    # Several generations. The last two are faint parallel paths across EDGE_T.
    paths = (
        ((18.12,-17.6),(38.94,-8.29),.368,.514),
        ((19.43,-16.32),(38.16,-7.94),.313,.439),
        ((24.6,1.39),(44.7,-6.21),.32,.33),
        ((-2.4,-32.15),(18.5,-18.37),.22,.255),
        ((-.93,-33.21),(13.7,-23.6),.205,.21))
    assert len(paths)==N_TRACES
    for k,((x,y),(x1,y1),w,a) in enumerate(paths):
        dx,dy = x1-x,y1-y
        length = math.hypot(dx,dy)
        u,v = dx/length,dy/length
        # Small patches avoid full-size temporaries for oblique tracks.
        for block in np.arange(0.,length,2.):
            b = min(block+2.,length)
            X0,Y0 = x+dx*(block+b)*.5/length,y+dy*(block+b)*.5/length
            dest,X,Y = hist.patch(RUBBER,X0,Y0,abs(u)+2*w,abs(v)+2*w)
            along = u*(X-x)+v*(Y-y)
            across = u*(Y-y)-v*(X-x)
            wgt = a*((along>=block)&(along<b))
            tyre_tread(dest,along,across,length,w,wgt,k*2.541)


def steer(phi):
    """Distance along the turn and radial offset as the bogie straightens.
    The two tyres share the steering input. Slip changes with side load."""
    s = 21.04*(phi+1.313)
    return s, .39*ease((s-2.)/10.) - .28*ease((s-9.)/8.6) + .52*ease((s-15.)/11.)


def loaded_turn(dest,phi,radius,r,width,inside,part):
    # Pressure swaps shoulders on entry. Wiping across the ribs leaves
    # short transverse drags, and the tread breaks up on pale dusty paste.
    s,shift = steer(phi)
    def patch(mid,extent):
        return ease(1.-np.abs(s-mid)/extent)
    if inside:
        pressure = .51+.32*patch(5.04,2.4)+.42*patch(8.95,2.65)+.32*patch(15.73,3.8)
        pressure *= 1.-.72*patch(11.8,1.76)-.61*patch(6.47,1.3)
        load = patch(4.51,1.9)+patch(9.28,1.92)+.74*patch(15.38,1.68)
        reach = ease(s/4.)*ease((22.78-s)/5.3)
    else:
        pressure = .37+.6*patch(6.88,2.79)+.21*patch(10.69,2.47)
        pressure *= 1.-.76*patch(4.91,1.05)-.83*patch(8.19,1.73)-.68*patch(13.5,2.29)
        load = .84*patch(6.77,1.52)+.55*patch(10.51,2.41)
        reach = ease((s-1.64)/2.9)*ease((18.41-s)/7.65)
    side = (radius-r-shift-.037*load)/width
    side += .012*np.sin(s*2.07)+.009*load*np.sin(s*10.89+1.14)
    # A dragged outside edge, one thin circumferential channel and
    # rubber speckled through the other channels as the pair slides.
    edge = ease((.53-np.abs(side))*13.)
    cuts = ease((.102-np.abs(side+.160))*29.) + .87*ease((.078-np.abs(side-.156))*24.)
    grit = np.sin(44.7*side+np.sin(7.2*s)*.37)+np.sin(17.6*side+1.41)
    track = edge*(.81+.163*grit)*(1.-cuts*((.98 if inside else .66)-.27*load))
    track += .092*ease(.97-np.abs(side))
    bite = ease((.112-np.abs(side-.403))*19.)
    drag = ease((.29-np.abs(side-.522))*4.6)*load
    striae = .5+.25*np.sin(65.*s+4.6*side)+.25*np.sin(38.1*s+.6*grit)
    track += (.164+.33*load)*bite+drag*(.184+.54*striae)
    # The intermittent ridges of cement do not all take carbon.
    tooth = .79+.14*np.sin(4.9*s+side)+.093*np.cos(10.24*s+2.84*side)+.09*striae
    deposit = np.minimum(.82,1.14*track*tooth*pressure*part*reach)
    dest += deposit*(1.-dest)


def steering_turns(hist):
    # A loaded wheel pair and a looser, older turn.
    turns = ((*WHEEL_TURN,21.04,-1.313,-.205,.356,.696),
             (*WHEEL_TURN,21.56,-1.25,-.38,.31,.526),
             (10.05,-14.80,21.31,-2.184,-1.06,.42,.317))
    assert len(turns)==N_TURNS
    for k,(x,y,r,lo,hi,w,a) in enumerate(turns):
        length = r*(hi-lo)
        bounds = np.linspace(lo,hi,18)
        for b,e in zip(bounds,bounds[1:]):
            x0,y0 = x+cos(.5*(b+e))*r,y+sin(.5*(b+e))*r
            d = .5*r*(e-b)+w*1.5
            dest,X,Y = hist.patch(RUBBER,x0,y0,d,d)
            phi = np.arctan2(Y-y,X-x)
            radius = np.hypot(X-x,Y-y)
            weight = a*((phi>=b)&(phi<e))
            if k<2:
                loaded_turn(dest,phi,radius,r,w,k==0,weight)
            else:
                tyre_tread(dest,r*(phi-lo),radius-r,length,w,weight,k*2.33)


def stamps(hist):
    # Tyre footprint compressions where aircraft tended to stop, not cast shadows.
    for k,(x,y,z) in enumerate(base.MAINS):
        u = hist.rng.uniform
        dd = u(-.14,.17)
        stroke(hist,RUBBER,(x+dd,y),u(.165,.205),u(.33,.61),.019,.64,.86,4)
        for w in (-.11,-.043,.035,.112):
            stroke(hist,RUBBER,(x+dd*1.2,y+w),.023,u(.185,.4),.015,u(.2,.42),.65)
    assert len(base.MAINS)==N_RUBS


def service_stains(hist):
    # Staining from hoses, trolleys and links. Diffuse halo, old rim and drips.
    positions = ((base.CART[0]+1.41,base.CART[1]-.93),
                 (base.NOSE_X+2.8,-1.8),(28.52,-7.4),(4.35,-29.65))
    assert len(positions)==N_STAIN
    u = hist.rng.uniform
    for x,y in positions:
        size = u(.36,.65)
        stroke(hist,OIL,(x,y),size*.8,size*1.7,u(-1,1),.15,1.)
        for _ in range(22):
            w = size*u(.06,.39)
            pos = (x+u(-.64,.61)*size, y+u(-.47,.51)*size)
            stroke(hist,OIL,pos,w,w*u(.58,2.12),u(0,pi),u(.057,.29),u(.38,1.))
        for _ in range(37):
            w = size*u(.015,.098)
            pos = (x+hist.rng.normal(0,size*.66),y+hist.rng.normal(0,size*.45))
            stroke(hist,OIL,pos,w,w*u(.81,1.24),u(0,pi),u(.14,.57),.8)


def oil_shadows(hist):
    u = hist.rng.uniform
    for i in range(N_OIL):
        side = (-1,1,-1)[i%3]
        pos = (base.MAIN_X+u(3.8,10),side*(base.MAIN_Y+u(.24,2.12)))
        x,y = pos
        size = u(.23,.47)
        stroke(hist,OIL,pos,size*1.8,size*2.9,u(-.3,.3),.225,1.)
        for j in range(8):
            p = (x+u(-size,size),y+u(-.41,.48)*size)
            stroke(hist,OIL,p,size*u(.18,.81),size*u(.51,1.32),u(-.52,.46),.15,.88)


def traffic_wear(hist):
    # Carbon collects in the service areas but gets scoured out at the
    # centre of each sweep. Vary the shoulders over several metres.
    rng = np.random.default_rng(SEED_BURNISH)
    zones = ((base.MAIN_X,-base.MAIN_Y,6.,1.27),
                      (base.MAIN_X, base.MAIN_Y,6.,1.04),
                      (base.NOSE_X,0.,4.,.75),
                      (base.CART[0],base.CART[1],3.,.76),
                      (34.66,-11.56,3.68,2.38))
    assert len(zones)==N_WEAR_PASSES
    for index,(x,y,dx,dy) in enumerate(zones):
        stroke(hist,RUBBER,(x+.63,y),dy*2,dx*1.6,.092,.131,1.)
        for i in range(41):
            a = rng.uniform(-.19,.21)
            b = rng.uniform(-.16,.12)
            p = x+dx*rng.normal(.17,.7),y+dy*rng.normal(0.,.76)
            stroke(hist,RUBBER,p,dy*rng.uniform(.054,.33),
                   dx*rng.uniform(.095,.67),a+b,rng.uniform(.023,.129),.94)
        if index==N_WEAR_PASSES-1:
            # A turn back across a saw cut. Rubber driven into the chipped
            # shoulder and dragged out as short streaks on the exit side.
            y = GY-2*BAY
            for i in range(25):
                offset = rng.normal(.0,1.46)
                tip = rng.uniform(.07,.48)
                p = x+offset,y+rng.uniform(-.12,.146)
                stroke(hist,RUBBER,p,tip,rng.uniform(.37,1.67),
                       rng.uniform(-.051,.12),rng.uniform(.08,.37),.87)
            for i in range(N_EXIT_STREAKS):
                p = x+rng.normal(.61,.79), y+rng.normal(.48,.19)
                stroke(hist,RUBBER,p,rng.uniform(.046,.15),rng.uniform(.43,1.3),
                       rng.uniform(.57,.97),rng.uniform(.17,.48),.89)


def traffic_at_stop(hist):
    """Four faded approaches into the stopping positions. Outside them a
    pair of narrower tracks from the tow tractor crosses the worn lip."""
    rng = np.random.default_rng(SEED_TRACKS)
    u = rng.uniform
    trucks = sorted((x,y) for x,y,z in base.MAINS if x>base.MAIN_X)
    assert len(trucks)==N_RUNOUTS
    for k,(x,y) in enumerate(trucks):
        # Look aft from the rear pair. First a little lateral slip, then
        # the rubber feathers away with distance from the stopping point.
        length = u(4.82,8.13)
        dest,X,Y = hist.patch(RUBBER,x+length/2,y,length/2+.41,.85)
        distance = X-x+.25
        lateral = Y-y-.0045*distance**2
        tyre_tread(dest,distance,lateral,length,.37,u(.36,.65),k+1.62)
        for _ in range(12):
            stroke(hist,RUBBER,(x+u(-.7,1.62),y+u(-.16,.16)),u(.03,.18),
                   u(.17,.89),u(-.12,.083),u(.06,.32),.84)

        # Tracks left by earlier stops extend past the chocks.
        for _ in range(14):
            p = x+u(-5.84,1.92),y+math.copysign(rng.normal(.24,.22),y)
            stroke(hist,RUBBER,p,u(.075,.24),u(.45,2.16),
                   u(-.085,.062),u(.096,.281),.81)

    # The tug turns back beyond the wingtip. One tyre takes most of
    # the load. A second, much fainter mark follows the first.
    shoulder = GY-3*BAY
    tracks = ((.862,.31,.677), (2.54,.293,.39))
    assert len(tracks)==N_TUG_MARKS
    for k,(offset,width,weight) in enumerate(tracks):
        x0,y0 = base.MAIN_X+.885,shoulder+offset
        dest,X,Y = hist.patch(RUBBER,x0,y0,6.5,4.1)
        x = X-x0
        lateral = Y-y0-.063*x-.038*x*x
        tyre_tread(dest,x+6.5,lateral,13.,width,weight,2.86*k)
        for _ in range(24):
            d = rng.normal(-.15,1.34)
            p = x0+d,y0+.063*d+.038*d*d+u(-.24,.24)
            stroke(hist,RUBBER,p,u(.058,.24),u(.13,.58),.063+.076*d,
                   u(.13,.64)*weight,.91)

    # A weathered dark stop between the tug tracks. Powdery margins,
    # ragged concentrated spotting in the middle.
    x0,y0 = base.MAIN_X+1.57,shoulder+1.794
    stroke(hist,OIL,(x0,y0),1.28,2.39,.06,.28,.93)
    for _ in range(35):
        d = rng.normal(0.,.91)
        p = x0+d,y0+.079*d+rng.normal(.0,.48)
        stroke(hist,OIL,p,u(.042,.296),u(.077,.63),u(-.67,.3),u(.18,.68),.83)


def heel_scuffs(hist):
    # Short curved catches from dragging heels in the boarding area.
    # Keep the larger leading swipes clear of the service cart.
    u = hist.rng.uniform
    for i in range(N_HEELS):
        x,y = base.DOOR[:2]
        x += u(-2.32,1.21)
        y -= u(3.62,5.52)
        a = u(-1.1,1.02)
        stroke(hist,RUBBER,(x-.05,y-.06),.094,.194,a+.52,.76,.79)
        # Faint drag at a change of direction, the sole lifting from its
        # outside edge. Let the damped end fan out behind the heel.
        if i in (0,1,3,6):
            stroke(hist,RUBBER,(x-.124*cos(a),y-.124*sin(a)),.058,.244,a,.59,.75)
            stroke(hist,RUBBER,(x-.138*cos(a),y-.138*sin(a)-.041),.024,.195,a,.67,.48)
        for j in range(5):
            b = a+.24*(j-2)
            p = (x+.090*cos(b),y+.090*sin(b))
            stroke(hist,RUBBER,p,.043,.094,b,.78,.63)


def dried_spill(hist,pos,width,length,ang,seed,amount):
    """An old solvent tide mark. The light centre has been scrubbed clean.
    A darker line of fines collects in the irregular margin of the patch."""
    rng = np.random.default_rng(seed)
    x,y = pos
    u,v = cos(ang),sin(ang)
    a,b = abs(length*u)+abs(width*v),abs(length*v)+abs(width*u)
    dest,X,Y = hist.patch(OIL,x,y,a*1.53,b*1.53)
    s,t = X-x,Y-y
    xp,yp = (s*u+t*v)/length,(t*u-s*v)/width
    phi = np.arctan2(yp,xp)
    r = np.hypot(xp,yp)
    for n,scale in ((3,.093),(4,.042),(6,.081),(10,.042),(19,.028),(32,.018)):
        r += scale*np.sin(n*phi+rng.uniform(-pi,pi))
    r += rng.normal(0,.013,size=r.shape)
    edge = ease((.11-abs(r-1.))/.093)*ease(.66+.52*np.sin(phi*2.6+1.1))
    remain = .55*edge+.31*ease((1.14-r)*3.8)+.145*ease((1.4-r)*2.)
    dest += amount*remain*(1.-dest)
    for _ in range(18):
        p = (x+rng.normal(0,.57*a),y+rng.normal(0,.53*b))
        w = rng.uniform(.016,.052)
        stroke(hist,OIL,p,w,w*rng.uniform(1.,3.),ang,.25*amount,.47)


def servicing(hist):
    """Old hydraulic leaks, dry oil marks and tyre scouring from tugs.
    Keep the rubbed shoulder out from beneath the big pieces of equipment.
    All downwind drag is towards +s. The rest of the hardstand stays bare."""
    rng = np.random.default_rng(SEED_TRAFFIC+43)
    u = rng.uniform
    # positions, footprint radius, count of individual deposits
    sites = (
        (11.64,-4.25,.61,5),(14.32,-4.21,.41,4),
        (17.27,-1.91,.58,4),(20.37,-7.28,.68,4),
        (35.92,-4.74,.63,4),(33.38,3.27,.93,3),
        (39.28,-6.23,.87,5),(41.82,-4.96,.89,4),
        (40.81,4.73,.76,3),(39.73,6.46,.71,3),
        (4.11,-29.36,.49,4),(5.12,-29.54,.32,2),
        (-.94,-31.75,.28,3),(15.44,-19.65,.52,4))
    for x,y,size,count in sites:
        for k in range(count):
            xx,yy = x+rng.normal(0,.74*size),y+rng.normal(0,.62*size)
            d = size*u(.093,.261)
            aspect = u(.51,.93)
            angle = u(-.75,.71)
            # Old dark kernel, diffuse edge, small flecks dragged aft.
            stroke(hist,OIL,(xx,yy),d*2.3*aspect,d*2.65,angle,u(.18,.39),.85)
            stroke(hist,OIL,(xx,yy),d*aspect,d,angle,u(.49,.91),.38)
            for k in range(9):
                p = xx+rng.normal(d*.66,d*1.63), yy+rng.normal(0,d*.47)
                a = d*u(.047,.22)
                stroke(hist,OIL,p,a,a*u(.83,1.92),angle,u(.23,.81),.67)

    for k,(x,y,w,l,a,f) in enumerate((
            (12.2,-4.6,.56,.98,-.35,.92),
            (38.74,-6.22,.98,1.46,.22,.90),
            (4.54,-29.49,.43,.89,-.33,.67))):
        dried_spill(hist,(x,y),w,l,a,6184+k,f)

    # Break the warm light behind the trucks with long swept patches of
    # rubber, sand-scoured in the middle. They are dry even in deep shade.
    for x,y,w,l,a in ((9.84,-5.24,.84,2.47,-.105),
                      (16.54,-3.16,.75,2.55,.171),
                      (22.11,-8.06,1.06,2.83,-.126),
                      (33.36,-7.75,.97,3.93,.175),
                      (40.64,-7.18,1.14,4.62,-.052)):
        stroke(hist,RUBBER,(x,y),w,l,a,.315,.71)
        for i in range(23):
            p = x+rng.normal(.18,.48*l),y+rng.normal(.02,.54*w)
            stroke(hist,RUBBER,p,w*u(.061,.27),l*u(.07,.49),a+u(-.12,.14),
                   u(.062,.453),u(.34,.86))

    # Three pairs of thinner marks from a steerable tug, heading for the
    # nose and aft bogie. One track cuts the old guide. No new striping.
    turns = ((15.13,-4.95,3.81,-.066,-.012,1.39,.48),
             (32.13,-5.93,7.46, .049,-.061,1.93,.43),
             (39.82,-6.12,6.47,-.019,-.049,1.59,.62))
    for i,(x,y,L,slant,curve,track,load) in enumerate(turns):
        for j in range(2):
            t = y-j*track
            dest,X,Y = hist.patch(RUBBER,x,t,L,abs(L*slant)+abs(curve*L*L)+.76)
            along = X-x
            a = Y-t-slant*along-curve*along**2
            tyre_tread(dest,along+L,a,2*L,u(.221,.294),load*u(.77,1.31),i*2.49+j)
    # On the forward arc the steering wheel dragged for less than a turn.
    # Ink the displaced rubber against just one side of the darker track.
    for phi in (-.973,-.754,-.568):
        for k in range(18):
            a = phi+rng.normal(0,.023)
            rad = 21.04+steer(a)[1]+u(.083,.208)
            x,y = turn(*WHEEL_TURN,a,rad,0.)
            stroke(hist,RUBBER,(x,y),u(.013,.033),u(.051,.32),
                   a+pi/2+u(-.25,.27),u(.11,.51),.73)


def paint(hist):
    # Worn guide under the port side and an older boundary. Width in metres.
    lines = ((base.STRIPE_T,-7.1,51.6,1.),(base.EDGE_T,-8.3,54.,.80))
    scrape = np.random.default_rng(SEED_CHALK)
    gaps = ((9.24,.53),(27.38,.82)),((11.32,1.65),)
    assert len(lines)==N_LINES and sum(map(len,gaps))==N_GAPS
    for row,(t,start,end,level) in enumerate(lines):
        dest,X,Y = hist.patch(WHITE,(start+end)/2,t,(end-start)/2,.15)
        y = Y-t+.0016*np.sin(X*1.73)+.0022*np.sin(X*.61)
        y += hist.rng.normal(0,.0029,size=y.shape)
        width = base.STRIPE_W*.5
        edge = ease((width+.010-abs(y))*DPM)
        age = 1.04 - .09*np.sin(.93*X)*np.cos(X*.29) - .077*np.cos(3.07*X)
        age *= ease(3*(X-start))*ease(4*(end-X))
        u = hist.rng.uniform
        # Irregular scrape-outs feather the three gaps. Flatspots leave
        # broken, short marks on the leading and trailing edges of a pass.
        age = age*hist.rng.uniform(.86,1.14,size=edge.shape)
        for x,w in gaps[row]:
            age *= ease((abs(X-x-y*u(-1.65,1.65))-w+u(-.111,.15,edge.shape))*2.75)
        for n in range(91+row*65):
            x = u(start,end)
            side = u(.027,.072)*hist.rng.choice((-1,1))
            r = u(.011,.060)
            length = r*u(1.34,6.73)
            slant = u(-1.27,1.33)
            dx = X-x-slant*y
            d = (dx/length)**2+((y-side)/r)**2
            age *= 1.-ease((1-d)*2.08)*u(.45,1.0)
        # Long shallow scrapes cross the older paint obliquely. On the
        # active guide a few short sections still show the last coat.
        if row:
            undercoat = age.copy()
        for n in range(N_SCRAPES[row]):
            x = scrape.uniform(start,end)
            slope = scrape.uniform(-2.65,2.65)
            half = scrape.uniform(.17,1.36)
            depth = scrape.uniform(.34,.95)
            torn = (.06*scrape.normal(size=edge.shape)+.043*np.sin(27*X+1.3*n))
            age *= 1-depth*ease((half-abs(X-x-y*slope)+torn)*5.4)
        if row:
            # The service approach bears away here. Leave pale ghosts in
            # the old line where the tyres have scrubbed off its top coat.
            for x0,half in ((-1.48,.47),(3.25,.82),(6.14,.35),(17.24,1.5)):
                cut = abs(X-x0-1.53*y)+scrape.normal(0,.072,edge.shape)
                age *= .19+.81*ease((cut-half+.29)*2.31)
            # Islands of old white remain below the scoured top layer,
            # mainly on the protected side of the stripe. Retain the
            # complete breaks through both coats at the turning points.
            chips = np.random.default_rng(SEED_CHALK+18)
            abscissa = np.arange(start-.2,end+.4,.159)
            broken = np.interp(X,abscissa,chips.uniform(.16,.97,abscissa.size))
            inner = ease((y+.046)*16.9+chips.normal(.14,.28,age.shape))
            dust = broken*(.33+.64*inner)
            age[:] = np.maximum(age,undercoat*dust)
        # Stone pokes through along the old line in distinct islands,
        # broad enough to survive the oblique view at dawn.
        turns = ((2.38,.33), (3.04,.11), (13.67,.23), (21.2,.63)) if not row else (
            (-3.98,.13),(-3.27,.11),(-3.63,.043),(.147,.286),(5.04,.26),
            (7.26,.41),(8.43,.36),(13.68,.55),(14.89,.09),(19.83,.32),
            (23.6,.325),(26.27,.126),(26.69,.06),(28.8,.39))
        for x,w in turns:
            d = abs(X-x-y*scrape.uniform(-1.72,1.25))
            holes = ease((w-d+scrape.normal(.027,.034,edge.shape))*13.)
            age *= 1.-holes*scrape.uniform(.8,.99)
        # The flat of a turning tyre peels short tongues of enamel out
        # of the strip. Where several passes overlap only islands are left.
        # Keep some longer untouched runs towards the empty end of the bay.
        rng = np.random.default_rng(SEED_COAT+28+row)
        worn = ((.66,.57),(3.68,.29),(7.27,.53),(15.94,.54),
                (19.23,.32),(23.48,1.07),(31.07,.53),(35.43,.94)) if not row else (
                (-4.94,.38),(-2.69,.62),(-.54,.47),(2.09,.55),(4.91,.42),
                (6.72,.84),(9.46,.76),(14.08,.72),(21.91,.85),(24.54,.69))
        for mid,reach in worn:
            indices = np.flatnonzero(abs(X[0]-mid)<reach+.39)
            dx = X[:,indices]-mid
            dy = y[:,indices]
            cover = age[:,indices]
            for _ in range(rng.integers(6,17)):
                a = dx-rng.uniform(-reach,reach)-dy*rng.uniform(-.7,1.1)
                b = dy-rng.uniform(-.064,.048)
                r = rng.uniform(.022,.096)
                d = (a/r)**2 + (b/rng.uniform(.033,.096))**2
                torn = ease((1.-d+rng.normal(0,.32,d.shape))*2.9)
                cover *= 1.-torn*rng.uniform(.73,1.)
            age[:,indices] = cover
        dest[:] = np.clip(edge*age*level,0,1)
    for k in range(N_TICKS):
        x = base.NOSE_X + (k-.5)*.50
        stroke(hist,WHITE,(x,base.STRIPE_T+.29),.038,.33,pi/2,.94,.52,12)
    remnants = ((5.04,base.EDGE_T+.243,1.42,.022),
                (8.52,base.EDGE_T+.319,.66,.029))
    assert len(remnants)==N_GHOST
    for x,y,w,a in remnants:
        stroke(hist,WHITE,(x,y),.062,w,a,.33,.85,6)
        dest,X,Y = hist.patch(WHITE,x,y,w+.08,.11)
        # Flakes of the older layout have been buffed almost to nothing.
        dest *= ease(.65+.57*np.sin(15*X-21*Y)+rng.normal(.0,.34,dest.shape))


def last_coat(context,hist):
    """Thin relief on the unabraded parts of the repainted guide only.
    Follow its actual surviving paint mask, breaking at every sealant joint.
    """
    rng = random.Random(SEED_COAT)
    t,w = base.STRIPE_T,base.STRIPE_W/2
    q = Shader('Old ivory road enamel',(.806,.784,.732))
    grit = q.noise(109.,2)
    chalk = q.noise(3.2,2)
    rubbed = q.mad(chalk,.49,q.mad(grit,.76,-.25),True)
    q.set('Base Color',q.mix(rubbed,(.847,.83,.79,1),(.773,.726,.653,1)))
    q.set('Roughness',q.mad(rubbed,.30,.518))
    q.set('Diffuse Roughness',.84)
    q.set('Sheen Weight',q.mad(chalk,.57,.68))
    q.set('Sheen Roughness',q.mad(chalk,.29,.427))
    q.set('IOR',1.48)
    q.bump(grit,.00016)
    mesh = Mesh('Surviving top coat',q.finish())
    a = math.floor((t-w-MAP_MIN[1])*DPM)
    b = math.ceil((t+w-MAP_MIN[1])*DPM)
    across = hist.img[a:b,:,:3]
    coverage = across[:,:,WHITE] - .75*across[:,:,RUBBER] - .66*across[:,:,OIL]
    # One sample every three brush-map texels. Return to grade at each tear.
    run = []
    runs = 0
    def close_run():
        if len(run)<2:
            return 0
        last = None
        for row in run:
            pts = [mesh.vert(p) for p in row]
            if last is None:
                mesh.face(pts)
            else:
                for k in range(len(pts)-1):
                    mesh.face((last[k],pts[k],pts[k+1],last[k+1]))
            last = pts
        mesh.face(last[::-1])
        return 1

    for i in range(1,NPIX-1,3):
        x = MAP_MIN[0]+(i+.5)/DPM
        mask = coverage[:,i-1:i+2].mean(axis=1)
        intact = np.flatnonzero(mask>.57)
        if len(intact)<3 or abs(math.remainder(x-GX,BAY))<.055:
            runs += close_run()
            run.clear()
            continue
        y0 = max(t-w,MAP_MIN[1]+(a+intact[0])/DPM)+rng.uniform(.0002,.006)
        y1 = min(t+w,MAP_MIN[1]+(a+intact[-1]+1)/DPM)-rng.uniform(.0002,.006)
        z = level_at(x,t)
        high = rng.uniform(.00139,.00182)*float(mask[intact].mean())
        lip = rng.uniform(.0011,.0052)
        profile = ((y0,-.00015),(y0+lip*.25,high*.63),(y0+lip,high),
                   (y1-lip,high*.91),(y1,-.00013))
        run.append([(x,y,z+h) for y,h in profile])
    runs += close_run()
    mesh.finish(context)[PREFIX+'patches'] = runs


def traffic(context):
    hist = History()
    traffic_wear(hist)
    diagonal_traces(hist)
    steering_turns(hist)
    stamps(hist)
    service_stains(hist)
    oil_shadows(hist)
    traffic_at_stop(hist)
    heel_scuffs(hist)
    servicing(hist)
    old_iron(hist)
    paint(hist)
    last_coat(context,hist)
    return hist.pack()


def work_into_surface(q,col,r,grain,abrasion,loss,history):
    co = q.vec('ADD',q.xyz,(-MAP_MIN[0],-MAP_MIN[1],0))
    uv = q.vec('MULTIPLY',co,(1/MAP_SIZE,1/MAP_SIZE,1))
    mask = q.node('TexImage',uv,image=history,extension='CLIP',label='Rubber / Oil / Paint')
    rubber,oil,line = q.node('SeparateXYZ',mask.outputs[0]).outputs
    powder = q.noise(24.,2)
    ink = q.mad(powder,1.6,q.mad(abrasion,1.6,-.68))
    wear = q.mad(ink,1.93,q.mad(grain,4.71,-2.67),True)
    paint = q.mul(q.mad(line,1.83,-.061,True),q.mad(wear,.74,.26))
    col = q.mix(paint,col,(.847,.826,.758,1))
    # Rubbed enamel has a lower roughness than the dry surrounding paste.
    paint_roughness = q.mad(abrasion,.31,.245)
    r = q.mad(paint,q.math('SUBTRACT',paint_roughness,r),r)
    # Carbon survives in the hollows and wears through over exposed stone.
    scrub = q.mul(q.mad(rubber,1.13,0.,True),q.mad(ink,.68,q.mad(loss,.86,.045),True))
    col = q.mix(scrub,col,(.032,.029,.028,1))
    r = q.mad(scrub,-.093,r)
    aged = q.mul(q.mad(oil,1.33,0.,True),q.mad(ink,.64,.44,True))
    col = q.mix(aged,col,(.037,.025,.022,1))
    r = q.mad(aged,.043,r)
    return col,r,paint,scrub


def exposed_paste(q,col,r,cloud,loss,streak,s,t,ridges):
    """Broad sweeps of chalky stone in the port manoeuvring area.
    Trowelled paste takes some of the eastern sky where traffic wears the
    surface smooth. Unswept powder near the edge stays dull."""
    port = q.mad(t,-.14,-1.06,True)
    batch = q.node('SeparateXYZ',q.attr('Batch',True)).outputs[1]
    fineness = q.mad(batch,.79,-.79)
    # Polished apron follows the broad turn of the wheel paths on the way
    # back to the line. Successive sweeps expose a little more stone.
    centre = q.vec('ADD',q.xyz,(-WHEEL_TURN[0],-WHEEL_TURN[1],0.))
    radius = q.node('VectorMath',centre,operation='LENGTH').outputs[1]
    turn = q.math('ABSOLUTE',q.add(radius,-20.8))
    paths = q.mad(turn,-.126,q.mad(s,.036,.95),True)
    along = q.mad(t,.14,q.mul(s,.26))
    drag = q.node('CombineXYZ',along,q.mul(radius,.72)).outputs[0]
    wash = q.noise(1.,3,drag)
    bands = q.mad(wash,1.25,q.mad(streak,.56,q.mad(cloud,.77,-.672)))
    surface = q.mad(loss,-.47,q.add(bands,fineness),True)
    polished = q.mul(port,q.mad(paths,.82,.18))
    # Broken trowelling marks within the last areas of paste. Sample the
    # 2.5 m photograph in a separate orientation on each bay.
    rub = q.mad(ridges,28.,-1.57,True)
    surface = q.mul(surface,q.mad(rub,.69,.47))
    change = q.mul(polished,surface)
    col = q.vec('MULTIPLY',col,q.mad(change,.33,1.))
    col = q.mix(q.mul(change,.19),col,(.45,.344,.269,1.))
    r = q.mad(change,-.134,r)
    return col,r


def finish_marks(q,abrasion,cloud,loss,ridges):
    """A rough brush dragged across the wet pour leaves small swaths
    of stiff mortar. Its rake and the depth of the comb vary by batch.
    The exposed areas between them wear back to smooth worn gravel."""
    stone = q.attr('Stone',True)
    batch = q.node('SeparateXYZ',q.attr('Batch',True)).outputs[1]
    fresh = q.mad(batch,3.23,-2.64,True)
    # Follow the orientation of the cast concrete, varying by a few
    # degrees at each board. A metre stroke has several 3–6 cm ridges.
    drag = q.vec('MULTIPLY',stone,(48.,2.37,1.))
    sweep = q.noise(1.,2.,drag)
    rake = q.mad(sweep,6.8,q.mad(ridges,9.,-3.87),True)
    hand = q.mad(abrasion,2.9,q.mad(cloud,2.42,-2.21),True)
    tooth = q.mul(hand,q.mad(fresh,.8,.19))
    depth = q.mul(tooth,q.mad(rake,.83,.17))
    opened = q.mad(loss,.75,q.mad(fresh,-.57,q.mad(hand,-.28,.64)),True)
    return depth,opened


def cement(history):
    q = Shader('Pink aggregate',(.263,.244,.223))
    uv = q.warp(q.attr('Stone',True),.23)
    uv_fine = q.warp(q.attr('Fines',True),.161)
    stone = q.photo('concrete_floor_worn_001','color',uv)
    stone = q.vec('MULTIPLY',stone,(2.94,2.57,2.53))
    warm = q.vec('MULTIPLY',q.photo('garage_floor','color',uv_fine),(1.29,1.47,2.11))

    # The worn floor scan contains a very recognisable right-angled scrape.
    # Replace just that part of the scan with locally exposed fines, including
    # its influence on the normal and roughness. Keep the rest at survey scale.
    fract = q.node('VectorMath',uv,operation='FRACTION').outputs[0]
    dist = q.node('VectorMath',fract,(.802,.308,0.),operation='DISTANCE').outputs[1]
    fade = q.mad(dist,-12.,2.27,True)
    cloud, abrasion = q.noise(.31,4),q.noise(2.4,4)
    patch = q.mad(abrasion,2.26,-.69,True)
    col = q.mix(q.math('MAXIMUM',patch,fade),stone,warm)

    # Fine exposed aggregate around pores. The scan of a fines-rich asphalt
    # enters only as scattered stone, never as the binder or the slab colour.
    # 10–34 mm stones. Let the larger, light spar read at the foot of
    # the frame, compressed by the grazing angle farther up the stand.
    grit_uv = q.vec('MULTIPLY',uv_fine,(.59,-.59,1.))
    grit = q.photo('acg_asphalt031','color',grit_uv)
    scatter = q.mad(grit,2.54,-.262,True)
    pink = q.vec('MULTIPLY',scatter,(1.18,.968,.87))
    exposed = q.mad(q.node('SeparateXYZ',q.xyz).outputs[0],.093,.61,True)
    # Aged cement paste. Take a *mask* of the irregular worn areas from a
    # five metre scan, with a different origin and turn on every pour.
    patch_uv = q.vec('MULTIPLY',q.attr('Stone',True),(.59,.59,1.))
    wear = q.photo('concrete_floor_damaged_01','color',patch_uv)
    loss = q.mad(wear,-11.8,1.175,True)
    ridges_uv = q.vec('MULTIPLY',q.attr('Fines',True),(.768,.768,1.))
    ridges = q.photo('brushed_concrete','color',ridges_uv)
    tooth,scoured = finish_marks(q,abrasion,cloud,loss,ridges)
    amount = q.mul(q.mad(scoured,.63,.088),q.mad(exposed,.41,.59))
    col = q.mix(amount,col,pink)
    col = q.vec('MULTIPLY',col,q.attr('Batch',True))
    # Overlapping brush passes along station, against the mould direction.
    # The coarse surface on the sheltered parts still has a comb to it.
    streak = q.noise(.81,4,q.vec('MULTIPLY',q.xyz,(.63,1.93,1.)))
    brush = q.noise(6.5,2,q.vec('MULTIPLY',q.xyz,(.83,4.7,1.)))
    comb = q.mul(brush,q.mad(abrasion,2.84,-.88,True))
    # Traffic opens the pores between chips and polishes the remaining paste.
    # Much less contrast out beyond the usual limits of the parking area.
    s,t,_ = q.node('SeparateXYZ',q.xyz).outputs
    near = q.mad(q.math('ABSOLUTE',t),-.077,1.61,True)
    activity = q.mul(near,q.mad(s,.083,-.12,True))
    contrast = q.mad(activity,.55,.45)
    wear_tone = q.mad(loss,-.48,q.mad(streak,.42,q.mad(comb,.175,-.016)))
    strength = q.mad(streak,.18,q.mad(cloud,.47,.721))
    strength = q.mad(contrast,wear_tone,strength)
    col = q.vec('MULTIPLY',col,strength)
    grain = q.photo('concrete_floor_worn_001','disp',uv)
    rough = q.photo('concrete_floor_worn_001','rough',uv)
    grain = q.mix(fade,grain,(.45,.45,.45,1.))
    rough = q.mix(fade,rough,(.53,.53,.53,1.))
    r = q.mad(rough,1.15,q.mad(cloud,.18,q.mad(streak,-.115,-.030)))
    r = q.mad(contrast,q.mad(loss,.17,q.mad(comb,-.128,-.085)),r)
    col,r = exposed_paste(q,col,r,cloud,loss,streak,s,t,ridges)

    # The cement skin has been opened up in the traffic area. Keep the
    # measured tool marks, using a separate scan to say where they survived.
    # Only the isolated pocks below the texture's midtone retain dust.
    holes = q.photo('dirty_concrete','color',uv)
    pockets = q.mad(holes,-13.4,1.61,True)
    opened = q.mul(q.mad(abrasion,2.48,-.55,True),pockets)
    rake = q.mad(ridges,8.31,-.44,True)
    chalk = q.mad(loss,-.34,q.mad(rake,.29,.982))
    chalk = q.mad(tooth,.67,chalk)
    dry = q.mad(opened,-.72,chalk)
    col = q.vec('MULTIPLY',col,q.math('MAXIMUM',.18,dry))
    r = q.mad(opened,.185,q.mad(rake,-.16,q.add(r,.062)))
    r = q.mad(tooth,.126,q.mad(scoured,-.137,r))
    # The boarding crew has swept grit out of the area where the heavy
    # hose is pulled over. Reveal warmer paste between the rubber marks.
    swept = q.vec('ADD',q.xyz,(-11.58,5.88,0.))
    swept = q.vec('MULTIPLY',swept,(.31,.49,1.))
    distance = q.node('VectorMath',swept,operation='LENGTH').outputs[1]
    patch = q.mad(distance,-1.22,q.mad(rake,.53,1.04),True)
    col = q.vec('MULTIPLY',col,q.mad(patch,.51,1.))
    r = q.mad(patch,-.058,r)
    col,r,coating,scrub = work_into_surface(q,col,r,grain,abrasion,loss,history)
    # A feather of trapped fines and a rubbed lip at broken edges.
    edge = q.attr('Edge')
    crust = q.noise(71.,2)
    sand = q.mad(q.attr('Quartz'),1.77,q.mad(crust,2.17,-1.47),True)
    sand = q.mul(sand,q.mad(rake,-.48,1.16,True))
    scar = q.attr('Stain')
    # Interrupted sky returns on polished paste. In the eroded stretches
    # sand and old sealant work into the cement instead.
    shine = q.mad(abrasion,-3.6,q.mad(cloud,-1.7,3.11),True)
    polish = q.mad(q.mad(s,.086,.44,True),.39,.61)
    # Across the long saw cut at the edge of the manoeuvring area the tar
    # has worn down level with the concrete. The rubbing is less patchy.
    axis = q.math('ABSOLUTE',q.add(s,-(GX+OUTER_JOINT*BAY)))
    outer = q.mul(q.mad(t,-.21,base.EDGE_T*.21,True),q.mad(axis,-6.,1.16,True))
    dull = q.mad(loss,.52,q.mad(cloud,1.19,-.65))
    glints = q.mad(abrasion,-1.54,q.mad(dull,-1.85,1.54),True)
    shine = q.mad(outer,q.math('SUBTRACT',glints,shine),shine)
    burnish = q.mul(q.mul(edge,shine),polish)
    # Aggregate on the worn lips takes a lower polish at the turn.
    # A few short sections catch the eastern sky at grazing angles.
    sweep = q.mul(q.mad(s,.37,.17,True),q.mad(t,-.16,-3.18,True))
    rubbed = q.mad(cloud,-1.9,q.mad(abrasion,-2.92,3.31),True)
    polished_edge = q.mul(sweep,q.mul(edge,rubbed))
    burnish = q.mad(polished_edge,.67,burnish,True)
    r = q.mad(edge,.013,q.mad(burnish,-.66,r))
    edge_tone = q.mad(shine,1.05,q.mad(crust,.53,-.893))
    col = q.vec('MULTIPLY',col,q.mad(edge,edge_tone,1.))
    # The bitumen disintegrates at the edges. Only some of the gravel
    # remains attached there and the lighter broken faces show through.
    scale = q.mad(grit,6.8,q.mad(scar,1.55,-2.01),True)
    stain = q.mul(scar,q.mad(scale,-.76,q.mad(abrasion,.77,.83),True))
    col = q.mix(stain,col,(.046,.033,.024,1))
    col = q.mix(q.mul(scar,scale),col,(.418,.31,.24,1))
    r = q.mad(stain,-.19,r)
    fines = q.mix(rake,(.398,.245,.134,1),(.687,.56,.381,1))
    col = q.mix(sand,col,fines)
    r = q.mad(sand,.085,r)
    q.set('Base Color',col)
    # The powdering surface of the old marking takes the sky side-on,
    # especially where the last bright coat has been scoured off.
    chalk = q.mul(coating,q.mad(scrub,-.79,.95))
    chalk = q.mad(burnish,q.mad(crust,1.48,-.476,True),chalk,True)
    q.set('Sheen Weight',chalk)
    q.set('Sheen Roughness',q.mad(abrasion,.26,.164))
    # Smooth compressed rubber reflects a ribbon of sky in places.
    q.set('Specular IOR Level',q.mad(scrub,.15,q.mad(coating,.15,.43)))
    limit = q.math('MAXIMUM',q.mul(coating,.122),q.mad(polished_edge,.067,q.mul(burnish,.152)))
    limit = q.math('MAXIMUM',limit,q.mul(scrub,.093))
    q.set('Roughness',q.math('MAXIMUM',q.math('SUBTRACT',.342,limit),r))
    tooth = q.mad(tooth,.34,q.mad(comb,.31,q.mad(grit,.63,grain)))
    tooth = q.mad(ridges,.76,tooth)
    q.bump(q.mad(coating,.065,tooth),.00395)
    return q.finish()


def mastic():
    q = Shader('Sand pressed into bitumen',(.116,.102,.087))
    fill = q.noise(1.42)
    grit = q.noise(121.,2)
    pocket = q.mad(q.attr('Quartz'),.98,q.mad(grit,1.23,-.64))
    # Loose, pale substrate where some of the tar has pulled free.
    dry = q.mad(fill,6.4,q.add(pocket,-3.55),True)
    dry = q.math('MAXIMUM',dry,q.mad(q.attr('Quartz'),1.57,-.08,True))
    stone = q.mix(q.mad(q.noise(15.3,2),3.42,-1.22,True),
                  (.235,.179,.128,1),(.711,.524,.329,1))
    q.set('Base Color',q.mix(dry,(.024,.021,.023,1),stone))
    q.set('Roughness',q.mad(dry,.57,q.mad(fill,.46,.061)))
    q.bump(grit,.00094)
    return q.finish()


# --------------------------------------------------------------------------
# Keys are (axis running along joint, bay i, bay j). Distances, including
# centres and half-lengths of defects, are measured from grid(i,j) along axis.
# Last sign denotes which side lost cement (+s on t joints, +t on s joints).
SPALLS = (
    ('s',-1,-7, 3.21,.108,-1), ('s',0,-7, 1.73,.204,1),
    ('t',0,-7, 2.10,.128,-1),  ('t',0,-8, 3.43,.071,-1),
    ('s',0,-6, 2.60,.164,-1),  ('t',1,-6, 1.15,.112,1),
    ('t',-1,-8, 3.26,.116,1),   ('s',2,-5, 1.09,.252,-1))
OVERFILLS = (
    ('s',-1,-7, 4.34,.19), ('t',0,-7, .71,.34),
    ('s',0,-6, 1.27,.46),  ('t',1,-5, 2.92,.58),
    ('s',2,-4, 2.52,.64))
# Short hand repairs where a corner has crumbled back from both saw cuts.
# Keys are bay and corner CCW from (-s,-t). Values are reach along either
# side in m, loss of the arris on the diagonal, amount of sand in the fill.
CORNER_PATCHES = {
    (-1,-7,0): (.312,.182,.044,.16),
    ( 0,-8,3): (.195,.408,.060,.32),
    ( 0,-6,1): (.225,.292,.034,.68),
    ( 6, 3,1): (.226,.390,.059,.19),
}
# Shorter failures at the ends of the cuts where the paver was lifted.
# Pairs either side of a corner occur only at three of the older joints.
def corner_losses():
    failures = dict(CORNER_PATCHES)
    r = random.Random(SEED_STONE+816)
    for i,j,c in (
            (-2,-6,1), (-1,-7,3), (-1,-6,2), (0,-6,0), (0,-7,2),
            (1,-7,2), (2,-7,3), (1,-6,2), (1,-6,1), (2,-6,2),
            (0,-5,3), (1,-5,3), (2,-5,1), (3,-5,1), (4,-5,2),
            (-1,-4,2), (0,-4,2), (1,-4,1), (4,-4,2), (6,-4,0),
            (2,-3,2), (3,-3,0), (4,-3,1), (5,-3,1), (7,-3,2),
            (2,-2,0), (1,-2,3), (4,-2,1), (7,-2,0)):
        d = r.uniform(.027,.066)
        failures[i,j,c] = (r.uniform(2.3,5.9)*d, r.uniform(2.,6.2)*d,
                            d, r.choice((.06,.12,.33,.76)))
    return failures


# Half of these patches occur in far deeper troughs than their neighbours.
DRIFTS = (
    ('s',-1,-7,1.72,.52), ('s',0,-7,.94,.44), ('t',0,-7,2.49,.59),
    ('t',0,-8,4.20,.41), ('s',0,-6,3.32,.72), ('t',1,-7,4.14,.72),
    ('s',1,-6,1.63,.83), ('t',1,-6,.86,.62), ('s',1,-5,3.64,.30),
    ('t',-1,-8,2.95,.83), ('s',7,3,.98,.78),
    ('s',-1,-7,3.63,.58), ('s',0,-7,2.66,.30), ('t',0,-6,3.32,.70),
    ('t',1,-7,3.11,.44), ('s',1,-6,3.25,.59), ('s',2,-5,1.52,.77),
    ('t',0,-7,1.19,.31), ('t',2,-6,.87,.58), ('t',7,3,1.44,.93),
    ('s',-1,-6,2.33,.88), ('s',-1,-7, .62,.49))


def grid(i,j):
    return GX + i*BAY, GY + j*BAY


def station(key,along,inset=0.):
    axis,i,j = key
    s,t = grid(i,j)
    return (s+along,t+inset) if axis=='s' else (s+inset,t+along)


def load_area(s,t):
    return ((8<s<42 and -12<t<9) or abs(t-base.LANE_T)<5 or
            abs(t-base.SERVICE_POOLS[0][1])<4 or
            math.hypot(s-base.MAST[0],t-base.MAST[1])<5)


def level(i,j):
    s,t = grid(i+.5,j+.5)
    margin = (i in (I0,I0+NS-1) or j in (J0,J0+NT-1))
    if margin or load_area(s,t):
        return 0.
    return random.Random(SEED_POURS+109*i+j).uniform(-.0012,.0013)


def level_at(s,t):
    return level(floor((s-GX)/BAY),floor((t-GY)/BAY))


def tier(s,t):
    if (10<s<45 and -19<t<8) or (-12<s<21 and -46<t<-14) or (30<s<51 and 6<t<22):
        return 2
    if -12<s<56 and -44<t<21:
        return 1
    return 0


def seam_plan():
    """Local cuts specify where we spend samples, independent of the camera."""
    events = {}
    assert len(SPALLS)==N_SPALLS and len(RECAST)==N_RECAST
    assert len(DRIFTS)==N_SAND and len(OVERFILLS)==N_TAR
    failures = corner_losses()
    assert len(failures)==N_CORNER_PATCHES
    for k,group in enumerate((SPALLS,OVERFILLS,DRIFTS)):
        for n,(axis,i,j,x,w,*extra) in enumerate(group):
            code = ('chip','tar','sand')[k]
            side = extra[0] if k==0 else 1
            if k==2 and n<N_RECESSED:
                code = 'trough'
            events.setdefault((axis,i,j),[]).append((code,x,w,side))
    for (i,j,corner),(reach_s,reach_t,depth,sand) in failures.items():
        hi_s = corner in (1,2)
        hi_t = corner in (2,3)
        for axis,a,b,reach,hi,inner in (
                ('s',i,j+hi_t,reach_s,hi_s,hi_t),
                ('t',i+hi_s,j,reach_t,hi_t,hi_s)):
            cut = ('corner',BAY if hi else 0.,reach,-1 if inner else 1)
            events.setdefault((axis,a,b),[]).append((*cut,depth,sand))
    return events


def joint_samples(key,events):
    """Identical centreline vertices on both half-joints, including z.
    Add closely spaced sections *only* in a patch of spall or packed sand.
    """
    mid_s,mid_t = station(key,BAY*.5)
    n = (1,6,14)[tier(mid_s,mid_t)]
    if 23<mid_s<46 and -18<mid_t<5:
        n = 21
    if -6<mid_s<8 and -41<mid_t<-30:
        n = 44
    if 30<mid_s<51 and 6<mid_t<22:
        n = 37
    at = [k*BAY/n for k in range(1,n)]
    for code,x,w,side,*_ in events:
        m = {'chip':18, 'corner':9}.get(code,13)
        at.extend(x+w*u/m for u in range(-m,m+1))
    keep = [0.]
    for u in sorted(at):
        if .10<u<BAY-.10 and u>keep[-1]+.004:
            keep.append(u)
    keep.append(BAY)
    return keep


def joint_profile(key,events,sign,x,h,width,rng,detail):
    """Cross-section from centre of sealant to intact concrete.
    Ring values = inset, elevation, entrained sand, rubbed edge.
    """
    s,t = station(key,x)
    rim = min(abs(s-S0),abs(s-S1),abs(t-T0),abs(t-T1))<.0001
    centre = 0. if rim else -.0014
    u = rng.uniform
    chip = extra = wash = settled = patch = 0.
    for code,pos,w,side,*params in events:
        f = (x-pos)/w
        if abs(f)>=1:
            continue
        shape = (1-f*f)**1.2
        if code=='chip' and side==sign:
            chip = shape**.5*u(.57,1.19)
        elif code=='tar':
            extra = shape*(.77+.21*sin(x*39.8))
        elif code=='corner' and side==sign:
            edge_loss,tint = params
            patch = edge_loss*(1.-abs(f))**1.25*u(.77,1.18)
            wash = max(wash,tint*shape)
        elif code in {'sand','trough'}:
            if code=='trough':
                settled = shape
            wash = max(wash,shape*u(.60,1.42))
    centre += .0028*extra-.00415*settled
    # Only the material and profile to either side use separate seeds.
    wide = width*u(.87,1.17)+extra*u(.011,.03)+chip*u(.006,.022)
    lower = h+u(-.0017,-.00062)-.0023*settled+.0021*extra-.0015*chip
    rise = u(.004,.011)+chip*u(.031,.074)
    sand = min(1.2,wash)
    # Trade wind runs along +s. Across t-joints the spill is on their +s lip.
    lee = sand if key[0]=='s' or sign>0 else sand*.22
    zbed = centre+.70*(lower-centre)+.0011*wash
    if detail<2:
        return ((0.,centre,sand,0.),(wide,lower,lee,1.),(wide+rise,h,0.,0.))
    # Shrinkage and blade chatter at the sides of the cut. The two sides
    # retain a common seat even where one arris has been broken out.
    phase = 1.34*key[1]+2.67*key[2]+sign
    wave = .5+.32*sin(3.1*x+phase)+.18*sin(12.6*x-phase)
    wide = wide*(.60+.80*wave)+.67*patch
    rise += .29*patch+.005*wave
    lower -= .062*patch+.0017*chip
    zbed -= .018*patch
    worn = 8<s<45 and -18<t<5
    band = (u(.112,.32) if worn else u(.023,.149))*(.42+wave)
    if key[0]=='t' and key[1]==OUTER_JOINT and t<base.EDGE_T:
        # A saw cut stains a narrow strip of cement. Broader smears occur
        # where the lip failed or bitumen was squeezed out of the joint.
        band = .025+.19*band
        band += .056*chip+.10*extra+.049*wash+.64*patch
    # Keep the mitre inside the first station of either edge.
    clearance = .83*max(.108,min(x,BAY-x))
    band += .054*chip+.091*extra+.48*patch+.036*wash
    band = min(band,max(.006,clearance-wide-rise))
    # Stain from hot pitch creeps into the ragged sides of little failures.
    scar = min(1.,.84*chip+12.2*patch+extra)
    return ((0.,centre,sand,0.),
            (wide*.64,zbed,sand,0.),
            (wide,lower,lee,.78,scar),
            (wide+rise*.49,h+(lower-h)*u(.16,.50)-.0024*chip,lee*.87,1.,scar),
            (wide+rise,h,lee*.64,.52+.48*wave,scar*.74),
            (wide+rise+band,h,0.,0.))


# --------------------------------------------------------------------------
# Inspection covers and plugged drill holes. The concrete actually stops at
# these openings. A dull recessed keyway can pick up the horizon on one lip.
SOCKETS = ((3.74,-34.30,.185,.046,2),(16.97,-13.54,.213,-.054,0))
PLUGS = ((9.11,2.66,.051),(13.29,2.65,.049),(16.36,2.63,.045),
         (20.82,-2.97,.044),(24.17,-2.95,.046),(30.19,-2.97,.052))


def mat(label, rgb, roughness=.68, metallic=0.):
    q = Shader(label,rgb,roughness,metallic)
    pock = q.noise(184.,2)
    q.set('Base Color',q.vec('MULTIPLY',rgb,q.mad(pock,.74,.63)))
    q.set('Roughness',q.mad(pock,.19,roughness-.095))
    q.bump(pock,.00028)
    return q.finish()


def fill_cutouts(mesh, boundary, holes, material=0):
    if not holes:
        mesh.face(boundary,material)
        return
    loops = [boundary]+[list(reversed(h)) for h in holes]
    indices = [i for loop in loops for i in loop]
    points = [[mesh.verts[i][:2] for i in loop] for loop in loops]
    for tri in tessellate_polygon(points):
        v = [indices[i] for i in tri]
        a,b,c = (mesh.verts[i] for i in v)
        if (b[0]-a[0])*(c[1]-a[1])<(c[0]-a[0])*(b[1]-a[1]):
            v.reverse()
        mesh.face(v,material)


def turn(x,y,ang,dx,dy):
    return x+dx*cos(ang)-dy*sin(ang),y+dx*sin(ang)+dy*cos(ang)


def rect(x,y,ang,rx,ry,r,nick=-1):
    # Roll the corners of the box. On the outer edge a break takes out the
    # fillet at one corner and runs into the grout bed.
    points = []
    for k,(i,j) in enumerate(((1,-1),(1,1),(-1,1),(-1,-1))):
        for u in range(5):
            if k==nick:
                da,db = ((.038,0),(.033,.008),(.018,.012),(.016,.024),(0,.031))[u]
                if i*j>0:
                    da,db = db,da
                px,py = i*(rx-da), j*(ry-db)
            else:
                a = (k-1+u/4)*pi/2
                px,py = i*(rx-r)+r*cos(a),j*(ry-r)+r*sin(a)
            points.append(turn(x,y,ang,px,py))
    return points


def circle(x,y,r,n):
    return [(x+r*cos(tau*i/n),y+r*sin(tau*i/n)) for i in range(n)]


def layer(mesh, points, z):
    return [mesh.vert((x,y,z)) for x,y in points]


def plug_cores(mesh, cuts):
    assert len(PLUGS)==N_CORES
    for x,dy,r in PLUGS:
        y = base.LANE_T+dy
        z = level_at(x,y)
        path = circle(x,y,r,22)
        cuts.append((x,y,path))
        a = layer(mesh,path,z)
        b = layer(mesh,circle(x,y,r-.003,22),z-.0011)
        c = layer(mesh,circle(x,y,r-.006,22),z-.00035)
        mesh.ring(a,b,0)
        mesh.ring(b,c,1)
        mesh.face(c,2)


def socket(mesh,cuts,parameters):
    x,y,d,ang,nick = parameters
    z = level_at(x,y)
    path = rect(x,y,ang,d,d,.023,nick)
    cuts.append((x,y,path))
    outer = layer(mesh,path,z)
    # Repacked mortar, cracked seal, rub on metal, then shadow at lid joint.
    for t,bevel,h,material in (
            (.031,.013,-.0012,1),(.035,.012,-.0016,0),
            (.038,.012,-.0014,8),(.051,.011, .00124,9),(.057,.009, .0008,4),
            (.059,.008,-.0012,8),(.064,.007,-.0041,0),
            (.065,.007,-.0022,0),(.067,.007, .0002,4)):
        inside = layer(mesh,rect(x,y,ang,d-t,d-t,bevel),z+h)
        mesh.ring(outer,inside,material)
        outer = inside
    holes = []
    for sign in (-1,1):
        a,b = turn(x,y,ang,0.,sign*(d-.103))
        top = layer(mesh,rect(a,b,ang,.027,.0095,.006),z+.0002)
        lip = layer(mesh,rect(a,b,ang,.024,.0065,.004),z-.0015)
        bed = layer(mesh,rect(a,b,ang,.023,.006,.004),z-.017)
        holes.append(top)
        mesh.ring(top,lip,4)
        mesh.ring(lip,bed,3)
        mesh.face(bed,0)
        for corner in (-1,1):
            a,b = turn(x,y,ang,corner*(d-.086),sign*(d-.086))
            top = layer(mesh,circle(a,b,.011,16),z+.0002)
            cut = layer(mesh,circle(a,b,.009,16),z-.0025)
            steel = layer(mesh,circle(a,b,.007,16),z-.0002)
            holes.append(top)
            mesh.ring(top,cut,0)
            mesh.ring(cut,steel,4)
            mesh.face(steel,3)
            mesh.face(layer(mesh,rect(a,b,ang+corner*.61,.0059,.00094,.00049),z),0)
    fill_cutouts(mesh,outer,holes,10)
    # Outer ribs are flattened and stripped of oxide where wheels run on them.
    rng = random.Random(SEED_RIBS+991*nick)
    u = rng.uniform
    for i in range(-3,4):
        for j in range(-2,3):
            a,b = turn(x,y,ang,i*.026,j*.022)
            yaw = ang+(.67 if (i+j)%2 else -.67)
            def diamond(r,w,h):
                return layer(mesh,[turn(a,b,yaw,k,l) for k,l in
                    ((r,0),(0,w),(-r,0),(0,-w))],z+h)
            foot = diamond(.0118,.0047,.00013)
            rubbed = max(.1,.32 + i*.139 + j*.054 + u(-.24,.24))
            top = diamond(.0094+.0016*rubbed,.0024+.0014*rubbed,.00199-.00058*rubbed)
            mesh.ring(foot,top,4 if rubbed>.415 else 3)
            mesh.face(top,9 if rubbed>.38 else 4)


# Small fittings below wheel level. Centres near older sockets deviate
# locally from the 7.5 m anchor pitch. Several sites were filled in.
ANCHORS = ((-1.93,-34.16), (13.21,-33.55), (-1.98,-25.84), (5.03,-25.92),
           (12.81,-25.90), (5.01,-18.41), (12.72,-18.23), (20.02,-18.46),
           (27.83,-18.37), (12.63,-10.83), (27.69,-10.89), (34.98,-10.93))
EARTH = (12.63,-10.83)
SLOTS = ((14.48,-29.85,3.32,-.018),(14.52,-19.67,3.65,.009))
INFILL = ((2.07,-31.32,1.46,.61,.049),(23.52,-11.25,1.74,.832,-.022))


def anchor_cup(mesh,cuts,x,y,rng):
    """Recessed iron mooring cup with a dropped link. Sand in low seats
    partly covers the shank. The rolled exposed lip takes the sky."""
    z = level_at(x,y)
    n = 28
    r = rng.uniform(.167,.202)
    path = circle(x,y,r,n)
    cuts.append((x,y,path))
    outer = layer(mesh,path,z)
    for inset,h,material in (
            (.027,-.0014,1),(.032,-.0023,0),(.035,.0006,3),
            (.047,.0012,4),(.062,.0009,3),(.065,-.0018,4),
            (.082,-.043,3),(.085,-.046,0)):
        inner = layer(mesh,circle(x,y,r-inset,n),z+h)
        mesh.ring(outer,inner,material)
        outer = inner
    mesh.face(outer,0)
    a = rng.uniform(-1.,1.)
    # Rusted staples pinned on the forward side. A few have been
    # replaced with smaller galvanised links. Ring stays below grade.
    R = (r-.072)*.716
    section = rng.uniform(.011,.016)
    rings = []
    for i in range(18):
        ang = i*tau/18
        row = []
        for j in range(6):
            phi = j*tau/6
            u = R+cos(phi)*section
            xx,yy = turn(x,y,a,u*cos(ang),u*sin(ang))
            row.append(mesh.vert((xx,yy,z-section-.0015+sin(phi)*section)))
        rings.append(row)
    for i,row in enumerate(rings):
        for j in range(6):
            mesh.face((rings[i-1][j-1],row[j-1],row[j],rings[i-1][j]),
                      4 if 1<j<=3 and i<13 else 3)
    px,py = turn(x,y,a,-R,0.)
    lo = layer(mesh,rect(px,py,a,.024,.022,.007),z-.045)
    hi = layer(mesh,rect(px,py,a,.019,.018,.004),z-.0005)
    mesh.ring(lo,hi,3)
    mesh.face(hi,4)
    if rng.random()<.46:
        floor = layer(mesh,circle(x,y,r-.071,n),z-rng.uniform(.014,.022))
        mesh.face(floor,5)


def gully(mesh,cuts,x,y,length,ang,rng):
    """Narrow iron storm slots. A change of key in the bars every casting,
    two shallow rebates in the concrete. No slot runs into a tyre patch."""
    z = level_at(x,y)
    w = .116
    path = rect(x,y,ang,w,length/2,.022)
    cuts.append((x,y,path))
    outer = layer(mesh,path,z)
    for inset,h,material in ((.017,-.0017,8),(.022,-.0024,0),(.026,.0003,3),
                             (.041,.0013,9),(.049,.0004,3),
                             (.052,-.003,4),(.055,-.094,3)):
        inner = layer(mesh,rect(x,y,ang,w-inset,length/2-inset,.01),z+h)
        mesh.ring(outer,inner,material)
        outer = inner
    mesh.face(outer,0)
    rungs = round(length/.078)
    step = (length-.116)/rungs
    for i in range(rungs):
        dx = (i+.5-rungs*.5)*step
        px,py = turn(x,y,ang,0.,dx)
        width = step*(.391 if i%9==8 else .217)
        # Chamfer only the leading lips. Crown worn down between deep ribs.
        h = z+rng.uniform(-.0012,.0003)
        last = None
        for d,depth in ((0.,-.051),(0.,-.0031),(.004,0.)):
            row = [mesh.vert((*turn(px,py,ang,x0,y0),h+depth))
                   for x0,y0 in ((-.068,-width+d),(.068,-width+d),
                                 (.068,width-d),(-.068,width-d))]
            if last:
                mesh.ring(last,row,4 if d else 3)
            last = row
        wear = rng.random()
        mesh.face(last,9 if wear<.50 else 8 if wear>.83 else 3)


def plug_material():
    q = Shader('Gravel in cold mix',(.133,.119,.106))
    uv = q.vec('MULTIPLY',q.xyz,(.42,.42,1.))
    grit = q.photo('acg_asphalt031','color',uv)
    stone = q.mad(grit,4.72,-.46,True)
    binder = q.mad(q.noise(4.8,3),3.8,q.mad(stone,.91,-1.88),True)
    worn = q.mul(stone,q.mad(binder,.77,.23))
    coat = q.mix(worn,(.055,.046,.041,1.),(.487,.386,.279,1.))
    chips = q.photo('concrete_floor_damaged_01','color',uv)
    q.set('Base Color',q.vec('MULTIPLY',coat,q.mad(chips,4.74,.756)))
    q.set('Roughness',q.mad(worn,.41,.327))
    q.bump(q.mad(grit,.8,worn),.0023)
    return q.finish()


def sawn_repair(mesh,cuts,x,y,width,height,ang,rng):
    """Saw-cut service trench. A little black primer creeps outside the
    straight cut. Its opposite side is feathered with old aggregate."""
    z = level_at(x,y)
    w,h = width/2,height/2
    corners = ((-w,-h),(w,-h),(w,h),(-w,h))
    paths = [[],[],[],[]]
    for k,(a,b) in enumerate(corners):
        c,d = corners[(k+1)%4]
        m = round(math.hypot(c-a,d-b)/.033)
        for i in range(m):
            f = i/m
            xx,yy = a+(c-a)*f,b+(d-b)*f
            # Cut tumbles out at one corner.
            nick = .089*max(0.,1.-math.hypot(xx-w,yy+h)*3.8)
            nick += .066*max(0.,1.-math.hypot(xx+w,yy-h)*5.1)
            broken = .5+.5*sin(18.*xx-31.*yy)
            offset = rng.uniform(-.022,.024)+nick+.03*broken
            q = rng.uniform(.012,.036)
            for path,inset in zip(paths,(offset,offset+q,offset+q+.012,offset+q+.029)):
                path.append(turn(x,y,ang,xx*(1.-inset/w),yy*(1.-inset/h)))
    cuts.append((x,y,paths[0]))
    outer = layer(mesh,paths[0],z)
    for path,depth,material in zip(paths[1:],(-.0026,-.0017,-.00044),(1,0,6)):
        inner = layer(mesh,path,z+depth)
        for k in range(len(outer)):
            fill = material
            if material==0 and rng.random()<.42:
                fill = rng.choice((1,6))
            mesh.face((outer[k-1],outer[k],inner[k],inner[k-1]),fill)
        outer = inner
    mesh.face(outer,6)


def old_iron(hist):
    r = np.random.default_rng(SEED_TRACKS+48)
    for x,y in ANCHORS:
        stroke(hist,OIL,(x+.057,y),.36,.39,.131,r.uniform(.21,.47),.71)
        for n in range(6):
            p = x+r.normal(.19,.091),y+r.normal(0.,.12)
            stroke(hist,OIL,p,r.uniform(.021,.057),r.uniform(.07,.29),.03,r.uniform(.12,.46),.65)
    for x,y,d,a,nick in SOCKETS:
        # Disturbed dust outside the nick in the grout bed, then a short
        # run of rust from the keyway. Only on the lip away from the wind.
        for k in range(14):
            p = turn(x,y,a,r.uniform(.14,.37),r.normal(.045,.082))
            stroke(hist,OIL,p,r.uniform(.011,.049),r.uniform(.023,.091),a,
                   r.uniform(.075,.284),.83)
    for x,y,l,a in SLOTS:
        for off in (-.29,.03,.388):
            p = turn(x,y,a,.202,l*off)
            stroke(hist,OIL,p,.093,.38,a+r.uniform(-.12,.17),.46,.92)
        for i in range(21):
            p = turn(x,y,a,.119,r.uniform(-l*.47,l*.47))
            stroke(hist,OIL,p,r.uniform(.046,.12),r.uniform(.11,.41),a,r.uniform(.13,.37),.76)
    # Brush-out of the prime at each cold repair. A short messy swipe
    # and drips outside the saw line on the end where the pot was lifted.
    for x,y,w,h,a in INFILL:
        for i in range(4):
            side = (-1,1)[i%2]
            p = turn(x,y,a,-.25*w,side*.48*h)
            stroke(hist,OIL,p,r.uniform(.061,.116),r.uniform(.22,.49),a,.52,.79)
            for _ in range(17):
                dx = r.normal(-.42*w,.144)
                dy = r.normal(side*.37*h,.093)
                p = turn(x,y,a,dx,dy)
                v = r.uniform(.011,.051)
                stroke(hist,OIL,p,v,v*r.uniform(.65,2.93),a+r.normal(.0,.46),
                       r.uniform(.24,.91),.54)


def earth_mark(mesh):
    # A rubbed ochre ring around the one bonding point by the service line.
    x,y = EARTH
    z = level_at(x,y)+.00031
    prev = None
    rng = random.Random(SEED_COAT+7)
    for k in range(98):
        a = tau*k/97.
        start = .32+rng.uniform(.00,.024)
        end = .402+rng.uniform(-.028,0.)
        row = [mesh.vert((x+cos(a)*r,y+sin(a)*r,z)) for r in (start,end)]
        if prev and k not in (6,12,13,20,21,22,23,24,47,48,49,51,52,53,59,60,63,72,88,89,93):
            mesh.face((prev[0],prev[1],row[1],row[0]),7)
        prev = row


def fixtures(context):
    cuts = []
    materials = (mat('Recesses',(.041,.037,.034),.79),
                 mat('Repair bed',(.193,.165,.142),.785),
                 mat('Core plugs',(.308,.30,.28),.71),
                 mat('Oxide on cast iron',(.131,.114,.100),.523,.30),
                 mat('Worn ribs',(.46,.429,.396),.288,.54),
                 mat('Sand under link',(.314,.235,.153),.82),
                 plug_material(),
                 mat('Bonding marker',(.654,.382,.073),.53),
                 mat('Iron bloom',(.234,.108,.055),.635,.21),
                 mat('Worn tread edges',(.523,.488,.46),.207,.52),
                 mat('Rubbed casting',(.192,.186,.169),.416,.27))
    mesh = Mesh('Recessed inspection fittings',*materials)
    assert len(SOCKETS)==N_SOCKETS and sum(s[-1]>=0 for s in SOCKETS)==N_NICKS
    for spec in SOCKETS:
        socket(mesh,cuts,spec)
    plug_cores(mesh,cuts)
    rng = random.Random(SEED_RIBS+50)
    for pos in ANCHORS:
        anchor_cup(mesh,cuts,*pos,rng)
    for spec in SLOTS:
        gully(mesh,cuts,*spec,rng)
    for spec in INFILL:
        sawn_repair(mesh,cuts,*spec,rng)
    earth_mark(mesh)
    mesh.finish(context)
    result = {}
    for x,y,path in cuts:
        ij = floor((x-GX)/BAY), floor((y-GY)/BAY)
        result.setdefault(ij,[]).append(path)
    return result


def drift_at_cut(key,x):
    """Signed sideways wander of the blade. One path for both half-joints,
    feathered at the mitres. Preserve the exact outer footprint."""
    s,t = station(key,x)
    if not (-10<s<49 and -41<t<7):
        return 0.
    axis,i,j = key
    a = 4.59*i-7.33*j+(0.55 if axis=='s' else 0.)
    wave = .010*sin(2.63*x+a)+.0047*cos(6.11*x+3.5*a)+.0021*sin(18.43*x-a)
    return wave*min(1.,x*4.,(BAY-x)*4.)


def slab(mesh,i,j,plan,cuts):
    a,b = grid(i,j)
    s,t = a+BAY/2,b+BAY/2
    h = level(i,j)
    rng = random.Random(SEED_POURS+109*i+j)
    u = rng.uniform
    detail = tier(s,t)
    tint,w = u(.917,1.074),u(-.033,.033)
    if -45<t<10 and -10<s<54:
        tint = 1.+1.59*(tint-.995)
        w *= 2.36
    mix = RECAST.get((i,j),REPAIRED.get((i,j),(tint+w,tint,tint-w)))
    offset,offset2 = u(-5,5),u(-5,5)
    ang = rng.randrange(4)*pi/2+u(-.16,.16)
    ca,sa = cos(ang)/u(2.88,3.21),sin(ang)/u(2.88,3.21)
    cb,sb = cos(ang+.82)/1.92,sin(ang+.82)/1.92
    rings = [[] for _ in range(6 if detail==2 else 3)]
    sides = (('s',i,j),('t',i+1,j),('s',i,j+1),('t',i,j))
    for side,key in enumerate(sides):
        events = plan.get(key,())
        wide = u(.010,.016) if detail==2 else u(.007,.014)
        sign = (1,-1,-1,1)[side]
        at = joint_samples(key,events)
        for k,x in enumerate(at[:-1] if side<2 else at[:0:-1]):
            profile = joint_profile(key,events,sign,x,h,wide,rng,detail)
            bend = drift_at_cut(key,x) if k else 0.
            shift = bend*sign
            for r,(d,z,quartz,edge,*scar) in enumerate(profile):
                d += shift
                # Mitred corner. Deform only the normal of the intermediate samples.
                dx = (x,BAY-d,x,d)[side]
                dy = (d,x,BAY-d,x)[side]
                if not k:
                    dx = (d,BAY-d,BAY-d,d)[side]
                    dy = (d,d,BAY-d,BAY-d)[side]
                idx = mesh.vert((a+dx,b+dy,z),mix,
                                (ca*dx-sa*dy+offset,sa*dx+ca*dy+offset2,0.),
                                (cb*dx-sb*dy+offset2,sb*dx+cb*dy+offset,0.),
                                quartz,edge,scar[0] if scar else 0.)
                rings[r].append(idx)
    for k in range(len(rings)-1):
        mesh.ring(rings[k],rings[k+1],int(k<(2 if detail==2 else 1)))
    holes = []
    for path in cuts:
        keys = []
        for x,y in path:
            dx,dy = x-a,y-b
            keys.append(mesh.vert((x,y,h),mix,
                        (ca*dx-sa*dy+offset,sa*dx+ca*dy+offset2,0.),
                        (cb*dx-sb*dy+offset2,sb*dx+cb*dy+offset,0.),0.,0.,0.))
        holes.append(keys)
    fill_cutouts(mesh,rings[-1],holes)


def pave(context):
    concrete,tar = cement(traffic(context)),mastic()
    names = ('Batch','Stone','Fines','Quartz','Edge','Stain')
    cuts = fixtures(context)
    plan = seam_plan()
    mesh = Mesh('West hardstand',concrete,tar,attributes=names)
    for i in range(I0,I0+NS):
        for j in range(J0,J0+NT):
            slab(mesh,i,j,plan,cuts.get((i,j),()))
    slab_batch = mesh.finish(context)
    slab_batch[PREFIX+'bays'] = NS*NT
    slab_batch[PREFIX+'pitch_m'] = BAY
    # Solid return around the edge of the paving. No second floor under FIELD.
    rim = Mesh('Perimeter',Shader('Cut section',(.205,.187,.168)).finish())
    corners = ((S0,T0),(S1,T0),(S1,T1),(S0,T1))
    outline = [[rim.vert((s,t,z)) for s,t in corners] for z in (-.305,0.)]
    rim.ring(*outline)
    rim.finish(context)
    return surface_query(mesh)


# --------------------------------------------------------------------------
# All debris is bound into the slab or retained in the dressing. Query the
# actual triangles so even a grain in the lowest seal isn't hanging in air.
def surface_query(mesh):
    tree = BVHTree.FromPolygons(mesh.verts,mesh.faces)
    def surface(s,t):
        point = tree.ray_cast((s,t,.03),(0.,0.,-1.),.08)[0]
        return point.z if point is not None else level_at(s,t)
    return surface


def pebble(mesh, surface, rng, s,t, radius, depth, material):
    z = surface(s,t)
    # Angular, abraded crown with buried foot. No chip has a lower silhouette.
    u = rng.uniform
    n = rng.randint(5,8)
    a = u(0,tau)
    aspect = u(.57,1.07)
    yaw = u(0,tau)
    lobes = []
    for i in range(n):
        theta = a+(i+u(-.172,.17))*tau/n
        r = radius*u(.68,1.27)
        lobes.append((cos(theta)*r,sin(theta)*r*aspect))
    layers = []
    for scale,h in ((1.03,-depth-.0014),(.91,depth*.48),(.56,depth)):
        layer = []
        for x,y in lobes:
            px,py = turn(s,t,yaw,x*scale,y*scale)
            layer.append(mesh.vert((px,py,z+h+u(-.15,.15)*depth)))
        layers.append(layer)
    mesh.ring(layers[0],layers[1],material)
    mesh.ring(layers[1],layers[2],material)
    peak = mesh.vert((s,t,z+depth*1.062))
    for i in range(n):
        mesh.face((layers[2][i-1],layers[2][i],peak),material)


def broken_stone(context,surface):
    mesh = Mesh('Aggregate in chipped edges',
                mat('Pale spar',(.467,.37,.288),.6),
                mat('Porphyry',(.28,.17,.152),.63),
                mat('Lava fragment',(.117,.106,.101),.64),
                mat('Quartzite',(.331,.26,.221),.54))
    rng = random.Random(SEED_STONE)
    u = rng.uniform
    assert sum(N_STONE_PATCH)==N_CHIPS and len(N_STONE_PATCH)==len(SPALLS)
    for defect, count in zip(SPALLS,N_STONE_PATCH):
        axis,a,b,c,w,sign = defect
        for _ in range(count):
            s,t = station((axis,a,b),c+u(-w*.88,w*.85),u(.017,.048)*sign)
            pebble(mesh,surface,rng,s,t,u(.0034,.0115),u(.00045,.0024),rng.randrange(4))
    mesh.finish(context)


def lee_grit(context,surface):
    rng = random.Random(SEED_GRIT)
    u = rng.uniform
    mesh = Mesh('Sand in the lee',
                mat('Ochre grit',(.299,.202,.134),.81),
                mat('Bleached grit',(.665,.544,.389),.63),
                mat('Volcanic dust',(.167,.131,.107),.73))
    grains = 0
    for axis,i,j,c,w in DRIFTS:
        count = rng.randint(*GRIT_PER_DRIFT)
        grains += count
        for _ in range(count):
            u0 = rng.triangular(c-w,c+w,c)
            d = rng.triangular(-.009,.039,.004)
            if axis=='s' and rng.random()<.44:
                d *= -1.
            s,t = station((axis,i,j),u0,d)
            # Larger coagulated pockets retain the shape of the trowel.
            r = u(.00116,.00483)
            if d>.018:
                r *= 1.37
            pebble(mesh,surface,rng,s,t,r,r*u(.24,.62),rng.randrange(3))
    mesh.finish(context)[PREFIX+'grains'] = grains


FRACTURES = (
    # x, y near sawcut, reach inward (ds,dt) and half-width at root
    (GX-.026, GY-7*BAY-1.462, -1.074,.328,.00146),
    (GX+.023, GY-7*BAY+2.18,   .645,-.53,.00115),
    (GX+7.06, GY-6*BAY+.023,   .265,1.06,.00198),
    (GX+2.48, GY-5*BAY-.026,  -.519,-1.57,.00127),
    (GX+7*BAY-.018, GY+3*BAY+.083, -.548,1.03,.00238))


def cracks(context,surface):
    assert len(FRACTURES)==N_CRACKS
    rng = random.Random(SEED_CRACKS)
    u = rng.uniform
    mesh = Mesh('Stopped hairlines',mat('Shadow of a fissure',(.061,.052,.044),.856),
                mat('Fines in split',(.122,.102,.087),.81),
                mat('Weathered edges',(.156,.137,.114),.76))
    def branch(x,y,dx,dy,w,n,split):
        length = math.hypot(dx,dy)
        ux,uy = dx/length,dy/length
        fingers = []
        last = None
        bend,omega = u(0.,tau),u(5.2,9.1)
        for k in range(n+1):
            f = k/n
            d = length*(.049*sin(f*omega+bend)*sin(f*pi)+.0065*u(-1,1)
                        +.0063*sin(f*omega*4.7+bend)+.0041*sin(f*72.3-bend))
            px,py = x+dx*f-uy*d, y+dy*f+ux*d
            r = w*max(.038,1.-f**1.63)*u(.46,1.31)
            if y < -34.:
                r *= .88
            a,b = px+uy*r,py-ux*r
            c,g = px-uy*r,py+ux*r
            # A near-flush dark cut following the skin of the concrete.
            here = (mesh.vert((a,b,surface(a,b)+.00008)),
                    mesh.vert((c,g,surface(c,g)+.00008)))
            # Powder works sideways into the broken paste, with a ragged,
            # almost imperceptible shoulder that shrinks with the crack.
            if split:
                d1,d2 = r*u(1.8,6.2),r*u(2.1,5.)
                aa,bb = px+uy*d1,py-ux*d1
                cc,dd = px-uy*d2,py+ux*d2
                here += (mesh.vert((aa,bb,surface(aa,bb)+.000047)),
                         mesh.vert((cc,dd,surface(cc,dd)+.000053)))
            if last:
                mesh.face((last[0],here[0],here[1],last[1]),int(rng.random()<.26))
                if split:
                    mesh.face((last[2],here[2],here[0],last[0]),2)
                    mesh.face((last[1],here[1],here[3],last[3]),2)
            last = here
            if split and k in (n//5,n//2,2*n//3):
                t = u(.39,1.12)*rng.choice((-1,1))
                step = u(.11,.285)*length
                fingers.append((px,py,step*(ux*cos(t)-uy*sin(t)),
                                step*(ux*sin(t)+uy*cos(t)),r*.57,19 if n>30 else 10,False))
        for finger in fingers:
            branch(*finger)
    for x,y,dx,dy,r in FRACTURES:
        branch(x,y,dx,dy,r,77,True)
    # Further short splits run into sealed joints. Their very edges are
    # broken down to a darker bed, except on the cooler replacement panels.
    splits = (
        (-1,-7,2.06, 1.02,.73),(-1,-7,3.57,-.42,-.64),
        (0,-7,3.84, .61,.71),(1,-7,2.29,-.61,1.25),
        (1,-6,.72, .66,-.56),(2,-6,1.12,-.93,1.04),
        (0,-6,1.51, -.43,-.74),(0,-6,3.10,.27,1.28),
        (0,-6,3.18, -.54,.68),(0,-6,2.74,-.29,.25),
        (-1,-6,.89, .38,-.62),(-1,-6,2.61,-.73,.96),
        (2,-5,1.38, .92,1.21),(0,-5,1.59,-.61,.94),
        (1,-5,2.52, -.67,1.05),(4,-5,1.39,.57,.41),
        (0,-4,1.23, .22,-.35),(0,-4,1.20,.49,.75),
        (3,-4,3.83, -.76,1.32),(5,-4,.76,.31,.46),
        (0,-3,3.72, .97,.46),(3,-3,.87,.61,.85),
        (6,-3,2.48, -.61,-1.36),(2,-2,1.09,.86,-.92))
    for i,j,d,dx,dy in splits:
        x,y = grid(i,j)
        width = u(.00164,.00287)
        branch(x+d,y+math.copysign(.022,dy),dx,dy,width,29,True)
    ink = mesh.finish(context)
    ink[PREFIX+'splits'] = len(splits)+N_CRACKS
    ink.visible_shadow = False

# --------------------------------------------------------------------------
# A few grains spill from the shallow windward bank and skip across the
# apron. Keep this below 18 mm. LIFE has the airborne dust above the gear.
# Time in local frames, travel in metres. One gust reaches the next cut
# 13 frames later. Only the finer head of a drift starts to move.
SALTS = (
    # drift index, time, lead run, duration, grains, spread along bank
    (2,  27, 1.46, 35, 362, .092),
    (7,  40, 1.16, 23, 183, .076),
    (17, 81,  .89, 26, 236, .068))


def windblown_sand(context,surface):
    def grains(name,col):
        # Thin shell and salt scatter the sky through their shadowed side.
        q = Shader(name,col,.57)
        q.set('Sheen Weight',.56)
        q.set('Sheen Roughness',.41)
        thru = q.node('BsdfTranslucent',(*col,1.))
        mix = q.node('MixShader',.46,q.bs.outputs[0],thru.outputs[0])
        output = next(n for n in q.tree.nodes if n.type=='OUTPUT_MATERIAL')
        q.plug(output.inputs['Surface'],mix.outputs[0])
        return q.finish()
    ivory = grains('Loose shell sand',(.743,.552,.354))
    burnt = grains('Dry ochre sand',(.631,.392,.229))
    pale = grains('Salt crystals',(.829,.81,.687))
    rng = np.random.default_rng(SEED_GRIT+210)
    # Irregular elongated fragments, not billboards.
    template = np.array(((0.,0.,-.59),(-1.34,.03,.07),(.24,-.91,-.09),
                         (1.09,.06,.11),(-.21,.88,.06),(.08,-.19,.72)))
    wind = np.array(base.WIND[:2])
    for index,(d,first,run,duration,n,width) in enumerate(SALTS):
        axis,i,j,c,w = DRIFTS[d]
        assert axis=='t'
        name = 'Wind in cut %d'%(index+1)
        mesh = Mesh(name,ivory,burnt,pale)
        source = np.array(station((axis,i,j),c,.018))
        parcel = rng.choice(3,n,p=(.59,.27,.14))
        along = rng.normal(np.take([0.,-1.77,.93],parcel),
                           np.take([.43,.37,1.18],parcel))*width
        origin = source+np.stack((rng.normal(.0,.01,n),along),axis=1)
        size = .0018+.00274*rng.random(n)**1.28
        phase = rng.random(n)
        delay = np.clip((parcel*3.7+abs(along)*9.+rng.normal(0.,1.76,n)),-4.,17.)
        length = run*np.clip(rng.normal(.91,.24,n)-.08*parcel,.27,1.33)
        drift = rng.normal(.0,.043,n)-.03*parcel
        period = duration*np.clip(rng.normal(1.,.106,n),.71,1.28)
        # A free ballistic hop 4 to 12 mm high lasts 1.4 to 2.4 frames.
        height = rng.uniform(.0042,.0112,n)
        seconds = 2.*np.sqrt(2.*height/9.81)
        shape = template[None,:,:]*rng.uniform(.81,1.06,(n,1,3))*size[:,None,None]
        # A fragment raises a short wake of finer powder during each skip.
        # Expand it downwind in proportion to the grain's speed and lift.
        wake = np.zeros_like(shape)
        wake[:,1,0] = -size*6.7
        wake[:,3,0] = size*2.46
        wake[:,2,1] = -size*.83
        wake[:,4,1] = size*.83
        def at(f):
            age = f-first-delay
            prop = np.clip(age/period,0.,1.)
            u = ease(prop)
            pulse = np.sin(pi*prop)
            arc = np.mod(age/(base.FPS*seconds)+phase,1.)
            loft = pulse*height*4.*arc*(1.-arc)
            xy = origin+(length*u)[:,None]*wind
            xy[:,1] += drift*u+.011*np.sin(phase*tau+prop*9.16)*pulse
            z = np.array([surface(s,t) for s,t in xy])+.24*size+loft
            return (np.column_stack((xy,z))[:,None,:]+shape+wake*pulse[:,None,None]).reshape((-1,3))
        start,end = first-5,first+math.ceil(1.28*duration)+18
        mesh.verts = at(start).tolist()
        for number,m in enumerate(rng.choice(3,n,p=(.49,.34,.17))):
            v = number*6
            for k in range(4):
                a,b = v+k+1,v+(k+1)%4+1
                mesh.face((v,b,a),m)
                mesh.face((v+5,a,b),m)
        grain = mesh.finish(context)
        for flag in ('shadow','diffuse','glossy','transmission','volume_scatter'):
            setattr(grain,'visible_'+flag,False)
        # Absolute shape keys are deterministic with auto-run disabled.
        for f in range(start,end+1):
            key = grain.shape_key_add(name=PREFIX+'Wind %03d'%f,from_mix=False)
            key.data.foreach_set('co',at(f).astype(np.float32).ravel())
            key.interpolation = 'KEY_LINEAR'
        keys = grain.data.shape_keys
        keys.name = grain.name+' Positions'
        keys.use_relative = False
        for f,k in ((start,0),(end,-1)):
            keys.eval_time = keys.key_blocks[k].frame
            keys.keyframe_insert(data_path='eval_time',frame=f)
        action = keys.animation_data.action
        action.name = grain.name+' Travel'
        for curve in action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = 'LINEAR'


def build():
    context = base.package('APRON')
    surface = pave(context)
    cracks(context,surface)
    broken_stone(context,surface)
    lee_grit(context,surface)
    windblown_sand(context,surface)
