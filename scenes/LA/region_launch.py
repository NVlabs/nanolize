"""Scene A · Mobile Launcher 1. S1 reads about 10 pixels per metre.

The rig, text, walls, yokes, well, pedestal positions, pipework and service
frames come from shared.launcher. All fabrication below is local to ML1.
South and east elevations are developed together from SW to NE. Work in
metres, with z=0 at the mouths of the five F-1s.

The named layouts below control the two visible faces. plate_map develops
the sheet stock along X then Y. The original service gantries and yokes
stand out from that box. Only their own existing footprint is used.
Private data edits to shared meshes are staged and assigned at the end.
"""
import math
from math import sin, cos, pi, tau
import random
from types import SimpleNamespace
import bpy
from mathutils import Vector
import numpy as np
import base
import shared as s

SEED = 50639
PREFIX = 'LAUNCH_'
WIDTH, LENGTH, DEPTH = base.ML_DIMS
WEST, EAST = base.ML_XSPAN
SOUTH, NORTH = base.ML_YSPAN
LOW, HIGH, GROUND = base.UNDER, base.DECK, base.APRON
SKIN = .173                       # shared.launcher backing plate inset
S_RIB, E_RIB = 17, 20             # spaces between tees
S_STEP, E_STEP = (WIDTH-.28)/S_RIB, (LENGTH-.28)/E_RIB
# Stiffener and bay indices follow the developed elevations. Bay i + .5
# is half way between the tees i and i + 1.
RECOATS = (('S', 4, .32, 2.04), ('S', 12, 4.98, 7.35),
           ('E', 3, 1.65, 6.30), ('E', 17, .50, 3.27))
RUNS = (('S', 2, 4.8), ('S', 10, 3.22), ('S', 15, 5.72),
        ('E', 2, 3.91), ('E', 18, 6.5))
BANDS = (('S', 1, 6, 1.16), ('S', 9, 16, .68), ('E', 1, 19, .87))
DRAINS = (('S', 2.70), ('S', 10.18), ('S', 15.27), ('E', 2.87), ('E', 17.41))
DAMP = (0, 2, 3)
# Existing external galleries in shared.launcher, measured from the wall.
CAGES = (1, -1)
CAGE_CX, CAGE_DY = EAST + 1.69, 2.94
FLIGHTS, STEPS = 5, 15
RISE = (HIGH-GROUND)/FLIGHTS
DOORS = ((1, 3, 1.57), (1, 4, -1.51), (-1, 4, -1.50))
POLISH = ((1, 2, 13), (1, 4, 1))
NEW_ZINC = ((1, 3), (1, 4))
REPAIRED_SILLS = (0, 1)
CONDUITS = (.104, .081, .068)    # outer radii
SUPPORT_STAINS = (0, 3, 4, 5)
PANEL_PPM = 22

LAND_IN = 1.53
LANE_CENTRE = .61
LANE_HALF = .507
# Existing lower rungs in shared.launcher cross the diagonal braces. Let
# them run up BESIDE each landing like L09. Only ladder vertices change.
LADDER_SHIFT=1.613
END_BEARINGS = tuple((x,y,1 if x>0 else -1,1 if y>base.ML_Y else -1)
                  for x,y in base.PEDESTALS if abs(y-base.ML_Y)>10)
HEADER_RADII=(.174,.137,.129,.077)
HEADER_Y=24.41
HEADER_TURN=17.75
HEADER_SUPPORTS=(20.,23.8)
# The dark junctions and twin drops are visible high on the side walls in
# L06 and L09. Equipment function and the details behind the lids are inferred.
JUNCTIONS=(('S',4.65,2.91),('E',10.79,2.26))
WET_EDGES=(('S',3,8),('E',1,5),('E',12,18))
# Separate paint lots on contiguous bays. Cabin side in open shade, pipe
# side facing the Atlantic. Several short runs come off a single clip.
PLATE_LOTS=(('S',0,2,.89),('S',2,6,1.21),('S',8,11,.81),
            ('S',13,16,1.12),('E',0,1,1.16),('E',1,2,.75),('E',3,5,1.14),
            ('E',7,12,.76),('E',14,17,.71),('E',18,20,.94))
WASH_SEED=SEED+71
HEAD_STUDS=12
MAST_RIVETS=5
MAST_SEAM=(34.,112.)            # fixed outboard quarter, behind visor


def station(side, i):
    return WEST+.14+S_STEP*i if side == 'S' else SOUTH+.14+E_STEP*i


def facade(side, u, out, z):
    """Out=0 at the face of the sheet, +SKIN at the outside of a tee."""
    return ((u, SOUTH+SKIN-out, z) if side=='S' else
            (EAST-SKIN+out, u, z))


def tint(k):
    m = k.mat
    return SimpleNamespace(
        wet=m('Seam water', '313742', .49, .19, noise=5),
        rim=m('Worn curb', '656568', .48, .52, noise=12),
        prime=m('Old primer', '56463A', .24, .67, noise=11),
        frame=m('Mill grey', '4F5353', .34, .53, noise=5),
        deep=m('Oiled iron', '363739', .52, .49, noise=9),
        dark=m('Recess', '222528', .30, .64),
        zinc=m('Zinc oxide', '797A74', .54, .53, noise=6),
        repair=m('Fresh zinc', '989D98', .47, .50, noise=14),
        bare=m('Foot polish', 'ACAAA1', .82, .29, noise=19),
        hot=m('Weld tarnish', '755340', .60, .53, noise=14),
        lag=m('Jacketing', 'B9B4A3', .32, .51, noise=4),
        jacket=m('Neoprene', '222226', .06, .59),
        ash=m('Apron splash', '484540', .21, .72, noise=4),
        patched=m('Shop recoat', '656865', .31, .49, noise=5),
        grip=m('Burnished edge', '90938F', .69, .34, noise=15),
    )


class Batch(s._Steel):
    """Fabrication by material, with member diameters in metres."""
    def __init__(self, kit, root, mats):
        super().__init__(kit, root)
        self.m = mats

    def box(self, pos, size, material):
        x,y,z = pos
        w,d,h = size
        self.member((x,y,z-h/2),(x,y,z+h/2),w,material,d)

    def wall(self, face, u, out, z, length, depth, height, material):
        size = (length,depth,height) if face=='S' else (depth,length,height)
        self.box(facade(face,u,out,z),size,material)

    def pipe(self, a, b, od, material, sides=8):
        self.member(a,b,od,material,sides=sides)

    def elbow(self, name, pts, bend, r, material, segs=6):
        """A tangent circular bend at each right angle, no mitred flex."""
        path=[Vector(p) for p in pts]
        line=[path[0]]
        for a,b,c in zip(path,path[1:],path[2:]):
            va,vb = (a-b).normalized(), (c-b).normalized()
            center = b+(va+vb)*bend
            for j in range(segs+1):
                t=pi*.5*j/segs
                line.append(center-bend*(vb*cos(t)+va*sin(t)))
        line.append(path[-1])
        return self.k.tube(name, line, r, material, self.parent, res=1)


def flange_wash(dist, x, z, value, salt, water, brush, drip, grit):
    """Rain washes fine dust out of the cap joint, leaving narrow tails.
    Work entirely in the packed plate map. No new layer over the steel.
    """
    rng=np.random.default_rng(WASH_SEED)
    def sat(v): return np.clip(v,0.,1.)
    h=DEPTH-z
    for side,start,stop,tone in PLATE_LOTS:
        mask=(x>=dist(side,start)) & (x<dist(side,stop))
        value *= np.where(mask,tone,1.)
    for side,i,length in RUNS:
        # Concentrate the runoff on one side of each weld. Keep much
        # of the adjacent paint intact, as on the south wall in L09.
        sign=rng.choice((-1.,1.))
        sel=np.where(abs(x[0]-dist(side,i))<1.45)[0]
        u=(x[:,sel]-dist(side,i))*sign
        streak=u+.032*brush[:,sel]+.016*grit[:,sel]
        for j in range(7):
            y=streak-(.19 if j==0 else rng.uniform(.12,.83))
            width=.20 if j==0 else rng.uniform(.036,.098)
            tail=length if j==0 else length*rng.uniform(.17,1.2)
            edge=sat((tail-h+.44*drip[:,sel]+.088*grit[:,sel])*.95+.46)
            trail=np.exp(-(y/(width*(1.14-.67*sat(h/tail))))**2)*edge
            trail*=sat(.83+.19*brush[:,sel]+.15*grit[:,sel])
            value[:,sel]*=1.-trail*rng.uniform(.26,.58)
            water[:,sel]+=trail*.34
            salt[:,sel]+=trail*.51


def plate_map():
    """Weld seams, fading, touched-up tees and gravity marks.

    Develop both elevations as three scalar channels in metres. R modulates
    existing paint, G is ferric stain and B is moisture. The packed map is
    data only, it contains no shading, highlights, outlines or lettering.
    """
    rng = np.random.default_rng(SEED)
    run = WIDTH+LENGTH
    nx,nz = round(run*PANEL_PPM), round(DEPTH*PANEL_PPM)
    x = ((np.arange(nx, dtype='f')+.5)*(run/nx))[None,:]
    z = ((np.arange(nz, dtype='f')+.5)*(DEPTH/nz))[:,None]
    def field(dx, dz):
        xx,zz = x/dx,z/dz
        i,j = xx.astype('i'),zz.astype('i')
        q = rng.standard_normal((j.max()+2,i.max()+2),dtype='f')
        a,b = xx-i.astype('f'),zz-j.astype('f')
        a,b = a*a*(3-2*a),b*b*(3-2*b)
        return ((1-b)*((1-a)*q[j,i]+a*q[j,i+1])+b*((1-a)*q[j+1,i]+a*q[j+1,i+1]))
    def sat(a): return np.clip(a,0.,1.)
    def dist(side, index):
        return ((station(side,index)-WEST) if side=='S'
                else (WIDTH-2*SKIN+station(side,index)-SOUTH))
    def gauss(d,w):
        return np.exp(-np.square(d/w))
    # No copied plate texture. Slow fades follow stock batches, with
    # separate marks at 8' sheet welds and long, narrow vertical wash.
    brush = field(.34,1.24)
    grain = field(.095,.27)
    blot = field(.86,.59)
    drip = field(.07,1.94)
    fade = field(5.4,3.72)
    scatter = .043*brush+.043*grain+.048*blot+.055*drip
    value = .91 + scatter + .103*fade
    salt = np.zeros_like(value)
    water = sat(.38+.20*brush+.28*grain)*gauss(DEPTH-.22-z,.118)
    # Plate changes follow the three courses. Top edge collects dew.
    for face,pitch,n in [('S',S_STEP,S_RIB),('E',E_STEP,E_RIB)]:
        ids = (x-dist(face,0))/pitch
        bay = np.floor(ids).astype('i')
        course = (z>2.58).astype('i')+(z>5.13).astype('i')
        dye = rng.uniform(-.19,.168,(3,n)).astype('f')
        value += dye[course, np.clip(bay,0,n-1)] * ((bay>=0)&(bay<n))
    for h in (2.58,5.13):
        rough = .023*grain+.08*blot+.025*brush
        line = gauss(z-h+rough,.103+.09*sat(.5+brush*.63))
        value -= (.084+.125*brush)*line
        salt += .13*line*sat(.5+blot)
    for side,start,end,ht in BANDS:
        strip = ((x>dist(side,start))&(x<dist(side,end)))
        seam = sat((ht-z+.19*blot+.12*grain)*1.82+.44)*strip
        value -= .237*seam
        salt += .658*seam*sat(.32+.38*brush+.35*grain)
    for side,i,height in RUNS:
        dx = x-dist(side,i)
        gravity = sat((z+height-DEPTH+.59*drip+.34*brush)/1.3)
        stain = gauss(dx+.108+.018*blot,.145)*gravity*sat(.82+.34*grain)
        value -= .30*stain
        water += .58*stain
        salt += .68*stain
    for side,i,lo,hi in RECOATS:
        dx = x-dist(side,i)
        patch = sat((.434-abs(dx)+.053*grain+.061*brush)*27)
        patch *= sat((z-lo+.054*grain)*18)*sat((hi-z+.059*grain)*19)
        value = value*(1-patch) + (1.36+.56*scatter)*patch
        salt *= 1-patch
    for j in DAMP:
        side,ix = DRAINS[j]
        dx = x-dist(side,ix)
        wet = gauss(dx+.068*grain,.41)*gauss(z-.49+.1*brush,.60)
        water += wet*sat(.82+.18*grain+.27*drip)
        salt += wet*.45
    # The high ledge and the service drops shelter the old grey enamel.
    value -= .205*gauss(DEPTH-z,.483)*sat(.93+.14*blot+.18*drip)
    for side,ix,fall in JUNCTIONS:
        u=dist(side,ix)
        stain=gauss(x-u+.079*drip,.398)*gauss(DEPTH-fall-z+.176*brush,.866)
        salt += stain*sat(.33+.41*drip)
        value -= .238*stain
    for side,first,last in WET_EDGES:
        water+=gauss(DEPTH-.246-z,.127+.135*sat(.37+.49*drip))*((x>dist(side,first))&(x<dist(side,last)))
    # A damp edge above the narrow sole flange. No water flowing on deck.
    water += gauss(z-.17,.083)*sat(brush*.33+.42+.12*drip)
    # Differing exposure. Salt wind around the corner, older paint at
    # the heads and lower sheets, wider overlaps at two repair stations.
    # The darkened edges below fasteners are streaks, never cast shadows.
    old=field(1.74,1.07)
    pitting=field(.116,.48)
    stipple=field(.042,.109)
    flange_wash(dist,x,z,value,salt,water,brush,drip,stipple)
    for side,lo,hi,h,dy in (('S',2.,7.3,5.13,.46),('S',7.81,14.,2.57,.46),
                             ('E',1.24,5.1,5.13,.44),('E',12.32,18.95,2.59,.28)):
        width=(dist(side,hi)-dist(side,lo))*.5
        o=gauss(x-dist(side,(hi+lo)/2),width)
        spot=o*gauss(z-h+.083*brush+.052*pitting,dy)
        spot*=sat(.43+.38*old+.30*grain+.26*pitting+.26*stipple)
        value -= .31*spot
        salt += .70*spot
    for side,idx,n,lo,hi in (('S',2.16,.65,2.61,3.42),('S',6.04,.92,4.80,6.24),
                ('S',12.11,1.58,2.79,4.77),('E',1.2,1.36,4.08,5.20),('E',9.33,.88,4.88,6.86),
                ('E',14.2,1.59,1.81,2.81),('E',18.22,1.31,3.64,5.08)):
        # Mask feathered and interrupted, like separate patches of
        # undercoat along burns and grinder marks.
        width=abs(x-dist(side,idx)-n/2)
        edge=.055*stipple+.045*grain+.079*blot
        patch=sat(11*(n*.5-width+edge))*sat(12*(z-lo+edge))*sat(12*(hi-z+edge))
        fresh=patch*sat(.82+.13*grain+.12*old+.24*stipple+.12*pitting)
        value+=.52*fresh
        salt*=1.-fresh
    value += .054*stipple+.068*pitting+.037*old
    salt+=sat(.21+.47*old+.43*pitting)*.22
    value *= np.where(x<dist('S',S_RIB),.966,.79)
    value *= 1-.27*sat(water)
    pix = np.stack((sat(.5*value),sat(salt),sat(water),np.ones_like(value)),axis=-1)
    im = bpy.data.images.new(PREFIX+'Plate history',width=nx,height=nz,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.ascontiguousarray(pix,dtype=np.float32).ravel())
    im.update()
    im.pack()
    return im


def walls(root):
    """Local copy of the common steel, restricted to the launcher wings."""
    parts = [o for o in root.children if o.name.startswith(('BASE_P.M.Side wing','BASE_P.M.Cross wing'))]
    source = parts[0].data.materials[0]
    mat = source.copy()
    mat.name = PREFIX+'Plate shop'
    tree=mat.node_tree
    link=tree.links.new
    p=tree.nodes.get('Principled BSDF')
    rgb=p.inputs['Base Color'].links[0].from_socket
    # Temper the inherited vertical grain. Give broad patches and welds
    # precedence at this distance, retaining the common cool grey.
    for entry,amp in zip(rgb.node.color_ramp.elements,(.70,1.089)):
        entry.color=tuple(t*c*amp for t,c in zip((1.07,1.01,.905),source.diffuse_color[:3]))+(1.,)
    rough=p.inputs['Roughness'].links[0].from_socket
    def node(kind,loc):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=loc
        return n
    uv=node('TexCoord',(-1620,1020))
    uv.object=root
    # Distance increases with X on the south, Y on the east. Each
    # plate sits SKIN behind the outer flanges, hence the inset at both
    # ends of the southern plate before continuing along the east.
    dot=node('VectorMath',(-1400,990))
    dot.operation='DOT_PRODUCT'
    dot.inputs[1].default_value=(1.,1.,0.)
    link(uv.outputs['Object'],dot.inputs[0])
    split=node('SeparateXYZ',(-1400,810))
    link(uv.outputs['Object'],split.inputs[0])
    pack=node('CombineXYZ',(-975,931))
    for j,(v,length,origin) in enumerate(((dot.outputs['Value'],WIDTH+LENGTH,WEST+SOUTH+SKIN),
                                          (split.outputs['Z'],DEPTH,LOW))):
        axis=node('Math',(-1195,1040-j*209))
        axis.operation='MULTIPLY_ADD'
        link(v,axis.inputs[0])
        axis.inputs[1].default_value=1/length
        axis.inputs[2].default_value=-origin/length
        link(axis.outputs[0],pack.inputs[j])
    tex=node('TexImage',(-770,1060))
    tex.image=plate_map()
    tex.extension='EXTEND'
    link(pack.outputs[0],tex.inputs[0])
    channels=node('SeparateXYZ',(-439,1015))
    link(tex.outputs[0],channels.inputs[0])
    scale=node('VectorMath',(-230,788))
    scale.operation='SCALE'
    link(rgb,scale.inputs[0])
    gain=node('Math',(-245,1054))
    gain.operation='MULTIPLY'
    gain.inputs[1].default_value=2.
    link(channels.outputs[0],gain.inputs[0])
    link(gain.outputs[0],scale.inputs['Scale'])
    iron=node('MixRGB',(-4,820))
    iron.blend_type='MULTIPLY'
    iron.inputs[2].default_value=(1.085,.719,.488,1.)
    link(channels.outputs[1],iron.inputs[0])
    link(scale.outputs[0],iron.inputs[1])
    link(iron.outputs[0],p.inputs['Base Color'])
    wet=node('Math',(-63,525))
    wet.operation='MULTIPLY_ADD'
    wet.inputs[1].default_value=-.235
    link(channels.outputs[2],wet.inputs[0])
    link(rough,wet.inputs[2])
    link(wet.outputs[0],p.inputs['Roughness'])
    link(channels.outputs[2],p.inputs['Coat Weight'])
    p.inputs['Coat IOR'].default_value=1.333
    p.inputs['Coat Roughness'].default_value=.12
    p.location=(292,270)
    tree.nodes.get('Material Output').location=(652,270)
    return [(obj,mat) for obj in parts]


def surface_details(g):
    m=g.m
    for face,i,lo,hi in RECOATS:
        # Repainted face of the tee, slightly off-square at the ends.
        u = station(face,i)
        g.wall(face,u,SKIN,LOW+(lo+hi)/2,.153,.0026,hi-lo,m.patched)
    for face,i,h in RUNS:
        u=station(face,i)
        g.wall(face,u,SKIN-.017,HIGH-.274,.324,.037,.263,m.frame)
        for offs in (-.109,.109):
            g.wall(face,u+offs,SKIN-.043,HIGH-.19,.081,.098,.214,m.deep)
    for j,(face,i) in enumerate(DRAINS):
        u=station(face,i)
        g.wall(face,u,.041,LOW+.434,.434,.088,.361,m.deep)
        g.wall(face,u,.089,LOW+.457,.308,.044,.211,m.dark)
        for v in (-1,1):
            g.wall(face,u+v*.198,.104,LOW+.409,.048,.122,.265,m.frame)
        g.wall(face,u,.11,LOW+.312,.422,.115,.081,m.zinc if j==3 else m.ash)
        g.wall(face,u,.154,LOW+.211,.35,.034,.161,m.deep)
    g.flush('Scuppers and tees')


def gallery_landings(root):
    """Open up the two existing service frames for flights.

    Shared.launcher batches each material's beams in one mesh. On private
    copies only, trim the solid gallery plates into alternating landings.
    Narrow three inboard X's to clear the dogged doors. The outer trusses,
    feet, uprights, outboard pipes and extents of the galleries stay put.
    """
    import bmesh
    swaps=[]
    for name,w in [('Weathered siding',2.82),('Steel web',.897)]:
        ob=next(o for o in root.children if o.name=='BASE_P.M.Services.'+name)
        me=ob.data.copy()
        me.name=PREFIX+'Gallery stock '+name
        bm=bmesh.new()
        bm.from_mesh(me)
        count=0
        seen=set()
        for v in bm.verts:
            if v in seen or abs(v.co.x)<EAST-.31 or abs(v.co.y)>3.22:
                continue
            island={v}
            stack=[v]
            while stack:
                a=stack.pop()
                for edge in a.link_edges:
                    b=edge.other_vert(a)
                    if b not in island:
                        stack.append(b)
                        island.add(b)
            seen.update(island)
            if len(island)!=8:
                continue
            cx,cy,cz = sum((a.co for a in island),Vector())/8
            dx,dy,dz = [max(a.co[j] for a in island)-min(a.co[j] for a in island) for j in range(3)]
            if abs(cy)>.01: continue
            side=1 if cx>0 else -1
            if abs(dx-w)<.005 and abs(dy-2*CAGE_DY)<.005:
                floor=round((cz-GROUND)/RISE)
                land=1 if floor%2 else -1
                for a in island:
                    if a.co.y*land<0: a.co.y=land*LAND_IN
                count+=1
            elif abs(abs(cx)-(CAGE_CX-1.39))<.004 and dz>2.95 and dy>5.9:
                level=math.floor((cz-GROUND)/RISE)
                for sgn,index,y in DOORS:
                    if index==level and sgn==side:
                        for a in island:
                            if a.co.y*y>0:
                                a.co.y-=(1 if y>0 else -1)*2.08
        if count!=2*FLIGHTS:
            bm.free()
            raise ValueError('Unexpected ML service geometry, check the landings')
        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        me.update()
        swaps.append((ob,me))
    return swaps


def door_sets(g):
    m=g.m
    for i,(side,floor,y) in enumerate(DOORS):
        h=GROUND+floor*RISE
        def piece(dx,dy,z,d,w,height,metal):
            g.box(((EAST-SKIN+dx)*side,y+dy,h+z),(d,w,height),metal)
        # Raised hatch coaming around a recessed, shut, flush steel leaf.
        piece(.024,0,1.078,.051,1.052,2.132,m.deep)
        piece(.054,0,1.091,.038,.933,1.962,m.dark)
        piece(.078,0,1.086,.029,.856,1.909,m.frame if i!=1 else m.patched)
        for a in (-1,1):
            piece(.094,.484*a,1.068,.117,.082,2.129,m.zinc)
            piece(.113,0,1.073+.994*a,.149,1.038,.116,m.frame)
        piece(.137,0,2.161,.227,1.153,.083,m.deep)
        piece(.109,0,.27,.027,.785,.206,m.zinc)
        piece(.118,-.311,.986,.042,.132,.461,m.ash)
        for z in (.336,1.057,1.81):
            piece(.159,.432,z,.066,.084,.176,m.deep)
            piece(.132,-.429,z,.075,.175,.077,m.grip)
        piece(.172,-.307,1.053,.074,.059,.274,m.bare)
        piece(.311,0,.042,.624,1.105,.093,m.frame)
        if i in REPAIRED_SILLS:
            for end in (-1,1):
                piece(.551,end*.401,.089,.138,.203,.009,m.bare)
        # Bolted bridge across the construction gap. Seated against the
        # inboard landing and the threshold just inside the nearest rib.
        g.box((side*(EAST+.295),y,.007+h),(.61,1.06,.074),m.deep)
        for end in (-1,1):
            p=(EAST-SKIN+.018)*side
            g.member((p,y+end*.433,h-.462),(side*(EAST+.49),y+end*.433,h-.045),.089,m.frame)
    g.flush('Hatches')


def stair_flights(g,side):
    m=g.m
    xc=CAGE_CX*side
    tread=2*LAND_IN/(STEPS-1)
    rise=RISE/STEPS
    for i in range(FLIGHTS):
        d=1 if i%2==0 else -1
        h=GROUND+RISE*i
        x=xc+side*d*LANE_CENTRE
        steel=m.repair if (side,i) in NEW_ZINC else m.zinc
        # Fourteen open risers per flight and the fifteenth onto the landing.
        # The exposed turned noses catch the sun at the scale of S1.
        for step in range(1,STEPS):
            y=d*(-LAND_IN+(step-.5)*tread)
            z=h+step*rise
            burnish=(side,i,step) in POLISH
            g.box((x,y,z-.039),(2*LANE_HALF,tread+.021,.071),m.frame)
            g.box((x,y-d*(tread/2+.006),z-.031),
                  (2*LANE_HALF,.04,.071),m.bare if burnish else steel)
            if burnish:
                g.box((x+.093,y-.027*d,z-.001),(.605,.103,.009),m.bare)
        for sgn in (-1,1):
            xx=x+sgn*LANE_HALF
            # Channels and hand rails, with proper pitch at every landing.
            toe=Vector((xx,-d*LAND_IN,h+.012))
            head=Vector((xx,d*LAND_IN,h+RISE-rise+.012))
            g.member(toe.lerp(head,.026) if i==0 else toe,head,.09,m.deep,.215)
            for val in (.509,.991):
                g.pipe((xx,-d*LAND_IN,h+rise+val),(xx,d*LAND_IN,h+RISE+val),.049,steel)
            for t in (0.,.43,1.):
                y=d*LAND_IN*(2*t-1)
                z=h+rise+t*(RISE-rise)
                g.pipe((xx,y,z-.191),(xx,y,z+1.006),.056,m.frame)
                g.pipe((xx,y,z-.16),(xx,y,z+.054),.095,m.deep)
        u=d*LAND_IN
        g.box((xc,u,h+RISE-.087),(2.7,.134,.188),m.frame)
        g.box((xc,u,h+RISE-.01),(2.57,.086,.043),steel)
        if i==FLIGHTS-1:
            # Flush cover to the inboard side of the top stair opening.
            g.box((xc-side*.7,0,HIGH-.074),(1.35,2*LAND_IN,.148),m.frame)
            g.box((xc,-d*(CAGE_DY+LAND_IN)*.5,HIGH-.075),(2.77,CAGE_DY-LAND_IN,.149),m.frame)
            g.box((side*(EAST+.131),0,HIGH-.059),(.288,2*CAGE_DY-.002,.118),m.deep)
            continue
        h+=RISE
        # Mid-rails, kick sheets and extra stanchions across the end bays.
        g.box((xc,d*(CAGE_DY-.087),h+.091),(2.63,.041,.164),m.deep)
        for a in (0,.985,-.985):
            g.pipe((xc+a,d*(CAGE_DY-.087),h-.012),
                   (xc+a,d*(CAGE_DY-.087),h+1.032),.053,m.frame)
        for z in (.511,1.029):
            g.pipe((xc-1.39,d*(CAGE_DY-.087),h+z),
                   (xc+1.39,d*(CAGE_DY-.087),h+z),.047,steel)
            g.pipe((xc+side*1.22,u,h+z),(xc+side*1.22,d*(CAGE_DY-.087),h+z),.049,m.zinc)
    g.flush('Flights '+('east' if side>0 else 'west'))


def ladder_cages(g,side):
    # Wrap the shared access ladder from the back of the second-flight
    # header upwards. Keep the approach from the apron clear at the bottom.
    m=g.m
    xc=CAGE_CX*side
    start=GROUND+2.55
    stop=HIGH+.983
    y=-3.07
    radius=.419
    def hoop(i,h):
        a=pi*i/10
        return (xc+radius*cos(a),y-.333-radius*sin(a),h)
    for i in (0,2,5,8,10):
        g.member(hoop(i,start),hoop(i,stop),.041,m.frame,.045)
    for h in np.linspace(start,stop,10):
        for i in range(10):
            g.member(hoop(i,h),hoop(i+1,h),.034,m.zinc,.056)
        for d in (-1,1):
            g.member((xc+d*radius,y-.347,h),(xc+d*.389,y,h),.037,m.frame,.056)
    # Two rounded handrail returns at the top of each service ladder.
    for zz in (HIGH+.49,HIGH+1.):
        g.pipe((xc+side*.39,-CAGE_DY,zz),(xc+side*1.38,-CAGE_DY,zz),.044,m.zinc)
    g.pipe((xc+side*.39,-CAGE_DY,HIGH),(xc+side*.39,-CAGE_DY,HIGH+1.023),.048,m.frame)
    for d in (-1,1):
        x=xc+.39*d
        g.elbow('Ladder return',[(x,y,HIGH+.665),(x,y,HIGH+1.169),
                  (x,y+.85,HIGH+1.169),(x,y+.85,HIGH)],.151,.029,m.grip,4)
    g.flush('Ladder cages '+('east' if side>0 else 'west'))


def corner_services(g):
    """Three conduit routes, clear of optical units and the main header."""
    m=g.m
    for j,r in enumerate(CONDUITS):
        x=EAST-.635-j*.389
        y=SOUTH+.721+j*.355
        end=EAST-3.0-j*.159
        start=-10.82+.046*j
        z=HIGH+.389+.043*j
        d=2*r
        metal=(m.zinc,m.lag,m.frame)[j]
        g.elbow('SE sweep',[(x,start,HIGH-.018),(x,start,z),(x,y,z),
                             (end,y,z),(end,y,HIGH-.018)],.245,r,metal)
        # Circumferential discoloration around the heat-affected joints.
        for center,axis in [((x,start-.659-j*.205,z),(0,1,0)),
                             ((end+.625+.12*j,y,z),(1,0,0))]:
            vec=Vector(axis)
            p=Vector(center)
            g.pipe(p-.118*vec,p+.118*vec,d+.041,m.hot,12)
            for sign in (-1,1):
                g.pipe(p+.061*vec*sign,p+.099*vec*sign,d+.071,m.zinc if j else m.deep,12)
        for xx,yy in [(x,start),(end,y)]:
            g.pipe((xx,yy,HIGH-.005),(xx,yy,HIGH+.077),d+.126,m.deep,12)
            g.pipe((xx,yy,HIGH+.054),(xx,yy,HIGH+.113),d+.06,m.grip,12)
    for dx,dy in [(-.994,2.511),(-2.07,1.063)]:
        x,y=EAST+dx,SOUTH+dy
        along_y=dx<-1.1
        g.box((x,y,HIGH+.126),(.131,1.16,.212) if along_y else (1.16,.131,.212),m.frame)
        for j,r in enumerate(CONDUITS):
            dh=.389+.043*j-r-.22
            xx=x if along_y else EAST-.635-j*.389
            yy=y if not along_y else SOUTH+.721+j*.355
            g.box((xx,yy,HIGH+.22+dh*.5),(.135,.135,dh+.029),m.deep)
    g.flush('SE terminations')


def bearings(g):
    """Splash tide marks and tooling around the braced 22 ft supports."""
    m=g.m
    levels=stain_lines()
    for index,(x,y) in enumerate(base.PEDESTALS):
        # Same cross-section and facets as shared.launcher's round steel.
        if index in SUPPORT_STAINS:
            z=levels[index]
            g.pipe((x,y,z+.036),(x,y,z+.103),1.456,m.prime,20)
            g.pipe((x,y,z-.201),(x,y,z-.152),1.454,m.deep,20)
        # Split rings seat the jack and the lower bearing. Slender
        # flanges leave the daylight slot open all the way to the grade.
        for z,r,t,mat in [(GROUND+.958,1.537,.113,m.ash),
                    (LOW-1.036,1.677,.126,m.deep),(LOW-.917,1.62,.088,m.zinc),
                    (LOW-.399,1.762,.112,m.frame),(LOW-.197,1.766,.072,m.deep)]:
            g.pipe((x,y,z-t/2),(x,y,z+t/2),r,mat,20)
        if x<0 and y>0: continue
        for j in range(10):
            a=tau*j/10+.13
            v=Vector((cos(a),sin(a),0))
            p=Vector((x,y,GROUND+.904))
            g.member(p+.798*v, p+.714*v+Vector((0,0,.402)),.071,m.frame,.112)
            q=Vector((x,y,LOW-.971))
            g.member(q+.793*v, q+.938*v+Vector((0,0,.196)),.083,m.frame,.137)
        # Bearing shoes sitting on each braced footing.
        end=y<0 or y>base.ML_Y+10.
        ax=x-3.31*math.copysign(1,x) if end else x
        for d in (-1,1):
            ay=y+d*(2.14 if end else 3.6)
            g.box((ax,ay,GROUND+.737),(1.29,1.19,.09),m.frame)
            for rx in (-.505,.505):
                for ry in (-.462,.462):
                    g.pipe((ax+rx,ay+ry,GROUND+.767),(ax+rx,ay+ry,GROUND+.875),.135,m.grip,6)
        # Bolted splice at the exposed cheek of each knee brace.
        for sign in (-1,1):
            a=Vector((ax,y+sign*(2.14 if end else 3.6),GROUND+.66))
            b=Vector((x,y,LOW-1.25))
            axis=(b-a).normalized()
            across=axis.cross(Vector((0,0,1))).normalized()
            normal=axis.cross(across)
            for offset in (-1,1):
                off=across*(.108*offset)
                g.member(a.lerp(b,.627)+off,a.lerp(b,.813)+off,.04,m.frame,.51)
                for v in (.654,.722,.792):
                    for delta in (-.168,.168):
                        q=a.lerp(b,v)+off+normal*delta
                        g.pipe(q,q+across*(.061*offset),.094,m.zinc,6)
    for x,y in base.POSTS:
        for z,od in [(GROUND+.737,1.424),(LOW-2.416,1.381),(LOW-1.882,1.201)]:
            g.pipe((x,y,z-.052),(x,y,z+.052),od,m.deep,16)
    g.flush('Bearing irons')


def bearing_heads(g):
    """The upper load ring bears against the underside of the table.
    Plate gussets spread the load into the brace flanges. Keep all the
    extra steel close to the columns so the far bank still shows through.
    """
    m=g.m
    up=Vector((0,0,1))
    for index,(x,y) in enumerate(base.PEDESTALS):
        origin=Vector((x,y,LOW))
        def ring(height,thick,dia,paint):
            p=origin-up*height
            g.pipe(p-up*thick*.5,p+up*thick*.5,dia,paint,20)
        ring(1.387,.585,1.527,m.frame)
        ring(1.697,.081,1.668,m.deep)
        ring(1.198,.095,1.845,m.rim if index==3 else m.frame)
        ring(1.123,.067,1.699,m.deep)
        for j in range(HEAD_STUDS):
            a=tau*(j+.29)/HEAD_STUDS
            radial=Vector((cos(a),sin(a),0))
            q=origin+radial*.84
            g.pipe(q-up*1.324,q-up*1.238,.119,m.grip,6)
            g.pipe(q-up*1.352,q-up*1.321,.078,m.deep,8)
        # Outer edge of the catwalk. The longitudinal channels already
        # in the assembly are tied across by these two end diaphragms.
        for sign in (-1,1):
            g.box((x,y+1.855*sign,LOW-.851),(3.653,.125,.256),m.deep)
            g.box((x,y+1.855*sign,LOW-.994),(3.715,.195,.042),m.rim)
            g.box((x+1.851*sign,y,LOW-.803),(.111,3.82,.181),m.frame)
            for j in (-1,0,1):
                p=Vector((x+1.819*sign,y+1.83*j,LOW-.53))
                g.pipe(p-up*.071,p+up*.52,.058,m.zinc)
            # Radial knees just below the walk. Cut the bottom of each
            # one short of the field splice on the diagonal.
            q=origin+Vector((sign,0,0))*.713-up*1.653
            r=origin+Vector((sign,0,0))*1.44-up*.733
            g.member(q,r,.155,m.frame,.195)
            g.member(q+Vector((sign*.07,0,0)),r+Vector((sign*.07,0,0)),
                     .328,m.patched if index==3 else m.rim,.049)
        if abs(y-base.ML_Y)<10: continue
        side=math.copysign(1,x)
        end=math.copysign(1,y-base.ML_Y)
        # Stiffening flanges up the rake to the outboard inspection walk.
        feet=Vector((x,y,GROUND+.72))
        head=origin+Vector((side*.29,end*3.01,-.50))
        axis=(head-feet).normalized()
        along=axis.cross(up).normalized()
        normal=axis.cross(along)
        for sign in (-1,1):
            shift=normal*sign*.198
            g.member(feet.lerp(head,.117)+shift,feet.lerp(head,.987)+shift,
                     .546,m.frame,.067)
            q=along*sign*.217
            g.member(feet.lerp(head,.628)+q,feet.lerp(head,.860)+q,
                     .057,m.patched if index==3 else m.rim,.341)
            for t in (.66,.727,.818):
                p=feet.lerp(head,t)+q
                g.pipe(p,p+along*sign*.078,.122,m.grip,6)
        # Flanged coupling and adjuster on the outside cheek. Inboard
        # faces of the two main braces remain open for service access.
        for sign in (-1,1):
            a=Vector((x-side*3.31,y+sign*2.14,GROUND+.66))
            b=origin-up*1.25
            axis=(b-a).normalized()
            normal=axis.cross(axis.cross(up).normalized())
            for d in (-1,1):
                p=a.lerp(b,.594)+normal*d*.349
                q=a.lerp(b,.829)+normal*d*.349
                g.member(p,q,.523,m.rim,.052)
                for t in (.14,.46,.77):
                    c=p.lerp(q,t)
                    g.pipe(c,c+normal*d*.073,.111,m.grip,6)
    g.flush('Jack heads')


def instrument_leads(g):
    """Light service cable loops hooked under the two south camera mounts."""
    import sim
    m=g.m
    for i,d in enumerate((-1,1)):
        x=d*(EAST-3.74)
        y=SOUTH-.343
        z=HIGH-.851
        u=x+d*1.51
        # Hook and clamped connection on the underside of the terminal box.
        g.box((u,SOUTH-.053,z-.162),(.328,.487,.391),m.frame)
        g.box((u,SOUTH-.299,z-.162),(.272,.049,.289),m.deep)
        g.pipe((u,SOUTH-.238,z-.46),(u,SOUTH-.238,z-.331),.147,m.zinc)
        g.pipe((x+d*.047,y+.059,z-.217),(x+d*.047,y+.059,z-.086),.127,m.grip)
        ob=sim.hang(PREFIX+'Camera pigtail '+str(i+1),
                    (x+d*.047,y+.079,z-.163),(u,SOUTH-.22,z-.393),
                    radius=.027,sag=.343-.036*i,kink=.008,sway_deg=5.2,
                    frames_per_swing=27.+i*5.,material=m.jacket,
                    collection=g.k.collection,seed=SEED+11+i)
        ob.data.bevel_resolution=1
        ob.parent=g.parent
    g.flush('Camera terminals')


def maintenance_stands(g):
    """Narrow shelves and ladders by the corner yoke pins (L09).
    Work between the outer guard and the existing access landing.
    """
    m=g.m
    for x,y in base.PEDESTALS:
        if abs(y-base.ML_Y)<10: continue
        end = -1 if y<base.ML_Y else 1
        side = 1 if x>0 else -1
        ax,ay,z = x+.29*side,y+3.01*end,LOW-.5
        def P(u,v,h):
            return (ax-end*u,ay+end*v,z+h)
        def box(u,v,h,w,d,t,metal):
            g.box(P(u,v,h),(w,d,t),metal)
        # The flanges and strap ends run up the raking casting, ending
        # below a raised circular boss and the existing stepped pin.
        for u,v in ((-.698,-.068),(.041,.916)):
            g.member(P(u,.004,.094),P(v,.004,4.566),.083,m.rim,.644)
        # Lower splice on the flange visible from the east. A short
        # strip of brighter stock stops below the pin inspection shelf.
        flank=-end
        first,last=((.041,.916) if flank>0 else (-.698,-.068))
        def flange(out,v,h):
            u=first+(last-first)*(h-.094)/4.472
            return P(u+flank*out,v,h)
        g.member(flange(.058,0,.408),flange(.058,0,1.806),.044,m.frame,.564)
        for h in (.544,.788,1.441,1.682):
            for v in (-.187,.187):
                g.pipe(flange(.069,v,h),flange(.143,v,h),.104,m.zinc,6)
        g.member(flange(.044,-.276,1.802),flange(.044,-.276,4.306),
                 .034,m.zinc,.072)
        for a in (.566,1.613,2.745,3.511,4.267):
            u=.04+.176*(a-2.67)
            box(u,.289,a,.955,.102,.102,m.frame)
            for e in (-1,1):
                g.pipe(P(u+.379*e,.321,a),P(u+.379*e,.368,a),.103,m.grip,6)
        for od,front,mat in [(.766,.329,m.deep),(.664,.363,m.zinc),(.612,.394,m.frame)]:
            g.pipe(P(.51,.297,4.59),P(.51,front,4.59),od,mat,20)
        for t in range(8):
            a=t*tau/8+.2
            u=.51+.33*cos(a)
            h=4.59+.33*sin(a)
            g.pipe(P(u,.334,h),P(u,.389,h),.073,m.grip,6)
        # Inboard service ladder and shelf. Each is handed. On the near
        # SE bearing the platform recedes clear of the white numeral.
        d = end*side
        foot=2.642
        u0=.04 + .273*d
        box(u0,.619,foot-.071,1.455,.633,.142,m.frame)
        box(u0,.913,foot+.042,1.464,.052,.114,m.deep)
        for off in (-1,1):
            a=u0+.627*off
            g.member(P(.051+.361*off,.262,foot-.793),P(a,.857,foot-.103),.081,m.frame,.131)
            g.pipe(P(a,.921,foot-.057),P(a,.921,foot+.92),.053,m.zinc)
            g.pipe(P(a,.33,foot+.906),P(a,.94,foot+.906),.049,m.zinc)
            g.pipe(P(a,.319,foot-.092),P(a,.319,foot+.921),.057,m.frame)
            if off!=d:
                g.pipe(P(a,.331,foot+.44),P(a,.92,foot+.44),.044,m.frame)
        for h in (.441,.913):
            g.pipe(P(u0-.647,.921,foot+h),P(u0+.647,.921,foot+h),.048,m.zinc)
        # Short vertical run with a handhold above the lip.
        lane=.04+d*1.051
        for v in (.03,.637):
            g.pipe(P(lane,v,.075),P(lane,v,foot+.90),.063,m.frame)
            g.member(P(lane,v,foot+.895),P(u0+d*.623,.33 if v<.2 else .925,foot+.895),.058,m.zinc)
        for j in range(9):
            h=.242+j*.294
            g.pipe(P(lane,.017,h),P(lane,.65,h),.046,m.zinc)
        # Inner/outer webs around the lower-level walk, with genuine
        # brackets back to the pedestal. No diagonal crosses the slot.
        # Extend the grating to the outboard guard and turn the toe
        # plate up under its feet. The inner side is the ladder opening.
        box(0,.835,.007,2.095,.363,.147,m.frame)
        box(0,.984,.151,2.106,.052,.176,m.deep)
        box(0,.994,.237,2.11,.071,.033,m.grip)
        for d1 in (-1,1):
            for v in (.265,.986):
                g.pipe(P(d1*.981,v,-.335),P(d1*.981,v,.963),.057,m.zinc)
                g.pipe(P(d1*.981,v,.074),P(d1*.981,v,.243),.116,m.frame)
            box(.99*d1,.226,-.216,.094,1.54,.289,m.frame)
            box(.85*d1,-.146,-.105,.08,1.439,.174,m.deep)
            g.member(P(.098*d1,-.89,-1.312),P(.93*d1,-.476,-.454),.139,m.frame,.131)
        box(0,0,-.305,2.35,.78,.218,m.frame)
        g.flush('Pin walk '+('S' if end<0 else 'N')+('E' if side>0 else 'W'))


def clearance_copies(root):
    swaps=[]
    for name in ('Pedestal.Steel web','Pedestal.Zinc','Services.Zinc'):
        obj=next(o for o in root.children if o.name=='BASE_P.M.'+name)
        me=obj.data.copy()
        me.name=PREFIX+name+' access'
        co=np.empty(len(me.vertices)*3,dtype='f')
        me.vertices.foreach_get('co',co)
        x,y,z=co.reshape(-1,3).T
        if name.startswith('Pedestal'):
            for px,py,sx,sy in END_BEARINGS:
                dx=abs(x-px-.29*sx)
                mask=abs(y-py-2.33*sy)<.031
                if name.endswith('Zinc'):
                    mask &= abs(dx-.38)<.001
                    count=22*16
                else:
                    mask &= abs(dx-.39)<.030
                    count=2*8
                if mask.sum()!=count: raise ValueError('Check the ML-1 ladder stock')
                x[mask]-=sx*LADDER_SHIFT
        else:
            # The shared top rail closes the entire front. Return both
            # sides into the ladder, leaving an unobstructed step-through.
            for d in CAGES:
                lane = abs(y+CAGE_DY)<.027
                t=x*d-CAGE_CX
                middle=lane & (abs(t+.11)<.025)
                outer=[i for face in me.polygons if len(face.vertices)==8
                       and abs(face.normal.x)>.999 and abs(face.center.y+CAGE_DY)<.001
                       and abs(face.center.x*d-CAGE_CX-1.38)<.001 for i in face.vertices]
                if len(outer)!=16 or middle.sum()!=16:
                    raise ValueError('Check access gate vertices')
                x[outer]=d*(CAGE_CX-.39)
                x[middle]-=d*.28
        me.vertices.foreach_set('co',co)
        me.update()
        swaps.append((obj,me))
    return swaps


def ladder_feet(g):
    m=g.m
    for px,py,sx,sy in END_BEARINGS:
        x=px+(.29-LADDER_SHIFT)*sx
        y=py+2.33*sy
        for d in (-1,1):
            # Bottom cleat, heel and upper grip.
            xx=x+d*.39
            g.box((xx,y,GROUND+.052),(.215,.246,.106),m.deep)
            g.box((xx,y-sy*.135,GROUND+.24),(.094,.29,.075),m.frame)
            g.pipe((xx,y,LOW+.134),(xx,y,LOW+.681),.074,m.grip)
        # Lightweight angle frame for the climber, back to the sole
        # plate at the lower end and hung from the main bearing girder.
        g.box((x,y-sy*.252,LOW-.707),(1.186,.144,.15),m.frame)
        g.box((x+sx*.50,y-sy*.18,LOW-.727),(.258,.483,.153),m.deep)
        for d in (-1,1):
            xx=x+.389*d
            g.box((xx,y-sy*.128,LOW-.707),(.108,.303,.158),m.frame)
            g.member((xx,y-sy*.252,LOW-.707),(xx,py+1.75*sy,LOW-.09),.136,m.frame,.14)
        # Safety hoops and outboard uprights below the platform. The upper
        # end on the landing side is open.
        z0,z1=GROUND+2.49,LOW-.774
        for a in np.linspace(0,pi,5):
            xx=x+cos(a)*.434
            yy=y+sy*(.15+sin(a)*.553)
            g.member((xx,yy,z0),(xx,yy,z1),.042,m.frame,.042)
        for z in np.linspace(z0,z1,4):
            points=[(x+.392,y,z)]+[(x+cos(a)*.434,y+sy*(.15+sin(a)*.553),z)
                                    for a in np.linspace(0,pi,9)]+[(x-.392,y,z)]
            for a,b in zip(points,points[1:]):
                g.member(a,b,.034,m.zinc,.063)
    g.flush('Bearing ladders')


def riser_sweeps(root):
    """Retain all couplings. Fair the two bends on each exposed header."""
    swaps=[]
    for obj in root.children:
        if not obj.name.startswith('BASE_P.M.Outboard riser') or obj.location.x!=0: continue
        old=obj.data.splines[0]
        if old.points[0].co.x<0: continue
        a,b,c,d,e,f=[Vector(p.co[:3]) for p in old.points]
        new=[a]
        for u,v,incoming in ((b,c,Vector((0,0,1))),(d,e,Vector((0,-1,0)))):
            center=u+(v-u)-incoming*(v-u).dot(incoming)
            for i in range(9):
                t=pi*i/16
                new.append(center+(u-center)*cos(t)+(v-center)*sin(t))
        new.append(f)
        me=obj.data.copy()
        me.name=PREFIX+'Header sweep'
        sp=me.splines[0]
        sp.points.add(len(new)-len(old.points))
        sp.points.foreach_set('co',[v for p in new for v in (*p,1.)])
        swaps.append((obj,me))
    return swaps


def pipe_rack(g):
    """East feed. The existing triangular knees carry a rack and pipe shoes.
    Include a short, newer length of lagging above a tarnished joint.
    """
    m=g.m
    for y in HEADER_SUPPORTS:
        g.box((EAST+.003,y,HIGH-3.177),(.362,.413,2.32),m.deep)
        g.box((EAST+.017,y,HIGH-1.303),(.399,.314,2.083),m.frame)
        for v in (HIGH-.414,HIGH-2.047,HIGH-3.983):
            for sign in (-1,1):
                g.pipe((EAST+.102,y+sign*.107,v),(EAST+.223,y+sign*.107,v),.096,m.zinc,6)
        g.box((EAST+1.75,y,HIGH-2.163),(1.406,.217,.124),m.frame)
        # Two channels behind the rack under the load, with slotted
        # clamps between the pipes. Wall end of each bracket is bolted.
        for di in (.409,1.01,1.43,1.857,2.24):
            x=EAST+di
            # The four header centre-lines stair downwards across X.
            ht=HIGH-.38-max(0.,(di-.55)*1.07)
            g.box((x,y,(ht+HIGH-2.165)/2),(.055,.129,ht-HIGH+2.165),m.frame)
        g.member((EAST+.20,y,HIGH-.36),(EAST+.50,y,HIGH-.36),.119,m.zinc,.093)
    for j,r in enumerate(HEADER_RADII):
        x=EAST+.78+.42*j
        z=HIGH-.45-.45*j
        for y in HEADER_SUPPORTS:
            # Saddles above the horizontal cantilevers.
            g.box((x,y,z-r-.028),(.423,.197,.071),m.frame)
            g.pipe((x,y-.091,z),(x,y+.091,z),r*2+.05,m.frame,12)
            g.pipe((x,y-.05,z),(x,y+.05,z),r*2+.074,m.zinc,12)
            for side in (-1,1):
                xx=x+side*(r+.021)
                g.pipe((xx,y,z-r-.106),(xx,y,z+.022),.036,m.grip)
                g.pipe((xx,y,z-r-.12),(xx,y,z-r-.065),.061,m.deep,6)
        # Thin slip joints just after the turn and one longer sleeve
        # on the return. Stagger splices to allow access to the bolts.
        for u in (18.49+.186*j,22.84-.278*j):
            for delta,length,dr,metal in [(-.078,.139,.039,m.zinc),(-.021,.052,.068,m.ash)]:
                g.pipe((x,u+delta,z),(x,u+delta+length,z),2*r+dr,metal,12)
        for k in (0,1):
            h=GROUND+(3.07,10.78)[k]+(.09+.22*k)*j
            metal=m.frame if j%2 else m.zinc
            for offset,depth,dr,mat in [(-.142,.287,.054,metal),(-.05,.098,.111,m.deep),
                                         (-.092,.04,.137,metal),(.049,.04,.137,metal)]:
                g.pipe((x,HEADER_Y,h+offset),(x,HEADER_Y,h+offset+depth),2*r+dr,mat,12)
            for n in range(6):
                theta=tau*(n+.5)/6
                a,b=x+(r+.046)*cos(theta), HEADER_Y+(r+.046)*sin(theta)
                g.pipe((a,b,h-.107),(a,b,h+.121),.042,m.grip,6)
        if j==2:
            g.pipe((x,HEADER_Y,GROUND+10.96),(x,HEADER_Y,GROUND+11.39),2*r+.044,m.lag,12)
        # Uplift anchors above the hardstand, discharge lines inactive.
        g.box((x,HEADER_Y,GROUND+.127),(.407,.559,.257),m.frame)
        g.pipe((x,HEADER_Y,GROUND+.125),(x,HEADER_Y,GROUND+.435),r*2+.077,m.deep,12)
        for h in (.298,.467):
            g.pipe((x,HEADER_Y,GROUND+h-.051),(x,HEADER_Y,GROUND+h+.051),2*r+.109,m.zinc,12)
    # The vertical bundle is held off the wall on two tie frames.
    for k,z in enumerate((GROUND+5.8,GROUND+9.948)):
        for y in (HEADER_Y-.246,HEADER_Y+.246):
            g.box((EAST+1.404,y,z),(1.814,.081,.147),m.deep)
            for x in (EAST+.537,EAST+2.267):
                g.box((x,y,z),(.095,.096,.229),m.zinc)
        for j in range(5):
            x=EAST+.551+.428*j
            g.pipe((x,HEADER_Y-.31,z),(x,HEADER_Y+.308,z),.057,m.zinc)
        if k:
            for y in (HEADER_Y-.246,HEADER_Y+.246):
                g.box((EAST+.273,y,z),(.565,.11,.147),m.frame)
                g.member((EAST+.53,y,z),(EAST-.151,y,z-.789),.093,m.frame,.133)
    g.flush('East rack')


def deck_crossing(g,side):
    """Step over the feed pipes just inside the stair head."""
    m=g.m
    y=1.042
    r=side
    top=HIGH+.874
    a,b=EAST-2.516,EAST-.281
    width=1.006
    g.box((r*(a+b)*.5,y,top-.081),(b-a,width,.151),m.frame)
    for i in range(17):
        x=a+.067+.13*i
        g.box((x*r,y,top-.002),(.113,width,.024),m.zinc)
    # Four risers up and four down. Pipe clips at y=0 stay clear.
    for j,sign in ((a,-1),(b,1)):
        for k in range(3):
            x=j+sign*.245*(k+.5)
            h=top-.2185*(k+1)
            g.box((r*x,y,h-.042),(.255,width,.08),m.frame)
            g.box((r*(x+.109*sign),y,h-.029),(.049,width,.067),m.grip)
        for v in (-1,1):
            yy=y+v*width/2
            g.member((r*j,yy,top-.108),(r*(j+sign*.75),yy,HIGH+.115),.077,m.deep,.167)
            g.box((r*(j+.028*sign),yy,HIGH+.422),(.087,.11,.85),m.frame)
            for offset,h in ((.052,top),(.704,HIGH+.21)):
                x=r*(j+sign*offset)
                g.pipe((x,yy,h-.206),(x,yy,h+1.),.047,m.zinc)
                g.pipe((x,yy,h-.127),(x,yy,h+.012),.089,m.deep)
            for height in (.508,.976):
                g.pipe((r*(j+.06*sign),yy,top+height),
                       (r*(j+.727*sign),yy,HIGH+.21+height),.049,m.zinc)
    for v in (-1,1):
        yy=y+v*width/2
        for h,od,mat in ((.08,.105,m.frame),(.508,.044,m.frame),(.976,.05,m.zinc)):
            g.pipe((r*(a-.056),yy,top+h),(r*(b+.056),yy,top+h),od,mat)
        g.pipe((r*(a+b)/2,yy,top-.135),(r*(a+b)/2,yy,top+1),.055,m.frame)
    g.flush('Step over '+('east' if side>0 else 'west'))


def junctions(g):
    m=g.m
    for j,(side,bay,drop) in enumerate(JUNCTIONS):
        u=station(side,bay)
        h=HIGH-drop
        def P(t,out,z): return facade(side,u+t,out,z)
        g.wall(side,u,.044,h+.102,.711,.095,.852,m.deep)
        g.wall(side,u,.104,h+.095,.642,.06,.708,m.frame)
        g.wall(side,u,.133,h+.072,.551,.026,.576,m.deep)
        g.wall(side,u,.152,h+.063,.512,.016,.527,m.frame if j else m.ash)
        g.wall(side,u,.092,h+.562,.736,.159,.058,m.zinc)
        # One of the jackets has been spliced in two lengths.
        for a in (-1,1):
            t=.151*a
            g.pipe(P(t,.091,h+.532),P(t,.091,HIGH-.088),.089,m.zinc,10)
            sleeve=h+(.857 if j else 1.37)+.083*a
            g.pipe(P(t,.091,h+.662),P(t,.091,sleeve),.141,m.lag if not j or a==1 else m.patched,10)
            for b in (h+.647,sleeve):
                g.pipe(P(t,.091,b),P(t,.091,b+.074),.152,m.frame,10)
            for dh in (-.123,.234):
                g.wall(side,u+a*.279,.137,h+dh,.084,.051,.073,m.zinc)
        for z in (HIGH-.357,HIGH-.806):
            g.wall(side,u,.031,z,.556,.067,.093,m.frame)
            g.wall(side,u,.144,z,.487,.039,.054,m.deep)
        # A small piggyback box hangs to one side. Unlit, closed.
        if j==0:
            g.wall(side,u+.572,.048,HIGH-.812,.397,.102,.381,m.deep)
            g.wall(side,u+.572,.109,HIGH-.808,.359,.056,.343,m.frame)
            g.pipe(P(.572,.076,HIGH-.68),P(.572,.076,HIGH-.14),.053,m.zinc)
            g.pipe(P(.572,.086,HIGH-.999),P(.572,.086,HIGH-1.136),.088,m.grip)
    g.flush('Wall drops')


def perimeter(g):
    """Heel angles, interrupted curb, bedding flange and local wet edge."""
    m=g.m
    rng=random.Random(SEED+2)
    for side,n,step in (('S',S_RIB,S_STEP),('E',E_RIB,E_STEP)):
        # End channel is centred on the south datum and projects 106 mm
        # past it. The long east channel is flush with its outer flanges.
        edge=SKIN+(.106 if side=='S' else 0.)
        for i in range(n):
            u=station(side,i+.5)
            # Folded lip and the exposed edge of the bearing flange.
            # Stop at the web and let the structural joint break the light.
            wet=any(f==side and first<=i<last for f,first,last in WET_EDGES)
            g.wall(side,u,.078,HIGH-.183,step-.087,.164,.052,m.deep)
            g.wall(side,u,edge-.046,HIGH-.189,step-.229,.094,.054,m.wet if wet else m.frame)
            g.wall(side,u,.077,LOW+.173,step-.072,.152,.044,m.frame)
            # Lapped spans and clips for the rim, brighter on the worn ends.
            facing=m.rim if rng.random()<.66 else m.frame
            g.wall(side,u,edge,HIGH-.080,step-.018,.007,.14,facing)
            if i%3!=1:
                g.wall(side,u+.32*step,edge+.004,HIGH-.113,.192,.028,.187,m.frame)
                g.wall(side,u+.32*step,edge+.008,HIGH-.079,.152,.034,.067,m.zinc)
            # Downstand gussets at the heavy stations are local to a tee.
            if i not in (1,4,7,12,15,18): continue
            uu=station(side,i)
            for sign in (-1,1):
                p=facade(side,uu+sign*.049,.071,LOW+.503)
                q=facade(side,uu+sign*.359,.071,LOW+.174)
                g.member(p,q,.114,m.frame,.055)
        # Seams interrupt the wetness. Vary zinc and primer along the
        # sill in short, grouped scrapes instead of one continuous line.
        for f,start,end in WET_EDGES:
            if f!=side: continue
            for j in range(3):
                u=station(side,rng.uniform(start+.15,end-.2))
                g.wall(side,u,edge+.003,LOW+.112,rng.uniform(.169,.678),
                       .015,.065,m.grip if j else m.prime)
    # The meeting of SIDES 1 and 4 has a cover angle, scuffed low down
    # beside the landing. Stays well behind the two original numeral faces.
    for face,q in (('S',EAST-.068),('E',SOUTH+.068)):
        g.wall(face,q,.155,(LOW+HIGH)*.5,.133,.042,DEPTH-.303,m.deep)
        for z in (LOW+.387,LOW+3.367,HIGH-.49):
            g.wall(face,q,.175,z,.139,.018,.234,m.rim)
    g.flush('Curb and sole')


def head_clips(g):
    """Fishplates where the outer X bracing lands, stair feet and grating."""
    m=g.m
    for side in CAGES:
        x=CAGE_CX*side
        for i in range(1,FLIGHTS+1):
            h=GROUND+i*RISE
            outer=x+1.39*side
            for end in (-1,1):
                y=end*(CAGE_DY-.13)
                z=h-.117 if i==FLIGHTS else h
                g.box((outer+.069*side,y,z),(.031,.467,.395),m.frame)
                g.box((outer+.069*side,y-end*.228,z),(.037,.14,.186),m.deep)
                for v in (-.108,.108):
                    for w in (-.113,.113):
                        g.pipe((outer+.072*side,y+v,z+w),
                               (outer+.116*side,y+v,z+w),.079,m.zinc,6)
            g.box((outer+.061*side,0,h-.5*RISE),(.029,.372,.247),m.frame)
            for y in (-.128,.128):
                g.pipe((outer+.067*side,y,h-.5*RISE),(outer+.102*side,y,h-.5*RISE),.09,m.zinc,6)
        for xx in (x-1.39,x+1.39):
            for yy in (-CAGE_DY,CAGE_DY):
                g.box((xx,yy,GROUND+.043),(.453,.453,.088),m.deep)
                for dx in (-.157,.157):
                    for dy in (-.157,.157):
                        g.pipe((xx+dx,yy+dy,GROUND+.277),(xx+dx,yy+dy,GROUND+.352),.094,m.zinc,6)
        # End connection and footing for the lowest flight.
        p=x+side*LANE_CENTRE
        g.box((p,-LAND_IN+.061,GROUND+.051),(1.166,.274,.102),m.deep)
        for dx in (-LANE_HALF,LANE_HALF):
            g.box((p+dx,-LAND_IN+.06,GROUND+.106),(.179,.235,.118),m.frame)
    g.flush('Gallery joints')


def piece_tones(mat,lo,hi):
    """Small differences between batches of steel on the same mesh."""
    nt=mat.node_tree
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    color=bs.inputs['Base Color']
    src=color.links[0].from_socket if color.is_linked else None
    g=nt.nodes.new('ShaderNodeNewGeometry')
    g.location=(-765,950)
    tint=nt.nodes.new('ShaderNodeMixRGB')
    tint.location=(-502,824)
    link(g.outputs['Random Per Island'],tint.inputs[0])
    tint.inputs[1].default_value=(*lo,1.)
    tint.inputs[2].default_value=(*hi,1.)
    n=nt.nodes.new('ShaderNodeMixRGB')
    n.location=(-233,698)
    n.blend_type='MULTIPLY'
    n.inputs[0].default_value=1.
    link(tint.outputs[0],n.inputs[2])
    if src: link(src,n.inputs[1])
    else: n.inputs[1].default_value=color.default_value[:]
    link(n.outputs[0],color)


def rolled_edges(g):
    """Round the two exposed arrises on each exterior tee only. Use the
    actual section so the glancing light turns the corner with the steel.
    """
    import bmesh
    cap=base.root('BASE_P.M.Shell.Steel web')
    me=cap.data.copy()
    me.name=PREFIX+'Rolled tee edges'
    me.materials.append(g.m.rim)
    bm=bmesh.new()
    bm.from_mesh(me)
    edges=[]
    for e in bm.edges:
        a,b=(v.co for v in e.verts)
        if abs(a.z-b.z)<DEPTH-.27: continue
        if abs(a.x-EAST)<.001 or abs(a.y-SOUTH)<.001:
            edges.append(e)
    bmesh.ops.bevel(bm,geom=edges,offset=.023,segments=2,affect='EDGES',
                    material=len(me.materials)-1)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()
    return cap,me


def rail_paint(g):
    """Quiet value changes between adjacent sections of old steel."""
    for mat in (g.m.zinc,g.m.frame,g.m.deep,g.m.rim,g.m.grip):
        piece_tones(mat,(.798,.747,.691),(1.187,1.193,1.22))
    cap=next(o for o in g.parent.children if o.name=='BASE_P.M.Shell.Steel web')
    mat=cap.data.materials[0].copy()
    mat.name=PREFIX+'Outer flanges'
    piece_tones(mat,(.69,.63,.59),(2.07,2.16,2.15))
    return cap,mat


def stain_lines():
    rng=random.Random(SEED+1)
    return {i:GROUND+(LOW-GROUND)*rng.uniform(.298,.367) for i in SUPPORT_STAINS}


def support_finish(root):
    """Dirty wash below the lower collars with an irregular damp edge.
    Use the shared cylinder faces themselves. Nothing wraps the leg.
    """
    ob=next(o for o in root.children if o.name=='BASE_P.M.Pedestal.Weathered siding')
    me=ob.data.copy()
    me.name=PREFIX+'Jacks'
    mat=me.materials[0].copy()
    mat.name=PREFIX+'Bearing paint'
    me.materials.append(mat)
    levels=stain_lines()
    attr=me.attributes.new('LAUNCH_oil_line','FLOAT','FACE')
    for poly in me.polygons:
        if len(poly.vertices)!=4: continue
        z=[me.vertices[i].co.z for i in poly.vertices]
        if max(z)-min(z)<5.1: continue
        for i,(x,y) in enumerate(base.PEDESTALS):
            q=poly.center
            if (q.x-x)**2+(q.y-y)**2>.751**2: continue
            poly.use_smooth=True
            if i in levels:
                attr.data[poly.index].value=levels[i]
                poly.material_index=len(me.materials)-1
            break
    me.update()
    nt=mat.node_tree
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    uv=next(n for n in nt.nodes if n.type=='TEX_COORD')
    def n(kind,loc):
        q=nt.nodes.new('ShaderNode'+kind)
        q.location=loc
        return q
    line=n('Attribute',(-1480,1160))
    line.attribute_name=attr.name
    split=n('SeparateXYZ',(-1480,1350))
    link(uv.outputs['Object'],split.inputs[0])
    sub=n('Math',(-1230,1233))
    sub.operation='SUBTRACT'
    link(split.outputs['Z'],sub.inputs[0])
    link(line.outputs['Fac'],sub.inputs[1])
    noise=n('TexNoise',(-1280,1017))
    noise.inputs['Scale'].default_value=3.4
    noise.inputs['Detail'].default_value=5.
    noise.inputs['Roughness'].default_value=.69
    link(uv.outputs['Object'],noise.inputs['Vector'])
    smear=n('Math',(-1000,1145))
    smear.operation='MULTIPLY_ADD'
    link(noise.outputs[0],smear.inputs[0])
    smear.inputs[1].default_value=1.176
    link(sub.outputs[0],smear.inputs[2])
    ramp=n('ValToRGB',(-750,1174))
    link(smear.outputs[0],ramp.inputs[0])
    cr=ramp.color_ramp
    cr.elements[0].color=(.75,.644,.52,1)
    cr.elements[1].color=(1.,1.,1.,1.)
    for pos,col in ((.32,(.697,.60,.511)),(.526,(.41,.329,.228)),(.72,(.826,.802,.734))):
        cr.elements.new(pos).color=(*col,1)
    mix=n('MixRGB',(-392,928))
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=1.
    link(bs.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    link(ramp.outputs[0],mix.inputs[2])
    link(mix.outputs[0],bs.inputs['Base Color'])
    return ob,me



def unit_backplates(g):
    """On the rear of the shared south-facing bank of instrument hoods,
    cable glands, hinged shields and straps. Keep the lenses unpowered.
    """
    m=g.m
    for side in CAGES:
        for j in range(2):
            x=side*(EAST-5.12-1.82*j)
            y=SOUTH+.37
            z=HIGH+1.40
            # The cover on the inner unit has a field-fitted hinge and
            # a retainer band. Stop the band short of the shade.
            metal=m.repair if j else m.zinc
            g.box((x,y-.329,z-.011),(.373,.032,.329),metal)
            g.box((x,y-.221,z-.192),(.477,.26,.062),m.frame)
            g.pipe((x-.18,y-.357,z+.116),(x+.18,y-.357,z+.116),.062,m.grip)
            g.pipe((x,y-.416,z-.039),(x,y-.331,z-.039),.136,m.deep,10)
            g.pipe((x,y-.436,z-.039),(x,y-.404,z-.039),.104,m.zinc,6)
            g.box((x,y+.262,z+.215),(.454,.267,.043),m.lag)
            if j:
                g.box((x,y+.087,z),(.466,.056,.431),m.zinc)
                g.box((x,y+.066,z-.208),(.526,.186,.078),m.frame)
            else:
                g.pipe((x,y,z-.437),(x,y,z-.275),.213,m.frame,10)
            # Paired ears of the tilt pivot below each white housing.
            for d in (-1,1):
                g.box((x+d*.167,y,z-.23),(.054,.249,.14),m.deep)
                g.pipe((x+d*.182,y,z-.237),(x+d*.247,y,z-.237),.113,m.bare,8)
    g.flush('Instrument backs')


def corner_angle(g):
    """A folded return at the SE arris separating the side legends.
    Scuffing is confined to the sill and the handling plates.
    """
    m=g.m
    for a,b,metal in ((LOW+.24,LOW+3.09,m.repair),(LOW+3.109,HIGH-.194,m.zinc)):
        g.wall('E',SOUTH+.130,SKIN+.013,(a+b)*.5,.248,.028,b-a,metal)
        g.wall('S',EAST-.086,SKIN+.007,(a+b)*.5,.211,.021,b-a,m.deep)
    for h in (LOW+.56,LOW+2.99,LOW+3.22,LOW+4.26,HIGH-.503):
        g.pipe((EAST+.021,SOUTH+.132,h),(EAST+.062,SOUTH+.132,h),.087,m.frame,6)
    g.flush('Corner return')


def header_cuffs(g):
    """Penetrations at the wall and the short replaced sections of wrap."""
    m=g.m
    y=HEADER_TURN
    for j,r in enumerate(HEADER_RADII):
        x=EAST+.78+.42*j
        z=HIGH-.45-.45*j
        # Four different seated diameters on a common welded doubler.
        g.pipe((EAST-.095,y,z),(EAST+.111,y,z),2*r+.115,m.frame,12)
        g.pipe((EAST+.111,y,z),(EAST+.173,y,z),2*r+.079,m.zinc,12)
        g.pipe((EAST+.17,y,z),(EAST+.215,y,z),2*r+.053,m.deep,12)
        if j==0:
            a=20.48
            g.pipe((x,a,z),(x,a+.803,z),2*r+.015,m.lag,16)
            for y0 in (a,a+.803):
                g.pipe((x,y0,z),(x,y0+.056,z),2*r+.032,m.zinc,16)
        if j==2:
            a=21.09
            g.pipe((x,a,z),(x,a+.42,z),2*r+.063,m.zinc,12)
            g.pipe((x,a+.31,z),(x,a+.41,z),2*r+.113,m.deep,12)
            # Short sensing stub on the upper shoulder of the sheath.
            g.pipe((x,a+.157,z+.112),(x+.109,a+.157,z+.248),.102,m.deep,10)
            g.pipe((x+.094,a+.157,z+.232),(x+.136,a+.157,z+.284),.146,m.grip,6)
    g.box((EAST-.126,y,HIGH-1.14),(.106,.588,1.904),m.deep)
    g.flush('Header cuffs')


def shield_paint(source, name, bottom, length, low, high):
    """Dry clean enamel above a weathered edge. Local z follows each
    reusable cover. Preserve the packed finish and its fine scratches.
    """
    mat=source.copy()
    mat.name=PREFIX+name
    tree=mat.node_tree
    link=tree.links.new
    p=tree.nodes.get('Principled BSDF')
    uv=next(n for n in tree.nodes if n.type=='TEX_COORD')
    def new(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    z=new('SeparateXYZ',-1250,1190)
    link(uv.outputs['Object'],z.inputs[0])
    grime=new('TexNoise',-1240,930)
    grime.inputs['Scale'].default_value=4.7
    grime.inputs['Detail'].default_value=4.
    link(uv.outputs['Object'],grime.inputs[0])
    offset=new('Math',-997,1210)
    offset.operation='MULTIPLY_ADD'
    offset.inputs[1].default_value=.53*length
    link(grime.outputs['Fac'],offset.inputs[0])
    link(z.outputs['Z'],offset.inputs[2])
    grad=new('MapRange',-758,1230)
    grad.interpolation_type='SMOOTHSTEP'
    grad.inputs[1].default_value=bottom+.265*length
    grad.inputs[2].default_value=bottom+1.265*length
    link(offset.outputs[0],grad.inputs[0])
    color=new('MixRGB',-546,1068)
    color.inputs[1].default_value=(*low,1.)
    color.inputs[2].default_value=(*high,1.)
    link(grad.outputs[0],color.inputs[0])
    tint=new('MixRGB',-291,884)
    tint.blend_type='MULTIPLY'
    tint.inputs[0].default_value=1.
    link(p.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
    link(color.outputs[0],tint.inputs[2])
    link(tint.outputs[0],p.inputs['Base Color'])
    return mat


def mast_hardware(g):
    """Stationary heel angles, shaft seats and folded outboard seams on
    the shared tail mast bonnets. The open throat faces the carrier.
    """
    m=g.m
    for j in range(len(base.TAILS)):
        hood=g.parent['Visor'+str(j+1)].parent
        steel=Batch(g.k,hood,m)
        for sign in (-1,1):
            y=.602*sign
            steel.box((.098,y,-.679),(1.409,.18,.079),m.frame)
            steel.box((.091,.637*sign,-.588),(1.342,.034,.114),m.zinc)
            for i in range(MAST_RIVETS):
                x=-.498+i*.293
                steel.pipe((x,.644*sign,-.589),(x,.677*sign,-.589),.048,m.grip,6)
            # Fixed race behind the existing rotating cheek. Stay clear
            # of its edge at y=.6385 and of the crown above radius .832.
            steel.pipe((0,.631*sign,0),(0,.637*sign,0),.331,m.deep,24)
            # The crown terminates behind the visor's trailing edge.
            # Its fold and the side fasteners are only on the fixed arc.
            def arc(a,r,depth):
                t=math.radians(a)
                return (r*sin(t),depth*sign,r*cos(t))
            angles=np.linspace(*MAST_SEAM,17)
            for a,b in zip(angles,angles[1:]):
                steel.pipe(arc(a,.827,.623),arc(b,.827,.623),.049,m.zinc)
            for a in angles[1::3]:
                steel.pipe(arc(a,.762,.627),arc(a,.762,.656),.041,m.grip,6)
        steel.flush('Bonnet '+s.ML_TSM_NAMES[j])
    # Leave the clean visor, lettering and white ceramic at the top
    # independent of the service wear on the fixed white side plates.
    mast=[]
    apron=[]
    for obj in g.parent.children_recursive:
        if obj.name.startswith('BASE_P.M.Hood wall'):
            mast.append(obj)
        elif obj.name.startswith(('BASE_P.M.Shield cheek','BASE_P.M.Heat hood')):
            apron.append(obj)
    src=mast[0].data.materials[0]
    sides=shield_paint(src,'Hood side enamel',-.673,1.09,
                       (.42,.381,.331),(.917,.908,.896))
    fronts=shield_paint(src,'Cover enamel',1.74,2.02,
                        (.36,.322,.29),(.778,.763,.732))
    return [(o,sides) for o in mast]+[(o,fronts) for o in apron]


def build():
    """Dress the single ML1 in base, preserving its rig and datums."""
    k=s._Kit('LAUNCH_ML')
    k.collection=base.collection('LAUNCH')
    root=base.root(base.ML)
    g=Batch(k,root,tint(k))

    # Fixed exterior envelope.
    surface_details(g)
    perimeter(g)
    junctions(g)
    corner_angle(g)

    # Access hardware and the outboard pipes.
    head_clips(g)
    swaps=gallery_landings(root)+clearance_copies(root)
    ladder_feet(g)
    swaps.extend(riser_sweeps(root))
    pipe_rack(g)
    header_cuffs(g)
    for side in CAGES:
        stair_flights(g,side)
        ladder_cages(g,side)
        deck_crossing(g,side)
    door_sets(g)
    corner_services(g)

    # Bearings and cameras.
    bearings(g)
    bearing_heads(g)
    maintenance_stands(g)
    unit_backplates(g)
    instrument_leads(g)

    swaps.append(support_finish(root))
    swaps.append(rolled_edges(g))
    finishes=walls(root)+[rail_paint(g)]+mast_hardware(g)
    # Keep every shared object, its name, parent and animation. Object
    # material slots prevent edits propagating to linked mesh users.
    for obj,me in swaps:
        obj.data=me
    for obj,mat in finishes:
        slot=obj.material_slots[0]
        slot.link='OBJECT'
        slot.material=mat
