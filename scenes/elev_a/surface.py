"""Salt air, shelter and handling. Changes only shading on installed materials.

Lengths are in metres. Rain is in set space on fixed structure, all marks on
machinery are in part space. Read each input upstream, commit at the end.
"""
import re
from collections import defaultdict
import bpy


class Finish:
    def __init__(self, mat, p, kind):
        self.tree = mat.node_tree
        self.p = p
        self.kind = kind
        self.name = mat.name.lower()
        self.cache = {}
        self.pending = {}
        self.added = []
        self.depth = {}
        self.left = p.location.x
        self.bottom = min([n.location.y - max(400,n.height) for n in self.tree.nodes] + [-400])
    def src(self, key):
        if key in self.pending:
            return self.pending[key]
        s = self.p.inputs[key]
        if s.is_linked:
            return s.links[0].from_socket
        return s.default_value if s.type == 'VALUE' else tuple(s.default_value)
    def put(self, s, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.tree.links.new(v,s)
        else:
            s.default_value = v
    def node(self, typ, inputs=(), **kwargs):
        n = self.tree.nodes.new("ShaderNode"+typ)
        self.added.append(n)
        n.label = 'Dock • '+self.kind
        for k,v in kwargs.items():
            setattr(n,k,v)
        for i,v in enumerate(inputs):
            self.put(n.inputs[i],v)
        return n
    def commit(self):
        if not self.pending:
            return
        # Stack new nodes by topological depth below the original graph.
        for n in self.added:
            self.depth[n] = 1+max([self.depth.get(l.from_node,0)
                         for s in n.inputs for l in s.links]+[0])
        high=max(self.depth.values(),default=0)
        heights=defaultdict(int)
        for n,d in self.depth.items():
            n.location=(self.left-232*(high+1-d),self.bottom-heights[d])
            heights[d]+=610 if n.type in ('TEX_NOISE','TEX_IMAGE','NEW_GEOMETRY') else 342
        for key,v in self.pending.items():
            self.put(self.p.inputs[key],v)
    def get(self, typ, output):
        if typ not in self.cache:
            self.cache[typ]=self.node(typ)
        return self.cache[typ].outputs[output]
    def geom(self, key='Position'):
        return self.get('NewGeometry',key)
    def local(self):
        return self.get('TexCoord','Object')
    def xyz(self, vec=None):
        return self.node('SeparateXYZ',(vec if vec is not None else self.geom(),)).outputs
    def math(self, op,*args,clip=False):
        return self.node('Math',args,operation=op,use_clamp=clip).outputs[0]
    def mul(self,a,b):
        return self.math('MULTIPLY',a,b)
    def add(self,a,b):
        return self.math('ADD',a,b)
    def remap(self,a,scale,bias,clip=False):
        return self.math('MULTIPLY_ADD',a,scale,bias,clip=clip)
    def ramp(self,x,a,b):
        return self.remap(x,1/(b-a),-a/(b-a),True)
    def vec(self,x,k,offset=(0.,0.,0.)):
        return self.node('VectorMath',(x,k,offset),operation='MULTIPLY_ADD').outputs[0]
    def noise(self,scale,detail=2.,pos=None):
        v=pos if pos is not None else self.local()
        if isinstance(scale,tuple):
            v=self.vec(v,scale)
            scale=1.
        n=self.node('TexNoise',(v,))
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.59
        return n.outputs['Fac']
    def mix(self,f,a,b,mode='MIX'):
        return self.node('MixRGB',(f,a,b),blend_type=mode).outputs[0]
    def colour(self,f,col,mode='MULTIPLY'):
        self.pending['Base Color']=self.mix(f,self.src('Base Color'),col,mode)
    def dr(self,delta,minimum=.105):
        self.pending['Roughness']=self.math('MAXIMUM',minimum,self.add(self.src('Roughness'),delta))
    def gloss(self,amount,rough):
        if not self.p.inputs['Coat Weight'].is_linked and self.src('Coat Weight')==0:
            self.pending['Coat Weight']=amount
            self.pending['Coat Roughness']=rough
    def bump(self,fac,height,strength):
        b=self.node('Bump')
        b.inputs['Distance'].default_value=height
        b.inputs['Strength'].default_value=strength
        self.put(b.inputs['Height'],fac)
        if self.p.inputs['Normal'].is_linked:
            self.put(b.inputs['Normal'],self.src('Normal'))
        self.pending['Normal']=b.outputs[0]
    def plate(self,amount=.18):
        # Fabricated pieces of different age inside the same batched mesh.
        f=self.geom('Random Per Island')
        t=self.remap(f,2*amount,1.-amount)
        self.colour(1.,t)
        self.dr(self.remap(f,-.65*amount,.3*amount))
    def opacity(self,asset,size,offset):
        import assets
        im=assets.image(assets.path(asset,'opacity'),'Non-Color')
        v=self.vec(self.local(),(1./size,)*3,offset)
        return self.node('TexImage',(v,),image=im,projection='BOX',projection_blend=.09).outputs[0]


def metal(g):
    # Shallow drawn lines along the stock, polished through on the high spots.
    # Keep original large-scale staining on the forgings.
    g.plate(.119)
    fresh=bool(re.search('chrome|nickel|turned|lapped|repair|polish|burnish|passivat',g.name))
    grain=g.noise((25.,34.,145.) if fresh else (21.,24.,86.),1.6)
    # Narrow unmachined return pipes should carry an unbroken reflected line.
    if 'copper' in g.name:
        g.dr(g.remap(grain,.128,-.056),.187)
        g.colour(g.ramp(grain,.56,.765),(.896,.847,.782,1))
        return
    g.dr(g.remap(grain,.285,-.138),.136)
    g.colour(g.ramp(grain,.56,.765),(.81,.78,.742,1))
    if not g.p.inputs['Anisotropic'].is_linked and g.src('Anisotropic')<.05:
        g.pending['Anisotropic']=.246 if fresh else .105
    if not g.p.inputs['Normal'].is_linked:
        g.bump(grain,.00019,.30)


def seat(g):
    # Short-range grease in re-entrant seats. Restricted to small castings.
    a=g.node('AmbientOcclusion',samples=1)
    a.inputs['Distance'].default_value=.066
    dirt=g.remap(a.outputs['AO'],-.73,.73,True)
    g.colour(dirt,(.195,.118,.073,1))
    g.dr(g.remap(dirt,.206,-.04))
    g.plate(.115)


def jaw(g):
    seat(g)
    # The original score marks remain on top of the aged enamel.
    n=g.noise((9.,16.,6.),2.6)
    wear=g.mul(g.ramp(n,.455,.65),g.opacity('acg_paintedmetal004',.85,(.352,.12,.115)))
    g.colour(g.mul(wear,.78),(.120,.102,.076,1),'MIX')
    g.dr(g.remap(n,.37,-.189))
    g.gloss(g.remap(n,-.46,.46),.206)


def leaves(g):
    # Small differences between ceramic slabs, the one fresh leaf stays clean.
    g.plate(.10)
    n=g.noise((5.,13.,2.2))
    g.colour(g.ramp(n,.52,.83),(.825,.79,.724,1))
    g.dr(g.remap(n,.57,-.264))


def livery(g):
    # The CAR painter supplies a continuous map of the cut transfer edges.
    # Use its actual ridges for the lip of paint at the mask.
    edge=None
    for n in g.tree.nodes:
        if n.type=='SEPARATE_COLOR' and n.inputs[0].is_linked:
            tex=n.inputs[0].links[0].from_node
            if tex.type=='TEX_IMAGE' and tex.image and 'pressed' in tex.image.name.lower():
                edge=n.outputs[1]
                break
    if edge is not None:
        g.bump(edge,.0016,.66)
    # Matte indexing ink, rubbed pigment, longer highlights on the sash.
    ink='ink' in g.name
    red='red' in g.name
    if ink:
        g.colour(1.,(.78,.80,.84,1))
        g.pending['Specular IOR Level']=.34
    elif red:
        g.colour(1.,(1.025,.855,.812,1))
    else:
        g.colour(1.,(1.043,1.044,1.035,1))
    if not ink:
        v=g.noise((1.94,1.,.706),2.5)
        g.gloss(g.remap(v,.424,.065 if red else -.018,True),g.remap(v,-.28,.393))


def pier(g):
    # Windblown spray, cleaning water and traffic splash stay below the knee.
    z=g.xyz()[2]
    mist=g.noise((7.,7.,4.),2.5)
    dirt=g.ramp(g.add(z,g.mul(mist,1.37)),7.55,6.63)
    g.colour(dirt,(.31,.26,.21,1))
    g.dr(g.mul(dirt,.17))
    g.plate(.145)
    if 'web' in g.name or 'ironwork' in g.name or 'clad' in g.name:
        mask=g.opacity('acg_paintedmetal004',1.47,(.167,.619,.228))
        wear=g.mul(mask,g.ramp(mist,.39,.63))
        g.colour(g.mul(wear,.49),(.29,.245,.185,1),'MIX')
        g.dr(g.remap(wear,-.145,-.025))


def flap(g):
    g.plate(.162)
    z=g.xyz()[2]
    gap=g.math('MINIMUM',*(g.math('ABSOLUTE',g.add(z,-h)) for h in (10.311,9.842)))
    lip=g.ramp(gap,.022,.006)
    wipe=g.noise((14.,12.,38.),2.)
    contact=g.mul(g.ramp(wipe,.43,.76),lip)
    g.colour(g.mul(contact,.26),(.155,.129,.091,1),'MIX')
    g.dr(g.add(g.remap(wipe,.18,-.080),g.mul(contact,-.148)))
    g.gloss(.058,.33)


def crown(g):
    # Wind-driven rain sheeting down, protected strips below the two heavy
    # splice collars. Local drainage along the exposed length of the chord.
    x,y,z=g.xyz()
    west=g.math('LESS_THAN',x,0.)
    zc=g.remap(west,-.45,191.1)
    run=g.math('SUBTRACT',zc,z)
    under=g.math('MAXIMUM',*(g.mul(g.ramp(h,.08,.34),g.ramp(h,2.65,.3))
                  for h in (run,g.math('SUBTRACT',197.55,z))))
    span=g.noise((.82,.67,.236),2.1,g.geom())
    streak=g.noise((11.5,10.7,.56),2.3,g.geom())
    film=g.ramp(g.add(streak,g.mul(span,.92)),.87,1.139)
    lee=g.mul(under,g.ramp(streak,.326,.636))
    g.colour(lee,(.518,.384,.27,1))
    g.colour(film,(.817,.843,.876,1))
    g.dr(g.remap(film,-.127,.022))
    g.gloss(g.mul(film,.38),.163)


def weather(g):
    g.plate(.119)
    # Rain collects on the upper quadrants and open flanges.
    up=g.ramp(g.xyz(g.geom('True Normal'))[2],-.22,.69)
    patch=g.noise((2.9,2.9,.78),2.3)
    damp=g.mul(g.ramp(patch,.387,.613),g.remap(up,.62,.38))
    g.colour(damp,(.605,.643,.682,1))
    g.dr(g.remap(damp,-.183,-.007))
    g.gloss(g.mul(damp,.37),.158)


def shelter(g):
    # Tall, slightly different replacement sheets. Coherent across ribs.
    x,y,z=g.xyz()
    across=g.add(x,y)
    panel=g.math('FLOOR',g.mul(across,.625))
    batch=g.math('FRACT',g.mul(g.math('SINE',panel),57.81))
    n=g.noise((4.1,4.1,.32),2.4,g.geom())
    g.colour(1.,g.remap(batch,.46,.764))
    g.colour(g.mul(g.ramp(z,12.,6.),g.ramp(n,.29,.634)),(.46,.415,.366,1))
    g.dr(g.add(g.remap(batch,.21,-.128),g.remap(n,.42,-.21)))


def apron(g):
    z=g.xyz()[2]
    runs=g.noise((8.5,8.5,1.56),3.,g.geom())
    dirt=g.ramp(g.add(z,g.mul(runs,.79)),7.053,6.374)
    g.colour(dirt,(.40,.316,.227,1))
    g.dr(g.remap(dirt,.196,-.021))
    g.gloss(.175,.284)


def wavewall(g):
    # Darken separate wet bays, leaving the old mineral line visible.
    pos=g.geom()
    z=g.xyz()[2]
    sea=g.noise((.071,.073,.182),2.6,pos)
    wash=g.noise((.76,.76,.188),2.8,pos)
    top=g.add(g.mul(sea,10.7),g.mul(wash,4.2))
    lip=g.math('SUBTRACT',top,z)
    wet=g.mul(g.ramp(lip,.98,4.93),g.ramp(z,1.36,2.26))
    g.colour(wet,(.473,.511,.537,1))
    g.dr(g.mul(wet,-.255))


def horizontal(g):
    # Raking light breaks on patches in the water film.
    n=g.noise((.16,.267,.59),2.3,g.geom())
    exposed=g.ramp(g.xyz(g.geom('True Normal'))[2],.7,.97)
    riv=g.mul(g.ramp(n,.465,.664),exposed)
    g.colour(riv,(.495,.554,.568,1))
    g.dr(g.mul(riv,-.123),.087)



def floor(g):
    import base
    p=g.geom()
    x,y,z=g.xyz(p)
    def rect(cx,cy,w,d):
        dx=g.add(g.math('ABSOLUTE',g.add(x,-cx)),-w)
        dy=g.add(g.math('ABSOLUTE',g.add(y,-cy)),-d)
        return g.math('MAXIMUM',dx,dy)
    # Follow the actual curb and shims. Capillary edge against the steel,
    # then a narrow, ragged band protected from the travelling wash.
    def closest(a,b):
        return g.math('MINIMUM',a,b)
    dx,dy=base.THROAT
    dist=rect(0.,0.,dx/2+.15,dy/2+.3)
    for a,b,_ in base.CRADLE_FEET:
        dist=closest(dist,rect(a,b,.805,.855))
    a,b,_=base.DESK_FRONT
    w,d,_=base.DESK_SIZE
    dist=closest(dist,rect(a,b+d/2,w/2,d/2))
    texture=g.noise((4.,4.3,1.),3.2,p)
    edge=g.add(dist,g.remap(texture,.355,-.177))
    dirt=g.ramp(edge,.33,.005)
    g.colour(dirt,(.28,.246,.203,1))
    bright=g.mul(g.ramp(edge,.073,.022),g.ramp(texture,.316,.598))
    g.dr(g.add(g.mul(dirt,.174),g.mul(bright,-.28)),.07)
    # Longer dry swaths blown in behind the portal split up the mirror.
    film=g.noise((.26,.79,.1),2.6,p)
    wet=g.ramp(g.add(film,g.mul(texture,.411)),.714,.886)
    g.dr(g.remap(wet,-.138,.049),.073)
    g.colour(wet,(.72,.82,.86,1))


def datum(g):
    g.colour(1.,(1.22,1.012,.684,1))
    g.dr(g.remap(g.noise((3.,28.,1.)),.41,-.155),.235)
    g.pending['Metallic']=.677


def marine(g):
    """A more polished finish on the exposed topsides and house paint.
    Cured coatings on older eastern tanks retain a little less gloss."""
    grain=g.noise((.59,.64,.167),2.2)
    age=g.get('ObjectInfo','Random')
    wet=g.ramp(g.add(grain,g.mul(age,.223)),.483,.821)
    if 'fleet_' in g.name:
        # As the vessel pitches, the wash line follows the plating.
        high=g.ramp(g.xyz(g.local())[2],.42,3.3)
        fade=g.mul(high,g.remap(grain,.85,.42))
        g.colour(fade,(1.29,1.21,1.146,1))
        g.gloss(g.remap(wet,.25,.059),.17)
    else:
        g.colour(1.,g.remap(age,.335,.837))
        g.colour(wet,(.843,.83,.789,1))
    g.dr(g.remap(wet,-.172,.041),.149)


def ports(g):
    """Subtle differences between panes of the wheelhouse and port cabins."""
    g.plate(.245)
    g.gloss(.36,.105)


def apply():
    """Improve the materials of the set that is in the scene."""
    rules=[
      ('Door lacquer',r'car_(south|front|door) .*(red|ink|ivory)',livery),
      ('Ceramic covers',r'car_(ceramic|fired vein)',leaves),
      ('Roller seats',r'(car|cradle)_(die cast|cast|titanium|graphite|blue\b|blackoxide)',seat),
      ('Load fittings',r'(car|cradle)_(yellow|old(?=\.|$)|marigold)',jaw),
      ('Uprights',r'cradle_(web|ironwork|clad|rib|recoat)',pier),
      ('Office plinth',r'desk_(kick|storm enamel|coaming|shelf)',apron),
      ('Split leaves',r'desk_.*flap',flap),
      ('Working floor',r'hall_(deck|floor|load deck)',floor),
      ('Datum',r'hall_(latitude|brass)',datum),
      ('Sheet cladding',r'hall_(zinc|liner|panel)',shelter),
      ('Crown runoff',r'tower_(shell|chord)',crown),
      ('Exposed steel',r'tower_(joint|steel|wash|graphite|edge|bleach|boot)|gallery_(iron socket|tide blue)',weather),
      ('Splash line',r'ring_(breakwater|wave face|damp bore)',wavewall),
      ('Open decks',r'ring_(wet chequer|wave coping|dished)|port_deck|fleet_deck|pad_deck',horizontal),
      ('Topsides',r'fleet_(oxide|tug|ivory)|port_shell|plant_(plating|bleached|old_clad|cool)',marine),
      ('Cabin panes',r'fleet_(glass|shaded)|port_(window|sea_glass)|plant_(glass|window)',ports),
      ('Turned parts',r'(car|cradle|tower|desk|line|gallery)_(.*(alloy|nickel|chrome|machined|turned|lapped|burnish|passivat|copper|pressed zinc|blued steel|gunmetal)|steel|zinc|cadmium|metal|bronze|bus\b)',metal),
    ]
    users=defaultdict(set)
    for ob in bpy.context.scene.objects:
        if ob.type in ('MESH','CURVE','FONT','SURFACE'):
            for slot in ob.material_slots:
                if slot.material: users[slot.material].add(ob.name)
    rest=set(users)
    for name,pattern,fn in rules:
        hits=set()
        try:
            for m in sorted(rest,key=lambda m:m.name):
                if not re.match(pattern,m.name,re.I) or not m.use_nodes: continue
                if '_emit_' in m.name.lower() or m.node_tree.animation_data: continue
                try:
                    bs=[n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED']
                    if len(bs)!=1 or any(n.label.startswith('Dock • ') for n in m.node_tree.nodes): continue
                    p=bs[0]
                    if p.inputs['Emission Strength'].is_linked or p.inputs['Emission Strength'].default_value>0: continue
                    if p.inputs['Transmission Weight'].is_linked or p.inputs['Transmission Weight'].default_value>0: continue
                    g=Finish(m,p,name)
                    fn(g)
                    g.commit()
                    rest.remove(m)
                    hits.update(users[m])
                except Exception as ex:
                    print('SURF skipped',m.name,repr(ex))
        except Exception as ex:
            print('SURF skipped group',name,repr(ex))
        print('SURF',name,len(hits),'objects')
    print('SURF unrecognised or reserved',', '.join(sorted(m.name for m in rest)))
