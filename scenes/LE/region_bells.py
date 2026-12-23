"""AS-506 | S-II thrust chambers, in metres relative to each shared J2 exit.

J2.3 is on picture left, J2.2 on right. Frontmost detail is lower than
station J2_Z + 1.0. Keep each part rigid on the corresponding shared root.
Use the lead's profile through the strap beds. The chosen camera sees the aft
.6 m of chamber 3 and .87 m of chamber 2. Only those two use the fine
tooling in S4. All five carry the same channel, band and fastener counts.

Tube section, working clearances, finish history and the fine connections
are reconstructions. See R2NOTES.md for the reference plates and film checks.
"""
from math import tau, pi, cos, sin, radians, exp, atan2
from random import Random
import bpy
from mathutils import Vector, Quaternion
import base as b

SEED = 506219
ID = 'BELLS'
PREFIX = ID + '_'
NEAR = (2, 3)
TUBES, STUDS, JOINTS, LUGS = 360, 96, 2, 4
Z = b.J2_BANDS
# Radial offsets of the rolled seats in metres. Move fittings with each bed.
BED_OFFSETS = (-.008, .002, .005, .002, .001)
EXIT = b.J2_D / 2
GIMBAL = b.J2_GIMBAL - b.J2_Z
SEGMENTS, MOUNTS = 12, 4
CREASED = (1,2,3)
COUPLERS = ((2,-1),(3,1))
BRAZES = {2:(43,58,72),3:(-25,-29,-78)}
BLOOMS = {2:((59,.12),),3:((-46,.213),(-76,.143))}
DULL_SPOTS = {2:((70,.195),(32,.37)),3:((-38,.189),(-52,.395))}
HANDLING = {2:(2,61.5),3:(1,-47)}
WIDTHS = (1.,1.09,.88,1.062,.96)
PICKUPS = {2:56.25,3:-71.25}
LOCKED = {2:(10,18),3:(74,82,86)}
TINTS = ((.354,.316,.275),(.571,.618,.664),(.405,.416,.428),
         (.285,.290,.291),(.353,.328,.311))
# Local angles, in degrees round each shared root. Stagger the scarf plates.
CLOSURES = ((27, 30, 27, 25), (79, 46, 42, 39), (-61,-28,-64,-65),
            (-25,-21,-25,-25), (136,140,137,136))
BLACK_SEATS = ((1,10),(2,6),(2,11),(2,16),(2,18),(2,19),
               (3,73),(3,77),(3,82),(3,87),(4,14),(5,69))
REWORK = {2:(9,16,19),3:(75,82,87)}
RUBBED = {2:(8,12,20,23),3:(74,78,81,88)}
POLISH = {1:(1,), 2:(0,2), 3:(0,1,3), 4:(2,), 5:()}
ORIGIN = (0.,0.,0.)


def bed(band):
    return BED_OFFSETS[band] if band<len(BED_OFFSETS) else 0.


def pos(r,a,z):
    return (r*cos(a), r*sin(a), z)


def radius(z):
    """Shape-preserving Hermite fit through the shared station table."""
    p = b.J2_PROFILE
    def slope(i):
        return (p[i+1][1]-p[i][1]) / (p[i+1][0]-p[i][0])
    def derivative(i):
        if i == 0:
            return 1.3*slope(0) - .3*slope(1)
        if i == len(p)-1:
            return slope(i-1)
        a,c = slope(i-1),slope(i)
        return 2*a*c/(a+c) if a*c > 0 else 0.
    for i, ((h,r), (k,s)) in enumerate(zip(p, p[1:])):
        if z <= k:
            t = (z-h)/(k-h)
            return (r+(s-r)*t*t*(3-2*t)
                    +(k-h)*t*(1-t)*((1-t)*derivative(i)-t*derivative(i+1)))
    return p[-1][1]


def mesh(label, vertices, faces, materials, slots=None, smooth=True):
    data = bpy.data.meshes.new(PREFIX+label)
    data.from_pydata(vertices, [], faces)
    for mat in materials:
        data.materials.append(mat)
    if slots is not None:
        data.polygons.foreach_set('material_index',slots)
    if smooth:
        data.polygons.foreach_set('use_smooth',[True]*len(faces))
    data.update()
    return data


def part(root, data, label, loc=ORIGIN, rotation=None):
    ob=bpy.data.objects.new(PREFIX+label,data)
    b.collection(ID).objects.link(ob)
    ob.parent=root
    ob.location=loc
    if rotation is not None:
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=rotation
    return ob


def ring_mesh(label, profile, mats, n, start=0., arc=tau, smooth=True):
    """Turn a section of (station, radius, material for next run)."""
    full=arc==tau
    w=n if full else n+1
    v=[]; f=[]; slots=[]
    closed=profile[-1][:2]==profile[0][:2]
    rows=len(profile)-int(closed)
    for i,(z,r,slot) in enumerate(profile[:rows]):
        v.extend(pos(r,start+j*arc/n,z) for j in range(w))
        if i+1==rows and not closed:
            break
        following=(i+1)%rows
        for j in range(n):
            k=(j+1)%w
            f.append((i*w+j,i*w+k,following*w+k,following*w+j))
        slots.extend([slot]*n)
    if not full:
        f.append(tuple(i*w for i in range(rows)))
        f.append(tuple(i*w+w-1 for i in reversed(range(rows))))
        slots.extend([0,0])
    data=mesh(label,v,f,mats,slots,smooth=smooth)
    if not full:
        data.polygons[-1].use_smooth=False
        data.polygons[-2].use_smooth=False
    return data


def milling_grain():
    """One packed CC0 steel roughness field projected along the draw."""
    if not b.AFT:
        return None
    import assets
    im=bpy.data.images.load(assets.path('acg_metal009','rough'),check_existing=False)
    im.name=PREFIX+'Brushing • ambientCG Metal009'
    im.colorspace_settings.name='Non-Color'
    im.pack()
    return im


def metal(label, rgb, m, rough, freq=32., bump=.0003, tinted=False, brushing=None):
    """An uneven passive film over drawn and lathe-finished steel."""
    mat=bpy.data.materials.new(PREFIX+label)
    mat.use_nodes=True
    mat.diffuse_color=(*rgb,1.)
    mat.metallic=m
    mat.roughness=rough
    tree=mat.node_tree
    link=tree.links.new
    def node(kind,x,y):
        nd=tree.nodes.new('ShaderNode'+kind)
        nd.location=(x,y)
        return nd
    p=tree.nodes.get('Principled BSDF')
    p.location=(350,120)
    tree.nodes.get('Material Output').location=(680,120)
    p.inputs['Base Color'].default_value=mat.diffuse_color
    p.inputs['Metallic'].default_value=m
    p.inputs['Roughness'].default_value=rough
    tc=node('TexCoord',-1570,0)
    grain=node('TexNoise',-1020,-100)
    link(tc.outputs['Object'],grain.inputs[0])
    grain.inputs['Scale'].default_value=freq
    grain.inputs['Detail'].default_value=3.75
    grain.inputs['Roughness'].default_value=.63
    finish=grain.outputs[0]
    if brushing:
        # Cylindrical projection. Integer turns keep the join continuous.
        sep=node('SeparateXYZ',-1360,440)
        link(tc.outputs['Object'],sep.inputs[0])
        angle=node('Math',-1160,650)
        angle.operation='ARCTAN2'
        link(sep.outputs['Y'],angle.inputs[0])
        link(sep.outputs['X'],angle.inputs[1])
        phi=node('Math',-950,600)
        phi.operation='MULTIPLY'
        link(angle.outputs[0],phi.inputs[0])
        phi.inputs[1].default_value=(4. if tinted else 3.)/tau
        axial=node('Math',-950,350)
        axial.operation='MULTIPLY'
        axial.inputs[1].default_value=.85 if tinted else .58
        link(sep.outputs['Z'],axial.inputs[0])
        uv=node('CombineXYZ',-740,470)
        link(phi.outputs[0],uv.inputs[1 if tinted else 0])
        link(axial.outputs[0],uv.inputs[0 if tinted else 1])
        texture=node('TexImage',-510,490)
        texture.image=brushing
        link(uv.outputs[0],texture.inputs['Vector'])
        combine=node('MixRGB',-170,130)
        combine.inputs[0].default_value=.62 if tinted else .73
        link(finish,combine.inputs[1])
        link(texture.outputs[0],combine.inputs[2])
        finish=combine.outputs[0]
        tangent=node('Tangent',-200,-630)
        tangent.direction_type='RADIAL'
        tangent.axis='Z'
        link(tangent.outputs[0],p.inputs['Tangent'])
        p.inputs['Anisotropic'].default_value=.52 if tinted else .38
        p.inputs['Anisotropic Rotation'].default_value=.05 if tinted else .0
    gloss=node('MapRange',70,-40)
    low,high=(.344,.612) if brushing else (.20,.80)
    for i,t in enumerate((low,high,rough-.14,rough+.14),1):
        gloss.inputs[i].default_value=t
    if label=='Lapped nickel':
        gloss.inputs[3].default_value=rough-.025
        gloss.inputs[4].default_value=rough+.026
    if label=='Cold rolled land':
        gloss.inputs[3].default_value=rough-.053
        gloss.inputs[4].default_value=rough+.052
    link(finish,gloss.inputs[0])
    link(gloss.outputs[0],p.inputs['Roughness'])
    height=node('Bump',65,-380)
    height.inputs['Distance'].default_value=bump
    height.inputs['Strength'].default_value=.63
    link(finish,height.inputs['Height'])
    link(height.outputs[0],p.inputs['Normal'])
    if tinted and brushing:
        # The fine draw texture breaks at the passes of a sizing tool.
        scale=node('VectorMath',-1300,-1220)
        scale.operation='MULTIPLY'
        scale.inputs[1].default_value=(147.,147.,26.)
        link(tc.outputs['Object'],scale.inputs[0])
        finish_pass=node('TexNoise',-1000,-1220)
        finish_pass.inputs['Scale'].default_value=1.
        finish_pass.inputs['Detail'].default_value=2.2
        link(scale.outputs[0],finish_pass.inputs['Vector'])
        relief=node('Bump',-680,-1160)
        relief.inputs['Distance'].default_value=.00046
        relief.inputs['Strength'].default_value=.52
        link(finish_pass.outputs['Fac'],relief.inputs['Height'])
        link(relief.outputs['Normal'],height.inputs['Normal'])
    if tinted:
        rgb_node=node('VertexColor',-425,780)
        rgb_node.layer_name='BELLS_Temper'
        # A ragged etch, rubbed bright on the rounded shoulders of the tubes.
        g=node('Attribute',-440,-900)
        g.attribute_name='BELLS_Overbraze'
        add=node('Math',80,-880)
        add.operation='ADD'
        link(g.outputs['Fac'],add.inputs[0])
        link(gloss.outputs[0],add.inputs[1])
        link(add.outputs[0],p.inputs['Roughness'])
        fine=node('MapRange',-170,515)
        for i,v in enumerate((low,high,.58,1.31),1):
            fine.inputs[i].default_value=v
        link(finish,fine.inputs[0])
        tone=node('MixRGB',100,500)
        tone.blend_type='MULTIPLY'
        tone.inputs[0].default_value=1.
        link(rgb_node.outputs[0],tone.inputs[1])
        link(fine.outputs[0],tone.inputs[2])
        link(tone.outputs[0],p.inputs['Base Color'])
    elif brushing:
        # Small discontinuities in the oxide layer and the turned tool marks.
        tarnish=node('MixRGB',70,540)
        tarnish.inputs[1].default_value=tuple(k*.50 for k in rgb)+(1.,)
        tarnish.inputs[2].default_value=tuple(k*1.25 for k in rgb)+(1.,)
        haze=node('MapRange',-180,660)
        for i,v in enumerate((.355,.595,.0,1.),1):
            haze.inputs[i].default_value=v
        link(finish,haze.inputs[0])
        link(haze.outputs[0],tarnish.inputs[0])
        link(tarnish.outputs[0],p.inputs['Base Color'])
    return mat


def finishes():
    grain=milling_grain()
    return dict(
        tube=metal('Drawn stainless • temper',TINTS[2],.805,.361,58.,.00049 if grain else .00076,True,grain),
        strap=metal('Shrunk bands',(.232,.240,.245),.81,.357,48.,.00092,False,grain),
        edge=metal('Turned nickel',(.59,.598,.603),.93,.238,76.,.00053,False,grain),
        seat=metal('Passivated washer',(.184,.197,.222),.67,.424),
        nut=metal('Cadmium fasteners',(.374,.357,.317),.76,.334,66.),
        dark=metal('Oxidised sockets',(.043,.046,.052),.37,.55),
        machined=metal('Lapped nickel',(.61,.581,.503),.965,.085,77.,.000022,False,grain),
        edge_blue=metal('Blue oxide',(.128,.124,.121),.92,.323,59.,.00029,False,grain),
        edge_warm=metal('Dressed edge',(.286,.254,.218),.89,.327,59.,.00037,False,grain),
        land_dull=metal('Honed shoulder',(.315,.263,.205),.88,.31,82.,.00021,False,grain),
        brushed=metal('Draw filed return',(.071,.063,.061),.89,.52,51.,.00063,False,grain),
        lip=metal('Rolled stainless',(.54,.539,.515),.85,.279,56.,.00053,False,grain),
        bore=metal('Hot wall',(.068,.061,.056),.51,.5),
        weld=metal('Seam alloy',(.325,.272,.202),.58,.382,95.,.0005),
        wire=metal('Insulated braid',(.178,.158,.131),.56,.384,228.,.00032),
        conduit=metal('Steel sheath',(.512,.555,.568),.81,.293,142.,.00031),
        lockplate=metal('Drawn nickel wire',(.685,.661,.602),.64,.32,83.,.00014),
        nickel=metal('Latch screws',(.525,.509,.467),.79,.273,74.),
        bronze=metal('Annealed plating',(.311,.246,.174),.71,.374,80.),
        land=metal('Cold rolled land',(.57,.594,.623),.93,.18,77.,.000076,False,grain),
        lagging=metal('Creased aluminised cloth',(.62,.55,.439),.64,.36,161.,.00044),
        foil=metal('Embossed feed lagging',(.55,.519,.451),.78,.37,37.,.0035),
        burnish=metal('Burnished lands',(.608,.513,.371),.88,.239,60.,.00029,False,grain))



# On the bracket lens 1 degree of arc spans about 12 pixels. Only the
# outboard sector is visible. Keep the same 360 seams right round each
# chamber. Move section samples from the hidden back to the front.
def detailed(idx, degrees):
    return abs((degrees - (49 if idx==2 else -49) + 180)%360 - 180)<69


def furnace(idx):
    """Alloy variation and temper fronts along the drawn tubes.

    Some groups were cleaned together. A few draws have a different
    polish, some still have an oxide trail where the solder ran. The
    fronts advance unevenly but they follow the brazing fixture.
    """
    tool=Random(SEED+idx*125)
    group=0
    runs=[]
    for k in range(TUBES):
        if group<=0:
            group=tool.randint(3,11)
            fired=tool.uniform(.12,.62)
            mill=tool.uniform(-.107,.068)
        group-=1
        a=tau*k/TUBES
        front=.044*cos(9*a+idx)+.023*cos(23*a-idx)+tool.gauss(0,.021)
        cleaned=tool.random()<.083
        iron=tool.uniform(.55,.99) if tool.random()<.24 else 0.
        runs.append((front,fired, mill, cleaned, iron,
                     tool.uniform(.105,.465),tool.uniform(.064,.208)))
    return runs


def anneal(z,run,bloom,overlap):
    slide,fired,mill,cleaned,iron,mid,width=run
    d=z-slide
    straw=fired*exp(-((d-.138)/.087)**2)
    plum=fired*exp(-((d-.237)/.076)**2)
    blue=fired*exp(-((d-.376)/.129)**2)
    streak=iron*exp(-((z-mid)/width)**2)
    # Recessed faces at the foot of the rings are dull from the oven.
    shade=(1.+mill+.22*cleaned)*(1.-.51*streak)*(1.-.24*overlap)
    polish=.11*streak+.029*overlap-.063*cleaned-.14*mill
    r=1. + .64*straw+.17*plum-.15*blue+.25*bloom
    g=1. - .11*straw-.32*plum-.10*blue-.09*bloom
    b=1. - .59*straw-.13*plum+.10*blue-.24*bloom
    return (r*shade,g*shade,b*shade),polish


def jacket(e, idx, m, hero):
    # Cooling channels are drawn down into a shallower relief toward the throat.
    # Broad crown, narrow joint. The dark valley follows the same topology.
    rng=Random(SEED+idx)
    rows=([.012,.055,.079,.097,.132,.167,.193,.218,.25,.30,.349,.395,
           .435,.50,.552,.596,.685,.78,.855,.95,1.14]
          if hero else [.012,.24,.64,.95])
    rows += [1.33,1.63,1.95,2.08,2.18,2.29,2.42,2.74]
    section=[(0.,1.,.65),(.108,.62,.88),(.185,.27,.98),(.295,.081,1.),
             (.5,0.,1.),(.705,.081,1.),(.815,.27,.97),(.892,.62,.88)]
    coarse=[(0.,1.,.62),(.25,.11,1.),(.75,.11,1.)]
    sections=[section if hero and detailed(idx,k) else coarse for k in range(TUBES)]
    n=sum(map(len,sections))
    runs=furnace(idx) if hero else []
    base=({2:(.311,.295,.281),3:(.258,.249,.248)}[idx] if hero else TINTS[idx-1])
    v=[]; f=[]; temper=[]; polish=[]
    # Individual draws and silver alloy with different furnace histories.
    tones=[]
    for k in range(TUBES):
        l=rng.uniform(.93,1.06)
        h=rng.gauss(0,.04)
        tones.append((l,h,rng.uniform(.68,1.27),rng.uniform(-.00021,.00024)))
    # Draw tolerances below a millimetre. A brazed pair shares its seam.
    offsets=[rng.gauss(0.,.00043) for _ in range(TUBES)]
    for i,z in enumerate(rows):
        r=radius(z)
        for k,(light,h,depth,d) in enumerate(tones):
            straw=.056*exp(-((z-.135)/.132)**2)
            hot=h+straw-.06*exp(-((z-.49)/.24)**2)
            val=light*rng.uniform(.94,1.06)
            dull=bloom=0.
            polish_shift=rng.uniform(-.028,.028)+h*.31
            local=(k+.5)*360/TUBES
            for a,u in BLOOMS.get(idx,()):
                diff=(local-a+180)%360-180
                stain=exp(-(diff/4.7)**2-((z-u)/.068)**2)
                bloom+=stain
                hot+=(.07 if hero else .19)*stain
                val*=1-.25*stain
            for a,u in DULL_SPOTS.get(idx,()):
                diff=(local-a+180)%360-180
                dull+=exp(-(diff/5.1)**2-((z-u)/.093)**2)
            val*=1-.22*dull
            braze=(k if k<180 else k-360) in BRAZES.get(idx,())
            color=[a*val*factor for a,factor in zip(base,(1+hot,1.,1-hot))]
            if hero:
                contact=min(abs(z-b) for b in Z[:5])
                shift,pol=anneal(z,runs[k],bloom,exp(-(contact/.029)**2))
                color=[c*d for c,d in zip(color,shift)]
                polish_shift+=pol
                if runs[k][3]:
                    depth*=.78
                    polish_shift-=.037
                # Between the bands on the shaded bell, the loosely
                # dressed crowns still show the drag of the draw bench.
                # Keep the shoulders bright and the seams in oxide.
                if idx==2:
                    g=exp(-((z-.574)/.197)**2)
                    depth*=1.+.26*g
                    bright=.39*g*(1.+.62*cos(5.7*k)-.47*cos(1.33*k))
                    color=[c*(1.+bright) for c in color]
                    polish_shift-=.055*g
                if z>.36:
                    # Below the band a handful of shoulders remain
                    # smoother from fitting the support in the jig.
                    if k in (39,40,52,65,76,77,303,321,322):
                        polish_shift-=.087
                        depth*=1.16
            for u,pit,c in sections[k]:
                a=tau*(k+u)/TUBES
                a+=offsets[k]*(1-u)+offsets[(k+1)%TUBES]*u
                rr=r+(d-.00203*pit*depth+rng.uniform(-.000084,.000084))*r/EXIT
                if hero:
                    c*=1.-.28*pit
                    if idx==2:
                        c*=1.-min(1.,pit*1.85)*.36*g
                    if u<.12 and braze:
                        # A few seams carry higher, uneven silver fillets.
                        c*=rng.uniform(1.29,1.91)
                clean_edge=exp(-((min(u,1-u)-.135)/.110)**2)
                etch=-.078 if braze and u<.12 and hero else 0.
                polish.append(.137*dull-.118*clean_edge+.078*pit+polish_shift+etch)
                if braze and u<.12:
                    rr+=rng.uniform(.00034,.00098)*pit
                    a+=rng.uniform(-.00025,.00024)
                    c=max(c,.76)
                v.append(pos(rr,a,z))
                temper.extend((min(.89,color[0]*c),min(.89,color[1]*c),
                               min(.89,color[2]*c),1.))
        if i:
            for j in range(n):
                a=(i-1)*n+j; q=(i-1)*n+(j+1)%n
                f.append((a,q,q+n,a+n))
    data=mesh('Coolant jacket',v,f,[m['tube']])
    attr=data.color_attributes.new(name='BELLS_Temper',type='FLOAT_COLOR',domain='POINT')
    attr.data.foreach_set('color',temper)
    wear=data.attributes.new(name='BELLS_Overbraze',type='FLOAT',domain='POINT')
    wear.data.foreach_set('value',polish)
    if hero:
        for k,station in zip(BRAZES[idx],FILLETS[idx]):
            silver_fillet(e.parent,idx,m,k,station,offsets[k%TUBES])
    e.data=data
    e['channels']=TUBES


def bore(m,hero):
    path=[(z,radius(z)-.027,0) for z,r in reversed(b.J2_PROFILE)]
    path[-1]=(.010,EXIT-.027,0)
    return ring_mesh('Chamber bore',path,[m['bore']],160 if hero else 80)


def exit_bead(m,hero):
    # Maintains a .98 m exit radius. Slightly proud roll with two turned lands.
    sec=[(.030,-.018,0),(.028,-.0278,0),(.005,-.028,0),
         (.001,-.025,0),(0.,-.021,1),(0.,0.,1),(.0007,.0013,1),
         (.0021,.0023,1),(.0045,.00295,1),(.008,.0035,1),(.014,.00374,0),
         (.0155,.0029,2),(.017,.00278,1),(.019,.00301,1),(.023,.0035,0),
         (.026,.0003,0),(.029,-.002,0),(.031,-.010,0),(.030,-.018,0)]
    return ring_mesh('Wire roll and lands',[(z,EXIT+r,s) for z,r,s in sec],
                     [m['lip'],m['edge'],m['seat']],384 if hero else 128)


def shoulder(z,h):
    """Turned roll, absolute radius before its bed allowance."""
    return radius(z)+.0128+.12*h-3.88*(h+.005)**2


def strap(m,band,hero,idx):
    z=Z[band]
    hi=hero and band<5
    # The lower strap carries the exit studs. Rolled flanges frame the
    # narrow, blued centre of each of the other reinforcing bands.
    d=.019 if not band else .013
    section=[(-.018,-.005,2),(-.018,d-.003,0),(-.017,d-.001,1),
             (-.015,d,0),(-.013,d,0),(-.011,d-.001,2),
             (-.009,d-.001,0),(.007,d-.001,0),(.010,d-.001,0),
             (.012,d,0),(.0145,d,1),(.016,d-.0001,1),
             (.0175,d-.0013,0),(.018,d-.003,0),(.018,.002,2),
             (.018,-.0045,2),(-.018,-.005,2)]
    if not hi:
        section=[section[i] for i in (0,2,4,10,13,15,16)]
    else:
        # Burnished shoulder on the lower edge of the hoop. Formed against
        # a radius, ending just shy of the full diameter at the seat.
        if not band:
            toe=[(-.020,-.005,2),(-.020,.011,2),(-.019,.013,0),
                 (-.017,.0149,2),(-.016,.0154,0),(-.011,.0168,0),
                 (-.008,.017,2),(-.006,.017,0),
                 (-.002,.01825,0),(.001,d-.00038,0)]
        else:
            def land(h):
                return shoulder(z,h)-radius(z+h)
            toe=[(-.018,-.005,2),(-.018,land(-.018)-.002,2),
                 (-.017,land(-.017)-.00042,0)]
            toe += [(h,land(h),4) for h in (-.016,-.013,-.009,-.005,-.001,.002)]
            toe += [(.005,land(.005),0)]
        section=toe+section[7:]
    # Only alter the outer stock. Keep the inside edge in the tube skin.
    section=[(h,dz+bed(band) if dz>.002 else dz,s) for h,dz,s in section]
    mats=[m['strap'],m['edge'],m['seat'],m['burnish'],m['land']]
    if hi and band==2:
        mats[4]=m['brushed' if idx==3 else 'land_dull']
    if hi and band in (3,4):
        # On the upper rolls the shop left the brushed finish intact
        # except for local polishing at the joint.
        mats[4]=m['lip']
    if hi and band:
        # Measured stations stay fixed. Only the rolled stock varies in width.
        w=WIDTHS[band]
        section=[(h*w,r,s) for h,r,s in section]
    if hi:
        # Rolled corners and the flat face of the shoulder tarnish
        # differently. The heat treatment survives on the inward face.
        mats.extend([m['edge_warm'],m['edge_blue'],m['machined']])
        if idx==3 and band==2:
            # Filed face below the shoulder on the narrow band.
            mats[6]=m['brushed']
        if idx==2 and band in (1,2):
            # The first two rolls have small lands just off-parallel to the
            # axis. As the skirt falls past its normal, its reflection
            # walks through the polished section between lug and pickup.
            slope,curve=(.084,1.26) if band==1 else (.111,2.75)
            for i,(h,r,s) in enumerate(section[2:9],2):
                r0=radius(z)+bed(band)+.01305+slope*h-curve*(h+.004)**2
                section[i]=(h,r0-radius(z+h)-(.00015 if i==2 else 0.),s)
        a=13 if not band else 12
        for i,slot in enumerate(((1,5,5,5,6),(1,1,0,5,6),(5,5,6,6,6),
                                (5,6,0,6,2),(1,5,6,5,6))[band],a):
            h,r,_=section[i]
            section[i]=(h,r,slot)
    n=320 if hi else (128 if hero else 96)
    data=ring_mesh('Hoop %02d'%(band+1),[(z+h,radius(z+h)+r,s) for h,r,s in section],
                   mats,n)
    if hi:
        roll=Random(SEED+band*13+idx)
        # A shallow crown across the polished face. A little runout and
        # local burnishing soften the reflected horizon between the bolts.
        drawing=[roll.gauss(0,.00014) for _ in range(n)]
        for j in range(n):
            warp=(drawing[(j-1)%n]+drawing[j]*2+drawing[(j+1)%n])*.42
            wear=roll.uniform(-.000085,.000085)
            # Differential set either side of each stud under load.
            if not band:
                bolt=j*STUDS/n
                load=.5-.5*cos(tau*bolt)
                warp+=.00037*(.5-load)*(1.+roll.uniform(-.41,.54))
                wear+=.000157*sin(tau*bolt)
            if idx==2 and band in (1,2) and 46<360*j/n<88:
                wear*=.22
                warp*=.37
            for k in range(2,10):
                vertex=data.vertices[n*k+j]
                vertex.co.xy=vertex.co.xy*(1.+(wear+warp)*((10-k)/7. if not band else .39))
            for k in range(13,17):
                vertex=data.vertices[n*k+j]
                vertex.co.z+=warp*.54+roll.uniform(-.000031,.000031)
        # Turned facets, locally dressed by hand outboard of the lug.
        # The polished return can reflect the receding lip at grazing angles.
        for j in range(n):
            theta=(j+.5)*360/n
            if theta>180: theta-=360
            if idx==2 and band in (1,2) and 47<theta<87:
                for row in range(3,8):
                    data.polygons[row*n+j].material_index=7
            if idx==3 and band in (1,2):
                # The shoulders were hand blended either side of the
                # scarf. Short overlapping passes leave a broken edge.
                delta=theta+61
                if band==1 and (-14<delta<10 or -46<theta<-39):
                    for row in range(3,roll.randint(5,8)):
                        data.polygons[row*n+j].material_index=6
                if band==2:
                    for row in range(11,17):
                        data.polygons[row*n+j].material_index=6
                    data.polygons[15*n+j].use_smooth=False
        data.update()
    if hi:
        # Four dressed edges on 2, three on 3. Short arcs under a tool,
        # with incomplete passes at the ends of each stroke.
        arcs={2:((53,7),(79,8),(46,9),(40,6)),3:((-55,8),(-63,7),(-32,5))}
        if band<len(arcs[idx]):
            ang,width=arcs[idx][band]
            for j in range(n):
                diff=abs((360*(j+.5)/n-ang+180)%360-180)
                if diff<width*roll.uniform(.79,1.21):
                    for row in ((13,14) if not band else (12,13)):
                        data.polygons[row*n+j].material_index=3
    elif band in POLISH[idx]:
        rng=Random(SEED*idx+band)
        a=radians((-14,64,-39,118,-75)[idx-1])+rng.uniform(-.25,.25)
        span=rng.uniform(.071,.28)
        for j in range(n):
            if cos(tau*j/n-a)>cos(span) and rng.random()>.08:
                for row in ((12,13,14) if hi else (2,3)):
                    data.polygons[row*n+j].material_index=3
    return data


def stud_mesh(m,dark,hero,finish='nut'):
    # The axis of the linked fastener is +Z. Its foot keys into the collar.
    sh=m['dark'] if dark else m['seat']
    washer=[(-.0052,.009,0),(-.0052,.015,0),(.0006,.0158,0),
            (.0021,.0141,0),(.0021,.008,0)]
    if hero and dark:
        washer=[(-.0052,.009,0),(-.0052,.0165,0),(.0016,.0172,0),
                (.0035,.0158,0),(.0035,.008,0)]
    head=[(.0016,.0105,1),(.003,.0121,1),(.010,.0121,1),
          (.0118,.0103,1),(.0118,.006,2),(.011,.0055,2),(.011,.00498,3),(.0136,.00498,1),(.0142,.0042,3)]
    if not hero:
        head=[head[i] for i in (0,2,3)]
        washer=[washer[i] for i in (1,3,4)]
    v=[]; f=[]; slots=[]; smooth=[]
    for n,prof in ((12 if hero else 8,washer),(6,head)):
        for i,(z,r,k) in enumerate(prof):
            offset=len(v)
            v.extend(pos(r,j*tau/n,z) for j in range(n))
            if i:
                for j in range(n):
                    a=offset+j; c=offset+(j+1)%n
                    f.append((a-n,c-n,c,a))
                    slots.append(prof[i-1][2]);smooth.append(n!=6)
    f.append(tuple(range(offset,offset+6)))
    slots.append(3 if hero else 1);smooth.append(False)
    if hero:
        # Wrench wear breaks a few facets and the chamfer on the nut.
        for i in (1,2,3):
            slots[48+6+i]=4
        slots[48+12+4]=4
    data=mesh('Stud and seat',v,f,[sh,m[finish],m['dark'],m['seat'],m['nickel']],slots,False)
    data.polygons.foreach_set('use_smooth',smooth)
    return data


def flanged_locknut(m,finish,dark):
    """12 point socket lands pressed on a circular washer face.

    The narrow flats are alternately dulled and rubbed by the socket.
    The stud projects a few mm above the internally locked collar.
    """
    v=[];f=[];slots=[];smooth=[]
    # Axial height, outer radius, recess on each alternate flat, finish.
    sec=[(-.006,.013,0,0),(-.002,.0164,0,0),(.001,.0164,0,0),
         (.0023,.0155,0,0),(.0023,.014,0,3),(.0044,.0138,0,1),
         (.005,.0127,.002,1),(.0117,.0127,.002,1),(.0132,.011,.0015,1),
         (.0132,.0097,0,1),(.015,.0089,0,1),(.015,.0054,0,2),
         (.014,.0048,0,3),(.0172,.0048,0,3),(.0177,.0039,0,3)]
    n=24
    for k,(z,r,relief,_) in enumerate(sec):
        for i in range(n):
            v.append(pos(r-(i%2)*relief,tau*i/n,z))
            if k:
                l=(k-1)*n+i
                h=(k-1)*n+(i+1)%n
                f.append((l,h,h+n,l+n))
                rubbed=k==7 and i in (1,2,3,12,13,20)
                slots.append(4 if rubbed else sec[k-1][3])
                smooth.append(k in (1,2,3,5,10,13,14))
    f.append(tuple(range(len(v)-n,len(v))))
    slots.append(3);smooth.append(False)
    mats=[m['dark' if dark else 'seat'],m[finish],m['dark'],m['strap'],m['nickel']]
    data=mesh('Twelve point and retainer',v,f,mats,slots,False)
    data.polygons.foreach_set('use_smooth',smooth)
    return data


def fasteners(root, idx, m, cache, hero):
    rng=Random(SEED+10*idx)
    shop=Random(SEED-19*idx)
    z=Z[0]
    for j in range(STUDS):
        angle=(j+.5)*tau/STUDS
        # The bolt circle remains drilled to pitch. Play in a seat is
        # submillimetric and head heights differ at final tightening.
        visible=hero and detailed(idx,(j+.5)*360/STUDS)
        if visible:
            angle+=shop.uniform(-.00065,.00065)
        nz=(radius(z-.002)-radius(z+.002))/.004
        q=Vector((cos(angle),sin(angle),nz)).to_track_quat('Z','Y')
        q=q@Quaternion((0.,0.,1.),rng.uniform(-pi,pi))
        dark=(idx,j) in BLACK_SEATS
        finish=rng.choices(('nut','nickel','bronze'),(.72,.145,.135))[0] if hero else 'nut'
        flange=visible and j in REWORK[idx]
        if flange:
            finish='bronze' if j%2 else 'nickel'
        elif visible and j in RUBBED[idx]:
            finish='lockplate'
        key='seat',dark,visible,finish,flange
        if key not in cache:
            cache[key]=(flanged_locknut(m,finish,dark) if flange else
                        stud_mesh(m,dark,visible,finish))
        bolt_z=z+shop.uniform(-.00062,.00062) if visible else z
        nut=part(root,cache[key],'Rim nut',pos(radius(bolt_z)+.0181+bed(0),angle,bolt_z),q)
        nut.scale.z=rng.uniform(.916,1.034)
        if visible:
            nut.scale.z*=shop.uniform(.96,1.105)
            nut.scale.x=nut.scale.y=shop.uniform(.981,1.025)


def surface_frame(z, angle):
    # X normal, Y along the strap, Z follows the cooling tubes.
    slope=(radius(z-.001)-radius(z+.001))/.002
    return Quaternion((0,0,1),angle) @ Quaternion((0,1,0),-atan2(slope,1.))


def clevis(m):
    """Small bent-up ears with rolled edges. Width follows the band."""
    # Section winding is seen from -Y. Chamfers at the two sides are cut in.
    side=[(-.001,-.014),(.006,-.014),(.015,-.010),(.020,-.005),(.020,.006),
          (.016,.010),(.006,.014),(-.001,.014)]
    v=[]; f=[]; s=[]; n=len(side)
    for y,t in ((-.005,.90),(-.004,1.),(.004,1.),(.005,.90)):
        offset=len(v)
        v.extend((.009+(x-.009)*t,y,z*t) for x,z in side)
        if offset:
            for j in range(n):
                a=offset+j; c=offset+(j+1)%n
                f.append((a-n,a,c,c-n))
                s.append(0 if abs(y)<.0045 else 1)
    f.extend([tuple(range(n)),tuple(reversed(range(offset,offset+n)))])
    return mesh('Tension ear',v,f,[m['strap'],m['edge']],s+[0,0],False)


def through_pin(m):
    # Ends of the tie rod are upset. The nut and the head are different depths.
    path=[(-.027,.0001,0),(-.027,.0067,0),(-.026,.0081,0),
          (-.021,.0081,1),(-.021,.010,1),(-.019,.010,1),
          (-.019,.0045,2),(.019,.0045,1),(.019,.010,1),
          (.021,.010,0),(.021,.0082,0),(.027,.0082,0),(.028,.007,0),
          (.028,.0042,1),(.031,.0042,1),(.031,.0001,1)]
    return ring_mesh('Drawbolt',path,[m['nut'],m['edge'],m['seat']],6,smooth=False)


def draw_lock(root,idx,j,m,cache,p,q):
    """Anti-rotation hardware on the exposed sides of the strap ears.

    A thin folded tab on the nut side. The opposing bolt head beds on
    a round washer. The two outer clamps have a small reinforcing foot.
    """
    if 'washer' not in cache:
        cache['washer']=ring_mesh('Thrust washer',[
            (-.001,.005,0),(-.001,.0106,0),(-.0005,.0111,1),
            (.001,.0111,1),(.0014,.0106,0),(.0014,.005,0),
            (-.001,.005,0)],[m['seat'],m['lockplate']],18)
        # Bent blank, its shorter toe folded over one flat of the nut.
        path=[(-.010,.019),(.007,.019),(.008,.0195),(.0088,.0208),
              (.0088,.0271),(.0074,.0271),(.0074,.0216),
              (.0066,.0209),(-.010,.0209)]
        n=len(path)
        verts=[(x,y,z) for z in (-.0059,.0059) for x,y in path]
        faces=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        faces.extend((tuple(range(n-1,-1,-1)),tuple(range(n,n*2))))
        cache['tab']=mesh('Folded tab',verts,faces,[m['nickel'],m['burnish']],
                          [0,1,1,0,1,0,0,0,0,1,1],False)
        cache['foot']=probe_base('Saddle foot',.071,.033,-.004,.0034,
                                 m['strap'],m['burnish'])
    pin=p+q@Vector((.011,0,0))
    part(root,cache['washer'],'Head washer',pin+q@Vector((0,-.020,0)),
         q@Quaternion((1,0,0),-pi/2))
    turn=(0.,pi/3,-pi/3,0.)[j]
    part(root,cache['tab'],'Keeper',pin,q@Quaternion((0,1,0),turn))
    if j>=JOINTS:
        part(root,cache['foot'],'Ear doubler',p,q)


def fittings(root, idx, m, cache):
    """Seat four paired lugs, the first two on lapped reinforcing plates."""
    if 'ear' not in cache:
        cache['ear']=clevis(m)
        cache['pin']=through_pin(m)
        if b.AFT:
            cache['bright_pin']=through_pin(m)
            cache['bright_pin'].materials[0]=m['lockplate']
            cache['bright_pin'].materials[2]=m['nickel']
        cache['lock']=stud_mesh(m,False,False)
    rng=Random(SEED+97*idx)
    for j in range(LUGS):
        a=radians(CLOSURES[idx-1][j])
        z=Z[j+1]
        q=surface_frame(z,a)
        r=radius(z)+bed(j+1)
        if j<JOINTS:
            span=(.126 if j else .113)/r
            prof=[(-.016,.010,0),(-.016,.015,1),(-.014,.017,1),
                  (-.012,.0175,0),(.012,.0175,0),(.014,.0174,1),
                  (.015,.016,0),(.015,.010,0),(-.016,.010,0)]
            data=ring_mesh('Scarf doubler',[(z+h,radius(z+h)+bed(j+1)+d,s) for h,d,s in prof],
                           [m['seat'],m['lip']],9,a-span/2,span)
            part(root,data,'Scarf %d.%d'%(idx,j+1))
            for sign in (-1,1):
                t=a+sign*(span*.5-.012/r)
                outward=surface_frame(z,t) @ Quaternion((0,1,0),pi/2)
                head=outward @ Quaternion((0,0,1),rng.uniform(-pi,pi))
                screw=part(root,cache['lock'],'Lock screw',pos(r+.0175,t,z),head)
                screw.scale=(.58,.58,.49)
        p=Vector(pos(r+(.0169 if j<JOINTS else .0117),a,z))
        if b.AFT and (idx==2 or (idx==3 and j<2)):
            draw_lock(root,idx,j,m,cache,p,q)
        for sign in (-1,1):
            part(root,cache['ear'],'Strap ear',p+q@Vector((0.,sign*.014,0.)),q)
        pin='bright_pin' if b.AFT and (idx,j) in ((2,1),(2,2),(3,0)) else 'pin'
        part(root,cache[pin],'Cross pin',p+q@Vector((.011,0,0)),q@Quaternion((1,0,0),-pi/2))


def lower_seams(root,idx,m,cache):
    # Narrow scarf welds across the two turned lands on the exit ferrule.
    if 'toe' not in cache:
        sec=[(.004,-.001),(.007,.0016),(.011,.00415),(.016,.0038),
             (.020,.00395),(.023,.00378),(.027,.0005),(.029,-.003),(.004,-.001)]
        data=ring_mesh('Bead joint',[(h,EXIT+r,0) for h,r in sec],
                       [m['weld']],3,-.002,.004)
        for vt in data.vertices:
            vt.co.y+=.31*(vt.co.z-.017)
        data.update()
        cache['toe']=data
    for i in range(SEGMENTS):
        a=tau*(i+.11*idx)/SEGMENTS
        part(root,cache['toe'],'Bead joint',rotation=Quaternion((0,0,1),a))


def insulation(m,crease):
    """Thin metal-faced wrap on the exposed section of the main feed."""
    n=32
    v=[]; f=[]; slots=[]
    length=.814
    rng=Random(SEED+451+int(crease))
    for i in range(21):
        z=(i/20-.5)*length
        for j in range(n):
            a=j*tau/n
            dz=rng.uniform(-.005,.005) if i not in (0,20) else 0.
            dr=.0011*sin(7*a+z*8)+rng.uniform(-.0013,.0013)
            if crease:
                dr-=.006*exp(-((z-.040-.16*sin(a+.51))/.033)**2)
            if j in (0,n-1):
                dr+=.0026
            v.append(pos(.101+dr,a,z+dz))
            if i:
                l=(i-1)*n+j; h=(i-1)*n+(j+1)%n
                f.append((l,h,h+n,l+n))
                slots.append(1 if j==n-1 else 0)
    return mesh('Seamed insulation',v,f,[m['foil'],m['seat']],slots)


def feed_hardware(root,idx,line,m,cache):
    # The rigid sleeve follows the straight run of the original bent supply.
    path=[Vector(pt.co[:3]) for pt in line.data.splines[0].points]
    pa,pb=path[-1],path[-2]
    vec=(pb-pa).normalized()
    q=vec.to_track_quat('Z','Y')
    line.data.materials[0]=m['strap']
    creased=idx in CREASED
    if ('wrap',creased) not in cache:
        cache['wrap',creased]=insulation(m,creased)
    mid=pa+vec*.479
    part(root,cache['wrap',creased],'Insulated feed',mid,q)
    for side in (-1,1):
        polished=(idx,side) in COUPLERS
        if ('swage',polished) not in cache:
            sec=[(-.024,.088,0),(-.023,.102,0),(-.019,.107,1),(-.014,.109,0),
                 (.013,.109,0),(.017,.108,1),(.022,.104,0),(.023,.086,0)]
            cache['swage',polished]=ring_mesh('Swage',sec,
                [m['burnish' if polished else 'strap'],m['edge']],32)
        part(root,cache['swage',polished],'Pipe coupling',mid+side*.406*vec,q)


def upper_hardware(root,idx,old,m,cache):
    # Keep all four axis pairs, line runs, pump, injector and manifold.
    for o in old:
        if o.name.startswith('BELLS_Supply'):
            feed_hardware(root,idx,o,m,cache)
        if o.type=='CURVE' and o.name.startswith('BELLS_Line'):
            points=o.data.splines[0].points
            end,bend=Vector(points[-1].co[:3]),Vector(points[-2].co[:3])
            q=(bend-end).to_track_quat('Z','Y')
            if 'flare' not in cache:
                cache['flare']=ring_mesh('Return union',[(-.025,.040,0),(-.019,.05,0),
                    (.017,.05,1),(.021,.041,1)],[m['seat'],m['edge']],16)
            part(root,cache['flare'],'Return union',end.lerp(bend,.64),q)
    for j,(z,r) in enumerate(((GIMBAL-.476,.365),(GIMBAL-.341,.361))):
        key='collar',j
        if key not in cache:
            cache[key]=ring_mesh('Manifold flange',[(z-.018,r-.02,0),
                (z-.013,r,0),(z+.013,r,0),(z+.018,r-.02,0)],
                [m['edge']],48)
        part(root,cache[key],'Manifold flange')


def sweep(label,points,rad,mat,n=8):
    """Form a small bent tube with parallel-transport frames and closed ends."""
    points=list(map(Vector, points))
    verts=[]; faces=[]; smooth=[]
    side=Vector((0.,1.,0.))
    for j,p in enumerate(points):
        axis=(points[min(len(points)-1,j+1)]-points[max(0,j-1)]).normalized()
        if abs(axis.dot(side))>.9999:
            side=Vector((1.,0.,0.)) if abs(axis.x)<.95 else Vector((0.,0.,1.))
        side=(side-axis.dot(side)*axis).normalized()
        up=axis.cross(side)
        for i in range(n):
            a=i*tau/n
            verts.append(p+rad*(side*cos(a)+up*sin(a)))
            if j:
                x=(j-1)*n+i; y=(j-1)*n+(i+1)%n
                faces.append((x,y,y+n,x+n))
                smooth.append(True)
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    data=mesh(label,verts,faces,[mat],smooth=False)
    data.polygons.foreach_set('use_smooth',smooth+[False,False])
    return data


def support_block(m):
    # A clamp bridge over two instrument lines. Local X is the radial axis.
    xy=[(-.001,-.023),(.010,-.023),(.013,-.021),(.014,-.012),(.020,-.009),
        (.020,.009),(.014,.012),(.013,.021),(.010,.023),(-.001,.023)]
    n=len(xy)
    v=[];f=[];slots=[]
    for h,t in ((-.007,.93),(-.006,1.),(.006,1.),(.007,.93)):
        d=len(v)
        v.extend(((x-.008)*t+.008,y*t,h) for x,y in xy)
        if d:
            for i in range(n):
                a=d+i; q=d+(i+1)%n
                f.append((a-n,q-n,q,a))
                slots.append(0 if abs(h)<.0069 else 1)
    f.extend((tuple(reversed(range(n))),tuple(range(d,d+n))))
    return mesh('Line clamp',v,f,[m['seat'],m['lip']],slots+[0,0],False)


def probe_base(label, width, height, x0, x1, mat, rim):
    """Foot of a temperature pickup. Axes follow the local tube frame."""
    u=width*.5
    w=height*.5
    cut=min(u,w)*.41
    outline=[(-u,-w+cut),(-u+cut,-w),(u-cut,-w),(u,-w+cut),
             (u,w-cut),(u-cut,w),(-u+cut,w),(-u,w-cut)]
    v=[];f=[];s=[]
    for j,(x,scale) in enumerate(((x0,.92),(x0+.0011,1.),(x1-.0012,1.),(x1,.92))):
        v.extend((x-.48*y*y,y*scale,z*scale) for y,z in outline)
        if j:
            for i in range(8):
                a=(j-1)*8+i
                q=(j-1)*8+(i+1)%8
                f.append((a,q,q+8,a+8))
                s.append(int(j==3))
    f.extend((tuple(range(7,-1,-1)),tuple(range(24,32))))
    return mesh(label,v,f,[mat,rim],s+[0,0],False)


def jacket_wrap(points,creases,seed,m):
    """Folded lagging down the outside bend of a short sensing line."""
    v=[];f=[];s=[]
    rng=Random(seed)
    n=14
    side=Vector((1.,0.,0.))
    count=len(points)-1
    folds=((.32,.10,-.52),(.74,.105,2.3))[:creases]
    for j,p in enumerate(points):
        dz=(points[min(j+1,count)]-points[max(0,j-1)]).normalized()
        side=(side-side.dot(dz)*dz).normalized()
        y=dz.cross(side)
        t=j/count
        for i in range(n):
            a=i*tau/n
            r=.0089+rng.uniform(-.00038,.00035)+(.00082 if i==1 else 0.)
            for u,h,bias in folds:
                r-=.00194*exp(-((t-u-h*cos(a+bias))/.075)**2)
            if j in (0,count):
                r=.0049
            v.append(p+r*(cos(a)*side+sin(a)*y))
            if j:
                aa=(j-1)*n+i
                cc=(j-1)*n+(i+1)%n
                f.append((aa,cc,cc+n,aa+n))
                s.append(1 if j in (1,2,count-1,count) else 2 if i==1 else 0)
    return mesh('Pressed wrap',v,f,[m['lagging'],m['nickel'],m['bronze']],s)


def sensor(root,idx,m,cache,connection,axis):
    """A small brazed thermocouple shoe and the return to its cable.

    Reconstruction. Each shoe spans several channels. A formed lead
    takes up thermal movement between the shoe and the instrument bridge.
    """
    if 'shoe' not in cache:
        cache['shoe']=probe_base('Thermocouple seat',.077,.056,-.003,.005,
                                 m['bronze'],m['weld'])
        cache['tile']=probe_base('Plated shim',.071,.049,.004,.008,
                                 m['seat'],m['nickel'])
        cache['shell']=probe_base('Pickup shell',.034,.036,.006,.025,
                                  m['strap'],m['edge'])
        cache['shield']=ring_mesh('Shield gland',[
            (-.017,.0042,0),(-.017,.0082,0),(-.015,.0092,0),
            (-.009,.0092,1),(-.008,.0113,1),(.009,.0113,1),
            (.010,.0088,0),(.014,.0088,0),(.015,.0077,1),
            (.018,.0077,1),(.018,.0032,0)],
            [m['bronze'],m['burnish']],8,smooth=False)
        cache['union']=ring_mesh('Probe nut',[
            (-.010,.0042,0),(-.009,.0092,0),(-.006,.0092,1),
            (-.004,.0111,1),(.006,.0111,1),(.007,.009,0),
            (.009,.0088,0),(.009,.0047,0)],
            [m['edge'],m['nut']],6,smooth=False)
        cache['shoe screw']=stud_mesh(m,True,True,'nickel')
    angle,z=((63.6,.264) if idx==2 else (-78.4,.303))
    sign=1 if idx==2 else -1
    rot=surface_frame(z,radians(angle))
    p=Vector(pos(radius(z),radians(angle),z))
    for label,key in (('Sensor foot','shoe'),('Compression plate','tile'),('Pickup','shell')):
        part(root,cache[key],label,p,rot)
    for k in (-1,1):
        screw=part(root,cache['shoe screw'],'Pickup stud',
                   p+rot@Vector((.008,k*.025,0.)),
                   rot@Quaternion((0,1,0),pi*.5)@Quaternion((0,0,1),.41*k*idx))
        screw.scale=(.585,.585,.45)
    # Rolled braze where the flat pad meets the round shoulders.
    rng=Random(439*idx)
    for k in (-1,1):
        edge=[]
        for i in range(24):
            t=i/23
            y=.058*(t-.5)
            edge.append((-.48*y*y+rng.uniform(.0005,.0016),y,
                         k*(.027+.0015*sin(pi*t)+rng.uniform(-.00058,.00058))))
        part(root,sweep('Weld heel',edge,.00275,m['weld'],7),'Shoe braze',p,rot)
    # The tee seats directly on the steel line.
    q=axis.to_track_quat('Z','Y')
    part(root,cache['shield'],'Tee on braid',connection,q)
    start=p+rot@Vector((.016,0.,.012*sign))
    lift=rot@Vector((.009,0,sign*.082))
    tug=rot@Vector((.004,sign*.084,0.))
    # A quarter bend with enough radius to clear the tube crowns.
    path=[]
    for i in range(37):
        t=i/36.
        u=1.-t
        path.append(start*u**3+(start+lift)*(3*u*u*t)+
                    (connection+tug)*(3*u*t*t)+connection*t**3)
    part(root,sweep('Probe wire',path,.0052,m['conduit'],10),'Sheathed jumper')
    part(root,cache['union'],'Probe nut',path[3],
         (path[4]-path[2]).to_track_quat('Z','Y'))
    part(root,cache['union'],'Probe nut',path[33],
         (path[34]-path[32]).to_track_quat('Z','Y'))
    sleeve=jacket_wrap(path[6:31],2 if idx==2 else 1,idx*581,m)
    part(root,sleeve,'Elbow jacket')


def strain_relief(root,idx,m,cache,side,points):
    """A crimp stop ahead of the bridge and a short strain relief.

    A very short concertina of swaged braid follows a straight part of
    the run. Clamp it in a drawn ferrule. No added motion relative to
    the supporting pressure band.
    """
    if 'ferrule_stop' not in cache:
        cache['ferrule_stop']=ring_mesh('Crimp',[
            (-.013,.0033,0),(-.012,.0052,0),(-.010,.0061,1),
            (-.008,.0064,0),(-.007,.0064,0),(-.006,.0057,0),
            (-.005,.0057,0),(-.004,.0064,0),(.006,.0064,0),
            (.007,.0055,1),(.008,.0055,1),(.009,.0064,0),
            (.011,.0064,1),(.012,.0052,1),(.013,.0035,0)],
            [m['lockplate'],m['bronze']],10)
        corr=[(-.027,.0036,0),(-.025,.0051,0)]
        for j in range(8):
            z=-.023+j*.006
            corr.extend([(z,.0067,1),(z+.0015,.0067,0),(z+.004,.00568,0)])
        corr.extend([(.024,.0056,1),(.026,.0058,1),(.027,.0035,0)])
        cache['flex']=ring_mesh('Braid shoulder',corr,[m['seat'],m['lockplate']],10)
    # Different lengths on each leg. Stay clear of the branch takeoff.
    for j in ((6,17,29) if idx==2 else (5,14,20)):
        if j in (6,14) and side<0:
            continue
        q=(points[j+1]-points[j-1]).to_track_quat('Z','Y')
        crimp=part(root,cache['ferrule_stop'],'Swaged stop',points[j],q)
        crimp.scale.z=.71 if j<8 else 1.
    a=20 if idx==2 else 12
    if side==(1 if idx==2 else -1):
        q=(points[a+1]-points[a-1]).to_track_quat('Z','Y')
        part(root,cache['flex'],'Strain relief',points[a],q)


def instruments(root,idx,m,cache):
    """Reconstructed instrumentation runs on the two near jackets.

    Each pair is fixed to the hoops, with a little formed slack between
    restraints. The lines tuck back in at the nearest rigid return.
    """
    if 'saddle' not in cache:
        cache['saddle']=support_block(m)
        cache['buckle']=probe_base('Bridge cap',.023,.015,.0188,.0226,
                                   m['bronze'],m['lockplate'])
        cache['endcap']=ring_mesh('Compression nut',[
            (-.011,.003,0),(-.010,.005,0),(-.004,.005,1),(-.003,.0064,1),
            (.005,.0064,1),(.006,.005,0),(.009,.005,0),(.010,.003,0)],
            [m['edge'],m['nut']],8,smooth=False)
    rng=Random(SEED*33+idx)
    start=radians(PICKUPS[idx])
    target=radians(45 if idx==2 else -45)
    poses=[]
    for j,z in enumerate(Z[:7]):
        a=start+(.0031 if idx==3 else -.0038)*j+rng.uniform(-.0015,.0015)
        t=bed(j)+(.0178 if not j else .0125)
        rot=surface_frame(z,a)
        p=Vector(pos(radius(z)+t,a,z))
        poses.append((p,rot))
        clamp=part(root,cache['saddle'],'Line clamp',p,rot)
        # The first bridge seats between two adjacent flange washers.
        span=1. if j else .684
        clamp.scale.y=span
        if b.AFT and j in (1,2,3):
            part(root,cache['buckle'],'Saddle cover',p,rot)
        for y in (-.016*span,.016*span):
            screw=part(root,cache['lock'],'Bridge screw',p+rot@Vector((.0123,y,0.)),
                       rot@Quaternion((0,1,0),pi/2))
            screw.scale=(.416,.416,.394) if j else (.256,.256,.295)
    # Each lead approaches the collector from the same final saddle.
    # Keep its angle independent of the tee's sample index and of the
    # other lead's final angle on the return.
    last_angle=a
    for side in (-1,1):
        points=[]
        offshoot=1 if idx==2 else -1
        material=m['conduit'] if side==offshoot else m['wire']
        for j,(p,q) in enumerate(poses):
            shoe=p+q@Vector((.0135,.0051*side,0.))
            if j:
                # Smooth bows shaped separately on each side of the bridge.
                rise=rng.uniform(.002,.009)
                bow=rng.uniform(-.001,.004)
                if b.AFT and j in (1,2,3,4):
                    rise+=rng.uniform(.001,.005)
                    bow+=rng.uniform(.001,.005)
                for k in range(1,8):
                    t=k/8.
                    points.append(previous.lerp(shoe,t)+q@Vector((rise,side*bow,0.))*sin(pi*t))
            if j in (0,3):
                part(root,cache['endcap'],'Lead gland',shoe+q@Vector((0,0,.015)),q)
            points.append(shoe)
            previous=shoe
        if b.AFT:
            strain_relief(root,idx,m,cache,side,points)
        if b.AFT and side==offshoot:
            # Fourteen intervals from the first clamp places the tee two
            # steps before the third. On 3, return to the second clamp.
            tee=14 if idx==2 else 10
            sensor(root,idx,m,cache,points[tee],(points[tee+1]-points[tee-1]).normalized())
        # Clear the lip of the collector before turning towards the nearest
        # rigid return. Terminate on its near flank, below the pump.
        approach=1 if last_angle>target else -1
        end_angle=target+approach*.067
        for z,rr in ((1.225,.735),(1.246,.750),(1.273,.756),(1.313,.755),
                     (1.341,.743),(1.376,.713),(1.42,.674),(1.48,.638),
                     (1.55,.607),(1.62,.571),(1.682,.536),(1.71,.516)):
            t=(z-Z[6])/(1.71-Z[6])
            a=last_angle+(end_angle-last_angle)*t*t*(3-2*t)
            points.append(pos(rr+side*.005*t,a+side*.007*(1-t),z))
        part(root,sweep('Instrument lines',points,.0038,material),'Instrument line')


# Heights along the six repaired joints, between the strap seats.
FILLETS={2:((.223,.348),(.084,.169),(.403,.521)),
         3:((.087,.169),(.219,.339),(.091,.163))}


def silver_fillet(root,idx,m,k,station,delta):
    """Excess silver alloy in a small number of longitudinal joints."""
    rng=Random(idx*170+k)
    a0,a1=station
    v=[];f=[];slots=[]
    width=rng.uniform(.0022,.00298)
    for j in range(25):
        t=j/24
        z=a0+(a1-a0)*t
        r=radius(z)-.00165+rng.uniform(-.00025,.00029)
        a=radians(k)+delta+rng.uniform(-.00052,.00055)
        bead=width*(.53+.52*sin(t*pi)**.43)*rng.uniform(.89,1.13)
        for i in range(8):
            w=i*tau/8
            v.append(pos(r+bead*cos(w),a+bead*sin(w)/r,z))
            if j:
                x=(j-1)*8+i
                y=(j-1)*8+(i+1)%8
                f.append((x,y,y+8,x+8))
                slots.append(1 if i==7 and rng.random()>.36 else 0)
    # The first and last sections die away below the tube crowns.
    f.extend([tuple(reversed(range(8))),tuple(range(len(v)-8,len(v)))])
    data=mesh('Silver fillet',v,f,[m['weld'],m['nickel']],slots+[0,0])
    part(root,data,'Flowed braze')


def strap_foot(root,idx,m):
    """Short returns of alloy at the shoulder, dragged out onto the tube."""
    patches=(((1,70,.119),(2,32,.084),(1,45,.062),(3,58,.096)) if idx==2 else
             ((0,-43,.073),(1,-38,.112),(2,-52,.089),(1,-66,.069)))
    rng=Random(SEED+40*idx)
    for j,angle,length in patches:
        h=.018*WIDTHS[j]
        z=Z[j]+h
        path=[]
        for i in range(24):
            t=i/23
            u=(t-.5)*length
            r=radius(z)+.00046+rng.uniform(-.00065,.00052)
            dh=.0011*sin(pi*t)-.0012+(.00055 if i%3==0 else 0.)
            path.append(pos(r,radians(angle)+u/r,z+dh))
        part(root,sweep('Feathered braze',path,.00336,m['weld'],7),'Collar heel')


def handling_marks(root,idx,m):
    """Tapered spanner scrapes on the flat face of the rolled shoulder.

    Follow the actual outside edge, after the stock and bed allowances.
    Each stroke is a narrow burnished furrow, with a softer return.
    """
    j,theta=HANDLING[idx]
    rng=Random(SEED-idx)
    z=Z[j]+.018*WIDTHS[j]
    r=radius(z)
    v=[]; f=[]; slots=[]
    for line in range(3):
        start=rng.uniform(-.042,-.021)
        length=rng.uniform(.058,.081)*(1-.16*line)
        for i in range(14):
            t=i/13
            w=(.00033+.0016*sin(pi*t))*(1-.19*line)
            u=start+t*length
            a=radians(theta)+u/r
            rc=r+.0050+line*.0029+u*.068+rng.uniform(-.00031,.00027)
            # Only a fraction of the material is proud of the surface.
            h=z+.00029+rng.uniform(-.00008,.00007)
            k=len(v)
            for dr,dz in ((-w,-.00116),(-w*.66,.00011),
                          (w*.76,.00042),(w,-.00151)):
                v.append(pos(rc+dr,a,h+dz))
            if i:
                for s in range(3):
                    l=k+s
                    f.append((l-4,l-3,l+1,l))
                    slots.append(int(rng.random()>.70 or s!=1))
    part(root,mesh('Tool scuff',v,f,[m['lockplate'],m['burnish']],slots),'Assembly rub')


def thrust_seats(root,m,cache):
    """Close the load path between each lower mount rod and the chamber.

    The flared neck and the fuel collector stay inside the factory sockets,
    clear of the thermal curtain which belongs to the stage.
    """
    if 'carrier' not in cache:
        z=GIMBAL-.716
        neck=[(-.078,.155,0),(-.057,.216,0),(-.034,.241,1),
              (-.029,.346,1),(-.019,.355,0),(.019,.355,1),
              (.026,.348,1),(.03,.245,0),(.083,.191,0),(.015,.153,0)]
        cache['carrier']=ring_mesh('Mount carrier',[(z+h,r,j) for h,r,j in neck],
                                    [m['strap'],m['edge']],48)
        cache['ferrule']=ring_mesh('Load socket',[(-.023,.034,0),(-.022,.071,0),
            (-.013,.078,0),(.007,.078,1),(.011,.071,1),(.013,.049,0)],
            [m['seat'],m['nickel']],12)
        # All five pipe toes are captured by the same flooded gallery.
        gallery=[(1.245,.633,0),(1.249,.683,0),(1.255,.715,0),(1.268,.732,1),
                 (1.278,.736,0),(1.297,.735,0),(1.315,.709,1),(1.323,.678,0),
                 (1.334,.607,0),(1.330,.599,0)]
        cache['feed']=ring_mesh('Inlet gallery',gallery,[m['strap'],m['lip']],64)
        cache['flange']=ring_mesh('Feed receiver',[(-.044,.045,0),(-.023,.118,0),
            (.003,.119,1),(.011,.117,0),(.039,.101,0),(.043,.088,1)],
            [m['seat'],m['edge']],24)
    part(root,cache['carrier'],'Throat truss ring')
    part(root,cache['feed'],'Pipe gallery')
    offset=GIMBAL-.674
    for i in range(MOUNTS):
        a=(i+.5)*tau/MOUNTS
        mount=Vector(pos(.33,a,1.50)).to_track_quat('Z','Y')
        part(root,cache['ferrule'],'Thrust socket',pos(.309,a,offset),mount)
    part(root,cache['flange'],'Inlet swage',(.697,0,1.296),Vector((-.22,0,.92)).to_track_quat('Z','Y'))


def safety_wire(root,idx,m):
    """Short tensioned pairs through the flats of adjacent fasteners.

    Leave a wrapped heel at each end, and a minute dogleg where the
    pliers turned out. The ends return into the heads, below the stud.
    """
    z=Z[0]
    shop=Random(SEED+idx*33)
    for pair in LOCKED[idx]:
        start=tau*(pair+.5)/STUDS
        end=start+tau/STUDS
        bias=shop.choice((-1,1))
        bend=shop.uniform(.0018,.0044)
        turns=shop.uniform(4.1,5.25)
        for strand in (-1,1):
            path=[]
            for i in range(27):
                t=i/26
                a=start+t*(end-start)
                y=sin(pi*t)
                twist=.00094*strand
                axial=z+bias*(.006*cos(pi*t)+bend*y)+twist*sin(turns*tau*t)
                r=radius(z)+bed(0)+.0264+.004*y+twist*cos(turns*tau*t)
                path.append(pos(r,a,axial))
            part(root,sweep('Lock wire',path,.000985,m['lockplate'],6),'Safety wire')
        if b.AFT:
            for a,sign in ((start,1),(end,-1)):
                # The locking turn bites into the outer flat.
                heel=[pos(radius(z)+bed(0)+.0269+.0014*sin(t*pi),
                          a+sign*.0114*sin(t*pi),z+sign*bias*.0108*cos(t*pi))
                      for t in (0.,.13,.25,.36,.48,.58,.71,.85,1.)]
                part(root,sweep('Wire heel',heel,.00104,m['nickel'],6),'Lock wire turn')


def build():
    if b.SID=='S1':
        return
    m=finishes()
    cache={}
    for idx in range(1,len(b.J2_XY)+1):
        root=bpy.data.objects[PREFIX+'J2.'+str(idx)]
        old=list(root.children)
        def find(stem):
            return [o for o in old if o.name.startswith(PREFIX+stem)]
        hero=b.AFT and idx in NEAR
        jacket(find('Chamber')[0],idx,m,hero)
        def stock(key,make):
            if key not in cache:
                cache[key]=make()
            return cache[key]
        find('Carbon')[0].data=stock(('bore',hero),lambda:bore(m,hero))
        find('Channel')[0].data=stock(('lip',hero),lambda:exit_bead(m,hero))
        # Retain the factory object identities. Replace the pooled points
        # for the old rim studs with individual linked, chamfered fasteners.
        hoops=sorted(find('Strake'),key=lambda o:o.data.vertices[0].co.z)
        for j,ob in enumerate(hoops):
            ob.data=stock(('strap',j,hero,idx if hero or j in POLISH[idx] else 0),lambda:strap(m,j,hero,idx))
        for ob in find('Studs'):
            bpy.data.objects.remove(ob,do_unlink=True)
        fasteners(root,idx,m,cache,hero)
        fittings(root,idx,m,cache)
        lower_seams(root,idx,m,cache)
        if idx in PICKUPS:
            instruments(root,idx,m,cache)
            safety_wire(root,idx,m)
            if hero:
                handling_marks(root,idx,m)
                strap_foot(root,idx,m)
        upper_hardware(root,idx,list(root.children),m,cache)
        thrust_seats(root,m,cache)
    faces=sum(len(o.data.polygons) for o in b.owned(ID) if o.type=='MESH')
    print('BELLS |',faces,'faces including linked and retained hardware')
