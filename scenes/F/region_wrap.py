"""LM-5 descent stage. Panels and splices in WRAP_Bay coordinates.
s spans one face left to right, d is outward from the nominal bay wall.
All lengths in metres. The join at +/-H is a mitre. Keep the original
WRAP_Bay parents untouched as the underside uses those same frames.

The S3 highlights are specular. WELTS[1] controls the glint below
the lettering at frame 71. The first PULLS entry, the j==0 shoulder
in folds() and the FRONT darts shape the moving reflection behind
the truss. The base shot keys supply the yaw.
"""
import math
from math import pi, tan, sin, cos, radians
import random
import bpy
import numpy as np
import base, shared
from mathutils.bvhtree import BVHTree

SEED = 19690720
BAYS = 8
FIELD_ROWS = 3
APRON_COUNT = 3             # per equipment quadrant
TAB_COUNT = 12              # per equipment quadrant
PIN_COUNT = 6               # per apron
LOWER_DARTS = 7
PICKUP_DARTS = 19          # candidates per outrigger before trimming
A, LOW, TOP = base.APOTHEM, base.LM_FLOOR, base.DECK
H = A * tan(pi/8)
WAIST, BROW = LOW+.14, TOP-.155
STATIONS = (LOW, WAIST, BROW, TOP)
MARKING_Z = 1.972
# Overlap order and fastening points follow the black flight blankets.
# Reconstructed locations. The aprons on the MESA side sit a little higher.
# Each leaf gives its two sides and the two elevations of its loose end.
APRONS = {
  1: ((-.824,-.443,2.747,2.735),(-.467,.497,2.694,2.642),(.464,.827,2.773,2.802)),
  3: ((-.815,-.406,2.696,2.702),(-.445,.459,2.630,2.671),(.424,.816,2.699,2.722)),
  5: ((-.816,-.514,2.835,2.815),(-.536,.308,2.678,2.689),(.270,.823,2.763,2.717)),
  7: ((-.812,-.397,2.783,2.748),(-.436,.380,2.687,2.713),(.352,.817,2.752,2.794)),
}
# Press studs on the black equipment panels. Last pair per bay sit on
# the turned 5 mil bottom edge, above the nickel of the underside.
STUDS = {
    1: ((-.685,2.513),(-.414,2.381),(-.157,2.438),(.158,2.428),
        (.592,2.129),(.654,1.965),(-.592,1.944),(-.104,1.645),(.511,1.656)),
    3: ((-.588,2.077),(-.575,2.385),(-.314,2.54),(.44,2.556),(.566,2.149),
        (.528,1.99),(.702,1.854),(-.372,1.650),(.192,1.629)),
    5: ((-.74,2.051),(-.406,2.598),(.166,2.594),(.725,2.38),
        (.754,1.971),(-.631,1.657),(.434,1.648)),
    7: ((-.64,2.262),(-.713,2.591),(.615,2.42),(.702,2.439),
        (.562,1.9),(-.169,1.639),(.327,1.655)),
}
GUTTER = {1:(.13,.89),3:(.07,.93),5:(.13,.76),7:(.25,.93)}
FLATTENED = {(1,1),(7,0)}
TURNBACKS = {(1,1),(3,2),(7,0)}
# Tab centres (s,z) and lay, degrees above horizontal. Clustered on
# the working edges and over the ties. Not an even row of trim.
TABS = {
  1: ((-.729,1.774,86),(-.682,1.839,6),(-.723,2.354,31),
      (-.471,2.79,84),(-.462,3.032,3),(-.314,2.507,19),
      (.029,2.219,1),(.285,2.820,2),(.564,1.799,13),
      (.634,2.416,69),(.752,2.462,12),(.616,2.943,-7)),
  3: ((-.743,2.262,36),(-.699,2.131,92),(-.516,1.853,81),
      (-.617,2.463,0),(-.483,2.493,104),(-.41,3.006,9),
      (-.094,2.807,7),(.374,1.874,39),(.509,1.938,100),
      (.469,2.270,27),(.645,2.485,-10),(.734,2.828,73)),
  5: ((-.724,1.809,63),(-.702,2.328,27),(-.691,2.726,94),
      (-.571,2.974,10),(-.445,2.829,90),(-.121,2.698,86),
      (.287,2.885,96),(.415,2.790,33),(.618,2.984,-12),
      (.718,2.274,2),(.741,2.188,3),(.724,1.838,114)),
  7: ((-.704,2.396,69),(-.670,2.011,-30),(-.512,2.818,11),
      (-.428,3.044,7),(-.431,2.737,90),(-.636,1.834,14),
      (-.311,2.765,-9),(.148,2.935,1),(.423,2.773,45),
      (.63,2.616,110),(.68,2.044,-6),(.77,2.056,92)),
}
LONG_TABS = {(1,2),(3,6),(5,11),(7,0),(7,5)}
TURNED_TIPS = {(1,2),(5,7),(7,5)}
# Ridge pairs are specified on an unfolded octagon. Every cardinal
# face lends a fold to one neighbour. The first one crosses the join
# at the side of the ladder, running out beneath Quad I's black skin.
# bay, (s0,z0), (s1,z1), peak, breadth
PULLS = (
    (0, (-.70,2.346), (1.16,1.667), .0236, .099),
    (2, (-1.19,2.395), (.76,2.914), .038, .162),
    (4, (-.67,1.871), (1.06,2.647), .046, .154),
    (6, (-.58,2.915), (1.31,2.044), .048, .218),
)
FRONT = (
    # The upper seam is gathered on either side of the porch. Shallow
    # companion folds leave a window of bright metal between the ridges.
    ((-.546,3.034),(-.189,2.869), .019,.081),
    ((-.278,3.058),(-.212,2.781),-.011,.053),
    ((-.471,2.748),(-.242,2.978), .014,.048),
    ((-.216,2.918),(.109,2.642),-.020,.086),
    # Tight folds under the porch turn the ground back into the
    # film even when the truss keeps the Sun off this corner.
    (( .275,2.599),(.749,2.782), .033,.046),
    (( .517,2.573),(.721,2.714), .015,.031),
    (( .216,2.750),(.557,2.971), .029,.039),
    (( .461,2.239),(.711,2.588),-.013,.071),
    (( .046,2.298),(.344,2.435), .026,.043),
    # A shallow fan coming off the +s corner splice where the film
    # doubles over. Divide the broad white return into tapered flashes.
    ((.846,2.628),(.666,2.104),.024,.094),
    ((.836,2.199),(.641,2.398),-.014,.067),
    ((.789,2.445),(.596,2.177),.012,.052),
    ((.833,2.477),(.738,2.077),-.016,.081),
    ((.723,2.254),(.836,2.354),.009,.045),
    ((-.813,2.977),(-.38,1.976),-.032,.133),
    ((-.71,3.012),(.07,2.522),.041,.115),
    ((-.39,3.044),(-.13,2.41),-.029,.14),
    ((-.01,3.124),(.35,2.133),.032,.102),
    ((.817,3.024),(.28,2.335),-.036,.175),
    ((.831,2.752),(.251,2.153),.020,.064),
    ((.26,2.82),(.73,2.086),.042,.164),
    ((.76,2.517),(.49,1.973),-.030,.092),
    ((.803,1.711),(.36,2.216),.035,.123),
    ((.30,1.713),(.18,2.111),-.019,.079),
    ((-.43,2.341),(-.137,2.073),-.011,.055),
    ((.136,2.104),(-.029,2.258),.009,.043),
    ((-.321,2.277),(-.193,2.116),.0068,.048),
    ((-.296,2.371),(-.195,2.207),-.0039,.039),
    ((-.068,2.278),(-.107,2.124),-.010,.034),
    ((-.160,2.428),(-.056,2.157),-.007,.040),
    ((-.361,2.146),(-.057,2.018),-.011,.044),
    ((.084,2.19),(.39,1.756),.019,.095),
    ((-.174,1.781),(.214,1.989),-.017,.064),
    ((-.256,1.662),(.148,2.022),.038,.111),
    ((-.43,1.727),(-.12,2.019),-.043,.121),
    ((-.68,1.689),(-.465,2.212),.045,.157),
    ((-.734,2.074),(-.10,1.915),-.028,.092),
)
# Three pinches at the lower return. Centre, lean, slope and twist.
# Only the middle crease turns broadside to the Sun during the yaw.
WELTS = ((-.526,.62,.72,-.37),(.228,.038,1.429,-5.05),(.576,-.22,.86,-.32))
QUAD_I_PULLS = (
    ((-.405,2.165),(-.141,2.447),.010,.072),
    ((-.105,2.209),(-.329,2.512),-.0055,.058),
    ((-.113,2.284),(.386,2.178),.0078,.088),
    ((.121,2.405),(.538,2.557),-.0093,.094),
    ((.149,2.424),(.071,2.650),.0061,.052),
    ((.337,2.155),(.632,2.416),.0173,.079),
    ((.415,2.107),(.616,2.399),-.0096,.056),
    ((.585,2.121),(.387,1.869),.0092,.077),
    ((.545,1.785),(.687,1.989),-.010,.056),
    ((-.786,2.117),(-.537,1.772),.009,.062),
    ((-.678,2.475),(-.455,1.844),-.0093,.068),
)
MESA_FOLDS = (
    ((-.41,2.44),(-.106,2.303),.0058,.069),
    ((.256,2.482),(-.048,2.264),.0043,.066),
    ((.040,2.310),(-.242,2.507),-.0053,.042),
    ((.430,2.282),(.075,2.197),-.0048,.058),
    ((-.463,2.077),(-.275,2.371),-.0042,.074),
    ((.480,1.775),(.368,2.242),.0037,.046),
    ((-.436,2.023),(-.487,2.349),-.0046,.041),
    ((.439,1.856),(.502,2.285),-.0041,.047),
    ((-.434,1.805),(-.289,1.749),.0040,.042),
    ((-.450,2.272),(-.202,2.459),.0057,.076),
)
MESA_SNAPS = ((-.434,1.811),(-.437,2.018),(-.429,2.272),(-.415,2.449),
              (-.235,2.444),(.249,2.452),(.425,2.458),(.424,2.302),
              (.427,2.143),(.433,1.856),(.038,2.317))

# Crease shape and grain are set independently. Keep the common 94 cm
# crinkle map. Broad planar reflections survive when its relief is low.
RELIEF = { # roughness limits, measured map, fine grit, split lines
    'black':(.46,.68,.0031,.00029,.00086),
    '2mil':(.115,.208,.00165,.00012,.00034),
    'thin':(.135,.260,.0032,.00018,.00052),
    '5mil':(.150,.264,.00305,.00021,.00062),
}

def material(name):
    return bpy.data.materials['WRAP_'+name]

def films():
    stock={}
    for grade,(lo,hi,depth,grit,line) in RELIEF.items():
        name=shared.LM_FILMS[grade][0]
        if grade=='thin':
            mat=shared.kapton('WRAP_F',grade)
            mat.name='WRAP_'+name
            im=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
            tmp=im.image
            im.image=bpy.data.images['WRAP_acg_foil002.disp.jpg']
            if tmp.users==0:
                bpy.data.images.remove(tmp)
        else:
            mat=material(name)
        stock[grade]=mat
        for n in mat.node_tree.nodes:
            if n.type=='BUMP':
                src=n.inputs['Height'].links[0].from_node.type
                n.inputs['Distance'].default_value={'TEX_IMAGE':depth,'TEX_NOISE':grit,
                                                     'TEX_VORONOI':line}[src]
            if n.type=='MAP_RANGE':
                n.inputs[3].default_value=lo
                n.inputs[4].default_value=hi
        if grade=='2mil':
            bsdf=mat.node_tree.nodes['Principled BSDF']
            # Clear, lightly absorbing polymer over the common metal.
            # At glancing angles its outer surface gives a paler return.
            bsdf.inputs['Coat Weight'].default_value=.84
            bsdf.inputs['Coat Tint'].default_value=(1.,.939,.905,1.)
            bsdf.inputs['Coat Roughness'].default_value=.208
            bsdf.inputs['Coat IOR'].default_value=1.62
            normal=bsdf.inputs['Normal'].links[0].from_socket
            mat.node_tree.links.new(normal,bsdf.inputs['Coat Normal'])
    # On the highly compressed plies of the lower pinch, retain
    # the same relief map, at less depth, and a narrow specular lobe.
    burnished=stock['5mil'].copy()
    burnished.name='WRAP_Pressed amber'
    for node in burnished.node_tree.nodes:
        if node.type=='BUMP':
            node.inputs['Distance'].default_value*=.32
        if node.type=='MAP_RANGE':
            node.inputs[3].default_value=.048
            node.inputs[4].default_value=.084
    stock['pressed']=burnished
    # On the broad ladder panel the amber ply is doubled just below
    # the porch. Keep the return narrow where the film is taut.
    front=stock['2mil'].copy()
    front.name='WRAP_Taut face'
    bsdf=front.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value=.953
    bsdf.inputs['Coat Tint'].default_value=(1.,.768,.67,1.)
    bsdf.inputs['Coat Roughness'].default_value=.154
    for n in front.node_tree.nodes:
        if n.type=='MAP_RANGE':
            n.inputs[3].default_value=.095
            n.inputs[4].default_value=.157
    stock['porch']=front
    stock['rim']=material('Machined lip')
    stock['tape']=material('Tape')
    return stock


def face_finishes(stock):
    """Sun strikes the closed MESA almost square in S2. Blackened outer
    plies there are chalk-matte, with a much weaker white reflection than
    bare film. Keep the folded aprons satin and the turned lips dull.
    """
    def carbon(key,name,tint,gloss,rough):
        m=stock['black'].copy()
        m.name='WRAP_'+name
        p=m.node_tree.nodes['Principled BSDF']
        p.inputs['Metallic'].default_value=.015
        p.inputs['Specular IOR Level'].default_value=gloss
        p.inputs['Base Color'].default_value=tuple(x*y for x,y in zip(m.diffuse_color,tint))+(1.,)
        for n in m.node_tree.nodes:
            if n.type=='MAP_RANGE':
                n.inputs[3].default_value,n.inputs[4].default_value=rough
        stock[key]=m
    carbon('flock','Cover black',(.98,.94,.94),.135,(.556,.811))
    carbon('carbon','Carbon facing',(.94,.94,1.01),.265,(.421,.651))
    carbon('apron','Graphite facing',(1.47,1.43,1.46),.365,(.415,.653))
    carbon('warm','Flexible black',(1.09,.92,.80),.19,(.51,.76))

    # The thin bond transmits the crinkles of its backing equally
    # through all inks. Use the same map in bay coordinates, so there
    # is no specular step between two pigments along a printed edge.
    def pressed(m,amount):
        nt=m.node_tree
        new,link=nt.nodes.new,nt.links.new
        coord=new('ShaderNodeTexCoord')
        coord.location=(-1080,-540)
        scale=new('ShaderNodeVectorMath')
        scale.operation='SCALE'
        scale.inputs['Scale'].default_value=1./.94
        scale.location=(-862,-540)
        link(coord.outputs['Object'],scale.inputs[0])
        film=new('ShaderNodeTexImage')
        film.location=(-658,-540)
        film.image=bpy.data.images['WRAP_acg_foil002.disp.jpg']
        film.projection='BOX'
        film.projection_blend=.23
        link(scale.outputs[0],film.inputs[0])
        b=new('ShaderNodeBump')
        b.location=(-301,-540)
        b.inputs['Distance'].default_value=amount
        link(film.outputs['Color'],b.inputs['Height'])
        p=nt.nodes['Principled BSDF']
        link(b.outputs['Normal'],p.inputs['Normal'])

    # Inks backed by dark insulation. The same neutral attenuation on
    # all three flag pigments preserves the factory white, red and blue.
    for name in ('Flag.red','Flag.white','Flag.blue'):
        m=material(name)
        p=m.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value=tuple(x*.205 for x in m.diffuse_color[:3])+(1.,)
        p.inputs['Roughness'].default_value=.635
        p.inputs['Specular IOR Level'].default_value=.098
        pressed(m,.0029)
    m=material('White enamel')
    p=m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=tuple(x*y for x,y in zip(m.diffuse_color,(.333,.299,.251)))+(1.,)
    p.inputs['Metallic'].default_value=.08
    p.inputs['Roughness'].default_value=.54
    p.inputs['Specular IOR Level'].default_value=.30
    pressed(m,.0021)
    stock['ink']=material('Pyromark').copy()
    stock['ink'].name='WRAP_Transfer ink'
    pressed(stock['ink'],.0021)


def children(parent,stem):
    return sorted([x for x in parent.children if x.name.startswith('WRAP_'+stem)],
                  key=lambda o:o.name)

def reshape(obj,verts,faces,mat=None,sharp=22):
    """Refit a factory part, preserving its object name and parent."""
    mesh=obj.data
    if mesh.users>1:
        mesh=bpy.data.meshes.new(obj.name)
        obj.data=mesh
    else:
        mesh.clear_geometry()
    obj.location=(0,0,0)
    obj.rotation_mode='XYZ'
    obj.rotation_euler=(0,0,0)
    obj.scale=(1,1,1)
    obj.modifiers.clear()
    mesh.from_pydata(verts,[],faces)
    if mat:
        mesh.materials.clear()
        mesh.materials.append(mat)
    mesh.update()
    if sharp:
        mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
        mesh.set_sharp_from_angle(angle=radians(sharp))
    return obj

def grid(n,m):
    u,v=np.meshgrid(np.linspace(0.,1.,n+1),np.linspace(0.,1.,m+1))
    return u,v

def surface(obj,xyz,mat,sharp=22):
    v=np.stack(np.broadcast_arrays(*xyz),axis=-1)
    h,w,_=v.shape
    q=np.arange(h*w).reshape(h,w)[:-1,:-1].ravel()
    f=np.stack((q,q+1,q+w+1,q+w),axis=1)
    return reshape(obj,v.reshape(-1,3).tolist(),f.tolist(),mat,sharp)

def ease(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)

def creases(j):
    """Folds set when the film was pressed between the diagonal braces.

    Crests are continued into the next face in its own coordinates. Use
    them as constraints on the triangulation too, so the specular line
    runs all the way across a fold without stair steps.
    """
    for bay,p,q,a,w in PULLS:
        offset=2*H*((j-bay+4)%8-4)
        if min(p[0],q[0])-offset < H+w and max(p[0],q[0])-offset > -H-w:
            yield ((p[0]-offset,p[1]),(q[0]-offset,q[1]),a,w,True)
    yield from darts(j)
    if j==1:
        # Slack on the unprinted side of the transfer gathers towards
        # the two snaps and folded corners. Leave the centre taut.
        for p,q,a,w in QUAD_I_PULLS:
            yield p,q,1.18*a,w,False
    if j==2:
        # A fan comes free at the top support, leaving a taut area
        # under the truss. Two longer pulls lead toward its lower lug.
        yield (-.803,3.024),(-.123,2.707),.037,.159,False
        yield (-.746,2.921),(-.308,2.356),-.028,.128,False
        yield (-.748,2.958),(-.502,2.509),.019,.064,False
        yield (-.727,1.684),(-.658,2.529),-.032,.079,False
        yield (-.774,1.731),(-.413,2.276),.035,.103,False
        yield (-.702,2.386),(-.291,1.862),-.022,.134,False
        yield (.015,3.073),(-.186,2.649),.032,.101,False
        yield (.028,3.073),(.385,2.674),-.031,.127,False
        yield (.425,3.079),(.081,2.770),.026,.101,False
        yield (.567,1.696),(.417,2.33),.033,.088,False
        # Two vertical pinches at the +X outrigger.
        yield (-.695,3.034),(-.357,1.732),.033,.094,False
        yield (-.471,1.664),(-.083,2.671),-.034,.126,False
        yield (.596,3.044),(.323,1.837),.049,.185,False
        yield (-.161,2.861),(-.468,2.426),-.023,.087,False
    if j==6:
        # Two tucks draw the broad sunward facet into the folded
        # lower joint. The diagonal behind the leg is left uninterrupted.
        yield (-.239,1.695),(.198,2.078),.031,.117,False
        yield (.062,1.735),(.310,2.003),-.018,.077,False
        yield (.192,1.702),(.023,1.947),.013,.064,False
        yield (-.214,1.764),(-.068,2.185),-.021,.086,False
        # Branches off the lap at the closed MESA. The second crosses
        # the first just before the skin disappears under the truss.
        yield (.805,2.826),(.246,2.638),.024,.109,False
        yield (.756,2.791),(.527,2.374),-.018,.084,False
        yield (.759,2.655),(.388,2.463),.011,.074,False
        yield (-.809,2.393),(-.467,2.796),.022,.098,False
        yield (-.740,2.234),(-.469,2.849),-.016,.076,False
    # Short darts where the lower blanket doubles back at the girder.
    rng=random.Random(SEED+j*100)
    for i in range(LOWER_DARTS):
        x=rng.uniform(-.81,.81)
        h=rng.uniform(1.68,1.762)
        yield (x,LOW+.009),(x+rng.uniform(-.295,.295),h),rng.uniform(.014,.032),rng.uniform(.048,.112),False
    if j==0:
        # Upper and lower fan, with an interval of uninterrupted film
        # on the diagonal below the ladder's right rail.
        yield from ((*row,False) for row in FRONT)
    elif j%2:
        yield (-.76,2.69),(.41-.117*j,2.243),.009,.139,False
        yield (-.81,1.92),(-.364,2.42+.03*j),.008,.099,False
        yield (.81,1.83),(.514+.021*j,2.595),-.010,.096,False
        yield (-.78,2.89),(.113,2.391),.006,.082,False
    else:
        rng=random.Random(SEED+j)
        for x in (-.82,.82):
            for h in (1.65,3.044):
                for k in range(3):
                    p=(x,h)
                    q=(x*(1-rng.uniform(.35,1.60)),h+(1 if h<2 else -1)*rng.uniform(.40,1.20))
                    yield p,q,rng.uniform(.018,.039)*(-1 if k==1 else 1),rng.uniform(.067,.178),False
        yield (-.28,1.67),(-.06,2.88),-.038,.12,False
        yield (.43,1.76),(.24,2.54),.025,.083,False

def darts(j):
    """Short creases from a corner of the sheet or a fastener, branching
    away from the larger ridges. Leave the tape bed itself unwrinkled.
    """
    rng=random.Random(SEED-387+51*j)
    if j%2:
        for i,(x,z,alpha) in enumerate(TABS[j]):
            if z>2.693 or abs(x)<.35:
                continue
            h=rng.uniform(.081,.234)
            theta=radians(alpha+rng.uniform(-49,49))
            a,b=h*cos(theta),h*sin(theta)
            a=-math.copysign(abs(a),x)
            if z<1.856:
                b=abs(b)
            yield (x,z),(x+a,z+b),rng.uniform(.004,.012),rng.uniform(.029,.073),False
        # Finer broken lines of strain coming off the upper lap.
        for p,q in (((-.651,2.688),(-.225,2.442)),((.43,2.669),(-.067,2.601)),
                    ((.771,1.855),(.563,2.143)),((.565,2.641),(.329,2.18))):
            x,h=q
            yield p,(x+rng.uniform(-.16,.16),h+.04*(j-3)),rng.uniform(-.008,.006),rng.uniform(.035,.123),False
    else:
        # Tiny darts group at pick-ups and in the hollows either side
        # of each upright. Never repeat a diagonal at all four corners.
        for i in range(PICKUP_DARTS):
            x,z=rng.choice(((-.617,2.666),(.527,2.816),(.528,2.017),
                            (-.596,1.901),(.012,2.717)))
            p=(x+rng.uniform(-.166,.164),z+rng.uniform(-.143,.158))
            theta=rng.uniform(-1.4,1.5)
            h=rng.uniform(.120,.46)
            q=(p[0]-math.copysign(h*cos(theta),x),p[1]+h*sin(theta))
            if j==0 and min(q[1],p[1])<2.31 and max(q[0],p[0])>-.46 and min(q[0],p[0])<.18:
                continue
            if min(q[1],p[1])<1.726 or max(q[1],p[1])>3.118:
                continue
            yield p,q,rng.choice((-1,1))*rng.uniform(.008,.020),rng.uniform(.042,.094),False

def buckle(s,z,p,q,amp,reach):
    """Rounded crease for the softer black pockets."""
    a,b=q[0]-p[0],q[1]-p[1]
    l2=a*a+b*b
    t=((s-p[0])*a+(z-p[1])*b)/l2
    u=ease(t/.32)*ease((1-t)/.44)
    y=((z-p[1])*a-(s-p[0])*b)/(math.sqrt(l2)*reach)
    y+=.065*np.sin(16.*t+2.1)
    return amp*u*(np.exp(-3.*y*y)-.49*np.exp(-8.*(y+.62)**2))

def tent(s,z,p,q,amp,reach):
    """Asymmetric tent, narrowing to a point at each anchor."""
    a,b=q[0]-p[0],q[1]-p[1]
    l2=a*a+b*b
    u=((s-p[0])*a+(z-p[1])*b)/l2
    scale=np.clip(np.minimum(u/.245,(1.-u)/.265),0.,1.)
    v=((z-p[1])*a-(s-p[0])*b)/(math.sqrt(l2)*reach)
    return amp*(np.maximum(0,scale-np.maximum(v,-v*1.85))
                -.31*np.maximum(0,scale-abs((v+.54*scale)*1.852)))

def develop(j,lo,hi,step,xmin=-H,xmax=H,pattern=None,roll=(),lip=()):
    """Delaunay on crease, valley and run-out lines in the flat pattern."""
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector
    vertices=[]
    edges=[]
    if pattern is None:
        pattern=creases(j)
        studs=STUDS.get(j,())
    else:
        studs=()
    def line(a,b):
        # Clip a segment to this piece of the blanket.
        t0,t1=0.,1.
        for x,y,low,h in ((a[0],b[0],xmin,xmax),(a[1],b[1],lo,hi)):
            if min(x,y)>h or max(x,y)<low:
                return
            if x!=y:
                p,q=(low-x)/(y-x),(h-x)/(y-x)
                t0,t1=max(t0,min(p,q)),min(t1,max(p,q))
        if t1<=t0:
            return
        u,v=b[0]-a[0],b[1]-a[1]
        n=math.ceil((t1-t0)*math.hypot(u,v)/step)
        i=len(vertices)
        for m in range(n+1):
            t=t0+(t1-t0)*m/n
            vertices.append(Vector((a[0]+u*t,a[1]+v*t)))
            if m:
                edges.append((i+m-1,i+m))
    for z in (lo,hi):
        line((xmin,z),(xmax,z))
    for x in (xmin,xmax):
        line((x,lo),(x,hi))
    # Carry the cells around the small radius of a turned edge. Keep
    # the interior irregular so low raking light doesn't show a grid.
    for a in roll:
        for x in (xmin+a,xmax-a):
            line((x,lo+a),(x,hi-a))
        for z in (lo+a,hi-a):
            line((xmin+a,z),(xmax-a,z))
    for a in lip:
        line((xmin,lo+a),(xmax,lo+a))
    for crease in pattern:
        p,q,_,w=crease[:4]
        dx,dz=q[0]-p[0],q[1]-p[1]
        d=w/math.hypot(dx,dz)
        line(p,q)
        for off in (-1.08,-.54,1.):
            a=(p[0]+dx*.245-off*d*dz,p[1]+dz*.245+off*d*dx)
            b=(q[0]-dx*.265-off*d*dz,q[1]-dz*.265+off*d*dx)
            line(p,a)
            line(a,b)
            line(b,q)
    for x,z in studs:
        if lo+.036<z<hi-.036:
            vertices.append(Vector((x,z)))
            for i in range(9):
                a=2*pi*i/9
                vertices.append(Vector((x+.020*cos(a),z+.020*sin(a))))
    rng=random.Random(SEED+7*j+round(hi*100))
    n,m=round((xmax-xmin)/step),round((hi-lo)/step)
    for y in range(1,m):
        for x in range(1,n):
            xx=xmin+(xmax-xmin)*(x+rng.uniform(-.4,.4))/n
            zz=lo+(hi-lo)*(y+rng.uniform(-.4,.4))/m
            if roll and min(xx-xmin,xmax-xx,zz-lo,hi-zz)<roll[-1]+.003:
                continue
            if lip and zz-lo<lip[-1]:
                continue
            vertices.append(Vector((xx,zz)))
    if j==1 and lo==LOW:
        for i,(cx,slope,*_) in enumerate(WELTS):
            # Carry the curved shoulder of the central pleat through
            # the triangulation, including the crease at either edge.
            marks=(-.039,-.024,-.017,.000,.008,.045)
            if i==1:
                marks=(-.049,-.037,-.033,-.029,-.024,-.019,-.014,-.010,-.006,-.002,0.,.008,.045)
            for offset in marks:
                line((cx+offset+slope*(lo-1.653),lo),
                     (cx+offset+slope*(hi-1.653),hi))
    coords,_,faces,*_=delaunay_2d_cdt(vertices,edges,[],0,.0008,False)
    s,z=np.array(coords).T
    return s,z,faces

def folds(j,s,z):
    """Depth in metres. Identical values on either side of a corner."""
    edge=H-abs(s)
    across=ease(edge/.155)
    within=ease((z-LOW)/.126)*ease((TOP-z)/.16)
    pull=0.
    grain=np.sin(7.41*s-5.1*z+j)+.54*np.sin(12.3*z+4.62*s+1.3*j)
    if not j:
        # The near-planar ladder side gives the inspection glint.
        grain=grain*(1.-.84*ease((.46-abs(s+.155))/.21)*ease((.349-abs(z-2.2))/.146))
    relief=(.0043 if j%2 else .010)*grain
    for p,q,a,w,main in creases(j):
        if main:
            pull=pull+tent(s,z,p,q,a,w)
        else:
            relief+=tent(s,z,p,q,a,w)
    # Taped join pressed down across the crest. The crease resumes
    # on the other side with a softer shoulder in the black material.
    pull=pull*(.45+.55*ease(edge/.13))
    if j%2:
        pull=pull*(1.-.66*across)
    # Small fan of gathered material beside the top of the splice.
    u=s+H
    t=z-(2.963-.078*(j%3))
    bunch=.014*np.sin(54*t+16*u)*np.exp(-6*u-14*t*t)
    if j%2:
        if j in (1,3):
            relief+=(.014 if j==1 else .022)*np.exp(-4.*(s-.25)**2-8*(z-2.42)**2)
        for sx,h,angle in TABS[j]:
            if h<2.68:
                relief+=pucker(s-sx,z-h,angle)
        if j in (1,7):
            seat=ease((.547-abs(s))/.136)*ease((.362-abs(z-MARKING_Z))/.14)
            relief=relief*(1-seat)+(transfer_height(s,z) if j==1 else .011)*seat
        for x,h in STUDS[j]:
            relief-=.0082*np.exp(-((s-x)**2+(z-h)**2)*1807.)
    if j==0:
        # Roll the upper half of the large crease toward its taped end.
        ridge=ease((.57-abs(s+.135))/.215)*ease((.244-abs(z+.365*s-2.139))/.135)
        relief-=ridge*(.028*(s+.18)+.0031*np.sin(9.*s+z)+.00138*np.sin(22*s-8*z))
        # The sheet twists under tension where the pull meets the darts.
        u=s+.155
        v=z+.365*s-2.139
        turn=ease((.28-abs(u))/.185)*ease((.165-abs(v))/.09)
        relief-=turn*(-.67*u*u+.022*u+.42*u*v-1.36*v*v)
    if j%2:
        # The lower copper return is gathered at the cup fasteners.
        for x,h in STUDS[j][-2:]:
            relief+=buckle(s,z,(x-.132,LOW+.005),(x+.074,h+.044),.031,.068)
    # Short, buckled edge up against the floor girder.
    relief+=.011*np.sin(12*s+z*30+j)*ease((WAIST+.01-z)/.076)
    if j==0:
        # Two short pleats at the foot of the corner binding. Carry
        # these out to the tape before the mitre flattens the blanket.
        u=H-s
        t=z-2.245+.29*u
        bunch+=.0073*np.sin(70*t+18*u)*np.exp(-9*u-21*t*t)
    d=within*(pull+across*relief+ease(edge/.043)*bunch)
    if j==1:
        # The inner plies are pinched together as the lower belt
        # turns over, leaving a few steep, oblique faces to the light.
        for i,(x,lean,grade,twist) in enumerate(WELTS):
            u=s-x-lean*(z-1.653)
            tall=ease((z-LOW)/.047)*ease((WAIST-z)/.044)
            if i==1:
                # The lower turn is doubled up at this pinch. Its steep
                # flank goes through the reflection of the Sun as the
                # yoke comes clear of the legend. A slight twist makes
                # the highlight run along it rather than all at once.
                tall=ease((z-LOW)/.044)*ease((WAIST-z)/.043)
                # The glint traverses the convex face of this curl.
                # It rolls out at the two ends where the hem is flat.
                v=z-1.653
                mid=u+.017
                convex=.015+grade*mid-4.2*mid*mid+twist*mid*v
                convex+=.00016*np.sin(93*v+65*u)+.00011*np.sin(173*v-63*u)
                face=np.maximum(-.012,np.minimum(convex,.037-.594*u))
            else:
                tilt=grade+twist*np.sin((z-1.65)*59+6*x)
                face=np.maximum(-.004,.018+np.minimum(tilt*u,-.452*u))
                face+=.0019*np.sin(57*z+19*s)+.0012*np.sin(96*z-23*s)
            blend=tall*ease((.065-abs(u))/.027)
            d=d*(1.-blend)+face*blend
    # Let the crest roll where two folds cross. Stay within the outer
    # dimensions and off the ends of the gear trunnions.
    a=np.maximum(0.,abs(d)-.034)
    return d-np.sign(d)*(a-.023*np.tanh(a/.023))

def point(j,s,z,over=0.):
    d=folds(j,s,z)
    x=s+(s/H)**9*(H/A)*(d+over)
    # The die-cut sheet has been bunched into a smaller area. This
    # changes the direction of the creases between their endpoints.
    flex=ease((H-abs(s))/.12)*ease((z-WAIST)/.134)*ease((BROW-z)/.088)
    if j%2:
        flex*=.49
    if j==1:
        # The laminated area shares its coordinates with the two inks.
        mask=ease((.53-abs(s))/.128)*ease((.36-abs(z-MARKING_Z))/.145)
        flex*=1.-mask
    if j==0:
        flex*=1.-.63*ease((.59-abs(s+.14))/.25)*ease((.32-abs(z-2.155))/.16)
    dx=(.013*np.sin(13*s+9*z+.72*j)+.006*np.cos(23*z-3*s)+.0027*np.sin(s*32-46*z+j))
    dz=(.012*np.sin(12*s-15*z+j)+.005*np.cos(27*s+14*z+j)+.0022*np.sin(51*s-z*7.8+j))
    x=x+flex*dx
    z=z+flex*dz
    # The cut edge is kinked, both sides of each lap must follow it.
    wave=(.008*np.sin(8*s+1.7*j)+.0041*np.sin(s*24.-j)+.0019*np.cos(s*62-1.4*j))
    z=z+wave*ease((H-abs(s))/.085)*(ease(1.-abs(z-WAIST)/.139)+.62*ease(1.-abs(z-BROW)/.152))
    return x,-A-d-over,z

def fit_pattern(s,z,faces,xyz,lo,hi,xmin=-H,xmax=H):
    """Preserve the orientation of slivers between converging darts.
    Relax only in the pattern plane, locking all four boundaries.
    """
    x,y,h=xyz
    tri=np.asarray(faces)
    a,b,c=tri.T
    fixed=(abs(s-xmin)<.0009)|(abs(s-xmax)<.0009)|(abs(z-hi)<.0009)|(abs(z-lo)<.0009)
    area=(s[b]-s[a])*(z[c]-z[a])-(z[b]-z[a])*(s[c]-s[a])
    for _ in range(18):
        da=(x[b]-x[a])*(h[c]-h[a])-(h[b]-h[a])*(x[c]-x[a])
        bad=da<.12*area
        if not bad.any():
            break
        corners=tri[bad]
        ii,jj,kk=corners,np.roll(corners,-1,axis=1),np.roll(corners,1,axis=1)
        gx=(h[jj]-h[kk])*(~fixed[ii])
        gz=(x[kk]-x[jj])*(~fixed[ii])
        scale=(.24*area[bad]-da[bad])/np.maximum(1.e-11,(gx*gx+gz*gz).sum(axis=1))
        np.add.at(x,ii,scale[:,None]*gx)
        np.add.at(h,ii,scale[:,None]*gz)
    return np.stack((x,y,h),axis=1).tolist()

def blankets(j,bay,mat):
    items=sorted(children(bay,'Insulation'),key=lambda o:min(v.co.z for v in o.data.vertices))
    for i in range(FIELD_ROWS):
        ob=items[i]
        lo,hi=STATIONS[i:i+2]
        step=.032 if j in (0,1,2,6,7) else .051
        if j==1 and i==0:
            step=.019
        if j==1 and i==1:
            step=.026
        s,z,faces=develop(j,lo,hi,step)
        grade=('5mil','black' if j%2 else '2mil','black')[i]
        verts=fit_pattern(s,z,faces,point(j,s,z),lo,hi)
        face_grade='porch' if j==0 and i==1 else grade
        if grade=='black' and j in (1,5,7):
            face_grade={1:'carbon',5:'warm',7:'flock'}[j]
        reshape(ob,verts,faces,mat[face_grade],20 if grade=='black' else 15)
        if j==1 and i==0:
            cx,slope,*_=WELTS[1]
            worn=np.abs(s-cx-slope*(z-1.653))
            masks=np.mean(worn[np.asarray(faces)],axis=1)<.035
            ob.data.materials.append(mat['pressed'])
            ob.data.polygons.foreach_set('material_index',masks.astype(np.int32))

def new(k,name,parent):
    return k.mesh(name,[],[],None,parent)

def bands(ob,n,sections):
    """Face material ranges along the short dimension of a strip."""
    mesh=ob.data
    group=np.zeros(len(mesh.polygons),dtype=np.int32)
    pos=np.arange(len(group))%n
    for left,right,mat in sections:
        group[(pos>=left)&(pos<right)]=len(mesh.materials)
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',group)

def corner(j,bay,mat):
    """A tape splice takes the shape of BOTH blankets at each mitre."""
    ob=children(bay,'Tape splice')[0]
    n=10
    u,v=grid(n,99)
    z=LOW+.008+v*(TOP-LOW-.012)
    # A local doubled lip and the cut of the tape, a little off a straight edge.
    q=2*u-1.
    width=(.035+.007*cos(1.61*j)+.003*np.sin(12*z+2*j))*(1+.21*q)
    x=q*width+.0018*q*np.sin(35*z+j)
    d=.0048+.003*np.sin(pi*u)+.0045*np.exp(-((u-.72)*13.)**2)
    d+=.0015*np.sin(z*37-j+4*u)+.001*np.sin(z*81+u+j)
    # Seat both edges into the insulation.
    d-=.009*abs(q)**14
    d-=.011*(v**40+(1-v)**40)
    left=x<0
    a=np.where(left,H+x,-H+x)
    p0=point((j-1)%8,a[left],z[left],d[left])
    p1=point(j,a[~left],z[~left],d[~left])
    # Rotate the left hand section from the previous bay into this one.
    X,Y,Z=np.empty_like(x),np.empty_like(x),np.empty_like(x)
    X[left]=(p0[0]+p0[1])*math.sqrt(.5)
    Y[left]=(p0[1]-p0[0])*math.sqrt(.5)
    Z[left]=p0[2]
    X[~left],Y[~left],Z[~left]=p1
    surface(ob,(X,Y,Z),mat['5mil'] if j in (1,6) else mat['2mil'],27)
    bands(ob,n,[(1,2,mat['tape']),(7,8,mat['thin'])])

def hem(k,j,bay,mat):
    """The heavier, dark amber bottom lap, tucked under the black sheet.
    On outrigger faces the heat guards come up over this from KEEL.
    """
    # Cross section bottom to top. A fine turned edge of pale film
    # between the dark flange beneath it and the main field.
    zz=np.array((-.047,-.036,-.024,-.012,-.005,0.,.003,.007,.012,.016))
    dd=np.array((-.004,.004,.010,.014,.013,.008,.006,.003,.002,-.006))
    s,t=grid(92,len(zz)-1)
    s=(s*2.-1.)*(H-.018)
    z=WAIST+zz[:,None]
    d=dd[:,None]+.0037*np.sin(s*(23.-j*.76)+t*3.1+j)+.0018*np.sin(s*67.-t*5.)
    d+=.0035*np.sin(s*8.1+j+t*4.2)
    if not j%2:
        d-=.006
    strip=new(k,'Belt return %d'%j,bay)
    x,y,z=point(j,s,z,d)
    surface(strip,(x,np.maximum(y,-A-.059),z),mat['5mil'],34)
    # Warm translucent-looking reveal, with occasional pressed sections.
    mesh=strip.data
    mesh.materials.append(mat['thin'])
    mesh.materials.append(mat['tape'])
    ix=np.arange(len(mesh.polygons))//92
    idx=np.where(ix==4,1,np.where(ix==6,2,0)).astype(np.int32)
    mesh.polygons.foreach_set('material_index',idx)

def amber_lap(k,j,bay,mat):
    """A single 5 mil overlay in two leaves. Pass it beneath the binding
    where the diagonal from the ladder turns onto the adjacent panel.
    """
    ob=new(k,'Amber overlap %d'%j,bay)
    u,v=grid(78 if j==0 else 20,9)
    first,last=(-.154,H) if j==0 else (H,1.066)
    t=first+(last-first)*u
    x=t-j*2*H
    ends=ease((t+.157)/.106)*ease((1.067-t)/.15)
    z=2.0905-.365*t+.048*ease((t-.736)/.315)
    z+=.004*np.sin(15.*t)+.0031*np.sin(36*t+v)
    z+=(v-.42)*(.031+.032*ends+.008*np.sin(6.5*t))
    # Press the tape into the valley with the thumb, leaving the
    # outer corner of the lap standing proud.
    offset=.0046+.004*np.sin(pi*v)*np.sin(18.1*t+v*4.)
    offset+=.0049*np.exp(-((v-.785)*12.)**2)
    offset-=.010*(1-ends)+.004*(2*v-1.)**12
    offset-=.013*ease((.033-abs(H-t))/.026)
    X,Y,Z=point(j,x,z,offset)
    if not j:
        Y=np.maximum(Y,-A-.059)
    surface(ob,(X,Y,Z),mat['5mil'],23)
    face=ob.data
    face.materials.append(mat['2mil'])
    face.materials.append(mat['thin'])
    m=u.shape[1]-1
    ix=np.arange(len(face.polygons))
    a,b=ix//m,ix%m
    slots=np.where(a==7,1,np.where((a==8)&(b>m*.51),2,0))
    face.polygons.foreach_set('material_index',slots.astype(np.int32))

def apron_uv(j,i,u,v):
    a,b,lo,hi=APRONS[j][i]
    phase=1.761*j-.994*i
    x=a+u*(b-a)
    x+=.008*np.sin(phase+2*v)*(1.-.66*u)-.005*v*u
    lip=(1-u)*lo+u*hi+.005*np.sin(phase+9*u)+.0027*np.sin(17*u-phase)
    z=lip*(1.-v)+v*(BROW+.047+.012*cos(phase))
    return x,z

def apron_darts(j,i,span):
    """Shallow ridges where a folded edge is strained by its pins.
    Each apron has a different spacing and direction of pull.
    """
    rng=random.Random(SEED+j*17+i*37)
    for idx in rng.sample(range(PIN_COUNT),3 if i==1 else 2):
        tip=(idx+.5+.068*sin(2.2*idx+i+j))/PIN_COUNT
        x=tip*span
        dx=span*(.5-tip)*rng.uniform(.25,1.07)
        end=(x+dx, rng.uniform(.203,.435))
        amp=rng.uniform(.003,.0076)*rng.choice((-1,1))
        yield (x,.02),end,amp,rng.uniform(.041,.089)
        if idx%2==1:
            yield (x,.025),(x+.144-dx*.55,.153),-amp*.58,.038
    if i==1:
        x=rng.uniform(.4,.68)*span
        yield (.014,.297),(x,.135),.005,.066
        yield (span,.082),(x+.014,.202),-.005,.056

def apron_surface(j,i,u,v):
    """A hand-cut flap. The top is tucked in, the lower edge kicks out
    between one anchor and the next. The centre flap lies over the others.
    """
    phase=1.761*j-.994*i
    x,z=apron_uv(j,i,u,v)
    f=1.-v
    a,b,lo,hi=APRONS[j][i]
    edge=ease((u if i==0 else 1-u)*9) if (j,i) in FLATTENED else 1.
    lift=.005+(.015 if i==1 else .004)*edge
    lift+=edge*(.006*f+.008*np.sin(6.2*u+phase)*f*f)
    lift+=.0035*np.sin((u+.22*v)*(b-a)*21+phase)+.0025*np.sin(12*v-phase)
    lift+=.0055*np.exp(-((v-.053)*31.)**2)
    if j in (1,5,7):
        lift+=edge*(.0037*np.sin(14*u+4*v+phase)+.0026*np.sin(17*v-u*9))*f
        lift+=edge*buckle(u*(b-a),v*.39,(.034,.33),(.51*(b-a),.078),.008,.075)
    lift+=buckle(u*(b-a),v*.42,(.03,.013),(.70*(b-a),.399),.005,.092)
    for dart in apron_darts(j,i,b-a):
        lift+=edge*tent(u*(b-a),v*.39,*dart)*ease(np.minimum(u,1.-u)*22.)
    lift-=.0075*np.exp(-((v-.06)*8.)**2)*np.maximum(0.,np.cos(2*pi*(PIN_COUNT*u-.5)))**4
    # Pulls propagating from the hand-laid tabs.
    for sx,h,ang in TABS[j]:
        if a-.045<=sx<=b+.045 and h>min(lo,hi):
            lift+=pucker(x-sx,z-h,ang)
    tuck=ease((v-.81)/.184)
    lift=lift*(1-tuck)-.008*tuck
    return point(j,x,z,lift)

def pucker(x,z,ang):
    """Opposed ridges between the tab and a neighbouring tie."""
    c,s=cos(radians(ang)),sin(radians(ang))
    u=c*x+s*z
    v=c*z-s*x
    r=np.exp(-32.*u*u-104.*v*v)
    return r*(.0048*np.sin(55.*v+2.4*np.sin(14.*u))-.0065*np.exp(-110.*u*u-889.*v*v))

def aprons(j,bay,mat):
    leaves=sorted(children(bay,'Flap'),key=lambda o:min(v.co.x for v in o.data.vertices))
    seals=sorted(children(bay,'Seal'),key=lambda o:o.location.x)
    runs=children(bay,'Apron pins')
    for i in range(APRON_COUNT):
        a,b,_,_=APRONS[j][i]
        span=b-a
        x,z,faces=develop(j,0.,.39,.021,0.,span,apron_darts(j,i,span),
                          lip=(.010,.021,.032))
        xyz=apron_surface(j,i,x/span,z/.39)
        pts=fit_pattern(x,z,faces,xyz,0.,.39,0.,span)
        # Make the underturn from the actual bottom edge after folding.
        rim=sorted(np.where(z<.0006)[0], key=lambda v:x[v])
        flip=(j,i) in TURNBACKS
        turn=.016 if flip else .004
        previous=None
        start=len(faces)
        for v in rim:
            X,Y,Z=pts[v]
            k0=len(pts)
            pts.extend(((X,Y+turn,Z+turn*.62),(X,Y+.003,Z-.001)))
            if previous:
                a0,a1,a2=previous
                faces.extend(((a0,k0,k0+1,a1),(a1,k0+1,int(v),a2)))
            previous=(k0,k0+1,int(v))
        finish={1:('warm','apron','carbon'),5:('black','apron','warm'),
                7:('flock','warm','flock')}.get(j,('black',)*3)[i]
        ob=reshape(leaves[i],pts,faces,mat[finish],14)
        ob.data.materials.append(material('Pyromark') if flip else mat['black'])
        ob.data.polygons.foreach_set('material_index',(np.arange(len(faces))>=start).astype(np.int32))
        # Raised tape lap along the left edge. Reflect an intermittent
        # ribbon at the turn. The top goes under the upper black band.
        u,v=grid(4,22)
        U=(.004+u*(.016 if i==1 else .011))/(b-a)
        V=.018+.92*v
        x,y,z=apron_surface(j,i,U,V)
        bed=index([ob])
        lift=.00085+.0014*np.sin(pi*u)*(.75+.25*np.sin(12*v+j))
        lift-=.0016*(2*u-1)**10
        surface(seals[i],on_surface(bed,x,z,lift),mat['5mil'] if i!=2 else mat['tape'],30)
        positions=[]
        for m0 in range(PIN_COUNT):
            t=(m0+.5+.068*sin(2.2*m0+i+j))/PIN_COUNT
            p=apron_surface(j,i,np.array([t]),np.array([.073+.008*sin(m0*1.7+j)]))
            positions.append((float(p[0][0]),float(p[2][0])))
        eyelets(runs[i],bed,positions,.0095 if j in (1,5,7) else .007,mat)

def index(objects):
    """Build a temporary local surface to seat the fasteners, in bay XYZ.
    Only for pieces already developed in their bay's local coordinates.
    """
    verts=[]
    faces=[]
    for ob in objects:
        offset=len(verts)
        verts.extend(v.co.copy() for v in ob.data.vertices)
        faces.extend([tuple(offset+i for i in face.vertices) for face in ob.data.polygons])
    return BVHTree.FromPolygons(verts,faces)

def seat(tree,x,z):
    p,n,_,_=tree.ray_cast((x,-A-.53,z),(0.,1.,0.),1.)
    if p is None:
        raise ValueError('WRAP attachment off sheet at %.4f, %.4f'%(x,z))
    return p, -n if n.y>0 else n

def eyelets(ob,tree,points,r,mat):
    # Shallow spun washer, silver lip and dark centre. Group by pin run.
    verts=[]
    faces=[]
    labels=[]
    n=8
    for k,(x,z) in enumerate(points):
        p,w=seat(tree,x,z)
        u=w.orthogonal().normalized()
        v=w.cross(u)
        rays=[u*cos(2*pi*i/n)+v*sin(2*pi*i/n) for i in range(n)]
        scale=r*(1.+.108*sin(k*2.16+9*x)+.062*cos(5*z-k)) if r>.007 else r
        for b,(rad,h) in enumerate(((1.09,-.45),(1.,.28),(.61,.41),(.47,.12))):
            t=len(verts)
            verts.extend([tuple(p+scale*(rad*ray+h*w)) for ray in rays])
            if b:
                for i in range(n):
                    a=t+i
                    c=t+(i+1)%n
                    faces.append((a-n,c-n,c,a))
                    labels.append((0,0,1 if k%4!=3 else 2,2)[b])
        faces.append(tuple(range(t,t+n)))
        labels.append(0)
    mesh=reshape(ob,verts,faces,material('Pyromark'),None).data
    mesh.materials.append(mat['rim'])
    mesh.materials.append(mat['tape'])
    mesh.polygons.foreach_set('material_index',np.asarray(labels,dtype=np.int32))

def tabs(j,bay,mat,leaves):
    panels=index(children(bay,'Insulation')+children(bay,'Flap')+children(bay,'Seal')+leaves)
    rng=random.Random(SEED+33*j)
    pieces=children(bay,'Tab')
    for i in range(TAB_COUNT):
        ob=pieces[i]
        sx,h,ang=TABS[j][i]
        span=.106 if (j,i) in LONG_TABS else rng.uniform(.047,.071)
        width=rng.uniform(.015,.028)
        if j in (1,5,7):
            span*=1.12+.23*sin(j+i*1.9)
            width*=1.25+.18*cos(j+i*3.8)
        u,v=grid(8,3)
        theta=radians(ang)
        dx=span*(u-.5)+rng.uniform(-.004,.004)*v
        dy=width*(v-.5)+.0014*np.sin(7*u+j)
        raised=.00070+.00047*np.sin(pi*v)+.00024*np.sin(8*u-4*v)
        raised-=.00125*(1.-u)**12+.00082*(2*v-1.)**10
        if (j,i) in TURNED_TIPS:
            hinge=ease((u-.72+.085*v)/.28)
            raised+=.009*hinge
            dx-=.014*hinge*v
            dy-=.005*hinge
        x=sx+dx*cos(theta)-dy*sin(theta)
        z=h+dy*cos(theta)+dx*sin(theta)
        surface(ob,on_surface(panels,x,z,raised),mat[('tape','thin','5mil','tape','2mil')[(i+j)%5]],29)
        if (j,i) in TURNED_TIPS:
            bands(ob,8,[(7,8,mat['rim'])])

def snaps(k,j,bay,mat,leaves):
    """Cup fasteners taken through the blankets and through the bottom return."""
    pad=index(children(bay,'Insulation')+leaves)
    fast=[]
    for x,z in STUDS[j]:
        xx,_,zz=point(j,x,z)
        fast.append((float(xx),float(zz)))
    eyelets(new(k,'Blanket eyelets %d'%j,bay),pad,fast,.0097,mat)
    # Small black reinforcing square at the working edge of the belt.
    cx,cz=STUDS[j][-1]
    x,_,z=point(j,cx,cz)
    turned_edge(new(k,'Fold keeper %d'%j,bay),pad,x-.044,z-.009,x-.012,z-.011,.014,mat['black'])

def gutter(k,j,bay,mat):
    """An interruption in the exposed inner strip where the outer black
    leaf of the apron finishes. The loose edge catches short slivers of sun.
    """
    ob=new(k,'Apron underlap %d'%j,bay)
    a,b=GUTTER[j]
    # The short leg of the top lap is proud of the underlying blanket.
    # Measure directly on the backing, since this runs below the hem.
    back=index(children(bay,'Insulation'))
    X,Z=apron_uv(j,0,np.array([a,b]),np.array([0.,0.]))
    h=Z-.024
    turned_edge(ob,back,X[0],h[0],X[1],h[1],.017,mat['5mil'],.004)
    mesh=ob.data
    mesh.materials.append(mat['rim'])
    mesh.materials.append(mat['thin'])
    n=len(mesh.polygons)//5
    x=np.arange(len(mesh.polygons))
    on=(x%n>n*.106)&(x%n<n*.72)
    slot=np.where((x//n==1)&on,1,np.where((x//n==2)&on,2,0))
    mesh.polygons.foreach_set('material_index',slot.astype(np.int32))

def cover_rise(s,z):
    """Small oil-can bow under the flag. Same field on the laminated art."""
    h=z-MARKING_Z
    return (.025+.0027*np.sin(s*12+h*4.)+.0018*np.sin(17*h-4*s)+.0031*np.cos(7*s-8*h)
            +.00142*np.sin(26*s+7*h)*np.sin(11*h-9*s)+laminate(7,s,z))

def door_skin(j,ob,mat,back=None):
    """Closed, press-fastened covers. Rounded edges tuck into the bays."""
    mesa=j==7
    left,right,bot,top=(-.516,.516,1.738,2.592) if mesa else (-.621,.660,1.764,2.562)
    if mesa:
        s,z,faces=develop(j,bot,top,.016,left,right,MESA_FOLDS,
                          roll=(.007,.016,.025,.033,.046))
    else:
        s,z,faces=develop(j,bot,top,.046,left,right,AFT_FOLDS,
                          roll=(.013,.030))
    xp,zp=s.copy(),z.copy()
    x=np.minimum(s-left,right-s)
    h=np.minimum(z-bot,top-z)
    edge=np.minimum(x,h)
    sag=ease(edge/.041)
    c=1 if mesa else -1
    s=s+(1-sag)*(.004*np.sin(19*z)+.0024*np.sin(54*z+c))*c
    z=z+(1-sag)*(.0042*np.sin(12*s+c)+.0025*np.sin(38*s))
    rip=.0043*np.sin(12*s-7*z+c)*np.sin(4.7*s+9*z)
    rip+=buckle(s,z,(left,top-.054),(.383,2.102),.014,.135)
    rip+=buckle(s,z,(-.284,2.238),(.471,2.522),-.017,.08)
    rip+=buckle(s,z,(right,bot+.024),(.266,2.452),.020,.074)
    rip+=buckle(s,z,(left,bot),(-.335,2.179),-.011,.078)
    if mesa:
        # Smooth bed for the union. Creases and dimples in the margins.
        keep=ease((.452-abs(s))/.084)*ease((.307-abs(z-MARKING_Z))/.101)
        rip+=.00185*np.sin(18.*s-31.*z)*np.sin(16.*s+16.*z)
        rip+=buckle(s,z,(.047,2.302),(.428,2.485),.008,.064)
        rip+=buckle(s,z,(-.393,2.331),(-.202,2.184),-.005,.044)
        # Short folds set by the top row of studs, below the turned lip.
        rip+=buckle(s,z,(-.246,2.444),(.062,2.289),.009,.078)
        rip+=buckle(s,z,(.225,2.446),(.152,2.223),-.008,.045)
        rip+=buckle(s,z,(-.142,2.219),(.339,2.395),.008,.059)
        rip+=buckle(s,z,(.377,2.395),(.452,2.223),.006,.052)
        rip+=.0014*np.sin(51.*s+16.*z)*np.sin(14.*s-38.*z)
        # Small facets above the print between the two upper studs.
        pinch=sum(tent(s,z,*crease) for crease in MESA_FOLDS)
        d=cover_rise(s,z)+(1-keep)*(rip*.45+pinch)
        # The pressure of the studs pinches the flap into the inner sheet.
        # Along its edges roll down over the real folds behind the closure.
        for cx,cz in MESA_SNAPS:
            d-=.0063*np.exp(-((s-cx)**2+(z-cz)**2)*1040.)
        bed=-on_surface(back,s,z,0.)[1]-A
        catch=ease((.104-edge)/.074)*(1.-keep)
        d=np.maximum(bed+.003,d)
        d+=catch*(bed+.006+.003*np.sin(29*z-4*s)-d)
    else:
        rip+=sum(tent(s,z,*crease) for crease in AFT_FOLDS)
        rip+=.0023*np.sin(37*s-10*z)*np.sin(32*z+21*s)
        rip+=pucker(s+.032,z-2.24,-12)
        d=.0325-(z-2.21)*.017+(.44+.56*sag)*rip
        d=np.clip(d,-.003,.065)
    d+=.0041*(1.-sag)*np.sin(41*s+26*z)*np.sin(16*z)
    d-=(.016 if mesa else .055)*(1-ease(edge/(.017 if mesa else .030)))
    pts=fit_pattern(xp,zp,faces,(s,-A-d,z),bot,top,left,right)
    reshape(ob,pts,faces,mat['flock' if mesa else 'carbon'],15 if mesa else 16)


# The two transfers share the local ripples of the sheet being printed.
# Small dimples remain outside the artwork. A diagonal tension crease
# flattens as it crosses the stiffer inked area.
TACKS={
    1:((-.407,1.783),(.394,1.804),(.416,2.155),(-.401,2.141)),
    7:((-.375,1.809),(.371,1.793),(.366,2.132),(-.365,2.157))
}

def laminate(j,s,z):
    h=z-MARKING_Z
    if j==7:
        rip=buckle(s,h,(-.438,.062),(.102,-.169),.0075,.081)
        rip+=buckle(s,h,(.12,-.256),(.396,.021),-.0051,.077)
        rip+=buckle(s,h,(.044,.215),(.353,.101),.007,.083)
        rip+=buckle(s,h,(-.345,-.204),(-.101,-.101),-.0031,.071)
        # One thumb-width under the top edge stands away from the
        # door just before the corner fastening.
        rip+=.0068*np.exp(-175.*(s-.261)**2-296.*(h-.208)**2)
        rip+=buckle(s,h,(-.367,.172),(-.037,-.126),.0063,.050)
        rip+=buckle(s,h,(.331,-.168),(.077,.104),.0065,.046)
        rip+=buckle(s,h,(.285,-.174),(.322,.107),-.004,.040)
    else:
        rip=buckle(s,h,(-.417,-.21),(-.128,.218),.0051,.105)
        rip+=buckle(s,h,(.444,.229),(-.063,.075),-.0058,.094)
        rip+=buckle(s,h,(-.05,-.17),(.394,-.068),.0048,.106)
        rip+=buckle(s,h,(-.428,.229),(-.181,.097),-.0038,.069)
        rip+=buckle(s,h,(-.404,.163),(-.054,-.037),.0043,.053)
        rip+=buckle(s,h,(.392,-.163),(.122,.085),.0057,.066)
        rip+=buckle(s,h,(.085,-.191),(-.128,-.038),-.0036,.062)
        rip+=buckle(s,h,(.319,.179),(-.016,.093),.0032,.049)
    for x,zc in TACKS[j]:
        rip-=.0058*np.exp(-800.*(s-x)**2-1250.*(z-zc)**2)
    return rip

def fixing_pads(k,j,bay,bed,mat):
    """Catch only the borders of the transfer with the binding tape."""
    seats=TACKS[j]
    pads=[]
    for i,(x,z) in enumerate(seats):
        a=1 if x<0 else -1
        u,v=grid(6,4)
        dx=(-.031-.009*sin(i+j))*(1-u)+(.044+.007*cos(1.7*i))*u
        dz=(.031+.004*sin(i))*(v-.5)+.0021*np.sin(u*4.+i)
        # Equal handedness on both sides keeps the normals facing out.
        h=(z+a*dz+dx*(.24*cos(i+j)))
        x=x+a*(dx+.004*v)
        d=.0014+.0012*np.sin(v*3.1)+.0009*np.sin(8.*u+v+j)
        d-=.0023*(2*v-1)**6+.0019*(2*u-1)**8
        ob=new(k,'Marking tie %d.%d'%(j,i),bay)
        pads.append(ob)
        surface(ob,on_surface(bed,x,h,d),mat[('5mil','tape','thin','2mil')[(i+j)%4]],30)
    bed=index(pads)
    eyelets(new(k,'Marking snaps %d'%j,bay),bed,seats,.0116,mat)

def quad_iv_flag(bay,bed):
    """Bend the shared flag as one laminate. Inlay the factory stars into
    the canton so they cannot dip under it when the surface buckles.
    """
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector
    ob=children(bay,'Quad IV flag')[0]
    mesh=ob.data
    pigments=list(mesh.materials)
    vv=[tuple(v.co[:2]) for v in mesh.vertices]
    quads=[([vv[i] for i in f.vertices],f.material_index) for f in mesh.polygons if len(f.vertices)==4]
    stars=[[vv[i] for i in f.vertices] for f in mesh.polygons if len(f.vertices)>4]
    pts,faces,ink=[],[],[]
    # The grid for the stripes also sets the exact edges of the canton.
    for (a,b,c,d),colour in quads:
        if colour==2:
            left,right,bot,top=a[0],b[0],a[1],c[1]
            continue
        rows=2
        cols=round((b[0]-a[0])*50.4)
        start=len(pts)
        for y in np.linspace(a[1],c[1],rows+1):
            for x in np.linspace(a[0],b[0],cols+1):
                pts.append((x,y))
        for q in range(rows):
            for i in range(cols):
                t=start+q*(cols+1)+i
                faces.append((t,t+1,t+2+cols,t+1+cols))
                ink.append(colour)
    boundary=[(left,bot),(right,bot),(right,top),(left,top)]
    coords=list(map(Vector,boundary))
    edges=[(0,1),(1,2),(2,3),(3,0)]
    for shape in stars:
        off=len(coords)
        edges.extend((off+i,off+(i+1)%len(shape)) for i in range(len(shape)))
        coords.extend(map(Vector,shape))
    art=BVHTree.FromPolygons([(x,y,0.) for x,y in coords],
        [list(range(i,i+10)) for i in range(4,len(coords),10)])
    for x in np.linspace(left,right,15)[1:-1]:
        coords.extend((Vector((x,bot)),Vector((x,top))))
    for y in np.linspace(bot,top,15)[1:-1]:
        coords.extend((Vector((left,y)),Vector((right,y))))
    verts,_,tri,*_=delaunay_2d_cdt(coords,edges,[],0,.000001,False)
    start=len(pts)
    pts.extend(map(tuple,verts))
    for face in tri:
        x,y=sum((verts[i] for i in face),Vector((0.,0.)))/3
        ink.append(0 if art.ray_cast((x,y,.01),(0,0,-1),.02)[0] is not None else 2)
        faces.append(tuple(start+i for i in face))
    # Fold the perimeter back onto the underlying door.
    x,h=np.array(pts).T
    z=MARKING_Z+h-.009*x+.0037*np.sin(12*x+4*h)+.0021*np.sin(29*x-h*6.)
    x=x+.0046*h+.0024*np.sin(18*h+5*x)
    y=on_surface(bed,x,z,.0024)[1]
    # Only a short part of the top lip curls clear.
    y-=.0048*np.exp(-260.*(x-.254)**2-1240.*(h-.187)**2)
    xyz=np.stack((x,y,z),axis=1).tolist()
    def edge(a,b,k):
        return abs(a-b)<.00001 and abs(abs(a)-k)<.00001
    for face,colour in zip(list(faces),list(ink)):
        for i,ii in zip(face,face[1:]+face[:1]):
            if edge(pts[i][0],pts[ii][0],.95*.365) or edge(pts[i][1],pts[ii][1],.5*.365):
                n=len(xyz)
                xyz.extend((x[t],y[t]+.0025,z[t]) for t in (i,ii))
                faces.append((n,n+1,ii,i))
                ink.append(colour)
    mesh=reshape(ob,xyz,faces,sharp=32).data
    mesh.materials.clear()
    for m in pigments:
        mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',np.asarray(ink,dtype=np.int32))

def on_surface(tree,x,z,off):
    """Turn a lap over a previously developed surface."""
    x,z=np.broadcast_arrays(x,z)
    y=np.array([seat(tree,X,Z)[0].y for X,Z in zip(x.ravel(),z.ravel())]).reshape(x.shape)
    return x,y-off,z

def turned_edge(ob,tree,x0,z0,x1,z1,w,mat,tuck=0.):
    """Slender edge seal, cut ends pressed down."""
    n=max(5,round(math.hypot(x1-x0,z1-z0)/.014))
    u,v=grid(n,5)
    a=math.atan2(z1-z0,x1-x0)
    edge=w*(v-.5)+.0026*np.sin(13*u)+.001*np.sin(39*u)
    x=x0+u*(x1-x0)-sin(a)*edge
    z=z0+u*(z1-z0)+cos(a)*edge
    d=.00079+.00138*np.sin(pi*v)+.00045*np.sin(20*u+v*2)
    d-=.0016*(2*v-1.)**14
    d-=tuck*(u**15+(1.-u)**15)
    return surface(ob,on_surface(tree,x,z,d),mat,28)

def mesa(k,bay,mat):
    panel=children(bay,'MESA panel')[0]
    door_skin(7,panel,mat,index(children(bay,'Insulation')))
    tree=index([panel])
    quad_iv_flag(bay,tree)
    fixing_pads(k,7,bay,tree,mat)
    # Hinge under a turned black lip. Two partial tape strips, one
    # bright at a nick in the top edge. The lower pocket remains closed.
    ob=new(k,'MESA upper turn',bay)
    turned_edge(ob,tree,-.470,2.528,.467,2.517,.058,mat['black'],.002)
    turned_edge(new(k,'MESA short lap',bay),tree,-.451,2.480,-.126,2.475,.016,mat['5mil'])
    turned_edge(new(k,'MESA side lap',bay),tree,.476,1.806,.455,2.282,.012,mat['2mil'])
    eyelets(new(k,'MESA press studs',bay),tree,MESA_SNAPS,.0098,mat)


# The dark aft cover has a soft inner stack and a tensioned outer flap.
# Areas around the catch and along the closing edge get the sharp creases.
AFT_FOLDS=(
    ((-.564,1.840),(-.366,2.391),.021,.155),
    ((-.495,1.926),(-.221,2.022),-.012,.083),
    ((-.563,1.892),(-.064,2.306),-.017,.079),
    ((-.086,2.243),(.197,2.055),.011,.086),
    ((.112,2.269),(.485,1.824),.014,.142),
    ((.586,2.446),(.423,1.956),-.016,.093),
    ((.572,1.785),(.281,2.034),-.008,.089),
    ((.138,2.527),(.213,2.152),-.014,.083),
    ((-.543,2.479),(.083,2.258),.009,.116)
)

def binding(k,bay,bed,name,a,b,width,finish,seed,lift=0.,crown=.0036):
    """A cut length of folded seam tape fitted on an existing panel.
    Edges and ends are pressed in, except for occasional dog-ears.
    """
    x,z=a
    dx,dz=b[0]-x,b[1]-z
    length=math.hypot(dx,dz)
    n=max(5,round(length/.018))
    u,v=grid(n,4)
    skew=.008*sin(5.4*seed)*(v-.5)
    along=length*u+skew
    across=width*((v-.5)*(1.+.057*np.sin(7*u+seed))
                  +.093*np.sin(8*u+seed)+.044*np.cos(19*u+seed*3))
    d=.0013+crown*np.sin(pi*v)*(.94+.27*np.sin(11*u+v+seed*2.38))
    d+=.0012*np.sin(u*16+v*(2.6+sin(seed))+seed)
    d-=.0029*(2*v-1.)**8+.0058*(2*u-1.)**14
    if lift:
        fold=ease((u-.69-.119*v)/.265)
        d+=fold*(lift+.006)*(.63+.37*(1.-v))
        along-=min(.011,.073*length)*fold*fold
        across+=.004*fold
    X=x+(along*dx-across*dz)/length
    Z=z+(along*dz+across*dx)/length
    ob=new(k,name,bay)
    surface(ob,on_surface(bed,X,Z,d),finish,27)
    return ob

def overleaf(k,bay,bed,name,corners,finish,rise,key,nu=31,nv=8):
    """The perimeter runs into the backing. A fold along the leading
    edge leaves a fine, broken shadow on the adjacent leaf.
    """
    u,v=grid(nu,nv)
    a,b,c,d=np.array(corners)
    path=(1-v[...,None])*(a+u[...,None]*(b-a))+v[...,None]*(d+u[...,None]*(c-d))
    x,z=path.transpose(2,0,1)
    dx,dz=b-a
    wav=.0058*np.sin(8*u+key)+.003*np.sin(21*u-key*1.5)+.0017*np.cos(36*u+v*6.)
    x=x-wav*dz/(abs(dz)+abs(dx))
    z=z+wav*dx/(abs(dz)+abs(dx))
    y0=on_surface(bed,x,z,0.)[1]
    lip=np.maximum(0,1.-abs(v*nv-1.1))
    up=.003+rise*(.42+.17*np.sin(8*u+5*v+key)+.15*np.sin(4*u-11*v))
    up+=lip*(.003+rise*(.35+.18*np.sin(22*u+key)))
    up+=buckle(u,v,(.076,.05),(.45,.88),.006,.216)
    up+=buckle(u,v,(.76,.09),(.47,.67),-.004,.197)
    up-=.004*np.exp(-((u-.215-.034*sin(key))**2*600+v**2*21))
    edge=np.minimum(np.minimum(u,1.-u)*nu,np.minimum(v,1.-v)*nv)
    up=np.maximum(up,.0025)*ease(edge)
    up-=.002*(1.-ease(edge))
    ob=new(k,name,bay)
    surface(ob,(x,y0-up,z),finish,21)
    return ob

def aft_bay(k,bay,mat):
    panel=children(bay,'Equipment bay seal')[0]
    door_skin(5,panel,mat)
    tree=index([panel])
    # A sewn return, with an uneven binding that runs short at the catch.
    # The original curve is the dark welt under the strips.
    cu=children(bay,'Closure strip')[0].data
    cu.materials[0]=mat['warm']
    cu.bevel_depth=.0062
    cu.bevel_resolution=0
    pts=[(-.58,1.807),(.62,1.81),(.612,2.521),(-.58,2.517)]
    knots=[]
    for i,p in enumerate(pts):
        x,z=p
        dx,dz=pts[(i+1)%4]
        for t in np.linspace(0,1,29,endpoint=False):
            px=x*(1-t)+dx*t+.0054*sin(12*t+3*i)
            pz=z*(1-t)+dz*t+.0039*sin(16*t+i)
            sy=seat(tree,px,pz)[0].y
            knots.extend((px,sy+.001,pz,1.))
    spline=cu.splines[0]
    spline.points.add(len(knots)//4-len(spline.points))
    spline.points.foreach_set('co',knots)
    # Discontinuous amber seals. Silver carrier visible at three cut ends.
    seals=(
        ((-.60,1.845),(-.565,2.121),.032,'5mil',0.),
        ((-.569,2.296),(-.567,2.479),.026,'thin',.011),
        ((-.578,2.504),(-.276,2.514),.034,'5mil',0.),
        ((-.035,2.529),(.136,2.519),.026,'tape',0.),
        ((.364,2.514),(.612,2.501),.028,'2mil',.014),
        ((.617,2.471),(.619,2.092),.031,'5mil',0.),
        ((.589,2.039),(.617,1.819),.039,'warm',0.),
        ((.582,1.799),(.318,1.807),.027,'tape',0.),
        ((.159,1.817),(-.062,1.812),.023,'5mil',.009),
        ((-.328,1.812),(-.557,1.811),.032,'thin',0.))
    for i,(a,b,w,colour,lift) in enumerate(seals):
        ob=binding(k,bay,tree,'Aft closure %02d'%i,a,b,w,mat[colour],i+12,lift,.006)
        if i in (1,4,7):
            bands(ob,len(ob.data.polygons)//4,[(0,2,mat['rim'])])
    flap=overleaf(k,bay,tree,'Aft cover fold',
                  ((-.505,2.390),(.533,2.348),(.559,2.485),(-.522,2.471)),
                  mat['apron'],.013,5.,33,6)
    tree=index([panel,flap])
    fasten=[(x,1.846+.0075*sin(11*x)) for x in (-.517,-.401,-.322,-.135,.061,.282,.377,.507)]
    fasten.extend([(-.504,2.384),(-.302,2.397),(.166,2.397),(.518,2.385)])
    eyelets(children(bay,'Closure pins')[0],tree,fasten,.0112,mat)
    # Two short pieces of tape hold the mitt-sized pull down.
    catch=children(bay,'Stencil')[0]
    turned_edge(catch,tree,-.068,2.266,.076,2.198,.043,mat['carbon'])
    bands(catch,len(catch.data.polygons)//5,[(1,3,mat['thin']),(5,9,mat['5mil'])])
    binding(k,bay,index([panel,catch]),'Aft catch strap',(-.017,2.225),(.021,2.282),
            .028,mat['tape'],39,.006)
    binding(k,bay,tree,'Aft corner cap',(.602,1.907),(.483,1.792),.034,mat['2mil'],40)

def transfer_height(s,z):
    """A broad crown and a slight twist between the two corner tapes."""
    h=z-MARKING_Z
    return (.012+.0084*np.cos(6.4*s-3*h)+.0023*np.sin(17*s+5*h)
            +.00126*np.sin(14*h-10*s)-.0014*np.cos(30*s-5*h)*np.sin(12*h+7*s)
            +.014*s*h+laminate(1,s,z))

def quad_i(k,bay,mat):
    """Lay both inks into the same flexible sheet. Cut the original
    glyphs into the white field so no light can leak between layers.
    """
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector
    border=children(bay,'Border')[0]
    white=children(bay,'Decal')[0]
    lines=children(bay,'Quad I')
    for line in lines:
        line.data.offset=.0045
    with bpy.context.temp_override(active_object=lines[0],object=lines[0],
                                   selected_objects=lines,selected_editable_objects=lines):
        bpy.ops.object.convert(target='MESH')
    layers=[border,white]+lines
    coords,edges,art=[],[],[]
    for ob in layers:
        i=len(coords)
        if ob.type!='MESH':
            raise RuntimeError("Could not evaluate "+ob.name)
        if ob in (border,white):
            w=max(v.co.x for v in ob.data.vertices)
            h=max(v.co.z for v in ob.data.vertices)
            if ob==white:
                ink_w,ink_h=w,h
            else:
                outer_w,outer_h=w,h
            points=[(-w,-h),(w,-h),(w,h),(-w,h)]
            outlines=[(a,(a+1)%4) for a in range(4)]
        else:
            vv=[ob.matrix_local@v.co for v in ob.data.vertices]
            points=[(p.x,p.z-MARKING_Z) for p in vv]
            # Only outside edges of the glyphs need to constrain the fold.
            runs={}
            for loop in ob.data.loops:
                e=loop.edge_index
                runs[e]=runs.get(e,0)+1
            # Split straight strokes before triangulation. Otherwise a
            # single long edge down the N can cut through a raised fold
            # even though all the surrounding vertices sit on the skin.
            outlines=[]
            for e in ob.data.edges:
                if runs.get(e.index)!=1:
                    continue
                a,b=e.vertices
                u,v=Vector(points[a]),Vector(points[b])
                steps=math.ceil((v-u).length/.017)
                for j in range(1,steps):
                    outlines.append((a,len(points)))
                    a=len(points)
                    points.append(tuple(u.lerp(v,j/steps)))
                outlines.append((a,b))
            art.append(BVHTree.FromPolygons([(u,v,0.) for u,v in points],
                                            [list(f.vertices) for f in ob.data.polygons]))
        edges.extend((i+a,i+b) for a,b in outlines)
        coords.extend(Vector(p) for p in points)
    # Carry the same bow to the exposed edge of the white transfer.
    for x in np.linspace(-ink_w,ink_w,45):
        coords.extend((Vector((x,-ink_h)),Vector((x,ink_h))))
    for z in np.linspace(-ink_h,ink_h,25):
        coords.extend((Vector((-ink_w,z)),Vector((ink_w,z))))
    for x in np.linspace(-outer_w,outer_w,45):
        for h0 in np.linspace(-outer_h,outer_h,25):
            coords.append(Vector((x,h0)))
    verts,_,tri,*_=delaunay_2d_cdt(coords,edges,[],0,.00001,False)
    x,h=np.array(verts).T
    edge=np.minimum(outer_w-np.abs(x),outer_h-np.abs(h))
    z=h+MARKING_Z+.007*x+.0031*np.sin(11*x+4*h)-.037*x*x+.0016*np.sin(24*x-8*h)
    x=x+.0036*h+.0011*np.sin(18*h-7*x)
    tree=index(children(bay,'Insulation'))
    y=on_surface(tree,x,z,.0027-.0032*(1.-ease(edge/.010)))[1]
    points=np.stack((x,y,z),axis=1)
    # Across the edges of the letters the specular roll is continuous.
    dx=(transfer_height(x+.001,z)-transfer_height(x-.001,z))/.002
    dz=(transfer_height(x,z+.001)-transfer_height(x,z-.001))/.002
    normals=np.stack((-dx,-np.ones_like(dx),-dz),axis=1)
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    groups=[[] for _ in layers]
    for face in tri:
        mid=sum((verts[i] for i in face), Vector((0.,0.)))/3
        tag=int(abs(mid.x)<ink_w and abs(mid.y)<ink_h)
        if tag:
            for j,glyph in enumerate(art,2):
                if glyph.ray_cast((mid.x,mid.y,.01),(0.,0.,-1.),.02)[0] is not None:
                    tag=j
                    break
        groups[tag].append(face)
    for ob,polys in zip(layers,groups):
        ids,ix=np.unique(np.asarray(polys).ravel(),return_inverse=True)
        finish=mat['ink'] if ob in lines else ob.data.materials[0]
        mesh=reshape(ob,points[ids].tolist(),ix.reshape(-1,3).tolist(),finish).data
        mesh.name=ob.name
        mesh.normals_split_custom_set_from_vertices(normals[ids].tolist())
    fixing_pads(k,1,bay,tree,mat)

def hood(k,bay,mat):
    """Covered projection on Quad II. Pull the six gussets over the
    sloped front and tape the apex twice as in the coating reference.
    """
    walls=children(bay,'Hood wall')
    lid=children(bay,'Hood flap')[0]
    peak=children(bay,'Hood top')[0]
    fabric=mat['black']
    # Factory ordering around the six corners at the root.
    corners=children(bay,'Hood splice')[0]
    back=np.array([tuple(p.co)[:3] for p in corners.data.splines[0].points])
    front=back*np.array([.59,1.,.62])+np.array([0.,-.233,.781])
    # Tuck behind the face at the root to avoid tiny openings.
    back[:,1]=-A+.038
    def drape(ob,a,b,c,d,i):
        u,v=grid(22,16)
        plane=(1-v[...,None])*((1-u[...,None])*a+u[...,None]*b)
        plane+=v[...,None]*((1-u[...,None])*d+u[...,None]*c)
        normal=np.cross(b-a,d-a)
        normal/=np.linalg.norm(normal)
        f=(.0074*np.sin(12.*u+3*v+i)+.0043*np.sin(v*16-8.7*u+2*i))
        f+=buckle(u,v,(.03,.07),(.86,.81),.015,.23)
        f+=buckle(u,v,(.944,.177),(.42,.93),-.011,.18)
        f*=ease(7*np.minimum(u,1-u))*ease(7*np.minimum(v,1-v))
        points=plane+f[...,None]*normal
        surface(ob,points.transpose(2,0,1),fabric,19)
    for i,ob in enumerate(walls):
        b=(i+1)%len(walls)
        drape(ob,back[i],back[b],front[b],front[i],i)
    drape(lid,*front[[0,1,2,5]],6)
    drape(peak,*front[[5,2,3,4]],7)
    # Follow the actual contact of the hood with the main blanket.
    tree=index(children(bay,'Insulation')+walls+[lid,peak])
    cu=corners.data
    cu.materials[0]=mat['5mil']
    coords=[]
    for i,a in enumerate(back):
        b=back[(i+1)%6]
        for r in np.linspace(0.,1.,17,endpoint=False):
            x,_,z=a*(1-r)+b*r
            pt,_=seat(tree,x,z)
            coords.extend((x,pt.y-.0007,z,1.))
    path=cu.splines[0]
    path.points.add(len(coords)//4-len(path.points))
    path.points.foreach_set('co',coords)
    # Hood tape, angles differing slightly at the two upper corners.
    tabs=children(bay,'Corner strip')
    turned_edge(tabs[0],tree,-.391,1.831,-.335,1.767,.025,mat['tape'])
    turned_edge(tabs[1],tree,.34,2.248,.404,2.219,.023,mat['tape'])
    turned_edge(tabs[2],tree,-.071,2.452,.028,2.510,.028,mat['thin'])
    tree=index(children(bay,'Insulation')+walls+[lid,peak,tabs[2]])
    turned_edge(new(k,'Hood reinforcement',bay),tree,-.026,2.504,.069,2.468,.024,mat['2mil'])
    pos=[(-.14,1.962),(.152,1.958),(-.104,2.117),(.13,2.109)]
    eyelets(new(k,'Hood fasteners',bay),tree,pos,.0074,mat)

def deck(k,j,bay,mat):
    """Fold the upper wedge over the rim. The jet stays land at its edge.
    KEEL owns the matching lower wedge.
    """
    wedge=children(bay,'Deck')[0]
    # The broad hidden deck wedges only need to carry two long pulls.
    # Spend the finer tessellation on the corners seen from below.
    u,v=grid(25,21)
    r=A*(1-v)+.591*v
    s=(2*u-1)*r*(H/A)
    h=.0051*np.sin(12.*s-6.*r+j)+.0033*np.sin(7.*s+13.*r+1.4*j)
    # Creases from the bolt seats toward alternating spoke edges.
    h+=buckle(s,r,(-.45,1.192),(.47,2.031),.017,.141)
    h+=buckle(s,r,(.04,1.244),(-.57,1.99),-.012,.112)
    h+=.009*np.exp(-((u-.049)*60)**2)
    h*=ease(np.minimum(u,1.-u)*19)*ease(np.minimum(v,1.-v)*17.)
    surface(wedge,(s,-r,TOP+h),mat['5mil'],20)
    # Narrow radial lap from beneath the interstage shield. Break at
    # the outer edge, clear of all four truss bearings.
    u,v=grid(5,39)
    r=A-.061-v*1.365
    s=(-r*H/A+.012)+u*.036
    bed=index([wedge])
    z=np.array([bed.ray_cast((x,-y,TOP+.23),(0.,0.,-1.))[0].z
                for x,y in zip(s.ravel(),r.ravel())]).reshape(s.shape)
    z=z+.0014+np.sin(pi*u)*.0011+.0004*np.sin(r*27-j)
    z=z-.0020*(2*u-1)**10-.003*(2*v-1)**26
    surface(new(k,'Deck tape %d'%j,bay),(s,-r,z),mat['tape'],22)

def ferrule(k,parent,name,origin,profile,mat,materials,n):
    """A turned, stepped seat, with its dark insulating gasket."""
    x,y,z=origin
    verts=[]
    for radius,h in profile:
        verts.extend([(x+radius*cos(i*2*pi/n),y+radius*sin(i*2*pi/n),z+h) for i in range(n)])
    faces=[]
    for t in range(0,n*(len(profile)-1),n):
        for i in range(n):
            a,b=t+i,t+(i+1)%n
            faces.append((a,b,b+n,a+n))
    ob=k.mesh(name,verts,faces,mat['rim'],parent,smooth=True)
    ob.data.set_sharp_from_angle(angle=radians(29))
    for key,stations in materials:
        slot=len(ob.data.materials)
        ob.data.materials.append(mat[key])
        for station in stations:
            for f in ob.data.polygons[station*n:station*n+n]:
                f.material_index=slot
    return ob

def joints(k,mat):
    """Keep the four capped bolts and the umbilical in their factory frames."""
    descent=base.obj('BASE_Descent')
    for joint in children(descent,'Stage join'):
        bolt=children(joint,'Ascent bolt')[0]
        x,y,_=bolt.location
        ferrule(k,joint,'Stage tie foot',(x,y,TOP),
                 ((.15,-.02),(.15,.002),(.146,.012),(.127,.017),
                  (.123,.018),(.096,.018),(.094,.028),(.079,.035)),
                 mat,(('5mil',(0,1,2)),('black',(4,5))),32)
        ferrule(k,joint,'Stage tie shoulder',(x,y,TOP),
                 ((.086,.10),(.101,.109),(.103,.122),(.095,.126),
                  (.094,.134),(.099,.136),(.101,.141),(.112,.156)),
                 mat,(('black',(3,4)),('thin',(1,))),32)
    ferrule(k,descent,'Interconnect blanket lip',(0.,0.,TOP),
             ((.68,-.032),(.683,.002),(.677,.012),(.654,.017),
              (.647,.047),(.641,.051),(.64,.086),(.618,.089)),
             mat,(('black',(0,1,2,3,6)),('5mil',(4,5))),72)



# Returns above the transfer and beside the two doors. The stepped edges
# follow the guard pickups. Keep the open middle of each leaf very quiet.
EDGE_TAPE={
  1:(
      ((-.747,2.497),(-.667,2.463),.039,'thin',.008),
      ((-.696,2.478),(-.636,2.383),.028,'5mil',0.),
      ((-.553,2.979),(-.447,2.996),.035,'tape',0.),
      ((-.428,3.081),(-.102,3.082),.021,'rim',0.),
      ((.058,3.077),(.413,3.088),.032,'5mil',0.),
      ((.447,2.706),(.540,2.731),.031,'tape',.011),
      ((.539,2.767),(.591,2.671),.029,'thin',0.),
      ((.694,2.365),(.783,2.359),.035,'5mil',.008),
      ((.747,2.030),(.759,1.835),.025,'2mil',0.),
      ((.481,1.760),(.579,1.742),.025,'thin',0.),
      ((.002,1.735),(-.164,1.722),.027,'tape',0.),
      ((-.411,1.718),(-.589,1.738),.032,'5mil',0.)),
  7:(
      ((-.793,2.560),(-.734,2.646),.027,'tape',0.),
      ((-.680,2.736),(-.553,2.732),.022,'2mil',.012),
      ((-.449,2.695),(-.355,2.701),.039,'warm',0.),
      ((-.328,3.078),(-.065,3.084),.029,'5mil',0.),
      ((.086,3.070),(.436,3.078),.018,'rim',0.),
      ((.328,2.740),(.418,2.753),.037,'thin',0.),
      ((.421,2.776),(.460,2.694),.022,'tape',.008),
      ((.486,2.333),(.418,2.360),.028,'5mil',0.),
      ((.532,1.834),(.584,1.758),.026,'thin',0.),
      ((-.699,1.729),(-.431,1.741),.027,'5mil',0.))
}

def facing(k,j,bay,mat):
    base_panels=children(bay,'Insulation')
    bed=index(base_panels)
    if j==1:
        # A separate, slightly wider side return on this quadrant.
        wing=overleaf(k,bay,bed,'Pressed side return',
             ((.516,1.788),(.797,1.748),(.777,2.693),(.444,2.652)),
             mat['warm'],.011,1.7,10,31)
        cuff=overleaf(k,bay,bed,'Apron inner flap',
             ((-.782,2.49),(-.249,2.556),(-.229,2.692),(-.781,2.737)),
             mat['apron'],.011,4.9,21,7)
        added=[wing,cuff]
        studs=[(.527,1.816),(.571,2.122),(.545,2.291),(.502,2.564),
               (.743,2.410),(-.694,2.524),(-.599,2.537),(-.322,2.583)]
    else:
        # One tapered patch by the closure. The door itself stays shut.
        wing=overleaf(k,bay,bed,'MESA return',
             ((-.796,1.792),(-.589,1.811),(-.548,2.673),(-.751,2.732)),
             mat['carbon'],.008,3.4,8,26)
        added=[wing]+children(bay,'MESA panel')
        studs=[(-.684,1.833),(-.745,1.96),(-.642,2.292),(-.609,2.546)]
    outer=base_panels+added+children(bay,'Flap')+children(bay,'Seal')
    bed=index(outer)
    eyelets(new(k,'Return studs %d'%j,bay),bed,studs,.0112,mat)
    # The dark edge leaves room for small interrupted bands of carrier.
    bed=index(outer+children(bay,'F.Belt return'))
    for i,(a,b,w,key,lift) in enumerate(EDGE_TAPE[j]):
        binding(k,bay,bed,'Return tab %d.%02d'%(j,i),a,b,w,mat[key],j*19+i,lift)
    return added



def outrigger_lap(k,bay,mat):
    # The second face seen broadside when Eagle first pulls clear.
    # Tape ends tucked over the folded amber flange, bare aluminium
    # where the outer ply doubles back.
    bed=index(children(bay,'Insulation'))
    lip=overleaf(k,bay,bed,'Lower amber tuck',
                ((-.607,1.723),(.533,1.753),(.477,1.880),(-.584,1.847)),
                mat['5mil'],.011,7.2,61,8)
    bed=index([lip]+children(bay,'Insulation'))
    for i,(a,b,width,key) in enumerate((
        ((-.488,1.813),(-.403,1.883),.034,'tape'),
        ((-.401,1.852),(-.228,1.852),.022,'thin'),
        ((-.132,1.833),(-.083,1.893),.035,'rim'),
        ((.035,1.861),(.276,1.878),.032,'thin'),
        ((.303,1.789),(.236,1.903),.024,'5mil'),
        ((.415,1.88),(.477,1.843),.033,'tape'),
        ((.665,2.562),(.791,2.506),.029,'thin'),
        ((-.737,2.25),(-.721,2.004),.034,'tape'))):
        binding(k,bay,bed,'Bay six seal %d'%i,a,b,width,mat[key],6+i,.008 if i==5 else 0.)

def build():
    k=base.kit('WRAP')
    mat=films()
    face_finishes(mat)
    for j in range(BAYS):
        bay=base.obj('WRAP_Bay %d'%j)
        deck(k,j,bay,mat)
        blankets(j,bay,mat)
        corner(j,bay,mat)
        if j in (0,1):
            amber_lap(k,j,bay,mat)
        hem(k,j,bay,mat)
        if j%2:
            aprons(j,bay,mat)
            gutter(k,j,bay,mat)
        if j==1:
            quad_i(k,bay,mat)
        if j==3:
            hood(k,bay,mat)
        if j==5:
            aft_bay(k,bay,mat)
        if j==6:
            outrigger_lap(k,bay,mat)
        if j==7:
            mesa(k,bay,mat)
        if j%2:
            leaves=facing(k,j,bay,mat) if j in (1,7) else []
            tabs(j,bay,mat,leaves)
            snaps(k,j,bay,mat,leaves)
    joints(k,mat)
