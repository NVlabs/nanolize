"""Columbia CSM-107, from the shoulder to the rolled edge of the forward shield.
Dimensions in CSM aft-rim metres. Angles here start at the side hatch, + to
the EVA light. Heights on a patch are positive outward from the conical skin.
The shared aperture frames have +X across the pane, -Y out, +Z toward the nose.

Extend by adding a fitting on deck() or a profile in follow_skin(). For faces
under glass, register a convex cut before tapes(). The latter reuses the
factory shells and stores the finish on them. laid_on() then fits the short
plies to the actual surface. The primary motion comes from CSM.CM and its reflections. A few folds
respond to mechanical contact with short, baked shape-key envelopes.
"""
import bpy
from math import sin, cos, tan, exp, pi, tau, radians, sqrt, atan2
from random import Random
from mathutils import Vector
import base
import shared as sh

SEED = 1071969
RUNS = (180, 104)
SHOULDER_Z, BREAK_Z, TIP_Z = 4.709, 6.337, 6.872
SLOPE = tan(sh.CSM_HATCH_ANGLE)
C, S = cos(sh.CSM_HATCH_ANGLE), sin(sh.CSM_HATCH_ANGLE)
# Five tape finishes. Pairs are roughness and metal fraction.
STOCK = ((.051,.976), (.073,.968), (.099,.963), (.138,.954), (.190,.943))
# Index in the upper course, axial position, length, tilt of the pinch.
PINCH = ((1,6.833,.024,.28), (4,6.767,.042,-.11), (-2,6.808,.031,-.24),
         (10,6.653,.05,.28), (-6,6.855,.018,.15), (-9,6.706,.053,.12),
         (-14,6.511,.034,.33), (-17,6.667,.061,-.26), (16,6.414,.04,-.22),
         (22,6.791,.048,.14), (30,6.548,.043,.11), (-41,6.446,.064,.4))
# A few longer, shallow ridges where the squeegee pressure ran out.
# Strip index, station, e-fold length, height, origin, skew across strip.
RIDGES = ((-18,6.58,.098,.00061,.38,.12), (-18,6.741,.048,.00056,.73,-.17),
          (-19,6.72,.148,-.00047,.42,.09), (-20,6.422,.054,.00056,.69,-.28),
          (-21,6.764,.079,.00041,.46,.16), (-22,6.54,.127,.00052,.34,.19),
          (10,6.725,.064,.00053,.51,-.14), (13,6.47,.091,-.00043,.66,-.21),
          (32,6.57,.163,.00045,.62,.14),
          (-16,6.484,.058,.00076,.62,.19),(-16,6.718,.081,-.00093,.33,-.21),
          (-17,6.575,.104,-.00084,.47,-.15),(-18,6.701,.045,.00066,.59,.27),
          (-23,6.566,.069,.00092,.52,-.19),(-20,6.745,.073,-.00059,.32,.13))
DIMPLES = ((7,6.727,.021), (0,6.784,.009), (-11,6.571,.014), (-4,6.838,.012),
           (-3,6.767,.011), (3,6.794,.008), (-8,6.612,.022), (-19,6.493,.016),
           (-21,6.753,.011), (5,6.544,.033), (-17,6.673,.021), (1,6.485,.027),
           (-2,6.831,.006), (6,6.797,.009), (-4,6.802,.007), (10,6.736,.013))
# A few films coming from different rolls in the upper course. Finish,
# metal fraction, and a slight colour shift from the optical coating.
REMNANTS = {-21:(.060,.976,.09), -19:(.048,.976,.03), -17:(.103,.958,.33),
            -10:(.141,.952,.58), -7:(.190,.939,.23), -5:(.069,.968,.14),
            -3:(.091,.975,.06), -2:(.135,.951,.67), -1:(.072,.971,.025),
            0:(.056,.972,.11), 1:(.089,.955,.08), 2:(.053,.976,.18),
            3:(.165,.947,.34), 5:(.107,.956,.66), 8:(.080,.970,.06)}
def joint(n,i,z):
    # Placement errors accrue across the width of a run, with a very
    # gentle drift between the two ends. Both neighbours use the same line.
    p=i%n
    t=((z-BREAK_Z)/.535 if n==104 else (z-SHOULDER_Z)/1.628)-.5
    return (i+.065*cos(p*2.617+.35)+.061*sin(p*1.739)+
            t*(.139*sin(4.298*p+.471)+.050*cos(p*13.6))+
            .016*sin(11.3*z+p*3.28)+.005*sin(z*36.3+p*1.68))

def course_width(i,z):
    a=joint(104,i,z)
    b=joint(104,i+1,z)
    return (a+b)*pi/104,(b-a)*tau*radius(z)/104
SPLICES = (2, 8, 9, 17, 25, 32, 37, 48, -48, -38, -28, -16, -10, -8, -4, -1)
# Position and length of short, staggered tabs. A couple bridge a butt
# joint farther from the ring. Most stop beneath the narrow folded roll.
SHORT_PLY = {-18:(6.364,.029), -19:(6.813,.032), 4:(6.829,.016),
             -5:(6.827,.041), -22:(6.601,.028), -24:(6.379,.047),
             -12:(6.683,.027), 13:(6.813,.029), -7:(6.376,.041),
             6:(6.819,.058),12:(6.585,.038), -14:(6.566,.019),
             10:(6.374,.031),-20:(6.469,.022)}
PACKED_ENDS = (-1,-4,2,-19,-22,6,9)
DOUBLE = (2, 9, -4, -10)
# Material turned over the accessible side of the shoulder, near camera.
FINE_ENDS = (2, -1, -4, 4, 6)
# Silicate brush marks in strip-local coordinates, laid up near the ends.
# strip, position across strip, axial station, brush width (fraction), run (m)
CURE=((-8,.94,6.421,.089,.045), (-8,.77,6.390,.14,.039),
      (3,.86,6.813,.092,.032), (3,.95,6.819,.049,.029),
      (13,.312,6.404,.222,.041), (-12,.71,6.790,.129,.039))
CLIPS_PER_SIDE = 3
HATCH_BOLTS = 16

SEAL_PATCHES=((-13.4,6.365,.014),(-26,6.318,.019),
              (19.6,6.320,.014),(28.4,6.366,.013),
              (55.,6.368,.022),(-97.,6.312,.018),
              (129.6,6.318,.014),(164.,6.364,.018))
ADHESIVE=(2,-8,17,-1,-5,-22,6)

# Dimensions of the side hatch in developed coordinates (lateral, slant).
HATCH_SHAPE=((-.445,-.505),(.445,-.505),(.486,-.454),(.407,.307),
             (.353,.351),(-.353,.351),(-.407,.307),(-.486,-.454))
LATCH_CENTRES=((-.307,.047),(.307,.047),(-.327,-.201),(.327,-.201))
RUBBED=(0,2,3)
EVA_ANGLE=radians(61.)
ACCESS_AZ=(29,49,110)

PANE_STYLES=(('Hatch window','hatch'),('Side window','side'),('Rendezvous glass','tri'))
WIPE_SEED=13
RANDOM_OFFSETS=dict(splices=24, clippings=89, bezel=11, hatch=152)
HATCH_HINGES=(-.286,.286)
MAST_BANDS=((.024,.060,.024,'satin'),(.060,.012,.018,'dark'),
            (.079,.035,.014,'white'),(.51,.014,.012,'dark'),
            (.527,.011,.011,'satin'),(.980,.024,.013,'dark'))
FILLET_POSITIONS=((-39.8,5.002,.207,.026),(-40.9,4.94,.061,.014),
             (38.24,4.938,.101,.019),(38.43,5.082,.173,.029),
             (-100.2,4.907,.109,.014),(101.1,5.077,.178,.023))

def radius(z):
    return 1.920 - (z - SHOULDER_Z)*SLOPE

def polar(a, r, z):
    return (r*sin(a), -r*cos(a), z)

def skin(a, z, h=0.):
    return polar(a, radius(z)+h, z)

def originals(kind):
    prefix = 'MIRROR_CSM.' + kind
    return [o for o in base.collection('MIRROR').objects
            if o.name==prefix or o.name.startswith(prefix+'.')]

def remesh(ob, vv, ff, mats, indices=None, smooth=True):
    me = ob.data
    me.clear_geometry()
    me.materials.clear()
    me.from_pydata(vv, [], ff)
    for m in mats:
        me.materials.append(m)
    if indices is not None:
        me.polygons.foreach_set('material_index', indices)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True]*len(ff))
    me.update()
    return me

def quad_grid(n, m, closed=True):
    return [(j+i, j+(i+1)%n, j+(i+1)%n+n, j+i+n)
            for j in range(0,(m-1)*n,n)
            for i in range(n if closed else n-1)]

# Thermal film and folded terminations

def tape_material(k):
    # Film conforms to applied pressure on the honeycomb. Small, longitudinal
    # waviness modulates the *normal*. The reflected set supplies all colour.
    m = k.mat('SiO over aluminised film','D8E1E4',.974,.12)
    nt = m.node_tree
    nodes, link = nt.nodes, nt.links.new
    p = nodes.get('Principled BSDF')
    def node(kind, x, y):
        a = nodes.new('ShaderNode'+kind)
        a.location = (x,y)
        return a
    def attr(name,y):
        a=node('Attribute',-510,y)
        a.attribute_name = 'MIRROR_'+name
        return a.outputs['Fac']
    def noise(sock, scale, detail, x, y):
        a=node('TexNoise',x,y)
        a.inputs['Scale'].default_value=scale
        a.inputs['Detail'].default_value=detail
        a.inputs['Roughness'].default_value=.47
        link(sock,a.inputs[0])
        return a.outputs['Fac']
    def calc(op,x,y,*values):
        a=node('Math',x,y)
        a.operation=op
        for i,v in enumerate(values):
            if isinstance(v,(int,float)): a.inputs[i].default_value=v
            else: link(v,a.inputs[i])
        return a.outputs[0]
    xyz = node('TexCoord',-1370,-310).outputs['Object']
    roll = node('Attribute',-1370,-662)
    roll.attribute_name='MIRROR_grain'
    film = noise(roll.outputs['Vector'], 108., 2.3,-886,-200)
    micro = noise(xyz, 345., 1.9,-886,-570)
    shine = calc('MULTIPLY_ADD',-510,600,film,.088,-.044)
    shine = calc('MULTIPLY_ADD',-286,598,micro,.034,shine)
    shine = calc('ADD',-72,588,shine,attr('finish',333))
    # A small amount of photographed wiping in the gloss, at physical size.
    # SiO cured differently at returned ends and at a few squeezed edges.
    import assets
    im=node('TexImage',-902,1180)
    before=set(bpy.data.images)
    im.image=assets.image(assets.path('acg_surfaceimperfections003','opacity'),'Non-Color')
    if im.image not in before: im.image.name='MIRROR_Wipe marks'
    im.projection='BOX'
    im.projection_blend=.39
    mapping=node('VectorMath',-1160,1135)
    mapping.operation='MULTIPLY'
    mapping.inputs[1].default_value=(1.22,1.22,1.08)
    link(xyz,mapping.inputs[0])
    link(mapping.outputs[0],im.inputs[0])
    veil=im.outputs[0]
    cured=attr('cure',966)
    spread=calc('MULTIPLY_ADD',153,814,cured,.119,shine)
    spread=calc('MULTIPLY_ADD',379,814,veil,.048,spread)
    link(calc('SUBTRACT',572,804,spread,.024),p.inputs['Roughness'])
    tint = node('MixRGB', 343,515)
    tint.inputs[1].default_value=sh._rgba('D5DFE4')
    tint.inputs[2].default_value=sh._rgba('E0DCD3')
    link(attr('oxide',1440),tint.inputs[0])
    link(tint.outputs[0],p.inputs['Base Color'])
    scatter=calc('MULTIPLY_ADD',-301,82,veil,-.017,attr('coverage',55))
    scatter=calc('MULTIPLY_ADD',-85,143,cured,-.049,scatter)
    scatter=calc('MULTIPLY_ADD',136,206,film,.020,scatter)
    link(calc('ADD',385,173,scatter,-.009),p.inputs['Metallic'])
    height = calc('MULTIPLY_ADD',-512,-413,micro,.023,film)
    b = node('Bump',-226,-333)
    b.inputs['Distance'].default_value=.000134
    b.inputs['Strength'].default_value=.7
    link(height,b.inputs['Height'])
    link(b.outputs[0],p.inputs['Normal'])
    p.location = (858,554)
    nodes.get('Material Output').location=(1180,580)
    return m

def seal_material(k,name,colour,metal,rough,frequency,depth,variation):
    # Tiny bubbles and the local depth of a bead affect the amount
    # of pigment under a glancing ray. Keep the colour range narrow.
    m=k.mat(name,colour,metal,rough,noise=frequency,bump=depth)
    nt=m.node_tree
    grain=next(n for n in nt.nodes if n.type=='TEX_NOISE')
    value=nt.nodes.new('ShaderNodeMapRange')
    value.location=(-513,442)
    value.inputs['To Min'].default_value=1.-variation
    value.inputs['To Max'].default_value=1.+variation
    nt.links.new(grain.outputs['Fac'],value.inputs[0])
    scale=nt.nodes.new('ShaderNodeVectorMath')
    scale.location=(-272,437)
    scale.operation='SCALE'
    scale.inputs[0].default_value=m.diffuse_color[:3]
    nt.links.new(value.outputs[0],scale.inputs['Scale'])
    nt.links.new(scale.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])
    return m

def palette(k):
    return dict(film=tape_material(k),
        lap=k.mat('Exposed tape selvage','A7B1B3',.91,.25,noise=160,bump=.000024),
        alu=k.mat('Machined Al','D3D4CA',.87,.23,noise=195,bump=.000021),
        satin=k.mat('Dural satin',sh.DURAL,.76,.35,noise=139,bump=.00004),
        black=k.mat('Seal rubber',sh.CARBON,.07,.54,noise=96,bump=.00008),
        white=k.mat('Adhesive',sh.PORCELAIN,.23,.38,noise=110,bump=.00004),
        dark=k.mat('Treated alloy','646968',.78,.345,noise=96,bump=.000034),
        packing=seal_material(k,'Pigmented edge sealer','403A38',.36,.48,213,.00021,.78),
        rim=seal_material(k,'Rubber compression strip','262523',.11,.45,307,.000221,.57),
        brown=seal_material(k,'Bonding compound','694E3F',.40,.412,287,.000306,.89),
        bright=k.mat('Tool polish','E5E5DA',.938,.206,noise=246,bump=.000015),
        return_m=k.mat('Double film','D5DCDB',.95,.128,noise=119,bump=.000104))

# Wipes on the developed cone next to the five openings. The operator's
# change of direction leaves a narrow burnish on the return stroke.
WIPES=((-64,5.53,.23,.065,-.27),(-32,5.795,-.155,.112,.29),
       (0,5.815,.17,.119,-.52),(32,5.795,.146,-.069,-.13),
       (64,5.53,-.213,-.047,.14))

def edge_polish(v):
    x,y,z=v
    if not 5.10<z<6.19: return 0.
    az=atan2(x,-y)
    s=0.
    for deg,zc,dx,dz,tilt in WIPES:
        if abs(az-radians(deg))>.46: continue
        t=(z-zc-dz)/C
        u=(az-radians(deg))*radius(z)-dx+t*tilt
        s+=.48*exp(-((u+.024)/.065)**2-(t/.217)**2)
        s+=.27*exp(-((u-.036)/.019)**2-((t-.055)/.15)**2)
    return s

def tapes(mat,holes):
    """Re-form both shared shells in place. The closing 3 percent of every
    run is the step down from the overlap onto its neighbour. No open cracks.
    """
    rng=Random(SEED)
    surfaces=sorted(originals('Kapton strips'),key=lambda ob:ob.data.vertices[0].co.z)
    for course,ob in enumerate(surfaces):
        n=RUNS[course]
        step=tau/n
        if course:
            # Resolve the outer 1–2 mm and the pinched folds independently.
            # Put more vertices under the glancing view at the hatch.
            fine=(0,.028,.074,.138,.211,.292,.374,.456,.538,.621,.71,.799,.887,.944,.969,.988)
            medium=(0,.036,.096,.201,.355,.515,.673,.814,.911,.967,.988)
            reverse=(0,.056,.32,.631,.893,.967)
            rows=[fine if -8<=i<=8 or -24<=i<=-15 else medium if abs(i)<=27 else reverse
                  for i in ((j+n//2)%n-n//2 for j in range(n))]
            zs=[BREAK_Z,6.354,6.362,6.377]
            zs += [6.395+i*.022 for i in range(14)]
            zs += [6.7+i*.010 for i in range(8)]
            zs += [6.779+i*.005 for i in range(11)]
            zs += [6.834,6.839,6.844,6.848,6.852,TIP_Z]
        else:
            rows=[(0,.043,.182,.428,.695,.89,.968)]*n
            zs=[SHOULDER_Z,4.721,4.792,4.954,5.162,5.396,5.632,5.874,6.078,
                6.243,6.309,6.329,BREAK_Z]
        count=sum(map(len,rows))
        ff=quad_grid(count,len(zs))
        knots=[]
        for i in range(n):
            stock = rng.choices(STOCK,weights=(2,6,9,4,1))[0]
            knots.append((rng.uniform(-.029,.029),rng.uniform(0,tau),
                          rng.uniform(.60,1.25),rng.uniform(-.000365,.000365),
                          stock[0]+rng.uniform(-.006,.006),stock[1]+rng.uniform(-.002,.002)))
        vv,ids,finish,coverage,cure,grain,oxide=[],[],[],[],[],[],[]
        for j,z in enumerate(zs):
            w=z-zs[0]
            for i,(offset,phase,tension,bow,rough,metal) in enumerate(knots):
                idx=(i+n//2)%n-n//2
                a,b=joint(n,i,z),joint(n,i+1,z)
                # Nominal double thickness at the lap. The pressure changes
                # with both reel tension and distance from the working end.
                lift=.000285*tension*(1+.35*sin(33*w+phase)+.16*sin(114*w-3.8*phase))
                tint=.11+.094*sin(phase*1.45)
                if .4 < phase < .92: tint+=.23
                if course and idx in REMNANTS: rough,metal,tint=REMNANTS[idx]
                metal=(.963 if course else .964)+(metal-.963)*(.46 if course else .24)
                if not course:
                    rough=.113+(rough-.105)*.66
                pitch=offset*(.013 if idx>=-15 else .017)
                for u in rows[i]:
                    # Broad press marks taper away just before the lapped edge.
                    d=.00008+sin(pi*u)*(bow*(.67+.33*cos(15*w+phase))+
                           .000067*sin(25*w+phase+u*5.2)+.000043*sin(u*11-9*w+phase))
                    d+=pitch*sin(tau*u)*(.51+.43*cos(13*w+phase))
                    d+=lift*max(0,min(1,(u-.833)/.134))**2
                    if u>.967: d-=lift*(u-.967)/.033
                    if course:
                        for ix,zc,sz,t in PINCH:
                            if idx==ix and abs(z-zc)<sz*2.8:
                                v=(z-zc)/sz
                                q=(u-.74-t*v)/.104
                                d+=.00064*exp(-q*q-v*v)*sin(pi*u)
                        for ix,zc,sz,height,origin,tilt in RIDGES:
                            if idx==ix and abs(z-zc)<sz*2.8:
                                v=(z-zc)/sz
                                q=(u-origin-tilt*v-.031*sin(v*4))/.194
                                d+=height*1.37*exp(-q*q-v*v)*sin(pi*u)
                        for ix,zc,sz in DIMPLES:
                            if idx==ix:
                                d-=.000443*exp(-((z-zc)/sz)**2-((u-.54)/.30)**2)*sin(pi*u)
                    stain=0.
                    if course:
                        for ix,xc,zc,wc,sz in CURE:
                            if idx==ix and abs(z-zc)<sz*2.:
                                v=(z-zc)/sz
                                q=(u-xc+v*.054+.023*sin(4*v))/wc
                                stain+=exp(-q*q-1.6*v*v)
                        # A rolling line of pressure breaks into patches at
                        # short, imperfectly burnished edges.
                        if u>.814 or u<.094:
                            stain+=.18*max(0.,cos(36*w+phase)+.25*sin(91*w-2*phase))
                        # Small puckers where the film was pressed into the flange.
                        dd=(z-6.849)/.021
                        if -21<=idx<=-15:
                            # A few creases angle across the lap where the
                            # compound collected. Joins remain continuous.
                            drag=.000294*cos(phase+52*w)*sin(13*u+2*phase+31*w)
                            d+=drag*sin(pi*u)*(.57+.43*cos(21*w-phase))
                        d+=.00021*cos(u*16+phase*.69+2.3*dd)*sin(pi*u)*exp(-dd*dd)
                        # Clusters of diagonally pinched film at the last
                        # press. Collapse to zero at the attached edges.
                        if -26<=idx<=22:
                            t=(z-6.82)/.055
                            q=(u-.49-.31*sin(phase)-.2*t-.037*cos(6*t+phase))/.094
                            d+=.00034*exp(-q*q-t*t)*sin(pi*u)
                            d+=.000071*sin(29*u-5.6*t+phase)*sin(pi*u)*exp(-t*t)
                            # Small twist in the longer runs from drawing
                            # the film across a slightly convex substrate.
                            d+=.00016*sin(27*w+phase)*sin(8*u+phase)*sin(pi*u)
                        # Keep the thin roll clear of the surrounding caulk.
                        if z>6.845: d*=max(.21,1.-(z-6.845)*164.)
                    cure.append(stain)
                    oxide.append(tint)
                    grain.append(((a+u*(b-a))*step*(.70 if course else 1.47),w*.224,.106*course))
                    vv.append(skin((a+u*(b-a))*step,z,d))
                    if j<len(zs)-1:
                        ids.append(1 if u>=.966 else 0)
                        finish.append(rough + (.012 if u>.90 or u<.04 else 0.))
                        coverage.append(metal)
        ff,ids,finish,coverage = trim_to_reveals(vv,ff,ids,finish,coverage,holes,course)
        if not course: cure=[edge_polish(v) for v in vv]
        me=remesh(ob,vv,ff,[mat['film'],mat['lap']],ids)
        for key,values in [('finish',finish),('coverage',coverage)]:
            at=me.attributes.new('MIRROR_'+key,'FLOAT','FACE')
            at.data.foreach_set('value',values)
        for channel,data in [('cure',cure),('oxide',oxide)]:
            at=me.attributes.new('MIRROR_'+channel,'FLOAT','POINT')
            at.data.foreach_set('value',data+[0.]*(len(vv)-len(data)))
        at=me.attributes.new('MIRROR_grain','FLOAT_VECTOR','POINT')
        at.data.foreach_set('vector',[v for xyz in grain for v in xyz]+[0.]*((len(vv)-len(grain))*3))
        me.update()


def wrapped_section(k,parent,name,section,mat,count=384,warp=0.):
    """Turn a multi-material section around the cone. Each station specifies
    z, added radius, and the finish of the span arriving there.
    """
    vv=[]
    ff=quad_grid(count,len(section))
    mats=[]
    ids=[]
    for j,(z,h,material) in enumerate(section):
        if j>0:
            if mat[material] not in mats:
                mats.append(mat[material])
            ids.extend([mats.index(mat[material])]*count)
        for i in range(count):
            a=i*tau/count
            if name in ('Folded selvage','Shield perimeter seal'):
                # Follow the hand-crimped edge at both scales. The nearer
                # arc has 1 to 2 mm sections, including the cross folds.
                q=i/count
                a=-.47+(.47+.646)*q/.482 if q<.482 else .646+(q-.482)*(tau-1.116)/.518
            m=warp*(.48*sin(19*a)+.17*sin(97*a+1.)+.19*sin(42*a+3.)+.108*cos(164*a))
            m+=warp*.31*sin(149*a+401*z+sin(a*27))
            # Slight variation of the pressed bead width and crinkled ends.
            v=z+m
            delta=m*.29
            if name=='Shield perimeter seal':
                bead=.000221*cos(12*a)+.00012*sin(28*a+2.)+.000091*sin(183*a+1.)
                if j in (4,5):
                    v+=bead*(-1.17 if j==4 else 1.17)
                    delta+=.000114*sin(131*a+1.3*j)+.42*bead
                    # Shallow tooling depressions in the hand-sealed bead.
                    delta-=.00019*max(0.,sin(16*a+1.6))**8*sin(164*a+1.38*j)
                if j==2 or j==3:
                    delta+=.000097*sin(74*a+j*1.11)
                # At one point the splice in the rubber tapers diagonally
                # across the groove. Its end rises a little over the joint.
                if 1<=j<=6:
                    splice=a+.079+.0026*(j-2)
                    delta+=.00056*exp(-(splice/.0078)**2)
                    v+=.00038*exp(-((splice-.013)/.012)**2)
                if j in (4,5):
                    v+=(-1 if j==4 else 1)*.000137*sin(378*a+.34*sin(47*a))
                    delta+=.00012*sin(307*a+j*1.23)
                if j in (7,8,9):
                    v+=.00017*sin(134*a+.71*j)+.00009*sin(277*a-.92*j)
                    delta+=.000088*cos(193*a-.76*j)
            if name=='Folded selvage':
                delta+=.00019*sin(103*a+.3*j)+.000094*sin(163*a+.61*j)
                delta+=.000098*sin(211*a-.62*j+.53*sin(62*a))
                # Transverse ridges where two thicknesses turn under.
                if 1<=j<=5:
                    n=round(104*a/tau)
                    t=(104*a/tau-joint(104,n,z))
                    lip=(.34,.61,1.,1.,.79)[j-1]
                    delta+=lip*(.00052*exp(-((t-.026*j)/.091)**2)
                             +.00016*sin(492*a-.88*j+.4*sin(75*a)))
                    v+=lip*.00043*exp(-((t+.21)/.085)**2)
            # Hold the width above a fine pressed line on the closest
            # faces even at the deepest depressions in the sealing bead.
            if name=='Shield perimeter seal' and j in (4,5,6,7):
                v=max(v,vv[-count][2]+.00021)
            vv.append(skin(a,min(6.8719,v),h+delta))
    ob=k.mesh(name,vv,ff,None,parent,smooth=True)
    for m in mats:
        ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',ids)
    return ob

def fore_edge(k,cm,mat):
    # Compressed edge of the forward thermal shield. Let the spring lip
    # turn inwards under the fixed collar at r=.518. Keep clear of the
    # sliding probe and the exposed collar face above.
    wrapped_section(k,cm,'Folded selvage',[
        (6.8466,-.0003,None),(6.8471,.00053,'lap'),
        (6.8476,.00106,'return_m'),(6.8485,.00125,'return_m'),
        (6.8531,.00138,'return_m'),(6.8541,.00126,'return_m'),
        (6.855,.00081,'lap'),(6.8551,-.0005,'dark')],mat,576,.00087)
    packing=wrapped_section(k,cm,'Shield perimeter seal',[
        (6.8536,.00015,None),(6.8545,.00103,'black'),
        (6.8557,.00144,'rim'),(6.8585,.00123,'rim'),
        (6.8601,.00183,'dark'),(6.86125,.00196,'brown'),
        (6.862,.0019,'dark'),(6.863,.00175,'satin'),
        (6.8644,.00172,'satin'),(6.8653,.00148,'alu'),
        (6.8667,.00147,'dark'),(6.8691,.00082,'rim'),
        (6.871,-.001,'rim')],mat,528,.00043)
    packing_flash(k,cm,packing,mat)
    for name in ('Forward heatshield seam','Seal'):
        for o in originals(name):
            o.hide_render=True
    # Two folded edges, bottom of break left in shadow.
    wrapped_section(k,cm,'Forward heatshield seam',[
        (6.3218,-.0003,None),(6.3224,.00090,'lap'),
        (6.3230,.00135,'alu'),(6.3268,.0015,'return_m'),
        (6.3298,.0022,'return_m'),(6.3319,.0020,'lap'),
        (6.3324,.0012,'dark'),(6.3335,.0010,'black'),
        (6.3387,.0010,'black'),(6.3400,.0030,'brown'),
        (6.3412,.0036,'dark'),(6.3430,.0031,'alu'),
        (6.3482,.0022,'satin'),(6.3502,.0019,'alu'),
        (6.3511,.00115,'dark'),(6.3564,.0012,'return_m'),
        (6.3580,.0011,'return_m'),(6.3590,-.0006,'lap')],mat,320,.00045)

def packing_flash(k,cm,packing,mat):
    """Four partial, unequal crescents of swept adhesive where a tool
    drew away from the seal. Seat on the crimped surface itself.
    """
    seat=laid_on(packing)
    for i,(a,span,gauge,side,skew) in enumerate((
        (-.206,.021,.00061,1.,.0012),(-.040,.037,.00122,-1.,.0011),
        (.127,.017,.00052,1.,-.00049),(.268,.028,.00088,-1.,.00178))):
        vv=[]
        for j in range(31):
            t=j/30.
            amp=sin(pi*t)**.68
            az=a+(t-.5)*span/radius(6.86)
            z=6.86042+side*(.00018+skew*t+.00017*cos(15*t+i))
            for h in (-1.,-.62,-.24,.41,.78,1.):
                w=(.05+amp)*(1.+.19*sin(16*t+i)+.08*sin(47*t))
                zz=z+h*gauge*.80*w
                p=seat(az,zz)
                r=p+.00048*(1.-h*h)*amp-.000065
                vv.append(skin(az,zz,r))
        k.mesh('Compressed margin',vv,quad_grid(6,31,False),
               mat['brown' if i!=1 else 'packing'],cm,smooth=True)

def overlay(k,cm,name,m,a,z,w,h,lift=.00078,rake=0.,turn=0.,seed=17,lower=None):
    """Die-cut foil patch. Round over the cut edge onto the original metal.
    Width is around the circumference, height is axial.
    """
    dx=min(.00055,w*.089)
    dy=min(.00055,h*.089)
    xx=[0,dx,1.5*dx,.18*w,.38*w,.64*w,.83*w,w-1.5*dx,w-dx,w]
    yy=[0.,dy,1.52*dy,.169*h,.5*h,.806*h,h-1.52*dy,h-dy,h]
    if w>.08:
        xx=[0,dx,1.5*dx]+[w*i/16 for i in range(1,16)]+[w-1.5*dx,w-dx,w]
    rng=Random(seed)
    vv=[]
    for j,v in enumerate(yy):
        t=v/h-.5
        for i,u in enumerate(xx):
            x=u/w-.5
            p=z+h*t+x*rake+.00011*sin(seed+5*x+6*t)
            angle=a+(u-w*.5+turn*t)/radius(z)
            b=0 if i in (0,len(xx)-1) or j in (0,len(yy)-1) else 1
            if not b:
                d=-.00015 if lower is None else lower
            else:
                d=lift+min(lift*.17,.000126)*(sin(x*6+t*5+seed)+.64*sin(x*15+t*12+seed)+.45*rng.random())
                if i in (1,len(xx)-2) or j in (1,len(yy)-2):
                    d-=min(lift*.18,.000145)
            vv.append(skin(angle,p,d))
    return k.mesh(name,vv,quad_grid(len(xx),len(yy),False),m,cm,smooth=True)

def laid_on(obj):
    # Build-time only. A radial feeler seats each subsequent ply against
    # the actual triangular facets of the previous one.
    from mathutils.bvhtree import BVHTree
    me=obj.data
    tree=BVHTree.FromPolygons([v.co for v in me.vertices],[p.vertices[:] for p in me.polygons])
    def sample(a,z):
        p,n,i,d=tree.ray_cast(skin(a,z,.006),(-sin(a),cos(a),0.),.012)
        return .006-d if i is not None else .00021
    return sample

def splice_end(k,cm,mat,seat,a,z,w,h,rake,seed,doubled=False,fine=False,packed=False,press=1.):
    """Sheared end of a run. Compress into the previous film, leave a
    small ridge at one corner where a squeegee pushed across the cut.
    """
    rng=Random(SEED+seed*17+RANDOM_OFFSETS['clippings'])
    e=.00038
    def stations(x,n):
        # Preserve the press radius even where a return is only 5 mm long.
        # Subdivide the interval *between* the two turned edges.
        b=e*2.4/x
        return [0.,e/x,b]+[b+(1.-2*b)*i/n for i in range(1,n)]+[1-b,1-e/x,1.]
    us=stations(w,20 if fine else 9)
    vs=stations(h,(10 if fine else 7) if doubled else (18 if fine else 8))
    vv=[]
    tucked = rng.choice((-1.,1.))
    if doubled or seed==15:
        tucked=-tucked
    tilt = rng.uniform(-.0012,.0014)
    cutback = min(rng.uniform(.0012,.0044),.165*h)
    crease = rng.uniform(.41,.76)
    cutseed = rng.random()
    cusp = .15+.20*cutseed
    for j,v in enumerate(vs):
        for i,u in enumerate(us):
            x=.5+(u-.5)*tucked
            # Blade cuts obliquely at one corner. Bend into the ridge.
            r=max(0.,(x-.78)/.22)*max(0.,1-v/.22)
            p=z+(v-.5)*h+rake*(u-.5)+cutback*r+.000062*sin(seed+9*u+7*v)
            alpha=a+((u-.5)*w+tilt*(v-.5)-tucked*.00168*r+
                     .000079*cos(u*6+v*18+.48*seed))/radius(z)
            initial=d=seat(alpha,p)
            if i==0 or j==0 or i==len(us)-1 or j==len(vs)-1:
                d-=.000054
            else:
                # Two shallow, tapered ripples, no frayed free edge.
                pinch=(x-crease-.32*(v-.5))/.068
                fold=exp(-pinch*pinch-7*(v-.29)**2)
                d+=.000292+.000224*fold+.000075*sin(7*u+12*v+seed)
                d+=.000038*sin(19*u-37*v+seed)+.000036*rng.random()
                # Pinch the return into a diagonal tent near the shear.
                # Both edges stay attached at the narrow dark margins.
                if packed:
                    pin=(v-.28+(.31-x)*(.14+.79*cos(seed*1.35))+.036*cos(12*x+seed))/.104
                    d+=(.00083+.0005*cos(1.214*seed))*exp(-pin*pin-((x-.26)/.23)**2)
                if fine:
                    # A trapped pucker in the turned corner. The press
                    # line peters out over the first few mm of the ply.
                    rr=(x-cusp-.22*v+.022*sin(v*14))
                    d+=.000435*exp(-(rr/.060)**2-((v-.169)/.153)**2)
                    qq=x-.78+.97*v
                    d+=.000262*exp(-((qq-.091)/.082)**2-(v/.22)**2)
                    # A slight twist where the tool released the stock.
                    q=x-.26-cutseed*.59+.36*(v-.68)
                    d+=.000139*exp(-(q/.083)**2-((v-.73)/.23)**2)
                    if j<3:
                        d+=.000091*sin(16*x+seed)+.000041*sin(38*x)
                if min(i,j,len(us)-i-1,len(vs)-j-1)==1:
                    d-=.000078
                d=initial+press*(d-initial)
            vv.append(skin(alpha,p,d))
    name='Doubled return' if doubled else ('Film splice' if seed<len(SPLICES) else 'Lap reinforcement')
    ob=k.mesh(name,vv,quad_grid(len(us),len(vs),False),
              mat['fold' if doubled else 'return_m'],cm,smooth=True)
    return ob

def spring_fold(ob,idx,az):
    """The unsupported ridge between two pressed flats flexes when the
    capture and hard-dock loads enter the adjacent collar. No free edge.
    Displacement is under .22 mm, most apparent in the reflected panel.
    """
    rest=ob.shape_key_add(name='MIRROR_As pressed')
    key=ob.shape_key_add(name='MIRROR_Foil compliance')
    ob.data.shape_keys.name='MIRROR_Return load'
    key.slider_min=-.95
    n=25  # fine doubled return, stations across
    m=len(rest.data)//n
    for i,point in enumerate(key.data):
        r,c=divmod(i,n)
        if min(r,c,m-r-1,n-c-1)<2: continue
        x=(c-2)/(n-5)
        y=(r-2)/(m-5)
        h=.000217*sin(pi*x)*sin(pi*y)*exp(-((x-.48-.29*(y-.5))/.235)**2)
        point.co-=Vector(polar(az,h,0))
    @base.on_shot
    def compression(sid):
        data=ob.data.shape_keys
        data.animation_data_clear()
        key.value=0.
        if sid!='S5': return
        # Two successive reactions to capture, then the much smaller
        # settling movement of the hard stops. Firmer fold to the right.
        for f,t in ((0,0),(35,0),(37,.98),(40,-.49),(43,.25),(46,-.11),
                    (51,0),(178,0),(180,.66),(182,-.30),(185,.09),(188,0),(217,0)):
            key.value=t*(.84 if idx==2 else 1.)
            key.keyframe_insert('value',frame=f+(.42 if idx==2 else 0.))
        data.animation_data.action.name='MIRROR_Collar settling'

def adhesive_edge(k,cm,mat,a,zc,h,seat,seed):
    vv=[]
    for j in range(22):
        v=j/21.
        z=zc+(v-.5)*h
        width=(.00132+.00031*sin(j*.63+seed)+.00011*cos(2*j))*sin(.01+v*3.12)**.63
        for i in range(6):
            u=i/5.
            alpha=a+((u-.5)*width+.000128*sin(8*v+seed))/radius(z)
            d=seat(alpha,z)-.000038+.00056*sin(u*pi)*sin(v*pi)**.34
            vv.append(skin(alpha,z,d))
    k.mesh('Adhesive trace',vv,quad_grid(6,22,False),mat['white'],cm,smooth=True)

def splices(k,cm,mat):
    rng=Random(SEED+RANDOM_OFFSETS['splices'])
    mat['fold']=k.mat('Turned film','D8D6CC',.91,.179,noise=153,bump=.000095)
    upper=laid_on(max(originals('Kapton strips'),key=lambda o:o.data.vertices[0].co.z))
    for i,idx in enumerate((*SPLICES,*SHORT_PLY)):
        tip=i%3!=1 or idx in DOUBLE
        h=rng.uniform(.016,.043)
        z=6.849-h*.5 if tip else 6.357+h*.5
        if idx in SHORT_PLY:
            z,h=SHORT_PLY[idx]
        a,width=course_width(idx,z)
        w=width*rng.uniform(.73,.916)
        if idx in SHORT_PLY:
            # Small edge doublers bridge the pressure ridge on one side.
            a+=(.38 if idx in (-19,4,-7,12,-20) else -.41)*width/radius(z)
            w*=rng.uniform(.29,.61)
        rake=rng.uniform(-.003,.002)
        fine=idx in FINE_ENDS
        item=splice_end(k,cm,mat,upper,a,z,w,h,rake,i,fine=fine,
                        packed=idx in PACKED_ENDS,press=.59 if idx==4 else 1.)
        if idx in DOUBLE:
            fold=splice_end(k,cm,mat,laid_on(item),a,z+.237*h,w*.841,.316*h,rake*.62,302+i,True,fine)
            if idx in (-4,2):
                spring_fold(fold,idx,a)
        if idx in ADHESIVE:
            adhesive_edge(k,cm,mat,a+w*.514/radius(z),z,h*.79,upper,i)
    for j,(az,z,width) in enumerate(SEAL_PATCHES):
        overlay(k,cm,'Seal patch',mat['lap' if j in (0,2,4,7) else 'satin'],radians(az),z,width,
                rng.uniform(.021,.045),.00120,.002,
                .0045 if j==0 else -.00031,64+j)


# Tangent-plane tooling, windows and CM jet seats

def round_outline(shape,radius,steps=4):
    # Fillet lengths measured along the flats. Shape is convex and CCW
    # as viewed from outside in each local aperture frame (x, z).
    result=[]
    for i,(x,z) in enumerate(shape):
        prev=Vector(shape[i-1])
        here=Vector((x,z))
        nxt=Vector(shape[(i+1)%len(shape)])
        v,w=prev-here,nxt-here
        a=here+v.normalized()*min(radius,v.length*.42)
        b=here+w.normalized()*min(radius,w.length*.42)
        for t in range(steps+1):
            f=t/steps
            result.append(tuple((1-f)**2*a+2*f*(1-f)*here+f*f*b))
    return result

def circle(r,n):
    return [(r*cos(j*tau/n),r*sin(j*tau/n)) for j in range(n)]

def rounded_box(w,h,r,steps=4):
    return round_outline([(-w,-h),(w,-h),(w,h),(-w,h)],r,steps)

def trim_to_reveals(vv,ff,ids,rough,metal,holes,course):
    """Trim only the faces which meet the aperture collars. Work in the
    actual tangent frame. Cut line is under the stepped outer skin plate.
    Every fragment retains its original stock and lap finish.
    """
    for support,cut in holes:
        if int(support.location.z>BREAK_Z)!=course:
            continue
        R=max(sqrt(x*x+z*z) for x,z in cut)+.005
        center=support.location
        loc=Vector(center)
        basis=support.rotation_euler.to_matrix().transposed()
        # Small bounding box around the reveal, including peripheral bevels.
        large=.37 if not course else .06
        limit=(R+large)**2
        local={i:basis@(Vector(xyz)-loc) for i,xyz in enumerate(vv)
               if abs(xyz[2]-loc.z)<R+large and
               (xyz[0]-loc.x)**2+(xyz[1]-loc.y)**2+(xyz[2]-loc.z)**2<limit}
        # Positive is inside a cutting half plane.
        planes=[]
        for i,(x,z) in enumerate(cut):
            u,v=cut[i-1]
            planes.append((v-z,x-u,u*z-x*v))
        def dist(i,line):
            a,b,c=line
            return local[i].x*a+local[i].z*b+c
        def split(face,plane):
            plus,minus=[],[]
            j=face[-1]
            d=dist(j,plane)
            for i in face:
                f=dist(i,plane)
                if (d<0)!=(f<0):
                    t=d/(d-f)
                    if t<=1.e-5:
                        h=j
                    elif t>=1-1.e-5:
                        h=i
                    else:
                        h=len(vv)
                        vv.append(tuple(Vector(vv[j]).lerp(Vector(vv[i]),t)))
                        local[h]=local[j].lerp(local[i],t)
                    plus.append(h)
                    minus.append(h)
                (plus if f>=0 else minus).append(i)
                j,d=i,f
            return tuple(dict.fromkeys(plus)),tuple(dict.fromkeys(minus))
        add=[]
        for j,face in enumerate(ff):
            if not face or face[0] not in local or any(i not in local for i in face):
                continue
            if any(all(dist(i,line)<0 for i in face) for line in planes):
                continue
            here=face
            for line in planes:
                here,outside=split(here,line)
                if len(outside)>=3:
                    add.append((j,outside))
                if len(here)<3:
                    break
            ff[j]=None
        for i,f in add:
            ff.append(f)
            ids.append(ids[i])
            rough.append(rough[i])
            metal.append(metal[i])
    if not holes:
        return ff,ids,rough,metal
    return [[a[i] for i,face in enumerate(ff) if face] for a in (ff,ids,rough,metal)]

def bow_at(x,t,z):
    # Depth of the cone under a planar pane or ferrule. y of a point on
    # the tangent plane is zero. Negative height is inboard.
    r=radius(z)-t*S
    d=-C*x*x/(2*r)
    return -C*x*x/(2*r+(C*C-S*S)*d/C)

def reveal(k,name,support,outline,section,mat,closed=False):
    """Sweep profiles from the outer rebate toward the inside.
    Entries are planar scale, height, conformance to shell, finish.
    """
    n=len(outline)
    vv=[]
    idx=[]
    mats=[]
    for i,(scale,d,w,m) in enumerate(section):
        for x,t in outline:
            x*=scale
            t*=scale
            vv.append((x,-d-w*bow_at(x,t,support.location.z),t))
        if i:
            if mat[m] not in mats: mats.append(mat[m])
            idx.extend([mats.index(mat[m])]*n)
    ff=quad_grid(n,len(section))
    if closed:
        ff.append(tuple(range(len(vv)-n,len(vv))))
        idx.append(len(mats)-1 if len(mats)==1 else mats.index(mat[section[-1][-1]]))
    ob=k.mesh(name,vv,ff,None,support,smooth=True)
    for m in mats: ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',idx)
    if closed: ob.data.polygons[-1].use_smooth=False
    return ob

def aperture_materials(k,mat):
    m=k.mat('Heat shield pane','CDDDE0',0,.048)
    bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Transmission Weight'].default_value=.992
    bs.inputs['IOR'].default_value=1.465
    bs.inputs['Coat Weight'].default_value=.36
    bs.inputs['Coat Roughness'].default_value=.056
    bs.inputs['Coat Tint'].default_value=sh._rgba('B9D8EF')
    bs.inputs['Specular Tint'].default_value=sh._rgba('B2CDEA')
    mat.update(glass=m,
        shade=k.mat('Inner pane','0B1825',.43,.094,noise=38),
        shield=k.mat('Pane backing','61594D',.81,.31,noise=131,bump=.000041),
        ferrule=k.mat('Pressure frame','9BAFB8',.57,.39,noise=120,bump=.00006),
        crimp=k.mat('Pane seal','242423',.22,.362,noise=362,bump=.000088),
        lining=k.mat('Indigo spacer','273342',.74,.23,noise=163,bump=.000038),
        washed=k.mat('Wiped flat','BBC0C2',.84,.285,noise=162,bump=.000027),
        gap=k.mat('Shadow felt','0F1112',0,.73,noise=150,bump=.00008),
        copper=k.mat('Phenolic liner','BB846F',.35,.38,noise=73,bump=.000088))
    # The brushed frame is wiped when the outer panes are installed.
    import assets
    before=set(bpy.data.images)
    assets.imperfect(mat['washed'],'acg_surfaceimperfections003',
                      amount=.112,scale_m=.24,seed=WIPE_SEED)
    for image in set(bpy.data.images)-before:
        image.name='MIRROR_Wipe marks'

def lens(ob,outline,mat,top=-.012,bottom=-.022):
    """Re-use the actual shared pane. Separate front and back glass faces."""
    n=len(outline)
    v=[(x*s,-d,z*s) for d,s in ((bottom,1.043),(top-.0012,1.043),(top,1.027)) for x,z in outline]
    f=quad_grid(n,3)
    f.extend([tuple(reversed(range(n))),tuple(range(2*n,3*n))])
    ob.modifiers.clear()
    ob.location=(0.,0.,0.)
    ob.rotation_euler=(0.,0.,0.)
    if ob.data.users>1:
        ob.data=bpy.data.meshes.new(ob.name)
    remesh(ob,v,f,[mat['glass']],smooth=False)
    for i in range(2*n):
        ob.data.polygons[i].use_smooth=True
    ob.hide_render=False

def window(k,ob,style,mat,holes):
    support=ob.parent
    sign=1 if support.location.x>0 else -1
    if style=='hatch':
        shape=circle(sh.CSM_HATCH_WINDOW/2,80)
        limit=1.493
    elif style=='side':
        shape=rounded_box(.165,.165,.033,7)
        limit=1.375
    else:
        shape=round_outline([(-.11,-.128),(-.094,-.165),(.102,-.165),(.102,.153),(.067,.165),(-.11,.006)],.022,4)
        if sign<0: shape=[(-x,t) for x,t in reversed(shape)]
        limit=1.46
    # Cut between the bite of the rim and the outer contact with the cone.
    holes.append((support,[(x*(limit-.075),t*(limit-.075)) for x,t in shape]))
    shoe_shape=[]
    for i,(x,t) in enumerate(shape):
        xx,tt=shape[(i+1)%len(shape)]
        n=1+int(max(abs(xx-x),abs(tt-t))/.042)
        shoe_shape.extend((x+(xx-x)*j/n,t+(tt-t)*j/n) for j in range(n))
    shoe=reveal(k,'Pane shoe',support,shoe_shape,[
        (limit,-.006,1,None),(limit,.0005,1,'black'),
        (limit-.009,.00168,1,'black'), (limit-.032,.0021,1,'black'),
        (limit-.046,.00325,1,'dark'), (limit-.051,.0044,1,'alu'),
        (limit-.069,.0055,.9,'washed'), (limit-.105,.0063,.67,'washed'),
        (1.209,.0085,.2,'washed'),(1.185,.0098,.13,'bright'),
        (1.174,.0098,.1,'bright'),(1.16,.0083,.08,'dark'),
        (1.15,.0075,.06,'black'), (1.109,.0076,.04,'black'),
        (1.105,.0061,.0,'lining'),(1.094,.0050,0.,'lining'),
        (1.037,-.0046,.0,'satin'),(1.026,-.0062,0.,'alu'),
        (1.01,-.0067,0.,'black'), (1.,-.0098,0.,'black'),
        (1.,-.019,0.,'gap')],mat)
    lens(ob,shape,mat,top=-.017,bottom=-.027)
    # Space between the fused silica and pressure glazing. Light is
    # admitted by the outer pane, caught by one machined return and
    # absorbed again by a second, stepped black baffle. Depth is visible
    # as a parallax shift across the hatch in the roll.
    depth={'hatch':.080,'side':.093,'tri':.068}[style]
    reveal(k,'Inner light trap',support,shape,[
        (1.04,-.017,0,None), (1.04,-.0275,0,'gap'),
        (.989,-.0278,0,'black'),(.977,-.029,0,'lining'),
        (.968,-.0304,0,'ferrule'),(.96,-.0364,0,'dark'),
        (.953,-.039,0,'crimp'),(.95,-.041,0,'lining'),
        (.945,-.042,0,'ferrule'),(.922,-.0428,0,'shield'),
        (.911,-.044,0,'satin'),(.907,-.046,0,'lining'),
        (.903,-.049,0,'black'),(.903,-depth+.009,0,'lining'),
        (.88,-depth+.008,0,'ferrule'),(.86,-depth+.007,0,'dark'),
        (.84,-depth+.005,0,'black'),(.83,-depth,0,'shade')],mat,closed=True)
    # Place each fastening against the actual, partly conformed shoe.
    # The flats in a tangent frame are several mm clear of the conical
    # surface at the corners. A single analytic depth can leave gaps.
    from mathutils.bvhtree import BVHTree
    me=shoe.data
    contact=BVHTree.FromPolygons([v.co for v in me.vertices],[p.vertices[:] for p in me.polygons])
    def seat(x,t):
        p,n,i,d=contact.ray_cast((x,-.025,t),(0,1,0),.060)
        return -p.y if p is not None else .005
    glazing_details(k,support,mat,shape,style,sign,seat)
    if style=='hatch':
        hatch_fasteners(k,support,mat,seat)
    else:
        pane_clips(k,support,style,sign,mat,seat)

def glazing_details(k,parent,mat,shape,style,side,seat):
    """The edge of the rubber is trimmed by hand, with the occasional
    projecting tab. Each bead lands between metal and outer pane.
    """
    bead=reveal(k,'Glass bedding',parent,shape,[
        (1.035,-.0073,0,None),(1.013,-.0063,0,'crimp'),
        (1.006,-.006,0,'crimp'),(.993,-.0069,0,'crimp'),
        (.985,-.012,0,'gap'),(.987,-.0173,0,'black')],mat)
    for i,v in enumerate(bead.data.vertices):
        layer,j=divmod(i,len(shape))
        if layer in (2,3,4):
            v.co.x+=.0006*sin(j*19+layer*1.27)
            v.co.z+=.00083*cos(j*14.26+2*side)
            v.co.y+=.00054*sin(j*5.64+layer)
    # The retaining strips are interrupted at existing paired clips.
    if style=='hatch': return
    if style=='side':
        pos=[(-.12,-.206),(-.049,-.206),(.067,-.206),(.129,-.206),
             (-.206,-.105),(-.206,-.013),(-.206,.091),(-.206,.153),
             (.206,.129),(.206,.071),(.206,-.143),(-.028,.206)]
    else:
        pos=[(.131,.11),(.131,-.035),(.131,-.096),(.131,-.163),
             (.077,-.209),(-.074,-.21),(-.14,-.145),(-.141,-.017),
             (-.092,.050),(-.043,.094),(.022,.152)]
    for j,(x,t) in enumerate(pos):
        x*=side
        z=seat(x,t)+.00019
        # Shoulder of a flush fastener has a narrow dark seat where
        # the tool did not polish it. Retain the duller replacement.
        a=.79*j+1.49*side
        k.cyl('Window cup',(x,-z,t),.0074,.0028,mat['crimp'],
              parent,(pi/2,0,0),n=12,r2=.0066)
        k.cyl('Window stud',(x,-z-.0014,t),.0055,.0018,
              mat['dark' if j==6 else 'alu'],parent,(pi/2,a,0),n=10,r2=.0045)
        k.cyl('Window socket',(x,-z-.0023,t),.00259,.00032,mat['gap'],
              parent,(pi/2,a,0),n=6)

def hatch_fasteners(k,parent,mat,seat):
    rng=Random(SEED+RANDOM_OFFSETS['bezel'])
    for i in range(HATCH_BOLTS):
        a=tau*i/HATCH_BOLTS
        x,z=.148*cos(a),.148*sin(a)
        d=seat(x,z)+.00021
        k.cyl('Bezel washer',(x,-d,z),.0088,.0037,mat['dark'],parent,(pi/2,0,0),n=16,r2=.008)
        k.cyl('Bezel bolt',(x,-d-.0021,z),.0068,.0031,mat['bright'],parent,(pi/2,0,0),n=12,r2=.00562)
        k.cyl('Bezel hex',(x,-d-.00367,z),.00298,.0004,mat['black'],parent,(pi/2,rng.random(),0),n=6)

def pane_clips(k,parent,style,side,mat,seat):
    seats=[(-.123,.205,0),(.123,.205,0),(.204,-.045,pi/2)] if style=='side' else [
           (.034,-.215,pi),(.130,.035,pi/2),(-.135,-.071,-pi/2)]
    for x,t,rot in seats[:CLIPS_PER_SIDE]:
        x*=side
        rot*=side
        d=seat(x,t)+.0011
        pair=k.empty('Pane clip',(x,-d,t),(0,rot,0),parent)
        k.box('Retainer',(0,0,0),(.044,.009,.014),mat['dark'],pair,bevel=.0022)
        for s in (-1,1):
            u=s*.012
            k.box('Keeper',(u,-.0038,-.001),(.011,.005,.019),mat['alu'],pair,bevel=.0011)
            k.cyl('Anchor',(u,-.0069,0),.0037,.0023,mat['black'],pair,(pi/2,0,0),n=8,r2=.0032)

def glazing(k,mat,holes):
    for kind in ['Clamp','Bezel bolt']:
        for o in originals(kind): o.hide_render=True
    for kind,style in PANE_STYLES:
        for o in originals(kind):
            if o.data.materials[0].name.endswith('.Coated glass'):
                window(k,o,style,mat,holes)
            else:
                o.hide_render=True

def jet_ports(k,cm,mat,holes):
    for kind in ['Jet ferrule','Jet lip']:
        for ob in originals(kind): ob.hide_render=True
    for ob in originals('CM jet'):
        par=ob.parent
        ob.hide_render=True
        close_pair=par.location.z>6.465
        scale=(.698,.931) if close_pair else (1.,1.)
        upper=par.location.z>6.4 and not close_pair
        if upper: scale=(.893,1.035)
        if par.location.z<4.87: scale=(.996,1.016)
        holes.append((par,[(x*scale[0],z*scale[1]) for x,z in circle(.054,16)]))
        # Shallow ceramic return, lip and divergent throat.
        reveal(k,'CM jet mouth',par,[(x*scale[0],z*scale[1]) for x,z in circle(1.,40)],[
            (.073,-.003,1,None),(.072,.001,1,'dark'),
            (.070,.002,1,'satin'),(.067,.0023,.8,'dark'),
            (.065,.0025,.8,'brown'),(.061,.0036,.6,'dark' if upper else 'copper'),
            (.051,.0040,.3,'dark' if upper else 'copper'),(.048,.0031,0,'brown'),
            (.046,.0025,0.,'dark' if upper else 'bright'),(.045,.001,0,'brown'),
            (.044,-.002,0,'dark'),(.026,-.023,0.,'gap'),
            (.019,-.035,0,'gap'),(.018,-.051,0,'gap')],mat,closed=True)
    # The back pair share a common rim. The forward bores are independent.
    follow_skin(k,cm,mat,'Double heat dam',rounded_box(.108,.074,.068),[
        (1.1,-.001,None),(1.09,.0014,'lap'),(1.06,.0023,'dark'),
        (1.022,.0025,'brown'),(1.,.0015,'dark'),(.98,-.0002,'dark')],6.468,pi)

# Side hatch, access plates and the unlit floodlight

def develop(x,t,z0=sh.CSM_HATCH_Z,a0=0.,height=0.):
    z=z0+t*C
    a=a0+x/radius(z)
    return skin(a,z,height),(-sh.CSM_HATCH_ANGLE,0,a)

def deck(k,cm,name,x,t,z0=sh.CSM_HATCH_Z,a0=0.):
    return k.empty(name,*develop(x,t,z0,a0),cm)

def follow_skin(k,cm,mat,name,boundary,profile,z0=sh.CSM_HATCH_Z,a0=0.):
    # Make the beginning and end of each cut flush to the cone. Densify
    # only the long sides where a flat chord would cross the shell.
    points=[]
    for i,(x,t) in enumerate(boundary):
        u,v=boundary[(i+1)%len(boundary)]
        n=1+int(max(abs(u-x),abs(v-t))/.024)
        points.extend((x+(u-x)*j/n,t+(v-t)*j/n) for j in range(n))
    n=len(points)
    ff=quad_grid(n,len(profile))
    vv=[]
    ids=[]
    mats=[]
    for j,(scale,d,m) in enumerate(profile):
        vv.extend(develop(x*scale,t*scale,z0,a0,d)[0] for x,t in points)
        if j:
            if mat[m] not in mats: mats.append(mat[m])
            ids.extend([mats.index(mat[m])]*n)
    ob=k.mesh(name,vv,ff,None,cm,smooth=True)
    for m in mats: ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',ids)
    return ob

def screw(k,par,mat,x,t,d,size=.0058,bright=True):
    k.cyl('Flush head',(x,-d,t),size,.0026,mat['alu' if bright else 'dark'],
          par,(pi/2,0,0),n=10,r2=size*.788)
    k.cyl('Drive',(x,-d-.00126,t),size*.362,.00035,mat['black' if bright else 'satin'],
          par,(pi/2,23*x-13*t,0),n=6)

def hatch_frame(k,cm,mat):
    for ob in originals('Hatch rebate'): ob.hide_render=True
    boundary=round_outline(HATCH_SHAPE,.036,4)
    # Both the ablator cut and the rolled inboard edge have rubber visible.
    follow_skin(k,cm,mat,'Hatch outer gasket',boundary,[
        (1.065,-.0013,None),(1.063,.00168,'lap'),(1.059,.0024,'return_m'),
        (1.031,.00275,'return_m'),(1.027,.0043,'satin'),(1.021,.0047,'bright'),
        (1.016,.0046,'dark'),(1.008,.0038,'black'),(.984,.0038,'black'),
        (.981,-.001,'black')])
    follow_skin(k,cm,mat,'Hatch inner gasket',boundary,[
        (.991,.001,None),(.988,.0064,'black'),(.986,.0076,'satin'),
        (.981,.0079,'bright'),(.975,.0077,'alu'),(.953,.0067,'washed'),
        (.946,.0041,'dark'),(.930,.0025,'return_m'),(.925,-.0006,'lap')])
    rng=Random(SEED+RANDOM_OFFSETS['hatch'])
    sites=[]
    for s in (-1,1):
        for i in range(9):
            t=-.425+i*.088
            x=s*(.486-(t+.454)*.079/.761)
            sites.append((x,t))
        for i in range(4): sites.append((s*(i+.5)*.094,.351))
        for i in range(5): sites.append((s*(i+.5)*.093,-.505))
    for j,(x,t) in enumerate(sites):
        p,r=develop(.963*x,.963*t,height=.00757)
        k.cyl('Hatch swage',p,.0052,.0026,
              mat['dark' if rng.random()<.74 else 'bright'],cm,
              (r[0]+pi/2,0,r[2]),n=8,r2=.0042)
    # Hinges and small anchor pads sit on the long lower edge.
    for x in HATCH_HINGES:
        edge=deck(k,cm,'Hatch hinge',x,-.502)
        k.box('Hinge leaf',(0,-.007,.003),(.112,.009,.063),mat['satin'],edge,bevel=.0037)
        k.cyl('Hinge pin',(0,-.013,.002),.007,.126,mat['dark'],edge,(0,pi/2,0),n=14)
        for s in (-1,1):
            k.cyl('Hinge lace',(s*.035,-.014,.002),.009,.024,mat['alu'],edge,(0,pi/2,0),n=14)
            screw(k,edge,mat,s*.041,.024,.012,.0046,False)

def latch_packs(k,cm,mat):
    for kind in ('Latch','Latch strike'):
        for ob in originals(kind): ob.hide_render=True
    mat['rub']=k.mat('Latch witness','B9B7AA',.92,.199,noise=103,bump=.00005)
    for i,(x,t) in enumerate(LATCH_CENTRES):
        base_plate=deck(k,cm,'Hatch latch',x,t)
        s=1 if x>0 else -1
        w=.057 if i<2 else .063
        h=.049 if i<2 else .046
        reveal(k,'Latch recess',base_plate,rounded_box(w,h,.012,4),[
            (1.24,-.002,1.,None),(1.22,.002,1.,'dark'),(1.15,.0035,.9,'washed'),
            (1.05,.0045,.65,'satin'),(1.,.0048,.5,'bright'),
            (.94,.0048,.4,'black'),(.92,.0019,.5,'black')],mat,closed=True)
        k.box('Latch anvil',(s*.004,-.00296,0),(.086,.0058,.065),
              mat['dark'],base_plate,bevel=.0022)
        if i in RUBBED:
            k.box('Rubbed flat',(0,-.0055,-.004),(.110,.003,.076),
                  mat['rub'],base_plate,bevel=.0013)
        k.box('Toggle body',(.008*s,-.010,0),(.071,.012,.069),
              mat['alu' if i==1 else 'white'],base_plate,bevel=.0048)
        k.box('Toggle seat',(-.004*s,-.015,.001),(.042,.005,.055),
              mat['dark'],base_plate,bevel=.0023)
        k.box('Dog',(-.012*s,-.019,.003),(.046,.008,.037),
              mat['satin' if i==2 else 'alu'],base_plate,bevel=.0038)
        k.cyl('Dog pin',(-.026*s,-.019,.003),.006,.053,mat['dark'],base_plate,n=12)
        for j in (-1,1):
            screw(k,base_plate,mat,.031*s,.023*j,.0162,.0047,False)

def outside_handle(k,cm,mat):
    for ob in originals('Door handle'): ob.hide_render=True
    mat['strike']=k.mat('Release lever','C9974A',.65,.278,noise=95,bump=.000049)
    lever=deck(k,cm,'Emergency lever',.008,-.251)
    tray=rounded_box(.169,.052,.024,5)
    reveal(k,'Lever well',lever,tray,[
        (1.07,-.005,1.,None),(1.064,.001,1.,'dark'),(1.046,.003,.7,'alu'),
        (1.016,.0047,.35,'satin'),(.975,.0056,.1,'bright'),(.92,.0051,.04,'dark'),
        (.903,.002,0,'black')],mat,closed=True)
    for s in (-1,1):
        x=.132*s
        k.box('Lever bracket',(x,-.011,0),(.045,.024,.06),mat['satin'],lever,bevel=.0056)
        k.cyl('Pin',(x,-.02,.003),.013,.068,mat['alu'],lever,n=16)
        screw(k,lever,mat,x,-.001,.033,.009,False)
    k.box('Grip',(-.006,-.027,0),(.26,.022,.038),mat['strike'],lever,bevel=.0075)
    k.box('Safety catch',(.107,-.029,.001),(.038,.028,.05),mat['white'],lever,bevel=.004)
    k.box('Roll tab',(.087,-.04,.001),(.018,.009,.034),mat['bright'],lever,bevel=.0028)
    for x in (-.104,-.081):
        screw(k,lever,mat,x,-.002,.038,.0046,False)

def access_panels(k,cm,mat):
    for name in ('Flush access','Seal tape'):
        for ob in originals(name): ob.hide_render=True
    for s in (-1,1):
        for j,deg in enumerate(ACCESS_AZ):
            a=s*radians(deg)
            w,h=((.155,.143),(.151,.16),(.148,.163))[j]
            z=5.04
            follow_skin(k,cm,mat,'Access plate joint',rounded_box(w,h,.016,3),[
                (1.09,-.0008,None),(1.08,.0015,'lap'),(1.053,.0024,'satin'),
                (1.029,.0026,'dark'),(1.004,.0019,'black'),(.99,.0029,'black'),
                (.969,.0048,'alu'),(.921,.0048,'lap'),(.913,.0031,'return_m'),
                (.907,.0022,'dark'),(.884,-.001,'dark')],z,a)
            for q in (-1,1):
                post=deck(k,cm,'Quarter turn',q*w*.71,h*.939,z,a)
                screw(k,post,mat,0.,0.,.00445,.0101,False)
                p,r=develop(w*.931*q,-.099,z,a,.0046)
                k.cyl('Keeper head',p,.005,.003,mat['bright'],cm,
                      (r[0]+pi/2,0,r[2]),n=8,r2=.0037)
            tab=deck(k,cm,'Release tab',.013,-h*.941,z,a)
            k.box('Reinforcement',(0,-.0047,0),(.073,.008,.027),mat['satin'],tab,bevel=.0023)
            k.cyl('Lockbar',(0,-.009,0),.0063,.068,mat['alu'],tab,(0,pi/2,0),n=12)

def floodlight(k,cm,mat):
    # Retain the deployed rod datum and profile. No live lamp.
    par=base.part('CSM.EVA light')
    ob=base.part('CSM.Shoe')
    ob.hide_render=True
    seat=deck(k,cm,'EVA bracket',0.,0.,5.185,EVA_ANGLE)
    reveal(k,'Mast heel',seat,rounded_box(.074,.093,.021),[
        (1.02,-.004,1,None),(1.,.004,1,'black'),(.96,.005,1,'dark'),
        (.86,.007,.45,'alu'),(.71,.008,0.,'satin')],mat,closed=True)
    k.box('Socket',(0,-.024,.005),(.073,.043,.115),mat['dark'],seat,bevel=.010)
    k.cyl('Pivot',(0,-.036,0),.024,.103,mat['alu'],seat,(0,pi/2,0),n=20)
    for s in (-1,1):
        k.box('Cheek',(s*.043,-.027,0),(.013,.054,.069),mat['satin'],seat,bevel=.006)
        for t in (-.065,.065):
            screw(k,seat,mat,s*.049,t,.007,.0058)
    end=Vector((0,-1.132,.733))
    for t,span,r,m in MAST_BANDS:
        k.rod('Ferrule',(t-span*.5)*end,(t+span*.5)*end,r,mat[m],par,n=16,r2=r*.94)
    a=Vector((0,-1.141,.775))
    d=(a-end).normalized()
    k.rod('Shade ring',a-d*.002,a+d*.002,.0316,mat['dark'],par,n=24)
    k.rod('Floodlight glass',a+d*.002,a+d*.00238,.027,mat['shade'],par,n=24)

# Forward and aft shield fittings

def crescent(k,par,finish,d,r,start,span,width,label,slope=0.,n=21):
    # A narrow, burnished arc from a washer or a dragged tool. Taper
    # both ends. Radius and polish vary gradually along the stroke.
    vv=[]
    for j in range(n):
        t=j/(n-1)
        a=start+span*t
        f=sin(pi*t)**.6
        rr=r+slope*(t-.5)+.07*width*sin(15*t+start)
        for u in (-1.,0.,1.):
            R=rr+width*u*(.025+.46*f*(1+.19*cos(21*t+span)))
            vv.append((R*cos(a),-d-(.000093*f if u==0 else -.000034),R*sin(a)))
    return k.mesh(label,vv,quad_grid(3,n,False),finish,par,smooth=True)

def sealed_edge(k,cm,mat):
    """Low meniscus squeezed out under the mounting saddle. The
    aluminium edge buries the inner half, leaving the seal in compression.
    """
    outline=round_outline(rounded_box(.133,.047,.03,5),.002,1)
    points=[]
    for j,p in enumerate(outline):
        q=outline[(j+1)%len(outline)]
        n=1+int(Vector((q[0]-p[0],q[1]-p[1])).length/.006)
        points.extend((p[0]+(q[0]-p[0])*i/n,p[1]+(q[1]-p[1])*i/n) for i in range(n))
    vv=[]
    for row,(scale,h) in enumerate([(1.083,-.001),(1.072,.00039),(1.052,.00085),
                                      (1.035,.00106),(1.018,.0005),(1.006,-.0002)]):
        for j,(x,t) in enumerate(points):
            r=scale+.008*cos(j*.71)+.004*sin(j*1.59+.5*row)
            hh=h+.00023*cos(1.68*j+row*.72)+.00012*cos(.54*j)
            vv.append(develop(x*(1.024+.67*(r-1.024)),t*r,6.407,0.,hh)[0])
    k.mesh('Saddle caulk',vv,quad_grid(len(points),6),mat['packing'],cm,smooth=True)

def slotted_head(k,cap,mat,s):
    """Blind plug with a real screwdriver recess between bevelled lands."""
    part=k.empty('Blind plug',(0.,0.,0.),(0.,.263 if s>0 else -.813,0.),cap)
    reveal(k,'Plug seat lands',cap,circle(1,46),[
        (.0208,.00163,0,None),(.02045,.00186,0,'dark'),(.0193,.00199,0,'alu'),
        (.0184,.00197,0,'washed'),(.0176,.00182,0,'key'),(.0147,.00184,0,'key'),
        (.0141,.00178,0,'black'),(.014,.0015,0,'gap')],mat)
    # The lower screw was turned back slightly farther against its washer.
    crescent(k,cap,mat['bright'],.00196,.01899,.62 if s>0 else 3.97,1.04+.41*s,
             .00092,'Tool sweep',.00048)
    crescent(k,part,mat['dark'],.00382,.0104,.21 if s>0 else 4.02,1.41,
             .00049,'Driver witness',-.00079)
    crescent(k,part,mat['bright'],.00382,.00981,.51 if s>0 else 4.48,.87,
             .00051,'Driver witness',-.00043)
    k.cyl('Plug bed',(0,-.00167,0),.0146,.00154,mat['key'],part,
          (pi/2,0,0),n=32,r2=.0140)
    arc=[(.0137*cos(.10+j*(pi-.20)/18), .0137*sin(.10+j*(pi-.20)/18)) for j in range(19)]
    for sign in (-1,1):
        # Slots cut both halves, bright face broken by a dark floor.
        vv=[]
        for d,sc in ((.00232,1.),(.00336,.985),(.00382,.924)):
            for j,(x,z) in enumerate(arc):
                # The tool marked the driving edge. Keep a planar face,
                # just roll over one end of the slot a fraction further.
                tool=(.00038 if s*sign>0 else .00024) if j==0 and sc<.94 else 0.
                vv.append((sign*(x*sc-.63*tool),-d,
                           sign*(z*sc+.00013*(1-sc)+tool)))
        ff=quad_grid(19,3)
        ff.append(tuple(range(38,57)))
        ob=k.mesh('Plug crown',vv,ff,mat['washed' if s>0 else 'alloy'],part,smooth=True)
        ob.data.materials.append(mat['alu'])
        ob.data.materials.append(mat['dark'])
        for f in ob.data.polygons:
            if f.index in (18,37):
                f.use_smooth=False
                f.material_index=2
            elif f.index>=19 and f.index<38: f.material_index=1
        ob.data.polygons[-1].use_smooth=False

def cap_packing(cap,side):
    # Compressed silicone has a slightly different squeeze on each side
    # of a clamp. Only the caulk below the two screws and its edge move.
    me=cap.data
    for i,v in enumerate(me.vertices):
        j,l=divmod(i,56)
        if j not in (1,2,3,4,5):
            continue
        a=l*tau/56
        weight=(0.,.32,.8,1.,.49,.22)[j]
        pressure=cos(2*(a-side*.588))
        w=weight*(.00047*cos(3*a+side*2.4)+.00022*sin(6*a+side*j*.17)
                 +.00019*cos(17*a+side)-.00028*pressure)
        v.co.x+=w*cos(a)
        v.co.z+=w*sin(a)
        v.co.y+=weight*(.00024*pressure-.000108*sin(7*a+side*j*.6)
                        +.000071*cos(19*a+1.3*j))
    me.update()

def shield_lugs(k,cm,mat):
    """Small double flush fitting and the two wrap-around recesses visible
    just forward of the shield split in AS11-37-5444. The plate relief and
    the keepers inside them are reconstructions, not operable components.
    """
    mat['sealant']=seal_material(k,'Cured silicone','9E8173',.47,.386,172,.000142,.55)
    mat['resin']=seal_material(k,'Pressed silicone','82685B',.42,.431,183,.000187,.68)
    mat['alloy']=k.mat('Heat resistant alloy','887B74',.81,.32,noise=188,bump=.000035)
    mat['key']=k.mat('Latch recess','3C4142',.73,.34,noise=164,bump=.00004)
    at=deck(k,cm,'Pair on shield',0,0,6.407,0.)
    follow_skin(k,cm,mat,'Formed saddle',rounded_box(.133,.047,.031,6),[
        (1.04,-.0008,None),(1.022,.00102,'dark'),(1.,.0014,'lap'),
        (.986,.00176,'satin'),(.95,.0019,'return_m'),
        (.916,.00181,'dark'),(.864,.0012,'lap'),(.834,-.0005,'return_m')],6.407)
    sealed_edge(k,cm,mat)
    overlay(k,cm,'Bedding',mat['lap'],0.,6.407,.22,.061,.00083,.0004,.0002,16)
    for s in (-1,1):
        cap=deck(k,cm,'Plug',s*.082,0.,6.407)
        resin='sealant' if s>0 else 'resin'
        cup=reveal(k,'Flush cap',cap,circle(.0355,56),[
            (1.009,-.0004,1,None),(.997,.0016,1,'alloy'),
            (.969,.0023,1,resin),(.773,.0026,.87,resin),
            (.748,.00238,.8,'alloy'),(.74,.0023,.69,'dark'),
            (.65,.002,.55,'satin'),(.631,.0017,.29,'alloy'),
            (.55,.0017,0,'alloy'),(.53,.00182,0,'alloy')],mat,closed=True)
        cap_packing(cup,s)
        # Slight mould flash at the outside, with a rubbed annulus on
        # the inner shoulder and one interruption by the smaller screw.
        crescent(k,cap,mat['packing'],.00230,.03355,1.22*s,1.02,.0016,
                 'Silicone flash',.00162)
        crescent(k,cap,mat['washed'],.00221,.0242,-.37*s,1.91,.00088,
                 'Ferrule wear',.00043)
        slotted_head(k,cap,mat,s)
        for x in (-1,1):
            screw(k,cap,mat,x*.024,.016*s*x,.00267,.0033,s<0)
        p=deck(k,cm,'Shield fitting',0,0,6.451,radians(s*42.8))
        reveal(k,'Pocket plate',p,rounded_box(.083,.069,.014),[
            (1.051,-.001,1.,None),(1.029,.00155,1.,'dark'),
            (1.,.0024,1.,'return_m'),(.965,.003,1.,'lap'),
            (.931,.00335,.95,'alu'),(.894,.00383,.85,'washed'),
            (.85,.00411,.8,'dark'),(.84,.0039,.69,'dark'),
            (.799,.0025,.25,'alloy')],mat,closed=True)
        closure=k.empty('Pocket',(s*.031,-.0036,0),(0.,0.,0.),p)
        reveal(k,'Retainer edge',closure,rounded_box(.025,.036,.006),[
            (1.05,-.0012,0.,None),(1.03,.0009,0.,'dark'),
            (.91,.0023,0.,'alu'),(.87,.0033,0.,'satin'),
            (.745,.0028,0.,'dark'),(.689,.00125,0.,'key')],mat,closed=True)
        k.cyl('Trunnion',(0.,-.003,0.),.0054,.034,mat['satin'],closure,(0,pi/2,0),n=12)
        u=-s*.032
        k.cyl('Plug seat',(u,-.00346,0),.0225,.0053,mat['sealant'],p,(pi/2,0,0),n=36,r2=.020)
        k.cyl('Plug body',(u,-.0064,0),.015,.0016,mat['key'],p,(pi/2,0,0),n=28)
        k.cyl('Socket',(u,-.0079,0),.009,.00188,mat['brown'],p,(pi/2,.4*s,0),n=6)
        for q in (-1,1):
            screw(k,p,mat,q*.061,.049,.0026,.0046)
            screw(k,p,mat,q*.060,-.051,.00297,.004,False)
    # The small key between the pair is set lower than their outer lips.
    k.box('Tie',(0,-.0019,0),(.043,.004,.038),mat['lap'],at,bevel=.002)
    for z in (-.012,.012):
        screw(k,at,mat,0,z,.004,.0041,z<0)
    # Return of a narrow folded tab captive under the central tie.
    k.box('Tie fold',(.016,-.0033,-.001),(.0085,.0024,.033),mat['dark'],at,bevel=.001)
    k.cyl('Tie return',(.018,-.0044,-.001),.00167,.031,mat['alu'],at,n=14)
    # Tiny compression flats where the spanner stopped.
    for s in (-1,1):
        k.box('Tool flat',(-.0146,-.00398,s*.0056),(.009,.00048,.0025),
              mat['washed'],at,rot=(0,s*.23,0),bevel=.00018)

def inspection_covers(k,cm,mat):
    mat['cover']=k.mat('Inspection cover','464C4B',.74,.391,noise=79,bump=.00006)
    for s in (-1,1):
        az=radians(s*29)
        overlay(k,cm,'Inspection cover',mat['cover'],az,5.04,.278,.221,
                .00378,.0004,.0005,34+s)
        for z,h,fill in ((4.961,.009,'dark'),(4.988,.004,'lap'),
                         (5.126,.025,'satin'),(5.149,.007,'black')):
            overlay(k,cm,'Hinge strip',mat[fill],az,z,.269,h,.0054,
                    .0002,-.0002,83+s,lower=.0027)
        for q in (-1,1):
            bg=deck(k,cm,'Cover clip',.102*q,.092,5.04,az)
            k.box('Finger lift',(0,-.007,-.005),(.029,.009,.048),mat['key'],
                  bg,bevel=.0034)
            screw(k,bg,mat,0,.007,.0114,.0048)
        # Foil cuts around the access panel immediately behind the lamp.
        angle=radians(s*49)
        overlay(k,cm,'Access liner',mat['dark'],angle,4.958,.255,.102,
                .00102,.00047,.0006,130+s)
        overlay(k,cm,'Access seam',mat['black'],angle,4.992,.223,.0055,
                .00141,.00021,.0001,121+s,lower=.00048)
        for x in (-.091,.087):
            seat=deck(k,cm,'Access stop',x,-.093,5.04,angle)
            screw(k,seat,mat,0.,0.,.00237,.0084,True)
        overlay(k,cm,'Film repair',mat['return_m'],angle,5.074,.261,.115,
                .00124,.00087,.0003,68+s)
        overlay(k,cm,'Film fillet',mat['lap'],angle,5.015,.256,.008,
                .00115,-.00068,.0002,54+s)
        for x in (-.113,.113):
            tab=deck(k,cm,'Service tag seat',x,.049,5.04,angle)
            k.box('Tab',(0,-.0036,-.001),(.018,.006,.044),mat['dark'],tab,bevel=.0025)
            screw(k,tab,mat,0,.011,.0069,.005,True)

def shoulder(mats):
    # Radius through the 33-degree blend. A slight return meets the seam
    # already supplied at 4.592, hidden inside the forward SM fairing.
    ob=base.part('CSM.Rounded shoulder')
    n=2*RUNS[0]
    profile=[(1.952,4.580),(1.960,4.594)]
    for i in range(11):
        theta=sh.CSM_HATCH_ANGLE*i/10
        profile.append((1.920+.190*(cos(theta)-C), SHOULDER_Z+.190*(sin(theta)-S)))
    vv=[]
    for r,z in profile:
        for i in range(n):
            a=i*tau/n
            vv.append(polar(a,r+.00010+.00013*sin(56*a)+.000095*cos(24*a+78*z),z))
    ff=quad_grid(n,len(profile))
    me=remesh(ob,vv,ff,[mats['film']])
    for key,amount,spread in [('finish',.131,.008),('coverage',.956,.0022)]:
        data=me.attributes.new('MIRROR_'+key,'FLOAT','FACE')
        data.data.foreach_set('value',[amount+spread*sin((i%n//2)*8.72) for i in range(len(ff))])
    me.update()


def lower_heatshield(k,cm,mat):
    # Small reinforcement and closure pads between the after two bores
    # and the bottom hinge, following the group at 6 o'clock in LOOK 12.
    for x,t,w,h,finish in ((-.112,.024,.051,.172,'return_m'),
                            (-.022,.011,.111,.133,'lap'),
                            (.074,.012,.065,.148,'return_m'),
                            (.11,.04,.013,.087,'satin')):
        overlay(k,cm,'Reinforcement pad',mat[finish],x/radius(5.116),
                5.116+t,w,h,.000974,.0014,.00079,round(1741*x))
    pos=deck(k,cm,'Lower closure',-.017,0,5.127)
    reveal(k,'Closure plate',pos,rounded_box(.041,.05,.008,4),[
        (1.,-.0005,1.,None),(.982,.00157,.98,'dark'),
        (.944,.0023,.84,'satin'),(.887,.00264,.62,'alu'),
        (.843,.00239,.37,'dark'),(.72,.0021,0.,'lap')],mat,closed=True)
    k.cyl('Coin lock',(0,-.0032,0.),.023,.0038,mat['dark'],pos,(pi/2,0,0),n=24,r2=.021)
    k.cyl('Hub',(0,-.005,0.),.012,.0028,mat['satin'],pos,(pi/2,.22,0),n=8,r2=.0102)
    for s in (-1,1):
        screw(k,pos,mat,s*.023,s*.032,.00311,.0057,True)
    # Each lower pair has an oval seat cut into the ablator. The faint
    # radial witness impressions are in the seal, not burns.
    for ob in originals('CM jet'):
        port=ob.parent
        if port.location.z>5: continue
        side=1 if port.location.x>0 else -1
        if port.location.z>4.87:
            ring=[(.09*x,.078*t) for x,t in circle(1.,48)]
        else:
            ring=[(.078*x,.080*t) for x,t in circle(1.,48)]
        reveal(k,'Jet backing',port,ring,[
            (1.1,-.002,1,None),(1.084,.00115,1,'dark'),
            (1.037,.00161,1,'return_m'),(1.008,.00154,1,'lap'),
            (1.,.00123,1,'satin'),(.921,.00132,1,'dark'),(.79,.00063,1,'dark')],mat)
        for a0 in (.41,2.53,4.81):
            phi=side*a0 + port.location.z*.11
            x=.0558*cos(phi)
            t=.0558*sin(phi)
            k.cyl('Mould impression',(x,-.00360,t),.00322,.00086,mat['brown'],port,(pi/2,0,0),n=10)
    # The last short lengths of transverse tape bridge the access-panel
    # corners. At one edge two short strokes replace a single long strip.
    for az,z,h,w in FILLET_POSITIONS:
        overlay(k,cm,'Fillet',mat['return_m'],radians(az),z,w,h,.000771,
                -.0012,.0033,int(az*137))


def build():
    """Complete the existing CM with its original attachment points intact."""
    k=sh._Kit('MIRROR_CM')
    k.collection=base.collection('MIRROR')
    cm=base.part('CSM.CM')
    mat=palette(k)
    holes=[]
    aperture_materials(k,mat)
    glazing(k,mat,holes)
    jet_ports(k,cm,mat,holes)
    tapes(mat,holes)
    fore_edge(k,cm,mat)
    splices(k,cm,mat)
    hatch_frame(k,cm,mat)
    latch_packs(k,cm,mat)
    outside_handle(k,cm,mat)
    access_panels(k,cm,mat)
    floodlight(k,cm,mat)
    shoulder(mat)
    shield_lugs(k,cm,mat)
    inspection_covers(k,cm,mat)
    lower_heatshield(k,cm,mat)
