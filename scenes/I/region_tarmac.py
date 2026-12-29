"""Fort-Lamy 23 | Mineral wearing course, in BASE_Field metres.

All the wear lives in this one moving, welded strip. Only the outermost few
millimetres of the arris turn down to the red shoulder. No relief, seal, or
patch geometry competes with the contact plane, chalk or rubber films.

Edit the station lists below to place individual repairs. All use x, y, length,
width in metres. All repairs share one packed atlas. Keep x ranges separate in
each course. Batch and joint detail is independent of these
projections. Tune the run edges in screed(), the wear under load in scour(), and
the thin downwind drift in windblown(). The stone scale is in stone().

"""
import math
import random

import bpy
import numpy as np

import base
import shared
import assets


ID = "TARMAC"
P = ID + "_"
EDGE_SEED, MIX_SEED, SEAL_SEED = 90073, 376, 19730630
DEPTH = .275
RIM_VERTS = 4
PALE_CENTRE_X, PALE_HALF_LENGTH, PALE_TAPER = -3., 10., 14.
PALE_GAIN = .259
SCOURED_GAIN = .71
LATER_SEAL = .246
RESEAL_CENTRE_X, RESEAL_HALF_LENGTH, RESEAL_TAPER = -515., 263., 123.
# Seven paver passes. The shoulders of seams 2 and 3 have lost some fines.
BONDS = (-16.28, -9.44, -3.38, 2.61, 9.03, 15.61)
BATCH = (1.024, .907, 1.022, .899, .98, 1.060, 1.017)
GREY_PASS = 1
FRETTED = (2, 3)
STONE_SET = 'acg_asphalt031'       # CC0, from assets. Field width estimated.
STONE_METRES = 1.56               # about 4–13 mm across a crown
SECONDARY_SCALE = 1.088
SECONDARY_TURN = math.radians(34.3)
STONE_GAIN = .945
ROUGH_MEAN = .728
GREY, OXIDE, DUST = '#82827F', '#938C81', '#A76B4B'
BINDER, COOL_LOT = '#322E2A', '#808288'
RAVEL_SET = 'road_damaged'       # CC0. Only the photographed cavity map.
RAVEL_GAIN = .91


# x centre, y centre, extent along, extent across (including brush clearance).
# One local projection per course at each station. A patch may cross a
# joint in either direction. The joints themselves and load variations
# are continuous and do not use these maps.
ATLAS_N = 12
TILE_PX = 352
REPAIRS = (
    (359.2, 13.68,  9.8,2.90), (277.5,  2.83,  9.4,2.07),
    (196.2,  8.96,  4.3,1.45), ( 96.5, 12.70,  6.5,2.65),
    ( 40.5,  6.57,  4.6,1.35), (-24.0,  5.82,  3.5, .82),
    (-81.5,  4.72,  2.1, .94), (-341.,-13.17, 13.5,2.60),
    (-1133., 6.61, 13.9,1.92),
)
SECOND_CUT = 1                 # Index into REPAIRS, over joint 3
FRACTURED_HEADER = 0           # Index into CROSS
SAWN = (0,2,4,5)
FEATHERED = (1,3,6,7)
RICH = ((232.,-1.55,11.8,3.5),(84.2,15.1,7.6,4.2),(-211.,-7.7,16.,5.4))
EXPOSED = (
    (373., 9.14,5.9,1.97), (319.,17.3,11.5,3.6), (284., 2.35,3.0,1.04),
    (243., 10.4,5.1,2.18), (216., 3.4, 3.5,.65), (175., 8.91,7.5,2.10),
    (151., 1.37,3.8,.95), (136., 5.76,4.3,.83), (103., 9.54,2.5,1.25),
    (68.,  8.57,4.2,1.45), (30.9, 4.92,2.9,.65), (14.9, 2.72,1.3,.52),
    (-32.5,2.39,1.9,.72), (-60.4, 6.18,2.5,.96), (-89.,5.87,3.8,1.40),
    (-259.,-2.5,9.5,1.72)
)
LEAN = ((47.5,6.62,3.9,1.95),(-67.3, 3.68,2.65,.89))
HOLES = (
    (52.1,8.12,.82,.48), (18.26,3.37,.93,.44), (4.3,2.623,.85,.516),
    (-9.6,1.94,.76,.52), (-38.45,2.4,.89,.34), (-53.,3.48,.92,.41),
    (-111.3,5.6,.79,.76), (-194.5,7.34,1.7,.95)
)
CRACKS = (
    (391.,13.1,5.4,2.8), (264.,2.3,4.2,2.65), (155.8,4.55,3.7,2.12),
    (77.1,12.35,3.17,2.76), (34.6,5.62,2.45,1.5), (24.8,4.46,2.6,1.42),
    (11.,3.44,2.5,1.5), (-20.15,2.44,2.2,1.11), (-45.7,2.28,3.34,1.37),
    (-110.,5.82,1.55,.93), (-145.5,7.51,3.7,1.48)
)
BRANCHES = (0,2,4,7,8)
INTERRUPT = (1,5,9)
SKEW = (0,1,3,4,6,9)
CROSS = tuple((x,0.,length,base.RUN_WIDTH*1.1) for x,length in (
    (333.,9.5), (61.7,4.5), (-294.,7.7), (-1244.,5.8)))
BRUSH = tuple((x,BONDS[i],length,.64) for i,(x,length) in enumerate((
    (-369.,12.),(304.,9.8),(204.5,7.8),(-16.1,3.95), (55.7,5.52), (343.,10.3))))


# Additional local work along the path of the low lens. Rips in the seal
# have aged quite differently from patch to patch. Interleave with the
# original stations to retain the same single texture lookup in Cycles.
RESURFACE = (
    (293.4, 14.3, 8.4, 2.35), (163.5, .89, 5.65, 1.79),
    (72.5, 12.06, 4.47, 2.71), (20.8, 7.2, 3.63, 1.85),
    (-29.2, 2.53, 3.94, .69), (-74.9, 6.91, 5.6, 1.82),
    (-115.7, 12.72, 6.2, 2.65), (-165.4, 8.97, 6.41, 2.21),
    (-229.,-17.2, 7.3, 2.61), (-283., 7.64, 5.7, 2.91),
    (-317.,-10.56, 6.6, 3.83), (-402.3, 12.83, 9.72, 3.2),
    (-457.5,-15.33, 8.4, 2.39), (-443.,-16.3, 5.41, 1.65),
    (-531.6,-5.19,7.6,2.2), (-640.2,-17.1,5.33,2.37),
    # Older cuts on the far side, on the same sections as the inner repairs.
    (-45.7,12.04,3.34,4.62), (7.35,11.24,3.93,3.63)
)
# Dark, irregular overbands. Each covers two linked cracks. Their minor
# tributaries still show through the original hardened tar.
SPLITS = (
    (382., 8.2, 6.1,4.48), (351.,-2.18, 4.9,2.21),
    (269., 14.44,5.6,3.74), (257.,-.57,5.9,3.32), (222.,10.5,5.35,2.67),
    (184., 6.4,5.84,4.6), (111.6, 2.62, 4.91,1.73),
    (90.8, 14.18,4.1,3.74), (44.,9.25,2.14,2.08),
    (27.65,9.,2.62,1.55), (16.53,3.44,1.63,1.3),
    (7.35,2.83,3.93,1.44), (-3.8,6.42,3.65,2.36),
    (-12.09,2.15,3.36,1.23), (-41.88,3.54,3.77,1.67),
    (-56.1,2.7,4.69,2.1), (-84.9, 5.3,3.82,1.49),
    (-104.59, 15.75,6.95,3.86), (-124.4, 8.29,5.81,2.47),
    (-151.7, 9.34,4.41,2.3), (-186.,11.5,5.77,3.85),
    (-240.7,-9.71,5.9,3.71), (-249.9,-12.45,4.66,3.05),
    (-301.7,1.4,5.62,4.03), (-326.9,-8.75,7.2,4.02),
    (-353.8, 6.7,6.24,4.41), (-391.2,-17.15,7.0,4.37),
    (-418.1,-3.3,6.63,3.12), (-433.6,-12.02,8.7,4.57),
    (-449.7,-16.7,6.2,4.05), (-479.6,9.24,6.51,3.11),
    (-507.1,-7.68,7.17,4.78), (-521.2,-14.25,4.51,2.17),
    (-570.,-18.17,5.73,4.28), (-619.9,-9.3,6.53,3.77)
)
# Local overband on seam 3, crumbling on the inboard side. Close to the
# contact station but safely outside the quiet window between the tyres.
LIPS = ((.38,2.61,4.22,1.1),(-35.76,2.61,3.97,.89),
        (-50.5,2.61,3.6,1.1),(-135.,9.03,7.87,1.36),
        (-426.2,-9.44,5.8,1.32),(-491.,-16.28,12.6,1.53))
LIP_BONDS = (3,3,3,4,1,0)
# Sparse, historically dark spits where binding material was over-applied.
# Mostly in the re-sealed inner strip and above old spalls.
SPITS = ((326.36,1.,2.8,1.35), (249.6,3.36,4.72,1.5),
         (211.3, .61, 4.71,1.6), (143.,-1.3,6.61,1.45),
         (129., 2.44, 5.6,1.54), (36.98,6.,1.83,.96),
         (13.16,2.76,1.69,.72), (-7.52,2.16,2.89,.78),
         (-63.8,3.84,3.03,.83), (-99.,6.94,3.74,1.81),
         (-180.,1.03,4.73,1.32), (-200.,-.7,5.8,1.31),
         (-274.,1.12,5.28,1.41), (-309.,-2.05,6.07,1.38),
         (-361.,-1.9,3.65,1.65), (-382.,1.55,8.3,2.18),
         (-411.6,-1.03,5.91,1.7), (-474.,-.75,3.69,1.51),
         (-542.,1.73,7.94,1.84), (-585.,-1.03,7.71,1.82))


# Counts follow the editable lists so the inventory stays auditable.
N_COURSES, N_BONDS = len(BATCH), len(BONDS)
N_PATCHES, N_BINDER, N_EXPOSED = len(REPAIRS), len(RICH), len(EXPOSED)
N_CRACKS, N_HEADS, N_BRUSHED = len(CRACKS), len(CROSS), len(BRUSH)
N_SAWN, N_FEATHERED = len(SAWN), len(FEATHERED)
N_BRANCHES, N_SKIPS, N_SKEW = len(BRANCHES), len(INTERRUPT), len(SKEW)
N_LEAN, N_PITTED, N_ERODED = len(LEAN), len(HOLES), len(FRETTED)


N_RECUTS, N_WEB, N_TROWEL, N_SPITS = map(len,(RESURFACE,SPLITS,LIPS,SPITS))


class Graph:
    """Small shader helpers. Positions in all textures are strip-local metres."""
    def __init__(self, name):
        self.mat = bpy.data.materials.new(P+name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.bs = self.node('BsdfPrincipled', 'Dry wearing course')
        self.bs.inputs['IOR'].default_value = 1.48
        self.bs.inputs['Specular IOR Level'].default_value = .42
        self.co = self.node('TexCoord', 'Strip metres').outputs['Object']

    def node(self, kind, title=''):
        n = self.nt.nodes.new('ShaderNode' + kind)
        n.name = P + (title or n.name)
        if title:
            n.label = title
        return n

    def plug(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.nt.links.new(value, socket)
        else:
            socket.default_value = value

    def plugs(self, node, *values):
        for index, val in enumerate(values):
            self.plug(val, node.inputs[index])
        return node.outputs[0]

    def scalar(self, op, a, *b, title=''):
        n = self.node('Math', title)
        n.operation = op
        return self.plugs(n, a, *b)

    def mul(self, a, b, title=''):
        return self.scalar('MULTIPLY', a, b, title=title)

    def add(self, a, b, title=''):
        return self.scalar('ADD', a, b, title=title)

    def mad(self, a, b, c, title=''):
        return self.scalar('MULTIPLY_ADD', a, b, c, title=title)

    def vector(self, op, a, *b, title=''):
        n = self.node('VectorMath', title)
        n.operation = op
        return self.plugs(n, a, *b)

    def mix(self, f, a, b, title='', op='MIX'):
        n = self.node('MixRGB', title)
        n.blend_type = op
        return self.plugs(n, f, a, b)

    def split(self, vec):
        n = self.node('SeparateXYZ')
        self.plug(vec, n.inputs[0])
        return n.outputs

    def attr(self, name):
        n = self.node('Attribute', name)
        n.attribute_name = P + name
        return n.outputs['Vector']

    def noise(self, scale, detail, title, colour=False, rough=.54, coord=None):
        if coord is None:
            coord = self.co
        if isinstance(scale, tuple):
            coord = self.vector('MULTIPLY', coord, scale)
            scale = 1.
        n = self.node('TexNoise', title)
        n.noise_dimensions = '2D'
        self.plug(coord, n.inputs['Vector'])
        self.plug(scale, n.inputs['Scale'])
        self.plug(detail, n.inputs['Detail'])
        self.plug(rough, n.inputs['Roughness'])
        return n.outputs[1 if colour else 0]

    def span(self, a, low, high, start=0., end=1., title=''):
        n = self.node('MapRange', title)
        n.clamp = True
        return self.plugs(n, a, low, high, start, end)

    def photo(self, key, coords, weight, source=STONE_SET):
        path = assets.path(source, key)
        prev = {i.as_pointer() for i in bpy.data.images}
        im = assets.image(path, 'sRGB' if key == 'color' else 'Non-Color')
        if im.as_pointer() not in prev:
            im.name = P + source + '_' + key
        # Two looks into one loaded image. The same weight acts on colour,
        # height and roughness, including when the light rakes the stones.
        a,b = (self.texture(im,uv) for uv in coords)
        return self.mix(weight,a,b, 'Stone '+key)

    def texture(self, image, vec):
        n = self.node('TexImage', image.name.removeprefix(P))
        n.image = image
        self.plug(vec, n.inputs[0])
        return n.outputs[0]

    def finish(self, albedo, roughness, height, distance):
        n = self.node('Bump', 'Pressed flat')
        n.inputs['Strength'].default_value = .70
        n.inputs['Distance'].default_value = distance
        self.plug(height, n.inputs['Height'])
        self.plug(n.outputs['Normal'], self.bs.inputs['Normal'])
        self.plug(roughness, self.bs.inputs['Roughness'])
        self.plug(albedo, self.bs.inputs['Base Color'])
        out = self.node('OutputMaterial', 'Bitumen')
        self.plug(self.bs.outputs[0], out.inputs['Surface'])
        # Arrange as a left-to-right graph so the next pass can tune a layer.
        depth = {}
        stack = [(out, 0)]
        while stack:
            node, col = stack.pop()
            if depth.get(node, -1) >= col:
                continue
            depth[node] = col
            for i in node.inputs:
                for link in i.links:
                    stack.append((link.from_node, col+1))
        levels = {}
        for node, col in depth.items():
            node.location = (-265*col, levels.get(col, 0))
            levels[col] = node.location.y - (470 if node.type in {'TEX_NOISE','TEX_IMAGE','TEX_COORD','BSDF_PRINCIPLED'} else 315)
        return self.mat


def stone(g):
    """Angular, buff stone faces, compacted flush. Darker cavities between."""
    # The spreading of the stones is not regular. Slowly switch between
    # two orientations in little islands while keeping a consistent scale
    # within a chip. A narrow soft transition keeps the edges clean.
    pull = g.noise(.84, 2.2, 'Spread', colour=True, rough=.36)
    pick = g.span(g.split(pull)[2], .471,.529, title='Second field')
    metric = g.vector('MULTIPLY_ADD', pull, (.21,.21,0.), g.co)
    uv = g.vector('MULTIPLY', metric, (1/STONE_METRES,)*3)
    mapper = g.node('Mapping','Alternate projection')
    mapper.vector_type = 'POINT'
    mapper.inputs['Location'].default_value = (.318,.724,0.)
    mapper.inputs['Rotation'].default_value = (0.,0.,SECONDARY_TURN)
    mapper.inputs['Scale'].default_value = (SECONDARY_SCALE,)*3
    g.plug(uv,mapper.inputs['Vector'])
    coords = (uv,mapper.outputs[0])
    albedo = g.photo('color', coords, pick)
    trough = g.photo('disp', coords, pick)
    rough = g.photo('rough', coords, pick)
    face = g.span(trough, .375,.592, 0.,1., 'Fines to worn crowns')
    grain = g.span(albedo, .052,.392, .09,2.28, 'Chippings')
    sockets = g.span(trough, .431,.525, .18,1.026, 'Black sockets')
    value = g.mul(grain, sockets)
    dry = g.span(rough, .31,.76, ROUGH_MEAN-.158,ROUGH_MEAN+.158)
    return value, dry, face


def ravelling(g, fade, roller, tooth, cut):
    """Pocked bitumen where fines have gone. Use the cavity record of the
    2.2 m sample to locate losses, never its pothole depth or its red paint.
    Two differently turned, wandering projections break up old fractures.
    Relate their visibility to compaction and age, independent of stone UV."""
    group = g.noise((.29,.47,1.), 1.6, 'Frosting of older tar', colour=True, rough=.39)
    patch = g.split(group)[2]
    pick = g.span(g.mad(roller,.34,patch), .609,.728)
    metric = g.vector('MULTIPLY_ADD', group, (.81,.61,0.),g.co)
    uv = g.vector('MULTIPLY',metric,(1./assets.info(RAVEL_SET)['size_m'],)*3)
    def turn(angle, scale, origin):
        m = g.node('Mapping','Aggregate loss')
        m.inputs['Location'].default_value = origin
        m.inputs['Rotation'].default_value = (0.,0.,math.radians(angle))
        m.inputs['Scale'].default_value = (scale,)*3
        g.plug(uv,m.inputs['Vector'])
        return m.outputs[0]
    views = (turn(14.5,1.,(.17,.24,0.)), turn(-53.1,.87,(.6,.114,0.)))
    pits = g.photo('ao',views,pick,RAVEL_SET)
    # Loose clusters where fines are absent, tight unaffected stretches
    # where the matrix is young. A few pale crowns surround each dark socket.
    open_mix = g.mad(roller,.47,g.mad(fade,.32,g.mul(tooth,.21)))
    loss = g.span(open_mix,.365,.62,.12,1.)
    loss = g.mul(loss,g.mad(cut,-.67,1.))
    pits = g.span(pits,.712,.963,1.,0.,'Broken matrix')
    return g.mul(g.mul(loss,pits),RAVEL_GAIN)


def joints(g, left, right, inner, pale, cut, crown, x):
    """Each run supplies distances to its two neighbours in metres."""
    chips = g.noise((11.5,31.,1.), 3., 'Seal edges')
    # Sharper tooth from the two paver shoes. The new mix curls away
    # from the old edge over 10 to 40 cm, bending around torn out grains.
    tears = g.noise((1.52,6.4,1.),2.75,'Cold lip')
    # Worst on the two joints that carry the landing and braking traffic.
    runway = g.scalar('ABSOLUTE',g.add(x,490.))
    worn = g.mul(inner,g.span(runway,510.,696.,1.,0.,'Landing zone'))
    rake = g.mad(worn,g.mad(tears,.145,-.0725),g.mad(chips,.071,-.0355))
    dist = g.scalar('ABSOLUTE', g.scalar('MINIMUM', g.add(left, rake),
                    g.scalar('SUBTRACT', right, rake)))
    seal = g.noise((.172,1.18,1.), 3.3, 'Weathered pours')
    width = g.mad(worn,g.span(tears,.37,.62,-.35,.23),1.)
    seam = g.span(g.mul(width,dist),.011,.028, 1.,0., 'Cooled bitumen')
    erosion = g.span(dist, .019,.131, 1.,0., 'Frayed lip')
    # Seal runs out well before the raw joint disappears. The two inner
    # seams have ragged, darker shoulders in worn stretches of the track.
    wetcut = g.mul(seam, g.span(seal, .405,.589, .22,1.))
    fringe = g.mul(erosion, g.span(chips,.373,.68,0.,.325))
    fretted = g.mul(inner,g.span(seal,.29,.637,1.86,.43))
    # The rougher inner joins have occasional losses out past the tar
    # ribbon. One shoulder is bitten back while a film survives opposite.
    radius = g.span(tears,.378,.607,.013,.181)
    pocket = g.span(g.scalar('SUBTRACT',dist,radius),-.04,.03,1.,0.)
    pocket = g.mul(pocket,g.mul(worn,g.span(seal,.384,.566,.54,0.)))
    bond = g.add(wetcut,g.mad(fringe,fretted,fringe))
    bond = g.scalar('MINIMUM',g.add(pocket,bond),1.)
    # Hard stone in the old pass has punched back through the overband.
    polish = g.mad(worn,-.31,-.094)
    exposed = g.mad(g.span(crown,.47,.97),polish,1.)
    bond = g.mul(bond,exposed)
    # Irregular sections of the travelled seams have lost most of the
    # overband. The rough shoulder outlasts the thin black centre.
    remnants = g.span(g.mad(tears,.55,seal),.655,.889,.24,1.)
    bond = g.mul(bond,g.mad(worn,g.add(remnants,-1.),1.))
    bond = g.mul(bond, g.mad(pale,-.55,1.))
    return g.mul(bond, g.span(cut,.11,.53,1.,0.), 'Former bond under new work')


def trace_at(x, i):
    slow = math.sin(.0581*x+i*4.51)
    return (BONDS[i]+.038*math.sin(.0741*x+i*8.3+.31*slow)
            +(.013+.005*slow)*math.sin(.43*x+i*3.8)+.017*slow)


class Stamp:
    """Unique, small field-local brush. R seal, G stone, B compacted or new.

    Coordinates in the rectangular stamp run from -.5 to .5. Pen widths in
    metres. A guard band is left on every side for linear image filtering.
    """
    def __init__(self, pixels, bounds, seed):
        self.x,self.y,self.l,self.w = bounds
        self.rng = np.random.default_rng(seed)
        axis = ((np.arange(TILE_PX,dtype='f4')+.5)/TILE_PX-.5)
        self.u = axis[None, :]
        self.v = axis[:, None]
        self.tiles = pixels
        self.seal, self.stone, self.patch = (pixels[:,:,i] for i in range(3))

    def noise(self, n, m=None):
        """Centred random field with physical anisotropy chosen for the brush."""
        m = m or n
        data = self.rng.uniform(-1.,1.,(m+1,n+1)).astype('f4')
        xx,yy = (self.u+.5)*n,(self.v+.5)*m
        i,j = xx.astype('i4'), yy.astype('i4')
        a,b = xx-i.astype("f4"), yy-j.astype("f4")
        return ((1-b)*(data[j,i]*(1-a)+data[j,i+1]*a)
                +b*(data[j+1,i]*(1-a)+data[j+1,i+1]*a))

    def draw(self, layer, a, b, radius, value, falloff=.45):
        # Distance to segment in a tight pixel box with a one-texel AA skirt.
        vx,vy = (b[0]-a[0])*self.l,(b[1]-a[1])*self.w
        aa = min(self.l,self.w)/TILE_PX
        r = radius*(1.+falloff)+aa
        def box(first,last,step):
            lo = max(0,int((.5+min(first,last)-r/step)*TILE_PX))
            hi = min(TILE_PX,int((.5+max(first,last)+r/step)*TILE_PX)+1)
            return slice(lo,hi)
        sx,sy = box(a[0],b[0],self.l),box(a[1],b[1],self.w)
        x = (self.u[:,sx]-a[0])*self.l
        y = (self.v[sy,:]-a[1])*self.w
        t = np.clip((x*vx+y*vy)/max(1.e-12,vx*vx+vy*vy),0.,1.)
        d = np.sqrt((x-vx*t)**2+(y-vy*t)**2)
        f = np.minimum(1., (r-d)/(max(.00001,aa+radius*falloff*2.)))
        target = layer[sy,sx]
        np.maximum(target, f*value, out=target)

    def finish(self):
        self.tiles[:3,:,:] = self.tiles[-3:,:,:] = 0.
        self.tiles[:,:3,:] = self.tiles[:,-3:,:] = 0.
        np.clip(self.tiles,0.,1.,out=self.tiles)


def patch(s, i, rich=False, recut=False):
    """Old cut-outs. Some still have one straight saw wall and an ooze
    of tar. Others break into separate granular islands at the feather."""
    saw = not rich and i in SAWN
    rag = not rich and i in FEATHERED
    rough = .025 if rag else (.005 if rich else .011)
    # There is a darker cutback just inside the old saw cut, beginning
    # to break away in bright scallops. Less asphalt at the far, raked end.
    irregular = rough*(s.noise(9,6)+.64*s.noise(23,10)+.57*s.noise(62,42))
    x,y = s.u, s.v-s.u*s.rng.uniform(-.050,.048)
    if rich:
        x = x + y*(.032 if i==1 else -.046)
        irregular += .008*s.noise(17,8)
    left = -x-s.rng.uniform(.275,.405)+irregular
    right = x-.397+(0. if saw else irregular)
    span = s.rng.uniform(.208,.328)
    side = np.abs(y)-span+irregular
    d = np.maximum(np.maximum(left,right),side)
    if rag or (rich and i!=1):
        # Part of a corner travelled off on the tools.
        chip = -x+.8*y+irregular
        d = np.maximum(d,chip-(.46 if i%2 else .505))
    crimp = .037 if rag else .007
    inside = np.clip(.5-d/crimp,0.,1.)
    tone = (.36 if rich else s.rng.uniform(.60,.91))+.23*s.noise(4,3)+.12*s.noise(43,28)
    tone += (.085 if rag else .04)*(x+.7)
    s.patch[:] = tone*inside
    bleed = .19 if rich else .36
    s.seal[:] = np.clip(1.-np.abs(d)/.013,0.,1.)*bleed*(1.+s.noise(25,40))
    if saw:
        tip = s.rng.uniform(.025,.073)
        s.draw(s.seal,(.397,-span-tip),(.397,span+tip*.27),.010,.87,.24)
        # Wipe-off when the brush is lifted.
        for k in range(4):
            pt = (.397-k*.002,span-.017)
            s.draw(s.seal,pt,(pt[0]-.002*k,span+tip*s.rng.random()),.003,.57)
        # Local edge fracture bracketing the more recent patch.
        for sign in (-1,1):
            a=(.38,sign*(span+.003))
            b=(s.rng.uniform(.16,.31),sign*(span+s.rng.uniform(.035,.132)))
            branch = broken_line(s.rng,a,b,5,.165)
            for a,b in zip(branch,branch[1:]):
                s.draw(s.seal,a,b,s.rng.uniform(.003,.007),s.rng.uniform(.28,.60))
        if i in (0,5):
            s.tiles[:] = s.tiles[:,::-1,:].copy()
    if rag:
        s.stone[:] = np.clip(1.-np.abs(d)/.073,0.,1.)*np.clip(s.noise(24,18),0.,1.)
        # Thin raked flags of asphalt at the two long edges.
        for _ in range(23):
            u = s.rng.uniform(-.33,.32)
            v = (span+s.rng.uniform(-.01,.055))*s.rng.choice([-1,1])
            s.draw(s.patch,(u,v),(u+s.rng.uniform(.01,.12),v+s.rng.uniform(-.017,.014)),
                   s.rng.uniform(.007,.036),s.rng.uniform(.29,.65),.47)
        if i == SECOND_CUT and not recut:
            # The repair over the split bond has itself been patched. A
            # fresher tongue covers the old cut and runs out onto bare stone.
            joint = (trace_at(s.x,3)-s.y)/s.w
            wander = .042*s.noise(13,6)+.016*s.noise(78,24)
            lip = np.abs(y-joint+.035+wander)-.097
            end = np.maximum(-x-.469,x+.076)+.62*wander
            lower = np.clip(.5-np.maximum(lip,end)*28.,0.,1.)
            s.patch[:] *= .75+.18*s.noise(12,5)
            s.patch[:] += lower*(1.-s.patch)*.61
            s.seal[:] += .29*lower*(.53+.41*s.noise(16,17))
            s.stone[:] *= 1.-lower
            s.patch *= .80
            s.seal *= .88


def exposed(s, i, lean=False):
    """Release of fines in irregular lenses, with remnant binder on one side."""
    eroded = np.full_like(s.stone,-1.)
    drift = s.rng.uniform(-.23,.23)
    count = int(s.rng.integers(3,8))
    for _ in range(count):
        x = s.rng.uniform(-.27,.27)
        y = drift*x+s.rng.uniform(-.16,.16)
        rx = min(.447-abs(x),s.rng.uniform(.092,.31))
        ry = min(.441-abs(y),s.rng.uniform(.072,.235))
        along = (s.u-x)/rx
        across = (s.v-y-s.rng.uniform(-.14,.14)*(s.u-x))/ry
        f = 1.-(along**2+across**2)
        np.maximum(eroded,f,out=eroded)
    fracture = .48*s.noise(7,5)+.34*s.noise(27,13)+.40*s.noise(118,79)
    edge = np.maximum(np.abs(s.u),np.abs(s.v))
    island = np.clip((eroded+fracture)*1.65,0.,1.)*np.clip((.478-edge)*21.,0.,1.)
    if lean:
        s.patch[:] = island*(.57+.26*s.noise(5,12))
        s.seal[:] = island*(.22+.32*s.noise(7,22))
    else:
        s.stone[:] = island*(.91+.48*s.noise(13,11))
        # Some loosened aggregate came away with the fines.
        sockets = np.clip(.43-eroded,0.,1.)*island
        s.patch[:] = .53*sockets
        s.seal[:] = np.clip(s.noise(115,78),0.,1.)*sockets


def pinholes(s, i):
    """Pull-outs together in lenses of flushed binder."""
    if i==2:
        # A patch worn through on the crest of a joint. More binder
        # inside it and short chipped tails pulled towards the threshold.
        exposed(s,i)
        for x,y in ((-.25,.23),(-.12,-.13),(.12,.08)):
            for _ in range(11):
                a,b = s.rng.normal(x,.046),s.rng.normal(y,.047)
                r = s.rng.uniform(.004,.019)
                tip = (min(.437,a+s.rng.uniform(.066,.207)),b+s.rng.normal(-.029,.012))
                s.draw(s.patch,(a,b),tip,r*1.8,.73,.66)
                s.draw(s.seal,(a,b),tip,r,s.rng.uniform(.29,.63),.38)
        s.stone *= 1.-s.seal
        # Groups of pits join at a shallow angle across the worn edge.
        # The hard top is missing in the low pockets between the groups.
        pull = broken_line(s.rng,(-.429,-.31),(.384,.286),5,.076)
        caulk(s,pull,.029,.86)
        caulk(s,broken_line(s.rng,pull[14],(.403,-.102),4,.057),.016,.61)
        # At the low end the repair spread into two small, porous pools.
        # The rake picked up some of this excess and drew it out in
        # tapering fingers, just before the broken shoulder of the joint.
        for u,v,span in ((-.34,-.214,.341),(.068,.128,.228)):
            s.draw(s.patch,(u,v),(u+span*.61,v+.042),.053,.81,.67)
            for _ in range(24):
                y = v+s.rng.normal(0.,.068)
                x = u+s.rng.uniform(-.027,.086)
                tip = (x+span*s.rng.uniform(.37,1.13), y+s.rng.uniform(.007,.057))
                s.draw(s.seal,(x,y),tip,s.rng.uniform(.003,.014),.77,.44)
        s.seal *= np.clip(.91+.45*s.noise(59,38),.27,1.)
        s.stone *= 1.-s.seal
    for _ in range(int(s.rng.integers(3,6))):
        a,b = s.rng.uniform(-.262,.262,2)
        for _ in range(int(s.rng.integers(10,43))):
            u,v = (s.rng.normal(a,.069),s.rng.normal(b,.041))
            if max(abs(u),abs(v))>.445:
                continue
            r = .0024+.011*s.rng.random()**3
            end = u+r/s.l*s.rng.uniform(.1,1.9),v+r/s.w*s.rng.uniform(-.7,.7)
            s.draw(s.patch,(u,v),end,r*1.7,.56,.6)
            s.draw(s.seal,(u,v),end,r,.88,.30)


def broken_line(rng, p, q, levels=6, amp=.10):
    """Subdivision with decreasing normal displacement. No regular wiggle."""
    path = [p,q]
    for j in range(levels):
        split = []
        for a,b in zip(path,path[1:]):
            t = rng.uniform(.34,.66)
            dx,dy = b[0]-a[0],b[1]-a[1]
            # Keep the greater share of lateral motion at medium scales.
            k = rng.normal(0.,amp*(1.+.15*j))
            split.extend([a,(a[0]+t*dx-k*dy,a[1]+t*dy+k*dx)])
        path = split+[q]
    return path


def crack(s,i):
    tilt = (-1 if i%2 else 1)*(.21 if i in SKEW else .023)
    main = broken_line(s.rng,(-.45,tilt),(.43,-tilt))
    branches = [main]
    if i in BRANCHES:
        for j in range(2+(i%2)):
            fork = main[int(s.rng.integers(13,51))]
            tip = (np.clip(fork[0]+s.rng.uniform(-.15,.19),-.43,.43),
                   (-1 if j%2 else 1)*s.rng.uniform(.26,.435))
            branches.append(broken_line(s.rng,fork,tip,5,.155))
    radius = s.rng.uniform(.008,.015)
    for n,path in enumerate(branches):
        for j,(a,b) in enumerate(zip(path,path[1:])):
            t = j/(len(path)-1.)
            w = (max(.06,1-t) if n else .33+.68*math.sin(t*math.pi)**.6)
            r = radius*w*s.rng.uniform(.64,1.44)
            # The recess continues through skips in the overband.
            s.draw(s.patch,a,b,r*.37,.88)
            if i in INTERRUPT and (.28<t<.42 or .695<t<.835):
                continue
            s.draw(s.seal,a,b,r*1.67,.26,.50)
            s.draw(s.seal,a,b,r,.78,.17)
            s.draw(s.seal,a,b,r*.34,.99,.14)
    if i in (2,7,8):
        # Fainter, old paths turn back onto the main break, each linking
        # two actual forks instead of a separate network pasted on top.
        for branch in branches[1:]:
            foot = branch[int(s.rng.integers(11,23))]
            nearest = min(range(len(main)),key=lambda k:abs(main[k][0]-foot[0]))
            shift = int(s.rng.choice([-1,1]))*int(s.rng.integers(6,17))
            end = main[min(len(main)-3,max(2,nearest+shift))]
            line = broken_line(s.rng,foot,end,4,.165)
            for a,b in zip(line,line[1:]):
                s.draw(s.seal,a,b,s.rng.uniform(.0018,.004),s.rng.uniform(.26,.61))
    if i in (7,8):
        # Broken, heavily brushed return out of the old crack and back
        # along the edge of the next course. The new seal overlaps a fork.
        start = main[19] if i==8 else main[42]
        end = (.428,.387) if i==8 else (-.436,-.33)
        over = broken_line(s.rng,start,end,6,.096)
        caulk(s,over,.033,.91)
        caulk(s,broken_line(s.rng,over[35],(.412,.10),5,.105),.015,.69)
    if i==7:
        # A worn spot cuts diagonally back across the pour. The broken
        # shoulder shows through the weathered brushwork in two scales.
        s.draw(s.stone,(-.386,.17),(.047,-.074),.103,.87,.51)
        s.draw(s.stone,(.012,-.098),(.199,-.067),.047,.76,.57)
        tooth = np.clip(.76+.67*s.noise(14,7)+.58*s.noise(65,48),.0,1.)
        s.stone *= tooth
        s.seal *= 1.-.86*s.stone
        s.patch *= 1.-.77*s.stone
    # Variable saturation of the seal and beginnings of loss along the edge.
    s.seal *= np.clip(.92+.32*s.noise(91,62)+.16*s.noise(19,24),.47,1.12)


def repair_join(s, i):
    # The paver was stopped, the end sawn back and the mat restarted.
    # A dark lap on the short side fades as the new mix cools.
    ix = np.searchsorted([trace_at(s.x,j) for j in range(N_BONDS)],s.v*s.w)
    offsets = np.clip(s.rng.normal(0.,.091,len(BATCH)),-.205,.209)
    d = s.u-offsets[ix]+.008*s.noise(2,24)+.005*s.noise(2,120)
    s.seal[:] = np.clip(1.-np.abs(d)*s.l/.059,0.,1.)*(.71+.29*s.noise(3,51))
    strength = s.rng.uniform(.105,.49,len(BATCH))[ix]
    back = s.rng.uniform(.023,.119,len(BATCH))[ix]
    length = s.rng.uniform(.16,.36,len(BATCH))[ix]
    if i == FRACTURED_HEADER:
        length = np.where(ix == 4,.344,length)
    tooth = s.noise(6,80)
    wide = np.clip((d+back+.03*tooth)*39.,0.,1.)*np.clip(1.-d/length,0.,1.)
    fine = np.clip(1.-np.abs(d)*s.l/.249,0.,1.)
    age = np.clip((.48-np.abs(s.u))*15.,0.,1.)
    s.patch[:] = age*(wide*strength*(.84+.31*tooth)+fine*(.26+.17*s.noise(7,16)))
    if i == FRACTURED_HEADER:
        # A shallow fracture off the header lip has been brush filled.
        # A second path follows part of the first and rejoins it.
        path = broken_line(s.rng, (offsets[4],.121),(.448,.085),5,.048)
        backpath = broken_line(s.rng,path[4],path[25],5,.067)
        for k,line in enumerate((path,backpath)):
            for a,b in zip(line,line[1:]):
                radius = s.rng.uniform(.029,.083)/(1.+k)
                s.draw(s.seal,a,b,radius,.85,.52)
                s.draw(s.patch,a,b,radius*2.5,.43,.61)


def overbrush(s,i):
    pts = [(float(u),(trace_at(s.x+u*s.l,i)-s.y)/s.w) for u in np.linspace(-.425,.418,76)]
    reach,side = 0.,(-1 if i%2 else 1)
    for a,b in zip(pts,pts[1:]):
        reach = reach*.85+s.rng.uniform(-.006,.013)
        w = .022+max(0.,reach)
        s.draw(s.seal,a,b,w,.57,.24)
        s.draw(s.seal,a,b,w*.4,.91,.29)
        if s.rng.random()<.19:
            # Fan of strokes, varying pressure across the brush.
            width = s.rng.uniform(.022,.067)/s.l
            du = s.rng.uniform(.015,.084)/s.l
            dv = side*s.rng.uniform(.087,.231)
            for k in range(5):
                start = (a[0]+.16*k*width,a[1])
                tip = (a[0]+du+.2*k*width,a[1]+dv*s.rng.uniform(.66,1.19))
                s.draw(s.seal,start,tip,w*s.rng.uniform(.099,.237),s.rng.uniform(.29,.76))
    s.seal *= np.clip(.94+.36*s.noise(77,20)+.25*s.noise(24,17),.36,1.25)


def infill(s,i):
    """Replacement mix. Three generations of infills from sharply cut
    bands to a leaking edge repaired in the same year as a joint."""
    # Retain a few sawn ends. Bleed through the older ones in patches,
    # with a crooked raked edge and a tongue of newer binder in the cut.
    style = (0,1,2,0,3,4,1,2,4,5,3,1,0,6,7,4,3,7)[i]
    patch(s,style,recut=True)
    t = s.rng.uniform(-.11,.09)
    off = np.rint(t*TILE_PX*s.v).astype('i4')
    at = (np.arange(TILE_PX,dtype='i4')[None,:]-off) % TILE_PX
    s.tiles[:] = np.take_along_axis(s.tiles, at[:,:,None], axis=1)
    chipped = np.clip(.85+.41*s.noise(12,7)+.18*s.noise(51,32),.32,1.)
    s.patch *= chipped
    s.seal *= .68
    if i in (4,7,10,12,13):
        # Local heat breaks down the thin side of this repair first.
        spine = broken_line(s.rng,(-.436,.21),(.312,.26),6,.10)
        caulk(s,spine,.022,.77)
        s.patch *= {4:.78,12:.85}.get(i,1.)
    if i in (16,17):
        # Shallow weathered cuts under the far light. A remnant of
        # the fracture continues where the rake ran out of material.
        path = broken_line(s.rng,(-.445,.31),(.406,-.207),6,.112)
        caulk(s,path,.027,.66)
        caulk(s,broken_line(s.rng,path[28],(-.35,-.361),5,.093),.014,.48)
        s.patch *= .74 if i==16 else .54
        s.seal *= .61
        s.stone *= .69


def caulk(s,path,radius,opacity):
    """Weathered overband on a cracked line, with a porous lip and a
    saturated core. Overlapping strokes share one height and one edge."""
    g = s.rng
    pressure = .76
    lift = float(g.uniform(.24,.79))
    for j,(a,b) in enumerate(zip(path,path[1:])):
        t = (j+.5)/(len(path)-1)
        pressure = pressure*.771+g.uniform(.07,.37)
        r = radius*pressure*min(1.,1.45*math.sin(math.pi*t)**.54)
        # A thin part where the brush left the floor. Solid tar deeper in.
        held = min(1.,.16+abs(t-lift)*9.8)
        s.draw(s.patch,a,b,r*2.96,.39*opacity,.77)
        s.draw(s.seal,a,b,r*1.32,held*.81*opacity,.49)
        s.draw(s.seal,a,b,r*.41,opacity,.21)
        if g.random()<.13:
            u,v = a[0]+g.normal(0.,r/s.l),a[1]+g.normal(0.,2.85*r/s.w)
            if max(abs(u),abs(v))<.454:
                s.draw(s.seal,(u,v),(u+g.uniform(-.005,.011),v),r*.5,.72*opacity)


def network(s,i):
    """An oblique fracture and a second, partly filled one that bends
    away from it. Subordinate hairlines join or run out in weathered tar."""
    g = s.rng
    a,b = g.uniform(.041,.245),g.uniform(.073,.248)
    sign = (-1 if i%3 else 1)
    path = broken_line(g,(-.44,-a*sign),(.416,b*sign),6,.118)
    peak = np.max(np.abs(np.array(path)[:,1]))
    if peak>.421:
        path = [(x,y*.421/peak) for x,y in path]
    ix = int(g.integers(21,46))
    along = .368 if ix<33 else -.367
    fork = broken_line(g,path[ix],(along,-sign*math.copysign(.35,along)),5,.116)
    r = g.uniform(.014,.026) if -100<s.x<100 else g.uniform(.022,.043)
    strength = (.73 if -100<s.x<100 else .88)*g.uniform(.77,1.1)
    if i in (11,13,15):
        r *= 1.42    # Reworked with the full width of the brush
        strength *= 1.19
    caulk(s,path,r,strength)
    caulk(s,fork,r*.75,strength*.83)
    if i%3 != 1:
        j = int(g.integers(6,16))
        k = j+int(g.integers(9,23))
        caulk(s,broken_line(g,path[j],path[k],4,.189),r*.34,strength*.68)
    s.seal *= np.clip(.85+.44*s.noise(19,16)+.38*s.noise(97,73),.13,1.08)


def brush_lift(s,i):
    """A short dark seal where paver lanes part. Spalling starts on one
    side. A blade pushed bitumen across it, missed a strip and lifted.
    Small, dry high spots still come through the tar at the return."""
    j = LIP_BONDS[i]
    overbrush(s,j)
    g = s.rng
    u = s.u
    drift = .043*s.noise(11,1)+.024*s.noise(69,1)
    centre = np.array([(trace_at(s.x+x*s.l,j)-s.y)/s.w for x in u[0]])[None,:]
    v = (s.v-centre)*(1 if i%2 else -1)
    tooth = s.noise(85,71)
    tear = .052*s.noise(15,11)+.031*tooth
    # Wiped band to one side, cut obliquely at the end of the stroke.
    left = -.39-u+v*.14
    end = u-.125+v*.73
    rim = v-.118-drift
    mask = np.maximum(np.maximum(left,end),np.maximum(rim,-v-.038))
    cover = np.clip(.55-(mask+tear)*16.,0.,1.)
    s.patch[:] = cover*(.78+.21*s.noise(22,13))
    s.seal[:] = np.maximum(cover*(.42+.27*tooth),s.seal)
    s.stone[:] = np.clip(1.-np.abs(mask+tear)*10.,0.,1.)*np.clip(tooth+.21,0.,1.)*.84
    # The dark fracture reopens beyond the brush, into the older tar.
    path = broken_line(g,(-.11, .0),(.398,-.286 if not i%2 else .27),6,.083)
    caulk(s,path,.019,.82)
    fork = broken_line(g,path[31],(.409,.07),5,.137)
    caulk(s,fork,.012,.73)
    for _ in range(46):
        x = g.normal(.085,.115)
        y = g.normal(-.093 if not i%2 else .11,.073)
        if max(abs(x),abs(y))<.416:
            s.draw(s.seal,(x,y),(x+.010,y-.002),.002+.017*g.random()**2,.74)
    if i==0:
        # A thin return from the old overband. It passes just inboard of
        # the contact, ending in fractured aggregate, short of the tread.
        path = broken_line(g,(-.113,-.014),(.338,.391),6,.081)
        caulk(s,path,.032,.92)
        old = broken_line(g,path[28],(.408,.118),5,.095)
        caulk(s,old,.017,.68)
        for j in (31,39,42,49,56):
            x0,y0 = path[j]
            for _ in range(18):
                x,y = g.normal(x0,.016), g.normal(y0,.048)
                if max(abs(x),abs(y))<.447:
                    r = g.uniform(.004,.019)
                    s.draw(s.patch,(x,y),(x+.009,y+.005),r*1.54,.59)
                    s.draw(s.seal,(x,y),(x+.009,y+.005),r,.74)
        # Where the seal has been driven back into the road an oblique
        # swath of bleached stone shows through. Let the forks run out
        # into this bare area instead of keeping two continuous lines.
        loss = np.zeros_like(s.stone)
        s.draw(loss,(-.102,-.283),(.205,.166),.203,.98,.47)
        s.draw(loss,(.121,-.199),(.336,.015),.106,.81,.39)
        loss *= np.clip(.98+.46*s.noise(19,9)+.31*s.noise(88,43),.1,1.)
        s.patch *= (1.-loss)*.64
        s.seal *= (1.-loss)*.68
        s.stone[:] = np.maximum(s.stone,.61*loss)
    # The actual sole is on the buff, compacted mix well beyond this joint.
    s.seal *= .82 if i<3 else .90


def drops(s,i):
    """Scattered residue of maintenance and traffic. Isolated dark spits,
    dry-edged, with tiny satellite marks down the line of travel."""
    g = s.rng
    centre = g.uniform(-.117,.117)
    lean = g.uniform(-.32,.32)
    for j in range(4+i%5):
        x = g.uniform(-.381,.38)
        y = centre + lean*x + g.normal(0.,.061)
        if abs(y)>.363:
            y *= .67
        r = g.uniform(.021,.098) if -100<s.x<100 else g.uniform(.036,.194)
        end = (x+r*g.uniform(.17,1.4)/s.l, y+r*g.uniform(-.25,.25)/s.w)
        s.draw(s.patch,(x,y),end,r*1.24,.56,.49)
        s.draw(s.seal,(x,y),end,r,g.uniform(.18,.56),.54)
        for k in range(4):
            a = x+g.normal(-.03,.031)
            b = y+g.normal(0.,.087)
            if max(abs(a),abs(b))<.437:
                s.draw(s.seal,(a,b),(a+.007,b),r*g.uniform(.04,.24),.65,.41)
    s.seal *= (.89+.41*s.noise(34,23)+.26*s.noise(145,81))


# Runs of fretting where water has worked into the bitumen from the
# unbound port edge. Tie the mouths to damaged stations in RIM_BREAKS.
# These stay on the outermost paving pass. A rake has pulled binder back
# along the lip, leaving one long angular return and a finer older one.
EDGE_RETURNS = ((-312.,-19.64,9.4,5.89), (-431.8,-19.64,11.7,5.89),
                (-465.6,-19.64,7.4,5.89), (-510.,-19.64,7.,5.89),
                (-590.,-19.64,9.6,5.89))


def edge_return(s,i):
    x0 = (0.,-.017,.351,0.,0.)[i]
    end = (.327,-.27,-.308,.223,-.249)[i]
    g = s.rng
    top = (.278,.135,.393,.031,.344)[i]
    width = (.082,.105,.073,.063,.079)[i]
    path = broken_line(g,(x0,-.433),(end,top),6,.098)
    branch = broken_line(g,path[33],(-end*.92,g.uniform(-.102,.3)),5,.092)
    for run,scale in ((path,1.),(branch,.59)):
        caulk(s,run,width*scale,.88)
        for a,b in zip(run,run[1:]):
            # Spalled crowns on one side, a remnant of the darker repair
            # on the other. Longer, broken where it joins the outer seam.
            u,v = a
            q = (u+g.normal(0,.014),v+.034)
            s.draw(s.stone,q,(b[0],b[1]+.035),width*g.uniform(1.,3.),.69,.72)
            s.draw(s.patch,(u,v-.022),b,scale*width*g.uniform(2.,4.4),.48,.75)
    caulk(s,broken_line(g,path[21],(-.39,-.327),6,.098),width*.57,.79)
    s.stone *= np.clip(.47+.67*s.noise(14,7)+.36*s.noise(54,42),0.,1.)
    s.stone *= 1.-s.seal
    s.patch *= np.clip(.72+.42*s.noise(16,7)+.25*s.noise(53,38),.12,1.)
    s.seal *= np.clip(.77+.33*s.noise(12,5)+.36*s.noise(64,39),.18,1.)


def atlas():
    # The atlas is generated once at build. Packed PNG, no external paths,
    # no texture re-evaluation, no coincident transparent overlays.
    size = ATLAS_N*TILE_PX
    pixels = np.zeros((size,size,4),dtype='f4')
    specs = []
    # Seed offsets are independent of atlas order. Adding another
    # exposed patch, for example, should not redraw every crack on 23.
    brushes = (
        (1,REPAIRS,patch), (10,RICH,lambda s,i:patch(s,i,True)),
        (13,EXPOSED,exposed), (29,LEAN,lambda s,i:exposed(s,i,True)),
        (31,HOLES,pinholes), (39,CRACKS,crack),
        (50,CROSS,repair_join), (54,BRUSH,overbrush),
        (70,RESURFACE,infill), (90,SPLITS,network),
        (130,LIPS,brush_lift), (140,SPITS,drops),
        (160,EDGE_RETURNS,edge_return),
    )
    for offset,batch,painter in brushes:
        for i,bounds in enumerate(batch):
            row,col = divmod(len(specs)+1,ATLAS_N)   # 0,0 reserved for untouched
            assert row < ATLAS_N, 'Increase ATLAS_N for additional local repairs'
            u,v = col*TILE_PX,row*TILE_PX
            seed = SEAL_SEED+127*(offset+i)
            brush = Stamp(pixels[v:v+TILE_PX,u:u+TILE_PX,:3],bounds,seed)
            painter(brush,i)
            brush.finish()
            x,y,l,w = bounds
            specs.append((x-l*.5,x+l*.5,y,w,(col,row,0.)))
    specs.sort()
    pixels[:,:,3] = 1.
    img = bpy.data.images.new(P+'Seals_stone_cuts', width=size, height=size, alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(pixels.ravel())
    img.update()
    img.pack()
    return img, specs


def masks(g, image):
    # Clamp locally before applying the address, giving each tile an empty
    # border however far each face extends outside the projection along Y.
    coord = g.vector('MAXIMUM', g.attr('Project'),(.004,)*3)
    coord = g.vector('MINIMUM', coord,(.996,)*3)
    coord = g.vector('ADD',coord,g.attr('Tile'))
    address = g.vector('MULTIPLY',coord,(1./ATLAS_N,)*3)
    return g.split(g.texture(image,address))


# In the common field coordinates. The older breaches on the north side
# coincide with losses in the white and crumbled binder in the verge.
# x origin at the asphalt edge, size along, reach inboard, ochre fraction.
PORT_FANS = (
    (-646.7,1.42,2.14,.84),(-606.5,2.71,1.62,.69),
    (-597.9,1.43,1.52,.74),(-548.,4.57,1.26,.46),
    (-538.2,1.85,1.68,.72),(-501.8,1.51,1.87,.78),
    (-470.,3.1,2.36,.87),(-431.,3.24,2.14,.76),
    (-418.,1.97,2.37,.80),(-327.8,2.08,1.95,.73),
    (-312.,3.56,1.39,.62),(-297.8,1.43,1.82,.72),
    (-237.9,1.84,1.39,.79))
NORTH_FANS = (
    (397.,3.32,1.36,.68),(333.,4.62,1.27,.58),(284.,1.99,1.88,.56),
    (240.9,3.3,1.48,.65),(79.,3.01,1.35,.68),(6.,4.61,1.53,.63),
    (-60.,2.14,1.72,.55),(-91.,3.38,1.61,.75),(-145.,5.32,1.96,.52),
    (-186.5,2.9,1.42,.69),(-379.,3.9,1.91,.42))
MARGIN_X = (-678.,446.)
RIM_BREAKS = {
    -1:(-648.,-611.,-590.,-564.,-532.,-510.,-497.,-463.,-451.,-432.,
        -416.,-398.,-374.,-366.,-329.,-312.,-297.,-241.),
     1:(-185.,-160.,-106.,-60.,-53.,-19.,61.6,169.,178.,211.,231.,
        241.6,268.,284.,297.,333.,341.,365.4,379.6,396.,407.)}


def breaks():
    # The broken face turns down in the last unpainted 2 cm. A longer
    # crack and a halo of exposed fines reach in under the edge line.
    rng = random.Random(1973)
    return tuple((sign,x,rng.uniform(.087,.244),rng.uniform(.41,1.28))
                 for sign,xs in RIM_BREAKS.items() for x in xs)


CHIPS = breaks()


def margins():
    """One long address strip for each side, joined at a neutral pixel.
    R is fine red dust, G exposed stone and B the damaged outer mat."""
    w,h = 8192,96
    lo,hi = MARGIN_X
    rng = np.random.default_rng(9009)
    pixels = np.zeros((h*2,w,4),'f4')
    xx = (lo+(hi-lo)*(np.arange(w,dtype='f4')+.5)/w)[None,:]
    d = (np.arange(h,dtype='f4')[:,None]+.5)*(3.20/h)
    for sign,stories in ((-1,PORT_FANS),(1,NORTH_FANS)):
        half = pixels[:h] if sign<0 else pixels[h:][::-1]
        for src,span,reach,cover in stories:
            # The drift enters from disturbed soil or dies against the far
            # chalk. Break at the crest into fingers of different lengths.
            sl = slice(*np.searchsorted(xx[0],[src-19.,src+19.]))
            downwind = xx[:,sl]-src+sign*d*base.WIND[0]/base.WIND[1]
            fan = half[:,sl,0]
            for i in range(6):
                a = rng.uniform(-1.1,1.1) if i else 0.
                b = rng.uniform(.23,.61) if i else 1.
                length = reach*rng.uniform(.75,1.26) if i else reach
                u = (downwind/span-a-d*rng.uniform(-.14,.14))/b
                width = np.clip(1.08-.37*d/length,.22,1.1)
                lip = (u/width)**2+(d/length)**2
                lobe = np.clip((1.17-lip)*1.6,0.,1.)*cover
                np.maximum(fan,lobe,out=fan)
        for side,x,radius,depth in CHIPS:
            if sign!=side:
                continue
            sl = slice(*np.searchsorted(xx[0],[x-9.,x+9.]))
            chip = half[:,sl,2]
            crown = half[:,sl,1]
            gouge = (xx[:,sl]-x)+d*rng.uniform(-1.6,1.9)
            fall = (d/depth)**2
            # Solid broken toe under the chalk. Paler scabs at its head
            # and the long, thin edge left by the old repair brush.
            cut = np.sqrt((gouge/(radius*8.4))**2+fall)
            rough = rng.normal(0.,.077,cut.shape)
            cut += rough+.096*np.sin(gouge*6.+d*3.81)
            np.maximum(chip,np.clip((1.14-cut)*3.2,0.,1.)*.73,out=chip)
            np.maximum(crown,np.clip(1.-np.abs(cut-1.18)*5.,0.,1.)*.71,out=crown)
            if depth>.89:
                q = np.abs(d-.81*depth+.1*np.sin(2.*gouge)+.34*rough)
                ramp = np.clip(1.-np.abs(gouge)/(radius*28.),0.,1.)
                np.maximum(chip,np.clip(1.-q*8.,0.,1.)*ramp,out=chip)
    pixels[:,:,3] = 1.
    img = bpy.data.images.new(P+'Laterite incursions',width=w,height=h*2,alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(pixels.ravel())
    img.update()
    img.pack()
    return img


def shoulder(g,x,y,edge):
    u = g.span(x,*MARGIN_X,.0003,.9997)
    half = g.mul(g.scalar('SIGN',y),g.span(edge,base.EDGE-3.2,base.EDGE,0.,.497))
    uv = g.plugs(g.node('CombineXYZ'),u,g.add(half,.5),0.)
    return g.split(g.texture(margins(),uv))


def shifting_fines(g):
    """Only the loose surface dust moves within the deposit. The chip
    pattern underneath it, the footprint and the camera share no texture
    offset. The bed itself is still entirely on BASE_Field."""
    # Gentle, uneven creep of dry fines towards 020 in the surface layer.
    # The inlet end of each fan stays tied to its patch of disturbed soil.
    sweep = g.node('VectorMath','Loose red fines')
    sweep.operation = 'SUBTRACT'
    g.plug(g.co,sweep.inputs[0])
    offset = sweep.inputs[1]
    for f,seconds in ((-12,-.03),(43,.46),(86,.69),(113,.91),
                      (130,1.23),(163,1.42),(198,1.88),(256,2.11),
                      (295,2.47),(387,3.18)):
        offset.default_value = tuple(seconds*a for a in base.WIND)
        offset.keyframe_insert(data_path='default_value',frame=f)
    g.nt.animation_data.action.name = P+'Laterite in the wind'
    base.sync(g.nt)
    turn = g.node('Mapping','Wind on the lip')
    turn.inputs['Rotation'].default_value = (0.,0.,-math.atan2(base.WIND[1],base.WIND[0]))
    g.plug(sweep.outputs[0],turn.inputs['Vector'])
    grains = g.noise((.83,4.3,1.),2.1,'Loose dust streaks',coord=turn.outputs[0])
    return g.span(grains,.329,.661,.51,1.14)


def windblown(g, x, y, fade, roller):
    """Hot wind off the red shoulder and over the exposed runway ends."""
    edge = g.scalar('ABSOLUTE',y)
    # A little more silt on the upwind (port) side. Vary its reach with
    # the ground, leaving clean stretches between the longer tongues.
    # Across the wind the tongues are short. Along it they taper for
    # several metres. Keep the strongest ochre next to the soil.
    turn = g.node('Mapping','Across field wind')
    turn.inputs['Rotation'].default_value = (0.,0.,-math.atan2(base.WIND[1],base.WIND[0]))
    g.plug(g.co,turn.inputs['Vector'])
    fans = g.noise((.097,.52,1.),3.15,'Shoulder wash',rough=.52,coord=turn.outputs[0])
    drift = g.mad(fans,.83,g.mad(roller,.21,g.mul(fade,.66)))
    depth = g.span(drift,.661,1.064,.03,4.55)
    wind = g.span(y,-base.EDGE,base.EDGE,1.,.69)
    rim = g.add(edge,g.mul(depth,wind))
    side = g.span(rim,base.EDGE-.83,base.EDGE+1.98,.0,.92,'Winnowed fines')
    side = g.mul(side,g.span(edge,base.EDGE-4.6,base.EDGE,.03,1.))
    side = g.mul(side,g.span(roller,.29,.673,.65,1.))
    end = g.scalar('MINIMUM',g.scalar('SUBTRACT',base.THRESHOLD,x),g.add(x,-base.END))
    lip = g.span(end,0.,6.6,1.02,0.)
    tongue = g.noise((.294,.97,1.),3.9,'Silt at the header')
    gust = g.span(g.mad(roller,.32,tongue),.43,.88,.21,1.)
    fan = g.span(g.mul(lip,gust),.092,.83,0.,.82)
    wash, exposed, broken = shoulder(g,x,y,edge)
    loose = shifting_fines(g)
    wash = g.mul(wash,loose)
    # Between individual fans the dense red apron stops near the paint.
    # Keep the underlying seal visible through the thinnest silt.
    side = g.mul(side,g.span(fans,.398,.61,.075,.72))
    drift = g.scalar('MAXIMUM',g.scalar('MAXIMUM',side,wash),fan)
    return drift, exposed, g.mul(broken,g.mad(drift,-.49,1.))


def screed(g, left, right, roller, tooth, pale):
    """Coarser, open mix at a paver extension. A roller overlaps the
    preceding run on one side. Follow its actual crooked edge, with small
    stretches of darker, smooth binder where the roller hit it twice."""
    supply = g.noise((.061,.79,1.), 2.15, 'Segregated loads', colour=True)
    rake, hot, stop = g.split(supply)
    weave = g.mad(tooth,.104,g.mad(roller,.293,-.1985))
    side = g.add(left,weave)
    # Some loads have almost no distinct margin, others spread out.
    width = g.span(rake,.34,.68,.057,.75,'Overlap width')
    rolled = g.span(g.scalar('SUBTRACT',side,width),-.08,.069,1.,0.)
    pressure = g.span(hot,.389,.604,.0,.32)
    strip = g.mul(rolled,pressure)
    # Slightly lighter transition where stone has segregated towards the
    # other side of the pass. Its width is unrelated to the roller lap.
    open_edge = g.span(g.add(right,weave),.02,.82,1.,0.)
    chalk = g.mul(open_edge,g.span(stop,.37,.69,.0,.205))
    return g.mul(g.scalar('SUBTRACT',chalk,strip),g.mad(pale,-.89,1.))


def sealed_reach(g,x,y,roller):
    """The inner passes beyond touchdown have had a later reseal.
    Its coarser borders weather out before the dense strip down the middle."""
    station = g.scalar('ABSOLUTE',g.add(x,-RESEAL_CENTRE_X))
    extent = g.span(station,RESEAL_HALF_LENGTH,RESEAL_HALF_LENGTH+RESEAL_TAPER,
                    LATER_SEAL,0.,'Later binder')
    radius = g.scalar('ABSOLUTE',y)
    edge = g.add(radius,g.mad(roller,3.7,-1.85))
    return g.mul(extent,g.span(edge,1.85,8.40,1.,0.))


def scour(g, x, y, dry, val, height, bleed, bright, cut):
    """Drag across the hard stone tips leaves a broken polish in short
    splinters. Softer strips of mastic between them have lost some fines.
    Both effects follow the mineral substrate beneath later deposits."""
    # Broadest wear just inside the line of the mains. Fade either side
    # of the landing and braking reaches, leave newer material protected.
    across = g.scalar('ABSOLUTE',g.add(g.scalar('ABSOLUTE',y),-3.34))
    along = g.scalar('ABSOLUTE',g.add(x,245.))
    traffic = g.mul(g.span(across,.5,3.48,1.,0.),g.span(along,339.,531.,1.,0.))
    load = g.mad(traffic,SCOURED_GAIN,.12)
    load = g.mul(load,g.mad(cut,-.76,g.mad(bright,.12,1.)))
    # Compaction varies over a few decimetres. A little tortuosity and
    # width variation prevent the furrows forming a regular comb.
    bed = g.noise((1.27,16.7,1.),2.4,'Compaction',colour=True)
    _, peel, press = g.split(bed)
    coords = g.vector('MULTIPLY',g.co,(2.94,123.,1.))
    offset = g.vector('MULTIPLY_ADD',bed,(.31,2.19,0.),coords)
    drag = g.noise(1.,2.03,'Scoured mastic',rough=.41,coord=offset)
    chip = g.mad(drag,.87,g.mul(peel,.13))
    eroded = g.span(chip,.373,.45,1.,0.)
    polish = g.span(chip,.558,.666,0.,1.)
    force = g.mad(press,.56,g.mul(bleed,.44))
    strong = g.mul(load,g.span(force,.377,.625,.06,1.16))
    dark = g.mul(eroded,g.mul(strong,g.mad(height,-.49,1.)))
    pale = g.mul(polish,strong)
    # Bleach and smooth the exposed crowns only. Binder at the bottom
    # stays dark even in the brightest parts of the passing strip.
    pale = g.mul(pale,g.mad(height,.9,.10))
    val = g.mul(val,g.mad(dark,-.89,1.))
    val = g.mad(pale,1.47,val,'Open chippings')
    dry = g.mad(pale,-.264,g.mad(dark,.063,dry))
    return dry,val


def weathering(g, lot, left, right, x, y, pale, dry, bright, cut, height):
    """Material over a few metres to a few paver loads. Low-frequency
    bands stay legible when the shutter collects a metre of pavement."""
    fade = g.noise((.069,.309,1.), 3.5, 'Sunning')
    roller = g.noise((.51,1.65,1.), 3.6, 'Roller')
    tooth = g.noise((3.84,14.,1.), 3.1, 'Dragged fines')
    val = g.span(fade,.285,.715,.872,1.122)
    val = g.mul(val,g.span(roller,.25,.75,.79,1.21))
    val = g.mul(val,g.span(tooth,.25,.75,.82,1.18))
    # Intermittent pockets of segregated aggregate at the scale of a
    # shovel load. The oblique leading edge of a loss is the darkest,
    # followed by a few pale coarse tongues in the direction of rolling.
    m = g.node('Mapping','Drags under the screed')
    m.inputs['Rotation'].default_value[2] = -.32
    g.plug(g.co,m.inputs['Vector'])
    drag = g.noise((.64,2.49,1.),2.35,'Fretted banks',coord=m.outputs[0])
    edge = g.mad(tooth,.14,g.mad(roller,.21,drag))
    # The quieter stretch inside the threshold sees far less braking.
    traffic = g.span(x,74.,239.,1.,.51,'Loading before the aim point')
    worn = g.mul(traffic,g.span(edge,.763,.845))
    chipped = g.mul(traffic,g.span(edge,.544,.452))
    val = g.mul(val,g.mad(worn,-.43,g.mad(chipped,.36,1.)))
    dry = g.mad(worn,.081,g.mad(chipped,-.056,dry))
    lap = screed(g,left,right,roller,tooth,pale)
    val = g.mul(val,g.add(1.,lap))
    dry = g.mad(lap,.24,dry)
    val = g.mad(pale,PALE_GAIN,val, 'Chalkier reach')
    val = g.mul(lot,val)
    # Unequal compaction under the screed. Leave strands of dark mastic
    # between runs of fines. The long broken threads survive the shutter.
    bleed = g.noise((1.14,6.,1.), 2.8, 'Flushing bands')
    threads = g.noise((4.32,92.,1.), 2.1, 'Pressed fines')
    dense = g.mad(threads,.705,g.mul(bleed,.295))
    mastic = g.span(dense,.31,.456,1.,0.,'Intermittent mastic')
    # Fresher sections hold more binder. Where the top has worn off,
    # stone is less veiled and the hot-mix streaks are sparse.
    flush = g.span(fade,.284,.685,1.19,.505)
    flush = g.mad(bright,-.43,g.mad(cut,.173,flush))
    mastic = g.mul(mastic,flush)
    val = g.mul(val, g.mad(mastic,-.53,1.))
    dry = g.mad(mastic,-.083,dry)
    dry = g.add(dry,g.span(roller,.27,.675,-.091,.068))
    # Contact polishing under repeated traffic, strongest on the main
    # trafficked strip. No painted dark tracks here, those are in RUBBER.
    path = g.span(g.scalar('ABSOLUTE',y),1.6,6.6,1.,0.)
    dry = g.mad(path,-.068,dry)
    dry,val = scour(g,x,y,dry,val,height,bleed,bright,cut)
    val = g.mul(val, g.span(bleed,.28,.72,.85,1.15))
    reseal = sealed_reach(g,x,y,roller)
    val = g.mul(val,g.mad(reseal,-1.,1.))
    dry = g.mad(reseal,-.19,dry)
    dust, lime, spall = windblown(g,x,y,fade,roller)
    pocks = ravelling(g,fade,roller,tooth,cut)
    # A pitted strip catches less sky at low angles. Affected material
    # also becomes slightly rougher, without changing the contact height.
    val = g.mul(val,g.mad(pocks,-1.,1.082))
    dry = g.mad(pocks,.15,dry)
    return val, dry, fade, dust, pocks, lime, spall


def wearing_course(image):
    g = Graph('Sunworn mineral mix')
    left, right, lot = g.split(g.attr('Batch'))
    inner, pale, grey = g.split(g.attr('History'))
    x, y, _ = g.split(g.co)
    grain, dry, height = stone(g)
    # A soft, bleached reach under the first shadow, in the neighbouring
    # rubber package's window. Leave the running shadow to the real light.
    narrow = g.span(g.scalar('ABSOLUTE',g.add(y,-base.HALF_TRACK)), .65,2.25, 1.,0.)
    pale = g.mul(pale,narrow)
    seal, bright, cut = masks(g,image)
    bond = joints(g,left,right,inner,pale,cut,height,x)
    val,dry,fade,dust,pocks,lime,spall = weathering(g,lot,left,right,x,y,pale,dry,bright,cut,height)
    bright = g.scalar('MAXIMUM',bright,lime)
    seal = g.scalar('MAXIMUM',seal,spall)
    mineral = g.mix(g.span(fade,.34,.66), shared._linear(GREY),
                    shared._linear(OXIDE), 'Cooled and sun struck')
    # Oxidation on the thin side of the grey pass. Let the original buff
    # mix show through where the resurfacing has broken off in flakes.
    feather = g.add(left,g.mad(fade,7.2,-3.6))
    thin = g.mul(grey,g.span(feather,.18,2.4,1.,0.))
    val = g.mad(thin,.194,val)
    mineral = g.mix(g.scalar('SUBTRACT',grey,thin),mineral,
                    shared._linear(COOL_LOT),'Later batch')
    mineral = g.mix(dust,mineral,shared._linear(DUST),'Margin soils')
    mineral = g.mix(g.mul(cut,1.07),mineral,shared._linear('#44403D'),'Pavement cut back')
    mineral = g.mix(g.mul(bright,.73),mineral,shared._linear('#BCB6AB'),'Old aggregate showing')
    # Binder-rich inserts hide some of the bright crowns. The surrounding
    # exposed patches keep the sharpest contrast and the most relief.
    reveal = g.mad(cut,-.306,g.mad(bright,.086,STONE_GAIN))
    reveal = g.mad(dust,-.172,reveal)
    tone = g.mix(reveal, val, grain, 'Matrix', 'MULTIPLY')
    albedo = g.vector('MULTIPLY', mineral, tone)
    albedo = g.vector('MAXIMUM', albedo, (.019,.018,.017))
    albedo = g.vector('MINIMUM', albedo, (.836,.834,.81))
    bond = g.scalar('MAXIMUM',bond,seal)
    bond = g.mul(bond,g.mad(bright,-.79,1.))
    dry = g.mad(cut,.02,g.mad(dust,.074,dry))
    # Abrasion will burnish the tops of the harder pebbles. A slanting
    # look across the lane picks up occasional bright splinters amidst
    # the rougher, cooler joints, even in the travelling shade.
    crowns = g.mul(g.span(height,.83,.997),g.span(grain,1.32,2.1))
    tops = g.mul(crowns,g.mad(pocks,-1.,1.))
    dry = g.mad(tops,-.127,g.mad(bright,.048,dry))
    albedo = g.mix(bond,albedo,shared._linear(BINDER), 'Sealant in the recess')
    dry = g.scalar('MAXIMUM',.419,g.mad(bond,-.076,dry))
    # Aged tar is abraded and peppered with mineral fines. The coarse
    # shoulders in particular return less bright sky than the stone tops.
    glazed = g.scalar('MAXIMUM',bond,cut)
    specular = g.mad(g.mul(tops,g.mad(glazed,-1.,1.)),.18,.42)
    g.plug(g.mad(glazed,-.217,specular),g.bs.inputs['Specular IOR Level'])
    relief = g.mad(cut,-.34,g.mad(bright,.287,1.))
    height = g.mul(relief,height)
    height = g.mad(pocks,-.66,height)
    height = g.mad(bond,-.57,height)
    return g.finish(albedo,dry,height,.00248)


def sides():
    g = Graph('Shattered edge')
    n = g.noise(67., 3.8, 'Exposed mix')
    streak = g.noise((.128,1.15,1.),2.75,'Silt trapped under the lip')
    chip = g.mix(n,shared._linear('#53443A'),shared._linear('#A28D76'))
    mat = g.mix(g.span(streak,.333,.585),chip,shared._linear('#C68C63'))
    return g.finish(mat,.83,n,.006)


def stations(extra):
    """Station sampling concentrates on camera paths. Insert hard UV cuts."""
    pieces = [(base.END,-670.,5.3),(-670.,-215.,.86),(-215.,119.,.31),
              (119.,base.THRESHOLD,.37)]
    extra = list(extra)
    for _,x,r,_ in CHIPS:
        for frac in (-1.06,-.77,-.37,0.,.19,.69,1.04):
            v = x+r*frac
            if all(abs(v-c)>.009 for c in extra):
                extra.append(v)
    xs = set(extra)
    for a,b,d in pieces:
        for x in np.linspace(a,b,math.ceil((b-a)/d)+1):
            if all(abs(c-x) > .021 for c in extra):
                xs.add(float(x))
    return sorted(xs)


def eroded_edge(rng, x, sign):
    """Meet the shoulder exactly. A little slumped lip with chips, all
    outside the paint. The edge line comes to 20 mm from the saw face."""
    outer = sign*base.EDGE
    allowance = base.EDGE-(base.EDGE_LINE+base.EDGE_WIDTH*.5)
    # Long stretches slumped into the soil. Keep the sharper cuts where
    # wash removed the fines and exposed the aggregate below the lip.
    packed = base.smooth(.55+.46*math.sin(.256*x+sign*7.3)+.22*math.sin(.74*x))
    rough = .15+.77*(rng.random()**2)
    roll = rough+(.975-rough)*packed
    # Occasional undercut bites in the face. Kept between the nominal
    # outside of the white and the exact join with the shoulder at -12 mm.
    bite = max((1.-abs(x-c)/r for s,c,r,_ in CHIPS if s==sign and abs(x-c)<r),
               default=0.)**.35
    roll += bite*(1.-roll)
    tread = sign*allowance*roll
    position = rng.uniform(.21,.72)
    nose = outer-tread*position
    drop = rng.uniform(.19,.89)
    drop += (1.-position-drop)*packed*.92
    drop += (.98-drop)*bite
    z = base.BED_Z+(base.SHOULDER_Z-base.BED_Z)*drop
    return [(outer,base.BED_Z-DEPTH),(outer,base.SHOULDER_Z),
            (nose,z),(outer-tread,base.BED_Z)]


def profile(x,rng):
    trace = eroded_edge(rng,x,-1)
    for i in range(N_BONDS):
        trace.append((trace_at(x,i)+rng.uniform(-.0045,.0045),base.BED_Z))
    trace.extend(reversed(eroded_edge(rng,x,1)))
    return [(x,y,z0) for y,z0 in trace]


def loads(xs):
    """Separate loads of aggregate, overlapped and rolled together."""
    rng = random.Random(MIX_SEED)
    values = []
    for mean in BATCH:
        x = base.END-4.
        cuts,tones = [x],[mean]
        while x<base.THRESHOLD:
            x += rng.uniform(17.,61.)
            cuts.extend([x,x+rng.uniform(.55,5.6)])
            tones.extend([tones[-1],mean*rng.uniform(.843,1.12)])
        values.append(np.interp(xs, cuts, tones))
    return np.stack(values,axis=-1)


def course_mesh(collection, top, edge, repairs=()):
    """Weld the seven courses and both edge arrises. Use corner attributes so
    mix and paving distances can change right on a cold joint without a gap."""
    rng = random.Random(EDGE_SEED)
    xs = stations([x for patch in repairs for x in patch[:2]])
    # Split projections by lane, reserving 12 cm either side for the
    # wander of a cold joint. One filtered atlas sample even where
    # multiple courses were repaired at the same station.
    by_lane = {}
    bounds = (-base.EDGE,)+BONDS+(base.EDGE,)
    for j,(l,r) in enumerate(zip(bounds,bounds[1:])):
        local = [p for p in repairs if p[2]+.5*p[3]>l-.12 and p[2]-.5*p[3]<r+.12]
        assert all(a[1]<=b[0] for a,b in zip(local,local[1:])), f'Overlapping repairs on course {j}'
        by_lane[j] = iter(local)
    active = {j:next(seq,None) for j,seq in by_lane.items()}
    profiles = [profile(x,rng) for x in xs]
    batches = loads(xs)
    width = len(profiles[0])
    vertices = [v for row in profiles for v in row]
    faces = []
    data = {'Batch':[], 'History':[], 'Project':[], 'Tile':[]}
    fill = []

    def face(ids, lane=None, stamp=None):
        faces.append(ids)
        if lane is None:
            for v in data.values():
                v.extend([(0.,0.,0.)]*len(ids))
            fill.append(1)
            return
        fill.append(0)
        for j,id0 in enumerate(ids):
            x,y,_ = vertices[id0]
            if stamp:
                lo,hi,y0,w,tile = stamp
                uv = ((x-lo)/(hi-lo),.5+(y-y0)/w,0.)
            else:
                tile = uv = (0.,0.,0.)
            data['Project'].append(uv)
            data['Tile'].append(tile)
            row = id0//width
            a = profiles[row][lane+RIM_VERTS-1][1]
            b = profiles[row][lane+RIM_VERTS][1]
            left = y-a if lane>0 else 10.
            right = b-y if lane<N_BONDS else 10.
            batch = batches[row,lane]
            data['Batch'].append((left,right,batch))
            pale = 1.-base.smooth((abs(x-PALE_CENTRE_X)-PALE_HALF_LENGTH)/PALE_TAPER)
            join = lane-int(j<2)
            data['History'].append((float(join in FRETTED),pale,float(lane==GREY_PASS)))

    for i in range(len(xs)-1):
        mid = (xs[i]+xs[i+1])/2.
        for j,seq in by_lane.items():
            if active[j] and active[j][1]<mid:
                active[j] = next(seq,None)
        for j in range(width):
            a,b = i*width+j, i*width+(j+1)%width
            lane = j-RIM_VERTS+1
            if not 0<=lane<N_COURSES:
                lane = None
            stamp = active.get(lane)
            if stamp and stamp[0]>mid:
                stamp = None
            face((a,a+width,b+width,b),lane,stamp)
    face(tuple(range(width)))             # x = END
    face(tuple(reversed(range(len(vertices)-width,len(vertices)))))
    me = bpy.data.meshes.new(P+'Seven courses')
    me.from_pydata(vertices, [], faces)
    me.materials.append(top)
    me.materials.append(edge)
    me.polygons.foreach_set('material_index', np.array(fill,dtype='i4'))
    for name,values in data.items():
        layer = me.attributes.new(P+name,'FLOAT_VECTOR','CORNER')
        layer.data.foreach_set('vector',np.array(values,dtype='f4').ravel())
    me.update()
    ob = bpy.data.objects.new(P+'RW23_WearingCourse',me)
    collection.objects.link(ob)
    ob.parent = base.field()
    return ob


def build():
    assert N_COURSES == N_BONDS+1
    collection = bpy.data.collections.new(ID)
    bpy.context.scene.collection.children.link(collection)
    bitmap, repairs = atlas()
    course_mesh(collection, wearing_course(bitmap), sides(), repairs)
