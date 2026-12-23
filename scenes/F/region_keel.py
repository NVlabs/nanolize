"""Eagle, below the tank bays.  LM local metres, free fall, before DOI.
Keep the shared Deck parents, fixed descent frame and live gimbal distinct.
The flight keys in base.py sweep the light over both metals. A small
bend between clips also relaxes at the front edge of the nickel blanket.
"""
import bpy
import base
import shared
from math import pi, tau, sin, cos, tan, exp, sqrt, radians as rad
from mathutils import Vector as V
from random import Random

# Mesh sampling and plate counts at the final negative size.
SEED = 110720
ARC_N = 72
WEDGE_U, WEDGE_V, RETURN_ROW = 72, 62, 36
EDGE_SEGMENTS = 133
HEM_KNOTS = ((-.669,.042,.038),(-.587,.021,.024),(-.17,.025,.014),
             (.312,.031,.029),(.673,.014,.017))
BAYS = 8
AP, FLOOR = base.APOTHEM, base.LM_FLOOR
HALF = AP*tan(pi/BAYS)
LIP, RADIUS = base.BELL_LIP, base.BELL_D/2
BELL_N = 224
LIP_N = 480
JOIN_ANGLE = 3.743
BELT_N = 256
FOLD_SCALES = (.72, 1.02, 1.33)
FOLD_PATTERN = (1, 0, 2, 1, 2, 1, 0, 2)
CORNER_PULLS = {0:-1, 1:1, 5:1, 7:-1}
DARK_LAPS = (1, 6)
TURN_ENDS = {0:1, 4:-1}
RETAINERS = (-.657, -.236, .084, .632)
TOOL_ARCS = ((.131, -2.66, 1.63), (.391, -1.55, 1.22), (.697, -2.07, 1.42))
FLANGE_BOLTS = 24
RADAR_U, RADAR_V = 37, 10
# Origin of the clevis, projected deck foot. XY pairs in tilted radar space.
PLATE_STAYS = ((-.344,-.173,-.383,.157),(.344,-.16,.356,-.057),
               (.344,.234,.423,.334),(-.344,.24,-.388,.404))
ZERO = (0., 0., 0.)

def part(name):
    return base.obj('KEEL_' + name)

def gauss(x):
    return exp(-x*x)

def smooth(x):
    return base.smooth(x)

def fabric(mat, scale, rough):
    """Keep the shared acg_foil002 relief, press down the finest creases."""
    for n in mat.node_tree.nodes:
        if n.type == 'BUMP':
            n.inputs['Distance'].default_value *= scale
        if n.type == 'MAP_RANGE':
            n.inputs[3].default_value = rough - .105
            n.inputs[4].default_value = rough + .105
    return mat

def finishes(k):
    # The factory has already called shared.kapton(grade='nickel') and
    # grade='5mil'. Base separates a private copy of each for KEEL.
    m = {}
    m['blanket'] = fabric(part('Deck').active_material, .46, .179)
    m['selvage'] = k.mat('Pressed laps','C7C7C2',.9,.29,noise=35,bump=.00088)
    # Continuous material map from the descent frame. The joints vary in relief.
    for n in m['blanket'].node_tree.nodes:
        if n.type=='TEX_COORD':
            n.object=part('DPS gimbal').parent
    # Around the gimbal, the same roll has been repeatedly worked into
    # shallow gathers. Its brushed returns break up the lunar reflection.
    m['bellows'] = fabric(m['blanket'].copy(), .88, .288)
    m['bellows'].name = 'KEEL_F.Boot gathers'
    coat=m['bellows'].node_tree.nodes.get('Principled BSDF')
    coat.inputs['Base Color'].default_value = shared._rgba('75706B')
    m['blanket'].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = shared._rgba('D8DBD8')
    m['amber'] = fabric(part('Heat skirt').active_material, .54, .158)
    for node in m['amber'].node_tree.nodes:
        if node.type=='TEX_COORD':
            node.object=part('DPS gimbal').parent
    def rolled(kind, stock, name, hexcode, scale, rough, length):
        foil=fabric(m[stock].copy(),scale,rough)
        foil.name='KEEL_F.'+name
        foil.diffuse_color=shared._rgba(hexcode)
        bs=foil.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=foil.diffuse_color
        bs.inputs['Metallic'].default_value=.962
        # Use unbroken deck coordinates for the foil map. Different roll
        # batches retain different amounts of small transverse crinkling.
        for n in foil.node_tree.nodes:
            if n.type=='TEX_IMAGE' and n.inputs[0].is_linked:
                coord=n.inputs[0].links[0].from_node
                if coord.type=='VECT_MATH' and coord.operation=='SCALE':
                    coord.inputs['Scale'].default_value=1./length
        m[kind]=foil
    rolled('scored','blanket','Crimped nickel','BBB9B2',.85,.22,1.13)
    rolled('shroud','blanket','Gathered foil','736E69',.93,.221,0.74)
    rolled('light','amber','Single lap','B76E3E',.94,.184,0.68)
    rolled('double','amber','Double lap','783D27',1.10,.177,1.18)
    rolled('fold','amber','Cuffed edge','67311E',1.04,.148,0.86)
    m['dark'] = k.mat('Carbon returns', shared.CARBON, .16, .57, noise=61, bump=.0008)
    m['shadow'] = k.mat('Throat liner','29292B',.31,.64,noise=38,bump=.00016)
    m['inner'] = spun_coating(k,'Bell lining','C9D1D6',.4,.315,liner=True)
    m['land'] = k.mat('Wheel burnish','BBC2C7',.92,.192,noise=67,bump=.00028)
    m['pass'] = k.mat('Buffed lap','ACA292',.56,.335,noise=49,bump=.00023)
    m['seam'] = k.mat('Fusion line','817F83',.62,.291,noise=64,bump=.00029)
    m['bore'] = k.mat('Ground ring','BFC2BE',.29,.367,noise=66,bump=.00015)
    m['draw'] = k.mat('Lap grind','E3E4DB',.46,.422,noise=92,bump=.00016)
    m['face'] = k.mat('Antenna ceramic','BBBAB0',.21,.48,noise=53,bump=.00008)
    m['tie'] = k.mat('Pressed tie','9F8A6E',.85,.273,noise=27,bump=.00041)
    rolled('bond','amber','Laminate','AD6035',.61,.218,0.35)
    m['felt'] = k.mat('Turned backing','3F3531',.32,.51,noise=63,bump=.00057)
    m['edge'] = k.mat('Worked edge','D7D7D3',.84,.227,noise=37,bump=.00017)
    m['shine'] = k.mat('Burnished niobium','E9EEEF',.814,.188,noise=57,bump=.00013)
    m['tape'] = k.mat('Nickel binding','EBE8DD',.945,.142,noise=34,bump=.00029)
    m['dural'] = k.mat('Stays',shared.DURAL,.70,.31,noise=37,bump=.00011)
    m['join'] = k.mat('Dark alloy joint','605958',.77,.38,noise=19,bump=.00019)
    m['weld'] = k.mat('Weld land','BABBBF',.48,.4,noise=58,bump=.00031)
    m['nb'] = spun_coating(k,'Diffusion coat','CFD1CC',.63,.34)
    m['nb2'] = spun_coating(k,'Spun extension','BECAD2',.465,.324)
    return m

def reskin(o, vertices, faces, materials, indices=None, smooth_faces=True, sharp=40):
    """Replace factory geometry in place, preserving names, pivots and allocation."""
    me = o.data
    if me.users > 1:
        me = o.data = bpy.data.meshes.new(o.name)
    else:
        me.clear_geometry()
    me.materials.clear()
    for mat in materials:
        me.materials.append(mat)
    me.from_pydata(vertices,[],faces)
    me.update()
    if indices is not None:
        me.polygons.foreach_set('material_index',indices)
    if smooth_faces:
        me.polygons.foreach_set('use_smooth',[True]*len(faces))
        if sharp:
            me.set_sharp_from_angle(angle=rad(sharp))
    return o

def grid(o,rows,materials,closed=False,reverse=False,pick=None,sharp=40):
    """Rows of points. Each face follows a row first, then climbs to the next."""
    n = len(rows[0])
    faces, ids = [], []
    for j in range(len(rows)-1):
        for i in range(n if closed else n-1):
            a,b = j*n+i, j*n+(i+1)%n
            faces.append((a,a+n,b+n,b) if reverse else (a,b,b+n,a+n))
            if pick:
                ids.append(pick(i,j))
    return reskin(o,[v for row in rows for v in row],faces,materials,ids if pick else None,sharp=sharp)

def turned(name, rz, materials, pick=None, n=BELL_N, vary=None, sharp=34):
    """Profile radius, height above lip, under the native gimbal."""
    o = part(name)
    z0 = LIP - o.parent.location.z - o.location.z
    rows = []
    for j,(r,h) in enumerate(rz):
        row = []
        for i in range(n):
            a = i*tau/n
            u,z = vary(a,r,h) if vary else (r,h)
            row.append((u*cos(a),u*sin(a),z0+z))
        rows.append(row)
    return grid(o,rows,materials,closed=True,pick=pick,sharp=sharp)

def shell_radius(z):
    # Gentle flare into a near-straight lower cone, accelerated under the flange.
    return RADIUS - .010 - .166*z - .052*z*z - .391*max(0.,z-.778)**2


def spun_coating(k,name,color,metal,rough,liner=False):
    """Aluminide with circumferential finishing marks, mapped in developed UV.
    Only the roughness map is from a photograph. Keep its value range narrow.
    """
    mat=k.mat(name,color,metal,rough)
    nd=mat.node_tree.nodes
    link=mat.node_tree.links.new
    p=nd.get('Principled BSDF')
    uv=nd.new('ShaderNodeTexCoord')
    uv.location=(-1320,5)
    drawn=shared._detail_map(mat,'KEEL_DPS','acg_metal009','rough.jpg',
                             uv.outputs['UV'],1.,(-880,-50))
    value=nd.new('ShaderNodeMapRange')
    value.location=(-620,-20)
    value.inputs[1].default_value=.343
    value.inputs[2].default_value=.584
    value.inputs[3].default_value=rough-.174
    value.inputs[4].default_value=rough+.155
    link(drawn,value.inputs[0])
    # The drag of the forming tools changes both faces of a welded joint.
    polish=nd.new('ShaderNodeAttribute')
    polish.attribute_name='KEEL_Polish'
    polish.location=(-850,-285)
    sheen=nd.new('ShaderNodeMath')
    sheen.operation='ADD'
    sheen.location=(-392,140)
    sheen.use_clamp=True
    link(polish.outputs['Fac'],sheen.inputs[0])
    link(value.outputs[0],sheen.inputs[1])
    link(sheen.outputs[0],p.inputs['Roughness'])
    bump=nd.new('ShaderNodeBump')
    bump.location=(-300,-210)
    bump.inputs['Distance'].default_value=.00098 if liner else .00110
    bump.inputs['Strength'].default_value=.71
    link(drawn,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    attr=nd.new('ShaderNodeAttribute')
    attr.attribute_name='KEEL_Draw'
    attr.location=(-850,260)
    scale=nd.new('ShaderNodeVectorMath')
    scale.operation='SCALE'
    scale.inputs[0].default_value=mat.diffuse_color[:3]
    scale.location=(-415,310)
    dye=nd.new('ShaderNodeMapRange')
    dye.location=(-654,540)
    dye.inputs[1].default_value=.362
    dye.inputs[2].default_value=.563
    dye.inputs[3].default_value=1.39
    dye.inputs[4].default_value=.64
    link(drawn,dye.inputs[0])
    mix=nd.new('ShaderNodeMath')
    mix.operation='MULTIPLY'
    mix.location=(-435,550)
    link(attr.outputs['Fac'],mix.inputs[0])
    link(dye.outputs[0],mix.inputs[1])
    link(mix.outputs[0],scale.inputs['Scale'])
    tangent=nd.new('ShaderNodeTangent')
    tangent.direction_type='UV_MAP'
    tangent.uv_map='KEEL_Mandrel'
    tangent.location=(-494,-516)
    p.inputs['Anisotropic'].default_value=.4 if liner else .59
    p.inputs['Anisotropic Rotation'].default_value=.25
    link(tangent.outputs[0],p.inputs['Tangent'])
    if not liner:
        p.inputs['Coat Weight'].default_value=.21
        p.inputs['Coat Roughness'].default_value=.315
        p.inputs['Coat IOR'].default_value=1.57
    # Narrow warm straw line and a cooler diffusion band at the welds.
    # These are in the coating, before the engine has ever fired in flight.
    tone=nd.new('ShaderNodeAttribute')
    tone.attribute_name='KEEL_Alloy'
    tone.location=(-745,800)
    hue=nd.new('ShaderNodeVectorMath')
    hue.operation='MULTIPLY'
    hue.location=(-211,370)
    link(tone.outputs['Vector'],hue.inputs[1])
    link(scale.outputs[0],hue.inputs[0])
    link(hue.outputs[0],p.inputs['Base Color'])
    return mat

def wheel_mark(a,z,center,angle,halfwidth,width):
    x=sin(.5*(a-angle))*(2/halfwidth)
    return gauss((z-center+.003*x)/width)*gauss(x)

def roll_out(ob,levels,liner=False):
    me=ob.data
    # Two revolutions of the tool texture. V stays axial, including over the lap.
    uv=me.uv_layers.new(name='KEEL_Mandrel')
    tex=[]
    for j in range(len(levels)-1):
        for i in range(BELL_N):
            for x,y in ((i,j),(i+1,j),(i+1,j+1),(i,j+1)):
                tex.extend((x*2./BELL_N,.057+.862*levels[y]))
    uv.data.foreach_set('uv',tex)
    # The draw introduces broad quiet runs in the coating. Attenuate in the
    # middle of a sheet. A narrow witness either side of the lower seam.
    tint=me.attributes.new('KEEL_Draw','FLOAT','POINT')
    data=[]
    wear=[]
    alloy=[]
    for z in levels:
        for i in range(BELL_N):
            a=tau*i/BELL_N
            val=.955 + .034*sin(17*a+2.3*z)+.025*sin(8*a+5*z)
            val+=.033*cos(11*a-2*z)*cos(39*z+a)+.016*sin(48*a+z)
            val+=.031*cos(26*z+.3*sin(17*a))+.02*cos(102*z+sin(13*a))
            val+=gauss((z-.046)/.044)*(.083*cos(8*a)+.079*cos(32*a+.2*sin(z*32)))
            val-=.094*gauss((z-.028)/.016)
            val+=.082*gauss((a-JOIN_ANGLE)/.035)*cos(21*z)
            val-=.118*gauss((z-.229)/.021)*(.8+.2*sin(11*a))
            # Colour tracks the spun finish and the stopping points of the
            # polisher. Keep variations linear and broad enough for the glass.
            toe=z-.033+.005*cos(19*a+sin(67*a))+.003*sin(38*a)
            bead=z-.229+.002*sin(27*a+cos(14*a))
            butt=z-.46+.0012*sin(31*a)
            axial=sin(a-JOIN_ANGLE+.003*sin(32*z))
            irregular=.73+.20*cos(13*a-6*z)+.09*cos(43*a+13*z)
            straw=(gauss(toe/.022)+gauss(bead/.017)+.55*gauss(butt/.016))*irregular
            straw+=.39*gauss(axial/.037)*(.7+.33*sin(97*z))
            steel=(.74*gauss((toe-.028)/.026)+gauss((abs(bead)-.032)/.026))*irregular
            alloy.extend((1+.36*straw-.186*steel,1+.025*straw-.052*steel,
                          1-.32*straw+.18*steel))
            val-=.21*gauss(axial/.018)
            # Spun metal has a few wider satin passes where the wheel changed
            # direction. Interrupted tracks around the circumference.
            course=sin(7*a+cos(13*a+2*z)+.8*sin(26*z))
            lathe=(.096*sin(88*z+.34*cos(18*a))+.053*sin(159*z+.78*sin(16*a)))
            val+=lathe*(.56+.36*course)
            if liner:
                # Broad witness marks inside the spun sheet. Intermittent
                # strokes follow the circumference but run off at the ends.
                val+=.46*wheel_mark(a,z,.094,.91,.47,.006)-.22*wheel_mark(a,z,.117,1.28,.56,.011)
                val+=.28*wheel_mark(a,z,.144,2.12,.7,.009)+.25*wheel_mark(a,z,.298,1.62,.4,.008)
                val-=.29*wheel_mark(a,z,.041,.36,.55,.008)
                val+=.31*wheel_mark(a,z,.208,.001,.38,.006)
                val+=.24*wheel_mark(a,z,.236,1.24,.5,.012)
                satin=1-.42*smooth((z-.058)/.167)-.25*smooth((z-.246)/.178)
                base_tone=.89+.19*sin(5*a+9*z)+.085*sin(28*a-11*z+sin(9*a))
                val*=satin*(base_tone+.060*cos(151*z+.4*cos(18*a))+.046*sin(41*a-13*z))
                val+=.22*gauss((abs(bead)-.013)/.008)*irregular+.11*gauss(butt/.036)
                val+=.23*gauss((abs(axial)-.021)/.013)*(.61+.38*cos(35*z))
                val+=.20*gauss((z-.089)/.009)*(.52+.37*sin(18*a))
                val+=.29*gauss((z-.237)/.005)*(.52+.37*sin(13*a-1))
                val+=.11*gauss((z-.087)/.007)*gauss((a-1.11)/.44)
                val+=.19*gauss((z-.187)/.012)*gauss((a-.27)/.31)
                val+=.17*gauss((z-.146)/.009)*smooth(.5+.5*cos(7*a-3*z))
                val-=.14*gauss((z-.064)/.012)*(.72+.26*sin(16*a))
                wear.append(.085*course+.031*sin(25*a+6*z)+.090*sin(66*z)
                            +.034*cos(114*z+sin(6*a))-.064*straw)
            else:
                # Burnishing runs round the bell. Feather the pressure towards
                # the ends of each pass. Leave the middle of the skin quiet.
                hem=z-.028+.0017*cos(32*a+sin(7*a))
                edge=gauss(hem/.023)
                joint=gauss(bead/.021)
                course=.72+.16*sin(16*a+.26)+.13*sin(24*a-3*z)
                buff=.103*sin(9*a+4*z)+.044*sin(25*a-3*z)+.049*cos(58*z+sin(4*a))
                buff+=.089*gauss(axial/.035)*cos(18*z)+.086*joint
                buff+=.082*edge*cos(29*a+sin(3*a))-.036*gauss((z-.48)/.19)
                wear.append(buff)
                val+=.12*edge*(cos(45*a+.89*sin(12*a))-.41*cos(23*a))
                val+=.29*gauss((abs(bead)-.013)/.007)*course
                val+=.19*gauss((z-.466)/.014)*(.54+.47*cos(6*a+2.5*z))
                val+=.31*gauss((abs(axial)-.019)/.014)*gauss((z-.161)/.088)
                val+=.16*gauss((abs(axial)-.019)/.011)*(.7+.3*sin(129*z))
                val+=.033*cos(37*a+sin(12*a)-.7*z)*gauss((z-.366)/.246)
                val+=.19*gauss((z-.581)/.186)*(.79+.36*sin(13*a+4*z))
                val+=.12*gauss((z-.055)/.026)*sin(24*a+cos(13*a))
                for zc,ast,span in TOOL_ARCS:
                    u=((a-ast)%tau)/span
                    if u<1:
                        val-=.234*gauss((z-zc)/.020)*sin(pi*u)
                        wear[-1]+=.066*gauss((z-zc)/.024)*sin(pi*u)
            data.append(max(.09,val))
    tint.data.foreach_set('value',data)
    temper=me.attributes.new('KEEL_Alloy','FLOAT_VECTOR','POINT')
    temper.data.foreach_set('vector',alloy)
    polish=me.attributes.new('KEEL_Polish','FLOAT','POINT')
    polish.data.foreach_set('value',wear)

def hammered(a,r,h):
    # Very slightly lobed sheet below the attachment flange.
    runout = (.00037*sin(11*a+3*h)+.00022*sin(17*a-h)+.00016*sin(24*a+3*h))
    runout += .000083*sin(43*a+6*h)*sin(11*h+7*a)
    runout += .00031*gauss((h-.05)/.056)*sin(57*a+.4*sin(25*a+8*h))
    runout += .00024*gauss((h-.229)/.024)*sin(55*a+cos(27*a))
    runout += .00032*gauss((h-.229)/.009)+.00027*gauss((h-.037)/.011)
    # Slight distortion of the two shell halves where they were joined.
    axial=sin(a-JOIN_ANGLE+.002*sin(32*h))
    runout+=.00085*gauss(axial/.034)-.00037*gauss((abs(axial)-.062)/.036)
    runout+=.00052*gauss((h-.229)/.039)*cos(21*a+sin(13*a+18*h))
    return r+runout,h


def interior(m):
    # The lower hand-ground land and its back bevel are visible even on the
    # grazing sightline. Keep the rest nearly flush with the spun section.
    prof=((.005,0),(.015,0),(.017,-.0004),(.02,-.0009),(.023,0),(.027,.0004),
          (.030,-.0004),(.035,-.0006),(.039,0),(.046,0),(.059,0),(.061,.00018),(.064,-.00039),(.067,0),(.078,0),
          (.087,0),(.095,-.00016),(.101,-.00004),(.116,0),(.129,0),(.137,-.00006),
          (.143,0),(.15,.00005),(.161,0),(.186,0),(.2,0),(.205,0),(.21,0),(.216,0),
          (.221,-.00026),(.224,-.00082),(.227,-.0014),(.231,-.0012),
          (.234,-.0004),(.239,0),(.249,0),(.269,0),(.294,0),(.30,0),(.308,0),(.331,0),
          (.376,0),(.422,0),(.445,0),(.456,-.00031),(.459,-.0008),(.464,-.001),
          (.469,-.0006),(.474,0),(.503,0),(.584,0),(.663,0),(.743,0),(.81,0),
          (.869,0),(.918,0),(.974,0),(1.035,0),(1.09,0),(1.15,0))
    def pick(i,j):
        z=prof[-j-2][0]
        a=tau*(i+.5)/BELL_N
        wipe=sin(9*a+cos(4*a)+11*z)+.49*sin(31*a+2*z)+.24*cos(47*a)
        if z<.017:
            return 5 if wipe<-.33 else 2
        if .020<=z<.023 or z==.061:
            return 3 if wipe>.25 else 0
        if z==.023 or .224<=z<.231 or z==.459:
            return 4 if wipe<-.19 else 3 if wipe>.56 else 2
        if z==.231 or z==.464:
            return 5 if wipe>.05 else 0
        return int(z>.81)
    inner=turned('DPS inside',[(shell_radius(z)-.0048+dr,z) for z,dr in prof[::-1]],
                 [m['inner'],m['shadow'],m['weld'],m['bore'],m['pass'],m['seam']],pick,vary=hammered)
    roll_out(inner,[z for z,dr in prof[::-1]],liner=True)
    # Terminate the engine cavity beneath the existing octagonal core.
    throat=turned('Throat',[(.01,1.156),(.176,1.156),(.188,1.146),(.209,1.146),(.221,1.153),
             (.254,1.15),(.295,1.142),(.343,1.113),(.359,1.114),(.365,1.104),
             (.435,1.088),(.462,1.08)], [m['shadow'],m['join']],lambda i,j:int(j in (2,8)),n=128)
    me=throat.data
    # Blind end of chamber. No line of sight into the service bay.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.new([bm.verts[i] for i in reversed(range(128))])
    bm.to_mesh(me)
    bm.free()

def draw_joint(k,m,az,inside=False):
    # Thin longitudinal land in LOOK 19. Meet the splice at the turned rim.
    # The cold edge is left bare here and there between passes of the polisher.
    o=k.mesh('Internal bead' if inside else 'Skirt lap',[],[],None,part('DPS gimbal'))
    rows=[]
    profile=((-.007,-.00036),(-.004,.00009),(-.002,.00058),
             (.0002,.00098),(.002,.0005),(.0038,.00026),(.0067,-.00034))
    for j in range(63):
        z=.012+.837*j/62
        row=[]
        for dx,dh in profile:
            a=az+dx+.00042*sin(37*z)+.00021*sin(162*z)
            rise=dh*(1.11+.22*sin(96*z))
            r=hammered(a,shell_radius(z)+(-.0048-rise if inside else rise),z)[0]
            row.append((r*cos(a),r*sin(a),LIP-FLOOR+z))
        rows.append(row)
    def pick(i,j):
        return 1 if i in (2,3) and j not in range(6,12) and j not in range(47,52) else 0
    grid(o,rows,[m['seam'],m['pass'] if inside else m['draw']],pick=pick,reverse=inside)

def lip(k,m):
    """A thin rolled return with an irregular overlap at the axial join.
    Hold the tangent and exit gauge. Most of the width is the horizontal lip.
    """
    R=RADIUS
    def splice(a,r,h):
        offset=gauss((a-JOIN_ANGLE)/.014)
        dr=hammered(a,r,h)[0]-r+.00062*offset
        dx=smooth((R-r)/.006)
        # Fine variation in the spread of the flange and the closing angle
        # at the bead. Smooth assembly, with a short compressed overlap.
        sweep=sin(23*a+1.2*sin(12*a))+.34*cos(61*a)
        dr+=.00052*sweep
        flare=.54*sin(5*a-.8)+.26*cos(9*a+.29)+.13*sin(18*a)+.07*cos(43*a)
        roll=(R-r)/.018
        # The return is closed with a roller. Flat at the join, more rounded
        # opposite it. Keep the outside gauge and the lowest point unchanged.
        dr+=.00083*flare*roll
        lift=.00039*sweep*smooth(roll)*smooth(h/.002)
        # A second pass of the wheel flattened the centre of this arc,
        # leaving bright inner and outer edges with a darker shallow trough.
        buffed=gauss((a-1.078)/.092)+.54*gauss((a-1.29)/.082)
        lift+=.0046*(1-flare)*(1-.63*buffed)*smooth((roll-.28)/.57)*smooth((.016-h)/.010)
        lift+=.00068*buffed*gauss((roll-.56)/.139)*smooth((.014-h)/.008)
        # Allow a tiny upset where the far weld runs out under the edge.
        lift+=.00165*gauss((a-JOIN_ANGLE+pi)/.013)*smooth((.016-h)/.009)
        return r+dr*dx,h+.00125*offset+lift
    def alloy(i,j):
        # Inner shoulder and the top return of the roll are left unpolished.
        if j in (0,1,14,15): return 2
        if j in (2,7,12): return 0
        if j in (10,11,13): return 1
        return 3
    section=((-.018,.019),(-.0178,.0135),(-.0168,.0045),(-.0157,.0036),
             (-.0135,.0021),(-.0103,.00085),(-.0074,.0002),(-.0056,0),
             (-.0039,.00012),(-.0027,.00054),(-.0012,.0016),(-.00026,.0027),
             (0,.0046),(-.0002,.0115),(-.0018,.0144),(-.0077,.0155),(-.0141,.0187))
    # Draw the sheen continuously around the rolled land. Different pressure
    # at either side of a splice leaves a short streak across the whole roll.
    steel=k.mat('Lapped rim','CCD1CD',.91,.217,noise=70,bump=.00034)
    nt=steel.node_tree
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='KEEL_Roll'
    attr.location=(-530,445)
    nt.links.new(attr.outputs['Vector'],nt.nodes.get('Principled BSDF').inputs['Base Color'])
    roll=turned('DPS roll',[(R+r,z) for r,z in section],
           [m['land'],m['shine'],m['seam'],steel],
           alloy,n=LIP_N,vary=splice,sharp=42)
    shade=[]
    for j in range(len(section)):
        for i in range(LIP_N):
            a=tau*i/LIP_N
            q=a+.005*j+.021*sin(11*a)+.003*sin(36*a+1.1*j)
            spread=.43+.27*sin(5*q-.4)+.25*cos(8*q+sin(3*q))+.147*sin(26*q)
            spread+=.044*sin(79*q+2*j)+.094*cos(41*q+sin(17*q+3*j))
            spread+=.36*gauss((j-7)/1.1)
            spread+=.27*gauss((a-1.096)/.126)+.18*gauss((a-1.29)/.079)
            spread-=.115*gauss((a-.819)/.218)
            spread*=1-.82*gauss((abs(sin(a-JOIN_ANGLE))-.012)/.023)
            w=max(.054,min(.89,spread))
            shade.extend((w,w*.99+.008,w*.984+.02))
    ac=roll.data.attributes.new('KEEL_Roll','FLOAT_VECTOR','POINT')
    ac.data.foreach_set('vector',shade)


def engine_shell(k,m):
    levels = sorted([.006,.016,.021,.026,.03,.039,.045,.061,.078,.131,
                     .203,.211,.217,.222,.227,.229,.233,.236,.241,.245,.253,
                     .391,.461,.697,.81,.825,.866,.922,.974,1.035,1.09,1.15]+
                    [.035+.019*i for i in range(41)])
    outer=turned('DPS outside',[(shell_radius(z),z) for z in levels],
                 [m['nb2'],m['nb']],lambda i,j:int(levels[j]>=.461),vary=hammered)
    roll_out(outer,levels)
    interior(m)
    draw_joint(k,m,JOIN_ANGLE)
    draw_joint(k,m,JOIN_ANGLE-pi)
    draw_joint(k,m,JOIN_ANGLE-pi,inside=True)
    lip(k,m)
    flange = [(.81,-.002),(.815,.002),(.824,.005),(.83,.022),(.835,.027),
              (.84,.028),(.856,.027),(.864,.023),(.868,.009),(.884,.005),(.89,-.002)]
    turned('Bell flange',[(shell_radius(h)+dr,h) for h,dr in flange],
           [m['join'],m['dural'],m['weld']],lambda i,j: 1 if j in (3,4) else 2 if j==7 else 0, n=160)

def seam(k,m):
    # Small welded land where the lower extension turns. Breaks in the polish.
    run = ((.222,-.001),(.224,.001),(.226,.0019),(.229,.0028),(.232,.0023),(.234,.0008),(.235,-.001))
    def finish(i,j):
        a = tau*i/BELL_N
        q=sin(7*a+.5)+.56*cos(22*a)+.22*sin(53*a)
        if j in (2,3):
            if q<-.38: return 4 if j==2 else 1
            return 3 if q>.71 else 0
        return 2 if j in (0,1,4) else 0
    def dressing(a,r,h):
        q=sin(7*a+.5)+.56*cos(22*a)+.22*sin(53*a)
        w=gauss((h-.228)/.004)
        taper=.0011*smooth((q+.67)/1.2)-.00060
        return hammered(a,r+taper*w,h+.00091*w*sin(22*a+sin(9*a)))
    turned('DPS rim detail',[(shell_radius(h)+dr,h) for h,dr in run],
           [m['weld'],m['edge'],m['seam'],m['pass'],m['bore']],finish,vary=dressing)
    tool_arcs(k,m)

def tool_arcs(k,m):
    # Roll both edges back into the sheet and taper each end into the finish.
    # The raised lands break up the roughness on the three dull arcs.
    for ix,(h,a0,span) in enumerate(TOOL_ARCS):
        o = k.mesh('Draw mark %d'%ix,[],[],None,part('DPS gimbal'))
        points = []
        for j,dr in ((-.05,-.00031),(.11,.00033),(.84,.00032),(1.05,-.00032)):
            row=[]
            for i in range(ARC_N+1):
                u = i/ARC_N
                a = a0+u*span
                z = h+.00074*sin(17*a+ix)+j*(.00052+.0051*sin(pi*u)**.77)
                r = hammered(a,shell_radius(z)+dr,z)[0]
                if i in (0,ARC_N):
                    r-=.0005
                row.append((r*cos(a),r*sin(a),z+LIP-FLOOR))
            points.append(row)
        grid(o,points,[m['seam'],m['weld']],pick=lambda i,j:int(j==0))

def gathered_seams(k,m,bootmesh,rows):
    """Folded seams on the flexible part of the heat shield. The eight
    scarfs are narrow by the engine band and widen under the outer welt.
    """
    pts,faces,ids=[],[],[]
    studs=[]
    for n in range(BAYS):
        start=len(pts)
        for j in range(1,26):
            v=j/28
            h=(n+.5)*BELT_N/BAYS+.28*sin(2*n+6*v)+.13*sin(9*v+4*n)
            for i,t in enumerate((-1.24,-1.,-.56,.38,.61,.86)):
                w=h+t*(.76+.13*cos(n+3*v)+.23*v)
                a=w*tau/BELT_N
                out=V((v*cos(a),v*sin(a),v-1.)).normalized()
                pi0=V(rows[j][int(w)]).lerp(V(rows[j][int(w)+1]),w-int(w))
                rise=(-.0031,.0034,.0067,.0064,.0052,-.0024)[i]
                rise+=.00083*sin(11*v+7*t+n)
                if j in (1,25): rise=-.0009
                pts.append(pi0+out*rise)
                if i and j>1:
                    c=start+6*(j-2)+i-1
                    faces.append((c,c+1,c+7,c+6))
                    ids.append((1,3,2 if n in (3,5,7) else 0,4,1)[i-1])
                if i==3 and j in (3,21):
                    stud=((.014,-.009,2),(.015,.007,2),(.011,.009,0),
                          (.007,.011,1),(.006,.014,0))
                    studs.append((pi0,out,stud))
    reskin(k.mesh('Boot scarfs',[],[],None,bootmesh.parent),pts,faces,
           [m['land'],m['felt'],m['pass'],m['join'],m['scored']],ids,sharp=51)
    fasteners(k,'Welt pins',bootmesh.parent,studs,[m['edge'],m['join'],m['dark']],8)

def band_clips(k,m):
    """Radial clamps stop at the flange, leaving the folded part free."""
    rings=part('DPS gimbal')
    pts,faces,ids=[],[],[]
    sites=[]
    for step,bend in ((1,.002),(4,.005),(7,.003),(10,.004),(13,.006),
                      (16,.003),(19,.004),(22,.002)):
        a=tau*step/FLANGE_BOLTS+.073
        radial=V((cos(a),sin(a),0))
        across=base.Z.cross(radial)
        profile=((.572,.826),(.584,.823),(.599,.825),(.603,.829),
                 (.603,.842),(.605,.847),(.618,.848+bend),(.632,.851+bend),
                 (.637,.858+bend),(.635,.865+bend))
        off=len(pts)
        for j,(r,z) in enumerate(profile):
            for i,w in enumerate((-.027,-.0235,-.017,.018,.0235,.027)):
                h=(0.,.0031,.0048,.005,.003,0.)[i]
                dr=h if 2<=j<=5 else 0
                dz=-h if j<=2 or j>=5 else 0
                pts.append(radial*(r+dr)+across*w+base.Z*(LIP-FLOOR+z+dz))
                if j*i:
                    c=off+(j-1)*6+i-1
                    faces.append((c,c+1,c+7,c+6))
                    ids.append(2 if i in (1,5) else (1 if j in (2,9) else 0))
        origin=.602*radial+(LIP-FLOOR+.838)*base.Z
        head=((.012,-.003,1),(.012,.009,1),(.007,.011,0),(.007,.016,0))
        sites.append((origin,radial,head))
    reskin(k.mesh('Band clips',[],[],None,rings),pts,faces,
           [m['pass'],m['dural'],m['join']],ids,sharp=35)
    fasteners(k,'Clip studs',rings,sites,[m['dural'],m['join']],6)

def boot(k,m):
    """Flexible shield on the fixed deck. Gather at the inner hem, where
    the thin metal is clamped. Ease out to the full folds away from the lip.
    """
    rows=[]
    for j in range(29):
        t=j/28
        row=[]
        for i in range(BELT_N):
            a=i*tau/BELT_N
            f=a+.023*sin(5*a)+.012*sin(9*a+.43)+.045*sin(4*t+6*a)
            pleat=.011*sin(27*f+1.3*sin(11*a)+3*t)+.005*sin(53*f+cos(9*a+8*t))
            pleat+=.0024*sin(76*a+5*t)+.011*sin(7*a-4*t)
            # Pinched crease fans begin at the ends of the eight laps.
            d=sin(4*a+pi/2+.033*sin(13*a))
            pleat-=.008*gauss(d/(.052+.16*(1-t)))
            # The pleats buckle across the draw at different heights.
            turn=.51+.11*sin(5*a-.26)+.14*cos(8*a+sin(3*a))+.03*sin(19*a)
            pleat+=.012*gauss((t-turn)/.085)-.0058*gauss((t-turn+.092)/.083)
            pleat+=.005*sin(13*a+10*t+2*cos(32*a-6*t))+.004*cos(23*t+14*a)
            pleat+=.0018*cos(47*a-32*t+sin(27*a+5*t))+.0013*cos(77*a+29*t)
            h=(1-t)*1.326+t*1.592-.047*sin(pi*t)+.008*sin(14*t)*sin(pi*t)
            r=.579+.386*t+.008*sin(3*pi*t)
            w=smooth(t*5)*(.2+.8*sin(pi*t))*pleat
            row.append(((r+w)*cos(a),(r+w)*sin(a),h-w))
        rows.append(row)
    def binding(i,j):
        if j<2 or j==24:
            return 1
        if j in (2,23):
            return 2
        if i%32 in (15,16):
            return 1
        return 0
    grid(part('DPS blanket'),rows,[m['bellows'],m['join'],m['selvage']],True,pick=binding,sharp=65)
    gathered_seams(k,m,part('DPS blanket'),rows)
    band_clips(k,m)
    # Low fasteners on the radial face of the metallic engine ring.
    sites=[]
    bolt=((.012,-.004,0),(.012,.001,1),(.008,.002,0),(.008,.006,1),(.006,.007,1))
    for j in range(FLANGE_BOLTS):
        if j%3==1: continue
        a=tau*j/FLANGE_BOLTS+.073
        direction=V((cos(a),sin(a),0))
        p=.589*direction+(LIP-FLOOR+.841)*base.Z
        sites.append((p,direction,bolt))
    fasteners(k,'Flange heads',part('DPS gimbal'),sites,[m['join'],m['dural']],n=8)


def ridges(ib):
    """A tension line is a finite crease, with a compressed return on one side.
    Use separate families from the clamps, side tapes and the attachment circle.
    """
    rng=Random(SEED+ib)
    freq=FOLD_SCALES[FOLD_PATTERN[ib]]
    lines=[]
    def add(u,v,end_u,end_v,amp=1):
        du,dv=end_u-u,end_v-v
        L=sqrt(du**2+dv**2)
        if L<.08:
            return
        width=rng.uniform(.021,.048)/freq
        height=rng.uniform(.008,.025)*amp
        curve = rng.uniform(-.012,.012)
        lines.append((u,v,du/L,dv/L,1/L,width,height,curve))
    if ib in CORNER_PULLS:
        s=CORNER_PULLS[ib]
        for i in range(4):
            add(.5+.44*s+rng.uniform(-.018,.018),.952,
                .5+.42*s-s*rng.uniform(.15,.87),rng.uniform(.18,.73),1.26)
    for j in range(7):
        sign=(-1,1)[j%2]
        v=rng.uniform(.11,.97)
        u=.5+.48*sign
        add(u,v,u-sign*rng.uniform(.27,.79),v+rng.uniform(-.44,.34))
    for j in range(6):
        u,v=rng.uniform(.08,.94),rng.uniform(.065,.191)
        add(u,v,u+rng.uniform(-.35,.39),v+rng.uniform(.19,.61),.61)
    for j in range(6):
        u=rng.uniform(.03,.97)
        add(u,.989,u+rng.uniform(-.38,.32),rng.uniform(.41,.76),1.18)
    return lines

def tuck(ib,u):
    """Station of the underturn. Vary its depth across successive corners."""
    # Straight-cut blankets, each on a slightly different bias. Give the
    # fastened corners 25 to 40 mm of overlap at the radial bindings.
    cut=(.618,.575,.649,.589,.592,.601,.664,.586)[ib]
    skew=(.079,.036,-.054,.029,-.052,.061,.005,-.046)[ib]
    return cut+skew*(u-.5)+.0059*sin(11*u+ib)+.009*gauss((u-.079)/.061)

def deck_sheet(ib,m):
    rng=Random(SEED+ib)
    phase=rng.random()*tau
    lines=ridges(ib)
    into_lm=base.rz(360*ib/BAYS)
    antenna=part('Landing radar')
    def point(u,v):
        a=(u-.5)*tau/BAYS
        x=(1-v)*.84*sin(a)+v*(2*u-1)*HALF
        y=-(1-v)*.84*cos(a)-v*AP
        h=.0054*sin(12*u+phase-7*v)+.0047*sin(18*u-13*v+sin(6*u+5*v+phase))
        h+=.00194*sin(8*u+35*v-4*cos(11*u+phase))
        for ou,ov,dx,dy,il,w,d,s in lines:
            du,dv=u-ou,v-ov
            t=(du*dx+dv*dy)*il
            if 0<t<1:
                a=4*t*(1-t)
                xw=(du*dy-dv*dx+s*a)/(w*(.48+a*.57))
                if abs(xw)<4:
                    h+=d*a*(gauss(xw)-.42*gauss(xw+1.43))
        line=tuck(ib,u)-v
        # Compressed nickel outside the central landing. The fold faces and
        # the steep broken returns see different portions of the lunar field.
        t=.17+.038*cos(7*u+phase)+.022*sin(16*u+phase)
        h+=.015*gauss((v-t)/.029)-.006*gauss((v-t-.032)/.028)
        h+=.009*gauss((v-t-.09)/.058)
        # A few long pulls, compressed against the radial seams.
        h+=.018*gauss((u-.125-.31*(v-.2)-.021*sin(15*v+phase))/.024)*gauss((v-.39)/.26)
        h+=.014*gauss((u-.882+.17*(v-.1)+.023*sin(11*v+phase))/.019)*gauss((v-.39)/.39)
        h+=.012*gauss((v-.53-.11*cos(4*u+phase)-.044*sin(9*u+phase))/.038)
        # Wrap the edge of the shield up over the outer lip of the blanket.
        h+=.023*gauss((line+.044)/.047)-.008*gauss((line-.018)/.026)
        h+=.012*gauss((v-.879+.041*cos(5*u+phase)+.013*sin(22*u+phase))/.037)
        h+=.008*sin(16*u+phase)*gauss((line+.018)/.12)
        h+=.0073*gauss((line+.012)/.022)-.0025*gauss((line-.018)/.023)
        # Close one end of each tie dart onto the edge binding.
        if ib in CORNER_PULLS:
            s=CORNER_PULLS[ib]
            along=(u if s<0 else 1-u)
            # Where an edge tie holds down the sheet, it spreads the load
            # into a fan. Flatten prior creases before forming this dart.
            held=gauss((along-.128)/.161)*gauss((line-.122)/.126)
            h*=1-.82*held
            for off,angle in ((.021,.48),(.043,.94),(-.036,.16)):
                axis=(line+off-angle*along)/(.026+.067*along)
                h+=.010*gauss((along-.133)/.191)*(gauss(axis)-.36*gauss(axis-1.68))
            # A small furrow at the folded tip of the tie.
            h-=.0048*gauss((line-.61*along-.029)/.031)*held
        pressure=smooth(min(u,1-u)*17)*smooth((1-v)*14)*smooth(v*12)
        field=.007*sin(pi*v)+.026*smooth((v-.47)/.17)+.017*smooth((v-.68)/.17)-.020*smooth((v-.875)/.125)
        z=FLOOR-.012-field-h*pressure
        # Flatten the foil under the rear antenna and its four mounting shoes.
        # Evaluate either side of the same lap in LM space for a flush join.
        if ib in (2,3,4):
            q=into_lm@V((x,y,0))-antenna.location
            u=max(0.,abs(q.x+.074)-.48)
            v=max(0.,abs(q.y-.072)-.37)
            z+=(FLOOR-.016-z)*smooth((.172-sqrt(u*u+v*v))/.135)
        return V((x,y,z))
    ob=next(o for o in part_bay(ib).children if o.name.startswith('KEEL_Deck'))
    rows=[]
    for j in range(WEDGE_V+1):
        row=[]
        for i in range(WEDGE_U+1):
            # Join the rows at the warm overfold, even along its drifting edge.
            u=i/WEDGE_U
            t=tuck(ib,u)
            edge=smooth(10*min(u,1-u))
            shift=(t-RETURN_ROW/WEDGE_V)*edge
            v=j/WEDGE_V+shift*min(j/RETURN_ROW,(WEDGE_V-j)/(WEDGE_V-RETURN_ROW))
            if j not in (0,WEDGE_V,RETURN_ROW) and i not in (0,WEDGE_U):
                u+=rng.uniform(-.17,.17)/WEDGE_U
                v+=rng.uniform(-.125,.125)/WEDGE_V
            row.append(point(u,v))
        rows.append(row)
    # Concentrate bright silver on the two sides of the engine. The panel
    # over the ladder lug is backed in a darker, tightly gathered foil.
    nickel=('shroud','scored','blanket','blanket','scored','blanket','blanket','scored')[ib]
    copper=('fold','double','amber','fold','double','light','double','amber')[ib]
    grid(ob,rows,[m[nickel],m[copper]],pick=lambda i,j:int(j>=RETURN_ROW),sharp=63)
    return rows

def overfold(ib,k,m,rows):
    """A thin folded-over edge on the joint of the silver and amber blankets.
    The three laminated edges lie along the folds and turn under at the lap.
    """
    bay=part_bay(ib)
    strip=k.mesh('Folded return %d'%ib,[],[],None,bay)
    A,B,C=rows[RETURN_ROW-1:RETURN_ROW+2]
    wrap=[]
    for t,z in ((-.99,-.0017),(-.81,.0026),(-.48,.0064),(-.18,.0069),
                (.12,.0092),(.25,.0083),(.37,.0057),(.73,.0028),(.98,-.0018)):
        line=[]
        for i,(a,b,c) in enumerate(zip(A,B,C)):
            u=i/WEDGE_U
            h=t+.083*sin(31*u+ib)+.044*sin(49*u+2*ib)
            p=b.lerp(c if h>0 else a,abs(h))
            w=1+.16*sin(11*u+ib)+.12*sin(38*u-ib)+.094*sin(77*u-ib)
            p.z-=z*w if 0<i<WEDGE_U else -.0016
            line.append(p)
        wrap.append(line)
    grid(strip,wrap,[m['selvage'],m['edge'],m['blanket'],m['amber'],m['join']],
         pick=lambda i,j: (2,4,0,1,1,4,4,3)[j],sharp=46)

# Hand cut pieces fitted to the eight mitered edges. Positions in the
# existing deck lattice, giving a constant registration at the two folds.
# Short ties sit near the turned corners. A few wider pieces are tucked over
# backing cloth. Dull tapes at the radar, with a clear mounting surface.
TIES=(
    ((2,45,10,44,2.4,'tie'),(6,30,7,42,3.3,'bond'),
     (48,33,49,38,1.6,'edge'),(67,49,70,53,2.5,'felt')),
    ((3.7,49,5,39,3.6,'felt'),(7,39,12,40,2.3,'light'),
     (56,34,55,41,3.2,'bond'),(68,31,64,43,1.7,'tie'),(61,49,70,47,2.6,'land')),
    ((3,34,9,38,2.2,'edge'),(22,49,23,57,4.2,'double'),
     (52,33,53,40,2.5,'tie'),(65,43,70,43,3.,'bond')),
    ((57,35,56,41,1.9,'pass'),(61,53,70,52,2.9,'light')),
    ((4,41,5,34,2.3,'join'),(29,32,29,40,3.2,'bond'),
     (47,42,48,48,2.,'edge'),(63,49,70,50,2.8,'felt')),
    ((3,38,10,34,1.9,'land'),(14,44,15,34,2.7,'join'),
     (58,26,64,42,2.8,'bond'),(62,54,69,52,2.4,'land')),
    ((4,27,5,36,2.8,'join'),(8,32,7,39,2.,'dural'),
     (26,34,27,42,3.7,'light'),(61,50,68,51,1.7,'tie')),
    ((2,39,6,31,2.9,'bond'),(3,41,14,42,2.1,'land'),
     (32,50,32,55,3.9,'double'),(61,39,60,33,2.,'join'),(62,53,70,53,1.8,'edge')),
)

def field_ties(ib,k,m,rows,studs):
    """Form each strip on the actual wedge and follow the lip of its return.
    A transverse roll and a buried edge give the tape a little thickness.
    """
    P=part_bay(ib)
    rng=Random(SEED+210+ib)
    vv,ff,ids=[],[],[]
    finishes=[m['felt'],m['join'],m['selvage']]
    frame=base.rz(ib*360/BAYS)
    def bed(u,v):
        i,j=int(u),int(v)
        a=rows[j][i].lerp(rows[j][i+1],u-i)
        b=rows[j+1][i].lerp(rows[j+1][i+1],u-i)
        q=a.lerp(b,v-j)
        # Ease over the turned lip even where the tie crosses it on a bias.
        q.z-=.0108*gauss((v-RETURN_ROW)/.884)
        return q
    for idx,(u,v,x,y,width,mat) in enumerate(TIES[ib]):
        du,dv=x-u,y-v
        ln=sqrt(du*du+dv*dv)
        n=round(ln)+3
        if min(v,y)<RETURN_ROW+1 and max(v,y)>RETURN_ROW-1:
            n+=5
        start=len(vv)
        finishes.append(m[mat])
        roll=rng.uniform(-.16,.16)
        for j in range(n+1):
            t=(j-.33)/(n-.66)
            for i,b in enumerate((-.54,-.48,-.24,.34,.48,.525)):
                run=t+b*roll/ln
                w=b*width*(1+.027*sin(8*t+idx+ib))+.09*sin(3*t+ib)
                p=bed(u+du*run-dv*w/ln,v+dv*run+du*w/ln)
                lift=.0038+.00078*sin(19*t+ib+2.8*b)+.0011*cos(7.*t+6.*b)
                if j in (0,n) or i in (0,5):
                    lift=-.0012
                if abs(b)<.4:
                    lift+=.0017*sin(3*t)
                vv.append(p-base.Z*lift)
                if i>0 and j>0:
                    c=start+(j-1)*6+i-1
                    ff.append((c,c+6,c+7,c+1))
                    if i in (1,5) or j in (1,n):
                        ids.append(0 if mat!='join' else 1)
                    elif i==2 and width>2.75 and mat!='land':
                        ids.append(2)
                    else:
                        ids.append(len(finishes)-1)
        if width>=2.4:
            # 32 mm lapped washers under the hand-turned tabs.
            t=.22 if v>y else .78
            pos=frame@bed(u+t*du,v+t*dv)
            size=rng.uniform(.014,.019)
            cap=((size,-.002,0),(size,.008,1),(.69*size,.009,0),
                 (.5*size,.013,2),(.41*size,.0145,1))
            studs.append((pos,-base.Z,cap))
    reskin(k.mesh('Tie tapes %d'%ib,[],[],None,P),vv,ff,finishes,ids,sharp=61)

def tapes(k,m,sections):
    studs=[]
    for ib,rows in enumerate(sections):
        field_ties(ib,k,m,rows,studs)
    fasteners(k,'Tie washers',part('DPS gimbal').parent,studs,
              [m['join'],m['dural'],m['dark']],n=9)
    for ib,rows in enumerate(sections):
        prev=sections[ib-1]
        overfold(ib,k,m,rows)
        # In the next bay frame. Preserve the bevel of the original floor joint.
        rot=base.rz(-360/BAYS)
        o=k.mesh('Floor lap %d'%ib,[],[],None,part_bay(ib))
        band=[]
        for j in range(2,WEDGE_V+1):
            a0,a1,a2=rows[j][:3]
            b1,b2=rot@prev[j][-2],rot@prev[j][-3]
            w=.6+.24*sin(.41*j+ib)
            v=.0039+.0014*sin(.66*j-ib)
            # Tangential overlap either side. The exposed black backing is
            # shorter than the binding and only shows on two turned returns.
            pts=(b2.lerp(b1,.35),b1,a0,a1,a1.lerp(a2,w))
            band.append([tuple(p-base.Z*(v*f)) for p,f in zip(pts,(-.23,1,1.68,1,-.21))])
        def index(i,j):
            if j>=RETURN_ROW-2:
                if ib in (2,5,7):
                    return (3,4,5,4)[i]
                return (4,6,6,4)[i] if ib in (0,3) else (4,3,3,1)[i]
            if ib in DARK_LAPS and i in (0,1) and 19+ib<j<37+ib:
                return 1
            return 4 if i==0 else 2 if i==3 else 0
        grid(o,band,[m['selvage'],m['dark'],m['edge'],m['amber'],m['join'],m['light'],m['double']],pick=index,sharp=52)

def part_bay(ib):
    return base.obj('WRAP_Bay %d'%ib)

def bow(ib,x):
    # Convex in the exposed middle, pulled in at the trunnion cheeks.
    pull=max(0.,abs(x)-.67)
    tuck=.009*smooth(pull/.175) if x*TURN_ENDS.get(ib,0)>0 else 0
    # The binding at +X is pulled 2 mm closer against the beam.
    crown=.075 if ib==2 else .077
    if ib==0:
        crown-=.022*smooth((x-.089)/.052)*smooth((.315-x)/.106)
    return crown-.106*x*x+.004*x-tuck+.00107*sin(11*x+ib)

def sleeve(ib,x,a,extra=0):
    # Amber beam insulation pinched by fastenings and drawn in at the ends.
    # A short return under two of the lugs, longer on the others.
    tuck = x*TURN_ENDS.get(ib,0)>0
    pinch=smooth((abs(x)-(.713 if tuck else .756))/.089)
    wrink=.0033*sin(17*x+4*a+ib)+.0028*sin(39*x+cos(6*a+ib))+.0022*sin(73*x-5*a)
    wrink+=.0021*sin(95*x+2.1*sin(6*a)+ib)
    crimp=.004*gauss((abs(x)-.68)/.024)
    d=(1-.63*pinch)*wrink-(.014 if tuck else .009)*pinch+extra-crimp
    y=-AP-.5*(bow(ib,x)-.082)-(.063+d)*cos(a)
    z=1.502+(.073+d)*sin(a)
    return (x,y,z)

def girder(ib,k,m):
    bay=part_bay(ib)
    beam=next(o for o in bay.children if o.name.startswith('KEEL_Floor girder'))
    beam.rotation_mode='XYZ'
    beam.rotation_euler=ZERO
    beam.location=ZERO
    def finish(i,j):
        if i in (15,16):
            return 2 if 18<j<63 else 0
        if (ib==0 and 19<j<53) or (ib==6 and 29<j<51):
            return 1
        return 0
    rows=[[sleeve(ib,.834*(i/44-1),tau*j/22) for j in range(22)] for i in range(89)]
    grid(beam,rows,[m['amber'],m['dark'],m['selvage']],True,reverse=True,pick=finish)
    # Sewn and folded ends. Use a single closed end at each landing-gear pickup.
    for end,idx in ((-1,0),(1,-1)):
        cap=k.mesh('Tucked end',[],[],None,bay)
        end_rows=[rows[idx]]
        for x,w in ((.841,-.002),(.845,-.008),(.845,-.016),(.838,-.031),(.837,-.038)):
            end_rows.append([sleeve(ib,end*x,tau*i/22,w) for i in range(22)])
        vv=[p for row in end_rows for p in row]
        ff=[]
        for j in range(5):
            for i in range(22):
                a,b=j*22+i,j*22+(i+1)%22
                ff.append((a,a+22,b+22,b) if end>0 else (a,b,b+22,a+22))
        face=tuple(range(110,132))
        ff.append(face[::-1] if end>0 else face)
        reskin(cap,vv,ff,[m['amber'],m['edge'],m['join']], [0]*22+[1]*44+[2]*45,sharp=37)
        bands=[]
        for x,d in ((.651,-.002),(.655,.0027),(.66,.0052),(.672,.0064),(.680,.0058),(.69,.0041),(.693,-.001)):
            row=[]
            for i in range(22):
                a=tau*i/22
                t=x+.004*cos(a*2+ib)+.007*sin(a+ib*3*end)
                row.append(sleeve(ib,end*t,a,d))
            bands.append(row)
        clasp=k.mesh('Beam cinch',[],[],None,bay)
        grid(clasp,bands,[m['selvage'],m['dark'],m['amber'],m['edge']],True,reverse=end>0,
             pick=lambda i,j: (2,0,3,0,1,2)[j] if ib!=4 or end>0 else (1,2,1,1,0,0)[j])

def apron(ib,m):
    bay=part_bay(ib)
    skirt=next(o for o in bay.children if o.name.startswith('KEEL_Heat skirt'))
    skirt_rows=[]
    for j in range(15):
        v=j/14
        row=[]
        for i in range(85):
            x=HALF*(i/42-1)
            w=.008*sin(11*x+ib+3.5*v)+.004*sin(41*x+sin(11*v)+ib)
            y=-AP-(.004+bow(ib,x))*(1-v)**.69-.004+w*sin(pi*v)
            row.append((x,y,1.483+.249*v))
        skirt_rows.append(row)
    grid(skirt,skirt_rows,[m['amber'],m['dark']],pick=lambda i,j:int(ib==0 and j<8),sharp=35)

# The plate over each truss has an exposed return. Between trusses, the same
# foil is gathered and tucked directly under the side blankets.
def pleats(ib,x):
    depth=.0031*cos(10*x+ib)+.0017*sin(21*x+ib)
    for cx,w,g in HEM_KNOTS:
        c=cx+.034*sin(ib+13*cx)
        s=(x-c)/w
        # Knife pleats, slightly harder on their leading edge.
        depth+=g*max(0,1-abs(s))**1.16
    return depth

def seam_point(ib,x,depth,dz):
    """Cross section of the binding at the forward truss.
    Between the off-centre clips a pressed roll laps the older convex return.
    Its shallow concave face carries the Sun through the inspection yaw.
    """
    crimp=.0008*sin(24*x+ib)+.00025*sin(58*x+ib+dz*21)
    z=1.552+dz+.003*sin(16*x+ib)+.0014*cos(33*x)
    torsion=.062*sin(23*x+ib)+.041*sin(58*x+.54)+.045*cos(12*x+2*ib)
    press=gauss(min(abs(x-c) for c in RETAINERS)/.026)
    d=bow(ib,x)+.003+depth+torsion*dz+crimp
    if ib==0:
        # Stretched centre. Keep the vertical return almost straight for
        # 31 mm, then turn the two ends right back into the apron.
        r=.0602+.75*(x-.151)**2
        w=smooth((x-.091)/.061)*smooth((.439-x)/.112)
        # Release the tension beyond the fold crest.
        r-=.79*max(x-.303,0)**2
        d0=.0033-.023*dz-1.12*dz*dz
        d0+=.25*min(0.,dz+.018)+.36*min(0.,.015-dz)
        d0+=.67*min(0.,dz+.024)+1.29*min(0.,.019-dz)
        d0+=2.13*min(0.,dz+.030)+2.85*min(0.,.022-dz)
        torsion=.009*sin(41*x+1.44)+.012*sin(18*x+1.47)+.005*cos(71*x)
        w0=.00018*sin(49*x)+.000091*sin(82*x+dz*24)+.00014*cos(22*x+dz*16)
        d+=(r+d0+w0+torsion*dz-d)*w
    d-=(.0034+.102*dz)*press
    return (x,-AP-d,z)

def release_crease(o):
    """A very small change of set between two clips on the sunward edge.
    The truss shadow travels across this lap during the yaw. Model thermal
    relief as two shallow bends with different lags. Neither edge moves.
    """
    o.shape_key_add(name='KEEL_Pressed')
    keys=o.data.shape_keys
    keys.name='KEEL_F.Binding relief'
    for name,x0,length,millimetres,delay in (
        ('Outer',.333,.081,.43,0),('Inner',.217,.063,-.28,16)):
        key=o.shape_key_add(name='KEEL_'+name,from_mix=False)
        for j,t in enumerate((0.,0.,.12,.58,1.,.88,.44,.14,0.,0.)):
            for i in range(EDGE_SEGMENTS+1):
                vert=key.data[j*(EDGE_SEGMENTS+1)+i]
                u=(vert.co.x-x0)/length
                if abs(u)<1:
                    vert.co.y+=.001*millimetres*t*(1-u*u)**2
        for f,v in ((-3,0.),(14,.057),(32,.34),(47,.87),(64,1.),(82,.89),(114,.86)):
            key.value=v
            key.keyframe_insert('value',frame=f+delay)
    keys.animation_data.action.name='KEEL_F.Crease relief'

def binding(ib,k,m):
    bay=part_bay(ib)
    o=k.mesh('Binding %d'%ib,[],[],None,bay)
    rows=[]
    if ib%2:
        # Bottom return Z 1.540, connected all the way to the gore. Lay the
        # seam overlap unevenly over the wrap, below the two transfers.
        profile= ((-.047,-.018),(-.028,-.044),(.002,-.047),(.019,-.042),
                  (.024,-.037),(.022,-.022),(.02,-.011),(.015,.008),
                  (.012,.013),(.008,.018),(-.009,.022))
        n=148
        for j,(depth,dz) in enumerate(profile):
            row=[]
            for i in range(n+1):
                x=HALF*(2*i/n-1)
                crimp=pleats(ib,x+dz*.081*sin(13*x))*smooth(j/4)*smooth((10-j)/3)
                crimp+=.00088*sin(79*x+ib+dz*31)+.00062*sin(113*x+dz*47+ib)
                z = FLOOR+dz+.004*sin(17*x+ib)+.0014*cos(39*x)
                row.append((x,-AP-depth-crimp,z))
            rows.append(row)
        grid(o,rows,[m['tape'],m['amber'],m['blanket'],m['dark'],m['edge']],
             pick=lambda i,j:(1,1,2,4,0,0,0,4,1,3)[j],sharp=29)
    else:
        # Hand turned returns at the four insulated girders.
        profile= ((-.017,-.04),(.000,-.03),(.0091,-.024),(.0073,-.018),
                  (.0051,-.009),(.0016,.004),(-.0012,.015),(-.009,.019),
                  (-.016,.024),(-.034,.019))
        for j,(depth,dz) in enumerate(profile):
            row=[]
            for i in range(EDGE_SEGMENTS+1):
                x=.811*(2*i/EDGE_SEGMENTS-1)
                xx,yy,zz=seam_point(ib,x,depth,dz)
                if ib==0 and j in (0,9):
                    yy=-AP-bow(ib,x)+.031
                row.append((xx,yy,zz))
            rows.append(row)
        grid(o,rows,[m['tape'],m['edge'],m['join']],pick=lambda i,j:
             0 if j in (3,4,5) else 2 if j in (0,1,6) else 1,sharp=33)
        if ib==0:
            release_crease(o)
            for j,x in enumerate(RETAINERS):
                k.box('Fold catch',(x,-AP-bow(ib,x)-.005,1.541+.004*sin(j*4.1)),
                      (.036+.008*cos(j),.013,.061+.014*cos(2.2*j)),m['join'] if j not in (1,3) else m['edge'],bay,
                      (rad(8-3*j),rad(j*3-5),.1*x),bevel=.002)

def fasteners(k, name, parent, sites, materials, n=10):
    """Batch small turned assemblies. Each site is origin, axis, profile
    where the profile entries are radius, distance and finish of next span.
    """
    verts, faces, indices=[],[],[]
    for pos,axis,profile in sites:
        q=V(axis).to_track_quat('Z','Y')
        off=len(verts)
        for j,(r,h,mat) in enumerate(profile):
            verts.extend([V(pos)+q@V((r*cos(tau*i/n),r*sin(tau*i/n),h)) for i in range(n)])
            if j+1==len(profile):
                faces.append(tuple(range(off,off+n)))
                indices.append(mat)
                break
            for i in range(n):
                a,b=off+i,off+(i+1)%n
                faces.append((a,b,b+n,a+n))
                indices.append(mat)
            off+=n
    o=k.mesh(name,[],[],None,parent)
    return reskin(o,verts,faces,materials,indices,sharp=39 if n>=11 else 26)

def radar_case(k,m,body):
    """Flat side skins in a foil return. Chamfer the top to clear the boot."""
    # The upper aft corner must fit beneath the fixed floor with the case tilted.
    sections=((-.175,.308,.278,.022),(-.161,.317,.287,.017),
              (-.148,.317,.287,.015),(-.145,.312,.282,.015),
              (-.123,.312,.282,.016),(-.12,.318,.288,.016),
              (.036,.318,.288,.016),(.045,.321,.291,.018),
              (.072,.321,.291,.02),(.098,.304,.27,.024),
              (.106,.281,.252,.033))
    rows=[]
    for z,x,y,c in sections:
        rows.append([(-x+c,-y,z),(x-c,-y,z),(x,-y+c,z),(x,y-c,z),
                     (x-c,y,z),(-x+c,y,z),(-x,y-c,z),(-x,-y+c,z)])
    faces,indices=[],[]
    for j,mat in enumerate((1,2,3,3,1,0,1,2,1,1)):
        for i in range(8):
            a,b=8*j+i,8*j+(i+1)%8
            faces.append((a,b,b+8,a+8))
            indices.append(1 if i%2 or (i==4 and j==5) else mat)
    faces.extend([tuple(reversed(range(8))),tuple(range(80,88))])
    indices.extend((3,1))
    body.modifiers.clear()
    skin=k.mat('Antenna cover','D1CEBE',.54,.36,noise=12,bump=.00052)
    reskin(body,[p for row in rows for p in row],faces,[skin,m['blanket'],m['dural'],m['join']],
           indices,smooth_faces=False)
    k._bevel(body,.0014)
    radar_wrap(k,m,body)
    # Crimped edges anchoring the cover to the frame. Leave the broad side plain.
    sites=[]
    head=((.010,-.002,0),(.010,.002,0),(.0067,.003,1),(.0067,.007,1),(.004,.008,1))
    for side in (-1,1):
        for z in (-.154,.061):
            for x in (-.268,-.145,-.019,.095,.215,.268):
                sites.append(((x,side*(.287 if z<0 else .29),z),(0,side,0),head))
            for y in (-.222,.0,.222):
                sites.append(((side*(.317 if z<0 else .32),y,z),(side,0,0),head))
    fasteners(k,'Cover fasteners',body,sites,[m['join'],m['edge']],n=8)

def radar_wrap(k,m,body):
    # Tucked corners of the insulation return down beside the two rail bands.
    # Hold the shield ends between the case rim and the foot of the plate.
    for i,side in enumerate((-1,1)):
        drape=k.mesh('Radar insulation %s'%i,[],[],None,body)
        rows=[]
        for j in range(RADAR_V+1):
            row=[]
            t=j/RADAR_V
            for h in range(RADAR_U+1):
                u=h/RADAR_U
                envelope=sin(pi*u)**.66*sin(pi*t)**.56
                d=.0031*sin(19*u+4*t+i)+.0023*cos(51*u-4*t)+.006*gauss((u+.14*t-.5)/.051)
                d+=.0014*sin(32*u+7*t+sin(u*11+6*t))
                x=(u-.5)*.585
                hem=.0025*(1-smooth(min(u,1-u)*31))
                row.append((x,side*(.288+(.006+d)*envelope-.002*cos(t*tau)-hem),-.121+.162*t))
            rows.append(row)
        grid(drape,rows,[m['selvage'],m['blanket'],m['edge'],m['tie']],reverse=side>0,
             pick=lambda u,j:1 if j in (0,RADAR_V-1) or u in (0,RADAR_U-1) else 3 if u in (5,RADAR_U-7) else 0)
        if side<0:
            # Two formed cover straps, crimped to the two perimeter flanges.
            for x in (-.205,.181):
                skin=k.mesh('Radar cover strap',[],[],None,body)
                path=((-.285,-.159),(-.295,-.148),(-.297,-.126),(-.306,-.098),
                      (-.308,-.081),(-.306,-.015),(-.304,.031),(-.295,.059),(-.285,.071))
                lines=[]
                for y,z in path:
                    lines.append([(x+dx+.038*z,y+dy,z) for dx,dy in
                                  ((-.021,.002),(-.018,-.001),(-.013,-.003),
                                   (.014,-.003),(.017,-.0006),(.022,.001))])
                grid(skin,lines,[m['tie'],m['dural'],m['join']],pick=lambda i,j:
                     (2,1,0,1,2)[i] if j not in (0,1,6,7) else 1)

def radome_rim(k,m,body):
    # Stepped returns around the flat dielectric. The inner ledge holds
    # the seal. The lip of the cover is protected by a narrow metal rim.
    ring=k.mesh('Radome bezel',[],[],None,body)
    loops=[]
    for z,w,c in ((-.194,.304,.019),(-.202,.310,.016),(-.207,.309,.018),
                  (-.209,.307,.018),(-.209,.298,.016),(-.211,.294,.015),
                  (-.215,.291,.014),(-.216,.287,.013),(-.216,.279,.014),
                  (-.214,.276,.015),(-.211,.275,.014)):
        h=w-.0245
        loops.append([(-w+c,-h,z),(w-c,-h,z),(w,-h+c,z),(w,h-c,z),
                      (w-c,h,z),(-w+c,h,z),(-w,h-c,z),(-w,-h+c,z)])
    grid(ring,loops,[m['join'],m['edge'],m['felt'],m['dural']],
         closed=True,reverse=True,pick=lambda i,j:(0,1,1,3,0,2,0,1,0,2)[j],sharp=31)

def radar_face(k,m,body):
    face=part('Landing radar plate')
    basis=body.rotation_euler.to_matrix()
    face.active_material=m['face']
    face.location=body.location+basis@V((0,0,-.192))
    k._bevel(face,.004)
    k.box('Antenna bed',(0,0,-.175),(.637,.578,.015),m['join'],body,bevel=.005)
    k.box('Dielectric seal',(0,0,-.205),(.589,.54,.007),m['join'],body,bevel=.002)
    k.box('Flat radome',(0,0,-.209),(.578,.529,.007),m['face'],body,bevel=.003)
    radome_rim(k,m,body)
    pins=[]
    screw=((.0075,-.0035,0),(.0075,.002,1),(.005,.003,1),(.004,.005,0))
    for side in (-1,1):
        for x in (-.283,-.14,0,.14,.283):
            pins.append(((x,side*.276,-.209),(0,0,-1),screw))
        for y in (-.191,-.053,.053,.191):
            pins.append(((side*.302,y,-.209),(0,0,-1),screw))
    fasteners(k,'Radome screws',body,pins,[m['join'],m['dural']],8)

def radar_stays(k,m,body):
    # Four individual, unequal braces to a level mount. From the local splayed
    # pivot to a deck shoe in LM space, with the insulated boot clear inboard.
    basis=body.rotation_euler.to_matrix()
    sites=[]
    pivot=((.018,-.012,0),(.018,.002,0),(.012,.004,1),(.012,.012,1),(.009,.015,1))
    shoe=((.058,-.009,1),(.059,.003,1),(.059,.017,0),(.032,.027,1),(.023,.036,0))
    pad_axis=basis.transposed()@base.Z
    for x,y,tx,ty in PLATE_STAYS:
        sx=1 if x>0 else -1
        p=V((x,y,-.13))
        # Solve for Z at the deck after splaying in local X. Maintain housing
        # clearance even on the downhill side, which also clears the engine boot.
        tz=(FLOOR-.019-body.location.z-pad_axis.x*tx-pad_axis.y*ty)/pad_axis.z
        t=V((tx,ty,tz))
        axis=(t-p).normalized()
        k.rod('Radar stay',p,t,.015,m['dural'],body,n=16)
        k.box('Radar pivot',p,(.073,.069,.067),m['join'],body,bevel=.008)
        sites.append((p+V((.0365*sx,0,0)),(sx,0,0),pivot))
        sites.append((t,-pad_axis,shoe))
        for n in range(3):
            a=tau*n/3+sx*.14
            foot=t+basis.transposed()@V((.044*cos(a),.044*sin(a),-.021))
            sites.append((foot,-pad_axis,((.007,-.002,1),(.007,.004,0),(.005,.006,0))))
        sites.append((p,axis,((.02,.014,0),(.022,.063,1),(.021,.069,0),(.014,.079,1))))
    fasteners(k,'Antenna bearings',body,sites,[m['edge'],m['join']],n=16)
    # Two thin tied-down leads from the aft feed block. Leave nothing dangling.
    k.box('Feed block',(.066,.293,.013),(.127,.069,.074),m['dural'],body,bevel=.008)
    for dx in (-.026,.026):
        path=[(.066+dx,.31,.014),(.066+dx,.358,.021),(.078+dx,.384,.044),
              (.096+dx,.39,.079),(.099+dx,.392,.176)]
        k.tube('Antenna lead',path,.008,m['dark'],body)
    k.box('Cable ferrule',(.095,.39,.082),(.085,.034,.025),m['edge'],body,bevel=.004)

def radar(k,m):
    body=part('Landing radar')
    radar_case(k,m,body)
    radar_face(k,m,body)
    radar_stays(k,m,body)

def build():
    k=base.kit('KEEL')
    m=finishes(k)
    engine_shell(k,m)
    seam(k,m)
    boot(k,m)
    sheets=[deck_sheet(ib,m) for ib in range(BAYS)]
    tapes(k,m,sheets)
    for ib in range(BAYS):
        if not ib%2:
            girder(ib,k,m)
            apron(ib,m)
        binding(ib,k,m)
    radar(k,m)
