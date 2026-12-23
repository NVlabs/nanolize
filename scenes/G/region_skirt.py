"""LM-5, powered descent.  See CONTRACT.md for stage axes and global keys.
The shared assembly is the dimensional master.  All adjustments are local to
its Descent subtree.  No sources of light here, including in the throat.
"""
import bpy
from math import pi, tau, atan2, hypot, exp, cos, sin, sqrt, tan, radians
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
from random import Random
import base, shared

PREFIX = 'SKIRT_LM'
SEED = 104285
LEGS = ('Front','Left','Aft','Right')
BAYS = 8
LIP = base.BELL[2] - base.DPS[2]
R = base.LM_BELL_D / 2
CLAMP_PHI = radians(201)
CLAMP_TIME = base.PDI
LEAF_ANGLE = .116
MARGIN_U, MARGIN_V = 28, 14
DECK = base.LM_DECK_Z - 1.65
AP = 2.06
HW = AP * tan(pi / 8)

# The free edges have to survive the nearly edge-on view in S1.
BELL_N = 208
SKIRT_PROFILE = ((0, R, -.186), (.23,.707,-.189), (.52,.648,-.225),
                 (.88,.553,-.327), (1.19,.420,-.547))

# Blanket construction. Use a handful of long, intersecting knife creases
# per sheet. The short ones spring out from a hem or pressure point.
FLOOR_PATCHES = {0:4, 2:7, 3:16, 4:12, 5:5, 6:21, 7:11}
FLOOR_U = 28
FLOOR_V = 32
HALO_N = 192
RADIAL_SNAGS = (0,3,5,6)

# Deployed gear, in positive Z rotations from the ladder in the shared local frames.
FOOT = Vector((0,-base.LM_PAD_R,.10))
HINGE = Vector(base.HINGE)
L = (HINGE-FOOT).length
KNEE_X, KNEE_Y, KNEE_Z = 1.1195, -2.996, 1.19
AMBER_ARC = (1.62,1.69,1.88,2.037)
SPLICES = {1:4,2:3,3:6}
SLEEVE_N = 54
STRAP_N = 40
JACKET_ROWS = 109
LAP_DIVISIONS = 32
SLEEVE_DARTS = 21

# Thicknesses here include standoff from the tube, not just the film.
TRUSS_N = 24
X = Vector((1,0,0))
Y = Vector((0,1,0))
Z = Vector((0,0,1))

# Shallow covered dishes. The engine-facing (+Y) portion has a different
# facing. Cut the seam off the diameter a little differently on each pad.
PAD_SPLIT = ((.031,.12),(-.032,-.061),(.012,.048),(.052,-.135))
PAD_N = 216                      # stations in shared.eagle's crimp
PAD_LIMIT = base.LM_PAD_D*.5
PROBE_LENGTH = base.LM_PROBE
PROBE_TUCK = (2,3)
LADDER_RUNGS = 9

# Walls of the eight closed bays. The diagonal equipment doors are black.
SIDE_N = (43,34)
EAR_DENTS = ((-.395,1.981),(.439,2.327))
NICKEL_FOLDS = (6,9,12,15,17,19)

GUARD_N = 27
GUARD_V = 49
GUARD_AMP = (.011,.006,.007,.013)


# Hand-off map
# · Use the shared part names below. Prefix and collection come from package().
# · Use real-scale stock. Skin rows are arrays of 3D points in parent space.
# · Only the engine, its clip and the folded seal move, on G time.
# · Change the layout of the foil with SEED. The original LM hardware,
#   laid out by shared.eagle(), stays in the same place across scenes.


def obj(name):
    return bpy.data.objects[PREFIX+'.'+name]


def mat(name):
    return bpy.data.materials[PREFIX+'.'+name]


def steer(pivot):
    pivot.location = base.DPS
    for g in range(base.PDI-1,base.FRAMES['S1']+1):
        pivot.rotation_euler = base.dps_rotation(g)
        pivot.keyframe_insert('rotation_euler', frame=g)
    base._linear(pivot)


def items(parent, stem):
    name = PREFIX+'.'+stem
    return [o for o in parent.children if o.name==name
            or o.name.startswith(name+'.')]


def replace(ob, verts, faces, material=None, smooth=True):
    """Keep the shared objects, including names and parenting, in their final poses."""
    old = ob.data
    m = material or ob.active_material
    geo = bpy.data.meshes.new(ob.name+'.skin')
    geo.from_pydata(verts,[],faces)
    geo.materials.append(m)
    if smooth:
        geo.polygons.foreach_set('use_smooth',[True]*len(faces))
    geo.update()
    ob.data=geo
    if not old.users:
        bpy.data.meshes.remove(old)
    return ob


def faces_for(n,m,closed=False):
    return [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
            for j in range(m-1) for i in range(n if closed else n-1)]


def skin(k,parent,name,rows,material,closed=False,renew=None,smooth=True):
    f=faces_for(len(rows[0]),len(rows),closed)
    v=[p for row in rows for p in row]
    if renew is not None:
        return replace(renew,v,f,material,smooth)
    return k.mesh(name,v,f,material,parent,smooth=smooth)


def lathe(k,parent,name,profile,material,n=BELL_N,renew=None):
    rings=[[(r*cos(tau*i/n),r*sin(tau*i/n),z) for i in range(n)] for r,z in profile]
    return skin(k,parent,name,rings,material,True,renew=renew)


def planes(ob,amount=.42):
    # Let a soft crease and its flat side reflect differently. The strongest
    # folds keep flat facets. Normal blending stops the fine mesh sparkling.
    mesh = ob.data
    vn=[v.normal.copy() for v in mesh.vertices]
    mesh.normals_split_custom_set([vn[j].lerp(f.normal,amount).normalized()
                                   for f in mesh.polygons for j in f.vertices])
    return ob


def tune_film(k):
    """Gold is aluminized polymer. The silver return is behind tinted film.
    The seed's photographed microfolds are retained at lower amplitude here.
    A second specular lobe is the clear outer film, strongest at grazing.
    """
    for name,foil,fold,grain,gloss,coat in [
            ('Kapton thin',.004,.0012,.00047,.208,.13),
            ('Kapton 2mil',.0019,.00082,.00029,.157,.27),
            ('Kapton 5mil',.0013,.00072,.00021,.194,.22),
            ('Nickel blanket',.0023,.00087,.00035,.236,.04),
            ('Black blanket',.00081,.00064,.00039,.55,.0)]:
        m=mat(name)
        nt=m.node_tree
        bs=nt.nodes['Principled BSDF']
        bs.inputs['Coat Weight'].default_value=coat
        bs.inputs['Coat Roughness'].default_value=.21
        for node in nt.nodes:
            if node.type=='BUMP':
                a=node.inputs['Height'].links[0].from_node.type
                node.inputs['Distance'].default_value={'TEX_IMAGE':foil,
                                'TEX_VORONOI':fold,'TEX_NOISE':grain}[a]
            elif node.type=='MAP_RANGE':
                node.inputs[3].default_value=gloss-.104
                node.inputs[4].default_value=gloss+.108
        if name=="Black blanket":
            bs.inputs["Specular IOR Level"].default_value=.335
        if name!='Black blanket':
            bump=bs.inputs['Normal'].links[0].from_socket
            nt.links.new(bump,bs.inputs['Coat Normal'])
    # Use the existing tape at overlaps. It is appreciably smoother than
    # the blanket even where its edge has been rubbed down over the folds.
    k.tie = k.mat('Annealed tie', 'ACB1AE', .87,.28,noise=21,bump=.00006)
    k.polish = k.mat('Polished edge','F1F2EC',.97,.13,noise=28,bump=.00005)
    k.flats = k.mat('Washer oxide','83837A',.73,.48,noise=42,bump=.00019)
    k.oxide = k.mat('Lock oxide','655E50',.59,.54,noise=59,bump=.00029)
    nt=k.oxide.node_tree
    n=next(node for node in nt.nodes if node.type=='TEX_NOISE')
    tint=nt.nodes.new('ShaderNodeValToRGB')
    tint.location=(-364,406)
    low,high=tint.color_ramp.elements
    low.position=.412
    low.color=shared._rgba('4F4B42')
    high.position=.529
    high.color=shared._rgba('989C9A')
    nt.links.new(n.outputs['Fac'],tint.inputs[0])
    nt.links.new(tint.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])
    k.amber = k.mat('Splice stock','CF7439',.9,.258,noise=34,bump=.00033)
    k.knife = k.mat('Fold back','E7DCC3',.86,.219,noise=30,bump=.00027)
    k.seal = k.mat('Heat barrier','333139',.16,.559,noise=57,bump=.00029)


def cut_stock(k):
    """Cut rolls of related films, keeping shared's metre-scale crinkle map.
    A doubled edge darkens the aluminium return. Stretched film lying
    over the frame has considerably less fine relief than an open fold.
    """
    def stock(src,name,tone,rough,relief,metal):
        m=src.copy()
        m.name=PREFIX+'.'+name
        m.diffuse_color=shared._rgba(tone)
        m.roughness=rough
        m.metallic=metal
        for n in m.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED':
                n.inputs['Base Color'].default_value=m.diffuse_color
                n.inputs['Metallic'].default_value=metal
            elif n.type=='BUMP':
                n.inputs['Distance'].default_value*=relief
            elif n.type=='MAP_RANGE':
                n.inputs[3].default_value=rough-.091
                n.inputs[4].default_value=rough+.091
        return m
    k.yellow=stock(k.film,'Straw roll','D7A15A',.224,.69,.917)
    k.red=stock(k.deep,'Copper double turn','A15236',.227,1.28,.947)
    k.ochre=stock(k.deep,'Five mil cut','BF7647',.186,.72,.951)
    k.lap=stock(k.film,'Laydown tape','E6AB69',.179,.37,.895)
    k.white=stock(k.nickel,'Top nickel','DAE0E2',.195,.57,.956)
    k.grey=stock(k.nickel,'Folded shield','A9B1B4',.286,.73,.823)
    k.dark=stock(k.nickel,'Reinforced edges','646669',.376,.78,.753)
    k.border=stock(k.blanket,'Black overlap','312F32',.402,.84,.155)
    k.apron=stock(k.blanket,'Door cover','1E1E21',.597,1.22,.065)
    k.apron.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.18
    k.champagne=stock(k.gold,'Light gauge foot film','EAC180',.228,1.08,.954)
    k.heel=stock(k.gold,'Heel return','D19C57',.246,.74,.943)
    k.shadow=stock(k.nickel,'Doubled grey film','85858A',.245,.92,.903)
    k.shroud=(k.grey,k.white,k.nickel,k.grey,k.white,k.grey,k.white,k.nickel)
    k.outer=(k.ochre,k.deep,k.red,k.ochre,k.ochre,k.red,k.deep,k.ochre)


def wall(z):
    """Piecewise cubic Hermite through the measured section at the exit."""
    d=z-LIP
    for (h,r,v),(H,R2,V) in zip(SKIRT_PROFILE,SKIRT_PROFILE[1:]):
        if d <= H:
            t=(d-h)/(H-h)
            return r+(R2-r)*(3-2*t)*t*t + (H-h)*t*(1-t)*(v*(1-t)-V*t)
    return SKIRT_PROFILE[-1][1]


def spun_finish(m, swatches, stretch):
    """Spun section, with broad differences in the diffusion coating and
    fine drag marks in the gloss. Distance along the skirt from the roll.
    Keep the noise, the finish and the weld in the gimbal's local frame.
    """
    nt=m.node_tree
    n,link=nt.nodes,nt.links.new
    xyz=next(o for o in n if o.type=='TEX_COORD')
    noise=next(o for o in n if o.type=='TEX_NOISE')
    split=n.new('ShaderNodeSeparateXYZ')
    split.location=(-748,496)
    link(xyz.outputs['Object'],split.inputs[0])
    distance=n.new('ShaderNodeMath')
    distance.operation='SUBTRACT'
    distance.location=(-522,496)
    link(split.outputs['Z'],distance.inputs[0])
    distance.inputs[1].default_value=LIP
    tint=n.new('ShaderNodeValToRGB')
    tint.location=(-310,532)
    ramp=tint.color_ramp
    for j,(distance_m,c) in enumerate(swatches):
        e=ramp.elements[j] if j<2 else ramp.elements.new(distance_m)
        e.position=distance_m
        e.color=shared._rgba(c)
    link(distance.outputs[0],tint.inputs[0])
    link(tint.outputs[0],n['Principled BSDF'].inputs['Base Color'])
    draw=n.new('ShaderNodeVectorMath')
    draw.operation='MULTIPLY'
    draw.location=(-937,-282)
    link(xyz.outputs['Object'],draw.inputs[0])
    draw.inputs[1].default_value=stretch
    link(draw.outputs[0],noise.inputs[0])
    noise.inputs['Detail'].default_value=2.3
    return split


def lining(k):
    """A satin finish inside the extension, burnished at the exit.
    The returned light breaks up and softens toward the throat.
    """
    m=k.mat('Inner extension','444A54',.89,.27,noise=8,bump=.000063)
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    gloss=next(p for p in n if p.type=='MAP_RANGE')
    gloss.inputs[3].default_value=.12
    gloss.inputs[4].default_value=.385
    # The camera can only see into the flared extension, not up the bore.
    # A short burnished section beyond the lip returns the Moon. Deeper in,
    # keep the alloy dark enough to separate LIFE's axial wash from its edge.
    split=spun_finish(m,[(0.,'D0D7D8'),(.037,'A9B4BA'),(.119,'79858B'),
                         (.22,'535961'),(.239,'373C42'),(.36,'34383B'),
                         (.49,'4C5159'),(.57,'393C41'),(.84,'24262A')],
                       (3.3,3.3,.57))
    depth=n.new('ShaderNodeMapRange')
    depth.location=(-526,-406)
    depth.inputs[1].default_value=LIP+.009
    depth.inputs[2].default_value=LIP+.465
    depth.inputs[4].default_value=.106
    link(split.outputs['Z'],depth.inputs[0])
    add=n.new('ShaderNodeMath')
    add.operation='ADD'
    add.location=(-210,193)
    link(gloss.outputs[0],add.inputs[0])
    link(depth.outputs[0],add.inputs[1])
    link(add.outputs[0],n['Principled BSDF'].inputs['Roughness'])
    return m


def nozzle(k,pivot):
    # Smooth, cool aluminide. Leave the throat plate and its clearance alone
    # for LIFE's very faint gas. Small tangent changes describe a rolled lip.
    pale=k.mat('Diffusion aluminide','DCE4E6',.532,.26,noise=6,bump=.000033)
    spun_finish(pale,[(0.,'EEF1EE'),(.036,'C5CFD4'),(.081,'D6DFE4'),
                      (.212,'DCE4E6'),(.23,'C7D2D7'),(.245,'E0E8E8'),
                      (.519,'DDE2E1'),(.62,'C6CED6'),(.79,'A8ACB4'),
                      (.86,'BDBBB6')],(.76,.76,6.8))
    gloss=next(p for p in pale.node_tree.nodes if p.type=='MAP_RANGE')
    gloss.inputs[3].default_value=.155
    gloss.inputs[4].default_value=.354
    inside=lining(k)
    bead=k.mat('Turned edge','F3F4F1',.941,.107,noise=11,bump=.000034)
    zset=[LIP + 1.19*i/20 for i in range(21)]
    outer=[(wall(z),z) for z in zset]
    inner=[(r-.0045-.0095*((z-LIP)/1.19)**2,z) for r,z in reversed(outer)]
    inner[-1]=(.7403,LIP+.028)
    lathe(k,pivot,'',outer,pale,renew=obj('DPS outside'))
    lathe(k,pivot,'',inner,inside,renew=obj('DPS inside'))
    # The original throat disk at z +.04 remains the baffle for the gas.
    # Turn the inner extension onto the hidden half of the disk.
    lathe(k,pivot,'Throat ring',[(.435,.048),(.421,.047),(.407,.044),
                         (.403,.039),(.404,.033),(.421,.036),(.439,.036)],
          mat('Jet alloy'),n=120)
    # Folded lip. Keep the nominal 1.50 m exit, fold into a 20 mm rolled
    # edge with two small radii either side of a satin land.
    # A shallow reverse curve on the inside is visible to the core. The
    # opposite roll is polished where the sheet was spun over the rim.
    lip=[(.7403,.028),(.7419,.025),(.74215,.023),(.74210,.021),
         (.74160,.012),(.74089,.005),(.74083,.004),(.7412,.0027),
         (.743,.0012),(.7448,.0006),(.746,0),(.747,0),(.755,0),(.757,.0001),(.7592,.0009),
         (.7599,.003),(.7603,.005),(.76096,.011),(.76149,.017),(.7616,.0189),
         (.761,.0201),(.758,.0208),(.750,.021),(.7475,.022),
         (.746,.024),(.744,.029)]
    rolled=lathe(k,pivot,'',[(r,z+LIP) for r,z in lip],bead,renew=obj('DPS roll'))
    rolled.data.materials.append(k.mat('Satin land','E0E6E6',.62,.265,noise=31,bump=.000022))
    rolled.data.materials.append(k.snap)
    for face in rolled.data.polygons:
        band=face.index//BELL_N
        if band in (10,11,12):
            face.material_index=1
        elif band in (21,22,23):
            face.material_index=2
    # A single subtle circumferential welded join, and one longitudinal seam.
    weld=k.mat('Heat seam','B9C0C3',.56,.36,noise=27,bump=.00009)
    zw=LIP+.23
    join=k.mat('Lapped aluminide','858C8E',.848,.257,noise=29,bump=.00015)
    lathe(k,pivot,'Inner weld',[(r,z+zw)
                    for r,z in [(.703,.006),(.702,.0045),(.7004,.001),(.701,-.0025),
                                (.704,-.005)]],join)
    lathe(k,pivot,'',[(wall(zw+z)+b,zw+z)
                      for z,b in [(-.005,-.001),(-.003,.0013),(.001,.0027),
                                  (.003,.002),(.006,-.001)]],weld,
          renew=obj('DPS rim detail'))
    az=3.505
    rows=[]
    for z in zset[1:15]:
        rows.append([((wall(z)+d)*cos(az+a),(wall(z)+d)*sin(az+a),z)
                     for a,d in ((-.006,-.0003),(-.002,.0007),(.002,.00082),(.006,-.0003))])
    skin(k,pivot,'Long weld',rows,weld)
    # Axial seam behind the rolled lip.
    k.tube('Drawn join',[(wall(z)*cos(az),wall(z)*sin(az),z)
              for z in (LIP+.024,zset[1])],.0015,weld,pivot)
    lathe(k,pivot,'',[(.567,-.302),(.572,-.297),(.594,-.281),(.597,-.28),
                      (.598,-.253),(.591,-.245),(.561,-.244)],
            k.tie,n=144,renew=obj('Bell flange'))
    lathe(k,pivot,'Take up band',[(.592,-.279),(.602,-.278),(.603,-.276),
                            (.603,-.258),(.601,-.256),(.594,-.255)],
          k.polish,n=144)
    for j in range(12):
        a=CLAMP_PHI + tau*(j+.5)/12
        k.cyl('Flange bolt',(.582*cos(a),.582*sin(a),-.293),.011,.028,
              k.flats if j in (3,5,11) else k.tie,pivot,(0,0,a+.223*j),n=6,bevel=.0016)


def clamp(k, pivot):
    """Only the retainer tongue and the outer margin of the shield flex.
    Two screws stay put. The locking wire loops back through both heads.
    """
    alu = mat('Skin 2024')
    rim = k.polish
    ink = mat('Jet alloy')
    socket = k.empty('Tie clamp', (0,0,-.268), (0,0,CLAMP_PHI), pivot)
    k.box('Tie saddle',(.603,0,.005),(.054,.204,.055),ink,socket,bevel=.007)
    tongue=k.empty('Spring clip',(.638,0,0),parent=socket)
    k.cyl('Clip axis',(.636,0,.003),.016,.139,k.flats,socket,(pi/2,0,0),n=16)
    for s in (-1,1):
        k.box('Keeper ear',(.629,s*.064,.002),(.041,.019,.041),alu,socket,bevel=.006)
        k.cyl('Tie washer',(.632,s*.084,0),.020,.007,k.flats,socket,(0,pi/2,0),n=20)
        k.cyl('Tie nut',(.644,s*.084,0),.014,.024,rim,socket,(0,pi/2,.0),n=6,bevel=.002)
        k.tube('Lock wire',[(.654,s*.088,.008),(.663,s*.08,.011),
                (.672,s*.055,.012),(.676,s*.033,.008),(.678,0,.006)],.0023,rim,socket)
    k.tube('Wire turn',[(.678,0,.006),(.676,-.009,.015),(.665,-.016,.019)],.0026,rim,socket)
    # The worn rim of a bent strip shows bright alloy on the rolled corners.
    profile=[(-.007,.016),(.024,.014),(.0307,.006),(.017,-.069),(.03,-.108),
             (.048,-.127),(.048,-.135),(.015,-.132),(.004,-.111),(-.009,-.018),(-.007,.016)]
    latch=skin(k,tongue,'Clamp leaf',[[(x,y,z) for y in (-.052,.052)] for x,z in profile],
               k.tie,smooth=False)
    latch.data.materials.append(k.polish)
    latch.data.polygons[2].material_index=1
    for s in (-1,1):
        pts=[(x,s*.052,z) for x,z in profile[:-1]]
        k.mesh('Clamp side',pts,[tuple(range(len(pts)))],k.tie,tongue)
        k.tube('Leaf edge',[(x,s*.052,z) for x,z in profile[1:7]],.003,rim,tongue)
    k.box('Clamp lip',(.044,.001,-.13),(.018,.118,.014),rim,tongue,bevel=.004)
    k.box('Rub mark',(.05,-.014,-.134),(.009,.061,.007),k.knife,tongue,
          (0,.08,-.03),bevel=.002)
    # A pressed rib stiffens the tongue. The worn facet picks up the gold
    # above the crew-right pad at full travel, then turns back to black.
    spine=[]
    for z in (.002,-.009,-.052,-.077,-.095):
        heel=.017+(.0137/.075)*(z+.069) if z>=-.069 else .017-(z+.069)/3
        arc=[]
        for y in (-.036,-.025,-.014,-.003,.008):
            x=.049+.528*(y+.013)+.374*(z+.045)
            if z==.002 or z==-.095:
                x=heel-.001
            arc.append((max(heel-.001,x),y,z))
        spine.append([(heel-.001,-.039,z),*arc,(x,.014,z),
                      ((x+heel)*.5,.021,z),(heel-.001,.027,z)])
    rib=skin(k,tongue,'Pressed rib',spine[::-1],k.tie,smooth=False)
    burnish=k.mat('Burnished fold','F4F5EF',.98,.053,noise=32,bump=.000012)
    gloss=next(p for p in burnish.node_tree.nodes if p.type=='MAP_RANGE')
    gloss.inputs[3].default_value=.03
    gloss.inputs[4].default_value=.076
    rib.data.materials.append(burnish)
    for f in rib.data.polygons:
        if f.index//8 in (1,2) and 1<=f.index%8<=4:
            f.material_index=1
    for s in (-1,1):
        k.cyl('Lock rivet',(.022,s*.04,-.058),.007,.009,rim,tongue,(0,pi/2,0),n=12,bevel=.002)
    # Free, folded corner. The top is fixed in the edge of the large circular
    # blanket. Shape key weight rises to one at the rotating lip.
    rows=[]
    for j in range(MARGIN_V+1):
        t=j/MARGIN_V
        row=[]
        for i in range(MARGIN_U+1):
            y=(i/MARGIN_U-.5)*(.307+.085*t)
            free=base.smooth((abs(y)-.044)/.036)
            z=-.123+.241*t + free*(.018*cos(y*24+.4)-.008)*(1-t)
            x=.633-.57*y*y+.055*t+.011*sin(41*y+3.2*t)+.006*cos(72*y-12*t)
            back=base.interp(z,((-.132,.653),(-.111,.642),(-.018,.629),(.016,.631),(.102,.682)))
            x=back+(x-back)*free
            # Tucked edge. The bent foil has more slack on the wire side.
            x+=free*(.022*exp(-((t-.092)/.061)**2)+.009*sin(y*76+9*t)*(1-t))
            row.append((x,y,z))
        rows.append(row)
    # A backed section at the bite of the clip. Black cloth sets off the
    # moving leaf. The return on the free edge is bare nickel, lapped twice
    # at one end. Vary the orientation of the two corners independently.
    edge=planes(skin(k,socket,'Clipped margin',rows,k.seal),.28)
    edge.data.materials.append(k.nickel)
    edge.data.materials.append(k.knife)
    edge.data.materials.append(k.amber)
    for face in edge.data.polygons:
        j,i=divmod(face.index,MARGIN_U)
        if j in (0,1,2) or j>=10 or i in (0,1,25,26,27):
            face.material_index=2 if j==1 else 1
        if j==2 and i<5 or i in (23,24) and j<9:
            face.material_index=3
    edge.shape_key_add(name='Basis')
    bent=edge.shape_key_add(name='Margin flex')
    bent.slider_min=-1
    for j,p in enumerate(bent.data):
        u=1-(j//(MARGIN_U+1))/MARGIN_V
        free=base.smooth((abs(p.co.y)-.044)/.036)
        r=p.co-Vector(tongue.location)
        p.co+=(Quaternion(Y,LEAF_ANGLE)@r-r)*base.smooth(u*1.5)
        p.co.x-=.008*free*u*u
        p.co.z+=.012*free*u*sin(p.co.y*19)
    ripple=edge.shape_key_add(name='Released corner')
    ripple.slider_min=-1
    for j,p in enumerate(ripple.data):
        u=1-(j//(MARGIN_U+1))/MARGIN_V
        free=base.smooth((abs(p.co.y)-.049)/.089)
        # Do not pull on the captured part of the hem.
        w=u*u*free
        p.co.x+=.017*w*sin(32*p.co.y+u)
        p.co.z+=.023*w*cos(14*p.co.y-1.4*u)
        p.co.y+=.007*w
    for j in (-2,-1,-.43,*range(20)):
        a=0 if j<0 or j==19 else exp(-.246*j)*sin(1.94*(j+.58))
        tongue.rotation_euler.y=LEAF_ANGLE*a
        tongue.keyframe_insert('rotation_euler',index=1,frame=CLAMP_TIME+j)
        bent.value=a
        bent.keyframe_insert('value',frame=CLAMP_TIME+j)
        ripple.value=a
        ripple.keyframe_insert('value',frame=CLAMP_TIME+j+.64)


def creases(rng,n=12,points=()):
    lines=[]
    for i in range(n):
        if i < len(points):
            x,y=points[i]
        elif i%3==2:
            x,y=rng.random(),rng.random()
        else:
            x,y=rng.random(),rng.randrange(2)
            if i%2:
                x,y=y,x
        X,Y=rng.uniform(.236,.764),rng.uniform(.236,.764)
        a=atan2(Y-y,X-x)+rng.uniform(-.46,.46)
        L=rng.uniform(.33,.73) if i%3 else rng.uniform(.67,1.2)
        W=rng.uniform(.046,.18)*(.66 if i%3 else 1.25)
        H=rng.uniform(.38,1.32)*rng.choice((-1,1))*sqrt(W/.12)
        lines.append((x,y,cos(a),sin(a),L,W,H))
    def lift(u,v):
        z=0
        for x,y,dx,dy,L,W,H in lines:
            t=((u-x)*dx+(v-y)*dy)/L
            if t<=0 or t>=1:
                continue
            w=abs((u-x)*dy-(v-y)*dx)/W
            z+=H*max(0,min(1,4*t,3*(1-t))-w)
        return z
    return lift


def cut_sheet(k,parent,name,rows,m,rng,renew=None,crisp=.48):
    """Break up rectilinear highlights. Each cell can fold on either diagonal."""
    n=len(rows[0])
    faces=[]
    for f in faces_for(n,len(rows)):
        a,b,c,d=f
        faces.extend(((a,b,d),(d,b,c)) if rng.getrandbits(1) else ((a,b,c),(a,c,d)))
    verts=[p for row in rows for p in row]
    if renew is not None:
        o=replace(renew,verts,faces,m)
    else:
        o=k.mesh(name,verts,faces,m,parent,smooth=True)
    return planes(o,crisp)


def folded_lap(k,parent,rows,u0,u1,v0,v1,out,stock,edge,slack,seed):
    """Turn one edge of a new ply under itself. Pull the two corners back
    into the blanket and bunch the rolled edge just before it is taped.
    Work on the *same grid* as the underlying panel, including its darts.
    """
    rng=Random(seed)
    phase=rng.uniform(0,tau)
    reverse=v1<v0
    m=abs(v1-v0)
    n=u1-u0
    roll=[]
    for j in range(m+1):
        v=j/m
        row=[]
        for i in range(n+1):
            u=i/n
            p=rows[v0+(-j if reverse else j)][i+u0]
            tension=base.smooth(6*u)*base.smooth(6*(1-u))
            ridge=max(0,1-abs((u-.54)*5+(v-.5)*.8))
            crimp=.5+.5*cos(14*u-1.31*v+phase)
            height=.007*v + tension*slack*(.46+.49*crimp+.38*ridge)*v
            height+=tension*v*(.004*sin(27*u+phase)+rng.uniform(-.003,.003))
            row.append(p+out*(height-.001))
        roll.append(row)
    # The nose turns through a bit more than 180 degrees. Two or three
    # centimetres remain visible on the return against the shadow side.
    tip=roll[-1]
    for d,b in ((.008,.001),(.013,-.006),(.01,-.015),(-.007,-.020),(-.032,-.025)):
        row=[]
        for i,p in enumerate(tip):
            vec=(p-roll[m-1][i]).normalized()
            squash=.38+.62*base.smooth(min(i,n-i)*.52)
            row.append(p+vec*d+out*((b+rng.uniform(-.0015,.0015))*squash))
        roll.append(row)
    lap=planes(skin(k,parent,'Lapped sheet',roll,stock),.48)
    lap.data.materials.append(edge)
    lap.data.materials.append(k.dark)
    for f in lap.data.polygons:
        line=f.index//n
        if line>=m:
            f.material_index=1 if line<m+3 else 2
    # Small hand-laid returns bear on the rolled edge, not on a plane
    # behind it. Length differs for each pair, as does the end stock.
    for h,i in enumerate((1,n-2)):
        tape=[]
        for j,band in enumerate(roll[1:m+4]):
            tape.append([band[s]+out*(.002+.001*sin(j+phase)) for s in (i,i+1)])
        skin(k,parent,'Lap binding',tape,k.lap if h else k.amber)


def floor_sector(k,j,P):
    rng=Random(SEED+j)
    nickel=mat('Nickel blanket')
    foil=next(o for o in items(P,'Deck') if o.active_material==nickel)
    # Three or four large pulls from the anchors, then smaller darts.
    # Preserve substantial quiet facets between tension lines.
    form=Random(SEED+1088+j)
    anchors=[(.5+.421/(2*1.412*tan(pi/8)),.557),
             (.5-.258/(2*1.35*tan(pi/8)),.496),(.03,.67),(.9,.69)]
    ridge=creases(rng,13,anchors)
    pull=form.uniform(.27,.75)
    direction=form.choice((-1,1))
    slack=form.uniform(.025,.056)
    # Tailor the silvery heat shield around the engine cutout. Overlapping
    # copper-coloured ends lap down under the sidewalls at the beam ends.
    rows=[]
    nu,nv=FLOOR_U,FLOOR_V
    datum=DECK-.044
    step=22
    phase=rng.uniform(0,tau)
    for l in range(nv+1):
        row=[]
        for i in range(nu+1):
            u=(i+(rng.uniform(-.36,.36) if i not in (0,nu) and l!=step else 0))/nu
            v=(l+(rng.uniform(-.36,.36) if l not in (0,nv,step) and i not in (0,nu) else 0))/nv
            x=2*u-1
            # radial coordinate runs from engine outward
            r0=.658
            r1=AP+.013
            split=1.556+.024*x+.063*(1-x*x) if j%2==0 else 1.505+.099*x*x
            t=step/nv
            rad=r0+(split-r0)*v/t if v<=t else split+(r1-split)*(v-t)/(1-t)
            xc=rad*x*tan(pi/8)
            # Extra fullness between four gear beams. A corner draws tight
            # against each truss, but the folds on the two sides do not match.
            seam=min(1,(1-abs(x))*6)
            reach=max(0,min(1,(rad-1.36)*1.8))
            height=datum-.007*cos(6*v)-.057*reach
            h=(.025+.032*reach)*ridge(u,v)+.012*sin(9*u+phase+4*v)*sin(7*v)
            # Long diagonal pull in the sheet. Reverse the crease on
            # the far side and lose it where it passes under a fold.
            d=u-pull-direction*(v-.69)*.84
            neck=max(0,min(1,(v-.14)*4,(1.04-v)*5))
            h+=slack*neck*(max(0,1-abs(d)/.169)-.69*max(0,1-abs(d+.113)/.09))
            h+=.012*reach*abs(sin(x*8+v*5+phase))
            height+=seam*(h-.012+rng.uniform(-.0015,.0015))*(.65+.35*sin(pi*v))
            height-=(.029+.015*cos(9*u+phase))*exp(-((rad-1.61)/.064)**2)
            height-=.01*exp(-((abs(x)-.91)/.065)**2)
            if j in RADIAL_SNAGS:
                xc+=.033*sin(v*9+j)*exp(-((x+.92)/.22)**2)*sin(pi*v)
            # Shallow dishes under the attachment points in the lower shield.
            height+=.027*exp(-((xc-.421)/.125)**2-((rad-1.412)/.094)**2)
            height+=.034*exp(-((xc+.258)/.103)**2-((rad-1.35)/.133)**2)
            row.append(Vector((xc,-rad,height)))
        rows.append(row)
    o=cut_sheet(k,P,'Deck',rows,k.shroud[j],rng,foil,.61)
    o.data.materials.append(k.outer[j])
    for p in o.data.polygons:
        if p.index>=step*nu*2:
            p.material_index=1
    # Turn the corner over the existing bay. Side insulation hides this edge.
    h=rows[-1]
    # The apron wraps round the edge of the beams. Long nearly flat
    # stretches are broken up by pinches at the centres and the corners.
    hem=[h]
    toss=Random(SEED+450+j)
    for i in range(1,9):
        band=[]
        v=i/8
        for l,p in enumerate(h):
            x=p.x
            fullness=sin(v*pi)
            pucker=.014*abs(sin(x*13+v*1.6+phase+.66*sin(17*x)))
            pucker+=.009*sin(6*x+v*2+phase)+toss.uniform(-.008,.008)
            y=-AP-.003-.021*fullness+fullness*pucker
            z=p.z+v*(1.649-p.z)+fullness*(.016*sin(x*8+phase)+toss.uniform(-.009,.009))
            band.append(Vector((x+.01*fullness*sin(x*31+phase),y,z)))
        hem.append(band)
    cut_sheet(k,P,'Turned skirt hem',hem,k.red if j%2 else k.ochre,toss,crisp=.46)
    if j%2:
        for i in (2,11,23):
            cuff=[[r[l]-Y*(.0024 if h else -.0002) for l in (i,i+1)]
                  for h,r in enumerate(hem[1:7])]
            skin(k,P,'Hem keeper',cuff,k.amber if i!=11 else k.knife)
    # The circumferential overlap is bright on the fold, dark in the return.
    fold=rows[step]
    rows2=[[p+Vector((0,y,z+rng.uniform(-.002,.002))) for p in fold]
           for y,z in ((-.055,.014),(-.046,-.012),(-.035,-.019),(.011,-.014),(.033,.005))]
    border=skin(k,P,'Folded border',rows2,k.lap if j%3 else k.grey)
    border.data.materials.append(k.dark)
    border.data.materials.append(k.knife)
    for f in border.data.polygons:
        band=f.index//nu
        if band==3 or band==1:
            f.material_index=1 if band==3 else 2
    # Four hems are driven out of true by a backed joint, the other four
    # gather a little surplus in their overlap.
    strips=[]
    for l,h in enumerate(rows):
        p=h[0]
        offset=.025*sin(l*.54+.51*j) if j in RADIAL_SNAGS else .005*sin(l*.42+j)
        z=rng.uniform(-.005,.002)
        if j in RADIAL_SNAGS:
            z-=.024*exp(-((l-(10+j))/3.1)**2)
        strips.append([p+Vector((dx+offset,0,dz+z)) for dx,dz in
                       ((-.062,.018),(-.027,-.006),(-.018,-.014),
                        (.017,-.018),(.036,-.01),(.058,.017))])
    seam=planes(skin(k,P,'Radial hem',strips,k.dark if j%2 else k.grey),.29)
    seam.data.materials.append(k.amber)
    seam.data.materials.append(k.knife)
    for p in seam.data.polygons:
        if p.index%5==1:
            p.material_index=2
        elif p.index//5>=step-1:
            p.material_index=1
    for index in (7+j%3,15-(j*2)%3,25+j%4):
        p=strips[index][2]
        ang=rng.uniform(-.185,.185)
        k.box('Fold keeper',p+Vector((.008,0,-.004)),(.139,.046,.011),
              k.knife if index==15 else k.amber,P,(.06,.011,ang),bevel=.003)
    # Amber sealing tabs on the nickel edge. Sparse, sometimes applied twice.
    for index in (3+j%3,12,25-j%4):
        c=fold[index]
        q=(fold[index+1]-fold[index-1]).normalized()
        angle=atan2(q.y,q.x)
        orientation=Quaternion(q,rng.uniform(-.17,.11)) @ Quaternion((0,0,1),angle)
        k.box('Edge lap',c+Vector((0,-.02,-.019)),(.048,.141,.012),k.lap if j%2 else k.amber,P,
              orientation,bevel=.003)
        if index==12 and j in (3,5,6):
            k.box('Overtape',c+Vector((.01,-.017,-.029)),(.111,.048,.008),
                  {3:k.grey,5:k.lap,6:k.knife}[j],P,
                  (.13,-.055,angle+rng.uniform(.22,.53)),bevel=.002)
    for i in (.421,-.258):
        c=Vector((i,-(1.412 if i>0 else 1.35),0))
        p=min((p for row in rows for p in row),key=lambda q:(q.x-c.x)**2+(q.y-c.y)**2)
        k.cyl('Backing washer',p-Z*.015,.047,.012,k.seal,P,n=20,bevel=.003)
        k.cyl('Shield boss',p-Z*.009,.036,.037,k.tie,P,n=24,bevel=.003)
        k.cyl('Stud',p-Z*.03,.018,.02,k.flats if i<0 else k.oxide,P,n=6)
    if j in FLOOR_PATCHES:
        i=FLOOR_PATCHES[j]
        patch=[[rows[v][u]-Z*(.0037 if v>24 else -.0003)
                for u in range(i,i+4)] for v in range(24,29)]
        skin(k,P,'Blanket lap',patch,k.ochre if j%2 else k.lap)
    if j in (0,3,4,5,6,7):
        # Seams do not line up from bay to bay. The aft pair turn away
        # from the rectangular radar enclosure, clear of the moving bell.
        x0,x1,v0,v1=((2,16,11,17),(),(),(10,25,15,10),(4,16,12,16),
                     (4,21,17,12),(12,26,11,16),(10,25,17,11))[j]
        folded_lap(k,P,rows,x0,x1,v0,v1,-Z,k.nickel if j%2 else k.white,
                   k.tie,.028+.006*(j%3),SEED+j*7)
        u=3+(j*11)%13
        folded_lap(k,P,rows,u,u+10,30,25,-Z,k.ochre if j%2 else k.deep,
                   k.lap,.037+.008*sin(phase),SEED+j*5+61)


def flex_ring(ob,rings,profile):
    """Two steering axes and one transient in the compressed nickel.
    The same field drives the six turned-back ends, so they stay seated.
    """
    axis=Vector(base.DPS)
    ob.shape_key_add(name='Basis')
    for index in (0,1):
        key=ob.shape_key_add(name=('Flex X','Flex Y')[index])
        key.slider_min=-1
        rotation=Quaternion(((1,0,0),(0,1,0))[index],radians(2))
        for i,v in enumerate(key.data):
            p=v.co.copy()-axis
            v.co+=(rotation@p-p)*profile[rings[i]][3]
        for g in range(base.PDI-1,base.FRAMES['S1']+1):
            key.value=base.dps_rotation(g)[index]/radians(2)
            key.keyframe_insert('value',frame=g)
    angles=[(atan2(v.co.y,v.co.x)-CLAMP_PHI+pi)%tau-pi for v in ob.data.vertices]
    if min(abs(a) for a in angles)>.49:
        return
    # A single arrested ripple runs left and right from the tongue.
    # Zero displacement at the flange and at the seal perimeter.
    for side in (0,1):
        key=ob.shape_key_add(name=('Bite','Recoil')[side])
        key.slider_min=-1
        for i,v in enumerate(key.data):
            phi=angles[i]
            falloff=exp(-((abs(phi)-(.27 if side else .093))/.115)**2)
            z=exp(-((rings[i]-(8 if side else 10))/2.4)**2)
            if rings[i] in (0,1,2,13,14):
                z=0
            w=z*falloff
            v.co.z+=w*.014*cos(phi*31+1.3)
            v.co.xy+=w*.007*sin(phi*24)*v.co.xy.normalized()
        for j in range(-1,17):
            key.value=exp(-.27*j)*sin(1.83*(j+.51)) if 0<=j<16 else 0
            key.keyframe_insert('value',frame=CLAMP_TIME+.38+side*.78+j)


def expansion_seal(k,D):
    """Pleated flexible closure. Outermost edge is fixed to the floor.
    The inner edge follows the bell flange on its small trim excursion.
    """
    rng=Random(SEED+104)
    rows=[]
    # (radius, axial height, fullness of pleat, travel fraction)
    profile=((1.032,1.588,.007,0),(1.01,1.511,.009,0),(.994,1.48,.012,0),
             (.966,1.474,.013,0),(.943,1.498,.016,0),(.888,1.475,.017,.10),
             (.85,1.433,.022,.18),(.839,1.377,.022,.255),(.813,1.354,.028,.32),
             (.766,1.348,.033,.40),(.734,1.364,.027,.52),(.699,1.386,.019,.64),
             (.664,1.379,.012,.71),(.627,1.356,.006,.90),(.589,1.343,.001,1))
    for i,(r,z,w,_) in enumerate(profile):
        row=[]
        for j in range(HALO_N):
            phi=(j+rng.uniform(-.22,.22))*tau/HALO_N
            phase=phi*17+1.2*sin(7*phi)+.11*i+.5*cos(10*phi-.3*i)
            t=1.3*abs(sin(phase))-.78+.32*cos(31*phi-.05*i)+rng.uniform(-.38,.34)
            d=r+w*(.45*t+sin(11*phi+1.63)*.59)
            row.append((d*cos(phi),d*sin(phi),z+w*t))
        rows.append(row)
    ob=planes(skin(k,D,'',rows,mat('Nickel blanket'),True,renew=obj('DPS blanket')),.47)
    ob.data.materials.append(k.seal)
    ob.data.materials.append(k.tie)
    for p in ob.data.polygons:
        i=p.index//HALO_N
        p.material_index=2 if i in (2,13) else 1 if i in (3,4,5,10) else 0
    flex_ring(ob,[i//HALO_N for i in range(len(ob.data.vertices))],profile)
    for index,j in enumerate(NICKEL_FOLDS):
        # Six gathered plaits run away from the fasteners, finishing just
        # short of the expansion fold. Their margins overlap in pairs.
        i=int(HALO_N*(j/24))
        strips=[]
        end=(9,10,8,10,9,11)[index]
        pleat=(.52,.72,-.31,.39,-.55,.21)[index]
        for l in range(2,end):
            d=(l-2)*pleat
            ix=round(i-d)
            ridges=[]
            for r,z in enumerate((.003,-.011,-.028,-.008,.003)):
                v=Vector(rows[l][(ix+r)%HALO_N])
                v.z+=z*(.92+.32*sin(j+l))
                ridges.append(v)
            strips.append(ridges)
        flap=planes(skin(k,D,'Turned nickel plait',strips,k.knife if index%2 else k.white),.34)
        flap.data.materials.append(k.grey)
        for f in flap.data.polygons:
            if f.index%4==2:
                f.material_index=1
        flex_ring(flap,[2+i//5 for i in range(5*len(strips))],profile)
    for j in range(14):
        p=Vector(rows[2][round(HALO_N*j/14)])
        t=atan2(p.y,p.x)
        k.box('Closure strap',p,(.111,.036,.024),k.knife if j%4 else k.amber,D,
              (0,-.14,t+rng.uniform(-.084,.091)),bevel=.004)
        k.cyl('Closure pin',p+Vector((0,0,-.012)),.013,.018,k.flats,D,n=6)


def underdeck(k):
    for j in range(BAYS):
        floor_sector(k,j,obj('Bay %d'%j))
    expansion_seal(k,obj('Descent'))


class Fittings:
    """Batch the small fixed fasteners in each local coordinate frame."""
    def __init__(self):
        self.v=[]
        self.f=[]
        self.slots=[]
        self.slots_for_face=[]
        self.normals=[]

    def rod(self,a,b,r,m,n=12,r2=None,rim=0):
        a,b=Vector(a),Vector(b)
        ax=(b-a).normalized()
        x=ax.orthogonal().normalized()
        y=ax.cross(x)
        if r2 is None:
            r2=r
        if m not in self.slots:
            self.slots.append(m)
        idx=self.slots.index(m)
        cuts=[(a,r),(b,r2)] if not rim else [
            (a,r-rim),(a+ax*rim,r),(b-ax*rim,r2),(b,r2-rim)]
        start=len(self.v)
        count=len(self.f)
        axes=[x*cos(tau*j/n)+y*sin(tau*j/n) for j in range(n)]
        for centre,rad in cuts:
            self.v.extend([centre+h*rad for h in axes])
        self.f.extend(tuple(start+i for i in face) for face in faces_for(n,len(cuts),True))
        self.f.extend([tuple(reversed(range(start,start+n))),tuple(range(len(self.v)-n,len(self.v)))])
        self.slots_for_face.extend([idx]*(len(self.f)-count))
        self.normals.extend([n>=12]*(len(self.f)-count-2)+[False,False])

    def boss(self,p,axis,r,depth,m,n=12,rim=0):
        d=Vector(axis).normalized()*depth*.5
        self.rod(Vector(p)-d,Vector(p)+d,r,m,n,rim=rim)

    def finish(self,k,parent,name):
        ob=k.mesh(name,self.v,self.f,self.slots[0],parent)
        for m in self.slots[1:]:
            ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',self.slots_for_face)
        ob.data.polygons.foreach_set('use_smooth',self.normals)
        return ob


def leg_stock(k):
    # The nickel above the polished compression tube has a much broader
    # reflection than the foil immediately under the descent stage.
    k.legsilver=k.mat('Sleeve facing','636669',.805,.388,noise=14,bump=.00096)
    # Fine longitudinal gathers run through the pale side of the cover.
    nt=k.legsilver.node_tree
    link=nt.links.new
    pos=next(n for n in nt.nodes if n.type=='TEX_COORD')
    metal=nt.nodes['Principled BSDF']
    a=nt.nodes.new('ShaderNodeVectorMath')
    a.operation='MULTIPLY'
    a.inputs[1].default_value=(66,64,9)
    a.location=(-770,-313)
    link(pos.outputs['Object'],a.inputs[0])
    b=nt.nodes.new('ShaderNodeTexNoise')
    b.inputs['Scale'].default_value=1
    b.inputs['Detail'].default_value=2
    b.inputs['Roughness'].default_value=.61
    b.location=(-564,-318)
    link(a.outputs[0],b.inputs[0])
    node=nt.nodes.new('ShaderNodeBump')
    node.inputs['Distance'].default_value=.0059
    node.inputs['Strength'].default_value=.68
    node.location=(-165,-289)
    link(b.outputs[0],node.inputs['Height'])
    link(metal.inputs['Normal'].links[0].from_socket,node.inputs['Normal'])
    link(node.outputs[0],metal.inputs['Normal'])
    k.copper=k.mat('Amber backing','AC623C',.905,.229,noise=23,bump=.00063)
    k.smoke=k.mat('Black sleeve','252325',.23,.537,noise=37,bump=.00081)
    k.carbon=k.mat('Black tie','221F1E',.026,.571,noise=18,bump=.00022)
    k.carbon.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.235
    k.snap=k.mat('Lock spring','8E908C',.92,.266,noise=29,bump=.00018)
    k.yoke=k.mat('Yoke casting','9CA09D',.64,.352,noise=32,bump=.0004)
    k.film=mat('Kapton 2mil')
    k.gold=mat('Kapton thin')
    k.deep=mat('Kapton 5mil')
    k.tape=mat('Tape')
    k.ink=mat('Pyromark')
    k.nickel=mat('Nickel blanket')
    k.blanket=mat('Black blanket')


def primary(k,q,leg):
    rng=Random(SEED+80+q)
    sleeves=sorted(items(leg,'Thermal sleeve'),key=lambda o:o.data.vertices[0].co.z)
    bands=sorted(items(leg,'Leg tape'),key=lambda o:-o.location.z)
    lines=items(leg,'Strut gold line')
    phase=rng.uniform(0,tau)
    tension=Random(SEED+375+q)
    boot=Random(SEED+499+q)
    # Keep the attachment stations but vary the hand-applied bands. The
    # pair at each joint is pressed together. The middle gaps can open up.
    layout=((.108,.279,.444,.763,.899,1.064,1.316,1.455,1.734,1.863),
            (.113,.257,.509,.722,.847,1.117,1.25,1.549,1.675,1.902),
            (.119,.321,.441,.741,.911,1.034,1.361,1.528,1.761,1.858),
            (.113,.307,.429,.695,.937,1.068,1.341,1.541,1.692,1.886))[q]
    # The film puckers between successive ties. Angle, width and position of
    # a tape are shared with the depression it makes in the insulation.
    tape=[]
    for j,o in enumerate(bands+lines):
        z=o.location.z
        if j<10:
            z=-layout[j]+tension.uniform(-.014,.014)
        width=(.092 if j==7 else rng.uniform(.021,.042)) if j<10 else .019
        if j==2:
            width+=.014
        a=rng.uniform(-.65,.65)
        tilt=rng.uniform(.004,.021)
        material=(k.carbon if j in (2,7) else k.tape) if j<10 else k.gold
        if j in (1,4,8):
            material=(k.lap,k.dark,k.copper,k.ochre)[(j+q)%4]
        if j==7 and q==3:
            width=.139
        if j==5 and q in (2,3):
            width=.058
            material=k.copper
        if j>=10:
            # Two narrow ties pull the boot onto the ram. Taper the loose
            # film into the top tie. The two ends double back at the yoke.
            z+=boot.uniform(-.046,.047)
            width=boot.uniform(.018,.037)
            if j==11:
                width+=(.01,.022,.016,.041)[q]
                material=(k.lap,k.ochre,k.red,k.copper)[q]
                tilt+=.014
        if j==SPLICES.get(q):
            tilt=.039
            width=.055
            a=(.06,1.17,.68,-.22)[q]
            material=k.amber
        tape.append((o,z,width,a,tilt,material))
    # A pulled fold runs from one tie to the next along a slant. Only the
    # deep gathers extend across several tape bands. Each dies away in a
    # short dart at one end, then more gently at the other.
    darts=[]
    for j in range(SLEEVE_DARTS):
        a=tension.uniform(-pi,pi)
        z=tape[1+j%8][1]
        dz=tension.uniform(.142,.413)*(-1 if j%3 else 1)
        da=tension.uniform(-1.22,1.22)
        darts.append((a,z,da,dz,tension.uniform(.19,.49),
                      tension.choice((-1,1))*tension.uniform(.009,.024)))
    def rad(z,a):
        r=base.interp(z,[(-L,.094),(-L+.123,.111),(-L+.49,.108),
            (-L+.729,.106),(-L+.75,.093),(-L+.99,.097),(-L+1.04,.116),
            (-.329,.113),(-.236,.096),(-.08,.092),(-.035,.101)])
        pre=abs(sin(4*a+.3*sin(a*3+2.77*z)+phase+1.32*z))-.635
        fill=.005*sin(11*a+1.99*z+.4*sin(8*z+phase))+.0028*sin(17*a-2.9*z)
        # A pull in the cover travels obliquely round the leg. The continuity
        # of the crease across the tape helps the jacket read as one sheet.
        fill+=.006*(abs(sin(7.4*z+3*a+.65*sin(16*z+phase)))-.64)
        if z < -L+.75:
            # Extra film gathered into the ball socket and its two ties.
            d=z+L
            flutes=abs(sin(a*9+d*3+phase+.45*sin(13*a+d*6)))
            fill+=.014*(flutes-.61)*(.57+.64*exp(-((d-.177)/.117)**2))
            fill+=.004*sin(14*a-9*d+.82*sin(13*d))
        for t,h,da,dz,w,amp in darts:
            v=(z-h)/dz
            if 0<v<1:
                u=abs((a-t-v*da+pi)%tau-pi)
                fill+=amp*max(0,min(1,4*v,1.8*(1-v))-u/w)
        step=min(abs(z-(h+tilt*cos(a+ang)))-width*.44 for _,h,width,ang,tilt,_ in tape)
        full=base.smooth((step+.002)/(.021+.017*abs(sin(8*a+phase+z))))
        rib=.0027*sin(24*z+phase+sin(7*a-.91*z))
        return r+(.55+.45*full)*(pre*.009+fill+rib)-.0014*(1-full)
    def polar(z,a,dr=0):
        r=rad(z,a)+dr
        return (r*cos(a),r*sin(a),z)
    def curve(t,z):
        # Stagger joins in the backing. The exposed area of the nickel
        # side changes quite sharply where the crew-right sheet overlaps.
        arc=AMBER_ARC[q]
        dogleg=base.smooth((z+1.47)/.27)-base.smooth((z+.76)/.16)
        drift=.093*cos(4.7*z+q)+.054*sin(10.8*z+phase)
        return pi*.5+t*(arc+drift)+max(0,t)*(.17,.24,.08,.428)[q]*dogleg
    for o,(lo,hi,n,material) in zip(sleeves,[
            (-L+.084,-L+.76,43,(k.champagne,k.gold,k.gold,k.heel)[q]),(-L+.75,-L+1.04,8,k.tie),
            (-L+1.01,-.243,JACKET_ROWS,k.legsilver),(-.258,-.006,9,k.yoke)]):
        rows=[]
        for j in range(n+1):
            row=[]
            for i in range(SLEEVE_N):
                t=(i+rng.uniform(-.29,.29))*tau/SLEEVE_N
                z=lo+(j+(rng.uniform(-.35,.35) if j and j<n else 0))*(hi-lo)/n
                row.append(polar(z,t,rng.uniform(-.002,.002)))
            rows.append(row)
        planes(skin(k,leg,'',rows,material,True,renew=o),.43)
    # Wrapped copper backing follows the whole engine-facing side. The seam
    # doglegs at the yoke. Do not bridge the exposed compression collar.
    edge=[]
    rows=[]
    for j in range(JACKET_ROWS+1):
        u=j/JACKET_ROWS
        z=-L+1.034+(L-1.27)*u
        row=[]
        for i in range(LAP_DIVISIONS+1):
            a=curve(2*i/LAP_DIVISIONS-1,z)+.041*sin(7*z+q)+.025*sin(15*z+i*.24)
            h=z+rng.uniform(-.006,.006)
            row.append(polar(h,a,.003+rng.uniform(0,.002)))
        rows.append(row)
        edge.append(row[-1])
    sleeve=items(leg,'Amber sleeve')[0]
    planes(skin(k,leg,'',rows,k.copper,renew=sleeve),.39)
    # Overlap returned along the strut. A crease in one layer over the
    # other catches the light very differently to a narrow strip of tape.
    hem=[]
    for x,y,z in edge:
        a=atan2(y,x)
        hem.append([polar(z,a+dt,dh) for dt,dh in
                    ((-.08,.003),(.015,.0079),(.085,.0086),(.132,.0053),(.16,.0002))])
    folded=planes(skin(k,leg,'Rolled strut lap',hem,k.ochre if q==3 else k.lap),.48)
    folded.data.materials.append(k.red)
    for f in folded.data.polygons:
        if f.index%4==3:
            f.material_index=1
    k.tube('Lap cord',edge,.0031,k.amber,leg)
    # Straps go on last, slightly off square on the cylinder, ends overlapped.
    for j,(o,z,width,ang,tilt,material) in enumerate(tape):
        base_z=z
        o.location=(0,0,0)
        o.rotation_euler=(0,0,0)
        rows=[]
        a0=rng.uniform(-pi,pi)
        for frac,offset in [(-.52,-.002),(-.455,.0033),(0,.004),(.45,.0036),(.52,-.0007)]:
            row=[]
            for i in range(STRAP_N+2):
                t=i*tau/STRAP_N+a0
                z=base_z+tilt*cos(t+ang)+width*frac+.002*cos(3*t+phase)
                # Raise tapes on the side with two thicknesses of film.
                if 0<j<10:
                    a=(t+pi*.5)%tau-pi*.5
                    distance=min(a-curve(-1,z),curve(1,z)+.17-a)
                    extra=.001+.0054*base.smooth(6*distance+1)
                else:
                    extra=.001
                row.append(polar(z,t,extra+offset+(.0025 if i>STRAP_N else 0)))
            rows.append(row)
        skin(k,leg,'',rows,material,renew=o)
        splice=j==SPLICES.get(q)
        if j in (1,4,8,11) or splice:
            start=(q+j)*4 % (STRAP_N-4)
            count=4
            if splice:
                start=round(((4.29-a0)%tau)*STRAP_N/tau)
                count=9
            segment=[]
            for h,row in enumerate(rows):
                flap=[]
                for i in range(count):
                    x,y,z=row[(start+i)%STRAP_N]
                    p=Vector((x,y,z))
                    p+=Vector((x,y,0)).normalized()*(.004+.003*sin(i*.43))
                    p.z+=(.036-i*.008 if splice else .006)+.004*cos(j+h)
                    flap.append(p)
                segment.append(flap)
            skin(k,leg,'Tape return',segment,k.ochre if splice else k.amber if j!=1 else k.knife)
    cap=Fittings()
    # The secondary struts come into two lugs, on the sides of a silver
    # pressure sleeve. The shoulders on either side of each pin are visible.
    yoke=Vector((0,0,-.69*L))
    ex=Vector((1,0,0))
    ez=Vector((0,0,1))
    items(leg,'Yoke')[0].active_material=k.yoke
    for s in (-1,1):
        c=yoke+s*.126*ex
        cap.boss(c,ex,.077,.016,k.snap,n=16,rim=.003)
        cap.boss(c+s*.011*ex,ex,.048,.018,k.flats,n=12)
        cap.boss(c+s*.025*ex,ex,.035,.021,k.tie,n=6,rim=.004)
        cap.boss(c+s*.038*ex,ex,.012,.008,k.snap,n=8)
    for level,r,t,h in ((-.740,.108,.046,k.snap),(-.714,.106,.018,k.seal),
                         (-.661,.116,.037,k.knife),(-.654,.116,.012,k.amber),
                         (-.618,.122,.013,k.amber)):
        cap.boss((0,0,L*level),ez,r,t,h,n=28,rim=.002)
    cap.finish(k,leg,'Compression head')


def leg_gear(k):
    for q,label in enumerate(LEGS):
        primary(k,q,obj(label+' primary'))
        truss(k,q,obj(label+' gear'))


def localize(ob):
    ob.location=(0,0,0)
    ob.rotation_mode='XYZ'
    ob.rotation_euler=(0,0,0)


def strut_wrap(k,F,rng,o,a,b,r,m,res,crush=.052,taper=.0):
    """A split sheath gathered into each ferrule. Mostly long lengthwise
    creases and short reverse folds at the scrunched ends. Keep the truss
    edges readable in silhouette without introducing a corrugated hose.
    """
    localize(o)
    axis=(b-a).normalized()
    x=axis.orthogonal().normalized()
    y=axis.cross(x)
    rows=[]
    p,q=rng.uniform(-1,1),rng.uniform(-pi,pi)
    for j in range(res+1):
        row=[]
        for i in range(TRUSS_N):
            theta=(i+rng.uniform(-.29,.29))*tau/TRUSS_N
            t=(j+(rng.uniform(-.36,.36) if 0<j<res else 0))/res
            u=abs(2*t-1)
            roll=theta+p*.31*t+q+.2*sin(5*t+theta)
            crown=.76*cos(4*roll+.36*sin(roll*2+3*t))
            lengthwise=.86*(abs(sin(3*roll-2*t+sin(5*t+2*roll)))-.7)
            crimps=(.62*sin(49*t+1.11*sin(3*theta+t))+rng.uniform(-.63,.63))*u**2
            w=crush*(crown+lengthwise+crimps+rng.uniform(-.37,.37))
            if m==k.smoke or m==k.blanket:
                # Dark cover pulled askew into the upper collar, with a
                # short oblique ridge where the film turns onto itself.
                gap=abs((roll-2.1*t+.81+pi)%tau-pi)
                w+=.134*max(0,1-gap/.58)*sin(pi*t)
                w+=.039*abs(sin(4*roll+3*t+sin(17*t)))
            sr=r*(1+taper*t+w-.032*u**5)
            row.append(a.lerp(b,t)+sr*(x*cos(theta)+y*sin(theta)))
        rows.append(row)
    planes(skin(k,F,'',rows,m,True,renew=o),.52)
    return rows


def strut_seam(k,F,rows,a,b,theta0,metal,tag):
    """Same ply turning back over a tube, caught at one end. Each shoulder
    is covered to a different depth. Leave the centres of the triangles open.
    """
    axis=(b-a).normalized()
    nu=len(rows[0])
    first,last=2+tag%3,len(rows)-2
    seam=[]
    for j in range(first,last):
        u=(j-first)/(last-first-1)
        offset=(theta0+.65*u+sin(tag+6*u)*.25)*nu/tau
        row=[]
        for d,lift in ((-1,-.001),(-.5,.004),(0,.008),(.39,.009),(.64,.003),(.7,-.001)):
            i=offset+d
            start=int(i//1)
            p=rows[j][start%nu].lerp(rows[j][(start+1)%nu],i-start)
            side=(p-a)-axis*(p-a).dot(axis)
            p+=side.normalized()*(lift*(.31+.69*sin(u*pi)**.55))
            row.append(p)
        seam.append(row)
    ob=planes(skin(k,F,'Fold on brace',seam,metal),.46)
    ob.data.materials.append(k.amber)
    ob.data.materials.append(k.grey)
    for f in ob.data.polygons:
        i=f.index//5
        if i in (len(seam)-4,len(seam)-3):
            f.material_index=1
        elif f.index%5==3 and tag%3:
            f.material_index=2


def jumper(k,F,name,points,m,thickness):
    """Short flexible lead through the articulation, stowed in an arc."""
    pts=list(map(Vector,points))
    path=[]
    for a,b,c,d in zip([pts[0]]+pts,pts,pts[1:],pts[2:]+[pts[-1]]):
        for j in range(4):
            t=j*.25
            path.append(b.lerp(c,t*t*(3-2*t))+.5*t*(1-t)*((1-t)*(c-a)-t*(d-b)))
    path.append(pts[-1])
    k.tube(name,path,thickness,m,F)


def folded_nickel(k,F,join,tilt):
    """Last turn of the nickel sleeve above the right pressure collar.
    Broad flat spots between two transverse crimps. Leave a polished
    narrow land so that the hard Sun can sweep along it as the view moves.
    Nothing on the locked leg articulates.
    """
    n=Vector((-.591,-.746,.304)).normalized()
    u=(tilt-n*n.dot(tilt)).normalized()
    v=n.cross(u)
    outward=(n-tilt*n.dot(tilt)).normalized()
    c=join+tilt*.168+outward*.079
    # Raised line, narrow land and rolled edge. End flaps are tucked
    # below the first and last turns in the crinkled sheet.
    sample=[(-.125,-.034),(-.106,-.010),(-.083,-.002),(-.060,.002),
            (-.041,.0001),(.038,.0001),(.047,-.002),(.058,.003),
            (.105,.0038),(.121,-.002),(.143,-.009),(.163,-.045)]
    pleat=[(-.061,-.059),(-.057,-.025),(-.037,-.009),(-.026,.001),
           (-.022,.002),(.009,.002),(.014,-.001),(.027,.001),
           (.046,-.005),(.056,-.018),(.06,-.058)]
    roll=[]
    for j,(s,z) in enumerate(sample):
        line=[]
        for i,(d,h) in enumerate(pleat):
            w=0. if i in (4,5) else .0024*cos(i*.72+j*.93)+.001*sin(3*j-i)
            line.append(c+s*u+d*v+n*(h+z+w))
        roll.append(line)
    ob=skin(k,F,'Nickel cuff',roll,k.grey,smooth=False)
    ob.data.materials.append(k.mat('Nickel land','B5BBBD',.99,.018))
    ob.data.materials.append(k.white)
    ob.data.materials.append(k.dark)
    for f in ob.data.polygons:
        j,i=divmod(f.index,len(pleat)-1)
        if i==4 and j in (4,7):
            f.material_index=1
        elif i in (5,6) or j in (1,9):
            f.material_index=3
        elif i in (2,8) or j==5:
            f.material_index=2


def brackets(k,F,hardware,knee,s,q):
    """The downlock pivots on the cross tube. Pair of clevis cheeks,
    bearing, spindle, capped nut and a short bit of keeper wire."""
    for h in (-1,1):
        p=knee+X*(h*.068)
        k.box('Downlock cheek',p+Vector((0,.031,-.012)),(.025,.17,.128),
              k.yoke,F,(.19,0,0),bevel=.012)
    ex=s*X
    for d,r,w,m,n in [(.079,.082,.033,k.ink,20),(.091,.063,.029,k.snap,18),
                      (.109,.045,.016,k.tie,18),(.125,.031,.025,k.flats,6),
                      (.139,.013,.015,k.polish,10)]:
        old=(q,s) in ((2,-1),(2,1),(3,-1))
        metal=k.oxide if old and m==k.flats else m
        hardware.boss(knee+ex*d,ex,r,w,metal,n=n,rim=.003)
    origin=knee+ex*.14
    k.tube('Snap wire',[origin+Vector((0,0,.011)),origin+ex*.003+Y*.012,
           origin-ex*.008+Y*.04-Z*.021,knee+ex*.078+Y*.089-Z*.03],.0029,k.snap,F)
    u=(Vector((.83*s,-2.054,1.61))-knee).normalized()
    for d,r,w,m in [(.165,.077,.036,k.deep),(.211,.071,.022,k.polish)]:
        hardware.boss(knee+d*u,u,r,w,m,n=20,rim=.002)
    # The two inner braces share a shaft. Keep the crosswise coupling slim.
    hardware.boss(knee-ex*.135,X,.063,.129,k.nickel,n=18,rim=.005)
    hardware.boss(knee-ex*.216,X,.055,.024,k.tape,n=18)
    hardware.boss(knee+u*.132-ex*.064,X,.027,.073,k.knife,n=6,rim=.003)
    # Pressed plate extends below the downlock. Two through bolts clamp
    # it onto the folding arm. A short outboard tab captures the wire.
    z=u.cross(ex).normalized()*s
    cheek=knee+u*.116+ex*.063
    k.box('Link plate',cheek,(.028,.148,.104),k.snap,F,
          (atan2(u.z,u.y),.008*s,.15*s),bevel=.011)
    for h in (-1,1):
        pos=cheek+h*.04*u+.018*ex
        hardware.boss(pos,ex,.023,.009,k.seal,n=12)
        hardware.boss(pos+ex*.012,ex,.016,.017,k.flats if h<0 else k.tie,n=6,rim=.002)
    # The wire emerges on the dull side of the joint. The standoff
    # depends on which side of the pivot the other brace bears against.
    run=.043+.009*sin(1.4*q+s)
    jumper(k,F,'Downlock wire',[origin+Y*.009,
           origin+Y*.046+z*(run*.76),knee+ex*.117+u*.091+z*(run+.014),
           cheek+ex*.038+z*.025+u*.043,cheek+ex*.023+u*.04],k.tie,.0052)
    trunnion=Vector((s*.833,-2.081,1.558))
    for d,r,w,m,n in ((.084,.073,.068,k.tie,14),(.124,.051,.026,k.flats,6),
                      (.138,.021,.013,k.snap,10)):
        hardware.boss(trunnion+ex*d,X,r,w,m,n=n,rim=.004)
    # Flat triangular flanges on the apex sit either side of the upper hinge.
    flange=[(-.155,.042),(-.102,.096),(.076,.099),(.186,.003),(.076,-.125),(-.16,-.047)]
    pts=[HINGE+Vector((s*d,y,z)) for d in (.104,.126) for y,z in flange]
    faces=faces_for(6,2,True)+[tuple(reversed(range(6))),tuple(range(6,12))]
    k.mesh('Hinge cheek',pts,faces,k.yoke,F,bevel=.006)
    for y,z in [(-.114,.004),(.123,.004),(.058,-.085)]:
        hardware.boss(HINGE+ex*.13+Y*y+Z*z,ex,.016,.022,k.tie,n=6,rim=.002)


def truss(k,q,F):
    rng=Random(SEED+200+q)
    hardware=Fittings()
    knuckle=FOOT.lerp(HINGE,.305)
    pair=lambda name:sorted(items(F,name),
           key=lambda ob:ob.location.x if ob.location.length else ob.data.vertices[0].co.x)
    # Record before replacing meshes. Each pair has one inboard and outboard
    # return, insulated with the reflecting film on the tube nearest the engine.
    rods={name:pair(name) for name in ('Lower folding truss','Diagonal','Upper outrigger',
                                       'Brace insulation','Secondary brace')}
    knees=[]
    for index,s in enumerate((-1,1)):
        knee=Vector((s*KNEE_X,KNEE_Y,KNEE_Z))
        knees.append(knee)
        a=Vector((s*.83,-2.053,3.035))
        b=Vector((s*.83,-2.054,1.61))
        brackets(k,F,hardware,knee,s,q)
        tag=2*q+index
        lower=strut_wrap(k,F,rng,rods['Lower folding truss'][index],b,knee,
                   .067,k.film if q%2 else k.deep,29,.1)
        diag=strut_wrap(k,F,rng,rods['Diagonal'][index],b,HINGE,.082,
                        k.red if tag in (1,4,7) else k.deep,40,.087,-.039)
        arm=strut_wrap(k,F,rng,rods['Upper outrigger'][index],a,HINGE,.116,k.blanket,32,.128,-.034)
        strut_seam(k,F,arm,a,HINGE,1.78+tag*2.1,k.border,tag)
        strut_seam(k,F,diag,b,HINGE,2.91+tag*1.62,k.ochre,tag)
        strut_seam(k,F,lower,b,knee,4.3+tag*.99,k.grey if q%2 else k.red,tag)
        # Long taped lap and the folded-back amber at each end.
        for p,end,r,t in ((a,HINGE,.118,.208),(b,HINGE,.085,.10),(b,HINGE,.079,.89),
                          (b,knee,.07,.191)):
            D=(end-p).normalized()
            here=p.lerp(end,t+rng.uniform(-.014,.014))
            hardware.boss(here,D,r+.005,rng.uniform(.022,.055),
                          k.amber if t!=.208 else k.copper,n=18,rim=.0025)
        tilt=(knuckle-knee).normalized()
        trans=.49+rng.uniform(-.092,.096)
        join=knee.lerp(knuckle,trans)
        # The black inboard half of the sleeve terminates in the nickel jacket.
        # Extra pleats sit just inboard of the mechanical shoulders.
        rows=strut_wrap(k,F,rng,rods['Secondary brace'][index],join-.026*tilt,
                        knuckle,.065,k.grey if q==3 else k.nickel,29,.124,.039)
        charcoal=strut_wrap(k,F,rng,rods['Brace insulation'][index],knee,join,
                   .072,k.smoke,22,.092)
        strut_seam(k,F,charcoal,knee,join,1.09+.83*tag,k.border,tag)
        strut_seam(k,F,rows,join,knuckle,.7+tag*1.31,k.tie,tag)
        if q==3 and not index:
            folded_nickel(k,F,join,tilt)
        for offset,depth,r,m in ((-.042,.022,.077,k.ink),(-.013,.032,.074,k.tie),
                                 (.022,.018,.071,k.tape)):
            hardware.boss(join+offset*tilt,tilt,r,depth,m,n=20,rim=.002)
        for d,depth,r,m in ((.151,.086,.079,k.legsilver),(.184,.026,.082,k.snap),
                            (.238,.015,.074,k.tape)):
            hardware.boss(knuckle-tilt*d,tilt,r,depth,m,n=20,rim=.0025)
        start=knee.lerp(join,.24+.032*sin(tag))
        hardware.boss(start,tilt,.079,.045,k.copper,n=18,rim=.002)
        hardware.boss(start+tilt*.026,tilt,.078,.011,k.tie,n=18,rim=.002)
        # The tab catches the sleeve edge. Its end is pressed into the folds.
        tabs=[[p+((p-join)-tilt*(p-join).dot(tilt)).normalized()*(.0019 if l else -.00015)
               for p in r[4:8]] for l,r in enumerate(rows[3:8])]
        skin(k,F,'Nickel tab',tabs,k.knife if index else k.amber)
        # Two flat faces on the pressure collar, above the lock pin.
        here=knuckle-tilt*.157
        flat=tilt.cross(Z).normalized()
        for h in (-1,1):
            axis=h*flat
            hardware.boss(here+axis*.08,axis,.029,.018,k.flats,n=12,rim=.003)
            hardware.boss(here+axis*.092,axis,.018,.014,k.snap,n=6,rim=.002)
    cross=items(F,'Cross tube')[0]
    strut_wrap(k,F,rng,cross,knees[0],knees[1],.05,k.film if q%2 else k.deep,48,.076)
    for i in range(4):
        p=Vector(((-.733,-.392,.245,.739)[i]+rng.uniform(-.062,.062),KNEE_Y,KNEE_Z))
        hardware.boss(p,(1,rng.uniform(-.09,.09),.04),.054,.025 if i!=1 else .053,
                      k.amber if i!=1 else k.smoke,n=20)
    hardware.finish(k,F,'Landing gear locks')


def pad_skin(k,q,pad):
    body=items(pad,'Pad blanket')[0]
    sole=items(pad,'Sole')[0]
    rng=Random(SEED+400+q)
    phase=rng.uniform(0,tau)
    d0,slope=PAD_SPLIT[q]
    face=(k.shadow,k.grey,k.dark,k.grey)[q]
    bright=k.mat('Pad foil fold','D6D9D8',.91,.271,noise=43,bump=.00064)
    pale=(k.champagne,k.heel,k.yellow,k.heel)[q]
    body.data.materials[0]=(k.heel,k.gold,k.champagne,k.champagne)[q]
    def edge(x):
        return d0+slope*x+.009*sin(24*x+phase)+.018*exp(-((x+.181)/.076)**2)
    # Ease the radial corrugations into grouped folds with wider flat areas in
    # between. Size remains the original 37 inches, bottom plane remains z=0.
    peaks=[(rng.uniform(0,tau),rng.uniform(.064,.256),rng.uniform(.007,.018),
            rng.uniform(-1.65,1.65),rng.choice((-1.,1.))) for j in range(34)]
    def tuck(r,a,z):
        s=0.
        for phi,w,t,lean,sgn in peaks:
            u=(a-phi+lean*(r-.421)+.69*z+pi)%tau-pi
            s+=t*max(0,1-abs(u)/w)*sgn
        return .016*max(-1,min(1,s/.016))
    # Start from the shared meridian. Keep the centres and measured section
    # but pull the thin folds in clusters, with slack between the crimps.
    par=Random(SEED+445+q)
    rim=body.data.vertices
    profile=[]
    for j in range(len(rim)//PAD_N):
        row=rim[j*PAD_N:(j+1)*PAD_N]
        profile.append((sum(hypot(v.co.x,v.co.y) for v in row)/PAD_N,
                        sum(v.co.z for v in row)/PAD_N))
    broad=creases(par,18)
    gathers=creases(par,47)
    for o in [body]+items(pad,'Folded hem')+items(pad,'Splice'):
        for v in o.data.vertices:
            x,y,z=v.co
            r=hypot(x,y)
            a=atan2(y,x)
            u=base.smooth((r-.176)/.272)
            if o==body and v.index//PAD_N not in (9,10,11):
                R0,Z0=profile[v.index//PAD_N]
                t=min(1,u*1.25)
                h=Z0*4.2+.5
                # Only the central area of a creased field is sampled to
                # avoid a seam in the dark half at the wrap around ±pi.
                ax=.5+.37*cos(a+.87*z)
                ay=.5+.36*sin(a-.49*z)
                w1=broad(ax+z*.77,ay+z*.67)
                w2=gathers(ay-.37*z,ax+h*.07)
                r=R0+.40*(r-R0)+t*min(.012,max(-.013,.008*w1+.006*w2))
                z=Z0+.63*(z-Z0)+t*min(.006,max(-.006,.006*w1-.008*w2))
            a+=u*(.019*sin(8*a+phase)+.025*cos(3*a+phase)+.012*sin(10*a+z*13))
            fold=tuck(r,a,z)
            r+=u*(.003*sin(12*a+z*28)+.005*cos(19*a-phase-z*12)+.84*fold)
            z+=u*min(1,(.10+z)*31)*.49*fold
            if r>.451:
                r=min(PAD_LIMIT,.451+(r-.451)*.645)
            z+=u*(.0046*sin(9*a+28*z+phase)+.002*cos(24*a+z*17))
            # The pressure disc closes the centre, with a small stand-off
            # for the folded ply over it. Curl the gold round the rim and
            # pinch the outer return into short irregular radial scallops.
            z=max(-.084 if r<.283 else -.094,z)
            if o==body and .29<r<.452 and z<.012:
                z+=.009*(abs(sin(9*a+phase+19*r+sin(a*13)))-.6)
                z+=.006*sin(3*a+phase)*cos(15*a-33*r)
                z=max(z,-.096)
            v.co=(r*cos(a),r*sin(a),z)
        o.data.update()
        o.data.materials.append(face)
        o.data.materials.append(bright)
        for f in o.data.polygons:
            x,y,z=f.center
            if y>edge(x):
                f.material_index=1 if y>edge(x)+.025 else 2
        if o==body:
            planes(o,.56)
    # Fold the outer sheet under onto the pressure disc. Give the metallic
    # return a few broad interruptions where it was worked flat by hand.
    localize(sole)
    n=102
    rows=[]
    pulls=[(par.uniform(-pi,pi),par.uniform(.073,.279),par.uniform(-1.5,1.5),
            par.uniform(.002,.007)) for i in range(13)]
    for j in range(18):
        row=[]
        for i in range(n):
            a=(i+rng.uniform(-.2,.2))*tau/n
            r=.294*(j+.012+(rng.uniform(-.24,.24) if 0<j<17 else 0))/17.012
            r+=.007*sin(a*4+phase)*(j/17)**3
            x,y=r*cos(a),r*sin(a)
            u,v=x/.63+.5,y/.63+.5
            z=-.095+.0043*broad(u,v)+.0032*gathers(v,u)
            z+=.0018*sin(x*42-21*y+phase)+rng.uniform(-.00075,.00075)*j/17
            for angle,width,taper,h in pulls:
                s=abs((a-angle+(r-.213)*taper+pi)%tau-pi)
                z+=h*max(0,1-s/width)*base.smooth((r-.11)/.14)
            z=max(-.099,min(z,-.086))
            if j==16:
                z=-.099+.0011*cos(6*a+phase)+.00076*cos(a*13)
            if j==17:
                z=-.092+.002*sin(8*a+phase)
            z=max(-.10,z)
            row.append((x,y,z))
        rows.append(row)
    # Centre disc and turn-back.
    rows.append([(x,y,-.079) for x,y,z in rows[-1]])
    planes(skin(k,pad,'',rows,pale,True,renew=sole),.41)
    sole.data.materials.append(face)
    sole.data.materials.append(k.lap)
    sole.data.materials.append(k.dark)
    for f in sole.data.polygons:
        x,y,z=f.center
        if y>edge(x):
            f.material_index=1
        if f.index//n==16:
            f.material_index=3 if y>edge(x) else 2
    # Fit overlap and short cross tabs to the actual pressure bead, even
    # at the two places where the two curved sheets lap round one another.
    verts,faces=[],[]
    for o in (body,sole):
        start=len(verts)
        verts.extend([v.co.copy() for v in o.data.vertices])
        faces.extend([tuple(ix+start for ix in f.vertices) for f in o.data.polygons])
    cover=BVHTree.FromPolygons(verts,faces)
    def pressed(x,y,d):
        p,_,_,_=cover.ray_cast(Vector((x,y,-.14)),Z,.21)
        return (x,y,max(-.1,(p.z if p is not None else -.093)-d))
    tape=[]
    for j in range(57):
        x=-.419+.838*j/56
        tape.append([pressed(x,edge(x)+v,d) for v,d in
                     ((-.023,-.001),(-.013,.002),(.007,.004),(.014,.003),(.02,-.001))])
    strip=skin(k,pad,'Heel overlap',tape,k.lap if q%2 else k.grey)
    strip.data.materials.append(k.dark)
    for f in strip.data.polygons:
        if f.index%4==2:
            f.material_index=1
    for h,xx in enumerate((-.329,par.uniform(-.225,-.099),.304)):
        run=[]
        amp=par.uniform(-.29,.26)
        for j in range(9):
            dy=.138*(j/8-.5)
            x=xx+amp*dy
            run.append([pressed(x+u,edge(x)+dy,.005 if 0<j<8 else -.001)
                        for u in (-.021,0,.022)])
        skin(k,pad,'Heel tie',run,k.knife if h!=1 else k.amber)
    # Press the surplus radial tucks back over the perimeter of the heel
    # before closing the cover. Short tapered ends, a double thickness
    # across each corner and bare pressure-disc film between the tucks.
    rolls=Random(SEED+608+q)
    for j,ang in enumerate((.53,1.32,2.62,3.73,4.18,5.35)):
        ang+=rolls.uniform(-.16,.16)
        w=rolls.uniform(.174,.39) if j!=3 else .123
        skew=rolls.uniform(-.12,.18)
        r0=rolls.uniform(.179,.236)
        r1=rolls.uniform(.359,.407)
        a0=rolls.uniform(-.28,.23)
        fold=[]
        for i in range(13):
            v=i/12
            row=[]
            for h in range(15):
                u=h/7.-1
                r=r0+(r1-r0)*v+.029*abs(u+a0)*(1-v)+.016*u
                a=ang+u*w*(.68+.32*v)+skew*v
                x,y=r*cos(a),r*sin(a)
                pressure=.0032+.005*max(0,1-abs(u-.46*v+a0)*3.8)
                lift=pressure*min(1.,(1-abs(u))*12,i,12-i)
                row.append(pressed(x,y,lift if lift else -.0012))
            fold.append(row)
        sheet=(k.shadow,k.dark,k.grey)[j] if j<3 else (k.ochre,k.lap,k.heel)[j-3]
        tab=planes(skin(k,pad,'Pressed heel fold',fold,sheet),.54)
        tab.data.materials.append(face if j<3 else k.red)
        for p in tab.data.polygons:
            if (p.index%14==(1 if j%2 else 12)) or p.index//14==1:
                p.material_index=1
    # The rim gets short folded-over patches at the ends of the radial seam.
    # A narrow pale line belongs only to the fold that turns into the dish.
    for n in (12,50,132,191):
        start=n+rng.randrange(-7,7)
        span=rng.randrange(5,13)
        strip=[]
        for j in range(5,15):
            l=[]
            for i in range(span):
                p=body.data.vertices[j*PAD_N+(start+i)%PAD_N].co.copy()
                r=hypot(p.x,p.y)
                e=Vector((p.x/r,p.y/r,0))
                lift=.003+.001*sin(7*i+phase)
                p+=e*min(lift,PAD_LIMIT-r)
                p.z+=lift*(j-8)*.4
                l.append(p)
            strip.append(l)
        skin(k,pad,'Heel return',strip,k.ochre if n>100 else bright)
    # Tuck angular folds inboard of the socket. No change to the ball or
    # the shaft. Nickel fasteners and stepped compression seal are retained.
    g=Fittings()
    g.boss((0,0,.131),Z,.087,.019,k.tie,n=28,rim=.004)
    for j in range(6):
        a=tau*(j+.5)/6
        c=Vector((.15*cos(a),.15*sin(a),.018))
        g.boss(c,Z,.016,.012,k.snap if j%2 else k.knife,n=8)
    g.finish(k,pad,'Dish clamp')


def contact_probe(k,q,pad,pivot):
    rng=Random(SEED+500+q)
    # Reinforcement saddle clamps the hinge to the underside and carries the
    # aligned green indicators. The forward foot is intentionally left clear.
    pos=pivot.location.copy()
    saddle=Fittings()
    k.box('Probe bed',pos+Z*.006,(.131,.132,.025),k.snap,pad,(.21,0,.0),bevel=.007)
    for s in (-1,1):
        c=pos+s*.052*X
        k.box('Probe hinge ear',c,(.018,.109,.074),k.tie,pad,(.13,0,.0),bevel=.006)
        saddle.boss(c+X*s*.012,X,.026,.014,k.flats,n=12,rim=.003)
        saddle.boss(c+X*s*.024,X,.016,.017,k.knife,n=6,rim=.002)
        for side in (-1,1):
            saddle.boss(c+Y*side*.045-Z*.018,Z,.009,.016,k.tie,n=6)
    # Free length to fold the probe back on its saddle. Both ends are
    # captured. Do not connect anything to the empty ladder foot.
    side=1 if q==1 else -1
    pick=pos+X*(side*.058)+Z*.001
    ferrule=pos+X*(side*.169)+Y*.022+Z*.038
    jumper(k,pad,'Contact lead',[pick,pick+X*(side*.022)-Z*.039,
        pick+X*(side*.071)-Z*(.046-.004*q)+Y*.008,
        ferrule-Z*.043-Y*.008,ferrule],k.ink,.0082)
    saddle.boss(ferrule-Z*.009,Z,.019,.031,k.knife,n=8,rim=.003)
    saddle.boss(pick-X*(side*.013),X,.025,.026,k.oxide,n=10)
    saddle.finish(k,pad,'Probe deployment pin')
    # Double fold at the upper end of the film. Two corners snag where the
    # film wraps back on itself over the locking collar.
    k.box('Lock keeper',(0,-.023,-.16),(.039,.008,.031),
          mat('Probe alignment'),pivot,bevel=.002)
    rows=[]
    count=20
    snag=q in PROBE_TUCK
    a0=(0,1.32,2.29,3.41)[q]+rng.uniform(-.06,.06)
    for j in range(9):
        h=j/8
        row=[]
        for i in range(count):
            a=i*tau/count
            bent=base.smooth(h)*max(cos(a-a0),0)**5 if snag else 0
            z=-.232+h*.157+.031*bent
            r=.021+.009*h+.028*bent+.003*sin(a*6+j*.52)+rng.uniform(-.002,.002)
            row.append((r*cos(a),r*sin(a),z))
        rows.append(row)
    # Leave the indicator visible in the opening.
    rows=[r[1:15] for r in rows]
    boot=planes(skin(k,pivot,'Hinge tuck',rows,k.ochre if q==2 else k.gold),.53)
    boot.data.materials.append(k.grey)
    boot.data.materials.append(k.red)
    for f in boot.data.polygons:
        if f.index//13>=6:
            f.material_index=1
        elif f.index%13==11:
            f.material_index=2
    # The long probe is 32 mm across. Just the wraps and switch project
    # outside the tube, and the end is exactly at the specified length.
    tip=items(pivot,'Reed switches')[0]
    tip.location.z=-PROBE_LENGTH+.055
    g=Fittings()
    for j,z in enumerate((-.224,-.303,-.358,-.826,-1.239,-1.572,-1.61,-1.665)):
        width=rng.uniform(.009,.027)
        g.boss((0,0,z),(.03,.04,1),.018 if j<6 else .0245,width,
               k.tie if j in (0,4,6) else k.amber,n=12)
    g.boss((0,0,-PROBE_LENGTH+.008),Z,.024,.016,k.polish,n=14,rim=.003)
    g.finish(k,pivot,'Switch tip and tape')
    k.tube('Switch cable',[(.025,.008,-.202),(.024,.016,-.236),(.01,.014,-.278),
                       (.009,.013,-.318),(.011,.01,-.36)],.003,k.ink,pivot)


def ladder(k,front):
    # Keep the original measured rails and rung centres. The case and the
    # plaque are still closed. Catch a fine line on each ribbed rung end.
    hardware=Fittings()
    satin=k.mat('Rail channel','D4D5D1',.72,.384,noise=26,bump=.000078)
    for o in items(front,'Rung')+items(front,'Standoff'):
        o.active_material=satin
    for rail in items(front,'Ladder rail'):
        s=rail.location.x/.254
        rail.active_material=k.polish
        # Thin returns on the extruded rails. A low satin channel separates
        # their brighter rounded margins in the edge-on view.
        k.box('Rail web',(.268*s,-.201,-1.256),(.0034,.031,1.913),k.dark,front,
              bevel=.0011)
        for z in (-.335,-1.976):
            k.box('Ladder bracket',(.254*s,-.198,z),(.038,.052,.064),
                  k.snap,front,bevel=.004)
        for j in range(LADDER_RUNGS):
            z=-.34-.229*j
            hardware.boss((.225*s,-.20,z),X,.021,.032,k.knife,n=14,rim=.002)
            hardware.boss((.269*s,-.20,z),X,.0145,.011,k.knife,n=14,rim=.0015)
            # Swaged end. The thin bevel faces the Moon as the rail
            # passes edge on. The recessed pin head stays dark.
            hardware.rod((.273*s,-.2,z),(.278*s,-.2,z),.0135,k.polish,14,r2=.008)
            hardware.boss((.278*s,-.2,z),X,.006,.002,k.flats,8)
        k.tube('Rail bead',[(.266*s,-.223,z) for z in (-2.212,-.307)],.003,k.polish,front)
    # The 1.2 m steel U-channel holding the flag kit. Turn both long
    # edges back on themselves. Shallow oil-canning between the clamps
    # breaks the straight sky reflection on the side facing camera.
    case=items(front,'Flag kit shield')[0]
    steel=k.mat('Formed stainless','A6A5A2',.88,.203,noise=10,bump=.000064)
    section=[(-.26,-.159),(-.274,-.163),(-.278,-.161),(-.28,-.156),
             (-.277,-.145),(-.276,-.115),(-.273,-.092),(-.268,-.085),
             (-.263,-.081),(-.208,-.081),(-.2,-.083),(-.194,-.088),
             (-.194,-.158),(-.197,-.162),(-.209,-.159)]
    shell=[]
    for i in range(37):
        t=i/36
        z=-1.845+1.2*t
        pull=sin(pi*t)*sin(2*pi*(t+.07))*.0043
        shell.append([(x-abs(pull)*sin(j*.45),y+pull*cos(2+j*.37),z)
                      for j,(x,y) in enumerate(section)])
    cover=planes(skin(k,front,'Flag case channel',shell[::-1],steel),.27)
    cover.data.materials.append(k.polish)
    for f in cover.data.polygons:
        if f.index%(len(section)-1) in (2,6,7,12):
            f.material_index=1
    for strap in items(front,'Shield strap'):
        z=strap.location.z
        strap.active_material=k.dark
        hardware.boss((-.283,-.148,z),X,.017,.017,k.flats,n=6,rim=.002)
        hardware.boss((-.292,-.148,z),X,.009,.005,k.tie,n=12,rim=.001)
        k.box('Channel clip',(-.281,-.13,z),(.006,.092,.029),k.snap,front,
              (.04 if z<-1 else -.018,0,0),bevel=.0025)
    hardware.finish(k,front,'Rail fasteners')
    case.active_material=k.legsilver
    for s in (-1,1):
        k.box('Case return',(-.235,-.127,-1.245+.6*s),(.083,.087,.029),
              k.knife,front,bevel=.009)


def shoes(k):
    for q,label in enumerate(LEGS):
        pad=obj(label+' pad joint')
        pad_skin(k,q,pad)
        if q:
            contact_probe(k,q,pad,obj(label+' Probe pivot'))
        else:
            ladder(k,obj(label+' primary'))


def pressed_panel(k,P,o,corners,m,nu,nv,rng,height,crisp,anchor=()):
    """An unevenly tensioned sheet. Long creases radiate from the edges,
    tight ones from fixing points. Re-use the sidewall outline at each hem.
    """
    a,b,c,d=map(Vector,corners)
    normal=(b-a).cross(d-a).normalized()
    points=[((x-a.x)/(b.x-a.x),(z-a.z)/(d.z-a.z)) for x,z in anchor]
    rho=creases(rng,13,points)
    p=rng.uniform(0,pi)
    rows=[]
    for j in range(nv+1):
        row=[]
        for i in range(nu+1):
            u=(i+(rng.uniform(-.342,.342) if 0<i<nu else 0))/nu
            v=(j+(rng.uniform(-.342,.342) if 0<j<nv else 0))/nv
            wind=min(1,min(u,v,1-v,1-u)*13)
            loc=a.lerp(b,u).lerp(d.lerp(c,u),v)
            r=rho(u,v)
            r+=.42*sin(u*9-v*7+p)+.23*cos(10*u+12*v-p)
            r+=.18*abs(sin(32*u+5*v+p))-.14
            r+=rng.uniform(-.094,.094)
            if height>.03:
                # A few long straight pulls on the metallic Kapton.
                # Sharply divided flats remain between the high ridges.
                t1=abs(.83*u-v+.092)
                t2=abs(.47*v+u-.781)
                r+=.94*max(0,1-t1/.126)-.69*max(0,1-t2/.109)
            elif anchor:
                r+=.36*max(0,1-abs(v+.43*u-.47)/.071)
            delta=height*wind*(r+.1)
            for U,V in points:
                t=sqrt((u-U)**2+(.64*(v-V))**2)
                delta+=wind*height*(.38*exp(-((t-.058)/.026)**2)-1.31*exp(-(t/.042)**2))
            row.append(loc+normal*delta)
        rows.append(row)
    cut_sheet(k,P,o.name,rows,m,rng,o,crisp)
    return rows


def side_blanket(k,P,j):
    _,o,_=sorted(items(P,'Insulation'),key=lambda x:x.data.vertices[0].co.z)
    odd=j%2
    rng=Random(SEED+900+j)
    a=HW
    y=-AP
    corners=[(-a,y,1.72),(a,y,1.72),(a,y,3.075),(-a,y,3.075)]
    W,H=SIDE_N
    body=k.blanket if odd else k.yellow if j==6 else k.film
    rows=pressed_panel(k,P,o,corners,body,W,H,rng,
                       .013 if odd else .041,.28 if odd else .64)
    if not odd:
        if j in (0,4,6):
            folded_lap(k,P,rows,6,28,2,9,-Y,k.film if j==6 else k.ochre,
                       k.lap,.021,SEED+j+1004)
            folded_lap(k,P,rows,20,40,32,25,-Y,k.ochre if j==6 else k.yellow,
                       k.deep,.032,SEED+j+1001)
        # Copper tabs straddle several folds, drawn taut at the corner blocks.
        for i,l in ((3,7),(W-6,5),(2,H-7),(W-6,H-8)):
            p=[[rows[v][u]-Y*(.0024 if u!=i else -.0002) for u in range(i,i+4)] for v in (l,l+1)]
            skin(k,P,'Corner fold',p,k.amber)
        # Compressed lower edge over the perimeter beam.
        girder=items(P,'Floor girder')[0]
        strut_wrap(k,P,rng,girder,Vector((-a,y,1.50)),Vector((a,y,1.50)),
                   .076,k.deep,41,.097)
    # A pressed cap folded down over the corner, not a rod.
    tape=items(P,'Tape splice')[0]
    localize(tape)
    strip=[]
    for n in range(37):
        t=n/36
        h=1.587+1.642*t
        b=.005*sin(20*t+j)+rng.uniform(-.005,.005)
        strip.append([(-a+x+b,y+z+b,h+rng.uniform(-.005,.005)) for x,z in
                      ((-.033,.032),(-.035,.021),(-.009,-.007),(.011,-.009),(.031,-.002),(.044,.009))])
    planes(skin(k,P,'',strip,k.amber,renew=tape),.45)
    for n in (2,13,26,34):
        x=-a+rng.uniform(.012,.024)
        h=1.587+n/36*1.64
        k.box('Apron corner tab',(x,y-.011,h),(.092,.009,.028 if n!=26 else .046),
              k.film if n==26 else k.tape,P,(.09,rng.uniform(-.18,.18),.056),bevel=.003)
    if not odd:
        pin_tabs(k,P)
        return
    # Existing powered equipment closures. Flatten the fixed surround and
    # let the dark material break only along the edges and around fasteners.
    for n,flap in enumerate(items(P,'Flap')):
        vs=flap.data.vertices
        v=tuple(vs[p].co for p in (0,11,95,84))
        stock=k.apron if not n else k.blanket
        sheet=pressed_panel(k,P,flap,v,stock,24,12,rng,.01,.34)
        if j in (5,7) and n in (0,1):
            folded_lap(k,P,sheet,2,22,7,1,-Y,k.apron if n else k.border,
                       k.blanket,.02 if n else .031,SEED+j*31+n)
    if j==5:
        lid=items(P,'Equipment bay seal')[0]
        v=lid.data.vertices
        corners=[v[p].co.copy() for p in (0,19,259,240)]
        rows=pressed_panel(k,P,lid,corners,k.apron,54,37,rng,.011,.36,EAR_DENTS)
        for x,z in EAR_DENTS:
            c=min((p for line in rows for p in line),key=lambda p:(p.x-x)**2+(p.z-z)**2)
            k.cyl('Recessed snap',c,.022,.018,k.snap,P,(pi/2,0,0),n=16,bevel=.003)
            k.cyl('Snap core',c-Y*.011,.011,.006,k.smoke,P,(pi/2,0,0),n=6)
        # Short gold tape tabs curl slightly across the dark flap. No print.
        for i,h,n in ((0,4,3),(0,17,4),(6,1,2),(20,23,2),(32,11,3),(41,6,3),
                      (40,16,4),(27,2,2),(14,17,2)):
            strip=[[rows[v][u]-Y*(.0028+rng.uniform(-.0005,.0005) if u!=i else -.00025)
                    for u in range(i,i+n+1)]
                   for v in (h,h+1)]
            skin(k,P,'Lid tab',strip,k.tape if i%3 else k.amber)
        # Two slim plies meet below a folded lip. This is a closure, not
        # a hinged/open doorway. Pressed shim tabs lie flush under it.
        for start,end,h in ((0,23,30),(24,51,30),(6,19,12)):
            border=[]
            for dz in (-.002,.002,.016):
                border.append([rows[h][u]-Y*(.0025+(.0015 if dz==.002 else 0))+Z*dz
                               for u in range(start,end+1)])
            skin(k,P,'Turned door seam',border,k.smoke)
        for i,h in [(1,4),(14,34),(53,6),(52,31),(33,34),(27,2),(45,19)]:
            k.cyl('Apron button',rows[h][i]-Y*.006,.008,.013,k.snap,P,(pi/2,0,0),n=10)
        # The taped rectangular seam kinks under the overlapping tabs.
        rim=items(P,'Closure strip')[0]
        rim.data.bevel_depth=.006
        rim.active_material=k.amber
    # Tie the seed's corner tabs down. The top of each overlap faces the jets.
    for tab in items(P,'Tab'):
        x,y,h=tab.location
        tab.location.y=-2.066 if h<1.79 else (-2.095 if h<3 else -2.08)
        tab.scale.x=rng.uniform(.68,1.34)
        tab.scale.z=rng.uniform(.82,1.46)
    pin_tabs(k,P)
    if j==7:
        items(P,'Quad IV flag')[0].location.y=-2.1054
    if j==1:
        for text in items(P,'Quad I'):
            text.location.y=-2.1124


def pin_tabs(k,P):
    """Press the straight tape stock onto the actual folded blankets.
    Project the tabs that bridge two panels onto whichever layer is on top.
    Coordinates are local to the bay and no modifiers survive the operation.
    """
    verts=[]
    faces=[]
    for stem in ('Insulation','Flap','Equipment bay seal','Tape splice','Heat skirt'):
        for sheet in items(P,stem):
            start=len(verts)
            verts.extend(v.co[:] for v in sheet.data.vertices)
            faces.extend(tuple(i+start for i in f.vertices) for f in sheet.data.polygons)
    cover=BVHTree.FromPolygons(verts,faces)
    for tag in ('Tab','Apron corner tab','Stencil'):
        for tab in items(P,tag):
            u0,_,v0=tab.location
            du=abs(tab.data.vertices[0].co.x)*tab.scale.x
            dv=abs(tab.data.vertices[0].co.z)*tab.scale.z
            a=tab.rotation_euler.y
            lines=[]
            for v in (-dv,0,dv):
                row=[]
                for i in range(11):
                    u=du*(i/5-1)
                    x=u0+u*cos(a)+v*sin(a)
                    z=v0+v*cos(a)-u*sin(a)
                    xcut=max(-HW-.024,min(HW,x))
                    p,_,_,_=cover.ray_cast(Vector((xcut,-2.206,z)),Y,.32)
                    depth=p.y if p is not None else -AP
                    y=depth-.0016
                    if i in (0,10):
                        y+=.0019
                    if x<-HW-.024:
                        y+=(-HW-.024-x)*1.42
                    row.append((x,y,z))
                lines.append(row)
            m=tab.active_material
            localize(tab)
            tab.scale=(1,1,1)
            tab.modifiers.clear()
            # This box may be used again in a later bay, release its cache key.
            if tag=="Apron corner tab":
                k.cache={key:value for key,value in k.cache.items() if value!=tab.data}
            skin(k,P,'',lines,m,renew=tab)


def landing_radar(k,D):
    """The landing radar is on the far aft half. Keep its flat face pale,
    with a thin dark return on a flanged nickel shield and two tilt pivots."""
    case=obj('Landing radar')
    face=obj('Landing radar plate')
    radar=k.empty('Radar yoke',case.location.copy(),case.rotation_euler.copy(),D)
    hardware=Fittings()
    k.box('Radar face seal',(0,0,-.172),(.643,.579,.028),k.smoke,radar,bevel=.009)
    face.parent=radar
    face.location=(0,0,-.194)
    face.rotation_euler=(0,0,0)
    k._bevel(face,.004)
    face.active_material=k.mat('Radar cover','D6D2BC',.16,.42,noise=31,bump=.00021)
    for s in (-1,1):
        k.box('Radar frame',(s*.31,0,-.195),(.024,.584,.036),k.knife,radar,bevel=.004)
        k.box('Radar frame',(0,s*.286,-.195),(.618,.021,.036),k.tie,radar,bevel=.004)
        for n in range(7):
            hardware.boss((s*.309,.517*(n/6-.5),-.217),Z,.008,.011,k.flats,n=8)
        hardware.boss((s*.339,0,.018),X,.096,.081,k.tie,n=24,rim=.008)
        hardware.boss((s*.379,0,.018),X,.065,.036,k.smoke,n=20,rim=.007)
        hardware.boss((s*.399,0,.018),X,.031,.025,k.flats,n=6,rim=.003)
        for h in (-1,1):
            a=Vector((.333*s,0,.029))
            b=Vector((.33*s,h*.158,.346))
            hardware.rod(a,b,.029,k.tie,n=14)
    # A folded standoff under the shield. The accordion returns light along
    # the two rails, the rest of the unprinted housing stays quite dark.
    for i in range(11):
        x=-.266+.053*i
        hardware.rod((x,-.295,.136),(x,-.295,-.129),.01,k.yoke,n=8)
    hardware.finish(k,radar,'Radar cradle')
    k.box('Radar shield',(-.001,-.292,.004),(.599,.022,.293),k.nickel,radar,bevel=.01)
    for z in (-.114,.106):
        k.box('Shield spine',(0,-.307,z),(.614,.023,.019),k.tie,radar,bevel=.005)
    # Bare face, straight seam. No logos or stencilling.
    for u in [-.151,.152]:
        k.box('Radar panel parting',(u,0,-.207),(.004,.547,.002),k.yoke,radar)
    k.tube('Pivot jumper',[(-.342,.135,.084),(-.404,.124,.101),
             (-.419,.089,.056),(-.414,.041,.023),(-.376,.025,.009)],.008,k.ink,radar)


def fair_guards(k,D):
    """Keep each jet side, angle, frame, gap, and bottom of the factory
    guard. Wrinkle the silver side and land the supports on the outriggers.
    All positions here are in the deflector's radial frame.
    """
    facing=k.mat('Silver deflector backing','57575A',.81,.396,noise=28,bump=.00067)
    railmat=k.mat('Silver binding','ACAFAA',.71,.322,noise=22,bump=.00014)
    for q,W in enumerate(sorted(items(D,'Deflector'),key=lambda o:atan2(o.location.y,o.location.x))):
        guard=next(o for o in items(W,'Plume guard') if o.active_material==k.nickel)
        rng=Random(SEED+600+q)
        wrinkle=creases(rng,22,((.08,.16),(.85,.29),(.27,.97),(.81,.78)))
        rows=[]
        N,M=GUARD_N,GUARD_V
        for j in range(M+1):
            row=[]
            for i in range(N+1):
                u=(i+(rng.uniform(-.34,.34) if i and i<N else 0))/N
                v=(j+(rng.uniform(-.38,.38) if j and j<M else 0))/M
                h=1.185*v
                r=base.interp(h,((0,.916),(.6,.592),(1.185,.301)))
                a=(2*u-1)*.4096
                x=.313+r*(cos(a)-1)-.176*h
                edge=min(1,min(u,1-u,v,1-v)*13)
                rise=GUARD_AMP[q]*(wrinkle(u,v)+.54*sin(13*u+4*v)+rng.uniform(-.13,.13))
                crease=.005*sin(21*u+2.5*v)*sin(v*pi)
                # Draw the sheet into the side rails. A pair of much
                # longer creases spans the silver face between them.
                s1=.51+.07*sin(4*q)
                s2=.99-.48*v-.09*cos(3*q)
                crease+=.013*max(0,1-abs(u-s1-.18*v)/.149)*sin(v*pi)
                crease-=.006*max(0,1-abs(u-s2)/.128)
                x+=edge*max(-.0055,rise+crease+.006)
                row.append(Vector((x,r*sin(a),h)))
            rows.append(row)
        cut_sheet(k,W,'',rows,facing,rng,guard,.34)
        for line in (rows[0],rows[-1]):
            k.tube('Fold on guard lip',line,.0075,railmat,W)
        # Rolled-in edge strips and pairs of clinches. These are not holes.
        fittings=Fittings()
        for i in (0,N):
            nxt=1 if not i else N-1
            rail=[[row[i]+X*.009,row[i].lerp(row[nxt],.76)+X*.004] for row in rows]
            skin(k,W,'Lapped rail',rail,railmat)
            for l in range(1,M,3):
                c=rows[l][i]
                fittings.boss(c+X*.007,X,.006,.012,k.flats if l%2==1 else k.tie,n=8)
            for l in (1,M-1):
                c=rows[l][i]
                k.box('Baffle lug',c,(.046,.045,.049),k.yoke,W,(0,.03,.2),bevel=.007)
                fittings.boss(c+X*.023,X,.014,.013,k.knife,n=6,rim=.002)
        basis=W.matrix_basis.copy()
        inv=basis.inverted()
        for part in ('Truss','X brace','Deflector support'):
            for rod in items(W,part):
                # Seed rod is a rotated Z cylinder, midpoint at rod.location.
                c=rod.location.copy()
                axis=rod.rotation_quaternion@Z
                r=rod.data.vertices[0].co
                original=c+axis*r.z
                foot=original.copy()
                tip=c-axis*r.z
                if part!='Deflector support':
                    # Find the landing point on the nearest load-carrying arm.
                    candidates=[]
                    for l in range(len(LEGS)):
                        turn=Quaternion(Z,pi*l/2)
                        for s in (-1,1):
                            a=inv@(turn@Vector((s*.83,-2.053,3.035)))
                            b=inv@(turn@HINGE)
                            t=(original-a).dot(b-a)/(b-a).length_squared
                            candidates.append(a.lerp(b,max(.005,min(t,.54))))
                    foot=min(candidates,key=lambda p:(p-original).length_squared)
                else:
                    # The central leg goes into the capped apron, at y = -2.06
                    # in the bay's coordinates.
                    foot=original.lerp(tip,.057)
                direction=(tip-foot).normalized()
                rod.location=(tip+foot)*.5
                rod.rotation_quaternion=direction.to_track_quat('Z','Y')
                rod.scale.z=(tip-foot).length/(tip-original).length
                pin=foot+direction*(.121 if part!='Deflector support' else .066)
                fittings.boss(pin,direction,.03,.093,k.tie,n=14,rim=.004)
                fittings.boss(pin+direction*.029,direction,.031,.017,k.amber,n=12)
                fittings.boss(tip-direction*.045,direction,.02,.069,k.snap,n=12,rim=.003)
        fittings.finish(k,W,'Guard fixings')


def build():
    with base.package('SKIRT') as col:
        base.seed('SKIRT')
        k=shared._Kit(PREFIX)
        k.collection=col
        pivot=obj('DPS gimbal')
        tune_film(k)
        leg_stock(k)
        cut_stock(k)
        steer(pivot)
        nozzle(k,pivot)
        clamp(k,pivot)
        underdeck(k)
        leg_gear(k)
        shoes(k)
        for j in range(BAYS):
            side_blanket(k,obj('Bay %d'%j),j)
        landing_radar(k,obj('Descent'))
        fair_guards(k,obj('Descent'))
