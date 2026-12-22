"""The two day-boat lots. Local drawing units are mm from the front left
corner of the relevant survey rectangle. Zero height is base.ICE_Z.
Every creature is built in its own local frame, then batched by specimen.

Round-two entry points
    dredge(), bycatch(), stranded() and moulds() build the mixed spill.
    landed() and soften_ice() break up wet highlights across the two lots.
    CARD_LAYOUT holds species, prices, skewer positions and lean angles.
    PRAWN_LAYOUT and the other *_LAYOUT lists place individual animals.
    height() sets the slush profile. The first survey() seats ice, the
    second seats the weed, tie labels and water beads against the food.
    skin_atlas() makes the plaice texture in memory and packs it.
    gust(), waft(), runoff(), bubble() and dew() author all motion.
"""
import bpy, bmesh, base, craft
from mathutils import Matrix, Vector, Euler
from math import sin,cos,tau,pi,sqrt,exp,radians
from random import Random

SEED=761118
MUSSELS,SCALLOPS,OYSTERS,PRAWNS,CRABS,PLAICE=42,12,8,9,1,4
CHIPS,SPLINTERS,GRANULES=543,1718,3500
EDGE_FROST,SPALLS=720,474
N_MOULDS,DEW_SHELL,DEW_FLAT=16,88,52
RAIL_DROPS=(51,29)
SHELL_CRUMBS,DROPS,GRASS,CURLS,FLECKS,SALT,GRIT=83,142,23,19,44,35,14
WRACK,LABELS,TICKETS,PICKS=13,12,3,4
SHELL,FLAT=base.SHELL_RECT,base.FLAT_RECT
PRE='GOODS_'
V=Vector
def rng(k):
    global R,U,C
    R=Random(SEED+k)
    U=R.uniform
    C=R.choice

def frame(p=(0,0,0),yaw=0,pitch=0,roll=0,size=1):
    m=Euler(tuple(map(radians,(pitch,roll,yaw))),'XYZ').to_matrix().to_4x4()
    m=m@Matrix.Scale(size,4)
    m.translation=p
    return m

def placed(rect,p):
    return (rect[0]+p[0]*.001,rect[2]+p[1]*.001,base.ICE_Z+p[2]*.001)

def obj(name,me):
    ob=bpy.data.objects.new(PRE+name,me)
    COL.objects.link(ob)
    return ob

class Lot:
    def __init__(self,name,t=None):
        self.name=name
        self.t=t if t is not None else Matrix.Identity(4)
        self.v=[]; self.f=[]; self.ids=[]; self.mats={}; self.s=[]
    def vert(self,p):
        self.v.append(self.t@V(p))
        return len(self.v)-1
    def face(self,inds,m,sm=True):
        self.f.append(inds)
        self.ids.append(self.mats.setdefault(m,len(self.mats)))
        self.s.append(sm)
    def skin(self,rows,m,close=True,caps=False,sm=True,flip=False):
        vs=[[self.vert(p) for p in row] for row in rows]
        for k,(a,b) in enumerate(zip(vs,vs[1:])):
            for i in range(len(a)-int(not close)):
                j=(i+1)%len(a)
                face=(a[i],a[j],b[j],b[i])
                self.face(face[::-1] if flip else face,m(k,i) if callable(m) else m,sm)
        if caps:
            for a,k,reverse in ((vs[0],0,True),(vs[-1],len(rows)-2,False)):
                self.face(a[::-1] if reverse!=flip else a,m(k,0) if callable(m) else m,False)
    def finish(self,rect=SHELL,origin=(0,0,0),bevel=0):
        me=bpy.data.meshes.new(PRE+self.name)
        me.from_pydata([tuple(p*.001) for p in self.v],[],self.f)
        for k in self.mats: me.materials.append(MAT[k])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        o=obj(self.name,me)
        o.location=placed(rect,origin)
        if bevel: craft.bevel(o,width=bevel*.001)
        return o
    def box(self,p,d,m):
        x,y,z=p; a,b,c=[s/2 for s in d]
        self.skin([[(x-a,y-b,h),(x+a,y-b,h),(x+a,y+b,h),(x-a,y+b,h)] for h in [z-c,z+c]],m,True,True,False)
    def orb(self,p,d,m,n=10,h=6,ang=0):
        x,y,z=p; a,b,c=d; ang=radians(ang)
        rows=[]
        for j in range(h+1):
            v=pi*(j/h-.5)*.975
            row=[]
            for i in range(n):
                u=tau*i/n
                dx=a*cos(u)*cos(v); dy=b*sin(u)*cos(v)
                row.append((x+dx*cos(ang)-dy*sin(ang),y+dy*cos(ang)+dx*sin(ang),z+c*sin(v)))
            rows.append(row)
        self.skin(rows,m,True,True)
    def tube(self,pts,r,m,n=6,flat=1,cap=True):
        pts=list(map(V,pts)); rows=[]; side=None
        for j,p in enumerate(pts):
            t=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            if side is None: side=V((0,0,1) if abs(t.z)<.91 else (1,0,0)).cross(t).normalized()
            up=t.cross(side).normalized(); side=up.cross(t).normalized()
            s=r[j] if isinstance(r,(list,tuple)) else r
            rows.append([p+s*(side*cos(i*tau/n)+up*(flat*sin(i*tau/n))) for i in range(n)])
        self.skin(rows,m,True,cap)

def finish_anim(ob,label):
    if ob.animation_data: ob.animation_data.action.name=PRE+label

def surf(k,a,b=None,scale=52,rough=.32,coat=.3,bump=.12,metal=0,trans=0,sss=0):
    m=MAT[k]=bpy.data.materials.new(PRE+k)
    m.diffuse_color=(*a,1)
    bs=craft.principled(m); I=bs.inputs; nt=m.node_tree; new=nt.nodes.new; link=nt.links.new
    I['Metallic'].default_value=metal
    I['Coat Weight'].default_value=coat
    I['Coat Roughness'].default_value=.125
    I['Transmission Weight'].default_value=trans
    I['Subsurface Weight'].default_value=sss
    I['Subsurface Scale'].default_value=.0016
    if trans: I['IOR'].default_value=1.333
    I['Base Color'].default_value=(*a,1)
    I['Roughness'].default_value=rough
    pos=new('ShaderNodeNewGeometry').outputs['Position']
    if k in ('haddockBlue','pine','washed'):
        v=new('ShaderNodeVectorMath'); v.operation='MULTIPLY'
        link(pos,v.inputs[0]); v.inputs[1].default_value=(.29,3,5); pos=v.outputs[0]
    if b:
        field=craft._noise(nt,scale,3.5,coords=pos).outputs[0]
        ramp=new('ShaderNodeValToRGB'); link(field,ramp.inputs[0])
        for e,c,t in zip(ramp.color_ramp.elements,[a,b],[.32,.665]):
            e.position=t; e.color=(*c,1)
        if k in ('haddockBlue','washed'):
            e=ramp.color_ramp.elements.new(.4); e.color=(.25,.151,.078,1)
            e=ramp.color_ramp.elements.new(.43); e.color=(*[x*.42 for x in b],1)
        link(ramp.outputs[0],I['Base Color'])
        rr=craft._math(nt,'ADD',rough-.26,craft._math(nt,'MULTIPLY',field,.52))
        link(rr,I['Roughness'])
    if bump:
        grain=craft._noise(nt,340,2.5,coords=pos).outputs[0]
        bm=new('ShaderNodeBump'); bm.inputs['Strength'].default_value=bump; bm.inputs['Distance'].default_value=.00055
        link(grain,bm.inputs['Height']); link(bm.outputs[0],I['Normal']); link(bm.outputs[0],I['Coat Normal'])
    return m

def palette():
    surf('haddockBlue',(.043,.028,.018),(.06,.215,.32),16,.49,.09,.39)
    surf('washed',(.056,.031,.022),(.54,.49,.35),13,.52,.15,.41)
    surf('pine',(.042,.022,.012),(.35,.178,.065),17,.52,.15,.5)
    surf('tin',(.046,.048,.04),(.42,.41,.37),82,.32,.1,.38,.79)
    surf('oxide',(.036,.02,.014),(.28,.061,.02),73,.55,.05,.51,.29)
    for k in ('haddockBlue','washed'): rubbed_wood(k)
    surf('stencil',(.016,.022,.026),(.086,.081,.073),116,.56,.03,.38)
    surf('saltprint',(.142,.129,.088),(.663,.566,.369),117,.58,.08,.38)
    surf('lining',(.287,.257,.178),(.759,.712,.643),28,.595,.09,.36,sss=.087)
    surf('ink',(.008,.009,.015),(.037,.032,.028),152,.61,.018,.17)
    surf('wax',(.22,.135,.072),(.75,.68,.51),16,.45,.2,.21,sss=.2)
    surf('paper',(.415,.341,.21),(.82,.76,.59),26,.67,.04,.36)
    surf('slush',(.297,.43,.485),(.829,.855,.87),85,.268,.38,.54,trans=.072,sss=.185)
    surf('salt',(.41,.51,.48),(.82,.82,.775),118,.42,.19,.47)
    surf('ice',(.411,.634,.741),(.81,.85,.86),97,.155,.33,.21,trans=.46)
    surf('rime',(.436,.617,.686),(.84,.87,.87),122,.235,.46,.34,trans=.181,sss=.18)
    surf('glass',(.64,.83,.93),(.9,.95,.95),137,.116,.4,.13,trans=.69)
    surf('cornea',(.95,.98,.97),None,rough=.052,coat=.22,bump=.017,trans=.997)
    surf('water',(.55,.71,.72),None,rough=.071,coat=.51,bump=.032,trans=.9)
    surf('weed',(.017,.022,.006),(.134,.139,.024),34,.244,.66,.19)
    surf('honey',(.089,.048,.012),(.409,.274,.066),68,.31,.36,.16)
    surf('hemp',(.197,.107,.039),(.634,.493,.25),82,.54,.09,.42)
    surf('joint',(.21,.073,.026),(.8,.568,.363),76,.305,.56,.17,sss=.22)
    surf('shell',(.134,.021,.015),(.613,.156,.049),69,.281,.47,.39,sss=.094)
    surf('coral',(.332,.047,.016),(.827,.305,.144),59,.23,.49,.28,sss=.19)
    surf('blush',(.31,.041,.018),(.813,.356,.173),58,.24,.57,.18,sss=.17)
    surf('umber',(.058,.014,.011),(.303,.079,.027),53,.303,.38,.56)
    surf('horn',(.008,.005,.007),(.079,.024,.011),130,.215,.65,.16)
    surf('jet',(.005,.006,.009),None,rough=.113,coat=.72,bump=.017)
    surf('iris',(.126,.053,.018),(.744,.451,.092),167,.211,.52,.15,.28)
    surf('red',(.164,.012,.009),(.56,.037,.016),40,.43,.17)
    surf('blue',(.009,.039,.102),(.035,.216,.404),80,.36,.31)
    surf('pearl',(.297,.365,.455),(.819,.766,.668),41,.219,.62,.24,.232)
    surf('cast',(.054,.051,.032),(.396,.385,.311),86,.44,.31,.62)
    surf('mantle',(.194,.177,.105),(.691,.579,.412),76,.195,.51,.32,sss=.31)
    surf('brine',(.083,.057,.042),(.235,.236,.147),118,.228,.56,.32,sss=.2)
    surf('byssus',(.018,.022,.017),(.267,.117,.041),81,.39,.27,.33)
    surf('navy',(.012,.019,.041),(.091,.156,.249),39,.212,.34,.26,.25)
    surf('russet',(.124,.025,.041),(.415,.174,.112),44,.38,.27,.35)
    surf('rose',(.254,.073,.071),(.782,.43,.296),44,.38,.24,.46)
    surf('chalk',(.273,.214,.166),(.796,.72,.567),94,.46,.26,.52)
    surf('plum',(.117,.031,.035),(.531,.199,.117),41,.29,.37,.33)
    surf('crumb',(.04,.023,.016),(.784,.518,.265),183,.314,.28,.59)
    surf('saffron',(.32,.062,.011),(.876,.401,.069),71,.221,.53,.31,sss=.2)
    surf('mussel',(.005,.008,.014),(.047,.076,.118),34,.217,.67,.19,.16)
    surf('indigo',(.009,.014,.024),(.123,.134,.203),46,.25,.46,.18,.25)
    for k,h in (('pearl',411),('navy',272),('mussel',310),('indigo',375)):
        bs=craft.principled(MAT[k])
        if 'Thin Film Thickness' in bs.inputs:
            bs.inputs['Thin Film Thickness'].default_value=h
            bs.inputs['Thin Film IOR'].default_value=1.4
    surf('meat',(.135,.092,.031),(.682,.5,.295),49,.2,.61,.26,sss=.32)
    surf('plaice',(.035,.025,.013),(.249,.188,.097),35,.28,.56,.32,.08)
    surf('sole',(.054,.051,.02),(.276,.257,.131),51,.28,.55,.32,.12)
    surf('fin',(.043,.038,.021),(.325,.234,.142),87,.32,.5,.25,trans=.18)
    surf('rust',(.205,.022,.009),(.668,.154,.036),141,.261,.5,.26)
    speckle('coral',(.715,.427,.201),.613,247)
    speckle('umber',(.036,.011,.009),.601,209)
    speckle('shell',(.526,.291,.142),.623,239)
    speckle('blush',(.257,.023,.012),.621,261)
    speckle('joint',(.17,.057,.031),.616,151)
    surf('belly',(.296,.221,.155),(.689,.614,.508),56,.28,.43,.17,sss=.16)

def width(rect): return round((rect[1]-rect[0])*1000)
def deck(): return (base.TOP_Z-base.ICE_Z)*1000

def rim(x,w):
    return -48+1.6*sin(x*.026)+1.1*sin(.128*x)-13*exp(-((x-w*.281)/17)**2)-3*exp(-((x-w*.89)/24)**2)
def tray(rect):
    w=width(rect); z=deck()
    m='washed' if rect==SHELL else 'haddockBlue'
    g=Lot('Herring box '+m)
    g.box((w/2,292,z+5),(w-18,558,11), 'pine')
    for x in [13,w-13]:
        g.box((x,292,(z-24)/2),(15,536,-24-z),m)
    g.box((w/2,570,(z-27)/2),(w-11,16,-27-z),'pine')
    rows=[];roll=[]
    for i in range(int(w/6)+1):
        x=6+(w-12)*i/int(w/6); h=rim(x,w)
        y=7+.82*sin(x*.04)+.53*sin(.093*x)
        rows.append([(x,y,z-.5),(x,y+14,z-.5),(x,y+14,h),(x,y,h)])
        roll.append((x,y+1,h))
    g.skin(rows,m,caps=True,sm=False)
    g.finish(rect,bevel=1.86 if rect==FLAT else 1.31)
    g=Lot('Bent edge and fixings')
    g.tube(roll,2.25,lambda k,i:'oxide' if k%71 in (7,8,9,42) else 'tin',7)
    for x in [16,42,w-42,w-16,w*.51]:
        if x in (16,w-16): g.box((x,5.8,z+35),(16,1.8,67),'tin')
        for h in (z+13,z+52):
            g.orb((x,5.1,h),(6,1.7,5),'oxide',9,4)
            g.orb((x,4.1,h),(3.8,2,3.6),'tin',10,4)
            g.tube([(x,5.74,h),(x+1,6,h-7),(x+2,6,h-12)],[2.9,1.6,.2],'oxide',4,.28)
    g.finish(rect)
    liner(rect)
    crate_wear(rect)
    tidemarks(rect)

def liner(rect):
    w=width(rect)
    g=Lot('Greaseproof torn fold')
    g.box((w/2,292,deck()+12),(w-44,535,1),'lining')
    stock=wrapping(rect)
    # The paper follows the battered rail. Two pulled-out flaps, one dog-ear
    # torn off on a diagonal. Keep the folded selvedge narrow and quite sharp.
    patches=[(22,138,46),(573,201,35)] if rect==SHELL else [(23,92,33),(314,88,18)]
    for part,(x0,ln,d) in enumerate(patches):
        rows=[]
        nr=int(ln/3.35)
        for i in range(nr+1):
            t=i/nr
            x=x0+ln*t
            v=sin(x*.093+1.8)+.36*sin(.269*x)+.14*sin(.63*x)
            z=rim(x,w)+3.16+1.2*v
            end=3+d*(1-t if part==0 else t)**.44+2*v
            end-=max(0,11-abs(t-.175)*160)+max(0,8-abs(t-.71)*240)
            end+=.75*sin(x*1.6)+U(-1.3,1.3)
            end=max(3.7,end)
            row=[(x,53,-75),(x+.34*v,27,z+3+v*3),(x,19,z+3.3*v+2),
                (x,11,z+1.1*v+1.6),(x,6.1,z+1+v),(x,4.7,z+.71*v),(x,3.7,z-1.33+.47*v)]
            for j in range(1,7):
                p=j/6
                u=x+p*(1.59*v+2*sin(5*t))+p*p*U(-.47,.47)
                h=1.5+end*p
                q=3.45+.61*sin(11*t+p*3.1)+.5*sin(x*.155+p*1.56)+.2*sin(x*.434+p*1.3)
                if i==8+part*6 and j>3:h-=2.3*(j-3)
                row.append((u,q,z-h))
            rows.append(row)
        g.skin(rows,stock,False,sm=False)
        g.tube([r[-1] for r in rows],.31,'chalk',4)
    # Tucked portions of the waxed liner get discoloured as the ice melts.
    # One longer lifted section peeks through on the left of the plaice tray.
    for x,sign in ((22,1),(w-22,-1)):
        rows=[]
        for j in range(128):
            y=22+538*j/127
            v=sin(y*.105+x)+.51*sin(y*.211)+.21*sin(y*.49+.11*x)
            f=exp(-((y-370)/42)**2)*11+7*exp(-((y-137)/61)**2)
            lip=-23+v*1.3+f
            r=[(x+sign*49,y,-67),(x+sign*8,y,-50),(x+sign*1,y,lip-3.5),
               (x-sign*2,y,lip+1.56),(x-sign*5,y,lip+1.15+v),
               (x-sign*(9+1.7*v),y+.85*v,lip-1.65+U(-.72,.68))]
            rows.append(r)
        g.skin(rows,'lining',False)
    o=g.finish(rect)
    mod=o.modifiers.new(PRE+'Wax thickness','SOLIDIFY');mod.thickness=.00037
    mod.use_even_offset=False
    a=o.data.attributes.new(PRE+'Rest paper','FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',[c for v in o.data.vertices for c in v.co])
    liner_wind(o,w)

def facing(x):
    return 7+.82*sin(x*.04)+.53*sin(.093*x)

def rubbed_wood(k):
    """Open-pore deal under flaking paint. Wide salt fade crosses finer grain.
    The paint layer chips independently, with dark, damp end grain below."""
    mat=MAT[k]; nt=mat.node_tree
    N,L=nt.nodes.new,nt.links.new; bs=craft.principled(mat)
    pos=N('ShaderNodeNewGeometry').outputs['Position']
    axes=N('ShaderNodeVectorMath');axes.operation='MULTIPLY'
    axes.inputs[1].default_value=(.41,1.67,5.73)
    L(pos,axes.inputs[0])
    grain=craft._noise(nt,46,3.3,coords=axes.outputs[0])
    grain.inputs['Distortion'].default_value=.83
    scratches=craft._noise(nt,182,2.1,coords=axes.outputs[0])
    coat=craft._noise(nt,19,5.1,coords=pos)
    coat.inputs['Distortion'].default_value=.68
    damage=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',coat.outputs[0],.66),craft._math(nt,'MULTIPLY',grain.outputs[0],.34))
    def remap(v,stops):
        c=N('ShaderNodeValToRGB');L(v,c.inputs[0])
        for i,(t,rgb) in enumerate(stops):
            e=c.color_ramp.elements[i] if i<2 else c.color_ramp.elements.new(t)
            e.position=t; e.color=(*rgb,1)
        return c.outputs[0]
    pine=remap(grain.outputs[0],[(.235,(.033,.016,.011)),(.68,(.343,.178,.073)),(.416,(.091,.043,.024)),(.463,(.214,.104,.038)),(.586,(.136,.078,.036))])
    light,dark=((.137,.309,.385),(.008,.038,.072)) if k=='haddockBlue' else ((.583,.539,.425),(.118,.101,.069))
    paint=remap(grain.outputs[0],[(.18,dark),(.697,light)])
    edge=remap(damage,[(.453,(0,0,0)),(.476,(1,1,1))])
    patch=craft._mix_color(nt,edge,pine,paint)
    final=craft._mix_color(nt,craft._math(nt,'MULTIPLY',scratches.outputs[0],.19),patch,(.05,.033,.02))
    L(final,bs.inputs['Base Color'])
    b=N('ShaderNodeBump');b.inputs['Strength'].default_value=.52
    b.inputs['Distance'].default_value=.00095
    L(craft._math(nt,'ADD',grain.outputs[0],craft._math(nt,'MULTIPLY',edge,.29)),b.inputs['Height'])
    fine=N('ShaderNodeBump');fine.inputs['Strength'].default_value=.34
    fine.inputs['Distance'].default_value=.00043
    L(b.outputs[0],fine.inputs['Normal']);L(scratches.outputs[0],fine.inputs['Height'])
    L(fine.outputs[0],bs.inputs['Normal']);L(fine.outputs[0],bs.inputs['Coat Normal'])
    L(craft._math(nt,'ADD',.216,craft._math(nt,'MULTIPLY',.49,coat.outputs[0])),bs.inputs['Roughness'])

def crate_wear(rect):
    rng(95+width(rect))
    w=width(rect)
    g=Lot('Rail scars')
    for i in range(112 if w>500 else 70):
        x=U(17,w-46); h=U(-114,rim(x,w)-4)
        length=U(2,32); d=U(.24,1.4)
        if i%6==0: h=rim(x,w)-4;d*=1.68
        xs=[x+length*t for t in (0,.22,.39,.53,.72,.85,1)]
        row=[]
        for j,t in enumerate(xs):
            q=sin(j*pi/6)*U(.42,1.22)*d
            z=min(h+U(-.45,.45)+sin(.151*t),rim(t,w)-2)
            y=facing(t)-.45
            row.append([(t,y,z-q-.061),(t,y-.23,z+q+.061)])
        g.skin(row,C(['pine','pine','oxide','hemp','fin','ink']),False,sm=False)
    # A torn-out splinter and two checked ends
    for x,s in ((17,1),(w-16,-1),(w*.28,1)):
        pts=[(x+4*j*s,facing(x+4*j*s)-.51,-66-j*.22+sin(j*.61)*1.3+U(-.3,.3)) for j in range(14)]
        g.tube(pts,[.98-.061*j for j in range(14)],'horn',4,.87)
        g.tube([V(p)+V((0,0,1)) for p in pts[:11]],[1.42-.12*j for j in range(11)],'hemp',4)
    for x in (16,w-16):
        # Fractured nail slots, steel returns and three clinched staples
        for z in (-106,-67):
            g.tube([(x-2.1,2.2,z-1.41),(x+2.1,2.2,z+1.41)],.57,'horn',5)
        for j in range(3):
            y=37+j*21
            g.orb((5 if x==16 else w-5,y,-63),(1.8,4,4),'tin',9,4)
    g.finish(rect)
    # Stencilled landing-port & box number in faded tar. Use actual gaps in
    # the paint so that creosote, salt and the slat remain visible through it.
    g=Lot('Port stencil')
    data={'N':['110011','111011','111011','111111','110111','110111','110011'],
          '7':['111111','111111','000110','001100','001100','011000','011000'],
          '4':['001100','011100','110100','110100','111111','000110','000110'],
          '2':['011110','110011','000011','000110','001100','011000','111111'],
          '8':['011110','110011','110011','011110','110011','110011','011110'],
          '1':['001100','011100','001100','001100','001100','001100','011110']}
    x0=265 if rect==SHELL else 86
    text='N 74' if rect==SHELL else 'N 12'
    for k,ch in enumerate(text):
        if ch==' ':continue
        for j,line in enumerate(data[ch]):
            for i,c in enumerate(line):
                if c=='0' or R.random()<.097:continue
                x=x0+3.92*(k*7+i)
                a=-74-4.81*j+.021*(x-x0)+U(-.34,.39)
                row=[]
                for t in (x,x+2,x+3.93):
                    y=facing(t)-.26
                    row.append([(t,y,a-4.91+U(-.36,.3)),(t,y,a+U(-.28,.31))])
                g.skin(row,'stencil' if rect==SHELL else 'saltprint',False,sm=False)
    g.finish(rect)

def height(x,y,w):
    d=min(x-20,w-20-x,y-18,562-y)
    sink=sum(19*exp(-((x-a)**2+(y-b)**2)/(r*r*.77)) for a,b,r in HOLLOWS[w])
    return (-12-sink-35*exposed(x,y,w)+.041*y+4*sin(.048*x+.019*y)+4.7*cos(.053*y-.013*x)
            +2.3*cos(.124*x+.064*y)-max(0,32-d)*1.32)

def ice_bed(rect):
    w=width(rect)
    g=Lot('Crushed ice bed')
    rows=[]
    for j in range(61):
        y=23+537*j/60
        row=[]
        for i in range(w//9+1):
            x=22+(w-44)*i/(w//9)
            row.append((x,y,height(x,y,w)+U(-4,3)))
        rows.append(row)
    g.skin(rows,'slush',False,sm=True)
    for side in [rows[0],rows[-1][::-1],[r[-1] for r in rows],[r[0] for r in rows[::-1]]]:
        g.skin([[(x,y,-89) for x,y,z in side],side],'slush',False)
    g.finish(rect)

def shards():
    # A small reusable family of shaved lumps. The render uses instances.
    src=bpy.data.collections.new(PRE+'Ice moulds')
    COL.children.link(src)
    for i in range(N_MOULDS):
        bm=bmesh.new()
        # Distorted short prisms, wedge splinters and pressed shards.
        # Single material across each edge so a bevel refracts like its face.
        n=C([4,5,5,6,7])
        dx=U(-.44,.36);dy=U(-.38,.4)
        for j in (-1,1):
            ring=[]
            for k in range(n):
                a=tau*k/n+U(-.15,.15)
                r=U(.73,1.08)
                ring.append(bm.verts.new((r*cos(a)+dx*j*.34,r*sin(a)+dy*j*.33,
                        j*U(.41,.93)+dx*cos(a)+dy*sin(a))))
            bm.faces.new(ring if j==1 else ring[::-1])
            if j==1:
                for k in range(n):
                    bm.faces.new([other[k-1],other[k],ring[k],ring[k-1]])
            other=ring
        bm.normal_update()
        # Centre the polytope before seating it, even with a skewed fracture.
        c=sum((v.co for v in bm.verts),V((0,0,0)))/len(bm.verts)
        for v in bm.verts:v.co-=c
        mx=max(v.co.length for v in bm.verts)
        for v in bm.verts:v.co/=mx
        bmesh.ops.bevel(bm,geom=bm.edges[:],offset=U(.079,.155),segments=2,affect='EDGES',clamp_overlap=True,material=1)
        me=bpy.data.meshes.new(PRE+'Shaved ice')
        bm.to_mesh(me); bm.free()
        me.materials.append(MAT[['ice','glass','rime','ice','rime','glass','ice'][i%7]])
        for poly in me.polygons:
            poly.use_smooth=poly.material_index==1 or i in (4,6,8)
            poly.material_index=0
        ob=bpy.data.objects.new(me.name,me)
        src.objects.link(ob)
        ob.location=placed(SHELL,(440,295,-75))
        ob.scale=(.001,)*3
    src.hide_render=True; src.hide_viewport=True
    pts=[]; sizes=[]
    for n,mi,ma in [(CHIPS,12,30),(SPLINTERS,4,15),(GRANULES,1.65,6.1)]:
        for i in range(n):
            rect=SHELL if R.random()<.645 else FLAT
            w=width(rect)
            r=U(mi,ma)
            x=U(14+r,w-14-r); y=U(13+r,568-r)
            if R.random()<.24: y=U(12+r,88)
            if n==GRANULES and i%3==0: x=w-U(20,80) if w>500 else U(20,80)
            z=top(rect,x,y)+r*(U(.01,.14) if n==GRANULES else U(.16,.55))
            pts.append(placed(rect,(x,y,z)))
            sizes.append((r*.001,r*.001*U(.49,.97),r*.001*U(.51,1)))
    # A frost ridge clinging to the two seams beside the mackerel. Place
    # sub-centimetre crystals against the *actual* sloping wax or wood.
    rng(502)
    for rect in (FLAT,SHELL):
        w=width(rect)
        for i in range(EDGE_FROST):
            y=U(331,488) if i<EDGE_FROST*.51 else U(24,551)
            x=U(8.4,44)
            if w>500:x=w-x
            radius=min(U(1.3,5.2) if i%5 else U(4,11),x*.61,(w-x)*.61)
            if sin(.117*y)+.68*sin(.43*y)<0:radius*=.59
            z=top(rect,x,y)
            if z<-36: z=-32
            pts.append(placed(rect,(x,y,z+.085*radius)))
            sizes.append((radius*.001,radius*.001*U(.61,1),radius*.001*U(.46,.91)))
    # Narrow scoops where the seller drew a hand through the ice, and
    # bright loose grit under the lamp over the front of each slat.
    for rect in (FLAT,SHELL):
        w=width(rect)
        for i in range(SPALLS):
            x=U(18,w-18); y=U(24,99)
            z=top(rect,x,y)
            radius=U(1.64,7.92)
            # In the thumb holes the smallest flakes cling to the edge.
            for xx,yy,r0 in HOLLOWS[w]:
                if (x-xx)**2+(y-yy)**2<(.62*r0)**2:z-=8
            pts.append(placed(rect,(x,y,z+radius*.125)))
            sizes.append((radius*.001,radius*.001*U(.45,.92),radius*.001*U(.44,.9)))
    # Larger wet chips at the S3 seam, some spilling onto the worn rail.
    for i in range(143):
        x=U(8.9,13.7) if i<56 else U(13,42)
        y=U(344,472)
        r=min(U(2.6,9.3),x-3.7)
        z=top(FLAT,x,y)
        if z<-22:z=-23.5
        pts.append(placed(FLAT,(x,y,z+.15*r)))
        sizes.append((r*.001,r*.00076,r*.00061))
    for rect in (SHELL,FLAT):
        w=width(rect)
        for i in range(36):
            x=U(25,w-26);y=U(11,20)
            r=min(y-4,U(3.6,10))
            pts.append(placed(rect,(x,y,rim(x,w)+r*.26)))
            sizes.append((r*.001,r*.00088,r*.00057))
    name=PRE+'Flake ice'
    me=bpy.data.meshes.new(name)
    me.from_pydata(pts,[],[])
    a=me.attributes.new('grain_size','FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',[v for s in sizes for v in s])
    ob=obj('Ice chips',me)
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree')
    for io in ('INPUT','OUTPUT'): ng.interface.new_socket('Geometry',in_out=io,socket_type='NodeSocketGeometry')
    N=ng.nodes.new; L=ng.links.new
    gi,go=N('NodeGroupInput'),N('NodeGroupOutput')
    inst,info=N('GeometryNodeInstanceOnPoints'),N('GeometryNodeCollectionInfo')
    info.inputs['Collection'].default_value=src
    info.inputs['Separate Children'].default_value=info.inputs['Reset Children'].default_value=True
    inst.inputs['Pick Instance'].default_value=True
    rot=N('FunctionNodeRandomValue'); rot.data_type='FLOAT_VECTOR'
    rot.inputs[1].default_value=(3.14,3.14,tau)
    attr=N('GeometryNodeInputNamedAttribute'); attr.data_type='FLOAT_VECTOR'; attr.inputs['Name'].default_value='grain_size'
    L(gi.outputs[0],inst.inputs['Points']); L(info.outputs[0],inst.inputs['Instance'])
    L(rot.outputs[0],inst.inputs['Rotation']); L(attr.outputs[0],inst.inputs['Scale']); L(inst.outputs[0],go.inputs[0])
    ob.modifiers.new(name,'NODES').node_group=ng

# Bivalves -------------------------------------------------------------------
def mussels():
    rng(11)
    # Separate tumbles, with a high ridge and outliers pushed under the crab.
    loc=[]
    for layer,(nx,ny) in enumerate([(4,6),(3,4),(2,3)]):
        for iy in range(ny):
            for ix in range(nx):
                x=68+ix*48+layer*17+U(-11,11)
                y=62+iy*43+layer*44+U(-9,9)
                z=height(x,y,900)+U(8,14)+layer*20
                loc.append((x,y,z))
    loc[21]=(273,271,14); loc[19]=(262,97,5); loc[30]=(78,277,35)
    for k,(x,y,z) in enumerate(loc[:MUSSELS]):
        rng(380+k)
        turned=k in (3,26,40)
        g=Lot('Blue mussel %02d'%k,frame((x,y,z),U(-180,180),U(-25,25),U(-19,23),U(.78,1.13)))
        m=C(['mussel','mussel','indigo','navy','indigo'])
        # Shell grows in eccentric arcs from an anterior umbo.
        span=U(29,39)
        def valve(t,a,side):
            xx=cos(a); yy=sin(a)
            x=span*((1+xx)*t-1)
            y=16*(1+.31*xx)*t*yy+2.9*t*(1-xx*xx)
            zz=11.7*side*max(.0,(1-t*t))**.65*t**.44*(1+.25*xx)
            if turned and side==1: zz+=.33*(x+span)
            return x,y,zz+side*.56
        for side in (-1,1):
            rings=[[valve(t,tau*i/16,side) for i in range(16)] for t in (.012,.19,.41,.67,.715,.83,.95,1)]
            g.skin(rings,lambda k,i: 'horn' if k==6 else ('indigo' if k==3 else m),flip=side>0)
            g.skin([rings[-1],[(x*.954,y*.92,z-side*1.3) for x,y,z in rings[-1]]],'chalk' if turned else 'horn')
            if turned: g.skin([[(x*.95,y*.92,z-side*1.3) for x,y,z in ring] for ring in rings],'pearl',flip=side<0)
        if turned:
            g.orb((3,0,1.1),(22,10,6),'meat',10,5)
        else:
            seam=[valve(1,i*tau/16,1) for i in range(16)]
            g.skin([seam,[(x,y,z-1.12) for x,y,z in seam]],'horn')
        # Striations radiating from the hinge, lime encrustations, and a
        # few torn byssal threads where the clump has been prised apart.
        if k%4!=3:
            for t in (.673,.84,.96):
                line=[valve(t,(i-5)*tau/16,1) for i in range(11)]
                g.tube(line,.37,'navy' if t<.87 else 'byssus',4,cap=False)
        if k%3==1:
            for _ in range(2):
                x,y,z=valve(U(.3,.83),U(-1.3,1.3),1)
                p=V((x,y,z))
                g.tube([p-V((0,0,1)),p+V((0,0,1.59)),p+V((.4,0,2))],[2.1,1.42,.52],'chalk',6)
        if k%5==2:
            for i in range(4):
                g.tube([(-6,-10,0),(-11+i,-16,-1),(-17+3*i,-19,-4),(-21+5*i,-25,-8)],[.69,.58,.39,.12],'byssus',4)
        g.finish()

SCALLOP_LAYOUT=[(95,348,-29,17),(196,322,-4,23),(279,359,23,19),
                (104,457,-42,20),(213,455,33,22),(302,473,10,21),
                (132,398,61,46),(240,380,-38,49),(288,432,74,60),
                (167,480,-31,55),(203,411,47,75),(126,358,-55,68)]
def scallops():
    rng(12)
    for k,(x,y,yaw,z) in enumerate(SCALLOP_LAYOUT[:SCALLOPS]):
        g=Lot('Great scallop %02d'%k,frame((x,y,z),yaw,U(8,26),U(-24,18),U(.84,1.08)))
        m=C(['rose','plum','joint','chalk','russet','rose'])
        if k==11:g.t=frame((x,y,z),yaw,36,-13,.93)
        if k==10:g.t=frame((x,y,z),yaw,5,21,1.04)
        if k in (8,10,11):m=['russet','chalk','plum'][(8,10,11).index(k)]
        n=R.randint(13,17)
        chipped=(1,4,6,7,8,11)
        notch=R.randrange(9,n*4-10)
        bands=[C([m,m,m,'joint','plum']) for _ in range(n+1)]
        span=U(.84,1.05)
        # Cupped fan, projecting hinge ears and independent radial pleats.
        rows=[]
        for t in (.018,.13,.225,.325,.47,.581,.634,.714,.77,.84,.866,.93,.973,1):
            row=[]
            for i in range(n*4+1):
                u=i/(n*4)*2-1; a=u*1.046
                rib=.5+.5*cos(pi*.5*i)
                r=98-31*u**4+2.5*rib+sin(15*u)
                if k in chipped and abs(i-notch)<4: r-=U(6,17)
                r*=t
                zz=(4.9*rib*t+22*sin(t*pi)**.7*(1-u*u)+2*sin(12*t+3*u))*(1 if k not in (2,4,8) else -1)
                row.append((r*sin(a)*span,42-r*cos(a),zz))
            rows.append(row)
        def strata(j,i):
            if j in (0,12): return 'chalk'
            if j==11:return 'joint' if k%2 else 'pearl'
            if j==9 or (j==5 and k%2): return 'joint'
            return bands[i//4] if i%4 in (1,2) else m
        g.skin(rows,strata,False,sm=True)
        g.skin([rows[-1],[(x,y,z-2) for x,y,z in rows[-1]]],'chalk',False)
        for side in (-1,1):
            g.skin([[(side*2,41,1),(side*30,42,.8)],[(side,18,3),(side*24,23,1)],[(side,5,6),(side*20,13,3)]],m,False)
        g.tube([(-26,42,0),(-9,42,1),(18,42,1),(27,42,0)],[1.3,2.8,2.6,1.1],'chalk')
        # Smooth pearl underside of the shells lifted away from the ice.
        g.skin([[(x,y,z-3.1) for x,y,z in row] for row in rows[::3]],'pearl',False,flip=True)
        g.finish()

OYSTER_LAYOUT=[(607,106,-65,12,12),(716,77,42,14,34),(816,102,-35,19,18),
               (650,209,76,18,45),(763,184,-2,31,33),(832,211,-61,24,16),
               (702,138,19,50,7),(777,259,53,46,18)]
def oysters():
    # Slipper-shaped valves with a fluted irregular lip. Young growth
    # is pale over the indigo and green staining in the undercut laminations.
    for k,(x,y,yaw,z,tilt) in enumerate(OYSTER_LAYOUT[:OYSTERS]):
        rng(136+k)
        sc=U(.92,1.06)
        g=Lot('Half shell %02d'%k,frame((x,y,z),yaw,tilt,U(-9,9) if k!=6 else 0,sc))
        n=56
        phase=U(0,6); size=U(46,56); span=U(32,39)
        lips=[]
        for i in range(n):
            a=i*tau/n
            w=1+.078*cos(5*a+phase)+.041*sin(11*a)+U(-.036,.036)
            h=2.45*sin(9*a+phase)+1.9*cos(7*a)+U(-1.66,2.07)+3*sin(a)
            if k in (0,2,5,6) and i in [39,40,41,42,43]: w-=U(.09,.16); h-=4.8
            lips.append((span*cos(a)*w*(1-.24*sin(a)),size*sin(a)*w,h))
        def ring(t,z,f):
            return [(u*t+4*sin(v*.056)*t,v*t,h*f+z+U(-.59,.59)) for u,v,h in lips]
        rings=[ring(t,h,f) for t,h,f in ((.04,-20,0),(.54,-16,.3),(.77,-7,.5),
            (.83,-4,.79),(.952,1,.9),(.855,1.7,.94),(1.018,6,1),(.926,5.7,1),
            (1,10,1),(.967,11.6,1),(.926,11,.91),(.838,6,.57),(.76,1,.4),(.671,-4,.3),(.35,-10,.1),(.015,-11,0))]
        def strata(j,i):
            if j>9: return 'pearl'
            if j in (4,6,8,9):return 'chalk'
            if j==7:return 'indigo' if sin(i*.35+phase)>.69 else 'pearl'
            return 'cast' if sin(.85*i+phase)<.35 else 'chalk'
        g.skin(rings,strata,True,True)
        for _ in range(8):
            i=R.randrange(n)
            g.tube([rings[j][i] for j in [1,3,4,6,8]],[1,2,1.4,2.7,.47],'chalk',5)
        for i in range(3):
            a=R.randint(19,48)
            p=V(rings[6][a]);nrm=p.normalized()
            fouling(g,p,U(1.56,3.6),nrm)
        if k in (0,3,5,7):
            # Shucked shells. One retains just the round adductor scar.
            g.orb((2,-4,-9),(8.6,8.4,1.7),'brine' if k in (3,7) else 'pearl',11,4)
            g.orb((1,1,-7),(14,16,3.8),'meniscus',11,4)
            if k in (3,5):
                g.t=frame((x,y,z+12),yaw,tilt,165 if k==3 else 201,sc) @ g.t.inverted()
                g.v=[g.t@p for p in g.v]
            g.finish()
            continue
        # Raised, offset mantle with a translucent folded skirt. The darker
        # intermediate line shows through the clear cream coloured flesh.
        sx=U(.82,1.04);sy=U(.81,1.07)
        dx=U(-4,2); dy=U(-4,3)
        def meat(t,a):
            relief=sin(3*a+phase)+.47*cos(7*a+phase)
            r=t*(1+.085*relief)
            xx=dx+r*19.1*cos(a)*sx+1.71*sin(3*a)*t
            yy=dy+r*31.3*sin(a)*sy
            hh=3.6+6.1*(1-t*t)+1.82*relief*t+1.38*cos(2*a+phase)*t
            hh+=1.21*cos(13*a+phase)*t*t
            return V((xx,yy,hh))
        rows=[[meat(t,tau*i/32) for i in range(32)] for t in (.015,.21,.47,.68,.79,.91,1)]
        rows.append([p-V((0,0,8.1)) for p in rows[-1]])
        g.skin(rows,lambda j,i:'mantle' if j<4 else 'brine' if j==5 else 'meat',True,True,flip=True)
        g.orb((dx-3.7,dy+6.1,7.64),(10,14,4.25),'meat' if k in (1,4) else 'mantle',14,6,23)
        # Gills and folded hem are irregular along the edge.
        fringe=[]
        for j in range(45):
            a=phase*.42+tau*j/44
            p=meat(.96,a)
            v=V((cos(a),sin(a),0))
            fringe.append([p-2*v,p+v+V((0,0,3+.9*sin(22*a))),p+v*3.6+V((0,0,1.56*sin(17*a))),p+v*4-V((0,0,4))])
        g.skin(fringe,lambda j,i:'brine' if i==1 else 'mantle',False)
        g.tube([q[1] for q in fringe],1.07,'horn',5)
        for j in range(13):
            a=j*.16+phase
            g.tube([meat(.46,a),meat(.68,a+.1)+V((0,0,2)),meat(.96,a+.22)],
                   [.36,1.22,.38],'brine' if j%3 else 'meat',5)

        for j in range(8):
            a=phase+U(0,tau)
            p=meat(U(.68,.91),a)+V((0,0,.5))
            r=U(.68,2.01)
            g.orb(p,(r,r,.92*r),'water',6,4)
        if k==6:
            # This shell lies nearly flat. The liquor level is horizontal.
            def pool(radius,z):
                return [(radius*cos(a*tau/26),1.52*radius*sin(a*tau/26),z-.123*1.52*radius*sin(a*tau/26)) for a in range(26)]
            g.skin([pool(21.5,1.47),pool(22.2,6.9),pool(20.6,5.99)],'water',True,True)
            bubble(g.t@V((14,-12,7.75)))
        else:
            g.orb((0,-1.2,2.3),(23,34,2.8),'water',16,6)
        g.finish()

def bubble(p):
    # The film swells asymmetrically to a bright dome. A pair of rings flatten
    # over the liquor and two tiny satellite drops rise and return.
    g=Lot('Air caught under mantle')
    rows=[]
    for r,h in ((5.7,-1.1),(6.6,0),(6.34,1.8),(5.84,3.4),(4.21,5.14),(2.6,5.98),(.35,6.26)):
        rows.append([(r*cos(a*tau/24),r*sin(a*tau/24),h) for a in range(24)])
    g.skin(rows,'meniscus',True,True)
    g.tube([v for v in rows[1]]+[rows[1][0]],.58,'water',6)
    o=g.finish(origin=p)
    for t,s in [(1,.05),(28,.54),(47,.83),(61,1.41),(62,1.56),(63,.002),(120,.002)]:
        o.scale=(s,s,s);o.keyframe_insert('scale',frame=t)
    finish_anim(o,'Bubble breaks')
    for i in range(2):
        g=Lot('Popping film')
        g.tube([(7*cos(j*tau/28),7*sin(j*tau/28),0) for j in range(29)],.84 if i else 1.03,'water',6)
        o=g.finish(origin=p)
        for f,s,h in [(1,.01,.01),(62,.01,.01),(63,1,1.75),(67,1.85,1.04),(71,2.38,.001),(72,.001,.001),(120,.001,.001)]:
            o.scale=(s,s,h);o.keyframe_insert('scale',frame=f+i*2)
        finish_anim(o,'Broken film '+str(i))
    for i in range(2):
        g=Lot('Bubble spray')
        g.orb((0,0,0),(2.01,2.31,2.68),'meniscus',9,5)
        o=g.finish(origin=p)
        for f,s,h in [(62,.001,0),(63,1,10.6),(64,.94,17.7),(65,.91,11.8),(66,.71,2),(67,.001,0)]:
            o.scale=(s,s,s)
            o.location=placed(SHELL,p+V(((f-62)*(1.26 if i else -1.4),-1*i,h*(1 if i else .67))))
            o.keyframe_insert('scale',frame=f);o.keyframe_insert('location',frame=f)
        finish_anim(o,'Bubble spray '+str(i))

# Decapods -------------------------------------------------------------------
def segment(g,p,q,r1,r2,m,n=9,flat=.91):
    """Arthropod podomere with a rounded collar and a narrow distal socket."""
    p,q=V(p),V(q)
    g.tube([p,p.lerp(q,.09),p.lerp(q,.29),p.lerp(q,.81),p.lerp(q,.95),q],
           [r1*.64,r1*.94,r1,r2,r2*.83,r2*.58],m,n,flat)

def crab_band(g,s,h,band):
    # The rubber bridges between the dactyl and the propodus under tension.
    # It has straight, slightly pinched sides and two round bearing surfaces.
    loops=[]
    for w in (-3.85,0,3.85):
        row=[]
        for pole in (1,-1):
            for i in range(13):
                a=i*pi/12
                xx=34.2+9.3*band+w+2.1*pole*sin(a)*s
                r=11.07+.124*(xx-36)+.25*cos(w*.76)
                cy=-119.65+.027*(xx-35)
                cz=14.63+.19*(xx-35)
                row.append((s*xx,cy+pole*r*cos(a),h+pole*(cz+r*sin(a))))
        loops.append(row)
    m='red' if s>0 else 'blue'
    g.skin(loops,m)
    for line in [loops[0],loops[-1]]:
        g.tube(line+[line[0]],.78,m,5)
    # Abraded, lighter nick on the top of the band.
    g.tube([V(loops[i][6])+V((0,0,.27)) for i in range(3)],[.17,.48,.12],'joint',4)

def crab_spines(g,p,q,s,j):
    # Blunt teeth on the leading edge of a walking leg, with a pale worn
    # fringe on the small end of the joint. Use a second seed for micro wear.
    rand=Random(228+j+s)
    for i in range(6):
        t=.29+.1*i
        center=p.lerp(q,t)
        radius=(14.1-.66*j)*(1-t)+10.37*t
        root=center+V((0,-1,.24)).normalized()*radius*.87
        top=root+V((s*5,-rand.uniform(3.7,8.6),rand.uniform(1,5)))
        g.tube([root,root.lerp(top,.58),top],[2.8,1.67,.22],lambda a,b:'shell' if a==0 else 'joint',6)
    g.tube([p.lerp(q,.17)+V((0,-4,8.4)),p.lerp(q,.56)+V((0,-4,8.98)),q+V((0,-4,6.4))],[1.6,2.26,.47],'umber',6)

def fouling(g,p,s,normal=(0,0,1)):
    # A chipped limpet-like ring of barnacle plates with a paired operculum.
    n=V(normal).normalized()
    u=V((0,1,0)).cross(n).normalized()
    v=n.cross(u).normalized()
    rows=[]
    for r,h in [(1,-.41),(.91,.14),(.63,.64),(.48,.83),(.39,.69),(.29,.23)]:
        row=[]
        for i in range(12):
            a=i*tau/12
            row.append(p+s*(n*(h+.107*sin(5*a))+r*(1+.092*cos(6*a))*(u*cos(a)+v*sin(a))))
        rows.append(row)
    g.skin(rows,lambda j,i: 'horn' if j==4 else ('chalk' if i%3 or j==3 else 'meat'),True,True,sm=False)
    g.tube([p+s*(n*.663-u*.34),p+s*n*.83,p+s*(n*.59+u*.31)],[s*.085,s*.136,s*.08],'chalk',5)

def speckle(m,colour,lower,scale):
    nt=MAT[m].node_tree; N=nt.nodes.new; L=nt.links.new;bs=craft.principled(MAT[m])
    pos=N('ShaderNodeNewGeometry').outputs['Position']
    f=craft._noise(nt,scale,2.5,coords=pos)
    spots=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',f.outputs[0],lower),8,clamp=True)
    c=craft._mix_color(nt,spots,bs.inputs['Base Color'].links[0].from_socket,colour)
    L(c,bs.inputs['Base Color'])
    pores=N('ShaderNodeBump')
    pores.inputs['Strength'].default_value=.27;pores.inputs['Distance'].default_value=.00074
    L(f.outputs[0],pores.inputs['Height']);L(bs.inputs['Normal'].links[0].from_socket,pores.inputs['Normal'])
    L(pores.outputs[0],bs.inputs['Normal']);L(pores.outputs[0],bs.inputs['Coat Normal'])

def crab():
    rng(18)
    g=Lot('Brown crab • cock',frame((421,181,45),22,13,-2,1.015))
    # The pie-crust ridge disappears over the rear edge. The series of paired
    # sub-lobes and cervical grooves breaks the dome into unequal surfaces.
    def crust(t,a,h=0):
        u=cos(a); v=sin(a)
        rhythm=cos(24*(a+.067*u))
        front=1-.5*max(v,0)
        cut=max(0,.86-rhythm)**2
        r=t*(1-.013*cut*front*t**5+.014*cos(5*a)+.024*sin(a*3))
        x=r*102*u*(1-.106*v); y=70*v*r+3*cos(2*a)*t
        saddle=exp(-((abs(x)-17-.29*y)/5)**2)*exp(-((y+3)/31)**2)
        groove=exp(-((y-9+.012*x*x)/4.1)**2)
        z=39*(1-t**2)**.65-2.7*saddle-1.8*groove+sin(7*a+.13*x)*t
        z+=t**6*(4.3*rhythm+1.7*cos(47*a))*front
        return V((x,y,z+h))
    n=144
    rows=[[crust(t,tau*i/n) for i in range(n)] for t in [.006,.14,.26,.36,.475,.555,.639,.74,.815,.889,.927,.957,.98,.993,.999]]
    for rr,d in [(.999,-3),(.962,-5),(.92,-6),(.83,-13),(.61,-22),(.2,-28),(.02,-28)]:
        rows.append([V((p.x*rr,p.y*rr,p.z*rr+d)) for p in rows[14]])
    def crabmat(j,i):
        if j in (15,16): return 'joint' if i%6 else 'horn'
        if j>16:return 'belly'
        return 'biscuit' if j<12 or i%6 in (2,3) else 'china'
    g.skin(rows,crabmat,True,True,flip=True)
    for i in range(114):
        a=U(0,tau); t=sqrt(U(.04,.94)); p=crust(t,a)
        size=U(.48,1.65)
        g.orb(p,(size,size*U(.62,1.15),size*U(.33,.71)),C(['shell','horn','joint','umber']),6,3)
    for s in (-1,1):
        # Coral underparts, mouth shields and stalked eyes.
        g.orb((s*15,-61,-10),(18,11,14),'joint')
        g.orb((s*9,-70,-9),(8,6,13),'umber',12)
        segment(g,(s*24,-56,-5),(s*30,-72,11),6,4.9,'horn')
        g.orb((s*31,-72,11),(5.6,5.3,5.3),'jet',14,9)
        for i in range(6):
            g.tube([(s*(3+5*i),-64,1),(s*(4+5*i),-72,-2),(s*(5+5*i),-75,-4)],[4,2.7,.5],'shell',7)
        g.tube([(s*11,-67,-2),(s*13,-77,-1),(s*8,-86,2),(s*7,-93,3)],[1.6,1.1,.8,.2],'joint',6)
        # Four pairs of walking legs. Compressed merus, white hinge, stiff orange
        # guard hairs on the last segment, then a hooked darker point.
        for j,(a,b,c,d) in enumerate([
            ((68,-25,-13),(135,-37,4),(168,-56,-3),(162,-96,-24)),
            ((74,-6,-16),(150,1,10),(194,-18,-3),(202,-58,-25)),
            ((76,13,-14),(143,42,5),(190,44,-4),(219,21,-25)),
            ((56,34,-13),(105,87,1),(147,109,-6),(181,110,-31))]):
            def vary(p):
                return V((s*(p[0]+U(-6,5)),p[1]+U(-6,7),p[2]+U(-5,4)))
            p,q,r,t=map(vary,(a,b,c,d))
            crab_spines(g,p,q,s,j)
            segment(g,p,q,15-j*.78,11,'biscuit',11,.77)
            segment(g,q,r,10,8.8,'liver',10)
            segment(g,r,t,9,6.9,'biscuit',10)
            for pos,rad in ((q,9.8),(r,8.1),(t,6.1)):
                g.orb(pos,(rad*.89,rad*.94,rad*.87),'joint',9,5)
                g.orb(pos+V((s*1.9,.2,rad*.4)),(rad*.92,rad*.86,rad*.57),'umber',9,5)
                g.tube([pos+V((s*rad*.37,-rad*.42,rad*.41)),pos+V((s*rad,-rad*.47,rad*.93))],[rad*.39,.35],'shell',6)
            tip=t+(t-r).normalized()*U(26,37)+V((-s*7,3,-24))
            g.tube([t,t.lerp(tip,.37)+V((s*4,0,4)),tip],[5.7,4.4,.72],'horn',8)
            g.tube([p+V((0,-11,0)),q+V((0,-8,-2))],[3.7,1.7],'joint',6)
            for h in range(13):
                loc=r.lerp(t,h/13)+V((s*6,1,-1))
                g.tube([loc,loc+V((s*U(2,6),U(-5,6),U(-3,4)))],[.87,.12],'honey',4,cap=False)
        # Chelae. The two black tips have complementary serrations and
        # distinct binding colours. The left hand is heavier and tucked under.
        shoulder=(s*60,-37,-15); elbow=(s*121,-58,-6)
        hand=(s*102,-98,0 if s<0 else 10)
        segment(g,shoulder,elbow,24,19,'biscuit',14)
        segment(g,elbow,hand,22,23,'liver',14)
        g.orb(hand,(18,19,19),'joint')
        dx=1.06 if s<0 else .94
        h=hand[2]
        g.tube([(s*x,y,z+h) for x,y,z in ((111,-94,0),(104,-102,1),(93,-108,4),(74,-114,6),(57,-116,4),(49,-116,3))],
               [16,23,26*dx,25*dx,20,13],'liver',18,1.19)
        for i in range(15):
            xx=U(65,90);yy=-112+U(-6,6)
            zz=29.7*dx+4.3-abs(78-xx)*.26+U(-1.7,.89)
            g.orb((s*xx,yy,h+zz),(U(1.2,2.55),1.49,1.33),'biscuit',7,4)
        for j in [-1,1]:
            tip=[(s*x,y,h+z*j) for x,y,z in [(66,-119,11),(52,-118,16),(37,-120,15),(22,-119,10),(11,-115,4),(8,-113,1)]]
            g.tube(tip,[11,12,10,8,4.3,.8],'horn',12)
            for a in range(4):
                g.orb((s*(25+a*7),-119,h+j*(4+1.1*a)),(3.7,4.8,2.7),'horn',7,4)
        for band in [0,1] if s>0 else [0]:
            crab_band(g,s,h,band)
    # A few colonies caught on the old, hard shell.
    for t,a,r in [(.707,4.04,3.43),(.765,4.13,2.1),(.69,4.128,1.52),(.805,4.05,2.52),(.59,5.51,2.43),(.654,5.45,1.76)]:
        p=crust(t,a,-.26)
        fouling(g,p,r,(cos(a)*t*.62,sin(a)*t*.68,1))
    moult(g,crust)
    g.finish()

# Tail points towards local positive Y. Front claws are independently posed.
PRAWN_LAYOUT=[(396,387,-24,20,.93),(470,397,-3,23,1.09),(538,361,18,18,1.02),
               (611,411,-7,29,1.01),(694,407,19,23,.95),(790,412,2,21,.91),
               (461,418,21,55,.94),(583,381,-66,66,1.055),(727,414,3,52,.99)]
def langoustines():
    rng(19)
    for k,(x,y,yaw,z,sc) in enumerate(PRAWN_LAYOUT[:PRAWNS]):
        g=Lot('Dublin Bay prawn %02d'%k,frame((x,y,z),yaw,U(-6,9),U(-24,20),sc))
        m=C(['shell','blush','blush'])
        if k==7:
            g.t=frame((x,y,z),yaw,-6,5,sc)
            m='coral'
        if k in (0,2):m='rose'
        if k in (1,6,8):m='maroon'
        if k in (3,5,7):m='prawn'
        # Pointed cephalothorax with darker dorsal ridge.
        rows=[]
        for a,w,h,mid in [(-47,7,9,1),(-39,15,13,3),(-25,18,16,4),(-4,19,18,3),(7,18,17,2),(16,16,13,1)]:
            rows.append([(w*cos(i*tau/18),a,mid-h*sin(i*tau/18)) for i in range(18)])
        g.skin(rows,lambda a,i:'joint' if 2<=i<7 or a==4 else m,True,True)
        for v in (-1,0,1):
            g.tube([(v*8,9,16),(v*9,-19,20-abs(v)*3),(v*6,-43,14),(v*9,-54-16*(1-abs(v)),13)],[1.5,2.1,2.5,.19],'shell',6)
        for j in range(6):
            g.tube([(0,-42-j*4,14),(0,-46-j*4,19-j*.6)],[1.55,.11],'blush',5)
        # Serrate keels, translucent cheek and two short pairs of mouthparts.
        for s in (-1,1):
            ridge=[(s*14,8,11),(s*16,-7,12),(s*15,-28,11),(s*16,-39,7)]
            g.tube(ridge,[1.19,1.87,1.25,.21],'shell',5)
            for i in range(6):
                p=V((s*15.1,6-i*7,10.79))
                g.tube([p,p+V((s*2.26,-3.89,2.98))],[1.27,.26],'joint',4)
            for i in range(2):
                g.tube([(s*(4+i*3),-34,-8),(s*(5+i*4),-45,-7),(s*11,-54,-4),(s*12,-58,1)],[2.05,1.62,.73,.19],'joint',5)
            g.tube([(s*15,4,-6),(s*18,-12,-4),(s*15,-28,-2),(s*8,-44,0)],[1.35,1.52,.91,.39],'joint',5)
        # Six shingled abdominal plates follow a drooping spine.
        curl=U(-.0018,.0017)
        def spine(q): return V((curl*q*q,11+q,1+.14*q-.0025*q*q))
        for j in range(6):
            a=13*j
            rows=[]
            for off,rad in [(-2,.82),(2,1.02),(10,1),(14,.87),(15,.78)]:
                w=(17-j*.98)*rad
                rows.append([spine(a+off)+V((w*cos(i*tau/12),.17*w*sin(i*tau/12),-w*.85*sin(i*tau/12))) for i in range(12)])
            g.skin(rows,lambda b,i:'joint' if b==3 or i in (2,3,4) else ('shell' if b==2 else m),True,True)
            line=[]
            for i in range(13):
                th=pi*i/12
                rr=17.27-.98*j
                line.append(spine(a+9)+V((rr*cos(th),-.165*rr*sin(th),.865*rr*sin(th))))
            g.tube(line,.72 if k!=7 else 1.28,'joint',5,cap=False)
            for s in (-1,1):
                p=spine(a+5)
                g.tube([p+V((s*(15-j*.91),0,.4)),p+V((s*(17-j),4,-6)),p+V((s*16,12,-14))],[5.2,5.6,.73],m,6,.52)
        for j in [-2,-1,0,1,2]:
            p=spine(77)
            q=p+V((j*12,35-abs(j)*4,-15 if k!=7 else -21))
            g.tube([p,p.lerp(q,.42),p.lerp(q,.81),q],[2,7,6,2.4],'blush' if j%2 else 'shell',8,.36)
            g.tube([p+V((0,0,1.5)),q+V((0,0,1.5))],[1.1,.43],'joint',4)
        for s in (-1,1):
            segment(g,(s*9,-35,4),(s*15,-44,10),3.4,3.1,'joint',7)
            g.orb((s*15,-44,10),(4.6,4.3,4.9),'jet',12,7)
            g.tube([(s*11,-40,13.1),(s*14,-43,14.5),(s*17,-44,14.1)],[1.2,1,.3],'umber',6)
            for j in range(4):
                # threadlike pale swimmerets under the carapace
                q=(s*U(25,35),j*11-18,-5)
                r=(s*U(36,47),j*13-29,-10)
                g.tube([(s*12,j*10-24,-4),q,r,(r[0]+s*4,r[1]-13,-22)],[2.4,2.2,1.3,.44],'joint' if j%2 else 'blush',6)
            p=(s*12,-21,-6); q=(s*U(27,45),U(-62,-51),-12 if k==7 else -5)
            r=(s*U(17,42),U(-95,-86),-2)
            segment(g,p,q,5,5.7,m,8)
            if k!=7:segment(g,q,r,5.2,4,'joint',8)
            end=V((r[0]+U(-7,10),r[1]-33,U(-11,3)))
            if k==7:
                end.z-=41
                r=(r[0],r[1],-27)
                g.tube([q,r],[4.1,4.3],'joint',8)
            segment(g,r,end,5.8,6.7,'shell',9)
            broken=s<0 and k in (0,3,6,7,8)
            for fork in (1,-1):
                tip=end+V((fork*3+U(-3,2),-U(24,36),-5))
                if broken and fork<0: tip=end.lerp(tip,.35)
                g.tube([end+V((fork*3,1,0)),end.lerp(tip,.62)+V((fork*4,0,1)),tip],[4,2.8,.43 if not broken else 1.9],'blush',7)
            for j in range(6):
                p=V(r).lerp(end,j/6)
                g.tube([p+V((s*4,0,0)),p+V((s*9,-5,0))],[1.65,.16],'joint',4)
            # Long antennae bend and cross, tips broken on three specimens.
            p=(s*7,-45,1)
            g.tube([p,(s*13,-58,6),(s*20,-74,7)],[2.5,2.2,1.1],'blush',6)
            a=U(38,91); length=U(123,184)
            short=k in (2,5,6) and s==1
            if k==7:length=117
            count=8 if short else 20
            feeler=(k,s) in ((7,1),(8,-1))
            if feeler: start=len(g.v)
            g.tube([(s*(20+a*sin(j*.09)), -74-length*j/19,7+(22 if feeler else 13)*sin(.26*j)-.95*j-(.156*j*j if k==7 else 0)) for j in range(count)],
                   [(1.58 if feeler else 1.25)-.047*j for j in range(count)],'coral' if feeler else 'shell',5)
            if feeler: last=len(g.v)
            g.tube([p,(s*9,-65,2),(s*17,-96,5),(s*23,-118,0)],[1.6,1,.7,.22],'joint',5)
        ob=g.finish()
        if k in (7,8):touch_antennae(ob,start,last,k)

# Flatfish -------------------------------------------------------------------
# From the lip along the lateral line to the caudal peduncle. Each station
# gives half width, thickness above the waist, off-centre slant, fringe width.
STATIONS=[
 (0,4,2,-7,0),(5,17,7,-6,0),(13,25,12,-5,1),(27,34,16,-3,7),
 (42,40,18,-2,11),(59,48,20,0,17),(81,53,21,1,20),(116,61,22,1,22),
 (143,63,20,0,24),(184,57,18,0,22),(227,43,14,0,17),(265,25,11,0,13),
 (283,17,8,0,9),(296,11,6,0,2),(303,10,5,0,0)]
# Head position and attitude. The second and third have been slipped across
# two buried fish. Size and curve vary independently of the standard length.
FLAT_LAYOUT=[(76,105,11,-16,.95,2.4,4),(59,341,17,-59,.967,1.95,6),
             (383,206,18,58,1.01,1.6,-8),(381,68,18,59,.986,.7,-9)]

def interp(y):
    y=max(0,min(303,y))
    for i in range(1,len(STATIONS)):
        b=STATIONS[i]
        if y<=b[0]:
            a=STATIONS[i-1]; s=(y-a[0])/(b[0]-a[0])
            return [p*(1-s)+q*s for p,q in zip(a[1:],b[1:])]

def skin_atlas():
    """Draw four pigment fields in the fish's own mm coordinates. Keep the
    russet eyespots and black pepper UNDER the same wet coat as the flank,
    and pack the result for the farm. No image files to manage."""
    import numpy as np
    size=768
    across=size//2
    u,v=np.meshgrid(np.arange(size,dtype='f')*.5-6,np.arange(across,dtype='f')*.5-96)
    image=np.ones((across*4,size,4),dtype='f')
    for k in range(4):
        prng=np.random.default_rng(SEED+706+k)
        def field(period):
            a,b=(u+6)/period,(v+96)/period
            ix=a.astype('i'); iy=b.astype('i')
            x=a-ix; y=b-iy
            x=x*x*(3-2*x); y=y*y*(3-2*y)
            vals=prng.standard_normal((iy.max()+2,ix.max()+2)).astype('f')
            return ((vals[iy,ix]*(1-x)+vals[iy,ix+1]*x)*(1-y)
                    +(vals[iy+1,ix]*(1-x)+vals[iy+1,ix+1]*x)*y)
        fine=field(1.92)
        grain=prng.standard_normal(fine.shape).astype('f')
        big=field(29)+.62*field(13)+.41*field(6.42)
        # Irregular rows of overlapping cycloid scales, interrupted at head.
        yy=(v+.47*big+.23*fine)/2.35
        xx=(u+1.22*big+.14*fine)/2.56
        step=(xx+.5*(np.floor(yy)%2))%1-.5
        arch=((yy%1)+step**2)%1
        crescents=(np.exp(-((arch-.79)*8)**2)-.94*np.exp(-((arch-.52)*6)**2))
        scales=crescents*np.clip((u-47)/48,0,1)
        fac=np.clip(.54+.211*big+.087*fine+.16*scales+.057*grain,0,1)
        a,b=[((.033,.043,.024),(.246,.201,.116)),((.038,.031,.016),(.256,.171,.078)),
             ((.035,.037,.014),(.199,.183,.083)),((.028,.023,.014),(.203,.155,.076))][k]
        rgb=image[k*across:(k+1)*across,:,:3]
        rgb[:]=np.array(a)+(np.array(b)-a)*fac[:,:,None]
        # Pale, smudged ocelli around each large orange mark. Offsets in
        # the boundary give a different pattern of bleeding to each mark.
        for i in range(410):
            y=prng.uniform(22,298)
            x=prng.uniform(-.95,.95)*interp(y)[0]+prng.normal(0,3.7)
            r=min(interp(y)[0]*.136,prng.uniform(2.96,7.66)) if i<56 else prng.uniform(.45,1.88)
            if i<8: r*=1.23
            xc=int((y+6)*2);yc=int((x+96)*2);box=int(r*3.45+3)
            rect=np.s_[max(0,yc-box):yc+box,max(0,xc-box):xc+box]
            d=np.sqrt(((u[rect]-y)*prng.uniform(.76,1.1))**2+(v[rect]-x)**2)/r
            d=d+.096*fine[rect]+.052*grain[rect]
            strength=np.clip((1-d)*5+.33,0,1)
            if i<56:
                if i%3==0:
                    rim=np.clip((1.36-d)*7+.2,0,1)
                    rgb[rect]*=(1-.43*rim[:,:,None])
                elif i%4==1:
                    rgb[rect]+=.049*np.exp(-((d-1.08)*5)**2)[:,:,None]
                col=prng.choice(np.array([[.492,.078,.021],[.651,.133,.031],[.376,.052,.014],[.569,.082,.023],[.426,.109,.029]]))
            else:
                col=prng.choice(np.array([[.013,.007,.003],[.29,.053,.009],[.015,.01,.008],[.489,.389,.224]]))
            alpha=(strength*.92)[:,:,None]
            rgb[rect]*=1-alpha
            rgb[rect]+=col*alpha*(1+.102*fine[rect]+.092*grain[rect]+.14*scales[rect])[:,:,None]
    im=bpy.data.images.new(PRE+'Plaice skin • four lots',width=size,height=across*4,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(image.ravel())
    im.update()
    im.pack()
    m=surf('plaice pattern',(.073,.053,.021),(.151,.113,.051),63,.305,.38,.43,.097,sss=.071)
    nt=m.node_tree; N=nt.nodes.new; L=nt.links.new; bs=craft.principled(m)
    tex=N('ShaderNodeTexImage');tex.image=im
    attr=N('ShaderNodeAttribute');attr.attribute_name=PRE+'Flank'
    L(attr.outputs['Vector'],tex.inputs[0]);L(tex.outputs[0],bs.inputs['Base Color'])
    # Low relief shares the crescent pattern. The wet top film bridges
    # most of the subsurface scales, leaving glints on the largest ones.
    b=N('ShaderNodeBump');b.inputs['Strength'].default_value=.42
    b.inputs['Distance'].default_value=.00113
    L(tex.outputs[0],b.inputs['Height']); L(bs.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    L(b.outputs[0],bs.inputs['Normal'])
    bs.inputs['Coat Roughness'].default_value=.166

def map_skin(g,k):
    import numpy as np
    # Make just the atlas coordinates a mesh attribute. Animal meshes keep
    # their board-space coordinates, so all other shading remains metric.
    loc=g.t.inverted()
    coord=np.array([loc@p for p in g.v],dtype='f')
    uvs=np.zeros_like(coord)
    uvs[:,0]=(coord[:,1]+6)/384
    uvs[:,1]=(k+np.clip((coord[:,0]+96)/192,.005,.995))*.25
    ob=g.finish(FLAT)
    a=ob.data.attributes.new(PRE+'Flank','FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',uvs.ravel())

def plaice():
    rng(32)
    for k,(x0,y0,z0,yaw,scale,tilt,roll) in enumerate(FLAT_LAYOUT[:PLAICE]):
        rng(32+k*10)
        g=Lot('Plaice %d'%k,frame((x0,y0,z0),yaw,tilt,roll,scale))
        bend=U(-14,14)
        build=U(.94,1.06)
        skin='plaice pattern'
        def body(y,r,dz=0,under=False):
            w,h,off,_=interp(y)
            xx=(w*build*r)*(1-.061*r)+off+bend*sin(y*pi/310)
            # split profile with a slight spine rise and sculpted gill fold
            zz=h*max(.0,1-r*r)**.62
            zz+=1.71*exp(-((r-.015)/.111)**2)
            zz+=exp(-((y-35)/26)**2)*(2.3*cos(6*r+.06*y)+1.6)
            zz-=2.1*exp(-((y-61+24*(r-.09)**2)/4)**2)
            zz+=.46*sin(3.5*r+y*.47)*sin(y*.13)
            if under: zz=-zz*.65-1.1
            lift=(20*exp(-((y-190)/133)**2)+5*exp(-((y-267)/64)**2)) if k>1 else 0
            lift-=5.6*abs(r)**3
            if k>1: lift+=.89*sin(.061*y+4*r)
            return V((xx,y,zz-.029*y+dz+lift))
        ys=[0,3,6,9,12,16,20,24,29,33,39,44,48,53,56,59,62,66,70]+list(range(74,301,5))+[303]
        rows=[]
        for y in ys:
            row=[body(y,-cos(i*pi/24)) for i in range(25)]
            row.extend([body(y,cos(i*pi/10),0,True) for i in range(11)])
            rows.append(row)
        g.skin(rows,lambda a,i: skin if i<24 else 'belly',True,True)
        # Dark-banded transparent fin web with separate raised bone rays
        # which continue right out to the ragged margin.
        for s in (-1,1):
            web=[]
            count=66 if s<0 else 57
            start=12 if s<0 else 47
            for j in range(count*2+1):
                t=j/(count*2); y=start+t*(303-start)
                f=interp(y)[3]*(1 if s<0 else min(1,t*12))
                if k==3 and s<0 and j in (75,76,77,78,83,85,86): f*=U(.15,.71)
                f*=U(.93,1.07)
                a=body(y,s*.936,-2.9)
                b=body(y,s*.987,-.81)+V((s*f*.39,f*.18,.7*sin(j*1.56)))
                c=body(y,s*.999)+V((s*f*.87,f*(.29+.34*t),-1.6+1.86*sin(29*t)))
                d=body(y,s*.999)+V((s*f,f*(.45+.42*t),-2.2+2.3*sin(29*t)+U(-.85,.9)))
                web.append([a,b,c,d])
                if j%2==0 and f>2:
                    g.tube([a,b+V((0,0,.45)),c+V((0,0,.5)),d],[.91,.87,.69,.22],C(['fin','fin','belly','honey']),4,cap=False)
            g.skin(web,lambda j,i: 'fin' if i!=1 or j%17>2 else skin,False,flip=s<0)
            g.tube([r[-1] for r in web],.54,'fin',4)
        # Fan tail with a convex, splitting outline
        rows=[]
        for j in range(37):
            u=(j-18)/18; length=71-15*u*u+U(-1.7,1.7)
            p=body(300,u*.96,-1.5)
            row=[]
            for t in (0,.18,.39,.61,.82,1):
                row.append(V((p.x+u*27*t**.96+sin(t*2.1)*bend*.29,
                              300+t*length,p.z*(1-t)-2*t+3.9*sin(3*u)*t+1.27*sin(j*1.54)*t)))
            rows.append(row)
            if j%2==0:g.tube(row,[.8,1.1,1,.87,.69,.4],'fin' if j%6 else 'joint',5,cap=False)
        g.skin(rows,lambda j,i:skin if i in (0,1,3) else 'fin',False,flip=True)
        # Gill covers, sensory canal and the short pectoral on the eyed side.
        canal=[body(y,.068-.185*exp(-((y-78)/26)**2),.32) for y in range(44,301,3)]
        g.tube(canal,.44,'honey',5,.65)
        g.tube([p+V((.88,0,-.14)) for p in canal],.8,'fin',4)
        for i in range(6):
            p=body(39+i*4,-.38-.072*i,.57)
            g.orb(p,(2.2,3.1,1.14),'honey',7,4)
        for s in (-1,1):
            rlist=[s*j/24 for j in range(24)]
            path=[body(61-24*(r-.09)**2,r,.73) for r in rlist]
            g.tube(path,1.04,'horn',6)
            g.tube([a+V((0,-2,.52)) for a in path],1.53,'fin',6)
        rows=[]
        for j in range(15):
            u=j/14
            row=[]
            for i in range(7):
                t=i/6
                r=.21+.18*u+(.038+.24*u)*t
                y=63+(53-17*u*u)*t
                row.append(body(y,r,.91+t*(3+2*sin(4*t))+sin(u*pi)*2.1))
            rows.append(row)
            if j%2==0: g.tube(row,.71,'honey',4)
        g.skin(rows,'fin',False)
        # The blind-side lower jaw protrudes slightly. A short asymmetric
        # gape and curled commissure are tucked under the anterior eye.
        p=body(2,.086,-1.18)
        g.orb(p+V((1,-.9,-3.3)),(8.1,6.21,3.64),'joint',13,6,-15)
        path=[body(2.3+14.4*(i/14)**2,i/14,.34)-V((.7,2.8,2.57)) for i in range(-4,15)]
        g.tube(path,[.78+.61*sin(i*pi/19) for i in range(19)],'horn',7)
        g.tube([p+V((0,-.66,1.28)) for p in path],1.19,'fin',7)
        g.tube([p+V((0,-.3,-1.49)) for p in path],1.22,'belly',7)
        for side in (-1,1):
            p=body(12,.14*side-.198,.71)
            g.orb(p,(1.69,2.5,1.41),'horn',8,4)
            g.tube([p+V((-1.5,-1,0)),p+V((-1.5,1,1.1)),p+V((.6,1,1.85))],[.89,.7,.31],'fin',5)
        # Offset eyes, partly recessed in separate shallow dark orbital folds.
        # Both irises face obliquely towards the nose, surrounded by gilt flecks.
        for j,(y,r,size) in enumerate([(36,-.474,.904),(20,.009,.77)]):
            p=body(y,r,-3.14)
            g.orb(p,(11.9*size,13.4*size,6.32),skin,16,8)
            p+=V((-.6,-1.1,3.6))
            g.orb(p,(7.93*size,7.91*size,5.71),'horn',18,8)
            p+=V((.25,-1.38,.98))
            g.orb(p,(7.1*size,6.79*size,5.13),'iris',18,9)
            g.orb(p+V((0,-1.1,2.01)),(5.71*size,4.06*size,3.8),'jet',18,9,-13)
            for a in range(0,36,2):
                th=a*pi/18
                g.orb(p+V((5.89*size*cos(th),5.37*size*sin(th),3.03)),(.52,.76,.5),'belly' if a%3 else 'horn',5,3,90+10*a)
            g.orb(p+V((0,-.72,.82)),(7.08*size,6.63*size,5.66),'cornea',20,10)
            line=[p+V((8*size*cos(a*.16),8.1*size*sin(.16*a),-.2+sin(.16*a))) for a in range(41)]
            g.tube(line,.91,'fin',6)
        map_skin(g,k)
# Painted tickets ------------------------------------------------------------
# Wax pencil strokes on the back of old box labels, on a 6 x 10 ruled square.
GLYPH={
 '0':['391817030120405162675939'],
 '1':['174940','1060'],'2':['082949685644100060'],
 '3':['0829596745355563311001'],'4':['490363','5650'],
 '5':['69191615355763201002'],'6':['583927040120405262543512'],
 '7':['091969544220'],'8':['34251617293949585534240312204051536434'],
 '9':['120030536759290803244566'],
 'A':['003960','1363'],'B':['0009396856451563513000'],
 'C':['68290703204061'],'E':['69090060','0545'],
 'I':['0959','3930','0060'],'L':['090060'],
 'M':['0009346960'],'N':['00096069'],'P':['00095968561404'],
 'R':['00094968562404','2460'],'S':['682907152454623001'],
 'U':['090220406169'],'W':['0910355069'],
 'p':['1007','06275653422211'],'l':['29121030'],
 'b':['1911','15365663412011'],'/':['4900'],
 'X':['0960','0069'],'-':['0454']
}
def pen_stroke(g,path,width,material,curvy):
    # Repeated short strokes of a broad felt nib, pressed flat into the card.
    # A rounded beginning and a dry, lifting finish. Round off the bends on
    # the numbers much more than the printed capitals.
    points=[path[0]]
    frac=.36 if curvy else .12
    for a,b,c in zip(path,path[1:],path[2:]):
        d=b.lerp(a,frac)
        e=b.lerp(c,frac)
        points.append(d)
        for j in range(1,4):
            t=j/4
            points.append(d.lerp(b,t).lerp(b.lerp(e,t),t))
        points.append(e)
    points.append(path[-1])
    pads=[]
    norm=V((0,-1,0))
    for i,p in enumerate(points):
        a=points[max(0,i-1)];b=points[min(len(points)-1,i+1)]
        t=(b-a).normalized()
        side=t.cross(norm).normalized()
        r=width*(.83+.28*abs(t.z)+.066*sin(1.7*i))
        if i==0:
            pads.append([p-t*r*.45-side*r*.26,p-t*r*.45+side*r*.26])
        if i>0:
            start=pads[-1]
            for j in range(1,int((p-points[i-1]).length/5)+1):
                q=j/(1+int((p-points[i-1]).length/5))
                pads.append([start[0].lerp(p-side*r,q),start[1].lerp(p+side*r,q)])
        pads.append([p-side*r,p+side*r])
        if i==len(points)-1:
            pads.append([p+t*r*.84-side*r*.42,p+t*r*.46+side*r*.36])
    g.skin(pads,material,False,sm=False)

def ink(g,word,left,bottom,h,z,material='ink',thick=None,aspect=.88):
    # A small variation in pressure, baseline and lean per letter.
    for index,letter in enumerate(word):
        width=h*.89*aspect
        bias=U(.017,.157); baseline=U(-.036,.036)*h
        for line in GLYPH.get(letter,[]):
            pts=[]
            for i in range(0,len(line),2):
                v=int(line[i+1]); u=int(line[i])
                xx=left+width*index+(u+v*bias+U(-.16,.11))*h*aspect/9
                zz=bottom+baseline+(v+U(-.137,.132))*h/9
                pts.append(V((xx,z,zz)))
            r=thick or h*.066
            pen_stroke(g,pts,r*U(.89,1.12),material,letter in '0235689PbRpUSC')

def gust(ob,name,span,amount,delay):
    """Pin the pencil ticket on its centre line. The exposed end bows away.
    Geometry and writing use the same material coordinates and deformation."""
    ob.shape_key_add(name='Backing')
    gust=ob.shape_key_add(name='Quiver')
    ob.data.shape_keys.name=PRE+name
    for p in gust.data:
        x,y,z=p.co
        flex=max(0,-2*x/span)**1.55+.28*max(0,2*x/span)**2
        p.co.y+=amount*flex*(.87+6*z)
        p.co.z+=amount*flex*.44
    vals=[(1,.045),(14,.18),(20,.06),(26,.17),(31,.02),
          (37,.25),(40,.86),(43,.67),(46,1),(49,.32),(52,.54),
          (58,.17),(66,.07),(74,.23),(78,.08),(87,.09),(92,.67),
          (96,.47),(99,.94),(102,.23),(104,.52),(107,.09),(111,.24),(120,.07)]
    for f,s in vals:
        gust.value=s
        gust.keyframe_insert('value',frame=f+delay)
    finish_anim(ob.data.shape_keys,name+' • squall')

CARD_LAYOUT=[(SHELL,101,222,116,20,-12,-5,144,'MUSSELS','16'),
             (SHELL,811,284,104,29,-19,8,136,'PRAWNS','48'),
             (FLAT,238,524,109,11,-10,-10,137,'PLAICE','42')]
def price_cards():
    rng(41)
    for k,(rect,x,y,z,ang,pitch,roll,w,species,amount) in enumerate(CARD_LAYOUT[:TICKETS]):
        rng(901+k)
        g=Lot('Split pine pick',frame((x,y,0),ang))
        g.tube([(0,-5,-47),(1,-2,0),(0,1,z-47),(2,11,z+14)],[.55,3.7,3.5,3.3],'hemp',7)
        pick=g.finish(rect)
        g=Lot('Ticket '+species)
        # Rounded nips at the top corners and a creased free edge.
        h=78
        rows=[]
        for j in range(8):
            z1=-h/2+j*h/7
            row=[]
            for i in range(15):
                cut=3 if j in (0,7) else 0
                xx=(i/14-.5)*(w-2*cut)+.78*sin(j*6.2+i*4.12)
                zz=z1+U(-.8,.8)
                if i==1 and j==0:zz+=4.75
                row.append((xx,0,zz))
            rows.append(row)
        m='paper' if k!=1 else 'lining'
        g.skin(rows,m,False)
        rear=[[(p[0],p[1]+.79,p[2]) for p in row] for row in rows]
        g.skin(rear,m,False,flip=True)
        for i in (0,-1):g.skin([rows[i],rear[i]],m,False)
        for side in (-1,1):
            path=[r[0 if side<0 else -1] for r in rows]
            g.tube(path,.58,'hemp',5)
        for h1 in [-33,9,34]:
            pts=[V((i*w*.057,-.466,h1+U(-.46,.52))) for i in range(-8,9)]
            pen_stroke(g,pts,1.17,'red' if k!=1 else 'blue',False)
        ink(g,species,-len(species)*8.47,13,17,-.534,thick=1.24,aspect=1.13)
        pencil(g,w,k)
        ink(g,amount,[-46,-48,-34][k],-28,32,-.84,thick=2.42,aspect=[.93,.92,.777][k])
        ink(g,'p',10,-20,20,-.581,aspect=.98)
        ink(g,'/lb',22,-28,14,-.529,aspect=.87)
        # Salt and ink at the corners the trader grips with damp fingers.
        paper_stains(g,-w*.436,-23+6*k,5.65,-.421,518+k)
        paper_stains(g,w*.416,3.3,4.36,-.429,818+k)
        for u in [-4,4]:
            g.orb((u,-1,8),(1.2,1,2.1),'tin',7,4)
        g.tube([(-4,-1.43,8),(4,-1.64,8)],.75,'tin',6)
        for v in g.v:
            bend=max(0,(abs(v.x)-w*.36+max(0,-v.z-18)*.6)/26)
            v.y+=.00063*v.x*v.x+.0012*v.x*v.z+1.1*sin(v.x*.07+v.z*.083)
            v.y-=bend*bend*(7.1 if (k==0)==(v.x<0) else 2.4)
            v.z+=bend*bend*(2.14 if v.x>0 else 1.13)
        ob=g.finish(rect,(x,y,z))
        ob.rotation_euler=tuple(map(radians,(pitch,roll,ang)))
        gust(ob,'Ticket '+species,w*.001,[.026,.023,.027][k],k*2)
        # The centre line is stapled to the pick. Preserve that attachment
        # while the pick bends slightly towards land during each gust.
        pick.shape_key_add(name='Stem')
        bow=pick.shape_key_add(name='Bent')
        pick.data.shape_keys.name=PRE+'Pick '+species
        bow.slider_min=-.3
        d=V((-.015,.005,-.001))*[.88,.57,1.12][k]
        for p in bow.data:
            t=min(1,max(0,(p.co.z-.006)/(z*.001-.028)))
            p.co+=Matrix.Rotation(-radians(ang),3,'Z')@d*t
        origin=ob.location.copy()
        for f,wind in [(1,.06),(18,-.02),(28,.08),(36,.27),(42,1),(49,.35),(54,.52),(62,.13),
                         (77,-.08),(89,.13),(96,.91),(101,.6),(108,.14),(114,.36),(120,.08)]:
            bow.value=wind;bow.keyframe_insert('value',frame=f+k)
            ob.location=origin+d*wind
            ob.rotation_euler.z=radians(ang+wind*(4.2-k*.68))
            ob.keyframe_insert('location',frame=f+k)
            ob.keyframe_insert('rotation_euler',frame=f+k,index=2)
        finish_anim(pick.data.shape_keys,'Bending pick '+species)
        finish_anim(ob,'Ticket nod '+species)
    g=Lot('Splintered spare')
    g.tube([(841,397,-22),(842,396,58),(836,397,72)],[3.9,3.1,.5],'hemp',6)
    g.tube([(842,396,49),(846,395,61)],[2,.4],'hemp')
    g.finish()

def fish_tags():
    rng(42)
    # Tie-on lot numbers: some over the lip, others buried in slush.
    spots=[(SHELL,215,33,-25,21,49),(SHELL,547,42,-18,-8,65),
           (SHELL,806,31,-22,11,53),(SHELL,302,83,-3,-24,69),
           (SHELL,313,516,28,46,85),(SHELL,85,142,31,21,68),
           (SHELL,842,322,23,-28,64),(FLAT,103,34,-23,32,54),
           (FLAT,335,39,-20,-16,61),(FLAT,403,335,29,18,74),
           (FLAT,82,476,21,-30,54),(FLAT,271,494,38,51,79)]
    for k,(rect,x,y,z,a,pitch) in enumerate(spots[:LABELS]):
        rng(702+k)
        # Fasten the tag's pierced end to the actual surveyed surface.
        phi=U(-11,11)
        mtx=frame((x,y,z),a,-pitch,phi)
        hole=mtx@V((13,0,0))
        dz=top(rect,hole.x,hole.y)+4.4-hole.z
        mtx.translation.z+=max(-26,min(19,dz))
        if k in (2,7):
            mtx.translation.z+=11.5 if k==2 else 10.6
        g=Lot('Cotton tie label',mtx)
        m='hemp' if k in (1,7) else C(['wax','paper','paper','wax'])
        # Longitudinal creases let the card flex with the strokes on it.
        rows=[]
        for u in range(-20,21,4):
            v=11-max(0,u-12)*.8125
            rows.append([(u,-.62,-v),(u,0,-v),(u,0,v),(u,-.62,v)])
        g.skin(rows,m,True,True,False)
        if k in (1,7):
            paper_stains(g,8,2,6.74,-.69,91+k)
            paper_stains(g,-14,-7,4,-.71,4+k)
        g.orb((13,-.9,0),(3.3,.65,3.3),'oxide',8,4)
        g.orb((13,-1.2,0),(2,.55,2),'ink',8,4)
        ink(g,str(17+k//3),-16,-6,13,-1.08,thick=1.12,aspect=1.16)
        g.tube([(13,-2,0),(16,-2,-6),(22,-3,-4),(24,2,0),(21,7,6),(13,7,1),(12,0,0)],.87,'hemp',5)
        for side in (-1,1):
            g.tube([(13+i*.67,-1.8+side*.66*cos(i*.77),side*.63*sin(i*.77)) for i in range(14)],.57,'hemp',5)
        g.tube([(22,-2,-4),(29,-1,-4),(35,5,-6),(47,14,-5)],[1.15,.82,.71,.33],'hemp',5)
        # A short end of the tie disappears into the ice.
        p=g.t@V((13,-1,0))
        g.t=Matrix.Identity(4)
        g.tube([p,p+V((4,3,4)),V((p.x+3,p.y+7,top(rect,p.x+3,p.y+7)-7))],[.94,1.19,.86],'hemp',5)
        label=g.finish(rect)
        if k in (2,5,7,10): tag_wind(label,mtx,k)

# Survey the food once. This also lets the fine scatter and strings follow any
# changes in the disposition of the catch in the second pass.
def survey():
    global SURFACE
    from mathutils.bvhtree import BVHTree
    SURFACE={}
    for rect in (SHELL,FLAT):
        vs=[]; fs=[]
        for o in COL.objects:
            if not o.data or o.name.startswith((PRE+'Ice chips',PRE+'Air caught',PRE+'Popping')): continue
            if (o.location.x<0)!=(rect==SHELL):continue
            off=(o.location-V(placed(rect,(0,0,0))))*1000
            n=len(vs)
            vs.extend(v.co*1000+off for v in o.data.vertices)
            fs.extend([i+n for i in f.vertices] for f in o.data.polygons)
        SURFACE[rect]=BVHTree.FromPolygons(vs,fs)

def top(rect,x,y):
    hit=SURFACE[rect].ray_cast((x,y,240),(0,0,-1))
    if hit[0] is None: return height(x,y,width(rect))
    return hit[0].z

def blanket(rect,points,offset=1,slope=.94):
    path=[V((x,y,top(rect,x,y)+offset)) for x,y in points]
    for p in (path,path[::-1]):
        for a,b in zip(p,p[1:]):
            b.z=max(b.z,a.z-slope*sqrt((b.x-a.x)**2+(b.y-a.y)**2))
    for j in range(2):
        path=[path[0]]+[p*.54+(a+b)*.23 for a,p,b in zip(path,path[1:],path[2:])]+[path[-1]]
    return path

WRACK_LAYOUT=[(SHELL,263,30,10),(SHELL,383,43,154),(SHELL,497,31,29),
              (SHELL,259,297,40),(SHELL,852,185,121),(SHELL,326,487,164),
              (SHELL,789,315,140),(SHELL,61,300,-42),
              (FLAT,101,49,11),(FLAT,279,32,172),(FLAT,390,297,72),
              (FLAT,52,408,58),(FLAT,330,544,-19)]
def wrack():
    rng(53)
    for k,(rect,x,y,a) in enumerate(WRACK_LAYOUT[:WRACK]):
        g=Lot('Bladder wrack')
        w=width(rect)
        def blade(x,y,a,length,forks):
            phase=U(0,6)
            pts=[]
            for i in range(19):
                t=i/18
                u=t*length; v=7*sin(8*t+phase)+4*sin(16*t+phase)
                xx=x+u*cos(a)-v*sin(a); yy=y+u*sin(a)+v*cos(a)
                if not (15<xx<w-15 and 19<yy<567): break
                pts.append((xx,yy))
            if len(pts)<4:return
            path=blanket(rect,pts,3.6,.82)
            rows=[]
            for i,p in enumerate(path):
                t=i/(len(path)-1); rad=U(3.4,5.7)*(.43+sin(t*2.87)**.7)
                side=V((-sin(a),cos(a),.74*sin(16*t+phase)))
                path[i]=p=p+V((0,0,2.4*sin(phase+t*11)))
                rows.append([p-side*rad,p+V((0,0,1.1)),p+side*(rad*1.1)])
            g.skin(rows,'weed',False)
            g.tube(path,1.02,'honey' if k%3==1 else 'weed',5)
            for i in range(4,len(path)-2,7):
                p=path[i]
                g.orb(p,(7.4,4.2,3.87),'weed' if i==4 else 'honey',8,5,a*180/pi)
            if forks:
                for i,s in ((6,-1),(11,1)):
                    if len(path)>i:
                        blade(path[i].x,path[i].y,a+s*U(.32,.91),length*U(.42,.69),False)
        blade(x,y,radians(a),U(91,157),True)
        g.finish(rect)

def twine():
    rng(56)
    spots=[(FLAT,359,347),(FLAT,356,429),(FLAT,329,475),
           (FLAT,340,449),(FLAT,270,452),(FLAT,269,487),
           (FLAT,224,51),(FLAT,254,57),(SHELL,350,363),
           (SHELL,743,314),(SHELL,780,319),(SHELL,359,349),
           (SHELL,114,519),(SHELL,530,63),(SHELL,540,70),
           (SHELL,779,520),(SHELL,571,121),(FLAT,138,65),(FLAT,350,341)]
    for k,(rect,x,y) in enumerate(spots[:CURLS]):
        g=Lot('Skein '+str(k))
        sx=U(23,54);sy=U(11,33);phase=U(0,6)
        pts=[]
        for i in range(41):
            t=i/40
            a=phase+t*U(5.98,6.09)
            xx=x+sx*cos(a)+13*t+8*sin(t*10)
            yy=y+sy*sin(a)+18*t+7*sin(18*t+phase)
            pts.append((xx,yy))
        path=blanket(rect,pts,2.8)
        m='hemp' if k not in (6,7,17,9) else 'blue'
        g.tube(path,1.37 if m=='hemp' else .98,m,6)
        if k%2==1:
            g.tube([p+V((1.06*cos(2*j),.9*sin(2*j),.83*cos(2*j))) for j,p in enumerate(path)],.42,'wax',4)
        for i in [0,-1]:
            for _ in range(3):
                p=path[i]
                g.tube([p,p+V((U(-5,5),U(-4,4),1.8)),p+V((U(-9,9),U(-7,7),1.2))],[.48,.37,.09],'hemp',4)
        g.finish(rect)

def grass():
    rng(57)
    for k in range(GRASS):
        g=Lot('Packing straw')
        rect,x,y,a=C(WRACK_LAYOUT)
        x=max(47,min(width(rect)-48,x+U(-44,44)))
        y=max(45,min(526,y+U(-40,40)))
        a=radians(a)+U(-.54,.54)
        pts=[]
        for j in range(17):
            t=j/16
            xx=x+102*t*cos(a)+4*sin(t*7.4); yy=y+102*t*sin(a)
            if not (10<xx<width(rect)-10 and 10<yy<569):break
            pts.append((xx,yy))
        path=blanket(rect,pts,3.5)
        for j,p in enumerate(path): p.z+=2.7*sin(j*.47)
        g.tube(path,[U(.9,1.9) if j<len(path)-1 else .32 for j in range(len(path))],C(['hemp','honey','wax']),4,.37)
        g.finish(rect)

def scatter():
    rng(58)
    for rect in [SHELL,FLAT]:
        w=width(rect)
        g=Lot('Shell chips and grit')
        def amount(n):return round(n*.62) if rect==SHELL else n-round(n*.62)
        def place(rim=False):
            x=U(27,w-29); y=U(25,554)
            if rim:
                if R.random()<.63:y=U(20,72)
                elif R.random()<.5:x=U(18,44)
                else:x=w-U(18,54)
            return x,y,top(rect,x,y)
        for i in range(amount(SHELL_CRUMBS)):
            x,y,z=place(True)
            s=U(1,5.8)
            g.tube([(x-1,y,z-.5),(x+2,y,z+1.7),(x+s,y-.4,z+3.1)],[.79,s,s*.26],C(['chalk','joint','indigo','plum','pearl']),5,.67)
        for i in range(amount(FLECKS)):
            x,y,z=place(True)
            g.tube([(x,y,z-.69),(x+2,y+1,z+1.87),(x+U(5,11),y+U(-2,3),z+1.6)],[2,3,U(2,4)],'wax',4,.181)
        for n in [GRIT,SALT]:
            for i in range(amount(n)):
                x,y,z=place(True)
                for attempt in range(7):
                    if z<13:break
                    x,y,z=place(True)
                for j in range(R.randint(6,14)):
                    xx=x+U(-6,6); yy=y+U(-5,5)
                    if j%2==1:xx=x+U(-11,11)
                    s=U(.63,2.5)
                    m=C(['ink','oxide','pine','horn','umber']) if n==GRIT else 'salt'
                    stud(rect,(xx,yy,top(rect,xx,yy)+.67*s),(s,s*.94,s*.91),m)
        g.finish(rect)
        for i in range(amount(DROPS)):
            x,y,z=place(i%4==1)
            s=U(1.21,3.73)
            stud(rect,(x,y,z+.26*s),(s,U(.72,1.22)*s,s*.87),'water')

HOLLOWS={900:[(241,56,26),(65,231,32),(306,307,38),(507,54,24),
              (857,262,20),(435,527,26)],460:[(198,53,36),(398,147,30),(93,477,31)]}
def dirty_ice():
    rng(61)
    for rect in (SHELL,FLAT):
        g=Lot('Briny thaw pockets')
        w=width(rect)
        for x,y,r in HOLLOWS[w]:
            z=height(x,y,w)+(6 if y<115 else 0)
            g.orb((x,y,z+7),(r*.82,r*.74,5.4),'fin',13,7)
            g.orb((x,y,z+11),(r*.79,r*.72,3.3),'water',16,6)
            for i in range(19):
                a=U(0,tau); t=U(.26,.85)
                g.orb((x+r*t*cos(a),y+r*t*sin(a),z+13.05),(U(1,3),U(1,2),1.68),C(['shell','ink','weed','hemp','water']),6,4)
        g.finish(rect)

def runoff():
    rng(62)
    # Animate both the water's rough normal and the swelling capillary waves.
    m=surf('trickle',(.537,.649,.66),None,rough=.117,coat=.62,bump=0,trans=.87)
    nt=m.node_tree; N=nt.nodes.new; L=nt.links.new
    v=N('ShaderNodeVectorMath'); v.operation='ADD'
    L(N('ShaderNodeNewGeometry').outputs['Position'],v.inputs[0])
    for t in (1,120):
        v.inputs[1].default_value=(0,.0033*t,.0021*t)
        v.inputs[1].keyframe_insert('default_value',frame=t)
    finish_anim(nt,'Runoff glints')
    field=craft._noise(nt,107,2,coords=v.outputs[0]).outputs[0]
    b=N('ShaderNodeBump'); b.inputs['Strength'].default_value=.31;b.inputs['Distance'].default_value=.0011
    L(field,b.inputs['Height'])
    bs=craft.principled(m)
    L(b.outputs[0],bs.inputs['Normal']); L(b.outputs[0],bs.inputs['Coat Normal'])
    # Keep the wood visible through a wet glaze. Much of each runnel is
    # pinched off by ice, and only a little of the water comes over the lip.
    clear=N('ShaderNodeBsdfTransparent')
    mix=N('ShaderNodeMixShader')
    mix.inputs[0].default_value=.38
    L(bs.outputs[0],mix.inputs[1]);L(clear.outputs[0],mix.inputs[2])
    L(mix.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
    for fc in nt.animation_data.action.fcurves:
        for key in fc.keyframe_points: key.interpolation='LINEAR'
    for k,(rect,x0,y0,down) in enumerate([(SHELL,225,168,58),(SHELL,555,246,16),(SHELL,385,126,0),
                                  (SHELL,832,173,34),(FLAT,176,129,0),(FLAT,284,128,63),(FLAT,404,169,9)]):
        w=width(rect)
        g=Lot('Ice runnel')
        pts=[]
        for j in range(30):
            t=j/29; x=x0+12*sin(t*7+k)+4*sin(19*t-2*k)
            y=y0*(1-t)+24*t
            pts.append((x,y,max(-48,height(x,y,w)+3.4)))
        x=pts[-1][0];z=rim(x,w)
        if down:
            pts.extend([(x,17,z+3.4),(x+1,10,z+3.6),(x,6,z+2.8),(x+.64,4.9,z+.2)])
            for j in range(1,13):
                t=j/12
                xx=x+(sin(5.4*t+k)*5+1.44*sin(j*1.46+k)+1.23*cos(j*.84))*t**.6
                pts.append((xx,facing(xx)-1.18+.56*sin(t*9),max(-114,z-1.77-down*t)))
            # Broken edge droplets beside the long rivulet
            for j,p in enumerate(pts[34:]):
                if j%2==1:
                    r=U(.68,1.83)
                    xx=p[0]+U(-7,7)
                    g.orb((xx,facing(xx)-.58,p[2]+1.1),(r,r*.88,r*1.21),'water',8,5)
            if down<56:
                g.orb(pts[-1],(2.96,1.93,4.18),'water',10,7)
        else: pts.extend([(x,19,z+1),(x,16,z-5)])
        radii=[]
        for i,p in enumerate(pts):
            if i<=32:radii.append(U(2.5,5.6))
            elif i<36:radii.append(U(1.87,2.66))
            else:radii.append(U(.87,1.86))
        g.tube(pts,radii,'trickle',9,.54)
        g.finish(rect)
        for j in range(2):
            g=Lot('Creeping beads')
            g.orb((0,0,0),(2.58,3.34,2.4),'water',10,6)
            o=g.finish(rect)
            f0=-R.randint(1,29)+24*j
            period=U(.91,1.7)
            for i,p in enumerate(pts):
                pos=V(p)
                if i<32:pos.z+=radii[i]*.46
                else:pos.y-=.54
                o.location=placed(rect,pos)
                v=min(1,i/3,(len(pts)-i-1)/3)+.001
                o.scale=(v,v if i<32 else v*.56,v if i<32 else v*1.65)
                o.keyframe_insert('location',frame=f0+i*period)
                o.keyframe_insert('scale',frame=f0+i*period)
            finish_anim(o,'Bead %d.%d'%(k,j))
            for fc in o.animation_data.action.fcurves:
                for key in fc.keyframe_points:key.interpolation='LINEAR'
                fc.modifiers.new('CYCLES')

def tidemarks(rect):
    """A series of stains around old screws and runoff tongues. Die away
    along grain lines and collect at the bottom of the box."""
    rng(77+width(rect))
    if 'darkoak' not in MAT:
        surf('darkoak',(.016,.012,.009),(.121,.063,.033),95,.22,.28,.35)
        surf('dampblue',(.008,.019,.023),(.023,.113,.128),93,.234,.42,.41)
    w=width(rect);g=Lot('Wet footing')
    for kind,x in enumerate([16,43,w*.51,w-42,w-16]+([234,569,827] if w>500 else [275,411])):
        h=-69 if kind<5 else rim(x,w)-2
        ln=U(15,48) if kind<5 else U(39,70)
        shade='darkoak' if w>500 else 'dampblue'
        for j in range(11):
            l=min(ln*U(.42,1.06),h+117)
            row=[];offset=U(-5.1,5.1); s=U(-3,3)
            for i in range(7):
                t=i/6
                xx=x+offset+s*t+sin(t*7.83+kind)*1.12
                r=U(.39,1.16)*(1.07-t); y=facing(xx)-.21
                z=h-l*t
                row.append([(xx-r,y,z),(xx+r,y,z)])
            g.skin(row,C([shade,shade,'oxide']) if kind<5 else shade,False)
    for j in range(69):
        x=U(13,w-32);d=U(3,35)
        row=[]
        for i in range(8):
            xx=x+d*i/7
            y=facing(xx)-.16
            z=-117+U(.1,4.71)*sin(pi*i/7)
            row.append([(xx,y,-118),(xx,y,z)])
        g.skin(row,shade,False)
    g.finish(rect)

# Damp edges and soft gusts --------------------------------------------------
def waft(ob,name,delta,delay):
    ob.shape_key_add(name='Rest')
    key=ob.shape_key_add(name='Curl')
    ob.data.shape_keys.name=PRE+name
    for p in key.data:
        x,y,z=p.co*1000
        p.co+=V(delta(x,y,z))*.001
    for f,t in ((1,.01),(13,.1),(27,.019),(35,.12),(39,.66),(42,.53),(45,.96),
                (48,.35),(52,.24),(55,.44),(62,.02),(71,.16),(77,.019),(88,.09),
                (92,.32),(97,1),(100,.61),(104,.24),(107,.43),(111,.08),(120,.03)):
        key.value=t;key.keyframe_insert('value',frame=f+delay)
    finish_anim(ob.data.shape_keys,name)

def liner_wind(ob,w):
    def delta(x,y,z):
        if y>5.1 or z>-49:return (0,0,0)
        v=min(1,max(0,(-z-49)/38))
        lift=(.5+.5*cos(.068*x+.066*z))*.7+.3
        return (-v*lift*9.5,-v*lift*.82,v**1.3*lift*8.35)
    waft(ob,'Stirred paper '+str(w),delta,0 if w>500 else 4)

def tag_wind(ob,mtx,n):
    inv=mtx.inverted()
    def delta(x,y,z):
        u,v,h=inv@V((x,y,z))
        a=max(0,min(1,(10-u)/29))**1.47
        return (-a*(3.1+h*.106),a*2.9,a*(7.1+h*.24))
    waft(ob,'Fluttering lot '+str(n),delta,n%3)

def wet_glass():
    # The very thin surface beads transmit the lamp through to the food.
    m=surf('meniscus',(.921,.957,.963),None,rough=.082,coat=.27,bump=.042,trans=.985)
    nt=m.node_tree
    N,L=nt.nodes.new,nt.links.new
    transparent=N('ShaderNodeBsdfTransparent')
    bs=craft.principled(m); path=N('ShaderNodeLightPath')
    mix=N('ShaderNodeMixShader')
    L(path.outputs['Is Shadow Ray'],mix.inputs[0])
    L(bs.outputs[0],mix.inputs[1]);L(transparent.outputs[0],mix.inputs[2])
    L(mix.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])

def dew():
    rng(75)
    # Broken films at the raised points of the food. Use a local tangent frame
    # so a bead sits on a sloping cheek instead of crossing through it.
    for rect,n in ((SHELL,DEW_SHELL),(FLAT,DEW_FLAT)):
        g=Lot('Melt beads in the light')
        for i in range(n):
            for j in range(35):
                x=U(46,width(rect)-46)
                y=U(55,476)
                hit,normal,_,_=SURFACE[rect].ray_cast((x,y,200),(0,0,-1))
                if hit is not None and 19<hit.z<98 and abs(normal.z)>.52:break
            if hit is None: continue
            if normal.z<0:normal=-normal
            tang=V((0,-1,0)).cross(normal).normalized()
            other=normal.cross(tang)
            r=U(.87,3.13)
            h=U(.68,1.04)
            rings=[]
            for rad,z in ((.87,-.44),(1,.17),(.77,.57),(.46,.83),(.07,.94)):
                rings.append([hit+r*(normal*z*h+tang*cos(tau*j/9)*rad+other*sin(tau*j/9)*rad*1.15) for j in range(9)])
            g.skin(rings,'meniscus',True,True)
        g.finish(rect)
    # Coalescing tears follow separate downhill paths across the shell and
    # front fish. Slight delays where the surface levels off.
    for i,(rect,x,y,dx,dy,start,end) in enumerate([
            (SHELL,394,164,-26,-40,11,62),(SHELL,473,161,23,-24,59,108),
            (FLAT,291,131,-26,-41,21,88),(FLAT,192,312,-31,-35,65,106)]):
        samples=[]
        for j in range(24):
            t=j/23; a=x+t*dx+1.38*sin(t*8);b=y+t*dy
            z=top(rect,a,b)
            samples.append(V((a,b,z+1)))
        # Stop if the path meets an overlapping leg, a whisker or a fin.
        line=[samples[0]]
        for p in samples[1:]:
            if p.z>line[-1].z+2.4 or line[-1].z>p.z+6.1: break
            line.append(p)
        if len(line)<4:continue
        g=Lot('Slow dew')
        g.orb((0,0,0),(2.77,3.21,2.24),'meniscus',12,7)
        o=g.finish(rect)
        for j,p in enumerate(line):
            t=j/(len(line)-1)
            f=start+(end-start)*t**.71
            o.location=placed(rect,p)
            o.keyframe_insert('location',frame=f)
            s=.17+min(1,.92*t+.6,9*(1-t))
            o.scale=(s,s,s)
            o.keyframe_insert('scale',frame=f)
        finish_anim(o,'Rolling dew '+str(i))

# Scraped-back slots where a slat shows through the thaw. The thin clear
# pool is inset between ice banks and closes against the wood at the bottom.
THAW={900:((190,36),(299,34),(569,43),(843,28)),460:((165,31),(277,26))}
def exposed(x,y,w):
    if y>97:return 0
    return max((max(0,1-((x-c)/r)**2-((y-29)/36)**2) for c,r in THAW[w]),default=0)

def wet_slots(rect):
    rng(125+width(rect))
    g=Lot('Wet timber at the throat')
    w=width(rect)
    for x,r in THAW[w]:
        g.box((x,36.5,-55.8),(r*2.28,31,11.9),'darkoak' if w==900 else 'dampblue')
        # Wet fibre and a few slivers from the broken end of the slat.
        for j in range(6):
            y=U(22,46); off=U(-8,7)
            g.tube([(x-r*.79,y,-49.92),(x+off,y+.71,-49.27),(x+r*.69,y,-49.81)],
                   [.22,U(.46,1.06),.21],C(['hemp','pine','horn']),5,.67)
        rows=[]
        for i in range(16):
            u=i/15*2-1
            xx=x+u*r
            rows.append([(xx,y,-48.52+1.45*u**6+(.93 if y in (21,46) else 0)+U(-.12,.12)) for y in (21,23,26,31,38,44,46)])
        g.skin(rows,'meniscus',False)
        for i in range(15):
            u=U(-r*.85,r*.85);rr=U(.54,1.51)
            g.orb((x+u,U(22,36),-48.1),(rr,rr,rr*.79),'meniscus',6,4)
    g.finish(rect)

def repair():
    # A scrap of galvanised sheet splinted across a crack on the large box.
    # One missing screw and a stranded tie passed through the empty hole.
    rng(775)
    g=Lot('Folded corner strap')
    x=497
    rows=[]
    for i in range(15):
        xx=x+i*3.14
        h=rim(xx,900)+3.3
        rows.append([(xx,32,h-18),(xx,24,h+.91),(xx,9,h+1.26),(xx,5,h-.86),
                     (xx,facing(xx)-1.28,h-7.3),(xx,facing(xx)-1.1,-87),
                     (xx,facing(xx)-1.46,-111+1.1*sin(i*1.72))])
    g.skin(rows,lambda j,i:'oxide' if (i in (0,5) and j%4==0) else 'tin',False)
    for line in [rows[0],rows[-1]]:
        g.tube(line,.83,'tin',6)
    for j,(xx,zz) in enumerate([(505,-66),(531,-63),(504,-98),(531,-92)]):
        y=facing(xx)-1.25
        g.orb((xx,y,zz),(6.6,1.27,6.55),'oxide',12,5)
        g.orb((xx,y-1,zz),(3.6,1.45,3.6),'tin' if j<3 else 'horn',12,5)
        if j==3:
            g.tube([(xx,y-1.2,zz),(534,3,-91),(539,2.7,-85),(544,2.6,-85),(547,3,-87),(548,6.8,-93)],.97,'tin',6)
        else:
            g.tube([(xx-1.3,y-2.55,zz-1.46),(xx+1.26,y-2.55,zz+1.41)],.58,'ink',4)
    g.finish(SHELL)

def docket():
    # The corner of yesterday's auction slip is still stuck to blue paint.
    rng(793)
    g=Lot('Remnant of weigh slip')
    rows=[]
    for i in range(27):
        x=-41+82*i/26
        loss=(max(0,x-20)*.68 if x>22 else 0)+U(-.65,1.33)
        rows.append([(x,0,-17.1+loss),(x,0,-2),(x,0,7),(x,0,16.71+U(-1,1))])
    g.skin(rows,'saltprint',False,sm=False)
    for j in range(3):
        z=14-j*12
        g.tube([(-39,0,z),(-20,0,z),(6,0,z),(24,0,z),(38,0,z)],.51,'red' if j==0 else 'oxide',4)
    for j in range(3):
        x=-35+j*22
        g.tube([(x,-.41,-11),(x,-.41,12)],.27,'oxide',4)
    ink(g,'19/11',-24,-7,16,-.59,'stencil',1.11,.83)
    g.tube([(-13,-.59,13),(-6,-.58,13)],.81,'tin',6)
    for p in g.v:
        x=p.x
        p.x+=344
        p.z+=-86+.084*x
        p.y+=facing(p.x)-.62-.24*sin(.39*x)*sin(.11*p.z)-2.1*max(0,(x-23)/18)**3
    g.finish(FLAT)

def paper_stains(g,x,z,s,y,rand):
    """A faint, feathered tide line from a drop soaking into pulp."""
    ring=[]
    rr=Random(rand)
    for i in range(24):
        a=tau*i/24
        radius=s*rr.uniform(.84,1.02)
        ring.append((x+radius*cos(a),y,z+radius*.66*sin(a)))
    g.skin([ring,[(x+.82*(u-x),y,z+.83*(v-z)) for u,y,v in ring]],'tea',True,sm=False)
    for j in range(5):
        a=rr.uniform(0,tau)
        cx=x+.82*s*cos(a);cz=z+.52*s*sin(a)
        r=rr.uniform(.28,.93)
        g.orb((cx,y,cz),(r,.049,r*.83),'tea',6,3)

def thumbprints():
    m=surf('tea',(.062,.033,.012),(.175,.067,.018),107,.55,.031,.15)
    nt=m.node_tree
    N,L=nt.nodes.new,nt.links.new
    bs=craft.principled(m)
    mix=N('ShaderNodeMixShader');mix.inputs[0].default_value=.66
    L(bs.outputs[0],mix.inputs[1]);L(N('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[2])
    L(mix.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])

def wire_repair(rect):
    """Fine stranded bailing wire at the skinned end of the board. Short
    slivers, a little salt bloom at the ironwork, and beads under the lip."""
    w=width(rect)
    rng(893+w)
    g=Lot('Clinched return')
    x=w-29 if w>500 else 38
    # Two staples hold a length of wire looped round the end fitting.
    for side in (-1,1):
        xx=x+side*6
        z=-83+side*2
        g.tube([(xx,8,z+3),(xx,4,z+3),(xx,3.1,z+2),(xx,3,z-2),(xx,4,z-3),(xx,8,z-3)],1.23,'tin',7)
        for h in [z+3,z-3]:
            g.orb((xx,facing(xx)-.7,h),(2.17,1.42,2.51),'oxide',8,4)
        g.tube([(xx,3.1,z),(xx+1,3.3,z+7),(xx+2,4,z+14),(xx+4,5,z+27),(xx+4,9,z+38)],.74,'tin',6)
    for s in (-1,1):
        pts=[(x+6*t/10,4+.8*s*cos(t*1.21),-83+.74*s*sin(t*1.21)+2*t/10) for t in range(-10,11)]
        g.tube(pts,.66,'oxide' if s<0 else 'tin',6)
    # Small perched water lenses and a second generation of raised splinters.
    for i in range(RAIL_DROPS[int(rect==FLAT)]):
        xx=U(31,w-25);yy=facing(xx)
        z=rim(xx,w)-U(2.9,13) if i%3 else U(-108,rim(xx,w)-3)
        r=U(.61,1.83)
        g.orb((xx,yy-.35,z),(r,r*.86,r*U(1.08,2.47)),'meniscus',8,4)
    for i in range(18):
        xx=x+U(-11,11);z=U(-112,-74)
        s=U(.48,1.44)
        g.orb((xx,facing(xx)-.92,z),(s,s*.89,s*.76),'salt',6,3)
    for i in range(11):
        xx=U(34,w-52);z=rim(xx,w)-2.4
        d=U(3,15)
        g.tube([(xx,8,z),(xx+2,7,z+2),(xx+d,6.4,z+U(2.6,7.3))],[1.35,1.04,.14],'pine' if i%4 else 'hemp',5,.69)
    g.finish(rect)



def seam_beads():
    """At the rail facing CATCH, a broken meniscus and clumps of tiny
    trapped bubbles cling to the front of the frost. Use the liner survey."""
    rng(581)
    g=Lot('Frosted seam lenses')
    for x,y in [(10,350),(13,374),(22,383),(17,427),(10,441),(18,447),(21,459),(9,412)]:
        path=[]
        for i in range(13):
            xx=x+1.14*sin(i*.607)
            yy=y+i*1.78
            path.append((xx,yy,top(FLAT,xx,yy)+.056))
        g.tube(path,[U(.63,1.86)*(.12+sin(j*pi/12)) for j in range(13)],'meniscus',7,.69)
        for j in range(19):
            xx=x+U(-3.6,4.7); yy=y+U(-8,14)
            h=top(FLAT,xx,yy)
            rad=U(.27,1.19)
            stud(FLAT,(xx,yy,h+.19*rad),(rad,rad,rad*.96),'meniscus' if j%8 else 'salt')
    g.finish(FLAT)

# Small companions of the dredge. Each mould is drawn in millimetres. Keep
# the point order stable and choose the variant, roll and size explicitly.
def stud(rect,p,d,key,angle=(0,0,0)):
    GRAINS.setdefault(key,[]).append((placed(rect,p),tuple(d),tuple(angle)))

def moulds():
    src=bpy.data.collections.new(PRE+'Dredge moulds')
    COL.children.link(src)
    pt=[]; scale=[]; rot=[]; idx=[]
    for i,key in enumerate(sorted(GRAINS)):
        g=Lot('Mould %02d '%i+key)
        if key.startswith('whelk'): whelk(g,key[-1]=='1')
        elif key.startswith('cockle'): cockle(g,key[-1]=='1')
        elif key.startswith('gape'): gaper(g,key[-1]=='1')
        elif key.startswith('shut'): gaper(g,key[-1]=='1',True)
        elif key=='cone': fouling(g,V((0,0,0)),1.0)
        elif key=='spall':
            g.skin([[(1,.2,0),(-.5,.71,-.2),(-.84,-.37,.2),(.53,-.71,.1)],
                    [(.6,.31,.3),(-.2,.45,.4),(-.4,-.2,.55),(.3,-.62,.26)]],'crumb',True,True,False)
        else:
            g.orb((0,0,0),(1,1,1),key,10 if key in ('water','meniscus') else 7,6 if key in ('water','meniscus') else 4)
        ob=g.finish(SHELL,(410,224,-80))
        COL.objects.unlink(ob)
        src.objects.link(ob)
        for pos,d,e in GRAINS[key]:
            pt.append(pos); scale.append(d); rot.append(e); idx.append(i)
    src.hide_render=True;src.hide_viewport=True
    name=PRE+'Beach gravel and epifauna'
    me=bpy.data.meshes.new(name)
    me.from_pydata(pt,[],[])
    ob=obj('Dredge',me)
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):ng.interface.new_socket('Geometry',in_out=io,socket_type='NodeSocketGeometry')
    N,L=ng.nodes.new,ng.links.new
    gi,go=N('NodeGroupInput'),N('NodeGroupOutput')
    inst=N('GeometryNodeInstanceOnPoints');info=N('GeometryNodeCollectionInfo')
    info.inputs['Collection'].default_value=src
    info.inputs['Separate Children'].default_value=info.inputs['Reset Children'].default_value=True
    inst.inputs['Pick Instance'].default_value=True
    L(gi.outputs[0],inst.inputs['Points']);L(info.outputs[0],inst.inputs['Instance'])
    for socket,kind,val in [('Scale','FLOAT_VECTOR',scale),('Rotation','FLOAT_VECTOR',rot),('Instance Index','INT',idx)]:
        k=PRE+socket
        a=me.attributes.new(k,kind,'POINT')
        if kind=='INT': a.data.foreach_set('value',val)
        else:a.data.foreach_set('vector',[x for v in val for x in v])
        r=N('GeometryNodeInputNamedAttribute');r.data_type=kind;r.inputs['Name'].default_value=k
        L(r.outputs[0],inst.inputs[socket])
    L(inst.outputs[0],go.inputs[0])
    ob.modifiers.new(name,'NODES').node_group=ng

def whelk(g,pale):
    # Spiralling conch with knuckled shoulders, a broad last whorl and
    # a rolled, deep ochre mouth. Apex points along the local Y axis.
    rows=[]
    for j in range(129):
        t=j/128
        a=-4.2*tau*(1-t)+.49
        k=exp(-2.63*(1-t)); y=19-24*t**1.75
        r=(6.58+.317*cos(13*a))*k
        row=[]
        for i in range(20):
            b=i*tau/20
            rr=r+k*(6.89+.24*cos(7*b)+.37*sin(13*a))*cos(b)
            row.append((rr*cos(a),y+9.64*k*sin(b)-1.24*k*cos(2*b),rr*sin(a)))
        rows.append(row)
    def coat(j,i):
        if i in (2,3,8,17) or j%11==3:return 'chalk' if pale else 'honey'
        return ('wax' if pale else 'byssus') if j%6 else 'cast'
    g.skin(rows,coat,True,False)
    mouth=rows[-1]
    center=sum(map(V,mouth),V())/20
    g.skin([mouth,[center.lerp(V(p),.82) for p in mouth],
            [center.lerp(V(p),.75)+V((1,0,-4.2)) for p in mouth]],
           lambda j,i:'pearl' if j==0 else 'horn',True,True)
    g.tube(mouth+mouth[:1],.77,'cockle',6)

def cockle(g,pink):
    # Eighteen radiating ribs terminate in a serrate interlocking edge.
    for side in (1,-1):
        rows=[]
        for t in (.01,.17,.33,.45,.51,.69,.82,.865,.943,1):
            row=[]
            for j in range(73):
                a=(j/72-.5)*pi
                rib=cos(a*36)
                u=max(.0001,cos(a))
                r=(32*u**.73+.81*rib+.55*sin(8*a)+.74*cos(a*18+1.7*t)+.29*sin(73*a))*t
                row.append((r*sin(a),15-r*u,side*(.29+(11.4*sin(t*pi)**.67+1.24*t*rib+.34*sin(65*t+2*a)+.2*cos(a*41-t*36))*u**.58)))
            rows.append(row)
        def hue(j,i):
            if j in (3,8) and (i%9!=3 or j==8):return 'chalk' if j==8 else 'cockle'
            if j==6 and i%13>6:return 'joint' if pink else 'meat'
            if i%4 in (1,2):return 'cockle' if pink else 'cast'
            return ('cockle' if pink else 'chalk') if (i//4)%5 else 'cast'
        g.skin(rows,hue,False,flip=side>0)
        g.tube(rows[-1],.62,'chalk',4,cap=False)

def gaper(g,blue,shut=False):
    # Underside of a shell with the hinge still attached, orange foot
    # exposed, chalky growth arcs just showing through the black skin.
    for side in (-1,1):
        rings=[]
        for t in (.01,.21,.4,.54,.66,.71,.82,.85,.93,.966,1):
            row=[]
            for j in range(28):
                a=tau*j/28
                x=12.1*t*sin(a)*(1+.34*cos(a))
                y=23-23*t*(1+cos(a))
                z=side*(9.2*t**.47*(1-t**2)**.72*(1+.34*cos(a))+.8+.45*t*sin(a*4)+.19*sin(54*t+3*a))
                if side==1 and not shut:z+=(23-y)*.48
                row.append(V((x,y,z)))
            rings.append(row)
        def coat(j,i):
            if j==9:return 'lip' if i%7 else 'horn'
            if j in (4,6):return 'navy' if blue else 'indigo'
            return 'mussel' if blue else 'navy'
        g.skin(rings,coat,True,False,flip=side>0)
        if not shut:g.skin([[p-V((0,0,side*1.3)) for p in ring] for ring in rings[::2]],'pearl',True,False,flip=side<0)
        g.tube(rings[-1]+rings[-1][:1],.85,'navy',5)
        if side>0:
            for k,line in enumerate([rings[4],rings[6],rings[8]]):
                g.tube(line[1:8],[.11,.21,.28,.26,.36,.21,.12],'lip' if k!=1 else 'byssus',4,cap=False)
    if shut:return
    g.orb((-.8,-3,1.1),(8.6,15,6),'saffron',14,6,2)
    g.tube([(-6,7,2),(-6,-5,4),(-5,-13,3),(2,-16,3),(6,-8,3)],[1,1.6,2.1,1.7,.7],'mantle',6)

def dredge():
    rng(1111)
    # A handful caught against the side slat at the left of the plaice.
    # Looser ones continue around the back wall of the same box.
    smalls=[
        (29,343,-13,'whelk1',-34,22,5,.91),(27,373,-9,'cockle0',26,-15,23,1.02),
        (25,405,-12,'gape0',-7,11,-20,.96),(48,426,0,'whelk0',41,27,-13,1.03),
        (23,449,-14,'cockle1',-21,14,-24,.96),(55,462,8,'cockle0',17,-22,-13,1.04),
        (29,483,-9,'whelk1',-13,21,37,1.12),(69,493,13,'gape1',38,17,4,1.12),
        (113,467,8,'whelk0',76,17,49,1.06),(111,508,13,'cockle1',-58,-4,23,1.19),
        (35,529,-10,'cockle0',43,28,9,.99),(78,540,-3,'whelk0',-122,9,16,.93),
        (164,517,9,'gape0',-28,6,-19,1.08),(149,542,-3,'cockle1',130,26,8,.9),
        (207,542,-4,'cockle0',65,-14,24,.91),(176,480,13,'whelk1',26,6,3,1.04)]
    for x,y,z,key,yaw,pitch,roll,s in smalls:
        stud(FLAT,(x,y,z),(s,s*U(.94,1.06),s*U(.88,1.08)),key,frame((0,0,0),yaw,pitch,roll).to_euler())
    # Discards rolled down from the main lots. Rest one lip in the slush.
    for x,y,key,yaw,pitch,roll,s in [(98,93,'gape1',13,0,-5,1.16),(174,188,'gape0',-28,4,-8,1.13),
                (41,128,'whelk0',48,-19,28,.91),(52,81,'cockle0',-26,11,15,.89),
                (59,103,'whelk1',-8,-7,17,.74),(258,33,'cockle1',87,7,10,1.1),
                (288,55,'whelk0',63,23,17,.96),(610,76,'whelk1',21,-23,25,1.05),
                (624,42,'cockle0',-34,14,-5,1.11),(864,80,'whelk0',-51,-8,-19,1.06),
                (541,57,'cockle1',21,19,22,.73),(334,317,'gape1',35,5,2,1.18)]:
        z=top(SHELL,x,y)+(4 if 'gape' in key else 6)
        stud(SHELL,(x,y,z),(s,s*U(.92,1.14),s),key,frame((0,0,0),yaw,pitch,roll).to_euler())
    # Clumps of gravel and broken shell on the rim of the hollows.
    for rect in (SHELL,FLAT):
        for x,y,rad in HOLLOWS[width(rect)]:
            for j in range(27):
                a=U(0,tau);r=rad*U(.48,1.03)
                xx=x+r*cos(a); yy=y+.61*r*sin(a)
                z=top(rect,xx,yy)
                if z>10:continue
                size=U(1.4,6.7)
                stud(rect,(xx,yy,z+size*.39),(size,size*U(.6,1.48),size*U(.6,1.29)),
                     C(['crumb','spall','horn','cast','spall']),(U(0,1),U(0,1),a))
    # Acorn barnacles collect in colonies. Ray cast onto the actual
    # tilted surface of the upper valves, the crab and the two claws.
    for cx,cy,r,n in [(94,147,7,5),(157,139,10,7),(90,210,7,4),(83,69,6,5),
                      (161,255,8,3),(213,106,6,3),(66,254,6,4),(118,173,4,3),
                      (388,164,12,8),(398,172,9,5),(459,205,8,5),(377,64,9,7),
                      (557,119,8,6),(418,151,5,2),(200,374,8,3),(263,342,7,3)]:
        for j in range(n):
            x=cx+U(-r,r);y=cy+U(-r,r)
            p,norm,_,_=SURFACE[SHELL].ray_cast((x,y,176),(0,0,-1))
            if p is None or p.z<3:continue
            if norm.z<0:norm=-norm
            a=norm.to_track_quat('Z','Y').to_euler()
            s=U(1.63,5.39)
            stud(SHELL,p,(s,s*U(.85,1.14),s*U(.68,1.32)),'cone',a)
    # Small clustered flakes, water and sand at the front of the two lots.
    for rect,x,y in [(SHELL,83,31),(SHELL,238,41),(SHELL,311,58),(SHELL,392,41),
                 (SHELL,548,34),(SHELL,644,57),(SHELL,819,34),(SHELL,857,57),
                 (FLAT,54,48),(FLAT,155,39),(FLAT,328,39),(FLAT,396,81),
                 (FLAT,14,382),(FLAT,16,436)]:
        for j in range(23):
            a=U(0,tau);r=U(.5,18)
            xx=max(9,x+r*cos(a)); yy=y+.59*r*sin(a)
            s=U(.62,3.51)
            stud(rect,(xx,yy,top(rect,xx,yy)+s*.49),(s,s*U(.71,1.1),s*U(.59,1.14)),
                 C(['horn','cast','crumb','meniscus','spall','spall']),(0,U(0,.71),a))

def soften_ice():
    # Tint with entrained air. Through the clear centres one sees the darker
    # snow bed. A travelling thin film breaks the glint at the rounded edges.
    for k,dense,clr,basecoat in (('ice',.68,(.344,.542,.626),.24),
                      ('rime',.48,(.381,.537,.615),.19),
                      ('glass',.81,(.409,.61,.71),.32),
                      ('slush',.21,(.231,.344,.398),.33)):
        m=MAT[k];nt=m.node_tree;bs=craft.principled(m);I=bs.inputs
        N,L=nt.nodes.new,nt.links.new
        pos=N('ShaderNodeNewGeometry').outputs['Position']
        f=craft._noise(nt,77,2.8,coords=pos).outputs[0]
        air=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',f,.342),2.31,clamp=True)
        L(craft._mix_color(nt,air,clr,(.749,.848,.874)),I['Base Color'])
        L(craft._math(nt,'SUBTRACT',dense+.091,craft._math(nt,'MULTIPLY',.335,air)),I['Transmission Weight'])
        L(craft._math(nt,'ADD',.076 if k!='slush' else .175,craft._math(nt,'MULTIPLY',air,.252)),I['Roughness'])
        I['Coat Weight'].default_value=basecoat;I['Coat Roughness'].default_value=.079
        I['IOR'].default_value=1.309
        I['Subsurface Weight'].default_value=0
        if k!='slush':
            mx=N('ShaderNodeMixShader')
            L(N('ShaderNodeLightPath').outputs['Is Shadow Ray'],mx.inputs[0])
            sh=N('ShaderNodeBsdfTransparent')
            sh.inputs[0].default_value=(.592,.643,.698,1)
            L(bs.outputs[0],mx.inputs[1]); L(sh.outputs[0],mx.inputs[2])
            L(mx.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
        # Wet filaments move down the faces, without moving the fracture.
        advection(m,155,.00047,.46,.00135)

def advection(m,freq,dist,amount,speed):
    nt=m.node_tree;bs=craft.principled(m);N,L=nt.nodes.new,nt.links.new
    flow=N('ShaderNodeVectorMath');flow.operation='ADD'
    L(N('ShaderNodeNewGeometry').outputs['Position'],flow.inputs[0])
    for f,d in [(1,0),(38,31),(59,62),(85,77),(120,116)]:
        flow.inputs[1].default_value=(.00014*d,speed*d,speed*1.34*d)
        flow.inputs[1].keyframe_insert('default_value',frame=f)
    finish_anim(nt,m.name[len(PRE):]+' surface melt')
    film=craft._noise(nt,freq,1.7,coords=flow.outputs[0]).outputs[0]
    b=N('ShaderNodeBump')
    b.inputs['Distance'].default_value=dist;b.inputs['Strength'].default_value=amount
    L(film,b.inputs['Height'])
    L(bs.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    L(b.outputs[0],bs.inputs['Coat Normal'])

def wet_rail():
    # The upper edge is 15 mm wide, with just a 2 mm roll over its side.
    # Little islands of wet unpainted deal meet worn paint on the bevel.
    rng(515)
    g=Lot('Skinned salt edge')
    for cy,r in ((359,5),(366,3),(394,3),(409,9),(431,2),(452,7),(467,4)):
        rows=[]
        for i in range(16):
            u=i/15*2-1
            y=cy+r*u
            a=max(.02,(1-u*u)*U(.67,1.22))
            rows.append([(5.38,y,-26-a*U(2,6)),(5.41,y,-25.62),
                        (5.81,y,-24.52),(6.79,y,-24.01),(7.85+a*U(.87,3.79),y,-23.93)])
        g.skin(rows,lambda j,i:'darkoak' if i==0 else 'darkoak' if (i!=2 and j%7) else 'cast',False)
        line=[r[-1] for r in rows]
        g.tube(line,[U(.087,.22) for _ in line],'dampblue',4)
        for _ in range(2):
            y=cy+U(-r,r);d=U(2,6)
            g.tube([(5.56,y-d,-26.4),(5.24,y,-26.8),(5.55,y+d,-26.9)],[.12,.23,.09],'darkoak',4)
    # A galvanised staple straddles a hairline split in the board.
    g.tube([(8,437,-28),(7.9,437,-24),(8,437.6,-23.14),(10.7,445,-23.16),(11,445.5,-24),(11,445,-28)],.78,'tin',8)
    for x,y in [(8,437),(11,445)]:
        stud(FLAT,(x,y,-24),(1.58,2.12,.35),'oxide')
    g.finish(FLAT)
    g=Lot('Saltwater menisci')
    for cy,ln in [(347,22),(381,15),(402,8),(423,9),(444,17),(470,10)]:
        rows=[]
        for i in range(23):
            t=i/22
            y=cy+(2*t-1)*ln
            x=9.16+.68*sin(13*t+cy)
            w=(.01+sin(pi*t)**.44)*U(2.75,3.96)
            rows.append([(x+w*cos(j*tau/10),y,-23.99+.21*sin(16*t)+sin(j*tau/10)*(.08+.76*sin(t*pi))) for j in range(10)])
        g.skin(rows,'trickle',True,True,flip=True)
        for i in range(15):
            y=cy+U(-ln,ln)
            x=U(6.81,10.78);s=U(.18,.84)
            stud(FLAT,(x,y,-23.89),(s*.91,s*U(1.03,1.71),s*.81),'meniscus')
    g.finish(FLAT)
    for k,(y,period,delay) in enumerate([(375,57,-13),(419,48,3),(451,86,-6)]):
        g=Lot('Rail tear')
        g.orb((0,0,0),(1.28,1.76,2.81),'meniscus',12,7)
        o=g.finish(FLAT)
        for t,x,dy,z,s,h in [(0,8,1,-23.59,.01,.01),(.23,7.55,0,-23.21,.95,.42),
                (.47,6.3,-2,-23.69,1,.59),(.66,5.24,-3,-25.38,1,.87),
                (.73,5.13,-3.7,-27.86,1,1.49),(.83,5.02,-4,-39.51,.83,2.01),
                (.94,5.26,-4.2,-61,.56,1.4),(1,5.39,-4.8,-74,.01,.01)]:
            o.location=placed(FLAT,(x,y+dy,z));o.scale=(s,s,h)
            o.keyframe_insert('location',frame=delay+t*period)
            o.keyframe_insert('scale',frame=delay+t*period)
        finish_anim(o,'Side rail %d'%k)
        for fc in o.animation_data.action.fcurves:fc.modifiers.new('CYCLES')
    # Drift weed caught in the hinge. Wet strips, with central ribs.
    for k,(x,y,z) in enumerate([(16,398,-14),(25,454,-10)]):
        g=Lot('Bladderwort in the spill')
        for j in range(3):
            line=[]
            for i in range(19):
                t=i/18
                line.append((x+sin(10*t+j)*2.5+9*t-4*j*t,y+t*(21+6*j),
                        z+sin(pi*t)*(11+3*j)+.54*cos(13*t)-6*t))
            g.tube(line,[.51+U(.7,1.3)*sin(i*pi/18) for i in range(19)],'weed' if j!=1 else 'byssus',6,.49)
        g.finish(FLAT)


def landed():
    # An old hard brown shell. Chestnut and ochre on olive, salt crystals
    # bunched at worn margins. A much pinker and thinner langoustine cuticle.
    surf('biscuit',(.029,.012,.009),(.324,.127,.046),38,.34,.29,.61)
    surf('liver',(.019,.011,.012),(.166,.048,.029),49,.307,.35,.43)
    surf('china',(.292,.141,.084),(.782,.596,.424),48,.352,.27,.37)
    surf('prawn',(.406,.082,.063),(.897,.529,.363),66,.328,.36,.32,sss=.29)
    surf('maroon',(.105,.014,.036),(.442,.069,.047),42,.29,.35,.39,sss=.1)
    surf('lip',(.031,.044,.043),(.213,.266,.277),159,.29,.43,.36,.16)
    surf('cockle',(.138,.079,.045),(.696,.572,.379),72,.311,.41,.38,sss=.093)
    speckle('biscuit',(.604,.36,.182),.572,213)
    speckle('liver',(.548,.272,.109),.606,314)
    speckle('china',(.202,.109,.069),.599,178)
    speckle('prawn',(.91,.659,.485),.6,244)
    speckle('maroon',(.748,.312,.266),.579,152)
    speckle('cockle',(.114,.062,.048),.567,278)
    speckle('navy',(.27,.247,.211),.639,211)
    speckle('mussel',(.186,.221,.218),.626,273)
    speckle('pearl',(.184,.184,.126),.594,190)
    speckle('mantle',(.343,.201,.097),.608,164)
    for k in ('biscuit','liver','coral','prawn','shell','blush','maroon','joint',
              'navy','mussel','indigo','rose','plum','russet','cockle','chalk','cast',
              'pearl','mantle','brine','meat','saffron','plaice pattern','fin'):
        m=MAT[k]; nt=m.node_tree; bs=craft.principled(m);new=nt.nodes.new;L=nt.links.new
        pos=new('ShaderNodeNewGeometry').outputs['Position']
        mottle=craft._noise(nt,71 if k!='biscuit' else 29,3.5,coords=pos).outputs[0]
        wet=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',mottle,.387),4.96,clamp=True)
        # A drying cuticle is coarser than the pools caught in its pitting.
        gloss=k in ('mantle','meat','saffron','pearl','plaice pattern','mussel','navy','indigo')
        L(craft._math(nt,'ADD',.135 if gloss else .107,
                     craft._math(nt,'MULTIPLY',wet,.66 if gloss else .46)),bs.inputs['Coat Weight'])
        L(craft._math(nt,'SUBTRACT',.237 if gloss else .285,
                     craft._math(nt,'MULTIPLY',wet,.17 if gloss else .19)),bs.inputs['Coat Roughness'])
        L(craft._math(nt,'SUBTRACT',.332 if gloss else .469,
                     craft._math(nt,'MULTIPLY',wet,.196 if gloss else .231)),bs.inputs['Roughness'])
        if k=='biscuit':
            moss=craft._noise(nt,64,4.7,coords=pos).outputs[0]
            factor=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',moss,.527),5.38,clamp=True)
            c=craft._mix_color(nt,factor,bs.inputs['Base Color'].links[0].from_socket,(.077,.068,.024))
            L(c,bs.inputs['Base Color'])
        if k in ('plaice pattern','biscuit','liver','coral','prawn','mantle','mussel','navy'):
            advection(m,84,.00024,.36,.00063)
        if k not in ('biscuit','liver','plaice pattern','fin'):
            # A stock of several different hauls shares this tray.
            craft.vary(m,hue=.021 if k not in ('navy','indigo','mussel') else .037,value=.36,rough=.064,scale=38,seed=21)
    # The plaice pattern is mapped in fish coordinates. Orient the bright
    # crescent flecks on a wet olive flank so they recur towards the tail.
    m=MAT['plaice pattern']; nt=m.node_tree;bs=craft.principled(m)
    L=nt.links.new
    hs=nt.nodes.new('ShaderNodeHueSaturation')
    oi=nt.nodes.new('ShaderNodeObjectInfo').outputs['Random']
    L(craft._math(nt,'ADD',.495,craft._math(nt,'MULTIPLY',oi,.024)),hs.inputs['Hue'])
    L(craft._math(nt,'ADD',.79,craft._math(nt,'MULTIPLY',oi,.53)),hs.inputs['Value'])
    L(bs.inputs['Base Color'].links[0].from_socket,hs.inputs['Color'])
    hs.inputs['Saturation'].default_value=.888
    L(hs.outputs['Color'],bs.inputs['Base Color'])

def moult(g,crust):
    # Worn cuticle at the toothed rim, a few shallow scratches made by
    # other crabs in the creel. Independent papillae just catch the lamp.
    rnd=Random(2048)
    for i in range(31):
        a=pi+.091+i*.095
        p=crust(.957,a,.21)
        z=crust(.972,a+.02,.56)
        q=crust(.99,a+.04,.61)
        g.tube([p,z,q],[1.1,1.76,.71],'china' if i%4==0 else 'joint',5)
    for a in [3.14,3.79,4.44,5.14,5.95]:
        line=[crust(.84-.034*i,a+.012*i,.11) for i in range(7)]
        g.tube(line,[.21,.4,.47,.72,.44,.26,.14],'liver',4)
        g.tube([p+V((.62,.09,.07)) for p in line],.23,'joint',4)
    for j in range(326):
        a=rnd.uniform(2.83,6.5);t=rnd.uniform(.31,.966)
        p=g.t@crust(t,a,-.29)
        r=rnd.uniform(.59,2.02)
        stud(SHELL,p,(r*1.1,r*.87,r*.714),rnd.choice(['biscuit','liver','joint','liver','honey']))
    for side in (-1,1):
        # Two articulated red feelers reach out over the bridle.
        z=-6
        g.tube([(side*9,-67,z),(side*8,-80,3),(side*12,-92,12),(side*22,-99,17)],
               [2.31,1.83,1.09,.22],'joint',6)
        for i in range(6):
            p=(side*(14+i*1.25),-72+i,1)
            g.tube([p,(side*(16+i),-83+i,1),(side*(14+i),-91+i,6)],[.83,.53,.12],'honey',4)
        # Mottled spines along the gripping edge of each heavy claw.
        for j in range(16):
            a=j*.122-.73
            u=78+16*sin(a*1.6); h=10 if side>0 else 0
            p=V((side*u,-112-21.5*cos(a),h+7+16*sin(a)))
            g.tube([p,p+V((side*1.88,-4,1.8)),p+V((side*2.23,-5.71,3.8))],
                   [2.54,1.31,.39],'liver' if j%4 else 'joint',5)

def bycatch():
    # Three little stretches of a mussel rope torn out with the stock.
    rng(1396)
    for x,y,ang in [(65,123,.02),(178,201,-.88),(206,68,.4)]:
        g=Lot('Byssal cord')
        for i in range(9):
            path=[]
            for j in range(15):
                t=j/14
                xx=x-22*t+7*sin(6*t+ang)+sin(2*t+.51*i)*6
                yy=y-51*t+8*cos(5*t+.63*i)
                path.append((xx,yy))
            ps=blanket(SHELL,path,.76,.78)
            g.tube(ps,[.21 if j in (0,14) else U(.49,.93) for j in range(15)],C(['honey','byssus','horn','byssus']),4,cap=False)
        g.finish(SHELL)
    # Looser valves at the edge of the heap, a few down by the skids.
    for i,(x,y,a,pitch,roll) in enumerate([(51,185,-21,4,6),(79,241,44,3,-13),(158,217,-81,13,-6),
            (52,151,36,-8,-39),(113,255,122,6,16),(129,111,-68,-11,19),
            (89,57,66,9,-20),(162,53,84,-3,8),(208,128,14,-21,51),
            (139,294,66,9,-32),(247,74,-27,7,39),(423,39,97,2,-21),
            (527,35,122,11,17),(844,53,78,17,-23),(744,33,-95,-3,-13)]):
        r=U(.84,1.26)
        z=top(SHELL,x,y)+U(3.2,9.1)
        stud(SHELL,(x,y,z),(r,r*U(.93,1.2),r*U(.81,1.16)),'shut'+str(i%2),frame((0,0,0),a,pitch,roll).to_euler())
    # Loose split pincers. The broken socket exposes a pale chalk ring
    # over a dark hollow. Never in parallel with the slat.
    for x,y,a,s in [(305,38,74,.91),(560,40,-64,.83),(808,39,-104,.88)]:
        z=top(SHELL,x,y)+4
        g=Lot('Split chela',frame((x,y,z),a,9,U(-15,12),s))
        g.tube([(0,15,0),(0,4,1),(1,-8,2),(-1,-15,2)],[5,8,9.1,6.4],'maroon',9)
        g.tube([(0,11,0),(0,16,0),(0,18,0),(0,16,0)],[5.5,5.7,4.7,3.6],lambda j,i:'joint' if j==1 else 'horn' if j==2 else 'prawn',10)
        g.tube([(-6,-11,1),(-7,-19,2),(-5,-31,1),(-1,-42,-2)],[4.2,3.4,2.5,.26],'prawn',7)
        g.tube([(4,-9,3),(5,-20,3),(4,-25,1)],[4.5,3.5,2.69],'joint',7)
        for i in range(3):
            g.tube([(-5,-19-i*4,2),(-1,-20-i*4,2)],[1.11,.15],'chalk',4)
        g.finish(SHELL)

def wrapping(rect):
    # The wet front of the greaseproof is stained where the ice has
    # touched the fold. Read the UNFOLDED coords to pin it to the flap.
    w=width(rect); key='Wet pulp '+str(w)
    m=surf(key,(.33,.282,.189),(.832,.79,.658),72,.59,.16,.52,sss=.088)
    nt=m.node_tree; I=craft.principled(m).inputs;N,L=nt.nodes.new,nt.links.new
    rest=N('ShaderNodeAttribute');rest.attribute_name=PRE+'Rest paper'
    q=N('ShaderNodeVectorMath');q.operation='MULTIPLY';L(rest.outputs['Vector'],q.inputs[0]);q.inputs[1].default_value=(1000,0,1000)
    pos=q.outputs[0]
    n=craft._noise(nt,.157,4.1,coords=pos).outputs[0]
    ecc=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',n,.5),1.22)
    spots=([(28,-53,32), (79,-78,14), (90,-63,5.5), (118,-49,9.8),
            (627,-45,21),(704,-65,25.1),(733,-71,6.6),(769,-44,18)]
           if w>500 else [(38,-49,22),(65,-68,11),(99,-44,14),(337,-57,11),(385,-48,20)])
    stains=[0,0]
    for j,(x,z,r) in enumerate(spots):
        d=N('ShaderNodeVectorMath');d.operation='DISTANCE'
        L(pos,d.inputs[0]);d.inputs[1].default_value=(x,0,z)
        f=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',d.outputs[1],1/r),ecc)
        v=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',1.12,f),4.66,clamp=True)
        v=craft._math(nt,'MULTIPLY',v,craft._math(nt,'ADD',.33,craft._math(nt,'MULTIPLY',.52,f)))
        i=(j//2)%2
        stains[i]=craft._math(nt,'MAXIMUM',stains[i],v)
    colour=craft._mix_color(nt,stains[0],I['Base Color'].links[0].from_socket,(.214,.112,.042))
    L(craft._mix_color(nt,stains[1],colour,(.318,.044,.023)),I['Base Color'])
    L(craft._math(nt,'SUBTRACT',.611,craft._math(nt,'MULTIPLY',.54,craft._math(nt,'MAXIMUM',*stains))),I['Roughness'])
    return key

def pencil(g,w,k):
    # Saturated corners and a tide line rather than a clean rectangular
    # placard. Marks, staple and writing are carried by the same shape key.
    rr=Random(4271+k)
    for s in (-1,1):
        rows=[]
        for i in range(14):
            u=i/13
            xx=s*(w*.5-3-u*(19 if k!=1 else 34))
            z=-38+.41*sin(u*23)
            h=rr.uniform(11,18)*(1-u)**.69 if s==1 else rr.uniform(24,28)*(1-u)**.68
            y=-.356
            rows.append([(xx,y,z),(xx,y,z+h*.67),(xx,y,z+h),(xx,y,z+h+1.4)])
        g.skin(rows,lambda j,i:'tea' if i<2 else 'hemp',False)
        for j in range(3):
            x=s*(w*.5-rr.uniform(4,11));z=rr.uniform(-23,23)
            g.orb((x,-.62,z),(rr.uniform(.51,2.3),.08,rr.uniform(.36,1.6)),'tea',6,3)
    # Puncture and rust from the previous staple.
    for x in [-8,2]:
        g.orb((x,-.52,35.4),(1.41,.14,1.36),'oxide',8,3)
        g.orb((x,-.73,35.4),(.77,.16,.84),'horn',6,3)
    if k==2:
        ink(g,'52',-61,-18,11.5,-.69,'stencil',.89,.88)
        g.tube([(-63,-.87,-19),(-53,-.9,-13),(-40,-.89,-4)],[.54,1.68,.81],'red',4,.46)
        g.tube([(-61,-.86,-4),(-51,-.87,-14),(-40,-.88,-20)],[.36,1.13,.46],'red',4,.44)
    if k==1:
        # Blue pencil pressed twice, then lifted.
        g.tube([(-45,-.86,-31),(-28,-.91,-30),(-7,-.87,-32),(6,-.86,-30)],[.33,.96,1.06,.34],'blue',5,.55)

def touch_antennae(ob,start,last,k):
    ob.shape_key_add(name='Resting')
    gust=ob.shape_key_add(name='Lift')
    ob.data.shape_keys.name=PRE+'Prawn whisker '+str(k)
    for j in range(start,last):
        t=(j-start)//5/19
        v=gust.data[j]
        v.co+=V((-.009*t**1.43,.0021*t,.0114*sin(t*2.21)*t+.0057*t))
    for f,v in [(1,.04),(14,.071),(23,.32),(29,.01),(36,.24),(40,.97),(43,.62),(45,.87),(48,.18),
                (52,.48),(55,.07),(61,.23),(66,.13),(78,.026),(90,.16),(94,.78),(97,.53),
                (99,.97),(103,.35),(106,.48),(110,.16),(115,.07),(120,.08)]:
        gust.value=v
        gust.keyframe_insert('value',frame=f+(2 if k==7 else -1))
    finish_anim(ob.data.shape_keys,'Trailing feeler '+str(k))

def apron_tears():
    # Interrupted streaks and weight stretching a drop at the turn of the
    # rail. The bottom of the board is the handoff to the under-deck drips.
    rng(923)
    for k,(rect,x,delay,duration,lean) in enumerate([(SHELL,191,4,37,-8),(SHELL,329,-8,29,-16),
                                                (SHELL,800,-19,46,11),(FLAT,134,7,44,13),(FLAT,297,-13,31,-8)]):
        g=Lot('Lip water track')
        pts=[(x,18,rim(x,width(rect))+3),(x,11,rim(x,width(rect))+4),(x,6.9,rim(x,width(rect))+2.8)]
        for j in range(19):
            t=j/18
            xx=x+lean*t+2.33*sin(7*t)+1.2*sin(t*23+k)
            y=facing(xx)-1.45
            zz=(rim(xx,width(rect))+.7)*(1-t)-113*t
            pts.append((xx,y,zz))
        radii=[3.9,4,3.22]+[U(1.21,2.69) for _ in range(19)]
        g.tube(pts,radii,'trickle',7,.57)
        for j in range(8):
            x1,y,z=C(pts[4:-1])
            xx=x1+U(-6,6);r=U(.68,1.47)
            stud(rect,(xx,facing(xx)-.61,z),(r,r*.92,r*U(1,2.52)),'meniscus')
        g.finish(rect)
        g=Lot('Gliding water')
        g.orb((0,0,0),(3.26,1.95,4.6),'meniscus',10,7)
        o=g.finish(rect)
        for j,p in enumerate(pts):
            t=j/(len(pts)-1)
            h=.51+1.07*t
            s=.005+min(1,6*t,11*(1-t))
            f=delay+duration*(t**.57)
            o.scale=(s,s*.87,s*h)
            o.location=placed(rect,(p[0],p[1]-.47,p[2]+max(0,2-j)))
            o.keyframe_insert('location',frame=f);o.keyframe_insert('scale',frame=f)
        finish_anim(o,'Breakaway '+str(k))
        for fc in o.animation_data.action.fcurves:
            fc.modifiers.new('CYCLES')

def stranded():
    # The seam faces camera at less than a metre. Survey the *instanced*
    # valves from the side as well as above so droplets nest in the furrows.
    from mathutils.bvhtree import BVHTree
    rng(674)
    for key in ('cockle0','cockle1','gape0','whelk0','whelk1'):
        g=Lot('Survey')
        if key.startswith('cockle'):cockle(g,key[-1]=='1')
        if key.startswith('whelk'):whelk(g,key[-1]=='1')
        if key.startswith('gape'):gaper(g,False)
        for xyz,size,rot in GRAINS[key]:
            center=1000*(V(xyz)-V(placed(FLAT,(0,0,0))))
            if not (8<center.x<70 and 331<center.y<476):continue
            mat=Euler(rot).to_matrix()@Matrix.Diagonal(V(size))
            bvh=BVHTree.FromPolygons([mat@p+center for p in g.v],g.f)
            # A broken patch of tiny acorn shells on two older valves.
            old=(key in ('cockle1','gape0'))
            cam=V((-.66,-.88,.53)).normalized()
            occupied=[]
            for j in range(145):
                x=U(-15,15); y=U(-19,19)
                if j<12 and old:
                    x=U(-7,2); y=U(-5,3)
                p0=center+V((x,y,U(-9,8)))
                p,norm,_,_=bvh.ray_cast(p0+cam*46,-cam)
                if p is None or p.x<7.2:continue
                if norm.dot(cam)<0:norm=-norm
                if norm.dot(cam)<.43:continue
                r=U(.46,1.92)
                if j<12 and old:r=U(1.21,2.67)
                if any((p-q).length<.91*(r+d) for q,d in occupied):continue
                occupied.append((p,r))
                a=norm.to_track_quat('Z','Y').to_euler()
                if j<12 and old:
                    stud(FLAT,p,(r,r,r*U(.68,.95)),'cone',a)
                elif j%7==4:
                    stud(FLAT,p,(r,r*1.12,r*.69),'spall' if j%3 else 'cast',a)
                else:
                    stud(FLAT,p+norm*r*.19,(r,r*U(.85,1.15),r*U(.63,.97)),'meniscus',a)
    # Salt bloom and a necklace of bubbles at the rolling edge of the paint.
    # The lower drops sit on the side of the slat, well inside FLAT_RECT.
    for y0,l in ((360,8),(376,13),(392,8),(412,12),(435,8),(452,7),(465,11)):
        for j in range(26):
            y=y0+U(-l,l)
            z=-26.04-U(0,1)*U(2,9)
            x=5.78
            r=U(.28,1.59)
            key=C(['meniscus','meniscus','water','meniscus','meniscus','spall'])
            if j%3==0:
                z=-24.18
                x=U(7,10)
            stud(FLAT,(x,y,z),(r*.86,r,r*U(.89,1.59)),key)
    # One thicker thaw line follows the split between the fastenings.
    g=Lot('Wet check in blue slat')
    for k in range(4):
        y0=[365,391,408,437][k]
        path=[]; rr=[]
        for j in range(24):
            t=j/23
            z=-30-k%2*4+.63*sin(8*t)+U(-.26,.28)
            path.append((5.4,y0+22*t,z))
            rr.append(.15+sin(pi*t)*U(.23,.68))
        g.tube(path,rr,'trickle',6)
    g.finish(FLAT)


def dulse():
    """Handfuls of torn dulse caught between shells and in the thaw. Pin the
    root and let the light ends, which sit well above the ice, move a little."""
    rng(1007)
    surf('dulse',(.026,.003,.011),(.236,.027,.041),57,.241,.49,.31,sss=.13)
    surf('stipe',(.065,.024,.008),(.432,.246,.058),84,.289,.61,.29)
    for k,(rect,x,y,ang) in enumerate([(SHELL,277,53,16),(SHELL,595,80,156),
         (SHELL,856,113,49),(SHELL,317,267,20),(SHELL,772,58,78),
         (SHELL,70,262,129),(FLAT,279,42,141),(FLAT,414,168,-63),(FLAT,103,86,20)]):
        g=Lot('Ripped dulse %02d'%k)
        z=top(rect,x,y)
        a=radians(ang)
        root=V((x,y,z-6))
        for i in range(8):
            d=a+U(-1.57,1.57)
            length=U(19,51)
            lift=U(12,41)
            wd=U(1.18,4.01)
            phase=U(0,6)
            rows=[];path=[]
            for j in range(15):
                t=j/14
                xx=x+cos(d)*t*length+3*sin(11*t+phase)*t
                yy=y+sin(d)*t*length+3*cos(8*t+phase)*t
                if xx<12 or xx>width(rect)-12 or yy<12 or yy>564:break
                p=V((xx,yy,z-7+lift*sin(2*t)+4*cos(13*t+phase)*t+8*t))
                if j==0:p=root
                u=wd*(.25+sin(pi*t)**.54)*U(.82,1.24)
                side=V((-sin(d),cos(d),.78*sin(8*t+phase)))
                path.append(p)
                rows.append([p-side*u,p+V((0,0,.87)),p+side*1.08*u])
            if len(rows)<4:continue
            m='dulse' if k in (0,2,3,5,6,8) else 'weed'
            g.skin(rows,m,False)
            g.tube(path,[1.14-.81*j/len(path) for j in range(len(path))],m if i%3 else 'stipe',4)
        o=g.finish(rect)
        if k in (0,2,6,7):
            def delta(xx,yy,zz):
                t=min(1,max(0,(zz-z-2)/33))
                return (-6.7*t,2.1*t,3.2*t*sin(.286*xx))
            waft(o,'Dulse tips '+str(k),delta,k%3)
    # The discarded back of a torn ticket, with the old pinholes and
    # remnants of the two-colour ruling. Its lower edge is caught under ice.
    x,y=353,44
    g=Lot('Spoilt ticket',frame((x,y,top(FLAT,x,y)+7),-18,-41,17))
    rows=[]
    for i in range(24):
        u=i/23
        xx=-32+65*u
        z=13.5+U(-1.8,2.1)-max(0,u-.69)*37
        rows.append([(xx,0,-17),(xx,0,-6),(xx,0,0),(xx,0,z)])
    g.skin(rows,'wax',False)
    for h in [-7,1.1]:
        g.tube([(-32+i*2.71,-.61,h+.31*sin(i*.5)) for i in range(23)],.44,'red' if h<0 else 'navy',4)
    for xx in (-22,-13):
        g.orb((xx,-.31,6),(1.2,.48,1.1),'oxide',8,3)
    inverse=g.t.inverted()
    for i,v in enumerate(g.v):
        p=inverse@v;p.y+=.0021*p.x**2+.4*sin(p.x*.36)+.0031*p.z*p.x
        g.v[i]=g.t@p
    g.finish(FLAT)

def build():
    global COL,MAT,GRAINS
    GRAINS={}
    COL=bpy.data.collections.new('GOODS')
    bpy.context.scene.collection.children.link(COL)
    MAT={}
    palette(); soften_ice()
    wet_glass()
    thumbprints()
    rng(1)
    for rect in (SHELL,FLAT):
        tray(rect)
        ice_bed(rect)
    for rect in (SHELL,FLAT):
        wet_slots(rect)
        wire_repair(rect)
    repair(); docket()
    survey()
    seam_beads()
    rng(2)
    shards()
    mussels(); scallops(); oysters()
    skin_atlas(); landed()
    crab(); langoustines()
    plaice()
    survey()
    price_cards(); fish_tags()
    wrack(); twine(); grass(); scatter()
    dirty_ice(); runoff(); dew()
    dredge(); wet_rail(); bycatch(); apron_tears(); stranded(); dulse(); moulds()
