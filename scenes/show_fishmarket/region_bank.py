"""Land side fish co-operative. Local shop elevations face +X, lettering defaults to -Y.
Subassemblies are batched locally. Every moving surface has its own pivot or keyed mesh.
"""
import bpy, base, craft
from math import sin, cos, pi, tau, exp, radians as rad, sqrt
from mathutils import Vector as V, Euler, Matrix
from random import Random

# Immutable placement data. A separate seed per pass stabilizes neighbouring
# props when one shelf, price or piece of fish is revised in the next round.
SEED = 7611
PRINT_SEED, PAPER_GRAIN = 1847, 938
NEAR_ICE_BONUS = 230
FINE_ICE_PER_BOX = (1250,1250,1250,1380,1380,1380)
KIPPER_HOOKS = (.079,.188,.341,.494,.602,.745,.917)
RETURN_ORIGIN = (-2.685,-1.443)
DRIP_CYCLES = ((-.431,38,12),(-.404,73,6),(.931,56,39),(-.764,49,15),(.387,47,9),(.352,65,24))
TRAY_TAGS = ((0,.096,.193,48,20),(0,-.022,1.289,67,22),(1,.099,-.772,51,23),
             (2,.081,.2,44,21),(4,.184,-.36,44,20))
PACKETS = ((-1.127,),(-.926,-.426,.538),(.666,1.141),(-1.459,-.676,.298),(0,.68))

X0,X1,Y0,Y1 = base.BANK_RECT
X = base.BANK_WALL_X
G = base.FLOOR_Z
CX0,CX1,CY0,CY1 = base.BANK_CANOPY
PANELS, PATCHES, TIES = 8, 6, 5
WINDOWS = (-5.05,-2.06,.23,2.51,5.94,9.04,11.86,15.2,19.19)
DOORS = (-3.37,7.44,16.68)
SHUTTERS = (1.39,10.38,20.82)
HATCHES = (-.92,4.26,13.55,17.85)
DRAINS = (-4.11,-2.735,.843,3.28,6.73,9.74,12.64,16.01)
CLIPS, NAILS, REGLAZED = 76, 180, 7
# slab centre x,y, short width, length, height, heading, tray count
STALLS = ((-2.59,.47,1.20,2.91,.862,-3,3),(-3.56,3.75,1.22,2.76,.972,-16,3),
          (-2.77,7.83,1.52,3.1,.795,8,3),(-3.44,12.24,1.58,3.74,.924,-13,3),
          (-2.88,18.26,1.51,2.54,.88,-7,2))
SCALES = (0,2)
FISH_PER_TRAY = (7,6,7,6,6,7,6,6,6,6,6,6,6,6)
ICE_PER_TRAY = 145
SHELF_CENTRES = ((-3.41,1.25),(-4.96,5.72),(-4.96,11.34))
SHELF_LEVELS, STOCK_PER, TOOLS = 3, 12, 19
BIN_N, PAIL_N, BASKET_N, CAGES = 5,9,7,3
STACKS = ((-3.986,-.58,4),(-2.26,2.52,4),(-2.35,3.24,2),(-4.24,1.4,2),(-4.63,2.05,3),
          (-3.07,5.82,3),(-2.17,5.98,2),(-4.8,7.95,2),(-2.49,10.05,5),(-4.8,14.8,3),(-2.68,15.48,4))
SIGNS = ('COLD STORE','RECEIVING','SALTERS','NORTH PIER   •   CO-OPERATIVE','ICE','BOX RETURN','NET STORE','STORES','PACKING')
R = Random(SEED)
u, pick = R.uniform, R.choice
M = {}


def obj(name,data,pos=(0,0,0),rot=(0,0,0)):
    ob=bpy.data.objects.new('BANK_'+name,data)
    col.objects.link(ob)
    ob.location=pos
    ob.rotation_euler=rot
    return ob

def mat(key,c,r=.58,metal=0,texture=None,emit=0):
    m=M[key]=bpy.data.materials.new('BANK_'+('EMIT_' if emit else '')+key)
    b=craft.principled(m)
    b.inputs['Base Color'].default_value=(*c,1)
    b.inputs['Roughness'].default_value=r
    b.inputs['Metallic'].default_value=metal
    if emit:
        b.inputs['Emission Color'].default_value=(*c,1)
        b.inputs['Emission Strength'].default_value=emit
        m.cycles.emission_sampling='NONE'
    if not texture: return
    nt=m.node_tree
    link=nt.links.new
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    mapping=nt.nodes.new('ShaderNodeMapping')
    link(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],mapping.inputs[0])
    grain={'wood':(21,2,43),'plank':(32,41,2.1),'slab':(24,3,37),'salt':(12,12,3),
           'canvas':(9,9,4),'wet':(18,13,14),'tin':(22,22,7)}[texture]
    mapping.inputs['Scale'].default_value=grain
    n=craft._noise(nt,1,4,coords=mapping.outputs[0]).outputs[0]
    f=craft._noise(nt,8.3,2,coords=mapping.outputs[0]).outputs[0]
    op=lambda k,a,d:craft._math(nt,k,a,d)
    # Timber bleaching, stains and the dark layer of earlier paint.
    fac=op('ADD',op('MULTIPLY',op('SUBTRACT',n,.39),2.45),op('MULTIPLY',geo.outputs['Random Per Island'],.39))
    fac=op('ADD',fac,op('MULTIPLY',op('SUBTRACT',f,.49),.91))
    dark=tuple(t*.34 for t in c)
    bright=tuple(min(.91,t*1.42+.017) for t in c)
    colour=craft._mix_color(nt,fac,dark,bright)
    if texture in ('wood','plank','salt','slab'):
        mask=craft._math(nt,'MULTIPLY',op('SUBTRACT',n,.631),14,True)
        colour=craft._mix_color(nt,mask,colour,(.34,.235,.145) if texture!='salt' else (.145,.091,.06))
    link(colour,b.inputs['Base Color'])
    link(op('ADD',r,op('MULTIPLY',op('SUBTRACT',fac,.5),.31)),b.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0018 if texture in ('wood','plank','slab') else .00067
    bump.inputs['Strength'].default_value=.58
    link(op('ADD',n,op('MULTIPLY',f,.49)),bump.inputs['Height'])
    link(bump.outputs[0],b.inputs['Normal'])
    if texture in ('plank','salt','wood'): craft.grime(m,amount=.74,height=.45,streaks=texture=='salt')
    if texture=='slab': craft.wet(m,.47,4)
    if texture=='canvas':
        b.inputs['Sheen Weight'].default_value=.23
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        link(colour,tr.inputs['Color'])
        mix=nt.nodes.new('ShaderNodeMixShader')
        link(craft._math(nt,'MULTIPLY',op('SUBTRACT',fac,.19),.7,True),mix.inputs[0])
        link(b.outputs[0],mix.inputs[1])
        link(tr.outputs[0],mix.inputs[2])
        link(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])

def palette():
    for key,c in [('pine',(.355,.227,.127)),('drift',(.33,.295,.235)),('tar',(.082,.066,.048)),
                  ('rust',(.26,.064,.032)),('aqua',(.065,.163,.159)),('ash',(.47,.363,.238)),('ink',(.038,.064,.081))]:
        mat(key,c,.53,0,'wood')
    for key,c in [('post',(.157,.105,.069)),('sage',(.129,.215,.181)),('ochre',(.465,.243,.057)),
                  ('cream',(.54,.47,.337)),('plum',(.193,.044,.042))]: mat(key,c,.59,0,'plank')
    for key,c in [('concrete',(.24,.22,.185)),('putty',(.565,.53,.397)),('scum',(.075,.082,.054))]:
        mat(key,c,.78,0,'salt')
    for key,c in [('beech',(.419,.287,.175)),('marble',(.566,.595,.54)),('slate',(.109,.128,.122))]:
        mat(key,c,.41,0,'slab')
    for key,c,r,mt in [('iron',(.061,.064,.057),.47,.58),('zinc',(.4,.442,.45),.34,.73),
                        ('steel',(.58,.591,.55),.22,.89),('brass',(.492,.283,.105),.29,.69),
                        ('oxide',(.234,.091,.051),.64,.32),('glaze',(.61,.635,.571),.27,.16),
                        ('blue',(.052,.126,.222),.28,.23),('bile',(.428,.393,.117),.33,.2),
                        ('wine',(.32,.045,.032),.34,.21),('jade',(.058,.264,.209),.34,.19)]:
        mat(key,c,r,mt,'tin')
    for key,c in [('red',(.313,.065,.054)),('bone',(.618,.533,.382)),('hem',(.163,.036,.023)),
                  ('khaki',(.277,.235,.153)),('flax',(.483,.431,.294)),('denim',(.065,.146,.204)),
                  ('linen',(.593,.568,.474)),('oilskin',(.53,.295,.073))]: mat(key,c,.74,0,'canvas')
    for key,c,r in [('coal',(.018,.023,.019),.35),('twine',(.376,.259,.136),.71),
                    ('paper',(.696,.617,.422),.56),('chalk',(.792,.775,.633),.72),
                    ('green',(.03,.077,.033),.131),('amber',(.183,.048,.014),.165),
                    ('jar',(.17,.246,.207),.14),('pane',(.069,.127,.147),.213)]:
        mat(key,c,r)
    mat('frost',(.96,.605,.335),.45,emit=3.8)
    mat('opal',(.916,.624,.337),.39,emit=.58)
    mat('mist',(.411,.553,.527),.24,emit=.24)
    mat('dim',(.46,.258,.131),.34,emit=.33)

def rotation(a):
    return Matrix.Rotation(a,3,'Z') if isinstance(a,(int,float)) else Euler(a).to_matrix()

def lettering(s,p,size,m='chalk',a=0,slant=0,scale=1):
    d=bpy.data.curves.new('BANK_Imprint','FONT')
    d.body=s
    d.align_x='CENTER'
    d.align_y='CENTER'
    d.size=size
    d.space_character=1.11
    d.resolution_u=3
    d.shear=slant
    d.extrude=0
    d.materials.append(M[m])
    o=obj('Script '+s,d,p,(pi/2,0,a))
    o.scale.x=scale
    return o

# Batch by assembly. Angles in radians. Local +Z vertical unless otherwise specified.
class Batch:
    def __init__(self,name,pos=(0,0,0),yaw=0):
        self.name=name
        self.uv={}
        self.pigment={}
        self.pos=V(pos)
        self.rot=rotation(yaw)
        self.v,self.f,self.m,self.s=[],[],[],[]
    def w(self,p): return self.pos+self.rot@V(p)
    def add(self,points,faces,m,smooth=False):
        j=len(self.v)
        self.v.extend(points)
        self.f.extend(tuple(i+j for i in face) for face in faces)
        self.m.extend([m]*len(faces) if isinstance(m,str) else m)
        self.s.extend([smooth]*len(faces) if isinstance(smooth,bool) else smooth)
    def finish(self,bevel=0):
        me=bpy.data.meshes.new('BANK_'+self.name)
        me.from_pydata(self.v,[],self.f)
        slots={k:i for i,k in enumerate(dict.fromkeys(self.m))}
        for k in slots: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',[slots[k] for k in self.m])
        me.polygons.foreach_set('use_smooth',self.s)
        if self.pigment:
            attr=me.attributes.new('BANK_pigment','FLOAT','POINT')
            attr.data.foreach_set('value',[self.pigment.get(i,.5) for i in range(len(self.v))])
        if self.uv:
            uv=me.uv_layers.new(name='BANK_Print')
            uv.data.foreach_set('uv',[c for loop in me.loops for c in self.uv.get(loop.vertex_index,(0.,0.))])
        me.update()
        o=obj(self.name,me,self.pos,self.rot.to_euler())
        if bevel: craft.bevel(o,bevel,segments=1)
        return o
    def box(self,p,d,m,a=0):
        x,y,z=[i*.5 for i in d]
        pts=[(i,j,h) for h in (-z,z) for i,j in [(-x,-y),(x,-y),(x,y),(-x,y)]]
        t=rotation(a)
        p=V(p)
        self.add([p+t@V(i) for i in pts],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
    def beam(self,p,q,w,m,h=None):
        p,q=V(p),V(q)
        self.box((p+q)/2,(w,h or w,(q-p).length),m,(q-p).to_track_quat('Z','Y').to_euler())
    def lathe(self,p,profile,m,n=12,a=0,caps=True,smooth=True):
        # Contour from foot up the outside and down the inside. (z,radius)
        t=rotation(a)
        p=V(p)
        ring=[(cos(i*tau/n),sin(i*tau/n)) for i in range(n)]
        pts=[p+t@V((r*x,r*y,z)) for z,r in profile for x,y in ring]
        faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
               for j in range(len(profile)-1) for i in range(n)]
        soft=[smooth]*len(faces)
        if caps:
            faces.extend([tuple(reversed(range(n))),tuple(range(len(pts)-n,len(pts)))])
            soft.extend([False,False])
        self.add(pts,faces,m,soft)
    def rod(self,p,q,r,m,n=8):
        d=V(q)-V(p)
        self.lathe(p,[(0,r),(d.length,r)],m,n,d.to_track_quat('Z','Y').to_euler())
    def line(self,pts,r,m,n=5):
        vs=[]; fs=[]
        pts=list(map(V,pts))
        for j,p in enumerate(pts):
            v=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            x=(v.orthogonal() if not j else y.cross(v)).normalized()
            y=v.cross(x)
            vs.extend(p+r*(cos(tau*i/n)*x+sin(tau*i/n)*y) for i in range(n))
            if j:
                for i in range(n):
                    b=n*(j-1)+i; c=n*(j-1)+(i+1)%n
                    fs.append((b,c,c+n,b+n))
        self.add(vs,fs,m,True)
    def text(self,s,p,size,m='chalk',a=0,**kw):
        return lettering(s,self.w(p),size,m,self.rot.to_euler().z+a,**kw)

def movement(ob,axis,rest,amount,phase,speed=1):
    for f in range(-3,126,3):
        g=sum(exp(-((f-k-2)/7.)**2) for k in base.GUSTS)
        ob.rotation_euler[axis]=rest+amount*(.44*sin(f*.21*speed+phase)+.22*sin(f*.415*speed+3*phase)+g)
        ob.keyframe_insert('rotation_euler',index=axis,frame=f)

def lamp(y,num):
    k='LAMP_Hatch_%d'%num
    h=2.27
    a=Batch('Porcelain hood',(X,y,h))
    a.box((.13,0,.082),(.27,.13,.066),'iron')
    a.box((.243,0,0),(.152,.366,.231),'frost')
    for z in (-.117,.117):
        a.box((.249,0,z),(.197,.414,.025),'oxide')
    for i in range(6):
        a.rod((.328,i*.068-.17,-.115),(.328,i*.068-.17,.115),.006,'iron')
    a.finish()
    ld=bpy.data.lights.new('BANK_'+k,'POINT')
    ld.energy=32
    ld.color=(1,.581,.309)
    ld.shadow_soft_size=.136
    obj(k,ld,(X+.486,y,h-.078))


def packing_light():
    # A person crossing the strip of diffuse backlight inside the packing
    # shed, visible only as a penumbra through the wired glass. The projection
    # is in metres so it stays in register across the divided lights.
    mat('packing glass',(.872,.515,.216),.5,emit=.572)
    m=M['packing glass']
    p=craft.principled(m)
    nt=m.node_tree
    link=nt.links.new
    new=nt.nodes.new
    src=new('ShaderNodeNewGeometry').outputs['Position']
    xyz=new('ShaderNodeSeparateXYZ')
    link(src,xyz.inputs[0])
    y,z=xyz.outputs[1],xyz.outputs[2]
    def motion(name,keys):
        n=new('ShaderNodeValue')
        n.label=name
        for t,val in keys:
            n.outputs[0].default_value=val
            n.outputs[0].keyframe_insert('default_value',frame=t)
        return n.outputs[0]
    shift=motion('Passing the hatch',[(1,4.73),(14,4.41),(29,3.78),(45,3.235),(60,2.869),(76,2.76),(89,2.63),(112,1.924),(120,1.718)])
    height=motion('Stooping at the counter',[(1,1.704),(12,1.729),(24,1.681),(35,1.747),(46,1.705),(57,1.738),(73,1.573),(85,1.63),(94,1.715),(109,1.661),(120,1.707)])
    def op(t,a,b): return craft._math(nt,t,a,b)
    def sq(a): return op('MULTIPLY',a,a)
    def div(a,b): return op('MULTIPLY',a,1/b)
    def offset(a,b): return op('SUBTRACT',a,b)
    dy=offset(y,shift)
    dz=offset(z,height)
    def shadow(x,z,w,h):
        d=op('ADD',sq(div(offset(dy,x),w)),sq(div(offset(dz,z),h)))
        return d
    forms=[shadow(0,.005,.136,.164),shadow(-.022,.096,.181,.081),
           shadow(-.126,.015,.06,.047),shadow(.035,-.149,.096,.161),
           shadow(.064,-.321,.279,.189),shadow(.092,-.617,.271,.423)]
    a=forms[0]
    for b in forms[1:]: a=op('MINIMUM',a,b)
    mottle=craft._noise(nt,4.77,5,coords=src).outputs[0]
    fog=craft._noise(nt,54,3,coords=src).outputs[0]
    mask=craft._math(nt,'MULTIPLY',offset(2.18,a),.477,True)
    dirt=op('ADD',op('MULTIPLY',mottle,.982),op('MULTIPLY',fog,.563))
    c=craft._mix_color(nt,dirt,(.219,.114,.048),(.974,.594,.302))
    result=craft._mix_color(nt,mask,c,(.064,.041,.023))
    link(result,p.inputs['Emission Color'])
    link(result,p.inputs['Base Color'])
    if nt.animation_data: nt.animation_data.action.name='BANK_Passing'
    mat('salt blind',(.088,.101,.092),.214,.137,'tin')
    nt=M['salt blind'].node_tree
    mix=nt.nodes.new('ShaderNodeMixShader')
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    mix.inputs[0].default_value=.853
    nt.links.new(craft.principled(M['salt blind']).outputs[0],mix.inputs[1])
    nt.links.new(clear.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])

def behind_glass():
    mat('soot',(.043,.047,.039),.896,0,'salt')
    nt=M['soot'].node_tree
    n=nt.nodes.new('ShaderNodeMixShader')
    trans=nt.nodes.new('ShaderNodeBsdfTransparent')
    n.inputs[0].default_value=.726
    nt.links.new(craft.principled(M['soot']).outputs[0],n.inputs[1])
    nt.links.new(trans.outputs[0],n.inputs[2])
    nt.links.new(n.outputs[0],nt.nodes.get('Material Output').inputs[0])
    b=Batch('Packing bench',(X,0,G))
    rnd=Random(SEED+471)
    v=rnd.uniform
    b.box((-.278,2.686,1.69),(.021,1.649,1.516),'packing glass')
    b.box((-.133,2.779,1.027),(.209,1.373,.075),'cream')
    b.box((-.121,2.761,1.966),(.17,1.254,.037),'post')
    b.box((-.148,4.193,1.114),(.391,1.606,.093),'post')
    b.box((-.217,4.279,1.496),(.241,1.46,.045),'aqua')
    # The preparation bench falls away behind the near shelf of preserves.
    for y,h,n,x in ((2.374,1.064,6,-.127),(2.53,1.982,5,-.108),(3.643,1.517,8,-.231)):
        for k in range(n):
            hh=v(.089,.287)
            r=v(.033,.061)
            p=(x+v(-.019,.017),y+k*.147+v(-.024,.023),h)
            if k in (1,4):
                b.box((p[0],p[1],p[2]+hh/2),(.105,.107,hh),'sage' if k==1 else 'flax',v(-.17,.17))
            else:
                b.lathe(p,[(0,r),(hh*.68,r),(hh*.794,.018),(hh,.018)],rnd.choice(('green','blue','amber','jade','ash')),8)
                b.lathe((*p[:2],p[2]+hh-.01),[(0,.021),(.019,.022)],'zinc',7)
    for y0 in (2.34,3.27,3.733,4.785):
        b.box((-.13,y0,1.59),(.091,.042,1.124),'post')
    # Dull soot above the bright lintels, dry streaks and wired repair panes.
    for y,w in ((2.51,1.21),(4.26,1.71),(5.94,1.21)):
        for k in range(28):
            yy=y+v(-w*.47,w*.46)
            h=v(.042,.276)
            s=v(.013,.082)
            b.add([(.022,yy,2.489),(.023,yy+s,2.49),(.023,yy+.033,2.49+h*.761),(.022,yy+.011,2.49+h)],[(0,1,2,3)],'soot')
    # Chipped transfer on the window glass, backing putty and pieces of tape.
    for j,y in enumerate((2.394,2.693,3.00,5.582)):
        if j in (1,3): b.text(('CURE','CURING','ICE','BOXES')[j],(-.016,y,1.889),.056,'letters',pi/2)
        if j==0 or j==2:
            for a in (-.71,.71):
                b.box((-.016,y,2.118),(.0021,.026,.287),'khaki',(a,0,0))
    for i,y in enumerate((2.226,2.457,2.939)):
        x=.203
        for j in range((1,4,2)[i]):
            b.box((x,y,.984+j*.014),(.108,.174,.012),rnd.choice(('flax','paper','khaki','ink')),v(-.15,.14))
    b.finish()
    # Old sou'wester coat on the wall hook between hatch and window.
    b=Batch('Packing coat',(X-.26,4.737,2.201))
    b.rod((-.268,0,.019),(.037,0,.019),.012,'iron')
    b.line([(.044,0,.019),(.026,0,.046),(-.01,0,.018),(.002,0,-.047),(.006,-.179,-.134),(.003,.194,-.136),(0,0,-.045)],.007,'oxide')
    v=[]; faces=[]
    for j,(z,w) in enumerate(((-.041,.079),(-.114,.193),(-.236,.237),(-.43,.217),(-.722,.212),(-.913,.246))):
        for k in range(25):
            t=tau*k/24
            v.append((.09*cos(t)+.023*sin(t*7+.9*j),w*sin(t),z+.024*sin(3*t+j*.2)))
            q=j*25+k
            if k and j: faces.append((q-26,q-1,q,q-25))
    b.add(v,faces,'oilskin',True)
    for s in (-1,1):
        b.lathe((0,.182*s,-.146),[(-.621,.043),(-.544,.054),(-.274,.073),(0,.069)],'oilskin',9,(s*.198,.091,0))
        b.line([(.095,.037*s,-.072),(.106,.1*s,-.198),(.091,.017*s,-.351)],.015,'khaki',5)
    for k in range(6): b.rod((.089,0,-.239-.112*k),(.112,0,-.239-.112*k),.009,'brass',6)
    b.finish()


def building():
    # Recess the hollow behind the frontage. Keep the line of structural posts free.
    a=Batch('Packing room',(X,0,G))
    mid=(Y1+Y0)*.5
    length=Y1-Y0
    a.box((X0-X+.09,mid,1.49),(.17,length,2.98),'concrete')
    for y in (Y0+.068,Y1-.068):
        a.box(((X0-X)/2,y,1.498),(X-X0,.13,2.996),'sage')
    # Cap boards leave a channel under the Hall braces
    for lo,hi in [(X0,base.POST_X[0]-.17),(X-.026,X+.28)]:
        a.box(((lo+hi)/2-X,mid,3.018),(hi-lo,length,.09),'tar')
    for l,r in zip([Y0]+[y+.16 for y in base.POST_Y[1:]],[y-.16 for y in base.POST_Y[1:]]+[Y1]):
        a.box((-.521,(l+r)*.5,3.018),(.914,r-l,.09),'tar')
    a.box((-.052,mid,2.738),(.14,length,.512),'sage')
    a.box((.026,mid,2.49),(.135,length,.065),'post')
    a.box((.19,mid,2.998),(.112,length,.144),'aqua')
    slots=sorted([(y,'win',1.07 if -.5<y<.5 else 1.21) for y in WINDOWS]+[(y,'door',1.055) for y in DOORS]+
                 [(y,'shut',.926 if i!=2 else 1.7) for i,y in enumerate(SHUTTERS)]+
                 [(y,'hatch',1.71 if i in (1,2) else 1.01) for i,y in enumerate(HATCHES)])
    start=Y0+.12
    for i,(y,t,w) in enumerate(slots+[(Y1-.12,'end',0)]):
        stop=y-w/2
        if stop>start:
            a.box((-.052,(start+stop)/2,1.242),(.146,stop-start,2.484),'putty')
        start=y+w/2
        if t=='end': break
        for side in (-1,1):
            a.box((.029,y+side*w*.5,1.254),(.136,.071,2.508),'post')
        if t in ('hatch','win'):
            a.box((-.061,y,.455),(.174,w,.91),'concrete')
            a.box((.017,y,.112),(.129,w,.223),'scum')
            a.box((.06,y,2.427),(.19,w,.112),'cream')
            a.box((.112,y,.935),(.53 if t=='hatch' else .34,w+.054,.087),'drift')
        if t=='win':
            window(a,y,w,WINDOWS.index(y))
        elif t=='door':
            door(a,y,w,DOORS.index(y))
        elif t=='shut':
            shutter(y,w,SHUTTERS.index(y))
        elif t=='hatch':
            hatch(a,y,w,HATCHES.index(y))
    a.finish()
    for j,y in enumerate((-.75,4.65)): lamp(y,j+1)

def window(a,y,w,j):
    for i in range(5):
        a.box((.011,y+(i-2)*w/4,1.68),(.061,.033,1.423),'iron')
    for i in range(4):
        a.box((.01,y, .987+.462*i),(.06,w,.039),'iron')
    for i in range(4):
        for k in range(3):
            m=pick(('mist','opal','dim')) if j in (3,4,6) else pick(('pane','mist','pane'))
            if j<REGLAZED and k==j%3 and i==j%4: m='putty' if j%2 else 'aqua'
            if j==3 and m not in ('putty','aqua'): m='salt blind'
            if j in (4,6) and m not in ('putty','aqua'): m='pane' if i!=1 or k!=2 else 'dim'
            a.box((-.028,y+(i-1.5)*w/4,1.216+k*.462),(.018,w/4-.012,.453),m)
    for i in range(7):
        a.rod((.112,y+(i-3)*.167,.963),(.112,y+(i-3)*.167,2.39),.011,'oxide',6)
    for z in (1.26,2.07): a.box((.118,y,z),(.027,w,.036),'iron')

def door(a,y,w,j):
    m=('plum','sage','ochre')[j]
    for i in range(9):
        a.box((0,y+(i-4)*w/9,1.102),(.08,w/9-.004,2.2),m if i!=j else 'post')
    for h in (.256,1.88):
        a.box((.057,y,h),(.04,w,.124),'drift')
        a.box((.084,y-.295,h),(.016,.479,.066),'iron')
    a.beam((.06,y-.427,.265),(.06,y+.427,1.87),.05,'drift',.106)
    a.box((0,y,2.34),(.12,w,.28),'ink')
    a.line([(.053,y+.37,.89),(.151,y+.37,.89),(.151,y+.37,1.12),(.061,y+.37,1.12)],.021,('brass','iron','zinc')[j])

def shutter(y,w,j):
    a=Batch('Off track',(X+.03,y,1.22),((.021,-.032,0)[j],0,0))
    a.box((-.05,0,0),(.08,w,2.38),'coal')
    for i in range(32):
        a.box((0,0,1.133-.069*i),(.029,w-.033,.067),('zinc','aqua','oxide')[j],(0,.128,0))
    a.box((.038,0,1.114),(.225,w+.049,.212),'iron')
    a.box((.033,0,-1.046),(.051,w,.056),'oxide')
    a.line([(.042,-.159,-1.04),(.117,-.159,-1.04),(.117,.159,-1.04),(.042,.159,-1.04)],.015,('iron','zinc','brass')[j])
    a.finish()

def hatch(a,y,w,j):
    a.box((-.554,y,1.743),(.056,w,1.58),'dim' if j!=1 else 'packing glass')
    for k in range(5):
        a.box((-.508,y+w*(k-2)/5,1.718),(.04,.035,1.52),'iron')
    a.box((-.507,y,1.854),(.061,w,.042),'iron')
    for k in range(4): a.box((.026,y+(k-1.5)*w/4,.526),(.074,w/4-.007,.712),'sage')
    if j==1:
        b=Batch('Hinged storm flap',(X+.134,y-.319,2.373))
        for n in range(5):
            b.box((0,(n-2)*.18,-.416),(.042,.176,.83),'aqua' if n!=1 else 'rust')
        for z in (-.14,-.69): b.box((.034,0,z),(.04,.924,.074),'drift')
        a.rod((.134,y-.824,2.373),(.134,y+.188,2.373),.036,'iron')
        # Braces and centre latch are riveted to the moving flap.
        d=Batch('Hook and eye',b.pos)
        for side in (-1,1):
            d.box((.029,.337*side,-.285),(.017,.043,.511),'iron')
            d.rod((0,.337*side-.052,0),(0,.337*side+.052,0),.044,'oxide',12)
            for z in (-.116,-.39,-.526,-.68):
                d.rod((.036,.338*side,z),(.058,.338*side,z),.012,'brass',7)
        d.line([(.054,-.097,-.69),(.119,-.097,-.69),(.119,.097,-.69),(.054,.097,-.69)],.011,'iron',6)
        for k in range(5):
            d.rod((.049,(k-2)*.18,-.702),(.061,(k-2)*.18,-.702),.011,'iron')
        d.box((.011,0,-.825),(.076,.943,.023),'zinc')
        latch=d.finish()
        flap=b.finish(.002)
        latch.parent=flap
        latch.location=(0,0,0)
        movement(flap,1,-.843,.129,.4,.69)

def stalls():
    for j,(x,y,w,l,h,ang,count) in enumerate(STALLS):
        b=Batch('Slab '+str(j),(x,y,G),rad(ang))
        for i in (-1,1):
            for k in (-1,1):
                b.box((i*(w/2-.12),k*(l/2-.181),(h-.08)/2),(.096,.105,h-.08),'post')
            b.box((i*(w/2-.095),0,h-.137),(.068,l-.124,.128),('aqua','rust','drift','tar','ink')[j])
            b.box((0,i*(l/2-.151),h-.143),(w-.083,.071,.133),'pine')
        b.finish(.003)
        edge=Batch('Chipped worktop',(x,y,G),rad(ang))
        chipped_top(edge,w,l,h,j)
        edge.finish()
        apron_details(j,x,y,w,l,h,ang,count)

# Panels share an edge at the rail. The absolute keys store wind samples directly,
# including the narrow turned hem and repair cloth so the repairs never slide.
def gust(f,y=0):
    return sum(exp(-((f-g-.94*y)/7.4)**2) for g in base.GUSTS)

def canvas():
    mat('brick',(.245,.031,.031),.758,0,'canvas')
    mat('rose',(.389,.112,.091),.738,0,'canvas')
    mat('storm patch',(.374,.324,.242),.707,0,'canvas')
    mat('old sail',(.527,.421,.283),.72,0,'canvas')
    w=(CY1-CY0-.063)/PANELS
    rows=([0,.024,.037,.068]+[.10+.059*i for i in range(15)]+[.958,.976,1])
    n=40
    sewn=[(1,6,11,10,14),(0,24,33,14,18),(2,16,21,5,8),(4,29,36,11,17),
          (5,5,14,8,14),(7,8,18,11,15)]
    patches={i:(a,b,c,d) for i,a,b,c,d in sewn[:PATCHES]}
    b=Batch('South wind')
    param=[]
    loose={1:.103,5:.116}
    def grid(panel,xmin,xmax,ymin,ymax,patch=False):
        vs=[]; fs=[]; ms=[]
        stride=xmax-xmin+1
        for j in range(ymin,ymax+1):
            t=rows[j]
            for k in range(xmin,xmax+1):
                s=k/n
                y=CY0+.0315+w*(panel+s)-(.003 if k==n else 0)
                phi=panel*.8
                # Bent rail clips leave a deep pocket at two panel joins.
                gap=loose.get(panel,0)*max(0,1-4*s)**1.45+loose.get(panel+1,0)*max(0,4*s-3)**1.45
                tuck=.008*sin(13*y+2*t)+.011*sin(8*y-3*t)
                y+=t*tuck+gap*(.129 if s<.5 else -.127)
                y+=t**2*(.013 if s<.5 else -.012)*exp(-(min(1-s,s)/.131)**2)
                # A longer hem at the near corner, paired, uneven scallops.
                length=(.541,.492,.544,.55,.503,.532,.56,.537)[panel]
                sag=(.089,.054,.102,.074,.118,.037,.087,.066)[panel]
                fall=length+sag*sqrt(abs(sin(2*pi*s)))+.012*cos(16*y+phi)+.029*sin(5*s+3*panel)
                h=fall*t+gap*(1-.31*t)+.024*(1-t)*abs(sin(s*4*pi))**1.6
                crease=sin(21*y+2.6*t)+.39*sin(47*y-2*t)+.17*sin(88*y+3*t)
                seam=.005 if k==0 or k==n or j in (2,len(rows)-2) else 0
                x=CX1-.118+t*(.029*crease+.019*sin(8*y-2*t))+seam+(.003 if patch else 0)
                x+=.056*(1-t)**12
                x-=gap*(.16+.33*sin(2.6*t))
                x+=t*(.013*sin(33*y+4*t+panel)+.006*cos(77*y+2*t))
                x+=.009*t*t*sin(26*y+4*panel)*cos(4*t)
                x-=.027*exp(-(min(s,1-s)/.039)**2)*t*t
                z=3.051-h+.007*t*sin(43*y-3*t)+.012*t*sin(y*3.2)
                vs.append((x,y,z))
                param.append((x,y,z,t,panel))
                if j==ymax or k==xmax: continue
                idx=(j-ymin)*stride+k-xmin
                fs.append((idx,idx+stride,idx+stride+1,idx+1))
                dark=(k//10)%2==0
                m=('red','rose','brick','red','rose','brick','red','rose')[panel] if dark else ('bone','old sail','linen','flax')[panel%4]
                if (panel==3 and k<19) or (panel==6 and k>=21):
                    m='storm patch' if panel==3 else 'old sail'
                    if k in (18,21): m='khaki'
                if k in (0,39) or j in (0,1,len(rows)-2): m='hem' if dark else 'flax'
                if patch: m=('flax','khaki','hem','red')[panel%4]
                ms.append(m)
        b.add(vs,fs,ms,True)
        # Corded hem with one long turn and hand sewn repairs. Small stitch
        # segments are sampled on the same deforming cloth surface.
        def darning(k,j,horizontal,nsegs,mt):
            start=(j-ymin)*stride+k-xmin
            cross=stride if horizontal else 1
            along=1 if horizontal else stride
            pts=[]
            for t,r in [(0.,.11),(0.,.233),(1.,.233),(1.,.11)]:
                q=t*.68/nsegs+.06/nsegs+offset/nsegs
                p=V(vs[start]).lerp(V(vs[start+along]),q).lerp(
                    V(vs[start+cross]).lerp(V(vs[start+along+cross]),q),r)
                p.x+=.0024
                s=((1-q)*rows[j]+q*rows[j+1]) if not horizontal else ((1-r)*rows[j]+r*rows[j+1])
                pts.append(p)
                param.append((*p,s,panel))
            b.add(pts,[(0,1,2,3)],mt)
        if not patch:
            # Stray weft threads and small triangles of frayed facing carried
            # by the moving edge, most apparent against the dark lintels.
            gen=Random(SEED+1044+panel)
            for i in range(26):
                kk=gen.randrange(0,n)
                v0=V(vs[(stride*(ymax-ymin))+kk])
                v1=V(vs[(stride*(ymax-ymin))+kk+1])
                orig=v0.lerp(v1,gen.random()*.72)
                end=orig+V((gen.uniform(-.013,.012),gen.uniform(-.016,.012),-gen.uniform(.004,.036)))
                tips=[orig,orig+(v1-v0)*gen.uniform(.082,.273),end+V((0,.00062,.001)),end]
                b.add(tips,[(0,1,2,3)],'flax' if (kk//10)%2 else 'hem')
                param.extend([(*p,1,panel) for p in tips])
        if patch or panel<4:
            for k in range(xmin,xmax):
                offset=0
                for j in ((ymin,ymax-1) if patch else (ymax-2,)):
                    darning(k,j,True,1,'twine' if not patch else 'bone')
            for j in range(ymin+1,ymax-1):
                for offset in range(2):
                    for k in ((xmin,xmax-1) if patch else (1,)):
                        darning(k,j,False,2,'khaki' if patch else 'flax')
    for i in range(PANELS):
        grid(i,0,n,0,len(rows)-1)
        if i in patches: grid(i,*patches[i],True)
    ob=b.finish()
    ob.shape_key_add(name='BANK_Slack')
    keys=ob.data.shape_keys
    keys.name='BANK_Selvedge'
    keys.use_relative=False
    for f in range(-4,129,4):
        shape=ob.shape_key_add(name='BANK_Wind_%03d'%(f+4),from_mix=False)
        shape.interpolation='KEY_CATMULL_ROM'
        v=[]
        for x,y,z,t,i in param:
            g=gust(f,y)
            a=sin(5.5*y-3.2*t-.186*f+.45*sin(i*7))+.47*sin(15.7*y+4*t-.253*f+i*.74)
            flutter=sin(32*y-4.3*t-.36*f)
            d=(.057+.036*a+.017*flutter*t)*g+.037*a+.009*flutter*t
            d+=.017*sin(2.9*y-.156*f+5*t)
            # More constrained near the metalwork. The leading edge is fixed.
            dx=base.WIND[0]*d*t**1.51-.029*sin(t*pi)*(.55+g)
            dx=max(CX0+.031-x,-.123,min(CX1-.075-x,dx)) if t>.06 else 0
            dy=base.WIND[1]*t*(.024*g+.043*a)
            dz=t*t*(.029*g+.013*flutter+.017*a)+dx*dx*.93
            v.extend((x+dx,y+dy,z+dz))
        shape.data.foreach_set('co',v)
        keys.eval_time=shape.frame
        keys.keyframe_insert('eval_time',frame=f)
    for fc in keys.animation_data.action.fcurves:
        for key in fc.keyframe_points: key.interpolation='LINEAR'
    mod=ob.modifiers.new('BANK_Selvedge','SOLIDIFY')
    mod.thickness=.0014
    mod.use_rim_only=True
    return ob

def canopy():
    a=Batch('Galvanised standards')
    x=CX1-.041
    for idx,y in enumerate((CY0+.048,2.20,CY1-.048)):
        a.rod((x,y,G),(x,y,3.083),.026,'zinc',14)
        a.lathe((x,y,G),[(0,.072),(.019,.072),(.058,.043),(.296,.039)],'iron')
        for z in (.312,1.92,2.753,3.034):
            a.rod((x,y,z-.034),(x,y,z+.034),.031,'oxide',12)
            a.rod((x,y-.03,z),(x,y+.03,z),.012,'brass')
        for sign in (-1,1):
            direction=sign if idx==1 else (1 if idx==0 else -1)
            a.rod((x,y,2.43+sign*.19),(x,y+direction*(.645-.181*sign),3.045),.013,'iron')
    a.rod((x,CY0+.01,3.056),(x,CY1-.01,3.056),.028,'iron',12)
    for k in range(4):
        y=CY0+.15+(CY1-CY0-.3)*k/3
        a.rod((x,y,3.056),(CX0+.033,y,3.056),.017,'oxide')
        a.rod((CX0+.033,y,3.056),(CX0+.033,y,3.109),.026,'iron')
    for i in range(PANELS*4+1):
        y=CY0+.032+i*(CY1-CY0-.064)/(PANELS*4)
        if i in (4,20):
            a.line([(x-.002,y-.004,3.027),(x-.03,y,3.05),(x,y,3.092),(x+.038,y,3.068),(x+.033,y+.007,3.009),(x-.026,y+.029,2.908)],.0058,'twine')
            continue
        a.line([(x+.040*sin(tau*j/11)-.013,y,3.036+.057*cos(tau*j/11)) for j in range(12)],.006,'twine')
        a.rod((x-.037,y,3.007),(x+.01,y,3.007),.014,'brass')
    a.finish()
    for i in range(TIES):
        y=(CY0+.17,-.37,.878,2.278,4.602)[i]
        b=Batch('Loose lashing',(x-.019,y,3.053))
        drop=u(.182,.508)
        for s in (-1,1):
            b.line([(.013*sin(j*.66+i)*s,.013*j/12*s,-drop*j/12*(1+.127*s)) for j in range(13)],.005,'twine')
        movement(b.finish(),0,.114,.302,i*4.36,1.27)
    canvas()

def food_materials():
    for key,c,rough,mt in [
        ('pearl',(.573,.589,.498),.228,.22),('gill',(.411,.103,.077),.276,.08),
        ('flank',(.343,.378,.246),.21,.31),('scale',(.287,.349,.348),.179,.43),
        ('cod',(.125,.126,.076),.216,.23),('pollock',(.043,.102,.137),.199,.34),
        ('fin',(.215,.193,.128),.259,.21),('belly',(.665,.627,.534),.19,.33),
        ('slush',(.465,.557,.567),.332,.08),('rime',(.683,.773,.756),.35,.03),
        ('white',(.762,.816,.799),.273,.061),('shard',(.338,.465,.496),.17,.0),
        ('clear',(.536,.651,.679),.158,.0)]:
        mat(key,c,rough,mt,'wet' if key not in ('rime','white') else None)
        b=craft.principled(M[key])
        b.inputs['Coat Weight'].default_value=.43
        b.inputs['Coat Roughness'].default_value=.094
        if key in ('shard','clear','white','rime'):
            b.inputs['IOR'].default_value=1.31
            b.inputs['Transmission Weight'].default_value=.47 if key in ('shard','clear') else .21
    mat('iris',(.617,.432,.164),.143,.32)
    mat('pupil',(.013,.021,.019),.055,.06)

def prism(b,coords,z,h,m):
    n=len(coords)
    pts=[(x,y,v) for v in (z,z+h) for x,y in coords]
    fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    fs.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    b.add(pts,fs,m)

def oval(w,l,r,n=4):
    return [(x+cos(tau*(i+k/n)/4)*r,y+sin(tau*(i+k/n)/4)*r)
        for i,(x,y) in enumerate([(w/2-r,l/2-r),(-w/2+r,l/2-r),(-w/2+r,-l/2+r),(w/2-r,-l/2+r)]) for k in range(n+1)]

def tray(b,w,l,h,j):
    # Pressed enamel with a turned lip. Outer, roll, return, interior.
    m=pick(('glaze','glaze','glaze','jade','zinc','blue'))
    pts=[]; fs=[]; ms=[]
    for k,(d,z,r) in enumerate([(-.035,0,.041),(-.023,.006,.051),(-.005,h-.011,.061),
                               (.002,h-.006,.07),(.001,h,.067),(-.009,h-.002,.058),(-.032,.009,.038)]):
        vs=oval(w+2*d,l+2*d,r,6)
        n=len(vs)
        pts.extend((x,y,z) for x,y in vs)
        if not k: continue
        for i in range(n):
            p=(k-1)*n+i; q=(k-1)*n+(i+1)%n
            fs.append((p,q,q+n,p+n))
            ms.append(('blue' if j%4 else 'oxide') if k in (3,4) else m)
    fs.append(tuple(reversed(range(n))))
    ms.append(m)
    b.add(pts,fs,ms,[True]*(len(fs)-1)+[False])
    # Irregular islands of missing enamel at the rim, and iron exposed by stacking.
    for i in range(12):
        s=pick((-1,1))
        x=s*w/2
        y=u(-.396,.396)*l
        z=h-u(.003,.009)
        for g in range(R.randint(1,3)):
            b.box((x+s*.001,y+u(-.012,.012),z+u(-.003,.003)),(.003,u(.004,.022),u(.003,.008)),pick(('oxide','iron')),(u(-.35,.35),0,0))
    prism(b,oval(w-.052,l-.053,.06),.007,h-.021,'slush')
    for s in (-1,1):
        # Cast side ears
        b.line([(x,s*(l/2+v),h-.015) for x,v in [(-.087,-.011),(-.082,.017),(-.061,.027),(.061,.027),(.082,.017),(.087,-.011)]],.005,'steel',6)

def fish_skin():
    # An interpolated belly-to-back pigment field. Dark rosettes gather on top,
    # faint gold flanks or blue steel below, a glazed pink blush in the cheek.
    for key,back,middle in (('atlantic',(.121,.082,.038),(.377,.307,.177)),('blackback',(.022,.061,.074),(.201,.314,.325))):
        mat(key,middle,.23,.261)
        nt=M[key].node_tree
        p=craft.principled(M[key])
        link=nt.links.new
        att=nt.nodes.new('ShaderNodeAttribute')
        att.attribute_name='BANK_pigment'
        shade=att.outputs['Fac']
        op=lambda k,a,d:craft._math(nt,k,a,d)
        mask=lambda x,t,v:craft._math(nt,'MULTIPLY',op('SUBTRACT',x,t),v,True)
        noise=craft._noise(nt,31,4).outputs[0]
        small=craft._noise(nt,163,2).outputs[0]
        ripple=op('ADD',shade,op('MULTIPLY',op('SUBTRACT',noise,.5),.371))
        col=craft._mix_color(nt,mask(ripple,.17,3.23),(.657,.604,.515),middle)
        col=craft._mix_color(nt,mask(ripple,.52,4.11),col,back)
        markings=op('MULTIPLY',mask(noise,.564,9),mask(ripple,.224,3.2))
        col=craft._mix_color(nt,markings,col,(.059,.049,.024) if key=='atlantic' else (.012,.018,.022))
        col=craft._mix_color(nt,op('MULTIPLY',mask(small,.559,7),.28),col,(.61,.646,.63))
        # A broken ivory lateral line and a sparse second field of small
        # round pale spots among the brown rosettes, blue-green on coley.
        nodule=craft._noise(nt,83,2).outputs[0]
        spots=op('MULTIPLY',mask(nodule,.613,16),mask(shade,.45,4))
        col=craft._mix_color(nt,op('MULTIPLY',spots,.55),col,(.618,.524,.301) if key=='atlantic' else (.402,.588,.547))
        w=op('SUBTRACT',op('ADD',shade,op('MULTIPLY',small,.034)),.565)
        line=mask(op('MULTIPLY',w,w),.00049,-2050.)
        col=craft._mix_color(nt,op('MULTIPLY',line,.71),col,(.704,.63,.425))
        link(col,p.inputs['Base Color'])
        # Oily streaks on the dark back, dryer flanks. A few broken glints
        # of slime catch the practical when the bulb moves.
        smear=op('SUBTRACT',op('ADD',shade,op('MULTIPLY',noise,.119)),.948)
        oil=mask(op('MULTIPLY',smear,smear),.007,-169.)
        coat=op('ADD',.256,op('MULTIPLY',oil,.411))
        link(op('ADD',.132,op('MULTIPLY',small,.318)),p.inputs['Roughness'])
        link(coat,p.inputs['Coat Weight'])
        link(op('SUBTRACT',.146,op('MULTIPLY',oil,.079)),p.inputs['Coat Roughness'])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.351
        bump.inputs['Distance'].default_value=.00061
        link(small,bump.inputs['Height'])
        link(bump.outputs[0],p.inputs['Normal'])
        link(bump.outputs[0],p.inputs['Coat Normal'])
    mat('lip',(.487,.241,.158),.226,.07,'wet')
    mat('throat',(.123,.034,.018),.27,.02)
    mat('fin ray',(.136,.121,.082),.235,.12)
    mat('eye rim',(.058,.043,.032),.183,.21)
    mat('eye ring',(.572,.471,.277),.146,.31,'wet')
    mat('milk spot',(.61,.652,.71),.083,.05)

# Hand-set the near three trays, including a second layer and two
# protruding tails. x/y and height are relative to the tray rim in metres.
# Each group runs from the south end northward.
NEAR_LOTS=(
    ((-.03,-.318,.024, 1, 14,.466,-.27),
     ( .00,-.195,.04,  0, 12,.389, .33),
     ( .08,-.125,.058, 1,-13,.486,-.56),
     ( .03,-.019,.023, 1, 18,.561,-.16),
     ( .12, .039,.072, 0, 13,.574,-.38),
     (-.03, .186,.036, 0,-24,.409, .52),
     ( .04, .295,.048, 1,-11,.499,-.42)),
    (( .02,-.304,.034, 1, 13,.513,-.18),
     (-.05,-.184,.042, 0, 12,.406, .34),
     ( .065,-.074,.063, 1,-17,.486,-.48),
     (-.05, .054,.025, 0,-16,.519, .22),
     ( .065, .153,.064, 1,-17,.394,-.14),
     (-.076,.307,.026, 1, 15,.47, .381)),
    (( .064,-.289,.017, 0,-11,.434, .32),
     (-.03,-.219,.032, 1,-14,.451, .25),
     ( .047,-.118,.067,1,-14,.552,-.46),
     ( .116, .005,.084,0, 19,.592,.527),
     ( .03, .079,.027, 0, 17,.497, .14),
     (-.02, .188,.057, 1, 18,.482,-.49),
     ( .01, .307,.026, 1, 11,.398, .17)))

def fresh_fish(b,p,angle,size,var,front,roll=0,lean=0,far=False,over=False,fines=None):
    # Local X runs from nose (-.5) to tail (+.5), the fish is lying on its side.
    a=Euler((u(-.15,.152)+roll,u(-.054,.05)+lean,angle)).to_matrix()
    bend=u(-.18,.18); bow=u(-.052,.045)
    def pp(x,y,z):
        droop=max(x-.287,0)**2*(1.32 if over else .64)
        return V(p)+a@V((x,y+bend*x*x*1.7,z+bow*x*x-droop))*size
    deep=u(.796,1.14)
    rings=[(-.513,.024,.016),(-.495,.046,.026),(-.471,.06,.052),(-.432,.078,.066),
           (-.382,.096,.076),(-.329,.107,.086),(-.289,.114,.091),(-.256,.121,.096),
           (-.224,.124,.096),(-.173,.129,.099),(-.104,.132,.103),(-.039,.126,.097),
           (.018,.119,.09),(.11,.099,.078),(.17,.081,.067),(.275,.052,.041),(.35,.029,.024),(.38,.031,.016)]
    if not front: rings=rings[::2]+rings[-1:]
    n=(14 if far else 20) if front else 9
    v=[]; f=[]
    for i,(x,y,z) in enumerate(rings):
        for k in range(n):
            t=k*tau/n
            asym=.013*exp(-((x+.492)/.076)**2)
            c=cos(t)*y*deep*(.984+.045*sin(t))+asym
            b.pigment[len(b.v)+len(v)]=.422+.464*cos(t)+.089*sin(x*9+angle)+.094*sin(3.5*angle)
            v.append(pp(x,c,sin(t)*z))
            if not i: continue
            q=n*(i-1)+k; r=n*(i-1)+(k+1)%n
            f.append((q,r,r+n,q+n))
    f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    b.add(v,f,'atlantic' if var else 'blackback',True)
    def fin(points,m):
        b.add([pp(*q) for q in points],[tuple(range(len(points)))],m)
    if over:
        for j in range(16):
            q=(j-8)/8
            def web(t,v):
                return (.358+t*(.107+.06*abs(v)),v*(.024+.085*t),.012+.005*sin(7*v+t))
            fin([web(0,q),web(.66,q),web(1,q),web(1,q+.125),web(.66,q+.125),web(0,q+.125)],'fin' if j%5 else 'flank')
            b.line([pp(*web(k/4,q)) for k in range(5)],.00087,'fin ray',4)
    else:
        fin([(.354,-.023,.008),(.366,.025,.009),(.514,.101,.003),(.473,.004,.012),(.504,-.099,.006)],'fin')
    for x,y,wid in [(-.236,.11,.128),(-.082,.115,.169),(.126,.078,.115)]:
        fin([(x,y*deep*.89,0),(x+wid*.38,(y+.051)*deep,.018),(x+wid*1.13,y*deep*.81,.017),(x+wid*.88,y*deep*.71,0)],'cod' if var else 'pollock')
    fin([(-.253,-.048,.08),(-.178,-.022,.11),(-.041,-.086,.082),(-.177,-.081,.077)],'fin')
    fin([(.109,-.093*deep,0),(.214,-.112*deep,.01),(.278,-.041*deep,.006)],'fin')
    e=pp(-.405,.024*deep,.068)
    if not front:
        b.lathe(e,[(-.007*size,.029*size),(.006*size,.024*size)],'eye ring',7)
        b.lathe(e+V((-.0004,0,.005*size)),[(0,.016*size),(.007*size,.012*size)],'pupil',7)
        return
    # Raised orbit, translucent looking pearl band and domed cornea.
    eye=(a@Euler((-.331,-.257,0)).to_matrix()).to_euler()
    def orbit(profile,m,n=14):
        b.lathe(e,[(z*size,r*size*(1.133+.09*sin(61*size))) for z,r in profile],m,10 if far else n,eye)
    orbit([(-.014,.029),(.005,.028),(.011,.023)],'eye rim')
    orbit([(.009,.024),(.012,.021),(.013,.018)],'eye ring')
    orbit([(.012,.016),(.017,.014),(.019,.011),(.02,.004)],'pupil',12)
    b.lathe(e+Euler(eye).to_matrix()@V((.007,-.004,.019))*size,[(0,.00194),(.00081,.00102)],'milk spot',6)
    def curve(points,r,m,n=5):
        b.line([pp(*q) for q in points],r*size,m,n)
    # Sickle of the lower jaw, split lip, nostril and chin barbel.
    curve([(-.511,-.002,.011),(-.498,-.021,.024),(-.475,-.032,.038),(-.431,-.051,.052),(-.37,-.061,.061)],.0062,'throat')
    curve([(-.514,-.017,.003),(-.504,-.022,.022),(-.472,-.046,.038),(-.424,-.062,.046),(-.36,-.071,.05)],.0091,'lip')
    curve([(-.515,-.012,-.018),(-.521,-.014,.006),(-.511,-.009,.019),(-.476,-.023,.048),(-.431,-.038,.054)],.0058,'pearl')
    if var:
        curve([(-.49,-.037,0),(-.507,-.067,-.005),(-.531,-.094,-.011)],.0031,'belly')
    curve([(-.466,.023,.05),(-.457,.031,.055)],.0048,'eye rim')
    # Thin operculum toward shoulder, overlapping rays.
    mouth=[(-.313,.073*deep,.066),(-.279,.044*deep,.086),(-.262,.011,.097),
           (-.267,-.028,.092),(-.287,-.077*deep,.069),(-.314,-.101*deep,.035)]
    curve(mouth,.0075,'gill')
    if not far:
        curve([(x+.003,y,z+.003) for x,y,z in mouth[1:]],.0042,'throat')
        # Sickle-shaped gold cheek scales under the operculum.
        curve([(-.378,.024,.074),(-.341,.007,.086),(-.334,-.036,.082),(-.365,-.068,.057)],.0041,'eye ring',4)
    curve([(x-.006,y,z+.003) for x,y,z in mouth],.0044,'pearl')
    curve([(x,y*deep*.286,z*.967) for x,y,z in rings[7:]],.0031,'pearl',4)
    for k in range(7):
        t=k/6-.5
        curve([(.36,.04*t,.01),(.47+.076*abs(t),t*.174,.012)],.0018,'fin ray',4)
    for k in range(4):
        t=k/3
        curve([(-.228,-.03-.027*t,.095),(-.155,-.041-.026*t,.105),(-.054-.076*t,-.079,.081)],.0015,'fin ray',4)
    # The last shovel of ice leaves a few slivers stuck to each wet flank.
    # Sample actual ring vertices to keep them on the skin after rolling.
    if not far and fines is not None:
        frost=Random(round(size*1e6))
        for j in range(frost.randint(1,3)):
            i=frost.randrange(4,15)
            k=frost.randrange(2,9)
            p0=b.w(v[i*n+k])
            for g in range(frost.randint(2,6)):
                q=b.w(v[i*n+k+1]) if g%2 else b.w(v[(i+1)*n+k])
                fines.append(p0.lerp(q,frost.random())+V((0,0,.00141)))
    for k in range(7):
        i=R.randrange(7,14)
        x,y,z=rings[i]
        t=u(.6,1.94)
        point=pp(x,deep*y*cos(t),z*sin(t))
        b.lathe(point,[(-.0025,.002),(.001,.0023),(.002,.0015)],'clear',5)

def ice(points):
    # The twelve source pieces start on the trays themselves. Reset Children
    # cancels those transforms for the copies, leaving no off-set hidden mesh.
    variants=bpy.data.collections.new('BANK_Crystals')
    col.children.link(variants)
    for k,location in enumerate(points[:12]):
        b=Batch('Flake',location)
        n=R.randint(4,7)
        fs=[]; pts=[]
        for z,r in [(-.014,.012),(-.005,.022),(.011,.018),(.017,.01)]:
            t=u(-.19,.19)
            pts.extend((u(.8,1.13)*r*cos(tau*i/n+t),u(.75,1.14)*r*sin(tau*i/n+t),
                        (z+u(-.004,.004))*(.499 if k%3 else .963)+.007*cos(tau*i/n+t)) for i in range(n))
        for j in range(3):
            for i in range(n):
                p=j*n+i; q=j*n+(i+1)%n
                fs.extend([(p,q,q+n),(q+n,p+n,p)])
        fs.extend([tuple(reversed(range(n))),tuple(range(3*n,4*n))])
        b.add(pts,fs,('rime','shard','white','clear','white','rime')[k%6])
        ob=b.finish()
        col.objects.unlink(ob)
        variants.objects.link(ob)
    ice_scatter(points[12:],variants,(.423,.47,.342),(1.62,1.38,1.19),'Crushed ice')
def ice_scatter(points,variants,minimum,maximum,name):
    b=Batch(name)
    b.v=points
    ob=b.finish()
    ng=bpy.data.node_groups.new('BANK_Chip beds','GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    new,link=ng.nodes.new,ng.links.new
    gi,go=new('NodeGroupInput'),new('NodeGroupOutput')
    ins,info=new('GeometryNodeInstanceOnPoints'),new('GeometryNodeCollectionInfo')
    info.inputs['Collection'].default_value=variants
    info.inputs['Separate Children'].default_value=True
    info.inputs['Reset Children'].default_value=True
    ins.inputs['Pick Instance'].default_value=True
    for port,lo,hi,seed in [('Scale',minimum,maximum,71),
                             ('Rotation',(-1,-1,-pi),(1,1,pi),86)]:
        r=new('FunctionNodeRandomValue')
        r.data_type='FLOAT_VECTOR'
        r.inputs[0].default_value=lo
        r.inputs[1].default_value=hi
        r.inputs['Seed'].default_value=seed
        link(r.outputs[0],ins.inputs[port])
    link(gi.outputs[0],ins.inputs['Points'])
    link(info.outputs[0],ins.inputs['Instance'])
    link(ins.outputs[0],go.inputs[0])
    ob.modifiers.new('BANK_Scatter','NODES').node_group=ng

def tackle():
    points=[]
    fines=[]
    idx=0
    spill=[]
    for j,(x,y,w,l,h,ang,count) in enumerate(STALLS):
        top=Batch('Display',(x,y,h+G-.001),rad(ang))
        for i in range(count):
            L=min(.883,l/count-.133)
            W=min(.727,w*.606)
            p=top.w((w/2-W/2-u(.048,.092),l*(i+.5)/count-l/2,0))
            a=rad(ang+u(-5.1,5.1))
            b=Batch('Enamel fish box',p,a)
            H=u(.076,.113)
            if idx==1:
                # Trace runoff from the actual rim down the tapered wall.
                for cy in (.387,.352):
                    path=[]
                    for xx,z in ((W*.5-.003,H-.007),(W*.5-.009,H-.028),(W*.5-.017,.019),(W*.5-.021,.006)):
                        q=top.rot.transposed()@(p-top.pos)
                        dy=(cy-q.y-xx*sin(a-rad(ang)))/cos(a-rad(ang))
                        x0=q.x+xx*cos(a-rad(ang))-dy*sin(a-rad(ang))
                        path.append((x0+.002,cy,z-.001))
                    spill.append(path+[(x0+.021,cy,.0007),(.574,cy,.001)])
            tray(b,W,L,H,idx)
            b.finish()
            c=Batch('Day boats',p,a)
            n=FISH_PER_TRAY[idx]
            # Some pairs were tipped head-to-tail from a basket. Stagger the
            # shoulders on the ice and roll each fish onto its own belly plane.
            for k in range(n):
                s=k/(n-1)-.5
                size=u(.406,.532)
                angle=(pi if k in (0,1,3,n-1) or (idx%4==2 and k!=2) else 0)+u(-.347,.328)
                px=u(-.064,.062)
                py=s*(L-.187)+u(-.021,.021)
                pz=H+u(.018,.044)
                roll=lean=0.
                over=(idx,k) in ((1,4),(2,3))
                if idx<3:
                    px,py,height,rev,yaw,size,roll=NEAR_LOTS[idx][k]
                    angle=pi*rev+rad(yaw)
                    lean=.02 if over else .049*sin(3.37*k+idx)
                    pz=H+height
                elif idx<6:
                    angle=(pi if (k+idx*2)%5 in (0,1,3) else 0)+rad((13,-19,-21,24,16,11,-16)[k])
                    roll=.46*sin(k*1.8-idx)
                    if k in (1,4): pz+=.032
                    size*=1+.152*sin(k*1.72-idx)
                fresh_fish(c,(px,py,pz),angle,size,idx%3==1,j<2,roll,lean,j==1,over,fines)
            c.finish()
            for k in range(ICE_PER_TRAY+(NEAR_ICE_BONUS if not j else 0)):
                dx=u(-W/2+.036,W/2-.036)
                dy=u(-L/2+.029,L/2-.029)
                z=H+u(-.022,.009)
                if abs(dx)<.237 and abs(dy)<L/2-.078: z+=.017
                points.append(b.w((dx,dy,z)))
            if idx<len(FINE_ICE_PER_BOX):
                slush_and_rims(W,L,H,p,a,idx,fines)
                flake_drift(W,L,H,p,a,idx,fines)
            idx+=1
    ice(points)
    ice_scatter(fines,bpy.data.collections['BANK_Crystals'],(.15,.135,.121),(.585,.488,.536),'Ice fines')
    return spill

def flake_drift(w,l,h,location,angle,idx,fines):
    # Small broken flakes left in drifts against the inside of the rim.
    # Strips of bladder wrack from the packing weed poke out between them.
    b=Batch('Wrack',location,angle)
    rng=Random(SEED+370+idx)
    v=rng.uniform
    # The meniscus pools in two shallow hollows at each end.
    for side in (-1,1):
        x=w*.5-.072
        y=side*(l*.5-.071)
        b.lathe((x,y,h-.014),[(0,.051),(.009,.058),(.011,.052)],'liquor',16)
        b.line([(x+.052*cos(q*.22),y+.052*sin(q*.22),h-.0035+.0006*sin(q)) for q in range(0,29,2)],.0014,'water bead',4)
    for i in range(11 if idx<3 else 5):
        x=v(.185,.317)
        y=v(-l*.44,l*.44)
        for k in range(28):
            f=v(-1,1)
            g=v(-1,1)
            z=h+.018+(.014 if i%4 else .027)*max(0,1-f*f-.5*g*g)
            fines.append(b.w((min(w/2-.018,x+.042*f),max(-l/2+.021,min(l/2-.02,y+.071*g)),z+v(-.016,.008))))
    for i in range(3 if idx<3 else 1):
        origin=v(-l*.291,l*.291)
        dx=v(.254,.311)
        for j in range(2):
            pts=[]; fs=[]
            for k in range(15):
                t=k/14
                a=i*11+7*t+j*2
                x=dx+.032*sin(a)*t-.02*t
                y=origin+(.124 if j else -.077)*t
                z=h+.015+t*(.068-.047*t)+.019*sin(12*t+j)*t
                wid=(.002+.009*sin(t*pi)**.44)*(1+.22*sin(37*t+i))
                for s in (-1,0,1):
                    pts.append((x+s*wid*cos(1.7*a),y+s*.003*sin(a),z+s*wid*sin(1.7*a)+(.002 if s==0 else 0)))
                if k:
                    for r in (0,1):
                        q=k*3+r
                        fs.append((q-3,q-2,q+1,q))
            b.add(pts,fs,'wrack' if (i+j+idx)%3 else 'dulse',True)
            x,y,z=pts[28]
            b.lathe((x,y,z),[(-.006,.002),(0,.005),(.005,.003)],'olive',6)
    b.finish()

def stock_label(pos,a,number,large=False):
    # A paper receipt under string. Creases from one pin line.
    b=Batch('Tally',pos,a)
    width=.118 if large else .071
    length=u(.117,.175) if large else u(.067,.111)
    v=[]; f=[]; m=[]
    bend=u(-.01,.014)
    for j in range(10):
        t=j/9
        for k in range(5):
            s=k/4-.5
            v.append((s*width,-.004*t-.015*t*t+bend*s*t,-length*t+.013*t*t*s))
            if j and k:
                q=j*5+k
                f.append((q-6,q-1,q,q-5))
                m.append('red' if j==2 and number%2 else ('paper' if number%3 else 'linen'))
    ink_uv(b,12+number%8,[(k/4,j/9) for j in range(10) for k in range(5)])
    b.add(v,f,'stationery',True)
    b.rod((0,.008,-.006),(0,-.004,-.006),.005,'brass',7)
    ob=b.finish()
    mod=ob.modifiers.new('BANK_Ticket','SOLIDIFY')
    mod.thickness=.00057
    movement(ob,0,-.28,-u(.26,.48),number*2.215,u(.7,1.86))

def label(b,x,y,z,r,h,tint,a):
    n=8
    coords=[]
    torn=int(abs(z*127+x*817+y*82))%4==0 and h>.03
    for k in range(n+1):
        theta=a+(k/n-.5)*2.44
        for t in (0,.075,.87,1):
            rag=.022*(1+sin(7*k+y)) if t==1 else .011*sin(k*3+z)
            curl=(.009 if torn else .0012)*max(0,(k-5)/3)**2*t
            coords.append((x+(r+curl)*sin(theta),y-(r+curl)*cos(theta),z+h*(t+rag+.036*sin(theta))))
    faces=[]; ms=[]
    for k in range(n):
        for j in range(3):
            t=k*4+j
            if torn and k>5 and j==2: continue
            if torn and k==7 and j==1: faces.append((t,t+4,t+1))
            else: faces.append((t,t+4,t+5,t+1))
            ms.append(tint if j==1 else ('wine' if tint in ('paper','bone') else 'bone'))
    if h>.025:
        tile=(int(abs(x*4+y*96+z*38))%12)
        if h>.053: tile=(1,2,5,6,7,11)[tile%6]
        ink_uv(b,tile,[(i/n,t) for i in range(n+1) for t in (1,.925,.13,0)])
        b.add(coords,faces,'stationery',True)
    else: b.add(coords,faces,ms,True)

def container(b,p,k,a,near,variant=None):
    x,y,z=p
    n=16 if near else 8
    r=u(.031,.044)
    h=u(.194,.277)
    c=pick(('green','amber','jar','green'))
    cap=pick(('oxide','brass','zinc','wine','glaze','iron'))
    if k=='bottle':
        neck=r*u(.287,.459)
        t=u(.46,.69)
        t=min(t,.655)
        if near: b.lathe(p,[(.016,r+.0001),(.02,r+.0011),(.022,r+.0008),(.024,r)],c,n,caps=False)
        b.lathe(p,[(0,.91*r),(.009,r),(h*t,r),(h*t+.017,r*.94),(h*.792,neck),(h-.019,neck),
                   (h-.01,neck*1.22),(h,neck*1.23)],c,n)
        if R.random()<.81:
            b.lathe((x,y,z+h-.006),[(0,neck*1.31),(.011,neck*1.34),(.014,neck*1.20)],cap,n)
            if near and int(h*100)%3==1:
                b.lathe((x,y,z+h-.033),[(0,neck*1.078),(.006,neck*1.11)],'brass',n,caps=False)
                b.line([(x-.016,y,z+h-.032),(x-.029,y-.003,z+h-.006),(x-.02,y,z+h+.015),
                        (x+.017,y,z+h+.015),(x+.029,y,z+h-.006),(x+.016,y+.003,z+h-.032)],.00185,'steel',5)
            if near and int(h*100)%3==2:
                b.lathe((x,y,z+h+.007),[(0,neck*.83),(.019,neck*.904)],'pine',10)
        else: b.lathe((x,y,z+h),[(0,neck*.85),(.001,neck*.82)],'coal',n)
        band=h*t*.52
    elif k=='jar':
        r*=1.19; h=u(.111,.18)
        glaze=pick(('jar','amber','green'))
        if variant is not None:
            h*=(1.22,.875,1.38,.92,1.125,1.29)[variant]
            glaze=('jade','bile','amber','pot band','glaze','green')[variant]
            cap=('brass','wine','zinc','oxide','oxide','wine')[variant]
            b.lathe(p,[(0,r*.91),(.01,r),(.031,.979*r),(.037,r),(h-.058,r),(h-.035,r*.967),(h-.018,r*.87)],glaze,n)
            b.lathe((x,y,z+h-.046),[(0,r*.989),(.007,1.01*r),(.013,r*.991)],'brass' if variant%2 else 'iron',n,caps=False)
        else:
            b.lathe(p,[(0,r*.94),(.007,r),(h-.033,r),(h-.019,.911*r),(h-.013,r*.79)],glaze,n)
        b.lathe((x,y,z+h-.02),[(0,r*.953),(.016,r*.953),(.021,r*.872)],cap,n)
        if int(x*1000+y*100)%4==0: paper_lid(b,p,r,h,int(y*100))
        elif near:
            b.lathe((x,y,z+h-.036),[(0,r),(.005,r*1.014),(.01,r)],'iron',n,caps=False)
            b.lathe((x,y,z+h-.017),[(0,r*.973),(.004,r*.976)],'brass',n,caps=False)
        band=h*.46
    else:
        h=u(.057,.131)
        r=u(.037,.056)
        b.lathe(p,[(0,r),(.006,r),(.008,r*.965),(h-.005,r*.965),(h-.004,r),(h,r)],pick(('wine','blue','bile','zinc')),n)
        b.lathe((x,y,z+h-.009),[(0,r*1.041),(.011,r*1.041)],cap,n)
        band=h*.57
    if R.random()<.827:
        tint=pick(('paper','paper','bone','oilskin','khaki','flax','red','linen'))
        if variant is None: label(b,x,y,z+band*.386,r+.001,band,tint,a)
    if near and k=='bottle' and R.random()<.45:
        label(b,x,y,z+h-.039,neck*1.045,.017,'paper',a+.19)
    return h

def shelves():
    width=1.694
    for j,(x,y) in enumerate(SHELF_CENTRES):
        ang=rad((3,-6,7)[j])
        b=Batch('Stock rack',(x,y,G),ang)
        for s in (-1,1):
            for k in (-1,1):
                b.box((s*.124,k*width/2,1.002),(.054,.047,2.004),'post' if j==0 else 'ink')
                b.box((s*.124,k*width/2,.082),(.057,.052,.163),'iron')
            b.beam((-.127,s*width/2,.673),(-.127,-s*width/2,1.892),.032,'pine',.069)
        for i in range(SHELF_LEVELS):
            h=.935+.369*i
            b.box((0,0,h-.019),(.34,width,.038),'pine' if i%2 else 'drift')
            b.box((-.164,0,h+.055),(.024,width,.103),'aqua')
            b.box((.168,0,h+.003),(.021,width,.041),'rust' if j==2 else 'tar')
        b.finish(.0028)
        c=Batch('Pickles and stores',(x,y,G),ang)
        for i in range(SHELF_LEVELS):
            h=.934+.369*i
            for k in range(STOCK_PER):
                index=i*STOCK_PER+k
                kind=('bottle','bottle','jar','tin','jar','bottle','jar','tin')[(index+i+2*j)%8]
                a=u(.31,1.818) if index%3 else u(-2.91,-1.2)
                yp=(k-(STOCK_PER-1)*.5)*.129+u(-.012,.012)
                xp=u(-.062,.074)
                variant={2:0,6:1,10:2,19:3,21:4,34:5}.get(index) if j==0 else None
                container(c,(xp,yp,h),kind,a,j==0,variant)
            for k in range(3):
                yp=u(-.125,.125)+.514*(k-1)
                if (i+j+k)%3==0: stock_label(c.w((.182,yp,h+.012)),ang+pi/2,k+3*i+j)
                else:
                    tint=pick(('paper','khaki','linen'))
                    tag(c,yp,h-.006,12+(i*3+j*4+k)%8,u(-.117,.117),tint)
        c.finish()


def extra_stock():
    # A narrow second rank, jammed against the retaining strip. The slots
    # in front of the bottles are picked according to the existing feet.
    mat('ochre print',(.652,.338,.034),.352,.09,'tin')
    mat('stoneware',(.593,.557,.417),.25,.03,'wet')
    mat('blacking',(.034,.043,.094),.281,.28,'tin')
    mat('pot band',(.049,.176,.275),.241,.17,'tin')
    rng=Random(SEED+1314)
    v=rng.uniform
    def good(b,x,y,z,kind,index):
        t=v(-.43,.482)
        p=V((x,y,z))
        r=v(.032,.04)
        n=11
        colour=('wine','ochre print','pot band','stoneware','blacking','jade')[index%6]
        if kind in ('tin','stack'):
            dz=0
            for j in range(1 if kind=='tin' else 3):
                h=v(.037,.061)
                a=t+j*.63
                q=p+V((.004*sin(4*j),.008*sin(j*2),dz))
                b.lathe(q,[(0,r),(.004,r),(.005,r-.001),(h-.004,r-.002),(h,r)],colour if not j else ('zinc','stoneware','wine')[j],n)
                b.lathe(q+V((0,0,h-.005)),[(0,r+.001),(.006,r+.001)],'brass' if j!=1 else 'zinc',n,caps=False)
                if not j or j==2:
                    label(b,q.x,q.y,q.z+.006,r+.0014,h-.014,'paper',.735+a)
                dz+=h
        if kind=='jug':
            r=.043
            h=.127 if index%2 else .147
            b.lathe(p,[(0,.038),(.01,r),(.061,r),(h-.019,.033),(h,.039),(h+.003,.037),(h-.038,.028)],'stoneware',14)
            b.lathe(p,[(h-.01,.037),(h,.04),(h+.003,.037)],'pot band',14,caps=False)
            b.lathe(p,[(.026,.043),(.034,.043)],'pot band',14,caps=False)
            b.line([p+V((.011+a*.32,a,h*d)) for a,d in [(.034,.90),(.056,.88),(.066,.74),(.063,.57),(.052,.49),(.037,.43)]],.006,'stoneware',6)
            q=[p+V((a,b0,z0+h)) for a,b0,z0 in [(-.023,-.026,-.016),(-.018,-.035,.002),(.005,-.055,.008),(.021,-.033,.001),(.025,-.025,-.014)]]
            b.add(q,[(0,1,2),(0,2,4),(2,3,4)],'stoneware',True)
            b.line(q[1:4],.002,'pot band',5)
        if kind=='packet':
            h=v(.132,.237)
            a=rotation(.243+t)
            tilt=v(-.29,.27)
            rings=[(0,.035,.05),(.023,.044,.049),(.73*h,.033,.047),(.9*h,.007,.051),(h,.004,.048)]
            points=[]
            for zz,w,d in rings:
                for xx,yy in ((-w,-d),(.17*w,-.86*d),(w,-d),(w,d),(.08*w,.71*d),(-w,d)):
                    points.append(p+a@V((xx+v(-.004,.004),yy+tilt*zz,zz+v(-.002,.002))))
            f=[(j*6+k,j*6+(k+1)%6,j*6+(k+1)%6+6,j*6+k+6) for j in range(4) for k in range(6)]
            b.add(points,f,['flax' if index%3 else 'paper']*18+['khaki']*6)
            b.beam(points[-4],points[-3],.014,'ash',.008)
            b.line([points[k]+V((.001,.001,0)) for k in (6,7,8,9,10,11,6)],.0017,'twine',4)
            # Crinkled label pasted around the gusset
            ink_uv(b,(index*3+2+int(8*z))%12,[(0,1),(1,1),(1,0),(0,0)])
            b.add([V(points[k])+a@V((.003,0,0)) for k in (8,9,15,14)],[(0,1,2,3)],'stationery')
        if kind=='spool':
            h=v(.081,.12)
            b.lathe(p,[(0,.04),(.007,.04),(.009,.029),(h-.007,.028),(h-.006,.038),(h,.038),(h,.013),(h-.024,.013)],'pine',10)
            for j in range(6):
                b.lathe(p+V((0,0,.013+(h-.019)*j/6)),[(-.007,.032),(.001,.035),(.008,.031)],'flax' if j%3 else 'twine',9,caps=False)
            b.line([p+V((.031,-.008,.063)),p+V((.03,-.026,.016)),p+V((.061,-.02,.026)),p+V((.078,.005,.021)),p+V((.082,.021,-.057))],.0019,'twine',4)
        if kind=='ledgers':
            for j in range(3):
                q=p+V((-.003*j,.011*j,.024*j))
                aa=t*.36+j*.079
                b.box(q+V((0,0,.012)),(.077,.192,.021),'flax',aa)
                for zz in (.002,.022):
                    b.box(q+V((0,0,zz)),(.083,.201,.004),('rust','sage','ink')[j],aa)
                b.box(q+rotation(aa)@V((.041,0,.012)),(.006,.201,.022),('rust','sage','ink')[j],aa)
                for yy in (-.075,.075):
                    b.box(q+rotation(aa)@V((.044,yy,.012)),(.002,.005,.021),'brass',aa)
        if kind=='fallen':
            a=Euler((pi/2,0,t*.41)).to_matrix()
            q=p+V((0,.047,.036))
            b.lathe(q,[(0,.034),(.006,.036),(.085,.036),(.092,.037)],colour,13,a.to_euler())
            for dy in (.0,.084):
                b.lathe(q+a@V((0,0,dy)),[(0,.037),(.009,.037)],'zinc',13,a.to_euler())
            b.lathe(q+a@V((0,0,.092)),[(0,.026),(.002,.026)],'brass',10,a.to_euler())
        if kind=='flask':
            h=v(.133,.198)
            b.lathe(p,[(0,.033),(.009,.036),(h-.037,.036),(h-.03,.021),(h,.014)],'ochre print' if index%2 else 'amber',11)
            b.lathe(p+V((0,0,h-.011)),[(0,.016),(.021,.017)],'blue' if index%2 else 'ash',9)
            b.lathe(p+V((0,0,.026)),[(0,.0365),(.018,.0365)],'cream',11,caps=False)
        if kind=='tea':
            b.lathe(p,[(0,r-.005),(.016,r),(.074,r+.004),(.078,r+.006),(.08,r+.002),(.068,r)],'stoneware',13)
            b.lathe(p,[(.072,r+.005),(.078,r+.006),(.08,r+.002)],colour,13,caps=False)
            b.lathe(p,[(.065,r),(.067,r)],'amber',12)
            b.line([p+V((.018,s,.039+d)) for s,d in ((.031,.027),(.049,.029),(.058,.022),(.056,-.006),(.036,-.021))],.0042,'stoneware',6)
            b.rod(p+V((0,0,.067)),p+V((-.045,.037,.148)),.0037,'zinc',6)
    b=Batch('Pantry',(*SHELF_CENTRES[0],G),rad(3))
    for i,row in enumerate((
        ((-.717,'tin'),(-.59,'flask'),(-.473,'fallen'),(-.179,'stack'),(-.053,'tin'),(.064,'packet'),(.334,'jug'),(.545,'ledgers'),(.708,'tea')),
        ((-.712,'spool'),(-.577,'stack'),(-.446,'packet'),(-.306,'flask'),(-.188,'fallen'),(.199,'jug'),(.329,'tin'),(.573,'stack'),(.721,'spool')),
        ((-.721,'flask'),(-.578,'fallen'),(-.449,'jug'),(-.311,'packet'),(-.19,'stack'),(-.063,'tea'),(.062,'spool'),(.183,'tin'),(.715,'packet')))):
        for k,(y0,kind) in enumerate(row):
            good(b,.11+v(-.006,.003),y0,.934+i*.369,kind,k+i*11)
    # Extra stock on the rear side, including two leaning flour packets.
    for i,row in enumerate((
        ((-.313,'packet'),(.161,'stack')),
        ((-.069,'packet'),(.064,'flask'),(.448,'packet'),(.707,'fallen')),
        ((.322,'packet'),(.45,'stack'),(.593,'flask')))):
        for k,(y0,kind) in enumerate(row):
            good(b,-.095,y0,.934+i*.369,kind,k+3*i)
    b.finish()


def signs():
    a=Batch('Scribed shop boards')
    for j,y in enumerate((-4.785,-2.08,1.42,4.54,7.526,10.58,13.55,16.66,20.878)):
        width=(3.667 if j==3 else 1.61 if j in (0,5,6) else 1.216)
        h=u(.25,.316)
        x=X+.104
        m=pick(('ink','aqua','rust','pine'))
        z=2.744+u(-.024,.04)
        a.box((x,y,z),(.06,width,h),m)
        for s in (-1,1):
            a.box((x+.03,y,z+s*(h/2-.021)),(.008,width-.047,.009),'ash')
            for k in (-1,1):
                a.rod((x+.028,y+s*(width/2-.041),z+k*(h/2-.047)),(x+.041,y+s*(width/2-.041),z+k*(h/2-.047)),.01,'zinc')
        a.text(SIGNS[j],(x+.032,y,z),.173 if j==3 else min(.174,width*1.33/len(SIGNS[j])),'letters' if m!='pine' else 'ink',pi/2)
    for i,(y,z) in enumerate(((3.61,.667),(6.988,1.53))):
        x=X+(.067 if not i else .044)
        a.box((x,y,z),(.005,.291,.439),'flax' if i else 'khaki',(.083,0,0))
        for j in range(9):
            a.box((x+.003,y,z-.174+j*.026),(.002,u(.101,.232),.006),'ink')
        a.text(('AUCTION','NOTICE')[i],(x+.005,y,z+.123),.049,'rust',pi/2)
    a.finish()

def utilities():
    a=Batch('Downpipes and cable',(X,0,G))
    for i,y in enumerate(DRAINS):
        r=u(.041,.06)
        a.line([(.36,y,.087),(.241,y,.087),(.203,y,.128),(.203,y,2.626),(.308,y,2.846),(.308,y,2.991)],r,'iron' if i%2 else 'zinc',10)
        for z in (.255,1.79,2.428):
            a.rod((.203,y,z),(.203,y,z+.064),r+.009,'oxide')
            a.box((.116,y,z+.026),(.151,.063,.044),'iron')
        a.rod((.357,y,.087),(.363,y,.087),r*.89,'coal')
        # Rust bloom below the water outlet.
        for k in range(9):
            length=u(.154,.653)
            a.box((.031,y+u(-.075,.075),length/2),(.006,u(.009,.045),length),'scum')
    for h in (2.461,2.513): a.rod((.207,Y0+.239,h),(.207,Y1-.223,h),.013,'iron')
    for i in range(CLIPS):
        y=Y0+.25+(Y1-Y0-.505)*i/(CLIPS-1)
        a.box((.213,y,2.487),(.045,.023,.087),'zinc' if i%4 else 'oxide')
    for i in range(NAILS):
        y=Y0+.18+(Y1-Y0-.36)*i/(NAILS-1)+u(-.028,.028)
        z=2.49+u(-.014,.014)
        a.rod((.089,y,z),(.105,y,z),.009,pick(('iron','zinc','oxide')),6)
    a.finish()

def blade(b,style,h,ang):
    # Bolster, asymmetrical antler or wood scales, brass ferrules and rivets.
    wood=('post','ochre','iron','tar','ash','sage')[style%6]
    b.lathe((0,0,-.176),[(0,.022),(.012,.025),(.031,.022),(.068,.016),(.12,.019),
                                  (.152,.022),(.168,.023),(.177,.017)],wood,10)
    for z in (-.18,-.022):
        b.lathe((0,0,z),[(0,.023),(.004,.025),(.012,.024),(.016,.021)],'brass',10)
    for z in (-.122,-.047):
        b.rod((0,-.021,z),(0,.021,z),.0033,'brass',7)
    # The eye on the pommel seats over the curved hook.
    b.line([(.016*cos(tau*k/12),0,.01+.019*sin(tau*k/12)) for k in range(13)],.004,'iron')
    if style==0:
        b.lathe((0,0,-.186-h),[(0,.003),(.026,.007),(h,.010)],'steel',9)
        b.box((0,0,-.185),(.113,.028,.014),'iron')
        return
    if style==1:
        b.rod((0,0,-.172),(0,0,-.303),.008,'steel')
        b.line([(-.042,0,-.29),(-.042,0,-.306),(0,0,-.314),(.041,0,-.306),(.041,0,-.29)],.007,'iron')
        for t in (-.039,-.018,.018,.039):
            b.lathe((t,0,-.398),[(0,.001),(.041,.004),(.099,.0045)],'steel',6)
        return
    contours={2:[(-.021,0),(.009,0),(.014,.17),(.038,.215),(.034,.676),(.015,.881),(-.023,1),(-.028,.673)],
              3:[(-.025,0),(.013,0),(.025,.154),(.093,.197),(.081,.99),(-.024,1),(-.029,.945)],
              4:[(-.018,0),(.019,0),(.023,.499),(.002,.872),(-.026,1),(-.017,.521)],
              5:[(-.021,0),(.013,0),(.012,.16),(.047,.187),(.055,.624),(.029,.941),(-.003,1),(-.014,.619)]}
    outline=contours[style]
    vs=[(x,y,-.176-t*h) for y in (-.003,.003) for x,t in outline]
    n=len(outline)
    fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    fs.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    b.add(vs,fs,['zinc','zinc']+['steel']*n)
    # Polished grind bevel and punch hole in the chopper.
    for i in range(2,n-2):
        x,_,z=vs[i]
        a,_,q=vs[i+1]
        b.add([(x,-.0034,z),(a,-.0034,q),(a-.005,-.0035,q+.002),(x-.005,-.0035,z)],[(0,1,2,3)],'steel')
    if style==3:
        b.rod((-.009,-.004,-.176-h*.917),(-.009,-.006,-.176-h*.917),.008,'iron')
    b.box((-.01,-.0035,-.176-h*.187),(.008,.001,.011),'iron')

def hanging_tools():
    for k,(x,y,n) in enumerate(((-3.385,-.154,5),(-4.832,4.079,7),(-5.035,13.596,TOOLS-12))):
        b=Batch('Steel and cleavers',(x,y,G))
        length=.178*n
        b.rod((0,-length*.5,1.961),(0,length*.5,1.961),.019,'iron',12)
        for s in (-1,1):
            b.rod((0,s*length*.48,0),(0,s*length*.48,1.96),.023,'zinc',10)
            b.rod((0,s*length*.48,0),(0,s*length*.48,.091),.047,'iron')
            b.rod((0,s*length*.48,1.927),(0,s*length*.48,1.981),.032,'oxide')
            b.rod((0,s*length*.48,1.954),(.039,s*length*.48,1.954),.009,'zinc')
        for i in range(n):
            t=.178*(i-(n-1)/2)+u(-.022,.022)
            z=u(1.755,1.86)
            b.line([(-.023,t,1.944),(-.024,t,1.973),(-.011,t,1.984),(.011,t,1.984),
                    (.023,t,1.968),(.023,t,z+.055),(.038,t,z+.031),(.055,t,z+.024),(.077,t,z+.04),(.079,t,z+.064)],.005,'steel',7)
            ang=u(.611,1.764)
            d=Batch('Steelware',b.w((.057,t,z)),ang)
            typ=((0,2,1,3,4) if k==0 else (5,3,0,4,1,3,2))[i]
            blade(d,typ,u(.198,.343),ang)
            ob=d.finish()
            if not k:
                movement(ob,2,ang,.158,u(0,tau),.63)
                movement(ob,1,0,.037,u(0,tau),.92)
        b.finish()

def weights(b,p,h,r,shade):
    # Imperial cast weights, a recessed brass stamp and loop grip.
    x,y,z=p
    b.lathe(p,[(0,r*.97),(.004,r),(.011,r),(h-.009,r*.87),(h-.003,.91*r),(h,.78*r)],shade,14)
    b.lathe((x,y,z+h-.001),[(0,r*.68),(.003,r*.65)],'brass',14)
    b.line([(x+r*.53*cos(i*pi/8),y,z+h+.49*r*sin(i*pi/8)) for i in range(9)],.004,'iron')

def scales():
    # Two iron Roberval balances. One scoop removed on the second machine.
    for j in SCALES:
        x,y,w,l,h,ang,c=STALLS[j]
        loc=Batch('',(x,y,h+G-.001),rad(ang))
        p=loc.w((-w/2+.19,.441 if j==0 else -.754,0))
        a=rad(ang+89)
        b=Batch('Beam balance',p,a)
        shade='wine' if j else 'jade'
        for s in (-1,1):
            for k in (-1,1):
                b.lathe((s*.232,k*.103,0),[(0,.026),(.009,.026),(.033,.019)],'iron',10)
        prism(b,oval(.634,.282,.071),.025,.035,'iron')
        prism(b,oval(.612,.264,.074),.058,.041,shade)
        prism(b,oval(.593,.245,.066),.093,.011,'brass')
        for k in (-1,1):
            b.box((0,.101*k,.179),(.082,.026,.178),shade)
            b.rod((0,.107*k,.237),(0,.134*k,.237),.034,'brass',16)
            b.rod((0,.129*k,.237),(0,.141*k,.237),.018,'iron',8)
            b.rod((0,.138*k,.237),(0,.144*k,.237),.009,'steel',6)
            b.box((0,.073*k,.166),(.44,.016,.023),'iron')
            b.box((0,.074*k,.236),(.458,.026,.045),shade,(0,.037,0))
            b.line([(-.19,.078*k,.196),(-.114,.078*k,.175),(0,.078*k,.198),(.121,.078*k,.173),(.201,.078*k,.191)],.009,'brass')
        for s in (-1,1):
            head=.302-s*.009
            b.lathe((s*.215,0,.131),[(0,.018),(.012,.02),(.028,.014),(.134,.014),(head-.131,.047)],'iron',16)
            for z in (.166,.235-s*.008):
                b.rod((s*.215,-.098,z),(s*.215,.098,z),.012,'brass')
            if s==1 or j:
                b.lathe((s*.215,0,head),[(0,.083),(.009,.121),(.015,.123),(.018,.121),(.019,.109)],'iron',32)
                weights(b,(s*.215-.024,.018,head+.019),.084,.056,'iron')
                weights(b,(s*.215+.059,-.033,head+.019),.058,.037,'iron')
            else:
                b.lathe((s*.215,0,head),[(0,.066),(.008,.089),(.031,.123),(.078,.167),(.085,.17),
                                         (.089,.167),(.089,.161),(.079,.16),(.033,.12),(.009,.074)],'brass',40)
            b.rod((s*.16,-.139,.049),(s*.16,-.147,.049),.009,'brass')
        b.box((0,-.138,.073),(.163,.006,.047),'brass')
        b.text('28 LB',(0,-.1418,.074),.031,'ink')
        b.box((0,-.077,.338),(.013,.014,.213),'brass',(0,.049,0))
        b.box((0,-.067,.423),(.107,.016,.038),'glaze')
        for i in range(9):
            b.box(((i-4)*.01,-.078,.429),(.003,.001,.026 if i==4 else .015),'ink')
        if j==0:
            # The two pivot jaws, split pins and a turned threaded trim stop.
            for s in (-1,1):
                b.rod((s*.213,-.085,.235-s*.008),(s*.213,-.104,.235-s*.008),.018,'iron',10)
                b.rod((s*.213,-.104,.235-s*.008),(s*.213,-.111,.235-s*.008),.012,'brass',6)
                b.box((s*.213,-.111,.235-s*.008),(.016,.002,.002),'tar',(0,.35,0))
                b.line([(s*.243,-.103,.107),(s*.254,-.103,.15),(s*.237,-.103,.207)],.0042,'brass',6)
                for t in (-1,1):
                    b.lathe((s*.236,t*.095,.102),[(0,.013),(.008,.013),(.011,.008)],'steel',6)
                    b.box((s*.236,t*.095,.113),(.013,.002,.001),'iron',.37)
                for k in range(6):
                    q=s*(.084+k*.019)
                    b.box((q,-.0875,.239-q*.037),(.0028,.002,.008+.004*(k%2)),'brass')
                b.box((s*.077,-.116,.101),(.034,.041,.017),'iron')
            b.rod((-.27,-.011,.25),(-.337,-.011,.25),.006,'zinc',8)
            for k in range(7):
                b.rod((-.289-.004*k,-.011,.25),(-.291-.004*k,-.011,.25),.008,'brass',8)
            b.rod((-.31,-.011,.25),(-.327,-.011,.25),.025,'brass',16)
            for k in range(16):
                y0=.025*cos(tau*k/16)-.011
                z0=.025*sin(tau*k/16)+.25
                b.rod((-.31,y0,z0),(-.327,y0,z0),.0018,'oxide',4)
            b.line([(-.215+.163*cos(tau*k/50),.163*sin(tau*k/50),.399) for k in range(51)],.0038,'steel',6)
            b.line([(-.215+.16*cos(tau*k/50),.16*sin(tau*k/50),.383) for k in range(51)],.0025,'oxide',5)
            # Seat the threaded stop on a cast foot with an adjustment screw.
            b.box((-.246,-.011,.25),(.071,.042,.023),'iron')
            b.box((.006,-.141,.204),(.014,.009,.037),'oxide')
            b.rod((.006,-.143,.198),(.006,-.154,.198),.012,'zinc',8)
        b.finish()
        d=Batch('Standard weights',loc.w((-w/2+.168,-.08 if not j else .103,0)),a+.19)
        for i in range(3):
            weights(d,((i-1)*.079,u(-.039,.029),0),.073-.011*i,.041-.006*i,'brass' if i else 'iron')
        d.finish()

def crate(x,y,z,w,l,h,a,n,broken,visible):
    b=Batch('Herring box',(x,y,z),a)
    m=pick(('pine','pine','drift','ash','aqua','tar'))
    # Cleats, chamfered hand holes, separate slats and straps.
    raw=pick(('drift','ash','pine'))
    ink=pick(('rust','ink','aqua'))
    for i in range(4):
        b.box(((i-1.5)*(w-.031)/4,0,.011),((w-.031)/4-.004,l-.024,.022),raw)
    for s in (-1,1):
        for k in (-1,1):
            hh=h if not broken or s<0 or k>0 else h-.062
            b.box((s*(w/2-.046),k*(l/2-.039),hh/2),(.048,.046,hh),raw)
        for i in range(3):
            lev=(i+.5)*h/3
            b.box((s*(w/2-.01),0,lev),(.021,l-.028,h/3-.013),m if i!=1 or n%5 else 'ash',(0,u(-.019,.019),0))
            if broken and s<0 and i==2:
                b.box((-.076,s*l/2,lev),(w-.16,.018,h/3-.011),raw,(0,.086,0))
                for k in range(6):
                    b.beam((w/2-.178,-l/2,lev-.025+.01*k),(w/2-u(.06,.14),-l/2,lev-.033+.009*k),.009,'ash')
            else:
                b.box((0,s*(l/2-.009),lev),(w,.018,h/3-.012),ink if i==2 and n%3==0 else m)
        b.box((s*(w/2-.031),0,h-.019),(.029,l-.031,.034),raw)
        if visible:
            for k in (-1,1):
                b.box((s*(w/2+.002),k*(l/2-.043),h/2),(.004,.028,h-.004),pick(('zinc','oxide','iron')))
                for i in range(3):
                    b.rod((s*w/2,k*(l/2-.043),(i+.5)*h/3),(s*(w/2+.008),k*(l/2-.043),(i+.5)*h/3),.005,'iron',5)
    if visible:
        for s in (-1,1):
            b.box((0,s*(l/2+.008),h-.048),(.197,.019,.024),raw)
            b.box((0,s*(l/2+.001),h-.067),(.174,.002,.014),'tar')
        b.text(pick(('K 17','P. 54','ICE','NORTH','D 09')), (0,-l/2-.0015,.5*h),.053,'ink' if m not in ('tar','aqua') else 'chalk',scale=.91)
        if n%2==1:
            b.text('N   '+str(302+n),(w/2+.0016,0,h*.5),.049,ink if m not in ('tar','aqua') else 'chalk',pi/2)
        if n%3==1: stock_label(b.w((w/2+.006,-.094,h*.841)),a+pi/2,n)
    b.finish()

def crates():
    n=0
    for stack,(x,y,count) in enumerate(STACKS):
        z=G
        w,l=u(.55,.627),u(.373,.49)
        a=rad(u(-19,19))
        for i in range(count):
            h=u(.232,.327)
            xx=x+u(-.032,.035)
            yy=y+u(-.04,.04)
            aa=a+rad(u(-7,8))
            crate(xx,yy,z,w,l,h,aa,n,n in (3,7,9,13,21,30),stack<7)
            z+=h-.002
            n+=1

def pail(p,r,h,a,m,index,large=False,fallen=False):
    b=Batch('Refuse' if large else 'Galvanised pail',p,(0,pi/2 if fallen else 0,a))
    n=18 if large else 20
    bot=r*(.857 if large else .74)
    b.lathe((0,0,0),[(0,bot),(.013,bot*1.008),(.019,bot*.98),(h-.024,r*.979),
                       (h-.011,r),(h,r),(h+.003,r-.008),(h-.014,r-.013),(.021,bot-.008)],m,n)
    for frac in (.16,.798):
        radius=bot*(1-frac)+r*frac
        b.lathe((0,0,h*frac),[(-.008,radius-.008),(-.006,radius+.003),(.006,radius+.003),(.008,radius-.008)],'zinc' if not large else m,n,caps=False)
    if large:
        for j in range(16):
            t=tau*j/16
            b.rod((.89*r*cos(t),.89*r*sin(t),h*.171),(.96*r*cos(t),.96*r*sin(t),h*.776),.011,m,6)
        for s in (-1,1):
            b.line([(s*.951*r,-.067,h*.831),(s*1.06*r,-.067,h*.798),(s*1.06*r,.067,h*.798),(s*.951*r,.067,h*.831)],.009,'iron')
        if index in (1,3):
            b.lathe((0,0,h),[(0,r+.012),(.027,r+.012),(.047,r*.86),(.053,r*.49)],'zinc',24)
            b.line([(-.08,0,h+.044),(-.08,0,h+.116),(.08,0,h+.116),(.08,0,h+.044)],.012,'iron')
    else:
        for s in (-1,1):
            b.rod((s*r*.927,0,h*.817),(s*(r+.017),0,h*.817),.016,'iron')
        beta=u(.42,1.42)
        pts=[((r+.011)*cos(i*pi/18),-sin(beta)*r*sin(i*pi/18),h*.817+cos(beta)*r*sin(i*pi/18)) for i in range(19)]
        b.line(pts,.005,'zinc',6)
        b.line(pts[7:12],.013,'post',8)
        if index%3==0:
            b.lathe((0,0,.6*h),[(0,.871*r),(.007,.877*r)],'pane',18)
    if fallen: b.pos.z+=G-min(b.w(v).z for v in b.v)
    if not large and index<4:
        for s in (-1,1):
            b.box((s*r*.964,0,h*.803),(.005,.042,.069),'oxide' if index==0 else 'zinc')
            for p0 in (-.023,.023):
                b.rod((s*r*.959,0,h*.805+p0),(s*r*.996,0,h*.805+p0),.006,'zinc',7)
        # Scraped zinc at the bottom where nested pails rub through.
        scratches=Random(SEED+219+index)
        for i in range(16):
            t=scratches.uniform(-pi,pi)
            z=scratches.uniform(.023,.073)
            d=scratches.uniform(.037,.136)
            b.line([((bot*.976+(r-bot)*z/h)*cos(t+k*d),(bot*.976+(r-bot)*z/h)*sin(t+k*d),z+.0011*k) for k in range(4)],
                   .00156,'zinc' if i%3 else 'oxide',4)
    b.finish()

def basket(p,r,h,a,index,fallen=False):
    b=Batch('Rush creel',p,(0,pi/2 if fallen else 0,a))
    b.lathe((0,0,0),[(0,r*.68),(.015,r*.7)],'khaki',22)
    for j in range(26):
        t=tau*j/26
        b.rod((r*.66*cos(t),r*.66*sin(t),.006),(r*cos(t+.12),r*sin(t+.12),h),.007,'twine',5)
    for j in range(10):
        t=(j+.5)/10
        z=h*t
        rr=r*(.66+.34*t)
        m=pick(('flax','twine','khaki','pine'))
        b.lathe((0,0,z),[(-.041*h,rr-.005),(.041*h,rr+.005)],m,26,caps=False)
    b.line([((r+.001)*cos(tau*j/28),(r+.001)*sin(tau*j/28),h) for j in range(29)],.012,'twine',7)
    for s in (-1,1):
        b.line([(s*r,.095*cos(j*pi/10),h-.016+.081*sin(j*pi/10)) for j in range(11)],.011,'twine')
    if fallen: b.pos.z+=G-min(b.w(v).z for v in b.v)
    b.finish()

def tubs():
    bins=[(-4.01,.47,.289,0),(-4.683,3.15,.321,0),(-2.43,4.42,.268,1),(-4.88,9.26,.302,0),(-3.82,16.07,.288,1)]
    for i,(x,y,r,fall) in enumerate(bins[:BIN_N]):
        pail((x,y,G+(r if fall else 0)),r,.716,-1.5 if fall else u(-.7,.85),('jade','zinc','zinc','iron','oxide')[i],i,True,fall)
    for i,(x,y) in enumerate(((-2.26,-.24),(-2.69,.485),(-2.19,1.362),(-3.81,1.94),(-4.02,5.69),
                              (-2.062,4.961),(-2.68,8.49),(-3.43,9.94),(-4.19,14.88))[:PAIL_N]):
        pail((x,y,G),u(.137,.165),u(.25,.326),u(-1,1),('zinc','blue','jade','iron','wine','zinc','zinc','blue','glaze')[i],i)
    for i in range(BASKET_N):
        if i<3: p=(-2.905,.124,G+i*.106)
        elif i<6: p=(-2.506,5.014,G+(i-3)*.121)
        else: p=(-3.824,6.24,G+.244)
        basket(p,.221 if i<3 else .235,.291,u(-1,1),i,i==6)

def wire_cages():
    for j,(x,y,z) in enumerate(((-3.69,-1.68,.001),(-4.15,8.71,.001),(-3.93,17.72,.001))[:CAGES]):
        b=Batch('Wire pot',(x,y,z),u(-.27,.23))
        for k in range(10):
            t=(k-4.5)*.078
            pts=[(t,-.236,.009),(t,-.236,.182)]+[(t,-.236*cos(pi*i/10),.182+.196*sin(pi*i/10)) for i in range(1,11)]+[(t,.236,.009),(t,-.236,.009)]
            b.line(pts,.006 if k%3==0 else .0035,'oxide' if k%2 else 'iron')
            if not k:
                for _,yy,h in pts[:-1]: b.rod((-.351,yy,h),(.351,yy,h),.004,'iron',5)
        for s in (-1,1):
            b.box((0,s*.171,.013),(.753,.031,.026),'pine')
            for i in range(8):
                a=tau*i/8
                b.rod((s*.351,.229*cos(a),.19+.18*sin(a)),(s*.164,.072*cos(a),.19+.074*sin(a)),.004,'iron',5)
        b.finish()

def chipped_top(b,w,l,h,j):
    # An uneven sawn edge. Sharp chips cut back into a bead on the face.
    m=('marble','beech','slate','marble','beech')[j]
    stain='concrete' if m=='marble' else 'tar'
    v=[]; f=[]; ms=[]
    scars=[(u(-.47,.45)*l,u(.009,.047),u(.004,.022)) for i in range(18)]
    n=int(l/.008) if j<2 else int(l/.019)
    for i in range(n+1):
        y=l*(i/n-.5)
        cut=max(0,max((1-abs(c-y)/span)*deep for c,span,deep in scars))
        cut*=u(.595,1.27)
        x=w*.5-u(.002,.014)*exp(-((abs(y)-l/2)/.03)**2)
        tooth=u(.0001,.0011)
        v.extend([(-w/2,y,h-.086),(x-.009,y,h-.086),(x-.001,y,h-.081),
                  (x-tooth,y,h-.015-cut*.56),(x-tooth-.002-cut*.18,y,h-.004-cut*.61),
                  (x-.006-cut,y,h),(-w/2,y,h)])
        if i:
            for k in range(7):
                q=(i-1)*7+k
                r=(i-1)*7+(k+1)%7
                f.append((q,q+7,r+7,r))
                ms.append(stain if cut>.004 and k in (3,4) else m)
    f.extend([tuple(range(7)),tuple(reversed(range(n*7,n*7+7)))])
    b.add(v,f,ms+[m,m])

def apron_details(j,x,y,w,l,h,ang,ct):
    a=Batch('Apron fittings',(x,y,G+h),rad(ang))
    x=w/2
    z=-.151
    for k in (-1,1):
        # Clamped iron, a band turned round the end grain and the repaired joint.
        end=k*(l/2-.11)
        a.box((x-.046,end,z),(.036,.122,.13),'iron')
        a.box((x-.015,end,z),(.031,.041,.133),'oxide')
        a.box((x-.061,end,-.084),(.12,.094,.012),'zinc')
        for zz in (-.122,-.18):
            a.rod((x-.008,end,zz),(x+.006,end,zz),.014,'brass',8)
        for i in range(5):
            a.box((w/2-.107,(l/2-.18)*k,-h+(i+.5)*.024),(.099,.11,.024),'tar')
        a.box((0,k*(l/2-.128),-h+.218),(w-.189,.06,.106),'post')
    for k in range(4):
        y=l*(k-1.5)/5
        a.rod((x-.065,y,-.124),(x-.055,y,-.124),.017,'oxide',10)
        a.rod((x-.055,y,-.124),(x-.052,y,-.124),.012,'zinc',6)
        for n in range(6):
            yl=y+u(-.024,.023)
            a.add([(x-.060,yl,-.124),(x-.060,yl+.004,-.127),(x-.060,yl+.003,-u(.157,.198))],[(0,1,2)],'tar')
    # Paint flaked on the edge right where the baskets have been dragged over.
    for i in range(42 if j<2 else 12):
        yl=u(-.461,.47)*l
        z=u(-.198,-.181) if i%3 else u(-.17,-.108)
        length=u(.012,.086)
        a.add([(x-.0604,yl,z),(x-.0604,yl+length,z+.002),(x-.0604,yl+length*.35,z-u(.002,.011)),
               (x-.0604,yl+length*.12,z-u(.002,.006))],[(0,1,2,3)],pick(('ash','pine','drift')))
    a.finish()

def towelling(j,centre,width,drop,m,stripe,animated=True):
    # A stained edge rag retained under a tray. Two weave stripes and double hem.
    x,y,w,l,h,ang,ct=STALLS[j]
    slab=Batch('',(x,y,G+h),rad(ang))
    pos=slab.w((w/2,centre,0))
    b=Batch('Fish cloth',pos,rad(ang))
    n=71 if j==0 else 41 if animated else 24
    rows=([-6,-5,-4,-3,-2,-1,-.38]+[0,.29,.61]+list(range(1,30))) if animated else list(range(-6,30,2))
    vs=[]; f=[]; ms=[]; params=[]
    for j0,row in enumerate(rows):
        t=max(row,0)/29
        for k in range(n+1):
            s=k/n
            cr=sin(s*tau*3.75+t*1.22)+.57*cos(s*tau*7.28+t*3.41)+.22*cos(s*tau*11.3-1.28*t)
            cr+=.36*sin(33*s+8*t+3*sin(s*6.28))+1.1*exp(-((s-.386-.119*t)/.036)**2)
            depth=drop*t*(1-.137*s+.045*sin(s*5.61)+.018*sin(28*s))
            u0=.01+(.012+.009*t)*cr
            if row<0:
                X=.027*row+.003*cr
                H=.0058+.00291*cr
            elif row==0:
                X=.003
                H=.004+.0022*cr
            else:
                X=.027+u0+.035*t*t*cos(s*6.7)+.018*sin(6*s+2*t)*t
                if row<=1: X*=sqrt(row)
                H=-depth+.004*cos(s*19+t*5)+.009*sin(s*13+2*t)*t
            Y=(s-.5)*width+.019*t*cos(6*t+1.47)+.028*t*t*s
            Y+=.009*sin(11*s-3*t)*t+.012*sin(3*s+5*t)*t
            b.uv[len(vs)]=(s,.253+.747*t+min(0,row)*.04)
            vs.append((X,Y,H))
            params.append((s,t))
            if not k or not j0: continue
            q=len(vs)-1
            f.append((q-n-2,q-1,q,q-n-1))
            tint=m
            if (k in (5,6,10,n-9,n-5,n-4) if not j else k in (3,5,n-4,n-2)) or row in (24,27): tint=stripe
            if k in (1,n) or row==29: tint='khaki'
            if j==0 and (k==9 or k==n-8 or row in (23,26)): tint='rose'
            ms.append(tint)
    if j==0:
        # Thread ends follow the edge with the identical wind phase.
        hem=(len(rows)-1)*(n+1)
        ends=Random(SEED+202)
        for k in range(1,n):
            if ends.random()<.183: continue
            x0,y0,z0=vs[hem+k]
            q=len(vs)
            a=ends.uniform(-.005,.005)
            length=ends.uniform(.003,.029)
            vs.extend([(x0,y0-.0009,z0+.0008),(x0,y0+.0008,z0+.0008),
                       (x0+.001,y0+a+.0005,z0-length),(x0+.001,y0+a-.0006,z0-length)])
            params.extend([(k/n,1)]*4)
            f.append((q,q+1,q+2,q+3))
            ms.append('flax' if k%4 else 'linen')
    b.add(vs,f,ms,True)
    ob=b.finish()
    if animated:
        ob.shape_key_add(name='BANK_Rest')
        keys=ob.data.shape_keys
        keys.name='BANK_Rag'
        keys.use_relative=False
        for f in range(-4,128,4):
            k=ob.shape_key_add(name='BANK_Rag_%03d'%(f+4),from_mix=False)
            k.interpolation='KEY_CATMULL_ROM'
            data=[]
            for (X,Y,H),(s,t) in zip(vs,params):
                g=gust(f-1.5,centre)
                wr=sin(8*s+4*t-f*.245+j)+.67*sin(3*t+4*s-f*.102)
                wx=cos(14*s+9*t-.38*f)
                # Edge cannot blow through apron. Bottom sweeps across and lifts.
                X+=t**1.87*(.038*wr+.014*wx-.029*g)
                X=max(X,-.048) if t else X
                Y+=t**1.54*(.049*g+.017*wr)
                H+=t*t*(.014*g+.009*wx+.009*wr)
                data.extend((X,Y,H))
            k.data.foreach_set('co',data)
            keys.eval_time=k.frame
            keys.keyframe_insert('eval_time',frame=f)
        for fc in keys.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation='LINEAR'
    mod=ob.modifiers.new('BANK_Selvedge','SOLIDIFY')
    mod.thickness=.002
    mod.use_rim_only=True

def parcel(b,p,length,w,h,m,twist=0):
    # Cloth tied around smoked fillets, pinched ends and string cross turns.
    x,y,z=p
    def rot(x0,y0,z0):
        return (x+cos(twist)*x0-sin(twist)*y0,y+sin(twist)*x0+cos(twist)*y0,z+z0)
    v=[]; f=[]; n=10
    for j,(s,r) in enumerate([(-.61,.64),(-.548,.29),(-.48,.73),(-.41,.98),(-.21,1),(.14,.921),(.377,1.04),(.456,.88),(.51,.31),(.58,.55)]):
        for i in range(n):
            phi=tau*i/n
            v.append(rot(w*.5*sin(phi)*r*u(.94,1.07),s*length,h*(.48+cos(phi)*.49*r)+u(-.003,.004)))
            if j:
                q=(j-1)*n+i
                c=(j-1)*n+(i+1)%n
                f.append((q,c,c+n,q+n))
    b.add(v,f,m,True)
    for bias in (-.24,.174):
        b.line([rot(w*.52*sin(tau*i/12),(bias+.017*cos(tau*i/12))*length,h*(.49+.497*cos(tau*i/12))) for i in range(13)],.0025,'twine',4)
    b.line([rot(.004,t*length,h+.001) for t in (-.42,-.15,.157,.38)],.0028,'twine',4)

def wraps():
    towelling(0,-.159,.423,.482,'tea towel','red')
    towelling(1,-.998,.318,.311,'blue towel','bone')
    towelling(3,.624,.546,.537,'oilskin','red',False)
    # Leave room for the weights in the back strip of the sales counters.
    for j,(x,y,w,l,h,ang,ct) in enumerate(STALLS):
        b=Batch('Cloth wrapped kippers',(x,y,G+h),rad(ang))
        ys=PACKETS[j]
        for i,yy in enumerate(ys):
            parcel(b,(-w/2+.18,yy,0),u(.297,.377),u(.149,.222),u(.082,.136),pick(('linen','flax','bone','khaki')),u(-.27,.27))
        b.finish()

# Hand drawn lettering on a 4 by 6 sheet. All ink, paper and symbols rasterized
# in memory then packed. These marks remain part of the flapping paper meshes.
def print_sheet():
    import numpy as np
    glyphs={
     '0':'103041453616050110','1':'0110101626','2':'011030414232051646','3':'00104023334445361605',
     '4':'36300444','5':'40100323334445361605','6':'4130100105163644330313','7':'004016',
     '8':'13334241301001021304051636454433','9':'423313020110304144361605',
     'A':'062046 1444','B':'060030414323033344354606','C':'4130100105163645','D':'06002041452606',
     'E':'40000646 0333','F':'400006 0333','G':'41301001051636454323','H':'0006 4046 0343',
     'I':'0040 2026 0646','J':'104045361605','K':'0006 400346','L':'000646','M':'0600234046',
     'N':'06004640','O':'103041453616050110','P':'06003041423303','Q':'103041453616050110 3446',
     'R':'06003041423303 2346','S':'413010010213334445361605','T':'0040 2026','U':'000516364540',
     'V':'002640','W':'0016233640','X':'0046 4006','Y':'002340 2326','Z':'00400646','p':'0208 03123243443505'}
    tile=192
    ys,xs=np.mgrid[:tile,:tile]*100./tile
    master=np.ones((tile*6,tile*4,4),dtype=np.float32)
    ink=(.031,.041,.037); wine=(.337,.053,.022); bone=(.673,.573,.393)
    blue=(.034,.098,.151); gold=(.613,.32,.064); milk=(.744,.716,.596)
    rng=Random(PRINT_SEED)
    names=('ROE','MALT','CIDER','SALT','HERBS','OIL','BRINE','BROWN','PICKLE','SPICE','EELS','OIL')
    prices=('14p','9p','18p','25p','36p','45p','28p','32p','46p','30p','38p','44p')
    def rule(a,b,c,d,colour): pic[(xs>a)&(xs<c)&(ys>b)&(ys<d)]=colour
    def line(ax,ay,bx,by,width,colour):
        dx,dy=bx-ax,by-ay
        i=max(0,int((min(ay,by)-width)*1.92)); j=max(0,int((min(ax,bx)-width)*1.92))
        u=int((max(ay,by)+width)*1.92)+2; v=int((max(ax,bx)+width)*1.92)+2
        x=xs[i:u,j:v]-ax; y=ys[i:u,j:v]-ay
        t=np.clip((x*dx+y*dy)/(dx*dx+dy*dy+1e-5),0,1)
        pic[i:u,j:v][(x-t*dx)**2+(y-t*dy)**2<width**2]=colour
    def word(s,y,sx,sy,colour,loose=False):
        for index,ch in enumerate(s):
            style=(i%3) if loose and i>=20 else 0
            jitter=rng.uniform(-1.8,1.8) if loose else 0
            for part in glyphs[ch].split():
                last=None
                for j in range(0,len(part),2):
                    a,b=map(int,part[j:j+2])
                    x=50+((index-(len(s)-1)*.5)*6+a-2-(b-3)*((.27,-.061,.403)[style] if loose else 0))*sx
                    if style==1:
                        x=50+.86*(x-50)+sin(index*88+b*.18)
                    elif style==2:
                        x+=.76*cos(b*2+index)
                    q=y+(b-3)*sy*(1.,1.08,.89)[style]+jitter+(sin(index*1.65)*1.1 if style else 0)
                    if last: line(*last,x,q,max(.56,sx*(.446,.545,.354)[style]),colour)
                    last=(x,q)
    for i in range(24):
        row,col=divmod(i,4)
        pic=master[row*tile:(row+1)*tile,col*tile:(col+1)*tile,:3]
        if i<12:
            primary,secondary,paper=((wine,ink,bone),(blue,gold,milk),(ink,wine,bone),(milk,gold,blue),(ink,blue,milk),(milk,ink,wine))[i%6]
            pic[:]=paper
            for j in (5,92): rule(4,j,96,j+2.3,primary)
            if i%2==0:
                for j in (4,93): rule(j,5,j+2.5,94,primary)
            if i%3==0:
                pic[((xs-50)/39)**2+((ys-47)/31)**2<1]=secondary
                pic[((xs-50)/37)**2+((ys-47)/28)**2<1]=paper
            else:
                rule(1,32,99,66,primary)
                rule(2,33,98,65,paper)
            # Small fish with a forked tail
            pic[((xs-50)/12)**2+((ys-20)/5)**2<1]=primary
            pic[(xs>58)&(xs<68)&(abs(ys-20)<.72*(xs-57))]=primary
            word(names[i],48,min(4,12./len(names[i])),3.36,primary)
            word('PIER',74,1.08,1.07,secondary)
            for t in (80,83,86): rule(25,t,75,t+1,secondary)
        else:
            pic[:]=bone if i%2 else (.584,.541,.452)
            if i<20:
                rule(0,13,100,16,wine if i%3 else blue)
                word(prices[i-12],49,4.77,5.514,ink,True)
                line(19,78,81,72,1.27,ink)
                for j in range(7): rule(4+j*14,92,11+j*14,93,ink)
            else:
                for j in (3,94): rule(3,j,97,j+3,wine)
                if i==22:
                    pic[:]*=(.81,.91,.97)
                    rule(6,36,94,37,blue)
                word(('COD','DAB','COLEY','HAKE')[i-20],24,2.29,3,ink,True)
                word(prices[i-12],58,3.755,4.584,(ink,blue,wine,ink)[i-20],True)
                word('LB',88,1.16,1.211,wine)
        # Absorbed tide marks, abraded print, oily fingerprints and cut corners.
        if i in (20,22,23) or i%3==1:
            rip=1.23*np.sin(ys*.56+xs*.9)+1.36*np.sin(ys*.11+xs*.23)
            stain=np.hypot(.75*(xs-(4 if i%2 else 97)),ys-(94 if i%3 else 8))+rip
            pic[stain<24]*=(.823,.71,.566)
            pic[(stain<25)&(stain>22)]*=(.764,.666,.57)
            pic[(ys>91+.8*rip)&(xs<58)]*=(.872,.798,.621)
            for g in range(17):
                xg=rng.uniform(3,97); yg=rng.choice((rng.uniform(8,92),rng.uniform(80,96)))
                r=rng.uniform(.31,2.38)
                pic[((xs-xg)**2+(ys-yg)**2)<r*r]*=(.741,.573,.434)
        if i in (22,23):
            pic[(ys+xs)<13]*=(.732,.663,.641)
            pic[(ys+xs)<11]=(.64,.516,.363)
    master[:,:,:3]*=np.random.default_rng(PAPER_GRAIN).normal(.964,.099,(tile*6,tile*4,1))
    img=bpy.data.images.new('BANK_Letterpress',width=tile*4,height=tile*6,alpha=True)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(master[::-1].copy().ravel())
    img.update()
    img.pack()
    mat('stationery',bone,.615)
    m=M['stationery']
    tex=m.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=img
    m.node_tree.links.new(tex.outputs[0],craft.principled(m).inputs['Base Color'])

def ink_uv(b,tile,coords):
    start=len(b.v)
    for i,(s,t) in enumerate(coords):
        b.uv[start+i]=((tile%4+.01+.98*s)/4,1-(tile//4+.01+.98*t)/6)

def price_cards():
    for i,(j,x,y,theta,k) in enumerate(TRAY_TAGS):
        xx,yy,w,l,h,a,ct=STALLS[j]
        top=Batch('',(xx,yy,G+h),rad(a))
        origin=top.w((x,y,0))
        b=Batch('Daily price',origin,(rad((-11,6,-12,4,-8)[i]),rad((-7,11,-7,10,6)[i]),rad(theta+(3,-3,-6,5,0)[i])))
        z=(.246,.254,.243,.263,.236)[i]
        b.box((0,.007,.174),(.018,.009,.222),'pine')
        width=(.164 if not i else .142)
        # A thin zinc ticket holder protects the base of the paper.
        b.box((0,0,z),(width,.003,.123),'ink')
        ink_uv(b,k,[(0,1),(1,1),(1,0),(0,0)])
        b.add([((s-.5)*(width-.005),-.002,(t-.5)*.118+z) for s,t in [(0,0),(1,0),(1,1),(0,1)]],[(0,1,2,3)],'stationery')
        b.box((0,-.003,z-.061),(width+.004,.006,.008),'zinc')
        b.rod((0,-.003,z+.052),(0,-.006,z+.052),.005,'brass',8)
        rnd=Random(SEED+803+i)
        for j0 in (-1,1):
            b.box((j0*(width/2-.004),-.0031,z-.052),(.009,.005,.016),'oxide',(0,-j0*.154,0))
        b.line([(-.01,.004,z+.045),(-.009,.003,z+.065),(.009,.003,z+.068),(.008,-.005,z+.048),
                (-.003,-.005,z+.044),(-.004,-.005,z+.061)],.00128,'steel',5)
        for k0 in range(9):
            x0=rnd.uniform(-.44,.44)*width
            y0=rnd.uniform(-.054,-.047)
            b.add([(x0,-.0024,z+y0),(x0+.003,-.0024,z+y0+.001),
                   (x0+.007,-.0024,z+y0-.005)],[(0,1,2)],'khaki')
        for k0 in range(8):
            x0=rnd.uniform(-.433,.433)*width
            y0=rnd.uniform(-.051,.047)
            b.rod((x0,-.002,z+y0),(x0,-.0034,z+y0),rnd.uniform(.0006,.0023),'water bead',5)
        ticket=b.finish()
        # Light spring wire, the amount depends on the length above the ice.
        movement(ticket,1,ticket.rotation_euler.y,.024+i*.001,i*.91,1.16)


def linen_weave():
    # An old herringbone towel, the selvedge carrying a faded laundry number.
    # Both the weave and small blood spatters are made in material coordinates
    # so they stay fixed to the cloth even as the wind lifts the hem.
    import numpy as np
    rng=np.random.default_rng(SEED+422)
    n=768
    t,s=np.mgrid[:n,:n]/n
    x=.42*s
    y=.66*t
    d=np.abs((x*77)%2-1)
    grain=.042*np.cos(tau*x*248)+.037*np.sin(tau*y*271)
    twill=.07*np.cos(tau*(y*162+d*1.49))
    pat=np.ones((n,n,4),dtype='f')
    pat[:,:,:3]*=(.884+twill+grain+rng.normal(.0,.076,(n,n)))[:,:,None]
    for col in (.028,.085,.122,.889,.926,.971):
        mask=(abs(s-col)<.002)&((t*157)%1<.63)
        pat[mask,:3]*=(.63,.52,.48)
    for row in (.854,.871,.966,.982):
        pat[(abs(t-row)<.0028)&((s*127)%1<.69),:3]*=(.62,.55,.531)
    # Laundry stamp, broken by the taller yarn.
    def line(x0,y0,x1,y1):
        h=x1-x0
        w=y1-y0
        u=np.clip(((x-x0)*h+(y-y0)*w)/(h*h+w*w+1e-12),0,1)
        r2=(x-x0-h*u)**2+(y-y0-w*u)**2
        mask=(r2<.00195**2)&(rng.random((n,n))<.72)
        pat[mask,:3]*=(.197,.267,.29)
    for i,code in enumerate(('06004640','06003041423303','0110101626','004016')):
        points=list(zip(code[::2],code[1::2]))
        pp=[(.088+.023*i+.00387*int(a)-.00057*int(b),.286-.0028*i+.00491*int(b)) for a,b in points]
        for a,b in zip(pp,pp[1:]): line(*a,*b)
    for k in range(7):
        x0=rng.uniform(.046,.366)
        y0=rng.uniform(.096,.622)
        for j in range(18):
            x1=x0+rng.normal(0,.021)
            y1=y0+rng.normal(0,.026)
            r=rng.uniform(.0007,.0038) if j else rng.uniform(.006,.011)
            u=int(x1*n/.42)
            v=int(y1*n/.66)
            if u<31 or v<31 or v>n-31 or u>n-31: continue
            cut=np.s_[v-30:v+30,u-30:u+30]
            blob=(((x[cut]-x1)/r)**2+((y[cut]-y1)/(r*1.33))**2)
            mask=blob<rng.normal(1,.19,blob.shape)
            pat[cut][mask,:3]*=(.697,.405,.329) if k%3 else (.561,.497,.368)
    image=bpy.data.images.new('BANK_Warp and weft',width=n,height=n,alpha=True)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(pat.ravel())
    image.update()
    image.pack()
    for key in ('tea towel','blue towel'):
        nt=M[key].node_tree
        p=craft.principled(M[key])
        src=p.inputs['Base Color'].links[0].from_socket
        tex=nt.nodes.new('ShaderNodeTexImage')
        tex.image=image
        mult=nt.nodes.new('ShaderNodeMixRGB')
        mult.blend_type='MULTIPLY'
        mult.inputs[0].default_value=1
        nt.links.new(src,mult.inputs[1])
        nt.links.new(tex.outputs[0],mult.inputs[2])
        nt.links.new(mult.outputs[0],p.inputs['Base Color'])
        for nd in nt.nodes:
            if nd.type=='BSDF_TRANSLUCENT': nt.links.new(mult.outputs[0],nd.inputs[0])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.41
        bump.inputs['Distance'].default_value=.00072
        nt.links.new(tex.outputs[0],bump.inputs['Height'])
        nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])

def scuffed_front():
    # Chunky flakes through two coats of paint at the hand and box contact
    # line, wet exposed wood inside the scars. Vertical runoff crosses them.
    for key in ('aqua','marble','jade','blue','drift','post'):
        m=M[key]
        nt=m.node_tree
        p=craft.principled(m)
        coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        mp=nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value=(43,12 if key in ('aqua','drift') else 31,51 if key=='aqua' else 15)
        nt.links.new(coord,mp.inputs[0])
        large=craft._noise(nt,1,5,coords=mp.outputs[0],rough=.638).outputs[0]
        fine=craft._noise(nt,121,3,coords=coord).outputs[0]
        def op(k,a,b): return craft._math(nt,k,a,b)
        f=op('ADD',large,op('MULTIPLY',fine,.351))
        def mask(t): return craft._math(nt,'MULTIPLY',op('SUBTRACT',f,t),31,True)
        t={'aqua':.786,'marble':.812,'jade':.847,'blue':.843,'drift':.801,'post':.817}[key]
        outer=(.446,.361,.219) if key not in ('marble','drift') else (.243,.211,.176)
        inner=(.198,.092,.031) if key!='marble' else (.106,.119,.124)
        col=p.inputs['Base Color'].links[0].from_socket
        faded=craft._mix_color(nt,mask(t),col,outer)
        worn=craft._mix_color(nt,mask(t+.048),faded,inner)
        nt.links.new(worn,p.inputs['Base Color'])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.00063
        bump.inputs['Strength'].default_value=.62
        bump.invert=True
        nt.links.new(mask(t),bump.inputs['Height'])
        nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])
    # Salt bloom roughens the sharp edge of the marble.
    craft.grime(M['marble'],amount=.48,height=.2,streaks=True)


def stains():
    # Built-in Generated coordinates remain stationary on the animated linen.
    for key,base_tone in (('tea towel',(.526,.489,.427)),('blue towel',(.092,.164,.202))):
        mat(key,base_tone,.73,0,'canvas')
        b=craft.principled(M[key])
        nt=M[key].node_tree
        link=nt.links.new
        n=nt.nodes.new
        coord=n('ShaderNodeTexCoord').outputs['Generated']
        mask=craft._noise(nt,3.81,6,coords=coord,rough=.72).outputs[0]
        bloom=craft._noise(nt,21.7,3,coords=coord).outputs[0]
        op=lambda k,a,b:craft._math(nt,k,a,b)
        mask=op('ADD',mask,op('MULTIPLY',bloom,.228))
        fade=craft._math(nt,'MULTIPLY',op('SUBTRACT',mask,.664),9.8,True)
        for nd in list(nt.nodes):
            if nd.type=='BSDF_TRANSLUCENT': sock=nd.inputs['Color']
            elif nd.type=='BSDF_PRINCIPLED': sock=nd.inputs['Base Color']
            else: continue
            source=sock.links[0].from_socket
            colour=craft._mix_color(nt,op('MULTIPLY',fade,.71),source,(.135,.067,.036))
            link(colour,sock)
        b.inputs['Sheen Weight'].default_value=.42

def smoked():
    # Seven split smoked fish still on the smokehouse hooks.
    # Pole spans from the top of the first stock rack to the mid standard.
    a=Batch('Smoking rod')
    start=V((-3.324,2.095,1.961))
    end=V((CX1-.032,2.2,1.942))
    a.rod(start,end,.016,'iron',10)
    for p in (start,end):
        a.rod(p-V((0,0,.03)),p+V((0,0,.03)),.033,'zinc',10)
    a.finish()
    for m,c in [('kipper',(.463,.161,.045)),('beech smoke',(.326,.103,.019)),
                ('honey',(.604,.309,.102)),('cured',(.161,.086,.034)),
                ('bone dry',(.595,.432,.24))]:
        mat(m,c,.326,.071,'wet')
    for m,c in [('peat',(.207,.051,.017)),('dark smoke',(.311,.094,.023))]:
        mat(m,c,.39,.06,'wet')
    for i,t in enumerate((.261,.839)):
        b=Batch('Vacant hook',start.lerp(end,t),.21-i*.56)
        b.line([(0,.018,-.01),(0,.02,.012),(0,.009,.023),(0,-.009,.024),(0,-.023,.008),
                (0,-.017,-.066),(0,-.012,-.106),(0,.011,-.116),(0,.027,-.103),(0,.022,-.078)],.00395,'steel' if i else 'brass',6)
        o=b.finish()
        movement(o,0,-.055,.16,1.2+i,.96)
        movement(o,2,.21-i*.56,.41,i*1.82,.79)
    for i,t in enumerate(KIPPER_HOOKS):
        pivot=start.lerp(end,t)
        tilt=rad((26,-22,-9,17,44,51,-13)[i])
        b=Batch('Oak smoked',pivot,tilt)
        b.line([(0,.016,-.007),(0,.017,.013),(0,.01,.021),(0,-.009,.024),
                (0,-.02,.008),(0,-.018,-.041),(0,-.007,-.084),(0,.01,-.09),(0,.022,-.081),(0,.019,-.062)],.0042,'steel',6)
        drop=(.00,.081,0,.046,.098,0,.032)[i]
        if drop:
            # An extended steel shank between the rail bend and lower hook.
            b.v=[V(p)-V((0,0,drop if p.z<-.031 else 0)) for p in b.v]
        steel=len(b.v)
        L=u(.303,.391)*(1.0,.86,1.041,.792,.982,1.09,.876)[i]
        W=u(.054,.069)*(1.091,.8,1.02,.931,.902,1.057,.799)[i]
        # Split along the backbone, irregular curling outside edges.
        shape=[(.0,.149),(.06,.219),(.14,.389),(.215,.558),(.276,.623),(.346,.771),(.431,.866),
               (.521,.946),(.615,.971),(.687,1),(.748,.989),(.815,.962),(.887,.912),(.937,.851),
               (.965,.814),(.989,.776),(1,.74)]
        def pt(t,j,s,depth=0):
            width=next((a+(b-a)*(t-l)/(h-l) for (l,a),(h,b) in zip(shape,shape[1:]) if l<=t<=h),.24)
            width*=1+(.049*sin(28*t+1.7*i+s*3.3)+.059*sin(t*64+i+s*2.1))*j**4
            x=s*j*W*width*(1+.102*sin(11*t+s+i*3))+.012*sin(t*5+i)*t
            z=-.079-L*t+.024*j*j*t+.013*sin(14*j+s+i)*t**10-.01*sin(i+j*2)*t*t
            y=-W*(.055+.257*sin(pi*j)+.113*cos(5*t+i)+.052*sin(25*t+4*j+i))*width
            y+=.018*s*j*sin(i+3*t)+.005*j*j*sin(j+32*t+s)
            return (x,y+depth,z)
        for side in (-1,1):
            pts=[]; fs=[]; ms=[]
            for k,(t,width) in enumerate(shape):
                for j in range(9):
                    pts.append(pt(t,j/8,side))
                    if k and j:
                        q=k*9+j
                        face=(q-10,q-9,q,q-1)
                        fs.append(face if side<0 else face[::-1])
                        tint=('beech smoke','dark smoke','honey','kipper','peat','beech smoke','honey')[i]
                        if j==8: tint='cured'
                        if j==7: tint='beech smoke'
                        if j==1: tint='bone dry' if i%2 else 'honey'
                        if k>9 and j in (2,3): tint='beech smoke'
                        ms.append(tint)
            b.add(pts,fs,ms,True)
            back=[(x,y+.014,z) for x,y,z in pts]
            b.add(back,[face[::-1] for face in fs],'cured',True)
            for k in range(len(shape)-1):
                p=k*9+8
                b.add([pts[p],pts[p+9],back[p+9],back[p]],[(0,1,2,3)],'cured')
            b.add(pts[-9:]+back[-9:][::-1],[tuple(range(18))],'honey')
            for k in range(16):
                t=.34+k*.037
                b.line([pt(t-.054*(j/4)**1.6,.103+.165*j,side,-.0021) for j in range(5)],.00096 if k<7 else .00128,'honey',4)
            for k,(t,span) in enumerate(((.243,.106),(.54,.113),(.794,.167))):
                tip=V(pt(t,1,side))+V((.016*side,.009,.006))
                b.add([pt(t,1,side),tip,pt(t+span,.94,side),pt(t+.046,.881,side)],[(0,1,2,3)],'cured')
            # Ragged cut line where the heads came off
            for k in range(9):
                q=V(pt(.979,k/9,side))
                b.add([q,q+V((.002,-.004,-.019+.008*sin(17*k+i))),pt(1,(k+1)/9,side)],[(0,1,2)],'honey')
        b.line([pt(t,0,1,-.0033) for t,_ in shape],.0037,'bone dry',5)
        b.add([(-.011,0,-.091),(-.051,0,-.039),(-.034,-.002,-.041),(.004,0,-.062),
               (.046,.007,-.03),(.05,.006,-.038),(.01,.006,-.091)],[(0,1,2,3,4,5,6)],'cured')
        for j in range(7):
            f=(j-3)/3
            b.line([(f*.01,-.001,-.086),(f*.023,-.003,-.067),(f*.043,-.002,-.064+abs(f)*.026)],.00124,'beech smoke',4)
        for j in range(3):
            b.line([(.0144*cos(tau*k/10),.011*sin(tau*k/10),-.0765-.004*j+.0021*sin(k+i)) for k in range(11)],.0021,'twine',4)
        if drop:
            b.v[steel:]=[V(p)-V((0,0,drop)) for p in b.v[steel:]]
        ob=b.finish()
        movement(ob,1,u(-.042,.051),u(.058,.091),i*1.177,.868+u(-.12,.13))
        movement(ob,0,.01,u(.065,.099),i*1.863,.77+u(-.133,.131))
        movement(ob,2,tilt,u(.123,.277),i*1.297,.653+u(-.2,.16))

def wet_goods():
    # Gloss pools, finger trails and loose bed ice on the working edge.
    mat('wet stone',(.144,.156,.149),.091,.094,'wet')
    mat('water bead',(.451,.521,.548),.055,.04)
    water=craft.principled(M['water bead'])
    water.inputs['IOR'].default_value=1.333
    water.inputs['Transmission Weight'].default_value=.867
    water.inputs['Coat Weight'].default_value=.274
    nt=M['water bead'].node_tree
    mix=nt.nodes.new('ShaderNodeMixShader')
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    mix.inputs[0].default_value=.458
    nt.links.new(water.outputs[0],mix.inputs[1])
    nt.links.new(tr.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    mat('liquor',(.227,.273,.279),.083,.217)
    p=craft.principled(M['liquor'])
    p.inputs['Transmission Weight'].default_value=.647
    p.inputs['IOR'].default_value=1.333

def dribble(b,x,y,z,s):
    # Profile of a frozen instant between falls. Moving beads use keyed length.
    b.lathe((x,y,z),[(s*zz,s*r) for zz,r in ((-.014,.001),(-.013,.003),(-.01,.004),(-.006,.0034),(-.002,.002),(0,.004))],'water bead',8)

def wet_counter(spill):
    points=[]
    for j in range(3):
        x,y,w,l,h,ang,count=STALLS[j]
        b=Batch('Sluice',(x,y,G+h),rad(ang))
        # Surface menisci spreading away from tray feet, different puddle widths.
        for i in range(22 if j==0 else 11):
            radius=u(.016,.068)
            yy=u(-l/2+.167,l/2-.167)
            xx=w/2-u(.043,.13)
            vs=[]
            for k in range(24):
                t=tau*k/24
                r=radius*(1+.196*sin(4*t+i))*(1+.109*sin(7*t))
                vs.append((min(w/2-.011,xx+r*cos(t)),yy+2.05*r*sin(t),.00044+.00019*sin(t*3+i)))
            b.add(vs,[tuple(range(len(vs)))],'liquor')
            for k in range(4):
                a=u(-.14,.14)
                dx=min(w/2-.011,xx+u(.026,.06))
                dy=yy+a
                r=u(.0018,.009)
                b.lathe((dx,dy,.0004),[(0,r),(.21*r,.81*r),(.33*r,.33*r)],'water bead',6)
        for k in range(53 if j==0 else 22):
            cy=u(-l/2+.08,l/2-.08)
            if j==0 and abs(cy+.159)<.213: continue
            # Cascades of chips at the tray ends, gone slushy near the rim.
            if k%3: cy=round(cy*count/l)*l/count+l/count*.46+u(-.052,.052)
            if abs(cy)>l/2-.036: continue
            cx=w/2-u(.026,.089)
            if j==0 and abs(cy+.159)<.213: continue
            points.append(b.w((cx,cy,.006)))
        for k in range(15 if j==0 else 9):
            cy=u(-l*.455,l*.456)
            if j==0 and abs(cy+.159)<.213: continue
            cz=u(-.061,-.013)
            b.line([(w/2-.024,cy,.001),(w/2-.008,cy+.0015,.0016),(w/2+.0004,cy,-.008),(w/2+.0003,cy+u(-.005,.006),cz*.671),(w/2,cy+.003,cz)],u(.00078,.00171),'water bead',4)
            dribble(b,w/2,cy+.003,cz,u(.46,1.027))
        if j==0:
            # Overflow from the two chipped corners at the tray ends.
            for path in spill: b.line(path,.00246,'water bead',6)
            for cy,_,_ in DRIP_CYCLES:
                b.line([(w/2-.046,cy,.0005),(w/2-.007,cy-.001,.0008),(w/2,cy,-.009),
                         (w/2+.0004,cy+.004,-.033),(w/2,cy,-.078),(w/2+.003,cy,-.087)],.00177,'water bead',6)
        b.finish()
    ice_scatter(points,bpy.data.collections['BANK_Crystals'],(.116,.103,.193),(.672,.579,.496),'Dropped chips')

def tobacco_tin(b,x,y,z,c,opened=False):
    # Gold seam around old tobacco tins, one being used as a change tray.
    for d,h,m in ((0,.031,c),(.029,.003,'brass')):
        prism(b,[(x+i,y+j) for i,j in oval(.118,.083,.019,5)],z+d,h,m)
    if not opened:
        prism(b,[(x+i,y+j) for i,j in oval(.121,.086,.021,5)],z+.03,.009,c)
        b.lathe((x,y,z+.039),[(0,.031),(.001,.031)],'brass',22)
        b.lathe((x,y,z+.040),[(0,.025),(.001,.025)],c,20)
    else:
        prism(b,[(x+i,y+j) for i,j in oval(.112,.077,.017,5)],z+.032,.0007,'tar')
        b.box((x,y+.045,z+.074),(.117,.006,.082),c,(rad(-9),0,0))
        b.box((x,y+.041,z+.075),(.109,.002,.075),'brass',(rad(-9),0,0))
        for i in range(9):
            b.lathe((x+u(-.042,.044),y+u(-.022,.022),z+.032+.0015*i),[(0,.011),(.002,.011)],pick(('brass','zinc','oxide')),10)
    b.text('TOBACCO',(x,y-.042,z+.016),.013,'paper',scale=.94)

def paper_roll(b,x,y):
    for s in (-1,1):
        b.box((x+s*.291,y,.014),(.052,.289,.028),'iron')
        b.beam((x+s*.291,y-.108,.025),(x+s*.291,y,.243),.023,'oxide')
        b.beam((x+s*.291,y+.078,.025),(x+s*.291,y,.243),.023,'iron')
        b.rod((x+s*.267,y,.236),(x+s*.335,y,.236),.034,'iron',16)
        b.rod((x+s*.313,y,.236),(x+s*.313,y-.154,.141),.011,'zinc')
    b.rod((x-.26,y,.236),(x+.26,y,.236),.122,'paper',34)
    b.rod((x-.346,y,.236),(x+.346,y,.236),.021,'brass',12)
    b.box((x,y-.15,.143),(.643,.011,.046),'steel')
    b.box((x,y-.153,.161),(.61,.01,.014),'aqua')
    for s in (-1,1):
        for i in range(3):
            r=.045+i*.032
            b.line([(x+s*.261,y+r*cos(tau*k/24),.236+r*sin(tau*k/24)) for k in range(25)],.001,'khaki',4)
    # Part-way through tearing a wrapper, serrated edge.
    v=[]; f=[]
    for i in range(31):
        for j in range(5):
            z=(.264,.187,.127,.075,.053+u(-.012,.015))[j]
            yy=(-.117,-.132,-.147,-.165,-.189)[j]
            v.append((x+(i-15)*.01731,y+yy+.005*cos(i*.85+j),z))
            q=len(v)-1
            if i and j: f.append((q-6,q-1,q,q-5))
    b.add(v,f,'paper',True)

def butcher_return():
    # Separate angled return facing the quay steps. Re-used meat safe as a base.
    h=.854
    p=(*RETURN_ORIGIN,G)
    a=rad(11)
    b=Batch('Corner return',p,a)
    for s in (-1,1):
        for k in (-1,1):
            b.box((s*.567,k*.187,.391),(.069,.078,.782),'post')
            b.box((s*.567,k*.187,.066),(.079,.086,.132),'iron')
        b.box((s*.571,0,.498),(.065,.412,.493),'aqua')
        b.box((0,s*.181,.683),(1.189,.075,.145),'aqua')
        b.box((0,s*.181,.217),(1.188,.075,.086),'post')
    b.box((0,0,h-.045),(1.317,.517,.09),'beech')
    for j in range(12):
        b.box(((j-5.5)*.09,-.199,.427),(.083,.022,.334),'rust' if j%5 else 'aqua')
    b.box((0,-.229,.694),(1.056,.018,.109),'rust')
    b.line([(-.139,-.24,.679),(-.139,-.284,.666),(.139,-.284,.666),(.139,-.24,.679)],.014,'brass')
    b.finish(.0031)
    c=Batch('Counter papers',b.w((0,0,h-.001)),a)
    paper_roll(c,-.289,.06)
    tobacco_tin(c,.523,.101,0,'wine',True)
    tobacco_tin(c,.386,.128,0,'blue')
    tobacco_tin(c,.402,.136,.039,'wine')
    # Ledger, rubbed pencil and bar of sealing wax.
    c.box((.291,-.112,.016),(.289,.21,.032),'ink',-.19)
    c.box((.294,-.11,.027),(.284,.201,.02),'flax',-.19)
    c.box((.292,-.11,.038),(.293,.216,.009),'jade',-.19)
    c.box((.28,-.117,.043),(.151,.08,.002),'paper',-.19)
    c.rod((.207,-.084,.047),(.369,-.157,.047),.005,'ochre',6)
    c.rod((.367,-.156,.047),(.387,-.164,.047),.004,'iron',6)
    c.rod((.418,-.021,.008),(.535,-.076,.008),.008,'wine',6)
    c.finish()
    # A cone of string with a tied-off end.
    d=Batch('Twine cone',c.w((.187,.103,0)),a)
    d.lathe((0,0,0),[(0,.069),(.018,.071),(.185,.049),(.193,.042),(.211,.042)],'khaki',18)
    for j in range(8):
        d.line([((.069-.021*i/36)*cos(i*tau/9+j),(.069-.021*i/36)*sin(i*tau/9+j),.013+.166*i/36+.008*sin(i*.698+j)) for i in range(37)],.0039,pick(('twine','bone','flax')),4)
    d.line([(.049,0,.187),(.087,-.046,.137),(.112,-.092,.037),(.129,-.167,.044),(.212,-.219,.044),(.298,-.247,.002)],.0023,'flax')
    d.finish()
    for i in range(4):
        # Loose change.
        d=Batch('Pence',c.w((.514+u(-.033,.031),u(-.207,-.071),.0006)))
        d.lathe((0,0,0),[(0,.012),(.002,.012)],'oxide' if i%2 else 'zinc',12)
        d.finish()

def edge_drops():
    # Adhesion, neck and a short ballistic release from the drainage cuts.
    table=STALLS[0]
    x,y,w,l,h,ang,ct=table
    ref=Batch('',(x,y,G+h),rad(ang))
    for i,(cy,cycle,phase) in enumerate(DRIP_CYCLES):
        origin=ref.w((w/2+.003,cy,-.086))
        b=Batch('Runoff bead',origin)
        dribble(b,0,0,0,u(.75,1.18))
        o=b.finish()
        for f in range(-phase,123+cycle,cycle):
            for t,sz in ((0,.014),(cycle*.57,.692),(cycle-5,.941),(cycle-2,1.126),(cycle-1,.281)):
                o.scale=(min(sz,1),min(sz,1),sz**1.97)
                o.keyframe_insert('scale',frame=f+t)
        b=Batch('Dropping',origin)
        b.lathe((0,0,0),[(-.008,.001),(-.006,.003),(0,.0042),(.006,.002),(.009,.001)],'water bead',9)
        o=b.finish()
        for f in range(-phase,123+cycle,cycle):
            for t in range(11):
                o.location=origin+V((.0004*t,.0006*t,-min(origin.z-(.067 if i<2 else .006),.019+4.9*(t/24)**2)))
                o.scale=((.87,.87,1+.093*t) if t<(9 if i<2 else 10) else (0,0,0))
                o.keyframe_insert('location',frame=f+t)
                o.keyframe_insert('scale',frame=f+t)
            o.location=origin
            o.keyframe_insert('location',frame=f+cycle-2)
            o.keyframe_insert('scale',frame=f+cycle-1)
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation='LINEAR'

def antiquing():
    # Condensation and salt run down wired glass. Island random varies the putty
    # colour, a broad gradient across each light interrupts the reflection.
    mat('letters',(.608,.527,.396),.668)
    for key in ('mist','opal','dim','pane','frost','letters'):
        m=M[key]
        nt=m.node_tree
        b=craft.principled(m)
        link=nt.links.new
        geo=nt.nodes.new('ShaderNodeNewGeometry')
        coord=geo.outputs['Position']
        op=lambda k,a,b:craft._math(nt,k,a,b)
        spread=nt.nodes.new('ShaderNodeMapping')
        link(coord,spread.inputs[0])
        spread.inputs['Scale'].default_value=(28,46,3.8)
        fog=craft._noise(nt,3.1,3,coords=coord).outputs[0]
        salt=craft._noise(nt,1,4,coords=spread.outputs[0]).outputs[0]
        streak=craft._math(nt,'MULTIPLY',op('SUBTRACT',salt,.542),5.43,True)
        mottling=op('ADD',op('MULTIPLY',fog,1.372),op('MULTIPLY',geo.outputs['Random Per Island'],.326))
        transmission=op('SUBTRACT',mottling,op('MULTIPLY',streak,.419))
        if key=='letters':
            fines=craft._noise(nt,82,3,coords=coord).outputs[0]
            transmission=craft._math(nt,'MULTIPLY',op('SUBTRACT',op('ADD',transmission,fines),.741),2.28,True)
        bright=b.inputs['Base Color'].default_value[:3]
        dark=tuple(i*.121 for i in bright)
        c=craft._mix_color(nt,transmission,dark,bright)
        link(c,b.inputs['Base Color'])
        if key not in ('letters','pane'): link(c,b.inputs['Emission Color'])
        if key!='letters':
            link(op('ADD',.139,op('MULTIPLY',streak,.436)),b.inputs['Roughness'])
            bump=nt.nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value=.00089
            bump.inputs['Strength'].default_value=.52
            link(salt,bump.inputs['Height'])
            link(bump.outputs[0],b.inputs['Normal'])

def regulator():
    # The packing room timekeeper. Hands are local, second hand steps at 24fps.
    clock=V((X+.51,2.73,2.13))
    a=rad(55)
    b=Batch('Factory clock',clock,a)
    sideways=(pi/2,0,0)
    b.lathe((0,0,0),[(-.072,.251),(-.063,.27),(.053,.27),(.065,.263),(.074,.25),
                      (.072,.239),(.057,.23)],'iron',56,sideways)
    b.lathe((0,0,0),[(.058,.233),(.062,.233)],'putty',56,sideways)
    b.lathe((0,0,0),[(.065,.245),(.074,.245),(.075,.24)],'brass',56,sideways,caps=False)
    for i in range(60):
        q=i*tau/60
        major=(i%5==0)
        b.box((.217*sin(q),-.063,.217*cos(q)),(.009 if major else .004,.002,.023 if major else .012),'ink',(0,q,0))
        if major:
            b.text(str(i//5 or 12),(.171*sin(q),-.064,.171*cos(q)),.057,'ink',scale=.86)
    b.text('QUAY',(0,-.066,-.102),.017,'oxide')
    for r,L,t in ((.019,.131,(7+25/60)/12),(.011,.193,25/60)):
        q=tau*t
        b.box((L*.375*sin(q),-.067,L*.375*cos(q)),(r,.005,L*1.25),'coal',(0,q,0))
    b.lathe((0,-.07,0),[(0,.019),(.012,.016)],'brass',12,sideways)
    b.finish()
    s=Batch('Clock second hand',clock,a)
    s.box((0,-.074,.071),(.005,.004,.246),'wine')
    s.lathe((0,-.074,-.043),[(0,.016),(.004,.016)],'wine',14,sideways)
    ob=s.finish()
    for f in range(0,145,24):
        ob.rotation_euler.y=tau*(53+f//24)/60
        ob.keyframe_insert('rotation_euler',index=1,frame=f+1)
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='CONSTANT'
    c=Batch('Clock bracket')
    c.box((X+.182,3.147,2.102),(.238,.096,.326),'iron')
    c.beam((X+.297,3.147,2.108),b.w((0,.064,0)),.048,'iron')
    c.beam((X+.287,3.147,1.979),b.w((-.068,.071,-.01)),.02,'oxide')
    for h in (1.983,2.217):
        c.rod((X+.29,3.147,h),(X+.319,3.147,h),.014,'brass',6)
    c.finish()

def details_on_wall():
    # Putty bars, window catches, rain streaks and clips, switchgear patched on.
    b=Batch('Cooperative repairs',(X,0,G))
    for j,y in enumerate(WINDOWS):
        w=1.07 if j==2 else 1.21
        for s in (-1,1):
            for z in (1.303,1.787,2.211):
                b.box((.057,y+s*w*.456,z),(.059,.053,.10),'oxide')
                b.rod((.093,y+s*w*.456,z-.062),(.093,y+s*w*.456,z+.062),.016,'iron',8)
            for z in (1.237,2.08):
                b.rod((.124,y+s*.501,z),(.152,y+s*.501,z),.013,'zinc',6)
        b.box((.022,y,1.467),(.08,.104,.123),'aqua')
        b.box((.065,y,1.466),(.021,.079,.069),'iron')
        b.line([(.06,y,1.47),(.093,y,1.47),(.093,y+.112,1.529)],.012,'brass')
        for side in (-1,1):
            b.box((.154,y+.431*side,.865),(.126,.073,.059),'post')
            b.beam((.183,y+.431*side,.886),(.028,y+.431*side,.67),.052,'post')
            for k in range(8):
                dy=y+.431*side+u(-.046,.046)
                ll=u(.049,.464)
                b.add([(.027,dy,.874),(.027,dy+.024,.874),(.027,dy+.015,.88-ll),(.027,dy+.011,.88-ll-.012)],[(0,1,2,3)],'scum')

    for j,y in enumerate((3.229,8.253,14.605)):
        z=1.616
        x=.172
        b.box((x,y,z),(.141,.217,.386),'iron')
        b.box((x+.076,y,z),(.022,.196,.358),'aqua' if j else 'oxide')
        b.box((x+.091,y,z+.03),(.018,.137,.25),'ink')
        b.box((x+.109,y,z+.063),(.023,.098,.099),'glaze')
        b.rod((x+.107,y,z+.063),(x+.139,y,z+.063),.023,'iron',12)
        b.box((x+.14,y+.008,z+.067),(.041,.067,.024),'brass',(.752,0,0))
        b.line([(.201,y+.057,1.79),(.183,y+.076,2.152),(.117,y+.117,2.394),(.117,y+.145,2.485)],.017,'iron',7)
        for k in (-1,1):
            for v in (-1,1):
                b.rod((x+.084,y+k*.087,z+v*.154),(x+.092,y+k*.087,z+v*.154),.007,'zinc',6)
    # Three slack lines of rubber-insulated cable below the fascia.
    for lo,hi,x,z in ((.72,3.19,.185,2.441),(4.88,6.526,.234,2.416),(7.854,9.62,.236,2.443),(11.35,14.62,.165,2.417)):
        b.line([(x+.037*sin(t*pi),lo+t*(hi-lo),z-.049*(hi-lo)*sin(t*pi)) for t in [k/16 for k in range(17)]],.0087,'coal')
    for y in (-.75,4.65):
        b.box((.065,y,2.258),(.13,.397,.269),'iron')
        b.box((.29,y,2.401),(.294,.469,.023),'oxide',(0,.068,0))
        for z in (2.157,2.367):
            b.box((.334,y,z),(.021,.406,.012),'iron')
        for s in (-1,1):
            b.rod((.337,y+s*.165,2.157),(.337,y+s*.165,2.367),.01,'brass')
    b.finish()

def storage_sign_details():
    b=Batch('Weathered lintel',(X,0,G))
    for y in (-4.785,-2.08,1.42,4.54,7.526,10.58,13.55,16.66,20.878):
        half=1.831 if y==4.54 else .805 if y in (-4.785,10.58,13.55) else .602
        for i in range(27 if y==4.54 else 9):
            start=y+u(-.87,.87)*half
            end=start+u(.031,.21)
            h=2.74+u(-.114,.113)
            b.add([(.135,start,h),(.135,end,h-.004),(.135,end-.034,h-.006),(.135,start+.014,h-.003)],[(0,1,2,3)],pick(('pine','tar','rust')))
        for s in (-1,1):
            b.box((.099,y+half*s,2.744),(.076,.023,.281),'post')
            b.box((.032,y+half*s,2.749),(.11,.067,.328),'tar')
            for h in (2.674,2.793):
                b.rod((.13,y+half*s,h),(.144,y+half*s,h),.009,'brass',6)
    b.finish()

def rope_pile(b,x,y,z):
    # Salvaged coir warp, lashed once, two loops spilling over the gunwale.
    for i in range(9):
        a=u(-.051,.047)
        h=u(-.005,.006)
        m=pick(('twine','khaki','flax'))
        def loop(k):
            t=tau*k/29
            r=1+.094*cos(t*3+i*1.173)+.074*sin(t*2-i)
            return (x+.206*r*cos(t)+a,y+.103*r*sin(t)+.022*cos(t+3*i),z+i*.017+.008*sin(2*t+i*.546)+h)
        b.line([loop(k) for k in range(30)],.012,m,6)
    for i in range(4):
        b.line([(x-.111+i*.008,y-.084+.054*cos(tau*k/15),z+.076+.094*sin(tau*k/15)) for k in range(16)],.005,'iron')
    b.line([(.15,.042,z+.163),(.209,0,z+.138),(.184,-.109,z+.119),(.116,-.167,z+.104),
            (.032,-.208,z+.109),(-.037,-.232,z+.088),(-.06,-.241,z+.047),(-.035,-.225,z-.084),
            (.02,-.212,z-.123),(.117,-.251,z-.103),(.13,-.249,z-.033),(.162,-.227,z+.019),(.19,-.139,z+.077),(.057,.034,z+.063)],.011,'twine',7)
    for i in range(3):
        b.line([(-.061+.011*cos(tau*j/9),-.231+.011*sin(tau*j/9),z+.012+i*.008) for j in range(10)],.004,'jade',4)
    for x0,y0 in ((.114,-.067),(-.11,.037)):
        b.lathe((x0,y0,z+.15),[(0,.019),(.012,.036),(.031,.051),(.073,.052),(.09,.042),(.104,.021)],'oilskin',12,(.217,0,.22))
        b.rod((x0,y0-.017,z+.083),(x0,y0-.027,z+.121),.014,'tar')
        b.rod((x0,y0-.017,z+.106),(x0,y0-.032,z+.143),.006,'twine')

def salvage():
    # Legible below the lip of the near slab. The two boxes do not quite match.
    x=-2.249; y=.779
    for k in range(2):
        crate(x+.017*k,y+.019*k,G+.236*k,.616,.386,.238,rad(84+8*k),38+k,k==1,True)
    b=Batch('Coir and cork',(x+.017,y+.019,G+.236),rad(92))
    rope_pile(b,0,0,.189)
    b.finish()
    # Twist a few turns of cord around the lugs of the returned meat safe.
    b=Batch('Fixing twine')
    for j,(x,y,h) in enumerate(((CX1-.041,CY0+.048,1.315),(CX1-.041,2.20,1.771))):
        pts=[]
        for k in range(71):
            f=k/70
            angle=tau*f*7
            pts.append((x+.031*cos(angle),y+.031*sin(angle),h+f*.065+.007*cos(angle*2+f*5)))
        b.line(pts,.0054,'twine',5)
        b.line([(x+.029,y,h+.066),(x+.043,y-.007,h+.047),(x+.031,y-.012,h+.012),
                (x+.031,y-.031,h+.004),(x+.046,y-.045,h+.009),(x+.048,y-.042,h+.026),(x+.029,y-.011,h+.026)],.0054,'flax')
        c=Batch('Rope end',(x+.035,y-.038,h+.019))
        for k in range(2):
            c.line([(.019*k*sin(t*.611),-.012*sin(t*.624+k*3),-.019*t*(1+.18*k)) for t in range(9)],.0042,'twine')
        movement(c.finish(),0,.037,.421,.47+j,.85)
    b.finish()

def paper_lid(b,p,r,h,salt):
    # Waxed fluted paper pinched beneath a turn of string.
    x,y,z=p
    n=24
    vertices=[]
    faces=[]
    for j,(t,rr) in enumerate(((-.043,1.261),(-.023,1.091),(-.005,1.067),(.002,.934))):
        for i in range(n):
            a=i*tau/n
            c=rr*r+.008*(1-j/3)*sin(11*a)
            vertices.append((x+c*cos(a),y+c*sin(a),z+h+t+.006*(1-j/3)*sin(5*a+salt)))
            if j:
                u=(j-1)*n+i;v=(j-1)*n+(i+1)%n
                faces.append((u,v,v+n,u+n))
    faces.append(tuple(range(3*n,n*4)))
    b.add(vertices,faces,'flax' if salt%2 else 'paper',True)
    b.lathe((x,y,z+h-.024),[(0,r*1.116),(.003,r*1.116)],'twine',n,caps=False)

def tag(b,y,z,tile,angle,tint):
    x=.18
    height=.05
    width=.086
    b.box((x,y,z),(.004,width,height),tint,(angle,0,0))
    pts=[]
    for s,t in ((0,0),(1,0),(1,1),(0,1)):
        yy=(s-.5)*(width-.005); zz=(t-.5)*(height-.001)
        pts.append((.1826,y+yy*cos(angle)-zz*sin(angle),z+zz*cos(angle)+yy*sin(angle)))
    ink_uv(b,tile,[(0,1),(1,1),(1,0),(0,0)])
    b.add(pts,[(0,1,2,3)],'stationery')
    b.rod((.177,y,z+.015),(.187,y,z+.015),.004,'brass',6)

def rack_repair():
    for j,(x,y) in enumerate(SHELF_CENTRES[:2]):
        a=rad((3,-6)[j])
        b=Batch('Salvaged rack',(x,y,G),a)
        for k in (-1,1):
            y0=k*.847
            b.box((.124,y0,2.003),(.062,.056,.017),'oxide')
            for i in range(3):
                h=.934+i*.369
                b.box((.154,y0,h-.047),(.009,.049,.109),'iron')
                b.box((.162,y0-.049*k,h-.024),(.009,.113,.044),'oxide')
                for a0 in (0,1):
                    b.rod((.162,y0-a0*k*.034,h-.027),(.172,y0-a0*k*.034,h-.027),.007,'zinc',6)
                b.beam((.122,y0-.036*k,h-.184),(.126,y0-.202*k,h-.05),.023,'pine' if i else 'aqua')
                # Small scars at the bottle stop, rust under screw heads.
                for m in range(16):
                    cy=y0*u(.111,.893)
                    z=h+u(-.013,.019)
                    b.add([(.179,cy,z),(.179,cy+.021,z-.002),(.179,cy+.034,z+.0004),
                           (.179,cy+.014,z+.002)],[(0,1,2,3)],pick(('pine','ash','oxide')))
        b.finish()

def pickling_glass():
    for key in ('amber','green','jar'):
        m=M[key]
        nt=m.node_tree
        b=craft.principled(m)
        b.inputs['IOR'].default_value=1.48
        b.inputs['Transmission Weight'].default_value=.213
        b.inputs['Coat Weight'].default_value=.53
        b.inputs['Coat Roughness'].default_value=.103
        b.inputs['Base Color'].default_value=tuple(.604*c for c in b.inputs['Base Color'].default_value[:3])+(1,)
        craft.vary(m,hue=.029,value=.271,rough=.153,scale=16)
        n=craft._noise(nt,64,2)
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.381
        bump.inputs['Distance'].default_value=.00021
        nt.links.new(n.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],b.inputs['Normal'])

def basin():
    # Enamel basin where the overnight water runs off. A polar grid carries
    # two sets of ripples timed to the drops on the edge of the counter.
    mat('buttermilk',(.556,.583,.467),.277,.117,'wet')
    mat('rinse',(.254,.32,.297),.087,.18)
    b=craft.principled(M['rinse'])
    b.inputs['IOR'].default_value=1.333
    b.inputs['Transmission Weight'].default_value=.32
    b.inputs['Coat Weight'].default_value=.36
    pos=(-2.017,.121,G)
    c=Batch('Enamel washbowl',pos)
    c.lathe((0,0,0),[(0,.112),(.007,.12),(.017,.128),(.041,.143),(.117,.18),(.124,.187),
                      (.129,.188),(.134,.182),(.123,.173),(.04,.136),(.016,.111)],'buttermilk',48)
    c.lathe((0,0,0),[(.121,.185),(.126,.19),(.133,.187),(.135,.18),(.131,.175)],'blue',48,caps=False)
    c.lathe((0,0,0),[(.002,.114),(.006,.122),(.01,.124)],'iron',39,caps=False)
    for k in range(17):
        a=u(-2.59,1.54)
        for i in range(R.randint(2,5)):
            t=a+u(-.078,.078)
            c.box((.1884*cos(t),.1884*sin(t),u(.123,.131)),(.004,u(.004,.011),u(.002,.008)),pick(('oxide','iron','glaze')),t)
    c.finish()
    # Bent timber scrub brush laid across the far lip, bristles down.
    d=Batch('Scrubbing brush',(-2.037,.242,G+.135),rad(11))
    prism(d,oval(.317,.062,.029),0,.027,'pine')
    prism(d,oval(.291,.051,.024),.026,.009,'ash')
    for i in range(19):
        for j in range(4):
            x=(i-9)*.014
            y=(j-1.5)*.011
            d.rod((x,y,.001),(x+u(-.004,.005),y+u(-.006,.005),u(-.032,-.024)),u(.004,.006),pick(('khaki','twine','flax')),5)
    d.finish()
    b=Batch('Basin surface',(-2.017,.121,G+.067))
    vs=[(0,0,0)]
    f=[]
    n=45
    for j in range(1,19):
        r=.151*j/18
        for k in range(n):
            vs.append((r*cos(tau*k/n),r*sin(tau*k/n),.002 if j==18 else 0))
            q=1+(j-1)*n+k
            p=1+(j-1)*n+(k+1)%n
            if j==1: f.append((0,q,p))
            else: f.append((q-n,q,p,p-n))
    b.add(vs,f,'rinse',True)
    o=b.finish()
    o.shape_key_add(name='BANK_Meniscus')
    keys=o.data.shape_keys
    keys.name='BANK_Washwater'
    keys.use_relative=False
    for frame in range(-2,125,2):
        k=o.shape_key_add(name='BANK_Ring_%d'%(frame+2),from_mix=False)
        k.interpolation='KEY_CATMULL_ROM'
        data=[]
        for x,y,z in vs:
            h=z
            for dx,dy,cycle,phase in ((.013,-.109,38,12),(.014,-.081,73,6)):
                t=(frame+phase-9)%cycle
                r=sqrt((x-dx)**2+(y-dy)**2)
                v=r-.014*t
                if t<22: h+=.00536*cos(157*v)*exp(-(v/.058)**2-t*.103)
            data.extend((x,y,h))
        k.data.foreach_set('co',data)
        keys.eval_time=k.frame
        keys.keyframe_insert('eval_time',frame=frame)
    for fc in keys.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'

def slush_and_rims(w,l,h,location,angle,idx,fines):
    # The wet remains in between the large chips. Use a separate seed so the
    # arrangement of the fish does not change when the spatter is edited.
    rnd=Random(SEED+500+idx)
    v=rnd.uniform
    b=Batch('Chafed enamel',location,angle)
    for k in range(FINE_ICE_PER_BOX[idx]):
        x=v(-w*.5+.038,w*.5-.036)
        y=v(-l*.5+.035,l*.5-.035)
        lift=.016*exp(-((x+.051)/.207)**2)
        # Ice piled against the fish flanks, tapering under them.
        z=h-.003+lift+v(-.008,.017)
        if k%3:
            x=(1 if k%4 else -1)*v(.222,w*.5-.019)
            z=h+.01+v(-.015,.013)+.008*sin(29*y+idx)
        if abs(y)>l*.412: z-=.015
        fines.append(b.w((x,y,z)))
    # Surface tension traps beads under chipped, rolled lips.
    for k in range(19 if idx<3 else 7):
        y=v(-l/2+.081,l/2-.084)
        z=h-.01
        x=w/2-.003
        scale=v(.23,.762)
        dribble(b,x,y,z,scale)
    for k in range(26 if idx<3 else 14):
        x=w/2
        y=v(-l*.397,l*.39)
        z=h-v(.004,.011)
        d=v(.004,.041)
        b.add([(x+.001,y,z),(x+.0019,y+.41*d,z+.0017),(x+.002,y+d,z+.0008),
               (x-.002,y+d*.78,z-.0037),(x-.005,y+.58*d,z-v(.005,.012)),
               (x-.004,y+.32*d,z-.006)],[(0,1,2,3,4,5)],'oxide' if k%4 else 'iron')
    for side in (-1,1):
        # Riveted grab bars on the older boxes.
        if idx in (0,1,3):
            for t in (-1,1):
                y=side*l/2
                b.box((t*.083,y,h-.027),(.032,.009,.042),'zinc')
                for zz in (-.014,-.038):
                    b.rod((t*.083,y+side*.002,h+zz),(t*.083,y+side*.008,h+zz),.0048,'brass',7)
            b.rod((-.044,side*(l/2+.027),h-.015),(.044,side*(l/2+.027),h-.015),.007,'iron',8)
    b.finish()

def hand_stamps():
    # A lifting corner and the remnant of stencilled paint on an old metal strip.
    x,y,w,l,h,ang,_=STALLS[0]
    baseboard=Batch('',(x,y,G+h),rad(ang))
    b=Batch('Dock stamp',baseboard.w((w/2-.058,.504,-.142)),rad(ang+90))
    b.box((0,0,0),(.36,.006,.081),'zinc',(0,.031,0))
    b.box((0,-.0031,0),(.317,.002,.067),'ink',(0,.031,0))
    b.text('NP   271',(0,-.005,0),.054,'letters',scale=1.124)
    for s in (-1,1):
        b.rod((.164*s,-.002,0),(.164*s,-.009,0),.008,'brass',7)
    b.finish()
    for i in range(2):
        b=Batch('Gripping tape',baseboard.w((w/2-.063,-.926+i*1.902,-.149)),rad(ang+90))
        b.box((0,-.005,0),(.054,.003,.104),'khaki',(0,.166,0))
        b.rod((.004,-.007,0),(.004,-.013,0),.013,'oxide')
        b.finish()

def lashings():
    # Small locking collars and the intermittent remains of a painted height mark.
    x=CX1-.041
    b=Batch('Locking ferrules')
    for i,y in enumerate((CY0+.048,2.2,CY1-.048)):
        for z in (1.908,2.733,3.028):
            b.rod((x-.023,y,z),(x+.034,y,z),.013,'iron',10)
            b.rod((x+.031,y,z),(x+.038,y,z),.009,'brass',6)
            b.box((x+.038,y,z),(.0015,.0027,.012),'coal',(.724,0,0))
            for t in (-.031,.031):
                b.lathe((x,y,z+t),[(0,.031),(.004,.033),(.006,.032)],'iron',12,caps=False)
        # Lashings pass through the metal eyes. A few frayed cut ends.
        for k in range(5):
            angle=u(-2.4,-.03)
            h=u(1.849,1.881)
            b.line([(x+.026*cos(angle-.05*t),y+.026*sin(angle-.05*t),h-.018*t) for t in range(R.randint(3,7))],.00164,'oxide',4)
        for h in (.681,.736,.793):
            for j in range(5):
                t=u(-2.531,.864)
                z=h+u(-.006,.006)
                b.line([(x+.026*cos(t+a*.06),y+.026*sin(t+a*.06),z+.0004*a) for a in range(7)],.0019,'cream',4)
    b.finish()

def sea_salt():
    # Splashed salt at the feet of the near standards, scabs and chalk tally marks.
    x,y,w,l,h,ang,_=STALLS[0]
    b=Batch('Four boxes paid',(x,y,h+G),rad(ang))
    for base_y,count in ((-.658,4),(.17,2),(1.06,3)):
        for k in range(count):
            cy=base_y+.014*k+u(-.003,.003)
            b.line([(w/2-.059,cy+u(.001,.012),u(-.139,-.117)),(w/2-.059,cy,-.151),(w/2-.059,cy-u(.001,.011),u(-.182,-.169))],u(.00132,.0021),'putty',4)
        if count==4: b.line([(w/2-.058,base_y-.01,-.165),(w/2-.058,base_y+.063,-.136)],.00147,'putty',4)
    # Two bent repair straps round the broken end of the first box rail.
    for y0 in (-1.22,.979):
        b.box((w/2-.054,y0,-.154),(.012,.034,.111),'oxide')
        for k in (-.037,.037):
            b.rod((w/2-.048,y0,-.154+k),(w/2-.039,y0,-.154+k),.009,'zinc',7)
            b.box((w/2-.039,y0,-.154+k),(.002,.014,.002),'iron',(.7,0,0))
    b.finish()


def washday():
    # Soap chips and suds, a cord to hang the scrubbing brush by, a short
    # handled dipper in the pail. Keep a clear landing spot for both drips.
    mat('carbolic',(.723,.464,.181),.32,.025,'wet')
    mat('suds',(.73,.771,.738),.184,.111)
    mat('film',(.45,.553,.584),.097,.38)
    p=craft.principled(M['film'])
    p.inputs['Coat Weight'].default_value=.73
    p.inputs['Coat Roughness'].default_value=.049
    rnd=Random(SEED+227)
    v=rnd.uniform
    a=Batch('Hand soap',(-2.037,.242,G+.135),rad(11))
    for x in (-.123,.119):
        a.lathe((x,0,.034),[(0,.009),(.003,.009),(.004,.006)],'oxide',9)
        a.rod((x-.005,0,.038),(x+.003,0,.038),.0016,'iron',5)
    # Well used bar with radiused edges and thumb hollow.
    x=.019
    rings=[]
    for w,h,z in ((.076,.037,.034),(.087,.044,.038),(.088,.046,.052),(.082,.043,.056),(.054,.026,.057)):
        rings.append([(x+xx,yy,z+v(-.0012,.0012)) for xx,yy in oval(w,h,h*.421,3)])
    n=len(rings[0])
    f=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(4) for i in range(n)]
    f.append(tuple(range(4*n,5*n)))
    a.add(sum(rings,[]),f,'carbolic',True)
    a.line([(-.12,0,.039),(-.147,-.015,.041),(-.179,-.024,.024),(-.186,-.021,-.012),
            (-.182,-.019,-.057),(-.154,-.034,-.063),(-.141,-.042,-.034),(-.144,-.036,.013),
            (-.133,-.024,.037),(-.124,.003,.038)],.0031,'twine',5)
    for j in range(13):
        x=v(-.118,.105)
        y=v(-.021,.023)
        a.line([(x,y,.0356),(x+v(.009,.042),y+v(-.004,.005),.0358)],v(.0006,.0017),'post',4)
    a.finish()
    b=Batch('Soap film',(-2.017,.121,G+.067))
    for j in range(8):
        t0=(-.085,.271,.45,1.254,1.47,1.843,2.82,-2.271)[j]
        for k in range(13 if j in (1,4,6) else 7):
            t=t0+v(-.26,.25)
            rad0=.146-v(.002,.028 if k%4 else .049)
            r=v(.002,.0095) if k%4 else v(.003,.013)
            x,y=rad0*cos(t),rad0*sin(t)
            b.lathe((x,y,-.0012),[(0,r),(.32*r,.886*r),(.59*r,.55*r)],'film' if k%3 else 'suds',7)
            if k%3==0:
                b.line([(x+r*.811*cos(i*.53),y+r*.811*sin(i*.53),r*.38) for i in range(4)],.00087,'suds',4)
    film=b.finish()
    for i in range(-4,130,3):
        film.rotation_euler.z=.045*sin(i*.137)+.0038*i
        film.location.y=.121+.0034*sin(.33*i)
        film.keyframe_insert('rotation_euler',index=2,frame=i)
        film.keyframe_insert('location',index=1,frame=i)
    c=Batch('Bailer',(-2.69,.485,G))
    c.lathe((0,0,.174),[(0,.12),(.012,.119)],'rinse',22)
    c.line([(.039,.063,.155),(.087,.049,.337),(.136,.034,.498)],.012,'zinc',9)
    c.lathe((.114,.041,.418),[(-.053,.021),(-.046,.026),(.089,.021),(.095,.016)],'rust',10,(.091,.294,0))
    c.lathe((.114,.041,.418),[(-.046,.027),(-.035,.027)],'zinc',11,(.091,.294,0))
    c.line([(.14,.037,.485),(.155,.032,.517),(.138,.027,.537),(.116,.031,.53),(.109,.035,.502),(.119,.038,.489)],.0031,'flax',5)
    c.lathe((.039,.063,.147),[(0,.046),(.029,.063),(.063,.067),(.068,.071),(.062,.061),(.018,.044)],'glaze',16,(.203,.382,0))
    c.finish()
    # Parcel tags double as receipts and form a light flap in front of
    # the upper box under the hanging cloth.
    d=Batch('Salvage docket',(-2.232,.798,G+.236),rad(92))
    d.box((-.121,-.196,.141),(.099,.003,.123),'paper',(0,.18,0))
    for i in range(6):
        d.box((-.122+.003*i,-.198,.177-.014*i),(v(.045,.078),.0009,.003),'ink',(0,.18,0))
    d.rod((-.131,-.19,.187),(-.131,-.202,.187),.0055,'oxide')
    # Split grain along the broken cleat, clustered below each strap.
    for k in range(4):
        t=.055+.046*k
        d.beam((t,-.196,.21),(t+.07,-.208,.226),.007,'ash',.003)
    d.finish()
    b=Batch('Weighing pegs',(-2.249,.779,G),rad(84))
    b.box((-.087,-.194,.097),(.156,.004,.071),'ochre',(0,.047,0))
    b.text('NET  3',(-.087,-.197,.096),.037,'ink')
    for x in (-.153,-.022):
        b.rod((x,-.194,.097),(x,-.202,.097),.005,'zinc',7)
    b.finish()


def notices():
    # Two generations of paper, clipped differently. The curing price is
    # suspended from the steel rod by a string, free to turn as a whole.
    mat('manilla',(.601,.41,.224),.718,0,'salt')
    mat('newsprint',(.684,.629,.493),.709,0,'tin')
    def notice(p,a,i):
        b=Batch('Handbill',p,a)
        w=(.097,.129)[i]
        length=(.123,.15)[i]
        dz=.062 if not i else .008
        if not i:
            b.line([(0,-.006,-.076),(.006,.019,-.002),(.003,.013,.014),(0,0,.021),(-.003,-.016,.014),(-.002,-.018,-.013),(0,-.005,-.076)],.0021,'twine',5)
        else:
            b.rod((0,.016,-.015),(0,-.007,-.015),.0055,'brass',9)
            b.box((-.007,.003,-.071),(.12,.002,.119),'flax',(0,-.101,0))
        b.box((0,0,-dz-length/2),(w,.002,length),'newsprint' if not i else 'manilla')
        b.box((0,-.001,-dz-.024),(w-.008,.0006,.0024),'rust')
        b.box((0,-.001,-dz-length+.019),(w-.01,.0006,.0024),'ink')
        b.lathe((0,-.002,-dz-.009),[(0,.006),(.001,.007),(.002,.0045)],'oxide',9,(pi/2,0,0))
        b.rod((0,-.004,-dz-.009),(0,-.006,-dz-.009),.0034,'iron',7)
        for j in range(6):
            x=.039*sin(42*j)
            b.add([(x,-.0014,-dz-length),(x+.007,-.0015,-dz-length),(x+.003,-.0016,-dz-length-.004-.003*sin(j))],[(0,1,2)],'khaki')
        text=[]
        for msg,d,size in ([('KIPPERS',.039,.019),('24p',.07,.041),('PAIR',.093,.012)] if not i else [('NOTICE',.041,.026),('BUYERS',.068,.019),('ONLY',.088,.022),('N. PIER',.115,.012)]):
            o=lettering(msg,(0,-.0025,-dz-d),size,'ink' if d!=.07 else 'rust',0,slant=.153 if d==.07 else 0,scale=.836)
            text.append(o)
        ob=b.finish()
        for o in text: o.parent=ob
        movement(ob,0,-.087,.196 if not i else -.284,4.9*i+.64,1.2)
        movement(ob,1,.069 if not i else -.133,.138 if not i else .02,i+.82,.919)
        if not i: movement(ob,2,a,.289,.43,.703)
    notice(V((-3.324,2.095,1.961)).lerp(V((CX1-.032,2.2,1.942)),.423),.357,0)
    rack=Batch('',(*SHELF_CENTRES[0],G),rad(3))
    notice(rack.w((.17,.85,1.276)),rad(93),1)


def build():
    global col
    R.seed(SEED)
    col=bpy.data.collections.new('BANK')
    bpy.context.scene.collection.children.link(col)
    palette()
    print_sheet()
    antiquing()
    packing_light()
    building()
    behind_glass()
    canopy()
    stalls()

    mat('wrack',(.128,.152,.025),.172,.08,'wet')
    mat('dulse',(.198,.025,.029),.145,.035,'wet')
    mat('olive',(.384,.288,.041),.21,.05,'wet')
    food_materials()
    fish_skin()
    wet_goods()
    R.seed(SEED+1)
    spill=tackle()

    pickling_glass()
    R.seed(SEED+2)
    extra_stock()
    shelves()
    R.seed(SEED+3)
    signs()
    R.seed(SEED+4)
    utilities()
    R.seed(SEED+5)
    hanging_tools()

    R.seed(SEED+6)
    scales()
    R.seed(SEED+7)
    crates()
    R.seed(SEED+8)
    tubs()
    R.seed(SEED+9)
    wire_cages()

    R.seed(SEED+12)
    stains()
    linen_weave()
    scuffed_front()
    wraps()

    price_cards()

    R.seed(SEED+19)
    smoked()

    R.seed(SEED+26)
    wet_counter(spill)

    R.seed(SEED+31)
    butcher_return()
    edge_drops()

    R.seed(SEED+52)
    regulator()
    details_on_wall()
    storage_sign_details()

    R.seed(SEED+61)
    salvage()

    R.seed(SEED+63)
    rack_repair()

    R.seed(SEED+74)
    basin()
    washday()

    hand_stamps()

    R.seed(SEED+107)
    lashings()
    sea_salt()
    notices()
