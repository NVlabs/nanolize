"""Atelier, carillon wall.  Local drawing coordinates are (right, up, towards viewer)
in metres, measured from the surface of BACK. Angles read clockwise from noon.
Small parts are batched per case. Everything animated has a separate local pivot.

Catalogue indices match the tables below. Regulators 0..2, wags 3..4,
wall dials 5..12 (station 5, stopped 6), cuckoos 13..14 and shelf 15..18.
Regulators and wags hang true. ROUNDS and CUCKOOS use cant in degrees.
Shelf yaw is in radians. DOCKETS and HOOKS use world x,z and depth from
BACK like the mounting points. Move those too when relocating a clock.
Only build() is called by the set assembler.
"""
import math, random
from math import sin,cos,pi,tau,sqrt,atan2,radians
import bpy
import base, craft

SEED = 18940317
LEFT, RIGHT, FRONT, BACK = base.CLOCK_XY
LEDGE = base.FLOOR + 1.06
DRAWERS=(3,6)
STACKS=((-1.043,.372,4),(-.691,.351,3),(-.476,.336,5),(.024,.278,4),(-.32,.224,3))
P='CLOCKS_'
# x, dial z, case width, foot z, pivot-to-bob distance, case depth, period, zero, wood
REGULATORS=[
 (-1.153,2.270,.441,1.225,.761,.279,base.REGULATOR_PERIOD,base.REGULATOR_CROSS,'rose'),
 (.476,2.139,.410,1.264,.627,.228,38.3,15.75,'black'),
 (-.708,1.702,.357,1.153,.384,.207,29.9,-2.4,'oak')]
WAGS=[(.084,1.802,.117,.377,29.5,10),(-.355,1.798,.125,.452,32.4,3)]
# x,z,outer radius, depth, case, cant, number of sides
ROUNDS=[
 (-.516,2.297,.359,.154,'black',-.8,144),
 (-.117,2.018,.104,.106,'ox',-5,8),
 (-.128,1.404,.086,.070,'brass',3.94,56),
 (-.896,2.637,.105,.121,'wine',-3.5,64),
 (.065,2.744,.147,.143,'oak',-2.9,8),
 (-1.251,2.794,.142,.178,'green',2,64),
 (-.139,2.592,.099,.099,'silver',5.3,54),
 (.587,1.161,.090,.116,'rose',-2,8)]
CUCKOOS=[(.057,2.272,.094,.170,-2.96),(.468,2.688,.085,.140,2.8)]
# x, radius, depth, yaw
SHELF=[(-1.221,.081,.388,.117),(-.882,.065,.376,-.237),(-.170,.073,.345,.218),(.301,.084,.357,-.143)]
FACES=['ivory','pale','straw','dark','milk','porcelain','straw','pale','green','ivory','pale','dark','milk','oak','black','pale','ivory','straw','milk']
MINS=(45,42,51,46,39,44,14,48,49,43,46,40,47,52,45,50,44,41,39)
STOPPED=6
ROMAN={0,2,4,7,9,12,13,14,17}
MISSING_GLASS={2,6,13,14}
SECOND={0,1,2,3,4,5,7,8,10,11,12,15,16,17,18}
# Pin coordinates (X, Z, distance out of wall, twist, tag size, string length).
DOCKETS=[
    (-.959,1.671,.326,-.207,1,.041),
    (.665,1.855,.276,.239,.9,.052),
    (-.546,1.572,.254,.103,.74,.035),
    (-.779,2.077,.171,-.294,.83,.032),
    (.176,2.159,.225,.11,.67,.031),
    (-.135,1.927,.136,.282,.721,.044),
    (-1.346,1.435,.313,-.151,.925,.037),
    (.292,2.045,.265,-.316,.768,.063),
    (.482,1.294,.258,.335,.655,.031),
    (-.319,1.695,.219,-.21,.966,.056),
    (-1.074,2.486,.317,.22,.688,.03),
    (-.888,1.274,.447,-.36,.652,.032),
    (-.136,.33,.446,.178,.96,.056),
    (.165,.482,.443,-.467,.888,.062),
    (-.535,.924,.456,.113,.89,.037)]
OWNERS=('M. FAURE','VIAL','ORTIZ','GARE','MME ROY','RÉFORME','DUVAL','PETIT','V. LECOQ','PAUL','ROBERT','GILLES','GRIS','ROUX','STOCK')
# keys by themselves on the woodwork
HOOKS=[
    (-1.354,1.936,.324,.18),(-1.106,2.039,.31,-.083),
    (-1.136,1.23,.315,.095),(-.86,1.50,.246,-.125),
    (.319,1.466,.253,.093),(.382,1.27,.267,-.314),
    (.148,1.704,.203,.144),(-.532,1.874,.246,-.21),
    (-.254,2.068,.172,-.162),(-.564,.482,.428,-.12),
    (-.818,1.178,.241,-.207),(.043,2.164,.207,.127)]


# Former positions marked by pale centres, dusty edges and screw holes
GHOSTS=[(-.796,2.371,.211),(-.407,1.964,.15),(.338,2.437,.253),
        (-.186,1.502,.267),(.14,1.43,.183),(-1.088,2.497,.243)]
WALL_FRAMES=[
    (-.844,2.009,.094,.117,-.077),
    (.266,2.594,.111,.151,.066),
    (.186,1.297,.118,.115,.060),
    (-.001,1.260,.121,.098,-.074),
    (-.120,1.572,.107,.107,.104),
    (-.729,2.74,.132,.135,.022),
    (-1.352,2.594,.086,.098,-.119),
    (-.878,2.438,.062,.088,.152)]

rng=random.Random(SEED)
u=rng.uniform
C=None
M={}

def varnish(m,shade,horizontal=False):
    # Broad wandering grain with hard winter growth and finer split pores.
    b=craft.principled(m);nt=m.node_tree;nodes=nt.nodes;link=nt.links.new
    xyz=nodes.new('ShaderNodeTexCoord').outputs['Object']
    coords=nodes.new('ShaderNodeMapping')
    coords.inputs['Scale'].default_value=(.075,.86,1) if horizontal else (1,.83,.093)
    link(xyz,coords.inputs['Vector'])
    big=craft._noise(nt,18,5,3.72,coords.outputs[0],rough=.60)
    big.inputs['Distortion'].default_value=.48
    fine=craft._noise(nt,228,3,11,coords.outputs[0],rough=.66)
    wave=nodes.new('ShaderNodeTexWave')
    wave.bands_direction='Z' if horizontal else 'X'
    link(coords.outputs[0],wave.inputs['Vector'])
    wave.inputs['Scale'].default_value=27
    wave.inputs['Distortion'].default_value=12
    wave.inputs['Detail Scale'].default_value=2.5
    wave.inputs['Detail'].default_value=3
    tone=nodes.new('ShaderNodeValToRGB')
    col=tone.color_ramp
    col.elements.remove(col.elements[1])
    for k,(t,v) in enumerate([(0.21,.26),(.404,.52),(.492,1.02),(.523,.69),(.57,1.32),(.722,1.75)]):
        key=col.elements[0] if k==0 else col.elements.new(t)
        key.position=t
        key.color=(*[s*v for s in shade],1)
    link(big.outputs['Fac'],tone.inputs['Fac'])
    base=craft._source(nt,b.inputs['Base Color'])
    fac=craft._math(nt,'ADD',.17,craft._math(nt,'MULTIPLY',.241,wave.outputs['Fac']))
    link(craft._mix_color(nt,fac,tone.outputs[0],base),b.inputs['Base Color'])
    pores=craft._math(nt,'MULTIPLY',fine.outputs['Fac'],.64)
    fiber=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',wave.outputs['Fac'],.145),pores)
    bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.32
    bump.inputs['Distance'].default_value=.00058
    link(fiber,bump.inputs['Height']);link(bump.outputs['Normal'],b.inputs['Normal'])
    b.inputs['Coat Weight'].default_value=.19
    b.inputs['Coat Roughness'].default_value=.29

def patinate(m,scale,amount,clr):
    nt=m.node_tree; b=craft.principled(m)
    n=craft._noise(nt,scale,5.5,2.7,rough=.684)
    oxide=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',n.outputs['Fac'],.559,clamp=True),amount,clamp=True)
    original=craft._source(nt,b.inputs['Base Color'])
    nt.links.new(craft._mix_color(nt,oxide,original,clr),b.inputs['Base Color'])
    orig=craft._source(nt,b.inputs['Roughness'],'VALUE')
    nt.links.new(craft._math(nt,'ADD',orig,craft._math(nt,'MULTIPLY',oxide,.359),clamp=True),b.inputs['Roughness'])

def materials():
    for name,rgb,metal,rough in [
        ('ivory',(.77,.65,.43),.05,.40),('milk',(.82,.807,.74),0,.27),
        ('porcelain',(.84,.765,.604),.04,.30),('straw',(.60,.41,.202),.2,.47),
        ('pale',(.58,.626,.545),.14,.38),('brass',(.57,.296,.074),.78,.38),
        ('gold',(.84,.564,.214),.70,.25),('silver',(.60,.585,.527),.82,.28),
        ('ox',(.235,.102,.028),.68,.47),('steel',(.095,.143,.175),.73,.35),
        ('blue',(.023,.055,.125),.61,.31),('red',(.59,.027,.013),.15,.31),
        ('dark',(.028,.027,.024),.15,.42),('ink',(.008,.007,.006),.03,.51),
        ('rose',(.139,.040,.020),0,.34),('oak',(.266,.119,.040),0,.4),
        ('black',(.044,.024,.018),.11,.35),('wine',(.203,.031,.028),.14,.31),
        ('walnut',(.217,.082,.024),.035,.385),('satin',(.387,.198,.081),.014,.413),
        ('cut',(.341,.176,.068),0,.56),('umber',(.076,.027,.015),0,.441),
        ('lilac',(.531,.4,.497),0,.65),('card',(.59,.464,.276),0,.718),
        ('paper',(.742,.639,.458),0,.69),('pencil',(.084,.07,.078),.13,.59),
        ('rust',(.173,.057,.026),.24,.685),('verdigris',(.126,.224,.132),.36,.608),
        ('sky',(.155,.309,.328),.09,.426),('navy',(.039,.083,.148),.17,.346),
        ('ochre',(.61,.281,.049),.05,.523),('rule',(.405,.233,.077),.746,.389),
        ('green',(.041,.139,.099),.19,.33),('dust',(.367,.247,.125),0,.7),
        ('bronze',(.813,.496,.155),.51,.275),('nickel',(.733,.682,.566),.57,.235),
        ('garnet',(.506,.029,.032),.34,.18),('mirror',(.89,.618,.263),.83,.149)]:
        m=M[name]=bpy.data.materials.new(P+name)
        b=craft.principled(m)
        b.inputs['Base Color'].default_value=(*rgb,1)
        b.inputs['Metallic'].default_value=metal
        b.inputs['Roughness'].default_value=rough
        craft.vary(m,hue=.012,value=.094 if name in ("ivory","milk","porcelain","pale") else .22,rough=.23,seed=len(M)*.239)
        if name in ('rose','oak','black','walnut','satin','umber'):
            varnish(m,rgb,name in ('walnut','satin','umber'))
            if name in ('walnut','satin','umber'): craft.grime(m,height=.42,amount=.715,streaks=False)
        elif name=='rule':
            patinate(m,134,6.7,(.059,.128,.103))
            patinate(m,422,4.59,(.239,.105,.039))
            t=m.node_tree
            gn=craft._noise(t,615,3,9.6)
            bump=t.nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value=.00017
            bump.inputs['Strength'].default_value=.48
            t.links.new(gn.outputs['Fac'],bump.inputs['Height'])
            t.links.new(bump.outputs['Normal'],b.inputs['Normal'])
        elif name in ('brass','gold','silver','ox','steel','bronze','nickel','mirror'):
            strength=3.5 if name=='brass' else 1.74 if name in ['gold','silver','nickel','bronze','mirror'] else 4.1
            colour=(.124,.167,.087) if name in ('brass','gold','ox','bronze','mirror') else (.067,.054,.046)
            patinate(m,79 if name=='gold' else 54,strength,colour)
        elif name in ('ivory','porcelain','straw','milk','pale'):
            patinate(m,22,1.3,(.313,.17,.042))
        elif name in ('card','paper','lilac'):
            patinate(m,104,2.3,(.376,.218,.092))

    m=M['glass']=bpy.data.materials.new(P+'old_glass')
    b=craft.principled(m)
    t=m.node_tree
    p=t.nodes.new('ShaderNodeBsdfTransparent')
    p.inputs['Color'].default_value=(.948,.983,.978,1)
    b.inputs['Base Color'].default_value=(.86,.91,.95,1)
    b.inputs['Metallic'].default_value=1
    b.inputs['Roughness'].default_value=.09
    mix=t.nodes.new('ShaderNodeMixShader')
    frost=craft._noise(t,16,4,14)
    warp=t.nodes.new('ShaderNodeBump')
    warp.inputs['Distance'].default_value=.0008
    warp.inputs['Strength'].default_value=.26
    t.links.new(frost.outputs['Fac'],warp.inputs['Height'])
    t.links.new(warp.outputs['Normal'],b.inputs['Normal'])
    t.links.new(craft._math(t,'ADD',.013,craft._math(t,'MULTIPLY',.024,frost.outputs['Fac'])),mix.inputs[0])
    t.links.new(p.outputs[0],mix.inputs[1])
    t.links.new(b.outputs[0],mix.inputs[2])
    t.links.new(mix.outputs[0],t.nodes['Material Output'].inputs[0])

def obj(name,data=None,parent=None,x=0,z=0,d=0,angle=0,yaw=0):
    o=bpy.data.objects.new(P+name,data)
    C.objects.link(o)
    o.parent=parent
    o.location=(x,-d if parent else BACK-d,z)
    o.rotation_euler=(0,angle,yaw)
    if data is None: o.empty_display_size=.015
    return o

def rot(x,z,a):
    return x*cos(a)+z*sin(a),z*cos(a)-x*sin(a)

class Batch:
    def __init__(self):
        self.v=[];self.f=[];self.m=[];self.s=[];self.slots={}
    def face(self,inds,m,s=False):
        self.f.append(tuple(inds))
        self.m.append(self.slots.setdefault(m,len(self.slots)))
        self.s.append(s)
    def end(self,name,parent,x=0,z=0,d=0,a=0,yaw=0):
        me=bpy.data.meshes.new(P+name)
        me.from_pydata(self.v,[],self.f)
        for key in self.slots: me.materials.append(M[key])
        me.polygons.foreach_set('material_index',self.m)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        return obj(name,me,parent,x,z,d,a,yaw)
    def join(self,l,k,n,m,s=False):
        for i in range(n):
            j=(i+1)%n
            self.face((l+i,l+j,k+j,k+i),m,s)
    def poly(self,pts,d,h,m):
        n=len(pts); l=len(self.v)
        if sum(pts[i-1][0]*pts[i][1]-pts[i][0]*pts[i-1][1] for i in range(n))<0: pts=pts[::-1]
        for y in ([d-h*.5,d+h*.5] if h else [d]):
            self.v.extend((x,-y,z) for x,z in pts)
        if h:
            self.face(range(l+n-1,l-1,-1),m)
            self.join(l,l+n,n,m)
            l+=n
        self.face(range(l,l+n),m)
    def box(self,x,z,d,w,h,t,m,b=0,a=0):
        b=min(b,w*.37,h*.37,t*.42)
        def section(w,h,c):
            r=w/2; k=h/2
            pts=[(-r,-k+c),(-r+c,-k),(r-c,-k),(r,-k+c),(r,k-c),(r-c,k),(-r+c,k),(-r,k-c)] if c else [(-r,-k),(r,-k),(r,k),(-r,k)]
            return [(x+dx,z+dz) for dx,dz in (rot(q,v,a) for q,v in pts)]
        if b:
            l=len(self.v)
            for y,g in ((-t/2,0),(t/2-b,0),(t/2,b)):
                self.v.extend((xx,-d-y,zz) for xx,zz in section(w-2*g,h-2*g,b-.8*g))
            self.face(range(l+7,l-1,-1),m)
            self.join(l,l+8,8,m); self.join(l+8,l+16,8,m)
            self.face(range(l+16,l+24),m)
        else: self.poly(section(w,h,0),d,t,m)
    def line(self,x,z,xx,zz,d,w,h,m,b=0):
        self.box((x+xx)/2,(z+zz)/2,d,w,math.hypot(xx-x,zz-z)+w*.18,h,m,b,atan2(xx-x,zz-z))
    def turn(self,x,z,d,profile,m,n=48,cap=False,up=False,angle=0):
        # Profile pairs are radius and axial distance, from back towards eye.
        start=l=len(self.v)
        ang=angle+(pi/n if n==8 else 0)
        unit=[(cos(ang+i*tau/n),sin(ang+i*tau/n)) for i in range(n)]
        for j,(r,y) in enumerate(profile):
            k=len(self.v)
            if up: self.v.extend((x+r*c,-d+r*s,z+y) for c,s in unit)
            else: self.v.extend((x+r*c,-d-y,z+r*s) for c,s in unit)
            if j: self.join(l,k,n,m,n>8 and abs(y-profile[j-1][1])>.00001)
            l=k
        if cap:
            self.face(range(start+n-1,start-1,-1),m)
            self.face(range(l,l+n),m)
        elif len(profile)>2: self.join(l,start,n,m)
    def disc(self,x,z,d,r,h,m,n=32,b=0,up=False):
        prof=[(r,-h/2),(r,h/2)] if not b else [(r,-h/2),(r,h/2-b),(r-b,h/2)]
        self.turn(x,z,d,prof,m,n,True,up)
    def rim(self,x,z,d,r,w,h,m,n=48):
        self.turn(x,z,d,[(r,-h*.5),(r,h*.18),(r-w*.36,h*.5),(r-w,h*.24),(r-w,-h*.5)],m,n)
    def hoop(self,x,z,d,r,w,m,n=48):
        self.turn(x,z,d,[(r,0),(r-w,0)],m,n)
    def tick(self,x,z,d,rad,w,h,a,m,t=0):
        self.box(x+sin(a)*rad,z+cos(a)*rad,d,w,h,t,m,0,a)

def text(parent,word,x,z,d,size,m,angle=0,stretch=1,shear=0):
    t=bpy.data.curves.new(P+'type','FONT')
    t.body=word; t.size=size; t.align_x='CENTER'; t.align_y='CENTER'
    t.shear=shear
    t.resolution_u=4; t.materials.append(M[m])
    o=obj('lettering',t,parent,x,z,d)
    o.rotation_mode='XYZ'
    o.rotation_euler=(pi/2,angle,0)
    o.scale.x=stretch
    return o

def animate(o,keys,axis=1):
    for frame,val in keys:
        o.rotation_euler[axis]=val
        o.keyframe_insert('rotation_euler',index=axis,frame=frame)
    ac=o.animation_data.action;ac.name=P+'beat'
    for fc in ac.fcurves:
        if fc.array_index==axis:
            for k in fc.keyframe_points: k.interpolation='LINEAR'

def jump(o,offset,step,period,phase):
    keys=[]
    for k in range(-1,int(base.FRAMES/period)+2):
        t=k*period+phase
        for f,b in [(-.38,0),(.9,1.092),(1.7,.973),(2.5,1)]:
            keys.append((t+f,offset+(k+b)*step))
    animate(o,keys)

def screw(B,x,z,d,r=.005,m='brass'):
    B.disc(x,z,d,r,.003,m,12,.001)
    B.box(x,z,d+.0016,r*1.6,r*.31,0,'ink',0,u(0,pi))

# Roman chapters drawn as engraved broad and fine downstrokes. Clockmakers' IIII.
def roman_number(B,x,z,d,j,a,h,m,weight):
    letters='I II III IIII V VI VII VIII IX X XI XII'.split()[j-1]
    widths=[.245 if l=='I' else .495 for l in letters]
    t=-sum(widths)*.5
    def plate(pts):
        B.poly([(x+q,z+v) for q,v in (rot(h*cx,h*cz,a) for cx,cz in pts)],d,0,m)
    for letter,w in zip(letters,widths):
        v=t+w*.5; thick=.116*weight; fine=.043*weight
        if letter=='I':
            plate([(v-thick*.5,-.465),(v+thick*.5,-.465),(v+thick*.5,.465),(v-thick*.5,.465)])
        else:
            for s,ww in [(-1,thick),(1,fine)]:
                head=v+s*.168
                toe=v if letter=='V' else v-s*.168
                plate([(head-ww*.5,.461),(toe-ww*.5,-.464),(toe+ww*.5,-.464),(head+ww*.5,.461)])
        for k in (-1,1):
            sp=.100 if letter=='I' or letter=='V' and k==-1 else .240
            plate([(v-sp,k*.50),(v+sp,k*.50),(v+sp,k*.444),(v-sp,k*.444)])
        t+=w

# Compact grotesk station type. Curved steps are quadratic Beziers.
DIGITS={
'0':[(.31,0),(.31,.08),(.31,.45,0,.45),(-.31,.45,-.31,.08),(-.31,-.08),(-.31,-.45,0,-.45),(.31,-.45,.31,-.08),(.31,.035)],
'1':[(-.214,.274),(.041,.439),(.041,-.49)],
'2':[(-.293,.236),(-.226,.464,.02,.45),(.295,.437,.272,.197),(.27,.065,.117,-.078),(-.27,-.415),(.32,-.415)],
'3':[(-.252,.311),(-.19,.47,.04,.45),(.278,.432,.25,.24),(.23,.039,.023,.026),(-.075,.026),(.048,.026),(.309,.018,.287,-.22),(.259,-.465,-.014,-.448),(-.223,-.45,-.3,-.25)],
'4':[(.138,-.49),(.138,.44),(.095,.44),(-.306,-.178),(.326,-.178)],
'5':[(.269,.415),(-.20,.415),(-.239,.005),(-.13,.128,.043,.098),(.313,.067,.271,-.21),(.24,-.456,-.033,-.45),(-.231,-.453,-.302,-.279)],
'6':[(.234,.36),(.067,.521,-.13,.398),(-.306,.286,-.28,-.15),(-.249,-.47,.015,-.445),(.285,-.424,.271,-.16),(.242,.112,-.033,.08),(-.214,.066,-.27,-.143)],
'7':[(-.303,.412),(.305,.412),(-.126,-.492)],
'8':[(-.015,.024),(-.26,.069,-.259,.244),(-.242,.458,.01,.45),(.252,.433,.25,.235),(.248,.079,0,.023),(-.307,-.015,-.292,-.226),(-.262,-.468,.01,-.448),(.295,-.428,.28,-.193),(.265,-.022,-.042,.027)],
'9':[(.0,.0)]}
DIGITS['9']=[tuple(-p for p in item) for item in DIGITS['6']]

def lettering(B,x,z,d,num,h,m,weight=1):
    word=str(num)
    for k,ch in enumerate(word):
        offset=(k-(len(word)-1)/2)*.785
        path=[]
        for item in DIGITS[ch]:
            if len(item)==2: path.append(item)
            else:
                a,b=path[-1];c,e,f,g=item
                for j in range(1,9):
                    v=j/8; l=1-v
                    path.append((l*l*a+2*l*v*c+v*v*f,l*l*b+2*l*v*e+v*v*g))
        wide=.077*weight
        for i,(cx,cz) in enumerate(path):
            def normal(a,b):
                dx=b[0]-a[0]; dz=b[1]-a[1]
                return (dz/math.hypot(dx,dz),-dx/math.hypot(dx,dz))
            n=normal(path[max(0,i-1)],path[max(1,i)])
            p=normal(path[min(i,len(path)-2)],path[min(i+1,len(path)-1)])
            scale=wide/max(.84,1+n[0]*p[0]+n[1]*p[1])
            dx=(n[0]+p[0])*scale
            dz=(n[1]+p[1])*scale
            section=[(x+h*(cx+offset+sgn*dx)*.903,z+h*(cz+sgn*dz)) for sgn in (-1,1)]
            if i: B.poly(prev+section[::-1],d,0,m)
            prev=section

def chapter(B,parent,i,r,d,face,ink,n):
    roman=i in ROMAN
    railway=i in [0,2,4,5,7,9,14,15,17]
    secondary='wine' if face not in ('dark','green','black','oak') else 'gold'
    if railway:
        for rad in (.974,.861): B.hoop(0,0,d+.00018,r*rad,.006*r,ink,n)
    else:
        B.hoop(0,0,d+.00018,r*.975,.013*r,ink,n)
    for j in range(60):
        a=j*tau/60
        hour=j%5==0
        if i in (0,2,9,14) and hour:
            B.disc(sin(a)*r*.914,cos(a)*r*.914,d+.00028,r*.044,.00011,ink,16)
            if i in (0,9):
                B.disc(sin(a)*r*.914,cos(a)*r*.914,d+.00041,r*.021,.0001,face,12)
        else:
            width=(.047 if i in (1,5,10,15,16) else .032) if hour else (.013 if railway else .017)
            B.tick(0,0,d+.00027,r*.915,width*r,(.115 if railway or hour else .044)*r,a,ink)
    for j in range(1,13):
        a=j*pi/6
        rad=r*(.703 if roman else .72)
        x=rad*sin(a);z=rad*cos(a)
        if roman:
            roman_number(B,x,z,d+.00057,j,a,r*(.268 if i in [0,4,13,17] else .237),ink,1.26 if i in [0,4,13] else 1)
        elif i in (1,5,15):
            lettering(B,x,z,d+.00055,j,r*(.211 if i==5 else .215),ink,[1.22,.97,1.05][(1,5,15).index(i)])
        else:
            text(parent,str(j),x,z,d+.00053,r*(.371 if i in (3,10,16) else .33),ink,a if i in (6,8,10) else 0,.98 if i!=18 else .83,.11 if i in (3,16) else 0)
        if i in (5,1,16):
            text(parent,str(12+j),.507*r*sin(a),.507*r*cos(a),d+.00049,.112*r,secondary,0,.89)
        if i in (0,2,9,14):
            B.tick(0,0,d+.00072,r*.538,.019*r,.041*r,a,secondary)
    if roman or i in (5,10,18):
        for dr,k in [(0,.005),(.014,.009)]:
            B.hoop(0,0,d+.00042,(.56+dr)*r,k*r,secondary if i in (0,2,7,10,13) else ink,n)
    if i in [0,2,3,4,7,9,10,11,17]:
        B.rim(0,0,d+.00035,r*.492,.029*r,.0028,'brass' if i!=11 else 'silver',n)
        if i in [0,2,4,7,10,17]:
            B.disc(0,0,d+.00038,r*.461,.00065,'porcelain' if i==0 else 'gold' if i==2 else 'ivory' if i!=7 else 'straw',n)
            B.hoop(0,0,d+.00081,.443*r,.004*r,'ox',n)
    if i not in (6,13,14):
        line=('N°  8507','B E S A N Ç O N','N° 1097','RÉGULATEUR','PIERRE','HEURE  LÉGALE','LYON','N° 740','8 JOURS','MIDI','ÉCOLE','15 RUBIS','PARIS','','','RÉVEIL','RÉPÉTITION','N° 271','SONNERIE')[i]
        if i==5:
            text(parent,'HEURE',-.232*r,.217*r,d+.00106,r*.096,ink,0,.84)
            text(parent,'LÉGALE',.187*r,.217*r,d+.00106,r*.096,ink,0,.84)
        else:
            text(parent,line,0,.236*r,d+.00106,r*.087,'ink' if i in [4,10] else ink,0,.84)
        if i in (2,5,7,17,18):
            text(parent,['LYON','1898','BREVETÉ','','','QUAI  4'][i] if i<=5 else 'FRANCE',0,-.301*r,d+.0011,r*.076,'ox',0,.91)
            if i!=5: B.box(0,-.243*r,d+.00115,r*.124,r*.006,0,'ox')
    if i in (0,5,7,13,15):
        # forked hairline glaze cracks starting at the clamped rim
        a={0:2.85,5:.912,7:1.01,13:4.13,15:5.31}[i]
        for j in range(10):
            rr=.982-.024*j
            x=rr*r*sin(a);z=rr*r*cos(a)
            if j:
                B.line(lx,lz,x,z,d+.00094,r*.004,0,'dust')
                if j==5: B.line(x,z,x+.046*r,z-.055*r,d+.00094,r*.003,0,'ox')
            lx=x;lz=z
            a+=u(-.028,.018)
    if i in (2,5,7,15):
        a={2:pi/2,5:4*pi/3,7:pi,15:pi/2}[i]
        for j in range(7):
            x=r*(.72*sin(a)+u(-.027,.035));z=r*(.72*cos(a)+u(-.015,.041))
            B.poly([(x+r*u(.007,.024)*cos(q*tau/6),z+r*u(.006,.021)*sin(q*tau/6)) for q in range(6)],d+.00098,0,face if j!=3 else 'dust')

def complication(B,o,i,r,d):
    # Three independent little registers. The lunar disc moves less than a
    # thousandth of a degree in the shot; its phase is fixed.
    if i==0:
        z=-r*.264; rad=r*.157
        B.disc(0,z,d+.00164,rad,.00091,'navy',48)
        B.rim(0,z,d+.00213,rad,.0026,.0016,'gold',44)
        B.disc(.001,z+.002,d+.00217,.535*rad,.00018,'straw',32)
        B.disc(.005,z+.003,d+.00228,.492*rad,.0001,'navy',32)
        for j in range(9):
            a=j*tau/9
            star(B,rad*.705*sin(a),z+rad*.705*cos(a),d+.00239,.0021,'ivory',5,a)
        band(B,0,z,d+.00234,rad*.908,.003,pi-.992,pi+.992,'silver',12)
        for j in range(-3,4):
            B.tick(0,z,d+.00251,rad*.832,.001,.0027,pi+j*.287,'ink')
    elif i in [15,16]:
        z=-r*.315 if i==15 else -r*.311
        radius=.201*r if i==15 else .182*r
        B.disc(0,z,d+.00108,radius,.00068,'ivory',36)
        B.hoop(0,z,d+.00151,radius,.001,'ink',36)
        for j in range(24):
            B.tick(0,z,d+.00156,radius*.829,.00064,.003 if not j%6 else .0042,j*tau/24,'ink')
        B.tick(0,z,d+.00189,radius*.347,.0013,radius*.89,2.45 if i==15 else .69,'wine',.00041)
        B.disc(0,z,d+.00215,.0018,.0004,'ox',12)
    elif i==1:
        # Date aperture in the brushed dial.
        z=-.307*r
        B.box(0,z,d+.00076,.030,.018,.00094,'steel',.0004)
        B.box(0,z,d+.00123,.026,.014,.00034,'milk')
        text(o,'21',0,z,d+.00146,.0167,'ink')
    elif i in (2,17):
        # Thin engine-turned circles catch the edges of the chapter.
        for k in range(6):
            B.hoop(0,0,d+.00097,r*(.384+.009*k),r*.0032,'brass',64)
        for k in range(48):
            a=k*tau/48
            xx=r*.4*sin(a); zz=r*.4*cos(a)
            B.hoop(xx,zz,d+.00102,r*.031,.00062,'gold',12)

def hands(B,parent,i,r,d,ink,trim):
    # Spades, lozenges, Breguet eyes and station batons.
    style=[0,1,2,3,0,4,1,0,1,2,4,3,1,2,2,4,3,0,1][i]
    if i in (4,10): ink='blue'
    body=B
    for k,(angle,L) in enumerate([(((11+MINS[i]/60)/12*tau) if i!=STOPPED else 1.96,.551),(MINS[i]/60*tau,.911)]):
        if i==STOPPED and k: continue
        B=Batch()
        metal=('blue' if i in (0,2,7) else ink)
        if k and i in (2,3,7,8,18): metal='wine' if ink=='ink' else 'gold'
        layer=d+.004+.003*k
        def plate(pts,m,off=0):
            B.poly([rot(dx*r,dz*r,angle) for dx,dz in pts],layer+off,.00175 if off==0 else 0,m)
        w=.032 if k else .052
        if style==4:
            gap=.127 if i==5 else .20
            plate([(-w,-gap),(-w*.86,L),(.86*w,L),(w,-gap)],metal)
            if i in (10,15): B.tick(0,0,layer+.001,.52*r*L,w*r*.7,L*r*.58,angle,'ivory')
        else:
            B.tick(0,0,layer,r*(L*.37-.054),w*r*.85,r*(L*.74+.108),angle,metal,.0017)
            if style in (0,3):
                eye=(.068 if k else .088)
                center=L-.159 if k else L-.166
                cx,cz=rot(0,center*r,angle)
                B.rim(cx,cz,layer,r*eye,r*eye*.38,.0025,metal,24)
                plate([(-.012,center+eye*.82),(0,L),(.02,center+eye*.82)],metal)
                if style==0:
                    B.tick(0,0,layer,r*center,r*eye*.36,r*eye*2,angle,metal,.0016)
                    B.tick(0,0,layer,r*center,r*eye*2,r*eye*.36,angle,metal,.0016)
            else:
                tip=L-.192
                plate([(0,L),(-w*1.39,tip+.076),(-w*.83,tip),(-w*.37,tip-.067),(w*.37,tip-.067),(w*.83,tip),(w*1.39,tip+.076)],metal)
                plate([(0,L-.052),(-w*.51,tip+.076),(0,tip),(w*.51,tip+.076)],'gold',.00092)
                if style==2:
                    for j in (-1,1):
                        xx,zz=rot(j*.042*r,.181*r,angle)
                        B.rim(xx,zz,layer,.051*r,.018*r,.0024,metal,16)
            qx,qz=rot(0,-.108*r,angle)
            B.disc(qx,qz,layer,r*.032,.0021,metal,16)
        if i==5:
            for s in (-1,1):
                dx,dz=rot(s*r*w*.796,r*.384*L,angle)
                B.box(dx,dz,layer+.00094,.00139,r*.732*L,0,'steel' if s==1 else 'bluesteel',0,angle)
            for t in (.156,.283):
                xx,zz=rot(0,r*t,angle)
                B.disc(xx,zz,layer+.001,.00343,.001,'steel',14,.00043)
                B.box(xx,zz,layer+.00158,.0046,.00092,0,'ink',0,angle+.4)
        hand=B.end(('minutes_' if k else 'heures_')+'%02d'%i,parent)
        if i!=STOPPED:
            # True motion, about one and a half pixels on the main minute tip.
            freq=tau/(base.FPS*3600*(1 if k else 12))
            animate(hand,[(f,f*freq) for f in (-4,base.FRAMES+4)])
    B=body
    if i in SECOND:
        A=Batch()
        m='red' if i in (1,3,5,8,11,15,16) else 'wine' if i in (0,2,4,7,10) else 'gold'
        width=.020 if i in (0,1,2,5) else .024
        if i==0: m='red'
        A.tick(0,0,0,r*.327,width*r,1.22*r,0,m,.0018)
        if i%3==1: A.rim(0,-.258*r,0,.077*r,.021*r,.0026,m,24)
        elif i in (0,5,8,15,16): A.disc(0,-r*.25,0,r*.064,.002,m,24,.0007)
        else: A.box(0,-.241*r,0,.042*r,.19*r,.002,m)
        A.box(0,r*.796,.00023,width*1.57*r,.238*r,.002,m)
        if i in (0,1,2,5):
            A.box(-width*.344*r,r*.399,.00111,.00106,r*1.018,0,'old_copper' if i!=5 else 'rust')
            if i==5:
                A.disc(0,-r*.25,.00104,.012,.00029,'wine',24)
                A.rim(0,-r*.25,.00139,.0114,.00177,.0011,'red',24)
                A.disc(0,-r*.25,.0017,.0038,.00085,'nickel',16,.0003)
                A.box(0,r*.912,.00115,width*1.09*r,.024*r,.0005,'milk',.00017)
        sec=A.end('seconde_%02d'%i,parent,0,0,d+.010)
        angle=(i*2.39+.33)%tau if i!=5 else 1.56
        if i in (0,1,2):
            period,phase=REGULATORS[i][6:8]
            jump(sec,angle,tau*period/(120*base.FPS),period*.5,phase)
        elif i==4:
            jump(sec,angle,tau*WAGS[1][3]/(120*base.FPS),WAGS[1][3]/2,WAGS[1][4])
        elif i in (3,11,16):
            animate(sec,[(f,angle+f*tau/(60*base.FPS)) for f in (-4,base.FRAMES+4)])
        else:
            tick=base.FPS*(1+(.00059*sin(i*2.081) if i!=5 else 0))
            jump(sec,angle,tau/60,tick,(i*7.47)%24)
    B.disc(0,0,d+.0062,.071*r,.0123,ink,28,.001)
    if i==5:
        B.disc(0,0,d+.0124,.0118,.00168,'nickel',6,.00051)
    B.rim(0,0,d+.01245,.063*r,.012*r,.0024,'gold',24)
    screw(B,0,0,d+.0135,.039*r,'blonde' if i==5 else trim)

# The repair tickets come from different customers. A shared finish for
# all the brightwork of *one clock*, including the moving parts.
FINISH=['copper','chrome','greenish','gunmetal','greenish',
        'paint','copper','greenish','chrome','brown','brown','paint','copper',
        'brown','greenish','chrome','brown','polish','brown']

def finished_metal(name,colour,metal,rough,oxide,amount,scale):
    mat=M[name]=bpy.data.materials.new(P+name)
    p=craft.principled(mat)
    p.inputs['Base Color'].default_value=(*colour,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    craft.vary(mat,hue=.016,value=.225,rough=.216,scale=11,seed=scale*.081)
    nt=mat.node_tree
    # Bloom creeps into the pores in fields with sharper, very dark edges.
    noise=craft._noise(nt,scale,5,1.2,rough=.652).outputs['Fac']
    fine=craft._noise(nt,227,3,4.8,rough=.68).outputs['Fac']
    def clump(v): return craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',noise,v,clamp=True),11.2,clamp=True)
    b=craft._source(nt,p.inputs['Base Color'])
    c=craft._mix_color(nt,clump(amount-.035),b,(.096,.050,.028))
    c=craft._mix_color(nt,clump(amount),c,oxide)
    n=nt.nodes.new('ShaderNodeNewGeometry')
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(n.outputs['Normal'],xyz.inputs[0])
    up=craft._math(nt,'SUBTRACT',xyz.outputs['Z'],.36,clamp=True)
    dust=craft._math(nt,'MULTIPLY',up,fine)
    nt.links.new(craft._mix_color(nt,dust,c,(.352,.282,.188)),p.inputs['Base Color'])
    mask=craft._math(nt,'ADD',clump(amount),dust,clamp=True)
    nt.links.new(craft._math(nt,'SUBTRACT',metal,craft._math(nt,'MULTIPLY',mask,.37),clamp=True),p.inputs['Metallic'])
    nt.links.new(craft._math(nt,'ADD',craft._source(nt,p.inputs['Roughness'],'VALUE'),craft._math(nt,'MULTIPLY',mask,.38),clamp=True),p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00034
    bump.inputs['Strength'].default_value=.311
    nt.links.new(craft._math(nt,'ADD',noise,craft._math(nt,'MULTIPLY',fine,.53)),bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])

def fired_enamel(name,tint,scale,limit,r):
    mat=M[name]=bpy.data.materials.new(P+name)
    p=craft.principled(mat)
    p.inputs['Base Color'].default_value=(*tint,1)
    p.inputs['Roughness'].default_value=.379
    p.inputs['Coat Weight'].default_value=.17
    p.inputs['Coat Roughness'].default_value=.271
    craft.vary(mat,hue=.011,value=.156,rough=.167,scale=11.,seed=scale*.11)
    nt=mat.node_tree
    tex=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    # Object-space circular tide line under the rim along with isolated
    # rust blooms on old enamel. Each face has its own radius.
    vec=nt.nodes.new('ShaderNodeVectorMath')
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(1/r,0,1/r)
    nt.links.new(tex,vec.inputs[0])
    mag=nt.nodes.new('ShaderNodeVectorMath')
    mag.operation='LENGTH'
    nt.links.new(vec.outputs[0],mag.inputs[0])
    noise=craft._noise(nt,scale,6,5.11,rough=.705).outputs['Fac']
    fine=craft._noise(nt,241,3,3.17,rough=.652).outputs['Fac']
    def plus(a,b):return craft._math(nt,'ADD',a,b)
    def times(a,b):return craft._math(nt,'MULTIPLY',a,b)
    def step(a,b,c):return craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',a,b,clamp=True),c,clamp=True)
    edge=step(plus(mag.outputs['Value'],times(.25,noise)),.994,5.91)
    soil=plus(plus(noise,times(.24,fine)),times(edge,.151))
    paint=craft._source(nt,p.inputs['Base Color'])
    paint=craft._mix_color(nt,times(edge,.42),paint,(.342,.19,.071))
    paint=craft._mix_color(nt,times(step(soil,limit-.118,5.46),.58),paint,(.454,.241,.074))
    paint=craft._mix_color(nt,step(soil,limit+.088,9.03),paint,(.187,.059,.022))
    nt.links.new(paint,p.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00026
    bump.inputs['Strength'].default_value=.26
    nt.links.new(plus(fine,step(soil,limit+.067,8.)),bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])

def ageing():
    for args in [
       ('old_copper',(.612,.238,.089),.655,.347,(.098,.058,.042),.529,47),
       ('russet',(.384,.159,.043),.614,.427,(.111,.075,.041),.506,61),
       ('malachite',(.504,.292,.098),.62,.371,(.081,.271,.218),.531,37),
       ('sea_green',(.268,.192,.067),.576,.469,(.056,.179,.142),.45,49),
       ('ebonite',(.052,.069,.070),.327,.321,(.212,.105,.053),.615,38),
       ('bluesteel',(.146,.192,.209),.585,.294,(.077,.057,.052),.558,58),
       ('palladium',(.645,.683,.657),.623,.253,(.26,.236,.161),.597,57),
       ('blonde',(.756,.487,.183),.64,.266,(.198,.113,.059),.586,43),
       ('spun',(.811,.726,.509),.454,.415,(.249,.157,.074),.601,81),
       ('rule_worn',(.648,.412,.158),.506,.362,(.11,.208,.138),.585,89)]:
        finished_metal(*args)
    for i,tint,scale,limit,r in [
       (0,(.738,.573,.408),24,.777,.441*.38),
       (1,(.661,.704,.696),18,.81,.410*.38),
       (2,(.676,.476,.223),21,.652,.357*.38),
       (5,(.84,.756,.601),14,.789,.359*.815),
       (6,(.608,.477,.299),38,.671,.104*.756),
       (7,(.666,.694,.56),27,.745,.086*.756),
       (15,(.85,.752,.589),29,.626,.081),
       (17,(.793,.619,.416),32,.714,.073)]:
        name='glaze_%d'%i
        fired_enamel(name,tint,scale,limit,r)
        FACES[i]=name

def match_brass():
    table={
      'brown':dict(brass='russet',gold='old_copper',ox='ebonite',bronze='blonde'),
      'copper':dict(brass='old_copper',gold='blonde',ox='russet',silver='palladium'),
      'chrome':dict(brass='bluesteel',gold='palladium',ox='ebonite',silver='palladium',bronze='nickel',mirror='palladium'),
      'greenish':dict(brass='malachite',gold='blonde',ox='sea_green',silver='palladium',bronze='malachite'),
      'gunmetal':dict(brass='bluesteel',gold='blonde',ox='ebonite',silver='palladium',bronze='spun'),
      'paint':dict(brass='ebonite',gold='malachite',silver='bluesteel',ox='russet',black='ebonite'),
      'polish':dict(brass='blonde',gold='mirror',ox='old_copper')
    }
    for ob in C.objects:
        if ob.type!='MESH': continue
        root=ob
        while root.parent: root=root.parent
        i=root.get('catalogue')
        if i is None: continue
        mapping=table[FINISH[i]]
        for j,slot in enumerate(ob.data.materials):
            key=slot.name[len(P):]
            if key in mapping: ob.data.materials[j]=M[mapping[key]]

def glaze_damage(B,i,r,d):
    # A hairline fractures at the ferrule. The secondary branches get
    # thinner as they approach the hub. Avoid regular crackle everywhere.
    R=random.Random(380+i)
    if i in (0,1,2,5,6,7,15,17):
        for base_angle in {0:[2.846],1:[4.025],2:[5.38,3.902],5:[.915,3.612],6:[1.151,3.24],7:[1.011],15:[5.31],17:[3.91]}[i]:
            run=min(.084,r*.554)
            start=(.991*r*sin(base_angle),.991*r*cos(base_angle))
            def trail(origin,angle,length,w,steps,fork):
                x,y=origin
                for q in range(steps):
                    a=angle+R.uniform(-.446,.446)
                    b=length/steps*R.uniform(.64,1.346)
                    xx=x-b*sin(a);yy=y-b*cos(a)
                    ww=w*(1.-.724*q/steps)
                    B.line(x,y,xx,yy,d+.00131,ww,0,'umber' if q<steps-2 else 'dust')
                    B.line(x+ww*.703,y,xx+ww*.703,yy,d+.00130,ww*.55,0,'milk')
                    if fork and q in (3,7):
                        trail((x,y),angle+(1 if q==3 else -1)*R.uniform(.68,1.37),.489*length,ww*.69,6,False)
                    if q==0 or (fork and q==1):
                        scar(B,x,y,d+.00134,ww*3.95,ww*2.25,'rust',a)
                        scar(B,x,y,d+.00135,ww*2.53,ww*1.497,'dark',a)
                    x,y=xx,yy
            trail(start,base_angle+.185,run,.0023 if i==5 else .00182,11,True)
    # Sweat settles in arcs on the bottom lip. Rivet stains on the outer glass.
    if i in (0,1,2,3,4,5,6,7,13,15,17):
        for k in range(3 if i==5 else 2):
            a=R.uniform(1.975,4.166)
            wide=R.uniform(.134,.428)
            for j in range(17):
                v=a+j*wide/17
                width=R.uniform(.0018,.0059)*sin(pi*(j+.5)/17)
                band(B,0,0,d+.01864,r*1.015,width,v,v+wide/16.9,'sea_green' if i in (2,4,5,7) else 'russet',1)
                rr=r*1.014-R.uniform(0,.0075)
                scar(B,rr*sin(v),rr*cos(v),d+.01868,R.uniform(.0018,.0073),R.uniform(.0007,.0033),'verdigris' if j%4 else 'rust',v)
        for j in range(115 if i==5 else 46):
            a=R.uniform(-1.16,1.14)
            rr=r*R.uniform(1.001,1.029)
            scar(B,rr*sin(a),rr*cos(a),d+.01878,R.uniform(.001,.0083),R.uniform(.00082,.0029),'dust' if j%3 else 'card',a)
        for j in range(126 if i==5 else 41):
            a=R.gauss(2.19+i*.14,.685)
            rr=r*(.981-abs(R.gauss(.012,.048)))
            scar(B,rr*sin(a),rr*cos(a),d+.00075,R.uniform(.001,.004),R.uniform(.00052,.00253),'dust' if j%5 else 'rust',a)

def dial_work(B,o,i,r,d):
    if i==5:
        # Winged wheel transfer. Dark red and ochre lining in fired enamel.
        z=-.198*r
        B.hoop(0,z,d+.00131,.0154,.0029,'wine',36)
        B.hoop(0,z,d+.00136,.0118,.0012,'ox',32)
        for k in range(8): B.tick(0,z,d+.0014,.006,.00154,.011,k*pi/4,'wine')
        B.disc(0,z,d+.0015,.004,.0002,'wine',18)
        for s in [-1,1]:
            for k in range(3):
                p=.012+k*.001
                q=.055-.009*k
                yy=z+.0068-.0058*k
                B.poly([(s*p,yy),(s*q,yy+.008),(s*(q-.005),yy+.0035),(s*p,yy-.0037)],d+.00143,0,'wine')
        for j in range(12):
            a=(j+.5)*tau/12
            B.box(r*.518*sin(a),r*.518*cos(a),d+.00055,.004,.004,0,'wine',0,.7854+a)
        # Screws and marks from repainting. Slightly different indexed screws.
        for j,a in enumerate((.778,2.349,3.926,5.501)):
            xx=r*.834*sin(a);zz=r*.834*cos(a)
            B.disc(xx,zz,d+.00026,.0063,.00036,'dust',16)
            B.disc(xx,zz,d+.00056,.0047,.00045,'spun' if j!=2 else 'old_copper',16,.00022)
            B.box(xx,zz,d+.00089,.0079,.0015,0,'umber',0,.91+j*.744)
        for j in range(4):
            band(B,0,0,d+.00046,.984*r,.00115,j*pi/2+.018,(j+1)*pi/2-.003,'rust',42)
    if i==1:
        # Sunburst on the silvered regulator with the date window.
        B.disc(0,0,d+.00021,r*.433,.00033,'spun',88)
        B.hoop(0,0,d+.00051,r*.431,.0023,'blue',88)
        B.hoop(0,0,d+.00049,r*.459,.0013,'ox',88)
        for j in range(72):
            a=j*tau/72
            B.tick(0,0,d+.000505,r*.390,.00134 if j%3 else .0021,r*(.042 if j%3 else .066),a,'bronze')
        for j in range(12):
            a=j*pi/6
            B.disc(.875*r*sin(a),.875*r*cos(a),d+.00043,.0037,.00047,'old_copper',10)
        B.hoop(0,0,d+.00047,r*.592,.0011,'blue',88)
        for s in (-1,1):
            B.box(.0136*s,-.307*r,d+.00149,.0016,.017,0,'bronze')
            B.box(0,-.307*r+.0078*s,d+.00148,.027,.0019,0,'bronze')
    if i in (0,2,7,15,17):
        # Interrupted brass beads and dots in the engine-turned inner border
        for j in range(48):
            a=j*tau/48
            if j%4==0: continue
            B.box(.522*r*sin(a),.522*r*cos(a),d+.00139,r*.013,r*(.013 if j%2 else .020),0,'rust' if j%2 else 'bronze',0,a+.785)
    if i in (0,1,2):
        for s in (-1,1):
            cx=s*r*.293;cz=-.211*r
            B.hoop(cx,cz,d+.00063,.091*r,.0015,'ox',28)
            for j in range(7):
                B.tick(cx,cz,d+.00068,.10*r,.0014,.004,(-.27+j*.24)*s,'ox')
    glaze_damage(B,i,r,d)

def dial(B,parent,i,r,d):
    face=FACES[i]
    ink='ivory' if face in ['dark','black','green','oak'] else 'ink'
    trim='silver' if i in (1,4,10,11,16) else 'brass'
    n=144 if i==5 else 80 if r>.12 else 56
    B.disc(0,0,d-.012,r*1.043,.024,face,n)
    B.rim(0,0,d+.003,r*1.097,.104*r,.026,trim,n)
    B.rim(0,0,d+.011,r*1.037,.025*r,.011,'gold' if trim=='brass' else 'steel',n)
    B.rim(0,0,d+.016,r*1.019,.024*r,.005,'blonde' if i==5 else trim,n)
    chapter(B,parent,i,r,d,face,ink,n)
    complication(B,parent,i,r,d)
    dial_work(B,parent,i,r,d)
    if i not in (5,11,14,15,16):
        for sign in (-1,1):
            x=sign*.293*r;z=-.211*r
            B.disc(x,z,d+.00094,.062*r,.0004,'ink',24)
            B.rim(x,z,d+.00163,.074*r,.018*r,.0024,'ox',24)
            B.box(x,z,d+.002,.047*r,.047*r,.004,trim,.0005,u(-.6,.6))
    for j in range(3 if i!=5 else 6):
        a=j*tau/(3 if i!=5 else 6)+.26
        screw(B,r*1.056*sin(a),r*1.056*cos(a),d+.0142,min(.004,.022*r),trim if j else 'steel')
    hands(B,parent,i,r,d,ink,trim)
    if i not in MISSING_GLASS:
        rubbed_glass(B,i,r,d)
        # Single slightly bowed reflection surface, no extra refraction bounces.
        for j,(rad,dd) in enumerate([(1,.0173),(.78,.0204),(.44,.0226),(.16,.0235)]):
            k=len(B.v)
            B.v.extend((cos(a*tau/n)*rad*r,-d-dd,sin(a*tau/n)*rad*r) for a in range(n))
            if j: B.join(k-n,k,n,'glass',True)
        B.face(range(k,k+n),'glass',True)

def band(B,x,z,d,r,w,a,b,m,n=24):
    # Thin curved inlay, angles from 12 o'clock, positive clockwise.
    for k in range(n+1):
        A=a+(b-a)*k/n
        edge=[(x+rr*sin(A),z+rr*cos(A)) for rr in (r,r-w)]
        if k: B.poly(last+edge[::-1],d,0,m)
        last=edge

def arch(B,x,z,d,w,h,r,t,m,n=24):
    pts=[(x+w*cos(j*pi/n),z+h*sin(j*pi/n)) for j in range(n+1)]
    pts+=[(x+(w-r)*cos(j*pi/n),z+(h-r)*sin(j*pi/n)) for j in range(n,-1,-1)]
    B.poly(pts,d,t,m)

def finial(B,x,z,d,h,m,style=0):
    profiles=[
    [(.172,0),(.194,.064),(.194,.132),(.098,.194),(.073,.28),(.149,.36),(.206,.48),(.182,.585),(.112,.665),(.062,.73),(.124,.788),(.07,.90),(.013,1)],
    [(.237,0),(.244,.056),(.148,.164),(.146,.233),(.235,.31),(.251,.418),(.198,.52),(.097,.636),(.092,.701),(.174,.743),(.183,.799),(.128,.923),(.033,1)],
    [(.15,0),(.189,.09),(.182,.14),(.098,.285),(.081,.411),(.122,.503),(.138,.572),(.08,.62),(.142,.689),(.166,.77),(.14,.865),(.053,.943),(.014,1)]]
    B.turn(x,z,d,[(r*abs(h),y*h) for r,y in profiles[style%3][::1 if h>0 else -1]],m,18,True,True)
    B.disc(x,z+h*.124,d,.207*abs(h),.044*abs(h),'brass',16,.001,True)

def blossom(B,x,z,d,r,m,petals=8,leaf='ox'):
    for j in range(petals):
        a=j*tau/petals
        f=[(x+q,z+v) for q,v in (rot(nx*r,nz*r,a) for nx,nz in [(-.12,.22),(-.19,.63),(0,1),(.19,.63),(.12,.22)])]
        B.poly(f,d,.0025,leaf)
    B.disc(x,z,d+.002,r*.316,.005,m,16,.0016)
    B.hoop(x,z,d+.0046,r*.198,.06*r,'ox',12)

def hinge(B,x,z,d,k=1):
    B.box(x,z,d,.024*k,.039*k,.004,'ox',.001)
    for j in (-1,0,1):
        B.disc(x,z+.016*k*j,d+.004,.0046*k,.015*k,'brass' if j else 'gold',10,.0005,True)
    for s in (-1,1):
        screw(B,x+.0078*s*k,z+.011*s*k,d+.002,.00265*k)

def wire(B,pts,d,w,m):
    for (x,z),(a,b) in zip(pts,pts[1:]):
        B.line(x,z,a,b,d,w,w,m)

def chain(B,x,z,lo,d,heavy=False,m='brass'):
    if lo>=z: return
    # The long return chains are loose; alternate the planes of the soldered links.
    pitch=.0128 if heavy else .00984
    n=max(2,round((z-lo)/pitch))
    p=(z-lo)/n
    run=p*.279
    bore=p*.61
    wireR=p*.109
    tilt=.31*sin(x*131.46+z*37.63)+.22
    bend=.0036 if z-lo>.304 else .00062
    nseg=10
    profile=[(cos(tau*k/nseg),sin(tau*k/nseg)) for k in range(nseg)]
    for j in range(n):
        zz=z-(j+.5)*p
        f=(j+.5)/n
        xx=x+bend*sin(f*pi)*sin(tilt*3+f*1.45)
        a=tilt+(1.537 if j%2 else 0)+.079*sin(j*1.363)+f*.561
        dx,dy=cos(a),sin(a)
        k=len(B.v)
        for c,s in profile:
            # Diamond wire catches isolated pin highlights at these distances.
            for outward,side in [(1,0),(0,1),(-1,0),(0,-1)]:
                q=c*(run+wireR*outward)
                B.v.append((xx+dx*q-dy*wireR*side,-d+dy*q+dx*wireR*side,zz+s*(bore+wireR*outward)))
        for l in range(nseg):
            B.join(k+4*l,k+4*((l+1)%nseg),4,'ox' if j%17==3 else m,True)

def weight(B,x,z,d,r,h,m,wired=False):
    # z is the suspension loop. A spun sleeve, bottom cap and lead core.
    B.rim(x,z,d,r*.365,.0028,.004,'brass',12)
    prof=[(.32,-1),(.8,-.977),(.96,-.959),(1,-.92),(1,-.135),(.98,-.109),(.607,-.09),(.287,-.069),(.228,-.041)]
    B.turn(x,z,d,[(rr*r,v*h) for rr,v in prof],m,24,True,True)
    for f in (.918,.886,.148,.116):
        B.disc(x,z-f*h,d,r*1.023,.0037,'gold' if f in (.148,.886) else 'ox',24,.0008,True)
    if wired:
        for k in range(4):
            y=z-h*.46-k*.007
            B.line(x-r,y,x+r,y+u(-.02,.02),d+r,.0024,.0023,'steel')
        wire(B,[(x-r,z-h*.53),(x-r-.006,z-h*.62),(x-r+.003,z-h*.678)],d+r*.43,.002,'silver')

def wheel(parent,x,z,d,r,teeth,period,phase,sgn=1,patina=False,orientation=None):
    B=Batch()
    m='bronze' if not patina else 'nickel'
    n=teeth*2
    B.rim(0,0,0,.911*r,.172*r,.006,m,n)
    for j in range(teeth):
        a=j*tau/teeth
        B.poly([(r*f*sin(a+v*tau/teeth),r*f*cos(a+v*tau/teeth)) for v,f in [(-.405,.87),(-.185,1),(-.027,.996),(.305,.87)]],0,.004,m)
    for j in range(5):
        a=j*tau/5
        B.tick(0,0,0,.435*r,.085*r,.796*r,a,m,.004)
        B.tick(0,0,.00212,.485*r,.018*r,.525*r,a,'gold')
    B.disc(0,0,0,.241*r,.009,m,24,.002)
    B.disc(0,0,.004,.15*r,.009,'steel',16,.002)
    screw(B,0,0,.008,.090*r,'gold')
    B.disc(0,r*.813,.00322,r*.052,.001,'blue',10)
    B.hoop(0,0,.0031,r*.885,.00145,'mirror',n)
    B.hoop(0,0,.00311,r*.787,.0013,'nickel',n)
    for k in range(10):
        a=k*tau/10
        B.tick(0,0,.0047,.233*r,.003,.129*r,a,'steel',.005)
    for k in range(5):
        a=(k+.5)*tau/5
        B.disc(.834*r*sin(a),.834*r*cos(a),.0032,r*.038,.0006,'ox',8)
    B.rim(0,0,.00843,r*.135,.0018,.0015,'mirror',16)
    pin=B.end('roue_echappement',parent,x,z,d)
    if orientation is None: orientation=.053 if sgn<0 else .202
    jump(pin,orientation,sgn*tau/teeth,period/2,phase)

def star(B,x,z,d,r,m,arms=5,angle=0):
    B.poly([(x+r*(1 if k%2==0 else .413)*sin(angle+k*pi/arms),z+r*(1 if k%2==0 else .413)*cos(angle+k*pi/arms)) for k in range(arms*2)],d,0,m)

def lyre(B,length,d,r,i):
    # Embossed brass cheeks either side of the rods on the Henri II and the Comtoise.
    ink='gold' if i==4 else 'brass'
    for s in (-1,1):
        path=[]
        for j in range(43):
            f=j/42
            y=-length*(.131+.778*f)
            x=r*s*(.225+(.267 if i==1 else .394)*sin(f*pi)+.124*cos(2.91*pi*f))
            path.append((x,y))
        for j,(p,q) in enumerate(zip(path,path[1:])):
            B.line(*p,*q,d+.008,.0092,.007,ink,.0015)
            if j%2==0: B.disc(*q,d+.012,.0026,.002,'ox',10,.0005)
        for f in (.345,.707):
            cy=-length*f
            x=path[int(42*(f-.131)/.778)][0]
            B.line(x,cy,0,cy,d+.007,.007,.008,'brass',.0013)
            screw(B,x,cy,d+.012,.004,'silver')
    if i==4:
        zz=-length*.616
        B.disc(0,zz,d+.013,r*.507,.014,'brass',40,.003)
        B.rim(0,zz,d+.021,r*.508,.006,.006,'gold',40)
        B.disc(0,zz,d+.021,r*.432,.004,'green',36,.001)
        blossom(B,0,zz,d+.024,.029,'gold',7,'straw')
        for s in (-1,1):
            leaf(B,s*.017,zz+.022,d+.012,.044,s*.408,'brass','gold')
            leaf(B,s*.017,zz-.022,d+.012,.039,pi-s*.45,'gold','ox')

def pendulum_relief(B,i,length,d,r):
    if i==0:
        for j in range(48):
            a=tau*j/48
            B.tick(0,-length,d+.016,.913*r,.0024,.0067,a,'ox')
            if j%6==0:
                B.disc(r*.817*sin(a),-length+r*.817*cos(a),d+.026,.0028,.002,'gold',10,.0008)
        B.rim(0,-length,d+.023,r*.842,.002,.002,'gold',64)
    elif i==1:
        # Broad engine-turned facets on the black regulator's bob
        for j in range(32):
            a=j*tau/32
            for s in (-1,1):
                n=len(B.v)
                for k,rr,y in [(0,.394,.0352),(s,.496,.0347),(s*.17,.648,.0318)]:
                    B.v.append((sin(a+k*pi/32)*r*rr,-d-y,-length+cos(a+k*pi/32)*r*rr))
                B.face((n,n+1,n+2),'brass' if s<0 else 'gold')
        B.rim(0,-length,d+.031,r*.64,.002,.003,'gold',56)
    elif i==2:
        # A later replacement, silvered steel with a scalloped edge.
        for j in range(16):
            a=j*tau/16
            x=r*.509*sin(a); z=-length+r*.509*cos(a)
            B.rim(x,z,d+.034,.0096,.0038,.003,'silver',16)
            B.disc(x,z,d+.036,.0026,.0021,'ox',12)
        B.rim(0,-length,d+.037,r*.36,.004,.003,'brass',48)
    elif i==3:
        B.disc(0,-length,d+.038,r*.548,.006,'navy',48,.0013)
        B.rim(0,-length,d+.041,r*.568,.0023,.002,'gold',48)
        B.disc(-.006,-length+.003,d+.042,r*.29,.002,'ivory',30)
        B.disc(0,-length+.007,d+.043,r*.269,.0013,'navy',30)
        for j in range(7):
            a=j*.8-.23
            star(B,sin(a)*r*.413,-length+cos(a)*r*.413,d+.044,.0036 if j!=2 else .0062,'gold',5,.23)
        for j in range(12):
            a=j*tau/12
            x,z=rot(0,r*.936,a)
            B.disc(x,z-length,d+.005,.013,.009,'ox',14,.004)
            B.disc(x,z-length,d+.009,.009,.005,'gold',14,.002)
    else:
        # Pierced rococo border and rosettes, hand-painted flower heads.
        for j in range(12):
            a=(j+.5)*tau/12
            xx=r*.918*sin(a);zz=-length+r*.918*cos(a)
            B.rim(xx,zz,d+.016,.014,.0048,.006,'brass',18)
            if j%2: B.disc(xx,zz,d+.019,.006,.005,'wine',14,.002)
        B.disc(0,-length,d+.039,r*.607,.007,'ivory',48,.002)
        B.rim(0,-length,d+.042,r*.604,.003,.004,'gold',48)
        for j,(x,z,hue) in enumerate([(-.02,-.006,'wine'),(.015,.016,'wine'),(.021,-.011,'sky'),(-.01,.013,'navy')]):
            B.line(0,-length-.025,x,-length+z,d+.0429,.002,.0005,'green')
            for s in (-1,1):
                B.line(x*.65,-length-.014+z*.43,x*.65+s*.009,-length-.006+z*.43,d+.0432,.004,.00062,'green')
            blossom(B,x,-length+z,d+.044,.012 if j<2 else .009,'ochre',6,hue)

def anchor(parent,x,z,d,r,period,phase):
    # Pivoted pallet, centred with the rod. The arbor sits behind the bridge.
    B=Batch()
    for s in (-1,1):
        B.line(0,0,s*r*.569,r*.17,0,.008,.006,'steel',.0015)
        B.line(s*r*.569,r*.17,s*r*.745,r*.444,0,.007,.006,'brass',.0011)
        B.box(s*r*.685,r*.454,0,r*.19,.006,.007,'wine',.001,s*.43)
    B.disc(0,0,.001,r*.175,.008,'brass',18,.002)
    screw(B,0,0,.005,.003,'steel')
    o=B.end('ancre',parent,x,z,d)
    animate(o,[(f,.157*sin((f-phase)*tau/period)) for f in range(-2,base.FRAMES+3)])

def pendulum(parent,i,length,d,r,period,phase,swing):
    # Temperature compensator on the Vienna, lyre rods on two others.
    B=Batch()
    m=['bronze','bronze','brass','silver','gold'][i]
    rods=[5,3,1,5,1][i]
    for j in range(rods):
        u0=(j-(rods-1)*.5)
        xx= u0*r*.119
        dx=xx*(1.76 if i in [1,3] else 1)
        B.line(xx,-.021,dx,-length,d,.0056 if rods>1 else .013,.007,'silver' if j%2 else m,.0011)
    if i in (1,4): lyre(B,length,d,r,i)
    for f in (.06,.374 if i!=2 else .58,.813):
        w=rods*.0123 if rods>1 else .021
        B.box(0,-length*f,d,w,.012,.011,'gold',.0022)
        for s in (-1,1): screw(B,s*w*.368,-length*f,d+.005,.0025,'steel')
    B.disc(0,0,d,.017,.009,'steel',24,.002)
    for y in (.0,.014): B.rim(0,-length,d+y,r*(1 if y==0 else .937),r*.036,.006,'brass',64)
    B.turn(0,-length,d,[(r*.78,-.015),(r*.94,-.008),(r,.0),(r*.96,.010),(r*.87,.02),(r*.69,.029),(r*.42,.035),(r*.19,.037)],m,80,True)
    B.rim(0,-length,d+.029,r*.712,r*.031,.004,'ox' if i!=1 else 'steel',64)
    B.rim(0,-length,d+.030,r*.676,r*.016,.004,'mirror',64)
    B.turn(0,-length,d,[(r*.925,.0139),(r*.916,.0167),(r*.885,.0205),(r*.867,.0215)],'mirror' if i!=1 else 'nickel',72)
    B.rim(0,-length,d+.026,r*.804,.0023,.003,'bronze',72)
    if i==0:
        # Gilded eight-point compass rose inlaid in the convex face
        for j in range(16):
            a=j*tau/16;rad=r*(.654 if j%2==0 else .427)
            for s in (-1,1):
                B.poly([(xx,zz-length) for xx,zz in (rot(nx,nz,a) for nx,nz in [(0,.11*r),(.089*s*r,.194*r),(0,rad)])],d+.0375,.001,'ox' if s<0 else 'gold')
        B.disc(0,-length,d+.036,r*.193,.006,'steel',24,.002)
        B.disc(0,-length,d+.039,r*.107,.006,'gold',24,.002)
    elif i in (1,3,4):
        B.rim(0,-length,d+.037,r*.373,.005,.006,'brass',48)
        blossom(B,0,-length,d+.038,r*.312,'gold',8,'ox' if i!=3 else 'brass')
        for k in range(18 if i!=1 else 32):
            a=k*tau/(18 if i!=1 else 32)
            B.tick(0,-length,d+.0325,r*.792,.002,.009,a,'ox')
    else:
        B.disc(0,-length,d+.036,r*.259,.009,'silver',32,.003)
        screw(B,0,-length,d+.041,.007)
    pendulum_relief(B,i,length,d,r)
    B.turn(0,-length-r,d,[(.004,-.038),(.004,.019)],'brass',10,True,True)
    B.turn(0,-length-r-.014,d,[(.008,-.006),(.014,-.003),(.014,.003),(.008,.006)],'gold',18,True,True)
    if i in (0,1):
        # Beat pointer swings behind the index arc, cranked forward below the nut.
        B.box(0,-length-r-.036,d+.015,.006,.008,.035,'bronze',.001)
        B.poly([(-.006,-length-r-.032),(0,-length-r-.057),(.006,-length-r-.032)],d+.032,.004,'nickel')
        B.poly([(-.003,-length-r-.038),(0,-length-r-.057),(.003,-length-r-.038)],d+.0342,0,'wine')
    ob=B.end('balancier_%02d'%i,parent)
    animate(ob,[(f,math.asin(swing/length)*sin((f-phase)*tau/period)) for f in range(-2,base.FRAMES+3)])

def amplitude_scale(B,o,L,w,d,lo):
    # Reverse etched arc on a curved metal plaque between the glass and bob.
    mid=-L-w*.214-.038
    for j in range(44):
        a=pi-.26+j*.52/44;b=a+.52/44
        B.poly([(rr*sin(theta),mid+.435+rr*cos(theta)) for rr,theta in [(.468,a),(.468,b),(.435,b),(.435,a)]],d-.044,.0034,'spun' if w>.427 else 'blonde')
    for r in (.437,.466):
        band(B,0,mid+.435,d-.04222,r,.0014,pi-.26,pi+.26,'ox',46)
    for j in range(-10,11):
        a=pi+j*.021
        B.tick(0,mid+.435,d-.04184,.448,.0019,.017 if j%5==0 else .01,a,'ink')
        if not j%5:
            text(o,str(abs(j)),sin(a)*.461,mid+.435+cos(a)*.461,d-.04169,.0107,'ink',a-pi,.826)
    for j in range(-10,10):
        B.tick(0,mid+.435,d-.04193,.443,.0007,.006,pi+(j+.5)*.021,'ox')
    for s in (-1,1):
        x=s*.11;z=mid-.002
        # Brass fixing blocks at the stationary foot, with turned stanchions
        h=z-lo-.027
        B.box(x,lo+.035,d-.06,.046,.011,.046,'walnut',.002)
        B.box(x,lo+.042,d-.062,.04,.005,.042,'brass',.002)
        B.turn(x,lo+.042,d-.055,[(.011,0),(.011,.006),(.007,.009),(.004,h*.454),(.008,h-.025),(.009,h-.017),(.006,h-.013)],'brass',16,True,True)
        B.disc(x,z,d-.054,.008,.024,'ox',16,.001)
        screw(B,x,z,d-.041,.004,'silver')
        for j in (-1,1):
            B.disc(x+.013*j,lo+.045,d-.049,.003,.002,'steel',10,.0006,True)

# Short banks of tuned rods and independent hammers are recessed behind the
# pendulum. The later black case is fitted with a different strike.
def chimes(B,o,i,w,d,L,lo):
    a=w*.5
    if i==2:
        # leather damping stop and felt cradle of the short gong
        B.box(.076,lo+.069,.044,.063,.022,.014,'oak',.002,-.105)
        B.box(.077,lo+.075,.052,.044,.012,.007,'wine',.002,-.105)
        B.line(.103,lo+.07,.093,lo+.160,.056,.004,.006,'gold',.001)
        B.disc(.093,lo+.16,.056,.007,.012,'silver',12,.001)
        return
    pitch=.0143 if i else .013
    count=5 if i else 3
    mid=.085 if i else -.118
    plate=.086 if i else .064
    z=lo+.077 if i else lo+.102
    # Fixed bottom block. Ends of rods are turned and knurled.
    B.box(mid,z,.047,plate,.055,.015,'black',.004)
    B.box(mid,z,.056,plate-.006,.037,.009,'bronze',.002)
    B.box(mid,z-.003,.061,plate-.011,.028,.003,'ox',.001)
    for s in (-1,1):
        B.disc(mid+s*(plate/2-.011),z-.003,.063,.005,.003,'gold',12,.0004)
        screw(B,mid+s*(plate/2-.011),z-.003,.065,.0034,'blue')
    text(o,'GONG' if i else 'III',mid,z-.003,.0629,.012,'straw',0,.8)
    for k in range(count):
        x=mid+(k-(count-1)/2)*pitch
        h=(.413 if i else .491)-k*(.037 if i else .053)
        dep=.0479
        finish=['nickel','steel','bronze','silver','nickel'][k]
        B.turn(x,z,dep,[(.0031,h-.005),(.0031,h),(.0023,h+.0007)],'brass',10,True,True)
        B.disc(x,z+.5*h,dep,.00285,h,finish,10,.00065,True)
        B.disc(x,z+.025,dep,.005,.024,'bronze',10,.0008,True)
        for p in range(2):
            B.disc(x,z+.032+p*.003,dep,.00535,.0013,'ox',10,0,True)
        # Hammer springs and felt-covered strikers
        zz=z+.107+.005*k
        B.line(x-.003,zz-.068,x,zz,.058,.0033,.004,'bronze',.0009)
        B.disc(x,zz,.059,.0057,.010,'nickel',12,.001)
        B.disc(x,zz,.053,.00595,.002,'wine' if k!=1 else 'card',10)
        B.disc(x-.003,zz-.068,.057,.005,.013,'steel',12,.0007)
        B.line(x-.003,zz-.068,x-.003,zz-.102,.061,.0023,.003,'brass')
    # Slender brass guide and retaining screws
    B.box(mid,z+.074,.056,plate-.016,.007,.006,'bronze',.001)
    for s in (-1,1): screw(B,mid+s*(plate/2-.012),z+.074,.059,.003,'silver')
    if i:
        # The return is held by an old pendulum shipping clip. Unlatched.
        B.box(-.094,lo+.201,.047,.069,.022,.014,'rose',.003)
        B.box(-.094,lo+.201,.056,.059,.013,.005,'brass',.001)
        B.line(-.111,lo+.202,-.132,lo+.153,.061,.008,.005,'nickel',.001)
        B.rim(-.132,lo+.151,.061,.011,.003,.005,'nickel',16)
        for xx in (-.111,-.078): screw(B,xx,lo+.201,.062,.004,'blue')
    else:
        # Small pinned note inside the case. A pencil graph of beat error.
        cx=.101;cz=-L+.148
        dog_ear(B,cx,cz,.04,.067,.078,'card',-.064)
        for k in range(7):
            B.box(cx,cz+(k-3)*.008,.04055,.054,.0008,0,'rust',0,-.064)
        B.box(cx,cz-.006,.04061,.0011,.054,0,'pencil',0,-.064)
        for k in range(5):
            p=(cx+.015*cos(1.54*k),cz-.026+k*.008)
            q=(cx+.015*cos(1.54*(k+1)),cz-.018+k*.008)
            B.line(*p,*q,.04067,.0017,0,'blue')
        text(o,'ESSAI',cx,cz+.029,.04072,.012,'wine',-.064,.95,.1)
        screw(B,cx-.025,cz+.031,.041,.0032,'silver')

def lift_trains(B,i,w,d,rw,z):
    # Recessed brass bearing plates with narrow raised fillets below the
    # arbors. The pinion teeth and spoke lining rotate with each wheel.
    for sign in (-1,1):
        x=sign*.814*rw
        h=z+(.004 if sign>0 else 0)
        bx=sign*1.936*rw
        B.line(bx,z+.056,x,h,d-.022,.022,.016,'bronze',.003)
        B.line(bx,z+.056,x,h,d-.012,.003,.005,'gold',.001)
        B.disc(bx,z+.056,d-.007,.013,.023,'brass',16,.002)
        screw(B,bx,z+.056,d+.006,.005,'silver')
        B.rim(x,h,d-.009,rw*.364,.006,.006,'bronze',24)
    # Escapement pallet arbor on an asymmetric swan neck bridge.
    cx=-rw*.814; cz=z-rw*1.176
    for k in range(2):
        pts=[]
        for j in range(13):
            f=j/12
            xx=cx-rw*(1.436*f+.22*sin(pi*f))
            zz=cz+(z+.036-cz)*(1-cos(f*pi*.5))
            pts.append((xx,zz+.005*k))
        wire(B,pts,d-.015+.002*k,.009 if not k else .003,'brass' if not k else 'gold')
    B.disc(cx,cz,d-.005,.014,.029,'nickel',16,.001)
    # Catch the light on the exposed edge of the bridge.
    B.box(0,z+.034,d+.013,rw*2.49,.002,.002,'gold',.0006)
    for s in (-1,1):
        x=s*rw*.625
        B.box(x,z+.038,d+.012,rw*.32,.018,.009,'bronze',.002)
        B.disc(x,z+.038,d+.017,.006,.002,'ox',14,.0008)
        B.disc(x,z+.038,d+.018,.0036,.003,'garnet',12,.001)

def weight_fittings(B,x,z,d,r,h,wired,serial):
    # Rolled shoulders, swaged handle, a brass number in the lead.
    B.box(x,z-h*.066,d,.011,.014,.013,'bronze',.002)
    B.disc(x,z-.10*h,d,r*.81,.005,'nickel' if serial==1 else 'bronze',20,.001,True)
    for f in (.177,.843):
        B.disc(x,z-f*h,d,r*1.012,.002,'ox',20,.0006,True)
        B.disc(x,z-(f+.019)*h,d,r*1.014,.0018,'bronze',20,.0004,True)
    if wired:
        # Taut wire wound around a split sleeve and knotted to the left.
        B.line(x-.008,z-.232*h,x-.012,z-.668*h,d+r*.93,.002,.002,'umber')
        for j in range(3):
            pts=[]
            for k in range(13):
                v=k*pi/12
                pts.append((x-r*1.02*cos(v),z-.413*h-.011*j+(.005-.009*j)*cos(v),d+r*1.035*sin(v)))
            for p,q in zip(pts,pts[1:]):
                B.line(*p[:2],*q[:2],.5*(p[2]+q[2]),.0027,.0037,'nickel')
        B.rim(x-r*.94,z-.51*h,d+r*.364,.007,.003,.007,'silver',12)
        wire(B,[(x-r,z-.53*h),(x-r-.009,z-.588*h),(x-r-.011,z-.65*h),(x-r-.017,z-.676*h)],d+r*.39,.0025,'nickel')
    elif r>.02:
        zz=z-h*.294
        B.disc(x,zz,d+r,.0103,.0019,'ox',20,.0005)
        B.rim(x,zz,d+r+.001,.0106,.00165,.002,'bronze',18)
        roman_number(B,x,zz,d+r+.00122,serial+1,0,.011,'straw',1.23)
        for s in (-1,1):
            B.line(x+.006*s,zz-.019,x+.006*s,z-.74*h,d+r*.99,.00156,.0017,'gold')
            B.box(x+.006*s,z-.74*h,d+r*.994,.005,.005,.0017,'bronze',.0005,.785)

def works(o,i,w,d,L,lo,period,phase):
    B=Batch()
    # Sound board and the return of the gong
    a=w/2
    B.box(0,(lo-a)*.5,.034,w-.057,-a-lo,.009,['black','rose','black'][i],.003)
    for s in (-1,1):
        B.box(s*(a-.048),(lo-a)*.5,.040,.006,-a-lo,.008,'oak',.001)
    clock_interior(B,i,w,L,lo,d)
    state=rng.getstate()
    chimes(B,o,i,w,d,L,lo)
    rng.setstate(state)
    last=None
    for j in range(285):
        aa=j*tau/67
        r=w*(.298-.019*j/67)
        xx=-r*cos(aa); zz=-L+.046+r*sin(aa)
        if last: B.line(*last,xx,zz,.046,.0033,.003,'steel')
        last=(xx,zz)
    count=[3,2,2][i]
    for j,x in enumerate([[-.127,0,.126],[-.101,.099],[-.112,.113]][i]):
        top=-a-(.049,.102,.152)[j] if i!=2 else -a-.041-j*.056
        if i==0 and j==0: top-=.091
        dep=.083 if i!=2 else .064
        radius=w*(.061 if i!=2 else .046)
        h=w*(.41 if i!=2 else .306)
        chain(B,x,-a+.04,top,dep,i==0,'gold')
        weight(B,x,top,dep,radius,h,'gold' if (j+i)%2 else 'brass',i==0 and j==2)
        weight_fittings(B,x,top,dep,radius,h,i==0 and j==2,j+i)
        xt=x+radius*(1.22 if x<0 else -1.22)
        chain(B,xt,-a+.03,lo+.109+abs(x)*.4,dep-.011,False)
        B.rim(xt,lo+.106+abs(x)*.4,dep-.011,.009,.002,.003,'brass',12)
    # Exposed train sits behind the glass, in front of the rod.
    dep=d-.049
    rw=w*(.129 if i!=2 else .103)
    z=-a-.047
    B.box(0,z+.025,dep-.017,w*.52,.016,.023,'ox',.003)
    for s in (-1,1):
        x=s*rw*.814
        wheel(o,x,z if s==-1 else z+.004,dep,rw*(1 if s<0 else .72),25 if s<0 else 18,period,phase,s,s>0 and i==1)
        B.line(x,z,s*rw*1.971,z+.063,dep-.009,.02,.009,'brass',.003)
        B.disc(x,z,dep-.014,.013,.029,'ox',16)
    # Smaller intermediate wheel. One pitch each half-period with matching
    # pitch circles on the 18 and 14 tooth wheels. Stagger the bearing angles.
    angle=(2.16,1.974,2.376)[i]
    pitch=.945*(18+14)/25*rw
    x=.814*rw+pitch*sin(angle);zz=z+.004+pitch*cos(angle)
    tooth=((angle-.202)*18/tau)%1
    facing=(angle+pi-(.32-tooth)*tau/14)%(tau/14)
    B.line(1.26*rw,z+.025,x,zz,dep-.012,.012,.012,'brass',.002)
    B.disc(x,zz,dep-.006,.009,.018,'ox',16,.002)
    wheel(o,x,zz,dep,rw*.56,14,period,phase,-1,False,facing)
    B.rim(1.42*rw,z+.01,dep-.004,rw*.19,.004,.009,'brass',18)
    screw(B,1.42*rw,z+.01,dep,.003,'silver')
    # Pallets rock on a lower arbor, in full view through the door
    anchor(o,-rw*.814,z-rw*1.176,dep+.014,rw,period,phase)
    B.disc(-rw*.814,z-rw*1.176,dep+.007,.011,.018,'brass',18,.002)
    B.line(-rw*1.854,z-.012,-rw*.814,z-rw*1.176,dep-.004,.012,.008,'ox',.002)
    B.box(0,z+.038,dep+.009,rw*2.47,.010,.007,'brass',.001)
    for s in (-1,1):
        screw(B,s*rw,z+.038,dep+.012,.003,'silver')
    state=rng.getstate()
    lift_trains(B,i,w,dep,rw,z)
    rng.setstate(state)
    if i!=2: amplitude_scale(B,o,L,w,d,lo)
    B.end('mecanique',o)

def post(B,x,lo,hi,d,r,style,m):
    # Lathe turned pilasters with brass ferrules.
    h=hi-lo
    neck=min(.071,.19*h)
    mould=[(1.21,0),(1.21,.13),(.926,.16),(.836,.244),(1.11,.32),(1.17,.41),(.962,.516),(.88,.635),(.87,.74),(1.075,.813),(.94,.897),(.77,1)]
    if style==1:
        mould=[(1.24,0),(1.24,.16),(1.01,.19),(.98,.475),(1.17,.516),(1.17,.6),(.87,.654),(.85,1)]
    prof=[(q*r,n*neck) for q,n in mould]+[(q*r,h-n*neck) for q,n in mould[::-1]]
    B.turn(x,lo,d,prof,m,20,True,True)
    for s in (-1,1):
        for k,c in [(.2,'brass'),(.657,'gold'),(.724,'ox')]:
            B.disc(x,lo+h*.5+s*(h*.5-neck*k),d,r*(1.12 if k<.3 else .981),.0048,c,18,.0009,True)
    a=lo+neck; b=hi-neck
    if style==0:
        for j in range(4):
            pts=[]
            for k in range(94):
                f=k/93
                angle=f*tau*4+j*tau/4
                pts.append((x+.778*r*sin(angle),a+(b-a)*f,d+.778*r*cos(angle)))
            for j1,j2 in zip(pts,pts[1:]):
                if j1[2]<d and j2[2]<d: continue
                B.line(*j1[:2],*j2[:2],.5*(j1[2]+j2[2]),.0031,.0032,'oak')
    else:
        for j in (-1,0,1):
            B.box(x+r*.48*j,(a+b)/2,d+(.78-.14*abs(j))*r,.003,b-a,.003,'dark' if j else 'brass',.0006)

def frieze(B,x,z,d,w,h,m,n,broken=False):
    B.box(x,z,d,w,h,.02,m,.001)
    for k in range(n):
        xx=x+w*((k+.5)/n-.5)
        if broken and k==n-2:
            B.poly([(xx-w*.42/n,z+h*.5),(xx+w*.37/n,z+h*.5),(xx+w*.37/n,z-h*.34)],d+.011,.011,'oak')
            continue
        B.box(xx,z,d+.009,w*.68/n,h*.95,.012,m,.0016)

def service_seal(B,o,x,z,d,year,colour,angle):
    # Small dated service seals on the inside of the lower glass.
    B.disc(x,z,d,.021,.00058,'card',32)
    B.hoop(x,z,d+.00031,.020,.0014,colour,32)
    B.hoop(x,z,d+.00034,.017,.00058,colour,32)
    for s in (-1,1):
        for j in (-1,0,1):
            xx,zz=rot(.006*j,.011*s,angle)
            star(B,x+xx,z+zz,d+.00043,.0021,colour,5,angle)
    text(o,year,x,z,d+.00051,.012,colour,angle,.93,.08)

def regalia(B,o,i,w,d,lo,m):
    a=w/2
    edge=['black','rose','rose'][i]
    trim=['brass','silver','gold'][i]
    if i==0:
        # Broken arch with a raised boss
        top=a+.035
        arch(B,0,top,d*.58,.175,.106,.037,d*.83,m)
        arch(B,0,top,d+.006,.187,.113,.012,.017,edge)
        arch(B,0,top,d+.016,.178,.103,.0035,.006,'brass')
        B.disc(0,top+.04,d,.048,.032,'rose',48,.006)
        B.rim(0,top+.016,d+.016,.04,.006,.011,'brass',40)
        blossom(B,0,top+.034,d+.022,.035,'brass',10,'oak')
        finial(B,0,top+.10,d-.028,.079,edge)
        for s in (-1,1):
            finial(B,s*(a-.013),top-.005,d-.026,.083,m,1)
            finial(B,s*(a-.025),lo-.02,d-.029,-.076,m,2)
        frieze(B,0,a+.006,d+.022,w+.017,.023,m,25,True)
        # Drop moulding shaped to a shallow tri-lobed skirt
        pts=[(w*f,lo-.02-t) for f,t in [(-.42,0),(-.42,.019),(-.334,.029),(-.317,.052),(-.14,.055),(-.082,.075),(0,.082),(.082,.075),(.14,.055),(.317,.052),(.334,.029),(.42,.019),(.42,0)]]
        B.poly(pts,d*.5,d-.023,m)
        for p1,p2 in zip(pts,pts[1:]): B.line(*p1,*p2,d-.01,.006,.011,'black',.001)
        blossom(B,0,lo-.063,d-.006,.033,'gold',9,'oak')
    elif i==1:
        # Art-deco stepped hood with nickel strips and sunrise inlay
        for k in range(3):
            B.box(0,a+.034+k*.023,d*.49,w-.062*k,.027,d*.96,edge if k==1 else m,.0045)
            B.box(0,a+.028+k*.023,d*.976,w-.066*k-.013,.003,.006,trim,.001)
        for s in (-1,1):
            finial(B,s*(a-.019),a+.042,d-.023,.054,'black',2)
        for j in range(13):
            A=(j-6)*.208
            B.tick(0,a+.018,d+.012,.044,.0038,.044,A,'brass',.003)
        B.disc(0,a+.024,d+.017,.027,.009,'ox',42,.003)
        B.rim(0,a+.024,d+.023,.024,.004,.007,trim,32)
        B.poly([(-a+.012,lo-.021),(a-.012,lo-.021),(a-.033,lo-.046),(.061,lo-.056),(0,lo-.094),(-.061,lo-.056),(-a+.033,lo-.046)],d*.451,d*.893,m)
        for s in (-1,1):
            B.line(s*(a-.04),lo-.023,0,lo-.072,d*.903,.006,.007,trim,.001)
    else:
        frieze(B,0,a+.006,d+.022,w+.019,.022,m,19)
        frieze(B,0,lo-.019,d+.006,w-.001,.023,edge,17,True)
        for s in (-1,1):
            finial(B,s*(a-.021),lo-.026,d-.012,-.045,edge,1)
            arch(B,s*a*.732,a+.031,d*.427,.043,.022,.015,d*.812,edge,14)
    # Recessed spandrels and dentilled dial surround
    for s in (-1,1):
        for k in (-1,1):
            x=s*(a-.062)
            z=k*(a-.052)
            if i==1:
                B.poly([(x-.023,z),(x,z-.028),(x+.023,z),(x,z+.028)],d-.014,.013,'rose')
                B.poly([(x-.016,z),(x,z-.021),(x+.016,z),(x,z+.021)],d-.006,.004,'brass')
            else:
                B.rim(x,z,d-.011,.023 if i==0 else .018,.004,.016,edge,24)
                blossom(B,x,z,d-.005,.020 if i==0 else .014,trim,6,'brass')
    B.rim(0,0,d-.003,w*.445,.018,.029,edge,88)
    B.rim(0,0,d+.011,w*.437,.0028,.003,trim,88)
    if i==0:
        for j in range(88):
            aa=tau*j/88
            B.disc(sin(aa)*w*.43,cos(aa)*w*.43,d+.011,.0036,.005,'brass',10,.001)
    for h in (a,-a,lo):
        B.box(0,h-.014,d+.013,w+.012,.006,.014,edge,.0018)
        B.box(0,h-.011,d+.021,w+.006,.0025,.003,trim,.0007)
    for s in [-1,1]:
        x=s*(a-.0153)
        post(B,x,-a+.019,a-.021,d+.01,.0153,i,m)
        post(B,x,lo+.035,-a-.017,d+.01,.016,i if i!=0 else 2,m if i!=2 else edge)
        B.box(x-s*.018,(lo-a)*.5,d+.001,.006,-lo-a,.012,trim,.0014)
        B.box(x-s*.021,(lo-a)*.5,d+.002,.0028,-lo-a,.008,edge,.001)
        for j in (0,1):
            out=a-.044
            zz=(-a-.015) if j else lo+.028
            side=-1 if j else 1
            if i==1:
                for k in range(2):
                    B.line(s*out,zz+side*(.087-k*.019),s*(out-.059+k*.018),zz+side*.007,d-.002,.006,.007,trim,.001)
            else:
                B.poly([(s*xx,zz+side*dz) for xx,dz in [(a-.031,.094),(a-.03,0),(a-.134,0),(a-.098,.006),(a-.073,.018),(a-.051,.038),(a-.036,.068)]],d-.002,.012,edge)
                blossom(B,s*(a-.052),zz+side*.015,d+.006,.011,'gold',5,'brass')
    for v in (.148,.82):
        hinge(B,-a+.014,lo+v*(-lo-a),d+.028)
        hinge(B,-a+.014,(2*v-1)*a,d+.028,.85)
    catch=(lo-a)*.5+.052
    B.disc(a-.016,catch,d+.031,.013,.008,trim,18,.001)
    B.box(a-.025,catch,d+.038,.044,.009,.008,trim,.003,.071)
    screw(B,a-.016,catch,d+.042,.005,'steel')
    if i==0:
        service_seal(B,o,a-.073,-a-.099,d-.0072,'1961','wine',.198)
    elif i==2:
        service_seal(B,o,-a+.067,lo+.108,d-.0072,'1957','navy',-.259)
    # Escutcheon and maker's lozenge
    B.box(0,-a,d+.019,.117,.029,.007,edge,.002)
    B.box(0,-a,d+.023,.106,.023,.004,['blonde','nickel','spun'][i],.002)
    for s in (-1,1): screw(B,s*.046,-a,d+.024,.0026,'steel')
    text(o,['J. VERNET  •  1876','8  J O U R S','BESANÇON'][i],0,-a,d+.0255,.0138,'ink',0,.85)
    if i==1:
        # Triangular glass etching, parallel filets
        for s in (-1,1):
            for dd in (.055,.063):
                B.box(s*(a-dd),(lo-a)*.5,d-.0068,.002,-lo-a-.08,0,'brass')
                B.line(s*(a-dd),lo+.044,s*(a-dd-.047),lo+.099,d-.0067,.002,0,'brass')
    else:
        for s in (-1,1):
            B.box(s*(a-.047),(lo-a)*.5,d-.0068,.0025,-lo-a-.063,0,'brass')

def chipped_bead(B,x,z,d,w,h,t,m,end):
    # A snapped return on the front of the moulding, exposing the pine.
    tip=w/2*end
    contour=[(-tip,-h/2),(tip,-h/2),(tip,-h*.195),
             (tip-end*.006,-h*.217),(tip-end*.008,h*.087),
             (tip-end*.013,h*.077),(tip-end*.017,h*.50),(-tip,h*.5)]
    B.poly([(x+u0,z+v) for u0,v in contour],d,t,m)
    B.poly([(x+u0,z+v) for u0,v in contour[2:7]]+
           [(x+tip,z+.5*h)],d-t*.026,t*.44,'cut')
    for y in (-.141,.03,.239):
        zz=z+y*h
        scar(B,x+tip-end*.005,zz,d+t*.209,.011,.0019,'dust',end*.12)

def damaged_varnish(B,i,w,d,lo):
    # Wear concentrates on rails, the latch and door. Avoid uniform distress.
    a=w/2
    for side in (-1,1):
        for z0 in [-a,a,lo]:
            if (side>0 and z0<0) or (side<0 and i!=0):
                for j in range(27):
                    xx=side*(a-u(.003,w*.38))
                    zz=z0+u(-.0166,-.0131)
                    col='oak' if i!=2 else 'umber'
                    scar(B,xx,zz,d+.02008,u(.001,.014),u(.0007,.0026),col if j%5 else 'cut',u(-.09,.09))
            for j in range(8):
                xx=side*(a-u(.022,.088))
                zz=z0+u(.002,.011)
                scar(B,xx,zz,d+.01563,u(.003,.023),u(.0006,.0025),'umber' if i==2 else 'rust',u(-.092,.092))
        # Long rubs and pinholes in the side rails
        for j in range(48):
            xx=side*(a-u(.023,.031))
            zz=u(lo+.038,-a-.089)
            if side==1 and j<24: zz=(lo-a)*.5+.054+u(-.061,.029)
            scar(B,xx,zz,d+.00009,u(.002,.023),u(.0005,.0022),'satin' if j%6==0 else 'umber',1.57+u(-.21,.21))
    for k in (-1,1):
        for j in range(37):
            x0=u(-a+.034,a-.034)
            z0=k*(a-u(.014,.044))
            scar(B,x0,z0,d-.01842,u(.001,.017),u(.0005,.0017),'black' if j%4 else 'walnut',u(-.37,.15))
    # Remnant of an older label on the backboard.
    if i!=2:
        x=.12 if i==0 else -.103
        z=lo+.102
        B.poly([(x+q,z+v) for q,v in [(-.035,.005),(-.031,-.029),(.031,-.019),(.035,-.004),(.021,-.001),(.023,.01),(-.013,.014)]],.039,.00064,'card')
        for j in range(3): B.line(x-.02,z-j*.006,x+u(.003,.02),z+.004-j*.006,.03948,.0014,0,'rust')
    # lint and chips on the bottom rail
    for k in range(66):
        xx=u(-a+.04,a-.04)
        if k%3: xx=(1 if k%2 else -1)*(a-u(.038,.077))
        yy=u(.08,d-.018)
        r=u(.00076,.00285)
        B.disc(xx,lo+.0324,yy,r,r*.426,'dust' if k%4 else 'steel',7,0,True)

def glass_ornaments(B,i,w,lo,d):
    # Shallow reverse-painted corner patterns, one reglazed door left plain.
    if i==2:return
    a=w/2
    gl=d-.00662
    for s in (-1,1):
        for side in (-1,1):
            x=s*(a-.049)
            z=(-a-.038 if side==-1 else lo+.047)
            if i==0:
                for q in range(3):
                    band(B,x,z,gl,.029+q*.006,.002 if q else .004,
                         (pi if s==1 else -pi) if side==-1 else 0,
                         s*-pi/2 if side>0 else s*3*pi/2,'brass',18)
                for f in range(9):
                    aa=.13+f*.163
                    B.disc(x-s*.053*sin(aa),z+side*.053*cos(aa),gl+.00019,.002,.0002,'gold',10)
                B.line(x,z+side*.037,x,z+side*.118,gl,.002,0,'gold')
                B.line(x-s*.038,z,x-s*.078,z,gl,.002,0,'gold')
            else:
                B.line(x-.014*s,z+.002*side,x-.044*s,z+.002*side,gl,.0022,0,'silver')
                B.line(x-.044*s,z+.002*side,x-.066*s,z+.039*side,gl,.0022,0,'silver')
                for q in (0,1,2):
                    B.box(x-(.021+q*.009)*s,z+.013*side,gl,.0053,.0053,0,'brass',0,.785)
    for j in range(18):
        # fine cleaning scratches at catch height, only visible in reflection
        x=u(.006,a-.075)
        z=(lo-a)*.5+u(-.084,.134)
        aa=u(0,pi)
        band(B,x,z,gl,.030,.00082,aa,aa+u(.31,1.47),'haze',8)

def clock_interior(B,i,w,L,lo,d):
    # The board is veneered in strips, separated by a fine half-round bead.
    a=w/2
    for j in range(6):
        pitch=(w-.079)/6
        x=(j-2.5)*pitch
        B.box(x,(lo-a)*.5,.03858,pitch-.002,-lo-a,.00048,'umber' if (i==1 and j%2) else 'rose' if i==1 else 'black')
        if j!=5:
            B.box(x+pitch*.5,(lo-a)*.5,.03923,.003,-lo-a,.003,'black',.0008)
    # A positive connection to the crutch and the gong boss at the back.
    B.disc(0,0,(d-.101)*.5+.011,.009,d-.117,'steel',24)
    B.box(0,-L+.047,.0415,.099,.048,.004,'ox',.001)
    for s in (-1,1):
        screw(B,s*.039,-L+.047,.044,.005,'brass')
        B.disc(s*(a-.05),lo+.065,.044,.006,.009,'brass',12)
    B.disc(0,-L+.047,.046,.024,.01,'brass',24,.003)
    screw(B,0,-L+.047,.052,.006,'steel')
    # A real spiral, with a cranked hammer parked at its lower left.
    rr=w*.297
    wire(B,[(0,-L+.047),(-rr*.646,-L+.047-.029),(-rr*.686,-L+.047-.041)],.049,.005,'steel')
    B.line(-rr*.441,-L-.126,-rr*.809,-L-.046,.064,.0035,.004,'brass')
    B.disc(-rr*.817,-L-.045,.063,.009,.025,'dark',16,.002)
    B.disc(-rr*.817,-L-.045,.052,.0092,.004,'card',16,.001)
    B.disc(-rr*.441,-L-.126,.048,.012,.037,'ox',16,.002)

def finish_rails(B,i,w,d,lo):
    # Three different ways of saving the split rails. A nickel corner plate,
    # tiny staples, and a pegged splice in the older rosewood.
    a=w*.5
    R=random.Random(8193+i)
    x,z=[(a-.021,a+.023),(a-.022,lo+.023),(-a+.019,lo+.023)][i]
    if i==1:
        B.poly([(x-.042,z-.008),(x-.04,z+.011),(x-.017,z+.008),(x+.019,z+.011),(x+.02,z+.041),(x+.029,z+.041),(x+.029,z-.008)],d+.031,.003,'bluesteel')
        for u0,v0 in [(-.03,0),(.004,0),(.024,.033)]:
            screw(B,x+u0,z+v0,d+.033,.0034,'nickel')
    elif i==0:
        B.poly([(x-.044,z+.006),(x+.011,z+.005),(x+.019,z-.007),(x-.021,z-.008),(x-.033,z-.004)],d+.0302,.0013,'cut')
        for j in range(19):
            scar(B,x+R.uniform(-.025,.008),z+R.uniform(-.005,.004),d+.03091,R.uniform(.006,.014),.0014,'walnut' if j%3 else 'dust',.112)
        for j in (0,1): B.disc(x-.021+j*.031,z,d+.03125,.0037,.0014,'walnut',12,.00051)
    else:
        for j in range(3):
            xx=x-.014+j*.014
            B.line(xx-.004,z-.008,xx,z+.008,d+.0301,.0021,.0027,'nickel')
            for s in (-1,1):
                B.disc(xx-.002+.002*s,z+.008*s,d+.0308,.0025,.002,'russet',10,.00062)
    for j in range(42):
        xx=x+R.uniform(-.027,.031)
        zz=z+R.uniform(-.007,.008)
        scar(B,xx,zz,d+.02964,R.uniform(.002,.018),R.uniform(.001,.0028),'cut' if j%4 else 'umber',R.uniform(-.098,.237))
    # Raised spandrels and corner pins are specific to the maker's period.
    if i==1:
        for s in (-1,1):
            for sign in (-1,1):
                cx=s*(a-.062);cz=sign*(a-.052)
                for j in range(3):
                    B.line(cx+s*(.008+j*.004),cz+sign*.021,cx+s*.019,cz+sign*(.008+j*.004),d-.004,.0029,.004,'nickel')
                B.box(cx,cz,d-.002,.014,.014,.006,'old_copper',.001,.785)
                B.box(cx,cz,d+.001,.009,.009,.002,'blonde',.00051,.785)
        # A lozenge on the stepped pediment.
        for s in (-1,1):
            for k in range(3):
                B.line(.055*s,a+.031+k*.008,(a-.044-k*.017)*s,a+.031+k*.008,d-.003,.0025,.003,'palladium')
        B.box(0,a+.028,d+.028,.018,.018,.004,'malachite',.001,.785)
    if i==2:
        # Pressed anthemion on the unsymmetrical replacement cornice.
        z=a+.022
        for s in (-1,1):
            for j in range(3):
                t=.043-.009*j
                arch(B,s*(.038+.051*j),z-.007,d+.029,t,.017+.004*j,.004,.004,'russet',16)
            B.box(s*.099,z-.01,d+.026,.136,.006,.012,'bronze',.001)
            B.disc(s*.088,z+.001,d+.032,.007,.004,'nickel',14,.001)
        B.disc(0,z-.003,d+.031,.021,.008,'old_copper',32,.001)
        blossom(B,0,z-.002,d+.036,.021,'garnet',9,'blonde')
    if i==0:
        # Foliate inlay, following the shoulder rather than a stamped border.
        for s in (-1,1):
            for sign in (-1,1):
                x=s*(a-.062);z=sign*(a-.052)
                for j in range(4):
                    q=pi*.5*j
                    sx,sz=sin(q),cos(q)
                    xx=x+.019*sx; zz=z+.019*sz
                    B.line(xx,zz,xx+.014*sx,zz+.014*sz,d-.011,.0032,.004,'bronze',.0009)
                    B.box(xx+.017*sx,zz+.017*sz,d-.009,.007,.007,.004,'blonde',.0009,.785)
                B.disc(x,z,.0009+d,.005,.003,'garnet',14,.0012)
            # Tiny twisted brass retainer, around the bottom hinge.
            x=s*(a-.0153)
            z=lo+.148*(-lo-a)
            for j in range(3):
                B.disc(x,z-.032+.007*j,d+.01,.0168,.0032,'old_copper' if j%2 else 'nickel',24,.001,True)
    # Short, clustered rubs and chips; the casement edges are protected in
    # places, while the winding catch is touched each morning.
    for s in (-1,1):
        for k in range(5):
            z=R.uniform(lo+.066,-a-.074)
            if s>0 and k<3: z=(lo-a)*.5+.052+R.uniform(-.046,.046)
            for j in range(18):
                xx=s*(a-.0153+R.uniform(-.0046,.0047))
                scar(B,xx,z+R.gauss(0,.014),d+.02447,R.uniform(.002,.022),R.uniform(.00064,.0029),'cut' if j%6==1 else 'satin' if j%4==1 else 'umber',1.56+R.uniform(-.21,.109))

def rubbed_glass(B,i,r,d):
    # Sparse dry cleaner's trails on the glass; a few long fine scratches
    # have picked up the chalk, mostly under the brass clips.
    if i not in (0,1,5,7,15,16): return
    R=random.Random(42763+i)
    for j in range(4):
        a=R.uniform(-.87,.87)+j*1.56
        cx=-r*.225*cos(a);cz=r*.136*sin(a)
        rr=r*R.uniform(.433,.981)
        for k in range(4):
            step=R.uniform(.126,.452)
            p=a+R.uniform(-.053,.061)
            t=rr+R.uniform(-.009,.009)
            for v in range(14):
                q=p+step*v/14
                x=cx+t*sin(q);z=cz+t*cos(q)
                if x*x+z*z>(.944*r)**2: continue
                band(B,cx,cz,d+.024+k*.00005,t,R.uniform(.00043,.00164),q,q+step/14,'haze',1)
    for j in range(41):
        a=R.gauss(1.658,.41)
        rr=r*R.uniform(.827,.995)
        scar(B,rr*sin(a),rr*cos(a),d+.02376,R.uniform(.001,.006),R.uniform(.0007,.003),'haze',a)

def regulator(i,settings):
    x,z,w,foot,L,d,period,phase,m=settings
    o=obj('regulateur_%d'%i,None,None,x,z)
    o['catalogue']=i
    B=Batch()
    a=w*.5; lo=foot-z; H=a-lo; mid=(lo+a)/2
    B.box(0,mid,.016,w,H,.031,m,.003)
    for s in [-1,1]:
        B.box(s*(a-.016),mid,d/2,.032,H,d,m,.004)
    for h in (lo,a):
        B.box(0,h,d/2+.008,w+.019,.045,d+.015,m,.004)
        if (h==lo and i!=0) or (h==a and i==0):
            B.box(0,h+.023,d/2+.006,w+.037,.018,d+.011,'black',.002)
            chipped_bead(B,0,h+.023,d+.0206,w+.037,.018,.0178,'black',-1 if i==2 else 1)
        else: B.box(0,h+.023,d/2+.015,w+.037,.018,d+.029,'black',.003)
    B.box(0,0,d-.054,w-.026,w,.071,m,.005)
    B.box(0,-a,d-.011,w,.032,.024,m,.003)
    B.box(0,(lo-a)*.5,d-.008,w-.032,-lo-a,0,'glass')
    regalia(B,o,i,w,d,lo,m)
    damaged_varnish(B,i,w,d,lo)
    state=rng.getstate()
    finish_rails(B,i,w,d,lo)
    rng.setstate(state)
    glass_ornaments(B,i,w,lo,d)
    dial(B,o,i,w*.38,d+.006)
    works(o,i,w,d,L,lo,period,phase)
    pendulum(o,i,L,d-(.106 if i==1 else .101),w*.214,period,phase,[.088,.079,.066][i])
    B.end('caisse',o)

def missing_cover(B,o,r,d):
    # The stopped octagon. Four shadows from a missing winding hatch,
    # visible arbor and wheel, and its minute hand hung alongside on a pin.
    B.disc(0,0,d+.00094,r*.408,.0005,'umber',40)
    B.rim(0,0,d+.00133,r*.422,.003,.0028,'brass',36)
    B.disc(0,0,d+.00123,r*.366,.0001,'ink',40)
    for x,z,rr in [(-.181,.113,.153),(.094,.195,.131),(.083,-.109,.181)]:
        B.hoop(x*r,z*r,d+.00149,rr*r,r*.028,'blonde',28)
        for k in range(8):
            a=k*tau/8
            B.tick(x*r,z*r,d+.00157,rr*r*.47,.0018,r*rr,a,'brass')
            B.tick(x*r,z*r,d+.00158,rr*r*.99,.00184,.0046,a,'blonde')
            B.tick(x*r,z*r,d+.00158,rr*r*.99,.00184,.0046,a+.37,'brass')
        B.disc(x*r,z*r,d+.00175,.0026,.00031,'silver',12)
    B.box(0,0,d+.002,.004,.004,.004,'steel',.0003)
    B.box(-.405*r,0,d+.0023,.004,.018,.0021,'brass',.0005)
    for s in (-1,1):
        B.disc(-.413*r,s*.154*r,d+.00261,r*.046,.0004,'ink',10)
        B.disc(.376*r,s*.155*r,d+.00272,r*.025,.00035,'ox',10)
    x=.093
    B.box(x,0,d-.029,.013,.049,.021,'ox',.002)
    B.disc(x,.012,d-.012,.003,.021,'brass',14)
    B.rim(x,.012,d-.004,.007,.0026,.003,'blue',18)
    B.line(x,.007,x+.008,-.051,d-.004,.004,.0024,'blue',.0007)
    B.poly([(x+.002,-.042),(x+.008,-.063),(x+.014,-.042),(x+.007,-.033)],d-.004,.0025,'blue')
    screw(B,x,.012,d,.003)

def tarnish(B,r,d,angle,n,scale=1):
    # irregular crescent of oxide confined to a water-collecting lower lip
    a=angle-u(.27,.49)
    for j in range(n):
        width=(.006*scale*sin(pi*(j+.09)/n)+.0005)*u(.72,1.18)
        band(B,0,0,d,r,width,a+j*.867/n,a+(j+1)*.867/n,'ox' if j%8 else 'rust',1)
        for k in range(3):
            aa=a+(j+rng.random())*.867/n
            rr=r-width*u(.2,1.51)
            scar(B,rr*sin(aa),rr*cos(aa),d+u(.00008,.00017),u(.001,.009)*scale,u(.001,.0039)*scale,'verdigris' if k==2 else 'rust',aa+u(-.5,.5))

def station(B,d,r):
    # Rolled edge of a painted iron drum. Lower conduit coupling,
    # lugs for a service hinge, and a snap catch for the glass.
    B.rim(0,0,d-.023,r*1.004,.012,.009,'steel',144)
    B.rim(0,0,d-.015,r*.993,.008,.009,'black',144)
    B.rim(0,0,d+.001,r*.944,.013,.014,'black',144)
    B.rim(0,0,d+.008,r*.93,.004,.007,'brass',144)
    for j in range(8):
        a=(j+.5)*tau/8
        xx=r*.951*sin(a);zz=r*.951*cos(a)
        B.tick(0,0,d-.003,r*.943,.016,.033,a,'black',.021)
        B.disc(xx,zz,d+.007,.010,.005,'ox',16,.0007)
        screw(B,xx,zz,d+.010,.0053,'silver' if j!=0 else 'brass')
        if j in [1,2,7]:
            wire(B,[(xx,zz-.005),(xx-.001,zz-.011),(xx-.0028,zz-.024)],d+.008,.0017,'rust')
    for s in [-1,1]:
        B.box(-r*.967,.064*s,d-.034,.025,.061,.054,'black',.004)
        hinge(B,-r*.978,.064*s,d-.006,1.16)
    B.box(r*.963,0,d-.036,.026,.073,.063,'steel',.003)
    B.box(r*.955,0,d+.004,.039,.061,.012,'black',.003)
    B.box(r*.935,0,d+.013,.067,.019,.014,'brass',.003)
    for s in (-1,1): screw(B,r*.952,s*.022,d+.010,.0042,'gold')
    B.disc(.012,-.355,.054,.022,.029,'black',22,.002,True)
    B.disc(.012,-.37,.054,.015,.012,'ox',12,.001,True)
    # Enamel has worn back to its primer on the outermost curl.
    for j in range(117):
        a=u(-pi,pi)
        rr=u(.919,.941)*r
        scar(B,sin(a)*rr,cos(a)*rr,d+.0081,u(.001,.012),u(.0006,.0037),'ox' if j%4 else 'steel',a)
    for a in (-2,2.93):
        tarnish(B,r*.925,d+.0119,a,41,1.13)

def round_clock(i,props):
    x,z,r,d,m,a,n=props
    o=obj('pendule_%d'%i,None,None,x,z,.242 if i==12 else 0,radians(a))
    o['catalogue']=i
    B=Batch()
    B.turn(0,0,0,[(r*.87,0),(r*.97,.018),(r*.97,d*.6),(r,.78*d),(r*.99,d*.89),(r*.942,d),(r*.756,d)],m,n,True)
    B.rim(0,0,d*.91,r*.989,.023*r,.016,'brass',n)
    rd=r*(.815 if i==5 else .756)
    if i==12:
        B.box(0,-.092,d*.5,.136,.019,d+.021,'oak',.003,radians(2))
        B.box(0,-.081,d*.51,.125,.004,d+.024,'brass',.001,radians(2))
        scallop(B,0,-.084,d+.011,.119,.009,'rose',9)
    if i==5:
        station(B,d,r)
    elif n==8:
        B.rim(0,0,d+.002,r*.95,.015,.013,'walnut',8)
        B.rim(0,0,d+.008,r*.944,.003,.003,'brass',8)
        for j in range(8):
            a1=(j+.5)*pi/4
            B.tick(0,0,d+.009,r*.889,.008,.013,a1,'oak',.007)
            screw(B,sin(a1)*r*.908,cos(a1)*r*.908,d+.013,.0029,('silver' if j==2 else 'brass'))
    elif i in (7,11):
        for j in range(24):
            a1=j*tau/24
            B.tick(0,0,d+.002,r*.882,.010,.008,a1,'ox' if i==7 else 'steel',.004)
            B.disc(r*.889*sin(a1),r*.889*cos(a1),d+.006,.0036,.006,'gold',12,.002)
        B.rim(0,0,d+.007,r*.933,.003,.004,'brass',n)
    else:
        B.rim(0,0,d+.004,r*.901,.008,.006,'black',n)
        B.rim(0,0,d+.006,r*.925,.002,.004,'gold' if i==8 else 'steel',n)
        for j in range(4):
            a1=j*tau/4+.73
            B.tick(0,0,d+.003,r*.869,.008,.017,a1,'brass',.009)
    dial(B,o,i,rd,d+.008)
    if i in (5,6,7,8):
        tarnish(B,rd*1.078,d+.0216,3.326,39 if i==5 else 21,1.43 if i==5 else .62)
    if i==STOPPED: missing_cover(B,o,rd,d+.008)
    B.end('boitier',o)
    if i==9: short_bob(o,i,r,d,a)

def leaf(B,x,z,d,length,a,m,midrib='oak',fat=.31):
    # Carved lobe on each side of a raised curved rib
    path=[(0,.01),(.14,.37),(.21,.82),(.34,.53),(.442,1),(.59,.53),(.697,.82),(.817,.335),(.852,.465),(1,.008)]
    spread=fat*length
    def pt(t,h):
        xx,zz=rot(h*spread+sin(t*pi)*.084*length,t*length,a)
        y=d+length*sin(pi*t)*(.135-.069*abs(h))
        return (x+xx,-y,z+zz)
    for t,k in path:
        n=len(B.v)
        for g in (-k,0,k): B.v.append(pt(t,g))
        for g in (-k,k):
            xx,yy,zz=pt(t,g)
            B.v.append((xx,yy+.010,zz))
        if t:
            for j,l in [(0,1),(1,2),(2,4),(4,3),(3,0)]:
                B.face([n+j-5,n+l-5,n+l,n+j],m)
            if k>.26 and t not in (.14,.59):
                for s in (-1,1):
                    xx,yy,zz=pt(t-.128,0)
                    cx,cy,cz=pt(t,s*.77*k)
                    B.line(xx,zz,cx,cz,.0008-(yy+cy)*.5,length*.021,length*.025,midrib)
    for j in range(5):
        p=pt(j/5,0);q=pt((j+1)/5,0)
        B.line(p[0],p[2],q[0],q[2],.001-(p[1]+q[1])*.5,.002,.0025,midrib)

def cone(B,x,z,d,r,h,m):
    B.rim(x,z,d,.006,.0025,.003,'brass',12)
    B.turn(x,z,d,[(r*f,h*v) for f,v in [(.09,-1),(.79,-.8),(1,-.45),(.926,-.18),(.52,-.072),(.1,-.049)]],m,16,True,True)
    for j in range(8):
        f=j*.102+.105
        rad=r*(.46+.56*sin(.97*pi*(f+.089)))
        for k in range(8):
            a=(k+(j%2)*.5)*tau/8
            n=len(B.v)
            for aa,dd,zz in [(-.405,.97,0),(0,1.17,.036),(.405,.97,0),(0,1.22,-.108),(0,.7,-.15)]:
                B.v.append((x+rad*dd*sin(a+aa),-d-rad*dd*cos(a+aa),z+(zz-f)*h))
            for trip in ((0,3,1),(1,3,2),(0,4,3),(3,4,2)):
                B.face((n+c for c in trip),m if k%3 else 'ox')
    B.disc(x,z-h,d,.004,.006,'brass',10,0,True)

def oval(B,x,z,d,rx,rz,rd,m,a=0,n=22,t=12):
    # Hand turned relief on a carved figure
    l=len(B.v)
    for j in range(t+1):
        v=(j/t-.5)*pi*.978
        k=len(B.v)
        for s in range(n):
            theta=s*tau/n
            u,w=rot(rx*cos(theta)*cos(v),rz*sin(theta)*cos(v),a)
            B.v.append((x+u,-d-rd*sin(v),z+w))
        if j: B.join(k-n,k,n,m,True)
    B.face(range(l+n-1,l-1,-1),m)
    B.face(range(k,k+n),m)

def bird(B,x,z,d,r,s):
    # Tiny limewood visitor, carved wing feathers, a glass bead for an eye.
    for j in (-1,0,1):
        oval(B,x-s*r*(1.016+j*.09),z+r*(.055+j*.136),d-r*.109,r*.722,r*.112,r*.093,'oak' if j==1 else 'rose',s*(.11+.069*j),16,6)
    oval(B,x,z,d,.934*r,.502*r,.47*r,'ivory',-s*.147)
    oval(B,x-.21*r*s,z+.23*r,d,.801*r,.334*r,.412*r,'rose',-.09)
    oval(B,x+.596*r*s,z+.469*r,d+.002,.482*r,.475*r,.493*r,'umber')
    oval(B,x+.703*r*s,z+.326*r,d+.267*r,.299*r,.204*r,.185*r,'paper')
    oval(B,x+.773*r*s,z+.512*r,d+.515*r,.125*r,.125*r,.057*r,'gold',0,16,7)
    oval(B,x+.773*r*s,z+.512*r,d+.574*r,.102*r,.107*r,.071*r,'ink',0,16,8)
    B.disc(x+.807*r*s,z+.557*r,d+.637*r,.034*r,.00049,'milk',10)
    for j in (-1,1):
        B.poly([(x+.982*r*s,z+.352*r),(x+r*1.522*s,z+r*(.247+.035*j)),(x+1.018*r*s,z+r*(.352+.142*j))],d+.073*r,.007,'ochre' if j!=1 else 'gold')
    oval(B,x-.286*r*s,z+.057*r,d+.364*r,.774*r,.303*r,.198*r,'oak',-.054)
    for j in range(5):
        xx=x+s*r*(-.751+.136*j)
        oval(B,xx,z+r*(-.058+.052*j),d+.53*r,r*.353,r*.068,r*.057,'umber' if j%2 else 'rose',-.19*s,14,6)
        B.line(xx,z+.084*r,xx+.087*s*r,z-.077*r,d+.581*r,.0011,.001,'card')
    for j in (-1,1): B.box(x+.20*r*j,z-.587*r,d,.002,r*.31,.002,'brass')

def scallop(B,x,z,d,w,h,m,n):
    # Repeating convex lobes, a clipped edge moulding and brass pinning.
    stride=w/n
    pts=[(x-.5*w,z+h*.29)]
    for j in range(n):
        xx=x-w*.5+stride*(.5+j)
        pts.extend((xx-stride*.5*cos(k*pi/10),z-h*.713*sin(k*pi/10)) for k in range(10))
        B.disc(xx,z-.22*h,d+.004,.0021,.0027,'brass',10,.0005)
    pts.extend([(x+w*.5,z),(x+w*.5,z+.29*h)])
    B.poly(pts,d,.008,m)
    B.box(x,z+.27*h,d+.006,w+.005,.0045,.005,'walnut',.001)

def balcony(B,i,r,d):
    if i==13:
        # Brass guard rail on the open hatch
        B.box(0,1.197*r,d+.061,.099,.005,.007,'black',.001)
        for s in (-1,1):
            for j in range(3):
                x=s*(.031+j*.0094)
                B.box(x,r*1.276,d+.058,.0022,.019,.002,'brass')
                B.disc(x,r*1.376,d+.058,.003,.004,'brass',10,.001)
            B.box(s*.041,1.369*r,d+.058,.023,.004,.006,'brass',.001)
            B.rim(s*.058,1.161*r,d+.033,.012,.003,.006,'oak',20)
        scallop(B,0,r*1.125,d+.057,.115,.013,'rose',8)
    else:
        # Mismatched painted shutters on the smaller Alpine clock.
        for s in (-1,1):
            B.box(.056*s,r*1.51,d+.013,.025,.066,.017,'green',.002)
            for j in range(6):
                B.box(.056*s,r*1.544+(j-3)*.008,d+.023,.023,.005,.006,'sky',.001)
            for j in range(4):
                B.box(s*(.031+j*.011),r*1.221,d+.058,.006,.023,.006,'ivory',.0015)
        B.box(0,r*1.383,d+.057,.151,.008,.015,'rose',.002)
        scallop(B,0,1.125*r,d+.064,.153,.015,'oak',11)
    scallop(B,0,-1.285*r,d+.007,2.812*r,.019,'rose' if i==14 else 'oak',13 if i==14 else 11)
    for s in (-1,1):
        B.line(s*1.18*r,-r*1.236,s*.888*r,-1.518*r,d-.018,.014,.022,'black',.002)
        B.line(s*.93*r,-r*1.236,s*.947*r,-1.52*r,d-.018,.008,.022,'rose',.001)
        B.rim(s*1.149*r,-1.416*r,d-.01,.015,.006,.011,'brass',18)
        B.disc(s*1.36*r,-1.286*r,d+.013,.009,.011,'gold',18,.003)


def short_bob(parent,i,r,d,cant):
    # A pair of wooden cuckoo slides and a short hanging brass pendulum.
    # The regulating rod hangs vertically independent of case lean.
    L,arc,phase,depth,radius={13:(.253,.061,2.95,.070,.0225),
          14:(.197,.062,12.75,.057,.026),9:(.174,.062,6.74,.073,.020)}[i]
    period=base.FPS*tau*sqrt(L/9.81)
    B=Batch()
    B.disc(0,0,0,.008,.021,'bronze',16,.0012)
    B.box(0,-.51*L,0,.0064,L,.005,'oak' if i==13 else 'bronze',.001)
    B.box(0,-.51*L,.0026,.0021,L,.001,'nickel',.0004)
    z=-L
    B.box(0,z+(.007 if i==9 else .013),0,.012,.017 if i==9 else .026,.011,'old_copper',.002)
    B.box(0,z-.011,0,.004,.034 if i==9 else .064,.005,'bronze',.001)
    for q in (0,1):
        B.disc(0,z-(.026 if i==9 else .041)+.004*q,0,.006 if q==0 else .008,.004,'gold' if q==1 else 'ox',12,.0007,True)
    if i==13:
        # Carved vine leaf with a bright midrib and gilt tips.
        leaf(B,0,z-.037,.006,.075,-.031,'green','blonde',.277)
        leaf(B,0,z-.028,.009,.049,.378,'oak','blonde',.204)
        leaf(B,0,z-.028,.009,.049,-.491,'oak','blonde',.192)
        B.line(0,z-.029,0,z+.032,.019,.0036,.0026,'blonde')
        for s in (-1,1):
            for k in range(3):
                B.line(0,z-.014+.011*k,s*(.019-.002*k),z+.004+.011*k,.019,.0021,.002,'bronze')
        B.disc(0,z,.022,.005,.005,'nickel',16,.001)
    else:
        B.turn(0,z,.003,[(radius*.884,-.011),(radius,-.006),(radius,.004),(.849*radius,.009),(.43*radius,.012)],'blonde',44,True)
        B.rim(0,z,.013,.796*radius,.0023,.003,'nickel',40)
        B.disc(0,z,.015,.673*radius,.004,'wine' if i==14 else 'navy',36,.001)
        if i==14: blossom(B,0,z,.018,.016,'ivory',7,'blonde')
        else:
            star(B,0,z,.0172,.014,'straw',8)
            B.disc(0,z,.018,.004,.003,'blonde',14,.001)
    ob=B.end('balancier_%02d'%i,parent,.017 if i==13 else 0,0,depth)
    ob['length']=L
    animate(ob,[(f,-radians(cant)+math.asin(arc/L)*sin((f-phase)*tau/period)) for f in range(-2,124)])

def automate(parent,i,r,d):
    # Motion is transmitted from the crutch. Only the painted figure
    # rocks on its foot pin, the shelf and hatch remain fixed.
    B=Batch()
    bird(B,0,.0158,0,.024,1)
    ob=B.end('oiseau',parent,0,r*1.381-.0158,d+.043)
    phase=2.95
    T=base.FPS*tau*sqrt(.253/9.81)
    animate(ob,[(f,.091*sin(tau*(f-phase)/T)+.037*sin(2*tau*(f-phase)/T)) for f in range(-2,124)])

def cuckoo(i,settings):
    x,z,r,d,a=settings
    o=obj('coucou',None,None,x,z,0,radians(a))
    o['catalogue']=i
    B=Batch()
    m='rose' if i==13 else 'oak'
    leafm='oak' if i==13 else 'green'
    B.poly([(r*k,r*v) for k,v in [(-1.32,-1.24),(1.32,-1.24),(1.32,1),(0,2.56),(-1.32,1)]],d/2,d,m)
    B.box(0,-1.24*r,d*.556,r*3.02,.022,d*1.092,'black',.003)
    B.box(0,-1.16*r,d+.011,r*2.99,.011,.014,'brass',.002)
    # Shorter weights on the clock above the regulator
    for s in (-1,1):
        B.line(0,r*2.56,s*r*1.79,r*.66,d/2+.020,.031,d+.035,'black',.004)
        B.line(0,r*2.61,s*r*1.81,r*.69,d+.039,.011,.014,'oak',.0024)
        for j in range(11):
            xx=s*r*1.74*(j+.45)/11
            zz=r*(2.56-1.855*(j+.45)/11)
            B.box(xx,zz+.014,d*.56,r*.29,.012,d*1.065,m,.002,s*.758)
            B.disc(xx,zz-.015,d+.028,.011,.017,leafm,14,.003)
            screw(B,xx,zz-.015,d+.036,.003,'brass')
        B.box(s*1.23*r,0,d+.01,.019,2.3*r,.032,'black',.004)
        for j in range(3):
            leaf(B,1.176*r*s,r*(-.79+.58*j),d+.026,r*.774,s*(.49 if j!=1 else .15),leafm,m)
        leaf(B,.618*r*s,.936*r,d+.03,r*.925,s*.84,m,'brass')
        leaf(B,.12*r*s,1.893*r,d+.043,r*1.03,s*1.078,leafm,m)
        leaf(B,.063*r*s,1.929*r,d+.037,r*.763,s*.56,m,'brass')
        leaf(B,s*.243*r,-1.18*r,d+.012,.902*r,s*1.914,leafm,m)
        for j in range(3):
            B.disc(s*(1.097+.103*j)*r,-.61*r+.009*(j%2),d+.037,.008,.011,'wine',14,.0026)
        xx=s*1.091*r if i==14 else (-.048 if s<0 else .102)
        high=-1.29*r
        low=high-((.039 if s==-1 else .065) if i==13 else .032)
        chain(B,xx,high,low,d*.685,False,'brass')
        cone(B,xx,low,d*.685,.020 if i==13 else .014,.102 if i==13 else .066,'ox' if s!=1 else 'brass')
        chain(B,xx-s*.022,high,low-.079 if i==13 else low-.043,d*.33 if i==13 else .025)
    finial(B,0,-1.228*r,d-.013,-r*.677,m,2)
    # Small arched hatch with one shutter left ajar
    B.box(0,r*1.476,d+.005,.078,.070,.017,'black',.003)
    B.disc(0,r*1.645,d+.010,.039,.015,'black',24,.002)
    arch(B,0,r*1.623,d+.016,.046,.044,.008,.016,leafm)
    for s in (-1,1): B.box(s*.041,r*1.433,d+.019,.008,.051,.014,leafm,.002)
    B.box(0,r*1.154,d+.031,.116,.011,.065,'oak',.002)
    if i==13:
        B.box(-.049,r*1.513,d+.025,.024,.068,.011,m,.002)
        automate(o,i,r,d)
    else:
        B.box(0,r*1.499,d+.022,.071,.061,.017,m,.004)
        for k in (-1,1): hinge(B,.028,r*1.504+k*.018,d+.031,.56)
        blossom(B,0,r*1.497,d+.031,.021,'brass')
    balcony(B,i,r,d)
    B.rim(0,0,d+.007,r*1.172,.012,.031,'black',56)
    for j in range(26):
        A=j*tau/26
        B.disc(1.123*r*sin(A),1.123*r*cos(A),d+.02,.005,.006,leafm,12,.002)
    dial(B,o,i,r,d+.016)
    B.end('chalet',o)
    short_bob(o,i,r,d,a)

def wag(i,params):
    x,z,r,L,T,phase=params
    o=obj('comtoise',None,None,x,z)
    o['catalogue']=i
    B=Batch()
    m='black' if i==3 else 'wine'
    B.disc(0,0,.162,r,.037,m,64,.01)
    # A cast brass headboard with punchwork, and the nickelled bell
    B.box(0,0,.036,1.85*r,2.108*r,.069,m,.005)
    B.disc(0,0,.104,.006,.083,'steel',14)
    for s in (-1,1): B.box(s*r*.733,.014,.103,.017,.134,.089,'ox',.002)
    if i==3:
        B.turn(0,r*.84,.115,[(.081,0),(.082,.008),(.064,.014),(.056,.046),(.048,.057),(.025,.066),(.012,.067)],'silver',36,True,True)
        B.disc(0,r*.84+.07,.115,.009,.012,'ox',16,.002,True)
        arch(B,0,r*.754,.166,r*.772,r*.586,.018,.021,'brass')
        for s in (-1,1):
            finial(B,s*.789*r,.848*r,.132,.055,m,1)
            for k in (-1,1):
                A=s*k*.47
                B.box(s*r*.783,k*.791*r,.155,.067,.059,.043,'brass',.005,A)
                blossom(B,s*r*.831,k*.835*r,.178,.027,'gold',6,'black')
        B.rim(0,0,.171,r*1.052,.018,.026,'brass',8)
        B.rim(0,0,.184,r*1.017,.004,.007,'silver',8)
    else:
        arch(B,0,r*.686,.133,r*.845,r*.501,.032,.044,'gold')
        for s in (-1,1):
            for k in (-1,1):
                xx=r*.658*s;zz=r*.717*k
                B.rim(xx,zz,.159,r*.425,.014,.022,'brass',32)
                B.disc(xx,zz,.157,r*.369,.024,'green',32,.004)
                blossom(B,xx*1.19,zz*1.131,.172,.029,'gold',7,'brass')
                leaf(B,s*r*.904,k*r*.609,.174,.048,s*.114+(pi if k==1 else 0),'oak','brass')
        B.rim(0,0,.174,r*.98,.026,.024,'gold',64)
    for s in (-1,1):
        xx=s*r*.743
        top=-r*(1.528 if s==1 else 1.914)
        chain(B,xx,-r*.932,top,.054,True,'brass')
        weight(B,xx,top,.054,.018,.124 if i==3 else .147,'ox' if s==-1 else 'brass')
        chain(B,xx*.749,-r*.89,top-.164,.035)
        B.rim(xx*.749,top-.167,.035,.009,.003,.003,'brass',12)
    dial(B,o,i,r*.81,.185)
    pendulum(o,i,L,.115,r*.611,T,phase,.065)
    B.end('cage',o)

def alarm(B,o,r,i):
    m='wine' if i==15 else 'sky'
    accent='silver' if i==15 else 'brass'
    B.turn(0,0,0,[(1.068*r,-.048),(1.182*r,-.044),(1.213*r,-.035),(1.216*r,.027),(1.186*r,.042),(1.099*r,.05)],m,56,True)
    for s in (-1,1):
        B.rim(0,0,s*.033,r*1.222,.006,.006,accent,56)
        B.line(.593*r*s,-.92*r,.837*r*s,-r*1.48,.003,.011,.019,accent,.002)
        B.disc(.835*r*s,-1.483*r,.002,.012,.078*r,'dark',14,.001,True)
        B.disc(.831*r*s,-1.445*r,.002,.013,.004,accent,18,.001,True)
        if i==15:
            # domed bells on inclined stems
            A=Batch()
            A.turn(0,0,0,[(.042,-.002),(.044,0),(.044,.004),(.04,.007),(.039,.018),(.035,.025),(.029,.031),(.016,.037),(.003,.038)],m,36,True,True)
            A.disc(0,.001,0,.0445,.005,accent,36,.001,True)
            A.disc(0,-.019,0,.0048,.071,accent,14,.001,True)
            A.disc(0,.041,0,.007,.012,accent,14,.002,True)
            A.end('timbre',o,.055*s,.108,0,s*.542)
        else:
            B.line(s*r*.62,.066,s*r*.37,.113,-.002,.006,.011,'brass',.001)
    if i==15:
        B.box(0,.115,0,.005,.059,.005,'steel',.001)
        B.box(0,.134,0,.025,.012,.014,accent,.004)
        arch(B,0,.119,-.012,.075,.059,.004,.008,accent,40)

    else:
        B.turn(0,.105,-.002,[(.047,0),(.048,.006),(.036,.016),(.02,.022),(.011,.023),(.009,.037)],'silver',32,True,True)
        B.disc(0,.103,-.002,.049,.004,'brass',32,.001,True)
        arch(B,0,.131,-.002,.021,.023,.004,.01,'brass',16)
        for j in range(16):
            a=(j+.13)*tau/16
            B.tick(0,0,.0449,r*1.151,.006,.008,a,'card',.003)
    for j in range(29):
        a=u(-pi,pi)
        scar(B,1.153*r*sin(a),1.153*r*cos(a),.046,u(.002,.009),u(.001,.005),accent if j%4 else 'rust',a)
    B.rim(0,0,.045,r*1.129,.006,.005,accent,56)

def carriage(B,o,r):
    B.box(0,.011,0,2.412*r,2.594*r,.097,'brass',.004)
    B.box(0,.012,.049,r*2.275,r*2.522,.008,'navy',.002)
    B.box(0,.012,.0535,r*2.172,r*2.401,.002,'gold')
    for s in (-1,1):
        post(B,s*r*1.197,-r*1.153,r*1.293,.041,.009,1,'brass')
        post(B,s*r*1.197,-r*1.153,r*1.293,-.041,.009,1,'brass')
        for v in (-1,1):
            B.disc(s*r*1.13,-1.451*r,v*.047,.012,.139*r,'ox',18,.002,True)
            B.disc(s*r*1.13,-1.399*r,v*.047,.014,.132*r,'gold',18,.002,True)
            B.box(0,.009+v*r*1.342,0,2.68*r,.015,.115,'brass',.003)
            B.box(0,.009+v*r*1.414,0,2.707*r,.008,.12,'gold',.002)
            blossom(B,r*.877*s,r*.898*v,.055,.016,'brass',6,'navy')
        B.box(s*r*.75,r*1.555,0,.025,.016,.037,'ox',.003)
        B.box(s*r*.75,r*1.747,0,.011,.034,.021,'brass',.004)
        screw(B,s*r*.75,r*1.555,.019,.005,'gold')
        hinge(B,s*r,0,-.05,.42)
    B.box(0,1.969*r,0,r*1.569,.012,.021,'gold',.004)
    B.box(0,1.928*r,0,r*1.176,.018,.023,'navy',.005)

def mantel(B,o,r):
    # Low swept feet, book-matched veneered shoulders
    pts=[(-2.05*r,-1.234*r)]
    for k in range(41):
        x=(k-20)/10
        zz=math.sqrt(max(0,1.228**2-x*x))
        if abs(x)>1.15:
            zz=.43-.99*(1-math.exp(-4.42*(abs(x)-1.15)))
        pts.append((x*r,zz*r))
    pts.append((2.05*r,-1.234*r))
    B.poly(pts,0,.094,'walnut')
    B.rim(0,0,.044,1.163*r,.011,.014,'umber',64)
    B.rim(0,0,.051,1.136*r,.004,.003,'gold',64)
    for j,(a,b) in enumerate(zip(pts,pts[1:])):
        B.line(*a,*b,.047,.006,.009,'satin',.001)
        if j in range(1,7) or j in range(35,41): B.line(a[0],a[1]-.013,b[0],b[1]-.013,.048,.003,.003,'brass')
    for s in (-1,1):
        B.box(1.57*r*s,-.967*r,.048,.061,.029,.007,'umber',.003)
        for j in (-1,1): B.box(1.57*r*s+.009*j,-.967*r,.052,.012,.011,.003,'satin',0,.785)
        B.box(1.68*r*s,-1.439*r,0,.05,.179*r,.09,'black',.003)
        B.box(1.68*r*s,-1.406*r,0,.056,.005,.093,'brass',.001)
    B.box(0,-1.25*r,0,4.223*r,.022,.104,'rose',.003)
    B.box(0,-1.34*r,0,4.26*r,.007,.105,'black',.002)

def shelf_clock(i,params):
    x,r,d,a=params
    o=obj('reveil',None,None,x,LEDGE+r*1.52,d,0,a)
    o['catalogue']=i
    B=Batch()
    if i in (15,16): alarm(B,o,r,i)
    elif i==17: carriage(B,o,r)
    else: mantel(B,o,r)
    dial(B,o,i,r,.060 if i==17 else .055)
    B.end('reveille_matin',o)

def tin_label(B,o,R,h,word):
    # One bent lithographed wrapper with a visible paper edge
    r=R+.00125
    cols=40
    for j in range(cols+1):
        a=(j/cols-.5)*1.32
        st=len(B.v)
        B.v.extend((sin(a)*rr,-cos(a)*rr,h*dz) for rr,dz in [(r-.00051,.194),(r,.194),(r,.691),(r-.00051,.691)])
        if j: B.join(st,st-4,4,'card',True)
    B.face(range(st,st+4),'card')
    B.face(range(3,-1,-1),'card')
    for j,ch in enumerate(word):
        if ch==' ': continue
        a=(j-(len(word)-1)*.5)*.0054/R
        t=text(o,ch,(r+.00019)*sin(a),.442*h,(r+.00019)*cos(a),.011,'ink',0,.78)
        t.rotation_euler.z=a

def stamp(B,i,w,h,k,length,paper):
    # Two printers, one stamp pad. The number on shop-made tickets is
    # written with a carpenter's pencil, varying the slope by stroke.
    rnd=random.Random(619+i)
    y=-length
    if i in (0,2,3,6,7,10,11):
        size=k*.0149
        for j,c in enumerate(str(291+3*i)):
            stroke=[]
            slant=rnd.uniform(.025,.232)
            off=rnd.uniform(-.069,.036)
            for p in DIGITS[c]:
                if len(p)==2: stroke.append(p)
                else:
                    a,b=stroke[-1]
                    for t in range(1,6):
                        f=t/5
                        stroke.append(((1-f)**2*a+2*(1-f)*f*p[0]+f*f*p[2],(1-f)**2*b+2*(1-f)*f*p[1]+f*f*p[3]))
            prev=None
            for a,b in stroke:
                pt=((a+.851*(j-1)+slant*b)*size,y-h*.322+(b+off+.043*j)*size)
                if prev: B.line(*prev,*pt,.00166,rnd.uniform(.0013,.00186)*k,0,'blue' if i in (0,7,11) else 'wine')
                prev=pt
    if i%3==0:
        cx=w*.224;cy=y-h*.699
        B.hoop(cx,cy,.00173,.012*k,.00099,'wine',24)
        B.hoop(cx,cy,.00173,.0098*k,.00049,'wine',20)
        star(B,cx,cy,.00174,.0064*k,'wine',5,.17*i)
    if i in (3,5,7,8,11):
        # Folded-back corner and crease
        B.poly([(w*.478,y-.859*h),(w*.493,y-.64*h),(w*.231,y-.856*h)],.00164,.00032,'dust')
        B.poly([(w*.224,y-.856*h),(w*.493,y-.64*h),(w*.171,y-.681*h)],.00195,.00043,'paper' if i%2 else 'card')
        B.line(w*.224,y-.856*h,w*.493,y-.64*h,.00219,.001,0,'cut')
    if i in (0,2,3,4,6,10):
        B.line(-.348*w,y-.766*h,-.258*w,y-.573*h,.00182,.0026,0,'wine')
        B.line(-.348*w,y-.766*h,-.417*w,y-.657*h,.00182,.0022,0,'wine')
    for j in range(34):
        s=-1 if j%4 else 1
        scar(B,w*rnd.uniform(.358,.469)*s,y-h*rnd.uniform(.043,.767),.00159,rnd.uniform(.00053,.0043),rnd.uniform(.0004,.0023),'dust' if j%5 else 'rust',rnd.uniform(-.77,.78))
    # Loose fibres at the string ends
    for j in range(3):
        B.line(.016,y+.011,.019+.0032*j,y+.009+j*.004,.0027,.001,0,'straw' if j!=2 else 'paper')

def varied_lids(B,o,j,k,w,h,deep,m,c):
    # Loose pasted wrappers and pinstriped corners on the cartons. One
    # lid was put back on the wrong box, two still have their string.
    n=5*j+k; rng1=random.Random(789+n)
    color=['paper','card','straw','pale','card'][n%5]
    line=['rust','green','blue','wine'][n%4]
    d=deep*.5
    B.box(0,h*.411,d+.0005,.731*w,h*.465,.0012,color,.00049)
    if n%3!=1:
        B.box(0,h*.413,d+.0012,.674*w,h*.384,.0003,line)
        B.box(0,h*.414,d+.0014,.65*w,h*.325,.0002,color)
    if n%2:
        B.box(0,h*.922,d+.0032,w+.004,.0017,.00031,'dust')
        B.box(0,h*.781,d+.0032,w+.004,.0014,.00031,line)
    if (j,k) in [(2,3),(0,1),(4,0)]:
        B.box(-w*.424,h*.443,d+.001,.014,h*.495,.0018,'navy' if k else 'wine',.00043,.13)
        text(o,str(4+n),-w*.424,h*.446,d+.0021,.0102,'ivory',.13,.87)
    text(o,c,w*rng1.uniform(-.036,.036),.404*h,d+.00181,min(.014,h*.333),line if n%2 else 'pencil',rng1.uniform(-.036,.032),.841,(n%3)*.083)
    for f in range(26):
        pos=rng1.choice([-1,1])*(w*.5-rng1.uniform(.001,.024))
        v=h*rng1.uniform(.796,.935)
        scar(B,pos,v,d+.00351,rng1.uniform(.001,.010),rng1.uniform(.00041,.00224),'dust' if f%3 else 'umber',rng1.uniform(-.409,.181))
    if j==2 and k==1:
        B.box(.033,.021,d+.0038,.019,.027,.00067,'lilac',0,.178)
        B.box(.034,.029,d+.0044,.016,.003,0,'wine',0,.178)
        text(o,'P',.032,.018,d+.0044,.016,'blue',.167,.9)

def smoke_marks(B):
    # Soft accretion above long-fixed cases. Fade opacity to clear at the
    # outer edge, and roughen the outline independently of the colour.
    mat=M['smoke']=bpy.data.materials.new(P+'smoke')
    bs=craft.principled(mat)
    bs.inputs['Base Color'].default_value=(.09,.049,.028,1)
    bs.inputs['Roughness'].default_value=.86
    nt=mat.node_tree
    att=nt.nodes.new('ShaderNodeAttribute')
    att.attribute_name='clock_dust'
    noise=craft._noise(nt,52,4,2.9,rough=.648)
    nt.links.new(craft._math(nt,'MULTIPLY',att.outputs['Fac'],noise.outputs['Fac']),bs.inputs['Alpha'])
    fade=[]
    for k,(x,z,r) in enumerate([(-.516,2.297,.36),(-.117,2.018,.105),(-.128,1.404,.086),(.084,1.802,.137),(-.355,1.798,.134),(.476,2.139,.241),(-.708,1.702,.198),(-1.153,2.27,.256)]):
        d=.00011+k*.00004
        for j in range(57):
            a=-1.37+j*.0489
            thick=.055+.009*sin(11*a)+.008*cos(21*a)
            q=len(B.v)
            for dr,f in ((-.021,.43),(.004,.65),(.019,.34),(thick*.694,.14),(thick,0)):
                B.v.append((min(.729,max(-1.409,x+(r+dr)*sin(a))),-d,z+(r+dr)*cos(a)))
                fade.append(f*min(1.,j/6,(56-j)/6))
            if j:
                for v in range(4):
                    B.face((q+v-5,q+v-4,q+v+1,q+v),'smoke')
    ob=B.end('auréoles',None)
    ob.data.attributes.new('clock_dust','FLOAT','POINT').data.foreach_set('value',fade)

def stack(x,d,count,j):
    names=[('RESSORTS','N° 22','GRAISSE','AIGUILLES'),('PIVOTS','ÉCHAPPEMENTS','RUBIS'),
           ('DE PARIS','ANCIEN','N° 34','ANNEAUX','BALANCIERS'),('VERRES','LIMES','ACIER','HUILE'),
           ('TIGES','CUIVRE','RESSORTS')]
    colors=['green','navy','card','wine','satin','ochre','paper','sky','lilac']
    z=LEDGE
    for k in range(count):
        B=Batch()
        h=u(.029,.052) if j!=0 else u(.036,.057)
        m=colors[(j*3+5*k+1)%len(colors)]
        c=names[j][k]
        xx=x+u(-.004,.004); dep=d+u(-.009,.009)
        turn=u(-.203,.24)
        if k==count-1:
            turn+=(.119,-.233,-.266,.312,-.094)[j]
            xx+=(.008,-.007,.017,-.011,.014)[j]
        elif k and k%2: xx-=.006
        o=obj('ecrin',None,None,xx,z,dep,0,turn)
        if j in (1,3):
            R=.061 if j==1 else .055
            B.disc(0,h*.49,0,R,h*.98,m,32,.001,True)
            for v in (.05,.81,.96):
                B.disc(0,h*v,0,R+.002,.003,('silver' if j==1 else 'brass') if v!=.81 else 'card',32,.0007,True)
            B.disc(0,h-.002,0,R+.001,.004,m,32,.001,True)
            for v in (.27,.60): B.disc(0,h*v,0,R+.00065,.001,'gold',32,0,True)
            tin_label(B,o,R,h,c)
        else:
            w=[.114,.125,.165,.091,.106][j];depth=.101 if j!=4 else .085
            B.box(0,h*.425,0,w,h*.85,depth,m,.0017)
            B.box(0,h*.864,0,w+.007,h*.272,depth+.006,'umber' if m=='satin' else m,.0024)
            B.box(0,h*.725,depth/2+.002,w+.006,.002,.003,'gold')
            varied_lids(B,o,j,k,w,h,depth,m,c)
            if k%3==2:
                B.box(-.237*w,h*.5,0,.003,h+.002,depth+.01,'ivory')
            if (j,k) in [(0,1),(2,4)]:
                B.box(.361*w,h*.5,0,.009,h+.001,depth+.009,'cut' if j==2 else 'dust',.00045,.018)
        B.end('boite',o)
        z+=h

def scar(B,x,z,d,width,h,m,a=0):
    pts=[(-.53,-.03),(-.27,.46),(-.16,.40),(.097,.51),(.193,.32),(.239,.05),(.528,-.11),(.174,-.42),(-.109,-.185)]
    B.poly([(x+xx,z+zz) for xx,zz in (rot(w*width,k*h,a) for w,k in pts)],d,0,m)

def dog_ear(B,x,z,d,w,h,m,angle=0):
    pts=[(-.5,-.5),(.5,-.5),(.5,.27),(.267,.5),(-.5,.5)]
    B.poly([(x+xx,z+zz) for xx,zz in (rot(f*w,k*h,angle) for f,k in pts)],d,.0008,m)
    B.poly([(x+xx,z+zz) for xx,zz in (rot(f*w,k*h,angle) for f,k in [(.268,.265),(.5,.27),(.267,.5)])],d+.00062,.0003,'card')

def bail(B,x,z,d,m,roundknob=False):
    B.disc(x,z,d+.003,.024,.006,m,24,.001)
    B.rim(x,z,d+.006,.021,.004,.004,'brass',24)
    if roundknob:
        B.turn(x,z,d+.006,[(.014,0),(.008,.011),(.013,.016),(.022,.021),(.022,.029),(.017,.034),(.009,.036)],m,22,True)
        screw(B,x,z,d+.042,.005,'ox')
    else:
        B.turn(x,z,d+.006,[(.013,0),(.008,.007),(.015,.009),(.012,.017),(.006,.018)],'brass',16,True)
        B.rim(x,z-.022,d+.015,.024,.006,.008,m,24)
        B.disc(x,z,d+.021,.006,.005,'gold',12,.001)
    for s in (-1,1): screw(B,x+.015*s,z+.005,d+.005,.003,'ox')

def index_card(B,o,x,z,d,w,h,m,title,canvas='paper',fs=.017,angle=0):
    B.box(x,z,d,w+.016,h+.014,.004,m,.002,angle)
    B.box(x,z,d+.0022,w+.004,h+.005,.001,'ink',0,angle)
    B.box(x,z,d+.003,w,h,.001,canvas,0,angle)
    for s in (-1,1):
        dx,dz=rot(s*(w*.5+.004),0,angle)
        screw(B,x+dx,z+dz,d+.0022,.0025,'brass')
    if title in ('BARILLETS','MONTRES','AIGUILLES','BRIDES','TIMBRES'):
        inkwork(B,o,x,z,d+.00356,w,h,angle,title)
        fs*=.843
    text(o,title,x,z,d+.00375,fs,'ink',angle,.79,.018)

def gauge(B,o):
    # A tarnished wire rule, screwed to the front edge and used as a straight edge.
    x=-.794;z=LEDGE-.0161;d=.46273
    B.box(x,z,d,.274,.018,.0028,'ox',.00065)
    B.box(x,z,d+.00127,.273,.017,.0009,'rule_worn',.00031)
    y=d+.00178
    for k in range(251):
        xx=x-.125+.001*k
        height=.0084 if k%10==0 else .00673 if k%5==0 else .00413
        B.box(xx,z+.0083-height*.5,y,.00051 if k%5==0 else .000277,height,0,'ink')
        if k%5==0:
            B.box(xx+.000377,z+.00814-height*.5,y+.000017,.000209,height,0,'nickel')
        if k%10==0: text(o,str(k//10),xx,z-.00428,y+.00003,.00731,'ink',0,.946)
    for s in (-1,1):
        B.disc(x+s*.131,z,d+.0016,.0045,.001,'umber',20,.00036)
        screw(B,x+s*.131,z,d+.00186,.0037,'steel')
    for k in range(14):
        xx=x-.127+k*.019
        B.box(xx,z-.00799,y+.000011,.018,.00031,0,'blonde')
    for j in range(243):
        xx=x+u(-.135,.135)
        zz=z+u(-.0077,.0077)
        scar(B,xx,zz,y+.00008,u(.0003,.0037),u(.00016,.00087),rng.choice(['gold','ox','brass','verdigris','rust']),u(-1,1)*.72)

def inkwork(B,o,x,z,d,w,h,angle,label):
    def point(dx,dz):
        q,v=rot(dx,dz,angle)
        return x+q,z+v
    for s in (-1,1):
        B.box(*point(0,s*h*.343),d,w*.852,.00052,0,'rust',0,angle)
        B.box(*point(0,s*h*.314),d,w*.851,.00020,0,'rust',0,angle)
        B.box(*point(s*w*.428,0),d,.00067,h*.702,0,'rust',0,angle)
        B.box(*point(s*(w*.5+.0013),0),d+.0006,.0027,h+.008,.0021,'brass',.00041,angle)
        B.box(*point(0,s*(h*.5+.0004)),d+.0007,w+.004,.0024,.0022,'brass',.00038,angle)
        for k in (-1,1):
            B.box(*point(s*w*.426,k*h*.327),d+.0001,.003,.003,0,'rust',0,.785+angle)
    xx,zz=point(w*.323,-.0027)
    text(o,'19 B' if label=='BARILLETS' else 'N° 7',xx,zz,d+.00009,.00845,'pencil',angle-.09,.81,.181)
    if label=='BARILLETS':
        for j in range(4):
            xx,zz=point(-w*.357,-.005+j*.0037)
            B.line(xx,zz,xx+.009,zz+.0015,d+.00012,.00067,0,'pencil')
        for k in range(78):
            v=math.sin(3.73*k)
            scar(B,*point(-w*.416+.006*v,.016*sin(7.6*k)),d+.000123,.0023,.00134,'dust' if k%5 else 'rust',v*.37)
        text(o,'VIII',*point(-.051,.0068),d+.000134,.00545,'wine',angle-.018,.83)
    for j in range(94):
        # Finger dirt concentrated in one corner and pinpricks near the frame
        vx=u(.304,.484)*w if j%2 else -.472*w
        vz=u(-.458,-.287)*h if j%3==0 else u(-.46,.46)*h
        scar(B,*point(vx,vz),d+.00006,u(.00031,.00286),u(.00024,.00097),'dust' if j%3 else 'umber',u(-.5,.5))
    for j in range(34):
        s=-1 if j%2 else 1
        scar(B,*point(u(-.43,.43)*w,s*(h*.5+.0002)),d+.00183,u(.0007,.0061),u(.00013,.00126),'rust' if j%3 else 'cut',u(-.3,.3))

def cast_handle(B,x,z,d):
    B.turn(x,z,d,[(.025,0),(.025,.0036),(.024,.0052),(.022,.006),(.018,.008),(.016,.006),(.01,.009)],'rule',48,True)
    B.rim(x,z,d+.0065,.021,.002,.0027,'brass',48)
    B.rim(x,z,d+.006,.0227,.0008,.0014,'ox',48)
    for j in range(24):
        a=j*tau/24
        B.tick(x,z,d+.008,.0167,.0013,.0041,a,'ox',.0009)
    B.turn(x,z,d+.006,[(.012,0),(.009,.003),(.008,.009),(.011,.012),(.012,.015),(.011,.018),(.009,.020),(.005,.021)],'rule',36,True)
    B.rim(x,z-.022,d+.017,.025,.006,.011,'rule',44)
    B.rim(x,z-.023,d+.022,.024,.001,.0012,'brass',44)
    B.disc(x,z,d+.027,.0068,.003,'brass',28,.0011)
    screw(B,x,z,d+.028,.0047,'ox')
    for s in (-1,1): screw(B,x+s*.014,z+.007,d+.008,.003,'steel')
    for j in range(78):
        a=u(-pi,pi);rr=u(.016,.024)
        scar(B,x+rr*sin(a),z+rr*cos(a),d+.00734,u(.00031,.0034),u(.0002,.001),rng.choice(['rust','verdigris','ox']),a)

def ledge_dressing(o):
    # At the edge above the wire rule an offcut with the spring size is
    # kept in place under loose winding hardware. One end is folded down.
    R=random.Random(42473)
    flat=obj('tablette',None,o,0,LEDGE,0)
    flat.rotation_euler.x=-pi/2
    B=Batch()
    # The band wraps the vertical radius of the lip.
    x=-.598
    B.poly([(x-.024,-.4598),(x+.024,-.4598),(x+.018,-.341),(x-.029,-.344)],.00029,.00051,'paper')
    for j in range(8):
        B.box(x-.002-j*.00041,-.452+j*.010,.00058,.041,.00056,0,'rust',0,-.042)
    B.box(x+.013,-.403,.00061,.0007,.11,0,'wine',0,-.041)
    for j in range(2):
        text(flat,['N°  128','L. AUBRY'][j],x-.004,-.447+j*.029,.00065,.0078,'pencil',-.011,.94,.15)
    # An old key lies on the paper, the other loose above the middle of the rule.
    for i,(xx,yy,a,m) in enumerate([(-.607,-.419,-.292,'old_copper'),(-.783,-.429,1.213,'bluesteel')]):
        K=Batch()
        K.box(0,.014,.0049,.008,.033,.007,m,.0016)
        K.box(0,.001,.0048,.012,.022,.010,m,.0016)
        for j in (-1,1):
            K.rim(.009*j,.034,.0037,.0117,.0039,.0064,m,36)
            K.hoop(.009*j,.034,.007,.0107,.00061,'nickel' if i else 'blonde',32)
        K.box(0,.034,.0041,.004,.014,.007,'bronze',.0006)
        for j in (0,1):
            K.box(0,-.007+j*.017,.005,.013,.002,.011,'blonde' if i else 'nickel',.00081)
        K.disc(0,.02,.00842,.0032,.00079,'ox',20,.00021)
        K.box(0,.02,.00884,.0041,.00066,0,'ink',0,-.6)
        for k in range(24):
            scar(K,R.uniform(-.004,.004),R.uniform(-.009,.008),.01004,R.uniform(.0006,.0023),.00049,'bronze' if k%2 else 'rust',R.uniform(-.33,.72))
        K.end('remontoir',flat,xx,yy,.00054 if i==0 else 0,a)
    # Slotted screws waiting for a missing cover, with two separate washers.
    for xx,yy,rad,m in [(-.625,-.443,.0054,'bronze'),(-.714,-.436,.0062,'ox'),(-.503,-.441,.0043,'blue')]:
        B.disc(xx,yy,.003,rad*.55,.006,m,16,.00053)
        for k in range(4):
            B.disc(xx,yy,.00061+k*.00122,rad*.692,.0007,m,16,.00027)
        B.disc(xx,yy,.00698,rad,.0031,m,24,.00085)
        B.box(xx,yy,.00858,rad*1.708,.0011,0,'dark',0,R.uniform(-pi,pi))
    for xx,yy,a,m in [(-.695,-.443,-.816,'silver'),(-.502,-.422,1.091,'bronze')]:
        K=Batch()
        K.disc(0,.003,.0049,.0028,.011,m,18,.00042,True)
        for j in range(7):
            K.disc(0,j*.00124,.0049,.00331,.00061,m,14,.00025,True)
        K.disc(0,-.004,.0049,.0051,.0034,m,24,.00051,True)
        K.box(0,-.0058,.0049,.0011,.00021,.0094,'ink',0)
        K.end('vis_couchee',flat,xx,yy,0,a)
    for xx,yy in ((-.645,-.438),(-.683,-.427),(-.468,-.439)):
        B.rim(xx,yy,.00088,.0065,.0026,.0018,'rule_worn',24)
    # The dismounted ratchet of a spring barrel laid on the wood.
    xx=-.539; yy=-.432
    B.disc(xx,yy,.0019,.0176,.0039,'malachite',48,.001)
    B.rim(xx,yy,.0032,.0174,.0021,.003,'blonde',44)
    B.rim(xx,yy,.0048,.0068,.003,.005,'nickel',28)
    B.box(xx,yy,.0043,.0069,.0069,0,'dark',0,-.33)
    for k in range(33):
        a=k*tau/33
        B.poly([(xx+rad*sin(a+b),yy+rad*cos(a+b)) for b,rad in [(-.095,.0174),(-.059,.02001),(-.032,.02023),(.085,.0174)]],.002,.0032,'blonde')
    for k in range(6):
        a=k*pi/3+.14
        B.disc(xx+.011*sin(a),yy+.011*cos(a),.004,.00323,.00044,'dark',16)
    B.hoop(xx,yy,.00429,.0145,.00052,'gold',44)
    # Broken return spring, coiled strip steel unwinding at the end.
    x0=-.432;y0=-.427
    for k in range(149):
        a=k*.188
        rad=.0047+k*.000092
        xx=x0+rad*cos(a);yy=y0+rad*sin(a)
        if k>131:
            xx-=(k-131)*.00106; yy-=(k-131)*.00033
        if k:
            B.line(lx,ly,xx,yy,.004,.00071,.008,'bluesteel')
            B.line(lx,ly,xx,yy,.00808,.00054,.00034,'silver')
        lx,ly=xx,yy
    # A worn pencil stub, its ferrule and exposed graphite core.
    K=Batch()
    K.turn(0,0,.0038,[(.0036,-.035),(.0038,.020)],'wine',8,True,True)
    K.turn(0,.02,.0038,[(.00381,0),(.00084,.011)],'cut',8,True,True)
    K.turn(0,.031,.0038,[(.00084,0),(.00024,.0031)],'pencil',10,True,True)
    for j in range(3):
        K.disc(0,-.033+j*.0021,.0038,.00394,.00103,'nickel',12,.00026,True)
    K.end('mine',flat,-.34,-.438,0,1.832)
    # Bright shavings are concentrated near the winding shafts.
    for j in range(178):
        x=R.choice([-.774,-.688,-.478,-.379])+R.gauss(0,.022)
        y=R.uniform(-.455,-.409)
        if j%5:
            scar(B,x,y,.00012,R.uniform(.00074,.005),R.uniform(.00028,.0021),R.choice(['dust','ox','dark','brass']),R.uniform(-1,1))
        else:
            B.box(x,y,.00046,R.uniform(.00072,.0025),R.uniform(.00053,.00183),.001,'brass' if j%2 else 'cut',.00031,R.random()*pi)
    B.end('pieces_en_attente',flat)
    # A folded tip, loose enough to lift a few millimetres in the draught.
    x=-.598
    B=Batch()
    for j in range(7):
        a=j*pi/12
        for off in (-.024,.024):
            for r in (.0032,.00374):
                B.v.append((x+off,-.4587-r*sin(a),LEDGE-.0032+r*cos(a)))
        if j:
            k=len(B.v)-4
            for p,q in ((0,1),(1,3),(3,2),(2,0)):
                B.face((k+p-4,k+q-4,k+q,k+p),'paper',True)
    B.end('pli',o)
    tab=obj('billet',None,o,x,LEDGE-.0032,.46216)
    B=Batch()
    edge=[(.024-j*.0034,-.046+R.uniform(-.001,.0013)+.00049*j) for j in range(15)]
    B.poly([(-.024,0),(.024,0),(.0251,-.041)]+edge+[(-.024,-.033)],0,.0005,'paper')
    B.box(.019,-.021,.00028,.0009,.042,0,'wine',0,-.027)
    for j in range(4):
        B.box(0,-.004-j*.0107,.00031,.047,.00056,0,'rust',0,-.018)
    B.box(.0001,-.006,.00034,.041,.00134,0,'wine',0,-.025)
    text(tab,'RESSORT',-.001,-.0104,.00041,.0077,'wine',-.016,.91)
    text(tab,'11  ×  32',-.001,-.021,.00041,.0105,'blue',-.109,.82,.19)
    text(tab,'128',-.009,-.0318,.00043,.0097,'pencil',.044,.95,.2)
    B.line(-.003,-.033,.012,-.027,.00047,.00081,0,'wine')
    for j in range(25):
        scar(B,R.uniform(-.021,-.011),R.uniform(-.034,-.002),.00037,R.uniform(.00041,.0027),R.uniform(.00039,.0016),'dust',R.uniform(-1,1))
    B.end('fiche_de_ressort',tab)
    animate(tab,[(f,-.089-.048*sin(f*.107)-.024*sin(f*.284+.9)-.079*math.exp(-((f-71)/12)**2)) for f in range(-2,126,2)],0)

def lip_wear(B,o):
    # A new sliver of beech let into the front of the cabinet and
    # scarring from measuring lengths of blued steel.
    R=random.Random(6881)
    x=-.493
    B.poly([(x+dx,LEDGE+dz) for dx,dz in ((-.052,-.005),(.044,-.005),(.036,-.016),(.001,-.016),(-.004,-.019),(-.045,-.018))],.46178,.00077,'satin')
    for s in (-1,1):
        xx=x+s*.032
        B.disc(xx,LEDGE-.011,.46219,.0028,.00052,'ox',18,.00016)
        B.disc(xx,LEDGE-.011,.46263,.00212,.00074,'nickel',14,.00022)
        B.box(xx,LEDGE-.011,.46303,.003,.00069,0,'ink',0,s*.56)
    for j in range(56):
        scar(B,x+R.uniform(-.041,.037),LEDGE+R.uniform(-.0156,-.0053),.46221,R.uniform(.0015,.0115),R.uniform(.00022,.00097),R.choice(('umber','dust','walnut')),R.gauss(.02,.049))
    for k in range(19):
        xx=R.uniform(-.92,-.316)
        span=R.uniform(.011,.049)
        z=LEDGE-R.uniform(.0032,.0055)
        for j in range(R.randint(5,17)):
            a=R.uniform(-span*.52,span*.52)
            h=R.uniform(.00038,.00155)
            scar(B,xx+a,z-.0012+R.gauss(.001,.0011),.46177,R.uniform(.0021,.0116),h,R.choice(['cut','satin','dust','black']),R.uniform(-.126,.143))
    for j in range(37):
        x=R.uniform(-.953,-.386)
        z=LEDGE-R.uniform(.0042,.032)
        scar(B,x,z,.46174,R.uniform(.003,.039),R.uniform(.00021,.00084),'cut' if j%4 else 'umber',R.uniform(-.183,.104))

def cabinet():
    o=obj('buffet')
    B=Batch()
    mid=(LEFT+RIGHT)/2; w=RIGHT-LEFT-.01
    B.box(mid,LEDGE/2,.188,w-.044,LEDGE-.027,.37,'black',.003)
    B.box(mid,LEDGE-.018,.231,w,.036,.461,'walnut',.003)
    B.box(mid,LEDGE-.042,.222,w-.004,.015,.442,'umber',.003)
    B.box(mid,LEDGE-.052,.214,w-.012,.014,.427,'satin',.002)
    B.box(mid,LEDGE-.029,.461,.995*w,.005,.004,'cut',.001)
    B.box(mid,base.FLOOR+.047,.192,w-.034,.094,.381,'umber',.004)
    B.box(mid,.089,.217,w-.024,.024,.427,'walnut',.003)
    for s in (-1,1):
        B.box(mid+s*(w*.5-.023),.55,.394,.035,.899,.054,'oak',.004)
        B.box(mid+s*(w*.5-.025),.55,.421,.017,.867,.007,'rose',.002)
    # Intentional wear along the top lip; yellow poplar under brown shellac.
    for j in range(109):
        x=u(LEFT+.026,RIGHT-.032)
        scar(B,x,LEDGE-u(.004,.008),.46162,u(.003,.020),u(.0006,.0028),'cut' if j%3 else 'umber',u(-.13,.13))
    for j in range(84):
        x=u(LEFT+.028,RIGHT-.03)
        scar(B,x,LEDGE-u(.013,.024),.46162,u(.006,.029),u(.0006,.0021),'umber' if j%3 else 'dust',u(-.31,.09))
    # two tiers of half width drawers over plan storage
    titles=['REBUTS','BRONZES','GONGS','VERRES','CADRANS','CADRANS  B','MOUVEMENTS','PENDULES','MONTRES','BALANCIERS','EN ATTENTE','CHAÎNES','RESSORTS','CLEFS','COURONNES','ANNEAUX','ÉPAVES','ACIER','AIGUILLES','BARILLETS','VIS','BRIDES','TIGES','TIMBRES']
    cols,rows=DRAWERS
    no=0
    for j in range(rows):
        n=cols*(2 if j>=rows-2 else 1)
        gap=(w-.085)/n
        for k in range(n):
            x=mid+(k+.5-n/2)*gap; z=.177+j*.150+u(-.0016,.0016)
            d=.409+u(-.005,.006)+(.022 if no in [4,14,18,22] else 0)
            width=gap-.007
            m=['walnut','walnut','walnut','satin','walnut','umber'][rng.randrange(6)]
            B.box(x,z,d-.033,width,.141,.066,m,.0035)
            B.box(x,z,d+.0004,width-.029,.112,.0092,m,.0036)
            for s in (-1,1):
                B.box(x,z+s*.055,d+.004,width-.031,.004,.004,'umber',.0009)
                B.box(x+s*(width*.5-.015),z,d+.003,.005,.111,.004,'umber',.0009)
            color='card' if no%4 else 'paper'
            if no not in (1,12,23):
                index_card(B,o,x,z+.018,d+.007,min(.177,width*.416),.039,'ox',titles[no],color,.022,u(-.034,.031))
            else:
                for s in (-1,1): screw(B,x+s*.066,z+.018,d+.006,.0033,'ox')
            for s in (-1,1):
                bx=x+s*width*.327
                # missing handle, bare rosette
                if no in (19,20,23):
                    cast_handle(B,bx,z+.003,d+.005)
                elif (no!=5 or s<0) and no!=18:
                    bail(B,bx,z+.003,d+.005,'brass' if no%3 else 'ox',no in [0,2,4,7,10,11])
                else: B.disc(bx,z,d+.006,.012,.003,'umber',16)
                for t in range(7):
                    scar(B,bx+u(-.034,.034),z+u(-.045,.031),d+.00517,u(.003,.028),u(.0006,.0028),'cut' if t%3 else 'black',u(-.57,.52))
            B.disc(x,z-.026,d+.006,.014,.003,'brass',24,.001)
            B.disc(x,z-.022,d+.0076,.004,.0005,'ink',12)
            B.box(x,z-.03,d+.0079,.006,.012,0,'ink')
            if no in (3,4,7,15,18):
                dog_ear(B,x+width*.253,z+.046,d+.012,.063,.057,'paper',.112*(no%4-2))
                B.box(x+width*.253,z+.061,d+.014,.053,.005,0,'wine',0,.112*(no%4-2))
                text(o,'N° '+str(207+no*3),x+width*.253,z+.046,d+.014,.016,'pencil',.112*(no%4-2),.9,.09)
            no+=1
    gauge(B,o)
    lip_wear(B,o)
    ledge_dressing(o)
    B.end('bahut',o)

def key(B,x,z,d,size,angle,style):
    # Hollow shafts and brass bows.
    m=['brass','ox','gold','silver'][style%4]
    def pos(l,h): return rot(size*l,size*h,angle)
    def center(l,h):
        dx,dz=pos(l,h)
        return x+dx,z+dz
    def rect(l,h,w,t,dp=.006,off=0,mt=m):
        B.box(*center(l,h),d+off,w*size,t*size,dp,mt,.0012,angle)
    rect(0,-.053,.009,.063)
    rect(0,-.08,.014,.021,.012)
    rect(0,-.07,.017,.004,.014,.0003,'gold')
    rect(0,-.035,.015,.005,.011,.0003,'ox')
    if style%3:
        for s in (-1,1): B.rim(*center(s*.012,-.015),d,.0148*size,.005*size,.008,m,20)
        rect(0,-.014,.009,.022,.006)
    else:
        B.rim(*center(0,-.014),d,.019*size,.007*size,.009,m,24)
    if style%4==3:
        rect(.011,-.08,.015,.007)
        rect(.013,-.074,.012,.004)
    else:
        rect(0,-.088,.007,.004,.001,.0061,'ink')

def hanger(B,x,z,d,size=1,visible=True):
    if visible:
        B.box(x,z+.009,d-.019,.021*size,.039*size,.004,'ox',.0019)
        screw(B,x,z+.022*size,d-.017,.004*size,'silver')
    B.disc(x,z,d-.008,.0043*size,.029,'brass',14,.001)
    B.disc(x,z,d+.006,.0064*size,.006,'gold',16,.0018)

def tag(i,x,z,d,a,k,length):
    B=Batch()
    hanger(B,x,z,d,k,True)
    if i not in (5,8,9,11,13): key(B,x-.005*k,z-.004,d+.003,k,a+.249+(i%3)*.146,i)
    B.disc(x,z,d+.010,.0024,.014,'ox',10)
    B.disc(x,z,d+.017,.0039,.003,'brass',14,.001)
    if i==11:
        B.disc(x,z+.015,d-.043,.0035,.061,'silver',14)
    if i in (4,12,13,14):
        B.disc(x,z+.015,d-.027,.003,.028,'brass',12)
    B.end('piton',None)
    o=obj('fiche_%02d'%i,None,None,x,z,d+.016)
    B=Batch()
    m=['paper','lilac','pale','straw','sky','lilac','card','pale','lilac','card','paper','straw','card','paper','ivory'][i]
    w=k*u(.046,.067); h=k*u(.071,.096)
    for s in (-1,1):
        pts=[(0,0),(.004*s,-.004),(.005*s+u(-.005,.004),-length*.54),(.002*s,-length+.002),(0,-length)]
        wire(B,pts,0,.00136,'ivory' if i%2 else 'card')
    B.box(.001,-length+.005,.0005,.007,.004,.003,'card',.001,.213)
    wire(B,[(.003,-length+.003),(.015,-length+.013),(.024,-length+.012)],.002,.0016,'card')
    pts=[(-w*.5,-h*.84),(w*.48,-h*.86),(w*.5,-h*.031),(w*.24,h*.14),(-w*.22,h*.14),(-w*.5,-h*.039)]
    if i in (1,3,7,9):
        pts=[(-.5*w,-.828*h),(.471*w,-.857*h),(.493*w,.123*h),(-.486*w,.128*h)]
    if i in (0,2,4,10):
        pts=[(-w*.5,-h*.685),(-w*.224,-h*.851)]+pts[1:]
    B.poly([(vx,vy-length) for vx,vy in pts],.001,.00087,m)
    stamp(B,i,w,h,k,length,m)
    B.rim(0,-length,.00185,.0065*k,.0024*k,.0016,'brass',16)
    B.disc(0,-length,.00171,.004*k,.00068,'umber',14)
    if i%3!=1:
        B.box(0,-length-h*.156,.00149,w*.964,h*.061,0,'wine' if i%2 else 'navy')
        B.box(0,-length-h*.645,.00149,w*.79,h*.009,0,'rust')
    else:
        B.box(0,-length-h*.183,.00149,w*.894,h*.009,0,'pencil')
    for j in range(2):
        B.box(0,-length-h*(.432+.126*j),.00149,w*.831,h*.007,0,'rust')
    for j in range(7):
        a1=-w*.38+j*.093*w
        B.line(a1,-length-h*.714,a1+u(.001,.006),-length-h*u(.659,.774),.00154,.00081,0,'pencil')
    B.end('carton',o)
    skew=u(-.06,.06)
    if i not in (0,2,3,6,7,10,11):
        text(o,str(291+3*i),0,-length-h*.322,.00168,k*.0234,'wine' if i%3==0 else 'ink',skew,.921,.096)
    text(o,OWNERS[i],0,-length-h*.50,.00167,k*.0117,'blue' if i%3==0 else 'pencil',u(-.081,.042),.837,.06*(i%4))
    # The brass bows are heavy; the tied cards alone catch the draught.
    animate(o,[(f,a+(.078 if i%4==0 else .032)*sin((f+i*11)*tau/(46+i*.9))+.012*sin(.172*f+3*i)) for f in range(-1,125,3)])
    animate(o,[(f,(.161 if i in (0,4,7,9) else .114)*sin(.115*f+i*1.63)+.058*sin(.21*f+i*.405)) for f in range(-1,125,3)],2)

def hardware():
    for j,row in enumerate(DOCKETS): tag(j,*row)
    for i,(x,z,d,a) in enumerate(HOOKS):
        B=Batch()
        hanger(B,x,z,d,.86)
        B.end('patere',None)
        B=Batch()
        key(B,0,0,0,.712+.151*(i%3),a,i)
        bow=B.end('clef',None,x,z,d-.001)
        if i in (0,3,5,7,11):
            animate(bow,[(f,.018*sin(.29*f+1.96*i)+.029*math.exp(-((f-68-i)/19)**2)*sin(.592*f+1.377*i)) for f in range(-2,124,2)])

def ghost_materials():
    for name,rgb,alpha in [('ghost',(.691,.612,.429),.38),('ring',(.115,.084,.048),.176),('soot',(.071,.035,.021),.283),('rubbed',(.094,.061,.028),.59),('haze',(.49,.481,.47),.098)]:
        m=M[name]=bpy.data.materials.new(P+name)
        b=craft.principled(m)
        b.inputs['Base Color'].default_value=(*rgb,1)
        b.inputs['Alpha'].default_value=alpha
        b.inputs['Roughness'].default_value=.915
        craft.vary(m,scale=15,hue=.023,rough=.072,value=.31)

def bracket(B,x,z,d,w,thin=False):
    # Keyhole plates, used even when there is no longer a clock.
    B.box(x,z,d+.004,w,w*1.893,.008,'ox' if thin else 'steel',.0013)
    B.disc(x,z+w*.945,d+.004,w*.50,.008,'ox' if thin else 'steel',16,.001)
    screw(B,x,z+w*.941,d+.008,w*.215,'silver')
    B.box(x,z-w*.612,d+.015,.007,.006,.024,'ox',.001)
    B.disc(x,z-w*.598,d+.027,.006,.003,'brass',14,.001)

def afterimages():
    # Only the arcs of these old case outlines show between today's clocks.
    # Where a hanging iron worked loose, it broke up the edge of the plaster.
    R=random.Random(74411)
    B=Batch()
    fields=[(-.804,2.135,.141),(-.406,1.856,.168),(.197,2.383,.175),
            (-.236,1.471,.175),(.159,1.562,.134),(-.937,1.418,.147)]
    for j,(x,z,r) in enumerate(fields):
        d=.00263+j*.00032
        pts=[]
        for k in range(72):
            a=k*tau/72
            rr=r-R.uniform(.001,.004)
            pts.append((x+rr*sin(a),z+rr*cos(a)))
        B.poly(pts,d,0,'ghost')
        for k in range(103):
            a=k*tau/103
            t=r+.0024*sin(a*7.36)+.0012*cos(21.3*a)
            thick=R.uniform(.003,.0095)
            band(B,x,z,d+.00004,t+.005,thick,a,a+.0607,'soot',2)
            if k%7: band(B,x,z,d+.00007,t+.001,.0019,a,a+.0607,'rubbed',1)
            if k%5==0:
                for j1 in range(5):
                    rr=R.gauss(t,.006)
                    v=a+R.uniform(.01,.09)
                    scar(B,x+rr*sin(v),z+rr*cos(v),d+.00009+R.uniform(.000006,.00009),R.uniform(.003,.018),R.uniform(.0016,.0043),'ring' if j1%2 else 'soot',v)
    nails=[(-.909,2.183),(-.886,2.272),(-.878,1.925),(-.899,1.658),
           (-.504,1.34),(-.484,1.591),(-.501,1.916),(-.303,1.957),
           (-.238,1.499),(-.194,1.321),(-.031,1.461),(.131,1.321),(.233,1.603),
           (.246,1.767),(.259,2.097),(.262,2.358),(.204,2.456),(.339,2.493),(.201,2.632)]
    for j,(x,z) in enumerate(nails):
        d=.00491
        for q in range(R.randrange(4,10)):
            scar(B,R.gauss(x,.004),R.gauss(z,.005),d+q*.000041,R.uniform(.006,.018),R.uniform(.003,.009),'dust' if q%3 else 'ring',R.uniform(-1.4,1.4))
        r=R.uniform(.0027,.005)
        B.disc(x,z,d+.00049,r*1.438,.00019,'rust',12)
        B.disc(x,z,d+.00074,r,.00031,'ink',12)
        if j%3==0 or j==16:
            xx=x+R.uniform(-.011,.009)
            B.disc(x,z,.012,.0024,.022,'russet',10)
            B.line(x,z,xx,z+.009,.021,.0041,.0043,'russet')
            B.disc(xx,z+.009,.023,.0058,.0048,'bluesteel',10,.0011)
            B.box(xx,z+.009,.02549,.007,.0012,0,'dark',0,.717*j)
        # A rust streak below a damp iron nail.
        if j%2:
            for q in range(3):
                B.line(x+R.uniform(-.003,.003),z-.003,x+R.uniform(-.003,.004),z-R.uniform(.014,.051),d+.00059+q*.000032,.0018+q*.00041,0,'soot')
    smoke_marks(Batch())
    B.end('enduit_eclate',None)

def old_circuits():
    # Remnants of the station time feed and two testing wires on porcelain
    # bobbins. They sag in the spaces between the wall brackets.
    B=Batch()
    for x,z,large in [(-.897,2.038,False),(-.493,1.433,False),(.24,2.394,True),(.232,2.008,False),(.193,1.555,False),(-.613,1.913,False)]:
        r=.034 if large else .0143
        B.disc(x,z,.011,r+.001,.021,'ebonite',24,.0015)
        B.disc(x,z,.025,r,.012,'ivory',24,.0026)
        B.rim(x,z,.031,r*.876,.0026,.003,'dust',24)
        screw(B,x,z,.032,.005,'blue')
        if large:
            for s in (-1,1):
                screw(B,x+s*.019,z,.032,.004,'brass')
            B.box(x,z-.038,.015,.02,.016,.021,'ebonite',.003)
    circuits=[
        ([(-.504,1.928),(-.613,1.914),(-.896,2.039),(-.991,2.271)],.0061,'ebonite',.055),
        ([(-.493,1.433),(-.497,1.633),(-.614,1.914),(-.509,1.925)],.0038,'old_copper',.046),
        ([(-.335,2.416),(-.069,2.593),(.24,2.394),(.41,2.494)],.0056,'black',.093),
        ([(.241,2.394),(.232,2.008),(.193,1.555),(.137,1.708)],.0048,'ebonite',.063),
        ([(.235,2.394),(.226,2.008),(.074,1.814),(-.075,2.073)],.0037,'rust',.086)]
    for j,(path,diam,m,sag) in enumerate(circuits):
        d=.017+j*.0011
        for (x,z),(a,b) in zip(path,path[1:]):
            n=max(10,int(math.hypot(x-a,z-b)*85))
            prev=(x,z)
            for k in range(1,n+1):
                f=k/n
                bow=sin(f*pi)*min(sag,.346*math.hypot(x-a,z-b))
                xx=x+f*(a-x)+bow*(.241 if j%2==0 else -.166)
                yy=z+f*(b-z)-bow*(.831+.119*cos(f*pi))
                B.line(*prev,xx,yy,d,diam,diam,m)
                if j!=4:
                    B.line(prev[0],prev[1]+.00056,xx,yy+.00056,d+.48*diam,.00135,.0011,'steel' if (k//2)%2 else 'umber')
                prev=(xx,yy)
    B.end('lignes_horaires',None)

def wall_traces():
    ghost_materials()
    B=Batch()
    for j,(x,z,r) in enumerate(GHOSTS):
        d=.0005+j*.00027
        B.poly([(x+r*.984*sin(k*tau/80),z+r*.984*cos(k*tau/80)) for k in range(80)],d,0,'ghost')
        for k in range(95):
            a=k*tau/95
            if rng.random()<.79:
                band(B,x,z,d+.000052,r+u(.0001,.005),u(.004,.011),a,a+.069,'ring',3)
            if rng.random()<.37:
                band(B,x,z,d+.000105,r+u(-.001,.0003),u(.001,.003),a,a+.068,'soot',2)
        for k in range(52):
            a=u(0,tau); v=r+u(-.019,.014)
            scar(B,x+v*sin(a),z+v*cos(a),d+.00015,u(.003,.025),u(.001,.005),'ring' if k%4 else 'soot',a+.04)
        for k in range(4):
            xx=x+u(-.018,.018)
            zz=z+r+u(-.059,.011)
            B.disc(xx,zz,.00227,.0048,.00012,'ring',12)
            B.disc(xx,zz,.00239,.0019,.00012,'umber',10)
    for i,(x,z,r,d,m,a,n) in enumerate(ROUNDS):
        if i!=7: bracket(B,x,z+r-.018,.002,.018,i%2)
    for i,(x,z,r,d,a) in enumerate(CUCKOOS):
        for s in (-1,1):
            bracket(B,x+s*.111,z+.114,.002,.021)
    for i,(x,z,w,foot,L,d,period,phase,m) in enumerate(REGULATORS):
        for s in (-1,1):
            bracket(B,x+s*(w*.5-.026),z+w*.5+.026,.001,.026,i%2)
    for x,z,r,L,T,phase in WAGS: bracket(B,x,z+.131,.001,.027,True)
    B.end('ancienne_implantation',None)

def framed_slip(i,x,z,w,h,a):
    o=obj('cadre',None,None,x,z,.0026,a)
    B=Batch()
    wood=['rose','walnut','black','silver','umber','oak','black','rose'][i]
    B.box(0,0,.008,w,h,.016,wood,.003)
    B.box(0,0,.017,w-.016,h-.016,.003,'card',.001)
    for s in (-1,1):
        B.box(0,s*(h-.008)/2,.017,w-.008,.009,.013,wood,.002)
        B.box(s*(w-.008)/2,0,.017,.009,h,.013,wood,.002)
        B.box(0,s*(h-.019)/2,.020,w-.019,.0017,.002,'brass')
        B.box(s*(w-.019)/2,0,.020,.0017,h-.019,.002,'brass')
    if i in (0,2,5,7):
        # Early albumen prints. A distant jagged range, chapel and dark firs.
        p=w*.5-.014;q=h*.5-.016
        B.box(0,.002,.01885,p*2,q*2,.0005,'dust' if i in (0,7) else 'pale')
        for j,v in enumerate(['card','rust','umber']):
            pts=[(-p,.002-q)]
            for k in range(15):
                xx=2*p*k/14-p
                zz=q*(.43-j*.341+u(-.122,.201)+sin(k*.8+j*3)*.18)
                pts.append((xx,zz+.002))
            B.poly(pts+[(p,.002-q)],.0192+.00012*j,0,v)
        B.box(-p*.31,0,.01955,p*.311,q*.69,0,'ivory')
        B.poly([(-p*.513,q*.287),(-p*.31,q*.846),(-p*.119,q*.287)],.0196,0,'black')
        B.disc(-p*.309,q*.13,.0197,p*.078,.0001,'umber',12)
        for k in range(12):
            xx=u(-p*.796,p*.82)
            hh=q*u(.366,.985)
            B.poly([(xx-p*.141,-q*.731),(xx,-q*.731+hh),(xx+p*.141,-q*.731)],.01985+u(0,.0001),0,'dark')
    elif i in (1,4):
        r=min(w,h)*.32
        B.rim(0,.006,.01947,r,.0015,.00062,'ox',40)
        for j in range(24): B.tick(0,.006,.01975,r*.874,.00074,r*.11,j*tau/24,'pencil')
        for j in range(5):
            B.tick(0,.006,.0199,r*.419,.0014,r*.79,j*tau/5+.19,'pencil')
        B.disc(0,.006,.0203,r*.16,.0004,'ox',16)
        text(o,'Fig. '+str(21+i),0,-r-.005,.02,.013,'pencil',0,.90,.12)
    else:
        text(o,'BON DE DÉPÔT',0,h*.241,.019,.012,'wine',0,.88)
        for j in range(4):
            B.box(0,(.11-j*.116)*h,.0191,w*.694,.001,0,'rust')
            for k in range(11):
                xx=w*(-.31+k*.047)
                B.line(xx,(.137-j*.116)*h,xx+w*.037,(.146-j*.116)*h+u(-.004,.004),.01927,.001,0,'pencil')
    # Fine hanging wire
    for s in (-1,1): B.line(s*w*.331,h*.491,0,h*.662,.007,.0016,.002,'ox')
    B.disc(0,h*.667,.005,.0028,.009,'steel',12,.001)
    sketch_details(B,i,w,h)
    B.end('souvenir',o)

def spares():
    # A retired drop weight and its return hung beside the Vienna regulator.
    B=Batch()
    x=-1.393; d=.171
    B.box(x+.009,2.347,d,.023,.042,.022,'old_copper',.002)
    B.box(x+.017,2.347,d,.007,.092,.028,'russet',.001)
    B.disc(x,2.347,d+.017,.013,.035,'bluesteel',18,.002)
    screw(B,x,2.347,d+.036,.006,'nickel')
    B.rim(x,2.340,d+.024,.014,.003,.008,'blonde',20)
    chain(B,x+.003,2.329,1.604,d+.024,True,'bronze')
    chain(B,x-.005,2.329,1.827,d+.016,False,'nickel')
    B.rim(x-.005,1.822,d+.016,.009,.0028,.004,'nickel',18)
    weight(B,x+.003,1.603,d+.024,.0144,.195,'blonde')
    for j in range(4):
        B.disc(x+.003,1.541-.007*j,d+.024,.0151,.0034,'russet' if j!=1 else 'nickel',16,.0007,True)
    B.end('poids_de_rechange',None)

def sketch_details(B,i,w,h):
    # Two engraved plates and the intricate roofs on the tiny prints.
    if i in (1,4):
        r=min(w,h)*.32
        for k in range(34):
            a=k*tau/34
            B.tick(0,.006,.02018,r*1.024,.00224,.00443,a,'pencil')
        B.hoop(0,.006,.02018,r*.746,.00107,'rust',48)
        for k in range(9):
            B.tick(0,.006,.0204,r*.214,.0018,.005,k*tau/9,'rust')
        B.hoop(0,.006,.02051,r*.263,.00157,'pencil',24)
        for s in (-1,1):
            B.line(s*r*.88,.006+r*.97,s*r*.88,.006+r*1.217,.02027,.00086,0,'pencil')
            B.line(s*r*.88,.006+r*1.118,s*r*.275,.006+r*1.118,.02027,.00086,0,'pencil')
    if i in (0,2,5,7):
        p=w*.5-.014;q=h*.5-.016
        B.box(-p*.296,q*.14,.01988,.0028,.005,0,'rust')
        B.box(-p*.31,-q*.146,.01999,p*.124,q*.288,0,'umber')
        B.line(-p*.31,q*.718,-p*.31,q*.986,.01979,.0013,0,'ink')
        B.line(-p*.387,q*.906,-p*.224,q*.906,.01979,.0011,0,'ink')
        for k in range(5):
            x=p*(.064+k*.164)
            y=q*(.053+.083*sin(k*13.01))
            B.box(x,y,.01975,p*.151,q*.171,0,'card' if k%2 else 'dust')
            B.poly([(x-p*.116,y+q*.068),(x+p*.115,y+q*.068),(x,y+q*.228)],.019781,0,'rust')

def build():
    """Construct clocks in catalogue order. All rotations are baked locally."""
    global C
    rng.seed(SEED)
    M.clear()
    C=bpy.data.collections.new('CLOCKS')
    bpy.context.scene.collection.children.link(C)
    materials()
    ageing()
    cabinet()
    hardware()
    wall_traces()
    state=rng.getstate()
    afterimages()
    old_circuits()
    rng.setstate(state)
    for i,row in enumerate(WALL_FRAMES): framed_slip(i,*row)
    for j,(x,d,n) in enumerate(STACKS): stack(x,d,n,j)
    for i,row in enumerate(REGULATORS): regulator(i,row)
    for i,row in enumerate(WAGS,3): wag(i,row)
    for i,row in enumerate(ROUNDS,5): round_clock(i,row)
    for i,row in enumerate(CUCKOOS,13): cuckoo(i,row)
    for i,row in enumerate(SHELF,15): shelf_clock(i,row)
    spares()
    match_brass()
