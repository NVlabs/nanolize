"""TERN | solar-rejecting cupola windows. Metres, +Y toward the source.
Motion comes from the moving eye, the changing room and the actual lensed world.
No painted reflections, secondary world, keyed transparencies or handlers.
"""
from math import sin, cos, sqrt, pi, radians
from random import Random
from mathutils import Vector
import bpy
import base as B

# Geometry and optical controls are shared by the two views of the same panes.
SEED = 73108
SIDE_COUNT = 6
NEW_FILTER = 2                     # 03 in the cabin
RINGS, SECTORS = 112, 384
LAP = .012                         # fractional side overlap, per CONTRACT
C = (0, B.PANE_APEX[1]-B.CURVE_R, 0)
# R values are normal-incidence reflection mixes before the colour filters.
# Ray direction, not active camera or shot, determines which layer is seen.
SILICA = 1.4585
FILMS_NM = ((1.38,95.),(2.10,51.),(1.38,100.),(2.10,56.),(1.38,94.))
R_FRONT, R_INNER = .351, .058
R_SIDE, R_CABIN = .268, .082
THROUGH = (.838, .875, .881)
KEY_PASS = (.123, .129, .130)
WEDGE = radians(.262)

# Nominal ply thickness from the reference section, in order from space.
# The gaps, controlled bevels and extent of exposed edge are design choices.
CROWN_PLIES = (.0094,.0368,.0368,.0112)
SIDE_PLIES = (.0094,.0254,.0254,.0112)
EDGE_RECESS, PLY_GAP = .00036,.0032
PLY_MARGINS = (.0046,.0028,.0036,.0054)
HEATER_SIDE = 0
HEATER_TRACES = (.0228,.0249)
HEATER_PADS = (.512,.572)
SIDE_REVERSE = EDGE_RECESS+sum(SIDE_PLIES[:3])+3*PLY_GAP
ARRIS_REFLECTION = .18
ARRIS_STEPS = 10
TICKS = ((17.68,.0136,.00125),(18.37,.0082,.00093))

# Limits of contact on the inner scratch pane and outer filter.
SCRATCH = EDGE_RECESS+sum(CROWN_PLIES)+3*PLY_GAP+.00004
FINGERS = ((315.2,.497,-.22),(318.1,.505,.34))
WIPE_STEPS = (143,78)
WIPE_MAX = .088
SPALLS = ((165.71,.578,.0038,.00096),(166.12,.5768,.00145,.00077),
          (167.34,.5781,.0024,.00183))
CHIP = (.824,.607)                 # t, q on flat 03
CHIP_DIAMETER = .007
PITS = ((.456,25.14,.00101),(.452,213.85,.00087))

def surface(col, name, verts, faces, material, smooth=False):
    mesh = bpy.data.meshes.new('GLASS_'+name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    if smooth:
        mesh.polygons.foreach_set('use_smooth', [True]*len(faces))
    mesh.update()
    ob = bpy.data.objects.new(mesh.name, mesh)
    col.objects.link(ob)
    return ob

def material(name):
    m = bpy.data.materials.new('GLASS_'+name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m

def film_tint(mu):
    """Colour of the vacuum-side dielectric stack, air to fused silica.
    Recursively add s and p amplitudes including the round-trip phase in
    each film. Three visible wavelengths and no absorption in the films.
    Normalize for hue only. The solar and AR weights remain independently
    adjustable by the lighting crew. Baked into the angular ramp at build.
    """
    import cmath
    media = ((1.,0.),) + FILMS_NM + ((SILICA,0.),)
    if mu <= 1.e-6:
        return (1.,1.,1.,1.)
    c = [sqrt(1-(1-mu*mu)/(n*n)) for n,d in media]
    def band(wavelength):
        result = 0.
        for pol in (-1,1):
            admittance = [n*c[i]**pol for i,(n,d) in enumerate(media)]
            amp = 0.
            for i in reversed(range(len(media)-1)):
                left,right = admittance[i:i+2]
                fresnel = (left-right)/(left+right)
                amp = (fresnel+amp)/(1+fresnel*amp)
                n,d = media[i]
                amp *= cmath.exp(4j*pi*n*d*c[i]/wavelength)
            result += abs(amp)**2
        return result*.5
    rgb = [band(wl) for wl in (630,545,460)]
    return tuple(channel/max(rgb) for channel in rgb)+(1.,)


def coating(name, crown=False, replacement=False):
    """Equivalent thin plate. Front solar reflector and cabin AR stack.

    Fresnel uses air -> silica on either side. Both exterior and cabin are
    looking through air at their respective first surfaces. Flip n for the
    backface here to compensate for the Fresnel node's own inversion.
    """
    m = material(name)
    m.diffuse_color = (.18, .26, .28, .35)
    nt = m.node_tree
    def node(kind,label,x,y):
        n = nt.nodes.new('ShaderNode'+kind)
        n.name = n.label = label
        n.location = (x,y)
        return n
    def plug(n,i,value):
        if isinstance(value,bpy.types.NodeSocket):
            nt.links.new(value,n.inputs[i])
        else:
            n.inputs[i].default_value = value
    def mathop(op,label,x,y,*args):
        n = node('Math',label,x,y)
        n.operation = op
        for i,v in enumerate(args):
            plug(n,i,v)
        return n.outputs[0]
    def mix(label,x,y,weight,a,b,kind='MixShader'):
        n = node(kind,label,x,y)
        for i,v in enumerate((weight,a,b)):
            plug(n,i,v)
        return n.outputs[0]
    def glossy(label,x,y,col,r,norm):
        n = node('BsdfAnisotropic',label,x,y)
        plug(n,'Color',col)
        plug(n,'Roughness',r)
        plug(n,'Normal',norm)
        return n.outputs[0]
    geom = node('NewGeometry','Two optical faces',-1430,200)
    back = geom.outputs['Backfacing']
    normal = geom.outputs['Normal']
    if crown:
        # Evaluate local normal analytically to avoid facets in the thin ring.
        radial = node('VectorMath','Centre to surface',-1200,-300)
        radial.operation = 'SUBTRACT'
        plug(radial,0,geom.outputs['Position'])
        plug(radial,1,C)
        flip = mathop('MULTIPLY_ADD','Orient toward eye',-1200,-535,back,-2,1)
        unit = node('VectorMath','Incident hemisphere',-970,-300)
        unit.operation = 'SCALE'
        plug(unit,0,radial.outputs[0])
        plug(unit,'Scale',flip)
        norm = node('VectorMath','Polished sphere',-760,-300)
        norm.operation = 'NORMALIZE'
        plug(norm,0,unit.outputs[0])
        normal = norm.outputs[0]

    n = mathop('MULTIPLY_ADD','Silica',-1200,490,back,1/SILICA-SILICA,SILICA)
    fr = node('Fresnel','Silica / air',-990,490)
    plug(fr,'IOR',n)
    plug(fr,'Normal',normal)
    f0 = ((SILICA-1)/(SILICA+1))**2
    glancing = mathop('MULTIPLY_ADD','Grazing rise',-780,490,fr.outputs[0],1/(1-f0),-f0/(1-f0))
    front,inner = (R_FRONT,R_INNER) if crown else (R_SIDE,R_CABIN)
    floor = mathop('MULTIPLY_ADD','Solar block / AR',-780,240,back,inner-front,front)
    fall = mathop('SUBTRACT','Remaining fraction',-570,490,1,floor)
    weight = mathop('MULTIPLY_ADD','Coated Fresnel',-360,490,glancing,fall,floor)
    ray = node('LightPath','Disc key',-980,1060)
    through = (.702,.8,.863) if replacement else THROUGH
    t = mix('Visible / solar load',-700,1010,ray.outputs['Is Shadow Ray'],(*through,1),(*KEY_PASS,1),'MixRGB')
    transmit = node('BsdfTransparent','Clear path',-450,1000)
    plug(transmit,0,t)

    oblique = node('VectorMath','Incident cosine',-940,-816)
    oblique.operation = 'DOT_PRODUCT'
    plug(oblique,0,geom.outputs['Incoming'])
    plug(oblique,1,normal)
    tint = node('ValToRGB','Five dielectric layers',-681,-835)
    plug(tint,0,oblique.outputs[1])
    ramp = tint.color_ramp
    ramp.interpolation = 'LINEAR'
    ramp.elements[0].color = (1,1,1,1)
    ramp.elements[1].color = film_tint(1.)
    for i in range(1,16):
        ramp.elements.new(i/16).color = film_tint(i/16)
    hue = mix('Solar skin / cabin',-439,-160,back,tint.outputs[0],(.93,.993,.98,1),'MixRGB')
    rough = .016
    if crown:
        # A polish map remains fixed to the optic while a reflection moves
        # over it. Its coarser edge falls mostly within the seat's shadow.
        finish_map = node('Attribute','Polishing laps',-560,1290)
        finish_map.attribute_name = 'GLASS_polish'
        rough = finish_map.outputs['Fac']
    mirror = glossy('First surface',-190,-160,hue,rough,normal)
    reflected = mirror
    if crown:
        # Return off the pressure substrate after the ray has walked
        # across the curved window. First order in gauge / radius. Flips
        # sign with curvature as seen from the other side. A small wedge
        # additionally separates the two images at normal incidence.
        gap = (sum(CROWN_PLIES[:2])+PLY_GAP*2)/B.CURVE_R
        walk = mathop('MULTIPLY_ADD','Ply separation',-1280,-1170,back,2*gap,-gap)
        step = node('VectorMath','Ray walk',-1075,-1150)
        step.operation = 'SCALE'
        plug(step,0,geom.outputs['Incoming'])
        plug(step,'Scale',walk)
        displaced = node('VectorMath','Second tangent',-860,-1150)
        displaced.operation = 'ADD'
        plug(displaced,0,step.outputs[0])
        plug(displaced,1,normal)
        second = node('VectorMath','Second normal',-660,-1150)
        second.operation = 'NORMALIZE'
        plug(second,0,displaced.outputs[0])
        wedge = node('VectorRotate','Pressure ply wedge',-410,-984)
        wedge.rotation_type = 'AXIS_ANGLE'
        plug(wedge,'Vector',second.outputs[0])
        plug(wedge,'Axis',(.84,0,-.54))
        plug(wedge,'Angle',WEDGE)
        ghost = glossy('Secondary return',-190,-535,(.51,.798,.979,1),.023,wedge.outputs['Vector'])
        amount = mathop('MULTIPLY_ADD','Secondary share',-343,139,oblique.outputs[1],-.19,.317)
        reflected = mix('Two returns',114,-130,amount,mirror,ghost)
    final = mix('Coated optical plate',383,290,weight,transmit.outputs[0],reflected)
    plug(node('OutputMaterial','Plate',610,290),'Surface',final)
    return m

def sph(r,a,depth=0):
    return (r*cos(a), C[1]+sqrt(B.CURVE_R**2-r*r)-depth, r*sin(a))

def crown_window(col,m):
    verts,faces = [B.PANE_APEX],[]
    # Hold the polished core and open the specular lobe very gently in
    # the outer zone. Lengths here and on the cleaning marks are metres.
    def polish(r,a):
        x,z=r*cos(a),r*sin(a)
        feed = .52 + .18*sin(21*x+14*z) + .13*sin(61*r+5*z)
        feed += .09*cos(82*z-36*x) + .08*cos(92*r+37*x)
        runout = max(0., (r-.428)/.174)**2
        return .003+.011*feed+runout*(.035+.038*feed)
    values = [polish(0,0)]
    for k in range(1,RINGS+1):
        r = B.CLEAR_R*k/(RINGS-1) if k<RINGS else B.CLEAR_R+B.PANE_LAP
        start = len(verts)
        for j in range(SECTORS):
            verts.append(sph(r,j*2*pi/SECTORS))
            values.append(polish(r,j*2*pi/SECTORS))
            p,q = start+j,start+(j+1)%SECTORS
            faces.append((0,q,p) if k==1 else (p-SECTORS,q-SECTORS,q,p))
    ob = surface(col,'07_Pressure crown',verts,faces,m,True)
    law = ob.data.attributes.new('GLASS_polish','FLOAT','POINT')
    law.data.foreach_set('value',values)
    ob['GLASS_clear_radius_m'] = B.CLEAR_R
    ob['GLASS_curvature_m'] = B.CURVE_R
    ob['GLASS_wedge_rad'] = WEDGE
    return ob

def side_window(col,i,m):
    q = B.Q_MAX+LAP
    lo,hi = B.T_LO-LAP,B.T_HI+LAP
    points = [B.side_point(i,t,s) for t,s in ((lo,-q),(hi,-q),(hi,q),(lo,q))]
    ob = surface(col,'%02d_Optical flat'%(i+1),points,[(0,1,2,3)],m)
    ob['GLASS_position'] = i+1
    ob['GLASS_replaced'] = i==NEW_FILTER
    return ob

def finish(name, color, roughness, metallic=0., coverage=1., variation=0.):
    """Visible edge finishes only. All are passive."""
    import craft
    m = bpy.data.materials.new('GLASS_'+name)
    m.use_nodes = True
    m.diffuse_color = (*color,coverage)
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color,1)
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = roughness
    p.inputs['Alpha'].default_value = coverage
    if variation:
        craft.vary(m, hue=.011,value=variation, rough=.036, scale=48, seed=.731)
    return m

def rounded_path(corners, trim=.009, steps=6):
    """Small rounded mitres for the termination under the side seal."""
    loop = []
    for i,p in enumerate(corners):
        a = (corners[i-1]-p).normalized()*trim
        b = (corners[(i+1)%len(corners)]-p).normalized()*trim
        for j in range(steps+1):
            u = j/steps
            loop.append(p+a*(1-u)**2+b*u*u)
    return loop

def side_loop(i,inset,depth,trim=.009,steps=6):
    slant = sqrt((B.HEX_A-B.HEX_B)**2+B.CROWN_Y**2)
    lo,hi = B.T_LO+inset/slant,B.T_HI-inset/slant
    slope = B.Q_MAX*(B.HEX_A-B.HEX_B)/(sqrt(3)*slant)
    def q(t):
        ap = B.HEX_A+(B.HEX_B-B.HEX_A)*t
        return B.Q_MAX-inset*sqrt(3*(1+slope*slope))/ap
    raw = [Vector(B.side_point(i,t,q(t)*s,-depth)) for t,s in
           ((lo,-1),(lo,1),(hi,1),(hi,-1))]
    return rounded_path(raw,trim,steps)

def extrusion(verts,faces,loops,closed=False,wrap=True):
    n = len(loops[0])
    s = len(verts)
    for ring in loops:
        verts.extend(ring)
    for k in range(len(loops) if closed else len(loops)-1):
        a = s+k*n
        b = s+((k+1)%len(loops))*n
        for j in range(n if wrap else n-1):
            l = (j+1)%n
            faces.append((a+j,b+j,b+l,a+l))

def edge_finishes():
    """Absorption down the long path into the bonded edge. Thin film
    values in nm are for a restrained colour change on grazing glints.
    """
    def coated(name,color,rough,metal,tint,film):
        m = finish(name,color,rough,metal,variation=.16)
        p = m.node_tree.nodes['Principled BSDF']
        p.inputs['IOR'].default_value = SILICA
        p.inputs['Specular Tint'].default_value = (*tint,1)
        p.inputs['Thin Film Thickness'].default_value = film
        p.inputs['Thin Film IOR'].default_value = 1.81
        return m
    return [
        coated('Edge absorber',(.012,.032,.037),.177,.37,(.51,.69,.74),186),
        coated('Polished chamfer',(.074,.139,.135),.11,.59,(.72,.85,.88),149),
        coated('Anti-spall film edge',(.07,.053,.022),.24,.5,(.8,.67,.31),205),
        coated('Backup ply edge',(.022,.038,.044),.126,.49,(.58,.77,.90),161)
    ]

def edge_loop(i,k,inset,depth):
    if i is not None:
        return side_loop(i,inset,depth)
    loop = []
    for j in range(SECTORS):
        a = j*2*pi/SECTORS
        # Small independent run-out under the seat. The backup disc is
        # tilted by the same wedge modelled in the second glossy return.
        d = inset+.00038*sin(a+k*1.72)+.00009*cos(3*a-k*.92)
        r = B.CLEAR_R-d
        dy = WEDGE*r*(.54*cos(a)+.84*sin(a)) if k==1 else 0
        loop.append(sph(r,a,depth+dy))
    return loop

def edge_stack(col, i, mats):
    """Only the edges of the four deep plies. In section the anti-spall
    glass, two pressure substrates and debris barrier are distinct.
    The central rays go through just one integrated optical shader.
    """
    verts,faces,slots = [],[],[]
    plies = CROWN_PLIES if i is None else SIDE_PLIES
    level = EDGE_RECESS
    # Outside to inside. d is the small green bevel just inboard of the seat.
    for k,(gauge,d) in enumerate(zip(plies,PLY_MARGINS)):
        f = .00064 if k in (0,3) else .00123
        section = ((-.0038,0),(d-f,0),(d-.17*f,.53*f),(d,.86*f),
                   (d,gauge-f),(d-.13*f,gauge-.59*f),(d-f,gauge),(-.0038,gauge))
        loops = [edge_loop(i,k,u,level+h) for u,h in section]
        extrusion(verts,faces,loops,True)
        edge = 3 if k==1 else 0
        face = 2 if k==3 else 0
        for slot in (face,1,1,edge,1,1,face,0):
            slots.extend([slot]*len(loops[0]))
        level += gauge+PLY_GAP
    number = 7 if i is None else i+1
    ob = surface(col,'%02d_Section through four plies'%number,verts,faces,mats[0],True)
    for m in mats[1:]:
        ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',slots)
    ob.data.set_sharp_from_angle(angle=radians(18))
    return ob

def polished_arris_material(name='Silica edge return', reflect=ARRIS_REFLECTION,
                             rough=.017, hue=(.806,.939,.912,1.)):
    """Soft green edge of the redundant side pane. Only the sloping face
    returns a second reflection. Fully clear centre is left open.
    """
    m = material(name)
    nt = m.node_tree
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.location = (-310,180)
    tr.inputs[0].default_value = (.923,.952,.948,1.)
    reflection = nt.nodes.new('ShaderNodeBsdfAnisotropic')
    reflection.location = (-310,-40)
    reflection.inputs[0].default_value = hue
    reflection.inputs['Roughness'].default_value = rough
    mix = nt.nodes.new('ShaderNodeMixShader')
    mix.location = (0,30)
    mix.inputs[0].default_value = reflect
    nt.links.new(tr.outputs[0],mix.inputs[1])
    nt.links.new(reflection.outputs[0],mix.inputs[2])
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (220,30)
    nt.links.new(mix.outputs[0],out.inputs[0])
    return m

def polished_arris(col,i,mat,inner=False):
    """Eased bevel on the outer face of the second ply, inside the debris
    pane. It can pick up oblique cabin reflections that miss the main face.
    """
    verts,faces = [],[]
    loops = []
    level = SIDE_PLIES[0]+PLY_GAP+EDGE_RECESS
    if inner:
        # The heater side also has a polished edge on the next pane.
        # Neither face runs across the optical aperture. The slight
        # disagreement in bevel angles doubles the pilot-lamp return.
        level += SIDE_PLIES[1]+PLY_GAP
    for j in range(ARRIS_STEPS+1):
        u = j/ARRIS_STEPS
        # A shallow convex roll-off toward the seal.
        # The exposed pressure bevels facing the two record banks are
        # steeper. Their opposing 25 and 29 degree grinds catch the
        # pilot lenses on the far side of the cabin in the moving eye.
        slope = .4756 if inner else {0:.47,3:.544}.get(i,.196)
        width = .021 if i in (0,3) else .016
        d = .009+width*(1-u)
        drop = width*(slope*u+(.0017 if i in (0,3) else .056)*u*u)
        loops.append(side_loop(i,d,level+drop,.012+.016*u,10))
    extrusion(verts,faces,loops[::-1])
    label = 'Heater side inner bevel' if inner else 'Polished pressure bevel'
    return surface(col,'%02d_%s'%(i+1,label),verts,faces,mat,True)


def crown_bevel(col):
    """A shallow polished bevel on the redundant pressure pane.

    This second return sees a different part of the room from the very
    nearly concentric primary sphere. The broad bevel is eased into the
    spherical substrate and terminates behind the green ply edge.
    """
    # Radial section (m) and local tangent, integrated from inside out.
    law = ((.557,.359),(.559,.437),(.561,.518),(.565,.5165),
           (.571,.513),(.578,.509),(.585,.505),(.590,.502),
           (.592,.505),(.593,.538),(.594,.621),(.596,.86),(.598,1.17))
    verts,faces,loops = [],[],[]
    y = sph(law[0][0],0,EDGE_RECESS+CROWN_PLIES[0]+PLY_GAP)[1]
    for j,(radius,slope) in enumerate(law):
        if j:
            r0,s0 = law[j-1]
            y -= (slope+s0)*.5*(radius-r0)
        loop = []
        for k in range(SECTORS):
            a = k*2*pi/SECTORS
            # Follow the actual tilt of this substrate in the edge stack.
            dy = WEDGE*radius*(.54*cos(a)+.84*sin(a))
            loop.append((radius*cos(a),y-dy,radius*sin(a)))
        loops.append(loop)
    extrusion(verts,faces,loops)
    m = polished_arris_material('Crown pressure bevel', .036, .031)
    surface(col,'07_Rolled pressure bevel',verts,faces,m,True)

def rear_facet(col):
    """The opposite grind on the inboard cover turns *into* the stack.
    The camera on the sun side can glimpse the disc a second time in
    this thin margin. Its illuminated length depends on the eye.
    """
    v,f,loops = [],[],[]
    ri=.584
    base_y=sph(ri,0,SCRATCH)[1]
    # Rolled entry, shallow land, steep return to the seat.
    section=((0,0),(.0006,-.00016),(.0011,-.00018),(.0019,-.000141),
             (.003,-.000056),(.005,.000142),(.007,.000391),
             (.0081,.00057),(.0088,.000746),(.0093,.00101),
             (.010,.00193),(.0116,.004))
    for u,h in section:
        row=[]
        for j in range(SECTORS):
            a=j*2*pi/SECTORS
            run=.00023*sin(3*a+1.5)+.00007*cos(7*a-.64)
            r=ri+u+run
            y=base_y+h-.38*run+u*(.008*sin(5*a)+.0037*cos(13*a))
            row.append((r*cos(a),y,r*sin(a)))
        loops.append(row)
    extrusion(v,f,loops)
    m = polished_arris_material('Cover plate chamfer',.12,.048,(.49,.88,.94,1.))
    surface(col,'07_Inboard cover chamfer',v,f,m,True)

def heater(col):
    """Twin tracks of the same bus terminating at two tinned pickups.
    Deposited on the reverse of the cabin scratch pane. The lead-out tongues
    continue under the upper gasket, where DOME owns the metalwork.
    """
    i = HEATER_SIDE
    verts,faces = [],[]
    steps = 12
    slant = sqrt((B.HEX_A-B.HEX_B)**2+B.CROWN_Y**2)
    def track(d,g):
        p = side_loop(i,d,g,.018-(d-.025),steps)
        m = (steps+1)*3
        a = B.T_HI-d/slant
        return ([Vector(B.side_point(i,a,HEATER_PADS[0],-g))]+p[m:]+p[:m]
                +[Vector(B.side_point(i,a,HEATER_PADS[1],-g))])
    g = SIDE_REVERSE
    for d in HEATER_TRACES:
        section = [(d-.00038,g),(d-.00030,g-.00006),(d+.0003,g-.00006),
                   (d+.00038,g),(d+.00034,g+.00009),(d-.00034,g+.00009)]
        loops = [track(u,h) for u,h in section]
        start = len(verts)
        extrusion(verts,faces,loops,closed=True,wrap=False)
        ends = [start+k*len(loops[0]) for k in range(len(section))]
        faces.extend((tuple(reversed(ends)),tuple(e+len(loops[0])-1 for e in ends)))
    foil = finish('Resistive return',(.44,.239,.082),.247,.68,.89,.21)
    surface(col,'01_Heater return',verts,faces,foil,True).data.set_sharp_from_angle(angle=radians(25))

    solder = finish('Tinned contacts',(.33,.346,.31),.238,.67,variation=.22)
    verts,faces = [],[]
    for q in HEATER_PADS:
        def land(t0,t1,half,corner,h):
            return rounded_path([Vector(B.side_point(i,t,q+side*half,-h))
                          for t,side in ((t0,-1),(t0,1),(t1,1),(t1,-1))],corner,5)
        def boss(profile):
            n = len(profile[0])
            start = len(verts)
            end = start+n*len(profile)
            start_wall = len(faces)
            extrusion(verts,faces,profile)
            for k in range(start_wall,len(faces)):
                faces[k] = faces[k][::-1]
            faces.extend((tuple(range(start+n-1,start-1,-1)),tuple(range(end-n,end))))
        boss([land(B.T_HI-.035+bevel,B.T_HI-.013-bevel,.016-bevel*1.9,.0021,g+h)
              for bevel,h in ((.0006,-.0004),(0,-.00014),(0,.00029),(.00074,.00059))])
        boss([land(B.T_HI-.015,B.T_HI+.004,.0071,.0014,g+h) for h in (-.00009,.00014)])
    ob = surface(col,'01_Heater lands',verts,faces,solder,True)
    ob.data.set_sharp_from_angle(angle=radians(25))

def inspection(col):
    # Two short silver-frit registration strokes. Slightly off register.
    ink = scatter('Fired datum frit',(.57,.538,.426),.32,.27,.24)
    for i,(theta,span,w) in enumerate(TICKS):
        verts,faces = [],[]
        start = B.CLEAR_R-.009
        for k in range(8):
            t = k/7
            r = start-span*t
            a = radians(theta)+.00015*t
            hw = .5*w/r * (.71 if k in (0,7) else 1.)
            for side in (-1,1):
                verts.append(sph(r,a+side*hw,.00019+i*.01282))
            if k:
                p = 2*k
                faces.append((p-2,p,p+1,p-1))
        surface(col,'07_Registration %d'%(1+i),verts,faces,ink)


def scatter(name, color, rough, backlit=.43, gloss=.2, load=False):
    """A trace of scattering material. With GLASS_load this is spatially
    weighted. The back-lit component transmits the key to the observer.
    """
    m = material(name)
    nt = m.node_tree
    def n(kind,x,y):
        node = nt.nodes.new('ShaderNode'+kind)
        node.location = (x,y)
        return node
    def mix(x,y,f,a,b):
        blend = n('MixShader',x,y)
        if isinstance(f,bpy.types.NodeSocket):
            nt.links.new(f,blend.inputs[0])
        else:
            blend.inputs[0].default_value = f
        nt.links.new(a.outputs[0],blend.inputs[1])
        nt.links.new(b.outputs[0],blend.inputs[2])
        return blend
    front = n('BsdfDiffuse',-560,150)
    back = n('BsdfTranslucent',-560,-50)
    front.inputs[0].default_value = back.inputs[0].default_value = (*color,1)
    body = mix(-300,80,backlit,front,back)
    reflection = n('BsdfAnisotropic',-300,-120)
    reflection.inputs['Color'].default_value = (.68,.77,.82,1)
    reflection.inputs['Roughness'].default_value = rough
    layer = mix(-40,0,gloss,body,reflection)
    if load:
        amount = n('Attribute',-910,510)
        amount.attribute_name = 'GLASS_load'
        grain = n('TexNoise',-910,244)
        grain.inputs['Scale'].default_value = 675
        grain.inputs['Detail'].default_value = 2.85
        grain.inputs['Roughness'].default_value = .65
        loc = n('TexCoord',-1160,182)
        nt.links.new(loc.outputs['Object'],grain.inputs['Vector'])
        density = n('Math',-664,505)
        density.operation = 'MULTIPLY_ADD'
        nt.links.new(grain.outputs[0],density.inputs[0])
        density.inputs[1].default_value = 3.5
        density.inputs[2].default_value = -.75
        total = n('Math',-415,510)
        total.operation = 'MULTIPLY'
        total.use_clamp = True
        nt.links.new(density.outputs[0],total.inputs[0])
        nt.links.new(amount.outputs['Fac'],total.inputs[1])
        layer = mix(190,270,total.outputs[0],n('BsdfTransparent',-37,229),layer)
    nt.links.new(layer.outputs[0],n('OutputMaterial',427,225).inputs['Surface'])
    return m

def trace(col,name,verts,faces,loads,mat):
    ob = surface(col,name,verts,faces,mat,True)
    attribute = ob.data.attributes.new('GLASS_load','FLOAT','POINT')
    attribute.data.foreach_set('value',loads)
    return ob

def hairline(col,mat):
    """Fine streak left near the sill by grit under a cleaning cloth."""
    rng = Random(SEED+12)
    verts,faces,loads = [],[],[]
    for j in range(128):
        u = j/127
        a = radians(296+10*u)
        r = B.CLEAR_R-.156+.019*u+.011*sin(2.6*u)+rng.uniform(-.00004,.00004)
        half = .000255*(.45+.55*sin(pi*u))*(.82+.18*cos(52*u))
        verts.extend([sph(r+d,a,SCRATCH) for d in (-half,half)])
        alpha = (.64+.30*sin(6.2*u))*sin(pi*u)**.4*rng.uniform(.41,.85)
        loads.extend([alpha*.73,alpha])
        if j and not (49<j<56 or 110<j<112):
            k = j*2
            faces.append((k-2,k-1,k+1,k))
    return trace(col,'07_Sill hairline',verts,faces,loads,mat)

def fingerprints(col,mat):
    """Two partial dabs on the anti-spall face beside the lower grip.
    A few dragged ridges are left, with pressure dying away at either end.
    """
    rng = Random(SEED+5)
    for i,(theta,r0,tilt) in enumerate(FINGERS):
        verts,faces,loads = [],[],[]
        a = radians(theta)
        x0,z0 = r0*cos(a),r0*sin(a)
        small = 1.23-.18*i
        for line in range(22):
            t = line/21
            extent = rng.uniform(.87,1.22)
            phase = rng.uniform(-.21,.21)+(.48-.69*i)*(t-.45)
            # A few ridges lost where the fingertip rolled back from the glass.
            pressure = .21+.79*(.5+.5*cos(14.8*t+.7*i))**.67
            ink = rng.uniform(.41,.80) * (1-.33*i) * pressure
            start = len(verts)
            for j in range(49):
                u = j/48
                b = (u-.5)*2.5*extent+phase
                distortion = .00019*sin(4*b+7*t)+.00016*sin(8*b-3*t)
                hw = (.000105+.000141*sin(pi*u))*rng.uniform(.68,1.17)
                for edge in (-1,1):
                    w = distortion+edge*hw
                    x = small*((.004+.007*t+w)*sin(b)+.0018*t+.0035*i*t*t)
                    z = small*((.0052+.0104*t+w)*cos(b)-.0085+.0007*sin(3*b))
                    px = x0+x*cos(tilt)-z*sin(tilt)
                    pz = z0+x*sin(tilt)+z*cos(tilt)
                    verts.append((px,C[1]+sqrt(B.CURVE_R**2-px*px-pz*pz)-SCRATCH,pz))
                    loads.append(ink * sin(pi*u)**.72 * (.51+.49*cos(3.8*t-1.6+1.9*u*i))
                                 * rng.uniform(.47,1.14))
                if j and not (line%7==1 and 19<j<28) and rng.random()>.044:
                    k = start+j*2
                    faces.append((k-2,k,k+1,k-1))
        trace(col,'07_Thumb drag %d'%(i+1),verts,faces,loads,mat)

def wipe(col,mat):
    """One reach around the edge. Vary the profile transverse to the sweep.
    Actual geometry keeps both ends out of the main line of sight.
    """
    rng = Random(SEED+6)
    verts,faces,loads = [],[],[]
    nx,ny = WIPE_STEPS
    profile = []
    for j in range(ny+1):
        v = j/ny
        strength = (.16+.23*sin(3*pi*v)**2)*rng.uniform(.39,1.14)
        if j in (11,12,21,50,51,62,66):
            strength += rng.uniform(.24,.88)
        profile.append(strength*sin(pi*v)**.74)
    for i in range(nx+1):
        u = i/nx
        for j in range(ny+1):
            v = j/ny
            a = radians(264+61*u+(v-.5)*3.8+.51*sin(v*4.8))
            r = .432+.024*cos(2.8*u-.21)+(.063-.028*u)*(v-.5)
            r += .0007*sin(11*u+v*2.1)+.0014*cos(4.9*v+u*2)
            verts.append(sph(r,a,-.000062))
            strength = (.18+.82*sin(5.8*u+v*1.9)**2)*sin(pi*u)**.61
            strength *= .31+.69*cos(u*13+v*5.9)**2
            loads.append(WIPE_MAX*profile[j]*strength*rng.uniform(.44,1.48))
            if i and j:
                k = len(verts)-1
                faces.append((k-ny-2,k-ny-1,k,k-1))
    trace(col,'07_Faint cleaning pass',verts,faces,loads,mat)

def flecks(col,mat):
    rng = Random(SEED+22)
    verts,faces,loads = [],[],[]
    for a,r,span,w in SPALLS:
        start = len(verts)
        for k in range(13):
            u = k/12
            b = radians(a)+(u-.5)*span/r
            center = r+w*.36*sin(u*7.2)
            for sign in (-1,1):
                width = w*sign*rng.uniform(.27,.62)*(.25+.75*sin(pi*u))
                verts.append(sph(center+width,b,-.00009))
                loads.append(rng.uniform(.14,.63))
            if k:
                p = start+k*2
                faces.append((p-2,p,p+1,p-1))
    trace(col,'07_Filter margin spalls',verts,faces,loads,mat)

def fracture(col,label,O,n,radius,mat,seed,chip):
    """Tiny conchoidal fracture. Frost low in the bowl, a nest of much
    clearer half-rings above it and a short lateral pair of edge glints.
    """
    rng = Random(seed)
    u = Vector((0,0,1)).cross(n).normalized()
    v = n.cross(u).normalized()
    verts,faces,loads = [],[],[]
    def pos(a,r,relief,shift=0):
        return O+radius*(u*r*cos(a)+v*(r*sin(a)+shift)+n*relief)
    span = 64 if chip else 17
    verts.append(pos(0,0,.025,-.23))
    loads.append(.52)
    for ring in range(1,9):
        t = ring/8
        for j in range(span):
            a = j*2*pi/span
            r = t*(.85+.035*sin(3*a)+.03*cos(5*a)+rng.uniform(-.038,.038))
            h = .022+.099*t*t+rng.uniform(-.011,.013)
            verts.append(pos(a,r,h,-.23*(1-t)))
            value = max(0,min(1,.58-1.05*sin(a)*t-.56*t**3))
            loads.append((.085+.95*value)*rng.uniform(.60,1.38))
            p = 1+(ring-1)*span+j
            q = 1+(ring-1)*span+(j+1)%span
            faces.append((0,p,q) if ring==1 else (p-span,p,q,q-span))
    if chip:
        for offset,frac in enumerate((.33,.48,.65,.815,.963)):
            start = len(verts)
            for j in range(50):
                t = j/49
                a = (t-.5)*(2.44+.32*offset)+1.55-.066*offset
                for sign in (-1,1):
                    r = frac+sign*rng.uniform(.013,.058)*sin(pi*t)+rng.uniform(-.018,.018)
                    verts.append(pos(a,r,.14+.021*sign-.015*offset,.022-.034*offset))
                    loads.append((.26+.50*sin(pi*t))*rng.uniform(.33,1.24))
                if j and rng.random()>.05:
                    p = start+j*2
                    faces.append((p-2,p-1,p+1,p))
        for s in (-1,1):
            start = len(verts)
            for j in range(9):
                t = j/8
                for h in (-1,1):
                    verts.append(O+radius*(u*s*(.75+.25*t)+v*(s*.12-.054+t*.029+
                                        h*.049*(1.05-t))+n*(.138+.039*h)))
                    loads.append(.9*(1-.8*t))
                if j:
                    k = start+j*2
                    faces.append((k-2,k-1,k+1,k))
    return trace(col,label,verts,faces,loads,mat)

def impacts(col,mat):
    i = NEW_FILTER
    origin = Vector(B.side_point(i,*CHIP))
    normal = (Vector(B.side_point(i,*CHIP,1))-origin).normalized()
    frost = scatter('Shell fracture',(.67,.784,.833),.215,.54,.21,True)
    fracture(col,'03_Seven mm impact',origin,normal,CHIP_DIAMETER*.5,frost,SEED+30,True)
    for k,(r,angle,size) in enumerate(PITS):
        O = Vector(sph(r,radians(angle)))
        n = (O-Vector(C)).normalized()
        fracture(col,'07_Pit %d'%(k+1),O,n,size,mat,SEED+40+k,False)


def seat_bloom(col,mat):
    """Thin deposit next to the outer seal. Breaks in the film follow
    cleaning access. Most of its width transmits over 98 percent.
    """
    rng = Random(SEED+75)
    v,f,d = [],[],[]
    samples = 640
    cross = ((0,.43),(.018,.98),(.055,.48),(.127,.19),(.164,.35),
             (.22,.21),(.34,.15),(.53,.1),(.71,.059),(.79,.023),
             (1,0))
    for j in range(samples):
        a = 2*pi*j/samples
        # Two large protected crescents disappear behind clean bays.
        amount = min(1.,max(0.,.39+.55*cos(2*a-.7)+.39*sin(5*a+2.)+
                  .12*sin(19*a)+.09*cos(57*a-.5)))
        width = .043+.016*cos(4*a)+.006*sin(15*a)+.002*sin(86*a)
        for t,density in cross:
            r = .59563-width*t*(1+rng.uniform(-.085,.085))
            r += .00032*cos(11*a+.9)+.00021*sin(67*a)
            v.append(sph(r,a,-.00012))
            d.append(.15*amount*density*rng.uniform(.5,1.36))
    size = len(cross)
    for j in range(samples):
        for k in range(size-1):
            p,q = j*size+k,((j+1)%samples)*size+k
            f.append((p,p+1,q+1,q))
    return trace(col,'07_Filter seal falloff',v,f,d,mat)

def coating_dust(col,mat):
    """Small islands at four interrupted margins of the deposited filter.
    They live on the surface. Against a highlight, the clear gaps survive.
    """
    rng=Random(SEED+78)
    v,f,d=[],[],[]
    for angle,scatter_angle,count,reach in ((209,6,108,.054),(321,9,78,.045),
                (160,4,57,.027),(31,6,41,.033),(288,14,49,.087)):
        for j in range(count):
            a = radians(rng.gauss(angle,scatter_angle))
            r = .586-min(.21,rng.expovariate(1./reach))
            x,z = r*cos(a),r*sin(a)
            body = rng.choice((.00017,.00022,.00031,.00046))
            if j%9==0:
                body *= 1.95
            long = body*rng.uniform(.8,1.65)
            alpha = rng.uniform(.18,.65)
            origin = len(v)
            v.append(sph(r,a,-.00025))
            d.append(alpha)
            for k in range(6):
                b=pi*k/3+rng.uniform(-.27,.27)
                s=rng.uniform(.57,1.35)
                px=x+long*cos(b)*s
                pz=z+body*sin(b)*s
                v.append((px,C[1]+sqrt(B.CURVE_R**2-px*px-pz*pz)+.00021,pz))
                d.append(alpha*rng.uniform(.06,.61))
                f.append((origin,origin+1+(k+1)%6,origin+1+k))
    return trace(col,'07_Sputter islands',v,f,d,mat)

def cloth_tracks(col,mat):
    """Shallow, interrupted scores in the vacuum filter, grouped by the
    direction of work. One long dragged fibre and shorter side streaks.
    """
    rng=Random(SEED+23)
    v,f,d=[],[],[]
    def trail(x,z,heading,length,width,curvature,pressure,steps):
        start=len(v)
        h=rng.uniform(-1.,1.)
        for k in range(steps+1):
            t=k/steps
            run=length*(t-.5)
            bow=run*run*curvature+.00008*sin(6*t+h)
            mask=max(.0,sin(pi*t))**.52
            alpha=pressure*mask*(.67+.33*sin(h+9*t))*rng.uniform(.58,1.28)
            if length>.08:
                # Only a few fibres still carry grit at the end of a pass.
                alpha *= .22+.78*cos(h*3.6+t*6.1+sin(t*3.4+h))**2
            for side in (-1,1):
                dy=bow+width*mask*side*rng.uniform(.25,.63)
                px=x+run*cos(heading)-dy*sin(heading)
                pz=z+run*sin(heading)+dy*cos(heading)
                v.append((px,C[1]+sqrt(B.CURVE_R**2-px*px-pz*pz)+.00031,pz))
                d.append(alpha)
            if k and rng.random()>.048:
                p=start+k*2
                f.append((p-2,p-1,p+1,p))
    # Rag fibres draw a fine parallel pair near the lower rim. Shorter
    # off-axis marks skip as grit rolls under the cloth.
    for a,r,length,tilt in ((211,.481,.224,-.15),(318,.468,.148,.22)):
        angle=radians(a)
        for i in range(5):
            rp=r+rng.uniform(-.005,.004)
            trail(rp*cos(angle),rp*sin(angle),angle+pi*.5+tilt+rng.uniform(-.02,.02),
                  length*rng.uniform(.38,1.08),rng.uniform(.00024,.00082),
                  1.09+rng.uniform(-.14,.1),rng.uniform(.033,.098),96)
    for a,r,n in ((209,.49,9),(340,.438,5),(148,.46,4),(30,.421,5),
                  (301,.492,5),(186,.387,3),(235,.52,5)):
        heading=radians(a)+pi*.5+rng.uniform(-.46,.46)
        for j in range(n):
            rad=r+rng.uniform(-.046,.04)
            theta=radians(a+rng.uniform(-8,8))
            trail(rad*cos(theta),rad*sin(theta),heading+rng.uniform(-.31,.43),
                  rng.uniform(.011,.048),rng.uniform(.00018,.00041),
                  rng.uniform(-.66,1.5),rng.uniform(.076,.267),21)
    return trace(col,'07_Dragged grit',v,f,d,mat)


def build():
    col = bpy.data.collections.new('GLASS')
    bpy.context.scene.collection.children.link(col)
    crown_window(col, coating('07_Silver rejection', crown=True))
    flat = coating('Side solar filter')
    new = coating('03_Cold spare',replacement=True)
    for i in range(SIDE_COUNT):
        side_window(col,i,new if i==NEW_FILTER else flat)
    mats = edge_finishes()
    edge_stack(col,None,mats)
    for i in range(SIDE_COUNT):
        edge_stack(col,i,mats)
    polish = polished_arris_material()
    for i in range(SIDE_COUNT):
        polished_arris(col,i,polish)
    inner=polished_arris_material('Heater glass',.121,.022,(.461,.96,.793,1.))
    polished_arris(col,HEATER_SIDE,inner,True)
    crown_bevel(col)
    rear_facet(col)
    heater(col)
    inspection(col)
    oil = scatter('Scratch pane residue',(.56,.61,.62),.265,.53,.25,True)
    fingerprints(col,oil)
    # The inner thumb marks and sill score are separated in depth
    # from a cleaning stroke on the outer debris filter.
    film = scatter('Filter scatter',(.45,.569,.634),.21,.49,.24,True)
    wipe(col,film)
    seat_bloom(col,film)
    coating_dust(col,film)
    cloth_tracks(col,film)
    grit = scatter('Scored glass',(.72,.78,.83),.14,.46,.33,True)
    hairline(col,grit)
    flecks(col,grit)
    impacts(col,grit)
