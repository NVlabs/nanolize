"""Flight deck | S1 foreground. All local modelling in mm, +X towards the camera.
Each station's origin lies under HEAD at z=0. The port pilot's right sleeve
belongs to REACH. A named pivot at EAR carries the starboard headset and head.
No random state shared with any other package, and no farm-time code.
"""
import random
from bisect import bisect_right
from math import cos, sin, pi, tau, exp, copysign, radians
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import bpy
import base
import shared
import craft

SEED = 37621
SIDES = (-1, 1)
N_SEAT, N_CUP, N_SHIRT, N_SLEEVE = 64, 48, 80, 68
N_LEG = 28
N_COLLAR = 88
N_HAIR, N_LOCKS = 96, 280  # shell resolution and tapered locks per head
N_WISPS, HAIR_POINTS = 560, 5
N_STUDS = 7                # per chair
ROLL_STEPS = 7             # baked shapes for the ~40 mm of webbing paid out
# starboard pressure comes ahead of EAR_KEYS by 4-6 frames
PRESS = ((1,0.), (10,.27), (23,.81), (29,.95), (38,1.), (52,.887), (70,.80), (85,.805))
# Short inspiration, a slower release. Modest variation in the interval
# between breaths avoids a mechanical echo of the 14-frame pulse.
BREATH={
    -1: ((1,.73),(11,.95),(21,.91),(41,.42),(64,.08),(78,.03),(109,.86),(121,.90),
         (170,.04),(194,.49),(216,.97)),
     1: ((1,.03),(8,.09),(21,.62),(32,1.),(43,.94),(59,.46),(84,.02),(112,.81),
         (128,.93),(153,.45),(185,.05),(216,.91))
}
# frame, ear offset in mm, pitch and yaw of port headset
NOD_LIMIT = (-20,16,-13)
NOD_PITCH = -9.5
# Starboard glance, about the inboard jack axis. The seating flange
# stays parallel to the LIFE plug. Offset from the port pilot's nod.
GLANCE = ((1,.0),(9,.05),(20,.29),(34,.87),(43,1.),(57,.61),(70,.46),(88,.42))
GLANCE_PITCH = -3.35
NOD_REST = (-4,-9,-6)
# He lets his attention come back to the port board after the dip. The
# microphone clears the side window while the camera settles. Keep the
# two weights independent of the starboard lean.
NOD_WEIGHTS = ((1,0.,0.),(7,.046,0.),(15,.424,0.),(24,.916,0.),(29,1.,0.),
               (36,.919,.081),(47,.36,.64),(59,0.,1.),(76,0.,.97))
NOD = tuple((f,tuple(a*u+b*v for a,b in zip(NOD_LIMIT,NOD_REST)),
             NOD_PITCH*u-4*v,-4.2*u+.6*v) for f,u,v in NOD_WEIGHTS)
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
ORIGIN_X = base.HEAD[0]
NAME = 'CREW_'

def clamp(x):
    return min(1., max(0., x))

def ease(x):
    t = clamp(x)
    return t*t*(3-2*t)

def gauss(x):
    return exp(-x*x)

def power(x, p):
    return copysign(abs(x)**p,x)

def spline(points, steps=4):
    """Interpolating cubic through rows of matching dimension."""
    rows = [points[0]] + list(points) + [points[-1]]
    result = []
    for k in range(len(rows)-3):
        abcd = list(zip(*rows[k:k+4]))
        for j in range(steps):
            t = j / steps
            result.append(tuple(b+.5*t*(c-a+t*((2*a-5*b+4*c-d)+t*(3*(b-c)+d-a))) for a,b,c,d in abcd))
    result.append(tuple(rows[-1]))
    return result

def fibre_material(name, colour, rough, metal=0, sheen=0, spec=.38, micro=None):
    mat = bpy.data.materials.new(NAME+name)
    mat.diffuse_color = shared._linear(colour)
    bs = craft.principled(mat)
    bs.inputs['Base Color'].default_value = mat.diffuse_color
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Sheen Weight'].default_value = sheen
    bs.inputs['Sheen Roughness'].default_value = .59
    bs.inputs['Sheen Tint'].default_value = (.45,.39,.34,1)
    bs.inputs['Specular IOR Level'].default_value = spec
    if micro:
        scale, depth = micro
        craft.vary(mat, hue=.004, value=.14, rough=.13,scale=19., seed=.21)
        nt = mat.node_tree
        grain = craft._noise(nt,scale,2.4)
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .34
        bump.inputs['Distance'].default_value = depth
        nt.links.new(grain.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    return mat

def textile(kind):
    """Anchor the grain to the pattern pieces, including on animated meshes.
    In the shallow light only the worn turns of the weave should resolve."""
    suit=kind!='web'
    if suit:
        if kind=='russet':
            m=fibre_material('Older_twill','#921F29',.731,sheen=.27,spec=.223,micro=(1920,.00019))
        else:
            m=fibre_material('Test_twill',shared.TEST_RED,.744,sheen=.36,spec=.245,micro=(1930,.000175))
        cloth=craft.principled(m)
        cloth.inputs['Sheen Tint'].default_value=(.57,.36,.34,1)
        cloth.inputs['Sheen Roughness'].default_value=.52
    else:
        m=fibre_material('Graphite_webbing','#29272A',.754,sheen=.057,spec=.19,micro=(1110,.00046))
    bs=craft.principled(m)
    nt=m.node_tree
    n,l=nt.nodes,nt.links
    anchor=n.new('ShaderNodeAttribute')
    anchor.attribute_name=NAME+'Cut'
    for node in list(n):
        if node.type=='TEX_COORD':
            for link in list(node.outputs['Object'].links):
                l.new(anchor.outputs['Vector'],link.to_socket)
    def yarn(direction):
        dot=n.new('ShaderNodeVectorMath')
        dot.operation='DOT_PRODUCT'
        l.new(anchor.outputs['Vector'],dot.inputs[0])
        dot.inputs[1].default_value=direction
        return craft._math(nt,'SINE',dot.outputs['Value'])
    fibre=yarn((3870,-7580,5560) if suit else (300,7420,130))
    fill=yarn((7940,4370,-80) if suit else (2670,-550,3390))
    if not suit:
        # 1 mm herringbone, changing handedness across the 4.7 mm
        # warps. Follow the cut piece as it travels over the roller.
        xyz=n.new('ShaderNodeSeparateXYZ')
        l.new(anchor.outputs['Vector'],xyz.inputs[0])
        x,y,z=xyz.outputs
        def op(f,a,b=None):
            return craft._math(nt,f,a,b)
        shuttle=n.new('ShaderNodeAttribute')
        shuttle.attribute_name=NAME+'Warp'
        across=op('ADD',shuttle.outputs['Fac'],op('MULTIPLY',x,.0045))
        along=op('SUBTRACT',x,z)
        wave=op('PINGPONG',op('MULTIPLY',across,1000.),4.7)
        tooth=op('ADD',op('MULTIPLY',wave,3.65),op('MULTIPLY',along,6283.185))
        fibre=op('SINE',tooth)
        fill=op('COSINE',op('MULTIPLY',across,9800.))
        course=op('MULTIPLY',across,823.)
        twill=op('SINE',op('ADD',course,op('MULTIPLY',op('SINE',op('MULTIPLY',across,663.)),.68)))
        slab=op('MULTIPLY',op('ADD',twill,1.),.23)
        fill=op('ADD',fill,op('MULTIPLY',twill,1.64))
        wear=op('MULTIPLY',op('ADD',op('COSINE',op('MULTIPLY',across,508.)),1.),.103)
        finish=bs.inputs['Roughness']
        l.new(op('ADD',craft._source(nt,finish,'VALUE'),op('SUBTRACT',wear,.08)),finish)
        face=bs.inputs['Base Color']
        l.new(craft._mix_color(nt,slab,craft._source(nt,face),shared._linear('#574E45')),face)
    ridge=craft._math(nt,'MULTIPLY',fibre,.18)
    blend=craft._math(nt,'MULTIPLY',fill,.091)
    height=next(x for x in n if x.type=='BUMP').inputs['Height']
    rough=bs.inputs['Roughness']
    ht=craft._math(nt,'ADD',craft._source(nt,height,'VALUE'),craft._math(nt,'ADD',ridge,blend))
    l.new(ht,height)
    wear=n.new('ShaderNodeAttribute')
    wear.attribute_name=NAME+'Polish'
    w=wear.outputs['Fac']
    original=craft._source(nt,bs.inputs['Base Color'])
    faded=shared._linear('#B7533B' if kind=='russet' else '#BC4747' if suit else '#574D47')
    worn=craft._mix_color(nt,w,original,faded)
    l.new(worn,bs.inputs['Base Color'])
    surf=craft._math(nt,'MULTIPLY',w,.235 if suit else .12)
    l.new(craft._math(nt,'SUBTRACT',craft._source(nt,rough,'VALUE'),surf),rough)
    return m

def nape_material():
    # Soft, continuous tone from the nape into the shadow below the ear.
    mat=fibre_material('Silhouette','#9F6249',.622,spec=.217,micro=(640,.00014))
    bs=craft.principled(mat)
    nt=mat.node_tree
    split=nt.nodes.new('ShaderNodeSeparateXYZ')
    tc=nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['Generated'],split.inputs[0])
    tone=nt.nodes.new('ShaderNodeValToRGB')
    ramp=tone.color_ramp
    ramp.elements[0].color=shared._linear('#37201A')
    ramp.elements[0].position=.24
    ramp.elements[1].color=shared._linear('#AD6951')
    ramp.elements[1].position=.62
    ramp.interpolation='EASE'
    nt.links.new(split.outputs[0],tone.inputs[0])
    # Use the mesh's rest coordinates for both the soft colour variation
    # and the finer breakup. The head travels several times a texel.
    for node in list(nt.nodes):
        if node.type=='TEX_COORD' and node.outputs['Object'].is_linked:
            anchor=nt.nodes.new('ShaderNodeAttribute')
            anchor.attribute_name=NAME+'Cut'
            for link in list(node.outputs['Object'].links):
                nt.links.new(anchor.outputs['Vector'],link.to_socket)
    anchor=nt.nodes.new('ShaderNodeAttribute')
    anchor.attribute_name=NAME+'Cut'
    pos=anchor.outputs['Vector']
    shade=nt.nodes.new('ShaderNodeAttribute')
    shade.attribute_name=NAME+'Temples'
    freckle=craft._noise(nt,215.,1.6,coords=pos).outputs['Fac']
    irregular=craft._noise(nt,71.,2.2,coords=pos).outputs['Fac']
    spots=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',freckle,.667),4.8,True)
    patch=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',irregular,.31),.89,True)
    warm=craft._mix_color(nt,patch,tone.outputs[0],shared._linear('#A14F37'))
    skin=craft._mix_color(nt,spots,warm,shared._linear('#5B271B'))
    nt.links.new(craft._mix_color(nt,shade.outputs['Fac'],skin,shared._linear('#331E19')),
                 next(n for n in nt.nodes if n.type=='HUE_SAT').inputs['Color'])
    bs.inputs['Subsurface Weight'].default_value=.095
    bs.inputs['Subsurface Scale'].default_value=.0018
    bs.inputs['Subsurface Radius'].default_value=(1.,.39,.21)
    return mat

def crown_material():
    """Underlayer visible between the individual wisps. Compress the
    coordinates lengthwise to draw the grain with the direction of growth."""
    m=fibre_material('Crown','#30241E',.535,sheen=.19,spec=.21)
    bs=craft.principled(m)
    nt=m.node_tree
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=NAME+'Comb'
    vec=attr.outputs['Vector']
    strand=craft._noise(nt,1560,2.1,coords=vec).outputs['Fac']
    lock=craft._noise(nt,291,2.3,coords=vec).outputs['Fac']
    h=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',lock,.29),
                  craft._math(nt,'MULTIPLY',strand,.71))
    dye=nt.nodes.new('ShaderNodeValToRGB')
    cr=dye.color_ramp
    cr.elements[0].position,cr.elements[0].color=.29,shared._linear('#181413')
    cr.elements[1].position,cr.elements[1].color=.745,shared._linear('#816F61')
    cr.elements.new(.54).color=shared._linear('#392A24')
    nt.links.new(h,dye.inputs[0])
    nt.links.new(dye.outputs[0],bs.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000235
    bump.inputs['Strength'].default_value=.46
    nt.links.new(h,bump.inputs['Height'])
    nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    return m

def shoulder_vinyl():
    # The plastic grain is burnished smooth on the inboard rolls where
    # people brace a hand to reach between the seats.
    mat=fibre_material('Bolster','#1B1B20',.452,micro=(1050,.00026))
    nt=mat.node_tree
    bs=craft.principled(mat)
    grip=nt.nodes.new('ShaderNodeAttribute')
    grip.attribute_name=NAME+'Burnish'
    ridges=craft._noise(nt,46,3.5,seed=.28)
    cut=craft._math(nt,'SUBTRACT',ridges.outputs['Fac'],.30,True)
    falloff=craft._math(nt,'MULTIPLY',cut,3.56,True)
    wear=craft._math(nt,'MULTIPLY',grip.outputs['Fac'],falloff)
    dye=bs.inputs['Base Color']
    rubbed=craft._mix_color(nt,wear,craft._source(nt,dye),shared._linear('#373134'))
    dry=nt.nodes.new('ShaderNodeAttribute')
    dry.attribute_name=NAME+'Abraded'
    crack=craft._noise(nt,116.,2.,seed=.16)
    fleck=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',crack.outputs['Fac'],.446),6.5,True)
    rub=craft._math(nt,'MULTIPLY',dry.outputs['Fac'],fleck)
    nt.links.new(craft._mix_color(nt,rub,rubbed,shared._linear('#706356')),dye)
    rough=bs.inputs['Roughness']
    polish=craft._math(nt,'SUBTRACT',craft._math(nt,'MULTIPLY',wear,.119),
                       craft._math(nt,'MULTIPLY',rub,.23))
    nt.links.new(craft._math(nt,'SUBTRACT',craft._source(nt,rough,'VALUE'),polish),rough)
    bump=next(node for node in nt.nodes if node.type=='BUMP')
    nt.links.new(craft._math(nt,'SUBTRACT',.34,craft._math(nt,'MULTIPLY',wear,.22)),bump.inputs['Strength'])
    return mat

def shirt():
    m=fibre_material('Pale_cotton','#D7CCB5',.74,sheen=.125,micro=(2000,.00012))
    nt=m.node_tree
    bs=craft.principled(m)
    mask=nt.nodes.new('ShaderNodeAttribute')
    mask.attribute_name=NAME+'Facing'
    face=bs.inputs['Base Color']
    nt.links.new(craft._mix_color(nt,mask.outputs['Fac'],craft._source(nt,face),
                                  shared._linear('#786250')),face)
    return m

def receiver_finish():
    m=fibre_material('Bakelite','#202124',.328,spec=.428,micro=(460,.000075))
    # The seat-side ear shell is rubbed as it is hung up by the fork.
    bs=craft.principled(m)
    nt=m.node_tree
    scuff=nt.nodes.new('ShaderNodeAttribute')
    scuff.attribute_name=NAME+'Case'
    abrasion=craft._noise(nt,153,2.5,seed=.27).outputs['Fac']
    wear=craft._math(nt,'MULTIPLY',scuff.outputs['Fac'],abrasion)
    dye=bs.inputs['Base Color']
    rough=bs.inputs['Roughness']
    nt.links.new(craft._mix_color(nt,wear,craft._source(nt,dye),shared._linear('#585047')),dye)
    nt.links.new(craft._math(nt,'ADD',craft._source(nt,rough,'VALUE'),
                              craft._math(nt,'MULTIPLY',wear,.31)),rough)
    return m

def finishes():
    f = fibre_material
    return {
        'suit':textile('suit'),
        'russet':textile('russet'),
        'tack':f('Waxed_topstitch','#C87865',.76,sheen=.29),
        'seam':f('Pressed_turn','#A13235',.66,sheen=.34,micro=(980,.00024)),
        'fold':f('Garment_stitch','#C54A4A',.75,sheen=.17),
        'welt':f('Bound_seams','#7F1928',.70,sheen=.12),
        'cotton':f('Shirt_stitch','#CBC1A9',.78,sheen=.15),
        'shirt':shirt(),
        'web':textile('web'),
        'edge':f('Worn_selvedge','#4B4341',.62,sheen=.18),
        'lint':f('Waxed_flax','#897661',.71,sheen=.26),
        'slide':f('Forged_slide','#494441',.381,.49,spec=.32,micro=(740,.00007)),
        'sliderub':f('Thumb_polish','#766F66',.33,.69,spec=.29,micro=(550,.00006)),
        'nail':f('Nails','#B28470',.48),
        'skin':f('Hands','#A86B4E',.54,spec=.25,micro=(650,.0001)),
        'nape':nape_material(),
        'crown':crown_material(),
        'hair':f('Short_hair','#2C211F',.62,sheen=.135,spec=.24,micro=(680,.00038)),
        'fleck':f('Temple','#957F6E',.53,sheen=.32),
        'strand':f('Loose_hair','#4D3731',.49,sheen=.26),

        'hide':f('Carbon_vinyl','#232127',.425,micro=(780,.00028)),
        'boxing':shoulder_vinyl(),
        'piping':f('Rolled_edge','#24242A',.335,micro=(900,.00016)),
        'lining':f('Seam_shadow','#141316',.63),
        'thread':f('Cording','#645B55',.57),
        'pad':f('Leather_seals','#201F21',.42,micro=(840,.00031)),
        'tape':f('Binding_patch','#383437',.56,spec=.33,micro=(510,.00025)),
        'stock':f('Linen_stock','#9A8E72',.74,spec=.24,micro=(820,.00013)),
        'repair':f('Repair','#524540',.52,micro=(770,.00021)),
        'case':receiver_finish(),
        'tally':f('Aged_linen_tape','#8E8066',.64,spec=.21,micro=(525,.000091)),
        'spring':f('Blued_spring','#454347',.28,.61),
        'frame':f('Black_lacquer','#26262B',.32,.38,micro=(360,.000085)),
        'pivot':f('Anodised_button','#625549',.475,.48,spec=.32,micro=(1080,.00008)),
        'brass':f('Worn_cad_plate','#B79C76',.33,.77),
        'bright':shared.finish('alloy',prefix=NAME+'Metal'),
        'tool':shared.finish('steel',prefix=NAME+'Metal'),
        'rubber':shared.finish('rubber',prefix=NAME+'Cord')
    }

def animate_pressure(ob, points, deform, pilot):
    # Store shape keys and let Blender interpolate. Seat anchors stay still.
    ob.shape_key_add(name='Rest')
    key = ob.shape_key_add(name='Shoulder pressure')
    keys = ob.data.shape_keys
    keys.name = ob.name+'_Shapes'
    for pt,pt0 in zip(key.data,points):
        pt.co += deform(pt0)*.001
    for frame,w in (PRESS if pilot.s>0 else [(f,u+.156*v) for f,u,v in NOD_WEIGHTS]):
        key.value = w
        key.keyframe_insert('value',frame=frame)
    if deform in (pilot.lean,pilot.strap,pilot.sleeve,pilot.neck):
        rise=ob.shape_key_add(name='Intake',from_mix=False)
        for pt,p in zip(rise.data,points):
            x,y,z=p
            # Taper to zero above the shirt, where the neck follows EAR,
            # and behind the shoulder, where a fixed roller feeds webbing.
            w=ease((z+74)/197)*(1-ease((z-255)/74))*ease((152-x)/94)
            if pilot.s<0:
                w*=(1-ease((y-62)/76))
            pt.co+=V((-1.44,y*.011,3.95))*w*.001
        delay=2 if deform==pilot.sleeve else 0
        for f,w in BREATH[pilot.s]:
            rise.value=w
            rise.keyframe_insert('value',frame=f+delay)
    if deform==pilot.lean:
        ease_out=ob.shape_key_add(name='Slack beneath belt',from_mix=False)
        for pt,p in zip(ease_out.data,points):
            pt.co+=pilot.pinch(p)*.001
        drag = ((1,.03),(9,.13),(19,.65),(32,1.),(43,.82),(59,.26),(74,.21)) if pilot.s>0 else (
            (1,.19),(12,.53),(25,.77),(34,.68),(49,.34),(67,.12),(84,.17))
        for f,w in drag:
            ease_out.value=w
            ease_out.keyframe_insert('value',frame=f)
    keys.animation_data.action.name = ob.name+'_Lean'

class Geometry:
    """Batch the components of one editable part into a single mesh."""
    def __init__(self,pilot,what):
        self.pilot = pilot
        # Preserve cross sections on the inboard silhouette. Use fewer
        # radial facets on fittings which stay in the footwell or outboard.
        self.hidden = (what in ('Seat_post','Cushion','Outer_bolster','Heels',
                       'Elastic_map_pocket','Window_receiver','Crown_pad') or
                       what.startswith('Right_' if pilot.s>0 else 'Left_'))
        self.name = NAME+pilot.side+'_'+what
        self.verts,self.faces,self.mat,self.slots,self.flat = [],[],[],{},[]

    def face(self,indices,m,flat=False):
        if flat:
            self.flat.append(len(self.faces))
        self.faces.append(indices)
        self.mat.append(self.slots.setdefault(m,len(self.slots)))

    def emit(self,head=False,deform=None):
        station = self.pilot
        data = bpy.data.meshes.new(self.name)
        pivot = station.pivot if head else V((0,0,0))
        data.from_pydata([(V(p)-pivot)*.001 for p in self.verts],[],self.faces)
        for m in self.slots:
            data.materials.append(station.mats[m])
        data.polygons.foreach_set('material_index',self.mat)
        data.polygons.foreach_set('use_smooth',[True]*len(self.faces))
        for i in self.flat:
            data.polygons[i].use_smooth=False
        if any(m in self.slots for m in ('suit','web','nape')):
            rest=data.attributes.new(NAME+'Cut','FLOAT_VECTOR','POINT')
            rest.data.foreach_set('vector',[q*.001 for p in self.verts for q in p])
        if 'suit' in self.slots or 'web' in self.slots:
            wear=data.attributes.new(NAME+'Polish','FLOAT','POINT')
            if 'web' in self.slots:
                values=[.42*gauss((p[0]-32)/64)*ease((p[2]-175)/110)+
                        .27*gauss((p[0]-243)/38)*gauss((p[2]-237)/78) for p in self.verts]
            else:
                def rub(p):
                    x,y,z=p
                    y=abs(y)
                    worn=.5*gauss((y-118)/34)*gauss((z-282)/22)
                    worn+=.21*gauss((z-239)/53)*gauss((y-195)/50)
                    worn+=.32*gauss((y-229)/43)*gauss((z+62)/47)
                    worn+=.09*gauss((x+159)/22)
                    # The elbow and the standing folds of the sleeve bag
                    # lose dye at different rates from the recessed cloth.
                    worn+=.24*gauss((y-260)/11)*gauss((z-126)/110)
                    worn+=.16*gauss((z-260-.31*x)/12)*gauss((y-216)/49)
                    # Pale burnished peaks on either side of the deep dart.
                    u=abs(y)-133
                    mark=z-242+(.46 if station.s>0 else -.35)*u
                    worn+=.29*gauss((mark-9)/7.6)*gauss(u/39)
                    worn+=.24*gauss((z-158-.33*u)/8.4)*gauss((u-14)/33)
                    worn+=.163*gauss((z-243-.33*x)/6.1)*gauss((u-75)/34)
                    worn+=.24*gauss((x+22+.55*(abs(y)-205))/9.)*gauss((z-267)/17)
                    return min(.85,worn)*(.85+.14*cos(y*.098+x*.072+z*.123)+.12*sin(z*.23-y*.093))
                values=[rub(p) for p in self.verts]
            wear.data.foreach_set('value',values)
        data.update()
        ob = bpy.data.objects.new(self.name,data)
        station.col.objects.link(ob)
        if head:
            ob.parent = station.head
        else:
            ob.location = station.origin
        if deform:
            animate_pressure(ob,self.verts,deform,station)
        return ob

    def grid(self,rows,m,wrap=True,cap=True,flip=False,close=False):
        """Row tangent across cross section, then longitudinal tangent."""
        n = len(rows[0])
        start = len(self.verts)
        for row in rows:
            self.verts.extend(row)
        for j in range(len(rows) if close else len(rows)-1):
            a,b = start+j*n,start+(j+1)%len(rows)*n
            for i in range(n if wrap else n-1):
                k = (i+1)%n
                f = (a+i,a+k,b+k,b+i)
                self.face(f[::-1] if flip else f,m if isinstance(m,str) else m(j,i))
        if cap and wrap and not close:
            for end in (0,1):
                a = start+end*n*(len(rows)-1)
                f = tuple(range(a,a+n))
                self.face(f if end!=flip else f[::-1],m if isinstance(m,str) else m(0,0),True)

    def tube(self,path,r,m,n=8,hint=None,profiles=None,cap=True,roundness=1.0):
        """Swept section with a parallel-transported or preferred width axis."""
        if self.hidden:
            n=max(4,round(n*.625))
        ps = [V(p) for p in path]
        rows=[]
        u=None
        for i,p in enumerate(ps):
            t = (ps[min(i+1,len(ps)-1)]-ps[max(0,i-1)]).normalized()
            if hint is not None:
                u = V(hint)
            if u is None or abs(u.dot(t))>.999:
                u = X if abs(t.x)<.7 else Y
            u = (u-t*u.dot(t)).normalized()
            v = t.cross(u)
            a,b = profiles[i] if profiles else (r,r)
            rows.append([p+u*(a*power(cos(tau*j/n),roundness))+v*(b*power(sin(tau*j/n),roundness)) for j in range(n)])
        self.grid(rows,m,cap=cap)

    def lathe(self,p,d,profile,m,n=24,ratio=1.,hint=None,annular=False):
        if self.hidden: n=max(8,round(n*.61))
        d = V(d).normalized()
        u = V(hint) if hint is not None else (X if abs(d.x)<.7 else Y)
        u = (u-u.dot(d)*d).normalized()
        v = d.cross(u)*ratio
        rays = [u*cos(tau*j/n)+v*sin(tau*j/n) for j in range(n)]
        self.grid([[V(p)+d*h+w*r for w in rays] for h,r in profile],m,close=annular)

    def cyl(self,p,d,r,l,m,bevel=.6,n=20):
        a = min(l*.42,bevel,r*.5)
        b = l*.5
        self.lathe(p,d,[(-b,r-a),(-b+.3*a,r-.3*a),(-b+a,r),(b-a,r),(b-.3*a,r-.3*a),(b,r-a)],m,n)

    def box(self,p,dims,m,b=2.,axes=(X,Y,Z),corners=2):
        if self.hidden: corners=1
        u,v,w = axes
        a,c,h = (t*.5 for t in dims)
        b = min(b,a*.9,c*.9,h*.9)
        rows=[]
        for z,rr in ((-h,.01),(-h+.29*b,.707*b),(-h+b,b),(h-b,b),(h-.29*b,.707*b),(h,.01)):
            row=[]
            for q,(i,j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for k in range(corners+1):
                    t = (q+k/corners)*pi/2
                    row.append(V(p)+w*z+u*(i*(a-b)+rr*cos(t))+v*(j*(c-b)+rr*sin(t)))
            rows.append(row)
        self.grid(rows,m)

    def loft(self,sections,m,n=40,steps=3,shape=.86,wrinkle=None,angles=None):
        # section = height, fore/aft centre, lateral centre, half depth, half span
        rows=[]
        for z,x,y,a,b in spline(sections,steps):
            row=[]
            for t in (angles if angles is not None else (tau*i/n for i in range(n))):
                p = V((x+a*power(cos(t),shape),y+b*power(sin(t),shape),z))
                row.append(wrinkle(p,t) if wrinkle else p)
            rows.append(row)
        self.grid(rows,m)
        return rows

    def stitches(self,path,r,m,stride=5,length=.65):
        pts = [V(p) for p in path]
        rest=0.
        for a,b in zip(pts,pts[1:]):
            delta=b-a
            d=delta.length
            if d<.001:
                continue
            delta.normalize()
            while rest<d:
                self.tube([a+delta*rest,a+delta*(rest+stride*length)],r,m,4,cap=False)
                rest += stride
            rest -= d

class Pilot:
    def __init__(self,s,col,mats):
        self.s,self.side = s,('Port' if s<0 else 'Starboard')
        self.col,self.mats = col,dict(mats)
        if s>0: self.mats['suit']=mats['russet']
        self.rng = random.Random(SEED+s)
        self.origin = V((ORIGIN_X,s*base.PILOT_Y,0))
        self.back = (base.SEAT_BACK_X-ORIGIN_X)*1000
        self.seatx = (base.SEAT[0]-ORIGIN_X)*1000
        self.seatz = base.SEAT[2]*1000
        self.hz = base.HEAD[2]*1000
        self.pivot = (base.EAR-self.origin)*1000 if s>0 else V((0,0,self.hz-14))
        self.head = bpy.data.objects.new(NAME+self.side+('_EAR' if s>0 else '_Nod'),None)
        self.head.empty_display_size=.015
        col.objects.link(self.head)
        for frame,delta in (base.EAR_KEYS if s>0 else [(f,V(p)*.001) for f,p,*a in NOD]):
            self.head.location = self.origin+self.pivot*.001+V(delta)
            self.head.keyframe_insert('location',frame=frame)
        if s<0:
            for frame,p,pitch,yaw in NOD:
                self.head.rotation_euler = (radians(pitch*.16),radians(pitch),radians(yaw))
                self.head.keyframe_insert('rotation_euler',frame=frame)
        else:
            for frame,w in GLANCE:
                self.head.rotation_euler.y = radians(GLANCE_PITCH*w)
                self.head.keyframe_insert('rotation_euler',index=1,frame=frame)
        self.head.animation_data.action.name=self.head.name+'_Inclination'

    def group(self,name):
        return Geometry(self,name)

    def lean(self,p):
        x,y,z=p
        if self.s<0:
            # Keep SHOULDER still for REACH
            return V((-9,5,-5))*ease((z-35)/270)*(1-ease((y-80)/64))
        w=ease((z+185)/384.)
        return V((-42,-7,-8+min(6,x*.059)))*w

    def neck(self,p):
        reach = V((-40,-8,-13) if self.s>0 else NOD_LIMIT)
        return self.lean(p).lerp(reach,ease((p[2]-270)/85.))

    def sleeve(self,p):
        d=self.lean(p)*ease((p[0]+168)/141.)
        if self.s>0:
            # Cloth drags up and out of the elbow on the intake of breath.
            q=gauss((p[2]-65)/99.)*ease((p[0]+140)/110.)
            d+=V((3.8,1.3*sin(.049*p[2]+.02*p[0]),4.4))*q
            if p[1]<-150:
                # Slack moves up on the bent arm and pulls a crease
                # diagonally across the back of the sleeve. Fade out at
                # the zipper tape, which travels with the whole panel.
                x,y,z=p
                edge=ease((-y-214)/38)
                dist=z-25-.58*(x-42)
                pinch=(4.8*gauss(dist/13)-3.3*gauss((dist-13)/8))
                cap=gauss((x-36)/33)*gauss((z-235)/52)
                curl=(4.9*gauss((z-230+.69*(x-30))/11)-2.4)*cap
                takeup=gauss((z-155-.44*(x-23))/17)*gauss((x-20)/31)
                d+=V((.36,-1,.24))*(edge*(pinch-4.5*takeup)+curl*ease((-y-169)/45))
                d.z+=5.1*edge*gauss((z-50)/89)
        return d

    def pinch(self,p):
        x,y,z=p
        u=-self.s*y-143
        pull=gauss((z-224)/62)*gauss((u-1)/44)*ease((x-26)/57)
        d=z-238+(u+3)*.54
        return V((3.4*crest(d,12.),-self.s*1.7,3.5*sin(.064*d)))*pull

    def strap(self,p):
        # Loaded span from shoulder to seat. Feed webbing from the roller.
        return self.lean(p)*(1-clamp((p[0]-5)/160.))

def chassis(a):
    g=a.group('Seat_post')
    floor=base.FLOOR*1000
    x=a.seatx
    g.box((x,0,-676),(282,325,49),'frame',6)
    g.cyl((x,0,-551),Z,104,236,'tool',5)
    g.cyl((x,0,-522),Z,113,99,'frame',4)
    g.box((x,0,-430),(352,364,51),'frame',9)
    for j in SIDES:
        y=(a.s*abs(base.RAIL_Y[1 if j==-a.s else 0])-a.origin.y)*1000
        g.box((x,y,floor+13),(332,34,26),'tool',3)
        g.box((x,y,floor+31),(276,23,17),'frame',2)
        for k in SIDES:
            g.box((x+k*112,y*.5,-678),(43,abs(y)+4,42),'tool',4)
            g.cyl((x+k*130,y,-675),Z,9,9,'bright',.8,8)
        g.box((x+126,j*201,-316),(78,25,188),'frame',11)
        for d,r,l,mat in ((209,50,16,'frame'),(218,36,8,'tool'),(224,24,6,'case'),(228,13,3,'brass' if j==1 and a.s<0 else 'tool')):
            g.cyl((x+120,j*d,-241),Y,r,l,mat,1.1,24)
    g.emit()

def cushion(a):
    g=a.group('Cushion')
    x,z=a.seatx,a.seatz
    half = base.SEAT_W*500
    g.box((x,0,z-98),(450,half*2-8,34),'frame',10)
    def hollow(p,t):
        p.z -= (15+2*a.s)*ease((p.z-z+44)/41)*gauss((p.x-x-23)/143.)*gauss(p.y/152.)
        return p
    rings=g.loft([(z+dz,x+u,0,l,half-k) for dz,u,l,k in
            ((-88,0,208,17),(-80,0,224,7),(-52,0,236,1),(-22,-1,232,3),(-4,-2,220,11),
             (1,-2,188,36),(0,-1,137,79),(0,0,74,145),(0,0,12,219))],'hide',N_SEAT,2,.33,hollow)
    g.tube(rings[4]+[rings[4][0]],2,'piping')
    g.stitches([p+Z*1.94 for p in rings[4]],.41,'thread',6)
    g.emit()

def bolster(a,j):
    g=a.group(('Inner' if j==-a.s else 'Outer')+'_bolster')
    b=a.back
    top=316 if a.s<0 else 303
    inner=j==-a.s
    rng=random.Random(SEED+53*j)
    # Randomly spaced families of short and longer stress marks. A
    # family begins at the seam and runs out into the flatter side.
    wrinkles_at=[]
    if inner:
        for zc,number,slope in ((91,2,-.22),(138,2,.54),(193,3,-.38),
                                (239,3,.52),(266,2,-.24)):
            for k in range(number):
                wrinkles_at.append((zc+6*a.s+10.3*k+rng.uniform(-5.3,4.6),
                           slope+rng.uniform(-.22,.21),rng.uniform(4.6,10.3),
                           rng.uniform(.64,1.5),rng.uniform(5,27)))
    def wrinkles(p,t):
        x,y,z=p
        # Compression at the stitching and a dent from climbing into the seat.
        q=(z-top+67+13*sin(t+.31*j)+j*a.s*4)
        kink=gauss(q/6.8)-.58*gauss((q-8)/5.6)
        d=gauss((x-b+2)/23)*gauss((z-168)/31)
        r=.91*sin(z*.057+4.1*t)*sin(2*t+z*.013)+.49*sin(z*.113+1.85*t+j)
        r+=gauss((z-233)/53)*(1.6*sin(5*t+z*.036)+.58*sin(8*t+z*.14))
        r-=2.16*kink+4.1*d*(1 if j==-a.s else .41)
        line=z-193.-.29*(x-b)-j*a.s*3
        r+=(2.1*gauss(line/7.)-1.3*gauss((line-7)/6.2))*gauss((x-b-7)/22.)
        r-=1.2*gauss((sin(t)*j-.708)/.13)*ease(cos(t)*3)
        if inner and z>48 and sin(t)*j>.15:
            # Draw tension inwards, strongest on the crown where light
            # skims the rolled binding. Let arcs dwindle towards the back.
            for h,slope,width,amp,centre in wrinkles_at:
                u=x-b-centre
                q=z-h-slope*u-.0039*u*u-.7*sin(.24*u+h)
                r-=amp*(gauss(q/(.58*width))-.53*gauss((q-width*.68)/width))*gauss(u/22.)
            r+=.44*sin(7*t-.128*z)*sin(4*t+.19*z)*gauss((z-214)/93)
        p+=V((cos(t),sin(t),0))*r
        return p
    sections=[(z,b+dx,j*dy,rx,ry) for z,dx,dy,rx,ry in
               ((-285,-24,190,27,13),(-170,-24,192,47,32),(10,-29,185,50,34),
                (125,-20,169,47,31),(184,-13,158,45,29),(235,-1,147,43,25),
                (top-37,8,134,39,21),(top-17,14,122,28,18),(top-7,17,115,8,9))]
    if inner:
        sections=[p for k,p in enumerate(spline(sections,18))
                  if k%3==0 or (k>41 and k<131 and (a.s>0 or k%2==0))]
    rings=g.loft(sections,'boxing',36,1 if inner else 6,.72,wrinkles)
    # This part rubs when climbing in. Thin separate welt and broken-up seam.
    def track(zidx,c,offset):
        k=int(c)
        f=c-k
        p=rings[zidx][j*k].lerp(rings[zidx][j*(k+1)],f)
        n=(p-rings[zidx][j*(k-18)]).normalized()
        return p+n*offset
    seam=[track(i,5.1+.076*sin(row[0].z*.098),.94) for i,row in enumerate(rings)]
    g.tube(seam,1.96,'piping',6)
    g.stitches([track(i,5.98,1.37) for i in range(len(rings))],.54,'thread',5.7,.76)
    if inner:
        for start,length in [(163,8),(228,7),(259,6)]:
            idx=min(range(len(rings)),key=lambda i: abs(seam[i].z-start))
            points=[track(i,5.25,2.69) for i in range(idx,idx+length)]
            g.tube(points,.57,'thread',4,cap=False)
    if j<0 and a.s>0:
        # Darned corner, slightly askew piece let into the shoulder binding.
        # Soft bias-cut tab. On the squeezed corner its top edge has
        # crept upwards. The outer cloth parts slightly over an old cut.
        start=min(range(len(rings)),key=lambda i: abs(seam[i].z-231))
        patch=[]
        for i in range(18):
            v=i/17.
            strip=[]
            for k in range(10):
                u=k/9.
                curve=(u-.5)*2
                c=5.89+3.89*u-.87*v+.175*sin(3*v+.46)
                c-=.38*curve*abs(2*v-1)**7
                p=track(start+i,c,1.25+.55*sin(k*.73+i*.34))
                p.z+=2.29*sin(3.1*u+.55)+1.22*sin(8*u)*gauss((v-.76)/.32)
                p.y-=.82*gauss((v-.4+u*.29)/.11)
                strip.append(p)
            patch.append(strip)
        g.grid(patch,'tape',False,False,flip=True)
        edges=patch[0]+[p[-1] for p in patch[1:]]+patch[-1][-2::-1]+[p[0] for p in patch[-2::-1]]
        g.tube(edges,.89,'edge',6)
        g.stitches([pt+V((.42,-.83,.21)) for pt in edges],.54,'lint',4.8,.68)
        # Four crossed stitches in old waxed thread. Fray the cut end.
        for i in (4,6,9,11):
            g.tube([patch[i][0],patch[i+1][1]+V((.45,-1.3,.29)),
                    patch[i+1][3]+V((.52,-1.19,.38)),patch[i+2][4]],.61,'thread',5)
        for k in range(5):
            g.tube([edges[k],edges[k]+V((1.65,-1.23,2.9)),edges[k]+V((.56,-1.73,5.1+k*.55))],.24,'thread',4,cap=False)
    ob=g.emit()
    def hand_rub(p):
        x,y,z=p
        q=x-b-.135*(z-183.)
        d=z+a.s*9-.38*q
        palm=.91*gauss((d-180)/74)*gauss((q-13)/32)
        fingers=.52*gauss((d-243)/38)*gauss((q-29)/18.)
        return min(1.,palm+fingers)*(.98 if j==-a.s else .33)
    def dry(p):
        x,y,z=p
        u=x-b-.11*(z-184.)
        return max(.71*gauss((u-5)/21)*gauss((z-190+.17*u)/34),
                   .64*gauss((u-23)/21)*gauss((z-263-.48*u)/26)) if inner else 0.
    ob.data.attributes.new(NAME+'Abraded','FLOAT','POINT').data.foreach_set('value',[dry(p) for p in g.verts])
    grip=ob.data.attributes.new(NAME+'Burnish','FLOAT','POINT')
    grip.data.foreach_set('value',[hand_rub(p) for p in g.verts])

def chair(a):
    g=a.group('Seat_back')
    b = a.back
    top = 316 if a.s<0 else 303
    def shape(p,t):
        p.z -= ease((p.z-211)/84)*(p.y/165.)**2*13
        p.x += (.011*a.s*p.y + 1.75*sin(p.y*.037+p.z*.035)*cos(p.z*.069)) + .049*p.z
        return p
    rings=g.loft([(z,b+u,0,l,w) for z,u,l,w in
            ((-339,-7,45,168),(-294,-5,60,201),(-178,3,58,218),(-40,4,57,209),
             (95,3,55,190),(190,1,50,168),(top-47,1,45,151),(top-14,2,38,143),
             (top-2,0,26,131),(top,0,6,118))],'hide',N_SEAT,4,.35,shape)
    for j in SIDES:
        bolster(a,j)
    a.chair_skin=BVHTree.FromPolygons(g.verts,g.faces)
    for idx in (5,N_SEAT-5):
        seam=[row[idx] for row in rings]
        g.tube(seam,2.25,'piping')
        g.stitches([p+X*1.9 for p in seam],.36,'thread',5.5)
    g.tube(rings[-8]+[rings[-8][0]],1.85,'piping')
    g.stitches([p+Z*1.6 for p in rings[-8]],.35,'thread',5)
    g.cyl((b+58,0,top-37),Y,10,274,'tool',1.2,32)
    for j in SIDES:
        g.box((b+54,j*131,top-36),(24,12,30),'frame',3.1)
        g.cyl((b+56,j*137,top-37),Y,6,5,'bright')
        for k in range(5):
            r=a.rng
            p=rings[-8][N_SEAT//4*j]+V((r.uniform(-2,2),j,r.uniform(-1,1)))
            g.tube([p,p+V((1,j*1.5,-2)),p+V((r.uniform(-4,3),j*r.uniform(1,5),r.uniform(-9,-2)))],.17,'thread',4)
    g.emit()

def map_pocket(a):
    g=a.group('Elastic_map_pocket')
    b=a.back
    def fold(u,v):
        # Bracketed tight at both sides. Project to the curved vinyl beneath,
        # leaving space under the shirring for both tails of the harness.
        y=u*(171-6*v)
        z=-237+305*v-(11+a.s*3)*(1-u*u)+1.13*sin(7*u+a.s)
        hit=a.chair_skin.ray_cast(V((b+160,y,z)),-X,202.)[0]
        back=hit.x if hit is not None else b+44.
        p=18*u+1.05*sin(6*u+3*v)+a.s
        gathers=(4.2*cos(4.1*p)+1.7*sin(6.3*p-4*v)+1.2*sin(2.2*p+3*v))*gauss((v-.945)/.051)
        wrinkle=(5*sin(p)+4*sin(p*1.65+v*3))*gauss((v-.71)/.30)
        pull=gauss((v-.83)/.17)*(5*gauss((u-.63+a.s*.11)/.05)-4*gauss((u-.68+a.s*.11)/.041))
        opening=17.6+5.9*sin(3*v+.2*a.s)+2.1*gauss((v-.94)/.049)
        opening-=3.36*gauss((v-.875)/.025)
        loosen=ease((1-abs(u))/.134)*ease(v/.092)
        x=back+1.45+loosen*(opening+wrinkle+gathers+pull)
        return V((x,y,z))
    vs=[k*.04 for k in range(21)]+[.824,.85,.87,.888,.90,.92,.94,.96,.98,1.]
    rows=[[fold(i/43-1,v) for i in range(87)] for v in vs]
    g.grid(rows,'boxing',False,False)
    rim=[p-X*2.6-Z*.4 for p in rows[-1]]
    g.grid([rows[-1],rim,[p-X*2-Z*11 for p in rim]],'hide',False,False)
    # One folded slip held in the dark behind the original elastic.
    # Its corner protrudes roughly 30 mm, just in view at the head.
    if a.s>0:
        card=[]
        for v in (-8,-1,6,14,24,29):
            row=[]
            for u in (-23,-18,-12,-6,0,8,14,20,23):
                row.append(V((b+72+1.4*cos(u*.13)+v*.094,
                             -125+u-.095*v,60+v+u*.12-.94*cos(u*.17))))
            card.append(row)
        g.grid(card,'stock',False,False)
        g.tube(card[-1],.68,'stock',5)
        g.tube([r[0] for r in card],.54,'stock',4)
        g.tube([r[-1] for r in card],.46,'stock',4)
        for z1 in (11.,15.,21.):
            g.tube([V((b+72.42+1.4*cos(u*.13)+z1*.094,-125+u-.095*z1,
                      60+z1+u*.12-.94*cos(u*.17))) for u in range(-18,20,4)],.34,'thread',4)
        pin=V((b+79,-131,72))
        g.tube(spline([pin+V(p) for p in ((-7,-4,-6),(-7,-4,16),(-5,0,18),
                (1,3,14),(10,3,-4),(8,-1,-8),(4,-3,0),(0,-3,9))],3),.74,'tool',6)
    # A soft double run across the top of the elasticated section.
    for k in (0,-1):
        g.tube([row[k] for row in rows],2.51,'piping')
    g.tube(rows[0],1.8,'piping',6)
    for row in (rows[-8],rows[-1]):
        g.tube(row,1.9,'piping',7)
        g.stitches([p+1.9*X for p in row],.4,'thread',5.3)
    for i in range(N_STUDS):
        u,v=((-1,.96),(1,.96),(-1,.49),(1,.49),(-1,.04),(0,.0),(1,.04))[i]
        g.cyl(fold(u,v),X,4.5,6,'tool',1.3,14)
    g.emit()


def trousers(a):
    """One continuous bent profile per leg. Lay the hands on the resulting
    knee surfaces rather than assuming they are both at the same height."""
    g=a.group('Seated_coverall')
    for j in SIDES:
        shift=(4*a.s-4*j)
        rows=[]
        visible=(a.s<0 and j>0)
        around=N_LEG*2 if visible else 21
        steps=7 if visible else 3
        leg=spline([
            (-170,133,-611,55,54,-16),(-178,132,-589,60,60,-16),
            (-183,131,-564,54,54,-16),(-202,129,-502,59,59,-16),
            (-224,129,-430,64,61,-15),(-245,127,-364,58,61,-12),
            (-259,125,-308,60,62,-7),(-267,124,-270,66,67,3),
            (-262,123,-234,70,72,28),(-239,120,-205,74,78,57),
            (-209,116,-194,79,81,83),(-158,113,-194,85,82,91),
            (-87,105,-198,89,93,95),(-26,98,-202,94,101,95),
            (49,90,-211,94,98,93),(92,79,-210,85,84,89),(119,68,-199,46,52,91)],2*steps if visible else steps)
        for h,(x,y,z,w,r,tilt) in enumerate(leg):
            if visible and h%2 and not 9.5<h/(2*steps)<12.: continue
            k=(2 if visible else 4)*h/steps
            row=[]
            centre=V((x+shift*.36,(y+shift*.43)*j,z+shift*.48))
            t=radians(tilt)
            v=V((-cos(t),0,sin(t)))
            for i in range(around):
                theta=tau*i/around
                u=power(cos(theta),.90)
                q=power(sin(theta),.90)
                amount=gauss((k-9)/7.)+.52*gauss((k-23)/7.)+gauss((k-53)/6.2)
                pinch=sin(1.39*k+1.4*u+shift*.2)+.75*sin(2.01*k+1.85*q)
                ridge=amount*(4*pinch+1.37*sin(.34*k+6*theta))
                ridge+=2.6*gauss((k-37)/6.)*sin(k*.76-3.4*u)*(1-q)
                ridge+=2.5*gauss((k-49)/6.)*sin(k*.52+theta*5.8+shift)*gauss((u-.56)/.38)
                if visible:
                    # The elbow leaves the thigh at the inside of frame.
                    # Drag folds fan out towards the loaded belt beneath it.
                    t0=theta if theta<pi else theta-tau
                    a0=t0-.95
                    d=x+124+31*a0-16*sin(t0*2.3)
                    e=x+65-35*a0-9*sin(t0*3.)
                    ridge+=(5.7*gauss(d/13)-2.9*gauss((d-14)/8))*gauss(a0/.78)
                    ridge+=(7.9*gauss(e/12)-4.1*gauss((e+12)/8))*gauss((a0+.29)/.65)
                    ridge+=2.45*gauss((a0+.52)/.056)*gauss((x+77)/152)
                    # Fan of slack trapped by the lap belt.
                    angle=t0-1.23
                    # On the small triangle glimpsed under the elbow the
                    # warp folds one way where the pocket meets the belt,
                    # then doubles back as the body presses into the seat.
                    knee=t0-1.56
                    if k>36:
                        b=knee-.09*sin(3*knee)
                        ridge+=gauss(knee/.51)*(6.1*crest(x+175-32*b,10.2)
                              +6.8*crest(x+149-45*b,12.6)
                              +3.8*crest(x+137-47*b,7.7))
                        ridge+=4.6*gauss((knee-.33)/.37)*crest(x+178+34*knee,11.5)
                    for c,slope,hi in ((-102,-38,6.8),(-84,-31,8.7),(-47,26,6.1),(-20,44,4.4)):
                        ridge+=hi*crest(x-c-slope*angle+6*sin(t0*4),10.6)*gauss(angle/.59)
                p=centre+Y*(j*(w+ridge)*u)+v*((r+ridge)*q)
                # Spread and flatten the cloth in the cushion depression.
                h0=a.seatz-17*gauss((p.x-a.seatx-23)/143.)*gauss(p.y/152.)
                press=ease((k-37)/8.)*ease((-.17-q)/.665)
                p.z+=press*(h0-.59-p.z)
                row.append(p)
            rows.append(row)
        g.grid(rows,'suit',flip=j<0)
        if visible:
            # Follow a turned-down facing across the very top of the
            # thigh, disappearing under the forearm. No bright hardware.
            above=rows[steps*9:-steps*3]
            welt=[]
            for m in range(7,22):
                t=tau*m/around
                lip=-154+16*(t-1.56)
                band=[]
                tracks=[(p[m].x,p[m]) for p in above]
                for dx,dz in ((-10,-.5),(-8,.82),(-4,1.9),(-2,2.6),(0,1.9),(1,-.9)):
                    xp=lip+dx
                    i=max(0,min(len(tracks)-2,bisect_right([q for q,p in tracks],xp)-1))
                    q=tracks[i][1]
                    r=tracks[i+1][1]
                    pt=q.lerp(r,clamp((xp-q.x)/max(.02,r.x-q.x)))
                    band.append(pt+V((0.,cos(t),sin(t)))*dz)
                welt.append(band)
            g.grid(welt,'suit',False,False,flip=True)
            g.tube([p[4] for p in welt],.89,'seam',5)
            g.stitches([p[2]+Z*.42 for p in welt],.38,'fold',4.71)
            fell=[row[4] for row in rows[steps*7:-steps*2]]
            g.tube(fell,1.52,'welt',6)
            g.stitches([p+Y*1.63 for p in fell],.39,'fold',5.1)
        path=[p[around//2] for p in rows[steps*4:-steps*2]]
        g.tube(path,1.46,'welt',6)
        g.stitches([p-Y*j*1.49 for p in path],.32,'fold',5.4)
    a.lap=BVHTree.FromPolygons(g.verts,g.faces)
    g.emit()
    # The chair is back on the rails. Shoes are tucked below the pan.
    shoes=a.group('Heels')
    for j in SIDES:
        h=base.FLOOR*1000
        y=j*(132+5*a.s*j)
        shoes.loft([(h+z,x,y,depth,w) for z,x,depth,w in
                    ((0,-226,114,47),(14,-226,116,52),(26,-226,108,50),
                     (53,-211,88,48),(90,-176,56,44),(129,-170,51,45))],
                     'pad',24,2,.66)
        shoes.box((-159,y,h+8),(91,83,16),'rubber',6)
    shoes.emit()


# Creases radiating from the pressure of the belt and the shoulder seam.
# Height, distance off spine, direction, length scale, width and rise in mm.
PLEATS=(
    (273,149, -.55,27,6.3,4.9), (259,148, -.41,33,5,3.5),
    (240,139, -.54,44,8.8,7.9), (219,154,-.31,38,6,5.2),
    (233,96, .68,32,9.7,5.4), (209,111,.73,42,7.3,4.9),
    (188,153, .27,31,8,5.6), (163,153, .44,37,11,8.2),
    (129,151,.49,41,8,5.7), (80,146,-.42,40,13,6.1),
    (41,142,-.31,49,10,5.9), (-38,146,.47,38,11.1,7.1),
)
def crest(d,w):
    return gauss(d/w)-.77*gauss((d-w*1.13)/(w*.71))

def coverall(a):
    g=a.group('Twill_back')
    def folds(p,t):
        x,y,z=p
        # Bias the long folds toward the underarms, with excess material
        # taken up by the strap. Crushed twill rises just at its edges.
        r=sin(t)
        h=z+22*sin(2*t)+4*cos(t*5+a.s)
        b=8*gauss((h+102)/16)+7*gauss((h+55)/18)-3*gauss((h+77)/10)
        b+=3.3*sin(.090*h+1.5*sin(2*t))*gauss((h-60)/110)*abs(r)
        b+=1.2*sin(t*12+z*.038+a.s)+2*sin(5*t-z*.027)
        b+=5*gauss((h-179+20*abs(r)-37*cos(t))/10)*abs(r)
        p+=V((cos(t),r,.25))*b
        t0=abs(p.y)-115+3*sin(.027*x+a.s)
        h1=ease((z-196)/80)
        ridge=(4.3*gauss((t0-31)/7)+3.6*gauss((t0+29)/7)-4.5*gauss(t0/23.))
        pull=(3.45*gauss((x-39-a.s*10+.49*t0)/9)-2.3*gauss((x-53+.42*t0)/7)
              +2.6*sin(.073*x+.112*t0))*gauss((abs(t0)-39)/19)
        p.z+=h1*(ridge+pull)
        if a.s>0:
            across=-y-157-.2*x
            p.z+=4.6*gauss(across/16.)*gauss((x+3)/31.)*ease((z-236)/39)
        if -a.s*y>30 and x>-23:
            off=-a.s*y
            load=ease((x+23)/63)*ease((off-38)/38)*ease((310-z)/31.)
            excess=0.
            for k,(high,from_spine,slope,length,width,rise) in enumerate(PLEATS):
                d=off-from_spine
                if a.s<0:
                    slope*=-.82 if k%3 else .63
                    high+=9*sin(2.3*k)
                h=z-high-slope*d+.0034*d*d+2.5*sin(.087*off+.031*z)
                excess+=rise*crest(h,width)*gauss(d/length)
            # Long crease underneath the press of the harness and one
            # smaller overturned fold where the arm is sewn in.
            dif=off-112-.24*(267-z)-5.3*sin(.044*z+a.s)
            excess+=gauss((z-242)/54.)*(5.1*crest(dif,9)+4*crest(dif+19,7.5))
            puck=(t if t<pi else t-tau)*-a.s-.864
            excess+=gauss(puck/.13)*(1.77*sin(z*.23+.54*a.s)+1.21*cos(z*.43))
            extra=excess*load
            p+=V((cos(t),r*.79,ease((z-209)/72))).normalized()*extra
            # Press small waves into the cloth next to the strap. The
            # pressure hollow itself is sampled by the webbing above.
            p.z+=(4.1*crest(1.0*x+.32*off-86,7.5)+2.4*crest(x+.43*off-78,6.1))*h1*gauss((off-144)/31)

        return p
    x,y,z=(base.SHOULDER-V((ORIGIN_X,-base.PILOT_Y,0)))*1000
    sections=[(-310,30,0,71,111),(-293,23,-3,103,153),(-236,18,-3,117,174),
            (-161,21,-6,104,162),(-82,25,-3,107,151),(-28,19,-4,114,159),
            (53,13,-4,120,160),(117,10,-4,126,169),(178,7,2,123,184),
            (z,x,3,110,y+7),(256,10,3,91,190),(276,12,2,78,157),
            (292,10,5,70,110),(304,9,3,64,78),(311,11,1,53,59)]
    angles=[k*tau/N_SHIRT for k in range(N_SHIRT)]
    angles=sorted(angles+[(-a.s*tau*(k+.5)/N_SHIRT)%tau for k in range(3,22)])
    rings=g.loft(sections,'suit',N_SHIRT,6,.8,folds,angles)
    # Shoulder/back seam. The lapped cloth is a low flattened ridge,
    # with a turned edge and a pair of stitched lines, not a painted stripe.
    a.torso_skin=BVHTree.FromPolygons(g.verts,g.faces)
    # Follow a reinforced seam, run it all the way under the turned collar.
    for j in SIDES:
        idx=angles.index((j*11%N_SHIRT)*tau/N_SHIRT)
        seam=[row[idx] for row in rings[21:]]
        if j==a.s:
            g.tube(seam,1.05,'welt',6)
            edge=[row[idx].lerp(row[idx-j],.49)+V((.67,.53*j,.49)) for row in rings[21:]]
            g.stitches(edge,.36,'fold',4.8)
            continue
        lap=[]
        for k,row in enumerate(rings[21:]):
            p=row[idx]
            cross=(row[idx+1]-row[idx-1]).normalized()
            along=(seam[min(k+1,len(seam)-1)]-seam[max(0,k-1)]).normalized()
            up=cross.cross(along).normalized()
            lift=2.45+.37*sin(k*2.08+j)
            lap.append([p+cross*u+up*(v*lift) for u,v in
                        ((-5.7,-.38),(-5.5,.25),(-4.5,.99),(-3.5,.76),
                         (0,.58),(2.8,.74),(4.,.91),(4.9,.42),(5.,-.3))])
        g.grid(lap,'suit',False,False)
        g.tube([r[2] for r in lap],.87,'seam',5)
        for i in (3,6):
            g.stitches([r[i] for r in lap],.54,'tack',4.86,.71)
    g.emit(deform=a.lean)

def collar(a):
    """Two separate garments. A local change in roll exposes the shirt
    above one side of the folded red collar, as in the deck photograph."""
    for pale in (False,True):
        g=a.group('Shirt_fold' if pale else 'Turned_collar')
        dye,thread=('shirt','cotton') if pale else ('suit','fold')
        # Cross section starts inside, rolls over, drops to the outer edge,
        # doubles back. Pointed open front with a slip on one side.
        profile=([(0,0),(.02,.39),(.10,.71),(.43,.89),(.84,.98),(1.,1.0),
                  (1.04,.95),(1.,.85),(.89,.70),(.17,.08),(.11,-.20),(.16,-.75),
                  (1.1,-.84),(1.1,-.99),(.50,-1.01),(.16,-.96),(.02,-.76)]
                 if pale else
                 [(0,0),(.02,.42),(.16,.64),(.49,.84),(.82,.95),(.96,.99),
                  (1.,.97),(.99,.85),(.93,.79),(.38,.49),(.10,.04),(.08,-.28),
                  (.5,-.49),(.51,-.65),(.12,-.50),(.03,-.31),(.006,-.15)])
        rows=[]
        for i in range(N_COLLAR+1):
            t=(2*i/N_COLLAR-1)*(pi-(.31 if pale else .29))
            n=V((cos(t),sin(t),0))
            centre=V((10,0,0))
            # Outward turned point and one slightly creased side.
            u=sin(t*.98)
            jaw=gauss((abs(t)-2.45)/.60)
            peak=a.s*4.3*u+2.8*cos(3*t-.8*a.s)+1.4*sin(5*t+a.s)
            dogear=gauss((t+a.s*1.68)/.235)
            roll=gauss((t+a.s*1.86)/.57)
            slack=gauss((t-a.s*1.17)/.39)
            base_z=(327 if pale else 307)+peak+5.8*cos(t)-6*jaw
            radius=(69 if pale else 78)+1.9*cos(5*t+.44)+1.34*sin(7*t)+4*jaw
            length=(19+6*jaw+6*a.s*u if pale else 26+11*jaw+5*slack)
            spread=(8+8*jaw+2*slack if pale else 17+3*a.s*u+16*jaw+4*slack)
            row=[]
            for v,d in profile:
                r=radius+spread*d
                z=base_z-v*length
                if pale:
                    z+=5*roll+v*(4*dogear+2*slack-7*roll)-4*gauss((t+.91*a.s)/.48)
                    r+=3.2*sin(6*t+a.s+.9*v)*jaw+5*dogear+2*sin(t*3-2*v)
                    # The folded edge of the shirt is crushed obliquely
                    # between the neck and one side of the red collar.
                    q=t*a.s+(1.19 if a.s>0 else 1.43)-.18*v
                    pinch=gauss((q+.16)/.16)-.98*gauss(q/.106)
                    r+=3.25*pinch+1.96*gauss((q-.18)/.13)
                    z+=2.1*pinch+(1.1-4*v)*gauss((q-.19)/.4)+1.4*sin(10*t+1.1*v)
                    r+=1.6*sin(8*t+1.8*v+a.s)*gauss((q-.41)/.43)
                    # Trapped fabric at the back bows into one long oblique
                    # crease and a short gullied fold adjacent to the strap.
                    gully=t*a.s+(.47 if a.s>0 else 1.07)-v*.16
                    r+=3.1*crest(gully,.14)+1.98*crest(gully+.38,.16)
                    z+=3.2*crest(gully+.05,.18)-3.37*gauss((gully-.58)/.47)
                    z+=1.64*gauss((v-.73)/.17)*sin(12*t+.65)
                    r+=1.37*gauss((v-.25)/.16)-1.43*gauss((v-.67)/.12)
                    r+=.84*sin(18*t+.3+v)*gauss((t+.58*a.s)/1.14)
                    if a.s<0:
                        z-=4.75*gauss((t-1.12)/.66)
                        r+=3.1*v*gauss((t-1.)/.84)
                else:
                    r+=7*roll+v*2*sin(9*t+2*v)+v*2*slack
                    z+=3*dogear-5*roll+v*2*sin(t*7+v)
                    z+=(7.6*gauss((a.s*t+.93+.14*v)/.25)-3*gauss((a.s*t+1.39)/.17))
                # Ease points back into the front band.
                z+=7*v*ease((abs(t)-2.68)/.15)
                row.append(centre+n*r+Z*z)
            rows.append(row)
        g.grid(rows,dye)
        hem=[row[5] for row in rows]
        g.tube(hem,.76 if pale else 1.16,dye if pale else 'welt',6)
        seam=[p[4].lerp(p[3],.1)+(p[4]-p[15]).normalized()*.53 for p in rows]
        g.stitches(seam,.29 if pale else .37,thread,4.3)
        if pale:
            # The topstitch catches only where it rises out of the creases.
            g.tube([row[2] for row in rows],.89,'cotton',5)
            g.tube([row[4] for row in rows],1.29,'cotton',5)
            g.stitches([row[3]+Z*.55 for row in rows],.46,'cotton',4.75,.7)
        ob=g.emit(deform=a.neck)
        if pale:
            weights=[]
            for k,row in enumerate(rows):
                strength=.84+.12*sin(.37*k+.5*a.s)+.065*sin(.74*k)
                weights.extend([strength*h for h in
                    (1.,.87,.52,.15,.08,.22,.39,.62,.65,.74,.8,.8,.85,.9,.96,.99,1.)])
            weights.extend([0.]*(len(g.verts)-len(weights)))
            ob.data.attributes.new(NAME+'Facing','FLOAT','POINT').data.foreach_set('value',weights)

# Millimetres down sleeve, angular centre from rear seam, angular reach,
# slope, half width, loft. Folds turn in towards the elbow rather than
# travelling in rings around the arm. The low cuff gathers opposite the bend.
DRAG_FOLDS=(
    (27,1.53,.64, 12, 7,3.6), (39,.61,.54,-24, 7.5,4.3),
    (63,1.69,.95,-28,10.,4.6), (76,1.87,.58,-31, 6.,2.2),
    (91,.75,.87, 33,11.5,5.7), (116,.94,.56, 31, 6.2,2.8),
    (124,2.02,.63,-40,10.,4.3), (139,.51,.71, -20, 9.3,3.8),
    (182,1.84,1.06, -38,14,6.8), (199,1.94,.62,-32, 6,4.4),
    (211,.71,.81, 23,12,5.8), (229,1.01,.46,22,7.5,3.6),
    (249,1.62,.96,-20,13,7.8), (268,1.57,.87,-32,8,4.2),
    (279,2.52,.68,19,11,5.), (296,.95,1.1,29,10,6.3),
    (324,1.82,1.2,-14,12.,6.6), (347,1.94,.9,-20,8,4.1),
    (369,1.19,.95,22,9,4.5), (409,1.69,1.2,12,9,3.7),
    (451,.1,1.47,-10,6.8,3.8), (453,2.12,1.53,11,7,4.9))
# Folds from the rear armhole seam towards the pocket facing. The ends
# of each pair converge on the seam, leaving the outer cap fairly plain.
ARMHOLE_FOLDS=(
    (39,.94,.74, 29,7.5,4.6), (55,.93,.67,21,6.1,2.85),
    (97,.33,.51,-28,9,4.1), (148,1.34,.61,33,9.5,4.7),
    (164,1.29,.49,26,6,3.4), (207,.46,.54,38,9.1,6.4),
    (17,1.08,1.1,-10,6.9,4.8),(36,1.9,.74,11,5.6,5.2),
    (64,.26,.34,27,7.4,5.3),(81,1.21,.72,-19,6.2,4.4),
    (126,.58,.48,-34,8.1,6.2),(168,.46,.53,-29,10,5.4),
    (235,.42,.73,30,8.7,7.4),(262,.93,.44,-25,7.5,4.8),
    (259,.95,.80, -37,10.3,5.4), (281,.72,.65,32,8.5,4.5))
ZIP_FRACTION=.302

def tension_sleeve(rows,steps):
    """The closed zip and its backing tape resist small ripples in the
    pocket. Tension the underlying twill too, feathering out into
    the unrestrained folds at either side of the two tapes.
    """
    count=len(rows[0])
    first=3*steps+1
    last=8*steps+4
    length=last-first
    for k in range(18 if steps>5 else 4):
        relaxed=[]
        for i in range(first,last):
            v=(i-first)/length
            theta=.53+1.46*ZIP_FRACTION+.077*(v-.5)
            falloff=ease((v+.02)/.146)*ease((1.016-v)/.096)
            row=[]
            for j,p in enumerate(rows[i]):
                offset=tau*j/count-theta
                a=.68*falloff*gauss(offset/.29)
                row.append(p.lerp((rows[i-1][j]+rows[i+1][j])*.5,a))
            relaxed.append(row)
        rows[first:last]=relaxed

def flying_pocket(a,g,rows,j,steps):
    """A flat left-sleeve pocket in the same red twill. The zip lives
    under a lapped edge. Small cadmium-plated pull, no patch or badge."""
    start=steps*3+1
    stop=steps*8
    def panel(u,v,offset=0.):
        # Follow the cut of the sleeve mesh. The mouth and corners are
        # sewn down, the belly stretches between the seams.
        n=len(rows[0])
        theta=.53+1.46*u+.077*(v-.5)
        w=theta*n/tau
        h=start+(stop-start)*v+.59*u
        iy=int(h)
        ix=int(w)
        def sample(i):
            return rows[i][ix].lerp(rows[i][ix+1],w-ix)
        p=sample(iy).lerp(sample(iy+1),h-iy)
        tangent=sample(iy+1)-sample(iy-1)
        transverse=rows[iy][ix+1]-rows[iy][ix-1]
        normal=transverse.cross(tangent).normalized()*(-j)
        loft=1.05+3.15*sin(u*pi)*sin(v*pi)
        loft+=1.24*sin(11*u+3*v)*sin(8*v)*sin(pi*u)
        # The outer layer bridges the hollow inside the arm. It buckles
        # at the end of the stiff tape and near the top corner.
        if a.s>0:
            a1=v+.33*(u-.52)-.095*sin(u*3.1)
            b1=v-.43*(u-.62)-.042*sin(8*u+.5)
            flutes=(5.6*gauss((a1-.22)/.063)+3.1*gauss((a1-.308)/.03)
                    +6.9*gauss((b1-.62)/.061)+4.8*gauss((b1-.77)/.049))
            loft+=flutes*ease((u-.29)/.26)*ease((1-u)/.31)*sin(pi*v)
            loft+=2.6*sin(19*u+3.4*v)*gauss((v-.11)/.088)*sin(pi*u)
        return p+normal*(loft+offset)
    ns=19 if steps>5 else 14
    nr=36 if steps>5 else 20
    surface=[[panel(i/ns,k/nr) for i in range(ns+1)] for k in range(nr+1)]
    g.grid(surface,'suit',False,False,flip=j>0)
    border=surface[0]+[r[-1] for r in surface[1:]]+surface[-1][-2::-1]+[r[0] for r in surface[-2::-1]]
    g.tube(border,1.84 if a.s>0 else 1.14,'seam' if a.s>0 else 'welt',6)
    if a.s>0:
        g.tube([panel(.054,i/nr,.83) for i in range(nr+1)],1.13,'seam',5)
        g.tube([panel(i/ns,.032,1.32) for i in range(ns+1)],1.41,'suit',6)
        for u in (.067,.933):
            g.stitches([panel(u,i/nr,1.42) for i in range(nr+1)],.42,'tack',4.82,.68)
    for u in (.044,.956):
        g.stitches([panel(u,i/nr,.38) for i in range(nr+1)],.29,'fold',4.)
    for v in (.032,.974):
        g.stitches([panel(i/ns,v,.43) for i in range(ns+1)],.32,'fold',4.)
    def line(u,lift=1.0):
        return [panel(u,.05+.87*i/nr,lift) for i in range(nr+1)]
    # Set back from the silhouette so the pull plays across cloth.
    zip_u=ZIP_FRACTION
    g.tube(line(zip_u,.85),2.65,'welt',7)
    g.tube(line(zip_u+.003,2.9),1.27,'tool',6)
    g.tube(line(zip_u-.036,2.03),2.34,'suit',7)
    g.tube(line(zip_u+.039,1.83),1.48,'suit',7)
    g.stitches(line(zip_u-.09,1.04),.34,'fold',3.8)
    # A few teeth catch between the seam allowance and the slider.
    g.stitches(line(zip_u,4.21),.89,'brass',2.58,.62)
    p=panel(zip_u,.114,4.1)
    u=(panel(zip_u+.10,.114,4.1)-p).normalized()
    v=(panel(zip_u,.168,4.1)-p).normalized()
    w=u.cross(v).normalized()*(-j)
    v=w.cross(u)
    g.box(p,(7.7,10.8,4.25),'tool',1.57,(u,v,w))
    axle=p+w*2
    g.tube([axle-u*2,axle+w*2.8-u*2,axle+w*2.8+u*2,axle+u*2],1.,'brass',7)
    d=(v*(-j)-u*.18-Z*.72).normalized()
    a0=axle+w*2
    loop_start=len(g.verts)
    for k in SIDES:
        g.tube([a0,a0+k*u*2.8+d*2,a0+d*14+k*u*3.5,a0+d*16],1.12,'tool',7)
    g.box(a0+d*13.5,(6.65,5.3,1.42),'spring',.64,(u,v,w))
    return loop_start,a0,w

def shoulder_turn(a,g):
    # Sew through the cap and the yoke. Follow the higher of the two
    # pieces, softening the roll at their junction. Both long edges
    # turn under the twill, and the ends are lost in the larger folds.
    arm=BVHTree.FromPolygons(g.verts,g.faces)
    def height(x,y):
        q=V((x,y,325.))
        hit=[skin.ray_cast(q,-Z,98.)[0] for skin in (arm,a.torso_skin)]
        return max([p.z for p in hit if p is not None] or [225.])
    seam=[]
    for k in range(23):
        x=-41.+4*k
        y0=-153.-14*ease((x+32)/48)-.026*max(0.,x-24)**2+1.2*sin(.05*x)
        row=[]
        for i,(dy,roll) in enumerate(((-15,-2.1),(-10,.28),(-6,1.84),(-4,2.6),
                                      (-2,1.54),(0,1.13),(3,1.9),(6,.55),(10,-2.3))):
            y=y0+dy
            z=height(x,y)
            arch=(height(x,y-4.5)+height(x,y+4.5))*.5-z
            z+=max(0.,arch)*.71+.82*roll+.23*sin(x*.51+dy*.07)
            z-=(1-ease(k/4.)*ease((22-k)/3.))*4.5
            row.append(V((x,y,z)))
        seam.append(row)
    g.grid(seam,'suit',False,False,flip=True)
    g.stitches([row[3]+Z*.26 for row in seam[3:-2]],.52,'fold',5.13,.82)
    g.stitches([row[6]+Z*.21 for row in seam[2:-2]],.39,'fold',4.92,.74)

def sleeve(a,j):
    g=a.group(('Left' if j<0 else 'Right')+'_relaxed_sleeve')
    out=a.s==j
    around=N_SLEEVE if not out else 28
    # Stations round the elbow. Keep the tucked inner arm out of the aisle.
    rest=[(10,138,259,12,11,.0),(9,163,273,34,28,-.15),
          (7,183,259,55,46,-.14),(7,192,236,66,58,-.08),
          (6,194,205,68,61,.03),(9,196,164,66,59,.04),
          (13,198,123,60,56,.06),(14,203,78,57,55,.03),
          (15,208,36,55,53,0),(15,211,-4,56,53,-.12),
          (9,211,-36,58,55,-.44),(-11,206,-63,59,56,-.87),
          (-38,195,-78,55,54,-1.22),(-73,181,-83,51,50,-1.45),
          (-108,168,-84,46,46,-1.54),(-137,157,-85,43,45,-1.56),
          (-152,150,-86,43,43,-1.56),(-165,146,-87,41,40,-1.56),(-174,143,-88,38,38,-1.56)]
    steps=7 if not out else 3
    prof=spline(rest,steps)
    h_total=[0.]
    for lo,hi in zip(prof,prof[1:]):
        h_total.append(h_total[-1]+(V(hi[:3])-V(lo[:3])).length)
    rows=[]
    # Cubic sections plus paired ridge and trough. Lose the strongest
    # compression behind the outseam so the outer silhouette stays relaxed.
    phase=3*a.s-4*j
    folds=DRAG_FOLDS if out else DRAG_FOLDS+ARMHOLE_FOLDS
    for k,(x,y,z,rx,ry,tilt) in enumerate(prof):
        h=h_total[k]/h_total[-1]*489.
        side_shift=(13 if out else -4)*gauss((h-263)/151)
        ctr=V((x+phase*gauss((h-301)/121),j*(y+side_shift),z+phase*gauss((h-240)/87)))
        breadth=V((cos(tilt),0,sin(tilt)))
        row=[]
        for i in range(around):
            t=tau*i/around
            u=cos(t)
            v=sin(t)
            fold=0.
            for height,mid,reach,slant,width,loft in folds:
                if abs(height-h)>106: continue
                d=t-mid
                if d>pi: d-=tau
                if d>reach*2.2 or d<-reach*2.2: continue
                q=(h-height-slant*sin(d)-6*d*d+phase*cos(mid*2)+1.55*sin(t*6+.036*h))/width
                fold+=1.07*loft*gauss(d/reach)*(gauss(q)-.73*gauss((q-1.14)/.72))
            # Bias cut deltoid. Fan out from the junction of the seams.
            fold+=gauss((h-85)/70)*(2.65*cos(7*t+.02*h)+1.36*sin(11*t-h*.011))
            if not out:
                # One diagonal runs down from the shoulder seam and
                # bifurcates where the cloth is sewn into the placket.
                edge=t-.22-.013*h
                fold+=gauss((h-51)/34)*(4.24*gauss(edge/.17)-3.72*gauss((edge-.19)/.12))
                fold-=gauss((h-69)/17)*3.8*gauss((edge+.30)/.12)
            fold+=gauss((h-238)/131)*(1.8*sin(5*t+.036*h)+1.34*sin(4*t-.026*h+j))
            fold+=.72*sin(9*t+.067*h)*sin(6*t+.027*h+a.s)
            fold-=1.98*gauss((t-tau*3/around)/.084)
            if not out:
                # Long split placket rather than an embossed tube.
                fold+=3.25*crest(t-.31+.084*sin(.036*h),.141)*gauss((h-128)/97)
                fold+=3.78*crest(t-.55-.045*sin(.045*h),.105)*gauss((h-151)/80)
            fold*=ease(h/26)*ease((491-h)/35)
            fold+=1.74*gauss((h-464)/3.5)-1.3*gauss((h-468)/2.5)
            # Propagate the seam slightly round the arm at the wrist.
            skew=.065*sin(h*.019+phase)+.16*ease((h-275)/175)
            pt=ctr+breadth*((rx+fold)*cos(t+skew))+Y*(j*(ry+fold)*sin(t+skew))
            if not out and h<116:
                # Curved cap. A small tuck runs back from the tape into
                # the sleeve. Keep the crown tucked up into the armhole.
                q=-pt.y-165-.16*pt.x
                pt.z+=4.45*gauss(q/19)*gauss((pt.x-8)/49.)*ease((pt.z-235)/28)
                edge=pt.x+23+.55*(pt.y+203)
                pt.z+=gauss((pt.y+202)/32)*ease((pt.z-241)/23)*(
                      2.45*crest(edge,8.)+1.87*crest(edge-14,6.7))
            row.append(pt)
        rows.append(row)
    if j<0:
        tension_sleeve(rows,steps)
    g.grid(rows,'suit',flip=j>0)
    if not out:
        shoulder_turn(a,g)
    for index in (3,round(around*.485)):
        seam=[row[index] for row in rows]
        if not out and index==3:
            g.tube(seam,2.4,'suit',8)
            parallel=[row[3].lerp(row[4],.78)+(row[3]-row[3+around//2]).normalized()*1.19 for row in rows]
            g.tube(parallel,1.54,'seam',6)
            g.stitches([p+V((1.55,-.66,.37)) for p in parallel],.49,'tack',5)
        else:
            g.tube(seam,1.16,'welt',6)
        for k in (-1,1):
            line=[r[index].lerp(r[index+k],.41)+(r[index]-r[(index+around//2)%around]).normalized()*.86 for r in rows]
            g.stitches(line,.33,'fold',4.1)
    for k in (-steps*2-1,-2):
        g.tube(rows[k]+[rows[k][0]],1.37,'welt')
        g.stitches(rows[k-1],.36,'fold',4.3)
    if j<0:
        loop,hinge,normal=flying_pocket(a,g,rows,j,steps)
    ob=g.emit(deform=a.sleeve)
    if j<0 and not out:
        # The tab lifts as the arm advances, then rests on the tape.
        tab=ob.shape_key_add(name='Zip tab drag',from_mix=False)
        turn=Matrix.Rotation(radians(12.),3,normal)
        for i in range(loop,len(g.verts)):
            rel=g.verts[i]-hinge
            tab.data[i].co+=.001*(turn@rel-rel)
        for f,w in ((1,.29),(9,.84),(16,.44),(23,.32),(30,.07),(37,.21),
                    (45,.16),(55,.35),(65,.28),(77,.29)):
            tab.value=w
            tab.keyframe_insert('value',frame=f)
    wrist(a,j)

def wrist(a,j):
    g=a.group(('Left' if j<0 else 'Right')+'_cuff')
    p=V((-175,144*j,-87))
    axis=V((-.98,-.186*j,-.05)).normalized()
    # Hollow rolled cuff. Let the wrist continue through the turned edge.
    g.lathe(p,axis,[(-18,29),(-5,31),(2,33),(14,36.5),(21,36),(22,35),
                  (21.5,34.1),(13,33.5),(0,30),(-18,26)],'shirt',36,.83,Y,True)
    g.lathe(p,axis,[(17,36.15),(17.3,36.75),(18.1,36.64),(18.4,36.)],'cotton',32,.83,Y,True)
    centre=p+axis*8+Y*(32*j)+Z*11
    g.cyl(centre,Y,5,3,'cotton',.75,16)
    g.cyl(centre+Y*j*1.7,Y,3,1,'shirt',.36,12)
    g.emit()

def hand(a,j):
    g=a.group(('Left' if j<0 else 'Right')+'_resting_hand')
    short=8 if j>0 else (2 if a.s>0 else 5)
    cant=.245 if j<0 else .167
    def knee(x,y):
        p=a.lap.ray_cast(V((x,y*j,0)),-Z,310.)[0]
        return p.z if p else -215.
    def at(x,y):
        return V((x+short*ease((-x-200)/83),j*(y-cant*(-x-190)),0.))
    palm=[]
    for x,y,w,h in spline([(-173,143,24,17),(-196,142,27,19),(-219,142,36,21),
                (-237,143,39,19),(-253,143,39.7,17),(-268,143,38.4,14.8),
                (-275,142,35.5,12.2),(-279,141,29,8)],3):
        row=[]
        k=ease((-x-196)/72)
        c=at(x,y)
        z0=knee(c.x,abs(c.y))
        z=-87+(z0+87+19.4-3*k)*ease((-x-188)/44)
        for i in range(32):
            t=tau*i/32
            width=power(cos(t),.83)
            u=width*w
            v=power(sin(t),.88)
            crown=2.4*gauss((x+264)/16)*max(0,v)*cos((y+u-134)*tau/19.6)
            dx=k*(12*max(width,0)**2+3*gauss((width+.73)/.25))
            p=at(x+dx,y+u)
            p.z=z+(.58*k)*(knee(p.x,abs(p.y))-z0)+crown
            p+=V((-sin(.49*k),0,cos(.49*k)))*v*h
            row.append(p)
        palm.append(row)
    g.grid(palm,'skin',flip=j>0)
    # Knuckles roll into the fall of the fingers over the patella. Rests
    # on the pads. Index separates and the little finger sets farther back.
    for i,(length,rad,dy,cut) in enumerate(((62,9.6,-4,1.4),(68,10.2,1.8,0),(65,9.5,6,4),(52,8.65,8,11))):
        y=114+i*19.1
        pts=[]
        for u,mul in ((-.15,1.12),(.05,1.14),(.26,.99),(.44,1.),(.63,.91),(.76,.94),(.89,.80),(.96,.68),(1,.37)):
            # Arc length with an opening angle from 37 to about 69 degrees.
            dx=length*(sin(.64+.58*u)-sin(.64))/.58
            p=at(-267+cut-dx,y+dy*u)
            pc=at(-267+cut-dx,142)
            z=knee(p.x,abs(p.y))
            front=rad/(max(.47,cos(.58+.52*u)))
            p.z=(.69*z+.31*knee(pc.x,abs(pc.y))+
                  front+4.58*gauss((u-.10)/.29)+2*gauss((u-.42)/.18)-2*u)
            pts.append((*p,rad*mul))
        rings=spline(pts,2)
        path=[V((x,y,z)) for x,y,z,r in rings]
        radii=[(r,r*.949) for x,y,z,r in rings]
        g.tube(path,0,'skin',12,Y,radii)
        nail=[]
        for k in range(10,16):
            t=(path[k+1]-path[k-1]).normalized()
            v=Y.cross(t).normalized()
            w=t.cross(v)
            width=rad*(.40+.20*sin(pi*(k-10)/5))
            nail.append([path[k]+w*width*u+v*(radii[k][1]*(1-.19*u*u)+.3) for u in (-1,-.5,0,.5,1)])
        g.grid(nail,'nail',False,False)
    thumb=[]
    for x,y,z,r in [(-210,128,-91,18),(-224,114,-96,16),(-238,106,-102,14),
                     (-250,103,-108,12.5),(-264,99,-119,11.3),(-273,97,-130,10.6),(-277,97,-135,6.7)]:
        p=at(x,y)
        p.z=max(knee(p.x,abs(p.y))+r*.67,z)
        thumb.append((*p,r))
    profile=spline(thumb,2)
    g.tube([p[:3] for p in profile],0,'skin',16,Y,[(p[3],p[3]) for p in profile])
    g.emit()

def adjuster(g,centre,w,d,m):
    p=V(centre)
    # strap lies across w, runs in d
    for i in SIDES:
        g.tube([p+w*i*26-d*14,p+w*i*26+d*14],2.7,m)
    for i in (-1,0,1):
        g.tube([p+d*i*14-w*26,p+d*i*14+w*26],3.25,m,10)
    for i,k in ((-1,1),(1,-1),(-1,-1)):
        g.tube([p+w*i*26+d*k*10,p+w*i*26+d*k*14,p+w*i*22+d*k*14],2.95,'bright',7)
    # The doubled end comes up through the slot, turns over the middle
    # bar, then returns through the other slot.
    outward=w.cross(d).normalized()
    rows=[]
    for along,lift in ((-10,-5.2),(-8,-.5),(-5.2,3.),(-2.6,4.95),
                       (0,5.5),(2.6,4.95),(5.2,3.),(8,-.5),(10,-5.2)):
        row=[]
        for span in (-22,-19,-10,0,10,19,22):
            ridge=.51*(span/22)**8+.17*sin(span*.28)
            row.append(p+along*d+span*w+outward*(lift+ridge))
        rows.append(row)
    g.grid(rows,'web',False,False)
    for i in (0,-1):
        g.tube([r[i] for r in rows],1.05,'edge',5)

def belt_feed(ob,a,g,centre,hardware,slider):
    """Pass cloth over the guide as the starboard pilot leans. Measure
    distance back from the shoulder along each posed path. Move stitches
    and binding with their piece of webbing. Translate the rear adjuster
    as a rigid unit. Bake successive increments in relative shapes.
    """
    arm=centre[:next(i+1 for i,p in enumerate(centre) if p.x<0)]
    def flat(v):
        return V((v.x,0,v.z))
    projection=[flat(p) for p in arm]
    tree=KDTree(len(arm))
    for i,p in enumerate(projection):
        tree.insert(p,i)
    tree.balance()
    def foot(p):
        point=flat(p)
        k=tree.find(point)[1]
        j=max(0,min(len(arm)-2,k))
        if j>0 and (point-projection[j]).dot(projection[j+1]-projection[j-1])<0:
            j-=1
        line=projection[j+1]-projection[j]
        u=clamp((point-projection[j]).dot(line)/line.length_squared)
        height=(point-projection[j]).dot(Y.cross(line).normalized())
        return j,u,height
    points={i:foot(p) for i,p in enumerate(g.verts[:hardware]) if p.x>0}
    points[hardware]=foot(slider)
    def trail(path):
        arc=[0.]
        for p,q in zip(path,path[1:]):
            arc.append(arc[-1]+(q-p).length)
        normals=[Y.cross(path[min(len(path)-1,j+1)]-path[max(0,j-1)]).normalized() for j in range(len(path))]
        return arc,normals
    distances,_=trail(arm)
    keys=ob.data.shape_keys
    act=keys.animation_data.action
    press=act.fcurves.find(keys.key_blocks['Shoulder pressure'].path_from_id('value'))
    previous={}
    for step in range(1,ROLL_STEPS+1):
        key=ob.shape_key_add(name='Roll %02d'%step,from_mix=False)
        path=[p+a.strap(p)*(step/ROLL_STEPS) for p in arm]
        arc,ns=trail(path)
        for i,(j,u,h) in points.items():
            from_shoulder=distances[-1]-(distances[j]+u*(distances[j+1]-distances[j]))
            s=arc[-1]-from_shoulder
            k=max(0,min(len(arc)-2,bisect_right(arc,s)-1))
            v=(s-arc[k])/(arc[k+1]-arc[k])
            delta=path[k].lerp(path[k+1],v)-path[j].lerp(path[j+1],u)
            if i!=hardware:
                delta+=h*(ns[k].lerp(ns[k+1],v)-ns[j].lerp(ns[j+1],u))
            increment=delta-previous.get(i,V())
            previous[i]=delta
            if i==hardware:
                for k in range(hardware,len(g.verts)):
                    key.data[k].co+=increment*.001
            else:
                key.data[i].co+=increment*.001
        for frame in range(PRESS[0][0],PRESS[-1][0]+1):
            key.value=clamp(press.evaluate(frame)*ROLL_STEPS+1-step)
            key.keyframe_insert('value',frame=frame)
        for p in act.fcurves.find(key.path_from_id('value')).keyframe_points:
            p.interpolation='LINEAR'

def take_up(a,g,skin):
    """Blued friction slide in the short, straight span. Carry its
    folded bight, wear and doubled stitches with the feed from the seat.
    The pilot side of the strap passes under the roller."""
    position=118. if a.s>0 else 84.
    i=min(range(39,88),key=lambda i: abs(skin[i][4].x-position))
    across=(skin[i][8]-skin[i][0]).normalized()
    along=(skin[i+3][4]-skin[i-3][4]).normalized()
    out=across.cross(along).normalized()
    along=out.cross(across)
    c=skin[i][4]+out*1.95
    # Outer stamping, oblong section, rounded at its corners.
    path=[]
    for side,front,angle in [(1,1,0),(-1,1,pi/2),(-1,-1,pi),(1,-1,pi*1.5)]:
        for k in range(6):
            t=angle+k*pi/10
            path.append(c+across*(side*21.+cos(t)*6.65)+along*(front*8.36+sin(t)*6.65))
    g.tube(path+[path[0]],0.,'slide',12,out,[(2.2,3.1)]*25,roundness=.56)
    # Wear at the bare corners, including the traveller facing the aisle.
    for start,stop,polish in [(0,6,.79),(12,16,.68),(20,24,.85)]:
        worn=[p+out*1.63+(p-c).normalized()*1.48 for p in path[start:stop]]
        g.tube(worn,polish,'sliderub',6)
    for k in SIDES:
        base=c+across*(k*28.)
        g.cyl(base,across,3.65,6.9,'slide',1.04,16)
        g.cyl(base+across*(3.35*k),across,2.52,1.,'sliderub',.4,14)
    g.cyl(c+out*.12,across,3.25,56.,'slide',.83,14)
    # Compression of the webbing around the knurled bar.
    wrap=[]
    for d,h in ((-10,-3.8),(-9,-.4),(-6,3.3),(-3.6,5.3),
                (0,6.1),(3.7,5.2),(6,3.3),(9,-1.),(10,-4.3)):
        wrap.append([c+across*w+along*d+out*(h+.72*(w/22.)**6+.23*sin(.62*w))
                     for w in (-23,-21,-18,-12,-6,0,6,12,18,21,23)])
    g.grid(wrap,'web',False,False)
    for k in (0,-1):
        g.tube([row[k] for row in wrap],1.11,'edge',6)
    # Box and cross, with a slightly crooked bar tack.
    box=[skin[i-6][2],skin[i-13][2],skin[i-13][6],skin[i-6][6]]
    for l,r in [(0,1),(1,2),(2,3),(3,0),(0,2),(1,3)]:
        g.stitches([box[l]+out*.63,box[r]+out*.8],.53,'lint',4.3,.83)
    g.tube([skin[i-6][2]+out*.4,skin[i-7][6]+out*.44],.81,'edge',5)

def edge_wear(a,g,skin,normals):
    # Fibres remain joined at one or both ends, in two rubbed intervals
    # at the shoulder and a shorter run above the seat roller.
    rng=random.Random(SEED+477*a.s)
    index=0 if a.s>0 else 8
    for i0,i1,n in [(39,46,14),(52,60,19),(72,82,21)]:
        for k in range(n):
            i=rng.randrange(i0,i1)
            j=i+rng.choice([1,2,3,3,4])
            nrm=normals[i][index]
            edge=(skin[i][index]-skin[i][4]).normalized()
            begin=skin[i][index]
            end=skin[j][index]
            up=rng.uniform(.8,3.9)
            drift=rng.uniform(.38,3.85)
            path=[begin]
            for t in (.26,.64,1.):
                bow=sin(pi*t*(1 if k%5 else .67))
                path.append(begin.lerp(end,t)+nrm*(up*bow+.69*sin(t*9+k))+edge*(drift*bow+.47))
            g.tube(path,rng.uniform(.16,.41),'edge' if k%4 else 'lint',4,cap=False)

def shoulder_belt(a,j):
    """Wind real webbing over the upper roll. Sample the suit and the
    vinyl in eight lanes, then tension the strap across their contours.
    The moving end deforms with the shoulder, the guide roller is fixed.
    """
    g=a.group(('Left' if j<0 else 'Right')+'_shoulder_belt')
    b=a.back
    top=316 if a.s<0 else 303
    middle=top-(123 if a.s>0 else 97)+8*a.s*j
    ymid=(104-.176*(top-52-middle))*j
    sw=23.9
    widths=[-sw,-22,-19,-12,0.,12,19,22,sw]
    # The wide part of the strap bears on the shoulder. The loose run
    # behind the backrest passes through the adjuster and under the pocket.
    def projected(surf,x,y):
        hit=surf.ray_cast(V((x,y,363)),-Z,245.)[0]
        return hit.z if hit else 0.
    def taut(rows):
        # Upper convex envelope in x. Preserve the hint of sag in the
        # span behind the pilot and soften where it bears on the fabric.
        pts=[]
        for k,p in enumerate(rows):
            while len(pts)>1:
                lo,hi=rows[pts[-2]],rows[pts[-1]]
                if (hi.z-lo.z)*(hi.x-p.x) >= (p.z-hi.z)*(lo.x-hi.x):
                    break
                pts.pop()
            pts.append(k)
        result=list(rows)
        for k0,k1 in zip(pts,pts[1:]):
            for k in range(k0+1,k1):
                f=(rows[k0].x-rows[k].x)/(rows[k0].x-rows[k1].x)
                z=rows[k0].z*(1-f)+rows[k1].z*f
                z-=min((z-rows[k].z)*.20,2.2)*sin(pi*f)
                result[k]=V((rows[k].x,rows[k].y,z))
        return result
    def lane(w):
        rear=[]
        for k in range(30):
            z=top-306+k*9
            y=(104-.176*(top-52-z))*j+w
            x=b+63+z*.053+.7*sin(z/62+j)
            if a.s<0:
                x+=2*gauss((z-middle)/18.)
            rear.append(V((x,y,z)))
        rear.extend([V((b+77,j*103+w,top-38)),V((b+76,j*104+w,top-31)),V((b+73,j*104+w,top-24))])
        pts=[V((b+67,104*j+w,top-17))]
        for k in range(80):
            x=b+63-4*k
            y=j*(105+12*ease((206-x)/147)-7*ease((32-x)/97))+w
            r=max(projected(a.chair_skin,x,y),projected(a.torso_skin,x,y))
            pts.append(V((x,y,max(209,r)+2.96)))
        # Wrap the front down toward the buckle.
        run=taut(pts)
        last=run[-1]
        front=[]
        for z in (198,172,147,125,103,82,62,43,20,0,-22,-40,-59,-78,-99,-114):
            if z>=last.z-3:
                continue
            y=j*(110-27*ease((216-z)/191)-62*ease((42-z)/160))+w
            hit=a.torso_skin.ray_cast(V((-200,y,z)),X,240)[0]
            x=min(last.x-1,-85 if hit is None else hit.x-4)
            front.append(V((x,y,z)))
        pts=rear+run+front
        # A small normal radius on the webbing even at a steel edge.
        for _ in range(3):
            pts=[pts[0]]+[p*.5+(q+r)*.25 for q,p,r in zip(pts,pts[1:],pts[2:])]+[pts[-1]]
        return pts
    paths=[lane(w) for w in widths]
    top_skin=[]
    inner_skin=[]
    normals=[]
    for i,mid in enumerate(paths[4]):
        high,low,nv=[],[],[]
        for k,(w,path) in enumerate(zip(widths,paths)):
            p=path[i]
            if k!=4:
                p=mid+(p-mid)*.91+Y*(w*.09)
            heading=path[min(i+1,len(path)-1)]-path[max(0,i-1)]
            across=paths[min(k+1,8)][i]-paths[max(k-1,0)][i]
            n=across.cross(heading).normalized()
            thickness=1.75 if abs(w)<sw else .76
            # A double-density selvedge, flattened where it turns at the top.
            curl=1.17*(w/sw)**8+.34*sin(i*.31+.08*w)-.33*gauss((abs(w)-19.)/1.65)
            curl+=.53*sin(.18*i+w*.086)*gauss((i-87)/24)
            if j==-a.s:
                # Free span twists as it leaves the flatter guide. A
                # small curl returns along the edge by the shoulder.
                rotation=gauss((i-67)/15)*radians(6.7 if a.s>0 else 5.3)
                curl-=j*w*sin(rotation)
                curl+=gauss((i-71)/17)*(.83*cos(.29*w+i*.37)+.51*sin(.63*i+w*.185))
                curl+=1.19*gauss((i-70)/10)
                # The tight edge curls differentially in each direction.
                rib=.71*gauss((w-12)/5.)-.41*gauss((w+1.)/4.)+.52*gauss((w+19)/2.)
                curl+=rib*gauss((i-70)/18)
                curl+=1.08*gauss((abs(w)-sw)/3.)*gauss((i-77+a.s*3)/5.1)
            high.append(p+n*(curl+thickness))
            low.append(p+n*(curl-thickness))
            nv.append(n)
        normals.append(nv)
        top_skin.append(high)
        inner_skin.append(low)
    g.grid([hi+lo[::-1] for hi,lo in zip(top_skin,inner_skin)],'web')
    for i in (0,8):
        outside=[row[i] for row in top_skin]
        g.tube(outside,.88,'edge',5)
    for i in (2,6):
        cord=[p[i].lerp(p[1 if i<4 else 7],.48)+n[i]*.15 for p,n in zip(top_skin,normals)]
        g.tube(cord[0 if a.s>0 else 35:109],.68,'edge',5)
        thread=[p[i]+n[i]*.17 for p,n in zip(top_skin,normals)]
        g.stitches(thread,.28,'edge',5.6,.74)
        if j==-a.s:
            g.stitches([p+n[i]*.38 for p,n in zip(thread[34:101],normals[34:101])],.48,'lint',5.4,.81)
    if j==-a.s:
        take_up(a,g,top_skin)
        edge_wear(a,g,top_skin,normals)
    hardware=len(g.verts)
    slider=V((b+(67 if a.s>0 else 69)+.053*middle,ymid,middle))
    adjuster(g,slider,Y,V((.052,.176*j,1)).normalized(),'tool')
    belt=g.emit(deform=a.strap)
    coords=[w*.001 for row in top_skin for w in widths+widths[::-1]]
    coords.extend([v[1]*.001 for v in g.verts[len(coords):]])
    belt.data.attributes.new(NAME+'Warp','FLOAT','POINT').data.foreach_set('value',coords)
    if a.s>0:
        belt_feed(belt,a,g,paths[4],hardware,slider)

def lap_harness(a):
    g=a.group('Lap_harness')
    guide=spline([(125,201,-242,0,.12),(85,202,-216,0,.34),
                  (46,205,-182,.15,.47),(-7,201,-147,.37,.56),
                  (-42,185,-126,.60,.73),(-68,164,-109,.88,.86),
                  (-84,143,-101,1.04,.99),(-101,116,-91,1.24,1.25),
                  (-113,83,-90,1.36,1.48),(-121,48,-92,1.50,1.53),
                  (-119,18,-96,1.55,1.60)],4)
    for j in SIDES:
        rows=[]
        for x,y,z,t,f in guide:
            # The strip twists round the hip. First it bears on the
            # lateral surface, then climbs over the thigh to the buckle.
            n=V((-sin(t)*sin(f),cos(t)*j,sin(t)*cos(f))).normalized()
            cross=V((cos(f),0,sin(f))).normalized()
            track=[]
            for w in (-25,-22,-11,0,11,22,25):
                p=V((x,y*j,z))+w*cross
                top=p
                for surf in (a.lap,a.torso_skin):
                    hit=surf.ray_cast(p+n*64,-n,91.)[0]
                    if hit is not None and n.dot(hit-top)>0:
                        top=hit
                track.append(top+n*3.85)
            rows.append(track)
        # Binding resists a local kink when wrinkles gather against it.
        # Stretch along the length, then seat the outer run against the
        # gently arched cross section of the loaded strap.
        inside=(a.s<0 and j>0)
        for _ in range(12 if inside else 2):
            rows=[rows[0]]+[[r[i]*.58+q[i]*.21+s[i]*.21 for i in range(len(r))] for q,r,s in zip(rows,rows[1:],rows[2:])]+[rows[-1]]
        if inside:
            for k,(x,y,z,t,f) in enumerate(guide):
                normal=V((-sin(t)*sin(f),cos(t)*j,sin(t)*cos(f)))
                bow=V((cos(f),0,sin(f)))
                centre=V((x,y*j,z))+normal*(4.2+3.8*gauss((y-146)/30))
                for i,width in enumerate((-25,-22,-11,0,11,22,25)):
                    weight=gauss((y-120)/51)*ease((-x-17)/38.)
                    ideal=centre+bow*width+normal*(2.1*gauss(width/18.))
                    rows[k][i]=rows[k][i].lerp(ideal,weight*.96)
        g.grid(rows,'web',False,False,flip=j<0)
        for i in (0,-1):
            line=[r[i] for r in rows]
            g.tube(line,1.4,'edge',6)
            g.stitches([p+Y*j*.86+Z for p in line],.36,'thread',5.3)
    adjuster(g,(-124,-68,-94),Z,Y,'tool')
    g.cyl((-122,0,-99),X,34,18,'tool',3,32)
    g.cyl((-132,0,-99),X,27,7,'case',2,32)
    g.box((-140,0,-100),(9,43,12),'bright',2)
    belt=g.emit()
    warp=belt.data.attributes.new(NAME+'Warp','FLOAT','POINT')
    warp.data.foreach_set('value',[(v.x*.66+v.z*.73)*.001 for v in g.verts])

def restraints(a):
    for j in SIDES:
        shoulder_belt(a,j)
    lap_harness(a)

def head(a):
    """Uninterrupted nape and a shadowed suggestion of the jaw. Keep the
    shaded side free of facial landmarks even from the front of the plane."""
    g=a.group('Nape')
    def muscle(p,t):
        z=p.z
        n=V((cos(t),sin(t),0))
        scm=cos(t)-.078-(z-326)*.0082
        dr=(4.55*gauss(scm/.188)-2.78*gauss((scm-.29)/.169))*gauss((z-348)/44)
        dr+=3.96*gauss((cos(t)-.73-.003*(z-339))/.23)*gauss((z-328)/38)
        dr+=2.75*gauss((sin(t)+.28*a.s)/.17)*ease((cos(t)-.7)*6)*gauss((z-339)/26)
        dr-=1.81*gauss((sin(t)-.025*a.s)/.14)*ease((cos(t)-.7)*6)*gauss((z-338)/38)
        dr+=3.72*gauss((z-321)/20)*ease((cos(t)+.45)*1.82)
        # Shallow skin folds disappear into the hollow behind the tendon.
        line=z-339+7.4*sin(t-.44)+3.3*cos(2*t)+1.06*sin(6*t+.39)
        dr+=(.91*gauss((line+4)/4.1)-1.46*gauss(line/2.23)
             -.69*gauss((line-10-3*sin(t*3))/2.5))*ease((cos(t)+.28)*1.5)
        crease=z-343-4.6*sin(2.43*t+.7*a.s)+1.77*cos(5*t)
        dr+=gauss((cos(t)-.55)/.69)*(-.94*gauss(crease/2.4)
                +.66*gauss((crease+4.5)/3.6)-.42*gauss((crease+10.9)/1.9))
        dr+=.39*sin(13*t+z*.081)*cos(5*t-z*.14)*gauss((z-350)/30)
        p+=n*dr
        # Lift the rear sweep into the skull, under the receiver.
        p.z-=gauss((z-372)/21)*ease((-cos(t)-.15)*1.15)*(18-2*sin(4*t+a.s))
        p.z+=a.s*1.62*sin(t*2+z*.075)
        return p
    h=a.hz
    g.loft([(256,11,0,65,68),(286,11,0,64,67),(305,10,0,63,63),(325,10,0,63,61),
            (337,10,0,62,62),(345,8,0,64,62),(351,5,0,66,63),
            (359,0,0,70,64),(370,-6,0,78,68),(383,-9,0,86,73),
            (h-23,-7,0,95,77),(h+11,-3,0,99,78),(h+53,2,0,93,77),
            (h+76,7,0,79,70),(h+98,13,0,62,56)],'nape',64,4,.91,muscle)
    # Stretch from the suit collar to the separately keyed rigid skull.
    def blend(p):
        return ease((p[2]-317+max(0,-p[0]-39)*.25)/51.)
    ob=g.emit(deform=lambda p:a.neck(p)*(1.-blend(p)))
    def shade(p):
        x,y,z=p
        # Short dark regrowth towards the hairline. Small hooked crease
        # below the ear and a trace of sun below the shirt's old fold.
        lip=352+.51*max(0.,64-x)+4*sin(.108*y+a.s)
        fade=ease((z-lip+12.)/20.)*ease((x-21.)/34.)
        groove=z-343+3.3*sin(.063*y)-.047*x
        return min(.95,.59*fade+.23*gauss(groove/2.1)+.24*gauss((z-327+.054*x)/4.))
    ob.data.attributes.new(NAME+'Temples','FLOAT','POINT').data.foreach_set('value',[shade(p) for p in g.verts])
    if a.s>0:
        glance=ob.shape_key_add(from_mix=False,name='Settle gaze')
        turn=Matrix.Rotation(radians(GLANCE_PITCH),3,'Y')
        for pt,p in zip(glance.data,g.verts):
            pt.co+=(turn@(p-a.pivot)-(p-a.pivot))*(.001*blend(p))
        for f,w in GLANCE:
            glance.value=w
            glance.keyframe_insert('value',frame=f)
        for d,axis in enumerate((X,Y,Z)):
            key=ob.shape_key_add(from_mix=False,name='Head '+('X','Y','Z')[d])
            for pt,p in zip(key.data,g.verts):
                pt.co-=axis*blend(p)*.05
            for f,offset in base.EAR_KEYS:
                key.value=-offset[d]/.05
                key.keyframe_insert('value',frame=f)
    else:
        for idx,label,offset,pitch,yaw in ((1,'Lower chin',NOD_LIMIT,NOD_PITCH,-4.2),
                                           (2,'Turn back',NOD_REST,-4.,.6)):
            mat=(Matrix.Rotation(radians(yaw),3,'Z')@Matrix.Rotation(radians(pitch),3,'Y')@
                 Matrix.Rotation(radians(.16*pitch),3,'X'))
            key=ob.shape_key_add(name=label,from_mix=False)
            for pt,p in zip(key.data,g.verts):
                pt.co+=(V(offset)+mat@(p-a.pivot)-(p-a.pivot))*(.001*blend(p))
            for sample in NOD_WEIGHTS:
                key.value=sample[idx]
                key.keyframe_insert('value',frame=sample[0])
    hair(a,BVHTree.FromPolygons(g.verts,g.faces))

def hair(a,skull):
    """Combed crown, compressed by the seals. Work in the shell's own
    curvilinear coordinates to make close, overlapping locks at the nape."""
    g=a.group('Hair')
    rand=a.rng.uniform
    h=a.hz
    s=a.s
    # z relative to HEAD, x centre, half depth, half width
    atlas=spline([(-108,12,55,45),(-89,13,63,52),(-73,13,69,59),
                   (-52,11,79,71),(-31,7,92,81),(-8,7,104,84),
                   (21,6,108,86),(52,7,105,86),(79,8,96,79),
                   (102,10,78,68),(119,10,54,49),(127,12,31,28),(130,13,1,1)],6)
    def surface(t,u):
        c=cos(t)
        # Broken transition from nape to the sideburn below each pad
        bottom= -88+12*s+84*ease((.93-c)*.86)+68*ease((-c-.1)*1.32)
        bottom-=23*gauss((c+.45)/.19)
        bottom-=(13 if s>0 else 10)*gauss((c-.51)/.305)
        bottom+=4*sin(t*4+.7*s)+1.8*sin(13*t+s)+.7*sin(23*t+s)
        bottom+=ease((c+.15)/.76)*(4.0*sin(8*t-.77*s)+1.7*cos(21*t+1.7))
        if s>0:
            bottom+=6.1*sin(t+.23)*ease((c+.28)/1.28)-5.7*gauss((c-.34)/.21)
            bottom-=2.4*gauss((c-.89)/.23)
        else:
            bottom-=9.6*gauss((c-.68)/.26)
        z=bottom+(130-bottom)*u
        idx=0
        while idx+2<len(atlas) and atlas[idx+1][0]<z:
            idx+=1
        lo,hi=atlas[idx:idx+2]
        fac=clamp((z-lo[0])/(hi[0]-lo[0]))
        x,rx,ry=(q+(r-q)*fac for q,r in zip(lo[1:],hi[1:]))
        base_taper=1-(1-ease(u/.117))*.095
        inward=1-.048*gauss((c-.03)/.32)*gauss(z/64)
        # Furrows running over the crown and down, never around like rings.
        angle=t+s*.28*u+.092*sin(6*u+3*t)+.065*sin(16*u+4*t)
        ripple=(1.97*cos(7*angle)+1.1*sin(21*angle)+.7*cos(38*angle+8*u)+
                .65*sin(14*t+.092*z+s))*(1-u**4)
        normal=V((c,sin(t),.55*max(0,u-.52)/.45-.42*gauss(u/.096))).normalized()
        p=V((x+rx*c*base_taper,ry*sin(t)*base_taper*inward,h+z))+normal*ripple
        if h+z<427 and c>-.30:
            # Keep the back combed down over the occipital curve. Along
            # the nape a single undersized ellipsoid loses its hair inside
            # the moving neck. Fit to the actual intersected cross section.
            radial=V((c,sin(t),0))
            root=V((11,0,h+z))
            hit=skull.ray_cast(root+radial*150,-radial,147.)[0]
            if hit is not None:
                density=ease((c+.28)/.47)*ease((427-h-z)/30)
                bulk=1.3+ease((u+.043)/.16)*6.2+ripple*.78
                p+=radial*max(0,(hit-p).dot(radial)+bulk)*density
        p.z+=2.5*(sin(angle*4)+.42*sin(angle*12))*gauss((u-.88)/.13)
        return p,normal
    rows=[]
    comb=[]
    for j in range(39):
        row=[]
        for i in range(N_HAIR):
            t=i*tau/N_HAIR
            u=j/38
            p,n=surface(t,u)
            # Tuck the lower edge under the overhanging groups of hair.
            # Leave the lengths of the strands independent of this edge.
            weight=gauss(u/.069)*ease((cos(t)+.44)/.8)
            p-=n*weight*(2.0+.86*cos(11*t+1.1))
            p.z+=weight*(3.3+1.76*sin(28*t)+1.3*cos(37*t+s))
            row.append(p)
            a0=t+.38*s*u+.047*sin(3*t+u*8.2)+.016*sin(8*t+u*11.3)
            comb.extend((.079*cos(a0),.079*sin(a0),.019*u))
        rows.append(row)
    g.grid(rows,'crown')
    ob=g.emit(head=True)
    ob.data.attributes.new(NAME+'Comb','FLOAT_VECTOR','POINT').data.foreach_set('vector',comb)
    g=a.group('Nape_locks')
    # A few broad close locks, small tufts escaping the elastic pressure,
    # single tapered flyaways with clustered silver around the temples.
    for k in range(N_LOCKS if s>0 else 200):
        thick=k<114
        tip=k<194
        t0=rand(-1.84,1.84) if tip else rand(-pi,pi)
        u1=rand(-.034,.068) if tip else rand(.04,.91)
        u0=min(.99,u1+rand(.11,.29))
        variance=rand(-.119,.119)
        lift=rand(1.1,4.7) if thick else rand(1.2,3.9)
        if a.rng.random()<.13:
            lift*=1.7
        width=rand(.65,1.78) if thick else rand(.06,.35)
        m='hair'
        if not thick:
            m='fleck' if a.rng.random()<(.35 if s>0 else .15) else 'strand'
        # Silver follows clumps of strands swept back by the ear seals,
        # never a continuous band of grey round the whole head.
        temple=gauss((t0*s+1.02)/.18)+.54*gauss((t0*s+.67)/.1)
        if s>0 and tip and k%5<4 and temple>.18:
            m='fleck' if k%4 else 'strand'
            width*=.235+.056*cos(k*1.87)
            lift+=2.15*temple
            u1+=.014*sin(3.4*k)
            variance+=.143*sin(k*1.77)
        rows=[]
        for j in range(6):
            f=j/5
            u=u0+(u1-u0)*f
            t=t0-(.38*s+.25*sin(3*t0+u*9))*(u-u1)+variance*f
            t+=.075*sin(pi*f)*sin(k+.57*f)*(.69 if tip else .96)
            p,n=surface(t,u)
            e=V((-sin(t),cos(t),0))
            p+=n*(lift*sin(pi*f*.85)-1.3*(1-f))
            if tip:
                p.z-=3*f**4
                p+=n*1.3*f*f
            w=width*(1.-.97*f**2)
            if m=='fleck':
                w*=.13+.93*sin(f*pi)
            rows.append([p-e*w,p+e*w,p+n*(w*.53)])
        g.grid(rows,m,cap=False)
    # Short overlapping locks wrap round the seal and separate into
    # narrow tips. Grey follows the same lay as the brown underlayer.
    if s>0:
        local=random.Random(SEED+99)
        for i in range(76):
            t0=-1.28+.044*(i//3)+local.uniform(-.028,.028)
            end=local.uniform(-.061,.002)+.025*cos(t0*17)
            length=local.uniform(.078,.18)
            root=local.uniform(.46,1.39)
            sweep=.085*sin(7*t0)-.063
            rows=[]
            for k in range(6):
                f=k/5.
                t=t0-sweep*(1-f)+.058*sin(pi*f)*cos(14*t0+2*f)
                p,n=surface(t,end+length*(1-f))
                p+=n*(6.1*sin(pi*f*.72)-1.7+1.85*f)
                e=V((-sin(t),cos(t),0))
                width=root*(1-.94*f*f)
                rows.append([p-e*width,p+e*width,p+n*.66*width])
            g.grid(rows,'fleck' if i<41 and i%8==3 else 'strand' if i%4==0 else 'hair',cap=False)
    g.emit(head=True)

    bristles(a,surface)

def bristles(a,surface):
    """A thin layer of native hair ribbons for backlighting over the larger
    locks. Tapered tips and greys gather behind the headband and at the neck."""
    name=NAME+a.side+'_Flecks'
    curves=bpy.data.hair_curves.new(name)
    n=HAIR_POINTS
    first=N_WISPS if a.s>0 else 240
    count=first+(388 if a.s>0 else 68)
    curves.add_curves([n]*count)
    rad=curves.attributes.new('radius','FLOAT','POINT')
    positions=[]
    sizes=[]
    rng=random.Random(SEED+97*a.s)
    for i in range(count):
        at_nape=i<first*.68
        t0=rng.uniform(-.10,1.39)*(-a.s) if i%4 else rng.uniform(-1.6,1.6)
        if a.s>0 and i%3==0:
            t0=-1.07+.195*sin(i*1.3)
        end=rng.uniform(-.09,.019) if at_nape else rng.uniform(.06,.91)
        start=min(.99,end+rng.uniform(.14,.32))
        lift=rng.uniform(1.5,6.1)+3.9*gauss((t0*a.s+1.13)/.25)
        curl=rng.uniform(-.13,.095)
        width=rng.uniform(.065,.127)
        if i>=first:
            # A second cut around the nape, including the ends escaping
            # over the pad. 10 to 30 mm, concentrated in small bunches.
            at_nape=True
            clump=(i-first)//7
            t0=-a.s*(.22+1.04*(.5+.50*sin(clump*2.403))+rng.uniform(-.054,.054))
            end=-.027+.052*cos(8.1*t0+.51)+rng.uniform(-.051,.044)
            start=end+rng.uniform(.058,.147)
            if i%5==0:
                t0=-a.s*(1.05+rng.uniform(.05,.25))
                end=rng.uniform(.014,.34)
                start=end+rng.uniform(.077,.16)
            lift=rng.uniform(4.8,9.3) if i%20 else rng.uniform(10.,13.)
            curl=.09*sin(8*t0)+rng.uniform(-.031,.041)
            width=rng.uniform(.083,.154)
        for k in range(n):
            f=k/(n-1)
            u=start+(end-start)*f
            t=t0-(.43*a.s+.27*sin(3*t0+u*9))*(u-end)+curl*f
            if i>=first:
                t+=.086*sin(pi*f)*cos(11*t0+2*f)
            p,normal=surface(t,u)
            p+=normal*(lift*sin(pi*f*.79)-.71*(1-f)+rng.uniform(-.38,.38))
            p.z-=3.85*f**4 if at_nape else .0
            positions.extend((p-a.pivot)*.001)
            sizes.append(width*.001*(1-.9*f**3))
    curves.position_data.foreach_set('vector',positions)
    rad.data.foreach_set('value',sizes)
    ob=bpy.data.objects.new(name,curves)
    a.col.objects.link(ob)
    ob.parent=a.head
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    nt.nodes.remove(craft.principled(mat))
    hair=nt.nodes.new('ShaderNodeBsdfHairPrincipled')
    hair.inputs['Roughness'].default_value=.38
    hair.inputs['Radial Roughness'].default_value=.43
    r=nt.nodes.new('ShaderNodeValToRGB')
    cr=r.color_ramp
    cr.elements[0].color=shared._linear('#201616')
    cr.elements[1].color=shared._linear('#CFC0A3')
    cr.elements.new(.95).color=shared._linear('#8D7D6B')
    cr.elements.new(.63 if a.s>0 else .91).color=shared._linear('#453328')
    info=nt.nodes.new('ShaderNodeHairInfo')
    nt.links.new(info.outputs['Random'],r.inputs[0])
    nt.links.new(r.outputs[0],hair.inputs['Color'])
    nt.links.new(hair.outputs[0],nt.nodes['Material Output'].inputs[0])
    curves.materials.append(mat)


def headset_band(a):
    g=a.group('Crown_pad')
    h=a.hz
    arc=[(8+8*a.s+10*cos(t),107*sin(t),h+31+105*cos(t)) for t in [(i-24)*pi/48 for i in range(49)]]
    g.tube(arc,0,'spring',12,X,[(12.5,2)]*len(arc),roundness=.35)
    g.tube(arc[6:-6],0,'pad',20,X,[(17,7.5)]*37,roundness=.55)
    for j in SIDES:
        g.tube([V(p)+X*(16*j) for p in arc[6:-6]],1.65,'piping')
        g.stitches([V(p)+X*(17.3*j)+Z*2.3 for p in arc[6:-6]],.29,'edge',4.5)
        g.box((9,j*107,h+68),(32,17,24),'case',3)
        g.box((9,j*115,h+68),(29,2.8,15),'spring',1.3)
        for k in SIDES:
            g.cyl((9+k*9.3,j*117,h+67),Y,2.85,2,'tool',.5,14)
            g.box((9+k*9.3,j*118,h+67),(.85,.4,4.6),'lining',.15)
    g.emit(head=True)

def seal(g,p,j,mat):
    # Pinched leather bladders. Creases shift with the axis of compression.
    rows=[]
    s=g.pilot.s
    for d,r in ((69,35),(72,42),(76,45),(80,46),(85,47),(90,46.8),(94,45),(98,42)):
        row=[]
        for i in range(72):
            t=tau*i/72.
            wrinkle=gauss((d-82)/9)*(1.32*sin(17*t+.072*d+s)*sin(4*t+j)+.73*sin(29*t-.066*d))
            rr=r+wrinkle
            row.append(p+V((rr*cos(t),j*d,-rr*1.21*sin(t)*j)))
        rows.append(row)
    g.grid(rows,mat)
    g.tube(rows[-2]+[rows[-2][0]],1.24,'piping',6)

def earpiece(a,j):
    g=a.group(('Inboard' if j==-a.s else 'Window')+'_receiver')
    h=a.hz+(-3.2*j if a.s<0 else 0)
    axis=Y*j
    p=V((0,0,h))
    pad='repair' if a.s==-1 and j==1 else 'pad'
    seal(g,p,j,pad)
    g.lathe(p,axis,[(93,41),(95,46),(97,46.3),(98,45),(99,44)],'piping',N_CUP,1.20)
    g.lathe(p,axis,[(98,42),(100,44.5),(103,45),(110,44),(118,41),(123,36),
                     (126,27),(127,21),(127.3,19)],'case',N_CUP,1.18)
    g.lathe(p,axis,[(102,45.3),(104,45.3)],'spring',N_CUP,1.18)
    g.lathe(p,axis,[(116,41.8),(117,41.6),(117.6,41.4)],'case',N_CUP,1.18)
    # Stamped central cover with an inset and one axial fastener.
    boss=p+Z*4+X*1
    g.lathe(boss,axis,[(124,21),(126,22.3),(127.5,22),(128,20.2)],'spring',40)
    g.lathe(boss,axis,[(127,20),(129,19.4),(130,18),(130.35,15.9),(129.7,14.4),(129.1,8)],'case',40)
    g.cyl(boss+axis*129.7,axis,4.3,1.8,'tool',.5,16)
    g.box(boss+axis*130.57,(5.8,.37,1.05),'lining',.12)
    for k in SIDES:
        # Formed fork curls around both pivots. A worn part of the plated
        # wire remains brighter, right at the upper bend.
        fork=spline([(8,107*j,h+67),(7,110*j,h+56),(32*k,110*j,h+47),
                     (45*k,108*j,h+31),(48*k,106*j,h+14),(48*k,106*j,h-1)],5)
        g.tube(fork,2.25,'tool',9)
        g.tube([V(q)+V((k*.7,j*.5,1.16)) for q in fork[5:13]],1.1,'bright',5)
        g.cyl((46*k,106*j,h),X,8,10,'spring',1.4)
        g.cyl((51*k,106*j,h),X,6.5,2.2,'lining',.44,16)
        g.cyl((52.6*k,106*j,h),X,5.1,2.7,'pivot' if a.s>0 and k>0 else 'tool',.7)
        t=a.rng.uniform(.03,pi)
        slot=(X,Y*cos(t)+Z*sin(t),Z*cos(t)-Y*sin(t))
        g.box((k*53.96,106*j,h),(.38,1.19,7.8),'lining',.14,slot)
        g.cyl((k*27,j*126,h+4),Y,2.6,2,'tool',.52,14)
    # Short crossover between moving ear shell and cable in the headband.
    jump=spline([(19,106*j,h+70),(30,106*j,h+77),(42,105*j,h+80),
                 (51,102*j,h+72),(50,100*j,h+55),(41,104*j,h+43),(32,106*j,h+33)],4)
    g.tube(jump,1.72,'rubber',8)
    g.tube(jump[-5:],3.36,'case',9)
    if j==-a.s:
        centre=a.pivot if a.s>0 else V((0,134,h-29))
        g.lathe(centre,axis,[(-15,10),(-9,10),(-8,8),(-4,8)],'spring',26)
        g.lathe(centre,axis,[(-5,8),(-3,8),(-.7,6),(0,5.2)],'rubber',26)
        if a.s<0:
            g.cyl(centre,axis,4.5,2,'lining',.5,16)
        else:
            g.cyl(centre-5*axis,axis,8.6,1.6,'tool',.4,18)
    handled=a.s>0 and j<0
    if handled:
        # A torn, rubbed piece of identification tape remains on this
        # cup. No badge, logo or readable legend.
        rows=[]
        def casing(u,v,lift):
            arc=.69+.169*v+.032*u
            d=110+7.5*u-.86*v+.13*sin(v*4+u*3.1)
            rad=(44+(110-d)*.14 if d<=110 else 44-(d-110)*.375)
            return p+axis*d+V((cos(arc),0,1.18*sin(arc)))*(rad+lift)
        for k in range(6):
            v=k/2.5-1.
            rows.append([casing(i/4.-1.+(.081*sin(9.1*k) if i==8 else .0),v,.36) for i in range(9)])
        g.grid(rows,'tally',False,False,flip=True)
        g.tube([row[-1] for row in rows],.34,'edge',4)
        g.tube([row[0] for row in rows],.26,'thread',4)
        for k in (1,2,4):
            g.tube([casing(.14*i-.65,k*.31-.81,.51) for i in range(5)],.27,'thread',4)
    cup=g.emit(head=True)
    if handled:
        def scuff(v):
            x,y,z=v
            worn=gauss((z-h+15-.36*x)/8.)*gauss((x-33)/16)
            rub=gauss((z-h-34)/11.)*gauss((x-20)/19)
            return .93*worn+.78*rub
        cup.data.attributes.new(NAME+'Case','FLOAT','POINT').data.foreach_set('value',[scuff(v) for v in g.verts])

def microphone(a):
    j=-a.s
    g=a.group('Boom')
    h=a.hz+(-3.2*j if a.s<0 else 0)
    c=V((-26,121*j,h-14))
    g.cyl(c,Y,12.3,18,'case',2,32)
    g.cyl(c+Y*(10*j),Y,9.7,4.3,'spring',.75,28)
    g.cyl(c+Y*(12*j),Y,7.6,2.3,'case',.65)
    g.cyl(c+Y*(13.6*j),Y,3.6,2,'tool',.65,14)
    g.box(c+Y*(14.6*j),(5,.36,1.0),'lining',.11)
    # The smaller wire slackens round the primary metal tube, then passes
    # through a pair of dark bindings into a screened microphone.
    # Port boom is set higher, just off the side of the mouth. Keep air
    # between the bent tube and the sill as the headset dips.
    if j>0:
        path=spline([(-28,127,h-15),(-48,126,h-22),(-72,116,h-30),
                     (-92,103,h-38),(-109,91,h-47),(-121,83,h-52),
                     (-128,73,h-53)],5)
        tip=V((-130,64,h-53))
    else:
        path=spline([(-28,-127,h-15),(-50,-128,h-23),(-71,-115,h-33),
                     (-93,-96,h-44),(-107,-76,h-51),(-116,-45,h-56),(-121,-32,h-55)],5)
        tip=V((-122,-23,h-56))
    wire=[]
    for k,q in enumerate(path):
        u=k/(len(path)-1)
        slack=gauss((u-.394)/.139)
        wire.append(V(q)+V((.9+sin(u*pi)+3.5*slack,j*(.25-6.8*slack),-3.25-3.4*slack)))
    g.tube(path,2.04,'tool',12)
    g.tube(wire,1.17,'rubber',7)
    for i,k in ((0,5),(19,21),(27,30)):
        g.tube([V(q).lerp(w,.42) for q,w in zip(path[i:k+1],wire[i:k+1])],3.88,'spring' if i==0 else 'rubber',10)
    g.cyl(path[-1],Y,5.4,7,'spring',.63)
    g.lathe(tip,X,[(-10,5),(-8,7),(-5,9.1),(2,9.5),(7,9),(9,7),(9.4,5.6)],'rubber',26,.76)
    g.lathe(tip,X,[(-1.7,10.1),(.7,10.1)],'piping',26,.76)
    g.cyl(tip+X*9.3,X,5.3,1.3,'lining',.44)
    g.emit(head=True)

def station(a):
    chassis(a)
    cushion(a)
    chair(a)
    map_pocket(a)
    trousers(a)
    coverall(a)
    collar(a)
    restraints(a)
    head(a)
    headset_band(a)
    microphone(a)
    for j in SIDES:
        earpiece(a,j)
        if a.s>0 or j<0:
            sleeve(a,j)
            hand(a,j)

def build():
    col=bpy.data.collections.new('CREW')
    bpy.context.scene.collection.children.link(col)
    mats=finishes()
    for s in SIDES:
        station(Pilot(s,col,mats))
