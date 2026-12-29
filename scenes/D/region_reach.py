"""001, port station. A hand on the four thrust levers.
Construction uses millimetres from the row of cap centres. Everything is
converted back to the common deck frame at the mesh boundary.

Edit PIP and DIP to change the reflected contours, then check f1, 29, 43, 57
in the Mach pane. Pad positions come from base.cap_touch and PAD_DROP. Hand
translation and articulated pose are distinct animation IDs. For a change of
grip keep take_pressure downstream of root relaxation. The same cloth map
poses both the master sleeve and the light lockstitches. No runtime rig.
"""
import math
from math import pi, tau, sin, cos, exp, sqrt, radians
import random
import bpy
import numpy as np
from mathutils import Vector, Matrix
import base as B
import shared, craft

SEED = 37604
VELLUS_COUNT = 166
FINGERS = ('Index', 'Middle', 'Ring', 'Little', 'Thumb')
# Neutral grip. Rows below run from the index to the little finger.
# MCP = base knuckle, PIP = first interphalangeal joint, DIP = second.
MCP = ((11,-32,32), (10,-10,36), (17,12,33), (26,32,30))
PIP = ((-25.9,-37.8,29.6), (-32.9,-10.8,32.4), (-25.2,17.1,27.6), (-10.9,41.2,23.4))
DIP = ((-29.4,-42.6,8.6), (-28.7,-9.47,2.4), (-28.1,20.06,8.23), (-23.9,49.75,14.4))
THUMB = ((79,-53,49),(55,-75,38),(35,-67,27),(19.9,-58,17.8))
PAD_OFFSET = (-12.94, -2.15, 4.0, 9.1)
PAD_RADII = (8.94, 9.54, 8.86, 7.93, 11.3)
# Extra hook at the tips in mm. The ring finger trails the middle and
# the little finger lies farther out across the last cap.
TIP_CURL = (-.73, -.19, -1.77, .48)
AGE_SPOTS = ((.426,.586),(.594,.915),(.716,.759))
PIP_LOOPS = (.802,.87,.917,.947,.975,.986,1.012,1.043,1.072,1.105,1.16,1.19)
# In frames and degrees. These particular shifts preserve four silhouettes
# from the off-axis virtual viewpoint as the hand breaks contact.
DELAY = (1.48, 1.66, .88, -.73, -.62)
UNHOOK = ((33.1, 47.3), (31.6, 49.7), (34.22, 51.88), (36.1, 53.27), (31.1, 49.))
SPLAY = (7.24, -4.73, -3.79, 2.81)
# Ease the two leading fingers apart as the index straightens. A little
# flexion at the last two MCPs keeps the ulnar side hooked on the way up.
RETRACT = (3.18,-1.82,.29,7.93)
KNUCKLE = (3.5,6.18,.22,-9.19)
EXTEND_PIP = (45., 39.5, 36., 32.)
EXTEND_DIP = (22, 21, 22, 14)
# Counts along shoulder, reinforcement, each longitudinal seam, red cuff,
# exposed shirt, and the three sides of the fastening tab.
STITCH_COUNT = (118, 94, 137, 69, 72, 63, 11, 11, 9)
QUARTER = 8                 # divisions of each side of the web grid
PALM_ROWS = 48
RINGS = 72                  # arm circumference
ARM_STEPS = 209
HAND_POSES = (1, 8, 18, 24, 28, 30, 32, 34, 37, 40, 43, 45, 49, 54, 59, 67, 75, 84)
CLOTH_POSES = (1, 6, 8, 12, 15, 19, 23, 28, 31, 34, 37, 40, 43, 45, 49, 54, 59, 66, 75, 84)
P = 'REACH_'
CAP = B.LEVER_TOP


def mm(x):
    return np.array(x - CAP) * 1000


WR, EL, SH, HIT = map(mm, (B.WRIST, B.ELBOW, B.SHOULDER, B.HAND))
UPPER, LOWER = (B.ELBOW-B.SHOULDER).length*1000, (B.WRIST-B.ELBOW).length*1000
FIRST_RED = shared._linear(shared.TEST_RED)[:3]
DERMIS = np.array([.404, .171, .100])
BLUSH = np.array([.409, .092, .059])
IVORY = np.array([.61,.546,.423])
THREAD = np.array([.455,.052,.058])
HORN_BROWN = np.array([.28,.18,.14])


def unit(a):
    return a / np.maximum(1.e-10,np.linalg.norm(a,axis=-1,keepdims=True))


def smooth(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)


def s(a,b,x):
    t=min(1.,max(0.,(x-a)/(b-a)))
    return t*t*(3.-2.*t)


def blend(x,y,t):
    return x+(y-x)*t


def g(x):
    return exp(-x*x)


def rot(axis,ang):
    return np.array(Matrix.Rotation(radians(ang),3,axis))


def strike(a, tag):
    B.s3_action(a)
    a.animation_data.action.name=P+tag
    for fc in a.animation_data.action.fcurves:
        fc.extrapolation='CONSTANT'


def paint(tag, color, roughness, relief, grain, skin=False, fuzz=0.):
    """Pigment at vertices, two scales of satin/roughness in rest coordinates."""
    mat=bpy.data.materials.new(P+tag)
    bs=craft.principled(mat)
    mat.diffuse_color=(*color,1.)
    bs.inputs['Base Color'].default_value=(*color,1.)
    bs.inputs['Roughness'].default_value=roughness
    bs.inputs['Specular IOR Level'].default_value=.31
    bs.inputs['Sheen Weight'].default_value=fuzz
    if skin:
        bs.inputs['Subsurface Weight'].default_value=.193
        bs.inputs['Subsurface Radius'].default_value=(1.,.423,.236)
        bs.inputs['Subsurface Scale'].default_value=.0016
        bs.inputs['IOR'].default_value=1.438
        bs.inputs['Specular IOR Level'].default_value=.263
    nt=mat.node_tree
    wire=nt.links.new
    def node(typ,x,y):
        nd=nt.nodes.new('ShaderNode'+typ)
        nd.location=(x,y)
        return nd
    pigment=node('Attribute',-910,400)
    pigment.attribute_name=P+'dye'
    tex=node('Attribute',-1410,-100)
    tex.attribute_name=P+'cut'
    def noise(y,f,det):
        m=node('TexNoise',-1170,y)
        wire(tex.outputs['Vector'],m.inputs['Vector'])
        m.inputs['Scale'].default_value=f
        m.inputs['Detail'].default_value=det
        return m.outputs['Fac']
    mottling=noise(300, .092 if skin else .037, 3.2)
    fine=noise(-75,grain, 2.2)
    tint=node('MixRGB',-370,370)
    tint.blend_type='OVERLAY'
    tint.inputs[0].default_value=.19 if skin else .27
    wire(pigment.outputs['Color'],tint.inputs[1])
    wire(mottling,tint.inputs[2])
    wire(tint.outputs[0],bs.inputs['Base Color'])
    variation=node('Math',-520,90)
    variation.operation='MULTIPLY_ADD'
    variation.inputs[1].default_value=.46
    variation.inputs[2].default_value=roughness-.23
    wire(mottling,variation.inputs[0])
    wire(variation.outputs[0],bs.inputs['Roughness'])
    bump=node('Bump',-380,-230)
    bump.inputs['Strength'].default_value=.33
    bump.inputs['Distance'].default_value=relief*.001
    wire(fine,bump.inputs['Height'])
    wire(bump.outputs['Normal'],bs.inputs['Normal'])
    return mat


class Surface:
    """Wound strips. Every vertex has its own dye and undeformed coordinates."""
    def __init__(self):
        self.pos=[]
        self.tint=[]
        self.faces=[]
        self.subsets=[]
        self.part=0
    def v(self,xyz,color):
        self.pos.append(xyz)
        self.tint.append(color)
        return len(self.pos)-1
    def face(self,j):
        self.faces.append(j)
        self.subsets.append(self.part)
    def band(self,a,b,closed=True):
        assert len(a)==len(b)
        for i in range(0 if closed else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]))
    def object(self, name, mats, subsurf=0, coords=None):
        name=P+name
        me=bpy.data.meshes.new(name)
        me.from_pydata((np.array(self.pos)*.001).tolist(),[],self.faces)
        me.update()
        ob=bpy.data.objects.new(name,me)
        COL.objects.link(ob)
        ob.location=CAP
        for mat in mats:
            me.materials.append(mat)
        me.polygons.foreach_set('use_smooth',np.ones(len(self.faces),dtype=np.bool_))
        me.polygons.foreach_set('material_index',np.asarray(self.subsets,dtype=np.int32))
        n=len(self.pos)
        color=me.color_attributes.new(name=P+'dye', type='FLOAT_COLOR',domain='POINT')
        rgba=np.column_stack((np.array(self.tint),np.ones(n)))
        color.data.foreach_set('color',rgba.astype('f').ravel())
        cut=me.attributes.new(P+'cut','FLOAT_VECTOR','POINT')
        cut.data.foreach_set('vector',np.asarray(self.pos if coords is None else coords, dtype='f').ravel())
        if subsurf:
            m=ob.modifiers.new(P+'silhouette','SUBSURF')
            m.render_levels=m.levels=subsurf
        return ob


def bake(ob,frames,poses):
    """Cubic displacement interpolation between computed poses. Key the four
    local basis coefficients on ordinary linear fcurves to avoid pauses at knots.
    Frame 1 = Basis. Uniform translation is handled separately for the hand."""
    ob.shape_key_add(name=P+'Rest',from_mix=False)
    sk=ob.data.shape_keys
    sk.name=ob.name+'_form'
    # Keep a single slot per action so base.setup_shot can offset all keys.
    sk.animation_data_create().action=bpy.data.actions.new(ob.name+'_gesture')
    frames=np.array(frames,float)
    weights=np.eye(len(frames))
    tang=np.zeros_like(weights)
    tang[1:-1]=(weights[2:]-weights[:-2])/(frames[2:]-frames[:-2])[:,None]
    table=[]
    for f in range(int(frames[0]),int(frames[-1])+1):
        i=max(0,np.searchsorted(frames,f)-1)
        dt=frames[i+1]-frames[i]
        u=(f-frames[i])/dt
        h=u*u*(3-2*u)
        table.append(weights[i]*(1-h)+weights[i+1]*h+dt*u*(1-u)*((1-u)*tang[i]-u*tang[i+1]))
    table=np.array(table)
    for j,(frame,pose) in enumerate(zip(frames,poses)):
        if not j: continue
        key=ob.shape_key_add(name=P+'f%02d'%frame,from_mix=False)
        key.slider_min=-1
        key.slider_max=2
        key.data.foreach_set('co',np.asarray(pose*.001,dtype='f').ravel())
        for f,v in enumerate(table[:,j]):
            if not v and not table[max(0,f-1),j] and not table[min(len(table)-1,f+1),j]: continue
            key.value=v
            key.keyframe_insert('value',frame=f+1)
        key.value=0
    strike(sk,ob.name[len(P):]+'_gesture')
    for fc in sk.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'


# These are small working movements, independent of the one-off lever
# correction. They play with the pilot's breath even while the caps rest.
# Store displacements on the undivided cage, including the stitches. A
# shared node group gives the two sets of vertices precisely the same cue.
BREATH=((1,.71),(13,.96),(23,.897),(43,.395),(65,.08),(80,.029),
        (110,.83),(122,.904),(172,.043),(195,.488),(216,.96))
FLEX=((1,.22),(9,.31),(17,.47),(27,.92),(34,.967),(49,.33),(62,.26),
      (72,.35),(93,.57),(123,.31),(149,.64),(164,.35),(203,.21),(216,.26))


def rest_motion(name,keys):
    tree=bpy.data.node_groups.new(P+name,'GeometryNodeTree')
    tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        nd=tree.nodes.new(kind)
        nd.location=(x,y)
        return nd
    src=node('NodeGroupInput',-550,175)
    dst=node('NodeGroupOutput',186,175)
    mode=node('GeometryNodeSetPosition',-66,175)
    field=node('GeometryNodeInputNamedAttribute',-559,-44)
    field.data_type='FLOAT_VECTOR'
    field.inputs['Name'].default_value=P+'strain'
    mul=node('ShaderNodeVectorMath',-296,-32)
    mul.operation='SCALE'
    wire=tree.links.new
    wire(src.outputs[0],mode.inputs['Geometry'])
    wire(field.outputs['Attribute'],mul.inputs[0])
    wire(mul.outputs['Vector'],mode.inputs['Offset'])
    wire(mode.outputs['Geometry'],dst.inputs[0])
    for f,k in keys:
        mul.inputs['Scale'].default_value=k
        mul.inputs['Scale'].keyframe_insert('default_value',frame=f)
    tree.animation_data.action.name=P+name+'_timing'
    return tree


def apply_strain(ob,vector,tree):
    attr=ob.data.attributes.new(P+'strain','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.asarray(vector*.001,dtype='f').ravel())
    ob.modifiers.new(P+'Settle','NODES').node_group=tree
    ob.modifiers.move(len(ob.modifiers)-1,0)


def breathe(ob,a):
    u,q,off,part=a.T
    # The shoulder is planted against its seam with the back. Lift the
    # air pocket beside it, ease the elbow, leave the band fixed.
    rise=np.exp(-((u-81.)/127.)**2)*smooth((u+65.)/64.)
    elbow=np.exp(-((u-UPPER-5.)/87.)**2)
    pull=u-221.-40.*np.sin(q-.412)
    drag=4.16*np.exp(-(pull/8.7)**2)-2.81*np.exp(-((pull-13.)/12.)**2)
    drag*=np.exp(3.43*(np.cos(q-.17)-1.))
    lift=u-121.+31.*np.sin(q+.563)
    ridge=3.9*np.exp(-(lift/13.)**2)-2.17*np.exp(-((lift+19.)/12.)**2)
    ridge*=np.exp(2.36*(np.cos(q-.49)-1.))
    axial=unit(EL-SH)
    n=unit(np.cross(axial,WR-EL))
    gliding=(np.cos(q)[:,None]*n-np.sin(q)[:,None]*np.cross(n,axial))
    strain=gliding*(drag+ridge)[:,None]
    strain+=np.array([-1.56,.69,3.18])*rise[:,None]
    strain+=np.array([-.78,-1.64,1.14])*elbow[:,None]
    strain*=smooth((CUFF-u-11.)/83.)[:,None]
    apply_strain(ob,strain,INHALE)


def tendons(ob,orig,ranges):
    x,y,z=orig.T
    limit=smooth((x-3.)/16.)*smooth((93.-x)/27.)*smooth((z-39.)/15.)
    cords=(1.42*np.exp(-((y+.398*x-23.)/5.8)**2)+
           .92*np.exp(-((y+.34*x-1.3)/4.5)**2))
    strain=np.zeros_like(orig)
    strain[:,2]=cords*limit
    strain[:,1]=.68*limit*np.exp(-((y+.395*x-23.)/9.2)**2)
    for i,(indices,t) in enumerate(ranges):
        if i==4: continue
        spread=(.30,-.32,.52,-1.69)[i]
        # A light settle along the cylinder, no change in depth at
        # the pressure surface. Include the cuticle and the plate.
        strain[indices,1]+=spread*smooth((t-.57)/1.32)
        strain[indices,2]+=(.49,.79,.41,-.36)[i]*np.exp(-((t-.998)/.39)**2)*smooth((z[indices]-18.)/12.)
    apply_strain(ob,strain,rest_motion('Flexors',FLEX))


def travel(ob):
    # Let Blender compute precisely the same handles that POWER uses for
    # the cylinders. Without this step the lift ahead at f34 would change
    # the automatic tangents while the hand is still pressing on the bank.
    for frame,value in B.POWER_KEYS:
        ob.location=CAP+B.power_delta(value)
        ob.keyframe_insert('location',frame=frame)
    follow=[]
    for curve in ob.animation_data.action.fcurves:
        follow.append([(k.handle_left.copy(),k.handle_right.copy()) for k in curve.keyframe_points if k.co.x<=28])
    for frame,value in B.POWER_KEYS[4:]:
        ob.keyframe_delete('location',frame=frame)
    for frame,offset in B.HAND_KEYS:
        ob.location=CAP+Vector(offset)
        ob.keyframe_insert('location',frame=frame)
    strike(ob,'Take_the_slack')
    fcs=list(ob.animation_data.action.fcurves)
    for fc,handles in zip(fcs,follow):
        for k,(left,right) in zip(fc.keyframe_points,handles):
            k.handle_left_type=k.handle_right_type='FREE'
            k.handle_left=left
            k.handle_right=k.co+.75*(right-k.co) if k.co.x==28 else right
        fc.update()
    return lambda f: np.array([fc.evaluate(f) for fc in fcs])*1000-np.array(CAP)*1000


def posture(f):
    lift=s(29,49,f)
    back=s(40,68,f)
    settle=s(57,84,f)
    return rot('Z',3.5*lift+10*back) @ rot('X',7*lift+7*back-3*settle) @ rot('Y',2*lift-7*back+3*settle)


def pivot_hand(x,f):
    return HIT+(x-HIT)@posture(f).T


def wrist(f,delta):
    return pivot_hand(WR,f)+delta(f)


def digits():
    """MCP, PIP, DIP and pad centres. PIP curls over the leading rim.
    Pad centres lie on circles concentric with the caps, allowing for flesh."""
    pts=[]
    for i,(y,drop) in enumerate(zip(B.FINGER_Y,B.PAD_DROP)):
        y=y*1000+PAD_OFFSET[i]
        rad=PAD_RADII[i]
        d=HIT[2]-drop*1000+(.78*rad)-TIP_CURL[i]
        a=math.acos(d/(B.LEVER_RADIUS*1000+rad-.9))
        pad=mm(B.cap_touch(y*.001,a))+(rad-.9)*np.array([-sin(a),0,cos(a)])
        pts.append((np.array([MCP[i],PIP[i],DIP[i],pad],float),rad))
    pts.append((np.array(THUMB,float),PAD_RADII[4]))
    return pts


def palm(h):
    """Closed wrist through the five metacarpals. Four rectangular openings
    sharing vertical crotch edges, and a vent around the base of the thumb."""
    n=QUARTER
    # At the branch line the cross-section becomes four soft lobes.
    rim_y=(-42.4,-21.4,1.,22.6,42.1)
    heights=(31,34,35,31.6,26.)
    x0=(2.5,-1.5,1.5,10,17)
    ring=[]
    slots=[]
    def loop_xy(j):
        if j < 4*n: return j/(2*n)-1,1.
        if j < 5*n: return 1.,1.-(j-4*n)*2/n
        if j < 9*n: return 1.-(j-5*n)/(2*n),-1.
        return -1.,(j-9*n)*2/n-1.
    def coord(i,j):
        # Narrow near the carpus, hollow palm, raised thenar, arched dorsal hand.
        u,v=loop_xy(j)
        t=i/PALM_ROWS
        a=1-t
        x=1+145*a
        y=-2-62*a**1.27
        z=33+48*a+4.45*sin(pi*t)+1.2*g((t-.235)/.112)
        r=28.4+18*s(.215,.578,t)+1.8*g((t-.54)/.22)
        d=16.25+4.3*s(.32,.72,a)+3.6*g((t-.57)/.24)
        w=u*(1-.203*v*v)
        b=v*(1-.359*u*u)
        q=.19+.413*s(.21,.9,a)
        x+=sin(q)*r*w
        y+=cos(q)*r*w
        z+=d*b-3.4*w+.9*sin(w*4+.45)*b
        z-=2.55*g((t-.647)/.226)*g((u-.707)/.317)*max(v,0.)
        # Smooth thumb mound, hypothenar, hollows in the web. Three long extensors.
        z-=6.7*g((w+.62)/.38)*g((t-.59)/.26)
        z-=4.3*g((w-.69)/.31)*g((t-.44)/.31)*max(0.,-v)
        z+=5.4*g(w/.42)*g((t-.62)/.28)*max(0.,-v)
        dorsal=max(v,0.)
        for k in range(4):
            line=(-.613,-.181,.225,.649)[k]
            z+=dorsal*(5.2 if k!=3 else 4.3)*g((t-.90+.024*k)/.074)*g((w-line)/.19)
            if k<3:
                ridge=line*(.44+.56*t)-.052*sin(pi*t+k*.7)
                z+=dorsal*1.96*g((t-.64)/.30)*g((w-ridge)/.096)
        # Superficial veins diverge over the dorsum, with a fine branch
        # running back towards the ulnar head. Relief and pigment coincide.
        guide=.255-.39*(t-.58)+.084*sin(9.5*t-.38)+.043*sin(17.1*t-.51)
        guide2=-.42-.37*(t-.48)+.110*cos(13*t+.412)
        vein=(g((w-guide)/.057)*g((t-.581)/.275)+
              .73*g((w-guide2)/.061)*g((t-.51)/.227)+
              .64*g((w-guide-.94*(t-.52)-.042*cos(t*22.))/.046)*g((t-.602)/.137))
        z+=1.37*vein*dorsal
        z+=1.43*g((w-.7)/.245)*g((t-.276)/.074)*dorsal
        z-=1.55*dorsal*g((w-.82)/.17)*g((t-.563)/.183)
        ft=(u+1)*2
        k=min(3,int(ft))
        frac=ft-k
        web=sin(frac*pi)
        tip=np.array([blend(x0[k],x0[k+1],frac),blend(rim_y[k],rim_y[k+1],frac),
                      blend(heights[k],heights[k+1],frac)+v*(8.35+4.4*web)])
        xyz=blend(np.array([x,y,z]),tip,s(.82,1.06,t))
        sun=dorsal*.085
        rgb=DERMIS*(.951+sun)
        rgb=blend(rgb,BLUSH,.30*g((t-.90)/.09)*dorsal*web+.12*max(0,-v))
        rgb=blend(rgb,np.array([.19,.166,.13]),.387*dorsal*vein)
        rgb=blend(rgb,BLUSH,.162*g((t-.83)/.148)*web*dorsal)
        rgb=rgb*(1.-.087*abs(w)**2 + .042*sin(w*12.3+1.7)*g((t-.51)/.4))
        return h.v(xyz,rgb)
    lo,hi=PALM_ROWS//3,2*PALM_ROWS//3
    for i in range(PALM_ROWS+1):
        curr=[None if (lo<i<hi and j>9*n) else coord(i,j) for j in range(10*n)]
        if i:
            prev=ring[-1]
            for j in range(10*n):
                if lo<i<=hi and j>=9*n: continue
                k=(j+1)%(10*n)
                h.face((prev[j],prev[k],curr[k],curr[j]))
        else:
            h.face(tuple(reversed(curr)))
        ring.append(curr)
    h.rows=ring
    old=ring[-1]
    sides=[old[9*n:]+[old[0]]]
    for i in range(1,4):
        a=old[(9-i)*n]
        b=old[i*n]
        side=[a]
        for j in range(1,n):
            w=j/n
            xyz=blend(h.pos[a],h.pos[b],w)+np.array([2.*sin(pi*w),0.,0.])
            side.append(h.v(xyz,DERMIS*.85))
        sides.append(side+[b])
    sides.append(old[4*n:5*n+1][::-1])
    for i in range(4):
        slots.append(old[i*n:(i+1)*n]+sides[i+1][:0:-1]+old[(8-i)*n:(9-i)*n]+sides[i][:-1])
    # Bottom edge on the thumb side originally runs distal to proximal.
    # Follow the wound patch boundary to grow the opposed digit.
    thumb=ring[lo][9*n:]+[ring[i][0] for i in range(lo,hi)]+[ring[hi][0]]+ring[hi][9*n+1:][::-1]+[ring[i][9*n] for i in range(hi,lo,-1)]
    slots.append(thumb)
    return slots


def section(bone,rad,digit,t):
    """Centrelines use small quadratic blends at both hinge joints."""
    p0,p3=bone[0],bone[-1]
    dirs=np.diff(bone,axis=0)
    tangent=dirs[0]
    c=p0+t*tangent
    for hinge,spread in ((1.,.323),(2.,.347)):
        a=t-hinge
        b=dirs[int(hinge)]-dirs[int(hinge)-1]
        c=c+b*(0. if a<-spread else a if a>spread else (a+spread)**2/(4*spread))
        # Extend the inside curvature over both phalanges. An abrupt
        # change of frame folds a loft into itself at the flexor creases.
        radius=(.538 if digit==3 else .49) if hinge==1. else (.538 if digit==3 else .46)
        tangent=tangent+b*min(1.,max(0.,(a+radius)/2/radius))
    if t>=3:
        c=p3+unit(dirs[-1])*rad*(t-3.)
    axial=unit(tangent)
    if digit==4:
        ref=np.array([.10,-.92,.55])
        lat=unit(np.cross(axial,ref))
    else:
        b=radians((-10,-4,5,12)[digit])
        v=np.array([sin(b),cos(b),0.])
        lat=unit(v-axial*np.dot(v,axial))
    up=np.cross(lat,axial)
    # Gentle torsion toward the centre of the hand.
    roll=radians((21,12,3,-9,8)[digit])*s(.25,3.1,t)
    return c,lat*cos(roll)+up*sin(roll),up*cos(roll)-lat*sin(roll)


def finger_point(section_,r,i,t,ang):
    c,lat,up=section_
    y,d=sin(ang),cos(ang)
    # Broaden at the joints. The distal pad is fuller below, flatter across nail.
    k1=g((t-1)/.215)
    k2=g((t-2)/.172)
    tip=sqrt(max(.002,1-max(0.,t-3.)**2))
    nail=s(2.13,2.58,t)
    width=(1.002+.122*k1+.073*k2+.133*g((t-.26)/.33)-.075*g((t-1.63)/.34)-.031*nail)
    width-=.055*g((t-1.60)/.34)+.029*g((t-2.385)/.181)
    width+=.021*sin(3.35*ang+t*3.1+i*1.98)*sin(pi*min(t/3.,1.))
    thick=1.+.096*k1+.052*k2+.22*g((t-.21)/.38)-.084*g((t-1.59)/.38)
    color=blend(DERMIS,BLUSH,min(1.,.56*k1+.395*k2+.29*nail+.13*max(0,-d)))
    color*=.977+.087*d+sin(3.88*t+i*.73)*.048
    fold=0.
    for centre in (1.,2.):
        x=t-centre+.021*y+.024*y*y+.009*sin(ang*4.1+i)
        if centre==1. and i!=4:
            # Vary both the lay and the length of the short lines. They
            # sit across the rounded bend, stronger where they turn away.
            x+=.016*cos(2.33*i)+.008*sin(ang*9.+i*.35)
            fold+=max(0.,d)**.77*(
                .81*g(x/.016)+.48*g((x+.071-.025*y)/.018)*g((y-.14)/.814)
                +.29*g((x+.124+.019*y)/.021)*g((y+.43)/.467)
                +.65*g((x-.053-.017*y*y)/.016)*g((y+.28)/.84)
                +.34*g((x-.099-.03*y)/.018)*g((y-.24)/.52))
        else:
            fold+=max(0.,d)**1.1*(.53*g(x/.029)+.39*g((x+.068)/.023)+.36*g((x-.055)/.028))
            fold+=max(0.,d)**1.4*.225*g((x-.105-.032*y)/.032)
        fold+=max(0.,-d)*.61*g((x+.02)/.041)
    # Sun and friction on the bent extensor side. Colour pools where
    # shallow creases converge on the small lateral pads beside the joint.
    colour_fold=min(.84,fold*.87)
    flank=.53*g((abs(y)-.78)/.235)*(.57*k1+k2*.37)
    color=color*(1.-colour_fold)-np.array([.085,.084,.041])*flank
    color=blend(color,BLUSH,.175*g((t-1.04)/.33)*max(0.,d))
    vein=g((y-.56-.14*sin(8*t+4*i))/.22)*g((t-.77)/.34)*max(0.,d)
    color*=1.-np.array([.156,.065,.028])*vein
    # A flat tendon crosses each joint between the two lateral bands.
    # The skin over it is taut. Leave a pleat to either side, ending
    # before the flexor surface and the part touching the cap.
    back=max(0.,d)
    side=y+.079*sin(4.*t+i*3.)+.036*sin(6.*t+.48*i)
    dip=g((t-1.97)/.27)
    knuckle=g((t-.984)/.313)
    cord=g(side/.417)*back**2
    roll=(.43*cord+.59*g((abs(side)-.604)/.224)*back)*knuckle
    roll-=back*(.73*g((abs(side)-.387)/.14)*knuckle+.55*g((t-.675)/.157))
    roll+=cord*(.48*g((t-1.41)/.49)+.58*dip)
    roll+=.165*knuckle*back*sin(6.9*ang+i*3.11)
    roll-=.34*back*g((abs(side)-.63)/.18)*g((t-1.57)/.47)
    pigment=back*(.45+.55*g((side-.11)/.76))
    color*=1.-np.array([.20,.345,.30])*pigment*(knuckle+.76*dip)
    color*=1.-np.array([.073,.104,.098])*back*g((t-.532)/.223)
    color+=np.array([.085,.056,.043])*cord*g((t-.998)/.105)*(1.-colour_fold)
    color*=1.-np.array([.081,.104,.115])*back*g((t-1.588)/.41)
    color*=1.-np.array([.19,.20,.142])*flank
    color=blend(color,np.array([.566,.259,.173]),.55*max(0,-d)**2*nail)
    # Narrow red bands over the sides of the hooked joints. The extensor
    # tendon and the stretched crown of the first knuckle are paler.
    pale=(.78*g((t-1.073)/.29)+.46*k2)*g((side+.06)/.658)*back*(1.-colour_fold)
    color=blend(color,np.array([.699,.405,.267]),pale*.55)
    # A line of stretched skin catches the hooded lamp on the leading
    # side of the finger. Leave the bends warmer on the inner flank.
    light=back*g((y-.166)/.531)*g((t-1.345)/.463)
    color+=np.array([.046,.034,.021])*light*(1.-colour_fold)
    color*=1.-np.array([.183,.246,.229])*(
        g((t-1.722)/.286)*(.57+.43*abs(side))+.63*g((t-2.29)/.27))
    color*=1.-np.array([.186,.245,.224])*g((t-.61)/.42)*abs(side)**1.6
    color*=1.-np.array([.067,.092,.109])*g((t-.53)/.35)
    color*=1.-np.array([.043,.041,.02])*g((t-1.47)/.27)
    # Dry skin over the joint takes a duller red than the tight, living
    # pad below. A pale wedge turns under into each opposing skin fold.
    outer=g((t-1.34)/.72)*g((y-.31)/.72)*back
    color*=1.-np.array([.094,.172,.164])*outer
    color*=1.-np.array([.211,.364,.269])*g((t-2.08+.103*y)/.228)*back
    color*=1.-np.array([.115,.216,.177])*g((t-2.58)/.492)*abs(y)
    color*=1.-np.array([.118,.124,.133])*g((t-.96)/.79)*abs(y)**1.8
    # The central ray has the squarest hinge. Little and ring have a
    # smaller, oblique fold where the skin slides towards the thumb.
    lit=g((t-.981)/.274)*back*back
    roll+=(-.342,-.936,-.432,.156,-.13)[i]*lit*g((y-.03)/.543)
    roll-=.614*back*g((t-.912-.163*y+.044*sin(i*3.14+.54))/.081)*g((y-.46)/.652)
    color*=1.-np.array([.239,.317,.226])*back*g((t-1.086+.126*y)/.146)*g((y-.38)/.571)
    # Lateral nail folds and the slight rise behind each cuticle.
    f=abs(ang%tau-pi)
    near=pi-f
    canal=(.25*g((near-.775)/.168)*g((t-2.94)/.594)+
           .245*g((t-2.339-.25*y*y)/.089)*g(near/.803))
    flatten=.145*nail*max(0,d)**2
    a=lat*y*(tip*width*r-.46*fold+.31*flank)
    b=up*(d*(tip*(thick-flatten)*r-fold+canal)+roll)
    return c+a+b,color


def digit(h,slot,bone,r,i):
    n=len(slot)
    thumb=i==4
    start=.29 if not thumb else .12
    # Twist the thumb opening until the nearby sides of each loop correspond.
    if thumb:
        c,lat,up=section(bone,r,i,.66)
        ring=np.array([h.pos[k] for k in slot])
        target=np.array([c+(sin(tau*j/n-pi/4)*lat+cos(tau*j/n-pi/4)*up)*r for j in range(n)])
        shift=min(range(n),key=lambda j:np.sum((np.roll(ring,-j,axis=0)-target)**2))
        slot=slot[shift:]+slot[:shift]
    inc=[]
    last=slot
    ts=[.36,.44,.54,.66,.764,.844,.901,.933,.963,1.,1.026,1.057,1.09,1.14,1.225,1.36,1.55,1.72,1.825,1.898,1.932,1.96,2.,2.026,2.058,2.095,2.14,2.197,2.28,2.4,2.55,2.7,2.85,3.,3.17,3.34,3.5,3.64,3.76,3.86,3.93,3.977,3.998]
    if thumb: ts=[.22,.289]+ts
    else: ts=sorted(ts+list(PIP_LOOPS))
    for t in ts:
        curr=[]
        sec=section(bone,r,i,t)
        for j in range(n):
            ang=tau*j/n-pi/4
            xyz,color=finger_point(sec,r,i,t,ang)
            xyz=blend(h.pos[slot[j]],xyz,s(start-.05,.93 if thumb else .622,t))
            curr.append(h.v(xyz,color))
        inc.extend([t]*n)
        h.band(last,curr)
        last=curr
    h.face(tuple(last))
    return inc


def nail(h,bone,r,i):
    """Cupped keratin plate, short pale irregular free edge and cuticle."""
    inc=[]
    prev=None
    for k,v in enumerate((0.,.035,.082,.18,.37,.58,.79,.90,.945,1.,1.025)):
        line=[]
        h.part=1
        for j in range(17):
            u=j/8.-1
            f=abs(u)
            b=2.344+.188*u*u+.017*sin(i+u*5.2)
            e=(3.648,3.72,3.687,3.62,3.63)[i]-.193*f**3+.051*u*cos(i*3.)+.022*sin(i*3+u*7)
            t=b+(e-b)*v
            ang=u*(.773-.13*((v-.55)*2)**4)
            sec=section(bone,r,i,t)
            xyz,_=finger_point(sec,r,i,t,ang)
            off=.179+.059*g((v-.10)/.079)-.35*f**5-.41*g(v/.051)
            if k==10: off=-.385
            xyz+=sec[2]*off
            rgb=blend(np.array([.643,.395,.30]),np.array([.831,.779,.672]),s(.769,.928,v))
            rgb*=1.-.49*f**5*(1.-s(.75,.889,v))
            # A glimpse of the lunula below the edge of the root fold.
            rgb=blend(rgb,IVORY,.555*g((v-.118)/.064)*g((u+.094)/.448))
            rgb*=.967+.059*sin(u*15.37+i)
            if k<2: rgb=BLUSH if not k else np.array([.64,.368,.252])
            if i==1 and k==1 and j in (2,3,4):
                rgb=IVORY
                xyz+=sec[2]*(.39 if j==3 else .25)
            line.append(h.v(xyz,rgb))
            inc.append(t)
        if prev: h.band(prev,line,False)
        prev=line
    h.part=0
    return inc


def open_fingers(orig,ranges,bones,f):
    xyz=orig.copy()
    for i,(indices,t) in enumerate(ranges):
        p0,p1,p2=bones[i][0][:3]
        delay=DELAY[i]
        w=s(max(28.,28.5+delay),44+delay,f)-.24*s(54,77,f)
        # The pads let go together with the rising palm. Uncurl the
        # longer fingers first, the little finger last.
        w2=s(*UNHOOK[i],f)-.33*s(56,81,f)
        w3=s(33+delay,51+delay,f)-.47*s(52,79,f)
        block=orig[indices]
        if i==4:
            a=rot('Z',12*w) @ rot('Y',7*w2)
            b=rot('Y',13*w)
            d=rot('Z',2*w3)
        else:
            release=s(36,52,f)-s(54,70,f)
            fan=SPLAY[i]*w+RETRACT[i]*release
            curl=KNUCKLE[i]*w3-(-.06,.64,.41,3.33)[i]*(s(33,42,f)-s(42,55,f))
            a=rot('Z',fan) @ rot('Y',curl)
            b=rot('Y',EXTEND_PIP[i]*w2)
            d=rot('Y',EXTEND_DIP[i]*w)
        for x,m,lo,hi in ((p2,d,1.74,2.32),(p1,b,.76,1.27),(p0,a,.28,.77)):
            block=block+smooth((t-lo)/(hi-lo))[:,None]*((block-x)@(m-np.eye(3)).T)
        xyz[indices]=block
    # Slight flexor tension while the palm itself follows the lever track.
    tension=s(7,24,f)-s(29,47,f)
    x,y,z=orig.T
    near=np.exp(-((x-53.)/46)**2)*smooth((z-42.)/24.)*smooth((x-4)/17.)
    xyz[:,2]+=tension*near*(.97+.72*np.sin(.34*y+.122*x))
    # Let the third and fourth tendons stand out briefly against the
    # dorsal arch as the lever stops. The little finger lags the release.
    arch=near*np.exp(-((y+.225*x-16.)/15.)**2)
    xyz[:,1]+=(s(11,26,f)-s(31,42,f))*1.34*arch
    xyz[:,2]+=(s(14,29,f)-s(32,44,f))*.56*arch
    # The unloaded cushions begin to roll out by two tenths of a
    # millimetre before the last nail moves off the lever rim.
    squeeze=.197*g((f-32.)/1.68)*smooth((21.-np.hypot(x,z))/4.)
    xyz+=unit(orig*np.array([1.,0.,1.]))*squeeze[:,None]
    return pivot_hand(xyz,f)


def soften_roots(h,ranges):
    """Relax the topology coming out of the common interdigital webs."""
    ids=[]
    for face,m in zip(h.faces,h.subsets):
        if m: continue
        ids.extend(zip(face,face[1:]+face[:1]))
    vi,vj=np.array(ids).T
    xyz=np.array(h.pos)
    count=np.maximum(1,np.bincount(vi,minlength=len(xyz)))
    amount=np.ones(len(xyz))
    for ix,ts in ranges:
        amount[ix]=smooth((.87-ts)/.4)
    # Local extra roll where the thenar web meets the thumb.
    local=np.exp(-((xyz[:,0]-51.)/12.)**2-((xyz[:,2]-41.)/12.)**2-((xyz[:,1]+55.)/9.)**2)
    small=np.exp(-((xyz[:,0]+17)/4.3)**2-((xyz[:,2]-10)/6.)**2-((xyz[:,1]-46.)/6.)**2)
    for i in range(21):
        mid=np.array([np.bincount(vi,weights=x[vj],minlength=len(xyz)) for x in xyz.T]).T/count[:,None]
        weight=amount if i<6 else np.minimum(1.,2.15*local+1.8*small)
        xyz=blend(xyz,mid,.565*weight[:,None])
    h.pos=xyz


def epidermis(mat):
    """Anatomical colouring is in the mesh. Here only pores, translucence
    variations and the return of colour after the pads leave the metal."""
    nt=mat.node_tree
    bs=craft.principled(mat)
    link=nt.links.new
    def node(typ,x,y):
        nd=nt.nodes.new('ShaderNode'+typ)
        nd.location=(x,y)
        return nd
    old=bs.inputs['Base Color'].links[0].from_node
    # The back of the hand is dry. Leave the fresher shine around the
    # pressure points along the knuckles and second phalanges.
    old.inputs[0].default_value=.651
    bump=bs.inputs['Normal'].links[0].from_node
    rest=node('Attribute',-1380,-590)
    rest.attribute_name=P+'cut'
    loc=rest.outputs['Vector']
    dry=node('SeparateXYZ',-1340,-900)
    link(loc,dry.inputs[0])
    weather=node('MapRange',-1100,-950)
    weather.clamp=True
    weather.interpolation_type='SMOOTHSTEP'
    for i,value in enumerate((-15.,41.,.088,.178),start=1):
        weather.inputs[i].default_value=value
    link(dry.outputs['X'],weather.inputs[0])
    gloss=node('Math',-237,130)
    gloss.operation='ADD'
    link(bs.inputs['Roughness'].links[0].from_socket,gloss.inputs[0])
    link(weather.outputs[0],gloss.inputs[1])
    link(gloss.outputs[0],bs.inputs['Roughness'])
    patch=node('TexNoise',-1110,-645)
    patch.inputs['Scale'].default_value=.51
    patch.inputs['Detail'].default_value=3.8
    patch.inputs['Roughness'].default_value=.69
    link(loc,patch.inputs['Vector'])
    pig=node('MixRGB',-74,350)
    pig.blend_type='OVERLAY'
    pig.inputs[0].default_value=.356
    link(old.outputs[0],pig.inputs[1])
    link(patch.outputs['Fac'],pig.inputs[2])
    flush=node('Attribute',-742,730)
    flush.attribute_name=P+'imprint'
    pres=node('Math',-502,761)
    pres.operation='MULTIPLY'
    link(flush.outputs['Fac'],pres.inputs[0])
    for f,w in ((1,.57),(9,.59),(22,.76),(29,.81),(36,.55),(44,.125),(58,0.),(84,0.)):
        pres.inputs[1].default_value=w
        pres.inputs[1].keyframe_insert('default_value',frame=f)
    strike(nt,'Capillary_refill')
    lighten=node('MixRGB',172,480)
    link(pres.outputs[0],lighten.inputs[0])
    link(pig.outputs[0],lighten.inputs[1])
    lighten.inputs[2].default_value=(.712,.421,.291,1.)
    link(lighten.outputs[0],bs.inputs['Base Color'])
    # Creped ridges of the back of the hand, in addition to the pores.
    large=node('Bump',-203,-480)
    large.inputs['Strength'].default_value=.425
    large.inputs['Distance'].default_value=.000152
    link(patch.outputs['Fac'],large.inputs['Height'])
    link(large.outputs[0],bump.inputs['Normal'])
    # Intersecting shallow skin furrows bend with the surface. Distort
    # the shorter grain across the long axis of the hand.
    skew=node('VectorMath',-1365,-1310)
    skew.operation='MULTIPLY'
    skew.inputs[1].default_value=(.718,1.087,1.25)
    link(loc,skew.inputs[0])
    flow=node('VectorMath',-1130,-1320)
    flow.operation='SCALE'
    link(patch.outputs['Color'],flow.inputs[0])
    flow.inputs['Scale'].default_value=.635
    pores=node('VectorMath',-925,-1240)
    pores.operation='ADD'
    link(skew.outputs[0],pores.inputs[0])
    link(flow.outputs[0],pores.inputs[1])
    lines=node('TexVoronoi',-725,-1135)
    lines.feature='DISTANCE_TO_EDGE'
    lines.inputs['Scale'].default_value=.862
    link(pores.outputs[0],lines.inputs['Vector'])
    furrow=node('MapRange',-501,-1010)
    furrow.interpolation_type='SMOOTHSTEP'
    furrow.inputs[2].default_value=.132
    link(lines.outputs['Distance'],furrow.inputs[0])
    grain=node('Bump',-287,-865)
    link(furrow.outputs[0],grain.inputs['Height'])
    grain.inputs['Strength'].default_value=.402
    grain.inputs['Distance'].default_value=.000047
    link(grain.outputs[0],large.inputs['Normal'])
    bump.inputs['Strength'].default_value=.437
    # At a very low angle the dry, scaled dorsum scatters much more of
    # the trim lamp than fresh skin at the pads does. The additional
    # diffuse lobe keeps the glancing edge under the lamp's white point.
    dryskin=node('BsdfDiffuse',555,-130)
    link(lighten.outputs[0],dryskin.inputs['Color'])
    link(bump.outputs[0],dryskin.inputs['Normal'])
    dryskin.inputs['Roughness'].default_value=.226
    powder=node('MapRange',347,-511)
    powder.interpolation_type='SMOOTHSTEP'
    for index,value in enumerate((8.,29.,.217,.718),1):
        powder.inputs[index].default_value=value
    link(dry.outputs['Z'],powder.inputs[0])
    mixer=node('MixShader',886,244)
    link(powder.outputs[0],mixer.inputs[0])
    link(bs.outputs[0],mixer.inputs[1])
    link(dryskin.outputs[0],mixer.inputs[2])
    link(mixer.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    bs.location=(523,492)
    nt.nodes['Material Output'].location=(1145,300)


def take_pressure(h):
    """Shape the volar skin into pressure pads with a flattened, lighter
    centre. Return the displacement to release once the fingertips clear."""
    xyz=np.array(h.pos)
    x,y,z=xyz.T
    # A soft mound under the metacarpal heads. The longer central rays
    # sit higher, so use a slightly fuller proximal pad on the middle.
    pad=(7.28+4.65*np.exp(-((y+4)/19)**2))*smooth((30-z)/7)*smooth((z-12)/6)
    pad*=np.exp(-((x-.4)/13)**2)
    xyz[:,2]-=pad
    radius=np.hypot(x,z)
    cap=B.LEVER_RADIUS*1000
    center=np.array(B.LEVER_Y)*1000
    # No folding down into the 3 mm gaps between caps.
    edge=abs(y)-(max(center)+B.LEVER_WIDTH*500)
    mask=smooth((2.7-edge)/3)*smooth((cap+2.75-radius)/3.5)
    force=unit(xyz*np.array([1.,0.,1.]))
    push=mask*np.maximum(0,cap-.64-radius)
    push+=.23*mask*(1-mask)
    # Flatten the cushion to the curved metal and let displaced flesh
    # swell on either side. Carry a little of the pallor up the flanks.
    rim=np.exp(-((radius-cap-2.75)/2.64)**2)*smooth((cap+7.-x)/10.)
    rim*=smooth((17.-z)/17.)*smooth((-x-3.)/12.)
    push+=.59*rim
    h.pos=xyz+force*push[:,None]
    # The carpus returns only part of the deepest indentation when unloaded.
    rebound=np.minimum(push,.92)
    flush=smooth((-x-4.)/12.)*smooth((11.-z)/12.)*smooth((cap+13.-radius)/11.)
    fingers=.81-.11*np.sin(y*.114+1.)
    return force*rebound[:,None],np.maximum(mask,flush*fingers)


def fine_hair(h):
    """Short, mostly recumbent hairs on the extensor side of the wrist.
    The roots follow the already relaxed rows of the dorsal skin."""
    rng=random.Random(SEED+74)
    pos=np.array(h.pos)
    h.pos=list(h.pos)
    h.part=2
    n=0
    while n<VELLUS_COUNT:
        # Concentrated at the wrist and along the outer side of the hand.
        t=rng.uniform(.305,.81)
        u=rng.uniform(-.34,1.135)
        density=(.29+.49*g((t-.338)/.133)+.24*g((u-.78)/.41))
        if rng.random()>density:continue
        a=int(t*PALM_ROWS)
        b=int((u+1)*2*QUARTER)
        row=h.rows[a]
        row2=h.rows[a+1]
        x0,x1=pos[row[b]],pos[row[b+1]]
        x2,x3=pos[row2[b]],pos[row2[b+1]]
        p,q=rng.random(),rng.random()
        origin=blend(blend(x0,x1,p),blend(x2,x3,p),q)
        normal=unit(np.cross(x1-x0,x2-x0))
        if normal[2]<-.217:continue
        n+=1
        axial=unit(x2-x0)
        width=unit(np.cross(axial,normal))
        lean=(u*.62+.14+.12*sin(t*22)+rng.uniform(-.34,.35))
        stem=unit(axial+lean*width)
        length=rng.uniform(2.7,8.6)*(1.-.52*s(.46,.8,t))
        color=np.array((.098,.048,.02))*rng.uniform(.34,1.2)
        radius=rng.uniform(.042,.073)
        previous=None
        for along,high,thick in ((0.,-.32,.73),(.21,.19,1.),(.64,.248,.71),(1.,.185,.16)):
            center=origin+along*length*stem+normal*high*length*.95+width*.36*sin(pi*along)*lean
            curr=[h.v(center+radius*thick*(cos(a)*width+sin(a)*normal),color)
                  for a in (0.,tau/3.,tau*2/3.)]
            if previous:h.band(previous,curr)
            previous=curr
    h.part=0
    h.pos=np.array(h.pos)


def extensor_plane(h):
    """Recover the subcutaneous cords after rounding the common knuckle grid.
    Restrict their reach and colour shift to the dorsum."""
    for i,row in enumerate(h.rows):
        t=i/PALM_ROWS
        if t<.29 or t>.997:continue
        for j in range(4*QUARTER+1):
            u=j/(2*QUARTER)-1.
            k=row[j]
            lift=0.
            for finger,a in enumerate((-.737,-.243,.251,.767)):
                joint=a+.027*sin(finger*2.47)
                crown=g((u-joint)/.156)*g((t-.894+.0175*finger)/.065)
                lift+=(1.19,1.84,1.17,.75)[finger]*crown
                h.tint[k]*=1.-np.array([.246,.398,.362])*crown
                # Light dorsal pleats radiate sideways from the knuckle.
                side=u-joint
                line=(t-.949+.023*finger-.097*side+.035*sin(14.*side+1.82*finger))
                pleat=g(line/.011)*g(side/.15)+.73*g((line+.038)/.015)*g((side-.07)/.168)
                lift-=.53*pleat
                h.tint[k]*=1.-.117*pleat
                if finger==3:continue
                x=joint*(.4+.63*t)+.038*sin(5.62*t+.33*finger)
                cord=g((u-x)/.093)*g((t-.691)/.237)
                lift+=(1.84 if finger==1 else 1.57)*cord
                hollow=g((u-x-.203)/.125)*g((t-.736)/.161)
                lift-=(1.82,2.1,1.53)[finger]*hollow
                h.tint[k]*=1.-np.array([.096,.055,.052])*cord-np.array([.16,.152,.13])*hollow
            vein=.28-.54*(t-.57)+.120*sin(t*8.4+.59)+.035*sin(t*19.3-.31)
            branch=.72*g((u-vein-.117+.166*sin(8*t+.77))/.047)*g((t-.618)/.089)
            vessel=g((u-vein)/.074)*g((t-.527)/.19)+branch
            # The outer edge of the hand is almost in profile in the wide.
            # Turn the skin under the little knuckle, with a shallow hollow
            # where the extensor leaves the head of the metacarpal.
            edge=g((u-.768)/.179)*g((t-.752)/.141)
            lift-=1.53*edge
            lift+=1.42*g((u-.82)/.11)*g((t-.548-.194*(u-.68))/.22)
            h.tint[k]*=1.-np.array([.18,.239,.233])*edge
            h.pos[k,2]+=lift+1.59*vessel
            h.tint[k]*=1.-np.array([.298,.129,.053])*vessel
            # A few short oblique wrinkles next to the outer knuckle.
            h.pos[k,2]-=.77*g((t-.69-.19*(u-.52))/.019)*g((u-.726)/.21)
            h.pos[k,2]-=.53*g((t-.646-.23*(u-.52))/.015)*g((u-.765)/.18)


def ulnar_detail(h):
    """Shape the outside of the dorsal arch, visible edge on past the cuff.
    Use the same skin coordinate from the dorsal to the lateral surface,
    including the turn into the palm. t grows towards the fingers."""
    n=QUARTER
    for i,row in enumerate(h.rows):
        t=i/PALM_ROWS
        if t<.212 or t>.995: continue
        for j in range(5*n+1):
            u=(j-2*n)/(2*n)
            k=row[j]
            # The extensor of the little finger rises over the head of the
            # ulna. A broad, shallow valley follows the fourth metacarpal.
            ulnar=.816+.056*sin(6*t)+.065*g((t-.385)/.123)
            tendon=g((u-ulnar)/.092)*g((t-.617)/.291)
            hollow=g((u-ulnar+.132)/.085)*g((t-.64)/.22)
            fourth=g((u-.389+.115*cos(t*6))/.091)*g((t-.706)/.233)
            styloid=g((u-.982)/.156)*g((t-.355)/.072)
            mass=g((u-1.121)/.211)*g((t-.561)/.232)
            crest=1.56*tendon-.79*hollow+1.54*fourth+1.96*styloid+1.36*mass
            crease=(u-1.098-.49*(t-.68))/.123
            crest-=1.65*g(crease)*g((t-.74)/.148)
            # Superficial arch and two fine branches below the stretched
            # skin. Pressure flattens it where it crosses a tendon.
            path=.578+.622*(t-.451)+.065*sin(t*19.4-.21)+.032*sin(t*31.6)
            path2=path+1.48*(t-.558)+.055*sin((t-.553)*24.)
            path3=.91-.89*(t-.525)+.059*cos(17.43*t)
            vessel=(g((u-path)/.063)*g((t-.523)/.235)+
                    .69*g((u-path2)/.057)*g((t-.672)/.125)+
                    .89*g((u-path3)/.054)*g((t-.469)/.162))
            vessel=min(vessel,1.24)*(1.-.43*tendon)
            crest+=1.28*vessel
            # The creases break up at a different place on each ray.
            fold=0.
            for step,across,bias,spread in ((.845,.903,.164,.13),(.8,.973,.24,.167),
                    (.781,1.069,.13,.122),(.411,.945,-.22,.18),(.441,1.013,-.29,.13)):
                a=u-across
                fold+=g((t-step-bias*a+.011*sin(16.*u+31.*step))/.0128)*g(a/spread)
            crest-=.93*fold
            end=s(.216,.331,t)*(1.-s(.837,.998,t))*s(-.1,.2,u)
            # Feather the normals into the flattened side of the palm.
            phi=1.62*s(.599,1.27,u)
            h.pos[k]+=np.array([.155,sin(phi),cos(phi)])*end*crest
            dye=h.tint[k]
            dye*=1.-end*(np.array([.304,.162,.086])*vessel+
                         np.array([.129,.173,.177])*hollow+
                         np.array([.302,.471,.447])*fold)
            dye=blend(dye,np.array([.454,.205,.101]),end*.29*(fourth+tendon))
            dye*=1.-np.array([.185,.239,.183])*g((u-1.05)/.154)*g((t-.805)/.198)
            # Worn skin at the outer edge and three lentigines, one
            # broad and faint and two smaller, just above the hand's turn.
            for idx,(at,across) in enumerate(AGE_SPOTS):
                spot=g((t-at+.086*(u-across))/(.024,.018,.014)[idx])
                spot*=g((u-across)/(.063,.052,.044)[idx])
                dye*=1.-np.array([.48,.61,.69])*spot
            h.tint[k]=dye


def hand():
    h=Surface()
    bones=digits()
    roots=palm(h)
    ranges=[]
    for i,((bone,r),slot) in enumerate(zip(bones,roots)):
        start=len(h.pos)
        params=digit(h,slot,bone,r,i)
        params+=nail(h,bone,r,i)
        ranges.append((slice(start,len(h.pos)),np.array(params)))
    soften_roots(h,ranges)
    extensor_plane(h)
    ulnar_detail(h)
    fine_hair(h)
    rebound,mask=take_pressure(h)
    ob=h.object('Right_hand',[SKIN,NAIL,HAIR],1)
    # Give round two a selection for each digit, nail included.
    for name,(indices,_) in zip(FINGERS,ranges):
        vg=ob.vertex_groups.new(name=P+name)
        vg.add(list(range(indices.start,indices.stop)),1.,'REPLACE')
    mask_data=ob.data.attributes.new(P+'imprint','FLOAT','POINT')
    mask_data.data.foreach_set('value',mask.astype('f'))
    epidermis(SKIN)
    delta=travel(ob)
    orig=np.array(h.pos)
    bake(ob,HAND_POSES,(open_fingers(orig-rebound*s(33,40,f),ranges,bones,f) for f in HAND_POSES))
    tendons(ob,orig,ranges)
    return delta

# Sleeve cutting pattern. u along the seam (mm), q around the sleeve.
# Zero faces inboard and slightly upward. +pi/2 passes the elbow point.
HEM=UPPER+LOWER-10
CUFF=HEM-40


class Pattern(Surface):
    def panel(self, rows, angles, dye, part=0, closed=True):
        prev=None
        self.part=part
        for u,r in rows:
            curr=[self.v((u,q,r,part),dye) for q in angles]
            if prev is not None:
                self.band(prev,curr,closed)
            prev=curr
        return prev


def armhole(q):
    return 40.+17*np.sin(q-.5)+6.1*np.sin(2*q+1.37)


def elbow_patch(q):
    return UPPER+68.+24*np.cos(q+.451)+4.1*np.sin(2*q+.2)


def twill(mat,warp,weft):
    """Fine diagonal twill on the flat pattern. Put the repeat below
    millimetre scale and let the real aperture integrate the weave."""
    nt=mat.node_tree
    l=nt.links.new
    bs=craft.principled(mat)
    bump=bs.inputs['Normal'].links[0].from_node
    old=bs.inputs['Base Color'].links[0].from_socket
    fine=bump.inputs['Height'].links[0].from_socket
    def add(kind,x,y):
        nd=nt.nodes.new('ShaderNode'+kind)
        nd.location=(x,y)
        return nd
    pattern=add('Attribute',-1580,-660)
    pattern.attribute_name=P+'loom'
    xy=add('SeparateXYZ',-1380,-660)
    l(pattern.outputs['Vector'],xy.inputs[0])
    def value(op,a,b,x,y):
        nd=add('Math',x,y)
        nd.operation=op
        l(a,nd.inputs[0])
        if isinstance(b,float):
            nd.inputs[1].default_value=b
        elif b is not None:l(b,nd.inputs[1])
        return nd.outputs[0]
    u=value('MULTIPLY',xy.outputs[0],tau/warp,-1180,-630)
    v=value('MULTIPLY',xy.outputs[1],tau/weft,-1180,-840)
    a=value('ADD',u,v,-980,-700)
    b=value('SINE',a,None,-800,-740)
    c=value('MULTIPLY',b,.272,-620,-740)
    pattern=value('ADD',fine,c,-440,-730)
    l(pattern,bump.inputs['Height'])
    variation=add('MixRGB',-130,495)
    variation.blend_type='OVERLAY'
    variation.inputs[0].default_value=.18
    l(old,variation.inputs[1])
    l(pattern,variation.inputs[2])
    l(variation.outputs[0],bs.inputs['Base Color'])
    bump.inputs['Strength'].default_value=.425


def cut_coordinates(ob,a):
    me=ob.data
    indices=np.zeros(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',indices)
    u,q,off,part=a[indices].T
    q=(q+pi)%tau-pi
    # Unwrap across the hidden side for the crosswise runs.
    first=np.zeros(len(me.polygons),np.int32)
    size=first.copy()
    me.polygons.foreach_get('loop_start',first)
    me.polygons.foreach_get('loop_total',size)
    ref=np.repeat(q[first],size)
    q+=tau*np.round((ref-q)/tau)
    loom=me.attributes.new(P+'loom','FLOAT_VECTOR','CORNER')
    loom.data.foreach_set('vector',np.column_stack((u,52*q,off)).astype('f').ravel())


def topstitch(delta):
    """Machine cotton rising out of the two holes of each lockstitch.
    Thread paths ride the same moving cloth as the felled edges."""
    h=Pattern()
    rng=random.Random(SEED)
    def run(path,count,base_color,weight=.23):
        h.part=0
        for j in range(count):
            t=(j+.05)/count
            end=(j+.925+rng.uniform(-.04,.04))/count
            a,b=np.array(path(t)),np.array(path(end))
            d=unit((b-a)*np.array([1.,46.,0.,0.]))
            n=np.array([-d[1], d[0]/46, 0, 0])
            color=base_color*rng.uniform(.75,1.12)
            last=None
            for frac,ht in ((0.,-.38),(.19,.115),(.75,.13),(1.,-.38)):
                p=blend(a,b,frac)+n*rng.uniform(-.115,.115)
                p[2]+=ht
                half=weight*rng.uniform(.82,1.1)
                row=[h.v(p+n*offset+np.array([0,0,z,0]),color*(.54 if ht<0 else tint))
                     for offset,z,tint in ((-half,-.07,.76),(0,.165,1.),(half,-.07,.78))]
                if last:h.band(last,row,False)
                last=row
    for i,u in enumerate((armhole,elbow_patch)):
        run(lambda t:(u(t*tau),t*tau,.73,0),STITCH_COUNT[i],THREAD)
    for shift in (-.038,.024):
        run(lambda t:(blend(30,CUFF,t),seam_path(blend(30,CUFF,t))+shift,1.81,0),STITCH_COUNT[2],THREAD*1.04,.283)
    run(lambda t:(HEM-3.8,t*tau,1.99,1),STITCH_COUNT[3],THREAD)
    run(lambda t:(CUFF+3.1,t*tau,2.02,1),STITCH_COUNT[4],THREAD)
    run(lambda t:(HEM+22.9,t*tau,.95,2),STITCH_COUNT[5],IVORY*1.16,.175)
    run(lambda t:(HEM-4.9,blend(-.46,.372,t),2.8,3),STITCH_COUNT[6],THREAD*1.22)
    run(lambda t:(CUFF+4.,blend(-.46,.372,t),2.8,3),STITCH_COUNT[7],THREAD)
    run(lambda t:(blend(CUFF+4,HEM-4.7,t),.382,2.78,3),STITCH_COUNT[8],THREAD)
    # The worked buttonhole runs across the seam. A few rubbed yarns
    # and a pair of bartacks stand proud beyond the dished fastener.
    for side in (-1,1):
        run(lambda t:(HEM-18+side*1.31+1.02*t,.147+(.38*t-.146),3.04,3),
            7,THREAD*np.array([1.03,1.32,1.16]),.316)
        for j in (-1,0,1):
            run(lambda t:(HEM-18.+.387*side+3.8*(t-.5),.187+side*.188+.009*j,3.,3),
                1,THREAD*.84,.285)
    # Short loose thread turned back on itself at the placket edge.
    run(lambda t:(HEM-11.6+4.78*t,.346+.058*sin(t*pi*.74),3.54,3),2,THREAD*1.18,.246)
    # Two warm dark perforations under a doubled thread bridge.
    h.part=1
    for sign in (-1,1):
        ctr=HEM-18+sign*1.63
        face=[h.v((ctr+.776*cos(q),.147-.72*sin(q)/40,4.071,4),HORN_BROWN*.052)
              for q in np.arange(12)*tau/12]
        h.face(tuple(face))
    for e in (-.0053,.0053):
        run(lambda t:(HEM-19.62+t*3.24,.147+e,4.13,4),1,THREAD*.85,.215)
    a=np.array(h.pos)
    h.pos=cloth(a,1,delta)
    obj=h.object('Lockstitch',[THREADS,BUTTON])
    bake(obj,CLOTH_POSES,(cloth(a,f,delta) for f in CLOTH_POSES))
    breathe(obj,a)


def seam_path(u):
    return .426+.17*np.sin(.011*u+.46)+.28*smooth((u-UPPER+30)/160)+.034*np.sin(.032*u+1.2)


def suit_pattern():
    h=Pattern()
    angles=np.arange(RINGS)*tau/RINGS
    rows=[(x,0.) for x in np.linspace(-66.,CUFF+2,ARM_STEPS)]
    rows+=[(CUFF+3,-2.),(CUFF+4,-4.)]
    h.panel(rows,angles,FIRST_RED)
    h.face(tuple(reversed(range(RINGS))))
    # Double turned red wrist band and small exposed section of cream shirt.
    h.panel([(CUFF-2,-1),(CUFF-1.,1),(CUFF+.8,1.4),(CUFF+3,1.36),
             (CUFF+9,1),(CUFF+19,1.),(HEM-8,1.3),(HEM-2,1.71),(HEM-.55,1.22),
             (HEM,.04),(HEM-.2,-.65),(HEM-2,-1.07),(HEM-7,-1.64)],angles,FIRST_RED,1)
    h.panel([(HEM-31,-3),(HEM-29,-1),(HEM-18,0),(HEM-10,0),(HEM-.2,.17),
             (HEM+5,.1),(HEM+8,.11),(HEM+11,.1),(HEM+14,0),(HEM+17,.14),(HEM+19,.38),
             (HEM+21,.48),(HEM+23,.4),(HEM+24.7,.59),(HEM+25.9,.29),
             (HEM+26.73,-.34),(HEM+26.93,-1.29),(HEM+26.15,-2.23),(HEM+24,-2.36),
             (HEM+21,-2.22),(HEM+17,-2.14),(HEM+12,-2.1),
             (HEM-6,-3.7),(HEM-32,-4)],angles,IVORY,2)
    # Slit overlap on inboard face, hidden button socket.
    h.panel([(CUFF+.5,1.1),(CUFF+2.,2.6),(CUFF+4.,2.7),(CUFF+9,2.8),
             (HEM-27,2.8),(HEM-24,2.8),(HEM-21,2.75),(HEM-18,2.65),(HEM-15,2.75),
             (HEM-12,2.8),(HEM-10,2.8),(HEM-7,2.8),(HEM-3,2.8),(HEM-1.8,2.3),(HEM-1.,1.)],
             np.linspace(-.54,.47,24),np.array(FIRST_RED)*.95,3,False)
    h.part=4
    # Dished brown bakelite fastener.
    prev=None
    for d,height in ((4.75,2),(5.,3.6),(4.81,4.62),(4.4,4.91),(4.,4.84),(3.4,4.1),(3.,3.96),(.7,3.95)):
        curr=[h.v((HEM-18+d*cos(q),.147+-d*sin(q)/40,height,4),HORN_BROWN*(.63+.142*cos(2.*q-.31)+.081*sin(q*7.1))) for q in np.arange(28)*tau/28]
        if prev:h.band(prev,curr)
        else:h.face(tuple(reversed(curr)))
        prev=curr
    h.face(tuple(prev))
    # Raised braid and fell seams around shoulder, reinforced elbow and at cuff.
    for i,u in enumerate((0.,0.,CUFF+3.,HEM-4.,HEM+23.)):
        prev=None
        h.part=(0,0,1,1,2)[i]
        for du,r in ((-1.6,-.4),(-.9,.51),(0,.84),(.8,.53),(1.15,-.22)):
            curr=[]
            for q in angles:
                pos=u+du+(armhole(q),elbow_patch(q),.45*cos(q),.64*sin(3*q),.2*cos(q))[i]
                offset=(0.,0.,1.23,1.33,.31)[i]
                curr.append(h.v((pos,q,offset+r,h.part),IVORY*.82 if i==4 else np.array(FIRST_RED)*.7))
            if prev:h.band(prev,curr)
            prev=curr
    prev=None
    h.part=0
    for u,_ in rows[12:-3]:
        curr=[h.v((u,seam_path(u)+dq,dr,0),FIRST_RED) for dq,dr in
              ((-.095,-1.93),(-.062,1.02),(-.04,1.75),(.005,1.98),(.047,1.44),(.079,-1.93))]
        if prev:h.band(prev,curr,False)
        prev=curr
    return h


def pressed_twill(u,q,slack):
    """Folds laid across the bias, broken where caught by the seam.
    The little angular flares where creases run into one another are
    localized in pattern space. The crest spills to just one side."""
    joint=u-UPPER
    end=CUFF-u
    def crease(x,az,extent,width,tilt,belly,pinch,phase=.0):
        theta=q-az
        focus=np.exp((np.cos(theta)-1.)*2./(extent*extent))
        w=(x-tilt*np.sin(theta)-belly*np.sin(2.*theta)**2
           -1.86*np.sin(5.*theta+phase)-.52*np.sin(8.*theta+3*phase))
        w/=width*(1.02+.188*np.sin(4.*theta+phase))
        return pinch*focus*(.63*np.exp(-.385*(w+1.68)**2)-1.12*np.exp(-1.07*w*w))
    out=np.zeros_like(u)
    # Drag from the back of the shoulder fitting. Three short breaks
    # close to the seam turn into a pair of softer, much longer folds.
    shoulder=armhole(q)-u
    for x,az,span,w,slope,bow,d in (
            (9.,.16,.46,5.1,24.,9.,4.45),
            (-12.,.88,.48,5.6,-42.,-13.,5.1),
            (27.,.57,.41,6.8,-22.,-4.,3.75),
            (18.,1.27,.45,5.,30.,-6.,3.9),
            (-41.,.13,.59,6.,-47.,12.,4.7),
            (-86.,.78,.66,5.33,37.,-6.,6.1),
            (-98.,.27,.55,6.32,-46.,8.,4.71)):
        out+=crease(shoulder-x,az,span,w,slope,bow,d,x*.14)
    # Slightly flatten the outside crown of the shoulder above the roll.
    crown=np.exp(3.1*(np.cos(q-.406)-1.))
    out-=3.9*crown*np.exp(-((u+16.)/32.)**2)
    out+=crown*(3.31*np.exp(-((shoulder+7.)/7.2)**2)-
                 2.63*np.exp(-((shoulder-.8)/3.6)**2))
    # The crook of the elbow pushes darts away in opposing fans. Rear
    # troughs end abruptly in the tauter fabric over the elbow point.
    mid=joint-2.1*slack*np.cos(q)
    for x,az,span,w,slope,bow,d in (
        (-133.,.731,.39,5.63,-56.,-8.,4.25),
        (-95.,.082,.49,5.6,29.,7.,4.14),
        (-83.,.591,.57,6.1,-72.,14.,4.46),
        (-55.,.252,.5,5.7,34.,-3.,4.52),
        (-39.,.12,.62,6.7,64.,-12.,5.44),
        (-21.,-.34,.42,4.73,16.,8.,4.95),
        (-2.,.139,.59,5.92,-34.,-21.,5.85),
        (16.,.34,.47,5.8,-55.,-8.,4.12),
        (33.,-.36,.698,5.5,34.,3.,5.21),
        (52.,-.207,.45,4.7,16.,-4.,4.02),
        (73.,-.36,.5,6.4,-47.,9.,4.37),
        (84.,.49,.34,5.3,55.,-5.,3.62)):
        out+=crease(mid-x,az,span,w,slope,bow,d,x*.151)
    # One deep fold forks toward the anchoring stitch of the cuff. The
    # pushed-up jacket compresses on that side first.
    last=end+slack*4.3*np.exp(-((end-37.)/41.)**2)
    for x,az,span,w,slope,bow,d in (
        (89.,.032,.63,5.1,39.,-11.,4.21),
        (82.,-.47,.57,5.7,-16.,7.,3.16),
        (71.,.27,.433,4.49,-27.,-3.,4.55),
        (58.,-.42,.503,5.2,43.,12.,4.67),
        (47.,-.09,.52,4.19,13.,-8.,3.3),
        (32.,.149,.551,4.71,-25.,6.,4.6),
        (19.,-.61,.51,4.2,9.,7.,4.97),
        (13.,-.028,.28,4.05,-24.,8.,3.89)):
        out+=crease(last-x,az,span,w,slope,bow,d,x*.14)*(1.-.34*slack)
    return out


def gathered(u,q,f):
    """Ease concentrated inside the crook and below the placket.
    Folds migrate across the forearm as the sleeve takes up slack."""
    slack=s(6,19,f)-.27*s(18,32,f)-.74*s(34,57,f)
    draw=s(32,57,f)
    v=u-UPPER
    st=.49+.5*np.cos(q+.87)
    ridges=(2.4*np.sin(5*q+.018*u)+1.38*np.sin(8*q-.026*u+.4*np.cos(u*.036))+
            .95*np.sin(3*q+.038*u)+.67*np.cos(11*q+.032*u+.72*np.cos(3*q+u*.044)))
    ridges*=.6+np.exp(-((v-23)/125)**2)*.55
    a=v-slack*6.*np.exp(-((v-76)/112)**2)+draw*3.*np.cos(q)
    # Signed fold depth, lay, diagonal bias, longitudinal width, angular reach.
    folds=((-262,3.9,25,.8,8,-.72,1.08),(-238,5.3,40,1.8,8,.3,.79),
           (-218,5.4,-42,.63,13,.02,.69),(-199,3.8,51,.14,7,.73,.64),
           (-162,4.7,-36,1.68,13,-.58,1.),(-125,3.4,40,.4,7,.46,.72),
           (-124,4.2,55,.6,11,1.4,1.05),(-97,5.5,18,-.9,12,-.97,.74),
           (-68,6.7,27,.3,10,-.3,1.31),(-32,5.2,-30,1.4,9,-1.,1.5),
           (-13,4.,-48,-.34,7,1.,.96),(9,7.4,26,.9,9,-.9,1.13),
           (27,4.9,34,.2,7,-.97,1.75),(40,3.68,-22,-.48,9.15,-.04,.95),
           (64,3.26,-41,.213,8,.02,.74),(11,6.,-16,1.72,6,-.66,.67),
           (95,4.4,19,-.34,9.3,-.32,1.06),(121,4.3,39,1.35,10,-.62,.92),
           (152,3.9,-24,-1.,8,.4,1.05),(169,4.2,25,.5,8,-.97,.84),
           (185,5.,19,.7,6,.33,.96),(185,3.2,-32,-.4,7,-.49,.64))
    for ctr,amp,slope,yaw,width,az,reach in folds:
        across=(a-ctr-slope*np.sin(q+yaw)-3.6*np.cos(3*q+ctr*.053))/width
        focus=np.exp((np.cos(q-az)-1)*2/reach**2)
        ridges+=amp*focus*(np.exp(-.54*(across-.84)**2)-1.12*np.exp(-1.29*(across+.32)**2))
    ridges-=np.exp(-((a-15-27*np.sin(q+.22))/8)**2)*4.4*st
    ridges+=slack*(2.1*np.cos(.068*a-2*q)*np.exp(-((v-118.)/96)**2))
    # The longitudinal seam is set a little into the cloth.
    seam=q-seam_path(u)
    seam-=tau*np.round(seam/tau)
    for tuck,bias,length in ((104.,.012,34),(242.,-.016,49),(342.,-.013,20)):
        h=(u-tuck)/length
        local=(seam+bias*(u-tuck)+.164*np.cos(h*1.47))/.125
        ridges+=np.exp(-h*h)*(1.51*np.exp(-(local-1.29)**2*.47)-2.9*np.exp(-local*local))
    ridges-=1.38*np.exp(-(seam/.081)**2)
    ridges-=1.21*np.exp(-((armhole(q)-u)/3.4)**2)
    ridges-=1.17*np.exp(-((elbow_patch(q)-u)/3.9)**2)
    ridges+=.39*np.cos(14*q+u*.049+1.8*np.sin(u*.089+5*q))
    # Break up the wide, slack side of the sleeve. Stop the bias folds
    # short of the tighter underside so the weight hangs at the elbow.
    for c,k,rake,peak,azimuth,span in ((-179.,7.8,26.,3.3,-.54,.82),
        (-123.,6.7,44.,2.9,-.22,.61),(-63.,6.,-35.,4.22,-.014,.73),
        (61.,8.1,-28.,2.24,.66,.58),(123.,9.14,-37.,1.42,.06,.73),
        (172.,13.,8.,2.24,.41,.94)):
        pos=(a-c-rake*np.sin(q-.16)-6.*np.sin(2.*q+.012*c))/k
        fall=np.exp((np.cos(q-azimuth)-1)*2/span**2)
        ridges+=peak*fall*(.73*np.exp(-.48*(pos+1.61)**2)-np.exp(-1.19*pos**2))
    ridges+=slack*np.exp(-((v-145)/65)**2)*np.exp(1.5*(np.cos(q+.3)-1))*2.51
    # Excess circumference caught in two pleats at the wristband.
    # The long one opens towards the elbow as the sleeve rides forward.
    end=CUFF-u
    for a0,lean,width,length,depth in ((-.58,-.008,.116,86.,5.55),
                                       (.26,.0045,.096,49.,2.46)):
        lay=a0+lean*end+.051*np.sin(end*.096+.63)+.075*slack
        dist=q-lay
        dist-=tau*np.round(dist/tau)
        pleat=dist/(width+.00069*np.maximum(0.,end))
        weight=np.exp(-((end-23.)/length)**2)
        ridges+=weight*(1.-.42*slack)*depth*(
            .47*np.exp(-.4*(pleat-1.65)**2)-np.exp(-1.19*pleat*pleat))
    # Crumple at the seam, much shorter than the main elbow gathers.
    across=(v-115.-31.*np.sin(q+.25)-4.*np.sin(4.*q+.31)+5.*slack)/5.34
    ridges+=2.37*np.exp(3.2*(np.cos(q-.16)-1))*(
        .51*np.exp(-.43*(across+.94)**2)-np.exp(-1.16*(across-.33)**2))
    # Sleeve drawn into the inside of the elbow. Let the bias turn
    # out along the seam and lose the trough across the outer surface.
    for centre,slope,span,angle,peak,width in (
            (53.,-44.,.72,-.62,3.1,6.85),
            (88.,11.,.71,-.18,2.87,6.1),
            (145.,19.,.48,-.16,2.35,5.84),
            (167.,-22.,.66,-.44,2.9,6.4)):
        theta=q-angle
        bow=3.78*np.sin(3*theta+centre*.11)+1.18*np.sin(6*theta+.84)
        w=(a-centre-slope*np.sin(theta)-bow)/width
        pinch=np.exp((np.cos(theta)-1.)*2/span**2)
        ridges+=peak*pinch*(.63*np.exp(-.5*(w+1.85)**2)-1.14*np.exp(-w*w))
    # Opposing short folds against the tight inside of the arm.
    inside=np.exp(2.53*(np.cos(q+.648)-1.))
    for pos,lean,depth,breadth,where in (
            (-69.,41.,3.5,6.7,-.445),(-44.,37.,4.6,5.8,-.724),
            (15.,-37.5,2.44,6.52,-.753),(34.,-30.,2.67,7.32,-.548),
            (72.,39.,1.77,6.32,-.27)):
        phi=q-where
        w=(a-pos-lean*np.sin(phi)-2.45*np.cos(3.*phi))/breadth
        pinch=inside*np.exp(4.3*(np.cos(phi)-1.))
        ridges+=depth*pinch*(.76*np.exp(-.42*(w+1.67)**2)-np.exp(-1.08*w*w))
    # On the bobbin side of the felled seam there is a little more
    # fabric between stitches. Gentle ripples turn across it.
    fold=np.exp(-((seam+.117)/.265)**2)*np.exp(-((v-64.)/128.)**2)
    scallop=np.sin(.32*u+8.83*seam+1.52*np.sin(.041*u))
    ridges+=fold*(.94*scallop+.45*np.sin(.512*u+seam*4.+.56))
    ridges+=.33*np.cos(.16*a+9*q-1.6*np.sin(.108*u-2*q))*inside
    # The old rounded undulations carry the weight of this soft cotton.
    # Cut across them with the smaller opposed, compressed folds.
    elbow=np.exp(-((v-5.)/98.)**2)
    cuff=np.exp(-((u-CUFF+66.)/69.)**2)
    ridges*=1.-.238*elbow-.414*cuff
    ridges+=pressed_twill(u,q,slack)
    # A heavy, double topstitched seam rolls over on one side.
    fall=np.exp(-((seam-.083)/.074)**2)
    ridges+=fall*(1.44+.51*np.cos(u*.126+1.13*np.sin(u*.16)))
    ridges-=np.exp(-((seam+.069)/.041)**2)*1.11
    return ridges


def shirt_turn(q,edge,move):
    """A pressed cotton edge forced into a roll against the wrist.
    Pinch on the upper and little-finger sides where it leaves the band.
    Work from the cut coordinates to move the stitching with the edge."""
    def lobe(angle,spread):
        return np.exp(2*(np.cos(q-angle)-1)/spread**2)
    roll=4.8*lobe(-1.25,.559)+6.7*lobe(-.29,.473)+3.1*lobe(.235,.34)
    lip=1.67*lobe(-1.11,.72)+.64*lobe(.11,.37)
    r=lip*np.exp(-((edge-18.5+1.33*np.sin(4*q))/4.05)**2)
    r-=roll*.77*smooth((edge-18.7)/8.15)
    r+=2.34*lobe(-.32,.41)*np.exp(-((edge-12.4+5.4*np.sin(q*3.))/4.42)**2)
    r-=2.62*lobe(-.482,.502)*np.exp(-((edge-19.1+6.3*np.sin(q*3.+.29))/3.76)**2)
    r-=1.28*lobe(.212,.363)*np.exp(-((edge-13.4+4.5*np.sin(q*4.))/3.74)**2)
    # The longer tuck lies almost parallel to the cuff edge. A narrower
    # diagonal pucker changes shape when the twill pushes over the shirt.
    tuck=(edge-11.4+5.7*np.sin(q*3.+1.06)+move*2.6)/3.18
    r+=1.45*lobe(-.89,.493)*(np.exp(-.63*(tuck-1.18)**2)-.91*np.exp(-tuck*tuck))
    pinch=np.sin(q+.385-.036*(edge-16)+.068*move)/.102
    r+=np.exp(-((edge-14.4)/11.6)**2)*lobe(-.391,.93)*(
        1.27*np.exp(-.47*(pinch+1.57)**2)-2.34*np.exp(-pinch*pinch))
    r+=1.05*lobe(-.142,.343)*np.sin(11.6*q+.313*edge)*np.exp(-((edge-12)/9.1)**2)
    # The underside sits tightly inside the turned-back red seam.
    r-=2.01*lobe(1.99,.699)*np.exp(-((edge-1.7)/11.5)**2)
    r-=1.18*lobe(-.67,.381)*np.exp(-((edge-2.1)/9.5)**2)
    return r


def cloth(a,f,delta):
    u,q,extra,part=a.T
    w=wrist(f,delta)
    e=mm(B.elbow_at(Vector(((w-WR)*.001).tolist())))
    d=unit(e-SH)
    z=unit(w-e)
    n=unit(np.cross(d,z))
    b0,b1=np.cross(n,d),np.cross(n,z)
    u=u.copy()
    cut_q=q.copy()
    # Soft rolled band, skewed cut. Tug its leading edge over the shirt.
    move=s(6,19,f)-.45*s(21,41,f)-.6*s(42,60,f)
    # On the push the upper lip slips forward along the starched
    # shirt. Tension falls off before reaching the fastener.
    crown=np.exp(1.87*(np.cos(q+1.28)-1.))
    slip=move*(5.9+6.4*crown)
    u+=(1.52*np.sin(q*3+.22)+1.6*np.sin(q-.43)+slip)*smooth((u-CUFF+52)/50)*(part!=2)
    u+=(1.57*np.cos(q+.21)+3.37*np.sin(q*3.+.25)+1.07*np.sin(8*q-1.613)-5.23*np.exp(5.*(np.cos(q-.01)-1.)))*(part==2)
    # The turned edge caught up on the strap leaves a narrow crescent
    # of calfskin visible at rest. Its raised end softens when pushed.
    u-=(part==2)*(5.04-.7*move)*np.exp(11.6*(np.cos(q-.354)-1.))*smooth((u-HEM+9.)/32.)
    # A few degrees of pronation in the loose cloth lead the fingers.
    # Let the shirt turn only a little inside the wider outer band.
    roll=.149*s(6,19,f)-.101*s(20,32,f)-.17*s(33,48,f)+.083*s(52,74,f)
    q=q+roll*smooth((u-UPPER+24)/210.)*np.where(part==2,.14,1.)
    v=u-UPPER
    q=q+.085*np.sin((u-HEM)*.014)+.06*np.sin(q+.23)*np.sin(.034*u)
    height=np.interp(u,[-70,0,55,150,240,310,361,424,470,CUFF-14,CUFF,HEM],[71,75,74,65,58,59,58,50,47,45,41.5,39.5])
    height=height*np.sqrt(np.maximum(.0001,1-np.minimum(0.,u)**2/66.04**2))
    ridges=gathered(u,cut_q,f)
    height+=ridges*smooth((u+64)/65)*smooth((CUFF+4.-u)/23)
    # The pulled cloth spans the inside of the forearm. A broader flat
    # just behind the cuff keeps each section from reading as a tube.
    # A pressed shoulder head: the front fold disappears into the
    # harness, and two oblique tucks enter the sleeve roll from behind.
    # Pull a little cloth back across the cap as the elbow opens.
    cap=smooth((u+66.)/15.2)*smooth((65.-u)/53.)
    crown=np.exp(2.3*(np.cos(q-.09)-1.))
    phi=q-.006*(u+41.)-.046*move
    pucker=np.exp(4.3*(np.cos(phi-.28)-1.))
    joint=u+32.+15.93*np.sin(q*1.03+.56)-2.31*np.sin(q*3.+.11)
    height+=cap*(-4.25*crown+4.32*np.exp(-((joint+9.)/8.)**2)-5.58*np.exp(-(joint/6.28)**2))
    height+=cap*pucker*(3.26*np.sin(5.03*phi+.041*u)-1.91*np.cos(10.97*phi-.021*u))
    height-=cap*5.07*np.exp(-((u+22.-28.*np.sin(q-.38))/6.67)**2)*np.exp(
        3.75*(np.cos(q-.31)-1.))
    h=height*(1.+.048*np.sin(2*q+.51))
    h-=3.8*np.exp(-((v-113.)/63.)**2)*np.exp(5.*(np.cos(q+.67)-1.))
    h+=2.78*np.exp(-((v-11.)/41.)**2)*np.exp(4.*(np.cos(q-1.12)-1.))
    last=u-HEM
    broad=.6*np.sin(q*4.+.14*last)+1.3*np.sin(3*q+.73)+.7*np.cos(q*6.+.1*last)
    pinch=((-2.24*np.exp(-((np.sin(q+.89+last*.012))/.185)**2)+
            1.42*np.exp(-((np.sin(q+.62+last*.015))/.211)**2))*
           np.exp(-((last-7.)/16)**2))
    shirt=35.08+broad*.66+1.05*np.cos(q*2+1.1)+pinch
    shirt+=1.15*np.sin(q*7+.15*last)*np.exp(-((last-9.)/11.)**2)*np.exp(2.18*(np.cos(q+.37)-1.))
    shirt-=.96*np.exp(-((np.sin(q+1.53+.025*last))/.153)**2)*np.exp(-((last-8.)/8.5)**2)
    shirt+=smooth((last-14.)/9.)*(1.21+.77*np.cos(q*4+.6))
    shirt+=1.24*np.sin(2*q+last*.075)*np.exp(-((last-16)/12)**2)
    shirt+=1.4*np.sin(.271*last+2.*q+.51)*np.exp(3.*(np.cos(q+.99)-1))*np.exp(-((last-12)/10)**2)
    shirt+=shirt_turn(cut_q,a[:,0]-HEM,move)
    shirt-=3.0*smooth((-last-13.)/13.)
    h=np.where(part==2,shirt,h)
    band=-1.85*np.exp(-(np.sin(q+1.55+.028*last)/.225)**2)*np.exp(-((last+27.)/18.)**2)
    h+=band*smooth((u-CUFF+12)/12)*(part!=2)
    # One shallow diagonal crease on the pressed band.
    h-=1.13*np.exp(-((last-10.*np.sin(q+1.74)+21.)/4.)**2)*np.exp(5.3*(np.cos(q+.892)-1.))*(part!=2)
    # Two radiating tucks pulling against the sewn buttonhole.
    bunch=(np.exp(-((last+17.)/12)**2)*np.exp(6*(np.cos(q-.16)-1.)))
    # Leave a planar seat beneath the shank. The tab puckers at the sides.
    anchored=np.exp(-((a[:,0]-HEM+18.)/8.4)**2-((cut_q-.147)/.211)**2)
    h+=1.05*np.sin((last+16)*.34-5*q)*bunch*(part!=2)*(1.-anchored)
    pleat=(a[:,0]-HEM+24.5+13.*np.sin(q+.68))/4.6
    h+=(2.32*np.exp(-.53*(pleat+1.29)**2)-2.8*np.exp(-pleat**2))*np.exp(
        5.62*(np.cos(q+.44)-1.))*(part!=2)*(1.-anchored)*(.98-.49*move)
    # Turn the raw edges of the fastened tab under against the sleeve.
    corner=1.-smooth(np.minimum(.47-cut_q,cut_q+.54)/.076)
    h-=(.38*anchored+2.65*corner)*(part==3)
    h+=(1.52+1.1*np.sin(3*q+move*1.2))*smooth((last+10)/7)*(part!=2)
    h+=broad*smooth((u-CUFF+4)/10)*(part!=2)+extra+.61*(part==4)
    # A folded corner on the shirt is normally raised over the watch.
    # The leading seam of the sliding sleeve presses it nearly flat.
    rim=np.exp(-((a[:,0]-HEM-22.8+1.4*np.sin(q*4.))/4.28)**2)
    h+=rim*np.exp(3.46*(np.cos(q+1.14)-1.))*(2.19-1.66*move)*(part==2)
    # The upper fold catches the return from above, then flattens.
    fold=a[:,0]-HEM+16.-4.3*np.cos(q*3.+.24)-3.7*np.sin(q*2.)
    h+=(4.2-3.81*move)*np.exp(-((fold+8.5*move)/14.)**2)*crown*(part!=2)
    h+=move*2.35*np.exp(-((a[:,0]-CUFF+15.+9.*np.sin(3*q))/9.8)**2)*crown*(part!=2)
    lateral=np.cos(q)*h
    bend=-np.sin(q)*h
    # Quadratic roundover cut to the elbow angle. The inside skin is
    # gathered, the exterior carries tension across a larger arc.
    tr=math.tan(.5*math.acos(np.clip(np.dot(d,z),-1.,1.)))
    fillet=72.+74*max(0,tr-.67)
    t=np.clip(.5+.5*v/fillet,0,1)[:,None]
    def col(x):return x[:,None]
    normal=n*col(lateral)
    off=col(bend)
    left=d*col(v)+b0*off
    right=z*col(v)+b1*off
    mid=off*(b0+b1)/(1.+np.dot(d,z))
    lp=-d*fillet+b0*off
    rp=z*fillet+b1*off
    curved=(1.-t)**2*lp+2*t*(1.-t)*mid+t*t*rp
    curve=np.where(col(v)<-fillet,left,np.where(col(v)>fillet,right,curved))
    xyz=e+normal+curve
    # Roll the cuff with the carpus. Dorsum flat, radial side pinched.
    c=unit(WR-EL)
    normal0=unit(np.cross(EL-SH,c))
    b=unit(np.cross(normal0,c))
    rdir=normal0*col(np.cos(q))-b*col(np.sin(q))
    wide=unit(np.cross(c,np.array([0.,0.,1.])))
    tall=np.cross(wide,c)
    dir2=col(rdir@wide)*wide+col(rdir@tall)*tall*.838
    # Gravity pulls the spare cloth below the wrist and into the elbow.
    xyz[:,2]-=smooth((u-50.)/146.)*(1.7+3.6*np.exp(-((v-35)/88)**2))
    rest=WR+dir2*col(h)+c*col(u-UPPER-LOWER)
    rest[:,2]-=1.39+.925*(part==2)
    pulse=move*np.exp(-((u-CUFF+28)/67.)**2)
    rest+=np.array([-2.18,-1.73,.17])*col(pulse)*(part!=2)[:,None]
    xyz+=np.array([-2.41,-2.82,3.98])*col(pulse)
    rest=over_case(rest,part,extra)
    follow=pivot_hand(rest,f)+delta(f)
    return blend(xyz,follow,smooth(col(u-CUFF+82)/102))


# The watch sits on the wrist bone, just where the trailing edge of the
# hand disappears into the shirtsleeve. A constant frame in the rest pose
# keeps all its machined edges rigid through the rolling motion.
WA = unit(np.array([-.84,.506,-.261]))
WU = unit(np.cross(WA,np.array([0.,0.,1.])))
WH = np.cross(WU,WA)
WT = WR+18.47*WA
WATCH = np.array([WU*cos(pi/10)-WH*sin(pi/10),WA,WH*cos(pi/10)+WU*sin(pi/10)])


def over_case(rest,part,offset):
    """Lift the turned edge over the watch. Carry both plies and the
    stitching together, preserving the roll under the lip."""
    across,along,up=((rest-WT)@WATCH.T).T
    rho=np.hypot(across,along)
    profile=33.97+.037*along-.031*np.maximum(0.,rho-13.75)**2
    # A small bevel of light at the edge of the visible roll, with
    # the excess turning into an oblique fold over the top of the case.
    grain=(along+9.4-.367*across+1.26*np.cos(across*.294))/3.6
    profile+=.31*np.cos(across*.35+along*.48)+2.36*np.exp(-grain**2)
    profile+=1.62*np.exp(-((across+3.4+.26*along)/3.9)**2)*np.exp(-((along+9.)/14.)**2)
    profile+=1.18*np.exp(-((across-11.-.45*along)/3.8)**2)
    ridge=np.exp(-((along+.26*across-1.)/4.41)**2-(across/16.75)**2)
    profile+=ridge*1.67*(part==2)
    profile+=4.04*(part!=2)
    margin=profile-up+.86*offset
    lift=.5*(np.sqrt(margin**2+1.5)+margin)
    lift*=smooth((up-8.)/8.)*smooth((37.-rho)/8.)
    rest=rest+lift[:,None]*WATCH[2]
    # At the sides, the tightly buckled leather forces the linen out
    # around the strap. A rolled-in return still follows the wrist.
    across,along,up=((rest-WT)@WATCH.T).T
    rx=np.where(across>0.,32.72,34.21)
    rz=26.35
    d=np.hypot(across/rx,up/rz)
    near=smooth((21.-abs(along))/11.3)
    lower=1.112+.89*offset/30.+.118*(part!=2)
    gap=lower-d
    dr=.5*(np.sqrt(gap*gap+.0009)+gap)*near/np.maximum(.05,d)
    return rest+(dr*across)[:,None]*WATCH[0]+(dr*up)[:,None]*WATCH[2]


def watch():
    """A glimpse of a brushed-steel case, rolled lug and calfskin strap.
    The dark dial and hour batons share the finish of the acrylic above them."""
    steel=paint('Brushed_steel',(.284,.273,.247),.366,.021,2.96)
    craft.principled(steel).inputs['Metallic'].default_value=.879
    hide=paint('Strap',(.041,.021,.014),.546,.061,1.97)
    face=paint('Smoked_dial',(.024,.025,.022),.289,.005,2.3)
    surf=craft.principled(face)
    surf.inputs['Coat Weight'].default_value=.328
    surf.inputs['Coat Roughness'].default_value=.194
    h=Surface()
    silver=np.array([.297,.292,.271])
    pewter=np.array([.156,.141,.113])
    black=np.array([.016,.015,.012])
    faded=np.array([.535,.485,.322])
    brown=np.array([.076,.033,.018])
    def point(x,y,z,tint):
        return h.v((x,y,z),tint)
    # Turned steel middle, brushed side, narrow bright bevel, dark gasket.
    def turned(profile,n,material=0):
        h.part=material
        prev=None
        for z,r,rgb in profile:
            loop=[]
            for j in range(n):
                q=tau*j/n
                wear=.936+.081*sin(5*q+.61*z)+.055*cos(13*q-.72)
                loop.append(point(cos(q)*r,sin(q)*r,z,rgb*wear))
            if prev: h.band(prev,loop)
            else: h.face(tuple(reversed(loop)))
            prev=loop
        h.face(tuple(prev))
    turned(((21.32,13.,pewter),(21.64,14.5,silver),(22.1,15.3,silver),
            (22.67,15.6,pewter),(22.88,18.2,pewter),(23.46,18.8,silver),
            (23.71,19.,silver),(24.32,19.,silver*.68),(27.54,18.94,silver*.71),
            (27.88,18.73,silver*1.24),(28.12,18.07,black),(28.37,18.,black),
            (28.56,18.28,pewter),(28.91,18.41,silver),(29.74,17.77,silver),
            (29.92,17.37,silver*1.33),(29.95,16.5,pewter),
            (29.74,16.15,black),(29.21,15.98,black)),52)
    turned(((29.27,15.98,black),(29.67,16.11,black),(29.91,15.93,black),
            (30.17,15.2,black),(30.32,13.8,black),(30.43,8.0,black)),52,2)
    # Hour bars and the two hands. The watch runs on UT. Its crown tucks
    # against the inside of the shirt on the pilot's right wrist.
    def bar(theta,r0,r1,w0,w1,h0,h1,clr,mi=0):
        h.part=mi
        prev=None
        for ht,wd in ((h0,1.),(h1-.041,1.),(h1,.794)):
            row=[]
            for r,v in ((r0,-w0),(r1,-w1),(r1,w1),(r0,w0)):
                row.append(point(r*cos(theta)-v*wd*sin(theta),r*sin(theta)+v*wd*cos(theta),ht,clr))
            if prev:h.band(prev,row)
            else:h.face(tuple(reversed(row)))
            prev=row
        h.face(tuple(prev))
    for j in range(12):
        bar(tau*j/12,12.05 if j%3==0 else 12.7,15.38,.48 if j%3==0 else .29,.49,30.08,30.53,faded,2)
    bar(-tau*10.84/12,-1.6,9.,.88,.44,30.32,30.64,silver*1.22)
    bar(-tau*50.5/60,-2.64,13.89,.57,.24,30.58,30.81,faded,2)
    turned(((30.64,1.01,pewter),(30.96,.86,silver),(31.,.43,pewter)),14)
    # Four tapered lugs and a rounded shoulder either side of the band.
    for side in (1,-1):
        for corner in (1,-1):
            h.part=0
            last=None
            for x,ctr,bottom,top,wide in ((12.,11.22,23.,28.,1.58),(16.82,11.65,22.,27.88,1.77),
                    (20.,11.52,20.3,25.8,1.54),(22.75,11.31,18.21,22.7,1.33),
                    (23.27,11.31,18.72,21.89,1.21)):
                seq=((-wide+.32,bottom),(wide-.22,bottom),(wide,bottom+.38),
                     (wide,top-.32),(wide-.38,top),(-wide+.26,top),(-wide,top-.43),(-wide,bottom+.26))
                if side*corner<0:seq=seq[::-1]
                row=[point(x*side,(ctr+d)*corner,z,silver*(.81+.16*sin(z))) for d,z in seq]
                if last:h.band(last,row)
                else:h.face(tuple(reversed(row)))
                last=row
            h.face(tuple(last))
    h.part=1
    # Moulded, slightly burnished leather. Not a straight cylinder. Fit
    # the strap over the ellipsoidal styloid and round under the hand.
    prev=None
    for j,a in enumerate(np.linspace(.742,tau-.742,69)):
        ux,uz=sin(a),cos(a)
        x=(29.47 if ux>0. else 30.86)*ux
        z=22.48*uz-1.38*smooth((.28-uz)/1.13)
        cuff=1.-smooth((min(a,tau-a)-.742)/.61)
        z+=2.62*cuff
        w=8.88+1.08*cuff
        path=((-w+.66,-1.09),(-w,-.55),(-w,.81),(-w+.32,1.69),
              (-w+1.,1.96),(-w+1.52,1.6),(-w+1.84,2.02),
              (0.,2.39),(w-1.84,2.02),(w-1.52,1.6),(w-1.,1.96),(w-.32,1.69),
              (w,.81),(w,-.55),(w-.66,-1.09),(0.,-1.33))
        ring=[]
        for y,ht in path:
            edge=s(w-1.68,w-.29,abs(y))
            tint=brown*(1.+1.6*edge+.23*cos(5*a+1.8*y))
            r=ht+.066*sin(14.7*a+.31*y)+(.095 if ux<0 else -.119)*y
            ring.append(point(x+r*ux,y,z+r*uz,tint))
        ring.reverse()
        if prev:h.band(prev,ring)
        else:h.face(tuple(reversed(ring)))
        prev=ring
    h.face(tuple(prev))
    # A small milling on the crown. Its axle is parallel to the forearm.
    h.part=0
    prev=None
    for y,r in ((18.,1.1),(19.2,1.1),(19.4,2.48),(19.78,2.8),(21.44,2.8),(21.82,2.34)):
        ring=[]
        for j in range(44):
            angle=j*tau/44
            ra=r+(.137 if j%2 else 0.)
            ring.append(point(ra*cos(angle),-y,25.85+ra*sin(angle),silver*.68))
        if prev:h.band(prev,ring)
        prev=ring
    h.face(tuple(prev))
    pos=np.array(h.pos)
    pos[:,2]+=.049*pos[:,1]
    h.pos=WT+pos@WATCH-HIT
    obj=h.object('Wristwatch',[steel,hide,face])
    # Keep the round case rigid. The hand object carries the common
    # translation, and these quaternions only supply the wrist roll.
    obj.parent=COL.objects[P+'Right_hand']
    obj.location=HIT*.001
    obj.rotation_mode='QUATERNION'
    for f in range(1,85):
        obj.rotation_quaternion=Matrix(posture(f)).to_quaternion()
        obj.keyframe_insert('rotation_quaternion',frame=f)
    strike(obj,'Wrist_roll')
    for fc in obj.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'


def suit(delta):
    h=suit_pattern()
    a=np.array(h.pos)
    u,q,extra,part=a.T
    depth=gathered(u,q,1)
    dye=np.array(h.tint)
    weather=np.clip(.916+.051*depth,.445,1.18)
    weather*=1-.21*np.exp(-((u-UPPER-9-42*np.sin(q+.2))/13)**2)
    needle=np.minimum(abs(q-seam_path(u)),abs(q-seam_path(u)-tau))
    weather*=1.-.39*np.exp(-(needle/.076)**2)
    weather*=1.-.27*np.exp(-((u-armhole(q))/5.2)**2)
    weather=np.where(part==0,weather,1.)
    # A touch of chalking at the flexed forearm. Preserve the deep red
    # down in the seams and under the arm.
    chalk=np.exp(-((u-UPPER-66.)/147.)**2)*np.exp(1.7*(np.cos(q+.31)-1.))
    chalk*=smooth((depth+2.35)/7.)*(part==0)
    dye*=weather[:,None]*np.where(part==0,.856,1.)[:,None]
    dye+=np.array([.027,.009,.008])*chalk[:,None]
    # Wear follows the two lips of the seam and dies away in its trough.
    lip=np.exp(-((needle-.103)/.057)**2)
    patch=.55+.25*np.cos(.064*u+q*4.2)+.2*np.cos(.173*u+q*6.1)
    dye+=np.array([.163,.032,.022])*((part==0)*lip*patch)[:,None]
    # Narrow dark bottom of the seam across the shoulder head.
    shoulder_seat=u+32.+15.93*np.sin(q*1.03+.56)-2.31*np.sin(q*3.+.11)
    dye*=(1.-.275*np.exp(-(shoulder_seat/4.32)**2))[:,None]
    # The roll of the shoulder has faded more than the surrounding yarn.
    shoulder=np.exp(-((u-armhole(q)-8.)/8.)**2)
    dye+=np.array([.071,.021,.016])*(shoulder*patch)[:,None]
    # Remove a little dye from the outside bend where the elbow rubs.
    tooth=(.6+.4*np.sin(4.3*q+u*.071))*smooth((depth+1.)/5.)
    abrasion=np.exp(-((u-UPPER+36.)/152.)**2)*np.exp(1.97*(np.cos(q-.69)-1.))
    dye+=np.array([.054,.016,.008])*(tooth*abrasion)[:,None]
    # Show a little lighter warp on abraded rims.
    wear=smooth((u-HEM+6.)/4.)*(.68+.32*np.sin(q*5+.211))
    dye+=np.array([.075,.033,.025])*wear[:,None]*(part==1)[:,None]
    # Fading is strongest on the raised fold in the sun across the wrist.
    crest=np.exp(-((u-HEM+19.-7.*np.cos(3.*q))/24.)**2)*np.exp(2.58*(np.cos(q+1.24)-1.))
    dye+=np.array([.094,.011,.012])*crest[:,None]*((part==1)|(part==3))[:,None]
    # Faint bleaching at the high points at the bend of the forearm.
    scuff=np.exp(-((u-CUFF+89.)/77.)**2)*np.exp(2.6*(np.cos(q+.33)-1.))
    scuff*=smooth((depth+1.25)/6.4)*(part==0)
    dye+=np.array([.023,.007,.005])*scuff[:,None]
    # The oil shadow along the inside of the turned edge catches dust.
    # One thin place in the gauze over the starboard side of the wrist.
    grub=np.exp(-((u-HEM-25.76-.67*np.sin(6.*q))/2.17)**2)*(.7+.3*np.sin(4*q-.17))
    dye[(part==2)]*=np.array([1.031,1.01,.973])
    # Rub and grime on the inside of the turned seam, nearly lost
    # down under the case. Leave the other side of the linen clean.
    cuffline=u-HEM-20.-1.78*np.sin(q*5.+.44)
    soil=.64+.34*np.sin(q*3.43+1.13)
    dye[(part==2)]*=1.-np.array([.422,.456,.44])*(soil*np.exp(-(cuffline/2.34)**2))[(part==2),None]
    # Wear where the shirt tugs on the top corner of the case.
    worn_linen=np.exp(-((u-HEM-17.)/4.23)**2)*np.exp(5.3*(np.cos(q+.395)-1.))
    dye[(part==2)]*=1.-np.array([.16,.192,.24])*worn_linen[(part==2),None]
    dye[(part==2)]*=1.-np.array([.55,.531,.457])*grub[(part==2),None]
    ridge=np.exp(-((u-HEM-6.-2.16*np.sin(q*6.))/11.2)**2)
    dye[(part==2)]*=1.-np.array([.11,.13,.155])*ridge[(part==2),None]
    dye[(part==2)&(u>HEM+23)]*=np.array([.871,.805,.743])
    # Let the lamp skim the cloth rather than burn in a red stripe.
    forearm=smooth((u-UPPER+22.)/69.)*smooth((CUFF+10.-u)/44.)
    dye*=1.-np.array([.177,.072,.066])*(forearm*(part==0))[:,None]
    dye[(part==0)&(u>CUFF-6)]*=.79
    # The inner return facing the instruments is picked clean by
    # repeated rubbing on the bezel. The pressed face stays greyer.
    rolled=smooth((u-HEM-17.)/7.)*np.exp(1.92*(np.cos(q+1.143)-1.))
    pale=rolled*(.794+.138*np.sin(4.86*q+.871)+.055*np.sin(13.6*q))
    dye=np.where((part==2)[:,None],
        blend(dye,np.array([.789,.721,.598]),pale[:,None]),dye)
    # A worn ridge over the wrist bone. The crest flattens and turns
    # out of the light when the outer sleeve takes up its slack.
    cuff_lip=np.exp(-((u-HEM+10.-5.*np.sin(3.4*q+.4))/12.1)**2)
    cuff_lip*=np.exp(2.1*(np.cos(q+.951)-1.))
    dye+=np.array([.084,.023,.017])*(cuff_lip*((part==1)|(part==3)))[:,None]
    # Recess of the stitched buttonhole on the crimson tab.
    slit=(u-HEM+17.61-2.7*(q-.147))/1.964
    welt=smooth((.253-abs(q-.185))/.075)*np.exp(-slit*slit)
    dye[(part==3)]*=1.-.82*welt[(part==3),None]
    # Wear on the high lip of the dished button.
    dye[(part==4)&(extra>4.4)]*=np.array([1.513,1.408,1.365])
    abraded=(part==3)*np.exp(-((q-.14)/.27)**2)*np.exp(-((u-HEM+18.)/11.)**2)
    dye+=np.array([.069,.026,.012])*abraded[:,None]
    stain=np.exp(-((u-HEM-14.-7*np.sin(2*q+.721))/7)**2)
    stain*=np.exp(2.*(np.cos(q+.4)-1))
    dye[(part==2)]*=1.-np.array([.133,.156,.18])*stain[(part==2),None]
    # Pale weft where the outer side rubs an armrest, at a grazing angle.
    worn=np.exp(-((u-UPPER-24.-16*np.cos(q-.4))/44.)**2)
    worn*=np.exp(2.94*(np.cos(q-1.11)-1))
    dye+=np.array([.029,.007,.008])*worn[:,None]
    h.tint=dye
    h.pos=cloth(a,1,delta)
    ob=h.object('Flying_suit',[TWILL,TWILL,LINEN,TWILL,BUTTON],1)
    for number,name in enumerate(('Sleeve','Gauntlet','Shirt','Placket','Button')):
        vg=ob.vertex_groups.new(name=P+name)
        vg.add(np.flatnonzero(part==number).tolist(),1.,'REPLACE')
    cut_coordinates(ob,a)
    twill(TWILL,.588,.506)
    # Long uneven streaks from repeated washing, softened in the grain.
    nt=TWILL.node_tree
    wire=nt.links.new
    ps=craft.principled(TWILL)
    cuts=nt.nodes.new('ShaderNodeAttribute')
    cuts.attribute_name=P+'cut'
    cuts.location=(-1530,-1220)
    streaks=nt.nodes.new('ShaderNodeVectorMath')
    streaks.operation='MULTIPLY'
    streaks.inputs[1].default_value=(.065,.151,.133)
    streaks.location=(-1310,-1210)
    wire(cuts.outputs['Vector'],streaks.inputs[0])
    old=nt.nodes.new('ShaderNodeTexNoise')
    old.location=(-1090,-1190)
    old.inputs['Scale'].default_value=1.0
    old.inputs['Distortion'].default_value=.42
    old.inputs['Detail'].default_value=2.9
    wire(streaks.outputs[0],old.inputs[0])
    dye_var=nt.nodes.new('ShaderNodeMixRGB')
    dye_var.location=(121,510)
    dye_var.blend_type='OVERLAY'
    dye_var.inputs[0].default_value=.387
    wire(ps.inputs['Base Color'].links[0].from_socket,dye_var.inputs[1])
    wire(old.outputs['Fac'],dye_var.inputs[2])
    wire(dye_var.outputs[0],ps.inputs['Base Color'])
    ps.location.x+=415
    nt.nodes.get('Material Output').location.x+=415
    twill(LINEN,.76,.71)
    bake(ob,CLOTH_POSES,(cloth(a,f,delta) for f in CLOTH_POSES))
    breathe(ob,a)
    topstitch(delta)


def build():
    global COL, SKIN, NAIL, TWILL, LINEN, THREADS, BUTTON, HAIR, INHALE
    COL=bpy.data.collections.new('REACH')
    bpy.context.scene.collection.children.link(COL)
    HAIR=paint("Vellus",HORN_BROWN,.553,.01,1.3)
    SKIN=paint('Warm_bare_skin',DERMIS,.453,.105,1.994,skin=True)
    NAIL=paint('Trimmed_nails',IVORY,.301,.039,3.5)
    TWILL=paint('Test_red_twill',FIRST_RED,.789,.083,1.74,fuzz=.136)
    craft.principled(TWILL).inputs['Specular IOR Level'].default_value=.182
    craft.principled(TWILL).inputs['Sheen Tint'].default_value=(.61,.39,.312,1.)
    craft.principled(TWILL).inputs['Sheen Roughness'].default_value=.61
    LINEN=paint('Cuff_linen',IVORY,.641,.125,2.56,fuzz=.166)
    THREADS=paint('Topstitch',THREAD,.64,.072,2.13,fuzz=.062)
    BUTTON=paint('Horn',HORN_BROWN,.307,.023,3.)
    INHALE=rest_motion('Inhalation',BREATH)
    delta=hand()
    suit(delta)
    watch()
