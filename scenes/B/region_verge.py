"""Gando • the dry cuttings between 03 and the sea, in (t, s, z) field metres.

The soil carries the service ruts and the four drainage cuts. Planting and
stones are sampled on the actual triangles. Instances remain instances.
No handlers, files to fetch, random state outside this module, or lighting.
"""
import bpy
import base
import shared
from math import sin, cos, pi, exp, hypot, radians
from random import Random
from bisect import bisect_right
from functools import lru_cache
import numpy as np

P = 'VERGE_'
GROUND_SEED = 3761973
STRAW_SEED = 3068
SCRUB_SEED = 73
STONE_SEED = 3006376
WIND_SEED = 210
Z = base.SHOULDER_Z
X = base.EDGE
A, B = base.FIELD_START, base.FIELD_END
L = base.RUNWAY_L
LIMITS = {-1: -base.APRON_EDGE, 1:base.LITTORAL}
WIND = radians(base.WIND_FROM - base.HEADING)
WX, WY = -sin(WIND), -cos(WIND)
PORT_SOCK = base.SOCKS[1][:2]
SOIL = P+'soil'
LEAF = P+'drying'
# Positive t is to sea. Inner and outer swales carry the short winter rains.
SWALES = {-1: (33., 83.), 1: (36., 123.)}
# Scour follows bends in the swales.
PITS = ((-1,0,1276),(-1,1,1362),(1,0,1388),(1,1,1808),(1,0,1881))
CULVERTS = ((-1,0,1414),(1,0,1456),(1,1,1864))
LOW_CROSSING=(1,1,1779.7)
OUTFALLS=CULVERTS+(LOW_CROSSING,)
# Elbows eroded out of the grass line, with intermittent drifts of sand.
ELBOWS = ((-28,1255),(-53,1334),(-38,1396),(-50,1598),(-82,1890),
          (33,1315),(40,1514),(45,1756),(108,1812),(138,1850),(66,1934))
FANS = ((-34,1263),(-63,1372),(49,1360),(76,1591),(137,1792),(92,1843),(147,1893))
# Exposures of the old volcanic pavement. Centre, width, length and
# transverse slope of each seam, under a thinning skin of windblown fines.
OUTCROPS = (
    (-48,1288,6,14,.26),(-66,1338,8,18,-.42),(-72,1387,9,19,.13),
    (89,1341,11,29,-.20),(129,1402,12,18,.42),(75,1496,8,28,-.56),
    (112,1611,10,16,.18),(128,1694,16,29,.26),(97,1760,9,22,-.22),
    (150,1782,7,15,.37),(116,1797,13,17,.44),(147,1824,8,13,-.61),
    (81,1825,11,22,-.21),(134,1844,12,21,-.48),(101,1877,8,19,.36),
    (155,1870,7,13,.26),(123,1901,11,22,-.45),(87,1945,8,30,.52))
CLAST_SEED = 300617
CLAST_GROUPS = (7,12)
# Sand bars where short-lived freshets entered the western swale. The
# mouths spread out over the bank. Old grass hangs on to their margins.
# Entry station, reach, slope, width, side of surviving vegetation.
BARS = ((1305.2,24.,.31,2.4,-1.),(1346.7,28.,.83,3.4,1.),
        (1364.5,33.,.68,3.25,-1.),(1377.6,21.,.94,2.1,1.),
        (1409.4,27.,-.31,3.1,1.))
BAR_SEED = 141473
BAR_BUNCHES = 14
BAR_DEBRIS = 182
OUTER_LIP = ((1352.8,1.87,24),(1355.95,2.68,55),(1359.1,2.73,31),
             (1366.3,2.11,17),(1375.9,3.15,29))
# Paths beside the light chain, plus an out-and-back turn near each sleeve.
TRACK = 26.35
GAUGE = 1.62
# Each pair gives the mast and the t coordinate where a double track starts.
LANES = ((base.SOCKS[0], TRACK), (base.SOCKS[1], base.APRON_EDGE))

# Anchors from the pan envelopes. Sizes are half-width, half-length, and
# number of seed heads that each break up into smaller rooted offsets.
COLONIES = (
    (-32,1240,4,10,12), (-41,1258,7,15,25), (-59,1281,6,11,15),
    (-32,1298,3,14,21), (-49,1319,7,10,15), (-60,1336,5,18,28),
    (-73,1352,6,14,13), (-33,1369,3,15,24), (-56,1381,8,16,17),
    (-77,1378,7,11,18), (-45,1422,6,15,21), (-36,1460,6,11,12),
    (32,1277,3,10,15), (71,1355,7,16,22), (39,1397,4,21,18),
    (113,1501,12,19,24), (56,1538,6,10,15), (127,1630,8,23,26),
    (39,1739,5,14,16), (69,1760,8,15,22), (114,1770,10,11,32),
    (147,1789,7,14,29), (90,1785,8,16,24), (35,1801,5,19,25),
    (130,1809,6,13,32), (156,1819,5,16,29), (60,1832,9,16,19),
    (117,1831,7,14,34), (87,1848,7,17,19), (145,1863,10,14,27),
    (32,1873,4,20,19), (117,1882,9,20,31), (54,1900,7,16,24),
    (158,1903,6,15,21), (91,1915,6,17,25), (125,1932,10,22,24),
    (73,1955,9,21,18), (36,1982,4,21,20))
# The worn edges of the rise. These are the taller centres, not their satellites.
SCRUB = (
    (-58,1272,.52), (-56,1308,.56), (-88,1391,.61), (-67,1463,.52),
    (62,1258,.73), (70,1327,.81), (110,1328,.89), (128,1367,.92),
    (59,1387,.74), (139,1426,.98), (57,1397,.58), (106,1474,.79),
    (62,1518,.66), (141,1554,.97), (108,1557,.77), (81,1622,.68),
    (157,1678,1.), (152,1741,.65), (98,1808,1.10), (145,1882,.97),
    (-71,1684,.72), (-92,1914,.56), (-63,2057,.62), (-89,2104,.76))
PRESS = ((-33,1309),(32,1351),(37,1761),(53,1828),(83,1905))
CROPPED = ((-34,1397),(-36,1725),(-75,1805),(32,1497),(41,1921))
TANGLES = (2,5,7,9,13,16,18,23)
SCORCHED = 14
# (height, spread, number of blades, taper, arched dry tips, base, sunward edge)
TUFTS = (
    (.34,.18,43,.014,.18,'805638','E3C184'),
    (.27,.30,38,.021,.40,'796353','C1AC8B'),
    (.23,.19,26,.023,.14,'815A37','E8CB8B'),
    (.31,.20,50,.013,.21,'876247','CC9E73'),
    (.38,.23,54,.011,.23,'73533B','CE9851'),
    (.22,.26,37,.017,.45,'796A51','C9BD8A'),
    (.33,.16,31,.017,.26,'8C7651','ECDDB9'),
    (.28,.25,58,.010,.37,'705039','CEA465'),
    (.12,.18,29,.019,.32,'8C5F3F','C3A46D'),
    (.095,.22,33,.026,.42,'6A543D','DAB376'),
    (.24,.19,43,.017,.32,'49352E','88623F'))
# Thorn, saltbush and sheltered grey-green brush.
BUSHES = (
    (.84,.69,29,'5E4D41','BC9F70'), (.93,.72,29,'625741','B2AD77'),
    (.79,.90,33,'786346','C1B18C'), (.98,.62,25,'5B5547','ACAEA0'),
    (.66,.57,19,'54563F','98A66D'))
# The wind opens the crowns on the seaward scarp. The second component
# is the fraction of young foliage on the windward tips.
BRUSH_FORM = ((.78,.05),(.70,.45),(.88,.23),(.69,.72),(.85,.52))
# Old woody stems below two stands in the near sweep. The broken
# centre and the young trailing shoots take the key quite differently.
OLD_STEMS = ((18,.33,.45,12,.84),(18,.28,-.24,11,.90),(18,-.41,-2.37,13,.72),
             (19,.35,-.43,12,.79),(19,-.11,.34,11,.95),
             (19,.19,-2.03,13,.62),(19,.10,-2.37,11,.82))
# Stands missed by the mower above the drainage cut. Lengths along the
# runway are staggered so the wake travels across them a few frames apart.
PLUME=len(TUFTS)+len(BUSHES)
LEADER=PLUME+1
# Short lived plants in sheltered patches on the banks. Indices follow
# the names in the instance collection. Heights include a margin for drag.
REED,THISTLE,SILVER,LAID=range(LEADER+1,LEADER+5)
HEIGHTS={REED:.63, THISTLE:.54, SILVER:.42, LAID:.21}
WASH_SEED=23061973
SHOOT_SEED=38722
SHOOT_COUNT=10
# New growth survives above the old thorn in the lee of the first stand.
# A fork in the second has been stripped out by the wind.
LEADERS=((18,-.19,-.14,1.),(18,.38,.40,1.065),(18,.48,-.65,.83),
         (18,-.32,-.37,.99),(18,.25,-2.69,.65),
         (19,.07,-1.94,.72),(19,.5,-2.37,.88),(19,.25,-1.85,.67))
SEED_BANKS = ((-31.8,1293.,4.3,68),(-32.5,1337.,6.2,114),(-31.2,1405.,3.5,54),
              (33.,1749.,3.5,80),(31.4,1783.,6.5,160),(32.,1810.,3.2,63),
              (33.1,1846.,7.3,120),(31.8,1884.,7.4,183),(31.,1894.,2.7,48),
              (31.5,1915.,5.3,108),(34.,1961.,3.4,72))
# Loose infill is concentrated where a long pan crosses each shoulder.
INFILL = ((-1,1192,1488,19700),(-1,1490,2145,6100),
          (1,1160,1730,17200),(1,1700,2004,25400),(1,2004,2540,2200))

# Narrow broken seams on the cut banks of the inner swale and outer shelf.
# Their interruption is important at grazing angles in S4.
HEEL = ((-1,1227,1451,19), (1,1295,1579,14), (1,1716,2028,28))
LIP = ((1309,1730,29),(1758,1936,44))
MOUTHS = 160
SCOUR_PATCHES = 13
SEAM_CHIPS = 1776
WASH_CHIPS = 253
# Shingle caught at the foot of the higher, salt-scoured shelf.
SHELF_LIMITS = (1740.4,1938.)
SHINGLE_POCKETS = 48
SHELF_SEED = 1828

STONE = P+'salt'
# Grey volcanic chips; one in a few is the chalky heart of a broken aggregate.
BASALT = ('645144','51413D','AE9784','5C514D','7F6550','806958','AB886B','463C37','665A50','96755B')
BANDS = ((-1,0,1295,37.),(-1,1,1385,59.),(1,0,1508,54.),
         (1,1,1785,39.),(1,0,1844,47.),(1,1,1908,67.))
FAN_CHIPS = 294
BED_CHIPS = 495
PIT_CHIPS = 188
EDGE_CHIPS = 1840


@lru_cache(None)
def rgb(x):
    return shared._linear('#'+x)[:3]

def tint(c,k):
    return c[0]*k,c[1]*k,c[2]*k

def blend(a,b,k):
    return tuple(x+(y-x)*k for x,y in zip(a,b))

def clamp(x):
    return min(1.,max(0.,x))

def bell(x):
    return 0. if abs(x)>3.2 else exp(-x*x)

def track(s,sign):
    return TRACK+.23*sin(.035*s+sign)+.16*sin(.081*s)

def cut(s,sign,j):
    a=SWALES[sign][j]
    return a+(1.+j)*(.76*sin(.061*s+j)+.52*cos(.093*s+sign)+.25*sin(.154*s))

def shoulder_turnout(t,s):
    """Distance from the flared margin of a taxi exit. Negative in pavement."""
    if t>0:
        return 500.
    u=(t+X)/(base.TAXI_T+X)
    flare=18.*max(0.,1.-(-t-X)/26.)**2
    return min((abs(s-a-(b-a)*u)-flare)/hypot(1.,(b-a)/(base.TAXI_T+X))
               for a,b in base.LINKS)-.5*base.LINK_W

def access(t):
    """Length along a lateral vehicle track, its centreline and arc factor."""
    (a,b,h),start=LANES[int(t<0)]
    u=(t-start)/(a-start)
    f=min(1.,max(0.,u))
    if t<0:
        # Hug the north side of the 1930 exit rather than cutting across it.
        y=49.*(1-f)+4.8*sin(pi*f)-1.5*sin(2*pi*f)
        slope=(-49.+4.8*pi*cos(pi*f)-3*pi*cos(2*pi*f))/(a-start)
    else:
        y=-13.*(1-f)**2+4.8*sin(pi*f)-1.4*sin(f*2*pi)
        slope=(26.*(1-f)+4.8*pi*cos(pi*f)-2.8*pi*cos(f*2*pi))/(a-start)
    return u,b+y,hypot(1.,slope)

def lane(t,s):
    u,y,k=access(t)
    return (s-y)/k if -.02<u<1.04 else 1000.

def patrol(s):
    """A much older pair of wheel stains. Approach the east outfall on
    the high bank, curving out around the broken ground above the wash."""
    return 130.7-5.1*sin(.042*(s-1787.))+.88*sin(.114*s+.4)-.031*(s-1787.)

def tread(t,s):
    return (t-patrol(s))*.973

def trail_weight(s):
    return base.smooth(1746.,1767.,s)*base.smooth(1845.,1824.,s)

def rut_access(vs,fs,cs,sign,patrolling=False):
    """Split the actual soil at both tyre impressions, preserving each triangle's
    existing crossfall. The marks dissolve into the intact crown of the shoulder.
    """
    (a,b,h),start=LANES[int(sign<0)]
    low,high=(b-14.,b+62.) if sign<0 else (b-21.,b+12.)
    if patrolling:
        low,high=1742.,1851.
    out=[]
    d={}
    strength={}
    for i,(t,s,z) in enumerate(vs):
        if not low<s<high: continue
        if patrolling:
            if t>111.:
                strength[i]=trail_weight(s)
                d[i]=tread(t,s)
            continue
        u,y,k=access(t)
        if -.18<u<1.26:
            strength[i]=base.smooth(.015,.115,u)*base.smooth(.98,.835,u)
            d[i]=(s-y)/k
    intersections={}
    def split(i,j,x):
        if abs(x-d[i])<1.e-6: return i
        if abs(x-d[j])<1.e-6: return j
        key=(min(i,j),max(i,j),x)
        if key in intersections: return intersections[key]
        f=(x-d[i])/(d[j]-d[i])
        k=len(vs)
        intersections[key]=k
        vs.append(blend(vs[i],vs[j],f))
        cs.append(blend(cs[i],cs[j],f))
        d[k]=x
        strength[k]=strength[i]+f*(strength[j]-strength[i])
        return k
    def face(indices):
        polygon=tuple(dict.fromkeys(indices))
        if len(polygon)>2: out.append(polygon)
    splits=(-1.83,-1.12,-.97,-.81,-.67,-.54,0.,.54,.67,.81,.97,1.12,1.83)
    if patrolling:
        splits=(-1.48,-1.12,-.95,-.81,-.61,-.45,.36,.60,.81,.94,1.14,1.5)
    for poly in fs:
        if not all(k in d for k in poly) or not any(strength[k] for k in poly):
            out.append(poly)
            continue
        for x in splits:
            if min(d[k] for k in poly)>=x or max(d[k] for k in poly)<=x: continue
            left,right=[],[]
            i=poly[-1]
            for j in poly:
                if (d[i]<x)!=(d[j]<x):
                    k=split(i,j,x)
                    left.append(k)
                    right.append(k)
                (left if d[j]<x else right).append(j)
                i=j
            face(left)
            poly=tuple(dict.fromkeys(right))
            if len(poly)<3: break
        face(poly)
    for i,dist in d.items():
        if not strength[i] or abs(dist)>1.83: continue
        t,s,z=vs[i]
        wheel=bell((abs(dist)-.5*GAUGE)/.145)
        lip=bell((abs(dist)-1.09)/.11)
        w=strength[i]*(.81+.13*sin(t*.62+s*.34)+.06*cos(t*3.65))
        if patrolling:
            # Slightly different use on either side. The wind has softened
            # the outside turn, with patches of the old dark pan showing through.
            side=1 if dist>0 else -1
            exposed=.5+.5*cos(.47*s+.67*side+.24*sin(1.09*s))
            w*=.85-.29*sin(.23*s+side*.53)-.21*sin(.86*s+.24*t)
            groove=bell((abs(dist)-.81-.055*sin(.59*s+side))/(.16+.073*exposed))
            rim=bell((abs(dist)-1.11)/.126)
            shoulder=bell(dist/1.12)
            vs[i]=(t,s,z+w*(.019*rim-(.02+.02*exposed)*groove))
            grit=blend(cs[i],rgb('CBAB82'),clamp(w*(.255*shoulder+.36*rim)))
            cs[i]=(*tint(grit,1.-(.23+.30*exposed)*groove*w),1.)
            continue
        vs[i]=(t,s,z-(.034*wheel-.011*lip)*w)
        cs[i]=(*tint(cs[i],1.-(.41*wheel-.134*lip)*w),1.)
    return out

def bare(t,s):
    v=0.
    for i,(x,y) in enumerate(ELBOWS):
        if abs(s-y)<24 and abs(t-x)<18:
            bend=abs(s-y)*(.42 if i%2 else -.59)
            v=max(v,bell((t-x-bend)/5.7)*bell((s-y)/10.5))
    return v

def sand(t,s):
    v=0.
    for i,(x,y) in enumerate(FANS):
        if -28<s-y<7 and abs(t-x)<15:
            d=(y-s)
            v=max(v,bell((t-x-d*WX)/(4.7-.086*max(0.,d)))*bell(d/(11.5 if d>0 else 3.4)))
    return v

def exposure(t,s):
    """The coarser fraction survives in lobes, with a broken upper edge."""
    exposed=0.
    for a,b,w,l,slope in OUTCROPS:
        if abs(s-b)>2.1*l or abs(t-a)>2.*w+abs((s-b)*slope): continue
        along=(s-b)/l
        v=(t-a-slope*(s-b))/w+.23*sin(.36*s+.15*t)+.14*cos(.31*t-.19*s)
        exposed=max(exposed,bell(v)*bell(along*(1.45 if along>0 else .94)))
    return exposed

def bar_profile(t,bar):
    b,l,slope,w,side=bar
    x=t+cut(b,-1,1)
    y=b+slope*x+1.15*sin(.38*x+.61*b)+.67*cos(.71*x+b)
    width=w*(1.17-.56*clamp(x/l)+.15*sin(.65*x))
    weight=base.smooth(-5.,.65,x)*base.smooth(l,l*.38,x)
    return y,width,weight

def runout(t,s):
    if not (-93.<t<-48. and 1294.<s<1425.): return 0.
    v=0.
    for bar in BARS:
        if abs(s-bar[0])>37.: continue
        y,w,weight=bar_profile(t,bar)
        v=max(v,weight*bell((s-y)/w))
    return v

def clipped(t,s,margin=1.):
    return base.release_view(t,s) or (t<0 and (base.release_view(t,s-margin) or base.release_view(t,s+margin)))

def clear(t,s,pad=0.,drain=False):
    """Plant keep-outs. These include wind throw & the rounded exits."""
    sign=1 if t>0 else -1
    x=abs(t)
    if x<28.25+pad or x>LIMITS[sign]-pad or s<A+pad or s>B-pad:
        return False
    if t<0 and shoulder_turnout(t,s)<4.+pad:
        return False
    if abs(lane(t,s))<1.55+pad:
        return False
    if any(abs(t-a)<2.+pad and abs(s-b)<2.+pad for a,b,_ in base.SOCKS):
        return False
    if any(abs(t-a)<4.5+pad and abs(s-b)<2.+pad for a,b in base.VASIS):
        return False
    return drain or not any(sign==k and abs(s-y)<3.5+pad and abs(x-cut(y,k,j))<2.9+pad
                   for k,j,y in OUTFALLS)

def mesh(c,name,vs,fs,mat=None,smooth=False):
    m=bpy.data.meshes.new(P+name)
    m.from_pydata(vs,[],fs)
    m.update()
    if mat: m.materials.append(mat)
    if smooth:
        m.polygons.foreach_set('use_smooth',np.ones(len(fs),dtype=bool))
    ob=bpy.data.objects.new(P+name,m)
    c.objects.link(ob)
    ob.parent=base.field()
    return ob

def attrib(ob,name,dtype,values):
    a=ob.data.attributes.new(name=name,type=dtype,domain='POINT')
    key={'FLOAT_COLOR':'color','FLOAT_VECTOR':'vector','FLOAT':'value','INT':'value'}[dtype]
    a.data.foreach_set(key,np.array(values,dtype='i' if dtype=='INT' else 'f').ravel())

def material(name,tag,swatch,spec=.14,rough=.87):
    mat=bpy.data.materials.new(P+name)
    mat.diffuse_color=(*rgb(swatch),1)
    mat.use_nodes=True
    tree=mat.node_tree
    p=tree.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value=rough
    p.inputs['Specular IOR Level'].default_value=spec
    col=tree.nodes.new('ShaderNodeAttribute')
    col.attribute_name=tag
    col.location=(-860,260)
    tree.links.new(col.outputs[0],p.inputs['Base Color'])
    return mat,tree,p,col.outputs[0]

def mineral_skin(tree,local):
    """Use just the 15 m CC0 albedo as a mask of aggregate in the graded
    earth. Two distorted, differently oriented samples share one texture.
    The standard loader packs it with the shot."""
    import assets
    n=tree.nodes.new
    link=tree.links.new
    image=bpy.data.images.load(assets.path('coast_sand_01','color'),check_existing=False)
    image.name=P+'Beach shingle • coast_sand_01'
    mask=n('ShaderNodeTexNoise')
    mask.location=(-2060,-1050)
    mask.inputs['Scale'].default_value=.096
    mask.inputs['Detail'].default_value=2.7
    link(local,mask.inputs[0])
    w=n('ShaderNodeMapRange')
    w.location=(-1690,-850)
    w.inputs[1].default_value=.417
    w.inputs[2].default_value=.59
    link(mask.outputs['Fac'],w.inputs[0])
    drift=n('ShaderNodeVectorMath')
    drift.operation='SCALE'
    drift.location=(-1830,-1200)
    drift.inputs['Scale'].default_value=4.8
    link(mask.outputs['Color'],drift.inputs[0])
    sumvec=n('ShaderNodeVectorMath')
    sumvec.operation='ADD'
    sumvec.location=(-1620,-1210)
    link(local,sumvec.inputs[0])
    link(drift.outputs[0],sumvec.inputs[1])
    choice=n('ShaderNodeMixRGB')
    choice.location=(-845,-1070)
    link(w.outputs[0],choice.inputs[0])
    for i,(theta,size) in enumerate(((.52,15.),(-.95,13.7))):
        m=n('ShaderNodeMapping')
        m.location=(-1410,-961-405*i)
        m.inputs['Rotation'].default_value=(0.,0.,theta)
        m.inputs['Scale'].default_value=(1./size,1./size,1.)
        link(sumvec.outputs[0],m.inputs[0])
        tex=n('ShaderNodeTexImage')
        tex.location=(-1180,-935-405*i)
        tex.image=image
        link(m.outputs[0],tex.inputs['Vector'])
        link(tex.outputs['Color'],choice.inputs[1+i])
    average=n('ShaderNodeVectorMath')
    average.operation='MULTIPLY_ADD'
    average.location=(-622,-1000)
    average.inputs[1].default_value=(3.68,4.67,6.75)
    average.inputs[2].default_value=(.155,.155,.155)
    link(choice.outputs[0],average.inputs[0])
    return average.outputs[0],choice.outputs[0]

def scree_shader():
    """Object metres stay fixed to the ground across the floating origin."""
    mat,tree,p,col=material('Sunburnt stubble and tuff',SOIL,'AE8764',.065,.91)
    n=tree.nodes.new
    link=tree.links.new
    tc=n('ShaderNodeTexCoord')
    tc.location=(-2370,-420)
    def layer(x,y,scale,detail,loc,rough=.61):
        vec=n('ShaderNodeVectorMath')
        vec.location=(-1230,loc)
        vec.operation='MULTIPLY'
        vec.inputs[1].default_value=(x,y,1.)
        link(tc.outputs['Object'],vec.inputs[0])
        q=n('ShaderNodeTexNoise')
        q.location=(-1000,loc)
        q.inputs['Scale'].default_value=scale
        q.inputs['Detail'].default_value=detail
        q.inputs['Roughness'].default_value=rough
        link(vec.outputs[0],q.inputs['Vector'])
        return q.outputs['Fac']
    def grade(v,lo,hi,loc,a=.34,b=.65):
        m=n('ShaderNodeMapRange')
        m.location=loc
        m.inputs[1].default_value=a
        m.inputs[2].default_value=b
        m.inputs[3].default_value=lo
        m.inputs[4].default_value=hi
        link(v,m.inputs[0])
        return m.outputs[0]
    def darken(v,w,loc):
        m=n('ShaderNodeVectorMath')
        m.location=loc
        m.operation='SCALE'
        link(v,m.inputs[0])
        link(w,m.inputs['Scale'])
        return m.outputs[0]
    shelves=layer(1.35,.74,.44,4.2,-80)
    crumbs=layer(1.,.82,4.8,2.5,-480)
    c=darken(col,grade(shelves,.75,1.22,(-740,-90)),(-490,220))
    c=darken(c,grade(crumbs,.81,1.13,(-740,-410)),(-260,230))
    aggregate,grain=mineral_skin(tree,tc.outputs['Object'])
    top=n('ShaderNodeVectorMath')
    top.location=(-182,420)
    top.operation='MULTIPLY'
    link(c,top.inputs[0])
    link(aggregate,top.inputs[1])
    link(top.outputs[0],p.inputs[0])
    link(grade(shelves,.76,.97,(-440,-65)),p.inputs['Roughness'])
    b=n('ShaderNodeBump')
    b.location=(-200,-140)
    b.inputs['Strength'].default_value=.42
    b.inputs['Distance'].default_value=.027
    link(grain,b.inputs['Height'])
    link(b.outputs[0],p.inputs['Normal'])
    return mat

def shelf(s):
    """Offset from the sea boundary, height and width of the broken berm."""
    bend=sin(.118*s+.47*cos(.21*s))+.57*cos(.313*s+.52)
    width=1.75+.56*cos(.46*s)+.3*sin(.184*s)
    height=clamp(.50+.32*sin(.276*s+1.8)+.25*cos(.59*s)+.18*sin(.94*s))
    return 6.7+2.38*bend+.69*sin(.689*s),height,width

def upper_beach(t,s,z,c):
    """Low windrow of volcanic gravel and loose, bleached sand. Sand fills
    the breaches. Level the last apron to meet the coastal ground exactly."""
    edge=base.LITTORAL-t
    centre,h,w=shelf(s)
    d=edge-centre
    merge=base.smooth(0.,2.8,edge)*base.smooth(18.,12.,edge)
    ridge=bell(d/w)
    flank=bell((d+w*.94)/(w*.80))
    # Scattered ribs on the remaining fines catch cross-light.
    runnel=sin(.83*t+.72*s+1.08*sin(.52*s-.46*t))
    rise=h*(.19*ridge+.057*flank)+.032*runnel
    z=Z+(z-Z)*base.smooth(.65,4.9,edge)+rise*merge
    c=blend(c,rgb('765A51'),merge*(.37+.51*h)*ridge)
    c=blend(c,rgb('D4BA91'),merge*(.43+.32*runnel)*flank)
    beach=base.smooth(1.26,-2.5,d)*base.smooth(10.,1.2,edge)
    c=blend(c,rgb('B6977B'),beach*.93)
    return z,c

# The head of each lobe runs across the banks. Dark fragments and dry
# stalks are caught at the last high-water line. Profile is shared by
# the substrate and both scatter passes. (t,s, slope, reach, width)
RUNNELS=(
    (125.7,1760.4,.62,8.8,2.3),(122.5,1770.7,-.74,10.1,1.3),
    (119.3,1779.4,.32,10.5,2.6),(115.8,1790.7,-.47,12.2,1.9),
    (126.6,1797.3,.52,13.,2.55),(137.3,1797.9,-.83,7.4,1.54),
    (125.9,1808.4,-.53,10.,2.8),(120.1,1820.4,.78,8.1,1.46),
    (34.,1253.3,.71,7.3,2.4),(40.2,1321.,-.72,11.2,1.45),
    (39.9,1350.3,.39,10.,2.7),(42.3,1381.7,-.54,12.1,1.87),
    (46.,1452.,-.49,13.,2.7),(36.8,1488.,.62,9.1,1.4),
    (-35.,1422.8,-.58,8.,1.65),(-44.,1410.,.83,7.4,1.74),
    (-49.4,1435.,-.39,8.3,3.21),(-32.,1273.6,.48,10.2,1.5))

def flow(t,fan):
    a,b,angle,r,w=fan
    u=(t-a)/r
    y=b+angle*(t-a)+.71*sin(.59*t+.1*b)+.44*cos(.95*t+.41*b)
    return y,w*(.98+.27*cos(4.4*u+b)-.21*u),bell(u*1.21)

def high_water(t,s,z,c):
    for fan in RUNNELS:
        a,b,angle,r,w=fan
        if abs(t-a)>1.7*r or abs(s-b)>1.8*r: continue
        y,span,weight=flow(t,fan)
        d=(s-y)/span
        bank=bell((d-.75)*1.47)*weight
        fines=bell((d+.5)*.91)*weight
        z+=.036*bank-.024*fines
        c=blend(c,rgb('755A47'),.71*bank)
        c=blend(c,rgb('BC9E7D'),.70*fines)
    return z,c

# Shoulder dust is driven along the edge, caught intermittently by
# the slightly raised surface and old lamp service tyre marks.
def drift(s,sign):
    ridge=.44*sin(.28*s+sign)+.22*cos(.72*s+.19*sign)+.24*sin(.091*s+.5)
    return base.smooth(-.15,.63,ridge)

def soil(t,s,sign):
    x=abs(t)
    d=x-X
    # Warm buff pediment with darker exposures and occasional pale salt.
    weight=.43+.19*sin(.087*t+.11*s+cos(.31*t))+ .16*sin(.23*t-.036*s)+.13*cos(.51*t+.061*s)
    mounds=.46*sin(.41*t+.259*s)+.27*cos(.82*t-.431*s)+.16*sin(1.52*t+.74*s)
    c=blend(rgb('75625F'),rgb('C5AA87'),clamp(weight+.27*mounds))
    z=Z+(.037+.10*mounds+.034*sin(.147*t-.07*s))*clamp((d-4.4)/6.)
    # The verge is mown to the lighting line. Dust clouds the crumbling binder.
    if d<7.:
        a=base.smooth(3.1,6.8,d)
        c=blend(rgb('AB977E'),c,a)
        w=abs(x-track(s,sign))
        rut=bell((w-.5*GAUGE)/.16)
        c=tint(c,(1.-.38*rut)*(.94+.094*sin(.19*s+1.86*t)))
        z-=.024*rut
        c=blend(c,rgb('C5AB87'),(.15+.11*sin(s*.32))*bell((w-.06)/.47))
        edge=drift(s,sign)
        windward=bell((d-.94+edge*.54)/(.73+.59*edge))
        c=blend(rgb('675D59'),c,base.smooth(.46,1.48,d+.19*sin(.24*s)+.29*cos(.81*s)))
        c=blend(c,rgb('C7A779'),.87*edge*windward)
    else:
        # The outer ground has never been rolled. The exposed stone is
        # darker and cooler than the pale shoulder. Leave interruptions
        # where the drains have spread a new fan of sand over it.
        rock=exposure(t,s)*base.smooth(8.,18.,d)
        grit=.86 if sign<0 else .32+.54*base.smooth(1680.,1740.,s)
        c=blend(c,rgb('655B55'),clamp(rock*grit*(1.+.56*mounds)))
        z+=rock*(.064+.058*mounds)
        for j in range(2):
            delta=x-cut(s,sign,j)
            w=1.12+.29*sin(.146*s+sign)+.48*j
            if sign<0 and j==1:
                # The outer bank has slumped into the scoured bends.
                fall=base.smooth(1290.,1320.,s)*base.smooth(1420.,1395.,s)
                w+=fall*(.26*sin(.63*s)+.38*cos(.91*s+.4))
                delta+=fall*.44*sin(s*.93+.5*cos(s))
            floor_weight=bell(delta/w)
            bank=bell((abs(delta)-w*1.63)/.79)
            ripple=.023*cos(1.15*s+.44*t)+.014*sin(.64*s+1.9*t)
            silt=clamp(.37+.32*cos(.21*s+t*.14)+.23*sin(.44*s-.45*t)+.19*cos(.85*s))
            z+=(.072+ripple)*bank-(.186-.083*silt)*floor_weight
            c=blend(c,rgb('6D5850'),floor_weight*(.83-.54*silt))
            c=tint(c,1.+.15*bank)
            for k,h,b in PITS:
                if k==sign and j==h and abs(s-b)<8.5:
                    e=bell((s-b)/2.65)*bell((delta-.37)/1.85)
                    z-=.165*e
                    c=tint(c,1.-.51*e)
        # Discontinuous oxidation bands along the wind-scoured edges of the pans.
        for side,j,centre,length in BANDS:
            if side==sign and abs(s-centre)<length:
                u=(s-centre)/length
                v=x-cut(s,sign,j)
                oxide=bell(2.9*u)*bell((v+.9*cos(.8*t+.33*s))/3.62)
                c=blend(c,rgb('725750'),oxide*(.56+.26*sin(.9*s+.21*t)))
        e=bare(t,s)
        z-=.054*e
        c=blend(c,rgb('C2AF96'),e)
        c=blend(c,rgb('DBC9A8'),sand(t,s))
        if sign<0:
            fresh=runout(t,s)
            z+=fresh*(.15*bell((x-cut(s,sign,1))/2.7)-.052)
            c=blend(c,rgb('D4BD9C'),.63*fresh)
        if t>80. and 1690.<s<1950.:
            # Dull the chalk in the near sweep. Wind exposes a grey-gold
            # crust between the scoria and the pockets of clean bright sand.
            worn=base.smooth(80.,111.,t)*base.smooth(1690.,1750.,s)*base.smooth(1950.,1870.,s)
            c=blend(c,rgb('A5886B'),worn*(.22+.27*bare(t,s)+.31*sand(t,s)))
            c=tint(c,1.-.12*worn*base.smooth(114.,139.,t))
        if 1190.<s<1511. or (t>96. and 1735.<s<1840.):
            z,c=high_water(t,s,z,c)
        worn=abs(lane(t,s))
        if worn<3:
            c=blend(c,rgb('C6AD8F'),.8*bell(worn/1.7))
            z-=.03*bell(worn/1.2)
    # Protect the slit of daylight and flatten the isolated signal footings.
    if clipped(t,s,6):
        z=min(z,-.023)
        c=blend(c,rgb('C9AD8D'),.61)
    for a,b,_ in base.SOCKS:
        if abs(t-a)<8 and abs(s-b)<8:
            z=Z+(z-Z)*base.smooth(4,8,hypot(t-a,s-b))
    for a,b in base.VASIS:
        if abs(t-a)<9 and abs(s-b)<6:
            z=Z
    z=Z+(z-Z)*clamp(min(LIMITS[sign]-x,s-A,B-s)/4.)
    if t>base.LITTORAL-18.:
        z,c=upper_beach(t,s,z,c)
    if t<0:
        clearance=shoulder_turnout(t,s)
        r=base.smooth(11,4,clearance)
        z=z*(1-r)-.058*r
        c=blend(c,rgb('A29887'),r)
        # On the high lip of the northern link the sleeve footing stands
        # 3.39 metres clear of asphalt. Recover grade only on its landward side.
        if clearance>1.12:
            dx=max(abs(t-PORT_SOCK[0]),abs(s-PORT_SOCK[1]))
            foot=base.smooth(3.4,1.51,dx)
            if d<2. and clearance>3.:
                foot=max(foot,base.smooth(2.,1.43,d))
            z=z+(Z-z)*foot
    return z,(*c,1.)

def rows(sign):
    points={A,B,0.,L}
    for a,b,step in ((A,1060.,26.),(1060.,1180.,8.),(1180.,2120.,2.4),(2120.,B,24.)):
        points.update(np.arange(a,b,step).tolist())
    for a,b in base.LINKS:
        points.update(np.arange(min(a,b)-62,max(a,b)+63,7.5).tolist())
    for y in base.LAMP_S:
        if 0.<shoulder_turnout(-base.LAMP_T,y)<15.:
            points.update((y-1.55,y,y+1.55))
    points.update(PORT_SOCK[1]+d for d in (-1.5,-.75,.75,1.5))
    for a,b,h in base.SOCKS:
        points.update([b+d for d in (range(-16,11) if a>0 else range(-4,48,2))])
    for _,_,s in PITS+CULVERTS:
        points.update([s+d for d in (-5,-3,-2,-1,0,1,2,3,5)])
    for _,s in base.VASIS:
        points.update([s-4,s,s+4])
    if sign>0:
        lo,hi=SHELF_LIMITS
        points.update(np.arange(lo,hi,2.4).tolist())
    else:
        for b,*_ in BARS:
            points.update(b+u for u in (-3.,-1.4,.3,2.,4.1))
    # Avoid sub-centimetre slivers where two sets of samples almost coincide.
    unique=[]
    for y in sorted(points):
        if unique and y-unique[-1]<.13:
            if y in (A,B,0.,L): unique[-1]=y
        else:
            unique.append(y)
    return unique

def columns(s,sign):
    x=[X,X+.67,X+1.38]
    x.extend(track(s,sign)+d for d in (-1.25,-1.02,-.81,-.6,0.,.6,.81,1.02,1.25))
    x.append(28.4)
    x.extend(cut(s,sign,0)+d for d in (-2.55,-1.18,-.1,.94,2.15))
    j=SWALES[sign][1]
    x.extend(np.arange(SWALES[sign][0]+5,j-6,5.2).tolist())
    if sign<0:
        x.extend([-PORT_SOCK[0]+u for u in (-1.5,0.,1.5)])
        x.sort()
    x.extend(cut(s,sign,1)+d for d in (-3.5,-1.77,0.,1.48,3.25))
    x.extend(np.arange(j+7,LIMITS[sign]-1.,4.8).tolist())
    if sign>0:
        x.extend(base.LITTORAL-d for d in (13.4,8.6,5.,3.8,2.6,1.12,.42))
        x.sort()
    x.append(LIMITS[sign])
    return x

class Grade:
    """Strip grid with exact barycentric support for even the smallest pebbles."""
    def __init__(self,c,sign,mat):
        self.sign=sign
        self.ys=rows(sign)
        self.xs=[columns(y,sign) for y in self.ys]
        self.zs=[]
        vs,fs,cs=[],[],[]
        n=len(self.xs[0])
        for i,(s,x) in enumerate(zip(self.ys,self.xs)):
            assert min(b-a for a,b in zip(x,x[1:]))>0., (s,sign,x)
            row=[]
            for j,k in enumerate(x):
                t=k*sign
                z,col=soil(t,s,sign)
                row.append(z)
                vs.append((t,s,z))
                cs.append(col)
                if i and j:
                    a=i*n+j
                    quad=(a-n-1,a-n,a,a-1)
                    # Retain quads on completely flat ground, mostly along
                    # the compacted strip edge and under the taxi links.
                    if z==vs[a-n-1][2]==vs[a-n][2]==vs[a-1][2]:
                        fs.append(quad)
                    else:
                        fs.extend([(a-n-1,a-n,a),(a-n-1,a,a-1)])
            self.zs.append(row)
        fs=rut_access(vs,fs,cs,sign)
        if sign>0:
            fs=rut_access(vs,fs,cs,sign,patrolling=True)
            # The track is cut into the surface, so plant roots and stones
            # need support from its new triangles, including the raised lip.
            from mathutils.bvhtree import BVHTree
            self.rut_map=BVHTree.FromPolygons(vs,[p for p in fs if
                    1730.<vs[p[0]][1]<1860. and vs[p[0]][0]>109.])
        main_faces=len(fs)
        # Tuck only the seam below the top grade, no co-planar overhang.
        def skirt(indices):
            start=len(vs)
            for i,h in enumerate(indices):
                x,y,z=vs[h]
                # Same chalk and dust through the first few cm at the
                # seaward join. Dark subsoil remains at the pavement cut.
                cs.append((*rgb('AE9C8A' if x==base.LITTORAL else '6A4E39'),1.))
                vs.append((x,y,z-.22))
                if i: fs.append((indices[i-1],start+i-1,start+i,h))
        skirt(list(range(n-1,len(self.ys)*n,n)))
        skirt(list(range((len(self.ys)-1)*n,-1,-n)))
        skirt(list(range(n)))
        skirt(list(range(len(self.ys)*n-1,(len(self.ys)-1)*n-1,-1)))
        if sign<0: fs=[f[::-1] for f in fs]
        self.obj=mesh(c,'West • civil shoulder' if sign<0 else 'East • salt shoulder',vs,fs,mat,True)
        self.obj.data.polygons.foreach_set('use_smooth',np.arange(len(fs))<main_faces)
        attrib(self.obj,SOIL,'FLOAT_COLOR',cs)

    def height(self,t,s):
        if t>119. and 1745.<s<1846. and abs(tread(t,s))<2.:
            hit=self.rut_map.ray_cast((t,s,2.),(0.,0.,-1.))[0]
            if hit: return hit.z
        i=max(0,min(len(self.ys)-2,bisect_right(self.ys,s)-1))
        u=(s-self.ys[i])/(self.ys[i+1]-self.ys[i])
        x=abs(t)
        a,b=self.xs[i],self.xs[i+1]
        za,zb=self.zs[i],self.zs[i+1]
        j=max(0,min(len(a)-2,bisect_right(a,x)-1))
        def edge(k): return (1-u)*a[k]+u*b[k]
        while j>0 and x<edge(j): j-=1
        while j<len(a)-2 and x>edge(j+1): j+=1
        dx=x-((1-u)*a[j]+u*b[j+1])
        mid=za[j]*(1-u)+zb[j+1]*u
        if dx>0: return mid+dx*(za[j+1]-za[j])/(a[j+1]-a[j])
        return mid+dx*(zb[j+1]-zb[j])/(b[j+1]-b[j])

def clearings(c,mat,grades):
    r=Random(GROUND_SEED)
    for name,lo,hi in [('03 • overshoot',A,0.),('21 • overshoot',L,B)]:
        vs,fs,colors=[],[],[]
        for i,s in enumerate(v for v in grades[1].ys if lo<=v<=hi):
            for j in range(16):
                t=-X+j*X/7.5
                z=Z+.018*sin(s*.1+t*.45)*clamp(min(s-lo,hi-s,X-abs(t))/6)
                if j in (0,15): z=grades[1 if t>0 else -1].height(t,s)
                vs.append((t,s,z))
                c0=blend(rgb('AD906A'),rgb('756758'),.44+.18*cos(t*.96+.031*s))
                colors.append((*tint(c0,r.uniform(.89,1.14)),1))
                if i and j:
                    a=i*16+j
                    fs.append((a-17,a-16,a,a-1))
        obj=mesh(c,name,vs,fs,mat,True)
        attrib(obj,SOIL,'FLOAT_COLOR',colors)

def dry_straw(bush=False):
    name='Saltbush • dusty leaves' if bush else 'Salt grass • backlit tips'
    m,tree,p,col=material(name,LEAF,'A6A178' if bush else 'C7A677',.11,.76)
    n=tree.nodes.new
    link=tree.links.new
    info=n('ShaderNodeObjectInfo')
    info.location=(-960,-100)
    v=n('ShaderNodeMapRange')
    v.location=(-700,-80)
    v.inputs[3].default_value=.83 if bush else .69
    v.inputs[4].default_value=1.31 if bush else 1.32
    link(info.outputs['Random'],v.inputs[0])
    q=n('ShaderNodeVectorMath')
    q.location=(-460,250)
    q.operation='SCALE'
    link(col,q.inputs[0])
    link(v.outputs[0],q.inputs['Scale'])
    link(q.outputs[0],p.inputs['Base Color'])
    trans=n('ShaderNodeBsdfTranslucent')
    trans.location=(-130,-510)
    link(q.outputs[0],trans.inputs[0])
    mix=n('ShaderNodeMixShader')
    mix.location=(270,290)
    link(p.outputs[0],mix.inputs[1])
    link(trans.outputs[0],mix.inputs[2])
    mix.inputs[0].default_value=.34 if bush else .19
    out=tree.nodes['Material Output']
    out.location=(500,290)
    link(mix.outputs[0],out.inputs['Surface'])
    return m

class Blades:
    def __init__(self):
        self.v=[]
        self.col=[]
        self.f=[]
    def strip(self,points,angle):
        """A short recurved ribbon, with twist and a tip narrowing to a hair."""
        for i,(x,y,z,w,c) in enumerate(points):
            k=len(self.v)
            a=angle+i*.29
            dx,dy=.5*w*cos(a),.5*w*sin(a)
            self.v.extend(((x-dx,y-dy,z),(x+dx,y+dy,z)))
            self.col.extend([(*c,1)]*2)
            if i: self.f.append((k-2,k-1,k+1,k))
    def publish(self,c,k,label,mat):
        ob=mesh(c,'%02d • %s'%(k,label),self.v,self.f,mat,True)
        attrib(ob,LEAF,'FLOAT_COLOR',self.col)
        # Geometry Nodes pick in name order. Children are reset to local roots.
        ob.location=(40.,500.,Z)
        tip_curl(ob,k)
        return ob

def basal_leaves(g,i,height,width,c0,c1):
    """Old leaves have folded past the newer culms. Some are caught up in
    neighbouring stems, most lie on the ground with a bend at a broken node."""
    r=Random(STRAW_SEED+7937*i)
    for j in range(8+(i*7)%19):
        a=r.uniform(0.,2*pi)
        d=width*r.uniform(.76,1.63)
        dx,dy=d*cos(a),d*sin(a)-height*r.uniform(.11,.65)
        top=r.uniform(.11,.57)*height
        droop=r.random()**2
        w=r.uniform(.008,.024)
        colour=tint(rgb(c1),r.uniform(.36,1.06))
        g.strip([(dx*.086,dy*.096,-.014,w*.34,rgb(c0)),
                 (dx*.19,dy*.17,.78*top,w*.88,tint(rgb(c0),.84)),
                 (dx*.55,dy*.53,top,w,colour),
                 (dx*.82,dy*.81,top*(.41+.4*droop),w*.4,colour),
                 (dx,dy,.007+top*droop*.59,w*.045,tint(colour,1.09))],a+1.48)
    if i in (1,2,3,6,7):
        for j in range(r.choice((2,4,7))):
            dx,dy=width*r.uniform(-.67,.67),height*r.uniform(-1.03,-.5)
            dz=height*r.uniform(.89,1.13)
            c=tint(rgb(c1),r.uniform(.83,1.11))
            g.strip([(0.,0.,-.012,.005,rgb(c0)),
                     (dx*.34,dy*.31,dz*.61,.0048,c),
                     (dx*.76,dy*.70,dz*.93,.0042,c),
                     (dx,dy,dz,.002,c)],r.uniform(0,pi))
            for awn in range(4):
                t=.72+awn*.085
                tip=tint(c,.79+r.random()*.25)
                g.strip([(dx*t,dy*t,dz*(.76+.24*t),.006,tip),
                         (dx*t+.007*sin(awn),dy*t-.034,dz*(.76+.24*t)+.024,.002,tip)],
                         r.uniform(0,pi))

def tip_curl(ob,i):
    """Elastic flex has its own phase for each form. The Geometry Nodes field
    sets the larger, position-dependent gust and the timed pressure pulse."""
    bush=len(TUFTS)<=i<PLUME or i in (THISTLE,SILVER)
    height=max(v.co.z for v in ob.data.vertices)
    ob.shape_key_add(name=P+'Set',from_mix=False)
    key=ob.shape_key_add(name=P+'Tip drag',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=P+'Flex %02d'%i
    # The pinned first third is sheltered by the bunch itself.
    for v,pt in zip(ob.data.vertices,key.data):
        x,y,z=v.co
        if z<=.06*height: continue
        f=clamp((z/height-.06)/.94)
        if i==REED:
            # Jointed stalks yield at the sheath, leaving the toe of the
            # clump in place. The free heads arc down before springing back.
            hinge=.13*height
            angle=(.36+.046*cos(13*x+5*y))*base.smooth(.11,.94,f)
            pt.co=(x+.026*sin(17*x)*f*f,
                   y*cos(angle)-(z-hinge)*sin(angle),
                   hinge+(z-hinge)*cos(angle)+y*sin(angle))
            continue
        if i==LEADER:
            # Increasing curvature along a springy green shoot. Turn the
            # upper forks around the woody base without stretching them.
            angle=(.708+.085*sin(8*x+.71))*base.smooth(.18,.98,f)
            pt.co=(x-.029*f*f, y*cos(angle)-(z-.18)*sin(angle),
                   .18+(z-.18)*cos(angle)+y*sin(angle))
            continue
        a=-.035+sin(14*x-6*y+i*.94)*.13
        swing=(.105 if bush else .206)*height*f*f
        pt.co=(x+a*swing,y-swing*(1.+.29*cos(x*21.+i)),z-swing*(.88-.29*sin(x*7-y*4)))
    for f in range(-5,290,2):
        phase=.214*f+2.43*i+.6*sin(.067*f+i)
        key.value=.45+.27*sin(phase)+.142*cos(phase*2.26-i)+.089*sin(.89*f+2.13*i)
        if i==LEADER:
            # The longer branches spring back more slowly than the short
            # leaf sprays. The individual root still follows its local gust.
            # Long branches are down on the fourth beat of S4, after
            # the grass nearest the strip. Lead the pressure crest slightly.
            swing=.174*(f-252.)+.108*sin(.148*f)
            key.value=.057+.89*(.5+.5*cos(swing))**2+.052*sin(2.41*swing+.82)
        if i==REED:
            # The pan reaches successive exposed crests several frames apart.
            wave=.224*(f-272.)+.23*sin(.068*f+2.6)
            key.value=.102+.77*(.5+.5*cos(wave))**1.8+.087*sin(2.66*wave+.21)
        key.keyframe_insert('value',frame=f)
    base.master(keys)
    keys.animation_data.action.name=P+'Bent stems %02d'%i

def fan(i):
    g=Blades()
    r=Random(STRAW_SEED+i*613)
    height,width,count,thick,curl,base_tone,tip_tone=TUFTS[i]
    for k in range(count):
        a=r.uniform(-pi,pi)
        w=thick*r.uniform(.46,1.28)
        f=r.random()**.63
        # A few spreading rootstocks among the upright bunches. The seed
        # heads of old plants point downwind beyond the bent leaf sheaths.
        root=(.27,.58,.42,.32,.31,.67,.24,.51,.49,.77,.43)[i]
        x0=cos(a)*f*root*width
        y0=sin(a)*f*root*width
        h=height*r.uniform(.55,1.04)*(1-f*.23)
        x,y=cos(a)*f*width,sin(a)*f*width
        lean=h*r.uniform(.38,1.08)*(1.38 if i in (0,2,5,7,10) else .92)
        lit=r.uniform(.68,1.17)
        c0=tint(rgb(base_tone),lit*.68)
        c1=tint(rgb(tip_tone),lit)
        color=blend(c0,c1,r.uniform(.28,.68))
        points=[(x0,y0,-.022,w,c0),
                (x0+x*.32,y0+y*.32-lean*.34,h*.65,w*.77,color),
                (x0+x*.68,y0+y*.68-lean*.68,h*.93,w*.48,blend(color,c1,.64)),
                (x0+x,y0+y-lean,h*(1.-curl*f),w*(.55 if i in (8,9) else .021),c1)]
        g.strip(points,r.random()*pi)
        if i in (0,3,4,6) and k%7==2:
            # Fine sparse awns, intermittently catching the key.
            x,y,z=points[2][:3]
            g.strip([(x,y,z,.005,color),(x+.01,y-.061,z+.073,.014,c1),
                     (x+.014,y-.102,z+.083,.001,c1)],a)
    basal_leaves(g,i,height,width,base_tone,tip_tone)
    return g

def seed_heads():
    """A tussock gone to seed. The stalks stand clear of the leaf fan
    in the lull. Bracts and dry awns glint as they fold over it."""
    g=fan(4)
    r=Random(STRAW_SEED+932)
    for _ in range(31):
        a=r.uniform(-pi,pi)
        x=r.uniform(.04,.21)*cos(a)
        y=r.uniform(.03,.18)*sin(a)-.23
        z=r.uniform(.31,.46)
        foot=(x*.39,.05*sin(a),-.024)
        head=(x*.78,y*.70,z*.86)
        top=(x,y,z)
        dry=tint(rgb('E2C792'),r.uniform(.64,1.16))
        g.strip([(*foot,.012,rgb('655238')),
                 (x*.55,y*.19,z*.54,.008,rgb('A68054')),
                 (*head,.006,dry),(*top,.004,dry)],a)
        for i in range(5):
            bx,by,bz=blend(head,top,.204*i)
            q=a+i*2.4
            g.strip([(bx,by,bz,.011,dry),
                     (bx+.014*cos(q),by-.023,bz+.012,.016,tint(dry,.92)),
                     (bx+.02*cos(q),by-.059,bz+.022,.001,tint(dry,1.18))],q)
    return g

def scrub(i):
    g=Blades()
    r=Random(SCRUB_SEED+i*311)
    h,w,n,c0,c1=BUSHES[i]
    width,young=BRUSH_FORM[i]
    spray=Random(SCRUB_SEED+i*2077)
    bark=tint(rgb(c0),.57)
    for j in range(n):
        a=j*2.4+r.uniform(-.35,.35)
        f=r.uniform(.16,1.)
        x,y=w*f*cos(a),w*f*sin(a)
        # A low side stripped by the salt wind and two surviving high arms.
        lobe=.5+.5*sin(2*a+i*2.7+.54*cos(3*a))
        z=h*r.uniform(.55,.91)*(1-.56*f*f)*(.74+.38*lobe)
        bend=(.28+.31*(1.-lobe))*z
        middle=(x*.41,y*.48-bend*.36,z*.65)
        tip=(x,y-bend,z)
        c=blend(rgb(c0),rgb(c1),r.uniform(.16,.82))
        for d in (0.,pi*.51):
            g.strip([(r.uniform(-.043,.043),0.,-.04,.024,bark),
                     (*middle,.015,bark),(*tip,.0035,c)],a+d)
        # Lopsided lobes, twig bristles and whorls of salt-paled leaves.
        for q in range(4 if i!=0 else 5):
            u=r.random()
            xx=x+r.uniform(-.15,.15)
            yy=y-bend-r.uniform(-.16,.24)
            zz=z+r.uniform(-.076,.127)
            twig=(xx,yy,zz)
            fork=blend(middle,tip,u)
            g.strip([(*fork,.014,bark),(*twig,.005,c)],a+q)
            if i==0 and r.random()<.60: continue
            for k in range(r.randint(5,10)):
                theta=r.uniform(-pi,pi)
                dx=r.uniform(.02,.156)*cos(theta)
                dy=r.uniform(.02,.156)*sin(theta)-.048
                dz=r.uniform(.018,.097)
                v=width*(r.uniform(.035,.091) if i else r.uniform(.012,.035))
                leaf=tint(rgb(c1),r.uniform(.66,1.37))
                leaf=blend(leaf,rgb('D9CFAB'),.38*clamp(zz/h-.37))
                g.strip([(*twig,v*.38,tint(c,.64)),
                         (xx+.59*dx,yy+.56*dy,zz+.75*dz,.89*v,blend(c,leaf,.69)),
                         (xx+dx,yy+dy,zz+dz,.17*v,leaf)],theta+1.39)
            if q>1 or spray.random()>.36+.46*lobe: continue
            # Broken flower spikes stand clear of the clotted leaves. Lit
            # from behind, they describe the outline of the separate lobes.
            colour=blend(rgb('C5AB7C'),rgb('D2CDA3'),young)
            long=spray.uniform(.10,.23)
            head=(xx+long*cos(a)*.51, yy-long, min(h+.23,zz+.82*long))
            g.strip([(*twig,.012,c),(*head,.004,colour)],a+.8)
            for k in range(5):
                b=k*2.39+a
                p=blend(twig,head,.43+.119*k)
                v=spray.uniform(.011,.031)
                g.strip([(*p,v,colour),
                         (p[0]+.052*cos(b),p[1]-.043+.057*sin(b),p[2]+.048,
                          v*.12,tint(colour,1.08))],b+1.6)
    return g

def leaders():
    """One side of a broken saltbush. Fine branches carry most of the
    leaves out on the last few centimetres of the wind-scoured crown."""
    g=Blades()
    r=Random(SHOOT_SEED)
    bark=rgb('514539')
    for j in range(SHOOT_COUNT):
        a=2.4*j+r.uniform(-.36,.36)
        x=.34*cos(a)
        y=-.42+.31*sin(a)
        z=1.04+.073*sin(a)-r.uniform(0.,.16)
        foot=(x*.23,.053*sin(a),-.04)
        knee=(x*.48,y*.12,.42*z)
        elbow=(x*.7,y*.47,.77*z)
        tip=(x,y,z)
        colour=blend(rgb('737052'),rgb('938873'),r.random())
        for b in (a,a+1.57):
            g.strip([(*foot,.034,bark),(*knee,.023,bark),(*elbow,.016,colour),
                     (*tip,.007,colour)],b)
        for k in range(5):
            fork=blend(elbow,tip,.18*k)
            q=k*2.4+a
            xx=fork[0]+.15*cos(q)
            yy=fork[1]+.16*sin(q)-.089
            zz=fork[2]+r.uniform(.04,.09)
            g.strip([(*fork,.012,colour),(xx,yy,zz,.004,colour)],q)
            for u in range(10):
                theta=2.4*u-q+r.uniform(-.26,.26)
                dx=r.uniform(.028,.133)*cos(theta)
                dy=r.uniform(.045,.132)*sin(theta)-.06
                dz=r.uniform(.012,.097)
                top=blend(rgb('8F9669'),rgb('C9C8A1'),r.random())
                w=r.uniform(.028,.067)
                g.strip([(xx,yy,zz,.19*w,tint(colour,.68)),
                         (xx+dx*.63,yy+dy*.60,zz+.84*dz,w,blend(colour,top,.61)),
                         (xx+dx,yy+dy,zz+dz,.14*w,top)],theta+1.57)
    return g

def reeds():
    """Clumps of fine, pale panicles, emerging above a shorter layer of
    withered sheaths. The longest stalks have pitched over together."""
    g=Blades()
    r=Random(WASH_SEED)
    for i in range(38):
        a=r.uniform(-pi,pi)
        spread=r.uniform(.057,.26)
        x=spread*cos(a)
        y=spread*sin(a)
        dz=.51*r.uniform(.63,1.06)
        dy=dz*r.uniform(.47,1.13)
        basec=tint(rgb('957257'),r.uniform(.72,1.26))
        straw=tint(rgb('D7C198'),r.uniform(.64,1.04))
        foot=(x*.33,y*.38,-.026)
        node=(x*.67,y*.64-dy*.21,dz*.53)
        head=(x,y-dy*.79,dz*.89)
        tip=(x*1.11,y-dy,dz)
        width=r.uniform(.006,.013)
        g.strip([(*foot,width,basec),(*node,width*.71,straw),
                 (*head,.005,straw),(*tip,.003,straw)],a)
        g.strip([(*foot,.014,basec),(x*.62,y*.38-.08,dz*.34,.021,straw),
                 (1.36*x,y-.23,dz*.49,.011,straw),
                 (x*1.47,y-.34,dz*.36,.001,straw)],a+.72)
        if i%7==1: continue
        for j in range(6):
            # The last seeds hang from alternating sides of the folded plume.
            p=blend(head,tip,j*.185)
            side=.016*(-1)**j
            run=r.uniform(.042,.086)
            c=blend(straw,rgb('E0CFAE'),r.uniform(.27,.76))
            g.strip([(*p,.006,straw),(p[0]+side,p[1]-.53*run,p[2]+.03,.023,c),
                     (p[0]+side*1.37,p[1]-run,p[2]+.045,.001,c)],a+j*.91)
    return g

def husks():
    """A dry, open frame of branches, peppered with empty seed cups."""
    g=Blades()
    r=Random(WASH_SEED+91)
    for i in range(21):
        theta=i*2.398+r.uniform(-.41,.41)
        reach=r.uniform(.13,.31)
        h=.41*r.uniform(.24,1.03)
        dx,dy=reach*cos(theta),reach*sin(theta)-.8*h
        bark=tint(rgb('684436'),r.uniform(.72,1.32))
        wood=blend(bark,rgb('BC9F80'),r.uniform(.11,.58))
        foot=(dx*.23,dy*.12,-.024)
        elbow=(.53*dx,.36*dy,.69*h)
        tip=(dx,dy,h)
        for a in (theta,theta+1.57):
            g.strip([(*foot,.021,bark),(*elbow,.012,bark),(*tip,.006,wood)],a)
        for u in range(5):
            q=theta+u*2.4
            fork=blend(elbow,tip,u*.25)
            x,y,z=fork[0]+.089*cos(q),fork[1]+.061*sin(q)-.066,fork[2]+r.uniform(.03,.089)
            c=blend(wood,rgb('4E3629'),r.random())
            g.strip([(*fork,.01,wood),(x,y,z,.0038,wood)],q)
            if r.random()<.28: continue
            for b in (q,q+1.57):
                g.strip([(x,y,z,.012,c),(x,y-.011,z+.014,.036,c),
                         (x+.009*cos(b),y-.022,z+.027,.008,wood)],b)
    return g

def runners():
    """Short salt-grey leaves at the ends of low tangled runners.
    A narrow upright side and a long bare stem in the lee."""
    g=Blades()
    r=Random(WASH_SEED+3)
    for i in range(16):
        theta=2.4*i+r.uniform(-.29,.29)
        radius=r.uniform(.1,.32)
        dx,dy=radius*cos(theta),1.32*radius*sin(theta)-.145
        h=.28*r.uniform(.32,1.)*(1.-radius*1.13)
        bark=rgb('69574A')
        knee=(dx*.54,dy*.53,.031)
        tip=(dx,dy,h)
        g.strip([(dx*.12,dy*.14,-.014,.022,bark),(*knee,.014,bark),
                 (*tip,.009,rgb('706B54'))],theta)
        for j in range(4):
            a=theta+j*2.4
            bud=blend(knee,tip,.25+j*.24)
            x,y,z=bud[0]+.079*cos(a),bud[1]+.091*sin(a)-.045,bud[2]+r.uniform(.026,.072)
            stem=blend(rgb('625141'),rgb('75765A'),r.random())
            g.strip([(*bud,.015,bark),(x,y,z,.007,stem)],a)
            for k in range(7):
                b=a+k*2.4
                xx,yy,zz=.084*cos(b),.09*sin(b)-.026,r.uniform(.017,.079)
                leaf=blend(rgb('837855'),rgb('C8C9AB'),r.random()**.91)
                w=r.uniform(.025,.046)
                g.strip([(x,y,z,.26*w,stem),
                         (x+.63*xx,y+.59*yy,z+zz*.76,w,leaf),
                         (x+xx,y+yy,z+zz,.15*w,tint(leaf,1.06))],b+1.42)
    return g

def prostrate():
    """Flattened fans interspersed with snapped stems at the grazed margin."""
    g=Blades()
    r=Random(WASH_SEED+4)
    for i in range(47):
        theta=r.uniform(-pi,pi)
        x=r.uniform(.04,.28)*cos(theta)
        y=r.uniform(-.64,-.16)+.12*sin(theta)
        z=r.uniform(.054,.143)
        w=r.uniform(.009,.024)
        straw=blend(rgb('8E725A'),rgb('DAC497'),r.uniform(.2,1.))
        g.strip([(x*.54,y*.11,-.025,w,rgb('806249')),
                 (x*.61,y*.29,z*.89,w,straw),
                 (x*.85,y*.65,z,w*.82,tint(straw,1.13)),
                 (x,y,r.uniform(.009,.88*z),w*.16,straw)],theta)
    return g

def nursery(c):
    v=bpy.data.collections.new(P+'Windbreak • local forms')
    c.children.link(v)
    v.hide_render=True
    v.hide_viewport=True
    m=dry_straw()
    for i in range(len(TUFTS)):
        label='Straw' if i<8 else ('Stubble' if i<10 else 'Scorched')
        fan(i).publish(v,i,label,m)
    seed_heads().publish(v,PLUME,'Oat grass',m)
    reeds().publish(v,REED,'Bleached panicles',m)
    husks().publish(v,THISTLE,'Dry seed cups',m)
    prostrate().publish(v,LAID,'Flattened straw',m)
    m=dry_straw(True)
    for i in range(len(BUSHES)):
        scrub(i).publish(v,i+len(TUFTS),'Thorn' if i==0 else 'Saltbush',m)
    leaders().publish(v,LEADER,'New shoots',m)
    runners().publish(v,SILVER,'Salt grey runners',m)
    return v

class Scatter:
    """Points only. Store scale, lean direction, flex and gust arrival on roots."""
    def __init__(self,grades):
        self.surface=grades
        self.points=[]
        self.kinds=[]
        self.size=[]
        self.rotation=[]
        self.gust=[]
        self.wake=[]
        self.r=Random(WIND_SEED)
    def plant(self,t,s,k,m,shortening=1.,drain=False):
        bush=len(TUFTS)<=k<PLUME or k in (LEADER,SILVER)
        r=self.r
        sign=1 if t>0 else -1
        if not clear(t,s,(1.8 if bush else .95)*m,drain):
            return False
        short=clipped(t,s,4.)
        if short:
            if bush: return False
            k=8+(k&1)
            m=min(m,.48)
        z=self.surface[sign].height(t,s)
        # Include the overhang of a bent crown in the cut-back area.
        near=abs(t)<=56.+(1.8 if bush else .95)*m
        bound=(.070 if short else (.510 if near else 1.26))-max(z,0)
        if k==LEADER: raw=1.17
        elif k==PLUME: raw=.495
        elif k in HEIGHTS: raw=HEIGHTS[k]
        else: raw=(BUSHES[k-len(TUFTS)][0]+.33) if bush else TUFTS[k][0]+.125
        m=min(m,bound/raw)
        if m<.12: return False
        if t<-43. and 1260.<s<1450. and k<8:
            # Patches of short, sparse straw on the scoured incline. Keep
            # older upright fans at the crests between beds of flat thatch.
            lean=clamp(.54+.35*sin(t*.76-s*.32)+.24*cos(s*.87+.51*t))
            wear=base.smooth(-43.,-65.,t)*base.smooth(1260.,1325.,s)*base.smooth(1450.,1407.,s)
            shortening*=1.-.76*wear*lean
            m*=1.-.81*runout(t,s)
        if 28.<t<38. and k<8:
            # Broad, irregular nicks in the mown edge above the rut.
            # The several metres of stagger remain legible through a pan.
            cutback=clamp(.69*sin(.12*s+.41*t)+.38*cos(.29*s-.72*t))
            shortening*=1.-.68*cutback
        if 92.<t<153. and 1734.<s<1860. and k<8:
            # Across the stony bank: worn, flattened grass alternating with
            # high stands that sheltered one another from the salt wind.
            pressed=clamp(.28+.34*cos(.854*t-.38*s)+.22*sin(t*.97+.82*s)+.24*cos(s*2.21))
            shortening*=1.-.61*pressed
        if t>119. and 1745.<s<1846. and not bush:
            u=abs(tread(t,s))
            shortening*=1.-trail_weight(s)*(.28*bell(u/1.32)+.70*bell((u-.81)/.31))
        self.points.append((t,s,z-.005))
        self.kinds.append(k)
        self.size.append((m*r.uniform(.82,1.25),m*r.uniform(.89,1.2)*(1.25-.25*shortening),
                          m*shortening))
        self.rotation.append(-WIND+r.uniform(-.48,.48))
        flex=(.57 if bush else .99)*r.uniform(.79,1.1)*shortening
        if k==LEADER: flex*=1.82
        if k==REED: flex*=.71+.41*base.smooth(44.,90.,abs(t))
        if k==THISTLE: flex*=.38
        # Phase moves downwind. A long rolling gust carries irregular catspaws.
        wind_coord=-(t*WX+s*WY)
        self.gust.append((wind_coord*.37+.33*sin(.6*t)+r.random()*.31,
                          wind_coord*.86+.6*cos(.95*t)+r.random()*.82,flex))
        # Propagation to the shoulders is delayed and rapidly attenuated.
        arrive=s+15.+1.02*(abs(t)-X)+5.*sin(t*.4+s*.19)
        weight=exp(-max(0.,abs(t)-32.)*.033)
        self.wake.append((arrive,weight,sign))
        return True
    def publish(self,c,title,ng):
        ob=mesh(c,title,self.points,[])
        attrib(ob,P+'type','INT',self.kinds)
        attrib(ob,P+'scale','FLOAT_VECTOR',self.size)
        attrib(ob,P+'yaw','FLOAT',self.rotation)
        attrib(ob,P+'gust','FLOAT_VECTOR',self.gust)
        attrib(ob,P+'wake','FLOAT_VECTOR',self.wake)
        ob.modifiers.new(P+'plants','NODES').node_group=ng
        return ob

def wind_nodes(variants):
    g=bpy.data.node_groups.new(P+'Trade wind and reflected wake','GeometryNodeTree')
    g.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    g.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    link=g.links.new
    def node(type,x,y):
        q=g.nodes.new(type)
        q.location=(x*186,y*190)
        return q
    def plug(v,sock):
        if isinstance(v,(int,float)): sock.default_value=v
        else: link(v,sock)
    def field(name,kind,x,y):
        q=node('GeometryNodeInputNamedAttribute',x,y)
        q.data_type=kind
        q.inputs['Name'].default_value=P+name
        return q.outputs[0]
    def xyz(x,y,z,a,b):
        q=node('ShaderNodeCombineXYZ',a,b)
        for i,v in enumerate((x,y,z)): plug(v,q.inputs[i])
        return q.outputs[0]
    def read(name,x,y):
        q=node('ShaderNodeSeparateXYZ',x,y)
        link(field(name,'FLOAT_VECTOR',x-1,y),q.inputs[0])
        return q.outputs
    def op(fn,a,b,x,y):
        q=node('ShaderNodeMath',x,y)
        q.operation=fn
        plug(a,q.inputs[0])
        if b is not None: plug(b,q.inputs[1])
        return q.outputs[0]
    def curve(label,points,x,y):
        q=node('ShaderNodeValue',x,y)
        q.label=label
        for f,v in points:
            q.outputs[0].default_value=v
            q.outputs[0].keyframe_insert('default_value',frame=f)
        return q.outputs[0]
    def mul(a,b,x,y): return op('MULTIPLY',a,b,x,y)
    def add(a,b,x,y): return op('ADD',a,b,x,y)
    gi=node('NodeGroupInput',5,4)
    go=node('NodeGroupOutput',9,4)
    scatter=node('GeometryNodeInstanceOnPoints',7,4)
    kit=node('GeometryNodeCollectionInfo',5,3)
    kit.inputs['Collection'].default_value=variants
    kit.inputs['Separate Children'].default_value=True
    kit.inputs['Reset Children'].default_value=True
    scatter.inputs['Pick Instance'].default_value=True
    link(gi.outputs[0],scatter.inputs['Points'])
    link(kit.outputs[0],scatter.inputs['Instance'])
    link(field('type','INT',5,1.7),scatter.inputs['Instance Index'])
    link(scatter.outputs['Instances'],go.inputs[0])
    # B-time survives the cut to any of the four local timelines.
    sec=curve('Seconds on field',[(f,f/base.FPS) for f in (-5,286)],-12,4)
    st=curve('Aircraft station',[(f,base.station(f)) for f in range(-5,290,3)],-12,-1)
    p,q,flex=read('gust',-10,2)
    large=op('SINE',add(mul(sec,.37*base.WIND_SPEED,-10,4),p,-9,4),None,-8,4)
    ripple=op('SINE',add(mul(sec,.86*base.GUST,-9,3),q,-8,3),None,-7,3)
    winds=add(mul(large,.315,-7,4),mul(ripple,.125,-6,3),-5,4)
    arrival,shelter,sign=read('wake',-10,-2)
    d=op('SUBTRACT',st,arrival,-9,-1)
    # A steep front, then a longer relaxation as the slipstream disperses.
    # Signed distance makes the two halves meet with zero slope at the crest.
    front=op('ABSOLUTE',d,None,-8,-2)
    core=add(mul(d,.094,-8,-1),mul(front,-.022,-7,-2),-7,-1)
    v=op('DIVIDE',1.,add(1.,mul(core,core,-6,-1),-5,-1),-5,0)
    pulse=mul(v,shelter,-4,-1)
    # The second, weak eddy follows the strong blow by about six frames.
    # A shallow lull between them lets the pale tops flash briefly in the sun.
    flutter=op('SINE',mul(d,.271,-6,-3),None,-5,-3)
    release=add(1.27,mul(flutter,-.32,-4,-3),-3,-2)
    strength=add(add(winds,.44,-4,4),mul(pulse,release,-3,1),-2,3)
    f=mul(strength,flex,-1,3)
    yaw=add(field('yaw','FLOAT',1,1),mul(winds,.27,1,2),2,1)
    rx=add(mul(f,.226,0,4),mul(pulse,.028,0,3),1,4)
    ry=mul(mul(pulse,-.19,-2,0),sign,1,3)
    rotation=xyz(rx,ry,yaw,3,2)
    link(rotation,scatter.inputs['Rotation'])
    m=node('ShaderNodeVectorMath',4,-1)
    m.operation='MULTIPLY'
    link(field('scale','FLOAT_VECTOR',3,-1),m.inputs[0])
    link(xyz(1.,add(1.,mul(f,.088,0,-2),1,-2),add(1.,mul(f,-.18,0,-3),1,-3),2,-2),m.inputs[1])
    link(m.outputs[0],scatter.inputs['Scale'])
    base.master(g,linear=True)
    g.animation_data.action.name=P+'Wind passage in B'
    return g

def straw_colonies(field):
    r=Random(STRAW_SEED+1)
    for a,b,w,l,n in COLONIES:
        primary=r.randrange(8)
        for _ in range(n):
            t=a+r.gauss(0,w*.58)
            s=b+r.gauss(0,l*.6)+(t-a)*.48
            tone=primary if r.random()<.5 else r.randrange(8)
            size=r.uniform(.52,1.39)
            if bare(t,s)+sand(t,s)>.39: continue
            for j in range(r.randint(8,28)):
                x=t+r.gauss(0,1.14)
                y=s+r.gauss(0,1.9)+(x-t)*.25
                field.plant(x,y,tone if j%3 else r.randrange(8),size*r.uniform(.47,1.12))

def cut_stems(field):
    r=Random(STRAW_SEED+29)
    for i,(t,s) in enumerate(CROPPED):
        for j in range(168):
            field.plant(t+r.gauss(0,1.57),s+r.gauss(0,4.1),8+(j%2),r.uniform(.48,1.23))
    for a,b in PRESS:
        for j in range(155):
            t=a+r.gauss(0,1.6)
            s=b+r.gauss(0,3.5)+(t-a)*.4
            field.plant(t,s,r.randrange(8),r.uniform(.7,1.5),r.uniform(.19,.42))
    i=0
    while i<SCORCHED:
        a,b=PRESS[i%len(PRESS)]
        if field.plant(a+r.gauss(0,1.6),b+r.gauss(0,2.8),10,r.uniform(.75,1.15)): i+=1

def saltbush(field):
    r=Random(SCRUB_SEED)
    for i,(t,s,size) in enumerate(SCRUB):
        kind=r.randint(12,14)
        field.plant(t,s,kind,size)
        if i in TANGLES: field.plant(t+.19,s-.14,11,size*1.07)
        for j in range(r.randint(6,17)):
            x=t+r.gauss(0,1.04*size)
            y=s+r.gauss(0,1.41*size)
            # A few stems survive further from the shaded core, with air
            # around them. Keep the centre darker than these outer shoots.
            outlier=(j+i)%4==0
            y+=(1 if y>s else -1)*size*(1.58 if outlier else .42)
            field.plant(x,y,kind if j%2 else r.randint(12,14),size*r.uniform(.19,.70))
        for j in range(r.randint(21,63)):
            field.plant(t+r.gauss(0,1.2),s+r.gauss(-.6,1.61),r.randrange(8),r.uniform(.39,1.12))
    # Broken crescents of young growth on the lee of selected saltbushes.
    # Gaps prevent the smaller clumps from merging into a solid hedge on the pan.
    for i in (1,4,5,8,11,12,16,18,19):
        t,s,size=SCRUB[i]
        for k in range(3+(i%4)):
            x=t+r.uniform(-.68,.76)*size
            y=s-r.uniform(1.97,5.46)*size
            w=size*r.uniform(.28,.68)
            field.plant(x,y,r.choice((11,12,14)),w)
            for q in range(12):
                field.plant(x+r.gauss(0,.7),y+r.gauss(-.5,.73),r.choice((0,1,3,6)),r.uniform(.32,1.03))
    for sign,k,y in CULVERTS:
        x=sign*cut(y,sign,k)
        for j in range(21):
            field.plant(x+r.gauss(0,.69),y+r.gauss(-5.,.88),15,r.uniform(.25,.54))
    for index,dx,dy,k,size in OLD_STEMS:
        x,y,_=SCRUB[index]
        field.plant(x+dx,y+dy,k,size)
    for index,dx,dy,size in LEADERS:
        x,y,_=SCRUB[index]
        field.plant(x+dx,y+dy,LEADER,size)

def stubble(field):
    r=Random(STRAW_SEED+5)
    for sign,start,end,n in INFILL:
        for j in range(n):
            x=r.uniform(28.45,LIMITS[sign]-.3)
            t=x*sign
            s=r.uniform(start,end)
            chance=.27+.18*sin(t*.31+s*.044)+.14*cos(.55*t-s*.28)+.11*cos(.115*t+.16*s)
            if min(abs(x-cut(s,sign,i)) for i in range(2))<2.7: chance+=.24
            if r.random() > (chance-.72*bare(t,s)-.64*sand(t,s)): continue
            k=r.randrange(10)
            height=r.uniform(.27,.92)
            for _ in range(r.choice((1,1,1,2,3,4))):
                field.plant(t+r.gauss(0,.33),s+r.gauss(0,.57),k,height*r.uniform(.53,1.24))

def seed_edges(field):
    r=Random(STRAW_SEED+612)
    # The wheel tracks have clipped one side of the annual grass. The taller
    # straws beyond are free to fold as the pressure sweeps along the shoulder.
    for sign,lo,hi,n in HEEL:
        for i in range(n):
            s=r.uniform(lo,hi)
            t=sign*(31.4+1.5*sin(.16*s)+r.uniform(-1.7,2.4))
            if bare(t,s)>.35: continue
            primary=r.choice((0,3,4,5,6))
            size=r.uniform(.69,1.24)
            for _ in range(r.randint(32,104)):
                x=t+r.gauss(0.,.69)
                y=s+r.gauss(0.,3.1)
                if abs(x)<32 and min(abs(y-k) for k in base.LAMP_S)<1.93: continue
                field.plant(x,y,primary if r.random()<.6 else r.randrange(10),
                            size*r.uniform(.56,1.15))
    # Sea side. A ragged wash of stunted stems on the windward shelf, tapering
    # to isolated pieces at the grading limit.
    for lo,hi,n in LIP:
        for _ in range(n):
            s=r.uniform(lo,hi)
            t=base.LITTORAL-r.uniform(.92,6.5)
            species=r.choice((1,2,5,7,8))
            for j in range(r.randint(12,65)):
                x=t+r.gauss(0.,1.08)
                y=s+r.gauss(0.,1.66)+(x-t)*1.32
                field.plant(x,y,species,r.uniform(.38,1.28),.68)

    # S2 runs nearly along the inland wash. Residual stems on the exposed
    # gravel lip interrupt the long face of the rain cut.
    for _ in range(SCOUR_PATCHES):
        s=r.uniform(1353.,1388.)
        x=cut(s,-1,1)+r.uniform(1.65,4.2)
        species=r.choice((1,2,5,7,8,9))
        for j in range(r.randint(7,27)):
            field.plant(-x+r.gauss(0.,.55),s+r.gauss(0.,.87),species,r.uniform(.42,1.16))

def bank_stands(field):
    """Long isolated hanks on the lip of the cut, away from the lamp feet."""
    r=Random(STRAW_SEED+146)
    for t,s,span,count in SEED_BANKS:
        for j in range(count):
            along=r.uniform(-1.,1.)
            y=s+along*span
            x=t+.57*cos(.69*y)+r.gauss(0.,.45)
            if min(abs(y-k) for k in base.LAMP_S)<2.1 or bare(x,y)>.48: continue
            clump=.52+.22*sin(.97*y)+.18*sin(2.6*y+t)+.11*cos(3.1*x-y)
            if r.random()>clump+.28: continue
            size=(.62+.50*clump)*r.uniform(.86,1.13)*(1.-.38*abs(along)**3)
            field.plant(x,y,PLUME if j%5 else 3,size)

def drain_grass(field):
    r=Random(SCRUB_SEED+816)
    for sign,j,s in CULVERTS:
        x=sign*cut(s,sign,j)
        for i in range(MOUTHS):
            t=x+r.choice((-1.,1.))*r.uniform(.78,2.42)
            y=s+r.gauss(-.32,1.78)
            if abs(t-x)<1.28 and abs(y-s)>1.6: continue
            field.plant(t,y,r.choice((0,2,3,7,8,9)),r.uniform(.21,.87),.87,drain=True)

def shingle_pockets():
    """Patches of exposed lapilli. Their lee edges hold wiry short grass."""
    r=Random(SHELF_SEED)
    for _ in range(SHINGLE_POCKETS):
        s=r.uniform(*SHELF_LIMITS)
        offset,h,w=shelf(s)
        yield base.LITTORAL-offset+.63*w,s,h,r.uniform(.73,2.12)

def shelf_grass(field):
    r=Random(SHELF_SEED+16)
    for t,s,h,length in shingle_pockets():
        k=r.choice((8,9,1,2,5))
        for j in range(int(13+63*h)):
            dy=r.gauss(0.,length)
            x=t+r.gauss(-.83,.59)+.41*dy
            y=s+dy-r.uniform(.2,1.14)
            field.plant(x,y,k if j%3 else r.choice((0,3,5,9)),r.uniform(.48,1.30),.76)

def backfill(stones):
    r=Random(STONE_SEED+818)
    for sign,j,s in CULVERTS:
        x=sign*cut(s,sign,j)
        for i in range(WASH_CHIPS):
            t=x+r.choice((-1,1))*r.uniform(.61,1.82)
            y=s+r.gauss(0.,1.79)
            if 1.57<abs(s-y)<2.65 and abs(t-x)<1.05: continue
            d=r.uniform(.062,.245)*min(1.,1.51-abs(t-x)*.41)
            stones.drop(t,y,d,.55,drain=True)
    # A patch of shell and pale gravel lies in the lee of the old crossing.
    sign,j,s=LOW_CROSSING
    x=cut(s,sign,j)
    for i in range(188):
        y=s+r.gauss(-.64,1.47)
        t=x-.14*(y-s)+r.choice((-.9,.84))+r.gauss(0.,.23)
        if abs(t-x+.14*(y-s))<.59: continue
        stones.drop(t,y,.057+.24*r.random()**3,.39,drain=True)
    for t,s,h,length in shingle_pockets():
        for _ in range(int(29+96*h)):
            dy=r.gauss(0.,length)
            x=t+r.gauss(.26,.65)+.41*dy
            d=(.046+.286*r.random()**2.3)*exp(-.13*abs(dy))
            stones.drop(x,s+dy,d,r.uniform(.42,.72))
    for _ in range(SEAM_CHIPS):
        s=r.uniform(*SHELF_LIMITS)
        t=base.LITTORAL-1.95-.99*sin(s*.22)-r.expovariate(.48)
        stones.drop(t,s,.042+.12*r.random()**2.6,.54)

def fractures(stones):
    """Half-buried edges of basalt in the old ground. The hardest pieces
    stand proud at a break, the smaller chips wash down into the dips."""
    r=Random(CLAST_SEED)
    for a,b,w,l,slope in OUTCROPS:
        for _ in range(r.randint(*CLAST_GROUPS)):
            dy=r.uniform(-.95,.71)*l
            x=a+slope*dy+r.uniform(-.69,.71)*w
            y=b+dy
            if sand(x,y)>.43 or bare(x,y)>.64: continue
            size=r.uniform(.22,.54)
            lean=slope+r.uniform(-.46,.27)
            for j in range(r.randint(14,43)):
                s=y+r.gauss(0.,1.64)
                t=x+lean*(s-y)+r.gauss(0.,.33+.13*abs(s-y))
                d=size*(.19+.83*r.random()**2)*bell((s-y)/3.1)
                if d>.058: stones.drop(t,s,d,r.uniform(.25,.51))

def bar_grass(field):
    """Short thatch caught on the banks, dotted with taller annuals."""
    r=Random(BAR_SEED)
    for bar in BARS:
        b,l,slope,w,side=bar
        for j in range(BAR_BUNCHES):
            t=-cut(b,-1,1)+r.uniform(-1.4,l*.77)
            y,width,_=bar_profile(t,bar)
            s=y+side*width*r.uniform(.85,1.41)
            seed=j%6==0
            species=r.choice((0,2,3,6,9)) if not seed else PLUME
            for i in range(r.randint(8,26)):
                dx=r.gauss(0.,.98)
                x=t+dx
                y=s+dx*slope+r.gauss(0.,.41)
                form=species if not seed or i%4==0 else (2,6,8)[i%3]
                field.plant(x,y,form,r.uniform(.49,.99),
                            r.uniform(.62,1.) if seed else r.uniform(.39,.81))
    for b,offset,count in OUTER_LIP:
        for i in range(count):
            s=r.gauss(b,.66)
            t=-cut(s,-1,1)-offset+r.gauss(0.,.29)
            field.plant(t,s,r.choice((1,5,8,8,9)),r.uniform(.41,1.03),.72)

def bar_stones(stones):
    r=Random(BAR_SEED+1)
    for bar in BARS:
        b,l,slope,w,side=bar
        for i in range(BAR_DEBRIS):
            t=-cut(b,-1,1)+r.uniform(-.9,l*.63)
            y,width,q=bar_profile(t,bar)
            s=y-side*width*r.gauss(.71,.36)
            d=(.037+.196*r.random()**2)*q
            if d>.045: stones.drop(t,s,d,r.uniform(.31,.64))
    for b,offset,count in OUTER_LIP:
        for i in range(count*2):
            s=r.gauss(b,.92)
            t=-cut(s,-1,1)-offset+r.gauss(.32,.27)
            stones.drop(t,s,.06+.22*r.random()**2.3,.44)

# Outliers of the existing stands, (across, along, height fraction, kind).
# Use spreading, low secondary growth at a break; leave the bright sand bare.
LEE=(
    (105.2,1761.2,.46,14), (114.4,1774.6,.53,11), (101.4,1784.5,.72,13),
    (112.8,1796.3,.34,14), (101.6,1804.5,.55,11), (94.9,1808.4,.43,15),
    (130.7,1801.1,.48,14), (126.7,1816.1,.32,11), (89.3,1840.6,.63,12),
    (83.1,1204.,.74,12), (117.4,1238.,.79,11), (68.2,1292.3,.85,13),
    (107.8,1339.5,1.07,12), (61.4,1347.4,.77,11), (93.7,1384.,.89,14),
    (106.5,1429.8,.91,13), (72.3,1452.4,.83,12), (63.1,1493.9,.98,11),
    (93.4,1527.,.84,14),(-43.7,1421.4,.47,11), (-35.3,1446.5,.39,12),
    (-42.2,1279.7,.47,15), (69.3,1850.1,.83,14),(92.7,1862.5,.72,12),
    (115.2,1856.2,.52,11))
# Stand centres of longer stalks and their straggling lee ends.
SEED_FALL=(
    (131.9,1767.2,.72,17), (118.2,1775.6,.88,14), (108.9,1770.1,1.02,25),
    (126.2,1780.7,.81,12), (114.2,1782.5,.68,10), (124.9,1788.8,.82,19),
    (119.3,1795.7,.97,23), (126.1,1799.6,.78,16), (132.2,1797.4,.68,9),
    (117.3,1805.1,.82,22), (128.7,1809.6,.91,26), (136.9,1800.9,.84,15),
    (141.9,1796.5,.62,11), (123.1,1820.,.85,23), (96.3,1807.4,.92,26),
    (103.2,1827.6,.99,21), (111.3,1837.8,.83,12), (36.1,1386.4,.89,26),
    (-45.5,1418.1,.77,17),(-36.9,1428.7,.71,26))

def lee_plants(field):
    r=Random(WASH_SEED+25)
    for t,s,m,kind in LEE:
        field.plant(t,s,kind,m)
        for _ in range(r.randint(3,8)):
            x=t+r.gauss(0.,.47)
            y=s+r.gauss(-.46,.72)
            species=r.choice((SILVER,THISTLE,SILVER,11,14,LAID))
            field.plant(x,y,species,m*r.uniform(.26,.77))
        for _ in range(r.randint(8,20)):
            x=t+r.gauss(0.,.59)
            y=s+r.gauss(-1.,.98)
            field.plant(x,y,r.choice((SILVER,LAID,7,REED,6)),m*r.uniform(.56,1.06))
    # Break the lower outline of the main cluster above the dark bank.
    for a,b,k,m in ((99.7,1808.4,SILVER,1.54),(99.,1808.9,11,.67),
                    (98.9,1806.6,THISTLE,1.31),(97.,1805.,SILVER,1.26),
                    (99.3,1809.4,REED,1.18),(97.3,1810.,SILVER,.91),
                    (99.1,1807.2,REED,1.28),(99.3,1807.8,LAID,1.18)):
        field.plant(a,b,k,m)
        for j in range(7):
            field.plant(a+r.gauss(0.,.31),b+r.gauss(0.,.49),r.choice((SILVER,LAID,6)),m*r.uniform(.31,.81))

def civil_edge(field):
    # On the far shoulder the pan looks through warm air. Short secondary
    # growth joins the thorn centres, but keeps the lamp track bare.
    r=Random(WASH_SEED+67)
    for t,s,m,_ in LEE:
        if (s>1600. and s<1849.) or t<0: continue
        for k in range(r.choice((2,3,5))):
            a=t+r.gauss(0.,1.06)
            b=s-r.uniform(.2,3.23)
            field.plant(a,b,r.choice((11,12,13,14)),m*r.uniform(.39,.93))
            for j in range(8):
                field.plant(a+r.gauss(.21,.61),b+r.gauss(-.38,.65),
                            r.choice((1,6,10,LAID,THISTLE,REED)),m*r.uniform(.36,.87))
    for a,b,k,n in (
            (41.6,1215.,3,22),(30.6,1238.,THISTLE,14),(57.1,1276.,6,29),
            (44.5,1305.,13,17),(49.2,1337.6,THISTLE,18),(42.,1348.5,REED,36),
            (45.3,1364.7,15,23),(57.9,1392.6,6,36),(36.,1426.,3,20),
            (48.3,1478.,SILVER,19),(33.,1491.,THISTLE,21),(63.,1525.,4,24),
            (-39.,1261.,1,16),(-31.,1288.,THISTLE,18),(-39.,1406.,5,24),
            (-50.,1413.5,REED,14),(-49.,1428.,SILVER,19),(-38.6,1437.,THISTLE,22),
            (-55.,1442.,REED,17),(-46.,1453.,11,14),(-37.,1467.3,0,15)):
        for j in range(n):
            x=a+r.gauss(0.,.73)
            y=b+r.gauss(-.36,1.06)+.73*(x-a)
            if bare(x,y)>.52: continue
            field.plant(x,y,k if j%3 else r.choice((2,5,8,LAID)),r.uniform(.63,1.32))
    # Lighter, frayed strands behind the broken edge. They are below the
    # signal line and leave a broad gap on the windward side of each post.
    for a,b,m in ((32.,1258.,.7),(34.2,1346.,.65),(43.1,1355.,.78),
                  (29.3,1392.,.82),(40.3,1477.,.78),(36.8,1763.,.74),
                  (39.1,1841.,.82),(44.8,1856.4,.97),(54.,1863.4,.68)):
        for k in range(3):
            x=a+r.gauss(.25,1.02)
            y=b+r.gauss(-.41,1.27)
            for j in range(r.randint(7,19)):
                t=x+r.gauss(0.,.81)
                s=y+r.gauss(0.,.63)+.47*(t-x)
                if min(abs(s-v) for v in base.LAMP_S)<2.5 or bare(t,s)>.51: continue
                field.plant(t,s,r.choice((LAID,REED,6,REED,8)),r.uniform(.63,1.09)*m)
    for sign,j,s in OUTFALLS:
        a=sign*cut(s,sign,j)
        for i in range(66):
            dx=r.uniform(.67,1.24)*r.choice((-1,1))
            y=r.gauss(-.5,1.5)
            x=a+dx-(.14*y if (sign,j,s)==LOW_CROSSING else 0.)
            field.plant(x,s+y,r.choice((8,9,LAID,LAID,7)),r.uniform(.36,.93),drain=True)

    # Tough, salt-scalded tangle on the slumped seaward corner.
    a=cut(LOW_CROSSING[2],1,1)
    for i in range(31):
        x=a+r.uniform(.78,1.32)
        y=LOW_CROSSING[2]+r.gauss(-.95,.38)
        field.plant(x,y,r.choice((LAID,8,9,6,2,10)),r.uniform(.59,.96),drain=True)

def gust_banks(field):
    # Short groups, with room around each for a wave to change the
    # silhouette of the clipped margin. The pulse is phased by station.
    r=Random(197303)
    for a,b,length,k in (
            (30.6,1758.2,5.8,6),(33.5,1783.7,3.7,PLUME),
            (38.7,1814.9,3.2,3),(31.0,1849.7,6.1,PLUME),
            (34.2,1865.9,2.3,0),(33.9,1891.1,6.4,REED),
            (30.7,1928.9,4.7,6),(37.4,1952.4,3.9,REED)):
        for i in range(int(11*length)):
            u=r.uniform(-1.,1.)
            x=a+1.17*sin(3.46*u)+r.gauss(0.,.33)
            y=b+u*length
            if min(abs(y-v) for v in base.LAMP_S)<2.4 or bare(x,y)>.5: continue
            m=(.91+.19*cos(u*7.5+b))*r.uniform(.73,1.17)
            field.plant(x,y,k if i%3 else r.choice((8,3,LAID,PLUME)),m)

def seed_fall(field):
    r=Random(WASH_SEED+51)
    for a,b,m,n in SEED_FALL:
        for j in range(n):
            t=a+r.gauss(0.,.39)
            s=b+r.gauss(-.16,.63)+.61*(t-a)
            species=r.choice((REED,REED,REED,LAID,6,PLUME))
            field.plant(t,s,species,m*r.uniform(.57,1.26))
        for j in range(n//2):
            d=r.expovariate(1.1)
            field.plant(a+d*WX+r.gauss(0,.41),b+d*WY,LAID,r.uniform(.47,1.08))
    for fan in RUNNELS:
        # The grass catches below the line of stones, not in the scour.
        a,b,angle,radius,w=fan
        for j in range(r.randint(6,11)):
            t=a+radius*r.uniform(-.86,.73)
            group=r.choice((THISTLE,LAID,LAID,SILVER,8,10,1))
            m=r.uniform(.43,1.04)
            for k in range(r.randint(3,13)):
                x=t+r.gauss(0.,.55)
                y,width,q=flow(x,fan)
                s=y+width*r.gauss(1.08,.24)
                if bare(x,s)>.72 or sand(x,s)>.67: continue
                species=group if k%3 else LAID
                size=m*r.uniform(.54,1.13)
                if species==SILVER:
                    # Leafy runners stay in the part of the bend retaining
                    # moisture. Their outliers trail off into dry seed cups.
                    damp=clamp(q+.27*cos(3.41*x-.65*s)+.17*sin(1.04*x+s))
                    x+=.43*(t-x)
                    s-=.71*(1.-damp)
                    size*=.51+.67*damp
                    if damp<.41 or k%5==2:
                        species=THISTLE
                field.plant(x,s,species,size)

def vegetation(c,grades):
    ng=wind_nodes(nursery(c))
    for f,name in ((straw_colonies,'Colonies'), (cut_stems,'Cropped and wind laid'),
                   (saltbush,'Shelter'),(stubble,'Annual grass'),
                   (seed_edges,'Straws missed by cutting'),(drain_grass,'Tufts at outfalls'),
                   (bank_stands,'Seed heads by the inner cut'),(shelf_grass,'Windrow grass'),
                   (bar_grass,'Thatch above the sand bars'),(lee_plants,'Spreading thorn and salt grey'),
                   (seed_fall,'Winter seed fall'),(civil_edge,'Sheltered by culverts and thorn'),
                   (gust_banks,'Seed stands above the lamp track')):
        scatter=Scatter(grades)
        f(scatter)
        scatter.publish(c,name,ng)

def pebble_forms(c):
    v=bpy.data.collections.new(P+'Basalt forms')
    c.children.link(v)
    v.hide_render=True
    v.hide_viewport=True
    mat,tree,p,col=material('Scoria • fresh fracture and salt',STONE,'705749',.16,.76)
    r=Random(STONE_SEED)
    for i,tone in enumerate(BASALT):
        vs,fs,cs=[],[],[]
        n=r.randint(4,7)
        corner=[r.uniform(-.18,.18) for _ in range(n)]
        profile=[r.uniform(.67,1.14) for _ in range(n)]
        draw_x,draw_y=r.uniform(-.17,.17),r.uniform(-.17,.17)
        for j,(rad,h,k) in enumerate(((.78,-.44,.54),(1.,.11,.86),(.68,.57,1.03),(.37,.69,1.08))):
            for a in range(n):
                w=2.*pi*a/n+corner[a]+r.uniform(-.08,.08)
                rho=.5*rad*profile[a]*r.uniform(.84,1.07)
                vs.append((rho*cos(w)+draw_x*h,rho*sin(w)+draw_y*h,h+r.uniform(-.08,.06)))
                cs.append((*tint(rgb(tone),k*r.uniform(.74,1.19)),1.))
                if j:
                    left=j*n+a
                    right=j*n+(a+1)%n
                    fs.append((left-n,right-n,right,left))
        vs.append((draw_x*.78,draw_y*.78,.76))
        cs.append((*tint(rgb(tone),1.15),1.))
        fs.extend((3*n+j,3*n+(j+1)%n,4*n) for j in range(n))
        fs.append(tuple(reversed(range(n))))
        obj=mesh(v,'Chip %02d'%i,vs,fs,mat)
        obj.location=(72.,1341.,Z)
        attrib(obj,STONE,'FLOAT_COLOR',cs)
    return v

def gravel_nodes(kit):
    g=bpy.data.node_groups.new(P+'Scatter the clasts','GeometryNodeTree')
    g.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    g.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    link=g.links.new
    def node(kind,x,y):
        q=g.nodes.new(kind)
        q.location=(x,y)
        return q
    gi=node('NodeGroupInput',-520,290)
    go=node('NodeGroupOutput',200,290)
    scatter=node('GeometryNodeInstanceOnPoints',-40,290)
    info=node('GeometryNodeCollectionInfo',-520,70)
    info.inputs['Collection'].default_value=kit
    info.inputs['Separate Children'].default_value=True
    info.inputs['Reset Children'].default_value=True
    link(info.outputs[0],scatter.inputs['Instance'])
    scatter.inputs['Pick Instance'].default_value=True
    link(gi.outputs[0],scatter.inputs['Points'])
    link(scatter.outputs[0],go.inputs[0])
    for i,(field,socket) in enumerate((('chip','Instance Index'),('turn','Rotation'),('size','Scale'))):
        read=node('GeometryNodeInputNamedAttribute',-290,110-185*i)
        read.data_type='FLOAT_VECTOR' if i else 'INT'
        read.inputs['Name'].default_value=P+field
        link(read.outputs[0],scatter.inputs[socket])
    return g

class Scree:
    def __init__(self,grades):
        self.surface=grades
        self.kind=[]
        self.points=[]
        self.sizes=[]
        self.rot=[]
        self.r=Random(STONE_SEED+77)
    def drop(self,x,y,d,flat=.4,drain=False):
        sign=1 if x>0 else -1
        r=self.r
        if abs(x)<X+d or abs(x)>LIMITS[sign]-d or shoulder_turnout(x,y)<3.+d: return
        if abs(x)<base.LAMP_T+1.8 and min(abs(y-a) for a in base.LAMP_S)<1.7: return
        if abs(x)>28.25 and not clear(x,y,.07,drain): return
        if clipped(x,y,3.): d=min(.097,d)
        z=self.surface[sign].height(x,y)
        self.points.append((x,y,z-.004))
        self.sizes.append((d,d*r.uniform(.38,1.14),d*flat*r.uniform(.64,1.27)))
        self.rot.append((r.uniform(-.19,.19),r.uniform(-.19,.19),r.uniform(0,pi*2)))
        self.kind.append(r.randrange(len(BASALT)))
    def publish(self,c,name,ng):
        obj=mesh(c,name,self.points,[])
        attrib(obj,P+'chip','INT',self.kind)
        attrib(obj,P+'turn','FLOAT_VECTOR',self.rot)
        attrib(obj,P+'size','FLOAT_VECTOR',self.sizes)
        obj.modifiers.new(P+'Scree','NODES').node_group=ng

def wash_gravel(stones):
    """Erosional lag, broken into knots at the outside bends."""
    r=Random(186473)
    for fan in RUNNELS:
        a,b,angle,radius,w=fan
        for _ in range(r.randint(5,12)):
            x=a+radius*r.uniform(-.97,.83)
            size=r.uniform(.094,.32)
            for j in range(r.randint(5,17)):
                t=x+r.gauss(0.,.62)
                y,span,strength=flow(t,fan)
                s=y+span*r.gauss(.72,.124)+r.gauss(0.,.17)
                d=size*r.uniform(.29,1.09)*(.45+.55*strength)
                if d>.052: stones.drop(t,s,d,r.uniform(.19,.52))
    # The wider fragments have been kicked out of the wheel stains.
    for _ in range(42):
        y0=r.uniform(1760.,1825.)
        side=r.choice((-1.,1.))
        for j in range(r.randint(3,16)):
            s=y0+r.gauss(0.,1.2)
            x=patrol(s)+side*r.gauss(1.25,.16)
            stones.drop(x,s,.046+.114*r.random()**2,r.uniform(.26,.64))
    for sign,a,b in ((-1,1245.,1480.),(1,1190.,1610.),(1,1730.,2000.)):
        # Gravel held at the windward edge of a break in the dust.
        for _ in range(82):
            y=r.uniform(a,b)
            if drift(y,sign)>.61: continue
            d=r.uniform(.07,.21)
            for j in range(r.randint(3,10)):
                s=y+r.gauss(.18,1.18)
                t=sign*(X+.29+abs(r.gauss(0.,.41))+.61*drift(s,sign))
                stones.drop(t,s,d*r.uniform(.43,1.06),.34)

def deposits(c,grades):
    ng=gravel_nodes(pebble_forms(c))
    pieces=Scree(grades)
    r=Random(STONE_SEED+1)
    for x,y in FANS:
        # Dark/heavy fraction stalls on the head of the fall. Sand and the
        # smallest pieces spill away to SSW in a narrowing plume.
        for _ in range(FAN_CHIPS):
            d=r.expovariate(.29)
            radius=(.041+.242*r.random()**3)*exp(-.078*d)
            pieces.drop(x+d*WX+r.gauss(0,1.25+.065*d),y+d*WY+r.gauss(0,.98),radius)
    pieces.publish(c,'Scoria • sand tails',ng)
    beds=Scree(grades)
    for sign,j,y,l in BANDS:
        for i in range(BED_CHIPS):
            s=y+l*r.uniform(-.5,.5)
            d=r.choice((-.5,.4,1.3))+r.gauss(0,.47)+.33*cos(s*.42)
            x=sign*(cut(s,sign,j)+d)
            beds.drop(x,s,r.uniform(.032,.135)+.124*r.random()**5,.43)
    for sign,j,y in PITS:
        for i in range(PIT_CHIPS):
            s=y+r.gauss(0,2.1)
            x=sign*(cut(s,sign,j)+r.gauss(.2,.91))
            beds.drop(x,s,r.uniform(.067,.26),.54)
    backfill(beds)
    fractures(beds)
    bar_stones(beds)
    beds.publish(c,'Gravel • flood marks and washouts',ng)
    lag=Scree(grades)
    wash_gravel(lag)
    lag.publish(c,'High water and tyre spoils',ng)
    grit=Scree(grades)
    for a,b,sign in ((1190.,1510.,-1),(1240.,1760.,1),(1700.,2035.,1)):
        for i in range(EDGE_CHIPS):
            s=r.uniform(a,b)
            x=X+r.choice((.6,.95,2.13,5.54,5.96))+.2*sin(.47*s)+r.gauss(0,.24)
            grit.drop(sign*x,s,.029+r.random()**3*.097,.33)
    grit.publish(c,'Broken shoulder gravel',ng)

def culverts(c,grades):
    """Short low stone-lined drains spanning the swales. Their lee side holds
    a little moisture. Chipped lintels and the splayed inlets are below grade
    except for the top 10–20 cm."""
    r=Random(STONE_SEED+56)
    mat,_,_,_=material('Storm drain • dusty cast stone',STONE,'998975',.15,.84)
    for k,(sign,j,s) in enumerate(OUTFALLS):
        t=sign*cut(s,sign,j)
        below=min(grades[sign].height(t,s+i) for i in (-2,0,2))
        old=(sign,j,s)==LOW_CROSSING
        z=below+(.147 if old else .17)
        vs,cs,fs=[],[],[]
        def block(x0,x1,y0,y1,z0,z1,swatch,dx=0):
            start=len(vs)
            for layer,h in enumerate((z0,z1)):
                for a,(x,y) in enumerate(((x0,y0),(x1,y0),(x1,y1),(x0,y1))):
                    x+=dx*(y-y0)/(y1-y0)
                    # Slope the run of covers with the bank. Reveal a little
                    # more of the old salt-stained edge at the scoured end.
                    ax=x-.14*y if old else x
                    vs.append((t+ax,s+y,h+r.uniform(-.006,.006)-(.019 if old else .007)*y))
                    cs.append((*tint(rgb(swatch),r.uniform(.86,1.06)*(.51 if not layer else 1.)),1.))
            fs.extend(tuple(start+i for i in f) for f in ((0,3,2,1),(4,5,6,7),
                (0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)))
        for x in (-.50,.28):
            block(x-.038,x+.26,-1.67,1.67,below-.16,z-.055,'A18B70')
            # Splayed strip footing catches the gravel at the covered span.
            block(x-.079,x+.30,-1.69,1.69,below-.22,z-.128,'88705F')
        for i in range(7):
            b=-1.68+i*.48
            finish=('A08F7A','A99D8B','B4A488','9F9184','B6AC98','AA9782','908170')[i]
            dz=(.012,-.006,.002,.003,.009,.011,-.006)[i] if old else 0.
            block(-.56,.56,b,b+.472,z-.095,z+dz,finish)
        for v in (-1,1):
            for u in (-1,1):
                y0,y1=sorted((v*1.69,v*2.56))
                a=.41*u
                if v<0: a+=.51*u
                block(a-.092,a+.092,y0,y1,below-.095,z-.053,'928474',u*v*.51)
            a=v*1.76
            block(-.65,.65,a-.09,a+.09,z-.077,z+.018,'B09F84')
        obj=mesh(c,'Culvert %02d'%(k+1),vs,fs,mat)
        attrib(obj,STONE,'FLOAT_COLOR',cs)
        bev=obj.modifiers.new(P+'Frayed arris','BEVEL')
        bev.width=.012
        bev.segments=1

def build():
    c=bpy.data.collections.new('VERGE')
    bpy.context.scene.collection.children.link(c)
    mat=scree_shader()
    grades={sign:Grade(c,sign,mat) for sign in (-1,1)}
    clearings(c,mat,grades)
    vegetation(c,grades)
    deposits(c,grades)
    culverts(c,grades)
