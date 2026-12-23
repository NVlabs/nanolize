"""Aldrin's left hand. Wrist-local: -Y to the keys, +X dorsal, +Z thumb.
Local shape functions use millimetres. Scene transforms are metres.
Shared geometry, material names and timing come from shared.py and base.py.
Aldrin stands at camera right. A wrist roll folds the thumb behind
the back of the hand. Each crease follows its own digit. A small surface patch
is pressed flat, then aligned to the switch at shutter subframes.

Start with GESTURES for wrist angles, LIFTS for arcs, finger_shape() for rolls,
cuff_point() for the cloth. All keys use scene G frames. The optional readback
audit_contacts() at the bottom is for a built S4, including a saved shot.
"""
import bpy
from mathutils import Vector, Euler, Quaternion, Matrix
from math import sin, cos, pi, tau, radians, exp
import numpy as np
import shared
import base

PREFIX = 'GLOVE_IVA'
SEED = 1107
DIGITS = ('Index','Middle','Ring','Little','Thumb')
STROKES = base.PRESSES

# All the drafting dimensions below are mm. The original wrist, digit pivots,
# coupler, cloth and rubber materials are from shared.iva_glove.
# Digit length, girth radius, distance to PIP & DIP, curl at each segment,
# lateral drift in degrees. Left, in the order index to little.
DIGIT_SIZE = (
    (103.,12.18,44.,73., (-6.25,11.,16.), 1.5),
    (106.,12.54,45.,76., (15.,87.,139.),-.7),
    (98.,11.93,42.,70., (23.,100.,147.),-2.6),
    (83.,10.67,35.,59., (28.,106.,153.),-5.2)
)
SECTIONS=(218,162,150,140)
SIDES=(128,60,56,52)
PAD_GIVE=1.33
IMPULSE=(.98,.92,1.04,.946,1.094)
RIB_PITCH=1.184
RIB_RELIEF=.000042
# The inclination and the visible area of the back vary on the reach.
GESTURES=((231,18.,12.,14.),(254,36.8,6.9,31.5),(271,23.,7.6,30.),
          (289,37.7,4.5,32.),(307,21.,9.5,26.5),(324,13.,7.4,27.),(337,15.,22.9,17.),(353,9.,14.,12.))
LIFTS=(23.,28.,25.,18.)
WEBS=4
TACKS=4
MOTION_FRAMES=range(232,355)
SUBSTEPS=8
SUPPORT_RINGS=59
THUMB_GRID=(145,60)
WEB_GRID=(47,19)
PALM_GRID=(94,100)
RING_SIDES=112
D=Euler(base.DSKY_ROT).to_matrix()
Q=D.to_quaternion()

# Backing cloth and moulded palm. Pattern dimensions run in mm. Slippage
# under the tension tape is minimal, with a little puckering on both sides.
PALM_SECTIONS=np.array([
   (86., 0.,40.,0.,46.),(95.,1.,43.6,.1,51.8),(104.,1.4,42.3,-.2,52.3),
   (116.,2.3,39.3,-.7,53.),(126.,3.7,35.5,-.9,52.9),
   (135.,4.7,31.4,-.65,51.5),(145.,5.9,29.,.45,51.2),
   (153.,6.6,26.3,.85,50.),(160.,5.,20.,1.,46.),
   (166.,3.,12.,1.3,42.),(168.,1.3,5.,4.,31.),(169.,0.,1.,7.,12.)])
PIVOT_X=(13.,21.,17.,11.)
WEB_END=(28.,24.,22.)
TAPE_CENTRE=144.
CLASP_ANGLE=.137

# The fitted transverse strap. The sequence from left to right in the flown
# glove photograph is an overlapped tail, knurled roller and a duller keeper.
BAND_SAMPLES=194
KNURL=(85,64)
BOX_TACKS=(.427,.504,1.23,-.759)

# Fitted cream Beta-cloth gauntlet. Suppress sharp folds just where the
# surname strip stiffens the cloth. Leave the gathered ridges under the cuff.
CUFF_GRID=(122,170)
GATHER_STITCHES=21
ARM_GRID=(86,82)
GATHERS=(.913,-.695,2.871)
HEMS=((23.7,8.8),(33.2,4.4),(92.75,5.6))
CUFF_CUT=np.array([
    (13.7,53.4,53.4),(17.,56.,56.),(21.9,57.2,57.4),
    (29.,57.7,57.5),(36.,57.1,57.7),(47.,55.45,57.2),
    (63.,53.95,56.45),(74.,52.5,55.8),(86.,50.95,54.8),
    (92.5,49.,54.45),(95.2,48.7,54.5),(96.95,48.25,53.9),(97.8,42.1,51.3)])
THREAD_COUNT=106
NAME='ALDRIN'
NAME_ANGLE=-.095


def mat(name):
    return bpy.data.materials[PREFIX + '.' + name]


class Finish:
    """Small conveniences for the material graphs, all at the scale of the hand."""
    def __init__(self,m):
        self.tree=m.node_tree
        self.bs=self.tree.nodes['Principled BSDF']
        self.bs.location=(880,240)
        self.tree.nodes['Material Output'].location=(1240,250)
        for n in list(self.tree.nodes):
            if n.type not in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'):
                self.tree.nodes.remove(n)
        self.connect=self.tree.links.new

    def put(self,dst,src):
        if isinstance(src,bpy.types.NodeSocket):
            self.connect(src,dst)
        else:dst.default_value=src
    def node(self,kind,x,y,**ports):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        for name,value in ports.items():
            self.put(n.inputs[name],value)
        return n
    def attr(self,name,x,y,index='Fac'):
        n=self.node('Attribute',x,y)
        n.attribute_name='GLOVE_'+name
        return n.outputs[index]
    def math(self,op,x,y,*ins):
        n=self.node('Math',x,y)
        n.operation=op
        for i,value in enumerate(ins):self.put(n.inputs[i],value)
        return n.outputs[0]
    def base(self,**ports):
        for name,value in ports.items():
            self.put(self.bs.inputs[name.replace('_',' ')],value)
    def noise(self,vector,x,y,size,detail=3.,rough=.62):
        return self.node('TexNoise',x,y,Vector=vector,Scale=size,Detail=detail,Roughness=rough).outputs[0]
    def tint(self,x,y,weight,tone,second):
        n=self.node('MixRGB',x,y)
        self.put(n.inputs[0],weight)
        n.inputs[1].default_value=shared._rgba(tone)
        n.inputs[2].default_value=shared._rgba(second)
        return n.outputs[0]
    def bump(self,x,y,h,depth,strength=.76,under=None):
        n=self.node('Bump',x,y,Height=h,Distance=depth,Strength=strength)
        if under:self.put(n.inputs['Normal'],under)
        return n.outputs['Normal']


def rubber():
    """A satin mould parting line, cast ribs, smoother at the working pads.
    Use rest coordinates for orange peel and the position of worn patches.
    """
    for name in ('Hand bladder','Ribbed rubber'):
        f=Finish(mat(name))
        on_digit=name.startswith('Ribbed')
        coord=f.attr('relaxed',-1790,630,'Vector')
        fine=f.noise(coord,-1300,-80,1760,2.25,.59)
        mm=f.noise(coord,-1290,560,244.,3.66,.65)
        cloud=f.noise(coord,-1290,237,57.,3.4,.62)
        micro=f.bump(100,-460,fine,.000032,.71)
        q=f.math('MULTIPLY_ADD',-990,570,mm,.165,.153 if on_digit else .145)
        spec=f.math('MULTIPLY_ADD',-810,330,cloud,.188,q)
        # Carbon-loaded rubber. A slight pale bloom develops on the
        # feathered edges of the coating and where the fingers rub.
        polish=f.attr('bloom',-1210,920)
        stain=f.math('MULTIPLY_ADD',-956,986,mm,.64,-.52)
        tint=f.math('MULTIPLY_ADD',-774,874,cloud,.82,stain)
        tint=f.math('MULTIPLY_ADD',-493,800,polish,.80,tint)
        color=f.tint(-236,718,tint,'151719','474745')
        specular=.55
        coat=.12
        if on_digit:
            wear=f.attr('wear',-600,66)
            grip=f.attr('joint',-640,266)
            spot=f.attr('scrub',-370,1057)
            # Slate-grey skid over the cast ribs. Varying the roughness
            # at the same place breaks the glint before the grey appears.
            fleck=f.math('MULTIPLY_ADD',-589,1243,mm,3.48,-.734)
            spot=f.math('MULTIPLY',-124,1140,spot,fleck)
            specular=f.math('MULTIPLY_ADD',395,793,grip,-.158,.57)
            coat=f.math('MULTIPLY_ADD',413,546,grip,-.079,.112)
            satin=f.math('MULTIPLY_ADD',-462,421,grip,.112,spec)
            gloss=f.math('MULTIPLY_ADD',-266,235,wear,-.081,satin)
            gloss=f.math('MULTIPLY_ADD',-41,329,spot,.236,gloss)
            # Small dry scrapes at the rim of the pad have softened sheen.
            rub=f.node('MixRGB',92,953)
            f.put(rub.inputs[0],spot)
            f.put(rub.inputs[1],color)
            rub.inputs[2].default_value=shared._rgba('A59D8F')
            color=rub.outputs[0]
            phase=f.attr('phase',-1580,-466)
            ribs=f.attr('rib',-1170,-706)
            angle=f.math('MULTIPLY_ADD',-1300,-466,phase,tau,
                         f.math('MULTIPLY',-1520,-136,mm,1.35))
            wave=f.math('SINE',-1050,-448,angle)
            corr=f.math('MULTIPLY',-774,-472,ribs,wave)
            ridges=f.math('MULTIPLY_ADD',-493,-368,corr,.69,mm)
            rough=f.math('MULTIPLY_ADD',84,203,corr,-.039,gloss)
            normal=f.bump(408,-290,ridges,RIB_RELIEF,.76,micro)
        else:
            rough=f.math('ADD',-477,244,spec,-.024)
            normal=f.bump(401,-227,mm,.000082,.72,micro)
        f.base(Base_Color=color,Roughness=rough,IOR=1.533,Metallic=0.,
               Specular_IOR_Level=specular,Normal=normal,Coat_Weight=coat,
               Sheen_Weight=.025,Sheen_Tint=(.31,.30,.28,1.),Sheen_Roughness=.39,
               Coat_Roughness=.265,Coat_IOR=1.47,Coat_Normal=normal)


def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-12)


def fall(x):
    return np.exp(-x*x)


def ease(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)


def child(obj,name):
    return next(o for o in obj.children if o.name.endswith('.'+name))


def erase(obs):
    if not obs:return
    data=set(o.data for o in obs if o.data)
    bpy.data.batch_remove(ids=tuple(obs))
    bpy.data.batch_remove(ids=tuple(d for d in data if not d.users))


def surface(rows,columns,closed=True,caps=True,loop=False):
    quads=[(i*columns+j,i*columns+(j+1)%columns,
            ((i+1)%rows)*columns+(j+1)%columns,((i+1)%rows)*columns+j)
           for i in range(rows if loop else rows-1)
           for j in range(columns if closed else columns-1)]
    if closed and caps and not loop:
        start=columns*(rows-1)
        quads.extend([tuple(reversed(range(columns))),tuple(range(start,start+columns))])
    return quads


def skin(k,pivot,name,coords,material,old=None,attrs=None,closed=True,caps=True,loop=False):
    """Sweep with ring order counterclockwise looking down the shaft to root."""
    nr,nc,_=coords.shape
    verts=(coords.reshape(-1,3)*.001).tolist()
    faces=surface(nr,nc,closed,caps,loop)
    if name.startswith('Gusset '):
        # Paired edges of a folded gusset give a concave closing profile.
        # Bridge them pairwise so the thin end never spans its own valley.
        del faces[-2:]
        for j in range(nc//2-1):
            end=(j,j+1,nc-j-2,nc-j-1)
            faces.append(end[::-1])
            faces.append(tuple(i+(nr-1)*nc for i in end))
    if old:
        o=old
        data=o.data
        data.clear_geometry()
        data.from_pydata(verts,[],faces,shade_flat=False)
        data.materials.clear()
        data.materials.append(material)
        data.update()
        o.name=o.data.name=PREFIX+'.'+name
    else:
        o=k.mesh(name,verts,faces,material,pivot,smooth=True)
    if attrs is not None:
        attr=o.data.attributes.new('GLOVE_relaxed','FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',np.ascontiguousarray(coords.reshape(-1)*.001,dtype='f'))
        for field,values in attrs.items():
            a=o.data.attributes.new('GLOVE_'+field,'FLOAT','POINT')
            a.data.foreach_set('value',np.ascontiguousarray(values.reshape(-1),dtype='f'))
    return o


def shape(o,name,coords):
    if not o.data.shape_keys:o.shape_key_add(name='Basis')
    sk=o.shape_key_add(name=name,from_mix=False)
    sk.data.foreach_set('co',np.ascontiguousarray(.001*coords.reshape(-1),dtype='f'))
    sk.slider_min=-1.
    return sk


def animate(sk,value,g):
    sk.value=float(value)
    sk.keyframe_insert('value',frame=g)


def finger_shape(j,flex=0.,spread=0.):
    """Integrate three phalanges through two smooth bend zones.
    Dorsal rolls need the longest circumference, inner folds the shortest.
    flex and spread are the independent deformations stored on this mesh.
    """
    l,rad,prox,dist,curl,tilt=DIGIT_SIZE[j]
    n=SIDES[j]
    # Crowded samples on the double curvature of the pad and on joint rolls.
    ss=np.linspace(0,l-11,SECTIONS[j]-22)
    s=np.r_[ss,l-11+10.998*np.sin(np.linspace(.04,pi/2,22))]
    a=np.arange(n)[None,:]*tau/n
    c,h=np.cos(a),np.sin(a)
    if not j:
        t0,t1,t2=np.array(curl)+np.array((-4.,6.5,9.))*flex
        tilt+=3.9*spread
    else:
        t0,t1,t2=np.array(curl)+np.array((2.2,5.,7.5))*flex
        tilt+=.7*spread
    # The large inside radius needed by a curled pressure glove prevents a
    # sharp hinge from turning the near half of its cross section inside out.
    w=6.3 if not j else 12.
    turn1=(1.+np.tanh((s-prox)/w))*.5
    turn2=(1.+np.tanh((s-dist)/(w*.82)))*.5
    az=np.radians(t0+(t1-t0)*turn1+(t2-t1)*turn2+1.6*np.sin(5*s/l-.4))
    lat=np.radians(tilt-.95*np.cos(s*pi/l)+.55*turn1)
    ca,sa,ct,st=np.cos(az),np.sin(az),np.cos(lat),np.sin(lat)
    tangent=np.stack((-sa*ct,-ca*ct,st),axis=-1)
    steps=.5*(tangent[1:]+tangent[:-1])*np.diff(s)[:,None]
    spine=np.vstack((np.zeros((1,3)),np.cumsum(steps,axis=0)))
    back=np.stack((ca,-sa,np.zeros_like(ca)),axis=-1)
    up=np.cross(tangent,back)
    s=s[:,None]
    # Toe is a continuous, nearly spherical rubber dome with a flatter pad.
    # Blend into a tipped, slightly rectangular shank. Slightly rolled parting
    # lines migrate around the sides between flexure beads.
    u=s/l
    cap=1.-np.sqrt(np.maximum(.00004,1.-np.clip(1-(l-s)/10.3,0.,1.)**2))
    tip=ease((u-.78)/.13)
    tipround=1.-cap
    shaft=rad*(1.+.15*fall(u/.215)-.086*u-.033*tip)
    # The articulated part is narrower above the middle knuckle.
    # A small bias of the crown makes a shoulder on the thumb side.
    shaft=shaft-.52*fall((u-.615)/.092)-.33*tip
    high=.5+.5*c
    back_panel=np.maximum(c,0.)**1.75
    r1=(s-prox)+1.39*h+1.26*c+.49*np.sin(3*a+j)+.64*h*c
    r2=(s-dist)-1.62*h+.84*c+.58*np.cos(2*a-j)
    def bead(r,w):
        crown=fall((r/w)**2)*.57+.43*fall(r/(w*1.2))
        return (crown-.18*fall((r+w*1.28)/1.85)-.22*fall((r-w*1.35)/1.53))
    b1=bead(r1,4.66-.14*j)
    b2=bead(r2,3.75-.08*j)
    # The two raised joints are lobes on the back of each finger. Their
    # heights fall off sharply towards the sides, leaving a round throat.
    relief=.58*high+.71*back_panel
    swell=relief*(b1*(3.71-.23*j)+b2*(2.87-.13*j))
    swell+=high*((.62+.54*h)*fall((r1+1.53)/3.54)
                +(.32-.27*h)*fall((r2-1.4)/2.33))
    # Compression folds on the inside of the glove, leaving the satin
    # outside broad enough to reflect the cabin light in one piece.
    pinch=(1.-high)**1.8
    crease=(.46 if not j else 1.)*pinch*(
        -.87*fall((r1-2.85)/.93)+.58*fall((r1-4.4)/1.1)
        -.69*fall((r1+4.7)/1.2)-.64*fall((r2-2.)/1.05))
    # Shallow pleats collapse at different rates on each flank of the
    # knuckles. Stop them short of the polished centre of either crown.
    out=fall((h-.56)/.43)*high
    inside=fall((h+.52)/.52)*high
    def tuck(x,w):
        return .72*fall((x+w)/(1.2*w))-fall(x/(.68*w))
    lip1=tuck(r1+7.3-2.35*h+.37*np.sin(5*a),1.44)
    lip2=tuck(r1-7.25+3.53*h,1.21)
    lip3=tuck(r2+6.74+3.17*h,1.39)
    lip4=tuck(r2-6.14-2.84*h,1.1)
    crease+=(.69-.20*flex)*lip1*out+(.91+.19*flex)*lip2*inside
    crease+=(.63+.12*flex)*lip3*inside+(.58-.15*flex)*lip4*out
    crease-=.34*fall((r1+9.56-2.*h)/.92)*fall((h-.28)/.37)*high
    crease+=.39*tuck(r2-8.28+.11*np.sin(a*6.)-1.23*h,1.04)*inside
    # Parallel mould witnesses run down the edges of the dorsal panel.
    # They fan into the sealed web and disappear into the tip of the dip.
    pos=c*rad-7.62-1.28*np.sin(6.1*u-.7+j)-.52*h-.24*np.sin(17.1*u+.5)
    lines=(.32*fall((pos+.71)/.52)+.245*fall((pos-.68)/.49)
           -.13*fall((pos-.10)/.51))*(1.-ease((u-.800)/.092))
    # Faint interrupted flash, burnished down at the folds.
    lines*=(1.-.52*fall((s-dist+2.5)/5.))*(1.-.41*fall((s-prox-1.5)/4.))
    lines*=.84+.13*np.sin(1.1*s)+.11*np.cos(1.81*s+a*3.)
    # Off-centre hollow running into the dorsal joint rises and a flatter
    # nail bed. Very shallow in the stiff black moulding.
    indent=(-.41*fall((s-prox-8.-1.9*h)/2.1)*np.maximum(c,0.)**2
            -.21*fall((s-dist+6.+1.8*h)/1.6)*np.maximum(c,0.)**2)
    # The last 18 mm have a thicker, finely stippled coat. The dip
    # leaves an uneven rim, rubbed nearly flush on the pressure side.
    rim=s-l+18.7-1.45*c-.66*h-.89*np.cos(3*a+j)+.23*np.sin(7*a+1.7)
    last=ease((rim+.1)/1.38)
    edge=(.824*fall((rim-.89)/.838)-.357*fall((rim+.41)/.72)
          +.14*fall((rim-2.72)/.85))*(.32+.68*high)
    pad_flat=.59*fall((u-.875)/.068)*fall((h-.17)/.42)*high**4
    lumps=(.116*np.sin(3*a+6.9*u+j)+.088*np.cos(5*a-13.72*u)
           +.054*np.cos(8*a+26.4*u-.82*j))*(1.-tip*.85)
    rr=shaft*(.85+.15*ease(s/10.))+swell+crease+lines+lumps+indent-pad_flat+edge+.25*last
    # Two tension lines lead into the web from the stressed rubber. A
    # faint broad hollow under the lower one pulls as the finger folds.
    seam=h+.19+.125*np.sin(12*u+j+.4)
    rr+=back_panel*fall((u-.21)/.156)*(
        .28*fall((seam+.26)/.093)-(.16+.09*flex)*fall((seam+.12)/.11)
        +.25*fall((seam-.57)/.15)-.22*fall((seam-.73)/.092))
    rr+=(.27-.13*flex)*back_panel*tuck(s-13.1+4.3*h-1.18*np.cos(4.*a),2.7)
    rr-=.17*high*fall((h-.39)/.26)*fall((s-22.-5.6*h)/2.25)
    # Soft finger pad displaced slightly to the palmar side, rounded nail bed.
    sq=1.+.031*(1.-np.cos(4*a))*(1.-tip*.83)
    x=(rr*sq*(1.-.039*high**5*tip))*c*tipround-.65*tip
    z=(rr*sq*(.925-.055*fall(u/.25)+.031*tip)-.29*swell)*h*tipround
    if j==0:
        # The inner lip lies against the gusset in the closed posture.
        z+=.32*fall((s-9.)/5.2)*np.minimum(0.,h)**4
    coords=spine[:,None,:]+x[:,:,None]*back[:,None,:]+z[:,:,None]*up[:,None,:]
    # Seat the cut ends of the four fingers deep inside the gauntlet.
    # The web moves with the same deformation at each seam.
    coords[:,:,1]+=6.3*(1.-ease(s/15.))
    # Compress the embedded knuckle roots into the ellipse under the tape.
    root=np.array([PIVOT_X[j]-5.9,(36.,12.,-13.,-36.)[j]-.45])
    xz=coords[:,:,[0,2]]+root
    distance=np.linalg.norm(xz/np.array([28.4,50.4]),axis=-1,keepdims=True)
    excess=distance-.963
    squeeze=(excess+np.sqrt(excess*excess+.0012))*.5
    blend=ease((coords[:,:,1:2]+15.)/14.)*(1.-ease((s-15.)/9.))[:,:,None]
    coords[:,:,[0,2]]-=xz*blend*squeeze/np.maximum(distance,.01)
    # Feed the shader relaxed material distances, never world coordinates.
    # The close-spaced corrugations compress and turn with the finger.
    rub=np.clip(.84*high*(b1+.88*b2),0.,1.)
    if j<2:
        rub+=.93*ease((u-.747)/.233)*(.65+.35*tipround*(1.-2.*high))
    ribs=ease((u-.029)/.131)*(1.-ease((rim+3.)/3.4))
    ribs=ribs*(.54+.46*high)*(1.-.78*np.clip(b1+b2,0.,1.))
    # Two burnished rubs across the raised ribs, a grey mark along the
    # mould split and the chalkier border around the flexing toe.
    swipe=fall((u-.256+.089*h)/.062)*fall((h+.032)/.276)*high
    swipe+=fall((u-.529-.062*h)/.047)*fall((h-.14)/.25)*high
    ribs*=1.-.80*swipe
    rub+=.69*swipe+.45*lines+.19*high*fall((rim-1.)/1.7)
    bloom=.32*swipe+.21*high*(b1+b2)+.15*fall((pos-.12)/1.56)*(1.-last)
    bloom+=.357*last+.39*fall((rim-.85)/.83)+.12*(out+inside)*fall((r1-5.)/2.7)
    joint=fall((u-.198-.055*h)/.187)*high
    # A few paired scuffs from sliding past the bezel. The trace follows
    # the raised part of the moulding, fading where it dips into a fold.
    def graze(d,k,length,slant,width):
        line=s-l+d+slant*(h-k)+.093*np.sin(11.*a+1.5*j)
        return fall(line/width)*fall((h-k)/length)*back_panel
    scrub=(.57*graze(11.6,-.19,.39,4.72,.329)
           +.34*graze(10.4,-.22,.19,4.19,.36)
           +.41*graze(15.9,.31,.16,-2.44,.45)
           +.22*graze(33.1,.08,.21,-7.26,.38)
           +.27*graze(56.4,-.33,.25,6.44,.42)
           +.29*graze(55.8,-.27,.138,5.81,.51))
    # The inboard edge scuffs along an instrument skirt. Grey transfer
    # on the index only. The raised ribs lose polish on their crowns.
    scrub+=.049*last*fall((s-l+12.)/3.86)
    if j==0:
        scrape=(.65*graze(8.42,.42,.24,-6.54,.58)
                +.41*graze(7.36,.36,.12,-5.66,.41)
                +.81*graze(13.95,-.37,.29,11.9,.54)
                +.47*graze(40.81,.38,.145,17.5,.43)
                +.26*graze(42.1,.4,.177,16.8,.43))
        path=h-.16-.031*(s-25.)-.035*np.sin(s*.49)
        drag=fall(path/.081)*fall((s-26.)/6.7)*back_panel
        drag+=.59*fall((path+.128)/.057)*fall((s-22.)/2.6)*back_panel
        ribs*=1.-.66*drag
        scrub=(1.16*last+.63*(1.-last))*scrub+scrape
        scrub+=.28*drag*(.68+.23*np.sin(5.31*s)+.22*np.sin(1.44*s))
        bloom+=.27*fall((h-.21)/.18)*fall((s-33.)/3.86)*back_panel
    else:
        scrub*=.45
    phase=(s+.67*h+.285*np.sin(2*a+u*4.5)+.152*np.cos(a-20*u)
           +.087*np.cos(15.*u+1.65*h)+.028*np.sin(s*.982-a*3.))/RIB_PITCH
    return coords,dict(wear=np.clip(rub,0.,1.),rib=ribs,phase=phase,
                       bloom=bloom,joint=joint,scrub=scrub)


def cubic(t,table):
    n=len(table)
    i=(np.searchsorted(table[:,0],t)-1).clip(0,n-2)
    p,q,r,s=[table[np.clip(i+j,0,n-1)] for j in (-1,0,1,2)]
    t=np.asarray(t)[...,None]
    u=(t-q[...,:1])/(r[...,:1]-q[...,:1])
    a=(r-p)*(r[...,:1]-q[...,:1])/(r[...,:1]-p[...,:1])
    b=(s-q)*(r[...,:1]-q[...,:1])/(s[...,:1]-q[...,:1])
    return q+u*(a+u*(3*(r-q)-2*a-b+u*(2*(q-r)+a+b)))


def back_of_hand(y,a,clearance=0.):
    """A common surface for mould, tape and its stitches. a=0 is dorsal."""
    rows=cubic(y,PALM_SECTIONS)
    _,x,w,z,h=np.moveaxis(rows,-1,0)
    C,S=np.cos(a),np.sin(a)
    # Asymmetric pinch into the narrow restraint, underload between tendons.
    u=(y-101.)/30.
    f=1.1*np.sin(4*a+3.7*u+.55*np.sin(11*a))+.47*np.cos(7*a-3.4*u)
    f+=.54*np.cos(9*a+u*4.3)+.25*np.sin(17*a+8*u)
    f+=.45*np.sin(16*u+8*a+2.68*np.sin(5*a+4*u))
    fold=f*fall((y-115.)/24.)*ease((169.-y)/19.)
    fold-=1.25*fall((y-134.-1.5*np.sin(a*7.))/2.3)
    fold+=1.3*fall((y-131.-1.3*np.cos(a*4.))/3.4)
    fold+=.75*fall((y-155.)/8.)*np.cos((z+h*S-10.)*.253)*np.maximum(C,0.)
    # Rubber drawn diagonally under the heel of the strap.
    channel=y-115.-13.7*S-2.5*np.cos(5.*a)
    fold+=fall(welt(a,.28)/.53)*(
        1.31*fall((channel-3.8)/4.82)-1.66*fall(channel/2.47)
        +.47*fall((channel+4.7)/2.62))
    fold-=.82*fall(welt(a,.57)/.39)*fall((y-102.+5.3*S)/2.11)
    r=fold+clearance
    return np.stack(np.broadcast_arrays(x+(w+r)*C,-y,z+(h+r)*S),axis=-1)


def palm(k,hand):
    old=child(hand,'Palm')
    y=np.linspace(86.,169.,PALM_GRID[0])[:,None]
    a=np.arange(PALM_GRID[1])[None,:]*tau/PALM_GRID[1]
    xyz=back_of_hand(y,a)
    bloom=.31*fall((y-132.-2.*np.sin(4.*a))/4.7)*fall(welt(a,.419)/.44)
    bloom+=.17*fall((y-100.-np.cos(a*5.3))/3.9)*fall(welt(a,.272)/.61)
    o=skin(k,hand,'Palm',xyz,mat('Hand bladder'),old,dict(bloom=bloom))
    # The back tightens behind the web as the finger straightens.
    shape1=xyz.copy()
    shape1[:,:,0]+=.86*fall((y-118.)/17.)*np.sin(a*4.+1.)*np.maximum(0.,np.cos(a))
    shape1[:,:,0]-=.63*fall((y-116.-12.6*np.sin(a))/4.9)*fall(welt(a,.447)/.46)
    return shape(o,'Pull through palm',shape1)


def at_ring(digit,t,angle):
    """Interpolated surface and both deformation fields on a digit."""
    obj,xyz,fx,sx,_,_=digit
    s=np.linspace(0.,np.linalg.norm(xyz[-23].mean(0)),len(xyz)-22)
    v=t*(len(s)-1)/s[-1]
    i=v.astype(int)
    a=angle*xyz.shape[1]/tau
    j=np.floor(a).astype(int)
    def sample(points):
        r=j%xyz.shape[1]
        q=(j+1)%xyz.shape[1]
        p0=points[i,r]*(1-(a-j)[:,None])+points[i,q]*(a-j)[:,None]
        p1=points[i+1,r]*(1-(a-j)[:,None])+points[i+1,q]*(a-j)[:,None]
        return p0+(p1-p0)*(v-i)[:,None]
    return (1000.*np.array(obj.parent.location)+sample(xyz),sample(fx),sample(sx))


def web_shape(upper,lower,j):
    """Concave diamond gussets. Dress each lip over the seam into the finger.
    They run all the way into the webbing. The roll under the front lip is
    made of the same coated textile, about 1 mm thick.
    """
    u=np.linspace(0.,1.,WEB_GRID[0])
    v=np.linspace(0.,1.,WEB_GRID[1])
    # Position along each finger. The back end goes under the tape.
    t=.35+(WEB_END[j]-.35)*u
    a=.58+.24*u+.06*np.sin(6*u+j)
    up=at_ring(upper,t,-a)
    lo=at_ring(lower,t,a+.056)
    mix=v[None,:,None]
    xyz=lo[0][:,None,:]*(1.-mix)+up[0][:,None,:]*mix
    vv=v[None,:]
    uu=u[:,None]
    # Recess the valley. A shoe of darker, coarser rubber laps the joint.
    xyz[:,:,0]+=.49-2.17*np.sin(pi*vv)**2+.17*np.sin(uu*16.+vv*12.)
    xyz[:,:,0]+=.64*(fall((vv-.146)/.09)+fall((vv-.855)/.086))
    xyz[:,:,0]-=.98*ease((uu-.87)/.13)
    xyz[:,:,0]+=.13*np.sin(uu*74.+.9*j+2.3*vv)
    xyz[:,:,0]+=(1.-uu)**2*(1.8-.44*j)*ease(uu*6.)
    xyz[:,:,1]+=3.3*np.sin(pi*vv)*uu**2
    xyz[:,:,2]+=.34*np.sin(uu*6.8+1.9*j)
    # Turn the lip in, give the gusset a solid soft throat.
    base_xyz=xyz.copy()
    base_xyz[:,:,0]-=3.45+3.*(1.-uu)
    base_xyz[:,:,1]+=1.3*uu
    # Sweep around each cross section: +Z along dorsal face.
    coords=np.concatenate((xyz,base_xyz[:,::-1,:]),axis=1)
    deltas=[]
    for i in range(4):
        e=up[1+i] if i<2 else lo[i-1]
        fraction=mix if i<2 else 1.-mix
        q=e[:,None,:]*fraction
        deltas.append(np.concatenate((q,q[:,::-1,:]),axis=1))
    return coords,deltas


def knit(k,hand,upper,lower,j,material):
    coords,deltas=web_shape(upper,lower,j)
    o=skin(k,hand,'Gusset '+str(j+1),coords,material)
    motions=[]
    for d,target in zip(deltas,(*upper[-2:],*lower[-2:])):
        sk=shape(o,target.id_data.name[-12:]+'.'+target.name,coords+d)
        motions.append((sk,target))
    # On each seam, tight box stitches caught under the coating. Short
    # elliptical bites with a bulge at the middle and buried tips.
    vec=np.linspace(0.,pi,7)[None,:,None]
    arc=np.stack([np.cos(tau*np.arange(6)/6),np.sin(tau*np.arange(6)/6)],axis=-1)
    def embroidered(surface):
        stitches=[]
        for col in (3,15):
            for r in range(3,42,4):
                P=surface[r,col]
                V=surface[r+3,col+(-1 if col==15 else 1)]-P
                N=np.cross(surface[r,col+1]-surface[r,col-1],V)
                N=unit(N)
                if np.dot(N,[1,0,0])<0.:N=-N
                B=unit(np.cross(V,N))
                bulge=.52+.073*sin(r*.87+.55*col+.67*j)
                center=P+V*vec/pi+(bulge*np.sin(vec)-.13)*N
                hoop=.234*arc[:,0,None]*N+.316*arc[:,1,None]*B
                stitches.append(center[0,:,None,:]+hoop[None,:,:])
        return np.array(stitches)
    stitches=embroidered(coords)
    faces=surface(stitches.shape[1],stitches.shape[2])
    size=stitches.shape[1]*stitches.shape[2]
    faces=[tuple(m+i*size for m in face) for i in range(len(stitches)) for face in faces]
    tack=k.mesh('Sealed stitches '+str(j+1),(.001*stitches.reshape(-1,3)).tolist(),faces,
                mat('Gusset thread'),hand,smooth=True)
    for d,target in zip(deltas,(*upper[-2:],*lower[-2:])):
        sk=shape(tack,target.id_data.name[-12:]+'.'+target.name,embroidered(coords+d))
        motions.append((sk,target))
    return motions


def thumb_web(k,hand,digits,thumb_key,material):
    """Supple saddle over thenar web. Wide at the heel, two pleats thrown
    in the direction of the folded thumb, rolled at the outermost edge.
    """
    u=np.linspace(0.,1.,42)[:,None]
    a=tau*np.arange(32)[None,:]/32.
    c,s=np.cos(a),np.sin(a)
    x=12.-64.*u
    y=-148.-6.*u-3.8*np.sin(pi*u)
    z=31.+7.5*u+.5*np.sin(6.*u)
    fold=1.-.13*fall((u-.38-.06*c)/.057)-.082*fall((u-.57+.06*c)/.04)
    width=19.-8.5*np.sin(pi*u)
    depth=14.8-6.*np.sin(pi*u)
    # Axis -X, first radius points -Y, second +Z.
    xyz=np.stack((x+.5*s,y-width*c*fold,z+depth*s*fold),axis=-1)
    o=skin(k,hand,'Thumb saddle',xyz,material)
    reach=xyz+ease(u)[:,:,None]*np.array([-1.5,.6,1.1])
    sk1=shape(o,'Open web',reach)
    sk2=shape(o,'Thumb side pinch',xyz+((1.-u)*c**2)[:,:,None]*np.array([.4,-.8,.6]))
    return [(sk1,thumb_key),(sk2,digits[0][-1])]


def webs(k,hand,digits,thumb_key):
    m=k.mat('Web cloth','1F2020',.018,.321,noise=1015,bump=.000145)
    k.mat('Gusset thread','515047',.03,.265,noise=1420,bump=.000063)
    bind=[]
    for j in range(WEBS-1):
        bind+=knit(k,hand,digits[j],digits[j+1],j,m)
    bind+=thumb_web(k,hand,digits,thumb_key,m)
    return bind


def fingers(k,hand):
    all_digits=[]
    for j,name in enumerate(DIGITS[:4]):
        pivot=child(hand,name)
        pivot.location.x=.001*PIVOT_X[j]
        old=next(o for o in pivot.children if o.type=='MESH')
        erase([o for o in pivot.children if o!=old])
        xyz,attrs=finger_shape(j)
        o=skin(k,pivot,name+' moulding',xyz,mat('Ribbed rubber'),old,attrs)
        flexed=finger_shape(j,flex=1.)[0]
        tilted=finger_shape(j,spread=1.)[0]
        curl=shape(o,'Tension in folds',flexed)
        tilt=shape(o,'Knuckle drift',tilted)
        all_digits.append((o,xyz,flexed-xyz,tilted-xyz,curl,tilt))
    return all_digits


def thumb(k,hand):
    """The first metacarpal rises out of the heel of the palm. Bent terminal
    phalanx opposes the curled middle finger on the far side of the hand.
    """
    pivot=child(hand,'Thumb')
    old=child(pivot,'Thumb bladder')
    # Integrate the thumb arc. Its bend radius stays larger than the
    # section radius even at the base of the pressure bladder.
    n,m=THUMB_GRID
    s=np.r_[np.linspace(0.,97.,n-20),97.+11.997*np.sin(np.linspace(.06,pi/2,20))]
    az=np.radians(49.-13.*(1.+np.tanh((s-70.)/21.)))
    lat=np.radians(41.-43.*(1.+np.tanh((s-58.)/20.)))
    axis=np.stack((-np.sin(az)*np.cos(lat),-np.cos(az)*np.cos(lat),np.sin(lat)),axis=-1)
    increments=np.diff(s)[:,None]*.5*(axis[1:]+axis[:-1])
    center=np.vstack((np.zeros(3),np.cumsum(increments,axis=0)))+np.array([-4.,-108.,14.])
    bx=unit(np.stack((-np.cos(az),np.sin(az),np.zeros_like(s)),axis=-1))
    bz=np.cross(axis,bx)
    a=np.arange(m)[None,:]*tau/m
    u=s[:,None]
    c,h=np.cos(a),np.sin(a)
    root=fall((u-13.)/24.)
    joint=fall((u-71.+1.13*c+.44*h)/4.6)
    cap=np.sqrt(np.maximum(.00015,1.-np.maximum((u-97.)/12.,0.)**2))
    radius=(14.8-2.9*ease((u-44.)/53.)+10.33*root)
    radius=radius+joint*(1.74-.38*h)+.144*np.sin(4.*a+.16*u)+.106*np.sin(9.*a-.23*u)
    radius+=.183*fall((c-.26)/.051)*(1.-ease((u-83.)/15.))
    x=cap*radius*c
    z=cap*(radius+.98*fall((u-33.)/41.))*h
    xyz=center[:,None,:]+bx[:,None,:]*x[:,:,None]+bz[:,None,:]*z[:,:,None]
    relax=xyz+ease((u-24.)/70.)[:,:,None]*np.array([-2.8,.65,3.8])
    attrs=dict(wear=(.57-.37*h)*ease((u-76.)/25.),phase=u+.45*np.cos(2.*a),
               rib=ease((u-31.)/20.)*(1.-ease((u-85.)/17.))*(.67+.19*c-.34*joint))
    o=skin(k,pivot,'Opposed thumb',xyz,mat('Ribbed rubber'),old,attrs)
    return shape(o,'Thumb loosens',relax)


def plate_travel():
    """Sample the spring between the exact same knots as base.key_dsky.
    An isolated disposable curve gets Blender's Bezier handles on subframes.
    Nothing in this package points into DSKY or moves a cap.
    """
    tmp=bpy.data.objects.new('GLOVE_Spring gauge',None)
    for dt,y in [(-2,0.),(-1,.00065),(0,base.THROW),(1,base.THROW),(3,0.)]:
        tmp.location.y=-.00665+y
        tmp.keyframe_insert('location',index=1,frame=dt)
    act=tmp.animation_data.action
    curve=act.fcurves[0]
    out={i/SUBSTEPS:curve.evaluate(i/SUBSTEPS)+.00665
         for i in range(-2*SUBSTEPS,3*SUBSTEPS+1)}
    bpy.data.objects.remove(tmp)
    bpy.data.actions.remove(act)
    return out


def beats(g):
    return min(((key,g-t,i) for i,(key,t) in enumerate(STROKES)),key=lambda p:abs(p[1]))


def passage(g):
    """Return index target on the instrument, plus amount of lift.
    Finish the return of a cap before the lateral move starts.
    """
    if g<=STROKES[0][1]-2:
        v=base.smooth((g-233)/19.)
        w=sin(pi*v)
        return (base.index_target(g)+D@Vector((-.004*w,.019*(1.-v)-.014*w,-.002*w-.024*(1.-v))),1.-v)
    if g>=STROKES[-1][1]+3:
        # Release normally first. From the second lens a glancing ray
        # can then pick up the departing pad at the bottom right edge.
        reach=base.smooth((g-327)/10.1)
        down=base.smooth((g-337.12)/13.65)
        draw=base.smooth((g-334.35)/16.65)
        off=base.smooth((g-337.5)/13.)
        normal=.162*reach-.118*off
        # Finish the small recoil while backing away. In the second lens
        # the tip itself is below frame and only the filter can see it.
        curl=-.0091*base.smooth((g-328.)/5.8)+.0189*base.smooth((g-331.69)/5.56)
        delta=Vector((.15*draw,-normal,curl-.143*down))
        return (base.key_point(STROKES[-1][0])+D@delta,reach*(1.-.77*down))
    for i,((a,t),(b,s)) in enumerate(zip(STROKES,STROKES[1:])):
        if t+3<g<s-2:
            u=(g-t-3)/(s-t-5)
            h=sin(pi*u)
            v=base.smooth((u-.042)/.916)
            v+= (.012,-.028,.013,-.051)[i]*sin(pi*v)
            # An asymmetric recovery in depth, small knuckle-led arcs in-plane.
            up=(h**1.44)*LIFTS[i]*(1.+.106*sin(2*pi*u))
            x,z=base.KEY_XZ[a]
            X,Z=base.KEY_XZ[b]
            dz=(-5.56,-5.33,-8.41,-7.18)[i]*sin(pi*v)
            # A little steering on the return, strongest between NOUN and
            # 9. The motion dies away before the rubber touches the face.
            dx=(.82,-1.1,1.35,-1.16)[i]*sin(2*pi*u)*h*h
            return base.face(x+(X-x)*v+dx*.001,base.KEY_FACE-up*.001,z+(Z-z)*v+dz*.001),h
    raise ValueError(g)


def articulation(g):
    """Pressure & recovery. The wrist turns a little behind the fingertip."""
    key,d,i=beats(g)
    # The elastic skin takes up, stays flat through bottom dead centre
    # and recovers a fraction of a frame behind the returning spring.
    if d<0.:
        u=base.smooth(1.+.5*d)
        load=u+(.075,.051,.096,.058,.083)[i]*sin(pi*u)
    else:
        u=base.smooth((3.-d)*.5)
        load=u+(.13,.105,.16,.09,.174)[i]*sin(pi*u)
    if -2.<=d<=3.:
        h=0.
    else:
        _,h=passage(g)
    lean=np.array(GESTURES[0][1:])
    for (a,*first),(b,*end) in zip(GESTURES,GESTURES[1:]):
        # Turn during the sweep, then ease into a brace. Do not roll the
        # actual contact patch across a letter once the switch is bottomed.
        v=base.smooth((g-a-2.2)/(b-a-3.8))
        lean=np.array(first)+v*(np.array(end)-first)
        if g<=b:break
    side,pitch,roll=lean
    side+=.84*h*sin(g*.42+.1)
    pitch-=h*(1.15+.53*sin(g*.62))
    roll+=2.9*h*cos(g*.32+.2)
    # A minute roll through the braced wrist as the spring bottoms.
    follow=exp(-((d-1.4)/2.75)**2)
    side+=(.47,-.41,.69,.48,.32)[i]*follow
    pitch+=.238*follow
    roll+=(.74,-.45,.85,.67,.45)[i]*follow
    # Decaying wrist vibration. Re-solve the surface after rotation so
    # the contact absorbs it. About .35 mm of free play at the wrist.
    shake=(.47+.53*h)*(1.-.73*load)
    wave=1.79*g+.33*sin(.61*g)
    side+=shake*(.074*sin(wave)+.029*cos(2.21*g))
    pitch+=.062*shake*cos(wave+.63)
    roll+=shake*.143*sin(1.52*g-.39)
    # A downstroke takes up slack. Lag at the other knuckles is keyed
    # separately from the pointing finger.
    arch=.47*load-.86*h+.125*sin(.21*g+.53)*h
    arch+=.071*exp(-((d-1.12)/1.7)**2)*sin(1.48*d)
    splay= .47*h*cos(.262*g+1.5)+(.1,-.09,-.26,.17,-.15)[i]*(1.-h)
    m=(Quaternion((0,0,1),pi+radians(side)) @ Quaternion((1,0,0),-radians(pitch))
        @ Quaternion((0,1,0),-radians(roll))).to_matrix()
    return m,arch,splay,load,h


def support(xyz,rotation,origin):
    """Find the patch by distance along the actual cap normal.
    A soft centroid keeps it stable when a different triangle touches.
    """
    a=(xyz.reshape(-1,3)+origin)@np.array(rotation).T
    edge=a[:,1].max()
    center=np.average(a,axis=0,weights=np.exp((a[:,1]-edge)/.29))
    center[1]=edge
    return a-center,center


def compress(digit):
    """A thin pressure bladder gives 1.2 to 1.5 mm and goes locally flat.
    Different postures bear on different patches of the moulding.
    """
    o,xyz,flex,spread,*_=digit
    origin=1000.*np.array(o.parent.location)
    shapes=[]
    for i,(label,g) in enumerate(STROKES):
        m,a,b,_,_=articulation(g)
        pts,_=support(xyz+a*flex+b*spread,m,origin)
        shift=np.zeros_like(pts)
        high=pts[:,1]+PAD_GIVE*IMPULSE[i]
        shift[:,1]=-np.maximum(high,0.)-.25*np.maximum(.25-np.abs(high),0.)**2/.25
        radial=pts[:,[0,2]]
        length=np.linalg.norm(radial,axis=1)
        bulge=.37*fall((length-5.9)/2.62)*fall((high+.57)/1.84)
        # Return the displaced rubber to the sides. Small buckles run
        # obliquely where the cap is thickest and stop short of the patch.
        flank=unit(radial)
        u=pts[:,1]+11.86+1.79*flank[:,1]-.55*flank[:,0]
        side=.52+.48*flank[:,1]
        ripple=(.37*fall((u-1.14)/1.83)-.31*fall((u+1.28)/1.16))
        bulge+=IMPULSE[i]*(.57+.43*side)*ripple*fall((length-9.34)/2.6)
        shift[:,[0,2]]=flank*bulge[:,None]
        offset=(shift@np.array(m)).reshape(xyz.shape)
        sk=shape(o,'Pad bears on '+label,xyz+offset)
        shapes.append((sk,offset[-SUPPORT_RINGS:]))
    return shapes


def performance(hand,digits,thumb_key,bind,pull):
    probe=plate_travel()
    pads=compress(digits[0])
    o,xyz,flex,spread,curl,splay=digits[0]
    offset=1000*np.array(o.parent.location)
    # Sample the support at every frame of travel and shutter subframes
    # on the cap. Curves outside a shot hold their endpoint values.
    for g0 in MOTION_FRAMES:
        dense=-3<=beats(g0)[1]<=3
        for step in range(SUBSTEPS if dense else 1):
            frac=step/SUBSTEPS
            g=g0+frac
            key,d,i=beats(g)
            m,a,b,pressure,h=articulation(g)
            subset=slice(-SUPPORT_RINGS,None)
            disp=xyz[subset]+a*flex[subset]+b*spread[subset]
            _,center=support(disp,m,offset)
            if -2<=d<=3:
                target=base.key_point(key,travel=probe[d])
            else:
                target,_=passage(g)
            if pressure:
                # Retain the lateral centroid of the rolling finger. Pin
                # normal distance using the final, compressed surface.
                pressed=disp+pressure*pads[i][1]
                center[1]=np.max((pressed.reshape(-1,3)+offset)@np.array(m[1]))
            hand.location=target-Q@Vector(center*.001)
            hand.keyframe_insert('location',frame=g)
            base._rotkey(hand,Q@m.to_quaternion(),g)
            animate(curl,a,g)
            animate(splay,b,g)
            if -3<=d<=4:
                animate(pads[i][0],pressure,g)
            if not frac:
                for j,(_,_,_,_,bend,part) in enumerate(digits[1:]):
                    k=g-.56-.62*j
                    _,dd,idx=beats(k)
                    clench=IMPULSE[idx]*exp(-((dd-.61)/(2.77+.36*j))**2)
                    relax=exp(-((dd-5.31)/(1.75+.31*j))**2)
                    animate(bend,.72*clench+.258*sin(.218*k+1.6*j)-.17*relax-.22,g)
                    animate(part,.39*cos(.29*k+j)-.24*clench+.113*relax,g)
                animate(thumb_key,.24+.44*h+.22*cos(.24*g)-.21*pressure,g)
                animate(pull,.58*pressure-.38*h+.19*sin(g*.19),g)
            for sk,source in bind:
                if not frac or source in digits[0][-2:]:
                    animate(sk,source.value,g)
    for keys in {o.id_data for o,_ in bind}:
        base._linear(keys)
    for x in [hand,*[d[0].data.shape_keys for d in digits],child(hand,'Thumb').children[0].data.shape_keys]:
        base._linear(x)


def nylon_graph(m):
    """Doubled warp with a finer pick over it. All distances in the
    GLOVE_loom field are in millimetres on the curved, tensioned tape."""
    f=Finish(m)
    c=f.attr('loom',-1810,120,'Vector')
    sep=f.node('SeparateXYZ',-1540,400,Vector=c)
    grain=f.noise(c,-1480,-61,1.98,2.,.55)
    slub=f.noise(c,-1490,-466,.39,2.5,.62)
    u,v=sep.outputs['X'],sep.outputs['Y']
    u=f.math('MULTIPLY_ADD',-1330,684,slub,.29,u)
    x=f.math('MULTIPLY',-1160,411,u,tau/.568)
    y=f.math('MULTIPLY',-1160,200,v,tau/.495)
    pitch=f.math('MULTIPLY',-1141,-133,u,tau/1.136)
    pair=f.math('COSINE',-920,-127,pitch)
    warp=f.math('SINE',-970,405,x)
    weft=f.math('COSINE',-970,180,y)
    twist=f.math('MULTIPLY',-741,10,pair,weft)
    cord=f.math('MULTIPLY_ADD',-530,32,pair,.64,twist)
    h=f.math('MULTIPLY_ADD',-452,346,warp,.48,cord)
    stitch=f.math('MULTIPLY_ADD',-166,364,grain,.85,h)
    n=f.bump(270,-20,stitch,.000086,.75)
    weight=f.math('MULTIPLY_ADD',-646,673,slub,1.45,-.34)
    strand=f.math('MULTIPLY_ADD',-402,693,h,.57,weight)
    tint=f.tint(-205,659,strand,'060708','343536')
    rough=f.math('MULTIPLY_ADD',265,320,strand,-.172,.652)
    f.base(Base_Color=tint,Roughness=rough,IOR=1.51,Normal=n,Sheen_Weight=.123,
           Sheen_Tint=shared._rgba('5E605D'),Sheen_Roughness=.51)


def tape_surface(a,w,outer=1.48):
    # w is signed distance across the tape. Two worn dips in the front edge.
    dips=fall((a-.957)/.134)+.68*fall((a+.665)/.109)
    y=TAPE_CENTRE-w+1.05*np.sin(2.44*a-.28)-1.34*dips*ease((-w-2.)/4.)
    y+=.22*np.sin(12.*a+1.43)+.09*np.sin(34.7*a+2.31)
    clearance=outer+.19*np.cos(7.7*a+.29)+.14*np.sin(19.*a)
    clearance+=.67*fall((a-.84)/.19)*ease(-w/7.)
    clearance+=.29*np.cos(12.1*a+.22*w)*ease((np.abs(w)-2.)/5.)
    clearance+=.45*fall((a-1.19)/.081)*ease(-w/7.)
    clearance+=.57*fall((a-.21)/.46)
    clearance-=4.9*(ease((a-1.52)/.42)+ease((-a-1.92)/.61))
    return back_of_hand(y,a,clearance)


def loom_attr(o,coords):
    attr=o.data.attributes.new('GLOVE_loom','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.ascontiguousarray(coords.reshape(-1),dtype='f'))


def band(k,hand):
    old=child(hand,'Webbing')
    erase([o for o in hand.children if any('.'+n in o.name for n in ('Strap edge','Box tack'))])
    m=mat('Woven strap')
    nylon_graph(m)
    a=np.linspace(-2.5,1.94,BAND_SAMPLES)[:,None]
    section=[(-7.,.67),(-6.94,1.13),(-6.56,1.48)]
    section.extend((w,1.45+.14*cos(w*pi/7.)+.24*exp(-((abs(w)-6.)/.42)**2)
                    +.099*cos(tau*w/1.136))
                   for w in np.linspace(-6.18,6.18,31))
    section+=[(6.54,1.46),(6.88,1.21),(7.,.64),(6.81,.025),(6.33,-.21),(0.,-.27),
              (-6.38,-.23),(-6.81,.12)]
    w,r=np.array(section).T
    xyz=tape_surface(a,w,r)
    o=skin(k,hand,'Tension band',xyz,m,old)
    distance=np.cumsum(np.linalg.norm(np.gradient(xyz[:,18],axis=0),axis=1))
    coord=np.stack(np.broadcast_arrays(w,distance[:,None],r),axis=-1)
    loom_attr(o,coord)
    # The forward edge has a touch of the pale blue backing in two places.
    facing=k.mat('Edge underfelt','627F88',0,.76,noise=1490,bump=.000163)
    for i,(angle,width) in enumerate(((.965,.393),(-.66,.204))):
        a=np.linspace(angle-width/2,angle+width/2,44)[:,None]
        t=np.linspace(0.,1.,44)[:,None]
        u=-np.arange(10)[None,:]*tau/10
        scallop=(1.54+.25*np.sin(10.*t)+.12*np.sin(t*42.))*(np.sin(pi*t)**.47)
        w=-6.46-(1.+np.sin(u))*scallop
        coords=tape_surface(a,w,.53+.49*np.cos(u)+.13*np.sin(22.*t))
        skin(k,hand,'Bound notch '+str(i+1),coords,facing)
    selvedge=k.mat('Twill edge','181A1A',0,.47,noise=1960,bump=.000088)
    for w in (-6.42,6.42):
        a=np.linspace(-2.42,1.89,BAND_SAMPLES)
        path=tape_surface(a,w,1.61+.083*np.cos(a*56.+w))
        k.tube('Selvedge',.001*path,.000337,selvedge,hand)
    saddle_stitch(k,hand)
    bound_edges(k,hand)
    buckle(k,hand)


def saddle_stitch(k,hand):
    """Four groups of crosswise locks, in two the yarn lies ironed flat."""
    thread=k.mat('Tacking cord','48453F',.018,.455,noise=2100,bump=.000064)
    rng=np.random.default_rng(SEED)
    for j,at in enumerate(BOX_TACKS[:TACKS]):
        stitches=[]
        for q in (-1,1):
            for p in range(5):
                start=-5.52+2.24*p+rng.uniform(-.14,.12)
                length=1.94+rng.uniform(-.06,.12)
                t=np.linspace(0.,1.,8)[:,None]
                ang=-tau*np.arange(6)[None,:]/6
                a=at+.0035*t+q*.008+.0048*np.sin(ang)
                w=start+t*length
                arch=.61+.284*np.cos(ang)
                if j in (0,2):arch=.492+.186*np.cos(ang)
                s=tape_surface(a,w,1.33+arch*(.32+.68*np.sin(t*pi))-.134*(1.-np.sin(t*pi)))
                stitches.append(s)
        faces=surface(8,6)
        faces=[tuple(i*48+v for v in f) for i in range(len(stitches)) for f in faces]
        k.mesh('Box tack '+str(j+1),(.001*np.array(stitches).reshape(-1,3)).tolist(),
               faces,thread,hand,smooth=True)


def bound_edges(k,hand):
    """Folded edge of the band. Short, slightly skewed bites cross the
    binding cord. One snag leaves a loop on the index side of the buckle."""
    thread=k.mat('Bound yarn','34342F',0.,.50,noise=1750,bump=.000063)
    rng=np.random.default_rng(SEED+74)
    t=np.linspace(0.,1.,6)[None,:,None]
    v=np.arange(5)[None,None,:]*tau/5
    for side in (-1,1):
        start=np.linspace(.357+.021*side,1.47,22)[:,None,None]
        start+=rng.uniform(-.004,.004,start.shape)
        a=start+(.036+rng.uniform(-.003,.003,start.shape))*t
        w=side*(5.49+.26*t+.06*np.sin(a*48.))+.21*np.cos(v)
        xyz=tape_surface(a,w,1.27+.59*np.sin(t*pi)+.177*np.sin(v))
        ff=surface(6,5)
        faces=[tuple(i*30+v for v in f) for i in range(len(xyz)) for f in ff]
        k.mesh('Bound edge stitches',(.001*xyz.reshape(-1,3)).tolist(),faces,thread,hand,smooth=True)
    nap=k.mat('Worn end','737066',0,.62)
    for i in range(8):
        t=np.linspace(0.,1.,8)
        a0=rng.choice([.39,.49,.865,1.14,1.26])+rng.uniform(-.017,.025)
        length=.094 if not i else rng.uniform(.018,.05)
        w=-6.48-(1.01 if not i else .58)*np.sin(t*pi)+.17*np.sin(3*pi*t)
        r=1.58+(.96 if not i else rng.uniform(.34,.83))*np.sin(t*pi)
        pts=tape_surface(a0+t*length,w,r)
        k.tube('Drawn yarn',.001*pts,.000107 if not i else .000062,nap,hand,res=0)


def roller(k,par):
    """Shallow crossing cuts, circular burnished margins."""
    nx,na=KNURL
    t=np.linspace(0.,1.,nx)[:,None]
    a=np.arange(na)[None,:]*tau/na
    x=(t-.5)*14.77
    cut=(1.-np.abs(np.cos(6.*a+pi*13*t)*np.cos(6.*a-pi*13*t)))**2.36
    inset=.233*cut*ease((.442-np.abs(t-.5))/.028)
    # Smooth flat wear at the near end where it takes all the tension.
    flat=fall((t-.184-.032*np.sin(5*a))/.102)*np.maximum(-np.cos(a-.15),0.)**4
    inset*=1.-.89*flat
    rim=fall((t-.068)/.015)+fall((t-.923)/.018)
    r=2.41-inset-.27*rim-.15*fall((t-.008)/.017)-.14*fall((t-.992)/.017)
    xyz=np.stack(np.broadcast_arrays(x,-2.18+r*np.cos(a),5.74+r*np.sin(a)),axis=-1)
    # The shoulder beside the strap takes most of the load. Leave grey
    # residue in the rolled grooves and burnish the worn land at one end.
    m=k.mat('Rolled nickel','A19D93',.82,.317)
    f=Finish(m)
    pit=f.attr('cut',-763,420)
    worn=f.attr('polished',-745,704)
    value=f.math('MULTIPLY_ADD',-509,592,worn,-.71,pit)
    tone=f.tint(-163,702,value,'ABA69B','454440')
    rough=f.math('MULTIPLY_ADD',-211,334,value,.204,.295)
    f.base(Base_Color=tone,Roughness=rough)
    skin(k,par,'Knurled tension roller',xyz,m,attrs={
        'cut':np.clip(inset*3.7+.93*rim,0.,1.),'polished':flat})
    scratch=k.mat('Rub on nickel','B7B2A3',.72,.319,noise=440,bump=.000029)
    for t0,span,u in ((.138,.12,2.67),(.145,.053,2.52),(.199,.054,2.56)):
        path=[]
        for i in range(8):
            a=u-.102*i/7+.005*sin(i*7.8)
            t=t0+span*i/7
            path.append(((t-.5)*.01477,-.00218+.00239*cos(a),.00574+.00239*sin(a)))
        k.tube('Scuff',path,.000076,scratch,par,res=0)


def cheek(k,par,m,side):
    """Thin stamped side of the buckle. Rounded ends are drawn out over
    the two pivots. Slight inward swage and a nick along the loaded edge."""
    xs=np.array([-.605,-.571,-.462,-.289,.289,.462,.571,.605])[:,None]
    radius=2.05-np.array([.34,.19,.065,0.,0.,.065,.19,.34])[:,None]
    # In the end elevation wind from the lower right around the upper pin.
    half=np.linspace(0.,pi,13)
    rise=np.linspace(-8.2,8.2,17)[1:-1]
    y=np.r_[np.ones(15),np.cos(half),-np.ones(15),-np.cos(half)][None,:]
    z=np.r_[rise,np.full(13,8.2),-rise,np.full(13,-8.2)][None,:]
    z=z+radius*np.r_[np.zeros(15),np.sin(half),np.zeros(15),-np.sin(half)][None,:]
    w=radius-.265*fall((z-.15)/4.27)+.063*np.sin(.71*z+.32*side)
    n=.172*fall((z+2.08+.33*side)/.69)*np.maximum(0.,-y)
    xyz=np.stack(np.broadcast_arrays(
        xs+side*(7.96-.109*fall((z+1.65)/4.91)),w*y-1.47+n-.09*z/8.2,z-.42),axis=-1)
    o=skin(k,par,'Buckle cheek',xyz,m)
    for face in o.data.polygons[-2:]:face.use_smooth=False


def buckle(k,hand):
    par=child(hand,'Buckle')
    erase(list(par.children))
    c=tape_surface(CLASP_ANGLE,0.,1.47)
    w=unit(tape_surface(CLASP_ANGLE,1.,1.47)-c)
    z=unit(tape_surface(CLASP_ANGLE+.044,0.,1.47)-c)
    n=unit(np.cross(w,z))
    z=unit(np.cross(n,w))
    par.location=c*.001
    par.rotation_mode='QUATERNION'
    par.rotation_quaternion=Matrix((w,-n,z)).transposed().to_quaternion()@Quaternion((0,1,0),.044)
    metal=k.mat('Buckle nickel','918F88',.84,.325,noise=975,bump=.000031)
    brass=k.mat('Rubbed nickel','B5B0A4',.81,.265,noise=1180,bump=.000023)
    washer=k.mat('Steel washer','7A7E7F',.85,.237,noise=287,bump=.000021)
    for s in (-1,1):
        cheek(k,par,metal,s)
        for z1 in (-.0077,.00574):
            k.cyl('Rolled pin',(s*.00856,-.00165,z1),.00147,.00052,washer,par,
                  (0,pi/2,0),n=24,bevel=.00018)
            k.ball('Rivet head',(s*.0088,-.00165,z1),.00109,brass,par,scale=(.35,1.,1.),n=16)
    for z1,y1,r1 in ((-.0077,-.0016,.00121),(-.00124,-.00179,.00115)):
        k.cyl('Keeper spindle',(0,y1,z1),r1,.01565,washer,par,(0,pi/2,0),n=32,bevel=.00013)
    roller(k,par)
    # A short slack return folded over the lower spindle. The keeper is
    # seated a little crooked on this side of the strap.
    t=np.linspace(0.,1.,73)[:,None]
    a=np.arange(36)[None,:]*tau/36
    u=np.cos(a)
    v=np.sin(a)
    x=6.81*np.sign(u)*np.abs(u)**.265
    y=.62*np.sign(v)*np.abs(v)**.533
    # Follow the keeper spindle, tangent to the hidden underturn and
    # the free end. Carry the cross-section around, with no fold-over.
    path=np.array([(0.,.07,-5.6),(.155,.015,-1.24),
        (.445,-3.595,-1.24),(.638,-3.53,-7.7),(.73,-2.18,-10.4),
        (.813,.63,-14.),(.902,1.85,-17.45),(1.,5.44,-25.7)])
    _,cy,cz=np.moveaxis(cubic(t,path),-1,0)
    theta=pi*np.clip((t-.155)/.29,0.,1.)
    arc=(t>.155)&(t<.445)
    cy=np.where(arc,-1.79+1.805*np.cos(theta),cy)
    cz=np.where(arc,-1.24+1.805*np.sin(theta),cz)
    dy,dz=unit(np.concatenate((np.gradient(cy,axis=0),
                               np.gradient(cz,axis=0)),axis=1)).T
    cap=t*t
    xyz=np.stack(np.broadcast_arrays(x-.82*cap,cy+dz[:,None]*y+.121*np.cos(2*a)*cap,
                                     cz-dy[:,None]*y+.041*x*cap),axis=-1)
    tail=skin(k,par,'Return over keeper',xyz,mat('Woven strap'))
    loom_attr(tail,np.stack(np.broadcast_arrays(x,t*27.,y),axis=-1))
    # The flat spring keeper wraps underneath the tension band. Its
    # upper lip lies across the tail, twisted slightly by unequal load.
    guard=k.empty('Keeper',(-.00049,-.00117,-.014),(.542,-.058,.017),par)
    k.box('Keeper stop',(0.,0.,0.),(.01606,.00105,.00267),brass,guard,bevel=.00033)
    for side in (-1.,1.):
        k.box('Keeper return',(side*.00763,.00255,0.),(.0008,.0055,.00266),
              brass,guard,bevel=.00035)
    k.box('Keeper underside',(0.,.0054,0.),(.01576,.00057,.00255),
          washer,guard,bevel=.00026)


def welt(a,center):
    return 2.*np.sin((a-center)*.5)


def cuff_point(y,a,r=0.):
    # y is a pattern distance from the bayonet, from 14 to 97.8.
    t=(y-14.)/83.
    c,s=np.cos(a),np.sin(a)
    _,w,h=np.moveaxis(cubic(y,CUFF_CUT),-1,0)
    active=ease((y-25.)/14.)*ease((92.-y)/11.)
    stamp=fall((welt(a,NAME_ANGLE)/.31)**2)
    # Cloth is sewn down to three tapes round the hand. Put small flutes
    # across them and pull an uneven ridge into the forward hem.
    rx=1.32*np.sin(4.*a+6.34*t)+.62*np.sin(7.*a-4.*t)+.38*np.cos(14.*a+5.33*t)
    pinch=0.
    for j,mid in enumerate(GATHERS):
        d=welt(a,mid+.067*np.sin(4.5*t+1.72*j))
        pinch+=fall(d/.33)*(.69*np.cos(36.*d-9.*t+j)+.25*np.cos(56.*d+15.*t))
        # Both lines of stitching pull the material inwards. Cloth
        # bunches against the binding and flattens under each stitch.
        pinch+=1.14*fall(d/.059)-.76*fall((d+.067)/.059)
        lf=fall((d-.112)/.095)
        pinch+=lf*(.93*np.sin(49.*t-9.*d+2.61*j)+.36*np.sin(103.*t-18.*d))
        pinch-=.44*fall((d-.078)/.047)
        pinch+=.52*fall((d+.15)/.067)*np.cos(32.*t+7.*d+1.41*j)
    # Fold runs diagonally to the right and doubles under itself at the
    # compressed side. Two smaller ridges break up the flat turned cloth.
    slash=y-(56.+10.*s-3.6*np.sin(3.*a-.47)+3.3*np.cos(5.*a+.33))
    crisp=.45+.29*fall(welt(a,.985)/.91)
    wrinkle=crisp*(5.31*fall((slash-3.25)/6.7)-3.78*fall((slash+1.6)/3.6)
                    +1.46*fall((slash+7.)/5.1))
    wrinkle+=2.28*fall((y-75.-6.*np.sin(2.*a+1.4))/5.4)*(1.-.75*np.cos(3.*a))
    wrinkle-=1.52*fall((y-81.-9.*np.cos(3.*a+.65))/3.4)
    wrinkle+=1.46*np.sin(19.7*t+2.5*np.sin(2*a)+1.2*np.cos(4*a+7*t)+1.9*np.sin(a-16.*t))
    wrinkle+=.58*np.sin(40.*t+2.23*np.cos(5.*a+5.*t)-3.*np.sin(a+1.7))
    # Slack on the thumb side between two of the long sewn seams.
    compressed=welt(a,1.247+.133*np.sin(5.8*t))*16.
    bend=y-49.8+2.62*compressed
    wrinkle+=fall(compressed/4.74)*(
        1.9*fall((bend-5.2)/3.6)-2.04*fall(bend/2.68)
        +.57*np.cos(bend*.76-.38)*fall((bend+3.8)/9.6))
    # Bias-cut cloth drawn taut over the back of the hand. The major
    # underfold and its shorter return start at different seam bites.
    pleat=y-71.6+16.*welt(a,.58)+2.7*np.sin(5.7*a+.25)
    throat=fall(welt(a,.63)/.48)
    wrinkle+=throat*(3.51*fall((pleat+3.25)/4.37)-3.87*fall(pleat/2.29)
                    +1.31*fall((pleat-5.6)/3.43))
    wrinkle+=fall(welt(a,.426)/.204)*(1.74*fall((pleat-12.3)/3.71)
                                      -1.58*fall((pleat-15.3)/2.37))
    radial=rx*ease((y-18.)/23.)+.91*pinch*ease((y-14.)/12.)*ease((99.-y)/14.)
    radial+=wrinkle*active*(1.-.78*stamp)
    # A turned hem compresses the loose cuff, with slack between stitches.
    radial+=fall((y-87.01)/2.27)*(.86+.67*np.cos(a*17.+.73*np.sin(9.*a)))
    radial-=.69*fall((y-89.32)/1.21)
    radial+=.27*fall((y-91.93)/3.17)*np.sin(92.*a+1.16*np.cos(5.*a+.87))
    # Hand-turned edges. The hem dips slightly between the seam joins.
    Y=y+ease((y-18.)/33.)*(1.22*np.sin(3*a+.83)+.91*np.cos(6.*a+2.1*t))
    Y+=active*(1.-stamp)*(1.21*fall((slash+2.)/4.)-.54*fall((slash-4.)/4.))
    Y+=1.64*throat*fall((pleat+3.)/3.53)
    W=w+radial+r
    H=h+radial+r
    return np.stack(np.broadcast_arrays(W*c+.9*t,-Y,H*s+.23*t),axis=-1)


def sleeve_point(t,a,r=0.):
    # The rearward extension slews toward the right seat. Use oblique rings
    # to let the cloth take up on the inside without inverted fold normals.
    c,s=np.cos(a),np.sin(a)
    f=17.5*t+1.7*np.sin(3*a-4*t)+1.42*np.cos(a+7.5*t)-.72*np.sin(6*a-5*t)
    gather=3.76*np.sin(f)+2.*np.cos(1.92*f+.57)+.96*np.sin(8*a+5.1*t)
    gather+=1.91*np.cos(5*a-7.2*t)+1.19*np.sin(14*a+2.9*t)
    gather+=1.11*np.cos(18*a+3.*t)
    u=t**1.44
    rad=53.+8.*ease(t/.23)+7.*t+gather*ease(t/.28)+r
    return np.stack(np.broadcast_arrays(-65.*u+rad*c,12.4+75.*t+11.*u*c,
                                          -rad*s-11.*u),axis=-1)


def cloth_motion(o,xyz,keys,forearm=False):
    """Two deformation fields shared by seams, stitching and their cloth."""
    x,y,z=np.moveaxis(xyz,-1,0)
    # Keep the shared woven finish locked to fibres through each fold.
    rest=o.data.attributes.new('GLOVE_cut','FLOAT_VECTOR','POINT')
    rest.data.foreach_set('vector',np.ascontiguousarray(xyz.reshape(-1)*.001,dtype='f'))
    dst=xyz.copy()
    if forearm:
        h=ease((y-16.)/73.)**1.43
        dst[...,0]-=17.2*h
        dst[...,1]-=5.86*h
        dst[...,2]+=6.1*h
        keys.append((shape(o,'Follow elbow',dst),True))
    else:
        u=(-y-14.)/84.
        a=np.arctan2(z,x)
        # Soft transfer from the seal and a handled crease, both fixed
        # to the pattern. Keep most of the cloth close to porcelain.
        transfer=.38*fall((y+94.+1.4*np.cos(a*6.))/2.26)
        transfer+=.41*fall(welt(a,.84)/.156)*fall((y+44.)/15.)
        transfer+=.26*fall(welt(a,.461)/.312)*fall((y+79.-24.*np.sin(a-.42))/3.6)
        grain=o.data.attributes.new('GLOVE_handling','FLOAT','POINT')
        grain.data.foreach_set('value',np.ascontiguousarray(transfer.reshape(-1),dtype='f'))
        free=ease((u-.078)/.27)*ease((.92-u)/.21)
        disp=1.19*free*np.sin(3.*a+11.*u+.52*np.cos(6.*a))
        disp+=1.43*free*fall(welt(a,.44)/.3)*np.sin(15.*u+3.4*a)
        dst[...,0]+=np.cos(a)*disp-free*.82
        dst[...,1]+=.76*free*np.sin(a*2.+5.*u)
        dst[...,2]+=np.sin(a)*disp+.57*free
        keys.append((shape(o,'Cloth take-up',dst),False))


def turned_seam(k,hand,keys,name,xyz,material=None,forearm=False,loop=False):
    o=skin(k,hand,name,xyz,material or mat('Cotton tape'),loop=loop)
    cloth_motion(o,xyz,keys,forearm)
    return o


def gauntlet(k,hand):
    keys=[]
    # Keep the shared coupling and mould pivot. Resew its cuff over the
    # fitted bladder as one surface before applying the stamp and hems.
    erase([o for o in hand.children if o.name.split('.',1)[-1].startswith(
            ('French seam','Stitch','Seam tape','Folded hem','Name tape','Stamped '))])
    n,m=CUFF_GRID
    y=np.linspace(13.7,97.8,n)[:,None]
    a=np.arange(m)[None,:]*tau/m
    pts=cuff_point(y,a)
    old=skin(k,hand,'Cuff',pts,mat('Beta cloth'),child(hand,'Cuff'))
    cloth_motion(old,pts,keys)
    seam=tau*np.arange(14)[None,:]/14
    for j,(y0,width) in enumerate(HEMS):
        angle=np.linspace(0.,tau,155,endpoint=False)[:,None]
        y=y0-.5*width*np.sign(np.sin(seam))*np.abs(np.sin(seam))**.62
        r=.42+.75*np.cos(seam)
        if j==2:
            r=r+.145*np.sin(angle*32.)+.32*fall((y-90.61)/.89)
        pts=cuff_point(y,angle,r)
        # Viewed along +Z the cross section runs toward +Y from +X.
        turned_seam(k,hand,keys,'Folded binding '+str(j+1),pts,loop=True)
    gather_mat=mat('Cotton tape').copy()
    gather_mat.name=PREFIX+'.Bias tape'
    # Slightly older cotton under the cream topstitch.
    colour=next(n for n in gather_mat.node_tree.nodes if n.type=='MIX_RGB')
    colour.inputs[1].default_value=shared._rgba('978C76')
    colour.inputs[2].default_value=shared._rgba('EFE8DA')
    for j,center in enumerate(GATHERS):
        y=np.linspace(22.,94.,73)[:,None]
        a=center+.067*np.sin(4.5*(y-14.)/83.+1.72*j)
        alpha=a+.082*np.sin(seam)
        radius=(.68+1.32*np.cos(seam)
                -.46*fall((np.abs(np.sin(seam))-.721)/.188)
                +.12*np.sin(y*1.8+.55*j))
        pts=cuff_point(y,alpha,radius)
        turned_seam(k,hand,keys,'Gather channel '+str(j+1),pts,gather_mat)
    cuff_stitches(k,hand,keys)
    seam_stitches(k,hand,keys)
    name_tape(k,hand,keys)
    sleeve(k,hand,keys)
    register_grain()
    return keys


def cuff_stitches(k,hand,keys):
    rng=np.random.default_rng(SEED+1)
    # Slight irregular tension under the rolled tape. Geometry stops at
    # individual yarns rather than introducing a second texture map.
    a=np.arange(THREAD_COUNT)[:,None,None]*tau/THREAD_COUNT
    t=np.linspace(0.,1.,5)[None,:,None]
    h=-tau*np.arange(5)[None,None,:]/5
    sections=[]
    for y in (26.23,91.37,94.22):
        A=a+t*(.040+rng.normal(0,.0018,a.shape))
        d=y+rng.normal(0,.109,a.shape)+.207*np.sin(h)
        r=.893+.552*np.sin(pi*t)+.214*np.cos(h)*(.67+.33*np.sin(pi*t))
        section=cuff_point(d,A,r)
        sections.append(section)
    pts=np.concatenate(sections,axis=0)
    ff=surface(5,5)
    ff=[tuple(i*25+v for v in face) for i in range(len(pts)) for face in ff]
    m=k.mat('Waxed ecru','A59880',0.,.61,noise=1850,bump=.000032)
    o=k.mesh('Hem stitches',(.001*pts.reshape(-1,3)).tolist(),ff,m,hand,smooth=True)
    cloth_motion(o,pts,keys)


def seam_stitches(k,hand,keys):
    """Twin slightly irregular machine lockstitch runs pulled into the tapes."""
    rng=np.random.default_rng(SEED+2)
    i=np.arange(GATHER_STITCHES)[:,None,None]
    u=np.linspace(0.,1.,5)[None,:,None]
    p=tau*np.arange(5)[None,None,:]/5
    sections=[]
    for m,c in enumerate(GATHERS):
        for row in (-1.,1.):
            y=24.+3.18*i+(.32 if row==1. else -.2)+rng.normal(0.,.16,i.shape)
            y=y+u*(2.52+rng.normal(0.,.085,i.shape))
            a=c+.067*np.sin(4.5*(y-14.)/83.+1.72*m)
            a+=row*.056+rng.normal(0.,.0013,i.shape)
            a=a+.0037*np.sin(p)
            depth=.815+.775*np.sin(pi*u)**.78+.217*np.cos(p)*(.53+.47*np.sin(pi*u))
            sections.append(cuff_point(y,a,depth))
    xyz=np.concatenate(sections,axis=0)
    f=surface(5,5)
    faces=[tuple(i*25+v for v in face) for i in range(len(xyz)) for face in f]
    o=k.mesh('Pressed lockstitch',(.001*xyz.reshape(-1,3)).tolist(),faces,
             mat('Waxed ecru'),hand,smooth=True)
    cloth_motion(o,xyz,keys)


def register_grain():
    """Reuse the weave from the shared flight suit on stretched cloth."""
    materials=[mat(name) for name in ('Beta cloth','Cotton tape','Bias tape',
                                       'Waxed ecru','Stamp ink')]
    for m in materials:
        tree=m.node_tree
        src=next((n for n in tree.nodes if n.type=='TEX_COORD'),None)
        if src is None:continue
        v=tree.nodes.new('ShaderNodeAttribute')
        v.attribute_name='GLOVE_cut'
        v.location=src.location.copy()
        for link in tuple(src.outputs['Object'].links):
            tree.links.new(v.outputs['Vector'],link.to_socket)
        tree.nodes.remove(src)
        if tree.nodes.get('Weave'):
            mix=tree.nodes.new('ShaderNodeMixRGB')
            mask=tree.nodes.new('ShaderNodeAttribute')
            mask.attribute_name='GLOVE_handling'
            mask.location=(-425,960)
            mix.location=(-205,631)
            mix.inputs[2].default_value=shared._rgba('877969')
            old=tree.nodes['Principled BSDF'].inputs['Base Color']
            tree.links.new(mask.outputs['Fac'],mix.inputs[0])
            tree.links.new(old.links[0].from_socket,mix.inputs[1])
            tree.links.new(mix.outputs[0],old)


def name_tape(k,hand,keys):
    # Sew the unbroken top of the label over the stiffened area. The actual
    # ink is flush to the fibres and follows the same gather as the label.
    import bmesh
    y=np.linspace(30.5,85.8,88)[:,None]
    alpha=np.linspace(-.187,.187,16)[None,:]
    xyz=cuff_point(y,NAME_ANGLE+alpha,.9)
    # Increasing angle along a ring then increasing axial distance.
    tape=skin(k,hand,'Name tape',xyz,mat('Cotton tape'),closed=False,caps=False)
    cloth_motion(tape,xyz,keys)
    b=tape.modifiers.new('GLOVE_Fold edge','SOLIDIFY')
    b.thickness=.00115
    edge=tape.modifiers.new('GLOVE_Fold radius','BEVEL')
    edge.width=.00024
    edge.segments=2
    edge.limit_method='ANGLE'
    edge.angle_limit=.78
    for side in (-1.,1.):
        roll=tau*np.arange(7)[None,:]/7.
        xyz=cuff_point(y,NAME_ANGLE+.169*side+.005*np.sin(roll),.984+.219*np.cos(roll))
        turned_seam(k,hand,keys,'Label cord',xyz,mat('Topstitch'))
    ink=k.mat('Stamp ink','32312F',.02,.643,noise=1687,bump=.000072)
    glyph=k.text('Stamp form',NAME,(0,0,0),.01,ink,hand)
    glyph.data.resolution_u=4
    dg=bpy.context.evaluated_depsgraph_get()
    data=bpy.data.meshes.new_from_object(glyph.evaluated_get(dg))
    erase([glyph])
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=1,use_grid_fill=True)
    bm.to_mesh(data)
    bm.free()
    vec=np.empty(len(data.vertices)*3,'f')
    data.vertices.foreach_get('co',vec)
    p=vec.reshape(-1,3)
    lo,hi=p.min(0),p.max(0)
    u,v=((p[:,:2]-lo[:2])/(hi[:2]-lo[:2])).T
    xyz=cuff_point(80.-43.*u,NAME_ANGLE+.19*(v-.5)+.008*u,1.135)
    data.vertices.foreach_set('co',np.ascontiguousarray(xyz.reshape(-1)*.001,dtype='f'))
    data.update()
    data.name=PREFIX+'.Ink'
    o=k._obj(NAME,data,(0,0,0),(0,0,0),hand)
    cloth_motion(o,xyz,keys)


def sleeve(k,hand,keys):
    n,m=ARM_GRID
    t=np.linspace(0.,1.,n)[:,None]
    a=tau*np.arange(m)[None,:]/m
    xyz=sleeve_point(t,a)
    o=skin(k,hand,'Sleeve',xyz,mat('Beta cloth'))
    cloth_motion(o,xyz,keys,True)
    phase=tau*np.arange(8)[None,:]/8
    for i,at in enumerate((.132,.232,.665)):
        a=np.linspace(0.,tau,105,endpoint=False)[:,None]
        pts=sleeve_point(at-.015*np.sin(phase),a,.239+.553*np.cos(phase))
        turned_seam(k,hand,keys,'Sleeve binding '+str(i+1),pts,forearm=True,loop=True)
    for at in (.83,.883,-1.2,-1.26):
        xyz=sleeve_point(t,at+.012*np.sin(phase),.21+.43*np.cos(phase))
        turned_seam(k,hand,keys,'Sleeve piped seam',xyz,forearm=True)


def fabric_response(keys):
    # Let the pressure gather arrive at the wrist over several frames.
    for g in MOTION_FRAMES:
        d=beats(g-1.52)[1]
        tension=exp(-((d-.56)/3.17)**2)-.22*exp(-((d-4.71)/1.72)**2)
        elbow=base.interp(g,((232,.91),(246,-.23),(254,-.84),(271,.13),
                             (289,-.87),(307,.32),(324,.82),(339,.96),(349,1.)))
        for sk,arm in keys:
            value=elbow if arm else .74*tension+.14*sin(.35*g+.8)+.22*elbow-.20
            animate(sk,value,g)


def disconnect(k,hand):
    """Retain shared 115 mm left-hand coupling and its three latch blocks.
    Narrow optical seams in the blued barrel, a machined seat behind it,
    shouldered screw heads in the locks. All dimensions below in mm.
    """
    blue=mat('Anodized wrist')
    bs=blue.node_tree.nodes['Principled BSDF']
    bs.inputs['Coat Weight'].default_value=.16
    bs.inputs['Coat Roughness'].default_value=.21
    blue_cut=k.mat('Blue arris','265485',.74,.257,noise=1080,bump=.000014)
    dark=k.mat('Blue joint','0C2748',.54,.345,noise=450,bump=.000025)
    seat=k.mat('Turning','A9ABAB',.89,.306,noise=1125,bump=.000012)
    driver=k.mat('Cross recess','3D4041',.58,.435)
    # Refine the profile of the existing cylinders in place. No second
    # disconnect. Vary the radius at the rolled shoulder and the fine
    # turned steps by less than a millimetre, leaving the shared OD.
    blue_barrel=next(o for o in hand.children if 'Wrist bearing' in o.name
                     and abs(o.location.y+.005)<.0001)
    steel_band=next(o for o in hand.children if 'Wrist bearing' in o.name
                    and abs(o.location.y-.004)<.0001)
    for o,label,profile,m,groove,edge in (
        (blue_barrel,'Bayonet',( (-5.50,56.7,0),(-5.34,57.2,1),(-5.0,57.43,0),
          (-4.72,57.50,0),(-3.08,57.50,1),(-2.8,57.31,2),(-2.36,57.31,1),
          (-2.11,57.50,0),(3.25,57.50,1),(3.51,57.28,2),(3.86,57.28,0),
          (4.07,57.47,0),(4.85,57.47,1),(5.22,57.29,1),(5.5,56.8,0)),blue,blue_cut,dark),
        (steel_band,'Bearing race',((-4.,56.,0),(-3.6,56.46,0),(-3.3,56.50,0),
           (-1.83,56.50,0),(-1.52,56.24,1),(-.77,56.24,2),(-.33,56.5,0),
           (3.43,56.5,0),(3.79,56.35,0),(4.,56.,0)),seat,mat('Seal'),mat('Chrome'))):
        n=RING_SIDES
        o.modifiers.clear()
        x,r,idx=np.array(profile).T
        a=np.arange(n)[None,:]*tau/n
        xyz=np.stack(np.broadcast_arrays(r[:,None]*np.cos(a),r[:,None]*np.sin(a),x[:,None]),axis=-1)
        x=skin(k,hand,label,xyz,m,o)
        x.data.materials.append(groove)
        x.data.materials.append(edge)
        x.data.polygons.foreach_set('material_index',np.r_[np.repeat(idx[:-1],n),0,0].astype('i'))
        for p in x.data.polygons[-2:]:p.use_smooth=False
    # Steel-backed retainers. The springs themselves remain under the rim.
    for i,o in enumerate(o for o in tuple(hand.children) if 'Spring lock' in o.name):
        t=-o.rotation_euler.y
        for sign in (-1,1):
            k.box('Latch fork',(.0027,.002,sign*.0084),(.0026,.0102,.0017),blue_cut,o,
                  bevel=.00051)
        k.cyl('Latch seat',(.00515,0,0),.00292,.0014,seat,o,(0,pi/2,0),n=24,bevel=.00032)
        k.cyl('Lock head',(.00599,0,0),.00225,.00091,mat('Chrome'),o,(0,pi/2,0),n=28,
              bevel=.00022)
        for spin in (0.,pi/2):
            k.box('Recess',(.00645,0,0),(.000045,.00287,.00053),driver,o,(t*.4+spin,0,0),
                  bevel=.000018)
    # The narrow silver lip catches a few discontinuous burnishes at the
    # click stop. Keep these inside the outer diameter.
    for i in range(3):
        center=tau*i/3+.22
        ar=np.linspace(center-.043,center+.055,13)
        pts=[(.05724*cos(a),-.01031+.00007*sin(91*a),.05724*sin(a)) for a in ar]
        k.tube('Stop burnish',pts,.000089,seat,hand,res=0)


def build():
    with base.package('GLOVE'):
        hand=shared.iva_glove(PREFIX,right=False,grip=False,surname=NAME)
        k=shared._Kit(PREFIX)
        disconnect(k,hand)
        fields=gauntlet(k,hand)
        rubber()
        digits=fingers(k,hand)
        thumb_key=thumb(k,hand)
        pull=palm(k,hand)
        band(k,hand)
        bind=webs(k,hand,digits,thumb_key)
        performance(hand,digits,thumb_key,bind,pull)
        fabric_response(fields)


def audit_contacts(samples_per_frame=8):
    """Optional build-side check for round two, after base.setup_shot('S4').
    Read evaluated, deformed geometry in the DSKY frame. Use the actual moving
    face if the key is a mesh and fall back to the shared reference plane on
    an empty pivot. Report normal error and projected area within 50 microns
    of the face. This function is never needed for animation or rendering.
    """
    scene=bpy.context.scene
    if scene.get('G_shot')!='S4':
        raise ValueError('Contact readback needs S4')
    t0=scene.frame_current,scene.frame_subframe
    graph=bpy.context.evaluated_depsgraph_get()
    tip=bpy.data.objects[PREFIX+'.Index moulding']
    keyset=bpy.data.collections.get('DSKY') or bpy.data.collections['PROXY_DSKY']
    basis=np.array(D)
    origin=np.array(base.DSKY_POS)

    def panel_coords(obj):
        e=obj.evaluated_get(graph)
        xyz=np.empty(3*len(e.data.vertices),'f')
        e.data.vertices.foreach_get('co',xyz)
        tr=np.array(e.matrix_world,dtype=float)
        return (xyz.reshape(-1,3)@(basis.T@tr[:3,:3]).T+(tr[:3,3]-origin)@basis)*1000.

    worst=0.
    try:
        for label,g in STROKES:
            cap=next(o for o in keyset.all_objects if o.name.endswith('.Key.'+label))
            errors=[]
            area=0.
            for i in range(-2*samples_per_frame,3*samples_per_frame+1):
                f=g-scene['G_first']+1
                df,frac=divmod(i,samples_per_frame)
                scene.frame_set(f+df,subframe=frac/samples_per_frame)
                if cap.type=='MESH':
                    plane=panel_coords(cap)[:,1].min()
                else:
                    local=(np.array(cap.matrix_world.translation)-origin)@basis
                    plane=1000.*(local[1]-.0039)
                xyz=panel_coords(tip)
                errors.append(xyz[:,1].max()-plane)
                if i==0:
                    pts=xyz.reshape(-1,SIDES[0],3)
                    a,b=pts[:-1],pts[1:]
                    c,d=np.roll(b,-1,axis=1),np.roll(a,-1,axis=1)
                    front=.25*(a+b+c+d)[:,:,1]
                    cover=.5*np.abs(np.cross(a-c,b-d)[:,:,1])
                    area=cover[np.abs(front-plane)<.05].sum()
            worst=max(worst,max(abs(x) for x in errors))
            print(f'GLOVE press {label} G{g}  normal {min(errors):+.4f} to '
                  f'{max(errors):+.4f} mm  bottom patch {area:.2f} mm2')
    finally:
        scene.frame_set(t0[0],subframe=t0[1])
    print(f'GLOVE maximum normal error {worst:.4f} mm')
    return worst
