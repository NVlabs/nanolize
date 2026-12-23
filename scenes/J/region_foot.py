"""North leg, Tranquility Base. All distances in metres.

Build around the shared Right pad joint, primary and probe pivot.
The sole and lower four rings are contact datums. Local keys are
authored in J frames and offset by base.setup_shot on every cut.
The +Y half of the dish faces the engine. The camera sees -Y.
"""
import bpy
import math
from math import sin, cos, pi, tau, radians
from mathutils import Vector, Euler
from random import Random
import base as B
import shared

SEED = 110720
RIBS = 8
R = B.PAD_DIAM / 2
L = (Vector(B.LEG_TOP) - Vector(B.JOINT)).length
CUFF_END = .65
TIP = B.PROBE_LENGTH
BOOM_R = B.PROBE_OD/2
LOAD = B.PADS
ORIGIN = (0.,0.,0.)


# Travel in J frames, tie positions down the boom in metres.
BOW_KNOTS=(.246,.395,.694,.882,1.19,1.475)
FOLD_STEPS=(255,270,279,285,290,295,300,305,308,310,312,313,314,315,316,317,319,323,328,333)
LATTICE_STATIONS=105
STEM_SIDES=28
STEM_RINGS=175

# Axial position, width, bias across a diameter, angular position of tape end.
BANDS=((.188,.028,.005,-2.30), (.402,.017,-.009,-2.68), (.639,.027,.005,-2.19))
N_CUFF = 192
N_PLEATS = 22
N_TUCKS = 44

# Arc length is non-uniform. Stations 0-7 run up the outside, turning
# over a rolled bead and down the shallow inside of the dish at 8-20.
STATIONS=((.339,-.089),(.368,-.081),(.404,-.0655),(.431,-.0475),
          (.452,-.025),(.461,-.001),(.465,.018),(.472,.038),
          (.468,.056),(.463,.065),(.457,.072),(.444,.076),
          (.427,.073),(.405,.061),(.376,.052),(.34,.041),
          (.301,.028),(.257,.019),(.199,.009),(.141,.004),(.109,-.007))
N_DISH=648      # subdivide the exact 216-sided contact edge in thirds
PROFILE_STEPS=4
N_FOLDS=53
N_DARTS=122
LAPS=(22,137,240,352,457,563)
TAB_ANGLES=(21,79,135,214,241,305,352,386,456,536,563,628)
# Four flattened folds and four unequal indentations in the toe.
FLAT_ARCS=(-2.74,-1.75,-.83,1.14)
SCALLOP_ARCS=((-2.97,.106,.0087),(-2.43,.164,.0075),(-1.68,.128,.0056),(-1.39,.099,.0065))
# Valleys in the loose skirt just above the load surface. The shoulder
# opposite each valley takes up the surplus, along a bias in the wrap.
PINCHES=((-3.08,.061, .026,.0073),(-2.92,.036,-.029,.0054),
         (-2.70,.089,-.034,.0085),(-2.62,.041, .011,.0043),
         (-2.42,.057, .045,.0091),(-2.32,.068,-.009,.0051),
         (-2.09,.056,-.025,.0058),(-1.69,.058,-.032,.0045),
         (-1.52,.048, .022,.0062),(-1.37,.079, .055,.0052))
CORNER_FOLDS=((-2.54,.078),(-1.02,-.056))
BAD_LAPS = (2,3)
NICKEL_TAB = 1
SHIELD_STUDS = (134,288)
# The sole and the four rings below the turned margin must not move.
# Each smear centre is (angle, station, half-width in radians, extent
# towards the lip, skew). Coordinates from the measured pressure edge.
DUST_MARKS=((-3.025,3.06,.122,.88,.063),
            (-2.639,2.72,.102,.75,.088),
            (-2.384,2.98,.109,.99,-.056))

# Hardware dimensions for the two rubbed arcs, in the shaft frame.
RUB_ARCS = ((-3.02,-2.13,.1351),(-1.98,-.38,.1345))
SIDES = (-1,1)
HEMS, TABS, TAPE_ENDS = len(LAPS), len(TAB_ANGLES), len(BANDS)
CHEEKS, TIES, SCUFFS = len(SIDES), len(BOW_KNOTS), len(RUB_ARCS)
FLATS, SCALLOPS = len(FLAT_ARCS), len(SCALLOP_ARCS)
BIAS_FOLDS, SMEARS = len(CORNER_FOLDS), len(DUST_MARKS)
# The three ferrules and eight bolts are existing LM geometry.


class Kit(shared._Kit):
    def _name(self, name):
        return self.prefix + '_' + name


def first(parent, label):
    return next(o for o in parent.children if o.name.startswith('LM_Core.' + label))


def hide(original):
    """Preserve the shared hardware in place behind the replacement part."""
    original.hide_render = True
    original.hide_viewport = True


def set_mat(o, m):
    """A private material override on one instance of the shared mesh."""
    slot = o.material_slots[0]
    slot.link = 'OBJECT'
    slot.material = m


def radial(a, r, z):
    return (r*cos(a),r*sin(a),z)


def sat(v):
    return max(0.,min(1.,v))


def ramp(lo, hi, x):
    t=sat((x-lo)/(hi-lo))
    return t*t*(3-2*t)


def grid(k, label, rings, material, parent, smooth=True, closed=True, caps=False):
    n=len(rings[0])
    end=n*(len(rings)-1)
    faces=[]
    for i in range(0,end,n):
        for j in range(n if closed else n-1):
            a,b=i+j,i+(j+1)%n
            faces.append((a,b,b+n,a+n))
    if caps:
        faces.extend([tuple(reversed(range(n))),tuple(range(end,end+n))])
    return k.mesh(label,[pt for row in rings for pt in row],faces,material,parent,smooth)


def turn(k,label,profile,mat,parent,n=64,smooth=True,caps=False):
    rings=[[radial(tau*i/n,r,z) for i in range(n)] for r,z in profile]
    return grid(k,label,rings,mat,parent,smooth,True,caps)


def key(o,path,keys):
    for j,v in keys:
        setattr(o,path,v)
        o.keyframe_insert(data_path=path,frame=j)
    B.on_J(o)


def materials(k):
    # Keep the same aluminised film as the other legs. On the stretched
    # areas more of the relief comes from the actual bends of the sheet.
    def sheet(name,grade,depth=1,rough=None):
        m=shared.kapton('FOOT_Film',grade)
        m.name='FOOT_'+name
        for n in m.node_tree.nodes:
            if n.type=='BUMP':
                n.inputs['Distance'].default_value *= depth
            if n.type=='MAP_RANGE' and rough:
                n.inputs[3].default_value=rough-.09
                n.inputs[4].default_value=rough+.09
        return m
    k.gold=sheet('Bright MLI','thin',.56,.20)
    k.flank=sheet('Turned skirt','thin',.235,.207)
    k.taut=sheet('Axial tension','thin',.238,.186)
    k.taut.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=shared._rgba('F2C670')
    # Film cues remain attached to the shaft. Draw out the fine creases
    # between the bindings rather than repeating the dish crinkle here.
    node=k.taut.node_tree
    tex=next(n for n in node.nodes if n.type=='TEX_COORD')
    source=tex.outputs['Object']
    targets=[e.to_socket for e in source.links]
    scale=node.nodes.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(1.28,1.28,.61)
    scale.location=(-1080,-90)
    tex.location=(-1300,-90)
    for sock in targets:node.links.new(scale.outputs[0],sock)
    node.links.new(source,scale.inputs[0])
    k.copper=sheet('Stove side','5mil',.27,.245)
    k.amber=sheet('Doubled film','2mil',.31,.223)
    k.dark=sheet('Engine shield','black',.49)
    k.nickel=sheet('Shield facing','nickel',.32,.246)
    k.tape=k.mat('Amber splice','DD9140',.81,.26,noise=145,bump=.00021)
    k.alloy=k.mat('Dural satin',shared.DURAL,.74,.345,noise=170,bump=.000032)
    k.bright=k.mat('Turned edges','E3E4E2',.92,.188,noise=265,bump=.000013)
    k.steel=k.mat('Bearing','B8BFC1',.91,.267,noise=115,bump=.000029)
    k.shade=k.mat('Oxidised seat','474747',.7,.36,noise=140,bump=.000028)
    k.line=k.mat('Loom jacket','544638',.34,.48,noise=143,bump=.00014)
    k.bind=k.mat('Glass lashing','79573E',.46,.44,noise=148,bump=.00027)
    k.leadfilm=sheet('Boom overwrap','5mil',.209,.295)
    k.leadfilm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=shared._rgba('AC653D')
    k.tin=sheet('Cable restraint','nickel',.15,.323)
    k.strip=sheet('Chafe strip','2mil',.205,.39)
    strip=k.strip.node_tree.nodes['Principled BSDF']
    strip.inputs['Base Color'].default_value=shared._rgba('9E8768')
    strip.inputs['Metallic'].default_value=.8
    k.heel=sheet('Shoe cap','2mil',.28,.296)
    k.basefilm=sheet('Under tray','thin',.37,.257)
    lower_skin(k.basefilm)
    k.lap=sheet('Lap faces','thin',.16,.217)
    k.lap.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=shared._rgba('E6AB5B')
    k.edge=sheet('Lip underfold','2mil',.28,.252)
    k.adhesive=sheet('Lap adhesive','2mil',.105,.264)
    k.adhesive.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=shared._rgba('CD8443')
    k.darktie=k.mat('Waxed lacing','463128',.31,.45,noise=200,bump=.00022)


def lower_skin(mat):
    """The inspected underside in 6574 and 6576 has a nickel half,
    a gold half, and a dark strip in line with the sensor. Continue the
    double skin over the contact gauge with a 24 mm sealed centre join.
    The thickness of the overlapping films is below our contact tolerance."""
    nd=mat.node_tree.nodes
    link=mat.node_tree.links.new
    tc=next(n for n in nd if n.type=='TEX_COORD')
    split=nd.new('ShaderNodeSeparateXYZ')
    split.location=(-725,746)
    link(tc.outputs['Object'],split.inputs[0])
    n=nd.new('ShaderNodeMapRange')
    n.location=(-510,712)
    n.inputs[1].default_value=-.32
    n.inputs[2].default_value=.32
    link(split.outputs['Y'],n.inputs[0])
    ramp=nd.new('ShaderNodeValToRGB')
    ramp.location=(-302,727)
    ramp.color_ramp.interpolation='LINEAR'
    ramp.color_ramp.elements[0].color=shared._rgba('E4AF61')
    ramp.color_ramp.elements[1].color=shared._rgba('DED9C9')
    for stop,colour in ((.464,'E3B366'),(.466,'EAAB55'),(.481,'CF8444'),
                      (.482,'554739'),(.518,'655949'),(.519,'CAA45A'),
                      (.528,'C3A576'),(.532,'C9C5BC')):
        ramp.color_ramp.elements.new(stop).color=shared._rgba(colour)
    link(n.outputs[0],ramp.inputs[0])
    link(ramp.outputs['Color'],nd['Principled BSDF'].inputs['Base Color'])


def lock_ring(k,ring):
    """A split just behind the forward keeper. Low lock screws into the
    flats under the lip with a safety tie bridging the two ears."""
    for i in range(8):
        angle=tau*i/8+(pi/40 if i!=5 else -pi/40)
        normal=(0,pi/2,angle)
        # Countersunk individual screws. No paint on the bearing.
        k.cyl('Lock screw seat',radial(angle,.101,.00745),.0066,.0024,
              k.shade,ring,normal,n=22,bevel=.00054)
        k.cyl('Lock screw',radial(angle,.103,.00745),.00435,.0031,
              k.bright,ring,normal,n=6,bevel=.00062)
        k.cyl('Broached socket',radial(angle,.1046,.00745),.00181,.00026,
              k.shade,ring,normal,n=6)
    angle=-2.224
    k.box('Parting slit',radial(angle,.1007,.009),(.0027,.0023,.031),
          k.shade,ring,(0,0,angle),bevel=.0003)
    for sign in SIDES:
        a=angle+sign*.061
        k.box('Split lug',radial(a,.10265,.0098),(.010,.0078,.032),
              k.alloy,ring,(0,0,a),bevel=.0011)
        k.cyl('Lug nut',radial(a,.108,.016),.00356,.0031,
              k.steel,ring,(0,pi/2,a),n=6,bevel=.00057)
    # Fold the safety wire around both drilled nuts. One leg runs a
    # little high and doubles back into its crimp beside the split.
    loop=[]
    for i in range(42):
        a=tau*i/42
        d=.0605*(1. if cos(a)>0 else -1.)+.034*cos(a)
        loop.append(radial(angle+d,.1086+.00036*sin(3*a),.016+.00371*sin(a)+.00061*cos(a)))
    k.tube('Lock loop',loop,.00067,k.bright,ring,cyclic=True)
    k.rod('Tie splice',loop[9],loop[13],.00118,k.shade,ring,n=10)


def keeper(k,ring,poses,index):
    """Upper end tucked into the fixed shaft ferrule. Lower swage tips
    with the casting. Bake the slight take-up in between as mesh keys."""
    a=(index+.5)*tau/RIBS
    axis=(Vector(B.LEG_TOP)-Vector(B.JOINT)).normalized()
    side=Vector((0,axis.z,-axis.y))
    X=Vector((1,0,0))
    start=Vector(radial(a,.1058,.0248))
    end=cos(a)*.082*X+side*(sin(a)*.082)+axis*.157-ring.location
    k.ball('Lock eye',start,.0052,k.steel,ring,n=14)
    k.cyl('Eye seat',radial(a,.109,.0248),.0033,.0051,k.bright,ring,(0,pi/2,a),n=10,bevel=.00063)
    k.cyl('Eye centre',radial(a,.11165,.0248),.00164,.00051,k.shade,ring,(0,pi/2,a),n=10)
    lateral=Vector((-sin(a),cos(a),0))
    outward=Vector((cos(a),sin(a),0))
    def path(rot,extra):
        b=Euler(rot).to_matrix().transposed()@end
        def pt(t):
            point=start.lerp(b,t)
            point+=outward*(.0057+.00035*extra)*sin(pi*t)
            point+=lateral*((.0034 if index==5 else -.0012)+.0018*extra)*sin(pi*t)**2
            return point
        rows=[]
        # Swage under the toe, two squeezed lands and a nickel sleeve at
        # the other end. Use the same frame for every section of cable.
        profile=[(0,.0032),(.078,.0032),(.086,.0026),(.10,.0026),
                 (.105,.00295),(.151,.00294),(.161,.0026),(.163,.00143)]
        profile+=[(.166+i*.026,.00142) for i in range(24)]
        profile+=[(.781,.00142),(.792,.00292),(.846,.0031),(.86,.0026),
                  (.871,.00261),(.879,.00314),(.962,.00315),(.983,.0038),(1,.0038)]
        for t,r in profile:
            A=pt(t)
            n=(pt(t+.006)-pt(t-.006)).normalized()
            u=n.cross(lateral).normalized()
            v=n.cross(u)
            rows.append([A+u*(r*cos(tau*j/12))+v*(r*sin(tau*j/12)) for j in range(12)])
        return rows
    wire=grid(k,'Keeper',path(ORIGIN,0.),k.steel,ring)
    for m in (k.bright,k.shade,k.alloy):
        wire.data.materials.append(m)
    for face in wire.data.polygons:
        r=face.index//12
        face.material_index=1 if r in (0,4,5,33,37) else 2 if r in (2,34,35) else 3 if 7<=r<=31 else 0
    wire.shape_key_add(name='FOOT_Extended')
    wire.data.shape_keys.name='FOOT_Retainer travel'
    for i,(j,rot) in enumerate(poses[1:],1):
        sk=wire.shape_key_add(name='FOOT_Seated %d'%j,from_mix=False)
        pts=path(rot,(0.,1.,.25,.64,.58)[i])
        for pt,p in zip(sk.data,(p for row in pts for p in row)):
            pt.co=p
        for t,value in ((poses[i-1][0],0.),(j,1.)):
            sk.value=value
            sk.keyframe_insert('value',frame=t)
        if i+1<len(poses):
            sk.value=0.
            sk.keyframe_insert('value',frame=poses[i+1][0])
    B.on_J(wire.data.shape_keys)


def crown(k,joint,ring,poses):
    # Low, faceted, flanged retainer. The eight gussets bridge from the
    # fixed shoe to short wear pads on the retaining collar. Separate the
    # inboard sealing lip from the bright turned arc with a thin split.
    hide(first(joint,'Socket seal'))
    profile=[(.093,-.014),(.097,-.014),(.1005,-.009),(.101,.019),
             (.1018,.020),(.1018,.024),(.1003,.0255),(.096,.0255),
             (.094,.0247),(.093,.023),(.092,.013),(.091,.010)]
    o=turn(k,'Split retainer',profile,k.alloy,ring,n=40,smooth=False)
    o.data.materials.append(k.steel)
    for p in o.data.polygons:
        if p.index//40 in (2,3,6):p.material_index=1
    k._bevel(o,.00055)
    turn(k,'Oil-free wiper',[(.085,.024),(.089,.024),(.089,.0255),(.087,.0262),(.085,.025)],
             k.shade,ring,n=72)
    turn(k,'Dry seal',[(.09,.004),(.094,.006),(.093,.023),
         (.09,.024),(.086,.023),(.086,.022),(.089,.006)],k.shade,ring)
    turn(k,'Retaining wire',[(.10095,.0125),(.102,.013),(.102,.014),
         (.101,.0148)],k.bright,ring,n=80)
    for j in range(RIBS):
        a=(j+.5)*tau/RIBS
        profile=[(.098,.006),(.099,.028),(.104,.028),
                 (.109,.021),(.121,-.009),(.107,-.016)]
        ribs=[[(x*cos(a)-y*sin(a),x*sin(a)+y*cos(a),z)
                for x,z in profile] for y in (-.0051,.0051)]
        g=grid(k,'Gusset crown',ribs,k.alloy,ring,False,caps=True)
        k._bevel(g,.0014)
        # Slightly proud cross pins handle angular travel at the seat.
        k.cyl('Gusset pin',radial(a,.1105,.016),.003,.0031,k.steel,ring,
                 (0,pi/2,a),n=12,bevel=.00045)
    lock_ring(k,ring)
    for index in (5,6):
        keeper(k,ring,poses,index)


def ball_finish(k,ball):
    import bmesh
    # Reduce the chord error of the wide-shot ball (~0.8 mm). Work on
    # a private copy to keep the other legs' linked meshes independent.
    ball.data=ball.data.copy()
    ball.data.name='FOOT_Honed ball'
    bm=bmesh.new()
    bm.from_mesh(ball.data)
    radius=max(v.co.length for v in bm.verts)
    bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=2,use_grid_fill=True)
    for v in bm.verts:v.co=v.co.normalized()*radius
    bm.to_mesh(ball.data)
    bm.free()
    ball.data.update()
    m=k.mat('Honed steel','C7CBC9',.86,.27,noise=37,bump=.000035)
    nd=m.node_tree.nodes
    for n in nd:
        if n.type=='MAP_RANGE':
            n.inputs[3].default_value=.202
            n.inputs[4].default_value=.336
        if n.type=='TEX_NOISE':noise=n
        if n.type=='TEX_COORD':coords=n
    turn=nd.new('ShaderNodeVectorMath')
    turn.operation='MULTIPLY'
    turn.inputs[1].default_value=(1.56,1.56,11.3)
    turn.location=(-874,-218)
    m.node_tree.links.new(coords.outputs['Object'],turn.inputs[0])
    m.node_tree.links.new(turn.outputs[0],noise.inputs['Vector'])
    # Broad old witness along the line swept by the retaining ring
    # during deployment. Short arcs burnished in its upper margin.
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    h=nodes.new('ShaderNodeSeparateXYZ')
    h.location=(-835,392)
    link(coords.outputs['Object'],h.inputs[0])
    pos=nodes.new('ShaderNodeMapRange')
    pos.location=(-609,484)
    link(h.outputs[2],pos.inputs[0])
    pos.inputs[1].default_value=.023
    pos.inputs[2].default_value=.050
    scuff=nodes.new('ShaderNodeValToRGB')
    scuff.location=(-378,648)
    scuff.color_ramp.elements[0].color=(.12,.12,.12,1.)
    scuff.color_ramp.elements[1].color=(0.,0.,0.,1.)
    for stop,value in ((.16,.071),(.226,.11),(.26,.043),(.305,.072),
                       (.332,.047),(.385,.0),(.465,.052),(.49,.014),(.54,.0)):
        scuff.color_ramp.elements.new(stop).color=(value,value,value,1)
    link(pos.outputs[0],scuff.inputs[0])
    polish=nodes.new('ShaderNodeMath')
    polish.location=(-244,359)
    polish.operation='ADD'
    rough=nodes['Principled BSDF'].inputs['Roughness']
    link(rough.links[0].from_socket,polish.inputs[0])
    link(scuff.outputs[0],polish.inputs[1])
    link(polish.outputs[0],rough)
    set_mat(ball,m)


def seat(k, joint, primary):
    # Flight geometry has a ball centre 56 mm up on the dish datum.
    ball=first(joint,'Pad ball')
    ball_finish(k,ball)
    shaft=first(primary,'Pad shaft')
    # Reduce the bearing neck inside the globe so its inclined heel
    # clears the stationary ribs on the inner side of the joint.
    shaft.data=shaft.data.copy()
    shaft.data.name='FOOT_Ball neck'
    for pt in shaft.data.vertices:
        pt.co.x*=.618
        pt.co.y*=.618
    shaft.data.update()
    set_mat(shaft,k.steel)
    g=k.empty('Bearing axis',(0,0,-L),parent=primary)
    land=turn(k,'Bare shaft land',[(.041,.112),(.048,.118),(.061,.125),
            (.073,.132),(.076,.134),(.076,.137),(.074,.138),
            (.074,.141),(.077,.142),(.077,.166),(.08,.169),(.08,.178)],k.alloy,g,n=88)
    land.data.materials.append(k.shade)
    for p in land.data.polygons[6*88:7*88]:
        p.material_index=1
    for a,b,h in RUB_ARCS:
        arc=[]
        for dh,r in ((-.0001,.07568),(0,.07626),(.0011,.07624),(.0013,.07575)):
            arc.append([radial(a+(b-a)*t/41, r,
                           h+dh+.00025*sin(t*.12)+.00013*cos(t*1.38)) for t in range(42)])
        grid(k,'Witness arc',arc,k.bright,g,closed=False)
    ring=k.empty('Self aligning retainer',ball.location,parent=joint)
    poses=[(LOAD,ORIGIN),
        (LOAD+3,(radians(-1.7),radians(.46),0)),
        (LOAD+8,(radians(-.93),radians(-.16),0)),
        (LOAD+14,(radians(-.66),radians(.08),0)),
        (LOAD+20,(radians(-.73),0,0))]
    key(ring,'rotation_euler',poses)
    # Lower lip nests in the common cast base. Keep the steel ball free.
    crown(k,joint,ring,poses)
    for o in list(joint.children):
        if o.name.startswith('LM_Core.Socket rib'):
            set_mat(o,k.alloy)
        elif o.name.startswith('LM_Core.Pad bolt'):
            k._bevel(o,.00065)
            set_mat(o,k.bright)
            x,y,z=o.location
            k.cyl('Lock washer',(x,y,.020),.011,.003,k.shade,joint,n=16,bevel=.0005)
    return g


# ----------------------- contact sensor -----------------------

def fork(k, joint, pivot):
    # Pin through the X axis. The cheek roots disappear into a folded seal.
    hub=k.empty('Fork centre',B.PROBE_HINGE,parent=joint)
    hide(first(joint,'Probe hinge'))
    k.box('Pivot shoe',(0,0,.012),(.142,.067,.014),k.shade,hub,(.21,0,0),bevel=.004)
    for side in SIDES:
        profile=[(-.034,.036),(-.021,-.009),(-.012,-.019),(.008,-.02),
                 (.022,-.013),(.033,.022),(.025,.035)]
        ring=[[(x*side,y,z) for y,z in profile] for x in (.024,.038)]
        if side<0:ring.reverse()
        che=grid(k,'Hinge cheek',ring,k.alloy,hub,False,caps=True)
        k._bevel(che,.0017)
        k.cyl('Pin lock',(side*.043,0,0),.012,.011,k.steel,hub,(0,pi/2,0),n=6,bevel=.001)
        k.cyl('Fork countersink',(side*.058,.012,.002),.0075,.008,k.alloy,hub,n=8,bevel=.0007)
    k.cyl('Hinge pin',ORIGIN,.009,.103,k.bright,hub,(0,pi/2,0),n=24,bevel=.0008)
    k.cyl('Trunnion',ORIGIN,.019,.047,k.shade,pivot,(0,pi/2,0),n=28,bevel=.001)
    # A doubled wrap around the rectangular lock housing. Two short
    # pressings down each flank explain the change to the round shank.
    set_mat(first(pivot,'Probe collar'),k.heel)
    for side in SIDES:
        k.box('Fold on housing',(side*.0168,-.006,-.142),(.0026,.017,.137),
            k.shade,pivot,(.029,0,0),bevel=.0011)
        k.box('Jacket keeper',(side*.0174,.007,-.191),(.0027,.018,.023),
            k.tin,pivot,(-.084,.02,0),bevel=.001)
        for t in (.087,.177):
            k.cyl('Seat dimple',(side*.0182,-.006,-t),.0029,.0011,k.steel,pivot,
                  (0,pi/2,0),n=10,bevel=.0004)
    k._bevel(first(pivot,'Lock plate'),.0008)
    for side in SIDES:
        k.cyl('Plate rivet',(side*.012,-.0243,-.127),.0028,.0018,k.alloy,pivot,(pi/2,0,0),n=12,bevel=.00035)


def silt(mat,attr,keys,speckle=455.):
    """A thin, patchy transfer to metal. Timing and amount are separate.
    The threshold is anchored in the unbent film, never in world space."""
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    def add(kind,x,y):
        n=nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    att=add('Attribute',-809,-1256)
    att.attribute_name=attr
    tex=next(n for n in nodes if n.type=='TEX_COORD')
    grain=add('TexNoise',-767,-1535)
    grain.inputs['Scale'].default_value=speckle
    grain.inputs['Detail'].default_value=2.5
    grain.inputs['Roughness'].default_value=.64
    link(tex.outputs['Object'],grain.inputs[0])
    # Dark angular returns through the rubbed film, pinholes of gold.
    stipple=add('MapRange',-545,-1476)
    stipple.inputs[1].default_value=.32
    stipple.inputs[2].default_value=.68
    stipple.inputs[3].default_value=.07
    stipple.inputs[4].default_value=1.42
    link(grain.outputs[0],stipple.inputs[0])
    mask=add('Math',-297,-1240)
    mask.operation='MULTIPLY'
    link(att.outputs['Fac'],mask.inputs[0])
    link(stipple.outputs[0],mask.inputs[1])
    fade=add('Math',-63,-1223)
    fade.operation='MULTIPLY'
    fade.use_clamp=True
    link(mask.outputs[0],fade.inputs[0])
    for j,v in keys:
        fade.inputs[1].default_value=v
        fade.inputs[1].keyframe_insert('default_value',frame=j)
    B.on_J(mat.node_tree)
    powder=add('BsdfDiffuse',241,-1180)
    powder.inputs[0].default_value=shared._rgba(shared.MARE)
    powder.inputs['Roughness'].default_value=.89
    mix=add('MixShader',771,141)
    out=nodes.get('Material Output')
    out.location=(1034,141)
    link(fade.outputs[0],mix.inputs[0])
    link(out.inputs[0].links[0].from_socket,mix.inputs[1])
    link(powder.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs[0])


def boom(k,pivot):
    # Subdivide lengthways where the crush travels. Same axis and OD.
    hide(first(pivot,'Probe stem'))
    rows=[]
    for j in range(STEM_RINGS):
        t=1.567-j*(1.52/(STEM_RINGS-1))
        ring=[]
        for i in range(STEM_SIDES):
            a=tau*i/STEM_SIDES
            dr=.00028*cos(7*a+15*t)+.00031*cos(4*a-3*t)+.00013*sin(42*t+a*3)
            ring.append(radial(a,BOOM_R+dr,-t))
        rows.append(ring)
    tube=grid(k,'Contact tube',rows,k.leadfilm,pivot)
    # Soil packs against the underside of the collapsing tube. Keep a
    # narrow, intermittently bright seam along the side facing the leg.
    dust=[]
    for row in rows:
        for x,y,z in row:
            a=math.atan2(y,x)
            t=-z
            d=.67+.16*cos(5*a+14*t)+.16*cos(48*t-a+.72*sin(91*t))
            band=ramp(-.82,.57,y/BOOM_R+.19*sin(31*t+3*a))
            dust.append((.09+1.13*band)*d*(.40+.70*ramp(.42,1.36,t)))
    attr=tube.data.attributes.new('FOOT_Skated','FLOAT','POINT')
    attr.data.foreach_set('value',dust)
    silt(k.leadfilm,attr.name,[(271,0.),(295,.054),(302,.24),(309,.51),
             (314,.72),(319,1.15),(328,1.23)])
    # The thin metal jacket overlaps along a shallow longitudinal seam.
    # Change the colour only on its narrow folded return.
    tube.data.materials.append(k.amber)
    tube.data.polygons.foreach_set('material_index',
        [int((10 if j>94 else 11)==i) for j in range(STEM_RINGS-1)
         for i in range(STEM_SIDES)])
    # The upper side of the shank is doubled where the dish bears down
    # on it. Its pale face turns the copper reflection through amber.
    # One edge runs under the waxed tie beside the sensing lead.
    wrap=[]
    for j in range(86,106):
        row=[]
        u=(j-86)/19.
        for i in range(17,27):
            v=(i-17)/9.
            x,y,z=rows[j][i]
            thickness=.00068+.00018*sin(j+3*i)+.00013*cos(2*j+.6*i)
            if i in (17,26) or j in (86,105):thickness=-.00045
            r=1+thickness/BOOM_R
            row.append((x*r,y*r,z+.0029*(v-.5)+.0012*sin(4*v+3*u)))
        wrap.append(row)
    shield=grid(k,'Abrasion fold',wrap,k.strip,pivot,closed=False)
    shield.data.materials.append(k.edge)
    for p in shield.data.polygons:
        if p.index%9 in (0,8) or p.index//9 in (0,1):p.material_index=1
    # Retain the collar and the lock plate, give the long flats enough
    # intermediate samples for the fold under the foot.
    for o in (first(pivot,'Probe collar'),first(pivot,'Lock plate')):
        mod=o.modifiers.new('FOOT_Collar divisions','SUBSURF')
        mod.subdivision_type='SIMPLE'
        mod.levels=mod.render_levels=2
        o.modifiers.move(len(o.modifiers)-1,0)
    for o in list(pivot.children):
        if not o.name.startswith('LM_Core.Probe ferrule'):continue
        t=-o.location.z
        set_mat(o,k.steel)
        k._bevel(o,.0012)
        for offset in (-.015,.015):
            k.cyl('Ferrule bead',(0,0,-t+offset),.0217,.0025,k.bright,pivot,n=24,bevel=.00045)
        # Overlapped crimp and a small retainer at each tube section.
        k.box('Sleeve lock',(-.018,-.010,-t),(.012,.0034,.028),k.alloy,pivot,
              (0,0,-.92),bevel=.0007)
        k.cyl('Swage line',(0,0,-t+.004),.02117,.0016,k.shade,pivot,n=24)
        k.cyl('Staking',(-.019,-.0125,-t),.0032,.004,k.bright,pivot,(1.57,0,-.92),n=12,bevel=.0003)


def sensing_lead(k,pivot):
    # Six points of lashing. A little extra slack at the last free span.
    rng=Random(SEED+3)
    knots=(.118,)+BOW_KNOTS+(1.521,)
    lead=[(-.017,-.009,-.105)]
    for i,t in enumerate(knots):
        if i:
            prev=knots[i-1]
            bow=(.0024,.0046,.0051,.0024,.004,.0076,.0027)[i-1]
            for u in range(1,16):
                a=u/16
                d=bow*sin(pi*a)
                z=prev+a*(t-prev)
                # Let the jacket climb over the sleeve and disappear
                # into the crimp. The rest stays very close to the tube.
                d=max(d,.00483*ramp(.046,.023,min(abs(z-.59),abs(z-1.43))))
                r=.0179+d
                phi=-2.72+.063*sin(z*21)+(.103+.095*cos(5*i))*sin(pi*a)+.031*sin(35*z)*sin(pi*a)
                lead.append(radial(phi,r,-z))
        lead.append(radial(-2.72+.063*sin(t*21),.0179,-t))
        if i==0 or i==len(knots)-1:continue
        # A strip makes one uneven turn with its end doubled back over
        # the harness, pulled to a ridge just where it crosses the loom.
        w=(.0123,.0073,.0177,.0068,.0104,.0083)[i-1]
        yaw=(.154,-.069,.114,-.232,-.127,.06)[i-1]
        phi=-2.72+.063*sin(21*t)
        wraps=[]
        for e,dr in ((-.5,-.0011),(-.5,.0006),(-.38,.0011),
                     (.28,.001),(.50,.00072),(.50,-.0011)):
            row=[]
            for j in range(39):
                a=phi-.58+(tau+.79)*j/38
                r=.0168+dr+.0027*fillet(delta(a,phi)/.64)+.00031*sin(7*a+i)
                r+=.00096*ramp(34,38,j)
                h=.017*yaw*sin(a+.81)+.00045*cos(3*a)+.0018*(j/38-.5)
                row.append(radial(a,r,-t+h+w*e))
            wraps.append(row)
        tie=grid(k,'Lead tie',wraps,(k.bind,k.darktie,k.amber,k.tin,k.bind,k.darktie)[i-1],
                 pivot,closed=False)
        tie.data.materials.append(k.heel if i!=4 else k.shade)
        for p in tie.data.polygons:
            if p.index%38>=34:p.material_index=1
        if i in (2,5):
            k.cyl('Tuck under',(0,0,-t-w*.87),.01786,.0047,k.darktie,pivot,
                (-.046,yaw*.88,rng.uniform(0,1)),n=24,bevel=.00045)
        k.box('Lacing knot',radial(phi,.0196,-t+.017*yaw*sin(phi+.81)),
              (.0067,.0039,w+.0016),k.bind,pivot,(yaw,0,phi+pi/2),bevel=.0011)
    lead.extend([(-.017,-.009,-1.537),(-.014,-.006,-1.557)])
    k.tube('Reed harness',lead,.00148,k.line,pivot)


def shoe_material(k):
    """Transfer along the drawn shoe as the head skates. It rubs first on
    the exposed end, then along the +Y rail as the sensor folds under."""
    m=k.mat('Sensor skid','838481',.80,.331,noise=148,bump=.000075)
    tree=m.node_tree
    nodes=tree.nodes
    link=tree.links.new

    def add(kind,x,y):
        n=nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    c=next(n for n in nodes if n.type=='TEX_COORD')
    coords=add('SeparateXYZ',-837,-484)
    link(c.outputs['Generated'],coords.inputs[0])
    # The side near the narrow skids receives the most fines. Break the
    # margin of this stripe at roughly the same scale as grains in PRESS.
    grit=add('TexNoise',-829,-758)
    link(c.outputs['Object'],grit.inputs['Vector'])
    grit.inputs['Scale'].default_value=530.
    grit.inputs['Detail'].default_value=3.2
    line=add('Math',-550,-503)
    line.operation='MULTIPLY_ADD'
    link(coords.outputs[1],line.inputs[0])
    line.inputs[1].default_value=.77
    link(grit.outputs[0],line.inputs[2])
    fade=add('MapRange',-317,-510)
    fade.inputs[1].default_value=.813
    fade.inputs[2].default_value=1.24
    link(line.outputs[0],fade.inputs[0])
    strength=add('Math',-89,-520)
    strength.operation='MULTIPLY'
    link(fade.outputs[0],strength.inputs[0])
    for j,value in ((B.BLUE,0.),(B.BLUE+6,.16),(B.BLUE+33,.41),
               (LOAD-13,.52),(LOAD+8,.85),(LOAD+17,.92)):
        strength.inputs[1].default_value=value
        strength.inputs[1].keyframe_insert('default_value',frame=j)
    B.on_J(tree)
    dust=add('BsdfDiffuse',224,-436)
    dust.inputs[0].default_value=shared._rgba(shared.MARE)
    dust.inputs['Roughness'].default_value=.89
    mix=add('MixShader',507,48)
    out=nodes.get('Material Output')
    out.location=(728,48)
    link(strength.outputs[0],mix.inputs[0])
    link(nodes['Principled BSDF'].outputs[0],mix.inputs[1])
    link(dust.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs[0])
    return m


def reed_head(k,pivot):
    # Twin sealed cartridges in a drawn rectangular channel. The shoe is
    # the contact plane at -1.700 m. Folded end corners turn under it.
    hide(first(pivot,'Reed switches'))
    skid=shoe_material(k)
    k.box('Sensor shoe',(0,.014,-TIP+.086),(.044,.017,.17),skid,pivot,bevel=.003)
    k.box('Switch tray',(0,.005,-TIP+.089),(.046,.013,.167),k.shade,pivot,bevel=.003)
    for side in SIDES:
        k.cyl('Redundant switch',(.0102*side,-.005,-TIP+.064),.0102,.126,k.steel,pivot,n=16,bevel=.0013)
        k.box('Skid rail',(side*.0208,.009,-TIP+.092),(.005,.014,.157),skid,pivot,bevel=.0013)
    k.box('Contact face',(0,0,-TIP+.0066),(.043,.041,.011),skid,pivot,bevel=.003)
    # Two turned lips, witness dimples and the slightly proud live face.
    k.box('Pressure cap',(0,-.0045,-TIP+.00192),(.034,.022,.0022),skid,pivot,bevel=.00085)
    for side in SIDES:
        k.cyl('Witness recess',(side*.013,.010,-TIP+.00124),.00286,.0016,k.shade,pivot,n=12)
        k.cyl('Tip fastener',(side*.013,.010,-TIP+.00068),.00168,.00108,k.steel,pivot,n=6)
        k.box('Bearing strip',(side*.018,.002,-TIP+.00295),(.0035,.026,.0059),k.bright,pivot,bevel=.00088)
    # Side of the drawn channel, turned back at the toe. A small
    # reveal between the two lips remains when almost all of it is buried.
    sidewall=k.mat('Drawn channel','48433E',.52,.48,noise=185,bump=.000081)
    for side in SIDES:
        k.box('Side of channel',(.0221*side,.005,-TIP+.079),
              (.0032,.0166,.148),sidewall,pivot,bevel=.00058)
        # The jaw leaves two shallow dished marks where it closes the
        # channel onto the skid. Each has a thin dragged steel rim.
        for i,(y,d) in enumerate(((.00965,.024),(.0094,.1195))):
            weld=turn(k,'Press mark',[(.00288,-.00019),(.00229,.00018),
                    (.00187,.00021),(.00156,.000036),(.00016,.000021)],
                    k.shade,pivot,n=14,caps=True)
            weld.location=(.02370*side,y,-TIP+d)
            weld.rotation_euler.y=side*pi/2
            weld.scale.y=1.07+.14*i
            weld.data.materials.append(k.steel)
            for p in weld.data.polygons:
                if 14<=p.index<28:p.material_index=1
        k.box('Return on cap',(.0222*side,.003,-TIP+.005),
              (.003,.038,.005),k.bright,pivot,bevel=.00078)
    # Two different finishes on the exposed rail where a turned lip
    # seats on the end block. Countersunk screws on the leading face.
    for side in SIDES:
        k.box('Channel lip',(.02335*side,.0047,-TIP+.078),
              (.0023,.0032,.139),k.bright,pivot,bevel=.00063)
        k.cyl('Cap counterbore',(side*.010,-.0045,-TIP+.00057),
              .0029,.00096,k.shade,pivot,n=14,bevel=.00026)
        k.cyl('Slotted screw',(side*.010,-.0045,-TIP+.00027),
              .00225,.00048,k.steel,pivot,n=14,bevel=.00018)
        k.box('Driver slot',(side*.010,-.0045,-TIP+.000045),
             (.0038,.00074,.00009),k.shade,pivot,(0,0,side*.41))
    # Thin folded gold hood. Keep an open, silver edge down either side.
    hood=[]
    rng=Random(SEED+6)
    profile=((-23,9),(-25,5),(-24,-6),(-22,-14),(-18,-20),(-11,-22),
             (-4,-21),(2,-22),(8,-22),(15,-21),(20,-18),(24,-12),(25,-1),(24,8),(21,10))
    for j in range(39):
        v=j/38.
        z=-TIP+.007+v*.186
        taper=1.-.314*ramp(.82,1,v)
        fold=.0003+.0018*ramp(0,.12,v)*ramp(1,.80,v)
        ring=[]
        for i,(x,y) in enumerate(profile):
            a=i*.84-j*.46
            crinkle=(abs(sin(a+.92*sin(11*v-i*.62)))-.58)*2.46+rng.uniform(-.44,.55)
            crinkle+=1.3*fillet((v-.24+.033*i)/.075)-1.8*fillet((v-.43-.016*i)/.06)
            dz=.0017*rng.uniform(-1,1)+.0028*cos(i*.62+v*11)
            px=x*.001*taper+fold*crinkle*.49
            py=y*.001*taper+fold*(crinkle+.34*cos(1.44*i+j*.2))
            # The pressed hem runs under the channel bead. Draw the
            # side over its wall instead of letting the return clip it.
            edge=min(i,len(profile)-i-1)
            if edge<3:
                e=ramp(.961,.854,v)
                wall=.02421+.00045*edge
                if edge==0:
                    wall=.02368
                    py=.0036+.00056*cos(v*24+i)
                elif edge==1:
                    py=-.0016+.00074*sin(v*27+i)+.00049*crinkle
                px=math.copysign(e*max(wall,abs(px))+(1.-e)*abs(px),x)
                if edge==0:px=math.copysign(wall*e+(1.-e)*abs(px),x)
            ring.append((px,py,z+dz))
        hood.append(ring)
    o=grid(k,'Probe foil hood',hood,k.gold,pivot,closed=False)
    o.data.set_sharp_from_angle(angle=radians(36))
    o.data.materials.append(k.amber)
    o.data.polygons.foreach_set('material_index',[int(j in (3,4,5,25,26,31,32))
           for j in range(len(hood)-1) for i in range(len(profile)-1)])
    for i in (0,-1):
        k.tube('Hood edge',[row[i] for row in hood],.00074,k.amber,pivot)
    # The foil turns under the leading rim of the steel tray. Two
    # spots of the adhesive face remain exposed beside the closure.
    edge=[]
    for dt,h in ((.008,.977),(.003,1.013),(.0001,1.035),(-.0015,1.02),(-.002,.941)):
        edge.append([(x*h,y*h,z+dt) for x,y,z in hood[0]])
    turnin=grid(k,'Cap turnover',edge,k.lap,pivot,closed=False)
    turnin.data.materials.append(k.heel)
    for p in turnin.data.polygons:
        if p.index%14 in (1,9,10):p.material_index=1
    k.cyl('Hood band',(0,0,-TIP+.186),.0195,.011,k.tape,pivot,n=30,bevel=.0011)


def fold_sensor(k,pivot):
    """A sacrificial tube flattens under the dish.

    Local +Y turns down as the hinge approaches -90 deg. Bend clear of
    the sole first, then let it flatten where the closing gap disappears.
    A kink grows behind the second joint as the tip drags. There is
    zero displacement beyond the hood. The surveyed hinge,
    end, sense time, scrape and burial positions never change. Everything
    is keyed in J time and evaluated natively on the farm.
    """
    data=bpy.data.lattices.new('FOOT_Crush guide')
    data.points_u=data.points_v=2
    data.points_w=LATTICE_STATIONS
    data.interpolation_type_u=data.interpolation_type_v='KEY_LINEAR'
    cage=k._obj('Crush guide',data,(0,0,-.78),ORIGIN,pivot)
    cage.display_type='WIRE'
    cage.scale=(.082,.082,1.56/(data.points_w-1))
    base=cage.shape_key_add(name='FOOT_Deployed')
    data.shape_keys.name='FOOT_Probe flex'
    for i,j in enumerate(FOLD_STEPS):
        a=next(radians(prev[3]+(nxt[3]-prev[3])*(j-prev[0])/(nxt[0]-prev[0]))
               for prev,nxt in zip(B.J_PROBES,B.J_PROBES[1:]) if prev[0]<=j<=nxt[0])
        ang=max(-sin(a),.1)
        bend=cage.shape_key_add(name='FOOT_Bend %d'%j,from_mix=False)
        for pt,p0 in zip(bend.data,base.data):
            x,y,z=p0.co
            t=.78-z*cage.scale.z
            edge=B.PROBE_HINGE[1]-t*ang
            active=ramp(.001,.036,t)*ramp(.86,.683,t)
            high=.0265
            clear=(B.PROBE_HINGE[2]+.1023-t*cos(a))/ang
            # At the turn of the dish the skin rolls away from the tube.
            clear-=.039*ramp(.323,.46,abs(edge))
            travel=max(clear+high,0)*active
            # Fold the tube into a shallow oval. A narrow flexible strip
            # is trapped under the front edge when the foot takes weight.
            pinch=active*ramp(314.4,317.3,j)
            # Friction at the wrapped end turns the thin beam a few
            # degrees on either side of one yield line. A second, much
            # smaller turn brings its axis back to the surveyed track.
            sag=(.013*ramp(249,281,j)+.013*ramp(284,313,j)
                 +.024*ramp(312,319,j)-.0055*ramp(319,326,j)+.001*ramp(326,333,j))
            arc=max(0.,1.-abs((t-1.023)/(.366 if t<1.023 else .419)))
            arc*=ramp(.61,.78,t)*ramp(1.45,1.275,t)
            pt.co.x=x*(1+.19*pinch)+sag*arc/cage.scale.x
            offset=.004*arc*ramp(282,310,j)
            pt.co.y=y+(travel+offset-.835*pinch*(y*cage.scale.y+high))/cage.scale.y
        if i:
            bend.value=0.
            bend.keyframe_insert('value',frame=FOLD_STEPS[i-1])
        else:
            bend.value=0.
            bend.keyframe_insert('value',frame=B.BLUE)
        bend.value=1.
        bend.keyframe_insert('value',frame=j)
        if i+1<len(FOLD_STEPS):
            bend.value=0.
            bend.keyframe_insert('value',frame=FOLD_STEPS[i+1])
    B.on_J(data.shape_keys)
    B._linear(data.shape_keys)
    for o in pivot.children:
        if not o.name.startswith(('FOOT_','LM_Core.')):continue
        if o==cage or o.hide_render or o.type not in ('MESH','CURVE'):continue
        if o.name.startswith(('FOOT_Trunnion','FOOT_Probe foil hood','FOOT_Hood','FOOT_Skid rail')):continue
        if o.location.z<-1.51:continue
        m=o.modifiers.new('FOOT_Pass below sole','LATTICE')
        m.object=cage


# ----------------------- primary leg -----------------------

def trim_sleeve(primary):
    """Cut the shared gold sleeve under our upper binding. The ~10 cm at
    the head of this wrap and every joint above it stay with GEAR."""
    import bmesh
    old=next((o for o in primary.children if o.name.startswith('LM_Core.Thermal sleeve')
              and min(v.co.z for v in o.data.vertices)<.20-L),None)
    if old:
        mesh=old.data.copy()
        mesh.name='FOOT_Upper sleeve at handoff'
        old.data=mesh
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
           plane_co=(0,0,.628-L),plane_no=(0,0,1),clear_inner=True)
        bm.to_mesh(mesh)
        bm.free()
    for o in primary.children:
        if o.name.startswith('LM_Core.Strut gold line') and o.location.z < CUFF_END-L:
            hide(o)


def fillet(x):
    return max(0.,1.-abs(x))**2


def delta(a,b):
    return (a-b+pi)%tau-pi


def band_height(a,b):
    z,w,h,angle=b
    return z+h*sin(a+.31)+.0015*sin(a*3+z*8)+.00055*sin(a*8+z*17)


def pleats():
    """Irregular long folds in a stretched sheet, with short, reversed
    darts just under its bindings. Numbers are in radians and metres."""
    rng=Random(SEED)
    folds=[]
    for i in range(N_PLEATS):
        folds.append((tau*(i+rng.uniform(-.43,.43))/N_PLEATS,
           rng.uniform(.059,.215), rng.choice([-1,1])*rng.uniform(.002,.009),
           rng.uniform(-1.76,1.76), rng.uniform(.135,.68),rng.uniform(.11,.39)))
    for i in range(N_TUCKS):
        z=BANDS[i%TAPE_ENDS][0]
        if z<.25:sgn=1
        elif z>.5:sgn=-1
        else:sgn=rng.choice([1,-1])
        folds.append((rng.uniform(0,tau),rng.uniform(.046,.155),
           rng.uniform(-.0055,.0057),rng.uniform(-5,5),
           z+sgn*.027,rng.uniform(.045,.165)))
    return folds


def cuff(k,primary,shaft):
    trim_sleeve(primary)
    folds=pleats()
    rng=Random(SEED+12)

    def skin(a,t,offset=0):
        z=t+sum((band_height(a,b)-b[0])*fillet((t-b[0])/.082) for b in BANDS)
        neck=ramp(.149,.235,t)
        flare=ramp(.527,.639,t)
        r=.092+.016*neck+.012*flare
        if t<.169:r-=.023*ramp(.169,.145,t)
        gathered=max(fillet((t-h)/(2.5*w)) for h,w,b,g in BANDS)
        r-=.0035*gathered
        relief=.0015*sin(6*a+.49*sin(24*t)+t*3)+.0019*sin(9*a-t*6)
        relief+=.0008*sin(13*a-16*t+.88*cos(8*a+12*t))
        for ang,w,h,lean,mid,length in folds:
            dt=(t-mid)/length
            if abs(dt)>=1:continue
            d=delta(a, ang+(t-mid)*lean+.025*sin(t*20+ang*4))
            if abs(d)<w:
                relief+=h*(1-dt*dt)*fillet(d/w)
        # A handful of long folds drawn out around the three tape runs.
        # One face opens steeply. Catching a moving glint takes a fairly
        # planar flank even where the film is only a few mm off the tube.
        for ang,z0,z1,bias,height,width in (
            (-1.98,.19,.39,.285,.0088,.089),
            (-1.74,.214,.347,.194,.0054,.090),
            (-1.35,.171,.249,-.27,.0102,.118),
            (-1.76,.37,.65,-.19,.0076,.096),
            (-2.36,.42,.638,.29,.0047,.112),
            (-1.51,.468,.605,.086,.0094,.111),
            (-1.25,.245,.379,.18,.0089,.089),
            (-1.014,.391,.515,-.317,.0084,.107),
            (-1.075,.49,.624,.194,.0083,.082)):
            v=(t-z0)/(z1-z0)
            if not 0<v<1:continue
            phase=ang+v*bias+.015*sin(v*5.77+ang*9)
            u=delta(a,phase)/width
            relief+=height*ramp(0,.26,v)*ramp(1,.79,v)*(
                    max(0,1-abs(u))-.72*fillet((u+.86)/.74))
        # One sharp diagonal tension crease closes on the left-hand seam.
        d=delta(a,-2.23+4.87*(t-.346))/.117
        relief+=.0051*fillet(d)*fillet((t-.343)/.173)
        # Flatten the heavy stove-side film, keep a bright facet by the seam.
        inner=ramp(-.19,.1,sin(a+.115))
        r+=relief*(1-.54*gathered)*(1-.59*inner)*ramp(.15,.169,t)
        r+=.0014*fillet(delta(a,-2.14+.08*(t-.25))/.072)
        r+=ramp(.601,.633,t)*max(0.,.1251-.0018*sin(8*a)-r)
        # Turn the cloth under the rim, over the cut end of the shared sleeve.
        r-=.025*ramp(CUFF_END,CUFF_END+.004,t)
        return radial(a,r+offset,z)
    rows=[]
    levels=[.145,.150,.156,.162,.167]
    for i,b in enumerate(BANDS):
        t,w=b[:2]
        levels.extend([t-w*.5,t-w*.33,t,t+w*.36,t+w*.5])
        if i+1<TAPE_ENDS:
            start=t+w*.5
            end=BANDS[i+1][0]-BANDS[i+1][1]*.5
            levels.extend([start+(end-start)*j/31 for j in range(1,31)])
    levels.extend((.653,.654))
    # Share samples across the whole sleeve so the tape can't lift free.
    for j,t in enumerate(levels):
        step=min(t-levels[j-1],levels[j+1]-t) if 0<j<len(levels)-1 else 0.
        jitter=0. if min(abs(t-b[0])-b[1]*.5 for b in BANDS)<.0001 else .29
        row=[]
        for i in range(N_CUFF):
            a=tau*(i+rng.uniform(-jitter,jitter))/N_CUFF
            x,y,z=skin(a,t+step*rng.uniform(-jitter,jitter))
            dr=.00055*rng.uniform(-1,1)*jitter/.29
            row.append((x+cos(a)*dr,y+sin(a)*dr,z))
        rows.append(row)
    # Short flattened facets where the oversize sheet is drawn under
    # the ties. Leave long bands of undisturbed film between them.
    import numpy as np
    r=np.array(rows)
    theta=np.arctan2(r[:,:,1],r[:,:,0])
    stations=np.array(levels)[:,None]
    distance=np.minimum.reduce([abs(stations-t)-w*.5 for t,w,*_ in BANDS])
    amplitude=np.clip(distance/.012,0.,1.)*np.clip((stations-.155)/.027,0.,1.)
    amplitude*=.26+.74*np.clip((.079-distance)/.067,0.,1.)
    amplitude=amplitude*(.79+.18*np.cos(theta+.36))
    seam=np.abs((theta+2.14-.08*(stations-.25)+pi)%tau-pi)
    amplitude*=np.clip((seam-.075)/.131,0,1)
    faceted=crease_field(theta,10.*stations,34,3.6,.44,SEED+7)
    faceted+=.39*crease_field(theta,10.*stations,49,6.7,-.51,SEED+1)
    dr=.0048*amplitude*np.clip(faceted,-1.49,1.43)
    r[:,:,0]+=np.cos(theta)*dr
    r[:,:,1]+=np.sin(theta)*dr
    rows=r.tolist()
    cloth=grid(k,'Primary gold cuff',rows,k.taut,shaft)
    # Tightening as the lower yoke takes the last few mm of travel.
    # The bindings, rolled seam and upper handoff stay pinned.
    spread=np.clip(distance/.041,0,1)**2*np.clip((.462-stations)/.127,0,1)
    spread=spread*np.clip((stations-.19)/.056,0,1)
    spread=spread*np.clip((seam-.08)/.113,0,1)
    local=(theta+1.88+.26*(stations-.27))
    d=.00235*spread*(.62*np.sin(18*local+8*stations)+.5*np.cos(31*local-14*stations))
    d*=np.clip((1.48-np.abs(local))/.64,0,1)
    motion=r.copy()
    motion[:,:,0]+=d*np.cos(theta)
    motion[:,:,1]+=d*np.sin(theta)
    motion[:,:,2]+=.00132*spread*np.sin(theta*6+stations*22)
    cloth.shape_key_add(name='FOOT_Hanging')
    sk=cloth.shape_key_add(name='FOOT_Tension',from_mix=False)
    cloth.data.shape_keys.name='FOOT_Take up'
    sk.data.foreach_set('co',motion.astype('f').ravel())
    for j,v in ((317,0.),(319,.72),(321,1.),(325,.36),(328,.49),(335,.425)):
        sk.value=v
        sk.keyframe_insert('value',frame=j)
    B.on_J(cloth.data.shape_keys)
    cloth.data.set_sharp_from_angle(angle=radians(53))
    cloth.data.materials.append(k.copper)
    cloth.data.polygons.foreach_set('material_index',[int(sin(tau*(i+.5)/N_CUFF+.115)>0)
                  for _ in rows[:-1] for i in range(N_CUFF)])
    turn(k,'Cuff mouth',[(.072,.143),(.078,.144),(.081,.146),(.081,.15),(.08,.152)],k.steel,shaft)
    for idx,b in enumerate(BANDS):
        t,w,h,ang=b
        # Pressed-down tape with crimp lines across the axial folds.
        # Make a narrow folded edge. Only the short lap can lift off.
        def ridge(a,u):
            tooth=fillet(delta(a,ang+.16+.067*u)/.074)
            dr=.00023*cos(29*a-.6*u+idx)+.00021*cos(47*a+.45*u)
            return dr+.0009*tooth+.00024*sin(a*69+u*1.5)
        rings=[]
        for dz,dr in ((-.51,-.00255),(-.50,.00093),(-.42,.00139),
                     (-.28,.0014),(0,.00125),(.27,.00125),(.43,.0016),
                     (.50,.00121),(.502,-.00287)):
            row=[]
            for i in range(N_CUFF):
                a=tau*i/N_CUFF
                z=t+dz*w+(.00029*sin(13*a-idx)+.00019*cos(26*a+idx))*(1+dz)
                row.append(skin(a,z,dr+ridge(a,dz)))
            rings.append(row)
        band=grid(k,'Binding %d'%(idx+1),rings,(k.tape,k.adhesive,k.tape)[idx],shaft)
        band.data.materials.append(k.heel)
        for face in band.data.polygons:
            if face.index//N_CUFF in (0,7):
                face.material_index=1
        end=[]
        width=(17,24,14)[idx]
        for dz in (-.49,-.45,-.32,-.16,.01,.15,.31,.44,.51):
            row=[]
            for j in range(width+1):
                v=j/width
                skew=(.097,-.062,.129)[idx]
                a=ang+(v-.5)*width*tau/N_CUFF+skew*dz*ramp(.35,.96,v)
                a-=.044*fillet((.50-dz)/.29)*ramp(.9,1.,v)
                a+=.0065*cos(28*dz+v)*ramp(.8,1.,v)
                y=t+dz*w+(.0023,.0013,-.0031)[idx]*v+.0003*sin(11*v+idx)
                rise=.00223+.00152*ramp(.82,1,v)-.00159*ramp(.12,0,v)
                rise-=.0013*ramp(.37,.5,abs(dz))
                rise+=ridge(a,dz)+.0017*fillet((v-.79-dz*.3)/.19)
                rise+=.00118*fillet((dz+v*.54-.49)/.28)*v
                row.append(skin(a,y,rise))
            # A tight turn under the cut edge keeps a thickness to the tape.
            row.extend([skin(a+.004,y,rise-.00051),
                        skin(a+.002,y,rise-.00125),
                        skin(a-.029,y,.00126)])
            end.append(row)
        lap=grid(k,'Binding overlap %d'%(idx+1),end,
                 (k.adhesive,k.lap,k.edge)[idx],shaft,closed=False)
        lap.data.materials.append(k.heel)
        for face in lap.data.polygons:
            if face.index%(width+3)>=width+1:face.material_index=1
    # Narrow doubled hem running the length of the bright outer face.
    lock=[]
    for t in levels[2:]:
        a=-2.14+.08*(t-.25)
        lock.append([skin(a+dx,t,dr) for dx,dr in
           ((-.077,-.001),(-.053,.0008),(0,.0011),(.025,.001),(.029,-.0008))])
    grid(k,'Upright lock seam',lock,k.amber,shaft,closed=False)


# ----------------------- dish and lapped hem -----------------------

def crease_field(a,s,cols,rows,slant,seed):
    """Piecewise planar patches in the stretched film. In sheet space,
    long ridges and narrow chance reversals between fixing points."""
    import numpy as np
    rng=np.random.default_rng(seed)
    # Tangential period is exactly a full revolution.
    u=a*cols/tau + slant*s + .29*np.sin(12*a-.28*s+.1*seed) + .15*np.cos(s*1.63)
    v=4+s*rows+.31*np.cos(19*a+.22*s)+.13*np.sin(7*a-.34*s)
    n=int(v.max()+3)
    heights=rng.normal(size=(n,cols))
    even=rng.random((n,cols))>.5
    i,j=np.floor(u).astype(int),np.floor(v).astype(int)
    u-=i
    v-=j
    i%=cols
    i1=(i+1)%cols
    p=heights[j,i]
    q=heights[j,i1]
    r=heights[j+1,i]
    t=heights[j+1,i1]
    d=even[j,i]
    part=np.where(d,np.minimum(u,v),np.maximum(0,u+v-1))
    return p+u*(q-p)+v*(r-p)+part*(p+t-q-r)


def sheet_form(old):
    """Pattern a cover over the *unmodified* lower rings of the shared pad.
    A few very long triangular folds, little darts under the binding, and
    broad still patches. No evenly spaced fluting."""
    import numpy as np
    rng=Random(SEED+87)
    def ease(x):
        x=np.clip(x,0,1)
        return x*x*(3-2*x)
    def arc(a,b):
        return (a-b+pi)%tau-pi
    def tent(x):
        return np.maximum(0,1-np.abs(x))**1.5
    # These four rings and the 548 mm machined sole are the contact gauge.
    data=np.array([tuple(v.co) for v in old.data.vertices[:216*4]]).reshape(4,216,3)
    inner=(data[:,:,None,:]+(np.roll(data,-1,axis=1)-data)[:,:,None,:]
             *np.arange(3).reshape(1,1,-1,1)/3).reshape(4,N_DISH,3)
    count=(len(STATIONS)-1)*PROFILE_STEPS
    a=np.arange(N_DISH)[None,:]*(tau/N_DISH)
    s=np.arange(count+1)[:,None]/PROFILE_STEPS
    # Piecewise cubic fitting of the metal shell.
    profile=np.array([STATIONS[0]]+list(STATIONS)+[STATIONS[-1]]*2)
    i=s[:,0].astype(int)
    t=s-i[:,None]
    p0,p1,p2,p3=(profile[i+j] for j in range(4))
    curve=p1+.5*t*((p2-p0)+t*((2*p0-5*p1+4*p2-p3)+t*(-p0+3*p1-3*p2+p3)))
    dr,dz=np.gradient(curve,axis=0).T
    norm=np.hypot(dr,dz)
    nr=(dz/norm)[:,None]
    nz=(-dr/norm)[:,None]
    quiet=.93- .42*np.cos(5*a+.6)*np.sin(3*a)
    broad=np.zeros((count+1,N_DISH))
    fine=np.zeros_like(broad)
    for j in range(N_FOLDS):
        ang=(j+rng.uniform(-.48,.48))*tau/N_FOLDS
        middle=rng.uniform(4,12)
        span=rng.uniform(4,13)
        width=rng.uniform(.036,.114)
        lean=rng.uniform(-.029,.029)
        amp=rng.uniform(.003,.012)*rng.choice([-1,1])
        axis=ang+lean*(s-middle)+.017*np.sin(s*.49+ang*3)
        x=arc(a,axis)/(width*(1+.43*np.sin(.31*s+ang*3)))
        bias=rng.uniform(.34,.78)
        broad+=amp*ease(1-((s-middle)/span)**2)*(tent(x)-.47*tent((x-bias)*1.85))
    # Tiny reversals at the lip and at the clips. They die off before
    # reaching the shelf of the dish or the wide face of the skirt.
    for j in range(N_DARTS):
        ang=rng.uniform(0,tau) if j%2 else TAB_ANGLES[j%TABS]*tau/N_DISH+rng.uniform(-.07,.07)
        width=rng.uniform(.018,.072)
        ct=rng.uniform(6.4,11.4)
        x=arc(a,ang+rng.uniform(-.042,.042)*(s-ct))/width
        fine+=rng.uniform(-.006,.005)*ease(1-((s-ct)/rng.uniform(2.,5.4))**2)*tent(x)
    for ang,slope in CORNER_FOLDS:
        # Bias creases closing on the reinforced corner of the lap.
        d=arc(a,ang+slope*(s-7.6))
        broad+=.010*ease(1-((s-5)/5.9)**2)*tent(d/(.044+.008*abs(s-8)))
    for ang in FLAT_ARCS:
        x=1-.91*ease(1-(arc(a,ang)/.218)**2)*ease(1-((s-5.4)/5.6)**2)
        fine*=x
        broad*=x
    # A few broad panels taper inward just above the sole.
    scallops=0
    for ang,width,amplitude in SCALLOP_ARCS:
        scallops-=amplitude*ease(1-(arc(a,ang)/width)**2)*ease(1-((s-4.6)/3.55)**2)
    # A little tension along the band. The crimp has a finite bend radius.
    relief=(broad*quiet+fine+scallops+.0019*np.sin(8*a+s*.31)
            +.0011*np.sin(19*a-s*.78)+.0006*np.sin(41*a+s*.52))
    relief*=ease(s/1.82)*ease((20-s)/3.4)*(1-.49*ease(1-((s-7.)/1.27)**2))
    relief+=.0028*np.sin(10*a+s*.68)*ease(1-((s-14)/4.53)**2)
    # A few broad pressed facets give way to small crimp triangles next
    # to the lip. Keep the material quieter at the ball and the bottom.
    flats=crease_field(a,s,53,.52,-.21,SEED+23)
    nips=crease_field(a,s,96,.77,.41,SEED+24)
    faceted=(.0052*flats+.00173*nips)*(.84+.14*np.cos(a*11-3.5))
    faceted*=1-.54*ease(1-(arc(a,-1.68)/.34)**2)
    relief+=faceted*ease((s-.15)/2.4)*ease((19-s)/4.55)
    # Interrupted pairs of knife folds in the loose margin. A dart
    # starts high at a binding and dies to a point low on the skirt.
    # Pin the cloth back several mm under each fold rather than pushing
    # the diameter out. Long quiet fields between the bunched sections.
    darts=((-3.13,1.77,9.5,-.015,.068,.0102),
           (-2.866,3.1,8.2,.016,.066,.0088),
           (-2.791,2.1,10.9,-.033,.073,.0148),
           (-2.59,1.77,7.4,.034,.106,.0118),
           (-2.447,2.05,8.5,.015,.070,.0124),
           (-2.392,3.2,10.8,.019,.056,.0106),
           (-2.188,1.25,8.7,-.028,.119,.0126),
           (-1.958,2.51,9.2,.029,.084,.0134),
           (-1.876,1.7,10.6,-.024,.053,.0082),
           (-1.513,3.7,11.3,.013,.111,.0101),
           (-1.226,1.69,8.9,.036,.075,.0153),
           (-1.041,2.67,10.1,-.019,.072,.0119),
           (-.815,3.15,10.2,-.026,.118,.0130),
           (-.545,1.98,9.2,.011,.059,.0105))
    for ang,low,high,bias,w,h in darts:
        v=(s-low)/(high-low)
        x=arc(a,ang+bias*(s-7)+.004*np.sin(7*v+ang*5))/(w*(.46+.62*ease(v)))
        cut=np.maximum(0,1-abs(x))-.46*np.maximum(0,1-abs((x+.67)*2.81))
        relief-=h*cut*ease(v*2.81)*ease((1.-v)*3.89)
    # Tiny diagonal creases break up the wider stretched valleys.
    # They turn out of the local dart heels, never a uniform cast ripple.
    for centre,s0,skew,reach,scale in (
            (-2.941,4.8,.042,1.61,.0038),(-2.838,4.02,-.069,2.1,.0042),
            (-2.713,3.6,-.045,1.8,.0035),(-2.506,5.31,.037,1.87,.0049),
            (-2.378,3.46,.052,1.55,.0038),(-2.319,2.61,-.061,1.63,.0033),
            (-2.111,3.5,.038,1.67,.0043),(-2.008,4.21,.053,1.89,.0039),
            (-1.571,3.44,-.043,1.84,.0036),(-1.42,3.16,.032,1.26,.0031),
            (-1.06,4.8,.035,1.49,.0028),(-.958,3.8,.064,1.73,.0043)):
        e=(s-s0)/reach
        d=arc(a,centre+skew*(s-s0)+.003*np.sin(3*e))/.032
        relief+=scale*(tent(d)-.64*tent((d-.71)*1.52))*ease(1-e**2)
    # Rolled rim is indented beneath the wrinkled lap closures.
    relief-=(.0028+.0019*np.sin(24*a+.38*s))*ease(1-((s-7)/2.42)**2)
    for c in (-2.853,-1.848,-.823):
        relief-=.0065*ease(1-(arc(a,c)/.17)**2)*ease(1-((s-7.3)/1.86)**2)
    ripple=.0024*np.sin(8*a+s*.084)+.0019*np.sin(13*a-.24)+.00121*np.sin(45*a+s*.31)
    # Hold the radial envelope to 940 mm, including the cap and tape.
    radius=curve[:,0,None]+nr*relief
    radius=R-.00218-.0018*np.logaddexp(0,(R-.00218-radius)/.0018)
    z=curve[:,1,None]+nz*relief+ripple*ease(1-((s-9)/8)**2)
    z-=.0068*ease(1-(arc(a,-1.86)/.81)**2)*ease(1-((s-10.)/6)**2)
    # Soften only the tallest individual tucks, preserving the shallow
    # nominal 178 mm section and leaving the lower gauge untouched.
    crest=B.PAD_DEPTH-B.JOINT[2]-.005
    z=np.where(z>crest,crest+.007*np.tanh((z-crest)/.007),z)
    wrap=np.stack([np.cos(a)*radius,np.sin(a)*radius,z],axis=2)
    n=np.stack([np.cos(a)*nr,np.sin(a)*nr,nz+0*a],axis=2)
    # Blend into the *actual* outer edge. Retain the lead's minimum gap.
    wrap+=ease(1-s*.47)[:,:,None]*(inner[-1]-wrap[0])[None,:,:]
    return inner,wrap,n


def dish(k,joint):
    import numpy as np
    old=first(joint,'Pad blanket')
    inner,P,N=sheet_form(old)
    for o in joint.children:
        if o.name.startswith(('LM_Core.Pad blanket','LM_Core.Folded hem','LM_Core.Splice')):
            hide(o)
    rows=np.concatenate((inner[:-1],P))
    outer=grid(k,'Dish .940',rows.tolist(),k.flank,joint)
    outer.data.set_sharp_from_angle(angle=radians(44))
    sole=first(joint,'Sole')
    set_mat(sole,k.basefilm)
    k._bevel(sole,.00058)
    for m in (k.gold,k.dark,k.basefilm,k.nickel):
        outer.data.materials.append(m)
    a=(np.arange(N_DISH)+.5)*tau/N_DISH
    s=(np.arange(len(rows)-1)[:,None]-2.5)/PROFILE_STEPS
    m=np.where(s>=8.,1,0)+0*a
    m=np.where((np.sin(a+.12)>.023)&(s<11.75),2,m)
    # The nickel-facing sheet turns under the black half towards the
    # bell, as seen from below with the probes still straight in 14.
    m=np.where((np.sin(a+.12)>.023)&(s<2.50),4,m)
    m=np.where(s<-.25,3,m)
    outer.data.polygons.foreach_set('material_index',m.astype(np.int32).ravel())
    pressure(outer,k)
    # Adjacent lots of the same sheet. The heavier patches and their
    # folds meet at the hand-lapped seams. No patina on the new film.
    grade(k.flank,outer,rows)
    silt(k.basefilm,'FOOT_Underside',[(285,0.),(304,.12),(311,.22),
                         (317,.55),(326,1.)],340.)
    mask=outer.data.attributes.new('FOOT_Underside','FLOAT','POINT')
    values=np.ones(len(outer.data.vertices),'f')*.84
    mask.data.foreach_set('value',values)
    sole.data=sole.data.copy()
    sole.data.name='FOOT_Machined underside'
    mask=sole.data.attributes.new('FOOT_Underside','FLOAT','POINT')
    mask.data.foreach_set('value',[.88]*len(sole.data.vertices))
    collected(k,joint,outer,N)
    return P,N


def edging(k,joint,P,N):
    def pos(index,t,offset):
        x=index%N_DISH
        y=t*PROFILE_STEPS
        u=int(x)
        v=int(y)
        b=x-u
        c=y-v
        w=(u+1)%N_DISH
        def sample(d):
            return ((1-c)*((1-b)*d[v,u]+b*d[v,w])
                   +c*((1-b)*d[v+1,u]+b*d[v+1,w]))
        p=sample(P)+sample(N)*offset
        r=math.hypot(p[0],p[1])
        if r>R:
            # Burnish overhanging edge stock back around the rim.
            p[:2]*=(R+.16*(r-R))/r
        return p
    def turnback(index,t,h):
        # Thin outer cover is burnished down in long patches. On the
        # inboard heat shield the full return and tape stay visible.
        a=tau*index/N_DISH
        inside=ramp(-.25,.19,sin(a+.12))
        gather=.68+.15*sin(a*8+.41)+.055*sin(a*29)
        tension=(1-inside)*gather+inside
        wavering=.06*sin(a*8)+.032*cos(a*21)+.027*sin(47*a+.81)
        return pos(index,7.35+(t-7.26)*tension+wavering,
                   h*(.36+.61*tension))
    bead=[]
    for t,h in ((6.77,-.001),(6.86,.0010),(7.05,.00125),(7.6,.00147),
                  (7.73,.00118),(7.79,-.0013)):
        bead.append([turnback(i,t,h) for i in range(N_DISH)])
    grid(k,'Folded bead',bead,k.gold,joint)
    rng=Random(SEED+149)
    for idx,start in enumerate(LAPS):
        stop=LAPS[idx+1] if idx+1<HEMS else LAPS[0]+N_DISH
        sect=[]
        for j,(t,h) in enumerate(((6.96,.0009),(6.985,.0025),(7.23,.00262),
                                  (7.48,.00252),(7.57,.0024),(7.61,.0011))):
            row=[]
            for i in range(start,stop+5):
                end=ramp(stop-1,stop+4,i)
                # Two poorly burnished closures buckle a few millimetres.
                tuck=.00149*end if idx in BAD_LAPS else 0
                row.append(turnback(i+end*(j-3)*.161,t+.035*sin(.22*i+idx)+.022*cos(.69*i),
                              h+tuck+.0011*end+.0002*sin(.48*i+j)))
            sect.append(row)
        grid(k,'Hem sector %d'%(idx+1),sect,(k.shade,k.shade,k.shade,k.amber,k.amber,k.tape)[idx],
             joint,closed=False)
    reinforcements(k,joint,pos,rng)
    margins(k,joint,pos)
    shield_patches(k,joint,pos)


def reinforcements(k,joint,pos,rng):
    for idx,centre in enumerate(TAB_ANGLES):
        # Some straddle the roll, some secure only the inside fold.
        width=rng.choice([4,5,6,8,9,10])
        if idx==NICKEL_TAB:
            # Broad folded return just over the inboard rim in 18.
            width=22
        start=rng.uniform(4.7,6.22) if idx%2==0 else rng.uniform(6.1,9.6)
        end=rng.uniform(11.2,14.6) if idx%3 else rng.uniform(9.6,12.9)
        if idx==NICKEL_TAB:
            start=6.18
            end=13.67
        skew=rng.uniform(-.35,.36)
        shear=rng.uniform(-1.5,1.6)
        tab=[]
        for q in range(39):
            u=q/38.
            row=[]
            for i in range(width+1):
                b=i/width-.5
                t=start+(end-start)*u+skew*b
                t+=.071*cos(i*.74+idx)*(1-u)**3
                x=centre+i-width//2+shear*u
                arch=ramp(6.61,7.16,t)*ramp(8.02,7.515,t)
                dr=.00118+.00243*arch
                dr+=.00032*sin(i*1.37+q*.6+idx)
                # Cross-fold diagonally on two stretched tabs. Clip one
                # bottom corner where the strips run over one another.
                if idx in (7,10):
                    dr+=.0019*fillet((b-u+.147)/.31)
                if idx==NICKEL_TAB:
                    dr+=.00223*fillet((b+.12+.11*u)/.17)
                    dr+=.00158*fillet((b-.32-.06*u)/.14)
                    dr-=.00115*fillet((b+.21-.03*u)/.11)
                    t+=.46*fillet((b-.5)/.47)*u**3
                if idx==6:
                    t+=.38*fillet((b+.50)/.33)*(1-u)**4
                if i in (0,width):dr-=.0014
                if q in (0,38):dr-=.00172
                row.append(pos(x,t,dr))
            tab.append(row)
        mat=k.tape if idx in (6,10) else k.amber if idx in (8,9,11) else k.gold
        if idx<6:mat=k.shade if idx%2 else k.dark
        if idx==NICKEL_TAB:mat=k.nickel
        tabobj=grid(k,'Reinforcement %02d'%(idx+1),tab,mat,joint,closed=False)
        if idx==NICKEL_TAB:
            tabobj.data.materials.append(k.shade)
            for p in tabobj.data.polygons:
                if p.index%width in (0,17) and p.index//width>=9:p.material_index=1


def margins(k,joint,pos):
    """Two partly lifted ends of the outer roll with an orange return.
    Body and crease stay bonded. Only the very short free corners take
    the wash, then the small mechanical impulse as the foot slides."""
    for j,(at,width,skew,lo,hi,corner) in enumerate((
                  (354.,11,-2.4,5.14,8.92,.0057),
                  (461.,14, 3.8,5.52,9.55,.0068))):
        def form(flex):
            layers=[]
            for t,dh in ((.132,-.0039),(.062,-.0021),(.006,-.00056),
                         (0.,.00008),(.019,.00033),(.047,.00018)):
                layers.append((t,dh))
            layers.extend((q/30,0) for q in range(2,31))
            rows=[]
            for u,dh in layers:
                row=[]
                for i in range(width+1):
                    x=i/width
                    v=x if j else 1-x
                    tuck=ramp(.50,.93,v)*ramp(.57,0.,u)
                    station=lo+(hi-lo)*u+.31*(x-.5)+.071*sin(7*x+3*u+j)
                    station+=.61*fillet((v-1.)/.24)*(1-u)**3
                    angle=at+i-width*.5+skew*u+.58*sin(4*u+j)+.17*cos(5*u+x)
                    beard=.0047*fillet((v-.81+u*.87)/.36)*ramp(.8,.14,u)
                    bend=(corner+flex)*tuck+.0019*sin(pi*v)*ramp(.63,.22,u)
                    # Cross over the hem, tuck the upper edge under the roll.
                    height=(.0021+.00251*ramp(6.1,7,station)*ramp(8.3,7.6,station)
                            +.00027*cos(1.14*i+19*u)+bend+beard+dh)
                    height-=.0022*ramp(.15,0,v)+.0036*ramp(.77,.995,u)
                    row.append(pos(angle,station,height))
                rows.append(row)
            return rows
        cap=grid(k,'Turned corner',form(0.),k.lap if j else k.gold,joint,closed=False)
        cap.data.materials.append(k.edge)
        cap.data.materials.append(k.heel)
        for face in cap.data.polygons:
            row,column=divmod(face.index,width)
            if row<=2 or (column==0 and j):face.material_index=1
            elif row in (3,4):face.material_index=2
        cap.data.set_sharp_from_angle(angle=radians(48))
        cap.shape_key_add(name='FOOT_Tucked')
        bend=cap.shape_key_add(name='FOOT_Flex',from_mix=False)
        cap.data.shape_keys.name='FOOT_Trim under load'
        for pt,p in zip(bend.data,(p for row in form(.0036) for p in row)):
            pt.co=p
        for frame,amount in ((277,0),(291,.12),(298,.04),(308,.43),(311,.25),
                     (316,.79),(318,1.),(320,.31),(323,.49),(328,.28),(342,.22),(356,0.)):
            bend.value=amount
            bend.keyframe_insert('value',frame=frame+(j if frame<317 else 0))
        B.on_J(cap.data.shape_keys)

    # Closely pressed tabs of excess sheet where the cover turns over.
    # Their outlines taper away in both directions. Cluster at closures.
    for i,(centre,w,s0,s1,lean,h) in enumerate((
                (339,10,4.1,7.18,-3,.0045),(371,8,5.05,8.1,5,.0075),
                (379,6,5.4,8.3,2,.0056),(391,10,4.23,8.75,-3,.0076),
                (418,12,5.8,8.35,3,.0064),(441,7,4.9,7.7,5,.0058),
                (468,8,4.8,8.8,-3,.0078),(471,7,5.4,8.4,-1,.0040),
                (505,9,4.3,7.5,-6,.005),(531,11,5.3,8.9,3,.0055),
                (541,11,5.2,8.74,7,.0054),(546,8,5.7,8.1,2,.0046),
                (574,10,4.8,8.6,-3,.0064))):
        rows=[]
        for q in range(24):
            u=q/23
            v=sin(pi*u)
            row=[]
            for p in range(w+1):
                x=p/w
                crease=.32+.15*sin(4*u+i*1.3)
                relief=h*max(0,1-abs(x-crease)/(.15 if x<crease else .61))
                ds=(x-.5)*(.27+.34*sin(i*2.07))+.112*cos(2.21*x+4*u+i)
                station=s0+(s1-s0)*u+ds
                a=centre+lean*u+(p-w/2)*(.39+.61*v)+.25*sin(6*u+i)
                dr=(.00155+relief)*v+.00032*cos(i+14*u+5*x)
                if p in (0,w):dr-=.002
                if q in (0,23):dr-=.0014
                row.append(pos(a,station,dr))
            rows.append(row)
        tab=grid(k,'Pinched return',rows,k.lap if i in (1,6,8,11) else k.gold,joint,closed=False)
        tab.data.set_sharp_from_angle(angle=radians(38))


def shield_patches(k,joint,pos):
    # Oval reinforcements around two fastenings on the hot half.
    for centre in SHIELD_STUDS:
        rows=[]
        s=5.42
        for rad,h in ((.045,-.0006),(.044,.00079),(.041,.0011),(.026,.00147),
                      (.018,.00255),(.010,.0029),(.007,.0041),(.003,.0044)):
            row=[]
            for i in range(60):
                a=tau*i/60
                q=centre+rad*cos(a)/.00444
                t=s+rad*.83*sin(a)/.0234
                row.append(pos(q,t,h+.00043*cos(a*7+centre)))
            rows.append(row)
        grid(k,'Heat shield patch',rows,k.shade,joint)
        A=Vector(pos(centre,s,.002))
        Z=Vector(pos(centre,s,.006))-A
        q=Z.to_track_quat('Z','Y')
        k.cyl('Keeper rivet',A+Z*.39,.0063,.006,k.alloy,joint,q,n=24,bevel=.0016)
        k.cyl('Blind recess',A+Z*1.14,.0021,.00035,k.shade,joint,q,n=16)


# ----------------------- load response -----------------------

def grade(mat,outer,rows):
    import numpy as np
    coord=rows.reshape((-1,3))
    a=np.arctan2(coord[:,1],coord[:,0])
    t=coord[:,2]
    def mask(c,w):
        d=(a-c+.49*t+.014*np.sin(65*t)+pi)%tau-pi
        return np.clip(1.27-abs(d/w),0,1)
    # Subtle colour changes at the crossings. A cooler broad plane
    # between two warmer reversals in front of the globe.
    shift=(.35-.25*mask(-2.77,.13)+.44*mask(-2.26,.21)
          -.20*mask(-1.74,.29)+.39*mask(-1.08,.28))
    shift+=.06*np.sin(a*15+t*17)+.062*np.sin(a*28-t*28)
    att=outer.data.attributes.new('FOOT_Sheet tone','FLOAT','POINT')
    att.data.foreach_set('value',np.clip(shift,0,1).astype('f'))
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    fac=nodes.new('ShaderNodeAttribute')
    fac.attribute_name=att.name
    fac.location=(-545,710)
    tint=nodes.new('ShaderNodeMixRGB')
    tint.location=(-276,675)
    tint.inputs[1].default_value=shared._rgba('E7A54E')
    tint.inputs[2].default_value=shared._rgba('F8D68A')
    link(fac.outputs['Fac'],tint.inputs[0])
    bsdf=nodes['Principled BSDF']
    link(tint.outputs[0],bsdf.inputs['Base Color'])
    # The unburnished underside is rougher than the outer foil. Spread
    # the hot return of the sunlit copper boom over this wide margin.
    glaze=outer.data.attributes.new('FOOT_Matt margin','FLOAT','POINT')
    rough=np.clip((.006-t)/.068,0,1)*(.133+.041*np.sin(a*13+t*31))
    glaze.data.foreach_set('value',rough.astype('f'))
    low=nodes.new('ShaderNodeAttribute')
    low.attribute_name=glaze.name
    low.location=(-525,426)
    slip=nodes.new('ShaderNodeMath')
    slip.operation='ADD'
    slip.location=(-251,391)
    link(low.outputs['Fac'],slip.inputs[0])
    link(bsdf.inputs['Roughness'].links[0].from_socket,slip.inputs[1])
    link(slip.outputs[0],bsdf.inputs['Roughness'])


def collected(k,joint,outer,N):
    """Embedded flecks on the *foil*, clear of PRESS's moving edge.
    They grow out of the tucked faces as the material is rubbed in.
    Sample each anchor from the actual loaded surface for the last pose."""
    from mathutils import Vector
    rng=Random(SEED+366)
    dust=[k.mat('Clinging grit '+str(i),colour,.05,.81,noise=630,bump=.00026)
          for i,colour in enumerate(('544F46','433F3C','736D67'))]
    for mat in dust:
        mat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.21
    blocks=outer.data.shape_keys.key_blocks
    for label,size,n,knots in (('Toe',.00215,149,((317,0.),(321,.18),(328,.86),(334,1.))),
                               ('Folds',.00152,47,((300,0.),(311,.36),(319,.82),(329,1.)))):
        V=[]; W=[]; faces=[]; mats=[]
        for j in range(n):
            if label=='Toe':
                a,t,w,h,b=rng.choice(DUST_MARKS)
                s=t+h*rng.uniform(-.57,.92)
                a+=b*(s-t)+w*rng.gauss(0,.57)
            else:
                a=rng.choice((-2.77,-2.46,-1.99,-1.867,-1.2))+rng.gauss(0,.062)
                s=rng.choice((5.95,8.1,8.85))+rng.uniform(-.47,.43)
            i=round(a/tau*N_DISH)%N_DISH
            r=round(s*PROFILE_STEPS)
            idx=(r+3)*N_DISH+i
            A=blocks[0].data[idx].co.copy()
            D=blocks[1].data[idx].co.copy()
            Z=Vector(N[r,i]).normalized()
            X=Vector((-sin(a),cos(a),0))
            Y=Z.cross(X)
            scale=size*rng.uniform(.34,1.07)
            start=len(V)
            phase=rng.random()*tau
            shift=X*rng.uniform(-.0016,.0016)+Y*rng.uniform(-.0021,.0021)
            for t in range(7):
                u=t*tau/5+phase
                v=(X*cos(u)+Y*sin(u)*.72)*rng.uniform(.68,1.28)
                if t==5:v=Z*.85+X*.14
                if t==6:v=-Z*1.32
                V.append(A-Z*.0008)
                W.append(D+shift+v*scale)
            for t in range(5):
                e,f=start+t,start+(t+1)%5
                faces.extend(((e,f,start+5),(f,e,start+6)))
            mats.extend([rng.choice((0,0,0,1,1,2))]*10)
        bits=k.mesh('Dust caught in '+label,V,faces,dust[0],joint)
        for mat in dust[1:]:bits.data.materials.append(mat)
        bits.data.polygons.foreach_set('material_index',mats)
        bits.shape_key_add(name='FOOT_Clean')
        collected=bits.shape_key_add(name='FOOT_Embedded',from_mix=False)
        bits.data.shape_keys.name='FOOT_Transfer '+label
        for point,co in zip(collected.data,W):point.co=co
        for j,v in knots:
            collected.value=v
            collected.keyframe_insert('value',frame=j)
        B.on_J(bits.data.shape_keys)


def pressure(outer,k):
    import numpy as np
    mesh=outer.data
    xy=np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get('co',xy.ravel())
    X,Y,_=xy.T
    angle=np.arctan2(Y,X)
    s=(np.arange(len(X))//N_DISH-3)/PROFILE_STEPS
    def bell(center,width):
        return np.maximum(0,1-((angle-center)/width)**2)**2
    lift=np.zeros(len(X))
    slip=np.zeros(len(X))
    for theta,width,depth in SCALLOP_ARCS:
        patch=bell(theta,1.3*width)*np.maximum(0,1-((s-3)/1.70)**2)**2
        lift+=patch*depth*.61
        slip+=patch*depth*.43
    for theta,width,bias,depth in PINCHES:
        x=(angle-theta-bias*(s-2.3))/width
        shape=np.maximum(0.,1-abs(x))-.36*np.maximum(0.,1-abs((x+.76)/.56))
        patch=shape*np.maximum(0.,1-((s-2.51)/1.88)**2)**2
        lift+=depth*.63*patch
        slip+=depth*.94*patch
    settled=xy.copy()
    settled[:,0]-=np.cos(angle)*slip
    settled[:,1]-=np.sin(angle)*slip
    settled[:,2]+=lift
    outer.shape_key_add(name='FOOT_Clear')
    pressed=outer.shape_key_add(name='FOOT_Four scallops',from_mix=False)
    mesh.shape_keys.name='FOOT_Loaded skirt'
    pressed.data.foreach_set('co',settled.ravel())
    for j,v in ((LOAD,0.),(LOAD+2,.14),(LOAD+6,.51),(LOAD+11,.82),
                (LOAD+16,1.),(LOAD+19,.963),(LOAD+26,.974)):
        pressed.value=v
        pressed.keyframe_insert('value',frame=j)
    B.on_J(mesh.shape_keys)
    # Silt transfers only at the toe, on the face that has just rubbed
    # against the raised bed. Use a mask rooted in the wrinkled sheet.
    # A sparse first spray on the undercurve, then a denser transfer
    # along the toe. Keep the dry gold above the ridge.
    patch=.69+.19*np.sin(angle*13+.78*s)+.11*np.cos(angle*33-2.68*s)
    patch+=.077*np.sin(57*angle+3.42*s)
    facing=.85+.25*np.cos(angle+2.86)
    level=(3.28+.27*np.sin(6*angle)+.11*np.cos(29*angle)-s)/2.98
    spray=np.clip(level+.35,0,1)**1.22*patch*facing
    raised=mesh.attributes.new('FOOT_Spray','FLOAT','POINT')
    raised.data.foreach_set('value',spray.astype('f'))
    silt(k.flank,raised.name,[(290,0.),(302,.073),(310,.40),(316,.63),
                 (321,.75),(328,1.03),(333,1.06)],470.)
    marks=np.zeros(len(X))
    for a,t,width,height,skew in DUST_MARKS:
        u=(angle-a-skew*(s-t))/width
        v=(s-t)/height
        v+=.14*np.sin(92*angle+2*s)+.07*np.cos(153*angle)
        # Trailing, feathered boundary. Three dry drags pick up silt
        # on existing folds as the raised edge goes under the foot.
        marks+=np.maximum(0,1-u*u-v*v)**.49
        marks+=.55*np.maximum(0,1-(u-.64)**2*2.37-(v-.33)**2*1.72)**.51
    attr=mesh.attributes.new('FOOT_Contact marks','FLOAT','POINT')
    attr.data.foreach_set('value',marks.astype(np.float32))

    tree=mesh.materials[0].node_tree
    link=tree.links.new
    def add(node,x,y):
        n=tree.nodes.new('ShaderNode'+node)
        n.location=(x,y)
        return n
    att=add('Attribute',-126,-1350)
    att.attribute_name=attr.name
    tex=add('TexCoord',-665,-1300)
    irregular=add('TexNoise',-422,-1300)
    irregular.inputs['Scale'].default_value=275.
    irregular.inputs['Detail'].default_value=3.
    link(tex.outputs['Object'],irregular.inputs[0])
    mask=add('Math',92,-1320)
    mask.operation='MULTIPLY'
    link(irregular.outputs[0],mask.inputs[0])
    link(att.outputs['Fac'],mask.inputs[1])
    border=add('MapRange',308,-1310)
    border.inputs[1].default_value=.13
    border.inputs[2].default_value=.47
    link(mask.outputs[0],border.inputs[0])
    grow=add('Math',530,-1320)
    grow.operation='MULTIPLY'
    link(border.outputs[0],grow.inputs[0])
    for j,v in ((LOAD,0.),(LOAD+6,0.),(LOAD+9,.21),(LOAD+14,.64),(LOAD+18,.87)):
        grow.inputs[1].default_value=v
        grow.inputs[1].keyframe_insert('default_value',frame=j)
    B.on_J(tree)
    matte=add('BsdfDiffuse',558,-954)
    matte.inputs[0].default_value=shared._rgba(shared.MARE)
    matte.inputs['Roughness'].default_value=.95
    mix=add('MixShader',1286,0)
    out=tree.nodes.get('Material Output')
    out.location=(1506,0)
    link(grow.outputs[0],mix.inputs[0])
    link(out.inputs[0].links[0].from_socket,mix.inputs[1])
    link(matte.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs[0])


def build():
    k=Kit('FOOT')
    k.collection=bpy.data.collections.new(k.prefix)
    bpy.context.scene.collection.children.link(k.collection)
    materials(k)
    joint=B.ob(B.RIGHT_JOINT)
    primary=B.ob('LM_Core.Right primary')
    pivot=B.ob('LM_Core.Right Probe pivot')
    # Work only within these subtrees. GEAR owns everything above the cuff.
    P,N=dish(k,joint)
    edging(k,joint,P,N)
    shaft=seat(k,joint,primary)
    cuff(k,primary,shaft)
    fork(k,joint,pivot)
    boom(k,pivot)
    sensing_lead(k,pivot)
    reed_head(k,pivot)
    fold_sensor(k,pivot)
