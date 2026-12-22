"""South crown service walk for S1 and S4.

The structural work uses the base datums directly. Handrail components use
metres relative to base.RAIL_END, the intersection of the two tangents.
+X runs along the rail out through the post, -Y is the working side.
'station' s is positive from the virtual corner along the handrail and negative
down the post. Angle t runs from the south face towards the outside of the bend.
The job of bent_tube() is to place the damage as well as the steel. The four
channels of the GALLERY_Wear attribute feed flake_color() on the enamel.
The LIFE permit is separate. Keep its pad eye directly beneath base.TAG.
"""
from math import pi, sin, cos, atan2, tau, cosh, sinh, asinh
import random
import bpy
from mathutils import Vector, Matrix
import base
import shared

PREFIX = 'GALLERY_'
SEED = 39082
PANEL_COUNT = 5
BEARING_BARS = 136
CROSS_BARS = 35
# Two open scuppers per toe board. Offsets are for opposite sides.
SCUPPERS = ((-9.14, -.21), (8.51, .17))
GATE_LINKS = 44
GATE_X = 1.24
CLIPS = (-.172, -.332)
SPLICE = (.168, .282)
WELD_RIPPLES = 64     # per circumferential pass
SPATTER_COUNT = 35
CRYSTALS_PER_RIM = 28
CHIPS = 8
BEADS = 18
R = .03015
ELBOW = .063
X,Y,Z = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))

# Widths of the eight areas of paint loss (station, angle, mm, mm, tilt, old yellow).
LOSSES=(
    (-.029,.64,24,12,.11,.88),(.069,-.21,18,4.7,-.11,.07),
    (-.212,.39,17,9,.62,.83),(-.235,.22,7,3,.12,0.),
    (-.251,1.32,15.7,5.64,-.37,0.),(-.299,1.039,13,5,.47,.02),
    (-.270,-.175,10,4.6,.22,0.),(-.237,1.20,6.4,2.6,-.48,.05))
SCRAPES=(-.251,-.237,-.270)
# Three hand tracks. The long one follows the return, interrupted by the
# fittings. The last is on the old rail just beyond the repair.
PALM=((-.287,.057,.395,.0069),(.005,.108,-.374,.0031),(.291,.567,.119,.0065))
SEEPS=((-.194,.21,.042,.00131),(-.193,.354,.025,.00067),(-.193,.736,.031,.00098))

# Fold lengths and widths are millimetres. Select the closest broken rim to
# each location so the root stays on the paint as the wear seed is adjusted.
CURLS=(
    (-.044,.57,3.6,7.4,1.24),(-.023,.92,3.1,6.6,.83),(-.013,.63,1.7,3.9,.61),
    (.069,-.125,1.85,5.4,.67),(-.21,.26,4.4,7.6,1.47),
    (-.225,.36,2.4,4.5,.80),(-.259,1.28,2.78,4.8,1.16),
    (-.202,.59,1.5,4.5,.57),(-.295,1.01,2.3,5.6,1.04),
    (-.268,-.328,2.9,7.8,1.61),(-.276,-.18,2.3,4.5,.86),
    (-.238,1.212,2.5,5.2,1.15),(-.245,1.406,2.26,5.1,.92))

# Contact patches in millimetres.  Largest drops survive at the underside,
# smaller beads cling to failed paint, only a few on the polished repair.
BEAD_SITES=(
    (.181,-.31,1.96,.03555),(.184,-.415,1.07,.03555),(.198,-.445,1.28,.03555),
    (.108,-1.156,1.62,R),(.070,-.76,1.15,R),(.063,-.82,.59,R),
    (.039,-.53,2.11,R),(-.061,1.81,1.88,R),(-.059,1.67,.73,R),
    (-.139,.45,.72,R),(-.135,.37,2.31,R),(-.187,.35,1.43,.03755),
    (-.172,-.323,1.83,.03755),(-.221,.865,1.95,R),(-.229,.905,.81,R),
    (-.249,.17,1.88,R),(-.257,-.282,1.67,R),(-.267,1.16,.72,R))


# ---------- Finishes and embedded maps ----------

def surface(name, color, metal=.15, rough=.42):
    m = bpy.data.materials.new(PREFIX+name)
    m.use_nodes = True
    m.diffuse_color = shared.linear(color)
    m.metallic, m.roughness = metal, rough
    b = m.node_tree.nodes.get('Principled BSDF')
    for i,v in (('Base Color',m.diffuse_color),('Roughness',rough),('Metallic',metal)):
        b.inputs[i].default_value = v
    return m

def finishes():
    return dict(
        frame=shared.material('graphite', PREFIX),
        jacket=surface('Lead jacket','#222C30',.07,.48),
        tyre=surface('Cable ties','#192125',.07,.313),
        print=surface('Chalked rubber','#797F79',.08,.61),
        grate=surface('Galvanised tread','#68747A',.65,.5),
        paint=surface('Tide blue enamel','#40525B',.22,.34),
        socket=surface('Iron socket','#333D44',.48,.42),
        old=surface('Blued steel','#585956',.68,.36),
        inox=surface('Passivated hardware','#A2ACAF',.80,.34),
        alloy=surface('316L satin repair','#D3D7D4',.783,.286),
        weld=surface('Fused steel','#B1B1A3',.79,.298),
        polish=surface('Burnished zinc','#A7A499',.75,.23),
        black=surface('Undercut','#241D1C',.26,.65),
        oxide=surface('Iron bloom','#77442B',.28,.56),
        primer=surface('Lead free red oxide','#592D1C',.17,.59),
        salt=surface('Efflorescence','#979F97',.04,.74),
        yellow=surface('Original line yellow','#B69B50',.08,.56),
        tape=surface('Faded linen tape','#918269',.05,.63))

class Finish:
    """Physical units in object space. Photo maps used as data, not decals."""
    def __init__(self,m,pics):
        self.m=m
        self.pics=pics
        self.nt=m.node_tree
        self.p=self.nt.nodes.get('Principled BSDF')
        self.co=self.node('TexCoord','Local metres',-1740,0).outputs['Object']
        self.p.location=(750,100)
        self.nt.nodes.get('Material Output').location=(1090,100)

    def node(self,typ,name,x,y):
        a=self.nt.nodes.new('ShaderNode'+typ)
        a.label=name
        a.location=(x,y)
        return a

    def feed(self,s,v):
        if hasattr(v,'node'):
            self.nt.links.new(v,s)
        else:
            s.default_value=shared.linear(v) if isinstance(v,str) else v

    def put(self,k,v):
        self.feed(self.p.inputs[k],v)

    def metric(self,scales,y):
        a=self.node('VectorMath','Texture scale',-1540,y)
        a.operation='MULTIPLY'
        self.feed(a.inputs[0],self.co)
        self.feed(a.inputs[1],scales)
        return a.outputs[0]

    def texture(self,name,key,tile,y,shift=False):
        import assets
        label=name+'_'+key
        if label not in self.pics:
            im=bpy.data.images.load(assets.path(name,key),check_existing=False)
            im.name=PREFIX+label
            im.colorspace_settings.name='sRGB' if key=='color' else 'Non-Color'
            self.pics[label]=im
        a=self.node('TexImage',label,-1300,y)
        a.image=self.pics[label]
        a.projection='BOX'
        a.projection_blend=.22
        coord=self.metric((1/tile,)*3,y)
        if shift:
            n=self.node('VectorMath','Offset on castings',-1450,y+228)
            n.operation='ADD'
            self.feed(n.inputs[0],coord)
            self.feed(n.inputs[1],(.153,.454,.61))
            coord=n.outputs[0]
        elif key=='metal':
            # The lower post has another abrasion history. Cross-fade the
            # projection under the cast strap so one scrape cannot repeat.
            split=self.node('SeparateXYZ','Post height',-1880,1600)
            self.feed(split.inputs[0],self.co)
            band=self.node('MapRange','Sheltered transition',-1625,1510)
            self.feed(band.inputs['Value'],split.outputs[2])
            self.feed(band.inputs['From Min'],CLIPS[0]+.012)
            self.feed(band.inputs['From Max'],CLIPS[0]-.012)
            offset=self.node('VectorMath','Post abrasion',-1580,1240)
            offset.operation='ADD'
            self.feed(offset.inputs[0],coord)
            self.feed(offset.inputs[1],(.29,.63,-.24))
            coord=self.mix(band.outputs[0],coord,offset.outputs[0],'Second wear pattern',-1375,1250)
        self.feed(a.inputs['Vector'],coord)
        return a.outputs['Color']

    def noise(self,name,size,y,stretch=(1,1,1),detail=3,rough=.6):
        a=self.node('TexNoise',name,-1300,y)
        a.inputs['Scale'].default_value=1/size
        a.inputs['Detail'].default_value=detail
        a.inputs['Roughness'].default_value=rough
        self.feed(a.inputs['Vector'],self.co if stretch==(1,1,1) else self.metric(stretch,y))
        return a.outputs['Fac']

    def ramp(self,input,stops,name,x,y):
        a=self.node('ValToRGB',name,x,y)
        el=a.color_ramp.elements
        for j,(pos,col) in enumerate(stops):
            c=el[j] if j<2 else el.new(pos)
            c.position=pos
            c.color=shared.linear(col) if isinstance(col,str) else (col,col,col,1.)
        self.feed(a.inputs['Fac'],input)
        return a.outputs[0]

    def mix(self,t,v1,v2,name,x,y,mode='MIX'):
        m=self.node('MixRGB',name,x,y)
        m.blend_type=mode
        for i,v in enumerate([t,v1,v2]):
            self.feed(m.inputs[i],v)
        return m.outputs[0]

    def bump(self,signal,mm,strength=.7,base=None,x=410,y=-480):
        b=self.node('Bump','Relief in mm',x,y)
        self.feed(b.inputs['Height'],signal)
        self.feed(b.inputs['Distance'],mm*.001)
        self.feed(b.inputs['Strength'],strength)
        if base is not None: self.feed(b.inputs['Normal'],base)
        return b.outputs[0]

def painted(m,pics,cast=False):
    f=Finish(m,pics)
    damage=f.texture('acg_paintedmetal004','metal',.437 if cast else .316,320,shift=cast)
    pores=f.texture('acg_rust009','disp',.161 if cast else .245,-130)
    texture=f.texture('acg_rust009','color',.17 if cast else .244,740)
    field=f.noise('Old water under the finish',.022 if cast else .037,1160,
                  stretch=(1,1,.73),detail=5,rough=.67)
    dust=f.noise('Saline spray',.0019,-550,detail=3)
    wet=f.noise('Rain film',.034,-980,stretch=(1.8,1.8,.6))
    # Abrasions reveal the zinc ground. Small lesions in the failed top coat
    # have a faint primer fringe before breaking down into the pitted steel.
    oxide=f.ramp(field,[(.24,0),(.593,0),(.606,.15),(.639,1)],
                 'Seepage front',-925,1100)
    if not cast:
        # Keep the strongest scratches in short bands of contact.
        grit=f.ramp(wet,[(.34,.17),(.525,.51),(.64,.94)],'Sliding contact',-779,-1035)
        damage=f.mix(1,damage,grit,'Scuffs by touch',-810,482,'MULTIPLY')
        # Undersides hold a substantially closer film. Break through largely
        # where hands, a bump or a tool have already marked the surface.
        ox_gate=f.ramp(wet,[(.23,.03),(.44,.13),(.54,.27),(.6,1)],'Shelter',-874,-1370)
        oxide=f.mix(1,oxide,ox_gate,'Abatement',-533,1400,'MULTIPLY')
        pin=f.ramp(dust,[(.29,.6),(.325,.39),(.37,0),(.66,0),(.72,.43)],
                   'Pin blisters',-930,-1680)
        pin=f.mix(1,pin,grit,'Pockets',-519,-1630,'MULTIPLY')
        damage=f.mix(.61,damage,pin,'Pinhole losses',-603,-1870,'ADD')
    wear=f.mix(.88,damage,oxide,'Creeping rust',-490,485,'ADD')
    if cast:
        paint=[(.19,'#21292F'),(.47,'#394345'),(.63,'#545F5E'),(.74,'#6D6758')]
    else:
        paint=[(.17,'#17222E'),(.47,'#2A404F'),(.59,'#365261'),(.72,'#645641')]
    basecoat=f.ramp(field,paint,'Marine enamel',-920,790)
    ground=f.ramp(wear,[(.05,'#594434'),(.36,'#6C4332'),(.67,'#402924'),(.96,'#858C8C')],
                  'Primer and zinc',-238,980)
    base=f.mix(wear,basecoat,ground,'Losses',70,760)
    bloom=f.mix(.60,texture,'#35251F','Oxidation',-484,1230)
    base=f.mix(oxide,base,bloom,'Bloom on exposed steel',270,750)
    if not cast:
        base,wear,polish=flake_color(f,base,wear,field,dust)
    mottled=f.mix(.32,base,pores,'Hot dipped ground',460,730,'MULTIPLY')
    f.put('Base Color',mottled)
    spec=f.ramp(wet,[(.26,.57),(.48,.432),(.535,.327),(.64,.228),(.76,.18)],'Damp patches',-780,-710)
    spec=f.mix(wear,spec,(.56,)*4,'Porous edge',-130,-490)
    if not cast:
        spec=f.mix(polish,spec,(.159,)*4,'Polished patches',176,-780)
    f.put('Roughness',f.mix(.52,spec,dust,'Satin fleck',210,-40,'MULTIPLY'))
    if not cast:
        mtl=f.mix(polish,(.218,)*4,(.81,)*4,'Worn lips',-54,-880)
        f.put('Metallic',mtl)
    else:
        skin=f.mix(.68,field,pores,'Grit under casting paint',-240,1530)
        stain=f.ramp(skin,[(.32,.78),(.415,.6),(.44,.17),(.54,.03),(.70,.66)],
                     'Iron recession',8,1480)
        scale=f.mix(stain,mottled,'#2A201E','Packed dirt',314,1300)
        f.put('Base Color',joint_grime(f,scale,pores,field))
        f.put('Metallic',f.mix(stain,(.51,)*4,(.24,)*4,'Oxide scale',330,1130))
        f.put('Roughness',f.mix(stain,spec,(.57,)*4,'Dull islands',540,-85))
    water=f.ramp(wet,[(.27,.023),(.52,.073),(.56,.36),(.64,.72)],
                 'Residual rain film',-392,-1050)
    f.put('Coat Weight',water)
    f.put('Coat Roughness',f.ramp(wet,[(.29,.39),(.49,.208),(.56,.18),(.635,.101)],
                                 'Retained water sheen',-76,-1150))
    lift=f.ramp(wear,[(.06,.71),(.14,.98),(.23,.56),(.5,.1),(.84,.05)],'Edges lifting',-695,110)
    body=f.bump(lift,.26,.81,x=-344,y=142)
    if not cast:
        # A rubbed patch loses orange-peel texture as well as pigment.
        polished=f.mix(polish,pores,(.49,)*4,'Flat rubbed crests',-268,-225)
        pores=f.mix(.74,pores,polished,'Residual grain',-70,-310)
    pitted=f.bump(pores,1.29 if cast else .87,.77,body,x=-90,y=130)
    n=f.bump(dust,.08 if cast else .048,.53,pitted)
    f.put('Normal',n)
    f.put('Coat Normal',pitted)

def joint_grime(f,color,pores,field):
    """Semi-dry grease, leaking from the washer onto the cast cheek.
    Fold about X=0 and midway between the two clamps in rail local space.
    """
    def vec(op,name,a,b,x,y):
        n=f.node('VectorMath',name,x,y)
        n.operation=op
        f.feed(n.inputs[0],a)
        if b is not None:
            f.feed(n.inputs[1],b)
        return n.outputs['Value' if op=='LENGTH' else 'Vector']
    z=sum(CLIPS)*.5
    d=(CLIPS[0]-CLIPS[1])*.5
    v=vec('SUBTRACT','To cleat centres',f.co,(0,0,z),-1470,2410)
    v=vec('ABSOLUTE','Mirrored saddles',v,None,-1220,2410)
    across=f.node('SeparateXYZ','Along split',-954,2770)
    f.feed(across.inputs[0],v)
    seam=f.ramp(across.outputs[1],[(.0018,1),(.0032,.84),(.006,.27),(.008,0)],
                'Dark joint',-618,2770)
    v=vec('SUBTRACT','At stud',v,(.046,0,d),-944,2410)
    v=vec('MULTIPLY','Washer plane',v,(1,.07,.97),-723,2380)
    r=vec('LENGTH','Radial distance',v,None,-485,2330)
    edge=f.ramp(r,[(.0128,1),(.0137,.92),(.0154,.46),(.0174,.12),(.0199,0)],
                'Grease under washer',-199,2280)
    m=f.mix(1,edge,seam,'Joint',162,2190,'ADD')
    m=f.mix(.72,m,pores,'Breakthrough',164,2420,'MULTIPLY')
    wash=f.ramp(field,[(.25,'#170F0D'),(.42,'#191412'),(.56,'#251817'),(.62,'#49281C')],
                'Tar and oxide',180,2650)
    return f.mix(m,color,wash,'Spent grease',437,1950)

def bare_metal(m,pics,key):
    f=Finish(m,pics)
    turn=key in ('alloy','polish')
    scale=(1,.023,.023) if key=='alloy' else (1,1,.14) if turn else (1,1,1)
    lines=f.noise('Abrasive grain' if turn else 'Rolled skin',.00073 if turn else .0028,
                  370,scale,2,.52)
    wave=f.noise('Lapping and rain',.017,-80,detail=4)
    gr=f.mix(.58 if key=='alloy' else .36,wave,lines,'Damp grain',-790,310)
    a=m.roughness
    f.put('Roughness',f.ramp(gr,[(.24,a+.19),(.48,a+.025),(.64,a-.091),(.87,max(.11,a-.13))],
                             'Drag',-365,220))
    strength={'inox':.035,'weld':.085,'old':.16,'alloy':.014,'black':.062,'polish':.022}.get(key,.17)
    n=f.bump(wave,.18,.51,x=-385,y=-154)
    if key!='jacket':
        f.put('Normal',f.bump(lines,strength,.62,n))
    if key=='jacket':
        veins=f.noise('Moulded rubber',.00062,-1130,(1,1,.064),detail=2)
        tint=f.ramp(wave,[(.36,'#15181A'),(.46,'#1B242A'),(.57,'#2E3537'),
                          (.69,'#414448')],'Salt haze',-406,881)
        tint=f.mix(.53,tint,veins,'Extrusion',140,649,'MULTIPLY')
        f.put('Normal',f.bump(veins,.058,.6,n))
        f.put('Roughness',f.ramp(wave,[(.31,.54),(.51,.42),(.67,.31)],'Oil',-274,208))
    elif key=='alloy':
        tint=f.ramp(wave,[(.25,'#B3AEA2'),(.48,'#DADAD5'),(.69,'#EBEAE4')],'Buffing',-365,550)
    elif key in ('old','inox'):
        # The old hardware has scale left in islands, broken up by the wrench.
        # The replacement has only the first pepper of discoloration.
        patch=f.mix(.43,wave,lines,'Nicks',-598,937)
        patina=f.ramp(patch,[(.34,'#22262B'),(.46,'#3B4045'),(.525,'#514740'),
                        (.57,'#4C2F20'),(.63,'#35302D'),(.71,'#857F73')],
                      'Phosphate and iron wash',-310,990)
        if key=='old':
            rescue=f.ramp(lines,[(.33,0),(.61,.03),(.671,.56),(.708,.74)],
                          'Tool scars',-95,1340)
            tint=f.mix(rescue,patina,'#949DA1','Steel at contact',320,860)
            spec=f.ramp(patch,[(.27,.35),(.49,.42),(.54,.51),(.63,.29)],
                         'Old oil',82,490)
            f.put('Roughness',f.mix(rescue,spec,(.26,)*4,'Struck bright',437,437))
        else:
            salt=f.ramp(lines,[(.3,.49),(.44,.13),(.55,.03),(.72,.27)],
                        'Faint tarnish',-123,1130)
            tint=f.mix(salt,'#ADB7BF',patina,'Pickled face',160,810)
    elif key in ('oxide','primer','weld'):
        rust=f.texture('acg_rust009','color',.143,840)
        tint=f.mix(.55 if key=='oxide' else .29,
                   m.diffuse_color,rust,'Temper',-360,585)
    else:
        tint=f.mix(.49,m.diffuse_color,wave,'Mottling',-365,550,'MULTIPLY')
    if key=='alloy':
        # Stock was linished around the tube. The rough axis of its reflection
        # is across the grain along the shaft. Give the tangent in world space.
        tangent=f.node('VectorTransform','Along repair',-780,-440)
        tangent.vector_type='VECTOR'
        tangent.convert_from='OBJECT'
        tangent.convert_to='WORLD'
        f.feed(tangent.inputs[0],(1,0,0))
        f.put('Tangent',tangent.outputs[0])
        f.put('Anisotropic',.74)
        tint=heat_band(f,wave,tint)
        wipe=f.ramp(lines,[(.18,'#545860'),(.484,'#BABEC6'),(.7,'#FCF6E7')],
                    'Satin striations',-128,358)
        tint=f.mix(.26,tint,wipe,'Last pass',499,565)
    f.put('Base Color',tint)

def heat_band(f,wave,tint):
    """Short straw / blue heat tint just inboard of the two weld toes."""
    sep=f.node('SeparateXYZ','Along the sleeve',-1010,920)
    f.feed(sep.inputs[0],f.co)
    def mathnode(name,op,x,y,p,q):
        node=f.node('Math',name,x,y)
        node.operation=op
        f.feed(node.inputs[0],p)
        if q is not None: f.feed(node.inputs[1],q)
        return node.outputs[0]
    along=mathnode('Midspan','ADD',-765,1010,sep.outputs[0],sum(SPLICE)*.5)
    near=mathnode('Weld end','ABSOLUTE',-530,1040,along,None)
    wobble=mathnode('Local heat','MULTIPLY',-785,711,wave,.007)
    pos=mathnode('Offset','ADD',-307,1100,near,wobble)
    pos=mathnode('To edge','MULTIPLY',-62,1190,pos,2/(SPLICE[1]-SPLICE[0]))
    straw=f.ramp(pos,[(.68,'#CDBFA0'),(.754,'#CEAA63'),(.828,'#8A5E53'),
                      (.889,'#464E6A'),(.945,'#655F50'),(1,'#A18460')],'Temper',125,1115)
    mask=f.ramp(pos,[(.64,0),(.805,.79),(.88,.91),(.969,.81)],'Ground back',144,1400)
    return f.mix(mask,tint,straw,'Colour on hot steel',428,906)

def textile(m,pics):
    """Wax and rubbed-away dye on linen binding. Warp along the short axis."""
    f=Finish(m,pics)
    weather=f.noise('Soaked linen',.006,620,detail=4)
    yarn=f.noise('Raised warp',.00069,220,(1,1,.17),detail=2)
    cross=f.noise('Weft',.00058,-195,(.24,.24,1),detail=2)
    grain=f.mix(.51,yarn,cross,'Open weave',-728,-28)
    base=f.ramp(weather,[(.19,'#382F25'),(.45,'#726139'),(.59,'#9C8849'),(.72,'#BEA664')],
                'Dye loss',-670,570)
    f.put('Base Color',f.mix(.33,base,grain,'Crazed wax',63,425,'MULTIPLY'))
    f.put('Normal',f.bump(grain,.18,.72))
    f.put('Sheen Weight',.13)
    f.put('Roughness',f.ramp(weather,[(.26,.42),(.60,.69)],'Damp cloth',-346,-140))

def prepare_materials(g):
    pics={}
    textile(g.m['tape'],pics)
    painted(g.m['paint'],pics)
    painted(g.m['socket'],pics,True)
    for key in ('alloy','inox','polish','old','weld','black','primer','oxide','salt','yellow','jacket'):
        bare_metal(g.m[key],pics,key)

# ---------- Batch mesh construction ----------

class Parts:
    """Accumulate fixed parts by fabrication step, retaining per-face materials."""
    def __init__(self, g):
        self.g = g
        self.v, self.f, self.s, self.m = [], [], [], {}
        self.indices = []
    def face(self, points, mat, smooth=False):
        self.f.append(points)
        self.s.append(smooth)
        self.indices.append(self.m.setdefault(mat,len(self.m)))
    def box(self, c, d, mat, transform=None):
        k = len(self.v)
        for signs in shared._SIGNS:
            p=Vector([a*b*.5 for a,b in zip(signs,d)])
            self.v.append(Vector(c)+(transform@p if transform else p))
        for f in shared._BOX_FACES: self.face(tuple(k+i for i in f),mat)
    def grid(self, rows, mat, caps=False, closed=True, smooth=True, reverse=False):
        n = len(rows[0])
        start=len(self.v)
        for j,row in enumerate(rows):
            k=len(self.v)
            self.v.extend(row)
            if j:
                for a in range(n if closed else n-1):
                    b=(a+1)%n
                    q=(k+a-n,k+b-n,k+b,k+a)
                    self.face(q[::-1] if reverse else q,mat if isinstance(mat,str) else mat[j-1],smooth)
        if caps:
            self.face(tuple(range(start,start+n))[::-1],mat if isinstance(mat,str) else mat[0])
            self.face(tuple(range(k,k+n)),mat if isinstance(mat,str) else mat[-1])
    def rod(self,a,b,r,mat,n=12,phase=0):
        a,b=Vector(a),Vector(b)
        d=(b-a).normalized()
        u=d.orthogonal().normalized()
        v=d.cross(u)
        circle=[r*(u*cos(i*tau/n+phase)+v*sin(i*tau/n+phase)) for i in range(n)]
        self.grid([[p+k for k in circle] for p in (a,b)],mat,True,smooth=n>8)
    def tube(self, pts, r, mat, n=8, loop=False):
        pts=[Vector(p) for p in pts]
        rows=[]
        for i,p in enumerate(pts):
            a=pts[(i-1)%len(pts)] if loop or i else p
            b=pts[(i+1)%len(pts)] if loop or i+1<len(pts) else p
            d=(b-a).normalized()
            if i==0: u=d.orthogonal().normalized()
            v=d.cross(u).normalized()
            u=v.cross(d)
            rows.append([p+r*(u*cos(k*tau/n)+v*sin(k*tau/n)) for k in range(n)])
        if loop: rows.append(rows[0])
        self.grid(rows,mat,not loop)
    def end(self,name,bevel=0,local=True):
        mesh=bpy.data.meshes.new(PREFIX+name)
        mesh.from_pydata(self.v,[],self.f)
        for key in self.m: mesh.materials.append(self.g.m[key])
        mesh.polygons.foreach_set('material_index',self.indices)
        mesh.polygons.foreach_set('use_smooth',self.s)
        mesh.update()
        ob=bpy.data.objects.new(mesh.name,mesh)
        self.g.collection.objects.link(ob)
        if local:
            ob.location = base.RAIL_END
            ob.rotation_euler.z=self.g.yaw
        if bevel:
            b=ob.modifiers.new(PREFIX+'Edge roll','BEVEL')
            b.width,b.segments=bevel,2
            b.limit_method='ANGLE'
            b.angle_limit=.53
            b.harden_normals=True
        return ob

class Gallery:
    def __init__(self):
        self.collection=bpy.data.collections.new('GALLERY')
        bpy.context.scene.collection.children.link(self.collection)
        self.m=finishes()
        self.dz=base.RAIL_Z-base.GALLERY_Z
        d=Vector(base.RAIL_END)-Vector(base.RAIL_BEND)
        self.yaw=atan2(d.y,d.x)
        self.length=d.length
        self.rot=Matrix.Rotation(self.yaw,3,'Z')
    def world(self,p): return Vector(base.RAIL_END)+self.rot@Vector(p)
    def local(self,p): return self.rot.transposed()@(Vector(p)-Vector(base.RAIL_END))

# ---------- Structure in world coordinates ----------

def walk(g):
    w,d=base.GALLERY_SIZE
    y,z=base.GALLERY_Y,base.GALLERY_Z
    q=Parts(g)
    # Two transverse seats carry the walk at its ends.
    for x,sy,sz in base.SEATS:
        q.box((x,sy-.041,sz),(.72,.086,.86),'frame')
        q.box((x,y,sz),(.038,d-.02,.81),'frame')
        for side in [-1,1]:
            q.box((x,y,sz+.405*side),(.37,d-.024,.035),'frame')
            q.rod((x,y+side*1.52,sz-.36),(x-side*.91,y+side*1.52,sz+.35),.044,'frame')
    for sign in [-1,1]:
        yy=y+sign*(d*.5-.187)
        q.box((0,yy,z-.54),(w-.01,.025,.91),'frame')
        for offset in (-.465,.471):
            q.box((0,yy,z-.54+offset),(w-.015,.328,.038),'frame')
        for j in range(-9,10):
            q.box((1.32*j,yy,z-.54),(.022,.252,.89),'frame')
        # Scupper mouths cut all the way through the bottom edge.
        edge=y+sign*(d*.5-.018)
        q.box((0,edge,z+.107),(w,.017,.105),'socket')
        xx=-w/2
        openings=[pos+sign*offset for pos,offset in SCUPPERS]
        for limit in openings+[w/2]:
            q.box(((xx+limit)/2,edge,z+.008),(limit-xx,.017,.094),'socket')
            xx=limit+.14
    for i in range(21):
        x=(i-10)*w/20
        q.box((x*.996,y,z-.162),(.053,d-.13,.224),'frame')
    q.end('Seated deck girders and toe boards',local=False)
    for j in range(PANEL_COUNT):
        q=Parts(g)
        size=w/PANEL_COUNT
        x=(j+.5)*size-w*.5
        for i in range(BEARING_BARS):
            bx=x+(i/(BEARING_BARS-1)-.5)*(size-.021)
            q.box((bx,y,z-.026),(.005,d-.07,.052),'grate')
        for i in range(CROSS_BARS):
            by=y+(i/(CROSS_BARS-1)-.5)*(d-.1)
            q.box((x,by,z-.005),(size-.017,.007,.009),'grate')
        q.end('Grille bay %02d'%(j+1),local=False)

def guard(g):
    q=Parts(g)
    z=base.RAIL_Z
    y=base.GALLERY_Y
    w,d=base.GALLERY_SIZE
    west=(-w*.5+.083,y+d/2-.09,z)
    east=(w*.5-.083,west[1],z)
    gate=(GATE_X,base.RAIL_END[1],z)
    a=Vector(base.RAIL_BEND)
    for run in ((a,west),(gate,east),(west,(west[0],y-d/2+.09,z)),(east,(east[0],y-d/2+.09,z)),
                ((west[0],y-d/2+.09,z),(east[0],y-d/2+.09,z))):
        p,b=map(Vector,run)
        n=round((b-p).length/1.68)
        for r,h in ((R,0),(.018,.542)):
            q.rod(p-Z*h,b-Z*h,r,'paint')
        for i in range(n):
            u=p.lerp(b,i/n)
            q.rod(u-Z*g.dz,u,.027,'paint')
            q.box(u-Z*(g.dz-.012),(.132,.12,.027),'frame')
    q.rod(a-Z*.542,Vector(base.RAIL_END)-Z*.542,.018,'paint')
    q.rod(a-X*.074,a+X*.074,.04,'socket',16)
    q.end('Perimeter rails',local=False)
    chain_gate(g,gate)
    shoes_and_knees(g)

def shoes_and_knees(g):
    """Transfer the rail load into the transverse stiffeners. An open lower
    arris and triangular gussets articulate the silhouette in the harbour view.
    """
    q=Parts(g)
    y,z=base.GALLERY_Y,base.GALLERY_Z
    w,d=base.GALLERY_SIZE
    for sign in (-1,1):
        outer=y+sign*(d*.5-.19)
        for x in (base.SEATS[0][0],-8.85,-4.77,4.77,8.85,base.SEATS[1][0]):
            # Lower turn of flange rests against a pair of clipped knees.
            for dx in (-.122,.122):
                p=Vector((x+dx,outer,z-1.002))
                pts=[p+Z*.007,p-Y*.58*sign+Z*.007,
                     p-Y*.133*sign-Z*.164,p-Z*.164]
                if sign<0: pts.reverse()
                q.grid([[v+X*a for v in pts] for a in [-.010,.010]],'frame',True,smooth=False)
            q.box((x,outer-sign*.05,z-1.166),(.322,.162,.023),'frame')
            q.box((x,outer-sign*.29,z-1.000),(.325,.615,.022),'frame')
        # Corner returns close the kick strip without closing the scuppers.
        q.box(((w/2-.012)*sign,y,z+.065),(.019,d-.038,.179),'socket')
    # Under each terminal, the base is on a short extra pair of bearer bars.
    for p in (Vector(base.RAIL_END),Vector((GATE_X,base.RAIL_END[1],base.RAIL_Z))):
        c=p-Z*g.dz
        q.box(c-Z*.067,(.235,.235,.041),'frame')
        for dx in (-.081,.081):
            q.box((p.x+dx,y,z-.143),(.024,d-.384,.126),'frame')
    q.end('Knees and gate bearers',local=False)
    q=Parts(g)
    for x in (-.066,.066):
        for y in (-.064,.064):
            c=Vector((x,y,-g.dz))
            q.rod(c+Z*.023,c+Z*.027,.018,'old',16)
            q.rod(c+Z*.026,c+Z*.039,.014,'socket',6,.2+x*3)
    q.end('Post shoe pins')

def chain_gate(g,gate):
    """Interlocked links. Sample by arc length, alternating the link plane."""
    q=Parts(g)
    bosses=Parts(g)
    pin_z=base.RAIL_Z-.886
    off=.062
    left=Vector((base.RAIL_END[0],gate[1],pin_z))
    right=Vector((gate[0],gate[1],pin_z))
    length=right.x-left.x-2*off
    radius=1.78
    # Under tension the pin seats at the end of each link. Solve the
    # effective centre-to-centre span including the fall to these centres.
    for _ in range(5):
        h=.5*length/radius
        arc=radius*sinh(h)
        take_up=arc/(GATE_LINKS-1)-.00491
        to_link=off+.001+take_up/cosh(h)
        fall=take_up*sinh(h)/cosh(h)
        length=right.x-left.x-2*to_link
    for sign,anchor in [(1,left),(-1,right)]:
        bosses.rod(anchor-Z*.032,anchor+Z*.032,.034,'socket',16)
        tang=X*sign
        pin=Z if sign>0 else Y
        for side in [-1,1]:
            c=anchor+tang*.048+pin*side*.019
            dims=(.047,.031,.007) if sign>0 else (.047,.007,.031)
            bosses.box(c,dims,'old')
        tip=anchor+tang*(off+.001)
        bosses.rod(tip-pin*.027,tip+pin*.027,.0051,'polish')
        bosses.rod(tip+pin*.022,tip+pin*.026,.01,'old')
    bosses.end('Forks for low chain',local=False)
    # End links fit between the ears of the forks.
    for i in range(GATE_LINKS):
        s=i*(2*arc/(GATE_LINKS-1))-arc
        x=radius*asinh(s/radius)
        center=left-Z*fall+X*(to_link+x+length*.5)+Z*(radius*cosh(x/radius)-radius*cosh(.5*length/radius))
        u=(X+Z*sinh(x/radius)).normalized()
        v=Y if i%2==0 else u.cross(Y)
        a=tau/12
        half=.5*(2*arc/(GATE_LINKS-1))+.00365-.0106
        q.tube([center+u*((half if j<6 else -half)+.0106*cos(a*(j-2.5)))+
                v*.0106*sin(a*(j-2.5)) for j in range(12)],.00365,'old',6,True)
    q.end('Lowered chain gate',local=False)

# ---------- Tube, socket and welded repair ----------

def section(s):
    """Centre, outer normal. The elbow turns between stations +/- ELBOW."""
    if s>=ELBOW: return -X*s,Z
    if s<=-ELBOW: return Z*s,X
    a=pi*.25*(1-s/ELBOW)
    n=sin(a)*X+cos(a)*Z
    return (n-X-Z)*ELBOW,n

def polar(s,t,r=R):
    p,n=section(s)
    return p+(n*sin(t)-Y*cos(t))*r

def turn(q, profile, mat, n=64, segments=True):
    rows=[]
    for s,r in profile:
        c,e=section(s)
        rows.append([c+(e*sin(tau*i/n)-Y*cos(tau*i/n))*r for i in range(n)])
    q.grid(rows,mat,segments)

def handrail(g):
    q=Parts(g)
    q.box((0,0,-g.dz+.011),(.182,.18,.026),'frame')
    turn(q,[(-g.dz+.01,.048),(-g.dz+.117,.048),(-g.dz+.136,.035)],'socket',24)
    q.end('Footplate and socket')
    bent_tube(g)
    ferrules(g)
    splice(g)
    repair_stamp(g)
    alloy_specks(g)
    q=Parts(g)
    lug=g.local(base.TAG)
    q.tube([lug+X*.010*cos(i*tau/28)+Z*(.009*sin(i*tau/28)-.005) for i in range(28)],.0028,'old',10,True)
    q.end('Permit pad eye')

def helix(q, c, direction, pitch, turns, root, depth, mat, steps=24, phase=0):
    """Machine-cut crest, flanks, and a little root exposed between turns."""
    d=direction.normalized()
    u=d.orthogonal().normalized()
    v=d.cross(u)
    grid=[]
    for i in range(round(turns*steps)+1):
        a=phase+tau*i/steps
        n=u*cos(a)+v*sin(a)
        taper=min(1.,(i+1)/6,(turns*steps+1-i)/6)
        grid.append([c+d*(pitch*(i/steps+t))+n*(root+r*depth*taper)
                     for t,r in [(-.44,-.09),(-.10,.99),(.075,1),(.44,-.09)]])
    q.grid(grid,mat,closed=False,reverse=True)

def ferrules(g):
    collars,thread=Parts(g),Parts(g)
    for s,flip in [(-.097,-1),(.125,1)]:
        # Forged threaded socket, a pair of narrow tool marks.
        profile=[(-14,29.98),(-13.7,31.1),(-13,33.7),(-11,35.9),(-9,36.65),
                 (-6,36.8),(-5,36.75),(-4.4,36.4),(-4,36.75),
                 (6,36.8),(7,36.1),(7.6,36.75),(9.8,36.75),(11,36.3),
                 (11.8,35),(12,32.0),(11.8,30.0)]
        turn(collars,sorted((s+flip*u*.001,r*.001) for u,r in profile),'socket',80)
        c=(Z if flip<0 else X)*(-1)
        # Cut the exposed thread into a slightly smaller root.
        start=c*(abs(s)+.011)
        thread.rod(start,start+c*.0092,.0309,'black',64)
        helix(thread,start+c*.0006,c,.0019,4.35,.0309,.00122,'old',62)
        turn(collars,[(s-.006,.0362),(s-.005,.03694),(s-.0048,.03698),
                      (s-.0042,.0361)],'oxide',64,False)
    collars.end('Threaded socket pair')
    thread.end('Exposed pipe thread')

def splice(g):
    shell,seams=Parts(g),Parts(g)
    a,b=SPLICE
    # A thin-wall rolled sleeve with eased ends and a central brushed land.
    # Round the lands where the welder dressed back the stock. A fine
    # scoring line at the limit of the grinder catches grazing light.
    form=[(a,.030),(a+.002,.033),(a+.0056,.03486),(a+.0072,.03515),
          (a+.0086,.03542),(a+.0094,.03517),(a+.00978,.03547),(a+.0111,.03555),
          (b-.0133,.03555),(b-.013,.03542),(b-.0126,.03555),(b-.0103,.03555),
          (b-.0098,.03531),(b-.0094,.03543),(b-.007,.03515),(b-.004,.035),(b,.030)]
    rows=[]
    for s,r in form:
        edge=min(s-a,b-s)
        roll=min(1.,max(0.,(.013-edge)/.003))
        ring=[]
        for i in range(112):
            t=tau*i/112
            wander=.00046*sin(5*t+s*11)+.00017*sin(t*17)+.00012*sin(34*t)
            cut=.000086*sin(t*9+23*s)+.00007*cos(t*14+s*127)
            ring.append(polar(s+roll*wander,t,r+roll*cut))
        rows.append(ring)
    shell.grid(rows,'alloy',True)
    shell.end('New field splice')
    for s,h in [(a,1),(b,-1)]:
        # The dark cut under the toe gives way to a convex fillet.
        turn(seams,sorted((s+h*dx*.001,r*.001) for dx,r in
              [(-7.1,30.05),(-6.2,30.55),(-3,30.7),(-1,30.7)]),'black',72,False)
        rows=[]
        for x,r in [(-5.5,30.1),(-4.9,31.2),(-3.9,32.5),(-2.2,34.2),(-.6,35.35),
                    (1.,35.94),(2.6,36.07),(3.8,35.99),(4.9,35.7),(5.4,35.1),(5.6,34.75)]:
            row=[]
            for i in range(WELD_RIPPLES*5):
                t=tau*i/(WELD_RIPPLES*5)
                wave=WELD_RIPPLES*t+1.62*sin(t*5)+.8*cos(11*t)+.37*sin(17*t+4*s)+.21*(x-.5)**2-4*s
                tooth=.53*sin(wave)+.43*cos(wave*2)
                run=.97*sin(7*t+1)+.49*sin(17*t+3*s)+.33*cos(39*t)+.17*sin(87*t)
                amp=1+.37*sin(8*t)+.24*sin(11*t)+.13*sin(19*t)
                dr=(.165*tooth*amp+.29*sin(10*t)+.18*cos(t*29)+.093*sin(123*t))
                row.append(polar(s+h*.001*(x+run-.16*tooth),t,.001*(r+dr)))
            rows.append(row)
        seams.grid(rows,'weld',reverse=h<0)
    seams.end('Scalloped weld and capillary cut')

def alloy_specks(g):
    """Small drops of weld metal sticking just beside the run."""
    rng=random.Random(SEED+18)
    q=Parts(g)
    for i in range(SPATTER_COUNT):
        t=rng.choice([-.08,-.49,-.69,-1.38,-1.85])+rng.uniform(-.087,.087)
        s=SPLICE[0]+rng.uniform(.0082,.0166)
        if -1.085<t<-.74: t-=.53
        r=.03555
        a=rng.uniform(.00018,.00066)
        center=polar(s,t,r)
        normal=(center-section(s)[0]).normalized()
        rows=[]
        n=normal.cross(X)
        for v,h in [(1,-.18),(.91,.27),(.45,.57),(.10,.67)]:
            rows.append([center+a*(normal*h+v*(X*cos(j*tau/7)+n*sin(j*tau/7))) for j in range(7)])
        q.grid(rows,rng.choice(['oxide','weld','old']),True)
    q.end('Spatter clinging to ground sleeve')

def repair_stamp(g):
    # Incomplete die strike on the ground area of the sleeve, 09 03 90.
    strokes={'0':[(.7,0),(.2,0),(0,.19),(0,.81),(.22,1),(.68,1),(.9,.81),(.9,.19),(.7,0)],
             '9':[(.1,.02),(.55,0),(.89,.25),(.89,.8),(.67,1),(.18,1),(0,.77),
                  (.02,.6),(.16,.49),(.6,.51),(.88,.62)],
             '3':[(0,1),(.84,1),(.44,.58),(.72,.56),(.89,.38),(.87,.16),(.66,0),(.15,0),(0,.17)]}
    q=Parts(g)
    for j,digit in enumerate('090390'):
        left=.239-j*.00715-(j//2)*.0031
        line=strokes[digit]
        if j==0: line=line[1:]
        if j==2: line=line[1:]
        if j==5: line=line[:-1]
        for mat,dz,r in [('polish',-.00021,.00051),('black',.000052,.000339)]:
            pts=[polar(left-.00487*x,-.899+.219*y+.012*sin(j*4),.03555+dz) for x,y in line]
            q.tube(pts,r,mat,6)
    q.end('Fitter partial date 09 03 90')

# ---------- Earthing lead and cast saddles ----------

def cleats(g):
    # Tapered socket backs secure the little bonding lead to the away side.
    q=Parts(g)
    for s in CLIPS:
        q.box((.028,.032,s),(.027,.016,.023),'socket')
        q.rod((.031,.025,s),(.031,.051,s),.004,'old')
        q.rod((.031,.040,s),(.031,.048,s),.008,'old',6)
        q.rod((.031,.020,s),(.031,.027,s),.008,'old',6)
        if s==CLIPS[0]:
            q.rod((.031,.044,s-.014),(.031,.044,s+.014),.006,'old')
        else:
            root=Vector((.031,.044,s))
            rows=[]
            for h,r in ((-12,2.8),(-13.49,3.21),(-13.94,3.52),(-14.04,4.0),
                        (-14,4.7),(-13.79,5.22),(-13.15,5.81),(-12.03,6.),(14,6.)):
                rows.append([root+.001*(Z*h+r*(X*cos(i*tau/24)+Y*sin(i*tau/24)))
                             for i in range(24)])
            q.grid(rows,['black','oxide','old','weld','inox','weld','old','old'],True)
    q.end('Lead cleats',.0006)
    wire_and_binding(g)

def cable_point(u):
    a,b=CLIPS
    # The wire was doubled over to clear the fixing. It retains two kinks
    # and a flatter middle. The axial tangents terminate inside the ferrules.
    w=sin(pi*u)**2
    return Vector((.031+w*(.0106+.0022*sin(3*pi*u+.23)+.0021*sin(5*pi*u-.3)),
                   .044+w*(.0094-.0015*cos(tau*u)+.00195*sin(6*pi*u+.18)),
                   a+(b-a)*u))

def cable_offset(u,t,r):
    return cable_point(u)+r*(X*cos(t)-Y*sin(t))

def binding_edge(q,rows):
    # Return the torn cloth against the jacket and drop the last warp yarn.
    lip=[]
    for j in [0,8]:
        path=[row[j] for row in rows]
        q.tube(path,.00016,'tape',5)
    for i in range(68,len(rows)):
        v=rows[i]
        lip.append([v[8],v[8]*.27+v[7]*.73,v[7]+Vector((0.,0.,-.00014))])
    q.grid(lip,'tape',closed=False)
    end=rows[-1]
    q.grid([end,[p+Vector((-.00021,.00012,0)) for p in end]],'tape',closed=False)
    for j in range(3,9):
        p=end[j]
        a=.0024+.00038*(j-3)
        q.tube([p,p+X*.0007-Y*.00021,p+X*.0015-Y*.0005-Z*.00047,
              p+X*(a*.9)-Y*.0004-Z*(.0012+.00046*sin(j*3)),
              p+X*a-Y*.0002-Z*(.0016+.0006*sin(3*j))],.000139,'tape',5)

def jacket_radius(u):
    # Bulge from the buried crimp and slight constriction under the band.
    return .00432+.00039/(1+((u-.643)/.049)**6)-.00013/(1+((u-.74)/.011)**4)

def jacket_and_legend(q):
    rows=[]
    for i in range(59):
        u=i/58
        rows.append([cable_offset(u,tau*k/18,jacket_radius(u)) for k in range(18)])
    q.grid(rows,'jacket',True)
    # Fragment of the size marking on the visible 80 mm of vulcanised rubber.
    # Transfer print follows the compound curve and its fine raised parting line.
    glyphs=[[(0,1.4),(.8,2),(.8,0)],[(0,0),(1.5,0)],
            [(1.33,2),(.5,1.94),(0,1.44),(0,.2),(.27,0),(1.18,0),(1.41,.28),
             (1.41,.66),(1.14,.89),(.26,.89),(0,.7)],
            [(0,.96),(0,0),(0,.71),(.36,1),(.77,.87),(.81,0),(.81,.7),
             (1.2,.97),(1.55,.81),(1.55,0)],
            [(0,.86),(0,0),(0,.71),(.36,1),(.77,.87),(.81,0),(.81,.7),
             (1.2,.97),(1.55,.81),(1.55,0)],
            [(.1,1.74),(.38,2),(.86,2),(.95,1.6),(0,.93),(1,.93)]]
    for x0,line in zip([0,0,2.4,5.8,8.,10.3],glyphs):
        pts=[]
        for x,y in line:
            u=.438+.0088*(x0+x)
            t=.8-.31*y+.09*sin(u*9)
            pts.append(cable_offset(u,t,jacket_radius(u)+.000021))
        q.tube(pts,.000155,'print',5)
    q.tube([cable_offset(u,.017+.12*sin(7*u),jacket_radius(u)-.000085)
            for u in [.31+.011*j for j in range(50)]],.000196,'jacket',5)
    # Short boots at each end of a black shrink sleeve over the crimp.
    rows=[]
    for u,r in [(.593,.00423),(.597,.00488),(.606,.00496),(.632,.00506),
                (.67,.00509),(.689,.00501),(.696,.00441),(.697,.00426)]:
        rows.append([cable_offset(u,i*tau/22,r) for i in range(22)])
    q.grid(rows,'tyre')

def restraint(q,u,r,theta,length,fall):
    # Ridged cable tie. One wraps the linen, the other binds the crimp sleeve.
    rows=[]
    for h,rise in ((-1.71,-.42),(-1.67,.51),(-1.38,.78),(1.38,.76),(1.7,.48),(1.72,-.42)):
        rows.append([cable_offset(u+h/.16*.001+.0018*sin(tau*i/22),
                                  tau*i/22,r+.001*rise) for i in range(22)])
    q.grid(rows,'tyre')
    v=X*cos(theta)-Y*sin(theta)
    d=-X*sin(theta)-Y*cos(theta)
    c=cable_point(u)+v*(r+.0014)
    bevel=[(-1.46,-2.36),(-.97,-2.81),(1.29,-2.81),(1.71,-2.21),
           (1.71,1.81),(1.29,2.73),(-1.46,2.73)]
    q.grid([[c+v*.001*x+d*.001*y+Z*h for x,y in bevel] for h in (-.00254,.00254)],
           'tyre',True,smooth=False,reverse=True)
    q.box(c+d*.00278,(.0023,.00037,.0037), 'black', Matrix.Rotation(-theta,3,'Z'))
    # The nylon end has been folded back by the fitter.
    rows=[]
    for i in range(9):
        a=i/8
        p=c+v*(.0005+.0031*a*a)+d*(.0021+a*length)+Z*fall*a*a
        rows.append([p+Z*b*.00153+v*h*.000386 for b,h in [(-1,-1),(-1,1),(1,1),(1,-1)]])
    q.grid(rows,'tyre',True,smooth=False,reverse=True)

def moving_warp(g,wire,pivot):
    """The unravelling last 21 mm of the same tape. Anchor points and torn
    ends stay on the lead when the whole assembly rolls in its cleats.
    """
    q=Parts(g)
    root=cable_offset(.271,1.53,.00519)
    upper=[]
    lower=[]
    for j in range(14):
        a=j/13
        row=[]
        back=[]
        for k in range(8):
            t=k/7-.5
            u=a*(1+.11*a**8*sin(k*4+.23)-.13*abs(t))
            mid=root-X*(.021*u-.0011*sin(4*u))+Y*(.0028*u*u-.0023*sin(3.77*u))                +Z*(-.00713*t-.0038*u*u-.0011*sin(u*7+.4*t))
            mid+=Y*(t*(.0063*u+.00096*sin(8*u))+.00056*sin(4*t+.7)*sin(u*pi))
            row.append(mid)
            back.append(mid+Y*.00026)
        upper.append(row)
        lower.append(back)
    q.grid(upper,'tape',closed=False)
    q.grid(lower,'tape',closed=False,reverse=True)
    q.grid([upper[-1],lower[-1]],'tape',closed=False)
    for side in [0,-1]:
        q.grid([[r[side] for r in mesh] for mesh in (upper,lower)],
               'tape',closed=False,reverse=side==0)
    for j in (0,1,3,4,5,7):
        tip=upper[-1][j]
        q.tube([tip,tip-.0011*X+Y*.00046-Z*.0001,tip-.0023*X+Y*.0011+Z*.00029*cos(j),
                tip-(.0029+.00063*(j%4))*X+Y*(.00137+.0006*sin(j))+Z*.001*sin(1.78*j)],.00013,'tape',5)
    ob=q.end('Weathered edge of binding')
    ob.parent=wire
    ob.location=root-pivot
    ob.rotation_euler.z=0.
    ob.data.transform(Matrix.Translation(-root))
    basis=ob.shape_key_add(name=PREFIX+'Rest')
    ob.data.shape_keys.name=PREFIX+'Wind on frayed tape'
    for i,name in enumerate(['Lift','Twist']):
        key=ob.shape_key_add(name=PREFIX+name)
        key.slider_min=-1
        for point,original in zip(key.data,basis.data):
            p=original.co
            u=max(-p.x/.021,0.)
            if i==0:
                point.co=p+u**1.58*(.00159*Y+.00041*X+.00764*Z)
            else:
                point.co=p+u*(.00343*Y-.00238*Z+.48*p.z*Y)
        for frame in range(-6,150,2):
            gust=.56+.22*sin(.145*frame)+.17*sin(.062*frame+.61)
            if i==0:
                key.value=gust*(.72*sin(frame*.69)+.29*sin(frame*1.09+.13)+.18*cos(.38*frame))
            else:
                key.value=(.9-.37*gust)*(.73*sin(.69*frame-.84)+.42*cos(.31*frame+.77))
            key.keyframe_insert('value',frame=frame)
    ob.data.shape_keys.animation_data.action.name=PREFIX+'Twitch in the torn binding'

def wire_and_binding(g):
    q=Parts(g)
    # Tinned copper strands in a wrapped protective jacket.
    jacket_and_legend(q)
    restraint(q,.205,.00549,-.08,.0102,-.0032)
    restraint(q,.664,.00502,-.77,.0092,-.0022)
    for u0,v in [(.0625,1),(.9375,-1)]:
        rows=[]
        for offset,r in [(0,.0065),(.016,.0065),(.024,.0063),
                         (.061,.0058),(.075,.0056),(.077,.0042)]:
            rows.append([cable_offset(u0+offset*v,i*tau/20,r) for i in range(20)])
        q.grid(rows,['old','old','old','polish','black'],reverse=v<0)
        for f in (.024,.043):
            q.tube([cable_offset(u0+f*v,i*tau/22,.00608) for i in range(22)],.00055,'old',6,True)
    # Waxed binding is skewed around the wire in two overlapping turns.
    rows=[]
    for i in range(86):
        t=i*.169-1.19
        u=.147+.095*i/85
        r=.00457+.00067*i/85
        r+=.0004*sin(t+.1)*sin(i*pi/85)
        row=[]
        for j in range(9):
            v=u+j*.0094+.003*sin(2*t)+.0018*sin(j*2+i)
            fresh=.00015*sin(4*t+j)*sin(.35*j)
            if i>77: fresh+=.00207*((i-77)/8)**2*(.73+.27*sin(j))
            row.append(cable_offset(v,t,r+fresh))
        rows.append(row)
    q.grid(rows,'tape',closed=False,reverse=True)
    binding_edge(q,rows)
    for j in [0,1,2]:
        p=rows[-1][j]
        path=[p,p+Vector((-.00055,-.00034,-.00018)),p+Vector((-.00116,-.00045,-.00057)),
              p+Vector((-.00028*j-.00135,-.00002*j,-.0002*j))]
        q.tube(path,.000135,'tape',5)
    ob=q.end('Retained bond with waxed wrap')
    pivot=cable_point(0)
    ob.data.transform(Matrix.Translation(-pivot))
    ob.location=g.world(pivot)
    # Hinged about the two cleat centres. Local-frame keys include shutter handles.
    for f in range(-4,223,2):
        gust=.48+.19*sin(.24*f)+.31*sin(.059*f+.22)
        yaw=.189*gust*(sin(f*.195)+.46*sin(f*.481+.66)+.13*cos(f*.75+.27))
        ob.rotation_euler.z=g.yaw+yaw
        ob.keyframe_insert('rotation_euler',index=2,frame=f)
    ob.animation_data.action.name=PREFIX+'Bond flex'
    moving_warp(g,ob,pivot)

def cotter(q,c,k,d):
    # Split pin through the stud, one leg fully returned.
    tangent=(X+.2*k*Z).normalized()
    up=tangent.cross(d)
    q.tube([c+tangent*x*.001+up*y*.001+d*z*.001 for x,y,z in [
        (-7.3,2,5),(-6.8,1,3),(-6,.61,0),(-4,.61,0),(6,.61,0),
        (8,1.41,0),(9.4,1.49,0),(10.2,.91,0),(10.4,-.1,0),(10,-1,0),
        (9.2,-1.49,0),(8,-1.35,0),(6,-.61,0),(-4,-.61,0),(-5.5,-.9,0),
        (-6.5,-2,-1),(-6.5,-4.3,-3),(-4.5,-6,-4)]],.00059,'polish',8)

def machine_nut(q,c,d,phase,mat,new):
    """A circular tool cuts the chamfers after the hex bar is milled.
    Freeze each flat including its narrow radiused corners in the profile.
    """
    angles=[]
    for i in range(6):
        for a in [-.492,-.434,-.305,-.135,0,.135,.305,.434,.492]:
            angles.append((a+i*pi/3+phase,a))
    rows=[]
    for z,r,scale in [(19.51,8.58,1.),(19.68,8.92,1.),(19.86,9.22,1.),
                       (20.76,10.71,.993),(20.96,11,1.),(28.33,11,1.),
                       (28.52,10.64,.993),(29.57,9.16,1.),(29.77,8.69,1.),
                       (29.83,8.42,1.),(29.83,6.31,1.),(29.68,6.02,1.),
                       (29.11,5.54,1.)]:
        row=[]
        for angle,side in angles:
            radius=min(r,9.23*scale/cos(side))
            p=c+.001*(d*z+(X*cos(angle)+Z*sin(angle))*radius)
            row.append(p)
        rows.append(row)
    mats=[mat]*12
    if not new:
        mats[3]='weld'
        mats[7]='weld'
        mats[8]='weld'
    q.grid(rows,mats)
    # A small punch on the replaced A4 nut. The others are unmarked.
    if new:
        corner=X*cos(phase+.49)+Z*sin(phase+.49)
        p=c+corner*.00735+d*.02983
        q.rod(p,p+d*.000055,.00053,'old',14)
        q.rod(p+d*.000035,p+d*.000064,.00027,'black',12)

def witness_marks(g):
    q=Parts(g)
    for j,s in enumerate(CLIPS):
        c=Z*s+X*.046
        d=-Y
        # On the lower joint the torque stripe continues from the cheek
        # over the washer to a flat. The upper nut has since been changed.
        theta=-1.17 if j else -.67
        rvec=X*cos(theta)+Z*sin(theta)
        wvec=X*sin(theta)-Z*cos(theta)
        line=[(14.95,16.27,.12),(14.2,16.29,.83),(13,16.48,.82),
              (12.9,17.32,.63),(12.74,18.96,.76),(12.62,19.56,.95),
              (11.8,19.62,1),(10.91,19.6,.78),(9.27,19.6,.61)]
        if j:
            line += [(9.32,20.23,.85),(9.34,21.88,1),(9.34,22.94,.83),
                     (9.34,24.47,.68),(9.31,25.81,.88),(9.33,27.73,.53),
                     (9.27,28.15,.16)]
        rng=random.Random(61+j)
        rows=[]
        for k,(radial,depth,breadth) in enumerate(line):
            u=k/(len(line)-1)
            row=[]
            for i,w in enumerate((-1,-.72,-.31,.13,.69,1)):
                across=1.12*breadth*w+.34*sin(6*u)+rng.uniform(-.31,.27)
                h=(.174 if j else .13)*(1-w*w)+rng.uniform(-.071,.048)
                if j and k==11 and i>1: h-=.22
                if i in (0,5): h=-.16
                if depth>20:
                    # Surface of the rotated flat, not the circumscribed circle.
                    radial=(9.23+across*sin(-1.0244-theta))/cos(-1.0244-theta)
                row.append(c+.001*(d*(depth+h*(depth<20))+
                           rvec*(radial+h*(depth>=20))+wvec*across))
            rows.append(row)
        q.grid(rows[:-2] if not j else rows,'yellow',closed=False)
    q.end('Witness flecks on the washers')

def cheeks(q,k,s,j):
    # The forgings swell around the bolt hole. A little daylight remains
    # between the mating ears even when the leather packing is compressed.
    pts=[(23,-18.9),(42,-18.9),(49,-18.1),(56,-14.65),
         (60,-9.55),(61.6,-5.3),(61.6,6.5),(59.2,11.1),(55,15.66),
         (47,18.3),(41,18.7),(23,18.7)]
    if k<0: pts.reverse()
    for sign in (-1,1):
        rows=[]
        for y in (.00871*sign+.00756,.00871*sign-.00756):
            row=[]
            for x,z in pts:
                r=(x-23)/38
                short=(x-.36*j*r+.4*sign*r-.21*r*k)*.001
                row.append((k*short,y,s+z*.001))
            rows.append(row)
        q.grid(rows,'socket',True,smooth=True)
    q.box((k*.038,0,s),(.026,.0038,.029),'black')

def saddle(g):
    threads,pins,nuts=Parts(g),Parts(g),Parts(g)
    for j,s in enumerate(CLIPS):
        q=Parts(g)
        # Cast strap with a split at its centre and the ends swaged flat.
        for side in (-1,1):
            rows=[]
            for h,r in ((-21,29.91),(-21,34),(-20,36),(-18,37.45),
                        (-16,37.55),(16,37.55),(19,36.85),(20.5,35),(20.5,29.91)):
                rows.append([polar(s+h*.001,(pi if side==1 else 0)+
                      (pi-.05)*(i/48-.5),r*.001) for i in range(49)])
            q.grid(rows,'socket',closed=False)
        q.end('Cast saddle %d'%j)
        q=Parts(g)
        for k in (-1,1):
            cheeks(q,k,s,j)
        q.end('Split cheeks %d'%j,.00154)
        q=Parts(g)
        for k in (-1,1):
            c=Z*s+X*.046*k
            d=-Y
            length=.044 if (k==1 and j==0) else .0365+j*.001
            # The east nut on the upper clip was changed at the last inspection.
            new=j==0 and k==1
            finish='inox' if new else 'old'
            phase=.27+k*.24+j*.81
            q.rod(c-d*.023,c+d*length,.005,'old',28)
            q.rod(c-d*.016,c-d*.024,.0107,'socket',6,.66)
            q.rod(c+d*.0162,c+d*.0172,.0134,'oxide' if k==1 and not j else 'black',32)
            q.rod(c+d*.017,c+d*.0196,.0127,'old',36)
            if k==1:
                # Eccentric dark burr around an old centre-punch detent,
                # struck on the cut end of the stud, including a bright arris.
                ctr=c+d*(length+.0002)+X*(.00039-j*.00047)+Z*.0003
                q.rod(ctr-d*.00019,ctr+d*.000073,.00123 if j else .00091,'old',12)
                q.rod(ctr,ctr+d*.000103,.00063 if j else .00047,'black',11)
            machine_nut(nuts,c,d,phase-.25,finish,new)
            q.rod(c+d*.0281,c+d*.02925,.00595,'black',24)
            q.rod(c+d*(length-.0002),c+d*(length+.0002),.00428,'weld',24)
            helix(threads,c+d*.0302,d,.00165,(length-.03095)/.00165,.005,.00094,
                  'polish' if new else 'old',24)
            if k==1: cotter(pins,c+d*(length-.0029),1-j*3.5,d)
        q.end('Lock nuts and studs %d'%j,.00016)
    nuts.end('Turned chamfers on hex stock')
    witness_marks(g)
    threads.end('Stud thread crests')
    pins.end('Split pins turned home')
    cleats(g)

# ---------- Localised damage, crystallisation and retained water ----------

def profile_noise(x,y,period,rng):
    """Band-limited corrosion, in mm, on the developed cylinder."""
    import numpy as np
    x,y=x/period,y/period
    i,j=np.floor(x).astype(int),np.floor(y).astype(int)
    a,b=x-i,y-j
    a,b=a*a*(3-2*a),b*b*(3-2*b)
    data=rng.uniform(-1,1,(191,191))
    return sum(data[(i+k)%191,(j+m)%191]*w*v for k,w in enumerate([1-a,a])
               for m,v in enumerate([1-b,b]))

def curls(g,s,t,r,loss):
    import numpy as np
    q=Parts(g)
    rng=random.Random(SEED+406)
    u_axis=s[:,0]
    v_axis=t[0]*R
    def height(a,b):
        i=int(np.searchsorted(u_axis,a))-1
        j=int(np.searchsorted(v_axis,b))-1
        u=(a-u_axis[i])/(u_axis[i+1]-u_axis[i])
        v=(b-v_axis[j])/(v_axis[j+1]-v_axis[j])
        return float((r[i,j]*(1-v)+r[i,j+1]*v)*(1-u)+(r[i+1,j]*(1-v)+r[i+1,j+1]*v)*u)
    for x,y,L,W,H in CURLS:
        cost=(s-x)**2+((t-y)*R)**2+.00027*(loss-.43)**2
        i,j=np.unravel_index(cost.argmin(),cost.shape)
        a,b=s[i,j],R*t[i,j]
        theta=atan2(loss[i,j+2]-loss[i,j-2],loss[i+2,j]-loss[i-2,j])
        u,v=cos(theta),sin(theta)
        shear=rng.uniform(-.29,.29)
        length=[(1-.35*abs(k*.2-1)+rng.uniform(-.18,.16))*L for k in range(11)]
        top=[]
        back=[]
        for f in (-.21,.0,.32,.68,.92,1.):
            upper=[]
            lower=[]
            for k in range(11):
                o=k*.2-1
                dx=f*length[k]*.001
                dy=(.5*W*o+shear*f*length[k])*.001
                ax=a+u*dx-v*dy
                bx=b+v*dx+u*dy
                h=H*(.19*f+max(f,0)**1.78)*(.96-.11*o*o+.17*o+.07*sin(k*3))-.02
                rad=height(ax,bx)+h*.001
                upper.append(polar(ax,bx/R,rad))
                lower.append(polar(ax,bx/R,rad-.000175))
            top.append(upper)
            back.append(lower)
        q.grid(top,'paint',closed=False)
        q.grid(back,'primer',closed=False,reverse=True)
        q.grid([top[-1],back[-1]],'oxide',closed=False)
        for j in (0,-1):
            q.grid([[row[j] for row in sheet] for sheet in (top,back)],'primer',closed=False,reverse=j==0)
    q.end('Edges of lifting paint')

def bent_tube(g):
    """Give the curled paint an actual profile before the finer pitting shader.
    Bare, yellow and polish are stored at the vertices in one colour attribute.
    Locally sample the tube at ~1 mm, tapering away outside the damaged areas.
    """
    import numpy as np
    rng=np.random.default_rng(SEED)
    stations=np.concatenate([[-g.dz,-.47,-.42,-.409,-.399,-.391,-.382,-.374,-.366,-.358,-.352,-.335],np.linspace(-.314,-.19,125),
               [-.170,-.146,-.131,-.104],np.linspace(-.081,.092,174),
               [.147,.17,.24,.28,.291,.304,.324,.353,.401,.49,.54,.575,g.length]])
    angles=np.concatenate([np.linspace(-pi,-.62,23,endpoint=False),
        np.linspace(-.62,1.83,67,endpoint=False),np.linspace(1.83,pi,16,endpoint=False)])
    s,t=np.meshgrid(stations,angles,indexing='ij')
    x,y=s*1000,t*R*1000
    # Map water invasion and scratch sites separately. Red primer surrounds
    # the bare zinc where two coats of enamel lifted in a single flake.
    warp_x=profile_noise(x,y,7.5,rng)*1.8
    warp_y=profile_noise(x,y,5,rng)*1.29
    n=profile_noise(x,y,3.6,rng)*.182+profile_noise(x,y,1.5,rng)*.197
    loss=np.zeros_like(x)
    yellow=np.zeros_like(x)
    rub=np.zeros_like(x)
    for cs,ct,w,h,rot,old in LOSSES[:CHIPS]:
        dx=x-cs*1000+warp_x
        dy=y-ct*R*1000+warp_y
        u=(dx*cos(rot)+dy*sin(rot))/w
        v=(dy*cos(rot)-dx*sin(rot))/h
        # Scraped flanks where the coating breaks along two different
        # planes. Through the zinc the crack has a short, sharp shoulder.
        if cs in SCRAPES:
            dist=np.maximum(abs(v)+.07*abs(u),abs(u)+.41*abs(v))
            level=1.28-.92*dist+.57*n+.081*profile_noise(x,y,7,rng)
        else:
            dist=np.hypot(u,v)
            level=1.03-.66*dist+n+.128*profile_noise(x,y,7,rng)
        level=np.where(dist<1.73,level,0)
        yellow=np.where(level>loss,old,yellow)
        loss=np.maximum(loss,level)
    # The palm path has an independent seed. Keep the same visible
    # wrist track when adding a nick to the other side of the post.
    rng=np.random.default_rng(SEED+919)
    # Three unequal palm paths burnish both surviving enamel and exposed metal.
    for j,(a,b,theta,w) in enumerate(PALM):
        ratio=np.clip((s-a)/(b-a),0.,1.)
        line=theta+.10*np.sin(ratio*5)+.021*warp_y
        if j==0:
            line+=np.maximum(0,-s-.049)*1.74
        local_width=w*(.86+.14*np.sin(ratio*10+1)+.18*profile_noise(x,y,11,rng))
        buff=np.exp(-np.abs((t-line)*R/local_width)**2.4)
        buff*=np.minimum(1,np.sin(pi*ratio)**.42*1.16)
        rub=np.maximum(rub,buff)
    # Bottom of the depressions is up to 0.32 mm down. A narrow rim curls
    # towards the lamp. Hand wear in the middle flattens this shoulder.
    relief=np.exp(-((loss-.427)/.125)**2)*(.186+.35*n)
    relief-=.32*np.clip((loss-.458)*6,0,1)
    relief*=1-.62*rub
    # The elbow took a glancing blow, leaving a shallow flat and one small
    # shoulder along the scrape. Keep the post axis and horizontal tangents.
    hit=np.hypot((s+.021)/.033,(t-.77+.13*np.sin(58*s))/.59)
    dent=-1.92*np.exp(-hit**3.8)+.46*np.exp(-((hit-1.19)/.21)**2)
    r=R+.001*(relief+dent)
    curls(g,s,t,r,loss)
    rows=[]
    for j,a in enumerate(stations):
        c,e=section(float(a))
        rows.append([c+(e*sin(b)-Y*cos(b))*float(r[j,k]) for k,b in enumerate(angles)])
    q=Parts(g)
    q.grid(rows,'paint',True)
    ob=q.end('Return with delaminated enamel')
    layer=ob.data.attributes.new(PREFIX+'Wear','FLOAT_COLOR','POINT')
    # The last channel tracks the damp crevice below each strap, with a
    # longer run on the downhill side. Hidden portions stay dark under metal.
    reserve=np.zeros_like(loss)
    for z in (CLIPS[0]*1000, CLIPS[1]*1000):
        dz=x-z
        width=np.where(dz<0, 5.3, 3.1)+warp_x*1.5
        reserve=np.maximum(reserve,np.exp(-np.maximum(abs(dz)-20,0)/np.maximum(.68,width)))
    # Gravity carries dark iron oxide out from the low side of each clip.
    # The runs under the first break up as they reach the lower shoulder.
    for start,theta,length,width in ((-.192,.103,.056,1.93),(-.193,1.56,.077,2.18),
                                      (-.193,1.733,.064,.8),(-.352,1.164,.068,1.74),
                                      (-.352,.14,.048,1.39)):
        u=(start-s)/length
        shift=R*1000*(t-theta)+.71*np.sin(u*6)+.58*warp_y
        streak=np.exp(-np.square(shift/width))*np.clip(1-u,0,1)**.53
        dirt=np.clip(.65+.21*profile_noise(x,y,6,rng)+n,.18,1)
        reserve=np.maximum(reserve,np.where(u>0,dirt*streak,0))
    data=np.stack([loss,yellow,rub,reserve],axis=-1)
    layer.data.foreach_set('color',np.clip(data,0.,1.).astype(np.float32).ravel())

def flake_color(f,base,wear,field,dust):
    # Losses break up twice at their limits. Preserve the depth discontinuity
    # in the light, with fragments of yellow clinging under the grey coat.
    attr=f.node('Attribute','Worn by contact',-1700,1940)
    attr.attribute_name=PREFIX+'Wear'
    sep=f.node('SeparateXYZ','Lift, old yellow, polish',-1450,1950)
    f.feed(sep.inputs[0],attr.outputs['Color'])
    grain=f.noise('Salt undercut',.0035,1450,detail=4)
    chips=f.mix(.32,sep.outputs[0],grain,'Surface blisters',-1100,2020)
    chips=f.mix(.29,chips,dust,'Broken edge',-900,1990)
    exposed=f.ramp(chips,[(.456,0),(.464,.55),(.473,1)],'Uncovered',-625,1880)
    # A halo of ground coat surrounds the old strip. Where salt crept past
    # both coats a very narrow shadow separates them from the pitted iron.
    primer=f.ramp(grain,[(.24,'#221E1B'),(.48,'#50281C'),(.61,'#723F22'),(.76,'#897364')],
                  'Micaceous primer',-775,1580)
    zinc=f.ramp(field,[(.36,'#925D18'),(.48,'#D5A33F'),(.64,'#DAC471'),(.71,'#836335')],
                'Handrail yellow',-675,2190)
    spice=f.mix(.64,field,grain,'Thinning finish',-960,2510)
    spice=f.ramp(spice,[(.37,0),(.48,.93),(.54,1),(.596,.47),(.616,.16)],'Rub-through',-710,2510)
    gold=f.mix(1,sep.outputs[1],spice,'Older layer',-338,2110,'MULTIPLY')
    under=f.mix(gold,primer,zinc,'Original caution stripe',-112,1820)
    deep=f.ramp(chips,[(.509,0),(.527,.13),(.559,.98),(.62,1)],'Penetration',-616,2870)
    iron=f.ramp(grain,[(.25,'#1D2022'),(.48,'#27231F'),(.56,'#37332D'),(.699,'#696962')],
                'Old iron',-315,2870)
    under=f.mix(deep,under,iron,'Salt pockets',-105,2660)
    shear=f.ramp(chips,[(.618,0),(.647,.12),(.684,.37),(.754,.61)],'Split ground',-640,3265)
    scuff=f.ramp(dust,[(.27,'#2E3437'),(.5,'#616360'),(.67,'#918B81')],
                 'Cold scrape',-405,3480)
    under=f.mix(shear,under,scuff,'Edges through to steel',-295,3810)
    color=f.mix(exposed,base,under,'Spalled patches',94,1500)
    damp=f.mix(.56,attr.outputs['Alpha'],grain,'Seepage under saddles',-105,3080,'MULTIPLY')
    stain=f.ramp(damp,[(.02,0),(.10,.19),(.25,.52),(.53,.83),(.7,.94)],
                 'Dirt packed in joint',-117,3380)
    clay=f.ramp(damp,[(.03,'#552D1D'),(.17,'#42271A'),(.25,'#39231B'),(.51,'#211A18'),(.65,'#130F12')],
                'Oxide and grease',72,3040)
    color=f.mix(stain,color,clay,'Runoff',300,1730)
    rub=f.mix(.34,sep.outputs[2],grain,'Rubbing',-175,2390)
    polish=f.ramp(rub,[(.29,0),(.46,.12),(.601,.45),(.717,.82),(.803,.984)],
                  'Gloves through enamel',72,2480)
    brushed=f.ramp(dust,[(.32,'#58615D'),(.442,'#687A80'),(.55,'#84959D'),(.71,'#A3B3BC')],
                   'Fine scouring',110,2730)
    color=f.mix(polish,color,brushed,'Stripped to zinc',345,1430)
    polish=f.mix(.67,polish,shear,'Steel exposed',238,3200,'ADD')
    wear=f.mix(.93,wear,exposed,'Lifted edges',140,1940,'ADD')
    return color,wear,polish

def slip(q,path,width,mat,rr=R,thickness=.00023):
    """Tapered discoloured trail over the cylindrical skin."""
    rows=[]
    for s,t,k in path:
        w=width*k/rr
        rows.append([polar(s,t+w*off,rr+thickness*z) for off,z in
                     [(-1,-.32),(-.88,.73),(-.48,1),(.08,1.03),(.72,.83),(1,-.31)]])
    q.grid(rows,mat,closed=False,reverse=path[0][0]>path[-1][0])

def wear(g):
    rng=random.Random(SEED)
    q=Parts(g)
    for j,(s,t,length,r) in enumerate(SEEPS):
        path=[]
        for i in range(24):
            u=i/23
            path.append((s-u*length,t+.028*sin(u*4)+.009*sin(u*17-j)+.036*u,
                         (.65+abs(2*u-1)**3+rng.uniform(-.33,.37))*(.16 if i==23 else 1)))
        slip(q,path,r*.575,'primer',thickness=.000087)
    # Ferrous wash staining the sleeve immediately beyond the heat tint.
    for j in range(4):
        path=[]
        a=SPLICE[0]+.0111
        for i in range(22):
            u=i/21
            path.append((a+u*.00124*(j+1)**1.45+.00045*sin(4*u+j),
                         -1.28+j*.044-(.52+.082*j)*u+.018*sin(8*u+j),
                         (.84+rng.uniform(-.31,.27))*(1-u*.96)))
        slip(q,path,.00063,'oxide',.03555,.000097)
    q.end('Primer sags and iron leach')

def crusts(g):
    q=Parts(g)
    rng=random.Random(SEED+5)
    for s,sign in [(CLIPS[0]-.021,-1),(CLIPS[1]+.0205,1)]:
        rows=[]
        for d,r in [(-.0009,.0323),(.00028,.0315),(.001,.03055),(.0019,.02987)]:
            row=[]
            for i in range(196):
                t=tau*i/196
                k=.69+.41*cos(t*9+sign)+.23*cos(t*19)+.2*cos(t*28)+rng.uniform(-.58,.63)
                row.append(polar(s+sign*d*k,t,r+rng.uniform(-.00025,.00023)))
            rows.append(row)
        q.grid(rows,['oxide','salt','black'],reverse=sign<0)
        for i in range(CRYSTALS_PER_RIM):
            t=rng.choice([.25,.44,.72,1.16,1.53] if sign<0 else [.62,1.25,1.51,1.65]) + rng.uniform(-.14,.19)
            x=s+sign*rng.uniform(.00124,.0053)
            a=rng.uniform(.00024,.00087)
            q.rod(polar(x,t,R-.00039),polar(x,t,R+rng.uniform(.00034,.00086)),
                  a,'salt' if i%6 else 'oxide',5,rng.random())
        # Flaky salt scales at the end of the wet side of each joint.
        for theta,span,lip in ((.14,.153,.41),(.86,.105,.33),(1.31,.178,.35)) if sign<0 else (
                               (.52,.21,.42),(1.44,.18,.35)):
            sheet=[]
            for k in range(18):
                u=k/17
                t=theta+span*u
                reach=lip*sin(pi*u)**.62*rng.uniform(.63,1.54)
                sheet.append([polar(s+sign*.001*(dx*reach+.12*sin(k)),t,.001*(r+rng.uniform(-.23,.17)))
                               for dx,r in ((-.34,32.1),(.22,32.23),(1.52,31.7),
                                               (3.17,30.91),(4.69,29.92))])
            q.grid(sheet,'salt',closed=False,reverse=sign>0)
    q.end('Salt under clip lips')

def retained_rain(g):
    water=surface('Pinned rainwater','#F3F8FD',0,.045)
    p=water.node_tree.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value=1.334
    p.inputs['Transmission Weight'].default_value=.996
    g.m['water']=water
    q=Parts(g)
    rng=random.Random(SEED+9)
    satellites=(
        (-.224,.792,.77,R),(-.245,.075,.83,R),(-.244,.157,.55,R),
        (-.368,.775,1.66,R),(-.374,.749,.98,R),(-.376,.688,.43,R),
        (-.271,1.03,1.28,R),(-.057,1.956,.92,R),(-.136,.598,.67,R),
        (.233,-2.493,2.16,.03555),(.239,-2.435,.87,.03555))
    for j,(s,t,r,rr) in enumerate(BEAD_SITES[:BEADS]+satellites):
        r*=.001
        c=polar(s,t,rr)
        n=(c-section(s)[0]).normalized()
        a=(Z-n*n.z).normalized()
        if abs(n.z)>.98: a=n.orthogonal().normalized()
        b=n.cross(a)
        ht=rng.uniform(.74,1.03)+max(0,-n.z)*.41
        rows=[]
        for w,h in [(.82,-.22),(1,.035),(.95,.38),(.79,.68),(.59,.86),(.32,.969),(.071,1)]:
            row=[]
            segments=14 if j<BEADS else 9
            for i in range(segments):
                theta=tau*i/segments
                d=w*cos(theta)
                e=w*sin(theta)
                row.append(c+r*(n*h*ht + a*(d*(1.15-.13*n.z)-.16*h)+b*(e*(1-.16*d))))
            rows.append(row)
        q.grid(rows,'water',True)
    q.end('Retained rain beads')

def build():
    """Add the south service walk and the repaired rail to the active scene."""
    g=Gallery()
    prepare_materials(g)
    walk(g)
    guard(g)
    handrail(g)
    saddle(g)
    wear(g)
    crusts(g)
    retained_rain(g)
