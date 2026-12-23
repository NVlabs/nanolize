"""E  |  The side hatch window seen from the cabin.

Use the factory path, straight through three weak reflectors. ECHO, behind
the lens, supplies both the primary and ghost in the RETURN_* directions.
Their parallax under roll comes solely from the real spacing, camera and
source animation. For a framing test reflect base.RETURN_SCREW or
base.RETURN_SLOT across interface i by setting virtual Y to
2 * base.PANE_Y[i] - source[1]. No maps are in screen coordinates.

Adjust FRESNEL and ROUGHNESS together for the returns. SCATTER_* control
light caught on the inner face. The sky remains on the original transparent
path. Contact uses two Non-Color data maps that build.py packs on save.

Near the keeper work in mm. u is arclength (positive towards three o'clock)
on a 105 mm radius, r is distance from the bore centre. The glass itself
carries the grooves and the irregular edges of old wiping strokes.
"""
from math import atan2, sin, cos, tau, exp, hypot, ceil
from random import Random
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

import assets
import base
import shared

RIM_SEGMENTS = 256
SEED = 10731
POLISH_STEP = .395                        # mm
GRAIN_STEP = .052
SEAL_STEP = .185
TURN_BEARING = atan2(base.TURN_POS[2], base.TURN_POS[0])
ARC_RADIUS = 105.
BORE = 1000. * base.CLEAR_R
# Effective AR coatings, cabin side out. Only the reflections get the
# different colours. The transmissive tint comes from the shared insert.
COATING = ('DBE0EB', 'C8DFFC', 'C2D1E9')
FRESNEL = tuple(a+b for a,b in zip(base.PANE_FRESNEL, (.037,.018,-.012)))
# The image in the middle pane should still resolve the gap between
# the lips of the screw slot. The last return softens into the first two.
ROUGHNESS = tuple(a*b for a,b in zip(base.PANE_ROUGH, (.69,.92,1.30)))

# (start u,r, end u,r, bow, half width, weight) in mm. Bow is measured
# perpendicular to the chord in developed coordinates, at halfway.
GRAZES = (
    (-28.9, 109.7,-14.9, 107.9, -1.03, .099, 1.),
    (-23.6, 104.7,-18.5, 104.1, -.34, .055, .56),
    (-14.6, 112.7, -6.1, 109.9, -.63, .084, .93),
    (  1.2,  97.8,  -.4, 107.4,  .80, .081, .81),
    (  5.9, 100.2, 17.2, 106.9, -.93, .085, .87),
    ( 13.4, 107.7, 15.4, 111.4, -.17, .088, .81),
)
# Companions follow a fraction of the parent stroke, with some splay.
# index, start, stop, offset, splay, width, weight
COMPANIONS = ((0, .13, .67,  .24, .41, .052, .63),
              (4, .08, .39, -.56, .28, .046, .44))
SNAGS = ((-21.9, 111.48, -19.8, 114.48, .36, .117, 1.),
         (-20.6, 112.75, -19.0, 114.63, .17, .089, .92))
OLD_WIPES = ((-29.,108., 8.,96.1, -2.86, .46, .213),
             (-16.,102.,21.,98.0, -3.76, .38, .24))
LIFTS = ((-19.4,106.9, -6.2,101.1, -.53, .74, .94),
         (-13.9,109.9, -2.7,105.9, -.28, .41, .96),
         ( -4.0,109.1,  4.2,107.3, -.25, 1.04, .89))
# Fraction of the direct beam scattered at unit coverage.
SCATTER_GRAZE, SCATTER_FILM, SCATTER_PRINT = .77, .278, .80
ETCH_MM = .0037
GROOVE_LUSTRE = .42
GROOVE_ROUGH = .445
GROOVE_ANISO = .86


def _ease(x):
    t = min(1., max(0., x))
    return t*t*(3.-2.*t)


def _radius(u, r):
    a = TURN_BEARING + u/ARC_RADIUS
    return r*cos(a), r*sin(a)


def _bearing(x, z):
    return ARC_RADIUS*(atan2(z,x)-TURN_BEARING), hypot(x,z)


def _chord(line):
    u,r,v,s,bow,w,weight = line
    d = hypot(v-u, s-r)
    return (u,r,(v-u)/d,(s-r)/d,d,bow,w,weight)


def _offset(a, bow, phase):
    return 4.*a*(1.-a)*bow + .017*sin(10.*a+phase) + .006*sin(25.*a+phase)


def _graze_paths():
    paths = [(_chord(line), i, 0.,1.,0.,0.) for i,line in enumerate(GRAZES+SNAGS)]
    for i, a, b, off, drift, width, amount in COMPANIONS:
        paths.append(((*paths[i][0][:6], width, amount), i,a,b,off,drift))
    # Finer grit trails break up sooner than the broad cuts.
    rng = Random(SEED+307)
    out = []
    for item,i,a,b,off,drift in paths:
        length = item[4]*(b-a)
        grain = [rng.uniform(-1.,1.) for j in range(2+ceil(length/.074))]
        load = [rng.uniform(-1.,1.) for j in range(2+ceil(length/.51))]
        out.append((item,i,a,b,off,drift,grain,load))
    return out


def _sample(field,t):
    pos = (len(field)-1)*t
    k = min(int(pos),len(field)-2)
    return field[k] + _ease(pos-k)*(field[k+1]-field[k])


def _graze_sites(paths):
    # Seven rows across each stroke. Insert them into the optical surface
    # so the clean shoulder, abraded flank and trough share real edges.
    for item,i,a,b,off,drift,grain,load in paths:
        u,r,du,dr,d,bow,width,w = item
        count = ceil((b-a)*d/GRAIN_STEP)
        for j in range(count+1):
            t = j/count
            f = a+t*(b-a)
            h = _offset(f,bow,i)+off+drift*t+.017*_sample(load,t)
            for edge in (-1.54,-.65,-.28,0.,.28,.65,1.54):
                v = h + width*edge
                yield _radius(u+du*d*f-dr*v, r+dr*d*f+du*v)


def _abrasion(u, r, paths):
    best = 0.
    direction = (0.,0.,0.)
    for item,i,a,b,off,drift,grit,pressure in paths:
        x,y,du,dr,d,bow,width,w = item
        f = ((u-x)*du + (r-y)*dr)/d
        if not a < f < b: continue
        t = (f-a)/(b-a)
        delta = (r-y)*du - (u-x)*dr - off - drift*t
        if abs(delta)>abs(bow)+.3: continue
        fine, drag = _sample(grit,t), _sample(pressure,t)
        delta -= _offset(f,bow,i)+.017*drag
        taper = _ease(t*(6.+3.*sin(2.*i)))*_ease((1.-t)*(5.8+1.9*cos(i)))
        load = max(.07, .79 + .15*sin(16.*t+2.7*i)+.32*drag+.31*fine)
        # A trapped grain skipped at these places in the sweep.
        if i==0:
            load *= 1.-.78*exp(-((t-.57)/.073)**2)
            load *= 1.-.66*exp(-((t-.24)/.039)**2)
            load *= 1.-.43*exp(-((t-.32)/.11)**2)
        if i==2: load *= 1.-.75*exp(-((t-.70)/.12)**2)
        if i==3:
            load *= 1.-.92*exp(-((t-.39)/.133)**2)
            load *= 1.-.33*_ease((f-.65)/.21)
        if i==4:
            load *= 1.-.83*exp(-((t-.37)/.06)**2)
            load *= 1.-.91*_ease((f-.45)/.41)
        # The ploughed flank is steeper on the leading side of the grit.
        flank = .81 if delta*du < 0. else 1.15
        shape = max(0., 1.-abs(delta)/(width*flank*(.18+.92*taper*load)))
        q = min(1.42, w*shape*load*taper)
        if q>best:
            best = q
            # Across the scratch, in the plane. Abrasion broadens the
            # reflected beam in this direction more than along it.
            tilt = (4.*bow*(1.-2.*f) + drift/(b-a))/d + .067*drag+.035*fine
            theta = TURN_BEARING+u/ARC_RADIUS
            p = du-dr*tilt
            s = (dr+du*tilt)*ARC_RADIUS/r
            direction = (p*cos(theta)+s*sin(theta),0.,p*sin(theta)-s*cos(theta))
    return best,direction


def _haze_line(u,r,line):
    x,y,dx,dy,d,bow,w,m = line
    t = ((u-x)*dx + (r-y)*dy)/d
    if t<=0 or t>=1: return 0.
    e = ((r-y)*dx-(u-x)*dy-_offset(t,bow,.2))/w
    return m*exp(-e*e)*_ease(5.*t)*_ease(3.4*(1.-t))


def _wipe_end(u):
    # Fold of cloth stopping shy of the rubber. Its shoulder was
    # compressed unevenly where the fingers applied the pressure.
    return (BORE-1.3 - .53*cos(.36*u) + .18*sin(.81*u+.43) +
            .098*sin(2.19*u) + .032*sin(5.4*u))


def _cloth_stop(u,r):
    if not -30.<u<12. or r<111.: return 0.
    edge = _wipe_end(u)
    width = .36+.14*cos(.87*u)
    pass1 = .77*exp(-((u+24.)/4.1)**2)
    pass2 = .79*exp(-((u+8.)/7.5)**2)
    pressure = (pass1+pass2)*(.8+.16*sin(1.4*u)+.12*cos(6.1*u))*_ease((u+30.)/4.)
    bead = exp(-((r-edge)/width)**2)
    unwiped = _ease((r-edge)/.89)
    return pressure*(1.56*bead+.59*unwiped)


def _wipe(u,r,arcs,lifts):
    # Residue banked along the trailing edge. The cloth never quite
    # reached the gasket. A few paths within the fan are wiped through.
    edge = 99.7 - .33*u + .008*u*u + .21*sin(.79*u)
    span = _ease((u+31.)/14.) * _ease((23.-u)/18.)
    band = max(0.,1.-abs((r-edge-5.6)/8.8))
    # The cloth doubles under the pad of the thumb. Two unequal folds
    # drag a little of the displaced film along their leading edges.
    shoulder = .85+.19*sin(.77*u)+.093*sin(2.43*u)
    film = span * (_ease(band)*.31 + shoulder*.36*exp(-((r-edge)/1.18)**2))
    roll = edge+3.4+.08*u+.81*cos(u*.24)
    film += span * .29*exp(-((r-roll)/.47)**2)*_ease((u+17.)/11.)
    film += .87*exp(-((u+2.4)/10.5)**2-((r-114.5)/3.8)**2)
    # A light second pass took away most of the middle of the old arc.
    # Lose the long uninterrupted streak but leave the two ends.
    remnant = (1.-.92*exp(-((u+8.2)/5.1)**2))*(.78+.17*cos(u*1.07)+.12*sin(u*2.2))
    film += _haze_line(u,r,arcs[0])*remnant + _haze_line(u,r,arcs[1])
    film *= 1.-.48*exp(-((u+8.)/3.4)**2-((r-103.)/7.5)**2)
    for cut in lifts: film *= 1.-_haze_line(u,r,cut)
    return film+_cloth_stop(u,r)


def _contact(u,r):
    # A single partial print, worked out at about .51 mm ridge spacing.
    a,b = u+15.8, r-113.68
    pressure = exp(-((a+.30*b)/5.55)**2 - ((b+1.73)/3.7)**2)
    # Oil left under the heel of the finger. Shear the tread where
    # the finger slid, break up the transfer where it lifted.
    lift = _ease((-b+.44*a)/5.)
    pressure *= (1.-.77*exp(-((a+.28*b-1.17)/.84)**2))
    # A fold took away some ridges in the last cloth pass.
    pressure *= 1.-.80*exp(-((b+.48*a+3.0+.12*sin(a*.9))/.55)**2)
    pressure *= .85+.15*cos(a*.64-b*.52)
    pressure *= .93+.07*sin(3.*a+1.5*b)
    a += .94*lift + .13*sin(.85*b)
    b += .18*lift - .05*a
    pu = .160+(.878*a+.479*b)/112.
    pv = .884+(.479*a-.878*b)/112.
    return pressure,pu,pv


def _skin_sites(paths):
    rng=Random(SEED)
    for i in range(ceil(59./POLISH_STEP)):
        for j in range(ceil(25./POLISH_STEP)):
            u = -32. + POLISH_STEP*(i+rng.uniform(-.35,.35))
            r = 91. + POLISH_STEP*(j+rng.uniform(-.35,.35))
            yield _radius(u,r)
    for j in range(ceil(43./SEAL_STEP)):
        u = -30.5 + (j + rng.uniform(-.15,.15))*SEAL_STEP
        for delta in (-.62,-.33,-.13,0.,.15,.36,.72):
            yield _radius(u,_wipe_end(u)+delta)
    yield from _graze_sites(paths)


def _flat_sites(i):
    # Fairly widely spaced knots for the large-scale polishing variation.
    rng = Random(SEED+i+1)
    if i==0:
        # Sample the two areas of softer polish on the same mesh.
        for x0,z0 in ((52.,-8.),(88.,-47.)):
            for j in range(14):
                for k in range(21):
                    x = x0+3.3*(j-6.5+rng.uniform(-.28,.28))
                    z = z0+3.3*(k-10+rng.uniform(-.28,.28))
                    if hypot(x,z) < 115.: yield (x,z)
    yield (0.,0.)
    for r in (16.,35.,52.,67.,80.,91.,101.,109.,115.):
        n = ceil(tau*r/(12. if r<91. else 6.))
        for j in range(n):
            a = tau*(j+rng.uniform(-.2,.2))/n
            yield (r*cos(a), r*sin(a))
    if i:
        # The lap runs out just under the seat on the two sealed panes.
        # Resolve the feathered edge separately from the metal traces.
        for j in range(RIM_SEGMENTS):
            a = tau*j/RIM_SEGMENTS
            for inset in (1.68,.62,.12):
                d = BORE - inset + .06*sin(11*a+i) + .04*cos(29*a-i)
                yield d*cos(a),d*sin(a)


def _lap(x,z,i):
    """Fraction of the protected edge left matte by final polishing."""
    r = hypot(x,z)
    if r < BORE-1.59 or r > BORE+.4:
        return 0.
    a = atan2(z,x)
    # Unequal pressure of the lap near the edge of its travel.
    p = .68+.18*sin(5*a+i)+.11*sin(14*a-2*i)+.06*cos(45*a+i)
    return (.18 if i == 1 else .39)*p*_ease((r-BORE+1.53)/1.36)


def _coat_grain(x,z,i):
    # Changes in the lap across the radius. Leave the centre clean.
    r = hypot(x,z)
    edge = _ease((r-77.)/38.)
    k = .0018*sin(.13*x+i)*cos(.086*z-2*i) + .004*edge
    if i==0:
        streak = .78 + .21*sin(.21*x+.095*z) + .16*cos(.28*z-.08*x)
        k += .032*exp(-((x-54.)/13.)**2-((z+8.)/38.)**2)*streak
        k += .014*exp(-((x-88.)/9.)**2-((z+47.)/20.)**2)*streak
    return k


def _field(points, paths):
    """Per vertex coverage, print UV, wipe UV and groove cross direction."""
    arcs, lifts = (list(map(_chord, lines)) for lines in (OLD_WIPES,LIFTS))
    for x,z in points:
        u,r = _bearing(x,z)
        if not (-33.<u<27. and .8*BORE<r<BORE+.5):
            yield (0.,0.,0.),(0.,0.,0.),(0.,0.,0.),(0.,0.,0.)
            continue
        mask = _ease((r-.80*BORE)/2.5)*_ease((BORE+.5-r)/.48)
        scar,across = _abrasion(u,r,paths)
        oil,pu,pv = _contact(u,r)
        film = _wipe(u,r,arcs,lifts)
        # One nonrepeating cloth track. Curve its grain with the hand.
        fu = .389+(r+.32*u-.009*u*u-104.)/106.
        fv = .55+u/107.
        yield (scar, mask*film, mask*oil), (pu,pv,0.),(fu,fv,0.),across


def _store(mesh,name,values,vector=True):
    attr = mesh.attributes.new('GLASS_'+name, 'FLOAT_VECTOR' if vector else 'FLOAT', 'POINT')
    if vector: attr.data.foreach_set('vector',[n for v in values for n in v])
    else: attr.data.foreach_set('value',values)


def _seat(ob, i, ground):
    """Retessellate the factory mesh in place, with one surface in the bore."""
    # Form the ground arris and tucked return within the rubber overlap.
    # No second optical face or additional transparent bounce in the bore.
    r = 1000.*base.PANE_R
    profile = ((r-.34,0.), (r-.12,.07), (r,.27),
               (r,.76), (r-.16,.93), (BORE+.4,.93))
    n = RIM_SEGMENTS
    y = base.PANE_Y[i]
    xy = [(profile[0][0]*cos(tau*j/n), profile[0][0]*sin(tau*j/n)) for j in range(n)]
    xy.extend(_flat_sites(i))
    if i == 0:
        paths = _graze_paths()
        xy.extend(_skin_sites(paths))
    pts, _, faces, mapping, _, _ = delaunay_2d_cdt(
        [Vector(p) for p in xy], [], [], 0, .001)
    ring = [0]*n
    for j, orig in enumerate(mapping):
        for k in orig:
            if k<n: ring[k]=j
    front = len(faces)
    offsets = [0.]*len(pts)
    if i == 0:
        wear, ridge, sweep, facing = zip(*_field(pts,paths))
        offsets = [w[0]*ETCH_MM for w in wear]
    vv = [(.001*x, y+.001*h, .001*z) for (x,z),h in zip(pts,offsets)]
    for rad,h in profile[1:]:
        next_ring = list(range(len(vv), len(vv)+n))
        vv.extend((.001*rad*cos(tau*j/n),y+.001*h,.001*rad*sin(tau*j/n)) for j in range(n))
        for j in range(n):
            faces.append((ring[j-1],next_ring[j-1],next_ring[j],ring[j]))
        ring = next_ring
    me = ob.data
    me.clear_geometry()
    me.from_pydata(vv, [], faces)
    me.materials.append(ground)
    for f in list(me.polygons)[front:]:
        f.material_index = 1
        f.use_smooth = True
    extra = len(vv)-len(pts)
    _store(me,'Polish',[_coat_grain(x,z,i) for x,z in pts]+[0.]*extra,False)
    if i == 0:
        for name, values in (('Contact',wear),('Print UV',ridge),('Wipe UV',sweep),
                             ('Across',facing)):
            _store(me,name,list(values)+[(0.,0.,0.)]*extra)
        touched = [any(w) for w in wear]
    else:
        lap = [_lap(x,z,i) for x,z in pts]
        _store(me,'Lap',lap+[0.]*extra,False)
        touched = [k>0. for k in lap]
    me.update()
    # All three corners must be clean before omitting the scatter branch.
    return [2 if any(touched[j] for j in tri) else 0 for tri in faces[:front]] + [1]*(len(faces)-front)


def _separate(root):
    """Detach from the common material before modifying the first pane."""
    panes = [next(o for o in root.children if o.name.endswith('.'+name))
             for name in base.PARTS['GLASS']]
    for ob in panes[1:]:
        ob.data.materials[0] = ob.data.materials[0].copy()
    return panes


def _node(nt, kind, name, x, y):
    n=nt.nodes.new('ShaderNode'+kind)
    n.name = n.label = 'GLASS_'+name
    n.location = (x,y)
    return n


def _attribute(nt,name,x,y):
    n = _node(nt,'Attribute',name,x,y)
    n.attribute_name = 'GLASS_'+name
    return n


def _math(nt,op,name,x,y,*values):
    n = _node(nt,'Math',name,x,y)
    n.operation = op
    for slot, v in enumerate(values):
        if isinstance(v,bpy.types.NodeSocket): nt.links.new(v,n.inputs[slot])
        else: n.inputs[slot].default_value=v
    return n.outputs[0]


def _texture(nt,set_name,name,x,y):
    # These are transfer/roughness maps. Keep independent image data
    # even if another module uses the same file for metal or rubber.
    im = bpy.data.images.load(assets.path(set_name,'opacity'),check_existing=False)
    im.name = 'GLASS_'+set_name
    im.colorspace_settings.name = 'Non-Color'
    uv = _attribute(nt,name+' UV',x-220,y)
    t = _node(nt,'TexImage',name,x,y)
    t.image = im
    t.extension = 'CLIP'
    nt.links.new(uv.outputs['Vector'],t.inputs['Vector'])
    return t.outputs['Color']


def _residue(nt,path,polish):
    """Add the perimeter scatter closures, return the roughness increment."""
    wear = _attribute(nt,'Contact',-2260,-290)
    split = _node(nt,'SeparateXYZ','Groove, film, oil',-2050,-300)
    nt.links.new(wear.outputs['Vector'],split.inputs[0])
    groove, veil, oil = split.outputs
    wipe = _texture(nt,'acg_surfaceimperfections003','Wipe',-1980,30)
    ridge = _texture(nt,'acg_fingerprints009','Print',-1980,-545)
    grain = _math(nt,'MULTIPLY_ADD','Cloth grain',-1620,30,wipe,4.9,.38)
    film = _math(nt,'MULTIPLY','Spent wipe',-1420,30,veil,grain)
    # Only the tops of ridges retain the fresh oil.
    tops = _math(nt,'MULTIPLY_ADD','Ridge relief',-1680,-530,ridge,2.01,-.231)
    tops.node.use_clamp = True
    mark = _math(nt,'MULTIPLY','Fading print',-1420,-530,oil,tops)
    f = _math(nt,'MULTIPLY','Haze',-1190,50,film,SCATTER_FILM)
    f = _math(nt,'MULTIPLY_ADD','Transfer',-985,30,mark,SCATTER_PRINT,f)
    f = _math(nt,'MINIMUM','Peak coverage',-765,-32,f,.72)
    cut = _math(nt,'MULTIPLY','Cut',-790,210,groove,SCATTER_GRAZE)
    # The intercepted fraction gets wide-angle reflection under raking
    # light. The main straight path and its Fresnel remain intact.
    broad = _node(nt,'BsdfDiffuse','Scatter',495,-25)
    broad.inputs['Color'].default_value=(.93,.93,.91,1.)
    broad.inputs['Roughness'].default_value=.17
    mix = _node(nt,'MixShader','Thin transfer',790,235)
    nt.links.new(path.outputs[0],mix.inputs[1])
    nt.links.new(broad.outputs[0],mix.inputs[2])
    nt.links.new(f,mix.inputs[0])
    # A raked hairline scatters more light across its width.
    tooth = _node(nt,'BsdfAnisotropic','Microfacets',475,-365)
    tooth.distribution = 'GGX'
    tooth.inputs['Roughness'].default_value = GROOVE_ROUGH
    tooth.inputs['Anisotropy'].default_value = GROOVE_ANISO
    tangent = _attribute(nt,'Across',240,-465)
    nt.links.new(tangent.outputs['Vector'],tooth.inputs['Tangent'])
    sheen = _node(nt,'MixShader','Walls of graze',790,-115)
    sheen.inputs[0].default_value = GROOVE_LUSTRE
    nt.links.new(broad.outputs[0],sheen.inputs[1])
    nt.links.new(tooth.outputs[0],sheen.inputs[2])
    end = _node(nt,'MixShader','Graze scatter',1020,165)
    nt.links.new(cut,end.inputs[0])
    nt.links.new(mix.outputs[0],end.inputs[1])
    nt.links.new(sheen.outputs[0],end.inputs[2])
    nt.links.new(end.outputs[0],nt.nodes['Material Output'].inputs[0])
    v = _math(nt,'MULTIPLY_ADD','Film matte',-1190,-250,film,.059,polish)
    v = _math(nt,'MULTIPLY_ADD','Oil matte',-960,-305,mark,.153,v)
    return _math(nt,'MULTIPLY_ADD','Groove matte',-735,-180,groove,.20,v)


def _coating(ob, i, slots):
    mat = ob.data.materials[0]
    mat.name = 'GLASS_Port.Fused silica %d' % (i+1)
    nt = mat.node_tree
    # The coating supplies F through the existing Fresnel node. Model
    # its shallow polished slopes with a compact Beckmann distribution.
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    p = _node(nt,'BsdfAnisotropic','Return',0,100)
    p.distribution = 'BECKMANN'
    p.inputs['Color'].default_value = shared._rgba(COATING[i])
    p.label = 'Reflection from interface %d' % (i+1)
    nt.nodes['Material Output'].location = (700,255)
    fresnel = next(n for n in nt.nodes if n.type=='FRESNEL')
    fresnel.inputs[0].default_value = FRESNEL[i]
    path = next(n for n in nt.nodes if n.type=='MIX_SHADER')
    path.location=(415,320)
    nt.links.new(p.outputs[0],path.inputs[2])
    v = _attribute(nt,'Polish',-630,-250).outputs['Fac']
    rough = _math(nt,'ADD','Clean polish',-390,-95,ROUGHNESS[i],v)
    nt.links.new(rough,p.inputs['Roughness'])
    mat.roughness = ROUGHNESS[i]
    mat.diffuse_color = shared._rgba(COATING[i])

    # Only the marginal triangles need maps or wide-angle scatter.
    # Identical Fresnel, polish and straight-through path at this seam.
    edge = mat.copy()
    edge.name = mat.name + ('.Handled' if i == 0 else '.Lapped')
    ob.data.materials.append(edge)
    ob.data.polygons.foreach_set('material_index',slots)
    nt = edge.node_tree
    path = nt.nodes[path.name]
    if i == 0:
        nt.nodes['Material Output'].location = (1290,255)
        polish = nt.nodes['GLASS_Polish']
        polish.location = (-1490,-250)
        v = _residue(nt,path,polish.outputs['Fac'])
        nt.links.new(v,nt.nodes['GLASS_Clean polish'].inputs[1])
    else:
        # Weak diffuse scatter at the very edge. Same depth and a single
        # crossing, including where the light touches the final seal.
        shoulder = _attribute(nt,'Lap',220,-148)
        frost = _node(nt,'BsdfDiffuse','Lap scatter',454,-61)
        frost.inputs['Color'].default_value = (.85,.89,.91,1.)
        frost.inputs['Roughness'].default_value = .27
        margin = _node(nt,'MixShader','Runout',685,230)
        nt.links.new(shoulder.outputs['Fac'],margin.inputs[0])
        nt.links.new(path.outputs[0],margin.inputs[1])
        nt.links.new(frost.outputs[0],margin.inputs[2])
        nt.links.new(margin.outputs[0],nt.nodes['Material Output'].inputs[0])
        nt.nodes['Material Output'].location = (950,255)


def build():
    col = base.group('GLASS')
    root = base.insert('GLASS',col)
    panes = _separate(root)
    ground = shared._Kit('GLASS_Port').mat('Ground bevel','334242',.14,.39)
    for i,ob in enumerate(panes):
        slots = _seat(ob,i,ground)
        _coating(ob,i,slots)
