"""The south hill tea room and its neighbours. Static geometry batched per trade.
Metres, x/y/z order. Local +Y into shops. No run-time Python.

For the next pass
    build() assembles the trades. Start at chambers() for the projecting
    room or teahouse() for the interior. The corner is ROW[0] and X is
    the corner's left jamb. Use x = X + offset. The shared lane wall is
    flush at x = X, y >= Y. Use Batch to keep fittings together and call
    end() once per movable thing, with the pivot in world coordinates.
    Inserting a new detail at the end of build() with its own local
    random seed preserves the existing arrangement.

"""
import bpy, base, random, math
from math import sin,cos,pi,tau,sqrt
from mathutils import Vector as V, Euler
import craft

SEED=84536
SIGN_SEED=SEED+203
SHOPS_SEED=SEED+519
TEA_SEED=SEED+529
RAIN_SEED=SEED+1122
ENTRY_SEED=SEED+1281
# Counts in building order or upper-room order from left and bottom.
FANLIGHTS=(4,3,2,2)
PORCH_LAMPS=4
CORNICE_ENDS=21
STACKED_SEATS=4
NOTICES=25
TILE_ROWS=32
TILE_COLUMNS=4
LOWER_RAILS=6
CAGE_POSITIONS=((.553,.13,.625),(1.663,.146,1.153),(3.124,.143,.968))
ROW=base.EAST_ROW
Y=base.FRONT_Y
APRON=base.BAY_Y
GROUND=base.WALK_Z
FLOOR,UP,THIRD,_=base.FLOORS
X=ROW[0][0]
BAYS=(1,2,1,2)
NWIN=((4,),(4,4),(4,),(3,3))
POTS=(7,3,3,3,3,2)
BASKETS_AND_CAGES=(5,2,3,2,3,2)
CHAIRS=(3,2,2,3,3)
WARE=(10,10,9,8,10)
AERIALS=(2,1,2,1)
PIPES=(3,2,2,2)
METERS=(2,2,2,1)
rng=random.Random(SEED)
u=rng.uniform
pick=rng.choice
def new(name,data):
    o=bpy.data.objects.new('EAST_'+name,data)
    C.objects.link(o)
    return o

class Batch:
    def __init__(self,label):
        self.label=label
        self.v=[]; self.f=[]; self.mi=[]; self.slot={}
    def add(self,m,verts,faces):
        n=len(self.v)
        self.v.extend(verts)
        self.f.extend(tuple(i+n for i in f) for f in faces)
        self.mi.extend([self.slot.setdefault(m,len(self.slot))]*len(faces))
    def end(self,p=(0,0,0),bev=0):
        d=bpy.data.meshes.new('EAST_'+self.label)
        if any(p):
            centre=V(p)
            self.v=[V(v)-centre for v in self.v]
        d.from_pydata(self.v,[],self.f)
        for k in self.slot: d.materials.append(M[k])
        d.polygons.foreach_set('material_index',self.mi)
        d.update()
        ob=new(self.label,d)
        ob.location=p
        if bev:
            mod=ob.modifiers.new('EAST_worn_edge','BEVEL')
            mod.width=bev; mod.segments=1; mod.use_clamp_overlap=False
        return ob
    def face(self,m,pts):
        self.add(m,pts,[tuple(range(len(pts)))])
    def box(self,m,x,y,z,w,d,h,rot=None):
        a,b,c=w*.5,d*.5,h*.5
        vs=[(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]
        if rot:
            r=Euler(rot).to_matrix()
            vs=[r@V(v) for v in vs]
        self.add(m,[(x+i,y+j,z+k) for i,j,k in vs],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    def span(self,m,a,b,r,n=7,r2=None,caps=True):
        a,b=V(a),V(b)
        axis=(b-a).normalized()
        side=axis.cross(V((0,0,1)) if abs(axis.z)<.95 else V((0,1,0))).normalized()
        lift=axis.cross(side)
        circle=[side*cos(tau*i/n)+lift*sin(tau*i/n) for i in range(n)]
        fs=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        if caps: fs += [tuple(reversed(range(n))),tuple(range(n,2*n))]
        self.add(m,[a+v*r for v in circle]+[b+v*(r if r2==None else r2) for v in circle],fs)
    def line(self,m,pts,r=.008,n=5):
        for a,b in zip(pts,pts[1:]): self.span(m,a,b,r,n,caps=False)
    def sag(self,m,a,b,drop=.12,r=.009,n=11):
        self.line(m,[V(a).lerp(V(b),i/n)-V((0,0,4*drop*(i/n)*(1-i/n))) for i in range(n+1)],r)
    def ring(self,m,x,y,z,r,t,n=16):
        self.line(m,[(x+r*cos(i*tau/n),y+r*sin(i*tau/n),z) for i in range(n+1)],t,4)
    def frame(self,m,x,y,z,w,d,h,t=.045):
        for s in (-1,1):
            self.box(m,x+s*(w-t)/2,y,z,t,d,h)
            self.box(m,x,y,z+s*(h-t)/2,w-2*t,d,t)

def surface(name,c,rough=.64,metal=0,scale=0,other=None,stretch=(1,1,1),emit=0):
    mat=bpy.data.materials.new('EAST_'+('EMIT_' if emit else '')+name)
    M[name]=mat
    p=craft.principled(mat).inputs
    p['Base Color'].default_value=(*c,1)
    p['Roughness'].default_value=rough
    p['Metallic'].default_value=metal
    if emit:
        p['Emission Color'].default_value=(*c,1)
        p['Emission Strength'].default_value=emit
        mat.cycles.emission_sampling='NONE'
    if not scale: return
    nt=mat.node_tree
    coords=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    mp=nt.nodes.new('ShaderNodeVectorMath')
    mp.operation='MULTIPLY'; mp.inputs[1].default_value=stretch
    nt.links.new(coords,mp.inputs[0])
    fac=craft._noise(nt,scale,5,coords=mp.outputs[0],rough=.65).outputs['Fac']
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    a,b=ramp.color_ramp.elements
    a.position=.34 if other is None else .43
    b.position=.68 if other is None else .50
    a.color=(*(other or tuple(v*.36 for v in c)),1)
    b.color=(*c,1)
    nt.links.new(fac,ramp.inputs[0])
    nt.links.new(ramp.outputs[0],p['Base Color'])
    nt.links.new(craft._math(nt,'ADD',rough-.29,craft._math(nt,'MULTIPLY',.58,fac)),p['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    fine=craft._noise(nt,scale*11,3,coords=mp.outputs[0]).outputs['Fac']
    nt.links.new(fine,bump.inputs['Height'])
    bump.inputs['Distance'].default_value=.009
    bump.inputs['Strength'].default_value=.45
    nt.links.new(bump.outputs[0],p['Normal'])
    if emit: nt.links.new(ramp.outputs[0],p['Emission Color'])

def palette():
    for i,c in enumerate([(.36,.415,.32),(.54,.39,.24),(.23,.275,.31),(.44,.22,.145)]):
        surface('lime'+str(i),c,.83,0,2.3,(.205,.204,.153),(1.7,1.9,.55))
        craft.grime(M['lime'+str(i)],amount=.78,height=.69)
    surface('wood',(.195,.087,.039),.5,0,5,None,(.55,3,9))
    surface('teak',(.115,.05,.03),.47,0,4,None,(6,2,.43))
    surface('reed',(.53,.28,.089),.56,0,12)
    surface('oak',(.29,.145,.068),.58,0,6)
    surface('slate',(.173,.19,.184),.7,0,3)
    surface('stone',(.41,.375,.32),.73,0,4)
    surface('jade',(.088,.212,.17),.53,0,6,(.12,.072,.047),(1,1,2))
    surface('sea',(.19,.325,.30),.58,0,4,(.075,.098,.08))
    surface('ivory',(.71,.63,.44),.5,0,8)
    surface('lacquer',(.19,.03,.026),.36,0,4,(.085,.037,.024),(1,2,4))
    surface('blind',(.324,.051,.062),.74,0,7)
    surface('clay',(.35,.118,.06),.67,0,4)
    surface('tarnish',(.49,.284,.114),.562,.124,15,(.234,.088,.044))
    surface('ghost',(.272,.079,.041),.764,0,5,(.128,.059,.041))
    surface('letter',(.815,.626,.298),.355,.26,16,(.41,.232,.086))
    surface('iron',(.063,.068,.074),.42,.61,10)
    surface('zinc',(.315,.347,.354),.33,.7,9)
    surface('tin',(.25,.282,.263),.52,.58,4.2,(.21,.069,.028),(2,1,.68))
    surface('copper',(.43,.215,.077),.42,.65,7)
    surface('black',(.024,.022,.019),.72)
    surface('ink',(.038,.043,.048),.38)
    surface('glass',(.047,.076,.078),.134,.43,2)
    surface('pearl',(.59,.7,.54),.28,0,7,emit=.68)
    surface('amber',(1,.477,.19),.41,0,2,emit=1.15)
    surface('wheat',(.99,.668,.34),.46,0,3,emit=.67)
    surface('dim',(.734,.36,.162),.42,0,2.5,emit=.29)
    surface('tube',(.72,1,.771),.28,0,0,emit=1.88)
    for k,c in dict(china=(.72,.735,.61),peach=(.58,.334,.228),paper=(.53,.48,.342),vermilion=(.6,.079,.031),blue=(.043,.13,.284),leaf=(.135,.24,.062),leaf2=(.048,.15,.056),leaf3=(.245,.34,.088),char=(.065,.063,.055)).items(): surface(k,c,.31 if k=='china' else .65)

def shell(j,a,b,h,depth):
    s=Batch('party_walls_%d'%j)
    w=b-a; x=(a+b)/2
    wall='lime'+str(j)
    s.box(wall,x,(Y+depth)/2,-.03,w,depth-Y,.06)
    s.box('slate',x,(Y+depth)/2,.09,w-.005,depth-Y,.18)
    for sign in [-1,1]:
        s.box(wall,x+sign*(w/2-.135),(Y+depth)/2,h/2,.27,depth-Y,h)
    s.box(wall,x,(depth+5.4)/2,h/2,w-.54,depth-5.4,h)
    s.box(wall,x,2.7,(h+UP-.35)/2,w-.54,5.4,h-UP+.35)
    s.box('stone',x,2.61,3.245,w-.545,5.52,.19)
    s.box('stone',x,-.146,UP-.063,w-.02,.38,.167)
    s.box('slate',x,-.235,UP+.045,w-.045,.43,.057)
    s.box('tin',x,depth/2-.124,h-.052,w-.018,depth+.248,.116)
    for i in range(LOWER_RAILS):
        s.box(pick(['slate','stone','slate']),a+w*(i+.5)/LOWER_RAILS,-.167,(FLOOR+GROUND)/2-.001,w/LOWER_RAILS-.005,.367,FLOOR-GROUND+.002)
    s.end(bev=.005)
    r=Batch('front_%d'%j)
    for i in range(BAYS[j]):
        left=a+w*i/BAYS[j]; bw=w/BAYS[j]
        xx=left+bw/2
        r.box(('lacquer','jade','ivory','blue')[j],xx,-.147,3.029,bw-.306,.22,.686)
        r.frame(('wood','oak','jade','tin')[j],xx,-.252,3.029,bw-.272,.109,.718,.063)
        r.box('teak',xx,.034,2.585,bw-.33,.159,.125)
        for side in (-1,1):
            r.box(wall,xx+side*(bw/2-.174),-.047,1.44,.299,.209,2.58)
        if j:
            r.box('teak',xx,.112,1.35,bw-.65,.076,2.35)
            for k in range(4):
                px=xx+(k-1.5)*(bw-.65)/4
                r.frame('wood',px,.03,1.35,(bw-.65)/4-.008,.1,2.34,.068)
                r.box(pick(['glass','glass','dim','jade']),px,.041,1.71,(bw-.65)/4-.124,.04,1.205)
    r.end(bev=.004)

def tea_light():
    la=bpy.data.lights.new('EAST_LAMP_tea_tube','AREA')
    la.shape='RECTANGLE'; la.size=1.18; la.size_y=.086
    la.energy=24; la.color=(.709,1,.754)
    ob=new('LAMP_tea_tube',la)
    ob.location=(X+1.94,.941,2.716)
    s=Batch('ballast')
    s.box('tin',X+1.94,.941,2.826,1.31,.153,.079)
    for dx in (-.59,.59):
        s.box('china',X+1.94+dx,.941,2.776,.057,.106,.098)
        s.span('iron',(X+1.94+dx,.941,2.82),(X+1.94+dx,.941,3.157),.009)
    s.span('tube',(X+1.35,.941,2.754),(X+2.53,.941,2.754),.023,12)
    s.end()

def build():
    global C,M
    C=bpy.data.collections.new('EAST')
    bpy.context.scene.collection.children.link(C)
    M={}
    rng.seed(SEED)
    palette()
    surface('cement_old',(.352,.321,.25),.756,0,4.5)
    glazing()
    greenery()
    pressed_glass()
    linen_shading()
    window_light()
    tea_light()
    for j,(a,b,h,d) in enumerate(ROW):
        shell(j,a,b,h,d)
        roof(j,a,b,h,d)
        services(j,a,b,h,d)
        age_plaster(j,a,b,h)
        rising_salt_and_scars(j,a,b,h)
        shop_names(j,a,b)
        for f,n in enumerate(NWIN[j]):
            chambers(j,f,(UP,THIRD)[f],a,b,n)
            balconies(j,f,a,b,(UP,THIRD)[f],n)
            drying(j,f,sum(len(v) for v in NWIN[:j])+f,a,b,(UP,THIRD)[f])
            window_garden(j,f,sum(len(v) for v in NWIN[:j])+f,a,b,(UP,THIRD)[f])
            household(j,f,(UP,THIRD)[f],a,b)
    ceramic()
    doors()
    teahouse()
    paper_details()
    rng.seed(SIGN_SEED)
    aged_sign()
    plate_and_locks()
    tea_medallion()
    roof_detail()
    timber_weather()
    electrical_loops()
    drying_cloth()
    damp_surfaces()
    rng.seed(SHOPS_SEED)
    rice_shop()
    ironmonger()
    tailor()
    parapet_arch()
    surface("sky_umbrella",(.113,.176,.222),.411,0,5)
    surface("damp",(.102,.091,.068),.244,0,2)
    threshold()
    attachments()
    taped_pane()
    fixings()
    fine_repairs()
    weather_finish()
    leak_hardware()
    workroom()
    fascia_weather()
    sill_life()
    eaves_and_water()
    glass_surgery()
    storm_glass()

# Small collection of hand laid-out brush paths. Coordinates measured from
# the top left of a 100-unit square. Strokes retain the press of a brush.
GLYPHS={
'\u5357': [[(8,18),(48,15),(94,14)],[(53,3),(47,31)],[(15,30),(16,94)],[(15,34),(87,31),(86,94),(71,89)],[(32,39),(40,49)],[(66,37),(57,51)],[(27,53),(72,51)],[(24,70),(74,67)],[(49,53),(49,90)]],
'\u5c71': [[(51,6),(50,79)],[(12,31),(12,85),(86,80)],[(88,26),(86,92)]],
'\u8336': [[(7,21),(93,16)],[(32,6),(34,31)],[(69,4),(65,29)],[(49,26),(36,40),(21,49),(4,56)],[(48,27),(66,41),(95,51)],[(21,63),(78,59)],[(51,47),(50,94),(39,89)],[(34,71),(22,83),(10,90)],[(64,70),(77,78),(87,90)]],
'\u5ba4': [[(43,5),(53,14)],[(14,15),(9,33)],[(14,21),(90,17),(84,30)],[(24,35),(74,32)],[(45,35),(28,53),(71,50)],[(61,41),(80,57)],[(50,56),(49,88)],[(19,71),(80,68)],[(8,91),(93,88)]],
'\u5927': [[(9,42),(93,36)],[(53,4),(49,39),(41,60),(29,78),(6,94)],[(51,40),(66,66),(81,82),(96,90)]],
'\u7c73': [[(16,13),(32,33)],[(82,9),(65,34)],[(7,46),(93,42)],[(51,4),(50,96)],[(46,46),(26,72),(6,84)],[(54,45),(72,67),(93,79)]],
'\u884c': [[(32,6),(8,26)],[(34,30),(5,56)],[(23,44),(23,95)],[(46,16),(88,13)],[(38,43),(96,39)],[(72,41),(71,93),(56,88)]],
'\u4e94': [[(13,15),(87,12)],[(46,15),(34,87)],[(20,48),(72,45),(69,86)],[(6,90),(94,86)]],
'\u91d1': [[(51,4),(30,24),(6,39)],[(50,6),(68,21),(95,34)],[(26,39),(73,36)],[(13,57),(86,54)],[(51,37),(49,90)],[(21,65),(33,79)],[(78,62),(65,80)],[(7,92),(95,88)]],
'\u5e03': [[(11,26),(91,21)],[(44,4),(31,35),(4,61)],[(28,49),(27,86)],[(28,50),(82,47),(82,86),(73,83)],[(54,33),(54,97)]],
'\u4e2d': [[(14,24),(14,70)],[(14,28),(84,24),(83,68)],[(15,63),(82,60)],[(52,4),(50,97)]],
'\u6587': [[(41,4),(56,19)],[(7,32),(92,26)],[(71,30),(60,54),(39,76),(6,93)],[(26,34),(41,58),(62,75),(94,90)]],
'\u4e00': [[(6,55),(93,48)]],
'\u4e8c': [[(19,27),(80,23)],[(7,81),(95,75)]],
'\u4e09': [[(17,20),(81,16)],[(25,52),(77,48)],[(7,88),(95,83)]],
'\u5206': [[(37,7),(23,29),(4,44)],[(62,6),(75,26),(96,39)],[(20,48),(77,44),(71,88),(56,85)],[(44,48),(32,76),(13,92)]],
'\u89d2': [[(37,4),(12,33)],[(32,14),(69,11),(49,34)],[(23,32),(21,73),(9,95)],[(24,34),(82,31),(82,95),(70,90)],[(26,51),(80,49)],[(22,71),(80,68)],[(52,35),(51,91)]],
'\u6c34': [[(51,5),(50,93),(38,89)],[(6,39),(35,36),(25,62),(6,80)],[(86,24),(63,44)],[(52,26),(71,63),(95,81)]],
'\u767d': [[(48,5),(37,23)],[(21,20),(20,96)],[(22,24),(80,19),(80,94)],[(23,56),(78,52)],[(21,88),(78,86)]],
'\u5c0f': [[(50,5),(50,91),(34,87)],[(25,34),(7,73)],[(72,32),(92,70)]],
'\u5e97': [[(47,3),(56,17)],[(18,22),(93,18)],[(20,20),(18,65),(7,93)],[(55,26),(55,59)],[(56,41),(91,38)],[(34,58),(33,95)],[(34,60),(83,57),(83,94)],[(35,88),(82,86)]],
}
def script(s,m,text,x,y,z,size,pitch=None,weight=1,vertical=False,aged=False):
    pitch=pitch or 1.27*size
    for k,ch in enumerate(text):
        off=(k-(len(text)-1)/2)*pitch
        px,pz=x+(0 if vertical else off),z-(off if vertical else 0)
        for l,stroke in enumerate(GLYPHS[ch]):
            missing=aged and ch=='\u5357' and l==4  # Worn stroke in the first character of the teahouse sign
            material='ghost' if missing else 'tarnish' if aged and ((l+ord(ch))%3==1) else m
            h=(-.258 if missing else y)-.00016*l
            for i,((a,b),(c,d)) in enumerate(zip(stroke,stroke[1:])):
                dx,dy=c-a,b-d
                length=math.hypot(dx,dy)
                t=size*.044*weight*(1.16 if abs(dx)<abs(dy) else .9)
                e,f=dx/length,dy/length
                x0,z0=px+size*(a-50)*.01,pz+size*(50-b)*.01
                x1,z1=px+size*(c-50)*.01,pz+size*(50-d)*.01
                def P(x,z,A,B): return (x+t*(A*e-B*f),h-i*.00003,z+t*(A*f+B*e))
                poly=[P(x0,z0,-.45,-.93),P(x1,z1,.66,-.97),P(x1,z1,.39,1.32),P(x1,z1,-.64,1.08),P(x0,z0,0,.8),P(x0,z0,-.67,1.12)]
                if aged:
                    # Individual tilts for the Nanshan Teahouse lettering
                    tilt={'\u5c71':.072,'\u5357':-.023,'\u8336':-.008,'\u5ba4':.021}[ch]
                    poly=[(px+(xx-px)*cos(tilt)+(zz-pz)*sin(tilt),yy,pz+(zz-pz)*cos(tilt)-(xx-px)*sin(tilt)) for xx,yy,zz in poly]
                s.face(material,poly)
                if missing:
                    for u0 in [.13,.81]:
                        c=V(poly[0]).lerp(V(poly[1]),u0)
                        s.span('ink',c,c+V((0,-.009,0)),.008,6)
                if size>.18 and not missing:
                    q=[(a,b+.026,c) for a,b,c in poly]
                    for i in range(6):
                        s.face('wood',[poly[i-1],q[i-1],q[i],poly[i]])

def shop_names(j,a,b):
    s=Batch('name_board_%d'%j)
    # Nanshan Teahouse, rice merchant, hardware store, fabric shop
    names=['\u5357\u5c71\u8336\u5ba4','\u5927\u7c73\u884c','\u4e94\u91d1\u5e97','\u5e03\u884c']
    ink=['letter','china','lacquer','ivory'][j]
    for i in range(BAYS[j]):
        bw=(b-a)/BAYS[j]; xx=a+bw*(i+.5)
        text=names[j] if not i else ('\u767d\u7c73' if j==1 else '\u5e03\u5e97')  # White rice or fabric shop
        size=min(.474,(bw-.54)/len(text)*.75)
        if not j:
            for sx,ch in zip([.56,1.61,2.53,3.49],text):
                script(s,ink,ch,a+sx,-.28,3.04+u(-.015,.013),size,weight=1.09,aged=True)
            script(s,'ivory','\u8336',b-.579,-.28,3.03,.17)  # Tea
            s.frame('letter',b-.579,-.267,3.03,.227,.01,.251,.014)
        else:
            script(s,ink,text,xx,-.279,3.03,size)
        for dz in [-.285,.285]:
            s.box('copper',xx,-.265,3.03+dz,bw-.47,.015,.014)
            for dx in (-1,1):
                for off in [0,.071]:
                    s.box('letter',xx+dx*(bw/2-.235-off),-.27,3.03+dz*.89,.012,.016,.074)
                s.span('zinc',(xx+dx*(bw/2-.17),-.304,3.024+dz),(xx+dx*(bw/2-.17),-.32,3.024+dz),.016,8)
        for k in range(61):
            w=u(.008,.117); h=u(.002,.021)
            px=xx+u(-.5,.5)*(bw-.64); pz=3.03+pick([1,-1])*u(.163,.277)
            s.face(pick(['oak','wood','teak']),[(px-w*.5,-.283,pz),(px,-.283,pz-.4*h),(px+w*.5,-.283,pz+h*.3),(px-w*.43,-.283,pz+h*.6)])
    s.end()
    # Cantilevered ironwork and a small double-faced tin sign
    q=Batch('cantilever')
    x=a+.112
    for z in [2.32,3.275]:
        q.box('iron',x,-.45,z,.037,.804,.037)
        q.box('tin',x,-.169,z,.115,.048,.204)
        q.span('iron',(x,-.17,z+.136),(x,-.63,z),.013)
        for dz in (-.08,.08):
            q.span('zinc',(x,-.193,z+dz),(x,-.219,z+dz),.011)
    q.end(bev=.0012)
    q=Batch('blade')
    y=-.562; z=2.803
    q.box('ivory',x,y,z,.072,.515,.913)
    for dx in (-.043,.043):
        for dz in [-.414,.414]: q.box('lacquer',x+dx,y,z+dz,.015,.49,.029)
        for dy in [-.23,.23]: q.box('lacquer',x+dx,y+dy,z,.015,.021,.86)
    for dz in [-.48,.48]: q.span('iron',(x,y,z+dz),(x,y,z+dz*.92),.027)
    ob=q.end((x,y,z),bev=.002)
    ob.rotation_euler.z=.18
    for sign in [1,-1]:
        q=Batch('blade_type')
        script(q,'lacquer',names[j][-2:],0,0,0,.329,.396,vertical=True)
        ob=q.end()
        ob.location=(x-sign*.048*cos(.18),y-sign*.048*sin(.18),z)
        ob.rotation_euler.z=.18-sign*pi/2

def accordion(s,x,y,w,n):
    for z in [.202,2.463]:
        s.box('iron',x+w/2,y,z,w+.043,.134,.061)
        s.box('zinc',x+w/2,y-.071,z+.014,w+.043,.015,.015)
    for k in range(n+1):
        px=x+w*k/n
        c=pick(['tin','zinc','sea','tin','slate'])
        s.box(c,px,y,1.326,.029,.062,2.227)
        s.box('iron',px-.012,y-.037,1.326,.009,.015,2.215)
        for j in range(4):
            z=.244+j*.545
            s.span('zinc',(px,y-.036,z),(px,y-.062,z),.012)
            if k==n: continue
            for i in [-1,1]:
                Y=y-.052-i*.009
                s.span('tin',(px,Y,z+.259+i*.25),(px+w/n,Y,z+.259-i*.25),.012,4)
            s.span('copper',(px+w/n*.5,y-.065,z+.259),(px+w/n*.5,y-.077,z+.259),.013)
    s.box('zinc',x,y-.009,1.32,.065,.084,2.3)
    s.box('iron',x,y-.064,1.32,.036,.032,.267)
    s.line('copper',[(x,y-.06,1.23),(x,y-.13,1.23),(x,y-.13,1.398),(x,y-.06,1.398)],.012,7)

def ceramic():
    for i,c in enumerate([(.55,.62,.538),(.63,.623,.493),(.32,.47,.41),(.504,.565,.487),(.185,.32,.325),(.385,.243,.195)]):
        k='tile%d'%i
        surface(k,c,.24,0,9)
        craft.grime(M[k],amount=.68,height=.63)
    s=Batch('harlequin')
    for xc in (X+.174,ROW[0][1]-.174):
        s.box('stone',xc,-.153,1.44,.32,.035,2.56)
        for i in range(TILE_ROWS):
            for l in range(TILE_COLUMNS):
                k=(4 if not (i%7) else 2 if (l+i)%2 else pick([0,1,3]))
                if rng.random()<.096: k=pick([1,3,5,4])
                if i*4+l in (6,7,17,28,38,62,63,81,113): k=5
                s.box('tile%d'%k,xc+(l-1.5)*.08,-.173+u(-.002,.002),.197+i*.08,.076,.019,.076,(0,u(-.021,.021),0))
        for z in [.215,1.01,2.502,2.637]:
            s.box('tile4',xc,-.16,z,.347,.094,.041)
        s.box('slate',xc,-.16,.17,.343,.115,.104)
    for i in range(22):
        for l in range(8):
            k=4 if l in [0,7] else pick([0,0,3,1,2])
            s.box('tile%d'%k,X+.41+i*.176,5.398,.25+.154*l,.17,.026,.148)
    s.end(bev=.0027)

def leadlight(s,x,y,z,w,h,m,n=3):
    s.box(m,x,y,z,w,.028,h)
    s.frame('wood',x,y-.032,z,w+.022,.065,h+.018,.044)
    r=(w-.058)/(2*n)
    for i in range(n):
        dx=x+(2*i+1-n)*r
        if i: s.box('copper',dx-r,y-.033,z,.011,.025,h-.058)
        for k in (-1,1):
            dz=z+k*(h*.5-.039)
            s.line('iron',[(dx-r,y-.044,dz-k*r),(dx,y-.044,dz),(dx+r,y-.044,dz-k*r),(dx,y-.044,dz-k*2*r),(dx-r,y-.044,dz-k*r)],.009,4)
            s.box(pick(['tile4','amber','dim','peach','jade']),dx,y-.029,dz-k*r,r*.86,.028,r*.86,(0,pi/4,0))

def doors():
    s=Batch('fanlights')
    for j,(a,b,h,d) in enumerate(ROW):
        n=FANLIGHTS[j]
        pitch=(b-a-.66)/n
        for i in range(n):
            leadlight(s,a+.33+(i+.5)*pitch,-.064 if j else .037,2.434,pitch-.014,.318,pick(['dim','glass','glass'] if j else ['pearl','pearl','wheat']),4)
    s.end()
    s=Batch('folded_steel_gate')
    accordion(s,X+3.07,-.066,1.16,15)
    for j in (1,2,3): accordion(s,ROW[j][0]+.4,-.148,1.21+.18*j,10+j)
    s.end()
    s=Batch('tea_shop_window')
    xc=X+.646
    s.frame('jade',xc,0,1.224,.63,.152,2.088,.058)
    s.box('wood',xc,.015,.595,.533,.073,.811)
    s.frame('teak',xc,-.041,.602,.476,.052,.655,.039)
    leadlight(s,xc,.013,1.603,.528,1.237,'reeded',3)
    for z in [1.331,1.927]:
        s.box('teak',xc,-.028,z,.516,.049,.029)
    for x in [X+1.005,X+3.01]:
        s.box('jade',x,.06,1.331,.086,.182,2.299)
        s.box('oak',x,-.044,1.331,.034,.039,2.299)
    s.box('teak',X+2.024,.035,2.276,2.127,.2,.061)
    s.end(bev=.002)

def animate(ob,axis,values,prop='rotation_euler',linear=False):
    for frame,val in values:
        getattr(ob,prop)[axis]=val
        ob.keyframe_insert(data_path=prop,index=axis,frame=frame)
    action=ob.animation_data.action
    action.name='EAST_act_'+ob.name[5:]
    if linear:
        for fc in action.fcurves:
            if fc.array_index==axis and fc.data_path==prop:
                for key in fc.keyframe_points: key.interpolation='LINEAR'

def fan():
    p=V((X+2.186,1.473,2.128))
    q=Batch('fan_drop')
    q.span('ink',p,(p.x,p.y,3.17),.021)
    q.span('sea',p+V((0,0,.789)),p+V((0,0,1)),.034,16,.122)
    q.span('jade',p,p+V((0,0,.16)),.129,16,.046)
    q.line('black',[p+V((.02,0,.012)),p+V((.089,0,.23)),p+V((.021,0,.49)),p+V((.018,0,.79))],.008)
    q.end()
    surface('enamel_fan',(.057,.192,.14),.386,.294,12,(.09,.073,.034))
    q=Batch('fan_rotor')
    q.span('jade',p+V((0,0,-.06)),p,.11,24,.134)
    q.span('copper',p+V((0,0,-.062)),p+V((0,0,-.07)),.074,20)
    q.ring('china',*p,.135,.007,24)
    for i in range(3):
        a=tau*i/3+.2
        def point(dx,dy,dz):
            return p+V((dx*cos(a)-dy*sin(a),dx*sin(a)+dy*cos(a),dz+dy*.393))
        blade=[(.106,-.03),(.58,-.076),(.645,-.058),(.66,.044),(.64,.071),(.109,.054)]
        vs=[point(dx,dy,dz) for dz in [-.019,-.01] for dx,dy in blade]
        q.add('enamel_fan' if i!=1 else 'ivory',vs,[(5,4,3,2,1,0),tuple(range(6,12))]+[(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)])
        q.span('iron',point(.092,.01,-.03),point(.19,0,-.027),.021)
        for r in [.513,.581]:
            for h0 in [.006,-.024]:
                q.span('ivory' if i!=1 else 'enamel_fan',point(r,-.071,h0),point(r,.071,h0),.007,6)
        for r in [.145,.176]:
            q.span('copper',point(r,.01,-.046),point(r,.01,-.02),.008)
    ob=q.end(p,bev=.001)
    animate(ob,2,[(0,.7),(121,.7+.086*121)],linear=True)

def bamboo_blind(x,y,z,w,h,label,upper=False):
    # Beaded bottom rail, uneven slat widths and sewn tapes. Swing around
    # the line through the brackets, including the lashings.
    q=Batch('brackets_'+label)
    q.span('reed',(x-w/2-.046,y,z),(x+w/2+.046,y,z),.039,12)
    for dx in [-.44,.44]:
        q.box('iron',x+dx*w,y/2,z,.034,-y+.064,.047)
        q.span('tin',(x+dx*w,y,z),(x+dx*w,-.05,z+.119),.011)
    q.end()
    s=Batch(label)
    count=int(h/.023)
    stripe='oak' if upper else 'blind'
    for i in range(count):
        dz=h/count
        m=stripe if i not in [2,3,count-5,count-6] else 'paper'
        if rng.random()<.096: m='reed' if upper else 'lacquer'
        bend_box(s,m,x+u(-.008,.007),y+u(-.002,.002),z-(i+.5)*dz,w+u(-.007,.009),.011,dz-.0018,u(-.26,.21),16,0)
    for dx in [-.477,-.398,-.127,.178,.399,.473]:
        bend_box(s,'wood' if upper else 'lacquer',x+dx*w,y-.009,z-h*.5,.017,.007,h,0,20,2)
        for j in range(1,count,4):
            s.box('paper',x+dx*w,y-.015,z-h*j/count,.007,.006,.032)
    for i in range(3):
        s.line(stripe,[(x+w*(j/16-.5),y,z-h+.018*i) for j in range(17)],.028,10)
    for j in range(12):
        dx=pick([-.477,.399,-.398]) + u(-.016,.016)
        s.line('paper',[(x+dx*w,y-.016,z-h),(x+dx*w+.002,y-.018,z-h-.036),(x+dx*w+u(-.022,.019),y+u(-.028,.025),z-h-u(.049,.139))],.0035,4)
    blind_ties(s,x,y,z,w,h)
    split_reeds(s,x,y,z,w,h)
    reed_emblem(s,x,y,z,w,h,count)
    ob=s.end((x,y,z))
    blind_motion(ob)
    scale=.61 if upper else 1
    keys=[(-8,-.17),(6,-.049),(17,-.178),(23,-.14),(32,-.427),(37,-.356),(43,-.402),(54,-.037),(62,-.196),(69,-.126),(76,-.066),(85,-.153),(94,-.397),(101,-.293),(113,-.031),(124,-.18)]
    animate(ob,0,[(f+(4 if upper else 0),v*scale) for f,v in keys])
    animate(ob,1,[(f+(2 if upper else 0),-v*.063) for f,v in keys])

def furniture():
    chairs=Batch('tea_chairs')
    tables=Batch('tea_tables')
    ware=Batch('tea_service')
    # positions and individual seat azimuths
    plan=[(1.69,.74,[.05,2.97,1.61]),(3.46,1.7,[1.82,-1.46]),(1.53,2.48,[.15,3.11]),(1.1,4.17,[.28,2.12,-1.26]),(3.16,4.13,[.12,2.9,-1.68])]
    for k,(dx,y,angles) in enumerate(plan):
        x=X+dx
        r=u(.363,.409)
        tables.span('wood',(x,y,FLOOR+.678),(x,y,FLOOR+.741),r,24)
        tables.span(pick(['oak','wood','stone','ivory']),(x,y,FLOOR+.74),(x,y,FLOOR+.756),r+.007,28)
        tables.ring('copper',x,y,FLOOR+.722,r,.007,24)
        for i in range(4):
            a=tau*i/4+.28*k
            tables.span('teak',(x+.273*cos(a),y+.273*sin(a),FLOOR-.002),(x+.181*cos(a),y+.181*sin(a),FLOOR+.68),.025,7,.036)
            tables.span('wood',(x+.229*cos(a),y+.229*sin(a),FLOOR+.294),(x,y,FLOOR+.31),.023)
        for i in range(CHAIRS[k]):
            a=angles[i]
            offset=u(.48,.61)
            cx=x+cos(a)*offset; cy=y+sin(a)*offset
            a+=u(-.28,.28)
            chair(chairs,cx,cy,FLOOR,a,pick(['sea','oak','wood','jade','wood']))
        for i in range(WARE[k]):
            a=i*tau/8+.8*k; dr=u(.214,.29) if i<8 else (i-8)*.151
            px=x+cos(a)*dr; py=y+sin(a)*dr
            vessel(ware,px,py,FLOOR+.756,i in (1,8))
    # Stack against the rolled gate
    for i in range(STACKED_SEATS):
        chair(chairs,X+3.714,.301+i*.044,FLOOR+.104*i,pi*.5+u(-.021,.021),'lacquer' if i==2 else 'jade')
    chairs.end()
    tables.end(bev=.001)
    ware.end()

def chair(s,x,y,z,a,m):
    def p(r,d,h):
        return (x+cos(a)*r-sin(a)*d,y+sin(a)*r+cos(a)*d,z+h)
    s.box(m,x,y,z+.412,.345,.342,.039,(0,0,a))
    s.box('reed',x,y,z+.433,.288,.299,.008,(0,0,a))
    for side in [-1,1]:
        s.span(m,p(-.193,.174*side,0),p(-.133,.151*side,.408),.019)
        s.span(m,p(.182,.171*side,0),p(.14,.147*side,.43),.019)
        s.span(m,p(.14,.147*side,.43),p(.207,.161*side,.819),.017)
        s.span(m,p(-.174,.164*side,.179),p(.166,.164*side,.179),.014)
    for h in [.651,.777]:
        s.box(m,*p(.142+(h-.4)*.15,0,h),.028,.355,.073,(0,.15,a))
    for d in [-.107,0,.107]:
        s.span(m,p(.145,d,.42),p(.182,d,.658),.012)

def vessel(s,x,y,z,tin=False):
    if tin:
        r=u(.043,.062); h=u(.13,.211)
        s.span(pick(['lacquer','blue','jade','oak']),(x,y,z),(x,y,z+h),r,10)
        s.span('letter',(x,y,z+.033),(x,y,z+h-.038),r+.002,10)
        s.span('tin',(x,y,z+h-.017),(x,y,z+h+.006),r+.003,10)
        s.box('vermilion',x,y-r,z+h*.5,.047,.009,h*.37)
    else:
        m=pick(['china','china','paper','sea'])
        s.span(m,(x,y,z),(x,y,z+.009),.053,10,.058)
        s.span(m,(x,y,z+.008),(x,y,z+.066),.025,10,.043)
        s.span('blue',(x,y,z+.049),(x,y,z+.055),.041,10)
        s.span('wood',(x,y,z+.065),(x,y,z+.067),.037,10)

def teahouse():
    s=Batch('back_bar')
    s.box('stone',X+2.829,3.259,1.608,2.985,.138,2.862)
    for i in range(5):
        leadlight(s,X+1.705+i*.491,3.142,2.039,.492,1.221,pick(['wheat','pearl','dim','amber']),3)
    tea_shelves()
    s.box('jade',X+2.978,2.773,.634,2.308,.42,.91)
    s.box('wood',X+2.978,2.768,1.112,2.344,.53,.051)
    for i in range(8):
        s.frame('sea',X+1.98+i*.283,2.552,.661,.264,.04,.767,.036)
        s.box('copper',X+1.98+i*.283,2.527,.969,.075,.039,.016)
    for x in [X+.37,X+4.13]:
        s.box('teak',x,2.7,1.13,.056,5.4,.068)
        for i in range(20):
            s.box('sea',x, .134+i*.267,.65,.027,.26,.929)
    s.end()
    furniture()
    fan()
    for i in range(3):
        tasseled_ticket(X+1.124+i*.145,-.126,2.274,i)
    bamboo_blind(X+3.212,-.217,2.642,1.814,1.065,'maroon_blind')

def paper_details():
    # Scarred menu planks, rice paper strips, hand-cut lead tags.
    s=Batch('menu')
    x=X+.634; y=-.112
    s.line('iron',[(x-.166,y,.969),(x,-.048,1.133),(x+.166,y,.972)],.005)
    s.box('teak',x,y,.689,.493,.045,.612)
    for i in range(4):
        dx=x+(i-1.5)*.111
        s.box('oak',dx,y-.029,.702,.104,.022,.577,(0,u(-.011,.011),0))
        # Water, mountain tea, rice tea, brewed tea
        script(s,'ivory',['\u767d\u6c34','\u5c71\u8336','\u7c73\u8336','\u8336\u6c34'][i],dx,y-.043,.856,.083,.101,vertical=True)
        # 1, 3 and 2 fen, then 1 jiao
        script(s,'letter',['\u4e00\u5206','\u4e09\u5206','\u4e8c\u5206','\u4e00\u89d2'][i],dx,y-.043,.552,.073,.091,vertical=True)
        s.span('tin',(dx,y-.041,.969),(dx,y-.052,.969),.009)
    for i in range(58):
        dx=x+u(-.207,.207); z=u(.44,.94)
        s.box(pick(['teak','reed']),dx,y-.042,z,.005,.003,u(.012,.057),(0,u(-.167,.068),0))
    for i in range(NOTICES):
        interior=i>5
        px=X+u(1.4,4.17) if interior else X+.171+u(-.06,.056)
        py=2.841 if interior else -.186
        pz=u(2.34,2.603) if interior else (1.17+.165*i)
        w=u(.092,.168); h=u(.135,.243)
        c=pick(['paper','china','vermilion','ivory','paper'])
        angle=u(-.133,.135)
        s.box(c,px,py-i*.0007,pz,w,.002,h,(0,angle,0))
        if not interior:
            # Tea and rice labels
            script(s,'ink',['\u5c71\u8336','\u8336','\u5927\u7c73','\u8336\u6c34','\u7c73','\u5c71'][i],px,py-.002-i*.0007,pz,.064,.067,vertical=True)
        for k in range(2):
            for l in range(5):
                tw,th=w*u(.12,.254),h*u(.031,.081)
                if interior:
                    s.box('ink' if c!='vermilion' else 'black',px+(k-.5)*w*.39,py-.002-i*.0007,pz+(l-2)*h*.134,tw,.001,th)
        s.box('oak',px,py-.004-i*.0007,pz+h*.47,.026,.008,.02)
    s.end()

# The projecting upper rooms. Glazing is a reflection layer over actual
# pleated cloth, set back inside a shallow boarded box.
def glazing():
    surface('pane',(.082,.122,.151),.148,.41,4)
    nt=M['pane'].node_tree
    p=craft.principled(M['pane'])
    t=nt.nodes.new('ShaderNodeBsdfTransparent')
    t.inputs[0].default_value=(.934,.971,.935,1)
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.156
    nt.links.new(t.outputs[0],mix.inputs[1]);nt.links.new(p.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    surface('lace',(.85,.627,.37),.76,0,7,emit=.48)
    surface('saffron',(.91,.452,.166),.84,0,5,emit=.45)
    surface('sky_linen',(.344,.446,.494),.86,0,8,emit=.28)
    surface('moss',(.075,.125,.072),.79,0,7)
    surface('carmine',(.272,.048,.047),.76,0,5)
    surface('mail',(.132,.173,.175),.56,0,6)
    surface('faded',(.308,.319,.184),.64,0,2.6,(.13,.084,.061))
    surface('walnut',(.165,.067,.03),.44,0,3.9,(.053,.03,.024),(1,1.5,8))
    surface('chalk',(.633,.537,.386),.62,0,3.7,(.216,.132,.077))
    surface('aubergine',(.144,.063,.071),.68,0,9)
    surface('claret',(.312,.104,.063),.67,0,9)
    surface('pot',(.382,.177,.092),.54,0,5)
    surface('potgreen',(.126,.216,.179),.28,.09,6)
    surface('glaze',(.129,.189,.243),.31,.09,6)
    surface('brass_wire',(.624,.397,.162),.405,.47,9)
    surface('old_wrap',(.516,.156,.128),.83,0,11,(.303,.113,.128),(3,1,.44))
    surface('down',(.858,.58,.103),.58,0,11)
    surface('bird',(.237,.133,.051),.54,0,12)
    surface('cord',(.386,.296,.157),.78,0,7)
    surface('fibre',(.56,.391,.173),.62,0,11)
    surface('dust',(.344,.307,.256),.82,0,4)
    surface('patina',(.149,.232,.2),.42,.56,5.1,(.263,.084,.031))
    surface('flood',(.137,.142,.113),.81,0,4)
    surface('rain',(.123,.149,.138),.43,.38,4,(.086,.062,.042))
    surface('smut',(.077,.072,.057),.88,0,4)
    surface('pale',(.428,.455,.361),.75,0,5)
    surface('rose',(.591,.191,.168),.61,0,7)

def curtain(s,x,y,top,w,h,m,side,opened=0,hero=False):
    cols,rows=(30,26) if hero else (10,6)
    phase=u(0,tau)
    length=h*u(.945,1.008); n=pick([3.5,4,4.34])
    def cloth(a,b):
        amp=.026+.018*b if hero else .008
        wave=sin(a*n*tau+phase+.76*sin(b*5+phase))
        tuck=math.exp(-((b-(.548 if x>X+2.29 else .682))*4.1)**2)
        gap=opened*(.32*b+.93*tuck)
        dx=w*a*(1-gap)+w*.031*b*cos(b*7+phase)
        dy=wave*amp+.01*cos(4*b-5*a)-.029*b*b
        dz=.009*b*wave+.114*b*a*tuck*opened-.009*b*b*sin(7*a+phase)
        if hero and m=='saffron':
            # Two slipped loops. The opposite end stays taut under the rail.
            dz-=(.276*a**2+.023*a*sin(4*a))*(1-b)**1.4
            dx-=.064*a*(1-b)**3
            dy-=.025*a*(1-b)**2
        if hero and X+1.32<x<X+3.29:
            # Draw the lower fabric back from the workbench and fan guard.
            dy+=max(0,min(1,(b-.47)*6))*(.052-.59*dy)
        if hero:
            dx+=.011*sin(3.6*a+10*b+phase)*b
            dy+=.013*sin(17*a+9*b+phase)*cos(13*a-16*b)
            dz+=.006*cos(8*a+8*b+phase)*b
        return (x+side*dx,y+dy,top-length*b+dz)
    clothgrid=[cloth(i/cols,j/rows) for j in range(rows+1) for i in range(cols+1)]
    fs=[]; hem=[]
    for j in range(rows):
        for i in range(cols):
            q=j*(cols+1)+i
            (hem if (j in [rows-3,rows-1] and hero) else fs).append((q,q+1,q+cols+2,q+cols+1))
    s.add(m,clothgrid,fs)
    if hero:
        s.add('saffron' if m=='lace' else 'lace',clothgrid,hem)
        s.line('reed',[cloth(i/cols,0) for i in range(cols+1)],.007)
        if m=='saffron':
            loose=V(cloth(.997,0))
            for i in (0,1):
                s.line('ivory',[loose+V((.012*i,0,.004)),loose+V((.023*i,.006,.033)),loose+V((.027*i,-.022,-.052-i*.036))],.004)
        if opened>.28:
            pts=[V(cloth(i/cols,.548 if x>X+2.29 else .682))-V((0,.011,0)) for i in range(cols+1)]
            s.line('lacquer',pts,.015)
            p=pts[-1]
            s.line('carmine',[p,p+V((.02,-.022,-.091)),p+V((.018,-.006,-.19))],.009)

def moving_curtain(x,y,top,w,h,m,side,opened,delay):
    q=Batch('draught')
    curtain(q,x,y,top,w,h,m,side,opened,True)
    ob=q.end((x,y,top))
    curtain_pattern(ob,m)
    ob.shape_key_add(name='EAST_still')
    ob.data.shape_keys.name='EAST_linen'
    for k in range(2):
        key=ob.shape_key_add(name='EAST_billowing_%d'%k)
        for pt in key.data:
            dx,dy,dz=pt.co
            a=min(1,abs(dx)/w)
            b=min(1,max(0,-dz/h))
            if not k:
                pt.co.x+=(.11 if m=='sky_linen' else .195)*a**1.6*b*(1+.26*sin(b*7))
                pt.co.y-=.027*(b**1.7)*a
                pt.co.z+=.038*b**2*a
            else:
                pt.co.x-=.088*b*a*(.69+.28*cos(b*11))
                pt.co.z+=.037*b**2*a*sin(a*7)
                pt.co.y+=.026*b*cos(3*dx+dz)
        keys=[(0,.12),(11,.32),(20,.06),(29,.82),(36,.98),(44,.49),(54,.21),(63,.06),(79,.24),(91,.87),(100,.66),(110,.05),(124,.2)]
        for frame,value in keys:
            key.value=(value if not k else 1-value)
            key.keyframe_insert(data_path='value',frame=frame+delay+6*k)
    ob.data.shape_keys.animation_data.action.name='EAST_curtain_wind'

def shutter(x,y,z,width,h,direction,angle,m,style,index):
    s=Batch('louvre' if not style else 'boarded_shutter')
    xx=x+direction*width*.5
    s.frame(m,xx,y,z,width,.058,h,.044)
    if style==0:
        n=int(h*.92/.066)
        for i in range(n):
            bad=i in ((1,4,9,15) if index==0 and direction==1 else (2,7,12,17) if index==0 else ((index*7+4)%n,))
            theta=.56+u(-.06,.07)
            slat=pick([m,m,m,'jade','walnut'])
            dx=direction*u(.001,.023) if bad else 0
            s.box(slat,xx+dx,y-.002+u(-.004,.004),z-h/2+.084+i*(h-.169)/(n-1),width-.08,.021,.068,
                  (theta-(.49 if bad else 0),u(-.015,.015)+((-.098 if i%2 else .124) if bad else 0),0))
        s.box(m,xx,y-.019,z-.163,width-.075,.047,.067)
    else:
        for i in range(4):
            s.box(pick([m,m,'walnut','wood']),xx+(i-1.5)*(width-.075)/4,y,z,(width-.088)/4,.042,h-.079)
        for dz in [-.315,.324]:
            s.box(m,xx,y-.031,z+dz*h,width,.035,.09)
        s.span('oak',(x+direction*.028,y-.037,z-h*.27),(x+direction*(width-.028),y-.037,z+h*.27),.029,4)
        for t in [.031,.111,.189]:
            s.box('ink',xx,y-.025,z+.22*h-t,width*.48,.01,.021)
    for dz in [-.34,.32]:
        s.box('tin',x+.164*direction*width,y-.043,z+dz*h,.336*width,.027,.048)
        s.span('iron',(x,y-.023,z+dz*h-.051),(x,y-.023,z+dz*h+.051),.019)
        for n in (1,2):
            px=x+.118*direction*n*width
            s.span('iron',(px,y-.064,z+dz*h),(px,y-.05,z+dz*h),.009)
    ob=s.end((x,y,z),bev=.002 if index<4 else 0)
    ob.rotation_euler.z=-direction*angle

def grille(s,x,y,z,w,h,style):
    s.frame('iron',x,y,z,w,.027,h,.024)
    count=max(4,int(w/.127))
    for k in range(1,count):
        xx=x+(k/count-.5)*w
        s.span('iron',(xx,y,z-h/2),(xx,y,z+h/2),.009,5)
    for k in (-1,1):
        zz=z+k*h*.238
        s.box('iron',x,y-.006,zz,w,.019,.023)
        if style==0:
            for i in range(count):
                xx=x+(i/count-.5)*w
                s.line('tin',[(xx,y,zz),(xx+.5*w/count,y,zz-k*.095),(xx+w/count,y,zz)],.008,4)

def chambers(j,f,z,a,b,n):
    hero=j==0
    pitch=(b-a-.67)/n
    zz=z+1.37
    yy=-.33 if hero else -.148
    h=1.81 if hero else 1.59
    s=Batch('reveals_%d_%d'%(j,f))
    q=Batch('cloth_and_grills')
    wood=['teak','jade','chalk','oak'][j]
    for i in range(n):
        x=a+.335+pitch*(i+.5)
        t=zz+h/2
        glow=[['glass','amber','wheat','dim'],['glass','dim','pearl','glass'],['wheat','glass','dim','glass'],['pearl','dim','glass','amber']][j][(i+f)%n]
        # deep cavity with vented sides
        s.box(glow,x,-.022,zz,pitch-.033,.035,h-.056)
        for sign in (-1,1):
            s.box(wood,x+sign*(pitch-.046)/2,yy/2,zz,.047,-yy,h)
            s.box('wood',x,yy/2,zz+sign*(h-.05)/2,pitch-.045,-yy,.056)
        s.box('pane',x,yy-.01,zz,pitch-.08,.016,h-.061)
        s.frame(wood,x,yy-.049,zz,pitch-.019,.084,h,.06)
        s.box('wood',x,yy-.085,zz+.42,pitch-.072,.051,.058)
        s.box(wood,x,yy-.063,zz-.204,.036,.042,h-.531)
        if not hero:
            for side in [-1,1]:
                curtain(q,x-side*(pitch/2-.038),-.081,t-.048,pitch*u(.39,.61),h-.072,
                        pick(['faded','paper','sea','rose','sky_linen','lace'] if glow!='glass' else ['oak','jade','sea','teak']),side,u(.01,.72))
            if (i+f)%2==0 or (i==0 and f==1 and j==1): grille(q,x,-.294,zz,pitch-.047,h-.019,(f+i+j)%2)
            if i==1 and j in (1,2,3):
                # posters taped over cracked pane
                q.box('paper',x+.131,-.17,zz-.277,.209,.004,.326,(0,.084,0))
                crack_pane(q,x+.131,-.17,zz-.277,j*3+f)
                for k in range(6):
                    q.box('smut',x+.124,-.174,zz-.164-.033*k,u(.08,.169),.002,.007)
            if i in (0,2) and f<2:
                for side in (-1,1):
                    width=min(.495,pitch*.467)
                    shutter(x-side*(pitch/2-.055),-.325,zz,width,h,side,pick([.181,.75,1.26,2.17,.13]),pick(['jade','sea','wood','chalk','faded']),int(i==2 and j==1),4+j*10+f*4+i)
            continue
        for side in (-1,1):
            xx=x-side*(pitch/2-.038)
            if i in (1,2):
                moving_curtain(xx,-.159,t-.097,.44 if i==1 else (.355 if side>0 else .487),h-.146,
                             ('saffron' if side==-1 else 'lace') if i==1 else ('sky_linen' if side<0 else 'lace'),side,
                             (.477 if i==1 else .568) if side==1 else (.412 if i==1 else 0),2*i+side*3)
            else:
                curtain(q,xx,-.14,t-.043,.474,h-.12,pick(['moss','aubergine','rose','mail']),side,.16,True)
        # Transom screen with hooked corners and tinted insets
        for k in range(4):
            dx=x+(k-1.5)*.214
            y=yy-.059
            q.frame('walnut',dx,y,zz+.641,.217,.033,.403,.021)
            q.box(pick(['glaze','dim','jade','carmine','wheat']),dx,y+.024,zz+.638,.101,.018,.101,(0,pi/4,0))
            q.line('oak',[(dx-.103,y,zz+.64),(dx,y,zz+.829),(dx+.103,y,zz+.64),(dx,y,zz+.456),(dx-.103,y,zz+.64)],.014,5)
        for side in (-1,1):
            s.box('oak',x+side*.234,yy-.058,zz-.248,.425,.039,.032)
            s.box('copper',x+side*.036,yy-.105,zz-.196,.033,.023,.087)
            q.span('ink',(x+side*.037,yy-.121,zz-.22),(x+side*.037,yy-.148,zz-.22),.014)
        s.box('wood',x,yy*.5,z+.225,pitch-.014,-yy,.474)
        s.frame('walnut',x,yy-.033,z+.259,pitch-.042,.078,.39,.045)
        s.frame('oak',x,yy-.049,z+.259,pitch-.182,.064,.246,.021)
        s.box('jade',x,yy-.034,z+.259,pitch-.225,.024,.224)
        s.box('walnut',x,yy-.046,z+.259,.132,.059,.132,(0,pi/4,0))
        if i in [0,3]:
            for side in (-1,1):
                angle=(.106 if side>0 else .555) if not i else (.271 if side==1 else .085)
                shutter(x-side*(pitch/2-.052),-.45,zz-.202,.435,h-.434,side,angle,
                        'jade' if side>0 else 'sea' if not i else 'walnut',int(i==3),i)
    s.end(bev=.0036)
    q.end()
    if hero:
        s=Batch('bay_sills')
        for dz,w,y0,m in [(.01,.677,-.333,'wood'),(.446,.532,-.263,'walnut'),(.488,.508,-.253,'oak'),(2.307,.492,-.239,'teak'),(2.462,.518,-.253,'walnut')]:
            s.box(m,(a+b)*.5,y0,z+dz,b-a-.485,w,.083)
        for i in range(5):
            x=a+.335+i*pitch
            s.box('teak',x,-.33,z+1.248,.089,.197,2.366)
            s.box('oak',x,-.424,z+1.25,.021,.019,2.353)
            for h0 in [.1,.409,2.227,2.349]:
                s.box('walnut',x,-.326,z+h0,.136,.242,.074)
        s.end(bev=.004)

def hood(s,x,z,w,depth,rise,material,hero=False):
    # Corrugated rain hoods folded from several sheets. Use actual flutes
    # for scalloped eave and alternating highlights on the underside.
    y=-depth
    n=max(6,int(w/(.078 if hero else .114)))
    step=w/n
    phase=u(0,1)
    def point(i,front,offset=0):
        fx=i/n
        wob=.017*sin(12*fx+phase)*front+.009*cos(7*fx+phase)
        return (x+(fx-.5)*w,y*front+.016*(1-front),
                z+rise*(1-front)+.014*sin(i*tau)+wob+offset)
    steps=8 if hero else 4
    for i in range(n):
        m=material if (i//7)%3!=1 else 'patina' if hero else 'tin'
        for l in range(steps):
            p=i+l/steps; q=i+(l+1)/steps
            s.face(m,[point(p,1),point(q,1),point(q,0),point(p,0)])
            if hero:
                s.face(m,[point(p,1),point(p,1,-.018),point(q,1,-.018),point(q,1)])
        if hero and not i%2:
            for u0 in (.24,.87):
                a=point(i+.25,u0)
                s.span('zinc',a,point(i+.25,u0,.013),.011,6)
        if not i%8:
            s.span('tin',point(i+.25,1,.005),point(i+.25,0,.005),.009,5)
    s.box('tin',x,-.023,z+rise+.031,w,.048,.102)
    for dx in (-w*.409,0,w*.409):
        xx=x+dx
        s.span('iron',(xx,-.045,z-.12),(xx,y+.069,z-.042),.018,6)
        s.span('tin',(xx,-.016,z+rise-.054),(xx,y+.069,z-.061),.025,4)
        s.box('iron',xx,-.039,z+.035,.073,.05,.39)
        if hero:
            s.span('zinc',(xx,-.053,z+rise+.243),(xx,y+.078,z+.06),.008)
            s.box('iron',xx,-.041,z+rise+.243,.079,.065,.119)
            s.span('zinc',(xx,-.07,z+rise+.243),(xx,-.092,z+rise+.243),.016,8)
    s.box('walnut',x,y+.087,z-.048,w-.057,.048,.057)

def balconies(j,f,a,b,z,n):
    s=Batch('sunshades')
    pitch=(b-a-.67)/n
    x=(a+b)/2
    w=b-a
    if not j:
        hood(s,x,z+2.464,w-.134,-APRON-.02,.304,'tin',True)
        s.end()
        s=Batch('wet_sill')
        s.box('teak',x,-.36,z+.01,w-.25,.661,.084)
        s.box('rain',x,-.663,z+.052,w-.214,.108,.024)
        for i in range(7):
            px=a+.309+i*(w-.618)/6
            s.box('walnut',px,-.414,z-.067,.119,.598,.101)
            s.box('oak',px,-.658,z-.124,.097,.092,.034)
            s.span('iron',(px,-.687,z-.081),(px,-.722,z-.081),.014)
        s.end(bev=.003)
        return
    split=2 if j==1 and not f else 1
    for i in range(0,n,split):
        hood(s,a+.335+pitch*(i+.5*split),z+2.17+u(-.019,.07),pitch*split-.016,u(.516,.787),u(.18,.36),['tin','tin','jade','patina'][j])
    s.end()
    s=Batch('balconies')
    m=['tin','ivory','jade','clay'][j]
    for dz,dep,th,mat in [(-.029,.877,.172,'slate'),(.062,.896,.037,m),(-.127,.784,.047,m)]:
        s.box(mat,x,-dep/2,z+dz,w-.146,dep,th)
    for i in range(n+1):
        xx=a+.228+i*(w-.456)/n
        s.box(m,xx,-.792,z+.538,.091,.12,.921)
        s.box('stone',xx,-.793,z+.976,.148,.16,.095)
        s.box('stone',xx,-.436,z-.146,.138,.796,.192)
        s.span('stone',(xx,-.701,z-.159),(xx,-.128,z-.468),.057,4,.12)
    for h in [.213,.872,1.014]:
        s.box(m,x,-.801,z+h,w-.32,.069,.051)
    count=int(w/.147)
    for i in range(count):
        x0=a+.228+i*(w-.456)/count
        x1=x0+(w-.456)/count
        xm=(x0+x1)*.5
        if j==1:
            s.span('iron',(xm,-.785,z+.184),(xm,-.785,z+.871),.012)
            s.line('sea',[(x0,-.796,z+.841),(xm,-.804,z+.718),(x1,-.796,z+.841)],.012,4)
        elif j==2:
            s.box('jade',xm,-.808,z+.49,.114,.037,.721,(0,0,.29))
        else:
            s.line('ink',[(x0,-.816,z+.199),(xm,-.816,z+.781),(x1,-.816,z+.199)],.014,5)
            s.box('copper',xm,-.81,z+.793,.047,.042,.079)
    s.end()

def roof(j,a,b,h,d):
    s=Batch('roof_edges')
    x=(a+b)/2; w=b-a
    # grey ceramic parapet coping with the end disks and bead mouldings
    mat=['slate','stone','clay','lime3'][j]
    s.box(mat,x,-.138,h-.097,w-.056,.373,.142)
    s.box('rain',x,-.239,h-.107,w-.012,.228,.055)
    s.box(mat,x,-.109,h-.282,w-.085,.235,.051)
    for i in range(CORNICE_ENDS):
        xx=a+.117+i*(w-.234)/20
        if j in (1,3):
            s.box(mat,xx,-.172,h+.059,.136,.185,.166+u(-.01,.017))
            s.box('stone',xx,-.171,h+.14,.164,.22,.047)
            continue
        r=(w-.328)/40
        start=-.421+u(-.019,.024)
        end=.369
        m=pick(['slate','ink','rain','jade','rain'])
        z=h+u(.021,.052)
        if j==0:
            z+=.016*cos(4.31*i)
            if i in (2,6,10,14):
                start+=.069
                z-=.032
        s.span(m,(xx,start,z),(xx,end,z+.115),r*.858,12,r*.971)
        if not j:
            petal_tile(s,xx,start-.027,z,r,i in [2,9,15])
        else:
            s.span('rain',(xx,start-.015,z),(xx,start+.025,z),r,14)
            s.span('slate',(xx,start-.031,z),(xx,start-.018,z),r*.687,12)
        if j or i not in (4,8,13):
            s.box('wood' if j or i not in [1,6,9,12] else 'rain',xx,-.142,h-.206,r*.973,.285,.139,(0,.052*sin(i*3.713),0))
    for i in range(3):
        px=a+w*(.18+i*.283+u(-.043,.036))
        s.box('tin',px,.38,h+.151,.325,.46,.027,(.17,0,.044))
        s.box('clay',px,.383,h+.202,.19,.098,.081,(.17,0,u(-.18,.18)))
    for sign in [-1,1]:
        px=x+sign*(w/2-.104)
        s.box(mat,px,d/2-.23,h-.071,.19,d-.157,.241)
        s.box('stone',px,-.192,h+.024,.201,.281,.244)
        s.box('rain',px,-.194,h+.157,.205,.309,.057)
    # rooftop utility risers and aerials
    for i in range(AERIALS[j]):
        xx=a+w*(.25+i*.423)+u(-.09,.084); y0=u(.66,1.26)
        top=h+u(1.23,1.817)
        tilt=u(-.101,.084)
        s.span('iron',(xx,y0,h-.03),(xx+tilt,y0,top),.022)
        s.box('stone',xx,y0,h+.086,.227,.241,.19)
        for off in [-1,1]: s.sag('iron',(xx+tilt,y0,top-.46),(xx+.765*off,y0+.46,h),.028,.006)
        s.span('tin',(xx+tilt-.63,y0-.24,top),(xx+tilt+.74,y0+.28,top),.013)
        for k in range(9):
            dx=-.54+.151*k; r=.464-.032*k
            s.span('zinc',(xx+tilt+dx-r*.434,y0+dx*.38+r,top+.017),(xx+tilt+dx+r*.434,y0+dx*.38-r,top+.017),.009,5)
        s.sag('black',(xx+tilt,y0,top-.6),(xx-.203,-.148,h),.312,.008)
    if j!=2:
        xx=a+w*.706; y=d*.38
        for i in range(4):
            px=xx+.39*cos(i*pi*.5); py=y+.39*sin(i*pi*.5)
            s.box('iron',px,py,h+.272,.052,.052,.544)
        s.span('tin',(xx,y,h+.5),(xx,y,h+1.526),.547,28)
        for z in [.532,.743,1.021,1.28,1.494]: s.ring('rain',xx,y,h+z,.547,.021,22)
        s.span('zinc',(xx,y,h+1.517),(xx,y,h+1.683),.565,28,.131)
        s.span('iron',(xx,y,h+1.679),(xx,y,h+1.733),.147,16)
        s.line('patina',[(xx,y,h+.514),(xx,y,h+.22),(xx+.61,y,h+.22),(xx+.61,y,h-.011)],.029,8)
    s.end()

def bamboo(s,a,b,r):
    a,b=V(a),V(b)
    count=max(2,int((b-a).length/.302))
    s.span('reed',a,b,r,8,r*.844)
    for i in range(count):
        c=a.lerp(b,(i+u(.19,.52))/count)
        s.span('oak',c-(b-a).normalized()*.008,c+(b-a).normalized()*.013,r*1.12,8)

def services(j,a,b,h,d):
    s=Batch('rainwater_and_services')
    for i in range(PIPES[j]):
        x=[a+.073,b-.091,a+.211][i]
        r=[.052,.031,.025][i]
        y=-.245-i*.068
        material=['tin','jade','iron'][i]
        s.line(material,[(x,-.061,h-.079),(x,y,h-.326),(x,y,3.812),(x,-.365,3.605),(x,-.375,3.391),(x,y,3.154),(x,y,.459),(x,y-.125,.266),(x,y-.125,.166)],r,12)
        for z in [h-.429,5.224,4.317,3.862,2.151,1.232,.581]:
            s.span('tin',(x,y,z-.028),(x,y,z+.028),r+.012,10)
            s.box('iron',x,y*.5,z,.039,-y,.036)
        z=u(.528,2.1)
        for k in range(5):
            s.span(pick(['zinc','iron','tin']),(x,y,z+.021*k),(x,y,z+.021*k+.018),r+.007,11)
    for i in range(METERS[j]):
        x=(b-.205 if not j else a+.189)
        z=1.374+.422*i
        s.box('walnut',x,-.183,z,.238,.079,.383)
        s.box('mail',x,-.245,z,.198,.115,.314)
        s.box('black',x,-.311,z+.047,.169,.03,.154)
        s.span('paper',(x,-.337,z+.047),(x,-.312,z+.047),.064,16)
        s.span('ink',(x,-.342,z+.047),(x,-.336,z+.047),.039,16)
        s.box('chalk',x,-.35,z+.064,.071,.018,.024)
        s.box('iron',x,-.314,z-.102,.144,.019,.06)
        s.sag('iron',(x,-.28,z-.157),(x+.133,-.265,z+.372),.202,.011)
    for k in range(4):
        z=h-.392-.062*k
        s.sag('black',(a+.068,-.304,z),(b-.08,-.277,z+u(-.021,.15)),u(.129,.399),u(.006,.014))
        for x in [a+.066,b-.074]:
            s.span('ink',(x,0,z),(x,-.325,z),.012)
            s.span('chalk',(x,-.271,z),(x,-.307,z),.028)
    for i in range(2):
        s.sag('iron',(a+.168,-.347,3.397-i*.049),(b-.078,-.348,3.464-i*.038),u(.089,.153),.009)
    s.end()
    # Disused porcelain shades and their wall cradles.
    q=Batch('dead_lights')
    for i in range(PORCH_LAMPS):
        xx=a+(b-a)*(.139+.233*i)
        z=h-.471 if i%2 else 3.429
        if j==0 and i==2: z=h-.391
        if j==0 and i==0: xx=a+.901
        q.line('iron',[(xx,-.101,z),(xx,-.517,z),(xx,-.517,z-.12)],.016)
        q.span('jade',(xx,-.517,z-.093),(xx,-.517,z-.19),.038,12,.115)
        q.span('chalk',(xx,-.517,z-.213),(xx,-.517,z-.188),.032,10,.04)
        q.span('china',(xx,-.517,z-.26),(xx,-.517,z-.213),.015,10,.032)
        q.span('tin',(xx,-.517,z-.189),(xx,-.517,z-.196),.117,16)
        q.sag('ink',(xx,-.395,z),(xx+.165,-.204,z+.09),.083,.009)
    q.end()

def add_motion(ob,offset,scale=1):
    keys=[(-6,.062),(9,-.036),(19,.037),(29,-.087),(36,-.147),(45,-.071),(54,.042),(64,-.045),(72,.055),(82,-.019),(93,-.139),(98,-.088),(110,.033),(123,-.076)]
    animate(ob,1,[(f+offset,r*scale*1.53) for f,r in keys])
    animate(ob,2,[(f+offset+3,-r*2.41*scale) for f,r in keys])
    animate(ob,0,[(f+offset+5,r*.153*scale) for f,r in keys])

def oval(s,m,p,abc,ax=0,n=12,lat=8):
    # Ellipsoid with a tipped long axis for the songbird breast and folded wings
    a,b,c=abc
    mat=Euler((0,ax,0)).to_matrix()
    pts=[]
    for i in range(lat+1):
        t=(i/lat-.5)*pi
        for j in range(n):
            u=j*tau/n
            pts.append(V(p)+mat@V((a*cos(t)*cos(u),b*cos(t)*sin(u),c*sin(t))))
    fs=[]
    for i in range(lat):
        for j in range(n):
            k=i*n+j;l=i*n+(j+1)%n
            fs.append((k,l,l+n,k+n))
    s.add(m,pts,fs)

def white_eye(x,y,z,parent):
    # Sparrow-sized olive bird. The breast is buff, head a little greener.
    s=Batch('white_eye')
    p=V((x,y,z))
    oval(s,'moss',p+V((0,0,.052)),(.063,.033,.037),-.494)
    oval(s,'down',p+V((.013,-.005,.043)),(.047,.03,.029),-.308)
    for side in (-1,1):
        oval(s,'bird',p+V((-.014,.022*side,.054)),(.054,.017,.02),-.443)
        for i in range(4):
            s.span('smut',p+V((-.008,side*.033,.066-.004*i)),p+V((-.075,side*.021,.029-.005*i)),.004,5,.002)
        s.span('smut',p+V((-.041,.008*side,.044)),p+V((-.122,.009*side,.002)),.012,7,.005)
        s.span('copper',p+V((.003,side*.013,.035)),p+V((-.006,side*.014,.003)),.004)
        s.span('reed',p+V((-.006,side*.014,.003)),p+V((.011,side*.014,-.003)),.002)
    ob=s.end(p)
    ob.parent=parent; ob.location=(0,0,0)
    q=Batch('quick_look')
    neck=p+V((.039,0,.079))
    oval(q,'moss',neck+V((0,0,.009)),(.034,.028,.031))
    oval(q,'down',neck+V((.013,0,-.004)),(.024,.024,.018))
    for side in [-1,1]:
        eye=neck+V((.014,.025*side,.014))
        oval(q,'ivory',eye,(.008,.004,.008),0,8,5)
        oval(q,'black',eye+V((.001,.002*side,0)),(.005,.004,.006),0,8,5)
    q.span('ink',neck+V((.027,0,.009)),neck+V((.058,0,.004)),.009,8,.001)
    ob=q.end(neck)
    ob.parent=parent
    ob.location=neck-p
    animate(ob,2,[(0,.17),(18,.1),(22,-.81),(47,-.97),(50,-.09),(65,-.14),(68,-.92),(93,-.77),(97,-.04),(121,.11)])
    animate(ob,1,[(0,-.06),(14,.09),(22,.216),(46,.18),(50,-.11),(66,.04),(80,-.02),(86,.312),(92,-.041),(115,-.076),(119,.15)])

def cage(x,y,top,r,drop,index):
    if index==2:
        square_cage(x,y+.028,top,r,drop)
        return
    s=Batch('wicker_cage')
    baseZ=top-drop
    h=r*(2.22+.23*index)
    shoulder=baseZ+h*.74
    mat=['oak','reed','fibre'][index]
    s.span('wood',(x,y,baseZ),(x,y,baseZ+.039),r*1.06,28,r*1.016)
    s.span('lacquer',(x,y,baseZ-.008),(x,y,baseZ+.003),r*.977,28)
    for offset in [.009,.031,.072,h*.638,h*.745]:
        s.ring(mat,x,y,baseZ+offset,r*1.015,.006,28)
    # The bent ribs spring straight up then turn over, meeting a carved crown.
    n=[31,29,34][index]
    for i in range(n):
        a=i*tau/n
        def P(radius,z):
            return (x+r*radius*cos(a),y+r*radius*sin(a),z)
        s.line(mat,[P(1,baseZ+.021),P(1,shoulder),P(.964,shoulder+h*.082),P(.779,shoulder+h*.166),P(.49,shoulder+h*.227),P(.148,baseZ+h)],u(.00245,.00379)*(.831 if index else 1),4)
    s.ring('walnut',x,y,shoulder+.098*h,r*.931,.005,24)
    s.ring('cord',x,y,shoulder+.21*h,r*.59,.005,24)
    for i in range(7):
        s.span('oak' if i%2 else 'wood',(x,y,baseZ+h-.01+.008*i),(x,y,baseZ+h-.002+.008*i),r*(.281-.022*i),12)
    # arched sliding door
    dy=y-r-.005
    z=baseZ+.074
    s.line('oak',[(x-.061,dy,z),(x-.061,dy,z+.104),(x-.042,dy,z+.139),(x,dy,z+.15),(x+.042,dy,z+.139),(x+.061,dy,z+.104),(x+.061,dy,z),(x-.061,dy,z)],.006,5)
    s.box('copper',x,dy-.009,z+.112,.033,.016,.021)
    for dx,dz in ([(-.039,.141),(.044,.205)] if index else [(0,.144)]):
        s.span('reed',(x+dx,y-r+.003,baseZ+dz),(x+dx,y+r-.003,baseZ+dz),.009,8)
    for side in [-1,1]:
        px=x+side*r*.71
        s.span('china',(px,y,baseZ+.094),(px,y,baseZ+.148),.021,12,.036)
        s.ring('blue',px,y,baseZ+.133,.032,.005,12)
        s.span('wood',(px,y,baseZ+.148),(px,y,baseZ+.149),.029,12)
        s.span('copper',(px,y,baseZ+.107),(x+side*r,y,baseZ+.107),.006)
    # Carrying loop and long dark brass hanger
    z=baseZ+h+.046
    s.line('copper',[(x+.028*cos(a*pi/8),y,z+.025+.027*sin(a*pi/8)) for a in range(17)],.005)
    s.line('tin',[(x-.019,y,z+.067),(x-.011,y,z+.045),(x+.001,y,z+.055),(x,y,top+.011),(x,y+.024,top+.036),(x,y+.043,top+.01),(x,y+.041,top-.024)],.006)
    ob=s.end((x,y,top))
    add_motion(ob,index*4-2,[.48,.665,.541][index])
    if index==1: songbird_hop(ob,x,y,baseZ)

def basket(s,x,y,z,r,h):
    s.span('oak',(x,y,z),(x,y,z+.017),r*.79,11)
    for i in range(14):
        a=tau*i/14
        dx,dy=r*cos(a),r*sin(a)
        s.span('reed',(x+.77*dx,y+.77*dy,z),(x+dx,y+dy,z+h),.006,4)
    for i in range(6):
        f=i*.178+.095
        s.ring('oak' if i%2 else 'reed',x,y,z+f*h,r*(.792+.212*f),.009,14)
    s.line('oak',[(x+r*cos(i*pi/9),y,z+h+r*.88*sin(i*pi/9)) for i in range(10)],.011,5)

def drying(j,f,k,a,b,z):
    s=Batch('drying_rack')
    if not j:
        # Open bay. The pole is clamped to the underside of the metal roof.
        for dx in [.419,2.18,4.149]:
            x=a+dx
            s.line('iron',[(x,-.398,z+2.246),(x,-.674,z+2.37),(x,-.674,z+2.148),(x,-.726,z+2.132),(x,-.784,z+2.187),(x,-.784,z+2.41)],.014,7)
            s.span('iron',(x,-.776,z+2.412),(x,-.77,z+2.53),.011)
            for k0 in range(5):
                s.ring('cord',x,-.777,z+2.371+k0*.012,.019,.006,9)
        bamboo(s,(a+.308,-.706,z+2.163),(b-.23,-.706,z+2.214),.026)
        bamboo(s,(a+1.18,-.748,z+2.193),(b-.17,-.748,z+2.225),.017)
        for i,(dx,r,drop) in enumerate(CAGE_POSITIONS):
            cage(a+dx,-.717,z+2.152+dx*.012,r,drop,i)
        for i in range(BASKETS_AND_CAGES[k]-len(CAGE_POSITIONS)):
            basket(s,a+2.18+i*.021,-.532,z+.061+i*.126,.138,.141)
        for i in range(8):
            dx=pick([1.102,2.451,3.759])+u(-.129,.131)
            x=a+dx; h=z+2.169+dx*.013
            for sign in [-1,1]: s.box(pick(['oak','carmine','jade','paper']),x,-.698+sign*.021,h+.023,.019,.018,.122,(-sign*.19,.08,0))
            s.span('iron',(x-.012,-.698,h+.031),(x+.015,-.698,h+.031),.011)
    else:
        for i in range(BASKETS_AND_CAGES[k]):
            basket(s,b-.45-.432*i,-.472,z+.081,.16,.19)
        for i in range(2 if j==1 else 1):
            z0=z+1.64+.253*i
            for x in [a+.334,b-.325]:
                s.box('iron',x,-.338,z0,.029,.746,.027)
                s.span('tin',(x,-.713,z0),(x,-.015,z0-.261),.008)
            bamboo(s,(a+.182,-.657,z0+.031),(b-.22,-.657,z0+.074),.022)
    s.end()

def greenery():
    for name,col in [('olive',(.172,.237,.057)),('oldleaf',(.301,.213,.043)),('acacia',(.217,.32,.046)),('palm',(.045,.112,.038)),('basil',(.084,.178,.049)),('box',(.134,.259,.113)),('canary',(.611,.426,.069)),('blossom',(.738,.513,.423)),('soil',(.053,.03,.014)),('root',(.251,.141,.061))]:
        surface(name,col,.445 if name!='soil' else .862,0,10)
        if name in ('root','soil'): continue
        nt=M[name].node_tree
        bs=craft.principled(M[name])
        trans=nt.nodes.new('ShaderNodeBsdfTranslucent')
        trans.inputs[0].default_value=(*[c*1.35 for c in col],1)
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.184
        nt.links.new(bs.outputs[0],mix.inputs[1]);nt.links.new(trans.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])

def pot(s,x,y,z,r,h,m,detail):
    n=20 if detail else 9
    s.span(m,(x,y,z),(x,y,z+h),r*.698,n,r)
    s.span('soil',(x,y,z+h-.006),(x,y,z+h+.003),r*.923,n)
    s.span(m,(x,y,z+h*.771),(x,y,z+h*.94),r*1.028,n,r*1.037)
    if detail:
        s.ring(m,x,y,z+h,r*.989,.008,19)
        s.ring(m,x,y,z+.009,r*.72,.009,17)
        if m in ['glaze','potgreen','china']:
            s.ring('ivory' if m!='china' else 'blue',x,y,z+h*.776,r*1.026,.005,18)
            for i in range(10):
                a=i*tau/10
                s.box('china' if m!='china' else 'blue',x+.894*r*cos(a),y+.894*r*sin(a),z+h*.565,.026,.014,.026,(.21,pi/4,a+pi*.5))
        for i in range(20):
            a=u(0,tau);d=r*u(.12,.901)
            px=x+d*cos(a);py=y+d*sin(a)
            s.span(pick(['soil','smut','root','flood']),(px,py,z+h),(px,py,z+h+u(.004,.017)),.01,4,.004)
        if m=='pot':
            s.line('ink',[(x-.015,y-r-.004,z+h),(x,y-r*1.05,z+.831*h),(x-.021,y-r*1.02,z+.774*h),(x-.023,y-r*.912,z+.503*h)],.0033)

def plant_motion(ob,index):
    ob.shape_key_add(name='EAST_rain_still')
    ob.data.shape_keys.name='EAST_herbs'
    for k in range(2):
        key=ob.shape_key_add(name='EAST_breeze_%d'%k)
        for pt in key.data:
            x,y,z=pt.co
            f=min(1,sqrt(x*x+y*y+z*z)/.42)**1.43
            if k==0:
                pt.co.x+=f*(.086+.049*cos(15*y+7*z+index))
                pt.co.y-=f*(.017+.013*cos(x*12+z*7))
                pt.co.z+=f*.063*sin(x*8+z*4)
            else:
                pt.co.x-=.048*f*sin(x*8+z*4)
                pt.co.z+=.066*f*cos(x*16+z*13)
                pt.co.y+=.019*f*sin(y*17+z*11)
        for f in range(-9,139,5):
            wind=.16+.71*math.exp(-((f-35)/11)**2)+.68*math.exp(-((f-92)/12)**2)
            key.value=max(0,min(1,wind+.121*sin(f*.39+index))) if not k else min(1,max(0,.31+.26*cos(f*.55+index*.9)+.152*cos(f*.806)+wind*.16))
            key.keyframe_insert(data_path='value',frame=f+index%5-2+k*3)
    ob.data.shape_keys.animation_data.action.name='EAST_leaf_flutter'

def blade(s,m,p,d,w,droop,n=6,twist=.37):
    # folded, bent lanceolate leaf
    d=V(d);p=V(p)
    axis=V((-d.y,d.x,.0001)).normalized()
    up=axis.cross(d).normalized()
    pts=[];fs=[]
    for k in range(n+1):
        a=k/n
        mid=p+d*a-V((0,0,droop*a*a))
        radial=axis*cos(a*twist)+up*sin(a*twist)
        width=w*(.057+.936*(sin(pi*a)**.693))
        pts.extend([mid-radial*width,mid-up*(.28*width),mid+radial*width])
        if k:
            j=3*k
            fs.extend([(j-3,j,j+1,j-2),(j-2,j+1,j+2,j-1)])
    s.add(m,pts,fs)

def flower(s,p,m):
    for i in range(5):
        a=tau*i/5
        blade(s,m,p,(.034*cos(a),.034*sin(a),u(.014,.041)),.013,.012,3,i*.136)
    s.span('canary',p,p+V((0,0,.03)),.007,5,.005)

def shrub(s,x,y,z,r,style,hero):
    p=V((x,y,z))
    palette=[['palm','basil','olive'],['basil','box','palm','acacia'],['palm','moss','box'],['palm','box','olive'],['olive','leaf2','basil']][style]
    if style==0:
        # Spider plant
        for i in range(43 if hero else 13):
            a=2.4*i+u(-.19,.19)
            d=V((cos(a),sin(a)*.74,0))
            length=u(r*.35,r*1.87)
            base=p+.17*r*d
            delta=d*length+V((0,0,u(.24,.59)))
            droop=length*u(1.17,2.78)
            blade(s,pick(palette+['oldleaf']),base,delta,u(.009,.026),droop,9 if hero else 4,u(.3,1.61))
    elif style==1:
        # foxtail ferns with paired pinnae
        for i in range(12 if hero else 5):
            a=2.4*i+.71
            d=V((cos(a),sin(a)*.646,0))
            delta=d*u(.092,.253)+V((0,0,u(.319,.631)))
            droop=u(.267,.579)
            count=12 if hero else 5
            def branch(t):return p+delta*t-V((0,0,droop*t*t))
            s.line('olive',[branch(k/count) for k in range(count+1)],.0036,4)
            for j in range(2,count):
                for sign in (-1,1):
                    t=(j+.236*sign)/count
                    off=V((-sin(a),cos(a),.078))*sign*.076*(1-t**3)
                    blade(s,pick(palette),branch(t),off+d*.038+V((0,0,.037*(1-t))),.012,.019,3,1.02)
    elif style==2:
        # Stringy vines trailing down past the crock
        for i in range(6 if hero else 3):
            delta=u(-.228,.222)
            drop=u(.318,.697)
            def branch(t):return p+V((delta*t+.028*sin(i+t*9)*t,-.195*(1-(1-t)**6),.146*t-drop*t*t))
            count=11 if hero else 7
            s.line('root',[branch(k/count) for k in range(count+1)],.004,4)
            for j in range(1,count+1):
                sign=(-1)**j
                blade(s,pick(palette),branch(j/count),(sign*u(.044,.103),u(-.037,.013),u(.04,.122)),u(.026,.043),.123,5 if hero else 3,u(.15,1.328))
    else:
        for i in range(10 if hero else 6):
            a=tau*i/9+u(0,.74)
            d=V((cos(a),sin(a)*.681,0))
            delta=d*u(.069,.182)+V((0,0,u(.146,.421)))
            s.span('basil',p,p+delta,.005,5,.003)
            for j in range(1,6 if hero else 3):
                t=.175*j
                leafdir=V((cos(a+j*2.4),sin(a+j*2.4)*.74,0))
                blade(s,pick(palette),p+t*delta,leafdir*u(.082,.135)+V((0,0,u(.053,.103))),u(.016,.043),u(.056,.126),5 if hero else 3,u(.4,1.8))
            if style==4 and i%2==0: flower(s,p+delta,pick(['blossom','rose','blossom']))
            else: blade(s,pick(palette),p+delta,d*.056+V((0,0,.137)),.048,.046,5,u(.4,1.63))

def window_garden(j,f,k,a,b,z):
    s=Batch('planters')
    if not j:
        positions=[(.431,-.552,.123,.203,'pot',2),(.694,-.585,.108,.151,'potgreen',3),(1.338,-.556,.116,.258,'clay',0),
                   (1.582,-.626,.102,.103,'glaze',4),(2.661,-.557,.148,.211,'pot',1),(2.936,-.585,.102,.124,'china',3),(3.984,-.586,.149,.204,'potgreen',2)]
        for left,right in [(.245,1.846),(2.389,3.275),(3.639,4.243)]:
            x=a+.5*(left+right)
            s.box('walnut',x,-.641,z+.084,right-left,.31,.042)
            s.box('rain',x,-.798,z+.093,right-left+.012,.022,.043)
            s.span('tin',(a+left,-.782,z+.191),(a+right,-.782,z+.191),.008)
            for dx in [left+.046,right-.046]:
                s.box('iron',a+dx,-.595,z+.043,.021,.387,.033)
                s.box('tin',a+dx,-.783,z+.122,.019,.025,.17)
                s.span('iron',(a+dx,-.746,z+.041),(a+dx,-.332,z-.136),.011)
        for i in range(POTS[k]):
            dx,y,r,h,m,style=positions[i]
            x=a+dx
            pot(s,x,y,z+.104,r,h,m,True)
            leaves=Batch('window_plant_%d'%i)
            shrub(leaves,x,y,z+.104+h,r,style,True)
            garden_accents(leaves,x,y,z+.104+h,i)
            ob=leaves.end((x,y,z+.104+h))
            plant_motion(ob,i)
    else:
        for i in range(POTS[k]):
            x=a+.463+.486*i; y=-.529
            r=u(.116,.166);h=r*u(1.15,1.66)
            pot(s,x,y,z+.079,r,h,pick(['clay','jade','pot','blue']),False)
            shrub(s,x,y,z+h+.079,r,(i+f+j)%5,False)
    s.end()

# Local sources of staining with soft edges. Facade plaster only. The darkest
# part of each plume begins at an actual open vent or plugged pipe socket.
OUTLETS=((.278,.572,.212),(.19,.48,.802),(.28,.731),(.684,))
def age_plaster(j,a,b,h):
    mat=M['lime%d'%j]
    nt=mat.node_tree; p=craft.principled(mat)
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,xyz.inputs[0])
    def op(t,x,y=None):return craft._math(nt,t,x,y)
    def plus(a,b): return op('ADD',a,b)
    def minus(a,b): return op('SUBTRACT',a,b)
    def times(a,b): return op('MULTIPLY',a,b)
    def ramp(sock,mid,gain):return craft._math(nt,'MULTIPLY',minus(sock,mid),gain,clamp=True)
    n=craft._noise(nt,4,5,coords=pos,rough=.705).outputs[0]
    fine=craft._noise(nt,27,3,coords=pos,rough=.632).outputs[0]
    x,y,z=xyz.outputs[:3]
    s=Batch('old_kitchen_vents')
    combined=0
    for i,t in enumerate(OUTLETS[j]):
        x0=a+(b-a)*t
        z0=h-(.708 if i==0 else .622 if i==1 else .51)
        if i==2 and not j: x0=a+.63
        # disturbance drifts outwards with distance from flue
        v=minus(z,z0)
        u0=minus(x,x0)
        shift=plus(u0,times(v,.29*(-1)**i))
        w=op('MAXIMUM',.107,plus(.147 if j==0 else .109,times(.448,v)))
        q=op('DIVIDE',plus(shift,times(.163,minus(n,.5))),w)
        falloff=plus(times(q,q),times(4.08,times(v,v)))
        f=ramp(plus(minus(1,falloff),times(.9,minus(fine,.453))),-.041,.847)
        combined=op('MAXIMUM',combined,f)
        s.box('stone',x0,-.016,z0,.228,.054,.174)
        s.box('smut',x0,-.052,z0,.198,.04,.139)
        if i==0:
            for k in range(5):
                s.box('tin',x0,-.079,z0+.027*(k-2),.199,.028,.012,(.24,0,0))
        else:
            s.span('tin',(x0,-.07,z0),(x0,-.119,z0),.077,12)
            s.span('ink',(x0,-.12,z0),(x0,-.126,z0),.063,12)
            s.box('rain',x0,-.118,z0+.086,.203,.199,.021,(.23,0,0))
    if j==0:
        # Ghosts of six older vents, capped flush below the beam.
        for i,dx in enumerate((.936,1.514,1.877,2.242,2.926,3.37)):
            height=h-.616+.06*sin(i*1.79)
            dz=minus(z,height)
            xx=plus(minus(x,X+dx),plus(times(dz,.233*(-1)**i),times(.136,minus(n,.498))))
            r=op('MAXIMUM',.038,plus(.076,times(.28,dz)))
            q=op('DIVIDE',xx,r)
            mark=plus(times(q,q),times(13.4,times(dz,dz)))
            combined=op('MAXIMUM',combined,times(.728,ramp(plus(minus(1,mark),times(.666,minus(fine,.5))),-.06,1.26)))
            s.span('cement_old',(X+dx,-.006,height),(X+dx,-.023,height),.048,10,.044)
            s.span('flood',(X+dx,-.024,height),(X+dx,-.028,height),.031,8)
    stain=times(combined,ramp(y,.193,-5.4))
    base=craft._source(nt,p.inputs['Base Color'])
    aged=craft._mix_color(nt,stain,base,(.052,.044,.037))
    salt=ramp(plus(minus(.521,z),plus(times(minus(n,.529),.569),times(minus(fine,.512),.426))),.016,3.3)
    nt.links.new(craft._mix_color(nt,times(.64,salt),aged,(.331,.284,.217)),p.inputs['Base Color'])
    s.end()

def rising_salt_and_scars(j,a,b,h):
    s=Batch('salt_and_lost_paint')
    for x0 in [a+.174,b-.174]:
        # Discoloured bottom, with pocks in the mortar.
        y=-.185 if not j else -.153
        for n in range(61):
            x=x0+u(-.13,.13)
            z=GROUND+.119+.493*rng.random()**3
            w=u(.004,.026)
            dz=u(.003,.064)
            m=pick(['pale','stone','dust','flood'])
            s.face(m,[(x-w*.49,y,z),(x,y,z-dz*.306),(x+w*.47,y,z),(x+w*.29,y,z+dz*.722),(x-w*.18,y,z+dz*.36)])
            y-=.000037
        for k in range(3):
            x=x0+u(-.081,.081)
            z=u(.38,.97)
            s.line('char',[(x,y,z),(x+.008,y,z-.042),(x-.013,y,z-.061),(x+.014,y,z-.101),(x+.018,y,z-.172)],.0015,4)
    # drips below sill underside, flaked wedges on high plaster
    for n in range(59):
        x=u(a+.081,b-.08); y=-.001-.00002*n
        z=h-.289+u(-.021,.041)
        w=u(.016,.132); l=u(.023,.51)
        s.face(pick(['flood','slate','dust','flood','lime%d'%j]),[(x-w/2,y,z),(x+.21*w,y,z-.37*l),(x+.31*w,y,z-l),(x+.51*w,y,z-.06*l)])
    s.end()

def bucket(s,x,y,z,r,h,m):
    s.span(m,(x,y,z),(x,y,z+h),r*.82,15,r)
    s.span('ink',(x,y,z+h),(x,y,z+h+.002),r*.937,15)
    s.ring('zinc',x,y,z+h,r,.009,16)
    s.ring('iron',x,y,z+.018,r*.837,.007,16)
    s.line('iron',[(x+.984*r*cos(i*pi/14),y,z+.86*h+r*sin(i*pi/14)) for i in range(15)],.005)
    s.span('wood',(x-r*.36,y,z+.86*h+r),(x+r*.36,y,z+.86*h+r),.014)

def household(j,f,z,a,b):
    # domestic objects leaning against the sides and stacked behind rails
    s=Batch('washday')
    x=(a+b)/2
    if j==0:
        x=a+3.393
        bucket(s,x,-.526,z+.054,.131,.264,'blue')
        # A bamboo brush and an uneven stack of enamel bowls for bird seed.
        for i in range(3):
            xx=x+.265+u(-.014,.017)
            zz=z+.052+i*.044
            s.span('china',(xx,-.538,zz),(xx,-.538,zz+.068),.062,14,.104)
            s.ring('blue',xx,-.538,zz+.069,.103,.005,15)
        s.span('oak',(x,-.543,z+.212),(x+.069,-.741,z+.573),.01)
        s.span('reed',(x+.041,-.668,z+.447),(x+.078,-.758,z+.62),.028,8,.032)
        for i in range(18):
            p=(x+u(.04,.095),u(-.773,-.728),z+u(.652,.685))
            s.span('cord',(x+.069,-.729,z+.567),p,.004)
    else:
        z0=z+.08
        for i in range(2):
            bucket(s,x-.284+.27*i,-.546,z0,u(.101,.131),u(.19,.32),pick(['blue','jade','tin','clay']))
        # broom
        xx=b-1.313
        s.span('reed',(xx,-.637,z0+.109),(xx+.255,-.287,z0+1.441),.016)
        s.span('oak',(xx-.023,-.679,z0),(xx+.034,-.61,z0+.256),.109,9,.027)
        for i in range(13):
            s.span(pick(['wood','oak','reed']),(xx+u(-.137,.061),u(-.738,-.598),z0),(xx+.046,-.61,z0+.263),.009,4)
        # blue thermos and spare lid
        xx=x+.334
        s.span('blue',(xx,-.499,z0),(xx,-.499,z0+.358),.088,12)
        s.span('zinc',(xx,-.499,z0+.358),(xx,-.499,z0+.416),.089,12,.044)
        s.span('oak',(xx,-.499,z0+.414),(xx,-.499,z0+.462),.036,10)
        s.line('tin',[(xx+.066,-.499,z0+.082),(xx+.144,-.499,z0+.126),(xx+.137,-.499,z0+.321),(xx+.071,-.499,z0+.339)],.015)
        s.span('tin',(xx+.166,-.517,z0),(xx+.166,-.517,z0+.073),.061,12)
    s.end()

def curtain_pattern(ob,m):
    # UVs follow every pleat. Rows include the narrow hem polka pattern.
    d=ob.data
    uv=d.uv_layers.new(name='EAST_loom')
    width=.067 if m=='lace' else .117 if m=='sky_linen' else .052
    for loop in d.loops:
        n=loop.vertex_index%(31*27)
        uv.data[loop.index].uv=((n%31)/30*.44/width,(n//31)/26*1.65/width)
    for face in d.polygons:
        if face.index<30*26: face.use_smooth=True

def linen_shading():
    # The diffuse backlight is broken by folds, printed sprigs and a narrow
    # hem stripe, with the original woven texture in the normal channel.
    for name in ['saffron','lace','sky_linen']:
        mat=M[name]
        nt=mat.node_tree;nodes=nt.nodes;link=nt.links.new
        p=craft.principled(mat)
        col={'saffron':(.903,.457,.147),'lace':(.835,.665,.482),'sky_linen':(.427,.458,.492)}[name]
        tc=nodes.new('ShaderNodeTexCoord')
        geom=nodes.new('ShaderNodeNewGeometry')
        def op(k,x,y=None):return craft._math(nt,k,x,y)
        def mul(x,y): return op('MULTIPLY',x,y)
        def add(x,y): return op('ADD',x,y)
        def sub(x,y): return op('SUBTRACT',x,y)
        def sat(x):return craft._math(nt,'MULTIPLY',x,1,clamp=True)
        def split(sock):
            n=nodes.new('ShaderNodeSeparateXYZ')
            link(sock,n.inputs[0])
            return n.outputs[:3]
        nx,ny,nz=split(geom.outputs['Normal'])
        uv=nodes.new('ShaderNodeUVMap');uv.uv_map='EAST_loom'
        tx,ty,tz=split(uv.outputs[0])
        # Stagger the block print and let dye run along the old warp.
        if name=='sky_linen':
            tx=add(tx,mul(.5,op('FLOOR',ty)))
            ty=add(ty,mul(.089,op('SINE',mul(1.31,tx))))
        elif name=='lace':
            tx=add(tx,mul(.205,op('SINE',mul(.63,ty))))
        dx=sub(op('FRACT',tx),.5);dy=sub(op('FRACT',ty),.5)
        if name=='saffron':
            # Faded jacquard stripe
            motif=sat(mul(sub(op('ABSOLUTE',dx),.39),8))
        else:
            # offset, four-petalled stamped flower
            ax=op('ABSOLUTE',dx);ay=op('ABSOLUTE',dy)
            dist=op('MINIMUM',add(mul(ax,ax),op('POWER',sub(ay,.133),2)),add(op('POWER',sub(ax,.133),2),mul(ay,ay)))
            motif=sat(mul(sub(.011,dist),210))
        noise=craft._noise(nt,29,3,coords=tc.outputs['Object']).outputs[0]
        pattern=mul(sub(1,mul(.334,motif)),add(.799,mul(.362,noise)))
        fold=add(.322,mul(.921,op('POWER',op('ABSOLUTE',ny),2)))
        folded=mul(mul(pattern,fold),add(.96,mul(.112,nx)))
        mix=nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1
        mix.inputs[1].default_value=(*col,1)
        if name!='saffron':
            stamp=craft._mix_color(nt,mul(motif,.83),col,(.57,.093,.053) if name=='lace' else (.013,.073,.148))
            link(stamp,mix.inputs[1])
        link(folded,mix.inputs[2])
        link(mix.outputs[0],p.inputs['Base Color'])
        link(mix.outputs[0],p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value={'saffron':.65,'lace':.647,'sky_linen':.583}[name]

def window_light():
    # Warm, soft light falling off towards edges. A diffuse passing shadow
    # behind the blind gives a hint that the room upstairs is occupied.
    for name in ['amber','wheat','dim','pearl','lace','saffron','sky_linen']:
        mat=M[name];nt=mat.node_tree;p=craft.principled(mat)
        pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
        xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(pos,xyz.inputs[0])
        Xp,Yp,Zp=xyz.outputs[:3]
        def mul(a,b):return craft._math(nt,'MULTIPLY',a,b)
        def add(a,b):return craft._math(nt,'ADD',a,b)
        def sub(a,b):return craft._math(nt,'SUBTRACT',a,b)
        def sq(a):return mul(a,a)
        def sat(a):return craft._math(nt,'MULTIPLY',a,1,clamp=True)
        def max0(a,b):return craft._math(nt,'MAXIMUM',a,b)
        if name in ['amber','dim','wheat','pearl']:
            # Erase the cloudy black tint of the unlit material. The transoms
            # are rolled glass. Waviness is visible through the reflection.
            pc=p.inputs['Emission Color']
            if pc.is_linked: nt.links.remove(pc.links[0])
            p.inputs['Roughness'].default_value=.283
            if name=='pearl': pc.default_value=(.565,.693,.519,1)
            n=craft._noise(nt,13,5,coords=pos,rough=.607).outputs[0]
            c=mul(add(.744,mul(.239,n)),p.inputs['Emission Strength'].default_value)
        else: c=p.inputs['Emission Strength'].default_value
        if name in ('amber','wheat','lace','saffron','sky_linen'):
            # Select only the two lit panes on the first floor.
            gate=mul(sat(mul(57,sub(.984,craft._math(nt,'ABSOLUTE',sub(Xp,X+2.3))))),
                     sat(mul(45,sub(.906,craft._math(nt,'ABSOLUTE',sub(Zp,UP+1.369))))))
            radius=add(sq(mul(.738,sub(Xp,X+1.924))),sq(mul(.767,sub(Zp,UP+1.059))))
            fade=mul(.414,sat(radius))
            # A broad penumbra. Only the occlusion of light appears in frame.
            drift=nt.nodes.new('ShaderNodeValue');drift.name='EAST_moving_shadow'
            center=drift.outputs[0]
            for f,x in [(1,4.104),(18,3.872),(30,3.507),(47,2.742),(62,2.436),(72,2.381),(86,1.795),(102,1.03),(120,.423)]:
                center.default_value=X+x
                center.keyframe_insert(data_path='default_value',frame=f)
            nt.animation_data.action.name='EAST_pass_'+name
            wave=mul(.032,craft._math(nt,'SINE',mul(12.48,center)))
            dx=sub(Xp,center);z=add(sub(Zp,UP),wave)
            skull=sat(sub(1.32,add(sq(mul(4.1,dx)),sq(mul(3.68,sub(z,1.582))))))
            body=sat(sub(1.1,add(sq(mul(2.09,sub(dx,.044))),sq(mul(1.652,max0(0,sub(z,.864)))))))
            shade=mul(max0(skull,body),.644)
            # Dim edges beneath the lintel and near sill.
            edge=sat(mul(1.6,sub(craft._math(nt,'ABSOLUTE',sub(Zp,UP+1.313)),.362)))
            # Darken beside the deep jambs, break up the backlit plane.
            side=craft._math(nt,'ABSOLUTE',sub(Xp,X+2.3))
            jamb=sat(mul(6,sub(.212,craft._math(nt,'MINIMUM',side,craft._math(nt,'ABSOLUTE',sub(.9825,side))))))
            c=mul(c,sub(1,mul(.411,mul(gate,sq(jamb)))))
            c=mul(c,sub(1,mul(.58,mul(gate,edge))))
            c=mul(c,sub(1,mul(gate,add(fade,mul(sub(1,fade),shade)))))
        if name=='wheat':
            lamp=add(sq(mul(2.714,sub(Xp,X+2.684))),sq(mul(2.046,sub(Zp,UP+1.401))))
            c=mul(c,add(1,mul(.685,sat(sub(1,lamp)))))
        nt.links.new(c,p.inputs['Emission Strength'])

def aged_sign():
    # The sign was a family investment. Planked red lacquer, a gold meander,
    # copper corner plates and screw heads of three different ages.
    a,b,h,d=ROW[0]
    x=.5*(a+b)
    w=b-a-.272
    s=Batch('lacquer_joinery')
    for dz in [-.312,.312]:
        for k in [-1,1]:
            z=3.029+dz+.013*k
            s.box('copper' if k==1 else 'letter',x,-.311,z,w-.084,.012,.007)
        side=1 if dz>0 else -1
        for end in [-1,1]:
            xx=x+end*(w/2-.053)
            zz=3.029+side*.306
            s.box('walnut',xx,-.316,zz,.087,.024,.083)
            s.box('copper',xx,-.332,zz,.058,.011,.058,(0,pi/4,0))
            s.span('iron',(xx,-.344,zz),(xx,-.321,zz),.016,8)
            s.box('ink',xx,-.344,zz,.026,.005,.003,(0,u(-1,1),0))
            s.box('tin',xx-end*.157,-.308,zz,.039,.018,.077)
            s.span('iron',(xx-end*.157,-.316,zz),(xx-end*.157,-.326,zz),.009)
        for i in range(8):
            xx=x+(i-3.5)*.476
            s.span(pick(['zinc','tin','iron']),(xx,-.303,3.029+dz),(xx,-.319,3.029+dz),.012)
    for sign in (-1,1):
        xx=x+sign*(w/2-.039)
        s.box('copper',xx,-.311,3.029,.012,.012,.626)
        for i in range(5):
            z=3.029+(i-2)*.104
            s.line('letter',[(xx,-.319,z-.039),(xx+.023,-.319,z),(xx,-.319,z+.039),(xx-.023,-.319,z),(xx,-.319,z-.039)],.005,4)
    for k in [-1,1]:
        s.box('wood',x,-.257,3.029+k*.098,w-.134,.004,.007)
    for i in range(152):
        px=x+u(-1.903,1.903);z=3.029+pick([-1,1])*u(.251,.296)
        s.box(pick(['oak','reed','teak']),px,-.26,z,u(.003,.036),.004,u(.002,.006),(0,u(-.168,.139),0))
    # small incised bud and stepped embellishments in the larger word gaps
    for xx in [a+1.09,a+2.08,a+2.994]:
        for sign in (-1,1):
            z=3.029+sign*.211
            s.span('copper',(xx,-.259,z),(xx,-.271,z),.017,8)
            for side in [-1,1]:
                s.line('letter',[(xx,-.264,z-sign*.067),(xx+.055*side,-.264,z),(xx+.144*side,-.264,z),(xx+.144*side,-.264,z+sign*.047),(xx+.101*side,-.264,z+sign*.047),(xx+.101*side,-.264,z+sign*.021)],.0052,4)
    s.end()
    q=Batch('blade_patina')
    x=a+.112; y=-.562; z=2.803
    for side in (-1,1):
        for dz in (-.424,.424):
            q.box('rain',x,y+side*.241,z+dz,.099,.066,.065)
            q.span('zinc',(x-.061,y+side*.241,z+dz),(x-.042,y+side*.241,z+dz),.009)
    for i in range(49):
        yy=y+u(-.233,.223); zz=z+pick([1,-1])*u(.321,.449)
        q.box(pick(['wood','clay','tin']),x-.042,yy,zz,.009,u(.005,.027),u(.003,.013))
    ob=q.end((x,y,z)); ob.rotation_euler.z=.18

def plate_and_locks():
    s=Batch('street_number')
    x=X+.239; y=-.415; z=2.063
    s.box('zinc',x,-.295,z,.218,.026,.185)
    for side in [-1,1]:
        s.box('iron',x+.088*side,-.293,z,.019,.24,.083)
        s.span('tin',(x+side*.088,y-.014,z),(x+side*.088,y+.015,z),.009)
    s.box('blue',x,y,z,.239,.021,.16)
    s.frame('china',x,y-.012,z,.211,.004,.141,.005)
    strokes=[[(.07,.26),(.12,.09),(.36,.08),(.41,.27),(.061,.91),(.437,.91)],
             [(.571,.088),(.885,.088),(.897,.313),(.758,.468),(.917,.56),(.913,.781),(.843,.923),(.618,.904),(.554,.778)]]
    for v in strokes:
        s.line('china',[(x+.146*(dx-.5),y-.016,z+.133*(.5-dy)) for dx,dy in v],.0072,6)
    s.end()
    # Bring back some highlights along the edge of the door.
    s=Batch('hinges_and_latches')
    for x in [X+.378,X+.907]:
        for z in [.329,.958,1.935]:
            s.box('tin',x,-.079,z,.081,.023,.102)
            s.span('iron',(x-.019,-.093,z-.062),(x-.019,-.093,z+.062),.013)
            for dz in [-.033,.033]:
                s.span('zinc',(x+.015,-.092,z+dz),(x+.015,-.104,z+dz),.007)
    x=X+.929
    s.box('copper',x,-.089,1.173,.044,.036,.217)
    s.line('tin',[(x,-.086,1.096),(x,-.162,1.129),(x,-.168,1.21),(x,-.127,1.246),(x,-.089,1.246)],.012,8)
    s.span('ink',(x,-.106,1.279),(x,-.118,1.279),.012)
    for z in [1.024,1.444,1.991]:
        s.box('oak',X+1.014,-.064,z,.082,.021,.058)
        s.span('iron',(X+1.014,-.076,z),(X+1.014,-.089,z),.01)
    # Lock on the drawn lattice
    x=X+3.107
    s.line('zinc',[(x-.031,-.203,1.071),(x-.031,-.211,1.176),(x,-.218,1.217),(x+.032,-.208,1.178),(x+.032,-.199,1.075)],.008,7)
    s.box('copper',x,-.203,1.081,.093,.046,.062,(0,.067,0))
    s.box('black',x,-.226,1.082,.018,.005,.021)
    s.end()

def tea_medallion():
    s=Batch('tea_papercut')
    x=X+.646; y=-.045; z=1.636
    for r in [.17,.192]:
        s.line('carmine',[(x+r*cos(i*tau/52),y,z+r*sin(i*tau/52)) for i in range(53)],.006,5)
    for i in range(16):
        a=tau*i/16
        s.box('carmine',x+.181*cos(a),y,z+.181*sin(a),.018,.009,.018,(0,a+pi/4,0))
        for k in range(3):
            theta=a+.071*(k-1)
            p=V((x+.194*cos(theta),y,z+.194*sin(theta)))
            end=V((x+(.219-.01*abs(k-1))*cos(theta),y,z+(.219-.01*abs(k-1))*sin(theta)))
            s.span('lacquer',p,end,.009,5,.002)
    script(s,'lacquer','\u8336',x,y,z,.228,weight=1.174)  # Tea
    for sign in (-1,1):
        # Rail edge highlights.
        xx=x+sign*.235
        s.span('copper',(xx,y,1.05),(xx,y,2.173),.006)
    s.end()

def pressed_glass():
    surface('reeded',(.647,.775,.557),.245,0,0,emit=.608)
    mat=M['reeded']; nt=mat.node_tree
    p=craft.principled(mat)
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    nt.links.new(pos,xyz.inputs[0])
    def add(a,b):return craft._math(nt,'ADD',a,b)
    def mul(a,b):return craft._math(nt,'MULTIPLY',a,b)
    def sin(a):return craft._math(nt,'SINE',a)
    n=craft._noise(nt,28,4,coords=pos).outputs[0]
    nx=sin(add(mul(368,xyz.outputs[0]),mul(7,n)))
    ny=sin(add(mul(209,xyz.outputs[2]),mul(4,n)))
    ripple=add(.583,add(mul(.449,n),mul(.216,mul(nx,ny))))
    shade=craft._math(nt,'MULTIPLY',add(xyz.outputs[2],-1.03),1.2,clamp=True)
    nt.links.new(mul(add(.41,mul(shade,.354)),ripple),p.inputs['Emission Strength'])
    normal=nt.nodes.new('ShaderNodeBump')
    normal.inputs['Strength'].default_value=.3
    normal.inputs['Distance'].default_value=.018
    nt.links.new(ripple,normal.inputs['Height'])
    nt.links.new(normal.outputs[0],p.inputs['Normal'])

# Small still life along the shelves. Keep the negative spaces around the fan.
def turned(s,m,x,y,z,profile,n=14):
    pts=[];fs=[]
    for i,(r,h) in enumerate(profile):
        for k in range(n):
            a=k*tau/n
            pts.append((x+r*cos(a),y+r*sin(a),z+h))
            if i:
                v=i*n+k; w=i*n+(k+1)%n
                fs.append((v-n,w-n,w,v))
    fs.extend([tuple(reversed(range(n))),tuple(range(len(pts)-n,len(pts)))])
    s.add(m,pts,fs)

def kettle(s,x,y,z,m,h,reverse=1):
    turned(s,m,x,y,z,[(r*h,t*h) for r,t in [(.32,0),(.432,.084),(.51,.38),(.451,.581),(.27,.696),(.295,.719)]],18)
    s.span('ink',(x,y,z+.723*h),(x,y,z+.749*h),.295*h,14)
    s.span(m,(x,y,z+.75*h),(x,y,z+.86*h),.307*h,14,.102*h)
    oval(s,'copper',(x,y,z+.887*h),(.013,.013,.012),n=8,lat=4)
    pts=[(x+reverse*dx*h,y,z+dz*h) for dx,dz in [(.417,.28),(.612,.396),(.663,.606),(.808,.797)]]
    for i in range(3):
        s.span(m,pts[i],pts[i+1],h*(.166-i*.036),9,h*(.13-i*.036))
    s.line('oak' if m=='china' else 'ink',[(x-.53*h*cos(i*pi/12),y,z+.463*h+sin(i*pi/12)*.842*h) for i in range(13)],.008,7)
    s.ring('copper' if m!='china' else 'blue',x,y,z+.442*h,h*.498,.005,16)

def tea_jar(s,x,y,z,r,h,m):
    turned(s,m,x,y,z,[(r*.69,0),(r*.946,.162*h),(r,.648*h),(r*.966,.726*h),(r*.51,.872*h),(r*.51,.949*h)])
    s.span('tea_rim',(x,y,z+.912*h),(x,y,z+h),r*.638,14)
    s.ring('cream',x,y,z+.171*h,r*.938,.004)
    s.box('paper',x,y-r,z+.51*h,r*.873,.007,h*.393,(0,u(-.196,.121),0))
    script(s,'lacquer','\u8336',x,y-r-.006,z+.512*h,r*.612)  # Tea

def cup_stack(s,x,y,z,m,count):
    for i in range(count):
        r=u(.043,.051)
        px=x+u(-.008,.008);py=y+u(-.01,.012)
        zz=z+.036*i
        turned(s,m,px,py,zz,[(r*.45,0),(r*.45,.011),(r*.839,.032),(r,.066)],12)
        s.span('tea_rim' if m=='china' else 'cream',(px,py,zz+.056),(px,py,zz+.063),r,12)

def parcel(s,x,y,z,width,h,m):
    a=u(-.143,.167)
    s.box(m,x,y,z+h*.5,width,width*.744,h,(0,.012,a))
    for sign in [-1,1]:
        xx=x+sign*width*.296
        s.box('cord',xx,y,z+h*.5,.006,width*.782,h+.007,(0,0,a))
    s.box('cord',x,y,z+.538*h,width*1.017,width*.769,.006,(0,0,a))
    s.box(pick(['carmine','lacquer','tea_rim']),x,y-width*.384,z+h*.5,.044,.009,.039,(0,.641,a))

def rolled_tin(s,x,y,z,c):
    h=u(.135,.221); r=u(.046,.064)
    s.span(c,(x,y,z),(x,y,z+h),r,16)
    for dz in [.003,h*.842,h-.006]:
        s.span('tin',(x,y,z+dz),(x,y,z+dz+.008),r+.003,14)
    if rng.random()<.74:
        m=pick(['paper','letter','ivory','rose'])
        s.span(m,(x,y,z+h*.197),(x,y,z+h*.703),r+.002,14)
        s.box('lacquer',x,y-r-.004,z+h*.45,.046,.008,.046,(0,.812,0))
        s.box('letter',x,y-r-.01,z+h*.45,.018,.005,.017,(0,.784,0))
        for i in range(3):
            s.box(c,x+.034,y-r+.005,z+h*(.342+i*.087),.012,.006,.005)
    else:
        script(s,'letter','\u8336',x,y-r-.001,z+h*.457,.068)  # Tea
        s.span('letter',(x,y,z+h*.191),(x,y,z+h*.238),r+.001,12)

def tea_shelves():
    surface('tea_rim',(.062,.114,.148),.176,.37,7)
    surface('cream',(.778,.619,.397),.42,0,8)
    surface('celladon',(.324,.439,.35),.231,0,5)
    surface('purple_clay',(.235,.071,.039),.483,0,7)
    surface('oil',(.118,.061,.021),.19,.21,4)
    s=Batch('tea_shelves')
    rng.seed(TEA_SEED)
    for k in range(4):
        z=1.226+k*.323
        s.box('teak',X+2.676,2.998,z,2.874,.261,.045)
        s.box('oak',X+2.676,2.862,z-.011,2.879,.027,.023)
        for dx in [1.328,2.017,3.182,4.053]:
            x=X+dx
            s.span('jade',(x,2.881,z-.031),(x,3.139,z-.154),.012,5)
            s.box('tin',x,2.998,z-.037,.039,.241,.021)
            s.span('iron',(x,2.846,z-.014),(x,2.86,z-.014),.011)
        if k in [0,3]:
            for i in range(13):
                if rng.random()<.155: continue
                x=X+1.384+.213*i+u(-.026,.027)
                y=2.984+u(-.069,.046)
                if i in (3,4,6,8,11):
                    for l in range(2+i%2):
                        parcel(s,x+u(-.016,.016),y,z+.022+l*.069,.17,.068,pick(['paper','oak','dust','cream']))
                else:
                    rolled_tin(s,x,y,z+.022,pick(['jade','blue','lacquer','tin','clay','oak']))
    z=1.571
    for i,dx in enumerate([1.337,1.467,1.611,1.821,3.034,3.173,3.312,3.632,3.791,3.98]):
        rolled_tin(s,X+dx,2.996+u(-.046,.023),z,pick(['tin','jade','tea_rim','lacquer','clay','vermilion']))
    tea_jar(s,X+2.013,2.989,z,.097,.246,'purple_clay')
    tea_jar(s,X+2.489,2.982,z,.107,.258,'celladon')
    kettle(s,X+2.814,2.985,z,'purple_clay',.194,-1)
    cup_stack(s,X+2.216,2.962,z,'china',3)
    cup_stack(s,X+2.323,2.949,z,'celladon',4)
    z=1.894
    for dx,n in [(1.343,3),(1.478,5),(1.621,4),(2.16,2),(2.26,1),(2.363,3),(2.818,4),(2.949,4),(3.828,3)]:
        cup_stack(s,X+dx,2.994+u(-.05,.041),z,pick(['china','celladon','paper']),n)
    kettle(s,X+1.894,2.969,z,'china',.195)
    vessel(s,X+2.564,2.963,z)
    kettle(s,X+3.286,2.996,z,'oil',.186,-1)
    tea_jar(s,X+3.617,3.006,z,.081,.221,'clay')
    tea_jar(s,X+4.03,2.994,z,.071,.214,'china')
    for dx in [1.328,2.017,3.182,4.053]:
        s.box('walnut',X+dx,3.094,1.657,.041,.051,1.243)
    for dx,z,count in [(2.337,1.477,2),(1.846,1.814,1),(2.871,1.479,1),(3.414,1.808,3)]:
        for i in range(count):
            x=X+dx+i*.099
            s.box('paper',x,2.838,z,.085,.008,.082,(0,u(-.108,.194),0))
            script(s,'ink',pick(['\u4e00','\u4e8c','\u4e09','\u4e94']),x,2.832,z,.047)  # One, two, three or five
            s.span('tin',(x,2.834,z+.033),(x,2.856,z+.033),.007)
    s.end()

def tasseled_ticket(x,y,top,n):
    s=Batch('tea_list_%d'%n)
    h=.486+n*.067
    s.box('paper' if n else 'carmine',x,y,top-h/2,.114,.004,h)
    for side in (-1,1):
        s.box('lacquer' if n else 'letter',x+.051*side,y-.003,top-h/2,.006,.002,h-.035)
    # Mountain tea, white tea and brewed tea
    script(s,'ink' if n else 'letter',['\u5c71\u8336','\u767d\u8336','\u8336\u6c34'][n],x,y-.006,top-.16,.088,.116,vertical=True)
    # 3 fen, 1 jiao and 1 fen
    script(s,'lacquer' if n else 'ivory',['\u4e09\u5206','\u4e00\u89d2','\u4e00\u5206'][n],x,y-.006,top-.367,.073,.09,vertical=True)
    s.box('oak',x,y,top-.006,.126,.028,.018)
    s.span('iron',(x,y-.025,top-.008),(x,y+.078,top-.008),.009)
    for i in range(6):
        px=x+u(-.053,.046)
        s.span('cord',(px,y,top-h),(px+u(-.004,.004),y,top-h-u(.003,.051)),.002,4)
    ob=s.end((x,y,top))
    animate(ob,0,[(f+2*n,val) for f,val in [(0,-.067),(11,-.214),(22,-.119),(30,-.561),(39,-.247),(44,-.449),(51,-.107),(63,-.166),(72,-.057),(93,-.398),(102,-.243),(112,-.106),(123,-.201)]])
    animate(ob,1,[(i,-.022-.048*cos(i*.167+n*.552)) for i in range(0,130,7)])
    animate(ob,2,[(i,.129*cos(i*.26+.43*n)) for i in range(0,130,6)])

def petal_tile(s,x,y,z,r,broken):
    # an old glazed lotus end tile, carved radially with a rounded boss
    s.span('rain',(x,y,z),(x,y+.031,z),r*.978,22)
    s.span('slate',(x,y-.006,z),(x,y+.006,z),r*.897,20)
    if broken:
        s.span('wood',(x,y-.012,z),(x,y+.001,z),r*.645,14)
        s.span('smut',(x,y-.016,z),(x,y-.009,z),r*.569,14)
        for i in range(5):
            a=i*.65+.24
            s.box('slate',x+r*.661*cos(a),y-.016,z+r*.661*sin(a),.03,.017,.03,(0,pi-a,0))
        return
    for i in range(9):
        a=tau*i/9
        e=V((cos(a),0,sin(a)))
        t=V((-sin(a),0,cos(a)))
        p=V((x,y-.009,z))
        s.add('rain' if i%2 else 'patina',[p+e*(.182*r),p+e*(.603*r)-t*(.217*r),p+e*(.842*r),
            p+e*(.603*r)+t*(.217*r),p+e*(.553*r)+V((0,-.018,0))],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)])
    s.span('slate',(x,y-.028,z),(x,y,z),r*.262,12,r*.379)
    s.span('rain',(x,y-.033,z),(x,y-.028,z),r*.189,12)

def roof_detail():
    s=Batch('moss_and_broken_coping')
    # small loose debris and seedlings in the corner under tile run-off
    for cx in [.376,1.533,2.988,3.689]:
        for i in range(17):
            xx=X+cx+u(-.139,.139)
            z=7.025+u(-.009,.014)
            s.box(pick(['moss','flood','smut','olive','dust']),xx,-.348+u(-.013,.019),z,u(.019,.079),u(.013,.067),u(.012,.056),(u(-.23,.21),u(-.27,.371),0))
            if i%3==0:
                a=u(0,tau)
                blade(s,pick(['olive','oldleaf','basil']),(xx,-.352,z),(.082*cos(a),-.068*sin(a),u(.107,.236)),.016,u(.054,.36),5,.84)
    for k in range(94):
        px=X+u(.041,4.491)
        w=u(.013,.072); z=UP+2.442+u(-.009,.016)
        s.face(pick(['clay','smut','rain','tin']),[(px,-.792,z),(px+w,-.792,z),(px+w*.17,-.792,z-u(.009,.037))])
    s.end()

def timber_weather():
    s=Batch('bay_hardware')
    # Muntin stops, tiny sash latches, sill ventilation. Nails catch the rim
    # light and the repair straps pick up the travelling headlight.
    pitch=(ROW[0][1]-X-.67)/4
    for i in range(5):
        x=X+.335+i*pitch
        for dz in [.32,.508,1.644,2.114,2.345]:
            for off in [-.029,.029]:
                s.span(pick(['tin','iron','copper']),(x+off,-.421,UP+dz),(x+off,-.439,UP+dz),.009,8)
        if i<4:
            cx=x+pitch/2
            for side in (-1,1):
                for dz in [.627,1.625]:
                    xx=cx+side*(pitch*.5-.086)
                    y=-.432
                    s.box('tin',xx,y,UP+dz,.059,.014,.071)
                    s.span('copper',(xx+side*.024,y-.009,UP+dz-.047),(xx+side*.024,y-.009,UP+dz+.047),.012,7)
                    for zz in [-.021,.021]:
                        s.span('ink',(xx,y-.016,UP+dz+zz),(xx,y-.006,UP+dz+zz),.006)
            if i in [1,2]:
                s.line('copper',[(cx-.033,-.442,UP+1.141),(cx-.032,-.497,UP+1.138),(cx+.067,-.504,UP+1.148)],.01,8)
                s.box('iron',cx+.058,-.453,UP+1.155,.021,.072,.021)
                for side in [-1,1]:
                    xx=cx+side*.031
                    s.span('iron',(xx,-.441,UP+1.19),(xx,-.46,UP+1.19),.007)
            for k in range(4):
                xx=cx+(k-1.5)*.198
                s.box('smut',xx,-.385,UP+2.374,.127,.046,.027)
                s.box('oak',xx,-.413,UP+2.399,.135,.019,.016)
    # Water stains on the ledge and chipped celluloid putty
    for k in range(380):
        x=X+u(.26,4.334); y=-.531-u(.0001,.0023);z=UP+.443+u(-.036,.038)
        w=u(.003,.084);h=u(.002,.011)
        s.face(pick(['wood','oak','slate','char']),[(x-.5*w,y,z),(x+.438*w,y,z-.43*h),(x+.5*w,y,z+h),(x-.173*w,y,z+.45*h)])
    for k in range(156):
        i=pick([1,2]);x=X+.335+(i+.5)*pitch+u(-.374,.377);z=UP+1.37+pick([.414,-.252,-.865])
        s.box(pick(['walnut','oak','faded','ink']),x,-.412,z,u(.009,.037),.009,u(.003,.009),(0,u(-.161,.154),0))
    # The left sash was propped with a spare brass strap.
    x=X+.337
    s.box('copper',x,-.444,UP+.269,.078,.026,.229,(0,.117,0))
    for z in [UP+.184,UP+.358]:
        s.span('iron',(x,-.459,z),(x,-.472,z),.013)
    s.end()

def electrical_loops():
    s=Batch('porcelain_and_slack')
    x=X+.224;z=6.681
    # clipped porcelain junctions, redundant coil of line and plated cutout
    for dz in [0,-.146]:
        s.box('rain',x,-.276,z+dz,.233,.051,.077)
        for dx in [-.081,.079]:
            for k in range(3):
                s.span('china',(x+dx,-.298-k*.019,z+dz),(x+dx,-.315-k*.019,z+dz),.024 if k!=1 else .016,9)
            s.span('iron',(x+dx,-.35,z+dz),(x+dx,-.372,z+dz),.012,8)
    for k in range(3):
        s.line('iron',[(x+.121*cos(a*tau/29)+.017*k,-.396-.038*cos(a*tau/29)-.013*k,z-.189+.19*sin(a*tau/29)+.017*cos(a*.341)) for a in range(31)],.009)
    s.line('black',[(x+.12,-.389,z-.163),(x+.099,-.345,z+.02),(x+.157,-.353,z+.066),(x+.47,-.346,z-.02)],.011)
    # fastened and spliced wire along the front rail
    for k in range(2):
        y=-.361-k*.017
        s.sag('iron',(X+.193,y,3.504),(X+1.444,y,3.467),.124+k*.042,.008)
        s.sag('ink',(X+1.444,y,3.467),(X+3.49,y,3.529),.058+k*.026,.008)
    for dx in [.204,1.444,3.49]:
        s.box('patina',X+dx,-.374,3.449,.066,.034,.127)
        s.span('tin',(X+dx,-.402,3.47),(X+dx,-.381,3.47),.014)
    # clips strap the wire to the downpipe behind street number
    for z in [1.112,1.186,2.208,3.785,4.271,5.347]:
        s.ring('copper',X+.073,-.245,z,.059,.006,15)
        s.span('iron',(X+.073,-.172,z),(X+.073,-.083,z),.009)
    s.end()

def drying_cloth():
    surface('towel',(.417,.517,.488),.86,0,18)
    surface('indigo',(.053,.121,.182),.76,0,24)
    # One well-wrung dishcloth: shortened back fold returns over the nearer
    # bamboo pole. Both sides, the hem and every fringe share the same keys.
    x=X+2.326; z=UP+2.209; y=-.749
    q=Batch('striped_dishcloth')
    width=.356
    def position(a,b,back=0):
        phase=3.41*a*tau+.36*cos(b*5+a)
        twist=.019*sin(6*a+7*b)*b
        length=.135 if back else .557
        dx=width*(a-.5)*(1-.056*b)+.029*b+.009*b*cos(7*a+.053)
        dz=-length*b+.034*b*sin(a*4)+.013*b*b*cos(18*a)+.008*cos(a*11+.4)
        dy=.021*sin(phase)+.012*sin(2*phase-.316)+twist
        return V((x+dx,y+(.026 if back else -.024)+dy,z+dz))
    N=32
    for side in [0,1]:
        rows=8 if side else 39
        for i in range(N):
            a,b=i/N,(i+1)/N
            if side:
                pa,pb=position(a,0),position(b,0)
                qa,qb=position(a,0,1),position(b,0,1)
                arch=V((0,0,.027))
                p,q1=pa.lerp(qa,.5)+arch,pb.lerp(qb,.5)+arch
                q.face('towel',[pa,p,q1,pb])
                q.face('towel',[p,qa,qb,q1])
            for k in range(rows):
                h0,h1=k/rows,(k+1)/rows
                m='indigo' if (i in [1,30] or (not side and k in [4,5,28,30,31,32,35])) else 'towel'
                q.face(m,[position(a,h1,side),position(b,h1,side),position(b,h0,side),position(a,h0,side)])
            if not side:
                pt=position(a,1)
                q.line(pick(['towel','paper','towel']),[pt,pt+V((.001,.001,-.014)),pt+V((u(-.009,.013),.004,u(-.049,-.019)))],.0028,4)
    ob=q.end((x,y,z))
    ob.shape_key_add(name='EAST_flat')
    ob.data.shape_keys.name='EAST_rag'
    for channel in range(3):
        key=ob.shape_key_add(name='EAST_gust_%d'%channel)
        for p in key.data:
            a,b,c=p.co
            t=min(1,max(0,-c/.573))
            if not channel:
                p.co.x+=t**1.6*(.162+.028*sin(14*c-a*5))
                p.co.y-=.048*t*t
                p.co.z+=t*t*(.073-.152*a)
            elif channel==1:
                p.co.x+=.054*t*cos(16*c+6*a)
                p.co.y+=.025*t*sin(12*c-14*a)
                p.co.z+=.043*t*cos(14*a+9*c)
            else:
                p.co.x-=.089*t**1.9
                p.co.y+=t*.043*cos(12*a-2*c)
                p.co.z+=t*t*(.088*a+.009)
        for frame in range(-6,133,4):
            f=frame-2*channel
            gust=math.exp(-((f-36)/9.2)**2)+math.exp(-((f-93)/11.3)**2)
            key.value=min(1,max(0,[.15+.75*gust+.102*cos(f*.323),.347+.25*sin(f*.52)+.336*gust,.406+.26*cos(f*.341)-.322*gust][channel]))
            key.keyframe_insert(data_path='value',frame=frame)
    ob.data.shape_keys.animation_data.action.name='EAST_dishcloth_wind'
    s=Batch('clothes_pegs')
    for a in [.114,.855]:
        px,py,pz=position(a,0)
        for side in [-1,1]:
            s.box('reed',px,py+.019+side*.022,pz+.019,.019,.017,.124,(-side*.202,.062,0))
        s.span('iron',(px-.014,py+.019,pz+.031),(px+.016,py+.019,pz+.031),.013)
    s.end()

def drop_glass():
    # Thin water detail with a clear centre and steeper rim. There are no
    # emitters here. Reflected sky and the actual shop lights draw the edge.
    surface('drizzle',(.221,.272,.286),.108,.24)
    nt=M['drizzle'].node_tree
    bs=craft.principled(M['drizzle'])
    bs.inputs['Transmission Weight'].default_value=.84
    bs.inputs['IOR'].default_value=1.334
    bs.inputs['Coat Weight'].default_value=.73
    bs.inputs['Coat Roughness'].default_value=.041
    surface('trace',(.151,.211,.217),.121,.43)
    nt=M['trace'].node_tree
    t=nt.nodes.new('ShaderNodeBsdfTransparent')
    surf=craft.principled(M['trace'])
    mix=nt.nodes.new('ShaderNodeMixShader');mix.inputs[0].default_value=.31
    nt.links.new(t.outputs[0],mix.inputs[1]);nt.links.new(surf.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])

def bead(s,p,r,elongation=1):
    x,y,z=p
    verts=[]
    for depth,scale in [(0,1),(-.503,.82),(-.798,.431)]:
        for i in range(6):
            a=tau*i/6
            verts.append((x+r*cos(a)*scale,y+r*depth,z+r*scale*elongation*sin(a)*(1+.217*sin(a))))
    fs=[(i+i0,(i+1)%6+i0,(i+1)%6+i0+6,i+i0+6) for i0 in [0,6] for i in range(6)]
    fs.append(tuple(range(12,18)))
    s.add('drizzle',verts,fs)

def rain_trail(s,p,length,r):
    x,y,z=p
    num=max(4,int(length/.026))
    last=None
    for k in range(num+1):
        width=r*u(.22,.94)
        x+=u(-.005,.004)
        dz=length*k/num
        edge=[(x-width,y,z+dz),(x+width,y,z+dz)]
        if last: s.face('trace',[last[0],last[1],edge[1],edge[0]])
        last=edge

def last_drop(x,y,z,land,frame,i):
    s=Batch('hood_drop_%d'%i)
    oval(s,'drizzle',(0,0,0),(.006,.006,.01),n=8,lat=5)
    ob=s.end()
    until=24*sqrt((z-land)/4.905)
    end=frame+until
    tz=[(-30,z),(frame-8,z),(frame,z-.008)]
    for j in range(1,int(until)+1):
        tz.append((frame+j,z-.008-(z-land-.013)*(j/until)**2))
    tz.extend([(end,land+.005),(145,land+.005)])
    animate(ob,0,[(1,x),(frame,x),(end,x+.024),(133,x+.024)],'location',True)
    animate(ob,1,[(1,y),(121,y)],'location',True)
    animate(ob,2,tz,'location',True)
    for axis in range(3):
        animate(ob,axis,[(1,.001),(frame-10,.001),(frame-1,1.07),(frame+1,.84),(end-.32,1.82 if axis==2 else .69),(end,.001),(130,.001)],'scale',True)

def damp_surfaces():
    rng.seed(RAIN_SEED)
    drop_glass()
    q=Batch('water_on_glazing')
    pitch=(ROW[0][1]-X-.67)/4
    for i in [1,2]:
        xc=X+.335+(i+.5)*pitch
        for n in range(12):
            cx=xc+u(-.378,.36);cz=UP+.656+u(0,.868)
            for k in range(rng.randint(4,14)):
                x= cx+u(-.079,.079); z=cz+u(-.081,.097)
                if abs(x-xc)<.031 or abs(x-xc)>.401: continue
                r=u(.0016,.0053)
                bead(q,(x,-.349,z),r,u(.914,1.748))
                if k==0: rain_trail(q,(x,-.35,z),u(.038,.17),.0045)
        for k in range(4):
            xx=xc+(k-1.5)*.206
            for l in range(7):
                x=xx+u(-.04,.04);z=UP+u(1.898,2.183)
                bead(q,(x,-.349,z),u(.0023,.0052),u(1,1.64))
    for k in range(48):
        x=X+u(.205,4.341)
        z=UP+.014+u(-.006,.004)
        bead(q,(x,-.693,z),u(.0029,.007),u(1.121,2.57))
    for k in range(129):
        x=X+u(.184,4.411)
        z=3.029+pick([-1,1])*.318
        bead(q,(x,-.317,z),u(.0022,.0062),u(.947,1.96))
    for k in range(121):
        x=X+u(.023,.315);z=u(.219,2.059)
        bead(q,(x,-.182,z),u(.002,.0059),u(1.041,1.847))
    # beads at the low flutes
    for k in range(54):
        x=X+.067+(k+.742)*(4.466/57)
        z=UP+2.438+.014*sin(12*k/57+.381)+.009*cos(k/57*7+.64)
        q.span('drizzle',(x,-.88,z+.024),(x,-.88,z-.011),.0046,6,.003)
        oval(q,'drizzle',(x,-.88,z-.009),(.0055,.006,.009),n=6,lat=4)
    q.end()
    last_drop(X+.568,-.746,UP+2.423,UP+.105,24,0)
    last_drop(X+2.764,-.737,UP+2.402,UP+.105,75,1)
    last_drop(X+3.932,-.738,UP+2.406,UP+.105,88,2)
    last_drop(X+2.918,-.724,UP+2.402,UP+.105,49,3)

def blind_ties(s,x,y,z,w,h):
    # Raffia repairs bridge the slats. A worn pull cord and toggle hang free.
    rnd=random.Random(SEED+234)
    for i in range(7):
        px=x+rnd.choice([-.477,-.127,.178,.399])*w
        pz=z-rnd.uniform(.06,h-.153)
        for k in range(4):
            dx=rnd.uniform(-.024,.024)
            s.span('reed',(px+dx,y-.012,pz-.047),(px-dx,y-.018,pz+.049),.0038,4)
    for side in [-1,1]:
        px=x+side*w*.422
        s.box('cord',px,y-.015,z-.5*h,.012,.009,h)
        for i in range(6):
            s.span(pick(['cord','fibre','wood']),(px-.018+i*.006,y-.028,z-h+.023),(px-.018+i*.006,y+.027,z-h-.027),.004,4)
    px=x-.413*w
    s.line('cord',[(px,y-.023,z-.9*h),(px-.016,y-.034,z-h-.081),(px+.011,y-.031,z-h-.218),(px-.008,y-.033,z-h-.266)],.006,6)
    s.span('reed',(px-.009,y-.033,z-h-.317),(px-.009,y-.033,z-h-.251),.024,9,.012)
    s.ring('lacquer',px-.009,y-.033,z-h-.303,.022,.004,9)

def blind_motion(ob):
    ob.shape_key_add(name='EAST_straight')
    ob.data.shape_keys.name='EAST_maroon_splits'
    for k in range(2):
        key=ob.shape_key_add(name='EAST_roll_%d'%k)
        for v in key.data:
            x,y,z=v.co
            f=min(1,max(0,-z/1.069))
            if not k:
                v.co.z+=f*(.063*sin(x*2.338)+.095)
                v.co.x+=f*.07
                v.co.y-=.063*sin(pi*f)*(.82+.16*cos(2.1*x))
            else:
                v.co.y-=.052*f*cos(2.12*x+z*6)
                v.co.z+=.049*f*cos(3.88*x)
                v.co.x+=.099*f*f
        for frame in range(-5,135,4):
            gust=.786*math.exp(-((frame-33)/9.42)**2)+.692*math.exp(-((frame-95)/10)**2)
            key.value=max(.0,min(1,.16+gust+.116*cos(frame*.282))) if not k else max(0,min(1,.27+.436*gust+.248*sin(frame*.41)))
            key.keyframe_insert(data_path='value',frame=frame+k*3)
    ob.data.shape_keys.animation_data.action.name='EAST_reed_flex'

# The other trades continue off frame. The secondary units are closed at dusk.
# Put the goods between storm shutters and storefront and leave lanes to walk.
def rice_shop():
    a,b,h,d=ROW[1]
    s=Batch('rice_merchant')
    # patched cladding, stone frame and two short name pennants
    for x in [a+.166,a+2.798,b-.167]:
        for k in range(8):
            s.box(pick(['stone','slate','dust']),x,-.157,.259+.276*k,.282,.081,.271)
    for k in range(3):
        x=a+.914+.431*k
        s.box('vermilion',x,-.371,2.529,.354,.016,.501,(0,u(-.043,.075),0))
        script(s,'letter','\u5927\u7c73\u884c'[k],x,-.389,2.536,.279)  # Rice merchant
    for x in [a+.649,a+2.109]:
        s.box('oak',x,-.178,2.852,.029,.413,.031)
        s.span('ink',(x,-.367,2.853),(x,-.366,2.719),.009)
    s.box('reed',a+1.378,-.371,2.769,1.335,.036,.042)
    # grain bins and flour sacks
    for k in range(3):
        x=a+3.327+k*.661
        s.box('oak',x,-.316,.417,.627,.511,.592)
        for i in range(6):
            s.box(pick(['walnut','oak','wood','reed']),x+(i-2.5)*.102,-.574,.414,.096,.019,.582)
        for dz in [-.184,.238]:
            s.box('iron',x,-.593,.417+dz,.644,.026,.027)
        oval(s,'ivory',(x,-.326,.706),(.273,.217,.071))
        s.box('carmine',x,-.617,.421,.23,.016,.235,(0,.731,0))
        script(s,'ivory','\u7c73',x,-.629,.417,.155)  # Rice
        s.span('oak',(x,-.329,.739),(x+.057,-.238,.947),.009)
        s.box('paper',x+.061,-.243,1.013,.141,.016,.183)
        script(s,'ink','\u4e09\u89d2',x+.066,-.256,1.023,.07,.082,vertical=True)  # 3 jiao
    for i in range(5):
        px=a+.762+u(-.078,.061)
        oval(s,'paper' if i!=1 else 'dust',(px,-.414,.204+.155*i),(.317,.221,.106),u(-.069,.054),14,8)
        for side in [-1,1]:
            s.box('ink',px+side*.124,-.634,.204+.155*i,.027,.009,.041)
    for f in [0,1]:
        z=(UP,THIRD)[f]
        pitch=(b-a-.67)*.25
        x=a+.335+pitch*3.5
        for side in [-1,1]:
            shutter(x-side*(pitch/2-.061),-.319,z+1.37,.478,1.59,side,.22+f*.164,'jade' if f else 'walnut',f,28+f*2+side)
        if not f: grille(s,x,-.264,z+1.37,pitch-.078,1.573,1)
    s.end()

def ironmonger():
    a,b,h,d=ROW[2]
    s=Batch('hardware')
    x=(a+b)/2
    # overlapping galvanized shutter, pulled down crooked
    for i in range(10):
        s.box('tin' if i%3 else 'rain',x,-.258,2.256-i*.078,b-a-.576,.051,.081,(.316,.021,0))
    s.box('iron',x,-.284,1.484,b-a-.53,.079,.085,(0,.021,0))
    s.box('zinc',x,-.323,1.47,.158,.041,.046,(0,.021,0))
    # hoop stock, watering pails and handles behind the security gate
    for k in range(15):
        xx=a+u(2.062,2.484)
        s.span(pick(['reed','oak','tin','tin']),(xx,u(-.572,-.342),GROUND),(xx+u(.197,.414),-.317,u(1.217,2.309)),u(.011,.026))
    for z in [.501,.716]:
        s.box('tin',a+2.328,-.497,z,.651,.039,.048)
    for i in range(3):
        bucket(s,b-.511-.367*i,-.362,GROUND,.157,.312,pick(['clay','tin','ink']))
    for k in range(6):
        xx=a+.733+k*.128
        r=.296+k*.029
        y=-.299-k*.033
        z=GROUND+r
        for i in range(3):
            s.line('iron' if k<4 else 'copper',[(xx+r*cos(a0*tau/24),y-i*.018,z+r*sin(a0*tau/24)) for a0 in range(25)],.012,5)
    # ladder held clear of the shutters
    for xx in [b-.681,b-.219]:
        s.span('wood',(xx,-.757,GROUND),(xx,-.379,2.546),.036,7)
    for i in range(8):
        s.span('oak',(b-.71,-.726+i*.046,.354+i*.281),(b-.18,-.726+i*.046,.354+i*.281),.023,7)
    hood(s,x,2.476,b-a-.162,.71,.198,'rain')
    # shallow roof ridge at the hardware shop
    for i in range(18):
        x=a+.128+i*(b-a-.256)/17
        s.span('slate' if i%3 else 'clay',(x,.021,h+.144),(x,1.63,h+.626),.118,8)
        s.span('slate',(x,1.635,h+.626),(x,3.233,h+.098),.116,8)
    s.span('rain',(a+.01,1.634,h+.649),(b-.017,1.634,h+.649),.154,12)
    s.end()

def tailor():
    a,b,h,d=ROW[3]
    s=Batch('cloth_shop')
    for i in range(13):
        x=a+.486+i*.132
        z0=GROUND+u(.744,1.378)
        end=x+u(-.092,.124)
        m=pick(['jade','ivory','vermilion','indigo','aubergine','peach'])
        s.span(m,(x,-.36,GROUND),(end,-.195,z0),.065,12)
        s.span('paper',(end,-.196,z0),(end,-.19,z0+.076),.019)
    for z in [.431,.572]:
        s.box('walnut',a+1.284,-.462,z,1.857,.093,.077)
    for x in [a+.378,a+2.148]:
        s.box('oak',x,-.471,.421,.067,.096,.601)
    for i in range(6):
        m=pick(['towel','indigo','paper','rose','sea'])
        curtain(s,a+2.283+.224*i,-.46,2.302,.304,u(.873,1.51),m,1,.07)
    s.span('tin',(a+2.244,-.455,2.294),(b-.313,-.455,2.294),.017)
    for x in [a+2.244,b-.316]:
        s.box('ink',x,-.236,2.292,.033,.472,.035)
        s.span('iron',(x,-.446,2.291),(x,-.072,2.6),.01)
    for f in [0,1]:
        z=(UP,THIRD)[f]
        for i in range(3):
            curtain(s,a+.458+i*.741,-.699,z+1.662,.508,u(.564,1.15),pick(['towel','rose','sea','indigo']),1,.08)
    s.end()

def parapet_arch():
    a,b,h,d=ROW[1]
    s=Batch('pediment')
    x=.5*(a+b)
    for i in range(18):
        dx=(i-8.5)*.164
        rise=.671-.256*dx*dx
        s.box('stone',x+dx,-.095,h+rise*.5,.168,.313,rise)
        s.box('chalk',x+dx,-.111,h+rise,.197,.384,.064,(0,.432*dx,0))
    s.box('walnut',x,-.286,h+.248,1.027,.174,.427)
    s.frame('ivory',x,-.367,h+.249,1.071,.046,.467,.041)
    script(s,'letter','\u7c73\u884c',x,-.391,h+.246,.326)  # Rice shop
    for dx in [-1.532,1.529]:
        s.box('stone',x+dx,-.093,h+.176,.252,.32,.354)
        s.box('ivory',x+dx,-.093,h+.37,.292,.363,.056)
        oval(s,'rain',(x+dx,-.093,h+.483),(.119,.119,.119))
    s.end()

def umbrella(s,x,y,z,angle,m1,m2):
    # Folded pleats, end caps, flaked wooden hook and lost brass ferrule.
    r=Euler((.046,angle,0)).to_matrix()
    def p(a,b,c):return V((x,y,z))+r@V((a,b,c))
    s.span('tin',p(0,0,.016),p(0,0,.832),.009,8)
    s.span('copper',p(0,0,.036),p(0,0,.12),.013,9,.017)
    s.span('oak',p(0,0,.796),p(0,0,.927),.018,10)
    sign=1 if angle>0 else -1
    hook=[p(sign*.047*(1-cos(t*pi/14)),0,.927+.061*sin(t*pi/14)) for t in range(15)]
    hook.append(p(sign*.094,0,.894))
    s.line('reed',hook,.014,9)
    s.span('copper',hook[-1],p(sign*.094,0,.881),.015)
    for i in range(10):
        a=i*tau/10
        for j in range(2):
            def pleat(index,k):
                outer=index%2
                rad=[.014,.034,.047,.042,.053,.063][k]*(1 if outer else .59)
                t=a+index*pi/10+.123*k
                h=[.096,.292,.423,.569,.612,.746][k]
                return p(rad*cos(t),rad*sin(t),h+(.017*outer+.018*sin(a*3.2) if k==5 else 0))
            for k in range(5):
                s.face(m1 if i%3 else m2,[pleat(j,k),pleat(j+1,k),pleat(j+1,k+1),pleat(j,k+1)])
        s.span('tin',pleat(1,5),pleat(1,5)+V((0,0,.014)),.004,5)
    s.span('walnut',p(0,0,.536),p(0,0,.574),.048,12,.049)
    s.span('copper',p(0,-.046,.552),p(0,-.056,.552),.009)
    for dz in [.783,.819]:
        s.span('tin',p(0,0,dz),p(0,0,dz+.018),.022,9)

def threshold():
    rng.seed(ENTRY_SEED)
    s=Batch('umbrella_stand')
    x=X+.253;y=-.636;z=GROUND-.001
    # tall repurposed celadon crock
    turned(s,'potgreen',x,y,z,[(.119,0),(.123,.027),(.111,.048),(.138,.313),(.127,.373),(.144,.387)],24)
    s.ring('cream',x,y,z+.388,.143,.008,24)
    s.span('ink',(x,y,z+.387),(x,y,z+.389),.135,24)
    for dz in [.067,.302,.32]:
        s.ring('ivory' if dz!=.302 else 'blue',x,y,z+dz,.112+dz*.082,.0045,24)
    for i in range(11):
        a=i*tau/11
        c,d=cos(a),sin(a)
        s.box('cream',x+.128*c,y+.128*d,z+.202,.052,.012,.052,(.104,pi/4,a+pi*.5))
        s.box('jade',x+.132*c,y+.132*d,z+.202,.028,.017,.028,(.104,pi/4,a+pi*.5))
    umbrella(s,x-.032,y-.016,z+.027,-.095,'indigo','sky_umbrella')
    umbrella(s,x+.021,y+.028,z+.067,.147,'carmine','walnut')
    for i in range(56):
        a=u(pi,2*pi); r=u(.144,.215)
        px=x+cos(a)*r; py=y+sin(a)*r
        m=pick(['damp','flood','smut'])
        s.span(m,(px,py,z+.001),(px,py,z+.0023),u(.003,.016),6)
    s.end()
    s=Batch('threshold_wear')
    # drainage slots, brass runners and little broken stones in the joints
    for dx in [1.44,2.88]:
        s.box('rain',X+dx,-.265,.181,.313,.112,.012)
        for i in range(11):
            s.box('black',X+dx+(i-5)*.025,-.265,.188,.013,.085,.005)
    s.box('tin',X+1.997,-.024,FLOOR+.005,2.011,.059,.015)
    s.box('copper',X+1.997,-.044,FLOOR+.015,2.011,.011,.009)
    for i in range(19):
        x=X+1.038+i*.106
        s.span('iron',(x,-.019,FLOOR+.01),(x,-.019,FLOOR+.016),.009,7)
    for k in range(49):
        dx=pick([.535,.88,.99,1.07,2.712,3.107])
        x=X+dx+u(-.031,.062)
        y=u(-.315,-.037)
        s.span(pick(['char','stone','flood','smut']),(x,y,.179),(x,y,.18+u(.003,.019)),u(.003,.015),5,.003)
    for i in range(29):
        x=X+u(.331,2.978)
        s.face('damp',[(x,-.351,.18),(x+.041,-.351,.18),(x+.014,-.351,u(.128,.176))])
    # fibre door mat, one frayed tassel edge
    s.box('oak',X+1.968,.202,.19,1.11,.381,.022,(0,0,.008))
    for i in range(33):
        x=X+1.436+i*.033
        s.box('moss' if i%4 else 'walnut',x,.198,.205,.023,.378,.008,(0,0,.01))
        s.line('cord',[(x,.041,.208),(x,.019,.209),(x+u(-.012,.011),u(-.024,.006),.193)],.0045,4)
    s.end()

def attachments():
    s=Batch('service_bolts')
    for j,(a,b,h,d) in enumerate(ROW):
        for i in range(PORCH_LAMPS):
            xx=a+(b-a)*(.139+.233*i)
            z=h-.471 if i%2 else 3.429
            if j==0 and i==2:z=h-.391
            if j==0 and i==0:xx=a+.901
            s.span('iron',(xx,.012,z),(xx,-.136,z),.021)
            s.box('tin',xx,-.021,z,.097,.071,.114)
            s.span('iron',(xx,-.084,z+.119),(xx,-.412,z),.012)
            s.box('iron',xx,-.037,z+.115,.079,.121,.051)
            for dz in [-.036,.036]:
                s.span('zinc',(xx,-.054,z+dz),(xx,-.068,z+dz),.011)
            s.span('ivory',(xx,-.516,z-.006),(xx,-.516,z-.046),.029,10)
            s.ring('tin',xx,-.516,z-.193,.116,.005,16)
        for i in range(4):
            zz=h-.392-.062*i
            # returning socket from a sloping wire
            s.span('iron',(b-.074,-.28,zz-.024),(b-.074,-.279,zz+.15),.013)
        if j==0:
            for dx in [.192,.391,.613,.79]:
                s.box('walnut',a+.116,-dx,2.317,.037,.047,.052)
                s.span('zinc',(a+.081,-dx,2.317),(a+.109,-dx,2.317),.009)
            for dz in [2.314,3.282]:
                s.line('iron',[(a+.119,-.763,dz),(a+.073,-.747,dz),(a+.091,-.649,dz-.083)],.009)
    s.end()

def taped_pane():
    # Corner repair. Thin folded newspaper against the inner face of glass.
    s=Batch('newspaper_patch')
    x=X+3.046;y=-.326;z=UP+.871
    for t in range(5):
        a=u(.17,tau)
        p=V((x,y,z))
        for i in range(rng.randint(2,5)):
            a+=u(-.47,.49)
            q=p+V((cos(a)*.054,0,sin(a)*.051))
            s.span('ink',p,q,.0021,4)
            p=q
    s.box('paper',x,y-.005,z,.181,.004,.196,(0,-.147,0))
    for side in [-1,1]:
        for i in range(8):
            s.box('char',x+side*.042+.003*i-.01,y-.008,z+.054-i*.016+side*.004,u(.04,.072),.001,.004,(0,-.147,0))
    for dx,dz in [(-.079,.081),(.059,.097),(-.069,-.091),(.067,-.076)]:
        s.box('dust',x+dx,y-.011,z+dz,.059,.004,.024,(0,u(-1,1),0))
    s.end()

def fixings():
    # Small terracotta inserts replacing broken green square tiles
    s=Batch('corner_tiles')
    for x in [X+.174,ROW[0][1]-.174]:
        for i in [3,8,9,15,16,17,22,27]:
            side=1 if i%2==0 else -1
            for k in range(2):
                dx=side*(k+.5)*.08
                z=.197+i*.08
                s.box('tile0',x+dx,-.185,z,.047,.008,.047,(0,pi*.25,0))
                s.box('tile4',x+dx,-.19,z,.027,.006,.027,(0,pi*.25,0))
    # Timber track holding the handwritten prices above the bar.
    s.box('walnut',X+2.773,2.863,2.488,2.983,.038,.42)
    for dx in [1.344,2.379,4.194]:
        s.box('teak',X+dx,2.972,2.466,.069,.237,.433)
        s.span('tin',(X+dx,2.836,2.66),(X+dx,2.883,2.66),.018)
    s.end()

def crack_pane(q,x,y,z,i):
    # Tape over radiating cracks, with a diagonal strip of old newspaper.
    rnd=random.Random(SEED+408+i)
    for side in [-1,1]:
        q.box('dust',x+side*.077,y-.004,z+.154,.059,.006,.027,(0,rnd.uniform(-1,1),0))
        q.box('dust',x+side*.077,y-.004,z-.154,.041,.006,.031,(0,rnd.uniform(-1,1),0))
    for j in range(5):
        angle=j*1.21
        p=V((x,y+.002,z))
        for t in range(5):
            angle+=rnd.uniform(-.318,.38)
            end=p+V((.058*cos(angle),0,.058*sin(angle)))
            q.span('ink',p,end,.003,4)
            if t==3:q.span('ink',end,end+V((.036*sin(angle),0,.047*cos(angle))),.0019,4)
            p=end

def weather_finish():
    # A subtle island shift breaks the match between different weathered
    # slats in a single batch. Warm rubbed wood shows through the enamel.
    for name in ['jade','sea','walnut','teak','oak','wood','tin','reed','slate','lacquer','letter','blind','pot','tile0','tile1','tile2','tile3','tile4']:
        mat=M[name]
        nt=mat.node_tree; p=craft.principled(mat)
        src=craft._source(nt,p.inputs['Base Color'])
        geom=nt.nodes.new('ShaderNodeNewGeometry')
        per=geom.outputs['Random Per Island']
        factor=craft._math(nt,'ADD',.804,craft._math(nt,'MULTIPLY',per,.39))
        mix=nt.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1.
        nt.links.new(src,mix.inputs[1]);nt.links.new(factor,mix.inputs[2])
        color=mix.outputs[0]
        if name in ('jade','sea','letter','blind','tin','walnut','lacquer'):
            mp=nt.nodes.new('ShaderNodeVectorMath')
            mp.operation='MULTIPLY'
            mp.inputs[1].default_value=(.517,1,3.12) if name in ('blind','walnut','lacquer') else (1.,1.1,1.247)
            nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],mp.inputs[0])
            lines=craft._noise(nt,28,4,coords=mp.outputs[0],rough=.718).outputs[0]
            mask=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',lines,.593),11.4,clamp=True)
            exposed={'letter':(.21,.131,.061),'tin':(.227,.079,.033),'walnut':(.281,.125,.066),'lacquer':(.263,.117,.063),'blind':(.351,.157,.096)}
            color=craft._mix_color(nt,craft._math(nt,'MULTIPLY',mask,.71),color,exposed.get(name,(.232,.112,.048)))
        nt.links.new(color,p.inputs['Base Color'])
    # Keep the top of the painted crocks wet, with a few mineral rings.
    for name in ['potgreen','glaze','copper','zinc','jade','tile0','tile1','tile2','tile3','tile4']:
        p=craft.principled(M[name]).inputs
        p['Coat Weight'].default_value=.227
        p['Coat Roughness'].default_value=.167

def fine_repairs():
    s=Batch('patched_leadlight')
    x=X+.646
    # Leaded glass seated in a channel. Painted metal bead and window stops.
    for dx in [-.211,.211]:
        s.box('walnut',x+dx,-.046,1.599,.012,.019,1.146)
        for z in [1.096,1.647,2.158]:
            s.span('tin',(x+dx,-.051,z),(x+dx,-.063,z),.006,7)
    for z in [1.048,1.332,1.928,2.176]:
        s.box('oak',x,-.057,z,.443,.012,.009)
        for dx in [-.157,.157]:
            s.span('tin',(x+dx,-.057,z),(x+dx,-.067,z),.006,7)
    # short layers of hand-cut copper tape over weak solder joints
    for dx,z in [(-.077,1.928),(.077,1.332),(.077,2.108),(-.077,1.106),(-.077,1.927)]:
        for i in range(3):
            s.box('copper',x+dx,-.042,z+(i-1)*.008,.024,.019,.006,(0,.082,0))
    # Little threaded feet of each short raised letter.
    for dx in [.417,.651,1.43,1.788,2.33,2.71,3.35,3.65]:
        for z in [2.781,3.265]:
            s.span('copper',(X+dx,-.256,z),(X+dx,-.274,z),.009,7)
    s.end()
    q=Batch('blade_bracing')
    x=X+.112
    for z in [2.31,3.291]:
        for dx in [-.046,.046]:
            q.span('iron',(x+dx,-.203,z),(x+dx,-.54,z),.012)
            q.span('tin',(x+dx,-.452,z),(x,-.784,z),.007)
            q.box('zinc',x+dx,-.212,z,.035,.043,.052)
    # Steel stake in brick and two plugged holes from an earlier hanging.
    for z in [2.19,3.243]:
        q.span('slate',(x,-.187,z),(x,-.212,z),.018,10)
        q.span('ink',(x,-.213,z),(x,-.217,z),.011,10)
    q.end()

def split_reeds(s,x,y,z,w,h):
    rnd=random.Random(SEED+414)
    for idx in range(51):
        a=rnd.uniform(-.46,.434)
        k=rnd.choice([5,7,8,9,13,18,23,25,35,39,40])
        dx=x+a*w
        dz=z-(k+.46)*h/int(h/.023)
        s.box(rnd.choice(['walnut','reed','dust','wood']),dx,y-.008,dz,rnd.uniform(.016,.146),.003,rnd.uniform(.002,.007),(0,rnd.uniform(-.04,.041),0))
    # short splinters on one side of the roll
    for i in range(28):
        dx=x-w*.454+rnd.uniform(-.043,.103)
        length=rnd.uniform(.023,.095)
        s.span(rnd.choice(['oak','carmine','blind']),(dx,y-.013,z-h),(dx+rnd.uniform(-.024,.026),y-.019,z-h-length),.003,4,.001)

def garden_accents(s,x,y,z,index):
    rnd=random.Random(SEED+718+index)
    p=V((x,y,z))
    if index in (1,5):
        # Small peppers at different stages of ripening
        for j in range(6):
            a=2.416*j
            q=p+V((.138*cos(a),-.107+.064*sin(a),rnd.uniform(.106,.341)))
            d=V((rnd.uniform(-.044,.044),-.011,rnd.uniform(-.094,-.047)))
            s.line('olive',[p,p.lerp(q,.64)+V((.014,.009,.043)),q],.0034,4)
            s.span('olive',q,q+d*.101,.011,7,.016)
            m=rnd.choice(['canary','claret','vermilion','olive'])
            s.span(m,q+.091*d,q+.43*d,.014,7,.017)
            s.span(m,q+.423*d,q+.782*d,.017,7,.009)
            s.span(m,q+.779*d,q+d+V((.01,0,0)),.009,7,.001)
            blade(s,'acacia',q-d*.093,(.071*cos(a),.069*sin(a),.056),.022,.068,5,.34)
    if index in (0,4):
        # A slightly longer hanging spray reaching over the front rail.
        for j in range(3):
            dd=rnd.uniform(-.171,.179)
            l=rnd.uniform(.404,.561)
            def root(t):
                return p+V((dd*t+.035*sin(t*8)*t,-.18*(1-(1-t)**5),.141*t-l*t*t))
            s.line('olive',[root(k/16) for k in range(17)],.003,5)
            for i in range(3,16):
                a=i/16
                sign=(-1)**i
                b=root(a)
                end=V((sign*rnd.uniform(.041,.089),rnd.uniform(-.032,.014),.02))
                bend=rnd.uniform(.056,.104)
                blade(s,rnd.choice(['box','olive','acacia','basil']),b,end,.021,bend,5,.738)
                s.line('oldleaf',[b,b+end*.5+V((0,-.004,-bend*.25)),b+end+V((0,0,-bend))],.0016,4)
    if index==3:
        for k in range(4):
            q=p+V((rnd.uniform(-.159,.089),rnd.uniform(-.108,-.043),rnd.uniform(.191,.348)))
            s.span('olive',p,q,.004,5)
            for n in range(4):
                d=V((.028*cos(n*2.4),-.017,.033*sin(n*2.4)))
                b=q+d
                s.span('acacia',q,b,.003,4)
                for i in range(5):
                    a=1.257*i+.21*k
                    blade(s,'blossom',b,(.021*cos(a),-.024,.019*sin(a)),.009,.004,4,.633)
                oval(s,'canary',b+V((0,-.013,0)),(.007,.008,.007),n=6,lat=4)

def leak_hardware():
    s=Batch('hood_patches')
    for dx,y,dz in [(.568,-.746,2.423),(2.764,-.737,2.402),(3.932,-.738,2.406),(2.918,-.724,2.402)]:
        x=X+dx; z=UP+dz
        s.span('tin',(x,y,z+.125),(x,y,z+.022),.013,7)
        s.box('patina',x,y,z+.027,.079,.083,.023,(.094,.092,0))
        s.box('tin',x,y,z+.016,.049,.041,.011,(.138,-.09,0))
        s.span('zinc',(x,y,z+.013),(x,y,z),.009,6)
    s.end()

# A little sewing corner on the inside of the projecting window. Objects here
# have to read as silhouettes against the backlit roller shade, through glass.
def face_ring(s,m,x,y,z,r,t,n=24):
    s.line(m,[(x+r*cos(tau*i/n),y,z+r*sin(tau*i/n)) for i in range(n+1)],t,5)

def workroom():
    rng.seed(SEED+666)
    surface('japan',(.053,.039,.026),.24,.32,18)
    surface('brass',(.69,.402,.125),.33,.41,10)
    surface('enamel',(.083,.334,.277),.283,.18,8,(.232,.133,.069))
    surface('bottle',(.117,.212,.161),.17,.23,9)
    s=Batch('needlework')
    for dx in (1.806,2.793):
        x=X+dx
        s.box('walnut',x,-.258,UP+.561,.899,.146,.068)
        s.box('oak',x,-.313,UP+.586,.873,.024,.024)
        for k in [-1,1]:
            s.box('wood',x+k*.312,-.28,UP+.535,.068,.064,.09)
    x=X+1.724;z=UP+.597; y=-.26
    s.box('teak',x,y,z+.018,.511,.131,.043)
    s.box('brass',x,y,z+.039,.477,.124,.006)
    s.box('japan',x,y,z+.05,.456,.122,.018)
    # Cast one-piece black enamel throat, gold pinstripe follows concave edge.
    outline=[(.011,.053),(.186,.053),(.166,.091),(.162,.225),(.146,.251),(.11,.265),(.019,.249),(-.119,.246),(-.147,.27),(-.18,.253),(-.172,.143),(-.135,.142),(-.121,.187),(.025,.191),(.067,.169),(.072,.142),(.068,.102)]
    s.add('japan',[(x+a,y+b,z+c) for b in [-.034,.034] for a,c in outline],
          [tuple(range(17)),tuple(range(33,16,-1))]+[(i,(i+1)%17,(i+1)%17+17,i+17) for i in range(17)])
    s.line('brass',[(x+a,y-.035,z+b) for a,b in [(-.134,.198),(.025,.201),(.078,.175),(.087,.141),(.08,.103),(.052,.076),(.158,.076)]],.003)
    s.box('brass',x-.169,y,z+.209,.023,.074,.114)
    for off in [-.166,-.148]:
        s.span('zinc',(x+off,y,z+.057),(x+off,y,z+.29),.004)
    s.span('zinc',(x-.162,y,z+.061),(x-.189,y,z+.061),.005)
    s.span('iron',(x+.14,y,z+.217),(x+.213,y,z+.217),.013)
    for dx in [.191,.204]:
        s.line('japan',[(x+dx,y+.062*cos(pi*i/12),z+.217+.065*sin(pi*i/12)) for i in range(25)],.009)
    for i in range(6):
        a=tau*i/6
        s.span('iron',(x+.201,y,z+.217),(x+.201,y+.062*cos(a),z+.217+.064*sin(a)),.005)
    s.span('zinc',(x+.128,y,z+.26),(x+.128,y,z+.351),.005)
    s.line('ivory',[(x+.129,y,z+.308),(x-.152,y,z+.291),(x-.166,y,z+.067)],.0017,4)
    for a,b,m in [(.128,.268,'vermilion'),(.302,-.003,'blue'),(-.288,0,'ivory'),(.352,0,'jade')]:
        for k in [0,.056]:
            s.span('oak',(x+a,y,z+b+k),(x+a,y,z+b+k+.008),.022,10)
        s.span(m,(x+a,y,z+b+.007),(x+a,y,z+b+.056),.018,12)
    s.end(bev=.0016)
    # Enamel pendant, a glimpse of a warm bulb below its lip.
    q=Batch('pendant')
    x=X+2.696;y=-.202; z=UP+1.492
    q.span('ink',(x,y,z+.085),(x,y,UP+2.254),.006)
    turned(q,'enamel',x,y,z,[(.139,0),(.141,.012),(.098,.033),(.067,.074),(.039,.082),(.024,.119)],24)
    q.ring('cream',x,y,z,.141,.006,26)
    q.span('copper',(x,y,z+.107),(x,y,z+.164),.024,12)
    surface('filament',(.99,.678,.332),.34,emit=1.87)
    q.ring('brass',x,y,z+.073,.061,.007,19)
    q.ring('china',x,y,z-.003,.135,.006,27)
    oval(q,'filament',(x,y,z-.017),(.044,.044,.054))
    lamp=q.end((x,y,UP+2.254))
    lamp.scale=(.782,.782,1)
    animate(lamp,1,[(1,.012),(16,-.014),(29,.011),(40,-.048),(54,.017),(70,-.008),(81,.011),(99,-.042),(111,.015),(124,-.008)])
    # Tiny four-blade electric fan & wire guard. Offset from the mullion.
    q=Batch('desk_guard')
    x=X+2.605;y=-.256;z=UP+.598
    turned(q,'enamel',x,y,z,[(.075,0),(.076,.012),(.065,.026),(.036,.042),(.021,.063),(.018,.183)],18)
    q.span('tin',(x,y,z+.16),(x,y+.055,z+.278),.014)
    q.box('china',x-.032,y-.049,z+.025,.027,.016,.012)
    z+=.293
    q.span('jade',(x,y+.029,z),(x,y+.071,z),.053,16,.038)
    for t,r in [(.028,.159),(-.006,.16),(-.038,.146),(-.053,.086),(-.057,.036)]:
        face_ring(q,'iron' if t>0 else 'tin',x,y+t,z,r,.004,32)
    for i in range(22):
        a=tau*i/22
        q.line('tin',[(x+r*cos(a),y+t,z+r*sin(a)) for t,r in [(.029,.159),(-.006,.16),(-.038,.146),(-.053,.086),(-.057,.036)]],.0024,4)
    q.span('jade',(x,y-.064,z),(x,y-.048,z),.038,16)
    q.span('brass',(x,y-.066,z),(x,y-.065,z),.02,12)
    q.end()
    q=Batch('summer_fan')
    q.span('iron',(x,y-.03,z),(x,y+.048,z),.022,12)
    for i in range(4):
        a=tau*i/4
        pts=[(.016,-.009),(.061,-.033),(.102,-.055),(.128,-.05),(.144,-.015),(.134,.021),(.103,.053),(.055,.036),(.012,.013)]
        q.add('jade',[(x+r*cos(a)-t*sin(a),y+.23*t+off,z+t*cos(a)+r*sin(a)) for off in (-.006,0) for r,t in pts],
              [tuple(range(9)),tuple(range(17,8,-1))]+[(j,(j+1)%9,(j+1)%9+9,j+9) for j in range(9)])
    ob=q.end((x,y,z))
    animate(ob,1,[(0,-.087),(121,15.76)],linear=True)

def square_cage(x,y,top,r,drop):
    # Square split-cane travelling cage. The faded rain cloth has been
    # pulled to one side of the door to uncover a cup and an empty perch.
    s=Batch('travel_cage')
    z=top-drop
    a=.144; b=.111; h=.393
    for j,(t,m) in enumerate([(.012,'lacquer'),(.039,'reed'),(.065,'oak'),(.32,'wood'),(.356,'reed'),(.391,'wood')]):
        for k in [-1,1]:
            s.box(m,x,y+b*k,z+t,a*2+.023,.02,.017 if j else .028)
            s.box(m,x+a*k,y,z+t,.019,b*2,.017 if j else .028)
            s.box('brass_wire',x+a*k,y-b-.011,z+t,.021,.006,.014)
    s.box('teak',x,y,z+.006,a*2,b*2,.023)
    for k in [-1,1]:
        for i in range(17):
            xx=x+a*(i/8-1)
            s.span('reed',(xx,y+k*b,z+.023),(xx,y+k*b,z+h),.0038 if i%8 else .009,5)
        for i in range(1,13):
            yy=y+b*(i/6.5-1)
            s.span('fibre',(x+a*k,yy,z+.023),(x+a*k,yy,z+h),.004,5)
        s.span('brass_wire',(x+k*.114,y,z+h),(x,y,z+h+.057),.007)
        for t in (.064,.22):
            s.box('reed',x,y-b-.009,z+t,.116,.013,.012)
        s.box('oak',x+k*.053,y-b-.009,z+.141,.013,.013,.156)
    s.box('tin',x,y-b-.021,z+.207,.03,.019,.026)
    s.span('wood',(x-a,y,z+.163),(x+a,y,z+.163),.009)
    turned(s,'china',x-.089,y-.064,z+.048,[(.033,0),(.036,.012),(.036,.054),(.024,.067)])
    s.ring('blue',x-.089,y-.064,z+.092,.036,.004,14)
    s.span('iron',(x,y,z+h+.055),(x,y,top+.025),.006)
    for dz in [.016,.036,.065]:
        s.span('brass_wire',(x,y,z+h+dz),(x,y,z+h+dz+.019),.027,10,.018)
    s.line('copper',[(x,y-.03*cos(pi*k/12),top+.033*sin(pi*k/12)) for k in range(13)],.006)
    s.box('wood',x,y,z+h,a*2,b*2,.012)
    # Cloth curves around the far corner and folds down across the near face.
    def point(i,t):
        f=i/14
        dx=a*(.026+f*1.046)+.014*sin(t*4+f)*t
        dy=-b-.018-.009*sin(19*f-t*4)
        if i>14:
            dy+=b*(i-14)*2.16/12
            dx=a*1.102-.01*sin(20*f-t*5)
        dz=.413-t*(.178+.181*min(1,f)+.024*sin(8*f))
        return (x+dx,y+dy,z+dz)
    for i in range(26):
        for j in range(15):
            s.face('ivory' if j==13 else 'old_wrap' if j!=11 else 'carmine',[point(i,j/15),point(i+1,j/15),point(i+1,(j+1)/15),point(i,(j+1)/15)])
        s.span('fibre',point(i,1),point(i+1,1),.003,4)
        if i<14:
            p1,p2=point(i,0),point(i+1,0)
            s.face('old_wrap',[p1,p2,(p2[0],y+b+.019,p2[2]),(p1[0],y+b+.019,p1[2])])
    ob=s.end((x,y,top))
    add_motion(ob,6,.525)
    for fc in ob.animation_data.action.fcurves:
        if fc.array_index==2:
            for pt in fc.keyframe_points:
                pt.co.y+=.119
                pt.handle_left.y+=.119
                pt.handle_right.y+=.119

def songbird_hop(cage,x,y,z):
    feet=new('perch_hops',None)
    feet.parent=cage
    feet.location=(0,0,z+.149-cage.location.z)
    feet.scale=(.827,)*3
    white_eye(x,y,z+.149,feet)
    # Plant the feet on the rods between short ballistic hops. Turn the
    # whole body during the rest. Quick neck movements are independent.
    times=[(0,0,0)]
    for j,f in enumerate([14,48,77,111]):
        a=j%2; b=1-a
        times.extend([(f,a,0),(f+1,a,.002),(f+2,a*.75+b*.25,.026),
                     (f+3,.5,.037),(f+4,b*.75+a*.25,.026),(f+5,b,0)])
    times.append((125,0,0))
    animate(feet,0,[(f,-.039+.083*k) for f,k,d in times],'location',True)
    animate(feet,2,[(f,z+.149+.064*k+d-cage.location.z) for f,k,d in times],'location',True)
    animate(feet,2,[(0,-.44),(10,-.078),(22,-.133),(28,-.63),(33,-2.95),
                    (45,-3.04),(54,-2.844),(59,-2.5),(64,-.39),(74,-.129),
                    (85,-.118),(91,-2.77),(97,-3.19),(117,-2.98),(123,-.84)])
    animate(feet,1,[(f+off,t) for f in [14,48,77,111] for off,t in [(-3,-.06),(0,.18),(3,-.21),(5,.22),(9,-.025)]])

def fascia_weather():
    # Humid streaks from rusty fixings under the eaves; on the board only.
    nt=M['lacquer'].node_tree; bs=craft.principled(M['lacquer'])
    position=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(position,sep.inputs[0])
    x,y,z=sep.outputs[:3]
    def op(t,x,y=None): return craft._math(nt,t,x,y)
    def mul(a,b): return op('MULTIPLY',a,b)
    def sub(a,b): return op('SUBTRACT',a,b)
    def sat(a): return craft._math(nt,'MULTIPLY',a,1,clamp=True)
    n=craft._noise(nt,17,4,coords=position,rough=.657).outputs[0]
    d=op('ADD',sub(3.342,z),mul(.104,sub(n,.5)))
    result=0
    for dx,w,l in [(.396,.056,.42),(.883,.021,.331),(1.432,.092,.548),(1.771,.027,.216),
                   (2.197,.064,.332),(2.821,.031,.492),(3.041,.091,.57),(3.782,.053,.295)]:
        offset=sub(sub(x,X+dx),mul(.092,sub(n,.5)))
        line=sub(1,mul(op('ABSOLUTE',offset),1/w))
        line=sub(line,mul(.646/l,d))
        result=op('MAXIMUM',result,mul(sat(mul(line,2.33)),sat(mul(16,sub(l,d)))))
    gate=mul(sat(mul(90,d)),sat(mul(100,sub(.011,op('ABSOLUTE',op('ADD',.257,y))))))
    tint=craft._mix_color(nt,mul(.814,mul(result,gate)),craft._source(nt,bs.inputs['Base Color']),(.028,.021,.017))
    nt.links.new(tint,bs.inputs['Base Color'])
    s=Batch('lost_gilding')
    for dx,z in [(.375,3.21),(.891,3.25),(1.751,2.886),(2.214,3.287),(2.864,2.906),(3.145,3.103),(3.68,3.207)]:
        for i in range(15):
            px=X+dx+u(-.073,.063);pz=z+u(-.027,.042)
            a=u(.007,.081);b=u(.005,.02)
            y=-.259-i*.00005
            s.face(pick(['teak','wood','teak','clay','smut']),[(px-a,y,pz),(px,y,pz+b),(px+.74*a,y,pz+b*.21),(px+a,y,pz-.002),(px,y,pz-b*.24)])
    for xx in [X+1.99,X+3.056]:
        for dz in [.259,.281]:
            s.box('tin',xx,-.271,3.03+dz,.091,.026,.018,(0,u(-.09,.118),0))
            for side in [-1,1]:
                s.span('copper',(xx+.032*side,-.276,3.03+dz),(xx+.032*side,-.296,3.03+dz),.007,7)
    s.end()

def bend_box(s,m,x,y,z,w,d,h,a,n,axis):
    # Segments let the long slats and vertical tapes follow the same bow.
    vs=[];fs=[]
    for j in range(n+1):
        for t,b in [(-1,-1),(1,-1),(1,1),(-1,1)]:
            dx=w*((j/n-.5) if axis==0 else -.5*b)
            dy=t*d/2
            dz=h*((j/n-.5) if axis else .5*b)
            vs.append((x+dx,y+dy*cos(a)-dz*sin(a),z+dz*cos(a)+dy*sin(a)))
        if j:
            for k in range(4):
                v=4*(j-1)+k;l=4*(j-1)+(k+1)%4
                fs.append((v,l,l+4,v+4))
    s.add(m,vs,fs+[(3,2,1,0),tuple(range(4*n,4*n+4))])

def reed_emblem(s,x,y,z,w,h,count):
    # Tea seal stencilled across the individual cane strips. Clip every
    # stroke to the slats so daylight breaks the print at each seam.
    surface('stencil',(.729,.495,.264),.63,0,21,(.266,.068,.049),(.576,1,3.8))
    q=Batch('print')
    xc=x-.532;zc=z-h+.316
    script(q,'stencil','\u8336',xc,y-.012,zc,.262,weight=1.15)  # Tea
    rnd=random.Random(SEED+118)
    for r,t in ((.178,.007),(.194,.0032)):
        def arc(j,d): return (xc+(r+d)*cos(j*tau/56),y-.012,zc+(r+d)*sin(j*tau/56))
        for j in range(56):
            if rnd.random()>.033:
                q.face('stencil',[arc(j,-t),arc(j,t),arc(j+1,t),arc(j+1,-t)])
    def clip(poly,height,sign):
        out=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            if (a.z-height)*sign>=0: out.append(a)
            if (a.z-height)*(b.z-height)<0:
                out.append(a.lerp(b,(height-a.z)/(b.z-a.z)))
        return out
    for f in q.f:
        vs=[V(q.v[i]) for i in f]
        if max(v.y for v in vs)-min(v.y for v in vs)>.004:continue
        for i in range(21,count):
            pts=clip(clip(vs,z-(i+.088)*h/count,-1),z-(i+.933)*h/count,1)
            if len(pts)>2: s.face('stencil' if rnd.random()>.079 else 'clay',pts)
    for i in range(31):
        xx=xc+rnd.uniform(-.202,.192)
        zz=zc+rnd.uniform(-.17,.161)
        s.box(rnd.choice(['blind','oak','carmine']),xx,y-.015,zz,rnd.uniform(.012,.041),.002,.004)
    for side in [-1,1]:
        xx=x+side*(w*.419)
        for j in range(13):
            zz=z-h+.054+j*.032
            s.span('cord',(xx-.015,y-.017,zz),(xx+.016,y-.018,zz+.019),.004,5)
    # Two newer lacings and a twine repair across a damaged section
    for dx in [-.329,.454]:
        bend_box(s,'fibre',x+dx,y-.014,z-h*.5,.009,.007,h,0,18,2)
        for k in range(5):
            zz=z-h+.18+.041*k
            s.span('cord',(x+dx-.019,y-.019,zz),(x+dx+.019,y-.019,zz+.035),.004,5)

def washed_shoe(idx,dx,level,lean):
    # Washed canvas high-tops, suspended by their laces. A swept rubber
    # rand and rolled collar, with a dark hollow rather than a solid top.
    q=Batch('drying_canvas')
    x=X+dx;y=-.737;z=UP+level
    top=V((x,y,z))
    def p(a,b,c):return top+V((a,b,c))
    def sweep(m,points,full=True):
        n=16
        pts=[]
        for dz,w,d,dy in points:
            pts.extend([p(w*cos(i*tau/n),dy+d*sin(i*tau/n),dz) for i in range(n)])
        fs=[]
        for j in range(len(points)-1):
            for i in range(n):
                k=j*n+i;l=j*n+(i+1)%n
                fs.append((k,l,l+n,k+n))
        if full: fs+=[tuple(range(n)),tuple(range(len(pts)-n,len(pts)))]
        q.add(m,pts,fs)
    levels=[(-.128,.014,.012,-.025),(-.145,.036,.038,-.038),(-.2,.041,.061,-.056),(-.26,.041,.055,-.05),(-.323,.05,.043,-.043),(-.373,.048,.033,-.034),(-.404,.032,.021,-.028),(-.414,.008,.009,-.023)]
    sweep('indigo',levels)
    sweep('ivory',[(dz,w+.003,.012,-.002) for dz,w,d,dy in levels])
    sweep('china',levels[-3:])
    q.line('blue',[p(w+.004,.001,dz) for dz,w,d,dy in levels],.003)
    oval(q,'black',p(0,-.109,-.197),(.032,.012,.047),n=12,lat=6)
    q.line('towel',[p(.034*cos(i*pi/10),-.116,-.197+.045*sin(i*pi/10)) for i in range(21)],.004,5)
    for side in (-1,1):
        q.line('cream',[top,p(side*.025,-.069,-.076),p(.02*side,-.102,-.244)],.0036,4)
        for i in range(4):
            hole=p(.021*side,-.105+i*.0048,-.243-.021*i)
            q.span('tin',hole,hole+V((0,.012,0)),.007,7)
            q.span('ivory',hole,hole+V((-.042*side,.005,-.02)),.0036,5)
    ob=q.end(top)
    ob.scale=(.91,.91,.91)
    animate(ob,2,[(f+idx*2,(.48 if idx==0 else -.66)+t) for f,t in [(0,.08),(19,-.18),(38,.25),(55,-.05),(66,.16),(79,-.15),(96,.24),(119,-.11),(126,-.08)]])
    animate(ob,1,[(f+idx*2,lean+t) for f,t in [(0,0),(15,.091),(33,-.154),(52,.053),(73,.09),(96,-.13),(107,-.02),(123,.057)]])
    q=Batch('shoe_hook')
    q.line('tin',[(x,-.531,z+.076),(x,-.731,z+.017),top,(x,y-.012,z+.028)],.008)
    q.span('iron',(x,-.531,z+.073),(x,-.456,z+.079),.016)
    q.end()

def sill_life():
    rng.seed(SEED+987)
    washed_shoe(0,.528,1.41,.139)
    washed_shoe(1,.731,1.286,-.127)
    q=Batch('kitchen_garden')
    # A broken pot rolls against the front retaining wire.
    x=X+1.762; y=-.558; z=UP+.176
    q.box('wood',x+.109,-.615,UP+.084,.249,.278,.04,(0,.019,.015))
    s=Batch('toppled')
    turned(s,'clay',0,0,0,[(.051,.002),(.066,.03),(.087,.139),(.097,.141),(.097,.174),(.084,.174),(.082,.14),(.064,.058)])
    s.ring('pot',0,0,.17,.091,.009,20)
    s.span('soil',(0,0,.139),(0,0,.153),.081,19)
    s.ring('chalk',0,0,.121,.085,.004,19)
    for j in range(21):
        a=u(0,tau)
        s.span(pick(['soil','root','soil']),(cos(a)*.046,sin(a)*.046,.145),(cos(a)*.066,sin(a)*.065,u(.151,.196)),.012,5,.005)
    ob=s.end()
    ob.location=(x,y,z)
    ob.rotation_euler=V((.608,-.777,.156)).to_track_quat('Z','Y').to_euler()
    for j in range(68):
        px=x+u(.048,.214);py=u(-.772,-.603)
        r=u(.005,.022)
        oval(q,pick(['root','soil','soil','soil','dust']),(px,py,UP+.105+r*.4),(r,r*u(.63,1.4),r*.776),u(-1,1),6,3)
    # Old provisions tins planted with cut spring onion roots and cuttings.
    for j,(dx,dy,dz,m) in enumerate([(.901,-.628,.105,'blue'),(2.421,-.605,.104,'vermilion'),(3.134,-.652,.106,'jade')]):
        x=X+dx; y=dy; z=UP+dz; h=[.216,.15,.202][j]
        q.span(m,(x,y,z),(x,y,z+h),.065,18)
        q.span('soil',(x,y,z+h),(x,y,z+h+.006),.059,16)
        q.span('cream',(x,y,z+.052),(x,y,z+h-.036),.066,18)
        for t in [0,.015,h-.009,h]:q.ring('tin',x,y,z+t,.066,.004,14)
        q.box(m,x,y-.067,z+h*.51,.058,.004,.041,(0,-.154,0))
        leaves=Batch('regrowth')
        for i in range(11):
            a=i*2.4; r=u(.011,.044)
            foot=V((x+cos(a)*r,y+sin(a)*r,z+h))
            d=V((cos(a)*2*r,sin(a)*1.6*r,u(.119,.361)))
            leaves.span('pale',foot,foot+d*.22,.008,6,.006)
            leaves.span(pick(['acacia','olive','box']),foot+d*.21,foot+d*.71,.007,6,.005)
            leaves.span('acacia',foot+d*.71,foot+d+V((.028,0,-.041)),.005,5,.001)
        plant_motion(leaves.end((x,y,z+h)),j+7)
    # Re-used preserve bottles, loose spoon and barber's brush in the old basket.
    for j,(dx,yy,dz) in enumerate([(2.12,-.573,.321),(2.241,-.541,.265),(2.025,-.425,.057)]):
        x=X+dx;z=UP+dz;r=.046+j*.003
        turned(q,'bottle' if j!=1 else 'blue',x,yy,z,[(r,0),(r,.124),(r*.643,.146),(r*.623,.195),(r*.695,.204)])
        q.span('tin' if j else 'vermilion',(x,yy,z+.196),(x,yy,z+.218),r*.767,12)
        q.box('paper',x,yy-r,z+.083,.059,.006,.061,(0,-.147,0))
        script(q,'lacquer','\u6c34',x,yy-r-.005,z+.083,.044)  # Water
    p=V((X+2.08,-.47,UP+.305));d=V((-.131,-.034,.377))
    q.span('oak',p,p+d*.712,.014,8,.022)
    q.span('tin',p+d*.695,p+d*.777,.026,8)
    for j in range(24):
        q.span(pick(['reed','dust','root','paper']),p+d*.75,p+d+V((u(-.039,.036),u(-.026,.023),u(-.031,.01))),.006,5,.004)
    q.span('tin',(X+2.255,-.523,UP+.294),(X+2.376,-.597,UP+.554),.007)
    oval(q,'tin',(X+2.386,-.597,UP+.576),(.026,.011,.049),.43)
    # Damp rag draped over the rail, one corner hangs lower.
    t=Batch('ragged_edge')
    x=X+2.975;y=-.783;z=UP+.204
    def rag(a,b):
        return (x+(a-.5)*.156+.061*b*b,y-.026-.022*b-.014*sin(a*16+b*3),z-.292*b+.077*b*a+.008*cos(a*13+b*9))
    for i in range(14):
        a=i/14; b=(i+1)/14
        t.face('rose',[rag(a,0),rag(b,0),(x+(b-.5)*.156,y+.03,z-.072),(x+(a-.5)*.156,y+.03,z-.072)])
        for j in range(16):
            t.face('rose' if j not in [11,13,14] else 'cream',[rag(a,j/16),rag(b,j/16),rag(b,(j+1)/16),rag(a,(j+1)/16)])
        pt=V(rag(a,1))
        t.span('paper',pt,pt+V((.004,0,u(-.028,-.006))),.0028,4)
    ob=t.end((x,y,z))
    animate(ob,0,[(f,v) for f,v in [(1,-.012),(23,-.002),(36,-.133),(45,-.048),(69,-.02),(94,-.122),(114,.021),(122,-.036)]])
    q.end()

def eaves_and_water():
    rng.seed(SEED+1214)
    surface('oxidized',(.175,.233,.236),.488,.483,6.13,(.374,.102,.039),(.917,2,2.1))
    surface('verdigris',(.315,.484,.391),.49,.426,8.6,(.144,.067,.034),(1,1,2))
    surface('algae',(.155,.212,.088),.553,0,6.2,(.074,.096,.048),(2,1,.45))
    surface('cement',(.469,.447,.394),.786,0,7,(.285,.193,.137),(1,1,.54))
    s=Batch('service_repairs')
    # Old downcomer is split at the seams; copper wire and wrapped sheet
    # metal are the quick repair. Mineral scars and damp travel down it.
    x=X+.073;y=-.245
    for i,(z,l) in enumerate([(.489,.10),(.896,.201),(2.049,.12),(3.091,.23),(4.569,.195),(5.634,.33)]):
        s.span(['rain','tin','verdigris','oxidized','tin','oxidized'][i],(x,y,z),(x,y,z+l),.058,15,.061)
        for j in range(3):
            zz=z+.012+j*.011
            s.ring('copper' if i%2 else 'iron',x,y,zz,.061,.005,15)
        s.span('zinc',(x-.019,y-.054,z),(x-.007,y-.059,z+l),.008,5)
        for j in range(8):
            a=u(-2.94,-.44)
            b=V((x+.059*cos(a),y+.059*sin(a),z+.017))
            s.span(pick(['dust','pale','flood','patina']),b,b+V((.004,0,u(.023,l-.007))),.004,4,.001)
    # A row of unused sign lights beneath the sagging planter ledge.
    for j,dx in enumerate((.54,1.913,3.072)):
        xx=X+dx;z=3.481-j*.016
        start=len(s.v)
        s.box('oxidized',xx,-.482,z,.086,.194,.063)
        s.line('iron',[(xx,-.524,z),(xx+.026,-.674,z-.003),(xx+.029,-.762,z-.026),(xx+.018,-.772,z-.094)],.011)
        s.line('ink',[(xx-.012,-.524,z-.032),(xx-.01,-.712,z-.011),(xx+.012,-.771,z-.079)],.007)
        xx+=.018
        s.span(['dust','china','copper'][j],(xx,-.772,z-.065),(xx,-.772,z-.111),.024,11,.031)
        s.span('verdigris' if j==1 else 'oxidized',(xx,-.772,z-.105),(xx,-.772,z-.16),.037,15,.084)
        s.ring('tin',xx,-.772,z-.16,.084,.006,19)
        if j!=1:
            oval(s,'chalk' if j==0 else 'smut',(xx,-.772,z-.171),(.034,.033,.042),n=12,lat=6)
        else:
            s.span('copper',(xx,-.772,z-.159),(xx,-.772,z-.192),.024,9)
            s.span('ink',(xx,-.772,z-.192),(xx,-.772,z-.195),.021,9)
        # One bent neck, a shorter bracket and a socket with no bulb.
        angle=[.08,-.416,.197][j]
        origin=V((xx,-.772,z-.065))
        mat=Euler(([-.19,.083,.23][j],angle,0)).to_matrix()
        for k in range(start,len(s.v)):
            pt=V(s.v[k])
            if pt.z<z-.065:pt=origin+mat@(pt-origin)
            pt.y+=max(0,-pt.y-.521)*[.07,.31,.048][j]
            s.v[k]=pt
        s.sag('ink',(xx,-.49,z-.022),(xx+.26,-.432,3.461),.07+j*.017,.006)
    # Weeds on the chipped lime where the downpipe empties.
    for dx,yy,z in [(.082,-.19,.187),(.143,-.202,.241),(.199,-.198,.139),(.294,-.193,.182),(.349,-.146,.211)]:
        q=V((X+dx,yy,z))
        for i in range(25):
            p=q+V((u(-.035,.031),u(-.044,.009),u(-.012,.036)))
            blade(s,pick(['acacia','algae','olive','oldleaf']),p,(u(-.029,.093),u(-.111,.004),u(.032,.243)),u(.006,.024),u(.017,.072),4,u(.147,1.453))
    for i in range(78):
        x0=X+u(.032,.296);z=u(.162,.477)
        width=u(.007,.031)
        s.face(pick(['algae','flood','cement','algae']),[(x0-width,-.19,z),(x0,-.191,z+u(.006,.079)),(x0+width,-.19,z),(x0+.004,-.191,z-u(.003,.039))])
    # A brittle panel of old tiles replaced piecemeal, a few cracked.
    for i in range(15):
        k=[6,10,19,20,35,45,52,59,60,71,77,80,92,99,103][i]
        xx=X+.174+(k%4-1.5)*.08;z=.197+(k//4)*.08
        s.box(pick(['tile1','tile5','tile3','tile4','pale','chalk']),xx,-.184,z,.074,.009,.074,(.034,u(-.058,.061),.007))
        if not i%3:
            s.line('smut',[(xx-.035,-.19,z-.024),(xx+.011,-.191,z+.009),(xx,-.19,z+.019),(xx+.017,-.19,z+.037)],.0022,4)
    s.end()
    s=Batch('ridge_splints')
    # Strapping cleats, split folded tin patches underneath and over the hood.
    for i,(dx,w) in enumerate([(.278,.146),(.442,.097),(1.572,.208),(1.856,.144),(2.231,.199),(2.971,.369),(3.507,.178)]):
        x=X+dx;z=UP+2.463+.017*sin(12*dx/4.46+.42)+.009*cos(7*dx/4.46+.51)
        mat=['tin','rain','oxidized','zinc','verdigris','oxidized','tin'][i]
        def edge(t):
            return z+.009*cos(t*11+i)+.007*t
        for j in range(7):
            a,b=j/7,(j+1)/7
            xa=x+w*(a-.5);xb=x+w*(b-.5)
            s.face(mat,[(xa,-.889,edge(a)+.019),(xb,-.889,edge(b)+.019),(xb,-.892,edge(b)-.048),(xa,-.892,edge(a)-.048)])
            s.face(mat,[(xa,-.892,edge(a)-.048),(xb,-.892,edge(b)-.048),(xb,-.682,edge(b)+.035),(xa,-.682,edge(a)+.035)])
            s.span('tin',(xa,-.893,edge(a)-.048),(xb,-.893,edge(b)-.048),.005,5)
        for k in range(3):
            xx=x+(k-1)*w*.372
            s.span('copper' if k==1 else 'iron',(xx,-.898,z-.013),(xx,-.858,z-.013),.009,7)
        for k in range(5):
            xx=x+u(-.47,.46)*w
            s.span('clay',(xx,-.894,z+.009),(xx+.001,-.895,z-u(.019,.039)),.004,4,.001)
    # Torn tarred felt has trapped leaf litter and seeds in the valley.
    for dx in [.27,1.456,1.635,3.289]:
        x=X+dx
        p=V((x,-.14,6.296))
        for k in range(9):
            q=p+V((u(-.092,.098),u(-.053,.038),u(-.014,.009)))
            d=V((u(-.176,.128),u(-.173,.01),u(.189,.433)))
            blade(s,pick(['moss','olive','basil','oldleaf','acacia']),q,d,u(.016,.039),u(.102,.261),7,u(-1,1))
        for k in range(31):
            xx=x+u(-.136,.134)
            s.box(pick(['soil','algae','moss','clay','cement']),xx,-.144+u(-.071,.039),6.284+u(-.014,.017),u(.009,.037),u(.018,.051),u(.016,.033),(u(-.5,.6),u(-.5,.3),0))
    s.end()
    # Rusted junction box, missing cover, six ceramic terminal blocks.
    s=Batch('spent_wiring')
    x=X+2.082;y=-.126;z=6.526
    s.box('oxidized',x,y*.5,z,.278,.134,.264,(0,.011,0))
    s.box('black',x,y-.004,z,.249,.019,.231)
    s.frame('tin',x,y-.031,z,.276,.054,.259,.014)
    for i in range(3):
        for j in [-1,1]:
            xx=x+.068*(i-1);zz=z+.057*j
            s.span('chalk',(xx,y-.021,zz),(xx,y-.065,zz),.025,9,.019)
            s.span('copper',(xx,y-.061,zz),(xx,y-.076,zz),.011)
        s.sag('ink' if i==0 else 'copper',(xx,y-.078,z+.056),(xx,y-.078,z-.061),.012,.005)
        s.line(pick(['ink','jade','iron']),[(xx,y-.073,z-.058),(xx-.021,-.236,z-.112),(xx+.016,-.273,z-.196),(xx+.089,-.291,z-.215-i*.017),(x+.236,-.301,z-.172-i*.014),(x+.303,-.281,z-.091-i*.031)],.007)
    for k in range(7):
        xx=x+.293+k*.013
        s.span('tin' if k in [1,5] else 'cord',(xx,-.281,z-.161),(xx,-.281,z-.081),.007,6)
    s.end()

def glass_surgery():
    # Lead corners fixed with sleeves of solder. One cracked fanlight has
    # been sealed with two scraps of the same page as the lower window.
    rng.seed(SEED+1346)
    s=Batch('glazing_repairs')
    for i,(k,side) in enumerate([(0,-1),(1,1),(4,1),(6,-1),(7,1),(8,-1),(10,1),(11,-1),(13,1)]):
        x=X+.335+(.5+k//4)*.9825+(k%4-1.5)*.214
        z=UP+2.01+side*.185
        y=-.395
        s.span('zinc' if i%3 else 'tin',(x,y-.013,z),(x,y+.016,z),.021,8)
        for sign in [-1,1]:
            end=(x+.032*sign,y,z-.055*side)
            s.span('copper' if i in [2,6] else 'tin',(x,y,z),end,.016,6,.012)
            s.span('zinc',(end[0]-.009*sign,y,end[2]+.016*side),end,.018,6)
    for j,(dx,dz,a) in enumerate([(1.469,1.578,-.28),(2.152,1.938,.213),(.952,2.093,.74)]):
        x=X+dx;z=UP+dz;y=-.328
        for k in range(4):
            theta=k*1.527+.34*j
            p=V((x,y,z))
            for i in range(3):
                theta+=u(-.46,.512)
                q=p+V((cos(theta)*.035,0,sin(theta)*.042))
                s.span('ink',p,q,.0027,4)
                if i==2:s.span('pale',p+V((.004,0,0)),q,.0016,4)
                p=q
        s.box('paper' if j else 'ivory',x,y-.002,z,.097,.003,.141,(0,a,0))
        for k in range(6):
            d=(k-2.5)*.016
            s.box('char' if k!=5 else 'lacquer',x+sin(a)*d,y-.005,z+cos(a)*d,u(.038,.075),.001,.004 if k!=5 else .009,(0,a,0))
        for sign in [-1,1]:
            s.box('dust',x+.016*sign,y-.008,z+.062*sign,.059,.002,.016,(0,a-.25,0))
    s.end()

def storm_glass():
    # Putty breaks at the lower corners, and wind-driven rain beads at
    # those stops. Most of the pane remains clear beneath the deep hood.
    rng.seed(SEED+896)
    s=Batch('sash_putty')
    for dx in (1.809,2.791):
        for side in [-1,1]:
            x=X+dx+side*.389
            for dz in (.54,1.145):
                z=UP+dz
                length=u(.143,.368)
                for i in range(14):
                    f=i/14
                    w=.013*(1-.7*f)+u(.001,.013)
                    m=pick(['dust','wood','chalk','dust','faded'])
                    xx=x+side*.024
                    s.face(m,[(xx,-.354,z+f*length),(xx-side*w,-.351,z+(f-.029)*length),
                              (xx-side*w*.619,-.351,z+(f+.078)*length),(xx,-.354,z+(f+.072)*length)])
                for j in range(14):
                    xx=x-side*u(.004,.102)
                    zz=z+u(.018,.224)
                    bead(s,(xx,-.349,zz),u(.0025,.0067),u(1.1,2.17))
                    if j%6==0:rain_trail(s,(xx,-.35,zz),u(.043,.169),.005)
                p=V((x,-.373,z+.009))
                if rng.random()>.5:
                    s.box('dust',*p,.072,.044,.026,(.15,.15,-.043))
                    s.box('ivory',*(p+V((0,-.021,.013))),.053,.029,.009,(-.054,.19,-.009))
            # Loose wire at the hinged side and a retaining eye
            q=V((x+side*.026,-.447,UP+1.591))
            s.line('copper',[q,q+V((.021*side,-.018,-.045)),q+V((.032*side,-.013,-.122)),q+V((.008*side,0,-.153))],.005,5)
            s.span('zinc',q+V((.008*side,.026,-.153)),q+V((.008*side,-.007,-.153)),.012,7)
    s.end()
    # Old paint has worn through the exposed arrises on the centre mullions.
    s=Batch('peeling_edges')
    for dx in [.335,1.3175,2.30,3.2825]:
        for j in range(35):
            x=X+dx+pick([-.008,.008]);z=UP+u(.481,2.279)
            w=u(.002,.009);h=u(.007,.063);y=-.434-j*.00001
            s.face(pick(['wood','teak','dust','flood','oak']),[(x-w,y,z),(x,y,z-h),(x+w,y,z+.22*h),(x+.19*w,y,z+h)])
    s.end()
