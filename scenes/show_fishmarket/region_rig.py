"""Overhead practicals and auction numbers for The First Weighing.

Positions are metres, Z up. The pendant mesh has its origin at the filament.
Each moving part is a separate mesh. Only the hook empty carries the swing
animation, so a bulb, shade, cable and practical stay registered at subframes.
Bulb 08 is nearest in S1. Bulb 00 travels over EYE in the other two shots.

For a new fitting, look at pendant(), fluorescent() or lot() near the bottom.
For the timing of light and shadow, see swing(), dip() and glow_starter().
All motion is evaluated when the scene is built and stored as ordinary keys.
"""
from math import sin, cos, tau, pi, exp
from random import Random

import bpy
from mathutils import Vector as V, Euler

import base
import craft


SEED = 761107

# Source indices refer to base.BULBS and base.TUBES. Values are Blender watts.
# The emitting glass on a real light is invisible to diffuse and shadow rays.
POINT_W = {0:91., 1:75., 2:72., 5:68., 8:81.}
AREA_W = {0:56., 1:54., 2:58.}
POINT_RADIUS = .047
AREA_SIZE = (1.17, .075)
TUNGSTEN = [(1,.535,.236),(1,.601,.31),(1,.496,.203),(1,.53,.23),
            (1,.613,.295),(1,.556,.241),(1,.50,.22),(1,.59,.28),(1,.58,.281),(1,.495,.193)]
PHOSPHOR = [(.82,1,.885),(.765,1,.903),(.85,1,.809),(.83,1,.941)]

# Pendants. Period in frames at 24 fps, approximate displacement either side
# of rest in metres. SHADES gives radii. CAGES gives the number of steel ribs.
SWING_PERIOD = (47,42,49,39,46,45,41,40,44,37)
SWING_METRES = (.103,.078,.065,.06,.05,.067,.061,.063,.096,.058)
GLOBE_RADIUS = (.043,.036,.038,.041,.035,.042,.039,.034,.044,.037)
SHADES = {0:.193, 2:.157, 3:.182, 5:.164, 7:.18, 8:.18}
CAGES = {1:8,4:7,6:6,8:9}
REPLACEMENT = 1
OLD_WRAPS = (0,1,2,5,8)
CROOKED = (0,1,2,3,5,7,8)
RAGGED_CORDS = (0,8)

# Tube counts per case. The dips and starter strikes pair with TUBE_DIPS.
DIP_LOW = (.073,.21,.042)
STRIKE = (5.1,1.7,4.6)
TUBE_N = (2,1,2,2)
DEAD_TUBE = (2,1)
MISSING = {(1,-1,1),(2,1,0),(3,-1,0)}  # fixture, side, screw

# Hanging signs, in LOT_SIGNS order. Each sign has two chains.
NUMBERS = ('17','21','25')
CHAIN_N = (24,26,25)
LOT_YAW = (.179,.114,-.065)
LOT_HALF = (.349,.321,.358)
OLD_PATCH = 0
NICKS = (49,22,29)

# Junction numbers 00–09 supply pendants, 10–13 supply tubes and 14–18
# are later additions. Each extra tap is (rail, truss bay, fraction along).
SADDLES_PER_BAY = (11,7,7,7,7,7)
EXTRA_TAPS = ((0,0,.37),(1,1,.39),(2,1,.39),(1,4,.62),(2,4,.62))
ISOLATORS = (0,1,2,3,5,6,8,9,10,11,12,15,18)
PULLS = {1:.606,8:.632,11:.54}
LABELS = (0,1,2,4,5,8,9,10,11,12,15)
REPAIRS = (0,5,8,11)
VINTAGE = (0,8,10,15,17)
LOOSE_COILS = (0,3,6,8)
COIL_T = .615
COIL_TURNS = 4
SPLICE_BAYS = ((0,.77),(1,.71),(2,.48),(3,.63),(4,.37),(5,.41))
DEW = (1,2)
ZTOP = base.TIE_Z
HOOK = ZTOP-.101
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
O = (0,0,0)


# ---------------------------------------------------------------- Mesh tools


def obj(name,data=None,p=O,parent=None):
    ob=bpy.data.objects.new('RIG_'+name,data)
    collection.objects.link(ob)
    ob.parent=parent
    ob.location=p
    if not data: ob.empty_display_size=.04
    return ob


class Parts:
    """Make many small pieces with independent finishes as one mesh."""

    def __init__(self):
        self.v=[]; self.f=[]; self.mat=[]; self.smooth=[]; self.slots={}

    def face(self,m,f,s=False):
        self.f.append(f)
        self.mat.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(s)

    def finish(self,name,p=O,parent=None,lit=False):
        me=bpy.data.meshes.new('RIG_'+name)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.mat)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=obj(name,me,p,parent)
        if lit:
            ob.visible_shadow=False
            ob.visible_diffuse=False
        return ob

    def loft(self,m,rings,caps=True,smooth=True):
        """Join consistently wound rings, each with the same vertex count."""
        n=len(rings[0])
        a=len(self.v)
        for j,ring in enumerate(rings):
            self.v.extend(ring)
            if not j:
                if caps:self.face(m,tuple(reversed(range(a,a+n))))
                continue
            for i in range(n):
                k=(i+1)%n
                self.face(m,(a+i,a+k,a+n+k,a+n+i),smooth)
            a+=n
        if caps:self.face(m,tuple(range(a,a+n)))

    def box(self,m,p,d,rot=None):
        x,y,z=[v/2 for v in d]
        r=Euler(rot).to_matrix() if rot else None
        self.loft(m,[[V(p)+(r@V((u,v,h)) if r else V((u,v,h))) for u,v in
                     ((-x,-y),(x,-y),(x,y),(-x,y))] for h in (-z,z)],True,False)

    def spin(self,m,p,profile,n=16,axis=Z,caps=True):
        """Turn (radius, axial distance) pairs about a unit vector."""
        a=(Y if abs(axis.x)>.95 else X)
        a=(a-axis*a.dot(axis)).normalized()
        b=axis.cross(a)
        dirs=[a*cos(tau*i/n)+b*sin(tau*i/n) for i in range(n)]
        self.loft(m,[[V(p)+axis*h+u*r for u in dirs] for r,h in profile],caps)

    def wire(self,m,path,r=.004,n=6,caps=True):
        path=list(map(V,path))
        a=None; rings=[]
        for j,p in enumerate(path):
            t=(path[min(len(path)-1,j+1)]-path[max(0,j-1)]).normalized()
            if a is None:a=Y if abs(t.y)<.9 else X
            b=t.cross(a).normalized()
            a=b.cross(t)
            rings.append([p+(a*cos(tau*i/n)+b*sin(tau*i/n))*r for i in range(n)])
        self.loft(m,rings,caps)


    def ring(self,m,p,r,rod,n=24,k=6,axis=Z):
        path=[]
        x=Y if abs(axis.x)>.95 else X
        x=(x-axis*x.dot(axis)).normalized()
        y=axis.cross(x)
        for j in range(n):
            u=x*cos(tau*j/n)+y*sin(tau*j/n)
            path.append([V(p)+u*(r+rod*cos(tau*i/k))-axis*rod*sin(tau*i/k) for i in range(k)])
        self.loft(m,path+[path[0]],False)


    def case(self,m,p,d,w=.002,rot=None):
        """Rolled/chamfered edges on a sheet-metal box."""
        x,y,z=[v/2 for v in d]
        w=min(.95*min(x,y,z),w)
        r=Euler(rot).to_matrix() if rot else None
        rings=[]
        for h,bevel in ((-z,w),(-z+w,0),(z-w,0),(z,w)):
            u=x-bevel; v=y-bevel; k=w-bevel*.58
            ring=[(u,-v+k),(u,v-k),(u-k,v),(-u+k,v),(-u,v-k),(-u,-v+k),(-u+k,-v),(u-k,-v)]
            rings.append([V(p)+(r@V((a,b,h)) if r else V((a,b,h))) for a,b in ring])
        self.loft(m,rings,True,False)


def pol(r,t,z=0):
    return V((r*cos(t),r*sin(t),z))


def screw(a,p,r=.006,axis=-Z,slot=False,m='Zinc'):
    a.spin(m,p,[(r,-.001),(r,r*.5),(r*.79,r*.79)],8 if slot else 6,axis)
    if slot:
        c=V(p)+axis*(r*.79)
        d=X if abs(axis.x)<.5 else Y
        a.wire('Tar',[c-r*.87*d,c+r*.87*d],r*.14,4)


def rounded(path,steps=4):
    """Clamped cubic B-spline. Feed a few bend centres and both sockets."""
    points=list(map(V,path))
    P=[points[0]]*2+points+[points[-1]]*2
    out=[]
    for a,b,c,d in zip(P,P[1:],P[2:],P[3:]):
        for k in range(steps):
            t=k/steps
            out.append((a*((1-t)**3)+b*(3*t**3-6*t*t+4)+
                        c*(-3*t**3+3*t*t+3*t+1)+d*t**3)/6)
    return out+[points[-1]]


# ------------------------------------------------------------------ Materials


def paint(name,c,rough=.4,metal=0,emit=0,worn=None,scale=19):
    m=bpy.data.materials.new('RIG_'+name)
    m.use_nodes=True
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if emit:
        m.cycles.emission_sampling='NONE'
        p.inputs['Emission Color'].default_value=(*c,1)
        p.inputs['Emission Strength'].default_value=emit
    else:
        if worn: flaking(m,worn,scale)
        craft.vary(m,value=.27,rough=.19,scale=scale)
    M[name]=m
    return name


def flaking(m,col,scale):
    """Coarse salt scabs, a broken paint boundary over pitted metal."""
    nt=m.node_tree
    p=craft.principled(m)
    n=craft._noise(nt,scale,5,rough=.69)
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.571 if m.name=="RIG_Oxide" else .609
    ramp.color_ramp.elements[1].position=.626 if m.name=="RIG_Oxide" else .664
    nt.links.new(n.outputs['Fac'],ramp.inputs[0])
    basec=p.inputs['Base Color']
    nt.links.new(craft._mix_color(nt,ramp.outputs[0],basec.default_value[:],col),basec)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0014
    bump.inputs['Strength'].default_value=.44
    nt.links.new(n.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])


def palette():
    paint('Ochre flex',(.44,.216,.067),.53,.07,worn=(.066,.046,.018),scale=47)
    paint('Faded flex',(.357,.298,.187),.53,.09,worn=(.099,.073,.042),scale=62)
    paint('Bak fuse',(.329,.049,.036),.28,.08,worn=(.088,.033,.024),scale=51)
    paint('Iron',(.071,.082,.087),.49,.6,worn=(.195,.066,.025))
    paint("Burnished wire",(.023,.021,.019),.54,.915,worn=(.052,.025,.015),scale=68)
    paint("Nicked wire",(.037,.029,.026),.57,.82,worn=(.075,.044,.026),scale=75)
    paint("Rolled lip",(.109,.058,.025),.34,.77,worn=(.029,.027,.023),scale=46)
    paint('Braid',(.04,.032,.027),.69)
    paint("Flax",(.164,.123,.085),.65,worn=(.054,.042,.035),scale=154)
    paint("Cloth",(.083,.063,.052),.68,worn=(.032,.031,.03),scale=101)
    paint("Mica",(.431,.319,.163),.31,.42,worn=(.155,.09,.056),scale=43)
    paint("Lead",(.045,.062,.064),.35,.06,worn=(.195,.156,.09),scale=47)
    paint("Nickel",(.358,.284,.144),.35,.73,worn=(.187,.132,.079),scale=36)
    paint("Old rubber",(.052,.045,.033),.43,.07,worn=(.131,.13,.103),scale=45)
    paint("Twine",(.452,.325,.194),.66,worn=(.22,.152,.11),scale=55)
    paint("Label",(.385,.355,.289),.6,worn=(.176,.131,.079),scale=35)
    paint('Tar',(.022,.021,.019),.32)
    paint('Glaze',(.63,.565,.431),.25,worn=(.22,.159,.081),scale=53)
    paint('Lining',(.227,.176,.124),.45,.35,worn=(.066,.029,.018),scale=31)
    paint('Bottle',(.027,.122,.076),.29,.18,worn=(.35,.142,.049))
    paint('Oxide',(.37,.055,.021),.26,.16,worn=(.63,.298,.164),scale=18)
    paint('Indigo',(.038,.079,.155),.37,.37,worn=(.153,.062,.036))
    paint('Case',(.34,.385,.33),.42,.48,worn=(.14,.066,.024))
    paint("Bakelite",(.159,.089,.045),.28,.16,worn=(.028,.023,.02),scale=35)
    paint("Trough",(.571,.577,.469),.36,.24,worn=(.27,.156,.085),scale=28)
    paint("Spent",(.276,.325,.296),.29,.19,worn=(.094,.082,.065))
    paint("Oil",(.119,.086,.047),.23,.24,worn=(.041,.028,.024),scale=65)
    paint('Sign',(.25,.037,.02),.53)
    paint("Ivory",(.697,.585,.364),.42,.065,worn=(.26,.182,.106),scale=26)
    paint("Oat",(.532,.411,.226),.52,.09,worn=(.177,.123,.093),scale=17)
    paint("Ink",(.019,.031,.044),.49,.11,worn=(.431,.368,.207),scale=38)
    paint("Drip",(.313,.155,.072),.64,worn=(.459,.316,.14),scale=77)
    paint('Brass',(.37,.185,.048),.35,.7,worn=(.036,.084,.051))
    paint('Zinc',(.32,.345,.345),.33,.78,worn=(.12,.072,.042),scale=42)
    paint('Copper',(.349,.113,.035),.45,.56)
    paint('Rust',(.143,.044,.019),.65,.15,worn=(.045,.038,.028),scale=64)
    paint('Tape',(.315,.146,.052),.52)
    paint('Stamp',(.695,.522,.235),.59)
    paint('Condensation',(.127,.135,.143),.094,.16)
    water=craft.principled(M['Condensation'])
    water.inputs['IOR'].default_value=1.333
    water.inputs['Transmission Weight'].default_value=.68
    paint('EMIT_Coil',(1,.56,.174),.28,0,185)


def glass(name,c,power,thickness,radius):
    """A thin envelope. Mix through to the filament and thicken towards the rim."""
    m=paint(name,c,.17,.06,power)
    nt=M[m].node_tree
    p=craft.principled(M[m])
    p.inputs['Base Color'].default_value=(.06,.034,.009,1)
    p.inputs["Specular IOR Level"].default_value=.26
    view=nt.nodes.new('ShaderNodeLayerWeight')
    view.inputs['Blend'].default_value=.65
    opacity=craft._math(nt,'ADD',thickness,craft._math(nt,'MULTIPLY',view.outputs['Fresnel'],.47),True)
    geom=nt.nodes.new('ShaderNodeNewGeometry')
    front=craft._math(nt,'SUBTRACT',1.0,geom.outputs['Backfacing'])
    nt.links.new(craft._math(nt,'MULTIPLY',opacity,front),p.inputs['Alpha'])

    # Faint, dusty scatter inside the envelope. Distance of the viewing ray
    # from the filament in the bulb's own coordinates (origin at the filament).
    vec=nt.nodes.new('ShaderNodeVectorTransform')
    vec.vector_type='VECTOR'
    vec.convert_from='WORLD'
    vec.convert_to='OBJECT'
    nt.links.new(geom.outputs['Incoming'],vec.inputs[0])
    tc=nt.nodes.new('ShaderNodeTexCoord')
    cr=nt.nodes.new('ShaderNodeVectorMath')
    cr.operation='CROSS_PRODUCT'
    nt.links.new(vec.outputs[0],cr.inputs[0])
    nt.links.new(tc.outputs['Object'],cr.inputs[1])
    d=nt.nodes.new('ShaderNodeVectorMath')
    d.operation='LENGTH'
    nt.links.new(cr.outputs[0],d.inputs[0])
    v=craft._math(nt,'DIVIDE',d.outputs['Value'],radius)
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    curve=ramp.color_ramp
    curve.interpolation='EASE'
    curve.elements[0].color=(*c,1)
    curve.elements[1].color=(.19,.079,.031,1)
    curve.elements.new(.46).color=(.651,.287,.103,1)
    curve.elements.new(.86).color=(.108,.04,.016,1)
    if name=='EMIT_Bulb_%02d'%REPLACEMENT:
        # An opal daylight lamp with an almost uniform blue-white coating.
        for e in curve.elements:
            f=1-.78*(e.position**4)
            e.color=(.532*f,.612*f,.60*f,1.)
    nt.links.new(v,ramp.inputs[0])
    nt.links.new(ramp.outputs[0],p.inputs['Emission Color'])
    return m


# --------------------------------------------- Practical lights and pendulums


def dip(owner,path,nominal):
    for f,minval in zip(base.TUBE_DIPS,DIP_LOW):
        for df,k in [(-2,1),(-1,.81),(0,minval),(1,.71),(2,1)]:
            setattr(owner,path,k*nominal)
            owner.keyframe_insert(data_path=path,frame=f+df)
    owner.id_data.animation_data.action.name='RIG_Starter_'+path
    for fc in owner.id_data.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation='LINEAR'


def lamp(name,p,color,w,parent=None,area=False,falter=False):
    data=bpy.data.lights.new('RIG_LAMP_'+name,'AREA' if area else 'POINT')
    data.energy=w
    data.color=color
    if area:
        data.shape='RECTANGLE'
        data.size, data.size_y = AREA_SIZE
    else: data.shadow_soft_size=POINT_RADIUS
    if falter: dip(data,'energy',w)
    return obj('LAMP_'+name,data,p,parent)


def gust(f,delay=0):
    return sum(exp(-((f-t-delay)/9)**2) for t in base.GUSTS)


def swing(ob,i,length):
    # Gravity dominates, with a small transverse orbit and a delayed response
    # to each gust. The wind comes off the basin at -X and slightly +Y.
    period=SWING_PERIOD[i]
    amp=SWING_METRES[i]
    for f in range(-3,126,2):
        t=(f-48)*tau/period+i*1.4 if i!=8 else (f-50)*tau/period
        wave=cos(t+.11*sin(.07*f+i))
        b=gust(f,5+.5*(i%4))
        push=amp/length*((.86+.075*sin(f*.08+i))*wave+.28*b)
        ob.rotation_euler=(.28*push+.036*sin(.94*t+.47*i),push,.045*sin(t*.72+i))
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name='RIG_Swing_%02d'%i


# --------------------------------- Carrier rails, switches and flexible leads

# The original conduit is saddle-clamped to the carrier. The two more recent
# runs in braided rubber hang in scallops from ceramic spools at the trusses.
def saddle(a,p):
    x,y,z=p
    path=[(-.016,-.014),(-.015,-.022),(-.008,-.03),
          (0,-.032),(.011,-.029),(.016,-.019),(.016,-.014)]
    a.wire('Zinc',[(x+u,y,z+h) for u,h in path],.0039,5)
    a.box('Iron',(x,y,z-.012),(.046,.029,.006))
    for side in (-1,1):
        c=(x+.018*side,y,z-.015)
        if y>3 or x<-3:
            a.spin('Zinc',c,[(.005,-.001),(.005,.0038)],5,-Z)
        else:
            screw(a,c,.005,-Z)


def dew(a,c,r):
    """A bead on the cold low point of a wire. It rides with the wire."""
    a.spin('Condensation',c,[(r*q,r*h) for q,h in
           ((.26,-1.49),(.81,-1.11),(1.,-.5),(.92,.23),(.65,.91),(.45,1.44))],8)


def coupling(a,x,y,idx):
    """Rail splice, rolled packing strip and compression coupling on conduit."""
    m=['Rust','Zinc','Iron','Case'][idx%4]
    p=V((x,y,ZTOP-.031))
    a.case(m,p,(.069,.214,.056),.003)
    c=p-Z*.033
    a.spin('Bakelite',c,[(.009,-.077),(.012,-.066),(.012,.066),(.009,.073)],10,Y)
    for s in (-1,1):
        a.spin('Nickel',c+Y*.054*s,[(.014,-.008),(.014,.008)],6,Y)
        for k in (-1,1):
            screw(a,p+Y*s*.083+X*k*.034,.007,X*k)
    if idx in (0,2):
        a.case('Mica',(x,y,ZTOP-.033),(.074,.048,.06),.002)
        a.wire('Copper',rounded([(x+.032,y-.123,ZTOP-.034),(x+.061,y-.089,ZTOP-.046),
                (x+.056,y-.019,ZTOP-.074),(x+.044,y+.101,ZTOP-.047),
                (x+.026,y+.134,ZTOP-.034)],3),.0038,6)
        a.wire('Zinc',[(x+.021,y-.128,ZTOP-.033),(x+.041,y-.128,ZTOP-.033)],.008,7)
        a.wire('Zinc',[(x+.021,y+.134,ZTOP-.033),(x+.04,y+.134,ZTOP-.033)],.008,7)


def carrier(a,x,R,stations):
    y0,y1=base.POST_Y[0]-.053,base.POST_Y[-1]+.055
    yc=(y0+y1)*.5
    a.case('Iron',(x,yc,ZTOP-.028),(.046,y1-y0,.054),.0025)
    a.case('Iron',(x,yc,ZTOP-.051),(.062,y1-y0,.01),.0016)
    a.case('Case',(x,yc,ZTOP-.005),(.059,y1-y0,.009),.001)
    # Threaded couplings terminate the conduit at each mounting block.
    lo=y0
    for y in [p[1] for p in base.TUBES if p[0]==x]+[y1+.049]:
        a.wire('Tar',[(x,lo,ZTOP-.062),(x,y-.049,ZTOP-.062)],.0082,9)
        lo=y+.049
    busy=list(stations)+[y for xx,y,_ in base.TUBES+base.BULBS if abs(x-xx)<.01]
    for idx,frac in SPLICE_BAYS:
        y0,y1=base.POST_Y[idx:idx+2]
        for off in (0,.117,-.128,.24,-.22):
            y=y0+(y1-y0)*(frac+off)
            if min(abs(y-t) for t in busy+list(base.POST_Y))>.34:
                coupling(a,x,y,idx)
                busy.append(y)
                break
    for j,(y0,y1) in enumerate(zip(base.POST_Y,base.POST_Y[1:])):
        n=SADDLES_PER_BAY[j]
        for k in range(n):
            f=(k+R.uniform(.41,.59))/n
            y=y0+(y1-y0)*f
            # Leave the cables and clamps outside the switch housings.
            for loc in busy:
                if abs(y-loc)<.12: y=loc+.14 if y>loc else loc-.14
            for xx,yy,zz in base.BULBS+base.TUBES:
                if abs(xx-x)<.01 and abs(y-yy)<.09:y=yy+.137 if y>yy else yy-.137
            saddle(a,(x,y,ZTOP-.042))


def spool(a,x,y,side,m):
    axis=X*side
    c=V((x,y,ZTOP-.036))
    a.spin('Iron',c,[(.012,.025),(.012,.096)],8,axis)
    prof=[(.016,.035),(.021,.038),(.021,.045),(.014,.049),(.014,.068),
          (.023,.071),(.023,.078),(.018,.082),(.015,.084)]
    a.spin(m,c,prof,12,axis)
    screw(a,c+axis*.095,.009,axis)
    # Splayed cleat under the truss.
    a.case('Iron',c+axis*.047+Z*.029,(.065,.096,.016),.002)
    screw(a,c+axis*.066+Z*.02-Y*.031,.007,-Z)
    screw(a,c+axis*.066+Z*.02+Y*.031,.007,-Z)


def splice(a,p,side,j):
    x,y,z=p
    c=V((x+side*.052,y-.088,z))
    a.spin('Tar',c,[(.015,-.007),(.015,.014),(.012,.02),(.012,.041),(.009,.048)],9,-Y)
    a.spin('Copper' if j%4 else 'Brass',c,[(.014,.019),(.014,.027)],8,-Y)
    a.spin('Braid',c,[(.009,.044),(.009,.102)],8,-Y)
    if j in REPAIRS:
        for k in range(5):
            a.spin('Tape' if k!=3 else 'Tar',c,[(.011,.044+.009*k),(.0115,.0529+.009*k)],9,-Y)
        a.wire('Tape',[c-Y*.051-X*.006,c-Y*.067-X*.018-Z*.015,c-Y*.066-X*.027-Z*.022],.0036,4)
    else:
        a.spin('Tar',c,[(.012,.049),(.012,.084),(.009,.092)],9,-Y)
    return c-Y*.10


def pull_switch(a,c,i):
    """Older isolators have their laminated pull below the drip-proof skirt."""
    a.spin('Oil',c,[(.046,-.001),(.043,.002)],19,-Z)
    a.spin('Bakelite' if i!=1 else 'Glaze',c,[(.042,.002),(.042,.008),
          (.038,.011),(.036,.032),(.028,.041),(.016,.045)],20,-Z)
    a.ring('Nickel',c-Z*.012,.038,.0023,22)
    for k in range(12):
        t=tau*k/12
        a.wire('Bakelite' if i!=1 else 'Glaze',[c+pol(.037,t,-.013),c+pol(.035,t,-.03)],.0027,5)
    a.spin('Glaze',c,[(.013,.044),(.013,.052),(.008,.058)],14,-Z)
    x,y,z=c-Z*.057
    b=Parts()
    h=PULLS[i]
    curve=[(.003*sin(k*.47)*sin(pi*k/22),.004*sin(k*.28)*sin(pi*k/22),-k*h/22)
           for k in range(23)]
    b.wire('Twine' if i==1 else 'Braid',curve,.00256,6)
    end=V((0,0,-h))
    m={8:'Bakelite',1:'Glaze',11:'Old rubber'}[i]
    b.spin('Nickel',end,[(.007,-.004),(.008,.007),(.005,.014)],12)
    b.spin(m,end,[(.006,-.066),(.013,-.061),(.016,-.055),
           (.017,-.044),(.011,-.031),(.007,-.01),(.009,-.002),(.007,.004)],18)
    b.ring('Nickel',end-Z*.052,.016,.0013,18)
    b.ring('Ivory',end-Z*.044,.0168,.0013,18)
    b.ring('Tar',end-Z*.009,.008,.0016,16)
    b.wire('Twine',[(0,0,-h-.064),(.005,.003,-h-.07),(-.004,.002,-h-.071),
            (-.002,-.005,-h-.068),(.003,-.003,-h-.075),(.008,-.004,-h-.086)],.0022,5)
    if i==8: grip(b,curve,end)
    drop=b.finish('Switch_pull_%02d'%i,(x,y,z))
    for f in range(-2,125,3):
        t=tau*f/(36+7*h)+i*.48
        g=gust(f,6)
        drop.rotation_euler=(.028*cos(t)+g*.018,.108*sin(t)+.061*g,.11*sin(.67*t))
        drop.keyframe_insert('rotation_euler',frame=f)
    drop.animation_data.action.name='RIG_Pull_%02d'%i


def switch(a,c,i):
    if i in PULLS:
        pull_switch(a,c,i)
        return
    a.spin('Oil',c,[(.04,-.001),(.04,.001)],14,-Z)
    a.spin('Bakelite',c,[(.033,.001),(.033,.009),(.029,.014),
           (.027,.022),(.019,.024)],16,-Z)
    a.spin('Brass',c,[(.013,.023),(.013,.033)],10,-Z)
    tip=c-Z*.054+Y*(.023 if i!=4 else -.023)
    a.wire('Zinc',[c-Z*.029,tip],.0061,8)
    a.spin('Oxide' if i in (0,11,15) else 'Tar',tip,[(.008,-.006),(.009,.002),(.007,.014)],10,-Z)
    for k in (-1,1):a.box('Glaze',c+Y*k*.029-Z*.011,(.004,.006,.002))


def junction(a,j,x,y):
    p=V((x,y,ZTOP-.089))
    m=['Case','Iron','Indigo','Iron','Bottle','Case'][j%6]
    a.case(m,p,(.144,.175,.074),.009)
    a.case('Tar',p-Z*.035,(.146,.178,.006),.002)
    a.case(m,p-Z*.041,(.149,.18,.012),.004)
    for u in (-1,1):
        for v in (-1,1):
            q=p+V((u*.058,v*.074,-.047))
            if j in VINTAGE:
                a.spin('Oil',q,[(.012,-.001),(.012,.0016)],10,-Z)
            screw(a,q-Z*.001,.0072,-Z,j in (0,8,11),'Brass' if j%4 else 'Zinc')
        c=p+Y*.085+X*(u*.052)
        a.spin('Tar',c,[(.015,-.005),(.015,.013),(.012,.023)],9,Y)
        if u<0:a.spin('Bakelite',p-Y*.084-X*.052,[(.016,-.006),(.016,.015)],10,-Y)
    if j in ISOLATORS: switch(a,p-Z*.047,j)
    else:
        a.spin('Tar',p,[(.022,.046),(.022,.052)],10,-Z)
        screw(a,p-Z*.052,.013,-Z,True)
    return splice(a,p,1,j)


def scallop(a,m,A,B,r,sag,drift,steps=17):
    A,B=V(A),V(B)
    along=(B-A).normalized()
    across=along.cross(Z)
    path=[]
    for k in range(steps+1):
        t=k/steps
        b=4*t*(1-t)
        path.append(A.lerp(B,t)+across*(drift*(1+.37*sin(t*tau))*b)-Z*(sag*b))
    a.wire(m,path,r,6)


def wind_span(m,A,B,r,sag,drift,rail,j,side):
    """Rotate the plane of the sag about the two insulators. No stretching
    and no endpoint drift, even when sampling between frames for motion blur."""
    a=Parts()
    length=(B-A).length
    u=(B-A).normalized()
    lateral=u.cross(Z).normalized()
    n=62 if length>5 else 36
    path=[]
    for k in range(n+1):
        t=k/n
        fall=4*t*(1-t)
        path.append((B-A)*t+fall*(lateral*drift*(1+.37*sin(t*tau))-Z*sag))
    a.wire(m,path,r,7)
    if rail in DEW and j<2:
        mid=min(range(n+1),key=lambda k:path[k].z)
        R=Random(SEED+13*rail+side*5+j)
        for k in range(4):
            t=R.uniform(.11,.91)
            cp=path[mid-1].lerp(path[mid],t) if k%2 else path[mid].lerp(path[mid+1],t)
            rad=R.uniform(.0016,.0037)
            dew(a,cp-Z*(r+rad*.63),rad)
    if length>5:
        # A roughly served splice secured by two metal straps and tape.
        t= .766 if side==1 else .524
        k=int(n*t)
        along=(path[k+1]-path[k-1]).normalized()
        a.spin('Old rubber',path[k],[(r*1.1,-.082),(r*1.42,-.074),
                (r*1.64,-.046),(r*1.69,.046),(r*1.44,.077),(r,.08)],11,along)
        for h in (-.058,-.038,.055):
            a.spin('Tape' if h==-.038 else 'Zinc',path[k],[(r*1.72,h-.006),(r*1.79,h+.006)],10,along)
        if side>0:
            a.wire('Twine',rounded([path[k]-along*.06,path[k]-along*.048-Z*.026,
            path[k]-along*.072-Z*.034-X*.016,path[k]-along*.081-Z*.025-X*.024]),.0018,5)
    ob=a.finish('Flying_span_%d_%d_%d'%(rail,j,side),A)
    ob.rotation_mode='AXIS_ANGLE'
    amp=.084+.029*(side>0)
    for f in range(-2,125,3):
        t=f*tau/(44.+length*1.91+side*2)+rail*1.13+j*2.2+side*.25
        phi=amp*(.64*sin(t)+.18*cos(1.46*t)+.89*gust(f,4-1.6*side))
        ob.rotation_axis_angle=(phi,*u)
        ob.keyframe_insert('rotation_axis_angle',index=0,frame=f)
    ob.animation_data.action.name='RIG_Cable_'+ob.name[4:]


def feeders(a,rail,R,x,stations):
    for side in (-1,1):
        for j,y in enumerate(base.POST_Y):
            spool(a,x,y,side,'Glaze' if j%5 else 'Bakelite')
        for j,(l,h) in enumerate(zip(base.POST_Y,base.POST_Y[1:])):
            point=V((x+.058*side,l,ZTOP-.05))
            taps=[(y,tag) for y,tag in stations if l<y<h]+[(h,None)]
            for y,tag in taps:
                # An incoming splice boot on the outer conductor.
                target=V((x+.058*side,y,ZTOP-.05))
                if tag!=None:
                    target=V((x+.052*side,y-(.188 if side==1 else .092),ZTOP-.089))
                m='Braid' if side>0 else 'Tar'
                r=.0069 if side>0 else .0052
                # Tie up both lines as they pass over a ballast.
                for xx,yy,zz in base.TUBES:
                    if abs(x-xx)<.01 and point.y<yy<target.y:
                        p=V((x+.071*side,yy,ZTOP-.065))
                        start=p-Y*.128
                        end=p+Y*.128
                        scallop(a,m,point,start,r,.005,side*.012,7)
                        scallop(a,m,start,end,r,.003,side*.003,9)
                        for k in (-1,1):
                            v=p+Y*k*.126
                            a.wire('Iron',[v-X*side*.046+Z*.022,v+Z*.017,
                                 v+X*side*.012+Z*.005,v+X*side*.011-Z*.006,
                                 v-Z*.01,v-X*side*.01],.003,6)
                        point=end
                reach=target.y-point.y
                sag=(.064 if side>0 else .033)*R.uniform(.81,1.17)*max(.25,reach)
                if tag in (10,11,12,13) or any(abs(p[0]-x)<.01 and
                           point.y-.16<p[1]<target.y+.16 for p in base.TUBES):
                    sag=min(.043,sag)
                drift=R.uniform(.01,.055)*side
                if reach>1.7 and sag>.066 and j<4:
                    wind_span(m,point,target,r,sag,drift,rail,j,side)
                else:
                    scallop(a,m,point,target,r,sag,drift,12 if reach<1.2 else 22)
                point=V((x+.052*side,y+.10,ZTOP-.089))


def service_loop(a,j,x,y,fixture,R):
    # Flexible connection to the hook, with slack to remove the cover.
    p=V((x,y,ZTOP-.095))
    end=V((fixture[0],fixture[1],ZTOP-.069))
    if j==8: end.x=x
    if j>=14: end=p+Y*.302+Z*.033
    side=-1 if j%3==1 else 1
    sag=R.uniform(.117,.21)
    if 10<=j<=13:
        sag=.102
        end-=Y*.054
    elbow=p+X*side*.068
    a.spin('Tar',elbow,[(.014,-.005),(.014,.02),(.012,.031)],8,X*side)
    path=[]
    for k in range(19):
        t=k/18
        blend=.5-.5*cos(pi*t)
        delta=X*(side*.105*sin(t*pi))-Z*(sag*sin(pi*t)**2)
        if 10<=j<=13:
            delta=V((side*.114*sin(t*pi)*(1-t),-.055*sin(pi*t)**2,-sag*sin(pi*t)**3))
        path.append((elbow+X*side*.024).lerp(end,blend)+delta)
    if not 10<=j<=13:
        start=elbow+X*side*.024
        path=rounded([start,start+X*side*.048,p+V((.173*side,.035,-.05)),
               p+V((.152*side,.081,-sag)),p+V((.092*side,.144,-sag*1.18)),
               end+V((.023*side,-.065,-.131)),end+V((.014*side,-.053,-.045)),
               end+V((.009*side,-.027,-.01)),end],3)
    a.wire('Braid',path,.0067,7)
    if 10<=j<=13:
        a.spin('Bakelite',end,[(.012,-.01),(.012,.002)],10,-Y)
    if j in LOOSE_COILS:
        q=p-X*side*.065
        a.spin('Tar',q,[(.016,-.002),(.016,.024)],9,-X*side)
        a.wire('Tar',[q+V((-side*(.03+.068*sin(pi*k/24)),
          .064*sin(tau*k/24),-.11*(1-cos(tau*k/24)))) for k in range(25)],.0059,6)
        a.wire('Zinc',[q-X*side*.015,q-X*side*.039],.008)
    if j in LABELS: inspection_tag(j,p)


def service_date(a,h):
    """Blue pencil on a faded ruled ticket, September 1975."""
    pen=[
        [(2,1),(4,4),(4,8),(2,9),(0,8),(0,6),(1,5),(4,6)],
        [(5,1),(8,9)],
        [(9,9),(13,9),(10,1)],
        [(18,9),(15,9),(14,5),(17,5),(18,4),(18,2),(17,1),(14,1)]]
    a.box('Sign',(0,-.00125,-.017),(.037,.00067,.005))
    for z in (-.024,-.041,-.056):
        a.box('Drip',(0,-.0012,z),(.038,.00061,.0013))
    for path in pen:
        a.wire('Ink',[(.00173*(x-9),-.00178,-.040+.0016*z+x*.00011)
                      for x,z in path],.00108,5)
    for k in range(3):
        a.box('Drip',(-.006+k*.011,-.0012,-.05),(.0014,.0006,.012))
    a.wire('Indigo',[(-.015,-.0018,-h+.015),(-.005,-.0018,-h+.005),
           (.017,-.0018,-h+.035)],.00154,5)


def spur_details(a,u,x,y):
    # The lamp was moved outboard. The extension arm bears the ghost of a
    # clamp and two holes from a narrower saddle, now plugged by iron scale.
    for k in (0,1):
        p=V((x-.13+.051*k,y-.033,ZTOP-.032))
        a.spin('Rust',p,[(.011,-.001),(.011,.0012)],14,-Y)
        a.spin('Tar',p,[(.006,.001),(.006,.0017)],12,-Y)
        a.ring('Zinc',p-Y*.001,.006,.00091,12,5,Y)
    a.case('Rust',(x-.105,y,ZTOP-.031),(.025,.068,.058),.003)
    a.case('Iron',(x-.105,y,ZTOP-.031),(.016,.0687,.059),.0028)
    R=Random(SEED+32)
    for k in range(21):
        xc=R.uniform(u+.051,x+.011)
        zc=ZTOP-.053+R.uniform(-.002,.007)
        w=R.uniform(.003,.019)
        pts=[(xc+w*cos(tau*j/7)*R.uniform(.61,1.25),zc+R.uniform(.002,.005)*sin(tau*j/7))
             for j in range(7)]
        mark(a,'Rust' if k%3 else 'Nickel',pts,y-.03376-.00001*k,.0007)
    # The insulated bonding tails terminate at a saddle.
    c=V((x-.056,y-.025,ZTOP-.045))
    a.wire('Copper',rounded([c,c+V((.005,-.027,-.009)),c+V((.017,-.021,-.03)),
                         c+V((.043,-.023,-.026)),c+V((.053,-.012,-.011))]),.0028,6)
    a.spin('Nickel',c+X*.052,[(.009,.004),(.009,.015)],10,-Y)
    axis=V((x-u-.041,.42,0)).normalized()
    c=V((u,y-.42,ZTOP-.041))+.396*axis
    a.spin('Case',c,[(.016,-.031),(.019,-.027),(.019,.027),(.016,.031)],12,axis)
    for j in (-1,1):
        a.spin('Rust',c+axis*.023*j,[(.02,-.004),(.02,.004)],12,axis)
    a.wire('Zinc',[c+Z*.016,c-Z*.023],.007,8)


def card(a,j,h,r):
    # Three batches of paper. Some cards are torn or folded double.
    m=('Stamp','Label','Oat','Ivory','Stamp')[j%5]
    w=r.uniform(.021,.029)
    pts=[(-w,-.013),(-w*.54,.003),(.012,.003),(w,-.01),(w,-h)]
    if j%3==0: pts.extend([(.009,-h+.013),(.003,-h+.009),(-.012,-h+.018)])
    pts.extend([(-.018,-h+.004),(-w,-h-.002)])
    mark(a,m,pts,-.001,.0018)
    a.ring('Brass',(0,-.001,-.007),.005,.0018,10,5,Y)
    a.spin('Tar',(0,-.0013,-.007),[(.003,0),(.003,.001)],8,-Y)
    if j==8:
        service_date(a,h)
    elif j%3==0:
        a.box('Sign',(0,-.0013,-.022),(2*w-.002,.0008,.01))
        for k in range(3):
            a.box('Rust',(-.002,-.0013,-.033-.007*k),(r.uniform(.024,.031),.0008,.0027))
        a.wire('Indigo',[(-.009,-.0016,-.029),(-.006,-.0016,-.056),
               (.006,-.0016,-.04),(.011,-.0016,-.049),(.016,-.0016,-.043)],.0013,4)
    elif j%3==1:
        a.box('Indigo',(-w+.006,-.0013,-.013-h*.46),(.009,.0011,h*.84))
        for k in range(4):
            a.box('Rust',(.006,-.0013,-.019-.008*k),(r.uniform(.014,.023),.0008,.003))
        a.wire('Sign',[(-.004,-.0017,-.055),(.012,-.0017,-.069)],.0018,5)
        a.wire('Sign',[(.013,-.0017,-.055),(-.005,-.0017,-.069)],.0018,5)
    else:
        for k in range(3):
            a.box('Rust' if k else 'Sign',(-.002,-.0013,-.021-.008*k),
                  (r.uniform(.022,.038),.0008,.003 if k else .005))
        a.wire('Indigo',[(-.014,-.0016,-h+.021),(-.005,-.0016,-h+.011),
           (.017,-.0016,-h+.034)],.0016,4)


def inspection_tag(j,p):
    """A knotted piece of tape and a punched inspection card."""
    r=Random(SEED+j*5)
    root=p-X*.05-Y*.087-Z*.031
    a=Parts()
    a.wire('Braid',[root,root-Y*.013-Z*.017,root+X*.006-Y*.01-Z*.039,
            root-X*.005-Y*.008-Z*.036,root-Y*.006-Z*.014,root+X*.008],.0017,5)
    a.finish('Twine_%02d'%j)
    a=Parts()
    h=r.uniform(.073,.105)
    if j in (10,15): h*=.82
    if j in (0,11): h*=1.19
    card(a,j,h,r)
    tag=a.finish('Chit_%02d'%j,root-Y*.011-Z*.032)
    yaw=r.uniform(-.55,.74)
    if j==15: yaw-=.88
    if j==11: yaw+=.61
    for f in range(-2,126,3):
        g=gust(f,1.3*j%4)
        t=f*.29+j*3.03
        tag.rotation_euler=(.16+.18*sin(t)+g*.31,.24+.12*cos(t*.91)+g*.37,
                            yaw+.33*cos(t*.51)+g*.5)
        tag.keyframe_insert('rotation_euler',frame=f)
    tag.animation_data.action.name='RIG_Ticket_%02d'%j


def spur(a):
    x,y,_=base.BULBS[8]
    u=base.LAMP_X[2]
    spur_details(a,u,x,y)
    a.case('Iron',((x+u)/2+.013,y,ZTOP-.032),(x-u+.081,.067,.054),.004)
    for v in (u+.067,x):
        a.case('Case',(v,y,ZTOP-.032),(.031,.084,.064))
        for s in (-1,1):
            screw(a,(v,y+s*.024,ZTOP-.064),.0074,-Z,True)
    a.wire('Iron',[(u,-.42+y,ZTOP-.041),(x-.041,y,ZTOP-.041)],.015,8)
    scallop(a,'Braid',(u,y,ZTOP-.063),(x,y,ZTOP-.069),.007,.092,.042)


def bypass_loop(rail,j,y,dy,h):
    """Slack left for the electrician. Rotate about the line between
    two fasteners. Both ends stay put when the wind takes the cable."""
    a=Parts()
    twist=.062*sin(17*j+rail)
    for k in (-1,1):
        pts=[]
        for n in range(14):
            u=n/13.
            t=.5-.5*cos(u*pi)
            fall=sin(pi*u)
            pts.append(V((.005*k+fall*(.021+twist*sin(3*u+.58*k)),dy*t,
                   .004*k-h*fall*(1+.22*k+.12*cos(4.2*u)))))
        a.wire('Braid' if k==1 else 'Faded flex',pts,.0055,6)
        if k==1:
            for m,s in enumerate([2,9]):
                p,q=pts[s:s+2]
                a.wire('Tar' if m else 'Tape',[p,p.lerp(q,.77)],.0081,7)
                a.spin('Ivory' if m else 'Brass',p.lerp(q,.34),
                       [(.0084,-.006),(.0087,.006)],7,(q-p).normalized())
    ob=a.finish('Bypass_%d_%02d'%(rail,j),(base.LAMP_X[rail]+.036,y,ZTOP-.03))
    for f in range(-2,125,3):
        t=tau*f/(35.+3*j+rail*2)+j*2.8+rail
        ob.rotation_euler.y=.141*sin(t)+.038*cos(t*1.3)+.146*gust(f,4+j*.4)
        ob.keyframe_insert('rotation_euler',index=1,frame=f)
    ob.animation_data.action.name='RIG_Loop_%d_%d'%(rail,j)


def capped_end(a,p,j):
    """A disconnected spur left after the circuit was rerouted."""
    side=(-1 if j else 1)
    q=p+X*.032*side
    a.wire('Iron',[p,q],.009,7)
    a.spin('Zinc',q,[(.014,-.011),(.014,0)],7,X*side)
    b=Parts()
    shape=[V((x*side,y,z)) for x,y,z in [(0,0,0),(.048,.006,0),(.078,.015,-.035),
            (.096,.047,-.104),(.078,.04,-.193),(.041,.005,-.202),
            (.021,-.022,-.149),(.029,-.032,-.134)]]
    if j: shape=[V((p.x,p.y*.69,p.z*1.31)) for p in shape[:6]]
    path=rounded(shape,2)
    b.wire('Lead' if j else 'Braid',path,.0078,6)
    d=(shape[-1]-shape[-2]).normalized()
    b.spin('Tape' if not j else 'Ochre flex',shape[-1],
           [(.009,-.032),(.012,-.027),(.012,.006),(.01,.008)],8,d)
    b.spin('Tar',shape[-1],[(.0125,-.009),(.013,.003)],8,d)
    for s in (-1,1):
        p=shape[-1]+X*s*.004
        b.wire('Sign' if s==-1 else 'Tar',[p,p+d*.019,p+d*.032+Y*.008*s],.0036,5)
    ob=b.finish('Offcut_%02d'%j,q)
    for f in range(-2,125,2):
        t=tau*f/(33.+6*j)+3.7*j
        ob.rotation_euler=(.062*cos(t),.183*sin(t)+.097*gust(f,4)+.039*cos(t*1.38),.04*sin(t))
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name='RIG_Loose_end_%d'%j


def burned_out():
    """An old pearl abandoned on the bypass circuit. Its dark silver
    deposit and chalked glass take a reflection from the open water."""
    p=V((base.LAMP_X[1],-1.638,ZTOP-.048))
    a=Parts()
    q=p+V((-.082,0,-.022))
    a.case('Oil',p-X*.048,(.106,.044,.026),.003)
    a.spin('Tar',q,[(.017,-.012),(.02,.001),(.02,.013)],10)
    screw(a,q+Z*.035,.011,Z,True)
    a.wire('Braid',rounded([p+Y*.09,p+V((-.046,.12,-.026)),
          q+V((-.015,.066,-.081)),q-Y*.022-Z*.086,q],3),.0058,6)
    a.finish('Old cleat')
    a=Parts()
    c=-Z*.475
    path=[O,(-.01,-.003,-.07),(-.014,.003,-.153),(-.008,.009,-.24),(.006,.004,-.31),c+Z*.111]
    a.wire('Old rubber',rounded(path,3),.0065,6)
    a.spin('Brass',c,[(.019,.051),(.025,.054),(.025,.071),(.022,.078)],14)
    a.spin('Bakelite',c,[(.026,.064),(.03,.069),(.031,.091),(.021,.104),
           (.016,.119),(.011,.12),(.011,.139)],16)
    a.spin('Mica',c,[(.031,.075),(.031,.084)],16)
    a.spin('Tape',c,[(.009,.136),(.009,.157)],10)
    a.spin('Old rubber',c,[(.011,.14),(.011,.145)],10)
    a.spin('Glaze',c,[(.017,.04),(.018,.047),(.017,.055)],14)
    m=paint('Cloudy pearl',(.246,.251,.211),.23,.36,worn=(.104,.094,.089),scale=24)
    bs=craft.principled(M[m])
    bs.inputs['Coat Weight'].default_value=.62
    bs.inputs['Coat Roughness'].default_value=.145
    a.spin(m,c,[(.004,-.039),(.019,-.036),(.032,-.027),(.04,-.012),(.041,.002),
          (.037,.015),(.031,.024),(.022,.034),(.017,.044)],20)
    # Tungsten deposit near the tip of the bulb.
    a.spin('Oil',c,[(.003,-.0395),(.018,-.037),(.025,-.033)],14)
    ob=a.finish('Failed pearl',q)
    for f in range(-3,126,2):
        t=tau*f/39.7+1.81
        ob.rotation_euler=(.034*cos(t),.113*sin(t)+.077*gust(f,4),.046*sin(t*.76))
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name='RIG_Cold_pendant'


def millers():
    """Two tiny moths at the seaward reflector, one close to the basket,
    one making a wider circuit. The inland lamp has its own swarm in LIFE."""
    paint('Miller',(.462,.319,.211),.71)
    for i in (0,1):
        a=Parts()
        a.spin('Oil',O,[(.00063,-.0057),(.00185,-.001),(.0021,.002),(.001,.0049)],7,X)
        for s in (-1,1):
            a.wire('Flax',[(.003,s*.00095,0),(.007,s*.003,.001),(.008,s*.005,0)],.00037,4)
        root=a.finish('Miller_%d'%i)
        root.scale=(.79,)*3 if i else (1.,)*3
        wings=[]
        for s in (-1,1):
            b=Parts()
            # Thin folded wings with a duskier bar and a pale leading edge.
            rings=[]
            for span,l,r,h in ((0,-.0045,.0035,0),(.004,-.006,.0048,.0003),
                     (.008,-.0064,.005,.0015),(.011,-.004,.0052,.0019),(.014,.001,.004,.0025)):
                rings.append([(l,s*span,h),((l+r)*.5,s*span,h+.0008),(r,s*span,h),
                              ((l+r)*.5,s*span,h+.00016)])
            if s<0:rings=[ring[::-1] for ring in rings]
            b.loft('Miller' if i else 'Ivory',rings,True,False)
            b.wire('Cloth',[(.0039,s*.001,0),(.005,s*.009,.0016),
                            (.004,s*.013,.0024)],.00051,4)
            b.wire('Flax',[(-.005,s*.009,.0016),(.004,s*.0095,.002)],.00084,4)
            wings.append(b.finish('Dust_wing_%d_%d'%(i,s),parent=root))
        for f in range(-2,125):
            u=f*(.084 if i else -.091)+i*2.9+.155*sin(.207*f+i)+.058*cos(.427*f)
            d=.189+.029*i+.022*cos(f*.128+3*i)+.014*sin(f*.21)
            g=gust(f,3+i)
            y=d*sin(u)
            z=-.171+.043*sin(.182*f+2*i)+.016*cos(.379*f+i)+.106*sin(u)**2
            root.location=V(base.BULBS[8])+V((d*cos(u)-.049*g,y+.021*g,z))
            root.rotation_euler=(.46*cos(u),.42*sin(.183*f+i),u+(pi*.5 if i else -pi*.5))
            root.keyframe_insert('location',frame=f)
            root.keyframe_insert('rotation_euler',frame=f)
            for k,wing in enumerate(wings):
                beat=.27+.85*cos((2.31-.34*i)*f+.24*sin(.38*f)+i*2)
                wing.rotation_euler.x=(2*k-1)*beat
                wing.keyframe_insert('rotation_euler',index=0,frame=f)
        for k,ob in enumerate([root]+wings):
            ob.animation_data.action.name='RIG_Flutter_%d_%d'%(i,k)


def grip(b,curve,end):
    """Split stop bead, tape splint and the remains of the old red pull."""
    c=curve[-4]
    b.spin('Tape',c,[(.005,-.021),(.006,.016)],9)
    b.spin('Bak fuse',c,[(.006,-.015),(.011,-.009),(.011,.004),(.008,.011)],12)
    b.spin('Ivory',c,[(.011,-.004),(.0114,.001)],12)
    b.spin('Sign',end,[(.009,-.023),(.008,-.008)],12)
    for k in range(4):
        b.spin('Mica' if k!=1 else 'Ivory',end,[(.009,-.023+.004*k),(.0095,-.021+.004*k)],9)
    # The red cord frays after its last knot.
    p=end+V((.008,-.004,-.084))
    path=[p,p-Z*.009,p+V((.003,-.004,-.012)),p+V((-.003,-.002,-.015)),p-Z*.019]
    b.wire('Sign',path,.0038,6)
    for j in range(5):
        c=path[-1]+pol(.004,j*2)
        b.wire('Oxide' if j%3 else 'Twine',[path[-1],c+pol(.003,j,-.008),
              c+pol(.005,j*1.3,-.015-.006*sin(j))],.00176,4)


def auxiliary_circuit(a,x,rail):
    """The rewire bypasses a rusty length of conduit. Saddle the two
    varnished conductors to the exposed cheek of the rail in unequal bays."""
    old=rail==1
    rand=Random(SEED+rail*719)
    stations=((-3.06,-2.70,-2.28,-2.21,-1.79,-1.19,-.85,-.603)
              if old else (-2.867,-2.56,-2.08,-1.91,-1.24,-.91,-.665,-.23,.31,.68))
    c=V((x+.036,0,ZTOP-.03))
    for j,y in enumerate(stations):
        p=c+Y*y
        # Porcelain stand-off and folded galvanized band. A couple of
        # older restraints were simply lashed shut with cloth and string.
        if j in (3,5):
            for d in (-.011,0,.009):
                a.spin('Tape' if d else 'Twine',p+Y*d,[(.014,-.005),(.015,.005)],8,Y)
            a.wire('Twine',[p+X*.01,p+X*.016-Z*.026,p+X*.008-Y*.016-Z*.045],.0024,5)
        else:
            m='Zinc' if j%3 else 'Brass'
            a.case('Glaze' if j%2 else 'Old rubber',p-X*.009,(.012,.038,.044),.0028)
            path=[(.012,-.024),(.033,-.023),(.046,-.014),(.048,.009),
                  (.041,.019),(.014,.021)]
            a.wire(m,[(x+u,y+.077*h,ZTOP-.03+h) for u,h in path],.0037,5)
            screw(a,p+V((-.001,0,.018)),.006,X,False,m)
        if j==len(stations)-1: continue
        dy=stations[j+1]-y
        depth=dy*rand.uniform(.045,.164)
        drop={(1,0):.134,(1,3):.11,(1,5):.193,(2,0):.156,
              (2,3):.149,(2,6):.104,(2,7):.219,(2,8):.131}.get((rail,j))
        if drop:
            bypass_loop(rail,j,y,dy,drop)
            continue
        for k in (-1,1):
            m=('Ochre flex' if old else 'Faded flex') if k>0 else ('Lead' if old else 'Old rubber')
            sag=depth*rand.uniform(.68,1.28)
            points=[]
            for t in range(9):
                u=t/8
                fall=4*u*(1-u)
                points.append(p+V(((.014+.012*k*sin(u*5.5))*fall,dy*u,.005*k-sag*fall)))
            a.wire(m,points,.0053,6)
            if k==1 and j in (1,4):
                a.wire('Tar',points[3:5],.0077,8)
                for t in (.25,.4,.88):
                    a.spin('Stamp' if t==.88 else 'Tape',points[3].lerp(points[4],t),
                           [(.008,-.003),(.0086,.004)],8,(points[4]-points[3]).normalized())
    for y,s in [(stations[0],-1),(stations[-1],1)]:
        p=c+Y*y
        a.wire('Tar',[p,p+Y*s*.029,p+V((-.006,.049*s,-.016)),
              p+V((-.032,.06*s,-.032))],.011,8)
        a.spin('Brass',p+Y*s*.024,[(.013,-.009),(.014,.006)],8,Y)
    # Old empty holes in the web and water creeping along a damaged flange.
    for k in range(38):
        y=rand.uniform(stations[0],stations[-1])
        p=V((x+.031,y,ZTOP-.049))
        w=rand.uniform(.006,.052)
        path=[p+Y*(w*t)+Z*rand.uniform(-.002,.003) for t in (-.83,0,.73,1)]
        a.wire(('Rust','Mica','Rust','Oil')[k%4],path,rand.uniform(.001,.0031),4)
        if k%6==2:
            q=p-X*.008+Z*.029
            a.spin('Rust',q,[(.013,-.001),(.011,.001)],9,X)
            a.spin('Tar',q+X*.001,[(.007,0),(.006,.001)],8,X)


def fuse_plate(a,j,p):
    """Face of the service box, with the ceramic carrier plugs and
    the little enamel flash plate on old live covers."""
    q=p-Y*.089
    m={0:'Sign',11:'Indigo',15:'Indigo',16:'Oil',8:'Bottle'}[j]
    x=-.004
    a.case('Zinc',q+X*x,(.064,.004,.053),.002)
    a.box(m,q+X*x-Y*.0023,(.057,.0016,.047))
    if j in (0,11,8):
        mark(a,'Ivory',[(q.x+x+u,q.z+h) for u,h in
             ((-.003,.019),(.012,.019),(.002,.004),(.012,.005),(-.008,-.02),
              (-.005,-.003),(-.014,-.005))],q.y-.0041,.0013)
    else:
        for k in range(3):
            a.box('Ivory',q+V((x,-.0035,.012-.012*k)),(.041-k*.006,.001,.004))
    for side in (-1,1):
        v=p+V((.07,side*.043,.002))
        a.spin('Oil',v,[(.029,-.001),(.027,.004)],12,X)
        a.spin(('Bak fuse' if j in (0,8,16) else 'Bakelite') if side<0 else 'Glaze',v,[(.02,.003),(.023,.008),(.021,.024),
               (.018,.028)],12,X)
        a.spin('Brass',v,[(.012,.027),(.012,.031)],10,X)
        a.wire('Tar',[v+X*.031-Y*.009,v+X*.031+Y*.009],.0018,4)
    if j in (0,15,8):
        c=q+V((.047,0,-.042))
        # Spring bail for the hinged cover.
        a.wire('Brass',[c+V((-.015,.008,.024)),c+V((-.014,-.002,.017)),
               c+V((-.014,-.008,-.013)),c+V((.013,-.008,-.016)),c+V((.016,.006,.022))],.0026,5)
        a.case('Rust',c+V((0,-.005,.009)),(.037,.012,.013),.002)
        screw(a,c+V((0,-.012,.009)),.0048,-Y)


def rails():
    R=Random(SEED+95)
    extra=[(base.LAMP_X[j],base.POST_Y[k]+(base.POST_Y[k+1]-base.POST_Y[k])*frac,0)
           for j,k,frac in EXTRA_TAPS]
    taps=base.BULBS+base.TUBES+tuple(extra)
    stations=[[] for x in base.LAMP_X]
    for j,fixture in enumerate(taps):
        x0,y,z=fixture
        rail=min(range(3),key=lambda k:abs(base.LAMP_X[k]-x0))
        x=base.LAMP_X[rail]
        if j<10:y-=.226
        elif j<14:y-=.305
        stations[rail].append((y,j))
        a=Parts()
        junction(a,j,x,y)
        if j in (0,8,11,15,16):
            fuse_plate(a,j,V((x,y,ZTOP-.089)))
        service_loop(a,j,x,y,fixture,R)
        if j in (15,16):
            capped_end(a,V((x+(.073 if j==15 else -.073),y+.019,ZTOP-.071)),j-15)
        a.finish('Junction_%02d'%j)
    for rail,x in enumerate(base.LAMP_X):
        a=Parts()
        stations[rail].sort()
        carrier(a,x,R,[y for y,j in stations[rail]])
        feeders(a,rail,R,x,stations[rail])
        if rail in (1,2): auxiliary_circuit(a,x,rail)
        if rail==2: spur(a)
        a.finish('Carrier_%d'%rail)
    a=Parts()
    for j in (1,3):
        y=extra[j][1]
        scallop(a,'Braid',(base.LAMP_X[1]+.07,y,ZTOP-.089),
               (base.LAMP_X[2]-.07,y,ZTOP-.089),.008,.083+j*.021,.013)
    a.finish('CrossFeeds')


def park_socket(a,p):
    """Old rubber trailing socket, captive cap and clamp screws."""
    a.spin('Old rubber',p,[(.031,-.123),(.035,-.117),(.034,-.094),
        (.03,-.087),(.026,-.049),(.021,-.038),(.012,-.031),(.012,.002)],18)
    a.spin('Bakelite',p,[(.036,-.137),(.036,-.12),(.034,-.113)],18)
    for j in range(4):
        h=-.031+.007*j
        a.spin('Tar',p,[(.012,h-.004),(.016,h-.003),(.015,h),(.012,h+.001)],14)
    for j in range(10):
        t=tau*j/10
        a.wire('Tar',[p+pol(.022,t,-.042),p+pol(.026,t,-.051),p+pol(.03,t,-.086)],.002,5)
    a.spin('Nickel',p,[(.031,-.093),(.032,-.089),(.031,-.082)],20)
    for j in range(4):
        t=tau*j/4
        screw(a,p+pol(.031,t,-.088),.0043,pol(1,t),True,'Brass')
    a.spin('Bottle',p,[(.03,-.149),(.038,-.144),(.038,-.135)],20)
    a.ring('Zinc',p-Z*.134,.038,.0025,20)
    a.wire('Tar',[p+V((.029,0,-.089)),p+V((.056,-.004,-.093)),p+V((.064,-.009,-.126)),
           p+V((.054,-.013,-.165)),p+V((.028,-.012,-.174)),p+V((.012,-.004,-.148))],.003,6)


def old_plug(a,p):
    """Clamped Bakelite plug, two round pins, their longer earth pin and sleeve."""
    a.spin('Old rubber',p,[(.032,-.069),(.033,-.056),(.025,-.042),
        (.021,-.019),(.02,-.012),(.012,.001)],16)
    a.spin('Bakelite',p,[(.031,-.078),(.035,-.073),(.035,-.062),(.033,-.06)],18)
    a.spin('Nickel',p,[(.031,-.062),(.035,-.057),(.031,-.051)],18)
    for s in (-1,1):
        a.case('Zinc',p+V((0,s*.019,-.016)),(.052,.006,.016),.002)
        for q in (-1,1): screw(a,p+V((q*.019,s*.022,-.016)),.005,s*Y,True)
    for x,y in ((.012,-.008),(-.012,-.008),(0,.012)):
        a.spin('Brass',p+V((x,y,-.075)),[(.002,-.028 if x else -.033),
               (.0036,-.027 if x else -.032),(.0036,.001)],8)


def tie_bight(a):
    for j in range(4):
        x=.025+.009*j
        points=[]
        for k in range(24):
            t=tau*k/24
            points.append((x+.003*sin(t),.003+.044*sin(t),-.394+.054*cos(t)))
        a.wire('Twine' if j!=3 else 'Tape',points+[points[0]],.0048,7)
    a.wire('Twine',rounded([(.048,-.032,-.37),(.038,-.052,-.402),(.036,-.046,-.422),
           (.066,-.026,-.41),(.041,-.041,-.393),(.053,-.043,-.436),(.074,-.051,-.453)]),.0037,5)
    a.wire('Twine',[(.042,-.044,-.403),(.03,-.041,-.414),(.021,-.037,-.448),
               (.015,-.038,-.461)],.0032,6)
    for k in range(5):
        a.wire('Twine',[(.018,-.038,-.454),(.015+k*.0023,-.038-.003*cos(k),-.466),
                (.009+k*.004,-.04+.006*sin(k),-.479+.008*cos(k))],.00089,4)


def cable_repairs(a,turns,p):
    """The moulded rubber has failed above the socket on the winch lead.
    Whipped tape and a tarnished band bind the joint."""
    for j in range(6):
        z=.006+.008*j
        m=('Tape','Ochre flex','Ink','Ochre flex','Twine','Tape')[j]
        q=p+Z*z+Y*.0003*j
        r=.0115+.00073*sin(j*2)
        a.spin(m,q,[(r+.0006,-.004),(r,.0048)],11)
    a.wire('Twine',[p+V((.011,-.004,.022)),p+V((.018,-.01,.012)),
           p+V((.016,-.018,-.005)),p+V((.022,-.018,-.014))],.003,5)
    a.spin('Glaze',p,[(.032,-.111),(.035,-.108),(.035,-.098),(.033,-.096)],18)
    # The rating stamped in the brass collar, which has slid on its axis.
    def pos(x,z,d=0):
        return p+pol(.031+.16*(.07-z)+d,-1.22+x/.032,-z)
    rings=[]
    for k in range(11):
        u=(k-5)*.0065
        rings.append([pos(u,z+u*.085,t) for z,t in
                      ((.054,-.002),(.054,.002),(.081,.002),(.081,-.002))])
    a.loft('Mica',rings,True,True)
    glyphs=(((0,.6),(2,0),(2,5)),((4,0),(1,0),(.5,2),(3.5,2),(4,4),(3,5),(0,5)),
            ((0,5),(1.9,0),(4,5),(3.2,3),(1,3)))
    for k,path in enumerate(glyphs):
        pts=[]
        for u,v in path:
            x=-.022+.015*k+u*.0031
            pts.append(pos(x,.06+.0029*v+.085*x,.00265))
        a.wire('Ink',pts,.0013,5)
    for s in (-1,1):
        screw(a,pos(.028*s,.066+.002*s,.0028),.0028,pol(1,-1.22+.89*s))
    # Distinct repairs on two individual turns. The cloth has split,
    # exposing dull orange braid beneath.
    for k,m in ((19,'Ivory'),(88,'Ochre flex'),(211,'Bakelite')):
        a.wire(m,turns[k-1:k+3],.01094,9)
        a.wire('Tar',turns[k:k+1]+[V(turns[k]).lerp(V(turns[k+1]),.41)],.01153,9)
        c=V(turns[k])-Y*.01
        a.wire('Braid',[c,c+X*.003-Z*.008,c-X*.003-Z*.019],.00166,5)
    # A broken tracer follows the outer turn for part of the bight.
    for k in (6,11,17,21,37,52):
        a.wire('Flax' if k%2 else 'Cloth',[V(turns[t])-Y*.009+X*.0016*sin(.6*t)
                     for t in range(k,k+4)],.00123,4)


def spare_lead():
    """A temporarily unused winch extension, doubled on a projecting hook."""
    x=base.LAMP_X[1]
    y=base.POST_Y[0]+COIL_T*(base.POST_Y[1]-base.POST_Y[0])
    origin=V((x-.372,y+.104,ZTOP-.102))
    a=Parts()
    a.case('Iron',(.185,0,.072),(.454,.042,.052),.003)
    for u in (0,.321):
        a.case('Zinc',(u,0,.072),(.033,.052,.058))
        screw(a,(u,0,.043),.008,-Z,True)
    a.wire('Iron',[(0,0,.054),(0,.008,.022),(0,.019,.001),(0,.01,-.01),
           (0,-.012,-.016),(0,-.027,-.007),(0,-.029,.01)],.007,7)
    a.finish('Winch bracket',origin)
    # Tie the coil up at the top. Individual turns lie at uneven angles.
    b=Parts()
    b.ring('Nickel',(0,0,-.022),.02,.0042,18,6,Y)
    b.case('Tape',(0,.002,-.051),(.042,.083,.043),.005)
    b.case('Twine',(0,.002,-.047),(.017,.086,.046),.002,(0,.06,.07))
    for k in (-1,1):screw(b,(0,k*.041,-.05),.004,Y*k,True,'Brass')
    turns=[]
    for j in range(COIL_TURNS):
        w=(.135,.155,.143,.132)[j]
        h=(.178,.192,.155,.169)[j]
        for k in range(64):
            t=tau*k/64
            turns.append((w*sin(t)+(.016*j-.023)*(1-cos(t))+.007*sin(3*t+j),
                (j+k/64-2)*.018+.01*sin(t*2+.3*j)+.006*cos(3*t+j),
                -.047-h*(1-cos(t))+.007*sin(3*t+.44*j)))
    b.wire('Lead',turns,.0094,9)
    # Faded tape flag round the last turn, its free end mostly torn away.
    for k in (29,175):
        b.wire('Tape' if k==29 else 'Stamp',turns[k-1:k+3],.01088,10)
        b.wire('Old rubber',turns[k:k+2],.0111,9)
    b.wire('Tape',[V(turns[29]),V(turns[29])+V((.008,-.012,-.012)),
           V(turns[29])+V((.023,-.013,-.021))],.0032,5)
    # The braided tape binds the lower bight. It is pulling out on one turn.
    tie_bight(b)
    c=V((.203,-.041,-.255))
    b.wire('Lead',rounded([turns[-1],(.04,.035,-.04),(.123,.044,-.047),
        (.196,.033,-.082),(.225,-.006,-.133),(.204,-.034,-.194),c]),.0093,9)
    park_socket(b,c)
    cable_repairs(b,turns,c)
    p=V((-.175,-.059,-.244))
    b.wire('Lead',rounded([turns[0],(-.076,-.049,-.054),(-.139,-.078,-.095),
             (-.174,-.071,-.151),p]),.0094,8)
    old_plug(b,p)
    root=b.finish('Winch coil',origin)
    for f in range(-3,125,3):
        t=tau*(f-42)/38
        g=gust(f,4)
        root.rotation_euler=(.044*sin(t),.083*cos(t)+.056*g,.202+.038*cos(.7*t))
        root.keyframe_insert('rotation_euler',frame=f)
    root.animation_data.action.name='RIG_WinchCoil'


# ---------------------------------------------------------- Tungsten fittings


def scorched_liner():
    """Soot gathers below the socket and just inside the spun lip.
    Object-space radius keeps the heat marks on the swinging enamel."""
    m=paint('Heat crazing',(.194,.143,.095),.38,.39,
            worn=(.049,.027,.009),scale=44)
    nt=M[m].node_tree
    bs=craft.principled(M[m])
    tc=nt.nodes.new('ShaderNodeTexCoord')
    flat=nt.nodes.new('ShaderNodeVectorMath')
    flat.operation='MULTIPLY'
    flat.inputs[1].default_value=(1.,1.,0.)
    nt.links.new(tc.outputs['Object'],flat.inputs[0])
    radius=nt.nodes.new('ShaderNodeVectorMath')
    radius.operation='LENGTH'
    nt.links.new(flat.outputs[0],radius.inputs[0])
    n=craft._noise(nt,25,5,rough=.66).outputs[0]
    d=craft._math(nt,'ADD',radius.outputs['Value'],
        craft._math(nt,'MULTIPLY',.009,craft._math(nt,'SUBTRACT',n,.5)))
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    nt.links.new(d,ramp.inputs[0])
    curve=ramp.color_ramp
    curve.elements[0].color=(.92,.92,.92,1)
    curve.elements[1].color=(.82,.82,.82,1)
    for r,v in ((.056,.79),(.093,.12),(.112,.33),(.118,.03),(.121,.54),
                (.122,.24),(.13,0.),(.151,.19),(.154,.81),(.158,.04),
                (.164,.34),(.17,.93)):
        curve.elements.new(r).color=(v,v,v,1.)
    grease=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',n,.508,True),4.7,True)
    mask=craft._math(nt,'MAXIMUM',grease,ramp.outputs[0])
    basec=bs.inputs['Base Color']
    nt.links.new(craft._mix_color(nt,mask,basec.links[0].from_socket,
                                (.012,.006,.004)),basec)
    rough=bs.inputs['Roughness']
    nt.links.new(craft._math(nt,'ADD',rough.links[0].from_socket,
                  craft._math(nt,'MULTIPLY',.41,mask),True),rough)
    return m


def spun_bead(a,start,n):
    # Shallow swage in the underside of the red shade. Follow the actual
    # damaged sheet instead of tracing a circle in plane through the dents.
    beads=[]
    for k in range(n):
        u=a.v[start+17*n+k]
        v=a.v[start+18*n+k]
        line=[u.lerp(v,t)-Z*d for t,d in
              ((.09,-.0006),(.132,.0025),(.17,.0026),(.207,-.0005))]
        beads.append(line)
    a.loft('Heat crazing',beads+[beads[0]],False)


def gate(a,r):
    """Hinge knuckles, captive pin and over-centre clip on the guard."""
    phi=.4+tau*4/9
    c=pol(r,phi,.017)
    tang=pol(1,phi+pi*.5)
    a.spin('Nicked wire',c,[(.004,-.022),(.004,.022)],7,tang)
    for i in (-1,0,1):
        a.spin('Rust' if i else 'Nickel',c+tang*.012*i,
               [(.006,-.006),(.007,-.004),(.007,.005)],8,tang)
    a.spin('Zinc',c+tang*.019,[(.006,0),(.006,.003)],8,tang)
    a.wire('Nicked wire',[c,c+pol(.005,phi,-.008),c+pol(.003,phi,-.022),
            c+pol(-.003,phi,-.042)],.005,5)
    # New clasp on the street side. Its spring hooks onto the lower hoop.
    t=-.57
    axis=pol(1,t)
    c=pol(r+.003,t,.011)
    a.case('Nicked wire',c,(.009,.021,.023),.002,(0,0,t))
    screw(a,c+axis*.004,.006,axis,True,'Brass')
    a.wire('Nicked wire',[c+axis*.002,c+axis*.014-Z*.009,c+axis*.021-Z*.016,
           c+axis*.019-Z*.041,c+axis*.012-Z*.047],.004,6)
    a.case('Brass',c+axis*.02-Z*.031,(.008,.013,.025),.002,(0,.09,t))
    for s in (-1,1):
        d=pol(.006*s,t+pi*.5)
        a.wire('Burnished wire',[c+d+axis*.019-Z*.018,c+d+axis*.012-Z*.044,
               c+d-Z*.064,c+d-axis*.007-Z*.061],.0022,5)
    # A stainless twist on the repaired cage, both clipped ends left long.
    c=pol(r-.002,-.994,-.05)
    path=[c+pol(.005,k*tau/7,-.008+.00089*k) for k in range(17)]
    a.wire('Nickel',path+[path[-1]+V((.01,0,-.014)),path[-1]+V((.009,.002,-.026))],.0018,5)


def enamel_loss(a,i,first,n):
    """Clusters of delaminated paint. Place spalls in the local basis of
    each distorted face, with smaller flecks of bare steel inside the oxide."""
    R=Random(1839+i*66)
    for _ in range(105 if i in (0,8) else 25):
        j=R.choice((4,5,5,6,6,7,8,8,9,9,9,10,16,17,17,18,18,18))
        arc=R.uniform(.49,1.03)
        if i==8 and j>=16: arc-=.45
        k=int(n*(arc%1))
        f=first+(j-1)*n
        v=(k+1)%n
        tl,tr,bl,br=[a.v[idx] for idx in (f+k,f+v,f+n+k,f+n+v)]
        along=(br-bl+tr-tl)*.5
        down=(bl-tl+br-tr)*.5
        normal=down.cross(along).normalized()
        if not normal.length:continue
        t,q=R.uniform(.25,.75),R.uniform(.27,.73)
        mid=tl.lerp(bl,q).lerp(tr.lerp(br,q),t)
        length=R.uniform(.045,.38)
        width=R.uniform(.07,.24)*min(1.,.023/down.length)
        if i in (0,8):
            length*=1.38
            width*=1.27 if j<16 else 1.46
        row=[]
        for k0 in range(9):
            u=cos(tau*k0/9)*R.uniform(.63,1.1)
            v=sin(tau*k0/9)*R.uniform(.5,1.05)
            row.append(u*length*along+v*width*down)
        color=R.choice(['Rust','Rust','Iron','Glaze'] if j<11 else ['Burnished wire','Tar','Rust'])
        offset=.00034 if j not in (6,18) else .00052
        a.loft(color,[[mid+normal*h+q0 for q0 in reversed(row)] for h in (-.00023,offset)],True,False)
        if length>.17:
            a.face('Nicked wire' if j>10 else R.choice(['Zinc','Rust']),
                   tuple(range(len(a.v),len(a.v)+len(row))))
            a.v.extend(mid+normal*(offset+.00009)+q0*.58 for q0 in reversed(row))


def rating(a):
    """A curved, riveted electrical rating plate high up the shoulder."""
    angle=-1.49

    def pos(u,v,extra=0):
        h=.098+v
        return pol(.070-.38*v+extra,angle+u/.067,h)
    for off,h,m in ((0,.0017,'Brass'),(.0017,.002,'Ivory')):
        top,bottom=(.011,-.011) if not off else (.008,-.008)
        w=.035 if not off else .028
        rings=[]
        for k in range(11):
            x=w*(k*.2-1)
            rings.append([pos(x,u,v) for u,v in ((bottom,off),(top,off),(top,h),(bottom,h))])
        a.loft(m,rings,True,False)
    for s in (-1,1):
        x=s*.031
        screw(a,pos(x,0,.0018),.0028,pol(1,angle+x/.067),False,'Iron')
    paths=[
        [(0,4),(1,5),(3,5),(4,4),(0,0),(4,0)],
        [(3,0),(3,5),(0,1.7),(4.4,1.7)],
        [(1,0),(0,1),(0,4),(1,5),(3,5),(4,4),(4,1),(3,0),(1,0)],
        [(0,5),(2,0),(4,5)]]
    for j,path in enumerate(paths):
        a.wire('Ink',[pos(.00193*u-.022+(j*.0119)+(.002 if j==3 else 0),
                          (v-2.5)*.0021,.00225) for u,v in path],.00094,5)


def rim_hardware(a,i):
    if i==8:
        rating(a)
    for k in range(3):
        t=-.64+k*tau/3+i*.022
        axis=pol(1,t)
        # Pressed retaining clip crossing the rolled collar, with a peened rivet.
        a.wire('Zinc' if (k+i)%2 else 'Rust',
               [pol(r,t,z) for r,z in [(.032,.126),(.047,.124),(.06,.118),(.065,.112),(.068,.101)]],
               .0035,6)
        screw(a,pol(.068,t,.102),.0046,axis,True,'Copper')
        a.spin('Brass',pol(.027,t,.134),[(.005,0),(.005,.006)],9,axis)
    if i==0:
        a.ring('Rolled lip',(0,0,.104),.066,.0017,36,5)
        a.ring('Bottle',(0,0,.101),.067,.0019,36,5)


def cage_latch(a,i,r,z):
    if i==8:
        gate(a,r)
        t=-.57
        a.wire('Rust',[pol(r+.004,t,.013),pol(r+.005,t,.008),
                       pol(r+.002,t,-.018),pol(r+.001,t,-.052),pol(r-.007,t,-.058),
                       pol(r-.016,t,-.056)],.0038,7)
        for u in (.016,z+.032):
            a.ring('Nicked wire',pol(r,t,u),.007,.0023,12,6,pol(1,t))
            screw(a,pol(r+.003,t,u),.004,pol(1,t),True,'Brass')
        # Two repairs with soft binding wire. A spare tail curls past the weld.
        for k in (1,5):
            phi=tau*k/CAGES[i]-.08+i*.06
            c=pol(r,phi,.018)
            points=[c+pol(.0055,tau*3*j/27+phi,-.007+.014*j/27) for j in range(28)]
            a.wire('Copper',points+[points[-1]+pol(.014,phi,-.01)],.00134,5)
    else:
        t=-1.02+i*.1
        a.case('Rust',pol(r,t,.017),(.011,.022,.018),.002,(0,0,t))
        screw(a,pol(r+.005,t,.017),.005,pol(1,t),False,'Zinc')


def shade(a,i):
    """Deep drawn steel in vitreous enamel. Roll the mouth back over a wire.
    The two sides of the sheet share their edge, including the dents.
    """
    r=SHADES[i]
    inside=scorched_liner() if i==8 else 'Lining'
    m={0:'Bottle',2:'Indigo',3:'Glaze',5:'Bottle',7:'Case',8:'Oxide'}[i]
    n=76 if i in (0,8) else 36
    dz={0:.009,2:-.006,3:.022,5:-.011,7:.005,8:0}[i]
    profile=[(.031,.117),(.058,.115),(.064,.110),(.068,.094),(.075,.082),
             (.105,.063),(r-.014,.036),(r-.006,.029),(r-.004,.022),
             (r-.004,.015),(r-.001,.014),(r+.001,.016),(r,.021),
             (r-.003,.021),(r-.006,.019),(r-.006,.024),(r-.009,.029),
             (r-.017,.034),(.102,.061),(.073,.080),(.065,.092),
             (.061,.108),(.054,.112),(.031,.114)]
    profile.append(profile[0])
    dents=[(-1.79,.35,.006),(-.72,.16,-.008),(1.31,.42,.007)]
    a0=len(a.v)
    for j,(rad,z) in enumerate(profile):
        for k in range(n):
            t=(k+.18*sin(2.8*(j%(len(profile)-1))+k*1.6))*tau/n
            scale=max(0.,(rad-.078)/(r-.078))
            warp=sum(s*exp(-2*(1-cos(t-phi-i*.13+1.04))/w**2) for phi,w,s in dents)
            a.v.append(pol(rad+(warp*.19+.0015*sin(4*t+i))*scale,t,
                       z+dz*scale+(warp+.00137*cos(3*t+i))*scale**2))
        if not j:continue
        u=a0+(j-1)*n
        for k in range(n):
            v=(k+1)%n
            mat=m if j<=12 else ('Rolled lip' if j<=15 else inside)
            for idx,t0 in enumerate((-2.22,-1.15,-.42,.07,2.9)):
                d=1-cos(tau*(k+.5)/n-t0-.047*i)
                if d<(.0029+.008*(idx%2)) and abs(j-(8+idx))<2+idx%2:
                    mat='Rust' if (j+k)%3 else 'Iron'
            a.face(mat,(u+k,u+n+k,u+n+v,u+v),True)
    if i==8: spun_bead(a,a0,n)
    enamel_loss(a,i,a0,n)
    if i in (0,5,8): rim_hardware(a,i)
    a.spin('Brass',O,[(.04,.113),(.044,.116),(.044,.121),(.04,.124)],24)
    for k in range(3):
        screw(a,pol(.051,i+k*tau/3,.114),.005,Z)


def guard(a,i):
    count=CAGES[i]
    r={1:.07,4:.061,6:.072,8:.068}[i]
    mat={1:'Nicked wire',4:'Rust',6:'Zinc',8:'Burnished wire'}[i]
    n=32 if i==8 else 18
    z=-.081 if i!=6 else -.1
    a.ring(mat,(0,0,.074),.033,.004,n)
    for k in range(count):
        t=tau*k/count-.08+i*.06
        dent=.011 if k==int(count*.73) else 0
        if i==8 and k==4: dent=-.007
        twist=.23 if i==4 else (.087*sin(4.93*k) if i==8 else .02)
        pts=[(.033,.074),(.042,.063),(r-.004,.033),(r,.019),(r-dent,-.017),
             (r-.004,z+.031),(.042,z+.01),(.019,z)]
        if i==1: pts[4:]=[(r+.002,-.022),(r-.001,z+.027),(r-.022,z+.004),(.021,z)]
        if i==6: pts[2:5]=[(r-.013,.033),(r,.019),(r+.006,-.027)]
        a.wire(mat,[pol(w,t+twist*j/len(pts),h) for j,(w,h) in enumerate(pts)],.0023,6)
    a.ring(mat,(0,0,.017),r+.001,.0025,n)
    a.ring(mat,(0,0,z+.031),r-.003,.0024,n)
    a.ring('Nicked wire' if i==8 else mat,(0,0,z),.021,.0034,n)
    cage_latch(a,i,r,z)
    if i==1:
        a.ring('Rust',(0,0,z+.038),r-.001,.0023,n)


def bulb(i,root,ctr):
    b=Parts()
    kelvin=TUNGSTEN[i]
    replacement=i==REPLACEMENT
    r=GLOBE_RADIUS[i]
    if replacement:
        profile=[(.005,-.047),(.017,-.044),(.033,-.029),(.036,0),
                 (.035,.034),(.027,.052),(.017,.061),(.016,.072)]
    else:
        profile=[(r*cos(t),r*sin(t)) for t in [-1.5,-1.29,-1.07,-.81,-.59,-.32,0,.31,.51,.74]]
        profile.extend([(.023,.043),(.018,.055),(.017,.066),(.017,.073)])
    strength=15 if replacement else (9.65 if i in (3,9) else 14)
    m=glass('EMIT_Bulb_%02d'%i,kelvin,strength,.69 if replacement else .32,r)
    b.spin(m,O,profile,32 if i in (0,8) else 16)
    # Glass pinch and two conductors. The hot section bends on four support hooks.
    b.spin(m,O,[(.003,.016),(.005,.021),(.005,.05),(.011,.066)],10)
    for s in (-1,1):
        b.wire('Iron',[(s*.006,0,.067),(s*.004,0,.031),(s*.019,0,.007)],.00125,5)
        b.wire('Brass',[(0,0,.017),(s*.012,0,-.007)],.00079,4)
    b.wire('EMIT_Coil',[(-.019,0,.007),(-.012,0,-.007),(-.002,-.003,.002),
                        (.012,0,-.007),(.019,0,.007)],.00104 if i==8 else .0015,7)
    shell=b.finish('Pear_%02d'%i,ctr,root,True)
    shell.visible_diffuse=i not in POINT_W


def socket(a,i):
    n=28 if i in (0,8) else 14
    a.spin('Brass',O,[(.019,.059),(.019,.07),(.025,.071),(.025,.082)],n)
    prof=[(.027,.074),(.032,.076),(.033,.081),(.033,.087),(.028,.09),(.028,.112),
          (.032,.116),(.032,.123),(.031,.126),(.029,.128),
          (.029,.145),(.025,.156),(.017,.161),(.011,.162)]
    a.spin('Glaze',O,prof,n)
    for z in [.092,.104,.139]:
        a.spin('Glaze',O,[(.028,z-.004),(.032,z-.003),(.032,z),(.028,z+.002)],n)
    a.spin('Brass' if i%3 else 'Tar',O,[(.015,.16),(.015,.167),(.012,.17),(.011,.184),(.008,.185)],10)
    if i in (0,1,5,8):
        for k in range(3):
            a.ring('Tar',(0,0,.166+k*.005),.012,.0018,12,5)
        a.wire('Rust',[pol(r,-1.25+t,z) for r,t,z in
                        [(.032,0,.123),(.029,.12,.13),(.032,.06,.137),
                         (.029,.18,.144),(.029,.19,.149),(.024,.3,.158)]],.00116,4)
        a.wire('Iron',[pol(.029,-1.1,.14),pol(.028,-.96,.136),pol(.029,-.87,.133)],.00074,4)


def braid(a,i,centre,turns):
    """Tracer yarn in the old lighting flex. It follows the bight of the
    two insulated cores and opens into broken fibres next to the old wrap."""
    R=Random(SEED+i*5+8)
    steps=turns*20
    phase=.79*i
    for strand in range(2):
        points=[]
        for k in range(steps+1):
            t=k/steps
            th=pi*strand+tau*turns*t
            p=centre(t)+pol(.0037,th)
            points.append(p+pol(.00418,th+.49*sin(t*41+phase)))
        a.wire('Cloth' if strand else 'Flax',points,.00089,4)
    for k in range(7):
        t=.12+k*.126+R.uniform(-.027,.027)
        th=t*turns*tau+pi
        p=centre(t)+pol(.0069,th)
        path=[p,p+pol(.005,th,.001),p+pol(.008,th+.07,-.004),
              p+pol(.01,th-.23,R.uniform(-.017,-.007))]
        a.wire('Cloth' if k%2 else 'Flax',path,.00065,4)
    # Strain relief wrapping at the porcelain socket, its seam slightly open.
    p=centre(.056)
    a.spin('Old rubber',p,[(.008,-.013),(.0094,-.01),(.0094,.01),(.008,.013)],14)
    path=[p+pol(.0096,j*tau/11,-.01+j*.0005) for j in range(41)]
    a.wire('Flax',path,.0019,5)
    a.wire('Cloth',rounded([path[-1],path[-1]+X*.003+Z*.001,
           path[-1]+X*.007-Z*.008,path[-1]+X*.017-Z*.013],3),.0014,5)


def peeled_wrap(a,c,i):
    R=Random(SEED+396+i)
    phase=R.uniform(-1.2,-.73)
    # Ragged front edge, rubber insulating tape showing between layers.
    for j in range(3):
        h=.006-.009*j
        path=[c+pol(.0114,phase+k*tau/20,h+.00024*k+.00069*sin(k*1.31+j))
              for k in range(23)]
        a.wire('Bakelite' if j%2 else 'Flax',path,.00103,5)
    pts=[(.009,0),(.014,.001),(.017,-.002),(.018,-.009),
         (.02,-.017),(.027,-.022),(.035,-.024)]
    rings=[]
    for j,(rad,z) in enumerate(pts):
        t=phase+.69*j/len(pts)
        d=V((-sin(t),cos(t),0))
        pos=c+pol(rad,t,z)
        rings.append([pos+d*x+pol(y,t) for x,y in
                      ((-.004,-.0006),(.004,-.0006),(.004,.0006),(-.004,.0006))])
    a.loft('Cloth',rings,True,False)
    for j in range(4):
        s=rings[-1][0].lerp(rings[-1][1],j/4)
        a.wire('Flax',[s,s+pol(.005,phase+j*.2,-.004),
               s+pol(.009,phase+j*.3,-.009+R.uniform(-.004,.004))],.00084,4)


def flex(a,i,h):
    """Braided pair, set in a shallow S by old kinks in the rubber."""

    def centre(t):
        return V(((.020 if i in CROOKED else .0023)*sin(pi*t)*sin(t*tau+i),
                 .008*cos(i+t*4.4)*sin(pi*t),.172+t*(h-.172)))
    turns=7 if i in (0,8) else 3
    steps=turns*10
    for j in range(2):
        path=[centre(k/steps)+pol(.0037,pi*j+turns*tau*k/steps) for k in range(steps+1)]
        a.wire('Braid' if j==0 else 'Tar',path,.0044,6 if i in (0,8) else 5)
    if i in RAGGED_CORDS: braid(a,i,centre,turns)
    if i in OLD_WRAPS:
        t=.27+.39*((i*.67)%1)
        c=centre(t)
        a.spin('Tar',c,[(.009,-.024),(.011,-.02),(.01,.019),(.009,.021)],10)
        for k in range(4):
            a.spin('Tape' if (i+k)%3 else 'Rust',c,[(.011,-.018+k*.008),(.0115,-.012+k*.008)],9)
        if i in RAGGED_CORDS: peeled_wrap(a,c,i)
        else: a.wire('Tar',[c+X*.01,c+X*.018-Z*.013,c+X*.027-Z*.016],.0029,4)
    a.spin('Iron',(0,0,h),[(.01,-.027),(.013,-.023),(.011,-.014),(.005,-.01)],10)
    a.ring('Zinc',(0,0,h-.003),.012,.0034,12,5,Y)


def hook(i,p):
    x,y,_=p
    a=Parts()
    a.spin('Iron',O,[(.011,.021),(.011,.034),(.026,.037),(.028,.047)],14)
    angle=[.25,0,-.36,.51,.0,-.23,0,.31,-.38,0][i]
    metal='Brass' if i==8 else 'Iron'
    path=[(0,.001,.033),(0,.013,.018),(0,.014,.001),
          (0,.011,-.007),(0,0,-.01),(0,-.013,-.005),
          (0,-.015,.005),(.005,-.013,.01)]
    a.wire(metal,[Euler((0,0,k/7*angle)).to_matrix()@V(v)
                  for k,v in enumerate(path)],.004,7)
    a.finish('Clamp_%02d'%i,(x,y,HOOK))


def pendant(i,p):
    x,y,z=p
    hook(i,p)
    root=obj('Hook_%02d'%i,None,(x,y,HOOK))
    h=HOOK-z
    ctr=(0,0,-h)
    a=Parts()
    flex(a,i,h)
    socket(a,i)
    if i in SHADES:
        start=len(a.v)
        shade(a,i)
        # Bent mounting flanges. Tilt only the bell around its clamping
        # collar, so that the lead, filament and source remain registered.
        align={0:(.026,.082,0),2:(-.047,.099,0),3:(.043,-.115,0),8:(.029,-.069,0)}
        if i in align:
            seat=Z*.116
            bent=Euler(align[i]).to_matrix()
            for k in range(start,len(a.v)):
                a.v[k]=seat+bent@(a.v[k]-seat)
    if i in CAGES: guard(a,i)
    a.finish('Pendant_%02d'%i,ctr,root)
    bulb(i,root,ctr)
    if i in POINT_W: lamp('Bulb_%02d'%i,ctr,TUNGSTEN[i],POINT_W[i],root)
    swing(root,i,h)


# ------------------------------------------------------- Fluorescent fittings


def phosphor(i,j,flaky):
    # Soot and mercury stains at the electrodes, fading into the discharge.
    c=PHOSPHOR[i]
    power=(6.4,8.2,6.9,5.3)[i]-(.51*j)
    key=paint('EMIT_Tube_%02d_%d'%(i,j),c,.3,.03,power)
    p=craft.principled(M[key])
    nt=M[key].node_tree
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    tc=nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['Object'],xyz.inputs[0])
    x=craft._math(nt,'ABSOLUTE',craft._math(nt,'ADD',xyz.outputs[0],-.008 if flaky else .003))
    n=craft._noise(nt,92,3.2,rough=.62)
    factor=craft._math(nt,'ADD',x,craft._math(nt,'MULTIPLY',n.outputs[0],.023))
    r=nt.nodes.new('ShaderNodeValToRGB')
    cr=r.color_ramp
    cr.elements[0].position=.425 if flaky else .473
    cr.elements[0].color=(*c,1)
    cr.elements[1].position=.543 if flaky else .553
    cr.elements[1].color=(.004,.005,.014,1)
    cr.elements.new(.49 if flaky else .514).color=(.51,.525,.241,1)
    cr.elements.new(.516 if flaky else .531).color=(.115,.092,.058,1)
    cr.elements.new(.536 if flaky else .549).color=(.015,.009,.008,1)
    nt.links.new(factor,r.inputs[0])
    nt.links.new(r.outputs[0],p.inputs['Base Color'])
    wall=nt.nodes.new('ShaderNodeLayerWeight')
    fall=craft._math(nt,'POWER',wall.outputs['Facing'],.52)
    factor=craft._math(nt,'MULTIPLY',fall,.87)
    nt.links.new(craft._mix_color(nt,factor,r.outputs[0],(.014,.027,.022)),p.inputs['Emission Color'])
    if flaky: dip(p.inputs['Emission Strength'],'default_value',power)
    return key


def lampholder(a,i,y,side):
    end=V((side*.604,y,0))
    axis=X*side
    a.spin('Zinc',end,[(.0187,-.028),(.0198,-.026),(.0198,-.021),
          (.019,-.019),(.019,-.007),(.017,-.005)],18,axis)
    for s in (-1,1): a.wire('Brass',[end+Z*.006*s-axis*.006,end+Z*.006*s+axis*.007],.0019)
    m='Bakelite' if i==1 and side==-1 else 'Glaze'
    a.case(m,end+axis*.013+Z*.015,(.025,.043,.058),.004)
    a.spin(m,end,[(.022,0),(.022,.021),(.019,.024)],16,axis)
    a.spin('Iron',end,[(.009,.0235),(.009,.025)],12,axis)
    screw(a,end+axis*.024,.0045,axis,True)


def glow_starter(a,i,w):
    """Cylindrical starter and, on the sick fitting, a brief neon strike."""
    c=(.11,-w,.078)
    a.spin('Bakelite',c,[(.017,-.003),(.017,.009)],16,-Y)
    a.spin('Glaze',c,[(.013,.009),(.013,.024),(.011,.028)],16,-Y)
    a.spin('Brass',c,[(.009,.028),(.009,.03)],14,-Y)
    a.ring('Iron',V(c)-Y*.03,.008,.0014,14,5,Y)
    if base.TUBES[i]==base.FLAKY:
        key=paint('EMIT_Glow_bottle',(1.,.25,.076),.26,.06,.025)
        value=craft.principled(M[key]).inputs['Emission Strength']
        for t,peak in zip(base.TUBE_DIPS,STRIKE):
            for dt,power in ((-1,.025),(0,.25),(1,peak),(2,.025)):
                value.default_value=power
                value.keyframe_insert(data_path='default_value',frame=t+dt)
        action=M[key].node_tree.animation_data.action
        action.name='RIG_Strike'
        for fc in action.fcurves:
            for kp in fc.keyframe_points:kp.interpolation='LINEAR'
        a.spin(key,c,[(.0069,.029),(.0067,.032),(.005,.033)],14,-Y)


def pitted_case(a,i,w):
    R=Random(SEED+136+i)
    for j in range(22 if i==1 else 6):
        x=R.uniform(-.614,.614)
        h=R.choice([.052,.054,.099,.107])
        width=R.uniform(.002,.012)
        depth=R.uniform(.002,.005)
        pts=[(x+width*cos(tau*k/7)*R.uniform(.51,1.46),
             h+depth*sin(tau*k/7)*R.uniform(.62,1.25)) for k in range(7)]
        mark(a,'Oil' if j%4==0 else 'Rust',pts,-w-.00041-j*.000009,.00069)
    for sign in (-1,1):
        for u in (0,1):
            x=sign*(.581-u*.341)
            streak(a,R,x,.073,.029,.007,-w-.00056)
        x=sign*.533
        a.case('Zinc',(x,-w-.002,.044),(.027,.009,.023),.0015,(.21,0,0))
        a.wire('Nickel',[(x,-w-.011,.036),(x,-w-.007,.066),
                         (x,-w-.006,.11),(x,-w+.008,.121)],.0025,5)
        screw(a,(x,-w-.008,.042),.005,-Y)


def ballast(a,i,h):
    single=TUBE_N[i]==1
    w=.066 if single else .091
    a.case('Case' if i!=2 else 'Glaze',(0,0,.080),(1.279,2*w,.075),.006)
    # Folded tin lips of the reflector, a red-oxide primer showing at the seam.
    a.case('Iron',(0,0,.044),(1.272,2*w+.002,.009),.002)
    a.case('Trough',(0,0,.037),(1.258,2*w+.012,.008),.0028)
    for side in (-1,1):
        a.case('Trough',(0,side*(w+.011),.023),(1.246,.005,.034),.0015,(side*.47,0,0))
        a.wire('Rust' if i==3 else 'Zinc',[(-.624,side*(w+.019),.008),(.624,side*(w+.019),.008)],.003)
        a.case('Spent',(side*.6355,0,.08),(.011,w*2+.006,.077))
        for j in (0,1):
            c=V((side*(.581-j*.341),-w,.074))
            a.spin('Oil',c,[(.011,0),(.011,.0014)],10,-Y)
            if (i,side,j) in MISSING:
                a.spin('Tar',c,[(.005,.0013),(.005,.0023)],8,-Y)
            else: screw(a,c-Y*.001,.007,-Y,i==1)
        # Narrow fastener straps and louvres.
        x0=side*(.338 if i!=3 else .272)
        a.case('Zinc',(x0,0,.079),(.024,2*w+.007,.08))
        a.box('Rust',(x0+.006,-w-.004,.07),(.003,.002,.044))
        for j in range(7):
            x=side*(.391+j*.021)
            a.box('Iron',(x,-w,.078),(.006,.002,.036))
            a.wire('Zinc',[(x-.003,-w-.001,.096),(x-.003,-w-.004,.09),
                           (x-.003,-w-.003,.061)],.00145,4)
    # Spun starter can, inspection ticket and loom entry.
    glow_starter(a,i,w)
    pitted_case(a,i,w)
    a.case('Stamp',(-.139,-w-.001,.079),(.116,.0025,.044),.001,(0,.033,0))
    for j in range(3):
        a.box('Ink',(-.152-j*.006,-w-.0025,.09-j*.01),(.08-j*.012,.001,.003))
    # A short threaded stem and two diagonal safety stays.
    a.case('Iron',(0,0,h-.064),(.073,.102,.038),.004)
    for k in (-1,1):
        a.spin('Iron',(0,k*.051,h-.062),[(.013,-.003),(.013,.009)],10,k*Y)
    top=h-.081
    a.spin('Iron',O,[(.038,.112),(.038,.121),(.016,.126),(.016,top)],12)
    for side in (-1,1):
        a.wire('Zinc',[(side*.318,0,.115),(side*.302,0,.14),
                       (side*.04,0,top-.016),(side*.012,0,top-.004)],.0048,6)
        a.spin('Iron',(side*.318,0,.117),[(.017,-.001),(.017,.01)],8)
    a.wire('Braid',[(-.023,.044,top+.006),(-.02,.08,top-.008),
                    (-.058,.12,top-.028),(-.099,.133,.121),(-.147,.105,.134),
                    (-.155,.068,.146),(-.155,.035,.139),(-.155,.035,.128)],.006)
    a.spin('Tar',(-.155,.035,.117),[(.012,-.005),(.012,.014)],10)


def fouled_glass(a,i,y):
    """Small insect remains and grit caught at the glass/trough seam."""
    R=Random(SEED+675*i+int(y*100))
    for k in range(13 if i==1 else 10):
        x=R.uniform(-.47,.47) if k%3 else R.choice((-.37,.4))+R.uniform(-.028,.023)
        ang=R.uniform(-.76,.37)
        def pos(u,v):
            return V((x+u,y-.01915*cos(ang+v),.01915*sin(ang+v)))
        w=R.uniform(.0026,.006)
        size=R.uniform(.11,.21)
        a.wire('Tar' if k%3 else 'Rust',[pos(-w,-size),pos(.001,.004),
               pos(.68*w,.79*size)],R.uniform(.00165,.0026),4)
        if i==1 and k in (1,4,8):
            for s in (-1,1):
                a.wire('Oil',[pos(0,0),pos(s*.005,-.12)],.0019,4)


def safety_clips(a,w):
    """Pair of sprung wire catchers on the flaky tube and a taped end."""
    for s in (-1,1):
        x=s*(.413 if s<0 else .47)
        # The shallow clip passes below the glass and snaps in at the back.
        path=[(0,-w-.017,.023),(-.002,-w-.019,.012),(-.001,-w-.012,.001),
            (.005,-.026,-.019),(.005,0,-.026),(.006,.037,-.018),(.006,w+.018,.007),
            (.004,w+.014,.026)]
        a.wire('Nicked wire' if s==1 else 'Rust',[(x+s*u,y,h) for u,y,h in path],.0035,6)
        a.case('Brass' if s<0 else 'Rust',(x,-w-.015,.022),(.032,.012,.018),.002)
        screw(a,(x,-w-.021,.022),.006,-Y)
    # Cotton friction tape securing the cracked lampholder. Dirt stays on
    # its bottom fold, the fraying corner catches a point of warm light.
    for j,x in enumerate((-.623,-.605)):
        ring=[(-w-.018,.008),(-w-.007,.048),(-w-.006,.111),(-w+.003,.12),
              (w,.12),(w+.006,.114),(w+.004,.014),(w,-.002),
              (.026,-.023),(-.018,-.025),(-w-.018,.008)]
        wraps=[]
        for k,(y,z) in enumerate(ring):
            c=x+(.033 if j else -.053)*z+.04*y
            before=V((0,*ring[k-1 if k else -2]))
            after=V((0,*ring[k+1 if k+1<len(ring) else 1]))
            cross=(after-before).cross(X).normalized()
            wraps.append([V((c+u,y,z))+cross*t for u,t in
                        ((-.011,-.0016),(.011,-.0016),(.011,.0012),(-.011,.0012))])
        a.loft('Tape' if j else 'Bakelite',wraps,False,False)
    # A darkened brass rating strip on the right. 40W in old block letters.
    p=V((.218,-w-.002,.079))
    a.case('Brass',p,(.142,.005,.055),.002)
    a.box('Ink',p-Y*.0026,(.136,.001,.047))
    for k,g in enumerate((((.69,0),(.69,1),(0,.32),(.88,.32)),
                          ((.21,0),(0,.21),(0,.83),(.17,1),(.65,1),(.78,.8),
                           (.78,.19),(.61,0),(.21,0)),
                          ((0,1),(.14,0),(.49,.64),(.78,0),(.95,1)))):
        a.wire('Ivory',[p+V((.034*(k-1.43+u),-.0039,(v-.5)*.031)) for u,v in g],.00265,4)
    for side in (-1,1):
        screw(a,p+V((side*.061,-.004,0)),.0048,-Y)
    # A sheared edge on the case at the remaining screw. Rust descends
    # from a split above the vent onto the rolled return.
    r=Random(4552)
    for x,z in ((-.349,.107),(.541,.116),(.561,.078),(.34,.073),(-.24,.071)):
        for j in range(3):
            px=x+r.uniform(-.007,.019)
            h=r.uniform(.014,.047)
            b=r.uniform(.004,.013)
            mark(a,'Rust' if j!=1 else 'Drip',[(px-b,z),(px-.004,z-.46*h),
                (px+.001,max(.049,z-h)),(px+.006,z-.31*h),(px+b,z-.003)],
                -w-.0014-.00013*j,.0017)
    # One lip bent open around the missing screw.
    a.wire('Rust',[(-.305,-w-.004,.051),(-.266,-w-.011,.045),
           (-.224,-w-.013,.043),(-.161,-w-.002,.048)],.005,5)


def fluorescent(i,p):
    a,b=Parts(),Parts()
    flaky=p==base.FLAKY
    ballast(a,i,ZTOP-p[2])
    if flaky: safety_clips(a,.066)
    for j in range(TUBE_N[i]):
        y=(j-(TUBE_N[i]-1)/2)*.082
        for side in (-1,1): lampholder(a,i,y,side)
        m='Spent' if (i,j)==DEAD_TUBE else phosphor(i,j,flaky)
        if flaky or j==0: fouled_glass(a,i,y)
        b.spin(m,(0,y,0),[(.017,-.579),(.019,-.57),(.019,.57),(.017,.579)],18,X)
    a.finish('Fluorescent_%02d'%i,p)
    shell=b.finish('Tubes_%02d'%i,p,lit=True)
    shell.visible_diffuse=i not in AREA_W
    if i in AREA_W:lamp('Tube_%02d'%i,V(p)-Z*.024,PHOSPHOR[i],AREA_W[i],area=True,falter=flaky)


# ------------------------------------------------ Lot signs and chain hangers

# Contours from the sign writer's brush. Coordinates on a one-unit cap height,
# left to right. A few hairline offsets will be added when the paint goes on.
GLYPHS={
    '1':[(.012,.737),(.217,.98),(.391,1.),(.385,.136),(.535,.129),
         (.547,.007),(.038,0),(.04,.128),(.203,.143),(.207,.759),(.095,.632)],
    '7':[(0,.712),(.011,.987),(.608,.997),(.613,.862),(.497,.653),
         (.418,.456),(.346,.221),(.308,.003),(.108,-.005),(.166,.288),
         (.262,.532),(.420,.839),(.155,.834),(.144,.706)],
    '2':[(.014,.733),(.045,.886),(.131,.969),(.26,1.003),(.423,.989),(.535,.93),
         (.601,.823),(.603,.695),(.55,.559),(.277,.285),(.199,.163),
         (.464,.153),(.484,.247),(.615,.237),(.607,.002),(.017,-.002),(.034,.185),
         (.149,.375),(.358,.59),(.413,.715),(.398,.794),(.33,.848),(.243,.847),
         (.191,.797),(.181,.698)],
    '5':[(.058,.986),(.586,.99),(.569,.828),(.223,.835),(.206,.603),
         (.319,.644),(.442,.62),(.546,.559),(.604,.43),(.602,.226),(.564,.115),(.468,.035),
         (.35,-.004),(.203,.011),(.095,.062),(.014,.187),(.162,.264),
         (.247,.158),(.359,.148),(.434,.231),(.434,.398),(.38,.471),
         (.262,.481),(.157,.409),(.04,.447)],
    'L':[(.03,.997),(.222,1),(.236,.163),(.592,.174),(.573,.008),(.014,0)],
    'T':[(0,.992),(.656,.997),(.669,.863),(.441,.849),(.416,.006),
         (.223,0),(.229,.842),(.003,.839)],
}


def mark(a,m,pts,y=-.018,depth=.00065):
    """Paint, burr or scab on the front (negative y) face."""
    # Maintain consistent normals even for letters with concave serifs.
    if sum(u*t-v*s for (u,v),(s,t) in zip(pts,pts[1:]+[pts[0]]))<0:pts=pts[::-1]
    a.loft(m,[[(x,h,z) for x,z in pts] for h in [y+depth,y]],True,False)


def contour(w,h,r,n=5):
    points=[]
    for j,(u,v) in enumerate(((w-r,h-r),(-w+r,h-r),(-w+r,-h+r),(w-r,-h+r))):
        for k in range(n):
            t=(j+k/(n-1))*pi*.5
            points.append((u+r*cos(t),v+r*sin(t)))
    return points


def edge_stripe(a,m,outer,inner,y):
    rings=[[(x,h,z) for x,z in path] for path,h in
            ((outer,y+.00072),(outer,y),(inner,y),(inner,y+.00072),(outer,y+.00072))]
    a.loft(m,rings,False,False)


def letter(a,rng_local,g,x,z,h,m,stretch=1.,shadow=False):
    R=rng_local
    tilt=R.uniform(-.014,.033)

    def distort(u,v):
        return (x+h*(u*stretch+tilt*v+R.uniform(-.006,.006)),z+h*(v+R.uniform(-.006,.006)))
    if g=='O':
        paths=[]
        for rad in (.348,.154):
            paths.append([distort(.34+rad*cos(k*tau/24),.5+(.16+rad)*sin(k*tau/24))
                          for k in range(24)])
        edge_stripe(a,m,*paths,-.01851)
    else:
        pts=list(map(lambda v:distort(*v),GLYPHS[g]))
        if shadow: mark(a,'Drip',[(u+.006,v-.005) for u,v in pts],-.01831)
        mark(a,m,pts,-.01864,.0007)


def weathered_plate(i,w):
    """Fired enamel, rust coming through around the folded margin. Dark
    streaks leach from the upper fasteners and the old bolt holes below."""
    c=((.736,.641,.453),(.055,.108,.093),(.628,.498,.29))[i]
    name=paint('Plate_'+NUMBERS[i],c,.34,.12,scale=8)
    nt=M[name].node_tree
    p=craft.principled(M[name])
    tc=nt.nodes.new('ShaderNodeTexCoord')
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'],xyz.inputs[0])
    x=craft._math(nt,'ABSOLUTE',xyz.outputs[0])
    z=xyz.outputs[2]
    dx=craft._math(nt,'SUBTRACT',w,x)
    dz=craft._math(nt,'SUBTRACT',.208,craft._math(nt,'ABSOLUTE',z))
    edge=craft._math(nt,'MINIMUM',dx,dz)
    edge=craft._math(nt,'SUBTRACT',1.,craft._math(nt,'MULTIPLY',edge,23.),True)
    bolt=craft._math(nt,'ABSOLUTE',craft._math(nt,'SUBTRACT',x,.247))
    under=craft._math(nt,'SUBTRACT',1.,craft._math(nt,'MULTIPLY',bolt,23.),True)
    under=craft._math(nt,'MULTIPLY',under,craft._math(nt,'ADD',.33,craft._math(nt,'MULTIPLY',z,3.3),True))
    n=craft._noise(nt,34.,4.,seed=i,rough=.735)
    scaled=nt.nodes.new('ShaderNodeVectorMath')
    scaled.operation='MULTIPLY'
    scaled.inputs[1].default_value=(2.3,1.,.25)
    nt.links.new(tc.outputs['Object'],scaled.inputs[0])
    runs=craft._noise(nt,21.,3.,coords=scaled.outputs[0],rough=.66)
    bands=craft._math(nt,'MULTIPLY',runs.outputs[0],under)
    mask=craft._math(nt,'MAXIMUM',craft._math(nt,'MULTIPLY',.38,edge),
                    craft._math(nt,'MULTIPLY',bands,.78))
    mask=craft._math(nt,'ADD',mask,n.outputs[0])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    cr=ramp.color_ramp
    cr.elements[0].position=.47
    cr.elements[1].position=.926
    cr.elements.new(.759).color=(.21,.21,.21,1)
    cr.elements.new(.873).color=(.48,.48,.48,1)
    nt.links.new(mask,ramp.inputs[0])
    basec=p.inputs['Base Color']
    wear=craft._mix_color(nt,ramp.outputs[0],basec.links[0].from_socket,(.129,.053,.023))
    nt.links.new(wear,basec)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.25
    bump.inputs['Distance'].default_value=.0014
    nt.links.new(ramp.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    rough=p.inputs['Roughness']
    nt.links.new(craft._math(nt,'ADD',rough.links[0].from_socket,
                 craft._math(nt,'MULTIPLY',.32,ramp.outputs[0]),True),rough)
    return name


def hem(a,w):
    # Backing return in two metals with a narrow visible seam.
    for m,profile in (('Iron',[(0,.007),(.001,.008),(.001,.011),(0,.012)]),
                      ('Zinc',[(0,.011),(.0015,.012),(.0016,.014),(-.002,.016)])):
        rings=[[(x,y,z) for x,z in reversed(contour(w+delta,.208+delta,.039+delta))]
               for delta,y in profile]
        a.loft(m,rings,False,False)


def scrapes(a,w):
    R=Random(SEED+919)
    # Once tied at the lower corners. Unused holes, burnt to bare steel.
    for side in (-1,1):
        x=side*(w-.057)
        c=V((x,-.0189,-.149))
        a.spin('Rust',c,[(.011,-.001),(.009,.0006)],11,-Y)
        a.spin('Tar',c,[(.0062,.0005),(.005,.001)],12,-Y)
        a.ring('Zinc',c-Y*.0006,.006,.00115,12,5,Y)
        streak(a,R,x,-.154,.04,.008,-.0197)
    # Hairline scrapes from lifting the board off the metal hooks.
    for idx in range(23):
        z=R.uniform(-.19,-.121) if idx%3 else R.uniform(.112,.177)
        x=R.uniform(-w+.067,w-.094)
        length=R.uniform(.011,.048)
        rise=R.uniform(-.009,.011)
        width=R.uniform(.0004,.00145)
        mark(a,'Label' if idx%4 else 'Oat',[(x,z),(x+.006,z-width),
               (x+length,z+rise),(x+.009,z+width*.4)],-.01903-.00002*(idx%4),.0011)


def graphics(a,i,w):
    face=weathered_plate(i,w)
    hem(a,w)
    if i==0:scrapes(a,w)
    ink='Ink' if i!=1 else 'Ivory'
    R=Random(SEED+410+i)
    # Flanged and hemmed sheet, raised border and a fine coach line.
    outline=[(0,.015),(.002,.017),(.006,.018)]
    rings=[[(x,-d,z) for x,z in contour(w-k,.208-k,.039-k)] for k,d in outline]
    back=[[(x,.013,z) for x,z in contour(w,.208,.039)]]
    a.loft(face,back+rings,True,False)
    for inset,width,m in ((.019,.009,ink),(.034,.0027,ink)):
        outer=contour(w-inset,.208-inset,.027)
        inner=contour(w-inset-width,.208-inset-width,.027-width)
        edge_stripe(a,m,outer,inner,-.01838)
    x=-w+.069
    for j,g in enumerate('LOT'):
        letter(a,R,g,x+(.059 if j else 0)*j,-.039+R.uniform(-.002,.002),.079,ink)
    for s in [-1,1]:
        mark(a,ink,[(x+.005,.074*s),(x+.165,.073*s),(x+.164,.078*s),
                    (x+.009,.082*s)],-.01845)
    for j,g in enumerate(NUMBERS[i]):
        letter(a,R,g,x+.205+.189*j,-.134+R.uniform(-.006,.004),
               .271+R.uniform(-.005,.005),ink,.943 if i==1 else 1.02,i==0)


def streak(a,R,x,z,lenz,rad,y):
    """Interrupted ferric run descending from a fixing."""
    for j in range(3):
        u=x+R.uniform(-rad,rad)
        length=lenz*R.uniform(.4,1)
        b=R.uniform(.001,.004)
        mark(a,'Drip' if j else 'Rust',[(u-b,z),(u+b,z),(u+b*.88,z-length*.41),
             (u+b*1.2,z-length),(u-.001,z-length*.5)],y-j*.00009)


def scar_board(a,i,w):
    R=Random(SEED+450+i)
    for j in range(NICKS[i]):
        s=R.choice([-1,1])
        if j%3:
            x,z=R.uniform(-w+.043,w-.043),s*R.uniform(.17,.201)
        else: x,z=s*R.uniform(w-.038,w-.012),R.uniform(-.158,.158)
        width=R.uniform(.002,.018) if j%3 else R.uniform(.001,.006)
        height=R.uniform(.001,.006) if j%3 else R.uniform(.003,.014)
        pts=[(x+width*cos(k*pi/4)*R.uniform(.64,1.23),
              z+height*sin(k*pi/4)*R.uniform(.65,1.17)) for k in range(8)]
        mark(a,R.choice(['Rust','Rust','Iron','Oat']),pts,-.01881-.00004*(j%6),.0012)
    for s in (-1,1):
        x=.247*s
        streak(a,R,x,.181,.056,.011,-.01919)
        a.spin('Rust',(x,-.019,.181),[(.015,-.002),(.014,.003)],12,-Y)
        screw(a,(x,-.022,.181),.009,-Y,True)
        a.case('Iron',(x,.015,.149),(.043,.014,.157),.004)
        screw(a,(x,.021,.094),.008,Y)
    if i==OLD_PATCH:
        # A strip of an old zinc lid over a broken corner.
        pts=[(-w+.007,-.171),(-w+.025,-.201),(-w+.149,-.197),(-w+.09,-.142),(-w+.004,-.103)]
        mark(a,'Zinc',pts,-.02065,.003)
        for u,v in ((.017,-.127),(.04,-.182),(.112,-.181)):
            screw(a,(-w+u,-.0207,v),.007,-Y,True,'Brass')


def link_chain(a,i,h,count):
    pitch=h/count
    rod=.00215
    r=.00625
    # Inside length equals the pitch. Links rotate alternately through the last.
    neck=(pitch+2*rod-2*r)/2
    for j in range(count):
        t=pi*.5*j+.27+.23*sin(1.11*j+i)
        u=V((cos(t),sin(t),0))
        c=Z*(-(j+.5)*pitch)
        path=[]
        res=6 if i==0 else 3  # Preserve every link, simplify distant curves.
        for s in [1,-1]:
            for k in range(res+1):
                phi=k*pi/res
                path.append(c+s*(u*(r*cos(phi))+Z*(neck+r*sin(phi))))
        a.wire('Iron' if j%6 else 'Zinc',path+[path[0]],rod,5 if i==0 else 4,False)


def clevis(a,top):
    """Clevis and the little folded split pin through the shank."""
    s=1 if top else -1
    if top:
        a.case('Iron',(0,0,.033),(.069,.051,.016),.004)
        for k in (-1,1):screw(a,(k*.024,0,.025),.006)
    else:
        a.case('Rust',(0,.007,-.022),(.031,.029,.024),.003)
    for k in (-1,1):
        a.case('Iron',(0,k*.0115,s*.012),(.021,.006,.036),.002)
    a.spin('Zinc',O,[(.008,-.023),(.008,-.016),(.004,-.014),(.004,.023)],10,-Y)
    a.wire('Copper',[(.002,-.018,-.014),(.001,-.018,.005),(.002,-.019,.009),
           (-.002,-.019,.011),(-.004,-.018,.006),(-.002,-.018,-.005),
           (-.006,-.018,-.009)],.0014,5)
    if top:
        a.wire('Brass',[(.008,.003,.029),(.016,.002,.017),(.016,-.004,.004),
               (.008,-.008,-.001),(.005,-.01,.008)],.0028,5)


# Each pair is a four-bar linkage with unequal drops. Solve both pin
# positions before keying so that the bottom shackles follow the board.
CANT=(.063,-.084,.043)


def sway_board(chains,board,i,lengths):
    span=.494
    for f in range(-3,126):
        t=(f-47-i*4)*tau/(41+3*i)
        g=gust(f,6+i*2)
        yaw=.186*cos(t)*(.83+.13*sin(f*.08))+.095*g
        pitch=.064*sin(.94*t-.52)+.069*g+.016*sin(t*1.84)
        left=Euler((pitch,yaw,0)).to_matrix()@(-Z*lengths[0])-X*(span/2)
        # Intersect a sphere about the left pin with the sphere
        # swept out by the end of the longer or shorter right chain.
        rb=X*(span/2)-left
        d=rb.length
        unit=rb.normalized()
        a=(d*d+span*span-lengths[1]**2)/(2*d)
        away=(X-unit*unit.x).normalized()
        right=left+unit*a+away*(span*span-a*a)**.5
        for ob,pin in zip(chains,(left,right)):
            ob.rotation_euler=(-Z).rotation_difference(pin-ob.location).to_euler()
            ob.keyframe_insert('rotation_euler',frame=f)
        board.location=(left+right)*.5
        roll=.115*cos(t-1.62)+.043*sin(1.72*t+i)+.11*gust(f,9+i)
        direction=X.rotation_difference(right-left)
        board.rotation_euler=(direction@Euler((roll,0,0)).to_quaternion()).to_euler()
        board.keyframe_insert('location',frame=f)
        board.keyframe_insert('rotation_euler',frame=f)
    for j,ob in enumerate(chains+[board]):
        ob.animation_data.action.name='RIG_Lot_'+NUMBERS[i]+'_'+str(j)


def lot_repairs(a,i,w):
    R=Random(201+i)
    # Broad bloom round the old eyelets. Marks run down and feather out.
    for s in (-1,1):
        x=.247*s
        streak(a,R,x+s*.004,.174,R.uniform(.084,.124),.009,-.01976)
        a.spin('Oil',(x,-.0195,.181),[(.022,-.001),(.021,.0013)],11,-Y)
        a.spin('Drip',(x,-.021,.181),[(.017,-.001),(.015,.0013)],10,-Y)
    if i==1:
        # Chalk reminders in the signwriter's margin and fresh strokes
        # touched up on the 1. Leave the lot number legible.
        for k in range(4):
            c=V((-.221+.025*k,-.0202,-.134+.004*sin(k*3)))
            a.wire('Label',[c,c+V((.008,0,.037))],.003,4)
        a.wire('Ivory',[(-.233,-.0209,-.132),(-.127,-.021,-.096)],.003,4)
        for k in range(2):
            a.wire('Ivory',[(.199+.007*k,-.0204,-.087),(.205+.006*k,-.0207,.09),
                     (.203+.006*k,-.0204,.117)],.0038,4)
        return
    # A cracked corner on 17, stitched through the plate then wrapped
    # in folded zinc. See the seam at the lower edge and the copper ends.
    for k in range(2):
        x=-w+.024+k*.036
        a.wire('Copper',[(x,.014,-.146),(x+.003,.018,-.184),(x+.006,.012,-.211),
                  (x+.006,-.019,-.212),(x+.007,-.025,-.184),
                  (x-.005,-.024,-.157),(x-.003,-.018,-.15)],.0028,5)
        a.spin('Iron',(x-.003,-.021,-.15),[(.007,-.001),(.006,.002)],9,-Y)
    a.wire('Zinc',[(-w+.017,-.022,-.132),(-w+.092,-.022,-.152),
           (-w+.143,-.022,-.195)],.003,5)
    for k in range(5):
        x=-w+.045+.012*k
        a.wire('Oil',[(x,-.021,-.171-.005*k),(x+.023,-.0214,-.175-.005*k)],.0013,4)
    # The skirt of a clamp and small wire spring on the bottom rail.
    p=V((.23,-.019,-.19))
    a.case('Iron',p+V((0,.011,-.007)),(.055,.041,.034),.004)
    a.case('Brass',p+V((0,-.012,-.006)),(.048,.008,.029),.002)
    a.spin('Zinc',p+V((0,-.017,-.009)),[(.006,-.033),(.006,.033)],9,X)
    a.wire('Zinc',[p+V((x,-.016,z)) for x,z in
           ((-.02,-.008),(-.014,.019),(-.009,.024),(.012,.025),(.018,-.008))],.0027,5)
    # Scuffed strokes of blue-black paint below the old lettering.
    for k in range(19):
        x=R.uniform(-.25,.23)
        z=R.uniform(-.17,-.141)
        mark(a,'Oat' if k%3 else 'Drip',[(x-.016,z-.002),(x+.021,z+.0025),
              (x+.01,z-.0006),(x-.01,z-.003)],-.01922-.000015*k)


def counterfoil(pivot,pin):
    """Half of a yellow auction docket. Only the crimped end is trapped."""
    a=Parts()
    mark(a,'Stamp',[(-.047,0),(.045,0),(.041,-.064),(.034,-.059),
        (.023,-.079),(.015,-.071),(-.007,-.082),(-.043,-.075)],-.001,.0017)
    for k in range(3):
        z=-.017-.015*k
        a.box('Drip',(-.001,-.0014,z),(.081,.0007,.0024))
    a.box('Sign',(-.031,-.0014,-.036),(.009,.0009,.067))
    for k in range(4):
        a.box('Drip',(-.009+.012*k,-.0015,-.039),(.002,.00065,.051))
    a.wire('Ink',[(-.019,-.0018,-.023),(-.01,-.0018,-.029),
          (.001,-.0018,-.019),(.005,-.0018,-.031),(.026,-.0018,-.014)],.0018,4)
    a.wire('Indigo',[(-.014,-.0018,-.053),(-.008,-.0018,-.064),
          (.029,-.0018,-.035)],.0024,4)
    tab=a.finish('Counterfoil',(.23,-.028,-pin-.21),pivot)
    for f in range(-2,125,2):
        g=gust(f,3)
        tab.rotation_euler=(.105+.23*sin(f*.36)-.42*g,.085+.09*sin(f*.23)+.27*g,
                             -.07+.129*cos(f*.21))
        tab.keyframe_insert('rotation_euler',frame=f)
    tab.animation_data.action.name='RIG_Docket'


def lot(i,p):
    number=NUMBERS[i]
    height=ZTOP-.04
    bar=obj('Anchors_'+number,None,(p[0],p[1],height))
    bar.rotation_euler.z=LOT_YAW[i]
    pin=.229
    length=height-p[2]-pin
    a=Parts()
    graphics(a,i,LOT_HALF[i])
    scar_board(a,i,LOT_HALF[i])
    if i<2:lot_repairs(a,i,LOT_HALF[i])
    pivot=obj('Rock_'+number,None,O,bar)
    a.finish('Lot_'+number,(0,0,-pin),pivot)
    if i==0: counterfoil(pivot,pin)
    chains=[]
    lengths=[]
    for side in [-1,1]:
        x=side*.247
        l=Parts()
        h=length+x*sin(CANT[i])
        lengths.append(h)
        link_chain(l,i,h,CHAIN_N[i])
        chains.append(l.finish('Chain_'+number,(x,0,0),bar))
        for top in (True,False):
            fitting=Parts()
            clevis(fitting,top)
            fitting.finish('Shackle_'+number,(x,0,0),bar if top else pivot)
    sway_board(chains,pivot,i,lengths)


# ---------------------------------------------------------------- Entry point


def build():
    """Add just this region, leaving the frame and scene settings untouched."""
    global collection, M
    collection=bpy.data.collections.new('RIG')
    bpy.context.scene.collection.children.link(collection)
    M = {}
    palette()
    rails()
    spare_lead()
    burned_out()
    millers()
    for i,p in enumerate(base.BULBS): pendant(i,p)
    for i,p in enumerate(base.TUBES): fluorescent(i,p)
    for i,p in enumerate(base.LOT_SIGNS): lot(i,p)
