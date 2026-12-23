"""Columbia's pressure port seen from the cabin, locked for all epochs.

All profiles are specified in mm, (radius, depth TOWARDS the cabin,
normal angle in degrees[, material slot for the following strip]).
0 degrees faces out radially, 90 toward the observer.  The insert's local
Z is -Y in cabin space. All wear belongs to materials or fixed meshes.
"""
import math
import random
from math import cos, sin, hypot, tau, pi, radians, exp, atan2
import bpy
import base
import shared

MM = .001
DETAIL_SEED = 310515
FASTENER_SEED = 110716
N_FACE = 960
N_SEAL = 768
N_BED = 576
LAND_ROUGHNESS = (.548,.405,.186)
N_FLANGE = 528
N_HEAD = 60
N_WORKED = 144
N_HEEL = 12
TOOL_SEATS = (20,21,22)
SOCKET_RUB = ((221.,24.),(235.,15.),(63.,11.))
NEW_HEAD = 2
N_BORE = len(base.BOLT_ANGLES)
D_FACE = -base.BOLT_Y / MM
R_PITCH = base.BOLT_R / MM
R_BOLT = base.BOLT_D / (2*MM)
R_CLEAR = base.CLEAR_R / MM
R_GLASS = base.PANE_R / MM
R_MAX = base.FLANGE_R / MM
TURN_ANGLE = math.degrees(atan2(base.TURN_POS[2], base.TURN_POS[0]))
SEAM = -32.6
FLATS = [(TURN_ANGLE+j,w,h) for j,w,h in ((-6.4,2.4,.29), (1.,3.9,.42), (6.8,1.5,.16))]
WIPES = ((-19.,9.3),(-53.,14.7))
# Angle, radius, count, length, transverse travel in mm. Clear each seat.
BURNISH = ((-28.97,136.9,5,7.2,1.27),(-31.6,141.85,2,3.7,-.41),
           (-15.2,145.74,3,4.9,-.72),(-45.5,143.1,4,10.1,-1.62),
           (-58.6,137.33,2,3.1,-.22),(-75.1,147.04,1,3.8,.64),
           (-1.1,136.89,2,3.2,-1.1),(14.5,144.43,3,5.9,.86),
           (119.1,140.4,1,4.4,-.55),(210.0,137.9,4,6.79,1.))
BRUSH_TRACKS = ((-33.,172.4,10.),(-8.,174.44,4.3),(7.,170.26,8.7),
                (68.,172.14,6.84),(159.,170.32,14.7))
NICKS = ((-24.45,132.73,1.95,1.13),(-36.31,132.59,.64,-1.23))
WITNESS = ((21,61.9),(1,215.))
# Away from the latch the outside radius still has the factory satin.
# Only a few thumb widths are as glossy as the inside rolled edge.
HAND_RUB=((-15.,14.,-.154),(-38.,14.,-.09),(5.,5.,-.026),(164.,18.,-.123),
          (24.,4.,-.083),(8.,2.2,.025),(18.,1.4,-.032))
FLANGE_SATIN=.178
# A few of the older heads have a thin, dull oxide on the top face.
DULL_HEADS=(0,6,11,14,17,19,23)
DULL_HEELS=(0,5,8,10)
LIP_RUB=((-30.,5.4,-.050),(-12.7,7.8,.101),(-35.,1.1,.16),(-53.,7.,.032),
         (-88.,8.,-.032),(14.,8.,-.021),(154.,23.,.062),(215.,16.,-.018))
LIP_DENTS=((-24.68,.35,.092),(-34.93,.49,.104),(-35.59,.184,.072),
           (-76.7,.19,.034),(201.1,.22,.023))


# Clipped residues of four touches. Angle, radius, map centre (from upper
# left), lie, envelope radius in mm, strength. No change on the glass itself.
FINGERS=((-17.5,136.,.148,.10,21.,8.1,.78),
         (-26.4,140.8,.17,.252,-39.,7.7,.93),
         (-32.2,143.8,.369,.64,-74.,8.3,.96),
         (-39.8,134.3,.536,.11,10.,7.7,.82))
SURFACES={'Fingertip':'acg_fingerprints009/opacity','Tooling':'acg_metal007/rough',
          'Brush':'acg_metal009/rough','Wipe':'acg_surfaceimperfections003/opacity'}
# Key, turns, groove transverse scale, depth contribution, nominal roughness,
# anisotropy, bump distance in microns.
METAL=(('alloy',9,.071,-.68,.352,.36,7.2),
       ('lip',9,.047,.64,.277,.272,4.3),
       ('head',1,.032,0.,.341,.37,6.5),
       ('satin',1,.032,0.,.52,.22,12.),
       ('new',1,.029,0.,.265,.28,4.),
       ('buff',1,.034,0.,.335,.35,8.),
       ('trace',7,.054,.73,.342,.29,4.),
       ('fold',7,.054,.73,.312,.31,3.1))


class Part:
    """An editable mesh with independently specified tangencies on each cut."""
    def __init__(self):
        self.xyz, self.normals, self.faces, self.ids = [], [], [], []

    def vert(self,x,y,d,n):
        self.xyz.append((x*MM,y*MM,d*MM))
        self.normals.append(n)
        return len(self.xyz)-1

    def ring(self,n,r,d,deg,offset=(0,0),start=0,form=None):
        rr,zz = cos(radians(deg)),sin(radians(deg))
        loop=[]
        for i in range(n):
            phi=start+tau*i/n
            c,s=cos(phi),sin(phi)
            a,b=r,d
            normal=(rr*c,rr*s,zz)
            if form:
                a,b,normal=form(phi,r,d,normal)
            loop.append(self.vert(offset[0]+a*c,offset[1]+a*s,b,normal))
        return loop

    def face(self,f,mat):
        self.faces.append(f)
        self.ids.append(mat)

    def strip(self,a,b,mat=0,wrap=True):
        assert len(a)==len(b)
        for i in range(len(a) if wrap else len(a)-1):
            j=(i+1)%len(a)
            self.face((a[i],a[j],b[j],b[i]),mat)

    def turn(self,n,profile,*,closed=True,**kw):
        loops=[self.ring(n,*v[:3],**kw) for v in profile]
        for i in range(len(loops) if closed else len(loops)-1):
            self.strip(loops[i],loops[(i+1)%len(loops)],profile[i][3] if len(profile[i])>3 else 0)
        return loops

    def install(self,ob,mats,loc=(0,0,0),spin=0):
        old=ob.data
        me=bpy.data.meshes.new(ob.name+'.Cut')
        me.from_pydata(self.xyz,[],self.faces,shade_flat=False)
        me.shade_smooth()
        for mat in mats:
            me.materials.append(mat)
        me.polygons.foreach_set('material_index',self.ids)
        me.update()
        me.normals_split_custom_set_from_vertices(self.normals)
        ob.modifiers.clear()
        ob.data=me
        ob.location=loc
        ob.rotation_euler=(pi/2,-spin,0)
        if not old.users:
            bpy.data.meshes.remove(old)
        return me


def items(root,name):
    name='RIM_Port.'+name
    return sorted([o for o in root.children if o.name==name or o.name.startswith(name+'.')],
                  key=lambda ob:ob.name)


def lathe(ob,n,profile,*mats,form=None):
    body=Part()
    body.turn(n,profile,form=form)
    return body.install(ob,mats)


class Finish:
    """Separate colour, gloss and topography. The equations use metres.
    Independent loaded maps are named for this insert and packed by build.py.
    """
    def __init__(self,mat):
        self.mat=mat
        self.tree=mat.node_tree
        self.p=self.tree.nodes['Principled BSDF']
        self.out=self.tree.nodes['Material Output']
        for node in list(self.tree.nodes):
            if node not in (self.p,self.out):
                self.tree.nodes.remove(node)
        self.xyz=self.node('TexCoord').outputs['Object']
        self.channels=self.node('SeparateXYZ',self.xyz).outputs
        self.r=None

    def feed(self,dst,src):
        if isinstance(src,bpy.types.NodeSocket):
            self.tree.links.new(src,dst)
        else:
            dst.default_value=src

    def node(self,kind,*args):
        n=self.tree.nodes.new('ShaderNode'+kind)
        for i,v in enumerate(args):
            if v is not None: self.feed(n.inputs[i],v)
        return n

    def set(self,slot,value):
        self.feed(self.p.inputs[slot],value)

    def attr(self,name):
        n=self.node('Attribute')
        n.attribute_name=name
        return n.outputs['Fac']

    def op(self,op,*args,clamp=False):
        n=self.node('Math',*args)
        n.operation=op
        n.use_clamp=clamp
        return n.outputs[0]

    def combine(self,base,*layers):
        for source,amount in layers:
            base=self.op('MULTIPLY_ADD',source,amount,base)
        return base

    def product(self,a,b):
        return self.op('MULTIPLY',a,b)

    def dimension(self,a,lo,hi):
        n=self.node('MapRange',a,lo,hi)
        n.interpolation_type='SMOOTHSTEP'
        n.clamp=True
        return n.outputs['Result']

    def vop(self,op,a,b):
        n=self.node('VectorMath')
        n.operation=op
        self.feed(n.inputs[0],a)
        self.feed(n.inputs['Scale' if op=='SCALE' else 1],b)
        return n.outputs['Value' if op=='DISTANCE' else 'Vector']

    def radius(self):
        if self.r is None:
            self.r=self.vop('DISTANCE',self.node('CombineXYZ',self.channels[0],self.channels[1],0).outputs[0],(0,0,0))
        return self.r

    def noise(self,scale,detail=2.5,source=None):
        n=self.node('TexNoise',self.xyz if source is None else source)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.57
        return n.outputs['Fac']

    def polar(self,repeats,pitch,depth=0):
        a=self.op('ARCTAN2',self.channels[1],self.channels[0])
        u=self.op('MULTIPLY_ADD',a,repeats/tau,.134)
        v=self.op('MULTIPLY_ADD',self.channels[2],depth,self.radius())
        return self.node('CombineXYZ',u,self.product(v,1/pitch),0).outputs[0]

    def image(self,key,vec=None,*,centre=(0,0,0),uv=(0,0,0),rotation=0.,width=.09):
        if vec is None:
            # Object-space XY projection onto the face of the machined part.
            shifted=self.vop('SUBTRACT',self.xyz,centre)
            mapping=self.node('Mapping',shifted,uv,(0.,0.,radians(rotation)),(1./width,)*3)
            vec=mapping.outputs[0]
        n=self.node('TexImage',vec)
        name='RIM_Map.'+key
        im=bpy.data.images.get(name)
        if not im:
            path=__import__('os').environ['C2V_ASSETS']+'/pbr/'+SURFACES[key]+'.jpg'
            im=bpy.data.images.load(path,check_existing=False)
            im.name=name
            im.colorspace_settings.name='Non-Color'
        n.image=im
        n.label=key
        return n.outputs['Color']

    def bump(self,source,microns):
        n=self.node('Bump')
        n.inputs['Distance'].default_value=microns*1.e-6
        n.inputs['Strength'].default_value=.72
        self.feed(n.inputs['Height'],source)
        self.set('Normal',n.outputs[0])

    def gain(self,value):
        self.set('Base Color',self.vop('SCALE',tuple(self.mat.diffuse_color[:3]),value))

    def arrange(self):
        # Simple right to left ordering makes downstream editing easier.
        levels={}
        def depth(n,i):
            if levels.get(n,-1)>=i:
                return
            levels[n]=i
            for slot in n.inputs:
                for link in slot.links:
                    depth(link.from_node,i+1)
        depth(self.out,0)
        ys={}
        for n in list(self.tree.nodes):
            if n not in levels:
                self.tree.nodes.remove(n)
                continue
            layer=levels[n]
            n.location=(600-310*layer,ys.get(layer,250))
            ys[layer]=n.location.y-{'TEX_IMAGE':386,'TEX_NOISE':520,'MAPPING':570,
                                     'TEX_COORD':340,'MAP_RANGE':400}.get(n.type,255)


def fingers(f):
    transfer=0.
    for deg,r,x,y,rotation,size,opacity in FINGERS:
        a=radians(deg)
        c=(r*MM*cos(a),r*MM*sin(a),D_FACE*MM)
        fade=f.dimension(f.vop('DISTANCE',f.xyz,c),size*MM,1.4*MM)
        mask=f.image('Fingertip',centre=c,uv=(x,1.-y,0),rotation=rotation,width=.081)
        # The print ridges lie in a thin veil of oil left by the pad.
        veil=f.combine(.20,(mask,1.19))
        transfer=f.combine(transfer,(f.product(fade,veil),opacity))
    return transfer


def enamel(m):
    f=Finish(m['paint'])
    micro=f.noise(4560,1.8)
    tone=f.noise(91,3.0)
    wipes=f.image('Wipe',width=.096,rotation=-37)
    hair=f.image('Tooling',width=.123,rotation=11)
    oil=fingers(f)
    flank=f.dimension(f.op('ABSOLUTE',f.op('SUBTRACT',f.radius(),R_PITCH*MM)),.00632,.00785)
    # A little more sheen where the edges have been gripped.
    scuff=f.dimension(f.vop('DISTANCE',f.xyz,(.115,-.081,-base.BOLT_Y)),.065,.020)
    wipes=f.product(wipes,f.combine(.76,(scuff,.64)))
    # A wiped fan stops short of each counterbore. Retain a broken halo of
    # transferred oxide at the foot of the head. Use one repeat per sector.
    th=f.op('ARCTAN2',f.channels[1],f.channels[0])
    phase=f.op('FRACT',f.product(th,N_BORE/tau))
    dx=f.product(f.op('SUBTRACT',phase,.5),tau*R_PITCH*MM/N_BORE)
    dy=f.op('SUBTRACT',f.radius(),R_PITCH*MM)
    rr=f.vop('DISTANCE',f.node('CombineXYZ',dx,dy,0.).outputs[0],(0.,0.,0.))
    chatter=f.noise(348,2.2)
    shade=f.dimension(f.combine(rr,(chatter,.0022)),.00945,.00704)
    shade=f.product(shade,f.dimension(tone,.22,.59))
    # The turning shows faintly through the sprayed coat on the bevel.
    line=f.image('Brush',f.polar(13,.038,-.28))
    cut=f.product(flank,line)
    scoured=f.dimension(f.combine(chatter,(wipes,.77)),.35,.81)
    oil=f.dimension(oil,.015,.56)
    f.set('Roughness',f.combine(.166,(tone,.178),(micro,.102),(wipes,.19),
                              (hair,.17),(flank,-.092),(oil,-.119),
                              (shade,.108),(cut,.119),(scoured,.112)))
    f.set('Coat Weight',.069)
    f.set('Coat Roughness',.326)
    tone=f.combine(.601,(tone,.273),(micro,.152),(wipes,.49),(hair,.55),
                   (scoured,.171),(cut,.174))
    f.gain(f.product(tone,f.combine(1.,(oil,-.345),(shade,-.42))))
    peel=f.noise(1260,2.1)
    f.bump(f.combine(micro,(hair,-2.16),(peel,1.12),(wipes,.22),(cut,1.5)),13.5)
    f.arrange()


def polymer(m):
    f=Finish(m['seal'])
    rub=f.attr('RIM_Rub')
    joint=f.attr('RIM_Scarf')
    micro=f.noise(3910,1.7)
    matte=f.noise(569)
    scuff=f.image('Wipe',width=.074,rotation=-19)
    f.set('Roughness',f.combine(.307,(matte,.25),(micro,.261),(rub,-.218),
                                (joint,.18),(scuff,.27)))
    f.set('Sheen Weight',.057)
    f.set('Sheen Roughness',.53)
    f.gain(f.combine(.58,(matte,.35),(micro,.57),(rub,.1),(joint,-.60),(scuff,1.14)))
    f.bump(f.combine(micro,(matte,1.1),(scuff,.55),(joint,-1.48)),36)
    f.arrange()
    # The protected outer bed can return the passing limb at grazing
    # angles. The handled, duller inner beds let this fall away in stages.
    f=Finish(m['pressed'])
    grain=f.noise(1860,1.9)
    f.set('Roughness',f.combine(f.attr('RIM_Compression'),(grain,.096),(1.,-.048)))
    f.set('Specular IOR Level',.62)
    f.bump(grain,3.)
    f.arrange()
    f=Finish(m['fillet'])
    grain=f.noise(3010,1.83)
    squeeze=f.noise(358,2.8)
    f.set('Roughness',f.combine(.321,(grain,.162),(squeeze,.225)))
    f.gain(f.combine(.53,(grain,.34),(squeeze,.54)))
    f.bump(f.combine(grain,(squeeze,1.47)),48)
    f.arrange()
    f=Finish(m['bridge'])
    press=f.image('Tooling',width=.064,rotation=23.)
    wipe=f.image('Wipe',width=.054,rotation=-14.)
    patch=f.noise(446,2.2)
    f.set('Roughness',f.combine(.221,(patch,.29),(press,.24),(wipe,.37)))
    f.gain(f.combine(.324,(patch,.78),(press,1.26),(wipe,.72)))
    f.bump(f.combine(patch,(press,2.3),(wipe,.41)),16)
    f.arrange()
    f=Finish(m['trap'])
    fleck=f.noise(3440,1.9)
    haze=f.image('Wipe',width=.079,rotation=25.)
    # Compressed weave and rub patches on the raised steps of the baffle.
    rub=f.attr('RIM_Rub')
    nap=f.noise(219,3.1)
    f.set('Roughness',f.combine(.292,(fleck,.169),(nap,.294),(rub,-.163),(haze,.17)))
    f.gain(f.combine(.32,(fleck,.5),(nap,.65),(rub,.58),(haze,1.21)))
    f.bump(f.combine(fleck,(nap,1.7),(haze,.68)),29)
    f.arrange()
    f=Finish(m['felt'])
    grains=f.noise(3860,2)
    clump=f.noise(490)
    f.set('Sheen Weight',.132)
    f.set('Sheen Roughness',.59)
    f.set('Roughness',f.combine(.68,(grains,.31)))
    f.gain(f.combine(.52,(grains,.86),(clump,.65),(f.attr('RIM_Rub'),.82)))
    f.bump(f.combine(grains,(clump,.58)),33)
    f.arrange()


def machining(m):
    # The direction of brushing follows each component's own axis.
    for key,repeats,pitch,deep,gloss,aniso,relief in METAL:
        m[key].roughness=gloss
        f=Finish(m[key])
        groove=f.image('Brush',f.polar(repeats,pitch,deep))
        tooth=f.noise(4117,1.6)
        polish=f.noise(185 if repeats>1 else 912,2.1)
        scatter=f.node('ObjectInfo').outputs['Random']
        tangent=f.node('Tangent')
        tangent.direction_type='RADIAL'
        tangent.axis='Z'
        f.set('Tangent',tangent.outputs[0])
        f.set('Anisotropic',aniso)
        if key=='lip':
            f.set('Roughness',f.combine(gloss-.13,(groove,.115),(polish,.05),
                        (scatter,.035),(tooth,.062),(f.attr('RIM_Lustre'),1.)))
        else:
            f.set('Roughness',f.combine(gloss-.256,(groove,.245),(polish,.108),
                        (scatter,.069),(tooth,.096)))
        tint=f.combine(.64,(groove,.278),(polish,.07),(scatter,.17),(tooth,.18))
        if key=='lip':
            # A transparent oxide remains on the less handled outer edge.
            # The wiped metal under it returns the small sharp highlights.
            tint=f.product(tint,f.combine(1.,(f.attr('RIM_Oxide'),-.79)))
        f.gain(tint)
        f.bump(f.combine(groove,(tooth,.28)),relief)
        f.arrange()


def materials(k):
    m={}
    for key,tag in [('felt','Light trap'),('seal','Neoprene'),('paint','Hatch enamel'),
                    ('alloy','Satin aluminium'),('new','Turned sockets'),('trace','Heater trace'),
                    ('back','Door backing')]:
        m[key]=bpy.data.materials['RIM_Port.'+tag]
    m['pressed']=k.mat('Compressed pane edge',shared.CARBON,.015,.37)
    m['trace'].metallic=.79
    m['trace'].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.79
    m['fold']=k.mat('Rolled bronze contact','DABF94',.79,.33)
    m['trap']=k.mat('Blackened baffle edge','3A3937',.43,.437)
    m['fillet']=k.mat('Joint compound','504F4A',.03,.57)
    m['bridge']=k.mat('Blackened spring shield','897D6A',.51,.404)
    m['tin']=k.mat('Edge of spring shield','C1AD8D',.53,.321,noise=873,bump=.000015)
    m['fluff']=k.mat('Caught thread','CEBCA4',.017,.73)
    m['lint']=k.mat('Fibre tips','837C6D',.018,.72)
    m['reset']=k.mat('Cut end','343332',.04,.61,noise=2200,bump=.000041)
    m['shadow']=k.mat('Oxidised seat', '252628',.5,.52,noise=940,bump=.00001)
    m['cut']=k.mat('Cut edge','878985',.84,.32,noise=830,bump=.000009)
    m['lip']=k.mat('Worn lip',shared.DURAL,.90,.285)
    m['head']=k.mat('Socket steel','AEB4B3',.85,.36)
    m['satin']=k.mat('Dull steel','626866',.87,.45)
    m['buff']=k.mat('Tool polish','BABDB9',.88,.255)
    m['inner']=k.mat('Socket well','898D8A',.62,.53,noise=1320,bump=.000016)
    m['driven']=k.mat('Worked socket flats','A9A9AB',.73,.275,noise=1320,bump=.000016)
    m['mark']=k.mat('Lacquer','D8C8A3',.10,.43)
    m['dot']=k.mat('Inspection ochre','C1A570',.03,.41,noise=1460,bump=.000024)
    m['old']=k.mat('Inspection red','A95D43',.09,.51,noise=1700,bump=.000027)
    m['blue']=k.mat('Blued collar','495154',.71,.46,noise=1230,bump=.000019)
    m['primer']=k.mat('Exposed undercoat','686657',.24,.52)
    m['wear']=k.mat('Friction','888B83',.44,.37)
    enamel(m)
    polymer(m)
    machining(m)
    return m


def reveal(root,m):
    # Continuous return behind all three glass lands. Outer edge beds into door.
    R=base.REVEAL_R/MM
    d=-base.DOOR_Y/MM
    lathe(items(root,'Deep reveal')[0],480,[
        (R,d,0),(R,42,18),(169,45,71),(136,46,108),(121,29,157),
        (116,-44,218),(172,-54,310),(172,20,0)], m['back'])


def flange(root,m):
    # Carry shared extrusion up to the lip of the hatch cutout.
    lathe(items(root,'Extrusion')[0],N_FLANGE,[
        (180,24,0),(R_MAX,43.64,0),(R_MAX-.045,43.92,18),(R_MAX-.25,44.36,37),
        (178.37,47.51,37),(178,47.83,65),(177.45,48,90),(175.7,48,90),
        (175.59,47.90,137),(175.50,47.91,52),(175.37,48,90),
        (163.3,48,90),(162.8,48.13,57),(157.44,51.71,57),(156.6,52,90),
        (152.34,52,90),(152.02,51.85,147),(151,48,128),(146,48,135),
        (146,43,201),(165,40,256),(168,24,270)],m['alloy'])
    band=lathe(items(root,'Finger rub')[0],N_FLANGE,[
        (180.17,44.97,28),(179.56,46.55,31),(179.11,47.11,43),
        (178.47,47.70,52),(177.81,48.09,71),(176.94,48.31,81),(176.45,48.38,86),
        (176.09,48.40,95),(175.94,48.30,147),(175.94,47.73,206),
        (177.3,46.36,244)],m['lip'])
    lip_finish(band,outer=True)


def local_arc(a,centre):
    return (math.degrees(a)-centre+180)%360-180


def gaussian(x):
    return exp(-x*x) if abs(x)<3.6 else 0.


GASKET_PROFILE = [
        (168.7,47.84,0),(169,49.09,0),(168.94,49.92,26),(168.56,50.72,40),
        (166.47,53.43,38),(165.99,54.17,25),(165.72,55.07,11),(165.37,57.24,16),
        (165.04,57.94,43),(164.55,58.34,65),(163.81,58.53,81),(162.32,58.82,81),
        (161.9,58.83,92),(161.56,58.76,88),(161.3,58.84,76),(160.1,59,86),
        (158.94,59.08,91),(158.22,58.95,109),(157.7,58.61,138),
        (157.28,57.92,163),(156.3,54.92,160),(155.93,54.23,132),
        (155.64,54.1,99),(153.4,53.53,104),(151,53,180),(152,49.66,270),
        (157,50.17,270),(165,47.47,270)]

def compression(a,r,d,delta):
    # Dents from the clamp, two soft gathers either side of one scarf.
    k=max(0.,min(1.,(d-51)/7))
    pinch=sum(h*gaussian(local_arc(a,angle)/w) for angle,w,h in FLATS)
    crease=(.29*gaussian(delta/.12)+.12*gaussian((delta+.55)/.34)
            +.085*gaussian((delta-.62)/.24)-.074*gaussian((delta-.22)/.15))
    squash=k*(.053*sin(a*23)+.044*sin(a*8+.81)+.023*sin(a*63)-pinch-crease)
    heel=(math.degrees(a)%(360/N_HEEL))-180/N_HEEL
    relief=max(0,r-166.27)*.97*gaussian((heel/1.29)**2)
    return r-.20*squash-relief,d+squash


def gasket(root,m):
    profile=GASKET_PROFILE
    p=Part()
    angles={tau*j/N_SEAL for j in range(N_SEAL)}
    # Fine support loops only near the joint.
    angles=sorted([a for a in angles if abs(local_arc(a,SEAM))>1.6]+
                  [radians(SEAM+360+j*.03) for j in range(-53,54)])
    # A soft return around each captive heel. Sample its shoulder finely.
    for i in range(N_HEEL):
        a=tau*(i+.5)/N_HEEL
        angles=[t for t in angles if abs(t-a)>radians(2.63)]
        angles.extend(a+radians(j*.138) for j in range(-19,20))
    angles.sort()
    joined=[]
    wiped=[]
    loops=[]
    for r,d,deg in profile:
        t=radians(deg)
        row=[]
        for a in angles:
            phi=a+radians(.195*(r-161))
            delta=local_arc(a,SEAM)
            radius,z=compression(phi,r,d,delta)
            # Correct the surface tilt where the seal bends around a head.
            bump=.00018
            rr,zz=compression(phi+bump,r,d,delta+math.degrees(bump))
            radial,depth=cos(t),sin(t)
            tangent=-((rr-radius)*radial+(zz-z)*depth)/(r*bump)
            c,s=cos(phi),sin(phi)
            normal=(c*radial-s*tangent,s*radial+c*tangent,depth)
            row.append(p.vert(radius*c,radius*s,z,normal))
            joined.append(gaussian(delta/.071))
            rub=sum(gaussian(local_arc(phi,mid)/w) for mid,w in WIPES)
            flat=sum(gaussian(local_arc(phi,mid)/w) for mid,w,h in FLATS)
            wiped.append((rub-1.12*flat)*min(1,max(0,(d-50)/8)))
        loops.append(row)
    for j,row in enumerate(loops):
        p.strip(row,loops[(j+1)%len(loops)])
    me=p.install(items(root,'Pressure seal')[0],[m['seal']])
    me.attributes.new('RIM_Scarf','FLOAT','POINT').data.foreach_set('value',joined)
    me.attributes.new('RIM_Rub','FLOAT','POINT').data.foreach_set('value',wiped)


def lip_finish(me,outer=False):
    """Polish where the crew grip, a slight loss of gloss at the tool seats."""
    rub=[]
    for v in me.vertices:
        a=atan2(v.co.y,v.co.x)
        zones=HAND_RUB if outer else LIP_RUB
        rub.append((FLANGE_SATIN if outer else 0.)+sum(g*gaussian(local_arc(a,c)/w) for c,w,g in zones))
    me.attributes.new('RIM_Lustre','FLOAT','POINT').data.foreach_set('value',rub)
    if not outer:
        oxide=[]
        for v in me.vertices:
            a=atan2(v.co.y,v.co.x)
            oxide.append(.09+.044*sin(a*21)+sum(k*gaussian(local_arc(a,c)/w)
                for c,w,k in ((-24.1,1.94,.72),(-25.7,.46,.46),(-34.8,.81,.83),
                              (-35.9,.33,.78),(-48.,3.,.54),(-14.,.8,.57),
                              (-68.,10.,.41),(183.,11.,.71),(202.,4.,.87))))
        me.attributes.new('RIM_Oxide','FLOAT','POINT').data.foreach_set('value',oxide)
    if outer:
        covered=[min(1.,max(.0,v/FLANGE_SATIN)) for v in rub]
        me.attributes.new('RIM_Oxide','FLOAT','POINT').data.foreach_set('value',covered)


def rolled_lip(root,m):
    # Small tool impressions put a few local breaks into the continuous catch.
    sections=[(132,65,41),(131.36,65.54,54),(130.64,65.92,67),(130.28,66,85)]
    sections += [(130.13+.445*cos(radians(b)),65.56+.445*sin(radians(b)),b)
                 for b in (90,103,116,128,141,154,163)]
    sections += [(129.53,65.11,166),(129.21,64.04,162),(129,63,197),(130,62.9,259)]
    angles=[j*tau/N_FACE for j in range(N_FACE)]
    for mid,w,force in LIP_DENTS:
        a=radians(mid%360)
        # Dense only for the width of this contact.
        angles=[t for t in angles if abs(a-t)>radians(2.32*w)]
        angles.extend(a+radians(w*i*.115) for i in range(-20,21))
    p=Part()
    loops=[]
    angles.sort()
    for r,d,angle in sections:
        row=[]
        for a in angles:
            strain,dd=0,0
            for mid,w,h in LIP_DENTS:
                t=(local_arc(a,mid)+.29*(r-129.82))/w
                g=gaussian(t)*h
                strain+=g
                dd+=-2*t*g/(r*radians(w))
            contact=gaussian((r-129.82)/.4)*min(1.,max(0.,(d-64.6)*1.8))
            tn=dd*contact
            b=radians(angle+contact*strain*105.)
            c,s=cos(a),sin(a)
            radius=r+.52*strain*contact
            z=d-.84*strain*contact
            row.append(p.vert(radius*c,radius*s,z,
                       (c*cos(b)-s*tn,s*cos(b)+c*tn,sin(b))))
        loops.append(row)
    for j,row in enumerate(loops):
        p.strip(row,loops[(j+1)%len(loops)])
    me=p.install(items(root,'Bare lip')[0],[m['lip']])
    lip_finish(me)


def light_trap(root,m):
    # The cone falls away from a short blackened shoulder. Two turned
    # steps interrupt grazing returns, with dead flock down in the cut.
    r=R_CLEAR
    me=lathe(items(root,'Inner baffle')[0],648,[
        (129,57,99,1),(126.1,56.86,96,1),(125.05,56.67,105,1),
        (124.85,56.60,116,1),(124.73,56.52,141,1),(124.61,56.25,163),
        (124.56,56.16,130),(124.22,56.08,92),(124.11,56.18,55,1),
        (123.98,56.34,63,1),(123.84,56.38,91,1),(123.32,56.14,122,1),
        (122.91,55.73,144,1),(122.25,54.46,153,1),(122.19,54.18,168,1),
        (122.21,53.80,201),(122.48,53.23,207),(122.37,53.11,128),
        (121.64,53.14,93,1),(121.52,53.05,141,1),(121.33,52.66,153),
        (117.29,45.03,152),(117.18,44.68,179),(117.23,44.21,198),
        (117.23,44.04,155),(117.05,43.99,92),(116.88,44.04,86,1),
        (116.71,44.04,112,1),(116.41,43.53,156),(r+.26,41.43,151),
        (r+.05,41,164,1),(r,40.67,180,1),(r,38.29,180,1),(r+.1,37.92,201),
        (126,24,242),(132,42,0)],m['felt'],m['trap'])
    rub=[]
    for v in me.vertices:
        a=atan2(v.co.y,v.co.x)
        # A thumb polishes only the ridges, right through the charcoal in
        # places. That contact falls off as the cone recedes from the grip.
        k=max(0.,min(1.,(v.co.z/MM-40)*.069))
        rub.append(k*sum(gaussian(local_arc(a,c)/w) for c,w in WIPES))
    me.attributes.new('RIM_Rub','FLOAT','POINT').data.foreach_set('value',rub)


def foil_edge(angle,r,d,n):
    # The roll at the outside is not knife straight. A few hundredths of
    # a millimetre of curl changes how much is visible above the rubber.
    radius=r-R_CLEAR
    slope=.039*sin(9*angle+1.54)+.025*sin(17*angle+1.64)+.012*cos(41*angle-.2)
    curl=.047*sin(5*angle+.2)+.018*sin(21*angle+.54)
    k=min(1.,max(0.,(d+base.PANE_Y[-1]/MM-4.92)*1.8))
    c,s=cos(angle),sin(angle)
    # Tilt the strip normal by the same amount as the rolled surface.
    radial=c*n[0]+s*n[1]-n[2]*k*slope
    t=atan2(n[2],radial)
    # A shallow crimp on the folded foil. Derive the along-edge normal
    # from the same height as the geometry for a broken grazing return.
    phase=local_arc(angle,-46.1)
    amp=.167*gaussian(phase/10.9)
    freq=1.89
    curl-=amp*sin(phase*freq)
    tang=sin(t)*k*amp*(freq*cos(phase*freq)-.0168*phase*sin(phase*freq))/(r*pi/180)
    return r,d+k*(curl+slope*(radius-.35)),(cos(t)*c-tang*s,cos(t)*s+tang*c,sin(t))


def bedding(root,m):
    r=R_CLEAR
    for i,(land,trace,y) in enumerate(zip(items(root,'Rubber land'),items(root,'Trace'),base.PANE_Y)):
        d=-y/MM
        prof=[(121,8,90),(116.49,7.13,100),(116.04,6.96,122),
              (115.79,6.6,154),(r+.15,4.87,162),(r+.02,4.14,176),
              (r+.005,3.27,180,1),(r+.018,1.55,180,1),(r,1.1,180,1),
              (r,-1.4,180,1),(r+.032,-3.56,181,1),(r+.09,-3.99,191),
              (r+.4,-4.34,225),(R_GLASS,-5.67,242),(121,-7,290)]
        outside=i==len(base.PANE_Y)-1
        if outside:
            # Mould draft on the last few mm of the outer seat. A little
            # of the far light can turn back towards the eye at grazing.
            prof[9:13]=[(r,-.34,181,1),(r+.025,-.96,184,1),
                         (r+.242,-3.47,185,1),(r+.282,-3.85,189,1),
                         (r+.442,-4.25,218)]
        me=lathe(land,N_BED,[(a,b+d,*rest) for a,b,*rest in prof],m['seal'],m['pressed'])
        grain=[LAND_ROUGHNESS[i]+.026*sin(11*a+i)+.014*cos(21*a-i*.47)
               for a in (tau*j/N_BED for j in range(N_BED))]
        me.attributes.new('RIM_Compression','FLOAT','POINT').data.foreach_set('value',grain*len(prof))
        # Rolled foil ends exactly at nominal clearance.
        prof=[(r+.7,5.4,115),(r+.37,5.18,136),(r+.07,4.79,148),
              (r+.005,4.63,170),(r,4.52,180),(r,3.55,180),(r+.035,3.44,208),
              (r+.40,3.52,280)]
        if outside:
            # A rolled contact return at the outside land, exposed to
            # the dim cabin liner where the last trace folds under.
            prof[:3]=[(r+1.72,7.38,102,1),(r+1.12,7.27,111,1),
                      (r+.54,6.96,122,1),(r+.14,6.58,137,1),
                      (r+.048,5.69,147),(r+.015,5.51,171)]
        lathe(trace,N_BED,[(a,b+d,*rest) for a,b,*rest in prof],m['trace'],m['fold'],
              form=foil_edge if outside else None)


def retainer(root,m):
    """One solid bored ring. Each angular sector joins the next at both side edges."""
    p=Part()
    N=N_FACE//N_BORE
    W=8  # radial divisions on a sector boundary
    assert N*N_BORE==N_FACE
    r1,r2=R_PITCH-7,R_PITCH+7
    d=D_FACE
    inner,*_,outer=p.turn(N_FACE,[
        (r1,d,90),(134.59,d-.04,102),(134.14,d-.22,119),
        (133.96,67.65,142,2),(133.84,67.49,112,1),(133.67,67.53,83),
        (131.65,66.48,117),(131.12,66.10,129),(130.75,65.5,153),
        (127.30,58.60,153),(127.02,57.91,164),(126.0,52,192),
        (128,48.9,263),(152,49.4,270),(155,51,325),
        (154.12,59.84,6),(154.02,60.83,12),(153.75,61.5,27),
        (151.31,66.38,27),(151.05,66.8,37),(150.77,67.09,58),
        (149.43,d-.21,64),(149.20,d-.067,72),(149.09,d-.015,81),
        (r2,d,90)], closed=False)
    dividers=[]
    for h,deg in enumerate(base.BOLT_ANGLES):
        a=radians(deg-180/N_BORE)
        dividers.append([p.vert((r1+14*j/W)*cos(a),(r1+14*j/W)*sin(a),d,(0,0,1))
                         for j in range(1,W)])
    # The number of points around each hole equals the perimeter of a
    # sector. Direction changes fastest at the two radial tangencies.
    for h,deg in enumerate(base.BOLT_ANGLES):
        indices=[(h*N+j)%N_FACE for j in range(N+1)]
        edge=([outer[i] for i in indices] + dividers[(h+1)%N_BORE][::-1]
              + [inner[i] for i in indices[::-1]] + dividers[h])
        a=radians(deg)
        x,y=R_PITCH*cos(a),R_PITCH*sin(a)
        theta=[atan2(p.xyz[v][1]/MM-y,p.xyz[v][0]/MM-x) for v in edge]
        for radius,z,angle,mat in (
            (6.07,  0,90,0), (5.96,-.018,109,0), (5.878,-.064,128,1),
            (5.645,-.323,137,1), (5.598,-.402,156,1), (5.58,-.485,180,1),
            (5.58,-2.44,180,2),(5.53,-2.53,135,2),(5.43,-2.56,90,2)):
            # As the drilled face turns into the hole its normal faces
            # inward, and then up towards the camera again at the floor.
            q=cos(radians(angle))
            v=sin(radians(angle))
            loop=[]
            for t in theta:
                # The seating tool grazed the paint on the trailing side of
                # three holes. Let the polished edge widen a fraction here.
                worn=0.
                if h in TOOL_SEATS:
                    c,w=SOCKET_RUB[TOOL_SEATS.index(h)]
                    worn=(.14*gaussian(local_arc(t,c)/w)+.038*gaussian(local_arc(t,c+28)/19))
                rr=radius+worn*max(0,1+z/.38)
                loop.append(p.vert(x+rr*cos(t),y+rr*sin(t),d+z,(q*cos(t),q*sin(t),v)))
            p.strip(edge,loop,mat)
            edge=loop
        p.face(edge,2)
    p.install(items(root,'Retainer')[0],[m['paint'],m['cut'],m['shadow']])


def positions(r,deg):
    a=radians(deg)
    return (r*cos(a)*MM,0,r*sin(a)*MM)


def washer(ob,m,location,spin):
    p=Part()
    p.turn(42,[(5.38,-2.60,0),(5.44,-2.01,0),(5.37,-1.90,61),(5.23,-1.88,90),
               (5.12,-1.91,104),(4.31,-1.91,90),(4.20,-2.56,190)],
           offset=(0,0))
    p.install(ob,[m['shadow']],location,spin)


def hex_ring(p,n,r,d,slope,wear=None):
    """Broached hex recess, radiused corners. Radius to a point.
    On the worked screws the loading side of a few flats is rolled inwards.
    """
    pts=[]
    steps=n//6
    for i in range(6):
        a=tau*i/6
        ca,sa=cos(a),sin(a)
        cx,sy=cos(a+pi/3),sin(a+pi/3)
        for j in range(steps):
            t=0 if j==0 else .034+.932*(j-1)/(steps-2)
            x,y=ca*(1-t)+cx*t,sa*(1-t)+sy*t
            if j==0:
                x*=.991
                y*=.991
            normal_angle=a+(pi/6 if j else 0.)
            rolled=0.
            bruise=0.
            if wear and r>=2.39:
                pressure,centre,width=wear[i]
                rolled=pressure*gaussian((t-.78)/.139)*gaussian((r-2.607)/.18)
                # Minute lip raised beside the loaded corner of the flat.
                # The key bears one end and pushes a shallow hollow into it.
                offset=(t-centre+.13*(r-2.56))/width
                bite=pressure*gaussian(offset)*gaussian((r-2.56)/.17)
                bruise=bite-.31*pressure*gaussian((offset-1.26)/.72)*gaussian((r-2.58)/.11)
                normal_angle-=.38*offset*bite
            q=radians(slope-rolled*8+bruise*11)
            nr=cos(q)
            edge=r+.052*rolled+.079*bruise
            pts.append(p.vert(edge*x,edge*y,d-.026*rolled-.035*bruise,
                        (nr*cos(normal_angle),nr*sin(normal_angle),sin(q))))
    return pts


def head(ob,socket,m,loc,spin,index,rng):
    """9.8 mm turned shoulder against a dark washer. Hollow, with a die mark in the floor."""
    polished=index in TOOL_SEATS
    newer=index==NEW_HEAD
    n=N_WORKED if polished else N_HEAD
    r=R_BOLT
    p=Part()
    d=rng.uniform(1.02,1.57)
    bevel=rng.uniform(.30,.60)
    if index==21: bevel=.57
    if newer: bevel=.35
    start=r-bevel
    bottom,*_,edge=p.turn(n,[
        (4.62,-1.945,270),(4.83,-1.89,313),(r,-1.71,0),
        (r,d-.87,0),(r-.016,d-.765,9),(r-.049,d-.534,10),
        (r-.091,d-.401,26,1),(start+.15,d-.083,49,1),
        (start+.066,d-.021,63,1),(start,d,90),
        (4.18,d,90),(4.09,d-.039,111,4),(3.92,d-.051,78,4),(3.825,d,74),
        (2.965,d,90)],closed=False)
    p.face(bottom[::-1],0)
    # Keep the recess and its broached bottom as one watertight shell. Tag
    # the cut on this object for isolated material or fit adjustments.
    wear_rng=random.Random(FASTENER_SEED+11*index)
    wear=[(wear_rng.uniform(.48,1.14) if polished else wear_rng.uniform(.02,.29),
           wear_rng.uniform(.12,.26),wear_rng.uniform(.048,.099)) for _ in range(6)]
    first=len(p.xyz)
    for radius,z,slope,mat in [(2.785,0,90,0),(2.689,-.023,112,1),
                (2.616,-.078,133,1),(2.44,-.252,137,1),(2.395,-.33,164,2),
                (2.39,-.40,180,2),(2.368,-2.48,180,2),(2.31,-2.57,140,2),
                (2.19,-2.61,90,2)]:
        loop=hex_ring(p,n,radius,d+z,slope,wear)
        p.strip(edge,loop,mat)
        edge=loop
    centre=p.ring(n,1.18,d-2.63,93)
    p.strip(edge,centre,3)
    floor=p.vert(0,0,d-2.89,(0,0,1))
    for i,point in enumerate(centre):
        p.face((point,centre[(i+1)%len(centre)],floor),3)
    finish='new' if newer else ('buff' if polished else 'head')
    if index in DULL_HEADS: finish='satin'
    flats=m['driven'] if polished else m['inner']
    # On several older heads the parkerized finish has survived even on
    # the rim. The new screw is still bright right down the broach.
    edge_mat=m['lip'] if polished or newer else m['cut']
    if index in DULL_HEADS: edge_mat=m['blue']
    p.install(ob,[m[finish],edge_mat,flats,m['shadow'],m['cut'] if polished else m[finish]],loc,spin)
    ob.vertex_groups.new(name=socket.name).add(list(range(first,len(p.xyz))),1.,'REPLACE')
    old=socket.data
    bpy.data.objects.remove(socket,do_unlink=True)
    if not old.users:
        bpy.data.meshes.remove(old)


def bolts(root,m):
    rng=random.Random(FASTENER_SEED)
    sets=zip(base.BOLT_ANGLES,items(root,'Recess'),items(root,'Bolt'),items(root,'Socket'))
    for i,(deg,recess,bolt,socket) in enumerate(sets):
        spin=rng.uniform(0,tau)
        if i==21: spin+=radians(4.6)
        loc=positions(R_PITCH,deg)
        loc=(loc[0],base.BOLT_Y,loc[2])
        washer(recess,m,loc,spin)
        head(bolt,socket,m,loc,spin,i,rng)


def heels(root,m):
    """Forged eight-sided head, captive seat, shallow depression from the die."""
    rng=random.Random(FASTENER_SEED+7)
    for i,ob in enumerate(items(root,'Heel')):
        loc=positions(base.HEEL_R/MM,(i+.5)*360/N_HEEL)
        spin=rng.uniform(0,tau)
        p=Part()
        # Same angular sampling from seat to crown. Extra points soften
        # the octagon's ridges independent of the turning on the face.
        cuts=[]
        for j in range(8):
            a=tau*j/8
            for t in (0.,.061,.287,.5,.713,.939):
                x=cos(a)*(1-t)+cos(a+pi/4)*t
                y=sin(a)*(1-t)+sin(a+pi/4)*t
                cuts.append((atan2(y,x),a+(pi/8 if t else 0),hypot(x,y) if t else .993))
        edge=None
        z=rng.uniform(50.35,50.62)
        inset=rng.uniform(2.11,2.38)
        press=rng.uniform(.062,.128)
        for r,d,angle,faceted,slot in [
              (4.16,47.87,270,0,0),(4.27,47.962,0,0,0),(4.26,48.18,9,0,0),
              (4.12,48.33,73,0,0),(4.03,48.36,90,0,0),(3.94,48.36,90,1,0),
              (3.88,48.40,34,1,0),(3.91,48.47,0,1,1),(3.94,z-.47,0,1,1),
              (3.90,z-.36,26,1,2),(3.46,z-.032,58,1,2),(3.34,z,90,1,1),
              (inset+.18,z,90,0,1),(inset+.066,z-.02,115,0,1),
              (inset-.06,z-press+.016,124,0,2),(inset-.18,z-press,90,0,1)]:
            row=[]
            for phi,normal,shape in cuts:
                rr=r*shape if faceted else r
                a=normal if faceted else phi
                k=cos(radians(angle))
                row.append(p.vert(rr*cos(phi),rr*sin(phi),d,(cos(a)*k,sin(a)*k,sin(radians(angle)))))
            if edge is None:
                p.face(row[::-1],0)
            else:
                p.strip(edge,row,prev)
            edge,prev=row,slot
        p.face(edge,1)
        finish='satin' if i in DULL_HEELS else 'head'
        p.install(ob,[m['shadow'],m[finish],m['cut']],loc,spin)


def install_marks(body,root,kit,name,mats,loc=(0,0,0),spin=0):
    ob=kit.mesh(name,[],[],None,root)
    body.install(ob,mats,loc,spin)
    return ob


def scar(p,rng,angle,length,radius,width,drift,surface,n,steps=23):
    """A trace where a tool has slid. Unequal shoulders break into the substrate.
    Width and length are mm. We keep the actual height below one third pixel.
    """
    prev=None
    phase=rng.uniform(0,tau)
    freq=rng.uniform(6,18)
    for j in range(steps+1):
        t=j/steps
        a=radians(angle)+(t-.5)*length/radius
        c,s=cos(a),sin(a)
        r0=radius+drift*(t-.5)+width*(.082*sin(freq*t+phase)+rng.uniform(-.09,.09))
        w=width*(.032+sin(pi*t)**.55)*rng.uniform(.57,1.25)*(.81+.19*sin(t*17+phase))
        depth=min(.015,.22*w)
        row=[]
        for k,h,da in [(1,-.003,1),(.56,.64*depth,-7),(-.23,depth,4),(-1,-.004,16)]:
            r=r0+w*k*.5
            q=radians(n+da+rng.uniform(-3,3))
            row.append(p.vert(r*c,r*s,surface(r)+h,(cos(q)*c,cos(q)*s,sin(q))))
        if prev is None:
            p.face(tuple(row),0)
        else:
            p.face((prev[-1],row[-1],row[0],prev[0]),0)
            # Scraped down to primer here, to aluminium there.
            for i,slot in enumerate((0,1 if rng.random()<.68 else 0,2)):
                p.face((prev[i],row[i],row[i+1],prev[i+1]),slot)
        prev=row
    p.face(tuple(reversed(prev)),0)


def burnishing(root,kit,m):
    # Replace the shared raised tubes by feathered metal within the finish.
    for o in items(root,'Burnish'):
        curve=o.data
        bpy.data.objects.remove(o,do_unlink=True)
        if not curve.users: bpy.data.curves.remove(curve)
    rng=random.Random(DETAIL_SEED)
    for angle,radius,count,extent,drift in BURNISH:
        for j in range(count):
            p=Part()
            length=extent*rng.uniform(.45,1.)
            centre=angle+rng.uniform(-1.,1.)*(extent-length)/5.
            r=radius+j*rng.uniform(.19,.53)
            w=rng.uniform(.082,.218)*(1 if j==0 else .56)
            scar(p,rng,centre,length,r,w,drift*length/extent,lambda r:D_FACE,90,
                 steps=max(9,round(length*6)))
            install_marks(p,root,kit,'Burnish',[m['wear'],m['cut'],m['primer']])
    for a,r,l in BRUSH_TRACKS:
        p=Part()
        for j in range(rng.randint(2,4)):
            scar(p,rng,a+rng.uniform(-.48,.48),l*rng.uniform(.28,1.),r+rng.uniform(-.14,.23),
                 rng.uniform(.023,.082),rng.uniform(-.15,.06),lambda r:48,90,steps=36)
        install_marks(p,root,kit,'Broken brush',[m['head'],m['buff'],m['cut']])
    for a,r,l,drift in NICKS:
        p=Part()
        scar(p,rng,a,l,r,.39,drift,lambda v:66.48+(v-131.65)*1.3/2.49,117,steps=27)
        install_marks(p,root,kit,'Lip nick',[m['primer'],m['alloy'],m['cut']])


def witness(root,kit,m):
    """Two remnants of inspection lacquer just short of a socket mouth."""
    rng=random.Random(DETAIL_SEED+38)
    for index,spin in WITNESS:
        ob=items(root,'Bolt')[index]
        d=max(v.co.z for v in ob.data.vertices)/MM
        p=Part()
        # A fleck dragged out from the broach. Thin, broken trails of dry
        # lacquer stay attached to the flat between the chamfer and groove.
        for x0,x1,y0,w,h in ((2.86,3.54,.00,.155,.030),
                             (3.17,3.83,.135,.051,.021),
                             (3.59,3.77,-.031,.034,.014)):
            prev=None
            phase=rng.uniform(0,tau)
            steps=28
            for j in range(steps+1):
                t=j/steps
                x=x0+(x1-x0)*t
                y=y0+.17*(x-3.2)+.018*sin(t*7+phase)
                half=w*(.026+sin(t*pi)**.58)*(.80+.27*cos(9*t+phase))
                lo=y-half*rng.uniform(.53,1.26)
                hi=y+half*rng.uniform(.69,1.13)
                row=[]
                for u,z,ny in ((0,-.012,-.75),(.09,.48,-.44),(.34,.84,-.09),
                               (.66,1.,.12),(.91,.37,.43),(1,-.012,.71)):
                    dz=z if z<0 else h*z*rng.uniform(.73,1.21)
                    row.append(p.vert(x,lo+u*(hi-lo),d+dz,(0,ny,1.)))
                if prev is None:
                    p.face(row,0)
                else:
                    p.strip(row,prev)
                prev=row
            p.face(row[::-1],0)
        install_marks(p,root,kit,'Lacquer fleck',[m['mark']],ob.location,radians(spin))



# A small inspection brush is dragged off a few heads and picked up on
# the flange again. Most of the paint survives in the turned recess.
CHECKS = ((1,203.,.51,8.7,'old'), (8,36.,.59,7.8,'dot'),
          (12,117.,.67,9.4,'old'),(15,164.,.42,8.3,'dot'),
          (18,14.,.62,8.9,'old'),(21,111.,.79,8.81,'dot'),(22,42.,.49,7.65,'old'))

def inspection(root,kit,m):
    rng=random.Random(65122)
    for idx,deg,width,end,key in CHECKS:
        ob=items(root,'Bolt')[idx]
        # Follow actual turned profile, including the two-tool cut near
        # the outer edge. Coordinates in the plane of the screw face.
        n=N_WORKED if idx in TOOL_SEATS else N_HEAD
        profile=[(hypot(*v.co.xy)/MM,v.co.z/MM) for v in list(ob.data.vertices)[:15*n:n]][::-1]
        p=Part()
        def paint(x0,x1,w,offset,head,steps):
            previous=None
            seed=rng.random()*tau
            for j in range(steps+1):
                u=j/steps
                x=x0+(x1-x0)*u
                centre=offset+.066*sin(x*3+seed)+.046*(x-5)
                bulge=(.80+.12*cos(7*u+seed)+.07*sin(23*u+seed))
                taper=(.035+sin(pi*u)**(.36 if head else .54))
                lo=centre-w*taper*bulge*rng.uniform(.82,1.12)
                hi=centre+w*taper*bulge*rng.uniform(.71,1.04)
                row=[]
                for v,h,slope in ((0,-.058,-.64),(.062,.026,-.41),(.31,.061,-.12),
                                  (.67,.052,.08),(.93,.025,.39),(1,-.058,.67)):
                    y=lo+v*(hi-lo)
                    r=hypot(x,y)
                    z=0.
                    tilt=0.
                    if head:
                        for (r1,d1),(r2,d2) in zip(profile,profile[1:]):
                            if r<=r2 and r2>r1:
                                tilt=(d1-d2)/(r2-r1)
                                z=d1-tilt*(r-r1)
                                break
                    elif r<6.07:
                        # The remaining speck on the seat is pulled down
                        # the inner chamfer before breaking at the washer.
                        for r1,d1,r2,d2 in ((5.645,-.323,5.878,-.064),
                                          (5.878,-.064,5.96,-.018),
                                          (5.96,-.018,6.07,0)):
                            if r<=r2:
                                tilt=(d1-d2)/(r2-r1)
                                z=d1-tilt*(r-r1)
                                break
                    dz=h if h<0 else h*(.32+.74*taper)*rng.uniform(.77,1.18)
                    row.append(p.vert(x,y,z+dz,(tilt+.09*sin(u*13),slope,1)))
                if previous is None: p.face(row,0)
                else: p.strip(row,previous)
                previous=row
            p.face(previous[::-1],0)
        paint(2.87,4.868,width,0,True,30)
        paint(5.69,end,width*.89,.04,False,26)
        if idx in (21,12,18):
            paint(6.21,end+.42,width*.126,-width*.63,False,15)
        install_marks(p,root,kit,'Inspection paint',[m[key]],ob.location,radians(deg))


def squeeze_out(root,kit,m):
    """Dressed compound in the actual corner at R126.87, D56.95.
    Two slightly different swipes. A diagonal stop and a ridge where the
    second pass buckled the end of the first, tucked against the metal.
    """
    for low,high,steps,scale in [(-52.6,-30.2,352,1.),(-30.28,-13.4,275,.85),
                                  (177.,193.,107,.60)]:
        p=Part()
        prev=None
        for j in range(steps+1):
            t=j/steps
            a=radians(low+t*(high-low))
            joint=local_arc(a,-30.24)
            cut=gaussian(joint/.114)
            fold=.29*gaussian((joint-.48)/.29)+.17*gaussian((joint+.61)/.25)
            flow=1.+.146*sin(29*a+.4)+.085*cos(81*a-1.1)+.043*sin(172*a)
            feather=min(1.,min(t if low!=-30.28 else 1.,(1.-t) if high!=-30.2 else 1.)*6.3)
            thick=scale*(.045+.955*feather**.57)
            w=(1.34*flow-.35*cut+.67*fold)*thick
            height=(1.09-.72*cut+fold+.127*cos(54*a)+.076*cos(137*a))*thick
            row=[]
            # Inward free edge followed by a folded, tooled valley. Ends
            # penetrate both walls, even where the bead tapers away.
            for u,v,normal in [(-1.04,-.27,205),(-1.01,.06,168),(-.92,.27,125),
                            (-.76,.34,98),(-.57,.29,87),(-.35,.47,129),
                            (-.22,.85,147),(-.087,.97,109),(.082,1.05,118),
                            (.19,1.31,133),(.74,1.26,24),(.56,-.25,275)]:
                ang=a+radians(.22*u+.019*cos(a*314+u))
                r=126.86+u*w
                z=56.94+.054*(r-126.86)+v*height
                b=radians(normal+4*sin(111*a+u*4))
                slope=.08*sin(a*172)+.042*cos(56*a)+.37*joint*cut/.114
                x,y=cos(ang),sin(ang)
                row.append(p.vert(r*x,r*y,z,(x*cos(b)-slope*y,y*cos(b)+slope*x,sin(b))))
            if prev is None: p.face(row[::-1],1)
            else: p.strip(prev,row,1 if cut>.58 else 0)
            prev=row
        p.face(prev,1)
        install_marks(p,root,kit,'Squeezed fillet',[m['fillet'],m['reset']])


def terminal_shoe(root,kit,m):
    """A blacked spring cover follows the heater connection over the light
    trap. Rolled edge caught under the front seat, rear leg under the cone.
    Pressed from .24 mm stock, with one low embossed stiffening rib.
    """
    p=Part()
    # r, d and outward normal angle on the crown of each bend
    path=[(116.2,42.42,235),(115.99,42.69,198),(115.98,42.98,163),
          (116.25,43.60,153),(116.56,44.16,150),(116.77,44.55,159),
          (116.91,44.92,157),(117.15,45.49,153),(117.34,45.84,152),
          (117.62,46.42,152),(117.8,46.73,152),(118.14,47.36,152),
          (118.86,48.73,152),(119.74,50.45,152),(120.19,51.30,152),
          (120.5,51.85,151),(120.79,52.39,153),(121.10,53.08,150),
          (121.36,53.42,124),(121.68,53.57,115),(121.85,53.73,158),
          (121.89,54.16,178),(121.94,54.48,160),(122.22,55.17,150),
          (122.80,56.07,135),(123.22,56.41,119),(123.81,56.65,103),
          (124.24,56.69,93),(124.64,56.74,103),(125.39,56.98,105),
          (125.80,57.21,128),(126.28,57.76,149),(126.78,58.46,129),
          (127.06,58.54,82),(127.32,58.40,43),(127.66,57.88,12)]
    # Traverse the width of the stamping. Roll both sheared edges around
    # to its underside. The exposed narrow flats have lost the blacking.
    section=[(-2.94,-.115,-78),(-2.913,-.052,-45),(-2.82,-.006,-12),
             (-2.62,.0,0),(-2.05,.014,1),(-1.18,.018,0)]
    section.extend((i*.112+.04, .018,0) for i in range(-10,11))
    section.extend([(1.38,.013,0),(2.37,.003,1),(2.78,0,1),
                    (2.89,-.035,32),(2.94,-.12,84),(2.904,-.21,143),
                    (2.76,-.24,180),(1.39,-.24,180),(0,-.24,180),
                    (-1.39,-.24,180),(-2.73,-.24,180),(-2.9,-.214,219)])
    prev=None
    for j,(r,d,q) in enumerate(path):
        row=[]
        col=radians(q)
        # Short die stroke doesn't reach either returned end.
        k=gaussian(((d-48.92)/2.84)**3)
        a=radians(-22.1)+.00016*(d-49.)
        for i,(u,z,b) in enumerate(section):
            if abs(b)<30:
                rib=.285*gaussian(((u-.12)/.638)**2)*k
                z+=rib
                b+=math.degrees(math.atan(4*rib*(u-.12)**3/.638**4))
            angle=a+u/r
            c,t=cos(angle),sin(angle)
            rr=r+cos(col)*z
            tangent=sin(radians(b))
            radial=cos(radians(b))*cos(col)
            axial=cos(radians(b))*sin(col)
            row.append(p.vert(rr*c,rr*t,d+sin(col)*z,
                              (radial*c-t*tangent,radial*t+c*tangent,axial)))
        if prev is None: p.face(row,0)
        else:
            for i in range(len(row)):
                h=(i+1)%len(row)
                worn=(i in (0,1,31) and j in range(5,31)) or (i==30 and 11<j<25)
                p.face((prev[i],row[i],row[h],prev[h]),int(worn))
        prev=row
    p.face(prev[::-1],0)
    install_marks(p,root,kit,'Trace cover',[m['bridge'],m['tin']])


    # Peened eye at the top of the bend. The rim bites through the
    # blacking on one side and the punch leaves a dark, shallow crater.
    p=Part()
    angle=radians(-22.1)+.00123
    r0=124.41
    d0=56.73
    a=radians(9.2)
    c,t=cos(angle),sin(angle)
    bottom,*_,last=p.turn(48,[(1.32,-.49,325),(1.39,-.15,356),(1.39,.016,15),
                  (1.34,.084,57,1),(1.26,.121,86),(1.13,.11,95,2),
                  (1.06,.126,56,2),(.96,.252,39,1),(.863,.315,76,1),
                  (.765,.33,90,1),(.66,.325,95,1),(.59,.302,119,1),
                  (.496,.175,146,2),(.448,-.012,170,2),(.383,-.137,134,2)],closed=False)
    p.face(bottom[::-1],2)
    p.face(last,2)
    def tilt(x,y,z):
        r=cos(a)*x-sin(a)*z
        return r*c-y*t,r*t+y*c,sin(a)*x+cos(a)*z
    p.xyz=[tilt(1.18*x,1.18*y,z) for x,y,z in p.xyz]
    p.normals=[tilt(*n) for n in p.normals]
    install_marks(p,root,kit,'Staked eye',[m['blue'],m['tin'],m['shadow']],
                  (MM*r0*c,-MM*d0,MM*r0*t))

def working_arcs(root,kit,m):
    # Partial sweeps around the mouth of a bore. Elliptical in projection.
    # Short strokes stop before they meet the milled rim of the face.
    rng=random.Random(205)
    groups=[(21,51.,5.7,6.83,3),(21,236.,8.6,6.42,4),(21,163.,2.3,6.55,2),
            (22,213.,5.2,6.94,2),(20,221.,6.5,6.67,2),
            (15,142.,4.7,6.53,3),(12,95.,6.7,6.54,3),(14,285.,5.1,6.43,1),
            (1,134.,4.7,6.4,2),(19,164.,5.2,6.54,2)]
    for idx,bearing,ln,r0,count in groups:
        ob=items(root,'Bolt')[idx]
        p=Part()
        for j in range(count):
            r=r0+.162*j+.064*rng.uniform(-1.,1.)
            length=ln*rng.uniform(.41,1.03)
            width=rng.uniform(.049,.13) if j else rng.uniform(.16,.33)
            scar(p,rng,bearing+rng.uniform(-9.,6.),length,r,width,
                 rng.uniform(-.44,.31),lambda r:0.,90,steps=max(11,round(length*4.25)))
        install_marks(p,root,kit,'Tool sweep',[m['shadow'],m['cut'],m['lip']],ob.location)
    # A few dots through blacking on the inside crest. The underlying
    # extrusion shows only on the high side, leaving the rest oxidised.
    for a,l,w in [(-33.32,1.91,.34),(-34.3,.59,.17),(-17.9,1.38,.26),
                  (-18.44,.93,.24),(-47.62,1.41,.38),(191.5,1.6,.32),(190.1,.92,.19)]:
        p=Part()
        scar(p,rng,a,l,123.56,w,.085,lambda r:56.14+(r-123.32)*.24/.52,122,steps=16)
        install_marks(p,root,kit,'Edge transfer',[m['shadow'],m['cut'],m['tin']])

def thread(root,kit,m):
    """One bent yarn end caught at the fillet. Deform only the free end.
    All three states are stored on the mesh and share their first loops.
    """
    from mathutils import Vector
    def strand(amplitude):
        p=Part()
        points=[]
        for i in range(45):
            t=i/44
            wave=max(0,(t-.11)/.89)**1.82
            r=126.39-2.05*t-2.21*t*t+.39*sin(4*t)-wave*1.25*amplitude
            a=radians(-32.91-3.11*t+.25*sin(6.3*t)+wave*.593*amplitude)
            d=57.01+1.07*sin(t*2.8)+.40*t-.76*t*t+.51*wave*amplitude
            points.append(Vector((r*cos(a),r*sin(a),d)))
        prev=None
        for i,point in enumerate(points):
            t=i/44
            width=.086*(1-t**4*.92)*(1.+.082*cos(46*t))
            direction=(points[min(44,i+1)]-points[max(i-1,0)]).normalized()
            right=direction.cross(Vector((0,0,1))).normalized()
            up=direction.cross(right)
            row=[]
            for j in range(7):
                u=tau*j/7
                n=right*cos(u)+up*sin(u)
                row.append(p.vert(*(point+n*width),tuple(n)))
            if prev is None: p.face(row[::-1],0)
            else: p.strip(prev,row)
            prev=row
        p.face(prev,1)
        return p
    ob=install_marks(strand(0.),root,kit,'Caught fibre',[m['fluff'],m['lint']])
    ob.shape_key_add(name='Set')
    ob.data.shape_keys.name='RIM_Lint'
    for sign in (-1,1):
        k=ob.shape_key_add(name='Draft %d'%sign,from_mix=False)
        for pt,co in zip(k.data,strand(sign).xyz): pt.co=co
        for frame,value in [(-12,-.91),(1,-.54),(12,.66),(20,.95),(36,-.81),
             (48,-.43),(65,.87),(77,.61),(97,-.74),(113,.44),(128,.81),
             (146,-.83),(161,.43),(178,.88),(200,-.81),(220,.91)]:
            k.value=max(0.,value*sign)
            k.keyframe_insert('value',frame=frame)
    ob.data.shape_keys.animation_data.action.name='RIM_Cabin draft'


def remnants(root,kit,m):
    # Small nap and seal trimmings held down in the recessed channel.
    # Points on the high side of the ridge are sparse even by the joint.
    p=Part()
    rng=random.Random(4836)
    for centre,half,count in [(-31.,3.4,42),(-23.5,3.1,22),(-18.,4.,15),
                    (-47.7,3.6,28),(-67.,4.,9),(190.,8.,27)]:
        for i in range(count):
            a=radians(centre+rng.gauss(0.,.6)*half)
            u=rng.random()
            if u<.4:
                r=124.32+rng.uniform(-.08,.13)
                z=56.08+(r-124.22)*.08/.34
            elif u<.81:
                r=rng.uniform(121.84,122.37)
                z=53.14-(r-121.64)*.03/.73
            else:
                r=rng.uniform(123.47,123.69)
                z=56.14+(r-123.32)*.24/.52
            s,c=sin(a),cos(a)
            radius=.022+.092*rng.random()**2.5
            length=radius*rng.uniform(.91,2.44)
            z-=radius*.14
            row=[]
            for x,y,h in [(1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(.11,-.08,.91),(0,0,-.87)]:
                across=r+radius*x
                along=length*y
                row.append(p.vert(across*c-along*s,across*s+along*c,z+radius*h,
                                  (c*x-s*y,s*x+c*y,h)))
            slot=rng.choices([0,1,2],[.45,.38,.17])[0]
            for j in range(4):
                p.face((row[j],row[(j+1)%4],row[4]),slot)
                p.face((row[(j+1)%4],row[j],row[5]),slot)
    install_marks(p,root,kit,'Trapped fibres',[m['reset'],m['lint'],m['fluff']])

def build():
    """Refine the independent shared insert in its original collection."""
    col=base.group('RIM')
    root=base.insert('RIM',col)
    kit=shared._Kit('RIM_Port')
    kit.collection=col
    m=materials(kit)
    reveal(root,m)
    flange(root,m)
    gasket(root,m)
    retainer(root,m)
    bolts(root,m)
    heels(root,m)
    rolled_lip(root,m)
    light_trap(root,m)
    bedding(root,m)
    burnishing(root,kit,m)
    witness(root,kit,m)
    inspection(root,kit,m)
    squeeze_out(root,kit,m)
    terminal_shoe(root,kit,m)
    working_arcs(root,kit,m)
    remnants(root,kit,m)
    thread(root,kit,m)
