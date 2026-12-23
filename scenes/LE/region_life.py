"""Atlantic weather at skirt separation. See CONTRACT.md, S4.

All horizontal coordinates below are in kilometres east and north in a
plane tangent at SEA_LATLON at release. Heights and wind speeds are SI.
The surface and all cloud layers inherit the shared orbit and wind keys.
The shadow pair visible through the falling ring forms at SHELF_CENTER.
Use TRADE_GAIN for mapped cover and VEIL_GAIN for the distant sheet.
"""
from math import cos, sin, radians
import bpy
from mathutils import Euler
import numpy as np
import base as b
import sky

# The cloud layout and winds aloft are reconstructed. The low wind follows the pad measurement.
SEED = 390506
VEIL_STEPS = 112
HIGH_WIND = (6.4, 9.5)
VEIL_WIND = (12.1, 4.8)
OUTFLOW_WIND = (5.8, 8.6)
SCUD_DENSITY = 2.2
DAMP_FRINGE = 1.37
LOBE_COUNT = (7, 12)
FRINGE_COUNT = (8, 18)
REFERENCE_PATCH_KM = (145., -30.)
LOW_WIND = (-.29, 3.28)
TRADE_GAIN = .66
VEIL_GAIN = .098
COASTAL_VEIL_GAIN = .172
HEAD_SHEAR = .52
# East and north of the three lee clearings (km) and their radii.
OPENINGS = ((-173,-54,63,32),(-99,-23,26,17),(-142,-138,30,14))


# Groups along the three broken convergences on the Atlantic side.
# (east, north, number of heads, scatter along/across in km, bearing, size)
STREETS = (
    ((-89,-159,22,5,3,325,.82),(-104,-136,19,6,2,332,.67),
     (-111,-118,36,6,3,345,.83),(-125,-96,16,5,3,315,.61),
     (-135,-84,18,4,2,327,.58)),
    ((-66,-67,27,6,3,258,.66),(-80,-71,30,6,2.6,257,.79),
     (-99,-72,17,4,2.4,300,.89),(-115,-69,17,4,1.9,270,.54)),
    ((-146,-14,12,3,1.5,15,.68),(-130,-9,29,5,2.5,38,.83),
     (-116,3,32,6,3.7,35,.85),(-110,21,28,6,3,24,.65))
)
LOOSE = ((-83,-45,17,5.,3.1,321,.60),(-95,-7,18,6,3,25,.52),
         (-142,30,32,8.7,4.3,338,.81),(-130,-140,25,8,3,3,.88))
SATELLITES = ((-103,-40,6,1.9,.9,8,.59),(-127,-19,7,2,1,26,.65),
              (-98,-85,8,2,1.3,346,.47),(-147,-90,8,2.4,1,345,.58),
              (-115,28,9,2.8,1.1,53,.63))
ALTOCUMULUS = ((-171,-126,22,9,4,323,1.28),(-218,-147,25,12,6,8,1.45),
               (-236,-30,17,8.9,6.5,61,1.58),(-190,8,21,7,4,8,1.24),
               (-185,-12,12,5,1.3,16,.99),(-102,-60,13,5,1.4,295,.79),
               (-135,12,17,5,3,332,1.05),(-147,-160,26,7,4,333,1.03))
# Few scattered rows growing into the pale blue haze over the coast.
COAST = ((-186,-6,28,9,4,36,.68),(-193,27,30,10,5,330,.82),
         (-156,-91,19,8,3,338,.72),(-136,-124,18,7,3,8,.88),
         (-228,-116,23,10,3,301,.94),(-184,-69,9,3.1,1.32,28,.72),
         (-202,-61,10,7,4,320,.63),(-236,-157,26,10,3,321,.76),
         (-198,49,27,11,5,301,.95),(-173,-177,23,14,5,7,1.1))
# Short, frayed patches on the coastal side of the sea breeze front.
FRINGE=((-156.,-60.,10,2.1,1.,309,.57),(-158.,-56.,8,2.2,.65,305,.44),
        (-163.,-43.,7,3.,.85,322,.44),(-159.,-90.,16,4.4,1.9,322,.65),
        (-144.,-132.,18,7.,1.6,350,.53),(-180.,-24.,10,4.,1.,287,.42))
# Selected local maxima of the packed cloud cover in the foreground.
# These are measured on an EN grid at 220 m with 2.45 km suppression,
# from the broad/8x/36x mix after b.TRADE_OFFSET. Store the knots so we
# don't have to unpack 134 million floats from the map on every build.
# (east, north, updraft radius, sparser secondary heads)
TRADE_HEADS=(
    (-90.5,-32.1,1.32,5),(-88.3,-43.8,1.05,4),(-103.,-55.5,.73,2),
    (-83.5,-30.8,.93,3),(-99.1,-31.3,.64,2),(-98.9,-59.4,1.16,3),
    (-84.1,-42.9,.91,3),(-88.1,-33.,1.13,2),(-91.8,-34.3,.97,4),
    (-87.2,-59.9,.96,5),(-86.1,-35.4,.49,3),(-86.1,-41.2,1.,2),
    (-96.9,-32.6,.47,4),(-93.6,-32.4,.92,3),(-97.8,-37.2,.6,3),
    (-79.5,-43.6,.68,4),(-83.,-49.5,.53,1),(-84.1,-60.7,.75,3),
    (-97.3,-105.,1.21,5),(-78.,-122.3,.9,4),(-98.4,-96.6,.76,2),
    (-103.3,-101.7,1.09,3),(-93.8,-97.,.92,5),(-98.6,-116.8,.8,3),
    (-88.5,-95.3,.46,4),(-90.1,-97.3,.75,2),(-106.6,-126.3,.82,3),
    (-100.6,-129.4,.64,2),(-87.9,-116.4,.63,3),(-171.5,9.9,1.,4),
    (-180.,3.1,.92,2),(-156.5,13.2,.51,3),(-120.,18.7,.64,3),
    (-129.2,-16.3,.76,5),(-120.,14.5,.54,3),(-94.,-24.,.59,2))
# Fading edge on the seaward side of the break, in the same coordinates.
DISSOLVING=((-116.,-21.7,.90,4),(-126.4,-22.2,.44,2),
            (-109.9,-52.4,.60,2),(-113.2,-44.2,.39,1),
            (-105.9,-37.6,.43,3),(-102.4,-35.4,.73,2),
            (-132.1,-66.2,.43,2),(-116.7,-30.4,.35,1))
# One small family just offshore. The cast shadow lands ~6 km west on
# the Atlantic. The high pair has smaller heads around it.
# CROSSING stores offsets in the bank's local axes and radii in km
# before passage() shears the group along the wind. At f120 the shadow
# has just reached the lower half of the opening.
SHELF_CENTER=(-143.85,-47.68)
CROSSING=((0,0,1.47),(-.41,-.84,1.08),(.65,.74,1.13),(-1.26,.42,.84),
          (-1.78,1.26,.96),(-1.69,2.42,.56),(-2.33,2.48,.64),
          (-.62,1.05,.59),(-1.92,3.18,.33),(-2.67,3.28,.27),
          (-2.76,4.45,.35),(-2.36,4.91,.24),(-3.46,5.12,.21),
          (1.34,-1.73,.68),(1.41,-2.46,.59),(.62,-2.12,.49),
          (1.07,-3.11,.22),(-.5,-3.96,.23),(2.10,-3.28,.41),
          (1.77,-4.76,.24),(-.89,-2.64,.29),(-1.22,-1.72,.25))

# Short branch on the landward shoulder of the street. These offsets
# are already in EN kilometres. A neck of blue divides two updraughts
# whose shadows merge at their outer filaments.
SHOULDER=(
    (-1.26,-.43,1.06),(-1.71,-1.18,.81),(-2.22,-.91,.53),
    (-2.44,-1.64,.64),(-1.17,-2.04,.48),(-1.31,-2.48,.32),
    (-2.54,-2.78,.24),(-2.63,-3.56,.36),(-3.03,-4.07,.48),
    (-2.18,-4.59,.67),(-2.14,-5.32,.84),(-1.51,-5.37,.65),
    (-1.78,-6.26,.45),(-2.89,-5.91,.31),(-2.22,-6.94,.32),
    (-.73,-5.24,.18),(.51,-2.12,.42),(.65,-2.69,.27),
    (-1.12,3.85,.74),(-.61,4.55,.59),(-1.85,4.67,.43),
    (-1.87,5.96,.22),(-2.16,6.58,.32),(-2.9,7.44,.20))


def _material(label):
    m=bpy.data.materials.new('LIFE_'+label)
    m.use_nodes=True
    m.node_tree.nodes.clear()
    return m,sky._T(m.node_tree,'LIFE_'+label+' ')


def _surface(t,opacity,color,normal=None):
    bs=t.new('ShaderNodeBsdfDiffuse')
    t.link(color,bs.inputs[0])
    bs.inputs['Roughness'].default_value=.58
    if normal is not None:
        t.link(normal,bs.inputs['Normal'])
    tr=t.new('ShaderNodeBsdfTransparent')
    mix=t.new('ShaderNodeMixShader')
    t.link(opacity,mix.inputs[0])
    t.link(tr.outputs[0],mix.inputs[1])
    t.link(bs.outputs[0],mix.inputs[2])
    t.link(mix.outputs[0],t.new('ShaderNodeOutputMaterial').inputs[0])


def _en_km(t,globe=None):
    p=t.new('ShaderNodeTexCoord').outputs['Object']
    if globe is None:
        return t.vmath('MULTIPLY',p,t.vec((.001,.001,0)))
    east,north,_=Euler(globe['base']).to_matrix()
    x,y=[t.vmath('DOT_PRODUCT',p,t.vec(v*.001)) for v in (east,north)]
    return t.xyz(x,y,0.)


def _weather_axes(sea):
    # Local east/north basis under the keyed trade wind. The parent and
    # every advancing sheet share the true centre of curvature.
    frame=bpy.data.objects.new('LIFE_July wind',None)
    frame.parent=sea['clouds']
    frame.rotation_mode='QUATERNION'
    frame.rotation_quaternion=Euler(sea['base']).to_quaternion().inverted()
    b.put(frame,'LIFE')
    return frame


def _advect(ob,wind):
    # Physical time at the 40 fps capture rate, with one shutter handle at either end.
    for f in (0,b.N+1):
        k=(b.T(f)-b.RELEASE)/b.EARTH_R
        ob.rotation_euler=(-wind[1]*k,wind[0]*k,0.)
        ob.keyframe_insert('rotation_euler',frame=f)
    action=ob.animation_data.action
    action.name=ob.name+' drift'
    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation='LINEAR'


def _shear(t,p,wind,upper):
    # Only small fragments slip with the velocity at the other side of
    # the inversion. Displace the sampling coordinates *against* that
    # extra wind. The texture uses object coordinates in km at 40 fps.
    delta=tuple(high-low for high,low in zip(upper,wind))
    shift=t.new('ShaderNodeVectorMath',operation='ADD')
    shift.label='Upper wind relative to the cloud base'
    t.link(p,shift.inputs[0])
    velocity=shift.inputs[1]
    for f in (0,b.N+1):
        dt=-(b.T(f)-b.RELEASE)*.001
        velocity.default_value=(delta[0]*dt,delta[1]*dt,0.)
        velocity.keyframe_insert('default_value',frame=f)
    b._linear(t.nt)
    t.nt.animation_data.action.name=t.prefix.strip()+' wind shear'
    return shift.outputs[0]


def _shell(label,par,wind,mat,x,y,h,quads):
    name='LIFE_'+label
    mesh=bpy.data.meshes.new(name)
    z=np.sqrt((b.EARTH_R+h)**2-1e6*(x*x+y*y))
    coords=np.stack((1000*x,1000*y,z),axis=1)
    mesh.from_pydata(coords.tolist(),[],quads.tolist())
    mesh.materials.append(mat)
    mesh.update()
    mesh.polygons.foreach_set('use_smooth',np.ones(len(quads),dtype=bool))
    o=bpy.data.objects.new(name,mesh)
    b.put(o,'LIFE')
    o.parent=par
    _advect(o,wind)
    return o


def _faces(n):
    k=np.arange((n+1)**2).reshape(n+1,n+1)[:-1,:-1].ravel()
    return k[:,None]+np.array([0,1,n+2,n+1])


def _clearings(t,p):
    # Ragged transitions at the edges of each clearing. The central
    # area straddles the sight line through the released interstage.
    m=t.math
    r=t.noise(p,.044,3.,.58,dims='2D').outputs[1]
    turbulence=t.vmath('SUBTRACT',r,t.vec((.5,.5,.5)))
    distorted=t.vmath('ADD',p,t.vmath('MULTIPLY',turbulence,t.vec((34.,24.,0.))))
    gap=1.
    for ex,ny,rx,ry in OPENINGS:
        c=t.vmath('SUBTRACT',distorted,t.vec((ex,ny,0.)))
        d=t.vmath('LENGTH',t.vmath('MULTIPLY',c,t.vec((1/rx,1/ry,0.))))
        gap=m('MULTIPLY',gap,t.ramp(d,.33,1.14,.175,1.))
    return gap


def trade_clouds(sea):
    # Retain the supplied CC0 broad cover and the two regional samples
    # already offset by b.TRADE_OFFSET. Thin the long projected streaks
    # into the tangential sight line. Restrict their contrast at the coast.
    mat=sea['clouds'].data.materials[0]
    tree=mat.node_tree
    t=sky._T(tree,'LIFE_Trades ')
    m=t.math
    images=[n for n in tree.nodes if n.type=='TEX_IMAGE']
    pb=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    alpha=pb.inputs['Alpha'].links[0].from_socket
    p=_en_km(t,sea)
    r=t.vmath('LENGTH',p)
    # Eddy scales from a few kilometres down to ~100 m. Small wisps
    # separate from the heads. Keep the large systems in their own map.
    eddy=t.noise(p,.41,4.6,.58,dims='2D')
    offset=t.vmath('SUBTRACT',eddy.outputs[1],t.vec((.5,.5,.5)))
    for n,factor in zip(images,(8.,36.)):
        original=n.inputs[0].links[0].from_socket
        uv=factor/(.002*np.pi*b.EARTH_R)
        dist=t.vmath('MULTIPLY',offset,t.vec((uv,2*uv,0.)))
        t.link(t.vmath('ADD',dist,original),n.inputs[0])
        n.interpolation='Cubic'
    # The regional resampling can reach the pole of the texture. Remove
    # the equirectangular distortion before those pixels fill a long line.
    latitude=t.sep(images[1].inputs[0].links[0].from_socket)[1]
    polar=t.ramp(latitude,.115,.29,.0,1.)
    air=t.ramp(r,158.,480.,1.,.185)
    cover=m('MULTIPLY',_clearings(t,p),m('MULTIPLY',air,t.ramp(r,420.,720.,1.,0.)))
    grains=t.noise(p,1.32,3.2,.58,dims='2D').outputs[0]
    breakup=m('MULTIPLY_ADD',eddy.outputs[0],.57,m('MULTIPLY',grains,.43))
    optical=m('MULTIPLY',m('MULTIPLY',polar,alpha),t.ramp(breakup,.34,.675,.42,1.3))
    # As the mapped cover approaches the camera, resolve the denser
    # areas into scalloped knots and blue-grey valleys. Use the same
    # field for the opacity, the albedo and the shallow relief.
    near=t.ramp(r,104.,169.,1.,0.)
    ridge=m('MULTIPLY_ADD',breakup,1.85,-.925)
    cores=t.ramp(m('ADD',alpha,ridge),.30,.89)
    contrast=m('MULTIPLY_ADD',cores,1.07,.425)
    mask=m('MULTIPLY_ADD',near,m('SUBTRACT',contrast,1.),1.)
    optical=m('MULTIPLY',optical,mask)
    # Give the closest cap relief to the displaced heads above it.
    gain=t.ramp(r,105.,185.,.64*TRADE_GAIN,TRADE_GAIN)
    opacity=m('MULTIPLY',optical,m('MULTIPLY',cover,gain),clamp=True)
    shade=m('MULTIPLY_ADD',alpha,.46,m('MULTIPLY',breakup,.54))
    shade=m('MULTIPLY_ADD',m('SUBTRACT',cores,shade),m('MULTIPLY',near,.35),shade)
    albedo=t.mix(t.ramp(shade,.22,.79),(.123,.192,.306),(.76,.805,.88))
    col=t.mix(air,(.24,.365,.575),albedo)
    t.link(opacity,pb.inputs['Alpha'])
    t.link(col,pb.inputs['Base Color'])
    # Shallow relief on the higher trade field. Actual shadow opacity is
    # unchanged. Transition from a summit into damp hollows over 100–250 m.
    bump=t.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.36
    bump.inputs['Distance'].default_value=164.
    t.link(optical,bump.inputs['Height'])
    t.link(bump.outputs['Normal'],pb.inputs['Normal'])
    return images[0].image


def _coastal_veil(t,p):
    # Broken strands in the cirrostratus above the shelf. Their optical
    # depth falls off unevenly across the convergence, with long gaps.
    m=t.math
    d=t.vmath('ADD',p,t.vec((155.,50.,0.)))
    cross=t.vmath('DOT_PRODUCT',d,t.vec((1.,.43,0.)))
    roll=t.noise(p,.037,3.6,.54,dims='2D')
    ragged=m('MULTIPLY_ADD',roll.outputs[0],58.,-29.)
    width=m('ABSOLUTE',m('ADD',cross,ragged))
    shelf=t.ramp(width,1.,32.,1.,0.)
    shelf=m('MULTIPLY',shelf,t.ramp(t.vmath('LENGTH',d),96.,151.,1.,0.))
    eddy=t.vmath('SCALE',roll.outputs[1],scale=8.2)
    curl=t.noise(p,.147,3.1,.53,dims='2D').outputs[1]
    delta=t.vmath('ADD',t.vmath('ADD',d,eddy),t.vmath('SCALE',curl,scale=2.3))
    along=t.vmath('DOT_PRODUCT',delta,t.vec((-.092,.364,0.)))
    across=t.vmath('DOT_PRODUCT',delta,t.vec((-1.82,-.46,0.)))
    fibres=t.xyz(along,across,0.)
    fine=t.noise(fibres,.62,4.1,.58,dims='2D').outputs[0]
    fold=t.noise(fibres,.09,3.4,.58,dims='2D').outputs[0]
    ice=m('MULTIPLY_ADD',fine,.38,m('MULTIPLY',fold,.62))
    islands=t.noise(p,.056,2.6,.57,dims='2D').outputs[0]
    cover=m('MULTIPLY',shelf,t.ramp(islands,.38,.659,.035,1.))
    depth=m('MULTIPLY',cover,t.ramp(ice,.323,.739,.005,COASTAL_VEIL_GAIN))
    return depth,t.ramp(ice,.38,.76)


def high_veil(par,weather):
    # Long tenuous veils on the high layer. At the tangent the optical
    # atmosphere supplied by OCEAN takes over completely.
    mat,t=_material('Grazing veil')
    p=_en_km(t)
    m=t.math
    r=t.vmath('LENGTH',p)
    c=t.noise(p,.014,4.4,.56,dims='2D')
    q=t.vmath('ADD',p,t.vmath('SCALE',c.outputs[1],scale=23.))
    q=t.vmath('MULTIPLY',q,t.vec((.35,1.2,0.)))
    fine=t.noise(q,.058,4.1,.58,dims='2D').outputs[0]
    d=m('MULTIPLY_ADD',c.outputs[0],.62,m('MULTIPLY',fine,.38))
    # An independent, softly folded region of the same packed cloud
    # photograph. Measured coverage of thin high ice at the Cape was 9/10.
    photo=t.new('ShaderNodeTexImage')
    photo.image=weather
    uv=7.85/(.002*np.pi*b.EARTH_R)
    # At grazing angles even a shallow straight fold can read as a
    # very long stripe. Curl the texture over the same shear as the ice,
    # thinning it at larger radii and breaking the long fetch into tufts.
    bend=t.vmath('SUBTRACT',c.outputs[1],t.vec((.5,.5,.5)))
    churn=t.vmath('ADD',p,t.vmath('SCALE',bend,scale=27.))
    xy=t.vmath('MULTIPLY',churn,t.vec((uv,2*uv,0)))
    t.link(t.vmath('ADD',xy,t.vec((.253,.439,0.))),photo.inputs[0])
    ice=t.ramp(photo.outputs[0],.09,.84)
    base=m('MULTIPLY',t.ramp(d,.32,.72,.086,.83),t.ramp(r,160.,522.,.016,VEIL_GAIN))
    tuft=t.noise(churn,.162,3.7,.56,dims='2D').outputs[0]
    fleck=m('MULTIPLY_ADD',tuft,.60,m('MULTIPLY',fine,.40))
    broken=t.ramp(fleck,.357,.69,.29,1.52)
    distant=m('MULTIPLY',ice,t.ramp(r,237.,425.,0.,.142))
    layer=m('MULTIPLY',m('ADD',base,distant),broken)
    density=m('MULTIPLY',layer,t.ramp(r,575.,868.,1.,.0))
    col=t.mix(t.ramp(fleck,.335,.695),(.132,.229,.362),(.468,.537,.632))
    local,frost=_coastal_veil(t,p)
    density=m('ADD',density,local)
    amount=m('DIVIDE',local,m('MAXIMUM',density,.0001))
    col=t.mix(amount,col,t.mix(frost,(.073,.119,.211),(.225,.306,.424)))
    _surface(t,density,col)
    grid=np.linspace(-900.,900.,VEIL_STEPS+1)
    x,y=np.meshgrid(grid,grid)
    _shell('Cirrostratus',par,VEIL_WIND,mat,x.ravel(),y.ravel(),b.CLOUD_HIGH,_faces(VEIL_STEPS))


def _attr(mesh,name,x):
    a=mesh.attributes.new(name,'FLOAT','POINT')
    a.data.foreach_set('value',np.asarray(x,dtype='f'))


def _socket(t,name):
    return t.new('ShaderNodeAttribute',attribute_name=name).outputs['Fac']


def _cumulus_material(label,gain,z,wind,shelf):
    mat,t=_material(label)
    p=_en_km(t)
    m=t.math
    near=z<b.CLOUD_HIGH
    head=_socket(t,'LIFE_condensation')
    thickness=_socket(t,'LIFE_thickness')
    # Cool, translucent edges merge into brighter sunlit crowns.
    # Cores remain locked to the advected mesh over four seconds.
    # The finest wind-torn fringe shears independently of that core.
    torn=_shear(t,p,wind,HIGH_WIND if z<b.CLOUD_Z else VEIL_WIND)
    district=t.noise(p,.096,3.5,.52,dims='2D').outputs[0]
    eddy=t.noise(p,1.56,4.1,.58,dims='2D').outputs[0]
    mist=t.noise(torn,5.38,2.4,.57,dims='2D').outputs[0]
    n=m('MULTIPLY_ADD',eddy,.69,m('MULTIPLY',mist,.31))
    if not shelf:
        # Broader indentations at the edges of the middle field keep
        # even its largest cast shadows broken up into unequal lobes.
        curl=t.noise(p,.86 if near else .93,3.8,.54,dims='2D').outputs[0]
        folds=m('MULTIPLY_ADD',curl,.44,m('MULTIPLY',n,.56))
        strength=1.62 if near else 1.47
        n=m('MULTIPLY_ADD',folds,strength,.5-.5*strength)
    moist=m('MULTIPLY_ADD',district,.63,m('MULTIPLY',n,.37))
    depth=m('ADD',head,m('MULTIPLY_ADD',n,1.96,-.98))
    opacity=m('MULTIPLY',t.ramp(depth,.035,.96),thickness)
    opacity=m('MULTIPLY',opacity,t.ramp(head,.015,.21))
    opacity=m('MULTIPLY',opacity,t.ramp(moist,.34,.62,.51,1.04),clamp=True)
    # Aerial contrast falls off with the length of the grazing path.
    # Affect both the bright cap and its cast shadow, keeping the nearby
    # pair over the water clear. No separate shadow plane.
    radius=t.vmath('LENGTH',p)
    air=t.ramp(radius,152.,306.,1.,.32)
    opacity=m('MULTIPLY',opacity,air)
    if near:
        # Thin fringe over the water with a smaller optical footprint.
        opacity=m('MULTIPLY',opacity,t.ramp(depth,.09,.89,.72,.90))
        gain=gain*1.13
    if shelf:
        # A longer wet path through the core extinguishes direct light
        # on the water, even when the rim is quite translucent. Resolve
        # the top into bright crests, separated by cool shaded clefts.
        tau=m('MULTIPLY',opacity,-3.15)
        opacity=m('SUBTRACT',1.,m('EXPONENT',tau))
        fold=t.noise(p,.98,3.4,.54,dims='2D').outputs[0]
        ridge=m('MULTIPLY_ADD',fold,.64,m('MULTIPLY',n,.36))
        white=t.ramp(m('MULTIPLY_ADD',depth,.31,ridge),.50,.91)
        col=t.mix(white,(.064,.121,.217),(.81,.848,.89))
    else:
        # Towers on the marine side are optically thick, with a moist
        # skirt. At the lee edge only an old, translucent cap survives.
        # Use the same integrated extinction for camera and shadow rays.
        wet=t.ramp(thickness,.29,.87,.66,1.25)
        tau=m('MULTIPLY',opacity,m('MULTIPLY',wet,-2.62))
        dense=m('SUBTRACT',1.,m('EXPONENT',tau))
        marine=t.ramp(radius,140.,224.,1.,0.)
        if z>=b.CLOUD_Z:
            # Drier air entrains around the sides of the upper cells.
            # Shade tapers at the sides even in the thicker patches.
            dense=m('MULTIPLY',dense,t.ramp(head,.075,.89,.48 if near else .31,.96))
        opacity=m('MULTIPLY_ADD',m('SUBTRACT',dense,opacity),marine,opacity)
        sun=t.ramp(m('MULTIPLY_ADD',depth,.76,m('MULTIPLY',n,.24)),.19,1.1)
        col=t.mix(sun,(.071,.126,.224),(.77,.825,.88))
        col=t.mix(t.ramp(thickness,.20,.89),(.107,.159,.26),col)
        highlights=t.ramp(m('MULTIPLY_ADD',n,1.22,m('MULTIPLY',head,.51)),.71,1.29)
        crown=t.mix(highlights,(.039,.082,.15),(.76,.815,.875))
        col=t.mix(m('MULTIPLY',marine,.79),col,crown)
    pigment=t.vmath('SCALE',col,scale=gain)
    # Diffusion over an optically thick cap softens the surface normals.
    radial=t.vmath('NORMALIZE',t.new('ShaderNodeTexCoord').outputs['Object'])
    rotate=t.new('ShaderNodeVectorTransform',vector_type='NORMAL',
                 convert_from='OBJECT',convert_to='WORLD')
    t.link(radial,rotate.inputs[0])
    fill=t.vmath('SCALE',rotate.outputs[0],scale=.39)
    geo=t.new('ShaderNodeNewGeometry')
    normal=t.vmath('NORMALIZE',t.vmath('ADD',geo.outputs['Normal'],fill))
    bump=t.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.62 if shelf else .54
    bump.inputs['Distance'].default_value=232. if shelf else 172.
    t.link(ridge if shelf else folds,bump.inputs['Height'])
    t.link(normal,bump.inputs['Normal'])
    _surface(t,opacity,pigment,bump.outputs['Normal'])
    return mat


def _family(rng,spec):
    x,y,count,along,across,az,size=spec
    a=radians(az)
    for i in range(count):
        u,v=rng.normal(size=2)
        r=size*np.clip(rng.lognormal(-.22,.52),.24,2.12)
        e=x+u*along*sin(a)+v*across*cos(a)
        n=y+u*along*cos(a)-v*across*sin(a)
        yield (e,n,r)


def _head(rng,e,n,r,z,density,quality,shelf):
    # Overlap many irregular updrafts to build each rounded crown.
    # Keep only active faces of each curved cloud top, blending out where
    # optical depth tends to zero. Grid spacing tracks projected size.
    detail=int(np.clip((10+10*r)*quality,9,44))
    uv=np.linspace(-1.8,1.8,detail+1)
    u,v=np.meshgrid(uv,uv)
    a=rng.uniform(0,2*np.pi)
    elong=rng.uniform(.58,.97)
    ca,sa=cos(a),sin(a)
    east=e+r*(u*ca-v*sa*elong)
    north=n+r*(u*sa+v*ca*elong)
    lobes=rng.integers(*LOBE_COUNT,endpoint=True)
    height=np.zeros_like(u)
    for k in range(lobes):
        if k==0:
            x,y,radius=0.,0.,rng.uniform(.53,.89)
        else:
            ang=rng.uniform(0,2*np.pi)
            radius=rng.uniform(.18,.55)
            dist=rng.uniform(.45,1.21-radius*.42)
            x,y=cos(ang)*dist,sin(ang)*dist
        q=((u-x)**2+(v-y)**2)/radius**2
        cap=np.maximum(0.,1.-q)
        peak=.58+radius*.54+rng.uniform(-.19,.18)
        height=np.maximum(height,peak*cap**.67)
    # Sometimes an older head is sheared off, leaving a cluster of
    # broken thinner remnants along the boundary of the parent updraft.
    if r>.46:
        for k in range(rng.integers(*FRINGE_COUNT,endpoint=True)):
            ang=rng.uniform(0,2*np.pi)
            dist=rng.uniform(.6,1.4)
            x,y=cos(ang)*dist,sin(ang)*dist
            size=rng.uniform(.11,.29)
            cap=np.maximum(0.,1.-((u-x)**2+(v-y)**2)/size**2)
            height=np.maximum(height,rng.uniform(.29,.69)*cap**.64)
    # Grade optical depth smoothly to zero before cutting empty faces.
    wet=np.maximum(0.,height+rng.normal(0,.081,height.shape))
    wet*=np.minimum(1,height*6)
    depth=rng.uniform(.45,.96)*density
    loft=rng.uniform(.165,.315)*min(r,1.35)
    # Smooth the height field once across each lobe to round off steep
    # sub-pixel peaks. The optical thickness retains finer structure.
    around=sum(np.roll(height,s,axis=i) for i in (0,1) for s in (-1,1))
    crown=height*.29+around*.14+wet*.15
    if not shelf and r>.25:
        # Warp successive cross-sections of a rising head with the local
        # wind. Two shears keep neighbouring strips from folding over.
        de=(east-e)/r
        north+=HEAD_SHEAR*r*((.17+.14*ca)*de*de+.23*sa*de)
        dn=(north-n)/r
        east+=HEAD_SHEAR*r*(.17*sa*dn*dn-.20*ca*dn)
        north+=HEAD_SHEAR*loft*.34*crown
        # Fresh cores are short and high. Older cells develop attenuated
        # tails pointing downwind. Use a continuous range of shear, even
        # within one street, without changing the rooted side of a cell.
        age=(.97-elong)/.39
        trail=np.clip(dn,0.,1.65)**1.42
        north+=r*age*.87*trail
        east+=r*age*(.38*sa+(.33 if z>b.CLOUD_LOW else -.084))*trail
        wet*=np.maximum(.22,1.-.57*age*trail)
        loft*=1.28-.61*age
        if z>=b.CLOUD_Z and r>.54:
            # The upper field is broad enough to show the outline of
            # individual eddies. Shear consecutive sections laterally
            # around the core without folding the grid. Preserve the
            # bank's layout by using a separate stream for these curls.
            curl=np.random.default_rng(int(a*1e6))
            stations=np.linspace(-1.74,1.74,12)
            def scallop(q):
                shear=curl.uniform(-.22,.22,len(stations))
                return r*np.interp(q,stations,shear)
            east+=scallop((north-n)/r)
            north+=scallop((east-e)/r)
            wet*=np.minimum(1.,.58+height*.64)
    h=z+loft*1000*crown
    faces=_faces(detail)
    keep=faces[wet.ravel()[faces].max(axis=1)>.001]
    used,local=np.unique(keep.ravel(),return_inverse=True)
    return (east.ravel()[used],north.ravel()[used],h.ravel()[used],
            wet.ravel()[used],np.full(len(used),depth),local.reshape(-1,4))


def _remnants(group,seed,amount):
    # Break the trailing edge of each bank into small fragments. A few isolated
    # formations retain clear edges while the oldest ones trail out far.
    rng=np.random.default_rng(seed+460)
    for e,n,r in group:
        if rng.uniform()>.74:
            continue
        for k in range(rng.poisson(amount)):
            along,across=rng.normal(1.6,1.35),rng.normal(0.,1.04)
            d=DAMP_FRINGE*max(r,.68)
            radius=rng.uniform(.113,.34)*max(.75,r)
            yield e+d*across,n+d*along,radius


def _bank(label,par,wind,z,specs,seed,gain,quality=1.,heads=None,scud=SCUD_DENSITY,moisture=1.,
          falloff=0.,shelf=False):
    rng=np.random.default_rng(seed)
    group=list(heads) if heads else [g for spec in specs for g in _family(rng,spec)]
    chunks=[]
    offset=0
    original=len(group)
    group+=list(_remnants(group,seed,scud))
    for i,(east,north,r) in enumerate(group):
        small=i>=original
        wet=(.84 if small else moisture)*(1.-falloff*max(0.,1.-r/1.12))
        if not shelf:
            # The small fragments have both less depth and less lift.
            wet*=.51+.74*min(1.,r/1.1)
        a=_head(rng,east,north,r,z,wet,.78 if small else quality,shelf)
        a[-1][:]+=offset
        chunks.append(a)
        offset+=len(a[0])
    x,y,h,water,depth,f=[np.concatenate(a) for a in zip(*chunks)]
    o=_shell(label,par,wind,_cumulus_material(label,gain,z,wind,shelf),x,y,h,f)
    _attr(o.data,'LIFE_condensation',water)
    _attr(o.data,'LIFE_thickness',depth)
    o['tops']=len(group)
    o['base_m']=float(z)
    o['wind_enu_mps']=tuple(wind)
    return o


def low_cumulus(par):
    for i,specs in enumerate(STREETS):
        _bank('Cumulus street %d'%(i+1),par,LOW_WIND,b.CLOUD_LOW,specs,SEED+i,(.52,.498,.445)[i],1.1)
    _bank('Broken marine groups',par,LOW_WIND,b.CLOUD_LOW,LOOSE,SEED+4,.48)
    _bank('Loose scud',par,LOW_WIND,b.CLOUD_LOW,SATELLITES,SEED+5,.48)
    _bank('Sea breeze',par,LOW_WIND,b.CLOUD_LOW,FRINGE,SEED+23,.32,.93,
          scud=1.4,moisture=.85,falloff=.33)
    _bank('Coastal fringe',par,LOW_WIND,b.CLOUD_LOW,COAST,SEED+9,.32,.83,scud=1.5)


def alto_patches(par):
    _bank('Middle field',par,HIGH_WIND,b.CLOUD_HIGH,ALTOCUMULUS,SEED+7,.399,.94)


def _caps_at(knots,seed):
    rng=np.random.default_rng(seed)
    heads=[]
    # Match the regional samples if the integration changes TRADE_OFFSET.
    dx,dy=(v*.001-ref for v,ref in zip(b.TRADE_OFFSET,REFERENCE_PATCH_KM))
    for x,y,r,count in knots:
        e,n=x+dx,y+dy
        heads.append((e,n,r))
        phi=rng.uniform(-np.pi,np.pi)
        for i in range(count):
            a=phi+rng.uniform(-1.7,1.7)
            dr=rng.uniform(.74,1.85)*r
            heads.append((e+cos(a)*dr,n+sin(a)*dr,r*rng.uniform(.28,.78)))
    return heads


def trade_tops(par):
    _bank('Broken caps',par,HIGH_WIND,b.CLOUD_Z+95.,(),SEED+16,.376,1.13,
          _caps_at(TRADE_HEADS,SEED+15),scud=1.35,moisture=.87)
    _bank('Dissolving heads',par,HIGH_WIND,b.CLOUD_Z+95.,(),SEED+18,.389,1.28,
          _caps_at(DISSOLVING,SEED+17),scud=.84,moisture=.89)


def passage(par):
    # The narrow bank runs obliquely along the shelf. A gap in projection
    # separates the heads from their own shadows on the sea at the cut.
    dx,dy=SHELF_CENTER
    heads=[(.65*e-.68*n+dx,n+dy,.76*r) for e,n,r in CROSSING]
    _bank('Crossing the shelf',par,HIGH_WIND,b.CLOUD_HIGH,(),SEED+8,.45,2.25,heads,
          scud=1.57,moisture=1.52,falloff=.59,shelf=True)
    back=[(dx+e,dy+n,r) for e,n,r in SHOULDER]
    _bank('Shelf shoulder',par,HIGH_WIND,b.CLOUD_HIGH+85.,(),SEED+63,.38,1.55,back,
          scud=.77,moisture=1.50,falloff=.38,shelf=True)


# Ragged, spreading shoulder of the main trade bank left of the bells.
# The first two numbers of each cell follow peaks in TRADE_HEADS. Across
# and along dimensions are in km. Several cells feed the same cloud top.
OUTFLOW=(
    (-106.6,-126.3,3.4,9.,23.,.70),(-100.6,-129.4,2.1,6.,45.,.65),
    (-98.6,-116.8,5.1,10.,8.,1.),(-97.3,-105.,5.2,9.5,21.,1.02),
    (-103.3,-101.7,2.6,7.,24.,.81),(-98.4,-96.6,3.1,6.7,36.,.80),
    (-93.8,-97.,3.7,6.6,4.,.98),(-90.1,-97.3,2.5,7.5,34.,.71),
    (-87.9,-116.4,2.4,3.6,-34.,.65),(-78.,-122.3,2.8,6.3,34.,.70))


def _outflow_surface():
    mat,t=_material('Layered altocumulus')
    m=t.math
    p=_en_km(t)
    water=_socket(t,'LIFE_water')
    top=_socket(t,'LIFE_cell')
    # Smaller clefts are eroded away. Loft and light use the same curls
    # as the extinction, so a dark cleft peels back into transparent air.
    low=t.noise(p,.55,4.8,.56,dims='2D')
    warp=t.vmath('SCALE',low.outputs[1],scale=.54)
    q=t.vmath('ADD',p,warp)
    mid=t.noise(q,1.72,3.6,.57,dims='2D').outputs[0]
    torn=_shear(t,q,OUTFLOW_WIND,VEIL_WIND)
    fine=t.noise(torn,5.2,2.2,.55,dims='2D').outputs[0]
    billow=m('MULTIPLY_ADD',low.outputs[0],.42,m('MULTIPLY_ADD',mid,.37,m('MULTIPLY',fine,.21)))
    # Thin, cool bed between active turrets. The saturation limit
    # prevents an uninterrupted white cap where two banks merge.
    shoulder=t.noise(q,.265,3.5,.56,dims='2D').outputs[0]
    wet=m('MINIMUM',water,.972)
    breaks=m('MULTIPLY_ADD',billow,2.55,-1.275)
    breaks=m('ADD',breaks,m('MULTIPLY_ADD',shoulder,1.15,-.575))
    mass=m('ADD',wet,breaks)
    depth=t.ramp(mass,.32,1.14,0.,.92)
    opacity=m('MULTIPLY',depth,t.ramp(water,.03,.47))
    relief=m('MULTIPLY_ADD',top,.57,m('MULTIPLY',billow,1.35))
    tint=t.ramp(m('MULTIPLY_ADD',mass,.18,relief),.78,1.5)
    col=t.mix(tint,(.024,.044,.088),(.206,.248,.319))
    bump=t.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=205.
    bump.inputs['Strength'].default_value=.53
    t.link(relief,bump.inputs['Height'])
    _surface(t,opacity,col,bump.outputs['Normal'])
    return mat


def outflow(par):
    # A thin, scalloped layer on the inversion where nearby updraughts
    # spread into one another. Curved surface with 350 m sampling. The
    # mesh follows only the occupied areas, including the penumbra.
    rng=np.random.default_rng(SEED+80)
    east=np.arange(-118.,-68.,.35)
    north=np.arange(-146.,-78.,.35)
    x,y=np.meshgrid(east,north)
    def gust(step):
        # Smooth random field, with a fresh lattice at each scale.
        u,v=(x-x.min())/step,(y-y.min())/step
        i,j=u.astype(int),v.astype(int)
        a=rng.uniform(-1.,1.,(j.max()+2,i.max()+2))
        u,v=u-i,v-j
        u,v=u*u*(3.-2.*u),v*v*(3.-2.*v)
        return ((a[j,i]*(1-u)+a[j,i+1]*u)*(1-v)+
                (a[j+1,i]*(1-u)+a[j+1,i+1]*u)*v)
    e=x+gust(4.7)*1.39+gust(1.28)*.58
    n=y+gust(5.5)*2.15+gust(1.6)*1.04
    sheet=np.zeros_like(x)
    cell=np.zeros_like(x)
    for ex,ny,rx,ry,az,strength in OUTFLOW:
        a=radians(az)
        u=((e-ex)*cos(a)-(n-ny)*sin(a))/rx
        v=((n-ny)*cos(a)+(e-ex)*sin(a))/ry
        sheet=np.maximum(sheet,strength*np.maximum(0.,1.-u*u-v*v)**.55)
        # Interacting clumps on the common inversion, with distinct
        # summits and narrow shadowed valleys between adjacent cells.
        for j in range(20):
            cx,cy=rng.normal(0.,.54,2)
            r=rng.uniform(.68,2.35)
            d=((u-cx)*rx/r)**2+((v-cy)*ry/(r*1.32))**2
            crest=rng.uniform(.59,1.04)*np.maximum(0.,1.-d)**.6
            cell=np.maximum(cell,crest)
    water=sheet*(.39+cell*.63+gust(1.65)*.25+gust(3.4)*.19)
    height=b.CLOUD_Z+65.+(264.*cell+98.*water+gust(1.34)*51.)
    ny,nx=x.shape
    k=np.arange(nx*ny).reshape(ny,nx)[:-1,:-1].ravel()
    faces=k[:,None]+np.array([0,1,nx+1,nx])
    faces=faces[water.ravel()[faces].max(axis=1)>.029]
    ix,remap=np.unique(faces.ravel(),return_inverse=True)
    dx,dy=(v*.001-ref for v,ref in zip(b.TRADE_OFFSET,REFERENCE_PATCH_KM))
    o=_shell('Outflow at inversion',par,OUTFLOW_WIND,_outflow_surface(),
             x.ravel()[ix]+dx,y.ravel()[ix]+dy,height.ravel()[ix],remap.reshape(-1,4))
    _attr(o.data,'LIFE_water',water.ravel()[ix])
    _attr(o.data,'LIFE_cell',cell.ravel()[ix])
    o['base_m']=float(b.CLOUD_Z+65.)
    o['wind_enu_mps']=OUTFLOW_WIND


def build():
    if not b.AFT:
        return
    sea=b.fx('Sea')
    par=_weather_axes(sea)
    weather=trade_clouds(sea)
    high_veil(par,weather)
    low_cumulus(par)
    alto_patches(par)
    trade_tops(par)
    outflow(par)
    passage(par)
