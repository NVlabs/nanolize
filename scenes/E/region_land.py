"""LAND • Below 001, north of the track in Mauritania.

Coordinates of the landforms are in km at second contact. The mesh, pigment
and baked catchment coordinates all travel with E_Earth. The only light field
used here is the one shared with the cloud decks. All scattering is on the
receiver itself. LIFE owns the isolated veils higher up.

Change the map below to dress another lens. _geography builds relief in
metres, linear RGB reflectance and material coordinates at the vertices.
_deposit resolves what falls between them, _material handles the light.
"""
from math import cos, sin, radians
import bpy
import numpy as np
import base
import shared


SEED = 3761973
# Cross sections. Centre x, y, along and across radii in km, angle from east.
PROVINCES = ((-138.,68.,78.,19.,26.), (-60.,39.,58.,26.,33.), (31.,46.,72.,31.,17.))
REACHES = ((-116.,59.,46.,6.8,30.), (-75.,41.,41.,4.1,27.),
           (-49.,36.,41.,4.7,32.), (11.,42.,52.,5.9,19.))
OUTCROPS = ((-119.,72.,17.,4.3,24.), (-56.,48.,11.,3.3,19.))
RIDGES = ((-123.,60.,23.,2.6,34.), (-62.,40.,22.,2.1,32.), (16.,35.,21.,3.6,16.))
BASIN = (-60.,55.,41.,10.,9.)
TRACTS = ((-109.,61.,29.,4.1,30.), (-83.,38.,21.,2.9,28.),
          (-63.,46.,17.,2.2,27.), (-53.,33.,23.,3.7,32.), (18.,44.,29.,4.4,19.))
# Anchored to the actual breaks in the ridges in unwarped km.
FANS = ((-118.8,63.,10.2,6.4,-61.), (-57.6,44.2,7.85,5.65,-69.))
SCOURS = ((-113.,57.,6.3,1.9,31.), (-54.,33.,5.1,1.3,37.))
TROUGHS = ((-99.,66.,14.,2.5,38.), (-52.,40.,12.,1.6,24.))
OXIDE = (-60.,30.,5.,2.,37.)
GRAVEL = ((-107.,73.,9.,1.8,34.), (-54.,44.,7.,2.4,23.))
EXPOSURE = (-64.,40.,17.,.87,35.)
# Centre x/y, along and across radii (km), local change in grain direction.
VEERS = ((-111.,60.,13.,6.,-13.), (-77.,40.,11.,9.,9.), (-52.,34.,7.,5.,-15.))
# Wind-stripped stretches of older gravel between the sand sheets, each
# described by a bed and small tongues split from it. All dimensions in km.
LAGS = (
    ((-108.,54.4,12.3,3.3,23.),(-101.,55.2,8.,1.6,32.)),
    ((-69.2,22.,9.2,2.5,14.),(-63.1,24.8,4.9,1.05,37.),(-72.,19.4,3.,.83,31.)),
    ((-48.1,26.5,7.2,1.9,37.),(-52.3,25.2,3.55,1.,12.)),
    ((-34.,54.,14.5,3.45,36.),(-32.,52.5,10.7,2.9,22.)),
    ((33.,22.6,14.,3.1,10.),(26.,23.6,6.,2.2,23.),(37.,24.7,8.,1.54,24.)),
    ((51.,46.,20.,5.,31.),(43.3,46.5,9.,3.,24.)),
)
# Gypsiferous silts, mostly buried. No open water.
PALE = ((-100.,48.,7.6,2.4,18.),(-60.9,22.3,5.45,1.31,22.),
        (-42.,63.,10.8,2.3,17.),(17.,26.,9.8,2.4,12.),(42.,32.3,10.,2.2,32.))
REG = 'LAND_Deflation'
# Elongated sand seas between the stony shelves. Each has only a few
# surviving long crests under the much shorter waves of the crosswind.
BELTS = (
    (-106.,52.,22.,5.6,31.),
    (-76.,30.,15.,3.7,28.),
    (-65.5,18.1,17.,4.7,20.),
    (-56.,28.,14.,3.1,31.),
    (-30.,49.5,23.,4.5,29.),
    (21.,19.,22.,4.9,27.),
    (40.,33.,18.,4.7,11.),
)
BENDS = ((-105.,51.,13.,6.,12.),(-62.,19.,16.,6.,-14.),
         (-31.,49.,11.,8.,8.),(30.,23.,31.,18.,-19.))
# Dense portion of the grid under the mounts. The intervals grow gradually
# outside the view, keeping the gently curved mesh continuous beyond FADE.
X_DETAIL = (-148., 48., 416, 56)
Y_DETAIL = (10., 92., 216, 42)
PIGMENT = 'LAND_Ochres'
BEDDING = 'LAND_Wind'
STRUCTURE = 'LAND_Surface'
STRATA = 'LAND_Formation'
FAN = 'LAND_Fans'
PAN = 'LAND_Silts'
SAND = (.447, .309, .157)
# Incident scatter in linear RGB. Each pair runs from deep shade to sunward.
OCHRE = ((.005,.009,.027), (.171,.126,.042))
FAR_AIR = ((.024,.032,.064), (.136,.129,.125))
HORIZON_AIR = ((.017,.025,.060), (.105,.102,.106))
UMBER = ((.0175,.0128,.0115), (.024,.0185,.0155))
AIR_EXTINCTION = .0000146   # reciprocal metres


def _axis(mid, span, spec):
    lo, hi, near, far = spec
    t = np.linspace(0., 1., far+1)
    dx = far*(hi-lo)/near*t
    a, b = (mid-span*.5)/1000., (mid+span*.5)/1000.
    return np.r_[lo-dx[:0:-1]-(lo-a-dx[-1])*t[:0:-1]**2,
                 np.linspace(lo,hi,near+1),
                 hi+dx[1:]+(b-hi-dx[-1])*t[1:]**2]


def _smooth(a,b,x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def _noise(x,y,n):
    """Value noise with a period longer than the visible desert."""
    rng = np.random.default_rng(SEED+n)
    a = rng.standard_normal((512,512))
    x,y = x+.417, y+.234
    i,j = np.floor(x).astype(np.int32),np.floor(y).astype(np.int32)
    u,v = _smooth(0.,1.,x-i),_smooth(0.,1.,y-j)
    i0,i1,j0,j1 = i%512,(i+1)%512,j%512,(j+1)%512
    return (a[j0,i0]*(1.-u)+a[j0,i1]*u)*(1.-v)+(a[j1,i0]*(1.-u)+a[j1,i1]*u)*v


def _local(x,y,spec):
    x0,y0,w,h,angle = spec
    a = radians(angle)
    dx,dy = x-x0,y-y0
    return (cos(a)*dx+sin(a)*dy)/w,(-sin(a)*dx+cos(a)*dy)/h


def _patch(x,y,spec):
    u,v = _local(x,y,spec)
    return np.exp(-1.5*(u*u+v*v))


def _tint(rgb,weight,tone):
    for channel,t in zip(rgb,tone):
        channel += (t-channel)*weight


def _minerals(x,y,rgb):
    for spec,colour in zip(PROVINCES,((.439,.31,.191),(.491,.33,.166),(.438,.282,.15))):
        _tint(rgb,_patch(x,y,spec),colour)


def _basin(x,y,rock,rgb,z):
    """Low, washed-out silts. Some traces of a harder bed around the edge."""
    u,v = _local(x,y,BASIN)
    v = v + .16*np.sin(5.2*u)-.19*u*u
    rim = u*u + v*v + .095*rock
    flat = _smooth(1.16,-.15,rim)
    _tint(rgb,flat,(.466,.377,.262))
    z -= 32.*flat
    sandbar = _smooth(-1.,.5,rock-.15)*np.exp(-((rim-.67)/.22)**2)
    _tint(rgb,.56*sandbar,(.564,.453,.278))
    return rim,flat


def _rocks(x,y,rock,rgb,z,stone):
    for spec in OUTCROPS:
        m = _patch(x,y,spec)*_smooth(-1.05,.71,rock)
        _tint(rgb,m,(.228,.169,.134))
        z += 48.*m
        np.maximum(stone,m,out=stone)
    for spec in GRAVEL:
        m = _patch(x,y,spec)*_smooth(-1.2,.55,-rock)
        _tint(rgb,m,(.202,.159,.129))
        np.maximum(stone,.85*m,out=stone)


def _troughs(x,y,rgb,z):
    for spec in TROUGHS:
        m = _patch(x,y,spec)
        _tint(rgb,m,(.295,.265,.244))
        z -= 12.*m
    _tint(rgb,_patch(x,y,OXIDE),(.458,.169,.066))


def _fan_heads(x,y,rock):
    """Breaches cut into the ridges at the narrow ends of the deposits."""
    gap = np.zeros_like(x)
    for spec in FANS:
        u,v = _local(x,y,spec)
        core = (v-.027*rock-.05*np.sin(13.*u))/.125
        gap = np.maximum(gap,np.exp(-.88*core**2-14.*u*u))
    return gap


def _ridges(x,y,rock,rgb,z,stone,gap):
    """Low backs with breaks, a darker flank and a lip of pale sand."""
    prominence = np.zeros_like(x)
    bed = np.zeros_like(x)
    for spec in RIDGES:
        u,v = _local(x,y,spec)
        v = v - .38*u*u + .077*np.sin(7*u+v)
        body = np.exp(-1.8*u*u)*_smooth(-1.55,.17,rock)*(1.-.96*gap)
        crest = body*np.exp(-2.6*v*v)
        z += 30.*crest
        np.maximum(stone,.71*crest,out=stone)
        _tint(rgb,body*np.exp(-3.*(v+.25)**2),(.362,.214,.124))
        _tint(rgb,body*np.exp(-6.*(v-.38)**2),(.535,.392,.22))
        # Use the signed cross-section of the nearest back to locate smaller
        # lips of exposed rock in the shader. Worn-down hills at this
        # distance are visible chiefly by changes in tone.
        side = body*np.exp(-.73*v*v)
        bed = np.where(side>prominence,v,bed)
        np.maximum(prominence,side,out=prominence)
    m = _patch(x,y,EXPOSURE)*_smooth(-1.12,.55,-rock)*(1.-gap)
    _tint(rgb,m,(.266,.176,.117))
    np.maximum(stone,m,out=stone)
    return bed,prominence,m


def _sand(x,y,streak,rock,rgb,z):
    ripple = x*0.
    for spec in REACHES:
        u,v = _local(x,y,spec)
        m = _smooth(1.45,-.12,u*u+v*v-.28*streak+.11*rock)
        _tint(rgb,m,(.545,.410,.238))
        z += 13.*m
    for spec in TRACTS:
        ripple = np.maximum(ripple,_patch(x,y,spec))
    for spec in SCOURS:
        _tint(rgb,_patch(x,y,spec)*_smooth(-.9,.4,streak),(.736,.612,.384))
    _eastern_shoulder(x,y,streak,rock,rgb)
    return ripple


def _eastern_shoulder(x,y,streak,rock,rgb):
    """The thinned edge of the eastern reach exposes the grey supporting bed."""
    u,v = _local(x,y,REACHES[-1])
    shoulder = v + .86 + .23*np.sin(8.*u-.6) - .12*streak
    length = np.exp(-5.*(u-.05)**2)
    wash = np.exp(-2.55*(shoulder-.32)**2)*length*_smooth(-1.1,.38,streak-.3*rock)
    lag = np.exp(-5.*(shoulder+.48)**2)*length*_smooth(-.9,.42,.76*rock-streak)
    _tint(rgb,.68*lag,(.248,.227,.212))
    _tint(rgb,wash,(.637,.505,.286))


def _fans(x,y,rock,rgb,z):
    """Two dry fans. Coordinates radiate from each gap in the scarps."""
    along = np.zeros_like(x)
    angle = np.zeros_like(x)
    weight = np.zeros_like(x)
    for spec in FANS:
        u,v = _local(x,y,spec)
        mouth = v/np.maximum(.16,u+.165) - .31*(u-.21)**2 + .052*rock
        lip = .82+.11*np.cos(7*mouth)+.133*rock-.21*mouth
        stain = _smooth(-.11,.19,u)*_smooth(lip+.196,lip-.245,u)*_smooth(.98,.41,np.abs(mouth))
        _tint(rgb,stain*(.54+.314*np.cos(7*mouth+rock)),(.72,.565,.405))
        z += 5.*stain
        # Keep azimuth interpolating smoothly even across the soft margins.
        best = (u-.44)**2 + v*v < 2.
        along[best],angle[best] = u[best],mouth[best]
        np.maximum(weight,stain,out=weight)
    return along,angle,weight


def _wind(x,y,u,v,drift,shelf):
    """Veer locally without a tile or a seam in either wind direction."""
    turn = 1.5*np.sin(u/17.) + 1.8*np.sin(v/13.+u/23.) + .54*shelf
    for cx,cy,width,height,degrees in VEERS+BENDS:
        a,b = _local(x,y,(cx,cy,width,height,30.))
        turn -= width*a*sin(radians(degrees))*np.exp(-a*a-b*b)
    sea = np.zeros_like(x)
    for spec in BELTS:
        m,n = _local(x+.8*drift,y+.67*shelf,spec)
        mobile = m*m + (n-.19*np.sin(5.*m)-.11*drift)**2
        np.maximum(sea,_smooth(1.31,-.17,mobile),out=sea)
    return u+.6*drift, v+turn, sea


def _deflation(x,y,drift,shelf,comb,rock):
    """Long upwind shoulders and sparse surviving outliers.

    Preserve the *distance* into the bed for the shader. The chips at a
    scarp and the lines of silt at the foot are too small for the mesh.
    """
    # A common deflection keeps the two sides of the gullies in register.
    a = x + .74*drift + .42*rock
    b = y + .81*shelf - .22*rock + .27*comb
    pavement = np.zeros_like(x)
    for i,cluster in enumerate(LAGS):
        for spec in cluster:
            u,v = _local(a,b,spec)
            # Fan apart towards the lee and curl around the larger lobes.
            d = (v + .42*u*u + .13*np.sin(6.5*u+i))*(1.+.22*np.clip(u,-1.,1.))
            outline = 1. - .58*(u*u+d*d)
            np.maximum(pavement,outline,out=pavement)
    chalk = np.zeros_like(x)
    for i,spec in enumerate(PALE):
        u,v = _local(.42*a+.58*x,.48*b+.52*y,spec)
        d = v + .31*np.sin(5*u+i) - .58*u*u
        np.maximum(chalk,1. - .61*(u*u+d*d),out=chalk)
    # Fine reddish older beds show at the edges of the gravel.
    weather = _smooth(-1.26,1.39,.72*rock-.47*drift+.68*comb)
    pavement += np.minimum(1.,pavement*4.)*(.123*rock + .082*comb)
    chalk -= np.minimum(1.,chalk*4.)*(.13*comb + .084*rock)
    # The broken eastern crust disappears under windblown fines. Expose
    # a few irregular fingers amongst larger areas of buried material.
    thin = _smooth(-58.,15.,x)
    dust = _smooth(-1.36,.41,.95*comb+.46*drift-.35*rock)
    pavement *= (.96-.21*thin)*(.69+.31*dust)
    return pavement, chalk, weather


def _geography(x,y):
    """A few dry ergs cross a subdued weathered stony plain."""
    # Deflect the long limbs of the deposits together. Shorter, anisotropic
    # fields terminate a run or split it before it becomes a continuous rule.
    u,v = .87*x+.5*y,.87*y-.5*x
    drift = _noise(u/19,v/15,1)+.27*_noise(x/7,y/6,2)
    shelf = _noise(x/10,y/14,3)+.21*_noise(u/6,v/3,4)
    comb = _noise(u/6,v/1.8,7)+.55*_noise(u/3,v/.92,8)
    rock = _noise((x+y)/4,(y-x)/4,10)+.55*_noise(x/1.26,y/1.26,11)
    a,b = x+1.25*drift+.42*rock, y+1.56*shelf+.34*comb+.29*rock
    rgb = [np.full_like(x,c) for c in SAND]
    z = 6.*drift + 4.*shelf + 1.7*rock
    stone = np.zeros_like(x)
    _minerals(a,b,rgb)
    rim,flat = _basin(a,b,rock,rgb,z)
    _rocks(a,b,rock,rgb,z,stone)
    _troughs(a,b,rgb,z)
    gap = _fan_heads(x,y,rock)
    formation = _ridges(a,b,rock,rgb,z,stone,gap)
    dunes = _sand(a,b,comb,rock,rgb,z)
    fan = _fans(x,y,rock,rgb,z)
    fetch = _smooth(-1.45,.46,.67*shelf-.6*drift+.27*rock)
    for c in rgb:
        c *= np.clip(1.+(.016+.037*fetch)*comb+.026*rock+.043*drift, .77, 1.23)
    wind = _wind(x,y,u,v,drift,shelf)
    # The younger trains gather in the lee of the old sand backs.
    dunes = np.maximum(dunes,.88*wind[2]*_smooth(-1.45,.87,comb+.52*drift))
    hardpan = _smooth(-.92,1.6,comb-.45*rock)
    reg = _deflation(x,y,drift,shelf,comb,rock)
    return z, rgb, wind, (dunes,stone,hardpan), formation, fan, (rim,flat,fetch), reg


# In the low part of the wide port view, the creases of the stony ground
# resolve at 20–40 m. Bake the weathering of this one stretch. It is small
# enough to store within the material, and bends with the rest of the sheet.
SILT_UV = 'LAND_SiltUV'
SILT_MAP = 'LAND_Dry deposits'
SILT_SHAPE = (1152, 544)
SILT_CENTER = (-65.,24.)
PITCH_KM = .025
STRIKE = 24.


def _bilerp(a,x,y):
    """Sample a regular local grid in floating pixel coordinates."""
    i,j = np.floor(x).astype(np.int32),np.floor(y).astype(np.int32)
    u,v = x-i.astype(np.float32),y-j.astype(np.float32)
    lo = a[j,i]*(1.-u)+a[j,i+1]*u
    hi = a[j+1,i]*(1.-u)+a[j+1,i+1]*u
    return lo*(1.-v)+hi*v


def _blur(a):
    """One pixel wide softening of an imprint on the wall of a gully."""
    for axis in (0,1):
        a = (np.roll(a,-1,axis)+2.*a+np.roll(a,1,axis))*.25
    return a


def _accumulation(z):
    """Downhill transport during rare rains. Two paths per cell, split
    by the local aspect. Only traces of fine mineral deposits survive.
    """
    dy,dx = np.gradient(_blur(z))
    width = z.shape[1]
    sx = np.where(dx<0.,1,-1).astype(np.int32)
    sy = np.where(dy<0.,1,-1).astype(np.int32)*width
    xx,yy = abs(dx),abs(dy)
    across = xx>yy
    dominant = np.maximum(xx,yy)
    a = np.arange(z.size,dtype=np.intp).reshape(z.shape)
    axial = np.clip(a+np.where(across,sx,sy),0,z.size-1).ravel()
    diagonal = np.clip(a+sx+sy,0,z.size-1).ravel()
    # Water sinks into the ground before reaching the end of the slope.
    fraction = np.minimum(xx,yy)/(dominant+.0001)
    runoff = .969*_smooth(.008,.166,dominant)
    runoff[[0,-1],:] = 0.
    runoff[:,[0,-1]] = 0.
    wa = (runoff*(1.-fraction)).ravel().astype(np.float64)
    wb = (runoff*fraction).ravel().astype(np.float64)
    mass = np.ones(z.size)
    for _ in range(32):
        mass = (1.+np.bincount(axial,mass*wa,minlength=z.size)
                  +np.bincount(diagonal,mass*wb,minlength=z.size))
    return mass.reshape(z.shape).astype(np.float32)*runoff


def _weathering(xs,ys,height,stone,lag,flat):
    """Local catchments over the relief of this mesh. Store only colour ratios."""
    w,h = SILT_SHAPE
    co,si = cos(radians(STRIKE)),sin(radians(STRIKE))
    qx,qy = np.meshgrid((np.arange(w,dtype=np.float32)+.5-w*.5)*PITCH_KM,
                        (np.arange(h,dtype=np.float32)+.5-h*.5)*PITCH_KM)
    x,y = SILT_CENTER[0]+co*qx-si*qy, SILT_CENTER[1]+si*qx+co*qy
    i = np.interp(x,xs,np.arange(len(xs))).astype(np.float32)
    j = np.interp(y,ys,np.arange(len(ys))).astype(np.float32)
    def interp(data):
        return _bilerp(data.reshape(len(ys),len(xs)).astype(np.float32),i,j)
    # Sub-grid relief is roughest at the edge of exposed rock.
    reg = interp(np.maximum(lag,stone))
    chalk = interp(flat)
    z = interp(height)+reg*12.-chalk*7.
    rng = np.random.default_rng(SEED+103)
    rough = np.zeros_like(z)
    for span,amplitude in ((83,4.),(42,2.45),(19,1.35),(10,.76),(5,.41),(2,.21)):
        a = rng.standard_normal((2+h//span,2+w//span),dtype=np.float32)
        rough += amplitude*_bilerp(a,(qx/PITCH_KM+w*.5)/span,(qy/PITCH_KM+h*.5)/span)
    rough = _blur(rough)
    z += (.61+.87*reg)*rough
    trace = _accumulation(z)
    wash = _smooth(9.,74.,_blur(trace))
    fine = _smooth(6.,43.,trace)
    # A little pale material left along the broken margins, a dark
    # abrasion band outside it. Keep the deep sand almost clear.
    bed = .38*wash+.62*_blur(fine)
    rim = _blur(_blur(_blur(bed)))
    relief = np.clip(rough*.118,-.83,.79)
    # The weathering front recedes in small steps on harder layers.
    # Leave the paths fringed and intermittently buried in fine material.
    chipped = _smooth(.54,.224,abs(relief-.13))
    split = _smooth(.16,.04,abs(relief-.31))
    # Shallow deposits almost disappear beneath the young sand.
    # Preserve a few long, broken runs on the more exposed shoulders.
    remnant = _smooth(-.43,.68,.72*reg-.67*chalk+.54*relief)
    fresh = (.584*bed-.405*rim)*(.44+.59*remnant)
    fresh += .096*relief + .118*split-.067*chipped
    width = _smooth(.498,.318,np.maximum(abs(qx)/(w*PITCH_KM),abs(qy)/(h*PITCH_KM)))
    bare = _smooth(.024,.73,reg+.43*chalk+.17*relief)
    weight = width*(.119+.881*bare)
    rgb = np.ones((h,w,4),np.float32)
    # 127 is exactly neutral at the perimeter and everywhere outside.
    for k,gain in enumerate((.74,.99,1.33)):
        rgb[:,:,k] = np.clip(127./255.+gain*.5*weight*fresh,0.,1.)
    im = bpy.data.images.new(SILT_MAP,width=w,height=h,alpha=False,float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(rgb.ravel())
    im.update()
    im.pack()


def _catchment_coordinates(x,y):
    u,v = _local(x,y,(*SILT_CENTER,SILT_SHAPE[0]*PITCH_KM,SILT_SHAPE[1]*PITCH_KM,STRIKE))
    return u+.5,v+.5,x*0.


def _receiver(collection):
    cx,cy = base.LAND_CENTER
    sx,sy = base.LAND_SIZE
    xs,ys = _axis(cx,sx,X_DETAIL), _axis(cy,sy,Y_DETAIL)
    xs[np.argmin(abs(xs))],ys[np.argmin(abs(ys))] = 0.,0.
    nx,ny = len(xs),len(ys)
    x,y = (a.ravel() for a in np.meshgrid(xs,ys))
    z, rgb, wind, masks, formation, fan, pan, reg = _geography(x,y)
    z -= z[np.argmin(x*x+y*y)]
    _weathering(xs,ys,z,masks[1],reg[0],reg[1])
    vertices = [base.geo(1000.*a,1000.*b,base.ASL+h) for a,b,h in zip(x,y,z)]
    quads = [(p,p+1,p+nx+1,p+nx) for j in range(ny-1) for p in range(j*nx,(j+1)*nx-1)]
    me = bpy.data.meshes.new('LAND_Sahara')
    me.from_pydata(vertices,[],quads)
    me.polygons.foreach_set('use_smooth',np.ones(len(quads),dtype=bool))
    for label,cols in ((PIGMENT,rgb),(BEDDING,wind),(STRUCTURE,masks),
                       (STRATA,formation),(FAN,fan),(PAN,pan),(REG,reg),
                       (SILT_UV,_catchment_coordinates(x,y))):
        attr = me.attributes.new(label,'FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',np.column_stack(cols).astype(np.float32).ravel())
    me.update()
    obj = bpy.data.objects.new('LAND_Mauritania',me)
    collection.objects.link(obj)
    obj.parent = base.earth()
    # Camera and glossy paths see the land. Skip diffuse feedback and
    # shadow casting by this low sheet. It still receives the SUN.
    obj.visible_diffuse = False
    obj.visible_shadow = False
    obj.visible_volume_scatter = False
    return obj


class _Nodes(shared._Graph):
    def node(self,kind,col,label=None):
        n = super().node(kind,col,label)
        if kind in ('MapRange','TexGabor','Attribute','NewGeometry','TexImage'):
            self.heights[col] -= 128.
        elif kind == 'VectorMath':
            self.heights[col] -= 46.
        return n

    def smooth(self,a,b,x,lo,hi,col,label=None):
        n = self.node('MapRange',col,label)
        n.interpolation_type='SMOOTHSTEP'
        return self.bind(n,[(0,x),(1,a),(2,b),(3,lo),(4,hi)])

    def mix(self,t,a,b,col,label=None):
        n = self.node('MixRGB',col,label)
        def rgba(v): return (*v,1.) if isinstance(v,tuple) else v
        return self.bind(n,[(0,t),(1,rgba(a)),(2,rgba(b))])

    def attr(self,name,col=0):
        n = self.node('Attribute',col,name)
        n.attribute_name = name
        return n.outputs['Vector']

    def noise(self,v,along,across,col,label,detail=3.,rough=.56):
        p = self.vec('MULTIPLY',v,(1./along,1./across,0.),col)
        n = self.node('TexNoise',col+1,label)
        n.noise_dimensions='2D'
        return self.bind(n,[('Vector',p),('Scale',1.),('Roughness',rough),('Detail',detail)])

    def gabor(self,v,scale,freq,angle,anisotropy,col,label):
        n = self.node('TexGabor',col,label)
        n.gabor_type='2D'
        return self.bind(n,[(0,v),(1,scale),(2,freq),(3,anisotropy),(4,radians(angle))])

    def muladd(self,x,y,z,col):
        n = self.node('Math',col)
        n.operation = 'MULTIPLY_ADD'
        return self.bind(n,[(0,x),(1,y),(2,z)])

    def profile(self,x,steps,col,name):
        # ColorRamp clips below zero, so carry a signed slope as a biased value.
        bias = min(0.,min(b for a,b in steps))
        result = self.ramp(x,[(a,(b-bias,)*3) for a,b in steps],col,name)
        return self.math('ADD',result,bias,col+1) if bias else result


def _crests(g,p,thickness,sheet,warp,pavement):
    """Long, sand-starved backs with lower transverse ripples in their lee."""
    local = g.vec('SCALE',pavement.node.outputs['Color'],.146,6)
    flow = g.vec('ADD',p,local,7)
    run = g.vec('MULTIPLY',flow,(.57,1.,0.),8)
    ribs = g.gabor(run,.65,2.66,81.,.91,9,'Long ridges')
    # Phase gives one asymmetric face per crest. Where trains fork the
    # amplitude falls to zero, leaving a soft gap.
    backs = g.profile(ribs.node.outputs['Phase'],[(0.,-.015),(.23,-.018),
                      (.47,.022),(.61,.124),(.64,.161),(.70,-.159),
                      (.76,-.115),(.9,-.041),(1.,-.015)],10,'Slip faces')
    intact = g.smooth(.018,.265,ribs.node.outputs['Intensity'],0.,1.,10,'Joined crests')
    crests = g.math('MULTIPLY',backs,intact,12)
    # A crossing wind moves the smaller ridges. Its sand peters out at
    # the high shoulder and collects in streaks over the flatter tracts.
    cross = g.gabor(flow,2.15,3.14,28.,.76,8,'Old transverse rows')
    broken = g.profile(cross,[(0.,-.055),(.32,-.04),(.46,-.077),(.536,.051),
                               (.566,.112),(.61,.068),(.74,.01),(1.,.0)],9,'Crosswind')
    cover = g.smooth(.405,.595,sheet,.03,1.,7,'Sand cover')
    shelter = g.smooth(.325,.58,ribs,.32,1.08,10,'Sheltered slopes')
    small = g.math('MULTIPLY',broken,cover,10)
    remnants = g.math('MULTIPLY',small,shelter,11)
    length = g.muladd(cover,-.8,1.05,8)
    relief = g.muladd(length,crests,remnants,13)
    gate = g.smooth(.012,.82,thickness,.0,1.,7,'Only in deep sand')
    # The leeward side of a bend has a few kilometres of bare floor.
    swept = g.smooth(.34,.546,warp,.02,1.,7,'Swept floor')
    ridged = g.math('MULTIPLY',gate,swept,8)
    fade = g.smooth(.358,.57,pavement,.14,1.35,8,'Scoured tips')
    coverage = g.math('MULTIPLY',ridged,fade,10)
    return g.math('MULTIPLY',coverage,relief,14)


def _long_sand(g,wind,warp,sheet,fine,broken):
    # Narrow slip faces on broad, low longitudinal ridges. Use the phase
    # only where coherent. At the bifurcations and blown ends, the dunes
    # should dissolve into the neighbouring sand.
    flow = g.node('SeparateXYZ',1)
    g.bind(flow,[(0,wind)])
    extent = flow.outputs[2]
    displacement = g.vec('SCALE',warp.node.outputs['Color'],.51,3)
    # The rougher old surface beneath the fine sand controls small
    # deflections along the upper lip. In a bare patch a ridge can end.
    lee = g.vec('SCALE',broken.node.outputs['Color'],.133,7)
    bend = g.vec('ADD',displacement,lee,8)
    direction = g.vec('ADD',wind,bend,9)
    train = g.vec('MULTIPLY',direction,(.437,1.,0.),10)
    dunes = g.gabor(train,.269,3.07,86.,.834,11,'Long sand backs')
    face = g.profile(dunes.node.outputs['Phase'],[(.0,-.032),(.155,-.028),
                 (.372,.019),(.492,.078),(.563,.126),(.61,.219),(.628,.287),
                 (.656,-.311),(.726,-.218),(.791,-.105),(.88,-.046),(1.,-.032)],
                 12,'Broad windward slope and slip')
    branches = g.smooth(.084,.305,dunes.node.outputs['Intensity'],0.,1.,12,'Long forks')
    coherent = g.math('MULTIPLY',branches,extent,13)
    stranded = g.smooth(.601,.361,broken,.24,1.29,7,'Migrating sand')
    mobile = g.smooth(.353,.58,sheet,.034,1.15,7,'Fading ends')
    drift = g.math('MULTIPLY',stranded,mobile,8)
    light = g.muladd(fine,1.21,face,15)
    width = g.math('MULTIPLY',coherent,drift,14)
    return g.muladd(light,width,fine,16)


def _interdunes(g,p,sand,sheet,pavement):
    """Older, warmer sand showing where the mobile sheet is thin."""
    buried = g.noise(p,4.8,1.13,5,'Old sand beds',3.5,.55)
    streaked = g.muladd(sheet,.31,buried,7)
    grain = g.muladd(pavement,.32,streaked,8)
    # A distinct lip at the upwind limit of the sheet. The deepest
    # pockets are cooler grey gravel where both sands have been stripped.
    exposed = g.profile(grain,[(0.,1.),(.56,.95),(.65,.74),(.691,.83),
                                  (.721,.23),(.739,0.),(.755,.18),(.79,.0),
                                  (1.,0.)],9,'In the gaps')
    pockets = g.math('MULTIPLY',sand,exposed,10)
    gravel = g.smooth(.527,.666,grain,.93,.0,9,'Clean deflation')
    tone = g.mix(gravel,(.933,.758,.643),(.59,.622,.891),10,'Gravel patches')
    return g.mix(pockets,(1.,1.,1.),tone,11,'Weathered sand')


def _strata(g,wind):
    bedding = g.node('SeparateXYZ',1)
    g.bind(bedding,[(0,g.attr(STRATA))])
    level,coverage,exposed = bedding.outputs
    # Weathering cuts across the layers, yielding discontinuous dark bands
    # inset in a broader, softer slope. Harden just one exposed contact.
    gullies = g.noise(wind,.79,1.23,2,'Gullies',4.2,.53)
    fold = g.muladd(level,.37,.306,2)
    cut = g.muladd(gullies,.36,fold,4)
    rust = g.profile(cut,[(0.,0.),(.205,.0),(.245,-.055),(.275,-.045),
                 (.28,.062),(.338,.04),(.375,-.19),(.422,-.145),
                 (.455,.099),(.482,.09),(.57,0.),(.602,-.08),
                 (.656,.015),(.79,0.),(1.,0.)],5,'Ferric contact')
    patina = g.smooth(.39,.535,gullies,-.214,.085,5)
    edge = g.math('MULTIPLY',exposed,patina,6)
    return g.muladd(rust,coverage,edge,7)


def _alluvium(g,wind):
    uv = g.attr(FAN)
    broad = g.node('SeparateXYZ',1)
    g.bind(broad,[(0,uv)])
    wash = g.noise(wind,.68,1.06,1,'Eroded patches',3.,.54)
    # Split the sun-bleached deposits with smaller outwash lobes.
    # Angle is the cross-stream coordinate, so the streaks splay naturally.
    d = g.vec('SCALE',wash.node.outputs['Color'],.132,3)
    coords = g.vec('ADD',uv,d,4)
    spokes = g.noise(coords,.265,.144,5,'Silt fingers',3.8,.57)
    dust = g.noise(coords,.155,.044,5,'Fluvial braids',2.6,.54)
    split = g.muladd(dust,.51,spokes,7)
    deposits = g.profile(split,[(0.,-.08),(.58,-.127),(.635,-.04),(.662,.05),
                        (.702,.145),(.738,-.117),(.775,-.085),(.792,.029),
                        (.848,.234),(.875,.13),(.92,.072),(1.,.07)],8,'Alluvial lobes')
    broken = g.smooth(.294,.606,wash,.154,1.115,5,'Buried channels')
    laid = g.math('MULTIPLY',broken,broad.outputs[2],6)
    # Successive outwash lobes overrun each other. Where a younger
    # finger cuts through the apron it reveals older coarse material.
    arm = g.muladd(wash,.198,broad.outputs[1],4)
    finger = g.muladd(arm,.61,.44,5)
    tongues = g.profile(finger,[(0.,.0),(.144,-.03),(.213,-.061),(.255,.085),
                        (.358,.052),(.38,-.192),(.416,-.173),(.449,.091),
                        (.518,.136),(.557,-.115),(.562,.052),(.59,.123),
                        (.693,.08),(.725,-.112),(.87,-.042),(1.,.0)],6,'Buried lobes')
    combined = g.muladd(deposits,1.13,tongues,10)
    return g.math('MULTIPLY',combined,laid,11)


def _scarps(g,p,stone,hardpan):
    """The broken rim of a low plateau and a separate pale exposure."""
    band = g.noise(p,1.18,.76,5,'Flaking rock',4.2,.62)
    shards = g.noise(p,.37,.23,5,'Scree',2.,.67)
    cuts = g.muladd(stone,.47,band,7)
    ledges = g.profile(cuts,[(0.,1.),(.60,1.),(.658,1.09),(.68,.87),
                       (.715,.95),(.768,.96),(.792,1.055),(.814,.81),
                       (.837,.84),(.889,.895),(1.,.82)],8,'Old beds')
    grain = g.profile(shards,[(0.,-.152),(.42,-.111),(.458,-.138),(.514,-.008),
                              (.587,.118),(.65,.098),(.715,-.122),(1.,-.22)],8,'Rock fragments')
    broken = g.muladd(grain,hardpan,ledges,9)
    # Where hard outcrops have shed an apron of chips, distinguish the
    # exposed bands of harder, less yellow rock from the sand below.
    foot = g.smooth(.02,.55,stone,.0,1.,8)
    banding = g.profile(cuts,[(0.,.0),(.6,.015),(.677,.05),(.696,.96),
                     (.726,.255),(.755,.12),(.802,.84),(.84,.44),(.87,.31),
                     (1.,.68)],8,'Pavement')
    fresh = g.mix(banding,(1.,1.,1.),(.708,.814,1.02),9)
    # Thin beds break into long chips toward the foot of the outcrop.
    # Half buried in loose sand, only isolated clusters are left visible.
    ribs = g.noise(p,.09,.32,6,'Gully walls',2.4,.6)
    cut = g.muladd(shards,.53,ribs,8)
    lip = g.profile(cut,[(0.,-.155),(.631,-.174),(.677,.12),
                    (.717,.089),(.809,-.158),(.851,-.165),(.899,.13),
                    (1.,.057)],9,'Abrasion')
    flaky = g.muladd(lip,banding,broken,10)
    beds = g.vec('SCALE',fresh,flaky,11)
    return g.mix(foot,(1.,1.,1.),beds,12,'Surface breaks')


def _silts(g,p):
    """Faint discontinuous margins. Dust resolves the larger ones only."""
    floor = g.node('SeparateXYZ',1)
    g.bind(floor,[(0,g.attr(PAN))])
    height,plain,streaks = floor.outputs
    wash = g.noise(p,2.1,1.6,5,'Silt patches',4.,.605)
    terrace = g.muladd(wash,.22,height,7)
    steps = g.profile(terrace,[(0.,.02),(.27,.01),(.375,-.065),
                        (.396,.01),(.447,.032),(.504,-.02),(.553,-.012),
                        (.565,.052),(.622,.019),(.727,-.04),(.795,.02),
                        (.833,.001),(1.,0.)],8,'Relict margin')
    stain = g.smooth(.34,.64,wash,-.085,.098,7)
    ledges = g.math('MULTIPLY',streaks,steps,10)
    return g.muladd(plain,stain,ledges,11), streaks


def _old_ground(g,p,wind,broken,sheet,hardpan,beds):
    """Cut the irregular edges of the old stone and the pale flats underneath.

    Small pale fines sit in the lows. On the shallow slope a few resistant
    ledges hold an apron of dark material, combed through with lighter sand.
    """
    depth,pan,age = beds
    rills = g.noise(wind,.81,1.76,2,'Cuts across the hardpan',4.5,.58)
    worn = g.noise(p,1.98,.86,5,'Pavement remnants',4.2,.59)
    etched = g.muladd(rills,.56,worn,7)
    split = g.muladd(broken,.53,etched,8)
    shift = g.muladd(split,.735,-.754,9)
    level = g.math('ADD',depth,shift,10)
    outer = g.smooth(.18,.69,level,0.,1.,11,'Gravel skirt')
    face = g.profile(level,[(0.,0.),(.19,0.),(.225,.08),(.27,.032),
                    (.379,.23),(.427,.36),(.453,.065),(.487,.1),(.536,.67),
                    (.577,.538),(.641,.721),(.69,.413),(.73,.377),(.793,.822),
                    (.915,.957),(1.,.85)],11,'Split tongues')
    veil = g.smooth(.335,.63,sheet,.96,.35,7,'Sand in the lee')
    dark = g.math('MULTIPLY',face,veil,12)
    edge = g.mix(age,(.48,.584,.73),(.655,.5,.46),7,'Old crust and iron')
    hot = g.mix(outer,(1.,1.,1.),(1.02,.926,.855),12,'Ferric apron')
    stone = g.mix(dark,hot,edge,13,'Exposed stone')
    # Narrow terraces around the salt-encrusted fines, broken on the
    # windward side by fingers of sand. Keep these much paler than yellow.
    chalk = g.muladd(sheet,.48,pan,7)
    rim = g.muladd(worn,.50,chalk,8)
    high = g.muladd(rim,.712,-.264,9)
    bleached = g.profile(high,[(0.,0.),(.199,.0),(.244,.17),(.27,.025),
                    (.32,.08),(.34,.286),(.37,.083),(.45,.157),(.47,.35),
                    (.51,.271),(.58,.72),(.72,.892),(.85,.827),(1.,.82)],10,'Dry crust')
    silt = g.muladd(hardpan,.47,.46,7)
    clear = g.math('MULTIPLY',bleached,silt,11)
    return g.mix(clear,stone,(1.32,1.48,1.69),14,'Pale margin')


def _deposit(g):
    wind = g.attr(BEDDING)
    splits = g.node('SeparateXYZ',1)
    g.bind(splits,[(0,g.attr(STRUCTURE))])
    sand,stone,hardpan = splits.outputs
    warp = g.noise(wind,2.05,1.22,1,'Buffeted edges',3.,.40)
    shift = g.vec('SCALE',warp.node.outputs['Color'],.69,3)
    p = g.vec('ADD',wind,shift,4)
    sheet = g.noise(p,2.25,.47,5,'Long blown leads')
    swath = g.smooth(.30,.67,sheet,-.067,.071,7)
    # Bare tongues have the same deflated stone as the older scarps.
    bare = g.node('SeparateXYZ',1)
    g.bind(bare,[(0,g.attr(REG))])
    flake = g.smooth(.26,.928,bare.outputs[0],0.,.508,2,'Fragments on gravel')
    stone = g.math('MAXIMUM',stone,flake,3)
    ledge = _scarps(g,p,stone,hardpan)
    strata = _strata(g,wind)
    silt = _alluvium(g,wind)
    broken = g.noise(p,.38,.24,5,'Ancient deflation',3.8,.61)
    crest = _crests(g,p,sand,sheet,warp,broken)
    plain,fetch = _silts(g,p)
    tongues = g.noise(p,.96,.168,5,'Sand tongues',3.,.60)
    lines = g.smooth(.47,.58,tongues,-.054,.061,7)
    paving = g.profile(broken,[(0.,.955),(.39,.942),(.452,.97),(.508,.995),
                    (.564,1.04),(.593,.997),(.63,1.011),(1.,1.015)],7,'Winnowed hollows')
    hard = g.vec('SCALE',ledge,paving,13)
    brushed = g.muladd(lines,hardpan,swath,8)
    stroke = g.math('MULTIPLY',brushed,fetch,9)
    layers = g.math('ADD',strata,silt,12)
    eroded = g.math('ADD',stroke,layers,13)
    flutes = _long_sand(g,wind,warp,sheet,crest,broken)
    # Break the wind lines at the first fingers of rock.
    clear = g.smooth(.025,.48,stone,1.08,.04,5,'Starved of sand')
    cover = g.muladd(flutes,clear,eroded,17)
    undercoat = g.vec('ADD',hard,plain,14)
    fleck = g.vec('ADD',cover,undercoat,18)
    finish = g.muladd(stone,.27,.29,4)
    stain = _interdunes(g,p,sand,sheet,broken)
    pigment = g.vec('MULTIPLY',g.attr(PIGMENT),stain,12)
    ground = _old_ground(g,p,wind,broken,sheet,hardpan,bare.outputs)
    deposits = g.node('TexImage',8,'Old silt in the gravel')
    deposits.image = bpy.data.images[SILT_MAP]
    deposits.extension = 'EXTEND'
    bends = g.vec('MULTIPLY',broken.node.outputs['Color'],(.00295,.0059,.0),6)
    uv = g.vec('ADD',g.attr(SILT_UV),bends,7)
    stains = g.bind(deposits,[(0,uv)])
    ratio = g.vec('SCALE',stains,255./127.,9)
    exposed = g.vec('MULTIPLY',ratio,pigment,13)
    basecoat = g.vec('MULTIPLY',exposed,ground,15)
    ratio = g.vec('MULTIPLY',basecoat,fleck,19)
    return g.vec('MAXIMUM',ratio,(.03,.025,.016),20), finish


def _transmission(g, r, partial):
    """Long slant paths resolve less, especially across the lowest 2 km."""
    # Colour carried by light reflected off the desert and scattered back
    # from just above the plain. This falls off more slowly than fine relief.
    detail = g.smooth(24500.,119000.,r,1.,0.,10,'Limit of resolution')
    path = g.smooth(21500.,125000.,r,0.,1.,10,'Slant path')
    depth = g.math('MULTIPLY',r,-AIR_EXTINCTION,10)
    transmit = g.math('EXPONENT',depth,0.,12)
    # Leave a little direct sunlight in the east even at contact.
    incident = g.math('POWER',partial,.72,10)
    fine = g.smooth(0.,.035,partial,.245,1.,10,'Last seconds')
    dusk = g.math('MULTIPLY',incident,fine,11)
    residual = g.smooth(0.,.083,partial,.165,.423,10,'Clearing shadows')
    local = g.muladd(dusk,1.54,residual,12)
    textures = g.smooth(.0,.089,partial,.52,1.,11,'After the light')
    detail = g.math('MULTIPLY',detail,textures,12)
    return detail, path, dusk, g.math('MULTIPLY',local,transmit,13)


def _far_ground(g,r,fade,dusk,sky,distant):
    """Unresolved sand gives way to backlit, uneven haze at grazing angles."""
    # Long, shallow variations in the dust column follow the same country
    # as the visible stripes below. Only modulate the residual air colour.
    wind = g.attr(BEDDING,9)
    fetch = g.noise(wind,26.,16.,10,'Long slant through dust',3.6,.56)
    trail = g.noise(wind,11.8,7.1,10,'Dust scoured from flats',3.2,.6)
    lift = g.smooth(.425,.63,trail,-.06,.082,12)
    gust = g.math('ADD',fetch,lift,13)
    variation = g.smooth(.294,.72,gust,.892,1.112,14)
    loss = g.smooth(38000.,137000.,r,0.,1.,11,'Low air')
    glow = g.mix(sky,*HORIZON_AIR,12,'Light through distant dust')
    haze = g.mix(loss,distant,glow,13,'Colour at grazing incidence')
    change = g.smooth(27500.,89500.,r,0.,1.,11,'Unresolved dust')
    filaments = g.vec('SCALE',haze,variation,15)
    filaments = g.mix(change,haze,filaments,16)
    # At both extremes the handoff is fixed by E_Field. Haze returns
    # a little more light on long paths during the partial phase.
    windows = g.smooth(.3,.7,gust,.30,.76,15,'Clearer intervals')
    # At the end the land is nearly gone. The last return in the
    # atmosphere is patchy where the column below the rim is shallower.
    slant = g.muladd(windows,.294,.366,17)
    # Very long lit paths merge early in the haze.
    tail = g.mix(dusk,slant,(.51,.51,.51),18,'Last illuminated column')
    power = g.muladd(dusk,windows,tail,19)
    fog = g.math('POWER',fade,power,20)
    return filaments,fog,variation


def _material():
    g = _Nodes('LAND_EMIT_Dusty sandstone')
    g.mat.cycles.emission_sampling='NONE'
    ore,finish = _deposit(g)
    # Separate the field and air nodes above the geological controls.
    g.heights[9] = 2950.
    g.heights.update({col:5600. for col in range(10,18)})
    g.heights.update({col:2300. for col in range(18,29)})
    field = base.field(g.tree)
    field.location = (2340.,4700.)
    sky,partial,r,fade = (field.outputs[k] for k in ('Sky','Partial','Range','Fade'))
    early_slope = g.smooth(.77,1.,partial,.7,.485,10,'Suspended dust')
    late_slope = g.smooth(.02,.31,partial,2.7,0.,10,'Loss of indirect warmth')
    scatter = g.math('ADD',early_slope,late_slope,11)
    sky = g.math('POWER',sky,scatter,11)
    detail,path,dusk,transmit = _transmission(g,r,partial)
    # One diffuse lobe receives both actual bank shadows and filtered sun.
    # The camera sees the reflected component through increasingly thick dust.
    grain = g.mix(detail,SAND,ore,21,'Surface under dust')
    shade = g.mix(sky,(.303,.426,1.052),(1.,1.,1.),12,'Indirect blue')
    basecolour = g.vec('MULTIPLY',grain,shade,22)
    surface = g.vec('SCALE',basecolour,transmit,23)
    diffuse = g.bind(g.node('BsdfDiffuse',24,'Moving cloud shadows'),[(0,surface),(1,finish)])
    # No second projected shadow. Only the common E_Field drives the air.
    early = g.mix(sky,*OCHRE,12,'Yellow light')
    distant = g.mix(sky,*FAR_AIR,12,'Unresolved flats')
    haze,fog,variation = _far_ground(g,r,fade,dusk,sky,distant)
    scattered = g.mix(path,early,haze,17)
    umber = g.mix(sky,*UMBER,13,'Umber')
    wisps = g.vec('SCALE',umber,variation,15)
    late = g.mix(path,umber,wisps,16,'Long path at totality')
    transmitted = g.mix(dusk,late,scattered,18,'Scattered radiance')
    incoming = g.node('NewGeometry',11).outputs['Incoming']
    # First-order approximation of the forward bias of the low dusty air.
    # Use the actual viewing direction so it follows replacement lenses too.
    cosine = g.vec('DOT_PRODUCT',incoming,tuple(-base.SUN_RAY),12)
    phase = g.muladd(cosine,.78,1.27,13)
    airlight = g.vec('SCALE',transmitted,phase,19)
    reflected = g.vec('DIVIDE',grain,SAND,22)
    # Clearer low sightlines retain a little more of the warm reflected
    # component. Long paths are dominated by air.
    spill = g.smooth(25000.,95000.,r,.42,.23,18,'Near reflection')
    tone = g.mix(spill,(1.,1.,1.),reflected,23,'Diffuse colour bleed')
    colour = g.vec('MULTIPLY',airlight,tone,24)
    air = g.bind(g.node('Emission',25,'Near air'),[(0,colour),(1,1.)])
    land = g.bind(g.node('AddShader',26),[(0,diffuse),(1,air)])
    clear = g.node('BsdfTransparent',26).outputs[0]
    g.to_surface(g.bind(g.node('MixShader',27,'To the common horizon'),
                        [(0,fog),(1,land),(2,clear)]),28)
    return g.mat


def build():
    collection = bpy.data.collections.new('LAND')
    bpy.context.scene.collection.children.link(collection)
    ground = _receiver(collection)
    ground.data.materials.append(_material())
