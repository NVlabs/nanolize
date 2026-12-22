"""The last drops | customer side. Units m, small meshes batched by assembly.
All geometry built locally. Part.frame nests rigid transforms in that assembly.
"""
import bpy, base, craft, random
from mathutils import Matrix, Vector as V, Euler
from math import pi, sin, cos, radians, sqrt, atan2, exp
from contextlib import contextmanager
# Layout constants and counts. The named locations are shared by multiple props.
SEED=91831
TOWEL_COLS=34
TOWEL_ROWS=42
FRINGES=37
FAN_RIB_STEPS=116
BROOM_TIPS=188
CUTLERY_COUNT=7
BASKET_PLATES=5
ASH_ENDS=5
PEANUT_COUNT=13
BURNS_PER_TABLE=7
SPILLS_PER_TABLE=4
BEAD_RUNS=((-0.097,.00255,19),(.069,.00326,56),(.084,.00176,80))
UMBRELLA_DROPS=(22,59,97)
BLUE_BEADS=92
PLASTIC_SCUFFS=88
TABLE_PRINTS=9
SCRAPS_PER_TABLE=55
CHOPSTICKS_PER_POT=19
PAPER_SCRAPS=12
BOTTLE_ROWS=3
BOTTLE_COLS=3
P = 'SEATS_'
TAU=pi*2
R=random.Random(SEED)
u=R.uniform
pick=R.choice
sg=(-1,1)
F=base.WALK_Z
D=base.ROAD_Z
# x,y,z of feet, angle about z (degrees), width, depth, height
LOW=(base.SEAT_FRONT[0][0]+.85,-3.39,F,-7,.88,.64,.555)
RED=(-.783,-3.767,F,16)
TIPPED=(-.778,-2.964,F,-28)
CHAIR=(2.81,-2.99,D,-131)
END_SEAT=(3.21,-1.077,D,-19)
SHOES=((-.409,-3.668,F,-31,1),(-.201,-3.513,F,23,-1),(1.759,-3.688,F,51,1),(3.306,-2.911,D,-69,-1))
LANE=(base.SEAT_SIDE[0][0]+.574,-2.04,D,4,.84,1.14,.722)
READ=(.292,-3.215,F,-16)
UMBRELLA=(2.721,-3.519,D)
CRATE=(-2.149,-3.842,F)
M={}
def tint(h):
    return tuple((int(h[i:i+2],16)/255)**2.2 for i in (0,2,4))
def material(name,hexcode,rough=.44,metal=0,grain=None,dirt=0,trans=0,coat=0):
    m=M[name]=bpy.data.materials.new(P+name)
    m.diffuse_color=(*tint(hexcode),1)
    p=craft.principled(m)
    nt=m.node_tree
    for k,w in [('Base Color',m.diffuse_color),('Roughness',rough),('Metallic',metal),('Transmission Weight',trans),('Coat Weight',coat),('Coat Roughness',.17),('IOR',1.333 if name in ('drops','rinse') else 1.49)]:
        p.inputs[k].default_value=w
    if grain:
        hi,sx,sy,sz,amp=grain
        mp=nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value=(sx,sy,sz)
        coords=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        wood=name in ('olive','walnut','newleg','split','jade','lacquer','elm','weather')
        if wood:
            # The long fibres deviate around knots. Warp in metres before stretching.
            bend=craft._noise(nt,11,2,coords=coords)
            off=nt.nodes.new('ShaderNodeVectorMath')
            off.operation='SCALE'
            nt.links.new(bend.outputs['Color'],off.inputs[0])
            off.inputs['Scale'].default_value=.019
            warp=nt.nodes.new('ShaderNodeVectorMath')
            warp.operation='ADD'
            nt.links.new(off.outputs[0],warp.inputs[1])
            nt.links.new(coords,warp.inputs[0])
            coords=warp.outputs[0]
        nt.links.new(coords,mp.inputs[0])
        tex=craft._noise(nt,1,3 if wood else 5,coords=mp.outputs[0],rough=.61)
        tex.inputs['Distortion'].default_value=0 if wood else .24
        fac=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',tex.outputs[0],.34),3.0,True)
        if wood:
            pores=craft._noise(nt,3.7,1.5,coords=mp.outputs[0],rough=.63)
            grain=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',pores.outputs[0],.35),3.6,True)
            fac=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',fac,.56),craft._math(nt,'MULTIPLY',grain,.44))
        nt.links.new(craft._mix_color(nt,fac,tint(hexcode),tint(hi)),p.inputs['Base Color'])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.41
        bump.inputs['Distance'].default_value=amp
        nt.links.new(fac if wood else tex.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])
        nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',fac,.28),rough-.14),p.inputs['Roughness'])
    if dirt: craft.grime(m,amount=dirt,height=.61)
    return m

def palette():
    material('lacquer','321c18',.37,0,('a45226',8,118,105,.00078),.55,coat=.11)
    material('elm','643821',.44,0,('d79549',9,129,85,.00095),.61)
    material('split','4a271d',.42,0,('ae6a3b',127,121,12,.00091),.68)
    material('jade','1e4441',.47,.06,('839b87',56,64,9,.00074),.55)
    material('olive','414721',.49,0,('9c9f65',43,59,9,.00076),.62)
    material('chalk','ded5bc',.71,0,('98998b',137,81,58,.00029))
    material('walnut','381914',.38,0,('834c2d',96,113,12,.0011),.54)
    material('newleg','955628',.46,0,('e4b366',73,88,7,.0011),.43)
    material('verm','942d20',.37,.0,('d84e2a',8,11,6,.00016),.47,coat=.18)
    material('blue','214991',.35,0,('3d79cd',25,26,18,.000091),.57,coat=.16)
    material('fade','174aca',.34,0,('61abed',61,79,49,.00016),.18)
    material('scratch','87b8eb',.56)
    material('rubbed','3d75c1',.43,0,('6c9bd5',117,84,86,.000051),coat=.08)
    material('deep','0f3284',.36)
    strand=material('strand','d5943b',.31,0,('ffdf8a',121,127,75,.00035),coat=.31)
    ps=craft.principled(strand)
    ps.inputs['Coat Roughness'].default_value=.14
    material('steep','bc6022',.137,trans=.14,coat=.34)
    material('wax','b5b2a4',.34)
    # Stippled, UV-whitened polythene at the handhold, darker where wet.
    plastic=M['blue']
    nt=plastic.node_tree
    pr=craft.principled(plastic)
    tc=nt.nodes.new('ShaderNodeTexCoord')
    vz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'],vz.inputs[0])
    height=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',vz.outputs[2],13.0),1.,clamp=True)
    pox=craft._noise(nt,673,2.1,coords=tc.outputs['Object'])
    sun=craft._noise(nt,94,3,coords=tc.outputs['Object'])
    faded=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',sun.outputs[0],.75),craft._math(nt,'MULTIPLY',pox.outputs[0],.33))
    wear=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',faded,.44,clamp=True),height)
    # UV bleaching is strongest over the upward-facing lip.
    coast=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',sun.outputs[0],.27),.33)
    wear=craft._math(nt,'ADD',wear,craft._math(nt,'MULTIPLY',height,coast))
    basecol=pr.inputs['Base Color'].links[0].from_socket
    nt.links.new(craft._mix_color(nt,wear,basecol,(.253,.462,.81)),pr.inputs['Base Color'])
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.26
    b.inputs['Distance'].default_value=.000037
    nt.links.new(pox.outputs[0],b.inputs['Height'])
    nt.links.new(pr.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    nt.links.new(b.outputs[0],pr.inputs['Normal'])
    material('shadow','102a53',.55)
    material('nickel','716e65',.34,.72,('c8c7bc',64,71,49,.00015),.22)
    material('iron','201e1d',.43,.62,('796553',25,15,11,.0014),.55)
    material('oxide','3e271e',.55,.35,('c46732',45,39,38,.0024),.48)
    material('brass','ad8142',.37,.68)
    material('bamboo','90632d',.41,0,('e9b56e',109,72,3,.00061),.33,coat=.1)
    material('rind','a7531b',.31,0,('f9a531',89,92,84,.0004),coat=.14)
    material('inkwash','3d3636',.58)
    material('reed','be823e',.48,0,('f4d689',13,51,12,.00076))
    material('glaze','f6e8ca',.23,coat=.3)
    material('rice','adc6c4',.19,coat=.42)
    material('porcelain','e2dfcb',.21,coat=.25)
    material('cobalt','24437e',.25,coat=.37)
    material('rouge','b73629',.25,coat=.34)
    material('leaf','30674a',.29,coat=.24)
    material('salt','d2aa7d',.35)
    material('cotton','847357',.81,0,('ecddb1',62,43,25,.0012))
    material('stripe','424457',.75,0,('82889c',72,88,45,.0012))
    material('flannel','74222d',.74,0,('c75853',54,65,38,.0012))
    material('rag','465448',.81,0,('91a997',71,44,56,.0014))
    material('twill','272238',.55,0,('64567a',31,16,8,.0008))
    for cloth_name in ('cotton','stripe','flannel','rag','twill'):
        mat=M[cloth_name]
        pr=craft.principled(mat)
        pr.inputs['Sheen Weight'].default_value=.19
        pr.inputs['Sheen Roughness'].default_value=.72
        # warp and weft skip, partially wetted loops
        nt=mat.node_tree
        tc=nt.nodes.new('ShaderNodeTexCoord')
        threads=[]
        for axis in ('X','Z'):
            wv=nt.nodes.new('ShaderNodeTexWave')
            wv.bands_direction=axis
            wv.inputs['Scale'].default_value=181 if axis=='X' else 143
            wv.inputs['Distortion'].default_value=1.09
            wv.inputs['Detail Scale'].default_value=2.0
            nt.links.new(tc.outputs['Object'],wv.inputs['Vector'])
            threads.append(wv.outputs[0])
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=.00026
        b.inputs['Strength'].default_value=.31
        nt.links.new(craft._math(nt,'MULTIPLY',threads[0],threads[1]),b.inputs['Height'])
        nt.links.new(pr.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
        nt.links.new(b.outputs[0],pr.inputs['Normal'])
    material('news','c5b896',.73,0,('eee7ce',27,26,19,.00044))
    material('ink','37312c',.62)
    material('rubber','282629',.63,dirt=.6)
    material('bottle','42935d',.16,trans=.75,coat=.23)
    material('amber','855828',.15,trans=.58,coat=.24)
    material('glass','dee7dd',.095,trans=.96)
    for kind in ('glass','bottle','amber'):
        m=M[kind]
        nt=m.node_tree
        sh=craft.principled(m)
        fac=nt.nodes.new('ShaderNodeLightPath')
        tr=nt.nodes.new('ShaderNodeBsdfTransparent')
        tr.inputs[0].default_value={'glass':(.89,.97,.95,1),'amber':(.79,.55,.31,1),'bottle':(.42,.86,.58,1)}[kind]
        mix=nt.nodes.new('ShaderNodeMixShader')
        if kind=='glass':
            fresnel=nt.nodes.new('ShaderNodeFresnel')
            fresnel.inputs['IOR'].default_value=1.44
            passthrough=craft._math(nt,'SUBTRACT',.71,craft._math(nt,'MULTIPLY',fresnel.outputs[0],.68))
            nt.links.new(craft._math(nt,'ADD',fac.outputs['Is Shadow Ray'],passthrough,True),mix.inputs[0])
        else:
            nt.links.new(fac.outputs['Is Shadow Ray'],mix.inputs[0])
        nt.links.new(sh.outputs[0],mix.inputs[1])
        nt.links.new(tr.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    material('drops','deefff',.037,trans=.97,coat=.26)
    material('mist','65a6db',.17,coat=.32)
    # broken refractive highlights on the edges of small hemispherical beads
    drops=M['drops']
    sh=craft.principled(drops)
    nt=drops.node_tree
    fac=nt.nodes.new('ShaderNodeFresnel')
    fac.inputs['IOR'].default_value=1.4
    nt.links.new(craft._mix_color(nt,fac.outputs[0],(.85,.96,.995),(.95,.96,.99)),sh.inputs['Base Color'])
    # Avoid the blue turning black on paths absorbed by droplet shadows.
    lp=nt.nodes.new('ShaderNodeLightPath')
    mix=nt.nodes.new('ShaderNodeMixShader')
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    nt.links.new(lp.outputs['Is Shadow Ray'],mix.inputs[0])
    nt.links.new(sh.outputs[0],mix.inputs[1])
    nt.links.new(tr.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    material('rinse','778982',.095,trans=.36)
    material('tea','b9752f',.13,trans=.43)
    material('broth','a3531a',.16,0,('e49d45',43,35,41,.00047),coat=.5)
    material('oil','671c10',.19,coat=.41)
    material('wet','462e22',.19,coat=.32)
    damp=material('damp','666360',.17,0,('454240',31,30,23,.00038))
    damp.diffuse_color=(.17,.16,.144,.4)
    craft.principled(damp).inputs['Alpha'].default_value=.42
    material('scallion','8aaf39',.3)
    material('chili','d94b13',.29)
    material('teal','127774',.26,coat=.3)
    material('ochre','e4a333',.3,coat=.26)
    material('stain','9b582f',.4)
    material('ash','696364',.78)
    material('spice','9c4430',.33,0,('bf6051',72,25,104,.00017))
    material('weather','835030',.44,0,('ba8a57',14,92,67,.00074))
    material('milk','b9af99',.28,coat=.18)
    material('track','312220',.083,coat=.17)
    craft.principled(M['track']).inputs['Alpha'].default_value=.57
    material('spilled','a84915',.13,0,('cb8723',47,39,46,.00017),coat=.45)
    material('worn_sole','433535',.55,0,('927e64',69,41,64,.00087),.36)
    material('patina','4c825a',.41,0,('7da578',107,113,76,.0005))
    material('mud','463729',.59)
    material('lime','bfaa75',.72)
    material('cord','a73626',.64,0,('eb8260',142,173,86,.00042))
    material('shell','b96f46',.48,0,('ebbe7f',67,43,31,.00043))
    material('frond','677b32',.57,0,('a69c30',61,51,78,.00054))
    material('riceball','d9c69e',.29,0,('f3e6ca',107,99,66,.00043))
    material('residue','3c1b10',.22,0,('9d4419',37,53,73,.00017))
    material('soot','525055',.76,0,('817970',73,62,37,.00034))
    material('straw','8a652d',.51,0,('d5ab69',79,26,77,.00031))
    material('sugar','b76b30',.23,coat=.3)
    material('streak','3d5a5b',.36,0,('759f94',47,26,21,.00028))
    # A hard patch of primer or rust among broader worn areas
    for key,tone,scale,cut,amt in [('jade','a56b41',26,.627,.63),('oxide','4d5251',59,.551,.71),
                                   ('nickel','804828',57,.677,.57),('verm','c98861',44,.667,.37),
                                   ('lacquer','d79d5f',52,.667,.36),('elm','3b251d',98,.681,.35),
                                   ('split','cead7e',38,.681,.56),('teal','a3bfad',65,.69,.32),
                                   ('iron','b35930',42,.623,.73),('twill','9394a3',94,.694,.23)]:
        nt=M[key].node_tree
        sh=craft.principled(M[key])
        substrate=craft._source(nt,sh.inputs['Base Color'])
        baseR=craft._source(nt,sh.inputs['Roughness'],'VALUE')
        dust=craft._noise(nt,scale,4.4,rough=.67)
        mask=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',dust.outputs[0],cut),25,clamp=True)
        mask=craft._math(nt,'MULTIPLY',mask,amt)
        nt.links.new(craft._mix_color(nt,mask,substrate,tint(tone)),sh.inputs['Base Color'])
        nt.links.new(craft._math(nt,'ADD',baseR,craft._math(nt,'MULTIPLY',mask,.24)),sh.inputs['Roughness'])
    for key in ('glaze','porcelain','rice','cobalt','rouge','glass','bottle','amber','teal','brass','tea','rubber'):
        craft.vary(M[key],hue=.008,value=.081,rough=.117,scale=13,seed=3.2)
    craft.grime(M['rubber'],amount=.32,height=.18)
    craft.grime(M['teal'],amount=.4,height=.35)
    # Thin paint at the arrises exposes wood, sometimes an older coat.
    for key,tone in [('walnut','bc8244'),('newleg','e6bf71'),('olive','ba7239'),('jade','cb8951'),('split','d89b61'),('elm','7d4927'),('lacquer','dc9452')]:
        edge=M[key+'_worn']=M[key].copy()
        edge.name=P+key+'_worn'
        nt=edge.node_tree
        pr=craft.principled(edge)
        outer=craft._source(nt,pr.inputs['Base Color'])
        fleck=craft._noise(nt,46,2.5,rough=.68)
        v=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',fleck.outputs[0],.514),18,True)
        nt.links.new(craft._mix_color(nt,v,outer,tint(tone)),pr.inputs['Base Color'])


def transf(pt=(0,0,0),rot=0):
    return Matrix.Translation(pt) @ (Euler(rot).to_matrix().to_4x4() if isinstance(rot,tuple) else Matrix.Rotation(rot,4,'Z'))
def circle(n):
    return [(cos(i*TAU/n),sin(i*TAU/n)) for i in range(n)]
def rounded(x,y,r,n):
    # half sides. counterclockwise starting along the right face
    return [(a*(x-r)+r*cos((k+i/n)*pi/2),b*(y-r)+r*sin((k+i/n)*pi/2))
            for k,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for i in range(n+1)]

class Part:
    def __init__(self,name,pos=(0,0,0),ang=0):
        self.name=P+name
        self.xyz=pos
        self.ang=ang
        self.v=[];self.f=[];self.idx=[];self.sh=[];self.mats={}
        self.T=Matrix.Identity(4)
    @contextmanager
    def frame(self,pos=(0,0,0),rot=0):
        old=self.T
        self.T=old@transf(pos,rot)
        try: yield self
        finally: self.T=old
    def add(self,v,f,m,smooth=False):
        a=len(self.v)
        self.v.extend(tuple(self.T@V(p)) for p in v)
        self.f.extend(tuple(i+a for i in q) for q in f)
        self.idx.extend([self.mats.setdefault(m,len(self.mats))]*len(f))
        self.sh.extend([smooth]*len(f))
    def done(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for key in self.mats: me.materials.append(M[key])
        me.polygons.foreach_set('material_index',self.idx)
        me.polygons.foreach_set('use_smooth',self.sh)
        me.update()
        obj=bpy.data.objects.new(self.name,me)
        COL.objects.link(obj)
        obj.location=self.xyz
        obj.rotation_euler.z=self.ang
        return obj
    def loft(self,rows,m,caps=True,smooth=True,closed=False):
        n=len(rows[0])
        fs=[]
        for j in range(len(rows)-1):
            for i in range(n):
                a=j*n+i;b=j*n+(i+1)%n
                fs.append((a,b,b+n,a+n))
        if closed:
            for i in range(n):
                a=(len(rows)-1)*n
                fs.append((a+i,a+(i+1)%n,(i+1)%n,i))
        if caps: fs.extend([tuple(reversed(range(n))),tuple(range((len(rows)-1)*n,len(rows)*n))])
        self.add([p for row in rows for p in row],fs,m,smooth)
        if caps:self.sh[-2:]=[False,False]
    def lathe(self,p,prof,m,n=24,caps=True,aspect=1,closed=False):
        if self.name in ('SEATS_sheltering','SEATS_soaking','SEATS_peanuts','SEATS_wrapped','SEATS_basin_stand','SEATS_cutlery'):
            n=max(5,int(n*.81))
        x,y,z=p;c=circle(n)
        self.loft([[(x+r*a,y+r*b*aspect,z+h) for a,b in c] for r,h in prof],m,caps,True,closed)
    def cyl(self,p,r,h,m,n=20,r2=None):
        self.lathe(p,[(r,0),(r if r2==None else r2,h)],m,n)
    def tor(self,p,r,t,m,n=24,s=6,aspect=1):
        self.lathe(p,[(r+t*a,t*b) for a,b in circle(s)],m,n,False,aspect,True)
    def ball(self,p,scale,m,n=10,s=6):
        x,y,z=scale
        self.lathe(p,[(x*cos(t),z*sin(t)) for t in [(i/s-.5)*pi*.967 for i in range(s+1)]],m,n,True,y/x)
    def box(self,p,d,m,b=.0017,r=None,n=1):
        x,y,z=(t*.5 for t in d)
        b=min(b,x*.8,y*.8,z*.8)
        if not b and not r:
            self.loft([[(p[0]+x*i,p[1]+y*j,p[2]+k*z) for i,j in ((1,1),(-1,1),(-1,-1),(1,-1))] for k in sg],m,True,False)
            return
        first=len(self.idx)
        r=min(r or b*1.2,x*.99,y*.99)
        self.loft([[(p[0]+a,p[1]+c,p[2]+h) for a,c in rounded(x-w,y-w,max(r-w,b*.1),n)]
                   for h,w in ((-z,b),(-z+b,0),(z-b,0),(z,b))],m,True,n>1)
        if m+'_worn' in M and max(d)>.12 and b>=.00135:
            count=4*(n+1)
            rubbed=self.mats.setdefault(m+'_worn',len(self.mats))
            for j in range(3*count):
                if j//count!=1 or j%(n+1)<n:self.idx[first+j]=rubbed
    def rod(self,a,b,r,m,n=9,r2=None):
        self.pipe([a,b],[r,r if r2==None else r2],m,n)
    def pipe(self,path,rs,m,n=7,caps=True):
        if self.name in ('SEATS_sheltering','SEATS_peanuts','SEATS_soaking','SEATS_basin_stand','SEATS_cutlery'):
            n=max(4,int(n*.86))
        path=list(map(V,path));c=circle(n)
        rows=[];prev=None
        for i,p in enumerate(path):
            d=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
            a=(prev-d*d.dot(prev)).normalized() if prev!=None else d.orthogonal().normalized()
            b=d.cross(a);prev=a
            r=rs[i] if type(rs) in (list,tuple) else rs
            rows.append([p+r*(a*x+b*y) for x,y in c])
        self.loft(rows,m,caps)
    def blot(self,p,rx,ry,m,n=15,chaos=.31):
        x,y,z=p
        ring=[]
        for a,b in circle(n):
            f=u(1-chaos,1+chaos)
            ring.append((x+rx*a*f,y+ry*b*f,z))
        self.add(ring,[tuple(range(n))],m)

# injection-moulded stool.  No rim projects above the contact plane.
def blue_stool():
    x,y,h=base.STOOL
    A=base.STOOL_WIDTH/2
    H=h-F
    o=Part('leak_stool',(x,y,h),radians(base.STOOL_DEG))
    def shell(profile,m):
        o.loft([[(a,b,z) for a,b in rounded(r,r,.037+(r-A),12)] for r,z in profile],m,False,True,True)
    shell([(A-.001,-.064),(A,-.062),(A-.0014,-.018),(A-.0018,-.011),(A-.0035,-.006),(A-.006,-.0032),(A-.010,-.0011),(A-.013,0),
           (A-.013,-.006),(A-.009,-.012),(A-.007,-.024),(A-.006,-.064)],'blue')
    # separate cap with rounded lip and mould tooling witness lines
    o.box((0,0,-.0039),(.2745,.2745,.0078),'blue',.00032,.024,16)
    shell([(A-.015,-.00034),(A-.013,-.00031),(A-.0131,.000014),(A-.0137,.000044),(A-.0146,.000003)],'rubbed')
    shell([(A-.0128,-.00021),(A-.01245,-.00018),(A-.01244,-.000101),(A-.01267,-.000038)],'deep')
    shell([(A-.0001,-.061),(A+.00085,-.060),(A+.00087,-.0588),(A,-.0584)],'fade')
    shell([(A-.0008,-.048),(A+.00012,-.0475),(A+.0002,-.0465),(A-.0005,-.0461)],'blue')
    # broad arched skirts tie the four L-section legs
    for k in range(4):
        with o.frame(rot=k*pi/2):
            rows=[]
            for i in range(29):
                t=i/14-1
                z=-.101-.064*(1-sqrt(max(0,1-t*t)))
                rows.append([(.107*t,b+.092*(c+.056),c) for b,c in [(-.147,z+.002),(-.143,z),(-.14,z+.002),(-.14,-.053),(-.147,-.053),(-.148,z+.007)]])
            o.loft(rows,'blue')
            o.pipe([p[0] for p in rows],.002,'fade',7)
            # mould symbol and worn dash below cap
            for s in sg:
                o.rod((.081*s,-.149,-.071),(.081*s,-.152,-.11),.0021,'blue',7)
            # pressed oval reinforcing detail
            for i in (0,1):
                path=[(.042*a,-.1504+.00097*b,-.081+(.0105-i*.0033)*b) for a,b in circle(46)]
                o.pipe(path+[path[0]],.00135 if not i else .00084,'blue' if not i else 'deep',6)
            for i in range(11):
                x=(i-5)*.0055
                d=.0035+.002*sin(i*.58)
                o.rod((x,-.1504,-.081-d),(x,-.1504,-.081+d),.0009,'blue',6)
            # rounded, flaring shell leg (front right)
            section=[(.069,-.149),(.09,-.15),(.116,-.15),(.129,-.148),(.14,-.142),(.147,-.131),(.15,-.116),(.15,-.09),(.149,-.069),
                     (.147,-.067),(.143,-.067),(.142,-.072),(.143,-.111),(.14,-.126),(.134,-.135),(.123,-.141),(.111,-.143),(.071,-.142),(.067,-.144),(.067,-.147)]
            def cross(z,g):
                t=(-z-.062)/(H-.062)
                return [(.15+.038*t+(a-.15)*g,-.15-.038*t+(b+.15)*g,z) for a,b in section]
            o.loft([cross(z,q) for z,q in [(-H-.0007,.55),(-H+.008,.57),(-H+.012,.50),(-H+.125,.52),(-.227,.61),(-.16,.72),(-.119,.92),(-.081,1.1),(-.057,1.16)]],'blue')
            o.loft([cross(-H+.011,.564),cross(-H+.013,.568),cross(-H+.016,.515)],'shadow')
            for j in (1,6):
                rib=[]
                for z,q in [(-H+.012,.50),(-H+.125,.52),(-.227,.61),(-.16,.72),(-.119,.92),(-.081,1.1),(-.062,1.08)]:
                    p=cross(z,q)[j]
                    rib.append(p)
                o.pipe(rib,.00113,'blue',7)
            o.rod((.177,-.156,-H+.03),(.144,-.101,-.094),.004,'blue')
            o.rod((.155,-.178,-H+.025),(.095,-.144,-.094),.0034,'blue')
            # low foot bar with bevelled rail
            o.box((0,-.167,-H+.132),(.329,.017,.037),'blue',.0035,.007,4)
            o.box((0,-.174,-H+.141),(.313,.005,.008),'fade',.001)
            for i in range(25):
                xp=u(-.12,.12);zp=u(-.057,-.016)
                yp=-A+.0014*(zp+.062)/.044
                o.ball((xp,yp-.00015,zp),(u(.00034,.0017),.00033,u(.0007,.0035)),pick(['blue','fade','shadow']),7,4)
            for i in range(11):
                # larger beads creeping down sides
                px=u(-.114,.114);z=u(-.056,-.018);rad=u(.0006,.0029)
                o.ball((px,-A+.0014*(z+.062)/.044,z),(rad,.78*rad,rad*u(1,1.9)),'drops',11,6)
    # Short tapered scratches, scratches beyond enamel foot visible through corners in S3
    for i in range(PLASTIC_SCUFFS):
        s=pick(sg);x=u(-.122,.122);y=s*u(.118,.136)
        if i%3==1:x,y=y,x
        with o.frame((x,y,.000041),u(-1.1,1.1)):
            r=u(.001,.011);w=u(.00004,.00041)
            o.add([(-r,0,0),(-r*.27,w,0),(r*.6,w*.64,0),(r,0,0),(r*.25,-.7*w,0),(-.31*r,-w,0)],[(5,4,3,2,1,0)],pick(['scratch','fade','shadow','fade']))
    for i in range(BLUE_BEADS):
        # condensed droplets spaced off the ceramic foot
        x=u(-.129,.129);y=pick(sg)*u(.121,.133)
        if i%3==1:x,y=y,x
        r=.00038+.00255*R.random()**2
        o.lathe((x,y,.00003),[(r*.75,-.00011),(r,0),(.97*r,r*.23),(.78*r,r*.50),(.51*r,r*.66),(.17*r,r*.72)],'drops',14,True,u(.82,1.24))
    mould_wear(o)
    corner_beads(o)
    o.done()

def mould_wear(o):
    # rubbed whitening at front lip and leg contact zones, no texture decals
    rng=random.Random(SEED+99)
    for k in range(2):
        with o.frame(rot=k*pi/2):
            for i in range(34):
                x=rng.uniform(-.109,.109)
                z=rng.choice([-.057,-.064,-.021])+rng.uniform(-.003,.002)
                y=-.15+.0014*(z+.062)/.044
                w=rng.uniform(.001,.012)
                o.pipe([(x-w,y,z),(x,y-.00027,z+.0003),(x+w*.4,y,z+.00087)], [.00011,.00043,.00012],rng.choice(['rubbed','deep','fade']),5)
            for s in sg:
                for j in range(49):
                    z=rng.uniform(-.41,-.117)
                    t=(-z-.062)/.378
                    y=-.15-.038*t
                    x=s*(.116+.057*t+rng.uniform(-.016,.009))
                    w=rng.uniform(.00071,.0036)
                    o.add([(x-w,y,z),(x-w*.39,y-.00027,z+.0014),(x+w,y,z+.0016),(x+.001,y-.00024,z-.00045)],[(3,2,1,0)],rng.choice(['rubbed','fade','deep']))
            # dried shoe rub on rail
            for j in range(14):
                x=rng.uniform(-.128,.128)
                w=rng.uniform(.003,.017)
                z=rng.uniform(-.317,-.304)
                o.add([(x-w,-.17562,z),(x,-.17556,z+.00067),(x+w,-.17567,z+.00037)],[(2,1,0)],rng.choice(['rubbed','deep','fade']))
    # shallow pressed grain and chalk tracing the worn lip at near corners
    for s,y in [(-1,-.091),(1,-.048)]:
        for j in range(12):
            x=rng.uniform(.112,.134)*s
            yy=y+rng.uniform(-.015,.013)
            rad=rng.uniform(.0023,.008)
            a=rng.uniform(0,3.5)
            pts=[(x+cos(a+i*.093)*rad,yy+sin(a+i*.093)*rad,.000031) for i in range(9)]
            o.pipe(pts,[.000011,.000021,.00008,.00012,.00008,.000076,.000053,.00003,.000011],rng.choice(['fade','rubbed','deep']),5)
        # flakes of dried soap
        for j in range(17):
            x=.1364*s+rng.uniform(-.00047,.00043)
            o.blot((x,y+rng.uniform(-.009,.008),.000057),rng.uniform(.00008,.0003),rng.uniform(.00007,.00057),rng.choice(['fade','rubbed','deep','wax']),8)

def corner_beads(o):
    # S3: grazing highlights at the two exposed corners of the seat
    rng=random.Random(SEED+1)
    def lens(x,y,r,f,ratio):
        o.lathe((x,y,.000028),[(r*.86,-.000092),(r,0),(r*.993,.071*r*f),(r*.936,.238*r*f),(.833*r,.401*r*f),(.705*r,.532*r*f),(.57*r,.62*r*f),(.317*r,.705*r*f),(.125*r,.736*r*f)],'drops',22 if r>.001 else 11,True,ratio)
    for x,y,r in [(-.1292,-.0901,.00247),(-.1197,-.088,.00167),(-.1215,-.097,.00146),(-.114,-.0918,.00084),(-.132,-.0811,.00196),
                  (.1344,-.049,.00194),(.131,-.054,.0011),(.131,-.042,.0014),(.136,-.06,.0017),(.126,-.044,.00094)]:
        lens(x,y,r,rng.uniform(.8,1.2),rng.uniform(.91,1.17))
        for i in range(4):
            a=rng.random()*TAU
            d=r+rng.uniform(.00085,.004)
            sx=x+d*cos(a)
            if abs(sx)<.1355:lens(sx,y+d*sin(a),rng.uniform(.00021,.00057),.84,1.12)
    for s,y in [(-1,-.091),(1,-.048)]:
        for i in range(41):
            x=rng.uniform(.115,.136)*s
            shade=rng.choice(['fade','mist','blue','shadow','scratch','blue'])
            rad=.00009+rng.random()**4*.00031
            o.blot((x,y+rng.uniform(-.025,.025),.000031),rad*.61,rad,shade,7)
        # faint mould texture along outer side and a short run of chipped bloom
        for i in range(27):
            x=s*rng.uniform(.13688,.1393)
            z=-.0011*max(.04,(abs(x)-.137)/.003)+.000025
            yy=y+rng.uniform(-.021,.021)
            o.pipe([(x,yy,z),(x,yy+.001,z),(x,yy+rng.uniform(.0015,.004),z)],[.000016,.000071,.000019],rng.choice(['fade','mist','shadow','fade']),5)

def nail(o,x,y,z,m=None):
    m=m or pick(['iron','oxide','nickel'])
    o.lathe((x,y,z),[(.0039,-.0008),(.004,.00035),(.0031,.0013)],m,9)
    with o.frame((x,y,z+.00135),u(.12,2.94)):
        o.box((0,0,0),(.0049,.001,.00026),'ink',0)
def bind(o,x,y,z,rad=.03):
    # steel wire looped around a split and twisted tail
    for i in range(5):
        o.tor((x,y,z+i*.004+u(-.001,.001)),rad+u(0,.002),.0019,pick(['iron','nickel','oxide']),10,4)
    o.pipe([(x+rad,y,z),(x+rad+.007,y,z+.007),(x+rad+.016,y-.01,z+.011),(x+rad+.017,y-.005,z+.018)],.002,'iron')
def footmark(o,x,y,rad=.047):
    o.blot((x,y,.0014),rad*.93,rad*u(.72,1.12),'damp',23,.17)
def wood_base(o,w,d,h,paint,repair=0):
    # furniture tenons, rail stretchers, galvanised guard cuffs
    a=w/2-.06;b=d/2-.06
    for i,(j,k) in enumerate([(1,-1),(-1,1),(-1,-1),(1,1)]):
        x,y=a*j,b*k
        o.box((x,y,(h-.019)/2),(.046,.046,h-.017),'newleg' if paint=='walnut' and i==2 else paint,.0033)
        if min(w,d)>.29: footmark(o,x,y)
        o.box((x,y,.028),(.049,.049,.057),'oxide' if i!=2 else 'iron',.002)
        o.box((x,y,.053),(.05,.05,.009),'nickel' if i==1 else 'iron')
        o.rod((x,y-.023,.034),(x,y-.026,.034),.004,'brass',7)
        for face in [0,1]:
            with o.frame((x,y,0),face*pi*.5):
                for p in range(8):
                    xc=.02*cos(97*p+19*i+267*face)
                    zc=.027+.017*sin(13*p+47*i)
                    o.add([(xc-.003,-.02462,zc+.002),(xc-.0023,-.02467,zc-.0004),
                           (xc+.001,-.02471,zc-.0015),(xc+.002,-.0247,zc+.003)],[(0,1,2,3)],'nickel' if p%2 else 'oxide')
        if i<repair:
            if .43<h<.47:
                # Re-used strip from a tin, tucked under a replaced splint.
                o.box((x+.026,y,.192),(.009,.04,.198),'jade')
                o.box((x-.002,y-.024,.193),(.038,.003,.164),'nickel',.001)
                for t in range(5):
                    q=.131+t*.031
                    o.rod((x-.008*(-1)**t,y-.026,q),(x-.008*(-1)**t,y-.029,q),.0048,'oxide',8)
                for t in range(4):
                    o.pipe([(x+dx,y+dy,.25+.004*t+.05*dx) for dx,dy in [(-.025,-.027),(.032,-.027),(.033,.025),(-.025,.025),(-.025,-.027)]],.002,'cord',5)
            else:
                o.box((x+.026,y,.192),(.008,.038,.17),'elm')
            bind(o,x+.003,y,.126,.034)
            bind(o,x+.003,y,.226,.034)
            o.rod((x+.022,y,.188),(x+.033,y,.188),.006,'oxide',7)
        for z in (h-.066,.139):
            o.rod((x,y+k*.021,z),(x,y+k*.026,z),.006,'iron',7)
            o.rod((x+j*.021,y,z+.007),(x+j*.026,y,z+.007),.0055,'brass',7)
    for j in sg:
        o.box((0,b*j,h-.067),(w-.146,.028,.076),'lacquer' if paint=='split' else paint)
        o.box((a*j,0,h-.067),(.028,d-.146,.077),paint)
        o.box((a*j,0,.171),(.027,d-.146,.036),paint,.003)
        o.box((0,b*j,.137),(w-.146,.029,.031),paint,.003)
        o.box((0,b*j+j*.014,h-.091),(w-.164,.005,.009),'elm')
def table(spec,lane):
    x,y,z,theta,w,d,h=spec
    o=Part('lane_table' if lane else 'supper_table',(x,y,z),radians(theta))
    wood_base(o,w,d,h,'split' if lane else 'olive',1)
    n=7 if lane else 5
    for j in range(n):
        r=(j-(n-1)/2)*d/n
        dx=u(-.003,.003)
        top=h-u(0,.00072)
        o.box((dx,r,top-.016),(w+u(-.005,.002),d/n-.002,.032),'elm' if j==n-2 else 'lacquer',.0024,.006,2)
        for s in sg:
            for t in sg:
                nail(o,s*(w/2-.062+u(-.004,.004)),r+t*(d/n*.29+u(-.003,.003)),top)
            # old edge splinters
            for k in range(4):
                o.blot((u(-.42,.42)*w,r+s*(d/n*.5-.005),top+.00014),u(.003,.027),u(.0007,.0025),pick(['elm','split','wet']),7)
    for j in sg:
        # L-bracket repair
        for k in sg:
            o.box((j*(w/2-.036),k*(d/2-.069),h-.064),(.004,.068,.053),'iron')
            o.box((j*(w/2-.069),k*(d/2-.036),h-.064),(.068,.004,.053),'oxide')
            for r in (.047,.071):
                o.rod((j*(w/2-.036),k*(d/2-r),h-.064),(j*(w/2-.031),k*(d/2-r),h-.064),.005,'brass',9)
                o.rod((j*(w/2-r),k*(d/2-.036),h-.069),(j*(w/2-r),k*(d/2-.031),h-.069),.005,'iron',8)
    ground_wear(o,w,d,h,lane)
    if not lane:
        state=R.getstate()
        rubbed_rail(o,w,d,h)
        R.setstate(state)
    o.done()
def ground_wear(o,w,d,h,lane):
    # Dark streaks at end grain, nicks and spilled stock at the front edge
    rr=random.Random(SEED+7+int(lane))
    for i in range(37):
        x=rr.uniform(-w*.45,w*.45)
        y=-d*.5
        l=rr.uniform(.003,.034)
        z=h-rr.choice([.003,.026])
        o.add([(x-l,y-.00037,z),(x-l*.4,y-.00049,z+.0011),(x+l*.7,y-.00054,z+.0016),(x+l,y-.00038,z-.001),(x+.001,y-.00034,z-.0022)],
              [(4,3,2,1,0)],rr.choice(['split','weather','lacquer','wet']))
    for i in range(5):
        x=.22-.027*i
        y=-d*.5-.00051
        z=h-rr.uniform(.011,.029)
        r=rr.uniform(.00075,.0021)
        o.pipe([(x,y+.003,h),(x,y,h-.003),(x+.0003,y,z+.004),(x,y,z)],[r*.53,r,r*.65,r*.42],'residue',5)
        o.ball((x,y,z),(r,.00056,r*1.39),'oil',7,4)
    # rusty splashes accumulate on the lower 20 cm
    for i in sg:
        for j in sg:
            x=i*(w*.5-.06);y=j*(d*.5-.06)
            for q in range(18):
                z=.075+rr.random()**2*.16
                u=rr.uniform(-.019,.019)
                k=rr.uniform(.001,.003)
                with o.frame((x,y,z),q%4*pi/2):
                    o.add([(u-k,-.02311,-.002),(u,-.02313,-.004),(u+k,-.02316,.002),(u+.0006,-.02317,.004)],[(0,1,2,3)],rr.choice(['iron','weather','oxide','mud']))
def old_check(o,x,y,length,rr):
    with o.frame((x,y,0),rr.uniform(-.042,.044)):
        z=0
        for j in range(4):
            t=length*(j+1)/4
            dx=rr.uniform(-.002,.002)
            o.add([(0,0,z),(.0024-.00052*j,0,z),(dx+.0015,0,t),(dx,0,t)],[(0,1,2,3)],'ink')
            z=t

def rubbed_rail(o,w,d,h):
    rr=random.Random(7256)
    for x in (-.38,.38):
        with o.frame((x,-d*.5-.00012,h-.018),(pi/2,0,0)):
            for i in range(3):
                a=rr.uniform(-.041,.04)
                o.blot((a,rr.uniform(-.008,.008),.0001),rr.uniform(.002,.014),rr.uniform(.0007,.0027),'weather',9)
    for a in (0,pi/2):
        with o.frame((w*.5-.06,-d*.5+.06,0),a):
            for z in (.047,.27,.367):
                with o.frame((0,-.02322,z)):
                    old_check(o,.014,0,rr.uniform(.04,.089),rr)
                    for k in range(9):
                        x=rr.choice([-.019,.019])+rr.uniform(-.001,.001)
                        with o.frame((x,0,rr.random()*.059),(pi/2,0,0)):
                            o.blot((0,0,.00004),rr.uniform(.001,.0036),rr.uniform(.001,.009),rr.choice(['weather','split','jade','lime']),10)

def broken_seat(o,w,d,h):
    # The plank nearest the camera has split along the grain. Bent aluminium
    # strips over the end stop the pieces pulling apart.
    rr=random.Random(497)
    for i in range(2):
        with o.frame((.1518,.081-.155*i,h-.014),(0,0,pi/2)):
            o.box((0,0,0),(.086,.002,.019),'oxide' if i else 'nickel',.00061)
            for s in sg:
                o.rod((.031*s,0,0),(.031*s,-.003,0),.004,'iron',7)
    for j in range(4):
        with o.frame((.15174,.116-.067*j,h-.021)):
            for k in range(3):
                dy=rr.uniform(-.014,.014)
                o.add([(0,dy,.002),(.00005,dy-.001,.009),(0,dy+.002,.019),(0,dy+.001,.007)],[(0,1,2,3)],'ink')
    with o.frame((.0915,.081,0)):
        for j in range(8):
            z=.213+.0042*j
            o.pipe([(x,y,z+x*.18+.00072*sin(j*3+y*58)) for x,y in [(-.024,-.023),(.024,-.023),(.025,.023),(-.024,.024),(-.024,-.023)]],.0025,'straw' if j%3 else 'cotton',5)
        o.pipe([(.025,.019,.231),(.027,.012,.214),(.031,.018,.201),(.033,-.002,.192),(.029,-.026,.216),(.036,-.056,.25),(.04,-.062,.268)],.0028,'straw',6)
        old_check(o,.016,-.0232,.24,rr)
    for j in range(58):
        x=rr.uniform(-.141,.141)
        with o.frame((x,.14021,h-.014),(pi/2,0,0)):
            o.blot((0,rr.choice([-.011,.01])+rr.uniform(-.002,.002),-.00018),rr.uniform(.001,.009),rr.uniform(.001,.003),rr.choice(['ink','elm','straw','weather']),7)
    with o.frame((0,.1402,h-.013),(-pi/2,0,0)):
        o.box((-.023,0,0),(.053,.016,.0018),'brass',.00069)
        for s in sg:
            o.cyl((-.023+.02*s,0,0),.0027,.002,'iron',7)
        for i in range(9):
            x=-.035+.0028*i
            o.rod((x,-.005,.00091),(x+.001,rr.uniform(0,.005),.00091),.00078,'ink',4)

def timber_stool(spec,w,d,h,paint,tipped=False):
    x,y,z,theta=spec
    o=Part('fallen' if tipped else 'reader',(x,y,z),radians(theta))
    pitch=atan2(.0355,h-.004)
    with o.frame((0,h*.5,(d*.5-.036)*cos(pitch)),(pi/2-pitch,0,0)) if tipped else o.frame():
        wood_base(o,w,d,h,paint,0 if tipped else 1)
        if tipped:
            state=R.getstate()
            broken_seat(o,w,d,h)
            R.setstate(state)
        for j in range(3):
            v=(j-1)*d/3
            o.box((u(-.002,.002),v,h-.014),(w,d/3-.002,.028),['elm',paint,paint][j],.003,.011,3)
            for s in sg:
                for t in sg:nail(o,s*(w/2-.062)+u(-.003,.003),v+t*.024,h)
        for j in range(9):
            o.blot((u(-.41,.41)*w,u(-.4,.4)*d,h+.00023),u(.005,.018),u(.001,.003),'elm',7)
    o.done()
def tube_stool(spec,r,h,paint,metal,back=False):
    o=Part('tubular',(spec[0],spec[1],spec[2]),radians(spec[3]))
    o.lathe((0,0,h),[(r-.016,-.05),(r-.006,-.048),(r,-.042),(r,-.012),(r-.002,-.006),(r-.009,-.002),(r-.016,0),(r-.035,.0006)],paint,44)
    o.tor((0,0,h-.032),r,.003,'salt',44)
    o.tor((0,0,h-.047),r-.008,.005,'iron',40)
    o.tor((0,0,h+.00001),r-.022,.00083,'wet',44)
    for i in range(4):
        with o.frame(rot=i*pi/2+pi/4):
            x=r+.041
            o.pipe([(x,0,.007),(r+.003,.006,h*.42),(r-.025,0,h-.093),(r-.03,0,h-.072),(r-.047,0,h-.062),(r-.10,0,h-.052),(0,0,h-.05)],.012,metal,12)
            o.rod((x,.0,.0022),(x-.007,0,.047),.016,'oxide',11,.014)
            o.rod((x,0,.0016),(x-.002,0,.014),.017,'rubber',11)
            o.rod((r-.031,0,h-.077),(r-.022,0,h-.023),.0055,'nickel')
            footmark(o,x,0,.024)
            for j in range(4):
                with o.frame(rot=j*.39):
                    o.rod((r-.004,0,h-.027),(r+.001,0,h-.027),.0039,'brass',7)
            if i==0:
                for k in range(5):o.tor((x-.009-.0009*k,0,.051+.004*k),.014,.002,'cotton',11,5)
    o.tor((0,0,h*.35),r+.009,.008,metal,38,9)
    if back:
        o.pipe([(-.119,.097,h-.076),(-.136,.148,h-.043),(-.13,.175,h+.216),(-.106,.18,h+.245),(.103,.18,h+.245),(.132,.175,h+.219),(.136,.148,h-.043),(.119,.097,h-.076)],.0115,metal,12)
        o.box((0,.166,h+.189),(.295,.025,.086),paint,.008,.012,4)
        for s in sg:o.rod((s*.129,.148,h+.19),(s*.129,.192,h+.19),.006,'brass')
    for i in range(19):
        t=u(0,TAU)
        with o.frame(rot=t):
            o.blot((r-u(.018,.026),0,h+.00061),u(.0006,.0014),u(.003,.013),pick(['stain','salt','wet']),8)
    # welded flanges and bar sockets hide original mitres
    for j in range(4):
        with o.frame(rot=j*pi/2+pi/4):
            o.rod((r+.011,.005,h*.35-.016),(r+.008,.005,h*.35+.013),.0143,'iron',12)
            o.tor((r+.011,.005,h*.35-.012),.014,.00125,'oxide',14,5)
            for i in range(2):
                x=r+.042-.001*i
                o.rod((x,0,.005+i*.005),(x-.001,0,.009+i*.005),.0175,'rubber',12)
            # paint crack at tabs
            o.pipe([(r-.051,.002,h-.061),(r-.058,.009,h-.052),(r-.067,.024,h-.051)],.0016,'oxide',5)
    for i in range(28):
        with o.frame(rot=i*TAU/28):
            o.pipe([(r+.00041,-.004,h-.019),(r+.00054,0,h-.0185),(r+.00041,.0025,h-.018)],.00073,'salt',5)
    o.done()

def furnishings():
    blue_stool()
    table(LOW,False)
    table(LANE,True)
    tube_stool(RED,.167,.412,'verm','nickel')
    timber_stool(TIPPED,.303,.282,.378,'split',True)
    timber_stool(READ,.382,.313,.45,'walnut')
    tube_stool(CHAIR,.158,.432,'jade','iron',True)
    tube_stool(END_SEAT,.156,.403,'elm','jade')

# Porcelain profiles run foot -> exterior -> turned rim -> interior.
# Separate enamel lines and oxide brush marks, to keep the patterns legible at 4K.
def rice_bowl(o,x,y,r=.088,h=.068,variant=0,used=True,spoon_angle=None,z=-.0005):
    china=['glaze','porcelain','rice','porcelain','glaze'][variant%5]
    ink=['cobalt','rouge','leaf','cobalt','rouge'][variant%5]
    with o.frame((x,y,z),u(-.4,.4) if spoon_angle is None else spoon_angle):
        lip=r-.002
        prof=[(.39*r,0),(.422*r,.0003),(.438*r,h*.102),(.52*r,h*.17),(.68*r,h*.33),(.83*r,h*.56),(.944*r,h*.81),
              (r-.0006,h-.004),(r,h-.0019),(r-.001,h-.0004),(r-.0025,h),(r-.0042,h-.0018),(.936*r,h*.85),
              (.786*r,h*.57),(.629*r,h*.35),(.489*r,h*.22),(.38*r,h*.174),(.22*r,h*.17)]
        o.lathe((0,0,0),prof,china,32)
        o.lathe((0,0,0),[(.83*r+.00022,h*.56),(.852*r+.00033,h*.607)],ink,32,False)
        o.lathe((0,0,0),[(.944*r+.00017,h*.81),(r-.00025,h-.004)],ink,32,False)
        o.tor((0,0,h-.001),lip,.0017,ink if variant%2 else china,32,5)
        rng=random.Random(SEED+int(r*1000)+variant*763)
        for j in range(2+variant%3):
            a=rng.uniform(-pi,pi)
            w=rng.uniform(.016,.059)
            for k in range(3):
                b=a+k*.019
                o.ball((lip*cos(b),lip*sin(b),h+.00026),(.00146,.00156,.00071),'milk' if j%3 else 'stain',6,3)
        # a few slightly missed strokes in the blue transfer
        if variant in (1,3):
            o.lathe((0,0,0),[(.527*r,h*.176),(.543*r,h*.19)],ink,26,False)
        for j in range(12):
            with o.frame(rot=j*TAU/12):
                # spearheads, prunus blooms and brush dashes
                with o.frame((.749*r,0,h*.436),(0,atan2(.15*r,.23*h),0)):
                    if variant%3==0 and j%2==0:
                        for k in range(5):
                            a=k*TAU/5
                            o.ball((0,.006*cos(a),.006*sin(a)),(.0017,.004,.0045),ink,6,3)
                        o.ball((.0006,0,0),(.0017,.003,.003),'ochre',6,3)
                    else:
                        o.add([(.0005,-.006,0),(.00065,0,-.007),(.0008,.007,0),(.0008,.002,.004)],[(0,1,2,3)],ink)
        if not used:
            # drying plates, hand-painted rings and dashes inside the lip
            o.lathe((0,0,0),[(.919*r-.00065,h*.82),(.893*r-.00072,h*.77)],ink,32,False)
            o.lathe((0,0,0),[(.857*r-.00075,h*.71),(.844*r-.00075,h*.69)],ink,32,False)
            for j in range(20):
                with o.frame(rot=TAU*j/20):
                    o.ball((.782*r,0,.57*h),(.00147,.0024,.00193),ink,6,3)
            for j in range(12):
                with o.frame(rot=rng.uniform(0,TAU)):
                    radius=rng.uniform(.0006,.0026)
                    o.ball((.929*r,.0,h*.84),(radius*.63,radius,radius*1.05),'drops',7,4)
        if used:
            bowl_traces(o,r,h,variant)
            level=u(.218,.347)*h
            radius=(.49+2.2*(level/h-.22)*.51)*r
            o.lathe((0,0,0),[(radius*.62,h*.17),(radius,level),(radius*.88,level-.00054)],'broth' if variant%3 else 'oil',26)
            for i in range(10):
                a=u(0,TAU);b=u(.13,.81)*radius
                o.blot((cos(a)*b,sin(a)*b,level+.00017),u(.0018,.005),u(.0006,.004),pick(['chili','scallion','broth','oil','glaze']),8,.41)
            # Pooled flecks, chopped greens and short scraps of noodle
            for j in range(4):
                a0=rng.random()*TAU
                dist=radius*(.56+.15*rng.random())
                with o.frame((dist*cos(a0),dist*sin(a0),level),a0):
                    if j==2:
                        o.pipe([(.001,-.011,.001),(-.001,-.003,.001),(-.004,.002,.001),(-.009,.004,.002),(-.009,.007,.001)],.00165,'riceball',6)
                    else:
                        o.tor((0,0,.001),.0028,.00114,'scallion' if j%2 else 'chili',8,4,.65)
            for j in range(4):
                a=u(0,6.28)
                with o.frame(rot=a):
                    # chili trails on the curved interior
                    n=3+j%3
                    path=[(.629*r,0,h*.35),(.68*r,.0008,h*.421),(.73*r,-.0002,h*.492),(.786*r,-.0011,h*.57),(.834*r,-.003,h*.66)]
                    if variant%2:path=path[1:]
                    pts=path[:n]
                    o.pipe(pts,[.0018,.00127,.00114,.00084,.00063][:len(pts)],'stain' if j%3 else 'broth',6)
        if spoon_angle!=None:
            spoon(o,r,h,china if variant%2==0 else 'nickel')

def spoon(o,r,h,m):
    # spoon on bowl rim, handle up
    o.lathe((-.008,.012,h*.211),[(.009,0),(.019,.003),(.028,.011),(.028,.013),(.025,.013),(.015,.005),(.007,.003)],m,18,True,.62)
    path=[(.013,h*.21+.007,.007),(.034,h*.37+.009,.006),(.057,h*.71+.007,.0055),(r,h+.005,.006),(r+.045,h+.031,.009),(r+.055,h+.032,.006),(r+.057,h+.031,.001)]
    o.loft([[(x,.012+w*a,z+.003*b) for a,b in circle(8)] for x,z,w in path],m)
def chop_pair(o,x,y,r,h,angle,z=0):
    with o.frame((x,y,z+h+.0027),angle):
        for s in sg:
            a=u(-.018,.008)
            o.rod((-.115+a,s*.008,.0002),(.129+a,s*.011,.001),.00235,'reed',8,.00372)
            for j in range(2):
                q=.094+j*.006+a
                o.rod((q,s*.0104,.001),(q+.004,s*.0105,.001),.00391,'rouge',8)
def chop_pot(o,x,y,m):
    o.lathe((x,y,0),[(.037,0),(.04,.006),(.045,.122),(.046,.132),(.042,.134),(.041,.129),(.036,.013)],m)
    o.tor((x,y,.131),.045,.0022,'brass',24)
    o.tor((x,y,.028),.041,.0014,'brass')
    for i in range(16):
        a=i*TAU/16
        o.rod((x+.041*cos(a),y+.041*sin(a),.041),(x+.044*cos(a),y+.044*sin(a),.112),.0015,'brass' if i%3==0 else m,5)
    for i in range(CHOPSTICKS_PER_POT):
        a=2.39996*i
        f=.005+.028*sqrt(i/CHOPSTICKS_PER_POT)
        b=cos(a)*f;c=sin(a)*f
        h=u(.233,.284)
        dx=u(.86,1.9);dy=u(.85,1.84)
        o.rod((x+b*.57,y+c*.65,.023),(x+b*dx,y+c*dy,h),.0026,pick(['reed','elm','lacquer','reed']),8,.0039)
        o.rod((x+b*dx,y+c*dy,h-.003),(x+b*dx,y+c*dy,h+.001),.004,'salt',8)
def tumbler(o,x,y,h=.09,r=.034,m='glass',fill=.6,z=0):
    with o.frame((x,y,z-.0006)):
        o.lathe((0,0,0),[(r*.76,0),(.82*r,.003),(.84*r,.009),(r,h-.003),(r,h-.001),(.964*r,h),(.907*r,h-.001),(.743*r,.012),(.687*r,.008)],m)
        if o.name=='SEATS_late_lunch' and m=='glaze':yesterday_tea(o,h,r)
        if fill>0:
            o.lathe((0,0,0),[(r*.7,.008),(r*(.719+.18*fill),h*fill),(r*(.6+.18*fill),h*fill-.001)],'steep' if m=='glass' else 'tea')
        if m=='glass':
            for j in range(10):
                with o.frame(rot=j*TAU/10):
                    o.rod((r*.82,0,.007),(r*.94,0,h*.67),.002,'glass',6,.0015)
        else:
            o.tor((0,0,h-.001),r*.96,.0019,'rouge' if m=='glaze' else 'cobalt')
            o.lathe((0,0,0),[(.878*r+.00039,h*.24),(.898*r+.00039,h*.33)],'rouge' if m=='glaze' else 'cobalt',20,False)

def label(o,r,z,h,a,m,ink):
    # Yellowed paper with a torn strip, a seal and the word "tea" in brush lettering.
    with o.frame((0,0,z),a):
        def ribbon(t0,t1,z0,z1,mat,radius=0,n=13):
            vs=[]
            for i in range(n+1):
                v=t0+(t1-t0)*i/n
                vs.extend([((r+radius)*sin(v),-(r+radius)*cos(v),h*t) for t in (z0,z1)])
            o.add(vs,[(2*i,2*i+2,2*i+3,2*i+1) for i in range(n)],mat,True)
        ribbon(-1.56,1.92,0,1,m)
        ribbon(-1.55,1.89,.06,.11,ink,.0003)
        ribbon(-1.55,1.89,.88,.93,ink,.0003)
        for j in range(5): ribbon(-1.21,-.80,.29+.092*j,.32+.092*j,'ink',.0005,3)
        ribbon(.89,1.41,.18,.48,'rouge',.0004,4)
        for j in range(3):ribbon(1,1.34,.225+.083*j,.25+.083*j,'news',.0007,2)
        strokes=[(-.49,.733,.49,.733),(-.239,.807,-.197,.65),(.238,.816,.192,.65),(.04,.69,-.50,.452),(-.035,.663,.529,.479),(-.34,.405,.357,.425),(.0,.514,.012,.20),(-.115,.34,-.4,.204),(.13,.326,.373,.213)]
        if m=='ochre':
            strokes=[(-.64,.794,-.062,.794),(-.58,.643,-.09,.643),(-.58,.65,-.58,.172),(-.092,.65,-.092,.171),(-.43,.788,-.43,.535),
                     (-.43,.535,-.57,.43),(-.266,.79,-.265,.51),(-.265,.51,-.096,.51),(-.58,.35,-.1,.35),(-.58,.20,-.1,.20),
                     (.03,.696,.64,.696),(.183,.812,.173,.547),(.48,.815,.49,.55),(.017,.546,.68,.546),(.105,.46,.555,.46),(.105,.46,.105,.16),
                     (.555,.458,.555,.158),(.11,.316,.552,.316),(.11,.184,.553,.184)]
        for ax,ay,bx,by in strokes:
            def point(a,b):return ((r+.00084)*sin(a),-(r+.00084)*cos(a),b*h)
            o.rod(point(ax,ay),point(bx,by),.00122 if m=='ochre' else .00151,ink,5,.00094)
def bottle(o,x,y,m,kind=0,a=0,h=.225,tag=True):
    # 0 empties, 1 chilled tea, 2 cruet
    r=.033 if kind!=2 else .029
    with o.frame((x,y,-.0006),a):
        o.lathe((0,0,0),[(r*.87,0),(r,.005),(r,h*.603),(.986*r,h*.64),(.91*r,h*.70),(.69*r,h*.74),
                          (.45*r,h*.787),(.389*r,h*.83),(.372*r,h*.93),(.432*r,h*.947),(.416*r,h*.982),(.389*r,h),(.30*r,h),(.29*r,.92*h),(.33*r,.804*h),(.85*r,.675*h),(.889*r,.011)],m,18)
        o.tor((0,0,h*.958),r*.422,.0026,m,18,5)
        o.tor((0,0,.014),r,.001,m,18,4)
        if tag:label(o,r+.00047,.035,h*.375,0,'news' if kind!=2 else 'ochre','rouge' if kind!=2 else 'ink')
        if kind:
            fill=u(.22,.6)*h
            o.cyl((0,0,.011),r*.882,fill-.011,'tea' if kind==1 else 'oil',18)
            o.cyl((0,0,h-.011),.015,.014,pick(['rouge','ochre','nickel']) if kind==1 else 'rubber',18)
            if kind==2:
                o.rod((0,0,h),(.01,0,h+.024),.008,'nickel',12,.005)
                o.tor((.01,0,h+.024),.004,.001,'iron',12,5)
def condiments(o,x,y,a):
    with o.frame((x,y,0),a):
        o.box((0,0,.003),(.248,.097,.008),'jade',.002,.01,2)
        for k in sg:
            o.rod((-.114,.044*k,.028),(.114,.044*k,.028),.003,'nickel')
            for j in sg:o.rod((j*.114,k*.044,0),(j*.114,k*.044,.046),.003,'nickel')
            o.rod((k*.114,-.044,.045),(k*.114,.044,.045),.003,'nickel')
        with o.frame((0,0,.007)):
            bottle(o,-.071,.004,'amber',2,.54,.188)
            for i,(m,x,r,h) in enumerate([('glaze',.006,.039,.062),('rice',.079,.026,.078)]):
                o.lathe((x,0,0),[(r*.72,0),(r,.016),(r,h-.018),(.86*r,h-.009),(.91*r,h),(.79*r,h+.002),(.69*r,h-.032)],m)
                o.tor((x,0,h*.5),r,.0017,'cobalt',20,4)
                if not i:
                    o.cyl((x,0,h-.019),.029,.011,'oil',20)
                    o.rod((x,0,h-.019),(x+.024,-.064,h+.035),.003,'nickel',9,.004)
                    for j in range(8):o.blot((x+u(-.018,.018),u(-.016,.016),h-.0075),.004,.003,pick(['ochre','chili']),6)
                else:
                    o.lathe((x,0,h),[(.024,0),(.024,.018),(.019,.022)],'nickel',18)
                    for a,b in circle(7):o.cyl((x+.012*a,.012*b,h+.022),.00165,.0004,'iron',6)
def thermos(o,x,y):
    # fluted vacuum flask, bakelite ears, transfer flower and nested screw-on drinking cup
    with o.frame((x,y,-.001),.51):
        o.lathe((0,0,0),[(.056,0),(.066,.006),(.068,.02),(.068,.229),(.065,.249),(.06,.259),(.044,.275),(.041,.29)],'verm',32)
        for z,r,h,m in [(0,.068,.023,'iron'),(.023,.069,.007,'nickel'),(.219,.069,.01,'nickel'),(.229,.069,.007,'brass'),(.266,.055,.014,'iron'),(.279,.047,.056,'glaze')]:
            o.lathe((0,0,z),[(r-.002,0),(r,.002),(r,h-.003),(r-.003,h)],m,32)
        o.tor((0,0,.282),.047,.002,'rouge')
        for i in range(24):
            with o.frame(rot=i*TAU/24):
                o.rod((.068,0,.035),(.068,0,.067),.0017,'verm',6)
                o.rod((.068,0,.19),(.068,0,.215),.0017,'verm',6)
        for x0,y0,r in [(-.35,.14,.017),(.16,.111,.021),(.42,.148,.014)]:
            with o.frame(rot=x0):
                for a,b in circle(6):
                    o.ball((r*.67*a,-.067,y0+r*.67*b),(r*.39,.003,r*.39),'glaze',8,4)
                o.ball((0,-.068,y0),(.005,.002,.005),'ochre')
        for j in range(3):
            with o.frame(rot=-.13+j*.235):
                o.pipe([(.0,-.068,.078),(.009,-.0675,.091),(.018,-.066,.104),(.022,-.064,.122)],.00147,'leaf',5)
                o.ball((.005,-.068,.092),(.0053,.0014,.011),'leaf',7,4)
        for j in range(13):
            with o.frame(rot=TAU*j/13):
                o.rod((0,-.0475,.292),(0,-.0475,.327),.0012,'milk',6)
        o.pipe([(-.057,0,.217),(-.093,0,.225),(-.111,0,.218),(-.113,0,.195),(-.108,0,.116),(-.1,0,.096),(-.061,0,.098)],.009,'iron',10)
        for z in [.22,.098]:o.rod((-.06,0,z),(-.089,0,z),.011,'nickel')
def ashtray(o,x,y):
    with o.frame((x,y,-.0007),u(-.3,.6)):
        o.lathe((0,0,0),[(.037,0),(.051,.004),(.055,.03),(.052,.034),(.041,.034),(.036,.011)],'bottle',12)
        o.cyl((0,0,.012),.036,.001,'ash',14)
        for i in range(ASH_ENDS):
            with o.frame(rot=u(-1,4)):
                a=-.025+i*.009
                o.rod((a,-.016,.017),(a,.008,.016),.0036,'stain',8)
                o.rod((a,.008,.016),(a,.012,.016),.00365,'ink',8)
        o.rod((.017,0,.028),(.09,0,.044),.004,'glaze')
        o.rod((.069,0,.0395),(.09,0,.044),.00415,'ochre')
        o.rod((.017,0,.028),(.009,0,.026),.004,'ash')

def table_marks(o,w,d):
    for j in range(TABLE_PRINTS):
        x= u(-.35,.35)*w;y=u(-.33,.33)*d
        r=u(.022,.061)
        for k in range(2):
            t=u(-2,5);a=u(.6,3)
            path=[(x+r*cos(t+a*i/13),y+r*sin(t+a*i/13),.00026) for i in range(14)]
            o.pipe(path,[u(.00072,.0026) for _ in path],'wet',5)
        if j<SPILLS_PER_TABLE:
            o.blot((x,y,.00037),.023,.015,'oil',17,.51)
            for k in range(6):o.blot((x+u(-.052,.052),y+u(-.04,.04),.00052),u(.001,.006),u(.001,.006),'oil',7)
        if j<BURNS_PER_TABLE:
            o.blot((u(-.45,.45)*w,pick(sg)*u(.4,.47)*d,.00054),.007,.004,'ink',11)
    # clumps of leftovers, not evenly distributed
    for i in range(SCRAPS_PER_TABLE):
        if i%8==0:x=u(-.38,.38)*w;y=u(-.39,.39)*d
        with o.frame((x+u(-.038,.038),y+u(-.048,.048),.0011),u(0,pi)):
            o.ball((0,0,0),(u(.001,.003),u(.002,.008),u(.001,.0025)),pick(['glaze','scallion','salt','chili','broth']),6,3)

def set_table(spec,lane=False):
    x,y,z,theta,w,d,h=spec
    o=Part('late_lunch' if not lane else 'sheltering',(x,y,z+h),radians(theta))
    table_marks(o,w,d)
    if lane:
        rice_bowl(o,-.245,-.379,.09,.071,3,True,-.87)
        rice_bowl(o,.192,-.342,.085,.069,2,True,-1.37)
        rice_bowl(o,-.261,.32,.094,.073,1,True,1.31)
        rice_bowl(o,.181,.379,.082,.063,4,True,1.65)
        rice_bowl(o,.284,.064,.068,.034,0)
        chop_pair(o,-.245,-.379,.09,.071,.27)
        chop_pair(o,.181,.379,.082,.063,-2.72)
        tumbler(o,-.335,-.208,.111,.033,'glass',.29)
        tumbler(o,-.066,-.397,.079,.034,'glaze',.77)
        tumbler(o,.298,.28,.125,.031,'glass',.43)
        tumbler(o,-.156,.467,.069,.037,'rice',.16)
        chop_pot(o,-.329,.069,'rouge')
        condiments(o,-.123,-.066,.12)
        bottle(o,-.34,-.102,'bottle',1,.57,.231)
        bottle(o,-.12,.14,'amber',1,-.57,.209)
        bottle(o,.115,-.136,'bottle',1,-.14,.186)
        ashtray(o,.048,.126)
    else:
        thermos(o,-.302,.19)
        chop_pot(o,-.136,.215,'teal')
        condiments(o,.075,.18,-.12)
        rice_bowl(o,.274,-.129,.093,.072,0,True,.4)
        rice_bowl(o,-.217,-.131,.088,.065,1,True,-1.0)
        rice_bowl(o,.043,-.033,.069,.044,2,True,-1.07)
        rice_bowl(o,-.352,.002,.056,.031,3)
        chop_pair(o,-.217,-.131,.088,.065,.18)
        chop_pair(o,.274,-.123,.093,.072,2.76)
        tumbler(o,.349,.081,.103,.033,'glass',.67)
        tumbler(o,-.059,-.219,.074,.038,'glaze',.18)
        bottle(o,.303,.218,'amber',1,.63,.222)
        ashtray(o,-.134,.042)
    o.done()

# Household washing and recycling
def pail(o,r,h,wall,level,bail=True):
    o.lathe((0,0,0),[(.78*r,-.0007),(.80*r,.004),(.80*r,.016),(.98*r,h-.014),(r,h-.009),(r+.002,h-.002),
        (r-.002,h+.002),(r-.007,h+.001),(r-.008,h-.005),(.966*r,h-.011),(.78*r,.013),(.756*r,.007)],wall,40)
    edge='nickel' if wall=='nickel' else 'glaze'
    o.tor((0,0,h),r,.0038,edge,40)
    for k in (.09,.22,.82,.87):
        rad=(.8+.18*k)*r
        o.tor((0,0,h*k),rad,.0032,wall,34,5)
    rng=random.Random(SEED+int(r*1000))
    for j in range(37):
        a=rng.uniform(0,TAU)
        with o.frame(rot=a):
            rad=rng.uniform(.00072,.00242)
            o.ball((r+.0017,0,h+.0023),(rad*.81,rad*1.5,rad*.76),rng.choice(['iron','oxide','milk']),7,4)
    if level:
        rr=(.77+.18*level)*r
        o.lathe((0,0,0),[(.774*r,.01),(rr+.001,h*level+.001),(rr-.004,h*level)],'rinse',36)
        for j in range(5):
            a=u(0,TAU);x,y=cos(a)*rr*.92,sin(a)*rr*.92
            for k in range(9):
                g=u(.0014,.006)
                o.ball((x+u(-.01,.008),y+u(-.008,.011),level*h-.0009),(g,g,g*.67),pick(['glass','rice','drops']),7,4)
    for s in sg:
        o.rod((s*(r-.006),0,h-.031),(s*(r+.008),0,h-.031),.013,'iron',14)
        o.rod((s*(r+.007),0,h-.031),(s*(r+.012),0,h-.031),.007,'brass',10)
    if bail:
        pts=[((r+.009)*cos(a),-(r-.008)*sin(a),h-.03-.068*sin(a)) for a in [i*pi/32 for i in range(33)]]
        o.pipe(pts,.0036,'iron',9)
        o.pipe(pts[13:20],.011,'split',11)
    else:
        for s in sg:
            o.pipe([(s*(r-.009),-.042,h-.024),(s*(r+.023),-.042,h-.022),(s*(r+.029),-.036,h-.022),(s*(r+.029),.036,h-.022),(s*(r+.023),.042,h-.022),(s*(r-.009),.042,h-.024)],.0046,'iron',8)
    for i in range(32):
        with o.frame(rot=u(0,TAU)):
            z=u(.15,.94)*h
            o.ball(((.8+.18*z/h)*r,0,z),(.0011,u(.0008,.0034),u(.0009,.006)),pick(['drops','oxide' if wall=='nickel' else wall]),7,3)
def brush(o,p,rot,handled=True):
    with o.frame(p,rot):
        o.box((0,0,0),(.127,.058,.022),'elm',.005,.026,4)
        if handled:
            o.pipe([(-.051,0,.007),(-.044,0,.035),(-.035,0,.047),(.033,0,.048),(.046,0,.037),(.05,0,.006)],.0095,'verm',9)
        else:
            o.rod((.03,0,0),(.218,0,.041),.009,'jade',10,.016)
            o.tor((.22,0,.04),.011,.0028,'cotton',10,5)
        for i in range(11):
            for j in range(5):
                x=(i-5)*.009;y=(j-2)*.01
                o.rod((x,y,-.01),(x*1.14+u(-.004,.004),y*1.24,-u(.033,.046)),.0033,pick(['reed','split','salt']),6,.0052)
def broom():
    o=Part('rice_straw_broom',(-1.753,-3.974,F),radians(162))
    # fan of split reeds bound in pairs. Handle rests against the rear corner of the low table.
    o.rod((.065,-.095,.207),(.389,-.452,1.054),.014,'bamboo',14,.011)
    for i in range(5):
        o.rod((.069+.076*i,-.1-.083*i,.22+.198*i),(.072+.076*i,-.103-.083*i,.228+.198*i),.015,'elm',11)
        o.rod((.071+.076*i,-.102-.083*i,.225+.198*i),(.072+.076*i,-.103-.083*i,.227+.198*i),.0155,'reed',11)
    o.pipe([(.389,-.452,1.052),(.417,-.456,1.072),(.442,-.456,1.029),(.4,-.45,1.012),(.389,-.452,1.044)],.0028,'cotton')
    for j in range(14):
        x=(j-6.5)*.019
        for i in range(9):
            y=u(-.039,.038)
            o.pipe([(x+u(-.022,.023),y+u(-.016,.015),u(-.001,.009)),(x*.84+.019,y-.026,.066),
                    (x*.61+.038,y*.75-.059,.147),(x*.33+.051,y*.57-.082,.194),
                    (x*.105+.068,y*.27-.103,.236),(x*.089+.083,y*.27-.119,.271)],
                    [.0019,.0035,.0046,.0045,.0032,.0014],pick(['reed','elm','salt','split']),5)
    # feathery broken tips under the tie
    rand=random.Random(SEED+64)
    for i in range(BROOM_TIPS):
        x=rand.uniform(-.137,.137)
        y=rand.uniform(-.053,.053)
        o.pipe([(x+rand.uniform(-.013,.014),y+rand.uniform(-.011,.016),rand.uniform(-.001,.038)),(x*.9+.009,y-.014,.054),(x*.78+.026,y*.81-.032,.093),
                (x*.58+.039,y*.54-.059,.152),(x*.34+.051,y*.42-.077,.197)],
                 [.00058,.00146,.00177,.00158,.0015],rand.choice(['reed','salt','elm','split','bamboo']),4)
    for i in range(6):
        z=.148+i*.006
        o.tor((.038+.002*i,-.059-.002*i,z),.083-.004*i,.0038,'verm' if i%2 else 'iron',22,5,.374)
    for j in range(7):
        x=(j-3)*.019+.046
        o.pipe([(x,-.104,.181),(x-.008,-.099,.164),(x-.015,-.088,.146)],.0023,'cotton',5)
    for i in range(6):
        o.tor((.067+.0017*i,-.103-.002*i,.232+i*.005),.023,.0034,'cotton' if i in (0,4) else 'leaf',16,5,.69)
    o.done()
def crate():
    o=Part('empties',CRATE,radians(-13))
    o.box((0,0,.014),(.321,.281,.028),'elm',.002)
    for i in range(3):
        z=.048+i*.062
        for j in sg:
            o.box((0,j*.131,z),(.316,.015,.048),'jade' if i==2 else 'split')
            if i!=2:o.box((.149*j,0,z),(.017,.25,.048),'elm')
            else:
                for k in sg:o.box((.149*j,k*.092,z),(.017,.061,.048),'jade')
                o.box((.149*j,0,z+.017),(.017,.141,.018),'jade')
            for k in sg:
                for t in sg:
                    o.rod((.129*j,.131*k,z+t*.012),(.129*j,.14*k,z+t*.012),.0033,'oxide',7)
                    o.rod((.149*j,.11*k,z+t*.012),(.159*j,.11*k,z+t*.012),.0033,'iron',7)
    for j in sg:
        for k in sg:
            o.box((j*.13,k*.111,.105),(.022,.025,.187),'split')
        o.box((j*.044,0,.092),(.006,.24,.14),'split')
        o.box((0,j*.041,.092),(.27,.006,.14),'split')
    for i in range(BOTTLE_ROWS):
        for j in range(BOTTLE_COLS):
            with o.frame(((i-1)*.086+u(-.003,.003),(j-1)*.08+u(-.003,.003),.027),(u(-.026,.026),u(-.043,.043),u(-2.1,2.1))):
                bottle(o,0,0,pick(['bottle','bottle','amber','glass']),h=u(.231,.306),tag=(i+j)%3!=0)
    o.done()
def drain_basket(o,r,h,reed=False):
    wall='reed' if reed else 'teal'
    pitch=32
    o.lathe((0,0,0),[(.753*r,0),(.8*r,.006),(.813*r,.014),(.807*r,.019),(.78*r,.011)],wall,28)
    for j in range(pitch):
        a=TAU*j/pitch
        with o.frame(rot=a):
            o.pipe([(.79*r,0,.009),(.874*r,0,h*.33),(.95*r,0,h*.69),(r,0,h)],.0037 if reed else .003,wall,6)
    for j in range(11 if reed else 6):
        t=(j+1)/(12 if reed else 7);rad=(.8+.2*t+.012*sin(t*pi))*r
        if reed:
            path=[((rad+.004*cos(pi*(i*.5+j)))*cos(i*pi/pitch),(rad+.004*cos(pi*(i*.5+j)))*sin(i*pi/pitch),h*t+.0016*sin(i*.43+j*.67)) for i in range(pitch*2+1)]
            o.pipe(path,.004,pick(['elm','salt','reed','reed']),5)
        else:o.tor((0,0,h*t),rad,.0026,wall,pitch,5)
    o.tor((0,0,h),r,.006,wall,pitch,7)
    for j in sg:
        o.pipe([(r*j,-.044,h),(r*1.08*j,-.041,h+.023),(r*1.08*j,.041,h+.023),(r*j,.044,h)],.005,wall)
def wash():
    # Enamel and tin, separate from the bowl collecting the leak.
    o=Part('basin_stand',(1.69,-2.858,F),radians(8))
    with o.frame((.017,.017,0)):
        wood_base(o,.319,.297,.231,'split',1)
    for s in sg:
        o.box((s*.091+.008,.013,.212),(.119,.327,.028),'jade')
    with o.frame((0,0,.226)):
        pail(o,.209,.167,'nickel',.658,False)
        with o.frame((-.021,.024,.017),(0,.26,.12)):
            rice_bowl(o,-.051,-.018,.082,.069,3,True,1.8)
            rice_bowl(o,-.057,-.014,.084,.068,4,True,None,.036)
            rice_bowl(o,-.064,-.022,.085,.069,0,True,None,.071)
        # brush lays crosswise on an old slotted bamboo soap rack
        with o.frame((.111,.001,.171),0):
            for j in sg:
                o.box((.038*j,0,.006),(.011,.40,.012),'elm',.002)
                o.box((0,.137*j,.015),(.10,.014,.01),'reed')
                o.box((0,.073*j,.014),(.098,.013,.01),'reed')
                for k in sg:nail(o,.037*k,.137*j,.019,'oxide')
            for j in range(12):
                o.rod((-.042,j*.022-.121,.014),(.042,j*.022-.121,.014),.0038,'reed',7)
            o.box((0,.098,.031),(.064,.049,.027),'salt',.008,.016,3)
            brush(o,(.002,-.046,.054),(.035,-.062,1.28))
    o.done()
    o=Part('soaking',(-1.654,-2.814,F),radians(7))
    pail(o,.157,.269,'verm',.58)
    brush(o,(.038,.001,.228),(.1,-1.12,1.36),False)
    o.done()
    # two strainers, one holds the next load of dishes, one a pile of washed cutlery
    o=Part('last_load',(-.244,-2.926,F),-.23)
    drain_basket(o,.193,.134,True)
    # Folded jute lining protects the china from splits in the lacquered cane.
    for k in range(8):
        y=(k-3.5)*.032
        r=sqrt(.146**2-y*y)
        o.pipe([(-r,y,.032),(-.6*r,y-.007,.022),(-.03,y,.025),(.5*r,y+.004,.022),(r,y-.002,.03)],.0157,'cotton',8)
    for i in range(8):
        with o.frame(rot=-1.3+.029*i):
            o.pipe([(.178,0,.105),(.19,0,.124),(.199,0,.134),(.196,0,.14),(.191,0,.142),(.185,0,.138),(.181,0,.125),(.179,0,.096)],.0026,'flannel' if i%3 else 'cotton',5)
    for i in range(BASKET_PLATES):
        rad=[.093,.089,.102,.104,.092][i]
        ht=[.053,.043,.074,.068,.048][i]
        lean=1.12+.082*i
        lift=.036+rad*sin(lean)-ht*cos(lean)
        with o.frame((-.116+i*.05,u(-.008,.008),lift),(u(-.21,.21),lean,u(-.08,.08))):
            rice_bowl(o,0,0,rad,ht,i,False)
    o.done()
    o=Part('cutlery',(-1.244,-2.816,F),.354)
    drain_basket(o,.168,.145)
    with o.frame((-.045,.011,.016)):
        chop_pot(o,0,0,'porcelain')
    with o.frame((.066,-.058,.012)):
        tumbler(o,0,0,.127,.044,'rice',0)
        for i in range(CUTLERY_COUNT):
            with o.frame((u(-.022,.021),u(-.018,.018),.033),(u(-.18,.18),-1.24,u(-.63,.72))):
                spoon(o,.088,.065,pick(['nickel','rice','glaze']))
    o.done()
    broom()
    crate()

def umbrella():
    at=UMBRELLA
    o=Part('rain_check',at)
    pail(o,.164,.292,'jade',.382)
    with o.frame((-.023,.045,.007),(-.20,-.13,-.23)):
        o.rod((0,0,.0),(0,0,.818),.0056,'nickel',13)
        o.rod((0,0,.0),(0,0,.072),.008,'iron',13,.011)
        o.lathe((0,0,.078),[(.011,0),(.013,.004),(.013,.023),(.019,.037),(.021,.045)],'nickel',16)
        # Loose gores around the pole, skin drawn tight at the button
        def fold(q,t,g=0):
            a=q*TAU/8+.71*t+.24*t*t+.11*sin(13*t+q*.36)
            v=.5*(1-cos(q*TAU))
            r=.013+.021*sin(t*1.84)+.017*sin(t*3.87)**2+.007*sin(t*8)+.011*t
            r-=.014*exp(-((t-.467)/.10)**2)
            r+=v*(.017+.023*t)*sqrt(t)*(.18+.85*(1-exp(-((t-.467)/.16)**2)))
            r+=.003*sin(a*3+7*t)*sin(pi*t)+g
            r+=.005*sin(a*3.16+3.7*t)*sin(t*9)+.003*cos(a*7+24*t)*sin(t*5)
            r+=.002*sin(a*11+9*t)*cos(t*34)
            r+=.004*sin(5*a)*t*t
            a+=.14*sin(q*TAU+1.22)*t+.22*t*cos(q*.785+1.42)
            z=.11+t*.589+.003*cos(a*4)*t+t**4*(.027*sin(a*3)+.017*v)
            return (r*cos(a),r*sin(a),z)
        o.loft([[fold(i/11,j/43) for i in range(88)] for j in range(44)],'twill',False)
        for i in range(8):
            o.pipe([fold(i+j/15,.969,.00048) for j in range(16)],.00142,'stripe',5)
            o.pipe([fold(i+j/15,.954,.00028) for j in range(16)],.00094,'cotton',5)
        for i in range(8):
            o.pipe([fold(i+.5,j/22,.0003) for j in range(23)],.00134,'stripe',5)
            o.pipe([fold(i+j/14,1,.0002) for j in range(15)],.0018,'salt',5)
            o.rod((0,0,.33),fold(i,1),.0023,'iron',6)
            o.rod(fold(i,.978),fold(i,1.014),.0038,'brass',7)
            for j in range(9):
                p=fold(i+.5,u(.17,1),.0003)
                o.ball(p,(.0021,.0021,u(.0018,.005)),'drops',7,4)
        o.lathe((0,0,.364),[(.044,0),(.045,.003),(.046,.034),(.045,.037)],'stripe',32)
        for j in sg:o.tor((0,0,.382+j*.015),.0464,.0011,'cotton',32,5)
        o.rod((0,-.045,.382),(0,-.049,.382),.008,'brass',12)
        o.rod((0,0,.637),(0,0,.814),.0086,'nickel',10)
        o.lathe((0,0,.675),[(.012,0),(.021,.006),(.021,.013),(.016,.023)],'iron',14)
        for k in range(8):
            o.rod((0,0,.676),fold(k,.921),.0025,'nickel',6)
        o.rod((0,0,.716),(0,0,.755),.011,'iron',12)
        # Curled cane handle
        pts=[(0,0,.792),(0,0,.832)]+[(.057-.057*cos(j*pi/22),0,.855+.057*sin(j*pi/22)) for j in range(23)]+[(.113,0,.839),(.106,0,.83)]
        o.pipe(pts,.0134,'lacquer',16)
        o.rod((0,0,.785),(0,0,.807),.0146,'brass',12)
        o.ball((.106,0,.83),(.0128,.013,.013),'iron',12,7)
        seep=[o.T@V(fold(5.5+i*.18,.39)) for i in range(3)]
        o.pipe([(0,0,.799),(-.022,.004,.787),(-.064,.004,.746),(-.089,.009,.688),(-.094,.016,.651),(-.089,.021,.64),(-.072,.025,.647),(-.064,.018,.686),(-.052,.014,.739),(-.009,.006,.792)],.0029,'rubber')
    o.done()
    # irregular little secondary run-off inside the pail, independent of hero leak
    for i,frame in enumerate(UMBRELLA_DROPS):
        sx,sy,sz=seep[i]
        d=Part('umbrella_drip',(at[0]+sx,at[1]+sy,sz))
        d.ball((0,0,0),(.0034,.0034,.0061),'drops',10)
        ob=d.done()
        for f,z,k in [(frame-14,sz,0),(frame-7,sz-.004,.88),(frame-5,sz-.009,1.02),(frame-3,sz-.048,1.29),(frame-1,.165,1.56),(frame,.107,.3),(frame+1,.102,0)]:
            ob.location.z=z
            ob.scale=(min(k,1),min(k,1),k)
            ob.keyframe_insert('location',index=2,frame=f)
            ob.keyframe_insert('scale',frame=f)

# Discrete wind deformations, stored as additive shape keys on each cloth.
def wind_key(obj,name,deform,keys):
    if obj.data.shape_keys is None:obj.shape_key_add(name='Basis')
    data=obj.data.shape_keys
    data.name=obj.name+'_wind'
    k=obj.shape_key_add(name=name,from_mix=False)
    k.slider_min=-1;k.slider_max=1.5
    for i,v in enumerate(obj.data.vertices): k.data[i].co=deform(*v.co)
    for frame,value in keys:
        k.value=value
        k.keyframe_insert('value',frame=frame)
    data.animation_data.action.name=obj.name+'_breeze'
def gusts(delay,amount=1):
    return [(f+delay,v*amount) for f,v in [(-8,.17),(4,.25),(15,.08),(23,.21),(31,.78),(36,.69),(42,.961),(49,.34),(56,.063),(61,.188),(69,.074),(78,.22),(86,.28),(92,.79),(97,.61),(103,.83),(110,.28),(115,.06),(126,.18)]]
def cloth(pos,ang,w,L,mat,trim,phase,over=.073,twist=.5,rad=0):
    # X across the edge, Y in, Z up. rad for curved pail rims.
    o=Part('bar_towel',pos,ang)
    cols,rows=(TOWEL_COLS,TOWEL_ROWS) if phase in (1,3) else (23,31)
    def surf(a,t):
        # smooth right-angle bend across rim
        s=t*L
        v=max(0,t)
        curl=sin(a*TAU*2.53+v*1.67+phase)+.38*sin(a*TAU*5.83+v*2.2)
        x=w*a*(.996-.115*v)+.023*sin(v*5+.41*phase)*v+.012*sin(phase)*v*v
        c=cos(twist*v+.15*v*sin(phase));sn=sin(twist*v+.15*v*sin(phase))
        b=min(1,max(0,s/.028))*pi/2
        # Keep the innermost 25 mm flat against the board. A longer
        # tail on tubs dips in and darkens where the terry stays damp.
        arch=min(1,max(0,(s+over)/.039))
        folds=.0015*(1-cos(a*TAU*4.2+phase))**2+.001*(1+curl)
        y=max(-s,0)-.017*sin(b)-(.008+.018*v)*curl*arch-.024*v
        y-=.014*v*sin(6*v+a*6+phase)
        y-=.007*sin(15*v+a*8+phase)*v
        x+=.009*sin(12*v+3*a+phase)*v
        x-=.012*sin(a*6+3*v)*v
        y-=.005*abs(curl)*exp(-v*4)*arch
        z=.00019+.017*(cos(b)-1)-max(s-.028,0)+folds*arch*(1-v)+v**3*(.034*a+.009*sin(a*12+phase))
        if rad:
            y+=rad*(1-cos(x/rad))
            z-=.047*max(0,-s/over-.23)**1.5
            z-=.004*v
        if phase==1:
            z+=v**2*(.063*a+.007*sin(v*11+a*8))
            y-=.018*arch*v*(1+sin(a*9+4*v))
            x+=.009*v**2*sin(a*11+2)
        if phase==3:
            z-=v**2*(.022*cos(4*a+1)+.009*sin(18*a))
            y-=.014*arch*v
        return x*c,y+x*sn,z
    # transverse folds with a flat anchored edge and striped woven borders
    vs=[]
    for j in range(rows+1):
        t=(j/rows)*(1+over/L)-over/L
        for i in range(cols+1):
            v=surf(i/cols-.5,t)
            vs.append(v)
    mindex={m:o.mats.setdefault(m,len(o.mats)) for m in (mat,trim,'cotton')}
    o.v.extend(vs)
    for j in range(rows):
        for i in range(cols):
            a=j*(cols+1)+i
            o.f.append((a,a+cols+1,a+cols+2,a+1))
            edge=i in (0,cols-1,3,cols-4) or j in (rows-2,rows-5,rows-6,2)
            if phase==1:
                edge=i in (0,3,cols-2,cols-4,cols-5) or j in (rows-2,rows-3,rows-7,rows-9,rows-10)
                if j>=rows-2 and i in (1,2,25,26):o.f.pop();continue
            if phase==3:
                edge=i in (0,1,5,cols-3) or j in (rows-4,rows-5,rows-7)
            stripe=i in (6,cols-7) and j%3
            o.idx.append(mindex[trim if edge else 'cotton' if stripe else mat])
            o.sh.append(True)
    for i in range(FRINGES):
        p=V(surf(u(-.5,.5),1))
        q=V((u(-.005,.005),u(-.006,.006),u(-.018,-.004)))
        o.pipe([p,p+q*.47,p+q+V((.002,u(-.004,.004),.0005))],[.0014,.00091,.00036],pick([mat,mat,trim]),5)
    if phase in (1,3):
        for k in range(12):
            a=-.48+.019*k if k<6 else .316+.017*(k-6)
            p=V(surf(a,1))
            v=.017+.021*sin(17*k)**2
            o.pipe([p,p+V((.002,-.003,-v*.44)),p+V((-.002,-.004,-v*.8)),p+V((.004,-.012,-v))],
                   [.0014,.00121,.00075,.00034],trim if k%4==0 else mat,4)
    obj=o.done()
    # Small real return hems, no subdivision multiplier
    mod=obj.modifiers.new(P+'selvedge','SOLIDIFY')
    mod.thickness=.00145;mod.offset=0
    ca,sa=cos(ang),sin(ang)
    def push(x,y,z):
        t=max(0,-z/L)
        if phase==1:
            d=.409*L*t**1.66
            return x+d,y-.034*t*t+.044*t*sin(18*x),z+.154*L*t**1.72+.031*x*t
        d=.32*L*t**1.56
        return x+d*(ca-.18*sa),y-d*(sa+.18*ca)-.11*L*t*t,z+.103*L*t**1.8
    def flutter(x,y,z):
        t=max(0,-z/L)
        return x+.046*L*t*t,y+.125*L*t**1.51*sin(18*x+6*t+phase),z+.043*L*t*t*cos(26*x+phase)
    wind_key(obj,'Lift',push,gusts(phase))
    wind_key(obj,'Loose end',flutter,[(f,.35*sin(.384*f+phase)+.47*cos(f*.21+phase*.6)) for f in range(-6,133,3)])
    if phase==3:suds_from_rag(obj,cols,rows)
    return obj
def table_edge(spec,x,y):
    X,Y,Z,degrees,w,d,h=spec
    a=radians(degrees)
    return (X+cos(a)*x-sin(a)*y,Y+cos(a)*y+sin(a)*x,Z+h)
def linens():
    cloth(table_edge(LOW,.039,-.321),radians(LOW[3]),.202,.347,'cotton','flannel',1,.058,-.57)
    cloth(table_edge(LANE,-.42,-.266),radians(LANE[3]-90),.214,.371,'stripe','cotton',-2,.045,.48)
    cloth((1.687,-3.067,F+.3964),0,.148,.231,'rag','cotton',3,.067,-.27,.209)
    cloth((-1.655,-2.972,F+.272),0,.13,.219,'cotton','stripe',-1,.056,.31,.157)
    cloth((2.721,-3.684,D+.295),0,.123,.208,'flannel','cotton',5,.047,-.45,.164)

# Newsprint is generated in memory. The front-page woodcut, brush headings and
# uneven columns are drawn in ink on pulp, then packed as a Blender image.
def newsprint():
    import numpy as np
    N=960
    H=1256
    art=np.zeros((H,N,4),dtype=np.float32)
    art[:]=(.89,.843,.73,1)
    rng=random.Random(SEED+17)
    def line(x1,y1,x2,y2,w=2,ink=.82):
        n=int(max(abs(x2-x1),abs(y2-y1)))+1
        for i in range(n+1):
            x=int(x1+(x2-x1)*i/n);y=int(y1+(y2-y1)*i/n)
            art[y-w:y+w,x-w:x+w,:3]=(.88-.73*ink,.83-.7*ink,.72-.61*ink)
    def rule(x,y,l,w=1):line(x,y,x+l,y,w)
    def column(x,y,cols,rows):
        # type at 2 to 4 pixels per character in frame. Use variable stroke density.
        for j in range(rows):
            last=cols-rng.randrange(2,cols) if j%9==7 else cols
            for i in range(last):
                if j%9==8 and i==0:continue
                X=x+21*i;Y=y+26*j
                for _ in range(rng.randint(4,9)):
                    a,b=rng.randrange(0,13,4),rng.randrange(1,13,4)
                    c,d=rng.choice([(a,15),(15,b),(0,b),(0,16)])
                    line(X+a,Y+b,X+c,Y+d,1,rng.uniform(.54,1))
    # The four characters read "Street market after the rain".
    headline=[
        [(1,1,15,1),(8,1,8,15),(2,5,14,5),(2,5,2,15),(14,5,14,15),(14,15,12,15),(4,7,6,9),(4,11,6,13),(10,7,12,9),(10,11,12,13)],
        [(14,1,4,3),(4,3,3,11),(3,11,1,15),(4,6,15,6),(6,9,14,9),(6,9,6,15),(6,14,14,14),(14,9,14,15)],
        [(4,1,1,5),(4,5,1,10),(3,8,3,15),(5,4,10,4),(7.6,1,7.6,7),(4.5,7,10.5,7),(5,10,10,10),(7.6,8,7.6,13),(4.5,14,10.5,13),(11,2,15,2),(11,6,16,6),(13.8,6,13.8,15),(13.8,15,11.5,15)],
        [(7,1,9,3),(1,4,15,4),(8,4,8,15),(3,7,13,7),(3,7,3,13),(13,7,13,13),(13,13,11,13)]
    ]
    for j,glyph in enumerate(headline):
        for x,y,xx,yy in glyph:
            a=84+195*j
            line(a+x*10,76+y*9,a+xx*10,76+yy*9,rng.randint(5,8),.99)
    for y in [43,53,240,248,1203]:
        rule(31,y,897,3 if y in (43,248) else 1)
    column(54,274,12,34);column(353,274,12,14);column(652,274,12,14)
    column(353,1044,12,5);column(652,1044,12,5)
    line(327,270,327,1188,1);line(626,270,626,643,1)
    # Halftone of the harbour and a junk under sail
    for y in range(654,1010,4):
        for x in range(350,910,4):
            q=(x-350)/560
            dark=.17 if y<906 else .43+.18*sin(x*.03+y*.34)
            if 854+38*sin(q*8)+22*sin(q*21)<y<906:dark=.58
            if 881+27*cos(q*11)+10*sin(q*61)<y<906:dark=.8
            if 938<y<972 and 456+(y-938)<x<832-(y-938)*1.32:dark=.99
            if 685<y<923 and 541<x<672 and y>681+(672-x)*.43:dark=.86 if y%24 else .58
            if 758<y<925 and 690<x<779 and y>759+(x-690)*.57:dark=.85
            if abs(x-678)<6 and y>676 and y<953:dark=.98
            ink=dark+rng.uniform(-.106,.1)
            art[y:y+3,x:x+4,:3]=(.88-.73*ink,.83-.70*ink,.72-.61*ink)
    for y in [646,1022]:rule(349,y,564,2)
    # full inner pages and a visible ruled notice panel
    cover=art.copy()
    art[:]=(.875,.823,.704,1)
    for y in [42,49,1207]:rule(35,y,892,2)
    for j in range(3):
        column(54+298*j,76,12,43)
    for x in (322,623):line(x,68,x,1183,1)
    art[380:706,343:608,:]=(.851,.812,.704,1)
    for y in [384,389,697,701]:rule(348,y,253,2)
    for x in [350,599]:line(x,383,x,699,2)
    for j in range(2):
        for x,y,xx,yy in headline[2+j]:
            line(381+90*j+x*5,406+y*5,381+90*j+xx*5,406+yy*5,3)
    column(371,514,10,6)
    art=np.concatenate((cover,art),axis=1)
    N*=2
    # Tea over yesterday's edition. Broken tidelines collect in the folds.
    yy,xx=np.ogrid[:H,:N]
    x=xx.astype('f')*.378/N-.189
    y=.151-yy.astype('f')*.302/H
    for cx,cy,rad in [(.094,.009,.034),(.082,.023,.036),(-.152,-.102,.025)]:
        d=np.hypot(x-cx,y-cy)
        edge=d-rad+.00071*np.cos(681*y+176*x)+.00074*np.sin(231*x-179*y)
        wet=np.exp(-(edge/.0016)**2)*(.21+.13*np.cos(92*x+48*y))+.143*np.clip(94*(rad-d),0,1)
        art[:,:,:3]*=1-wet[:,:,None]*np.array([.61,1.,1.42],dtype='f')
    damp=np.clip(28*(-y-.127+.004*np.cos(187*x)+.007*np.sin(62*x)),0,1)
    art[:,:,:3]*=1-damp[:,:,None]*np.array([.13,.19,.29],dtype='f')
    art[:,:,:3]+=np.random.default_rng(SEED).normal(0,.026,(H,N,1)).astype('f')
    img=bpy.data.images.new(P+'harbour',width=N,height=H,alpha=False)
    img.pixels.foreach_set(art[::-1].copy().reshape(-1))
    img.pack()
    m=material('edition','dad2ab',.71)
    tree=m.node_tree
    pic=tree.nodes.new('ShaderNodeTexImage')
    pic.image=img
    tree.links.new(pic.outputs['Color'],craft.principled(m).inputs['Base Color'])
    craft.principled(m).inputs['Sheen Weight'].default_value=.1

def newspaper():
    newsprint()
    ax,ay,az,theta=READ
    pt=(ax-.007,ay+.002,az+.45)
    angle=radians(theta-8)
    o=Part('unread_pages',pt,angle)
    # folded lower sheets
    for j in range(6):
        with o.frame((u(-.003,.004),u(-.004,.004),j*.00082),u(-.02,.018)):
            dogeared_stack(o,j)
    o.done()
    nx=27;ny=26
    def curl(a,b,k):
        t=a/.189
        v=b/.151
        # bend along a circular arc, diagonal wave follows the leading corner
        ang=.15+k*(.30-.34*v+.028*sin(pi*v-.55*k))
        start=.011+.089*k
        th=t*ang+start
        x=-.189*(sin(th)-sin(start))/ang
        z=.189*(cos(start)-cos(th))/ang
        z+=t**1.4*(.003*sin(6*v+2*t)+.003*cos(9*v*t)+.003*v)
        # Two broken ridges from an evening in a back pocket.
        fold=.007*exp(-abs(b-.006-.048*a)*114)+.0045*exp(-abs(b+.079+.074*a)*146)
        ear=.023*max(0,(a-b-.243)/.097)**2
        z+=fold*t+.0021*t**2*sin(29*v+4*t)+ear*(1-.71*k)
        return x+.38*ear,b+.006*k*t*t+.31*ear,.0075+z
    for j in range(3):
        o=Part(['back_issue','tea_page','loose_leaf'][j],pt,angle)
        sx=1 if j==1 else -1
        for iy in range(ny+1):
            y=(iy/ny-.5)*.302
            for ix in range(nx+1):
                x=ix/nx*.189
                z=.00545+.0007*j+.0018*(ix/nx)**1.7*(1+.9*sin(iy*.45+ix*.2))
                if j==2:o.v.append(curl(x,y,0))
                else:
                    z+=dogear(x*sx,y)
                    if j==0:z+=.0024*(ix/nx)**2*exp(-abs(y)*71)
                    o.v.append((x*sx,y,z))
        for iy in range(ny):
            for ix in range(nx):
                a=iy*(nx+1)+ix
                face=(a,a+1,a+nx+2,a+nx+1)
                o.f.append(face if sx>0 else face[::-1]);o.idx.append(0);o.sh.append(True)
        o.mats['edition']=0
        obj=o.done()
        uv=obj.data.uv_layers.new(name=P+'page')
        for loop in obj.data.loops:
            i=loop.vertex_index
            w=(i%(nx+1))/nx
            v=i//(nx+1)/ny
            # secondary columns of type on the inside leaves
            uv.data[loop.index].uv=(((1-w)*.5,v) if j==2 else
                                    (1-w*.5,v) if j==0 else
                                    (.5+w*.5,v))
        obj.modifiers.new(P+'stock','SOLIDIFY').thickness=.00037
        if j==0:
            def second_leaf(x,y,z):
                t=(-x/.189)**2.13*(.56-.44*y/.151)
                return x+.009*t,y+.002*t,z+.036*t
            wind_key(obj,'After the fold',second_leaf,[(f,k) for f,k in [(1,.008),(23,.043),(31,.34),(38,.83),(41,.55),(45,.96),(52,.17),(57,.023),(74,.04),(86,.14),(94,.35),(100,.66),(106,.8),(113,.11),(120,.01)]])
        if j==2:
            obj.shape_key_add(name='Basis')
            poses=[(1,.08),(7,.16),(14,.044),(20,.12),(25,.215),(29,.43),(34,.797),(37,.93),(40,.80),(45,.55),(51,.24),(58,.065),(62,.098),(68,.02),(75,.13),(80,.035),(86,.216),(91,.462),(95,.593),(98,.52),(103,.69),(108,.32),(114,.13),(120,.041)]
            for stage in range(1,6):
                k=obj.shape_key_add(name='Bend_%02d'%stage,from_mix=False)
                for i,v in enumerate(k.data):
                    v.co=curl((i%(nx+1))/nx*.189,(i//(nx+1)/ny-.5)*.302,stage/5)
                for f,a in poses:
                    k.value=max(0,1-abs(stage-5*a))
                    k.keyframe_insert('value',frame=f)
            def corner(x,y,z):
                t=max(0,(-x-y-.217)/.118)**2
                return x+.007*t,y+.005*t,z+.017*t
            wind_key(obj,'Dog ear',corner,[(f,.43+.4*sin(f*.44)+.14*sin(f*.35)) for f in range(-2,128,3)])
            keys=obj.data.shape_keys
            keys.name=P+'page_turn'
            keys.animation_data.action.name=P+'paper_in_draft'
    o=Part('intermission',pt,angle)
    # A chipped enamel mug and wire reading glasses pin the centre fold.
    with o.frame((.022,-.011,0)):
        tumbler(o,.058,.049,.091,.043,'glaze',.46,.007)
        o.pipe([(.097,.049,.08),(.122,.049,.085),(.131,.049,.078),(.132,.049,.049),(.118,.049,.029),(.096,.049,.029)],.005,'glaze',10)
        cup_transfer(o)
    with o.frame((.092,-.075,.011),.31):
        spectacles(o)
    o.done()
def cup_transfer(o):
    # A worn flowering branch, hand painted in two oxide colours on the mug.
    with o.frame((.058,.049,.0064),.96):
        def p(x,h):
            a=x/.04
            return ((.0357+h*.094)*sin(a),-(.0357+h*.094)*cos(a),h)
        for branch in [[(-.033,.036),(-.022,.041),(-.013,.052),(-.001,.058),(.011,.071),(.022,.077)],
                       [(-.013,.052),(-.015,.066),(-.022,.073)],[(-.022,.041),(-.001,.044),(.015,.054),(.034,.056)]]:
            o.pipe([p(*a) for a in branch],[.00148-j*.000145 for j in range(len(branch))],'ink',6)
        for x,h,r in [(-.017,.067,.008),(.004,.064,.009),(.023,.075,.0055),(.001,.046,.0068),(.023,.054,.007)]:
            for a,b in circle(5):
                o.ball(p(x+r*.61*a,h+r*.61*b),(.46*r,.37*r,.46*r),'rouge' if b<0 else 'spice',8,4)
            o.ball(p(x,h),(.0025,.0029,.0024),'ochre',7,4)
        for i in range(11):
            t=.65*sin(i*1.27)
            with o.frame(rot=t):
                o.ball((0,-.0422,.091),(.0019,.0014,.0017),'iron' if i%3 else 'stain',7,4)
        # one darker tea run from the lip
        o.pipe([p(.04,.089),p(.039,.082),p(.041,.077),p(.042,.066)],[.0014,.0012,.00082,.00044],'stain',5)

def spectacles(o):
    for s in sg:
        with o.frame((.032*s,0,0),s*.08):
            o.tor((0,0,0),.026,.0026,'lacquer',28,7,.815)
            o.lathe((0,0,0),[(.024,-.0007),(.025,.0002),(.020,.0015),(.011,.0019)],'glass',24,True,.805)
            o.ball((.027*s,.009,0),(.004,.005,.003),'brass')
            o.rod((.029*s,.009,-.003),(.029*s,.009,.007),.0018,'iron')
            o.pipe([(.029*s,.009,.005),(.028*s,.008,.012),(-.053*s,-.012*s,.014),(-.081*s,-.015*s,.008),(-.098*s,-.027*s,.004)],.00162,'brass')
            o.rod((-.081*s,-.015*s,.008),(-.098*s,-.027*s,.004),.0027,'lacquer')
    o.pipe([(-.009,.003,0),(-.004,.008,.002),(.004,.008,.002),(.009,.003,0)],.002,'brass')


def slipper(pos,ang,hand,m,strap,open_toe=True):
    o=Part('flip_flop' if open_toe else 'bath_slipper',pos,radians(ang))
    # variable sole outline and turned-up toe
    def outline(y):
        t=y/.125
        r=(.047+.006*sin((t-.12)*4)+.004*t)*max(.014,1-t**6)**.51
        dx=hand*(.009*cos(3.4*t)-.006*t)
        dz=(.008 if hand<0 else .022)*max(0,t)**3+.003*t*t
        return dx,r,dz
    def perimeter(scale,h):
        pts=[]
        for s in (1,-1):
            for j in range(21):
                y=(j*.0125-.125)*s
                x,r,z=outline(y)
                pts.append((x+s*r*scale,y*scale,z+h))
        return pts
    o.loft([perimeter(.985,-.0008),perimeter(1,.002),perimeter(1,.013),perimeter(.976,.016)],m,False)
    o.loft([perimeter(1.002,.005),perimeter(1.002,.009)],'salt' if open_toe else strap,False)
    for h in [-.0005,.0156]:
        v=perimeter(.977,h)
        o.add(v,[(i,i+1,40-i,41-i) for i in range(20)],m,True)
    for j in range(36):
        y=-.113+j*.0065
        x,r,z=outline(y)
        o.rod((x-r*.864,y,z+.0159),(x+r*.869,y,z+.0159),.00091,m,5)
    if open_toe:
        o.rod((hand*.014,.075,.018),(hand*.014,.075,.054),.0048,strap)
        for s in sg:
            o.pipe(strap_curve(s,hand),[.004,.007,.008,.008,.006],strap,10)
            o.rod((s*.044,-.024,.014),(s*.045,-.02,.023),.0048,'brass')
    else:
        for k in range(3):
            rows=[]
            for j in range(13):
                a=j*pi/12
                x,r,z=outline(.024+.023*k)
                rows.append([(x+(r+dx)*cos(a),.025+.023*k+y,z+.012+(.064-.008*k+dx)*sin(a)) for dx,y in [(-.002,-.013),(.003,-.013),(.003,.013),(-.002,.013)]])
            o.loft(rows,strap if k!=1 else 'salt')
    for j in range(15):
        y=u(-.11,.11);x,r,z=outline(y)
        o.blot((x+u(-.8,.8)*r,y,z+.0163),u(.001,.004),u(.002,.009),'mud',7)
    for j in range(16):
        y=u(-.111,.109)
        x,r,z=outline(y)
        a=x+hand*r*.99
        o.pipe([(a,y,z+.008),(a-.0002*hand,y+.002,z+.009),(a-.00055*hand,y+.006,z+.0094)],.00067,'stain' if j%2 else 'salt',4)
    o.done()
def scraps():
    o=Part('wet_paper')
    # Damped scraps adhere to the paving. Crumpled ends and one printed edge.
    sites=[(-.889,-3.586,F),(-1.016,-3.68,F),(-1.843,-3.736,F),(-.059,-2.753,F),(.332,-3.439,F),(.152,-3.46,F),
           (1.693,-3.031,F),(1.772,-3.125,F),(2.673,-2.785,D),(2.949,-3.14,D),(3.423,-2.27,D),(2.666,-3.685,D)]
    for idx,(x,y,z) in enumerate(sites[:PAPER_SCRAPS]):
        with o.frame((x,y,z+.0014),u(-3,3)):
            w=u(.019,.039);d=u(.013,.029);height=u(.007,.032)
            v=[]
            for i in range(9):
                t=(i/8-.5)*2
                for j in range(6):
                    a=(j/5-.5)*2
                    v.append((w*t+u(-.003,.003),a*d+u(-.002,.002),height*max(t,0)**1.4+.005*a*a+u(-.002,.002)))
            for i in range(8):
                for j in range(5):
                    b=6*i+j
                    if j==4 and i==idx%7:continue
                    stripe=['rouge','teal','weather','ink','rag','rouge','mud'][idx%7]
                    tone=['news','cotton','salt','milk','weather'][idx%5]
                    o.add([v[b],v[b+6],v[b+7],v[b+1]],[(0,1,2,3)],stripe if i==6 or (idx%3==1 and i==1) else tone)
    o.done()
def matchbox(o,p,theta):
    with o.frame(p,theta):
        o.box((.006,0,.006),(.052,.034,.012),'elm',.0008)
        o.box((0,0,.006),(.044,.037,.014),'news',.0009)
        o.box((0,-.0185,.006),(.039,.0004,.01),'stain',0)
        o.box((0,0,.01332),(.041,.032,.00039),'rouge',0)
        o.cyl((0,0,.01355),.013,.0003,'ochre',14)
        # tiny five-pointed red star
        o.add([((.011 if i%2==0 else .005)*sin(i*pi/5),(.011 if i%2==0 else .005)*cos(i*pi/5),.014) for i in range(10)],[tuple(reversed(range(10)))],'rouge')
        for j in range(6):
            o.rod((.022,j*.004-.011,.012),(.03,j*.004-.011,.012),.0014,'reed',5)
            o.ball((.03,j*.004-.011,.012),(.0025,.0018,.002),'ink',6,4)
def pocket_things(o,x,y,a):
    with o.frame((x,y,.001),a):
        matchbox(o,(0,0,0),.12)
        for j in range(4):
            with o.frame((.026+.015*j,-.028+u(-.014,.014),0),u(-.6,.45)):
                o.rod((0,-.013,0),(.003,.023,.0004),.00122,'reed',6)
                o.ball((.003,.023,.001),(.002,.003,.002),'ink' if j%2 else 'rouge',6,3)
        for j in range(5):
            with o.frame((-.026-.019*j,u(-.019,.026),.0003+j*.00045),u(.1,.8)):
                o.cyl((0,0,0),.011,.0015,'nickel' if j%3 else 'brass',18)
                o.tor((0,0,.0013),.009,.0006,'nickel',18,4)
                o.box((0,0,.00175),(.002,.01,.00038),'brass',0)
def small_things():
    slipper(SHOES[0][:3],*SHOES[0][3:],'rubber','teal')
    slipper(SHOES[1][:3],*SHOES[1][3:],'worn_sole','patina')
    slipper(SHOES[2][:3],*SHOES[2][3:],'jade','verm',False)
    slipper(SHOES[3][:3],*SHOES[3][3:],'verm','iron',False)
    scraps()
    for spec,j in [(LOW,0),(LANE,1)]:
        o=Part('matchbooks',table_edge(spec,0,0),radians(spec[3]))
        if j:pocket_things(o,.173,.189,-.39)
        else:pocket_things(o,.297,-.257,.09)
        o.done()

def string_bag():
    # Hand-knotted net full of small oranges, looped over an iron peg.
    x,y,z=table_edge(LOW,LOW[4]/2,0)
    hook=Part('bag_peg',(x,y,z-.054),radians(LOW[3]))
    hook.rod((-.053,0,0),(.035,0,0),.006,'oxide')
    hook.rod((.031,0,-.004),(.031,0,.015),.007,'iron')
    hook.done()
    o=Part('mandarins',(x+.023,y,z-.054),radians(LOW[3]))
    # net measured down from peg
    def point(t,a):
        r=.105*max(0,1-((t-.635)/.37)**2)**.48 if t>.52 else .105*(t/.52)**.92
        return (.077*min(1,t*2.1)+r*.85*cos(a),r*sin(a),-.355*t)
    for j in range(16):
        for s in sg:
            path=[point(k/24,j*TAU/16+s*k*.098) for k in range(4,25)]
            o.pipe(path,.00156,'cotton',5)
    for t in (.165,.183,.955):
        o.pipe([point(t,j*TAU/32) for j in range(33)],.0026,'reed',6)
    for j in range(4):
        a=pi*j*.5
        o.pipe([point(.185,a),(.01,.011*sin(a),-.016),(-.002,.01,.004),(-.004,0,.008),(-.002,-.01,.004),(.01,-.011,-.022),point(.185,a+.42)],.0038,'rag',7)
    for j in range(3):
        for i in range(4 if j!=2 else 3):
            a=j*.67+i*TAU/(3 if j==2 else 4)
            p=(.078+.044*cos(a),.053*sin(a),-.174-.061*j+u(-.009,.007))
            o.ball(p,(.037,.038,.034),pick(['rind','ochre','rind','scallion']),15,9)
            o.ball((p[0],p[1],p[2]+.033),(.007,.008,.003),'leaf',8,4)
    obj=o.done()
    for f,k in gusts(4):
        obj.rotation_euler.y=-k*.131
        obj.keyframe_insert('rotation_euler',index=1,frame=f)

def market_bag(pos,theta,w,h,mat):
    # cloth bag at a bench back, second over a table peg
    o=Part('work_bag',pos,theta)
    for s in sg:
        raw=[(-.32*w,s*.03,-.112),(-.042,.012,-.043),(-.026,.02,.0),(-.012,.044,.01),(0,.055,.002),(.012,.047,.008),(.023,.03,.001),(.051,.024,-.046),(.33*w,s*.028,-.109)]
        pts=[V(pt)+V((s*.004,0,0)) for pt in raw]
        for j in range(2):
            pts=[pts[0]]+[a.lerp(b,t) for a,b in zip(pts,pts[1:]) for t in (.23,.77)]+[pts[-1]]
        o.pipe(pts,.0056,'lacquer',9)
    rows=[]
    for j in range(16):
        t=j/15
        row=[]
        for i,(a,b) in enumerate(rounded(.5*w,.049,.031,5)):
            row.append((a*(.79+.197*sin(2.44*t))+.006*sin(t*4),b+.009*cos(a*78+3*t)+.009*sin(t*6.21+i*.33),-.096-h*(1-t)+.011*cos(i*.59)+.008*sin(4*t+i*.3)))
        rows.append(row)
    o.loft(rows,mat,True)
    o.pipe(rows[-1]+[rows[-1][0]],.0034,'cotton',6)
    for s in sg:
        path=[(s*w*.283,-.058+.004*sin(k*.506),-.102-h*k/10) for k in range(11)]
        o.pipe(path,.006,'lacquer',7)
        o.rod((s*w*.283,-.053,-.141),(s*w*.283,-.066,-.141),.007,'brass',9)
        for j in range(17):
            y=-.064+.004*sin(j*.298)
            o.rod((s*w*.284,y,-.101-h*j/17),(s*w*.284,y,-.106-h*j/17),.00091,'salt',5)
        for j in range(6):
            x=j*.012-.029
            o.rod((x,-.061,-.188+.022*s),(x+.007,-.061,-.188+.022*s),.00084,'weather',5)
    # Cotton piping on the gusset
    for idx in (1,11,13,22):
        o.pipe([row[idx] for row in rows],.0019,'cotton',5)
    o.pipe(rows[1]+[rows[1][0]],.0025,'lacquer',6)
    o.box((0,-.056,-.19),(.081,.006,.054),'elm',.002,.003,2)
    o.box((0,-.06,-.189),(.068,.003,.044),'cotton')
    o.box((-.002,-.062,-.183),(.043,.002,.007),'flannel',0)
    if mat=='flannel':
        # A pair of house keys kept on the strap
        with o.frame((-.283*w,-.070,-.151),(pi/2,0,.15)):
            o.tor((0,0,0),.013,.0017,'nickel',21,6)
            for j in range(2):
                with o.frame((-.001,-.011,.003*j),-.27+.54*j):
                    metal='brass' if j==0 else 'nickel'
                    o.tor((0,-.008,0),.008,.0031,metal,16,6)
                    o.box((0,-.032,0),(.0068,.036,.0026),metal,.00071)
                    o.box((.0014,-.032,.0013),(.00093,.034,.00054),'iron',.0002)
                    for k in range(3):
                        o.box((-.004,-.036-.005*k,0),(.004+.002*(k%2),.0035,.0024),metal,.00055)
    for j in range(2):
        o.box((-.011+.005*j,-.062,-.196),(.023,.0011,.0014),'mud',.0002)
    obj=o.done()
    wind_key(obj,'Corners',lambda x,y,z:(x+.041*max(0,-z/(h+.096))**1.5,y+.006*sin(15*z)*sin(14*x),z+.003*y),gusts(-4))

def handbags():
    string_bag()
    a=radians(CHAIR[3])
    market_bag((CHAIR[0]-.221*sin(a),CHAIR[1]+.221*cos(a),D+.687),a+pi,.219,.231,'flannel')
    p=table_edge(LANE,.451,-.1)
    o=Part('nail',p,radians(4))
    o.rod((-.08,0,-.054),(.028,0,-.054),.007,'iron')
    o.rod((.028,0,-.054),(.028,0,-.026),.006,'oxide')
    o.done()
    market_bag((p[0]+.041,p[1],p[2]-.051),radians(94),.274,.305,'rag')

def palm_fan():
    """Folded palmetto ribs. The cracked binding is darned with faded red thread."""
    x,y,z=RED[:3]
    z+=.412
    ang=.39
    o=Part('palm_fan',(x,y,z+.0061),ang)
    def blade(a,t):
        # 20 fan pleats. Warped, rising slightly on the outer leaves.
        length=.024+.224*max(0,cos(a*.965))**.67
        length+=.0013*sin(a*22)+.002*sin(a*12)
        r=.009+(length-.009)*t
        f=.0026*cos(40*a-.2)*t+.0016*sin(117*a)*t*t
        return r*sin(a),r*cos(a)-.11,.0031*t+.0043*sin(a*4+1)*t*t+.007*a*a*t*t+f+.003*sin(4*t)
    cols=FAN_RIB_STEPS;rows=11
    step=2.97/cols
    for i in range(cols):
        a=-1.482+i*step
        m=pick(['reed','salt','bamboo','reed','reed','salt'])
        v=[]
        for j in range(rows+1):
            t=j/rows
            if j==rows and i in (11,26,71):t=.852
            v.extend([blade(a,t),blade(a+step,t)])
        o.add(v,[(j*2,j*2+2,j*2+3,j*2+1) for j in range(rows)],m,True)
        if i%3==1:
            o.pipe([blade(a,t/10) for t in range(11)],.00094,'elm' if i%6==1 else 'reed',5)
    for t in (.65,.89,.986,1.0):
        o.pipe([blade(-1.482+i*step,t) for i in range(cols+1)],.0013 if t<1 else .0024,'cotton' if t<.9 else 'flannel',6)
    for i in range(0,cols,3):
        a=-1.482+i*step
        p=V(blade(a,.979));q=V(blade(a+.011,1))
        o.pipe([p,p+V((0,0,.0016)),q+V((0,0,.002)),q-V((0,0,.002))],.00076,'salt',5)
    o.pipe([(0,-.261,.0),(.001,-.218,0),(.001,-.164,.001),(0,-.114,.002),(0,-.069,.006),(0,-.011,.009),(0,.051,.009)], [.0076,.008,.0064,.0059,.0046,.0038,.0018],'bamboo',12)
    o.rod((0,-.262,0),(0,-.257,0),.0082,'lacquer',11)
    for j in range(10):
        with o.frame((0,-.123+j*.002,0),(pi/2,0,0)):
            o.tor((0,0,0),.0087,.00134,'flannel' if j%4 else 'cotton',12,5)
    with o.frame((0,-.25,0),(0,pi/2,0)):
        o.tor((0,0,0),.0089,.00137,'flannel',12)
    fan_lift(o.done())
    tip=V((x,y,z+.0061))+Matrix.Rotation(ang,3,'Z')@V((0,-.255,-.006))
    t=Part('good_luck',tip,ang)
    t.pipe([(0,0,0),(-.008,-.003,-.023),(-.004,.001,-.034),(0,.002,-.038),(.007,.001,-.029),(.006,-.003,-.016),(0,0,0)],.00152,'flannel',6)
    t.ball((0,0,-.041),(.006,.006,.007),'teal')
    t.ball((0,0,-.051),(.005,.005,.004),'brass')
    for j in range(15):
        a=j*TAU/15
        t.pipe([(0,0,-.054),(.003*cos(a),.003*sin(a),-.064),(.005*cos(a),.005*sin(a),-.081),(.011*cos(a),.009*sin(a),u(-.111,-.088))],.00115,'flannel' if j%5 else 'verm',5)
    obj=t.done()
    wind_key(obj,'Tassel',lambda x,y,z:(x+.025*min(1,abs(z)/.093)**1.55,y-.046*min(1,abs(z)/.09)**1.66,z+.013*(z/.104)**2),gusts(5))
    wind_key(obj,'Lull',lambda x,y,z:(x-.009*(z/.09)**2,y-.006*(z/.09)**2,z),[(f,sin(f*.34+.61)*.77) for f in range(-4,126,4)])

def wrapped_order():
    # Wax paper parcels tied in red cotton, one corner of a leaf sticks out.
    o=Part('takeaway',table_edge(LANE,.3,-.125),radians(LANE[3]-11))
    for j in range(2):
        with o.frame((.007*j,.004*j,.052*j),.17*j):
            o.box((0,0,.026),(.156,.109,.053),'news' if j==0 else 'salt',.009,.012,4)
            for s in sg:
                for k in sg:
                    o.add([(s*.073,k*.049,.051),(s*.078,k*.043,.015),(s*.079,0,.026),(s*.051,0,.054)],[(0,1,2,3)],'cotton')
                o.pipe([(-.072,s*.048,.05),(-.041,s*.042,.053),(.041,s*.043,.054),(.072,s*.047,.05)],.0011,'cotton',5)
    with o.frame((.072,0,.053),.29):
        o.add([(0,0,0),(.031,-.014,.002),(.04,.002,.016),(.036,.015,.012)],[(0,1,2),(2,3,0)],'leaf',True)
    for s in sg:
        o.pipe([(.036*s,-.038,.001),(.039*s,-.056,.009),(.041*s,-.056,.056),(.043*s,-.051,.099),(.04*s,-.044,.106),(.043*s,.046,.106),(.041*s,.062,.097),(.039*s,.057,.011),(.036*s,.043,.002)],.0019,'flannel',7)
    o.pipe([(-.073,0,.003),(-.078,0,.009),(-.078,.001,.09),(-.071,.002,.105),(.074,-.009,.107),(.085,-.011,.098),(.082,-.007,.013),(.076,-.009,.003)],.00217,'flannel',7)
    o.pipe([(-.044,-.01,.107),(-.071,-.025,.131),(-.058,-.008,.146),(-.042,.002,.111),(-.027,.017,.12),(-.014,.013,.134),(-.018,-.003,.131),(-.044,-.01,.107)],.0018,'flannel',7)
    o.done()

def bill():
    # A damp tally, loose outside corner flaps but the fold is pinned with change.
    angle=radians(LOW[3]+13)
    p=table_edge(LOW,-.367,-.227)
    o=Part('tally',p,angle)
    def paper(x,y):
        t=max(0,-x/.09)
        return (x,y,.00041+.0031*t**2+.0015*sin(95*y+34*x)*t+.0045*t**5*(1-8*y))
    for j in range(2):
        with o.frame((.002*j,.003*j,.00044*j),-.06*j):
            v=[paper(i*.008-.09,k*.008-.04) for k in range(11) for i in range(16)]
            o.add(v,[(i,i+1,i+17,i+16) for i in range(len(v)-17) if (i%16)<15],'news' if j else 'salt',True)
    for j in range(7):
        y=-.029+j*.0103
        path=[V(paper(-.077+.01*i,y))+V((0,0,.00069)) for i in range(11)]
        o.pipe(path,.00049,'rouge',4)
    for x in (-.047,-.006):
        o.pipe([V(paper(x,j*.01-.029))+V((0,0,.00082)) for j in range(7)],.00041,'rouge',4)
    for i in range(4):
        for j in range(3):
            x=-.072+.031*j;y=.023-i*.01
            for k in range(1+i%3):
                a=V(paper(x+.006*k,y+.001))+V((0,0,.00091))
                o.rod(a,a+V((.003,-.005,.00014)),.00084,'ink',5,.0005)
    for i in range(3):
        x=.007+.005*i;y=-.009+.0009*i
        o.cyl((x,y,.0008+i*.00175),.011,.00177,'nickel' if i==1 else 'brass',20)
        o.tor((x,y,.00249+i*.00175),.01,.00042,'brass',20,4)
    obj=o.done()
    def tuck(x,y,z):
        f=max(0,(-x-.012)/.08)
        return x+.022*f*f,y+.003*f*f,z+.049*(1-7*y)*f**1.7
    wind_key(obj,'Turn',tuck,gusts(-4))
    wind_key(obj,'Twitch',lambda x,y,z:(x+.004*max(0,-x/.09)**3,y,z+.015*max(0,-x/.09)**2),[(f,.35+.32*sin(f*.5)) for f in range(-3,124,3)])

def peanut(o,p,a,split):
    with o.frame(p,a):
        rows=[]
        for j in range(9):
            x=.0038*(j-4)
            r=[.0015,.005,.0063,.0057,.0046,.0062,.0072,.0056,.0021][j]
            rows.append([(x,r*c,.0067+r*s+x*.04) for c,s in circle(9)])
        o.loft(rows,'straw' if not split else 'salt')
        for i in range(3):
            o.pipe([row[i] for row in rows],.00053,'shell',4)
        if split:
            o.ball((-.007,.008,.004),(.0061,.0041,.0037),'spice',8,4)
            o.ball((.007,.013,.004),(.0067,.004,.0038),'spice',8,4)

def supper_scraps():
    # Shells against the edge of a tin plate, spring onions dropped while serving
    o=Part('peanuts',table_edge(LANE,-.074,-.225),radians(LANE[3]))
    o.lathe((0,0,-.0004),[(.049,0),(.054,.003),(.081,.013),(.085,.017),(.084,.019),(.079,.015),(.052,.005),(.046,.004)],'nickel',28)
    o.tor((0,0,.018),.084,.0016,'nickel',28,5)
    for i in range(PEANUT_COUNT):
        a=i*2.4;r=.014*sqrt(i)
        peanut(o,(r*cos(a),r*sin(a),.004+.009*(i%3==0)),a+.53,i%2==0)
    for i in range(8):
        peanut(o,(u(-.025,.102),u(-.091,-.064),.0004),u(0,3.14),True)
    o.done()
    o=Part('leavings',table_edge(LOW,0,0),radians(LOW[3]))
    for i in range(6):
        peanut(o,(-.119+.017*i,-.096+u(-.031,.003),0),u(.2,2.8),True)
    # crushed sprig, paper tab from the bottle seal
    with o.frame((.25,.069,.0016),-.82):
        o.pipe([(-.048,-.003,.002),(-.032,-.001,.002),(-.018,0,.0017),(.004,.001,.004),(.025,-.002,.006),(.056,.011,.003)],.00171,'scallion',5)
        for i in range(5):
            with o.frame((.016*i-.02,0,.003),(-1 if i%2 else 1)*u(.3,1.75)):
                o.add([(0,0,0),(.009,-.009,.002),(.023,-.005,.004),(.03,0,-.002),(.013,.009,.004),(.015,0,.006)],
                      [(0,1,5),(5,1,2),(5,2,3),(5,3,4),(0,5,4)],'frond',True)
    for j in range(17):
        x=u(.17,.358);y=u(-.048,.004)
        o.ball((x,y,.0016),(.0022,.0046,.0019),pick(['scallion','riceball','chili','shell']),7,3)
    with o.frame((.397,-.19,0),.4):
        o.cyl((0,0,.0036),.014,.0016,'brass',19)
        o.cyl((0,0,.0051),.012,.00065,'cotton',18)
        for i in range(17):
            with o.frame(rot=i*TAU/17):
                o.rod((.013,0,.003),(.0157,0,.009),.0024,'rouge',5,.0021)
        o.cyl((0,0,0),.012,.004,'rouge',16)
    o.done()

def runs():
    """Beads advance by stick-slip along the front face and lodge at the seam."""
    x,y,h=base.STOOL
    a=radians(base.STOOL_DEG)
    for j,(xp,rad,start) in enumerate(BEAD_RUNS):
        pathY=-.15+.0014
        o=Part('hanging_bead',(x,y,h),a)
        o.ball((0,0,0),(rad,.79*rad,rad*1.39),'drops',15,8)
        obj=o.done()
        for frame,t,k in [(1,0,.62),(start,0,.92),(start+3,.056,1.06),(start+8,.50,1.27),(start+12,.69,.94),(start+21,.74,1.03),(start+27,.97,1.16),(start+31,1,.88),(120,1,.91)]:
            z=-.0172-.038*t
            px=xp+.0019*sin(4.4*t)
            py=pathY-.0014*t
            obj.location=(x+cos(a)*px-sin(a)*py,y+sin(a)*px+cos(a)*py,h+z)
            obj.scale=(1,1,k)
            obj.keyframe_insert('location',frame=frame)
            obj.keyframe_insert('scale',index=2,frame=frame)

def rack_wear():
    # Little riveted repairs, water trails and a piece of cotton wadding on the washing ledge
    o=Part('wash_splashes',(1.69,-2.858,F+.226),radians(8))
    rr=random.Random(SEED+81)
    for i in range(47):
        a=rr.uniform(-2.99,.46)
        with o.frame(rot=a):
            z=rr.uniform(.023,.145)
            r=.1672+.25*(z-.016)
            l=rr.uniform(.003,.023);w=rr.uniform(.00051,.0026)
            o.add([(r,0,z),(r+.25*l,-w,z+l),(r+.25*l+.0002,w,z+l),(r+.0016,w*.69,z+.005)],
                  [(0,1,2,3)],'nickel' if i%3 else 'oxide')
            if i%3:
                o.ball((r,0,z),(w*.71,w,w*1.59),'drops',9,4)
    # Wire repair around the rack, held with a half hitch
    for k in range(6):
        y=-.131+.0037*k
        o.pipe([(.143,y,.174),(.142,y,.188),(.151,y,.19),(.157,y,.183),(.156,y,.17),(.149,y,.169),(.143,y,.174)],.00165,'iron',5)
    for j in range(6):
        with o.frame(rot=-2.87+.147*j):
            o.pipe([(.191,-.006,.114),(.198,-.002,.133),(.202,0,.143),(.209,0,.161)],.00102,'oxide',5)
    # Small islands of soap bubbles on the exposed rinse
    for j in range(9):
        a=-2.92+.266*j
        with o.frame(rot=a):
            for i in range(8):
                r=.0016+rr.random()**2*.006
                x=rr.uniform(.161,.184)
                y=rr.uniform(-.015,.015)
                o.ball((x,y,.11-r*.19),(r,r,r*.89),'glass' if i%3 else 'rice',8,4)
                if i%3==0:o.tor((x,y,.111),r,.00043,'milk',8,4)
    o.done()

def old_shoes():
    # rubber straps discoloured from sunlight, cast buckle dots, worn heels
    for x,y,z,angle,hand in SHOES[:2]:
        o=Part('rubber_straps',(x,y,z),radians(angle))
        for s in sg:
            v=[]
            path=strap_curve(s,hand)
            if hand<0 and s==1:
                for i in range(4):
                    with o.frame((.044-.00072*i,-.011+.003*i,.023+i*.001),(-.95,0,.62)):
                        o.tor((0,0,0),.0075,.00164,'cord',8,4)

            for t,off in enumerate(path):
                p=V(off)
                dr=(V(path[min(t+1,4)])-V(path[max(t-1,0)])).normalized()
                lateral=dr.cross(V((0,0,1))).normalized()
                v.append(p+.0065*V((0,0,1))+.003*lateral)
            o.pipe(v,.00145,'streak',6)
            for i in range(9):
                pt=V(path[1]).lerp(V(path[2]),i/10)
                o.ball((pt.x+s*.006,pt.y,pt.z+.002),(.00162,.00185,.00184),'streak',6,3)
            for i in range(12):
                yy=-.085+i*.009
                dx=hand*(.009*cos(3.4*yy/.125)-.006*yy/.125)
                o.blot((dx+.023*s,yy,.0165+.003*(yy/.125)**2),.0081,.0026,'mud' if i%3==1 else 'rubber',7)
        o.done()

def dried_rings():
    # Repeated overlapping cup marks beside the bowls. Width varies with distance
    # around each print to mimic water left by a chipped foot rather than a torus.
    for spec,sites in [(LOW,((-.133,-.245),(.12,.068),(.374,-.029))),
                       (LANE,((-.221,-.195),(-.159,-.466),(.165,.221)))]:
        o=Part('tea_stains',table_edge(spec,0,0),radians(spec[3]))
        for j,(x,y) in enumerate(sites):
            for k in range(2):
                r=.029+.003*j+.002*k
                a=.7+j*.54+2.54*k
                X=x+.028*k*cos(a);Y=y+.014*k*sin(a)
                v=[];f=[]
                for t in range(39):
                    b=5.63*t/38+a
                    w=.00113+.00063*sin(8*b)+.00035*sin(21*b)
                    for s in sg:
                        rd=r+s*w+.00056*sin(9*b+.27)
                        v.append((X+rd*cos(b),Y+rd*sin(b),.00031+k*.00023))
                    if t>0:f.append((t*2-2,t*2-1,t*2+1,t*2))
                o.add(v,f,'wet' if k else 'residue')
            for i in range(8):
                b=u(.2,6.28);r=u(.022,.048)
                o.blot((x+r*cos(b),y+r*sin(b),.00035+i*.00003),u(.0007,.0027),u(.0007,.0021),'wet',8)
        o.done()

def handle_strap():
    # Waterproof tie hanging from the closed umbrella.
    at=UMBRELLA
    o=Part('umbrella_tie',at)
    with o.frame((-.023,.045,.007),(-.20,-.13,-.23)):
        o.rod((.007,-.047,.381),(.013,-.052,.38),.005,'brass',8)
        v=[]
        for j in range(20):
            t=j/19
            for i in range(4):
                u=i/3-.5
                v.append((.006+.045*t+.027*t*t+.026*u,
                          -.048-.012*sin(t*5.16)-.009*t+.011*u*cos(t*5.7),
                          .383-.182*t+.011*u))
        o.add(v,[(i,i+4,i+5,i+1) for i in range(76) if i%4<3],'twill',True)
        for k in (0,3):
            o.pipe([v[j*4+k] for j in range(20)],.00091,'stripe',5)
        p=V(v[-3])
        o.ball(p,(.005,.002,.005),'brass',9,4)
    obj=o.done()
    def lift(x,y,z):
        v=max(0,min(1,(.375-z)/.172))
        return x+.074*v*v,y-.029*v,z+.057*v*v
    wind_key(obj,'Strap',lift,gusts(7))
    wind_key(obj,'Twist',lambda x,y,z:(x,y+.01*max(0,(.375-z)/.17)*sin(19*z),z+.002),[(f,.68*sin(f*.34)) for f in range(-5,125,4)])

def crate_repairs():
    o=Part('crate_repair',CRATE,radians(-13))
    # a missing slat secured with string, woven through the grip
    for k in range(6):
        x=-.09+.005*k
        o.pipe([(x,-.12,.058),(x,-.117,.097),(x,-.12,.179),(x,-.129,.198),(x,-.14,.196),
                (x+.001,-.143,.141),(x+.005,-.14,.079),(x+.006,-.127,.059),(x+.006,-.12,.056)],.0024,'cotton' if k!=2 else 'cord',5)
    for s in sg:
        for j in range(3):
            y=s*.112
            for z in (.058,.134):
                o.rod((.157,y+j*.002,z),(.16,y+j*.002,z-.013),.00187,'iron',6)
    # worn stencilled arrows on the crate
    for j in range(2):
        yy=-.022+j*.045
        o.add([(.158,yy-.003,.029),(.158,yy+.003,.029),(.158,yy+.003,.051),(.158,yy+.011,.051),(.158,yy,.064),
                   (.158,yy-.011,.051),(.158,yy-.003,.051)],[(0,1,2,3,4,5,6)],'salt')
    o.pipe([(-.079,-.14,.163),(-.095,-.161,.15),(-.098,-.168,.161),(-.083,-.144,.164),
            (-.05,-.151,.153),(-.048,-.164,.16),(-.082,-.145,.164),(-.093,-.15,.126),(-.1,-.15,.075)],.00213,'cotton',5)
    o.done()

def shelf_provisions():
    """The two low rails carry a rack of different offcuts. A market bag and
    a three-tier enamel lunch carrier wait there out of the rain."""
    o=Part('short_boards',LOW[:3],radians(LOW[3]))
    for j in range(6):
        with o.frame((-.266+.106*j,u(-.014,.007),.1524),u(-.009,.009)):
            o.box((0,0,.0065),(.098,u(.575,.612),.013),['split','elm','split','weather','split','jade'][j])
            for s in sg:
                nail(o,.032*s,-.26,.013)
    o.done()
    o=Part('lunch_carrier',LOW[:3],radians(LOW[3]))
    with o.frame((.134,-.166,.1651),.48):
        for j in range(3):
            with o.frame((.001*sin(j*4),.0005*cos(j),.061*j),.015*j):
                o.lathe((0,0,0),[(.08,0),(.087,.002),(.091,.008),(.092,.053),(.095,.058),(.094,.061),(.085,.062)],
                        ('rice','teal','rice')[j],28)
                o.lathe((0,0,.05),[(.0919,0),(.095,.005),(.096,.009),(.094,.012)],'nickel',28,False)
                o.lathe((0,0,.013),[(.0913,0),(.0915,.003)],'rouge' if j!=1 else 'milk',28,False)
                for k in range(15):
                    with o.frame(rot=u(-1.3,1.3)):
                        z=pick([.051,.014,.009])+u(-.004,.006)
                        o.add([(-u(.001,.006),-.0921,z),(-.001,-.0923,z-.002),(.003,-.0923,z+.001),(0,-.0921,z+.003)],[(0,1,2,3)],pick(['iron','stain','oxide']))
        o.lathe((0,0,.182),[(.095,0),(.096,.003),(.091,.01),(.069,.014),(.063,.011)],'nickel',28)
        o.box((0,0,.198),(.168,.024,.007),'iron')
        o.pipe([(-.055,0,.197),(-.052,0,.226),(-.046,0,.235),(.044,0,.235),(.051,0,.23),(.053,0,.197)],.0048,'nickel',8)
        o.rod((-.042,0,.235),(.04,0,.235),.011,'lacquer',11)
        for s in sg:
            o.box((s*.096,0,.093),(.0044,.024,.17),'iron')
            o.box((s*.095,0,.168),(.011,.03,.036),'nickel')
            o.rod((s*.097,-.019,.175),(s*.097,.019,.175),.005,'brass')
            o.pipe([(s*.1,0,.17),(s*.098,0,.198),(s*.086,0,.204),(s*.066,0,.2)],.004,'nickel')
            o.box((s*.095,0,.022),(.009,.031,.021),'oxide')
            o.rod((s*.095,0,.02),(s*.104,0,.02),.005,'nickel')
        with o.frame((0,-.0933,.091),(pi/2,0,0)):
            for x in (-.008,.008):
                o.pipe([(x-.012,0,0),(x,.012,0),(x+.012,0,0),(x,-.012,0),(x-.012,0,0)],.0014,'salt',5)
    o.done()
    # Woven polypropylene, irregular concertina folds on an overstuffed bag.
    o=Part('check_bag',LOW[:3],radians(LOW[3]))
    with o.frame((-.147,-.086,.1651),-.137):
        def side(a,t):
            x=cos(a);y=sin(a)
            rad=1-.105*t+.079*sin(t*3.4)+(.034+.077*t)*sin(8*a+5*t)+.048*cos(15*a+6*t)
            return (x*.144*rad+.011*t,y*.121*rad+.021*t*t,
                    t*(.171+.031*sin(a*3+.2)+.016*sin(a*6)+.009*sin(a*11)))
        n=60
        cols=['stripe','stripe','cotton','flannel','cotton','stripe','cotton','cotton','flannel','flannel','cotton','stripe']
        rows=['stripe','cotton','flannel','cotton','cotton','stripe','stripe','cotton','flannel','cotton','stripe','stripe','cotton','flannel','cotton','cotton','stripe','flannel']
        verts=[side(i*TAU/n,j/len(rows)) for j in range(len(rows)+1) for i in range(n)]
        for m in sorted(set(cols)):
            faces=[]
            for j,b in enumerate(rows):
                for i in range(n):
                    k=i+j*n; q=(i+1)%n+j*n
                    tone=cols[i%12] if b=='cotton' or (j+i)%2 else b
                    if tone==m:faces.append((k,q,q+n,k+n))
            o.add(verts,faces,m,True)
        o.pipe([side(i*TAU/n,1) for i in range(n+1)],.003,'flannel',5)
        for a in (0,pi):
            start=V(side(a-.69,1));end=V(side(a+.69,1))
            o.pipe([start,start+V((.03*cos(a),0,.022)),V((.17*cos(a),-.012,.209)),end+V((.012*cos(a),0,.021)),end],.005,'stripe')
        o.ball((0,0,.108),(.121,.096,.039),'frond',12,5)
        for j in range(4):
            with o.frame((-.062+.034*j,-.015,.113),(.4,-.77+.54*j,u(-1,1))):
                o.lathe((0,0,0),[(.012,0),(.024,.036),(.021,.07),(.012,.082),(.007,.093)],'riceball',10)
        for j in range(22):
            a=u(-3.1,3.1)
            with o.frame((.05*cos(a),.039*sin(a),.125),a):
                length=u(.068,.178);height=u(.065,.118)
                leaf=[]
                for i in range(10):
                    t=i/9
                    width=.018*(.13+sin(t*pi)**.7)*(1+.24*sin(19*t+j))
                    for s in sg:
                        leaf.append((length*t, s*width+.014*sin(t*6)*t,height*sin(t*2.31)-.09*t**4+.005*s*sin(21*t)))
                o.add(leaf,[(i,i+2,i+3,i+1) for i in range(0,18,2)],pick(['leaf','scallion','frond']),True)
                if j%3==0:o.pipe([(V(leaf[i])+V(leaf[i+1]))*.5 for i in range(0,18,2)],.0016,'scallion',4)
    o.done()

def bowl_traces(o,r,h,variant):
    # Follow the inner and outer slopes very near the lip. The bowl obscures
    # its own bottom from a seated observer across the street.
    rr=random.Random(19857+int(r*10000)+variant)
    for i in range(2 if o.name=='SEATS_late_lunch' else 1):
        a=rr.uniform(-2.9,2.3)
        start=rr.uniform(.73,.823)
        smear=[]
        for j in range(16):
            t=a+.036*j
            b=start+.012*sin(7*t)+rr.uniform(-.012,.012)
            for s in (0,1):
                z=b+s*rr.uniform(.021,.078)
                rad=(.786+.15/.28*(z-.57))*r-.00068
                if z>.85:rad=.936*r+(r-.0042-.936*r)*(z-.85)/(.15-.0018/h)-.0006
                smear.append((rad*cos(t),rad*sin(t),z*h))
        o.add(smear,[(2*j,2*j+1,2*j+3,2*j+2) for j in range(15)],'broth' if i else 'stain',True)
    for i in range(3):
        with o.frame(rot=rr.uniform(-3,3)):
            path=[(.89*r,.001,h*.695),(.933*r,0,h*.85),(r-.005,.003,h-.0017),
                  (r-.0025,.0024,h+.00036),(r+.00025,.002,h-.001),(r,0,h-.004),(.945*r,-.002,h*.81),(.89*r,-.003,h*.69)]
            o.pipe(path[:rr.randint(5,8)],[.0016,.0012,.00103,.0014,.00165,.0012,.001,.00072],'residue' if i==1 else 'broth',4)
            for j in range(3):
                t=rr.uniform(-.14,.2)
                o.ball(((r-.003)*cos(t),(r-.003)*sin(t),h+.00035),(.0018,.0014,.00074),'stain' if j else 'chili',5,2)

def yesterday_tea(o,h,r):
    # A freehand good fortune symbol below the two lines around the rim.
    strokes=[[(1,12),(2,11)],[(0,10),(3.6,10),(2.5,7.5),(-.4,5.1)],[(2.1,8),(2,0)],[(2,7.2),(3.7,5.4)],
             [(4.3,11.4),(12.3,11.6)],[(5.3,7.4),(5.3,9.9),(11.5,10.1),(11.4,7.6),(5.4,7.4)],
             [(4.7,.3),(4.6,6),(12.1,6.2),(12,.5),(4.7,.3)],[(4.8,3.4),(12,3.5)],[(8.4,6),(8.3,.4)]]
    with o.frame(rot=.86):
        for stroke in strokes:
            path=[]
            for x,y in stroke:
                t=(x-6)*.075;z=.031+.00249*y
                rad=.84*r+.16*r*(z-.009)/(h-.012)+.00068
                path.append((rad*sin(t),-rad*cos(t),z))
            o.pipe(path,.00133,'rouge',5)
        for j in range(2):
            o.lathe((0,0,0),[(r*.99,h-.008-j*.003),(r*.994,h-.007-j*.003)],'rouge',24,False)
        for s in sg:
            with o.frame(rot=s*.87):
                o.pipe([(0,-.036,.066),(.006,-.035,.048),(-.002,-.033,.036)],.0011,'cobalt',5)
                for t in range(4):
                    o.ball((.004*(-1)**t,-.0345,.041+.0056*t),(.005,.0018,.002),'leaf',6,3)

def noodles():
    # A pickup left hanging over the near lip, the oily surface broken by
    # thin, loose strands, squares of chilli and scallion curls.
    o=Part('unclaimed_supper',table_edge(LOW,.274,-.129),radians(LOW[3]))
    level=.059
    o.lathe((0,0,level),[(.073,-.009),(.085,0),(.0855,.001),(.083,0),(.075,-.00033)],'broth',32)
    for j in range(16):
        a=u(-pi,pi)
        coords=[]
        for k in range(24):
            t=k/23
            ang=a+t*4.21
            r=.03+.021*sin(3.2*t+1.88*j)+.009*cos(11*t+j)
            x=r*cos(ang)+.019
            y=.79*r*sin(ang)+.008
            z=level-.003+(.012+.004*sin(1.5*j+8*t))*sin(pi*t)+.0035*cos(t*19+j)
            coords.append((x,y,z))
        o.pipe(coords,u(.0015,.0021),'strand',5)
    for i in range(24):
        x=u(-.057,.055);y=u(-.044,.042)
        with o.frame((x,y,level),u(0,TAU)):
            if i%4==1:
                o.tor((0,0,.001),u(.003,.006),.00158,'scallion',8,4,u(.6,1.21))
            elif i%4==2:
                o.box((0,0,.001),(.005,.009,.0038),'chili',.0008)
            else:
                o.ball((0,0,0),(u(.003,.007),u(.003,.007),.0015),'sugar',7,3)
    for j in range(7):
        with o.frame((u(.005,.038),u(-.012,.018),.069),u(-2,3)):
            o.add([(-.014,-.004,-.005),(-.013,.003,.001),(0,.007,.002),(.017,.004,-.002),(.019,-.004,.004),(.001,-.004,.007)],
                  [(1,0,5,2),(2,5,4,3)],'frond' if j%2 else 'leaf',True)
    with o.frame(rot=-.38):
        o.pipe([(.027,.003,.07),(.049,-.004,.071),(.082,.008,.069),(.088,.006,.073),(.093,.002,.073),(.096,-.003,.069),
                (.096,-.004,.043),(.094,.003,.021),(.097,.005,.008),(.105,.006,.002),(.121,-.003,.002),
                (.119,-.017,.002),(.11,-.023,.002),(.105,-.017,.002)],.00186,'strand',7)
        for i in range(9):
            o.blot((u(.082,.129),u(-.034,.019),.00057),u(.001,.006),u(.001,.003),'sugar',7)
    o.done()
    # Chips at the stopper, little seams on the cap and a cold sweat.
    o=Part('condensation',table_edge(LOW,0,0),radians(LOW[3]))
    with o.frame((.303,.218,0)):
        for i in range(17):
            with o.frame(rot=i*TAU/17):
                o.rod((.014,0,.223),(.0156,0,.212),.00156,'rouge',5)
        for j in range(18):
            with o.frame(rot=u(-.7,2.3)):
                z=u(.122,.134) if j%2 else u(.006,.033)
                rad=u(.0008,.0026)
                o.ball((0,-.033,z),(rad,.65*rad,1.3*rad),'drops',6,3)
    with o.frame((.349,.081,0)):
        for j in range(19):
            with o.frame(rot=u(-.66,2.6)):
                z=u(.014,.079)
                r=.033*(.84+.16*(z-.009)/.091)
                rad=u(.001,.0025)
                o.ball((0,-r,z),(rad,.67*rad,rad*u(1.1,2.2)),'drops',7,3)
        o.lathe((0,0,0),[(.03298,.099),(.0333,.101),(.0327,.1026),(.031,.1027)],'glass',32,False)
        o.lathe((0,0,0),[(.028,.069),(.0286,.071),(.026,.069)],'sugar',26,False)
    o.done()

def impact_marks():
    """Crazing, a whitewash splash and an old split. Project the marks onto
    the actual curved surface so they follow the pressings in the skirt."""
    from mathutils.bvhtree import BVHTree
    me=bpy.data.objects[P+'leak_stool'].data
    shell=BVHTree.FromPolygons([v.co for v in me.vertices],
            [tuple(p.vertices) for p in me.polygons if me.materials[p.material_index]==M['blue']])
    o=Part('stress_marks',base.STOOL,radians(base.STOOL_DEG))
    def project(x,z,stand=.00031):
        hit=shell.ray_cast(V((x,-.26,z)),V((0,1,0)),.13)[0]
        if hit is None:return None
        return (x,hit.y-stand,z)
    def paint(points,ink,height=.00036):
        vertices=[project(x,z,height) for x,z in points]
        if None in vertices:return
        if max(p[1] for p in vertices)-min(p[1] for p in vertices)>.005:return
        o.add(vertices,[tuple(range(len(vertices)))],ink)
    def blot(x,z,r,ink,stretch=1):
        pts=[]
        for a,b in circle(11):
            dr=r*u(.54,1.21)
            pts.append((x+a*dr,z+b*dr*stretch))
        paint(pts,ink,u(.00031,.00047))
    # Long half-healed crack across the rib, fine forks run towards the arch.
    for i,(x,z,dx,dz,n) in enumerate([(.066,-.105,.046,.067,32),(.085,-.077,-.038,.012,17),(-.084,-.144,-.018,.059,22)]):
        pts=[]
        for k in range(n+1):
            t=k/n
            pts.append((x+dx*t+u(-.0014,.0014)+.002*sin(12*t),z+dz*t+u(-.001,.001)))
        for k in range(n):
            a,b=pts[k];c,d=pts[k+1]
            width=.00121*(1-k/n)**.61
            p,q=width*(1 if i!=1 else .15),width*(.22 if i!=1 else .92)
            paint([(a-p,b-q),(a+p,b+q),(c+p,d+q),(c-p,d-q)],'shadow',.00069)
            paint([(a-p*2,b-q*2),(a-p,b-q),(c-p,d-q),(c-p*2,d-q*2)],'scratch',.00056)
            if k%6==1:
                paint([(a-p,b),(a+.008,b+.004),(a+p,b)],'deep',.00056)
    for j in range(54):
        a=u(-3.14,3.14)
        r=.026*R.random()**1.42
        blot(-.079+r*cos(a),-.041+r*.71*sin(a),.0007+.004*R.random()**3,pick(['chalk','chalk','wax','rubbed']),u(.71,1.83))
    for x,z in [(-.082,-.038),(-.066,-.047),(-.088,-.04)]:
        paint([(x-.0017,z),(x+.0017,z),(x+.002,z-.012),(x+.001,z-.017)],'wax')
        blot(x+.001,z-.017,.0014,'chalk',1.56)
    for i in range(36):
        x=u(-.12,.127);z=u(-.052,-.008)
        length=u(.006,.035);h=u(-.004,.004)
        paint([(x-length,z+h),(x-.005,z+.00094),(x,z),(x+.006,z-.002),(x-.005,z-.0005)],pick(['scratch','rubbed','rubbed','fade','deep']))
    for j in range(63):
        x=u(-.108,.111)
        z=pick([-.058,-.049])+.001*sin(21*j)
        paint([(x-.006,z),(x,z-.00166),(x+.012,z-.00048),(x+.002,z+.0004)],pick(['shadow','deep','mud','rubbed']))
    for s in sg:
        for j in range(65):
            z=-.438+.058*R.random()**2
            x=s*(.148+u(-.003,.03))
            blot(x,z,u(.0007,.0049),pick(['mud','stain','deep','ink','ash']),u(.43,2.3))
        for j in range(25):
            z=u(-.278,-.098)
            x=s*(.099+.13*abs(z)+u(-.021,.016))
            dx=u(.002,.011);dz=u(-.004,.005)
            paint([(x-dx,z-dz),(x+.002,z-.00078),(x+dx,z+dz),(x-.002,z+.00061)],pick(['deep','scratch','rubbed']))
    o.done()

def make_do():
    o=Part('level_the_table',LOW[:3],radians(LOW[3]))
    with o.frame((.372,-.27,0),.21):
        for j in range(4):
            o.box((u(-.002,.002),u(-.003,.004),.00076+.00156*j),(.058,.068,.00161),('cotton','verm','news','weather')[j],.00037)
        o.box((.013,-.03,.0062),(.026,.004,.001),'rouge',0)
    o.done()

def napkin(o,x,y,r):
    """A wrung paper serviette, one corner still flat on the table."""
    with o.frame((x,y,.00033),u(-pi,pi)):
        ring=[]
        n=18
        for j in range(6):
            vs=[]
            for i in range(n):
                a=i*TAU/n
                t=(.14,.64,.75,.49,.29,.09)[j]
                w=r*t*u(.51,1.26)
                z=r*([.01,.04,.41,.64,.81,.57][j]+(.009 if j<2 else .26)*u(-1,1))
                vs.append((w*cos(a)+.42*z,w*sin(a),z))
            ring.append(vs)
        o.loft(ring,pick(['milk','news','cotton']),True,False)
        o.add([ring[2][0],ring[2][2],ring[2][4],(r*.69,r*.81,.0014),(r*1.27,0,.0021),(r,-r*.41,.0002)],
              [(2,1,3),(1,4,3),(1,0,4),(0,5,4)],'milk')

def after_service():
    o=Part('tracks',(0,0,F+.00215))
    # Barely-there overlapping wet toe and heel stamps between the seats.
    for j,(x,y,a) in enumerate([(-1.61,-3.874,-.33),(-1.572,-3.91,.19),(-1.209,-3.742,.51),
                (-.85,-3.78,1.13),(-.526,-3.489,-.52),(-.344,-3.428,-1.37),(-.142,-3.689,.23),
                (-.042,-3.638,-.66),(.14,-3.493,-.84),(.57,-3.497,-.26),(.653,-3.53,.29),(1.643,-3.56,1.12)]):
        with o.frame((x,y,u(-.00025,.00027)),a):
            for k in range(17):
                if R.random()<.18:continue
                b=(k-8)/8
                width=.048*sqrt(1-.885*b*b)*(.63+.34*abs(sin(3*b+.53)))
                y0=b*.105
                dx=.009*sin(3*b+j)
                for s in sg:
                    w=width*u(.49,1.15)
                    o.add([(dx,y0,0),(dx+w*s,y0+.006,0),(dx+w*s*.92,y0+.013,0),(dx,y0+.008,0)],
                          [(0,1,2,3)],('track' if (j+k)%4 else 'damp'))
            for i in range(6):
                o.blot((u(-.075,.069),u(-.143,.14),u(.0001,.00026)),u(.002,.009),u(.002,.011),'track',7)
    o.blot((1.66,-2.984,.00003),.225,.187,'track',61,.18)
    for i in range(22):
        o.blot((u(1.512,1.829),u(-3.283,-3.009),u(.00032,.00069)),u(.002,.019),u(.003,.023),'track',11)
    for x,y,a in [(-1.514,-3.796,-.23),(-1.457,-3.789,.57)]:
        with o.frame((x,y,.002),a):
            o.rod((-.115,0,0),(.116,0,0),.0025,'bamboo',7,.004)
            o.rod((-.114,0,.0001),(-.087,0,.0001),.00262,'stain',6,.00281)
            for k in range(2):o.rod((.085+.008*k,0,0),(.09+.008*k,0,0),.00404,'rouge',7)
    with o.frame((-.472,-3.236,-.00042),.49):
        o.lathe((0,0,0),[(.013,0),(.03,.012),(.031,.014),(.027,.013),(.013,.003)],'nickel',17,True,.64)
        o.pipe([(.018,0,.009),(.046,0,.016),(.078,0,.01),(.132,0,.002),(.145,0,.001)], [.005,.004,.004,.005,.003],'nickel',7)
    for i in range(6):
        x=u(-1.759,-1.571); y=u(-3.928,-3.854)
        o.rod((x,y,.002),(x+.012,y+.003,.002),.0035,'ochre',6)
        o.rod((x+.012,y+.003,.002),(x+.018,y+.005,.0019),.00355,'ash',5)
    napkin(o,-1.343,-3.817,.047)
    napkin(o,-.573,-3.252,.031)
    for i in range(11):
        x=u(-.644,-.443);y=u(-3.38,-3.25)
        o.ball((x,y,.001),(u(.002,.007),u(.002,.012),u(.001,.004)),pick(['rind','shell','straw']),5,3)
    o.done()
    for lane,spec in enumerate((LOW,LANE)):
        o=Part('tide_marks',table_edge(spec,0,0),radians(spec[3]))
        if lane:
            spots=[(-.355,-.518),(-.31,-.51),(-.105,-.268),(-.177,-.16),(.098,.352),(.031,.295),(.28,-.264),(.302,-.317),(.33,.37)]
            x,y=.051,-.504
        else:
            spots=[(.019,-.154)]
            x,y=-.211,-.291
        for q,v in spots:napkin(o,q,v,u(.026,.041))
        w=.081 if lane else .043
        o.blot((x,y,.00064),w,.036 if lane else .021,'spilled',29,.31)
        for j in range(17):
            o.blot((x+u(-1.3,1.2)*w,y+u(-.022,.03),.00074+j*.000009),u(.002,.008),u(.001,.004),pick(['sugar','spilled','residue']),8)
        for i in range(46 if lane else 34):
            x=u(-.402,.391)
            y=pick([-1,1])*u(.51,.558) if lane else u(-.316,-.275)
            r=u(.0012,.004)
            o.lathe((x,y,-.00011),[(r,-.00012),(r,r*.25),(r*.69,r*.55),(.0004,r*.71)],'drops',7)
        if not lane:
            for i in range(5):
                with o.frame((u(.082,.127),u(-.209,-.142),.0015),u(.16,2.31)):
                    o.rod((0,-.031,0),(0,.031,0),.0005,'reed',5,.00117)
                    o.rod((0,.024,0),(0,.031,0),.0012,'stain',5)
            # Cloth-backed paper pack, torn foil and three filter tips.
            with o.frame((-.298,-.27,.0005),-.29):
                o.box((0,0,.011),(.085,.055,.022),'news',.0026,.003,2)
                o.box((.011,0,.011),(.061,.0556,.0225),'verm',.0014)
                o.box((-.021,0,.011),(.002,.0557,.0226),'brass',.00052)
                for k in range(3):
                    o.rod((-.04,.01*k-.012,.013),(-.052-u(.002,.011),.01*k-.012,.013),.004,'ochre',7)
                    o.blot((.023,-.015+.005*k,.02236),.011,.00067,'news',7,.11)
                o.add([(-.038,-.022,.019),(-.047,-.019,.032),(-.053,.011,.03),(-.071,.017,.014),(-.042,.023,.018)],
                      [(0,1,2),(0,2,4),(2,3,4)],'nickel')
                o.cyl((.002,.001,.02238),.014,.00016,'salt',17)
                o.add([(-.009,-.005,.0226),(.003,.011,.0226),(.012,-.005,.0226)],[(0,2,1)],'leaf')
        o.done()

def strap_curve(s,hand):
    if hand<0 and s==1:
        return [(.045,-.024,.014),(.044,-.008,.024),(.022,.019,.036),(.016,.05,.054),(-.014,.076,.056)]
    return [(s*.045,-.024,.014),(s*.045,-.012,.038),(s*.034+.005,.026,.055),
            (s*.025+.009,.055,.059),(hand*.014,.076,.056)]

def suds_from_rag(obj,cols,rows):
    # Resolve the two keyed deformations at build time. A bead rides the
    # changing hem, then breaks free on a short ballistic arc.
    keys=obj.data.shape_keys
    lift,ruffle=keys.animation_data.action.fcurves[:2]
    def at(i,f):
        p=keys.key_blocks[0].data[i].co.copy()
        return (obj.location+p+(keys.key_blocks[1].data[i].co-p)*lift.evaluate(f)
                +(keys.key_blocks[2].data[i].co-p)*ruffle.evaluate(f))
    for j,release in enumerate((13,39,58,89,107)):
        idx=(cols+1)*rows+(3,9,2,21,5)[j]
        o=Part('wrung_water')
        o.ball((0,0,0),(.0037,.0037,.005),'drops',9,5)
        o.ball((-.001,-.0026,.001),(.00158,.0014,.0029),'rice',6,3)
        ob=o.done()
        start=at(idx,release)
        vel=(start-at(idx,release-1))*.71
        for f in range(release-11,release+8):
            t=f-release
            if t<=0:
                p=at(idx,f);p.z-=.003
                k=min(1,1+t/11)
            else:
                p=start+vel*t
                p.z-=.003+4.905*(t/24)**2
                k=max(0,min(1,(p.z-F-.002)/(.005*(1+.26*t))))
            ob.location=(p.x,p.y,max(F+.002,p.z))
            ob.scale=(k,k,k*(1+.26*max(0,t)))
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('scale',frame=f)
            if t>0 and not k:break

def dogear(x,y):
    # Below the tabletop only outside the projected support rectangle.
    dx=x*.9903+y*.13917-.007
    dy=y*.9903-x*.13917
    sag=max(0,abs(dx)-.19,abs(dy)-.156)
    return -min(.021,35*sag*sag)

def dogeared_stack(o,j):
    v=[];fs=[]
    for iy in range(9):
        y=(iy/8-.5)*.294
        for ix in range(15):
            x=(ix/14-.5)*.366
            a,b,_=o.T@V((x,y,0))
            z=dogear(a,b)+.00011+.00072*(.5+.5*cos(ix*2+iy*3+j))*(abs(x)/.183)**4
            v.append((x,y,z))
            if iy and ix:
                i=iy*15+ix
                fs.append((i-16,i-15,i,i-1))
    o.add(v,fs,'news' if j%3 else 'cotton',True)
    for path in [list(range(15)),list(range(0,135,15)),list(range(14,135,15))]:
        edge=[v[i] for i in path]
        o.add(edge+[(x,y,z+.00082) for x,y,z in edge],
              [(i,i+1,len(edge)+1+i,len(edge)+i) for i in range(len(edge)-1)],'milk' if j%3 else 'salt')

def vinyl_tear():
    """Torn rexine. A seam sewn up with cotton thread has opened again.
    Keep the split below the roundover, biased to the near edge."""
    o=Part('seat_repair',(RED[0],RED[1],RED[2]+.412),radians(RED[3]))
    def on(a,z,depth=.00044):
        return ((.167+depth)*sin(a),-(.167+depth)*cos(a),z)
    def cut(t):
        return (.15+.476*t,-.015-.012*t+.002*sin(8*t)+.003*sin(14*t))
    for j in range(25):
        t=j/25; a,z=cut(t);b,q=cut(t+.04)
        w=.001+u(.0001,.0051)*sin(pi*t)
        o.add([on(a,z+w),on(a,z-w),on(b,q-w),on(b,q+w)],[(0,1,2,3)],'ink')
        o.add([on(a,z+w+.001),on(a,z+w),on(b,q+w),on(b,q+w+.00067)],[(0,1,2,3)],'spice')
        if j%3:
            o.add([on(a,z+w*.55,.00065),on(a,z-w*.35,.00065),on(b,q-w*.46,.00065),on(b,q+.51*w,.00065)],
                  [(0,1,2,3)],pick(['salt','straw','mud','shell']))
    for j in range(11):
        a,z=cut(j*.09)
        if j in (5,6,7):continue
        o.pipe([on(a-.019,z-.006,-.0001),on(a,z-.003,.002),on(a+.014,z+.006,.0007)],.00082,'cotton' if j%3 else 'straw',5)
    for j in range(23):
        a=u(-.99,1.68);z=u(-.031,-.012)
        l=u(.004,.072)
        o.add([on(a-l,z-.00022),on(a-.001,z-.0016),on(a+l,z+.00032),on(a,z+.00044)],[(0,1,2,3)],pick(['spice','stain','wet','salt']))
    o.done()

def fan_lift(obj):
    # Palmetto flutters above the seat, the handle stays where it was set down.
    def lift(x,y,z):
        t=max(0,(y+.036)/.191)
        k=.036*t*t*(.91+.65*sin(x*16))+.016*(x/.151)**4
        return x+.18*k,y-.16*k,z+k
    def flex(x,y,z):
        t=max(0,(y+.057)/.218)
        k=.009*t**2*(1+sin(x*42+y*27))
        return x,y-.071*k,z+k
    wind_key(obj,'Breeze',lift,gusts(1))
    wind_key(obj,'Ripple',flex,[(f,.51+.46*cos(f*.53)) for f in range(-1,127,3)])

def keyring():
    """A bicycle key with the spare and a vermilion diamond-shaped tally.
    The loose ring turns in a bent hook underneath the board lip."""
    x,y,z,deg=READ
    a=radians(deg)
    at=V((x,y,z))+Matrix.Rotation(a,3,'Z')@V((.176,-.006,.39))
    hook=Part('coat_peg',at,a)
    hook.rod((-.041,0,0),(.008,0,0),.0037,'iron',9)
    hook.rod((.008,0,-.002),(.011,0,.011),.0035,'iron',9)
    hook.rod((-.032,0,0),(-.028,0,0),.009,'oxide',10)
    hook.done()
    o=Part('lucky_keys',at,a+pi*.5)
    o.pipe([(0,0,.004),(.009,0,.001),(.013,.002,-.02),(.007,.001,-.043),
            (.001,0,-.054),(-.004,.001,-.046),(-.008,0,-.008),(0,0,.004)],.0024,'cord',6)
    for j in range(4):
        o.tor((.001,0,-.044+.003*j),.007+.00067*j,.0016,'straw',9,4,.64)
    with o.frame((0,0,-.065),(pi/2,0,-.18)):
        o.tor((0,0,0),.014,.00168,'nickel',20,5)
        with o.frame((-.008,-.026,-.003),.77):
            o.box((0,0,0),(.029,.029,.005),'verm',.0012,.003,2)
            for k in sg:
                o.rod((-.012,.012*k,.0026),(.012,.012*k,.0026),.00072,'salt',5)
                o.rod((.012*k,-.012,.0026),(.012*k,.012,.0026),.00072,'salt',5)
            o.tor((0,0,.00255),.008,.00091,'brass',12,5)
        for j in range(2):
            with o.frame((.002+.004*j,-.012,.003+j*.004),.11+j*.21):
                m='brass' if j==1 else 'nickel'
                o.tor((0,-.009,0),.009,.0033,m,14,5)
                o.box((0,-.036,0),(.0084,.036,.0027),m,.00075)
                o.box((.002,-.037,.00131),(.001,.031,.00077),'oxide',0)
                for k in range(4):
                    o.box((-.005,-.036-.005*k,0),(.004+.002*(k%2),.0036,.0025),m,.0005)
    obj=o.done()
    for f in range(-4,131,3):
        obj.rotation_euler.y=.068*sin(f*.35)*(.43+sin(f*.05)**2)
        obj.rotation_euler.z=a+pi*.5+.31+.3*sin(.17*f)*(.83+.34*cos(.23*f))
        obj.keyframe_insert('rotation_euler',frame=f)

def dishrag():
    # A chequered corner of the basket lining hangs over the cane.
    p=(-.244,-2.926,F+.142)
    a=.083
    o=Part('basket_lining',p,a)
    w,h=22,23
    for j in range(h+1):
        t=(j-5)/(h-5)
        v=max(0,t)
        for i in range(w+1):
            q=i/w-.5
            b=.74*q+.093*v*cos(q*9+v*5)
            r=.192+.017*sin(min(1,v*7)*pi/2)+.009*v+.17*min(0,t)
            r+=(.003+.011*v)*cos(20*q+3*v)+.004*v*sin(48*q)
            z=.005*exp(-abs(t)*10)-.102*v*(1-.46*q)-.063*min(0,t)**2-.009*v*v*sin(13*q)+.003*cos(23*q)
            o.v.append((r*sin(b),-r*cos(b),z))
            if i and j:
                n=len(o.v)-1
                o.f.append((n-w-2,n-1,n,n-w-1))
                o.sh.append(True)
                m='cotton' if (i%8 in (1,2)) else 'stripe' if j%7<=1 else 'flannel'
                o.idx.append(o.mats.setdefault(m,len(o.mats)))
    obj=o.done()
    obj.modifiers.new(P+'rolled_linen','SOLIDIFY').thickness=.0012
    def flutter(x,y,z):
        k=(max(0,-z-.012)/.106)**1.73
        return x+.034*k,y-.018*k,z+.014*k*(.91+sin(52*x))
    wind_key(obj,'Drying corner',flutter,gusts(4))

def build():
    global COL
    R.seed(SEED)
    COL=bpy.data.collections.new('SEATS')
    bpy.context.scene.collection.children.link(COL)
    palette()
    furnishings()
    set_table(LOW)
    set_table(LANE,True)
    wash()
    umbrella()
    linens()
    newspaper()
    small_things()
    handbags()
    palm_fan()
    wrapped_order()
    bill()
    supper_scraps()
    runs()
    rack_wear()
    old_shoes()
    dried_rings()
    handle_strap()
    crate_repairs()
    shelf_provisions()
    noodles()
    impact_marks()
    make_do()
    after_service()
    vinyl_tear()
    keyring()
    dishrag()
