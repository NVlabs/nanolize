"""The Last Reel | two projector mechanisms, motors and 3-inch flat objectives.

All dimensions below are in local millimetres. X is towards the operator, Y down
the throw. The film-side casting stops behind the works at X=-45. The fan,
selector and optical changes use native actions. No render-time dependencies.

Round two
  - Unit.casting, fore_end, door and gearbox define the chamber boundary.
  - Unit.optics owns the clear pupil, focus_slide, barrel_marks and the spill.
  - Unit.selectors, handbrake and motor_wires build the operator controls.
  - finish_surface controls the wrinkle finish. Unit.wear adds local handling.
  - Dimensions passed to panel are full XYZ spans. Its axis points out of the
    panel face. turn expects (distance along axis, radius) profiles in mm.
  - Repeated discs, plates and screws share geometry, including across units.
    Copy object.data first if modifying a shared part after assembly.
"""
import math, random
from math import sin, cos, pi, tau, radians, hypot
from mathutils import Vector, Matrix
import bpy
import base as b

SEED = 190678
MACHINES = ('I','II')
HINGE_HEIGHTS = (-96,48)
GEAR_LAYOUT = ((87,16,43,28),(15,-74,34,22),(-59,10,38,24))  # z, y, radius, teeth
DRIVE_RODS = 4
MOTOR_LEADS = 2
GRILLE_RADII = tuple(range(19,81,10))
FOCUS_TICKS = 11
FAN_BLADES = 7
MOTOR_RIBS = 24
FAN_RPM = 1735.0  # selected running speed for a 60 Hz induction motor
FOCUS_TEETH = 52
FRAME_FLUTES = 38
SPILL_WATTS = .245
SIGHT_GLOW = .64
POWER_COMPRESSION = .76
BARE_GLASS = 55.
PA = 'HEAD_'
mm = lambda a: Vector(a)*.001
OPERATOR = Matrix(((0,0,1),(1,0,0),(0,1,0))).to_euler()
YMIN,YMAX = [1000*x for x in b.HEAD_Y]
XMIN,XMAX = [1000*x for x in b.HEAD_X]
ZMIN,ZMAX = [1000*x for x in b.HEAD_Z]
SMIN,SMAX = [1000*x for x in b.SOUND_Y]
BASE,DECK = [1000*x for x in b.SOUND_Z]
MU = 1000*b.MUZZLE
BR = 500*b.BARREL_D
PR = 500*b.PUPIL

def material(tag, col, rough, metal=0., coat=0.):
    m=bpy.data.materials.new(PA+tag)
    m.diffuse_color=(*col,1)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    for k,v in [('Base Color',(*col,1)),('Roughness',rough),('Metallic',metal),('Coat Weight',coat),('Coat Roughness',.16)]:
        p.inputs[k].default_value=v
    return m

def palette():
    global undercoat,patch,soot,diecast,pewter,scallop,blued,pickup,etch,cast_rim,china
    global plate,smoked,lining,oilyglass,smear
    global paint, casing, edge, gun, nickel, silver, brass, gold, rubber, knob, ivory, red, yellow, oil, fog, glass, violet, pupil, tape
    paint=material('Blue graphite | baked wrinkle',(.053,.061,.065),.37,.24,.12)
    casing=material('Chassis | black olive',(.074,.084,.073),.4,.21,.09)
    edge=material('Worn high spots',(.234,.228,.189),.36,.72)
    gun=material('Oxide steel',(.09,.095,.093),.29,.74)
    nickel=material('Nickel',(.43,.39,.32),.26,.85)
    silver=material('Slide alloy',(.37,.39,.406),.28,.72)
    brass=material('Tarnished bronze',(.36,.194,.067),.34,.77)
    gold=material('Anodised champagne',(.544,.315,.114),.278,.85,.105)
    rubber=material('Baffle and cords',(.013,.014,.013),.63)
    knob=material('Moulded phenolic',(.024,.016,.013),.23,.08,.33)
    ivory=material('Aged infill',(.56,.466,.324),.54)
    china=material('Sound | chalked infill',(.792,.728,.581),.49,.02,.085)
    red=material('Vermilion',(.42,.048,.026),.36)
    yellow=material('Replacement | yellow phenolic',(.55,.322,.087),.38,.082,.145)
    undercoat=material('Old red primer',(.087,.045,.022),.63,.23)
    patch=material('Touch-up brush enamel',(.091,.102,.082),.24,.18,.44)
    soot=material('Carbon residue',(.008,.007,.005),.89)
    # Separately painted pickup door. The warm-grey finish has chalked
    # around this cover, while the frequently handled rims polish up.
    diecast=material('Pickup | old grey lacquer',(.145,.159,.146),.395,.14,.14)
    pewter=material('Brushed sound door trim',(.564,.529,.435),.31,.49,.09)
    scallop=material('Driven plate | turned aluminium',(.5,.481,.415),.28,.45,.12)
    blued=material('Heat blued retaining steel',(.053,.067,.092),.26,.59,.09)
    pickup=material('Drive | dull nickel silver',(.347,.31,.255),.38,.39,.18)
    etch=material('Ground register',(.103,.091,.063),.45,.42)
    cast_rim=material('Raw cast aluminium',(.378,.345,.267),.51,.51)
    oil=material('Oil',(.149,.058,.009),.21,.22,.5)
    fog=material('Oxidised sight glass',(.118,.099,.057),.49,.32,.11)
    glass=material('Clear plate',(.067,.084,.091),.13,.54,.52)
    t=glass.node_tree
    tr=t.nodes.new('ShaderNodeBsdfTransparent')
    mix=t.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.19
    t.links.new(tr.outputs[0],mix.inputs[1])
    t.links.new(t.nodes['Principled BSDF'].outputs[0],mix.inputs[2])
    t.links.new(mix.outputs[0],t.nodes['Material Output'].inputs[0])
    oilyglass=glass.copy()
    oilyglass.name=PA+'Drive glazing'
    oilyglass.node_tree.nodes.get('Mix Shader').inputs[0].default_value=.38
    smear=material('Mineral oil print',(.093,.051,.018),.13,.4,.43)
    lining=material('Warmed enamel return',(.38,.33,.215),.41,.14,.1)
    violet=material('Bloomed glass',(.028,.014,.062),.093,.52,.44)
    pupil=material('EMIT_I_pupil',(.079,.047,.096),.103,.4,.35)
    # The outer coating supplies the reflection of the six-element lens.
    for optic in (violet,pupil):
        ps=optic.node_tree.nodes['Principled BSDF']
        ps.inputs['Thin Film Thickness'].default_value=119
        ps.inputs['Thin Film IOR'].default_value=1.38
        ps.inputs['Coat Tint'].default_value=(.69,.586,.955,1)
        ps.inputs['Coat Roughness'].default_value=.073
        ps.inputs['Specular Tint'].default_value=(.48,.35,.905,1)
    n=pupil.node_tree.nodes['Principled BSDF']
    n.inputs['Emission Color'].default_value=(.83,.90,1,1)
    # The front glass rolls over into a darker violet rim. The physical
    # aperture remains 40 mm when the film has gone through.
    nt=pupil.node_tree
    coords=nt.nodes.new('ShaderNodeTexCoord')
    flat=nt.nodes.new('ShaderNodeVectorMath')
    flat.operation='MULTIPLY'
    flat.inputs[1].default_value=(1.,0.,1.)
    nt.links.new(coords.outputs['Generated'],flat.inputs[0])
    dist=nt.nodes.new('ShaderNodeVectorMath')
    dist.operation='DISTANCE'
    dist.inputs[1].default_value=(.5,0.,.5)
    nt.links.new(flat.outputs[0],dist.inputs[0])
    tint=nt.nodes.new('ShaderNodeValToRGB')
    tint.color_ramp.elements[0].color=(.91,.946,1.,1)
    tint.color_ramp.elements[1].position=.5
    tint.color_ramp.elements[1].color=(.19,.13,.41,1.)
    tint.color_ramp.elements.new(.413).color=(.69,.804,.977,1.)
    nt.links.new(dist.outputs['Value'],tint.inputs[0])
    nt.links.new(tint.outputs[0],n.inputs['Emission Color'])
    b.projected_level(n.inputs['Emission Strength'],'default_value',BARE_GLASS,POWER_COMPRESSION)
    pupil.cycles.emission_sampling='NONE'
    plate=material('Black etched plate',(.023,.022,.019),.345,.35,.1)
    smoked=material('EMIT_I_spot_sight',(.023,.016,.014),.151,.18,.33)
    # Filtered glimpse of the continuously burning arc, independent of print.
    t=smoked.node_tree
    coord=t.nodes.new('ShaderNodeTexCoord')
    d=t.nodes.new('ShaderNodeVectorMath')
    d.operation='DISTANCE'
    # The arc drifts by a fraction of the reticle interval as the carbons
    # advance. This is upstream of the picture. No imitation shutter flash.
    for g in range(0,b.TOTAL+4,2):
        d.inputs[1].default_value=(1.,.477+.012*sin(g*.162)+.004*sin(.842*g),
                                      .523+.032*sin(g*.089)+.011*sin(.56*g)*sin(.157*g))
        d.inputs[1].keyframe_insert('default_value',frame=g)
    b.story(t)
    t.links.new(coord.outputs['Generated'],d.inputs[0])
    v=t.nodes.new('ShaderNodeValToRGB')
    warp=t.nodes.new('ShaderNodeTexNoise')
    warp.inputs['Scale'].default_value=13; warp.inputs['Detail'].default_value=4.5
    t.links.new(coord.outputs['Generated'],warp.inputs[0])
    uneven=t.nodes.new('ShaderNodeMath')
    uneven.operation='MULTIPLY_ADD'
    uneven.inputs[1].default_value=.091; uneven.inputs[2].default_value=-.044
    t.links.new(warp.outputs['Fac'],uneven.inputs[0])
    length=t.nodes.new('ShaderNodeMath')
    length.operation='ADD'
    t.links.new(uneven.outputs[0],length.inputs[0])
    t.links.new(d.outputs['Value'],length.inputs[1])
    t.links.new(length.outputs[0],v.inputs[0])
    ramp=v.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].color=(1.,.59,.147,1.)
    ramp.elements[1].position=.67
    ramp.elements[1].color=(.001,.0005,.0003,1)
    ramp.elements.new(.032).color=(.77,.341,.074,1)
    ramp.elements.new(.107).color=(.097,.026,.004,1)
    ramp.elements.new(.37).color=(.008,.0025,.001,1)
    t.links.new(v.outputs[0],t.nodes['Principled BSDF'].inputs['Emission Color'])
    t.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=SIGHT_GLOW
    smoked.cycles.emission_sampling='NONE'
    tape=material('Old masking tape',(.382,.257,.116),.79)


# Wrinkle enamel, the sharpness of mill cuts and the thin film left by handling.
# Using object space keeps the finish glued to things that move.
def finish_surface(m,grain,relief,colour_variation=.16,polish=.15,wear=0,lathe=False):
    t=m.node_tree; n=t.nodes; link=t.links.new
    bs=n['Principled BSDF']
    col=tuple(bs.inputs['Base Color'].default_value)[:3]
    rough=bs.inputs['Roughness'].default_value
    coord=n.new('ShaderNodeTexCoord').outputs['Object']
    def mathnode(op,a,b,limit=False):
        v=n.new('ShaderNodeMath'); v.operation=op; v.use_clamp=limit
        for val,s in zip((a,b),v.inputs):
            if isinstance(val,(float,int)): s.default_value=val
            else: link(val,s)
        return v.outputs[0]
    def mul(a,b): return mathnode('MULTIPLY',a,b)
    def add(a,b): return mathnode('ADD',a,b)
    def ramp(a,start,slope): return mathnode('MULTIPLY',add(a,-start),slope,True)
    def mix(a,b,q):
        v=n.new('ShaderNodeMixRGB')
        link(q,v.inputs[0])
        for val,s in zip((a,b),list(v.inputs)[1:]):
            if isinstance(val,tuple): s.default_value=(*val,1)
            else: link(val,s)
        return v.outputs[0]
    def noise(scale,octaves,vector=coord):
        v=n.new('ShaderNodeTexNoise')
        v.inputs['Scale'].default_value=scale; v.inputs['Detail'].default_value=octaves
        v.inputs['Roughness'].default_value=.59
        link(vector,v.inputs['Vector'])
        return v.outputs['Fac']
    undulations=noise(31,3)
    grain_vector=coord
    if lathe:
        mapping=n.new('ShaderNodeVectorMath')
        mapping.operation='MULTIPLY'
        mapping.inputs[1].default_value=(.013,1.,.013)
        link(coord,mapping.inputs[0])
        grain_vector=mapping.outputs[0]
        bs.inputs['Anisotropic'].default_value=.33
        tangent=n.new('ShaderNodeTangent'); tangent.axis='Y'; tangent.direction_type='RADIAL'
        link(tangent.outputs[0],bs.inputs['Tangent'])
    fine=noise(grain,2,grain_vector)
    # Tonal spread is deliberately smaller than the change in gloss.
    ink=mix(tuple(x*(1-colour_variation) for x in col),tuple(x*(1+colour_variation) for x in col),
            ramp(add(mul(undulations,.72),mul(fine,.28)),.285,2.32))
    gloss=add(rough,mul(polish,add(mul(3.,undulations),-1.5)))
    if wear:
        attr=n.new('ShaderNodeAttribute')
        attr.attribute_name='HEAD_burnish'
        outer=attr.outputs['Fac']
        broken=noise(251,3)
        field=add(add(mul(broken,.62),mul(fine,.22)),mul(undulations,.16))
        rub=mul(outer,ramp(field,.41,3.65))
        bare=mul(outer,ramp(add(field,mul(.166,outer)),.689,27))
        gloss=add(gloss,mul(-.126,rub))
        ink=mix(ink,(.125,.115,.087),mul(rub,.58*wear))
        ink=mix(ink,(.319,.296,.241),mul(bare,wear))
        link(add(.24,mul(bare,.51)),bs.inputs['Metallic'])
    link(ink,bs.inputs['Base Color']); link(gloss,bs.inputs['Roughness'])
    if relief:
        bump=n.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.67
        bump.inputs['Distance'].default_value=.001*relief
        link(fine,bump.inputs['Height'])
        link(bump.outputs[0],bs.inputs['Normal'])
        if bs.inputs['Coat Weight'].default_value>0: link(bump.outputs[0],bs.inputs['Coat Normal'])

def surface_library():
    finish_surface(diecast,365,.44,.35,.22,.97)
    finish_surface(pewter,765,.041,.24,.27)
    finish_surface(scallop,1052,.018,.25,.17)
    finish_surface(blued,1203,.023,.35,.21)
    finish_surface(pickup,514,.07,.34,.19)
    finish_surface(cast_rim,1120,.065,.32,.26)
    finish_surface(patch,412,.065,.19,.28)
    finish_surface(lining,548,.075,.21,.22)
    finish_surface(oilyglass,169,.077,.54,.29)
    finish_surface(plate,741,.033,.16,.25)
    finish_surface(smoked,710,.007,.28,.094)
    finish_surface(paint,385,.46,.38,.22,.98)
    finish_surface(casing,410,.34,.32,.21,.90)
    finish_surface(rubber,920,.039,.23,.15)
    finish_surface(knob,1396,.016,.17,.24)
    finish_surface(yellow,735,.034,.21,.23)
    finish_surface(nickel,1310,.026,.13,.21)
    finish_surface(gun,1020,.039,.27,.27)
    finish_surface(brass,991,.04,.34,.28)
    finish_surface(edge,445,.068,.29,.26)
    finish_surface(silver,1010,.029,.13,.16)
    finish_surface(gold,1215,.023,.18,.24,lathe=True)
    # Bleached and abraded at the crown, resin dark where it meets the
    # stem. The grip is turned locally about Z so the stain moves with it.
    nt=yellow.node_tree
    n=nt.nodes
    bs=n['Principled BSDF']
    v=n.new('ShaderNodeTexCoord')
    z=n.new('ShaderNodeSeparateXYZ')
    nt.links.new(v.outputs['Generated'],z.inputs[0])
    variation=n.new('ShaderNodeTexNoise')
    variation.inputs['Scale'].default_value=6.6
    variation.inputs['Detail'].default_value=3.5
    nt.links.new(v.outputs['Generated'],variation.inputs[0])
    field=n.new('ShaderNodeMath')
    field.operation='MULTIPLY_ADD'
    nt.links.new(variation.outputs[0],field.inputs[0])
    field.inputs[1].default_value=.26
    nt.links.new(z.outputs[2],field.inputs[2])
    tint=n.new('ShaderNodeValToRGB')
    nt.links.new(field.outputs[0],tint.inputs[0])
    ramp=tint.color_ramp
    ramp.elements[0].color=(.185,.12,.08,1)
    ramp.elements[0].position=.173
    ramp.elements[1].color=(1.,1.,1.,1.)
    ramp.elements[1].position=.905
    ramp.elements.new(.335).color=(.89,.76,.45,1)
    ramp.elements.new(.829).color=(1.,.84,.54,1)
    ramp.elements.new(.99).color=(1.19,1.34,2.08,1)
    mixed=n.new('ShaderNodeMixRGB')
    mixed.blend_type='MULTIPLY'; mixed.inputs[0].default_value=.86
    nt.links.new(bs.inputs['Base Color'].links[0].from_socket,mixed.inputs[1])
    nt.links.new(tint.outputs[0],mixed.inputs[2])
    nt.links.new(mixed.outputs[0],bs.inputs['Base Color'])
    finish_surface(tape,912,.066,.28,.11)
    finish_surface(fog,350,.038,.64,.25)

def touch_polish(ob,places):
    """Dry hand wear in the recesses of the controls. Each ellipse is a
    contact area in local millimetres. Leave the film side free of lubricant."""
    m=ob.material_slots[0].material.copy()
    m.name=ob.name+' | rubbed'
    ob.material_slots[0].link='OBJECT'
    ob.material_slots[0].material=m
    nt=m.node_tree
    n=nt.nodes
    bs=n['Principled BSDF']
    link=nt.links.new
    coord=n.new('ShaderNodeTexCoord').outputs['Object']
    def mathnode(typ,a,b,clamp=False):
        node=n.new('ShaderNodeMath'); node.operation=typ; node.use_clamp=clamp
        for i,q in enumerate([a,b]):
            if isinstance(q,(int,float)): node.inputs[i].default_value=q
            else: link(q,node.inputs[i])
        return node.outputs[0]
    mask=0.
    for centre,radii in places:
        origin=n.new('ShaderNodeVectorMath')
        origin.operation='SUBTRACT'
        link(coord,origin.inputs[0])
        origin.inputs[1].default_value=mm(centre)
        scale=n.new('ShaderNodeVectorMath')
        scale.operation='MULTIPLY'
        link(origin.outputs[0],scale.inputs[0])
        scale.inputs[1].default_value=tuple(1000./r for r in radii)
        dist=n.new('ShaderNodeVectorMath')
        dist.operation='LENGTH'
        link(scale.outputs[0],dist.inputs[0])
        mask=mathnode('MAXIMUM',mask,mathnode('SUBTRACT',1.,dist.outputs['Value'],True))
    rubbed=n.new('ShaderNodeTexNoise')
    link(coord,rubbed.inputs['Vector'])
    rubbed.inputs['Scale'].default_value=142
    rubbed.inputs['Detail'].default_value=5.
    rubbed.inputs['Roughness'].default_value=.67
    mask=mathnode('MULTIPLY',mask,mathnode('MULTIPLY',2.05,rubbed.outputs['Fac']),True)
    mask=mathnode('MULTIPLY',mask,1.24,True)
    # Rubbed enamel darkens in diffuse light, catches the sheen of a sleeve.
    for socket,col in [('Base Color',(.018,.016,.013,1)),('Roughness',(.159,.159,.159,1))]:
        q=bs.inputs[socket]
        mix=n.new('ShaderNodeMixRGB')
        link(mathnode('MULTIPLY',.89,mask),mix.inputs[0])
        link(q.links[0].from_socket,mix.inputs[1])
        mix.inputs[2].default_value=col
        link(mix.outputs[0],q)

def cable_jacket():
    """Coal-grey braided cotton. The picks run around the individual lead,
    measured by distance down the bent neutral axis, even in motion."""
    m=material('Waxed iron grey braid',(.066,.060,.055),.57,.015,.05)
    nt=m.node_tree; n=nt.nodes; link=nt.links.new
    bs=n['Principled BSDF']
    uv=n.new('ShaderNodeTexCoord')
    xy=n.new('ShaderNodeSeparateXYZ')
    link(uv.outputs['UV'],xy.inputs[0])
    def op(mode,x,y=0):
        node=n.new('ShaderNodeMath');node.operation=mode
        for i,v in enumerate((x,y)):
            if isinstance(v,(float,int)): node.inputs[i].default_value=v
            else: link(v,node.inputs[i])
        return node.outputs[0]
    u,v=xy.outputs[:2]
    # Two hands cross over and under. U runs from zero to 2 pi.
    advance=op('MULTIPLY',v,3.055)
    spin=op('MULTIPLY',u,14)
    first=op('SINE',op('ADD',spin,advance))
    second=op('SINE',op('SUBTRACT',spin,advance))
    tuft=op('MAXIMUM',first,second)
    # A light thread winds through the plait.
    tracer=op('POWER',op('MAXIMUM',op('COSINE',op('ADD',u,op('MULTIPLY',v,.218214286))),0.),44.)
    grain=n.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value=177.
    grain.inputs['Detail'].default_value=3.3
    link(uv.outputs['Object'],grain.inputs[0])
    colour=n.new('ShaderNodeValToRGB')
    cr=colour.color_ramp
    cr.elements[0].position=.06
    cr.elements[0].color=(.008,.007,.006,1.)
    cr.elements[1].color=(.126,.094,.056,1.)
    cr.elements.new(.72).color=(.041,.039,.036,1.)
    strength=op('ADD',op('MULTIPLY',tuft,.31),op('MULTIPLY',grain.outputs[0],.74))
    link(op('ADD',strength,op('MULTIPLY',tracer,.41)),colour.inputs[0])
    link(colour.outputs[0],bs.inputs['Base Color'])
    bump=n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.6
    bump.inputs['Distance'].default_value=.000135
    link(tuft,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
    return m

def uvw(axis,u,v,w):
    if axis=='x': return (w,u,v)
    if axis=='y': return (u,w,-v)
    return (u,v,w)

def rounded(w,h,r,n=6):
    r=max(.001,min(r,w*.4999,h*.4999))
    for u,v,a in [(1,1,0),(-1,1,1),(-1,-1,2),(1,-1,3)]:
        for j in range(n+1):
            ang=(a+j/n)*pi/2
            yield (u*(w*.5-r)+r*cos(ang),v*(h*.5-r)+r*sin(ang))

class Unit:
    def __init__(self,i,col):
        self.i=i
        self.rng=random.Random(SEED+i)
        self.tag=PA+MACHINES[i]+'_'
        self.col=col
        self.chip_vertices=[]; self.chip_faces=[]; self.chip_finish=[]
        self.root=None
        self.root=self.obj('Bed',None)
        self.root.matrix_world=b.MATS[i]
        self.root.empty_display_size=.05

    def obj(self,name,data,p=(0,0,0),rot=None,parent=None):
        ob=bpy.data.objects.new(self.tag+name,data)
        self.col.objects.link(ob)
        ob.parent=parent or self.root
        ob.location=mm(p)
        if rot is not None: ob.rotation_euler=rot
        if data is None: ob.empty_display_size=.012
        return ob

    def mesh(self,name,p,verts,faces,m,rot=None,smooth=0,parent=None):
        me=bpy.data.meshes.new(self.tag+name)
        me.from_pydata([tuple(x*.001 for x in v) for v in verts],[],faces)
        me.materials.append(m)
        if smooth:
            me.polygons.foreach_set('use_smooth',[True]*len(faces))
            me.set_sharp_from_angle(angle=radians(smooth))
        return self.obj(name,me,p,rot,parent)

    def loft(self,name,p,rings,m,closed=False,rot=None,smooth=45,parent=None):
        n=len(rings[0])
        k=len(rings)
        faces=[]
        for j in range(k if closed else k-1):
            a,b0=n*j,n*((j+1)%k)
            for l in range(n):
                q=(l+1)%n
                faces.append((a+l,a+q,b0+q,b0+l))
        if not closed:
            faces.extend([tuple(reversed(range(n))),tuple(range(n*(k-1),n*k))])
        ob=self.mesh(name,p,[v for ring in rings for v in ring],faces,m,rot,smooth,parent)
        # Interpolate the wear over the radius and both lands of the fillet.
        if m in (paint,casing,diecast) and k in (6,8,9):
            attr=ob.data.attributes.new('HEAD_burnish','FLOAT','POINT')
            weights=[.0,.66,.0,.0,1.,0.,.0,.44,.0]
            attr.data.foreach_set('value',[weight for weight in weights[:k] for j in range(n)])
        return ob

    def turn(self,name,p,profile,m,axis='x',n=40,loop=False,rot=None,parent=None,smooth=42):
        cir=[(cos(tau*j/n),sin(tau*j/n)) for j in range(n)]
        rings=[[uvw(axis,r*c,r*s,w) for c,s in cir] for w,r in profile]
        return self.loft(name,p,rings,m,loop,rot,smooth if n>9 else 0,parent)

    def disc(self,name,p,r,d,m,axis='x',bev=.55,n=32,bore=0,rot=None,parent=None):
        key=('disc',r,d,m,axis,bev,n,bore)
        if key in library:
            return self.obj(name,library[key],p,rot,parent)
        a=d/2; e=min(bev,a*.82,(r-bore)*.42)
        profile=[(-a,r-e),(-a+e*.29,r-e*.29),(-a+e,r),(a-e,r),(a-e*.29,r-e*.29),(a,r-e)] if e else [(-a,r),(a,r)]
        if bore: profile += [(a,bore),(-a,bore)]
        ob=self.turn(name,p,profile,m,axis,n,bool(bore),rot,parent)
        library[key]=ob.data
        return ob

    def panel(self,name,p,dim,m,r=4,bev=1,rim=0,axis='x',n=5,rot=None,parent=None):
        d,w,h={'x':dim,'y':(dim[1],dim[0],dim[2]),'z':(dim[2],dim[0],dim[1])}[axis]
        a=d/2; e=min(bev,a*.94,r*.95)
        if rim: e=min(e,rim*.43)
        key=('panel',dim,m,r,bev,rim,axis,n)
        if key in library:
            return self.flat_normals(self.obj(name,library[key],p,rot,parent),dim,e)
        profile=[(-a,e),(-a+.293*e,.293*e),(-a+e,0),(a-e,0),(a-.293*e,.293*e),(a,e)] if e else [(-a,0),(a,0)]
        if rim:
            profile += [(a,rim-e),(a-e,rim),(-a,rim)]
        rings=[[uvw(axis,u,v,dep) for u,v in rounded(w-2*t,h-2*t,r-t,n)] for dep,t in profile]
        ob=self.loft(name,p,rings,m,bool(rim),rot,53,parent)
        library[key]=ob.data
        return self.flat_normals(ob,dim,e)

    def flat_normals(self,ob,dim,e):
        if e and max(dim)>25:
            wn=ob.modifiers.new('Casting flats','WEIGHTED_NORMAL')
            wn.keep_sharp=True
            wn.weight=26
        return ob

    def wire(self,name,pts,r,m,parent=None):
        c=bpy.data.curves.new(self.tag+name,'CURVE')
        c.dimensions='3D'; c.resolution_u=6; c.bevel_resolution=2
        c.bevel_depth=.001*r; c.use_fill_caps=True
        spline=c.splines.new('BEZIER')
        spline.bezier_points.add(len(pts)-1)
        for knot,pt in zip(spline.bezier_points,pts):
            knot.co=mm(pt)
            knot.handle_left_type=knot.handle_right_type='AUTO'
        c.materials.append(m)
        return self.obj(name,c,parent=parent)

    def text(self,name,p,body,size,m,angle=0,parent=None):
        c=bpy.data.curves.new(self.tag+name,'FONT')
        c.body=body; c.align_x='CENTER'; c.align_y='CENTER'
        c.size=.001*size; c.extrude=.000035; c.resolution_u=3
        c.materials.append(m)
        rot=(Matrix.Rotation(angle,3,'X')@OPERATOR.to_matrix()).to_euler()
        return self.obj(name,c,p,rot,parent)

    def screw(self,p,r=4.2,m=None,tilt=0):
        """Linked slotted fillisters. The slot has two walls and a dark floor."""
        m=m or nickel
        a=self.rng.random()*pi
        x,y,z=p
        p=(x+(.58 if tilt else 0),y,z)
        rot=(a,tilt,0)
        if m in screw_meshes:
            ob=self.obj('Slotted screw',screw_meshes[m],p,rot)
        else:
            verts=[]; faces=[]; indices=[]
            def stack(rings,idx):
                n=len(rings[0]); base=len(verts)
                for j,ring in enumerate(rings):
                    verts.extend(ring)
                    if j:
                        a=base+n*(j-1)
                        for k in range(n):
                            q=(k+1)%n
                            faces.append((a+k,a+q,a+q+n,a+k+n))
                            indices.append(idx)
                faces.append(tuple(range(base+n-1,base-1,-1)))
                indices.append(idx)
                faces.append(tuple(range(len(verts)-n,len(verts))))
                indices.append(idx)
            def radial(profile,idx):
                stack([[(d,rad*cos(j*tau/20),rad*sin(j*tau/20)) for j in range(20)] for d,rad in profile],idx)
            radial([(-.13,1.16),(.05,1.22),(.122,1.19),(.147,1.11)],0)
            radial([(.129,.956),(.205,.99)],2)
            for sign in (-1,1):
                rings=[]
                for d,rad,gap in [(.198,1,.128),(.358,1,.128),(.459,.94,.128),(.508,.82,.16)]:
                    phi=math.asin(gap/rad)
                    rings.append([(d,sign*rad*cos(phi+(pi-2*phi)*j/12),sign*rad*sin(phi+(pi-2*phi)*j/12)) for j in range(13)])
                stack(rings,1)
            ob=self.mesh('Slotted screw',p,verts,faces,gun,rot,35)
            ob.data.materials.append(m); ob.data.materials.append(rubber)
            ob.data.polygons.foreach_set('material_index',indices)
            screw_meshes[m]=ob.data
        ob.scale=(r,r,r)
        return ob

    def spot_sight(self):
        P,D=self.panel,self.disc
        # The little smoked square on the lamp side sits back under a hood.
        P('Spot sight bezel',(65,-136,8),(12,81,86),gun,8,2.3,8)
        P('Spot gasket',(66.8,-136,8),(2.3,68,73),rubber,5,.6,3)
        P('Smoked inspection plate',(64.5,-136,8),(3.6,65,70),smoked if not self.i else violet,4,.6)
        P('Spot retainer',(69.8,-136,8),(1.7,68,73),edge,4,.32,2.2)
        P('Hood lip',(71,-136,50),(18,76,4.5),paint,2,.8)
        for j in (-1,1):
            for k in (-1,1):
                self.screw((71,-136+j*35.7,8+k*38),2.5,edge)
        # A pair of engraved crosses to register the arc, visible obliquely.
        for j in (-1,1):
            P('Etched reference',(66.41,-136+j*21,8),(.085,14,.52),etch,.19,0,n=1)
            P('Etched reference',(66.41,-136,8+j*23),(.085,.52,15),etch,.19,0,n=1)
        D('Etched reference',(66.432,-136,8),13,.054,etch,bev=0,bore=12.55)
        # Fine abrasion within the lip where the retainer was prised off.
        if not self.i:
            for a in (-.08,.26,1.62,-1.17):
                self.flake((71.03,-170.1+1.9*sin(3*a),-23+9*a),1.13,2.14,cast_rim,a,.38,15)
            self.flake((71.04,-130,47.4),9,.77,edge,.026,.42,37)
        # Top and lower bosses over the joint with the arc's snout.
        P('Shutter relief',(61,-136,75),(5,63,11),paint,5,1.7)
        P('Shutter relief',(61,-136,88),(5,64,8),paint,3.8,1.5)
        P('Rib burnish',(63.5,-140,75.6),(.2,47,1.7),edge,.65,.07)
        P('Rib burnish',(63.5,-132,88.6),(.2,35,1.2),gun,.52,.07)
        # Narrow flanges where the rear cover is clamped to the mechanism.
        P('Latch tongue',(64,-173,-65),(7,22,41),gun,5,.75)
        D('Fastener collar',(68,-173,-56),8,3,edge,bev=.62)
        self.screw((69.5,-173,-56),4.3,brass)
        P('Lock tab',(70,-175,-69),(7,12,28),edge,5,2.1,rot=(-.24,0,0))

    def inspection(self):
        P,D=self.panel,self.disc
        # Pressed return and a black seal around the sound window.
        P('Inspection sash',(83,-161,-254),(17,94,101),diecast,12,3,10)
        P('Inspection rebate',(89.7,-161,-254),(2,79,86),pewter,6,.5,3)
        P('Inspection recess',(77.6,-161,-254),(3,80,86),rubber,6,.78)
        P('Inspection pane',(88.25,-161,-254),(2.5,77,84),glass,6,.55)
        D('Inner bearing',(79.9,-161,-254),32,2.7,casing,bev=.75,n=48)
        D('Bearing race',(81.4,-161,-254),30,3.3,pewter,bev=.65,n=48,bore=26)
        D('Hardened shoulder',(82.4,-161,-254),26,1.9,blued,bev=.43,n=48,bore=23.6)
        # The reduction shaft seen through the service window. Half the
        # speed of the holdback sprocket, driven as long as the motor is on.
        shaft=self.obj('Inspection shaft',None,(0,-161,-254))
        if not self.i:
            for g in (0,b.TOTAL+2):
                shaft.rotation_euler.x=.72-tau*2*g/b.FPS
                shaft.keyframe_insert('rotation_euler',index=0,frame=g)
            shaft.animation_data.action.fcurves[0].keyframe_points[0].interpolation='LINEAR'
            b.story(shaft)
        D('Spindle spline',(85.7,0,0),5.93,1.1,blued,bev=.3,parent=shaft)
        D('Machined shoulder',(83.9,0,0),15.91,.79,scallop,bev=.27,n=48,bore=10.8,parent=shaft)
        D('Concentric wear',(84.28,0,0),13,.13,edge,bev=0,n=48,bore=12.55,parent=shaft)
        D('Scored shoulder',(84.28,0,0),14,.13,pickup,bev=0,n=48,bore=13.74,parent=shaft)
        for j in range(2):
            a=.84+j*pi
            D('Spanner hole',(84.3,12.9*cos(a),12.9*sin(a)),1.69,.22,rubber,bev=.06,n=14,parent=shaft)
        P('Spindle key',(86.98,0,0),(.27,6.5,1.53),rubber,.41,.075,n=2,parent=shaft)
        # A worn inspection dash, cut short at the shoulder. Asymmetry
        # keeps this readable even where a regular bolt circle would alias.
        P('Paint dash',(83.31,-18.8,-6.1),(.47,5.6,3.14),ivory,.81,.14,n=2,rot=(.305,0,0),parent=shaft)
        P('Paint fleck',(83.31,-18,-8.03),(.44,2.53,.65),ivory,.28,.11,n=1,rot=(.19,0,0),parent=shaft)
        D('Flywheel return',(81.75,0,0),23,2.7,pickup,bev=.52,n=48,bore=17,parent=shaft)
        D('Face',(82.5,0,0),17,2.4,edge,bev=.85,n=40,parent=shaft)
        D('Spindle',(84.6,0,0),8,4,brass,bev=.65,n=6,parent=shaft)
        D('Spindle end',(86.3,0,0),4.5,1.1,pewter,bev=.16,parent=shaft)
        for j in range(3):
            a=j*tau/3+.61
            D('Bearing bolt',(83.6,20*cos(a),20*sin(a)),2.75,1.6,scallop if j else brass,n=12,parent=shaft)
            D('Bolt socket',(84.42,20*cos(a),20*sin(a)),1.42,.18,gun,bev=0,n=6,parent=shaft)
        # Spring retainer, with plier holes at the split.
        self.wire('Race spring',[(83.67,-161+27.38*cos(.46+k*.246),-254+27.38*sin(.46+k*.246)) for k in range(25)],.65,gun)
        for a in (.46,.069):
            D('Circlip ear',(83.65,-161+27*cos(a),-254+27*sin(a)),2.4,1.2,gun,n=16,bore=1.14)
        self.wire('Signal braid',[(81,-198,-268),(83,-192,-282),(82,-173,-289),(81,-125,-291)],2.8,brass)
        for j in (-1,1):
            for k in (-1,1): self.screw((91.45,-161+41*j,-254+44*k),3.3,edge)
        P('Inspection lock',(84,-114,-263),(11,18,40),gun,5,2)
        D('Latch pin',(91,-114,-263),7,6,nickel,bev=1.2)
        P('Latch blade',(94,-112,-254),(5,7,29),knob,3,1.2,rot=(-.22,0,0))

    def serial_plate(self):
        P=self.panel
        P('Serial plate',(77,-183,-346),(2,151,44),pewter,5,.55)
        P('Black enamel',(78.05,-183,-346),(.3,147,41),plate,3,.1)
        P('Scribed border',(78.25,-183,-346),(.1,142,36),pewter,2.8,0,1.05)
        P('Serial field',(78.32,-155,-349),(.18,54,13),pewter,1,.06)
        P('Plate rule',(78.32,-183,-339),(.16,109,.74),nickel,.23,0,n=2)
        self.text('Rating',(78.29,-183,-334),'OPTICAL    SOUND',8.45,china)
        self.text('Size',(78.29,-211,-349),'35 mm',12.5,china)
        self.text('Serial',(78.47,-155,-349),'N  '+('27681' if self.i else '27653'),9.8,rubber)
        self.text('Supply',(78.29,-183,-359),'115 V      A.C.      60 CYCLES',5.1,edge)
        for y in (-248,-118): self.screw((78.2,y,-346),3.65,nickel)
        # Door lift rail, discoloured where fingers go under.
        P('Pull plate',(77.2,-177,-389),(5.4,145,21),paint,8,1.6)
        P('Pull shelf',(84,-177,-385),(18,121,11),gun,4,2)
        P('Polished pull',(93,-177,-388),(9,117,16),pickup,6,3.2)
        P('Handle bead',(97,-176,-388),(2,93,6),gun,2,.85)
        for y in (-240,-112): self.screw((79.9,y,-390),3.3,nickel)

    def casting(self):
        P,D=self.panel,self.disc
        # The shoulder for the rear shutter stops below the view down into the loop.
        for name,bounds,levels,m in [('Picture', (YMIN,YMAX),(ZMIN,ZMAX),paint),('Sound bridge',(SMIN,SMAX),(BASE,DECK),casing)]:
            y0,y1=bounds; z0,z1=levels
            y,z=(y0+y1)*.5,(z0+z1)*.5
            P(name+' casting',((XMIN+XMAX+14)/2,y,z),(XMAX-XMIN-14,y1-y0,z1-z0),m,30,9,n=9)
            P(name+' cover', (XMIN+6,y,z),(16,y1-y0-4,z1-z0-5),paint,29,5,n=8)
            P(name+' joint', (XMIN+15,y,z),(3,y1-y0-7,z1-z0-8),rubber,27,.5)
        P('Shutter casting',(-8,(YMIN-82)/2,9),(110,-82-YMIN,266),paint,23,9,n=8)
        P('Shutter cover',(50,-136,4),(13,106,255),casing,23,4,n=8)
        P('Light trap',(57,-136,4),(3,97,243),rubber,19,.7,6)
        self.shutter_lid=P('Shutter lid',(59,-136,4),(5,94,239),paint,18,2)
        self.spot_sight()
        for y in (-169,-103):
            for z in (-92,101): self.screw((61.45,y,z),4.4,edge)
        P('Framing gearbox',(-7,-137,-123),(130,98,95),paint,18,6)
        P('Framing foot',(2,-144,-163),(115,114,19),gun,9,3,axis='z')
        P('Framing shoe',(0,-144,-174),(125,123,15),casing,8,3,axis='z')
        # Clean side access to the amplifier. Separate rebates keep seams dark.
        P('Pickup housing',(-1,-188,-298),(125,218,269),casing,29,10,n=8)
        P('Pickup gasket',(61,-188,-298),(4,212,263),rubber,27,.9)
        self.sound_lid=P('Pickup access door',(67,-188,-298),(12,208,259),paint,25,4,n=8)
        P('Pressing',(74,-188,-298),(5,184,231),diecast,20,2)
        P('Drawn return',(76.5,-188,-298),(1.5,174,222),edge,16,.38,2.1)
        if not self.i:
            self.touchup((76.58,-222,-311),.28)
            self.corner_wear(self.sound_lid,0,8,1.08)
        self.inspection()
        for y in (-276,-100):
            for z in (-185,-411): self.screw((73,y,z),4.7,edge)
        P('Heel shoe',(-28,SMIN+8,-300),(246,18,116),paint,10,3,axis='y')
        x,y,z=[v*1000 for v in b.BELT_SOCKET]
        P('Belt socket',(x,y,z+3),(59,112,9),paint,11,1.8,10,axis='z')
        P('Belt throat',(x,y,z+1.28),(44,96,5.9),rubber,6,1,axis='z')

    def gearbox(self):
        P,D=self.panel,self.disc
        P('Drive cover moulding',(-224,-32,21),(38,244,303),paint,23,5,15,n=6)
        P('Drive gasket',(-237,-32,21),(8,218,278),rubber,11,2,7)
        P('Gear side glass',(-240,-32,21),(3.2,212,271),oilyglass,10,.6)
        P('Drive chamber bed',(-210,-32,21),(5,214,271),gun,10,1.6)
        # Bearing tower and shaft seen under the dark, oil-spotted glazing.
        D('Vertical shaft',(-228,-34,26),6.25,253,edge,'z',.55,20)
        for z in (-95,-15,52,131):
            P('Bearing bracket',(-220,-34,z),(22,36,15),paint,4,1.7)
            D('Oil bearing',(-228,-34,z),9.15,14,brass,'z',.45,20)
        for z,y,r,n in GEAR_LAYOUT:
            self.gear(y,z,r,n)
        for y in (-162,99):
            for z in (137,-85):
                D('Cover washer',(-210,y,z),9,3,gun,bev=.63,n=20)
                D('Cover nut',(-214,y,z),6,6,edge,bev=.51,n=6)
        P('Gearbox below',(-213,-120,-305),(13,276,241),paint,28,5)
        P('Gearbox relief',(-220,-120,-305),(10,244,215),casing,19,3,10)
        P('Service panel',(-221,-120,-305),(8,217,187),paint,10,3)
        for y in (-214,-26):
            for z in (-226,-384):
                D('Service nut',(-227,y,z),7.8,7,edge,bev=.63,n=6)
        # A small projecting sight on the drive side alone. Horizontal liquid
        # line against the four-degree rake of the machine.
        D('Oil bezel',(-215,106,-245),31,21,gun,bev=3)
        D('Oil ring',(-226,106,-245),26,5,nickel,bev=1,bore=21)
        D('Oil reservoir',(-225,106,-245),21.5,2.5,brass)
        R=21.5
        points=[(-226.6,106+R*cos(pi+j*pi/40),-245+R*sin(pi+j*pi/40)) for j in range(41)]
        points=[(x,y,z+.0695*(y-106)) for x,y,z in points]
        self.mesh('Oil level',(0,0,0),points,[tuple(reversed(range(len(points))))],oil)
        P('Meniscus',(-226.72,106,-245),(.25,43,1.5),brass,.6,.1,rot=(.0695,0,0))
        D('Sight oil',(-227.05,106,-245),21.4,.66,fog if self.i else oilyglass,bev=.21)
        for j in range(5): P('Level tick',(-227.61,92,-245+6*j),(.5,12 if j==2 else 7,1.2),ivory,.4,0,n=1)
        for z in (-288,-196):
            D('Feed union',(-217,106,z),12,17,brass,bev=1,n=6)
        self.wire('Oil feed',[(-220,106,-204),(-223,106,-178),(-216,111,-143),(-214,111,-105)],4.8,brass)
        self.wire('Oil return',[(-218,106,-291),(-217,106,-346),(-217,87,-389),(-204,40,-394)],4.5,gun)
        for z in (-124,-328): D('Pipe collar',(-215,110 if z>-140 else 106,z),7,9,edge,'z',.43,n=12)
        self.fingerprint((-241.63,-104,112),.48)


    def gear(self,y,z,r,n):
        D=self.disc
        wheel=self.obj('Helical drive',None,(-223,y,z))
        D('Wheel web',(-.1,0,0),r-3,10,gun,bev=.75,n=36,parent=wheel)
        D('Web relief',(-4.4,0,0),r-7.7,3.3,brass,bev=.42,n=40,bore=r-11,parent=wheel)
        rings=[]
        for x in (-7.2,-6.6,6.6,7.2):
            ring=[]
            for k in range(n):
                for q,h in [(0,-3),(.23,1),(.58,1),(.84,-3)]:
                    a=tau*(k+q+.039*x)/n
                    rad=r+h-(.68 if abs(x)>7 else 0)
                    ring.append((x,rad*cos(a),rad*sin(a)))
            rings.append(ring)
        rings.extend([[(-x,(r-6)*cos(tau*j/(n*4)),(r-6)*sin(tau*j/(n*4))) for j in range(n*4)] for x in (-7.2,7.2)])
        self.loft('Helix',(0,0,0),rings,edge,True,smooth=22,parent=wheel)
        D('Drive hub',(-4.8,0,0),15,7,gun,n=24,parent=wheel)
        D('Hub nut',(-10,0,0),9.5,5,edge,n=6,parent=wheel)
        D('Balance mark',(-5.7,r-15,0),2.7,1,nickel,n=12,parent=wheel)
        if not self.i:
            for f in (0,b.TOTAL+2):
                wheel.rotation_euler.x=-tau*4*24/n*f/b.FPS
                wheel.keyframe_insert('rotation_euler',index=0,frame=f)
            wheel.animation_data.action.fcurves[0].keyframe_points[0].interpolation='LINEAR'
            b.story(wheel)

    def fingerprint(self,p,a,finish=None):
        # Broken whorls on the outside of the oil window, about 16 mm across.
        verts=[]; faces=[]
        for j in range(16):
            r=1.25+j*.46
            start=self.rng.uniform(-1.85,-.87)
            end=self.rng.uniform(1.58,2.45)
            for k in range(25):
                t=start+(end-start)*k/24; q=len(verts)
                for sign in (-1,1):
                    rad=r+sign*.119+.08*sin(t*4+r)
                    u=rad*cos(t)+.14*j; v=1.23*rad*sin(t)+.23*cos(3*t)
                    verts.append((0,u*cos(a)-v*sin(a),v*cos(a)+u*sin(a)))
                if k and self.rng.random()>.13: faces.append((q-2,q,q+1,q-1))
        self.mesh('Oil thumbprint' if finish is None else 'Dry print',p,verts,faces,finish or smear)

    def fore_end(self):
        """Solid returns behind the removable film door. All of the bridge
        crossing the film side lies forward of the 145 mm cut plane."""
        P,D=self.panel,self.disc
        P('Front spine',(-80,127,6),(68,81,368),paint,18,5,axis='y')
        P('Saddle riser',(-73,138,7),(54,61,212),casing,16,5,axis='y')
        P('Sound end relief',(-85,160,-254),(69,28,89),paint,9,2)
        for z,h in ((116,139),(-128,103)):
            P('End wall',(-4,156,z),(134,21,h),paint,13,4,axis='y',n=8)
            P('Enamel return',(3,146.9,z),(103,3.1,h-11),lining,8,1,axis='y')
            P('Frame stop',(59.6,157,z),(8.8,22,h-6),casing,5,2)
            P('Glazing rebate',(64.6,155,z),(4,17,h-12),rubber,4,1.5)
            for dz in (-1,1):
                self.screw((66.5,155,z+dz*(h/2-16)),3.7,edge)
        # Corner brace over the raised lens mount and a pin through its foot.
        P('Saddle rib',(-30,153,37),(38,15,35),casing,12,2.6,axis='y')
        P('Focus support gusset',(-26,157,-67.5),(66,14,30),paint,10,3,axis='y')
        D('Pivot cap',(-42,169,14),10,8,gun,'y',1.2,n=6)
        D('Focusing slide pin',(-33,166,-59),6.8,6,brass,'y',.8,n=6)
        # At the latch no parts bridge into the live recess, even the keeper.
        P('Top return',(57.5,157,89),(15,21,47),paint,8,1.5)
        D('Upper keeper seat',(67,157,89),9,6,edge,bev=.72)
        D('Upper keeper shaft',(73,157,89),5,9,brass,bev=.76)
        D('Keeper apron',(80,157,89),10,8,knob,bev=2)
        P('Lever tongue',(85,155,96),(6,10,26),silver,4,1.5,rot=(.17,0,0))
        self.screw((88,157,89),3)
        # Small hinge plates remain on the casting with the cover off.
        for z in HINGE_HEIGHTS:
            for dz in (-1,1):
                D('Hinge bush',(78,-83,z+dz*13.5),5.64,2.1,brass,'z',.42,24)
            D('Hinge cap',(78,-83,z+20),3.5,4,nickel,'z',.7,24)
        if self.i:
            for z in HINGE_HEIGHTS:
                P('Glass hinge strap',(98,-76,z),(8,26,36),gun,5,1.3)
                D('Pivot strap boss',(89,-84,z),7,25,gun,'z',.9)
                self.screw((102,-79,z),4.1)
            P('Door pull',(96,139,-74),(12,17,88),gun,7,2)
            self.wire('Door pull arch',[(96,139,-106),(116,139,-96),(118,139,-55),(96,139,-42)],5,edge)
            P('Centre stop',(98,37,-155),(8,178,14),casing,5,1.1)
            for y in (-52,126): self.screw((99,y,-155),4.1,edge)
        # Rear cover bolts and the raised landing under the supply drops.
        P('Magazine bearing rail',(-84,33,192),(72,166,15),paint,8,2,axis='z')
        for y in (-28,97):
            D('Bearing head',(-66,y,198),9,4,edge,'z',.48,n=6)
        P('Vertical drive bead',(-50,-99,135),(10,29,107),paint,9,3)

    def door(self):
        P,D=self.panel,self.disc
        for z in HINGE_HEIGHTS:
            P('Hinge ear',(65,-89,z),(25,18,42),gun,5,1.7)
            D('Hinge barrel',(78,-83,z),5.5,30,edge,'z',.72)
            D('Pivot',(78,-83,z+17),2.6,13,nickel,'z',.45)
            self.screw((77.6,-91,z+10),3.2)
        if self.i:
            P('Glazed door frame',(86,32,-126),(20,236,643),paint,29,5,21,n=9)
            P('Glazed door rubber',(86,32,-126),(8,201,608),rubber,15,1,7)
            P('Threading cover',(84,32,-126),(4,194,601),glass,10,1)
            P('Sash bar',(86,32,-155),(18,208,21),paint,4,2)
        P('Door catch support',(-29,157,-164),(54,21,53),casing,5,2)
        P('Keeper',(14,155,-165),(97,16,19),gun,3,1)
        D('Lid catch',(65,157,-165),10,17,nickel)
        P('Thumb catch',(76,158,-154),(9,13,42),knob,6,2,rot=(.15,0,0))

    def frame_dial(self):
        P,D=self.panel,self.disc
        D('Frame collar',(66,-135,-113),34,21,casing,bev=4)
        D('Frame backing plate',(76,-135,-113),33,4,gun,bev=1)
        D('Graduation ring',(78,-135,-113),32.7,1.6,edge,bev=.33,n=56,bore=25.5)
        for j in range(-7,8):
            a=j*.158
            length=4.55 if j%3==0 else 2.85
            P('Framing graduation',(78.91,-135+30*sin(a),-113+30*cos(a)),
                (.17,.76,length),rubber,.23,0,n=1,rot=(-a,0,0))
        # This screw was put in a little crooked.
        # The operator-side screw was replaced and sits slightly proud.
        self.screw((78.8,-108.5,-101),3.55,brass,-.21 if not self.i else 0)
        self.screw((78.8,-164,-112),3.25,edge)
        D('Framing post',(83,-135,-113),11,23,nickel)
        self.turn('Frame knob',(88,-135,-113),[(-3,13),(1,16),(4,23),(5,24.5),(6,25.2),
                  (14.5,25.2),(15,24.3),(16,24.3),(16.5,25.5),(17,26),(18.5,25.6),
                  (19.5,24.5),(20,23),(20,21),(19.4,19.9),(18.2,19),(18,18)],knob,n=64)
        rings=[]
        for d,r in ((93.7,24.9),(94.3,25.3),(101.8,25.3),(102.6,24.9)):
            ring=[]
            for k in range(FRAME_FLUTES):
                for q,h in ((0,-.45),(.17,.46),(.48,1.07),(.81,.5)):
                    a=tau*(k+q)/FRAME_FLUTES
                    rad=r+h*max(.14,1-abs(d-98.)*.091)
                    ring.append((d,-135+rad*cos(a),-113+rad*sin(a)))
            rings.append(ring)
        self.loft('Scalloped grip',(0,0,0),rings,knob,smooth=41)
        angle=-.26 if not self.i else .15
        self.text('Frame enamel',(106.064,-135,-113),'FRAME',9,ivory,angle)
        if not self.i:
            # Hairline marks across the brown central cap, avoiding its inlay.
            for j in range(11):
                a=.49*sin(j*2.62)-.27
                radius=15-j*.422
                self.flake((106.05,-135+radius*sin(a),-113-radius*cos(a)),.47+2.8*abs(sin(j)),.2,etch,a,n=10)
            D('Dial centre nick',(106.12,-145,-101.2),1.05,.27,gun,bev=.12,n=16)
            for j in range(5):
                self.flake((61.58+.008*j,-160+j*1.65,-77-.9*j),1.73,.61,edge,.62,n=9)
        P('Setting index',(108.03,-135-21.6*sin(angle),-113+21.6*cos(angle)),(.22,2.05,3.52),ivory,.48,.07,n=2,rot=(angle,0,0))

    def service_lines(self):
        # A short length of fine metal conduit is visible where it curves
        # round to a junction behind the drive cover (never across the print).
        P,D=self.panel,self.disc
        P('Armoured feed junction',(-170,-172,171),(62,39,51),paint,9,2,axis='y')
        P('Junction face',(-170,-190,171),(54,4.1,43),gun,5,1,axis='y')
        for x in (-191,-149): D('Conduit box bolt',(x,-191,171),4,2,edge,'y',.51,n=6)
        path=[(-195,-160,164),(-215,-161,155),(-221,-161,131),(-220,-160,82),
              (-222,-159,-97),(-221,-157,-128),(-206,-159,-150),(-184,-164,-164)]
        self.wire('Flexible conduit',path,5.1,gun)
        for z in (-70,105):
            P('Pipe clip',(-219.6,-160,z),(19,18,12),edge,4,1.8,axis='z')
        # Flexible spiral wrap. Kept in a single mesh.
        verts=[]; faces=[]
        for j in range(54):
            z=-92+j*4.2
            for k in range(13):
                q=len(verts)
                a=tau*(j+k/12)
                for d in (-1,1):
                    verts.append((-221+z*.006+5.59*cos(a),-159.7-z*.006+5.59*sin(a),z+k*.35+d*1.22))
                if k: faces.append((q-2,q,q+1,q-1))
        self.mesh('Conduit laps',(0,0,0),verts,faces,edge,smooth=43)

    def selectors(self):
        D,P=self.disc,self.panel
        self.frame_dial()
        P('Selector mount',(78,-240,-251),(6,47,93),gun,7,2)
        D('Switch washer',(81.71,-240,-250),16,1.67,pewter,bev=.48,n=42,bore=9)
        D('Switch nut',(85,-240,-250),13.5,9,pewter,n=6)
        for j in range(2):
            self.screw((81,-256+j*32,-291+79*j),2.52,pewter if j else edge)
        if not self.i:
            for j in range(9):
                self.flake((81.05+.004*j,-244+1.2*j,-232+1.2*sin(j*5)),.85,1.3,cast_rim,.45,n=10)
        D('Switch boot',(90,-240,-250),9,6,knob)
        selector=self.obj('Threading toggle',None,(91,-240,-250))
        D('Toggle lever',(11,0,0),3.65,26,silver,bev=.7,parent=selector)
        self.turn('Toggle bat',(0,0,0),[(15,3.4),(16,4.1),(22,5.5),(27.5,5.9),
                  (31,5.6),(32.5,4.5),(33.5,2.5),(33.8,.45)],silver if not self.i else knob,
                  n=32,parent=selector)
        selector.rotation_euler.y=.52 if self.i else -.67
        if not self.i:
            for f in range(0,b.TOTAL+3):
                selector.rotation_euler.y=-.67+.019*sin(1.275*f)+.011*sin(.73*f)*sin(.082*f)
                selector.keyframe_insert('rotation_euler',index=1,frame=f)
            b.story(selector)
        for z,t in [(-218,'LAMP'),(-282,'OFF')]:
            self.text('Switch legend',(81.1,-240,z),t,9.15,china)
        self.serial_plate()
        for z in (-195,-310):
            self.screw((76.5,-117,z),3.85,edge)

    def vented_cowl(self,x,z):
        # The radial exhaust openings are through the wall of the cowl.
        # Keep both rims and the 94 mm outside radius. A rolled return
        # shadows each blade as it travels past the slotted wall.
        self.turn('Fan cowl',(x,0,z),[(300.5,89),(301.8,92.4),(304.5,94),(305.85,94),
                  (306.38,93.46),(306.38,90.84),(305.76,90),(303.25,89),(303.25,83),
                  (300.5,83)],casing,'y',72,True)
        self.turn('Fan cowl return',(x,0,z),[(322.3,93.24),(322.9,94),(326.5,94),
                  (329.75,92.56),(331.5,89),(331.5,77),(328.64,77),(328.64,88.6),
                  (327.2,90.23),(322.7,90.23),(322.3,91.2)],casing,'y',72,True)
        self.disc('Cowl bead',(x,303.43,z),95.5,3.8,gun,'y',.82,72,92.8)
        # Draw the bridges with a radius at each root instead of square
        # cutouts. The deck on the left is much darker than the worn lip.
        web=[]
        for dep,w in [(305.9,10.5),(306.72,7.6),(308.3,5.93),(310.45,5.37),
                      (317.68,5.37),(320.15,6.02),(321.93,7.8),(322.8,10.44)]:
            web.append([(92.06-u,dep,v) for u,v in rounded(3.76,2*w,.89,n=2)])
        # +Y axial sweep needs Z then X in positive orientation.
        ob=self.loft('Vent web',(x,0,z),web,casing,False,smooth=49)
        for k in range(18):
            a=.061+k*tau/18
            if k==0: ob.rotation_euler.y=a
            else: self.obj('Vent web',ob.data,(x,0,z),(0,a,0))

    def motor(self):
        P,D=self.panel,self.disc
        x,z=-73,-313
        D('Bell housing',(x,170,z),103,45,casing,'y',6,64)
        D('Bell seam',(x,184,z),103.2,1.8,gun,'y',.49,64,99)
        D('Brush access',(27,170,-313),11,12,gun,bev=2)
        self.screw((33,170,-313),7.1,brass)
        D('Motor body',(x,244,z),85,133,paint,'y',6,64)
        D('Head band',(x,191,z),94,11,gun,'y',1.9,56)
        D('Head ring',(x,198,z),88,5,edge,'y',.72,56,82)
        rib=None
        for j in range(MOTOR_RIBS):
            a=tau*j/MOTOR_RIBS
            p=(x+88*cos(a),247,z-88*sin(a))
            if rib is None:
                rib=P('Cooling fin',p,(15,106,5),casing,2.3,1.7,axis='z',n=3,rot=(0,a,0))
            else:
                self.obj('Cooling fin',rib.data,p,(0,a,0))
        # Four tie bolts close the two end bells.
        for j in range(DRIVE_RODS):
            a=tau*j/DRIVE_RODS+.393
            xx=x+91*cos(a); zz=z-91*sin(a)
            D('Through bolt',(xx,246,zz),3.5,107,gun,'y',.55,n=12)
            D('Tie bolt end',(xx,198,zz),6,7,nickel,'y',.67,n=6)
            D('Tie bolt end',(xx,298,zz),6,7,edge,'y',.67,n=6)
        if not self.i:
            self.vented_cowl(x,z)
        else:
            D('Fan cowl',(x,316,z),94,31,casing,'y',5,64,77)
            D('Cowl bead',(x,305,z),95.5,4.8,gun,'y',.92,64,93)
        D('Cowl flange',(x,331,z),87,3.2,edge,'y',.71,64,78)
        D('Intake shadow',(x,310,z),79,3,rubber,'y',0)
        rotor=self.obj('Motor fan',None,(x,320,z))
        D('Fan hub',(0,0,0),21,15,gun,'y',2,parent=rotor)
        D('Fan key',(0,7,0),10,4,brass,'y',.66,n=6,parent=rotor)
        for j in range(FAN_BLADES):
            a=tau*j/FAN_BLADES
            m=edge if j else nickel
            if not self.i: m=(scallop,edge,pickup,edge,scallop,blued,pewter)[j]
            # The replacement motor on I carries a longer tip in the
            # larger vented bell. Clear of both the swept guard and the rim.
            tip=10.4 if not self.i else 0.
            mid=44+tip*.5
            P('Fan blade',(mid*cos(a),0,-mid*sin(a)),(58+tip,6,21),m,8,1.6,axis='y',n=3,rot=(.22,a+.26,0),parent=rotor)
        if not self.i:
            for f in (0,b.TOTAL+2):
                rotor.rotation_euler.y=-f*tau*FAN_RPM/(60*b.FPS)
                rotor.keyframe_insert('rotation_euler',index=1,frame=f)
            rotor.animation_data.action.fcurves[0].keyframe_points[0].interpolation='LINEAR'
            b.story(rotor)
        for r in GRILLE_RADII:
            D('Grille hoop',(x,331,z),r,3,gun,'y',.6,48,r-2.8)
        for j in range(3): P('Grille tie',(x,333,z),(165,3,5),paint,2,1,axis='y',n=2,rot=(0,j*pi/3,0))
        D('Guard button',(x,333.6,z),12,2.8,paint,'y',.46)
        for j in range(6):
            a=j*pi/3
            D('Guard bolt',(x+83*cos(a),333,z-83*sin(a)),3.2,3.9,gun,'y',.55,n=6)
        self.handbrake()
        self.motor_wires()

    def handbrake(self):
        D=self.disc
        D('Brake bearing',(19,242,-300),26,21,gun,bev=3)
        D('Brake flange',(29,242,-300),22,3.8,edge,bev=.56,bore=11.5)
        D('Phenolic washer',(31.5,242,-300),15,2.4,knob,bev=.67)
        D('Pivot arm',(38,242,-300),11,14,nickel,bev=1.68)
        for a in (0.03,2.14,4.15):
            self.screw((30.95,242+18*cos(a),-300+18*sin(a)),2.8,gun)
        D('Pivot nut',(46,242,-300),7,5,gun,bev=.67,n=6)
        lever=self.wire('Brake lever',[(37,242,-300),(41,241,-289),(44,238,-283),(52,224,-267),(55,217,-235)],5.5,edge)
        self.wire('Brake link',[(33,242,-297),(31,217,-285),(30,184,-291),(20,180,-294)],3.3,gun)
        # A replacement moulding in honey-yellow plastic has turned milky at the tip.
        grip=self.obj('Hand brake',None,(55,215,-222),(.22,0,0))
        D('Stem band',(0,0,-31),9,8,brass if not self.i else nickel,'z',1.4,parent=grip)
        self.turn('Brake handle',(0,0,0),[(-29,8),(-27.5,11.5),(-26,12),(-21,12),(-20.4,11.3),(-20,11.3),
                  (-19.35,12),(-16,12),(-11,11.1),(-4,10.5),(2,10.4),(9,10.95),(19,12.5),
                  (23,12.8),(26,12.3),(28,10.8),(29,9.5),(30,6),(30.25,3)],knob if self.i else yellow,'z',40,parent=grip)
        D('Safety ring',(0,0,-20.2),11.8,.68,brass,'z',.09,40,11.2,parent=grip)

        if not self.i:
            D('Crown button',(0,0,29.98),3.82,1.05,brass,'z',.39,n=20,parent=grip)
            D('Setting pin',(0,0,30.34),2,.53,gun,'z',.16,n=12,parent=grip)
            # Stem and grip vibrate about the brake pivot as one part. The
            # travel at the tip is just under a millimetre at full speed.
            pivot=Vector((38,242,-300))
            arm=self.obj('Brake chatter',None,tuple(pivot))
            for part in (lever,grip):
                part.parent=arm
                part.location-=pivot*.001
            for f in range(b.TOTAL+3):
                phase=tau*(FAN_RPM/(60*b.FPS)-1)*f
                arm.rotation_euler.x=(.0058+.002*sin(f*.099))*sin(phase+.3)+.0016*cos(f*2.57)
                arm.keyframe_insert('rotation_euler',index=0,frame=f)
            b.story(arm)

    def live_wire(self,cord,j):
        # Resample the original cubic. Parallel transport the normals so
        # the sleeve follows the bend without mirror flips or twisted UVs.
        from mathutils.geometry import interpolate_bezier
        spline=cord.data.splines[0]
        points=list(spline.bezier_points)
        centres=[]
        for last,pt in zip(points,points[1:]):
            span=interpolate_bezier(last.co,last.handle_right,pt.handle_left,pt.co,11)
            centres.extend([v*1000 for v in span[:-1]])
        centres.append(points[-1].co*1000)
        verts=[]; faces=[]; uv=[]; flex=[]; across=Vector((1,0,0))
        N=16
        length=0
        for k,pt in enumerate(centres):
            t=k/(len(centres)-1)
            lower=centres[max(0,k-1)]
            higher=centres[min(len(centres)-1,k+1)]
            tangent=(higher-lower).normalized()
            length+=(pt-lower).length
            across=(across-across.dot(tangent)*tangent).normalized()
            up=tangent.cross(across)
            for h in range(N+1):
                a=tau*h/N
                r=(4.5 if j else 4.15)+.066*sin(length*.69+2*a)
                verts.append(tuple(pt+r*(across*cos(a)+up*sin(a))))
                uv.append((a,length))
                flex.append(max(0.,sin(pi*(t-.114)/.693))**2 if .114<t<.807 else 0.)
                if k and h:
                    q=len(verts)-1
                    faces.append((q-N-2,q-N-1,q,q-1))
        data=cord.data
        bpy.data.objects.remove(cord,do_unlink=True)
        bpy.data.curves.remove(data)
        o=self.mesh('Motor lead',(0,0,0),verts,faces,rubber if j else cable_jacket(),smooth=45)
        m=o.data
        tex=m.uv_layers.new(name='Sleeve')
        tex.data.foreach_set('uv',[x for loop in m.loops for x in uv[loop.vertex_index]])
        o.shape_key_add(name='Rest')
        bend=o.shape_key_add(name='Motor tremor',from_mix=False)
        bend.id_data.name=self.tag+'Jacket flex'
        shift=Vector((.00025,-.00019 if j else .00016,.00052 if j else .00069))
        for pt,w in zip(bend.data,flex): pt.co+=shift*w
        bend.slider_min=-1
        bend.slider_max=1
        # Windings buzz in the mounts with two slightly different responses.
        # A small transient from each slap propagates through the bracket.
        for g in range(0,b.TOTAL+2):
            phase=tau*(FAN_RPM/(60*b.FPS)-1)*g+.64*j
            slap=sum(.34*math.exp(-.25*(g-f))*sin((g-f)*1.79+.42) for f in b.SLAP_FRAMES if g>=f)
            bend.value=(.59+.11*cos(.162*g))*sin(phase)+.127*cos(.77*g+j)+slap
            bend.keyframe_insert('value',frame=g)
        b.story(bend.id_data)

    def service_cover(self):
        # On the underside of the live bridge, aft of the belt socket.
        # A removable cover with drawn lips over the ventilation holes,
        # dark mesh inside and the old inspection plate on the uncut land.
        D,P=self.disc,self.panel
        P('Service gasket',(-121,-179,-455.18),(109,174,1.52),rubber,12,.54,axis='z')
        P('Lower access lid',(-121,-179,-456.8),(106,171,2.61),diecast,11,1.1,axis='z',n=7)
        P('Lid turned edge',(-121,-179,-458.34),(99,164,1.3),gun,8,.47,2.05,axis='z')
        for i,x in enumerate((-163,-79)):
            for k,y in enumerate((-252,-179,-106)):
                D('Shakeproof washer',(x,y,-458.49),6.14,1.14,blued if k else gun,'z',.31,24,3)
                cap=self.screw((x,y,-459.06),4.29 if k else 4.16,
                    (pewter if i and k==2 else pickup) if k else gun)
                cap.rotation_euler=(Matrix.Rotation(pi/2,3,'Y') @ cap.rotation_euler.to_matrix()).to_euler()
        # Form each hood from a turned-under lip, swept over the black
        # opening. Leave daylight at the mouth. A slightly sprung third lip.
        for j in range(5):
            y=-232+j*13.4
            w=47.2 if j!=3 else 46.8
            P('Vent throat',(-121,y,-458.18),(w,8.8,.26),soot,4,.11,axis='z',n=3)
            P('Vent rebate',(-121,y,-458.31),(w+2,10.1,.6),edge,4,.21,1.04,axis='z',n=3)
            verts=[];faces=[]
            profile=[(5.1,-.07),(4.7,.68),(3.6,1.85),(2.18,2.64),(.67,3.16),(-1.77,3.32),(-2.01,3.04),(-1.8,2.51),(.57,2.45),(3.54,1.1),(4.6,-.09)]
            for k in range(21):
                t=k/10.-1.
                scale=max(0.,1-t**8)**.69
                if j==2: scale*=1+.39*math.exp(-19*(t-.36)**2)
                for h,(dy,dz) in enumerate(profile):
                    verts.append((-121+t*w*.516,y+dy,-458.08-dz*scale))
                    if k and h:
                        q=len(verts)-1; n=len(profile)
                        faces.append((q-n-1,q-1,q,q-n))
            ob=self.mesh('Drawn louvre',(0,0,0),verts,faces,casing,smooth=39)
            ob.data.materials.append(edge)
            for k,face in enumerate(ob.data.polygons):
                if k%10==5 and sin(k*.21+j*4)>.4: face.material_index=1
        # A used screw-on service plate, read looking up from the aisle.
        mark=self.obj('Service plate seat',None,(-120,-144,-458.2),
                      (Matrix.Rotation(.016,3,'Z') @ Matrix.Rotation(pi/2,3,'Y')).to_euler())
        mark.scale.y=.884
        P('Service tag',(.49,0,0),(1.19,58,22),edge,2.47,.37,parent=mark)
        P('Black oxide', (1.12,0,0),(.19,56.4,20.4),plate,1.76,.062,parent=mark)
        P('Plate keyline',(1.23,0,0),(.08,53,17.9),pickup,1.5,0,.62,n=2,parent=mark)
        self.text('Plate size',(1.32,0,3.8),'115 V   60 CY',5.5,pickup,parent=mark)
        self.text('Plate serial',(1.32,0,-3.46),'No   27653',5.9,cast_rim,parent=mark)
        for d in (-1,1):
            D('Blind rivet',(1.29,d*24,0),1.74,1.12,pewter if d==1 else edge,bev=.48,n=14,parent=mark)
        # Fresh screwdriver and older primer damage along only the open edge.
        rng=random.Random(SEED+449)
        for i in range(34):
            x,y=-74.8+rng.uniform(-2,3),rng.choice((-248,-191,-106))+rng.uniform(-7,8)
            z=-458.145-rng.uniform(.01,.052)
            w=.21+rng.random()**3*.78; length=.31+3*rng.random()**2
            verts=[]
            for k in range(12):
                a=k*tau/12; h=rng.uniform(.64,1.24)
                verts.append((x+w*h*cos(a),y+length*h*sin(a),z))
            q=len(self.chip_vertices)
            self.chip_vertices.extend(verts)
            self.chip_faces.append(tuple(q+k for k in range(11,-1,-1)))
            self.chip_finish.append(rng.choice((edge,undercoat,cast_rim)))

    def motor_wires(self):
        P,D=self.panel,self.disc
        P('Motor junction box',(9,229,-372),(44,72,51),paint,11,4)
        P('Junction gasket',(30,229,-372),(3,69,49),rubber,9,.85)
        P('Pressed steel lid',(33,229,-372),(6,69,49),casing,9,1.9)
        P('Raised rim',(36,229,-372),(3,57,39),gun,7,.56,4)
        for j in (-1,1): self.screw((36.4,229+22*j,-372+13*j),3.38,nickel)
        P('Terminal plate',(36.5,229,-372),(1,37,19),pickup,2,.3)
        self.text('Supply mark',(37.13,229,-372),'115 V',8.2,plate)
        # Slack below the motor, with terminals retained at both ends. Even at
        # the low point both conductors stay above the boundary to the drum.
        leads=[]
        for j in range(MOTOR_LEADS):
            t=18*j
            y=244-t*1.38
            D('Motor gland',(12,y,-397),9,5,edge,'z',.45,n=6)
            D('Red fibre washer',(12,y,-400),7.9,2,red if j else brass,'z',.34,n=24)
            D('Strain relief',(12,y,-403),6.7,7,knob,'z',.73,n=24)
            D('Junction gland',(-70-t,170,-427),8,11,gun,'y',.88,n=6)
            cord=self.wire('Motor lead',[(-70-t,165,-427),(-70-t,179,-427),
                        (-50-t,209-16*j,-435-7*j),(-25-t*.5,237-33*j,-445+3*j),
                        (1,253-28*j,-440+10*j),(12,251-28*j,-423+6*j),(12,y,-401)],4.5 if j else 4,rubber)
            leads.append(cord)
        # The last lead gets the later repair on unit I.
        pts=cord.data.splines[0].bezier_points
        P('Heel cover',(-80,163,-429),(65,11,20),paint,6,2,axis='y')

        # Two compressed strain-relief sleeves and a browned linen repair
        # on the older cable just where it flexes at the entry.
        for j in range(MOTOR_LEADS):
            y=244-24.84*j
            sleeve=[(-411,5.3),(-410.5,5.87),(-407,6.1),(-406.5,6.7),(-405,6.7),(-404,6.1),(-402,6.1)]
            self.turn('Strain relief ribs',(12,y,0),sleeve,knob,'z',24)
        if self.i: return
        def wrap_at(t,a,r):
            # Last span of the inner cable from the automatic cubic tangents.
            p0,p1,p2,p3=knots
            center=p0*(1-t)**3+p1*(3*t*(1-t)**2)+p2*(3*t*t*(1-t))+p3*t**3
            tangent=((p1-p0)*(1-t)**2+(p2-p1)*2*t*(1-t)+(p3-p2)*t*t).normalized()
            across=tangent.cross(Vector((0,1,0))).normalized()
            up=tangent.cross(across)
            return tuple(center+(across*cos(a)+up*sin(a))*r)
        knots=[Vector(q)*1000 for q in (pts[-2].co,pts[-2].handle_right,pts[-1].handle_left,pts[-1].co)]
        rings=[]
        for k in range(19):
            ring=[]
            for i in range(20):
                a=tau*i/20
                t=.053+.0245*k+.014*sin(a*2+.3*k)
                r=4.62+.39*(.5+.5*sin(a-1.72*k))
                ring.append(wrap_at(t,a,r))
            rings.append(ring)
        self.loft('Linen insulating wrap',(0,0,0),rings,undercoat,smooth=56)
        # The end of the replacement insulation has a fraying cotton edge.
        for j in range(3):
            t=.074+.082*j
            self.wire('Loose binding fibres',[wrap_at(t+.008*k,.4*k+.35*j,5.01+.012*k) for k in range(9)],.16,edge if j else brass)
        for j,lead in enumerate(leads):
            self.live_wire(lead,j)
            for k in range(3):
                D('Sleeve ridge',(12,244-24.84*j,-409.85+1.47*k),6.42,.98,
                    knob if k else gun,'z',.28,24,5.37)
        self.service_cover()

    def optics(self):
        D=self.disc
        # Three-inch fixed-stop objective. Reliefs turned into the metal,
        # a blackened thread inside and a convex, violet-coated front element.
        barrel=self.turn('76.2 mm f1.9 | objective',(0,0,0),[
            (1000*b.LENS_START,26),(61,27.5),(62,28),(81,28),(82,27.6),
            (85,27.6),(86,BR-1),(87,BR),(155.5,BR),(155.8,35.05),
            (156.5,35.05),(157,BR),(158,BR),(159,36.5),(160,37),
            (161.3,37),(161.6,36.5),(162.2,36.5),(162.6,37),
            (188.8,37),(189.1,36.5),(189.6,36.5),(190.1,37),
            (191.4,37),(192.6,36.5),(193,36),(193.3,32),(194,32),
            (212,32),(212.5,31.6),(213.3,31.6),(213.6,32),(MU-4,32),
            (MU-3,33),(MU-.8,33),(MU,32.2),(MU,28),(MU-3,26),
            (MU-7,26),(60,24)],gold,'y',84,True)
        if not self.i:
            # Heat and polishing have taken the richer gold off the rear
            # cell. Keep the turning marks but cool the reflection behind
            # the film. Only assign this finish up to the shoulder at 87.
            worn=gold.copy()
            worn.name=self.tag+'Rear cell | rubbed anodising'
            nt=worn.node_tree
            col=nt.nodes['Principled BSDF'].inputs['Base Color']
            mix=nt.nodes.new('ShaderNodeMixRGB')
            mix.inputs[0].default_value=.434
            mix.inputs[2].default_value=(.284,.279,.248,1)
            nt.links.new(col.links[0].from_socket,mix.inputs[1])
            nt.links.new(mix.outputs[0],col)
            barrel.data.materials.append(worn)
            for face in list(barrel.data.polygons)[:7*84]: face.material_index=1
        for y,r in [(82,28),(156,35.31),(161.7,37.03),(189.3,37.03),(212.8,32.1)]:
            D('Darkening in cut',(0,y,0),r,.57,gun,'y',0,64,r-1)
        D('Lens saddle',(0,116.5,0),42,57,casing,'y',2,64,BR-.1)
        for y in (92,140.5):
            D('Clamp band',(0,y,0),45.62,8,silver if y==92 else edge,'y',1.5,64,BR)
            D('Stop shoulder',(0,y+(-3 if y==92 else 3),0),45.68,1.5,gun,'y',.39,64,42)
        D('Saddle ridge',(0,108,0),44,4,casing,'y',1.2,56,41)
        D('Saddle ridge',(0,126,0),44,4,casing,'y',1.2,56,41)
        # A short chequered black baffle, cut for the full 40 mm pupil.
        profile=[(MU-20,26),(MU-1,28.25),(MU,27.6),(MU,26.3),(MU-.5,25.8)]
        for j in range(6):
            d=MU-.53-.78*j; r=25.4-.53*j
            profile.extend([(d,r),(d-.36,r-.44),(d-.7,r-.35)])
        profile.extend([(MU-5.3,PR+.5),(MU-20,PR+.5)])
        self.turn('Threaded anti-flare baffle',(0,0,0),profile,rubber,'y',72,True)
        D('Blackening ring',(0,MU-5.08,0),23.05,.63,gun,'y',.11,72,PR+.19)
        self.turn('Coating return',(0,0,0),[(MU-6,22.9),(MU-4,21.65),
                   (MU-3.3,PR-.05),(MU-5.3,PR-.05)],violet,'y',72,True)
        self.turn('Coated objective',(0,0,0),[(MU-5.5,PR+.15),(MU-3,PR+.15),
                  (MU-2.22,17),(MU-1.51,14),(MU-.94,11),(MU-.53,8),
                  (MU-.25,5),(MU-.10,2),(MU-.08,.5)],violet if self.i else pupil,'y',84)
        D('Rear cell',(0,60.8,0),25.95,1.55,gun,'y',.36,56,22)
        self.focus_slide()
        self.barrel_marks()
        if not self.i:
            l=bpy.data.lights.new('HEAD_LAMP_I_objective','AREA')
            l.color=(.78,.865,1); l.shape='RECTANGLE'; l.size=.084; l.size_y=.038; l.cycles.max_bounces=1
            b.projected_level(l,'energy',SPILL_WATTS,POWER_COMPRESSION)
            pos=(74,210,47)
            self.obj(l.name,l,pos,(Vector((1,142,0))-Vector(pos)).to_track_quat('-Z','Y').to_euler()).name=l.name

    def focus_slide(self):
        P,D=self.panel,self.disc
        P('Bearing pedestal',(-54,152,-27),(35,13,103),paint,9,2,axis='y')
        P('Dovetail foot',(-23,154,-59),(80,16,33),gun,6,2,axis='y')
        P('Focus slide',(-24,156,-53),(81,20,27),casing,6,2,axis='y')
        P('Slide flange',(-16,155,-41),(63,18,10),edge,4,1,axis='y')
        P('Saddle boss',(-39,151.5,-6),(10,12,36),gun,3,1.5,axis='y')
        # Lead screw runs from the yoke to the projecting adjuster.
        D('Lead nut',(0,167,-58),9.9,7,brass,'y',.75,6)
        D('Lead nut washer',(0,165.5,-58),10.45,2,edge,'y',.29)
        D('Focus screw',(0,178,-58),4.35,34,gun,'y')
        thread=[]; faces=[]
        for j in range(16*22+1):
            a=tau*j/22
            for r,w in ((4.23,-.59),(5.08,-.11),(5.08,.11),(4.23,.59)):
                thread.append((r*cos(a),169.75+j*1.34/22+w,-58-r*sin(a)))
            if j:
                for k in range(3):
                    a=4*j+k
                    faces.append((a-4,a,a+1,a-3))
        self.mesh('Helical thread',(0,0,0),thread,faces,silver,smooth=35)
        D('Ferrule',(0,192,-58),9,7,nickel,'y',1.1)
        D('Knurled focus knob',(0,204,-58),12.7,23,knob,'y',1.35,52)
        D('Focus ring',(0,194,-58),13,2,nickel,'y',.4,52,9)
        D('Focus button',(0,215.5,-58),9.1,2,gun,'y',.64,44)
        D('Focus lock nut',(0,216.6,-58),4,1.4,brass,'y',.32,6)
        # Individual flutes taper at the place where two fingers rub.
        rings=[]
        for y,factor in [(195,.12),(195.8,.93),(196.5,1),(211.8,1),(213,.26)]:
            ring=[]
            for j in range(FOCUS_TEETH):
                for off,h in [(0,0),(.31,1),(.65,1)]:
                    a=tau*(j+off)/FOCUS_TEETH
                    worn=(1-.67*max(0,cos(a-.24))**12) if not self.i else 1
                    r=12.66+h*factor*worn*1.05
                    ring.append((r*cos(a),y,-58-r*sin(a)))
            rings.append(ring)
        flutes=self.loft('Focus flutes',(0,0,0),rings,gun,False,smooth=12)
        if not self.i:
            flutes.data.materials.append(edge)
            for k in range(4*FOCUS_TEETH*3):
                if (k//3)%FOCUS_TEETH in (0,1,2,3,4,5,51) and k%3==1:
                    flutes.data.polygons[k].material_index=1
        P('Slide edge',(17,155.5,-53),(3,17,22),silver,3,.85)
        self.screw((18.6,155.5,-54),4.6,nickel)
        D('Clamp swivel',(41,116,0),9.8,5.6,gun,bev=.8)
        D('Clamp lock',(43,116,0),6.6,4.35,nickel,bev=1.2,n=6)
        P('Clamp slot',(45.23,116,0),(.2,9,1.75),rubber,.62,0,n=2,rot=(.5,0,0))

    def turning_marks(self):
        # Axial distances on the turned barrel, in millimetres. Dark and
        # bright lands are paired so the oblique light reads a machined cut.
        D,P=self.disc,self.panel
        for y,r,w,m in ((71.5,28,.58,brass),(73.2,28,.43,edge),
                        (164.3,37,.63,brass),(187.2,37,.36,edge),
                        (196,32,1.,gun),(197.3,32,.4,brass),
                        (208.3,32,.73,gun),(209.8,32,.38,nickel)):
            D('Tool groove',(0,y,0),r+.063,w,m,'y',.093,64,r-.37)
        # A reblued knurled locking screw on the cast split clamp. The
        # entire outer diameter must fit within the 46 mm chamber limit.
        D('Clamp collet',(42.12,116,0),10.1,3.1,edge,bev=.78,n=44,bore=6.4)
        D('Clamp seat',(43.65,116,0),8.51,1.3,blued,bev=.41,n=44,bore=5.8)
        teeth=[]
        for depth,rad in ((41.1,9.7),(42.3,10.4),(43.4,10.4),(43.83,9.83)):
            teeth.append([(depth,116+(rad+.45*(j%2))*cos(j*tau/48),(rad+.45*(j%2))*sin(j*tau/48))
                          for j in range(48)])
        self.loft('Clamp serrations',(0,0,0),teeth,edge,smooth=24)
        for y in (99,133.7):
            D('Clamp anchor',(41.8,y,-1),4.8,3.3,blued,bev=.67,n=28)
            self.screw((43.4,y,-1),3.04,pewter)
        if self.i: return
        # Etched focal length and stop on the small forward land, typeset
        # along the circumference. Stroke paths are wrapped, never tangent
        # text floating off the sides. The clamping land stays unmarked.
        glyphs={
           '7': [[(0,1),(.65,1),(.18,0)]],
           '6': [[(.58,.92),(.43,1),(.2,.95),(.05,.68),(.02,.3),(.09,.09),(.25,0),(.48,.03),(.62,.16),(.61,.39),(.49,.52),(.28,.57),(.04,.42)]],
           '.': [[(.09,.115),(.09,0)]],
           '2': [[(0,.79),(.09,.94),(.28,1),(.48,.98),(.61,.84),(.6,.65),(.02,0),(.62,0)]],
           '1': [[(.03,.78),(.27,1),(.27,0)],[(0,0),(.53,0)]],
           '9': [[(.07,.06),(.29,0),(.51,.12),(.62,.45),(.6,.75),(.56,.89),(.3,1),(.09,.92),(.01,.72),(.06,.52),(.24,.43),(.43,.44),(.61,.61)]],
           'f': [[(.07,0),(.24,.88),(.37,1),(.56,.97)],[(0,.62),(.48,.62)]],
           '/': [[(.0,-.13),(.48,1.07)]],
        }
        verts=[]; faces=[]
        def etched(u,v):
            a=(u-25.6)/32
            return (32.095*cos(a),199.65+v,-32.095*sin(a))
        cursor=0.
        for letter in '76.2  f/1.9':
            for path in glyphs.get(letter,[]):
                for start,end in zip(path,path[1:]):
                    du,dv=(end[0]-start[0])*5.85,(end[1]-start[1])*5.85
                    length=hypot(du,dv)
                    tu,tv=du/length,dv/length
                    count=1+int(length/.9)
                    for j in range(count+1):
                        d=(length+.34)*j/count-.17
                        q=len(verts)
                        for side in (-.396,.396):
                            verts.append(etched(cursor+start[0]*5.85+d*tu-tv*side,start[1]*5.85+d*tv+tu*side))
                        if j: faces.append((q-2,q,q+1,q-1))
            cursor+=1.99 if letter=='.' else (3.5 if letter==' ' else 5.32)
        self.mesh('Etched lens data',(0,0,0),verts,faces,plate,smooth=32)
        # Interrupted burnishing on the leading edge and two bright scars
        # from the retaining wrench. Avoid a uniform procedural dirt wash.
        rng=random.Random(SEED+310)
        for k,(r,y,span,ang,m) in enumerate(((33,218.24,.52,-.71,edge),(33,218.8,.44,.3,gun),
                           (37,191.14,.83,.24,nickel),(28,78.5,1.14,.78,brass),
                           (28,67.2,.47,-.51,edge),(37,164,.83,-.62,gun),
                           (45.62,92.5,1.01,-.42,edge),(45.62,94.2,.41,.47,gun),
                           (45.62,139,.86,.95,gun),(37,187.7,.48,.91,pickup))):
            verts=[]; faces=[]
            for j in range(24):
                a=ang+span*j/23
                r2=r+.087
                width=(.12+.57*rng.random())*max(0.,sin(j*pi/23))**.5
                for dy in (-width,width):
                    verts.append((r2*cos(a),y+dy+.22*sin(a*7),r2*sin(a)))
                if j and rng.random()>.15:
                    q=j*2
                    faces.append((q-2,q-1,q+1,q))
            self.mesh('Rim abrasion',(0,0,0),verts,faces,m,smooth=45)

    def barrel_marks(self):
        P=self.panel
        self.turning_marks()
        # Ground index with remnants of an old vermilion paint line.
        for j in range(-(FOCUS_TICKS//2),FOCUS_TICKS//2+1):
            a=j*.076-.216; rad=45.62
            w=5.85 if not j%5 else 3.22
            P('Focus scale',(rad*cos(a),141.65-w*.5,-rad*sin(a)),(.18,w,1.05),rubber,.23,0,n=1,rot=(0,a,0))
        if self.i: return
        # Frayed edge of the vermilion line crosses the step in the mount.
        for low,high in [(138.8,142.61),(142.75,143.95),(144.02,144.24),(145.2,146.1),(146.4,150.6),(151.13,151.9),(152.5,154.9),(157.2,158)]:
            r=(45.665 if low<145 else BR)+.01
            P('Focus witness',(r*cos(.216),(low+high)/2,r*sin(.216)),(.19,high-low,self.rng.uniform(2.25,3.44)),red,.11,0,n=1,rot=(0,-.216,0))
        # Cloth tape follows the tube. The torn end lifts away a fraction.
        def wrap(u,v,extra=0):
            ang=(v+.133*u-4.45)/37
            r=37.216+extra+.067*sin(u*1.54+v*.3)+max(0,u-9.2)**2*(.236+.09*sin(v*.3))
            return (r*cos(ang),175.3+u-.133*v,r*sin(ang))
        verts=[]; faces=[]
        for j in range(19):
            a=-8.8+j*.978
            l=-12+self.rng.uniform(-.7,.45)
            h=12.26+self.rng.uniform(-1.29,.94)-max(0,j-14)*1.19-(2.9 if j in (1,2,10) else 0)
            for k in range(9):
                verts.append(wrap(l+(h-l)*k/8,a+.15*sin(j*.7+k)))
                if k*j:
                    q=len(verts)-1
                    faces.append((q-10,q-9,q,q-1))
        strip=self.mesh('Torn flat tag',(0,0,0),verts,faces,tape,smooth=60)
        mod=strip.modifiers.new('Woven backing','SOLIDIFY')
        mod.thickness=.00026
        # A trace of stale adhesive left by the previous tape, visible at
        # the low edge. Two short cotton filaments hang off the torn corner.
        residue=[]; skin=[]
        for j in range(41):
            u=-11.3+.571*j
            for v in (-8.3,-10.2-.93*cos(u*.434)+self.rng.uniform(-.67,.38)):
                a=(v+.133*u-4.45)/37
                residue.append((37.035*cos(a),175.3+u-.133*v,37.035*sin(a)))
            if j and self.rng.random()>.19:
                q=j*2
                skin.append((q-2,q-1,q+1,q))
        self.mesh('Adhesive traces',(0,0,0),residue,skin,brass,smooth=42)
        for j in range(2):
            x,y,z=wrap(10.4,-4.85+j*.71)
            self.wire('Loose selvedge',[(x,y,z),(x+.29,y+.98,z-.45),(x+1.11,y+2.36-j*.38,z-1.38-j*.95)],.155 if j else .23,ivory)
        for stroke in [
            [(-9.8,-4.5),(-9.1,4.3),(-5.1,4.55)],
            [(-9.2,.46),(-6.15,.69)],
            [(-3.9,4.15),(-4.2,-4.25),(-.6,-4.1)],
            [(.4,-4.1),(2.7,4.1),(4.12,-3.9)],
            [(1.1,-1.3),(3.8,-1.2)],
            [(4.28,4.57),(9.12,4.6)],
            [(6.8,4.51),(6.21,-4.02)]]:
            # Dry pencil laid flat on the tape. Rounded ends and an
            # irregular line weight follow the true cylinder curvature.
            ink=[]; faces=[]
            width=self.rng.uniform(.47,.63)
            for (x0,y0),(x1,y1) in zip(stroke,stroke[1:]):
                length=hypot(x1-x0,y1-y0)
                tx,ty=(x1-x0)/length,(y1-y0)/length
                steps=max(3,int(length/.55))
                for j in range(-1,steps+2):
                    along=(j/steps)*length if 0<=j<=steps else (-.27 if j<0 else length+.27)
                    half=width*(.62 if j<0 or j>steps else self.rng.uniform(.91,1.12))
                    q=len(ink)
                    for h in (-half,0,half):
                        u=x0+along*tx-h*ty
                        v=y0+along*ty+h*tx
                        ink.append(wrap(u,v,.116+.003*j))
                    if j>=0:
                        for a in (q,q+1): faces.append((a-3,a,a+1,a-2))
            self.mesh('Chinagraph',(0,0,0),ink,faces,rubber,smooth=45)

    def flake(self,p,ry,rz,m,angle=0.,jag=.43,n=19,return_wall=False):
        # A contour on a coordinate plane. A positive X normal faces the
        # operator. This is also used for the little islands around a repair.
        ca,sa=cos(angle),sin(angle)
        verts=[(0,0,0)]
        faces=[]
        for j in range(n):
            a=tau*j/n
            t=self.rng.uniform(1-jag,1+jag)
            u,v=ry*t*cos(a),rz*t*sin(a)
            verts.append((0,ca*u-sa*v,sa*u+ca*v))
            faces.append((0,j+1,(j+1)%n+1))
        start=len(self.chip_vertices)
        for x,y,z in verts:
            off=(y,-x,z) if return_wall else (x,y,z)
            self.chip_vertices.append(tuple(v+q for v,q in zip(p,off)))
        for face in faces:
            self.chip_faces.append(tuple(j+start for j in face))
            self.chip_finish.append(m)

    def finish_chips(self):
        palette=list(dict.fromkeys(self.chip_finish))
        ob=self.mesh('Paint loss and old repairs',(0,0,0),self.chip_vertices,self.chip_faces,palette[0])
        for m in palette[1:]: ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',[palette.index(m) for m in self.chip_finish])

    def corner_wear(self,ob,corner,n,scale):
        """Follow the actual eased corner by interpolating the last 3 loops
        of the casting. Break the flake into old oxide and fresh scuffs."""
        rings=ob.data.vertices
        stride=(n+1)*4
        def at(u,v):
            k=min(int(u),n-1); t=u-k
            layer=min(int(v),4)
            start=layer*stride+corner*(n+1)+k
            pt=rings[start].co.lerp(rings[start+1].co,t)
            start+=stride
            return pt.lerp(rings[start].co.lerp(rings[start+1].co,t),v-layer)
        vertices=[]; faces=[]; indices=[]
        for j in range(73):
            u=n*(.085+.78*j/72)
            s=max(0,sin(pi*j/72))**.6
            attr=scale*s*(.55+.35*sin(1.74*u)+self.rng.uniform(-.11,.35))
            low=4.07-.81*attr
            high=4.07+min(.93,1.11*attr)
            for k,v in enumerate((low,low*.47+high*.53,high)):
                pt=at(u,v)
                pt.x+=.000093
                vertices.append(tuple(pt*1000))
                if j and k and (attr>.16 or self.rng.random()>.63):
                    q=j*3+k
                    faces.append((q-4,q-1,q,q-3))
                    indices.append(1 if k==1 or self.rng.random()<.35 else 0)
        scuff=self.mesh('Exposed alloy',tuple(ob.location*1000),vertices,faces,nickel,smooth=42)
        scuff.data.materials.append(edge)
        scuff.data.polygons.foreach_set('material_index',indices)

    def touchup(self,p,angle):
        x,y,z=p
        self.flake((x,y,z),10.7,4,undercoat,angle,.32,33)
        self.flake((x+.036,y,z),11.3,3.78,patch,angle+.09,.32,29)
        for j in range(4):
            t=self.rng.uniform(-13,10)
            r=self.rng.uniform(.58,1.83)
            self.flake((x+.102+j*.018,y+t*cos(angle),z+t*sin(angle)+self.rng.uniform(-4,4)),r,.43,
                       edge if j==0 else patch,angle,n=9)

    def soot(self,p,length,width,drift):
        # Traces in the dust where hot air has escaped above a joint.
        verts=[]; faces=[]; idx=[]
        for j in range(13):
            t=j/12
            w=width*(.19+.81*(1-t)**.7)*self.rng.uniform(.76,1.23)
            mid=drift*t+.43*sin(7*t)+self.rng.uniform(-.28,.28)
            for i in range(8):
                v=i/7-.5
                verts.append((0,mid+v*w,length*t*(1-1.25*v*v)))
                if i and j and self.rng.random()>(abs(v)*.26+t*.13):
                    q=j*8+i
                    faces.append((q-9,q-1,q,q-8))
                    idx.append(0 if abs(v)<.22 and j<9 else 1)
        ob=self.mesh('Soot whisker',p,verts,faces,soot)
        ob.data.materials.append(rubber)
        ob.data.polygons.foreach_set('material_index',idx)

    def control_wear(self):
        # The sound pickup and frame control are reached in the dark.
        rng=self.rng
        touch_polish(self.shutter_lid,[((2,-34,-62),(8,34,40)),((2,8,-95),(9,54,54)),((2,36,34),(8,21,30))])
        touch_polish(bpy.data.objects[self.tag+'Pressing'],[
            ((2.5,69,41),(12,27,55)),((2.5,-52,50),(13,43,51)),((2.5,9,-93),(11,77,27))])
        # Dry thumb smudges across the sight and by the keeper on this
        # side. Oil impressions stay on the opposite sealed drive window.
        dust=glass.copy()
        dust.name=self.tag+'Dry print on glass'
        t=dust.node_tree
        t.nodes['Mix Shader'].inputs[0].default_value=.42
        node=t.nodes['Principled BSDF']
        node.inputs['Base Color'].default_value=(.078,.058,.036,1)
        node.inputs['Roughness'].default_value=.395
        node.inputs['Metallic'].default_value=.08
        node.inputs['Coat Weight'].default_value=.04
        self.fingerprint((66.357,-116,25),-1.02,dust)
        self.fingerprint((89.57,-135,-272),2.32,dust)
        # Residue caught in the two lower corners of the smoked plate.
        for j in range(49):
            y=rng.choice((-163,-108))+rng.uniform(-2.9,2.8)
            z=-24.64+8.2*rng.random()**3
            r=.093+.46*rng.random()**2
            self.flake((66.374+j*.0006,y,z),r,r*.86,edge if j%5 else cast_rim,rng.random(),n=7)
        # A drag mark follows the arc of the sound door keeper. The
        # lower left quadrant of the selector washer shows an old spanner slip.
        for j in range(29):
            a=rng.uniform(-.55,.62)
            radius=20+rng.uniform(-1.7,2.1)
            y=-114+radius*sin(a)
            if -109<y<-100:
                self.flake((76.58+.003*j,y,-263+radius*cos(a)),rng.uniform(.57,2.37),
                    rng.uniform(.18,.68),rng.choice([edge,undercoat,cast_rim]),-a,n=9)
        for j in range(13):
            y=-256.3+rng.uniform(-2.1,2.4)
            self.flake((81.037+.004*j,y,-262+1.06*(y+256)+rng.uniform(-1.9,1.6)),rng.uniform(.31,2.14),
                       .36,cast_rim if j%2 else edge,.95,n=9)

    def motor_detail(self):
        # These bolts retain the bell, clear of the brake linkage. Their
        # bosses are flat. The older hex is stained around its washer.
        P,D=self.panel,self.disc
        for j,a in enumerate((-.588,.51)):
            r=102.5
            p=(-73+r*cos(a),166,-313-r*sin(a))
            boss=self.obj('End bell boss',None,p,(0,a,0))
            D('Cast seat',(-1.69,0,0),13.05,7.6,casing,bev=2.3,n=28,parent=boss)
            D('Fiber washer',(2.32,0,0),9.53,1.61,undercoat if j else gun,bev=.55,n=28,bore=5.91,parent=boss)
            D('Plated lock washer',(3.24,0,0),8.96,1.17,edge,bev=.37,n=28,bore=4,parent=boss)
            D('End bell bolt',(5.51,0,0),6.87,5.2,pickup if j else blued,bev=.78,n=6,rot=(.17+j*.39,0,0),parent=boss)
            D('Bolt stamp',(8.1,0,0),3.68,.32,gun if j else edge,bev=.09,n=18,bore=2.84,parent=boss)
        # Caught light on the casting seam, broken by several tool strikes.
        D('End bell seat',(-73,152.78,-313),102.91,2.48,gun,'y',.72,64,100.31)
        D('Machined edge',(-73,153.63,-313),103.14,.83,edge,'y',.27,64,102.42)
        # Dust darkens the recess at the motor plug.
        touch_polish(bpy.data.objects[self.tag+'Bell housing'],[
             ((102,0,0),(21,21,33)),((89,-6,53),(16,19,31)),((90,-4,-51),(20,24,32))])
        # Chipped corner of the lid; contact rub along the lower land.
        for j in range(15):
            y=self.rng.uniform(198.9,205.3)
            z=-353.3-1.16*self.rng.random()*(206-y)
            self.flake((36.057+j*.004,y,z),.45+self.rng.random()*1.65,.37,
                       edge if j%2 else undercoat,.63,n=8)
        P('Supply rule',(37.08,229,-379.25),(.17,29,.53),plate,.18,0,n=2)
        for dy in (-16,16):
            D('Pin head',(37.06,229+dy,-372),1.18,.7,pewter,bev=.23,n=12)

    def wear(self):
        P,D=self.panel,self.disc
        rng=self.rng
        if not self.i:
            self.corner_wear(self.shutter_lid,0,5,1.02)
            self.corner_wear(self.sound_lid,3,8,1.14)
            self.touchup((61.57,-153,60),-.18)
            self.soot((61.565,-106,50),25,8.7,3.3)
            self.soot((61.563,-171,49),19,5.8,-2.2)
            # Small crescent of nicks from turning the glass-door catches.
            for z0 in (89,-164):
                for j in range(12):
                    a=rng.uniform(-.5,.67)
                    dy=rng.uniform(-3,3)
                    self.flake((66.69+j*.008,155+dy,z0+13+8*sin(a)),rng.uniform(.2,.96),rng.uniform(.31,1.6),edge,a,n=8)
        else:
            self.corner_wear(self.sound_lid,1,8,.96)
            self.touchup((76.58,-221,-311),.26)
        # Studs and paint loss on the two inner returns. A few flecks lie
        # below the clip, otherwise the film chamber is kept clean.
        for z0 in (116,-128):
            d=43 if z0>0 else 36
            for x in (-38,42):
                for z in (z0+d,z0-d):
                    D('Liner stud',(x,145.68,z),3.8,1.27,edge,'y',.51,20)
                    P('Liner slot',(x,145.025,z),(5.65,.046,1.05),rubber,.36,0,axis='y',n=1,rot=(0,rng.uniform(0,3),0))
            for j in range(21):
                v=rng.choice([-1,1])
                x=44+rng.uniform(-5,8)
                z=z0+rng.choice([2-d,19,31])*v+rng.uniform(-6,4)
                r=rng.uniform(.23,1.36)
                self.flake((x,145.28-.006*j,z),r*.82,r*1.86,undercoat if j%2 else gun,.13*j,n=7,return_wall=True)
        # Load marks low down on the control panel and on the lower lip.
        for y,z in [(-207,-399),(-266,-288),(-123,-376),(-219,-318)]:
            for j in range(8):
                self.flake((76.59+j*.012,y+rng.uniform(-10,10),z+rng.uniform(-4,4)),
                           rng.uniform(.35,3.8),rng.uniform(.22,.74),edge if rng.random()>.45 else undercoat,rng.uniform(-.55,.22),n=9)
        for j in range(9):
            self.flake((81.08+j*.008,-240+rng.uniform(-12,11),-272+rng.uniform(-3,4)),rng.uniform(.39,2.5),.58,edge,-.4,n=9)
        # Focus-clamp lacquer, broken at the head of the screw.
        for j in range(4):
            self.flake((45.4+j*.032,120+rng.uniform(-1.3,1.2),-2+rng.uniform(-1.2,.8)),1.2,.72,red,.35,n=9)


def build():
    col=bpy.data.collections.new('HEAD')
    bpy.context.scene.collection.children.link(col)
    actions=set(bpy.data.actions)
    global screw_meshes,library
    library={}
    screw_meshes={}
    palette()
    surface_library()
    for i in range(len(MACHINES)):
        u=Unit(i,col)
        u.casting()
        u.gearbox()
        u.service_lines()
        u.door()
        u.fore_end()
        u.selectors()
        u.motor()
        u.optics()
        u.wear()
        if not i:
            u.control_wear()
            u.motor_detail()
        u.finish_chips()
    library.clear()
    screw_meshes.clear()
    for act in set(bpy.data.actions)-actions:
        if not act.name.startswith(PA): act.name=PA+act.name
