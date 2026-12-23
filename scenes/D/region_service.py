"""CSM-107 | Service module dress, aft datum coordinates, Blender 4.5.
'Bearing' is measured from the hatch direction -Y toward X, as in
shared.columbia. All motion comes from the supplied CSM rig.

The stock() lookups dress the shared spacecraft in place. Stock names
with numeric suffixes are ordered by construction, following shared.py.
For a change in look, start with skin() for the drum, jets() for the
quads and bell_material() for the two sections of the cold extension.
The CC0 roughness scan is packed at build time. No render-time scripts.
"""
from math import cos, sin, radians as deg, pi, tau, atan2, exp
from random import Random
import bpy
from mathutils import Vector
import base
import shared as sh

SEED = 1070716
R = base.R_SM
AFT, FORWARD, SHOULDER = sh.CSM_SM_Z
EXIT = sh.CSM_BELL_Z
# Sheet indices are zero-based, three per bay from bearing -45 degrees.
SECTOR_WIDTHS = (50,70,60)*2
MARK_BEARINGS = (45,225)
COARSER_SHEETS = {3,12}
COARSE_INCREMENT = .107
PORT_BOLTS = 10
DARK_NECKS = {'A3','B3','C3','D3'}
TAPE_TAILS = ('A','C')
QUADS = 'ABCD'
WARM_PANELS = {1, 7, 8, 11, 15}
ETCHED_PANELS = {5, 6, 12, 16}
WIPES = {2, 3, 5, 11, 12, 14}
WAFERS = (1, 4, 7)
DOMES = 6
SPLICES_PER_SECTOR = 2
JETS_PER_PACK = 4
FACE_PASSES = 5
FORWARD_CHANNELS = 5
AFT_CHANNELS = 7
BOLTS_PER_STRIP = 9
JOIN_PINS = 34
SILL_PINS = 186
FAIRING_PINS = 176
SKIRT_FIXINGS = 64
HEAT_TINTS = {'B1','C2','A4'}
FAIRING_LEAVES = 16
P = base.part

# Stations taken from the supplied profiles, kinks eased with Hermite arcs.
# The 2.50 m inside diameter is measured at the aft titanium edge.
BELL_STATIONS=[(sh.CSM_BELL_DIAMETER/2+.016,EXIT),(1.225,-2.51),(1.158,-2.10),
               (1.104,-1.852),(1.008,-1.478),(.914,-1.16),(.80,-.84),(.684,-.565),(.467,-.161)]
GORES=16
WELD_STEPS=6
CIRCLE=224  # even number of sectors per gore, a vertex on every butt weld


def radial(a,r,z):
    return Vector((r*sin(a),-r*cos(a),z))

def polar(p):
    return atan2(p[0],-p[1])

def stock(name):
    # Excludes kit parts added here and names belonging to adjacent packages.
    return sorted((o for o in base.collection('SERVICE').objects
                   if o.name.split('.')[:2]==['SERVICE_CSM',name]),key=lambda o:o.name)

def surface(ob,mat):
    ob.data.materials[0]=mat

def reskin(ob,verts,faces,mat,smooth=False):
    me=ob.data
    me.clear_geometry()
    me.from_pydata(verts,[],faces)
    me.materials.clear()
    me.materials.append(mat)
    if smooth:
        me.polygons.foreach_set('use_smooth',[True]*len(faces))
    me.update()
    return ob

def rows(n,m):
    """Connect m parallel, closed sections of n vertices, wound out."""
    return [(j+i,j+(i+1)%n,j+(i+1)%n+n,j+i+n)
            for j in range(0,n*(m-1),n) for i in range(n)]

def arc(k,name,p,a,w,z0,z1,r,m,n=4,depth=0):
    # Thin tape and thicker stamped strips that turn back to the skin.
    v=[radial(a+w*(i/n-.5),r,z) for z in (z0,z1) for i in range(n+1)]
    f=[(i,i+1,i+n+2,i+n+1) for i in range(n)]
    if not depth:return k.mesh(name,v,f,m,p,smooth=True)
    # Split the returned faces from the smooth crown of the strip.
    outline=list(range(n+1))+list(range(2*n+1,n,-1))
    initial=len(v)
    v.extend(radial(polar(v[j]),r-u,v[j].z) for u in (0,depth) for j in outline)
    f.extend(tuple(initial+i for i in reversed(q)) for q in rows(initial,2))
    o=k.mesh(name,v,f,m,p)
    for i in range(n):o.data.polygons[i].use_smooth=True
    return o

def hardware(k):
    """Flight metals. Keep white enamel and the copper traces subservient."""
    m=k.mat
    return dict(edge=m('Burnish','D9D8CC',.89,.237,noise=49,bump=.000085),
                weld=m('Weld oxide','9DA3A0',.77,.308,noise=55,bump=.00022),
                lip=m('Silver return','C7C7B7',.93,.218),
                seat=m('Rabbet','434747',.50,.426),
                nut=m('Drilled heads','727471',.7,.32),
                foil=m('Aluminised cloth','BCA997',.76,.32,noise=35,bump=.0027),
                wire=m('Lacquered clamp wire','B7AEA0',.75,.31),
                porcelain=m('Baked enamel',sh.PORCELAIN,.19,.376,noise=68,bump=.00013),
                teflon=m('Fluoropolymer','E0E0D8',.09,.4,noise=54,bump=.00018),
                glass=m('Glass cloth','C2C4BD',.35,.37,noise=67,bump=.00029),
                insul=m('Ceramic adhesive','B2AA94',.42,.48,noise=23,bump=.0005),
                lock=m('Cold rolled steel','848985',.85,.275),
                liner=m('Niobium throat','302C2B',.53,.51,noise=76,bump=.0001),
                hot=m('Heat treated niobium','8B7866',.82,.31,noise=102,bump=.00006),
                cold=m('Spun niobium','898786',.85,.28,noise=34,bump=.000036),
                graphite=m('Ablative lining','252329',.29,.57),
                ink=m('Fold in the film','24232A',.14,.51))

# ---------------------------- cylindrical skin ------------------------------

def brushed(k,name,base_color,rough,aniso,center=None):
    """Rolled sheet with a grazing highlight elongated along the axis.
    Metre coordinates stay in the vessel as it pitches.  A partial arc of
    altered surface polish is visible only under the right illumination.
    """
    m=k.mat(name,base_color,.802,rough)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    wire=nt.links.new
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    uv=node('TexCoord',-1680,80).outputs['Object']
    tangent=node('VectorTransform',-360,-425)
    tangent.vector_type='VECTOR'
    tangent.convert_from='OBJECT'
    tangent.convert_to='WORLD'
    tangent.inputs[0].default_value=(0,0,1)
    wire(tangent.outputs[0],p.inputs['Tangent'])
    p.inputs['Anisotropic'].default_value=aniso
    def grain(scale,y,detail):
        scale_vec=node('VectorMath',-1430,y)
        scale_vec.operation='MULTIPLY'
        scale_vec.inputs[1].default_value=scale
        wire(uv,scale_vec.inputs[0])
        tex=node('TexNoise',-1200,y)
        tex.inputs['Scale'].default_value=1
        tex.inputs['Detail'].default_value=detail
        tex.inputs['Roughness'].default_value=.54
        wire(scale_vec.outputs[0],tex.inputs[0])
        return tex.outputs[0]
    def math_node(op,i,j,x,y):
        a=node('Math',x,y)
        a.operation=op
        for t,v in enumerate((i,j)):
            if isinstance(v,(int,float)): a.inputs[t].default_value=v
            else: wire(v,a.inputs[t])
        return a.outputs[0]
    streak=grain((4,4,131),120,1.33)
    rolled=grain((2.94,2.94,3.1),500,2.65)
    mixed=math_node('ADD',math_node('MULTIPLY',streak,.39,-985,80),rolled,-776,240)
    r=math_node('MULTIPLY',mixed,.177,-715,230)
    if center is not None:
        # Feather both edges of a hand-wiped arc. The outer margin has a
        # little more tooth, with the cut-back just inside it.
        dist=node('VectorMath',-1400,825)
        dist.operation='DISTANCE'
        wire(uv,dist.inputs[0])
        dist.inputs[1].default_value=center
        # A single sweep never makes a complete circle. Pick up pressure
        # part way along the stroke and feather it back out at either end.
        theta=center.z*31.23
        axis=Vector((cos(polar(center))*cos(theta),sin(polar(center))*cos(theta),sin(theta)))
        proj=node('VectorMath',-1370,1110)
        proj.operation='DOT_PRODUCT'
        proj.inputs[1].default_value=axis
        wire(uv,proj.inputs[0])
        fall=node('MapRange',-1070,1120)
        fall.interpolation_type='SMOOTHERSTEP'
        fall.inputs[1].default_value=center.dot(axis)-.015
        fall.inputs[2].default_value=center.dot(axis)+.269
        wire(proj.outputs[1],fall.inputs[0])
        delta=math_node('MULTIPLY',rolled,.145,-1130,830)
        width=math_node('ADD',dist.outputs[1],delta,-935,825)
        ramp=node('ValToRGB',-730,885)
        wire(width,ramp.inputs[0])
        cr=ramp.color_ramp
        cr.interpolation='EASE'
        cr.elements[0].color=(.5,.5,.5,1)
        cr.elements[1].color=(.5,.5,.5,1)
        for t,b in ((.18,.5),(.25,.44),(.326,.13),(.337,.39),(.358,.77),(.396,.5)):
            cr.elements.new(t).color=(b,b,b,1)
        cut=math_node('SUBTRACT',ramp.outputs[0],.5,-421,1024)
        streak_pressure=math_node('MULTIPLY',cut,fall.outputs[0],-192,1040)
        r=math_node('ADD',r,math_node('MULTIPLY',streak_pressure,.102,-409,780),-475,540)
    r=math_node('ADD',r,rough-.123015,-250,450)
    wire(r,p.inputs['Roughness'])
    bump=node('Bump',-501,50)
    bump.inputs['Distance'].default_value=.00029
    bump.inputs['Strength'].default_value=.45
    wire(streak,bump.inputs['Height'])
    wave=node('Bump',-270,60)
    wave.inputs['Distance'].default_value=.0159
    wave.inputs['Strength'].default_value=.6
    wire(rolled,wave.inputs['Height'])
    wire(bump.outputs[0],wave.inputs['Normal'])
    wire(wave.outputs[0],p.inputs['Normal'])
    # Very dilute changes in the finish of the passivated skin.
    tint=node('ValToRGB',-820,-345)
    painted=rolled
    if center is not None:
        # The inner part of the wiping mark picks up a sliver of the
        # rolled metal. Break up the radius slightly along the stroke.
        painted=math_node('ADD',rolled,math_node('MULTIPLY',streak_pressure,.285,-1160,-425),-945,-288)
    wire(painted,tint.inputs[0])
    rgba=sh._rgba(base_color)
    for e,amount in zip(tint.color_ramp.elements,((.792,.837,.894),(1.155,1.141,1.12))):
        e.color=tuple(c*k for c,k in zip(rgba[:3],amount))+(1.,)
    wire(tint.outputs[0],p.inputs['Base Color'])
    return m

def mill_finish():
    """One packed greyscale scan, strictly as tiny roughness variations
    on rolled alloy. Use single planar samples along each leaf's tangent."""
    import assets
    file=assets.path('acg_surfaceimperfections003','opacity')
    im=bpy.data.images.load(file,check_existing=False)
    im.name='SERVICE_Longitudinal polishing'
    im.colorspace_settings.name='Non-Color'
    im.pack()
    return im

def wipe(m,image,a,index,intensity):
    """Baked-in grain. A projection larger than the visible width of
    one panel rotates with the metal. The image contributes no base colour.
    """
    rng=Random(SEED+101*index)
    # Plane normal is radial. Incline the path of the wipe slightly.
    t=a+rng.uniform(-.12,.12)
    slope=rng.uniform(-.12,.12)
    spacing=rng.uniform(2.3,3.65)
    nt=m.node_tree
    nd=nt.nodes
    bsdf=nd.get('Principled BSDF')
    links=nt.links.new
    def node(kind,x,y):
        n=nd.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    tex=node('TexCoord',-1690,-758)
    xy=node('CombineXYZ',-1190,-856)
    for j,axis in enumerate(((cos(t),sin(t),slope),(-slope*cos(t),-slope*sin(t),1))):
        dot=node('VectorMath',-1470,-678-257*j)
        dot.operation='DOT_PRODUCT'
        dot.inputs[1].default_value=tuple(v/spacing for v in axis)
        links(tex.outputs['Object'],dot.inputs[0])
        links(dot.outputs[1],xy.inputs[j])
    offset=node('VectorMath',-980,-850)
    offset.operation='ADD'
    offset.inputs[1].default_value=(rng.random(),rng.random(),0)
    links(xy.outputs[0],offset.inputs[0])
    pattern=node('TexImage',-771,-866)
    pattern.image=image
    links(offset.outputs[0],pattern.inputs[0])
    adjust=node('Math',-428,-850)
    adjust.operation='MULTIPLY_ADD'
    adjust.inputs[1].default_value=intensity
    adjust.inputs[2].default_value=-.096*intensity
    links(pattern.outputs[0],adjust.inputs[0])
    final=node('Math',-205,-770)
    final.operation='ADD'
    old=bsdf.inputs['Roughness'].links[0].from_socket
    links(old,final.inputs[0])
    links(adjust.outputs[0],final.inputs[1])
    links(final.outputs[0],bsdf.inputs['Roughness'])


def pressed_sheet(ob,mat,bearing,span,index):
    """The outer skins are rolled between straight lands, then pulled
    down by the axial splices. Fair the sheet back to gauge under fittings.
    The shallow transverse draws mainly show as a travelling distortion
    in the reflection. Maximum depression is 3.2 mm."""
    rng=Random(4727+index)
    a0=bearing-.5*span+.0007
    a1=bearing+.5*span-.0007
    steps=round((a1-a0)*48)
    # Last centimetre turns down before the hem. Break the direction of
    # the reflection at the pressed side of the join.
    angs=[a0]+[a0+.006+(a1-a0-.012)*i/steps for i in range(steps+1)]+[a1]
    n=len(angs)
    zz=[.034,.317,1.489,1.531]+[1.59+j*.093 for j in range(25)]+[3.887,3.936]
    phase=rng.random()*tau
    waves=[(rng.uniform(.23,.78),2.02+.58*j+rng.uniform(-.16,.16),
            rng.uniform(.16,.35),rng.uniform(.17,.35), rng.uniform(-.44,.44),
            rng.uniform(.0014,.00325)) for j in range(3)]
    v=[]; f=[]
    for z in zz:
        for i,a in enumerate(angs):
            t=(a-a0)/(a1-a0)
            h=0
            if 1.531<z<3.887:
                for x,mid,sx,sy,skew,depth in waves:
                    h+=depth*exp(-((t-x)/sx)**2-((z-mid+skew*(t-x))/sy)**2)
                h+=.00048*(1+sin(t*17+z*4.7+phase))*(.6+.4*cos(z*15-phase))
                # Hard lands under the removable quad covers, flag, aerial
                # and fasteners sit at the original radius.
                q=abs((a+pi/4)%(pi/2)-pi/4)
                hold=min(1,max(0,(q-.176)*16))
                mark=abs((a-pi/4+pi/2)%pi-pi/2)
                if mark<.24:
                    hold*=min(1,max(0,(3.24-z)*7))
                    if mark<.108: hold*=min(1,max(0,(z-2.17)*6)) * min(1,max(0,(mark-.022)*18))
                if z<2.05:hold*=min(1,max(0,(abs(q-pi/8)-.065)*13))
                h*=min(1,(z-1.531)*7,(3.887-z)*10)*(.08+.92*hold)
                h*=min(1,t*8,(1-t)*8)
            if i in (0,n-1):
                h=.00064+.00021*sin(z*11+phase)
            v.append(radial(a,R-min(h,.0032),z))
    for i in range(len(zz)-1):
        j=i*n
        f.extend((j+t,j+t+1,j+t+1+n,j+t+n) for t in range(n-1))
    top=len(f)
    # Flanges turned in against the pressure bay.
    boundary=[*range(n),*[n*j+n-1 for j in range(1,len(zz))],
              *range(len(v)-2,len(v)-n-1,-1),*[n*j for j in range(len(zz)-2,0,-1)]]
    k=len(v)
    v.extend(v[j].copy() for j in boundary)
    v.extend(radial(polar(v[j]),R-.013,v[j].z) for j in boundary)
    f.extend(tuple(k+t for t in reversed(face)) for face in rows(len(boundary),2))
    reskin(ob,v,f,mat)
    ob.data.polygons.foreach_set('use_smooth',[True]*top+[False]*(len(f)-top))


def forming_trace(ob,mat):
    """Slightly dull lands near the hot end of each quad. The small
    amount of film along a service path is coloured like baked adhesive.
    Fresh hardware here has seen seconds of attitude control, so most
    of the difference should be in polish."""
    me=ob.data
    tone=me.attributes.new('SERVICE_Temper','FLOAT_COLOR','POINT')
    colours=[]
    for vertex in me.vertices:
        p=vertex.co
        a=polar(p)
        x=R*((a+pi/4)%(pi/2)-pi/4)
        z=p.z-3.02
        trace=0.
        for j,(u,t) in enumerate(((z,x),(x,z),(-z,-x),(-x,-z))):
            spread=.078+.147*max(0.,u-.42)
            strength=(.13,.16,.21,.125)[j]
            if u<.23 or abs(t)>.52:continue
            # Feather the fan as it travels away from the working area.
            end=(u-.506)/(.168 if u<.506 else .24)
            trace+=strength*exp(-end*end-((t+.018*sin(u*21+j))/spread)**2)
        edge=abs(max(abs(z)-.248,abs(x)-.177))
        trace+=.102*exp(-(edge/.044)**2)
        colours.extend((1-trace*.62,1-trace*.89,1-trace*1.17,trace*.41))
    tone.data.foreach_set('color',colours)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    lay=nt.nodes.new('ShaderNodeVertexColor')
    lay.location=(-808,-1256)
    lay.layer_name=tone.name
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.location=(-384,-1255)
    mix.inputs[0].default_value=1
    link=nt.links.new
    link(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    link(lay.outputs[0],mix.inputs[2])
    link(mix.outputs[0],p.inputs['Base Color'])
    matte=nt.nodes.new('ShaderNodeMath')
    matte.location=(-160,-1250)
    matte.operation='ADD'
    link(p.inputs['Roughness'].links[0].from_socket,matte.inputs[0])
    link(lay.outputs[1],matte.inputs[1])
    link(matte.outputs[0],p.inputs['Roughness'])


def skin(k,d):
    scan=mill_finish()
    rng=Random(SEED)
    angle=deg(-45)
    for i,w in enumerate(SECTOR_WIDTHS):
        span=deg(w/3.)
        for j,ob in enumerate(stock('Sector '+str(i+1))):
            q=3*i+j
            a=angle+(j+.5)*span
            hue=('A3B0B9' if q in ETCHED_PANELS else
                 'C3C0B6' if q in WARM_PANELS else ('B0BDC3' if q in (0,4,9,13) else sh.DURAL))
            center=(radial(a+rng.choice((1,-1))*span*.32,R,rng.uniform(2.62,3.24))
                    if q in WIPES else None)
            rough=.389+rng.uniform(-.056,.055)
            # These two large reflector panels are a slightly coarser mill
            # finish. Let their sheen stay printable even close to specular.
            if q in COARSER_SHEETS:rough+=COARSE_INCREMENT
            m=brushed(k,'Cladding %02d'%q,hue,rough,
                      .56+rng.uniform(-.145,.125),center)
            wipe(m,scan,a,q,.41 if q in WIPES else .224)
            pressed_sheet(ob,m,a,span,q)
            forming_trace(ob,m)
        angle+=3*span
    for i,ob in enumerate(stock('Fairing sheet')):
        rough=(.436 if i in WAFERS else .337)+rng.uniform(-.027,.055)
        metal=k.mat('Clad wafer %d'%i,'B7B4A9' if i in WAFERS else 'AAB8BE',
                    .65,rough,noise=1,bump=.000085)
        # Shallow brushing follows the circumferential bend of the panel.
        nd=metal.node_tree.nodes
        wire=metal.node_tree.links.new
        vec=nd.new('ShaderNodeVectorMath')
        vec.operation='MULTIPLY'
        vec.location=(-1020,150)
        vec.inputs[1].default_value=(21.,21.,109.)
        src=next(n for n in nd if n.type=='TEX_COORD')
        src.location=(-1240,130)
        wire(src.outputs['Object'],vec.inputs[0])
        wire(vec.outputs[0],next(n for n in nd if n.type=='TEX_NOISE').inputs[0])
        mapper=next(n for n in nd if n.type=='MAP_RANGE')
        mapper.inputs[3].default_value=rough-.074
        mapper.inputs[4].default_value=rough+.074
        wipe(metal,scan,(2*i+1.5)*tau/FAIRING_LEAVES,30+i,.218)
        surface(ob,metal)
    flush_fixings(d)

def folded_splices(k,d,sm):
    # Small overlaps between the three leaves of each bay.
    angle=deg(-45)
    for i,w in enumerate(SECTOR_WIDTHS):
        for j in range(1,SPLICES_PER_SECTOR+1):
            a=angle+deg(w*j/3)
            profile=[(-.0065,.0003),(-.0035,.002),(.003,.0025),(.006,-.001)]
            top=3.447 if i in (1,4) and j==2 else 3.893
            v=[radial(a+x/R,R+h,z) for z in (.052,top) for x,h in profile]
            k.mesh('Folded splice %02d'%(i*2+j),v,[(u,u+1,u+5,u+4) for u in range(3)],d['weld'],sm)
        # A short draw in the weld bead, broken reflection along the edge.
        k.tube('Rolled bead',[radial(angle+.0059+.00032*sin(j*1.8+i),R+.0027+.0007*cos(1.45*j-i),
                                       .061+j*.0995) for j in range(39)],.0026,d['edge'],sm,res=0)
        angle+=deg(w)

def bolt_strips(k,d,sm):
    # Fairing joints. Keep the returns clear of the command module seam.
    for i in range(FAIRING_LEAVES):
        a=i*tau/FAIRING_LEAVES
        arc(k,'Joint strap',sm,a,.013,FORWARD+.037,SHOULDER-.05,1.982,d['weld'],2,.0033)
        v=[]; f=[]
        for j in range(BOLTS_PER_STRIP):
            x=a+(-1 if j%2 else 1)*.0018
            z=3.995+j*.066
            b=len(v)
            v.extend(radial(x+.0034*cos(q*tau/6),r,z+.0068*sin(q*tau/6))
                     for r in (1.981,1.9865) for q in range(6))
            f.extend(tuple(b+c for c in face) for face in rows(6,2))
            f.append(tuple(range(b+6,b+12)))
        k.mesh('Bolt strip %02d'%i,v,f,d['edge'],sm)

# ----------------- identification on the two upper bays ---------------------
# Corner-clipped strokes laid out in a six-by-ten grid like S69-32370.
# These are paint masks on the shell. No font data is needed at render time.
MASKS={
 'U': [[(0,10),(1.46,10),(1.46,2.19),(2.18,1.46),(4.42,1.46),(5.14,2.19),
        (5.14,10),(6.6,10),(6.6,1.57),(5.03,0),(1.57,0),(0,1.57)]],
 'N': [[(0,0),(0,10),(1.44,10),(5.16,3.1),(5.16,10),(6.6,10),
        (6.6,0),(5.16,0),(1.44,6.9),(1.44,0)]],
 'I': [[(0,0),(1.48,0),(1.48,10),(0,10)]],
 'T': [[(0,10),(7.05,10),(7.05,8.52),(4.26,8.52),(4.26,0),
        (2.79,0),(2.79,8.52),(0,8.52)]],
 'E': [[(0,0),(0,10),(6.43,10),(6.43,8.54),(1.46,8.54),(1.46,5.75),
        (6.2,5.75),(6.2,4.29),(1.46,4.29),(1.46,1.46),(6.43,1.46),(6.43,0)]],
 'D': [[(0,0),(0,10),(4.97,10),(6.54,8.43),(6.54,1.57),(4.97,0)],
       [(1.46,1.46),(4.36,1.46),(5.08,2.18),(5.08,7.82),(4.36,8.54),(1.46,8.54)]],
 'S': [[(0,2.89),(1.44,2.89),(1.44,2.19),(2.17,1.46),(4.42,1.46),
        (5.15,2.19),(5.15,3.54),(4.42,4.27),(1.56,4.27),(0,5.83),(0,8.44),
        (1.56,10),(5.03,10),(6.59,8.44),(6.59,7.14),(5.15,7.14),(5.15,7.8),
        (4.42,8.54),(2.17,8.54),(1.44,7.8),(1.44,6.45),(2.17,5.72),(5.03,5.72),
        (6.59,4.16),(6.59,1.56),(5.03,0),(1.56,0),(0,1.56)]],
 'A': [[(0,0),(2.85,10),(4.87,10),(7.72,0),(6.16,0),(5.53,2.24),(2.19,2.24),(1.56,0)],
       [(2.59,3.68),(5.13,3.68),(3.86,8.22)]]
}

def paint_strips(loops):
    """Vertical scan conversion permits curved decals with holes.
    Z here is local letter height, x is arc length in grid units.
    """
    edges=[(p,q) for loop in loops for p,q in zip(loop,loop[1:]+loop[:1]) if p[0]!=q[0]]
    points={p[0] for loop in loops for p in loop}
    for t in range(1,int(max(points))):points.add(float(t))
    def y(e,x):
        (u,v),(w,z)=e
        return v+(z-v)*(x-u)/(w-u)
    xx=sorted(points)
    for x1,x2 in zip(xx,xx[1:]):
        mid=(x1+x2)*.5
        section=sorted([e for e in edges if (e[0][0]-mid)*(e[1][0]-mid)<0],key=lambda e:y(e,mid))
        for i in range(0,len(section),2):
            e,g=section[i:i+2]
            poly=[(x1,y(e,x1)),(x2,y(e,x2))]
            if abs(y(e,x2)-y(g,x2))>1e-6:poly.append((x2,y(g,x2)))
            if abs(y(e,x1)-y(g,x1))>1e-6:poly.append((x1,y(g,x1)))
            if len(poly)>2:yield poly

def studs(k,name,parent,sites,metal,side=None,bright=None,seed=SEED):
    """Small bright catch on a conical shoulder, dull face. Grouped by use.
    Sites are (bearing, radius to seat, z, head radius, height)."""
    rng=Random(seed)
    v=[]; f=[]; slots=[]
    n=7
    for a,r,z,s,h in sites:
        spin=rng.random()
        a+=rng.uniform(-.00068,.00068)
        z+=rng.uniform(-.0013,.0013)
        radius=s*rng.uniform(.903,1.08)
        idx=len(v)
        for dh,size in ((-.00072,radius),(h,.73*radius)):
            for j in range(n):
                theta=j*tau/n+spin
                v.append(radial(a+size*cos(theta)/r,r+dh,z+size*sin(theta)))
        f.extend(tuple(idx+x for x in q) for q in rows(n,2))
        f.append(tuple(range(idx+n,idx+2*n)))
        slots.extend([1]*n+[2 if bright and rng.random()<.13 else 0])
    ob=k.mesh(name,v,f,metal,parent)
    ob.data.materials.append(side or metal)
    ob.data.materials.append(bright or metal)
    ob.data.polygons.foreach_set('material_index',slots)
    return ob

def flush_fixings(d):
    # Draw rows of countersinks down close to the cylinder and keep the
    # plated, fully flush heads under the insignia and circumferential laps.
    rng=Random(16627)
    for name in ('Panel fasteners','Panel rivets'):
        ob=stock(name)[0]
        surface(ob,d['weld'])
        ob.data.materials.append(d['seat'])
        ob.data.materials.append(d['wire'])
        vs=ob.data.vertices
        for i in range(0,len(vs),12):
            center=sum([vs[j].co for j in range(i,i+6)],Vector((0,0,0)))/6
            a=polar(center)
            under=abs((a-pi/4+pi/2)%pi-pi/2)<.22 and center.z>3.43
            change=rng.random()
            head=ob.data.polygons[i//12*7+6]
            head.material_index=1 if change<.034 else 2 if change>.92 else 0
            # The socket bolt circle stays concentric with its washers.
            seated=center.xy.length>R+.012
            offset=(Vector() if seated else radial(a+pi/2,rng.uniform(-.0012,.0012),
                                               rng.uniform(-.0014,.0014)))
            size=rng.uniform(.83,.93)
            for j in range(12):
                vert=vs[i+j]
                vert.co=center+size*(vert.co-center)+offset
                v=vert.co
                if under:v.xy*=.9971
                elif j>=6:v.xy*=.99962
        ob.data.update()

def pilot_shoulders(k,d,sm,sites,index):
    """Staggered countersinks visible below the flag in S69-32370.
    Skim the edges at different depths and leave the centre exposed."""
    v=[];f=[];idx=[]
    rng=Random(SEED+9841+index)
    for j,(angle,r,z,s,h) in enumerate(sites):
        if j in (13,26,28,31):continue
        step=rng.uniform(.0098,.0118)
        key=rng.uniform(-.11,.11)
        top=r+.0023
        u=len(v)
        for radius,y in ((step,r-.00012),(.0077,top),(.0056,top-.00045)):
            v.extend(radial(angle+radius*cos(t*tau/9+key)/r,y,z+radius*sin(t*tau/9+key))
                     for t in range(9))
        f.extend(tuple(u+q for q in face) for face in rows(9,3))
        idx.extend([0]*9+[2 if rng.random()<.32 else 1]*9)
    ob=k.mesh('Countersink rims',v,f,d['weld'],sm)
    ob.data.materials.append(d['lip'])
    ob.data.materials.append(d['nut'])
    ob.data.polygons.foreach_set('material_index',idx)

def seal_returns(k,d,sm):
    """Thin folded ends to the white axial seals. The little adhesive
    ridges turn the edge over at the panel break. Keep the adjacent
    large metal fields unbroken except where a fold crosses the land."""
    rng=Random(10547)
    v=[]; f=[]; slots=[]
    for j in range(4):
        for side in (-1,1):
            a=j*pi/2+side*.208
            x=a+side*.010
            for i in range(3):
                z=(1.571,2.337,3.435)[i]
                high=(2.281,3.388,3.859)[i]
                outline=[radial(x+rng.uniform(-.00088,.00088),R+.0012+rng.uniform(-.0006,.00045),
                        z+(high-z)*u/14) for u in range(15)]
                k.tube('Sealing fillet',outline,.0021,d['glass'],sm,res=0)
            for z0 in (2.306,3.421):
                theta=rng.uniform(-.052,.052)
                b=len(v)
                length=rng.uniform(.025,.038)
                for dx,h in ((-.055,.0017),(-.045,.0031),(-.022,.0037),(-.018,.0053),
                             (.016,.0053),(.021,.0044),(.042,.0028),(.044,-.00078)):
                    for sign in (-1,1):
                        dz=sign*length/2+dx*theta
                        v.append(radial(a+dx/R,R+h+rng.uniform(-.00022,.00025),z0+dz))
                for n in range(7):
                    p=b+2*n
                    f.append((p,p+2,p+3,p+1))
                    slots.append([0,0,1,2,1,0,0][n])
    o=k.mesh('Sealing tabs',v,f,d['glass'],sm)
    o.data.materials.append(d['insul'])
    o.data.materials.append(d['teflon'])
    o.data.polygons.foreach_set('material_index',slots)

def tapered_panels(k,d,sm):
    # Triangular laps next to the markings are visible in both S69-32370
    # and the later profile of the spacecraft in LOOK 13. Very slight
    # differences of rolling direction between sheets break up the glint.
    grade=brushed(k,'Tapered overlay','A6B2BB',.353,.634)
    cut=brushed(k,'Reflective lap','BAC1BF',.465,.457)
    for index,a in enumerate(map(deg,MARK_BEARINGS)):
        def patch(poly,metal):
            loops=[[(x*50+70,z) for x,z in poly]]
            v=[]; f=[]
            for strip in paint_strips(loops):
                ii=len(v)
                v.extend(radial(a+(x-70)/50/R,R+.00076,z) for x,z in strip)
                f.append(tuple(range(ii,len(v))))
            # Close the cut edges against the skin, retaining a smooth
            # crown. Shared edges of adjacent strips are internal.
            edges={}
            for face in f:
                for i,j in zip(face,face[1:]+face[:1]):
                    key=tuple(sorted((v[i].to_tuple(6),v[j].to_tuple(6))))
                    if key in edges:del edges[key]
                    else:edges[key]=i,j
            front=len(f)
            for i,j in edges.values():
                b=len(v)
                v.extend((v[j],v[i],radial(polar(v[i]),R-.0034,v[i].z),
                          radial(polar(v[j]),R-.0034,v[j].z)))
                f.append((b,b+1,b+2,b+3))
            ob=k.mesh('Bonded taper',v,f,metal,sm)
            for j in range(front):ob.data.polygons[j].use_smooth=True
            return ob
        patch([(-.825,3.863),(-.582,3.863),(-.582,2.43),(-.86,3.23)],grade)
        patch([(-.571,3.865),(-.431,3.865),(-.361,2.444),(-.571,2.431)],cut)
        patch([(.237,3.434),(.411,3.434),(.248,2.833),(.237,2.83)],cut)
        for x1,z1,x2,z2 in [(-.858,3.224,-.581,2.43),(-.43,3.866,-.36,2.442),
                             (-.577,2.432,.213,2.432),(.413,3.43,.248,2.821)]:
            path=[radial(a+((1-u/20)*x1+u*x2/20)/R,R+.00105+.00034*sin(1.88*u+x1*6),(1-u/20)*z1+u*z2/20)
                  for u in range(21)]
            k.tube('Rolled lap',path,.00195,d['edge'],sm,res=0)
        # Twin, staggered pilot line observed just below each flag.
        sites=[]
        rng=Random(SEED+index)
        for j in range(JOIN_PINS):
            # The staggered line goes alongside the VHF shoe. Keep a
            # 5 mm land between the nearest countersink and the bracket.
            x=-.016+.018*(-1)**j
            sites.append((a+x/R,R+.00038,3.154-.0482*j+rng.uniform(-.0006,.0006),
                          .00875,.00188))
        studs(k,'Staggered line',sm,sites,d['seat'],d['lip'],d['wire'])
        pilot_shoulders(k,d,sm,sites,index)
        # Narrow relief and contrasting rivets beside the main transverse join.
        sites=[(a+(-1.126+.0433*j)/R,R,1.53,.0049,.00145)
               for j in range(52) if j not in (13,14,26)]
        studs(k,'Lower countersinks',sm,sites,d['nut'],d['weld'])
    # White sealing strips return around each removable quad panel.
    for j in range(len(QUADS)):
        a=j*pi/2
        for sign in (-1,1):
            angle=a+sign*.208
            arc(k,'Panel mask',sm,angle,.021,1.554,3.891,R+.00156,d['porcelain'],4,.0019)
            arc(k,'Skirt mask',sm,a+sign*.14,.146,1.55,1.598,R+.0021,d['teflon'],9,.0025)
            arc(k,'Mask overlap',sm,angle+.0011,.0217,1.57,1.629,R+.00265,d['teflon'])

def scimitars(k,d):
    # True camber seen obliquely. Distance along each station, leading and
    # trailing radii in the -Y direction. The tip turns back toward the drum.
    profile=[(.198,.046,.019),(.179,.084,.016),(.15,.119,.016),(.114,.151,.018),
             (.073,.177,.039),(.03,.198,.062),(-.015,.209,.084),(-.067,.216,.11),
             (-.114,.216,.128),(-.154,.211,.141),(-.19,.204,.149),
             (-.232,.192,.155),(-.269,.173,.155),(-.293,.154,.15)]
    n=16
    v=[(.0186*sin(j*tau/n)*min(1.,.33+(l-t)*9),
        -(.5*(l+t)-.5*(l-t)*cos(j*tau/n)),z) for z,l,t in profile for j in range(n)]
    f=rows(n,len(profile))
    f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    for ob in stock('Scimitar'):
        ob.modifiers.clear()
        reskin(ob,v,f,d['teflon'],True)
        ob.data.materials.append(d['porcelain'])
        for p in ob.data.polygons:p.material_index=int(p.index%n in (6,7,8,9))
        holder=ob.parent
        k.box('Antenna heel',(0,-.012,.15),(.109,.034,.197),d['weld'],holder,bevel=.012)
        k.box('Feed shoe',(0,-.035,.141),(.059,.064,.162),d['glass'],holder,bevel=.009)
        for x in (-.041,.041):
            for z in (.07,.224):
                k.cyl('Feed screw',(x,-.029,z),.008,.008,d['seat'],holder,(pi/2,0,0),n=6)

def national_marks(k,d):
    # Keep the two factory datums, field, flag art and inks. Replace stock
    # Bfont bodies with the clipped corners of the flight markings.
    legacy=stock('Drum letters')
    carbon=k.mat('Screen ink',sh.CARBON,.025,.61)
    carbon.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.185
    field_ink=k.mat('Stencil ground','CBCABC',.265,.49,noise=18,bump=.00011)
    for o in legacy:o.hide_render=True
    for h,holder in enumerate(stock('Nationality')):
        field=next(o for o in holder.children if '.White field' in o.name)
        for v in field.data.vertices:
            r=v.co.xy.length
            if r>R+.002:
                v.co.xy*=((R+.0013)/r)
        field.data.update()
        surface(field,field_ink)
        for word,z,length in [('UNITED',3.767,.674),('STATES',3.553,.761)]:
            widths=[max(x for x,_ in MASKS[ch][0])*.0156 for ch in word]
            gap=(length-sum(widths))/(len(word)-1)
            offset=-length/2
            v=[]; f=[]
            for ch,w in zip(word,widths):
                for strip in paint_strips(MASKS[ch]):
                    b=len(v)
                    v.extend(radial((offset+x*.0156)/R,R+.00168,z+(y-5)*.01542)
                             for x,y in strip)
                    f.append(tuple(range(b,len(v))))
                offset+=w+gap
            # Retain the target prefix for the visibility/text review.
            k.mesh('Drum letters %s %d'%(word,h+1),v,f,carbon,holder).name=(
                'SERVICE_CSM.Drum letters %s %d'%(word,h+1))
        # Wrap the exact 13 stripes, union and 50 stars from shared.flag.
        # Subdivide stripe and canton horizontally before bending, to keep
        # each chord within .04 mm of the skin.
        flag=next(o for o in holder.children if '.National colors' in o.name)
        if h==0:
            old=flag.data
            for m in old.materials:
                bsdf=m.node_tree.nodes['Principled BSDF']
                # A thin printed layer over rolled sheet, with the shared
                # insignia pigments and a low, wide specular return.
                # Pigments retain their shared hues. Reduce the amount of
                # light returned by the absorbent transfer undercoat.
                bsdf.inputs['Base Color'].default_value=tuple(x*.69 for x in m.diffuse_color[:3])+(1.,)
                bsdf.inputs['Metallic'].default_value=.155
                bsdf.inputs['Specular IOR Level'].default_value=.105
                bsdf.inputs['Roughness'].default_value=.685
            v=[]; f=[]; ids=[]
            for poly in old.polygons:
                pts=[old.vertices[x].co for x in poly.vertices]
                if len(pts)==4:
                    bl,br,tr,tl=pts
                    n=max(2,round((br.x-bl.x)/.019))
                    parts=[[bl.lerp(br,t/n),bl.lerp(br,(t+1)/n),
                            tl.lerp(tr,(t+1)/n),tl.lerp(tr,t/n)] for t in range(n)]
                else:parts=[pts]
                for part in parts:
                    b=len(v)
                    for x,y,z in part:
                        a=x/R
                        r=R+.00082+z*1.9
                        v.append((r*sin(a),y,r*cos(a)-R))
                    f.append(tuple(range(b,len(v))))
                    ids.append(poly.material_index)
            old.clear_geometry()
            old.from_pydata(v,[],f)
            old.polygons.foreach_set('material_index',ids)
            old.polygons.foreach_set('use_smooth',[True]*len(f))
            old.update()
        flag.location.y=-R

# ---------------------- removable panels and hatches ------------------------
def plate(k,name,p,a,z,r,w,h,bevel,m,depth=.0025,segments=10):
    """Form a shallow, corner-clipped pressing with a curved face.
    The section is local to the cylinder so the edge does not lift clear.
    """
    xs=[-w*.5]+[(w-2*bevel)*(i/segments-.5) for i in range(segments+1)]+[w*.5]
    n=len(xs)
    v=[radial(a+x/r,r+dh,z+sign*(h*.5-max(0.,abs(x)-w*.5+bevel)))
       for dh in (0,-depth) for sign in (-1,1) for x in xs]
    f=[(j,j+1,j+n+1,j+n) for j in range(n-1)]
    # Radial return stock, split at boundary to keep the face normals fair.
    edge=[*range(n),*reversed(range(n,2*n))]
    start=len(v)
    v+=[v[j+offset] for offset in (0,2*n) for j in edge]
    f+=[tuple(start+i for i in reversed(side)) for side in rows(2*n,2)]
    f+=[tuple(2*n+j for j in reversed(face)) for face in f[:n-1]]
    ob=k.mesh(name,v,f,m,p)
    ob.data.polygons.foreach_set('use_smooth',[True]*(n-1)+[False]*(len(edge)+n-1))
    return ob

def port_fasteners(k,d,lid,index):
    # Annular draw around each fastener. The compressed area is dull.
    # Tiny flashes of the cut bevel move independently of the cover.
    v=[]; f=[]; ids=[]
    rng=Random(SEED+199*index)
    for j in range(PORT_BOLTS):
        a=j*tau/PORT_BOLTS
        center=Vector((.082*sin(a),.082*cos(a),0))
        base=len(v)
        turn=rng.uniform(-.18,.18)
        for r,z in ((.0124,.00315),(.0108,.0045),(.0084,.00485),(.0059,.00428)):
            v.extend(center+Vector((r*cos(u*pi/4+turn),r*sin(u*pi/4+turn),z)) for u in range(8))
        f.extend(tuple(base+c for c in face) for face in rows(8,4))
        ids.extend([1]*8+[0]*8+[2]*8)
    washers=k.mesh('Port washers',v,f,d['glass'],lid)
    for m in (d['edge'],d['seat']):washers.data.materials.append(m)
    washers.data.polygons.foreach_set('material_index',ids)
    # A short run of small countersinks on the free side of the cover.
    # Omit the part of each row which would run under the vertical joint.
    sm=P('CSM.SM')
    a=polar(lid.location)
    s=-1 if index%3==2 else 1
    sites=[]
    for j in range(8):
        t=(j-3.5)*.345
        sites.append((a+s*.068*cos(t),R+.00032,lid.location.z+.132*sin(t),
                     rng.uniform(.0052,.0063),.00172))
    studs(k,'Cover arc',sm,sites,d['glass'],d['edge'],d['nut'],SEED+index)

def tape_seats(k,d,sm):
    """Unrolled white seams taper at hand-trimmed ends.
    The support of each quad has two change-of-sheet stations.
    """
    rng=Random(SEED+21)
    v=[]; f=[]; ids=[]
    for i in range(len(QUADS)):
        for s in (-1,1):
            a=i*pi/2+s*.208
            for j,z in enumerate((1.59,2.304,3.445,3.841)):
                h=rng.uniform(.027,.062) if j!=2 else .068
                w=rng.uniform(.023,.029)
                lean=rng.uniform(-.004,.003)
                j0=len(v)
                v.extend(radial(a+x,R+t,z+u) for x,u,t in [
                    (-.5*w,-h*.5,.00213),(.5*w,-h*.5+lean,.00226),
                    (-.5*w,.002,.0035),(.5*w,-.003,.0028),
                    (-.46*w,.5*h,.00205),(.54*w,h*.5+lean,.0022)])
                f.extend([(j0,j0+1,j0+3,j0+2),(j0+2,j0+3,j0+5,j0+4)])
                ids.extend([0,1 if j%2 else 2])
    joins=k.mesh('Lapped tape',v,f,d['glass'],sm)
    joins.data.materials.append(d['teflon'])
    joins.data.materials.append(d['porcelain'])
    joins.data.polygons.foreach_set('material_index',ids)

def port_tabs(k,d,lid,index):
    """Narrow foil bent over the rolled lip. Follow each rim down to
    the curved pressure shell. Length and lay differ with each cover.
    """
    side=-1 if index%2 else 1
    rng=Random(SEED+102*index)
    phi=(-.25,-.27,-.58,.19,-.26,-.08,-.32,-.35,-.20,-.59,-.3,.14)[index]+rng.uniform(-.09,.09)
    def strip(name,profile,mat,around=False):
        v=[]; f=[]
        n=13 if around else 5
        for j,(r,h) in enumerate(profile):
            for t in range(n):
                l=t/(n-1)-.5
                if around:
                    theta=(-.577+.814*l+.012*j)
                    x,y=side*r*sin(theta),r*cos(theta)
                else:
                    theta=phi+.022*l/r
                    x,y=side*r*cos(theta),r*sin(theta)
                # -Y is outward on the parent. A little puckering over
                # each radius, leaving a quiet patch on the high land.
                z=-(.007+x*x/(2*R))+.00015 if h is None else h
                z+=.00013*sin(t*.74+3.5*j)
                v.append((x,y,z/.69))
                if not t or not j:continue
                q=len(v)-1
                face=(q-1-n,q-1,q,q-n)
                f.append(face if (side==1)!=around else tuple(reversed(face)))
        k.mesh(name,v,f,mat,lid,smooth=True)
    lip=[(.096,.00432),(.099,.00448),(.1048,.0032),(.1075,.00095),
         (.109,-.0054),(.1115,None),(.117,None)]
    if index in (0,5,8,9):
        strip('Rim patch',[(.089,.00238),(.091,.00392)]+lip,d['insul'],True)
    strip('Socket tab',[(.032,.00285),(.034,.00361),(.061,.00365),
                        (.068,.00337),(.076,.00434),(.083,.00449),(.089,.00439)]+lip,
          d['teflon'] if index%3==2 else d['glass'])
    if index==2:
        strip('Tab tail',[(.037,.00331),(.039,.00411),(.053,.00422),
                          (.058,.00436),(.061,.00353)],d['insul'])

def cover_recess(k,d,lid,index):
    """Annular machined shoulder with a dull inner wall. Short arcs of
    brighter material remain where the edge was hand polished."""
    p=[(.061,.00385),(.0627,.00465),(.065,.00448),(.067,.00386),(.069,.00323)]
    v=[(r*cos(t*tau/32),r*sin(t*tau/32),z) for r,z in p for t in range(32)]
    mesh=k.mesh('Turned lip',v,rows(32,len(p)),d['weld'],lid)
    mesh.data.materials.append(d['lock'])
    mesh.data.materials.append(d['edge'])
    for face in mesh.data.polygons:
        band,q=divmod(face.index,32)
        face.material_index=(2 if band==1 and (q+index*7)%32<11 else int(band in (0,3)))
    # A pair of slotted heads seat flush against the machined rim.
    for j in (3,7):
        a=j*tau/PORT_BOLTS
        p=(.082*sin(a),.082*cos(a),.00536)
        k.box('Drive slot',p,(.0105,.0033,.0011),d['ink'],lid,(0,0,.71*index+j*.81))


def port_lids(k,d,sm):
    """Thin service port bezels. Preserve the factory through-bolt pattern."""
    # Shallow cylinder-coordinate fits. Attachment screws live on the skin
    # mesh, independent of the turned parts. Bring them back onto their seat.
    me=stock('Panel fasteners')[0].data
    for v in me.vertices:
        r=v.co.xy.length
        if r>R+.017:v.co.xy*=(r-.012)/r
    me.update()
    covers=stock('Face plate')
    # A shared profile for the twelve lids. Keep boltheads matte against it.
    for i,(boss,lid) in enumerate(zip(stock('Flush socket'),covers)):
        a=polar(boss.location)
        z=boss.location.z
        boss.location=radial(a,R+.003,z)
        boss.scale.z=.76
        surface(boss,d['seat'])
        lid.location=radial(a,R+.007,z)
        lid.scale.z=.69
        # Shallow counterbore with a rolled edge, deep seal and flat centre.
        lid.material_slots[0].link='OBJECT'
        lid.material_slots[0].material=[d['port cover'],d['port cover'],d['port dull']][i%3]
        profile=[(.106,-.0031),(.1065,.0005),(.104,.0023),(.098,.0038),(.095,.003),
                 (.093,.0015),(.092,.0009)]
        spun=sh._csm_shell(k,'Flared rim',profile,d['weld'],lid,32)
        spun.data.materials.append(d['edge'])
        for p in spun.data.polygons:
            if p.index//32 in (2,4): p.material_index=1
        spun.scale.z=1/.69
        port_fasteners(k,d,lid,i)
        cover_recess(k,d,lid,i)
        k.cyl('Sunken centre',(0,0,.0036),.065,.0016,
              d['port dull'] if i%3==0 else d['port cover'],lid,n=28)
        if i%3!=1:port_tabs(k,d,lid,i)

def service_doors(k,d,sm):
    """Unequal footprints and catches on the small covers below the quads.
    Numbered around the barrel starting one half-bay to the right of A.
    """
    for kind in ('Service hatch','Flush cover','Latch'):
        for o in stock(kind):o.hide_render=True
    dims=((.191,.208,1.83),(.252,.176,1.82),(.193,.27,1.87),(.181,.185,1.87),
          (.175,.24,1.83),(.249,.154,1.84),(.235,.215,1.79),(.197,.164,1.856))
    sites=[]
    for i,(w,h,z) in enumerate(dims):
        a=(i+.5)*pi/4
        r=R+.0038
        outside=d['weld'] if i%3!=1 else d['seat']
        # The small pale stepped surround on the hatch-side cover follows
        # the sheet-metal tabs seen on the 107 ground view.
        if i%4==0:
            outside=d['seat']
            plate(k,'Insulation frame',sm,a,z,R+.0014,w+.036,h+.014,.021,d['teflon'])
            arc(k,'Paper return',sm,a+.003,.046,z-.5*h-.025,z+.5*h+.031,R+.0018,d['teflon'])
            w-=.023
            h-=.068
        plate(k,'Latch gasket',sm,a,z,r,w,h,.018,outside,depth=.0041)
        plate(k,'Formed lid',sm,a,z,r+.0024,w-.012,h-.012,.015,
              (d['inset'],d['weld'],d['port dull'],d['glass'])[i%4])
        if i%4==0:
            # Narrow keeper with a black slot where fingers lift it.
            plate(k,'Latch slot',sm,a-.017,z,r+.0035,.045,.083,.005,d['seat'],segments=3)
            for t in (-1,1):
                x=a-.017+.006*t
                plate(k,'Catch lip',sm,x,z,r+.005,.006,.066,.002,d['wire'],segments=3)
            plate(k,'Press bar',sm,a-.016,z+.013,r+.006,.036,.012,.002,d['weld'],segments=3)
            plate(k,'Lock ear',sm,a+.035,z,r+.004,.025,.083,.005,d['glass'],segments=3)
        if i%4==1:
            plate(k,'Lift recess',sm,a-.025,z,r+.0038,.048,.066,.011,d['seat'],segments=3)
            k.box('Release catch',radial(a-.025,r+.0065,z),(.018,.008,.055),d['wire'],
                  sm,(0,0,a-.025),bevel=.002)
        for s in (-1,1):
            x=a+(w*.5-.023)*s/R
            for t in (-1,1):
                sites.append((x,r+.0021,z+t*(.5*h-.022),.0065,.002))
            if i%4!=0 and s==1:
                for t in (-1,1):
                    plate(k,'Cover clip',sm,a+.5*w/R,z+t*h*.21,r+.0037,.037,.017,
                          .002,d['wire'] if i%3 else d['porcelain'],depth=.008,segments=3)
        if i%4==3:
            # Small exposed bight of a lid clip with legs folded back.
            path=[radial(a+x/R,r+dr,z+u) for x,u,dr in
                  ((-.054,-.016,.001),(-.049,-.016,.009),(-.039,-.01,.011),
                   (-.039,.014,.011),(-.046,.018,.009),(-.054,.018,.001))]
            k.tube('Pull clip',path,.0036,d['edge'],sm,res=0)
    studs(k,'Cover heads',sm,sites,d['nut'],d['edge'])

def panel_returns(k,d,sm):
    # Neighbouring narrow welded sectors and tape along the edges of
    # the RCS access covers. The long unperforated panels stay clear.
    sites=[]
    for i,letter in enumerate(QUADS):
        a=i*pi/2
        for s in (-1,1):
            # The rolled return is interrupted at the wet joins and plugs.
            u=a+s*.137
            for lo,hi in ((1.583,1.91),(2.205,2.278),(2.717,2.773),(3.287,3.391),(3.738,3.839)):
                arc(k,'Seal lap',sm,u,.007,lo,hi,R+.0013,d['wire'],2,.0017)
            for z in (2.318,3.42):
                arc(k,'Aluminium tape',sm,a+s*.13,.042,z-.009,z+.021,
                    R+.0059,d['glass'] if s<0 else d['insul'],5,.00597)
            for j in range(42):
                z=1.63+.052*j
                if (s<0 and (2.0<z<2.16 or 2.48<z<2.66)) or (s>0 and 3.523<z<3.731):
                    continue
                sites.append((a+s*.145,R+.00035,z,.0056,.00141))
        # Two extra reinforced tongues under the pack. The clearance
        # between their ends lets the jet base just show its shadow.
        for sign in (-1,1):
            u=a+sign*.074
            plate(k,'Pack load spreader',sm,u,3.015,R+.0047,.14,.567,.027,d['glass'])
            for dz in (-.252,.252):
                sites.append((u+sign*.013,R+.0047,3.015+dz,.0094,.0035))
                sites.append((u-sign*.013,R+.0047,3.015+dz,.0094,.0035))
    studs(k,'Panel support rivets',sm,sites,d['edge'],d['nut'],d['lip'])

def ports(k,d,sm):
    d['port cover']=k.mat('Turned cover','B3BBBC',.74,.35,noise=54,bump=.000074)
    d['port dull']=k.mat('Anodised cover','939B9A',.68,.405,noise=63,bump=.00008)
    # These two flush insets inside the insulation retain a matte oxide.
    d['inset']=k.mat('Passivated lid','939EA0',.36,.605,noise=67,bump=.000118)
    port_lids(k,d,sm)
    service_doors(k,d,sm)
    panel_returns(k,d,sm)
    tape_seats(k,d,sm)

# ---------------------- radiators and forward fairing ------------------------

def rolled_channel(ob,groove,a,width,z,span,r,lift,segments,d,paint):
    """A shallow drawn tube, rolled shoulders and folded ends. Enamel
    stops just short of the groove. Slight pressure marks at the crimps."""
    profile=[(-.463,-.12),(-.45,.42),(-.399,.63),(-.25,.889),(.098,1),(.365,.775),(.447,.49),(.462,-.10)]
    end=.017/r
    angles=[a-width/2]+[a+(width-2*end)*(q/segments-.5) for q in range(segments+1)]+[a+width/2]
    n=len(angles)
    def point(q,b,j,t):
        extremity=j in (0,n-1)
        k=t*12+z*7
        # Draws concentrate at alternate crimp stops. The enamel is a
        # little proud here but not on the land under the retaining clip.
        rip=.0006*sin(k*1.23+q)*cos(t*7+3*q)
        rip-=.0017*exp(-((min(j,n-1-j)-1)/2.1)**2)*(.8+.2*cos(k))
        height=lift*b+rip if not extremity else -.00022
        return radial(t,r+height,z+q*span+.00052*sin(7.24*z+t*16.75))
    v=[point(q,b,j,t) for q,b in profile for j,t in enumerate(angles)]
    f=[(j,j+1,j+n+1,j+n) for i in range(len(profile)-1) for j in range(i*n,(i+1)*n-1)]
    reskin(ob,v,f,paint,True)
    ob.data.materials.append(d['fin edge'])
    ob.data.materials.append(d['fin hem'])
    # Faint burnish around the two pressed ends. Streaks draw inward
    # toward the retaining ears. Leave the centre of each panel clean.
    tones=[]
    for q,b in profile:
        for h0,t in enumerate(angles):
            reach=min(h0,n-1-h0)
            upper=.17*cos(t*29+42*z)
            streak=.0036*cos(15*q+z*39)
            scuff=exp(-((q-upper)/.19)**2)*exp(-((reach-1.5)/1.27)**2)
            stain=.066*exp(-.47*reach)+.188*scuff+streak
            tones.extend((1.-.84*stain,1.-stain,1.-1.36*stain,1.))
    tint=ob.data.attributes.new('SERVICE_Crimp','FLOAT_COLOR','POINT')
    tint.data.foreach_set('color',tones)
    for p in ob.data.polygons:
        row,col=divmod(p.index,n-1)
        if col in (0,n-2):
            p.material_index=1
            p.use_smooth=False
        elif row in (0,6):
            p.material_index=2
            p.use_smooth=False
    n-=2
    v=[radial(t,r+.00058,z+q*span+.00052*sin(7.24*z+t*16.75))
       for q in (-.545,-.445) for t in angles[1:-1]]
    reskin(groove,v,[(i,i+1,i+n+1,i+n) for i in range(n-1)],d['valley'],True)

def crimp_stops(k,d,sm,a,width,r,zspan,bank,forward):
    """Little folded ears capturing radiator ends. Three sides of the
    return curl down against the shoulder. A bare spot at a few crimps."""
    rng=Random(6010716+bank+9*int(forward))
    sites=[]
    v=[]; f=[]; ids=[]
    for side in (-1,1):
        land=a+side*(.5*width+.00048)
        for j,(z,h) in enumerate(zspan):
            z+=rng.uniform(-.007,.007)
            sites.append((land,r+.0025,z,.0057,.0037))
            if j in (1,3) and (bank+side)%3!=0:continue
            top=(.0067 if forward else .0118)
            foot=rng.uniform(.018,.027)
            skew=rng.uniform(-.003,.003)
            shoulder=rng.uniform(.014,.021)
            tab=[(-.003,.0034),(.009,.005),(.016,top+.001),(.021,top+.0011),
                 (foot+.009,top+.0006),(foot+.01,top-.0029)]
            b=len(v)
            for x,e in tab:
                for u in (-1,1):
                    v.append(radial(land-side*x/r,r+e,z+u*shoulder/2+x*skew/.03))
            for j0 in range(5):
                u=b+2*j0
                f.append((u,u+1,u+3,u+2) if side>0 else (u+2,u+3,u+1,u))
                ids.append((0,1,2,2,1)[j0])
    o=k.mesh('Bent radiator tabs',v,f,d['wire'],sm)
    o.data.materials.append(d['weld'])
    o.data.materials.append(d['glass'] if bank in (1,3) else d['fin hem'])
    o.data.polygons.foreach_set('material_index',ids)
    studs(k,'Crimp stops',sm,sites,d['nut'],d['edge'],d['lip'],seed=995+bank)

def radiators(k,d,sm):
    rng=Random(SEED+108)
    d['fin edge']=k.mat('Anodic ends','D0D4D2',.35,.36)
    d['valley']=k.mat('Channel valley','868C8B',.53,.437)
    d['fin hem']=k.mat('Exposed hem','CBC8BA',.45,.433)
    enamels=[k.mat('Radiator face '+str(i),c,.135,.375+rr,noise=44,bump=.00003)
             for i,(c,rr) in enumerate([('E9E7DA',.04),('E6E7E0',0),('DADDD7',-.024),
                                      ('D4D0C1',.091),('C2C9C7',.068),('F0F0E9',.021)])]
    for paint in enamels:
        nt=paint.node_tree
        patch=nt.nodes.new('ShaderNodeVertexColor')
        patch.location=(-835,-495)
        patch.layer_name='SERVICE_Crimp'
        glaze=nt.nodes.new('ShaderNodeMixRGB')
        glaze.location=(-511,-488)
        glaze.blend_type='MULTIPLY'
        glaze.inputs[0].default_value=1
        glaze.inputs[1].default_value=paint.diffuse_color
        nt.links.new(patch.outputs[0],glaze.inputs[2])
        nt.links.new(glaze.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])
    # Keep eight 5-channel forward banks and two 7-channel aft banks, with
    # the tube pitch, rivets and end coordinates of the shared hull.
    # Mixed lots of enamel at the three warmest bays. On the remaining
    # banks the shift is mainly in gloss and the reflectance of the ends.
    for forward in (True,False):
        cells=stock('Forward cell' if forward else 'Heat tube')
        grooves=stock('Cell shadow' if forward else 'Tube edge')
        arrays=stock('Power radiator' if forward else 'Cabin radiator')
        count=FORWARD_CHANNELS if forward else AFT_CHANNELS
        pitch=.111 if forward else .151
        width=tau/FAIRING_LEAVES-.011 if forward else 1.476
        r=1.979 if forward else R+.011
        height=.0066 if forward else .0116
        segments=19 if forward else 66
        for i,parent in enumerate(arrays):
            a=(2*i+.5)*tau/FAIRING_LEAVES if forward else deg(80+180*i)
            surface(parent,d['fin edge'])
            start=(4.04 if forward else .404)-pitch*.5
            # One layout for mating edges. Each side of a groove should
            # move together, even where the extrusion is slightly narrow.
            bounds=[start]+[start+t*pitch+rng.uniform(-.003,.003) for t in range(1,count)]+[start+pitch*count]
            slots=[((hi+lo)*.5,hi-lo) for lo,hi in zip(bounds,bounds[1:])]
            palette=([(1,0,3,1,5),(2,2,1,4,2),(0,1,5,1,2),(1,0,1,0,0),
                      (3,0,0,1,1),(1,2,1,4,2),(5,1,0,0,1),(1,1,2,1,4)][i]
                     if forward else [(1,2,1,0,3,1,5),(1,0,4,1,2,5,1)][i])
            for j,(z,span) in enumerate(slots):
                index=i*count+j
                paint=enamels[palette[j]]
                rolled_channel(cells[index],grooves[index],a,width,z,span,
                               r,height*rng.uniform(.952,1.027),segments,d,paint)
            crimp_stops(k,d,sm,a,width,r,slots,i,forward)
            # A double crimp on the edge of the frame, set back just
            # enough for the enamel face to carry most of the light.
            low,high=(3.985,4.535) if forward else (.345,1.421)
            for s in (-1,1):
                x=a+s*(width*.5+.00037)
                arc(k,'Crimp',sm,x,.005,low,high,r+.0017,d['teflon'],2,.0022)
                arc(k,'Crimp return',sm,x+s*.00185,.002,low,high,r+.0024,d['wire'],2,.0011)
    # Tied central bearer and a pair of short fixing rails on the cabin
    # cooler. Narrow off-white strips rather than fully bright punch dots.
    for i,o in enumerate(stock('Rib ties')):
        surface(o,d['weld'])
        a=deg(80+180*i)
        sites=[]
        for j in range(AFT_CHANNELS):
            z=.406+.151*j
            for side in (-1,1):
                sites.append((a+.017*side,R+.0226,z+side*.012,.0052,.0024))
            arc(k,'Fin tie',sm,a,.047,z-.008,z+.008,R+.0235,d['porcelain'])
        studs(k,'Tube stay',sm,sites,d['weld'],d['wire'])

def bearing_plane(k,name,p,a,r,z,w,t,h,m,edge=0):
    return k.box(name,radial(a,r,z),(w,t,h),m,p,(0,0,a),bevel=edge)

def fairing_plates(k,d,sm):
    # Recessed interfaces in three of the eight metal leaves. All other
    # panels remain closed. Pitch and visible cross section stay unchanged.
    arr=stock('Door face')
    seats=stock('Access door')
    honey=k.mat('Recessed terminal','846B4D',.62,.366)
    for i,(face,seat) in enumerate(zip(arr,seats)):
        a=(2*i+1.5)*tau/FAIRING_LEAVES
        surface(face,d['port cover'] if i in WAFERS else d['port dull'])
        surface(seat,d['seat'])
        # Machined returns on the wafer shoulders, just clear of the lips
        # on the neighbouring power cells. Recess concealed under the catch.
        for s in (-1,1):
            x=a+.055*s
            plate(k,'Folded bezel',sm,x,4.252,1.9854,.012,.128,.003,d['weld'],depth=.006,segments=2)
            x=a+.036*s
            bearing_plane(k,'Catch ear',sm,x,1.987,4.304,.022,.006,.014,d['edge'])
        plate(k,'Seal strip',sm,a,4.186,1.9842,.209,.009,.002,d['nut'],depth=.005)
        plate(k,'Pinch strip',sm,a,4.319,1.9841,.112,.009,.002,d['edge'],depth=.004)
        if i in (0,1,5,7):
            for s in (-1,1):
                q=a+s*.037
                plate(k,'Foil fold',sm,q,4.128,1.9808,.018,.058,.001,d['wire'],depth=.003,segments=3)
        sites=[]
        # Two rows of small driven fasteners, plus hinge and lock.
        for s in (-1,1):
            x=a+s*.145
            for j in range(10):
                sites.append((x,1.9794,4.002+j*.057,.0053,.0018))
            for u in (-1,1):
                sites.append((a+u*.044,1.9842,4.252+s*.045,.0078,.0032))
            plate(k,'Door tongue',sm,a+.028*s,4.3185,1.986,.03,.033,.003,
                  d['wire'] if i%3 else d['glass'],depth=.0074,segments=3)
        if i in (0,3,6):
            # Shrouded metal service fitting in relief, with dark washers
            # and a hint of amber glass inside each cup.
            plate(k,'Socket rebate',sm,a,4.249,1.9854,.137,.078,.011,
                  d['seat'],depth=.002)
            for j in range(3):
                x=a+.021*(j-1)
                cup=sh._csm_shell(k,'Sleeve',[(.0185,-.003),(.0182,.009),
                    (.0167,.0101),(.0146,.0098),(.0131,.0086),(.013,.0027)],d['edge'],sm,16)
                cup.location=radial(x,1.985,4.248)
                cup.rotation_euler=(pi/2,0,x)
                cup.data.materials.append(d['lock'])
                for p in cup.data.polygons:
                    if p.index//16 in (0,4):p.material_index=1
                k.cyl('Cap well',radial(x,1.9883,4.248),.013,.003,d['ink'],sm,(pi/2,0,x),n=12)
                k.cyl('Contact',radial(x,1.990,4.248),.0065,.003,
                      honey if j==1 else d['weld'],sm,(pi/2,0,x),n=10)
            plate(k,'Pale patch',sm,a-.015,4.085,1.9802,.153,.049,.004,d['glass'])
            # Interrupted fastening through the overlap.
            for t in (-1,1):
                sites.append((a-.015+t*.031,1.9806,4.084,.0066,.0027))
            plate(k,'Insulator end',sm,a+.009,4.133,1.9804,.131,.046,.003,d['insul'])
        else:
            bearing_plane(k,'Catch recess',sm,a,1.985,4.24,.111,.005,.037,d['seat'],.002)
            bearing_plane(k,'Catch',sm,a,1.99,4.239,.091,.009,.019,d['wire'],.003)
            for sign in (-1,1):
                x=a+sign*.018
                k.cyl('Latch pin',radial(x,1.994,4.24),.006,.004,d['lock'],sm,(pi/2,0,x),n=6)
            if i in (1,4,7):
                bearing_plane(k,'Ceramic lid',sm,a,1.982,4.104,.235,.006,.086,d['glass'],.002)
                bearing_plane(k,'Slip under',sm,a+.028,1.986,4.101,.102,.004,.041,d['teflon'])
        for s in (-1,1):
            if (s==1 and i in (0,2,5)) or (s==-1 and i in (1,6,7)):
                x=a+.083*s
                plate(k,'Fairing stiffener',sm,x,4.123,1.9812,.053,.214,.008,d['wire'])
                for z in (4.035,4.191):
                    sites.append((x,1.9815,z,.007,.0035))
        studs(k,'Wafer bolts',sm,sites,d['weld'],d['edge'],d['nut'],SEED+i)
    sites=[]
    for j in range(FAIRING_PINS):
        a=tau*j/FAIRING_PINS
        if abs(a-pi)<.112:continue
        sites.append((a,1.9874,4.566,.0059,.00174))
        if j%2==0:sites.append((a,1.9873,3.955,.0067,.00174))
    studs(k,'Edge screws',sm,sites,d['nut'],d['edge'])


# ----------------------- umbilical to command module ------------------------
def umbilical(k,d):
    """Pressed metal bridge at +Y. Folds return to the 4.597 m interface.
    Keep all of the existing CM clearance and routing of the shared part.
    """
    u=P('CSM.Umbilical')
    cheek=k.mat('Heatshield facing','C8BFA9',.81,.319,noise=47,bump=.00043)
    alloy=k.mat('Folded cap','ABA694',.73,.303,noise=52,bump=.00016)
    turned=k.mat('Chamfer','C2B299',.91,.245)
    surface(P('CSM.Umbilical fairing'),d['port cover'])
    # Narrow flange just inside each bright pinched edge. The small
    # sections are fitted to the bridge and continue onto the shoulder.
    outer=[(-2.002,4.043),(-2.104,4.168),(-2.125,4.269),(-2.102,4.432),
           (-1.852,5.05),(-1.795,5.112)]
    inner=[(-1.996,4.071),(-1.996,4.167),(-1.996,4.269),(-1.995,4.447),
           (-1.722,5.047),(-1.694,5.112)]
    for s in (-1,1):
        # Flat cheeks with a taped corner and a fitted seam at the slot.
        v=[(s*.2181,y,z) for row in zip(outer,inner) for y,z in row]
        f=[(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(outer)-1)]
        if s<0:f=[tuple(reversed(x)) for x in f]
        sheet=k.mesh('Bridge cheek',v,f,cheek,u)
        sheet.data.materials.append(alloy)
        sheet.data.polygons[-1].material_index=1
        k.tube('Bridge seam',[(s*.219,y,z) for y,z in outer],.0042,turned,u,res=0)
        for z in (4.16,4.47,4.674,4.733,4.94,5.045):
            y=-2.098+.4*max(0,z-4.42)
            k.cyl('Bridge screw',(s*.221,y+.023,z),.008,.007,d['nut'],u,(0,pi/2,0),n=7)
        k.tube('Loom seam',[(s*.2185,-2.083,4.474),(s*.2185,-1.989,4.48)],.0045,d['seat'],u,res=0)
        k.tube('Shield tape',[(s*.2185,-2.059,4.534),(s*.2185,-1.992,4.534)],.01,d['glass'],u,res=0)
    # The connector emerges through a multi-piece doubler at the elbow.
    k.box('Connector joint',(0,-2.168,4.284),(.318,.012,.136),d['seat'],u,bevel=.004)
    k.box('Connector blank',(0,-2.175,4.284),(.31,.009,.113),d['weld'],u,bevel=.0035)
    for x in (-.133,0,.133):
        for z in (4.245,4.322):
            k.cyl('Bridge pin',(x,-2.182,z),.009,.008,d['nut'],u,(pi/2,0,0),n=6)
    for s in (-1,1):
        k.box('Retention clip',(.087*s,-2.18,4.287),(.021,.012,.124),
              d['edge'],u,bevel=.0025)
    # Run the returns onto the long sloped face, with contrasting
    # polish on one stamp and enamel on the opposing land.
    theta=-atan2(.26,.641)
    for j,(z,l) in enumerate(((4.641,.092),(4.81,.222),(4.999,.07))):
        y=-2.139+(z-4.445)*.26/.641
        k.box('Bridge fold',(0,y-.0019,z),(.391,.007,l),[alloy,d['port cover'],d['glass']][j],
              u,(theta,0,0),bevel=.0024)
        for s in (-1,1):
            k.cyl('Bridge bolt',(.16*s,y-.006,z),.008,.008,d['seat'],u,(pi/2+theta,0,0),n=8)
    # A narrow border returns around the cut end of the raised cap.
    for s in (-1,1):
        k.tube('Rolled ridge',[(.202*s,y-.003,z) for y,z in
               ((-2.132,4.449),(-1.887,5.074),(-1.816,5.149),(-1.679,5.149))],
               .006,d['edge'],u,res=1)

# ------------------------ reaction control ----------------------------------
def blanket(k,d,quad,i):
    """Crimped, pinched square insulation gaiter behind the jet manifold."""
    rng=Random(SEED+i)
    # Follow eight flats out to the four turned corners.
    corners=[(-.78,-1),(.78,-1),(1,-.81),(1,.81),(.78,1),(-.78,1),(-1,.81),(-1,-.81)]
    border=[]
    for j,(x,z) in enumerate(corners):
        u,w=corners[(j+1)%8]
        count=13 if j%2==0 else 4
        border.extend((x+t*(u-x)/count,z+t*(w-z)/count) for t in range(count))
    n=len(border)
    profile=[(.033,.165,.235),(.053,.166,.232),(.067,.158,.217),(.072,.151,.218),
             (.102,.149,.22),(.136,.149,.217),(.159,.145,.215),(.177,.151,.214),
             (.19,.138,.193),(.195,.111,.157)]
    v=[]
    phases=[rng.uniform(-1,1) for _ in border]
    # Thermal buckles over the tie points. The crests move sideways from
    # one row to the next, fading under the fastened corners.
    pinches=((19,43,59),(21,56),(24,39,61),(8,30,55))[i]
    for j,(y,u,w) in enumerate(profile):
        for t,(x,z) in enumerate(border):
            r=.0057*phases[(t+j//5)%n]+.0062*sin(1.86*t-.95*j+i)+rng.uniform(-.002,.002)
            for h in pinches:
                l=t-h+.58*(j-5)
                r+=.013*sin(1.46*l)*exp(-.22*l*l-.12*(j-5)**2)
            if j in (2,6):r*=.51
            v.append((x*(u+r),-y+rng.uniform(-.0045,.0045),z*(w+r)))
    ob=k.mesh('Folded jacket '+QUADS[i],v,rows(n,len(profile)),d['weave'],quad)
    for mat in (d['glass'],d['edge'],d['porcelain']):ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.material_index=(3,1,2,0,0,0,3,0,1)[p.index//n]
        p.use_smooth=p.index//n in (3,4,5,6) and (p.index%n+2*i)%13!=0
        if p.index//n==3 and p.index%n in (6,20,41,43,55,62):
            p.material_index=1
    vwire=[Vector(v[n*6+t])+Vector((.002*border[t][0],-.001,.002*border[t][1])) for t in range(n)]
    k.tube('Cuff binding',vwire,.00295,d['wire'],quad,cyclic=True,res=0)

    for side in (-1,1):
        # Retaining wire captured at both ends by cover and cuff.
        path=[(.123,-.163,.161),(.155,-.203,.157),(.147,-.265,.151),
              (.12,-.311,.14),(.086,-.339,.104)]
        k.tube('Retaining wire',[(side*x,y,z*side+rng.uniform(-.003,.003))
               for x,y,z in path],.0051,d['wire'],quad)
        # Small hand-faired returns beside jacket's land
        k.tube('Fillet',[(x*.144,-.052+rng.uniform(-.005,.004),side*(.227+.004*cos(6*x)))
                          for x in (-1,-.7,-.43,-.1,.21,.55,.78,1)],
               .0092,d['insul'],quad)
    # Tape the pleats selectively. Each keeper follows the actual puckers
    # in the side of the cuff and tucks back under it at both ends. Leave
    # some of the coated glass bare on the foldovers at the corners.
    for sign in (-1,1):
        start=17 if sign>0 else 51
        for which,t0 in enumerate((start+1+i%2,start+10)):
            cloth=[]; folds=[]; ids=[]
            for j in range(1,10):
                for l in range(3):
                    t=t0+l
                    p=Vector(v[n*j+t])
                    p.x+=sign*((.0023,.0037,.0017)[l]+rng.uniform(-.0006,.0005))
                    if j in (1,9):p.x-=sign*.0058
                    p.z+=sign*(.002*j-.006-.003*i)
                    cloth.append(p)
                if j>1:
                    for h in range(2):
                        q=(j-2)*3+h
                        folds.append((q,q+1,q+4,q+3))
                        ids.append((0,0,1,0,0,2,2,0)[j-2])
            tab=k.mesh('Gaiter lap',cloth,folds,d['tab'] if (which+i)%2 else d['glass'],quad,smooth=True)
            tab.data.materials.append(d['wire'])
            tab.data.materials.append(d['teflon'])
            tab.data.polygons.foreach_set('material_index',ids)
        # Cord pulled into the fold using a short lacing strap.
        path=[]
        for t in range(start-2,start+16):
            p=Vector(v[n*5+t])+Vector((sign*.0026,-.0015,.0015))
            path.append(p)
        k.tube('Cuff cord',path,.0036,d['tab'],quad,res=0)
    if QUADS[i] in TAPE_TAILS:
        # Folded loop back into the wrap. Follow the irregular top of the
        # cover and turn just the last inch to reveal the bonding layer.
        v=[]; f=[]
        for j,(y,z) in enumerate(((.055,.217),(.063,.232),(.081,.226),(.113,.228),
                                  (.141,.227),(.162,.232),(.172,.231),(.181,.219))):
            for l in (-1,0,1):
                v.append((.084+.021*l+.004*sin(y*20+i),-y+.005*l*sin(j*.6),
                          z+.003*cos(j*.9+i+l)))
            if j>0:
                for t in (3*j-3,3*j-2):
                    f.append((t,t+3,t+4,t+1))
        tail=k.mesh('Tape tail',v,f,d['glass'],quad,smooth=True)
        tail.data.materials.append(d['insul'])
        for p in tail.data.polygons:
            if p.index>10:p.material_index=1

def lathe_mesh(ob,profile,n,mats,regions,smooth=True):
    """Dress in place, retaining object identities and all supplied pivots.
    Each interval can have a separate finish, e.g. oxide / weld / parent."""
    v=[(r*cos(j*tau/n),r*sin(j*tau/n),z) for r,z in profile for j in range(n)]
    reskin(ob,v,rows(n,len(profile)),mats[0],smooth)
    for m in mats[1:]: ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',[q for q in regions for _ in range(n)])
    return ob

def rocket(k,d,code,jet):
    """One of the 445 N jets, origin on its valve block.
    Keep .254 exact on this axis for the gas supplied by LIFE.
    """
    orig={o.name.split('.')[1]:o for o in jet.children if o.name.startswith('SERVICE_CSM.')}
    # Chamber, flange and short insulator escape the edge of the blanket.
    chamber=orig['Chamber']
    # One shared barrel mesh. Recessed cooling collar on each aft-facing jet.
    chamber.scale=(.92,.92,.77)
    chamber.location.z=.027
    chamber.material_slots[0].link='OBJECT'
    chamber.material_slots[0].material=d['liner'] if code in DARK_NECKS else d['chamber']
    k.cyl('Feed head',(0,0,-.023),.047,.094,d['seat'],jet,n=20)
    k.cyl('Clamp',(0,0,.005),.055,.012,d['edge'],jet,n=12)
    k.cyl('Chamber wrap',(0,0,.027),.050,.026,
          d['chill'] if code in DARK_NECKS else d['porcelain'],jet,n=24)
    k.cyl('Collar spring',(0,0,.052),.049,.006,d['nut'],jet,n=24)
    k.cyl('Contraction',(0,0,.069),.048,.022,d['liner'] if code in DARK_NECKS else d['lock'],jet,n=24,r2=.028)
    k.cyl('Split collar',(0,0,.058),.051,.0045,d['wire'],jet,n=20)
    k.cyl('Dark throat',(0,0,.0825),.031,.009,d['liner'],jet,n=28)
    for j in range(4):
        a=j*pi/2+.16
        k.cyl('Tie bolt',radial(a,.050,.004),.005,.022,d['nut'],jet,n=6)
    # Spun cones with a dark heat break, thin tooling lines and dressed lips.
    # The alternating axial bands modulate a continuous curved reflection.
    n=40
    profile=[(.026,.082),(.027,.091),(.0315,.100),(.0334,.105),(.0358,.111),
             (.0408,.125),(.0417,.1278),(.0463,.142),(.0523,.161),(.0533,.1644),
             (.0594,.185),(.0641,.202),(.0648,.2048),(.0696,.226),(.072,.242),
             (.0727,.247),(.073,.25),(.073,.254)]
    warm=code in HEAT_TINTS
    oxide=d['hot'] if warm else d['jet weld']
    temper=d['temper'] if warm else d['jet oxide']
    face=d['bells'][(QUADS.index(code[0])+int(code[1]))%3]
    lathe_mesh(orig['Jet bell'],profile,n,[face,oxide,d['jet polish'],d['nut'],
               d['lock'],temper,d['straw'] if warm else oxide,d['turn']],
               [3,1,6,6,5,2,0,0,2,0,0,2,0,1,4,7,2])
    lathe_mesh(orig['Bore'],[(.071,.254),(.0697,.2523),(.06938,.249),
              (.0689,.247),(.0685,.244),(.068,.226),(.058,.186),
              (.045,.144),(.03,.104),(.022,.09),(.019,.085)],n,
               [d['bore'],d['turn'],d['weld'],d['liner']],[2,1,3,1,1,3,0,0,0,1])
    orig['Throat'].location.z=.078
    # End the rim at the actual exit, with a 1.8 mm rolled edge.
    mouth=orig['Mouth']
    # The supplied torus has 144 stations. At this diameter the 48
    # stations here give <0.16 mm maximum deviation from a circle.
    spline=mouth.data.splines[0]
    mouth.data.splines.remove(spline)
    spline=mouth.data.splines.new('POLY')
    spline.points.add(47)
    spline.points.foreach_set('co',[v for t in range(48)
        for v in (.072*cos(t*tau/48),.072*sin(t*tau/48),.254,1.)])
    spline.use_cyclic_u=True
    mouth.data.bevel_depth=.00175
    mouth.location.z=-.00165
    surface(mouth,d['rim'])

def face_wrap(k,d,q,i):
    """Five slightly overlapping turns of tape on the outboard face.
    Each has a shallow ridge where it is laid over the preceding edge.
    The two outside edges are tucked back down to the white panel.
    """
    v=[]; f=[]; ids=[]
    n=13
    rng=Random(SEED+i*87)
    h=.182/FACE_PASSES
    # There is one lifted edge at each join. Each pair of tape courses
    # shares its last vertex row, giving a continuous covered surface.
    segments=[(0,.00134),(.14,.0014),(.78,.00145),(.91,.0015),(.959,.00228)]
    turn=deg([.47,-.35,-.25,.26][i])
    for j in range(FACE_PASSES+1):
        for t,(u,depth) in enumerate(segments):
            if j==FACE_PASSES and t: break
            first=(j==t==0)
            last=(j==FACE_PASSES)
            b=len(v)
            for a in range(n):
                x=.122*((a-1)/(n-3)-.5)
                if a in (0,n-1):x=.0632*(-1 if a==0 else 1)
                z=-.091+h*(j+u)+.00145*sin(j+u+9*x)
                y=depth+.00024*sin(a*1.7+j*.7)+rng.uniform(-.000115,.000115)+.00043*exp(-(a-j-3.3)**2)
                if first or last or a in (0,n-1):y=.00052
                v.append((.0006+x*cos(turn)+z*sin(turn),-.3438-y,
                          .014+z*cos(turn)-x*sin(turn)))
            if b:
                f.extend((b+x-n,b+x+1-n,b+x+1,b+x) for x in range(n-1))
                ids.extend([2 if not t else (j+i)%2]*(n-1))
    tape=d['teflon'] if i==1 else d['liner tape']
    o=k.mesh('Face tape',v,f,tape,q,smooth=True)
    o.data.materials.append(d['porcelain'] if i==1 else d['ivory tape'])
    o.data.materials.append(d['glass'])
    o.data.polygons.foreach_set('material_index',ids)

def quad_cover(k,d,q,i):
    """Thermal plate below a pair of formed clamps, enamel and bare tabs.
    Local -Y faces outward on all four islands.
    """
    cover=next(o for o in q.children if '.White cover' in o.name)
    surface(cover,d['teflon'])
    # The cover is pinched onto a darker gasket. Let the matte and
    # satin glass tapes make separate marks when the front goes white.
    k.box('Quad seal',(0,-.316,0),(.212,.022,.279),d['seat'],q,bevel=.008)
    k.box('Front laminate',(0,-.3425,0),(.166,.004,.213),d['porcelain'],q,bevel=.0014)
    face_wrap(k,d,q,i)
    for side in (-1,1):
        k.box('ID seam',(0,-.346,side*.091),(.154,.003,.005),d['wire'],q)
        k.box('Clamp edge',(side*.102,-.332,0),(.013,.023,.263),d['edge'],q,bevel=.003)
        k.box('Insulating return',(side*.105,-.307,0),(.018,.048,.211),d['teflon'],q,bevel=.006)
        k.box('Axial lip',(0,-.321,side*.139),(.177,.034,.009),d['edge'],q,bevel=.003)
        for t in (-1,1):
            x,z=side*.083,t*.105
            k.cyl('Keeper washer',(x,-.3447,z),.016,.004,d['weld'],q,(pi/2,0,0),n=14)
            k.cyl('Stake',(x,-.3495,z),.0051,.002,d['seat'],q,(pi/2,0,0),n=6)
            # Seamed lower part of the box. Leave each valve proud.
            k.box('Turned ear',(side*.105,-.247,t*.121),(.02,.111,.047),
                  d['glass'],q,bevel=.006)
            k.box('Return angle',(side*.083,-.207,t*.151),(.049,.061,.012),
                  d['teflon'],q,bevel=.003)
            k.cyl('Cap screw',(side*.116,-.26,t*.12),.008,.005,d['lock'],q,(0,pi/2,0),n=6)
        # Paired torque-braids clamped under the lower manifold fairing.
        points=[(x*side,-y,z*side) for x,y,z in
                ((.102,.304,.088),(.127,.289,.09),(.134,.262,.093),(.139,.253,.098),
                 (.139,.235,.101),(.134,.205,.096),(.119,.184,.097))]
        k.tube('Manifold braid',points,.0094,d['seat'],q,res=1)
        k.tube('Braid runner',[(x+.007*side,y,z+.004*side) for x,y,z in points],
               .0032,d['wire'],q,res=0)
        # Lockwire turns twice at the stakes and lies flat in a pair
        # of shallow tucks in the outer insulation. Broken sun glints
        # follow its actual path as the vehicle rolls.
        points=[(.082,.105),(.075,.095),(.076,.057),(.072,.024),(.077,-.033),
                (.076,-.070),(.084,-.09),(.082,-.108)]
        for twist in (-1,1):
            path=[(side*x+.0024*twist*(-1)**j,
                   -.350+.0016*sin(j*2.2+i),z) for j,(x,z) in enumerate(points)]
            k.tube('Staking wire',path,.0026,d['lock'] if twist<0 else d['wire'],q,res=0)
        for t in (-1,1):
            k.box('Lockwire cleat',(side*.076,-.349,t*.064+.006*i),
                  (.019,.006,.014),d['glass'],q,(0,.044*t,0))
    if i in (0,3):
        # Small uncovered edge of the compound on the insulation.
        k.box('Insulation join',(-.064,-.3457,.029),(.008,.0013,.118),d['insul'],q,
              (0,.016,0))

def jets(k,d):
    d['chamber']=k.mat('Cold steel','575F5E',.8,.33)
    d['liner tape']=k.mat('Treated tape','BCB4A4',.31,.431,noise=32,bump=.00069)
    d['ivory tape']=k.mat('Lapped tape','D3CCB8',.252,.396,noise=32,bump=.00058)
    d['tab']=k.mat('Fibre stay','AA9F85',.41,.445,noise=61,bump=.00038)
    d['weave']=k.mat('Silica cloth','CFD1CA',.234,.438,noise=24,bump=.0016)
    d['jet oxide']=k.mat('Drawn bell oxide','555860',.803,.306,noise=83,bump=.000134)
    d['bore']=k.mat('Unlit bore','19191E',.38,.617)
    d['turn']=k.mat('Inturned rim','47403F',.76,.373)
    d['rim']=k.mat('Skived lip','BBB4A4',.9,.244)
    d['temper']=k.mat('Blue oxide','646876',.816,.322,noise=33,bump=.00017)
    d['straw']=k.mat('Temper straw','836F5E',.832,.316,noise=60,bump=.000081)
    d['jet weld']=k.mat('Jet oxide','6F6966',.78,.338)
    d['chill']=k.mat('Throat break','484B4F',.725,.383)
    d['bells']=[k.mat('Spun sheet %d'%j,c,.832,r,noise=48,bump=.00017)
                for j,(c,r) in enumerate((('757B80',.285),('706A66',.249),('727679',.305)))]
    d['jet polish']=k.mat('Tool mark','83847F',.847,.237)
    for i,letter in enumerate(QUADS):
        quad=P('CSM.Quad '+letter)
        blanket(k,d,quad,i)
        quad_cover(k,d,quad,i)
        for index in range(1,JETS_PER_PACK+1):
            code=letter+str(index)
            rocket(k,d,code,P('Jet'+code))

# ------------------------------- SPS ----------------------------------------

def aft_wrap(k,d,sm):
    # The tank-end MLI lies against the aft shield. Cut the outer gores away
    # from the HGA hinge and metal sockets. Each crease fans out from a tuck.
    domes=stock('Aft dome')
    for i in range(DOMES):
        o=domes[i]
        # The factory ball is linked. Only these six covers have individual
        # cut patterns that need unique low-resolution topology.
        if o.data.users>1:
            o.data=bpy.data.meshes.new('SERVICE_Flight.Aft wrap '+str(i+1))
        angle=polar(o.location)
        rng=Random(SEED+31*i)
        n=56
        phases=[rng.uniform(-1,1) for _ in range(n)]
        v=[]
        for j in range(17):
            phi=.013+1.464*j/16
            for t in range(n):
                theta=tau*t/n
                h=sin(phi)
                ripple=.009*sin(15*theta+3.1*h+i)+.005*cos(22*theta-4*h)+.009*phases[t]
                z=-.258*cos(phi)+(ripple+rng.uniform(-.005,.005))*h**.5
                p=Vector((.528*cos(theta)*h,-.55*sin(theta)*h,z))
                if i in (3,4) and abs(p.x)>.35 and p.y<-.18:
                    p.z+=.045
                v.append(p)
        f=rows(n,17)
        # Negative-Y local radial axis. Angles above wind clockwise.
        f=[tuple(reversed(face)) for face in f]
        f.append(tuple(range(n)))
        reskin(o,v,f,d['foil'])
        o.rotation_euler.z=angle
    # One central gathered wrap between the thrust gimbal and the shield.
    v=[]; n=104
    sections=[(.639,-.282),(.676,-.248),(.704,-.232),(.697,-.21),(.706,-.188),
              (.688,-.164),(.721,-.147),(.736,-.109),(.732,-.088)]
    for j,(r,z) in enumerate(sections):
        for i in range(n):
            a=tau*i/n
            v.append(radial(a,r+.008*sin(24*a+j)+.005*sin(35*a),z+.008*cos(17*a-j)))
    k.mesh('Gimbal cuff',v,rows(n,len(sections)),d['foil'],sm)

def aft_fittings(k,d):
    """Flared boots backing the pink insulating plates and terminal clusters.
    Preserve the supplied radial station and azimuth of each fitting. A
    radial face on these cups is visible in the profile of the flown article.
    """
    rose=k.mat('Ceramic shield ears','A16B63',.215,.495,noise=62,bump=.000148)
    shield=k.mat('Tucked metal sheet','CEBDA5',.885,.261,noise=36,bump=.0026)
    for i,par in enumerate(stock('Aft fitting')):
        rng=Random(SEED+i)
        old=list(par.children)
        axis=k.empty('Terminal plane',(0,-.117,-.09),(-pi/2,0,0),par)
        axis.scale=(.877,.877,.87)
        for ob in old:
            ob.parent=axis
            if '.Socket' in ob.name:
                surface(ob,rose)
            if '.Pin' in ob.name:
                ob.scale.x=ob.scale.y=rng.uniform(.77,1.14)
                ob.scale.z=rng.uniform(.87,1.3)
                k.cyl('Pin eye',(*ob.location.xy,-.0615-.0085*ob.scale.z),.008,.0027,
                      d['seat'] if i%2==0 else d['nut'],axis,n=7)
            if '.Plug' in ob.name:surface(ob,d['ink'])
        # Three faces and a chamfered back return share the socket pins.
        k.cyl('Central ferrule',(0,0,-.068),.024,.033,d['wire'],axis,n=12)
        k.cyl('Pin bore',(0,0,-.085),.012,.004,d['seat'],axis,n=10)
        sh._csm_shell(k,'Terminal return',[(.089,-.052),(.097,-.051),
                       (.102,-.045),(.104,-.039)],rose,axis,32)
        k.box('Terminal apron',(0,-.079,-.001),(.251,.134,.075),rose,axis,bevel=.008)
        # Shallow corrugations where the thin loose foil is tucked under
        # each edge of the pressed metal. Top returns into the heatshield.
        n=39
        v=[]
        stages=[(-.214,.04),(-.197,.67),(-.134,.92),(-.081,.97),
                (-.053,1.),(0,1.024),(.051,1.006),(.095,.982),
                (.118,.964),(.141,.82),(.149,.56),(.16,.27),(.176,-.078)]
        for j,(depth,drop) in enumerate(stages):
            for t in range(n):
                u=2*t/(n-1)-1.
                x=u*.417
                # depth measured outward from fitting station at 1.695.
                y=-min(depth,.82*depth)+x*x/(2*(1.695+depth))
                fillet=.166*exp(-abs(x/.155)**1.72)
                z=.024-drop*(.045+.013*cos(u*pi)+fillet)
                w=sin(17*u+1.1*j+i)*.007+rng.uniform(-.0055,.0055)
                v.append((x,y+w*.36,z+w))
        f=[(j,j+1,j+n+1,j+n) for h in range(len(stages)-1) for j in range(h*n,(h+1)*n-1)]
        panel=k.mesh('Foil boot %d'%i,v,f,shield,par,smooth=True)
        panel.data.materials.append(d['foil'])
        for p in panel.data.polygons:
            p.material_index=int((p.index//(n-1) in (2,7)) or p.index%(n-1) in (2,19,27))
            if p.index//(n-1) in (2,3,8,10): p.use_smooth=False
        points=[v[j] for j in range(n*10,n*11)]
        k.tube('Crimp under pin block',points,.005,d['wire'],par,res=0)

def aft_ring(k,d,sm):
    # Keep the mating land Z=0 completely clear of the departing doors.
    # Thin spun return and twin rows of small countersinks along the sill.
    sh._csm_shell(k,'Shield lip',[(1.874,-.094),(1.899,-.088),(1.901,-.059),
                   (1.904,-.055),(1.908,-.046),(1.908,-.031),(1.9,-.028)],d['wire'],sm,192)
    sh._csm_shell(k,'Sill gasket',[(1.898,-.029),(1.909,-.023),(1.909,-.009),(1.896,-.005)],
                  d['seat'],sm,192)
    sites=[(j*tau/SILL_PINS,1.968,AFT+.032,.0068,.0021) for j in range(SILL_PINS)]
    studs(k,'Sill rivets',sm,sites,d['nut'],d['edge'])
    # Close the lower edge and return the folded stiffeners into the seam.
    v=[];f=[]
    for ob in stock('Rear stiffener'):
        a=polar((ob.data.vertices[0].co+ob.data.vertices[2].co)*.5)
        if abs((a-pi/4+pi/2)%pi-pi/2)<.052:continue
        step=[(-.019,.0004),(-.01,.0088),(.009,.0092),(.018,.0003)]
        j=len(v)
        v.extend(radial(a+x/R,R+dr,z) for z in (.337,1.443) for x,dr in step)
        f.extend((j+i,j+i+1,j+i+5,j+i+4) for i in range(3))
        f.extend([(j+3,j+2,j+1,j),(j+4,j+5,j+6,j+7)])
    k.mesh('Hat sections',v,f,d['weld'],sm)
    # Grouped access doors below the aerial in the ground photo, opposite
    # members in alternate finishes. End brackets attach to the lower band.
    for i,a in enumerate((deg(-45),deg(135))):
        points=[]
        for s in (-1,1):
            x=a+s*.067
            plate(k,'Aft leaf',sm,x,.89,R+.0118,.235,1.077,.011,
                  d['port cover'] if (s+i)==1 else d['port dull'],depth=.0134)
            for end in (-1,1):
                z=.89+.422*end
                plate(k,'Aft finger recess',sm,x,z,R+.0144,.174,.103,.011,d['seat'])
                bearing_plane(k,'Over centre catch',sm,x,R+.024,z,.123,.022,.042,d['glass'],.006)
                for side in (-1,1):
                    points.append((x+side*.039,R+.0144,z,.008,.0029))
            arc(k,'Turnover',sm,a+s*.006,.008,.338,1.44,R+.0135,d['edge'],2,.0097)
        studs(k,'Latch screws',sm,points,d['edge'],d['nut'])

def bell_r(z):
    s=BELL_STATIONS
    def slope(i):
        a,b=s[max(0,i-1)],s[min(len(s)-1,i+1)]
        return (b[0]-a[0])/(b[1]-a[1])
    for i in range(len(s)-1):
        r0,z0=s[i]
        r1,z1=s[i+1]
        if z<=z1:
            t=(z-z0)/(z1-z0)
            return (r0+(r1-r0)*(3-2*t)*t*t+
                    (z1-z0)*t*(1-t)*((1-t)*slope(i)-t*slope(i+1)))
    return s[-1][0]

def bell_material(k,name,c,metal,rough):
    # Dark oxide, as fabricated before SPS-1. Run the rolling marks along
    # each welded gore, avoiding a mottled stone pattern in the highlight.
    m=k.mat(name,c,metal,rough,noise=1,bump=.00094)
    nd=m.node_tree.nodes
    wire=m.node_tree.links.new
    vec=nd.new('ShaderNodeVectorMath')
    vec.location=(-1010,170)
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(32.,32.,6.8)
    tex=next(n for n in nd if n.type=='TEX_COORD')
    tex.location=(-1240,130)
    wire(tex.outputs['Object'],vec.inputs[0])
    wire(vec.outputs[0],next(n for n in nd if n.type=='TEX_NOISE').inputs[0])
    mapper=next(n for n in nd if n.type=='MAP_RANGE')
    mapper.inputs[3].default_value=rough-.103
    mapper.inputs[4].default_value=rough+.11
    # Slight differences in oxide along the rolling direction, interrupted
    # on the niobium where the individual welded sheets were dressed.
    coarse=nd.new('ShaderNodeTexNoise')
    coarse.location=(-788,-555)
    coarse.inputs['Scale'].default_value=.175
    coarse.inputs['Detail'].default_value=3.5
    wire(vec.outputs[0],coarse.inputs['Vector'])
    finish=nd.new('ShaderNodeMath')
    finish.location=(-513,-549)
    finish.operation='MULTIPLY_ADD'
    wire(next(n for n in nd if n.type=='TEX_NOISE').outputs[0],finish.inputs[0])
    finish.inputs[1].default_value=.52
    wire(coarse.outputs[0],finish.inputs[2])
    film=nd.new('ShaderNodeValToRGB')
    film.location=(-286,-520)
    wire(finish.outputs[0],film.inputs[0])
    a,b=film.color_ramp.elements
    a.position=.38
    b.position=1.
    rgb=sh._rgba(c)[:3]
    mrange=.158 if name.startswith('Titanium') else .205
    a.color=tuple(j*(1-mrange) for j in rgb)+(1.,)
    b.color=tuple(j*(1+mrange*.78) for j in rgb)+(1.,)
    # Subtle tonal bands on either side of the circumferential joins.
    # These are weld colours, not engine exhaust deposits.
    bands=nd.new('ShaderNodeVertexColor')
    bands.layer_name='SERVICE_Anneal'
    bands.location=(-496,-902)
    oxide=nd.new('ShaderNodeMixRGB')
    oxide.location=(-14,-456)
    oxide.blend_type='MULTIPLY'
    oxide.inputs[0].default_value=1
    wire(film.outputs[0],oxide.inputs[1])
    wire(bands.outputs[0],oxide.inputs[2])
    wire(oxide.outputs[0],nd.get('Principled BSDF').inputs['Base Color'])
    return m

def annealed_strips(ob,lower):
    """Scant temper colour left on the sheet when the rings were joined."""
    me=ob.data
    anneal=me.attributes.new('SERVICE_Anneal','FLOAT_COLOR','POINT')
    colour=[]
    for v in me.vertices:
        z=v.co.z
        a=polar(v.co)
        u=(a*GORES/tau+.5)%1
        # Restrained bronze at the broad flange. A cool oxide near the
        # heel, patched in where it was polished off the finished weld.
        phase=.016*sin(a*13+z*6)+.009*cos(a*7-z*3)
        flange=max(exp(-((z+1.478+phase)/.082)**2), exp(-((z+2.77+phase)/.072)**2))
        draw=(1-abs(2*u-1))**3
        end=0 if lower else exp(-((z+.47+phase*3)/.172)**2)
        bare=.86+.125*sin(a*8+z*6)
        colour.extend((1-.09*flange+.044*draw+.142*end*bare,
                       1-.153*flange+.025*draw+.044*end,
                       1-.228*flange-.119*end*bare+.061*sin(3*z+phase*12),1))
    anneal.data.foreach_set('color',colour)

def welded_gores(k,d,motor,pts,titanium):
    # Faint weld crowns, with sheltered bright facets at a few of the
    # backsteps. Most of the conical surface stays completely quiet.
    v=[]; f=[]; slots=[]
    rng=Random(SEED+int(titanium))
    if not titanium:
        # Break up the small dressed flashes visible along the forward
        # seams (LOOK 13). Follow the actual shell chords exactly.
        pts=[(r+(r1-r)*t/WELD_STEPS,z+(z1-z)*t/WELD_STEPS)
             for (r,z),(r1,z1) in zip(pts,pts[1:]) for t in range(WELD_STEPS)]+[pts[-1]]
    for j in range(GORES):
        a=(j+.5)*tau/GORES
        start=len(v)
        for i,(r,z) in enumerate(pts):
            offset=.00072*sin((1.44 if titanium else .25)*i+j)+.00049*rng.uniform(-1,1)
            stress=.5+.25*sin(5*a+z*19)+.25*cos(z*8-j)
            relief=(.00057 if titanium else .00093)*rng.uniform(.65,1.23)*(.56+stress*.86)
            w=.00208 if titanium else rng.uniform(.00120,.00289)
            # Narrow oxide on the heat-affected land. The crown catches
            # light intermittently where the bead has been ground flush.
            half=.0069+stress*.0036
            for x,h in [(-half,.00011),(-.0051,.0002),(-w,relief),
                         (w,relief),(.0051,.00021),(half,.00011)]:
                v.append(radial(a+(x+offset)/r,r+h,z))
            if i==0:continue
            q=start+(i-1)*6
            f.extend((q+t,q+t+1,q+t+7,q+t+6) for t in range(5))
            wing=2 if stress>.29 else 0
            if titanium:
                slots.extend([wing,0,int(rng.random()>.885),0,wing])
            else:
                exposed=rng.random()>.70+.254*cos(7.2*j+.19*i)
                slots.extend([wing,int(exposed and rng.random()<.27),int(exposed),0,wing])
    ob=k.mesh('Titanium welds' if titanium else 'Niobium welds',v,f,
              d['Ti bead'] if titanium else d['Nb bead'],motor)
    ob.data.materials.append(d['bead flash'])
    ob.data.materials.append(d['Ti land'] if titanium else d['Nb land'])
    ob.data.polygons.foreach_set('material_index',slots)

def throat(d):
    # Return the boot around the cold throat. The dark cavity terminates
    # ahead of the gimbal skirt, with the outer bearing unchanged.
    boot=P('CSM.SPS boot')
    boot.modifiers.clear()
    boot.location.z=0.
    lathe_mesh(boot,[(.51,-.185),(.545,-.249),(.559,-.255),(.637,-.255),(.657,-.236),
                     (.663,-.207),(.663,-.038),(.51,-.038),(.51,-.185)],96,
               [d['liner'],d['seat']],[0,0,1,1,0,0,0,0])
    insert=P('CSM.SPS throat')
    insert.location.z=0.
    lathe_mesh(insert,[(.008,-.124),(.115,-.121),(.142,-.127),(.19,-.133),
                       (.301,-.141),(.451,-.161),(.483,-.168)],96,
               [d['graphite'],d['liner']],[0,0,0,1,1,1])
    # Blind dark centre. No emission, no exhaust.
    mesh=insert.data
    v=[x.co[:] for x in mesh.vertices]+[(0,0,-.124)]
    f=[p.vertices[:] for p in mesh.polygons]
    slots=[p.material_index for p in mesh.polygons]
    f.extend((len(v)-1,(i+1)%96,i) for i in range(96))
    reskin(insert,v,f,d['graphite'],True)
    insert.data.materials.append(d['liner'])
    insert.data.polygons.foreach_set('material_index',slots+[0]*96)

def engine(k,d):
    throat(d)
    sps=P('CSM.SPS')
    d['Ti land']=k.mat('Titanium weld shoulder','555F69',.49,.533)
    d['Nb land']=k.mat('Niobium weld shoulder','514F51',.482,.518)
    d['Ti bead']=k.mat('Aft weld','68747F',.49,.509)
    d['Nb bead']=k.mat('Fore weld','605F61',.492,.503)
    d['bead flash']=k.mat('Spot dress','939188',.586,.427)
    ti=[bell_material(k,'Titanium sheet '+str(j),c,.42,.515+r)
        for j,(c,r) in enumerate([('5C6973',0),('606D78',.018),('586574',-.021)])]
    nb=[bell_material(k,'Coated niobium '+str(j),c,.455,.497+r)
        for j,(c,r) in enumerate([('5A585D',0),('5C5B5E',-.023),('555459',.017)])]
    # Re-profile, preserving object names and visible surfaces for S6.
    lo=[]; hi=[]
    for i in range(len(BELL_STATIONS)-1):
        za,zb=BELL_STATIONS[i][1],BELL_STATIONS[i+1][1]
        for q in range(4):
            z=za+(zb-za)*q*.25
            (lo if i<4 else hi).append((bell_r(z),z))
    lo.append(BELL_STATIONS[4])
    hi.append(BELL_STATIONS[-1])
    for pts,mats,part in ((lo,ti,'Titanium extension'),(hi,nb,'Niobium extension')):
        ob=P('CSM.'+part)
        lathe_mesh(ob,pts,CIRCLE,mats,[0]*(len(pts)-1))
        variants=[1,0,0,1,2,0,1,0,0,2,2,1,0,1,2,0]
        for p in ob.data.polygons:
            p.material_index=variants[int(.5+((p.index%CIRCLE)+.5)*GORES/CIRCLE)%GORES]
        annealed_strips(ob,part=='Titanium extension')
        welded_gores(k,d,sps,pts,part=='Titanium extension')
    inside=[(r-.016,z) for r,z in reversed(lo+hi[1:])]
    lathe_mesh(P('CSM.Dark divergent'),inside,CIRCLE,[d['graphite'],d['liner']],
               [0]*16+[1]*16)
    # Turn the open skirt back on itself. A thin, dark joint is visible at
    # the end and a second one at the division between niobium and titanium.
    sh._csm_shell(k,'Machined return',[(1.25,EXIT+.008),(1.25,EXIT),(1.263,EXIT),
                 (1.2665,EXIT+.0016),(1.269,EXIT+.009),(1.266,EXIT+.018)],d['edge'],sps,CIRCLE)
    hoops=stock('SPS hoop')
    hoops[0].hide_render=True
    hoops[1].data.bevel_depth=.0145
    hoops[2].data.bevel_depth=.0235
    for ob in hoops[1:3]:surface(ob,d['ink'])
    for j,ob in enumerate(hoops[4:]):
        ob.data.bevel_depth=.0053 if j==0 else .0060
        surface(ob,d['Nb land'])
    for z,seat in [(-2.756,d['lock']),(-1.51,d['seat']),(-1.433,d['Nb bead'])]:
        sh._csm_shell(k,'Spun shoulder',[(bell_r(z+dz)+h,z+dz)
                     for h,dz in ((0,-.007),(.0024,-.002),(.002,.003),(0,.007))],
                     seat,sps,CIRCLE)
    sites=[((q+.5)*tau/SKIRT_FIXINGS,bell_r(z),z,.0081,.0031)
           for q in range(SKIRT_FIXINGS) for z in (-2.737,-1.531)]
    studs(k,'Skirt ties',sps,sites,d['seat'],d['Ti bead'])
    # Narrow pressed bands over the join between unlike metals. The fixed
    # diameter and exposed lip stay clear of the folding antenna.
    v=[]; f=[]
    for j in range(GORES):
        a=(j+.5)*tau/GORES
        for z in (-1.503,-2.751):
            start=len(v)
            for dz,dr in ((-.023,.0002),(-.019,.005),(-.013,.007),
                          (.012,.0075),(.016,.005),(.023,.00016)):
                for side in (-1,1):
                    v.append(radial(a+.009*side,bell_r(z+dz)+dr,z+dz))
            for u in range(5):
                h=start+u*2
                f.append((h,h+1,h+3,h+2))
    k.mesh('Band splices',v,f,d['lock'],sps)

def build():
    k=sh._Kit('SERVICE_Flight')
    k.collection=base.collection('SERVICE')
    sm=P('CSM.SM')
    d=hardware(k)
    skin(k,d)
    folded_splices(k,d,sm)
    bolt_strips(k,d,sm)
    national_marks(k,d)
    tapered_panels(k,d,sm)
    seal_returns(k,d,sm)
    scimitars(k,d)
    ports(k,d,sm)
    radiators(k,d,sm)
    fairing_plates(k,d,sm)
    umbilical(k,d)
    jets(k,d)
    aft_wrap(k,d,sm)
    aft_fittings(k,d)
    aft_ring(k,d,sm)
    engine(k,d)
