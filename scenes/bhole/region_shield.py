"""TERN | Correlator thermal guard. All coordinates below are relative to base.SHIELD.
+Y looks at the disc. XZ polar bearings run from the bow through dorsal.
Built meshes only. No per-frame procedures, external files or viewport dependencies.
"""
import random
from math import sin, cos, pi, radians as rad, sqrt, exp
import bpy
from mathutils import Vector as V
import base

SEED = 27211
C = V(base.SHIELD)
R = base.SHIELD_R
FOOT = V(base.SHIELD_FOOT) - C
LIGHT = V(base.SHIELD_LIGHT) - C
Y = V((0, 1, 0))
X = V((1, 0, 0))
Z = V((0, 0, 1))
TAU = 2*pi
N_FLATS = 12
TURN = rad(6)
SHELL = .68
GAP = .38
BACK = -GAP-.15
# Staggered courses, in installation order, core outwards. IDs start at 0.
COURSES = (4, 8, 12, 15, 19, 24)
BREAKS = (.08, 2.48, 4.86, 7., 9.36, 11.45, R-.25)
PHASE = (32, 12, -4, 8, -2, 6)
FLATS = (0.,.05,.39,.55,.93,.75,0.)
NEW = {(2, 3), (3, 8)}
SCARS = {(1, 2), (1, 6), (2, 5), (3, 2), (3, 12), (4, 7)}
CHIPS = {(2, 9), (3, 6), (5, 13)}
PITS = {(1, 3), (2, 2), (3, 11)}
FIRE = {(1, 4), (2, 1), (3, 9), (4, 15)}
# Incidence and sub-surface bond failures, in the plane of the carrier.
# (x,z, semi-axes, bearing, surviving fraction delta). Both sides of an
# expansion joint see this field. No marks following a flow or a down vector.
HOT_SPOTS = (
    (-1.56, .94, 3.08, 1.86, -.42, -.114), (-2.7, 2.8, .87, 1.26, .15, -.171),
    (-2.2, 4.2, 1.3, 1.9, -.61, -.092), (.11, 4.7, .74, 1.51, .51, .125),
    (3.28, 5.89, 1.14, 2.18, -.93, -.149), (4.15, 7.03, .91, 2.08, -.84, -.181),
    (5.26, 8.45, .84, .89, .76, -.187), (10.35, 4.03, 1.95, .87, -.38, -.266),
    (8.93, -1.95, 2.68, 1.35, .29, .14), (5.16, -5.47, 2.17, 1.25, -.85, -.164),
    (1.64, -2.79, 1.86, .74, .55, .135), (1.35, -9.67, 2.16, 1.54, .24, .2),
    (-4., -7.85, 1.8, 2.43, -.31, -.178), (-5.84, -9.13, .89, 1.37, -.29, -.132),
    (-9.6, .72, .93, 1.96, .38, -.223), (-8.65, 5.91, 1.01, 2.19, -.19, .167))
FIRING = {(0,0): .064, (1,7): -.076, (2,7): .081, (3,0): -.133, (3,4): .069,
          (4,12): -.163, (5,2): .103, (5,19): -.215}
N_FEET = 6
# Four quadrants have fitted lifting inserts; other stations are capped.
PINS = (15, 70, 74, 105, 160, 164, 181, 234, 251, 255, 299, 344,
        8, 29.5, 42.8, 101, 119.5, 149, 175, 195, 222.5, 269.5, 286, 349, 329)
REPAIR = 5
N_CREASES = 12
CRUSHED = (5, 8)
SENTINELS = (49, 140, 230, 319)
OFFSET_SLEEVE = 1
INDEX_STATIONS = (58.5, 135, 209, 313)
PENETRATIONS = (34, 137, 203, 327)
# x, z, x width, z width, y depth
BOXES = ((-2.25, .05, 1.78, 2.84, 1.66), (-.04, -.026, 2.08, 2.77, 2.2),
         (2.25, .14, 1.83, 2.43, 1.71))
N_LINES = 2
PITS_PER_GROUP = (0,15,12,8)
CHIP_SAMPLES = 12
COVER_RES = 24
POWER = 910
DIFFUSER = 3
LAMP_TILT = 6.4
LAMP_CONE = 60.
LAMP_KEYS = ((-15,-52.5), (125,-36.5), (168,-36.9))
PREFIX = 'SHIELD_'


def polar(r, a, y=0.):
    return V((r*cos(a), y, r*sin(a)))


def edge(a):
    """Clipped flats with a second cut across each corner."""
    da = (a - TURN + pi/N_FLATS) % (2*pi/N_FLATS) - pi/N_FLATS
    return min(R*cos(pi/N_FLATS)/cos(da), R*.992/cos(pi/N_FLATS-abs(da)))


def mat(tag, color, metal=0., rough=.38, emit=0.):
    m = bpy.data.materials.new(PREFIX + ('EMIT_' if emit else '') + tag)
    m.diffuse_color = (*color, 1.)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    for k, v in [('Base Color', (*color,1.)), ('Metallic', metal), ('Roughness',rough)]:
        b.inputs[k].default_value = v
    if emit:
        b.inputs['Emission Color'].default_value = (*color,1)
        b.inputs['Emission Strength'].default_value = emit
        m.cycles.emission_sampling = 'NONE'
    return m


def ceramic(m):
    """Dose and texture contrast follow the local firing history. Spray
    follows the block, and four joints have patches of oxidised filler."""
    n,l = m.node_tree.nodes, m.node_tree.links
    b = n.get('Principled BSDF')
    def node(kind, x, y):
        v = n.new('ShaderNode'+kind)
        v.location = (x,y)
        return v
    attr = node('Attribute',-1380,650)
    attr.attribute_name = 'SHIELD_dose'
    t = node('TexCoord', -1700, 30)
    depth=node('Attribute',-1060,625)
    depth.attribute_name='SHIELD_anneal'
    spray=node('Attribute',-1900,-520)
    spray.attribute_name='SHIELD_pass'
    fac = None
    for j,(scale,gain) in enumerate(((.321,.328),(1.37,.361),(1.,.296),(5.9,.363))):
        noise = node('TexNoise',-1450,140-j*410)
        l.new(spray.outputs['Vector'] if j==2 else t.outputs['Object'],noise.inputs['Vector'])
        if j==2:
            noise.inputs['Distortion'].default_value=.19
        noise.inputs['Scale'].default_value=scale
        noise.inputs['Detail'].default_value=4.
        noise.inputs['Roughness'].default_value=.65
        add = node('Math',-1200+175*j,350)
        add.operation='MULTIPLY_ADD'
        l.new(noise.outputs['Fac'],add.inputs[0])
        add.inputs[1].default_value=gain
        if fac is None:
            add.inputs[2].default_value=-.674
        else:
            l.new(fac,add.inputs[2])
        fac=add.outputs[0]
    # Intact faces retain broad clean islands. The heat-affected zone by
    # each joint has a much finer and more uneven transition into the glaze.
    level=node('Math',-655,520)
    level.operation='MULTIPLY_ADD'
    l.new(depth.outputs['Fac'],level.inputs[0])
    l.new(fac,level.inputs[1])
    l.new(attr.outputs['Fac'],level.inputs[2])
    fac=level.outputs[0]
    ramp = node('ValToRGB', -455,330)
    l.new(fac,ramp.inputs[0])
    cr = ramp.color_ramp
    cr.elements.remove(cr.elements[1])
    # The old sintered surface only reaches light grey, even at the cold edge.
    # Exposed bond material, smoked oxide, umber traces, then intact ceramic.
    for i,(s,c) in enumerate(((.055,(.015,.016,.019)),(.195,(.036,.038,.044)),
              (.317,(.058,.056,.057)),(.396,(.084,.076,.069)),(.518,(.119,.098,.08)),
              (.665,(.154,.143,.136)),(.804,(.199,.205,.213)),(1.,(.268,.277,.288)))):
        e = cr.elements.new(s) if i else cr.elements[0]
        e.position=s
        e.color=(*c,1)
    # Thin oxidised margins occur only at four compromised interfaces.
    oxide = node('Attribute', -455,665)
    oxide.attribute_name='SHIELD_frit'
    mix = node('MixRGB', -125,490)
    l.new(oxide.outputs['Fac'], mix.inputs[0])
    l.new(ramp.outputs[0],mix.inputs[1])
    mix.inputs[2].default_value=(.166,.078,.034,1)
    # At maximum dose the coating is gone. Fractured graphite remains
    # patchy even where the temperature response has saturated.
    flake = node('Math',-915,-440)
    flake.operation='MULTIPLY_ADD'
    flake.use_clamp=True
    l.new(noise.outputs['Fac'],flake.inputs[0])
    flake.inputs[1].default_value=3.6
    flake.inputs[2].default_value=-1.57
    carbon = node('MixRGB',-353,-219)
    l.new(flake.outputs[0], carbon.inputs[0])
    carbon.inputs[1].default_value=(.012,.013,.017,1.)
    carbon.inputs[2].default_value=(.046,.044,.042,1.)
    mask=node('MapRange',-386,-529)
    mask.inputs['From Min'].default_value=-.068
    mask.inputs['From Max'].default_value=.139
    l.new(fac,mask.inputs[0])
    surface=node('MixRGB',-58,182)
    l.new(mask.outputs['Result'],surface.inputs[0])
    l.new(carbon.outputs[0],surface.inputs[1])
    l.new(mix.outputs[0],surface.inputs[2])
    l.new(surface.outputs[0],b.inputs['Base Color'])
    rm=node('MapRange',-600,-8)
    l.new(fac,rm.inputs[0])
    rm.inputs['To Min'].default_value=.453
    rm.inputs['To Max'].default_value=.781
    l.new(rm.outputs['Result'],b.inputs['Roughness'])
    bmp=node('Bump',-580,-390)
    l.new(noise.outputs['Fac'],bmp.inputs['Height'])
    bmp.inputs['Strength'].default_value=.42
    bmp.inputs['Distance'].default_value=.012
    l.new(bmp.outputs['Normal'],b.inputs['Normal'])


def microfinish(key, scale, stain, scatter, relief):
    """Only for finishes large enough for a glint to move across them in S2."""
    m=M[key]
    n,l=m.node_tree.nodes,m.node_tree.links
    bs=n.get('Principled BSDF')
    tex=n.new('ShaderNodeTexCoord')
    tex.location=(-1120,20)
    grain=n.new('ShaderNodeTexNoise')
    grain.location=(-870,30)
    l.new(tex.outputs['Object'],grain.inputs['Vector'])
    grain.inputs['Scale'].default_value=scale
    grain.inputs['Roughness'].default_value=.64
    grain.inputs['Detail'].default_value=3.
    rough=n.new('ShaderNodeMapRange')
    rough.location=(-532,36)
    low=bs.inputs['Roughness'].default_value
    rough.inputs['From Min'].default_value=.23
    rough.inputs['From Max'].default_value=.77
    rough.inputs['To Min'].default_value=low-scatter
    rough.inputs['To Max'].default_value=low+scatter
    l.new(grain.outputs['Fac'],rough.inputs[0])
    l.new(rough.outputs['Result'],bs.inputs['Roughness'])
    if stain:
        mix=n.new('ShaderNodeMixRGB')
        mix.location=(-525,329)
        for i,power in ((1,1.-stain),(2,1.+stain)):
            mix.inputs[i].default_value=(*(x*power for x in m.diffuse_color[:3]),1.)
        l.new(grain.outputs['Fac'],mix.inputs[0])
        l.new(mix.outputs[0],bs.inputs['Base Color'])
    if relief:
        bump=n.new('ShaderNodeBump')
        bump.location=(-490,-287)
        bump.inputs['Distance'].default_value=relief
        bump.inputs['Strength'].default_value=.37
        l.new(grain.outputs['Fac'],bump.inputs['Height'])
        l.new(bump.outputs['Normal'],bs.inputs['Normal'])


def palette():
    global M
    M = dict(oxide=mat('Fired_alumina',(.4,.31,.22),.045,.67),
             bone=mat('Porcelain',(.57,.556,.52),.06,.51),
             glaze=mat('Gap_glaze',(.234,.185,.134),.2,.52),
             chalk=mat('Untarnished',(.62,.624,.653),.14,.54),
             ash=mat('Bondcoat',(.117,.089,.068),.32,.6),
             edge=mat('Carbon_felt',(.135,.126,.121),.09,.69),
             carbon=mat('Carbon_carbon',(.032,.035,.041),.32,.45),
             bronze=mat('Tempered',(.289,.149,.071),.58,.44),
             ni=mat('Nickel',(.54,.56,.58),.72,.28),
             silver=mat('Silver',(.74,.717,.68),.69,.225),
             alloy=mat('Anodized',(.406,.408,.42),.51,.36),
             cloth=mat('Silica_fabric',(.716,.725,.741),.04,.662),
             braid=mat('Aluminised_braid',(.633,.641,.683),.52,.28),
             collar=mat('Darkened_alloy',(.237,.205,.168),.49,.386),
             ti=mat('Titanium',(.18,.16,.144),.66,.32),
             jacket=mat('Ceramic_sleeve',(.393,.38,.355),.12,.46),
             blanket=mat('Pressfoil',(.31,.307,.357),.59,.41),
             frost=mat('MLI_weave',(.648,.642,.633),.224,.52),
             film=mat('MLI',(.627,.643,.692),.79,.22),
             amber=mat('Polyimide',(.591,.276,.056),.56,.315),
             dark=mat('Socket',(.022,.024,.027),.15,.62),
             lens=mat('Sentinel_glass',(.021,.043,.058),.53,.105),
             lamp=mat('Spine_check',(1.,.535,.22),.08,.31,DIFFUSER))
    ceramic(M['oxide'])
    microfinish('edge',2.72,.92,.115,.027)
    microfinish('jacket',1.62,.31,.16,.007)
    microfinish('ti',3.14,.28,.086,.006)
    microfinish('collar',2.34,.38,.113,.005)
    microfinish('alloy',2.02,.073,.107,0.)
    microfinish('film',5.1,.08,.108,.032)
    microfinish('frost',8.1,.185,.11,.017)
    microfinish('blanket',3.18,.194,.093,.016)


class Part:
    """Batch by service unit; explicit edge profiles keep evaluated cost predictable."""
    def __init__(self, name):
        self.name=PREFIX+name
        self.v, self.f, self.ids, self.mats, self.smooth, self.dose = [],[],[],[],[],[]
        self.anneal=[]
        self.spray=[]
        self.frit=[]

    def vert(self,p,dose=0.,anneal=0.,spray=None,frit=0.):
        self.anneal.append(anneal)
        if spray is not None:
            self.spray.extend(spray)
            self.frit.append(frit)
        self.v.append(tuple(p))
        self.dose.append(dose)
        return len(self.v)-1

    def face(self,f,m,smooth=False):
        if m not in self.mats:
            self.mats.append(m)
        self.f.append(f)
        self.ids.append(self.mats.index(m))
        self.smooth.append(smooth)

    def zip(self,lo,hi,m,smooth=False,reverse=False,closed=True):
        for i in range(0 if closed else 1,len(lo)):
            f = (lo[i-1],lo[i],hi[i],hi[i-1])
            self.face(f[::-1] if reverse else f,m,smooth)

    def rod(self,p,q,r,m,n=12,r2=None):
        p,q=V(p),V(q)
        w=(q-p).normalized()
        u=w.orthogonal().normalized()
        v=w.cross(u)
        self.lathe(p,w,u,v,((0,r),((q-p).length,r if r2 is None else r2)),m,n)

    def lathe(self,p,w,u,v,steps,m,n=16,caps=True):
        # u cross v = w. Optional third item overrides the material reached.
        dirs=[u*cos(i*TAU/n)+v*sin(i*TAU/n) for i in range(n)]
        for j,st in enumerate(steps):
            ring=[self.vert(p+st[0]*w+st[1]*d) for d in dirs]
            if j:
                self.zip(last,ring,st[2] if len(st)>2 else m,n>=10 and abs(st[0]-steps[j-1][0])>.002)
            else:
                first=ring
            last=ring
        if caps:
            self.face(first[::-1],m)
            self.face(last,m)

    def box(self,p,dims,m,a=0.,bevel=0.):
        x,h,z=[.5*d for d in dims]
        p=V(p)
        u,v=polar(1,a),polar(1,a+pi/2)
        b=min(bevel,x*.48,z*.48,h*.66)
        prof=[(-h,0),(h,0)] if not b else [(-h,b),(-h+b,0),(h-b,0),(h,b)]
        for j,(dy,o) in enumerate(prof):
            w,d=x-o,z-o
            k=b-o*.59
            pts=((-w,-d),(w,-d),(w,d),(-w,d)) if not b else (
                (-w+k,-d),(w-k,-d),(w,-d+k),(w,d-k),(w-k,d),(-w+k,d),(-w,d-k),(-w,-d+k))
            ring=[self.vert(p+dx*u+dy*Y+dz*v) for dx,dz in pts]
            if j:
                self.zip(last,ring,m,reverse=True)
            else:
                self.face(ring,m)
            last=ring
        self.face(last[::-1],m)

    def done(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for key in self.mats:
            me.materials.append(M[key])
        me.polygons.foreach_set('material_index', self.ids)
        me.polygons.foreach_set('use_smooth', self.smooth)
        if 'oxide' in self.mats:
            attr=me.attributes.new('SHIELD_dose','FLOAT','POINT')
            attr.data.foreach_set('value',self.dose)
            attr=me.attributes.new('SHIELD_anneal','FLOAT','POINT')
            attr.data.foreach_set('value',self.anneal)
            attr=me.attributes.new('SHIELD_pass','FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',self.spray)
            attr=me.attributes.new('SHIELD_frit','FLOAT','POINT')
            attr.data.foreach_set('value',self.frit)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        col.objects.link(ob)
        ob.location=C
        return ob


def rim_profile(name,profile,close=False):
    part=Part(name)
    angles=[TURN+TAU*i/(N_FLATS*20) for i in range(N_FLATS*20)]
    rng=random.Random(SEED+999)
    fatigue=[rng.uniform(-.012,.012)+.008*sin(8*a)+.006*sin(17*a) for a in angles]
    loops=[]
    for j,(y,cut,m) in enumerate(profile):
        ring=[]
        for i,a in enumerate(angles):
            small=fatigue[i] if name=='Tungsten_lip' else 0.
            ring.append(part.vert(polar(edge(a)-cut+small*(1 if j<5 else .23),a,y+small*.54)))
        if j: part.zip(loops[-1],ring,m,reverse=True)
        loops.append(ring)
    if close:
        part.zip(loops[-1],loops[0],profile[0][2],reverse=True)
    else:
        part.face(loops[0],profile[0][2])
        part.face(loops[-1][::-1],profile[-1][2])
    return part.done()


def sandwich():
    rim_profile('Insulator',[(0,.182,'carbon'),(.039,.058,'ti'),(.074,.004,'ni'),
              (.133,.004,'carbon'),(.165,.009,'jacket'),(.438,.029,'edge'),
              (.46,.038,'carbon'),(.505,.048,'carbon'),(.548,.065,'ash')])
    rim_profile('Tungsten_lip',[(.483,.116,'carbon'),(.513,.023,'ti'),(.541,0,'carbon'),
                (.589,0,'jacket'),(.662,.118,'jacket'),(.672,.218,'jacket'),(.572,.222,'ash')],True)
    rim_profile('Vent_screen',[(BACK,1.01,'blanket'),(BACK+.045,.941,'ti'),
                (-GAP-.025,.921,'ni'),(-GAP,.93,'carbon')])


def impact_craters(rng,j):
    """Two larger impact spots and satellite pits, in local tile coordinates."""
    spots=[]
    # Each impact produced a different distribution of re-fused droplets.
    rnd=random.Random(SEED+281*j)
    du,dv,ru,rv={1:(-.061,.007,1.03,1.2),2:(.081,-.111,.86,.97),
                 3:(-.097,.101,.78,.89)}[j]
    for k in range(PITS_PER_GROUP[j]):
        if k<7:
            u,v,s=rng.random(),rng.random(),rng.random()
        else:
            u,v,s=rnd.random(),rnd.random(),rnd.random()
        if k==0:
            spots.append((.515+du,.528+dv,(.064+.037*s)*ru,.092*rv))
        elif k==1:
            spots.append((.424+du,.408+dv,.046*ru,(.056+.021*s)*rv))
        else:
            r=(.014+.023*s)*ru
            spots.append((.315+u*.393+.47*du,.255+v*.524+.36*dv,r,1.41*r))
    return spots


def decay(code,u,v,heat,y,craters,fracture):
    """Raised fusion lip around secondary pits and brittle, triangular edge loss.
    Alter both the surviving coating fraction and the actual thickness."""
    j,i=code
    micro=.5*sin(137*u+51*v)+.36*cos(121*v-77*u)+.14*cos(256*u+v)
    for a,b,ra,rb in craters:
        rr=sqrt(((u-a)/ra)**2+((v-b)/rb)**2)+micro*.29
        if rr<2.4:
            depth=max(0,min(1,(1.1-rr)*2.1))
            fused=exp(-37*(rr-1.16)**2)
            heat=heat*(1.-depth)+.04*depth+.39*fused-.108*exp(-1.5*rr)
            y-=.067*depth-.028*fused
    if code in CHIPS:
        index=min(len(fracture)-1,int(3.96*u*len(fracture)))
        cut=u*(1.5 if j==3 else .89)+1.-v+.035*micro-(.216 if j==5 else .253)+fracture[index]
        a=min(1.,max(0.,-cut*36))
        y-=a*(.094+.022*micro)
        if j in (3,5) and cut<-.059:
            # At the worst points the ceramic flakes right down to
            # the carbon bed. Keep the internal web and carrier intact.
            y=.552+.006*abs(micro)
        heat+=.358*exp(-1800*(cut-.022)**2)
        heat=heat*(1-a)+(.098+.09*micro)*a
    if code in SCARS or code in FIRE:
        # Blistered glaze at the hot joint. Never propagate the mark downwind.
        width=.074+.045*sin(22*v+i)+.056*sin(13*v+j)+.029*micro
        pit=max(.0,min(1,(width-u)*31))
        y-=.041*pit
        heat-=.185*pit
        heat+=(.263+.118*micro)*exp(-1650*(u-width-.014)**2)
        if code in FIRE:
            browning=exp(-3.8*u-1.62*v)
            heat=heat*(1.-browning)+(.506+.049*micro)*browning
    return max(y,.551),heat


def exposure_map(x,z):
    # Uneven fronts follow the local sinter. A narrow band of cracked
    # material can lie between two much broader regions of intact oxide.
    sx=x+.212*sin(2.68*z+x)+.135*sin(3.27*z-1.7*x)
    sz=z+.243*sin(1.61*x-1.13*z)+.106*cos(2.45*x+1.73*z)
    total=0.
    for cx,cz,w,h,t,gain in HOT_SPOTS:
        u,v=sx-cx,sz-cz
        if abs(u)>2.*max(w,h) or abs(v)>2.*max(w,h): continue
        r2=((u*cos(t)+v*sin(t))/w)**2+((v*cos(t)-u*sin(t))/h)**2
        total+=gain*exp(-1.18*r2)
    return total


def tiles():
    """Separate fitted blocks with eased shoulders. Angular gaps measured as lengths."""
    rng=random.Random(SEED)
    pin=Part('Central_bond_pin')
    key=Part('Recoat_keys')
    for j,count in enumerate(COURSES):
        course=Part('Oxide_course_%02d'%(j+1))
        phase=rad(PHASE[j])
        stops=[phase+TAU*(i+rng.uniform(-.078,.078))/count for i in range(count)]
        stops.append(stops[0]+TAU)
        for i in range(count):
            code=(j,i)
            lo,hi=stops[i:i+2]
            worn=code in SCARS
            new=code in NEW
            y=SHELL+rng.uniform(-.022,.016)+(.037 if new else 0.)
            drift=rng.uniform(-.081,.086)*(.54 if j==0 else 1)+FIRING.get(code,0.)
            chamfer=rng.uniform(.024,.05)
            joint=rng.uniform(.005,.012)
            if i%5==1: joint=.018
            na=max(12,int((hi-lo)*BREAKS[j+1]/.24))
            def coords(u,v):
                near,far=BREAKS[j:j+2]
                a=lo+(hi-lo)*u
                r=near+(far-near)*v
                # Some cutouts are formed over the carrier flats. Joints follow
                # the flats more strongly as we approach the polygonal lip.
                extra=edge(a)-R
                r+=(extra+.185)*((1-v)*FLATS[j]+v*FLATS[j+1])
                if j==len(COURSES)-1: r+=v*extra
                return r,a
            if new:
                # Repairs carry mechanical retention in addition to the bond.
                # Inboard insert has a second key at the fractured end.
                locks=((.186,.264),(.719,.831),(.747,.207)) if j==2 else ((.176,.811),(.724,.168))
                for k,(su,sv) in enumerate(locks):
                    distance,bearing=coords(su,sv)
                    p=polar(distance,bearing,y)
                    r=.135 if k==0 else .102
                    key.lathe(p,Y,X,-Z,[(-.042,r+.04),(.012,r+.032),
                            (.037,r,'ash'),(.064,r-.011,'jacket' if j==3 else 'ti')],'carbon',10)
                    key.rod(p+.059*Y,p+.074*Y,r*.5,'collar' if k==0 else 'dark',6)
            # Increased control near the edges to pick up the heat-affected bond.
            us=[0,.014,.037,.077]+[k/na for k in range(2,na-1)]+[.923,.963,.986,1]
            vs=[0,.024,.058,.106,.22,.43,.64,.8,.894,.942,.976,1]
            # Additional cuts only around specific damaged blocks.
            fracture,craters=[],[]
            if code in CHIPS:
                fracture=[rng.uniform(-.02,.02) for _ in range(CHIP_SAMPLES)]
                us=sorted(set(us+[k*.016 for k in range(1,19)]))
                vs=sorted(set(vs+[1-k*.017 for k in range(1,18)]))
            if code in PITS:
                craters=impact_craters(rng,j)
                us=[a for a in us if a<.266 or a>.776]+[.27+k*.0124 for k in range(41)]
                vs=[b for b in vs if b<.179 or b>.85]+[.19+k*.0151 for k in range(44)]
                us.sort()
                vs.sort()
            if code in FIRE or worn:
                us=sorted(set(us+[.014*k for k in range(2,14)]))
                vs=[0]+[.028*i for i in range(1,36)]+[1.]
            weathered=bool(craters or code in CHIPS or code in FIRE or worn)
            # Anisotropic thermal spray finish in each block's manufacturing
            # coordinates. The contrast follows firing damage, not gravity.
            axis=1.83*i+2.52*j
            cs,sn=cos(axis),sin(axis)
            grid=[]
            for v in vs:
                row=[]
                for u in us:
                    r,a=coords(u,v)
                    # 6–8 mm of dark seal at the root, widening by the
                    # eased ceramic shoulders. The six blown joints gape.
                    gap=.0065+(.043 if worn else 0)
                    a+=(gap*(1-u)-.009*u)/max(.29,r)
                    r+=joint*(1-2*v)
                    if code in CHIPS:
                        r-=.104*max(0.,(1-u*4.4))*max(0.,4*v-3)
                    d=min(u,1-u,v,1-v)
                    border=d<.001
                    # Frit has pooled on the high side of a few bevels. Most
                    # of each face is the broad flat made by the press.
                    flake=sin(17*v+i+1.6*sin(38*u+12*v))+sin(53*v-29*u-j)*.46
                    q=y-(chamfer*(1+.24*flake) if border else 0)+.013*sin(6*u)*sin(3*v)
                    q+=.008*flake*exp(-23*d)
                    # The bond has let go under one corner. The opposite edge
                    # remains seated. 118 mm over 2.14 m is a 3.15 degree lift.
                    if code==(2,9):
                        q+=.118*v*(1-u)**1.33
                    q+=.0025*cos(13*u+11*v)*sin(12*v-17*u)
                    q-=.014*max(0.,.7-d*6) if worn else 0
                    x,_,z=polar(r,a)
                    # The field follows the offset hot lobe. Neglected coating
                    # failures at dissimilar joints create two darker tongues.
                    dist=sqrt(((x+1.52+.23*(z-.96))*.93)**2+((z-.96)*1.03)**2)
                    dist-=3.53*exp(-.079*(x-3.18)**2-.097*(z-6.93)**2)
                    dist-=2.96*exp(-.068*(x+4.16)**2-.134*(z+6.58)**2)
                    dist+=1.69*exp(-.129*(x-6.36)**2-.112*(z+3.6)**2)
                    dist+=.38*sin(1.05*x-.42*z)+.28*cos(.77*z+.43*x)
                    heat=.207+.647*min(1.,(dist/14.3)**2.13)+exposure_map(x,z)
                    # The unburnt band follows the actual cut edge, narrow at
                    # the shoulder where the long hot arc reaches the perimeter.
                    land=edge(a)-r
                    margin=1.85+.75*sin(3*a+1)+.41*cos(7*a-.9)
                    cool=max(0.,min(1.,1.-(land-.18)/margin))
                    heat+=(.925-heat)*cool*cool*(3-2*cool)
                    # Heat islands on either side of lift points. The centre of each
                    # attachment is capped with a pale plug.
                    if j>=len(COURSES)-2:
                        for k,station in enumerate(INDEX_STATIONS):
                            da=(a-rad(station)+pi)%TAU-pi
                            if abs(da)>.33: continue
                            # One hot socket has lost most of the glaze. On the
                            # other three the pale seats protect a narrow rim.
                            leak=da+.017*sin(4.8*r+k)
                            soak=(.18,.38,.301,.233)[k]
                            heat-=soak*exp(-1.89*(r-11.995)**2-151*leak**2)
                            heat-=.141*exp(-6.1*(r-12.36)**2-91*(da-.053)**2)
                        # Coating over the clamp contacts has faded unevenly.
                        if j==5:
                            heat-=.094*exp(-4.52*(land-.29)**2)*(.58+.42*sin(13*a))
                    heat+=drift-.057*exp(-22*d)
                    # Naturally fractured, bright remnants just back from the
                    # burnt bond. These follow a joint and end short of its ends.
                    fired=.5+.23*flake+.27*cos(5*i+j+4*u-3*v)
                    cinder=.021+.117*fired
                    heat+=cinder*exp(-1070*(d-.031)**2)*(.6 if j==5 else 1)
                    if i%3==1 and j<5:
                        heat-=.128*exp(-8*(1.-v))*(.57+.42*sin(8*u+j))
                    if j==0:
                        heat-=.082*exp(-24*(1.-v))
                    heat-=.048*exp(-17*min(u,1-u))
                    if (j+i)%4==1:
                        heat-=.085*exp(-14*v) * (1-sin(5*u+.5))
                    if worn: heat-=.24*exp(-6*u)*(.76+.47*sin(8*v+i))
                    if code in FIRE: heat-=.294*exp(-3*u-5*v)
                    if new:
                        # Separate refits. The older inboard block is already
                        # browning above a broken heat seal at its lower edge.
                        if j==2:
                            heat=.567+.155*v+.029*drift-.195*exp(-11*d)
                            heat-=.18*exp(-6.4*v-4.2*(u-.4)**2)
                            heat-=.126*exp(-9*u-12*(v-.51)**2)
                        else:
                            heat=.708+.105*v+drift*.4-.261*exp(-14*d)
                            heat-=.233*exp(-4.4*v-3.3*u)
                            heat-=.118*exp(-7.8*(1-u)-12*(v-.33)**2)
                        heat-=.19*sum(exp(-66*(su-u)**2-45*(sv-v)**2) for su,sv in locks)
                    if weathered: q,heat=decay(code,u,v,heat,q,craters,fracture)
                    stress=1.02+.88*exp(-d*13)+(.18 if weathered else 0.)
                    if new: stress*=.95 if j==2 else .51
                    spray=((x*cs-z*sn)*(.51+.13*sn),j*4.35+i,(x*sn+z*cs)*4.74)
                    frit=0.
                    if code in FIRE:
                        frit=(.65+.24*flake)*exp(-7.9*u-3.7*(v-.29)**2)
                        frit+=.31*exp(-16*v-6*u)
                    row.append(course.vert((x,q,z),heat,stress,spray,min(1.,frit)))
                if grid:
                    start=len(course.f)
                    course.zip(grid[-1],row,'oxide',closed=False)
                    if code in CHIPS and j in (3,5) and v>.72:
                        for k in range(start,len(course.f)):
                            if sum(course.v[t][1]<.56 for t in course.f[k])>=3:
                                if 'carbon' not in course.mats: course.mats.append('carbon')
                                course.ids[k]=course.mats.index('carbon')
                grid.append(row)
            # +angle then +radius gives +Y. Wall connects exposed edge to substrate.
            border=grid[0]+[r[-1] for r in grid[1:-1]]+grid[-1][::-1]+[r[0] for r in grid[-2:0:-1]]
            base_loop=[course.vert((course.v[k][0],.543,course.v[k][2]),spray=(0.,0.,0.)) for k in border]
            course.zip(base_loop,border,'carbon' if worn or j<3 else ('ash' if i%4 else 'glaze'))
            course.face(base_loop[::-1],'carbon')
        course.done()
    key.done()
    # Most exposed joint at centre. A worn heat witness over the bond pin,
    # protected by two dissimilar ceramic tabs.
    pin.lathe(Y*.548,Y,X,-Z,[(0,.211),(.144,.243),(.157,.207,'ash'),
                (.176,.137,'ti'),(.19,.119,'carbon')],'carbon',16)
    pin.rod(Y*.735,Y*.752,.071,'collar',6)
    for sign in (-1,1):
        b=polar(sign*.235,rad(27),.683)
        pin.box(b,(.232,.098,.127),'carbon' if sign>0 else 'ash',rad(27),.014)
    pin.done()


def revolved(part, p, w, steps, m='alloy', n=12):
    """Axially stepped fitting about w. Profile entries are (distance,radius[,finish])."""
    w=w.normalized()
    u=w.orthogonal().normalized()
    part.lathe(p,w,u,w.cross(u),steps,m,n)


def hose(part,points,r,m,n=8,steps=2):
    """Formed jacket through a series of clips. Parallel transport through radiused bends."""
    path=[V(p) for p in points]
    for _ in range(steps):
        q=[path[0]]
        for a,b in zip(path,path[1:]):
            q.extend([a.lerp(b,.25),a.lerp(b,.75)])
        path=q+[path[-1]]
    for i,p in enumerate(path):
        axis=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        u=axis.orthogonal().normalized() if not i else (u-axis*u.dot(axis)).normalized()
        v=axis.cross(u)
        ring=[part.vert(p+r*(u*cos(TAU*j/n)+v*sin(TAU*j/n))) for j in range(n)]
        if i: part.zip(last,ring,m,True)
        else: part.face(ring[::-1],m)
        last=ring
    part.face(last,m)


def pad_mesh():
    """One Parker-type thermal break, instanced at six perimeter load points."""
    pad=Part('Foot_01')
    p=V((0,0,0))
    pad.lathe(p,-Y,X,Z,[(-.003,.557),(.025,.564),(.077,.512,'carbon'),
             (.084,.366,'ti'),(.101,.289,'jacket'),(.148,.265,'bone'),
             (.305,.243,'bone'),(.329,.281,'alloy'),(.367,.292,'ti'),
             (.388,.489,'ti'),(.474,.481,'alloy'),(.542,.405,'ti'),
             (.556,.579,'carbon'),(.657,.601,'carbon'),(.684,.493,'ni'),
             (.702,.363,'ni'),(.779,.27,'jacket'),(.948,.234,'bone'),
             (1.003,.248,'ni')],'ti',28)
    for j in range(8):
        a=TAU*j/8
        q=p+polar(.467,a,BACK-.12)
        pad.rod(q-.032*Y,q+.039*Y,.062,'ni',8)
        pad.rod(q-.053*Y,q-.029*Y,.043,'silver',6)
    # Fork pin takes both spherical rod ends. Flat at one end for a tethered lock.
    pad.box(-Y*1.018,(.36,.257,.664),'alloy',bevel=.046)
    revolved(pad,-Y*1.083-X*.26,X,[(0,.09),(.05,.124),(.43,.119),(.484,.091)],'ni',10)
    pad.rod(-Y*1.083-X*.27,-Y*1.083-X*.26,.059,'bronze',6)
    return pad.done()


def feet():
    common=pad_mesh()
    for i in range(N_FEET):
        a=TAU*i/N_FEET
        p=polar(8.9,a)
        if i:
            ob=bpy.data.objects.new(PREFIX+'Foot_%02d'%(i+1),common.data)
            col.objects.link(ob)
        else: ob=common
        ob.location=C+p
        ob.rotation_euler.y=-a
        stays=Part('Bipod_%02d'%(i+1))
        for k in (-1,1):
            b=a+k*pi/N_FEET
            side=1 if sin(b)>0 else -1
            root=FOOT+V((4.25*cos(b),.412,side*1.967))
            if k==1:
                stays.box(root-.3355*Y,(.705,.152,.487),'ti',bevel=.029)
                stays.box(root-.137*Y,(.617,.272,.416),'alloy',bevel=.036)
                stays.rod(root-.21*Y-.323*X,root-.21*Y+.323*X,.094,'ni')
                for dx in (-.274,.274):
                    for dz in (-.179,.179):
                        t=root+X*dx+Z*dz-.279*Y
                        stays.rod(t,t+.081*Y,.043,'silver',6)
            root+=X*(.16*k*side)
            tip=p-1.114*Y+polar(.206,a+pi/2)*k
            delta=tip-root
            w=delta.normalized()
            stays.rod(root,tip,.086,'alloy' if k==1 else 'jacket',12,.072)
            for end,axis in ((root,w),(tip,-w)):
                revolved(stays,end,axis,[(-.075,.112),(-.012,.151),(.104,.15),
                        (.148,.117,'ti'),(.305,.102,'silver'),(.315,.125,'dark'),
                        (.402,.126,'bone'),(.475,.101,'jacket'),(.516,.092,'ni')],'ni')
            # Cold and hot sleeves do not bridge the thermal isolator.
            t=1.04 if k==1 else 1.28
            revolved(stays,root+w*t,w,[(0,.095),(.039,.116),(.089,.116,'alloy'),
                    (.105,.101,'ti'),(.146,.101,'dark'),(.174,.119,'ni'),
                    (.635,.117,'chalk'),(.706,.12,'amber' if i==3 else 'ni'),
                    (.733,.095,'alloy')],'alloy')
            if i in (2,3,4):
                # Removable lagging on the instrument side of the cold junction.
                length=1.35 if i!=3 else (2.43 if k==-1 else 1.64)
                revolved(stays,root+w*(t+.81),w,[(0,.091),(.065,.132,'ni'),
                    (.132,.136,'braid'),(.154,.141,'ti'),(.293,.144,'cloth'),
                    (.52,.131,'cloth'),(.66,.135,'cloth'),(.75,.144,'braid'),
                    (.8,.147,'ni'),(.88,.147,'alloy'),(length-.093,.134,'cloth'),
                    (length,.118,'ni'),(length+.063,.098,'ti')],'ni',16)
            stays.rod(tip-.64*w,tip-1.38*w,.094,'carbon')
            stays.rod(tip-1.393*w,tip-1.465*w,.099,'bone')
        stays.done()


def cradle():
    bus=Part('Cold_frame')
    # Paired stringers land on the spine's outside chords. Isolate the boxes
    # from the load path of the shield, which bypasses them at all six shoes.
    for s in (-1,1):
        p=FOOT+Z*(s*1.967)
        bus.box(p+.129*Y,(7.82,.256,.26),'ti',bevel=.031)
        bus.box(p+.238*Y,(7.89,.057,.325),'jacket',bevel=.013)
        for x in (-2.11,1.31):
            bus.box(p+.168*Y+x*X,(.16,.28,.341),'ni',bevel=.013)
        for x in (-3.23,-1.20,1.116,3.18):
            bus.box(p+X*x+.207*Y,(.225,.271,.35),'alloy',bevel=.031)
    for x in (-3.23,-1.20,1.116,3.18):
        bus.box(FOOT+X*x+.239*Y,(.16,.231,3.83),'ni',bevel=.035)
    bus.box(FOOT+Y*.132,(.53,.26,3.89),'carbon',bevel=.034)
    bus.box(FOOT+Y*.3,(7.03,.111,.394),'alloy',bevel=.03)
    bus.done()


def foil_case(part,p,w,h,d,index):
    """Tensioned corners and pinched hems of the silver films. Seams,
    fastening bands and folds share the same surface; no decals to pack."""
    rng=random.Random(SEED+14*index)
    axes=(X,Y,Z)
    size=(w/2,d/2,h/2)
    for i,j,k in ((0,1,2),(1,2,0),(2,0,1)):
        for s in (-1,1):
            if i==1 and s<0: continue
            phase=rng.uniform(0,TAU)
            a,b=axes[j],axes[k]
            n=axes[i]*s
            mat_id=('film','blanket','film')[index]
            if i==0 and index==0 and s<0: mat_id='frost'
            # Raised foil where an access panel was refitted slightly long.
            bulge=.012 if mat_id=='frost' else .006
            uv=lambda value: (1 if value>0 else -1)*(1-(1-abs(value))**1.21)
            for v in range(COVER_RES+1):
                t=uv(2*v/COVER_RES-1)
                row=[]
                for u in range(COVER_RES+1):
                    f=uv(2*u/COVER_RES-1)
                    rim=max(abs(t),abs(f))
                    fold=sin(8*f+18*t+phase+3*cos(3*t))*.012
                    fold+=.009*sin(19*f-7*t+2*cos(4*f-phase))
                    fold+=.01*sin(28*f+15*t+phase)*cos(14*t)
                    fold+=.008*rng.uniform(-1,1)
                    pinch=(1-.86*exp(-80*(1-rim)**2))
                    lift=(.025+fold+bulge*(1-rim**2))*pinch
                    lift-=.046*max(0,rim-.93)/.07
                    q=p+n*(size[i]+lift)+a*(size[j]-.026)*f+b*(size[k]-.026)*t
                    row.append(part.vert(q))
                if v:
                    for u in range(COVER_RES):
                        m=mat_id
                        if u in (0,COVER_RES-1) or v in (1,COVER_RES):
                            m='ni' if index!=2 else 'ti'
                        elif (j==0 and u in (4,COVER_RES-6)) or (k==0 and v in (5,COVER_RES-5)):
                            m='amber'
                        elif i==0 and u==COVER_RES-4: m='silver'
                        elif i==0 and u in (4,5,6) and v in (5,6) and index==0:
                            m='chalk'
                        face=(last[u],last[u+1],row[u+1],row[u])
                        part.face(face if s==1 else face[::-1],m,True)
                last=row


def cold_plate(box,p,w,d,h,side):
    """Latch and line couplings on an outboard end plate. Axis is ±X."""
    axle=side*X
    q=p+axle*(w*.5+.026)
    box.box(q,(.139,.84,1.186),'jacket',bevel=.051)
    box.box(q+axle*.072,(.061,.746,1.093),'carbon',bevel=.023)
    box.box(q+axle*.111,(.036,.65,1.022),'alloy',bevel=.012)
    for s in (-1,1):
        a0=q+.081*axle+Z*(s*.345)
        revolved(box,a0,axle,[(.037,.197),(.087,.201),(.095,.172,'jacket'),
             (.158,.16,'ti'),(.183,.138,'ni'),(.236,.113,'bone'),
             (.253,.118,'amber'),(.283,.089,'dark')],'ni',14)
        q0=a0+axle*.26
        hose(box,[q0,q0+.241*axle,q0+.36*axle-.15*Y-.073*Z*s,
               q0+.28*axle-.45*Y-.081*Z*s,
               q0+.14*axle-(d*.5+.044)*Y,q0-.36*axle-(d*.5+.14)*Y],.059,'silver' if s>0 else 'dark')
        box.box(q0-.36*axle-(d*.5+.125)*Y,(.246,.177,.21),'alloy',bevel=.024)
        for k in (-1,1):
            a=q+.111*axle+Y*(k*.265)+Z*(s*.421)
            box.rod(a,a+.05*axle,.042,'silver',6)
    if side==-1:
        # Pale wrapped shroud and folded grounding tabs around the inspection port.
        for k in (-1,1):
            t=q+axle*.036+Z*(k*.882)
            box.box(t,(.174,1.285,.259),'cloth',bevel=.065)
            for y in (-.412,.287):
                box.box(t+Y*y,(.209,.082,.266),'braid',bevel=.022)
        # A bevelled keeper profile catches the worklight across the pair.
        t=q+axle*.051+.517*Y
        box.box(t,(.159,.189,1.396),'cloth',bevel=.07)
        box.box(t+.061*axle,(.087,.097,1.242),'braid',bevel=.037)
    # Hand scuffs on the bail and bridge left by repeated inspection.
    latch=q+.118*axle
    box.box(latch,(.097,.634,.091),'ti',bevel=.018)
    box.box(latch+.045*axle,(.031,.327,.077),'silver',bevel=.011)
    hose(box,[latch-.225*Y,latch+axle*.144-.225*Y,latch+.144*axle+.225*Y,latch+.225*Y],.029,'silver')


def telltale(key, rgb, peak, period, phase):
    """Two asynchronous data strobes behind dark windows on the cold-plate reader."""
    m=mat('Service_'+key,rgb,.19,.24,.025)
    M[key]=m
    nt=m.node_tree
    led=nt.nodes.get('Principled BSDF')
    led.inputs['Base Color'].default_value=(*[.043*c for c in rgb],1.)
    value=led.inputs['Emission Strength']
    for t,f in ((0,.01),(.09,1.),(.24,.96),(.38,.03),(.63,.012),(1,.01)):
        value.default_value=peak*f
        value.keyframe_insert(data_path='default_value',frame=t*period+phase)
    ac=nt.animation_data.action
    ac.name=PREFIX+'Data_'+key
    for fc in ac.fcurves:
        fc.modifiers.new('CYCLES')
        for k in fc.keyframe_points:
            k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
    base.sync(nt,'S2')


def service_end():
    """Items reached from the back of the aftmost electronics case.
    Everything stays on the shadowed side, clear of the diagonal stay."""
    telltale('lock',(.265,.788,.571),1.8,32,3)
    telltale('read',(.961,.411,.117),1.37,19,-2)
    upper=Part('Receiver_sink')
    p=FOOT+V((-3.211,1.34,1.248))
    upper.box(p,(.201,1.282,.337),'ti',bevel=.029)
    upper.box(p-X*.102,(.058,1.157,.281),'carbon',bevel=.012)
    for j in range(7):
        v=p+Y*((j-3)*.153)-X*.177
        upper.box(v,(.151,.055,.286),'alloy' if j!=4 else 'ni',bevel=.012)
    for k in (-1,1):
        shell=p+Y*(k*.612)
        upper.box(shell-X*.086,(.197,.101,.376),'jacket',bevel=.024)
        upper.rod(shell-X*.164,shell-X*.223,.067,'ti',6)
    # Shallow guarded terminal strip on the outboard corner.
    h=FOOT+V((-3.212,2.007,.062))
    upper.box(h,(.336,.249,1.26),'alloy',bevel=.038)
    upper.box(h-.169*X,(.121,.29,1.153),'dark',bevel=.017)
    for k,light in ((1,'lock'),(-1,'read')):
        stem=h+Z*k*.189
        revolved(upper,stem,-X,[(.218,.149),(.266,.137),(.302,.112,'alloy'),
                 (.314,.095,'carbon')],'ti',12)
        upper.rod(stem-.306*X,stem-.336*X,.083,light,12)
        upper.box(h-.22*X+Z*.466*k,(.113,.318,.089),'ni',bevel=.021)
    # Hinged bail. In service the inspection head checks both latch and lenses.
    a=h+X*.117+Y*.115
    hose(upper,[a+Z*.479,a+Z*.479+Y*.25,
            a+Z*.38+Y*.274,a-Z*.34+Y*.271,a-Z*.47+Y*.214,a-Z*.47],.049,'alloy',10)
    upper.rod(a+Y*.27-Z*.23,a+Y*.27+Z*.147,.062,'silver',10)
    upper.done()

    service=Part('Plate_jumpers')
    # Capped link, two compression nuts and booted crossovers to the folded
    # return below the cold plate. Bends retain the set of the jacket.
    c=FOOT+V((-2.274,2.229,-.318))
    service.box(c,(1.25,.242,.392),'jacket',bevel=.04)
    service.box(c+Y*.109,(1.05,.068,.332),'ti',bevel=.023)
    for k in (-1,1):
        sock=c+.312*k*X+.129*Y
        revolved(service,sock,Y,[(0,.152),(.075,.131,'ti'),(.118,.132,'amber'),
                    (.151,.11,'ni'),(.197,.106,'dark'),(.22,.071,'braid')],'ni',10)
        service.box(c+X*.568*k+Y*.124,(.092,.061,.27),'alloy',bevel=.012)
        u=FOOT+V((-3.293,1.406+k*.237,-1.098))
        service.rod(u+.189*X,u-.101*X,.128,'ti',8)
        service.rod(u-.083*X,u-.145*X,.082,'ni',8)
        hose(service,[u-.132*X,u-.319*X,u-.42*X+.137*Y-Z*.065,
                u-X*.451+Y*(.683-.104*k)-Z*.093,
                FOOT+V((-3.441,2.58+.143*k,-1.143+.048*k)),
                sock+Y*(.475+.12*k)-X*.27-Z*.599,
                sock+Y*(.511+.123*k)-X*.065-Z*.39,sock+.428*Y,sock+.212*Y],
                .061 if k==1 else .056,'braid' if k>0 else 'dark',8)
    service.box(FOOT+V((-3.22,1.406,-1.098)),(.205,.799,.321),'alloy',bevel=.029)
    # Inboard fibre loop over the exposed forward face.
    for k in (0,1):
        start=FOOT+V((-.842+.178*k,2.696,1.107))
        end=FOOT+V((-2.567+.256*k,2.201,1.233))
        service.rod(start-.077*Y,start+.122*Y,.093,'ti',8)
        service.rod(end-.086*Y,end+.148*Y,.112,'ni',8)
        hose(service,[start+.085*Y,start+.412*Y,
                         start-.233*X+.52*Y+.147*Z,end+X*.284+.813*Y+Z*(.193+.118*k),
                         end+.481*Y+.246*Z,end+.151*Y,end+.087*Y],
             .045,'jacket' if k else 'collar',8)
    service.done()


def equipment():
    cradle()
    for i,(x,z,w,h,d) in enumerate(BOXES):
        box=Part('Correlator_%02d'%(i+1))
        p=FOOT+V((x,.35,z))
        box.box(p+Y*.07,(w+.126,.14,h+.153),'ti',bevel=.03)
        box.box(p+Y*.134,(w+.089,.091,h+.113),'ni',bevel=.031)
        mid=p+Y*(.128+.5*d)
        box.box(mid,(w-.044,d-.044,h-.044),'blanket',bevel=.038)
        foil_case(box,mid,w,h,d,i)
        top=mid+Y*(.5*d+.01)
        box.box(top,(.95*w,.148,.136),'ni',bevel=.035)
        if i!=1: cold_plate(box,mid,w,d,h,i-1)
        for s in (-1,1):
            # Recessed vent under a downturned lip.
            v=top+Z*(s*h*.301)+X*((i-1)*.174)
            box.box(v,(w*.52,.158,.322),'jacket',bevel=.03)
            box.box(v+Y*.077,(w*.438,.034,.241),'dark',bevel=.014)
            for j in range(5):
                box.box(v+Y*.105+X*((j-2)*.123),(.027,.049,.229),'ti',bevel=.009)
            box.box(v+Y*.101+Z*.122,(w*.456,.103,.046),'ni',bevel=.009)
        # Corner release tabs and two separate earth bonds.
        for u in (-1,1):
            f=p+X*(u*w*.414)+Z*(u*h*.5)
            box.box(f+.17*Y,(.139,.207,.152),'alloy',bevel=.023)
            box.rod(f+Y*.239,f+Y*.28,.059,'silver',6)
            hose(box,[f+.061*Y+Z*u*.04, f+.311*Y+Z*u*.164,
                     f+.405*Y+Z*u*.136-X*.114, f+.392*Y-X*.146],.021,'amber')
        box.done()
    # The two bundled data paths are routed separately round the housings.
    bundle=Part('Cold_bus_fibres')
    for k in (-1,1):
        for l in range(3):
            z=k*(1.648+.075*l)
            u=FOOT+Z*z
            pts=[u+X*x+Y*y for x,y in ((-2.68,.398),(-2.55,.744),(-1.47,.803),
                      (-.645,.69),(-.092,.697),(.804,.772),(1.443,.756),(2.566,.692),(2.605,.391))]
            hose(bundle,pts,.035,('dark','jacket','bronze')[l])
        for x in (-2.68,2.605):
            a=FOOT+X*x+Z*(1.796*k)
            bundle.box(a+Y*.326,(.316,.159,.406),'ti',bevel=.029)
            bundle.box(a+Y*.404,(.29,.107,.326),'ni',bevel=.016)
        for x,y in ((-2.07,.774),(.53,.738),(1.66,.731)):
            t=FOOT+X*x+Z*(1.723*k)
            bundle.box(t+Z*(.084*k)+Y*((y+.26)/2),(.144,y-.24,.234),'ti',bevel=.018)
            bundle.box(t+Y*(y+.012),(.086,.123,.291),'alloy',bevel=.013)
    bundle.done()


def feedthroughs():
    """Four cold-loop bulkhead unions at the edge of the clear service zone."""
    ports=Part('Return_ports')
    for k,deg in enumerate(PENETRATIONS):
        a=rad(deg)
        p=polar(6.,a,BACK)
        ports.lathe(p,-Y,X,Z,[(-.01,.393),(.055,.415),(.101,.386,'ti'),
                (.11,.282,'carbon'),(.133,.278,'ni'),(.155,.247,'amber'),
                (.171,.208,'ti'),(.223,.206,'jacket'),(.24,.16,'ni')],'alloy',20)
        # Two different key flats prevent plumbing the two circuits together.
        ports.rod(p-Y*.233,p-Y*.318,.156,'ti',6 if k<2 else 8)
        ports.rod(p-Y*.31,p-Y*.352,.116,'silver',12)
        for i in range(5):
            pt=p+polar(.336,a+TAU*i/5,-.103)
            ports.rod(pt+.024*Y,pt-.023*Y,.035,'silver',6)
    ports.done()


def plumbing():
    feedthroughs()
    for j in range(N_LINES):
        pipes=Part('Rear_coolant_%02d'%(j+1))
        a,b=map(rad,PENETRATIONS[j*2:j*2+2])
        start,end=polar(6,a,BACK-.33),polar(6,b,BACK-.33)
        # A small dogleg provides expansion length; no hanging line in free fall.
        h=BACK-.504
        mid=.5*(a+b)
        elbow=6.04+.25*j
        arc=[polar(elbow+.13*sin(2.1*k), a+(b-a)*k/10, h) for k in range(1,10)]
        i0=arc[4]
        tangent=polar(1,mid+pi/2)
        out=polar(1,mid)
        loop=[i0-tangent*.43, i0-tangent*.31+out*.57,
              i0+out*.69, i0+tangent*.32+out*.63, i0+tangent*.42]
        route=[start,start-.18*Y]+arc[:4]+loop+arc[5:]+[end-.18*Y,end]
        hose(pipes,route,.079,'jacket' if j==0 else 'alloy',10)
        for k in (1,2,6,7):
            q=arc[k]
            tangent=(arc[k+1]-arc[k-1]).normalized()
            # Curve smoothing eases slightly inwards at a clip.
            q=q.lerp((arc[k+1]+arc[k-1])*.5,.25)
            pos=q.copy()
            pos.y=BACK
            pipes.rod(pos+.003*Y,pos-.422*Y,.076,'ti')
            pipes.rod(pos+.003*Y,pos-.131*Y,.169,'ni')
            revolved(pipes,q,tangent,[(-.102,.093),(-.081,.129,'ti'),
                  (-.041,.129,'ni'),(.042,.129,'amber' if k==6 else 'jacket'),
                  (.081,.129,'ni'),(.103,.092,'ti')],'alloy',12)
        pipes.done()


def sensors():
    """Fine sight heads stop just inside the edge. Two thin ceramic guards
    intercept grazing light before it reaches the recessed silicon cells."""
    for j,ang in enumerate(SENTINELS):
        a=rad(ang)
        part=Part('Sentinel_%02d'%(j+1))
        r=edge(a)
        out=polar(1.,a)
        side=polar(1.,a+pi/2)
        p=polar(r-.282,a,BACK-(.82,1.24,.99,.82)[j])
        foot=polar(r-1.873,a,BACK)
        hub=V((foot.x,p.y,foot.z))
        # Flanged riser, triangular strut and a capped sensor tube.
        part.box(foot-.071*Y,(.538,.168,.676),'ti',a,.031)
        for k in (-1,1):
            part.rod(foot+side*(.245*k)-Y*.132,hub,.061,'jacket',10)
            part.rod(foot+side*(.245*k)-Y*.132,p-.365*out,.033,'alloy',8)
        part.rod(foot-.106*Y,hub,.093,'ni')
        part.box(hub,(.24,.256,.262),'ti',a,.031)
        part.rod(hub,p,.082,'alloy')
        sleeve=.69+.318*(j==OFFSET_SLEEVE)
        revolved(part,hub,out,[(.144,.102),(.207,.103,'silver'),(sleeve-.19,.104,'dark'),
              (sleeve-.135,.115,'ni'),(sleeve,.115,'amber'),(sleeve+.061,.113,'silver')],'ti')
        # Block a direct view of the hot rear panel from the active gap.
        part.lathe(p,Y,-X,Z,[(-.264,.141),(-.218,.204,'ni'),(-.108,.201,'jacket'),
                   (-.075,.18,'ti'),(.104,.18,'dark'),(.119,.217,'alloy'),
                   (.262,.217,'bone'),(.292,.174,'silver')],'ti',18)
        part.rod(p+.29*Y,p+.3*Y,.158,'dark',16)
        part.rod(p+.298*Y,p+.305*Y,.105,'lens',16)
        for k in (-1,1):
            part.box(p+.18*Y+side*(k*.218)+out*.083,(.427,.367,.052),'bone',a,.015)
            part.rod(p+.12*Y+side*(k*.218)+out*.255,p+.12*Y+side*(k*.218)+out*.347,.037,'alloy',8)
        part.box(p-out*.136+.286*Y,(.041,.174,.286),'carbon',a,.009)
        # Thin guard on the outboard corner. Its edge catches the source,
        # leaving a readable link between the sensor and its mounting shoe.
        t=foot+out*1.937-.053*Y+side*.351
        part.box(foot+side*.351+out*.966-.084*Y,(1.814,.085,.19),'ti',a,.021)
        part.box(t,(.151,.159,.216),'alloy',a,.022)
        part.box(t+.207*Y,(.121,.321,.142),'jacket',a,.026)
        part.box(t+.397*Y,(.144,.099,.148),'jacket',a,.022)
        guard=p+out*.265+Y*.052
        part.rod(t,guard,.089,'bone',10,.055)
        part.rod(t-.038*Y,t-.162*Y,.091,'jacket')
        part.box(guard,(.09,.099,.474),'ni',a,.021)
        # Return lead with a molded strain relief.
        part.rod(p-.273*Y,p-.32*Y,.118,'carbon',12)
        part.rod(p-.318*Y,p-.353*Y,.087,'bronze',8)
        hose(part,[p-.35*Y,p-.48*Y,p-.471*Y-out*.261,p-.234*Y-out*.44,
                hub-.15*Y+out*.28,hub-.118*Y-out*.246,foot-.21*Y-out*.156],.027,'silver')
        part.rod(hub+.15*out-.17*Y,hub+.22*out-.17*Y,.047,'amber',8)
        if j in (1,2):
            # Slack kept behind the shield, not a hanging cable. A short
            # bend returns to a ceramic socket next to the inner load leg.
            plug=p-Y*.298-side*.105
            socket=foot+side*.522+out*.63-.176*Y
            part.box(socket,(.296,.314,.224),'ti',a,.018)
            part.rod(socket+.113*Y,socket+.235*Y,.119,'ni',8)
            part.rod(socket+.168*Y,foot+side*.302-.033*Y,.056,'alloy',8)
            hose(part,[plug,plug-.296*Y,plug-.432*Y+.362*side,
                 plug-.183*Y+.639*side-.224*out,socket+.237*out-Y*.419,
                 socket-.158*Y,socket],.044,'braid' if j==1 else 'collar',8)
            part.rod(plug-.028*Y,plug-.171*Y,.076,'ni',8)
        part.done()


def inspection():
    """One gimballed inspection head under the aft lip, hood and source slew together."""
    yoke=Part('Lamp_yoke')
    p=LIGHT
    # Two cheek pivots aligned with Z, tied to the cold screen with a diagonal cross brace.
    t=V((p.x,BACK+.002,p.z))
    yoke.box(t-.105*Y,(.65,.21,1.82),'ti',bevel=.025)
    for s in (-1,1):
        foot=t+Z*(s*.696)
        yoke.rod(foot,foot-Y*.29,.148,'bone')
        yoke.rod(foot-Y*.28,p+Z*(s*.57),.081,'jacket')
        yoke.rod(foot-Y*.28+X*.214,p+Z*(s*.57),.041,'ni')
        revolved(yoke,p,Z*s,[(.276,.128),(.459,.135),(.474,.2,'silver'),(.623,.199,'jacket'),
                 (.654,.169,'silver'),(.673,.092,'dark')],'ti')
    yoke.rod(t-.238*Y-.6*Z,p+.54*Z+.69*Y,.039,'ti')
    yoke.rod(p+.54*Z+.69*Y,p+.57*Z,.062,'alloy')
    # Inspection access flat worn through to polished metal, protected by handle.
    yoke.box(p+.674*Z,(.266,.141,.021),'silver',bevel=.009)
    for k in (-1,1):
        yoke.rod(p+.658*Z+.105*X*k,p+.76*Z+.105*X*k,.019,'ni')
    yoke.rod(p+.754*Z+.107*X,p+.754*Z-.107*X,.02,'jacket')
    hose(yoke,[t+.32*X-.127*Y+.68*Z,t+.4*X-.65*Y+.72*Z,
               p+.299*X+.537*Y+.65*Z,p+.23*X+.578*Z,p+.12*X+.579*Z],.032,'dark')
    yoke.done()
    # Pivot coordinates +x forward in the local hood. The lamp is just ahead of the diffuser.
    part=Part('Lamp_hood')
    w=V((cos(rad(LAMP_TILT)),0,-sin(rad(LAMP_TILT))))
    o=V((0,0,0))
    revolved(part,o,w,[(-.461,.245),(-.397,.287),(-.331,.287),(-.315,.316),
                   (.075,.323,'jacket'),(.168,.349,'bronze'),(.204,.358,'ti')],'ti',24)
    # The inspection flat extends round the rubbed rear cap. Pale raised
    # collar is visible behind the head as the lamp crosses the lit plate.
    revolved(part,-.438*w,-w,[(0,.24),(.036,.269,'braid'),(.074,.278,'cloth'),
                (.094,.232,'silver'),(.096,.133,'cloth'),(.114,.119,'ti')],'bone',18)
    part.rod(-.551*w,-.588*w,.086,'alloy',6)
    for j in range(5):
        x=-.366+.071*j
        part.rod(x*w,(x+.031)*w,.337,'cloth' if j in (1,2) else 'silver',20,.326)
    part.rod(.19*w,.233*w,.331,'lamp',28)
    part.lathe(o,w,Y,w.cross(Y),[(.192,.371),(.505,.441,'silver'),(.525,.432,'alloy'),
                (.512,.412,'dark'),(.194,.332,'dark'),(.192,.371,'ti')],'silver',28,False)
    body=part.done()
    body.location=C+p
    ld=bpy.data.lights.new(PREFIX+'LAMP_Inspection','SPOT')
    ld.energy=POWER
    ld.color=(1.,.532,.24)
    ld.spot_size=rad(LAMP_CONE)
    ld.spot_blend=.49
    ld.shadow_soft_size=.096
    lamp=bpy.data.objects.new(ld.name,ld)
    col.objects.link(lamp)
    lamp.parent=body
    lamp.location=.334*w
    lamp.rotation_euler=w.to_track_quat('-Z','Y').to_euler()
    for frame,angle in LAMP_KEYS:
        body.rotation_euler.z=rad(angle)
        body.keyframe_insert(data_path='rotation_euler',index=2,frame=frame)
    # The tilt pair follows the link to the service socket, then settles
    # back to the two telltales as the azimuth drive reaches its stop.
    for frame,pitch in ((-18,-2.7),(18,-2.25),(77,2.9),(129,.45),(169,.16)):
        body.rotation_euler.y=rad(pitch)
        body.keyframe_insert(data_path='rotation_euler',index=1,frame=frame)
    action=body.animation_data.action
    action.name=PREFIX+'Sweep'
    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation='BEZIER'
            key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
    base.sync(body,'S2')


def rim_seals():
    """Sintered lift pockets and safety catches. Pins sit on the narrow cool zone."""
    part=Part('Lifting_points')
    for j,deg in enumerate(PINS):
        a=rad(deg)
        p=polar(edge(a)-(.94 if j in (1,2,7,9) else .755+.138*sin(2.5*j)),a,SHELL)
        if j>=12:
            # Flush plugs in the same mounting pattern. Some still carry
            # their square key flats, others are capped after the last lift.
            r=.108+.02*cos(j)
            part.lathe(p,Y,X,-Z,[(-.085,r+.051),(.024,r+.034,'ash'),
                (.048,r,'jacket' if j%3 else 'bronze')],'ti',10)
            if j%3==1:
                part.box(p+.056*Y,(.148,.026,.077),'carbon',a-.125)
            else:
                part.rod(p+.041*Y,p+.074*Y,.071,'alloy' if j%3 else 'carbon',6)
            continue
        part.lathe(p,Y,X,-Z,[(-.1,.165),(.026,.183),(.046,.138,'glaze'),(.064,.115,'ti')],'ash',12)
        part.rod(p+.061*Y,p+.088*Y,.075,'silver' if j%4 else 'bone',8)
        if j%4==2:
            part.box(p+.089*Y,(.21,.011,.042),'alloy',a+.16)
        elif j%4==3:
            part.rod(p+.084*Y,p+.09*Y,.035,'dark',6)
    for i,deg in enumerate(INDEX_STATIONS):
        a=rad(deg)
        p=polar((12.16,12.04,12.229,12.16)[i],a,SHELL)
        part.lathe(p,Y,X,-Z,[(-.122,.55),(.03,.55),(.074,.513,'bronze'),
                (.104,.455,'collar' if i==1 else 'jacket')],'ash',28)
        p+=Y*.097
        part.box(p,(.764,.125,.709),('jacket','alloy','bone','ti')[i],
                 a+(.03,-.11,.055,.14)[i],.062)
        if i in (1,3):
            part.box(p+polar(.401,a+pi/2)+Y*.013,(.57,.123,.151),'ti',a,.028)
            part.box(p+polar(.42,a+pi/2)+Y*.084,(.261,.042,.144),
                     'bone' if i==3 else 'ni',a,.012)
        part.lathe(p,Y,X,-Z,[(.056,.254),(.076,.219),(.097,.145,'carbon')],'ti',16)
        part.rod(p+Y*.095,p+Y*.109,.121,'carbon',8)
        part.rod(p+Y*.105,p+Y*.159,.074,'ni',6)
        for k in (-1,1):
            part.box(p+polar(.277*k,a)+.063*Y,(.045,.019,.29),'ti',a,.004)
    part.done()
    # Delaminated rear margin has a liner pressed over it, hemmed to the insulation.
    a=TURN+REPAIR*TAU/N_FLATS
    e=edge(a)
    p=polar(e-.036,a,.247)
    part=Part('Cuff_repair')
    part.box(p,(.216,.367,1.48),'ti',a,.034)
    # Turned hem and two crimped ribs on the lighter repair cuff. Only the
    # old band beneath it continues under the hot-side cap.
    out=polar(1.,a)
    part.box(p+out*.108,(.052,.337,1.35),'alloy',a,.018)
    part.box(p+out*.122+.151*Y,(.077,.121,1.292),'jacket',a,.019)
    for z in (-.38,.142):
        part.box(p+out*.126+polar(z,a+pi/2),(.064,.359,.056),'ti',a,.015)
    for side in (-1,1):
        q=p+polar(.541*side,a+pi/2)
        part.box(q,(.21,.346,.076),'ni',a,.015)
        for dy in (-.101,.101):
            part.rod(q+Y*dy,q+Y*dy+polar(.177,a),.068,'silver',8)
    part.done()


def blankets():
    """Radially pressed sheet. Formed folds and two lifted corners on the cold side."""
    rng=random.Random(SEED+7)
    part=Part('Quilted_reverse')
    for i in range(N_CREASES):
        a0=TURN+(i-.5)*TAU/N_CREASES
        last=None
        for j in range(31):
            t=j/30.
            row=[]
            for k in range(20):
                f=k/19
                a=a0+f*TAU/N_CREASES
                r=.5+(edge(a)-1.6)*t
                # Stressed towards the narrow end, shallow folds opening out
                # near the hem, pinched back under each retaining patch.
                w=.046*sin(pi*t)*sin(pi*f)
                w+=.034*sin(6*pi*f+4*t+.6*sin(8*t))*t+.009*rng.uniform(-1,1)
                w+=.028*sin(15*pi*t+11*f+i)*sin(pi*f)**3*t
                w-=.042*exp(-84*(t-.56)**2-134*(f-.48)**2)
                if t>.67 and i in CRUSHED:
                    w+=.22*((t-.67)/.33)**2*max(0.,1.-3.05*f)
                    w+=.044*sin(44*t+23*f)*exp(-4*f)
                y=BACK+.002 if k in (0,19) or j in (0,30) else BACK-max(.012,.058+w)
                row.append(part.vert(polar(r,a,y)))
            if last:
                part.zip(last,row,'blanket',reverse=True,closed=False)
            last=row
        part.rod(polar(.4,a0,BACK),polar(edge(a0)-1.08,a0,BACK),.047,'film',8)
        for rr in (3.44,7.68,11.44):
            p=polar(rr,a0,BACK-.029)
            part.box(p,(.194,.083,.183),'blanket',a0,.015)
            part.rod(p-.024*Y,p-.061*Y,.057,'ni',8)
    # Single spun cap gathers the inner hems.
    revolved(part,V((0,BACK,0)),-Y,[(-.004,.59),(.063,.568),(.083,.449,'ti'),
           (.091,.381,'ni'),(.161,.279,'blanket')],'blanket',24)
    part.done()


def jacket_edge():
    """Carbon sandwich end grain, occasional batten strips and breaks in the edge tape."""
    rng=random.Random(SEED+103)
    part=Part('Band_clips')
    for i in range(N_FLATS):
        a=TURN+TAU*i/N_FLATS
        out=polar(1.,a)
        side=polar(1.,a+pi/2)
        p=out*edge(a)
        # Flexible flashings cover the butt joints on only one side.
        for k in (-1,1):
            t=p+side*((2.84+.177*sin(7*i+k))*k)+.254*Y
            part.box(t,(.123,.453,.172 if k<0 else .114),'ti' if i!=4 else 'jacket',a,.019)
            for dy in (-.121,.126):
                part.rod(t+dy*Y+out*.034,t+dy*Y+out*.073,.046,'ni',8)
        if i==REPAIR: continue
        q=p+side*rng.uniform(-.647,.955)+.134*Y
        if i in (0,1,4,6,7,10):
            part.box(q,(.084,.164,1.19),'carbon',a,.022)
            for k in (-1,1):
                b=q+side*(k*.469)
                part.rod(b+out*.026,b+out*.077,.098,'ti',12)
                part.rod(b+out*.061,b+out*.097,.057,'silver',6)
        if i in (0,2,5,6,8,9):
            # Small angled lock straps bridge the upper seam on the lit side.
            b=p+side*1.465
            part.box(b+.296*Y,(.116,.451,.236),'alloy',a,.021)
            part.box(b+.505*Y,(.137,.107,.262),'jacket',a,.022)
            part.rod(b+.216*Y,b+.216*Y+out*.075,.067,'ti',8)
    part.done()


def foil_corners():
    # Two creased blanket corners wrap over the cold rail. A rolled lip
    # closes the thin double skin, fastened at the folds.
    for index,i in enumerate(CRUSHED):
        part=Part('Folded_hem_%02d'%(index+1))
        a=TURN+TAU*i/N_FLATS
        n,t=polar(1.,a),polar(1.,a+pi/2)
        p=n*edge(a)+Y*BACK
        shape=[(-1.19,.018),(-1.08,-.042),(-.936,-.058),(-.669,-.082),
               (-.44,-.057),(-.13,-.046),(.029,-.018),(.071,.027),
               (.067,.148),(.012,.192),(-.029,.164)]
        strips=[]
        for k in range(19):
            u=k/18
            along=-2.94+(1.54 if index else 1.81)*u
            row=[]
            for b,(r,h) in enumerate(shape):
                corner=sin(pi*u)**.7
                rip=.037*sin(31*u+1.2*b+i)+.018*cos(42*u-1.8*b)+.011*sin(b+63*u)
                pull=corner*min(1.,b*.28)
                crush=.216*exp(-22*(u-.34)**2) if index else .107*exp(-46*(u-.56)**2)
                d=r+pull*(.073+rip+crush*.55)
                y=h+pull*(rip-crush)
                v=p+t*along+d*n+y*Y
                row.append(part.vert(v))
            strips.append(row)
        for irow in range(1,len(strips)):
            lo,hi=strips[irow-1:irow+1]
            for b in range(1,len(shape)):
                material='blanket' if b<7 else ('film' if b in (7,9) else 'braid')
                part.face((lo[b-1],hi[b-1],hi[b],lo[b]),material,True)
        for k in (0,-1):
            hose(part,[V(part.v[t]) for t in strips[k]],.025,'ti',6,0)
        hose(part,[V(part.v[t[-1]]) for t in strips],.029,'braid',6,0)
        fold=part.done()
        wall=fold.modifiers.new(PREFIX+'Rolled_foil','SOLIDIFY')
        wall.thickness=.009
        wall.offset=-1.


def edge_dogs():
    # Four field-adjustable spring catches; different shoes and depths to
    # clear a sight guard, the repaired cuff and the two blanket corners.
    part=Part('Lock_shoes')
    for i,where,width,top in ((3,.63,.46,'alloy'),(4,-.93,.31,'jacket'),
                              (6,-.73,.33,'ni'),(7,.296,.607,'jacket')):
        a=TURN+TAU*i/N_FLATS
        n,t=polar(1.,a),polar(1.,a+pi/2)
        p=n*edge(a)+where*t
        part.box(p+.058*n+.263*Y,(.169,.52,width),'ti',a,.035)
        part.box(p+.142*n+.43*Y,(.205,.18,width+.055),top,a,.022)
        part.rod(p+.145*n+.12*Y-width*.63*t,p+.145*n+.12*Y+width*.63*t,
                 .071,'ni',10)
        for s in (-1,1):
            v=p+.063*n+.596*Y+t*(s*width*.368)
            part.box(v,(.24,.26,.075),'alloy' if i==4 else 'collar',a,.017)
            part.rod(v-.176*n+.089*Y,v+.036*n+.089*Y,.068,top,8)
        shelf=p-.099*n+.713*Y
        part.box(shelf,(.184,.103,width),'jacket' if i!=7 else 'ti',a,.022)
        part.rod(shelf+.043*Y,shelf+.086*Y,.075,'ti',6)
    part.done()


def screen_curb():
    """The backing blanket has its own edge returns, inset from the fire wall.
    Cut-outs between the ribs are open through the .38 m vent."""
    curb=Part('Blanket_curb')
    for i in range(N_FLATS):
        a=TURN+TAU*i/N_FLATS
        p=polar(edge(a)-.961,a,BACK+.056)
        side=polar(1,a+pi/2)
        curb.box(p,(.152,.151,5.4),'ti',a,.019)
        if i in (1,3,4,5,6,7,8,11):
            # Folded shield on the outer blanket hem. Its angle picks up a
            # thin second glint under the dark carbon skirt at grazing view.
            n=polar(1.,a)
            offset=.031 if i in (5,7) else .073
            q=p+n*(.961-offset)
            # The two removable sections stop short of the sight heads.
            span=(4.76,5.12,4.8,4.21,3.73,5.16,4.91,4.15,4.33,4.75,4.75,4.72)[i]
            curb.box(p+n*.445,(.927,.044,span-.026),'carbon',a,.009)
            curb.box(q,(.136,.11,span),'ti' if i in (3,4,6,8) else 'collar',a,.021)
            for j in (-1,1):
                lock=q+side*(j*(span*.5-.32+.105*sin(i+3*j)))
                curb.box(lock,(.158,.138,.287),'ti',a,.016)
                # Cantilever stops protect the gap at launch. A slip gap lets
                # the two sheets expand independently once on station.
                if j==1 or i in (4,5,6,7,8):
                    curb.box(lock+Y*.189,(.143,.318,.181),'alloy' if i in (4,5,8) else 'collar',a,.018)
                    if i in (3,5,6,7) and j==1:
                        brace=lock-side*.42
                        curb.rod(brace,lock+Y*.304,.057,'jacket' if i==5 else 'ni',8)
                        curb.box(brace,(.162,.143,.18),'ti',a,.019)
                    curb.box(lock+Y*.345,(.138,.067,.178),'jacket',a,.015)
                    if (i,j) in ((3,1),(4,-1),(4,1),(7,1),(8,-1)):
                        # Opposed ceramic stops at the visible rim. Keep the
                        # clearance open so conduction is through the feet.
                        toe=lock+n*.097
                        curb.rod(toe-.025*Y,toe+.378*Y+n*.041,.091,'jacket',10,.077)
                        curb.box(toe+n*.029+Y*.351,(.167,.098,.215),'jacket',a,.019)
                        seat=toe+Y*.516
                        curb.box(seat,(.343,.203,.292),'alloy',a,.043)
                        curb.box(seat+n*.053+Y*.099,(.249,.042,.185),'alloy',a,.011)
                        curb.rod(seat+.107*Y,seat+.162*Y,.064,'collar',6)
                    curb.rod(lock,lock+n*.104,.047,'ni',8)
            # Recessed guide pins. Keep the hot skin and backing screen
            # mechanically isolated except at the six thermal breaks.
            if i in (3,4,6,7,8):
                e=q+side*(.14+sin(i*3.82)*.433)-.047*n
                dock=e+Y*.464-n*.279+side*(.407 if i%2 else -.31)
                curb.box(e,(.209,.141,.313),'alloy',a,.03)
                curb.rod(dock-Y*.022,dock+Y*.076,.145,'ti',10)
                curb.rod(e,e.lerp(dock,.81),.066,'jacket' if i in (3,7) else 'alloy',10)
                if i in (4,7):
                    curb.rod(e+.458*side,e.lerp(dock,.81),.052,'ni',8)
        for k in (-1,1):
            q=p+side*(k*2.43)
            curb.box(q,(.172,.164,.206),'silver',a,.016)
            for d in (-.28,0,.28):
                v=q+side*d
                curb.rod(v-.051*Y,v-.097*Y,.052,'silver',8)
        # Shielded instrument lead raceway, separate from the hot structure.
        curb.box(p+.086*Y,(.331,.063,4.05),'carbon',a,.017)
        curb.box(p+.136*Y,(.316,.057,3.96),'jacket',a,.019)
    curb.done()


def build():
    global col
    col=bpy.data.collections.new('SHIELD')
    bpy.context.scene.collection.children.link(col)
    palette()
    sandwich()
    tiles()
    rim_seals()
    jacket_edge()
    screen_curb()
    edge_dogs()
    foil_corners()
    blankets()
    feet()
    equipment()
    service_end()
    plumbing()
    sensors()
    inspection()
