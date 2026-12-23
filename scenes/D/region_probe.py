"""Columbia nose. Profiles and fabrication dimensions below in millimetres.

The fixed mating land is local z=0 at base.NOSE under CSM.CM.
The CSM.Probe pivot in base owns the stroke. In each leg r is +X,
with the trunnion on +Y. Angles are radians unless wrapped in rad().

Start at build(). The elbow in front of camera S5 is leg 0.
collar(), barrel_finish() and locks() make the fixed ring.
core() and head() ride on the shared stroke. leg() makes both halves
of each linkage. actuate() samples their r,z solution onto rigid
parts and keys the small response of the harness. These curves play
with Python disabled. For optional contact QA see measure_contacts().
"""
from math import sqrt, pi, tau, sin, cos, atan2, exp, radians as rad
import random
import bpy
from mathutils import Vector as V
import base, shared

SEED = 11769
N_ARMS = 3
N_LOCKS = 12
N_FACE_STUDS = 12
N_COUNTERSUNKS = 18
# Angles below are in degrees. Positions and widths are mm.
PACKING = ((-88.6,516.45,6.7),(-76.6,510.5,4),(-46.55,510.6,2.5),
           (-3.1,476,2.88),(-3.71,448,3.5))
BARREL_GROOVES = ((-39.5,-38.5,-37.7,-34.1),(-29.5,-27.9,-13.05,-12.1,-10.3))
HUB_GROOVES = (158.7,193.1,194.05)
BARREL_SCUFFS = ((-81,-19,21,-4,.38),(-63,-30,-14,2,.62),(-134,-21,35,6,.51))
SHAFT_SCUFF = (-65,234,12,11,.56)
SPIRAL_EXITS = ((-113,-24,427),(-93,-21.27,220))
SEALANT_TAILS = ((-97.7,24),(-75.5,-16))
PIN_ANGLES = (.05,.31,-.1,-.18,.14,-.24)  # radians
N_SEALS = len(PACKING)
N_GROOVES = len(HUB_GROOVES)+sum(map(len,BARREL_GROOVES))
N_SCARS = len(BARREL_SCUFFS)+1
N_PINS = 2*N_ARMS
LINK_SWEEP = rad(1.6)
START_KEY,END_KEY = 0,217

PILOT = shared.CSM_PROBE_EXTENSION * 1000
TRAVEL = base.STROKE * 1000
AXLE = (270, 0, 222)
HUB = (74, 0, 508)
TRUNNION = (337, 0, -335)
SHOCK_FOOT = (256, 0, -335)
GUIDE_EYE = (104, 0, 180)
ZERO = (0,0,0)
XPLUS = (0,pi/2,0)
YPLUS = (-pi/2,0,0)
mm = lambda p: V(p)*.001
polar = lambda r,a,z: (r*cos(a),r*sin(a),z)


# Local low-overhead fabrication helpers. The lathe builds closed, indexed
# sections which can switch finish at individual steps. Profiles run up
# the outside of the part, then return down its bore.
def pivot(label,par,loc=ZERO,rot=ZERO):
    o=k.empty(label,mm(loc),rot,par)
    o.empty_display_size=.012
    return o

def lathe(label,par,profile,finish,n=48,loc=ZERO,rot=ZERO):
    # (radius,z[,material of following span]), optional axis at each end.
    key=('turn',tuple(profile),finish,n)
    if key not in k.cache:
        vv=[]; ff=[]; ii=[]; rings=[]
        mats=[finish]
        circle=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
        for r,z,*_ in profile:
            rings.append(len(vv))
            if r: vv.extend((x*r*.001,y*r*.001,z*.001) for x,y in circle)
            else: vv.append((0,0,.001*z))
        for j,(r,z,*f) in enumerate(profile):
            nxt=(j+1)%len(rings)
            s=profile[nxt][0]
            a,b=rings[j],rings[nxt]
            if not (r or s): continue
            mat=f[0] if f else finish
            if mat not in mats: mats.append(mat)
            ii.extend([mats.index(mat)]*n)
            if r==0: ff.extend((a,b+(p+1)%n,b+p) for p in range(n))
            elif s==0: ff.extend((a+p,a+(p+1)%n,b) for p in range(n))
            else: ff.extend((a+p,a+(p+1)%n,b+(p+1)%n,b+p) for p in range(n))
        me=k._geo(label,vv,ff,finish,True)
        for m in mats[1:]: me.materials.append(m)
        if len(mats)>1: me.polygons.foreach_set('material_index',ii)
        me.set_sharp_from_angle(angle=rad(27))
        k.cache[key]=me
    return k._obj(label,k.cache[key],mm(loc),rot,par)

def bush(label,par,r,lo,hi,finish,b=.6,n=36,bore=0,loc=ZERO,rot=ZERO):
    return lathe(label,par,[(bore,lo),(r-b,lo),(r,lo+b),(r,hi-b),(r-b,hi),(bore,hi)],finish,n,loc,rot)

def block(label,par,loc,size,finish,b=.8,rot=ZERO):
    return k.box(label,mm(loc),mm(size),finish,par,rot,b*.001)

def plate(label,par,outline,cy,width,finish,b=.8):
    # Outline in XZ. Extrude parallel to pivot.
    n=len(outline)
    if sum(x*outline[(i+1)%n][1]-z*outline[(i+1)%n][0] for i,(x,z) in enumerate(outline))<0:
        outline=outline[::-1]
    vv=[mm((x,y,z)) for y in (cy-width/2,cy+width/2) for x,z in outline]
    ff=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    ff.extend((i,i+n,n+(i+1)%n,(i+1)%n) for i in range(n))
    return k.mesh(label,vv,ff,finish,par,False,b*.001)

def line(label,par,xyz,r,finish,cyclic=False):
    return k.tube(label,list(map(mm,xyz)),r*.001,finish,par,cyclic,res=1)

def arc(label,par,r,z,a,da,g,finish,n=18):
    return line(label,par,[polar(r,a+da*i/n,z) for i in range(n+1)],g,finish)


def grain(label,hex6,metal,rough,scratch,scale,angle=0,bump=.006):
    """Turned/ground finish. Coordinates in local metres, not bounding-box
    units. The depth of the grain is in mm. Only the roughness scan/meso
    relief comes from the library, so the hue is set here under the Sun."""
    mat=k.mat(label,hex6,metal,rough)
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    def node(t,x,y):
        a=nodes.new('ShaderNode'+t)
        a.location=(x,y)
        return a
    p=nodes['Principled BSDF']
    coords=node('TexCoord',-1420,-40)
    mapping=node('Mapping',-1180,0)
    link(coords.outputs['Object'],mapping.inputs[0])
    mapping.inputs['Scale'].default_value=scale
    mapping.inputs['Rotation'].default_value=(0,angle,angle*.37)
    off=node('ObjectInfo',-1690,460)
    shift=node('VectorMath',-1410,460)
    shift.operation='SCALE'
    shift.inputs[0].default_value=(.974,2.44,1.66)
    link(off.outputs['Random'],shift.inputs['Scale'])
    link(shift.outputs[0],mapping.inputs['Location'])
    img=node('TexImage',-940,0)
    img.image=scratch
    img.projection='BOX'
    img.projection_blend=.14
    link(mapping.outputs[0],img.inputs[0])
    # A slow change in temper behind sharper, directionally wiped lines.
    noise=node('TexNoise',-900,450)
    noise.inputs['Scale'].default_value=70
    noise.inputs['Detail'].default_value=2.2
    link(coords.outputs['Object'],noise.inputs[0])
    mix=node('Math',-605,440)
    mix.operation='MULTIPLY_ADD'
    mix.inputs[1].default_value=.29
    link(noise.outputs[0],mix.inputs[0])
    link(img.outputs[0],mix.inputs[2])
    rg=node('MapRange',-360,500)
    rg.inputs[1].default_value=.462
    rg.inputs[2].default_value=.76
    rg.inputs[3].default_value=rough-(.067 if 'Sliding' in label else .091)
    rg.inputs[4].default_value=rough+(.069 if 'Sliding' in label else .096)
    link(mix.outputs[0],rg.inputs[0])
    link(rg.outputs[0],p.inputs['Roughness'])
    tint=node('MixRGB',-350,160)
    color=shared._rgba(hex6)[:3]
    tint.inputs[1].default_value=tuple(t*(.599 if 'Sliding' in label else .421) for t in color)+(1,)
    tint.inputs[2].default_value=tuple(min(.96,t*(1.23 if 'Sliding' in label else 1.336)) for t in color)+(1,)
    link(mix.outputs[0],tint.inputs[0])
    link(tint.outputs[0],p.inputs['Base Color'])
    normal=node('Bump',-360,-130)
    normal.inputs['Strength'].default_value=.37
    normal.inputs['Distance'].default_value=bump*.001
    link(img.outputs[0],normal.inputs['Height'])
    link(normal.outputs[0],p.inputs['Normal'])
    return mat

def rubbed(mat,texture,scale,rotation,amount):
    """Residue left at assembly on handled alloys. Does not touch the
    polished bearing or the black thermal cloth."""
    tree=mat.node_tree
    bsdf=tree.nodes['Principled BSDF']
    link=tree.links.new
    def node(t,x,y):
        a=tree.nodes.new('ShaderNode'+t)
        a.location=(x,y)
        return a
    mapping=node('Mapping',-1170,-620)
    sec=next(nd for nd in tree.nodes if nd.type=='TEX_COORD')
    link(sec.outputs['Object'],mapping.inputs['Vector'])
    mapping.inputs['Scale'].default_value=(scale,scale,scale)
    mapping.inputs['Rotation'].default_value=(rotation,rotation*.63,rotation*.4)
    offset=next(nd for nd in tree.nodes if nd.type=='VECT_MATH')
    link(offset.outputs[0],mapping.inputs['Location'])
    marks=node('TexImage',-945,-595)
    marks.image=texture
    marks.projection='BOX'
    marks.projection_blend=.28
    link(mapping.outputs[0],marks.inputs[0])
    # Remove DC bias. Matte oxide picks up isolated clean rubs too.
    remap=node('MapRange',-610,-610)
    for i,val in enumerate((.057,.31,-.039*amount,.092*amount),1):
        remap.inputs[i].default_value=val
    link(marks.outputs[0],remap.inputs[0])
    rg=node('Math',-128,472)
    rg.operation='ADD'
    link(bsdf.inputs['Roughness'].links[0].from_socket,rg.inputs[0])
    link(remap.outputs[0],rg.inputs[1])
    link(rg.outputs[0],bsdf.inputs['Roughness'])
    tint=node('MixRGB',-130,177)
    tint.blend_type='MULTIPLY'
    link(bsdf.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
    link(marks.outputs[0],tint.inputs[0])
    tint.inputs[2].default_value=(1-amount*.38,1-amount*.395,1-amount*.415,1)
    link(tint.outputs[0],bsdf.inputs['Base Color'])
    bsdf.location.x+=164
    tree.nodes['Material Output'].location.x+=190


def handling(mat,scan,scale,amount,angle):
    """Hairlines from a slipped tool, riding on top of the stock finish.
    Keep only the bright, sparse scores from the scan and interrupt them
    with the original patchy temper. The wear follows each part."""
    tree=mat.node_tree
    p=tree.nodes['Principled BSDF']
    link=tree.links.new
    def new(typ,name,x,y):
        a=tree.nodes.new('ShaderNode'+typ)
        a.label=name
        a.location=(x,y)
        return a
    uv=new('Mapping','Part coordinates',-1180,-1180)
    uv.inputs['Scale'].default_value=(scale,scale,scale)
    uv.inputs['Rotation'].default_value=((pi*.47+angle,.08,-.7*angle) if mat in (alloy,turn,track) else (angle,.47*angle,-.7*angle))
    link(next(a for a in tree.nodes if a.type=='TEX_COORD').outputs['Object'],uv.inputs[0])
    link(next(a for a in tree.nodes if a.type=='VECT_MATH').outputs[0],uv.inputs['Location'])
    im=new('TexImage','Bench scuffs',-934,-1180)
    im.image=scan
    im.projection='FLAT'
    link(uv.outputs[0],im.inputs[0])
    remap=new('MapRange','Break through the oxide',-590,-985)
    for a,b in enumerate((.205,.365,0.,amount),1):
        remap.inputs[a].default_value=b
    link(im.outputs[0],remap.inputs[0])
    color=new('MixRGB','Score under the cut',80,-120)
    color.blend_type='MULTIPLY'
    color.inputs[2].default_value=(.42,.42,.41,1)
    link(remap.outputs[0],color.inputs[0])
    link(p.inputs['Base Color'].links[0].from_socket,color.inputs[1])
    link(color.outputs[0],p.inputs['Base Color'])
    scar=new('Math','Fractured anodise',80,380)
    scar.operation='MULTIPLY_ADD'
    scar.inputs[1].default_value=.175
    link(remap.outputs[0],scar.inputs[0])
    link(p.inputs['Roughness'].links[0].from_socket,scar.inputs[2])
    link(scar.outputs[0],p.inputs['Roughness'])
    p.location.x=365
    tree.nodes['Material Output'].location.x=678


def finishes():
    global alloy,pale,hard,burnish,steel,chrome,titanium,carbon,black,amber,phos,grease,foil
    global lap,turn,ground,mill,oil,oxide,washer,wipe
    global insulation,sheath
    global jacket,porcelain,lacquer,pewter,blue_steel,rod,case,track,seat_alloy
    lacquer=k.mat('Inspection paint','973F22',.16,.42,noise=255,bump=.000023)
    jacket=braid_finish()
    insulation=k.mat('Fibreglass sheath','A58D68',.12,.52,noise=1100,bump=.000046)
    sheath=k.mat('Potted loom','4B443A',.23,.414,noise=890,bump=.000034)
    porcelain=k.mat('Teflon',shared.PORCELAIN,.14,.4)
    import assets
    scan=bpy.data.images.load(assets.path('acg_metal009','rough'),check_existing=False)
    scan.name='PROBE_ground stock | acg_metal009'
    scan.colorspace_settings.name='Non-Color'
    scan.pack()
    marks=bpy.data.images.load(assets.path('acg_metal007','rough'),check_existing=False)
    marks.name='PROBE_key tracks | acg_metal007'
    marks.colorspace_settings.name='Non-Color'
    marks.pack()
    pewter=grain('Passivated | drawn tube','B6B0A2',.81,.294,scan,(2.9,2.9,3.8),rad(87),.011)
    blue_steel=grain('Drawn | cold temper','87969E',.77,.303,scan,(4.8,4.8,4.2),rad(84),.009)
    rod=grain('Sliding | ground piston','D0D2CF',.88,.225,scan,(5.7,5.7,6.2),rad(87),.005)
    case=grain('Clevis | case-hardened race','827C70',.86,.278,scan,(3.8,3.8,5.7),rad(-7),.011)
    track=grain('Running land | worn anodise','B4B3A8',.855,.301,scan,(1.8,1.8,3.5),0,.014)
    seat_alloy=grain('Retainer | cadmium','ADA284',.76,.35,scan,(3.4,3.4,3.4),rad(3),.011)
    alloy=grain('Forged 2024','ABB0AF',.809,.333,scan,(3.1,3.1,3.7),rad(3),.014)
    pale=k.mat('Silver peen','D9D9D1',.67,.41,noise=175,bump=.000007)
    hard=grain('Gunmetal anodise','869399',.66,.326,scan,(3.8,3.8,3.2),0,.01)
    burnish=grain('Lapped land','D8D7D1',.89,.251,scan,(2.5,2.5,3.8))
    steel=grain('Drawn tubing','BBC2C5',.82,.313,scan,(4,4,3.5),rad(86),.006)
    chrome=grain('Hard chrome','DFE4E8',.878,.202,scan,(4.6,4.6,2.6),rad(89),.005)
    titanium=grain('Stabilised titanium','919087',.79,.34,scan,(4,4,4),rad(-3),.009)
    turn=grain('Barrel | skim cut','858984',.863,.353,scan,(1.91,1.91,2.7),0,.011)
    lap=grain('Barrel | fine cut','C7C5BF',.81,.273,scan,(1.74,1.74,3.9),0,.008)
    mill=grain('Cold worked slot','ABB0AB',.778,.306,scan,(4.4,4.4,5.8),rad(22),.015)
    ground=grain('Centerless ground','C9C9C3',.86,.277,scan,(3,3,3.7),rad(-1.2),.007)
    wipe=grain('Tool witness','A4A498',.84,.46,scan,(4,4,4),rad(-2),.008)
    carbon=k.mat('Carbon black','2F2D2B',.14,.49,noise=750,bump=.000075)
    black=k.mat('Blackened hardware',shared.CARBON,.35,.375)
    amber=k.mat('Amber lacquer',shared.KAPTON,.42,.28)
    phos=grain('Bearing bronze','AD7445',.825,.276,scan,(6.1,6.1,6.6),rad(-2),.006)
    grease=k.mat('Dry film','372F27',.27,.281)
    foil=k.mat('Heat wrap','956347',.75,.39,noise=166,bump=.000034)
    oil=k.mat('Assembly grease','946534',.28,.174,noise=127,bump=.000028)
    oxide=k.mat('Conversion edge','564D44',.54,.48,noise=313,bump=.000033)
    washer=grain('Spring steel','958F82',.84,.326,scan,(4,4,4),rad(12),.005)


    stain=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
    stain.name='PROBE_wipe | acg_surfaceimperfections003'
    stain.colorspace_settings.name='Non-Color'
    stain.pack()
    for mat,scale,angle,amount in [
            (phos,8.27,.46,1.41),(mill,5.21,1.21,1.1),(alloy,3.68,.74,.95),
            (turn,2.44,1.18,1.1),(titanium,5.78,1.3,1.24),
            (ground,3.98,.47,.97),(steel,4.8,-.42,.84),(hard,4.64,-.73,.98),
            (pewter,4.1,.76,1.12),(blue_steel,5.4,-.52,.91),
            (case,6.91,-.48,1.55),(rod,4.1,.26,1.12),(track,2.86,.85,.96),
            (seat_alloy,4.8,.52,1.4),(washer,6.8,.76,1.35),(lap,2.8,-.44,1.1)]:
        rubbed(mat,stain,scale,angle,amount)
    for mat,scale,amount,angle in [
            (alloy,2.04,.56,.11),(turn,2.85,.68,-.33),(track,2.07,.78,.25),
            (case,3.37,.97,-.27),(mill,4.25,.82,.16),
            (rod,2.28,.53,.32),
            (hard,3.8,.7,.27)]:
        handling(mat,marks,scale,amount,angle)


def socket(label,parent,r,z,mat,depth=2.35):
    """Countersunk screw. The hex is an actual machined well with
    bevelled flats, so it carries the sweep of light past the face."""
    n=36 if 4.49<r<7.51 else 24
    key=('socket',r,mat,depth)
    if key not in k.cache:
        contour=[(.73,-depth,False),(.985,-.71,False),(1,-.53,False),
                 (.94,-.1,False),(.905,0,False),(.5,0,True),
                 (.424,-.57,True),(.424,-depth+.25,True)]
        vv=[]; ff=[]; shade=[]; colours=[]
        for radius,h,faceted in contour:
            for j in range(n):
                theta=tau*j/n
                w=cos(pi/6)/cos(theta%(pi/3)-pi/6) if faceted else 1
                vv.append(mm(polar(r*radius*w,theta,h)))
        for i in range(len(contour)-1):
            for j in range(n):
                a=i*n+j; b=i*n+(j+1)%n
                ff.append((a,b,b+n,a+n))
                shade.append(i<3)
                colours.append([2,0,1,0,0,2,3][i])
        ff.extend((tuple(range(len(vv)-n,len(vv))),tuple(reversed(range(n)))))
        me=k._geo(label,vv,ff,mat,False)
        for m in (burnish,hard,black): me.materials.append(m)
        me.polygons.foreach_set('use_smooth',shade+[False,False])
        me.polygons.foreach_set('material_index',colours+[3,2])
        me.set_sharp_from_angle(angle=rad(28))
        k.cache[key]=me
    return k._obj(label,k.cache[key],mm((0,0,z)),(0,0,rng.uniform(0,tau)),parent)


def smear_mask(ob,mat):
    # On the 3D land itself, pick out the five places where the handling
    # tool was braced. Smudges sit under and across the cutter marks.
    # Weights at vertices. No ray queries, decal planes or overlay seam.
    m=ob.data
    attr=m.attributes.new('PROBE_glove','FLOAT','POINT')
    zones=[(-91,-21,20,11,.96),(-88.7,-24,15,14,.72),(-76,-23,22,11,.92),
           (-62,-26,19,9,.85),(-44,-9,16,9,1)]
    val=[]
    for v in m.vertices:
        x,y,z=v.co*1000.
        if x*x+y*y<516*516:
            val.append(0.)
            continue
        a=atan2(y,x)
        val.append(max(g*exp(-((518*(a-rad(c))+.57*(z-d))/w)**2-((z-d)/h)**2)
                       for c,d,w,h,g in zones))
    attr.data.foreach_set('value',val)
    tr=mat.node_tree
    p=tr.nodes['Principled BSDF']
    link=tr.links.new
    a=tr.nodes.new('ShaderNodeAttribute')
    a.location=(10,-860)
    a.attribute_name=attr.name
    w=tr.nodes.new('ShaderNodeMath')
    w.operation='MULTIPLY'
    w.location=(185,-690)
    link(a.outputs['Fac'],w.inputs[0])
    w.inputs[1].default_value=.12
    nr=tr.nodes.new('ShaderNodeMath')
    nr.operation='ADD'
    nr.location=(305,465)
    link(p.inputs['Roughness'].links[0].from_socket,nr.inputs[0])
    link(w.outputs[0],nr.inputs[1])
    link(nr.outputs[0],p.inputs['Roughness'])
    tint=tr.nodes.new('ShaderNodeMixRGB')
    tint.location=(315,-60)
    tint.blend_type='MULTIPLY'
    tint.inputs[2].default_value=(.81,.8,.78,1.)
    link(a.outputs['Fac'],tint.inputs[0])
    link(p.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
    link(tint.outputs[0],p.inputs['Base Color'])
    p.location.x=572
    tr.nodes['Material Output'].location.x=880

def lapped_scars(fixed):
    # Short, broken streaks cut across the turning. Clear the clamp
    # grooves on the back and the running edge of the front flange.
    for j,(az,y,l,d) in enumerate([(-84.6,-13.5,12.6,-8.3),
                                     (-61.7,-26.9,-11.1,2.9),(-97.8,-27.6,-22.7,6.37)]):
        x=518*rad(az)
        for u,mat in enumerate((oxide,burnish,washer)):
            w=(.34,.47,.18)[u]
            v=y+.33*u
            ribbon('Handling | score',fixed,518,320,(x+.51*u,v),
                   (x+l+.27*u,v+d-.33*u),w,mat,.032+.013*u,.17,14)
    # Pairs of intermittent tracks, not knurling. Every partial turn fades
    # into the face on both sides. Keep off z=0 and the sealing surface.
    local=random.Random(41659)
    for i,(az,z,rise,length,num) in enumerate([
        (-49,-17,-2.52,44,5),(-53.6,-32,-4.16,-27,3),(-69.1,-15,-2.8,-42,7),
        (-74.4,-24,1.45,30,6),(-82.7,-21,3.4,19,4),
        (-85.7,-35,-1.9,54,3),(-89.75,-14.9,-3.84,-24,4),
        (-91.6,-24.6,3.63,-61,3),(-98.7,-25,9.11,13,5)]):
        for j in range(num):
            a=518*rad(az)+local.uniform(-6.,5.)
            y=z+local.uniform(-1.02,1.27)
            d=local.uniform(.31,1.05)
            w=local.uniform(.15,.54)
            c=local.uniform(-.63,.36)
            mat=[turn,lap,wipe,burnish,hard][(i+2*j)%5]
            ribbon('Turning | tool chatter',fixed,518,320,(a,y),
                (a+length*d,y+rise*d+c),w,mat,.023+.006*j,c,15)
    # Conversion coating collecting at the roots of the thin raised
    # flanges. Only a partial arc gets the additional dark residue.
    for j,(a,r,z,da) in enumerate([(-96.3,517.66,-31.97,24.1),
                                   (-84.02,517.67,-31.83,21.7),
                                   (-73.2,517.64,-31.91,8.7)]):
        ribbon('Turning | oxide wash',fixed,r,320,(r*rad(a),z),
            (r*rad(a+da),z-.08),.26+.05*j,oxide,.046,.057,42)

def torque_wax(frame,i,az):
    # One brush stroke bridging a countersink to its witness. The root
    # follows the slope of the head and climbs back out onto the band.
    guide=pivot('Countersink | witness axis',frame,ZERO,(0,0,az))
    rr=random.Random(627+i)
    vv=[];ff=[];ii=[]
    prof=[(5.27,-.43,.18),(5.44,-.43,.63),(6.1,-.43,.76),(6.8,-.43,.94),
          (7.12,-.43,1.1),(7.89,-.55,1.17),(8.38,-.88,1.08),(8.67,-.91,1.02),
          (9.13,-.42,.97),(9.57,-.09,1.08),(9.91,.01,.91),
          (10.53,0.,.88),(11.39,0.,.66),(12.72,0.,.72),(13.11,0.,.17)]
    for j,(x,z,w) in enumerate(prof):
        shift=.12*sin(j*.54)+.06*sin(j*1.36)
        for k0,t in enumerate((-1,-.72,-.33,.04,.48,.84,1)):
            y=w*t+shift+rr.uniform(-.035,.035)
            h=z+.043+.307*(1-t*t)**.62*min(1,j*.91,(len(prof)-1-j)*.92)
            h-=.001*(x*sin(az)+y*cos(az))**2 if x>8.7 else 0
            if k0 in (0,6) or j in (0,14):h-=.146
            vv.append(mm((x+rr.uniform(-.07,.07),y,h)))
            if j and k0:
                v=j*7+k0
                ff.append((v-8,v-1,v,v-7))
                ii.append(1 if k0 in (1,6) or j==9 else 0)
    varnish=k.mat('Inspection paint | wiped','8D4126',.27,.45,noise=522,bump=.000034)
    wax=k.mesh('Countersink | torque lacquer',vv,ff,varnish,guide,True)
    wax.data.materials.append(foil)
    wax.data.polygons.foreach_set('material_index',ii)

def crown_bolt(axis,phase,basecoat):
    # A reduced 12-point tension bolt, a radiused flange below the
    # scallops and a milled recess at the end of the head.
    vv=[];ff=[];ii=[];n=24
    for i in range(n):
        a=phase+i*tau/n
        w=3.24 if i%2 else 3.85
        prof=[(4.57,.35),(4.82,.65),(4.82,1.14),(4.49,1.41),
              (w,1.56),(w,3.84-.32*(i%2==0)),(3.10,4.02),(2.21,4.02),
              (1.92,3.77),(1.92,3.39)]
        m=len(prof)
        for r,z in prof:vv.append(mm(polar(r,a,z)))
        for j in range(m-1):
            h=i*m+j;b=((i+1)%n)*m+j
            ff.append((h,b,b+1,h+1))
            ii.append([1,0,1,0,0,1,0,2,2][j])
    ff.extend([tuple(range(len(vv)-m,-1,-m)),tuple(range(m-1,len(vv),m))])
    ob=k.mesh('Belt | twelve point',vv,ff,basecoat,axis)
    ob.data.materials.append(burnish)
    ob.data.materials.append(hard)
    ob.data.polygons.foreach_set('material_index',ii+[0,2])

def belt_button(axis,az,mat):
    # Two milled flats and a floor. A spun rake into the curved wall of
    # the slot keeps both the bright and the dark sides of the drive.
    bush('Belt | button floor',axis,3.95,.38,1.45,hard,.22,16)
    for s in (0,pi):
        vv=[];ff=[];ii=[]
        n=13
        for j,(r,z,w) in enumerate(((3.97,1.26,.47),(4.23,1.55,.47),
                     (4.03,2.21,.48),(3.32,2.55,.68))):
            a=atan2(w,sqrt(r*r-w*w))
            for t in range(n):
                vv.append(mm(polar(r,a+(pi-2*a)*t/(n-1),z)))
                if j:
                    u=(j-1)*n+t; v=(j-1)*n+(t+1)%n
                    ff.append((u,v,v+n,u+n))
                    ii.append((0,0,1)[j-1] if t<n-1 else 2)
        ff.extend((tuple(range(3*n,4*n)),tuple(reversed(range(n)))))
        me=k._geo('Belt | slotted cheek',vv,ff,mat,False)
        me.materials.append(burnish)
        me.materials.append(oxide)
        me.polygons.foreach_set('material_index',ii+[0,2])
        k._obj('Belt | slotted cheek',me,ZERO,(0,0,az+s),axis)

def keeper_strip(parent,a,z):
    """Formed spring strip under the pair of drilled bolt heads.
    Rolled corners, cutaway flanks and a small bowed section in the
    centre. All thicknesses radial to the sleeve."""
    stations=[(-26.19,3.25),(-25.96,4.51),(-24.35,6.29),(-22.75,7.09),
              (-21.56,7.25),(-17,7.25),(-13.71,6.86),(-11.03,5.71),
              (-9.4,5.41),(-7.55,5.35),(-6.99,5.26),(-5.24,5.26),
              (-3.46,5.26),(-2.86,5.26),(2.86,5.26),(3.46,5.26),(5.24,5.26),
              (7.05,5.28),(7.55,5.35),(9.46,5.5),(11.4,5.76),
              (14.11,6.95),(16.69,7.24),(21.54,7.24),(22.74,7.03),
              (24.45,6.16),(26.04,4.41),(26.33,3.54)]
    vv=[];ff=[];ii=[]
    for j,(s,w) in enumerate(stations):
        lift=.81*base.ease((7.51-abs(s))/4.9)
        if j in (0,len(stations)-1):lift=-.26
        profile=[(-w+.21,-.3),(-w,.08),(-w,.54),(-w+.24,.84),
            (-w+.55,.94),(w-.54,.94),(w-.18,.84),(w,.52),(w,.02),(w-.15,-.27)]
        n=len(profile)
        for b,(h,t) in enumerate(profile):
            vv.append(mm(polar(513.9+t+lift,a+s/513.9,z+h)))
            if j:
                p=n*j+b
                q=n*j+(b+1)%n
                ff.append((p-n,p,q,q-n))
                ii.append([2,0,1,1,0,1,1,0,2,2][b])
    ff+=[tuple(range(n)),tuple(reversed(range(len(vv)-n,len(vv))))]
    strap=k.mesh('Belt | splice keeper',vv,ff,wipe,parent,True)
    strap.data.materials.append(burnish)
    strap.data.materials.append(oxide)
    strap.data.polygons.foreach_set('material_index',ii+[2,2])
    strap.data.set_sharp_from_angle(angle=rad(32))

def toe_follower(toggle):
    # A short sprung take-up shoe closes the clearance left after the
    # toggle passes the lip in finish._capture_seat. The 3 mm of free
    # travel is wholly inside the recessed well, behind the crowned tip.
    shoe=pivot('Probe head | lip follower',toggle,(18.15,0,58.0))
    block('Probe head | wear pad',shoe,(0,0,2.85),(2.97,12.86,5.7),washer,.36)
    shoe.rotation_mode='QUATERNION'
    return shoe

def follow_seat(shoe,i,sid,f):
    # Keep the follower's face parallel to the seat even while the head
    # nutates. Both are measured from the common pilot datum in mm.
    shoe.location.z=.058
    shoe.rotation_quaternion=(1,0,0,0)
    if sid=='S6' or (sid=='S5' and f>=base.CAPTURE):
        q=base.DOCK_ROT@base.rz(-30+120*i)
        if sid=='S5':q=base.align(f)@q
        axial=(q@V((0,0,1))).z
        # Seat is 40 mm off the anvil. Allow 30 microns at the face.
        reach=95+(39.97-(q@V((78.15,0,0))).z)/axial
        shoe.location.z=reach*.001
        normal=q.inverted()@V((0,0,-1))
        shoe.rotation_quaternion=V((0,0,1)).rotation_difference(normal)
    shoe.keyframe_insert('location',index=2,frame=f)
    shoe.keyframe_insert('rotation_quaternion',frame=f)


def belt_fixings(fixed):
    # Two splice keepers and four sets of smaller tapped fasteners.
    # All outside the sealing diameter. Axes are radial to the hoop.
    R=513.9;z=-60.7
    for j,(az,gap,kind) in enumerate([(-79,38,'lock'),(-56,71,'slot'),
                   (-106,68,'socket'),(-11,56,'slot'),(96,38,'lock'),(152,66,'socket')]):
        a=rad(az)
        if kind=='lock':
            keeper_strip(fixed,a,z)
            split=pivot('Belt | split',fixed,polar(R,a,z),(0,pi/2,a))
            pts=bezier((1.15,-16.52,3.81),(1.4,-6.23,4.84),
                       (-1.81,9.27,4.86),(-1.6,16.69,3.76),60)
            lockwire(split,pts,.765,8.02,steel,.7)
        for m in (-1,1):
            theta=a+m*gap/(R*2.)
            delta=.85 if kind=='lock' else 0
            axis=pivot('Belt | seat',fixed,polar(R+delta,theta,z),(0,pi/2,theta))
            phase=(j*1.14+.72*m+.37)%pi
            bush('Belt | thrust washer',axis,5.7,-.28,.62,washer if m==1 else hard,.24,24,2.91)
            if kind=='lock':
                crown_bolt(axis,phase,steel if m==1 else seat_alloy)
            elif kind=='slot':
                belt_button(axis,phase,titanium if m==-1 else alloy)
            else:
                socket('Belt | inside drive',axis,4.68,1.52,hard,1.8)
            if j in [0,1,2]:
                arc('Belt | witness on washer',axis,5.23,.6,phase,.57,.126,
                    oxide if m>0 else burnish,9)


def flight_screw(frame,i):
    """Flush flight fastener on the drilled belt. The Allen broach
    leaves a slightly conical bottom and six short lead-in flats."""
    mat=(seat_alloy if i==0 else (steel if i%5 else titanium))
    n=48 if i in (0,1,2,3,4,17) else 18
    key='flight',mat,n
    if key not in k.cache:
        # Turned stock, shoulder, spot face, hex entry and broach.
        vv=[];ff=[];ii=[];ss=[]
        rings=[(6.8,-3.225,0),(8.13,-1.24,0),(8.52,-.92,0),
               (8.52,-.725,0),(8.23,-.42,0),(7.81,-.265,0),
               (7.52,-.25,0),(7.37,-.286,0),(7.2,-.25,0),(4.57,-.25,0),
               (4.26,-.30,1),(3.76,-.73,1),(3.744,-2.47,1),
               (3.53,-2.56,1),(3.00,-2.65,0),(2.82,-2.70,0)]
        slots=[2,2,2,0,1,1,2,1,0,1,2,3,2,3,4]
        for l,(r,z,hexagon) in enumerate(rings):
            for j in range(n):
                a=tau*j/n
                c=cos(pi/6)/cos(a%(pi/3)-pi/6) if hexagon else 1
                vv.append(mm(polar(r*c,a,z)))
                if l:
                    u=(l-1)*n+j
                    b=(l-1)*n+(j+1)%n
                    ff.append((u,b,b+n,u+n))
                    ii.append(slots[l-1])
                    ss.append(l<10)
        vv.append(mm((0,0,-2.899)))
        for j in range(n):
            a=(len(rings)-1)*n
            ff.append((a+j,a+(j+1)%n,len(vv)-1))
            ii.append(4)
            ss.append(True)
        ff.append(tuple(reversed(range(n))))
        ii.append(2)
        ss.append(False)
        me=k._geo('Countersink | spun head',vv,ff,mat,False)
        for mt in (burnish,hard,black,carbon): me.materials.append(mt)
        me.polygons.foreach_set('material_index',ii)
        me.polygons.foreach_set('use_smooth',ss)
        me.set_sharp_from_angle(angle=rad(28))
        k.cache[key]=me
    bolt=k._obj('Countersink | flight screw',k.cache[key],(0,0,-.00018),(0,0,rng.uniform(0,tau)),frame)
    if i in (1,4,8,12,16):
        torque_wax(frame,i,(2.45+.84*(i-1))%tau)
    if i in (0,1,2,3,4):
        arc('Countersink | burr',bolt,6.79,-.252,.8+.51*i,.73+.4*i,
            .125 if i%2 else .17,turn if i%2 else burnish,16)
        arc('Countersink | fretting',bolt,7.36,-.267,.44+.52*i,.85+.38*i,
            .157,oxide,14)
    # Small traces of the key on the entry flats. Only a few of the
    # fasteners were pulled and re-set. The arcs break off abruptly.
    if i%7 in (0,3):
        start=(i*1.7)%tau
        for j in range(2):
            arc('Countersink | key rub',bolt,5.26+.25*j,-.255,
                 start+j*.09,.5-j*.21,.086,titanium if j else wipe,12)


def perforated_belt(fixed):
    """Roll-formed retaining strap with real radial counterbores. Strand a
    cylindrical patch between consecutive drill sites, leaving the dark
    bedding course continuous behind it. Insert a sunk Allen screw."""
    R=513.9
    cz=-60.7
    span=12.1
    vv=[]; ff=[]; colour=[]
    def point(theta,x,y,h=0):
        vv.append(mm(polar(R+h,theta+x/R,cz+y)))
        return len(vv)-1
    def join(A,B,slot,loop=True):
        for i in range(0 if loop else 1,len(A)):
            ff.append((A[i-1],A[i],B[i],B[i-1]))
            colour.append(slot)
    def bore(theta):
        rings=[]
        for r,h in ((9.82,0),(9.45,-.12),(8.25,-1.37),(8.25,-3)):
            rings.append([point(theta,r*cos(a),r*sin(a),h) for a in angles])
        square=[point(theta,span*cos(a)/max(abs(cos(a)),abs(sin(a))),
                            span*sin(a)/max(abs(cos(a)),abs(sin(a)))) for a in angles]
        join(square,rings[0],0)
        for j in range(3): join(rings[j],rings[j+1],(1,2,3)[j])
        return square
    angles=[tau*i/40 for i in range(40)]
    stations=[rad(-90+60*i)+u/R for i in range(N_COUNTERSUNKS//3)
              for u in (-25,19,184)]
    for i,theta in enumerate(stations):
        # Threaded bosses at two stations were fitted twice. A feathered
        # tool sweep catches only part of the outer countersink. Unwrap the
        # arc on the cylinder so the ends don't hover above the seat.
        if i in (0,1,2,4):
            first=[-.58,1.77,2.76,0,1.36][i]
            for k0 in range(3):
                pts=[]; faces=[]
                for u in range(20):
                    t=u/19
                    a=first+.23*k0+(1.54-.26*k0)*t
                    w=(.171+.081*cos(k0*.8))*(.09+.96*sin(pi*t)**.38)
                    for side in (1,-1):
                        r=10.15+k0*.493+.064*cos(5*a)+w*side
                        pts.append(mm(polar(R+.027,theta+r*cos(a)/R,cz+r*sin(a))))
                    if u:
                        m=2*u
                        faces.append((m-2,m,m+1,m-1))
                k.mesh('Countersink | socket track',pts,faces,
                      (oxide,burnish,turn)[k0],fixed,True)
        frame=pivot('Countersink | axis %02d'%(i+1),fixed,polar(R,theta,cz),(0,pi/2,theta))
        flight_screw(frame,i)
    squares=[bore(theta) for theta in stations]
    for i,a0 in enumerate(stations):
        a1=stations[i+1] if i+1<len(stations) else stations[0]+tau
        edge=[squares[i][u] for u in range(-5,6)]
        left=[squares[(i+1)%len(squares)][u] for u in range(25,14,-1)]
        count=1+int(((a1-a0)*R-2*span)/10)
        for j in range(1,count+1):
            aa=a0+span/R+(a1-a0-2*span/R)*j/count
            edge2=left if j==count else [point(aa,0,span*sin(angles[u])/cos(angles[u])) for u in range(-5,6)]
            join(edge2,edge,0,False)
            edge=edge2
    me=k._geo('Belt | drilled',vv,ff,turn,True)
    for m in (burnish,steel,black): me.materials.append(m)
    me.polygons.foreach_set('material_index',colour)
    me.set_sharp_from_angle(angle=rad(20))
    k._obj('Docking collar | socket belt',me,ZERO,ZERO,fixed)
    # Radiused roll returns sit under each edge of the perforated skin.
    for z in (cz-span,cz+span):
        lathe('Belt return',fixed,[(510,z-1.24),(513,z-1.24),(513.78,z-.81),
            (513.97,z-.3),(513.97,z+.28),(513.7,z+.71),(511,z+1.0),(510,z+1)],lap,256)

def grooves(profile,r,zs):
    for j,z in enumerate(zs):
        # Shallow vee with one wall a little brighter than the other.
        w=.14 if j%3 else .25
        skim=track if r==518 and -31<z<-10 else alloy if r==518 else hard
        profile.extend(((r,z-w,lap),(r-.078,z,turn),(r,z+w,skim)))
    return profile

def collar(fixed):
    # At the heat shield (z=-98) the forecone radius is 515 mm.
    lathe('Docking tunnel | shoulder',fixed,[
        (478,-383),(486,-372),(486,-213),(504,-161),(516,-117),
        (516,-99),(513,-97),(430,-97),(406,-116),(406,-363),
        (375,-363),(375,-383)],hard,128)
    p=[(513,-104),(517,-98,oxide),(518,-96),(518,-93.1),(517,-92,foil),
       (516.5,-91,foil),(516.5,-85.2),(518,-84),(518,-82),
       (517.75,-81.3),(516.5,-80.25),(511,-78.6,oxide),(510.5,-77.9,hard),
       (510.5,-46.5,oxide),(513.6,-45.8,oxide),(514,-45.4),
       (514,-44.45),(516.75,-42.85,burnish),(517.75,-41.7,burnish),
       (518,-40.9)]
    grooves(p,518,BARREL_GROOVES[0])
    p.extend([(518,-32.8,burnish),(517.65,-32.25,oxide),(517.65,-31.72),(518,-31.15,track)])
    grooves(p,518,BARREL_GROOVES[1])
    # The final 0.85 mm of break at the edge frames the seam. Nothing
    # proud of the land, including anti-extrusion rings or their seats.
    p.extend([(518,-9.25,lap),(517.72,-8.45,lap),(517.1,-7.85,burnish),
       (517.1,-3.5,burnish),(516.8,-2.32,burnish),(515,-.46,hard),
       (513.9,0,lap),(497,0),(496,-.9),(496,-3),(472,-3),(472,-.9),
       (471,0,lap),(458,0),(457.2,-.8),(457.2,-3.6),(440,-3.6),
       (440,-.8),(439.2,0,lap),(427,0),(425,-1),(408,-3),(406,-6),
       (406,-93),(410,-104)])
    outer=lathe('Docking collar | active',fixed,p,alloy,320)
    smear_mask(outer,track)
    lathe('Docking collar | inner bevel',fixed,[
        (406.1,-29),(406.1,-8),(404,-8),(403.4,-11),(403.4,-28)],steel,160)
    perforated_belt(fixed)
    lapped_scars(fixed)
    belt_fixings(fixed)
    for i in range(N_FACE_STUDS):
        a=(i+.5)*tau/N_FACE_STUDS
        axis=pivot('Ring fastener | seat',fixed,polar(484,a,0))
        bush('Ring fastener | bedding',axis,11.62,-3.26,-1.18,hard,.47,22,9)
        socket('Ring fastener | flush',axis,10.73,-.18,titanium,3.34)
    # Two face seals and three radial packing courses at the shoulders.
    for z,r,w in PACKING:
        mat=carbon
        if z<-10:
            bush('Tunnel seal',fixed,r+1.38,z-w/2,z+w/2,mat,.55,160,r-1)
        else:
            lathe('Tunnel seal',fixed,[(r+3,z),(r+2.6,z+w-.48),
                  (r+2,z+w),(r-2,z+w),(r-2.6,z+w-.5),(r-3,z)],mat,192)


def hatch(fixed):
    bush('Forward hatch',fixed,409,-392,-365,titanium,3,96)
    bush('Recess',fixed,376,-366,-362,black,1,96)
    bush('Hatch cap',fixed,358,-363,-358,hard,.9,96)
    bush('Hatch sill',fixed,365,-362,-347,steel,1,96,358)
    bush('Guide socket',fixed,88,-360,-193,titanium,2,72,68.5)
    bush('Socket wiper',fixed,83,-195,-189,carbon,1,72,68.4)

def locking_pad(lever):
    """Slightly convex wear shoe on the outboard face of each pawl.
    The active stroke ends just short of the nominal passive bore at
    z=+11.5, clear of the face both before and during pull-in."""
    key='lock pad'
    if key not in k.cache:
        ff=[]
        crown=base.R_BORE*1000-380-.067
        vv=[]
        ys=[-9,-7,-4,-1.5,0,1.5,4,7,9]
        profile=[(-1.7,58),(-.51,58),(-.14,58.36),(0,58.75),(0,62.2),
                 (-.2,62.62),(-.57,63),(-1.7,63)]
        m=len(profile)
        for j,y in enumerate(ys):
            for x,z in profile:
                vv.append(mm((crown-.018*abs(y)-.0085*y*y+x,y,z)))
            if j:
                a=(j-1)*m
                for u in range(m):
                    b=a+u;c=a+(u+1)%m
                    ff.append((b,b+m,c+m,c))
        ff.extend((tuple(range(m)),tuple(reversed(range(len(vv)-m,len(vv))))))
        me=k._geo('Docking latch | face',vv,ff,burnish,True)
        me.set_sharp_from_angle(angle=rad(31))
        k.cache[key]=me
    return k._obj('Docking latch | shoe',k.cache[key],ZERO,ZERO,lever)


def locks(fixed):
    parts=[]
    for i in range(N_LOCKS):
        a=(i+.5)*tau/N_LOCKS
        frame=pivot('Latch seat',fixed,polar(380,a,-49),(0,0,a))
        block('Docking latch | body',frame,(7,0,-69),(43,54,103),hard,4)
        for s in (-1,1):
            block('Docking latch | ear',frame,(3,s*23,-15),(36,9,56),alloy,2)
        bush('Latch pivot',frame,9.4,-32,32,burnish,.7,24,0,ZERO,YPLUS)
        lever=pivot('Docking latch | trip',frame)
        bush('Docking latch | roller',lever,14,-14,14,titanium,1,18,9.7,ZERO,YPLUS)
        plate('Docking latch | pawl',lever,[(-9,10),(-10,60),(-4,68),(21,68),
              (25.3,64),(25.3,57),(9,54),(9,10)],0,27,steel,1.5)
        locking_pad(lever)
        parts.append(lever)
    return parts

def bezier(a,b,c,d,n=12):
    return [tuple((1-t)**3*x+3*t*(1-t)**2*y+3*t*t*(1-t)*z+t**3*w
                  for x,y,z,w in zip(a,b,c,d)) for t in (i/n for i in range(n+1))]


def braid_finish():
    """Interlaced strands, same pitch through bends. UVs run along
    opposite helical directions. Successive crossings alternate height."""
    mat=k.mat('Woven shield','887D69',.72,.41)
    tr=mat.node_tree
    link=tr.links.new
    p=tr.nodes['Principled BSDF']
    def node(name,x,y):
        nd=tr.nodes.new('ShaderNode'+name)
        nd.location=(x,y)
        return nd
    def op(name,u,v,x,y):
        nd=node('Math',x,y)
        nd.operation=name
        link(u,nd.inputs[0])
        if isinstance(v,float): nd.inputs[1].default_value=v
        elif v is not None: link(v,nd.inputs[1])
        return nd.outputs[0]
    split=node('SeparateXYZ',-1750,220)
    link(node('TexCoord',-1960,250).outputs['UV'],split.inputs[0])
    a=op('MULTIPLY',split.outputs[0],tau,-1520,470)
    b=op('MULTIPLY',split.outputs[1],tau,-1520,-140)
    s=op('ADD',split.outputs[0],split.outputs[1],-1520,165)
    a=op('COSINE',a,None,-1090,480)
    b=op('COSINE',b,None,-1090,-155)
    phase=op('MULTIPLY',s,pi,-1320,165)
    phase=op('COSINE',phase,None,-1110,165)
    height=op('MULTIPLY',phase,.72,-925,165)
    u=op('ADD',a,height,-720,355)
    v=op('SUBTRACT',b,height,-720,-90)
    peak=op('MAXIMUM',u,v,-535,180)
    col=node('MapRange',-330,420)
    link(peak,col.inputs[0])
    for j,t in enumerate((-.85,1.72,0.,1.),1):col.inputs[j].default_value=t
    shade=node('MixRGB',-120,230)
    shade.inputs[1].default_value=shared._rgba('372D21')
    shade.inputs[2].default_value=shared._rgba('C0B49D')
    link(col.outputs[0],shade.inputs[0])
    link(shade.outputs[0],p.inputs['Base Color'])
    relief=node('Bump',-270,-110)
    relief.inputs['Distance'].default_value=.000088
    relief.inputs['Strength'].default_value=.77
    link(peak,relief.inputs['Height'])
    link(relief.outputs[0],p.inputs['Normal'])
    p.location.x=120
    tr.nodes['Material Output'].location.x+=180
    return mat


def braided_lead(parent,path,index):
    n=16
    turns=7
    vv=[]; ff=[]; uv=[]; weight=[]
    tangent=None
    d=0
    side=V((0,1,0))
    for j,pt in enumerate(path):
        prev=path[max(j-1,0)]; after=path[min(j+1,len(path)-1)]
        t=(V(after)-V(prev)).normalized()
        if tangent:
            side=tangent.rotation_difference(t)@side
            d+=(V(pt)-V(prev)).length
        tangent=t
        up=t.cross(side)
        def pair(a,l):
            return (a*turns/n+l*.43,a*turns/n-l*.43)
        for i in range(n):
            theta=tau*i/n
            vv.append(mm(V(pt)+2.55*(side*cos(theta)+up*sin(theta))))
            # Lock both potted ends and leave the clip completely rigid.
            weight.append(sin(pi*(j-10)/26)**2 if 10<j<36 else 0.)
            if j:
                a=(j-1)*n+i; b=(j-1)*n+(i+1)%n
                ff.append((a,b,b+n,a+n))
                uv.extend([pair(i,last),pair(i+1,last),pair(i+1,d),pair(i,d)])
        last=d
    # The skin terminates inside each boot.
    ff.extend([tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))])
    uv.extend([(0.,0.)]*2*n)
    ob=k.mesh('Sense lead | insulated flex',vv,ff,jacket,parent,True)
    layer=ob.data.uv_layers.new(name='PROBE_braid')
    layer.uv.foreach_set('vector',[c for p in uv for c in p])
    ob.shape_key_add(name='PROBE_rest')
    bend=ob.shape_key_add(name='PROBE_inertia')
    ob.data.shape_keys.name='PROBE_flex %d'%(index+1)
    bend.slider_min=-1.
    for p,w in zip(bend.data,weight):
        p.co+=w*mm((-1.32,-1.47+.28*index,.71))
    return ob.data.shape_keys


def flex_keys(sid,index,keys):
    # The longest free arc gives by just under 2 mm under the impulse.
    keys.animation_data_clear()
    value=keys.key_blocks['PROBE_inertia']
    times=(START_KEY,END_KEY)
    if sid=='S5':
        times=(START_KEY,*range(base.CAPTURE,base.CAPTURE+38),END_KEY)
    for f in times:
        dt=(f-base.CAPTURE)/base.FPS
        value.value=exp(-dt*3.75)*sin((30.+index*2.)*dt) if f>base.CAPTURE and f<base.CAPTURE+37 and sid=='S5' else 0.
        value.keyframe_insert('value',frame=f)
    base.linear(keys)


def service_loop(carriage,i):
    # The tee and its saddle ride on the same carriage. There is a little
    # extra length between ferrule and clip so the insulation doesn't pull
    # at the elbow. A short return runs into the shaft through a boot.
    a=rad((47.7,48.8,49.2)[i])
    anchor=pivot('Sense lead | saddle %d'%(i+1),carriage,ZERO,(0,0,a))
    port=pivot('Sense lead | outlet',anchor,(75,0,176),XPLUS)
    bush('Sense lead | potting',port,11.7,-1.6,2.55,carbon,.8,28,6.5)
    faced_nut('Sense lead | lug',port,10.35,2.4,7.52,6.4,mill,.13*i)
    lathe('Sense lead | ferrule',port,[(0,7.3),(8.76,7.3),(8.76,10.25),
           (7.36,11.02),(6.77,11.3),(6.77,14.78),(5.82,15.41,phos),
           (5.82,16.56),(4.33,17),(0,17)],steel,32)
    bush('Sense lead | sleeve',port,4.38,16.82,21.68,carbon,.55,24)
    r=(108.5,112,109.3)[i]
    q=(-7,1.8,3.4)[i]
    p0=(94,0,176); p1=(r,q,197); p2=(54,0,259); p3=(47,0,291)
    path=bezier(p0,(105.3,.24,176),(r,q,184),p1)
    path+=bezier(p1,(r,q,221),(54,.1,225),p2,24)[1:]
    path+=bezier(p2,(54,0,279),(58,0,291),p3,16)[1:]
    keys=braided_lead(anchor,path,i)
    tie_wrap(anchor,path,i)
    # The insulated sleeve ends just before the first bend.
    line('Sense lead | sleeve lap',anchor,path[3:10],2.91,foil)
    line('Sense lead | lacing',anchor,path[9:11],3.06,porcelain)
    port2=pivot('Sense lead | return',anchor,(44.5,0,291),XPLUS)
    bush('Sense lead | return seal',port2,7.5,-1,1.3,hard,.41,28)
    bush('Sense lead | boot',port2,5.1,.86,5.85,black,.62,24)
    # Clip strap, bedding and a bent mounting tab with a pan head stud.
    bracket=pivot('Sense lead | clip anchor',anchor,(54,0,260))
    bush('Sense lead | cushion',bracket,4.12,-3.9,3.9,carbon,.43,24,2.4)
    sector('Sense lead | P clip',bracket,[(3.95,-3.55),(4.95,-3.55),
            (4.95,3.55),(3.95,3.55)],rad(-236),rad(60),26,burnish)
    block('Sense lead | clip foot',bracket,(-5.9,7.5,0),(2.2,15.9,7.1),alloy,.57)
    block('Sense lead | clip return',bracket,(-.9,4.5,0),(8.4,1.1,7.1),steel,.42)
    bush('Sense lead | stud',bracket,2.6,-5.1,-3.2,titanium,.55,18,0,(0,11.28,0),XPLUS)
    button=pivot('Sense lead | washer axis',bracket,(0,11.28,0),XPLUS)
    bush('Sense lead | eyelet',button,3.21,-4.6,-3.38,hard,.18,20,2.4)
    socket('Sense lead | cap drive',button,2.42,-2.29,washer,1.56)
    block('Sense lead | mounting pad',bracket,(-8,8.0,0),(5.18,16,10),hard,.81)
    return keys


def guide_trim(moving):
    # Two-piece clamp on the gland, bevelled screw lands and exposed wiper.
    lathe('Gland nut | retaining tongue',moving,[(56.7,208.7),(57.9,209.8),
           (57.9,211.4),(56.85,212.5),(55.6,212.5),(55.6,208.7)],steel,96)
    lathe('Gland wiper | grease line',moving,[(45,223.8),(46.5,223.8),
           (46.5,224.35),(45.2,224.85),(44.95,224.86)],grease,96)
    # Anti-rotation collar that carries the three P clamps.
    lathe('Shaft | harness ring',moving,[(44.8,253.7),(46.8,253.7),
          (48.1,254.5),(48.1,265.2),(47.7,265.8),(45,265.8)],hard,88)
    lathe('Shaft | band',moving,[(48.06,255.5),(48.63,255.7),
          (48.63,263.9),(48.06,264.3)],ground,88)
    for i in range(N_ARMS):
        theta=rad(-90)+tau*i/N_ARMS
        a=theta+rad(83.7)
        axis=pivot('Gland nut | wrench hole',moving,polar(56,a,216.3),(0,pi/2,a))
        bush('Gland nut | socket',axis,3.8,-1,.79,titanium,.38,20,2.3)
        bush('Gland nut | socket dark',axis,2.4,.08,.28,black,.08,20)
        # End of a small key in the spider recess.
        key=pivot('Guide tube | milled seat',moving,polar(75.45,a,175),(0,0,a))
        plate('Guide tube | key',key,[(-2.2,-15),(1,-15),(3.9,-12),(3.9,11),
              (2.6,13),(-2.2,13)],0,11.5,washer,1)
        for s in (-1,1):
            bush('Guide tube | head',key,2.9,3,5.25,burnish,.52,18,0,(0,0,s*8),XPLUS)

def core(fixed,moving):
    middle=pivot('Guide tube | relay',fixed)
    bush('Guide tube | sliding',middle,68,-209,-24,steel,1.1,80,61.3)
    bush('Guide tube | gland',middle,74,-36,-19,hard,1.6,80,61.3)
    bush('Guide tube | packing',middle,66,-21,-16,carbon,.9,80,61.13)
    bush('Shaft | jacket',moving,61,-46,171,steel,1.2,80,45.1)
    bush('Shaft | exposed',moving,45,-42,561,rod,1.6,96)
    p=[(60.95,139),(63,139),(67,140.5),(72,146),(75.35,151.5),
       (76,153,burnish),(76,154.9),(75.2,155.5),(75.2,157),(76,157.6)]
    grooves(p,76,HUB_GROOVES)
    p.extend([(76,196.2),(75.65,197,steel),(75.65,198.65),
         (74.95,200.6),(74,201.8),(72,202.75),(59.1,206),
         (57,208),(57,211),(48,211),(48,162),(61,162)])
    lathe('Guide tube | spider',moving,p,hard,96)
    bush('Gland nut',moving,56,208,221,alloy,1,72,45)
    bush('Gland wiper',moving,50.4,218,224,black,.86,72,45)
    bush('Head boss',moving,56,477,550,hard,2,72,45)
    guide_trim(moving)
    barrel_bed(moving)
    a,z,l,d,w=SHAFT_SCUFF
    scuff(moving,45,96,rad(a),z,l,d,w)
    return middle


def sector(label,parent,prof,start,stop,n,mat):
    """Annular housing broken by machined slots. End walls are real
    geometry so they cast onto the receding inner drum."""
    key=('arc',tuple(prof),round(stop-start,8),n,mat)
    if key not in k.cache:
        vv=[]; ff=[]; ii=[]; mats=[mat]
        w=n+1
        for i,(r,z,*f) in enumerate(prof):
            if f and f[0] not in mats: mats.append(f[0])
            vv.extend(mm(polar(r,j*(stop-start)/n,z)) for j in range(w))
            a=i*w; b=((i+1)%len(prof))*w
            ff.extend((a+j,a+j+1,b+j+1,b+j) for j in range(n))
            ii.extend([mats.index(f[0]) if f else 0]*n)
        ff.append(tuple(j*w for j in range(len(prof))))
        ff.append(tuple(j*w+n for j in reversed(range(len(prof)))))
        me=k._geo(label,vv,ff,mat,True)
        for m in mats[1:]:me.materials.append(m)
        me.polygons.foreach_set('material_index',ii+[0,0])
        me.set_sharp_from_angle(angle=rad(26))
        k.cache[key]=me
    return k._obj(label,k.cache[key],ZERO,(0,0,start),parent)


def retaining_cover(moving,a,i):
    # Recessed bridge behind each adjoining pair of catches. A dished
    # seat for a drive, two small fasteners. The black step behind the
    # pressings exposes a short return at each end.
    prof=[(60.8,579.8),(62.6,579.8),(63.24,580.4),(63.38,582.0),
          (63.38,611.2),(63.19,612.26),(62.5,612.88),(60.8,612.88)]
    sector('Probe head | lock cover',moving,prof,a-rad(39.38),a+rad(39.38),32,hard)
    for da in (-30,30):
        angle=a+rad(da)
        frame=pivot('Probe head | cover boss',moving,polar(62.9,angle,595.7),(0,pi/2,angle))
        bush('Probe head | bush',frame,5.8,-.7,1.1,titanium,.43,22,3.72)
        socket('Probe head | keeper',frame,4.3,1.93,steel,1.25)
    # Flush faced manual drive socket, slightly staggered between sectors.
    if i!=1:
        b=a+rad(-6 if i==2 else 7)
        cap=pivot('Probe head | shaft retainer',moving,polar(62.9,b,595.2),(0,pi/2,b))
        lathe('Probe head | drive bevel',cap,[(8.54,-1.8),(10.92,-1.8),
                (10.92,.68),(10.1,1.78,steel),(9.3,2.19),(7.25,2.19),
                (6.83,1.65),(6.83,.15)],titanium,36)
        socket('Probe head | lock',cap,6.58,1.48,hard,1.26)
        arc('Probe head | indicator',cap,8.47,2.17,-.3+i,.41,.3,burnish,8)


def cheek_pivot(joint,s):
    # Material is removed behind the central eye. The exposed ear wraps
    # the bearing and widens to meet the heavy root.
    outline=[(-28,-22),(-21,-22),(-15,-19),(-6,-16.6)]
    outline.extend((16.6*cos(-pi/2+pi*j/20),16.6*sin(-pi/2+pi*j/20))
                   for j in range(21))
    outline.extend([(-6,16.65),(-17,20),(-26,20),(-29,17)])
    plate('Head boss | cheek',joint,outline,s*16.5,9.6,alloy,1.15)
    hub=pivot('Head boss | bearing face',joint,ZERO,(-s*pi/2,0,0))
    lathe('Head boss | insert',hub,[(12,20.9),(12,22),(11.25,22.9),(9.25,22.9),
          (9.25,20.9)],washer,32)
    bush('Head boss | snap ring',hub,9.9,22.9,24.35,hard,.3,30,7.5)
    socket('Head boss | screw',hub,7.49,25.47,ground,1.63)

def head(moving):
    lathe('Probe head | housing',moving,[(0,529),(51,529),(58,532),
        (66,546),(68,552),(68,561),(63,565),(62,567),(49,567),
        (49,642),(0,642)],hard,96)
    lathe('Probe head | collar',moving,[(64,549),(67.38,549),
       (68.7,550.24),(68.7,553.0),(68.1,553.7,grease),(68.1,555),
       (68.66,555.58),(68.66,559.35),(67.8,560.78),(64,560.78)],burnish,96)
    lathe('Head boss | aft bezel',moving,[(45,470.6),(50.23,470.6),
       (53.54,474.55),(53.54,476,steel),(56.45,477),(56.45,480),
       (54.65,481),(45,481)],titanium,80)
    # Deliberate bright rim at end of the dark pilot. The apex is the
    # factory contact point; no label, screw or flange goes beyond it.
    lathe('Probe head | crowned pilot',moving,[(0,639),(51,639),(55,641),
         (56,642,burnish),(56,645,pale),(55.3,646,burnish),(53.9,648),
         (31.1,671,ground),(29.6,672.1,pale),(29.35,675.15,pale),(27.6,676.45,pale),
         (24.3,678,burnish),(22.7,679),(16,679.49),(8,679.87),(0,PILOT)],titanium,112)
    catches=[]
    step=tau/N_ARMS
    cheek=[(48,566),(61,566),(64,569),(64,574),(63,575),
           (63,576),(61,578,carbon),(61,613.56),(63,615),(64,616),
           (64,618,phos),(64,619.6,lap),(67,623),
           (67,626,carbon),(67,631,steel),(66,635),(64,637),(56,639),(48,639)]
    for i in range(N_ARMS):
        a=rad(-30)+step*i
        sector('Probe head | jaw housing',moving,cheek,a+rad(13.25),
               a+step-rad(13.25),32,hard)
        retaining_cover(moving,a+step*.5,i)
        foot=pivot('Probe head | catch root',moving,polar(55,a,585),(0,0,a))
        for side in (-1,1):
            plate('Latch guide',foot,[(-7,-16),(10,-16),(14,-4),
                (11,21),(6,27),(-8,27)],side*11.6,6.6,mill,1)
        bush('Trigger pin',foot,4.4,-17,17,chrome,.5,20,0,(5,0,0),YPLUS)
        lever=pivot('Probe head | toggle',foot,(5,0,0))
        bush('Probe head | trigger',lever,8,-7.8,7.8,titanium,.4,24,4.63,ZERO,YPLUS)
        plate('Probe head | catch',lever,[(-4.5,5),(6.2,5),(10.25,54),
              (19.9,58),(19.9,64),(9,73),(5,71),(3.85,52),(-2,27)],0,15,ground,.86)
        catches.append(lever)
    return catches


def support(fixed,foot):
    basepoint=pivot('Recess | anchor',fixed,foot)
    for s in (-1,1):
        plate('Socket lug',basepoint,[(-19,-25),(-14,5),(-9,12),(0,15),(9,12),(14,5),(19,-25)],s*19,8,alloy,1.8)
    bush('Pivot | heel',basepoint,9,-27,27,steel,.7,20,0,ZERO,YPLUS)

def sleeve_gland(body,mid,kind,d):
    """Turned shoulders and pair of stepped wipers on each ram.
    First outside diameter 58 / 64. Second 48 / 54. Preserve the
    final 2 mm of clearance to the quick-release ferrule at lock."""
    # The wiper is proud by 3 mm. A polished lip runs next to the rod.
    first=[(21.2,166),(27.2,166),(28.52,166.52),(29,167.41),
           (29,169.1,steel),(28.56,169.53),(28.56,170.65),
           (29,171.09),(29,181.95,burnish),(28.8,182.89,burnish),
           (27.78,184.32),(26.67,185,hard),(23.73,185),(23.73,183.24),
           (21.2,183.24)]
    seal=[(21.12,183),(24.21,183),(24.21,184.75),
          (23.58,186.54),(22.19,187.88,grease),(21.37,188,grease),
          (21.13,187.47)]
    for label,profile,mat in [('collar',first,alloy),('packing',seal,carbon)]:
        lathe(kind+' | '+label,body,[(r+d,z,*f) for r,z,*f in profile],mat,32)
    lathe(kind+' | ferrule',mid,[(15.80,-13),(22.3+d,-13),
           (23.32+d,-12.76),(24+d,-11.91),(24+d,-10.8,hard),
           (23.73+d,-10.51,hard),(23.73+d,-9.8),(24+d,-9.53),
           (24+d,-2.72,burnish),(23.93+d,-2.1,burnish),
           (22.2+d,-.28),(21.59+d,0,ground),
           (19.86,0),(19.86,-2),(15.8,-2)],alloy,44)
    lathe(kind+' | packing',mid,[(15.65,-2.15),(20.16,-2.15),
           (20.16,.34),(19.73,1.12),(18.55,1.94,washer),
           (16.74,2.56,grease),(16.28,3,grease),(15.66,3)],carbon,44)


def piston(fixed,foot,kind):
    shock=(kind=='Damper')
    support(fixed,foot)
    body=pivot(kind+' | heel pin',fixed,foot)
    mid=pivot(kind+' | slide',body)
    end=pivot(kind+' | rod end',body)
    d=3 if shock else 0
    bush(kind+' | heel',body,16,-14,14,titanium,.9,24,9.22,ZERO,YPLUS)
    bush(kind+' | barrel',body,26+d,22,175,hard if shock else titanium,2,28,21.2+d)
    lathe(kind+' | foot',body,[(0,10),(12,10),(12,17),(14,19),(20+d,21),(25+d,21.85),(25+d,25),(0,25)],titanium,40)
    bush(kind+' | intermediate',mid,21+d,-176,-6,steel,1.4,36,15.8)
    sleeve_gland(body,mid,kind,d)
    stop = 40 if shock else 63
    piston_track(end,stop,shock)
    pin_trims(end,shock)
    return (body,mid,end)

def damper(fixed,carriage):
    rig=piston(fixed,SHOCK_FOOT,'Damper')
    ball=pivot('Damper | axle',carriage,GUIDE_EYE)
    for s in (-1,1):
        plate('Damper | link',ball,[(-39,-24),(-39,23),(6,14),(15,5),
             (14,-8),(3,-16)],s*17.5,7,alloy,1.6)
    bush('Damper | pivot',ball,8.1,-24,24,burnish,.8,28,0,ZERO,YPLUS)
    for s in (-1,1): lock_end(ball,s)
    end=rig[2]
    bush('Damper | swivel',end,18,-13,13,titanium,1,36,8.2,ZERO,YPLUS)
    bush('Damper | stem',end,13,-35,-11,alloy,1,32)
    return rig

def ear(arm,s):
    """Forged cheek with 32 mm stepped bore. Roll a tool radius around the
    actual outline; the inner wall has less clearance than the outer land."""
    key='ear',s
    if key not in k.cache:
        outline=[(29.5*cos(i*pi/42),29.5*sin(i*pi/42)) for i in range(43)]
        outline+=[(-29.25,-4.2),(-28.55,-8),(-27,-13),(-24,-21),
                  (-22.5,-27),(-21.9,-31),(-21.9,-50),(-21.45,-52.5),
                  (-20.6,-54),(-19.3,-55),(-17.5,-55.7),(-15,-56),
                  (-10,-56),(-5,-56),(0,-56),(5,-56),(10,-56),(14,-56),
                  (15.8,-55.7),(17.2,-55.1),(18.7,-54),(19.6,-52.4),
                  (20,-50.6),(20,-33.6),(20.25,-30),(21,-26),
                  (23.7,-18.6),(27.6,-10.4),(28.8,-6.5),(29.36,-3.1)]
        n=len(outline)
        outside=[]
        for j,(x,z) in enumerate(outline):
            back=V(outline[j-1]); fwd=V(outline[(j+1)%n]); p=V((x,z))
            d=((fwd-p).normalized()+(p-back).normalized()).normalized()
            outside.append((d.y,-d.x))
        # (tangent offset from axis, fillet inset, bore radius, material).
        turns=[(17.45,1.2,0,1),(17.61,.60,0,1),(18.05,.16,0,1),
               (18.65,0,0,0),(29.0,0,0,0),(29.67,.13,0,0),
               (30.24,.51,0,1),(30.62,1.08,0,1),(30.75,1.75,0,0),
               (30.75,0,21.1,1),(30.16,0,20.55,1),(30.16,0,16.1,2),
               (29.5,0,15.6,2),(18.2,0,15.6,2),(17.45,0,16.35,0)]
        vv=[]; ff=[]; ii=[]
        for j,(y,cut,r,slot) in enumerate(turns):
            for t,((x,z),(nx,nz)) in enumerate(zip(outline,outside)):
                if r:
                    q=r/sqrt(x*x+z*z)
                    vv.append(mm((q*x,y*s,q*z)))
                else: vv.append(mm((x-nx*cut,y*s,z-nz*cut)))
                h=j*n; l=((j+1)%len(turns))*n; tn=(t+1)%n
                face=(h+t,l+t,l+tn,h+tn)
                ff.append(face if s>0 else face[::-1])
                ii.append(slot)
        me=k._geo('Clevis | cheek',vv,ff,mill,True)
        me.materials.append(burnish)
        me.materials.append(hard)
        me.polygons.foreach_set('material_index',ii)
        me.set_sharp_from_angle(angle=rad(32))
        k.cache[key]=me
    return k._obj('Clevis | bored fork',k.cache[key],ZERO,ZERO,arm)

def slotted_pin(seat,yaw):
    """Turned button with a bevel into the milled slot. Keep the floor
    and cheeks dark where the bit bears. Top faces are lightly ground."""
    drive=pivot('Clevis | driver index',seat,ZERO,(0,0,yaw))
    key='chisel'
    if key not in k.cache:
        vv=[];ff=[];ii=[];ss=[]
        count=22
        for k0,(r,half,z) in enumerate(((9.55,1.29,45.44),(9.94,1.29,45.84),
            (9.94,1.29,47.28),(9.77,1.31,47.69),(9.37,1.52,47.98),
            (9.06,1.76,48.05))):
            angle=atan2(half,sqrt(r*r-half*half))
            for j in range(count):
                vv.append(mm(polar(r,angle+(pi-2*angle)*j/(count-1),z)))
                if k0:
                    a=(k0-1)*count+j
                    b=(k0-1)*count+(j+1)%count
                    ff.append((a,b,b+count,a+count))
                    ii.append(((0,0,0,1,0) if j<count-1 else (2,2,2,0,1))[k0-1])
                    ss.append(j<count-1)
        ff.extend((tuple(reversed(range(count))),tuple(range(len(vv)-count,len(vv)))))
        ii.extend((2,0));ss.extend((False,False))
        me=k._geo('Clevis | slotted button',vv,ff,washer,False)
        for mat in (burnish,hard):me.materials.append(mat)
        me.polygons.foreach_set('material_index',ii)
        me.polygons.foreach_set('use_smooth',ss)
        me.set_sharp_from_angle(angle=rad(36))
        k.cache[key]=me
    for a in (0,pi):
        k._obj('Clevis | driver cheek',k.cache[key],ZERO,(0,0,a),drive)
        # Partial mark from a previous engagement of the driver.
        arc('Clevis | button wear',drive,8.43,48.04,
            a+.46+.13*cos(yaw+a),1.65+.57*sin(yaw+a),.118,mill,15)
    bush('Clevis | slot floor',drive,10.28,45.1,45.62,black,.19,40)


def half_round_pin(parent,path,idx):
    """Spring wire folded back onto its flat side. Sweep a D-section
    around the eye, roll the two sheared ends against the locked nut.
    Start the frame on the straight run through the pin bore."""
    p=list(map(V,path))
    pts=[p[0]]
    for a,c,b in zip(p,p[1:],p[2:]):
        v=c.lerp(a,.26)
        w=c.lerp(b,.26)
        pts.extend((v,v*.25+c*.5+w*.25,w) if idx in (0,2) else (c.lerp(a,.109),c.lerp(b,.109)))
    pts.append(p[-1])
    tt=[(pts[min(j+1,len(pts)-1)]-pts[max(0,j-1)]).normalized()
        for j in range(len(pts))]
    sides=[None]*len(tt)
    # At the axis the pin points inwards along X and the flat is on -Y.
    center=min(range(len(pts)//2),key=lambda j:abs(pts[j].x))
    side=V((0,0,1))
    sides[center]=(side-tt[center]*side.dot(tt[center])).normalized()
    for s in (-1,1):
        for j in range(center+s,-1 if s<0 else len(tt),s):
            sides[j]=tt[j-s].rotation_difference(tt[j]) @ sides[j-s]
    section=[(-1.32,-.742),(1.32,-.742),(1.46,-.616)]
    div=10 if idx in (0,2) else 6
    section.extend((1.46*cos(i*pi/div),1.404*sin(i*pi/div)-.616) for i in range(1,div+1))
    n=len(section)
    vv=[];ff=[];ii=[]
    for j,(c,t,x) in enumerate(zip(pts,tt,sides)):
        y=t.cross(x)
        for u,(a,b) in enumerate(section):
            edge=t*(a*.178) if j in (0,len(pts)-1) else V((0,0,0))
            vv.append(mm(c+x*a+y*b+edge))
            if j:
                k1=(j-1)*n+u
                k2=(j-1)*n+(u+1)%n
                ff.append((k1,k2,k2+n,k1+n))
                ii.append(1 if u==0 else 0)
    ff.extend([tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))])
    pin=k.mesh('Split pin | bent ends',vv,ff,burnish,parent,True)
    pin.data.materials.append(steel)
    pin.data.materials.append(mill)
    pin.data.polygons.foreach_set('material_index',ii+[2,2])
    pin.data.set_sharp_from_angle(angle=rad(39))


def drilled_end(holder):
    """Cross-drill a 21 mm pin on both sides as one piece. Each
    opening gets a 0.14 mm break into the bearing surface. The local
    drill axis is +X, shared with the straight run of split wire."""
    key='drilled end'
    if key not in k.cache:
        R=10.5
        n=32
        span=2.16
        angle=.235
        m=19
        vv=[];ff=[];ii=[]
        def put(x,y,z):
            vv.append(mm((x,y,z)))
            return len(vv)-1
        def joined(a,b,slot,closed=False):
            for i in range(0 if closed else 1,len(a)):
                ff.append((a[i-1],a[i],b[i],b[i-1]))
                ii.append(slot)
        def face(sign):
            shell=[];breakline=[];bore=[]
            for j in range(n):
                c,s=cos(j*tau/n),sin(j*tau/n)
                q=max(abs(c),abs(s))
                az=angle*c/q
                shell.append(put(sign*R*cos(az),sign*R*sin(az),43+span*s/q))
                for out,r,depth in ((breakline,2.045,0),(bore,1.908,.23)):
                    y=r*c
                    out.append(put(sign*(sqrt(R**2-y*y)-depth),sign*y,43+r*s))
            joined(shell,breakline,0,True)
            joined(breakline,bore,1,True)
            return shell,bore
        side1,bore1=face(1)
        side2,bore2=face(-1)
        joined(bore1,[bore2[(16-j)%n] for j in range(n)],2,True)
        lower=[];upper=[]
        for a,b,offset in ((side1,side2,0),(side2,side1,pi)):
            lower.extend(a[20:29])
            upper.extend(a[12:3:-1])
            edge=[a[j] for j in range(-4,5)]
            for u in range(1,m+1):
                az=offset+angle+(pi-2*angle)*u/m
                if u==m:
                    edge2=b[20:11:-1]
                else:
                    edge2=[put(R*cos(az),R*sin(az),vv[v].z*1000) for v in edge]
                    lower.append(edge2[0])
                    upper.append(edge2[-1])
                joined(edge2,edge,0)
                edge=edge2
        base_edge=[put(vv[i].x*1000,vv[i].y*1000,38.1) for i in lower]
        top=[put(vv[i].x*970,vv[i].y*970,45.44) for i in upper]
        joined(base_edge,lower,0,True)
        joined(upper,top,1,True)
        ff.extend((tuple(reversed(base_edge)),tuple(top)))
        ii.extend((0,0))
        me=k._geo('Clevis | cross bore',vv,ff,steel,True)
        for mt in (burnish,hard): me.materials.append(mt)
        me.polygons.foreach_set('material_index',ii)
        me.set_sharp_from_angle(angle=rad(27))
        k.cache[key]=me
    return k._obj('Clevis | drilled gudgeon',k.cache[key],ZERO,ZERO,holder)


def split_pin(seat,idx):
    # Split legs fold in different directions over the machined nut.
    offset=PIN_ANGLES[idx]
    lock=pivot('Split pin | key',seat,ZERO,(0,0,offset+pi*.5))
    w=1+idx*.087
    path=[(10.9,3.3,34.45),(14.7,2.24,34.9),(15.9,1.38,36.4),
          (16.25,1.15,40),(15.9,1.06,41.56),(15.02,.99,42.6),(13.8,.93,43),
          (10.25,.88,43),(-10,.88,43),(-13.6,1.04,43)]
    path.extend((-17.45+2.62*cos(rad(56+i*24.8)),2.62*sin(rad(56+i*24.8)),43+.26*sin(i*.4)) for i in range(11))
    path.extend([(-14.2,-1.07,43),(-10,-.91,43),(11,-.91,43),
                 (12.45,-1.2,43.23),(13.4,-2.1,43.7),(14.1,-3.1,44.6),
                 (14.05,-4.8*w,45.1),(13.55,-7.6*w,45.3)])
    drilled_end(lock)
    half_round_pin(lock,path,idx)
    slotted_pin(seat,offset+.39+idx*.51)

def cap_and_washer(seat,index):
    # Bronze sleeve, embedded squeeze-out, spring washer and tang.
    lathe('Clevis | flanged bush',seat,[(15.35,17.32),(15.35,30.2),
        (19.91,30.2),(20.32,30.56,grease),(20.32,31.15),(20.32,32.08),(19.96,32.6,oil),
        (19.45,32.82),(10.65,32.82),(10.65,17.32)],phos,44)
    lathe('Clevis | lock washer',seat,[(17.43,32.8),(17.65,33.15),
        (17.65,34.35),(17.23,34.7),(10.6,34.7),(10.6,32.8)],washer,44)
    # Thin trace of dark lubricant where the loaded side of the
    # flange was wiped by the fitter. Two streaks run together.
    a0=(-.61,1.37,2.28,2.68,-3.38,-1.83)[index]*20.32
    ribbon('Clevis | rubbed oil',seat,20.32,44,(a0,30.7),
           (a0+18.4+1.13*index,31.03),.33,grease,.033,.096)
    ribbon('Clevis | rubbed oil',seat,20.32,44,(a0+2,30.73),
           (a0+24.33+index,31.42),.19,oil,.044,.13)
    angle=[.14,-1.74,.3,.86,-2.3,.5][index]
    arc('Clevis | burnish',seat,16.48,34.69,angle,.42+index*.17,.3,burnish,15)
    arc('Clevis | pressure track',seat,15.91,34.68,angle-.28,.89+index*.14,.19,oxide,13)
    # Tang of the washer bent against a flat.
    turn=pivot('Clevis | fold',seat,ZERO,(0,0,pi/2+.04+.05*index))
    plate('Clevis | washer tang',turn,[(13.1,34.36),(14.56,34.36),(14.56,40),
         (13.7,40),(13.43,37.7)],0,5,washer,.18)
    # Nut with a turned seat below the six flats.
    bush('Clevis | nut seat',seat,14.75,34.7,36.4,hard,.32,36,10.57)
    faced_nut('Clevis | hex lock',seat,15.65,36.24,41.63,10.59,titanium,.04+.05*index)
    arc('Clevis | spot of lacquer',seat,19.32,32.81,angle+.5,.09,.32,amber,7)
    pivot_oil(seat,index)
    split_pin(seat,index)

def lockwire(parent,path,diam,twists,mat,phase=0):
    """Right-handed twisted safety wire through two drilled heads.
    Open the plies over the short bend into each cross-bore."""
    n=len(path)-1
    paths=[[],[]]
    last=None
    for j,p in enumerate(path):
        tangent=(V(path[min(n,j+1)])-V(path[max(0,j-1)])).normalized()
        if last is None:
            side=tangent.cross(V((0,0,1))).normalized()
        else:
            side=last.rotation_difference(tangent)@side
        t=j/n
        a=phase+tau*twists*t
        sep=(side*cos(a)+tangent.cross(side)*sin(a))*diam*(.504+.61*(2*t-1)**14)
        for l,s in zip(paths,(-1,1)):l.append(V(p)+sep*s)
        last=tangent
    for j,ply in enumerate(paths):
        # Four-sided only on the finest wires, round shading.
        obj=line('Lockwire | twisted pair',parent,ply,diam*.50,mat if not j else ground)
        obj.data.bevel_resolution=0

def faced_plug(label,parent,r,h,mat):
    """Raised fill screw. The base intersects the parent by 0.4mm.
    A black gap behind the insert is closed by the inner shank."""
    prof=[(0,-.4),(r,-.4),(r,.24),(r-.31,.62),(r-.93,.62,grease),
          (r-1.13,.4),(r-1.67,.4),(r-1.67,0),(0,0)]
    lathe(label+' | shoulder',parent,prof,mat,24)
    socket(label+' | tension screw',parent,r-1.32,h,washer,2.06)

def cheek_details(arm,i):
    # Dowel and hollow drive on the backs of the forging. The shoulder
    # bridges the centre block to the two cheeks below the rod eye.
    for side in (1,-1):
        z=-43.2 if side==1 else -42.6
        boss=pivot('Clevis | dowel axis',arm,(20,side*23.9,z),XPLUS)
        if side==1:
            faced_plug('Clevis | shoulder bolt',boss,4.73,1.45,hard)
        else:
            lathe('Clevis | press fit',boss,[(0,-1),(4,-1),(4,.11,turn),
                   (3.69,.47),(3.25,.47),(3.25,.17,oxide),(3.07,.17),
                   (2.81,.59),(1.12,.59),(0,.08)],washer,24)
        arc('Clevis | press track',boss,4.94,.018,-.13+i,.94+side*.43,
            .107,oxide,9)
    # Wrench slipped diagonally towards the root of the near forging.
    for j in range(3):
        z=-36.4+.84*j+.15*i
        line('Clevis | wrench slip',arm,[(19.957,20+j*.64,z),
                (20.021,21+j*.42,z+.11),(20.013,26.2-j*.27,z+.53),
                (19.91,27-j*.32,z+.60)],.126 if not j else .081,
                burnish if j else turn)
    if i==0:
        # Head of the backed-out service plug is secured to the small
        # dowel bolt, both on the same side of the hinge. A folded end
        # disappears into the side of the hexagon.
        path=bezier((21.45,10.2,-42.97),(22.8,11.63,-42.05),
                    (22.56,18,-44.67),(20.95,21.17,-44.8),26)
        lockwire(arm,path,.72,3.05,burnish,.54)
        line('Lockwire | tuck under',arm,[(20.9,21.17,-44.8),
             (21,23.4,-46.36),(20.96,25.52,-46.19),(20.7,27.25,-44.5),
             (20.56,27.7,-43.1),(20.32,27,-42.1)],.36,burnish)

def pivot_oil(seat,idx):
    """Meniscus seated in the fillet at the base of the bronze bush.
    Height, extent, dry gaps and contact angle differ at each end."""
    start=(.51,1.1,.37,-.56,-.49,.94)[idx]
    n=48
    vertices=[];faces=[];ii=[]
    for j in range(n+1):
        t=j/n
        a=start-1.37+t*(2.52+.17*idx)
        q=sin(t*pi)**.37
        q*=.86+.145*sin(7*a+.4*idx)+.13*sin(17*a)+.096*sin(40*a)
        if .58<t<.7:q*=.51
        tip=.28+.51*q
        prof=[(20.08,30.35),(20.08,30.63+1.5*q),
              (20.38,30.67+.7*q),(20.72,30.69+.25*q),
              (20.98+tip,30.756+.10*q),(21.05+tip,30.67)]
        # Coordinates run from the bore outwards.
        for k0,(r,z) in enumerate(prof):
            vertices.append(mm(polar(r,a,z-.68*(1-min(1,36*t,36-36*t)))))
            if j and k0:
                p=j*6+k0
                faces.append((p-7,p-6,p,p-1))
                ii.append(1 if k0==2 or (k0==4 and q>.84) else 0)
    o=k.mesh('Clevis | lubricant at shoulder',vertices,faces,grease,seat,True)
    o.data.materials.append(oil)
    o.data.polygons.foreach_set('material_index',ii)
    # Local drag tracks on the bare cheek beyond the bead.
    for j in range(2):
        arc('Clevis | interrupted burnish',seat,22.14+.52*j,30.729,
            start-.82+.1*j,.79+.24*sin(idx+j),.15 if j else .26,
            burnish if j else oxide,12)

def drag_mark(parent,r,n,a,z,l,w,mat):
    ribbon('Running surface | draw',parent,r,n,(r*a,z),
           (r*a+.09*cos(5*a),z+l),w,mat,.027,.074,10)

def piston_track(end,stop,shock):
    # Thin film left on the chrome by the gland. Wipes travel into
    # the packed ferrule, never adding a solid stop on the moving rod.
    q=1 if shock else -1
    z=-stop
    profile=[(0,z-174),(14.5,z-174),(15.5,z-173),
             (15.5,z-42+q*2,ground),(15.5,z-41.5+q*2),
             (15.5,z-13.26,case),(15.5,z-12.26,seat_alloy),
             (15.5,z-11.03),(15.5,z-6.1,burnish),
             (15.5,z-3.7,grease),(15.5,z+.6),(15.5,z+3),(14.5,z+4),(0,z+4)]
    lathe(('Damper' if shock else 'Swivel')+' | piston',end,profile,chrome,40)
    for j,(a,b,c) in enumerate(((.63,-64,.53),(.56,-59,.27),(.21,-97,.45))):
        drag_mark(end,15.5,40,a+.04*q,z+b,-b-9.4+j,c,ground if j==0 else turn)

def barrel_bed(moving):
    # The contact polish comes and goes on the forward side of the
    # shaft where the tool ran out. Keep a bare land between the tracks.
    for j,(az,lo,hi,w) in enumerate([(-62.6,271,326,.61),(-63.2,279,311,.39),
                    (-61.4,284,317,.25),(-53,292,364,.34),
                    (-92,328,365,.42),(-93.6,313,350,.66),
                    (-38.5,385,435,.51),(-37.2,388,430,.28),
                    (-71.6,235,254,.47),(-70.6,226,249,.26)]):
        drag_mark(moving,45,96,rad(az),lo,hi-lo,w,(wipe,titanium,burnish)[j%3])
    for j,z in enumerate((231.6,233.4,268.5,272.78,435.1)):
        x=45*rad(-105+4*j)
        ribbon('Shaft | broken wipe',moving,45,96,(x,z),
               (x+62-5*j,z+.76),(.46,.26,1.86,.39,.75)[j],
               (turn,wipe,washer,burnish,turn)[j],.034,.24,28)


def clevis(arm,i):
    # The webs stop either side of the revolving rod eye. The centre web
    # is a curved bridge across the heel of the U.
    lathe('Clevis | neck',arm,[(0,-59),(16,-59),(18.5,-57.3),
          (19.35,-56.1),(19.7,-54),(19.7,-45),(0,-45)],mill,44)
    bridge=plate('Clevis | bridge',arm,[(-18,-55.9),(-18.1,-31.9),(-16,-32.8),
               (-14.6,-33.35),(-10.5,-34.24),(-5,-34.74),(0,-34.8),
               (5,-34.74),(10.5,-34.24),(14.6,-33.35),(16,-32.8),
               (18.1,-31.9),(18,-55.9)],.9,41.57,mill,1.1)
    bridge.rotation_euler.z=pi/2
    # Drilled service port on the radial face, off centre for clearance.
    port=pivot('Clevis | lube port',arm,(19.98,5.8,-44),XPLUS)
    bush('Clevis | insert',port,7.9,-1,1.18,hard,.46,36,4.85)
    bush('Clevis | index plate',port,6.85,1.1,1.76,steel,.2,36,4.8)
    socket('Clevis | tapped plug',port,5.19,1.87,washer,1.75)
    for s in (-1,1): ear(arm,s)
    cheek_details(arm,i)
    bush('Clevis | gudgeon',arm,10.44,-38.3,38.3,steel,.22,44,0,ZERO,YPLUS)
    for side,s in enumerate((1,-1)):
        seat=pivot('Clevis | end',arm,ZERO,(-s*pi/2,0,0))
        cap_and_washer(seat,2*i+side)


def eye_wear(eye,i):
    # Part of a wipe around the oil port, polished along the actual
    # wall of the rod end. Local +Y is the trunnion axis.
    ring=pivot('Capture strut | oiled land',eye,ZERO,YPLUS)
    for j,(s,rise,w) in enumerate([(-5.2,.87,.82),(-5.61,.69,.41),
                                   (5.43,-.53,.52),(-2.71,1.5,.38)]):
        a=25.05*rad(176+2.76*j-4.1*i)
        ribbon('Capture strut | loaded cheek',ring,25.05,56,
               (a,s),(a+18.1+2.7*j+1.4*i,s+rise),w,
               [grease,seat_alloy,phos,burnish][j],.059,.22,32)
    # The threaded plug sits against a thin crush washer. A slight
    # surplus of compound was pressed out along the lower quadrant.
    plug=pivot('Capture strut | port flange',eye,(-24.95,0,-1.2),(0,-pi/2,0))
    lathe('Capture strut | crush washer',plug,[(4.24,-1.36),(6.7,-1.34),
          (6.94,-.58),(6.82,.09),(6.42,.31),(4.22,.31)],phos,32)
    arc('Capture strut | oil at port',plug,6.35,.39,.13+i*.39,
         1.24+.35*i,.29,grease,17)

def tie_wrap(anchor,path,i):
    # A double turn of flat lacing tape next to the return clip. The
    # knot is on the outboard side away from the harness saddle.
    j=39 if not i else 40
    axis=(V(path[j+1])-V(path[j-1])).normalized()
    frame=pivot('Sense lead | waxed lace',anchor,path[j],
                V((0,0,1)).rotation_difference(axis))
    for m,z in enumerate((-.83,.64)):
        lathe('Sense lead | tie',frame,[(2.4,z-.73),(2.87,z-.68),
               (3.08,z-.45),(3.1,z+.36),(2.97,z+.61),(2.42,z+.74)],
               porcelain if m==0 else insulation,20,ZERO,(.098,.08*m,0))
    line('Sense lead | pressed knot',frame,
        [(2.2,-.3,-1.6),(3.,-.58,-.98),(3.41,-.8,.3),(3.2,-.91,1.55),
         (2.5,-1.17,1.76),(2.41,-1.04,.41),(3.,-1.25,-.53),
         (3.07,-2.39,-.65),(3.66,-2.83,-1.1)],.45,insulation)


def eye_race(eye,i):
    eye_wear(eye,i)
    # External ground race has a relieved middle with two tooling bands.
    prof=[(20,-14.1),(22.6,-14.1),(24.2,-13.65),(25.2,-12.5),
          (25.45,-10.6),(25.45,-8.2,burnish),(25.05,-7.6,grease),(25.05,-6.96),
          (25.05,6.77,grease),(25.05,7.6,burnish),(25.45,8.2),(25.45,10.6),
          (25.2,12.5),(24.2,13.65),(22.6,14.1),(20,14.1),
          (18.6,12.6,hard),(18.6,11.42),(20.45,7.7),(21.8,2),(21.8,-2),(20.45,-7.7),(18.6,-11.42),(18.6,-12.6)]
    lathe('Capture strut | rod end',eye,prof,case,56,ZERO,YPLUS)
    # Crown of spherical plain bearing, interrupted by cylindrical bore.
    profile=[(10.54,-17.25),(12,-17.25)]
    profile.extend((sqrt(21.5**2-z*z),z) for z in (-16,-14,-12,-10,-6,0,6,10,12,14,16))
    profile.extend([(12,17.25),(10.54,17.25)])
    lathe('Capture strut | spherical race',eye,profile,burnish,44,ZERO,YPLUS)
    for s in (-1,1):
        seat=pivot('Capture strut | wiper seat',eye,ZERO,(-s*pi/2,0,0))
        lathe('Capture strut | dry seal',seat,[(19.31,11.58),(19.44,14.38),
              (18.8,14.96),(16.22,15.45),(15.8,15.1),(17,11.58)],grease,40)
        # Asymmetric wipe. Lubricant survives just under the lip.
        beads=[]
        for j in range(33):
            a=tau*j/33
            r=17.95+.48*sin(4*a+i)+.23*cos(7*a)
            beads.append(polar(r,a,14.92+.18*cos(3*a+2*i)+s*.15*sin(5*a)))
        line('Capture strut | oil lip',seat,beads,.42,oil,True)
    # Grease access on the face towards the approaching camera. X of
    # the strut points inboard, -X normal points radially out.
    node=pivot('Capture strut | plug axis',eye,(-24.95,0,-1.2),(0,-pi/2,0))
    bush('Capture strut | fill seat',node,6.25,-1.2,1.62,hard,.5,32,4.2)
    socket('Capture strut | distributor',node,4.75,1.52,steel,1.38)


def flex_line(carrier,finish,path,index):
    # FEP over a small continuity lead. The two free runs between the
    # clips can ring independently of the heavier shielded conductors.
    vv=[];ff=[];weights=[]
    n=9
    side=V((0,1,0))
    for j,pt in enumerate(path):
        t=(V(path[min(j+1,len(path)-1)])-V(path[max(j-1,0)])).normalized()
        if j:side=prev.rotation_difference(t)@side
        other=t.cross(side)
        rad0=1.47 if not index else 1.33
        for k0 in range(n):
            a=tau*k0/n
            vv.append(mm(V(pt)+rad0*(side*cos(a)+other*sin(a))))
            if j:
                x=(j-1)*n+k0;y=(j-1)*n+(k0+1)%n
                ff.append((x,y,y+n,x+n))
            # Lock the boots, clip saddles and bends.
            w=sin(pi*(j-15)/18)**2 if 15<j<33 else 0.
            weights.append(w)
        prev=t
    ff.extend((tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))))
    ob=k.mesh('Capture strut | signal lead',vv,ff,finish,carrier,True)
    ob.shape_key_add(name='PROBE_rest')
    key=ob.shape_key_add(name='PROBE_inertia')
    keys=ob.data.shape_keys
    keys.name='PROBE_tie %d'%(index+1)
    key.slider_min=-1.
    for p,w in zip(key.data,weights):
        p.co+=mm((.46*w,(1.38-.52*index)*w,0))
    return keys

def relay_wiring(arm,index,length):
    # The small lead is supported by the tube throughout. Both boots
    # move with their tube, so neither ever bridges the moving eye.
    az=rad([117,239,57][index])
    guide=pivot('Capture strut | looms',arm,ZERO,(0,0,az))
    z1,z2=65+index*.51,length-78.4
    c1,c2=108.4+index*4.3,length-117.-index*7.6
    for j,z in enumerate((c1,c2)):
        lathe('Capture strut | binder',guide,[(17.81,z-3.02),(18.68,z-3.02),
              (18.92,z-2.67,burnish),(18.92,z-2.13),(18.92,z+2.76),
              (18.54,z+3.15),(17.81,z+3.15)],washer if j else hard,32)
        if index==2:continue
        bush('Capture strut | saddle',guide,2.89,-2.5,2.5,mill,.35,16,1.39,(21.44,0,z))
        block('Capture strut | folded tab',guide,(18.67,2.27,z),
              (1.23,8.79,4.97),hard,.3)
        bush('Capture strut | clinch',guide,1.92,-.36,1.25,burnish,
             .46,16,0,(19.2,4.33,z),XPLUS)
    if index==2:return None
    for j,z in enumerate((z1,z2)):
        bush('Capture strut | end wrap',guide,18.36,z-3.39,z+3.34,
              hard if j else seat_alloy,.19,32,17.66)
        bush('Capture strut | terminal',guide,3.5,17.81,19.27,
             steel,.27,18,0,(0,0,z),XPLUS)
        bush('Capture strut | boot',guide,2.24,19.,20.36,
             carbon,.24,16,0,(0,0,z),XPLUS)
    # Two extra millimetres of service length at the ends. The wire
    # enters the thin collars square to the drawn wall then turns back.
    a=(19.22,0,z1); b=(25.2,-.16,z1+7.5); c=(21.44,0,c1)
    d=(21.44,0,c2);e=(24.97,.12,z2-7.3);f=(19.22,0,z2)
    curve=bezier(a,(23.84,0,z1),(25.2,-.14,z1+3.6),b,6)
    curve+=bezier(b,(25.2,-.22,z1+17),(21.44,0,c1-10),c,9)[1:]
    curve+=bezier(c,(21.44,0,c1+25),(22.95,1.49,c2-25),d,18)[1:]
    curve+=bezier(d,(21.44,0,c2+9),(25.,.34,z2-17),e,9)[1:]
    curve+=bezier(e,(24.94,.10,z2-3.08),(23.37,0,z2),f,6)[1:]
    return flex_line(guide,insulation if index==0 else sheath,curve,index)

def proof_marks(moving):
    # Witness from the ground fit test, running up the frustum clear
    # of the crowned part which contacts the receiving pad.
    for i,az in enumerate((-63.7,-102.,-35.)):
        for j in range(4):
            vv=[];ff=[]
            start=rad(az+.91*j)
            lo=649+.34*j+.74*i
            end=lo+7.87+3.73*sin(j+2*i)
            for m in range(13):
                t=m/12.
                z=lo+t*(end-lo)
                r=53.9-(z-648)*22.8/23.
                w=.46*(.05+sin(t*pi)**.38)*(.88+.17*cos(j*5))
                for side in (-1,1):
                    a=start+(side*w+.42*t+.06*sin(t*5))/r
                    rr=r*cos(pi/112)/cos(a%(tau/112)-pi/112)+.036
                    vv.append(mm(polar(rr,a,z)))
                if m:ff.append((2*m-2,2*m-1,2*m+1,2*m))
            k.mesh('Probe head | proof rub',vv,ff,[ground,turn,burnish,wipe][j],moving,True)
    for i in range(3):
        a=rad(-30)+i*tau/3
        for j in range(5):
            x=68.66*(a+.19+j*.016)
            ribbon('Probe head | edge tick',moving,68.66,96,(x,556.4),
                 (x+3.8-.73*j,558.9-.31*j),.46-.045*j,
                 (turn,hard,ground,washer,wipe)[j],.032,-.09,6)


def capture(carriage,i):
    joint=pivot('Capture strut | upper pin',carriage,HUB)
    for s in (-1,1):
        cheek_pivot(joint,s)
    bush('Capture strut | pivot',joint,9,-23.61,23.61,burnish,.8,36,0,ZERO,YPLUS)
    arm=pivot('Capture strut | attitude',joint)
    length=(V(AXLE)-V(HUB)).length
    bush('Capture strut | upper eye',arm,17,-11,11,titanium,1,32,9.2,ZERO,YPLUS)
    bush('Capture strut | drawn',arm,18,37,length-56.4,(steel,pewter,blue_steel)[i],1,48)
    lathe('Capture strut | lock',arm,[(0,29.9),(15.3,29.9),
          (18.83,30.9),(19.79,32.46),(19.79,34.95),(19.2,35.73,grease),
          (19.2,36.96),(19.79,37.7),(19.79,48.4),(18.6,49.45),
          (18.3,49.45),(18.3,35),(0,35)],titanium,40)
    bush('Capture strut | transition',arm,18.51,45,51.76,steel,.46,40,17.4)
    bush('Capture strut | dowel',arm,10.8,10.25,37,burnish,1,36)
    eye=pivot('Capture strut | eye',arm,(0,0,length))
    bush('Capture strut | shank',eye,15,-61,-18,titanium,1,32)
    drag_sleeve(eye,i)
    eye_race(eye,i)
    return arm,relay_wiring(arm,i,length)

def ribbon(label,par,radius,n,start,finish,width,mat,lift=.023,curve=.0,samples=18):
    """Wear on a cylindrical surface. Coordinates on the development in
    millimetres, follow actual facets to avoid a dashed line at grazing
    incidence. Fade to very narrow ends, a slight hook at the tool exit."""
    x,z=start; dx=finish[0]-x; dz=finish[1]-z
    m=sqrt(dx*dx+dz*dz)
    vx=-dz/m; vz=dx/m
    vv=[]; ff=[]
    for j in range(samples+1):
        t=j/samples
        w=.5*width*(.037+.98*sin(pi*t)**.51)*rng.uniform(.84,1.14)
        bend=curve*sin(1.4*pi*t)
        for s in (-w,w):
            angle=(x+t*dx+vx*(s+bend))/radius
            rr=radius*cos(pi/n)/cos(angle%(tau/n)-pi/n)+lift
            vv.append(mm(polar(rr,angle,z+t*dz+vz*(s+bend))))
        if j:
            i=2*j
            ff.append((i-2,i,i+1,i-1))
    return k.mesh(label,vv,ff,mat,par,True)

def scuff(par,r,n,a,z,l,d,width):
    # A dragged edge and two hairlines. Keep most of the land untouched.
    x=a*r
    for h,w,fac,mat,shift in [(0,width,1,wipe,0),
          (-.47,width*.37,.76,lap,.18),(.36,width*.61,.58,titanium,.33)]:
        ribbon('Handling | witness',par,r,n,(x+l*shift,z+d*shift+h),
               (x+(fac+shift)*l,z+(fac+shift)*d+h),w,mat,.027,.18)

def tape_lap(fixed):
    """Black tape across the joint of the rear packing. Buckles fade
    away from the short overlap. The two lifted edges tuck under the ring."""
    datum=rad(-87)
    vv=[]; ff=[]; mi=[]
    steps=56; layers=9
    for i in range(steps+1):
        t=i/steps
        for j in range(layers):
            u=j/(layers-1)
            x=32*t-15-3.87*u+.35*sin(4*u+8*t)+.21*cos(23*u-6*t)
            z=-88.5+8.29*(u-.5)+.48*sin(8*t)+.29*cos(4*t+2*u)
            a=datum+x/518
            h=.27*sin(27*t+5*u)+.186*sin(58*t-3*u)+.093*cos(110*t+2*u)
            h+=.07*cos(21*t+6*u)*cos(11*u-17*t)
            r=518.29+h*(.26+.7*t**3)+.55*exp(-((t-.82-.05*u)/.03)**2)
            if i in (0,steps) or j in (0,layers-1):r=517.48
            vv.append(mm(polar(r,a,z)))
            if i and j:
                idx=i*layers+j
                ff.append((idx-layers-1,idx-1,idx,idx-layers))
                mi.append(1 if (j==1 and i>steps*.67) or (i==steps and j!=4) else 0)
    pressure=k.mat('Thermal tape | impressed','24211F',.27,.395,noise=688,bump=.000083)
    o=k.mesh('Tunnel seal | thermal tape splice',vv,ff,pressure,fixed,True)
    o.data.materials.append(foil)
    o.data.polygons.foreach_set('material_index',mi)


def bedding_compound(fixed):
    """Extruded edge at the root of the sleeve. The rubber bedding
    squeezes out unevenly under load. Most of the variation is below
    a quarter mm. The meniscus turns into the joint at either edge."""
    n=990
    vv=[]; ff=[]; ii=[]
    grain=random.Random(SEED+15)
    # Extrusion and small ripples in the cured lip. Each profile closes
    # against the metal inside the rim. Span 3 is the varnished edge.
    for j in range(n):
        # A finer step over the exposed sector by the docking window.
        a=rad(-129+110*j/550) if j<550 else rad(-19+250*(j-550)/(n-550))
        l=.06*sin(13*a)+.15*cos(8*a-.36)+.07*sin(131*a)+.031*sin(347*a+.37)
        h=.055*cos(18*a-.34)+.069*cos(105*a)+grain.uniform(-.038,.038)
        z=-93.56+l+grain.uniform(-.054,.054)
        profile=[(516.47,z+.1),(518.03,z),(518.26+h,z+.125),
                 (518.57+h,z+.43),(518.75+h,-92.5+.41*l),
                 (518.59+h,-91.93+.16*l),(518.18+h,-91.72+.14*l),(516.37,-91.6)]
        m=len(profile)
        for u,(r,y) in enumerate(profile):
            vv.append(mm(polar(r,a,y)))
            t=(u+1)%m
            b=((j+1)%n)*m
            ff.append((j*m+u,b+u,b+t,j*m+t))
            ii.append((2,2,1,0,0,2,2,2)[u])
    o=k.mesh('Tunnel seal | edge compound',vv,ff,foil,fixed,True)
    o.data.materials.append(amber)
    o.data.materials.append(oxide)
    o.data.polygons.foreach_set('material_index',ii)
    o.data.set_sharp_from_angle(angle=rad(47))


def squeeze_out(fixed,az,l):
    # Feather at the start and the exit, a tongue on the side that was
    # wiped off. Radius follows the polygonal metal at sub-mm height.
    seed=random.Random(SEED+int(az))
    n=44
    w=10
    vv=[];ff=[];ii=[]
    for j in range(n+1):
        t=j/n
        x=518*rad(az)+l*t
        y=-92.64-2.61*t**.46-.27*sin(t*7.2)
        g=(1.1+.42*cos(4.9*t)+.13*sin(18*t+.21)+.047*cos(39*t))
        g*=.06+(1-t)**.67
        g+=.44*exp(-((t-.62)/.075)**2)
        for u in range(w+1):
            b=2*u/w-1
            a=(x+.23*sin(9*t))/518
            z=y+g*(b+seed.uniform(-.051,.051))+.035*sin(67*t)
            r=518*cos(pi/320)/cos(a%(tau/320)-pi/320)
            h=.023+.55*(1-b*b)**.57*(1-t)**.72
            if j in (0,n) or u in (0,w):h=-.115
            else: h+=seed.uniform(-.021,.024)
            vv.append(mm(polar(r+h,a,z)))
            if j and u:
                p=j*(w+1)+u
                face=(p-w-2,p-1,p,p-w-1)
                ff.append(face if l>0 else face[::-1])
                ii.append(1 if u in (1,2,w) or j>n-5 else 0)
    o=k.mesh('Tunnel seal | amber tail',vv,ff,foil,fixed,True)
    o.data.materials.append(amber)
    o.data.polygons.foreach_set('material_index',ii)


def barrel_finish(fixed):
    tape_lap(fixed)
    bedding_compound(fixed)
    for a,l in SEALANT_TAILS:
        squeeze_out(fixed,a,l)
    for a,z,l,d,w in BARREL_SCUFFS:
        scuff(fixed,518,320,rad(a),z,l,d,w)
    # Single-point tooling marks feathered out where the wheel was lifted.
    for a,z,l in SPIRAL_EXITS:
        x=518*rad(a)
        ribbon('Turning | spiral exit',fixed,518,320,(x,z),(x+l,z+1.42),
                 .22,wipe,.038,.023,110)


def lock_end(ball,s):
    # Short floating clearance around the pivot and a spun-over keeper.
    cap=pivot('Damper | safety end',ball,ZERO,(-s*pi/2,0,0))
    lathe('Damper | pivot bush',cap,[(11.6,20.92),(12.2,21.36),
          (12.2,22.18),(11.7,22.88),(8.3,22.88),(8.3,20.92)],washer,36)
    lathe('Damper | lock ring',cap,[(8,22.8),(10,23.15),(10,24.17),
          (9.2,24.42),(6.5,24.42),(6.5,22.8)],burnish,36)
    socket('Damper | retainer',cap,6.29,25.36,titanium,1.22)
    arc('Damper | lock lacquer',cap,11.65,22.81,1.8+s*.7,.35,.31,phos,8)


def knuckles(arm,index):
    # Rubbed corner of bushing and check mark on end of the exposed axle.
    cap=pivot('Clevis | witness plane',arm,ZERO,YPLUS)
    a=(.21,1.95,4.12)[index]
    for j in range(3):
        arc('Clevis | rubbed bush',cap,18.97-j*.59,32.78,a+.116*j,
            .42+.25*index+rng.uniform(-.15,.15),.169+j*.045,
            oil if j==1 else washer,18)
    # Small scrape on one cheek where a socket was withdrawn at an angle.
    if index==0:
        for j in range(3):
            arc('Clevis | wrench track',cap,24.18+.48*j,30.71,-.72+.13*j,
                .75-j*.11,.14 if j else .2,wipe if j else titanium,18)


def pin_trims(end,shock):
    # Neck between piston and end fitting. The relief is on the
    # moving side of the wiper, clear even at full retraction.
    z=-40 if shock else -63
    p=[(15.25,z),(17.3,z),(18.1,z+.35),(18.55,z+1.05),
       (18.55,z+2.7),(18.25,z+3.05,washer),(18.25,z+3.86),
       (18.55,z+4.15),(18.55,z+9.4),(18.24,z+10.1),(17.62,z+10.52),
       (15.2,z+10.52)]
    lathe(('Damper' if shock else 'Swivel')+' | locking collar',end,p,ground,48)
    bush(('Damper' if shock else 'Swivel')+' | spacer',end,16,z+8,z+12,washer,.34,40)
    lathe(('Damper' if shock else 'Swivel')+' | keeper spring',end,
          [(18.08,z+2.89),(18.67,z+3.12),(18.83,z+3.64),
           (18.52,z+3.99),(18.08,z+3.92)],seat_alloy if shock else phos,40)
    if not shock:
        # Three small punch marks on the ground rim.
        for a in (rad(31),rad(151),rad(271)):
            socket_axis=pivot('Swivel | spanner',end,polar(18.5,a,z+6.66),(0,pi/2,a))
            bush('Swivel | spanner ring',socket_axis,1.87,-.45,.39,washer,.14,14,1.1)
            bush('Swivel | spanner',socket_axis,1.15,.09,.14,black,.01,14)


def faced_nut(label,parent,r,lo,hi,bore,finish,angle):
    """Turned chamfer across milled flats, with a small arris left on
    the six corners. Circular bore, spotfaced both sides."""
    key=('nut',r,lo,hi,bore,finish)
    if key not in k.cache:
        vv=[]; ff=[]; ii=[]
        tt=[0,.034,.17,.36,.5,.64,.83,.966]
        n=6*len(tt)
        for j in range(n):
            u=tt[j%len(tt)]
            theta=(j//len(tt)+u)*pi/3
            w=r*cos(pi/6)/cos((u-.5)*pi/3)
            if u==0: w-=.18
            h=(w-r*.822)*.56
            # Inner wall and countersink, back face, shoulder, flats,
            # outside break, turned face, small bevel into the bore.
            prof=[(bore,lo+.5),(bore+.43,lo),(r*.822,lo),(w-.24,lo+h),
                  (w,lo+h+.4),(w,hi-h-.39),(w-.24,hi-h),
                  (r*.822,hi),(bore+.58,hi),(bore,hi-.48)]
            for ri,z in prof: vv.append(mm(polar(ri,theta,z)))
        m=len(prof)
        for j in range(n):
            for u in range(m):
                a=j*m;b=((j+1)%n)*m;v=(u+1)%m
                ff.append((a+u,b+u,b+v,a+v))
                ii.append([3,0,1,1,0,1,1,2,1,3][u])
        me=k._geo(label,vv,ff,finish,True)
        for mat in (burnish,mill,hard):me.materials.append(mat)
        me.polygons.foreach_set('material_index',ii)
        me.set_sharp_from_angle(angle=rad(21))
        k.cache[key]=me
    return k._obj(label,k.cache[key],ZERO,(0,0,angle),parent)

def rolled_thread(arm):
    pitch=1.5875
    n=40
    count=6*n
    vv=[];ff=[];ii=[]
    for i in range(count):
        a=tau*i/n
        w=min(1,i/17,(count-i)/31)
        for j,(r,d) in enumerate(((14.7,0),(15.74,.55),(15.74,.89),(14.7,1.48))):
            vv.append(mm(polar(14.7+(r-14.7)*w,a,-44.9+pitch*i/n+d)))
            if j and i:
                t=i*4+j
                ff.append((t-5,t-1,t,t-4))
                ii.append((0,1,0)[j-1])
    o=k.mesh('Capture strut | rolled thread',vv,ff,steel,arm,True)
    o.data.materials.append(ground)
    o.data.polygons.foreach_set('material_index',ii)
    o.data.set_sharp_from_angle(angle=rad(22))


def witness_tab(eye,az,i):
    # The small stripe is applied after torqueing, across two surfaces.
    # Broken edges and a darker core where the compound pooled.
    a=az+rad(150) if i==0 else az+rad(210)
    tab=pivot('Capture strut | inspection',eye,ZERO,(0,0,a))
    vv=[];ff=[];idx=[]
    profile=[(19.1,-58,.31),(19.09,-57.61,.68),(19.09,-56.55,1.21),
             (19.09,-55.25,1.02),(19.09,-54.15,1.03),(18.66,-53.58,.93),
             (18.17,-53.06,1.31),(17.79,-53.05,1.37),(17.78,-52.45,1.2),
             (17.78,-51,1.13),(17.78,-50,1.2),(17.78,-48.2,.92),
             (17.78,-47.67,.77),(17.78,-47.45,.21)]
    for k0,(r,z,w) in enumerate(profile):
        offset=1.44+i*.82+.095*sin(k0*.83+i)
        for j,t in enumerate((-1,-.74,0,.84,1)):
            y=offset+w*t
            x=(sqrt(r*r-y*y) if k0<7 else r)+.19*(1-t*t)+rng.uniform(.008,.062)
            # The turn onto the nut spans only a few hundredths of
            # a mm. Preserve the section ordering across that break.
            spread=.002 if k0 in (6,7) else .074
            vv.append(mm((x,y,z+rng.uniform(-spread,spread))))
            if j and k0:
                m=k0*5+j
                ff.append((m-6,m-5,m,m-1))
                idx.append(0 if j in (2,3) else 1)
    mark=k.mesh('Capture strut | lacquer bridge',vv,ff,lacquer,tab,True)
    mark.data.materials.append(foil)
    mark.data.polygons.foreach_set('material_index',idx)

def drag_sleeve(arm,i):
    # Ground band at the lower eye and a hexagonal adjusting nut.
    lathe('Capture strut | lock collar',arm,[(14,-67),(18.7,-67),
          (19.27,-66.5),(19.36,-64),(18.88,-63.42),
          (18.75,-61.22,hard),(18.75,-59.83),(19.08,-59.31),
          (19.08,-54.2),(18.15,-53.1),(14,-53.1)],alloy,48)
    az=(.18,-.24,.096)[i]
    faced_nut('Capture strut | adjusting nut',arm,20.5,-53.16,-44.5,14.54,mill,az)
    bush('Capture strut | check washer',arm,17.65,-44.57,-42.65,washer,.43,36,14.15)
    rolled_thread(arm)
    if i!=1: witness_tab(arm,az,i)


def leg(fixed,moving,i):
    rot=(0,0,rad(-90)+i*tau/N_ARMS)
    anchor=pivot('Tripod | bed %d'%(i+1),fixed,ZERO,rot)
    carriage=pivot('Tripod | spider %d'%(i+1),moving,ZERO,rot)
    wire=service_loop(carriage,i)
    strut,loom=capture(carriage,i)
    swivel=piston(anchor,TRUNNION,'Swivel')
    clevis(swivel[2],i)
    knuckles(swivel[2],i)
    shock=damper(anchor,carriage)
    return strut,swivel,shock,wire,loom


def solve(rig,f,tip,foot,travel,shock):
    body,mid,end=rig
    d=V(tip)-V(foot)
    d.z-=travel
    body.rotation_euler.y=atan2(d.x,d.z)
    body.keyframe_insert('rotation_euler',index=1,frame=f)
    mid.location.z=(.5*d.length+(89 if shock else 67.75))*.001
    end.location.z=d.length*.001
    for part in [mid,end]:
        part.keyframe_insert('location',index=2,frame=f)


def actuate(sid,middle,legs,catches,hooks,shoes):
    actors=[middle,*catches,*hooks,*shoes]
    for i,(strut,swivel,shock,wire,loom) in enumerate(legs):
        actors.extend((strut,*swivel,*shock))
        flex_keys(sid,i,wire)
        if loom: flex_keys(sid,i+3,loom)
    for o in actors: o.animation_data_clear()
    # The toggles spring out in the last 2.5 mm of seating. The rim
    # pawls finish three frames of travel at LOCK. For S6 both stay
    # closed through the outward spring stroke and subsequent coast.
    closed=(sid=='S6')
    times=range(START_KEY,END_KEY+1) if sid=='S5' else (START_KEY,END_KEY)
    for f in times:
        frac=base.retract(f) if sid=='S5' else float(closed)
        travel=TRAVEL*frac
        t=(f-base.CAPTURE)/base.FPS
        take=base.ease((f-base.CAPTURE+2)/2) if sid=='S5' else float(closed)
        lock=base.ease((f-base.LOCK+3)/3) if sid=='S5' else float(closed)
        middle.location.z=-.5*travel*.001
        middle.keyframe_insert('location',index=2,frame=f)
        for h in hooks:
            h.rotation_euler.y=rad(-67*(1-lock))
            h.keyframe_insert('rotation_euler',index=1,frame=f)
        for i,c in enumerate(catches):
            follow_seat(shoes[i],i,sid,f)
            c.rotation_euler.y=rad(-7*(1-take))
            c.keyframe_insert('rotation_euler',index=1,frame=f)
        for i,(strut,swivel,shock,wire,loom) in enumerate(legs):
            # Strut length is invariant. Small differential angular give
            # as the three snubbers absorb the axial impulse.
            phi=LINK_SWEEP*frac
            if sid=='S5' and t>=0:
                phi+=rad(.67-.10*i)*exp(-t*5)*sin(t*(17+i))
                # Smaller elastic return of the three rod ends. Each
                # endpoint is solved at this angle before the ram keys.
                phi+=rad(.275-.021*i)*exp(-t*3.42)*sin(t*(39+2.45*i))
            dx,y,dz=V(AXLE)-V(HUB)
            knee=(HUB[0]+dx*cos(phi)+dz*sin(phi),0,HUB[2]-dx*sin(phi)+dz*cos(phi))
            strut.rotation_euler.y=atan2(dx,dz)+phi
            strut.keyframe_insert('rotation_euler',index=1,frame=f)
            solve(swivel,f,knee,TRUNNION,travel,False)
            solve(shock,f,GUIDE_EYE,SHOCK_FOOT,travel,True)
    for o in actors: base.linear(o)


def build():
    global k,rng
    rng=random.Random(SEED)
    k=shared._Kit('PROBE_CSM')
    k.collection=base.collection('PROBE')
    original=list(k.collection.objects)
    fixed=pivot('Active plane',base.part('CSM.CM'),(0,0,base.NOSE*1000))
    moving=base.part('CSM.Probe')
    finishes()
    collar(fixed)
    barrel_finish(fixed)
    hatch(fixed)
    hooks=locks(fixed)
    middle=core(fixed,moving)
    catches=head(moving)
    shoes=[toe_follower(c) for c in catches]
    proof_marks(moving)
    legs=[leg(fixed,moving,i) for i in range(N_ARMS)]
    @base.on_shot
    def animate(sid):
        actuate(sid,middle,legs,catches,hooks,shoes)
    # Retain the shared pivots and names for the shot registry.
    for o in original:
        if o.type!='EMPTY': o.hide_render=True

def measure_contacts():
    """Optional assembly QA after base.setup_shot('S5') or ('S6').
    The base trajectory owns the shared pivots. Measure without re-keying.
    Not registered as a callback and never run during rendering."""
    from closeup import contact
    scene=bpy.context.scene
    sid=scene.get('shot_id')
    if sid not in ('S5','S6'):
        raise ValueError('Select docking or extraction to measure contact')
    ranges=(base.CAPTURE,base.LOCK) if sid=='S5' else (1,1)
    lm=base.part('LM.Ascent')
    pilot=base.collection('PROBE').objects['PROBE_CSM.Probe head | crowned pilot']
    collar=base.collection('PROBE').objects['PROBE_CSM.Docking collar | active']
    errors=[]
    for obj,point,goal,first in [
          (pilot,V((0,0,shared.CSM_PROBE_EXTENSION)),V((0,0,base.WELL)),ranges[0]),
          (collar,V((.465,0,0)),base.DOCK_ROT@V((.465,0,0))+V((0,0,base.DOCK)),ranges[1])]:
        error=contact.measure(obj,lm,(first,scene.frame_end),point,goal)*1000
        print('CLOSEUP measure %s -> %s  %s f%d-%d  largest error %.4f mm' %
              (obj.name,lm.name,sid,first,scene.frame_end,error))
        errors.append(error)
    return errors
