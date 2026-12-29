"""Fort-Lamy 23 • swept hardpan, intermittent rains and unlit edge fittings.

All distances in BASE_Field space. d runs OUT from the bitumen on each side.
The opening sees the + side from x440 to 120. The long lens skims -700..-210
on port, looking across to the + side from x-600 to +180.

Each side is one joined height field, with masks on the vertices for
drainage, pasture, vehicle wear and shoulder breakup. _soil grades those
masks at the finer scales. For a different exposure, adjust OVERRUN and
ALLUVIUM first, then the hardpan and shoulder colours in _soil.
All placements below use field x and offset d from the pavement edge,
except the installed hardware which uses base.EDGE_POSTS and base.POST_Y.
Meshes stay instanced and use that same moving frame of reference.

Edit the feature lists for hand-placed details. Their lengths are the
counts. Seeds for distribution are separate from seeds for model geometry.
The first copy of each prototype is included in every placement total.
No lights, handlers, render setting changes or animation of the parent.

"""
import math
from functools import lru_cache
from math import pi, sin, cos, sqrt
from random import Random
import bpy
from mathutils.bvhtree import BVHTree
import base as B
import craft
from shared import _linear, COPPER, ENAMEL

SEED = 376072
PHOTO = True   # the only packed asset, for small intrusions in the gravel
# End and lateral joins in sRGB, checked against the HORIZON clearing.
OVERRUN = ('#845B3E','#CA9360')
ALLUVIUM = ((.33,'#655D33'),(.45,'#786431'),(.508,'#967035'),(.56,'#AD804D'),(.74,'#C89B67'))
SIDES = (1, -1)
SPAN = B.VERGE_OUT - B.EDGE
N_TUFTS, TUFT_VARIANTS, SCRUB_VARIANTS = 1800, 12, 10
TUFT_GREEN, STUBBLE_DRY = 8, 7    # variant indices at the palette breaks
STEM_PATCHES, PATCH_SIZE = (8,18), (6,21)
SCRUB_PER_CLUMP, WEEDS_PER_FOOT = (4,10), (2,6)
N_STONE_VARIANTS = 9
SWARD_VARIANTS = 11
N_WEED_VARIANTS = 6
FOOT_VARIANTS, HEAD_VARIANTS = 5, 4
SEED_GROUND, SEED_GEAR, SEED_CRUST = SEED+301, SEED+85, SEED+449
SEED_STRAW, SEED_CUT, SEED_SCRUB, SEED_GRIT = SEED+81, SEED+211, SEED+69, SEED+30
SEED_FOOT, SEED_TUFT, SEED_SWARD = SEED+81, SEED, SEED+809
SEED_BRUSH, SEED_STONE = SEED+130, SEED+194
WINDROW_DENSITY = 26.
EDGE_DENSITY = 12.
GRIT_RUNS = ((1,110,B.THRESHOLD),(-1,-656,-201),(1,-203,105))

# Short leeward ridges. The sand can stand a few centimetres above
# the worn lip but never crosses the runway boundary. Half-lengths,
# perpendicular throw, peak build-up in metres.
DRIFTS = {
    -1: ((-244,2.5,1.1,.06),(-255,4.3,1.7,.082),(-278,1.9,.65,.076),
         (-308,5.6,1.45,.068),(-321,1.6,.89,.082),(-343,3.7,1.15,.061),
         (-347,1.9,.79,.076),(-366,4.3,1.35,.054),(-391,3.7,.73,.092),
         (-409,2.4,1.2,.086),(-414,1.9,1.,.055),(-426,4.6,1.71,.09),
         (-452,3.6,1.38,.086),(-472,2.2,.66,.077),(-492,4.7,1.37,.047),
         (-519,6.4,1.6,.077),(-535,3.6,.65,.079),(-564,1.9,1.3,.068),
         (-579,3.8,.75,.068),(-612,3.2,1.1,.08),(-631,4.5,.95,.065),
         (-635,1.7,.86,.073),(-654,4.,1.63,.049)),
    1: ((-544,6.,1.1,.071),(-482,4.,1.4,.081),(-412,5.5,.95,.068),
        (-364,4.,1.6,.069),(-318,4.6,1.2,.053),(-254,5.3,1.,.081),
        (-225,3.8,1.32,.056),(-103,4.3,1.18,.084),(41,3.4,1.67,.078),
        (154,2.7,1.24,.079),(209,4.2,1.37,.064),(268,3.6,1.54,.071),
        (301,3.7,1.62,.086),(346,3.8,1.21,.075),(388,2.1,1.6,.068),
        (419,3.7,1.15,.06))}
JOINTS = {-1:(-251,-276,-315,-338,-340,-392,-405,-431,-446,-470,-514,-551,-585,-620),
           1:(-342,-301,222,288,380,417)}

# The remains of the sprayed binder at a few failed stretches.
# Side, field x along the edge, number of exposed fragments from that point.
CRUST = ((1,415,11), (1,392,14), (1,373,8), (1,358,9), (1,329,7),
         (1,319,6), (1,297,13), (1,281,16), (1,234,8), (1,211,9),
         (1,166,11), (1,124,8), (1,-53,10), (-1,-295,9), (-1,-496,7),
         (1,411,9), (1,425,8), (1,304,6), (1,272,7),
         (-1,-612,5), (-1,-464,7), (-1,-431,7), (-1,-275,6))
# Signed side, x, distance from edge, two radii. The sparse port growth
# stays below axle height. Wettest spots collect along the cut banks.
ISLANDS = (
    (1, 412, 8, 15, 2.2), (1, 372, 15.2, 23, 4.3), (1, 346, 6.8, 22, 2.4),
    (1, 302, 10, 21, 3.1), (1, 282, 23, 35, 6.9), (1, 241, 7, 17, 1.9),
    (1, 194, 12, 14, 3.5), (1, 111, 8.6, 17, 2.2), (1, 68, 22, 26, 6.7),
    (1, -11, 11, 21, 3.1), (1, -102, 33, 51, 11), (1, -163, 8.2, 29, 2.4),
    (1, -214, 20, 42, 6), (1, -261, 54, 65, 15), (1, -302, 9, 23, 3.2),
    (1, -343, 26, 44, 7), (1, -420, 13, 45, 4.3), (1, -493, 32, 42, 7.2),
    (1, -534, 7, 19, 2), (-1, 359, 9, 31, 4), (-1, -275, 12, 25, 3.8),
    (-1, -391, 16, 46, 5.7), (-1, -482, 8.1, 26, 1.7), (-1, -615, 13, 40, 4))
SCORCHED = {1, 5, 7, 10, 13, 15, 20, 22}
# small clusters, tucked up against the deeper swale or the plain beyond
BRUSH = ((1,403,22), (1,363,14), (1,298,11.6), (1,264,27), (1,210,15),
         (1,127,25), (1,49,12), (1,-45,19), (1,-116,45), (1,-188,15),
         (1,-221,28), (1,-284,13), (1,-366,32), (1,-407,15), (1,-481,20), (-1,336,31))
# Wash from the road broadens downhill. side, x of source, run, final half-width, skew
FANS = ((1,424,7,5,-.61),(1,395,13,7,.16),(1,376,9,3,.68),(1,322,15,7,-.46),
        (1,284,12,5,.62),(1,266,7,4,-.25),(1,227,12,6,.3),(1,169,11,5,-.24),
        (1,78,8,5,.05),(1,-60,13,8,.74),(1,-147,10,6,.46),(1,-253,16,7,-.41),
        (1,-379,14,5,-.33),(-1,360,11,5,-.25),(-1,-312,8,6,.58),
        (-1,-431,14,8,-.86),(-1,-591,10,6,.11))
WASHOUTS = {1,4,7,11,14,15}
SLUMPS = ((1,333,13),(1,221,9),(-1,-401,9),(-1,-474,12),(-1,-559,8))
WINDROWS = ((1,399,29,.47), (1,333,16,2.9), (1,286,26,.38), (1,235,34,3.4), (-1,-396,52,.78))
# Side, start, finish, distance, drift, bend. Smooth signed distances are
# interpolated by Cycles. Narrow wheel lines don't need centimetre geometry.
RUTS = ((1,147,260,5.3,-1.3,.66),(1,279,418,4.2,1.6,-.5),
        (1,-296,34,6.1,1,.96),(-1,-660,-239,5.3,-.47,.3))
PATHS = ((1,351,437,14,4,1.3),(1,185,328,16,-3,2.8),
         (1,-85,128,11.6,4.1,-2),(1,-561,-127,22,-6,3.3),
         (-1,-465,-264,14,-3.1,-2.3),(-1,-668,-501,11,3.3,2.3))
TURNS = ((1,389,414,5,9,-1.95),(1,314,342,5.1,9.5,-2.5),(1,199,219,14,-9,-1.4),
         (-1,-468,-445,5.2,9.1,-2.2),(-1,-349,-311,13,-8,1.5))
# (side, station index from threshold) • actual locations always from base.
NEW_FEET = {(1,1), (1,4), (-1,13), (1,15)}
TILTS = {(1,2), (-1,11), (1,13)}
PAINTED = {(1,2), (-1,14)}
PRIMED = {(1,11), (-1,12)}
WEEDS = {(1,i) for i in (0,1,3,4,6,7,8,11,13,16)} | {(-1,i) for i in (2,12,14,17)}


def _mesh(name, vertices, faces, mats=(), ids=None):
    me = bpy.data.meshes.new('VERGE_'+name)
    me.from_pydata(vertices, [], faces)
    for m in mats:
        me.materials.append(m)
    if ids is not None:
        me.polygons.foreach_set('material_index', ids)
    me.update()
    return me


def _place(c, me, position=(0,0,0), rotation=(0,0,0), scale=(1,1,1)):
    ob = bpy.data.objects.new(me.name, me)
    c.objects.link(ob)
    ob.parent = B.field()
    ob.location, ob.rotation_euler, ob.scale = position, rotation, scale
    return ob


def _attribute(mesh, name, seq, typ='FLOAT_VECTOR'):
    a = mesh.attributes.new('VERGE_'+name, typ, 'POINT')
    if typ == 'FLOAT_VECTOR':
        a.data.foreach_set('vector', [v for xyz in seq for v in xyz])
    else:
        a.data.foreach_set('value', seq)


def _breeze(me, angles, node, link, turn, amount):
    """Native field evaluation, no driver. A patch of wind moves from 200°
    and increases the downwind lean. Each stalk pivots about its own root.
    """
    ux,uy=[n/B.WIND_SPEED for n in B.WIND[:2]]
    axes=[(sin(a)*ux-cos(a)*uy,cos(a)*ux+sin(a)*uy,0.) for _,_,a in angles]
    _attribute(me,'downwind',axes)
    wind=node('GeometryNodeInputNamedAttribute',-855,-432)
    wind.data_type='FLOAT_VECTOR'
    wind.inputs['Name'].default_value='VERGE_downwind'
    time=node('GeometryNodeInputSceneTime',-1600,-574)
    pos=node('GeometryNodeInputPosition',-1400,-413)
    travel=node('ShaderNodeVectorMath',-1400,-574)
    travel.operation='SCALE'
    travel.inputs[0].default_value=B.WIND
    link(time.outputs['Seconds'],travel.inputs['Scale'])
    co=node('ShaderNodeVectorMath',-1210,-444)
    co.operation='SUBTRACT'
    link(pos.outputs[0],co.inputs[0])
    link(travel.outputs[0],co.inputs[1])
    gust=node('ShaderNodeTexNoise',-1025,-444)
    gust.inputs['Scale'].default_value=.44
    gust.inputs['Detail'].default_value=2.
    link(co.outputs[0],gust.inputs[0])
    angle=node('ShaderNodeMath',-850,-625)
    angle.operation='MULTIPLY_ADD'
    link(gust.outputs[0],angle.inputs[0])
    angle.inputs[1].default_value=amount
    angle.inputs[2].default_value=-.45*amount
    delta=node('ShaderNodeVectorMath',-645,-430)
    delta.operation='SCALE'
    link(wind.outputs[0],delta.inputs[0])
    link(angle.outputs[0],delta.inputs['Scale'])
    total=node('ShaderNodeVectorMath',-430,-200)
    total.operation='ADD'
    link(turn,total.inputs[0])
    link(delta.outputs[0],total.inputs[1])
    return total.outputs[0]


def _scatter(c, name, variants, points, bend=0.):
    """One visible source of each mesh. Reset Children strips its transform.
    Pool is a second reference to those same placed objects, outside the scene.
    Each point is (variant, location, rotation, scale). No realized instances.
    """
    if not points:
        return
    pool = bpy.data.collections.new('VERGE_'+name+'_sources')
    # Separate Children orders by object name, independently of insertion.
    used = sorted(set(p[0] for p in points), key=lambda i: variants[i].name)
    index = {i:k for k,i in enumerate(used)}
    placed = set()
    rest = []
    for i, loc, rot, scale in points:
        if i not in placed:
            placed.add(i)
            pool.objects.link(_place(c, variants[i], loc, rot, scale))
        else:
            rest.append((index[i], loc, rot, scale))
    if not rest:
        bpy.data.collections.remove(pool)
        return
    ids, pos, rot, scale = zip(*rest)
    me = _mesh(name, pos, [])
    _attribute(me, 'variant', ids, 'INT')
    _attribute(me, 'turn', rot)
    _attribute(me, 'size', scale)
    ob = _place(c, me)
    ng = bpy.data.node_groups.new('VERGE_'+name, 'GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):
        ng.interface.new_socket(name='Geometry', in_out=io, socket_type='NodeSocketGeometry')
    def node(t,x,y):
        n = ng.nodes.new(t)
        n.location = (x,y)
        return n
    inp = node('NodeGroupInput', -470, 200)
    out = node('NodeGroupOutput', 250, 200)
    inst = node('GeometryNodeInstanceOnPoints', 0,200)
    info = node('GeometryNodeCollectionInfo', -470,0)
    info.inputs['Collection'].default_value = pool
    info.inputs['Separate Children'].default_value = True
    info.inputs['Reset Children'].default_value = True
    inst.inputs['Pick Instance'].default_value = True
    link = ng.links.new
    link(inp.outputs[0],inst.inputs['Points'])
    link(info.outputs[0],inst.inputs['Instance'])
    for k, (tag, socket) in enumerate((('variant','Instance Index'),('turn','Rotation'),('size','Scale'))):
        a = node('GeometryNodeInputNamedAttribute', -230,20-166*k)
        a.data_type = 'INT' if k==0 else 'FLOAT_VECTOR'
        a.inputs['Name'].default_value = 'VERGE_'+tag
        v=a.outputs[0]
        if bend and tag=='turn':
            a.location=(-655,-190)
            v=_breeze(me,rot,node,link,v,bend)
        link(v, inst.inputs[socket])
    link(inst.outputs[0], out.inputs[0])
    ob.modifiers.new('VERGE_'+name, 'NODES').node_group = ng
    ob['placements_including_sources'] = len(points)
    return ob


# ----- Materials and the graded section ----------------------------------------

def _mat(name, tint, rough=.8, metal=0., variation=.12):
    m = bpy.data.materials.new('VERGE_'+name)
    m.use_nodes = True
    m.diffuse_color = _linear(tint)
    b = craft.principled(m)
    b.inputs['Base Color'].default_value = m.diffuse_color
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if variation:
        craft.vary(m, hue=.012, value=variation, rough=.105, scale=9.)
    return m


def _organise(material):
    """Make the baked shader legible for look adjustments in the blend."""
    tree=material.node_tree
    parents={n:[] for n in tree.nodes}
    for edge in tree.links:
        parents[edge.to_node].append(edge.from_node)
    depth={}
    def trace(node,k):
        if depth.get(node,-1)>=k:
            return
        depth[node]=k
        for q in parents[node]:
            trace(q,k+1)

    trace(next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL'),0)
    rows={}
    # Keep downstream colour mixes at the top of each column and fold
    # the arithmetic. All texture and colour controls stay open.
    for n,k in depth.items():
        n.hide=n.type in ('MATH','VECT_MATH','SEPXYZ','RGBTOBW') and not n.label
        n.width=205.
        n.location=(-264.*k,rows.get(k,0.))
        h=86 if n.hide else 565 if n.type in ('TEX_NOISE','TEX_IMAGE','MAPPING') else 375
        rows[k]=n.location.y-h


class _Shader:
    def __init__(self,m):
        self.tree = m.node_tree
        self.bs = craft.principled(m)
        self.link = self.tree.links.new
        self.co = self.tree.nodes.new('ShaderNodeTexCoord').outputs['Object']

    def op(self,mode,x,y=None,z=None):
        n=self.tree.nodes.new('ShaderNodeMath')
        n.operation=mode
        for i,t in enumerate((x,y,z)):
            if t is None: continue
            if isinstance(t,(int,float)): n.inputs[i].default_value=t
            else: self.link(t,n.inputs[i])
        return n.outputs[0]

    def split(self,tag=None):
        n=self.tree.nodes.new('ShaderNodeSeparateXYZ')
        if tag is not None:
            a=self.tree.nodes.new('ShaderNodeAttribute')
            a.attribute_name='VERGE_'+tag
            self.link(a.outputs['Vector'],n.inputs[0])
        else: self.link(self.co,n.inputs[0])
        return tuple(n.outputs)

    def noise(self,sx,sy,detail=4.,rough=.59,*,sz=None,distort=0.):
        a=self.tree.nodes.new('ShaderNodeVectorMath')
        a.operation='MULTIPLY'
        self.link(self.co,a.inputs[0])
        a.inputs[1].default_value=(sx,sy,min(sx,sy) if sz is None else sz)
        n=craft._noise(self.tree,1.,detail,coords=a.outputs[0],rough=rough)
        n.inputs['Distortion'].default_value=distort
        return n.outputs['Fac']

    def ramp(self,t,stops):
        n=self.tree.nodes.new('ShaderNodeValToRGB')
        self.link(t,n.inputs[0])
        points=n.color_ramp.elements
        points.remove(points[-1])
        for i,(a,c) in enumerate(stops):
            p=points.new(a) if i else points[0]
            p.position,p.color=a,_linear(c)
        return n.outputs[0]

    def mix(self,fac,a,b):
        return craft._mix_color(self.tree,fac,_linear(a) if isinstance(a,str) else a,
                                _linear(b) if isinstance(b,str) else b)

    def remap(self,t,x,y,a=0.,b=1.):
        n=self.tree.nodes.new('ShaderNodeMapRange')
        self.link(t,n.inputs[0])
        for i,v in enumerate((x,y,a,b)): n.inputs[i+1].default_value=v
        return n.outputs[0]


def _laterite_map(g,breakup):
    """Local stone albedo, one 2 m square. A slight cross-grain and irregular
    domain warp to keep the little quartz intrusions from walking in rows."""
    import assets
    coords=g.tree.nodes.new('ShaderNodeMapping')
    coords.inputs['Rotation'].default_value[2]=.307
    coords.inputs['Scale'].default_value=(.5,.5,.5)
    g.link(g.co,coords.inputs[0])
    n=g.tree.nodes.new('ShaderNodeVectorMath')
    n.operation='MULTIPLY_ADD'
    g.link(breakup.node.outputs['Color'],n.inputs[0])
    n.inputs[1].default_value=(1.25,1.25,0.)
    g.link(coords.outputs[0],n.inputs[2])
    img=bpy.data.images.load(assets.path('red_laterite_soil_stones','color'),check_existing=False)
    img.name='VERGE_Red_laterite'
    tex=g.tree.nodes.new('ShaderNodeTexImage')
    tex.image=img
    g.link(n.outputs[0],tex.inputs[0])
    # 0.067 scene-linear is roughly the matrix. Scale down the light flecks
    # further from the road where sand buries the gravel.
    mono=g.tree.nodes.new('ShaderNodeRGBToBW')
    g.link(tex.outputs[0],mono.inputs[0])
    return mono.outputs[0]


def _soil():
    """Darker baked crust under wind-blown sand. Drainage follows the grade,
    soil bands the grader and tyres, and ochre growth collects on the lips."""
    m=_mat('Laterite','#87583B',variation=0)
    g=_Shader(m)
    add=lambda a,b:g.op('ADD',a,b)
    mul=lambda a,b:g.op('MULTIPLY',a,b)
    sub=lambda a,b:g.op('SUBTRACT',a,b)
    absolute=lambda a:g.op('ABSOLUTE',a)
    x,y,_=g.split()
    d=sub(absolute(y),B.EDGE)
    growth,washed,burnt=g.split('deposits')
    ditch,cut,ease=g.split('drainage')
    # Asymmetric frequencies in field metres. Straight grain close to the
    # blacktop, then broken deposits where rain crossed the verge.
    grade=g.noise(.093,1.16,4.,.63)
    broad=g.noise(.026,.082,5.,.57)
    sheet=g.noise(.29,.67,5.,.65)
    # Cross-fall and aeolian streaks break through the lengthwise
    # grader marks. This weathering also fills the old track beds.
    flood=g.noise(.198,.209,4.7,.61,distort=.33)
    crumbs=g.noise(2.61,6.73,3.)
    stone=g.noise(21.,21.,2.)
    close=g.remap(d,1.2,8.,1.,0.)
    drift=add(mul(sub(grade,.5),1.31),mul(sub(sheet,.5),1.42))
    ripple=add(mul(sub(sheet,.5),1.86),mul(sub(crumbs,.5),1.21))
    corrugation=add(mul(sub(grade,.5),.43),mul(sub(broad,.5),1.67))
    wind=add(corrugation,add(mul(ripple,.32),mul(sub(flood,.5),1.03)))
    dust=g.remap(wind,-.08,.23)
    plain=g.mix(g.remap(broad,.3,.7),'#725D43','#A38962')
    pan=g.mix(g.remap(sheet,.37,.64),'#62402D','#905D3E')
    soil=g.mix(dust,pan,plain)
    # Exposed clay hardpan versus pale crusts of silt. Change the
    # proportions over a few metres so the two deposits stay distinct
    # over a shutter travel of more than a metre.
    deposit=add(flood,add(mul(ripple,.086),mul(drift,.096)))
    bleached=g.mix(g.remap(add(grade,mul(ripple,.49)),.23,.76),'#856848','#B9A279')
    oxide=g.mix(g.remap(add(sheet,mul(ripple,.22)),.28,.7),'#513428','#815239')
    soil=g.mix(g.remap(deposit,.44,.353,0.,.73),soil,oxide)
    soil=g.mix(g.remap(deposit,.53,.626,0.,.83),soil,bleached)
    # Beyond the grader reach warm standing stubble alternates with dull
    # seedbeds, a broken intermediate layer in front of the tree line.
    pasture=g.noise(.011,.078,5.,.63)
    green=g.mix(g.remap(add(wind,mul(drift,.27)),-.21,.24),'#5E5F3C','#A99060')
    distant=g.mix(g.remap(add(pasture,mul(ripple,.11)),.39,.6,.93,.1),plain,green)
    recession=g.remap(add(d,mul(drift,8.)),12.,38.,0.,.9)
    soil=g.mix(recession,soil,distant)
    # Flood scarring, patches of thin grass and darker roots. Let the
    # deeper cut show through between growth, never a continuous trench.
    basin=g.mix(g.remap(sheet,.37,.62),'#533928','#845739')
    soil=g.mix(mul(ditch,.81),soil,basin)
    # Older silty detritus dries in islands on the uneven swale floor.
    dry_fines=g.remap(add(deposit,mul(.19,drift)),.46,.57,.07,.75)
    soil=g.mix(mul(dry_fines,ditch),soil,'#A5926E')
    slip,silt,wrack=g.split('slump')
    soil=g.mix(mul(wrack,g.remap(grade,.32,.58,.13,.63)),soil,'#67412C')
    soil=g.mix(mul(slip,g.remap(sheet,.27,.5,.52,1.)),soil,'#432F21')
    soil=g.mix(silt,soil,'#A99866')
    islands=add(add(growth,mul(drift,.92)),mul(ripple,.54))
    grass=mul(g.remap(islands,.37,.71),g.remap(d,2.,5.))
    cover=g.mix(g.remap(add(corrugation,mul(ripple,.66)),-.22,.24),'#514C2F','#A99A6D')
    cover=g.mix(g.remap(burnt,.13,.8,0.,.8),cover,'#57402C')
    soil=g.mix(mul(grass,sub(1.,slip)),soil,cover)
    matting=g.remap(add(growth,mul(.31,ripple)),.33,.83,0.,.77)
    straw=g.mix(g.remap(deposit,.45,.606),'#65593A','#AC995F')
    soil=g.mix(mul(matting,sub(1.,burnt)),soil,straw)
    fan=mul(washed,g.remap(add(crumbs,mul(drift,.32)),.32,.59,.16,1.))
    soil=g.mix(fan,soil,'#C4A26E')
    shoulder=g.remap(add(d,mul(drift,2.9)),1.53,3.12,1.,0.)
    gravel=g.mix(g.remap(add(corrugation,mul(ripple,.69)),-.31,.36),'#462F25','#956042')
    gravel=g.mix(g.remap(deposit,.53,.638,0.,.65),gravel,'#927457')
    soil=g.mix(shoulder,soil,gravel)
    # A dark undercut near the pavement and a skim of crushed stone at
    # the toe. Abrupt breaks alternate with longer, undamaged stretches.
    # Scarification from grading is intermittent, with gravel and torn
    # binder concentrated in the scoops. Work in metres normal to the edge.
    scar,crease,scatter=g.split('breakage')
    tear=add(mul(ripple,.53),mul(drift,.81))
    line=g.remap(sub(add(d,tear),mul(.38,scar)),.105,.32,1.,0.)
    spall=g.mix(g.remap(crumbs,.421,.61),'#382F2A','#847262')
    soil=g.mix(mul(line,.93),soil,spall)
    toe=g.remap(absolute(sub(add(d,mul(drift,.42)),.59)),.04,.22,.46,0.)
    soil=g.mix(mul(toe,g.remap(broad,.38,.6)),soil,'#AE9673')
    soil=g.mix(g.remap(d,.04,.19,.7,0.),soil,'#302820')
    exposed,split,fines=g.split('lip')
    soil=g.mix(mul(exposed,.83),soil,spall)
    soil=g.mix(mul(split,.87),soil,'#322A24')
    soil=g.mix(mul(fines,g.remap(grade,.3,.68,.18,1.)),soil,'#B18D68')
    under=mul(scar,g.remap(add(scatter,mul(ripple,.67)),.32,.6))
    # Exposed road metal is grey, with a few flat, nearly black plates
    # of seal left where the sweep was shallow.
    broken=g.mix(g.remap(add(crumbs,mul(sheet,.19)),.485,.693),'#352E2A','#776D5E')
    soil=g.mix(under,soil,broken)
    soil=g.mix(mul(crease,g.remap(grade,.36,.64,.08,.61)),soil,'#A49279')
    # Long areas of intact dust alternate with much shorter exposures of
    # dark, formerly sealed aggregate. The sawtooth runs below the stones.
    torn=g.noise(.41,.56,3.,.63)
    rough=add(mul(sub(torn,.50),1.91),mul(.53,drift))
    breach=g.remap(add(scar,rough),.32,.89)
    binder=g.remap(add(sub(d,mul(.34,breach)),mul(.27,ripple)),.07,.18,1.,0.)
    pale=g.remap(add(sub(d,mul(.4,breach)),mul(.42,ripple)),.16,.38,1.,0.)
    soil=g.mix(mul(pale,g.remap(add(grade,mul(.69,rough)),.32,.65,.0,.48)),soil,'#B88E63')
    buried=g.mix(g.remap(crumbs,.34,.61),'#231F1E','#594439')
    dark=g.remap(add(d,mul(.15,ripple)),.016,.13,.67,0.)
    soil=g.mix(g.op('MAXIMUM',dark,mul(breach,binder)),soil,buried)
    # The last pass of the blade cut farther in and exposes irregular
    # tongues of the old wearing course, even through the moving image.
    peel_width=add(mul(.89,scar),mul(.29,breach))
    ragged=add(sub(d,peel_width),add(mul(.57,ripple),mul(.62,rough)))
    remnants=mul(g.remap(ragged,-.25,.11,1.,0.),g.remap(add(scar,mul(.42,rough)),.29,.96))
    soil=g.mix(remnants,soil,g.mix(g.remap(sheet,.36,.53),buried,broken))
    soil=g.mix(cut,soil,'#483327')
    # Sand carried back against the lip. The ridges of hard spoil have
    # light exposed crests, undercut on the outside where the fines left.
    sand,ridge,back=g.split('blown')
    soil=g.mix(mul(back,.75),soil,'#493D32')
    flint=g.mix(g.remap(crumbs,.36,.62),'#5D534B','#B59D77')
    soil=g.mix(g.remap(add(ridge,mul(ripple,.16)),.08,.67,0.,.83),soil,flint)
    slipface=g.mix(g.remap(add(crumbs,mul(drift,.43)),.36,.58),'#8C5B36','#BD955E')
    soil=g.mix(g.remap(add(sand,mul(ripple,.34)),.13,.74),soil,slipface)
    # A pad of fine brick-red grit around each bolt plate. The concrete
    # interrupts the grader run and there is a little wash against its rim.
    px=g.op('PINGPONG',sub(x,B.EDGE_POSTS[0]),.5*abs(B.EDGE_POSTS[1]-B.EDGE_POSTS[0]))
    py=sub(d,B.POST_Y-B.EDGE)
    radius=g.op('SQRT',add(mul(px,px),mul(py,py)))
    swept=g.remap(add(radius,mul(.79,ripple)),.38,1.41,.91,0.)
    soil=g.mix(swept,soil,g.mix(g.remap(sheet,.33,.66),'#5F3A2A','#8B5F40'))
    soil=g.mix(g.remap(add(radius,mul(.13,ripple)),.34,.65,.89,.0),soil,'#392C26')
    # Service runs have two narrow grooves with pushed-up edges, paths a
    # pair of wider rubbed lines. Old turns are nearly obliterated.
    grooves=0.
    spread=add(mul(ripple,.125),mul(sub(flood,.5),.19))
    bite=g.remap(add(add(sheet,mul(drift,.24)),mul(sub(flood,.5),.77)),.32,.565,.08,1.)
    for k,gauge,width,amount in (('vehicle',.81,.164,.88),('path',.74,.32,.59),('turn',.81,.18,.51)):
        dist,strength,wear=g.split(k)
        dst=absolute(sub(absolute(add(dist,spread)),gauge))
        running=mul(mul(strength,amount),bite)
        wheel=mul(g.remap(dst,width*.37,width*1.68,1.,0.),running)
        bank=mul(g.remap(absolute(sub(dst,width*1.42)),0.,width*.88,.53,0.),running)
        grooves=add(grooves,sub(wheel,bank))
        soil=g.mix(bank,soil,'#B88552')
        soil=g.mix(wheel,soil,g.mix(wear,'#422D23','#895833'))
    # Powder lifts off the seeded strip. The port side is close and quiet.
    powder=g.remap(y,-1.,1.,.21,.16)
    soil=g.mix(mul(powder,g.remap(d,.1,4.,.23,1.)),soil,
               g.mix(g.remap(sheet,.31,.72),'#675844','#998061'))
    # Junction to the bare overrun is warmer and redder than the grassy
    # lateral joins. Increase the scale of the grain where grading stops.
    graded=g.remap(add(d,mul(ripple,3.)),SPAN-31.,SPAN-8.)
    # Carry the same broad grain of rolled fines across the join to
    # HORIZON. The clearing is unsealed, with a band of mixed gravel
    # where the grader turned off the carriageway.
    rolled=g.noise(.073,.16,4.6,.68,sz=.04)
    clearing=add(rolled,add(mul(.073,drift),mul(.08,ripple)))
    # At 3 degrees to the ground even a narrow mismatch becomes a
    # hard line below the trees. Continue the seasonally flooded plain
    # from HORIZON.earth in the same field coordinates, including its
    # scale, distortion and rougher surface towards the ungraded side.
    clay=g.noise(.015,.022,6.,.68,sz=.001,distort=.31)
    plain_edge=g.ramp(clay,ALLUVIUM)
    plain_edge.node.label='Chari floodplain'
    match=g.mix(graded,g.mix(g.remap(clearing,.297,.685),*OVERRUN),plain_edge)
    handover=mul(g.remap(ease,.12,.93),sub(1.,mul(mul(ease,sub(1.,ease)),drift)))
    soil=g.mix(handover,soil,match)
    # A last rake of dark gravel and silt trails into the paler overshoot.
    # Leave the last metre in the same rolled fines as the other side.
    end=sub(B.THRESHOLD,x)
    run=add(sub(end,mul(.23,d)),add(mul(ripple,1.59),mul(drift,1.31)))
    scrape=mul(g.remap(end,1.,3.),g.remap(absolute(sub(run,2.8)),.18,1.7,.62,0.))
    soil=g.mix(mul(scrape,g.remap(d,5.,23.,1.,0.)),soil,g.mix(sheet,'#634836','#80634A'))
    aggregate=add(mul(crumbs,.65),mul(stone,.35))
    grit=g.remap(aggregate,.378,.635,.51,1.42)
    if PHOTO:
        photo=_laterite_map(g,broad)
        photo_value=g.remap(photo,.025,.22,.54,2.42)
        atten=add(.34,mul(.48,close))
        grit=add(mul(grit,sub(1.,atten)),mul(photo_value,atten))
    finish=mul(ease,.56)
    grit=add(finish,mul(grit,sub(1.,finish)))
    tint=g.tree.nodes.new('ShaderNodeVectorMath')
    tint.operation='SCALE'
    g.link(soil,tint.inputs[0])
    g.link(grit,tint.inputs['Scale'])
    g.link(tint.outputs[0],g.bs.inputs['Base Color'])
    roughness=g.remap(aggregate,.317,.65,.72,.93)
    g.link(add(roughness,mul(graded,.061)),g.bs.inputs['Roughness'])
    g.link(g.remap(ease,.0,1.,.18,.49),g.bs.inputs['Specular IOR Level'])
    bump=g.tree.nodes.new('ShaderNodeBump')
    strength=g.remap(ease,.1,1.,.5,.07)
    g.link(add(strength,mul(graded,.33)),bump.inputs['Strength'])
    bump.inputs['Distance'].default_value=.017
    if PHOTO:
        aggregate=add(mul(aggregate,.62),mul(.51,photo_value))
    g.link(add(sub(aggregate,mul(grooves,1.14)),mul(graded,sub(mul(crumbs,2.1),aggregate))),
           bump.inputs['Height'])
    g.link(bump.outputs[0],g.bs.inputs['Normal'])
    for output,caption in (
            (flood,'Cross-fall washes'),(rolled,'End clearing'),(broad,'Dried alluvium'),(distant,'Fallow margin'),(grade,'Grader grain'),(sheet,'Surface wash'),
            (crumbs,'Coarse matrix'),(stone,'Loose grit'),(cover,'Grazed growth'),
            (pan,'Baked red soil'),(plain,'Ochre sand'),(gravel,'Hard shoulder'),
            (spall,'Stone exposure'),(match,'Overrun and outer joins'),
            (breach,'Crust fractures'),(radius,'Distance to fitting'),(under,'Failed shoulder'),
            (soil,'Dust and use'),(grit,'Mineral inclusions')):
        output.node.label=caption
    return m


def _smooth(t):
    # Same curve as base.smooth. Most samples fall outside the footprint.
    if t<=0.: return 0.
    if t>=1.: return 1.
    return t*t*(3-2*t)


class _Section:
    """Station data shared by all the vertices across one bank.
    Find the few features that reach here once, including the centre of
    each track. The sampled wear can then vary across its width.
    """
    def __init__(self,x,s):
        self.x=x
        self.side=s
        self.fans=[(i,cx,length,w,k) for i,(side,cx,length,w,k) in enumerate(FANS)
                   if side==s and abs(x-cx)<=length+8.]
        self.islands=[(i,cx,y,a,b) for i,(side,cx,y,a,b) in enumerate(ISLANDS)
                      if side==s and abs(x-cx)<=a*1.4]
        self.beds=[r for r in _PORT_BEDS if abs(x-r[0])<=r[2]*2.4] if s<0 else []
        self.drifts=[r for r in DRIFTS[s] if abs(x-r[0])<=r[1]+3.]
        self.tracks=[(name,*_track_center(x,s,routes))
                     for name,routes in (('vehicle',RUTS),('path',PATHS),('turn',TURNS))]
        u=x+s*19.
        self.u=u
        self.side_run=26.+6.*sin(.08*u)+2.*sin(.3*u)
        self.end_distance=min(x-B.END,B.THRESHOLD-x)
        self.wax=sin(u*.047)+.61*sin(.121*u+.41)+.31*sin(.332*u)
        self.depth=_smooth(.58+.46*sin(u*.041)+.32*sin(u*.085))
        self.slump=0.
        for side,cx,w in SLUMPS:
            if s==side and abs(x-cx)<w:
                self.slump=_smooth(1-abs(x-cx)/w)
        self.y0=9.6+self.wax*.92+self.slump*1.2
        self.cut_width=2.7+.58*sin(u*.08)+2.4*self.slump


def _profile(section,d):
    """Grade and deposition. All joins are defined at the actual boundary."""
    x,u=section.x,section.u
    y0,cut_width,slump=section.y0,section.cut_width,section.slump
    near=_smooth(d/2.6)
    outer=1.-_smooth((SPAN-d)/section.side_run)
    end=_smooth(section.end_distance/8)
    dry=(1-outer)*end
    grade=1-_smooth(d/6.)
    # Stay flush to the plains also at the two short end returns, except
    # for the innermost vertex which is shared with the paved face.
    if d>0.:
        grade*=_smooth(section.end_distance/.76)
    z=B.PLAINS_Z+grade*(B.SHOULDER_Z-B.PLAINS_Z)
    ditch=_smooth(1-abs(d-y0)/cut_width)*section.depth
    z+=dry*(near*(.031*sin(.131*u+.38*d)+.028*sin(.42*d-.174*x)+.013*sin(.45*x+1.15*d))-.222*ditch)
    # Small scallops in the near bank. Abrupt exposed backs and their
    # toes in the channel. The centre partly fills in where the wall slid.
    slip=0.
    mud=0.
    if slump>0.:
        bank=y0-cut_width+.91+.34*sin(u*1.32)+.16*cos(u*2.33)
        edge=_smooth((d-bank+.5)/.99)
        mass=_smooth(1.-abs(d-y0+.88)/1.79)
        slip=slump*edge*(1-_smooth((d-bank)/1.7))
        mud=slump*mass
        z+=dry*(-.102*slip+.068*mud)
    stain=_smooth(1-abs((d-y0)+.52*cut_width)/.97)*section.depth
    # A few faster cuts in the raised crust, broadening towards the swale.
    scoured=0.
    cut=0.
    for i,cx,length,w,skew in section.fans:
        if d>length: continue
        v=d/length
        dx=x-cx-skew*d-.34*sin(d*1.32+cx)
        t=abs(dx)/(w*(.08+.92*v)+.18)
        f=_smooth(1-t)*_smooth((1-v)*4.)
        scoured=max(f,scoured)
        if i in WASHOUTS:
            cut=max(cut,f*_smooth(1-v)*_smooth(d/.34))
    z-=dry*(.049*scoured*near+.084*cut)
    z+=dry*_smooth(d/.27)*(.006*sin(3.7*x+11*d)+.004*sin(.96*u+5*d))
    growth=.13*near+.15*ditch
    scorched=0.
    for i,cx,cy,a,b in section.islands:
        q=(x-cx)/a
        v=(d-cy-.4*section.wax-.3*sin(x*.45))/b
        f=_smooth((1.32-sqrt(q*q+v*v))*.98)
        growth=max(growth,f)
        if i in SCORCHED:
            scorched=max(scorched,f)
    if section.side<0 and d<24 and -680<x<-247:
        # Dust caught in the residual crowns. Leave open areas between
        # the islands and ragged, downwind streamers at their ends.
        for center,y,a,_ in section.beds:
            along=(x-center)/a
            across=d-y-.37*sin(.71*x)-.37*along
            cover=_smooth(1.23-abs(along)*.46-abs(across)*.78)
            growth=max(growth,.95*cover)
    sand_run=(12.+4.4*sin(.28*d)+3.1*cos(.53*d))*(.43+.57*near)
    feather=_smooth(section.end_distance/sand_run)*(1.-outer)
    return max(-.292,z),(growth,scoured,scorched),(ditch,cut,1.-feather),(slip,mud,stain)


def _track_center(x,s,routes):
    for side,start,finish,offset,drift,bow in routes:
        if side!=s or x<start-5 or x>finish+5: continue
        t=(x-start)/(finish-start)
        q=offset+t*drift+4*bow*t*(1-t)+.092*sin(.18*x)
        if routes is RUTS and s<0:
            q+=.32*sin(.112*x+.21)+.15*sin(.217*x+2.7)+.79*sin(.042*x)
        dust=.7+.26*sin(.29*x+.35*offset)+.16*cos(.38*x+.72)
        weight=_smooth(min(t,1.-t)*8.)*min(1.,dust)
        return q,weight,.42+.35*sin(.042*x+offset)
    return 6.,0.,.5


def _track(x,d,s,routes):
    q,weight,wear=_track_center(x,s,routes)
    return d-q,weight,wear


def _stations(s):
    spans=((B.END,-740.,10.),(-740.,96.,1.88),(96.,B.THRESHOLD,.56)) if s>0 else (
          (B.END,-740.,11.),(-740.,-190.,1.4),(-190.,260.,7.6),(260.,B.THRESHOLD,2.1))
    r=Random(SEED+s)
    yield B.END
    for a,b,step in spans:
        n=math.ceil((b-a)/step)
        for k in range(1,n):
            yield a+(k+r.uniform(-.16,.16))*(b-a)/n
        yield b


@lru_cache(maxsize=2)
def _undercut(x,s):
    """Width of crumbly sub-base showing through. The grader handles the
    long rip. Individual slabs break away much faster."""
    u=x+s*6.3
    q=sin(.352*u)+.71*sin(.191*u+2.8)+.4*sin(1.096*u)
    w=.231+.113*q+.045*sin(4.3*u)+.033*sin(8.99*u+.42*sin(u*2.24))
    run=0.
    for i in WASHOUTS:
        side,cx,_,width,_=FANS[i]
        if s==side: run=max(run,_smooth(1.-abs(x-cx)/(width*.66)))
    return min(.43,max(.082,w+run*.24)),run


def _breakage(x,d,s):
    if d>2.55: return 0.,0.,0.,0.
    z=x+s*37.63
    # A grader has left tongues of crushed grey aggregate. Widen the
    # scar where water has taken chunks out of the bank.
    a=sin(.224*z)+.74*sin(.414*z+2.1)+.35*sin(1.077*z+.84)+.16*sin(4.79*z)
    w,run=_undercut(x,s)
    spall=_smooth(.48+.41*a+.63*run)
    width=.23+w+.44*spall+.55*run+.13*a+.075*sin(2.5*z+4*d)
    skirt=_smooth((width-d+.37)/.78)
    crest=spall*_smooth(1.-abs(d-width)/.39)
    f=_smooth(d/.26)*_smooth(min(x-B.END,B.THRESHOLD-x)/3.)
    return spall,crest,skirt,(.031*crest-.018*spall*skirt)*f


def _windrow(section,d):
    """Sand piled against the edge or sifted out of coarser stone.
    The last two masks give the pebbly ridge and its darker back."""
    x,s=section.x,section.side
    sand,ridge,back,relief=0.,0.,0.,0.
    if d<2.35:
        for u,a,width,h in section.drifts:
            centre=u+s*d*1.26+.14*sin(x*3.8+7*d)
            lobe=_smooth(1-abs(x-centre)/a)
            q=d/(width*(.88+.17*sin(1.58*x)+.11*sin(3.7*x)))
            bed=_smooth(1-(q-.21)*.96)
            w=lobe*bed
            sand=max(sand,w)
            # At d = 0 the seam is still at SHOULDER_Z. The first
            # break in slope holds the highest line of windblown fines.
            relief+=w*h*_smooth(d/.103)*(.97+.24*sin(6.4*x+5*d))
    if d<5.:
        for side,u,length,v in WINDROWS:
            if s!=side or abs(x-u)>length*.5: continue
            taper=_smooth(1.-abs(x-u)*2/length)
            a=d-v-.13*sin(.84*x)
            grade=_smooth((.91-abs(a))/.76)*taper
            ridge=max(ridge,grade)
            back=max(back,_smooth(1.-abs(a-.66)/.5)*taper)
            relief+=.045*grade*_smooth(d/.21)
    return (sand,ridge,back),relief


def _lip(x,s,r):
    """Cross section from sealed edge towards the graded shoulder.
    Return (distance, extra height, exposed stone, crevice, deposited fines).
    The lip meets both blacktop and the coarser ground mesh exactly.
    """
    w,run=_undercut(x,s)
    taper=_smooth(min(x-B.END,B.THRESHOLD-x)/3.)
    w*=r.uniform(.88,1.11)
    well=(.013+.008*sin(.56*x)+.024*w+.052*run)*taper
    shelf=r.uniform(.003,.026)*taper
    loose=r.uniform(.62,1.)
    return ((0.,0.,.77,.56,0.),
            (.21*w,-well*.54,loose,.43,0.),
            (.62*w,-well,loose,.84,0.),
            (w*.92,-well*.37,loose,.12,.1),
            (w*1.09,shelf,loose*.64,.0,.6),
            (.505+w*.29,shelf*.42,loose*.18,.0,.17))


def _terrain(c,s,mat):
    # First 70 cm are separately refined below using _lip.
    ds=(.70,1.,1.55,2.35,3.27,4.52,5.84,7.,8.,9.,10.,11.,12.2,14.,16.5,20.,24.,
        28.,34.,42.,51.,61.,74.,SPAN)
    if s>0:
        ds=sorted((*ds,6.43,7.54,8.55,9.48,10.49,11.7))
    pts,faces=[],[]
    attrs={k:[] for k in ('deposits','drainage','vehicle','path','turn','lip','breakage','slump','blown')}
    def vertex(section,d,dz=0.,stone=0.,dry=0.,dust=0.):
        x=section.x
        z,dep,flow,banks=_profile(section,d)
        blown,heaped=_windrow(section,d)
        dz+=heaped
        attrs['blown'].append(blown)
        attrs['slump'].append(banks)
        attrs['deposits'].append(dep)
        attrs['drainage'].append(flow)
        attrs['lip'].append((stone,dry,dust))
        spall,crest,skirt,cut=_breakage(x,d,s)
        dz+=cut
        attrs['breakage'].append((spall,crest,skirt))
        for tag,centre,strength,wear in section.tracks:
            attrs[tag].append((d-centre,strength,wear))
        pts.append((x,s*(B.EDGE+d),z+dz))
        return len(pts)-1

    def face(*f):
        faces.append(f if s>0 else f[::-1])

    def strip(a,b):
        for j in range(len(a)-1):
            face(a[j],b[j],b[j+1],a[j+1])

    r=Random(SEED_GROUND+s)
    prev=None
    for x in _stations(s):
        bank=_Section(x,s)
        wide=[vertex(bank,d) for d in ds]
        if prev is None:
            fine=[vertex(bank,*row) for row in _lip(x,s,r)]
        else:
            strip(prev,wide)
            # Extra longitudinal sampling only where the edge fills the shot.
            if s>0 and x>97.: steps=4
            elif s<0 and -710.<x<-190.: steps=3
            elif s>0 and x>-235.: steps=2
            else: steps=1
            seam=[fine[-1]]
            for j in range(1,steps+1):
                t=j if j==steps else j+r.uniform(-.2,.2)
                u=x0+(x-x0)*t/steps
                lip=bank if u==x else _Section(u,s)
                new=[vertex(lip,*row) for row in _lip(u,s,r)]
                strip(fine,new)
                fine=new
                seam.append(fine[-1])
            mid=steps//2
            for j in range(steps):
                face(seam[j],seam[j+1],prev[0] if j<mid else wide[0])
            face(seam[mid],wide[0],prev[0])
        x0,prev=x,wide
    me=_mesh('Airfield_'+('S' if s>0 else 'P'),pts,faces,[mat])
    for k,a in attrs.items():
        _attribute(me,k,a)
    me.polygons.foreach_set('use_smooth',[True]*len(faces))
    _place(c,me)
    return BVHTree.FromPolygons(pts,faces)


def _root(ground,s,x,d):
    y=s*(B.EDGE+d)
    p=ground[s].ray_cast((x,y,2.),(0.,0.,-1.))[0]
    return x,y,p.z


# ----- Low edge hardware -------------------------------------------------------

class _Pieces:
    """Batch the small pieces of each reusable fitting, shrub or plant."""
    def __init__(self):
        self.p,self.f,self.ids=[],[],[]

    def face(self,verts,id):
        self.f.append(tuple(verts))
        self.ids.append(id)

    def profile(self,rings,n,id,xy=(0.,0.),roughen=None):
        start=len(self.p)
        for k,(z,r) in enumerate(rings):
            for i in range(n):
                a=2*pi*i/n
                dr,dz=roughen(k,i) if roughen else (0.,0.)
                self.p.append((xy[0]+(r+dr)*cos(a),xy[1]+(r+dr)*sin(a),z+dz))
                if k:
                    j=start+k*n+i
                    h=start+k*n+(i+1)%n
                    self.face((j-n,h-n,h,j),id)
        self.face(range(start+n-1,start-1,-1),id)
        self.face(range(len(self.p)-n,len(self.p)),id)

    def mesh(self,name,mats,smooth=False):
        me=_mesh(name,self.p,self.f,mats,self.ids)
        if smooth:
            me.polygons.foreach_set('use_smooth',[True]*len(self.f))
            me.set_sharp_from_angle(angle=math.radians(43))
        return me


def _weather(m, scale, low, high, tint, amount, chalk=False):
    """Small mineral inclusions or faded enamel down to a dark primer."""
    g=_Shader(m)
    tint0=craft._source(g.tree,g.bs.inputs['Base Color'])
    grain=g.noise(scale,scale,4.5,.66)
    salt=g.remap(grain,low,high,0.,amount)
    if chalk:
        # The sun-facing tops bleach and gather clay dust. Cool damp
        # cement only lasts at the buried edge of the foot.
        x,y,z=g.split()
        # Wind from 200°. The sockets all have nearly the same facing.
        # A fan of clay catches on the windward chamfer, while the newly
        # set concrete is still pale in the shelter of the cast flange.
        along=g.op('ADD',g.op('MULTIPLY',x,B.WIND[0]/B.WIND_SPEED),
                   g.op('MULTIPLY',y,B.WIND[1]/B.WIND_SPEED))
        crest=g.op('ADD',z,g.op('MULTIPLY',grain,.031))
        fan=g.op('ADD',crest,g.op('MULTIPLY',along,.072))
        stain=g.remap(fan,.017,.051,.78,.0)
        tint0=g.mix(stain,tint0,'#774931')
    g.link(g.mix(salt,tint0,tint),g.bs.inputs['Base Color'])
    b=g.tree.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.005 if chalk else .0007
    b.inputs['Strength'].default_value=.64
    g.link(grain,b.inputs['Height'])
    g.link(b.outputs[0],g.bs.inputs['Normal'])


def _foot(i,mats):
    """Chamfered precast foot and a flush, reusable cast-in flange."""
    r=Random(SEED_FOOT+i)
    p=_Pieces()
    a=r.uniform(.304,.347)
    def chip(k,j):
        flake=j in (5,6,17) and i<4
        return (-r.uniform(.001,.012)-(.022 if flake else .0),
                -.002-(r.uniform(.004,.013) if flake and k==2 else .0))
    p.profile(((-.073,a),(.023,a),(.038,a-.018)),34,1 if i==4 else 0,roughen=chip)
    p.profile(((.021,.175),(.038,.181),(.043,.181),(.047,.173)),24,4)
    p.profile(((.043,.171),(.046,.173),(.053,.173),(.058,.168)),24,2)
    for k in range(4):
        t=k*pi/2.+pi*.25
        center=(.138*cos(t),.138*sin(t))
        p.profile(((.057,.023),(.061,.023)),10,4,center)
        p.profile(((.061,.017),(.072,.017),(.074,.014)),6,3,center)
    return p.mesh('Foot.%02d'%i,mats,True)


def _head(i,mats):
    """A breakaway stem, die-cast cup and a ribbed, unpowered glass globe.
    Dimensions and profiles are reconstructions at the Gando photo scale.
    """
    p=_Pieces()
    paint=1 if i==3 else 7 if i==2 else 0
    # Lower cone, shear neck and the stem. A few faded heads on a spare
    # bare-metal column, most still with a little ochre retained on the skirt.
    p.profile(((.047,.105),(.063,.103),(.067,.096),(.071,.074),
               (.09,.064),(.098,.056),(.1,.042)),18,paint)
    p.profile(((.096,.057),(.103,.062),(.11,.057),(.205,.059),(.219,.056)),16,6 if i==2 else 2)
    # The frangible coupling sits just above the foot. Old sockets show
    # a longer darkened neck, later ones a deep clamping ring under the cup.
    if i in (1,3):
        # Short pattern. A flared socket shields the coupling, with
        # the bare edge of a split clamp near its upper end.
        p.profile(((.091,.058),(.094,.093),(.116,.105),(.154,.115),
                   (.161,.122),(.170,.122),(.182,.112),(.196,.106)),20,2)
        p.profile(((.171,.121),(.177,.118)),20,6)
        p.profile(((.181,.096),(.186,.116),(.222,.126),(.244,.126),
                   (.256,.131),(.268,.130),(.27,.122)),20,paint)
    else:
        p.profile(((.108,.054),(.113,.076),(.161,.073),(.164,.055)),16,2)
        p.profile(((.181,.055),(.192,.070),(.207,.078),(.244,.123),
                   (.256,.131),(.268,.130),(.27,.122)),20,paint)
    p.profile(((.253,.13),(.26,.136),(.283,.136),(.29,.131),(.293,.107)),20,2)
    p.profile(((.271,.137),(.277,.137)),20,6)
    # Small belt of pressed prisms. A dark seat shows through, dust catches
    # on the cap. There is no emission, even in the recess under the lens.
    p.profile(((.286,.111),(.302,.111)),20,2)
    rings=[(.299,.106),(.307,.111)]
    for k in range(4):
        z=.31+.014*k
        radius=.113-.002*k
        rings.extend(((z,radius), (z+.006,radius+.001), (z+.013,radius-.005)))
    rings.extend(((.369,.104),(.383,.099),(.393,.087),(.398,.067)))
    p.profile(rings,20,3)
    # A rolled ceramic lip over the prisms. The broader crown on the
    # replacement pattern catches daylight briefly as the port side passes.
    if i in (1,3):
        top=.439
        rings=((.378,.098),(.382,.112),(.391,.119),(.403,.117),
               (.427,.087),(.435,.064),(top,.034))
    elif i==0:
        top=.425
        rings=((.388,.09),(.392,.106),(.405,.103),(.419,.084),(top,.047))
    else:
        top=.414
        rings=((.383,.095),(.388,.103),(.396,.097),(.41,.085),(top,.033))
    p.profile(rings,24,4)
    p.profile(((top-.001,.014),(top+.005,.013)),8,6)
    # Lugs clamping the dark retaining band on two sides.
    for k in (-1,1):
        q=(k*.134,0.)
        p.profile(((.244,.012),(.251,.017),(.28,.017),(.286,.014)),8,2,q)
        p.profile(((.284,.011),(.294,.011),(.296,.009)),6,5,q)
    return p.mesh('Beacon.%02d'%i,mats,True)


def _fittings(c,ground):
    feet=[_mat('Old_cement','#A59B85'),_mat('Recast','#CFBEA1'),
          _mat('Four_bolt_plate','#685B4B',.59,.52),_mat('Bolts','#A79F89',.37,.8),
          _mat('Seal','#3D322E',.7,.12)]
    _weather(feet[0],38.,.5,.67,'#44382E',.71,True)
    _weather(feet[1],29.,.49,.66,'#927F65',.59,True)
    _weather(feet[2],22.,.46,.59,'#392C25',.57)
    tops=[_mat('Old_apricot','#B27743',.6,.11),_mat('Apricot',COPPER,.42,.14),
          _mat('Spring_ring','#312C29',.59,.39),_mat('Pressed_glass','#A8B9B4',.165,.09,.05),
          _mat('Porcelain',ENAMEL,.32,.04),feet[3],_mat('Clamp','#98886B',.43,.72),
          _mat('Ochre_primer','#DBB45F',.62,.08)]
    _weather(tops[0],31.,.53,.63,'#594938',.85)
    _weather(tops[1],27.,.61,.67,'#897159',.52)
    _weather(tops[7],17.,.47,.66,'#8A6138',.57)
    _weather(tops[4],31.,.47,.64,'#967D5F',.31)
    porcelain=craft.principled(tops[4])
    porcelain.inputs['Coat Weight'].default_value=.47
    porcelain.inputs['Coat Roughness'].default_value=.179
    b=craft.principled(tops[3])
    b.inputs['Transmission Weight'].default_value=.64
    b.inputs['Coat Weight'].default_value=.32
    b.inputs['Coat Roughness'].default_value=.137
    r=Random(SEED_GEAR)
    cant=Random(SEED_GEAR+97)
    fpts,hpts=[],[]
    for s in SIDES:
        for i,x in enumerate(B.EDGE_POSTS):
            pos=_root(ground,s,x,B.POST_Y-B.EDGE)
            foot=4 if (s,i) in NEW_FEET else r.randrange(4)
            top=3 if (s,i) in PAINTED else r.randrange(3)
            if top==2: top=i%2
            if (s,i) in PRIMED: top=2
            yaw=r.uniform(-.18,.18)
            lift=r.uniform(1.,1.48)
            fpts.append((foot,pos,(0,0,yaw),(1.,1.,lift)))
            tilt=r.uniform(-.034,.034) if (s,i) not in TILTS else s*.126
            tilt+=cant.choice((-1,1))*.017
            # Keep the neck seated in the slightly proud rim.
            w=cant.uniform(.96,1.09)
            hpts.append((top, (pos[0],pos[1],pos[2]+(lift-1)*.054),
                         (tilt,r.uniform(-.044,.044),yaw),(w,w,r.uniform(.933,1.098))))
    _scatter(c,'Sockets',[_foot(i,feet) for i in range(FOOT_VARIANTS)],fpts)
    _scatter(c,'Edge_lights_off',[_head(i,tops) for i in range(HEAD_VARIANTS)],hpts)


# ----- Growth on the swales and accumulated gravel -----------------------------

def _blade(p, root, theta, h, width, reach, sag, id):
    """Tapered, curled leaves. A low arc in the lower straw, upright seed stalks."""
    x,y,z=root
    dx,dy=cos(theta),sin(theta)
    ox,oy=width*dy,-width*dx
    for k,t in enumerate((0.,.38,.72,1.)):
        j=len(p.p)
        d=reach*t*(.33+.67*t)
        v=z+h*t*(1.-sag*t*t)
        cx=x+d*dx
        cy=y+d*dy
        if k<3:
            taper=1.-.69*t
            p.p.extend(((cx-ox*taper,cy-oy*taper,v),(cx+ox*taper,cy+oy*taper,v+.001)))
            if k: p.face((j-2,j-1,j+1,j),id)
        else:
            p.p.append((cx,cy,v))
            p.face((j-2,j-1,j),id)
    return cx,cy,v


def _tuft(i,mats):
    p=_Pieces()
    r=Random(SEED_TUFT+70*i)
    h=r.uniform(.148,.295)
    straw=(i>=TUFT_GREEN)
    for j in range(r.randint(35,68)):
        a=r.uniform(-pi,pi)
        rho=sqrt(r.random())
        root=(.065*rho*cos(a),.065*rho*sin(a),-.017)
        # Bitter green at the bases, paling on the long arc of the blade.
        tip_id=r.choice((2,2,3,4) if straw else (0,1,1,2,3,4))
        theta=a+r.uniform(-.51,.51)
        stalk=r.random()<.092 and i%4
        ht=h*r.uniform(.7,1.25)*(1.26 if stalk else 1.)
        sag=.11 if stalk else rho*r.uniform(.41,.98)
        w=r.uniform(.0033,.0085) if not stalk else .0023
        x,y,z=_blade(p,root,theta,ht,w,ht*rho*r.uniform(.34,.96),sag,tip_id)
        if stalk:
            p.profile(((z-.005,.0023),(z+.018,.006),(z+.044,.001)),4,4,(x,y))
    return p.mesh('Cured.%02d'%i,mats)


def _sward(i,mats):
    """Broken stems and awns carpeting the lower, uncut bases of the grass.
    Small lean-to groups vary their heights together like a scythe pass.
    """
    p=_Pieces()
    r=Random(SEED_SWARD+7*i)
    lean=r.uniform(-.45,.67)
    h=r.uniform(.13,.21)
    for k in range(r.randint(56,91)):
        a=r.uniform(-pi,pi)
        u=r.uniform(-.33,.33)
        v=r.uniform(-.17,.17)*cos(u*3.2)
        l=h*(.8+.45*sin(u*7.+i*.54))*r.uniform(.56,1.16)
        x,y=cos(a),sin(a)
        w=r.uniform(.005,.013)
        j=len(p.p)
        v1=u+l*(lean+x*.72)
        v2=v+l*y*.76
        z1=-.024
        p.p.extend(((u-y*w,v+x*w,z1),(u+y*w,v-x*w,z1)))
        id=r.choice((2,3,4,5,5,6) if i<STUBBLE_DRY else (0,1,2,2,3,5))
        if k%4==0:
            # Taller flowering stems have a bent tip.
            mx,my=.6*u+.4*v1,.6*v+.4*v2
            p.p.extend(((mx-y*w*.46,my+x*w*.46,l*.75),(mx+y*w*.46,my-x*w*.46,l*.75),(v1,v2,l)))
            p.face((j,j+1,j+3,j+2),id)
            p.face((j+2,j+3,j+4),id)
        else:
            p.p.append((v1,v2,l))
            p.face((j,j+1,j+2),id)
    return p.mesh('Stubble.%02d'%i,mats)


def _cut_stems(c,ground,mats):
    """Cuttings break the top of the bank, clumped and wind-combed. The
    passing port side gets much shorter, sparser, predominantly dead stems.
    """
    pts=[]
    r=Random(SEED_CUT)
    for i,(s,x,y,a,b) in enumerate(ISLANDS):
        # Off-axis tufts on the lip of each island, in offset rafts with
        # uneven gaps between. Individual clumps lie along the bank.
        for k in range(r.randint(*STEM_PATCHES)):
            u=x+r.uniform(-.97,.97)*a
            v=y+r.uniform(-.83,.83)*b+.45*sin(x*.136)
            h=r.uniform(.66,1.17)
            if s<0: h*=.56
            if i in SCORCHED: h*=.79
            n=r.randint(*PATCH_SIZE)
            for j in range(n):
                px=u+r.gauss(0.,a*.071)
                py=v+r.gauss(0.,min(.66,b*.14))+.27*sin(.75*px)
                if not (B.END+1<px<B.THRESHOLD-1 and 2.7<py<SPAN-2): continue
                p,normal,_,_=ground[s].ray_cast((px,s*(B.EDGE+py),2),(0.,0.,-1.))
                if p.z<-.247: continue
                for route in (PATHS, RUTS):
                    dst,st,wear=_track(px,py,s,route)
                    if st>.1 and abs(abs(dst)-.81)<.22: break
                else:
                    variant=r.randrange(STUBBLE_DRY) if i in SCORCHED or s<0 else r.randrange(SWARD_VARIANTS)
                    yaw=r.uniform(-.62,.62)+r.choice((0.,pi))
                    # Combed mostly parallel to the runway, with the feet
                    # following the slope along the shallow sides of the cut.
                    x0=-normal.y*cos(yaw)+normal.x*sin(yaw)
                    y0=normal.x*cos(yaw)+normal.y*sin(yaw)
                    scale=(r.uniform(.87,1.63),r.uniform(.74,1.31),h*r.uniform(.74,1.17))
                    pts.append((variant,p,(x0,y0,yaw),scale))
    # Cut back in uneven bites where the graded side gives way to the
    # taller, yellower field. Short, slanting ribbons extend between shrubs.
    r=Random(SEED_SWARD+2134)
    for x,d,a,b in _OUTER_BEDS:
        for j in range(r.randint(3,8)):
            q0=r.uniform(-1.,1.)
            h=r.uniform(.74,1.46)
            v0=d+b*q0+r.uniform(-1.86,1.86)
            for k in range(r.randint(5,16)):
                q=x+a*(q0+r.gauss(0.,.19))
                v=v0+r.gauss(0.,.58)
                if v>SPAN-1.: continue
                pos=_root(ground,1,q,v)
                size=(r.uniform(.95,1.87),r.uniform(.81,1.68),h*r.uniform(.74,1.28))
                pts.append((r.randrange(SWARD_VARIANTS),pos,(0,.06,r.uniform(-.79,.69)),size))
    _scatter(c,'Cut_stems',[_sward(i,mats) for i in range(SWARD_VARIANTS)],pts)


def _leaf_colour(name,tint,cured=False):
    m=_mat(name,tint,variation=.18)
    g=_Shader(m)
    base=craft._source(g.tree,g.bs.inputs['Base Color'])
    _,_,z=g.split()
    colour=g.mix(g.remap(z,-.025,.108,.68,0.),base,'#5B3F27')
    if cured:
        # Pale upper blade, with some of the bleached cuticle left.
        colour=g.mix(g.remap(z,.046,.21,0.,.73),colour,'#E7D5AB')
    g.link(colour,g.bs.inputs['Base Color'])
    g.bs.inputs['Specular IOR Level'].default_value=.31
    if name!='Bark':
        # Warm light through dry fragments and the thin new leaf tips.
        # Keep the packed bases dark. The stalk tops catch the WNW sun as
        # they pass, especially on the far bank in the last shot.
        through=g.tree.nodes.new('ShaderNodeBsdfTranslucent')
        g.link(g.mix(.17,colour,'#DFB24D'),through.inputs['Color'])
        blend=g.tree.nodes.new('ShaderNodeMixShader')
        weight=.14 if name in ('Rye','Straw','Stalk','Ear','Ochre','Gold') else .25
        g.link(g.remap(z,.017,.198,.029,.43 if cured else weight),blend.inputs[0])
        g.link(g.bs.outputs[0],blend.inputs[1])
        g.link(through.outputs[0],blend.inputs[2])
        out=next(n for n in g.tree.nodes if n.type=='OUTPUT_MATERIAL')
        g.link(blend.outputs[0],out.inputs['Surface'])
    return m


def _hummock(i,mats):
    """Cured bunchgrass. Bent outer sheaths shade the stiffer middle.
    A few fragments still carry the pale head past the cut."""
    p=_Pieces()
    r=Random(SEED_CUT+i*59+2403)
    stiff=i in (0,3,4)
    h=r.uniform(.29,.39) if stiff else r.uniform(.21,.29)
    flare=r.uniform(.17,.29)
    hue=((0,1,1,3,4),(0,0,1,2,2),(1,2,3,4),(0,0,1,2,5),
         (0,1,4,4,4),(0,1,3,3,4))[i]
    for j in range(72):
        a=j*2.39996+r.uniform(-.58,.58)
        u,v=cos(a),sin(a)
        q=sqrt(r.random())
        t=a+r.uniform(-.34,.34)
        l=h*r.uniform(.69,1.08)
        # Large perimeter of folded, broken straw enclosing a few green shoots.
        seed=j<4 and stiff
        if seed: q*=.55
        width=r.uniform(.006,.014) if not seed else .0028
        reach=flare*q*r.uniform(.69,1.32)
        sag=.035 if seed else .88*q**1.87
        base=(q*u*.112,q*v*.083,-.026)
        tip=_blade(p,base,t,l*(1.32 if seed else 1.),width,reach,sag,r.choice(hue))
        # A root mass of tawny stubble under the lighter tips.
        if j%3!=0:
            p.ids[-3]=r.choice((0,0,1,5))
        if seed:
            x,y,z=tip
            _blade(p,(x,y,z-.008),t,.062,.012,.043,.22,3)
    return p.mesh('Fan_grass.%02d'%i,mats)


# (station, distance past lip, half length, height factor). Groups of
# surviving cut grass follow the meanders of the drainage, with open gaps
# where traffic, puddling, or grit thrown from the edge kept them bare.
_PORT_BEDS=(
    (-262,7,2.5,.67),(-273,12,4.1,.89),(-276,12.9,2.3,.97),(-280,3.4,1.4,.65),
    (-289,8,3.6,.76),(-299,16,5,.86),(-302,7.5,2,.81),
    (-316,8.8,3.3,.96),(-320,9.5,1.3,.72),(-331,15,3.8,.83),
    (-342,13,2.3,.88),(-343,7.6,2.7,.69),(-351,8,2,.94),
    (-365,4,1.8,.61),(-378,11.4,3.8,.95),(-382,11.7,3.2,1.04),
    (-386,14,1.7,.68),(-391,7,2.7,.64),(-398,15,2.9,.79),
    (-407,8,1.8,.9),(-420,17,3.2,.96),(-426,7.8,2.2,.92),
    (-433,12,2.5,.66),(-437,11.3,3,.85),(-443,15.9,2.7,.68),
    (-455,3.4,1.6,.62),(-457,13.9,3.8,.76),(-464,15,2.8,.93),
    (-469,7.8,1.7,.76),(-481,10.6,4.1,.87),(-483,16,1.6,.71),
    (-499,11.9,2.8,.89),(-504,13.3,1.8,.86),(-515,8.1,1.8,.78),
    (-527,16,3.7,.79),(-538,7.9,1.8,.89),(-544,11.7,2.6,.9),
    (-561,13.7,4.3,.81),(-574,7.6,3.4,.64),(-576,7.4,1.9,.73),
    (-594,15.6,3.7,.82),(-598,13.6,3,.66),(-611,11,2.2,.86),
    (-623,7.6,2.1,.7),(-633,16,2.8,.81),(-651,13.5,4.9,.84),
    (-659,18.1,2.5,.83),(-663,10.9,1.7,.69))


# Chari side. Sparse stranded growth at intervals along the last pass of
# the cutter. A and b are the half span and the transverse drift of a bed.
_OUTER_BEDS=(
    (-476,44,8,-2),(-453,63,15,-4),(-438,71,6,-.3),(-421,62,8,2),
    (-401,80,13,4),(-363,47,9,-2),(-338,66,6,4),(-324,78,13,5),
    (-304,76,5,2),(-289,40,7,-2),(-271,81,12,-3),(-253,73,18,6),
    (-225,81,6,-2),(-220,59,5,3),(-188,70,7,-1),(-182,49,9,-1.8),
    (-163,65,9,-2),(-124,81,17,2),(-110,56,5,-.8),(-84,69,8,4),
    (-61,74,12,-4),(-42,63,8,-2),(-17,48,12,2),(7,74,7,-3),
    (41,63,13,-1),(64,53,6,1),(99,75,11,4),(123,61,9,2))


def _fallow(c,ground):
    r=Random(SEED_CUT+1390)
    mats=[_leaf_colour(k,v,cured=True) for k,v in (
        ('Root_sheath','#64442C'),('Chaff','#9A7143'),('Dry_sedge','#C39F65'),
        ('Sun_cured','#DCC190'),('Ash_straw','#B6A688'),('Rain_shoot','#737039'))]
    pts=[]
    for side in (-1,1):
        # Starboard has fewer, taller heads along the bank below the trees.
        beds=_PORT_BEDS if side<0 else [
            (x+r.uniform(-a*.7,a*.7),y+r.uniform(-b,b),r.uniform(1.5,6.5),r.uniform(.82,1.25))
            for s,x,y,a,b in ISLANDS if s>0 and x<80 for _ in range(r.randint(2,4))]
        for x,d,length,scale in beds:
            drift=r.uniform(-.44,.44)
            n=r.randint(6,18)
            main=r.randrange(6)
            for j in range(n):
                u=r.uniform(-1.,1.)
                q=x+length*u
                v=d+drift*u+.24*sin(q*1.7)+r.gauss(0.,.23+abs(u)*.09)
                dst,st,_=_track(q,v,side,RUTS if d<7 else PATHS)
                if abs(abs(dst)-.8)<.24 and st>.24: continue
                p=_root(ground,side,q,v)
                # Cured plants follow the banks. Leave the muddy trough
                # bare and keep the bent blades clear of it.
                for k in range(5):
                    if p[2]>-.131: break
                    v+=.59 if d>=9.7 else -.59
                    p=_root(ground,side,q,v)
                f=scale*r.uniform(.73,1.21)*(1.-.32*u*u)
                # Downwind inclination in each plant's own axes.
                a=r.uniform(-pi,pi)
                lean=r.uniform(.06,.33)
                rot=(sin(a-.454)*lean,cos(a-.454)*lean,a)
                pts.append((main if r.random()<.56 else r.randrange(6),p,rot,
                            (f*r.uniform(1.,1.45),f*r.uniform(.86,1.21),f*1.10)))
        if side<0: near=len(pts)
    ob=_scatter(c,'Bank_straw',[_hummock(k,mats) for k in range(6)],pts,bend=.52)
    ob['port_tufts']=near
    ob['port_beds']=len(_PORT_BEDS)
    ob['far_beds']=len(beds)


def _grass(c,ground):
    r=Random(SEED_STRAW)
    mats=[_leaf_colour(k,v) for k,v in (
        ('Sage','#797546'),('Gold','#A2874D'),('Ochre','#987248'),
        ('Rye','#C2A367'),('Straw','#D6BC86'),('Stalk','#78573C'),('Ear','#B59059'))]
    pts=[]
    # Uneven-sized clusters in the long patches, up to the lips of the scours.
    weight=[(.7+r.random())*(1.25 if s>0 and x>130 else .74) for s,x,y,a,b in ISLANDS]
    for i,(s,x,y,a,b) in enumerate(ISLANDS):
        n=round(N_TUFTS*sum(weight[:i+1])/sum(weight))-len(pts)
        for j in range(n):
            if j%r.randint(5,12)==0:
                u,v=r.uniform(-.86,.86),r.uniform(-.7,.7)
            q=x+a*(u+r.gauss(0,.113))
            d=max(2.0,y+b*(v+r.gauss(0,.195))+.27*sin(.18*q))
            f=r.uniform(.52,1.12)*(.58 if s<0 else 1.)
            id=r.randrange(TUFT_GREEN,TUFT_VARIANTS) if i in SCORCHED else r.randrange(TUFT_GREEN)
            scale=(f*r.uniform(.92,1.3),f,f*r.uniform(.73,1.16))
            pts.append((id,_root(ground,s,q,d),(-.054,.114,r.uniform(-pi,pi)),scale))
    # Roots survive mowing in the lee of a few collars, below the
    # level of the glass. New shoots stand through the old dry straw.
    r=Random(SEED_STRAW+127)
    for side,j in ((-1,12),(-1,14),(-1,17),(1,0),(1,3),(1,13)):
        if (side,j) not in WEEDS: continue
        for k in range(r.randint(6,12)):
            a=.454+r.uniform(-.79,.91)
            radius=r.uniform(.352,.51)
            x=B.EDGE_POSTS[j]+radius*cos(a)
            d=B.POST_Y-B.EDGE+side*radius*sin(a)
            f=r.uniform(.63,.96)
            i=r.choice((0,1,1,4,5,7,8,10))
            pts.append((i,_root(ground,side,x,d),
                        (-.053,.12,r.uniform(-pi,pi)),(f,f,f)))
    _scatter(c,'Tufts',[_tuft(i,mats) for i in range(TUFT_VARIANTS)],pts,bend=.39)
    _cut_stems(c,ground,mats)


def _shrub(i,mats,small):
    p=_Pieces()
    r=Random(SEED_BRUSH+i*11+(3 if small else 0))
    # Rain growth. Forks lean away from a woody core, leaflets on the outside.
    for j in range(r.randint(6,10)):
        theta=j*2.4
        a,b=cos(theta),sin(theta)
        radius=r.uniform(.08,.32)
        h=r.uniform(.28,.49)-.34*radius
        _blade(p,(.063*a,.063*b,-.022),theta,h,.013,radius,.09,0)
        for q in range(13 if not small else 8):
            t=r.uniform(.4,1.)
            root=((.063+radius*t*(.33+.67*t))*a,(.063+radius*t*(.33+.67*t))*b,-.022+h*t*(1-.09*t*t))
            u=theta+2.4*q
            l=r.uniform(.105,.175)
            _blade(p,root,u,l,r.uniform(.014,.032),l*r.uniform(.54,1.17),
                   r.uniform(.32,1.24),r.choice((1,1,2,3,4)))
    return p.mesh(('Rosette.' if small else 'Brush.')+'%02d'%i,mats)


def _brush(c,ground):
    mats=[_leaf_colour(k,v) for k,v in (
        ('Bark','#785237'),('Olive','#55572F'),('Old_leaf','#7E6F3C'),
        ('Soft_leaf','#86844F'),('Sunburn','#B59963'))]
    r=Random(SEED_SCRUB)
    pts=[]
    for j,(s,x,d) in enumerate(BRUSH):
        for i in range(r.randint(*SCRUB_PER_CLUMP)):
            a=r.uniform(-pi,pi)
            f=r.uniform(.56,1.19) if i else 1.24
            u=x if i==0 else x+r.gauss(0.,1.42)
            v=d if i==0 else d+r.gauss(0.,.54)
            pts.append(((i+j)%SCRUB_VARIANTS,_root(ground,s,u,v),(-.05,.11,a),
                        (f*r.uniform(.78,1.43),f,f)))
    # A few woody stems on the wettest banks. Grow them in the same
    # low clumps as the straw and keep some banks quite bare.
    outer=Random(SEED_SCRUB+270)
    for j,(x,d,a,b) in enumerate(_OUTER_BEDS):
        if j%5 in (0,3): continue
        for k in range(outer.randint(1,4)):
            u=outer.uniform(-.86,.86)
            h=outer.uniform(.56,1.19)
            for i in range(outer.randint(2,8)):
                q=x+a*u+outer.gauss(0,1.11)
                v=d+b*u+outer.gauss(0,.55)
                f=h*outer.uniform(.71,1.2)
                pts.append((outer.randrange(SCRUB_VARIANTS),_root(ground,1,q,v),
                            (-.06,.14,outer.uniform(-pi,pi)),(f*1.27,f*1.21,f)))
    _scatter(c,'Scrub',[_shrub(k,mats,False) for k in range(SCRUB_VARIANTS)],pts,bend=.21)
    pts=[]
    for s,j in sorted(WEEDS):
        theta=r.uniform(-pi,pi)
        for i in range(r.randint(*WEEDS_PER_FOOT)):
            a=theta+r.uniform(-.58,.58)
            u=B.EDGE_POSTS[j]+.36*cos(a)
            d=B.POST_Y-B.EDGE+.36*sin(a)
            f=r.uniform(.19,.42)
            pts.append((r.randrange(N_WEED_VARIANTS),_root(ground,s,u,d),
                        (-.08,.05,a),(f,f,f)))
    # Occasional runners in silt, just outside the joint. Several shorter
    # plants merge into a single clump between the lost pieces of binder.
    for side,places in JOINTS.items():
        for x in places:
            length=r.uniform(.42,1.24)
            for i in range(r.randint(6,15)):
                u=r.uniform(-1.,1.)
                q=x+length*u
                a=r.uniform(-pi,pi)
                h=r.uniform(.22,.5)*(1.-.56*u*u)
                d=.16+h*.58+r.uniform(-.08,.21)+u*.06
                pts.append((r.randrange(N_WEED_VARIANTS),_root(ground,side,q,d),
                            (-.04,.11,a),(h,h*.82,h)))
    ob=_scatter(c,'Socket_growth',[_shrub(k,mats,True) for k in range(N_WEED_VARIANTS)],pts,bend=.29)
    ob['joint_colonies']=sum(map(len,JOINTS.values()))


def _crust(c,ground):
    """Small overlapping remnants of binder, with a chipped pale edge.
    Only a few centimetres thick. The old top remains at paving grade,
    emerging in the scooped-out depressions and slipping under the dust.
    """
    mats=[_mat('Binder','#312B28',.77), _mat('Worn_seal','#55483E',.85),
          _mat('Friable_edge','#827467',.91)]
    _weather(mats[0],44.,.39,.65,'#67594A',.54)
    _weather(mats[1],23.,.46,.61,'#2A2723',.73)
    _weather(mats[2],37.,.43,.61,'#513931',.67)
    p=_Pieces()
    r=Random(SEED_CRUST)
    for side,start,n in CRUST:
        x=start
        for _ in range(n):
            size,run=_undercut(x,side)
            a=r.uniform(.069,.355)
            depth=r.uniform(.1,.58)*size
            d=r.uniform(1.09,1.63)*depth+.008+.14*r.random()**2
            # Detached chips tilt into the water cuts. Keep the nearest
            # point off the asphalt, even when a flake is long and narrow.
            h=_root(ground,side,x,d)[2]
            top=min(B.BED_Z-.002,r.uniform(-.008,.018)+h)
            pitch=r.uniform(-.011,.011)
            npt=r.randint(5,8)
            base=len(p.p)
            outline=[]
            for j in range(npt):
                angle=(j+r.uniform(-.26,.26))*2*pi/npt
                span=r.uniform(.61,1.08)
                outline.append((span*cos(angle),span*sin(angle)))
            for k in range(3):
                for u,v in outline:
                    f=1. if k==1 else r.uniform(.83,.99)
                    z=top+pitch*u-v*depth*(.048+run*.10)+r.uniform(-.004,.004)
                    # Cut the foot into the bed, leaving a thin worn top.
                    xx=x+f*u*a
                    dd=d+side*depth*f*v
                    floor=_root(ground,side,xx,dd)[2]
                    p.p.append((xx,side*(B.EDGE+dd),min(floor-.025,z-.065)
                                if k==0 else min(floor+.026,z)-(2-k)*.009))
            for j in range(npt):
                k,l=base+j,base+(j+1)%npt
                p.face((k,l,l+npt,k+npt),0)
                p.face((k+npt,l+npt,l+2*npt,k+2*npt),r.choice((0,0,2)))
            p.face(reversed(range(base,base+npt)),0)
            p.face(range(base+2*npt,base+3*npt),r.choice((0,0,1,1,1,1)))
            x+=a*r.uniform(1.03,3.7)
    ob=_place(c,p.mesh('Broken_seal',mats))
    ob['fragments']=sum(k for _,_,k in CRUST)


def _gravel(i,mats):
    p=_Pieces()
    r=Random(SEED_STONE+i)
    def worn(j,k):
        return r.uniform(-.18,.17),r.uniform(-.18,.19)
    p.profile(((-.54,.75),(.15,1.),(.73,.58)),r.randint(4,7),i%len(mats),roughen=worn)
    return p.mesh('Spall.%02d'%i,mats)


def _grit(c,ground):
    mats=[_mat(k,v,variation=.21) for k,v in (
        ('Shale','#514339'),('Iron','#774632'),('Sandstone','#AD7954'),
        ('Ash','#73665D'),('Quartz','#CEAB7F'))]
    r=Random(SEED_GRIT)
    pts=[]
    def place(x,d,s,min_sz,max_sz):
        f=min_sz+(max_sz-min_sz)*r.random()**2
        if d<1.85*f or x>B.THRESHOLD-1.85*f or x<B.END+1.85*f: return
        pts.append((r.randrange(N_STONE_VARIANTS),_root(ground,s,x,d),
                    (r.uniform(-.15,.15),r.uniform(-.22,.22),r.uniform(-pi,pi)),
                    (f,f*r.uniform(.43,.87),f*r.uniform(.21,.47))))
    for s,x,length,y in WINDROWS:
        for j in range(round(length*WINDROW_DENSITY)):
            u=r.uniform(-1,1)
            q=x+u*length*.5
            d=y+.13*sin(.84*q)+r.gauss(0,.112+.15*abs(u))
            place(q,d,s,.012,.068)
    for s,lo,hi in GRIT_RUNS:
        for i in range(round((hi-lo)*EDGE_DENSITY)):
            q=r.uniform(lo,hi)
            w,run=_undercut(q,s)
            d=max(.035, w*r.uniform(.72,1.44)+r.gauss(0,.036))
            if r.random()<.37:
                spall,_,_,_=_breakage(q,d,s)
                d+=r.uniform(-.18,.16+.77*spall+.42*run)
            place(q,d,s,.012,.058)
    # Broader chips are embedded in the windward face of the deposits.
    # Loose smaller material spills down the short, steeper backs.
    for side,rows in DRIFTS.items():
        for x,length,width,h in rows:
            for j in range(2):
                place(x+r.uniform(-1.,1.),r.uniform(.25,.65),side,.045,.095)
            for j in range(round(10*length)):
                u=r.uniform(-1,1)
                d=max(.093,.54*width*(1-u*u)+r.gauss(0,.17))
                place(x+length*u+side*d*1.26,d,side,.019,.058)
    _scatter(c,'Grit',[_gravel(i,mats) for i in range(N_STONE_VARIANTS)],pts)


def build():
    """Build both banks on the animated field. No frame evaluation needed."""
    c=bpy.data.collections.new('VERGE')
    bpy.context.scene.collection.children.link(c)
    ground_material=_soil()
    ground={s:_terrain(c,s,ground_material) for s in SIDES}
    _fittings(c,ground)
    _grass(c,ground)
    _fallow(c,ground)
    _brush(c,ground)
    _crust(c,ground)
    _grit(c,ground)
    for m in {m for ob in c.objects for m in ob.data.materials}:
        _organise(m)
