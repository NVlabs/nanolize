"""F / FACE.  LM-5 forward micrometeoroid shield, crew glass & egress door.

Geometry uses Eagle coordinates throughout, -Y forward, +X Armstrong.
Hardware fastened rigidly to the factory ascent section. The optical return
comes from the scene, including the rotating Moon and the porch below us.
AS11-44-6574 and LOOK 14/15 for the panel divisions and colour placement.
"""
import math
import random
from math import pi, tau, sin, cos, exp
from mathutils import Vector as V
import bpy
import base
import shared

SEED = 6574
SKIN_GRID = 34,24
MASK_POSITIONS = ((.042,.20,.419,.682,.871,.967),(.047,.174,.425,.65,.824,.96))
ARC_KNOTS = ((.252,1.239,-1.551,4.286),(.427,1.194,-1.560,4.108),
             (.582,1.121,-1.572,3.954),(.744,.984,-1.608,3.80),
             (.856,.830,-1.655,3.673),(.94,.675,-1.709,3.578))
SIDES = ((1, 'Armstrong'), (-1, 'Aldrin'))
GLAZING_CLIPS = 8                  # per straight edge
RIM_SCREWS = 12
CORNER = 10                         # samples per corner of the hatch
COVER_STEPS, COVER_RINGS, CHORD_FOLDS = 60, 17, 30
HATCH_SCREWS = 6                   # per circular cover
DOOR_TAPES = ((-.149,.246,.140,.014,.022),(-.112,.177,.162,.012,-.008),
              (.103,.055,.113,.028,-.013),(.068,.005,.167,.012,.005))
WRAP_GRID = 16,65
BEAD_BREAKS = ((.322,.381),(.681,.732),(.417,.468),(.561,.624))
CLIP_CENTRES = (.092,.182,.317,.448,.559,.709,.818,.904)
HATCH = V(shared.LM_HATCH)
FWD = V((0,-1,0))
X,Z = V((1,0,0)), V((0,0,1))
# Outlines on the factory aluminum. Dimensions in metres.
BROW_LO, BROW_HI = 4.56, 5.685
BROW_SLOPE = .052/(BROW_HI-BROW_LO)
BROW_N = (FWD-Z*BROW_SLOPE).normalized()
PINS = ((-.098,5.167),(.094,5.165),(.020,5.576))
APRON_GRID = 76,90
PORT_STEPS = 72
HEM_POSITIONS = ((.038,.241,.378,.625,.882,.963),
                 (.075,.176,.216,.378,.521,.692,.841,.947),
                 (.068,.317,.611,.95),
                 (.056,.151,.296,.431,.603,.749,.853,.966))
PORTS = ((0.,base.BEACON[2],.130),(-.258,4.984,.026),(.258,4.984,.026),(.184,5.515,.059))


def original(name, index=0):
    return base.obj('FACE_'+name+('.%03d'%index if index else ''))


def finish(ob, mat):
    ob.data.materials[0] = mat


def sheet_finish(kit,name,color,metal,rough,pitch,contrast):
    """Re-use one measured rolled-metal roughness, at shield stock scale.
    Its fine grain is deliberately very low contrast, no generic dirt layer."""
    mat=kit.mat(name,color,metal,rough)
    tree=mat.node_tree
    point=tree.nodes.new('ShaderNodeTexCoord')
    point.location=(-1140,40)
    grain=shared._detail_map(mat,'FACE_F','acg_metal009','rough.jpg',
                             point.outputs['Object'],pitch,(-690,45),True)
    scale=tree.nodes.new('ShaderNodeMath')
    scale.operation='MULTIPLY_ADD'
    scale.location=(-330,45)
    scale.inputs[1].default_value=contrast
    scale.inputs[2].default_value=rough-.45*contrast
    tree.links.new(grain,scale.inputs[0])
    bsdf=tree.nodes['Principled BSDF']
    tree.links.new(scale.outputs[0],bsdf.inputs['Roughness'])
    return mat


def rolled_stock(kit,name,color,lean,rough,contrast=.31,anisotropy=.906):
    """Rolled silver sheet. The long direction belongs to the blank,
    even as the ship rolls through the specular angle. A measured grain
    modulates the width of the reflection and, very faintly, the oxide."""
    mat=sheet_finish(kit,name,color,.755,rough,1.22,contrast)
    tree=mat.node_tree
    nd=tree.nodes
    link=tree.links.new
    bs=nd['Principled BSDF']
    tangent=nd.new('ShaderNodeVectorTransform')
    tangent.location=(-290,-510)
    tangent.vector_type='VECTOR'
    tangent.convert_from='OBJECT'
    tangent.convert_to='WORLD'
    tangent.inputs[0].default_value=(lean,-BROW_SLOPE,1.)
    link(tangent.outputs[0],bs.inputs['Tangent'])
    bs.inputs['Anisotropic'].default_value=anisotropy
    grain=next(node for node in nd if node.type=='TEX_IMAGE')
    shade=nd.new('ShaderNodeMixRGB')
    shade.location=(-280,315)
    shade.blend_type='MULTIPLY'
    shade.inputs[0].default_value=.36
    shade.inputs[1].default_value=mat.diffuse_color
    link(grain.outputs['Color'],shade.inputs[2])
    link(shade.outputs[0],bs.inputs['Base Color'])
    return mat


def reflector_stock(kit,name,color,lean,rough,contrast):
    """Rolled bare aluminium with a small, much broader reflection off the
    oxide. It picks out the tension between the anchors in grazing sun."""
    mat=rolled_stock(kit,name,color,lean,rough,contrast,.935)
    tree=mat.node_tree
    bs=tree.nodes['Principled BSDF']
    bs.inputs['Metallic'].default_value=.832
    bs.inputs['Coat Weight'].default_value=.164
    bs.inputs['Coat IOR'].default_value=1.40
    bs.inputs['Coat Roughness'].default_value=.390
    # Keep the brushed direction visible when the blank faces black space.
    shade=bs.inputs['Base Color'].links[0].from_node
    shade.inputs[0].default_value=.63
    return mat


def conversion_film(mat,low,high,grain):
    """Weak lengthwise variation in the finish of a given piece of stock.
    Use the object axes of the unrolled front plates, not world space."""
    tree=mat.node_tree
    nd=tree.nodes
    link=tree.links.new
    coord=next(node for node in nd if node.type=='TEX_COORD')
    stretch=nd.new('ShaderNodeVectorMath')
    stretch.location=(-1050,532)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=grain
    link(coord.outputs['Object'],stretch.inputs[0])
    mottling=nd.new('ShaderNodeTexNoise')
    mottling.location=(-835,534)
    mottling.inputs['Scale'].default_value=1.
    mottling.inputs['Detail'].default_value=3.1
    mottling.inputs['Roughness'].default_value=.47
    link(stretch.outputs[0],mottling.inputs['Vector'])
    tone=nd.new('ShaderNodeValToRGB')
    tone.location=(-607,540)
    for stop,f,col in zip(tone.color_ramp.elements,(.248,.748),(low,high)):
        stop.position=f
        stop.color=shared._rgba(col)
    link(mottling.outputs[0],tone.inputs[0])
    link(tone.outputs[0],nd['Principled BSDF'].inputs['Base Color'])


class Build:
    """Keep distinct finishes local to FACE, including the factory variants."""
    def __init__(self):
        self.lm = base.obj(base.LM)
        self.k = base.kit('FACE')
        self.rng = random.Random(SEED)
        m = self.k.mat
        self.visor = sheet_finish(self.k,'Hood facing','98956F',.62,.391,1.3,.33)
        self.alu = sheet_finish(self.k,'5056 pale straw','959284',.78,.175,1.45,.15)
        self.cheek = sheet_finish(self.k,'Shield 5056A','605D46',.65,.379,1.29,.28)
        self.heel = sheet_finish(self.k,'Lower lap 5056','827861',.59,.654,1.42,.31)
        self.cap_sheet = sheet_finish(self.k,'Canopy facing','777A78',.62,.695,1.75,.179)
        self.door = sheet_finish(self.k,'Door shield','9B937C',.79,.18,1.5,.124)
        self.stay = sheet_finish(self.k,'Tubular stay',shared.DURAL,.54,.369,.71,.21)
        self.bright = m('Dural edging',shared.DURAL,.75,.26,noise=16)
        self.turned = m('Turned bevel','DDDBCF',.85,.24,noise=26)
        self.silver = (reflector_stock(self.k,'2024 starboard blank','B2B7B7',-.315,.069,.090),
                       reflector_stock(self.k,'2024 port blank','BABAB2',-.405,.090,.143))
        self.dull = m('Dull 2024','9C9D95',.65,.47,noise=8.5)
        self.rubber = m('Silicone black','141319',.09,.47,noise=36)
        self.shadow = m('Underlip','0C0C0E',.04,.69)
        self.binding = m('Red thermal edge','984430',.62,.37,noise=15,bump=.0014)
        self.thermal = m('Aft face of foil','944628',.86,.294,noise=24,bump=.00135)
        self.red = m('Rust red binding','873723',.41,.451,noise=18,bump=.00038)
        self.cu = m('Bus link','C68247',.77,.32)
        self.umber = m('Oxidised cover','371E17',.47,.63,noise=28,bump=.00038)
        self.latchcoat = m('Latch cover face','321A13',.11,.721,noise=22,bump=.0004)
        self.latchcoat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.094
        self.reddish = m('Thermal sleeve joint','663524',.35,.578,noise=13,bump=.00023)
        self.steel = m('Black chrome','464342',.76,.38,noise=8)
        self.felt = m('Shade',shared.CARBON,.06,.73,noise=12,bump=.00043)
        self.pin = m('Fastener','808383',.73,.35)
        self.bead = m('Glazing ferrule','B2AEA0',.77,.243,noise=31)
        self.splice = m('Anodised sill','726E67',.84,.167,noise=25)
        self.lap = m('Folded shield joint','59595A',.84,.204,noise=18)
        self.keeper = m('Smoked keeper','515254',.63,.356,noise=17)
        self.frit = m('Inner bevel','676987',.75,.18)
        self.cut = m('Polished silica arris','A9ABC7',.93,.083)
        self.polish = m('Conductive silver','B5B9C1',.81,.137)
        self.gold = m('Amber bonded film','C48130',.785,.35,noise=53,bump=.0014)
        self.door_lap = rolled_stock(self.k,'Door facing','878474',-.28,.133)
        self.oxbrown = m('Brown anodic film','693E31',.6,.43,noise=6)
        self.tape = m('Tape backing','948F7F',.46,.67,noise=31,bump=.00025)
        self.twill = m('Cloth backing','A19F8E',.34,.71,noise=41,bump=.00029)
        self.foil = bpy.data.materials['FACE_Kapton 5mil']
        self.jet = m('Thermal black','161719',.07,.78,noise=21,bump=.00021)
        self.velvet = m('Window paint','131518',.02,.82,noise=15,bump=.00026)
        for mat in (self.felt,self.velvet,self.shadow,self.jet):
            mat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.102
            for node in mat.node_tree.nodes:
                if node.type=='MAP_RANGE':
                    node.inputs[3].default_value=mat.roughness-.091
                    node.inputs[4].default_value=mat.roughness+.091
        conversion_film(self.velvet,'0F1114','14171A',(4.6,2.2,9.8))
        conversion_film(self.felt,'131418','1B1C1F',(7.5,2.8,4.3))
        conversion_film(self.visor,'878363','A6A183',(3.1,3.8,9.5))
        conversion_film(self.cheek,'54513F','69674F',(5.5,4.,3.3))
        conversion_film(self.alu,'848267','A3A294',(10.2,3.3,3.9))
        for i in range(8):
            finish(original('Window velvet',i),self.velvet)
        for i in range(6):
            finish(original('Window fillet',i),self.velvet)


class Batch:
    """Single mesh of related small parts, in Eagle space. Loft rings run
    counterclockwise as viewed from the outside of the last ring."""
    def __init__(self):
        self.v, self.f, self.mats, self.slots, self.smooth = [], [], [], [], []

    def face(self, indices, mat, smooth=False):
        self.f.append(tuple(indices))
        if mat not in self.mats:
            self.mats.append(mat)
        self.slots.append(self.mats.index(mat))
        self.smooth.append(smooth)

    def loft(self,rings,material,*,caps=True,smooth=False,closed=True,facets=None):
        n=len(rings[0])
        start=len(self.v)
        mm=material if isinstance(material,(list,tuple)) else [material]*(len(rings)-1)
        for j,ring in enumerate(rings):
            k=len(self.v)
            self.v.extend(ring)
            if j:
                for i in range(n if closed else n-1):
                    a=k+i
                    b=k+(i+1)%n
                    self.face((a-n,b-n,b,a),facets[i] if facets else mm[j-1],smooth)
        if caps:
            self.face(reversed(range(start,start+n)), mm[0])
            self.face(range(k,k+n), mm[-1])

    def sheet(self,outline,depth,material):
        loop=list(map(V,outline))
        h=V(depth)
        if (loop[1]-loop[0]).cross(loop[-1]-loop[0]).dot(h)<0:
            loop.reverse()
        self.loft([[p-h for p in loop],loop], material)

    def strip(self,a,b,n,width,depth,mat):
        """Top edge centre to centre. Thickness goes inward."""
        a,b,n=V(a),V(b),V(n)
        w=n.cross(b-a).normalized()*(width*.5)
        self.sheet([a-w,b-w,b+w,a+w],n*depth,mat)

    def turn(self,center,n,profile,material,*,steps=32,caps=True,angle=0):
        """Sections are (radius, distance along normal)."""
        n=V(n).normalized()
        u=n.orthogonal().normalized()
        v=n.cross(u)
        circle=[u*cos(i*tau/steps+angle)+v*sin(i*tau/steps+angle) for i in range(steps)]
        rings=[[V(center)+n*h+p*r for p in circle] for r,h in profile]
        self.loft(rings,material,caps=caps,smooth=steps>8)

    def add(self,ctx,name,ob=None,bevel=None):
        if ob is None:
            ob=ctx.k.mesh(name,self.v,self.f,None,ctx.lm)
        else:
            inv=ob.matrix_basis.inverted_safe()
            if ob.data.users>1:
                ob.data=ob.data.copy()
            me=ob.data
            me.clear_geometry()
            me.materials.clear()
            me.from_pydata([inv@V(p) for p in self.v],[],self.f)
            me.update()
        me=ob.data
        for mat in self.mats: me.materials.append(mat)
        me.polygons.foreach_set('material_index',self.slots)
        me.polygons.foreach_set('use_smooth',self.smooth)
        if any(self.smooth): me.set_sharp_from_angle(angle=math.radians(33))
        if bevel: ctx.k._bevel(ob,bevel)
        return ob


def brow(x,z):
    return V((x,-2.08-BROW_SLOPE*(z-BROW_LO),z))


def bow(p,u,v):
    """Soft spring in a folded shield constrained at the fasteners."""
    # Unsupported spans bow in opposite directions. The upper right
    # corner has been dressed around the little dark inspection port.
    h=.0033*sin(pi*u)*sin(2*pi*v-.45)
    h+=.0047*sin(13*u+.3)*sin(pi*u)*exp(-v*11)
    h+=.0041*sin(pi*u)*sin(pi*v)*sin(10*u+3*v)
    h-=.0036*exp(-((u-.747+.23*(v-.665))/.13)**2-((v-.665)/.11)**2)
    for x,z,r in PORTS:
        ds=(p.x-x)**2+(p.z-z)**2
        h*=1-exp(-ds/(r+.024)**2)
    # Depressions take the direction of tension toward the nearest joint.
    for (x,z),(d,a,b,tilt) in zip(PINS,((.0036,.034,.044,-.26),
            (.0031,.040,.028,.37),(.0021,.024,.045,.12))):
        dx=p.x-x+tilt*(p.z-z)
        h-=d*exp(-((dx/a)**2+((p.z-z)/b)**2))
    for side,fixings in ((1,HEM_POSITIONS[1]),(0,HEM_POSITIONS[3])):
        if abs(u-side)<.145:
            t=v if side else 1-v
            for j,k in enumerate(fixings):
                pitch=2.8*j+.71+2.5*side
                # Pull is strongest where two clips bear on the fold. Each
                # crease dies away toward the unsupported part of the sheet.
                tip=u-side
                delta=t-k+.31*sin(pitch)*tip
                h-=(.00166+.00082*cos(pitch))*exp(
                    -(tip/(.069+.019*sin(2.3*j+side)))**2
                    -(delta/(.032+.009*cos(4*k+pitch)))**2)
    h-=.00062*exp(-((p.x-.004)/.021)**2)
    return h


def spring(u):
    """Fine edge wave between the clips over the hatch."""
    h=.0045*sin(19*u+.6)+.0023*cos(8*u+.3)
    h+=.0014*sum(exp(-((u-k)/.021)**2) for k in HEM_POSITIONS[0])
    return h*sin(pi*u)


def lower_hem(ctx,hems,pt,edge,n,w,nu,depth):
    # Follow the spring of the sheet with a rounded fold and a thin edge.
    # Sweep the return back far enough to meet the stiff underside.
    folded=[(-depth,-.009),(-.021,-.008),(-.005,-.008),(-.002,-.014),
            (.002,-.014),(.004,-.011),(.004,-.002),(.002,0),(0,.001),
            (-.022,.001),(-.024,-.003),(-depth,-.003)]
    rings=[]
    spline=edge.data.splines[0]
    c,d=[point.co.copy() for point in spline.points[2:]]
    spline.points.add(nu-1)
    spline.points[nu+1].co=c
    spline.points[nu+2].co=d
    for j in range(nu+1):
        u=j/nu
        p=pt(u,0.)
        spline.points[j].co=(*p,1)
        # A few degrees of torsion between the fixed ends.
        t=.083*sin(17*u-.2)*sin(pi*u)
        rings.append([p+(n+w*t)*a+(w-n*t)*b for a,b in folded])
    hems.loft(rings,ctx.dull,smooth=True)


def reflector(ctx):
    """Crowned 2024 center sheet, pin dimples, hem and interrupted lap."""
    ob=original('Central reflector')
    a,b,c,d=[v.co.copy() for v in ob.data.vertices]
    n=BROW_N
    grid=Batch()
    nu,nv=APRON_GRID
    def pt(u,v):
        p=a.lerp(b,u).lerp(d.lerp(c,u),v)
        return p+n*bow(p,u,v)+Z*(spring(u)*exp(-v*16))
    for j in range(nv+1):
        for i in range(nu+1):
            grid.v.append(pt(i/nu,j/nv))
            if i*j:
                k=j*(nu+1)+i
                grid.face((k-nu-2,k-nu-1,k,k-1),ctx.silver[i>nu//2],True)
    grid.add(ctx,None,ob)

    # The plate bends back and then out again. A thin edge catches light,
    # strongest beside the pale lower mask as in AS11-44-6574.
    edge=original('Brow edge')
    edge.data.bevel_depth=.0051
    finish(edge,ctx.dull)
    hems=Batch()
    for j,(p,q) in enumerate(((a,b),(b,c),(c,d),(d,a))):
        v=(q-p).normalized()
        w=v.cross(n)
        # Outside edge, deep lip and the outer hem.
        depth=(.038,.067,.046,.057)[j]
        stock=(ctx.dull,ctx.bright,ctx.steel,ctx.pin)[j]
        if j==0:
            lower_hem(ctx,hems,pt,edge,n,w,nu,depth)
        else:
            hems.strip(p-n*.012,q-n*.012,w,.025,.012,stock)
            hems.strip(p-n*depth*.5-w*.004,q-n*depth*.5-w*.004,w,depth,.005,ctx.steel)
            rise=.0049 if j%2 else .00385
            hems.strip(p-w*.006+n*rise,q-w*.006+n*rise,n,.011,.007,stock)
        # Bent fastening tabs on the turned faces, avoiding a picket of pins.
        row=Batch()
        for k,f in enumerate(HEM_POSITIONS[j]):
            center=(pt(f,0.) if j==0 else p.lerp(q,f))+w*.002
            length=ctx.rng.uniform(.022,.032)
            w2=v*(length*.5)
            mat=(ctx.dull,ctx.bright,ctx.pin,ctx.dull,ctx.turned)[(k+3*j)%5]
            if j==3 and k in (1,3,4,6):
                mat=ctx.keeper if k in (1,4) else ctx.steel
            flat=center+w*.004-n*.016
            row.strip(flat-w2,flat+w2,w,.036,.010,mat)
            # Small ends folded over the frame.
            flat=center+n*.006-w*.006
            tongue=(.030 if j%2 else .019)+.006*sin(k*1.3+j)
            slope=.052*sin(3.2*k+.67*j)+.031*cos(5.7*k+j)
            row.strip(flat-w2,flat+w2,n-w*slope,tongue,.006,mat)
            row.turn(center-n*.015,w,[(.007,-.002),(.007,.007),(.005,.009)],
                     (ctx.steel,ctx.pin),steps=10)
        row.add(ctx,None,original('Reflector studs',j))
    # Seam between the two formed halves is partly hidden under the mount.
    for v0,v1 in ((.005,.238),(.498,.993)):
        last=None
        for i in range(36):
            v=v0+(v1-v0)*i/35
            p=pt(.5,v)+n*.00071
            if last is not None:
                hems.strip(last,p,n,.0029,.0025,ctx.shadow)
                if .61<v<.78 or .05<v<.112:
                    hems.strip(last+X*.002,p+X*.002,n+X*.36,.002,.002,ctx.dull)
            last=p
    for i,(x,z) in enumerate(PINS):
        v=(z-BROW_LO)/(BROW_HI-BROW_LO)
        p=pt(.5+x/(.98-.322*v),v)
        hems.turn(p,n,[(.013,-.003),(.012,.001),(.009,.002),(.006,.0028)],
                  [ctx.steel,ctx.dull if i==1 else ctx.pin,ctx.shadow],steps=16)
    for s,corner in ((-1,a),(1,b)):
        # Short and long bent returns onto the side wall beside the door.
        length=.103 if s<0 else .066
        p=corner-n*.012
        hems.sheet([p-X*s*.028,p-X*s*.022-Z*length,
                    p+X*s*.012-Z*(length+.003),p+X*s*.012+Z*.015],
                   n*.032,ctx.bright)
        hems.strip(p-Z*.011,p-Z*length+n*.002,n,.016,.009,ctx.turned)
        p=corner-X*s*.008
        hems.strip(p,p+V((0,.152,-.060)),s*X,.036,.012,ctx.bright)
    hems.add(ctx,'Brow turnbacks and centre lap',bevel=.00078)
    ports(ctx)
    underside(ctx)
    crest(ctx)


def ports(ctx):
    """The dark tracking mount meets the LIFE glass behind its front rim.
    Small ports are let into the silver face, with short flats above two."""
    fittings=Batch()
    for i,(x,z,r) in enumerate(PORTS):
        ring=original('Trim',i)
        port=original('Port',i)
        seat,well=Batch(),Batch()
        if not i:
            p=V(base.BEACON)
            # Axial origin is the centre of the luminous glass. Shoulders
            # taper onto the canted plate. The pin circle lies at R .111.
            seat.turn(p,FWD,[(r+.012,-.065),(r+.012,-.049),(r+.006,-.045),
                    (r+.006,-.040),(r-.007,-.022),(r-.007,-.018),(r-.012,-.016),
                    (.099,-.016),(.097,-.019),(.085,-.019),(.085,-.038)],
                [ctx.shadow,ctx.steel,ctx.dull,ctx.bright,ctx.pin,ctx.turned,
                 ctx.dull,ctx.bright,ctx.steel,ctx.shadow],steps=PORT_STEPS)
            well.turn(p,FWD,[(.093,-.041),(.093,-.019),(.089,-.010),(.085,-.009),
                         (.083,-.010),(.082,-.008),(.079,-.006),(.068,-.006),(.065,-.014)],
                [ctx.rubber,ctx.steel,ctx.rubber,ctx.pin,ctx.steel,ctx.shadow,
                 ctx.rubber,ctx.shadow],steps=PORT_STEPS)
        elif i in (1,2):
            p=brow(x,z)
            seat.turn(p,BROW_N,[(r+.003,-.007),(r+.003,.003),(r,.008),
                         (r-.003,.009),(.017,.008),(.016,.003)],
                      [ctx.steel,ctx.dull,ctx.bright,ctx.turned,ctx.steel],steps=24)
            well.turn(p,BROW_N,[(.017,.002),(.017,.007),(.014,.009),(.012,.006)],
                      [ctx.steel,ctx.shadow,ctx.jet],steps=24)
            # Paired dark rectangular fittings seen above the two small ports.
            l=brow(x,z+.057-.003*i)+BROW_N*.0033
            bar=X*(.043-.002*i)+Z*(.0012 if i==1 else -.00045)
            fittings.strip(l-bar,l+bar,BROW_N,.019,.006,ctx.keeper if i==1 else ctx.steel)
            # A dark, inset middle strip is just resolved at the inspection angle.
            mid=l+BROW_N*.0017
            fittings.strip(mid-bar*.77,mid+bar*.77,BROW_N,.012,.003,ctx.jet)
            for j in (-1,1):
                fittings.turn(l+X*(.034*j),BROW_N,[(.004,-.001),(.004,.003)],
                              ctx.dull,steps=8)
        else:
            p=brow(x,z)
            seat.turn(p,BROW_N,[(r+.010,-.005),(r+.010,.003),(r+.004,.005),
                                (r+.002,.006),(r,.018),(r-.004,.022),(.046,.023),(.044,.017)],
                      [ctx.steel,ctx.umber,ctx.cu,ctx.steel,ctx.pin,ctx.steel,ctx.shadow],steps=40)
            well.turn(p,BROW_N,[(.049,.010),(.049,.023),(.044,.030),(.039,.030),
                                  (.037,.021),(.031,.021),(.028,.019)],
                      [ctx.shadow,ctx.rubber,ctx.keeper,ctx.jet,ctx.steel,ctx.shadow],steps=40)
            flag=p+V((-.010,0,.052))+BROW_N*.021
            fittings.sheet([flag-X*.016,flag+X*.012,flag+Z*.052,flag-X*.022+Z*.047],
                           BROW_N*.024,ctx.keeper)
            lip=flag+Z*.049-X*.010
            fittings.strip(lip-X*.011,lip+X*.011,Z,.025,.007,ctx.dull)
            fittings.turn(flag+Z*.026-X*.006,BROW_N,[(.007,-.005),(.007,.004)],
                          ctx.jet,steps=8)
            for t in (.18,2.26,3.85,5.0):
                v=V((cos(t),-BROW_SLOPE*sin(t),sin(t)))
                fittings.turn(p+v*.062,BROW_N,[(.005,.001),(.005,.009)],
                              ctx.pin,steps=8)
        seat.add(ctx,None,ring)
        well.add(ctx,None,port)
    fittings.add(ctx,'Flats and cap index',bevel=.0008)


def underside(ctx):
    """Hood over the door. Its dark return is relieved by thin stiffeners."""
    ob=original('Brow base')
    a,d,c,b=(v.co.copy() for v in ob.data.vertices)
    # End the face where it passes into the top of the door box.
    sink=.60
    d=a.lerp(d,sink)
    c=b.lerp(c,sink)
    # Tuck the rear corners under the pressure box sidewalls.
    d.x+=.003
    c.x-=.003
    normal=(d-a).cross(b-a).normalized()
    bed=Batch()
    bed.sheet([a,d,c,b],normal*.010,ctx.dull)
    bed.add(ctx,None,ob,bevel=.002)
    rib=Batch()
    for j,u in enumerate((.188,.345,.695,.825)):
        p=a.lerp(b,u)+normal*.006
        q=d.lerp(c,u)+normal*.006
        rib.strip(p,q,normal,.028 if j%3 else .043,.01,ctx.pin if j%3 else ctx.steel)
        for t in (.11,.72):
            anchor=p.lerp(q,t)
            rib.turn(anchor,normal,[(.006,-.005),(.006,.004),(.004,.006)],ctx.bright,steps=9)
    p=a.lerp(b,.59).lerp(d.lerp(c,.59),.48)
    rib.turn(p,normal,[(.045,-.005),(.045,.008),(.041,.013),(.026,.013),(.024,.009)],
             (ctx.steel,ctx.turned,ctx.pin,ctx.shadow),steps=24)
    rib.add(ctx,'Fittings on hood soffit')


def crest(ctx):
    """Two unequal crown angles flanking the black radar yoke."""
    metal=Batch()
    for s in (-1,1):
        # Leave the yoke feet between these short folded wings.
        h=.123 if s<0 else .156
        p=brow(.315*s,BROW_HI)+V((0,.026,-.009))
        v=V((-.046*s,.097,h))
        w=V((.045*s,.035,-.015))
        metal.sheet([p-X*.049*s,p+X*.012*s,p+v+X*.012*s,p+v-X*.031*s],
                    FWD*.010,ctx.dull if s<0 else ctx.bright)
        # Fold the leg from the inside of the angle stock.
        heel=p-FWD*.004
        metal.sheet([heel,p+w,p+w+v-Z*.034,heel+v],s*X*.008,ctx.steel)
        metal.strip(p+X*s*.012,p+v+X*s*.012,X*s,.025,.011,ctx.bright)
        for t in (.24,.81):
            a=p.lerp(p+v,t)-X*s*.021
            metal.turn(a,FWD,[(.008,-.007),(.008,.003),(.005,.006)],ctx.pin,steps=12)
        if s==1:
            # Shiny narrow edge continues over the bent-over corner.
            arc=[]
            a=p+v+X*s*.010
            for i in range(11):
                t=-.55+i*.218
                arc.append(a+V((0,.053*(1-cos(t)),.042*sin(t))))
            arc.append(V((.287,-1.882,5.80)))
            for a,b in zip(arc,arc[1:]):
                metal.strip(a,b,X,.023,.019,ctx.bright)
    metal.add(ctx,'Crown angles',bevel=.0014)


def coated_glass(ctx,i,label):
    """Flat silica with a violet UV/IR return. Keep part of the coating's
    specular lobe narrow, part broad enough to catch the actual lunar limb.
    The dark inner pane is seen through this face, never a cockpit insert."""
    mat=ctx.k.mat('Violet cut '+label, ('9697C7','817EA8')[i],.792,(.403,.216)[i])
    nd=mat.node_tree.nodes
    link=mat.node_tree.links.new
    bsdf=nd['Principled BSDF']
    bsdf.inputs['Specular Tint'].default_value=(.56,.51,.96,1)
    bsdf.inputs['Coat Weight'].default_value=.88
    bsdf.inputs['Coat Roughness'].default_value=.043
    bsdf.inputs['Coat IOR'].default_value=1.465
    bsdf.inputs['Coat Tint'].default_value=(.87,.91,1.,1.)
    # The pressure and outer panes are flat. The conductor and UV stack
    # introduce a small variation in optical thickness across the pane.
    # Let that colour travel with the incidence angle as the lander yaws.
    def op(kind,x,y,*values):
        node=nd.new('ShaderNodeMath')
        node.operation=kind
        node.location=(x,y)
        for socket,value in zip(node.inputs,values):
            if isinstance(value,(float,int)): socket.default_value=value
            else: link(value,socket)
        return node.outputs[0]
    coords=nd.new('ShaderNodeTexCoord')
    coords.location=(-2130,-170)
    split=nd.new('ShaderNodeSeparateXYZ')
    split.location=(-1880,-136)
    link(coords.outputs['Generated'],split.inputs[0])
    gradient=op('MULTIPLY_ADD',-1630,-90,split.outputs['X'],(.258,-.295)[i],split.outputs['Z'])
    stretch=nd.new('ShaderNodeVectorMath')
    stretch.location=(-1860,-450)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(1.26,1.,7.1)
    link(coords.outputs['Generated'],stretch.inputs[0])
    film=nd.new('ShaderNodeTexNoise')
    film.location=(-1610,-470)
    film.inputs['Scale'].default_value=1.55
    film.inputs['Detail'].default_value=2.4
    link(stretch.outputs[0],film.inputs['Vector'])
    thickness=op('MULTIPLY_ADD',-1370,-160,film.outputs['Fac'],.313,gradient)
    # First order spectral shift with angle in the coating, in units of
    # the 40 nm deposition range. The fine film lobe uses its physical IOR.
    view=nd.new('ShaderNodeLayerWeight')
    view.location=(-1360,160)
    view.inputs['Blend'].default_value=.5
    shift=op('MULTIPLY_ADD',-1150,150,view.outputs['Facing'],-3.62,(.175,.467)[i])
    optical=op('ADD',-916,25,thickness,shift)
    ramp=nd.new('ShaderNodeValToRGB')
    ramp.location=(-680,20)
    ramp.color_ramp.interpolation='B_SPLINE'
    bands=(('252536','8274BA','D3D5FF','36436B','57495D'),
           ('1C2130','50598D','C2BBE4','796382','202639'))[i]
    for pos in (.26,.51,.74):
        ramp.color_ramp.elements.new(pos)
    for elem,hex6 in zip(ramp.color_ramp.elements,bands):
        elem.color=shared._rgba(hex6)
    link(optical,ramp.inputs['Fac'])
    link(ramp.outputs['Color'],bsdf.inputs['Base Color'])
    stack=op('MULTIPLY_ADD',-400,-688,thickness,40.,347.+i*19.)
    link(stack,bsdf.inputs['Thin Film Thickness'])
    bsdf.inputs['Thin Film IOR'].default_value=1.90
    clear=nd.new('ShaderNodeBsdfTransparent')
    clear.location=(60,410)
    clear.inputs[0].default_value=(.913,.948,.982,1.)
    fresnel=nd.new('ShaderNodeFresnel')
    fresnel.inputs[0].default_value=1.465
    fresnel.location=(-430,630)
    weight=nd.new('ShaderNodeMath')
    weight.operation='MULTIPLY_ADD'
    weight.location=(-140,630)
    weight.inputs[1].default_value=.395+.112*i
    weight.inputs[2].default_value=.605-.112*i
    link(fresnel.outputs[0],weight.inputs[0])
    mix=nd.new('ShaderNodeMixShader')
    mix.location=(380,430)
    link(weight.outputs[0],mix.inputs[0])
    link(clear.outputs[0],mix.inputs[1])
    link(bsdf.outputs[0],mix.inputs[2])
    nd['Material Output'].location=(620,390)
    link(mix.outputs[0],nd['Material Output'].inputs[0])
    return mat


def frame_profile(p,ctr,n,size,h):
    """Thin at the canopy, deeper on the lower sill. Vary the distance
    linearly to keep the long folds straight. Preserve the glass datum."""
    height=h*(.96-.69*(p.z-4.74)) if h>0. else h
    return ctr+(p-ctr)*size+n*height


def window_edge(ctx,ob,edge,ctr,n,coat):
    """Ground edge under the retainer. Keep the flat clear aperture at
    the shared datum and the full rounded outline. This shallow bevel
    picks up the moving lunar limb before the central arc of the pane can.
    The optical material treats front and rear surfaces together."""
    shell=Batch()
    # Change the grind in three passes. At S3 entry the clear face sees
    # space, but the lower bevel looks across the limb. As the yaw advances
    # the Moon slips off the shallow facet first, then off the steeper one.
    for size,h in ((.872,0.),(.898,-.00084),(.933,-.00246),
                   (.958,-.00404),(1.,-.0043),(1.,-.008)):
        shell.v.extend(ctr+(p-ctr)*size+n*h for p in edge)
    count=len(edge)
    shell.face(range(count),coat)
    for j,stock in enumerate((ctx.cut,ctx.cut,ctx.cut,ctx.frit,ctx.steel)):
        for i in range(count):
            a=j*count+i
            b=j*count+(i+1)%count
            shell.face((b,a,a+count,b+count),stock)
    shell.add(ctx,None,ob)


def eyewindows(ctx):
    """Reuse the two native radius-cut outlines. The inboard pressure panes
    follow the same eyes and scale as shared.lm_window. FACTS 184–188."""
    for i,(s,label) in enumerate(SIDES):
        corners=[V((s*x,y,z)) for x,y,z in shared.LM_WINDOW]
        a,b,c=corners
        ctr=(a+b+c)/3
        n=(b-a).cross(c-a).normalized()*s
        eye=V((s*shared.LM_EYE[0],*shared.LM_EYE[1:]))
        ob=original(label+' glass')
        edge=[v.co.copy() for v in ob.data.vertices]
        window_edge(ctx,ob,edge,ctr,n,coated_glass(ctx,i,label))
        # Parallel pressure pane almost 16 mm behind the outer window.
        inner=[eye+(v-eye)*shared.LM_LPD_PANES[1] for v in edge]
        pressure=ctx.k.mat(label+' pressure glass',('353747','30313F')[i],.60,.115)
        pane=Batch()
        pane.sheet(inner,n*.004,pressure)
        pane.add(ctx,label+' inner pane')
        # The outer silica seats on a dark step inside a tapered reveal.
        # Face of the clamping ring is outboard of the original clear
        # aperture. It retains the original viewing cone and corner radii.
        bed=Batch()
        bed.loft([[frame_profile(v,ctr,n,size,h) for v in edge] for size,h in
                  ((1.158,-.043),(1.158,.015),(1.131,.030),(1.117,.034),
                   (1.093,.036),(1.035,.036),(.982,.029),(.971,.025),
                   (.977,.018),(.968,.012),(.947,.006),(.939,.001),
                   (.935,-.004),(.917,-.008),(.922,-.021),(.971,-.034))],
                 [ctx.shadow,ctx.felt,ctx.keeper,ctx.steel,ctx.rubber,
                  ctx.shadow,ctx.steel,ctx.rubber,ctx.bead,ctx.frit,
                  ctx.jet,ctx.shadow,ctx.frit,ctx.felt,ctx.shadow])
        bed.add(ctx,label+' recessed liner')
        # Silver bus is on the OUTER surface of the INNER window.
        bus=original('Heater bus',i)
        for point,v in zip(bus.data.splines[0].points,inner):
            p=v.lerp(eye+(ctr-eye)*shared.LM_LPD_PANES[1],.154)+n*.0025
            point.co=(*p,1)
        bus.data.bevel_depth=.0034
        finish(bus,ctx.bead)
        seal=original('Window seal',i)
        seal.data.bevel_depth=.009
        finish(seal,ctx.rubber)
        glazing_trim(ctx,i,label,corners,ctr,n,eye)
        if s==1:
            lpd(ctx,a,eye,n)


def glazing_trim(ctx,i,label,corners,ctr,n,eye):
    bits=Batch()
    a,b,c=corners
    scale=shared.LM_LPD_PANES[1]
    for j,(u,v) in enumerate(((a,b),(b,c),(c,a))):
        def point(f,size,h):
            return frame_profile(u.lerp(v,f),ctr,n,size,h)
        tangent=(v-u).normalized()
        run=Batch()
        # Captive clips squeezed against the outboard rim. Keep the lands
        # dark between the little hex heads. Individual replacement shoes
        # are slightly longer than the rest.
        for k in range(GLAZING_CLIPS):
            f=CLIP_CENTRES[k]+ctx.rng.uniform(-.01,.01)
            new=(k+3*j+5*i)%11==1
            length=ctx.rng.uniform(.0087,.0123)+(.002 if new else 0)
            h=.0391+.0006*sin(k*3-j)
            p=point(f,1.092,h)
            face=ctx.steel if not new else ctx.pin
            run.strip(p-tangent*length,p+tangent*length,n,.025,.010,face)
            run.turn(p,n,[(.0071,-.001),(.0071,.0015),(.0054,.0036),(.004,.0041)],
                     [ctx.keeper,ctx.pin,ctx.steel if k%3 else ctx.pin],
                     angle=f*3+1.1*j,steps=6)
        run.add(ctx,None,original('Glazing clips',i*3+j),bevel=.00065)
        # Two interrupted beads per pane. One joint on the sunward
        # edge and one in the shade. The heater itself runs unbroken.
        if j:
            x,y=BEAD_BREAKS[i*2+j-1]
            spans=((.068,x),(y,.932))
            # Wrapped silicone splice across the bright inner turn. The
            # return end has been crimped and blackened on the lower rail.
            def band(f):
                return [point(f,r,h) for r,h in
                        ((.956,.010),(.949,.024),(.981,.033),(1.031,.0386),
                         (1.055,.037),(1.021,.029),(.971,.008))]
            collar=[band(x+.002),band(y-.002)]
            bits.loft(collar[::-1] if i else collar,ctx.shadow)
            for end in (x,y):
                p=point(end,1.012,.038)
                bits.strip(p-.005*tangent,p+.003*tangent,n,.014,.010,
                           ctx.steel if end==x else ctx.keeper)
            if j==1:
                f=(.901,.076)[i]
                plug=[band(f),band(f+.023)]
                bits.loft(plug[::-1] if i else plug,ctx.umber)
        else:
            spans=((.068,.932),)
        for segment,(x,y) in enumerate(spans):
            # Two burnished planes, one almost edge-on. Their specular
            # returns sweep over different parts of the visible sky.
            def bead(f):
                return [point(f,r,h) for r,h in
                        ((.974,.022),(.975,.028),(.992,.0312),(1.022,.0354),
                         (1.032,.0362),(1.031,.029))]
            pair=[bead(x),bead(y)]
            satin=ctx.splice if j==1 else ctx.bead
            lip=ctx.keeper if j==1 and segment==i else ctx.polish
            # Give each facet along the strip its own stock.
            bits.loft(pair[::-1] if i else pair,ctx.steel,
                      facets=(ctx.shadow,ctx.keeper,satin,lip,ctx.steel,ctx.shadow))
        if j==1:
            def buried(f,size):
                return eye+(point(f,size,0)-eye)*scale+n*.0031
            f=.183+.034*i
            bits.strip(buried(.095,.846),buried(f,.846),n,.012,.006,ctx.cu)
            bits.strip(buried(f,.846),buried(f-.023,1.05),n,.014,.006,ctx.cu)
            # Folded bus terminations just outside each window. Keep the
            # copper neck visible between the cap and the black insulation.
            wire=[point(f-.031,1.153,.018),point(f-.011,1.143,.031),
                  point(f+.021,1.142,.035),point(f+.052+.015*i,1.133,.032)]
            for h,(p,q) in enumerate(zip(wire,wire[1:])):
                bits.strip(p,q,n,.016 if h else .022,.009,ctx.cu if h==1 else ctx.umber)
            p=wire[2]+n*.004
            bits.strip(p-.009*tangent,p+.016*tangent,n,.027,.013,ctx.keeper)
            bits.turn(p,n,[(.005,-.001),(.005,.004)],ctx.cu,steps=10)
            # Short exposed copper land where the lower bus disappears
            # into the ferrule at the outboard tip. The two folds are
            # opposite handed and the return lies down inside the reveal.
            tip_a=point(.887-.021*i,.963,.014)
            tip_b=point(.929,.966,.016)
            tip_c=point(.937,.918,.001)
            bits.strip(tip_a,tip_b,n,.012,.006,ctx.oxbrown)
            bits.strip(tip_b,tip_c,tangent,.018,.008,ctx.cu)
    bits.add(ctx,label+' broken bead and heater tail')


def lpd(ctx,a,eye,n):
    """Very fine paired ruling on the commander's glass. Use the flight
    library's two-degree intersections. Digits are subpixel in this shot."""
    etch=Batch()
    for i,scale in enumerate(shared.LM_LPD_PANES):
        tint=ctx.k.mat(('Outer','Inner')[i]+' scribe',('73877D','965F5B')[i],.29,.46)
        def tick(h,v):
            d=V((-math.tan(math.radians(h)),-cos(math.radians(v)),-sin(math.radians(v))))
            return eye+d*(scale*(a-eye).dot(n)/d.dot(n))+n*.00014
        def engraved(p,q):
            etch.strip(p,q,n,.0019 if not i else .0015,.00034,tint)
        engraved(tick(0,-2),tick(0,60))
        for angle in range(0,61,2):
            w=7. if angle in (0,50) else 2. if angle%10==0 else 1.06
            engraved(tick(-w,angle)+n*.00008,tick(w,angle)+n*.00008)
    etch.add(ctx,'LPD paired rulings')


def rounded_square(w,r,h):
    """Seal centres all share the same radii centre, leaving an even gap."""
    return [HATCH+V((sx*(w-r)+r*cos(t),-h,sz*(w-r)+r*sin(t)))
            for j,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for i in range(CORNER+1) for t in [(j+i/CORNER)*pi/2]]


def door(ctx):
    # Closed inward-opening hatch. The outer face is 810 mm square overall.
    # Keep the existing LM_HATCH origin and let the bright rolled edge and
    # recessed elastomer carry the contour, even from underneath the porch.
    for name,profile,mats in (
        ('Hatch frame', ((.463,.030,-.057),(.463,.030,-.025),(.455,.033,-.008),
                         (.435,.101,-.008),(.428,.115,-.017),(.424,.121,-.043)),
                        (ctx.steel,ctx.dull,ctx.dull,ctx.bright,ctx.steel)),
        ('Hatch seal', ((.438,.128,-.041),(.438,.128,-.012),(.434,.124,-.003),
                        (.420,.110,.001),(.412,.102,.000),(.404,.094,-.008),(.397,.087,-.034)),
                       (ctx.rubber,ctx.steel,ctx.rubber,ctx.shadow,ctx.rubber,ctx.shadow)),
        ('Hatch', ((.402,.092,-.009),(.405,.095,-.006),(.405,.095,.006),
                   (.401,.091,.010),(.391,.082,.010),(.388,.079,.007),(.383,.074,.007)),
                  (ctx.steel,ctx.bright,ctx.turned,ctx.bright,ctx.dull,ctx.door))
    ):
        ob=original(name)
        ob.modifiers.clear()
        press=Batch()
        press.loft([rounded_square(w,r,h) for w,r,h in profile],mats,smooth=True)
        press.add(ctx,None,ob)
    # Thin second half of the door facing overlaps the other at the seam.
    lap=Batch()
    rim=rounded_square(.386,.077,.0083)
    rim=rim[-(CORNER+1):]+rim[:CORNER+1]
    lap.sheet([HATCH+V((.006,-.0083,-.386)),*rim,HATCH+V((.006,-.0083,.386))],
              FWD*.002,ctx.door_lap)
    for i,s in enumerate((-1,1)):
        # Dark insert and two little clips visible along the lower threshold.
        lap.strip(HATCH+V((s*.413,-.003,-.265)),HATCH+V((s*.413,-.003,-.312)),
                  FWD,.015,.009,ctx.shadow)
        lug=HATCH+V((s*.222,-.008,-.419))
        lap.strip(lug-Z*.023,lug+Z*.015,FWD,.066,.033,ctx.steel)
        lap.turn(lug-Z*.009,X,[(.019,-.030),(.024,-.026),(.024,.026),(.019,.030)],
                 [ctx.steel,ctx.bright,ctx.steel],steps=18)
        for s2 in (-1,1):
            lip=lug+X*s2*.025+FWD*.0019
            lap.strip(lip-Z*.031,lip+Z*.018,FWD,.019,.024,ctx.dull)
        for j in (0,1):
            z=(-.45,.448)[j]
            x=(.302 if not j else .273)*s
            lap.strip(HATCH+V((x,-.001,z-.008)),HATCH+V((x+.026*s,-.001,z-.008)),FWD,
                      .018,.014,ctx.bright)
    lap.add(ctx,'Overlapping door facing and sill dogs',bevel=.0007)

    # Hardware of the pressure frame sits on the flat flange. Preserve the
    # outline along the rounded portions, with a closer pitch at the corners.
    for i,(origin,axis,ob) in enumerate((
          (X*.444,Z,original('Hatch screws',1)),
          (-X*.444,Z,original('Hatch screws')),
          (Z*.443,X,original('Hatch seal',2)),
          (-Z*.443,X,original('Hatch seal',1)))):
        caps=Batch()
        for j in range(RIM_SCREWS):
            t=(j+.5)/RIM_SCREWS
            p=HATCH+origin+axis*(.89*(t-.5)+ctx.rng.uniform(-.0015,.0015))
            caps.turn(p,FWD,[(.007,-.011),(.007,-.005),(.004,-.003)],
                      [ctx.steel,ctx.pin],steps=10)
        caps.add(ctx,None,ob)
    for i,z in enumerate((3.760,4.304)):
        ob=original('Hinge',4+i)
        ob.location=(-.427,-1.932,z)
        ob.scale=(.69,.48,.88)
        h=Batch()
        h.turn(ob.location+FWD*.018,Z,[(.014,-.042),(.014,-.024),(.012,-.024),
                 (.012,.021),(.014,.021),(.014,.042)],
               [ctx.bright,ctx.steel,ctx.pin,ctx.steel,ctx.bright],steps=14)
        h.add(ctx,'Hinge tang')
    fitting(ctx,0,-.363,.155,.132)
    fitting(ctx,1,.346,-.003,.185)
    label_backings(ctx)
    bindings(ctx)


def label_backings(ctx):
    """Four small bonded strips seen in AS11-44-6574. Below lettering
    resolution. Dress the lowest strip across the step in the door facing."""
    for j,(x,z,w,h,skew) in enumerate(DOOR_TAPES):
        def surface(u,t):
            v=t-.5
            # Cut short ends, slightly out of square.
            a=w*(u-.5)+.0014*v*(cos(1.8*j)-2*u*sin(j+1))+.00037*sin(25*t+j)
            b=h*v-skew*a+.00028*sin(7*u-j)
            # Offset due to the second half of the hatch skin.
            lap=min(1,max(0,(x+a-.004)*370))
            rise=.00744+.00130*lap+.00008*sin(12*u+3*t)
            if j==1: rise+=.00024*exp(-((u-.931)/.028)**2)
            return HATCH+V((x+a,-rise,z+b))
        facia=Batch()
        patch(facia,surface,ctx.tape if j!=2 else ctx.twill,36 if j==3 else 14,5,
              thickness=.0011)
        ob=original('Instruction strip',j) if j<3 else None
        if ob: ob.location=surface(.5,.5)
        facia.add(ctx,'Short backing',ob)


def crimped_cover(ctx,batch,hub,arc,screws):
    """Foil between the cap and its flange. The free edge follows the
    cropped chord of the fitting. Crimps flatten close to each screw."""
    a,b=arc[-1],arc[0]
    rim=arc+[a.lerp(b,j/CHORD_FOLDS) for j in range(1,CHORD_FOLDS)]
    rings=[]
    for k in range(COVER_RINGS+1):
        t=k/COVER_RINGS
        ring=[]
        for j,p in enumerate(rim):
            v=p-hub
            v.y=0
            start=hub+v.normalized()*.023+FWD*.0017
            q=start.lerp(p,t)
            x,z=q.x-hub.x,q.z-hub.z
            a=math.atan2(z,x)
            # Flatten a little under the rim. Slip a few ripples across
            # the main folds where the blanket is tucked into the lip.
            w=.0034*abs(sin(6*a+14*z+sin(11*a+24*x)))
            w+=.0025*abs(cos(49*x-39*z+sin(110*x+38*z)))
            w+=.0017*sin(106*z+2*sin(45*x+4*a))
            w+=.0012*sin(207*x+8*a+43*z)
            w+=.0006*ctx.rng.uniform(-1,1)
            lift=(w+.0029)*sin(pi*t)**.61+.00013
            distance=min((q.x-v.x)**2+(q.z-v.z)**2 for v in screws)
            lift*=1-.905*exp(-distance/.000103)
            ring.append(q+FWD*lift)
        rings.append(ring)
    # The closed ring winds CCW seen from the front. Leave its centre
    # clear so none of the folded edges cut through the socket.
    batch.loft(rings[::-1],ctx.gold,smooth=True,caps=False)


def fitting(ctx,i,x,z,r):
    """The dark access cover and the smaller gold foil pocket are cut
    against the sides of the hatch, unlike round knobs on stalks."""
    s=1 if x>0 else -1
    center=HATCH+V((x,-.008,z))
    phi=math.acos((.385-abs(x))/r)
    def radial(f):
        t=phi+(tau-2*phi)*(f if s==1 else 1-f)
        return V((s*cos(t),0,sin(t)))
    def outline(rho,h):
        return [center+FWD*h+radial(j/COVER_STEPS)*rho for j in range(COVER_STEPS+1)]
    tray=Batch()
    tray.loft([outline(radius,h) for radius,h in (
       (r,-.003),(r,.003),(r-.006,.007),(r-.012,.007),(r-.016,.0055))],
       [ctx.shadow,ctx.steel if i else ctx.turned,ctx.umber if i else ctx.bright,
        ctx.latchcoat if i else ctx.cu],smooth=True)
    fitting=original('Hatch fitting',i)
    fitting.location=center
    tray.add(ctx,None,fitting)
    detail=Batch()
    hub=center-X*s*.045+FWD*.009
    screws=[center+radial((j+.39+.12*i)/HATCH_SCREWS)*(r-.025)+FWD*.006
            for j in range(HATCH_SCREWS)]
    if i==0:
        crimped_cover(ctx,detail,hub,outline(r-.013,.0055),screws)
    else:
        # A short locking lever with a flat, worn inner grip.
        q=hub-X*.067+FWD*.003
        detail.strip(q,hub+FWD*.003,FWD,.034,.008,ctx.oxbrown)
        for j in range(5):
            p=q+X*(.004+j*.007)+FWD*.00215
            detail.strip(p-Z*.014,p+Z*.014,FWD,.003,.003,ctx.umber)
        # Short, folded-up finger tab and a single nick in the dark
        # finish beside it where the tongue engages the catch.
        a=q+V((-.009,-.002,-.015))
        b=q+V((-.014,-.019,-.018))
        detail.sheet([a,b,b+Z*.039,a+Z*.031],-X*.007,ctx.keeper)
        detail.strip(b,b+Z*.039,-X,.007,.008,ctx.pin)
        p=center+V((-.142,-.0065,-.029))
        detail.strip(p,p+Z*.004+X*.023,FWD,.004,.002,ctx.pin)
    socket=original('Hatch hub',i)
    socket.location=hub
    punch=Batch()
    punch.turn(hub,FWD,[(.026,-.004),(.026,.005),(.022,.007),(.014,.007),(.011,.005)],
               [ctx.steel,ctx.oxbrown if i else ctx.cu,ctx.steel,ctx.shadow],steps=22)
    punch.add(ctx,None,socket)
    for j,p in enumerate(screws):
        ob=original('Hatch fastener',i*HATCH_SCREWS+j)
        ob.location=p
        ob.rotation_euler.z=ctx.rng.uniform(-.45,.45)
        nut=Batch()
        nut.turn(p,FWD,[(.007,-.0015),(.007,.0028),(.005,.0042)],
                 [ctx.oxbrown if i else ctx.cu,ctx.steel if i else ctx.pin],
                 steps=6,angle=ctx.rng.random())
        nut.add(ctx,None,ob)
    detail.add(ctx,'Drain cover lever' if i else 'Crimped gold cap')


def bindings(ctx):
    """Exposed edges and the two short hold points either side of the door."""
    binding=Batch()
    for i,s in enumerate((-1,1)):
        x=.484*s
        # Bent edge channels backed with Kapton.
        for z1,z2 in ((3.494,3.794),(3.791,4.197),(4.194,4.511)):
            width=.054+ctx.rng.uniform(-.004,.002)
            backing=ctx.oxbrown if z1>3.76 else ctx.red
            y=-1.9489 if z1==3.791 else -1.948
            binding.strip((x,y,z1),(x,y,z2),FWD,width,.092,backing)
        for idx,z in enumerate((3.561,4.441)):
            binding.strip((x,-1.951,z),(x,-1.951,z+.035+.011*(i*2+idx)),FWD,.053,.012,ctx.bright)
        ob=original('Chine strip',i)
        ob.location=(s*.454,-1.937,4.025)
        ob.scale=(.62,.75,1.136)
        finish(ob,ctx.bright)
        # Sleeves have a fine exposed slip collar and a small arc at each end.
        grip=original('Handhold',1-i)
        offset=.009*i
        z0,z1=3.968+offset,4.408+offset
        grip.location=(x,-2.019,(z0+z1)*.5)
        grip.scale=(1.05,1.05,(z1-z0)/.217)
        finish(grip,ctx.red)
        for j,z in enumerate((z0,z1)):
            e=j*2-1
            foot=V((x,-1.941,z+e*.048))
            binding.turn(foot,FWD,[(.032,-.013),(.032,.012),(.022,.019),(.017,.03)],
                         [ctx.steel,ctx.pin,ctx.red],steps=16)
            loop=[foot+FWD*.011,foot+FWD*.030]
            for k in range(1,9):
                t=k*pi/16
                loop.append(foot+FWD*(.03+.048*sin(t))-Z*(e*.048*(1-cos(t))))
            loop.append(loop[-1]-Z*e*.005)
            ctx.k.tube('Handhold return',loop,.0174,ctx.red,ctx.lm,res=2)
            pos=grip.location.copy()
            pos.z=z-e*.024
            binding.turn(pos,Z,[(.018,-.012),(.0195,-.009),(.0195,.010),(.018,.012)],
                         [ctx.steel,ctx.bright if i+j!=2 else ctx.dull,ctx.pin],steps=18)
    binding.add(ctx,'Handhold ferrules and channel returns',bevel=.001)
    sleeve_ends(ctx)


def sleeve_ends(ctx):
    """Bound seams of the two russet handholds. On one the overlap lies
    toward the viewer, on the other the short end turns inside. Keep the
    dark strip just inside the reveal for the last few frames of the yaw."""
    tabs=Batch()
    for s,z,theta in ((-1,4.124,.53),(1,4.274,-.21)):
        hub=V((.484*s,-2.019,z))
        # Slightly skewed lap over the insulating sleeve.
        axis=V((.05*s,-.041,1.)).normalized()
        tabs.turn(hub,axis,[(.0174,-.023),(.0198,-.021),(.0205,.013),(.0194,.019),
                            (.0174,.020)],
                  (ctx.umber,ctx.reddish,ctx.red,ctx.umber),steps=18)
        n=V((s*cos(theta),sin(theta),0))
        u=axis.cross(n).normalized()
        p=hub+n*.020
        tabs.strip(p+u*.005,p-u*.008+Z*.003,n,.028,.006,ctx.binding)
        # Stopped ends of the channel. A little inside silver shows
        # between the red binding and the dark, folded lip on the right.
        for j,bottom in enumerate((3.842+.035*s,4.275+.024*s)):
            a=V((s*.466,-1.953,bottom))
            b=a+Z*(.076+.028*j)
            tabs.strip(a,b,FWD,.020,.014,ctx.reddish)
            c=b+FWD*.002
            tabs.strip(c-X*.007,c+X*.013,FWD,.016,.007,ctx.pin if j else ctx.dull)
            tabs.turn(c,FWD,[(.005,-.001),(.005,.004)],ctx.steel,steps=9)
    # Irregular metallic bonding returns over the fixed hatch flange.
    # These end on the outer land and leave the silicone seal clear.
    for j,(x,z,span) in enumerate(((.439,4.331,.054),(.442,4.049,.032),(.441,3.863,.041))):
        p=V((x,-1.925,z))
        d=Z*span*.5+X*(.0013 if j==0 else -.0008)
        tabs.strip(p-d,p+d,FWD,.017,.009,ctx.steel if j!=1 else ctx.pin)
        tabs.strip(p-d+FWD*.005,p-d+X*.018+FWD*.005,FWD,.009,.006,ctx.bead)
    tabs.add(ctx,'Egress sleeve splices and frame clamps',bevel=.00075)


def oriented(p,n):
    """Aim the surface normal out of the vehicle."""
    return p if p.dot(n)>=0 else -p


def patch_normal(func,u,v,facing=FWD):
    a=func(min(u+.002,1.),v)-func(max(0.,u-.002),v)
    b=func(u,min(v+.002,1.))-func(u,max(v-.002,0.))
    return oriented(a.cross(b).normalized(),facing)


def patch(batch,func,mat,nu,nv,facing=FWD,thickness=.002):
    """Bowed rectangular lamina with turned-down edges. Orient consistently
    on both sides of the cabin. The outside boundary may taper."""
    start=len(batch.v)
    a,b,c=(func(.5,.5),func(.6,.5),func(.5,.6))
    back=(b-a).cross(c-a).dot(facing)<0
    for j in range(nv+1):
        for i in range(nu+1):
            batch.v.append(func(i/nu,j/nv))
            if i*j:
                k=len(batch.v)-1
                f=(k-nu-2,k-nu-1,k,k-1)
                batch.face(f[::-1] if back else f,mat,True)
    if thickness:
        ring=[*range(nu),*range(nu,(nu+1)*nv+nu,nu+1),
              *range((nu+1)*nv+nu,(nu+1)*nv,-1),*range((nu+1)*nv,0,-nu-1)]
        ring=[i+start for i in ring]
        if back: ring.reverse()
        n0=len(batch.v)
        down=patch_normal(func,.5,.5,facing)*thickness
        batch.v.extend(batch.v[i]-down for i in ring)
        for i,k in enumerate(ring):
            j=(i+1)%len(ring)
            batch.face((k,n0+i,n0+j,ring[j]),mat)


def arc_point(S,W,foot,t):
    """Six small changes of angle around the lower cabin, from the broad
    side down to the attachment at the chin. Keep W and foot fixed."""
    keys=[(0.,W),*[(t0,V((S*x,y,z))) for t0,x,y,z in ARC_KNOTS],(1.,foot)]
    for (t0,p),(t1,q) in zip(keys,keys[1:]):
        if t<=t1:
            return p.lerp(q,(t-t0)/(t1-t0))
    return foot


def lower_shield(ctx,i,s):
    """The two unequal lower masks. One is pale anodized 5056, the other
    carries black coating almost all the way down to the small heel plate."""
    original_panel=original('Side shield',i)
    v,w,knee,foot=[v.co.copy() for v in original_panel.data.vertices]
    shoulder=V((s*1.23,-1.16,4.09))
    rear=V((s*.51,-1.17,3.405))
    seam_t=(.581,.555)[i]
    dark=bool(s<0)
    mats=(ctx.felt,ctx.jet) if dark else (ctx.cheek,ctx.heel)
    def edge(t):
        return arc_point(s,w,foot,t)
    def panel(u,t):
        p=v.lerp(foot,t).lerp(edge(t),u)
        # Small outward spring, pulled tighter at the two bound edges.
        camber=(.0058*sin(t*4.6+.2*s)+.0028*sin(7*u+t*3.2))*sin(u*pi)*sin(t*pi)
        camber+=.0027*sin(8.1*u+s)*exp(-((t-seam_t)/.036)**2)*sin(pi*u)
        # Local tension about the lip attachments. Keep the central sheet quiet.
        for k in MASK_POSITIONS[0]:
            r2=((u-k)/.036)**2+((t-.016)/.048)**2
            camber-=.0034*exp(-r2)
        camber-=.0045*exp(-((u-.361)/.087)**2-((t-.498)/.065)**2)
        camber+=.0037*sin(13.8*u+1.65*t+s)*sin(t*6.85+s)*sin(pi*u)*sin(pi*t)
        camber-=.0026*exp(-((u+.38*t-.876)/.057)**2-((t-.113)/.214)**2)
        p.y-=camber
        return p
    cover=Batch()
    for j,(t0,t1) in enumerate(((0,seam_t),(seam_t,.999))):
        def course(u,v):
            p=panel(u,t0+(t1-t0)*v)
            p.y-=.0022*(1-j)*v
            return p
        patch(cover,course,mats[j],*SKIN_GRID)
    cover.add(ctx,None,original_panel)
    # The two existing planes around the outside become true faceted
    # returns from the new swept edge back to the pressure hull.
    outline=[w]+[edge(key[0]) for key in ARC_KNOTS]+[foot]
    shoulder_plate=Batch()
    for j in range(4):
        p,q=outline[j:j+2]
        normal=oriented((q-p).cross(shoulder-p).normalized(),s*X)
        shoulder_plate.sheet([p,q,shoulder],normal*.003,ctx.felt if j<3 else ctx.jet)
    shoulder_plate.add(ctx,None,original('Cheek',3*i+1))
    chin=Batch()
    for p,q in zip(outline[4:],outline[5:]):
        normal=oriented((q-p).cross(rear-p).normalized(),-Z)
        chin.sheet([p,q,rear],normal*.003,ctx.jet)
    chin.sheet([outline[4],rear,shoulder],V((s*.001,.0003,-.002)),ctx.felt)
    chin.add(ctx,None,original('Chin',i))
    # Slender edge along the arc, unobscured lapping strip and a folded
    # cover over the fasteners in the gold-lined inboard corner.
    rim=original('Lower rail',i)
    sp=rim.data.splines[0]
    sp.points.add(len(outline)-len(sp.points))
    for k,p in enumerate(outline):
        sp.points[k].co=(*(p+FWD*.0023),1.)
    rim.data.bevel_depth=.0065
    finish(rim,ctx.bright)
    hems=Batch()
    for j,(p,q) in enumerate(zip(outline,outline[1:])):
        g=(q-p).normalized()
        n=oriented(FWD.cross(g).normalized(),s*X)
        tuck=n*.0013-FWD*.011
        hems.strip(p+tuck,q+tuck,n,.025,.007,ctx.pin if j%3 else ctx.steel)
    # Pale tab over one corner only, seen on the darker shield in 6574.
    if dark:
        a=panel(.01,.744)+FWD*.011
        b=panel(.329,.746)+FWD*.011
        c=panel(.56,.927)+FWD*.007
        d=foot+FWD*.003
        hems.sheet([a,b,c,d],FWD*.021,ctx.alu)
        hems.strip(a+FWD*.003,b+FWD*.003,FWD,.015,.007,ctx.bright)
        for p in (a.lerp(b,.24),a.lerp(b,.91)):
            hems.turn(p,FWD,[(.006,-.007),(.006,.004)],ctx.pin,steps=10)
    for j in (1,3,4,5):
        p=outline[j]+FWD*.009
        g=(outline[j+1]-outline[j-1]).normalized()
        hems.strip(p-.018*g,p+.012*g,FWD,.022,.017,ctx.dull if j!=4 else ctx.cu)
    hems.add(ctx,('Pale' if not dark else 'Dark')+' chine turnbacks',bevel=.00095)

    spine=original('Face seam',i)
    join=Batch()
    p=panel(0,seam_t)
    q=panel(1,seam_t)
    normal=patch_normal(panel,.5,seam_t)
    # A rolled interlock follows the camber of the thin panels instead
    # of cutting through them on the valley side. One break in the polish
    # at each of the two dissimilar splice positions.
    for t1,t2,mat in ((0.,.346,ctx.pin),(.346,.771,ctx.bead),(.771,1.,ctx.dull)):
        runs=[]
        axis=(q-p).normalized()
        for j in range(13):
            u=t1+(t2-t1)*j/12
            center=panel(u,seam_t)
            n=patch_normal(panel,u,seam_t)
            w=n.cross(axis).normalized()
            turn=.13*sin(16*u+1.9*s)+.075*sin(34*u+s)
            runs.append([center+(n+turn*w)*h+(w-turn*n)*d for d,h in
                        ((-.010,-.003),(-.010,.004),(-.006,.007),(.003,.007),
                         (.008,.005),(.008,-.003))])
        # The lower hem below Aldrin contains a blackened length over
        # the foil return. Only a cut edge and two cleats show bright.
        if dark and t1==.771:
            faces=(ctx.jet,ctx.felt,ctx.jet,ctx.keeper,ctx.felt,ctx.steel)
        elif dark:
            faces=(ctx.jet,ctx.keeper,ctx.lap,ctx.steel,ctx.jet,ctx.steel)
        else:
            faces=(ctx.jet,ctx.keeper,mat,ctx.lap,ctx.steel,ctx.steel)
        join.loft(runs[::-1],ctx.steel,facets=faces)
    join.add(ctx,None,spine)
    cleats=Batch()
    for j,f in enumerate((.042,.191,.356,.524,.710,.793,.874,.953)):
        t=f+ctx.rng.uniform(-.006,.008)
        normal=patch_normal(panel,t,seam_t)
        a=panel(t,seam_t)+normal*.009
        g=(q-p).normalized()
        mat=(ctx.pin,ctx.bright,ctx.dull,ctx.bead,ctx.steel)[(j+3*i)%5]
        if dark:
            mat=(ctx.lap,ctx.pin,ctx.steel,ctx.keeper,ctx.pin,ctx.jet,ctx.lap,ctx.felt)[j]
        cleats.strip(a-g*.007,a+g*(.008+.004*sin(j)),normal,.026+.005*cos(1.4*j+s),.010,mat)
        cleats.turn(a,normal,[(.0045,-.001),(.0045,.002)],ctx.pin,steps=8)
    cleats.add(ctx,None,original('Face tabs',4*i))
    # Place one tapered fitting above the reinforcement, one below.
    u,t=(.361,.498) if not dark else (.692,.718)
    p=panel(u,t)
    normal=patch_normal(panel,u,t)
    mount,plug=Batch(),Batch()
    mount.turn(p,normal,[(.049,-.009),(.049,.005),(.042,.011),
                         (.038,.012),(.038,.021),(.032,.025)],
               (ctx.steel,ctx.pin,ctx.steel,ctx.shadow,ctx.steel),steps=26)
    plug.turn(p,normal,[(.036,.019),(.035,.026),(.013,.052),(.008,.055)],
              (ctx.pin,ctx.alu if dark else ctx.dull,ctx.bright),steps=18)
    for j in range(3):
        angle=j*tau/3+.55*s
        q=p+(X*cos(angle)+Z*sin(angle))*.043
        mount.turn(q,normal,[(.004,-.001),(.004,.012)],ctx.pin,steps=8)
    for batch,name in ((mount,'Shield fitting'),(plug,'Shield cap')):
        ob=original(name,i)
        ob.location=p
        batch.add(ctx,None,ob)


def relieved_mask(ctx,i,s):
    """Black shield between the glazing and the two different cheeks.
    Its corners and joining edges stay on the original shared outlines.
    Slight buckling follows the load paths from the folded tabs."""
    catches=Batch()
    for j,grid in enumerate(((26,8),(40,22),(34,12))):
        ob=original('Window velvet',4*i+j)
        a,b,c,d=[v.co.copy() for v in ob.data.vertices]
        normal=oriented((b-a).cross(d-a).normalized(),FWD)
        seats=(((.21,.69),(.83,.47)),
               ((.177,.858),(.218,.864),(.948,.611),(.864,.934)),
               ((.155,.749),(.48,.729),(.795,.665)))[j]
        def surface(u,v):
            p=a.lerp(b,u).lerp(d.lerp(c,u),v)
            t=sin(pi*u)*sin(pi*v)
            wave=.0043*sin(9*u+3*v+1.4*j+s)+.0026*sin(14*u-6*v+i)
            # A smoothed-out press mark and the fine tension line from it.
            wave-=.0050*exp(-((u-.335+.27*v-.31*i)/.074)**2-((v-.51)/.32)**2)
            lift=t*wave*(.52 if not j else 1.)
            if j==1:
                # The upper lip is pulled down under the same short cleats
                # as the lower shield. Creases are shorter at the outer tip.
                for f in MASK_POSITIONS[0]:
                    across=u-f+(1-v)*(.12*sin(f*14+s)-.04)
                    lift-=(.0029+.0018*sin(19*f+s))*exp(
                        -(across/.033)**2-((v-.924)/(.187-.075*f))**2)*min(1.,(1-v)*18)
            for x,y in seats:
                r=((u-x)/.041)**2+((v-y)/.143)**2
                lift-=.0037*exp(-r)*min(t*7.,1.)
            return p+normal*lift
        part=Batch()
        patch(part,surface,ctx.velvet,*grid,thickness=.0022)
        part.add(ctx,None,ob)
        if not j:
            continue
        for k,(u,v) in enumerate(seats):
            p=surface(u,v)
            n=patch_normal(surface,u,v)
            # Most pin heads received black paint with the strip. Only
            # a few have their bare lip exposed at this distance.
            stock=ctx.pin if k+j+2*i in (3,6) else ctx.keeper
            catches.turn(p,n,[(.010,-.003),(.010,.001),(.006,.003),(.004,.0035)],
                         [ctx.jet,stock,ctx.shadow],steps=10)
    catches.add(ctx,('CDR' if not i else 'LMP')+' mask seats')


def folded_joint(ctx,batch,a,b,s):
    """The two skins meet under a dark return and narrow silver fold.
    Slight twist between fasteners and an overlap near the door interrupt
    the long straight reflection on the black-coated cheek."""
    g=(b-a).normalized()
    n=oriented(g.cross(Z),FWD).normalized()
    w=n.cross(g)
    cuts=(.0,.178,.418,.879,1.) if s<0 else (.0,.22,.603,.816,1.)
    stocks=(ctx.keeper,ctx.lap,ctx.splice,ctx.pin) if s<0 else (
            ctx.steel,ctx.keeper,ctx.bead,ctx.lap)
    for j,(u0,u1) in enumerate(zip(cuts,cuts[1:])):
        runs=[]
        for step in range(13):
            u=u0+(u1-u0)*step/12
            r=.16*sin(16*u+.5*s)+.09*sin(34*u+s)+.038*(j-1)
            bow=.0017*sin(22*u)*sin(pi*u)
            p=a.lerp(b,u)+w*bow
            # The joint sits against both sheets and hides the cut edges.
            runs.append([p+w*(d+h*r)+n*(h-d*r) for d,h in (
                (-.009,-.003),(-.009,.002),(-.004,.004),(-.002,.006),
                (.003,.006),(.006,.004),(.010,.003),(.010,-.003))])
        batch.loft(runs[::-1],ctx.jet,facets=(ctx.jet,ctx.felt,ctx.keeper,
                   stocks[j],ctx.steel,ctx.jet,ctx.felt,ctx.jet))


def mask_tabs(ctx,i,s):
    """Short silver returns holding the black shields to the curved cabin."""
    tube=original('Chine',i)
    v,w,t,u=[V(p.co[:3]) for p in tube.data.splines[0].points]
    # Keep the rolled outer rim. The lower run is folded to the sheet.
    tube.data.splines.clear()
    rim=tube.data.splines.new('POLY')
    rim.points.add(2)
    for cp,p in zip(rim.points,(w,t,u)):
        cp.co=(*p,1.)
    tube.data.bevel_depth=.0055
    finish(tube,ctx.pin if i else ctx.bead)
    for j,(a,b) in enumerate(((v,w),(t,u))):
        tabs=Batch()
        g=(b-a).normalized()
        n=oriented(g.cross(Z),FWD).normalized()
        if not j:
            folded_joint(ctx,tabs,a,b,s)
        for k,f in enumerate(MASK_POSITIONS[j]):
            p=a.lerp(b,f+ctx.rng.uniform(-.007,.007))
            width=ctx.rng.uniform(.011,.019)
            mat=(ctx.pin,ctx.dull,ctx.bright,ctx.steel,ctx.dull)[(k+2*i+j)%5]
            if not j:
                mat=(ctx.keeper,ctx.lap,ctx.pin,ctx.splice,ctx.steel,ctx.dull)[(k+i)%6]
                # Short lap on one end, longer fastening tongue at the other.
                side=n.cross(g)
                start=p+side*(.015+.005*cos(3.4*k+s))+n*.003
                anchor=p+n*.009
                end=p-side*(.014+.011*(k==4-i))+n*.003
                tabs.strip(start,anchor,n,width,.007,mat)
                tabs.strip(anchor,end,n,width,.006,ctx.lap if k%2 else mat)
                tabs.turn(anchor,n,[(.006,-.003),(.006,.002),(.0035,.003)],
                          (ctx.keeper,ctx.pin),steps=8)
                continue
            tabs.strip(p-g*.5*width+n*.008,p+g*.5*width+n*.008,n,
                       .026+.006*cos(4*k+s),.012,mat)
            tabs.turn(p,n,[(.005,.004),(.005,.010),(.004,.011)],ctx.pin,steps=9)
        tabs.add(ctx,None,original('Face tabs',4*i+1+j))


def cowl(ctx,i,s):
    """Wrap the top of each window in a folded visor. The pale strip stops
    short of the outer chine. The black corner is visible in LOOK 14 and 15."""
    ob=original('Upper arc',i)
    u,t,r,q,p=[v.co.copy() for v in ob.data.vertices]
    c=u.lerp(t,.755 if s==1 else .742)
    high=V((s*.985,-1.663,5.545))
    mid=q.lerp(r,.43+.04*i)
    # Crown is pitched forward. Give each fold its own edge, then a small
    # amount of spring in the span of the front sheet between the rivets.
    center_pin=(.378+.056*i,.623-.152*i)
    dimples=(center_pin,(.084,.11),(.677,.132),(.952,.336))
    def visor(f,g):
        pos=u.lerp(c,f).lerp(p.lerp(high,f),g)
        h=.0054*sin(pi*f)*sin(tau*g+.5*s)
        h+=.0035*sin(8*f+1.6*g+s)*sin(pi*g)*sin(pi*f)
        for a,b in dimples:
            h-=.0042*exp(-((f-a)/.040)**2-((g-b)/.137)**2)
        pos+=FWD*h
        return pos
    def top(f,g):
        return p.lerp(high,f).lerp(q.lerp(mid,f),g)+Z*.004*sin(f*pi)*sin(g*pi)
    def tip(f,g):
        return c.lerp(t,f).lerp(high.lerp(r,f),g)
    metal=Batch()
    patch(metal,visor,ctx.visor if i==0 else ctx.alu,32,14)
    patch(metal,top,ctx.alu if i==0 else ctx.cheek,15,9,Z)
    patch(metal,tip,ctx.felt,12,9,FWD+s*X)
    metal.sheet([high,mid,r],Z*.002,ctx.felt)
    metal.add(ctx,None,ob)
    finish(original('Front cowl',i),ctx.felt)
    finish(original('Canopy',i),ctx.cap_sheet)
    finish(original('Cheek',3*i+2),ctx.dull)
    # A dark turned underside and a narrow knife of light above the glass.
    m=Batch()
    va=patch_normal(visor,.5,.01)
    vb=patch_normal(top,.5,.01,Z)
    m.strip(u+va*.003,c+va*.003,va,.020,.009,ctx.bright)
    m.strip(u-va*.006-Z*.012,c-va*.006-Z*.012,-Z,.035,.017,ctx.felt)
    joint=patch_normal(visor,1.,.41)
    m.strip(c+joint*.001,high+joint*.001,joint,.009,.009,ctx.steel)
    m.strip(p+va*.002,high+va*.002,va,.009,.008,ctx.pin)
    m.strip(p+vb*.003,high+vb*.003,vb,.014,.007,ctx.bright)
    m.strip(high,mid,vb,.009,.009,ctx.pin)
    m.strip(t,r,s*X,.017,.008,ctx.bright)
    m.strip(r,mid,Z,.013,.012,ctx.turned)
    # Small three-corner fold stands proud where the dark mask begins.
    p1=visor(.926,.0)+va*.007
    p2=visor(.964,.19)+va*.005
    p3=c+va*.009+X*s*.018
    m.sheet([p1,p2,p3,p3-Z*.018,p1-Z*.015],va*.011,ctx.bright)
    # Vent and hardware on the foreface, asymmetrical from outside.
    for j,(f,g) in enumerate(dimples):
        point=visor(f,g)
        n=patch_normal(visor,f,g)
        if j:
            m.turn(point,n,[(.007,-.004),(.007,.003),(.004,.004)],
                   [ctx.pin,ctx.steel],steps=12)
        else:
            if s<0:
                # The port-side lip carries an unpainted blank under a keeper.
                m.turn(point,n,[(.036,-.006),(.036,.002),(.033,.007),(.024,.008)],
                       [ctx.steel,ctx.dull,ctx.alu],steps=22)
                g1=(c-u).normalized()
                q1=point+n*.011
                m.strip(q1-g1*.024,q1+g1*.024,n,.015,.008,ctx.pin)
                continue
            m.turn(point,n,[(.044,-.009),(.044,.002),(.040,.006),(.036,.007),(.032,.013),
                           (.028,.014),(.023,.010)],
                   [ctx.dull,ctx.pin,ctx.bright,ctx.steel,ctx.oxbrown,ctx.shadow],steps=32)
            g1=(c-u).normalized()
            q1=point+n*.013+Z*.011
            m.strip(q1-g1*.025,q1+g1*.024,n,.009,.007,ctx.steel if not i else ctx.dull)
    # The inboard top seam is shared with the flat canopy, under the radar.
    m.add(ctx,'Folded hood edge and inset',bevel=.00072)
    rivets=Batch()
    for j,f in enumerate((.026,.144,.283,.492,.703,.786,.933,.972)):
        a=p.lerp(q,f)
        b=q-p
        n=patch_normal(top,0.,f,Z)
        v=n.cross(b).normalized()
        w=.009 if j not in (1,5) else .015
        rivets.strip(a-v*w+n*.005,a+v*w+n*.005,n,.023,.011,ctx.dull)
        rivets.turn(a,n,[(.007,.002),(.007,.008),(.005,.010)],ctx.pin,steps=9)
    rivets.add(ctx,None,original('Face tabs',i*4+3))


def brace_ends(s):
    """Between the bolted cabin toe and the bottom of the forward quad.
    The tube clears the lower rail and stays inboard of the jet throat."""
    x,y,z=next(p for p in base.QUADS if p[1]<0 and p[0]*s>0)
    return V((s*.491,-1.837,3.488)),V((x-s*.139,y+.031,z-.170))


def brace(ctx,i,s):
    a,b=brace_ends(s)
    axis=(b-a).normalized()
    length=(b-a).length
    tube=original('Front brace',i)
    tube.location=(a+b)*.5
    tube.rotation_quaternion=axis.to_track_quat('Z','Y')
    body=Batch()
    body.turn(a,axis,[(.015,.021),(.016,.035),(.016,length-.030),(.015,length-.018)],
              (ctx.pin,ctx.stay,ctx.pin),steps=20)
    body.add(ctx,None,tube)
    joint=Batch()
    for j,(center,u) in enumerate(((a,axis),(b,-axis))):
        # Eye ends have a locking sleeve and two crescent shoulders.
        joint.turn(center,u,[(.012,-.009),(.020,.014),(.020,.039),(.024,.043),
                             (.024,.071),(.021,.078),(.021,.108),(.017,.112)],
                   [ctx.pin,ctx.steel,ctx.bright,ctx.dull,ctx.steel,ctx.pin,ctx.bright],
                   steps=18)
        joint.turn(center,u,[(.025,.049),(.025,.064)],ctx.bright,steps=6,angle=.22*s)
        joint.turn(center,FWD,[(.026,-.047),(.027,-.043),(.027,.026),(.022,.030)],
                   [ctx.steel,ctx.pin,ctx.bright],steps=20)
        joint.turn(center,FWD,[(.020,.025),(.020,.034),(.016,.037)],
                   [ctx.dull,ctx.steel],steps=20)
        joint.turn(center,FWD,[(.012,.033),(.012,.042),(.009,.0447)],
                   [ctx.bright,ctx.pin],steps=6,angle=.37*j)
    # Bottom heel bolts underneath the pressurised box. The outboard ear
    # of the clevis is just clear of the porch side channel.
    joint.sheet([a+V((s*x,-.013,z)) for x,z in (
        (-.064,-.006),(-.053,.048),(.011,.064),(.028,.014),(-.012,-.027))],
                FWD*.082,ctx.steel)
    joint.strip(a+V((-s*.046,-.007,.048)),a+V((-s*.027,-.007,.050)),
                FWD,.024,.108,ctx.dull)
    # Top ear seats in the boom cover. Never cross inside the nozzle radius.
    joint.sheet([b+V((s*x,-.014,z)) for x,z in (
        (-.058,.039),(-.011,-.016),(.014,-.013),(.031,.030),(.029,.071),(-.053,.070))],
                FWD*.074,ctx.steel)
    stop=b+V((0,.019,.040))
    joint.strip(stop-X*(.050*s),stop+X*(.032*s),Z,.09,.014,ctx.bright)
    # Narrow collars at the two material changes. Long middle remains bare.
    for j,t in enumerate((.084+.005*i,.877-.022*i,.914-.022*i)):
        p=a.lerp(b,t)
        joint.turn(p,axis,[(.0168,-.009),(.0178,-.008),(.0178,.010),(.0168,.011)],
                   (ctx.steel,ctx.steel if j==1 else ctx.turned,ctx.pin),steps=20)
    joint.add(ctx,'Brace ends and collars',bevel=.0007)


def front_apron(ctx,i,s):
    """Tucked thermal closure between the curved shield and the bottom
    ledge of the pressure case. SHELL keeps the sides and aft surfaces."""
    a=V((s*.515,-1.283,3.408))
    b=V((s*1.098,-1.246,3.408))
    c=V((s*1.226,-1.245,4.074))
    d=V((s*.980,-1.520,3.782))
    e=V((s*.712,-1.450,3.595))
    skirt=Batch()
    # Black thermal cover broken into three little facets. Soft ridges
    # run out to its fixed edge. The overlap above is behind the shield.
    for j,(p,q) in enumerate(((a,e),(e,d),(d,c))):
        facing=V((s*.14,-1.,-.07))
        normal=oriented((b-p).cross(q-p).normalized(),facing)
        def fold(u,v):
            pos=p.lerp(q,u).lerp(b,v*.999)
            envelope=sin(u*pi)*sin(pi*v)
            local=.006*cos(12*u+4*v+.5*sin(u*9+v))+.005*sin(5*v+3*u)
            local+=.002*sin(9*v+23*u+2*cos(14*u+21*v))
            return pos+normal*local*envelope
        patch(skirt,fold,ctx.jet if j!=1 else ctx.felt,14,11,facing)
    # Turn the foil over the shelf. A small heel wrap shows at the join.
    skirt.sheet([a,b,b+V((s*.012,.041,-.006)),a+V((0,.060,-.005))],
                -Z*.012,ctx.felt)
    skirt.sheet([b,c,c+V((s*.024,.047,.023)),b+V((s*.016,.043,-.007))],
                X*s*.011,ctx.felt)
    skirt.strip(b,c,FWD,.011,.009,ctx.steel)
    for t in (.102,.347,.871):
        p=b.lerp(c,t)
        skirt.strip(p+FWD*.005-X*.014,p+FWD*.005+X*.012,FWD,.018,.016,ctx.pin)
    skirt.strip(a+FWD*.006+Z*.010,a.lerp(b,.28)+FWD*.003+Z*.010,FWD,.029,.018,ctx.foil)
    skirt.add(ctx,'Forward case turn-in')


def inboard_foil(ctx,i,s):
    """Tightly dressed side return behind each red handhold. The creases
    run between attached edges, with the last few mm flat under the tape."""
    ob=original('Spine',i)
    p,u,v,foot,e,f=(pt.co.copy() for pt in ob.data.vertices)
    side=s*X
    # A cutback in the inner edge keeps the foil clear of the handhold.
    # There is a return under the overhanging front corner of the brow.
    f0=f.copy()
    f.y=-1.931
    cover=Batch()
    cover.sheet([f0,f,v],side*.003,ctx.thermal)
    # Split the stock polygon on the break in slope above the hatch.
    knee=p.lerp(f0,.254)
    cover.sheet([p,u,knee],side*.003,ctx.umber)
    for j,(a,b,c,d) in enumerate(((knee,u,v,f0),(f,v,foot,e))):
        phase=i*3.171+j*4.5
        def foil(w,h):
            q=a.lerp(b,w).lerp(d.lerp(c,w),h)
            blend=sin(pi*h)*sin(pi*w)
            fold=.8*abs(sin(w*7.3+h*16+phase+.6*sin(h*23)))
            fold+=.53*abs(sin(6.2*w-h*11+.6*sin(9*w+13*h)))
            fold+=.34*sin(13*w-38*h+phase)+.13*sin(27*w+h*65)
            q+=side*blend*(.005+.012*(fold-.77))
            return q
        patch(cover,foil,ctx.thermal if not j else ctx.foil,19,33,side)
        # Reinforced corners and one joined edge.
        for t in (.042,.922):
            p0=foil(.036,t)+side*.003
            p1=foil(.25,t+.022)+side*.004
            cover.strip(p0,p1,side,.021,.008,ctx.umber if i+j else ctx.cu)
        p0,p1=foil(.065,.997),foil(.942,.997)
        cover.strip(p0+side*.005,p1+side*.005,side,.019,.009,ctx.thermal)
    cover.add(ctx,None,ob)
    # A long folded edge on just one side of the bright metal.
    angle=Batch()
    for j,(a,b) in enumerate(((e,f),(f0,p))):
        axis=(b-a).normalized()
        strip=axis.cross(side).normalized()
        if strip.y>0: strip.negate()
        if j:
            a1=a.lerp(b,.036)+side*.007-FWD*.039
            b1=a.lerp(b,.936)+side*.007-FWD*.039
        else:
            a1=V((s*.511,-1.911,3.555))
            b1=V((s*.511,-1.921,4.474))
        angle.strip(a1,b1,side,.027,.018,ctx.steel if i else ctx.dull)
        for t in (.23,.265,.86):
            pt=a1.lerp(b1,t)+side*.002
            g=strip*.019
            angle.strip(pt-g,pt+g,side,.014,.015,ctx.cu if j else ctx.bright)
    angle.add(ctx,'Edge shield angle',bevel=.0014)


def foil_bindings(ctx,i,s):
    """Rust-red lower wraps: bent corner, two narrow patches and a
    compressed crease against each fixed end. Leave the grip exposed."""
    wr=Batch()
    phase=3.6+2.54*s
    z0=3.493+.006*i
    z1=3.898+.033*i
    def front(u,t):
        # slight pucker, strongest near the clamped lower end
        p=V(((.457+.053*u)*s,-1.954,z0+(z1-z0)*t))
        warp=sin(3.7*u+13*t+phase)+.37*cos(7*u+31*t)
        ridges=abs(sin(3.5*u+24*t+warp))+.56*sin(7*u-29*t+phase+warp)
        height=(.009+.007*(ridges-.68))*(1-t*.74)
        height+=.0067*abs(sin(17*t-2.9*u+.53*warp))**8
        p.y-=height
        p.x+=.0027*s*sin(33*t+phase)*u
        return p
    def wrap(u,t):
        a=front(1,t)
        p=a.lerp(V((.514*s,-1.850,z0+(z1-z0)*t)),u)
        p.y-=.00092*exp(-u*9)
        p.x+=s*(.009*abs(sin(5*u+29*t+phase))+.006*abs(sin(10*u-19*t)))*sin(pi*u)
        return p
    patch(wr,front,ctx.binding,*WRAP_GRID)
    patch(wr,wrap,ctx.thermal,*WRAP_GRID,s*X)
    for f in (.162,.671+.071*i,.952):
        def tape(w,h):
            t=f+.011*w+(.032 if f>.5 else .051)*(h-.5)
            p=front(.021+w*.954,t)+FWD*.003
            p.y=.73*p.y+.27*(-1.965+.003*f)
            return p
        patch(wr,tape,ctx.oxbrown if f>.2 else ctx.dull,9,3,thickness=.007)
        b=tape(1,.5)
        c=wrap(.65,f+.004)+s*.003*X
        wr.strip(b,c,s*X,.017,.013,ctx.steel if f>.2 else ctx.dull)
    # Ends of folded binding tape remain trapped under the silver ferrules.
    if i:
        p=front(.70,.760)+FWD*.008
        wr.turn(p,FWD,[(.011,-.014),(.011,.002),(.007,.003)],ctx.pin,steps=12)
    wr.add(ctx,'Bound edge below grip')


def build():
    ctx=Build()
    reflector(ctx)
    eyewindows(ctx)
    door(ctx)
    for i,(s,_) in enumerate(SIDES):
        lower_shield(ctx,i,s)
        relieved_mask(ctx,i,s)
        mask_tabs(ctx,i,s)
        cowl(ctx,i,s)
        brace(ctx,i,s)
        front_apron(ctx,i,s)
        inboard_foil(ctx,i,s)
        foil_bindings(ctx,i,s)
