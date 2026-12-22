"""FRUIT • Open-air fruit seller at the east end of the lane.
Coordinates in metres, on the lead's street survey. Most meshes group
small parts in local space. Fruit centres and tray bottoms are relative
to the sloped cart bed at DECK.

For S1, check x .775 to 1 and y .39 to .81. The cart bed, fixed axle,
umbrella mast and scale bracket meet in survey space. Move the complete
collection by changing OFFSET, leaving the contacts intact. The hanging
bananas, scale and shopping net have independent pivots.
All materials and generated geometry are local to this module.
"""
import math, random
from math import sin, cos, pi, tau, sqrt
from mathutils import Vector as V, Euler
import bpy, base, craft

# Reseed by section so editing one vignette does not reshuffle the rest.
SEED = 8651
SEEDS = {name: SEED+i for i,name in enumerate((
    'cart', 'hanging', 'returns', 'lettering', 'packing', 'orchard', 'repairs',
    'net', 'wrapper', 'water', 'umbrella', 'counter', 'apron'))}

# Totals for the authored layout. Repeated items are controlled either
# directly here or by the placement and layer tables below.
N_CART, N_WHEELS, N_HANDLES, N_UMBRELLA = 1, 2, 2, 1
N_SCALE, N_TORCH, N_TIES, N_SLATS, N_FASTENERS = 1, 1, 34, 265, 264
RIBS, SPOKES = 16, 36
N_CRATES, N_PLASTIC, N_BASKET = 14, 3, 11
N_BANANA, N_CITRUS, N_POMELO, N_PEAR = 12, 230, 45, 87
N_GREEN, N_LEAF, N_WEIGHT, N_PRICE, N_PARCEL = 10, 344, 7, 8, 20
N_STOOL, N_PAIL, N_SACK, N_CLOTH = 3, 4, 5, 3
P = 'FRUIT_'
APRON, APRON_LIMIT = base.EAST_APRON
# Local positions throughout are in survey coordinates, including the
# paving datum. Translate the entire layout as a unit if the apron moves.
SURVEY_ORIGIN = (5.84, -4.13, .12)
OFFSET = V((APRON[0], APRON[1], base.WALK_Z)) - V(SURVEY_ORIGIN)
G = SURVEY_ORIGIN[2]
SHADE = (7.54,-2.38,2.845)
RADIUS = 1.368
DECK = (7.34,-2.52,.927)
TILT = (.047,-.027,-.057)

# Parasol, scale hook and yellow crate.
DA = tau/RIBS
TURN = -.122
COVERS = ('raw','rust','faded','raw','ox','raw','rust','ecru',
          'rust','raw','faded','raw','rust','ecru','ox','raw')
PATCHES = {2:'sisal', 8:'ecru', 10:'patch', 11:'faded', 13:'raw', 14:'maroon'}

# Fruit kind, base dimensions, layers, centre on deck, pitch and layer rise.
PILES = [('pear',5,7,3,-.861,-.155,.082,.072),
         ('mandarin',8,8,5,-.245,-.114,.088,.060),
         ('pomelo',4,6,3,.505,-.062,.14,.107)]
NET_ROWS = [(3,.048,-.686),(5,.072,-.62),(1,0,-.556)]
HOOK=(7.004,-3.268,2.184)
LEMON=(6.962,-3.647,G)
LEMON_ANGLE=.189

# Wooden crates use x, y, level from floor and rotation.
CRATES=[
    (6.778,-2.69,0,.049),(6.832,-2.68,1,-.086),
    (8.127,-2.674,0,-.19),(8.255,-3.346,0,.11),(8.234,-3.348,1,.041),
    (8.81,-1.58,0,.16),(8.78,-1.56,1,.135),(8.80,-1.56,2,-.071),
    (9.54,-1.434,0,-.13),(9.559,-1.419,1,.081),
    (10.221,-2.51,0,.11),(10.19,-2.522,1,.25),(10.183,-2.517,2,.21),
    (10.944,-2.279,0,-.37)
]

# Seats use x, y, seat height, yaw and paint.
STOOLS=[(6.08,-3.218,.387,-.32,'maroon'),(7.412,-1.422,.472,.221,'sea'),(9.43,-2.058,.417,-.38,'wood1')]

# Sacks use x, y, radius, height and yaw.
SACKS=[(6.16,-1.477,.229,.835,.47),(6.665,-1.35,.22,.641,-.16),
       (9.675,-3.375,.19,.526,.58),(10.094,-1.439,.157,.487,.18),(10.54,-1.36,.251,.764,.77)]

ZERO = (0,0,0)
R = random.Random(SEED)
U, pick = R.uniform, R.choice
M, meshes = {}, {}

def material(name, rgb, rough=.55, metal=0, mode=None):
    m = bpy.data.materials.new(P+name)
    M[name] = m
    m.diffuse_color = (*rgb,1)
    s = craft.principled(m)
    s.inputs['Base Color'].default_value=(*rgb,1)
    s.inputs['Roughness'].default_value=rough
    s.inputs['Metallic'].default_value=metal
    if mode:
        nt=m.node_tree
        coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        mapping=nt.nodes.new('ShaderNodeMapping')
        scale={'peel':(47,47,47),'grain':(2.1,21,59),'dirt':(7,7,5),
               'canvas':(5,5,6),'rust':(14,14,10),'reed':(13,13,25)}[mode]
        mapping.inputs['Scale'].default_value=scale
        nt.links.new(coord,mapping.inputs[0])
        noise=craft._noise(nt,1,4,coords=mapping.outputs[0],rough=.64)
        ramp=nt.nodes.new('ShaderNodeValToRGB')
        nt.links.new(noise.outputs[0],ramp.inputs[0])
        a,b=ramp.color_ramp.elements
        a.position,b.position=.32,.65
        a.color=(*(c*.38 for c in rgb),1)
        b.color=(*(min(.92,c*1.3+.015) for c in rgb),1)
        if mode=='peel':
            a.position,b.position=.291,.675
            a.color=(*(c*.77 for c in rgb),1)
            b.color=(*(min(.996,c*1.19+.027) for c in rgb),1)
        if mode=='rust':
            a.color=(.135,.044,.018,1)
            a.position,b.position=.41,.54
        if mode=='grain':
            a.position,b.position=.4,.59
        if mode=='canvas':
            s.inputs['Sheen Weight'].default_value=.084
            a.color=(*(c*.62 for c in rgb),1)
            b.color=(*(min(.9,c*1.12+.025) for c in rgb),1)
            a.position,b.position=.25,.58
            # Shade the cloth with a little diffuse light transmitted from outside.
            out=nt.nodes.get('Material Output')
            mix=nt.nodes.new('ShaderNodeMixShader')
            mix.inputs[0].default_value=.28
            tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
            nt.links.new(ramp.outputs[0],tr.inputs[0])
            nt.links.new(s.outputs[0],mix.inputs[1])
            nt.links.new(tr.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],out.inputs['Surface'])
        nt.links.new(ramp.outputs[0],s.inputs['Base Color'])
        nt.links.new(craft._math(nt,'SUBTRACT',rough+.185,craft._math(nt,'MULTIPLY',noise.outputs[0],.37)),s.inputs['Roughness'])
        if mode in ('grain','canvas','peel','rust'):
            bump=nt.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value=.32
            bump.inputs['Distance'].default_value=.00065 if mode=='peel' else .004
            nt.links.new(noise.outputs[0],bump.inputs['Height'])
            nt.links.new(bump.outputs[0],s.inputs['Normal'])
        if mode=='peel':
            h=nt.nodes.new('ShaderNodeHueSaturation')
            rand=nt.nodes.new('ShaderNodeObjectInfo').outputs['Random']
            nt.links.new(craft._math(nt,'ADD',.471,craft._math(nt,'MULTIPLY',rand,.065)),h.inputs['Hue'])
            nt.links.new(ramp.outputs[0],h.inputs['Color'])
            nt.links.new(h.outputs[0],s.inputs['Base Color'])
        if mode in ('dirt','grain','rust'):
            craft.grime(m,amount=.69,height=.66,streaks=False)
    return m

def palette():
    for i,c in enumerate(((.18,.072,.029),(.27,.133,.056),(.38,.211,.092),(.12,.048,.022),(.49,.315,.162),(.092,.048,.033))):
        material('wood'+str(i),c,.58,0,'grain')
    for key,c in [('sea',(.059,.192,.147)),('flaked',(.125,.295,.24)),('maroon',(.285,.045,.026)),('blue',(.063,.13,.195))]:
        material(key,c,.48,0,'grain')
    for key,c in [('rust',(.45,.078,.033)),('faded',(.55,.139,.062)),('ox',(.235,.032,.018)),('raw',(.74,.607,.392)),('ecru',(.58,.427,.257)),('patch',(.091,.20,.244)),('sisal',(.403,.256,.117)),('rag',(.32,.38,.39))]:
        material(key,c,.72,0,'canvas')
    for key,c in [('iron',(.086,.099,.094)),('old',(.218,.187,.142)),('tin',(.51,.515,.462)),('gold',(.548,.303,.085))]:
        material(key,c,.36,.71,'rust')
    for key,c in [('rubber',(.029,.027,.025)),('lemon',(.89,.615,.027)),('jade',(.034,.303,.154)),('verm',(.599,.056,.019)),('enamel',(.64,.701,.619)),('navy',(.023,.053,.117))]:
        material(key,c,.34,0,'dirt')
    for key,c in [('mandarin',(.94,.212,.015)),('orange',(.98,.335,.012)),('satsuma',(.79,.114,.009)),('lime',(.498,.601,.079)),('pomelo',(.737,.591,.117)),('pear',(.644,.405,.097)),('nashi',(.86,.617,.209)),('plantain',(.333,.536,.048)),('ripe',(.722,.659,.032)),('bruise',(.365,.185,.052))]:
        material(key,c,.355,0,'peel')
    for key,c in [('rope',(.48,.325,.151)),('bamboo',(.538,.346,.142)),('cane',(.317,.173,.068)),('rind',(.174,.197,.039)),('leaf',(.058,.279,.069)),('sprig',(.147,.365,.077)),('stalk',(.412,.581,.164)),('dry',(.369,.248,.049))]:
        material(key,c,.52,0,'reed')
    for key,c in [('ink',(.024,.019,.016)),('redink',(.353,.018,.009)),('paper',(.79,.722,.524)),('kraft',(.593,.415,.231)),('pink',(.783,.245,.149)),('chalk',(.81,.834,.734)),('twine',(.646,.526,.302))]:
        material(key,c,.66)
    for key in ('paper','kraft','pink'):
        craft.vary(M[key],hue=.012,value=.15,rough=.15,scale=21)
    material('type',(.183,.144,.114),.71)
    material('steel',(.53,.557,.545),.22,.87)
    material('brass',(.654,.435,.126),.27,.77)

def put(name, data=None, loc=ZERO, rot=ZERO, parent=None, scale=1):
    o=bpy.data.objects.new(P+name,data)
    col.objects.link(o)
    if parent: o.parent=parent
    o.location=V(loc) if parent else V(loc)+OFFSET
    o.rotation_euler=rot
    o.scale=(scale,)*3 if isinstance(scale,(float,int)) else scale
    return o

class Batch:
    """Mesh builder with material keys. Sections are CCW as seen from above."""
    def __init__(self):
        self.v=[]; self.f=[]; self.idx=[]; self.keys={}; self.smooth=[]
    def face(self,f,k,sm=False):
        self.f.append(f); self.idx.append(self.keys.setdefault(k,len(self.keys)))
        self.smooth.append(sm)
    def strip(self,a,b,n,k,sm=False,closed=True):
        for i in range(n if closed else n-1):
            j=(i+1)%n
            self.face((a+i,a+j,b+j,b+i), k,sm)
    def rings(self,rows,k,sm=True,caps=True):
        n=len(rows[0])
        start=len(self.v)
        for i,row in enumerate(rows):
            a=len(self.v)
            self.v.extend(row)
            if i: self.strip(a-n,a,n,k if isinstance(k,str) else k[i-1],sm)
        if caps:
            self.face(tuple(reversed(range(start,start+n))),k if isinstance(k,str) else k[0])
            self.face(tuple(range(a,a+n)),k if isinstance(k,str) else k[-1])
    def box(self,c,d,k,cut=0,rot=ZERO):
        x,y,z=[i*.5 for i in d]
        t=min(cut,x*.78,y*.78,z*.78)
        if t:
            full=[(-x+t,-y),(x-t,-y),(x,-y+t),(x,y-t),(x-t,y),(-x+t,y),(-x,y-t),(-x,-y+t)]
            inner=[(p-math.copysign(t*.9,p) if abs(p)==x else p,
                    q-math.copysign(t*.9,q) if abs(q)==y else q) for p,q in full]
            layers=[(inner,-z),(full,-z+t),(full,z-t),(inner,z)]
        else:
            full=[(-x,-y),(x,-y),(x,y),(-x,y)]
            layers=[(full,-z),(full,z)]
        m=Euler(rot).to_matrix() if isinstance(rot,tuple) else rot
        self.rings([[V(c)+m@V((p,q,h)) for p,q in ring] for ring,h in layers],k,False)
    def beam(self,a,b,w,h,k,cut=0):
        d=V(b)-V(a)
        self.box(V(a)+d*.5,(d.length,w,h),k,cut,d.to_track_quat('X','Z').to_matrix())
    def lathe(self,c,profile,k,n=16,axis=(0,0,1),caps=True,sm=True):
        m=V(axis).to_track_quat('Z','Y').to_matrix()
        self.rings([[V(c)+m@V((r*cos(tau*i/n),r*sin(tau*i/n),z)) for i in range(n)] for r,z in profile],k,sm,caps)
    def rod(self,a,b,r,k,n=8,r2=None):
        d=V(b)-V(a)
        if d.length<.00001:return
        self.lathe(a,[(r,0),(r2 if r2!=None else r,d.length)],k,n,d)
    def cord(self,pts,r,k,n=5,loop=False):
        p=list(map(V,pts)); rows=[]
        for i,c in enumerate(p):
            d=(p[(i+1)%len(p) if loop else min(i+1,len(p)-1)]-p[i-1 if loop else max(i-1,0)]).normalized()
            if i==0: u=d.orthogonal().normalized()
            v=d.cross(u).normalized(); u=v.cross(d)
            rows.append([c+r*(cos(tau*j/n)*u+sin(tau*j/n)*v) for j in range(n)])
        if loop: rows.append(rows[0])
        self.rings(rows,k,True,False)
    def hoop(self,c,r,t,k,n=24,m=6,axis=(0,0,1)):
        self.lathe(c,[(r+t*cos(tau*i/m),t*sin(tau*i/m)) for i in range(m+1)],k,n,axis,False)
    def mesh(self,name):
        me=bpy.data.meshes.new(P+name)
        me.from_pydata(self.v,[],self.f)
        for k in self.keys: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.idx)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        return me
    def done(self,name,*args,**kw):
        return put(name,self.mesh(name),*args,**kw)

def tied(b,c,r,n=4,axis=(0,0,1),mat='rope'):
    for i in range(n):
        b.hoop(V(c)+V(axis)*((i-(n-1)*.5)*.009),r+U(-.001,.002),.0057,mat,12,4,axis)

# --- The parasol -------------------------------------------------------

def rim(i):
    a=TURN+DA*i
    r=RADIUS+.008*sin(7*a)
    return V((r*cos(a),r*sin(a),-.519-.072*cos(a)+.025*sin(a)+.014*sin(3*a)))

def hollow(i,u,v):
    if i%16 not in (10,12):return 0
    x=.64 if i%16==10 else .43
    return sin(pi*u)**2*math.exp(-((u-x)/.45)**2-((v-.833)/.21)**2)

def canopy(i,u,v):
    q=rim(i).lerp(rim(i+1),u)
    p=q*v
    p.z-=(.071 if i==10 else .062)*hollow(i,u,v)
    p.z+=.107*v*(1-v)-sin(pi*u)*(.038+.007*sin(i*87))*v**1.45
    p.z+=.012*sin(pi*u)*sin(15*u+i+v*3)*v**2+.005*sin(pi*u)*cos(34*u+v*4+i)*v**1.6
    return p

def grid(b,fun,nx,ny,mat,sm=True):
    a=len(b.v)
    for j in range(ny+1):
        for i in range(nx+1):
            b.v.append(fun(i/nx,j/ny))
            if i and j:
                q=a+j*(nx+1)+i
                b.face((q-nx-2,q-nx-1,q,q-1),mat if isinstance(mat,str) else mat(i,j),sm)

def weather_cloth():
    """Rain wicks into the turned hems and gathers in the valleys."""
    for k in ('raw','ecru','faded','rust','ox','patch','sisal','rag'):
        m=M[k]
        s=craft.principled(m)
        nt=m.node_tree
        edge=nt.nodes.new('ShaderNodeAttribute'); edge.attribute_name=P+'runoff'
        p=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        mapping=nt.nodes.new('ShaderNodeMapping')
        warp=nt.nodes.new('ShaderNodeAttribute')
        warp.attribute_name=P+'warp'
        mapping.inputs['Scale'].default_value=(32,5.7,2)
        nt.links.new(warp.outputs['Vector'],mapping.inputs[0])
        f=craft._noise(nt,1,3.5,coords=mapping.outputs[0]).outputs[0]
        wet=craft._math(nt,'MULTIPLY',edge.outputs['Fac'],craft._math(nt,'ADD',.18,craft._math(nt,'MULTIPLY',4.57,craft._math(nt,'SUBTRACT',f,.438))),clamp=True)
        base_color=craft._source(nt,s.inputs['Base Color'])
        stained=craft._mix_color(nt,wet,base_color,(.071,.036,.019))
        nt.links.new(stained,s.inputs['Base Color'])
        transmit=next(n for n in nt.nodes if n.type=='BSDF_TRANSLUCENT')
        nt.links.new(stained,transmit.inputs[0])
        rough=craft._source(nt,s.inputs['Roughness'],'VALUE')
        nt.links.new(craft._math(nt,'SUBTRACT',rough,craft._math(nt,'MULTIPLY',.51,wet),clamp=True),s.inputs['Roughness'])
        # Loose fibres catch the glancing sky as a diffuse highlight.
        fibre=craft._noise(nt,119,2,coords=p).outputs[0]
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.32
        bump.inputs['Distance'].default_value=.0018
        nt.links.new(fibre,bump.inputs['Height'])
        nt.links.new(s.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(bump.outputs[0],s.inputs['Normal'])

def warp_coords(ob,values):
    layer=ob.data.attributes.new(P+'warp',type='FLOAT_VECTOR',domain='POINT')
    layer.data.foreach_set('vector',[f for xyz in values for f in xyz])

def runoff(ob,values):
    layer=ob.data.attributes.new(P+'runoff',type='FLOAT',domain='POINT')
    layer.data.foreach_set('value',values)

def cloth_coords(v):
    x,y,z=v
    t=(math.atan2(y,x)-TURN)/DA
    i=math.floor(t); u=t-i
    r=math.hypot(x,y)/rim(i).lerp(rim(i+1),u).xy.length
    return i,u,r

def billow(ob,pts):
    """Slow breathing of the larger fabric spans between pinned ribs."""
    coords=[cloth_coords(v) for v in pts]
    warp_coords(ob,[(.525*(i+u),r*1.42,0) for i,u,r in coords])
    runoff(ob,[.65*hollow(i,u,r)+.144+.488*r**6+.371*(abs(2*u-1)**8)+.104*cos(12*u+i) for i,u,r in coords])
    ob.shape_key_add(name='Taut')
    ob.data.shape_keys.name=P+'canopy'
    for state in range(2):
        s=ob.shape_key_add(name='Pressure_%d'%state)
        verts=[]
        for v,(i,u,r) in zip(pts,coords):
            a=TURN+DA*(i+u)
            d=(max(0,sin(pi*(r-.12)/.88))*sin(pi*u))**1.15
            h=d*(1-.63*hollow(i,u,r))*(.032+.019*sin(a*3+state*3.08)+.01*cos(18*u-6*r+state*4.26))
            verts.extend((v[0]+h*.274,v[1]-.082*h,v[2]+h))
        s.data.foreach_set('co',verts)
        for f,a,b in [(1,.17,0),(13,0,.06),(23,.58,0),(30,.97,0),(36,0,.84),
                      (45,.27,.11),(54,0,.07),(65,.19,.14),(76,0,.04),(87,0,.65),
                      (94,1,0),(101,.11,.71),(109,0,.16),(118,.12,0)]:
            s.value=[a,b][state]; s.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.animation_data.action.name=P+'air_under_parasol'

def parasol_repairs():
    b=Batch()
    for i in range(RIBS):
        # Hub reinforcement extending over the crown cloth.
        def hub(u,v):
            return canopy(i,u,.229-.188*v)+V((0,0,.025+.004*sin(v*4+2*u)))
        grid(b,hub,6,4,'ox' if i%3 else 'rust')
        b.cord([hub(u/6,0) for u in range(7)],.006,'twine',4)
        # Worn gusset and doubled seams at the horn end.
        p=rim(i)
        a=TURN+DA*i
        d=V((cos(a),sin(a),-.383)).normalized()
        q=V((sin(a),-cos(a),0))
        b.rod(p-.047*d,p+.031*d,.016,'cane',9,.011)
        b.rod(p+.023*d,p+.039*d,.009,'tin')
        if 8<=i<=15:
            for side in (-1,1):
                sec=i-1 if side==-1 else i
                def tip(u,v):
                    uu=.124*u*(1-.97*v)
                    return canopy(sec,1-uu if side<0 else uu,1-.099*v)+V((0,0,.006))
                grid(b,tip,3,4,'sisal' if i%2==0 else 'ox')
            b.rod(p+.016*d-.02*q,p+.016*d+.02*q,.0045,'brass',7)
            for shift in [-.019,-.007,.005]:
                b.hoop(p+d*shift,.016,.0038,'twine',10,4,d)
    b.lathe(ZERO,[(.036,.05),(.031,.061),(.035,.071),(.031,.081)],['tin','old','brass'],14)
    b.hoop((0,0,.11),.021,.005,'brass',14,5,(0,1,0))
    b.done('horns_and_crown',SHADE)

def umbrella():
    weather_cloth()
    parasol_repairs()
    b=Batch()
    b.lathe(ZERO,[(.035,-1.96),(.026,-.42),(.024,.055)],'bamboo',16)
    for z in (-1.72,-1.44,-1.02,-.635,-.18):
        b.lathe((0,0,z),[(.026,-.017),(.032,-.005),(.031,.009),(.026,.012)],'cane')
    b.lathe(ZERO,[(.055,-.583),(.045,-.559),(.048,-.497),(.078,-.483),(.083,-.462),(.038,-.436)],'old',20)
    b.lathe(ZERO,[(.1,-.048),(.102,-.013),(.117,.005),(.061,.033),(.03,.044),(.027,.118),(.02,.128)],['iron','old','ox','gold','old','gold'],24)
    tied(b,(0,0,-.77),.033,6)
    b.rod((0,0,-.742),(-.045,0,-.742),.007,'iron')
    cov=Batch()
    for i,k in enumerate(COVERS):
        b.cord([canopy(i,0,v/10)-V((0,0,.012)) for v in range(11)],.011,'cane',6)
        b.rod((0,0,-.474),canopy(i,0,.48)-V((0,0,.014)),.0075,'old',6)
        b.rod(rim(i)*.986-V((0,0,.01)),rim(i)*1.022-V((0,0,.008)),.015,'gold',7)
        # Draw from lip to crown to keep the exterior normal upwards.
        grid(cov,lambda u,v:canopy(i,u,1-.966*v),20 if i in (10,12) else 16,18 if i in (10,12) else 13,k)
        cov.cord([canopy(i,.0,v/14)+V((0,0,.0015)) for v in range(1,15)],.005,'rope',5)
        darning(cov,i)
        if i in PATCHES:
            w,h=U(.34,.65),U(.127,.217)
            x=U(.09,.86-w); y=U(.56,.95-h)
            def patch(u,v):
                xx=x+u*w+.061*v+.008*sin(11*v+2*u)+.091*max(0,.78-u-2*v)
                yy=y+v*h-.028*u+.0032*sin(u*17+i)+.027*max(0,u-4*v)
                return canopy(i,xx,yy)+V((0,0,.004+.003*sin(17*u+v)+.016*max(0,v-u*3)**3))
            grid(cov,patch,15,10,PATCHES[i])
            if i==10:
                for col in [3,6,9,12]:
                    cov.cord([patch(col/15,j/10)+V((0,0,.0015)) for j in range(11)],.0032,'rag',4)
                for row in (3,7):
                    cov.cord([patch(j/15,row/10)+V((0,0,.0015)) for j in range(16)],.0032,'sisal',4)
            if i==11:
                for v in (.19,.77):
                    for u in (.21,.5,.78):
                        cov.rod(patch(u,v),patch(u,v)+V((0,0,.0035)),.008,'ecru',6)
            for e in range(4):
                def edge(t):
                    return patch(*((t,.03),(.98,t),(t,.97),(.02,t))[e])+V((0,0,.002))
                for j in range(8):
                    cov.rod(edge(j/8),edge((j+.6)/8),.0034,'twine',4)
    b.done('parasol_bamboo_skeleton',SHADE)
    billow(cov.done('parasol_oiled_canvas',SHADE),cov.v)
    valance()

def stitched_hem(b,at,i,strength,phase):
    # Folded tabs use the same mapping as the free fabric. Keep topology
    # fixed in all wind shapes. The loops and interrupted stitching move too.
    def front(u,v,d=.004):
        a=TURN+DA*(i+u)
        return at(u,v)+V((d*cos(a),d*sin(a),0))
    if i in (10,11,12,13,14):
        # Worn tie-down eyelet, doubled cloth on one side of the joint.
        k='sisal' if i in (10,12,14) else 'faded'
        u=.922
        grid(b,lambda x,y:front(.857+.134*x-.014*y,.041+.356*y+.069*x,.004),5,3,k)
        a=TURN+DA*(i+u)
        centre=front(u,.237,.007)
        normal=(front(u,.177)-front(u,.297)).cross(front(u+.034,.237)-front(u-.034,.237)).normalized()
        if normal.dot(V((cos(a),sin(a),0)))<0:normal=-normal
        b.rod(centre,centre+.002*normal,.0105,'wood5',9)
        b.hoop(centre+.002*normal,.012,.0037,'bronze' if i%2 else 'nickel',11,4,normal)
        for j in range(5):
            b.rod(front(.86-.002*j,.074+.06*j,.006),front(.858-.002*j,.108+.06*j,.006),.0022,'cotton',4)
        if i in (11,13):
            # A snapped tie, a longer remnant streaming from the next eyelet.
            for s in (-1,1):
                l=.087 if i==11 else .18
                l*=1+.29*s
                tail=[]
                for j in range(10):
                    t=j/9
                    gust=strength*(.9+.18*sin(phase+2*i+t*3))
                    turn=gust*1.18+.14*sin(4*t+i)+s*.22
                    tail.append(centre+V((l*t*sin(turn)+.006*sin(t*9),-.016*sin(pi*t)-.008-.027*t,-l*t*cos(turn))))
                b.cord(tail,.0042,'rope' if i==11 else 'cotton',5)
                for j in range(3):
                    b.rod(tail[-1],tail[-1]+V((.01*(j-1)+.021*strength,-.004,-.019-.005*sin(i+j))),.0018,'twine',4,.0006)
    if i in (11,13):
        # Jagged patches over the tear. One is made from a folded
        # corner of an old flour sack. One is a strip of ticking.
        off=.111 if i==11 else .43
        w=.218 if i==11 else .313
        def patch(x,y,d=.005):
            u=off+w*(x+.018*sin(15*y+i))-.029*y+.042*max(0,1-x-y*3)
            v=.263+.409*y+.153*x+.017*sin(22*x+i)+.047*max(0,y-3*x)
            return front(u,v,d+.014*max(0,y-2.9*x)**3)
        grid(b,patch,10,6,('ecru' if i==11 else 'sisal'))
        for u in (0,1):
            for j in range(6):
                b.rod(patch(u,j/6,.007),patch(u,(j+.49)/6,.007),.0024,'wood3',4)
        for v in (.02,.96):
            for j in range(9):
                b.rod(patch(j/9,v,.007),patch((j+.6)/9,v,.007),.002,'cotton',4)
        if i==13:
            for v in [.28,.39]:
                b.cord([patch(j/10,v,.007) for j in range(11)],.003,'ox',4)
    if i==12:
        # Torn hem. Several dangling threads vary in weight and length.
        for j in range(13):
            p=at(.23+.012*j,1)
            t=.034+.026*sin(2.7*j)
            b.cord([p,p+V((.006,-.007,-t*.35)),p+V((strength*t+.008*cos(j),-.012,-t*(1-.42*strength)))],.0016+.0005*sin(j),'ecru' if j%2 else 'ox',4)


def valance():
    # Morph the same cut and sewn pattern in four wind states. Top
    # seam stays pinned. The band and rolled hem follow the folds.
    release=[]
    def make(strength,phase):
        b=Batch()
        for i,k in enumerate(COVERS):
            def at(u,v):
                t=i+u; a=TURN+DA*t
                p=canopy(i,u,1)
                h=.152+(.077+.027*sin(4.27*i))*sin(pi*u)**.72+.011*sin(3*a)
                h+=.007*sin(pi*u)*sin(20*u+i+v*.81)
                if i==12:h-=.034*max(0,1-abs(u-.292)*24)*v**3
                flutter=sin(7*a+phase+v*.57)
                fold=sin(tau*t*2+.6*sin(11*a)+v*.75+.34*sin(t*5))
                fold+=.44*sin(t*23+v*1.8)*(.65+.34*cos(7*t))
                wind=strength*(.81+.18*flutter)
                tilt=(.28*sin(3*a)+.15*fold)+wind*(1.12+.25*cos(a*4-phase))
                p.x+=h*v*sin(tilt)*.87 + cos(a)*v*(.023*fold+.012*sin(tau*t+v))
                p.y+=h*v*sin(tilt)*(-.28+.24*sin(a*3+phase)) + sin(a)*v*(.023*fold+.012*sin(tau*t+v))
                p.z-=h*v*(.10+.90*cos(tilt))+.009*v*sin(13*a+2*v)
                return p
            stitched_hem(b,at,i,strength,phase)
            if i==12:release.append(at(.42,1))
            trim='ox' if k in ('raw','ecru') else 'ecru'
            heights=[0,.08,.23,.40,.59,.76,.83,.875,.944,1.]
            grid(b,lambda u,v:at(u,heights[round(9*v)]),24,9,
                 lambda x,y: trim if y in (7,9) else k)
            b.cord([at(j/24,1) for j in range(25)],.0049,trim,5)
            b.cord([at(j/24,0) for j in range(25)],.007,'cane',5)
            b.cord([at(0,j/8) for j in range(9)],.004,'rope',5)
            if i in (8,9,10,11,12,13,14):
                for j in range(7):
                    u=.5+.378*sin(12.42*j**2+2.7*i)
                    q=at(u,1)
                    r=.0051+.0014*sin(2.35*j+i)
                    b.lathe(q,[(r*.54,-r*2.24),(r,-r*1.57),(r*.57,-r*.66),(r*.88,0)],'water',6)
                # A line of uneven overcasting and a few loose ends.
                for j in range(16):
                    b.rod(at((j+.11)/16,.915),at((j+.53)/16,.898),.0021,trim,4)
                if i in (9,11,13):
                    for j in range(6):
                        u=.471+.051*j+.029*i%1*.38
                        p=at(u,1)
                        q=V((strength*.024,-.007,-.019-.009*sin(3.7*j)))
                        b.cord([p,p+q*.52+V((.004,0,0)),p+q],.002,trim,3)
        return b
    basis=make(0,0)
    ob=basis.done('parasol_windblown_scallops',SHADE)
    masks=[]; coords=[]
    for p in basis.v:
        i,u,r=cloth_coords(p)
        v=max(.0,canopy(i,u,1).z-p[2])/(.16+.077*sin(pi*u)**.72)
        masks.append(.188+.68*v**2+.216*sin(6*u+i)+.061*cos(34*u+i))
        coords.append((.525*(i+u),1.42+.21*v,0))
    warp_coords(ob,coords)
    runoff(ob,masks)
    ob.shape_key_add(name='Rest')
    ob.data.shape_keys.name=P+'sail'
    for i,(force,phase) in enumerate(((1,.15),(.91,2.45),(1.04,4.57),(-.27,1.1))):
        s=ob.shape_key_add(name='Gust_%s'%i)
        s.data.foreach_set('co',[x for pt in make(force,phase).v for x in pt])
        for f,vals in [(1,(0,.09,0,0)),(13,(0,0,0,.42)),(23,(.27,0,0,0)),(30,(.95,0,0,0)),
                       (36,(.11,.89,0,0)),(41,(0,.19,.67,0)),(51,(0,0,.12,0)),(58,(0,0,0,.61)),
                       (68,(0,.29,0,0)),(79,(0,0,0,.43)),(88,(0,0,.6,0)),(94,(.82,0,.17,0)),
                       (101,(.1,.62,0,0)),(111,(0,0,0,.5)),(120,(.15,0,0,0))]:
            s.value=vals[i]; s.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.animation_data.action.name=P+'scallops_gusts'
    last_drips(release)

# --- Chassis, laminated springs, patched side rails --------------------

def wheel():
    b=Batch()
    # Revolve the rim section around Y.
    axis=(0,1,0)
    b.hoop(ZERO,.372,.03,'rubber',64,10,axis)
    for t in [-1,1]:
        b.hoop((0,.024*t,0),.365,.006,'iron',56,5,axis)
        b.hoop((0,.015*t,0),.353,.006,'tin',56,5,axis)
        b.hoop((0,.026*t,0),.383,.003,'rubber',56,4,axis)
    b.lathe(ZERO,[(.348,-.019),(.356,-.015),(.356,.015),(.348,.019),(.331,.014),(.331,-.014),(.348,-.019)],['old','iron','old','tin','iron','old'],56,axis,False)
    b.lathe(ZERO,[(.021,-.109),(.031,-.102),(.033,-.075),(.061,-.07),(.062,-.055),(.036,-.05),(.036,.055),(.056,.062),(.057,.074),(.03,.08),(.03,.11)],['tin','iron','old','tin','old','iron','old','tin','old','iron'],20,axis)
    b.lathe(ZERO,[(.021,-.122),(.024,-.119),(.024,-.104)],'steel',6,axis)
    for j in range(SPOKES):
        a=tau*j/SPOKES; s=2*(j%2)-1
        a0=a+(-1 if j%4 in (0,1) else 1)*.63
        p=(.054*sin(a0),s*.062,.054*cos(a0))
        end=V((.334*sin(a),.007*s,.334*cos(a)))
        b.rod(p,end,.0039,pick(['steel','old','nickel','tin']),5)
        b.rod(end*.917,end,.0058,'nickel',6)
        if s<0:b.rod(p,V(p)-V((0,.012,0)),.006,'old',6)
    b.rod((.161,0,-.295),(.144,0,-.261),.006,'brass')
    # Interrupted painted marks, tread on the outer circumference.
    for j in range(62):
        a=j*tau/62
        b.box((.401*sin(a),0,.401*cos(a)),(.015,.026,.003),'rubber',rot=(0,a,0))
    return b.mesh('cartwheel')

def chassis():
    wheel_me=wheel()
    b=Batch()
    pivot=(7.54,-2.53,G+.402)
    angle=TILT[2]
    axle=put('axle_frame',None,pivot,(0,0,angle))
    b.rod((0,-.747,0),(0,.747,0),.031,'old',16)
    for s in (-1,1):
        put('cartwheel',wheel_me,(0,.652*s,0),(0,U(0,.72),0),axle)
        y=s*.367
        b.box((0,y,.054),(.19,.123,.067),'iron',.006)
        for j in range(4):
            l=.43-.071*j
            for k in range(-5,5):
                def p(t): return (t*l/5,y,.142-.016*j+.093*(t*l/5/.43)**2)
                b.beam(p(k),p(k+1),.072,.014,'old')
        for t in [-1,1]:
            b.box((t*.43,y,.254+s*.015+t*.01),(.084,.087,.091),'old',.006)
            b.rod((t*.43,y-.055,.243),(t*.43,y+.055,.243),.017,'tin')
            b.rod((.063*t,y-.05,.012),(.063*t,y-.05,.165),.008,'tin')
            b.rod((.063*t,y+.05,.012),(.063*t,y+.05,.165),.008,'tin')
        b.box((0,y,.16),(.172,.123,.024),'iron',.002)
        b.beam((-1.22,y,.217),(-1.05,y,.034),.066,.07,'wood1',.003)
        b.beam((-1.04,y,.23),(-1.17,y,-.373),.064,.067,'wood3',.004)
        b.box((-1.17,y,-.382),(.102,.083,.041),'iron',.004)
        b.rod((-1.23,y-.06,.203),(-1.23,y+.058,.203),.017,'tin')
    b.done('undercarriage',parent=axle)

def pushcart():
    global deck
    deck=put('listing_bed',None,DECK,TILT)
    b=Batch()
    for j in range(15):
        b.box(((j-7)*.151,0,-.018),(.147,1.059,.036),pick(['wood2','wood1','wood3']),.003)
    for s in (-1,1):
        y=s*.365
        b.box((.11,y,-.088),(2.458,.103,.105),'wood3',.006)
        b.box((s*.97,0,-.15),(.097,1.114,.074),'wood1',.005)
        # Handles project towards the rear stock, out of the sightline.
        start=(1.15,y,-.088); end=V((2.39,.456*s,.121+.022*s))
        b.beam(start,end,.07,.072,'wood1',.005)
        d=(end-V(start)).normalized()
        b.rod(end-d*.205,end+d*.065,.042,'maroon',12)
        tied(b,end-d*.168,.041,5,d)
        b.rod(end+d*.063,end+d*.072,.045,'tin',12)
        for x in [-1.107,-.518,.368,1.096]:
            lean=pick([-.039,.012,.021])
            b.box((x,s*.534,.047),(.067,.049,.306),'wood2',.003,(0,lean,0))
        for i in range(3):
            k=(['sea','flaked','wood2'] if s<0 else ['wood3','wood1','sea'])[i]
            y=s*.565; z=-.042+.083*i
            b.box((0,y,z),(2.267,.028,.075),k,.003,(0,U(-.002,.002),0))
            b.box((s*1.131,0,z),(.029,1.105,.074),pick(['wood2','wood1','sea']),.003)
            for x in [-1.107,-.518,.368,1.096]:
                for dz in [-.019,.019]:
                    b.rod((x+U(-.006,.006),y,z+dz),(x,y+.022*s,z+dz),.006,'old',7)
            for t in [-1,1]:
                b.rod((s*1.14,t*.513,z),(s*1.153,t*.513,z),.008,'iron')
        b.box((0,s*.553,.174),(2.32,.061,.031),'wood1',.004)
        b.box((s*1.139,0,.173),(.05,1.055,.031),'wood2',.004)
        for j,x in enumerate([-1.093,-.51,.37,1.083]):
            b.box((x,.586*s,.025),(.051,.012,.258),'old',.002,(0,.013*j,0))
            b.rod((x-.038,s*.595,-.069),(x+.04,s*.595,-.069),.015,'iron')
            for dz in [-.03,.049,.129]:
                b.rod((x,.587*s,dz),(x,.607*s,dz),.01,'tin',6)
        for j,x in enumerate([-.987,-.456,.81]):
            for h in range(3):
                px=x+h*.011
                b.cord([(px,.53*s,.14),(px,.525*s,.19),(px,.56*s,.196),(px,.59*s,.185),(px,.587*s,-.074),(px+.025,.563*s,-.097),(px+.045,.529*s,-.072)],.005,'twine')
    b.done('slat_body',parent=deck)
    chassis()

# --- Produce ----------------------------------------------------------

def leaf(b,p,vec,width,mat,arch=.025,roll=0,wilt=0):
    p=V(p); vec=V(vec)
    d=vec.normalized()
    cross=V((-d.y,d.x,0)).normalized()
    normal=d.cross(cross)
    widthvec=width*(cos(roll)*cross+sin(roll)*normal)
    def uv(u,v):
        u=2*u-1
        return p+v*vec+(sin(pi*v)**.71)*(widthvec*u+V((0,0,arch+width*(abs(u)*.3+.2*u*sin(v*12))))) - V((0,0,wilt*v**3))
    grid(b,uv,2,5,mat)
    if width>.019:
        b.cord([uv(.5,i/4)+V((0,0,.001)) for i in range(5)],.0017,'stalk',3)

FRUIT_PROFILES={
    'mandarin':((.13,-.821),(.58,-.758),(.895,-.468),(1,-.015),(.92,.426),(.62,.735),(.275,.814),(.097,.747)),
    'pear':((.105,-1.012),(.54,-.965),(.84,-.698),(1,-.219),(.964,.279),(.676,.727),(.425,1.048),(.228,1.16),(.091,1.089)),
    'pomelo':((.12,-.93),(.51,-.88),(.81,-.688),(.979,-.287),(1,.18),(.875,.61),(.56,.891),(.269,1.10),(.093,1.12))
}
FRUIT_MATS={'mandarin':['mandarin','satsuma','orange','mandarin','orange','satsuma','mandarin','mandarin'],
            'pear':['pear','nashi','pear','nashi','nashi','pear','nashi','pear'],
            'pomelo':['pomelo','lime','pomelo','pomelo','lime','pomelo','pomelo','lime']}

def fruit_mesh(kind,r,variant):
    key=(kind,variant)
    if key not in meshes:
        b=Batch(); profile=FRUIT_PROFILES[kind]; rows=[]
        # Smooth the silhouette at 4K without smoothing away the lumpy rind.
        lobes=12 if kind!='pomelo' else 15
        n=16 if kind!='pomelo' else 20
        for j,(rad,z) in enumerate(profile):
            row=[]
            relief=[(U(-.018,.018),U(-.015,.015)) for _ in range(lobes)]
            for i in range(n):
                a=tau*i/n
                k=i*lobes//n
                u=i*lobes/n-k
                dr,dz=[v*(1-u)+w*u for v,w in zip(relief[k],relief[(k+1)%lobes])]
                w=r*rad*(1+.021*cos(5*a+.6*variant)+dr)
                row.append((w*cos(a)+z*r*.028,w*sin(a),r*(z+dz)))
            rows.append(row)
        b.rings(rows,FRUIT_MATS[kind][variant])
        if variant==5:
            # A browned thumb dent following the rind in the middle of a quad
            q=[rows[j][i] for j,i in [(2,2),(2,3),(3,3),(3,2)]]
            outer=(V(q[0])+V(q[1])+V(q[2])+V(q[3]))/4
            st=len(b.v)
            for i in range(10):
                a=tau*i/10
                v=.83+.15*sin(a*3+1)
                u,w=.5+.398*v*cos(a),.5+.425*v*sin(a)
                b.v.append(V(q[0]).lerp(q[1],u).lerp(V(q[3]).lerp(q[2],u),w)+outer.normalized()*.001)
            b.face(tuple(range(st,st+10)),'bruise',True)
        tip=V((0,0,r*profile[-1][1]))
        b.rod(tip-V((0,0,.002)),tip+V((0,0,.003)),.008,'rind',6,.005)
        v=V((U(-.009,.014),.005,U(.007,.018) if kind!='pear' else .024))
        b.rod(tip,tip+v,.0029,'wood3',5,.002)
        if variant in (1,3,5,6):
            leaf(b,tip+v*.8,(.068,.018,-.021),.015,pick(['leaf','rind','sprig']),.012,U(-1.4,1.4),.011 if variant==6 else 0)
        meshes[key]=b.mesh(kind+'_v'+str(variant))
    return meshes[key]

def fruit(kind,p,parent=None,rot=None,size=1):
    r={'mandarin':.045,'pomelo':.071,'pear':.041}[kind]
    v=R.randrange(8)
    rot=rot or (U(-.47,.72),U(-.51,.5),U(-pi,pi))
    me=fruit_mesh(kind,r,v)
    if parent==deck:
        # A mix of grades from the same orchard. Keep middle-layer
        # contact while allowing the shoulders and crowns to vary.
        k=U(.853,1.148)
        return put(kind,me,p,rot,parent,(k*size,(.43*k+.57*U(.912,1.103))*size,U(.879,1.131)*size))
    return put(kind,me,p,rot,parent,(U(.916,1.083)*size,U(.932,1.081)*size,U(.961,1.047)*size))

def trays():
    b=Batch()
    # Small wedges lift yesterday's bamboo flats to face approaching customers.
    for i,(kind,n,m,l,x,y,d,dz) in enumerate(PILES):
        rise=[.155,.136,.141][i]
        w=n*d+.006
        depth=m*d
        for j in range(4):
            cy=y+depth*(j-1.5)/4
            bottom=rise+.174*cy
            b.box((x,cy,bottom*.5),(w-.02,depth/4-.006,bottom),pick(['wood2','wood3','wood1']),.002)
        b.box((x,y,rise+.174*y),(w,depth,.017),'sisal',.003,(.173,0,0))
        for sign in [-1,1]:
            cy=y+depth*.5*sign
            b.box((x,cy,rise+.174*cy+.036),(w,.016,.083),'bamboo',.002)
            b.box((x+sign*w/2,y,rise+.174*y+.044),(.013,depth,.10),'wood2',.002,(.173,0,0))
        for layer in range(l):
            for row in range(m-layer):
                for j in range(n-layer):
                    px=x+(j-.5*(n-layer-1))*d+U(-.076,.076)*d
                    py=y+(row-.5*(m-layer-1))*d+U(-.091,.091)*d
                    pz=rise+.174*py+layer*dz+U(.435,.541)*d
                    if (kind=='mandarin' and layer==l-1 and (row,j) in ((0,0),(0,2),(0,3),(2,3))) or (
                        kind=='pomelo' and layer==l-1 and (row,j) in ((0,1),(1,1))) or (
                        kind=='pear' and layer==l-1 and (row,j) in ((0,2),(0,1),(0,0))):
                        continue
                    if kind=='mandarin' and (layer,row,j) in ((1,6,0),(2,4,5)):
                        pz-=.01
                    if kind=='pear' and layer==2 and row==4 and j==2:
                        pz-=.012
                    fruit(kind,(px,py,pz),deck)
    b.done('inclined_trays',parent=deck)

def banana_mesh(variant):
    key=('banana',variant)
    if key not in meshes:
        b=Batch()
        b.rod((-.077,0,0),(.072,0,.009),.022,'rind',8,.018)
        for row in range(2):
            n=5-row
            for j in range(n):
                t=(j-(n-1)/2)/(n*.5)
                a=t*.79+U(-.03,.03)
                f=V((sin(a),-cos(a),0)); cross=V((cos(a),sin(a),0)); up=V((0,0,1))
                base_p=V((.081*t,-.014*row,-.014*row+.005*t))
                rr=U(.93,1.08)
                colr=['plantain','ripe','rind','ripe'][variant]
                if R.random()<.21: colr='plantain'
                points=[(.0,0,.008),(.032,-.02,.011),(.068,-.031,.018),(.106,-.024,.021),(.15,.0,.021),(.184,.043,.017),(.195,.067,.011),(.197,.077,.006),(.2,.086,.005)]
                rows=[]
                for i,(r,z,radius) in enumerate(points):
                    pos=base_p+f*(r*rr*(1.01-row*.177))+up*(z*rr+row*r*.37)
                    dr,dz,_=points[min(i+1,len(points)-1)]
                    pr,pz,_=points[max(i-1,0)]
                    normal=(up*((dr-pr)*(1.01-row*.177))-f*(dz-pz+(dr-pr)*row*.37)).normalized()
                    rows.append([pos+radius*(cross*cos(tau*m/6)+normal*sin(tau*m/6)) for m in range(6)])
                b.rings(rows,['rind']+[colr]*6+['wood3'])
        meshes[key]=b.mesh('banana_hand_v'+str(variant))
    return meshes[key]

def bananas():
    # One cut stem tied to the end of a rib. Arc kept east of the lane.
    anchor=V(SHADE)+rim(8)*.968
    global stalk
    stalk=ob=put('banana_suspension',None,anchor)
    b=Batch()
    b.cord([(.042,.003,.016),(0,0,.018),(-.017,0,-.018),(.008,0,-.298),(-.068,-.012,-.746)],.008,'rope')
    b.rod((.009,0,-.234),(-.065,0,-.80),.024,'rind',9,.011)
    tied(b,(.008,0,-.282),.024,4)
    b.done('banana_cut_stalk',parent=ob)
    for j in range(4):
        for side in [-1,1]:
            i=j*2+(side==1)
            put('hand_on_stem',banana_mesh([2,0,0,0,0,1,1,3][i]),
                (-.013*j,0,-.362-j*.123-.035*(side>0)),(U(.11,.33),U(-.18,.18),side*1.21+j*.48-.92),ob,.89-j*.047)
    gust_swing(ob,.099,42,.32)
    for j in range(N_BANANA-8):
        put('cut_hand',banana_mesh([0,3,1,0][j%4]),(.947,-.287+.203*j,.223+U(-.02,.02)),(.05,-.16,-.29+U(-.16,.16)),deck,1.02)
    b=Batch()
    b.box((.927,0,.088),(.279,.965,.176),'wood1',.005)
    b.box((.924,0,.171),(.298,.968,.017),'rag',.003)
    b.done('banana_board',parent=deck)

def gust_swing(ob,amount,period,phase):
    for f in range(-2,128,3):
        breeze=sum(math.exp(-((f-t)/10)**2) for t in (36,97))
        ob.rotation_euler=(.31*amount*cos(tau*f/period+phase),
                          -amount*(.58*sin(tau*f/period+phase)+.87*breeze),
                          amount*(sin(4.3*f/period+phase)+.74*breeze))
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name=P+ob.name[len(P):]+'_sway'

# --- The hawker's steelyard -------------------------------------------

def balance():
    b=Batch()
    b.rod((7.54,-2.38,2.229),(6.939,-3.352,2.184),.021,'bamboo',12,.016)
    b.rod((7.54,-2.38,1.878),(7.156,-3.033,2.194),.012,'cane')
    for z in (1.89,2.225):
        tied(b,(7.54,-2.38,z),.04,5)
    tied(b,HOOK,.023,4,(-.525,-.85,-.04))
    b.hoop((HOOK[0],HOOK[1],HOOK[2]-.032),.035,.0045,'steel',18,5,(0,1,0))
    b.done('scale_bracket')
    pivot=put('hanging_scale',None,HOOK)
    b=Batch()
    def beam(x): return V((x,.056*x,-.211+.131*x))
    for s in [-1,1]:
        b.cord([(0,0,-.06),(.014*s,-.003,-.077),(.022*s,-.009,-.125),beam(.026*s)],.005,'twine')
        tied(b,beam(.026*s),.02,2,(1,0,.131))
    b.rod(beam(-.234),beam(.576),.017,'wood3',12,.011)
    for x in [-.227,-.18,.548]:
        b.rod(beam(x-.011),beam(x+.016),.019,'brass',12)
    for i in range(39):
        x=i*.011+.104
        b.rod(beam(x),beam(x+(.006 if i%5==0 else .002)),.016 if x<.27 else .014,'twine',8)
    x=.456
    b.cord([beam(x)+V((.011,0,.019)),beam(x)-V((0,.005,.044)),beam(x)-V((.005,0,.205))],.005,'cotton')
    for i in range(N_WEIGHT):
        # One travelling counterweight, six spare smaller ones on two loops
        # stowed by the seller on the near side of the mast.
        if i==0:
            z=beam(x)-V((0,0,.22))
            b.lathe(z,[(.042,-.047),(.045,-.039),(.041,.016),(.017,.044),(.013,.054)],['nickel','bronze','gold','brass'],14)
            b.hoop(z+V((0,0,.055)),.013,.004,'iron',12,4,(0,1,0))
        else:
            h=Batch()
            j=(i-1)%3; sign=-1 if i<4 else 1
            off=.079*sign
            height=1.744-.067*j-.072*(i>3)
            if j==0:
                h.cord([(7.54,-2.38,1.902),(7.54+off,-2.47,1.837),(7.54+off,-2.49,height-.151)],.005,'rope')
            p=(7.54+off,-2.49,height)
            r=.029+.005*j
            h.lathe(p,[(r,-.02),(r,.003),(r*.56,.018),(.013,.03)],['bronze','gold','nickel'],10)
            h.done('spare_weight')
    b.done('marked_scale_arm',parent=pivot)
    hook=beam(-.182)
    pan=put('pan_pendulum',None,hook,parent=pivot)
    b=Batch()
    b.hoop((0,0,-.017),.022,.004,'steel',14,5,(0,1,0))
    for j in range(3):
        a=tau*j/3+.45
        rim=(.172*cos(a),.172*sin(a),-.387)
        b.cord([(0,0,-.032),(.085*cos(a),.085*sin(a),-.219),rim],.0051,'cotton')
        b.hoop(rim,.014,.003,'gold',12,4,(-sin(a),cos(a),0))
    b.lathe((0,0,-.39),[(.047,-.043),(.106,-.036),(.154,-.014),(.175,-.001),(.177,.007),(.17,.009),(.15,-.008),(.097,-.031),(.047,-.037)],['steel','bronze','bronze','nickel','brass','tin','tin','steel'],36)
    b.hoop((0,0,-.385),.174,.007,'nickel',36,5)
    b.done('scale_pan',parent=pan)
    pan_scrap(pan)
    weighing_order(pan)
    gust_swing(pivot,.079,39,1)
    gust_swing(pan,.18,31,.55)

# --- Returnable crates ------------------------------------------------

def plastic_crate(p,yaw,k):
    b=Batch()
    w,d,h=.493,.387,.306
    b.box((0,0,.013),(w,d,.025),k,.004)
    for dim in range(2):
        length,depth=(w,d) if not dim else (d,w)
        def box(x,y,z,sx,sy,sz,cut=0):
            if dim: b.box((y,x,z),(sy,sx,sz),k,cut)
            else: b.box((x,y,z),(sx,sy,sz),k,cut)
        for sign in (-1,1):
            y=(depth*.5-.009)*sign
            for z,t,thick in [(.045,.044,.02),(.203,.023,.02),(.274,.025,.021),(.296,.02,.034)]:
                box(0,y,z,length,thick,t,.003)
            for t in (-1,1):
                box(t*(length/4+.039),y,.237,length/2-.077,.016,.052)
                box(t*(length/2-.023),y,.151,.034,.029,.29,.004)
            for i in range(-6,7):
                box(i*length/15,y,.13,.012,.015 if i%5 else .024,.14)
            for j in range(3):
                box(0,y,.092+j*.033,length-.01,.014,.008)
            for i in [-1,1]:
                box(i*.075,y,.235,.012,.021,.054,.002)
            # Sloping outer braces, molded foot ridge
            for s in (-1,1):
                def q(x,z):
                    return (y,x,z) if dim else (x,y,z)
                b.beam(q(s*length*.471,.051),q(s*length*.275,.199),.016,.014,k)
            box(0,y,.029,length,.031,.011)
    return b.done(k+'_crate',p,(0,0,yaw))

def wood_crate(p,yaw,index,upside=False):
    b=Batch()
    w,d,h=.548,.403,.254
    plank=pick(['wood1','wood2','wood2','wood4'])
    for s in [-1,1]:
        for t in [-1,1]:
            b.box((s*(w*.5-.037),t*(d*.5-.034),h*.5),(.042,.04,h),pick(['wood3',plank]),.002)
        for i in range(3):
            cz=.047+.084*i
            c=pick([plank,plank,'wood2','wood1'])
            b.box((s*(w*.5-.008),0,cz),(.016,d-.034,.073),c,rot=(U(-.009,.009),0,0))
            y=s*(d*.5-.008)
            if s<0 and i==1 and index in [1,2,4,6,10,13]:
                # Two splinters meet across a gap left by a pry bar.
                b.box((-.171,y,cz),(.204,.016,.068),c,rot=(0,.048,0))
                b.box((.148,y,cz),(.252,.016,.072),c,rot=(0,-.037,0))
                b.beam((-.117,y,cz-.02),(.012,y,cz-.039),.012,.014,plank)
            else:
                b.box((0,y,cz),(w,.016,.073),c,.0015 if i==2 else 0,(0,U(-.006,.006),0))
            for t in [-1,1]:
                x=t*(w/2-.035)
                b.rod((x,y,cz),(x,y+.012*s,cz),.0057,'iron',5)
        if s<0 or index%3==0:
            b.box((s*.20,-d*.5-.009,h*.501),(.036,.018,h),pick(['wood3','wood4']),.001,(0,U(-.09,.09),0))
    for i in range(5):
        b.box(((i-2)*.1,0,.009),(.093,d-.037,.017),plank)
    if index%2==0:
        b.box((.077,-d/2-.002,.211),(.135,.003,.06),'kraft',rot=(0,.071,0))
        for j in range(4):
            b.box((.037+.026*j,-d/2-.005,.211),(.006,.003,.026),'redink',rot=(0,U(-.2,.2),0))
    a=V(p)+V((0,0,h)) if upside else V(p)
    return b.done('upended_box' if upside else 'slatted_box',a,(pi if upside else 0,0,yaw))

def crates():
    global lemon
    lemon=plastic_crate(LEMON,LEMON_ANGLE,'lemon')
    plastic_crate((9.07,-3.48,G),-.21,'jade')
    plastic_crate((9.09,-3.463,G+.305),-.094,'verm')
    for i,(x,y,k,a) in enumerate(CRATES):
        wood_crate((x,y,G+k*.254),a,i,i in [0,4,8,12])

def greens():
    b=Batch()
    b.box((0,0,.142),(.435,.345,.249),'sisal',.009)
    b.done('packing_straw',parent=lemon)
    for i in range(N_GREEN):
        b=Batch()
        for j in range(9):
            a=j*2.39996
            r=U(.045,.129)
            p=(r*.177*cos(a),r*.177*sin(a),0)
            q=V((r*cos(a),r*sin(a),U(.049,.189)))
            b.rod((0,0,-.093),p,.005,'stalk',5)
            leaf(b,p,q,U(.024,.046),pick(['leaf','sprig','rind','stalk']),U(.009,.033),U(-.6,.6),.105 if j%5==0 else .024)
        tied(b,(0,0,-.022),.019,2,mat='twine')
        b.done('greens',((i%5-2)*.077,(-.086 if i<5 else .078)+U(-.024,.022),.319+U(-.013,.027)),
               (U(.11,.9) if i<5 else U(-.61,.1),U(-.31,.31),U(-pi,pi)),lemon)

# --- Interlaced bamboo split baskets ----------------------------------

def wicker_mesh(style):
    key=('basket',style)
    if key in meshes:return meshes[key]
    b=Batch()
    h,n,rows,lower=[(.401,18,18,.76),(.204,18,11,.681),(.12,20,8,.676),(.242,16,12,.775)][style]
    def cane(t,v,amp,off=0.):
        r=.205*(lower+v*(1-lower)+.084*sin(pi*v))+amp
        a=tau*t/n
        return V((r*cos(a),r*sin(a),h*v+off))
    b.lathe(ZERO,[(lower*.205,0),(lower*.211,.018)],'cane',n*2)
    for i in range(n):
        # Vertical ribs
        axis=V((-sin(tau*i/n),cos(tau*i/n),0))
        b.rings([[cane(i,j/rows,0)+axis*a+V((axis.y,-axis.x,0))*d for a,d in ((-.006,-.003),(-.006,.003),(.006,.003),(.006,-.003))] for j in range(rows+1)],'cane',False,False)
    for j in range(rows):
        mat=pick(['bamboo','bamboo','rope','cane']) if j not in [2,rows-3] else pick(['rind','cane','maroon'])
        rows_v=[]
        for i in range(2*n+1):
            amp=.006*cos(pi*i/2+j*pi)
            rows_v.append([cane(i/2,(j+v)/rows,amp) for v in (.061,.989)])
        for i,row in enumerate(rows_v):
            a=len(b.v)
            b.v.extend(row)
            if i:b.face((a-2,a,a+1,a-1),mat,True)
    for v,k in [(0.055,'cane'),(.995,'bamboo'),(.95,'cane')]:
        b.hoop((0,0,h*v),cane(0,v,0).x,.008,k,n*2,5)
    for i in range(0,n,2):
        b.cord([cane(i,.91,-.01),cane(i,.999,-.012,.005),cane(i,1,.009,.01),cane(i,.9,.011)],.004,'twine',4)
    if style in (0,1):woven_base(b,lower*.205)
    if style!=2:
        for i in (0,n/2):
            b.cord([cane(i-.9*cos(j*pi/8),.95,.008+.015*sin(pi*j/8),.065*sin(pi*j/8)) for j in range(9)],.009,'cane',6)
    if style==3:
        b.cord([(.204*cos(pi*i/16),.094*sin(pi*i/16),h+.185*sin(pi*i/16)) for i in range(17)],.012,'bamboo',7)
    meshes[key]=b.mesh('split_bamboo_'+str(style))
    return meshes[key]

# Point of contact for the overturned carriers is derived from mesh vertices.

def basket(x,y,z,style,scale,rot):
    data=wicker_mesh(style)
    m=Euler(rot).to_matrix()
    base_z=z-min((m@v.co).z for v in data.vertices)*scale
    return put('tray' if style==2 else 'bushel',data,(x,y,base_z),rot,None,scale)

def baskets():
    basket(6.092,-2.668,G,0,1.023,(0,0,-.288))
    basket(6.101,-2.184,G,0,.917,(0,0,.512))
    basket(8.233,-3.426,G+.508,1,1.05,(0,0,.187))
    basket(8.041,-3.818,G,1,.852,(1.373,-.102,-.455))
    basket(8.8,-1.569,G+.762,2,1.148,(0,0,.264))
    basket(8.786,-1.55,G+.819,2,1.046,(0,.026,-.1))
    for i in range(3):
        basket(9.089+.013*i,-3.472,G+.612+.071*i,1 if i<2 else 2,1.09-.079*i,(0,0,.013+.32*i))
    basket(8.152,-1.477,G,3,1.392,(0,0,-.432))
    basket(10.03,-3.392,G,0,1.074,(1.65,.084,1.36))
    # Produce for culling and wrapping.
    for x,y,h,r,kind in [(6.092,-2.668,.406,.169,'mandarin'),(6.101,-2.184,.372,.159,'pear'),(8.233,-3.426,.723,.162,'mandarin')]:
        b=Batch()
        b.lathe((x,y,G+h),[(r*.83,-.141),(r*1.196,-.085),(r*1.145,-.038)],'cane',20)
        b.done('straw_bed')
        for n,rad,dz in [(10,r*.798,-.008),(5,r*.439,.042),(1,0,.081)]:
            for j in range(n):
                a=tau*j/n+.6*n
                fruit(kind,(x+rad*cos(a),y+rad*sin(a),G+h+dz+U(-.006,.01)))
    # Three fruits have rolled out under the truck.
    for x,y in [(7.877,-3.605),(7.801,-3.699),(5.978,-3.589)]:
        fruit('mandarin',(x,y,G+.038),None,(.058,.217,U(-pi,pi)))

# --- Rest area ---------------------------------------------------------

def stool(x,y,h,yaw,k):
    b=Batch()
    for s in (-1,1):
        b.box((0,s*.062,h-.021),(.322,.12,.042),k,.004)
        b.box((0,s*.085,h-.072),(.267,.026,.076),'wood1',.003)
        b.box((s*.1,0,h-.072),(.03,.207,.066),'wood3',.003)
        b.beam((-.129,s*.102,.124),(.129,s*.102,.124),.025,.032,k,.002)
        b.beam((s*.122,-.109,.16),(s*.122,.109,.16),.024,.026,'wood2',.002)
        for t in (-1,1):
            b.beam((s*.132,t*.112,.001),(s*.094,t*.074,h-.019),.038,.041,k,.004)
            b.rod((s*.093,t*.071,h-.008),(s*.093,t*.071,h+.0007),.009,'wood4')
            b.rod((s*.126,t*.103,.122),(s*.126,t*.129,.122),.006,'tin')
    return b.done('seller_perch',(x,y,G),(0,0,yaw))

def torch(parent,height):
    b=Batch()
    b.lathe(ZERO,[(.026,-.123),(.029,-.12),(.029,-.101),(.024,-.095),(.024,.047),(.029,.052),(.031,.066),(.048,.092),(.049,.115),(.044,.122),(.039,.118),(.02,.088),(.006,.082)],
            ['steel','tin','navy','verm','steel','iron','tin','steel','steel','ink','steel','paper'],20)
    b.box((0,-.023,-.014),(.022,.011,.065),'iron',.002)
    b.box((0,-.031,-.004),(.018,.008,.023),'steel',.002)
    b.rod((0,0,.083),(0,0,.102),.009,'paper')
    b.hoop((0,0,-.122),.021,.002,'old',12,4,(0,1,0))
    b.cord([(.008,.014,-.096),(.025,.026,-.136),(.029,-.028,-.159),(.031,-.039,-.103),(.023,-.016,-.099)],.003,'rubber')
    b.done('dry_cell_torch',(-.019,-.053,height+.038),(.06,-1.452,.11),parent)

def cup(parent,h):
    b=Batch()
    b.lathe(ZERO,[(.041,0),(.044,.005),(.047,.108),(.049,.113),(.05,.119),(.045,.12),(.043,.116),(.04,.01)],['navy','enamel','enamel','navy','navy','navy','enamel'],24)
    b.lathe(ZERO,[(.041,.081),(.042,.083)],'wood3',20)
    b.cord([(.045+.036*sin(pi*j/9),0,.064+.038*cos(pi*j/9)) for j in range(10)],.008,'enamel',7)
    b.hoop((0,0,.033),.045,.002,'verm',24,4)
    decorate_mug(b)
    b.done('tea_mug',(.048,.055,h),(0,0,-.266),parent)

def pail(x,y,r,h,k,yaw,handle):
    b=Batch()
    b.lathe(ZERO,[(r*.745,0),(r*.78,.017),(r,h-.018),(r+.008,h-.014),(r+.007,h),(r-.005,h),(r-.008,h-.022),(r*.742,.024)],['iron',k,k,'tin','old',k,k],24)
    for v in [.115,.811,.866]:
        b.hoop((0,0,h*v),r*(.769+.231*v),.005,k,24,5)
    for s in [-1,1]:
        b.rod((s*r*.939,0,h*.89),(s*(r+.014),0,h*.89),.017,'iron')
    def wire(t):return V(((r+.011)*cos(t),(r+.029)*sin(t)*sin(handle),.89*h+(r+.029)*sin(t)*cos(handle)))
    b.cord([wire(j*pi/20) for j in range(21)],.0045,'tin')
    b.rod(wire(1.342),wire(1.801),.012,'wood2')
    b.done('pail',(x,y,G),(0,0,yaw))

def furnishings():
    chairs=[stool(*s) for s in STOOLS]
    torch(chairs[0],STOOLS[0][2])
    cup(chairs[0],STOOLS[0][2])
    notebook(chairs[0],STOOLS[0][2])
    pail(6.936,-1.783,.142,.276,'tin',.14,.228)
    pail(7.736,-1.372,.127,.222,'enamel',-.11,2.19)
    pail(8.802,-2.929,.156,.348,'navy',-.361,1.758)
    pail(11.274,-1.482,.192,.401,'old',.55,-.51)

# --- Handwriting. Coordinates read left to right, top to bottom.
# Each brush stroke tapers and drifts independently in the sign plane.
BRUSH={
'1':['24 50 59','19 99'],
'2':['03 11 40 71 83 74 18 09 89'],
'3':['02 20 60 81 73 54 34','54 85 86 78 49 18 07'],
'4':['70 05 06 96','70 69'],
'5':['80 11 04 34 64 85 87 69 28 07'],
'6':['70 31 13 05 17 38 69 88 86 74 44 15'],
'7':['01 80 45 29'],
'8':['33 21 40 70 82 74 25 07 19 59 78 87 66 33'],
'9':['06 27 56 73 62 41 22 03 04 15 55 73 69'],
'0':['50 21 04 06 18 49 78 85 82 70 50'],
'\u89d2':['30 21 03','22 61 43','23 25 18 09','23 83 89 79','25 75','27 77','53 59'],
'\u5206':['30 22 04','61 73 94','25 75 68 59 48','45 37 19'],
'\u6c34':['14 34 26 08','50 59 39','53 65 98','92 74 65'],
'\u679c':['10 15','10 80 84 14','12 82','06 96','50 59','45 27 09','66 78 99'],
'\u9c9c':['20 02','12 31 23','13 16','13 43 46 16','25 35','23 26','08 47','60 61','90 72','52 92','54 84','56 96','72 79'],
'\u65f6':['02 08','02 32 37 07','05 35','43 93','80 89 69','55 66'],
'\u65a4':['20 24 16 09','80 21','24 94','64 69'],
'\u5143':['11 81','04 94','34 26 18 09','64 68 79 99 97'],
}

def ink(b,word,c,w,h,mat,thick=.009,skip=0):
    dx=w/len(word)
    for j,ch in enumerate(word):
        ox=c[0]-w*.5+dx*(j+.05)
        oz=c[2]+h*.5+U(-.04,.04)*h
        slant=U(-.052,.11)
        for stroke in BRUSH[ch]:
            pts=[(int(p[0]),int(p[1])) for p in stroke.split()]
            ps=[V((ox+dx*(x*.096-y*slant/9)+U(-.017,.017)*dx,c[1],oz-h*(y/9+U(-.022,.022)))) for x,y in pts]
            for i,(p,q) in enumerate(zip(ps,ps[1:])):
                d=(q-p).normalized()
                wgt=thick*U(.74,1.23)
                v=V((-d.z,0,d.x))*wgt*.53
                p=p-.32*d*wgt
                q=q+.37*d*wgt
                # Rough worn edge with missing flakes.
                n=max(1,int((q-p).length/.006)) if skip else max(1,int((q-p).length/.013))
                for s in range(n):
                    if skip and R.random()<skip: continue
                    t=p.lerp(q,s/n); end=p.lerp(q,(s+1)/n)
                    v1=v*(U(.7,1.17) if skip else .98)
                    v2=v*(U(.45,.85) if i+2==len(ps) else U(.7,1.14))
                    a=len(b.v)
                    b.v.extend((t-v1,end-v2,end+v2,t+v1))
                    b.face((a,a+1,a+2,a+3),mat)

def price_card(p,rot,price,k,brush='ink',scale=1,parent=None,stick=.181,split=False,old=None):
    """Offcuts of tea cartons, some still ruled in red. Pin them at
    the top and bend ink and paper together to avoid detached strokes."""
    b=Batch()
    if stick:
        b.rod((.009,.014,-stick),(0,.012,.065),.0064,'bamboo',6)
    start=len(b.v)
    ragged=U(-.003,.004)
    fold=U(-.002,.007)
    notch=pick([3,5,6,9,12,14])
    # Front and back, then the turned paper edge.
    w=U(.085,.097)*({'paper':.96,'pink':1.13,'kraft':1.01}[k])*(1.27 if old else 1)
    h=U(.055,.067)*({'paper':.987,'pink':.894,'kraft':1.064}[k])
    if k=='kraft':fold=.011
    def point(i,j,y):
        u=i/16; v=j/8
        x=(2*u-1)*w+.002*sin(v*6)
        z=(2*v-1)*h+.004+ragged*u+.0015*sin(9*u)
        if j==0:
            z+=.003*sin(i*13.5+notch)
            if split and i==notch:z+=.024
            if split and i==notch-1:z-=.008
        if i==16 and k=='kraft':x+=.008*cos(j*7+i)
        if i==0 and k=='pink':x+=.01*max(0,1-j*.31)
        if i==0 and j==8:x+=.009
        if i==16 and j==0:x-=.011
        if j==8 and u>.8:z-=.005
        return V((x,y,z))
    for side in (-1,1):
        grid(b,lambda u,v:point(round(u*16),round(v*8),side*(.00186 if k=='kraft' else .0009)),16,8,k,True)
    border=list(range(17))+list(range(33,153,17))+list(range(151,135,-1))+list(range(119,0,-17))
    for a,z in zip(border,border[1:]+[border[0]]):
        b.face((start+a,start+153+a,start+153+z,start+z),'kraft')
    if old:
        ink(b,old,(-.593*w,-.0031,.012),.514*w,h*1.04,'type',.0063)
        for sign in ((-1,1) if k=='paper' else (-1,)):
            b.rod((-.894*w,-.0043,.004+.54*h*sign),(-.26*w,-.0043,.011-.57*h*sign),.0035,'redink',4)
    ink(b,price,(.346*w if old else 0,-.0032,.004),w*(1.091 if old else 1.61),h*(1.433 if k=='pink' else 1.29),brush,U(.0076,.0103))
    if k=='paper':
        for j in range(12):
            a=len(b.v)
            for u,v in [(j,0),(j+1,0),(j+1,1),(j,1)]:
                b.v.append((.151*(u/12-.5),-.00206,-.042+.0026*v))
            b.face((a,a+1,a+2,a+3),'redink')
    def curl(v):
        x,y,z=v
        return V((x,y+fold*(x/.094)**2+.002*sin(46*x+z*13)-.005*max(0,(-z-.028)*33)**1.5,z))
    b.v[start:]=[curl(p) for p in b.v[start:]]
    end=len(b.v)
    if stick:
        # Bent wire spring clip and a split bamboo peg.
        b.box((.004,-.003,.057),(.023,.012,.027),'cane',.002,(0,.076,0))
        b.rod((-.009,-.008,.059),(.015,-.008,.059),.004,'steel')
        b.rod((.002,-.011,.051),(.002,.013,.051),.0048,'old')
    else:
        b.hoop((0,-.002,.047),.006,.002,'gold',10,4,(0,1,0))
    if parent==deck:
        # Slotted spring clips fix the price stakes to the wooden top rail.
        anchor=V((.004,.012,min(-.013,(.174-p[2])/scale)))
        mount=Euler(rot).to_matrix().transposed()@(V((p[0],-.552,.174))-V(p))/scale
        b.rod(mount,anchor,.007,'tin',7)
        b.hoop(anchor,.01,.003,'old',10,4)
        b.rod(mount,mount+V((0,0,.026)),.009,'old',7)
    ob=b.done('price_'+price,p,rot,parent,scale)
    if k!='kraft':
        ob.shape_key_add(name='Calm')
        ob.data.shape_keys.name=P+'ticket'
        flutter=ob.shape_key_add(name='Breeze')
        for i in range(start,end):
            x,y,z=b.v[i]
            u=min(1,max(0,(.052-z)/.116))
            flutter.data[i].co=V((x+.017*u**2,y-.027*u**1.61*(1+sin(x*20)*.44),z+.006*u**2))
        offset=U(-3,5)
        for f,v in [(1,.15),(13,0),(23,.27),(30,.93),(35,.54),(41,.79),(50,.04),(62,.24),(72,.09),(80,.18),(89,.71),(94,.41),(101,.98),(112,.21),(120,.14)]:
            flutter.value=v; flutter.keyframe_insert(data_path='value',frame=f+offset)
        ob.data.shape_keys.animation_data.action.name=P+'paper_wind'
    return ob

def prices():
    # 3 jiao
    price_card((-.327,-.509,.304),(-.14,.225,-.172),'3\u89d2','paper','ink',parent=deck,stick=.199,split=True,old='4')
    # 5 jiao
    price_card((.509,-.618,.177),(-.073,-.245,-.106),'5\u89d2','pink',parent=deck,stick=.114,split=True,old='6')
    price_card((.976,-.399,.401),(-.106,.256,-.42),'4\u89d2','kraft',scale=.81,parent=deck,stick=.337)  # 4 jiao
    price_card((-1.033,-.493,.279),(-.154,-.184,-.54),'2\u89d2','kraft','redink',.79,deck,split=True)  # 2 jiao
    price_card((6.072,-2.826,.645),(-.14,.228,.077),'2\u89d2','pink',scale=.74,stick=.265,split=True)  # 2 jiao
    # 3 jiao
    price_card((8.202,-3.598,.946),(-.13,-.242,.041),'3\u89d2','kraft','ink',scale=.796,stick=.253,split=True)
    # 8 fen
    price_card((.139,-.14,.514),(-.241,-.075,-.52),'8\u5206','pink','ink',scale=.644,parent=lemon,stick=.291,split=True)
    # On the cut stalk, a slip on cotton thread.
    b=Batch()
    b.cord([(-.062,0,-.784),(-.063,-.021,-.813),(-.083,-.025,-.846),(-.074,-.026,-.868)],.0033,'twine')
    b.done('banana_tag_string',parent=stalk)
    ob=put('tag_string',None,(-.074,-.026,-.866),parent=stalk)
    price_card((0,0,-.04),(-.018,-.16,.18),'6\u89d2','paper',scale=.815,parent=ob,stick=0,split=True)  # 6 jiao
    gust_swing(ob,.33,23,.35)
    # A soaked slip, price side down. Two tabs have torn off the peg.
    b=Batch()
    def fallen(u,v):
        return V(((u-.5)*.169,(v-.5)*.114,.002+.007*sin(6*u+.6*v)**4+.039*max(0,u-1.9*v)**3))
    grid(b,fallen,11,8,'kraft')
    for x in (0,1):
        b.cord([fallen(x,j/8) for j in range(9)],.0019,'paper',3)
    b.rod(fallen(.12,.44),fallen(.45,.83),.004,'cane',6)
    for i in range(3):
        b.cord([fallen(.64+.034*i,j/9)+V((0,0,.0012)) for j in range(10)],.0019,'redink',3)
    b.done('fallen_ticket',(7.428,-3.701,G),(0,0,-.76))

def paintwork():
    b=Batch()
    for x,word in [(-.354,'\u65f6'),(-.223,'\u9c9c'),(-.084,'\u6c34'),(.054,'\u679c')]:  # Fresh seasonal fruit
        ink(b,word,(x,-.5803,.009),.105,.107,'twine',.011,.075)
    # Chalk tally and lot numbers from the last market.
    for x,txt in [(.637,'27'),(-.782,'13')]:
        ink(b,txt,(x,-.581,.118),.095,.048,'chalk',.004,.18)
    # The old brushwork breaks across the open joints.
    for j,face in enumerate(b.f):
        z=sum(b.v[t][2] for t in face)/len(face)
        if min(abs(z-gap) for gap in (-.0005,.0825))<.004:
            b.f[j]=None
    keep=[j for j,face in enumerate(b.f) if face]
    b.f,b.idx,b.smooth=([attr[j] for j in keep] for attr in (b.f,b.idx,b.smooth))
    b.done('fading_paint',parent=deck)
    for j in (0,3,6):
        x,y,k,a=CRATES[j]
        b=Batch()
        ink(b,pick(['65','39','17']),(0,-.203,.056),.108,.052,'chalk',.005,.16)
        b.done('chalk_lot',(x,y,G+k*.254),(0,0,a))

# --- Packing room on the pavement -------------------------------------

def sack(x,y,r,h,yaw):
    b=Batch()
    rows=[]
    profile=[(.0,.742),(.04,.941),(.18,1.02),(.33,1.01),(.48,.96),(.62,.895),
             (.707,.706),(.782,.412),(.85,.142),(.903,.263),(1,.434)]
    for v,w in profile:
        ring=[]
        for j in range(30):
            a=tau*j/30
            t=v**2
            rr=r*w*(1+.078*sin(3*a+2*v)+(.04+.22*t)*sin(9*a+v*2)+.041*sin(5*a-2*v)+U(-.026,.026))
            ring.append((rr*cos(a)+v*v*.062,.811*rr*sin(a)+.017*sin(4*v),v*h+t*(.023*sin(3*a)+.018*cos(7*a)) if v!=.85 else .85*h))
        rows.append(ring)
    b.rings(rows,['sisal']*3+['ecru']+['sisal']*6,True,False)
    for t in (0,17):
        b.cord([ring[t] for ring in rows[1:]],.005,'cane')
    knot=(.045,-.005,.85*h)
    tied(b,knot,r*.177,3)
    b.cord([knot,(0,-.049,h*.8),(-.071,-.128,h*.704),(-.134,-.146,h*.489)],.004,'rope')
    b.done('rice_sack',(x,y,G),(0,0,yaw))

def cover(p,yaw,w,depth,length,k,parent=None,animated=False,stripe=False):
    # Gathered rectangle over a ledge. Angled selvage and varied thread ends.
    frays=[(U(.0,1.),U(.012,.061),U(-.012,.023)) for i in range(36)]
    def make(wind):
        b=Batch()
        def point(u,v):
            x=w*(u-.5)
            phase=pi*(5.9+.8*sin(24*w))*u+v*(1.6+cos(6*u))+.8*sin(4*u+p[0])
            phase+=.264*sin(17*u-3*v+.7*p[0])+w*18
            dy=.018*sin(phase)+.013*cos(27*u+v*2+11*w)+.0038*sin(51*u-v*3)
            if v<.5:
                return V((x+.011*sin(v*9),depth*(1-2*v),.009+.5*dy+.006*cos(25*v)*sin(5*u)))
            t=(v-.5)*2
            l=length*(.962+.165*cos(3*u+1)+.131*sin(7*u+p[0])-.031*sin(33*u)-.119*max(0,1-abs(.68-u)*12))
            return V((x+.016*sin(t*6)+wind*t**1.6*(.079 if stripe else .125),
                      -(.017+dy)*(1+t*.38)-.038*t**.36-(.094 if stripe else .042)*wind*t**2,
                      -.004-t*l+t**2*(.041*wind+.012*sin(phase+wind*3))))
        def textile(i,j):
            if stripe and j in (16,19):return 'navy'
            if stripe and j in (17,20):return 'raw'
            if stripe and i in (3,4):return 'ox'
            if j==21:return 'ecru'
            return k
        grid(b,point,30,22,textile)
        if k=='sisal':
            for u in (.151,.183,.84):
                b.cord([point(u,i/22)-V((0,.002,0)) for i in range(11,23)],.004,'ox' if u<.16 else 'cane',4)
            for j in range(22):
                b.rod(point(j/22,.87),point((j+.68)/22,.884),.0033,'twine',4)
        for u in (0,1):
            b.cord([point(u,i/22) for i in range(23)],.004,'twine',4)
        b.cord([point(i/30,1) for i in range(31)],.004,'cane' if k=='sisal' else 'raw',4)
        for u,h,dx in frays:
            q=point(u,1)
            b.cord([q,q+V((dx*.33,-.007,-h*.48)),q+V((dx+.018*wind,.002,-h))],.0026,'twine',3)
        return b
    ob=make(0).done('frayed_towel' if stripe else 'packing_cloth',p,(0,0,yaw),parent)
    if animated:
        ob.shape_key_add(name='Lay')
        ob.data.shape_keys.name=P+'cloth'
        sh=ob.shape_key_add(name='Rippling')
        sh.data.foreach_set('co',[x for pt in make(1).v for x in pt])
        for f,v in [(1,.04),(20,.16),(32,.897),(39,.532),(45,.68),(57,.048),(69,.227),(81,.04),(97,.979),(105,.543),(115,.04),(120,.07)]:
            sh.value=v; sh.keyframe_insert(data_path='value',frame=f)
        ob.data.shape_keys.animation_data.action.name=P+'gust_on_'+k
    return ob

def packing():
    for a in SACKS:sack(*a)
    cover((-.713,-.593,.192),.022,.316,.147,.399,'rag',deck,True,True)
    cover((6.792,-2.887,G+.512),-.086,.371,.369,.298,'sisal')
    cover((8.262,-3.551,G+.511),.041,.52,.384,.319,'sisal',animated=True)
    cover((9.491,-1.629,G+.511),.081,.417,.346,.36,'raw')

def parcel(p,rot,size,split=False):
    b=Batch()
    k=pick(['kraft','paper','kraft','kraft'])
    b.box((0,0,.038),(.176,.122,.076),k,.013)
    # Folded under at both ends.
    for s in [-1,1]:
        b.box((s*.085,0,.036),(.005,.088,.046),k,.001,(s*.087,0,0))
        for j in [-1,1]:
            b.beam((s*.087,j*.042,.069),(s*.089,j*.005,.038),.008,.003,'twine')
        b.cord([(s*.042,.047,0),(s*.042,.061,.013),(s*.042,.061,.069),(s*.041,.046,.078),(s*.04,-.053,.078),(s*.039,-.062,.064),(s*.038,-.062,.01),(s*.04,-.045,.0)],.0025,'cane',4)
    b.box((0,-.011,.078),(.167,.043,.003),k,rot=(0,0,-.038))
    if split:
        grid(b,lambda u,v:(.065*(u-.5),.029-v*.048,.081+v*.042+U(-.004,.004)),5,3,k)
        b.box((0,.009,.081),(.051,.025,.001),'wood3')
    b.done('parcel',p,rot,None,size)

def parcels():
    b=Batch()
    # In the shadow underneath, the wrapped packs rest on a layer of old sacking.
    b.box((8.127,-2.674,G+.121),(.469,.311,.231),'sisal',.009,(0,0,-.19))
    b.done('lining')
    for j in range(N_PARCEL):
        if j<6:
            p=(7.969+.16*(j%3),-2.738+.13*(j//3),G+.237)
        elif j<12:
            p=(9.006+.17*(j%2),-3.432,G+.798+(j-6)//2*.071)
        elif j<16:
            p=(7.418,-1.436,G+.471+(j-12)*.074)
        else:
            p=(8.727+.151*(j%2),-1.519,G+.856+(j-16)//2*.064)
        parcel(p,(0,0,U(-.123,.152)),U(.836,.886) if j<6 else U(.919,.988),j%3==0)
# --- Cut specimen and orchard trimmings --------------------------------

def cut_pomelo(p,rot,r=.08):
    # The seller's knife has pulled some of the carpels out of shape.
    # Keep separate sacs, ragged pith, and deep native shadows at the core.
    b=Batch()
    material('juice',(.77,.144,.052),.213,0,'peel')
    material('membrane',(.836,.564,.281),.339,0,'peel')
    material('seed',(.76,.608,.365),.32,0,'reed')
    rng=random.Random(763)
    def polar(a,f,z):
        rad=r*f*(1+.029*sin(3*a)+.016*cos(7*a+.5))
        return V((rad*cos(a),rad*sin(a),z+.0017*sin(a*5)*f))
    rows=[ [polar(tau*i/40,f,z+rng.uniform(-.001,.001)) for i in range(40)] for f,z in
           [(.165,-.07),(.57,-.051),(.864,-.035),(1,-.009),(.99,-.001),(.938,.001),(.82,.0005),(.676,-.005),(.075,-.011)] ]
    b.rings(rows,['lime','pomelo','pomelo','lime','pith','paper','paper','membrane'])
    angles=[tau*j/11+.07*sin(4.89*j) for j in range(11)]+[tau]
    for j,a in enumerate(angles[:-1]):
        delta=angles[j+1]-a
        rad=rng.uniform(.682,.795)
        def point(t,u):
            f=(.089+(.05 if j==6 else 0))*(1-t)+(rad+.058*sin(pi*u))*t
            theta=a+delta*(.068+.865*u)+.045*sin(pi*t)*sin(j)
            z=-.002+.009*sin(pi*t)**.53*sin(pi*u)**.46+.002*cos(a*3)*t
            if j==6:z-=.005*t
            return polar(theta,f,z)
        grid(b,point,7,6,lambda i,l:rng.choice(['juice','juice','flesh','pulp']) if i not in (1,7) else 'flesh')
        b.cord([polar(a+.035*sin(pi*i/5)*sin(j),.072+.139*i,.0008) for i in range(6)],.0018,'membrane',4)
        for l in range(rng.randint(4,9)):
            v=rng.uniform(.15,.83); u=rng.uniform(.14,.659)
            b.rod(point(u,v),point(u+.197,v+.051),rng.uniform(.0013,.0024),rng.choice(['flesh','juice','pulp']),5,.0008)
        if j in (2,4,5,8):
            b.rod(point(.12,.6)+V((0,0,.003)),point(.392,.52)+V((0,0,.003)),.0035,'seed',6,.0012)
    b.cord([polar(a,.066,-.003) for a in angles],.003,'pith',5)
    b.done('pomelo_sample',p,rot,deck)

def citrus_sprig(b,p,d,n):
    p=V(p); d=V(d)
    b.rod(p,p+d,.0037,'rind',5,.002)
    for j in range(n):
        v=V((U(.056,.112)*(-1 if d.x<0 else 1),U(-.067,.053),U(-.088,.057)))
        if j==0:v.x*=-.37
        leaf(b,p+d*((j+1)/n),v,U(.012,.029),pick(['sprig','leaf','leaf','rind']),.022,U(-1.26,.76),.018)

def orchard():
    material('flesh',(.916,.346,.123),.26,0,'peel')
    material('pulp',(.922,.49,.178),.34,0,'peel')
    cut_pomelo((.152,-.511,.284),(1.264,-.183,-.389))
    b=Batch()
    # Nest under the display sample, folded from the original padding.
    b.box((.15,-.483,.146),(.126,.072,.133),'sisal',.016,(.035,.04,.086))
    leaf(b,(.15,-.485,.201),(-.126,-.067,-.02),.034,'leaf',.027,.23)
    leaf(b,(.15,-.485,.201),(.136,-.041,-.023),.03,'sprig',.025,-.31)
    # Twigs cut with the fruit are still threaded into the pile.
    for p,d,n in [((-.419,-.146,.410),(-.093,-.03,.071),4),((-.185,-.33,.314),(.096,-.07,.064),6),
                  ((-.46,-.381,.245),(-.071,-.073,.051),3),((.586,-.236,.423),(.081,-.031,.064),5),
                  ((.345,-.357,.308),(-.076,-.043,.064),4),((-.911,-.254,.28),(-.067,-.081,.063),4),
                  ((.731,-.162,.253),(.051,-.148,.039),4),((-.033,-.075,.337),(.096,-.051,.058),3)]:
        citrus_sprig(b,p,d,n)
    # Woven straw stops the fruit from bruising on the dividers.
    for x in [-.629,.139,.819]:
        for i in range(18):
            a=V((x+U(-.019,.019),U(-.503,-.468),U(.118,.189)))
            q=a+V((U(-.063,.063),U(-.054,.038),U(.057,.121)))
            b.cord([a,a.lerp(q,.61)+V((0,0,.024)),q],U(.0019,.0036),pick(['bamboo','cane','rope']),3)
    b.done('picked_with_leaves',parent=deck)

def onions():
    b=Batch()
    for j in range(11):
        p=V((U(-.035,.035),U(-.029,.029),U(-.013,.011)))
        d=V((U(.62,1.0),U(-.42,.009),U(.12,.56))).normalized()
        b.rod(p-d*.121,p,.011,'enamel',7,.006)
        for n in range(2):
            l=U(.189,.309)
            q=p+d*l+V((U(-.035,.031),U(-.071,.033),U(-.11,.019)))
            mid=p.lerp(q,.53)+V((U(-.008,.018),U(-.025,.036),U(.084,.119)))
            path=[]
            for i in range(7):
                u=i/6
                pt=p*(1-u)**2+2*u*(1-u)*mid+u*u*q
                path.append(pt)
            for i in range(6):
                b.rod(path[i],path[i+1],.007-.00075*i,['stalk','sprig','sprig','leaf','leaf','leaf'][i],5,.0064-.00075*i)
    tied(b,(-.001,0,.003),.032,3,(.92,-.33,.22),'verm')
    ob=b.done('scallion_tops',(.067,-.116,.352),parent=lemon)
    for f in range(0,124,4):
        b0=sum(math.exp(-((f-t)/11)**2) for t in (37,96))
        ob.rotation_euler=(0,.075*sin(f*.29)+.048*b0,-.151-.139*b0+.068*sin(f*.194))
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name=P+'scallion_sway'

# --- The cart has survived more than one owner -------------------------

def scrape(b,x,y,z,w,h,k):
    """Splintered patch of the layer below, running with the grain."""
    a=len(b.v)
    for i in range(8):
        t=i/7
        d=h*sin(pi*t)**.46
        c=z+h*.12*sin(3*t)
        b.v.extend([(x+w*(t-.5),y,c-d*U(.14,.65)),(x+w*(t-.5),y,c+d*U(.21,.7))])
        if i:
            q=a+i*2
            b.face((q-2,q,q+1,q-1),k)

def cart_wear():
    b=Batch()
    for j in range(3):
        z=-.042+.083*j
        for h in [-.031,.033]:
            for i in range(14):
                x=U(-1.072,1.07)
                scrape(b,x,-.57937,z+h+U(-.002,.002),U(.019,.14),U(.002,.009),pick(['wood2','wood4','wood3']))
        for i in range(12):
            x=U(-1.066,1.06)
            z0=z+U(-.022,.022)
            for v in range(R.randint(1,4)):
                scrape(b,x+U(-.03,.03),-.57953,z0+U(-.009,.009),U(.012,.082),U(.002,.012),pick(['wood0','wood2','flaked','wood3','wood1']))
    for x in (-1.093,-.51,.37,1.083):
        for z in [-.03,.049,.129]:
            b.rod((x,-.593,z),(x,-.594,z),.016,'gold',10)
            b.hoop((x,-.597,z),.011,.0022,'iron',10,4,(0,1,0))
            b.rod((x-.004,-.607,z-.003),(x+.004,-.607,z+.003),.0019,'iron',4)
            for s in [-1,1]:
                # Ferric trails below damp nail heads
                dx=x+s*.027
                a=len(b.v)
                b.v.extend([(dx-.006,-.57982,z+.013),(dx+.006,-.57982,z+.011),
                            (dx+.002,-.57982,z-U(.017,.034)),(dx-.003,-.57982,z-.013)])
                b.face((a,a+3,a+2,a+1),'wood0')
    # An old bicycle reflector and the half of the body latch that's left.
    b.box((.956,-.588,.027),(.146,.014,.052),'old',.004,(0,.056,0))
    for x in [.903,1.013]:
        b.rod((x,-.597,.028),(x,-.603,.028),.007,'tin',6)
    b.rod((.953,-.596,.029),(.953,-.613,.029),.037,'tin',16)
    b.rod((.953,-.614,.029),(.953,-.62,.029),.028,'redink',14)
    b.hoop((.953,-.62,.029),.029,.003,'steel',18,4,(0,1,0))
    for i in range(5):
        x=.953+(i-2)*.008
        b.rod((x,-.621,.013),(x,-.621,.045),.002,'verm',4)
    b.box((-.386,-.593,-.057),(.052,.024,.068),'iron',.004,(0,.114,0))
    b.hoop((-.382,-.613,-.094),.023,.005,'tin',16,5,(0,1,0))
    b.box((-.349,-.616,-.118),(.085,.014,.031),'old',.002,(0,.486,0))
    b.rod((-.382,-.618,-.096),(-.382,-.631,-.096),.009,'steel')
    # Tilted cleats for the apron ties, with conspicuously nonparallel pegs.
    for j,x in enumerate([-.992,-.451,.827]):
        d=V(([-.028,.007,.034][j],-.041,U(.002,.044)))
        a=V((x,-.573,.142))
        b.rod(a,a+d,.006,'old')
        b.rod(a+d*.926,a+d*1.032,.012,'tin',8)
        b.cord([a+d*.9,a+d*.8+V((.037,.002,-.011)),a+d*.83+V((.026,-.008,-.045)),a+d*.94],.004,'twine')
    b.done('scratches_latch_and_reflector',parent=deck)

def rope_coil():
    b=Batch()
    for j in range(6):
        pts=[]
        h=U(.107,.154)
        w=U(.045,.074)
        for i in range(24):
            a=tau*i/24
            pts.append((w*sin(a)+.012*sin(2*a+j),-.007*j+.006*cos(a*2+j),h*(cos(a)-1)+.004*sin(a*3+j)))
        b.cord(pts,.0067,pick(['rope','twine','cane']),6,True)
    for j in range(4):
        b.hoop((0,-.018,-.043-.009*j),.06,.005,'cane',16,5)
    b.cord([(0,-.027,-.061),(-.07,-.032,-.104),(-.096,-.042,-.216),(-.074,-.049,-.312),(-.097,-.041,-.371)],.006,'rope',6)
    for j in range(6):
        b.rod((-.097,-.041,-.368),(-.102+U(-.012,.012),-.043+U(-.012,.013),U(-.392,-.416)),.0021,'twine',4)
    o=put('rope_loop',None,(.759,-.616,.172),parent=deck)
    b.done('rope_hank',parent=o,scale=(.9,.9,.81))
    gust_swing(o,.117,33,1.8)

def wheel_repairs():
    b=Batch()
    # Scarred rim, broken remnants of white tyre paint and a brass spoke key.
    for i in range(28):
        a=U(0,tau)
        L=U(.019,.267)
        r=U(.362,.379)
        y=-sqrt(max(0,.03**2-(r-.372)**2))-.0005
        b.cord([(r*sin(a+L*j/5),y,r*cos(a+L*j/5)) for j in range(6)],U(.001,.003),pick(['old','cane','tin']),4)
    for j in range(8):
        a=j*tau/8
        b.rod((.047*sin(a),-.07,.047*cos(a)),(.047*sin(a),-.083,.047*cos(a)),.005,'steel',6)
    b.hoop((0,-.078,0),.054,.003,'old',20,5,(0,1,0))
    b.rod((-.009,-.122,.017),(.009,-.122,-.016),.0025,'iron',6)
    # Splint a repaired spoke with a short brass tube.
    x0=V((.054*sin(2.44),-.062,.054*cos(2.44)))
    x1=V((.334*sin(1.81),-.007,.334*cos(1.81)))
    b.rod(x0,x1,.003,'old',5)
    b.rod(x0.lerp(x1,.72),x0.lerp(x1,.84),.008,'brass',7)
    # The axle and the wheel use independent local frames.
    c=V((7.54,-2.53,G+.402))+Euler((0,0,TILT[2])).to_matrix()@V((0,-.652,0))
    b.done('front_wheel_detail',c,(0,0,TILT[2]))

# --- A paid-for order waiting to be taken home -------------------------

def string_bag():
    """A cotton shopping net hung behind the hem. Its knot rows draw in
    towards two stiff handles and the knotted tail at the bottom."""
    anchor=canopy(14,.0,.709)-V((0,0,.014))
    b=Batch()
    d=rim(14).normalized()
    tied(b,anchor,.018,5,d)
    b.cord([anchor,anchor+V((.012,0,-.042)),anchor+V((-.014,0,-.067)),anchor+V((-.033,0,-.049)),anchor+V((-.026,0,-.026))],.0043,'tin',6)
    b.done('net_hook',SHADE)
    pivot=put('shopping_net',None,V(SHADE)+anchor+V((-.012,0,-.061)))
    b=Batch()
    b.cord([(.007,0,.008),(.016,0,-.056),(.008,.003,-.117),(.013,0,-.153)],.0053,'twine')
    # Two tied handles, the second slips back a little.
    for sign in (-1,1):
        b.cord([(.112*cos(pi*j/20),sign*.046-.046*sign*sin(pi*j/20),-.362+.221*sin(pi*j/20)) for j in range(21)],.0072,'rope',6)
    tied(b,(.001,0,-.158),.018,4,mat='verm')
    b.rod((-.039,-.018,-.177),(.047,-.018,-.171),.008,'cane')
    levels=[(.114,.054,-.357),(.129,.065,-.413),(.13,.083,-.47),(.122,.097,-.529),
            (.124,.116,-.596),(.123,.121,-.647),(.101,.091,-.705),(.059,.054,-.739),(.007,.006,-.755)]
    def uv(j,k):
        a=tau*(k+.51*(j%2))/12
        x,y,z=levels[j]
        return V((x*cos(a),y*sin(a),z+.005*sin(3*a+1.79*j)+.017*cos(2*a)*(1-j/8)))
    for k in range(12):
        for delta in (-1,1):
            pts=[uv(j,k+(delta*j//2)) for j in range(len(levels))]
            b.cord(pts,.00354,'cotton',4)
        for j in range(1,len(levels)-1):
            q=uv(j,k)
            b.rod(q-V((.002,0,.004)),q+V((.002,0,.004)),.0055,'rope',5)
    b.cord([uv(0,k) for k in range(12)],.0054,'cane',5,True)
    for sign in (-1,1):
        for s in (-1,1):
            b.rod((sign*.112,s*.046,-.362),uv(0,0 if sign>0 else 6),.005,'twine')
    b.rod((0,0,-.739),(0,0,-.765),.011,'rope')
    b.done('net_and_handles',parent=pivot)
    # Squat pyramid of tangerines settled into the cotton net.
    for n,r,z in NET_ROWS:
        for j in range(n):
            a=tau*j/n+.473*n
            fruit('mandarin',(r*cos(a),r*sin(a),z+U(-.008,.008)),pivot,size=U(.94,1.023))
    gust_swing(pivot,.115,45.5,-2.19)

# --- Weighing and making change ---------------------------------------

def printed_scrap(name,fun,parent,cols,rows,wind=0):
    """A cut rectangle of newsprint used for wrapping. Type is less
    than a pixel tall in S1, but gutters, rules and headlines survive."""
    b=Batch()
    grid(b,fun,14,18,'paper')
    def block(x,y,w,h,k='iron'):
        a=len(b.v)
        for u,v in [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]:
            p=V(fun(u,v))
            # Offset toward the printed face.
            n=(V(fun(u+.001,v))-p).cross(V(fun(u,v+.001))-p).normalized()
            b.v.append(p+n*.0014)
        b.face((a,a+1,a+2,a+3),k)
    for i in range(cols):
        x=.08+.86*i/cols
        if i:
            for j in range(9):
                block(x-.026,.06+j*.094,.006,.096,'ink')
        for j in range(rows):
            y=.08+.824*j/rows
            if j in (int(.66*rows),int(.66*rows)+1) and i%2==0:
                for k in range(5):
                    block(x+k*.142/cols,y,.11/cols,.69/rows,'ink')
                continue
            dx=.775/cols*U(.64,1.01)
            for k in range(5):
                block(x+dx*k/5,y,U(.62,.98)*dx/5,U(.23,.43)/rows,pick(['type','type','type','iron']))
    for j in range(8):
        block(.054+j*.11,.942,.111,.012,'redink')
        block(.054+j*.11,.93,.111,.005,'iron')
    for u in (0,1):
        b.cord([fun(u,v/18) for v in range(19)],.0014,'kraft',3)
    ob=b.done(name,parent=parent)
    if wind:
        ob.shape_key_add(name='Fold')
        ob.data.shape_keys.name=P+name
        sh=ob.shape_key_add(name='Page')
        for i,p in enumerate(b.v):
            dx=wind(p)
            sh.data[i].co=V(p)+V(dx)
        for f,v in [(1,.31),(11,.05),(19,.18),(26,.36),(32,.89),(37,.42),(41,.93),
                    (48,.23),(65,.076),(74,.23),(81,.09),(92,1),(97,.39),(102,.65),(112,.11),(120,.23)]:
            sh.value=v;sh.keyframe_insert(data_path='value',frame=f)
        ob.data.shape_keys.animation_data.action.name=P+'page_'+name

def pan_scrap(pan):
    def fun(u,v):
        x=(u-.5)*.271
        y=(v-.5)*.221
        h=2.5*x*x+2.9*y*y+.021*sin(v*8+u*2)*(u-.5)+.054*max(0,u-.63)+.06*max(0,v-.6)
        return (x,y,-.425+h)
    def fold(p):
        return (.01*max(0,p[0]*8)**2,.0,.042*max(0,p[1]*10)**3)
    printed_scrap('lining_in_pan',fun,pan,3,16,fold)

def wrapper():
    def fun(u,v):
        x=-.119+.187*(u-.5)+.047*v
        y=-.22+.012*sin(9*u+v)-.038*v+.095*max(0,4*v-3)
        z=.347-.144*(1-v)+.048*(u-.5)+.011*sin(13*v)-.025*max(0,4*v-3)
        return (x,y,z)
    def fold(p):
        return (.024*max(0,(.321-p[2])*7)**2,-.041*max(0,(.321-p[2])*7)**2,.007*max(0,(.321-p[2])*7)**2)
    printed_scrap('paper_in_crate',fun,lemon,3,15,fold)

def notebook(parent,h):
    b=Batch()
    # String-bound sales ledger, pencil cut down to a stub.
    b.box((0,0,.004),(.124,.098,.008),'maroon',.002)
    for i,k in enumerate(['kraft','paper','raw','paper','blue']):
        b.box((0,0,.009+i*.003),(.122,.097,.003),k,.0005,(0,0,i*.006))
    for i in range(5):
        b.hoop((-.054,i*.017-.033,.01),.012,.0018,'twine',10,4,(0,1,0))
    b.box((.004,.003,.022),(.067,.034,.002),'paper')
    for i in range(4):
        b.box((.005,.013-.007*i,.0234),(.047,.002,.001),'iron')
    b.rod((-.029,-.026,.026),(.053,-.017,.026),.005,'verm',6)
    b.rod((.053,-.017,.026),(.069,-.014,.026),.005,'bamboo',6,.0008)
    b.done('daybook_and_pencil',(-.088,.065,h),(0,0,-.117),parent)

def decorate_mug(b):
    # Screen-printed peony on a chipped enamel cup.
    def p(u,v):
        a=u/.047-.04
        r=.0455+.003*v/.108
        return V((r*sin(a),-r*cos(a),v))
    for i in range(8):
        a=i*tau/8
        c=p(.012*cos(a),.078+.011*sin(a))
        b.rod(c,c+V((.0005,-.001,0)),.008,'verm',6)
    b.rod(p(0,.078),p(0,.078)+V((0,-.0015,0)),.0073,'orange',8)
    b.cord([p(0,.067),p(.008,.058),p(.011,.043)],.0025,'leaf',4)
    for s in (-1,1):
        b.rod(p(.01,.053),p(.009+s*.016,.064),.004,'jade',6,.001)
    b.rod((-.004,0,.059),(-.073,.014,.172),.0034,'steel',6,.005)
    b.rod((-.066,.013,.164),(-.081,.015,.182),.0054,'steel',7,.004)

def woven_base(b,r):
    # Crossing split reeds visible inside the upended baskets.
    inc=r*.1335
    for j in range(-7,8):
        for side in (-1,1):
            def point(u,v):
                x=inc*(j+u*.917-.459)
                y=sqrt(max(0,r*r-x*x))*(v*2-1)
                z=.021+side*.003*cos(pi*y/inc+j*pi)
                return (x,y,z) if side>0 else (y,x,z)
            grid(b,point,1,16,'bamboo' if (j+side)%3==0 else 'cane',True)
    b.hoop((0,0,.023),r-.006,.007,'cane',32,5)

# --- Residual water, no continuing rain -------------------------------

def wet_edges():
    m=material('water',(.905,.928,.964),.066)
    p=craft.principled(m)
    p.inputs['IOR'].default_value=1.333
    p.inputs['Transmission Weight'].default_value=.938
    for k in ('lemon','rubber','maroon','navy','jade','sea','wood1','wood3',
              'iron','gold','tin','bamboo','sprig','leaf','stalk','rind'):
        m=M[k]; nt=m.node_tree; p=craft.principled(m)
        n=nt.nodes.new('ShaderNodeNewGeometry')
        xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(n.outputs['Normal'],xyz.inputs[0])
        noise=craft._noise(nt,9,3,coords=nt.nodes.new('ShaderNodeTexCoord').outputs['Object'])
        pooling=craft._math(nt,'ADD',.28,craft._math(nt,'MULTIPLY',xyz.outputs['Z'],.7),clamp=True)
        mask=craft._math(nt,'MULTIPLY',pooling,
                       craft._math(nt,'MULTIPLY',6,craft._math(nt,'SUBTRACT',noise.outputs[0],.39),clamp=True),clamp=True)
        nt.links.new(mask,p.inputs['Coat Weight'])
        p.inputs['Coat Roughness'].default_value=.127
    b=Batch()
    for i in (8,15):
        q=rim(i)+rim(i).normalized()*.032
        b.lathe(q,[(.002,-.023),(.005,-.02),(.005,-.016),(.003,-.009),(.003,0)],'water',7)
    b.done('horn_drips',SHADE)
    b=Batch()
    for i in range(26):
        r=U(.0019,.0047)
        q=V((U(-.23,.23),-.2045,U(.261,.286)))
        b.lathe(q,[(.4*r,-r),(.98*r,-.38*r),(.93*r,.34*r),(.33*r,1.35*r)],'water',6)
    b.done('crate_condensation',parent=lemon)

def last_drips(bases):
    # Release twice from a low scallop above the paving between crate
    # and basket. Harvest local key shapes, so start points follow the seam.
    p0=V(bases[0])
    p1=V(bases[-1])
    data=Batch()
    data.lathe(ZERO,[(.001,-.007),(.004,-.005),(.0048,-.001),(.0038,.004),(.001,.01)],'water',8)
    me=data.mesh('tear_drop')
    for f,force in ((13,.42),(79,.43)):
        start=V(SHADE)+p0.lerp(p1,force)-V((0,0,.006))
        drop=put('from_scallop',me,start)
        def key(t,p,scale,angle=0):
            drop.location=p+OFFSET
            drop.scale=scale
            drop.rotation_euler=(0,angle,0)
            for path in ('location','scale','rotation_euler'):
                drop.keyframe_insert(data_path=path,frame=t)
        key(f-2,start,(0,0,0))
        key(f-1,start,(.61,.63,.59))
        for j in range(18):
            t=j/24
            p=start+V((.073*t,-.038*t,-4.9*t*t))
            if p.z<G+.049:
                key(f+j,V((p.x,p.y,G+.002)),(0,0,0))
                break
            key(f+j,p,(1,1,1+.161*j),-.024)
        drop.animation_data.action.name=P+'hem_to_paving'
        for fc in drop.animation_data.action.fcurves:
            for pt in fc.keyframe_points:pt.interpolation='LINEAR'

# --- The narrow ledge behind the oranges ------------------------------

def flask():
    """Bamboo-insulated vacuum flask with a painted steel jacket, wire
    bail and inverted aluminium cup on a salvaged wooden riser."""
    b=Batch()
    b.box((0,0,.017),(.277,.249,.034),'wood5',.004)
    b.box((0,0,.152),(.277,.249,.025),'wood2',.003)
    for s in [-1,1]:
        b.box((.116*s,0,.087),(.027,.239,.126),'wood1',.004)
        for y in [-.088,.093]:
            b.rod((.116*s,y,.163),(.116*s,y,.166),.006,'iron')
    b.done('flask_stand',(-.926,.346,0),(0,0,.022),deck)
    material('flask',(.28,.483,.348),.371,0,'dirt')
    b=Batch()
    b.lathe(ZERO,[(.081,0),(.092,.009),(.093,.027),(.087,.031),(.086,.291),(.088,.298),(.09,.315),(.084,.327),(.062,.349),(.049,.354),(.049,.367),(.044,.389)],['tin','iron','tin','flask','old','steel','tin','flask','enamel','tin','cane'],28)
    b.lathe(ZERO,[(.06,.354),(.062,.359),(.06,.399),(.055,.404)],['navy','steel','tin'],24)
    for z in (.042,.048,.261,.281):
        b.hoop((0,0,z),.086,.0029,'old',24,4)
    for s in [-1,1]:
        b.rod((s*.085,0,.259),(s*.097,0,.259),.015,'old')
        b.rod((s*.097,0,.259),(s*.101,0,.259),.009,'steel')
    b.cord([(.097*cos(j*pi/20),-.089*sin(pi*j/20),.259-.103*sin(pi*j/20)) for j in range(21)],.0041,'tin')
    b.rod((-.044,-.083,.165),(.043,-.083,.165),.011,'wood5')
    b.cord([(0,.082,.238),(0,.124,.235),(0,.143,.211),(0,.14,.103),(0,.084,.084)],.012,'cane',7)
    # Red blossom decal and two leaves.
    for i in range(7):
        a=tau*i/7
        p=V((.019*cos(a),-.084,.203+.018*sin(a)))
        b.rod(p,p-V((0,.005,0)),.012,'verm',8)
    b.rod((0,-.084,.204),(0,-.09,.204),.012,'brass')
    b.rod((0,-.086,.178),(-.041,-.08,.156),.009,'leaf',5,.001)
    b.rod((0,-.086,.174),(.03,-.08,.153),.009,'leaf',5,.001)
    b.done('vacuum_flask',(-.949,.345,.164),(0,0,-.376),deck)

def behind_counter():
    b=Batch()
    b.box((.0,0,.062),(.265,.158,.122),'maroon',.011)
    b.box((.0,0,.124),(.274,.166,.023),'old',.006)
    b.box((.0,0,.134),(.267,.158,.013),'verm',.006)
    b.box((.0,.081,.095),(.048,.012,.061),'iron',.002)
    b.hoop((0,.092,.086),.019,.004,'brass',12,4,(0,1,0))
    b.box((0,.091,.054),(.043,.019,.034),'gold',.003)
    b.rod((0,.102,.053),(0,.106,.053),.005,'iron')
    b.done('cash_tin',(-.491,.37,-.002),(0,0,.054),deck)
    b=Batch()
    for j in range(9):
        a=U(-.06,.06)
        b.box((.003*sin(j),-.002*j,.003+j*.005),(.292,.117,.0047),'kraft' if j%3 else 'paper',.001,(0,0,a))
    b.cord([(-.066,-.07,.021),(-.066,-.067,.048),(-.059,.043,.046),(-.064,.063,.03)],.003,'twine')
    b.box((.026,0,.05),(.172,.02,.008),'steel',.002,(0,0,.116))
    b.box((-.067,-.009,.051),(.093,.022,.017),'wood5',.004,(0,0,.116))
    for x in (-.094,-.043):
        b.rod((x,-.006,.059),(x,-.006,.061),.004,'steel',6)
    b.done('parcelling_knife',(-.147,.39,-.0014),(0,0,-.044),deck)
    b=Batch()
    for j in range(3):
        p=(.047*cos(j*2.07),.047*sin(j*2.07),0)
        b.lathe(p,[(.032,.0),(.035,.13),(.032,.148),(.014,.18),(.014,.225),(.015,.231)],['jade','jade','jade','jade','old'],14)
        b.hoop(V(p)+V((0,0,.117)),.036,.002,'twine',12,4)
    b.done('deposit_bottles',(.93,.424,.178),(0,0,.23),deck,.896)

# Details near the kerb

def waiting_stock():
    b=Batch()
    # Last two windfalls are still attached to their short stem.
    p=V((7.833,-3.649,G+.084))
    for x,y in [(7.877,-3.605),(7.801,-3.699)]:
        b.rod((x,y,G+.068),p,.0033,'rind',5)
    b.rod(p,p+V((-.065,-.01,.043)),.004,'wood0',6)
    leaf(b,p+V((-.042,.0,.033)),(-.111,-.057,-.077),.022,'leaf',.014,-.35,.03)
    leaf(b,p+V((-.036,0,.029)),(-.026,-.062,-.036),.019,'dry',.011,-.54,.013)
    leaf(b,p+V((-.058,-.008,.039)),(-.083,.042,-.021),.025,'sprig',.016,.74,.008)
    b.done('windfall')
    b=Batch()
    # Loose leaves threaded over the full basket lips.
    for x,y,z,yaw in [(8.233,-3.426,.83,-1.64),(6.092,-2.668,.506,-2.41)]:
        c=V((x,y,z))
        for j in range(7):
            a=yaw+j*.149
            pos=c+V((.129*cos(a),.129*sin(a),.048))
            prob=U(.085,.128)
            side=V((prob*cos(a-.21),prob*sin(a-.21),U(-.032,.007)))
            leaf(b,pos,side,U(.016,.025),pick(['dry','leaf','leaf','sprig']),.026,U(-.99,1.1),.076)
            b.rod(c+V((0,0,.03)),pos,.002,'dry',4)
    b.done('leaves_over_rim')
    # Wire side repair and last grower's stamp in the moulding.
    b=Batch()
    for s in [-1,1]:
        a=V((s*.187,-.203,.159))
        for j in range(3):
            q=a+V((.014*j*s,.0,-.046*j))
            b.cord([q+V((0,.026,.013)),q+V((-.003,0,.008)),q+V((.014,-.001,-.005)),q+V((.016,.026,-.011))],.0024,'old',4)
    b.box((.16,-.193,.272),(.107,.003,.022),'kraft')
    ink(b,'17',(.156,-.196,.271),.043,.016,'redink',.0025)
    b.done('crate_wire_repairs',parent=lemon)
    # One short chock wedged beneath the off-centre front tyre.
    b=Batch()
    b.v=[(.084,-.066,0),(.325,-.066,0),(.325,-.066,.101),(.261,-.066,.088),
         (.084,.066,0),(.325,.066,0),(.325,.066,.101),(.261,.066,.088)]
    for q in [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]:
        b.face(q,'wood2')
    b.box((.285,0,.042),(.027,.144,.084),'old',.002,(0,.111,0))
    b.rod((.285,-.066,.045),(.285,-.082,.045),.009,'tin')
    b.hoop((.326,0,.06),.02,.004,'iron',14,4,(0,1,0))
    b.cord([(.339,0,.06),(.378,-.033,.026),(.371,-.061,.006),(.314,-.084,.008),(.308,-.101,.007),(.369,-.122,.005)],.005,'cane')
    b.done('tyre_chock',(7.503,-3.177,G),(0,0,.094))

def hand_broom():
    # Bound sorghum brush left upright in the pail at the end of the cart.
    b=Batch()
    b.rod((.066,.044,.0),(-.067,-.111,.447),.018,'cane',9)
    c=V((-.067,-.111,.447))
    for i in range(47):
        a=tau*i/47
        q=c+V((.028*cos(a),.025*sin(a),-.093))
        d=V((U(-.158,.078),U(-.107,.033),U(.236,.31)))
        b.cord([q,c+V((.021*cos(a),.022*sin(a),0)),c+d*.518,c+d],U(.003,.006),pick(['cane','dry','bamboo','rope']),4)
    tied(b,c,.036,5,mat='verm')
    b.done('whisk',(8.802,-2.929,G+.023),(0,0,-.056),scale=(.93,.9,.854))

def darning(cov,i):
    """Narrow lap seams and a closed split on a loaded front gore.
    All these points are deformed along with the canopy."""
    def seam(u,v,d=.005):
        return canopy(i,u,v)+V((0,0,d))
    if i in (8,9,10,11,12,13,14):
        # Tiny alternating stitches disappear as they run towards the crown.
        for j in range(18):
            t=.322+.035*j
            cov.rod(seam(.026,t),seam(.023,t+.018),.0023,'twine',4)
        for j in range(11):
            u=.09+j*.071
            cov.rod(seam(u,.974),seam(u+.046,.972),.0021,'twine',4)
    if i==12:
        def line(t,u=0,h=.0052):
            return seam(.435+.149*t+.014*sin(t*8)+u,.563+.297*t,h)
        cov.cord([line(j/22) for j in range(23)],.0049,'ox',5)
        for j in range(11):
            t=.054+j*.086
            q=line(t,-.032,.008)
            r=line(t+.019,.026+.007*sin(2.88*j),.008)
            cov.cord([q,q.lerp(r,.47)+V((0,0,.002)),r],.0028,'ecru',4)
        cov.cord([line(.985),line(1,-.031),line(.981,-.067),line(.951,-.028),line(.978,.019)],.0034,'twine',4)
    if i==9:
        for j in range(7):
            p=seam(.645+.018*j,.743+.017*sin(j),.006)
            q=seam(.651+.018*j,.767+.018*sin(j),.006)
            cov.rod(p,q,.003,'maroon',4)

def final_surfaces():
    # Scale the peel speckling in metres across the linked variants.
    for key in ('pomelo','lime','pear','nashi','plantain','ripe','satsuma','mandarin','orange'):
        m=M[key]; nt=m.node_tree; p=craft.principled(m)
        tc=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        fleck=craft._noise(nt,116,2.4,coords=tc).outputs[0]
        strength=.666 if key in ('plantain','ripe','pear','nashi') else .722
        mask=craft._math(nt,'MULTIPLY',5.26,craft._math(nt,'SUBTRACT',fleck,strength),clamp=True)
        old=craft._source(nt,p.inputs['Base Color'])
        nt.links.new(craft._mix_color(nt,mask,old,(.093,.051,.024)),p.inputs['Base Color'])
        if key in ('mandarin','orange','satsuma','lime','pomelo','nashi','pear'):
            # Green shoulders feather into ripe rind. A field in local
            # coordinates turns with each individual fruit.
            hue=nt.nodes.new('ShaderNodeObjectInfo').outputs['Random']
            side=nt.nodes.new('ShaderNodeVectorMath')
            side.operation='DOT_PRODUCT'
            nt.links.new(tc,side.inputs[0])
            side.inputs[1].default_value=(2.8,-4.8,5.3)
            patch=craft._math(nt,'ADD',side.outputs['Value'],craft._math(nt,'MULTIPLY',fleck,.57))
            mask=craft._math(nt,'MULTIPLY',craft._math(nt,'GREATER_THAN',hue,.693),
                            craft._math(nt,'MULTIPLY',3.66,craft._math(nt,'SUBTRACT',patch,.394),clamp=True))
            color=craft._source(nt,p.inputs['Base Color'])
            nt.links.new(craft._mix_color(nt,mask,color,(.302,.378,.034)),p.inputs['Base Color'])
        p.inputs['Coat Weight'].default_value=.063
        p.inputs['Coat Roughness'].default_value=.165
    for key in ('raw','rust','faded','ecru','ox','patch'):
        m=M[key];nt=m.node_tree;p=craft.principled(m)
        # The oiled cotton is patchily glossy, except along old dry seams.
        f=craft._noise(nt,14,3).outputs[0]
        mask=craft._math(nt,'MULTIPLY',1.78,craft._math(nt,'SUBTRACT',f,.47),clamp=True)
        nt.links.new(mask,p.inputs['Coat Weight'])
        p.inputs['Coat Roughness'].default_value=.235

# --- Late market: a last order, cut canes and a spill -------------------

def cut_canes():
    # Cut black sugarcane rests against the west bushel in a retired oil tin.
    material('wax_bloom',(.152,.057,.071),.33,.07,'reed')
    material('cane_node',(.35,.261,.147),.52,0,'reed')
    material('wax_green',(.201,.246,.107),.39,0,'reed')
    b=Batch()
    b.lathe(ZERO,[(.066,0),(.074,.005),(.074,.019),(.073,.041),(.074,.055),
                  (.074,.125),(.073,.143),(.073,.198),(.077,.202),(.077,.214),(.07,.216),(.069,.01)],
            ['old','tin','jade','enamel','sea','verm','sea','old','tin','steel','iron'],18)
    for z in (.023,.048,.18):
        b.hoop((0,0,z),.073,.004,'tin',17,4)
    b.cord([(.076*cos(a*pi/12),-.079*sin(a*pi/12),.181-.078*sin(a*pi/12)) for a in range(13)],.003,'old')
    root=b.done('oil_tin',(5.954,-2.966,G))
    for j in range(7):
        b=Batch()
        a=tau*j/6
        d=V((cos(a),sin(a),0)) if j<6 else V((0,0,0))
        side=V((-sin(a),cos(a),0))
        h=[.82,1.009,1.183,1.093,.91,.757,1.127][j]
        n=round(h/.163)
        r=U(.017,.021)
        k='wax_bloom' if j not in (2,5) else 'wax_green'
        def centre(z):
            t=z/h
            return d*(.042+.038*t**2)+side*.006*sin(t*5+j)+V((-.009*t,.024*t,z))
        def ring(rad,z,slope=0):
            return [centre(z)+V((cos(t),sin(t),slope*cos(t-j)))*rad for t in (tau*l/9 for l in range(9))]
        rows=[ring(r,.009)]
        mats=[]
        for m in range(1,n):
            z=h*(m+U(-.12,.09))/n
            rows.extend([ring(r*.95,z-.021),ring(r*1.13,z-.012),ring(r*1.07,z-.003),ring(r,z)])
            mats.extend([k,'cane_node',k,'dry' if m%3 else 'stalk'])
            if m>1:
                p=centre(z-.01)+V((r*.1,-r,0))
                b.rod(p,p+V((.006,-.003,.018)),.005,'cane_node',5,.002)
        rows.extend([ring(.97*r,h-.003,.46),ring(r,h,.46),ring(r*.79,h+.001,.46)])
        b.rings(rows,mats+[k,'dry','pith'])
        b.done('cut_sugarcane',parent=root)
    b=Batch()
    for z,mat in ((.394,'cane'),(.669,'verm')):
        for j in range(3):
            b.cord([(.082*cos(a)-.006,.083*sin(a)+.014,z+.008*j+.011*cos(a+j*.37)) for a in (tau*l/17 for l in range(17))],.0056,mat,4,True)
        for s in (-1,1):
            b.cord([(0,-.069,z),(.014*s,-.08,z+.012),(.022*s,-.084,z-.018),(.037*s,-.087,z-.071+.024*s)],.005,mat,4)
    b.done('cane_bindings',parent=root)

def weighing_order(pan):
    # Three mandarins nest in the scrap of newspaper, with a cut sprig.
    seed=R.getstate()
    R.seed(9307)
    for x,y,z,size in [(-.045,-.018,-.383,1.012),(.044,-.015,-.381,1.064),(-.01,.046,-.345,.978)]:
        fruit('mandarin',(x,y,z),pan,size=size)
    b=Batch()
    b.rod((-.019,.009,-.334),(.068,.008,-.287),.004,'rind',5,.002)
    leaf(b,(.042,.008,-.302),(.087,-.018,-.064),.021,'sprig',.027,-.68,.022)
    leaf(b,(.068,.008,-.287),(-.047,-.017,.054),.015,'leaf',.008,.49)
    b.done('order_on_scale',parent=pan)
    R.setstate(seed)

def grape_spill():
    # Cold bloom on loose rose grapes. Set bottom berries by the paving,
    # then nest the upper layers in the hollows between them.
    for k,c in [('grape',(.238,.046,.088)),('bloom',(.151,.072,.132)),('ruby',(.43,.076,.058))]:
        m=material(k,c,.315,0,'peel')
        p=craft.principled(m)
        p.inputs['Coat Weight'].default_value=.18
        p.inputs['Coat Roughness'].default_value=.24
    berries=[]
    for i,k in enumerate(['grape','bloom','grape','ruby','ruby','bloom']):
        b=Batch()
        r=U(.0136,.016)
        b.lathe(ZERO,[(r*f,z*r) for f,z in [( .38,-1.06),(.842,-.591),(1,.0),(.878,.638),(.32,1.061)]],k,8)
        berries.append(b.mesh('berry'))
    def berry(p):
        ob=put('rose_grape',pick(berries),p,(U(-.5,.5),U(-.95,.95),U(0,6)),scale=U(.91,1.079))
        if p[2]<G+.023:
            m=ob.rotation_euler.to_matrix()
            ob.location.z=G-.00115-min((m@v.co).z for v in ob.data.vertices)*ob.scale.z
    b=Batch()
    origin=V((7.947,-4.011,G))
    def at(i,j,z):
        return origin+V((-.028*i+.004*j,.029*j+.004*i,.015+.0245*z))
    for layer,counts in enumerate([[2,4,5,4,3,3,2,1,1],[2,3,4,3,2,2,1],[1,2,3,2,1],[1,1]]):
        for i,n in enumerate(counts):
            for j in range(n):
                berry(at(i+.41*(layer%2)+U(-.11,.11),j-(n-1)*.5+U(-.09,.09),layer+U(-.055,.081)))
    for x,y in [(7.546,-3.864),(7.622,-3.94),(7.714,-4.057),(7.984,-4.084),(7.666,-3.863)]:
        berry((x,y,G+.015))
    b.cord([at(4,0,1.3),at(2,0,3),at(1,.3,3.7),at(-.8,.4,4.3),at(-1.6,1.1,5.8)],.004,'cane',5)
    for i in (0,1,2,4):
        b.rod(at(i,.1,3.6-.38*i),at(i+.31,-1,1.05),.003,'dry',4)
    # Serrated, battered vine leaf still hanging on the pedicel.
    p=at(-1,.53,4.67)
    for i in range(5):
        a=2.51+i*.47
        l=.089+.034*cos(i-2)
        d=V((l*cos(a),l*sin(a),-.068))
        leaf(b,p,d,.024,'rind' if i%3 else 'dry',.017,-.46,.027)
    b.done('battered_vine')
    # A day's sweepings. Curl of orange peel, wilted leaves and straw.
    b=Batch()
    for x,y,angle,r in [(6.053,-3.49,.5,.036),(5.919,-3.702,1.17,.027),(7.346,-3.828,-1.88,.029)]:
        def strip(u,v):
            a=angle+u*4.728
            return V((x+(r+.015*v)*cos(a),y+(r+.015*v)*sin(a),G+.002+.021*u**2+.005*sin(pi*v)+.007*sin(u*11+v)**2))
        grid(b,strip,13,3,'pith')
        grid(b,lambda u,v:strip(u,v)-V((0,0,.0034)),13,3,'orange')
        for v in (0,1):
            b.cord([strip(i/13,v) for i in range(14)],.0029,'mandarin',4)
    for x,y,a in [(6.084,-3.524,.62),(5.94,-3.348,-1.23),(6.676,-3.876,-1.56),
                  (6.742,-3.986,.53),(7.283,-3.669,-.67),(7.339,-3.543,.66),
                  (7.684,-3.612,-1.8),(7.589,-3.756,2.13),(7.934,-3.783,-.79)]:
        p=V((x,y,G+.003))
        leaf(b,p,(.117*cos(a),.109*sin(a),.006),U(.014,.025),pick(['leaf','dry','rind','sprig']),U(.009,.033),U(-.43,.4),.008)
        for j in range(3):
            q=p+V((U(-.032,.032),U(-.024,.024),0))
            b.rod(q,q+V((U(-.041,.041),U(-.039,.061),U(0,.011))),.0026,pick(['cane','wood4','rind']),4,.0013)
    b.done('market_sweepings')
    R.seed(42994)
    b=Batch()
    for x,y,a in [(5.983,-3.836,.92),(6.67,-3.773,-1.75),(7.303,-3.371,.5),(7.623,-3.696,-2.14)]:
        ob=fruit('mandarin',(x,y,G),rot=(U(-.34,.72),U(-.17,.45),a),size=U(.77,1.076))
        mat=ob.rotation_euler.to_matrix()
        ob.location.z=G-.0014-min((mat@(v.co*ob.scale)).z for v in ob.data.vertices)
    for x,y,a in [(5.947,-3.789,.31),(6.008,-3.928,.81),(6.706,-3.906,1.12),
                  (7.31,-3.892,1.3),(7.292,-3.765,2.42),(7.627,-3.762,-.73),(7.588,-3.659,1.77)]:
        r=U(.028,.052); arc=U(1.07,1.96)
        def torn(u,v):
            t=a+arc*u
            d=r+.022*v*(.8-.41*cos(5*u))
            return V((x+d*cos(t),y+d*sin(t),G+.003+.018*sin(t*2+.9*v)**2))
        grid(b,torn,7,3,pick(['pith','mandarin','orange']))
        for v in (0,1):
            b.cord([torn(i/7,v) for i in range(8)],.0026,'orange',4)
    b.done('peel_curls')


def polish():
    material('pith',(.89,.754,.418),.59,0,'dirt')
    # Aged, polished through the oxide where a pan or a tyre tool rubs.
    for name,c,rough,metal in [('nickel',(.611,.561,.426),.28,.46),
                               ('cotton',(.835,.738,.484),.56,0),
                               ('bronze',(.703,.424,.145),.271,.554),
                               ('mud',(.186,.101,.051),.62,0),
                               ('sunburn',(.254,.073,.014),.57,0),
                               ('scar',(.414,.203,.057),.54,0)]:
        m=material(name,c,rough,metal,'reed')
    m=material('reflector',(.72,.125,.026),.261,.17,'peel')
    craft.principled(m).inputs['Coat Weight'].default_value=.35

def old_rim():
    # Scarred, flaking enamel band runs only along parts of the visible rim.
    b=Batch()
    for i in range(54):
        a=i*tau/54
        if i in (0,1,7,9,10,26,32,36,45,47,52):continue
        arc=U(.029,.115)
        r=U(.345,.348)
        width=U(.003,.01)
        def at(u,v):
            d=r-width*v*(.672+.317*sin(u*14+i))
            return (d*sin(a+arc*u),-.0204,d*cos(a+arc*u))
        grid(b,at,5,1,pick(['cotton','nickel','enamel','tin']))
    for i in range(23):
        a=U(0,tau)
        r=U(.374,.395)
        d=U(.018,.227)
        def at(u,v):
            q=r-.005*v+.003*sin(10*u)
            return (q*sin(a+u*d),-sqrt(max(.00001,.03**2-(q-.372)**2))-.0008,q*cos(a+u*d))
        grid(b,at,7,1,'mud')
    # Pressed metal dust cap and a bent clip on two crossing spokes.
    b.lathe(ZERO,[(.028,.095),(.029,.102),(.022,.12),(.018,.123)],['nickel','old','nickel'],8,(0,-1,0))
    b.hoop((0,-.071,0),.059,.004,'nickel',28,5,(0,1,0))
    wheel=next(o for o in col.objects if o.name.startswith(P+'cartwheel') and o.location.y<0)
    b.done('old_wheel_paint',parent=wheel)
    b=Batch()
    b.box(ZERO,(.031,.013,.104),'nickel',.005)
    b.box((0,-.008,0),(.023,.007,.091),'reflector',.002)
    for i in range(9):
        b.rod((-.009,-.012,.009*(i-4)),(.009,-.012,.009*(i-4)+.003),.0016,'verm',4)
    b.rod((0,.015,0),(0,-.015,0),.005,'tin',6)
    c=V((.202,-.029,.135))
    for j in (5,7):
        a=tau*j/SPOKES
        a0=a+(-1 if j%4 in (0,1) else 1)*.63
        q=V((.054*sin(a0),.062,.054*cos(a0))).lerp(V((.334*sin(a),.007,.334*cos(a))),.68)
        b.rod((0,0,(6-j)*.036),q-c,.0038,'old',4)
    b.done('spoke_clip',c,(0,.0,.0),wheel)

def skin_marks():
    # Place impact marks in the rind itself. Reuse the linked variants
    # and vary the side of each fruit which shows to the camera.
    groups={}
    for ob in col.objects:
        if ob.type!='MESH' or ob.parent!=deck:continue
        kind=ob.name.split('_',1)[-1].split('.')[0]
        if kind not in ('mandarin','pomelo','pear'):continue
        x,y,z=ob.location
        if y>-.186 or z<.208:continue
        groups.setdefault(kind,[]).append(ob)
    for kind,group in groups.items():
        group.sort(key=lambda ob:ob.location.y-.43*ob.location.z)
        for j,ob in enumerate(group):
            if j%3 or j>43:continue
            b=Batch()
            # Surface points on the actual linked 4-sided skin faces.
            n=20 if kind=='pomelo' else 16
            mat=ob.rotation_euler.to_matrix().transposed()
            front=mat@V((U(-.76,.29),-1,U(-.09,.69))).normalized()
            f=max(ob.data.polygons[:n*6],key=lambda poly:poly.normal.dot(front))
            a,c,d,e=[ob.data.vertices[l].co for l in f.vertices]
            def sample(u,v,h):
                return a.lerp(c,u).lerp(e.lerp(d,u),v)+f.normal*h
            tilt=U(.41,.92)
            for k in range(3):
                for i in range(13):
                    t=i*tau/13
                    r=(.45+.039*sin(3*t+j)+.033*sin(5*t-j))*[1,.704,.345][k]
                    b.v.append(sample(.501+r*cos(t),.495+tilt*r*sin(t),.00032+.00011*k))
                if k:b.strip((k-1)*13,k*13,13,'scar' if k==1 else 'sunburn',True)
            b.face(tuple(range(26,39)),'wood0')
            for i in range(4):
                u=U(.06,.94);v=pick([.097,.9])+U(-.06,.06)
                b.rod(sample(u,v,.0001),sample(u,v,.00082),U(.001,.0021),'wood0',5)
            b.done('thumb_bruise',parent=ob)

def unruly_sprigs():
    # Long, recently cut twigs help interrupt the stair-step rows of fruit.
    b=Batch()
    for p,d,n in [((-.355,-.223,.399),(-.109,-.083,.122),5),
                  ((-.052,-.309,.33),(.044,-.086,.115),4),
                  ((.408,-.167,.426),(-.087,-.057,.158),5),
                  ((.612,-.242,.377),(.142,-.129,.145),5),
                  ((.218,-.357,.253),(.016,-.18,.087),4)]:
        citrus_sprig(b,p,d,n)
        tip=V(p)+V(d)
        leaf(b,tip,(math.copysign(.126,d[0]),-.042,-.052),.032,pick(['leaf','rind','sprig']),.022,U(-.9,.04),.071)
    for p in ((-.507,-.423,.225),(-.123,-.438,.222),(.318,-.413,.233),(.673,-.402,.226)):
        x,y,z=p
        end=V((x+.016,-.599,.215))
        b.rod(p,end,.0037,'dry',4)
        for s in (-1,1):
            leaf(b,end,(.085*s,-.044,-.041),.024,pick(['dry','rind','sprig','leaf']),.028,U(-1.1,.76),U(.031,.107))
    ob=b.done('orchard_cuttings',parent=deck)
    # More flexible at thin tips than at woody bases. The two gusts
    # ripple through the clip of leaves a few frames apart.
    ob.shape_key_add(name='Still')
    ob.data.shape_keys.name=P+'leaf_flex'
    for i in (0,1):
        key=ob.shape_key_add(name='Flick_%d'%i)
        for j,p in enumerate(b.v):
            x,y,z=p
            t=max(0,(z-.346)/.249,(-y-.57)/.12)
            phase=21*x+16*y-4*z+pi*i
            key.data[j].co=V(p)+t*V((.028+.013*cos(phase),-.012,.027*sin(phase)))
        for f,a,c in [(1,.02,.15),(15,.06,0),(22,.37,.08),(28,.97,0),(34,0,.94),
                      (41,.75,.13),(48,.01,.4),(58,.12,.04),(69,.02,.18),
                      (79,.11,0),(87,.09,.69),(92,.9,.02),(97,.16,.75),
                      (103,.63,.1),(108,.0,.32),(115,.27,.01),(120,.04,.14)]:
            key.value=(a,c)[i]
            key.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.animation_data.action.name=P+'leaf_flutter'


def rib_runoff():
    # Remaining beads fall from the metal ends, stopping at the first
    # surface below each horn. Successive intervals lengthen after the gusts.
    b=Batch()
    b.lathe(ZERO,[(.001,-.009),(.0046,-.006),(.0052,-.003),(.0048,.002),(.0025,.006),(.0008,.011)],
            ['water','water','water','water','water'],7)
    me=b.mesh('rib_bead')
    releases=[(9,1.08,[6,37,78,116]),(10,G,[16,43,81,119]),
              (11,.496,[3,31,68,105]),(12,G,[23,54,96]),
              (13,.291,[11,47,90]),(14,.875,[20,50,85,117])]
    for i,level,events in releases:
        ob=put('rib_runoff',me)
        start=V(SHADE)+rim(i)+rim(i).normalized()*.032-V((0,0,.011))
        def key(frame,p,s):
            ob.location=p+OFFSET
            ob.scale=s
            ob.keyframe_insert(data_path='scale',frame=frame)
            ob.keyframe_insert(data_path='location',frame=frame)
        previous=-13
        for f in events:
            key(previous+1,start,(0,0,0))
            key(f-3,start,(.95,.95,.83))
            key(f-1,start,(1.03,1.03,1.24))
            for j in range(19):
                t=j/24
                d=.038+.165*sum(math.exp(-((f-t0)/11)**2) for t0 in (36,97))
                p=start+V((d*t,-.071*t,-4.9*t*t))
                if p.z<=level+.025:
                    key(f+j,V((p.x,p.y,level+.004)),(0,0,0))
                    previous=f+j
                    break
                key(f+j,p,(1,1,.91+j*.187))
        ob.animation_data.action.name=P+'drain_rib_%02d'%i
        for fc in ob.animation_data.action.fcurves:
            for pt in fc.keyframe_points:pt.interpolation='LINEAR'

def small_visitors():
    # Seen against the pale pith, hovering, doubling back and briefly settling.
    b=Batch()
    b.lathe(ZERO,[(.00086,-.003),(.0021,-.0003),(.00148,.0022),(.00086,.003)],['wood5','ink','wood0'],6,(1,0,0))
    for s in (-1,1):
        b.rod((.00045,0,0),(-.0031,s*.003,.0019),.00091,'old',4,.0011)
    me=b.mesh('gnat')
    r=random.Random(4214)
    for i in range(5):
        ob=put('pomelo_fly',me,parent=deck,scale=r.uniform(.79,1.12))
        a=1.256*i
        for f in range(-6,130,3):
            a+=r.uniform(-.355,.916)
            d=r.uniform(.036,.127)
            z=.328+.52*d*sin(a*1.217)+.036*sin(.134*f+3*i)
            x=.149+d*cos(a)
            y=-.58-.066*sin(a+.445)**2
            if (f-i*27)%78<9:
                x=.144+.031*cos(i*2)
                y=-.539-.012*sin(i)
                z=.309+.013*cos(i)
            ob.location=(x,y,z)
            ob.rotation_euler=(.09,.41*sin(a),a+pi*.5)
            ob.keyframe_insert(data_path='location',frame=f)
            ob.keyframe_insert(data_path='rotation_euler',frame=f)
        ob.animation_data.action.name=P+'dip_%02d'%i


# --- Seller's tools, packed into the two remaining gaps ----------------

def tool_tray():
    # Box nailed under the side rail, above and behind the yellow crate.
    b=Batch()
    b.box((0,0,0),(.299,.133,.012),'wood4',.002)
    b.box((0,.058,.053),(.297,.013,.111),'wood1',.002)
    for s in (-1,1):
        b.box((s*.145,0,.057),(.014,.127,.111),'wood2',.002)
        b.box((s*.111,.066,.107),(.021,.008,.201),'old',.002)
        b.rod((s*.111,.057,.199),(s*.111,.099,.199),.007,'nickel')
        b.box((s*.114,-.068,.034),(.019,.008,.083),'old',.001,(0,.08,0))
        for z in (.009,.055):
            b.rod((s*.114,-.067,z),(s*.114,-.081,z),.005,'steel',6)
    b.box((.0,-.059,.029),(.298,.014,.056),'maroon',.002)
    ink(b,'32',(-.038,-.067,.03),.07,.031,'chalk',.004,.138)
    caddy=b.done('side_caddy',(-.316,-.658,-.208),(0,-.025,.017),deck,(.812,1,1))
    b=Batch()
    # An old tea tin keeps the pencils, brush, and chalk dry.
    p=V((-.094,-.004,.006))
    b.lathe(p,[(.035,0),(.039,.004),(.039,.037),(.04,.044),(.04,.09),(.04,.098),(.041,.105),(.036,.106),(.034,.01)],
            ['iron','tin','gold','enamel','jade','redink','nickel','tin'],17)
    for j in range(3):
        a=p+V((-.014+j*.014,.012,.049))
        c=a+V((-.021+.016*j,.005,[.143,.124,.108][j]))
        b.rod(a,c,.0065,['lemon','verm','wood4'][j],6)
        b.rod(c,c+V((-.002,0,.016)),.006,'pith',6,.0013)
        b.rod(c+V((-.002,0,.016)),c+V((-.002,0,.019)),.0017,'ink',5)
    for j in range(3):
        a=p+V((-.021+.016*j,-.013,.025))
        b.rod(a,a+V((.006*j,-.007,U(.082,.123))),.0081,'chalk',6)
    c=p+V((.041,-.003,.166))
    b.rod(p+V((.011,-.006,.01)),c,.0056,'wood5',7)
    b.rod(c,c+V((.005,0,.018)),.007,'gold',7)
    b.rod(c+V((.005,0,.018)),c+V((.008,0,.049)),.008,'ink',7,.001)
    # A blunt-handled fruit knife and a short sharpening steel.
    b.box((.093,.001,.078),(.037,.085,.142),'wood0',.003,(0,.131,0))
    b.box((.109,.0,.146),(.048,.091,.021),'old',.002,(0,.131,0))
    for j,k in enumerate(('wood4','maroon')):
        q=V((.111,-.026+.045*j,.15))
        d=V((.027,-.007,.064-.012*j))
        b.rod(q,q+.201*d,.013,'steel',8)
        b.beam(q+.16*d,q+d,.027,.024,k,.004)
        for t in (.36,.86):
            v=q+t*d
            b.rod(v,v+V((0,-.018,0)),.004,'gold',6)
    b.done('pencils_chalk_and_knife',parent=caddy)
    # Visible winding around a core, with one loose strand.
    b=Batch()
    b.lathe(ZERO,[(.018,-.044),(.039,-.024),(.046,0),(.038,.03),(.017,.041)],'rope',14)
    for i in range(13):
        a=.34*i
        b.hoop(ZERO,.045+.0004*i,.0037,pick(['cane','twine','cotton']),14,4,(sin(a),.36*cos(a),cos(a)))
    b.cord([(.0,-.038,.027),(.038,-.072,.038),(.04,-.079,-.014),(.056,-.075,-.07),(.021,-.077,-.126)],.0038,'cotton',4)
    b.done('ball_of_string',(.009,-.003,.056),parent=caddy)

def stool_shelf():
    stool=next(o for o in col.objects if o.name==P+'seller_perch')
    b=Batch()
    b.box((0,0,.148),(.215,.221,.016),'wood1',.002,(0,0,-.021))
    for i in range(5):
        b.box((.037,-.008,.16+i*.007),(.123,.161,.007),'paper' if i%3 else 'kraft',.001,(0,0,U(-.074,.087)))
    b.lathe((.043,-.046,.19),[(.048,0),(.052,.008),(.052,.064),(.054,.067),(.054,.073),(.048,.071),(.048,.051)],
            ['tin','blue','tin','nickel','enamel','tin'],18)
    b.hoop((.043,-.046,.242),.052,.003,'cotton',17,4)
    for j in range(7):
        a=2.4*j
        p=(.043+.022*cos(a),-.046+.023*sin(a),.244+j*.0034)
        b.rod(p,V(p)+V((.001,.002,.003)),.014,'nickel' if j%3 else 'brass',10)
    b.lathe((-.054,-.05,.156),[(.031,0),(.035,.005),(.036,.048),(.036,.101),(.03,.112),(.016,.121),(.015,.141),(.018,.144),(.018,.154)],['tin','jade','paper','jade','jade','jade','redink','tin'],14)
    b.hoop((-.054,-.05,.233),.036,.004,'verm',14,4)
    b.done('coins_and_ink',parent=stool)

def wraps():
    # Small brown paper bags on a nail below the rib. Pin together and
    # peel apart at the folded ends as the wind gets under the stack.
    anchor=canopy(13,0,.572)-V((0,0,.027))
    b=Batch()
    b.hoop(anchor,.022,.005,'nickel',12,4,rim(13))
    tip=V((anchor.x,anchor.y,1.882-SHADE[2]))
    b.cord([anchor,anchor+V((.013,0,-.137)),tip,tip+V((0,-.021,-.021)),tip+V((.006,-.042,-.009))],.0048,'rope',5)
    b.done('supply_hook',SHADE)
    pivot=put('bag_pivot',None,V(SHADE)+tip)
    b=Batch()
    # Coordinates on each creased wrapper, from the top left.
    for j in range(7):
        angle=[.21,-.135,.095,-.24,.1,-.07,.021][j]
        h=.208+.018*sin(j*8)
        def folded(u,v):
            p=V(((u-.5)*.148,-.005*j-.016*v**2+.006*sin(u*8+v*3+j*.47),.017-v*h))
            return Euler((0,angle,-.127)).to_matrix()@p
        k=['paper','wood4','kraft','kraft','paper','kraft','paper'][j]
        grid(b,folded,8,8,k)
        for u in (0,1):
            b.cord([folded(u,t/8) for t in range(9)],.002,'rope',3)
        grid(b,lambda u,v:folded(u,.869+.131*v)-V((0,.002,0)),8,2,'rope' if j%3 else 'sisal')
    # The last bag was made from a sheet of red-ruled stationery.
    for i in range(7):
        grid(b,lambda u,v:folded(.07+.111*i+.014*u,.171+.59*v)-V((0,.0019,0)),1,6,'redink')
    for y in (.15,.177,.76):
        grid(b,lambda u,v:folded(.053+.855*u,y+.013*v)-V((0,.0021,0)),8,1,'redink')
    b.box((0,-.021,.001),(.024,.058,.045),'wood2',.002)
    b.cord([(.0,-.045,.014),(.019,-.047,.002),(.016,-.049,-.019),(-.008,-.046,-.016),(-.009,-.04,.018)],.003,'maroon',4)
    b.rod((0,-.054,0),(0,-.043,0),.0075,'nickel',7)
    ob=b.done('paper_bags',parent=pivot)
    gust_swing(pivot,.244,35.4,2.01)
    flutter(ob,b,.21,.096,.037,'paper_fan')

def flutter(ob,b,length,dx,dy,name):
    ob.shape_key_add(name='Fold')
    ob.data.shape_keys.name=P+name
    key=ob.shape_key_add(name='Breeze')
    for i,p in enumerate(b.v):
        x,y,z=p
        t=max(0,-z/length)**1.63
        key.data[i].co=V(p)+t*V((dx*(.8+.186*cos(31*x-17*z)),dy*(-1.2+sin(53*x-7*z)),dx*(.51+.21*cos(33*x))))
    offset=U(-3,4)
    for f,v in [(1,.053),(11,.102),(19,0),(26,.425),(31,.89),(36,.54),(41,.91),
                (49,.21),(57,.053),(65,.129),(77,.042),(84,.27),(92,.845),(96,.52),(101,1),(108,.39),(117,.083),(124,.124)]:
        key.value=v
        key.keyframe_insert(data_path='value',frame=f+offset)
    ob.data.shape_keys.animation_data.action.name=P+'flutter_'+name

def carrier_bags():
    m=material('film',(.652,.732,.607),.25,0,'canvas')
    p=craft.principled(m)
    p.inputs['Coat Weight'].default_value=.223
    p.inputs['Coat Roughness'].default_value=.18
    b=Batch()
    b.rod((.554,-.578,.047),(.546,-.815,.085),.008,'nickel')
    b.rod((.546,-.815,.085),(.545,-.817,.096),.012,'iron',6)
    b.rod((.554,-.588,.052),(.547,-.727,.078),.013,'cane',8,.011)
    b.hoop((.548,-.705,.073),.012,.003,'old',11,4,(0,-1,.22))
    b.done('bag_peg',parent=deck)
    for i in range(2):
        b=Batch()
        h=.333-.051*i
        # Crinkled, flattened carriers. Open loop handles double back
        # towards the far lip. A heat seal closes the uneven bottom.
        k='film' if i==1 else 'pink'
        def bag(u,v):
            a=u*tau
            r=.047+.019*sin(pi*v*.691)+.006*sin(a*3-4*v+i)+.004*cos(a*7+16*v)
            x=r*cos(a)+(.047-.075*i)*v
            y=(.49-.43*v**3)*r*sin(a)+.009*cos(9*a-4*v)+.004*sin(5*a+18*v)-.014*v
            top=-.104-.024*abs(sin(a))
            z=top*(1-v)-h*v+(.013*cos(a*4+i)+.021*sin(a))*(1-.85*v)+.013*cos(a*3+v)
            return V((x,y,z))
        grid(b,bag,32,16,k,False)
        for sign in (-1,1):
            for face in (-1,1):
                def handle(u,v):
                    a=(0 if sign>0 else .5)+face*.057*u
                    pt=bag(a,0)
                    return pt*v+V((.007*sign+.011*sin(v*pi)*sign,.005*face+.008*u-.006,-.004))*(1-v)
                grid(b,handle,4,7,k,False)
        b.hoop((0,-.004,-.006),.014,.0047,'twine',11,4)
        b.cord([bag(j/32,1) for j in range(33)],.0027,k,4)
        grid(b,lambda u,v:bag(.5*u,1).lerp(bag(1-.5*u,1),v),16,1,k)
        ob=b.done('tied_carrier',(.546,-.75-.048*i,.078),(0,.015-.04*i,.203*i),deck)
        flutter(ob,b,h,.141-.032*i,.061,'crinkled_bag')


def returns():
    # Two bruised returns in a propped sorting tray under the left apron.
    # Linked shallow basket shares the split cane weave of the stock.
    ob=basket(6.554,-3.304,G,2,.557,(1.26,.117,-.136))
    b=Batch()
    seed=R.getstate()
    woven_base(b,.138)
    b.done('sorting_tray_weave',parent=ob)
    R.setstate(seed)
    material('spoiled',(.327,.122,.037),.5,0,'peel')
    for x,y,r in ((6.489,-3.424,.043),(6.583,-3.423,.056)):
        b=Batch()
        b.lathe(ZERO,[(.009,-.71*r),(.82*r,-.661*r),(r,-r*.12),(.94*r,r*.29),(.677*r,.611*r),(.23*r,.748*r)],
                ['wood3','spoiled','bruise','orange','rind'],13)
        b.rod((0,0,.7*r),(.012,.003,r*.89),.0037,'cane',5)
        leaf(b,(.006,0,r*.8),(-.065,-.032,-.03),.014,'dry',.011,.44,.018)
        b.done('windfall_culls',(x,y,G+r*.71-.001))
    # Upturned centre case. Split ends reveal newer blonde fibres.
    b=Batch()
    for s in [-1,1]:
        for t in [-1,1]:
            b.box((s*.174,t*.119,.111),(.034,.033,.222),'wood1',.002)
        for j in range(3):
            b.box((s*.195,0,.041+.072*j),(.013,.292,.056),'wood2',.0015)
            b.box((0,.14,.041+.072*j),(.375,.013,.056),'wood1')
    for i in range(4):
        b.box((i*.096-.144,0,.217),(.089,.263,.013),'wood4',.0015)
    for j in range(3):
        z=.038+.071*j
        gap=[-.05,.08,.014][j]
        for sign in (-1,1):
            x=sign*.197
            lip=gap+sign*U(.012,.032)
            b.beam((x,-.143,z),(lip,-.152,z+.008*sign),.015,.058,['wood2','flaked','wood4'][j],.001)
            for k in range(4):
                y=z+U(-.021,.022)
                b.beam((lip+.025*sign,-.153,y),(lip-U(.009,.056)*sign,-.159,y+sign*.007),.01,U(.003,.012),'wood4')
            b.rod((.168*sign,-.135,z),(.168*sign,-.158,z),.005,'old',6)
    b.done('upturned_cull_box',(7.496,-2.813,G),(0,0,-.089))
    # Chipped cleats and old chalk on front corners where the tarp slipped.
    for i in (3,4):
        x,y,h,angle=CRATES[i]
        b=Batch()
        for j in range(2):
            z=.054+.107*j
            b.beam((-.275,-.18,z),(-.279,-.078,z+.019),.008,.017,'old',.002)
            b.beam((-.269,-.211,z),(-.183,-.213,z+.013),.012,.024,'tin',.002)
            for v in (.194,.255):
                b.rod((-v,-.207,z+.008),(-v,-.226,z+.008),.005,'steel',6)
            for u in range(4):
                v=-.18+u*.024
                b.beam((-.275,v,z-.012),(-.276,v+.008,z-.048),.004,.007,'wood0')
        ink(b,'29' if i==4 else '9',(-.146,-.208,.117),.074,.05,'chalk',.005,.04)
        b.done('patched_corners',(x,y,G+h*.254),(0,0,angle))
    # Replaced cleat and collar on the top rail.
    b=Batch()
    for x,s in [(-.526,-1),(.304,1),(.711,1)]:
        p=V((x,-.575,.165))
        q=p+V((.032*s,-.052,.032-.01*s))
        b.rod(p,q,.008,'wood4',6,.006)
        b.rod(q,q+(q-p)*.094,.011,'nickel',7)
        b.hoop(p.lerp(q,.61),.012,.004,'rope',12,4,q-p)
    # Hand-cut metal fishplate and splinters over a transverse split.
    b.box((.232,-.586,.068),(.124,.011,.034),'old',.002,(0,.36,0))
    for j in range(3):
        x=.187+.046*j
        z=.085-.017*j
        b.rod((x,-.585,z),(x,-.6,z),.007,'tin' if j==1 else 'bronze',6)
    for j in range(5):
        x=U(.149,.266)
        scrape(b,x,-.581,.033+.022*sin(j),.11,.009,'wood4' if j%3 else 'wood5')
    ink(b,'16',(.191,-.581,.123),.084,.045,'chalk',.005,.1)
    b.done('bent_pegs',parent=deck)


def build():
    global col
    R.seed(SEEDS['cart'])
    M.clear()
    meshes.clear()
    col=bpy.data.collections.new('FRUIT')
    bpy.context.scene.collection.children.link(col)
    palette()
    polish()
    pushcart()
    trays()

    R.seed(SEEDS['hanging'])
    bananas()
    balance()

    R.seed(SEEDS['returns'])
    crates()
    greens()
    baskets()
    furnishings()

    R.seed(SEEDS['lettering'])
    prices()
    paintwork()

    R.seed(SEEDS['packing'])
    packing()
    parcels()

    R.seed(SEEDS['orchard'])
    orchard()
    onions()

    R.seed(SEEDS['repairs'])
    cart_wear()
    rope_coil()
    wheel_repairs()

    R.seed(SEEDS['net'])
    string_bag()

    R.seed(SEEDS['wrapper'])
    wrapper()

    R.seed(SEEDS['water'])
    wet_edges()
    rib_runoff()
    small_visitors()

    R.seed(SEEDS['umbrella'])
    umbrella()

    R.seed(SEEDS['counter'])
    flask()
    behind_counter()

    R.seed(SEEDS['apron'])
    waiting_stock()
    hand_broom()
    R.seed(29274)
    cut_canes()
    grape_spill()
    old_rim()
    skin_marks()
    unruly_sprigs()
    R.seed(36103)
    tool_tray()
    stool_shelf()
    wraps()
    carrier_bags()
    R.seed(8059)
    returns()
    final_surfaces()
