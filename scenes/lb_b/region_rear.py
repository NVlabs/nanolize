"""One more portion | wash recess, pantry and back passage, in metres.

build() at the bottom lists each assembly in order. All static parts use
world metres in Batch, except rotary props with an explicit local pivot.
screen_keys() bakes the flexible surface. Cloth, shelf lining and cord tassels
use relative shape keys. Playback has no Python dependency.
"""
from math import pi, tau, sin, cos, exp
import random
import bpy
from mathutils import Vector, Euler
import base as B
import shared as S
import craft

# Local seed with stable offsets per assembly. Rows are listed front to back.
SEED=861809
REEDS=(55,31)
BROKEN={3:.075,14:.217,24:.145,31:.105,32:.192,43:.268,51:.087,54:.154,63:.197,75:.115}
# Stretched bindings make the neighbouring strips bunch up on either side.
SPLITS=(18,45,66)
REPLACED={11,40,62,80}
LASHES=(.032,.22,.48,.716,.925)
HOOKS=(6,3)
# Gust centre frame at the header, width in frames, strength. The tips lag.
GUSTS=((1,12,.23),(49,10.2,.98),(85,11.8,.89),(117,8,.17))
REED_LAG=10
BANK_LAG=4
SCREEN_STEP=4
SHELF_LEVELS=(.34,.809,1.27,1.745) # heights above floor
RACK_GOODS=(19,12,11,7,9,4)  # jars, bottles, parcels, tins, crocks and sacks
SHELF_ROWS=(('csts','ccpst','jjbtp'),
            ('jjfjp','cjjpbb','ptcbc'),
            ('bbjbjp','bpjtbb','jjjpp'),
            ('cpstc','cjbjp','btjjj'))  # f marks the jar on its side
CRACKS={7,16,22,24,30}
N_RUNS=11
N_SKINS=22
N_GARLIC=10
N_BROOM_BUNDLES=95
N_BROOM_WISPS=124
N_SPILLS=54
N_SCRATCHES=38
N_TILE_RUNS=19
N_CRATE_STAVES=3
N_SILL_SCUFFS=73
N_THRESHOLD_GRIT=39
N_BRUSH_FIBRES=23
N_SPALLS=23
N_BEADS=64
BULB_WATTS=18
BULB_RGB=(1,.57,.28)  # 3200 K, as in the blockout
P='REAR_'
Z=S.ZERO
F,Y,H=B.FLOOR,B.BACK,B.DOOR_H
L,R=B.DOOR_X
X=(L+R)/2
WX,WY,WZ=B.WASH_POS
WW,WD,WH=B.WASH_SIZE
LX,LY,LZ=B.LARDER_POS
LW,LD,LH=B.LARDER_SIZE
LINERS=((2,LX-.182,.308,.059),(3,LX+.211,.157,.036),(1,LX+.134,.217,.041))
SINK_Z=WZ+WH/2
EDGE=WY-WD/2
BASIN_X=WX-.219
TILE_SIZE=.149
TILE_GRID=(7,5)
CLOTH_RAIL=2.03

M={}
COL=None

def mesh(name,v,f,mats,idx=None,smooth=False):
    o=S._mesh(P+name,v,f,M[mats[0]],col=COL,smooth=smooth)
    for key in mats[1:]: o.data.materials.append(M[key])
    if idx is not None: o.data.polygons.foreach_set('material_index',idx)
    return o

class Batch:
    """Collect sections, cord, nails or boards. All positions in set coordinates."""
    def __init__(self,name):
        self.name=name
        self.back_row=False
        self.v=[]; self.f=[]; self.m=[]; self.idx=[]
    def face(self,f,m):
        if m not in self.m: self.m.append(m)
        self.f.append(f); self.idx.append(self.m.index(m))
    def box(self,m,p,d,rot=Z):
        k=len(self.v)
        if rot==Z: self.v.extend(S._cuboid(p,d))
        else:
            A=Euler(rot).to_matrix()
            self.v.extend(tuple(A@Vector(v)+Vector(p)) for v in S._cuboid(Z,d))
        for f in S._FACES: self.face(tuple(k+i for i in f),m)
    def bridge(self,prev,row,m,wrap=True):
        n=max(len(prev),len(row))
        for i in range(n if wrap else n-1):
            j=(i+1)%n
            if len(prev)==1: f=(prev[0],row[j],row[i])
            elif len(row)==1: f=(prev[i],prev[j],row[0])
            else: f=(prev[i],prev[j],row[j],row[i])
            self.face(f,m)
    def ring(self,coords):
        k=len(self.v)
        self.v.extend(coords)
        return list(range(k,len(self.v)))
    def turn(self,m,p,profile,n=20,rot=Z,warp=None):
        if self.back_row and n>=10:
            n=max(8,round(.68*n))
        prev=None
        A=Euler(rot).to_matrix() if rot!=Z else None
        for j,(r,z,*tag) in enumerate(profile):
            pts=[]
            for i in range(n if r else 1):
                a=i*tau/n
                rr,h=warp(a,r,z,j) if warp and r else (r,z)
                v=(cos(a)*rr,sin(a)*rr,h)
                if A: v=A@Vector(v)
                pts.append((v[0]+p[0],v[1]+p[1],v[2]+p[2]))
            row=self.ring(pts)
            if prev: self.bridge(prev,row,mat)
            prev,mat=row,tag[0] if tag else m
    def cap(self,m,p,r,h,n=12,rot=Z):
        a=h/2; d=min(a*.38,.0018,r*.23)
        self.turn(m,p,[(0,-a),(r-d,-a),(r,-a+d),(r,a-d),(r-d,a),(0,a)],n,rot)
    def pipe(self,m,path,r,n=7,ends=True):
        pts=list(map(Vector,path)); prev=None
        for i,p in enumerate(pts):
            T=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            U=T.orthogonal().normalized() if i==0 else (U-U.dot(T)*T).normalized()
            V=T.cross(U)
            radius=r if isinstance(r,(float,int)) else r[i]
            row=self.ring([tuple(p+radius*(U*cos(tau*j/n)+V*sin(tau*j/n))) for j in range(n)])
            if prev: self.bridge(prev,row,m)
            elif ends: self.face(row[::-1],m)
            prev=row
        if ends: self.face(row,m)
    def finish(self,bevel=0,smooth=False):
        o=mesh(self.name,self.v,self.f,self.m,self.idx,smooth)
        if bevel:
            mod=o.modifiers.new(P+'edge','BEVEL')
            mod.width=bevel
            mod.segments=2 if bevel>.003 or 'tile' in self.name else 1
            mod.harden_normals=True
        return o


# Material library

def palette():
    def add(k,c,rough=.5,metal=0,scale=18,d=.00045,stretch=(1,1,1),wear=None,coat=0,var=.44):
        M[k]=S._mat(P+k,c,rough,metal,scale,d,stretch,wear,coat,var)
    add('cured','#963A25',.38,0,35,.00061,(1,1,.51),'#5B2011',.2,.61)
    add('selvedge','#A4B4A5',.76,0,92,.00021,wear='#40586C',var=.26)
    add('check','#556B72',.8,0,93,.00025,wear='#96A996',var=.28)
    add('rubber','#AB8A48',.54,0,23,.00041,wear='#826A31',var=.35)
    add('scrubbed metal','#B6BBAF',.34,.38,34,.00045,wear='#8F6649')
    add('mortar','#82796B',.87,0,32,.0025,wear='#524C3B')
    add('tea glaze','#D1C298',.324,0,9,.000346,wear='#946739',coat=.26,var=.24)
    add('rind','#C75C24',.52,0,51,.00037,wear='#883219')
    M['lime']=S.plaster(P)
    add('paint','#2B534C',.59,0,5,.0012,(1,1,.48),'#807A5F')
    add('cement','#65615A',.51,0,9,.0012,wear='#443E32')
    add('elm','#71452B',.55,0,15,.00065,(2,2,.22),'#A58255')
    add('plank','#855338',.54,0,18,.0007,(.19,3,3),'#442615')
    add('frame','#334338',.43,0,17,.0007,(1.7,2,.22),'#996841')
    add('iron','#423931',.46,.63,33,.00045,wear='#975130')
    add('brass','#AD804C',.37,.72,35,.00024,wear='#51462C')
    add('zinc','#98A2A6',.31,.66,12,.00026,(1,1,.76),'#584A36',.24,var=.22)
    add('twine','#BA986F',.8,0,94,.00019)
    add('ink','#2D2922',.6,0,12)
    add('cotton','#DED0A4',.83,0,134,.00016)
    add('glaze','#D6C8A3',.29,0,19,.00015,wear='#A28868',coat=.35)
    add('pickle','#4A2E20',.24,0,24,.00024,coat=.25)
    add('jade','#346258',.32,0,26,.00024,wear='#826036',coat=.25)
    for j,c in enumerate(('#392A20','#89653C','#B7874D','#62412A','#414937','#BE9558','#F4D99A')):
        add('cane'+str(j),c,.5,0,31,.00028,(2,2,.16),'#6D4728',var=.53)
    for j in range(7):
        craft.grime(M['cane'+str(j)],height=.57,amount=.78)
    for k in ['paint','elm','frame','iron']: craft.grime(M[k],height=.48,amount=.7)
    craft.wet(M['cement'],.32)
    craft.wet(M['zinc'],.47,scale=5)

    add('celadon','#91A995',.25,0,17,.00014,wear='#7A5E4A',coat=.24)
    add('oxblood','#813A28',.26,0,19,.00021,wear='#432C23',coat=.34)
    add('ochre','#B17A39',.27,0,35,.0002,wear='#5F3B28',coat=.25)
    add('slip','#CCC19B',.24,0,24,.00022,wear='#74563F',coat=.25)
    add('umber','#4C3727',.52,0,31,.0004,wear='#2A241F')
    add('cork','#977451',.66,0,59,.00024)
    add('straw','#A9763F',.53,0,74,.00026,(1,1,6),'#513821')
    add('gunny','#A58A65',.85,0,128,.00061,wear='#735336')
    add('parcel','#BC9458',.72,0,59,.00019,wear='#705934')
    add('label','#E1CDA0',.72,0,92,.00021,wear='#B48F57',var=.21)
    add('stamp','#983B29',.71,0,85,.00021)
    add('indigo','#354E62',.63,0,82,.0002)
    add('tarnish','#826043',.44,.33,41,.0004,wear='#466359')
    add('lacquer','#8B3C25',.37,.32,24,.00022,wear='#AC9779')
    add('tin','#918B73',.36,.67,24,.00032,wear='#7C452E')
    add('oyster','#413323',.2,0,28,.00018,coat=.47)
    add('soya','#36412A',.17,0,30,.00017,coat=.43)
    add('rust','#844523',.64,.22,62,.0006,wear='#432918')
    add('enamel','#C4C9C2',.27,.13,12,.00018,wear='#604C32',coat=.22,var=.19)
    add('moss','#688578',.31,0,19,.0002,wear='#88714D',coat=.33)
    add('blue','#25476B',.31,0,25,.00028,wear='#8A6F4D',coat=.28)
    add('linen','#BAAEA2',.79,0,62,.00018,wear='#917F66',var=.18)
    add('towel','#668087',.78,0,81,.00021,wear='#485450',var=.23)
    add('denim','#455269',.85,0,142,.00025,wear='#786856')
    add('rag','#8A745E',.84,0,164,.00023,wear='#5A4934')
    add('scale','#C9B892',.73,0,40,.00057,wear='#968464')
    add('damp','#504936',.48,0,8,.00038,(3,3,.4),'#322C26')
    add('water','#474F40',.13,.07,18,.000065,coat=.85)
    add('chrome','#BEB698',.23,.78,46,.00019,wear='#73674C',coat=.26)

def wash_stain(material):
    """Mineral stain runs down the splashback, concentrated under the tap."""
    nt=material.node_tree; p=craft.principled(material)
    new=nt.nodes.new
    def calc(op,a,b,clamp=False): return craft._math(nt,op,a,b,clamp)
    pos=new('ShaderNodeNewGeometry').outputs['Position']
    xyz=new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,xyz.inputs[0]); z=xyz.outputs['Z']
    stretch=new('ShaderNodeVectorMath')
    stretch.operation='MULTIPLY'
    nt.links.new(pos,stretch.inputs[0])
    stretch.inputs[1].default_value=(16,3,.51)
    streak=craft._noise(nt,2.31,4,coords=stretch.outputs[0]).outputs["Fac"]
    film=craft._noise(nt,6.3,5,coords=pos).outputs["Fac"]
    # Water tide and drips from the outlet, narrower streaks down the front apron.
    h=calc('SUBTRACT',z,.995)
    run=calc('ADD',calc('MULTIPLY',streak,.74),calc('MULTIPLY',film,.26))
    run=calc('MULTIPLY',calc('SUBTRACT',run,.47),6.8,True)
    span=calc('SUBTRACT',1.0,calc('MULTIPLY',h,2.26),True)
    mask=calc('MULTIPLY',run,span)
    temp=craft._mix_color(nt,calc('MULTIPLY',mask,.71),craft._source(nt,p.inputs['Base Color']),S.linear('#665333'))
    nt.links.new(temp,p.inputs['Base Color'])
    old=craft._source(nt,p.inputs['Roughness'],'VALUE')
    nt.links.new(calc('ADD',old,calc('MULTIPLY',mask,.245)),p.inputs['Roughness'])

def water_materials():
    # Upper tiles are cleaner than the splash zone.
    M['tile']=S._mat(P+'bone crackle','#CACEC0',.289,0,7.8,.000125,(1,1,.8),coat=.19,var=.134)
    for k in ['moss','tile','tea glaze','celadon','zinc']:
        wash_stain(M[k])
    for k in ['enamel','linen','towel','gunny','parcel','plank','frame','elm','tin','label','moss','zinc','glaze','celadon']:
        for node in M[k].node_tree.nodes:
            if node.type=='VALTORGB' and len(node.color_ramp.elements)==3:
                e=node.color_ramp.elements
                e[0].position=.249 if k!='enamel' else .269
                e[1].position=.286
    M['soap']=S._mat(P+'soap','#DDBD7B',.32,0,38,.00017,coat=.27,var=.18)
    M['slime']=S._mat(P+'dark rim','#665C3B',.67,0,19,.00042,(1,1,.33),'#483722',var=.53)
    M['hemp']=S._mat(P+'dark hemp','#5B725E',.72,0,112,.00015,wear='#787757',var=.24)
    M['droplet']=S._mat(P+'bead silver','#DCE5DF',.084,.19,0,coat=.88)
    bead=craft.principled(M['droplet'])
    bead.inputs['Coat Roughness'].default_value=.067
    bead.inputs['IOR'].default_value=1.333
    bead.inputs['Transmission Weight'].default_value=.18
    M['film']=S._mat(P+'water trail','#8A998D',.103,.32,26,.000045,coat=.71,var=.28)
    M['wetfloor']=S._mat(P+'under bucket','#403F35',.24,.06,41,.000145,coat=.32,var=.29)
    M['tongue']=S._mat(P+'worn boards','#B0865A',.49,0,27,.00046,(.22,5,5),'#65412A',var=.34)
    M['newspaper']=S._mat(P+'scrap paper','#AF9C79',.69,0,33,.00013,wear='#6F5F45',var=.37)
    M['hall lime']=S.plaster(P+'passage_','#D5C099')


# Rear wall and lamp

def masonry():
    a=Batch('masonry')
    for l,r in ((-B.HALF_ROOM,L),(R,B.HALF_ROOM)):
        for mat,b,t in [('paint',F,1.05),('lime',1.05,B.CEILING)]:
            a.box(mat,((l+r)/2,Y+B.WALL/2,(b+t)/2),(r-l,B.WALL,t-b))
    a.box('lime',(X,Y+B.WALL/2,(H+B.CEILING)/2),(R-L,B.WALL,B.CEILING-H))
    a.finish()
    a=Batch('return passage')
    end=7.45
    for x in (X-1.45,X+1.45): a.box('lime',(x,(Y+B.WALL+end)/2,1.62),(.12,end-Y-B.WALL,3))
    a.box('hall lime',(X,end-.065,1.62),(2.94,.13,3))
    a.box('paint',(X,end-.14,.54),(2.8,.025,.84))
    a.box('cement',(X,(Y+end)/2,F+.003),(2.9,end-Y,.006))
    a.box('lime',(X,(Y+end)/2,B.CEILING-.08),(2.9,end-Y,.16))
    a.finish()
    a=Batch('mortised casing')
    for x,s in ((L,-1),(R,1)):
        a.box('elm',(x+.013*s,Y+.06,(H+F)/2),(.073,.25,H-F))
        a.box('frame',(x+.016*s,Y-.074,(H+F)/2),(.078,.031,H-F))
        a.box('elm',(x-.018*s,Y-.088,(H+F)/2),(.012,.013,H-F))
        a.box('iron',(x+.015*s,Y-.091,F+.087),(.081,.01,.174))
    a.box('plank',(X+.018,Y+.033,H+.035),(1.218,.242,.136))
    a.box('frame',(X+.012,Y-.103,H+.032),(1.203,.038,.084))
    a.box('plank',(X+.025,Y-.094,H+.103),(1.239,.086,.04))
    a.box('cement',(X,Y+.016,F+.018),(1.13,.337,.035))
    a.box('plank',(X,Y+.016,F+.045),(1.047,.194,.025))
    a.finish(.004)
    a=Batch('hanger')
    a.pipe('iron',[(L-.05,Y-.031,H-.06),(R+.05,Y-.031,H-.06)],.014,14)
    for x in [L-.038,R+.038]:
        a.pipe('iron',[(x,Y-.021,H-.06),(x,Y-.12,H-.06),(x,Y-.12,H+.04)],.011)
    for x in [L-.031,R+.031]:
        for z in [.17,.263,.66,1.54,2.036,2.247]:
            a.cap('brass',(x,Y-.098 if z<.3 else Y-.09 if z<H else Y-.122,z),.008,.006,10,(pi/2,0,0))
    a.finish(smooth=True)

def passage_light():
    x,y,z=X-.889,Y+.797,1.892
    a=Batch('shade socket and flex')
    a.pipe('ink',[(x,y,z+.04),(x-.017,y,z+.38),(x,y,B.CEILING-.145)],.005)
    a.cap('iron',(x,y,B.CEILING-.17),.054,.04)
    a.cap('ink',(x,y,z+.073),.026,.066)
    a.turn('jade',(x,y,z),[(.024,.089),(.046,.082),(.067,.055),(.154,.015),(.16,.012),(.159,.006,'glaze'),(.149,.009,'glaze'),(.058,.051,'glaze'),(.024,.075)],40)
    a.finish(smooth=True)
    c=BULB_RGB
    M['bulb']=S._mat(P+'EMIT_passage',S.RICE,emit=(c,8))
    a=Batch('opal bulb')
    a.turn('bulb',(x,y,z),[(0,-.034),(.019,-.028),(.032,-.012),(.033,.003),(.023,.027),(.015,.05),(0,.051)])
    a.finish(smooth=True).visible_shadow=False
    d=bpy.data.lights.new(P+'LAMP_passage','POINT')
    d.energy=BULB_WATTS; d.color=c; d.shadow_soft_size=.032
    S._obj(d.name,d,(x,y,z),Z,None,COL)


# Keys and split-cane screens

def animate(ob,poses):
    """Relative keys. Each pose holds a name, full coordinates and (frame, weight) pairs."""
    ob.shape_key_add(name=P+'rest')
    keys=ob.data.shape_keys
    keys.name=ob.name+' flex'
    for name,points,curve in poses:
        sk=ob.shape_key_add(name=P+name,from_mix=False)
        sk.data.foreach_set('co',[c for p in points for c in p])
        sk.slider_min=-1.7; sk.slider_max=1.7
        for f,w in curve:
            sk.value=w
            sk.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name=ob.name+' breeze'

def lashing(b,x0,count,pitch,y,top,length,s):
    # Cotton binding on both faces, sewn through every fourth reed.
    def rope(j,u):
        f=u/count
        sag=(.016+.013*(.5+.5*sin(2.4*j+s)))*sin(pi*f)
        loop=.012*sin(2*pi*f+j*1.79)*sin(pi*f)
        return top-LASHES[j]*length-sag+loop-.0054*sin(u*.38+j)-.004*sin(u*.18+j*1.57)-.012*f
    for j,t in enumerate(LASHES):
        m=['denim','twine','twine','hemp','denim'][j]
        for side in [-1,1]:
            b.pipe(m,[(x0+(i+.5)*pitch,y+side*(.0072+.0019*sin(i*2)),rope(j,i)) for i in range(count)],.0046,6)
        if j in (0,2,4):
            for side in (-1,1):
                b.pipe('indigo' if j!=2 else 'umber',
                      [(x0+(i+.5)*pitch,y+side*.0073,rope(j,i)+.0105) for i in range(count)],.003,5)
        for i in range(0,count,4):
            x=x0+(i+.062)*pitch
            z=rope(j,i)
            b.pipe('twine' if j in [0,2,4] else 'umber',
                [(x-.005,y+.005,z+.005),(x,y-.004,z+.005),(x+.004,y-.011,z-.004),(x+.009,y+.004,z-.006)],.00181,4)
    # Repaired snapped lash. Knot, wound turns, spare ends trailing down.
    i=10 if s else 41
    x=x0+i*pitch; z=rope(2 if s else 1,i)
    for j in range(4):
        b.pipe('cotton',[(x+.024*cos(t*pi/6),y+.014*sin(t*pi/6),z+j*.006+.014*cos(t*pi/6)) for t in range(13)],.004,5)
    for t in (-1,1):
        b.pipe('twine',[(x,y-.012,z+.023),(x-.012*t,y-.021,z+.016),(x-.003,y-.012,z+.001),
             (x+.003*t,y-.016,z-.006),(x+.019*t,y-.022,z-.052),(x+.028*t,y-.017,z-.126+.034*t)],.0043,5)
    # A few bright overcast stitches and the tucked tails of the bottom seam.
    thread=random.Random(SEED+433+s)
    for j in (0,1,2,4):
        i=thread.randrange(2,9)
        while i<count-1:
            x=x0+i*pitch; h=rope(j,i)
            shade=thread.choice(['twine','twine','cotton','hemp','umber','stamp'])
            turns=thread.choice([1,2,2,3])
            lean=thread.uniform(-.009,.008)
            for turn in range(turns):
                xx=x+.005*turn
                tilt=lean+.004*turn
                b.pipe(shade,[(xx+tilt,y+.009,h+.014),(xx+tilt,y-.013,h+.012),
                    (xx-tilt,y-.014,h-.008),(xx-tilt,y+.01,h-.01)],thread.uniform(.0026,.0038),4)
            i+=thread.randrange(6,16)
    for j,i in ((2,count-4),(4,count//3)):
        x=x0+i*pitch; h=rope(j,i)
        b.pipe('twine',[(x-.007,y-.009,h+.003),(x+.009,y-.023,h+.011),
            (x+.028,y-.021,h-.031),(x+.031,y-.012,h-.063),(x+.019,y-.018,h-.096)], [.006,.005,.0048,.0043,.002],5)

    for k in (-1,1):
        xx=x0+pitch*(.46 if k<0 else count-.54)
        b.pipe('umber',[(xx,y-.004,top-length*j/21) for j in range(22)],.0043,6)
    b.pipe('elm',[(x0+i*pitch,y,top-.012) for i in range(count+1)],.009,8)

def screen_keys(batch,s,x0,x1,y,top,length):
    """Lay each horizontal cord along an inextensible folded path.
    The tie on the east stays cinched. Elsewhere the gust works down
    from the hanger. Shorten the vertical projection as the strips bow.
    Only Blender shape keys and one linear time channel survive this bake.
    """
    import numpy as np
    # U goes from the jamb to the free edge on either bank. T runs down.
    side=-1 if s else 1
    xstart=x1 if s else x0
    w=x1-x0
    coords=np.array(batch.v)
    u=side*(coords[:,0]-xstart)/w
    t=(top-coords[:,2])/length
    off=coords[:,1]-y
    # Build a small regular sheet then sample all the strip and sewing vertices.
    nx,nt=144,96
    U=(np.arange(nx+10)[None,:]-4)/nx
    T=(np.arange(nt+6)[:,None])/nt
    mid=U+.5/nx
    j=np.clip(t*nt,0,nt+4.99)
    i=np.clip(u*nx+4,0,nx+8.99)
    iz,ix=j.astype(int),i.astype(int)
    dz,dx=j-iz,i-ix
    def interp(field):
        return ((1-dz)*((1-dx)*field[iz,ix]+dx*field[iz,ix+1])
                +dz*((1-dx)*field[iz+1,ix]+dx*field[iz+1,ix+1]))
    def integrate(v):
        path=np.cumsum(v,axis=1)-v
        return w*(path-path[:,4:5])/nx
    def sample(frame):
        time=frame-REED_LAG*T-BANK_LAG*s
        wind=sum(strength*np.exp(-((time-peak)/span)**2) for peak,span,strength in GUSTS)
        phase=.162*time-1.95*T+.28*np.sin(time*.096)
        if s:
            # Lower ends are free below the cord tied roughly at hip height.
            tie=np.sin(T*2.48)**2
            loose=T*(1-tie)
            bellows=np.sin(2.09*tau*mid+.49*T+loose*np.sin(phase))
            amp=1.43*tie+loose*(.67+.84*wind+.29*np.sin(phase))
            ang=amp*np.sign(bellows)*np.abs(bellows)**.45+loose*(.6*wind+.24*np.cos(phase))
            lean=-.087*tie+.029*loose*np.sin(phase)
        else:
            amp=(.375+1.015*wind+.157*np.sin(phase-.86))*T**.89
            bellows=np.sin(tau*2.57*mid+.51*T+.138*np.sin(phase+.2))
            ang=(amp*bellows+T*(.21*np.sin(5.8*mid-1.025+phase*.14)+.287*wind
                  +.177*np.sin(.97*phase-2.9*mid))+.09*T*np.sin(31*mid+.49*T))
            lean=.024*T*np.sin(phase+.44)
        ang=np.clip(ang,-1.47,1.47)
        xx=xstart+side*integrate(np.cos(ang))
        yy=y+lean+integrate(np.sin(ang))
        drift=np.sin((frame-12*s-6*T)*tau/61+.38*np.sin(frame*.08))
        free=loose if s else T
        xx+=side*.028*free*mid*drift
        yy+=.038*free*drift
        # Preserve the length of the cantilevered strands. Lift in the gust.
        dd=(np.diff(xx,axis=0)**2+np.diff(yy,axis=0)**2)*(nt/length)**2
        dz=(1-np.sqrt(np.clip(1-dd,.47,1)))*length/nt
        lift=np.pad(np.cumsum(dz,axis=0),((1,0),(0,0)))
        bend=interp(ang)
        px=interp(xx)-off*side*np.sin(bend)
        py=interp(yy)+off*np.cos(bend)
        pz=coords[:,2]+interp(lift)
        return np.column_stack([px,py,pz]).astype('f')
    # Pad both sides for the cubic spline and shutter samples. Absolute
    # Blender shapes are ten evaluation units apart, regardless of frame step.
    start=1-2*SCREEN_STEP
    end=1+((119+SCREEN_STEP-1)//SCREEN_STEP+2)*SCREEN_STEP
    batch.v=sample(start).tolist()
    ob=batch.finish()
    basis=ob.shape_key_add(name=P+'screen basis',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=ob.name+' flex'
    keys.use_relative=False
    basis.interpolation='KEY_CATMULL_ROM'
    for frame in range(start+SCREEN_STEP,end+1,SCREEN_STEP):
        shape=ob.shape_key_add(name=P+'draft %03d'%frame,from_mix=False)
        shape.interpolation='KEY_CATMULL_ROM'
        shape.data.foreach_set('co',sample(frame).ravel())
    for f in (start,end):
        keys.eval_time=(f-start)*10/SCREEN_STEP
        keys.keyframe_insert(data_path='eval_time',frame=f)
    act=keys.animation_data.action
    act.name=ob.name+' breeze'
    for fc in act.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'

def reeds():
    rng=random.Random(SEED)
    a=Batch('suspension hooks')
    for s,count in enumerate(REEDS):
        b=Batch(('long screen','tied screen')[s])
        x0,x1=[(L+.032,-.027),(.024,R-.038)][s]
        y=Y-.032; top=H-.104; length=top-F-.139
        pitch=(x1-x0)/count
        for j in range(HOOKS[s]):
            x=x0+pitch+(x1-x0-2*pitch)*j/(HOOKS[s]-1)
            a.pipe('brass',[(x,y+.022*cos(t*tau/14),top+.022+.044*sin(t*tau/14)) for t in range(15)],.0037)
        for j in range(count):
            num=j+s*REEDS[0]
            x=x0+(j+.5)*pitch
            w=pitch*rng.uniform(.308,.463)
            delta=min((num+.5-gap for gap in SPLITS),key=abs)
            split=(1 if delta>0 else -1)*.0092*max(0.,1-(abs(delta)-.5)/4.3)
            yaw=rng.uniform(-.34,.34)
            h=length-rng.uniform(-.02,.024)-BROKEN.get(num,0)
            m='cane'+str(6 if num in REPLACED else rng.randrange(6))
            dy=rng.uniform(-.0048,.0048)+.0022*cos(2.4*j)
            prev=None
            knots=random.Random(SEED+3200+num)
            # Four nodes in each length of split cane. Stagger the joints
            # independently. The cut side is flatter than the rind.
            sections=[(t/20,1.,m) for t in range(21)]
            for n in range(4):
                center=.079+knots.random()*.099+n*.228
                if min(abs(center-t*.05) for t in range(21))<.004: center+=.009
                sections.extend([(center-.002,.99,m),(center,1.23,'cane0' if n%3 else 'cane5'),(center+.002,1.,m)])
            for t,bulge,shade in sorted(sections):
                dx=split*(.91+.31*sin(8*t+num*.1))
                if num%7 in [2,4] and t>.94: dx+=(t-.94)*.202*sin(num)
                if num in BROKEN and t>.978: shade='cane5'
                if num in REPLACED and .665<t<.683: shade='stamp'
                row=b.ring([(x+dx+u*w*(.77+.23*bulge)+.0018*sin(.69*j+11*t)+.001*sin(j*3+t*24),
                             y+dy+v*(.0025+.0008*cos(j))*bulge+u*w*yaw+.0044*sin(j+t*16),
                             top-h*t+(.019*u if t==1 and num in BROKEN else 0))
                            for u,v in [(-1,-.32),(-.56,-1),(.61,-1),(1,-.28),(.91,.82),(-.92,.81)]])
                if prev: b.bridge(row,prev,shade)
                else: b.face(row,m)
                prev=row
            b.face(row[::-1],m)
            if num in BROKEN:
                x+=dx
                for strand in range(4):
                    dx=knots.uniform(-.016,.016)
                    b.pipe('cane5' if strand%2 else 'cane3',[(x,y,top-h+.022),
                        (x+.4*dx,y-.002,top-h-.005),(x+dx,y-.007,top-h-knots.uniform(.028,.075))],
                        [.0018,.0016,.00038],4)
        lashing(b,x0,count,pitch,y,top,length,s)
        screen_keys(b,s,x0,x1,y,top,length)
    a.finish(smooth=True)


# Cupboard and provisions

def place(b,k,p,rot=Z):
    A=Euler(rot).to_matrix(); d=Vector(p)
    b.v[k:]=[tuple(A@Vector(v)+d) for v in b.v[k:]]

def larder():
    rng=random.Random(SEED+12)
    a=Batch('larder frame')
    nails=Batch('shelf fasteners')
    front=LY-LD/2
    for s in (1,-1):
        x=LX+s*(LW/2-.026)
        for y in (front+.03,LY+LD/2-.03):
            a.box('elm',(x,y,LZ),(.05,.055,LH))
            a.box('iron',(x,y,F+.044),(.054,.058,.088))
        for j,level in enumerate(SHELF_LEVELS):
            z=F+level
            a.box('plank',(x,LY,z-.067),(.047,LD-.04,.054))
            a.box('elm',(x,LY,z+.096),(.019,LD-.069,.041))
            for dz in (-.074,-.031,.096):
                nails.cap('iron',(x+rng.uniform(-.009,.009),front+.001,z+dz+rng.uniform(-.006,.006)),.0065,.008,9,(pi/2,0,0))
        a.box('elm',(x,LY,LZ+LH/2-.033),(.05,LD,.066))
    for j,level in enumerate(SHELF_LEVELS):
        z=F+level
        for i in range(4):
            a.box('plank' if (i,j)!=(0,1) else 'elm',(LX,front+.066+i*.129,z-.017),(.835,.126,.034))
        a.box('elm',(LX,LY+.25,z+.112),(.84,.019,.086))
        a.box('frame' if j==1 else 'plank',(LX,front+.021,z-.047),(.845,.035,.032))
    a.box('elm',(LX,LY+.249,LZ+.04),(.043,.018,2.21),(0,.367,0))
    a.box('plank',(LX,front+.03,LZ+LH/2-.034),(LW-.086,.025,.068))
    a.box('elm',(LX,LY+.22,LZ+LH/2-.034),(LW-.086,.04,.068))
    z=F+SHELF_LEVELS[2]
    x=LX+LW/2
    a.box('tin',(x-.077,front,z-.038),(.142,.008,.058),(0,-.035,0))
    a.box('tin',(x-.003,front+.057,z-.041),(.006,.123,.06))
    for dx in (.024,.054,.119):
        nails.cap('brass',(x-dx,front-.006,z-.03+rng.uniform(-.014,.012)),.006,.008,8,(pi/2,0,0))
    a.finish(.0024); nails.finish(smooth=True)
    provision()

def shelf_liner():
    # Reused, oil-stained wrapping paper. A corner turns in the same draught
    # as the screen. Stroke-like printing is only broken rules and smears.
    for j,(level,xc,w,d) in enumerate(LINERS):
        b=Batch('shelf paper '+str(j+1))
        rng=random.Random(SEED+800+j)
        z=F+SHELF_LEVELS[level]
        y=LY-LD*.5
        def sheet(u,t):
            t=max(0,t)
            h=d*(.976+.13*sin(5*u+j)+.33*(u-.5))
            x=xc+w*(u-.5)+.011*t
            yy=y-.002-t*(.008+.008*cos(9*u+3*t+j))+t**2*.006*sin(13*u+j)
            zz=z+.00084-t*h+.0035*t*sin(14*u+.63*j)
            return (x,yy,zz)
        for n,t in enumerate((-.12,0,.115,.345,.62,.844,1.)):
            pts=[]
            for i in range(29):
                u=i/28
                if n==0: pts.append((xc+w*(u-.5),y+.087,z+.00075))
                else: pts.append(sheet(u,t+(rng.uniform(-.082,.07) if n==6 else 0)))
            row=b.ring(pts)
            if n: b.bridge(prev,row,'rag' if j==1 else 'newspaper',False)
            prev=row
        for i in range(7):
            u=rng.uniform(.033,.104)
            t=.184+i*.094
            while u<.848:
                end=min(.91,u+rng.uniform(.016,.095))
                x0,y0,z0=sheet(u,t); x1,y1,z1=sheet(end,t)
                r=.00175 if i in (0,1) else .00094
                col='umber' if i not in [1,6] else 'stamp'
                b.face(b.ring([(x0,y0-.001,z0),(x1,y1-.001,z1),(x1,y1-.001,z1-r),(x0,y0-.001,z0-r)]),col)
                u=end+rng.uniform(.009,.038)
        if j!=0:
            b.finish()
        else:
            shape=[]
            for x,yy,zz in b.v:
                gain=max(0,min(1,(z-zz)/d))
                u=(x-xc)/w+.5
                angle=gain*(.22+.84*u)
                shape.append((x+.006*gain*gain,y+(yy-y)*cos(angle)-(z-zz)*sin(angle),
                              z-(z-zz)*cos(angle)+(yy-y)*sin(angle)))
            ob=b.finish()
            animate(ob,[('turned corner',shape,[(1,.091),(23,.21),(37,.017),(53,.735),(60,.496),(72,.135),
                  (83,.287),(96,.997),(104,.47),(112,.09),(119,.22),(125,.13)])])

def diamond(b,r,z,h,span,m,tilt):
    # Curved diamond cut with shears.
    for i in range(5):
        t=i/4
        z0=z+h*(t-.5)
        w=.015+span*(1-abs(2*t-1))
        row=b.ring([(sin(w*k/8)*r,-cos(w*k/8)*r,z0+tilt*sin(w*k/8)) for k in range(-4,5)])
        if i: b.bridge(prev,row,m,False)
        prev=row

def patch_stitch(b,u,v,m):
    u=Vector(u); v=Vector(v)
    count=max(1,round((u-v).length/.015))
    out=Vector((.0002,-.0011,.0002))
    for j in range(count):
        p=u.lerp(v,j/count)+out
        q=u.lerp(v,(j+.536)/count)+out
        b.pipe(m,[p,p.lerp(q,.5)+out,q],.0011,4)

def paper_band(b,r,z,h,span,mat,tilt=0,base=0,n=10):
    # Curled paper label cut proud of the glaze.
    prev=None
    for i in range(n+1):
        a=base+span*(i/n-.5)
        z0=z+tilt*sin(a)
        row=b.ring([(sin(a)*r,-cos(a)*r,z0+q*h) for q in (-.5,.5)])
        if prev: b.bridge(row,prev,mat,False)
        prev=row

def mark(b,r,z,h,rng):
    # Faded cut paper in five designs. Abstract seal patterns, no lettering.
    tilt=rng.uniform(-.009,.012)
    ink=rng.choice(['stamp','indigo','stamp','ink'])
    span=rng.uniform(1.05,2.18)
    material=rng.choice(['label','linen','parcel','stamp'])
    design=int(span*100)%5
    if material=='stamp': ink='label' if design%2 else 'ink'
    dots=[[rng.uniform(.14,.23) for i in range(3)] for side in (-1,1)]
    if design==1:
        diamond(b,r+.001,z,h,span,material,tilt)
        diamond(b,r+.002,z,h*.74,span*.727,ink,tilt)
        paper_band(b,r+.0022,z,.196*h,.24,material,tilt)
        return
    if design==2:
        span*=.6; h*=1.21
    paper_band(b,r+.0012,z,h,span,material,tilt)
    if design in [2,3]:
        for i in range(3):
            paper_band(b,r+.00164,z+h*(.29-i*.325),h*.053,span*dots[0][i]*3.31,ink,tilt,-.05)
        paper_band(b,r+.00169,z+h*.16,.115*h,span*.71,ink,tilt)
        if design==3: paper_band(b,r+.00191,z-.19*h,.111*h,.154,'stamp',tilt,.47)
        return
    for dz in (-.382,.374):
        paper_band(b,r+.00158,z+h*dz,.003,span*.93,ink,tilt)
    for i in range(6):
        dz=(i-2.5)/6
        paper_band(b,r+.00192,z+dz*.54*h,.092*h,.14+.65*(.5-abs(dz)),ink,tilt,0,4)
    for j,side in enumerate((-1,1)):
        for i in range(3):
            paper_band(b,r+.00186,z+(i-1)*h*.159,h*.047,dots[j][i],ink,tilt,.34*side*span,2)

def jar_cloth(b,neck,r,h,i):
    # Greaseproof paper or a square of washed cotton shrunk around a clay lid.
    m=['linen','hemp','stamp','parcel','towel'][i%5]
    skirt=1.127*r
    prof=[(skirt,h*.696),(max(r*1.054,skirt-.004),h*.77),(max(.88*r,neck+.008),h*.834),
          (neck+.009,h*.88),(neck+.012,h*.961),(neck+.011,h+.005),
          (neck-.002,h+.011),(0,h+.013)]
    for j,(w,z) in enumerate(prof):
        pts=[]
        for k in range(24 if w else 1):
            t=tau*k/24
            f=sin(9*t+i)+.57*sin(t*5+i*2)
            rr=w+.0025*f*(1.82 if j<2 else .7) if w else 0
            zz=z+(.013*sin(4*t)+.0021*f if j==0 else .004*sin(3*t+i))
            pts.append((rr*cos(t),rr*sin(t),zz))
        row=b.ring(pts)
        if j: b.bridge(prev,row,'indigo' if j==1 and i%2 else m)
        prev=row
    for t in (0,.004):
        b.pipe('twine',[( (neck+.011)*cos(q*pi/10),(neck+.011)*sin(q*pi/10),h*.875+t+.002*sin(q*pi/5)) for q in range(21)],.0025,5)
    for sign in (-1,1):
        b.pipe('twine',[(0,-neck-.014,h*.851),(.016*sign,-neck-.023,h*.893),(.012*sign,-neck-.025,h*.852),
               (.003*sign,-neck-.025,h*.839),(.017*sign,-r-.014,h*(.663+.108*sign))],.002,5)

def basket(b,r,h,i):
    # A flexed split cane trug with a darker bound rim, carrying dried citrus.
    rng=random.Random(SEED+i+701)
    h=.131
    b.turn('straw',Z,[(0,0),(.737*r,0),(.841*r,.023),(.95*r,h-.012),(.98*r,h-.005),(.867*r,h-.005),(.748*r,.032),(0,.031)],24)
    for j in range(10):
        rr=r*(.78+.023*j)
        row=[]
        for q in range(48):
            t=q*pi/24
            w=rr+.0016*cos(12*t+pi*j)
            row.extend([(w*cos(t),w*sin(t),.009+j*.0107+.002*sin(t*5)+d) for d in (0,.0094)])
        row=b.ring(row)
        for q in range(48):
            k=row[q*2]; l=row[(q*2+2)%96]
            b.face((k,l,l+1,k+1),'twine' if j in [3,8] else 'cane2' if j%3 else 'cane5')
    for q in range(16):
        t=tau*q/16
        b.pipe('cane1',[(cos(t)*r*w,sin(t)*r*w,z) for w,z in [(.76,.005),(.933,.065),(1.03,h-.002)]],.0024,4)
    for w,z in [(.817,.018),(1.02,h-.004)]:
        b.pipe('cane0',[(r*w*cos(t*pi/16),r*w*sin(t*pi/16),z) for t in range(33)],.0053,6)
    b.pipe('cane2',[(cos(t*pi/16)*r,.023*sin(t*pi/16),h-.02+.158*sin(t*pi/16)) for t in range(17)],.005,7)
    for j in range(6):
        t=j*2.4
        x,y=(.041*cos(t),.039*sin(t)) if j<5 else (0,0)
        z=h+rng.uniform(.033,.045) if j==5 else h+.004+rng.uniform(-.015,.012)
        b.turn('ochre' if j%3 else 'oxblood',(x,y,z),[(0,-.023),(.024,-.012),(.027,0),(.019,.017),(.008,.021),(0,.018)],12,
                warp=lambda a,r,z,j:(r+.0024*sin(6*a),z+.002*sin(a*3)))
        b.pipe('cane0',[(x,y,z+.018),(x-.003,y+.005,z+.029)],.0025,5)

def garlic_string():
    rng=random.Random(SEED+1602)
    b=Batch('dry garlic braid')
    x=LX-LW/2+.024; y=LY-LD/2-.085; z=F+SHELF_LEVELS[3]+.284
    peg=Batch('garlic peg')
    peg.pipe('iron',[(x,y+.095,z),(x,y+.009,z),(x,y,z+.029)],.005,7)
    peg.finish(smooth=True)
    b.pipe('twine',[(x+.023*sin(i*pi/9),y+.008,z+.026*cos(i*pi/9)-.01) for i in range(19)],.0038,5)
    for j in range(3):
        b.pipe('twine',[(x+.013*cos(i*1.3+j*2),y+.009*sin(i*1.3+j*2),z+.01-i*.026) for i in range(25)],.004,5)
    for i in range(N_GARLIC):
        a=2.353*i
        x0=x+.034*cos(a); y0=y+.032*sin(a)
        z0=z-.136-.044*i
        r=rng.uniform(.026,.038)
        b.pipe('cork',[(x0,y0,z0+.012),(x+.017*cos(a),y+.017*sin(a),z0+.041),(x,y,z0+.072)],.006,6)
        b.turn(['label','linen','cotton'][i%3],(x0,y0,z0),
                [(0,-r*.76),(.49*r,-r*.746),(.91*r,-.48*r),(r,.014*r),(.83*r,.465*r),(.313*r,.803*r),(.177*r,r*1.43),(0,1.56*r)],
                24,(.34*sin(a),-.32*cos(a),a),lambda a,r,z,j:(r*(1+.129*sin(8*a)+.068*cos(3*a)),z+.045*r*sin(4*a)))
        for k in range(5):
            b.pipe('cork' if k%2 else 'twine',[(x0,y0,z0-.62*r),
                   (x0+.008*cos(1.3*k),y0+.009*sin(1.3*k),z0-.83*r),
                   (x0+.016*cos(1.3*k),y0+.014*sin(1.3*k),z0-r*rng.uniform(.95,1.24))],[.0027,.0016,.0004],4)
    for i in range(4):
        b.pipe('hemp',[(x+.019*sin(t*pi/8),y+.016*cos(t*pi/8),z-.089+.005*i) for t in range(17)],.0029,5)
    # The peg stays put. The heavy braid lags the screen and turns back slowly.
    place(b,0,(-x,-y,-z))
    ob=b.finish(smooth=True)
    ob.location=(x,y,z)
    for f in range(-4,130,4):
        a=f*.183+.29*sin(.072*f)
        wind=.31+.72*exp(-((f-72)/21)**2)+.36*exp(-((f-101)/17)**2)
        ob.rotation_euler=(.021*wind*cos(a),.042*wind*sin(a),.17*wind*cos(.66*a))
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name=P+'braid turn'

def pantry_hangings():
    """A knotted handful of waxed pork links from the top upright."""
    x=LX+LW/2-.034; y=LY-LD/2; z=2.248
    peg=Batch('curing peg')
    peg.pipe('tarnish',[(x,y+.016,z),(x,y-.092,z-.007),(x,y-.101,z+.017)],.007,7)
    peg.cap('brass',(x,y-.101,z+.017),.009,.006,8)
    peg.finish(smooth=True)
    b=Batch('lap cheong')
    rng=random.Random(SEED+918)
    for i in range(4):
        dx,dy,top,length,rad=[(-.043,.014,.104,.268,.019),(.022,.009,.081,.21,.016),
            (.047,-.018,.147,.218,.017),(-.006,-.023,.124,.275,.018)][i]
        def pt(t):
            return (dx*(.81+.36*t)+.008*sin(pi*t+i),dy+.002*sin(5*t+i),-top-length*t)
        b.pipe('twine',[(0,.013,-.033),(.005,.003,.009),(-.006,-.013,.006),(-.01,-.011,-.021),pt(0)],.0028,5)
        b.pipe('twine',[pt(-.016),pt(.018)],.008,6)
        b.pipe('twine',[pt(.99),pt(1.014),pt(1.079)],[.006,.005,.0015],5)
        for j in range(17):
            t=j/16
            w=rad*(.32 if j in (0,16) else .927 if j in (1,15) else 1)
            xx,yy,zz=pt(t)
            pts=[]
            for q in range(10):
                theta=tau*q/10
                r=w*rng.uniform(.898,1.092)
                pts.append((xx+cos(theta)*r,yy+sin(theta)*r,zz+rng.uniform(-.003,.003)))
            row=b.ring(pts)
            if j: b.bridge(row,prev,'cured' if i%3 else 'oxblood')
            else: b.face(row,'umber')
            prev=row
            if 1<j<15:
                v=b.v[row[rng.choice([6,7,8])]]
                wood_loss(b,(v[0],v[1]-.0013,v[2]),rng.uniform(.002,.006),rng.uniform(.003,.013),'cane2',j)
        b.face(row[::-1],'umber')
    for j in range(4):
        b.pipe('cotton' if j%2 else 'twine',[(.027*sin(t*pi/6),.019*cos(t*pi/6),
               -.043+j*.004+.004*sin(2*t*pi/6)) for t in range(13)],.0031,4)
    ob=b.finish(smooth=True)
    ob.location=(x,y-.085,z-.007)
    for f in range(-5,132,5):
        ph=.221*f+.38*cos(f*.101)
        gain=.18+.636*exp(-((f-71)/18)**2)+.57*exp(-((f-105)/13)**2)
        ob.rotation_euler=(-.018+.052*gain*cos(ph),.037+.089*gain*sin(ph),.266*gain*sin(.72*ph))
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name=P+'links turning'

def pantry_details():
    rng=random.Random(SEED+497)
    a=Batch('dipping dishes')
    # The upper tin doubles as a rest for a stack of mismatched saucers.
    for i in range(3):
        x,y,z=-1.07+.003*sin(i*5),4.844-.003*i,2.0625+.0154*i
        m=['glaze','celadon','slip'][i]
        a.turn(m,(x,y,z),[(0,0),(.024,0),(.026,.006),(.03,.009),(.043,.018),(.05,.029,'blue'),
                  (.052,.033,'blue'),(.052,.036),(.049,.036),(.046,.031),(.04,.023),(.027,.014),(0,.013)],20,
                  (.008*i,-.019*i,0))
    a.finish(smooth=True)
    a=Batch('old inventory ticks')
    b=Batch('shims and slips')
    # Paper remnants under worn brass clips. Marks are abstract strokes.
    for n,(level,x,w,lean) in enumerate([(3,-1.44,.142,.072),(3,-1.173,.088,-.038),
                  (2,-1.116,.128,-.086),(1,-1.508,.118,.066),(0,-.94,.108,.046)]):
        ka=len(a.v); kb=len(b.v)
        b.box('label' if n%2 else 'parcel',(0,-.001,0),(w,.003,.047))
        b.box('tin' if n%2 else 'tarnish',(0,-.002,.022),(.044,.01,.015))
        a.cap('iron',(0,-.008,.022),.005,.005,6,(pi/2,0,0))
        if n in (0,2,4):
            b.box('stamp' if n!=2 else 'indigo',(-.29*w,-.003,0),(.19*w,.001,.028),(0,.035,0))
        else:
            b.box('umber',(-.29*w,-.003,0),(.11*w,.001,.006),(0,.057*n,0))
            b.box('tarnish',(.198*w,-.003,-.014),(.39*w,.001,.004),(0,-.026,0))
        for i in range(rng.randint(3,6)):
            xx=-w*.103+i*.086*w
            a.pipe('ink',[(xx,-.0035,-rng.uniform(.006,.013)),(xx+.003,-.0035,rng.uniform(.006,.014))],.0017,4)
        loc=(x,LY-LD/2-.001,F+SHELF_LEVELS[level]-.034)
        place(a,ka,loc,(-.073,lean,0)); place(b,kb,loc,(-.073,lean,0))
    for level,xc,w,d in LINERS:
        for sign in (-1,1):
            x=xc+w*.366*sign
            a.cap('tarnish',(x,LY-LD*.5-.008,F+SHELF_LEVELS[level]-.011),.0057,.012,7,(pi/2,0,0))
    # Split at the shelf return. Patch held with more fasteners than necessary.
    x=LX+LW/2; y=LY-LD/2; z=F+SHELF_LEVELS[2]
    b.box('tarnish',(x-.023,y-.005,z+.031),(.042,.007,.124),(0,.023,0))
    b.box('scrubbed metal',(x-.072,y-.009,z-.036),(.119,.007,.049),(0,.028,0))
    for i in range(4):
        xx=x-.025-.044*(i%3) if i<3 else x-.021
        zz=z-.039+.009*sin(i*3.6) if i<3 else z+.054
        a.cap('iron',(xx,y-.013,zz),.007,.009,7,(pi/2,0,0))
        wood_loss(a,(xx+.004,y-.0127,zz-.006),.019,.029,'rust',i+27)
    for j,level in enumerate(SHELF_LEVELS):
        for i in range(12):
            xx=LX+rng.uniform(-.395,.378)
            zz=F+level-rng.uniform(.002,.029)
            wood_loss(a,(xx,y+.00253-i*.00001,zz),rng.uniform(.014,.12),rng.uniform(.003,.015),
                      rng.choice(['tongue','umber','elm']),i+j)
    b.finish()
    a.finish()
    pantry_hangings()


def cupboard_wear():
    rng=random.Random(SEED+151)
    a=Batch('splinters on the shelf')
    for k,h in enumerate(SHELF_LEVELS):
        # Irregular polish along the bearing edges and lifting veneer strips.
        for j in range(34):
            xx=LX+rng.uniform(-.391,.386)
            y=LY-LD/2+.0027
            z=F+h-(rng.uniform(.004,.031) if j%3 else rng.uniform(.042,.059))
            length=rng.uniform(.008,.055)
            w=rng.uniform(.0005,.003)
            a.pipe('tongue' if j%3 else 'umber',[(xx+t*length,y,z+w*sin(j+4*t)) for t in [-.5,-.3,.12,.5]],
                   [.0002,w*.91,w*.62,.00015],4)
    for j in range(36):
        h=F+rng.uniform(.2,2.143)
        x=LX+rng.choice([-.439,.439])+rng.uniform(-.019,.019)
        y=LY-LD/2+.0025
        a.pipe('tongue' if j%2 else 'umber',[(x,y,h),(x+.0019,y,h+.022),(x+.0022,y,h+.073)],[.00025,.002,.0002],5)
    a.finish(smooth=True)

def neck_seal(b,n,h,r,i):
    # Wrapped over the stopper and cinched at the narrow part.
    paper=['parcel','stamp','hemp','linen'][i%4]
    width=n+.0036
    rr=n+.008
    a=1.57+i*.77
    for j,(w,z) in enumerate([(min(r*.91,n+.016),h-.073),(width,h-.048),(width,h-.042),
            (rr,h-.029),(rr,h-.009),(rr-.002,h+.003),(0,h+.004)]):
        pts=[]
        for q in range(16 if w else 1):
            t=tau*q/16
            wrinkled=w*(1+.07*sin(6*t+a))
            pts.append((wrinkled*cos(t),wrinkled*sin(t),z+(.006*cos(3*t+i) if j==0 else .0016*sin(7*t))))
        row=b.ring(pts)
        if j: b.bridge(prev,row,paper)
        prev=row
    b.pipe('twine',[(cos(t*pi/9)*(width+.002),sin(t*pi/9)*(width+.002),h-.048+.0026*t/18) for t in range(37)],.00191,5)
    b.pipe('twine',[(.008,-width-.001,h-.046),(.017,-width-.006,h-.039),
           (.011,-width-.012,h-.05),(.013,-width-.015,h-.076),(.022,-width-.012,h-.083)],.00176,4)

def parcel_knot(b,r,h,i):
    # A loop of shipping twine tied across the lean in the crimp.
    col='twine' if i%2 else 'ink'
    z=h*.653
    y=-.813*r
    b.pipe(col,[(-.45*r,y+.005,z+.006),(-.3*r,y-.001,z+.003),(.11*r,y-.004,z-.004),
                (.37*r,y,z-.002),(.47*r,y+.007,z-.003)],.00196,5)
    for s in [-1,1]:
        b.pipe(col,[(.02*r,y-.003,z),(.31*r*s,y-.013,z+.011),
            (.029*s,y-.009,z),(.008*s,y-.007,z-.006),(.013*s,y-.009,z-.024+.006*s)],.0018,5)

def bottle(b,r,h,rng,i):
    m=rng.choice(['oyster','soya','jade','ochre','slip','pickle'])
    if i==5: m='soya'
    n=r*rng.uniform(.237,.51)
    neck=rng.uniform(.545,.817)
    shape=rng.uniform(.445,.897)
    b.turn(m,Z,[(0,0,'umber'),(.83*r,0,'umber'),(.945*r,.004),(r,.012),(r,h*(neck-.145)),(.971*r,h*(neck-.09)),
                (r*shape,h*(neck-.03)),(n,neck*h),(n,h-.038),(n+.003,h-.034),(n+.004,h-.023),(n,h-.02),(0,h-.02)],20)
    b.cap('tin' if i%4==0 else 'cork',(0,0,h-.013),n*.9,.026,12)
    if i%3:
        b.cap('lacquer' if i%2 else 'jade',(0,0,h-.019),n+.005,.025,16)
        b.cap('brass',(0,0,h-.027),n+.006,.003,16)
    if i in (1,4,5,7,10): neck_seal(b,n,h,r,i)
    if i%4!=2: mark(b,r,h*.285,h*.258,rng)
    else:
        if i==6:
            paper_band(b,r+.001,h*.29,h*.25,2.02,'indigo',-.009)
            diamond(b,r+.002,h*.29,h*.17,.976,'label',-.009)
            for q in range(3):
                paper_band(b,r+.00272,h*.29+(q-1)*.008,.004,[.178,.367,.206][q],'stamp',-.009)
        for dz in [0,.014]:
            b.cap('slip',(0,0,h*.37+dz),r+.001,.005,16)

def jar(b,r,h,rng,i,crock=False):
    m=rng.choice(['jade','oxblood','glaze','celadon','pickle','ochre','slip','oyster'] if not crock else ['pickle','umber','jade','oxblood'])
    base=rng.uniform(.65,.94)
    neck=r*rng.uniform(.52,.834)
    low=.29 if crock else .155
    b.turn(m,Z,[(0,0,'umber'),(base*r,0,'umber'),((base+.024)*r,.009),(.96*r,h*low),(r,h*.32),(r,h*.62),
               (.982*r,h*.72),(.91*r,h*.79),(neck,h*.87),(neck,h*.893),(neck+.004,h*.907),(neck+.004,h*.94),(0,h*.94)],
           24 if crock else 18,warp=lambda a,r,z,j:(r*(1+.012*sin(3*a+z*13+i)),z))
    cap=rng.choice(['elm','tin',m,'lacquer','glaze'])
    slope=.168 if i in (2,8,17) else rng.uniform(-.026,.026)
    if (not crock and i in [4,10]) or (crock and i==7): slope=.235 if i%2 else -.206
    b.turn(cap,(neck*slope,.001,h*.94-.001),[(0,0),(neck+.007,0),(neck+.007,.008),(neck+.004,.012),(.63*neck,.016),(.46*neck,.016),(0,.016)],18,(.013,slope,0))
    if (not crock and i in [3,6,9,12,14,16,19]) or (crock and i==1): jar_cloth(b,neck,r,h,i)
    elif i%3 or crock: b.cap(cap,(neck*slope+.002,0,h*.94+.019),neck*.29,.019,12)
    if crock:
        if i in [1,7]:
            diamond(b,r+.002,h*.483,h*.289,1.36,'parcel',.012)
            diamond(b,r+.0026,h*.483,h*.226,1.076,'stamp',.012)
            for q in range(4):
                paper_band(b,r+.0036,h*.483+(q-1.5)*.006,.003,[.092,.301,.262,.136][q],'label',.014)
        for side in [-1,1]:
            b.pipe(m,[(side*r*(.77+.325*sin(pi*j/8)),r*.3*cos(pi*j/8),h*(.826-.132*sin(pi*j/8))) for j in range(9)],.007)
        for hh in (.361,.395,.613):
            b.cap('ochre' if m=='umber' else 'umber',(0,0,h*hh),r+.0017,.005,20)
    elif i%4!=3: mark(b,r+.0002,h*.48,h*.223,rng)

def tin(b,r,h,rng,i):
    m=rng.choice(['tin','lacquer','jade','tarnish','indigo'])
    b.turn(m,Z,[(0,0,'tin'),(r,0,'tin'),(r,.006),(.975*r,.009),(.975*r,h-.009,'tin'),(r,h-.006,'tin'),(r,h,'tin'),(.95*r,h,'tin'),(.95*r,h-.004,'tin'),(0,h-.004)],20)
    for dz in (.11,.174,.78,.824): b.cap(m,(0,0,h*dz),r+.0008,.004,20)
    if i%2:
        b.cap('tin',(r*.44,0,h+.004),r*.24,.012)
        b.cap('lacquer',(r*.44,0,h+.015),r*.265,.015)
        b.pipe('iron',[(-r*.57,-r*.37,h),(-r*.57,-r*.37,h+.038),(-r*.57,r*.37,h+.038),(-r*.57,r*.37,h)],.004)
    else: b.cap(m,(0,0,h+.004),r*.91,.011,18)
    mark(b,.976*r,h*.48,h*.448,rng)

def parcel(b,r,h,rng,i,sack=False):
    m='gunny' if sack else rng.choice(['parcel','label','twine','parcel'])
    # A hand-twisted mouth on the sacks and uneven compressed paper shoulders.
    taper=rng.uniform(-.17,.196)
    if sack:
        profile=[(0,0),(.69,0),(.88,.036),(.972,.22),(1,.47),(.914,.626),(.847,.75),(.33,.84),(.225,.86),(.223,.898),(.474,.984),(.44,1),(0,.96)]
    else:
        profile=[(0,0),(.748,0),(.912,.036),(.946,.21),(.96,.61),(.94,.728),(.779,.812),(.89,.939),(.85,.976),(0,.927)]
    for j,(w,t) in enumerate(profile):
        pts=[]
        for q in range(20 if w else 1):
            a=tau*q/20
            rad=w*r*(1+.048*sin(5*a+13*t+i)+.028*sin(a*8-6*t))
            u,v=cos(a),sin(a)
            if not sack: rad/=((u**6+v**6)**(1/6))
            pts.append((rad*u+t*t*r*taper,rad*v*(.82 if sack or t<.76 else .82*(1-t)*4),
                      h*t+(min(.025,t*.09)*h*sin(a*4+7*t)+r*.126*u*t*t)))
        row=b.ring(pts)
        if j and sack and j in (4,5):
            for q in range(20):
                patch=q in (14,15,16,17)
                b.face((prev[q],prev[(q+1)%20],row[(q+1)%20],row[q]),('linen' if i%2 else 'hemp') if patch else m)
                if patch:
                    edge=prev if j==4 else row
                    m2='twine' if i%2 else 'linen'
                    patch_stitch(b,b.v[edge[q]],b.v[edge[q+1]],m2)
                    if q in [14,17]:
                        s=q if q==14 else 18
                        patch_stitch(b,b.v[prev[s]],b.v[row[s]],m2)
        elif j: b.bridge(prev,row,m)
        prev=row
    if sack:
        x=taper*r*.775
        for t in [.864,.885,.899]:
            b.cap('twine',(x,0,t*h),r*.257,.005,11)
        b.pipe('twine',[(x,-.22*r,h*.88),(x+.025,-.39*r,h*.9),(x+.043,-.69*r,h*.795)],.003)
    else:
        if i%2==0 or i==1: parcel_knot(b,r,h,i)
        for s in (-1,1):
            x=s*.34*r
            b.pipe('twine' if i%2 else 'ink',[(x,0,.002),(x,-r*.759,.003),(x,-.825*r,h*.28),(x,-.811*r,h*.72),
                  (x,-r*.173,h*.983),(x,.165*r,h*.97),(x,.82*r,h*.713),(x,.794*r,.002),(x,0,.002)],.0021,5)
        b.pipe('cotton',[(r*(t+taper),.003,h*(.982+.051*t)) for t in [-.85,-.69,-.48,0,.48,.655,.86]],.005,6)
        if i%3!=2:
            b.pipe('stamp',[(-r*.57,-.817*r,h*.389),(-.012,-.821*r,h*.409),(.46*r,-.832*r,h*.434)],.006,5)

def provision():
    # Three staggered rows per shelf, bulk, sauces, bottles and dry stores.
    rows=SHELF_ROWS
    counts=dict.fromkeys('jbptcs',0)
    rng=random.Random(SEED+95)
    for level,orders in enumerate(rows):
        a=Batch('provisions '+str(level+1))
        for j,order in enumerate(orders):
            a.back_row=j>0
            widths=[dict(c=1.33,t=1.1,s=1.42,b=.815,j=.92,p=1.02,f=1.32)[m]*rng.uniform(.92,1.11) for m in order]
            scale=(LW-.122)/sum(widths)
            x=LX-(LW-.122)*.5
            for m,w in zip(order,widths):
                w*=scale
                k=len(a.v)
                xx=x+w/2; x+=w
                y=LY+[-.157,.002,.151][j]+rng.uniform(-.011,.011)
                z=F+SHELF_LEVELS[level]-.0003
                key='j' if m=='f' else m
                counts[key]+=1
                i=counts[key]
                if level==3 and key=='j' and i==19: y+=.008  # clear the parcel's folded corner
                r=min(.073,w*rng.uniform(.389,.47))
                yaw=rng.uniform(-.62,.88)
                if j==0:
                    y+=-.019 if i%3==1 else .013 if i%3 else -.006
                    if m=='p': yaw=-.283 if i%2 else .32
                    if m=='b' and i%2: yaw+=.184
                    if i%4==1: xx+=.003
                    if i%4==2: xx-=.005
                rot=(0,0,yaw)
                if m=='c':
                    hh=rng.uniform(.204,.296)
                    if level==3 and j==0 and i==8: basket(a,r,hh,i)
                    else: jar(a,r,hh,rng,i,True)
                if m=='s': parcel(a,r,rng.uniform(.224,.387),rng,i,True)
                if m=='t': tin(a,r,rng.uniform(.181,.268),rng,i)
                if m=='b': bottle(a,r*.87,rng.uniform(.207,.391),rng,i)
                if m=='j': jar(a,r,rng.uniform(.115,.233),rng,i)
                if m=='p': parcel(a,.94*r,rng.uniform(.143,.256),rng,i)
                if m=='f':
                    jar(a,.052,.139,rng,i)
                    xx-=.064; z+=.051; rot=(0,pi/2,-.226)
                if m in ['s','p'] and j==0:
                    # Lower shoulders where the tied packet has gone slack.
                    top=max(v[2] for v in a.v[k:])
                    for idx in range(k,len(a.v)):
                        u,v,h=a.v[idx]
                        t=max(0,h/top)
                        a.v[idx]=(u+.014*t**2*sin(i),v-.018*t**2,
                            h-t**2*(.012+.025*(1-.78*(u/r)**2)+.013*sin(i+12*u)))
                place(a,k,(xx,y,z),rot)
        a.finish(smooth=True)
    assert tuple(counts.values())==RACK_GOODS,counts


# Zinc washstand and water

def zinc_bowl(b,x,y,z,width,depth):
    # Deep drawn, made from one sheet. Sides return to a folded lip.
    prev=None
    for w,d,rad,h,mat in [(.004,.004,.002,-.227,'zinc'),(.86,.814,.067,-.227,'zinc'),
            (.891,.843,.064,-.222,'zinc'),(.921,.866,.059,-.207,'zinc'),(.974,.985,.037,-.034,'zinc'),
            (1,1,.022,-.027,'tin'),(1,1,.022,-.007,'chrome'),(.993,.995,.022,-.003,'zinc'),
            (.923,.915,.046,-.002,'zinc'),(.902,.898,.048,-.01,'zinc'),
            (.853,.824,.069,-.179,'zinc'),(.83,.80,.074,-.196,'zinc'),(.77,.732,.079,-.215,'zinc'),
            (.21,.212,.033,-.22,'zinc'),(.01,.01,.002,-.22,'zinc')]:
        pts=[]
        for i in range(4):
            sx=[1,-1,-1,1][i]; sy=[1,1,-1,-1][i]
            for j in range(7):
                t=pi/2*(i+j/6)
                pts.append((x+sx*(width*w*.5-rad)+rad*cos(t),y+sy*(depth*d*.5-rad)+rad*sin(t),z+h+.0008*sin(i*4+j)))
        row=b.ring(pts)
        if prev: b.bridge(prev,row,last)
        else: b.face(row[::-1],mat)
        prev,last=row,mat
    b.face(row,mat)
    b.cap('iron',(x,y,z-.222),.046,.009,20)
    b.cap('chrome',(x,y,z-.216),.032,.004,20)
    for j in range(9): b.cap('ink',(x+.019*sin(tau*j/9),y+.019*cos(tau*j/9),z-.214),.004,.0016,7)

def sink():
    z=SINK_Z
    a=Batch('sink trestle and iron straps')
    b=Batch('riveted wash basin')
    front=EDGE
    left=WX-WW/2
    right=WX+WW/2
    for s in (-1,1):
        x=WX+s*(WW/2-.056)
        for w in (-1,1):
            y=WY+w*(WD/2-.043)
            a.box('paint',(x,y,WZ-.017),(.051,.062,WH-.034))
            a.box('iron',(x,y,F+.038),(.054,.066,.076))
            a.box('tin',(x,y,z-.149),(.054,.066,.047))
            if w<0:
                for h in [-.145,-.184,-.297]:
                    b.cap('brass',(x,y-.032,z+h),.008,.009,8,(pi/2,0,0))
        a.box('paint',(x,WY,z-.275),(.051,WD-.04,.065))
        a.box('elm',(x,WY,z-.058),(.052,WD-.041,.068))
    a.box('plank',(WX,WY+WD/2-.053,z-.219),(WW-.08,.05,.061))
    a.box('paint',(WX,front+.024,z-.237),(WW-.066,.045,.054))
    a.box('zinc',(WX,front+.012,z-.107),(WW-.013,.022,.197))
    a.box('tin',(WX,front+.007,z-.201),(WW-.008,.018,.017))
    a.box('zinc',(WX,front+.018,z-.013),(WW-.008,.031,.022))
    a.box('zinc',(WX,WY+.269,z-.02),(WW,.052,.032))
    a.box('zinc',(WX,WY+.281,z+.015),(WW,.016,.087))
    a.box('tin',(WX,WY+.275,z+.056),(WW,.019,.007))
    a.box('zinc',(WX+.312,WY,z-.042),(.425,WD-.048,.049),(0,-.021,0))
    a.box('tin',(right-.009,WY,z-.08),(.017,WD-.012,.137))
    b.pipe('chrome',[(left+.007,front+.01,z-.009),(left+.016,front+.006,z-.005),
             (WX-.21,front+.006,z-.006),(WX+.188,front+.006,z-.005),(right-.027,front+.005,z-.006),
             (right-.011,front+.009,z-.009)],.004,8)
    zinc_bowl(b,BASIN_X,WY-.01,z,.617,WD-.028)
    for j in range(10):
        y=front+.057+.049*j
        b.pipe('zinc',[(x,y,z+h) for x,h in [(right-.411,-.022),(right-.388,-.016),(right-.368,-.013),(right-.075,-.006),(right-.059,-.008),(right-.047,-.016)]],.006,10)
    for x in [left+.014,left+.042,right-.017,right-.119]:
        for dz in (.056,.157): b.cap('iron',(x,front,z-dz),.006,.008,9,(pi/2,0,0))
    a.box('tin',(left+.224,front-.002,z-.104),(.175,.0068,.094),(0,.091,0))
    for i in range(4):
        b.cap('rust',(left+.224+(-1)**i*.074,front-.005,z-.104+(-1)**(i//2)*.032-(-1)**i*.006),.0045,.006,8,(pi/2,0,0))
    a.finish(.0019)
    b.finish(smooth=True)
    tiles()
    plumbing()
    pails()

def missing_tile(a,b,x,z,index):
    # The cement bed is still here. Thin shards cling to two of the corners.
    rng=random.Random(SEED+218+index)
    a.box('mortar',(x,Y-.02,z),(.146,.011,.147))
    for i in range(13):
        u=-.06+.0098*i
        for j in range(2):
            length=rng.uniform(.018,.068)
            top=rng.uniform(-.002,.060)
            if j: top=-.038+rng.uniform(-.012,.022)
            b.pipe('cement' if i%3 else 'old stain',[(x+u+.013*t,Y-.0252,z+top-length*t) for t in (0,.6,1)],
                       [.0008,rng.uniform(.001,.0034),.00031],4)
    for i,(s,d) in enumerate([(1,1),(-1,-1)]):
        if index==21: s=-s
        w=rng.uniform(.062,.129)
        h=rng.uniform(.067,.126)
        pts=[(0,0),(w,0),(.84*w,.23*h),(.59*w,.37*h),(.51*w,.52*h),(.42*w,.515*h),(.212*w,.753*h),(0,h)]
        def edge(y):
            return b.ring([(x+(.073-u)*s,Y-y,z+(.073-v)*d) for u,v in pts])
        rim=edge(.0347)
        b.bridge(edge(.025),rim,'cork')
        b.face(rim if s*d>0 else rim[::-1],'tile' if i else 'tea glaze')

def mineral_run(b,m,x,y,z,h,w,seed):
    """Scale with a hard water line, a thin rust vein and uneven margins."""
    rng=random.Random(SEED+seed)
    for i in range(14):
        t=i/13
        u=x+.003*sin(12*t+seed)+.006*t
        r=w*(1-t**1.15)*rng.uniform(.39,1.38)
        edge=b.ring([(u+s*r,y,z-t*h) for s in [-1,-.54,.14,.81,1.04]])
        if i:
            for j,col in enumerate(['slime',m,'scale' if seed%3 and i%7 else 'tarnish','old stain']):
                b.face((edge[j],edge[j+1],prev[j+1],prev[j]),col)
        prev=edge

def tiles():
    rng=random.Random(SEED+37)
    a=Batch('mixed salvage tile')
    b=Batch('hairline cracks and lime trails')
    nx,nz=TILE_GRID
    z=SINK_Z-.039; y=Y-.033
    a.box('damp',(WX,Y-.009,z+nz*TILE_SIZE/2),(TILE_SIZE*nx+.011,.019,TILE_SIZE*nz+.01))
    for j in range(nz):
        for i in range(nx):
            k=j*nx+i
            xx=WX+(i-(nx-1)/2)*TILE_SIZE+rng.uniform(-.0013,.0013)
            zz=z+(j+.5)*TILE_SIZE+rng.uniform(-.0012,.0012)
            yy=y+rng.uniform(-.00145,.00145)
            if k in (21,10):
                missing_tile(a,b,xx,zz,k)
                continue
            mat='moss' if k in [9,27] else ('celadon' if k in [0,13,20,26,32] else 'tile')
            if k in (1,8,15,18,23,31): mat='tea glaze'
            a.box(mat,(xx,yy+.009,zz),(TILE_SIZE-rng.uniform(.0027,.0057),.018,TILE_SIZE-rng.uniform(.0028,.0051)),
                  (rng.uniform(-.016,.016),rng.uniform(-.015,.015),rng.uniform(-.015,.015)))
            if k in CRACKS:
                sign=1 if k in [7,16,24,30] else -1
                path=[(xx+sign*(.101+.016*sin(k))*(t/10-.5)+rng.uniform(-.012,.012),yy-.00208,
                       zz+(.145*(t/10-.5))) for t in range(11)]
                if k in (24,7): path=[(xx+z1-zz,y1,zz-x1+xx) for x1,y1,z1 in path]
                b.pipe('umber' if k in (22,30) else 'old stain',path,[rng.uniform(.00085,.00212) for _ in path],4)
                if k in [16,22,30]:
                    b.pipe('damp',[path[6],(xx-.012*sign,yy-.002,zz+.019),(xx-.039*sign,yy-.002,zz+.013),
                           (xx-.073*sign,yy-.002,zz+.042)],[.00148,.00136,.00094,.00027],4)
                for n in (0,5,10):
                    pt=path[n]
                    wood_loss(b,(pt[0],pt[1]-.00047,pt[2]),rng.uniform(.005,.016),.009,'old stain',n+k)
    a.finish(.0023)
    for i,(x0,top,h,w) in enumerate([(-.466,.212,.158,.014),(-.336,.209,.189,.011),(-.236,.25,.216,.024),(.094,.148,.158,.015)]):
        mineral_run(b,'rust' if i!=1 else 'scale',WX+x0,Y-.0365,SINK_Z+top,h,w,51+i)
        mineral_run(b,'damp',WX+x0+.026,Y-.0367,SINK_Z+top-.013,h*.82,w*.39,79+i)
    for i in range(N_RUNS):
        x=WX+rng.choice([-.418,-.21,-.083,.12,.381])+rng.uniform(-.029,.026); top=SINK_Z-rng.uniform(.027,.078)
        ht=rng.uniform(.055,.151)
        mineral_run(b,['scale','slime','tarnish'][i%3],x,EDGE-.001-i*.00002,top,ht,rng.uniform(.003,.012),100+i)
        b.pipe('scale',[(x+.019+rng.uniform(-.005,.005),Y-.001,.903-.44*j/7) for j in range(8)],
               [rng.uniform(.005,.023)*(1-.107*j) for j in range(8)],5)
    b.finish(smooth=True)

def plumbing():
    a=Batch('bent plumbing and elbows')
    z=SINK_Z; x=BASIN_X-.018
    # Waste and rough S trap, swept elbows and screwed compression nuts.
    a.pipe('scrubbed metal',[(BASIN_X,WY,z-.218),(BASIN_X,WY,z-.415),
         (BASIN_X+.005,WY+.033,z-.453),(BASIN_X+.023,WY+.083,z-.459),
         (BASIN_X+.041,WY+.128,z-.434),(BASIN_X+.047,WY+.136,z-.359),
         (BASIN_X+.036,WY+.166,z-.338),(BASIN_X+.031,Y+.016,z-.336)],.027,14)
    for dz,r in ((-.245,.051),(-.31,.034),(-.394,.031)):
        a.cap('chrome' if dz!=-.31 else 'tarnish',(BASIN_X,WY,z+dz),r,.033,10)
    for i in range(7):
        a.pipe('linen' if i%3 else 'twine',[(BASIN_X+.029*sin(t*pi/8),WY+.029*cos(t*pi/8),
              z-.364+.005*i+.006*cos(t*pi/8)) for t in range(17)],.00351,5)
    for y in [Y-.016,Y-.09]: a.cap('tarnish',(BASIN_X+.03,y,z-.336),.041,.034,10,(pi/2,0,0))
    a.pipe('tarnish',[(WX+.134,Y-.043,F+.003),(WX+.106,Y-.042,.369),(WX+.11,Y-.04,.707),
           (WX+.103,Y-.053,.767),(WX+.103,Y-.059,z+.097),(WX+.08,Y-.058,z+.14),
           (x+.041,Y-.061,z+.141),(x,Y-.067,z+.151),(x,Y-.067,z+.233)],.016,12)
    for zz in [.18,.339,.689,.923,z+.066]:
        a.cap('iron',(WX+.106 if zz>.25 else WX+.129,Y-.052,zz),.021,.039,8)
    a.cap('tarnish',(x+.15,Y-.061,z+.141),.023,.041,8,(0,pi/2,0))
    # Cast brass bibcock with worn nose and four spoke handwheel.
    y=Y-.164; h=z+.239
    for yy,rad,d,m in ((Y-.042,.046,.017,'iron'),(Y-.074,.029,.028,'chrome'),
                    (Y-.103,.022,.059,'tarnish'),(Y-.117,.032,.022,'brass')):
        a.cap(m,(x,yy,h),rad,d,10,(pi/2,0,0))
    # Pipe sweeps aside on an aged elbow. A projecting polished thread marks
    # where the rubber hose normally slips on.
    a.pipe('chrome',[(x,Y-.11,h),(x,y,h),(x+.011,y-.043,h-.004),
             (x+.041,y-.072,h-.008),(x+.074,y-.102,h-.009),(x+.086,y-.119,h-.014),
             (x+.092,y-.127,h-.022),(x+.094,y-.131,h-.033),(x+.094,y-.131,h-.087)],
             [.022,.029,.022,.02,.019,.019,.019,.018,.017],16)
    nx=x+.094; ny=y-.131
    for z0,diam in [(-.049,.02),(-.06,.021),(-.071,.022),(-.082,.019)]:
        a.cap('brass',(nx,ny,h+z0),diam,.007,14)
    a.cap('ink',(nx,ny,h-.087),.014,.004,14)
    a.cap('tarnish',(x+.014,y-.04,h-.004),.026,.022,8,(pi/2,0,.36))
    for dz,rad,d,m in ((.025,.028,.027,'chrome'),(.041,.022,.018,'brass'),(.064,.01,.033,'chrome'),(.084,.015,.021,'brass')):
        a.cap(m,(x,y,h+dz),rad,d,10)
    a.pipe('lacquer',[(x+.053*cos(t*pi/16),y+.053*sin(t*pi/16),h+.083+.003*sin(t*pi/4)) for t in range(33)],.007,7)
    for t in (0,.5*pi):
        a.pipe('lacquer',[(x+k*cos(t),y+k*sin(t),h+.084) for k in [-.052,.052]],.005,7)
    a.cap('chrome',(x,y,h+.095),.009,.007,6)
    a.finish(smooth=True)

def runoff():
    # A bead creeps down the sink front. The film above it is a shallow
    # convex section whose wet length increases as the bead slips.
    x=.82; y=EDGE+.00067; z=SINK_Z-.032
    b=Batch('wake on washstand')
    c=Batch('washstand bead')
    c.turn('droplet',Z,[(0,-.006),(.004,-.0048),(.0053,-.002),(.005,.001),(.0029,.006),(.0016,.013),(0,.015)],12)
    bead=c.finish(smooth=True)
    trail=[(.0,.005),(.001,.023),(.004,.046),(.002,.076),(-.003,.099),
           (-.005,.123),(-.004,.133),(-.006,.147),(-.006,.158)]
    for k,(dx,down) in enumerate(trail):
        row=b.ring([(x+dx+u*(.00195+.00037*sin(k*4.57)),y-.0012*(1-u*u),z-down) for u in (-1,0,1)])
        if k: b.bridge(row,prev,'film',False)
        prev=row
    ob=b.finish(smooth=True)
    ob.shape_key_add(name=P+'drawn',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=ob.name+' dribble'
    frames=(1,18,45,62,68,71,82,108,122)
    for i,(dx,down) in enumerate(trail):
        sk=ob.shape_key_add(name=P+'front '+str(i),from_mix=False)
        for j in range(3*(i+1),len(b.v)):
            sk.data[j].co=b.v[3*i+j%3]
        for j in range(max(i-1,0),min(len(trail),i+2)):
            sk.value=1 if i==j else 0
            sk.keyframe_insert(data_path='value',frame=frames[j])
        bead.location=(x+dx,y-.0005,z-down)
        bead.scale=(.59+.051*i,.51+.047*i,.46+.057*i+(.57 if i in (4,5) else 0))
        for k in ('location','scale'): bead.keyframe_insert(data_path=k,frame=frames[i])
    for action,name in ((bead.animation_data.action,'sliding bead'),(keys.animation_data.action,'wet track')):
        action.name=P+name
        for fc in action.fcurves:
            for key in fc.keyframe_points: key.interpolation='LINEAR'


def tap_bead():
    # One slow loss from the tap, far smaller than the featured ladle drops.
    x=BASIN_X-.018+.094; y=Y-.164-.131; z=SINK_Z+.239-.088
    b=Batch('bead at bibcock')
    b.turn('droplet',Z,[(0,-.0094),(.0038,-.008),(.0058,-.005),(.005,-.002),(.0031,0),(.0037,.003),(0,.004)],14)
    ob=b.finish(smooth=True)
    fall=[]
    for release in (4,41,77,114):
        fall.extend([(release+dt,size,down,stretch) for dt,size,down,stretch in [
            (-25,.17,0,.21),(-16,.54,0,.58),(-5,.87,0,1.01),(-1,1,0,1.69),
            (0,.97,.005,1.92),(1,.94,.015,1.32),(2,.921,.04,1.16),(3,.91,.083,1.43),
            (4,.89,.142,1.66),(5,.88,.218,1.74),(6,.84,.312,1.8),
            (7,.001,.338,.001),(8,.001,0,.001)]])
    for frame,size,down,stretch in fall:
        ob.location=(x+.006+.023*down,y-.009-.038*down,z-down)
        ob.scale=(size,size,stretch)
        for key in ('location','scale'): ob.keyframe_insert(data_path=key,frame=frame)
    action=ob.animation_data.action
    action.name=P+'slow leak'
    for fc in action.fcurves:
        for key in fc.keyframe_points: key.interpolation='LINEAR'

def corrosion(b,corners):
    # Inset two eccentric rings in the omitted quad with a jagged eaten-through edge.
    mid=sum(map(Vector,corners),Vector((0,0,0)))/4
    outer=[]; burn=[]; hole=[]
    for i in range(16):
        t=i/4; j=int(t)
        p=Vector(corners[j]).lerp(Vector(corners[(j+1)%4]),t-j)
        outer.append(tuple(p))
        v=(p-mid).normalized()
        r=(.0052+.00147*sin(i*2.9+mid.z*141)+.00112*cos(i*1.77))*(.78 if mid.z<.1 else 1)
        burn.append(tuple(mid+v*min((p-mid).length*.965,r+.003+.0007*sin(i))+Vector((0,-.0008,0))))
        hole.append(tuple(mid+v*r+Vector((0,.001,0))))
    b.bridge(b.ring(outer),b.ring(burn),'enamel')
    b.bridge(b.ring(burn),b.ring(hole),'rust')
    b.pipe('umber',hole+[hole[0]],.0014,4)

def spare_hose():
    # Soft rubber hose put back over an iron J hook. Its free end is wrapped
    # with frayed cloth where it fits over the ribbed spout above.
    x,y,z=.978,4.736,.685
    b=Batch('rolled rubber hose')
    b.pipe('iron',[(x,EDGE+.051,z+.049),(x,y+.074,z+.05),(x,y+.063,z-.008),(x,y-.043,z-.008),
                     (x,y-.058,z+.031)],.009,7)
    for i in range(3):
        b.pipe('rubber',[(x+.009*i+(.134-.005*i)*cos(t)+.014*sin(2*t+.57*i),
                        y+.021*i+.012*sin(3*t+i),
                        z-.158+.002*i+(.162+.004*i)*sin(t)+.011*sin(2*t+.69*i))
                        for t in [j*tau/32+1.57 for j in range(33)]],.012,7)
    b.pipe('rubber',[(x-.012,y,z+.004),(x-.077,y-.02,z-.037),(x-.098,y-.03,z-.122),
                      (x-.084,y-.059,z-.199),(x-.052,y-.086,z-.25),(x-.049,y-.091,z-.281)],.0125,8)
    for h,r,m in [(.243,.016,'twine'),(.249,.016,'cotton'),(.256,.017,'twine'),(.261,.015,'tin'),(.274,.015,'brass'),(.283,.01,'ink')]:
        b.cap(m,(x-.05,y-.09,z-h),r,.008,8,(.18,.09,0))
    for j in range(3):
        b.pipe('linen',[(x+.107+.021*cos(t)-.002*j,y+.029+.044*sin(t),z-.234+.009*j+.014*cos(t))
                         for t in [q*tau/12 for q in range(13)]],.0046,4)
    b.finish(smooth=True)

def sink_tools():
    rng=random.Random(SEED+712)
    # A well-used coconut fibre brush on the outside wall of the basin.
    a=Batch('coir brush')
    b=Batch('screw eyes and bristles')
    x=.546; z=SINK_Z-.041
    b.pipe('chrome',[(x,EDGE+.023,z),(x,EDGE-.026,z),(x,EDGE-.037,z+.016)],.007,7)
    for side in [-1,1]:
        b.pipe('hemp',[(x,EDGE-.029,z+.004),(x+.013*side,EDGE-.044,z-.014),
                    (x+.012+.007*side,EDGE-.047,z-.05)],.0035,5)
    k=len(b.v)
    a.box('lacquer',(0,0,-.057),(.041,.021,.129))
    a.box('tongue',(0,.006,-.157),(.051,.031,.116))
    a.box('iron',(0,.003,-.107),(.051,.034,.024))
    for dz in [-.006,-.073,-.107,-.164]:
        b.cap('tin',(0,-.012,dz),.006,.009,8,(pi/2,0,0))
    for j in range(9):
        for i in range(6):
            u=(i-2.5)*.008; v=-.125-.0096*j
            b.pipe(rng.choice(['twine','straw','cane1','cane5','cork']),
                [(u,-.009,v),(u*1.17,-.023,v-.003),
                 (u*1.46+rng.uniform(-.003,.003),rng.uniform(-.034,-.043),v-.009+rng.uniform(-.003,.003))],
                  [.0042,.0051,.0041],5)
    rot=(-.018,-.112,.412)
    place(a,0,(x+.009,EDGE-.046,z-.044),rot)
    place(b,k,(x+.009,EDGE-.046,z-.044),rot)
    a.finish(.005)
    b.finish(smooth=True)
    # Old hammer marks and buckling around the soldered repair.
    c=Batch('solder and rust on sink')
    x=WX-WW/2+.224; z=SINK_Z-.104
    for i in range(4):
        dx,dz=(-1)**i*.074,(-1)**(i//2)*.032-(-1)**i*.006
        for j in range(3):
            wood_loss(c,(x+dx+rng.uniform(-.005,.005),EDGE-.00558-.00013*j,z+dz-.003*j),.026-j*.006,
                      .019+.006*j,'tarnish' if j==0 else 'rust',j+4*i)
        c.cap('iron',(x+dx,EDGE-.006,z+dz),.0062,.008,7,(pi/2,0,0))
        mineral_run(c,'rust',x+dx,EDGE-.0062,z+dz,.042 if dz>0 else .021,.006,320+i)
    k=len(c.v)
    for side in [-1,1]:
        c.pipe('tin',[(.086*(j/8-1),-.0058,.046*side+.0017*sin(5*j)) for j in range(17)],
               [rng.uniform(.0014,.0033) for _ in range(17)],5)
    place(c,k,(x,EDGE,z),(0,.091,0))
    for i in range(16):
        xx=.492+i*.029+rng.uniform(-.008,.008)
        if i%3==0:
            c.cap('tarnish',(xx,EDGE-.001,SINK_Z-.029),.0053,.007,7,(pi/2,0,0))
        for j in range(rng.randint(1,4)):
            wood_loss(c,(xx+rng.uniform(-.018,.015),EDGE-.003-j*.00006,SINK_Z-rng.uniform(.172,.209)),
                      rng.uniform(.011,.063),rng.uniform(.004,.017),rng.choice(['slime','tarnish','tin','rust']),j+i)
    c.finish()
    spare_hose()


def sink_details():
    rng=random.Random(SEED+121)
    b=Batch('limescale and rivet stains')
    a=Batch('little soap shelf')
    z=SINK_Z
    # Soap holder, soap remnants, reed brush and enamel mug.
    x=WX-.404; y=Y-.115
    for xx in (x-.067,x+.067):
        a.box('iron',(xx,Y-.042,z+.184),(.017,.019,.118))
        b.cap('chrome',(xx,Y-.053,z+.207),.008,.009,8,(pi/2,0,0))
        b.pipe('tarnish',[(xx,Y-.042,z+.136),(xx,y-.043,z+.136),(xx,y-.043,z+.157)],.0045,6)
    for j in range(5):
        b.pipe('tin',[(xx,y+j*.02-.036,z+.143) for xx in [x-.078,x+.078]],.0047,7)
    a.box('soap',(x+.007,y+.002,z+.163),(.103,.061,.032),(0,-.026,-.255))
    a.box('glaze',(x-.019,y+.007,z+.185),(.063,.036,.014),(0,.045,-.11))
    a.finish(.0056)
    a=Batch('scrubbing mug')
    cx=WX+.183; cy=WY+.081
    a.turn('enamel',(cx,cy,z-.011),[(0,0),(.039,0),(.042,.004),(.047,.128,'blue'),(.049,.13,'blue'),
                (.049,.136,'blue'),(.045,.137),(.043,.134),(.042,.126),(.039,.011),(0,.011)],27)
    a.pipe('blue',[(cx-.041-.044*sin(t*pi/14),cy,z+.062+.043*cos(t*pi/14)) for t in range(15)],.0055)
    for i in range(3):
        h=.198+.049*i
        dx=[-.058,.036,-.015][i]
        dy=[-.011,.029,.048][i]
        a.pipe(['elm','cane5','tin'][i],[(cx,cy,z+.01),(cx+dx,cy+dy,z+h)],.009,9)
        if i==2:
            for j in range(N_BRUSH_FIBRES):
                u=rng.uniform(-.013,.013)
                v=rng.uniform(-.012,.012)
                a.pipe('straw' if j%3 else 'twine',[(cx+dx+u*.72,cy+dy+v*.72,z+h-.034),
                    (cx+dx+u,cy+dy+v,z+h),(cx+dx+1.9*u,cy+dy+v*2,z+h+rng.uniform(.022,.046))],.0029,4)
            a.cap('tin',(cx+dx,cy+dy,z+h-.019),.019,.013,12)
    a.finish(smooth=True)
    # Three local paths under leaky fittings. The remaining glaze stays clean.
    for i in range(N_TILE_RUNS):
        x=rng.choice([WX-.24,WX+.096,WX-.404])+rng.uniform(-.044,.039)
        z0=z+rng.uniform(.115,.18)
        h=rng.uniform(.034,.17)
        path=[(x+.0011*sin(t+.594*i),Y-.03334,z0-h*t/7) for t in range(8)]
        b.pipe('scale' if i%3 else 'moss',path,[rng.uniform(.00056,.00194)*(1-.113*t) for t in range(8)],4)
    for i in range(N_SCRATCHES):
        xx=WX+rng.uniform(-.465,.39); zz=z-rng.uniform(.028,.195)
        b.pipe('tin' if i%3 else 'tarnish',[(xx,EDGE-.00031,zz),(xx+.014,EDGE-.00014,zz+.001),
           (xx+rng.uniform(.017,.07),EDGE-.0006,zz+rng.uniform(-.009,.007))],[.0001,rng.uniform(.00032,.00088),.0001],4)
    b.finish(smooth=True)

def pail_spill():
    # Patches stay clear of the aisle boundary south of REAR_Y.
    rng=random.Random(SEED+602)
    b=Batch('spilt rinse water')
    for i in range(N_SPILLS):
        if i<2:
            x=WX-.318+.588*i; y=B.REAR_Y+.249; r=.187-.032*i
        else:
            angle=rng.uniform(0,tau); d=rng.uniform(.161,.307)
            x=WX-.292+cos(angle)*d; y=max(B.REAR_Y+.056,B.REAR_Y+.241+sin(angle)*d)
            r=rng.uniform(.001,.021)
        p=[]
        for j in range(40 if i<2 else 9):
            theta=tau*j/(40 if i<2 else 9)
            w=r*(1+.144*cos(7*theta)+.173*sin(3*theta+i)+.091*cos(13*theta+i))
            p.append((x+cos(theta)*w,y+.731*sin(theta)*w,F+.00075+i*.000013))
        b.face(b.ring(p),'wetfloor')
    b.finish()

def metal_tub(b,x,y,r,h,m,yaw,holes):
    k=len(b.v)
    n=40
    pts=[(0,0),(.761,0),(.784,.012),(.79,.021),(.793,.13*h),(.81,.17*h),(.842,h*.29),(.857,h*.345),
         (.886,h*.479),(.903,h*.554),(.944,h*.796),(.955,h*.82),(.972,h*.832),(.976,h*.858),(.966,h*.873),
         (.981,h-.017),(1,h-.012),(1,h-.003),(.978,h),(.949,h-.003),(.945,h-.012)]
    hole_ids=((7,29),(9,32))
    for j,(w,z) in enumerate(pts):
        row=b.ring([(r*w*cos(t*tau/n),r*w*sin(t*tau/n),z+.001*sin(t*3.14159*.3)*w) for t in range(n if w else 1)])
        if j:
            mat='blue' if j in [16,17,18,19] else 'iron' if j in (1,2) else m
            if holes and j in [7,9]:
                for t in range(n):
                    if (j,t) in hole_ids:
                        corrosion(b,[b.v[q] for q in (prev[t],prev[t+1],row[t+1],row[t])])
                    else: b.face((prev[t],prev[(t+1)%n],row[(t+1)%n],row[t]),mat)
            else: b.bridge(prev,row,mat)
        prev=row
    b.cap('damp',(0,0,.015),r*.784,.006,28)
    b.cap('water',(0,0,h*.156),r*.816,.003,32)
    for side in (-1,1):
        b.cap('iron',(side*r*.97,0,h*.804),.018,.023,10,(0,pi/2,0))
    if holes:
        # Oxide flaking round the two leaks. Rust runs follow the taper.
        rng=random.Random(SEED+918)
        def rust_point(a,v):
            index=next(index for index in range(2,14) if pts[index][1]>v)
            w1,z1=pts[index-1]; w2,z2=pts[index]
            radius=r*(w1+(w2-w1)*(v-z1)/(z2-z1))+.0006
            return (radius*cos(a),radius*sin(a),v)
        for i,(j,t) in enumerate(hole_ids):
            angle=(t+.5)*tau/n
            v=.5*(pts[j-1][1]+pts[j][1])
            for q in range(24):
                a=angle+rng.gauss(-.016 if i else .03,.088)
                z=v+rng.gauss(.0,.012 if i else .007)
                if abs(a-angle)<.064 and abs(z-v)<.006: continue
                w=rng.uniform(.005,.056 if i else .035)
                s=rng.uniform(.0007,.004)
                b.pipe(rng.choice(['rust','tarnish','umber','rust']),[rust_point(a-w,z+s*.74),
                    rust_point(a,z-.001),rust_point(a+w,z+s*.26)],[.00063,s,.0004],4)
            for q in range(3):
                length=rng.uniform(.019,.046) if not i else rng.uniform(.026,.099)
                a=angle+.04*q-.04
                b.pipe(['tarnish','rust','slime'][q],[rust_point(a+.009*sin(i+u),v-.005-length*u/8)
                    for u in range(9)],[(.0032-.00034*u)*rng.uniform(.6,1.34) for u in range(9)],4)
        # Scraped enamel around the two suspension points.
        for side in [-1,1]:
            for i in range(8):
                t=(.122*i+.051)*side
                rr=r*(.95 if i>4 else .975)
                hh=h*(.84+.047*sin(i*5+side))
                b.pipe('rust' if i%3 else 'tarnish',[(rr*cos(t+.049*j)*side,-rr*sin(abs(t+.049*j)),hh+.002*sin(j*3)) for j in range(4)],
                    [.0006,.0027,.002,.0005],4)
        b.pipe('iron',[(r*1.013*cos(t*pi/28),-r*.717*sin(t*pi/28),h*.813+r*.938*sin(t*pi/28)) for t in range(29)],.004,7)
        b.pipe('tongue',[(r*1.013*cos(t*pi/28),-r*.717*sin(t*pi/28),h*.813+r*.938*sin(t*pi/28)) for t in range(11,18)],.013,9)
    else:
        for side in [-1,1]:
            b.pipe('tin',[(r*side*(.945+.177*sin(t*pi/12)),r*.233*cos(t*pi/12),h*(.847+.065*sin(pi*t/12))) for t in range(13)],.007,7)
    place(b,k,(x,y,F+.0008),(0,0,yaw))

def pails():
    a=Batch('pail pair and tub')
    metal_tub(a,WX+.087,WY-.023,.232,.194,'moss',.18,False)
    metal_tub(a,WX-.28,B.REAR_Y+.256,.147,.271,'enamel',-.387,True)
    metal_tub(a,WX+.232,B.REAR_Y+.195,.143,.246,'jade',.45,False)
    a.finish(smooth=True)


# Moving towels, electrics and cleaning tools

def wet_cloth(base,name):
    # Generated coordinates carry the wet hem with the cloth.
    mat=M[base].copy(); mat.name=P+name
    M[name]=mat
    nt=mat.node_tree
    pr=craft.principled(mat)
    def calc(op,a,b,clamp=False): return craft._math(nt,op,a,b,clamp)
    pos=nt.nodes.new('ShaderNodeTexCoord').outputs['Generated']
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,xyz.inputs[0])
    n=craft._noise(nt,5.39,5,coords=pos,rough=.65).outputs['Fac']
    mask=calc('SUBTRACT',calc('MULTIPLY',n,.41),xyz.outputs['Z'])
    dark=calc('ADD',.49,calc('MULTIPLY',mask,4.35),True)
    col=craft._source(nt,pr.inputs['Base Color'])
    rough=craft._source(nt,pr.inputs['Roughness'],'VALUE')
    nt.links.new(craft._mix_color(nt,calc('MULTIPLY',dark,.46),col,S.linear('#38352F')),pr.inputs['Base Color'])
    nt.links.new(calc('SUBTRACT',rough,calc('MULTIPLY',dark,.23)),pr.inputs['Roughness'])
    pr.inputs['Sheen Weight'].default_value=.133

def clothespins(a,y,z):
    c=Batch('clothespins')
    for i,x in enumerate((WX-.394,WX-.279,WX+.121)):
        k=len(c.v); l=len(a.v)
        for s in (-1,1):
            m=['tongue','cork','cane2'][i]
            c.box(m,(0,.021*s,.003),(.015,.011,.053),(.225*s,0,.0))
            c.box(m,(0,.014*s,.043),(.015,.01,.038),(.003*s,0,.0))
            c.box('tarnish',(0,.0191*s,.028),(.018,.004,.005))
        a.cap('iron',(0,0,.029),.009,.022,10,(0,pi/2,0))
        for r in range(5):
            a.cap('tin',(-.008+r*.004,0,.029),.0104,.0023,9,(0,pi/2,0))
        for n in [-1,1]:
            a.pipe('iron',[(n*.01,0,.021),(n*.011,-.016,.012),(n*.007,-.026,.012),(0,-.026,.013)],.00134,5)
        rot=(.028,(-.235,.094,-.31)[i],.04+.145*i)
        place(c,k,(x,y,z),rot); place(a,l,(x,y,z),rot)
    c.finish(.0012)

def textiles():
    y=Y-.183
    z=CLOTH_RAIL
    a=Batch('wash rail')
    a.pipe('elm',[(WX-.486,y,z),(WX+.492,y,z)],.014,11)
    for s in (-1,1):
        x=WX+s*.469
        a.cap('iron',(x,Y-.022,z-.043),.041,.039,14,(pi/2,0,0))
        a.pipe('iron',[(x,Y-.03,z-.044),(x,y+.035,z-.044),(x,y,z-.026),(x,y,z+.014)],.009,9)
        a.cap('brass',(x,y,z),.02,.021,12,(0,pi/2,0))
    clothespins(a,y,z)
    a.finish(smooth=True)
    for old,new in [('linen','soaked linen'), ('towel','soaked blue'),('rag','soaked rag')]: wet_cloth(old,new)
    cloth('tea towel',WX-.347,y,z,.265,.523,.194,'soaked linen','indigo',0)
    cloth('blue huck',WX+.147,y,z,.312,.611,.406,'soaked blue','denim',1)
    cloth('sop cloth',WX+.034,EDGE+.006,SINK_Z-.013,.187,.286,.157,'soaked rag','linen',2,True)
    cloth('drying rag',WX+.368,EDGE+.005,SINK_Z-.013,.242,.235,.17,'denim','cotton',3,True)

def cloth(name,x,y,z,width,h,back,mat,bar,q,lip=False):
    b=Batch(name)
    # Travel from long front hem up over the rail and down the back.
    spans=[(0,1-j/26) for j in range(27)]+[(1,j/8) for j in range(1,9)]+[(2,j/13) for j in range(1,14)]
    points=[]
    nx=28
    for j,(side,t) in enumerate(spans):
        row=[]
        for i in range(nx+1):
            u=i/nx-.5; a=18*u+q*4
            sag=.036*sin(5*u+q)+(.113 if q==0 else -.098)*u+.008*sin(17*u+1.78*q)+.016*sin(7*t+5*u)*t
            radius=.019+.003*sin(15*u)
            if lip: radius=.021+.002*sin(15*u)
            waves=sin(a+.95*t)+.37*cos(a*1.75-3.1*t)+.21*sin(37*u+4*t+q)+.116*cos(29*u-8*t+1.15*q)
            if side==0:
                dx=(.041 if q==0 else -.034)*t*t+width*u*(.76+.156*t)+.009*t*sin(16*u+3*t+q)
                dy=-radius-(.027*waves+.024)*t**.76
                dz=-(h+sag)*t
            elif side==1:
                dx=width*u*.76; dy=-radius*cos(t*pi); dz=radius*sin(t*pi)
            else:
                dx=width*u*(.76+.169*t)
                dy=radius+(.024*waves+.013)*t**.71
                dz=-(back-sag*.4)*t
                if lip:
                    dy=radius+(back-.023)*t
                    dz=.016-.013*t+.004*waves*t
            if not lip:
                if side==0: dy-=.021*t*t*(u+.58)
                if side==2: dy+=.009*t
            else:
                if side==0: dy-=.029*t
            row.append((x+dx,y+dy,z+dz))
            points.append((u,t,side))
        idx=b.ring(row)
        if j:
            for i in range(nx):
                detail=((j in (3,5,46) and q!=1) or (q==1 and (i in (3,24,8) or j in (2,3,4,42))) or (q==3 and i in (4,5,6,21,22,23)))
                col=bar if detail else mat
                if q==1:
                    if i in (1,5,11,17,23,26) or j in (6,12,18,24): col='check'
                    if i in (3,24) or j in (5,42): col='selvedge'
                    if i in (9,10,11,12,13,14,15,16) and j in (9,10,11,12):
                        col='denim' if j in (9,12) or i in (9,16) else 'hemp'
                elif q==0:
                    if i in (2,24,26) or j in (6,24): col='selvedge'
                elif q==2:
                    if i in (2,3,23,25): col='hemp'
                b.face((prev[i],prev[i+1],idx[i+1],idx[i]),col)
        prev=idx
    # Turned hem continues around all exposed edges.
    for first,step,count in [(0,1,nx+1),((len(spans)-1)*(nx+1),1,nx+1),(0,nx+1,len(spans)),(nx,nx+1,len(spans))]:
        old=[]
        for i in range(count):
            n=first+step*i; xx,yy,zz=b.v[n]; u,t,side=points[n]
            old.append(n)
            b.v.append((xx+.0003,yy+.0022,zz-.0016)); points.append((u,t,side))
        b.bridge(old,list(range(len(b.v)-count,len(b.v))),mat,False)
    # Uneven bundles of unravelled cotton plus a stitched line along the hem.
    rng=random.Random(SEED+q*99)
    for i in range(nx):
        p=Vector(b.v[i]); r=Vector(b.v[i+1])
        for j in range(2 if q==1 else 1):
            start=p.lerp(r,rng.uniform(.1,.91))
            length=rng.uniform(.006,.022) if q!=3 else rng.uniform(.016,.036)
            if q==2: length*=.6
            count=len(b.v)
            curl=Vector((rng.uniform(-.007,.007),rng.uniform(-.004,.004),-length))
            b.pipe(mat if j==0 else 'towel',[start,start+curl*.4+Vector((.001,-.001,.002)),start+curl],[.00124,.00111,.0004],4)
            points.extend([points[i]]*(len(b.v)-count))
        p-=Vector((0,.001,.0)); r-=Vector((0,.001,.0))
        count=len(b.v)
        b.pipe('cotton' if q==0 else 'indigo',[p,p.lerp(r,.673)],.00091,4)
        points.extend([points[i]]*(len(b.v)-count))
    if q==1:
        for j in (8,12):
            for i in range(9,17):
                n=j*(nx+1)+i
                v=Vector(b.v[n])
                count=len(b.v)
                b.pipe('twine',[v,v+Vector((.002,-.002,.004)),v+Vector((.003,-.001,.009))],.0014,4)
                points.extend([points[n]]*(len(b.v)-count))
    o=b.finish(smooth=True)
    poses=[]
    for k in range(2):
        shape=[]
        for p,(u,t,side) in zip(b.v,points):
            xx,yy,zz=p
            gain=0 if side!=0 else (t**1.52)*(.666+.66*u*(-1)**q)*(.59 if lip else 1.13)
            angle=1.84*t+2.19*u+k*pi/2
            shape.append((xx+gain*(.056*sin(angle)+.023),yy-gain*(.066*cos(angle)+.051),zz+gain*(.019-.015*sin(angle))))
        curve=[]
        for f in range(-6,133,4):
            a=f*.159+q*2.7+.27*sin(f*.31+q)
            gust=.229+.76*exp(-((f-62-q*5)/22)**2)+.712*exp(-((f-104-q*2)/14)**2)
            curve.append((f,gust*(.4+.61*sin(a-k*pi/2))))
        poses.append(('flutter'+str(k),shape,curve))
    animate(o,poses)

def kicked_rag():
    b=Batch('kicked rag')
    for j in range(28):
        t=j/27
        row=[]
        for i in range(31):
            u=i/30
            w=sin(5*pi*u+3*t+1.2*cos(9*t))
            fold=(.5+.5*w)**1.71
            lift=.048*(sin(3*pi*t+8*u)*.5+.5)**2
            x=.379+.199*u+.026*sin(4*t+3*u)+.027*sin(13*u+7*t)*sin(pi*u)
            y=B.REAR_Y+.108+.143*t+.025*sin(5*u+t)-.041*fold
            z=F+.001+fold*(.025+.028*sin(pi*t))*(.41+.59*sin(pi*u))+lift*sin(pi*u)
            row.append((x,y,z))
        row=b.ring(row)
        if j: b.bridge(prev,row,'gunny' if j not in [4,6,25] else 'blue',False)
        prev=row
    ob=b.finish(smooth=True)
    mod=ob.modifiers.new(P+'rag thickness','SOLIDIFY')
    mod.thickness=.0022; mod.offset=0

def electrical():
    b=Batch('cloth wire and junctions')
    c=Batch('porcelain switch bases')
    x=WX-.077; y=Y-.017
    # Fused service with two ceramic switches. The wire leads to the header.
    for u in [-.016,.016]:
        b.pipe('ink' if u<0 else 'umber',[(x+u,y,1.824),(x+u-.006,y,1.975),
          (x+u+.007,y,2.197),(x+u,y,2.335),(x+u,y,2.579),(x+u-.01,y,2.69),
          (x-.31,y,2.653+u),(X+.251,y,2.631+u),(X-.23,y,2.689+u),(LX,y,2.636+u),(LX-.01,Y+.018,2.634+u)],.0054)
    c.box('elm',(x,Y-.019,1.834),(.157,.035,.164),(0,.043,0))
    for s in [-1,1]:
        pos=x+.037*s
        if s==1:
            c.box('enamel',(pos,Y-.055,1.833),(.056,.042,.097),(0,.052,0))
            c.box('iron',(pos,Y-.082,1.827),(.027,.017,.062))
            c.box('lacquer',(pos,Y-.102,1.84),(.022,.029,.016),(.39,0,0))
            continue
        b.cap('glaze',(pos,Y-.055,1.829),.033,.043,18,(pi/2,0,0))
        b.cap('ink',(pos,Y-.08,1.829),.024,.013,16,(pi/2,0,0))
        c.box('iron',(pos,Y-.09,1.829),(.013,.02,.027),(s*.305,0,.06))
        for dz in [-.065,.065]:
            b.cap('brass',(pos,Y-.038,1.834+dz),.005,.005,8,(pi/2,0,0))
    for xx,zz in [(x,2.317),(X-.194,2.687)]:
        b.cap('iron',(xx,Y-.022,zz),.059,.039,20,(pi/2,0,0))
        b.cap('tin',(xx,Y-.045,zz),.056,.011,20,(pi/2,0,0))
        for s in (-1,1):
            b.cap('brass',(xx+s*.039,Y-.054,zz+.008*s),.006,.008,9,(pi/2,0,0))
    for xx,zz in [(x,2.176),(x,2.507),(X+.341,2.63),(LX+.49,2.66)]:
        c.box('tin',(xx,Y-.024,zz),(.079,.009,.017),(0,.055,0))
    b.finish(smooth=True)
    c.finish(.0018)

def broom():
    rng=random.Random(SEED+44)
    a=Batch('tied broom')
    x=LX+.286; y=B.REAR_Y+.27
    # Hand-bound bundles of rice grass, against the front upright.
    def pt(t):
        return (x+.143*t,y+.256*t,F+.276+1.092*t)
    a.pipe('cane2',[pt(t/6) for t in range(7)],.015,11)
    for t in [.11,.393,.711,.924]:
        a.pipe('cane0',[pt(t-.005),pt(t),pt(t+.005)],[.016,.018,.016],9)
    for i in range(N_BROOM_BUNDLES):
        u=rng.uniform(-1,1); v=rng.uniform(-1,1)
        a.pipe(rng.choice(['cane0','twine','cane1','straw','cane3']),
          [(x+.012*u*(1+10*t*t)-.052*t,y+.016*v*(1+2*t)-.09*t,F+.32*(1-t)+t*rng.uniform(.001,.013)) for t in (0,.19,.29,.55,.84,1)],
          [.004,.004,.004,.003,.002,.001],4)
    # Overhanging wisps escape the bound bundles. Taper and hook them on the floor.
    for j in range(N_BROOM_WISPS):
        u=rng.uniform(-1,1); v=rng.uniform(.1,1.06)
        curve=rng.uniform(-.027,.031)
        color=rng.choice(['cane0','cane1','cane4','twine','straw'])
        ht=.214+rng.uniform(-.014,.027)
        path=[(x+.013*u+(.138*u-.05)*t**1.72+.007*sin(6*t+u*3)*t,
               y-.034-.009*v-.067*t-.048*v*t+curve*sin(2.7*t)*t,
               F+ht*(1-t)+.003+.002*sin(3*u+j)) for t in (0,.28,.53,.76,.914,1)]
        a.pipe(color,path,[.0024,.0022,.0019,.0016,.00133,.00053],4)
    for k in range(4):
        a.pipe('twine' if k%2 else 'cane0',
              [(x-.019+.036*cos(t*pi/10),y-.04+.031*sin(t*pi/10),F+.195+.006*k+.005*cos(t*pi/10)) for t in range(21)],.0032,5)
    for i in range(5):
        t=.134+.034*i
        a.pipe('indigo' if i in (1,2) else 'twine',[(x-.052*t+.023*cos(k*tau/16),y-.09*t+.028*sin(k*tau/16),F+.32*(1-t)) for k in range(17)],.005,6)
    a.pipe('twine',[pt(.978),(pt(1)[0],pt(1)[1]-.019,pt(1)[2]+.041),
             (pt(1)[0]+.027,pt(1)[1]-.028,pt(1)[2]+.059),pt(1)],.003)
    a.finish(smooth=True)
    b=Batch('bent dustpan')
    b.box('tin',(0,0,.008),(.278,.244,.008))
    b.box('jade',(0,.119,.067),(.281,.008,.127))
    for s in (-1,1):
        b.box('iron',(s*.136,.035,.045),(.008,.179,.077),(.067,0,0))
    b.pipe('iron',[(0,.116,.084),(0,.162,.157),(0,.219,.219)],.017)
    b.pipe('elm',[(0,.19,.185),(0,.249,.242)],.021)
    place(b,0,(x-.328,B.REAR_Y+.242,F),(0,0,-.308))
    b.finish(.0015)

def crate():
    # A sliding box beneath the bottom shelf with slipped staves and a rope grip.
    rng=random.Random(SEED+202)
    a=Batch('onion crate')
    b=Batch('crate staples')
    p=(LX+.096,LY-.014,F)
    a.box('elm',(0,0,.016),(.483,.385,.032))
    for s in [-1,1]:
        for w in [-1,1]:
            a.box('plank',(.214*s,.167*w,.117),(.026,.025,.229))
        for j in range(N_CRATE_STAVES):
            z=.064+.064*j
            a.box('elm',(.235*s,0,z),(.014,.36,.051),(0,0,.014))
            m='tongue' if s==-1 and j==1 else 'plank'
            a.box(m,(0,.186*s,z),(.47,.017,.054),(0,rng.uniform(-.022,.022),0))
            for w in [-1,1]:
                b.cap('iron',(.215*w,.196*s,z),.004,.007,7,(pi/2,0,0))
    b.pipe('twine',[(-.082,-.189,.191),(-.079,-.211,.197),(-.033,-.214,.164),
                (.031,-.218,.154),(.073,-.211,.171),(.078,-.189,.19)],.009,7)
    for i in range(4):
        b.pipe('gunny',[(-.224,-.148+.073*i,.208),(-.13,-.148+.073*i,.231),(.011,-.147+.073*i,.249),(.222,-.15+.073*i,.202)],.037,8)
    for g in [a,b]: place(g,0,p,(0,0,.06))
    a.finish(.0014); b.finish(smooth=True)

def scraps():
    rng=random.Random(SEED+76)
    b=Batch('ginger roots and skins')
    for j in range(N_SKINS):
        x,y=rng.choice([(LX+.337,4.62),(.63,4.741),(-.58,5.03),(.27,4.47)])
        x+=rng.uniform(-.092,.077); y+=rng.uniform(-.11,.09)
        k=len(b.v)
        if j%3:
            length=rng.uniform(.031,.067)
            width=rng.uniform(.005,.013)
            curl=rng.uniform(.007,.027)
            for t in range(10):
                u=t/9
                row=b.ring([(length*u,.011*sin(6*u)+d*width*sin(pi*u),
                          .0028+curl*u*u+.0024*sin(8*u)-abs(d)*.0021*sin(pi*u)) for d in [-1,0,1]])
                if t:
                    b.face((prev[0],row[0],row[1],prev[1]),'parcel' if j%2 else 'cork')
                    b.face((prev[1],row[1],row[2],prev[2]),'twine' if j%2 else 'umber')
                prev=row
        else:
            w=rng.uniform(.009,.014)
            b.pipe('cork',[(.053*t,.017*sin(5*t),w+.002*t) for t in [0,.29,.47,.7,.87,1]],
                  [.003,.73*w,w,.867*w,.61*w,.002],7)
            for i in range(5):
                b.pipe('twine' if i%2 else 'cane5',[(.019,.016,w),(.017+i*.004,.026,.006),
                        (.018+i*.005,.033+rng.uniform(-.005,.012),.0016)], [.00128,.0011,.00034],4)
        place(b,k,(x,y,F),(0,0,rng.uniform(-pi,pi)))
    b.finish(smooth=True)


# Back passage, door hardware and wall wear

def passage_dressing():
    # Back hall turns east behind a projecting jamb. A glimpse of warm lime,
    # worn green dados and crockery, stopped by a second wall.
    a=Batch('wet corridor skirting')
    g=Batch('old cupboard cornice')
    y=7.305
    g.box('plank',(X,y,.947),(2.69,.078,.058))
    g.box('elm',(X,y-.008,.195),(2.69,.084,.136))
    for j in range(19):
        x=X+(j-9)*.143
        a.box('frame' if j%4 else 'paint',(x,y-.011,.595),(.141,.025,.708))
        if j%3==0:
            a.box('elm',(x-.067,y-.026,.584),(.012,.008,.67))
    # Step to an adjoining room, with worn ochre trim.
    x=.167; yp=6.598
    a.box('lime',(x+.477,(yp+y)/2,1.605),(.952,y-yp,2.951))
    a.box('paint',(x+.466,yp-.012,.555),(.937,.035,.859))
    g.box('elm',(x-.013,yp,1.396),(.076,.12,2.528))
    g.box('frame',(x-.031,yp-.06,1.376),(.079,.037,2.492))
    g.box('plank',(x+.302,yp-.086,2.539),(.829,.107,.104))
    g.box('elm',(x+.324,yp-.048,.995),(.713,.046,.041))
    # A low, battered tea chest just perceptible through the opening.
    a.box('plank',(-.339,y-.255,.317),(.4,.398,.379),(0,0,-.105))
    for zz in (.172,.466):
        a.box('elm',(-.36,y-.451,zz),(.412,.028,.047),(0,0,-.105))
    for xx in (-.537,-.174):
        a.box('tin',(xx,y-.472+(-.36-xx)*.105,.32),(.026,.015,.372),(0,0,-.105))
    g.finish(.003); a.finish(.002)
    a=Batch('fermentation crocks')
    rng=random.Random(SEED+301)
    for i,(x,y,z,r,h) in enumerate([(-.26,7.012,.506,.116,.279),(-.115,6.726,.127,.161,.342),(-.627,6.539,.127,.222,.49)]):
        k=len(a.v)
        jar(a,r,h,rng,i,True)
        place(a,k,(x,y,z),(0,0,.584*i))
    a.finish(smooth=True)

def tie_back():
    b=Batch('knotted tieback')
    z=H-.104-(H-.104-F-.139)*.615
    for i in range(3):
        b.pipe('twine' if i!=1 else 'cane2',[(.292+.104*cos(t*tau/28),Y-.09+.066*sin(t*tau/28),
               z+.009*i-.021*cos(t*tau/28)+.004*sin(i+t*tau/28)) for t in range(29)],.0067,7)
    for i in range(4):
        b.pipe('twine' if i!=2 else 'cane2',[(.293+.007*i,Y-.159+.017*cos(t*pi/7),z+.009+.022*sin(t*pi/7)) for t in range(15)],.005,6)
    b.cap('brass',(R+.011,Y-.114,z-.018),.019,.056,14,(pi/2,0,0))
    b.cap('iron',(R+.011,Y-.093,z-.018),.026,.008,16,(pi/2,0,0))
    b.finish(smooth=True)
    b=Batch('unravelling ends')
    rng=random.Random(SEED+2)
    for s in (-1,1):
        b.pipe('twine',[(.304+.028*s*sin(t*2.37)+.014*sin(t*7+s)*t,Y-.17-.018*sin(t*3)-.014*t,
                z+.011-(.158+.033*s)*t+.006*sin(t*5)) for t in [i/13 for i in range(14)]],.0047,6)
        x,y,h=b.v[-1]
        for j in range(8):
            b.pipe('cane5' if j%3==0 else 'twine',[(x,y,h+.006),(x+rng.uniform(-.005,.006),y-.001,h-.008),
                   (x+rng.uniform(-.014,.016),y+rng.uniform(-.01,.005),h-rng.uniform(.013,.043))],[.0015,.0011,.00031],4)
    ob=b.finish(smooth=True)
    poses=[]
    for j in range(2):
        shape=[]
        for x,y,h in b.v:
            t=max((z-h)/.20,0.)
            phase=2*t-j*pi/2+(.53 if x>.31 else 0)
            shape.append((x+t*.031*sin(phase),y+.018*t*cos(phase),h+.003*t))
        curve=[(f,(.28+.69*exp(-((f-72)/31)**2))*sin(f*.214+j*pi/2)) for f in range(-4,132,4)]
        poses.append(('tail '+str(j),shape,curve))
    animate(ob,poses)

def wood_loss(b,p,w,h,m,seed):
    # Torn paint in the XZ plane, feathered ends following the timber.
    x,y,z=p
    pts=[]
    for q in range(17):
        a=tau*q/17
        r=.84+.17*sin(3*a+.28*seed)+.16*cos(7*a+seed)
        pts.append((x+.5*w*cos(a)*r,y,z+.5*h*sin(a)*r))
    b.face(b.ring(pts),m)

def doorway_details():
    a=Batch('old door hardware')
    b=Batch('hinge pins and flaked paint')
    rng=random.Random(SEED+755)
    # Remove the door for summer, leave the old hardware screwed to the jamb.
    for i,z in enumerate([F+.368,H-.297]):
        x=L-.013
        a.box('tarnish',(x,Y-.093,z),(.047,.007,.117),(0,.014,0))
        for s in (-1,1):
            b.cap('brass',(x+.021,Y-.106,z+.035*s),.009,.036,12)
            b.cap('iron',(x-.009,Y-.098,z+.042*s),.005,.006,10,(pi/2,0,0))
            b.cap('tin',(x-.004,Y-.099,z+.014*s),.0045,.006,10,(pi/2,0,0))
        b.cap('iron',(x+.021,Y-.106,z),.005,.124,12)
    a.box('tarnish',(R+.006,Y-.097,1.213),(.056,.01,.157),(0,-.021,0))
    a.box('ink',(R-.003,Y-.103,1.212),(.025,.004,.059))
    a.box('brass',(R+.011,Y-.105,1.212),(.004,.004,.054))
    a.box('iron',(R-.003,Y-.103,1.177),(.036,.003,.006))
    for s in (-1,1):
        b.cap('iron',(R+.009,Y-.105,1.213+s*.056),.0058,.008,9,(pi/2,0,0))
    # Stronger loss on the lock side and at foot height.
    for x,s in [(L,-1),(R,1)]:
        for j in range(53):
            z=rng.choice([rng.uniform(.288,2.16),rng.uniform(.282,.535),rng.uniform(.748,1.347)])
            width=rng.uniform(.002,.009)
            length=rng.uniform(.007,.08)
            xx=x+s*rng.choice([.062-width*.5,.002+rng.uniform(-.007,.009)])
            wood_loss(b,(xx,Y-.09032,z),width,length,rng.choice(['tongue','elm','umber']),j)
    for i in range(18):
        x=rng.uniform(L+.011,R-.011)
        z=H+rng.choice([-.006,.032,.07])
        wood_loss(b,(x,Y-.1224,z),rng.uniform(.012,.064),rng.uniform(.002,.006),'tongue' if i%2 else 'umber',i)
    a.finish(.0012)
    b.finish()
    keys_on_nail()
    worn_sill()

def keys_on_nail():
    x,y,z=R+.026,Y-.149,1.667
    a=Batch('peg')
    a.pipe('iron',[(x,Y-.06,z-.015),(x,y-.011,z),(x,y-.021,z+.023)],.0056,8)
    a.cap('brass',(x,y-.022,z+.023),.009,.007)
    a.finish(smooth=True)
    b=Batch('key ring')
    b.pipe('iron',[(.031*cos(t*pi/11),0,.031*sin(t*pi/11)-.029) for t in range(23)],.00245,6)
    for i,(ang,dy) in enumerate([(-.39,.006),(.164,-.008),(-.04,.002)]):
        m=['brass','chrome','tarnish'][i]
        k=len(b.v)
        b.pipe(m,[(.014*cos(t*pi/8),0,.014*sin(t*pi/8)-.012) for t in range(17)],.0039,6)
        b.pipe(m,[(0,0,-.026),(0,0,-.089+.007*i)],.0042,8)
        for j in range(3):
            b.pipe(m,[(0,0,-.085+.007*i+.006*j),(.011+.002*cos(i+j),0,-.085+.007*i+.006*j)],.0031,5)
        place(b,k,(.009*(1-i),dy,-.056+.006*(i%2)),(.081*i,ang,.11*i))
    # An old lacquer token still tied to the back-door keys.
    b.pipe('twine',[(-.017,0,-.052),(-.015,-.016,-.067),(-.028,-.024,-.104),
        (-.039,-.02,-.125),(-.036,-.011,-.084),(-.017,0,-.052)],.0023,4)
    b.cap('lacquer',(-.044,-.023,-.141),.024,.007,18,(pi/2,.07,.203))
    b.cap('brass',(-.039,-.029,-.124),.004,.006,7,(pi/2,0,.203))
    b.cap('tarnish',(-.043,-.027,-.146),.011,.003,10,(pi/2,.026,.204))
    ob=b.finish(smooth=True)
    ob.location=(x,y,z)
    for f,amount in [(1,.04),(26,-.027),(46,.06),(57,-.119),(69,.074),(83,-.072),(98,.084),(110,-.044),(121,.018)]:
        ob.rotation_euler=(amount*.59,amount*1.23,.21+amount*1.86)
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name=P+'keys rotate'

def worn_sill():
    b=Batch('scoured threshold')
    rng=random.Random(SEED+511)
    # Two worn paths where feet cross the threshold.
    for j in range(N_SILL_SCUFFS):
        x=rng.gauss(-.238 if j%2 else .063,.067)
        y=Y+rng.uniform(-.069,.086)
        w=rng.uniform(.003,.058)
        t=rng.uniform(.00044,.0036)
        b.face(b.ring([(x+u*w,y+v*t,F+.05772+j*.000003) for u,v in
                [(-1,0),(-.31,-.59),(.28,-1),(.537,-.56),(1,0),(.78,.57),(.26,.92),(-.48,.74)]]),
                rng.choice(['elm','tongue','umber']))
    for x in [L+.07,R-.08]:
        for y in [Y-.047,Y+.093]:
            b.cap('iron',(x,y,F+.0575),.009,.0026,10)
    # Rusty angle has been broken near the middle.
    for x,w in [(L+.165,.261),(R-.212,.369)]:
        b.box('tarnish',(x,Y-.083,F+.052),(w,.006,.012))
    for j in range(N_THRESHOLD_GRIT):
        s=rng.choice([-1,1])
        xx=X+s*(.452+rng.uniform(-.028,.072))
        y=Y-rng.uniform(.16,.27)
        b.turn(rng.choice(['damp','slime','cement','umber']),(xx,y,F),[(0,.0002),(.005,.001),(.004,.004),(0,.0044)],5)
    b.finish()

def hall_cord():
    # A short coil of dark packing cord thrown over a peg catches the warm edge.
    a=Batch('packing cord')
    x=-.249; y=7.211; z=1.798
    a.pipe('elm',[(x,7.353,z-.018),(x,y-.014,z),(x,y-.024,z+.027)],.014,9)
    for i in range(7):
        a.pipe('cane1' if i%3 else 'twine',
            [(x+(.064+.006*cos(2.23*i))*cos(t*pi/14)+.029*sin(t*pi/7),y+.01*i+.011*sin(t*pi/7+i),
               z-.133+(.148+.0029*i)*sin(t*pi/14)) for t in range(29)],.005,6)
    for i in range(3):
        a.pipe('twine',[(x-.041+.041*cos(t*pi/10),y+.031+.051*sin(t*pi/10),
                z-.064-.009*i+.012*sin(t*pi/10)) for t in range(21)],.005,6)
    a.pipe('cane4',[(x-.074,y-.021,z-.081),(x-.046,y-.027,z-.138),(x-.052,y-.031,z-.282),
                 (x-.038,y-.038,z-.408),(x-.076,y-.036,z-.524)],.0043,7)
    a.finish(smooth=True)

def surface_history():
    # Chipped glaze near corners and rusty fixings.
    rng=random.Random(SEED+841)
    b=Batch('tile spalls')
    z0=SINK_Z-.039
    y=Y-.03485
    for i in range(N_SPALLS):
        x=WX+rng.choice([-3.5,-2.5,-1.5,-.5,.5,1.5,2.5])*TILE_SIZE
        z=z0+rng.choice([1,1,2,2,2,3,4])*TILE_SIZE
        w=rng.uniform(.011,.032)
        h=rng.uniform(.014,.036)
        for j in range(2):
            wood_loss(b,(x+w*.39,y-j*.0003,z+h*.146),w*(1.45-.586*j),
                      h*(1.2-.447*j),'scale' if j==0 else 'cork',i+j)
    for xx,z in [(WX-.464,CLOTH_RAIL-.04),(WX-.077,1.836),(WX-.077,2.317),
                 (L-.061,H+.099),(R+.074,H+.111),(LX-.12,2.599)]:
        for i in range(11):
            x=xx+rng.uniform(-.079,.072)
            zz=z+rng.uniform(-.062,.062)
            w=rng.uniform(.004,.021)
            wood_loss(b,(x,Y-.001-i*.000037,zz),w,w*rng.uniform(.65,1.83),'lime chip' if i%4 else 'old stain',i)
    for j in range(4):
        x,y,z=rng.choice([(WX-.186,Y-.002,1.928),(WX+.181,Y-.002,2.189),
                    (R+.193,Y-.002,2.412),(LX+.231,Y-.002,2.505)])
        b.cap('old stain',(x+.017*j,y,z+.013*j),.008,.003,8,(pi/2,0,0))
        b.cap('umber',(x+.017*j,y-.002,z+.013*j),.0034,.003,8,(pi/2,0,0))
    b.finish()
    b=Batch('cracks over lintel')
    for xx,zz,dx,dz in [(R+.064,H+.114,.183,.284),(L-.03,H+.11,-.246,.243),(-1.66,2.641,.241,-.297)]:
        path=[(xx+dx*t/24+rng.uniform(-.008,.008),Y-.001,zz+dz*t/24+rng.uniform(-.007,.007)) for t in range(25)]
        b.pipe('old stain',path,[.0021-.0017*t/24 for t in range(25)],4)
        x0,y0,z0=path[11]
        b.pipe('old stain',[(x0,y0,z0),(x0-.027,y0,z0+.014),(x0-.043,y0,z0+.009),
           (x0-.078,y0,z0+.025),(x0-.091,y0,z0+.024)], [.00123,.0011,.00085,.00067,.00043],4)
    b.finish(smooth=True)

def sink_moisture():
    b=Batch('condensation')
    rng=random.Random(SEED+191)
    # Small adhering beads on the south face of the metal.
    for i in range(N_BEADS):
        x=WX+rng.uniform(-.487,.417)
        z=SINK_Z-rng.uniform(.039,.18)
        patch=WX-WW/2+.224
        if abs(x-patch)<.087 and abs(z-SINK_Z+.104)<.048:
            y=EDGE-.0045
        else: y=EDGE
        r=rng.uniform(.00086,.0035)
        h=r*rng.uniform(1,1.73)
        b.turn('film',(x,y,z),[(0,-h),(.79*r,-.61*h),(r,0),(.71*r,.55*h),(0,h)],5)
    for i in range(5):
        x=WX-.436+i*.107+rng.uniform(-.05,.04)
        r=rng.uniform(.0018,.0033)
        b.turn('film',(x,EDGE+.001,SINK_Z-.026),[(0,-.003),(r,-.002),(r,.003),(0,.006)],8)
    for j in range(9):
        yy=EDGE+.04+j*.055
        xx=WX+.248+rng.uniform(.025,.061)
        b.cap('film',(xx,yy,SINK_Z-.014),.017,.0008,10)
    b.finish(smooth=True)

def plaster_age():
    M['old stain']=S._mat(P+'old stain','#756247',.79,0,21,.00065,wear='#65513D',var=.36)
    M['lime chip']=S._mat(P+'lime chip','#A59576',.84,0,39,.00079,wear='#897962',var=.29)
    # Hairline tide marks under the sink stay confined to the skirting.
    b=Batch('low water mark')
    rng=random.Random(SEED+997)
    for xx,w in [(WX,WW), (LX,LW)]:
        for i in range(71):
            x=xx-w/2+w*i/70
            z=F+.228+.031*sin(i*.143)+.028*sin(i*.53)+rng.uniform(-.018,.017)
            row=b.ring([(x,Y-.001,F),(x,Y-.001,z-.021),(x,Y-.001,z)])
            if i:
                b.face((prev[0],row[0],row[1],prev[1]),'damp')
                b.face((prev[1],row[1],row[2],prev[2]),'slime')
            prev=row
    b.finish()

def laundry_corner():
    g=Batch('scrub board')
    a=Batch('scoured ridges')
    # Prop against the wainscot at a slant, cut a finger hole in the handle.
    for side in (-1,1):
        g.box('elm' if side==1 else 'tongue',(.074*side,0,.351),(.019,.036,.702))
        g.box('tongue',(side*.047,0,.645),(.036,.022,.051))
    for h,w in ((.687,.03),(.593,.054),(.109,.056)):
        g.box('tongue',(0,0,h),(.137,.032,w))
        for side in [-1,1]:
            a.cap('iron',(side*.07,-.018,h),.0046,.005,6,(pi/2,0,0))
    g.box('plank',(0,.003,.347),(.138,.024,.453))
    for i in range(21):
        z=.138+i*.021
        a.pipe(('cane1','tongue','cane5','cane2')[i%4],[(-.066,-.01,z),(0,-.008,z+.002*sin(i)),(.067,-.01,z)],.009,6)
    a.box('iron',(0,-.019,.132),(.161,.003,.017))
    for b in [a,g]: place(b,0,(-.033,7.005,F+.129*.05),( -.368,.047,-.113))
    g.finish(.0032)
    a.finish()
    # Tide line behind the board. Dark damp patches wick into the ends of the slats.
    a=Batch('damp panel ends')
    rng=random.Random(SEED+933)
    for i in range(23):
        x=-.518+.029*i
        z=.32+.038*sin(i*.24)+rng.uniform(-.022,.037)
        row=a.ring([(x,7.278,h) for h in (.237,z,z+.017+rng.random()*.037)])
        if i:
            for j,m in enumerate(('damp','slime')):
                a.face((prev[j],row[j],row[j+1],prev[j+1]),m)
        prev=row
    a.finish()
    # A pair of rubber house shoes just beyond the threshold.
    b=Batch('rubber slippers')
    for i,(x,y,rot) in enumerate([(-.119,5.948,-.49),(.068,5.847,.358)]):
        k=len(b.v)
        def point(t):
            return (.049*cos(t)*(1+.187*sin(t)-.144*cos(2.44*sin(t)))+(.005 if i else -.005)*cos(2*t),
                    .123*sin(t))
        for j,(r,h,m) in enumerate([(.96,0,'ink'),(1,.006,'ink'),(1,.014,'cane3'),(.968,.021,'umber'),(.89,.023,'damp')]):
            row=b.ring([(r*u,r*v,h+.008*(v/.124)**6) for u,v in [point(q*tau/26) for q in range(26)]])
            if j: b.bridge(prev,row,m)
            else: b.face(row[::-1],m)
            prev=row
        b.face(row,'cane0')
        for j,(v,rad) in enumerate([(.006,.049),(.012,.052),(.023,.05),(.056,.046),(.074,.045),(.084,.044)]):
            row=b.ring([(rad*cos(t)+i*.011*sin(t),v+.008*sin(t),.016+(.052+.012*cos(j*.48)-i*.008)*sin(t)) for t in [q*pi/16 for q in range(17)]])
            if j: b.bridge(row,prev,['jade','denim','slip','jade','indigo','linen'][j],False)
            if j in (0,5):
                b.pipe('hemp',[b.v[q] for q in row],.003,4)
            prev=row
        place(b,k,(x,y,F+.0058),(0,0,rot))
    b.finish(smooth=True)


def return_stores():
    """A glimpse of the dried peel and cooking wine kept in the back."""
    a=Batch('peel rail and pantry ledge')
    b=Batch('ledge brackets and pegs')
    # Flat triangular brackets, leaning shelf. Keep a strip of lime behind it.
    z=1.064
    a.box('plank',(-.242,7.192,z-.016),(.678,.229,.031),(0,-.007,0))
    a.box('tongue',(-.237,7.08,z-.017),(.674,.009,.02),(0,-.007,0))
    for x in [-.489,.033]:
        b.box('iron',(x,7.28,z-.107),(.025,.024,.177))
        b.pipe('iron',[(x,7.28,z-.18),(x,7.105,z-.037),(x,7.273,z-.037)],.009,5)
        b.cap('tin',(x,7.261,z-.102),.008,.02,7,(pi/2,0,0))
    # A bamboo rail slung from the rafters, its bindings darkened with age.
    b.pipe('cane2',[(-.71,6.873,1.926),(-.381,6.873,1.914),(-.023,6.873,1.911),(.107,6.873,1.909)],.016,9)
    for x,h in [(-.63,1.922),(.055,1.909)]:
        for sign in [-1,1]:
            b.pipe('hemp',[(x,6.873,h-.022),(x,6.873+.021*sign,h),(x+.027,6.873+.014*sign,h+.164),(x+.024,6.85,2.97)],.004,5)
        for i in range(3):
            b.pipe('twine',[(x-.014+.009*i,6.873+.021*cos(j*pi/5),h+.021*sin(j*pi/5)) for j in range(11)],.005,4)
    a.finish(.002)
    b.finish(smooth=True)
    a=Batch('wine and vinegar')
    for i,(x,y,r,h,m,l) in enumerate([
            (-.49,7.19,.072,.258,'oxblood','parcel'),(-.34,7.19,.068,.192,'celadon','stamp'),
            (-.207,7.18,.048,.302,'oyster','label'),(-.111,7.207,.04,.218,'soya','stamp'),
            (.022,7.165,.061,.14,'slip','indigo')]):
        k=len(a.v)
        if i in [2,3]:
            a.turn(m,Z,[(0,0),(.91*r,0),(r,.012),(r,h*.593),(.95*r,h*.64),(.42*r,h*.732),(.36*r,h-.044),
                (.424*r,h-.04,'stamp'),(.47*r,h-.01,'parcel'),(.402*r,h),(0,h)],14)
            a.cap('cork',(0,0,h-.001),r*.351,.029,8)
            a.cap('twine',(0,0,h-.036),.5*r,.006,10)
        else:
            a.turn(m,Z,[(0,0),(.79*r,0),(r,h*.23),(r,h*.64),(.89*r,h*.79),(.6*r,h*.88),
                        (.62*r,h*.91,'umber'),(.76*r,h*.915,'umber'),(.71*r,h*.985),(0,h)],16)
            a.cap('elm',(0,0,h),r*.29,.027,9)
        paper_band(a,r+.001,h*.407,h*.309,1.58,l,.008*sin(i))
        for side in [-1,1]:
            paper_band(a,r+.00171,h*.407+side*h*.117,.004,1.28,'stamp' if i%2==0 else 'parcel',.007*sin(i))
            for j in range(3):
                paper_band(a,r+.00183,h*.407+.006*(j-1),.003,.18+.06*sin(3*i+j),'umber',.008*sin(i),side*.441,3)
        diamond(a,r+.002,h*.406,h*.176,.33,'stamp' if i%2==0 else 'ink',-.006)
        place(a,k,(x,y,z+.007*x-.0007),(0,0,[-.34,.72,-.5,.22,-.138][i]))
    a.finish(smooth=True)
    # Split in threes and strung up to dry. Curved skins, pale pith inside.
    rng=random.Random(SEED+620)
    for bank,x in enumerate([-.425,-.142]):
        b=Batch('dry tangerine peel '+str(bank))
        n=10 if bank else 8
        b.pipe('twine',[(0,.017,.001),(0,.01,.019),(0,-.018,.014),(0,-.019,-.034),
                    (.01,-.006,-.122),(-.009,0,-.292),(.013,0,-.369-.018*n)],.0039,5)
        for i in range(n):
            z=-.132-i*.038+rng.uniform(-.012,.007)
            ang=rng.random()*tau
            for wing in range(3):
                a=ang+wing*tau/3+rng.uniform(-.3,.3)
                size=rng.uniform(.036,.075)
                droop=rng.uniform(.29,1.3)
                colour=rng.choice(['rind','stamp','lacquer','oxblood','rind'])
                for j in range(5):
                    t=j/4
                    w=.002+.016*sin(pi*t)**.48
                    pts=[]
                    for s in (-1,0,1):
                        r=size*(t+.12*sin(4*t))+.004*cos(7*t+s+i)
                        pts.append((.009*sin(i)+r*cos(a)+s*w*sin(a),r*sin(a)-s*w*cos(a),
                            z+size*(.33*sin(3.3*t)-droop*t*t)+s*s*.009*t+.004*cos(i+s+7*t)))
                    row=b.ring(pts)
                    if j: b.bridge(row,prev,colour if j>1 else 'parcel',False)
                    prev=row
        ob=b.finish()
        ob.location=(x,6.873,1.913 if bank else 1.916)
        for f in range(-5,131,4):
            strength=.168+.72*exp(-((f-68)/18)**2)+.61*exp(-((f-106)/12)**2)
            ph=f*.185+bank*1.03
            ob.rotation_euler=(.043*strength*sin(ph+.74),.114*strength*sin(ph),.285*strength*cos(.68*ph))
            ob.keyframe_insert(data_path='rotation_euler',frame=f)
        ob.animation_data.action.name=ob.name+' swing'


def chips_and_fixings():
    # Exposed wood where hands rub the jamb, old brackets on the rail and
    # rust around the fixing points, with oil staining near the switch.
    rng=random.Random(SEED+717)
    a=Batch('patched casing corners')
    b=Batch('paint flakes on casing')
    for side,xx in [(-1,L),(1,R)]:
        x=xx+.014*side
        a.box('iron',(x,Y-.124,H+.029),(.049,.006,.079),(0,.019,0))
        a.box('iron',(x-.057*side,Y-.124,H+.057),(.079,.006,.022),(0,.005,0))
        for dx,dz in [(-.077,.057),(-.032,.057),(.007,.015)]:
            px=x+side*dx
            b.cap('tarnish',(px,Y-.128,H+dz),.008,.006,7,(pi/2,0,0))
            b.box('ink',(px,Y-.131,H+dz),(.009,.002,.002),(0,rng.uniform(-1,1),0))
        for i in range(4):
            xc=x-side*(.119+i*.04)
            wood_loss(b,(xc,Y-.12266,H+.018),rng.uniform(.024,.085),rng.uniform(.004,.012),'elm' if i%2 else 'umber',i)
        for n,(z,l) in enumerate([(.311,.144),(.982,.133),(1.214,.153),(1.67,.107)]):
            x0=xx+side*rng.uniform(-.011,.018)
            for j in range(17):
                w=rng.uniform(.002,.011)
                hh=rng.uniform(.005,l*.38)
                wood_loss(b,(x0+rng.gauss(0,.006),Y-.0902-.00001*j,z+rng.gauss(0,l*.28)),w,hh,
                        rng.choice(['elm','tongue','umber','elm']),n+j)
    a.finish(.001)
    b.finish()
    b=Batch('switch wear and cable clips')
    x=WX-.077
    for px in [x-.026,x+.026]:
        b.cap('iron',(px,Y-.029,2.176-.05*(px-x)),.0054,.006,7,(pi/2,0,0))
    for z in (1.771,1.898):
        b.cap('brass',(x+.052,Y-.039,z),.005,.006,8,(pi/2,0,0))
    for i in range(47):
        a=rng.random()*tau
        w=rng.uniform(.003,.024)
        d=rng.uniform(.09,.137)
        wood_loss(b,(x+d*cos(a),Y-.00055-i*.000013,1.834+d*sin(a)),w,w*rng.uniform(.44,1.4),
                rng.choice(['lime chip','old stain','lime chip']),i+47)
    for i in range(13):
        xx=x+rng.uniform(-.072,.073)
        wood_loss(b,(xx,Y-.0367-.00002*i,rng.choice([1.764,1.906])-.042*(xx-x)),rng.uniform(.007,.022),
                 rng.uniform(.004,.013),rng.choice(['tongue','umber']),i+9)
    b.finish()

def spilled_spices():
    # Roots and loose dried pods just in front of the toppled jar.
    rng=random.Random(SEED+477)
    b=Batch('ginger and loose anise')
    for x,y,angle in [(-1.236,4.769,.23),(-1.335,4.788,-.355)]:
        k=len(b.v)
        b.pipe('cane5',[(-.038,0,.014),(-.019,.003,.019),(.001,0,.017),(.017,.004,.014),(.031,.013,.009)],
                [.009,.019,.017,.014,.007],8)
        for i in range(3):
            xx=.017*i-.026
            dy=(-1)**i
            b.pipe('cane2' if i%2 else 'cane5',[(xx,0,.018),(xx+.009,.015*dy,.026),(xx+.016,.022*dy,.043-.012*i)],
                  [.012,.013,.006],7)
            b.pipe('cane1',[(xx+.012,.019*dy,.034-.01*i),(xx+.012,.0195*dy,.036-.01*i)],.009,7)
        place(b,k,(x,y,F+SHELF_LEVELS[1]),(0,0,angle))
    for i in range(7):
        x=rng.uniform(-1.454,-1.188); y=rng.uniform(4.749,4.76)
        for j in range(7):
            t=j*tau/7+i
            h=F+SHELF_LEVELS[1]+.003
            b.pipe('umber' if j%3 else 'cane3',[(x,y,h),(x+.008*cos(t),y+.008*sin(t),h+.001),
                   (x+.013*cos(t),y+.013*sin(t),h+.006)],[.0018,.0035,.00076],4)
    b.finish(smooth=True)


def build():
    """Build only REAR. All lamp and material adjustments are local."""
    global COL
    COL=bpy.data.collections.new('REAR')
    bpy.context.scene.collection.children.link(COL)
    palette()
    water_materials()
    masonry()
    plaster_age()
    surface_history()
    passage_light()
    passage_dressing()
    hall_cord()
    return_stores()
    laundry_corner()
    doorway_details()
    reeds()
    larder()
    garlic_string()
    cupboard_wear()
    pantry_details()
    spilled_spices()
    shelf_liner()
    sink()
    sink_details()
    sink_tools()
    sink_moisture()
    tap_bead()
    runoff()
    pail_spill()
    textiles()
    electrical()
    chips_and_fixings()
    broom()
    crate()
    scraps()
    kicked_rag()
    tie_back()
