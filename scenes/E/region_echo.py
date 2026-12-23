"""The back of the cabin, seen in the open area of the hatch glass.

The light stays behind a shade. Its irradiance pattern traverses the actual
metal and diffuser with the thermal roll. No geometry moves. All the images,
including the weaker copies, are made by the glass at its own depths.

Adjust SLOT_GAIN and SCREW_GAIN for changed coatings or exposure. CATCH sets
the phase of the sweep. RAKES sets the louvre's entry phase at each return.
SPREAD and POLISH_AXIS set the angle of acceptance of the turned head.
"""
from math import sin, cos, pi, exp, hypot, sqrt
import bpy
from mathutils import Vector, Euler
import base
import shared

# Working dimensions in mm below. Datum along the louvre is local Z.
MM = .001
SLIT = base.RETURN_SLOT
SCREW = base.RETURN_SCREW
ROT = (0., base.RETURN_ANGLE, 0.)
CATCH = 89
THROW = .85                         # effective projection length, metres
SLOT_GAIN = 2.68
SCREW_GAIN = 3.23
LAMP = (1., .465, .182)
STEEL = (1., .69, .41)
N_ARC = 88
N_SHANK = 32
N_SIDE, N_END, N_CORNER, N_RADIAL = 96, 18, 6, 13
# The worked screw flat is pitched to return the lamp towards the port.
# This axis belongs to the fastener, so only a limited set of angles see it.
POLISH_AXIS = (-.1435, .98918, .0305)
SPREAD = .034
# Effective distance in mm to the reflected edge of the shade. The two
# sightlines across a 31 mm pane gap differ by about 7 milliradians.
POLISH_THROW = 158.
# With the head tipped towards the first pane the near-side ray at the
# crown has x ~= -.160. The companion sees past the shade a little sooner.
POLISH_SIGHT_X = -.160

# Entry phases for the louvre, in frames along the same slow roll.
# Keep a single phase across each f36 cut. The first row owns the mesh.
RAKES = ((70, ('E24',)),          # leave the catch in the dark
         (35, ('E23','E8')),      # lose the light in the rim
         (104, ('M88','M13')),    # fall away through the eclipse
         (0, ('M45','M98')))      # reveal the lip during the focus pull
N_LONG = 104
N_ACROSS = 18
N_FACE = 31
N_TONGUE = 28
WIPES = ((-2.5, 19., 5.4), (2.2, -13., 7.))
# Two transverse blade tracks, just outboard of the countersink. One is
# dragged up over the shoulder. The second stops on the flat.
SCUFFS = ((4.92, -3.41, 1.75, .38, .41), (5.86, -5.92, 1.29, .31, .54))


def projected_x(x,z):
    """Local surface offsets to the X coordinate swept by the shade, in mm."""
    return x*cos(base.RETURN_ANGLE)+z*sin(base.RETURN_ANGLE)


def response(dim, hot=0., centre=0., width=4., hue=LAMP, depth=0.):
    """Base and peak radiance. The third vector sets the footprint in mm.

    'depth' is the effective distance to the shade edge. A change of view
    moves the reflection on steel further than the opening on the diffuser.
    """
    return (tuple(c*dim for c in hue), tuple(c*hot for c in hue),
            (centre, 1./width, depth))


def material(name, gain, metal=False):
    """One travelling penumbra, shaped by the finish of each surface."""
    m = bpy.data.materials.new('ECHO_EMIT_'+name)
    m.use_nodes = True
    m.cycles.emission_sampling = 'NONE'
    tree = m.node_tree
    tree.nodes.clear()
    link = tree.links.new
    def node(kind, x, y, label):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = n.label = label
        n.location = (x,y)
        return n
    def attribute(label,x,y):
        n = node('Attribute',x,y,label)
        n.attribute_name = 'ECHO_'+label
        return n.outputs['Vector']
    def calc(op,a,b,x,y):
        n = node('Math',x,y,op)
        n.operation = op
        link(a,n.inputs[0])
        if b is not None:
            if isinstance(b,(int,float)):
                n.inputs[1].default_value = b
            else:
                link(b,n.inputs[1])
        return n.outputs[0]

    value = node('Value',-1300,300,'Roll displacement (mm)').outputs[0]
    for f in (0,36,72,CATCH,124,160,217):
        # Project the rotating bore normal onto X. Sample past both ends.
        value.default_value = THROW/MM * (base.roll(f,CATCH) @ Vector((0,1,0))).x
        value.keyframe_insert('default_value', frame=f)
    base.interp(tree, (value.path_from_id('default_value'),))
    tree.animation_data.action.name = 'ECHO_Roll.'+name
    xy = node('SeparateXYZ',-1270,40,'Footprint')
    link(attribute('Lobe',-1510,40), xy.inputs[0])
    d = calc('SUBTRACT',value,xy.outputs[0],-1070,290)
    # The viewing direction through each actual pane differs slightly.
    # On a metal flat the reflected image falls off away from the polish axis.
    # In the slot the depth of the shade shifts the exposed strip of diffuser.
    geom = node('NewGeometry',-1650,-300,'Towards glass')
    if metal:
        angle = node('VectorMath',-1380,-300,'Normal alignment')
        angle.operation = 'DISTANCE'
        angle.inputs[1].default_value = POLISH_AXIS
        link(geom.outputs['Incoming'],angle.inputs[0])
        scale = calc('DIVIDE',angle.outputs['Value'],SPREAD,-1160,-230)
        sq = calc('MULTIPLY',scale,scale,-960,-230)
        falloff = calc('EXPONENT',calc('MULTIPLY',sq,-1.,-760,-230),None,-560,-230)
        angular = calc('ADD',calc('MULTIPLY',falloff,.89,-360,-230),.11,-160,-230)
        # As the stroke moves right a shallower sightline catches its
        # leading edge a little earlier. No time offset on the images.
        ray = node('SeparateXYZ',-1410,-620,'Across polish')
        link(geom.outputs['Incoming'],ray.inputs[0])
        delta = calc('SUBTRACT',ray.outputs[0],POLISH_SIGHT_X,-1180,-574)
        shift = calc('MULTIPLY',delta,xy.outputs[2],-990,-574)
        # Only the polished centre resolves the moving edge. In the tails
        # of the lobe the broad wash across the housing takes over.
        polished = calc('MULTIPLY',falloff,falloff,-760,-589)
        travel = calc('MULTIPLY',shift,polished,-546,-589)
        d = calc('ADD',d,travel,-873,290)
    else:
        angle = node('VectorMath',-1380,-300,'View across louvre')
        angle.operation = 'DOT_PRODUCT'
        angle.inputs[1].default_value = (-.85749,0.,.51450)
        link(geom.outputs['Incoming'],angle.inputs[0])
        view = calc('SUBTRACT',angle.outputs['Value'],.15,-1160,-230)
        shift = calc('MULTIPLY',view,xy.outputs[2],-965,-200)
        phase = node('Attribute',-1080,635,'Entry offset (mm)')
        phase.attribute_type = 'OBJECT'
        phase.attribute_name = 'ECHO_phase_mm'
        shift = calc('SUBTRACT',shift,phase.outputs['Fac'],-857,45)
        d = calc('SUBTRACT',d,shift,-870,290)
    a = calc('MULTIPLY',d,xy.outputs[1],-670,290)
    square = calc('MULTIPLY',a,a,-470,290)
    k = calc('EXPONENT',calc('MULTIPLY',square,-1.,-270,290),None,-70,290)
    if metal:
        k = calc('MULTIPLY',k,angular,135,240)
    paths = node('LightPath',90,-289,'Glossy returns only')
    clean = calc('LESS_THAN',paths.outputs['Diffuse Depth'],.5,310,-239)
    glossy = calc('MULTIPLY',paths.outputs['Is Glossy Ray'],clean,505,-112)
    rake = node('VectorMath',370,410,'Light through shade')
    rake.operation = 'SCALE'
    link(attribute('Rake',75,763), rake.inputs[0])
    link(k, rake.inputs['Scale'])
    total = node('VectorMath',600,585,'Return')
    total.operation = 'ADD'
    link(rake.outputs[0],total.inputs[0])
    link(attribute('Spill',366,795),total.inputs[1])
    gated = node('VectorMath',815,535,'No diffuse contribution')
    gated.operation = 'SCALE'
    link(total.outputs[0],gated.inputs[0])
    link(glossy,gated.inputs['Scale'])
    emit = node('Emission',1030,535,'Reflected radiance')
    link(gated.outputs[0],emit.inputs[0])
    emit.inputs[1].default_value = gain
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    out.location = (1240,535)
    link(emit.outputs[0],out.inputs['Surface'])
    return m


def surface(kit,name,verts,faces,mat,values,loc=SLIT,rot=ROT,bevel=0):
    """Keep control of the machined profile and its optical properties together."""
    ob = kit.mesh(name,[(x*MM,y*MM,z*MM) for x,y,z in verts],
                  faces,mat,None,bevel=bevel*MM)
    ob.location = loc
    ob.rotation_euler = rot
    if values:
        for j, attr in enumerate(('Spill','Rake','Lobe')):
            data = ob.data.attributes.new('ECHO_'+attr,'FLOAT_VECTOR','POINT')
            data.data.foreach_set('vector',[c for v in values for c in v[j]])
    return ob


def rail(kit,name,mat,section,ends,finish,steps=N_LONG,loc=SLIT):
    """Sweep a closed, possibly warped section in local Z."""
    verts, faces, values = [], [], []
    for i in range(steps+1):
        z = ends[0]+(ends[1]-ends[0])*i/steps
        ring = section(z)
        n = len(ring)
        for j,(x,y) in enumerate(ring):
            verts.append((x,y,z))
            values.append(finish(x,y,z,j))
            if i:
                a = len(verts)-1
                b = i*n+(j+1)%n
                faces.append((a-n,b-n,b,a))
    faces += [tuple(reversed(range(n))),tuple(range(steps*n,(steps+1)*n))]
    return phased(surface(kit,name,verts,faces,mat,values,loc=loc),kit)


def phased(master,kit):
    # The lead's selector keeps just one light phase per setup. All
    # returns use the very same mesh, transform and shader. No pair of
    # these linked instances is ever visible together.
    for index,(delta,epochs) in enumerate(RAKES):
        ob = master
        if index:
            ob = master.copy()
            ob.name = master.name+'.'+epochs[0]
            kit.collection.objects.link(ob)
        ob['ECHO_phase_mm'] = THROW/MM*(base.roll(CATCH+delta,CATCH) @ Vector((0,1,0))).x
        base.epochs(ob,*epochs)
    return master


def housing(kit):
    metal = kit.mat('Baked carbon',shared.CARBON,.23,.53,noise=325,bump=.000018)
    trap = kit.mat('Blackened recess','19191B',.09,.79)
    def box(name, centre, size, mat, r):
        origin = Vector(SLIT)+Euler(ROT).to_matrix()@(Vector(centre)*MM)
        return kit.box(name,origin,Vector(size)*MM,mat,None,ROT,r*MM)
    box('Cowl',(-9,-19,-3),(88,24,106),metal,1.7)
    box('Deep well',(0,-4.28,0),(39,6.68,92),trap,.68)
    box('Return fold',(-22,-2.8,-2),(9.8,8.8,94),metal,.73)
    box('Upper shade',(0,3,41.2),(23,11,5.8),metal,.59)
    box('Lower shade',(0,1,-41.),(22,9,5.2),metal,.71)
    return metal


def tongue(kit,mat):
    """Fold in the sheet at the screen clip. The blade only covers part of the opening."""
    def section(z):
        t = (z-6.1)/2.82
        x = 1.11-1.34*t-1.33*t**6
        y = 4.-.63*t
        # A rolled tip. The top of the fold lifts where the clip pinches it.
        curl = .63*exp(-((t-.72)/.23)**2)
        return [(-7,y-.81),(x-.48,y-.72),(x-.09,y-.53),(x,y),
                (x-.18,y+.48),(x-.48,y+.69),(x-1.11,y+.81),
                (x-2.43,y+.9+curl),(-4.,y+.9+.7*curl),(-7,y+.88)]
    def finish(x,y,z,j):
        roll = (.011,.072,.3,.66,.57,.41,.15,.08,.028,.009)[j]
        edge = exp(-((z-8.01-.12*x)/.61)**2-((x+1.3)/2.8)**2)
        k = roll*(.71+.27*sin(.97*z-.42*x))+edge*1.3
        hue = (1.,.55+.1*edge,.232+.18*edge)
        return response(.073*k,k,-3.38-.46*z+.45*x,4.35,hue,depth=18.)
    rail(kit,'Rolled tongue',mat,section,(3.32,8.88),finish,N_TONGUE)


def spring(kit,mat):
    """One formed spring joins the retaining tongue to the return fold.

    Follow the stamping from its foot, over the deep cheek and down into
    the mouth. The rolled edge, set out from the lip, catches a fine
    transverse return. Leave most of the face in the shadow of the hood.
    """
    # x, y, local brightness of the folded edge. All dimensions are mm.
    stations = [(-26.35,1.58,.02),(-26.08,1.92,.25),(-25.84,2.05,.44),
                (-24.1,2.14,.6),(-22.9,2.23,.74),(-22.0,2.57,.85),
                (-21.24,3.15,1.2),(-20.74,3.92,1.13),(-20.05,5.38,.78),
                (-19.11,7.78,.53),(-18.36,9.67,.7),(-17.79,10.64,1.),
                (-17.08,11.46,1.87),(-16.31,11.82,1.52),(-15.27,11.98,1.14),
                (-14.,12.05,.8),(-12.2,12.16,.29),(-10.55,12.23,.39),
                (-9.,12.15,.7),(-7.25,12.04,.67),(-5.33,11.96,.78),
                (-4.47,11.85,1.09),(-3.76,11.52,1.37),(-3.19,10.91,1.8),
                (-2.92,10.13,1.3),(-2.73,8.57,.83),(-2.64,6.39,.47),
                (-2.67,4.71,.13)]
    # Rolled-over sheared edge, stock .75 thick, burnish on lower radius.
    cross = [(-2.35,-.25,.05),(-2.38,.09,.45),(-2.31,.29,1.05),
             (-2.09,.39,1.15),(-1.64,.4,.39),(-1.18,.4,.12),
             (.23,.4,.057),(1.81,.4,.12),(2.17,.36,.34),
             (2.32,.15,.21),(2.34,-.24,.04),(2.19,-.35,.01),
             (-2.14,-.35,.01)]
    verts, faces, values = [], [], []
    n = len(cross)
    for i,(x,y,polish) in enumerate(stations):
        a,b,_ = stations[max(i-1,0)]
        c,d,_ = stations[min(i+1,len(stations)-1)]
        l = hypot(c-a,d-b)
        nx,ny = (b-d)/l,(c-a)/l
        for j,(w,t,k) in enumerate(cross):
            u,v = x+t*nx,y+t*ny
            z = 6.23+.047*(x+3.)+.33*sin(.32*x)+w
            verts.append((u,v,z))
            if i:
                p,q = i*n+j,i*n+(j+1)%n
                faces.append((p-n,q-n,q,p))
            # The bend looks towards the bulb. The face of the hood
            # cuts a wedge of shadow back across the straight section.
            bow = exp(-((x+16.6)/2.9)**2)
            glint = k*polish*(.92+.18*sin(.47*x+.29*z))
            shadow = exp(-((x+9.6-.63*w)/4.2)**4)
            glint *= (1.-.89*shadow)*(.78+.43*bow)
            shade = .134+.098*bow
            hue = (1.,.63+.123*bow,.343+.15*bow)
            centre = .39*(u+8.)-.24*(z-4.)-1.55
            values.append(response(glint*shade,glint*1.48,centre,4.4-1.68*bow,hue,31.))
    last = len(verts)-n
    faces.extend([tuple(range(n))[::-1],tuple(range(last,last+n))])
    phased(surface(kit,'Retaining spring',verts,faces,mat,values),kit)


def diffuser(kit,mat):
    """Only the narrow face of the screened frosted insert is exposed."""
    w,d,h = (v/MM for v in base.RETURN_SIZE)
    def section(z):
        return [(-w*.5,-d*.5),(w*.5,-d*.5)]+[
             (w*(.5-j/N_ACROSS),d*.5) for j in range(N_ACROSS+1)]
    def finish(x,y,z,j):
        # Two local traces in the bloom at the lip, away from the clean end.
        wipe = sum(exp(-((z-zw)/s)**2-((x-xw-.1*(z-zw))/2.8)**2)
                   for xw,zw,s in WIPES)
        envelope = exp(-((z+1)/33.)**4-(x/5.3)**2)*(1.-.68*wipe)
        line = exp(-((x-.85+.057*z)/.89)**2)
        taper = exp(-((z-6.-.73*x)/5.04)**2)
        strength = envelope*(.095+1.17*line)*(.97-.86*taper)
        strength *= .97+.07*sin(.61*z+.23*x)+.025*sin(2.62*x-.27*z)
        return response(.08*strength,1.1*strength,projected_x(x,z)-2.49,4.28,depth=24.)
    rail(kit,'Screened slit',mat,section,(-h/2,h/2),finish)


def lips(kit,mat):
    for side in (-1,1):
        def section(z):
            # The deep fold sets slightly at the exit.
            warp = .83*exp(-((z+28)/9.)**2)
            x = side*(3.62+.018*z-.4*warp)+.016*z
            y = (7.6 if side>0 else 11.1)+warp
            p = [(0,-7.12),(12,-7.12),(12,y-.9),(11,y-.25),(6,y),
                 (2.,y),(.78,y-.1),(.23,y-.44),(0,y-1)]
            return [(x+side*a,b) for a,b in (p if side>0 else p[::-1])]
        def finish(x,y,z,j):
            edge = j if side>0 else 8-j
            strength = (.008,.002,.009,.021,.047,.139,1.1,.91,.115)[edge]
            k = exp(-((z+5.)/32.)**4)*(.26 if side<0 else 1.)
            k *= .94+.05*sin(.4*z)+.09*sin(.08*z+side)
            # A few mm of the rolled edge peep past the screen. Let the
            # bright line die into the broader matte face on either side.
            pinch = exp(-((z-10.2)/6.4)**2) if side<0 else exp(-((z+.8)/10.4)**2)
            roll = (.0,.0,.0,.036,.145,.53,1.,.83,.09)[edge]
            gleam = pinch*roll
            value = k*strength+gleam*(.46 if side<0 else .47)
            # A rubbed high spot on the convex radius above the clip.
            # Just the crown shows bright bare metal. The break at the
            # root of the clip keeps it distinct from the warm diffuser.
            bare = crown = flat = 0.
            if side>0:
                crown = (0.,0.,0.,0.,0.,.10,1.,.93,.24)[edge]/(1.+exp((9.-z)/1.9))
                rub = exp(-((z-21.)/14.9)**2)*(1.-.89*exp(-((z-10.5)/3.05)**2))
                rub *= 1.-.85*exp(-((z-23.2)/2.25)**2)
                bare = rub*crown
                value += 2.18*bare
                # The deep end has taken a slight set. A flat on the
                # outward bend clears the edge of the mask after the clip.
                bend = exp(-((z+22.6)/9.65)**2)
                island = 1.-.92*exp(-((z+20.35)/2.43)**2)
                flat = (0.,0.,0.,0.,.05,.34,1.,.91,.15)[edge]*bend
                value += 1.04*flat*island
                value *= 1.-.78*exp(-((z-5.76)/3.4)**2)
                value *= 1.-.67/(1.+exp((z+29.7)/1.25))
            hue = (1.,.52+.145*gleam+.231*bare,.204+.173*gleam+.294*bare)
            # The burnished section next to the opening reflects through
            # a smaller angle than the matte fold.
            polish = pinch if side>0 else 0.
            # The polished exit resolves the far edge of the mask. The
            # change of sightline across the panes moves this streak by
            # a fraction of its own width relative to the diffuse wash.
            centre = projected_x(x,z)-1.24-1.02*polish-5.45*crown-3.48*flat
            width = 5.15-1.9*polish-2.15*crown-1.98*flat
            return response(.024*value,value,centre,width,hue,depth=14.+71.*flat)
        rail(kit,'Short lip' if side>0 else 'Deep lip',mat,section,(-41,41),finish)


def enamel(kit,mat):
    def section(z):
        x = 18.+.008*z
        wear = .164*exp(-abs((z+15.6)/1.54))*(1.+.23*sin(3.*z))
        return [(x,-7.1),(x+12.,-7.1),(x+12.,3.),(x+9.,3.7),
                (x+4.,3.72),(x+1.9,3.68),(x+.6+wear,3.55-wear),(x,2.66)]
    def finish(x,y,z,j):
        chip = exp(-abs((z+16.)/1.8))
        k = (.0,.0,.001,.009,.028,.22,.73,.33)[j]
        # Darken where the shade folds across the enamel. Let only short
        # pieces of the rolled edge take a return at once.
        k *= exp(-((z+3.)/25.)**2)*(1.+.09*sin(.26*z+.22*x))
        k *= .9-.57*exp(-((z+6.8+.27*(x-19.))/4.92)**2)
        metal = chip if j in (5,6) else 0.
        k *= 1.+1.67*metal
        hue = (1.,.592+.13*metal,.326+.14*metal)
        return response(.157*k,.88*k,projected_x(-1.,z),5.75,hue)
    rail(kit,'Enamel roll',mat,section,(-49.,46.),finish)


def strap_outline():
    """Round the corners before folding over the outer edge.

    Wind counterclockwise in XZ. Pack more samples towards the tool marks
    beside the seat. Each sample carries the outward normal for the rollover.
    """
    u,v,r = 9.28,44.,2.32
    for side in (1.,-1.):
        for j in range(N_SIDE):
            t = 2.*j/N_SIDE-1.
            yield (side*u,side*t*(14.+(v-r-14.)*t*t),side,0.)
        for j in range(N_CORNER):
            a = pi*.5*j/N_CORNER
            yield (side*(u-r+r*cos(a)), side*(v-r+r*sin(a)),side*cos(a),side*sin(a))
        for j in range(N_END):
            yield (side*(u-r)*(1.-2.*j/N_END), side*v,0.,side)
        for j in range(N_CORNER):
            a = pi*.5*j/N_CORNER
            yield (-side*(u-r+r*sin(a)), side*(v-r+r*cos(a)),-side*sin(a),side*cos(a))


def blade_tracks(x,z):
    if x < 2. or z > 0. or z < -10.: return 0.
    return sum(exp(-((x-u)/l)**2-((z-v-slope*(x-u))/w)**2)
               for u,v,l,w,slope in SCUFFS)


def strip_radiance(x,z,band=0.):
    # Dull towards the top. The long edge is rubbed bright on the lamp side.
    dull = 1.-.54/(1.+exp(-(z-6.)/5.5))
    # A rubbed high point on the fold and the heel of the shadow of the
    # clip just beyond it. The edge crosses the beam before the flat.
    burnish = exp(-((z-3.1)/7.8)**2)*(1.-.76*exp(-((z-.55)/1.58)**2))
    rim = band*(.71+.57*x/9.28)*(.64+2.82*burnish)
    k = .085+.13*exp(-((x-6.8)/3.8)**2)+rim
    k *= exp(-((z+4.)/21.)**2)*dull*(1.+.10*sin(.45*z+.61*x))
    k *= 1.-.78*exp(-((z-8.9+.28*x)/1.85)**2)
    burr = blade_tracks(x,z)
    k *= 1.-.51*blade_tracks(x,z+.54)
    hue = (1.,.643+.10*band+.073*burr,.362+.15*band+.14*burr)
    return response(k*.087,k+2.19*burr,.15*x-.15*z-1.86*band-.69*burr,
                    3.96-1.49*band-1.97*burr,hue)


def seat_radiance(x,z,k):
    r = hypot(x,z)
    # The rolled lip faces the bulb on just a short arc of its turn.
    toward = max(0.,(.88*x+.475*z)/r)
    # The recess sees a weak return on the opposite wall as well.
    far_wall = max(0.,(-.82*x-.572*z)/r)
    # The turned ridge flashes on the bulb side, then catches a much
    # shorter segment of the opposite wall. Keep the bore itself black.
    shoulder = exp(-((r-4.085)/.32)**2)
    k *= (.12+1.16*toward**4+.43*far_wall**4)
    k *= 1.+shoulder*(1.48*toward**3+.97*far_wall**4)
    k *= .95+.06*sin(14.*r)+.08*sin(.76*x-1.4*z)
    k += 2.19*blade_tracks(x,z)
    arc = response(k*.025,k,.273*x-.08*z-.29,2.36-.81*shoulder,
                   STEEL,depth=POLISH_THROW*.32)
    if r < 4.55:
        return arc
    # Feather into the finish of the strip on the outer millimetre.
    t = min(1.,(r-4.55)/.98)
    return tuple(tuple(c+(d-c)*t for c,d in zip(a,b)) for a,b in
                 zip(arc,strip_radiance(x,z)))


def strap(kit,mat):
    """Turn a countersink through the strip. Continuous around the shoulder."""
    verts, faces, values = [], [], []
    outline = list(strap_outline())
    n = len(outline)
    # Turned section, radius / height / local sheen. The head seats below
    # the front surface. A straight bore below receives the fastener shank.
    lathe = [(1.69,-11.28,0.),(1.69,-1.08,.008),(1.84,-1.02,.019),
             (2.78,-1.02,.009),(2.91,-.87,.014),(3.11,-.61,.035),
             (3.31,-.27,.155),(3.49,.19,.55),(3.64,.365,1.45),
             (3.85,.452,1.82),(4.12,.47,1.66),(4.39,.45,.83),
             (4.5,.44,.41),(4.66,.46,.25),(4.83,.47,.16),
             (5.02,.47,.105),(5.29,.47,.082),(5.53,.47,.066)]
    # Offset from outline, height and return of the folded edge.
    fold = [(1.,.47,.02),(.62,.43,.36),(.32,.34,.68),(.124,.16,.74),
            (.047,-.07,.36),(0.,-.35,.09),(0.,-10.7,.002),
            (.19,-11.1,0.),(.47,-11.28,0.)]
    for x,z,nx,nz in outline:
        dx,dz = x/hypot(x,z),z/hypot(x,z)
        for r,h,k in lathe:
            verts.append((r*dx,h,r*dz))
            values.append(seat_radiance(r*dx,r*dz,k))
        u,v = lathe[-1][0]*dx,lathe[-1][0]*dz
        for i in range(1,N_RADIAL):
            t = i/N_RADIAL
            a,b = u+(x-nx-u)*t,v+(z-nz-v)*t
            verts.append((a,.47,b))
            values.append(strip_radiance(a,b))
        for d,h,k in fold:
            a,b = x-nx*d,z-nz*d
            verts.append((a,h,b))
            values.append(strip_radiance(a,b,k))
    m = len(verts)//n
    for i in range(n):
        a,b = i*m,((i+1)%n)*m
        for j in range(m):
            q = (j+1)%m
            faces.append((a+j,b+j,b+q,a+q))
    surface(kit,'Counterbored mount',verts,faces,mat,values,SCREW)


def screw(kit,mat,metal):
    """Two genuine circular segments, with a slightly offset screwdriver kerf."""
    rad = base.GLINT_D/(2*MM)
    angle = (0.,.51,0.)
    kit.cyl('Slot floor',Vector(SCREW)+Vector((0,-.822*MM,0)),rad*MM,.44*MM,
            metal,None,(pi/2,0,0),N_ARC,.035*MM)
    kit.cyl('Shank',Vector(SCREW)+Vector((0,-6.12*MM,0)),1.62*MM,10.7*MM,
            metal,None,(pi/2,0,0),N_SHANK,.1*MM)
    for side in (1,-1):
        verts, faces, values = [], [], []
        for i in range(N_FACE+1):
            # Stop just short of the pole. The end is closed by its own facet.
            d = .61+side*.075
            z0 = side*(d+(rad-d)*sin(1.56*i/N_FACE))
            r = sqrt(max(0.,rad*rad-z0*z0))
            n = N_FACE*2+1
            for j in range(n):
                x = (j/N_FACE-1)*r
                bite = exp(-((x-1.24)/.63)**2-((abs(z0)-d)/.33)**2)
                z = z0+side*.079*bite
                rho = hypot(x,z)
                if rho > rad:
                    x,z,rho = x*rad/rho,z*rad/rho,rad
                edge = max(0.,(rho-rad+.48)/.48)
                kerf = exp(-((abs(z0)-d)/.168)**2)
                y = -.08*(rho/rad)**2-.31*edge**2-.095*kerf-.054*bite
                verts.append((x,y,z))
                # A highlight on the outside turn, interrupted by the two
                # dark, rounded edges where a blade drove the screw home.
                heel = 1.-exp(-((abs(z0)-d)/.48)**2)
                turn = exp(-((rho-rad+.26)/.358)**2)
                nick = exp(-((x-1.32)/.63)**2)*kerf
                if side > 0:
                    crescent = turn*exp(-((x-.22)/2.88)**2)
                    k = (.19+16.5*crescent)*heel+1.76*nick
                    hue = (1.,.71+.1*crescent,.422+.174*crescent)
                    stroke = .354*x-.17*z+.189
                    width = .944
                else:
                    lower = turn*exp(-((x+.72)/1.94)**2)
                    k = (.118+.18*edge+2.59*lower)*heel+.64*nick
                    hue = (1.,.636,.357)
                    stroke = .46*x-.11*z-.10
                    width = 1.33
                k *= 1.+.11*sin(rho*19.+.13*x)+.055*sin(4.*x+1.47*z)
                values.append(response(.034,k,stroke,width,hue,depth=POLISH_THROW))
                if i*j:
                    a = len(verts)-1
                    f = (a-n-1,a-1,a,a-n)
                    faces.append(f if side>0 else f[::-1])
        # Four side walls terminating below the floor of the slot.
        border = (list(range(n))+[i*n+n-1 for i in range(1,N_FACE+1)]+
                  list(range(n*N_FACE+n-2,n*N_FACE-1,-1))+
                  [i*n for i in range(N_FACE-1,0,-1)])
        if side < 0:
            border.reverse()
        start = len(verts)
        for j,a in enumerate(border):
            x,y,z = verts[a]
            verts.append((x,-.72,z))
            values.append(response(.004,.012,0.,2.))
            q = (j+1)%len(border)
            faces.append((a,border[q],start+q,start+j))
        faces.append(tuple(range(start,len(verts))))
        ob = surface(kit,'Flat',verts,faces,mat,values,SCREW,angle)
        if side>0:
            ob.name = 'ECHO_Screw'


def build():
    col = base.group('ECHO')
    shade = shared._Kit('ECHO_Housing')
    head = shared._Kit('ECHO_Screw')
    shade.collection = head.collection = col
    warm = material('Slit',SLOT_GAIN)
    bright = material('Screw',SCREW_GAIN,metal=True)
    metal = housing(shade)
    diffuser(shade,warm)
    tongue(shade,warm)
    spring(shade,warm)
    lips(shade,warm)
    enamel(shade,warm)
    strap(shade,bright)
    screw(head,bright,metal)
    for ob in col.objects:
        # This assembly only supplies reflections. No lamp or shadow paths.
        ob.visible_camera = ob.visible_diffuse = ob.visible_shadow = False
        ob.visible_transmission = ob.visible_volume_scatter = False
        ob.visible_glossy = True
    # Resolve the linked rails' world transforms before setup_shot hides
    # the phases belonging to other attitudes.
    bpy.context.view_layer.update()
