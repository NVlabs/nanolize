"""G, fixed underside of 001 • BLADE.

The shared Ogives carry *both* skins. Work in the dedicated underside material,
and in metres aft of the curved leading tangent, preserving the original mesh,
marking batches, pivots & silhouette. Port registration is the original outline.
"""
import math
import bpy
from mathutils import Vector
import numpy as np
import base
import shared

SEED = 37673
SIDES = ('Port', 'Starboard')
# Chordwise breaks on the shared removable noses, from shared._wing_markings.
JOINTS = (1.75,2.065,2.38,2.69,3.,3.32,3.64,3.98,4.35,4.77,5.23,
          5.71,6.21,6.74,7.30,7.88,8.49,9.08,9.68,10.28,10.88,11.41)
# At the lunar tangent. Per section, proportion of metal in the return,
# base roughness, and the relative value of the aged enamel.
HERO = {6.74:(.30,.28,.97), 7.30:(.51,.23,.96), 7.88:(.56,.23,.969),
        8.49:(.428,.288,.943), 9.08:(.506,.248,.951), 9.68:(.39,.29,.93)}
WORN = (7.88,9.08)
# Differences in the tint of the polished return. Positive is cooler.
TONE = ((6.99,.205,-.55),(7.62,.34,.87),(8.29,.19,-.88),(9.46,.26,.75))
EDGE_KEYS = (*HERO,10.28,10.88,11.41)
FLOW = ((35.9,7.30,1.32,.046,.096),(40.05,8.03,.95,.061,.095),
        (43.28,-9.97,.89,.038,.16))
SOOT = (40.05,7.13,3.68,.100,.33)
POLISH = ((7.64,.235),(8.04,.16))
WIPES = ((.305,8.30,.44),(.234,9.64,.61))
# Lengthwise rubbing on the two replacement shoulders. Absolute span,
# half span of the rub, centre and width measured aft of the tangent.
BURNISH = ((8.29,.235,.187,.158),(9.23,.149,.141,.095))
EDGE_SIZE = (320,5120)
EDGE_WIDTH = .74
EDGE_UV = 'BLADE_Nose'
SOIL = 'BLADE_Use'
RUBBED = 'BLADE_Service'
BRUSH = 'BLADE_Grain'
ROLL = 'BLADE_Roll'
HINGE = base.HINGE_X - .01
LAMP_POWER = 1120.
LAMP_SIZE = (8.8,1.92)
LAMP_THROW = 12.8
# Angle down to the centre of this finite reflector from y = 8.0 m.
# The top corner must clear the tangent plane of the upper surface in
# the left of S5 at frame 1, even with the bank. Keep some margin here.
LAMP_DIP = 18.
LAMP_YAW = 41.  # toward the nose from the starboard beam
LAMP_COLOR = (.49,.754,1.)
# Tangential displacement in metres parallel to the horizon. Let the
# outboard strips catch early. The glint slows over the intake through
# the S2 cut, then runs in towards the wing root in the longer view.
TRAVEL = ((-24,8.08),(1,6.24),(29,4.41),(57,1.75),(85,-1.37),(113,-3.43),
          (140,-5.26),(158,-7.72),(181,-11.04),(196,-12.39),(226,-14.12))
# At the opening the brightest part of the band sits slightly lower in
# the dust. Clear the top surface even at the higher initial S5 mount,
# then rise gently to full height as the silver reaches the intake.
LOWER_BAND = {-24:.467,1:.372,29:.180}

# Parts fitted to the lower surface. Coordinates are always positive outboard,
# even on the port side. Offsets from the skin and tool profiles in metres.
BAY_X = (35.45-2.49/2,35.45+2.49/2)
BAY_PATH = ((34.218,2.31),(34.26,2.48),(34.49,2.69),
            (34.49,3.69),(34.55,3.82),(34.66,3.86),(36.03,3.86),
            (36.22,3.73),(36.22,2.87),(36.65,2.51),(36.68,2.31))
COVER_HEADS = 6
# Arcs on each of the two seats, in radians before the individual offset.
# Third column is the change in height of the worn bevel across the arc.
SCORE_ARCS = (
    ((.38,1.76,0.),(1.996,2.58,-.000176),(4.93,5.52,0.)),
    ((.38,1.76,0.),(2.16,2.58,0.),(4.93,5.397,.000133)),
)
SEAT_ROUGHNESS = .098
# The anhedral hides most of the southern rim. A worn bevel at ~45 degrees
# samples a short piece of it diagonally forward or aft along the skin.
SEAT = ((-.0051,-.0002,None),(-.0045,.00079,'seam'),
        (-.00269,.00260,'chrome'),(-.0022,.00268,'alloy'),
        (-.0013,.00254,'white'),(.0012,.00163,'white'),(.0054,-.0001,'seam'))
OUTER_SEAT = ((-.0051,-.0002,None),(-.0045,.00082,'seam'),
              (-.003,.00246,'chrome'),(-.0026,.00253,'alloy'),
              (-.0013,.00242,'white'),(.0012,.00163,'white'),(.0054,-.0001,'seam'))
KEY_DEPTHS = (.246,.511)
KEY_OFFSET = .031
SCUFF_COVERS = ((20.3+20*.975,8.43),(20.3+22*.975,9.98))
# Centres and outside radii of the seven quieter openings in this shot.
# Match the cast-in rings of shared._wing_markings to the millimetre.
OTHER_CAPS = ((38.825,8.43,.110),(40.775,8.43,.147),(41.75,8.43,.110),
              (42.725,8.43,.110),(43.70,8.43,.147),(42.725,9.98,.110),
              (43.70,9.98,.147))
APRON_ORIGIN = (35.,6.76)
APRON_SIZE = (1940,1000)
PITCH = .005
# Each pair of consecutive profile stations forms one band, material of second.
SEAL = ((-.0105,-.0006,None),(-.008,.0006,'seam'),(-.006,.00145,'alloy'),
        (-.0046,.00136,'steel'),(.0059,.00131,'gasket'),(.0078,.00165,'steel'),
        (.0109,.0007,'seam'),(.012,-.0003,'seam'))
JOINS = ((-.007,-.0007,None),(-.004,.00126,'seam'),(.003,.0014,'steel'),
         (.005,.00185,'alloy'),(.007,-.0003,'seam'))
MATERIALS = ('seam','steel','gasket','alloy','dark','white','chrome')

BAY_KEYS = ((34.31,1.82),(34.31,2.28),(36.59,2.28),(36.54,1.82),
            (34.70,3.79),(35.97,3.79))
SHOULDER_KEYS = (37.13,37.29,37.45,39.39,40.23,40.41,43.84,44.13)

def _saturate(t):
    return np.clip(t,0.,1.)

def _smooth(a,b,x):
    t = _saturate((x-a)/(b-a))
    return t*t*(3.-2.*t)

def _gauss(x):
    return np.exp(-x*x)

def _burnish(d,y,wear,edge,joint,enamel,metal,grit,topcoat):
    """Soft changes of abrasion along the sweep, strongest at a refitted end.
    Work in the existing finish map so these stay with the metal in flight.
    """
    # Traces of overlapping passes, curving away from the rolled edge.
    for a,b,c,r in BURNISH:
        s = (y-a)/b
        u = d-c-.92*wear+.048*s*s-.038*s
        stroke = _gauss(u/r)*_gauss(s)*(1.-.63*joint)*edge
        tooth = .74+.172*np.cos(117.*u+3.*s)+.088*np.sin(183.*u-1.5*s)
        brushed = stroke*tooth
        metal += (.92-metal)*brushed
        grit += (.54-grit)*brushed
        enamel += (.93-enamel)*brushed
        topcoat += (.27-topcoat)*stroke
    # A narrow polished high spot, then less polished material on each side.
    # Keep the very apex diffuse enough to span the pixel at 660 m.
    buff = _gauss((y-8.09)/.157)*_gauss((d-.034)/.046)*edge
    enamel += (.99-enamel)*buff
    grit -= .085*buff*_smooth(.002,.021,d)
    topcoat -= .092*buff
    # Small rolls of lacquer out of the keyway run into the darker joint.
    for a in WORN:
        u = y-a
        slope = (base.LE(a+.001)-base.LE(a-.001))/.002
        v = d+slope*u
        rim = _gauss((u-.02)/.014)*_smooth(.071,.18,v)*_smooth(.57,.37,v)
        metal += (.89-metal)*rim
        grit += (.54-grit)*rim
        topcoat += (.30-topcoat)*rim
        # A tool burn around the first fixing and a narrow run of lacquer
        # immediately behind it. The slot itself is part of the mesh.
        r = np.hypot(v-KEY_DEPTHS[0],u-KEY_OFFSET)
        seat = _gauss((r-.023)/.012)
        metal += (.91-metal)*seat
        grit += (.505-grit)*seat
        enamel += (.94-enamel)*seat

def _rolled_finish(d,y,wear,edge,joint,enamel,metal,grit,coat):
    """A few centimetres of polished leading radius, then duller dressed alloy.
    Along the swept lip, d measures just under twice the normal distance.
    At the chase lens this puts 3–6 pixels across the bright part of the roll.
    """
    # Widths of the buffed nose at refit, at each removable section. Cut
    # back the harder lacquer on the older pieces to varying depths.
    width = np.select([y<7.30,y<7.88,y<8.49,y<9.08,y<9.68,y<10.28],
                      [.078,.134,.101,.066,.122,.081],default=.088).astype('f')
    field = _smooth(6.41,7.14,y)*_smooth(10.83,10.18,y)*edge
    # Uneven camber of the polished return, thin unsanded spots at its
    # back, a feather where the cloth leaves the clear coat. All metric
    # and baked, so the reflected sky moves independently of these marks.
    run = d-.57*wear+.013*np.sin(16.*y-2.5*d)+.009*np.sin(29.*y-6.*d)
    toe = _smooth(.006,.042,d)*_smooth(width+.058,width-.047,run)*field
    heel = _smooth(width-.024,width+.051,run)*_smooth(.485,.218,d)*field
    old = _smooth(.13,.066,width)
    metal += (.98-metal)*.79*toe
    grit += (.329+.042*old-grit)*.91*toe
    coat += (.229+.049*old-coat)*.68*toe
    metal *= 1.-(.30+.17*old)*heel
    grit -= (.044+.029*old)*heel
    enamel -= (.071+.044*old)*heel
    # The two overlapping cloth passes leave short arcs. Only a part of
    # each is exposed as the reflection crosses this side of the section.
    for x0,y0,r in WIPES:
        u,v=d-x0,y-y0
        radial = np.hypot((u-r)*.51,v-.21)
        stroke = _gauss((u+.079)/.136)*_gauss(v/.113)*field
        residue = .25+.54*np.cos(108*radial)+.30*np.cos(199*radial+1.1)
        grit += .068*stroke*residue
        metal -= .16*stroke*residue
        enamel += .12*stroke*residue
    # Keep a soft silver line right up to the seal. The two replaced
    # pieces have filed edges where the locating screws went back in.
    for a,sgn in ((7.88,1.),(9.08,-1.)):
        v = (y-a)*sgn
        x = d+(base.LE(a+.001)-base.LE(a-.001))/.002*(y-a)
        drag = _gauss((v-.014)/.009)*_smooth(.052,.135,x)*_smooth(.535,.316,x)
        exposed = drag*(.69+.16*np.cos(53.*x))
        metal += (.952-metal)*exposed
        enamel += (.917-enamel)*exposed
        grit += (.527-grit)*exposed
        coat += (.4-coat)*exposed
    grit += .051*joint*field
    # At the intake the projected radius of the older piece shrinks to
    # about one sample across. Soften that lobe onto the adjacent alloy.
    inner = _smooth(7.34,7.22,y)*_smooth(6.42,6.76,y)*field
    grit += .050*_smooth(.091,.023,d)*inner
    coat += .061*_smooth(.071,.015,d)*inner
    metal += (.81-metal)*.53*_gauss((d-.088)/.067)*inner

    # A radius finished all the way along the assembled edge. Worn paint
    # follows the sweep across the joint for a few cm, then each shoulder
    # has its own grind. Leave the root and the tip beyond this reach alone.
    band = _smooth(6.55,7.19,y)*_smooth(10.71,10.21,y)*edge
    feather = d+.65*wear+.010*np.sin(38.*y+8.*d)+.008*np.cos(49.*y-6.*d)
    crown = _smooth(.142,.023,feather)*band
    metal += (.828-metal)*crown*.68
    grit += (.347-grit)*crown*.59*_smooth(.0,.053,d)
    grit += .018*crown*_smooth(.032,.004,d)
    coat += (.268-coat)*crown*.65*_smooth(.005,.037,d)
    enamel += (.913-enamel)*crown*.49
    # Short scuffed lands on the working side of the rolled lip, well
    # beyond the brightest line. Each ends where the tool was lifted.
    for yc,span,dc,fall,lean in ((7.51,.183,.211,.044,-.11),
                                 (8.015,.124,.237,.075,.29),
                                 (8.61,.234,.143,.071,-.033),
                                 (9.5,.152,.195,.047,.47)):
        t = (y-yc)/span
        q = d-dc-(y-yc)*lean+.028*t*t+.37*wear
        land = _gauss(t)*_gauss(q/fall)*band
        fade = land*(.72+.25*np.sin(115.*q+1.1*t)+.14*np.cos(191.*q-3.2*t))
        metal += (.88-metal)*fade
        grit += (.535-grit)*fade
        enamel += (.89-enamel)*fade
        coat += (.31-coat)*fade

    # Broken scratches follow the sweep of the polishing block. Expose
    # dull aluminium on the shoulder and fine drag marks at the rolls.
    for yc,span,dc,tilt in ((7.57,.215,.118,-.07),(8.172,.163,.09,.22),
                            (8.335,.070,.156,.20),(8.786,.11,.145,-.22),
                            (9.262,.13,.118,.05),(9.531,.121,.105,-.11)):
        t = (y-yc)/span
        u = d-dc-tilt*(y-yc)+.029*t*t+.19*wear
        cut = (_gauss(u/.020)+.38*_gauss((u-.046)/.015))*_gauss(t)*band
        grit += (.49-grit)*.64*cut
        enamel += (.62-enamel)*.68*cut
        metal += (.43-metal)*.81*cut
        coat += (.45-coat)*.83*cut

def _nose_map(starboard):
    """A developed strip, authored here in metric coordinates. No overlays.
    R lacquer left, G metal, B roughness, A clearcoat roughness.
    """
    w,h = EDGE_SIZE
    d = ((np.arange(w,dtype='f')+.5)*EDGE_WIDTH/w)[None,:]
    y = ((np.arange(h,dtype='f')+.5)*base.TIP_START/h)[:,None]
    rng = np.random.default_rng(SEED+int(not starboard))
    flanks = _smooth(1.32,1.87,y)*_smooth(base.TIP_START,11.48,y)
    edge = _smooth(.574,.566,d)*flanks
    bright = np.zeros_like(y)+.26
    rough = np.zeros_like(y)+.269
    value = np.ones_like(y)
    joint = np.zeros_like(y)
    for lo,hi in zip(JOINTS,(*JOINTS[1:],base.TIP_START)):
        region = (y >= lo)&(y < hi)
        factory = rng.uniform(.14,.34),rng.uniform(.24,.32),rng.uniform(.91,.99)
        a,b,c = HERO.get(lo,factory) if starboard else factory
        bright[region],rough[region],value[region] = a,b,c
        joint += _gauss((y-lo)/.006)
    heel = _gauss((d-.575)/.015)*flanks
    # The working width wanders a little as the trailing shoulder of the
    # burnish fades. Irregular hand polishing only at two high points.
    wear = np.interp(y,np.linspace(0.,base.TIP_START,223),
                     rng.uniform(-.018,.018,223)).astype('f')
    radius = _gauss(d/(.127+wear))*edge
    enamel = 1.-edge*(1.-value)-.10*heel-.15*radius-.26*joint*edge
    # The rolled shoulder is a little duller than the polished tangent.
    land = _smooth(.062,.19,d)*_smooth(.563,.28,d)*edge
    enamel -= (.12+.06*joint)*land
    metal = .055+bright*radius+.037*edge+.054*land
    grit = .276+(rough-.276)*edge+.065*heel+.08*joint*edge
    topcoat = .05+(.043+1.2*(rough-.269))*edge+.060*joint*edge
    for a,b in POLISH if starboard else ():
        patch = _gauss((y-a)/b)*_gauss(d/.102)*edge
        metal += .23*patch
        grit -= .046*patch
    # Tool rub around two quarter-turn screws. Their X coordinates
    # stay fixed across the chordwise joint even on the sweep.
    for a in WORN if starboard else ():
        slope = (base.LE(a+.001)-base.LE(a-.001))/.002
        tool = np.hypot(d+(y-a)*slope-KEY_DEPTHS[-1],y-a-KEY_OFFSET)
        loss = _gauss((tool-.019)/.0055)+.48*_gauss((d-.41)/.10)*_gauss((y-a)/.022)
        metal += .42*loss
        enamel -= .28*loss
        topcoat += .10*loss
    for x0,y0,r in WIPES if starboard else ():
        u,v=d-x0,y-y0
        s = np.hypot((u-r)*.47,v-.21)
        stroke = _gauss(u/.26)*_gauss(v/.087)*edge
        feather = .6+.2*np.cos(634*s)+.18*np.sin(163*s)
        grit -= .085*stroke*feather
        topcoat += .08*stroke*feather
        enamel -= .107*stroke*feather
    # Defocus the return on rubbed metal. At 660 m the apex of the rolled
    # alloy is barely one pixel wide. A perfectly glossy lobe would sparkle.
    rub = _smooth(.08,.36,metal)
    grit += (.445+(rough-.264)*.84-grit)*rub
    topcoat += (.352+(rough-.264)-topcoat)*rub
    # The older strips are enamel down to the nose. Several replacement
    # strips have a wider, cross-brushed shoulder that rolls the reflection
    # slowly into the paint. Preserve a difference across the keyed joints.
    shoulder = _smooth(.04,.173,d+.4*wear)*_smooth(.49,.152,d-.86*wear)
    width = _smooth(.20,.60,bright)
    if starboard:
        # One side of the old nose between two new ones was buffed while
        # fitting its neighbour. Let it pick up the light near the break.
        width += .27*_gauss((y-8.99)/.142)*_smooth(9.08,9.05,y)
    dull = shoulder*width*edge*(1.-.42*joint)
    grit += (.625-grit)*dull
    metal += (.52-metal)*dull
    topcoat += (.316-topcoat)*dull
    if starboard:
        # The highest points take the air first. Polish tails off before
        # the first fixing and the more diffuse inboard returns.
        crest = _smooth(6.21,7.32,y)*_smooth(10.97,9.24,y)*_smooth(.27,.072,d)
        metal += .18*crest
        # Soften the last fraction of the radius. The very apex is
        # particularly prone to breaking up near the lamp cue.
        grit -= (.018+.038*_smooth(.003,.069,d))*crest
        _burnish(d,y,wear,edge,joint,enamel,metal,grit,topcoat)
        # Restrict the higher-frequency finishing to the sections seen
        # individually at 640 mm. The root and wingtip stay quiet.
        rows = slice(int(h*6.4/base.TIP_START),int(h*10.85/base.TIP_START))
        _rolled_finish(d,y[rows],wear[rows],edge[rows],joint[rows],
                       enamel[rows],metal[rows],grit[rows],topcoat[rows])
    return _saturate(np.stack([enamel,metal,grit,topcoat],axis=-1)).astype('f')

def _nose_image():
    # Both wings share one packed map. The farm can read all four channels.
    pixels = np.concatenate((_nose_map(False)[::-1],_nose_map(True)))
    return _pack('Detachable sections',pixels)

def _pack(name,pixels):
    h,w,_=pixels.shape
    m = bpy.data.images.new('BLADE_'+name,width=w,height=h,alpha=True,float_buffer=False)
    m.alpha_mode='CHANNEL_PACKED'
    m.colorspace_settings.name='Non-Color'
    m.pixels.foreach_set(pixels.ravel())
    m.update()
    m.pack()
    return m


def _apron_map():
    """Local finish of the serviced starboard outer panel, in aircraft metres.

    Work in small windows at two texels per S2 pixel. The channels describe
    residue, handling, exposed alloy and damage to the gloss. The undisturbed
    lacquer around each window remains the original Ogive finish.
    """
    w,h = APRON_SIZE
    x = APRON_ORIGIN[0]+(np.arange(w,dtype='f')+.5)*PITCH
    y = APRON_ORIGIN[1]+(np.arange(h,dtype='f')+.5)*PITCH
    out = np.zeros((h,w,4),dtype='f')
    def area(cx,cy,dx,dy):
        u,v = slice(*np.searchsorted(x,[cx-dx,cx+dx])),slice(*np.searchsorted(y,[cy-dy,cy+dy]))
        return (x[None,u]-cx,y[v,None]-cy,*np.moveaxis(out[v,u],-1,0))

    # A little variation in old lacquer along the lip of the nacelle
    # and inboard of the long paired join. End it at real skin breaks.
    u,v,dust,used,bare,matte = area(40.05,7.95,4.55,1.06)
    between = _smooth(-.93,-.81,v)*_smooth(.0,-.009,v)
    front = _smooth(.0,-.01,u)*_smooth(-4.15,-4.14,u)
    aft = _smooth(.0,.01,u)*_smooth(3.23,3.22,u)
    dust += (.071*aft-.032*front)*between
    used += (.013*front-.021*aft)*between
    for offset in (0.,.09):
        lip = _gauss((v-offset)/.019)
        dust += lip*(.05+.026*np.sin(20.*u))*_smooth(-3.05,-2.5,u)*_smooth(4.55,4.,u)
        matte += lip*.056*_smooth(-3.,-2.5,u)*_smooth(4.5,4.1,u)

    # Broken threads pulled straight aft from sealant and two screw seats.
    # The seam itself and much broader stain are on the original mesh.
    def wash(cx,cy,length,r,weight,drift):
        u,v,dust,used,bare,matte = area(cx,cy,length,4*r+abs(drift))
        t = u/length
        b = (v-drift*t-.002*np.sin(7.*t+cx))/(r*(.83+.67*np.maximum(t,0.)))
        shape = _smooth(-.009,.012,u)*_smooth(1.,.055,t)
        thread = _gauss((b+.38)*4.9)*.71+_gauss((b-.52)*4.1)*.33
        stain = shape*(thread+.37*_gauss(b))*(.89+.14*np.cos(19.*u+cy))
        dust += weight*stain
        used -= (.433*weight)*stain
        matte += (.32*weight)*stain
    wash(35.90,7.30,1.06,.031,.47,.012)
    wash(base.LE(7.88)+.571,7.875,.91,.026,.41,-.008)
    wash(40.05,8.026,.79,.031,.52,-.014)
    wash(40.05,7.128,2.87,.062,.32,.021)
    wash(40.41,7.099,.59,.022,.44,.008)
    wash(43.28,9.323,.57,.028,.22,-.014)
    # Short secondary track of sealant on the stepped end of the lip.
    wash(36.00,7.246,.415,.014,.33,.005)

    # At the lip of number four a short run of the fixing flange stands
    # just clear of the opening. Grey compound at its joint, partly wiped
    # away at the forward end, water drawn aft from the three heads.
    u,v,dust,used,bare,matte = area(37.29,7.099,2.26,.675)
    reach = _smooth(-1.38,-1.14,u)*_smooth(2.15,1.54,u)
    s = v+.009*u+.004*np.sin(11.*u)
    boundary = _smooth(-.045,-.015,s)*_smooth(.085,.046,s)*reach
    dust += .106*boundary
    used -= .118*boundary
    edge = _gauss((s-.064)/.022)*reach
    used += .167*edge*(.81+.22*np.sin(7.*u)+.16*np.sin(17.*u))
    dust -= .071*edge
    for dx,trail,r,strength in ((-.16,.115,.024,.14),(0.,.43,.021,.36),
                                (.16,.95,.030,.21)):
        a = u-dx
        b = v-.014*a
        seat = _gauss((np.hypot(a,v)-.020)/.012)
        tail = _smooth(.0,.032,a)*_smooth(trail,.031,a)
        film = tail*(_gauss((b-.012)/r)+.47*_gauss((b+.027)/.009))
        bare += .31*seat
        dust += strength*film+.112*seat
        matte += .11*seat+.206*film
        used -= .34*film
    # A hand buffed the lacquer diagonally up from the cluster. Only the
    # roughest end returns the band of sky as the wing rocks.
    t = (u+.13)/1.41
    b = (v-.206-.093*t+.072*t*t+.018*np.sin(6.*u))
    rub = _gauss(t)*_gauss(b/.133)*reach
    comb = .75+.16*np.sin(94.*b+u)+.20*np.cos(42.*b-2.*u)
    used += .283*rub*comb
    matte += .047*rub
    dust -= .114*rub*comb
    wash(36.27,7.57,.865,.022,.33,.019)
    # A faint trace of old lacquer next to the fixings above the lip.
    # The interrupted hand pass crosses the run of sealant but ends
    # before the machined double join.
    a = (u-.27)/.77
    b = v-.134-.034*a+.041*a*a
    cut = _gauss(a)*(_gauss(b/.029)+.51*_gauss((b-.047)/.021))
    dust += .112*cut
    matte += .11*cut
    used -= .180*cut

    # Same nominal diameters, different service histories. Some outer
    # blanks are still painted shut. Others have been cleaned or renewed.
    for i,((cx,cy,r),shade,sheen) in enumerate(zip(
            (*OTHER_CAPS,*((a,b,.11) for a,b in SCUFF_COVERS)),
            (.08,.074,-.132,.17,.072,.071,.025,-.073,.082),
            (.061,.053,.126,-.075,-.006,-.029,.038,.051,.035))):
        u,v,dust,used,bare,matte = area(cx,cy,.34,.34)
        d = np.hypot(u,v)
        inset = _smooth(r-.003,r-.011,d)
        seat = _gauss((d-r+.003)/.014)
        dust += shade*inset+(.056+.046*math.sin(7.68*i))*seat
        used += sheen*inset-.029*seat
        matte += .116*seat
        if i < len(OTHER_CAPS):
            # The cap next to the opened one still has traces of grey
            # compound on the inboard side. The renewed painted disc
            # further aft has been masked just outside the joint.
            if i in (0,2,5):
                side = (.5+.5*np.cos(np.arctan2(v,u)-1.72*i+.964))
                arc = _gauss((d-r-.010)/.016)*side
                dust += (.21 if i!=2 else -.165)*arc
                used += .079*arc
                bare += (.178 if i!=2 else .034)*arc
            continue
        # The wiping hand describes an eccentric arc. Worn paint glints
        # on one side of the collar, grey sealant builds up on the other.
        k=i-len(OTHER_CAPS)
        a = np.arctan2(v,u)
        away = .5+.5*np.cos(a-1.97-2.41*k)
        skew = np.hypot(u+.022-.051*k,v-.046+.058*k)
        track = _gauss((skew-.176+.019*k)/.044)*away
        tooth = .62+.17*np.sin(241.*skew)+.22*np.sin(413.*skew)
        rub = track*tooth
        dust += .14*rub-.151*_gauss((d-.139)/.017)*away
        used += (.092-.033*k)*rub
        bare += .039*rub
        matte += .13*rub
        lip = _gauss((d-.118)/.007)
        dust += .245*lip*(1.-away)
        bare += .34*lip*away
        used += .151*lip*away
        # Where a wrench has come off the lacquer round the centre plug.
        nick = _gauss((d-.028)/.009)*(.54+.42*np.cos(2.*a+.7*k))
        bare += .53*nick
        dust += .257*nick
        matte += .22*nick

    # The last pass of a rag continues off each seat along the chord.
    # One swept back past the joint, the other stopped short at a key.
    for i,(cx,cy) in enumerate(SCUFF_COVERS):
        u,v,dust,used,bare,matte = area(cx,cy,1.26,.48)
        t = (u-.204)/(.604-.171*i)
        across = v+.067*u+(.117-.226*i)-.049*t*t
        fade = _gauss(t)*_gauss(across/.082)*_smooth(-.48,-.057,u)
        streak = fade*(.66+.28*np.sin(82.*across+2.*t)+.13*np.sin(164.*across+u))
        used += .197*streak
        dust -= .143*streak
        matte += .032*streak

    # Nothing in this map may affect the developed leading-edge radius
    # or the hinge, even where the 1.2 m sections turn into the tip.
    le = np.array([base.LE(float(a)) for a in y],dtype='f')
    field = _smooth(.563,.723,x[None,:]-le[:,None])*_smooth(HINGE,HINGE-.09,x)
    field *= _smooth(base.TIP_START,11.4,y[:,None])
    out *= field[:,:,None]
    out[:,:,:2] += 96./255.
    return _pack('Service apron',_saturate(out))

def _use(x,y):
    """Directional wash from service openings into the flow (+X)."""
    dirt = np.zeros_like(x)
    a = abs(y)
    for x0,y0,length,width,amount in (*FLOW,SOOT):
        u = (x-x0)/length
        dirt += amount*_smooth(-.035,.03,u)*_smooth(1.,0.,u)*_gauss((y-y0-.02*u)/width)
    for i,(x0,y0) in enumerate(SCUFF_COVERS):
        dist = np.hypot(x-x0,a-y0)
        # Finger polish to one side of the aperture, residue on the other.
        side = np.sign(y)*np.sin(41.*y0)
        hand = _gauss((a-y0+side*.087)/.16)*_gauss((x-x0-.044)/.197)
        clean = _gauss((a-y0-side*.115)/.125)*_gauss((x-x0+.044)/.24)
        dirt += (.040-.024*i)*_gauss(dist/.166)+.18*hand-.113*clean
        if i == 1:
            # A short taper from the aft side of the outer cover seat.
            wake = x-x0-.082
            dirt += .16*_smooth(0.,.046,wake)*_smooth(.589,.12,wake)*_gauss((y-y0+.048+.022*wake)/.065)
    # The shade tightens beside the two outer shoulders, with a little
    # discolouration behind the joint to the rear hot skin.
    pod = _smooth(35.13,36.25,x)*_smooth(HINGE,HINGE-.16,x)
    dirt += pod*(.19*_gauss((a-(base.PIPES[1]+.7))/.087)+.13*_gauss((a-(base.PIPES[0]-.7))/.10))
    # A narrow band of duller paint along the bay edges, well away from
    # the long unbroken sections of the delta. Keep the two sides unequal.
    for x0 in BAY_X:
        lane = _gauss((x-x0)/.147)*_smooth(2.39,2.21,a)*_smooth(1.10,1.47,a)
        dirt += (.075+.032*np.sign(y))*lane
    for i in (0,1):
        corner = _gauss((x-BAY_X[i]-.17)/.265)*_gauss((a-2.36)/.19)
        dirt += (.12+.08*i)*corner
    # The underwing letters cross a repaired joint. A narrow, buffed
    # return on the inboard seam, old sealant smudged along the other.
    port = _smooth(-7.03,-7.4,y)*_smooth(-11.6,-11.2,y)*_smooth(HINGE,44.33,x)
    panel = _smooth(40.01,40.10,x)*_smooth(43.33,43.23,x)
    dirt += port*panel*(.072*_smooth(10.76,10.68,a)-.041*_smooth(8.04,7.95,a))
    dirt += port*_gauss((x-42.08)/1.23)*(.183*_gauss((a-8.04)/.054)
                                         -.105*_gauss((a-7.93)/.041))
    return dirt

def _service(x,y,d):
    """Duller, broad returns on spots where work on the removable sections
    has rubbed the clear finish. Leave the long runs of lacquer alone."""
    a = abs(y)
    band = _smooth(6.74,7.68,a)*_smooth(base.TIP_START,10.45,a)
    # Behind the lip, the working area fades away towards the hinge.
    rubbed = .57*_gauss((d-.59)/1.42)*band
    # Cleaning behind the inspection points follows the flow. The two
    # patches have different reaches and feather out before the control.
    for i,(x0,y0) in enumerate(SCUFF_COVERS):
        u = x-x0
        da = a-y0
        rubbed += (.412-.037*i)*_gauss((u-.22)/(1.41-.31*i))*_gauss((da-.047+.065*u)/.319)
        rubbed += (.102-.051*i)*_gauss((u+.028)/.275)*_gauss((da+.094)/.131)
    # A last parallel rub just outboard of the nacelle flange.
    rubbed += .41*_gauss((a-7.27)/.22)*_gauss((x-39.4)/2.12)
    return _saturate(rubbed)*_smooth(.575,.82,d)*_smooth(HINGE,43.83,x)*np.where(y>0,1.,.34)

def _dressing(d,y,slope):
    """Cross-sweep gradients of the formed metal under the lacquer.

    Each refitted section takes a slightly different set between the
    fixings. Differentiate the small crowns in chord, then project to
    distance normal to the sweep. Leave the actual leading tangent alone.
    """
    dz = np.zeros_like(y)
    for a,b,centre,width,rise in ((7.54,.24,.179,.107,.00038),
                                  (7.98,.18,.148,.069,-.00032),
                                  (8.34,.135,.244,.119,.00029),
                                  (9.18,.24,.176,.085,-.00043),
                                  (9.61,.128,.211,.097,.00028)):
        along = (y-a)/b
        across = (d-centre-.021*along)/width
        dz += 2.*rise/width*across*_gauss(across)*_gauss(along)
    return dz*np.sqrt(1.+slope*slope)*_smooth(.026,.071,d)*_smooth(.533,.397,d)

def _coordinates(mesh):
    # Interpolating x - LE at the same resolution as the real geometry keeps
    # the metal on the apex right round the bend. The OGIVE geometry is intact.
    v = np.empty(len(mesh.vertices)*3,dtype='f')
    mesh.vertices.foreach_get('co',v)
    x,y,z = v.reshape(-1,3).T
    a = np.abs(y)
    stations,index = np.unique(a,return_inverse=True)
    le = np.array([base.LE(float(t)) for t in stations],dtype='f')[index]
    # Anisotropic rolloff follows the planform as 001 banks.
    slope = np.array([(base.LE(float(t)+.001)-base.LE(float(t)-.001))/.002
                      for t in stations],dtype='f')[index]
    grain = np.stack([-np.ones_like(x),np.sign(y)*slope,np.zeros_like(x)],axis=-1)
    grain /= np.sqrt(1.+slope*slope)[:,None]
    mesh.attributes.new(BRUSH,'FLOAT_VECTOR','POINT').data.foreach_set('vector',grain.ravel())
    mesh.attributes.new(ROLL,'FLOAT','POINT').data.foreach_set('value',_dressing(x-le,y,slope))
    tint = sum(_gauss((y-y0)/r)*amp for y0,r,amp in TONE)
    t = .5+.5*tint*_smooth(.574,.135,x-le)
    data = np.stack([(x-le)/EDGE_WIDTH,.5+.5*y/base.TIP_START,t],axis=-1)
    mesh.attributes.new(EDGE_UV,'FLOAT_VECTOR','POINT').data.foreach_set('vector',data.ravel())
    mesh.attributes.new(SOIL,'FLOAT','POINT').data.foreach_set('value',_use(x,y).astype('f'))
    mesh.attributes.new(RUBBED,'FLOAT','POINT').data.foreach_set('value',_service(x,y,x-le).astype('f'))

class _Nodes(shared._Graph):
    """Use the shared layout utilities on an existing finish or light."""
    def __init__(self,owner):
        self.tree,self.heights = owner.node_tree,{}
        self.p = self.tree.nodes.get('Principled BSDF')
        if self.p:
            self.p.location=(300,120)
            self.tree.nodes['Material Output'].location=(610,120)
    def attr(self,name,channel='Fac'):
        n = self.node('Attribute',-8,name)
        n.attribute_name = name
        return n.outputs[channel]
    def noise(self,coord,scale,col,name):
        return self.bind(self.node('TexNoise',col,name),[('Vector',coord),('Scale',scale),
                                                        ('Detail',3.),('Roughness',.61)])

def _lacquer(ogives):
    for o in ogives:
        _coordinates(o.data)
    g = _Nodes(base.skin_material('BLADE'))
    p = g.p
    for n in list(g.tree.nodes):
        if n.type not in ('OUTPUT_MATERIAL','BSDF_PRINCIPLED'):
            g.tree.nodes.remove(n)
    mapnode = g.node('TexImage',-7,'Rolled nose • metre stations')
    mapnode.image = _nose_image()
    mapnode.extension = 'EXTEND'
    uv = g.attr(EDGE_UV,'Vector')
    packed = g.bind(mapnode,[(0,uv)])
    coord = g.node('SeparateXYZ',-6)
    g.bind(coord,[(0,uv)])
    hue = g.ramp(coord.outputs[2],[(0.,(1.165,1.02,.874)),(.5,(1.,1.,1.)),(1.,(.804,.96,1.105))],-5,'Cold and warm alloy')
    split = g.node('SeparateXYZ',-6)
    g.bind(split,[(0,packed)])
    enamel,metal,rough = split.outputs
    v = g.node('TexCoord',-8).outputs['Object']
    flow = g.vec('MULTIPLY',v,(.60,5.,3.),-7)
    wash = g.noise(flow,1.9,-6,'Slipstream')
    micro = g.noise(v,12.,-6,'Enamel')
    worn = g.node('TexImage',-5,'Seats and trailing wash')
    worn.image = _apron_map()
    worn.extension = 'EXTEND'
    panel = g.vec('SUBTRACT',v,(*APRON_ORIGIN,0.),-7)
    scale = tuple(1./(n*PITCH) for n in APRON_SIZE)
    texel = g.bind(worn,[(0,g.vec('MULTIPLY',panel,(*scale,0.),-6))])
    channels = g.node('SeparateXYZ',-4)
    g.bind(channels,[(0,texel)])
    loss,service,rub = channels.outputs
    loss = g.math('SUBTRACT',loss,96./255.,-3)
    service = g.math('SUBTRACT',service,96./255.,-3)
    pass_depth = g.bind(g.node('MapRange',-5,'Cloth drag'),
                        [(0,wash),(1,.26),(2,.76),(3,.77),(4,1.15)])
    handling = g.math('MULTIPLY',g.attr(RUBBED),pass_depth,-4)
    handling = g.math('MAXIMUM',g.math('ADD',handling,service,-3),0.,-2)
    metal = g.math('ADD',metal,g.math('MULTIPLY',handling,.144,-3),-2)
    metal = g.math('ADD',metal,rub,-1)
    rough = g.math('ADD',rough,g.math('MULTIPLY',handling,.424,-3),-2)
    coat = g.math('ADD',mapnode.outputs['Alpha'],g.math('MULTIPLY',handling,.562,-3),-1)
    coat = g.math('ADD',coat,worn.outputs['Alpha'],0)
    dirt = g.math('MULTIPLY',g.attr(SOIL),g.math('ADD',wash,.56,-5),-4)
    dirt = g.math('ADD',dirt,loss,-3)
    mottling = g.math('ADD',g.math('MULTIPLY',wash,.103,-5),.946,-4)
    reflectance = g.math('MULTIPLY',enamel,g.math('SUBTRACT',mottling,dirt,-3),-2)
    ivory = g.vec('MULTIPLY',p.inputs['Base Color'].default_value[:3],hue,-3)
    color = g.vec('SCALE',ivory,reflectance,-1)
    scuff = g.bind(g.node('MapRange',-4,'Fine rub'),[(0,micro),(3,-.063),(4,.063)])
    brushed = g.node('VectorTransform',-3,'Across the nose')
    brushed.vector_type = 'VECTOR'
    brushed.convert_from = 'OBJECT'
    brushed.convert_to = 'WORLD'
    g.bind(brushed,[(0,g.attr(BRUSH,'Vector'))])
    set_over = g.vec('SCALE',brushed.outputs[0],g.attr(ROLL),-2)
    normal = g.node('NewGeometry',-3,'Ogive normal').outputs['Normal']
    rolled = g.vec('NORMALIZE',g.vec('ADD',normal,set_over,-1),None,0)
    amount = g.node('MapRange',-2,'Directional polish')
    amount.interpolation_type = 'SMOOTHSTEP'
    g.bind(amount,[(0,metal),(1,.087),(2,.41),(3,0.),(4,.868)])
    shoulder = g.bind(g.node('MapRange',-3,'Brushed shoulder'),
                      [(0,rough),(1,.40),(2,.61),(3,0.),(4,.092)])
    direction = g.math('MULTIPLY',amount.outputs[0],g.math('ADD',shoulder,1.,-2),-1)
    direction = g.math('MAXIMUM',direction,g.math('MULTIPLY',handling,1.51,-2),-1)
    direction = g.math('MINIMUM',direction,.957,0)
    g.bind(p,[('Base Color',color),('Metallic',metal),
              ('Tangent',brushed.outputs[0]),('Anisotropic',direction),
              ('Normal',rolled),('Coat Normal',rolled),
              ('Roughness',g.math('ADD',rough,scuff,-1)),
              ('Coat Roughness',coat)])

def _port_ink():
    o = bpy.data.objects[base.JET+'.Port.WingReg']
    m = o.data.materials[0].copy()
    m.name = 'BLADE_Ink • port'
    o.data.materials[0]=m
    g = _Nodes(m)
    coord = g.node('TexCoord',-6).outputs['Object']
    x0 = base.REG[0]
    # A discontinuity in the polish at the panel joint through the hyphen.
    delta = g.vec('SUBTRACT',coord,(x0,-7.95,base.Z(x0,-7.95,False)),-5)
    # The short chordwise wipe is centred across the edge of the hyphen.
    # The rest stays the same dark ink. Keep the break dull and readable
    # over only a few pixels in S1, where the registration is about 145 px.
    distance = g.vec('LENGTH',g.vec('MULTIPLY',delta,(.62,1.,1.),-5),None,-4)
    spot = g.bind(g.node('MapRange',-3,'Interrupted gloss'),[(0,distance),(1,.029),(2,.157),(3,.605),(4,.55)])
    rub = g.bind(g.node('MapRange',-2,'Worn varnish'),[(0,spot),(1,.55),(2,.605),(3,.74),(4,.031)])
    patina = g.bind(g.node('MapRange',-2,'Chalk at the joint'),
                    [(0,distance),(1,.019),(2,.079),(3,.57),(4,.065)])
    ink = g.bind(g.node('MixRGB',-1,'Ink at the panel edge'),[(0,patina),
                 (1,g.p.inputs['Base Color'].default_value[:]),(2,(.51,.54,.53,1.))])
    g.bind(g.p,[('Roughness',spot),('Coat Weight',rub),('Base Color',ink),
                ('Coat Roughness',.32),('Specular IOR Level',1.)])

def _dust_band(light):
    """Soft-ended area light. UV follows the rectangle. The upper edge picks up
    the blue air over the brighter white part, the lower tail hints at dust."""
    light.use_nodes=True
    g = _Nodes(light)
    uv = g.node('TexCoord',-7,'On reflector').outputs['UV']
    split = g.node('SeparateXYZ',-6)
    g.bind(split,[(0,uv)])
    u,v,_ = split.outputs
    width = g.ramp(u,[(0.,(0.,0.,0.)),(.06,(.042,)*3),
                      (.28,(.67,)*3),(.425,(.93,)*3),(.615,(1.,)*3),
                      (.73,(.80,)*3),(.956,(.04,)*3),(1.,(0.,)*3)],-5,'Horizon fades')
    cloud = g.noise(uv,5.6,-5,'Shelf')
    tint = g.ramp(v,[(0.,(0.,)*3),(.1,(.055,.043,.031)),(.29,(.76,.65,.48)),
                    (.47,(1.,1.,.94)),(.61,(.79,.96,1.)),(.76,(.36,.58,.8)),
                    (.91,(.046,.087,.166)),(1.,(0.,)*3)],-5,'Distant scatter')
    lower = g.bind(g.node('MapRange',-3,'Dust bites'),[(0,cloud),(1,.23),(2,.78),(3,.64),(4,1.)])
    # A gap between two distant dust shelves. As the centre of the observed
    # band moves along the horizon we see past one and into the next. Keep
    # these changes broad and continuous. The reflector stays at 1,120 W.
    drift = g.value('Dust crossing',0.,-6)
    for frame,travel in TRAVEL:
        drift.default_value = -.024*travel
        drift.keyframe_insert('default_value',frame=frame)
    light.node_tree.animation_data.action.name = 'BLADE_Parallax'
    opening = g.ramp(g.math('ADD',u,drift,-5),[
        (0.,(.83,.91,.99)),(.22,(.92,.96,1.)),(.29,(.77,.88,.96)),
        (.402,(1.19,1.13,1.03)),(.473,(1.24,1.175,1.09)),
        (.60,(.84,.927,.973)),(.71,(.96,1.07,1.16)),
        (.83,(1.,1.,1.)),(1.,(.86,.91,.97))],-4,'Break in the dust')
    color = g.vec('MULTIPLY',width,tint,-3)
    color = g.vec('MULTIPLY',color,opening,-2)
    g.bind(g.tree.nodes['Emission'],[('Color',g.vec('SCALE',color,lower,-2))])

def _underwing_sky(ogives,col):
    """Reflected luminous southern band. Horizontal even when 001 rolls."""
    link = bpy.data.collections.new('BLADE_Receivers')
    for o in ogives:
        link.objects.link(o)
    name = 'BLADE_LAMP_Southern band'
    d = bpy.data.lights.new(name,'AREA')
    d.shape='RECTANGLE'
    d.size,d.size_y = LAMP_SIZE
    d.color = LAMP_COLOR
    d.energy = LAMP_POWER
    _dust_band(d)
    d.diffuse_factor = d.volume_factor = d.transmission_factor = 0.
    o = bpy.data.objects.new(name,d)
    col.objects.link(o)
    # Cycles 4.5 still gives diffuse spill with Light.diffuse_factor = 0.
    # Gate the object rays too. No energy into the broad white triangles.
    o.visible_diffuse = o.visible_transmission = o.visible_volume_scatter = False
    o.visible_glossy = True
    d.cycles.max_bounces = 0
    o.light_linking.receiver_collection = link
    yaw = math.radians(LAMP_YAW)
    normal = base.world((-math.sin(yaw),math.cos(yaw),0))
    normal.z = 0.
    normal.normalize()
    axis = normal.cross(Vector((0,0,1)))
    origin = base.world(base.wing_point(base.LE(8.),8.,top=False))
    delta = (normal+Vector((0.,0.,-math.tan(math.radians(LAMP_DIP)))))*LAMP_THROW
    o.rotation_euler = (-delta).to_track_quat('-Z','Y').to_euler()
    for f,s in TRAVEL:
        o.location = origin+delta+axis*s
        o.location.z -= LOWER_BAND.get(f,0.)
        o.keyframe_insert('location',frame=f)
    o.animation_data.action.name='BLADE_Southern drift'

class _Fittings:
    """Batch the small metal parts for each system, fitting to the actual triangles."""
    def __init__(self,sign,bvh):
        self.v,self.f,self.ids = [],[],[]
        self.s,self.bvh = sign,bvh
    def at(self,x,y,d):
        a = self.bvh.ray_cast((x,self.s*y,-3.),(0.,0.,1.),4.)[0]
        if a is None:
            raise ValueError('Off the Ogive at %.4f, %.4f'%(x,y))
        return (x,self.s*y,a.z-d)
    def face(self,indices,mat):
        self.f.append(indices[::self.s])
        self.ids.append(MATERIALS.index(mat))
    def join(self,points,profile=JOINS,step=.055,bevel_taper=0.):
        # A rounded seam following the skin including the small lip on its edge.
        path = []
        for a,b in zip(points,points[1:]):
            count=max(1,math.ceil(math.dist(a,b)/step))
            for j in range(count):
                path.append(Vector(a).lerp(Vector(b),j/count))
        path.append(Vector(points[-1]))
        rows = []
        for i,p in enumerate(path):
            before = path[i-1] if i else p
            after = path[i+1] if i+1<len(path) else p
            t = ((p-before).normalized()+(after-p).normalized()).normalized()
            rows.append(len(self.v))
            # A scuff runs out at a slightly different depth at each end.
            dz = bevel_taper*(i/(len(path)-1)-.5)
            self.v.extend(self.at(p.x-u*t.y,p.y+u*t.x,d+(dz if j in (2,3) else 0.))
                          for j,(u,d,_) in enumerate(profile))
        for a,b in zip(rows,rows[1:]):
            for j,(_,_,mat) in enumerate(profile[1:]):
                self.face((a+j,a+j+1,b+j+1,b+j),mat)
    def head(self,x,y,r,phi,finish='alloy',n=12):
        # Turned outer rim, bed, shoulder and keyed slot.
        k = len(self.v)
        for scale,d,mat in ((1.,-.0003,None),(.92,.00108,'steel'),(.77,.00118,'gasket'),
                            (.684,.00175,finish)):
            self.v.extend(self.at(x+r*scale*math.cos(i*math.tau/n),
                                   y+r*scale*math.sin(i*math.tau/n),d) for i in range(n))
            if mat:
                for j in range(n):
                    p,q=k+j,k+(j+1)%n
                    self.face((p-n,p,q,q-n),mat)
            k+=n
        self.face(tuple(range(k-1,k-n-1,-1)),finish)
        c,s = math.cos(phi)*r,math.sin(phi)*r
        for u,v in ((-.50,-.113),(-.50,.113),(.50,.113),(.50,-.113)):
            self.v.append(self.at(x+u*c-v*s,y+u*s+v*c,.002))
        self.face((k,k+1,k+2,k+3),'dark')
    def build(self,col,name,mats):
        if not self.f: return
        name = 'BLADE_'+('Right' if self.s==1 else 'Left')+'.'+name
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f)
        for mat in mats: mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',np.asarray(self.ids,dtype=np.int32))
        mesh.update()
        o = bpy.data.objects.new(name,mesh)
        col.objects.link(o)
        o.parent = base.jet()

def _bays(parts):
    # Develop the outline from the outboard ends of shared._belly's closed
    # panels, turning the outer corners just inboard of the intake.
    def root(x):
        # The barrel here is still parallel. Meet the tube at the actual
        # wing depth and allow 1 mm of overlap in the joint.
        y = 1.07
        for _ in range(5):
            y = math.sqrt((.5*base.TUBE)**2-base.Z(x,y,False)**2)
        return x,y-.001
    a,b = map(root,BAY_X)
    parts.join((a,*BAY_PATH,b),SEAL)
    # The existing y=2.48 skin join runs across this door.
    for x,y in BAY_KEYS:
        parts.head(x,y,.027,3.16*x+y,'steel',16)

def _shoulders(parts):
    inner,outer = base.PIPES[0]-.731,base.PIPES[1]+.731
    parts.join(((35.21,inner-.047),(35.61,inner),(39.53,inner),(40.11,inner-.029),
                (43.91,inner-.029),(HINGE-.09,inner-.061)),JOINS)
    parts.join(((35.56,outer-.016),(35.61,outer+.032),(36.45,outer),(39.51,outer),
                (40.08,outer+.012),(43.84,outer+.018),(HINGE-.093,outer+.069),
                (HINGE-.025,outer+.069)),SEAL)
    for x in SHOULDER_KEYS:
        parts.head(x,outer+.068,.014,7.14*x,'steel',10)

    if parts.s == 1:
        # Just a part of each countersink has lost the white lacquer.
        # Leave the other flange fixings flush.
        for x,start,stop,finish in ((37.13,.89,2.18,'alloy'),
                                    (37.29,1.81,3.25,'chrome'),
                                    (37.45,2.12,3.48,'steel')):
            _turned_seat(parts,x,outer+.068,.021,start,stop,.948,-.226,finish)

def _turned_seat(parts,x,y,r,a,b,slope,taper,finish):
    """Exposed portion of a countersink. The 43–47 degree bevel sees the
    low eastern sky around the drooped nose. Dress it a little unevenly
    around the circumference so only one part takes that colour at a time.
    """
    path = [(x+r*math.cos(t),y+r*math.sin(t))
            for t in np.linspace(a,b,1+math.ceil((b-a)*60))]
    h = .00031+.00248*slope
    lip = ((-.0050,-.00024,None),(-.00438,.00031,'gasket'),
           (-.0019,h,finish),(-.00143,h+.00003,'alloy'),
           (.00061,.00152,'white'),(.00378,.0007,'seam'),(.0049,-.00019,'seam'))
    parts.join(path,lip,bevel_taper=.00248*taper)

def _access(parts):
    # Two recently opened small covers in the shared rows. Work *inside*
    # their rings. Leave the larger factory eight-screw caps alone.
    rng = np.random.default_rng(SEED+parts.s)
    for k,(x,y) in enumerate(SCUFF_COVERS):
        parts.head(x,y,(.023,.021)[k],rng.uniform(0.,math.pi),('steel','white')[k],22)
        for j in range(COVER_HEADS):
            a = j*math.tau/COVER_HEADS+.24+.157*k
            parts.head(x+.082*math.cos(a),y+.082*math.sin(a),.009,
                       rng.uniform(0.,math.pi),'alloy' if j!=4 else 'white')
        # Thin rounded seat within the shared seal. Partial edge scuffs catch
        # the true ambient band where the shoulder has had the paint rubbed off.
        for j,(start,stop,taper) in enumerate(SCORE_ARCS[k]):
            off = rng.uniform(-.27,.27)+k*1.36
            if parts.s==1 and j==1-k:
                if k==0:
                    _turned_seat(parts,x,y,.099,2.017,2.68,.981,-.134,'chrome')
                else:
                    _turned_seat(parts,x,y,.099,2.315,3.121,.926,-.178,'chrome')
                continue
            ang = np.linspace(start,stop,math.ceil((stop-start)*31))+off
            scuff = tuple((x+.099*math.cos(t),y+.099*math.sin(t)) for t in ang)
            parts.join(scuff,OUTER_SEAT if k else SEAT,bevel_taper=taper)
    if parts.s==-1:
        return
    # Three of the older painted blanks retain the short slotted plugs.
    # Their seals and all the eight-screw apertures are supplied by 001.
    for index,phi,size,finish in ((0,.48,.016,'white'),(3,2.14,.015,'steel'),
                                  (5,1.27,.018,'seam')):
        x,y,_=OTHER_CAPS[index]
        parts.head(x,y,size,phi,finish,18)
    # Two small pin-spanner holes in the overpainted blank. The cap
    # beside the freshly opened one retains four dull countersunk heads.
    x,y,_=OTHER_CAPS[2]
    for sign in (-1,1):
        parts.head(x+.048*sign,y-.030*sign,.011,.37,'gasket',14)
    x,y,_=OTHER_CAPS[0]
    for j in range(4):
        a=.54+j*math.pi/2
        parts.head(x+.078*math.cos(a),y+.078*math.sin(a),.0094,
                   rng.uniform(0.,math.pi),'steel' if j!=3 else 'white')
    _turned_seat(parts,*OTHER_CAPS[2][:2],.099,2.34,3.42,.938,-.112,'alloy')
    _turned_seat(parts,*OTHER_CAPS[0][:2],.099,1.54,2.23,1.068,-.068,'alloy')
    _turned_seat(parts,*OTHER_CAPS[1][:2],.137,2.36,2.94,.906,-.054,'alloy')
    _turned_seat(parts,*OTHER_CAPS[5][:2],.099,.085,.578,1.065,.088,'steel')

def _keys(parts):
    # The fixed, flush fasteners flank the chordwise split in each short nose.
    rng = np.random.default_rng(SEED+parts.s+19)
    for y in EDGE_KEYS:
        for s in (-1,1):
            for d in KEY_DEPTHS:
                # Offset each paired fixing from the actual shared line.
                a = y+s*KEY_OFFSET
                x = base.LE(y)+d
                if parts.s == -1 and x > base.REG[0]-base.REG[3]*.5:
                    continue
                exposed = (parts.s==1 and y in WORN and s>0)
                m = 'alloy' if exposed else rng.choice(('white','seam','white','steel'))
                size = .0131 if exposed else rng.uniform(.0091,.0106)
                x += rng.uniform(-.0008,.0008)
                parts.head(x,a,size,rng.uniform(-math.pi,math.pi),m)
                # A short witness of the tool at each refitted section.
                # One on the front screw, the other on the rear screw.
                # Their bevels see different stretches of the southern sky.
                if exposed and y==7.88 and d==KEY_DEPTHS[0]:
                    _turned_seat(parts,x,a,.0195,.82,1.69,.986,-.198,'chrome')
                if exposed and y==9.08 and d==KEY_DEPTHS[1]:
                    _turned_seat(parts,x,a,.0198,1.48,2.42,.984,-.156,'chrome')
    # The transverse joint at x35.9 terminates at y7.28, close to the
    # removable nose. The outermost retainer beds just above that return.
    if parts.s==1:
        parts.head(35.9,7.30,.0144,1.97,'seam',16)

def _hardware(ogives,col):
    from mathutils.bvhtree import BVHTree
    mats = [shared.finish(key,'BLADE_Fitting') for key in MATERIALS]
    bevel = mats[MATERIALS.index('chrome')].node_tree.nodes['Principled BSDF']
    bevel.inputs['Roughness'].default_value = SEAT_ROUGHNESS
    deps = bpy.context.evaluated_depsgraph_get()
    for sign,o in zip((-1,1),ogives):
        bvh = BVHTree.FromObject(o,deps)
        for name,detail in (('Closed main bay',_bays),('Shoulder',_shoulders),
                            ('Access',_access),('Nose fastenings',_keys)):
            parts = _Fittings(sign,bvh)
            detail(parts)
            parts.build(col,name,mats)


def build():
    c = base.collection('BLADE')
    ogives = [bpy.data.objects[base.JET+'.'+s+'.Ogive'] for s in SIDES]
    _lacquer(ogives)
    _port_ink()
    _hardware(ogives,c)
    _underwing_sky(ogives,c)
