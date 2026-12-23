"""CAPCOM's last stroke. The page frame is in mm from the near left corner of
base.PAD. Pencil parts are in mm, +Z along the core, origin on the writing flat.
The wide has the pad already on the desk. Only S3 adds the pencil and mark.
Contact is at the object origin of NOTES_Point. WRITING_KEYS and WRITE_SPEED
generate both the pencil keys and the mask for the unfinished graphite stroke.
Use FLAT_ANGLE to change the glint without disturbing the writing surface.
Distances inside builders are mm. All scene geometry and keys are in metres.
"""
import math
from math import pi, tau, sin, cos, exp, sqrt, atan2, radians
import random

import bpy
import numpy as np
from mathutils import Vector, Euler
from mathutils.bvhtree import BVHTree
from closeup import contact
import assets
import base
import shared

SEED = 19690720

# The pad and its pressure marks
LEAVES = 18                      # individually edged sheets above the pressed block
BLOCK_LAYERS = 86                # closely pressed layers at the cut
LEAF_SPACING = .123
LEAF_THICKNESS = .106
RULES = 15
PITCH = 8.47
CORNER_SHEETS = (LEAVES-2, LEAVES-1)
STAGGER = {3: 0.82, 8: -0.56, 12: 1.1, 15: -0.45}
FAN = {14:.26, 15:1.07, 16:1.70, 17:2.72}
CRUMBS = ((30.7, 22.12, .123), (31.62, 21.09, .092), (45.89, 17.81, .117))
# Four longer eraser rolls set the direction and grouping of the small crumbs.
# Centre, length, radius and heading in the plane of the pad.
RUBBINGS = ((24.3,21.28,1.52,.195,.49), (26.6,27.19,.88,.123,2.52),
            (35.55,29.42,1.36,.178,-.18), (37.23,25.88,.76,.129,1.11))
FIBRES = ((10.4, 25., 8), (35.25, 22.54, 6), (25.1, 23.36, 11), (31.4, 26.7, 8))
POWDER = ((30.6, 21.8, .16), (44.35, 17.09, .215))
# Interrupted impressions from the leaf that was torn off. Arcs, no text.
# In order, start, length, rise, bow, width and pressure.
GROOVES = (
    (12.6, 18.87, 12.75, 1.82, -.79, .278, .49),
    (14.5, 20.13, 4.7, 1.54, -.28, .205, .37),
    (18.1, 22.06, 4.7, -.40, -.13, .145, .21),
    (31.4, 29.0, 10.2, 1.82, -.8, .239, .43),
    (42.5, 30.4, 3.6, -1.23, -.15, .196, .33),
    (47.3, 29.53, 5.36, 1.3, .16, .235, .34),
)
MAP_WIDTH = 1664
MAP_HEIGHT = 1536
MAP_PITCH = .040
MARK_LENGTH = 13.18
# Progress increases throughout the stroke, even as the tip turns down.
ADVANCE = (.8,-.6)

# Pencil profile and wear
N_RADIAL = 192
N_TAIL = 72
BEVEL_STEPS = 44
FLAT_ANGLE = 1.049
N_FLATS = 6
# At the cut, then astride the worn corner under the forefinger.
CHIPS = ((2.51, .117, 2.27), (pi-FLAT_ANGLE, .094, 1.26))
FACETS = ((1.40,.25,.065,-.04), (1.96,.33,.121,.07),
          (2.54,.28,.105,.15), (2.98,.156,.049,.03),
          (3.38,.245,.085,-.09))
AXIS = Vector((.876, .205, .436)).normalized()
INCLINE = math.asin(AXIS.z)
YAW = atan2(AXIS.y, AXIS.x)
LEAD_SLOPE = .202
FLAT = .345                       # depth of missing graphite below contact plane, mm
PENCIL_LENGTH = 174.
# Frame, mm from PENCIL_TIP, degrees yaw, pitch and roll offset from still.
# Keep elevation and roll locked until the last bit of graphite clears.
GESTURE = (
    (0, -15.40, 3.10, 0, -2.4, 0, 0),
    (1, -12.00, 3.41, 0, -1.8, 0, 0),
    (2, -8.56, 3.06, 0, -1.10, 0, 0),
    (3, -4.71, 2.02, 0, -.52, 0, 0),
    (4, -1.79, 1.31, 0, -.17, 0, 0),
    (5, -.32, .43, 0, -.02, 0, 0),
    (6, 0, 0, 0, 0, 0, 0),
    (7, .11, .08, .60, .02, -.19, -.07),
    (9, .99, .92, 5.68, .62, -1.86, -.56),
    (11, 1.62, 1.91, 8.16, 1.03, -3.45, -1.18),
    (13, 1.51, 1.75, 7.65, .91, -3.24, -.98),
    (15, 1.56, 1.72, 7.78, .97, -3.27, -1.04),
    (17, 1.54, 1.74, 7.76, .96, -3.26, -1.03),
    (24, 1.54, 1.74, 7.76, .96, -3.26, -1.03),
    # Two small grip corrections, well clear of the GO. With the wrist
    # settled, a downwards flick at the tip tips the other end upwards.
    (26, 1.58, 1.68, 7.63, 1.04, -3.14, -.90),
    (28, 1.52, 1.72, 7.82, .96, -3.34, -1.12),
    (30, 1.64, 1.63, 7.61, 1.05, -3.13, -.84),
    (32, 1.60, 1.76, 7.73, .91, -3.26, -1.04),
    (34, 1.59, 1.73, 7.72, .96, -3.25, -.99),
    (44, 1.74, 1.79, 7.78, 1.02, -3.34, -1.06),
    (51, 1.68, 1.77, 7.71, .99, -3.28, -.97),
    (55, 1.60, 1.68, 7.54, 1.04, -3.07, -.69),
    (57, 1.52, 1.77, 7.79, .94, -3.32, -.98),
    (59, 1.48, 1.55, 7.56, 1.18, -3.06, -.63),
    (62, 1.51, 1.63, 7.62, .99, -3.19, -.81),
    (68, 1.54, 1.64, 7.65, .91, -3.22, -.89),
    (73, 1.53, 1.68, 7.59, .93, -3.15, -.90),
    (84, 1.42, 1.78, 7.56, .99, -3.11, -.96),
    (92, 1.47, 1.71, 7.69, .96, -3.19, -.96),
)

MM = .001
X0, X1, Y0, Y1, HEIGHT = base.PAD
PAD_ORIGIN = base.cue(X0,Y0,0)
W,H,D = (X1-X0)/MM, (Y1-Y0)/MM, HEIGHT/MM
TX,TY,TZ = (base.PENCIL_TIP[0]-X0)/MM, (base.PENCIL_TIP[1]-Y0)/MM, base.PENCIL_TIP[2]/MM
PREFIX = 'NOTES_'


# In the first seven keys the hand checks its movement down to zero. These
# slopes are shared by the mesh and the deposited graphite, in mm per frame.
WRITE_SPEED = ((3.27,.34),(3.38,.11),(3.84,-.82),(3.61,-.86),
               (2.23,-.76),(.79,-.78),(0.,0.))
WRITING_KEYS = GESTURE[:len(WRITE_SPEED)]


def writing_curve():
    """The same cubic arcs as the saved point location, sampled in mm for
    the static deposit mask. A very fine irregularity is added at the tooth."""
    trace=[]
    for j, first in enumerate(WRITING_KEYS[:-1]):
        last=WRITING_KEYS[j+1]
        a=np.array(first[1:3])
        b=np.array(last[1:3])
        m,n=map(np.array,WRITE_SPEED[j:j+2])
        t=np.arange(0.,1.,.03125).reshape((-1,1))
        trace.append(a+(b-a)*t*t*(3-2*t)+(1-t)*t*(m*(1-t)-n*t))
    return np.vstack(trace+[WRITING_KEYS[-1][1:3]]).T


def set_writing_tangents(owner,deposit=False):
    """Use the same tangents at contact. Especially important at the first
    frame, when we come in on the motion, and f6, when we both stop."""
    for fc in owner.animation_data.action.fcurves:
        if not deposit and (fc.data_path!='location' or fc.array_index>1):
            continue
        for key,slope in zip(fc.keyframe_points,WRITE_SPEED):
            frame,v=key.co
            rate=np.dot(ADVANCE,slope) if deposit else slope[fc.array_index]
            delta=rate*MM/3.
            key.handle_left_type=key.handle_right_type='FREE'
            key.handle_left=(frame-1/3,v-delta)
            key.handle_right=(frame+1/3,v+delta)
        fc.update()


# Construction and node helpers

def mesh(name, points, faces, mats, indices=None, parent=None, smooth=False):
    name = PREFIX + name
    data = bpy.data.meshes.new(name)
    data.from_pydata([(x*MM,y*MM,z*MM) for x,y,z in points], [], faces)
    if not isinstance(mats, (list, tuple)):
        mats = [mats]
    for m in mats:
        data.materials.append(m)
    if indices is not None:
        data.polygons.foreach_set('material_index',np.array(indices, dtype=np.int32))
    if smooth:
        data.polygons.foreach_set('use_smooth', np.ones(len(faces),dtype=bool))
    data.update()
    ob = bpy.data.objects.new(name,data)
    collection.objects.link(ob)
    if parent is None:
        ob.location = PAD_ORIGIN
    else:
        ob.parent = parent
    return ob


def node(nt,kind,x,y,label=''):
    n = nt.nodes.new('ShaderNode'+kind)
    n.location = (x,y)
    n.label = label
    return n


def plug(nt, src, dest):
    if isinstance(src, bpy.types.NodeSocket):
        nt.links.new(src,dest)
    else:
        dest.default_value = src


def maths(nt,op,a,b,x,y,clamp=False):
    n=node(nt,'Math',x,y)
    n.operation=op
    n.use_clamp=clamp
    plug(nt,a,n.inputs[0])
    plug(nt,b,n.inputs[1])
    return n.outputs[0]


def mix(nt,a,b,weight,x,y,blend='MIX'):
    n=node(nt,'MixRGB',x,y)
    n.blend_type=blend
    plug(nt,weight,n.inputs[0])
    plug(nt,shared._rgba(a) if isinstance(a,str) else a,n.inputs[1])
    plug(nt,shared._rgba(b) if isinstance(b,str) else b,n.inputs[2])
    return n.outputs[0]


def mapping(nt,value,scale,x,y):
    n=node(nt,'VectorMath',x,y)
    n.operation='MULTIPLY'
    plug(nt,value,n.inputs[0])
    n.inputs[1].default_value=scale
    return n.outputs[0]


def noise(nt,pos,size,x,y,detail=2.5):
    n=node(nt,'TexNoise',x,y)
    plug(nt,pos,n.inputs[0])
    n.inputs['Scale'].default_value=1000/size
    n.inputs['Detail'].default_value=detail
    return n.outputs['Fac']


def bump(nt,shader,height,depth,x,y):
    b=node(nt,'Bump',x,y)
    b.inputs['Distance'].default_value=depth*MM
    b.inputs['Strength'].default_value=.72
    plug(nt,height,b.inputs['Height'])
    plug(nt,b.outputs[0],shader.inputs['Normal'])


def material(name,color,rough=.65,metal=0.,texture=None):
    m=bpy.data.materials.new(PREFIX+name)
    m.diffuse_color=shared._rgba(color)
    m.roughness=rough
    m.metallic=metal
    m.use_nodes=True
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if texture:
        alt,scale,depth,stretch=texture
        obj=node(nt,'TexCoord',-1280,240).outputs['Object']
        xyz=mapping(nt,obj,stretch,-1070,240)
        grain=noise(nt,xyz,scale,-865,240)
        plug(nt,mix(nt,color,alt,grain,-365,315),p.inputs['Base Color'])
        gloss=maths(nt,'MULTIPLY',grain,.30,-620,80)
        plug(nt,maths(nt,'ADD',gloss,rough-.15,-380,100),p.inputs['Roughness'])
        bump(nt,p,grain,depth,-350,-110)
    return m


def ramp_map(nt,value,from_lo,from_hi,to_lo,to_hi,x,y):
    n=node(nt,'MapRange',x,y)
    for i,val in enumerate((value,from_lo,from_hi,to_lo,to_hi)):
        plug(nt,val,n.inputs[i])
    n.clamp=True
    return n.outputs[0]


def animate_curve(owner,name):
    anim=owner.animation_data
    action=anim.action
    action.name=PREFIX+name
    # The displaced fleck and the paper deflection under it share a
    # Blender action. Give the keys in each slot their own tangents.
    curves=action.layers[0].strips[0].channelbag(anim.action_slot).fcurves
    for fc in curves:
        for k in fc.keyframe_points:
            k.interpolation='BEZIER'
            k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'


# Printed and pressed paper

def graphite_stroke(x,y,stroke,tooth):
    """Sweep overlapping oval contact patches. The last one presses into
    the page during the stop. Use only a small patch of the map per sample."""
    xs,ys=writing_curve()
    keep=xs>=-MARK_LENGTH
    ys=np.r_[np.interp(-MARK_LENGTH,xs,ys),ys[keep]]
    xs=np.r_[-MARK_LENGTH,xs[keep]]
    lengths=np.r_[0., np.cumsum(np.hypot(np.diff(xs),np.diff(ys)))]
    length=lengths[-1]
    for s in np.linspace(0,length,round(length/.025)):
        a,b=TX+np.interp(s,lengths,xs),TY+np.interp(s,lengths,ys)
        u=s/length
        brake=bell((length-s-.72)/.83)
        # Edge-on at the start, then using almost the entire writing flat.
        radius=.118+.086*u+.063*sin(pi*u)**2+.018*cos(s*3.18)+.049*brake
        pressure=.76+.12*cos(5.2*u)+.23*u+.24*brake-.4*bell((u-.266)/.052)
        row,col=int(b/MAP_PITCH),int(a/MAP_PITCH)
        rows,cols=slice(row-18,row+19),slice(col-21,col+22)
        dx=x[:,cols]-a
        dy=y[rows,:]-b+.022*sin(3.19*s+.7)+.016*sin(9.33*s)
        edge=np.hypot((cos(YAW)*dx+sin(YAW)*dy)*.69,cos(YAW)*dy-sin(YAW)*dx)
        grain=tooth[rows,cols]
        # The loaded edge of the flat leaves a slightly heavier lip. The
        # drag behind it picks up islands of graphite on the highest fibres.
        flank=dy+.33*dx
        bite=np.clip(.58+flank*2.9,0.,1.)
        tail=(.12+.21*bite)*np.clip((radius+.131*grain-edge+.075)*9,0,1)
        skip=bell((u-.365)/.16)+.7*bell((u-.77)/.067)
        dark=np.clip((radius+.057*grain-edge)*13+.5,0,1)*np.clip(
            pressure+grain*.294-.32*skip*(1-bite),0,1)
        patch=stroke[rows,cols]
        np.maximum(patch,dark+tail,out=patch)


def mark_map(writing):
    """A relief plate of just the used part of the sheet. R records blind tool
    pressure, G is deposited lead, B is surface wear. No writing or type."""
    rng=np.random.default_rng(SEED)
    pitch=MAP_PITCH
    x=(np.arange(MAP_WIDTH,dtype=np.float32)[None,:]+.5)*pitch
    y=(np.arange(MAP_HEIGHT,dtype=np.float32)[:,None]+.5)*pitch
    # Further up the sheet the ink and stain need only a coarse sample.
    x+=3.*np.maximum(x-54.,0.)
    y+=3.*np.maximum(y-36.,0.)
    channels=np.full((MAP_HEIGHT,MAP_WIDTH,4), (.5,0,.5,1),dtype=np.float32)
    relief,stroke,wear=(channels[:,:,i] for i in range(3))
    # Pressure runs out well before the ends.
    for a,b,l,sweep,curl,width,strength in GROOVES:
        u=np.clip((x-a)/l,0,1)
        fade=np.maximum(0.,np.sin(pi*u))**.71
        v=(y-b-sweep*u-curl*np.sin(pi*u)-.036*np.sin(1.4*x))/width
        fade *= (.84+.18*np.cos(8.7*u)+.12*np.cos(21.4*u))
        relief += strength*fade*(.41*np.exp(-((np.abs(v)-1.63)**2)/.72)-np.exp(-v*v))
    tooth=rng.standard_normal(wear.shape,dtype=np.float32)
    # Oil has flattened the tooth under one thumb. A slightly ashy print
    # survives toward its trailing edge as broken ridges, never a full whorl.
    xu=x-17.7-.38*(y-16)
    yu=y-16.1
    pad=(xu/7.82)**2+(yu/9.36)**2
    wear += .43*np.exp(-1.82*pad)
    grey=(1.+np.sin(13.1*np.sqrt((xu+1.84)**2+(.73*yu-1)**2)+
                        .43*np.sin(x*2.17)+.33*tooth+.56*np.cos(.7*yu+.6*xu)))
    wear -= (.128+.031*grey+.046*tooth)*np.exp(-((pad-1.04)/.72)**2)*np.exp(-((yu-4.83)/6.7)**2)
    # Darkened fibres at the crushed margin, paling rapidly into the page.
    slope=(y-23.5+.21*x)/8.5
    wear -= (.156+.045*tooth)*np.exp(-slope*slope-((x-3.7)/2.05)**2)
    # Two breaks in the paper sizing where the corner turned and rubbed.
    fold=y+.97*x-24.4-.11*np.sin(x*1.4)
    decay=np.exp(-((x-10.15)/5.74)**2)
    wear-=(.073+.043*tooth)*decay*np.exp(-(fold/.53)**2)
    relief+=decay*(.153*np.exp(-((fold-.6)/.47)**2)-.19*np.exp(-(fold/.32)**2))
    wear-=(.106+.072*tooth)*np.exp(-((x-6.3)/2.25)**2-((y-5.3)/3.5)**2)
    # The eraser swept graphite up and to the right. A crescent of softer
    # carbon remains along the perimeter, torn fibres stand up in the centre.
    run=x-30.1-.39*(y-24)
    side=y-25.4-.27*(x-30)+.105*np.cos(1.9*x)+.14*np.sin(.9*x)
    er=(run/6.5)**2+(side/2.11)**2
    scuff=np.exp(-((er-1.06)/.64)**2)
    swipe=np.clip(.54+.31*tooth+.13*np.sin(side*11),.07,.98)
    back=np.clip(.70-.33*np.sin(.57*run+.58*side)+.10*np.cos(3.07*run),.12,1.)
    wear -= .31*scuff*swipe*back
    wear -= .125*np.exp(-((side-2.31)/.56)**2-(run/4.55)**2)*swipe
    # A few broken drags out of the rubbed area. Only loose graphite
    # catches along the grain, never enough to leave a readable mark.
    for a,b,length,heading,width in [(28.,24.33,4.9,.25,.24),
                                    (34.,27.48,5.3,.22,.39),
                                    (28.3,26.57,2.58,.35,.16)]:
        v=(y-b-heading*(x-a)-.047*np.sin(3.*x))/width
        trace=np.exp(-v*v-((x-a)/length)**2)
        wear-=.172*swipe*trace*np.clip(.51+.39*np.cos(1.46*x+2.*y)+.11*tooth,0,1)
    relief += .147*np.exp(-er)*tooth
    # Carbon left as the pencil started and at the former erasure.
    for j,(a,b,angle) in enumerate(POWDER):
        v=(y-b-angle*(x-a)-.068*np.sin(2.37*x))/.44
        dust=np.exp(-v*v-((x-a)/1.62)**2)*swipe
        if j==0:
            wear -= .49*dust
        elif writing:
            stroke += .34*dust
    # A cup had stood at the bound end. Only the lower part of its
    # damp edge printed, with a little moisture drawn back into the stock.
    a=x-81.4
    b=y-104.6
    r=np.hypot(a,b)-29.82+.14*np.cos(x*2.72+y*.08)+.18*np.sin(y*.987)*np.cos(1.7*x)
    wetness=np.exp(-((y-81.3)/11.2)**2)*np.exp(-((x-61.)/14.1)**2)
    wetness+=.87*np.exp(-((y-97.1)/7.2)**2)*np.exp(-((x-51.5)/8.8)**2)
    wetness+=.76*np.exp(-((y-75.)/7.8)**2)*np.exp(-((x-83.)/8.5)**2)
    wetness+=.53*np.exp(-((y-110.4)/4.8)**2)*np.exp(-((x-48.)/8.1)**2)
    wetness*=np.clip(.87+.14*tooth+.15*np.cos(y*1.3+x*.42)+.17*np.sin(x+.37*y),0.,1.)
    wetness*=np.clip((103.-x)/4.,0.,1.)
    edge=np.exp(-((r-.25)/.56)**2)+.44*np.exp(-((r+1.77)/2.47)**2)
    wear-=.116*edge*wetness
    relief+=.04*edge*wetness
    if writing:
        graphite_stroke(x,y,stroke,tooth)
    img=bpy.data.images.new(PREFIX+'Impress',width=MAP_WIDTH,height=MAP_HEIGHT,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(np.clip(channels,0,1).ravel())
    img.update()
    img.pack()
    return img


def ink_lines(nt,x,y,stock,wet,wear=None):
    """The ink follows each sheet, even along the short exposed ledges."""
    row=maths(nt,'ADD',y,maths(nt,'MULTIPLY',x,-.008,-2110,970),-1860,910)
    sheet=maths(nt,'ADD',row,wet,-1830,1300)
    coord=maths(nt,'SUBTRACT',sheet,.0061,-1640,910)
    index=maths(nt,'DIVIDE',coord,PITCH*MM,-1450,910)
    grid=maths(nt,'PINGPONG',index,.5,-1250,910)
    ink=ramp_map(nt,grid,.008,.022,.82,0,-1010,910)
    valid=maths(nt,'MULTIPLY',maths(nt,'GREATER_THAN',index,-.3,-1210,660),
                maths(nt,'LESS_THAN',index,RULES-.7,-1210,495),-950,585)
    ink=maths(nt,'MULTIPLY',ink,valid,-745,760)
    if wear is not None:
        damaged=ramp_map(nt,wear,.27,.495,.46,1.,-930,1110)
        ink=maths(nt,'MULTIPLY',ink,damaged,-678,884)
    return mix(nt,stock,'5F7983',ink,-650,440)


def underleaf(i,col):
    mat=material('Leaf.%02d'%i,col,.80)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    flat=node(nt,'Attribute',-2700,950,'Print register')
    flat.attribute_name=PREFIX+'Rest'
    split=node(nt,'SeparateXYZ',-2450,900)
    plug(nt,flat.outputs['Vector'],split.inputs[0])
    x,y,thumb=split.outputs[:3]
    fibre=noise(nt,mapping(nt,flat.outputs['Vector'],(1,.33,0),-1970,410),.46,-1760,410)
    tint=mix(nt,'594836','92816A',fibre,-1520,440)
    stock=mix(nt,col,tint,thumb,-1240,290)
    plug(nt,ink_lines(nt,x,y,stock,0.),p.inputs['Base Color'])
    return mat


def paper(writing):
    """A single skin for fibres, press marks, faded ink and the moving deposit."""
    mat=material('Buff','D4C59D',.81)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Specular IOR Level'].default_value=.28
    flat=node(nt,'Attribute',-2700,500,'Before folding')
    flat.attribute_name=PREFIX+'Rest'
    pos=flat.outputs['Vector']
    split=node(nt,'SeparateXYZ',-2400,920)
    plug(nt,pos,split.inputs[0])
    patch=node(nt,'TexImage',-2130,-50,'Compressed fibres')
    patch.extension='EXTEND'
    patch.image=mark_map(writing)
    # Use more texels per mm at the point. This inverts the map above.
    origin=(.054,.036,0.)
    excess=node(nt,'VectorMath',-3140,-130)
    excess.operation='MAXIMUM'
    plug(nt,pos,excess.inputs[0])
    excess.inputs[1].default_value=origin
    shift=node(nt,'VectorMath',-2960,-130)
    shift.operation='SUBTRACT'
    plug(nt,excess.outputs[0],shift.inputs[0])
    shift.inputs[1].default_value=origin
    coord=node(nt,'VectorMath',-2670,-35)
    coord.operation='MULTIPLY_ADD'
    plug(nt,shift.outputs[0],coord.inputs[0])
    coord.inputs[1].default_value=(-.75,-.75,0.)
    plug(nt,pos,coord.inputs[2])
    plug(nt,mapping(nt,coord.outputs[0],(1000/(MAP_WIDTH*MAP_PITCH),1000/(MAP_HEIGHT*MAP_PITCH),1),-2380,-20),patch.inputs[0])
    data=node(nt,'SeparateColor',-1780,-10)
    plug(nt,patch.outputs[0],data.inputs[0])
    dent,lead,wear=data.outputs[:3]
    grain=node(nt,'TexImage',-2150,420,'Photographed pulp')
    img=bpy.data.images.load(assets.path('acg_paper001','disp'),check_existing=False)
    img.name=PREFIX+'Pulp'
    img.colorspace_settings.name='Non-Color'
    img.pack()
    grain.image=img
    repeat=8.55
    plug(nt,mapping(nt,pos,(repeat,repeat*img.size[0]/img.size[1],1),-2440,420),grain.inputs[0])
    f=grain.outputs[0]
    tone=noise(nt,pos,21,-2170,-480)
    basecolor=mix(nt,'BFA97F','E2D7B9',tone,-1760,-520)
    # A shallow warm tooth with a few darker fibres. Use the measured aspect
    # of the paper map so pulp has the same scale across and along the page.
    pulp=ramp_map(nt,f,.21,.76,.40,1.,-1760,-800)
    stock=mix(nt,basecolor,pulp,.53,-1490,-530,'MULTIPLY')
    worn=ramp_map(nt,wear,.06,.51,.76,0,-1400,-840)
    stock=mix(nt,stock,'534E44',worn,-1060,-530)
    pressure=ramp_map(nt,dent,.06,.46,.441,0.,-1480,-220)
    stock=mix(nt,stock,'665C52',pressure,-840,-530)
    lip=ramp_map(nt,dent,.516,.69,0.,.267,-1510,-1310)
    stock=mix(nt,stock,'F9EDCB',lip,-660,-746)
    polish=ramp_map(nt,wear,.53,.86,0.,.105,-1170,-490)
    stock=mix(nt,stock,'75634E',polish,-568,-446)
    # Slight feathering of the printed rules into the fibres.
    wet=ramp_map(nt,f,.18,.78,-.000092,.000092,-2100,1400)
    stock=ink_lines(nt,split.outputs['X'],split.outputs['Y'],stock,wet,wear)
    # Exposed fibre ends scatter more light along the lip. A narrow
    # compressed line borders the cut on its way into the crushed fold.
    cut=node(nt,'Attribute',-2210,-1700,'Distance to loose edge')
    cut.attribute_name=PREFIX+'Margin'
    width=ramp_map(nt,f,.23,.72,-.00012,.00014,-1980,-1570)
    side=maths(nt,'ADD',cut.outputs['Fac'],width,-1770,-1670)
    fibre=ramp_map(nt,side,.00004,.00032,.92,0.,-1560,-1830)
    valley=ramp_map(nt,side,.00022,.00067,.47,0.,-1560,-1640)
    stock=mix(nt,stock,'715742',valley,-475,701)
    stock=mix(nt,stock,'FFECC6',fibre,-275,850)
    if writing:
        cutoff=node(nt,'Value',-1930,-870,'Writing front')
        for frame,dx,dy,*_ in WRITING_KEYS:
            cutoff.outputs[0].default_value=np.dot(ADVANCE,(TX+dx,TY+dy))*MM
            cutoff.outputs[0].keyframe_insert('default_value',frame=base.insert_frame(frame))
        animate_curve(nt,'Graphite laid down')
        set_writing_tangents(nt,deposit=True)
        advance=node(nt,'VectorMath',-1940,-1130)
        advance.operation='DOT_PRODUCT'
        plug(nt,pos,advance.inputs[0])
        advance.inputs[1].default_value=(*ADVANCE,0.)
        delta=maths(nt,'SUBTRACT',advance.outputs['Value'],cutoff.outputs[0],-1620,-1080)
        visible=ramp_map(nt,delta,.000084,.000237,1.,0.,-1270,-1060)
        lead=maths(nt,'MULTIPLY',lead,visible,-940,-970)
        stock=mix(nt,stock,'2D2B2A',lead,-320,440)
    plug(nt,stock,p.inputs['Base Color'])
    smooth=ramp_map(nt,wear,.48,.90,.83,.36,-900,120)
    rough=maths(nt,'ADD',smooth,ramp_map(nt,f,.15,.85,-.12,.12,-900,-140),-690,70)
    if writing:
        luster=maths(nt,'MULTIPLY',lead,.43,-1070,-1420)
        rough=maths(nt,'SUBTRACT',rough,luster,-400,100)
        plug(nt,luster,p.inputs['Metallic'])
        # Burnished fibres in the fresh line, appearing with the deposit.
        depth=maths(nt,'MULTIPLY',lead,.196,-790,-1510)
        dent=maths(nt,'SUBTRACT',dent,depth,-880,-1190)
    plug(nt,rough,p.inputs['Roughness'])
    scale=ramp_map(nt,wear,.52,.89,.279,.088,-1520,-350)
    micro=maths(nt,'MULTIPLY',f,scale,-1160,-330)
    height=maths(nt,'ADD',dent,micro,-720,-240)
    bump(nt,p,height,.345,-330,-150)
    return mat


# Pad geometry

def bell(a):
    return exp(-a*a)


def edge_xy(u,v,idx):
    """A set square would just enclose the stack. A knock buckled the cut
    edge locally, with a few slips of register away from the glued end."""
    side=1-v/H
    layer=(idx+1)/LEAVES if idx>=0 else 0
    x=.48+.99*v/H+u*(1-2.16/W)
    y=1.04+.0036*(W-u)+v*(1-2.23/H)
    y+=(H-.53-y)*((v/H)**3)
    s=STAGGER.get(idx,0.)
    x+=side*(.26+.29*sin(.81*idx)+s)*(1-u/W)
    # The loose leaves slipped at the knock. A thumb has pushed them
    # further apart either side of it. Preserve the contact at the dent.
    fan=FAN.get(idx,0)
    splay=min(1.,max(0.,(v-34.)/19.))
    exposed=bell((v-57.)/34.)*splay*splay*(3-2*splay)
    splay=min(1.,max(0.,(20.-v)/8.))
    near=bell(v/14.)*splay*splay*(3-2*splay)
    drift=({14:-.20,15:1.10,16:2.36,17:3.96}.get(idx,0)*exposed
           +{14:-.14,15:.65,16:1.29,17:2.4}.get(idx,0)*near)
    x+=(fan*side+drift*bell(u/28.))*(1-u/W)
    y+=fan*side*(u/W)*.11
    y-=side*(.19*sin(1.56*idx)+.61*s)
    x+=(.65+.35*layer)*bell(u/7.8)*(1.4*bell((v-29.5)/4.6)
              +.41*bell((v-32.0)/1.02)+.39*bell((v-25.)/1.2))
    x+=.053*sin(v*.82+idx*.18)*bell(u/8.)
    y+=bell(v/7.3)*(.79*bell((u-15.)/4.2)+.077*sin(u*.33+idx*.08))
    if idx==LEAVES-1:
        x+=1.16*bell(u/4.96)*bell((v-29.1)/5.1)
        x+=.35*bell(u/3.1)*bell((v-25.37)/1.24)
        x+=.5*bell(u/2.7)*bell((v-31.6)/.92)
        x+=.025*bell(u/2.5)*(sin(3.4*v)+.33*sin(8.1*v+u))
    if idx in CORNER_SHEETS:
        # A turned leaf has lost the crisp point of its square cut.
        upper=idx==LEAVES-1
        radius=3.13 if upper else 1.25
        # Just at the folded ear the two cuts separate, then close
        # back together at the dent. Leave the writing bed undisturbed.
        x+=((1.27 if upper else -.29)*bell((v-7.4)/10.9)
            +(.36 if upper else .4)*bell((v-17.8)/4.1))*bell(u/6.2)
        if upper:
            x+=bell(u/1.7)*bell((v-15)/7.5)*(.068*sin(v*3)+.036*cos(11*v))
        if u<radius and v<radius:
            a,b=1-u/radius,1-v/radius
            x+=radius*a*(1-sqrt(1-.5*b*b))
            y+=radius*b*(1-sqrt(1-.5*a*a))
        x+=.037*bell(u/1.9)*bell((v-8)/7.5)*sin(v*6.3+idx)
    return x,y


def curl(x,y,k):
    """Height above compressed centre in mm. Deformation grows towards
    the working corner. Keep a flat writing bed at the pressure point."""
    loose=exp(-max(0.,LEAVES-1-k)*.62-max(0.,LEAVES-2-k)*.72)
    out=min(1., max(0.,(max(abs(x-TX+6)-10, abs(y-TY-1)-5))/9))
    out*=out*(3-2*out)
    corner=max(0,1-(x/14.4+y/20))
    ripple=bell(x/9.6)*(.48+.14*sin(y*.45)+.10*sin(y*.20)+.19*bell((y-34.)/4.1))
    ripple+=bell(y/7.6)*(.24+.14*cos(x*.23)+.03*sin(.54*x))
    ripple+=bell((W-x)/12.)*(.11+.10*sin(y*.26))
    ripple+=.082+.078*sin(.153*x+.015*y)*sin(.180*y+.013*x)
    ripple+=(1.26*corner**1.65 if k in CORNER_SHEETS else .32*corner**1.6)
    if k==LEAVES-1:
        ripple+=.23*corner**2+.69*bell((x-2.)/1.85)*bell((y-25)/14.)
        ripple+=.63*bell((x-2.2)/2.7)*bell((y-34.)/6.)
        # Folds in the fibres around a compressed spot. A broad relaxed
        # buckle and a shorter crease cut obliquely, dying in the sheet.
        ripple+=1.41*bell((y-30.-.23*x)/.93)*bell((x-6)/7.4)
        ripple+=.87*bell((y-33.+.42*x)/.98)*bell((x-8)/6.4)
        ripple+=.88*bell((y-26.8+.32*x)/.81)*bell((x-6.3)/7.3)
        ripple+=.59*bell((y-32.7+.57*x)/.54)*bell((x-13.5)/8.1)
        ripple+=.19*bell((y-35.+.42*x)/1.11)*bell((x-11)/8.)
        ripple+=.29*bell((y-30.+.09*x)/2.33)*bell((x-16)/11.)
        ripple+=.33*bell((y-19.+.89*x)/.72)*bell((x-8)/8.)
        ripple+=1.26*bell((x-3.22)/2.39)*bell((y-25)/9.)
        ripple+=.72*bell((x-3.6)/1.71)*bell((y-16)/5.6)
    # Higher on the page two creases ease to a scallop at the loose
    # edge. The curvature of the underleaf keeps a small shadow gap.
    if k>=LEAVES-2 and y>36:
        free=min(1.,(y-36)/8)
        ripple+=free*bell((x-3.5)/6.0)*(.77+.47*sin(.26*y-.2))*bell((y-57.)/19.)
        if k==LEAVES-1:
            ripple+=free*.72*bell((y-42.2-.44*x)/1.44)*bell((x-8.8)/10.1)
            ripple+=free*.36*bell((y-58.+.15*x)/3.34)*bell((x-4.3)/12.4)
    ripple+=.56*bell((x+1)/3.6)*bell((y-29.5)/2.4)
    ripple-=.16*bell((x-4)/2.2)*bell((y-29.5)/5.8)
    # An old bend running in from the bottom left of the pad. The leaves
    # above it rise together, easing out under the pressure of the wrist.
    ripple*=loose
    if k>=7:
        ripple+=.192*bell((x-15.)/13.8)*bell((y-.8)/8.6)
    return ripple*out*(1-(y/H)**2)


def turn_corner(x,y,z,k):
    """Arc instead of a kink. Roll about a crease diagonal to the cut.
    A little of the same set carried over to the next sheet."""
    if k not in CORNER_SHEETS:
        return x,y,z
    a=.75 if k==LEAVES-1 else .91
    run=(18.6 if k==LEAVES-1 else 16.2)-cos(a)*x-sin(a)*y
    if run<=0.:
        return x,y,z
    radius=7.3 if k==LEAVES-1 else 6.9
    angle=min(.614 if k==LEAVES-1 else .51,run/radius)
    end=run-angle*radius
    offset=run-(radius*sin(angle)+end*cos(angle))
    rise=radius*(1-cos(angle))+end*sin(angle)
    return x+offset*cos(a),y+offset*sin(a),z+rise


def buckled_lip(x,y,z,depth):
    """Short turn of the cut. The back of the page runs around the
    longer radius so the edge keeps its thickness in the bend."""
    run=8.13*bell((y-30.6)/8.65)+1.13*bell((y-22.4)/3.5)-x
    if run<=0:
        return x,y,z
    radius=1.84
    a=run/radius
    r=radius+depth
    return x+run-r*sin(a),y,z+r*(1-cos(a))


def panel(name,xs,ys,coords,thick,mat,edge,layer=None):
    """Quilt both skins and run a continuous cut around the edge."""
    grid=[coords(x,y) for y in ys for x in xs]
    n,m=len(xs),len(ys)
    p=len(grid)
    faces=[]
    for j in range(m-1):
        for i in range(n-1):
            a=j*n+i
            # Match diagonals on both sides of the thin leaf. Alternate
            # diagonals can poke through one another on a tight crease.
            faces.extend(((a,a+1,a+n+1,a+n),(a+p,a+p+n,a+p+n+1,a+p+1)))
    path=([i for i in range(n)] + [j*n+n-1 for j in range(1,m)]
          + [p-1-i for i in range(1,n)] + [j*n for j in range(m-2,0,-1)])
    rim=[(a,a+p,b+p,b) for a,b in zip(path,path[1:]+path[:1])]
    verts=grid+[(x,y,z-thick) for x,y,z in grid]
    bent=([turn_corner(x,y,z,layer) for x,y,z in verts]
          if layer in CORNER_SHEETS else verts)
    if layer==LEAVES-1:
        bent=[buckled_lip(x,y,z,thick if i>=p else 0.) for i,(x,y,z) in enumerate(bent)]
    ob=mesh(name,bent,faces+rim,[mat,edge],[0]*len(faces)+[1]*len(rim),smooth=True)
    if layer==LEAVES-1:
        # Rest coordinates take the ruled lines around the bent-over corner.
        rest=ob.data.attributes.new(PREFIX+'Rest','FLOAT_VECTOR','POINT')
        rest.data.foreach_set('vector',(np.asarray(verts,dtype=np.float32)*MM).ravel())
        margin=ob.data.attributes.new(PREFIX+'Margin','FLOAT','POINT')
        distances=np.minimum.outer(ys,xs).astype(np.float32)*MM
        margin.data.foreach_set('value',np.tile(distances.ravel(),2))
    elif layer is not None:
        # Slight differences of register and darkening on handled edges.
        dy=.60*sin(1.52*layer)-.24*cos(3*layer)
        printed=[(x*MM,(y+dy)*MM,.66*bell(xs[i%n]/.56)*(.7+.3*bell((y-25.)/24.)))
                 for i,(x,y,z) in enumerate(verts)]
        rest=ob.data.attributes.new(PREFIX+'Rest','FLOAT_VECTOR','POINT')
        rest.data.foreach_set('vector',np.asarray(printed,dtype=np.float32).ravel())
    for f in list(ob.data.polygons)[len(faces):]:
        f.use_smooth=False
    return ob


def chipboard():
    """Rounded backing board. The free front corner has swollen a fraction
    and the machine-cut edge is paler than the pressed face."""
    back=material('Board','836245',.82,texture=('BFA682',.46,.025,(.4,1,1.3)))
    side=material('Ply','A78864',.84,texture=('BDA681',.35,.04,(1,1,1.3)))
    # CCW contour. Keep the plane of support precisely on cue.
    contour=[]
    for x,y,r,a in ((1.84,1.84,1.84,pi),(W-.75,.75,.75,1.5*pi),
                    (W-.62,H-1.18,.62,0.),(.73,H-1.29,.73,.5*pi)):
        for j in range(8):
            t=a+j*pi/14
            contour.append((x+r*cos(t),y+r*sin(t),cos(t),sin(t)))
    verts,faces,idx=[],[],[]
    n=len(contour)
    for k,(z,off) in enumerate(((0.,.25),(.085,.06),(.19,0),(.94,0),(1.054,.057),(1.1,.20))):
        for j,(x,y,nx,ny) in enumerate(contour):
            turned=bell(x/4.)*bell(y/4.)
            radius=off+.031*turned*cos(3.27*j)
            verts.append((max(0.,x-nx*radius),max(0.,y-ny*radius),z))
            if k:
                a=(k-1)*n+j
                b=(k-1)*n+(j+1)%n
                faces.append((a,b,b+n,a+n))
                idx.append(1)
    faces.extend([tuple(reversed(range(n))),tuple(range(5*n,6*n))])
    ob=mesh('Back',verts,faces,[back,side],idx+[0,0],smooth=True)
    for f in ob.data.polygons[-2:]:
        f.use_smooth=False


def bulk():
    """Compact the remaining 90 or so sheets between board and opening leaves."""
    rng=random.Random(SEED+1)
    colors=['BEAE8F','C2B393','BAAD95','BCAB90','C3B391','C6BA9D','BFAD8E']
    mats=[material('Cut.%d'%i,c,.81) for i,c in enumerate(colors)]
    path=([(W*i/51.,0.) for i in range(51)]+[(W,H*i/23.) for i in range(23)]
          +[(W*(1-i/17.),H) for i in range(17)]+[(0.,H*(1-i/68.)) for i in range(68)])
    q=len(path)
    pts,faces,idx=[],[],[]
    n=BLOCK_LAYERS
    contour=[(*edge_xy(u,v,-2),1-v/H) for u,v in path]
    for j in range(n+1):
        slip=rng.uniform(-.029,.042)+.095*sin(.28*j+.23)+.051*cos(.79*j)
        # Seat three microns into the glued backing to avoid coplanar faces.
        h=1.097+(TZ-LEAVES*LEAF_SPACING-1.097)*j/n
        for i,(x,y,fac) in enumerate(contour):
            pts.append((x+slip*fac+.10*sin(j*.35)*fac, y+slip*fac, h+(.008*sin(i+j) if j else 0.)))
            if j:
                a=(j-1)*q+i
                b=(j-1)*q+(i+1)%q
                faces.append((a,b,b+q,a+q))
        if j:
            idx.extend([rng.randrange(len(mats))]*q)
    faces.extend((tuple(reversed(range(q))),tuple(range(n*q,(n+1)*q))))
    mesh('Pressed',pts,faces,mats,idx+[1,2])


def glue():
    mat=material('Size','856345',.54,texture=('C0A281',.9,.032,(.3,1,1)))
    n=40
    panel('Bound',[W*i/n for i in range(n+1)],[0,1],
          lambda x,v:(1.5+x*(W-2.22)/W,H-.62+.62*v,D-.03+.069*sin(x*2.25)),
          TZ-1.37,mat,mat)


def sheets(writing):
    mats=[underleaf(i,col) for i,col in enumerate(
          ['BFAE8F','CAB994','C5B085','DAD0AD','BEAB8B','CEBB98'])]
    edge=material('Fray','B5A383',.87,texture=('FFF0CA',.38,.017,(1,1,2.4)))
    page=paper(writing)
    for k in range(LEAVES):
        is_top=(k==LEAVES-1)
        def surf(u,v):
            x,y=edge_xy(u,v,k)
            return x,y,TZ-(LEAVES-1-k)*LEAF_SPACING+curl(x,y,k)
        xs=[0,.4,1.,1.8,3.,4.5,6.5,9.,12.,16.,20.,25.,32.,42.,56.,74.,92.,120.,150.,185.,202.,211.,W]
        ys=[0.,.7,1.5,2.8,5.,8.,12.,16.,19.,21.,23.,25.,27.,28.,29.,30.,31.,32.,33.,35.,37.,40.,44.,49.,56.,65.,78.,92.,108.,127.,H]
        if k==LEAVES-2:
            xs=[0,.19,.46]+list(np.arange(.75,16,.75))+list(np.arange(16.,W,4.7))+[W]
            ys=list(np.arange(0.,38.,1.))+list(np.arange(39.,H,6.1))+[H]
        if is_top:
            xs=(list(np.linspace(0,12,41))+list(np.linspace(12.4,23,28))+
                list(np.linspace(23.8,65,53))+list(np.linspace(66,W,28)))
            ys=(list(np.linspace(0,19,37))+list(np.linspace(19.34,35,48))+
                list(np.linspace(35.5,43,12))+list(np.linspace(44,H,32)))
        mat=page if is_top else mats[(k*7+k//3)%len(mats)]
        ob=panel('Page' if is_top else 'Folio.%02d'%(k+1),xs,ys,surf,LEAF_THICKNESS,mat,edge,k)
        if is_top:
            raised_edge(ob,len(xs),ys,edge)
            return ob


def raised_edge(page,n,ys,stock):
    """Loose ends where a thumb caught the cut. Start each bundle
    inside the skin of the actual turned edge, pointing along the tear."""
    rng=random.Random(SEED+47)
    points,faces=[],[]
    for y,count,slope in [(3.4,5,-.83),(14.7,9,.67),(22.8,6,-.55),(24.1,4,.34)]:
        for _ in range(count):
            i=np.interp(y+rng.uniform(-.77,.77),ys,range(len(ys)))
            j=int(i)
            u,v=(page.data.vertices[k*n].co/MM for k in (j,j+1))
            x0,y0,z0=u.lerp(v,i-j)
            length=rng.uniform(.16,.65)
            rise=rng.uniform(.07,.24)
            angle=slope+rng.uniform(-.27,.27)
            gauge=rng.uniform(.018,.055)
            a=len(points)
            for t in (0.,.33,.68,1.):
                x=x0+.032-length*t*cos(angle)
                y1=y0+length*t*sin(angle)
                z=z0-.04+rise*sin(1.9*t)
                r=gauge*(1.1-t)
                points.extend([(x,y1-r,z),(x,y1+r,z+r),(x,y1+r,z-r)])
            for k in range(a,a+9,3):
                for j in range(3):
                    b,c=k+j,k+(j+1)%3
                    faces.append((b,c,c+3,b+3))
    mesh('Lint.edge',points,faces,stock,smooth=True)


def paper_surface(ob):
    """Use the actual bent sheet under the debris, including the contact
    of a roll's two ends on different slopes of the wrinkled paper."""
    tree=BVHTree.FromPolygons([v.co for v in ob.data.vertices],
                              [f.vertices[:] for f in ob.data.polygons])
    def level(x,y):
        pt=tree.ray_cast((x*MM,y*MM,.035),(0,0,-1))[0]
        return pt.z/MM
    return level


def recover(ob):
    """Two tenths of a millimetre at the old pressure point. The free
    edge gives a little more. Deflect its two surfaces and all the particles
    on them by the same field, leaving the writing bed level through f6."""
    coords=np.empty(len(ob.data.vertices)*3,dtype=np.float32)
    ob.data.vertices.foreach_get("co",coords)
    x,y=coords[0::3]/MM,coords[1::3]/MM
    height=.204*np.exp(-((x-42+.26*(y-18))/14.1)**2-((y-17.2)/9.77)**2)
    height+=.268*np.exp(-((x-23.)/17.82)**2-((y-4.9)/9.8)**2)
    if height.max()<.002:
        return
    ob.shape_key_add(name=PREFIX+'Pressed down')
    key=ob.shape_key_add(name=PREFIX+'Free leaf')
    coords[2::3]+=MM*height
    key.data.foreach_set('co',coords)
    shape=ob.data.shape_keys
    shape.name=ob.name+' flex'
    for f,v in [(6,0.),(7,.54),(8,1.),(10,.836),(13,.91),(16,.9)]:
        key.value=v
        key.keyframe_insert(data_path='value',frame=base.insert_frame(f))
    animate_curve(shape,ob.name[len(PREFIX):]+' pressure release')


def scatter_grit(ob):
    """A stubborn speck nudged aside as the pencil brakes. Travel is
    entirely in the level part of the paper before the sheet releases."""
    for f,dx,dy in [(4.47,-1.13,.94),(4.625,-.958,.825),(5,-.572,.5),
                    (5.25,-.411,.323),(5.5,-.26,.18),(6,-.056,.025),(6.4,0,0)]:
        ob.location=Vector(PAD_ORIGIN)+Vector((dx*MM,dy*MM,0))
        ob.keyframe_insert('location',frame=base.insert_frame(f))
    animate_curve(ob,'Loose scale')


def crumbs(level,writing):
    rng=random.Random(SEED+2)
    coal=material('Specks',shared.CARBON,.47,.18)
    for j,(x,y,r) in enumerate(CRUMBS):
        z=level(x,y)
        pts=[]
        for k in range(2):
            for i in range(7):
                a=i*tau/7
                rad=r*rng.uniform(.71,1.36)*(1-.38*k)
                pts.append((x+rad*cos(a),y+rad*.72*sin(a),z-.015+k*r*rng.uniform(.6,1.14)))
        faces=[(i,(i+1)%7,(i+1)%7+7,i+7) for i in range(7)]
        flake=mesh('Crumb.%d'%j,pts,faces+[tuple(range(7,14))],coal)
        if j==2 and writing:
            scatter_grit(flake)


    # Carbon flakes closest to the beginning and the stop have travelled
    # least. Several much smaller grains were swept away with the eraser.
    for j,(x,y,direction) in enumerate(POWDER):
        pts,faces=[],[]
        for i in range(12 if j else 15):
            dx=rng.uniform(-1.,1.48)
            u=x+dx
            v=y+direction*dx+rng.uniform(-.52,.52)
            if j==0 and u<30.4:
                v=min(v,21.21)
            h=level(u,v)
            size=rng.uniform(.036,.103)
            a=len(pts)
            for k in range(5):
                q=tau*k/5
                r=rng.uniform(.52,1.48)*size
                pts.append((u+r*cos(q),v+.65*r*sin(q),h-.004))
            pts.append((u+.23*size,v-.21*size,h+.65*size))
            faces.extend((a+k,a+(k+1)%5,a+5) for k in range(5))
        mesh('Dust.%d'%j,pts,faces,coal)


def eraser_rolls(level):
    """Grey at the tip, lighter inside. Thin curled rubber along the sweep
    of an old erasure, pressed flat underneath and broken at both ends."""
    rng=random.Random(SEED+175)
    rubber=material('Abraded','B19882',.82,texture=('DBBEA2',.156,.022,(1,1,1)))
    grey=material('Spent','695C56',.72,texture=('A6927B',.114,.018,(1,1,1)))
    tint=material('Fresh','CC9B83',.82,texture=('DDC2A7',.217,.015,(1,1,1)))
    pts,faces,indices=[],[],[]
    def fragment(x,y,length,radius,heading):
        n=6
        arc=rng.uniform(-1.3,1.3)
        phase=rng.random()*tau
        m=rng.choice((0,0,1,2))
        # A short curved tube with a pinched tip, crumbly seam and
        # a darker streak of lead rolled into one side.
        for i in range(7):
            t=i/6.
            p=length*(t-.5)
            q=radius*(arc*sin(pi*t)+.16*sin(1.56*pi*t+phase))
            u,v=x+cos(heading)*p-sin(heading)*q,y+sin(heading)*p+cos(heading)*q
            h=level(u,v)
            r=radius*(.28+.72*sin(pi*t)**.52)*rng.uniform(.87,1.21)
            a=len(pts)
            for k in range(n):
                b=tau*k/n+.46*t+phase
                side=r*cos(b)*rng.uniform(.76,1.21)
                height=max(-.012,r*(.69+sin(b)*rng.uniform(.82,1.12)))
                pts.append((u-sin(heading)*side,v+cos(heading)*side,h+height))
            if i:
                for k in range(n):
                    f=a+k
                    g=a+(k+1)%n
                    faces.append((f-n,g-n,g,f))
                    indices.append(1 if k==2 or (i==1 and k<4) else m)
            else:
                faces.append(tuple(reversed(range(a,a+n))))
                indices.append(1)
        faces.append(tuple(range(a,a+n)))
        indices.append(m)
    for i,(x,y,length,r,angle) in enumerate(RUBBINGS):
        fragment(x,y,length,r,angle)
        for j in range((5,2,4,2)[i]):
            u=x+rng.choice((-1,1))*(.4*length+rng.uniform(.58,2.4))
            v=y+rng.uniform(-1.24,1.24)
            if i==0:
                v=min(v,20.9)
            if i==1:
                v=max(v,26.95)
            length2=rng.uniform(.26,.66)
            fragment(u,v,length2,length2*rng.uniform(.12,.24),angle+rng.uniform(-1.5,1.5))
    mesh('Rubbings',pts,faces,[rubber,grey,tint],indices,smooth=True)


def lifted_pulp(level):
    rng=random.Random(SEED+3)
    fibre=material('Fluff','E0D5BA',.84)
    for j,(x,y,n) in enumerate(FIBRES):
        pts,faces=[],[]
        for i in range(n):
            a=rng.random()*tau
            u=x+rng.gauss(0,.35)
            v=y+rng.gauss(0,.14)
            z=level(u,v)
            le=rng.uniform(.17,.76)
            height=rng.uniform(.058,.195)
            start=len(pts)
            for t in (0,.25,.5,.75,1.0):
                for side in (-1,1):
                    r=side*(.022-.014*t)
                    pts.append((u+le*t*cos(a)-r*sin(a),v+le*t*sin(a)+r*cos(a),
                                z-.006+height*sin(2.7*t)))
            for p in range(start,start+8,2):
                faces.append((p,p+2,p+3,p+1))
        mesh('Lint.%d'%j,pts,faces,fibre,smooth=True)


# Pencil geometry and finishes

# In the uncut cone coordinate system, the contact ellipse has this centre.
S_MAX=FLAT/(sin(INCLINE)-LEAD_SLOPE*cos(INCLINE))
S_MIN=FLAT/(sin(INCLINE)+LEAD_SLOPE*cos(INCLINE))
CY=LEAD_SLOPE*(S_MIN-S_MAX)/2
CZ=(S_MAX+S_MIN)/2


def along(angle,r,z):
    return r*cos(angle),r*sin(angle)-CY,z-CZ


def shell(name,rings,mats,labels,parent=None,caps=(None,None)):
    """Rings progress from point to rubber. A ring can travel along the
    axis as well as around it, especially at the cut through the flats."""
    v,f,m=[],[],[]
    for j,r in enumerate(rings):
        n=len(r)
        v.extend(r)
        if j:
            for i in range(n):
                a=(j-1)*n+i
                b=(j-1)*n+(i+1)%n
                f.append((a,b,b+n,a+n))
                m.append(labels[j-1])
    if caps[0] is not None:
        f.append(tuple(reversed(range(n))))
        m.append(caps[0])
    if caps[1] is not None:
        f.append(tuple(range(len(v)-n,len(v))))
        m.append(caps[1])
    ob=mesh(name,v,f,mats,m,parent=parent,smooth=True)
    for face in list(ob.data.polygons)[n*(len(rings)-1):]:
        face.use_smooth=False
    return ob


def circle(samples=N_RADIAL):
    return [i*tau/samples for i in range(samples)]


def cut(angle):
    # Chatter where the sharpener hit the harder core.
    return (5.25+.134*cos(angle+.48)+.124*sin(angle*5-.2)+.044*sin(angle*13.)
            +.055*sin(26*angle-.33)+.32*bell((angle-2.51)/.19))


def lead_edge(t,z):
    return z*LEAD_SLOPE+.008*sin(t*6+z*.16)+.005*cos(11*t-1.)


def graphite_mat():
    mat=material('Graphite','343333',.38,.47)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    pos=node(nt,'TexCoord',-1970,160).outputs['Object']
    smooth=node(nt,'Attribute',-1530,650,'Worn planes')
    smooth.attribute_name=PREFIX+'Lap'
    wear=smooth.outputs['Fac']
    grain=noise(nt,mapping(nt,pos,(1,1,.42),-1760,180),.21,-1500,205,2.)
    cuts=noise(nt,mapping(nt,pos,(.112,.10,1.),-1780,-255),.11,-1530,-285,2.)
    graphite=mix(nt,'1B1919','4F4D51',grain,-1030,460)
    silver=mix(nt,'817E8C','D6D0C9',cuts,-1010,220)
    plug(nt,mix(nt,graphite,silver,wear,-500,490),p.inputs['Base Color'])
    teeth=ramp_map(nt,grain,.22,.82,.51,.31,-960,-70)
    shine=maths(nt,'MULTIPLY',wear,.245,-790,-330)
    plug(nt,maths(nt,'SUBTRACT',teeth,shine,-470,-50),p.inputs['Roughness'])
    plug(nt,ramp_map(nt,wear,.11,.84,.35,.60,-480,210),p.inputs['Metallic'])
    ribs=maths(nt,'ADD',grain,cuts,-910,-760)
    bump(nt,p,ribs,.014,-440,-435)
    return mat


def core():
    lead=graphite_mat()
    lap=material('Burnish','57565A',.20,.73)
    rings=[]
    wear=[]
    # The primary face is parallel to the page. Round off the tiny worn lip.
    for j in range(12):
        ring=[]
        for t in circle():
            s=FLAT/(sin(INCLINE)+LEAD_SLOPE*cos(INCLINE)*sin(t))
            end=cut(t)
            z=[s,s+.058,s+.134,1.67,1.88,2.28,2.85,3.36,3.97,4.47,end-.1,end][j]
            if j==0:
                r=s*LEAD_SLOPE-.021
                z=FLAT/sin(INCLINE)-r*sin(t)/math.tan(INCLINE)
            elif j==1:
                r=z*LEAD_SLOPE-.006
            else:
                r=lead_edge(t,z)
                # Planes left by previous wear as the pencil turned.
                flake=max(0.,1-((t-2.23+.092*(z-2.3))/.38)**2)
                chip=max(0.,1-((t-3.43-.09*(z-2.1))/.28)**2)
                r-=(.048*flake+.030*chip)*bell((z-2.5)/1.70)*min(1.,end-z)
                r-=.032*bell((t-1.03)/.18)*bell((z-3.49)/.47)*min(1.,end-z)
            polished=bell((t-2.17+.05*(z-2.25))/.255)*bell((z-2.47)/1.83)
            polished+=.76*bell((t-3.38)/.31)*bell((z-1.77)/1.35)
            polished+=.18*bell((t-1.60)/.22)*bell((z-3.9)/1.1)
            wear.append(polished*(.85+.15*cos(31*t+3.8*z)))
            ring.append(along(t,r,z))
        rings.append(ring)
    ob=shell('Point',rings,[lead,lap],[1,1]+[0]*9,caps=(1,None))
    data=ob.data.attributes.new(PREFIX+'Lap','FLOAT','POINT')
    data.data.foreach_set('value',np.asarray(wear,dtype=np.float32))
    return ob


def radial(t):
    """Each corner is a circular fillet tangent to both flats. A slight
    uneven thickness to the coating changes the reflection on each face."""
    turn=tau/N_FLATS
    off=(t+FLAT_ANGLE)%turn-.5*turn
    reach=turn/2-abs(off)
    r=.655+.07*sin(2*t+1.2)+.037*sin(4*t)
    h=3.350+.026*cos(3*t-.4)+.022*sin(2*t+.33)
    centre=(h-r)/cos(.5*turn)
    if abs(off)>atan2((h-r)*math.tan(.5*turn),h):
        return centre*cos(reach)+sqrt(max(0,r*r-(centre*sin(reach))**2))
    return h/cos(off)


def cut_end(t):
    return ((radial(t)-.089)/LEAD_SLOPE + .30*sin(t-1.22)+.21*cos(t*3.)
           +.088*sin(16.*t+.4)+.043*sin(41.*t+1.)+.041*cos(56.*t))


def cedar_mat():
    """Two grooved slats, a trace of dark glue, open longitudinal pores and
    a gentle rotary cut across the grain. Most texture survives on the bevel."""
    mat=material('Cedar','CE9C72',.64)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    pos=node(nt,'TexCoord',-2380,480).outputs['Object']
    xyz=node(nt,'SeparateXYZ',-2110,750)
    plug(nt,pos,xyz.inputs[0])
    x,y,z=xyz.outputs[:3]
    tool=node(nt,'Attribute',-2340,-970,'Distance from graphite, clean blade tracks')
    tool.attribute_name=PREFIX+'Paring'
    detail=node(nt,'SeparateXYZ',-2110,-990)
    plug(nt,tool.outputs['Vector'],detail.inputs[0])
    u,plane,furrow=detail.outputs[:3]

    # The wood picked up lead dust as the blade came around.
    curl=noise(nt,mapping(nt,pos,(1.,.42,.064),-2080,400),.86,-1830,385)
    stock=mix(nt,'985936','ECC091',curl,-1410,435)
    slip=maths(nt,'MULTIPLY',x,.667,-1920,1430)
    seam=maths(nt,'ADD',y,slip,-1700,1430)
    seam=maths(nt,'SUBTRACT',seam,-CY*MM,-1500,1430)
    joint=maths(nt,'ABSOLUTE',seam,0,-1320,1430)
    line=ramp_map(nt,joint,.000012,.000117,.76,0.,-1030,1400)
    # Each half of the pencil was cut from a different strip of cedar.
    half=ramp_map(nt,seam,-.000035,.000035,0.,.255,-1190,1130)
    stock=mix(nt,stock,'F9DAA7',half,-1190,610)
    pale=mix(nt,stock,'654330',line,-960,590)
    fibre=noise(nt,mapping(nt,pos,(1.,.58,.028),-2140,-10),.158,-1860,-20,1.7)
    # Small, long slivers torn out by the blade, separated by rubbed fibres.
    dark=ramp_map(nt,fibre,.24,.455,.66,0,-1390,120)
    bare=mix(nt,pale,'6F3F29',dark,-740,490)
    burn=ramp_map(nt,fibre,.565,.78,0,.71,-1280,-300)
    bare=mix(nt,bare,'FFE4B7',burn,-530,490)
    smooth=ramp_map(nt,plane,.10,.85,0,.245,-1250,-580)
    bare=mix(nt,bare,'FFCE90',smooth,-555,280)
    # Two shallow score lines from the turning blade. They fade through the
    # cone, breaking up on the softer parts of the cedar.
    offset=maths(nt,'MULTIPLY',x,.27,-1890,1920)
    pos_z=maths(nt,'SUBTRACT',z,offset,-1630,1820)
    wave=ramp_map(nt,curl,.16,.82,-.00015,.00015,-1610,2300)
    edge_z=maths(nt,'ADD',pos_z,wave,-1390,2090)
    cuts=[]
    for i,(start,length) in enumerate(((.00707,.000122),(.01263,.000152))):
        delta=maths(nt,'SUBTRACT',edge_z,start,-1160,2300-i*350)
        dist=maths(nt,'ABSOLUTE',delta,0,-960,2300-i*350)
        cuts.append(ramp_map(nt,dist,0,length,1.,0.,-770,2300-i*350))
    crossing=maths(nt,'ADD',cuts[0],cuts[1],-545,2310)
    opening=ramp_map(nt,fibre,.31,.567,.91,0,-1020,1060)
    crossing=maths(nt,'MULTIPLY',crossing,opening,-320,2050)
    scrape=maths(nt,'MULTIPLY',crossing,.59,-520,1800)
    scrape=maths(nt,'ADD',scrape,furrow,-530,1400,True)
    bare=mix(nt,bare,'6C3F2A',scrape,-350,1030)
    grit=ramp_map(nt,fibre,.26,.74,-.052,.025,-1710,-940)
    from_core=maths(nt,'ADD',u,grit,-1390,-990)
    shade=ramp_map(nt,from_core,.0,.121,.75,0,-980,-1000)
    bare=mix(nt,bare,'3E332C',shade,-300,480)
    plug(nt,bare,p.inputs['Base Color'])
    rough=ramp_map(nt,fibre,.13,.76,.88,.56,-640,126)
    plug(nt,maths(nt,'SUBTRACT',rough,smooth,-390,128),p.inputs['Roughness'])
    scratch=noise(nt,mapping(nt,pos,(.134,.092,1.),-2050,-590),.134,-1680,-620,1.7)
    ridges=maths(nt,'MULTIPLY',scratch,.56,-1190,-770)
    grain=maths(nt,'ADD',ridges,fibre,-710,-370)
    scoops=maths(nt,'ADD',crossing,furrow,-650,-820)
    bump(nt,p,maths(nt,'SUBTRACT',grain,scoops,-545,-630),.055,-330,-190)
    return mat


def cedar(point):
    wood=cedar_mat()
    rings=[]
    paring=[]
    for j in range(BEVEL_STEPS+1):
        u=j/BEVEL_STEPS
        ring=[]
        for t in circle():
            near=cut(t)
            far=cut_end(t)
            z=near+(far-near)*u
            r0=lead_edge(t,near)
            r=r0+(radial(t)-.089-r0)*u
            # Short planes on the bevel, broadest where the blade bit deeply.
            clean=0.
            for angle,width,amount,skew in FACETS:
                distance=(t-angle+skew*(u-.5))/width
                if abs(distance)<1.:
                    strength=sin(pi*u)**.55
                    clean=max(clean,min(1.,(1-abs(distance))/.12)*strength)
                    r-=(1-distance*distance)*amount*strength
            # Fibres broke away at the ends of three strokes of the blade.
            score=.89*bell((t-2.18+.12*u)/.039)*bell((u-.76)/.155)
            score+=.68*bell((t-2.12+.14*u)/.021)*bell((u-.81)/.078)
            score+=.75*bell((t-2.92-.24*u)/.045)*bell((u-.24)/.115)
            score+=.51*bell((t-1.50+.24*u)/.036)*bell((u-.53)/.26)
            score*=min(1.,u*14,(1-u)*14)
            paring.append((u,clean,score))
            r-=score*.085
            chatter=.011*cos(11.3*z-2.*t)+.009*cos(17.5*z-5*t)
            r+=(.023*sin(11*t+.17*z)+.014*cos(5*t-.27*z)+chatter)*sin(pi*u)*(1-.77*clean)
            ring.append(along(t,r,z))
        rings.append(ring)
    ob=shell('Sharpened',rings,[wood],[0]*BEVEL_STEPS,point)
    data=ob.data.attributes.new(PREFIX+'Paring','FLOAT_VECTOR','POINT')
    data.data.foreach_set('vector',np.asarray(paring,dtype=np.float32).ravel())
    return ob


def lacquer_mat():
    mat=material('Ochre','99773E',.35)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    pos=node(nt,'TexCoord',-2200,80).outputs['Object']
    worn=node(nt,'Attribute',-1840,850,'Ridge wear')
    worn.attribute_name=PREFIX+'Wear'
    wear=worn.outputs['Fac']
    longitudinal=noise(nt,mapping(nt,pos,(1,1,.094),-1970,255),.54,-1720,380)
    under=noise(nt,mapping(nt,pos,(1,1,.118),-1970,-95),.153,-1720,-90)
    rubbed=noise(nt,pos,4.45,-1720,-540)
    paint=mix(nt,'84602D','B68A41',longitudinal,-1380,460)
    tint=ramp_map(nt,rubbed,.29,.66,.422,.005,-1170,-440)
    paint=mix(nt,paint,'593B2B',tint,-915,505)
    # Dirt at the broken rim where the coating has chipped through.
    # The fine tooth also breaks up the very edge of the worn paint.
    pits=noise(nt,pos,.173,-1650,-1090,1.4)
    tooth=ramp_map(nt,pits,.12,.79,-.23,.14,-1540,1100)
    damaged=maths(nt,'ADD',wear,tooth,-1310,1080)
    buff=ramp_map(nt,wear,.093,.42,0.,.63,-1320,800)
    paint=mix(nt,paint,'DBAA61',buff,-726,500)
    grime=ramp_map(nt,damaged,.39,.59,0.,.74,-1060,1250)
    paint=mix(nt,paint,'4D3020',grime,-620,950)
    flake=ramp_map(nt,damaged,.59,.79,0.,1.,-1020,820)
    cedar=mix(nt,'926948','FAD09A',pits,-875,1540)
    paint=mix(nt,paint,cedar,flake,-350,510)
    plug(nt,paint,p.inputs['Base Color'])
    pores=ramp_map(nt,under,.08,.91,.070,-.07,-1020,-120)
    gloss=ramp_map(nt,rubbed,.29,.66,.172,.354,-1000,-700)
    gloss=maths(nt,'ADD',gloss,pores,-770,-230)
    # A waxed corner polished by the grip still reflects the desk lamp.
    # At the broken edges the rough primer takes over from the varnish.
    matte=ramp_map(nt,wear,.32,.76,0.,.43,-670,110)
    gloss=maths(nt,'ADD',gloss,matte,-460,-150)
    plug(nt,gloss,p.inputs['Roughness'])
    plug(nt,ramp_map(nt,wear,.30,.85,.65,.00,-510,68),p.inputs['Coat Weight'])
    plug(nt,maths(nt,'MULTIPLY',gloss,.61,-250,-210),p.inputs['Coat Roughness'])
    height=maths(nt,'ADD',under,longitudinal,-910,-880)
    ht=maths(nt,'MULTIPLY',pits,1.52,-1160,-1135)
    height=maths(nt,'ADD',ht,height,-645,-1020)
    edge=maths(nt,'MULTIPLY',grime,2.15,-600,-1400)
    height=maths(nt,'SUBTRACT',height,edge,-420,-1090)
    bump(nt,p,height,.013,-310,-570)
    plug(nt,p.inputs['Normal'].links[0].from_socket,p.inputs['Coat Normal'])
    return mat


def barrel(point):
    enamel=lacquer_mat()
    primer=material('Undercoat','693C1E',.50,texture=('9E6C34',.25,.009,(1,1,1)))
    wood=material('Split','77422A',.68,texture=('F7CC91',.19,.021,(1,1,.07)))
    rings=[]
    wear=[]
    heights=(list(np.arange(21.,27.,.145))+[27.4,28.,28.82,29.63,30.8,31.27,31.72,32.13,32.33,32.55,32.93,33.56,
              34.31,34.92,36.,36.35,36.6,36.85,37.13,37.42,37.77,38.17,38.4,38.6,38.85,
              39.2,40.,41.,43.,49.,57.,68.,82.,95.,118.,139.,151.,155.])
    for j in range(5+len(heights)):
        ring=[]
        for t in circle():
            angle,width,length=CHIPS[0]
            loss=length*bell((t-angle)/width)*(.88+.16*cos(t*73.)+.21*sin(102*t))
            loss+=.48*bell((t-angle-.15)/.050)+.88*bell((t-angle+.12)/.036)
            a=cut_end(t)
            if j<5:
                z=[a,a+.18+loss,a+.265+loss,a+.59+loss,a+.94+loss][j]
            else:
                z=heights[j-5]
            r=radial(t)+[ -.089,-.039,-.013,0.,.001][min(j,4)]
            # A second missing scale on an arris, with its own primer rim.
            angle,width,length=CHIPS[1]
            d=(t-angle+.051*(z-24.2)+.019*sin(7*z))/width
            v=(z-24.2)/length
            scar=(1.09-d*d-v*v+.31*sin(17*z)+.26*sin(127*t))/.51
            scar+=.89*bell((t-angle-.071)/.042)*bell((z-25.09)/.67)
            scar=min(1.,max(0.,scar))
            # Small, hand-polished hollows. Never score every flat.
            ridge=bell((((t+FLAT_ANGLE+.5*tau/N_FLATS)%(tau/N_FLATS))-.5*tau/N_FLATS)/.089)
            buff=ridge*(.13+.27*bell((z-30.)/11.)*(.68+.25*sin(z*2.42)+.18*cos(4*t-z*.31)))
            # Two small dents from the clip of another pencil. Deform the
            # reflection on the lacquer and leave the cedar covered.
            dent=bell((t-1.86-.163*(z-36.8))/.178)*bell((z-36.8)/.44)
            dent+=.64*bell((t-1.81-.152*(z-38.55))/.114)*bell((z-38.55)/.31)
            dent+=.8*bell((t-2.83+.034*(z-25.62))/.11)*bell((z-25.6)/.56)
            if j>=4:
                r+=(.009*cos(6*t+z*.35)+.011*sin(t*3+z*.14))
                r-=.108*scar+.037*buff+.067*bell((t-2.04)/.20)*bell((z-32.3)/1.46)
                r+=.028*bell((t-1.8)/.43)*sin(.431*z+1.9*t)
                r+=.0014*cos(t*23+z*.27)-.063*dent
            scuff=.57*bell((t-2.81-.026*(z-27.))/.052)*bell((z-27.)/1.82)
            scuff+=.41*bell((t-2.72-.021*(z-27.))/.026)*bell((z-26.5)/1.35)
            scuff+=.37*bell((t-3.205+.013*(z-23.1))/.07)*bell((z-23.1)/1.24)
            # A diagonal scratch through the gloss, worn through at one end.
            scuff+=1.01*bell((t-2.49+.12*(z-32.33))/.033)*bell((z-32.33)/1.82)
            scuff+=.66*bell((t-2.60+.09*(z-32.33))/.031)*bell((z-32.33)/1.22)
            wear.append(max(scar,buff,scuff,.594*dent))
            ring.append(along(t,r,z))
        rings.append(ring)
    ob=shell('Lacquer',rings,[enamel,primer,wood],[2,1]+[0]*(len(rings)-3),point)
    values=ob.data.attributes.new(PREFIX+'Wear','FLOAT','POINT')
    values.data.foreach_set('value',np.asarray(wear,dtype=np.float32))
    return ob


def ferrule(point):
    mat=material('Rolled metal',shared.DURAL,.36,.78,('888276',.40,.016,(1,1,1.25)))
    profile=[(154.3,3.94),(154.39,4.0),(154.56,4.01),(154.69,3.9),(154.93,3.89)]
    for z in (155.4,156.63,159.90,163.68,165.13):
        profile.extend([(z-.32,3.89),(z-.22,3.84),(z,3.74),(z+.18,3.83),(z+.28,3.89)])
    profile.extend([(166.08,3.89),(166.28,3.97),(166.49,3.96),(166.64,3.76),(166.64,3.4)])
    rings=[[along(t,r+.041*sin(24*t)*bell((z-160.)/2.4),z) for t in circle(N_TAIL)]
           for z,r in profile]
    shell('Ferrule',rings,[mat],[0]*(len(rings)-1),point,(0,0))


def eraser(point):
    """A rubber worn at an angle from one side, with a dusty bevel."""
    mat=material('Rubber','9D6253',.80)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    pos=node(nt,'TexCoord',-1770,60).outputs['Object']
    worn=node(nt,'Attribute',-1380,720,'Rubbed end')
    worn.attribute_name=PREFIX+'Smear'
    fibre=noise(nt,pos,.58,-1430,225)
    stock=mix(nt,'945547','C4866E',fibre,-1040,260)
    ash=mix(nt,'534339','BC8271',fibre,-1010,-20)
    weight=maths(nt,'MULTIPLY',worn.outputs['Fac'],
                 ramp_map(nt,fibre,.18,.7,1.28,.67,-1120,720),-775,730,True)
    plug(nt,mix(nt,stock,ash,weight,-390,440),p.inputs['Base Color'])
    plug(nt,ramp_map(nt,fibre,.09,.82,.95,.64,-420,100),p.inputs['Roughness'])
    bump(nt,p,fibre,.065,-350,-145)
    profile=[(-8.45,3.35),(-7.19,3.37),(-6.52,3.48),(-3.3,3.42),
             (-2.07,3.29),(-1.65,3.09),(-1.36,2.65),(-1.14,2.31),
             (-1.0,1.83),(-.906,1.22),(-.836,.8),(-.790,.35),(-.78,.09)]
    rings=[]
    smear=[]
    for i,(dz,r) in enumerate(profile):
        a=min(1.,i/5.)
        ring=[]
        for t in circle(N_TAIL):
            scuff=min(1.,max(0.,(i-4)/4.))
            chip=bell((t-2.95)/.29)*bell((r-2.07)/.38)
            rad=r*(1+a*(.016*cos(7*t+.4)+.007*sin(21*t)))
            height=.42*r*cos(t+1.21)+.031*r*sin(5*t)-.11*chip
            z=PENCIL_LENGTH+dz+CZ+a*height
            ring.append(along(t,rad,z))
            smear.append(scuff*(.58+.38*cos(t-.84)+.14*sin(6*t+r)))
        rings.append(ring)
    ob=shell('Eraser',rings,[mat],[0]*(len(rings)-1),point,(None,0))
    attribute=ob.data.attributes.new(PREFIX+'Smear','FLOAT','POINT')
    attribute.data.foreach_set('value',np.asarray(smear,dtype=np.float32))


def write(point):
    """Insert-local frames become keys on the core. No constraints or handlers.
    The writing flat travels in two dimensions, so check normal displacement
    with closeup.contact.slip while allowing the deliberate lateral travel.
    """
    for f,x,y,z,yaw,tilt,roll in GESTURE:
        point.location=base.cue(base.PENCIL_TIP[0]+x*MM,base.PENCIL_TIP[1]+y*MM,base.PENCIL_TIP[2]+z*MM)
        # Rotation about the actual contact, with follow-through in the shaft.
        rot=Euler((pi/2-INCLINE-radians(tilt),0,YAW+pi/2+radians(yaw))).to_matrix()
        point.rotation_euler=(rot @ Euler((0,0,radians(roll))).to_matrix()).to_euler()
        for path in ('location','rotation_euler'):
            point.keyframe_insert(data_path=path,frame=base.insert_frame(f))
    animate_curve(point,'Stop and lift')
    set_writing_tangents(point)
    f0,f1=base.insert_frame(1),base.insert_frame(6)
    up,down=contact.slip(point,base.cue(*base.PENCIL_TIP),(0,0,1),frames=(f0,f1))
    print('NOTES graphite contact, f%d to f%d, gap %.4f mm, depth %.4f mm'%(f0,f1,up/MM,down/MM))


def build():
    global collection
    collection=bpy.data.collections.new('NOTES')
    bpy.context.scene.collection.children.link(collection)
    writing=base.shot_id()=='S3'
    chipboard()
    bulk()
    glue()
    page=sheets(writing)
    level=paper_surface(page)
    crumbs(level,writing)
    eraser_rolls(level)
    lifted_pulp(level)
    if writing:
        for piece in collection.objects:
            if piece==page or piece.name.startswith(('NOTES_Dust','NOTES_Crumb','NOTES_Lint','NOTES_Rubbings')):
                recover(piece)
        point=core()
        cedar(point)
        barrel(point)
        ferrule(point)
        eraser(point)
        write(point)
