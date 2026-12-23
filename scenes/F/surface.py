"""One man in Columbia · flight finishes.

Preserve the builders' seams, contact attributes and moving reflections.
Work in the individual machining or roll coordinates. No world-space
texture, baked lighting or dependency on the camera or shot number.
"""
import math
import re
from collections import defaultdict
import bpy
import shared


class _Finish:
    """Insert a small branch between the existing finish and its closure."""
    def __init__(self, mat, shader, part, description):
        self.mat, self.shader, self.part = mat, shader, part
        self.name = mat.name.lower()
        self.tree = mat.node_tree
        self.ins = shader.inputs
        self.rows = defaultdict(int)
        self.label = description
        self.origin = min(n.location.y for n in self.tree.nodes) - 540
        self.x = shader.location.x

    def node(self, kind, col, label=''):
        n = self.tree.nodes.new('ShaderNode'+kind)
        n.label = label or self.label
        n.location = (self.x+col*245, self.origin - 345*self.rows[col])
        self.rows[col] += 2 if kind in ('TexImage','TexNoise','TexCoord') else 1
        return n

    def read(self, key):
        s = self.ins[key]
        if s.is_linked:
            return s.links[0].from_socket
        if s.type == 'RGBA':
            return s.default_value[:3]
        return s.default_value

    def put(self, pin, src):
        if isinstance(src,bpy.types.NodeSocket):
            self.tree.links.new(src,pin)
        else:
            pin.default_value = src

    def set(self,key,value):
        self.put(self.ins[key],value)

    def num(self, op, col, *src, clip=False, label=''):
        n=self.node('Math',col,label)
        n.operation=op
        n.use_clamp=clip
        for pin,arg in zip(n.inputs,src):
            self.put(pin,arg)
        return n.outputs[0]

    def vec(self, op, col, x, y):
        n=self.node('VectorMath',col)
        n.operation=op
        self.put(n.inputs[0],x)
        self.put(n.inputs['Scale' if op=='SCALE' else 1],y)
        return n.outputs[0]

    def xyz(self, col, x,y,z=0.):
        n=self.node('CombineXYZ',col)
        for pin,arg in zip(n.inputs,(x,y,z)):
            self.put(pin,arg)
        return n.outputs[0]

    def noise(self,col,xyz,scale,detail=2.,label=''):
        n=self.node('TexNoise',col,label)
        self.put(n.inputs['Vector'],xyz)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs['Fac']

    def coord(self,col):
        return self.node('TexCoord',col).outputs['Object']

    def vary(self, col, x, lo, hi, a, b):
        n=self.node('MapRange',col)
        for pin,arg in zip(n.inputs,(x,lo,hi,a,b)):
            self.put(pin,arg)
        return n.outputs[0]

    def tint(self, tint=None, amount=None):
        c=self.read('Base Color')
        if tint is not None:
            if isinstance(c,tuple) and isinstance(tint,tuple):
                c=tuple(min(.98,max(.0,a*b)) for a,b in zip(c,tint))
                self.set('Base Color',(*c,1.))
            else:
                c=self.vec('MULTIPLY',-2,c,tint)
        if amount is not None:
            c=self.vec('SCALE',-1,c,amount)
        if isinstance(c,bpy.types.NodeSocket):
            self.set('Base Color',c)

    def factor(self,key,scale,bias=0.):
        x=self.read(key)
        if isinstance(x,bpy.types.NodeSocket):
            x=self.num('MULTIPLY_ADD',-1,x,scale,bias,clip=True)
        else:
            x=max(.0,min(1.,x*scale+bias))
        self.set(key,x)

    def bump(self, height, amplitude):
        n=self.node('Bump',-1)
        n.inputs['Distance'].default_value=abs(amplitude)
        n.inputs['Strength'].default_value=.64
        n.invert=amplitude<0
        self.put(n.inputs['Height'],height)
        if self.ins['Normal'].is_linked:
            self.put(n.inputs['Normal'],self.read('Normal'))
        self.set('Normal',n.outputs['Normal'])

    def tool_marks(self, point, scale):
        return shared._detail_map(self.mat,'SF_Finishing','acg_metal007','rough.jpg',
                                  point,scale,(self.x-1465,self.origin-348))


def _ferrule(f):
    """Tool-side marks end at the bearing tracks. Film stays off the seal."""
    m=f.num
    alloy='rolled' in f.name
    nickel='nickel' in f.name or 'spanner' in f.name
    # Angular UV, with an integer number of turns and a metric axial scale.
    p=f.coord(-13)
    split=f.node('SeparateXYZ',-12)
    f.put(split.inputs[0],p)
    x,y,z=split.outputs
    angle=m('ARCTAN2',-11,y,x)
    uv=f.xyz(-9,m('MULTIPLY_ADD',-10,angle,1/math.tau,.325),
             m('MULTIPLY_ADD',-10,z,.326 if alloy else .307,.06))
    mark=f.tool_marks(uv,.125 if alloy else 1/7)
    # The dark portion of the measured map is the burnished field.
    # Restrict its long bright scores to places where tools actually went.
    scratch=f.vary(-5,mark,.146,.396,0.,1.)
    # Share the existing low-frequency cutting field if present. The
    # photographed hairlines only change polish on these broad faces.
    wipe=next((n.outputs['Fac'] for n in f.tree.nodes if n.type=='TEX_NOISE'
               and not n.inputs['Scale'].is_linked and 11.<n.inputs['Scale'].default_value<16.
               and n.inputs['Vector'].is_linked
               and n.inputs['Vector'].links[0].from_node.type=='TEX_COORD'),None)
    if wipe is None:
        wipe=f.noise(-8,p,14.,2.5,'Passes of a wiping cloth')
    soft=f.vary(-6,wipe,.327,.676,.13,.98)
    if alloy:
        # Fold the circumference into quarters. The four square reinforcements
        # lie on this pitch. Keep the wipe against the actual rounded seat.
        arc=m('SINE',-9,m('MULTIPLY_ADD',-10,angle,2.,-math.pi/3))
        u=m('ABSOLUTE',-8,arc)
        v=m('ABSOLUTE',-9,m('ADD',-10,z,.144))
        a=m('MULTIPLY_ADD',-7,u,.244,-.047,clip=True)
        b=m('SUBTRACT',-7,v,.034,clip=True)
        d=m('SQRT',-5,m('ADD',-6,m('MULTIPLY',-7,a,a),m('MULTIPLY',-7,b,b)))
        contact=f.vary(-4,d,.011,.019,1.,0.)
        work=f.vary(-4,d,.014,.069,1.,0.)
        rub=m('MULTIPLY_ADD',-3,soft,work,.15)
        f.factor('Metallic',1.,.071)
        f.factor('Anisotropic',1.,.22)
        base=m('MULTIPLY_ADD',-4,mark,-.211,1.023)
        worn=m('MULTIPLY_ADD',-3,contact,-.072,base)
        tone=m('MULTIPLY_ADD',-2,scratch,-.045,worn)
        f.tint((1.01,1.002,1.004),tone)
        r=m('MULTIPLY_ADD',-2,rub,-.084,f.read('Roughness'))
        f.set('Roughness',m('MULTIPLY_ADD',-1,scratch,.086,r,clip=True))
    else:
        f.factor('Metallic',1.,.015 if nickel else .038)
        f.factor('Anisotropic',1.,.078 if nickel else .156)
        broken=m('MULTIPLY',-4,soft,scratch)
        amount=m('MULTIPLY_ADD',-3,mark,-.143,1.013)
        f.tint(amount=m('MULTIPLY_ADD',-2,broken,-.046,amount))
        rough=m('MULTIPLY_ADD',-3,wipe,.084 if nickel else .127,-.038 if nickel else -.075)
        r=m('ADD',-2,rough,f.read('Roughness'))
        f.set('Roughness',m('MULTIPLY_ADD',-1,broken,.086,r,clip=True))


def _hardware(f):
    # Tool contact at the periphery of the two spot faces.
    if 'hard coat' in f.name:
        point=f.coord(-12)
        s=f.node('SeparateXYZ',-11)
        f.put(s.inputs[0],point)
        x,y,z=s.outputs
        m=f.num
        dx=m('SUBTRACT',-9,m('ABSOLUTE',-10,x),.031)
        dy=m('ADD',-9,y,.003)
        d=m('SQRT',-6,m('ADD',-7,m('MULTIPLY',-8,dx,dx),m('MULTIPLY',-8,dy,dy)))
        land=f.vary(-5,d,.017,.0207,1.,0.)
        mark=f.tool_marks(point,.189)
        f.bump(mark,-.000057)
        scratch=f.vary(-4,mark,.139,.463,0.,.24)
        shade=m('MULTIPLY_ADD',-3,land,-.26,1.)
        f.tint(amount=m('ADD',-2,scratch,shade))
        f.set('Roughness',m('MULTIPLY_ADD',-2,scratch,-.441,f.read('Roughness'),clip=True))
    else:
        # This is a freshly assembled joint. Just enough difference between
        # the plating and the edge exposed by the wrench to hold a highlight.
        r=f.node('ObjectInfo',-3).outputs['Random']
        f.factor('Metallic',1,.042)
        dr=f.num('MULTIPLY_ADD',-2,r,.064,-.060)
        f.set('Roughness',f.num('ADD',-1,f.read('Roughness'),dr,clip=True))
        f.tint(amount=f.num('MULTIPLY_ADD',-2,r,.14,.903))


def _witness(f):
    # Slight undulations across the narrow copper witness strip.
    p=f.coord(-6)
    wav=f.noise(-5,p,88.,2.,'Compression')
    f.bump(wav,.00038)
    f.tint((1.04,.885,.922),f.vary(-3,wav,.25,.75,.897,1.08))
    f.factor('Metallic',1,.031)
    f.factor('Roughness',.832)


def _mirror(f):
    # Preserve the applied roll attributes and let the changing lunar
    # horizon separate the two values of silver. Vary the polish from
    # strip to strip and across the long run of each adhesive-backed film.
    uv=next(n for n in f.tree.nodes if n.type=='UVMAP')
    roll=uv.outputs[0]
    course=next((n for n in f.tree.nodes if n.type=='BUMP' and
                n.inputs['Height'].is_linked and n.inputs['Height'].links[0].from_node.type=='TEX_NOISE'
                and n.inputs['Normal'].is_linked and not n.inputs['Distance'].is_linked),None)
    if course:
        field=course.inputs['Height'].links[0].from_socket
    else:
        axis=f.vec('MULTIPLY',-5,roll,(1.,3.2,1.))
        field=f.noise(-4,axis,5.7,2.,'Longitudinal tension')
    loose=f.vary(-3,field,.32,.71,.884,1.08)
    lap='lap' in f.name
    f.factor('Metallic',1.,.024 if lap else .019)
    f.factor('Anisotropic',1.,.12)
    f.tint((.977,1.007,1.021),loose)
    polish=f.vary(-3,field,.29,.68,.645,1.01)
    f.set('Roughness',f.num('MULTIPLY',-1,polish,f.read('Roughness'),clip=True))
    # A shallow transverse ripple. No change to the actual profile.
    if course:
        course.inputs['Distance'].default_value*=1.53 if not lap else 1.16
    else:
        f.bump(field,.00113 if not lap else .00083)



def _film(f):
    """Back-metallised insulation. Extra path through the amber outer layer
    at oblique incidence, broken by the reflection off the clear front."""
    red,green,blue=f.mat.diffuse_color[:3]
    hot=green<.36*red
    under=f.part=='KEEL'
    # The glancing reflection follows the real folds and seams, even when
    # a new builder has changed the UVs or creasing of one blanket.
    if hot:
        layer=f.node('LayerWeight',-5,'Inclined folds')
        layer.inputs['Blend'].default_value=.37
        if f.ins['Normal'].is_linked:
            f.put(layer.inputs['Normal'],f.read('Normal'))
        edge=layer.outputs['Facing']
        vary=f.vec('SCALE',-4,(-.475,-.51,-.442),edge)
        strength=f.vec('ADD',-3,(.91,.74,.84) if under else (.951,.82,.936),vary)
        if under:
            # A pressure fold shows more of the bright backing and
            # reflects a narrower image than the rest of the field.
            height=next(n.outputs[0] for n in f.tree.nodes if n.type=='TEX_IMAGE' and n.image and 'foil' in n.image.name.lower())
            fold=f.vary(-5,height,.23,.77,.72,1.18)
            f.tint(strength,fold)
            dr=f.vary(-4,height,.23,.77,.028,-.054)
            f.set('Roughness',f.num('ADD',-2,dr,f.read('Roughness'),clip=True))
        else:
            f.tint(strength)
    else:
        f.tint((1.004,.98,.942))
    if f.ins['Coat Weight'].default_value<.05 and not f.ins['Coat Weight'].is_linked:
        f.set('Coat Weight',.33 if under else (.52 if hot else .214))
        f.set('Coat Roughness',.104 if hot else .126)
        f.set('Coat IOR',1.61)
        f.set('Coat Tint',(1.,.895,.817,1.))
        if f.ins['Normal'].is_linked:
            f.set('Coat Normal',f.read('Normal'))
    if hot:
        f.factor('Metallic',1.,.048 if under else .024)
    f.factor('Roughness',.81 if under else .89,.005)


def _nickel(f):
    # Different from the warmer matte aluminium of the faces. A broader
    # image of the Moon across work-hardened areas around the gimbal.
    under=f.part=='KEEL'
    gathered='boot' in f.name
    if under:
        f.tint((1.195,1.196,1.17) if not gathered else (1.22,1.20,1.15))
        f.factor('Roughness',.92,.041 if not gathered else .009)
        f.factor('Metallic',1.,.04 if not gathered else .012)
    else:
        f.tint((1.034,1.022,1.00))
        f.factor('Roughness',.91,.012)
    # Slight change of finish at the joints between pieces from the roll.
    r=f.node('ObjectInfo',-4,'Cut from another roll').outputs['Random']
    f.set('Roughness',f.num('ADD',-1,f.read('Roughness'),
        f.num('MULTIPLY_ADD',-3,r,.062,-.031),clip=True))


def _shield(f):
    # Broad spring in the thin bolted-on sheets. It modulates the sheen
    # more than the diffuse colour. Keep the black masks and red edges.
    brow=('blank' in f.name or 'bright 2024' in f.name)
    p=f.coord(-7)
    axis=f.vec('MULTIPLY',-6,p,(1.,1.21,1.62))
    tint=f.noise(-5,axis,3.67,1.53,'Rolled stock')
    signal=f.vary(-4,tint,.236,.771,.896,1.082)
    f.tint((1.,.991,.974),signal)
    dr=f.vary(-3,tint,.23,.74,.061,-.074)
    f.set('Roughness',f.num('ADD',-1,f.read('Roughness'),dr,clip=True))
    if not f.ins['Normal'].is_linked:
        f.bump(tint,.00155 if brow else .00163)
    f.factor('Metallic',1.,.097 if brow else .093)


def _window(f):
    # Keep the deposited violet layer, with a slightly colder dark
    # inner pane and a polished outer surface. No frosted highlights.
    if 'violet' in f.name:
        f.tint((1.183,1.047,1.00))
        f.factor('Metallic',1.,-.047)
        f.factor('Roughness',.845)
        f.set('Coat Roughness',.032)
    elif 'pressure' in f.name:
        f.tint((.99,1.,1.06))
    else:
        f.factor('Roughness',.858)
        f.tint((.89,.98,1.0))


def _skirt(f):
    # Circumferential toning on the spun bell. Retain the builder's
    # weld masks. No firing or subsequent staining has happened here.
    inside='lining' in f.name
    drawn=f.vec('MULTIPLY',-6,f.coord(-7),(3.28,3.28,26.3))
    sheen=f.noise(-5,drawn,1.,2.8,'Spun bands')
    f.tint((1.062,1.,.97),f.vary(-4,sheen,.26,.76,.86,1.12))
    d=f.vary(-3,sheen,.28,.72,-.067,.074)
    f.set('Roughness',f.num('ADD',-1,f.read('Roughness'),d,clip=True))
    if inside:
        f.factor('Metallic',1.,.078)


def _drum(f):
    # Lightly etched Alclad between the two banks of white radiators.
    # Shift the different formed skins a little relative to one another.
    r=f.node('ObjectInfo',-4,'Adjacent lots').outputs['Random']
    gain=f.num('MULTIPLY_ADD',-2,r,.163,.904)
    f.tint((1.025,1.0,.962),gain)
    if 'alclad' in f.name:
        f.factor('Metallic',1.,.045)
    else:
        f.factor('Roughness',1.05,.017)


def _soil(f):
    # Regolith already carries real albedo, topography, basins and fans.
    # On the youngest smaller excavations some bright fines survive. Keep
    # large dark bowls at their original strength so the eye stays on CM.
    for n in f.tree.nodes:
        if n.type!='GROUP' or not n.outputs.get('Deposit'):
            continue
        fines=n.inputs.get('Fines')
        if fines is None or fines.is_linked:
            continue
        if .29<fines.default_value<.85:
            fines.default_value=min(.88,1.34*fines.default_value)
    f.tint((1.075,1.098,1.119))


def _matte(f):
    # Low-gloss black coating on shields. Subtle value changes register
    # even at the angles where none of the sun is in the specular lobe.
    n=f.noise(-5,f.coord(-6),6.52,2.21,'Passes of the spray gun')
    r=f.node('ObjectInfo',-5,'Paint batch').outputs['Random']
    offset=f.num('MULTIPLY_ADD',-4,r,.13,.635)
    gain=f.num('MULTIPLY_ADD',-3,n,.397,offset)
    f.tint((1.012,.989,.943),gain)
    delta=f.vary(-4,n,.27,.75,-.058,.044)
    f.set('Roughness',f.num('ADD',-1,f.read('Roughness'),delta,clip=True))
    if f.part=='FACE':
        f.factor('Specular IOR Level',.81)


def _seating(f):
    # Thin russet annulus between two bright faces. Compression on the
    # seal and the blue-black film in the rebate break the even return.
    point=f.coord(-7)
    p=f.vec('MULTIPLY',-6,point,(1.,1.,5.))
    pressure=f.noise(-5,p,27.,2.5,'Compression')
    compound='seating' in f.name
    if 'flange' in f.name:
        # Recessed warm metal between the two compressed seals.
        # Long burnished sectors, tinted by the darker bonding oxide.
        sweep=f.noise(-5,point,4.71,1.6,'Changes in lapping pressure')
        wear=f.vary(-4,sweep,.34,.65,.55,1.13)
        gain=f.num('MULTIPLY',-3,wear,f.vary(-4,pressure,.25,.77,.81,1.09))
        f.tint((1.,.93,.895),gain)
        f.factor('Metallic',1.,.284)
        f.factor('Roughness',.73)
        t=f.node('Tangent',-2)
        t.direction_type='RADIAL'
        t.axis='Z'
        f.set('Tangent',t.outputs[0])
        f.factor('Anisotropic',1.,.41)
    elif compound:
        f.tint((.81,.582,.61),f.vary(-4,pressure,.231,.76,.65,1.174))
        f.factor('Metallic',1.,.176)
    else:
        f.tint(amount=f.vary(-4,pressure,.23,.76,.77,1.096))
    dr=f.vary(-3,pressure,.29,.72,-.084,.096)
    f.set('Roughness',f.num('ADD',-1,f.read('Roughness'),dr,clip=True))


def _dish(f):
    # A thin layer of enamel over the spun reflector, slightly heavier
    # at the rolled edge of the 610 mm dish.
    p=f.coord(-8)
    radial=f.vec('MULTIPLY',-7,p,(1.,1.,0.))
    radius=f.node('VectorMath',-6)
    radius.operation='LENGTH'
    f.put(radius.inputs[0],radial)
    skirt=f.vary(-5,radius.outputs['Value'],.265,.305,1.,.83)
    spray=f.noise(-6,p,10.2,1.95,'Thickness of enamel')
    finish=f.vary(-4,spray,.32,.69,.836,1.05)
    f.tint((1.,.983,.968),f.num('MULTIPLY',-3,skirt,finish))
    f.factor('Metallic',1.,.064)
    f.factor('Roughness',.86)


def _kind(name,part,bs,mat):
    if part in {'SHELL','FACE','JETS'} and re.search('thermal black|window paint|black heat shield|pyromark',name):
        return 'Flat black coatings'
    if part=='SEAL' and re.search('seating compound|dry film lubricant|tool relief|flange liner',name):
        return 'Gaskets and grooves'
    if part=='ROOF' and re.search('radar face|radome|rendezvous reflector',name):
        return 'Radar enamel'
    if part=='MOON' and any(n.type=='GROUP' and n.inputs.get('Fines')
                            and n.outputs.get('Deposit') for n in mat.node_tree.nodes):
        return 'Lunar fines'
    if part in {'WRAP','LEGS','FEET','KEEL','ROOF','JETS','SHELL','FACE'} and bs.inputs['Metallic'].default_value>.64:
        foil=any(n.type=='TEX_IMAGE' and n.image and 'foil' in n.image.name.lower()
                 for n in mat.node_tree.nodes)
        if foil and not re.search('probe|adhesive|inconel|inboard|lining|hood|collar',name):
            r,g,b=mat.diffuse_color[:3]
            if r>b*2.1 and g>b and r>.25:
                return 'Amber insulation'
            if max(r,g,b)-min(r,g,b)<.20 and r>.22:
                return 'Nickel and silver insulation'
    if part in {'SHELL','FACE'} and re.search('5056|hood facing|bright 2024|2024 .*blank|canopy facing|rolled shoulder|anodiz.*sheet|satin lower sheet',name):
        return 'Anodised panels'
    if part in {'FACE','CONE'} and re.search('coated pane|pressure pane|pressure glass|violet cut',name):
        return 'Glazing'
    if part=='KEEL' and (re.search('diffusion coat|spun extension|bell lining',name)
            or any(n.type=='TANGENT' and 'mandrel' in n.uv_map.lower() for n in mat.node_tree.nodes)):
        return 'Spun nozzle'
    if part=='SERVICE' and re.search('alclad|silicate|radiant face|ceramic bands|radiator|stamped skin',name):
        return 'Drum and radiator'

    if part=='SEAL':
        if re.search('rolled 20|turned nickel|steel housing|spanner shoulder',name):
            return 'Turned rings'
        if re.search('plated heads|bolt coining|hardened seat|hard coat lug|wrench rub|polished cap',name):
            return 'Spot faces and fasteners'
        if re.search('copper witness|interface overlap',name):
            return 'Copper witness'
    if part=='CONE' and any(n.type=='UVMAP' for n in mat.node_tree.nodes) and (
            re.search('alumini[sz]ed tape|tape lap',name) or
            any(n.type=='ATTRIBUTE' and 'tension' in n.attribute_name.lower() for n in mat.node_tree.nodes)):
        return 'Silver tape'


_HANDLERS={
    'Radar enamel':_dish,
    'Flat black coatings':_matte,
    'Gaskets and grooves':_seating,
    'Lunar fines':_soil,
    'Amber insulation':_film,
    'Nickel and silver insulation':_nickel,
    'Anodised panels':_shield,
    'Glazing':_window,
    'Spun nozzle':_skirt,
    'Drum and radiator':_drum,
    'Turned rings':_ferrule,
    'Spot faces and fasteners':_hardware,
    'Copper witness':_witness,
    'Silver tape':_mirror,
}

_MODULES=set('SEAL CONE SERVICE STERN SHELL FACE ROOF JETS WRAP KEEL LEGS FEET LIFE MOON'.split())


def _module(mat,objects):
    """Resolve renamed finishes by their users only when unambiguous."""
    part=mat.name.partition('_')[0].upper()
    if part in _MODULES:
        return part
    owners={o.name.partition('_')[0].upper() for o in objects}
    if len(owners)==1 and owners.issubset(_MODULES):
        return owners.pop()
    return part


def _protected(mat,part):
    tree=mat.node_tree
    if part=='LIFE' or mat.animation_data or (tree and tree.animation_data):
        return True
    if re.search('_emit_|flag[._ ]|placard|legend|inscription|target|probe',mat.name.lower()):
        return True
    if not tree:
        return False
    for node in tree.nodes:
        if node.type=='EMISSION':
            return True
        if node.type=='BSDF_PRINCIPLED':
            power=node.inputs['Emission Strength']
            color=node.inputs['Emission Color']
            if power.is_linked or (power.default_value>0 and
                    (color.is_linked or max(color.default_value[:3])>0)):
                return True
    return False


def apply():
    """Improve the materials of the set that is in the scene."""
    owners=defaultdict(set)
    for ob in bpy.context.scene.objects:
        if ob.type in {'LIGHT','CAMERA'}:
            continue
        for slot in ob.material_slots:
            if slot.material:
                owners[slot.material].add(ob)
    seen=defaultdict(set)
    untouched=defaultdict(list)
    held=0
    for mat, objects in owners.items():
        try:
            name=mat.name.lower()
            part=_module(mat,objects)
            if _protected(mat,part):
                held+=1
                continue
            tree=mat.node_tree
            p=next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if tree else None
            kind=_kind(name,part,p,mat) if p else None
            if not kind:
                untouched[part].append(mat.name)
                continue
            if p.get('SF_applied')==kind:
                seen[kind].update(objects)
                continue
            try:
                _HANDLERS[kind](_Finish(mat,p,part,kind))
                p['SF_applied']=kind
                seen[kind].update(objects)
            except Exception as exc:
                print('SURFACE skipped',mat.name,repr(exc))
        except Exception as exc:
            print('SURFACE unclassified',mat.name,repr(exc))
    for kind in _HANDLERS:
        print('SURFACE',kind,'·',len(seen[kind]),'objects')
    print('SURFACE retained',held,'protected materials')
    for part,names in sorted(untouched.items()):
        print('SURFACE unmatched, unchanged',part,'·',' | '.join(sorted(names)))
