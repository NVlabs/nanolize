"""LIFE · the last two fans at Tranquility Base.

Launch builds one packed record of emission angle versus launch time.
Sheet adds that information to a private copy of the inherited shader.
It uses the original Sheet object, trajectory, Skim attribute, Density,
Travel and Clearance, with a zero weight on all refinements at J1.
Look in B.ob(B.DUST).active_material for the extended graph.

The two resolutions in the atlas separate the broad surges in S1 and
the fine lanes at the end. Tune NEAR_FANS / RIMS for S3, CLUSTERS /
OPENINGS for S4. Directions run northwards from west. Add LOW_OFFSET
to pick a bin in the lower stream. At frame J and radius r the launch
coordinate is (353-J)*58/24 + 0.5 + r*58/v.

Packets are sparse, resolved concentrations at different heights in both
streams. Each has a crossing event, velocity and free trajectory in
Geometry Nodes. All animation is on registered J actions.
"""
import math
import bpy
import numpy as np
import base as B
import shared

SEED = 201716
TRAIL_SEEDS = (SEED+11, SEED+12)
BUNDLE_SIZES = (1,2,2,3,4,6)
TRAINS_PER_FAN = 13
TRAINS_PER_CLUSTER = 24
TRAINS_PER_LEADER = 19
TRAINS_PER_SURGE = 12
APPROACH_COUNTS = (430,1650,2600)
# The low tail of the fast fraction is in better focus than the main
# sheet. These wisps break up the broad bright lanes over the marker.
# J of peak crossing, azimuth from west, elevation, radius, span in
# frames, change of azimuth per frame, members at peak, opacity scale.
# The velocities are radial. Successive releases come from different
# parts of the annulus. Nothing drifts sideways once released.
CROSSINGS = (
    (340, 9.14,1.62,17.12,2.5, .076, 9,.76),
    (342, 9.58,1.76,16.98,2.9,-.124,16,.84),
    (345, 9.46,1.51,17.06,3.5, .104,13,.64),
    (348, 8.87,1.97,16.94,2.0,-.093, 8,.93),
    (349, 9.91,1.39,17.18,2.2,-.185,10,.82),
    (352, 8.87,1.67,17.11,3.6, .088,18,.88),
    (353, 9.78,1.46,17.026,2.7,-.099,26,1.10),
    (354, 9.25,1.84,16.91,2.2, .199, 9,.76),
    (357, 9.14,1.60,17.06,2.8,-.115,12,.75),
    (360, 9.53,1.71,16.93,2.2, .142,16,.94))
# Coarser grains skim both sides of the rock, a weaker group on the north.
GRAZES = (
    (341, 9.81,.90,17.86,3.1, .123,10,.70),
    (347,10.09,.84,18.06,2.3,-.188, 9,.82),
    (350,11.88,.91,17.62,2.9, .087, 8,.59),
    (353, 9.87,.96,17.91,2.4, .134,14,.72),
    (356, 9.71,.74,17.99,3.0,-.079, 7,.56),
    (360,11.98,.98,17.84,2.6, .183,10,.62),
    (362, 9.76,.93,18.03,2.3,-.185,17,.95),
    (364, 9.98,.86,18.38,2.6, .111,12,.59))
# Short packets arrive as a loose leading head and a few thin strays.
# Widths are of the packet, hundreds of individual fines, not one grain.
SPUR_SECTION = ((-.65,.07,0.),(.06,1.,1.),(.42,.22,0.))
QUICK_SECTION = ((-.56,.06,0.),(-.13,.94,.87),(.19,.79,1.),(.59,.14,0.))
TRAIL_SECTION = ((-.55,.22,0.), (-.20,.95,.73), (.115,1.,1.), (.362,.79,.81), (.52,.27,0.))
LEFT_MARGIN = 5.0                     # room at the back of the launch record

# Intermittent trains per frame, inside each of the two surveyed fans.
NORTH_TRAINS = ((51,70,6),(70,81,9),(81,103,6))
WEST_TRAINS = ((8,10.5,17),(10.5,12.6,12),(12.6,14.9,6))
W, CLOSE_H, WIDE_H = 6144, 1024, 288
H = CLOSE_H + WIDE_H
FAR_INTERVAL = 2.75
MICRO = 9325
HIGH_BURSTS = 23
SKIRT_PACKETS = (280,1580,4150,690)
# Crossing and separation in the long view. Launch times expressed as
# distances to the last packet at the instant of release.
WIDE_SURGES = ((-18,698,2.35,26,.83),(-7,634,1.65,23,.74),(4,655,3.2,24,.63),
          (11,592,.96,23,.55),(-11.8,457,1.62,24,.78),(21.5,422,2.7,20,.88),
          (7.6,395,2.5,22,.98),(14.9,381,1.4,19,.8),(-21,384,1.85,25,.99))
# The first two sightlines straddle the fracture during the decision
# call and as the shadow crosses its shoulders in the window.
WIDE_HOLES = ((-2.4,621,2.61,21),(-2.15,475,2.59,17),(-1.26,366,2.68,23),
              (-9.7,716,7.4,18),(17,465,4.5,23),(-2.1,758,3.1,21))
# t > 300: no cutoff yet. The spare rough-edge channel stores the gaps
# in emission between broad groups, before they ever reach the rocks.
INTERVALS = ((-2.53,621,1.87,22,.85),(1.15,634,2.1,14,.54),
             (-2.15,473,2.18,17,.98),(-1.3,364,1.77,22,.90),
             (-2.2,767,2.4,16,.65),(-1.94,548,1.75,10,.65),
             (9.5,672,3.5,26,.35),(19.,601,4.9,15,.51),
             (-15.3,438,3.6,23,.44),(-7.7,536,2.96,18,.49),
             (-18.5,780,5.55,14,.51),(15.23,416,3.2,16,.48))
LENGTH = 256.0                         # launch interval in 58 m/s metres
PATCH_RADIUS = 9.
PATCH_SIZE = 384
SUN_Y, SUN_Z = (d/B.LM_SUN[0] for d in B.LM_SUN[1:])
BEAM_HALF_WIDTH, BEAM_HALF_HEIGHT = .043, .073
SPEED_RATIO = .69                      # matches FLOW_Core, 40.02 m/s
FINGER = 1.047                         # leading edge of the size distribution
# Oversample the two sectors viewed in close-up. Degrees from west to north.
ARCS = ((-42,132,.25), (4,20,.43), (45,100,.19), (65,87,.13))
LOW_OFFSET = 3.0                       # independent emission from the two layers

# (azimuth bin, launch coordinate, angular sigma, along sigma, peak).
# Last material emitted under thrust has launch coordinate 0.5.
NEAR_FANS = ((73,152,5.5,20,.38),(90.3,97,6.2,18,.87),(76,45,5.5,22,.78))
RIMS = ((79.4,189,1.03,9,.76),(91.8,185,2.2,11,.87),(84.6,128,1.36,11,.63),
        (73.3,92,1.71,9,.96),(85.5,69,1.24,12,.73),(70.8,48,1.19,8.6,.73))
CHANNELS = ((8.0,16,.085,11), (8.47,34,.055,15), (9.13,11,.11,7),
            (12.3,38,.20,18), (14.8,18,.08,12), (68.5,125,1.1,49),
            (79.55,84,.38,62), (84.8,73,1.2,37))
CLUSTERS = ((7.72,41,.17,6,.56), (8.27,34,.095,5,.7), (9.24,28,.23,8,.65),
            (7.86,21,.14,5,.68), (8.52,17.4,.085,3.8,.68), (8.19,8,.20,3.7,.68),
            (8.74,2.4,.18,2.6,.62), (12.24,31,.20,8,.76), (14.84,8,.46,5,.71),
            (12.6,1.6,.35,4,.95), (73,152,1.55,14,.47), (86,99,2,13,.72),
            (80.25,61,.88,10,.56))
LEADERS = ((8.1,42,.13,5,.70), (8.44,16.6,.072,3.5,.93),
           (9.12,5.6,.15,4,.74), (12.55,3.4,.25,4,.9), (76.5,134,1.18,14,.36))
OPENINGS = ((8.35,37,.6,2.1),(8.57,24,.46,3.4),(8.39,11.8,.5,2.2),(8.45,5.1,.23,1.65))
DROPOUTS = ((81,161,2.9,6),(79.2,93,3.25,11),(80.45,74,5.4,8))
CRESTS = ((7.94,30,.16,3.6), (8.65,18,.12,2.8), (12.65,3.2,.29,2.4))


def _u(deg):
    return sum(w*np.clip((deg-a)/(b-a),0,1) for a,b,w in ARCS)


class Launch:
    """Draw radial trains in launch coordinates. No oscillation or tile repeat."""
    def __init__(self):
        self.rng = np.random.default_rng(SEED)
        deg = np.linspace(ARCS[0][0], ARCS[0][1], 40000)
        self.x = np.interp((np.arange(W)+.5)/W, _u(deg), deg).astype('f')
        self.t = np.concatenate(((np.arange(CLOSE_H,dtype='f')+.5)*LENGTH/CLOSE_H,
                                 (np.arange(WIDE_H,dtype='f')+.5)*FAR_INTERVAL+LENGTH))[:,None]-LEFT_MARGIN

    def patch(self, dst, a, t, width, length, strength):
        # Taper both ends, little cross-stream diffusion, no curl.
        x1,x2 = np.searchsorted(self.x,(a-3*width,a+3*width))
        y1,y2 = np.searchsorted(self.t[:,0],(t-3*length,t+3*length))
        g = np.exp(-.5*((self.x[x1:x2]-a)/width)**2)
        p = np.exp(-.5*((self.t[y1:y2]-t)/length)**2)
        dst[y1:y2,x1:x2] += strength*g*p

    def trains(self, dst, groups, count):
        u = self.rng.uniform
        for a,t,w,l,h in groups:
            self.patch(dst,a,t,w,l,h*.34)
            for j in range(count):
                cross = self.rng.normal()
                width = w*u(.023,.17)
                self.patch(dst, a+w*cross, t+l*u(-1,1),width,
                           l*u(.3,1.4),h*u(.11,.59)*math.exp(-.33*cross*cross))

    def scatter(self, dst, region, count, widths, lengths, strength):
        u = self.rng.uniform
        a,b,end = region
        for j in range(count):
            self.patch(dst,u(a,b),u(-4,end),u(*widths),u(*lengths),strength*u(.16,1.))

    def approach(self,veil,comb):
        # Aperture of the two engine-side lobes, seen down-Sun. Broader
        # lanes over the field than the finely resolved comb at the end.
        u=self.rng.uniform
        for count,band,w,h in ((APPROACH_COUNTS[0],veil,(.9,3.5),(.15,.65)),
                               (APPROACH_COUNTS[1],veil,(.13,.76),(.10,.24)),
                               (APPROACH_COUNTS[2],comb,(.10,.67),(.10,.47))):
            for j in range(count):
                self.patch(band, u(-37,44),u(302,988),u(*w),u(4.8,24),u(*h))
        self.trains(veil,WIDE_SURGES,TRAINS_PER_SURGE)
        for a,t,w,l in WIDE_HOLES:
            self.patch(veil,a,t,w,l,-1.22)
        np.maximum(veil,0.,out=veil)

    def lapses(self, veil, comb, gaps):
        """Break long ridges apart in *launch time*. Even a very short
        coherent burst travels in a straight line all the way to impact.
        The denser streaks are quite narrow, with wider diffuse wings.
        """
        # Thinner ground stratum at the two edges of the split. More
        # short isolated streaks on the dark south side than the lit north.
        cut = np.searchsorted(self.t[:,0],72.)
        banks=np.clip(np.minimum(self.x-10.8,16.2-self.x)/.96,0.,1.)
        veil[:cut]*=1.-.45*banks
        comb[:cut]*=1.-.33*banks
        south = ((12.43,52.,.09,3.8,.65),(12.97,46.,.143,2.9,.69),
                 (12.35,36.,.13,2.1,.57),(12.59,28.,.065,2.3,.71),
                 (12.78,21.,.11,3.6,.68),(12.35,15.,.09,3.2,.65),
                 (12.91,10.,.053,2.8,.76),(12.59,3.,.11,2.3,.79))
        self.trains(comb,south,8)
        self.scatter(gaps,(11.6,15.4,67.),330,(.025,.119),(.52,1.86),1.00)
        # North dish. Adjacent paths leave the eroding annulus a few
        # milliseconds apart. The dark cuts divide even the brightest
        # skim, without inventing wind or scattering in flight.
        self.scatter(gaps,(55.,98.,201.),1680,(.083,.74),(.39,1.1),.78)
        self.scatter(gaps,(54.,98.,207.),1190,(.115,.65),(.46,2.1),.56)
        self.scatter(comb,(54.,98.,205.),2710,(.03,.132),(.33,.96),.52)
        self.trains(comb,((86.2,114.,.91,4.6,.69),(82.3,116.,1.34,2.1,.42),
                          (91.,93.,.89,3.7,.72),(87.25,161.,.68,4.6,.78),
                          (88.4,178.,1.41,4.5,.76),(90.5,56.,1.46,3.3,.76)),13)

    def channels(self):
        # Channel R carries mass, G the small fast fraction, B the signed
        # raggedness of the back of the fan. Widths vary over three decades.
        veil, comb, offset = np.zeros((3,H,W),'f')
        for sector,s in [((3,21,71),1.),((43,107,205),6.0)]:
            self.scatter(veil,sector,SKIRT_PACKETS[0],(.066*s,.41*s),(2.8,13.),.21)
            self.scatter(veil,sector,SKIRT_PACKETS[1],(.008*s,.054*s),(1.8,8.5),.31)
            self.scatter(comb,sector,SKIRT_PACKETS[2],(.0022*s,.013*s),(.42,2.9),.47)
            self.scatter(offset,sector,SKIRT_PACKETS[3],(.015*s,.073*s),(1.6,10),.4)
        self.trains(veil, NEAR_FANS, TRAINS_PER_FAN)
        self.trains(veil, CLUSTERS, TRAINS_PER_CLUSTER)
        self.trains(comb, LEADERS, TRAINS_PER_LEADER)
        for a,t,w,l in CRESTS:
            for d in (-.8,.16,.98):
                self.patch(comb,a+d*w,t+d*.75,w*.15,l,.71)
        self.trains(comb,RIMS,TRAINS_PER_LEADER)
        self.approach(veil,comb)
        # The probe is already half folded when these narrow combs come
        # through. Leave a trough through the brightest one.
        self.patch(comb,76.63,132,.31,12.,-.54)
        self.patch(veil,75.83,136,.24,9.,-.31)
        self.patch(comb,86.8,133,.14,6.5,.48)
        self.patch(veil,88.4,127,.72,10.,.42)
        self.patch(comb,86.4,124,.092,7.,.42)
        self.patch(comb,83.61,55,.13,5.,.42)
        np.maximum(veil,0.,out=veil)
        # Small, intermittent spatters in the bottom few centimetres.
        # The film integrates 0.42 m of each at the prescribed shutter.
        micro=np.zeros_like(veil)
        self.scatter(micro,(7.5,17.6,59),MICRO,(.0016,.0051),(.23,1.17),.20)
        comb+=micro
        # The lens sees the high curtain quite out of focus. Resolve
        # a few thicker knots separated by gaps several degrees apart
        # at launch. A packet sweeps across the split at J353.
        for a,t,amp in ((8.49,16.5,.28),(8.18,35.,.26),(8.91,3.2,.23)):
            self.patch(veil,a,t,.19,2.14,amp)
        for a,t,w,l,h in ((8.54,44.,.036,3.,.76),(8.28,31.,.025,1.9,.8),
                          (8.578,16.9,.023,2.8,.75),(8.625,16.5,.009,1.9,.68),
                          (8.719,16.2,.029,2.1,.76),(8.499,15.1,.015,2.,.81),
                          (8.32,8.1,.023,2.9,.93),(8.73,2.5,.028,1.8,1.03)):
            self.patch(comb,a,t,w,l,h)
        # The dark channels are created by gaps between launches.
        open_fraction = np.zeros_like(veil)
        for a,t,w,l in (*CHANNELS, *OPENINGS, *DROPOUTS):
            self.patch(open_fraction,a,t,w,l,.87)
        self.lapses(veil,comb,open_fraction)
        loss = 1.-np.minimum(.97,open_fraction)
        veil *= loss
        comb *= .28+.72*loss
        data = np.ones((H,W,4),'f')
        data[:,:,0] = 1.-np.exp(-veil*.95)
        data[:,:,1] = np.clip(comb,0,1)
        # Keep the two uses of blue separate at the atlas seam.
        offset[CLOSE_H:] = 0.
        for x,t,w,l,h in INTERVALS:
            self.patch(offset,x,t,w,l,h)
        data[:CLOSE_H,:,2] = np.clip(.22+offset[:CLOSE_H]*.78,0,1)
        data[CLOSE_H:,:,2] = np.clip(offset[CLOSE_H:],0.,.94)
        return data

    def image(self):
        im = bpy.data.images.new("LIFE_Launch history", width=W, height=H, alpha=False)
        im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(self.channels().ravel())
        im.update()
        im.pack()
        return im


def relief(axis):
    # Fast resample of the original graded rows. If another builder has
    # inserted extra topology, fall back to a ~10 cm raycast survey.
    ground=B.ob(B.GROUND).data
    p=np.empty(len(ground.vertices)*3,'f')
    ground.vertices.foreach_get('co',p)
    p=p.reshape((-1,3))
    changes=np.nonzero(p[:,1]!=p[0,1])[0]
    def bilinear(x,y,z):
        j=np.clip(np.searchsorted(y,axis),1,len(y)-1)
        rows=np.array([np.interp(axis,x,z[k]) for k in range(j.min()-1,j.max()+1)],'f')
        b=((axis-y[j-1])/(y[j]-y[j-1])).astype('f')[:,None]
        j=j-j.min()+1
        return (1.-b)*rows[j-1]+b*rows[j]
    if len(changes):
        nx=changes[0]
        if nx>16 and len(p)%nx==0:
            grid=p.reshape((-1,nx,3))
            x=grid[0,:,0]
            y=grid[:,0,1]
            if np.all(np.diff(x)>0) and np.all(np.diff(y)>0):
                return bilinear(x,y,grid[:,:,2])
    coarse=np.linspace(-PATCH_RADIUS,PATCH_RADIUS,153)
    z=np.fromiter((B.height(x,y) for y in coarse for x in coarse),'f').reshape((len(coarse),-1))
    return bilinear(coarse,coarse,z)


def crown():
    """Where do the lowest grains pass into shade?
    Take the upper envelope of ROCK, sighted along the site's Sun.
    A few centimetres of dispersion in height keep the narrow stream
    from showing a perfectly sharp cross section at the edge of shade.
    """
    rock=B.ob(B.ROCK).data
    steps=PATCH_SIZE
    v=np.empty(3*len(rock.vertices),'f')
    rock.vertices.foreach_get('co',v)
    x,y,z=v.reshape((-1,3)).T
    a=y-B.STONE_XY[1]-(x-B.STONE_XY[0])*SUN_Y
    h=z-(x-B.STONE_XY[0])*SUN_Z
    # Project edges too, so this works on a coarse split block.
    ix=np.empty(len(rock.edges)*2,np.int32)
    rock.edges.foreach_get('vertices',ix)
    i,j=ix.reshape((-1,2)).T
    crest=np.full(steps,-1.,'f')
    for f in (0.,.25,.5,.75,1.):
        c=np.floor(((1.-f)*a[i]+f*a[j]+.5)*steps).astype(int)
        np.maximum.at(crest,np.clip(c,0,steps-1),(1.-f)*h[i]+f*h[j])
    # The range of rays that would graze the higher and lower shoulders
    # of the stream. Separate packets are still shaded individually.
    yy=(np.arange(steps)[:,None]+.5)/steps-.32
    width=math.ceil(BEAM_HALF_WIDTH*steps)
    d=np.zeros((steps,steps),'f')
    for k in range(-width,width+1):
        dz=np.maximum(yy-np.roll(crest,k),0.)/BEAM_HALF_HEIGHT
        d=np.maximum(d,1.-dz**2-(k/width)**2)
    return .15+.85*np.cos(np.clip(d,0.,1.)*math.pi*.5)**2


def survey():
    """Graded terrain and graze shadows. Code reads the bed, never edits it.
    The field is sampled in site coordinates as thrust moves south.
    """
    if 'LIFE_Optical relief' in bpy.data.images:
        return bpy.data.images['LIFE_Optical relief']
    scale = PATCH_SIZE/(2*PATCH_RADIUS)
    axis = (np.arange(PATCH_SIZE)+.5)/scale-PATCH_RADIUS
    floor = relief(axis)
    # Sample a coarser upper envelope of the basalt tips in the foundation.
    # Envelope width ~1 projected spall plus a narrow tongue in its lee.
    roof = floor.copy()
    # In the assembled set the high chips nearest the dish are newly
    # broken spalls in the coordinates of GROUND. The near chip is
    # just outside the touchdown circle, among the field rocks.
    # Works without PRESS and RANGE in the stand-in set.
    for name in (B.LAND_ROCKS, B.FIELD_ROCKS, 'PRESS_Breccia spalls'):
        ob=bpy.data.objects.get(name)
        if ob is None or ob.type!='MESH': continue
        rock = ob.data
        xyz = np.empty(len(rock.vertices)*3,'f')
        rock.vertices.foreach_get('co',xyz)
        xyz = xyz.reshape((-1,3))
        i,j = np.rint((xyz[:,:2]+PATCH_RADIUS)*scale-.5).astype(int).T
        keep = (i>0)&(i<PATCH_SIZE-1)&(j>0)&(j<PATCH_SIZE-1)
        np.maximum.at(roof,(j[keep],i[keep]),xyz[keep,2])
    for step in range(3):
        loss = .008+.011*step
        for dim in (0,1):
            roof = np.maximum(roof,np.maximum(np.roll(roof,1,dim),np.roll(roof,-1,dim))-loss)
    # Test the recent path over hummocks and along the shoulders. These
    # are dimensions of the static site, not extra strokes on the render.
    xx,yy=np.meshgrid(axis,axis)
    dx,dy=xx-B.DUST_FINAL[0],yy-B.DUST_FINAL[1]
    r=np.maximum(.2,np.hypot(dx,dy))
    lee=roof.copy()
    for behind in (.052,.10,.16,.23,.32,.44,.59,.77):
        j,i = (np.clip(np.rint((a-b*behind/r+PATCH_RADIUS)*scale-.5),0,PATCH_SIZE-1).astype(int)
               for a,b in ((yy,dy),(xx,dx)))
        lee = np.maximum(lee,roof[j,i]-.092*behind)
    data = np.ones((PATCH_SIZE,PATCH_SIZE,4),'f')
    data[:,:,0] = np.clip(.5+.60*floor,0,1)
    data[:,:,1] = np.clip(.5+.60*lee,0,1)
    data[:,:,2] = crown()
    im=bpy.data.images.new("LIFE_Optical relief",width=PATCH_SIZE,height=PATCH_SIZE,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im


def arrange(mat):
    """Leave the editable network running from left to right."""
    tree=mat.node_tree
    parent={n:[] for n in tree.nodes}
    for link in tree.links:
        parent[link.to_node].append(link.from_node)
    levels={}
    def visit(n,d):
        if levels.get(n,-1)>=d:
            return
        levels[n]=d
        for p in parent[n]:
            visit(p,d+1)
    for n in tree.nodes:
        if n.type=='OUTPUT_MATERIAL':
            visit(n,0)
    rows={}
    for n,level in levels.items():
        y=rows.get(level,0)
        n.location=(-274*level,y)
        n.hide=n.type in {'MATH','VECT_MATH','SEPXYZ','COMBXYZ'} and not n.label
        n.select=False
        rows[level]=y-(116 if n.hide else 430)


class Sheet(shared._Flow):
    """Extend the inherited flow on a private copy. Keep its J action."""
    def __init__(self, original):
        self.k = shared._Kit('LIFE_Dust')
        self.mat = original.copy()
        self.mat.name = 'LIFE_Dry fines'
        nt = self.mat.node_tree
        if nt.animation_data.action == original.node_tree.animation_data.action:
            nt.animation_data.action = nt.animation_data.action.copy()
        nt.animation_data.action.name = 'LIFE_Two flights'
        self.nodes = nt.nodes
        self.link = nt.links.new
        self.rows = {}
        self.geo = self.node('NewGeometry',-12)
        self.xy = self.v('MULTIPLY', self.node('TexCoord',-13).outputs['Object'], (1,1,0), -12)
        self.radius = self.v('LENGTH', self.xy, step=-11)
        self.low = next(n for n in self.nodes if n.type=='ATTRIBUTE').outputs['Fac']
        self.density = self.nodes[B.DENSITY].outputs[0]
        self.travel = self.nodes['FLOW_Core.Travel'].outputs[0]
        self.edge = self.nodes['FLOW_Core.Clearance'].outputs[0]
        self.launch = self.math('DIVIDE',self.radius,self.mad(self.low,SPEED_RATIO-1.,1.),-10)
        self.shear = self.key('Transfer', ((1,0.),(18,.21),(48,.8),(102,1.)))
        self.near = self.key('Skirt', ((221,0.),(244,.12),(262,.65),(277,1.)))

    def key(self, name, data):
        out = self.value(name,data[0][1])
        for frame,value in data:
            out.default_value=value
            out.keyframe_insert('default_value',frame=frame)
        return out

    def mad(self,x,scale,bias):
        n=self.node('Math',-5)
        n.operation='MULTIPLY_ADD'
        for i,v in enumerate((x,scale,bias)): self.put(n,i,v)
        return n.outputs[0]

    def mul(self,*args):
        x=args[0]
        for b in args[1:]: x=self.math('MULTIPLY',x,b)
        return x

    def add(self,*args):
        x=args[0]
        for b in args[1:]: x=self.math('ADD',x,b)
        return x

    def lerp(self, fac, a, b):
        return self.mad(fac,self.math('SUBTRACT',b,a),a)

    def split(self, v):
        n=self.node('SeparateXYZ',-9)
        self.put(n,0,v)
        return n.outputs

    def sample(self):
        im = Launch().image()
        x,y,z = self.split(self.xy)
        def horizontal(lateral,splay,offset):
            angle = self.mad(self.math('ARCTAN2',self.add(y,lateral),self.math('SUBTRACT',offset,x)),180/math.pi,
                             self.add(self.mul(LOW_OFFSET,self.low),splay))
            return self.add(*(self.remap(angle,a,b,0.,w,-8) for a,b,w in ARCS))
        # Use the inherited clocks in metres throughout. Position in a
        # packet depends only on the moment it crossed the skirt.
        delay = self.math('SUBTRACT',(B.CUTOFF-1)*B.DUST_VELOCITY/B.FPS+.5+LEFT_MARGIN,self.travel)
        def band(speed,displacement,side):
            # The erosion annulus has finite width. The two particle sizes
            # are entrained along slightly different radii of that annulus.
            broad=self.math('SUBTRACT',1.,self.near)
            # Register the two origins where the flow reaches the hillock,
            # allow the fast comb to shear across its slower neighbours.
            branch=self.mul(self.near,side,self.remap(self.radius,11.,15.))
            # Resolve the two edges of the source near the north leg.
            # Register at r=5.6 m, separate before and beyond the dish.
            across=self.mul(self.near,side,self.remap(self.radius,11.,8.,.0,.61))
            u=horizontal(self.mad(displacement,broad,branch),
                         self.add(self.mul(branch,-3.305),self.mul(across,10.1)),across)
            s=self.add(self.mul(self.launch,1/speed),delay)
            v=self.add(self.remap(s,0.,LENGTH,0.,CLOSE_H/H),
                       self.remap(s,LENGTH,LENGTH+FAR_INTERVAL*WIDE_H,0.,WIDE_H/H))
            n = self.node('TexImage',-7)
            n.image = im
            n.interpolation = 'Linear'
            n.extension = 'EXTEND'
            self.put(n,'Vector',self.xyz(u,v,0.,-8))
            rgb=self.node('SeparateColor',-6)
            self.put(rgb,'Color',n.outputs['Color'])
            return rgb.outputs
        mass,_,edge = band(1.,-.97,0.)
        _,fine,_ = band(FINGER,.81,.543)
        mass.node.label='Main launch record'
        fine.node.label='Faster grains'
        return mass,fine,edge

    def frame(self, name, parent, xyz):
        """Measure the wake in coordinates rigidly attached to its obstacle."""
        anchor=self.k.collection.objects.get('LIFE_'+name)
        if anchor is None:
            anchor=bpy.data.objects.new('LIFE_'+name,None)
            self.k.collection.objects.link(anchor)
            anchor.parent=B.ob(parent)
            anchor.location=xyz
            anchor.empty_display_size=.055
        tex=self.node('TexCoord',-11)
        tex.object=anchor
        return self.split(tex.outputs['Object'])

    def stone(self, edge, resolved=False):
        x,y,z=self.frame('Basalt',B.STAGE,(*B.STONE_XY,0.))
        # Outbound at ~11 degrees north of west. Narrow, crooked umbra
        # behind the stubby shoulder on the south half of the block.
        along=self.mad(y,.193,self.mul(x,-.981))
        downstream=self.math('MAXIMUM',along,0.)
        lateral=self.mad(x,.193,self.mul(y,.981))
        notch=self.mul(self.remap(downstream,0.,.82),self.mad(edge,.042,.041))
        across=self.math('ABSOLUTE',self.add(lateral,notch))
        aside=self.remap(across,.114,.271)
        lee=self.mul(self.remap(along,-.36,-.114),self.remap(along,.7,2.3,1.,0.))
        wake=self.lerp(self.mul(self.low,lee),1.,aside)
        if resolved:
            return wake
        u=self.mad(x,-SUN_Y,self.add(y,.5))
        v=self.mad(x,-SUN_Z,self.add(z,.32))
        tex=self.node('TexImage',-7)
        tex.image=survey()
        tex.extension='EXTEND'
        self.put(tex,'Vector',self.xyz(u,v,0.,-8))
        weights=self.node('SeparateColor',-6)
        self.put(weights,'Color',tex.outputs[0])
        strength=self.mul(self.low,self.remap(x,.158,-.095))
        lower=self.lerp(strength,1.,weights.outputs[2])
        # Only the upper tail of this thin stratum clears the boulder.
        # Let isolated ballistic packets, at actual heights, take over
        # from its mean plane at the last few cm before impact.
        foot=self.v('LENGTH',self.xyz(self.mul(x,1.24),y,0.,-7),step=-6)
        lower=self.mul(lower,self.lerp(self.low,1.,self.remap(foot,.255,.446,.035,1.)))
        lower.node.label='Low stream at the crown'
        return self.mul(wake,lower)

    def pad(self, name, parent, reach):
        # Joint frame: X across, -Y along leg, Z up. Thin out the fan as
        # the dish crosses the stream, and leave a widening break behind.
        x,y,z=self.frame(name,parent,(0.,0.,0.))
        width=self.remap(y,-reach,0.,.63,.35)
        cross=self.math('ABSOLUTE',x)
        span=self.remap(self.math('DIVIDE',cross,width),.51,1.63,1.,0.)
        block=self.mul(span,self.remap(y,.7,.16),self.remap(y,-reach,-.52),
                       self.remap(z,-.30,-.056),self.remap(z,.34,.063))
        # The mean height of the sheet must not draw a hard waterline
        # on the foil at the shoulder. Cull paths through the .472 m rim
        # and taper the loss out through the skirt of grazing trajectories.
        # The joint follows the descending foot, not the ground.
        radial=self.v('LENGTH',self.xyz(x,y,0.,-7),step=-6)
        hull=self.mul(self.remap(radial,.479,.714,1.,0.),
                      self.remap(z,-.206,-.109),self.remap(z,.195,.091))
        return self.mad(self.math('MAXIMUM',block,hull),-.985,1.)

    def terrain(self, resolved=False):
        site=self.node('TexCoord',-10)
        site.object=B.ob(B.STAGE)
        xyz=site.outputs['Object']
        x,y,z=self.split(xyz)
        uv=self.v('ADD',self.v('SCALE',xyz,.5/PATCH_RADIUS,-9),(.5,.5,0.),-8)
        tex=self.node('TexImage',-7)
        tex.image=survey()
        tex.interpolation='Cubic'
        tex.extension='EXTEND'
        self.put(tex,'Vector',uv)
        height=self.node('SeparateColor',-6)
        self.put(height,'Color',tex.outputs[0])
        height=self.lerp(.87,height.outputs[0],height.outputs[1])
        clearance=self.mad(height,-1/.6,self.add(z,.5/.6))
        radius=self.v('LENGTH',self.v('MULTIPLY',xyz,(1.,1.,0.),-9),step=-8)
        skim=self.mul(self.low,self.remap(radius,PATCH_RADIUS,PATCH_RADIUS-1.15))
        clear=self.remap(clearance,-.003,.05) if resolved else self.remap(clearance,-.001,.054)
        return self.lerp(skim,1.,clear)

    def transmission(self, inherited):
        mass, fine, edge = self.sample()
        # Old view through the pane first, with more separation under the
        # firming exhaust. The first frame uses the exact shared material.
        # The window mostly resolves larger groups. Retain the shared
        # fine texture but let depletion in the source make long windows
        # in it. The marker stays put. The openings run right past it.
        broad=self.add(.645,self.mul(1.19,mass),self.mul(.175,fine))
        pulses=self.mad(edge,-.89,1.)
        approach=self.remap(self.mul(inherited,broad,pulses),.03,.915,.006,.848)
        pane=self.lerp(self.shear,inherited,approach)
        # Finite wings near grazing incidence, so no knife edge at a
        # tangent to the sheet. Its underside only gets ground bounce.
        normal=self.geo.outputs['Normal']
        view=self.geo.outputs['Incoming']
        face=self.v('DOT_PRODUCT',normal,view,-6)
        tangent=self.remap(face,.002,.064,.0,1.)
        underside=self.mad(self.geo.outputs['Backfacing'],-.957,1.)
        dist=self.node('LightPath',-9).outputs['Ray Length']
        elevation=self.v('DOT_PRODUCT',view,(0.,0.,1.),-6)
        profile=self.remap(elevation,.003,.051,.031,1.)
        wings=self.mul(tangent,underside,profile,self.remap(dist,.14,1.1,.0,1.))
        # A slightly slower and thinner lower layer grazes the obstacles.
        # Taper to the original radii at the top and toe of both flights.
        skirt=self.remap(self.radius,9.,14.,1.,0.)
        strength=self.add(.54,self.mul(self.low,.24),self.mul(skirt,.24))
        outer=self.mad(self.low,-65.,93.)
        falloff=self.mul(self.remap(self.radius,1.,2.52),
                         self.remap(self.radius,5.,outer,1.,0.))
        # Twin fronts, expressed in 58 m/s equivalent metres.
        back=self.math('SUBTRACT',self.launch,self.edge)
        rough=self.mad(edge,1.60,-.72)
        tail=self.remap(self.add(back,rough),-.48,.83)
        leading=self.remap(self.add(back,rough,self.mul(self.launch,1/FINGER-1)), -.52,.84)
        # Give the stretched fine fraction more weight in the outer fan.
        # Leave the underlying fracture dark in the gaps between trains.
        core=self.mad(mass,self.mad(skirt,.405,.62),self.mad(skirt,.044,.008))
        streak=self.add(self.mul(core,tail),self.mul(fine,self.mad(skirt,.093,.665),leading))
        # Preserve the wide surges between the sharply separated combs.
        opaque=self.add(self.mul(strength,falloff,self.density,streak),self.mul(inherited,self.mad(skirt,.335,.066),tail))
        cover=self.remap(opaque,0.,1.20,0.,.88)
        cover.node.label='Local density'
        wings.node.label='Grazing attenuation'
        shade=self.mul(self.terrain(), self.stone(edge), self.pad('Right',B.RIGHT_JOINT,3.46),
                       self.pad('Ladder','LM_Core.Front pad joint',3.96))
        shade.node.label='Obstacles'
        pane.node.label='Approach'
        return self.lerp(self.near,pane,self.mul(cover,shade,wings)),mass,fine

    def finish(self, collection):
        self.k.collection=collection
        mix=next(n for n in self.nodes if n.type=='MIX_SHADER')
        dust=next(n for n in self.nodes if n.type=='BSDF_DIFFUSE')
        old=mix.inputs[0].links[0].from_socket
        old_colour=dust.inputs['Color'].links[0].from_socket
        alpha,mass,fine=self.transmission(old)
        tint=self.mix(self.add(self.mul(mass,.42),self.mul(fine,.78)),
                      shared._rgba('706D68'),shared._rgba('94938D'),1)
        light=self.mix(mass,shared._rgba('737271'),shared._rgba('8F8F8D'),1)
        window=self.mix(self.shear,old_colour,light,2)
        self.put(dust,'Color',self.mix(self.near,window,tint,3))
        self.put(mix,0,alpha)
        alpha.node.label='Sheet opacity'
        dust.label='Sun on grains'
        B.on_J(self.mat.node_tree)
        return self.mat


def flight():
    """Exact free trajectories, evaluated at subframes by Cycles.
    Packet positions are given at an integer crossing J. No frame index
    is recycled. Faces outside the survey area go away between shutters.
    """
    g=bpy.data.node_groups.new("LIFE_Free flight","GeometryNodeTree")
    g.interface.new_socket(name="Geometry",in_out='INPUT',socket_type='NodeSocketGeometry')
    g.interface.new_socket(name="Geometry",in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        n=g.nodes.new(kind)
        n.name='LIFE_'+n.name
        n.location=(x,y)
        return n
    def link(n,i,value):
        if isinstance(value,bpy.types.NodeSocket): g.links.new(value,n.inputs[i])
        else:n.inputs[i].default_value=value
    def attr(name,kind,x,y):
        n=node('GeometryNodeInputNamedAttribute',x,y)
        n.data_type=kind
        n.inputs['Name'].default_value=name
        return n.outputs['Attribute']
    def op(operation,a,b,x,y):
        n=node('ShaderNodeMath',x,y)
        n.operation=operation
        link(n,0,a)
        if b is not None: link(n,1,b)
        return n.outputs[0]
    j=node('ShaderNodeValue',-870,110)
    j.label="J"
    t=j.outputs[0]
    for f in (1,400):
        t.default_value=f
        t.keyframe_insert('default_value',frame=f)
    g.animation_data.action.name='LIFE_Ballistic time'
    B._linear(g)
    B.on_J(g)
    dt=op('SUBTRACT',t,attr('LIFE_Crossing','FLOAT',-870,-50),-644,90)
    # Threshold is between frames even with a 180-degree shutter.
    cull=op('GREATER_THAN',op('ABSOLUTE',dt,None,-425,220),2.5,-224,220)
    mask=node('GeometryNodeDeleteGeometry',10,410)
    mask.domain='FACE'
    link(mask,'Geometry',node('NodeGroupInput',-235,410).outputs[0])
    link(mask,'Selection',cull)
    v=attr('LIFE_Velocity','FLOAT_VECTOR',-356,-84)
    offset=node('ShaderNodeVectorMath',-136,-64)
    offset.operation='SCALE'
    link(offset,0,v)
    link(offset,'Scale',dt)
    fall=op('MULTIPLY',op('MULTIPLY',dt,dt,-423,-300),-.5*B.GRAVITY_MOON/B.FPS**2,-209,-300)
    z=node('ShaderNodeCombineXYZ',6,-256)
    link(z,2,fall)
    delta=node('ShaderNodeVectorMath',238,-41)
    delta.operation='ADD'
    link(delta,0,offset.outputs[0])
    link(delta,1,z.outputs[0])
    move=node('GeometryNodeSetPosition',429,406)
    link(move,'Geometry',mask.outputs[0])
    link(move,'Offset',delta.outputs[0])
    link(node('NodeGroupOutput',677,406),0,move.outputs[0])
    return g


class Packets(Sheet):
    """Loose, short concentrations in free flight. No extra sheet."""
    def __init__(self, coll):
        k=shared._Kit('LIFE_Grains')
        k.collection=coll
        shared._Flow.__init__(self,k,'Saltation')
        stream=self.node('Attribute',-10)
        stream.attribute_name='LIFE_Skim'
        self.low=stream.outputs['Fac']
        self.shade = self.mul(self.terrain(True), self.stone(.56, resolved=True), self.pad('Right',B.RIGHT_JOINT,3.95),
                              self.pad('Ladder','LM_Core.Front pad joint',3.96))

    def material(self):
        fade = self.node('Attribute',-10)
        fade.attribute_name='LIFE_Weight'
        width=fade.outputs['Fac']
        ray=self.node('LightPath',-8).outputs['Ray Length']
        p=self.node('TexCoord',-9)
        p.object=B.ob(B.DUST)
        r=self.v('LENGTH',self.v('MULTIPLY',p.outputs['Object'],(1.,1.,0.),-8),step=-7)
        # Suppress under the bell and after the area of resolved grains.
        window=self.add(self.mul(self.remap(r,2.,3.),self.remap(r,8.75,7.3)),
                        self.mul(self.remap(r,15.2,16.57),self.remap(r,20.1,19.1)))
        weight=self.mul(width,self.shade,self.remap(ray,.21,1.04),window)
        tr=self.node("BsdfTransparent",0)
        bs=self.node("BsdfDiffuse",0)
        self.put(bs,'Color',shared._rgba('97938A'))
        self.put(bs,'Roughness',.82)
        mix=self.node('MixShader',1)
        self.put(mix,0,weight)
        self.put(mix,1,tr.outputs[0])
        self.put(mix,2,bs.outputs[0])
        return self.end(mix)


def packet_mesh(collection, network, material, far):
    # Each island is a group of very small, unresolved grains spread along
    # part of a 90 degree travel interval. The shutter integrates it further.
    import random
    from mathutils import Vector, Euler
    from math import sin,cos,exp,radians,tan
    rng=random.Random(TRAIL_SEEDS[int(far)])
    u=rng.uniform
    pole=Euler(B.REST_ROT).to_matrix()@Vector((0.,0.,1.))
    source=B.ob(B.DUST).animation_data.action
    track=sorted((c for c in source.fcurves if c.data_path=='location'),key=lambda c:c.array_index)
    verts,faces,events,velocity,weights,skim=[],[],[],[],[],[]
    if far:
        name='LIFE_West'
        start,stop=B.START['S4']-2,B.CUTOFF+11
        sectors=WEST_TRAINS
    else:
        name='LIFE_North'
        start,stop=B.START['S3']-2,B.CUTOFF+2
        sectors=NORTH_TRAINS

    def clump(f,az,r0,angle,speed,width,length,peak,roll,low=True,section=TRAIL_SECTION):
        # Sample the gimbal where it was at emission.
        release=f-r0*B.FPS/speed
        if release>B.CUTOFF: return
        ox,oy,oz=[c.evaluate(release) for c in track]
        ax,ay=-cos(az),sin(az)
        # First derivative of shared.dust_sheet along the ray. Outside
        # acceleration by the bell these grains are entirely ballistic.
        d=-(pole.x*ax+pole.y*ay)/pole.z*exp(-(r0/7.)**2)
        pitch=tan(angle)
        depth=.092 if low else 0.
        z=oz+r0*(d+pitch)-.5*B.GRAVITY_MOON*(r0/speed)**2-depth*min(1.,max(0.,(r0-1.)/5.))
        vz=speed*(d*(1.-2*(r0/7.)**2)+pitch)-B.GRAVITY_MOON*r0/speed
        if 1.<r0<6.: vz-=speed*depth/5.
        # Disperse directions by the finite radius of the source patch.
        phi=az+u(-.37,.37)/r0
        travel=Vector((-cos(phi),sin(phi),vz/speed))
        side=Vector((-sin(phi)*cos(roll),-cos(phi)*cos(roll),sin(roll)))
        pos=Vector((ox+r0*ax,oy+r0*ay,z))
        j=len(verts)
        for t,w,alpha in section:
            p=pos+t*length*travel
            for a in (-1,0,1):
                verts.append(tuple(p+a*w*width*side))
                weights.append((0. if a else alpha*peak))
        for i in range(len(section)-1):
            for k in (j+i*3,j+i*3+1):
                faces.append((k,k+3,k+4,k+1))
        skim.extend([float(low)]*(len(verts)-j))
        events.extend([float(f)]*(len(verts)-j))
        velocity.extend([tuple(travel*(speed/B.FPS))]*(len(verts)-j))

    for f in range(start,stop+1):
        for lo,hi,rate in sectors:
            for _ in range(round(rate*u(.56,1.45))):
                az=radians(u(lo,hi))
                r=u(16.98,18.8) if far else u(4.69,6.43)
                angle=radians(u(.65,1.16) if far else u(.53,1.36))
                speed=B.DUST_VELOCITY*SPEED_RATIO*u(.956,1.046)
                strength=u(.026,.128) if far else u(.051,.27)
                for _ in range(rng.choice(BUNDLE_SIZES)):
                    clump(f,az+u(-.04,.04)/r,r+u(-.16,.16),angle+u(-.0007,.0007),
                          speed*u(.99,1.01),u(.00072,.0038),u(.065,.34) if far else u(.18,.61),
                          strength*u(.56,1.18),u(-.23,.34))
    if far:
        # A dilute upper population. At these heights the camera resolves
        # only loose concentrations between the broad out-of-focus beams.
        for f in range(start,B.CUTOFF+9):
            for _ in range(round(HIGH_BURSTS*u(.65,1.32))):
                az=radians(u(7.13,10.57))
                r=u(16.49,17.49)
                angle=radians(B.DUST_ELEVATION+u(-.43,.26))
                speed=B.DUST_VELOCITY*u(.968,1.048)
                strength=u(.032,.134)
                for _ in range(rng.choice(BUNDLE_SIZES)):
                    clump(f,az+u(-.018,.018)/r,r+u(-.126,.126),angle+u(-.00056,.00056),
                          speed*u(.987,1.015),u(.00077,.0037),u(.086,.311),
                          strength*u(.64,1.15),u(-.26,.41),False)
        # Lower edge of the high fan and the two banks of the skim.
        # At 90 degrees of shutter the travel interval is 42-60 cm.
        # Use three stations of falloff per clump plus the Cycles blur.
        for low,groups in ((False,CROSSINGS),(True,GRAZES)):
            for j,az,angle,r,span,sweep,number,weight in groups:
                for f in range(max(start,math.ceil(j-span)),min(stop,j+math.floor(span))+1):
                    age=(f-j)/span
                    density=(1.-age*age)**2
                    count=round(number*density*u(.70,1.14))
                    for i in range(count):
                        # A few dense cores, softer and longer wings.
                        off=rng.gauss(0.,.078)
                        a=radians(az+(f-j)*sweep+off)
                        pitch=radians(angle+rng.gauss(0.,.029))
                        v=B.DUST_VELOCITY*(SPEED_RATIO if low else 1.)*u(.961,1.038)
                        width=u(.00052,.00265)
                        strength=u(.050,.202)*weight*exp(-30*off*off)
                        # Do not give all the brightest knots the same
                        # length or let several add into a single shaft.
                        length=u(.082,.335)
                        # The last bright cluster was released in a
                        # narrower interval, less than five milliseconds.
                        spread = .128 if j==B.CUTOFF and not low else .294
                        clump(f,a,r+u(-spread,spread),pitch,v,width,length,
                              strength,u(-.43,.56),low,QUICK_SECTION)

    # Rare dense fragments of a comb. In a paused image their broken
    # heads are shorter and sharper than their soft neighbours. Cycles
    # integrates each along its true velocity over the camera exposure.
    rng.seed(SEED + (53 if far else 58))
    if far:
        for f in range(B.START['S4'],B.CUTOFF+12):
            # Some of the upper skim just clears the basalt lip. These
            # erode the otherwise sheet-like edge in the passage to shade.
            for side_index in range(2 if f<=B.CUTOFF+7 else 1):
                bank=(side_index==0)
                if bank:
                    ang=u(.76,1.01)
                    r=u(17.76,18.31)
                    a=u(9.46,10.04)
                else:
                    ang=u(1.05,1.28)
                    r=u(17.24,17.63)
                    a=10.81-(ang-1.09)*1.2+u(-.29,.17)
                if not bank and abs(f-B.CUTOFF)<=1:
                    ang=1.13
                    a=10.76+(B.CUTOFF-f)*.105
                    r=17.44
                count=rng.choice((4,6,7,10,11,14))
                if not bank and f==B.CUTOFF: count=20
                gate=u(.35,.94) if f!=B.CUTOFF else 1.
                for i in range(count):
                    az=radians(a+rng.gauss(0.,.111))
                    angle=radians(ang+u(-.039,.053))
                    speed=B.DUST_VELOCITY*SPEED_RATIO*u(.966,1.052)
                    # A few short, heavier trains pass just under the
                    # higher group, kept near focus by their lower pitch.
                    thin = .90 if bank else 1.22
                    clump(f,az,r+u(-.145,.140),angle,speed,u(.00032,.00152)*thin,
                          u(.038,.18)*thin,gate*u(.102,.31),u(-.22,.53),True,SPUR_SECTION)
    else:
        # Weak, fragmentary spray on the margins of the opening under
        # the probe. The far leg and the last gap remain uncovered.
        for f in range(B.START['S3'],B.START['S4']):
            a=u(67,75) if rng.random()<.46 else u(79,89)
            angle=u(.83,1.34)
            r=u(4.51,6.57)
            for i in range(rng.choice((2,3,4,5,6))):
                clump(f,radians(a+u(-.25,.25)),r+u(-.16,.11),radians(angle+u(-.08,.09)),
                      B.DUST_VELOCITY*SPEED_RATIO*u(.952,1.06),u(.0012,.0039),
                      u(.096,.35),u(.135,.312),u(-.54,.68),True,SPUR_SECTION)
    print(name, len(faces), 'faces in', len(verts)//3-len(faces)//2, 'packets')
    me=bpy.data.meshes.new(name+'.Packets')
    me.from_pydata(verts,[],faces)
    for key,kind,field,values in (('LIFE_Crossing','FLOAT','value',events),
                                  ('LIFE_Velocity','FLOAT_VECTOR','vector',velocity),
                                  ('LIFE_Skim','FLOAT','value',skim),
                                  ('LIFE_Weight','FLOAT','value',weights)):
        attr=me.attributes.new(key,kind,'POINT')
        attr.data.foreach_set(field,np.asarray(values,'f').ravel())
    me.materials.append(material)
    ob=bpy.data.objects.new(name,me)
    ob.parent=B.ob(B.STAGE)
    collection.objects.link(ob)
    ob.modifiers.new("LIFE_Flight",'NODES').node_group=network
    ob.visible_shadow=False
    ob.visible_diffuse=False
    last=stop if far else stop+2
    for f,h in [(start-3,True),(start-2,False),(last,False),(last+1,True)]:
        ob.hide_render=h
        ob.keyframe_insert('hide_render',frame=f)
    ob.animation_data.action.name=name+'.Flight interval'
    B.on_J(ob)
    return len(faces)


def build():
    coll = B._collection('LIFE')
    sheet = B.ob(B.DUST)
    material = Sheet(sheet.data.materials[0]).finish(coll)
    trails = Packets(coll).material()
    arrange(material)
    arrange(trails)
    network = flight()
    count = sum(packet_mesh(coll,network,trails,far) for far in (True,False))
    print("LIFE", count, "packet faces")
    slot = sheet.material_slots[0]
    slot.link = 'OBJECT'
    slot.material = material
