"""TOUCH | A, under the thumb.
The construction frame is the compressed fold in base.polish. Dimensions here
are millimetres. +x follows the fingers, -y is the radial (thumb) side.
The arm, fingertips and textile use the same pose function in this frame.

For the next pass, SHAFTS and TERMINAL give joint positions and nail sizes.
skin_rig returns the animation of any points expressed in rest coordinates.
The outer cloth is the last WARP rows of pattern. Adjust creasing for the
loaded shape, folds for the timing of the peel and swing. Threads.bind
takes fractional column, row, height and radius, all on the moving cotton.
Changing grid resolution requires remapping the stitches below.
"""
import math
from math import sin, cos, pi, exp, sqrt
import random
from functools import lru_cache
import numpy as np
import bpy
import base

SEED = 730630
FINGERS = 4       # the fifth socket, index 4, is the thumb
CAUGHT = 13
NAP = 305
FLUFF = 176
REPAIR_STITCHES = 10
ARM_HAIRS, HAND_HAIRS = 652, 239
FRECKLES = [(-67.,-16.,56.,1.17),(-138.,-24.,59.,1.36)]
DRY = [(-23.,-59.,34.,7.72),(13.,-32.,48.,7.5),(-91.,-19.,61.,11.2)]
SUN_MARKS = [(-46.8,-37.9,53.7,.89),(-65.4,-14.1,56.8,.63),
             (-9.47,-28.8,50.3,.81),(-35.2,-63.4,35.,.89)]

RUBS = ((-52,-67),(48,-42),(12,-54))
BANDS = ((.809,.017,.095),(.844,.011,.122))
LOOSE_LOOPS = ((42,3.1),(90,2.1))
HINGE_LINES = ((-1.86,.29),(.50,.402),(2.62,.262))
CONTACT_GRID = (172,138)
NAIL_ACROSS = 29
LIP_LENGTH, LIP_ARC = 17, 29
SKIN_SUBD = 2
WEFT, WARP = 114, 91
# The hand can sample a little more sparsely between the moments
# when sliding friction catches at the edge of the pad.
FRICTION_CUES = ((29,2.55,1.123),(69.,3.31,.894),(102.64,2.58,.918))
FRAMES = tuple(f for f in range(219) if f%2==0 or 98<=f<=127
               or any(abs(f-centre)<6. for centre,_,_ in FRICTION_CUES))
# The sole traverses a retaining shoulder in less than two frames.
FABRIC_FRAMES = tuple(range(142))+tuple(range(142,219,2))
TISSUE = (.481, .277, .196)
RUDDY = (.464, .189, .139)
VELLUM = (.68,.602,.46)
TAU = 2*pi

def sat(x):
    return np.clip(x,0.,1.)

def smooth(x):
    x = sat(x)
    return x*x*(3.-2.*x)

def bell(x):
    return np.exp(-x*x)

def g(x):
    return exp(-x*x)

def cubic(rows, x):
    return base._spline(rows, x)

@lru_cache(None)
def pose(f):
    p = base.polish(f)
    a = p['yaw']
    c,s = cos(a),sin(a)
    w = p['wrist']
    v = (w - p['elbow']).normalized()
    p['axis'] = np.array([c*v.x+s*v.y, -s*v.x+c*v.y, v.z])
    p['height'] = (w.z-p['pad'].z)*1000
    p['off'] = 1-p['pressure']
    p['pinch'] = float(smooth((f-99.)/14.)*smooth((219.-f)/18.))
    return p

@lru_cache(None)
def sticking(f):
    # Shear in the loaded folds. The wrist carries on as the sole checks,
    # then the bias takes up the few millimetres of slip. No change to the
    # shared path at the wrist, cuff, contact centres or match frames.
    dx,dy=0.,0.
    for t,width,scale in FRICTION_CUES:
        off=f-t
        if abs(off)>4*width: continue
        v=pose(t+1)['pad']-pose(t-1)['pad']
        c,s=cos(pose(t)['yaw']),sin(pose(t)['yaw'])
        # Ease through the stationary phase. The wrist rolls on and
        # rolls off, loading the cotton before sliding starts again.
        q=off/width
        grip=-500*scale*off*(1.+.194*q*q)*g(q)
        dx+=grip*(v.x*c+v.y*s)
        dy+=grip*(v.y*c-v.x*s)
    return dx,dy

@lru_cache(None)
def gathering(f):
    # The thumb takes the load a little before the first two fingertips.
    # A brief relaxation lets fresh cotton feed under the index. The
    # second pass begins with the thumb and is slightly more oblique.
    first=g((f-29.05)/6.21)
    last=g((f-98.9)/5.31)
    give=g((f-62.65)/5.37)
    close=g((f-69.93)/6.06)
    return .94*first+last-.72*give+.59*close, give-close

def film_action(block):
    a=block.animation_data.action
    if not a.name.startswith('TOUCH_'):
        a.name='TOUCH_'+a.name
    return a

def make_pad():
    global col, grip
    col, root = base.package('TOUCH')
    grip=bpy.data.objects.new('TOUCH_Stroke',None)
    col.objects.link(grip)
    grip.parent=root
    grip.empty_display_size=.012
    for f in range(-1,219):
        p=pose(f)
        grip.rotation_euler.z=p['yaw']
        grip.location=p['pad']
        for k in ('location','rotation_euler'):
            grip.keyframe_insert(data_path=k,frame=f)
    film_action(grip)

def attr(me,label,values,color=False):
    if color:
        a=me.color_attributes.new(name=label,type='FLOAT_COLOR',domain='POINT')
        values = np.column_stack([values,np.ones(len(values))])
    else:
        a=me.attributes.new(name=label,type='FLOAT_VECTOR',domain='POINT')
    a.data.foreach_set('color' if color else 'vector',np.asarray(values,'f').ravel())

def surface(name,verts,faces,mats,indices=None,sub=0):
    name='TOUCH_'+name
    me=bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts)*.001,[],faces)
    for mat in mats: me.materials.append(mat)
    if indices is not None:
        me.polygons.foreach_set('material_index',np.array(indices,dtype=np.int32))
    me.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    me.update()
    ob=bpy.data.objects.new(name,me)
    col.objects.link(ob)
    ob.parent=grip
    if sub:
        m=ob.modifiers.new('TOUCH_Soft edges','SUBSURF')
        m.levels=m.render_levels=sub
        m.show_only_control_edges=True
    return ob

def bake(ob, calc,frames=FRAMES):
    """Absolute keys permit random access, deformation blur and compact fcurves."""
    for f in frames:
        k=ob.shape_key_add(name='TOUCH_%03d'%f,from_mix=False)
        kb=ob.data.shape_keys
        if f==frames[0]:
            kb.name=ob.name+'_poses'
            kb.use_relative=False
        k.interpolation='KEY_CARDINAL'
        v=calc(f)
        k.data.foreach_set('co',np.asarray(v*.001,'f').ravel())
        kb.eval_time=k.frame
        kb.keyframe_insert(data_path='eval_time',frame=f)
    for fc in film_action(kb).fcurves:
        for pt in fc.keyframe_points: pt.interpolation='LINEAR'

class Paint:
    def __init__(self,name,c,rough):
        m=bpy.data.materials.new('TOUCH_'+name)
        m.diffuse_color=(*c,1.)
        m.use_nodes=True
        self.m=m
        self.t=m.node_tree
        self.bs=next(n for n in self.t.nodes if n.type=='BSDF_PRINCIPLED')
        self.set('Base Color',(*c,1.))
        self.set('Roughness',rough)
        self.set('IOR',1.415)
        self.set('Specular IOR Level',.36)

    def plug(self,slot,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.t.links.new(value,slot)
        else:
            slot.default_value=value

    def set(self,name,value):
        self.plug(self.bs.inputs[name],value)

    def node(self,kind,**ins):
        n=self.t.nodes.new('ShaderNode'+kind)
        for k,v in ins.items():
            self.plug(n.inputs[k],v)
        return n

    def var(self,attribute,field='Vector'):
        n=self.node('Attribute')
        n.attribute_name=attribute
        return n.outputs[field]

    def noise(self,v,scale,detail=3,rough=.58):
        return self.node('TexNoise',Vector=v,Scale=scale,Detail=detail,Roughness=rough).outputs[0]

    def op(self,mode,x,y):
        n=self.node('Math')
        n.operation=mode
        self.plug(n.inputs[0],x)
        self.plug(n.inputs[1],y)
        return n.outputs[0]

    def mul(self,x,y):
        return self.op('MULTIPLY',x,y)

    def add(self,x,y):
        return self.op('ADD',x,y)

    def mix(self,f,a,b,mode='MIX'):
        n=self.node('MixRGB',Fac=f,Color1=a,Color2=b)
        n.blend_type=mode
        return n.outputs[0]

    def bump(self,h,distance,strength):
        self.set('Normal',self.node('Bump',Height=h,Distance=distance,Strength=strength).outputs[0])

    def done(self):
        def layout(n,i,depth):
            if depth.get(n,-1)>=i: return
            depth[n]=i
            for pin in n.inputs:
                for l in pin.links:
                    layout(l.from_node,i+1,depth)
        depth={}
        layout(next(n for n in self.t.nodes if n.type=='OUTPUT_MATERIAL'),0,depth)
        gaps={}
        for n,i in depth.items():
            y=gaps.get(i,400)
            n.location=(320-285*i,y)
            gaps[i]=y-(640 if n.type in ('TEX_NOISE','BSDF_PRINCIPLED','TEX_VORONOI') else 345)
        return self.m

def field(a,v,site,radius):
    d=a.node('VectorMath')
    d.operation='DISTANCE'
    a.plug(d.inputs[0],v)
    a.plug(d.inputs[1],site)
    q=a.node('MapRange',Value=d.outputs[1])
    q.interpolation_type='SMOOTHSTEP'
    q.inputs['From Min'].default_value=.21*radius
    q.inputs['From Max'].default_value=radius
    q.inputs['To Min'].default_value=1.
    q.inputs['To Max'].default_value=0.
    return q.outputs[0]

def strength(a):
    n=a.node('Value').outputs[0]
    for f in FRAMES:
        n.default_value=pose(f)['pressure']
        n.keyframe_insert(data_path='default_value',frame=f)
    film_action(a.t)
    return n

def weighted(a,v,sites):
    w=0.
    for x,y,z,r in sites: w=a.add(w,field(a,v,(x,y,z),r))
    return w

def skin_mat():
    a=Paint('Sun and wind',TISSUE,.49)
    c=a.var('capillaries','Color')
    v=a.var('rest')
    broad=a.noise(v,.076,3,.52)
    detail=a.noise(v,.41,3.)
    pores=a.noise(v,2.85,1.)
    result=a.mix(.325,c,a.add(.18,a.mul(broad,1.65)),'MULTIPLY')
    result=a.mix(.56,result,a.add(.39,a.mul(detail,1.19)),'MULTIPLY')
    # Short cell borders and pores on the dorsal surface. Scale is in mm.
    cells=a.node('TexVoronoi',Vector=v,Scale=1.64)
    cells.feature='DISTANCE_TO_EDGE'
    cells.inputs['Detail'].default_value=0.
    network=cells.outputs[0]
    edge=a.op('MINIMUM',a.mul(network,6.7),1.)
    # Freckles have warmer ragged edges. A pair sits close together
    # on the same extensor. Project in the local rest pose, so these
    # travel with the tissues and not with the camera.
    dry=weighted(a,v,DRY)
    dryness=a.mul(dry,a.add(.147,a.mul(.576,pores)))
    c=a.mix(dryness,result,(.657,.431,.308,1))
    v2=a.node('VectorMath')
    v2.operation='MULTIPLY'
    a.plug(v2.inputs[0],v)
    a.plug(v2.inputs[1],(1.,1.,.022))
    shade=a.add(.133,a.mul(1.25,detail))
    for x,y,z,r in FRECKLES+SUN_MARKS:
        c=a.mix(a.mul(shade,field(a,v2.outputs[0],(x,y,z*.022),r)),c,(.142,.061,.027,1))
    # Old healing scratch near the index knuckle. Sharp at the middle,
    # dark at the root, then almost disappearing in the drier skin.
    here=(-38.3,-28.1,55.4)
    vec=(.578,-.816,0.)
    plane=a.node('VectorMath')
    plane.operation='DOT_PRODUCT'
    a.plug(plane.inputs[0],v)
    a.plug(plane.inputs[1],vec)
    line=a.add(plane.outputs[1],-sum(x*y for x,y in zip(here,vec)))
    dist=a.op('ABSOLUTE',a.add(line,a.add(-.795,a.add(a.mul(broad,1.08),a.mul(.51,detail)))),0.)
    extent=field(a,v,here,6.44)
    trace=a.mul(extent,a.op('MAXIMUM',0.,a.add(1.,a.mul(-1.51,dist))))
    cut=a.mul(extent,a.op('MAXIMUM',0.,a.add(1.,a.mul(-.735,dist))))
    c=a.mix(a.mul(.61,cut),c,(.319,.136,.083,1.))
    c=a.mix(a.mul(.67,trace),c,(.734,.47,.315,1.))
    # Grey dust sticks to the side of the thumb and remains trapped in
    # the deeper creases behind a fingertip and the side of the index.
    fine=a.noise(v,1.36,1.)
    grit=weighted(a,v,[(-35.2,-65.,32.,6.45),(-19.,-63.,28.2,4.1),
                       (33.,-33.,28.,4.95),(9.,-32.,47.8,3.8)])
    bit=a.op('MAXIMUM',0.,a.add(-.84,a.add(a.mul(1.72,fine),a.mul(.48,broad))))
    c=a.mix(a.mul(grit,bit),c,(.127,.081,.059,1.))
    # Pressure at the lateral tip of the thumb pushes the blood out.
    press=strength(a)
    pad=field(a,v,(-7.6,-55.1,19.4),10.4)
    c=a.mix(a.mul(a.mul(pad,press),.86),c,(.683,.483,.32,1.))
    tension,flush,vein=a.node('SeparateXYZ',Vector=a.var('load')).outputs[:]
    c=a.mix(a.mul(tension,press),c,(.576,.37,.226,1.))
    c=a.mix(a.mul(flush,.214),c,(.56,.121,.095,1.))
    c=a.mix(a.mul(vein,.172),c,(.139,.24,.184,1.))
    # Specularity changes at the joint. A light oily film only where
    # the sweat has not been buffed off by the pile.
    rough=a.add(a.add(.173,a.mul(.462,detail)),a.mul(.264,dryness))
    a.set('Roughness',a.add(rough,a.mul(.113,grit)))
    # A single varying lobe carries the oily glints.
    a.set('Specular IOR Level',a.add(.419,a.mul(.142,broad)))
    a.set('Subsurface Weight',.652)
    a.set('Subsurface Scale',.00183)
    a.set('Subsurface Radius',(1.,.451,.263))

    # Bump includes microscopic, elongated interlocking cells around the joints.
    joints=a.var('crease')
    # Darker gaps in the grain follow the bent knuckle. Distort the fine
    # interlocking cells with the larger stretch before combining the two.
    warp=a.add(a.mul(.29,fine),a.mul(.59,broad))
    local=a.node('VectorMath')
    local.operation='ADD'
    a.plug(local.inputs[0],joints)
    a.plug(local.inputs[1],warp)
    cracks=a.node('TexVoronoi',Vector=local.outputs[0],Scale=.763)
    cracks.feature='DISTANCE_TO_EDGE'
    cracks.inputs['Detail'].default_value=0.
    crease=a.op('MINIMUM',a.mul(cracks.outputs[0],7.6),1.)
    field_weight=a.var('hinges','Fac')
    broken=a.op('MAXIMUM',.06,a.add(-.32,a.mul(2.24,detail)))
    wr=a.mul(a.mul(field_weight,broken),a.mul(.78,a.add(crease,-.671)))
    height=a.add(a.add(a.mul(.304,edge),wr),a.add(pores,a.mul(.71,detail)))
    # The narrow warm flush runs across each deep fold and breaks as it
    # comes around the pad. Dry skin on the side of the thumb catches light.
    relief=a.add(a.mul(.383,wr),a.mul(.196,edge))
    height=a.add(a.add(height,a.mul(-1.17,trace)),a.mul(.37,cut))
    # Broken creases at the base of the thumb. A shallow warm trough
    # pinches up on just one side as the thumb rolls into opposition.
    arc,fork,web=a.node('SeparateXYZ',Vector=a.var('web')).outputs[:]
    wander=a.add(a.add(a.mul(detail,.787),a.mul(broad,1.52)),-1.13)
    def furrow(coord,offset,inv):
        path=a.add(a.add(coord,offset),wander)
        return a.op('MAXIMUM',0.,a.add(1.,a.mul(-inv,a.op('ABSOLUTE',path,0.))))
    stress=a.mul(web,a.mul(a.add(.69,a.mul(.52,press)),broken))
    valley=a.add(furrow(arc,.27,2.31),a.mul(.71,furrow(fork,0.,2.95)))
    valley=a.mul(stress,a.add(valley,a.mul(.48,furrow(arc,-1.52,3.48))))
    height=a.add(height,a.add(a.mul(-1.45,valley),a.mul(a.mul(.52,stress),furrow(arc,-.44,1.52))))
    relief=a.add(relief,a.mul(-.235,valley))
    a.set('Base Color',a.mix(.81,c,a.add(.883,relief),'MULTIPLY'))
    a.bump(height,.00018,.598)
    return a.done()

def keratin():
    # Ridges and hairline scratches interrupt the gliding highlight.
    a=Paint('Shell and moons',(.583,.298,.225),.32)
    c=a.var('capillaries','Color')
    v=a.var('rest')
    streaks=a.noise(a.var('crease'),1.78,3,.53)
    polish=a.noise(v,.53,3)
    c=a.mix(.49,c,a.add(.38,a.mul(streaks,1.24)),'MULTIPLY')
    c=a.mix(.38,c,a.add(.34,a.mul(polish,1.31)),'MULTIPLY')
    c=a.mix(a.mul(a.var('hinges','Fac'),a.mul(strength(a),.52)),c,(.721,.53,.381,1))
    a.set('Base Color',c)
    a.set('Roughness',a.add(.198,a.add(a.mul(.195,polish),a.mul(.101,streaks))))
    a.set('IOR',1.473)
    a.set('Specular IOR Level',.385)
    a.set('Coat Weight',.125)
    a.set('Coat Roughness',.307)
    a.set('Subsurface Weight',.365)
    a.set('Subsurface Scale',.00064)
    a.bump(a.add(a.noise(v,3.7),a.mul(2.47,streaks)),.000079,.54)
    return a.done()


class Net:
    """One continuous skin with a window for the first metacarpal and shared webs."""
    def __init__(self):
        self.p=[]
        self.f=[]
        self.c=[]
        self.which=[]
        self.marks=[]

    def v(self,p,c=TISSUE,finger=-1,mark=None):
        self.marks.append(mark or (*p,0.))
        self.p.append(p)
        self.c.append(c)
        self.which.append(finger)
        return len(self.p)-1

    def band(self,u,v,skip=()):
        for j in range(len(u)):
            if j in skip: continue
            k=(j+1)%len(u)
            self.f.append((u[j],v[j],v[k],u[k]))

    def seal(self,ring,first=False):
        self.f.append(tuple(ring if first else reversed(ring)))

    def show(self,name,m,sub):
        p=np.asarray(self.p)
        o=surface(name,p,self.f,[m],sub=sub)
        attr(o.data,'rest',p)
        if hasattr(self,'load'):
            attr(o.data,'load',self.load)
            attr(o.data,'web',self.web)
        attr(o.data,'capillaries',self.c,True)
        attr(o.data,'crease',np.array(self.marks)[:,:3])
        attr(o.data,'hinges',np.repeat(np.array(self.marks)[:,3:4],3,axis=1),True)
        bake(o,skin_rig(p,np.asarray(self.which)))
        return o

def skin_rig(rest,which):
    # The axis of the forearm follows elbow and wrist; the pronated hand
    # rolls out of the turn progressively across the carpus.
    x,y,z=rest.T
    arm=smooth((-x-82.)/69.)[:,None]
    about_wrist=rest-(-110,0,47)
    hand=smooth((x+99.)/70.)
    thumb=smooth((-y-34.)/19.)*smooth((x+85)/47)
    pad_thumb=np.where(which==4,1.,thumb)*smooth((x+59)/28.)
    pinch_y=smooth((-y-28.)/15.)*smooth((x+48.)/37.)
    end=smooth((x+18.)/54.)
    tips=np.where(which>=0,end,0)
    deep=smooth((36-z)/25.)
    on_thumb=np.where(which==4,1.,0.)
    roll=on_thumb*smooth((x+46)/29.)
    wrist_side=smooth((x+111.)/42.)*smooth((50-x)/64.)
    # Bend from the second knuckle. Each phalanx takes up the change
    # of load at a different time, the two outer ones lag most.
    digit_masks=[]
    for i in range(FINGERS):
        _,x0,y0,z0,*_=SHAFTS[i][2]
        w=(which==i)*smooth((x-x0+13.)/25.)
        digit_masks.append((w,x0,y0,z0))
    band=smooth((-y-27)/14.)*smooth((x+69)/25.)
    # The index rolls off the middle finger a few degrees as the rag is picked up.
    turn=(which==0)*smooth((x-12.)/27.)
    # Soft lateral tissue displaces outwards on contact. It yields at the
    # underside of the thumb, close to the fold that the nail pinches.
    bulb=(which==4)*bell((x+12.)/16.)*smooth((23.-z)/12.)
    leading=bulb*bell((y+57.)/8.)
    flat=bulb*smooth((13.-z)/7.)
    growing=(which==4)*bell((x+31.)/17.)*bell((y+62.)/10.)*bell((z-27.)/9.)
    # Load travels back from the pressing digit to the tendons on
    # the dorsum. Keep the thin valley between them. The overlying skin
    # shifts a fraction of the extensor excursion.
    tendons=[]
    knuckle=[]
    for i,(X,Y) in enumerate(((-24.,-26.4),(-18.,-4.4),(-23.,17.1),(-35.,36.))):
        yy=Y*(.31+.69*smooth((x+162.)/138.))+.83*np.sin(.12*x+.8*i)
        shaft=bell((x+65.)/39.)*smooth((z-44.)/11.)*smooth((x+112.)/25.)
        tendons.append(shaft*(bell((y-yy)/3.91)-.41*bell((y-yy+5.12)/3.54)))
        knuckle.append(bell((x-X)/10.1)*bell((y-Y)/8.1)*smooth((z-38.)/11.))
    shoulder=bell((x+47.)/9.)*bell((y+57.)/12.)*bell((z-39.)/7.25)
    webbed=bell((x+36.)/10.6)*bell((y+39.)/7.91)*bell((z-34.)/12.)
    oppose=on_thumb*smooth((x+40.)/33.)
    fold=bell((x+8.)/19.)*bell((y+48.)/14.1)
    knuckle_masks=[]
    for i in range(4):
        knuckle_masks.append((which==i)*smooth((x+11.)/33.))
    resistance=smooth((x+107)/78)*(.73+.27*smooth((49.-z)/23.))*(1.-.32*smooth((y+24.)/59.))
    def at(f):
        p=pose(f)
        rx,ry,rz=p['axis']
        K=np.array([[0,-ry,-rz],[ry,0,0],[rz,0,0]])
        R=K+(K@K)/(1+rx)
        P=rest+arm*(about_wrist@R.T)
        w=p['height']-47.
        d=p['off']
        pinch=p['pinch']
        P[:,2]+=w*(1-hand)+(d*(9+deep*1.5)-pinch*4.)*hand
        P[:,2]+=pad_thumb*(3.5*d-1.5*pinch)
        P[:,1]+=pinch_y*(1.42*d+3.62*pinch)+tips*(-pinch*.91)
        P[:,0]-=(d*1.2+pinch*1.67)*tips+thumb*1.72*d
        P[:,2]+=(1.-deep)*tips*(d*1.3+pinch*2.27)
        # Local compliance of soft tissues over changes in the height
        # of the glass seats. Leave the actual wrist and cuff fixed.
        loose=sum(w*(pose(f+j)['pad'].z-p['pad'].z)
                  for j,w in ((-3,.088),(-2,.116),(-1,.14),(1,.14),(2,.116),(3,.088)))
        P[:,2]+=hand*loose*956.
        # Tendons tighten on the two downbeats, the thumb rolls across
        # the fold at the end of each sweep and pinches in on the lift.
        drive=.67*g((f-29)/5.)+.88*g((f-99.)/4.6)
        curl=pinch*float(smooth((p['lift']-.003)/.034))
        a=.157*d+.182*pinch-.066*drive+.047*cos(.126*f-.85)+.094*curl
        b=.083*d+.044*pinch-.023*drive+.066*curl
        dy=(y+50.7)-.29*(x+21.)
        dz=(z-23.)+.32*(x+21.)
        P[:,1]+=roll*(dy*(cos(a)-1)-dz*sin(a)+(x+22.)*sin(b))
        P[:,2]+=roll*(dy*sin(a)+dz*(cos(a)-1))
        P[:,0]+=roll*((x+22.)*(cos(b)-1)-dy*sin(b))
        P[:,1]+=band*bell((z-12)/8.)*1.12*(y+51.)*.09*(1.-d)
        load=(1.-d)*(.67+.33*drive)
        P[:,1]-=load*(1.5*leading+.69*growing)
        P[:,2]+=1.63*load*flat
        P[:,0]+=load*(.79*flat+.44*leading)
        for j,(ridge,head) in enumerate(zip(tendons,knuckle)):
            taut=pose(f-1.41-.77*j)['pressure']
            bear=g((f-29.-j*.74)/5.3)+g((f-99.-j*.66)/4.6)
            strain=taut+.51*bear+.35*pinch
            P[:,2]+=ridge*(.89*strain+.18*sin(.149*f+j*.41))
            P[:,2]+=head*(.74*taut+.68*bear+.9*pinch)
            P[:,0]+=head*(1.25*strain-.61)
        P[:,1]-=shoulder*(.79*drive+.51*pinch)
        P[:,2]+=shoulder*(1.04*drive+.53*pinch)
        P[:,0]+=webbed*(1.17*drive+1.21*pinch)
        P[:,2]+=webbed*(1.59*drive+.77*pinch)
        P[:,1]+=webbed*.636*drive
        # The broad pad rolls into the fold, sliding across the trapped
        # yarns. Rotate the flexed thumb about its long axis as it rolls.
        load,feed=gathering(f)
        tilt=.091*load
        P[:,1]+=oppose*(2.6*load-.36*feed-(z-22.)*sin(tilt))
        P[:,2]+=oppose*(-1.29*load+(y+51.)*sin(tilt))
        P[:,0]-=oppose*(1.26*load-.82*feed)
        P[:,2]+=fold*flat*.56*load
        for j,mask in enumerate(knuckle_masks):
            take,slip=gathering(f-.91-1.24*j)
            P[:,1]-=mask*((1.75,1.02,.89,.53)[j]*take-(.69,.12,.27,.79)[j]*slip)
            P[:,0]+=mask*((1.46,.91,-.24,-.55)[j]*slip-(1.27,.71,-.21,-.65)[j]*take)
            P[:,2]+=mask*((1.41,1.57,1.04,.36)[j]*slip-(.48,.37,.22,.14)[j]*take)
        P[:,2]+=wrist_side*(.71*drive+.43*sin(.105*f))*smooth((z-45)/10.)
        for i,(mask,dx,dy,dz) in enumerate(digit_masks):
            relax=pose(f-1.18*i-.43)['off']
            engage=pose(f-1.04*i)['pinch']
            # Strongest curl on the index, weakest on the middle finger.
            angle=(.042,.018,.035,.052)[i]*relax+(.206,.134,.17,.196)[i]*engage
            angle+=curl*(.17,.135,.156,.11)[i]
            angle+=.017*sin(.148*f+i*2)+.015*sin(.31*f-.72*i)
            swing=(.037*relax*sin(f*.098+.93*i)-.071*engage)*(1 if i==0 else .47)
            swing-=curl*(.091,.061,.03,.018)[i]
            P[:,0]+=mask*((x-dx)*(cos(angle)-1.)+(z-dz)*sin(angle))
            P[:,2]+=mask*(-(x-dx)*sin(angle)+(z-dz)*(cos(angle)-1.)
                     +4.9*(relax-d)+2.47*relax+1.2*(i-1)*engage)
            P[:,1]+=mask*swing*(x-dx)
        twist=turn*(.051*d+.209*curl)
        # Rotation around the distal shaft in its own flexed frame.
        wr=y+25.1
        zc=(z-24.+(x-34.)*.63)*.858
        rr=wr*np.sin(twist)+zc*(np.cos(twist)-1.)
        P[:,0]+=rr*(.46+.43*curl)
        P[:,1]+=wr*(np.cos(twist)-1.)-zc*np.sin(twist)
        P[:,2]+=rr*(.88-.41*curl)
        rx,ry=sticking(f)
        P[:,0]+=rx*resistance
        P[:,1]+=ry*resistance
        return P
    return at

# x, y, z, half-width and dorsal and palmar radii. At -110 the forearm
# pose rotates about this very section. At the distal edge we form four sockets.
CUFF=-110.-(.266*.67+base.CUFF_OVERLAP)*1000
PALM=[
 (CUFF,0,47,49,49,49),(-290,0,47,51,49,50),(-256,-1.5,48,48.7,46.9,45.6),
 (-214,-2.6,48,41.8,39.5,37),(-182,-2.5,47,34.8,30.6,29.7),
 (-151,-1,46,31.1,24.4,24.3),(-133,.3,46,30.4,22.65,21.8),
 (-121,.1,46.8,31,22,20.7),(-110,0,47,30,20.9,20.8),
 (-97,.7,45.5,32.4,19.7,22.4),(-84,1.1,43.1,36.7,18.7,24.),
 (-67,1.7,41,40.7,17.1,23.2),(-52,2.4,40.5,42.4,16.1,20.),
 (-41,3.8,39.9,42.2,16.6,17.1),(-28,4.4,39.6,41.1,15.8,15.5),
 (-22,4.5,39.4,40.9,15.1,14.),(-13,4.7,39.5,40.3,12.5,12.6)]

def flesh(blood,shade=1.,pale=0.):
    return tuple(shade*(a+(b-a)*blood+q*pale) for a,b,q in zip(TISSUE,RUDDY,(.118,.109,.076)))

def spoke(j):
    # 32 dorsal, six ulnar, 32 palmar, six radial
    if j<=32: return (-1+2*j/32)*1.128
    if j<=38: return 1.128+(pi-2*1.128)*(j-32)/6
    if j<=70: return pi+(-1+2*(j-38)/32)*1.128
    return pi+1.128+(pi-2*1.128)*(j-70)/6

def trunk(net):
    prev=None
    # Open the radial side of the palm from this half ring through the next eight.
    xs=[CUFF,CUFF+1.5,-291,-264,-249,-233,-216,-200,-185,-174,-164,
        -148,-142,-136,-131,-126,-121,-117,-113,-110,-107,-104,-100,
        -96,-90,-84,-78,-72,-66,-60,-55,-50,-45,-41,-37,-33,-29,-26,-23,-20,-17,-13]
    a,b=xs.index(-96),xs.index(-33)
    top,bot=6,-11
    opening=set(j%76 for j in range(bot,top))
    wrist=[]
    for h,x in enumerate(xs):
        ring=[]
        cy,cz,rw,rt,rb=cubic(PALM,x)
        q=float(smooth((x+111)/76.))
        end=float(smooth((x+44)/31.))
        for j in range(76):
            if a<h<b and j in opening and j!=bot%76:
                ring.append(None)
                continue
            t=spoke(j)
            ca,sa=cos(t),sin(t)
            yy,zz=sa,ca
            if j<=32 or 38<=j<=70:
                # Broad, relatively flat dorsum over the small carpals
                r=j/32 if j<=32 else (70-j)/32
                yy+=q*((2*r-1)*.937-sa)
                zz+=q*((1.-.26*(2*r-1)**2)*(1 if j<=32 else -1)-ca)
            else:
                r=1 if j<=38 else 0
                zz+=q*ca*.665
                yy+=q*sa*.038
            y=cy+rw*yy
            z=cz+zz*(rt if ca>0 else rb)
            X=x
            # ulnar styloid, thumb abductor and small lateral hollows
            y+=1.9*g((x+122)/8.3)*g((yy-.99)/.25)
            z+=1.94*g((x+121)/9.8)*g((yy-.79)/.248)*max(0.,ca*1.51)
            y-=1.44*g((x+116)/8.27)*g((yy+.98)/.24)
            z+=q*(.6-4.75*yy**2-2.65*yy)
            z-=4.8*q*g((x+74)/22.)*g((yy+.58)/.36)*max(-ca,0)
            # palm hollow between thenar and hypothenar eminences
            z+=5.8*q*g((x+61)/25)*g((yy-.06)/.35)*max(-ca,0)
            X+=end*(5.-17.*(r-.36)**2-6*r**2)
            blood,pale,shade=.07,0.,1.
            if ca>0:
                for i,(k,ky) in enumerate(((-24,-26.4),(-18,-4.4),(-23,17.1),(-35,36.))):
                    tend=ky*(.31+.69*float(smooth((x+162)/138)))+.83*sin(x*.12+i*.8)
                    rise=g((X-k)/10.2)*g((y-ky)/7.5)
                    z+=rise*4.2
                    z+=g((x+67)/48)*g((y-tend)/3.2)*(1.74 if i<3 else 1.3)
                    z-=g((x+48)/23)*g((y-tend-7.)/4.8)*1.15
                    blood+=rise*.78
                z+=.87*g((x+142)/41)*sin(.27*y+x*.029)
                z-=.425*g((x+109-2*sin(.11*y))/4.1)
            else:
                z+=.92*g((x+111+3*sin(.09*y))/2.2)+.64*g((x+103+4*sin(.09*y-.7))/2.)
                pale=.83
            if x<-120:
                z+=2.4*g((x+215)/47)*sin(3*t+x*.013)
                y-=2.64*g((x+200.)/38.)*g((yy+.85)/.34)
                z+=2.86*g((x+202.)/42.)*g((yy+.41+(x+209)*.005)/.325)*ca
            # Raised brachioradialis, shallow hollow behind it and the
            # longer ridge of the extensor. All fade before the sleeve.
            slope=(x+195.)/65.
            outer=(2.37*g((x+220.)/46.)*g((yy+.776+.138*slope)/.39)
                  -1.76*g((x+177.)/33.)*g((yy+.53+.17*slope)/.205)
                  +1.3*g((x+157.)/45.)*g((yy+.24+.22*slope)/.172)
                  +2.4*g((x+220.)/47.)*g((yy-.826-.103*slope)/.43)
                  -1.66*g((x+175.)/32.)*g((yy-.922)/.21))
            outer*=float(smooth((x-CUFF-22.)/65.)*smooth((-x-98.)/49.))
            outer*=.56+.44*max(ca,0.)
            y+=outer*sa
            z+=outer*ca
            z+=1.54*g((x+183.)/61.)*g((yy+.606+.15*slope)/.1)*max(ca,0.)
            ring.append(net.v((X,y,z),flesh(blood,shade,pale)))
        if prev:
            net.band(prev,ring,opening if a<h<=b else ())
        else:
            net.seal(ring,True)
        prev=ring
        wrist.append(ring)
    # Walk the margin of the first web from its dorsal centre.
    rim=([wrist[h][top] for h in range(a+6,b)]+
         [wrist[b][j%76] for j in range(top,bot,-1)]+
         [wrist[h][bot] for h in range(b,a,-1)]+
         [wrist[a][j%76] for j in range(bot,top)]+
         [wrist[h][top] for h in range(a,a+6)])
    seams=[]
    for i in range(5):
        j=8*i
        if i==0:
            seams.append([ring[(-k)%76] for k in range(7)])
        elif i==4:
            seams.append(ring[32:39])
        else:
            p1,p2=np.array(net.p[ring[j]]),np.array(net.p[ring[70-j]])
            ids=[ring[j]]
            for k in range(1,6):
                w=k/6.
                pos=p1*(1-w)+p2*w
                pos[0]+=3.75*sin(pi*w)**1.5
                ids.append(net.v(pos,flesh(.37)))
            seams.append(ids+[ring[70-j]])
    webs=[]
    for i in range(FINGERS):
        j=i*8
        webs.append(ring[j:j+8]+seams[i+1][:6]+
                    [ring[70-j-k] for k in range(8,0,-1)]+seams[i][:0:-1])
    return webs,rim

# Each row describes a section perpendicular to the digit axis.
# parameter, x y z, width radius, height radius, yaw, descent and nail roll (deg).
# Zero is the distal interphalangeal joint. First rows meet the shared webs.
SHAFTS=(
 ((-40,-2,-26.1,38,10.35,12.3,-2,2,-8),
  (-32,6,-26.8,39.2,9.8,10.2,-3,-4,-10),
  (-23,15.4,-26.9,38.8,10.3,10.7,2,21,-11),
  (-16,21.6,-26.6,34.9,9.16,9.37,3,36,-12),
  (-8,27.6,-26.,29.3,8.83,8.66,5,47,-11),
  (0,33.7,-25.6,24.,8.9,8.64,6,39,-11)),
 ((-52,1.5,-4.,42.,10.3,12.3,-2,-1,0),
  (-39,14.3,-4.4,44.5,9.87,10.42,-2,-7,0),
  (-25,27.6,-4.8,43.4,10.57,11.35,1,19,1),
  (-17,34.,-4.6,38.7,9.6,9.86,1,36,2),
  (-8,40.5,-4.4,32.2,9.,9.05,1,45,3),
  (0,46.9,-4.6,25.8,9.16,8.98,0,41,3)),
 ((-46,-2.9,17.1,38.6,9.68,11.25,2,-1,3),
  (-34,8.7,17.1,39.2,9.19,10.,-2,-4,4),
  (-24,18.6,16.8,39.,9.6,10.21,-3,16,6),
  (-16,25.5,16.5,34.6,8.9,8.9,-4,35,7),
  (-8,31.7,16.,29.3,8.41,8.36,-4,41,8),
  (0,37.4,15.6,23.7,8.5,8.38,-3,37,9)),
 ((-37,-11.,35.85,33.8,8.68,10.1,-2,-2,8),
  (-28,-3.4,35.5,33.9,8.,8.7,-3,6,10),
  (-19,5.8,35.1,32.5,8.51,8.95,-4,25,12),
  (-12,11.1,34.6,28.4,7.74,7.86,-4,38,14),
  (-5,16.4,34.1,23.8,7.1,7.14,-4,38,14),
  (0,20.6,33.6,20.9,7.3,7.2,-3,33,15)),
 ((-37,-60,-44.,33.,16.8,16.2,-48,19,33),
  (-30,-53.2,-50.7,31.5,14.8,14.1,-30,18,43),
  (-23,-46,-53.8,29.4,13.6,13.1,-18,13,49),
  (-15,-38,-55.,27.6,12.1,11.8,2,15,51),
  (-6,-29,-54.,25.,11.5,11.5,10,15,54),
  (0,-23.,-52.7,23.9,12.46,12.15,14,13,55))
)
# length to tip, nail width (half), length, distal yaw / pitch / roll
TERMINAL=((22.8,5.64,12.55,4,32,-13),(24.8,6.03,13.6,-1,35,3),
          (22.7,5.38,12.45,-2,31,10),(20.4,4.42,10.48,-1,26,15),(30.1,7.44,15.4,24,21,56))
PROFILE=((0,1,1),(.14,.946,.933),(.29,.913,.892),(.52,.93,.871),(.68,.911,.803),
         (.78,.865,.741),(.85,.786,.649),(.92,.642,.49),(.968,.445,.305),(1,.038,.023))

def axes(az,pitch,roll):
    a,b,c=map(math.radians,(az,pitch,roll))
    u=np.array((cos(a)*cos(b),sin(a)*cos(b),-sin(b)))
    l=np.array((-sin(a),cos(a),0.))
    r=np.array((cos(a)*sin(b),sin(a)*sin(b),cos(b)))
    return u,l*cos(c)+r*sin(c),r*cos(c)-l*sin(c)

def nail_bounds(i,t):
    L,w,d,*_=TERMINAL[i]
    back=L*.818-d
    fore=L*(.821,.826,.813,.804,.827)[i]
    # Nail clippers leave a series of slightly differing arcs.
    # Thumbnail short on the radial side. One small snag on the middle.
    corner=(max(-t,0.)**1.67*2.94 if i==4 else 0.)
    chip=(.79*g((t-.31)/.085) if i==4 else .72*g((t+.381)/.127) if i==1 else 0.)
    return (back+(1.84+.22*sin(i*2.4))*t*t+.77*t**8+.28*t+.145*cos(8*t+i*3.8),
            fore-(1.51+.29*cos(i))*t*t-1.23*t**8+.23*t+.183*sin(12*t+i*4)
            +.047*sin(35*t+i*5)-corner-chip)


@lru_cache(None)
def digit_row(i,d):
    L,w,n,yaw,pitch,roll=TERMINAL[i]
    path=SHAFTS[i]
    if d<=0:
        x,y,z,r,h,a,b,c=cubic(path,d)
        u,B,N=axes(a,b,c)
        pos=np.array((x,y,z))
    else:
        _,x,y,z,r,h,a,b,c=path[-1]
        blend=min(1.,d/6.)
        u,B,N=axes(a+(yaw-a)*blend,b+(pitch-b)*blend,c+(roll-c)*blend)
        pos=np.array((x,y,z))+d*axes(yaw,pitch,roll)[0]
        rr,hh=cubic(PROFILE,d/L)
        r,h=r*rr,h*hh
    return pos,u,B,N,r,h

def digit(i,d,theta):
    pos,u,B,N,r,h=digit_row(i,d)
    L,w,*_=TERMINAL[i]
    si,co=sin(theta),cos(theta)
    q=si*r
    # Reduced curvature over the nail bed, asymmetric soft bulb below it.
    side=q/w
    dint=0.
    nailshadow=0.
    color=.29+.56*g((d/L-.75)/.43)
    pale=.0
    if d>0 and co>0:
        back,tip=nail_bounds(i,min(1.,max(-1.,side)))
        gate=g(max(0.,abs(side)-.85)/.465)*g(max(0.,d-tip-.35,back-d-.13)/2.37)
        co=co*(1-gate)+(1-.309*si**2)*gate
        # Cut a shallow bed, with a soft roll of epidermis around the edge.
        dint-=.33*gate
        dint+=g((d-back+.85)/1.01)*.41*g(max(0.,abs(side)-1.)/.23)
        dint+=.36*g((abs(side)-1.09)/.201)*g(max(0.,back-d,d-tip+.59)/1.6)
        color+=.48*gate
        # The small band below the free edge is slightly darker than
        # the exposed skin of the bulb, particularly at the flanks.
        nailshadow=.42*g((d-tip-.32)/.704)*g(max(0.,abs(side)-.82)/.26)
        nailshadow+=.37*g((abs(side)-.963)/.213)*g(max(0.,back-d,d-tip+.6)/1.64)
        nailshadow+=.33*g((d-back+.17)/.73)*gate
    if d>0 and co<0:
        co*=1+.156*g((d/L-.65)/.29)
        pale+=.53
    # Swell into the hinges, break up the extensor highlights at the joints.
    for hinge in (0,SHAFTS[i][2][0]):
        D=d-hinge+1.31*si*si+.54*si+.28*sin(7*theta+i*3)+.22*cos(11*theta+hinge)
        color+=.41*g(D/6.)
        if co>0:
            # Several short, broken furrows, with a little swollen skin between.
            dint+=.694*co**2*g(D/6.)+.41*g(q/2.92)*g(D/14.)
            for j,(off,dep) in enumerate(HINGE_LINES):
                w=.43+.34*sin(2.7*i+j*4.54+theta*3.2+hinge)
                r=D-off-.47*si*off+.34*sin(8*theta+2*j)
                dent=(.81+w)*dep*g(r/.493)*co**.87
                if i==4 and hinge<0:
                    dent*=.276+.351*g((theta-.48)/.41)
                dint+=(.10 if i==4 and hinge<0 else .157)*g((r+.7)/.625)*co**2-dent
                color+=.77*dent
                nailshadow+=.216*dent
        else:
            dint-=.94*g((D-.55)/1.4)*-co
    radial=B*si+N*cos(theta)
    p=pos+B*q+N*(co*h)+radial*dint
    if d<=4:
        p+=radial*(.23*cos(theta*3.1+.64*i)*g(d/15)+.18*sin(theta*5+.084*d+i)*g((d+27.)/12.))
    if i==4:
        # A narrow extensor ridge joins the saddle to the hinge.
        line=si-.21+.145*sin((d+13)*.27)
        tendon=(.689*g(line/.229)-.465*g((line-.34)/.28))*max(0.,co)
        p+=radial*tendon*g((d+13.)/11.7)
        p-=radial*.51*g((si+.52)/.37)*g((d+8.6)/6.)*max(0.,co)
    if i==4 and d>0:
        pale+=.41*g((p[2]-10)/4)
    return p,flesh(color,1+min(dint,0)*.18-nailshadow,pale),N

def append_digit(net,i,base_ring):
    path=SHAFTS[i]
    L=TERMINAL[i][0]
    b=path[2][0]
    param=sorted([path[0][0],path[1][0],b+6,(b+6)*.5,-5]+
          [x+y for x in (0,b) for y in (-3.7,-2.2,-1.5,-.87,-.1,.66,1.22,2.,2.63,3.35,4.2)]+
          [L*t for t in (.211,.25,.277,.299,.323,.346,.37,.418,.48,.55,.62,.71,.765,.807,.837,.87,.91,.948,.974,.991)])
    if i==4:
        param=sorted(param+[-35.,-28.2,-14.3,-6.62])
        angles=[TAU*j/len(base_ring) for j in range(len(base_ring))]
    else:
        angles=[TAU*(j-4)/len(base_ring) for j in range(len(base_ring))]
    prev=base_ring
    for h,d in enumerate(param):
        ring=[]
        for j,theta in enumerate(angles):
            p,c,n=digit(i,d,theta)
            if i==4 and h<2:
                # Knit the thumb saddle to the palm, keep flesh in the web.
                w=(.34,.14)[h]
                p=p*(1.-w)+w*np.array(net.p[base_ring[j]])
            weight=max(g(d/6.63),g((d-b)/7.9)*(.617 if i==4 else .957))
            mark=(d+.46*cos(theta*4)+.15*sin(theta*12.),p[1]*.244,p[2]*.225,weight*min(1.,h/2.))
            ring.append(net.v(p,c,i,mark))
        if i==4 and h==0:
            # The first web has to turn twice here. Carry extra loops from
            # the hand towards the thumb as the plane of the nail rotates.
            for t in (.22,.45,.69,.845):
                web=[]
                for a,end in zip(base_ring,ring):
                    v=np.array(net.p[a])*(1-t)+t*np.array(net.p[end])
                    X,Y,Z=v
                    v[2]+=sin(pi*t)*(2.48*g((Z-52.)/8.6)-2.32*g((Z-24.)/8.))
                    v[1]+=sin(pi*t)*.98*g((X+74)/13.)
                    v[0]+=sin(pi*t)*3.25*g((X+38.)/9.)
                    web.append(net.v(v,flesh(.125)))
                net.band(prev,web)
                prev=web
        net.band(prev,ring)
        prev=ring
    net.seal(prev)

def nails():
    net=Net()
    for i in range(FINGERS+1):
        L,w,d,*_=TERMINAL[i]
        prev=None
        for u in (-.059,-.016,.01,.061,.102,.149,.19,.243,.372,.615,.77,.838,.886,.916,.951,.978,1.,1.006):
            row=[]
            for t in np.linspace(-1.,1.,NAIL_ACROSS):
                back,tip=nail_bounds(i,t)
                v=back+u*(tip-back)
                width=w*t*(1.-.06*(2*u-1)**2)
                theta=math.asin(min(.96,max(-.96,width/digit_row(i,v)[4])))
                p,c,n=digit(i,v,theta)
                # Very slight longitudinal fluting. The plate turns into
                # the grooves at the sides and lifts at the free edge.
                ridge=.0046*sin(17*t-.35*u+i)+.0031*sin(38*t+.42*u)
                r=(.238+.172*(1-t*t)-.38*abs(t)**13
                    -.92*g((u+.047)/.065)+.217*g((u-.967)/.088)
                    +ridge-.12*t*sin(u*pi+i*1.61))
                if u>1: r-=.294
                p=p+r*n
                # Under the translucent plate are a convex white moon, a
                # warm pink bed and the thin ochre margin of the distal band.
                arc=(.151,.168,.127,.137,.229)[i]-.205*t*t+.019*t
                moon=g(max(0.,u-arc)/.041)*(.95 if i==4 else .47)
                lip=(.933,.94,.922,.943,.928)[i]-.039*t*t+.018*sin(t*10+i)
                if i==4: lip+=.025*g((t-.31)/.105)+.037*max(0.,-t)
                if i==1: lip+=.064*g((t+.38)/.144)
                free=float(smooth((u-lip+.019)/.035))
                rosy=g((u-.36)/.22)
                halo=g((u-lip+.111)/.088)
                margin=g((u-lip+.029)/.031)
                # Narrow trace of grey polish under one corner, with a few
                # grains settled where the cuticle is torn near the root.
                soil=g((u-.989)/.045)*(.28+.57*g((t-(.51,-.41,.64,.38,.39)[i])/.357))
                soil+=.52*g((u-.139)/.19)*g((t-.881)/.17)
                soil+=.33*g((u-.51)/.46)*g((t+.955)/.121)
                shade=1.-.74*soil-.19*abs(t)**6-.23*g((u-.035)/.051)
                col=(.454+.206*moon+.282*free+.046*halo-.085*margin,
                     .189+.25*moon+.284*free+.036*halo-.04*margin-.023*rosy,
                     .162+.175*moon+.173*free+.024*halo-.045*margin-.012*rosy)
                col=tuple(x*shade for x in col)
                press=g((u-.681)/.211)*g((t+.18)/.85)
                row.append(net.v(p,col,i,(v*.074,t*w+.031*sin(v*.48),.74*i,press)))
            if prev:
                net.band(prev,row,(len(row)-1,))
            prev=row
    o=net.show('Five nails',keratin(),1)
    m=o.modifiers.new('TOUCH_Horn thickness','SOLIDIFY')
    m.thickness=.000417
    m.offset=-1.

def saddle(net):
    # The margin of the first web is oblique: fair it into both flanks
    # from the metacarpal head to the valley at the index.
    v=np.array(net.p)
    i=np.array([p for f in net.f for p in f])
    j=np.array([p for f in net.f for p in f[1:]+f[:1]])
    x,y,z=v.T
    mask=smooth((-y-14.)/19.)*smooth((y+57.)/13.)*smooth((-x-17.)/15.)*smooth((x+98.)/20.)
    mask*=1.-smooth((z-53.)/9.)
    count=np.bincount(i)
    for _ in range(26):
        avg=np.array([np.bincount(i,weights=c[j]) for c in v.T]).T/count[:,None]
        v+=.54*mask[:,None]*(avg-v)
    # The first dorsal interosseous muscle rolls up at the thumb web,
    # the abductor hugs the near rim of the wrist and disappears beneath it.
    x,y,z=v.copy().T
    dorsum=smooth((z-37.)/15.)
    v[:,2]+=dorsum*(2.3*bell((x+51.)/23.)*bell((y+32.+.12*(x+48))/9.)
           -.94*bell((x+60.)/26.)*bell((y+40.+.31*(x+67.))/5.))
    v[:,1]+=2.87*bell((x+73.)/17.)*bell((y+50.)/13.)*bell((z-31.)/20.)
    v[:,0]-=1.41*bell((x+52.)/9.)*bell((y+64.)/7.)
    side=bell((y+60.)/8.6)*bell((z-25.)/13.)
    v[:,1]-=1.69*side*bell((x+59.)/9.5)
    v[:,1]+=1.58*side*bell((x+47.)/8.5)
    web=bell((x+35.)/8.)*bell((y+39.8)/6.1)
    v[:,0]+=3.7*web*bell((z-33.)/12.)
    v[:,2]+=web*1.46
    # Soften the silhouette between the column of the forearm and the
    # flatter palm, preserving the crease on the underside.
    x,y,z=v.copy().T
    wt=bell((x+114.)/21.)*smooth((z-38.)/26.)
    for _ in range(3):
        mids=np.array([np.bincount(i,weights=c[j]) for c in v.T]).T/count[:,None]
        v+=.468*wt[:,None]*(mids-v)
    # Radial edge. The first metacarpal tucks in towards the palm as
    # the thumb opposes the forefinger. The bony landmarks at each end
    # of the first phalanx are slightly proud of its shaft.
    x,y,z=v.copy().T
    rim=bell((y+61.4)/12.7)*bell((z-26.)/13.2)
    v[:,1]+=rim*(2.66*bell((x+59.3)/9.8)-.43*bell((x+48.)/6.8)
                     +1.11*bell((x+35.3)/8.7)-.47*bell((x+23.)/6.8))
    v[:,2]+=rim*(1.51*bell((x+59.)/13.2)+.75*bell((x+35.3)/8.7))
    wrist=bell((x+78.)/10.2)*bell((y+43.)/9.1)*bell((z-33.)/18.)
    v[:,1]-=1.73*wrist
    v[:,2]-=.53*wrist
    # First web, a sloping apron of skin bulging above the loaded rag.
    web=bell((x+42.)/12.5)*bell((y+39.1)/8.3)*bell((z-34.)/10.)
    v[:,0]+=3.94*web
    v[:,1]-=.72*web
    v[:,2]+=1.92*web
    v[:,1]+=.78*bell((x+8.)/7.8)*bell((y+36.)/3.8)*bell((z-35.)/7.8)
    v[:,2]+=1.22*bell((x+47.)/7.)*bell((y+56.)/6.2)*bell((z-42.)/6.2)
    # The dorsal wrist line rises slightly towards the styloid.
    v[:,2]+=.86*bell((x+109.)/7.84)*bell((y-18.)/12.8)*smooth((z-37.)/17.)
    # Soften the web and blend the old wrist crease into the shaft of
    # the forearm. The dorsal compartment is unbroken across the wrist.
    x,y,z=v.copy().T
    neck=bell((x+112.)/18.8)
    v[:,1]+=.72*neck*y/30.
    v[:,2]+=neck*(z-47.)*.058
    wt=bell((x+41.7)/8.)*bell((y+39.2)/7.2)*bell((z-37.)/12.)
    wt+=.86*bell((x+50.)/16.2)*bell((y+64.)/8.2)*bell((z-26.)/11.3)
    for _ in range(4):
        mids=np.array([np.bincount(i,weights=c[j]) for c in v.T]).T/count[:,None]
        v+=.51*wt[:,None]*(mids-v)
    # The inner border of the thumb rolls up into the web as it is
    # loaded. Carry the curve softly around the notch below the index.
    x,y,z=v.copy().T
    lip=bell((x+31.)/9.6)*bell((y+45.)/5.63)*bell((z-34.)/7.17)
    v[:,1]+=1.11*lip
    v[:,2]+=.92*lip
    v[:,0]+=.76*lip
    net.p=list(v)

def veins(skin):
    # Dorsal venous network, slightly raised under stretch. More colour than height.
    v=np.array(skin.p)
    c=np.array(skin.c)
    x,y,z=v.T
    maxrise=np.zeros_like(x)
    # The grip changes blood distribution on the prominent joints. A
    # cooler narrow strip follows the actual vein, warm edges on either side.
    tension=np.zeros_like(x)
    flush=np.zeros_like(x)
    for dx,dy,dz in ((-24,-26.4,58),(-18,-4.4,58.4),(-23,17.1,56.4),(-35,36.,49),
                     (16.,-27.,49.8),(27.,-5.,54.),(18.,17.,49.),
                     (-24.,-60.,34.),(-47.,-59.,42.)):
        r=(((x-dx)/9.2)**2+((y-dy)/7.1)**2+((z-dz)/8.8)**2)**.5
        tension+=.81*bell(r/.86)
        flush+=bell((r-.91)/.49)
    for j,(start,end,lo,hi,amp) in enumerate([
        (-284.,-101.,-31.,-18.,1.05),(-216.,-97.,-9.,-16.,1.1),
        (-188.,-117.,16.,3.,.90),(-151.,-61.,3.,11.,.89),
        (-114.,-31.,-18.,-11.,.96),(-90.,-39.,6.,-3.,.83),
        (-97.,-38.,16.,26.,.70),(-103.,-69.,-19.,1.,.67),
        (-71.,-43.,-16.,-31.,.52)
    ]):
        t=sat((x-start)/(end-start))
        yy=lo+(hi-lo)*t
        yy+=(1.5*np.sin(.17*x+j)+2.4*np.sin(.078*x+1.3*j)+.54*np.sin(.31*x))*np.sin(pi*t)
        weight=smooth(t*5)*smooth((1.-t)*5)*smooth((z-43)/14)
        dist=(y-yy)/(2.13*amp)
        rise=weight*amp*bell(dist)
        maxrise=np.maximum(maxrise,rise)
        c+=(weight*bell(dist*.64))[:,None]*np.array([-.055,-.006,.005])
    skin.load=np.column_stack([sat(tension),sat(flush),sat(maxrise)])
    # Three short flexion lines fan back into the first dorsal web.
    # Carry their distances through each pose as material coordinates
    # so they do not comb through the skin as the web stretches.
    arc=(x+37.)*.73-(y+43.)*.64+.071*(z-40.)
    fork=arc+.273*(x+37.)-.12*(z-40.)+2.42
    weight=bell((x+40.1)/9.74)*bell((y+44.7)/8.97)*bell((z-42.)/8.2)
    skin.web=np.column_stack((arc+.27*np.sin(.51*y),fork,weight))
    v[:,2]+=1.41*maxrise
    skin.p=list(v)
    skin.c=list(c)

def cuticles(material):
    # A thin flexible lip, paler where it is drying. It dies into the side
    # walls, lifting a little around the less neatly cut thumb nail.
    net=Net()
    for i in range(FINGERS+1):
        L,w,len_n,*_=TERMINAL[i]
        prev=None
        loop=[(a,-1.) for a in np.linspace(.83,.048,LIP_LENGTH)]
        loop.extend((.019,t) for t in np.linspace(-.98,.98,LIP_ARC))
        loop.extend((a,1.) for a in np.linspace(.048,.83,LIP_LENGTH))
        for j,(u,t) in enumerate(loop):
            back,tip=nail_bounds(i,t)
            v=back+u*(tip-back)
            # Follow the true lateral curve all the way under the nail.
            # A fixed normal leaves the cuticle hovering on the sides.
            start=t*w*(1.-.06*(2*u-1)**2)
            turn=g(max(0.,u-.022)/.07)
            forward=turn*(1-.73*abs(t)**8)
            across=-t**5*(1-.27*turn)
            span=(forward**2+across**2)**-.5
            rip=.137*sin(j*1.9-4*i)+.098*sin(j*.82+i)
            fade=float(smooth((.84-u)/.425))
            fade*=.57+.43*(1-abs(t)**7*turn)
            row=[]
            for a,b,pale in ((-1.55,-.56,.06),(-.92,-.11,.02),(-.47,.133,.10),
                             (-.11,.328,.22),(.15,.39,.48),(.356,.3,.67),(.36,.078,.38),
                             (.32,-.59,.11)):
                w0=(a+rip)*span*(.66+.34*fade)
                d=v+w0*forward
                radius=digit_row(i,d)[4]
                theta=math.asin(np.clip((start+w0*across)/radius,-.95,.95))
                p,_,N=digit(i,d,theta)
                lip=b+.057+rip*.48+.104*g((j-35.)/2.01)-.072*abs(t)**5
                height=(lip+.23)*fade-.23
                shade=1.-.25*abs(rip)-.312*g((a-.36)/.126)*(.61+abs(t))
                shade-=.223*g((a-.32)/.09)*g((j-42.)/2.44)
                P=p+height*N
                row.append(net.v(P,flesh(.694,shade,pale*fade),i))
            if prev:
                # Winding inward along a U from the lower side to the upper lip.
                for n in range(len(row)-1):
                    net.f.append((prev[n],prev[n+1],row[n+1],row[n]))
            prev=row
    net.show('Cuticles',material,1)

def vellus(skin):
    rng=np.random.default_rng(SEED+12)
    # Sample on the dorsum, with short light hairs over the metacarpals.
    quads=np.array([f for f in skin.f if len(f)==4])
    pp=np.array(skin.p)[quads]
    mids=pp.mean(axis=1)
    x,y,z=mids.T
    norm=np.cross(pp[:,2]-pp[:,0],pp[:,3]-pp[:,1])
    areas=np.linalg.norm(norm,axis=1)
    N=unit(norm)
    kind=np.array(skin.which)[quads[:,0]]
    prob=areas*smooth((N[:,2]+.42)/.85)*smooth((-x-6.)/32.)*smooth((x+270)/38.)
    prob*=.48+.62*smooth((-x-54.)/89.)
    q=rng.choice(len(prob),ARM_HAIRS,p=prob/prob.sum())
    # Sparser around the first phalanges.
    prob=areas*smooth((N[:,2]+.24)/.89)*smooth((15.-x)/11.)*smooth((x+75.)/39.)
    prob*=.38+.32*(kind>=0)+.22*np.sin(.21*y+.07*x)
    prob*=smooth((z-29.)/13.)
    q=np.r_[q,rng.choice(len(prob),HAND_HAIRS,p=prob/prob.sum())]
    N=N[q]
    n=len(q)
    def ran(a=0.,b=1.): return rng.uniform(a,b,(n,1))
    u,v=ran(),ran()
    root=((1-u)*pp[q,0]+u*pp[q,1])*(1.-v)+((1-u)*pp[q,3]+u*pp[q,2])*v
    which=kind[q]
    length=ran(4.35,11.8)*(.63+.37*smooth((-root[:,0:1]-40.)/96.))
    height=ran(.92,2.44)*(.76+.24*smooth((-root[:,0:1]-52.)/66.))
    F=unit(np.cross(np.cross(N,(1.,0.,0.)),N))
    B=np.cross(N,F)
    az=ran(-.99,.45)+.54*np.cos(root[:,0:1]*.041)+.27*np.sin(root[:,1:2]*.12)
    bend=ran(-.653,.48)
    radius=ran(.026,.054)*(.923+.077*smooth((-root[:,0:1]-13.)/80.))
    rings=[]
    for t in (0.,.14,.36,.65,.86,1.):
        a=az+bend*t
        D=np.cos(a)*F+np.sin(a)*B
        r=radius*(1.-.91*t*t)
        p=root+length*D*t+height*N*(.78*sin(pi*t*.8)+.31*t)-.41*N*(1-t)**4
        E=np.cross(N,D)
        rings.append(np.stack([p+r*(E*cos(k*pi/2.)+N*sin(k*pi/2.)) for k in range(4)],1))
    pts=np.stack(rings,1).reshape((-1,3))
    faces=[(i+j,i+(j+1)%4,i+4+(j+1)%4,i+4+j)
           for h in range(n) for i in range(h*24,h*24+20,4) for j in range(4)]
    mats=[]
    for label,c in [('Brown down',(.055,.023,.012)),('Fair down',(.303,.17,.082))]:
        a=Paint(label,c,.438)
        a.set('Specular IOR Level',.63)
        mats.append(a.done())
    o=surface('Fine hairs',pts,faces,mats,np.repeat(rng.choice(2,n,p=[.71,.29]),20))
    bake(o,skin_rig(pts,np.repeat(which,24)))

def left_hand():
    skin=Net()
    webs,thumb=trunk(skin)
    for i,hole in enumerate(webs+[thumb]):
        append_digit(skin,i,hole)
    saddle(skin)
    veins(skin)
    material=skin_mat()
    skin.show('From cuff to fingertips',material,SKIN_SUBD)
    nails()
    cuticles(material)
    vellus(skin)
    return skin

def cotton():
    """Matte jersey. Pile is broken down on the pressure side and stands
    in small clumps where it dries. Rest lengths keep all four layers of
    the fabric finish coherent as the folds pull across the metal."""
    import assets
    a=Paint('Washed cotton',VELLUM,.785)
    v=a.var('rest')
    def photograph(asset,span,label):
        uv=a.node('VectorMath')
        uv.operation='SCALE'
        a.plug(uv.inputs[0],v)
        a.plug(uv.inputs['Scale'],1./span)
        photo=a.node('TexImage',Vector=uv.outputs[0])
        pic=assets.image(assets.path(asset,'disp'),'Non-Color')
        if pic.users: pic=pic.copy()
        pic.name='TOUCH_'+label
        photo.image=pic
        return photo.outputs[0]
    weave=photograph('cotton_jersey',224.,'Cotton loops')
    pile=photograph('terry_cloth',157.,'Pilled lint')
    n=a.noise(v,2.63,1)
    cloud=a.noise(v,.147,3,.67)
    bristle=a.noise(v,.74,2,.63)
    soil,damp,nap=a.node('SeparateXYZ',Vector=a.var('wear')).outputs[:]
    tide=a.add(a.mul(.64,cloud),a.mul(.36,bristle))
    broken=a.op('MAXIMUM',.03,a.add(-.646,a.mul(3.32,tide)))
    soot=a.op('MINIMUM',.86,a.mul(soil,a.mul(.694,broken)))
    wet=a.node('MapRange',Value=a.add(damp,a.mul(.615,tide)),
               **{'From Min':.64,'From Max':.93}).outputs[0]
    # Broken graphite-grey rubs catch in the bottoms of the stitches.
    yarn=a.mix(soot,a.var('patina','Color'),(.104,.088,.077,1.))
    yarn=a.mix(wet,yarn,(.674,.661,.628,1.),'MULTIPLY')
    # Darker yarn valleys, isolated lighter raised loops, a second,
    # smaller scale of soft tangled lint. Modulate by wear and water.
    mix=a.add(.26,a.mul(.45,nap))
    relief=a.mix(mix,weave,pile)
    dye=a.mix(.821,yarn,a.add(.02,a.mul(2.29,relief)),'MULTIPLY')
    dye=a.mix(.53,dye,a.add(.306,a.mul(1.38,n)),'MULTIPLY')
    dye=a.mix(.396,dye,a.add(.44,a.mul(1.10,bristle)),'MULTIPLY')
    a.set('Base Color',dye)
    a.set('Sheen Weight',a.mul(a.add(.155,a.mul(.36,nap)),a.add(1.,a.mul(-.76,wet))))
    a.set('Sheen Roughness',.64)
    a.set('Roughness',a.add(a.add(.589,a.mul(.398,bristle)),a.mul(-.225,wet)))
    a.bump(a.add(a.mul(1.511,relief),a.mul(n,.51)),.00043,.72)
    return a.done()

def cloth_wear(o,x,y,u,k,h):
    # The same rag was used folded the other way. Seven grey wipe marks
    # lie on a diagonal bias, including three on the returning selvedge.
    # Preserve the chalky ivory of the sheltered part between the hands.
    tint=np.tile(np.array(VELLUM),(len(u),1))
    rubs=((*RUBS[0],16.,5.5,.22,.56),(*RUBS[1],14.,6.,.58,.49),
          (*RUBS[2],14.,4.4,-.32,.61),(58.,-7.,16.,7.,.62,.55),
          (44.,-25.,17.,7.,-.64,.75),(48.,22.,13.,5.,.33,.46),
          (-9.,-38.,17.,6.,.22,.47))
    dust=np.zeros_like(u)
    for j,(cx,cy,s,t,a,amp) in enumerate(rubs):
        dx=x-cx
        dy=y-cy
        X=dx*cos(a)+dy*sin(a)
        Y=dy*cos(a)-dx*sin(a)
        Y+=1.6*np.sin(.21*X+j)+.9*np.sin(.53*X+.7*j)
        streak=(.34*bell((Y-1.)/1.3)+.23*bell((Y+2.3)/1.12)+.64*bell(Y/t))
        dust+=amp*bell(X/s)*streak
    # Dried amber mark at the seam. A pale band remains on the other
    # side of the tide line and old rust has worked up a few yarns.
    xx=x-31.+np.sin(.85*y)
    yy=y+61.+1.69*np.sin(.37*x)+.58*np.sin(1.31*x)-.23*xx
    r=np.hypot(xx/11.,yy/5.3)
    stain=.58*bell((r-.83)/.273)+.62*bell(r)
    tint-=stain[:,None]*np.array([.075,.248,.303])
    for u0,r,darken in BANDS:
        tint-=darken*bell((u-u0)/r)[:,None]*np.array([1.,.93,.73])
    near=k-TOP_FOLD
    hem=bell((near-.97)/.012)+bell((u-.967)/.014)
    tint-=hem[:,None]*np.array([.138,.132,.112])
    # Steam from an old iron left a narrow flattened stripe across the folds.
    old=bell((x+.32*y-5.)/1.5)
    tint-=old[:,None]*np.array([.061,.058,.05])
    # The damp patch has wicked across the turn. Shade the underside
    # where the rag actually bears against the pane.
    damp=bell((x-8+.19*(y+48.))/17.)*bell((y+47.-.19*x)/12.9)
    damp+=.29*bell((x-3.)/23.)*bell((y+56.)/13.6)
    nap=sat(.16+.51*smooth((near-.88)/.12)+.62*smooth((u-.891)/.109)+.2*hem)
    roll=bell((k-13.9)/2.93)
    nap=sat(nap+.693*roll)
    dust+=.09*hem+.27*smooth((8.4-h)/6.)
    dust+=roll*(.183+.095*np.cos(x*.46)+.173*bell((x-32.)/23.))
    attr(o.data,'wear',np.column_stack((dust,damp,nap)))
    attr(o.data,'patina',np.maximum(tint,.06),True)

def floor_at(p,x,y):
    """Vector form of base.polish_h in the moving millimetre frame."""
    c,s=cos(p['yaw']),sin(p['yaw'])
    X=p['pad'].x-base.CLOVER_X+.001*(c*x-s*y)
    Y=p['pad'].y+.001*(s*x+c*y)
    R=base.RADIUS
    Z=np.sqrt(R*R-Y*Y)
    high=Z
    for i,(u,v) in enumerate(base.PANES):
        d=np.sqrt((X-u)**2+(Y-v)**2)-(.016 if i==4 else .05)
        alpha=sat(1.-d/(.005 if i==4 else .011))
        high=np.maximum(high,Z+alpha*((R*(R+.0036)-v*Y)/sqrt(R*R-v*v)-Z))
    return 1000.*(base.AXIS_H+high-p['pad'].z+p['lift'])

# Y, height in mm through the folded strip. Two selvedges turn under. Camera
# looks across the near (-y) one. Less mesh in the buried parts of each turn.
PLIES=((-52,1.3),(-51,.64),(-37,.46),(24,.46),(42,.48),(45,.88),(46.5,1.9),(46.3,2.6),
       (45,3.6),(39,3.9),(-23,3.45),(-55,3.1),(-63,3.25),(-65,3.95),
       (-65.8,5.33),(-65.3,6.57),(-63,7.22),(-56,7.5),(-23,8.1),(32,8.25),
       (47,8.32),(52,8.96),(54,10),(54,11.2),(52.4,12.5),(48.7,12.99))
TOP_FOLD=25
def pattern():
    coords=[]
    for j,(a,b) in enumerate(zip(PLIES,PLIES[1:])):
        steps=max(1,round(abs(b[0]-a[0])/6.7))
        for k in range(steps):
            t=k/steps
            coords.append((a[0]*(1-t)+b[0]*t,a[1]*(1-t)+b[1]*t,j+t))
    coords+= [(45.-v*115,13.,TOP_FOLD+v) for v in np.linspace(0.,1.,WARP)]
    T=np.array(coords)
    u,ind=np.meshgrid(np.linspace(0.,1.,WEFT),np.arange(len(T)))
    u,ind=u.ravel(),ind.ravel()
    v,h,k=T[ind].T
    top=smooth((k-19.)/5.)
    base=smooth((10.7-k)/2.8)
    q=-69+151*u
    # Irregular bias, bunching, a corner that folds back on itself.
    y=v+2.8*np.sin(.057*q+.65+.024*v)+2.9*np.cos(.103*q-.021*v)+.051*q
    y+=top*(5.3*np.sin(.061*q+3.7)+2.*bell((q-25)/21.))*smooth((-v-15)/51)
    y+=base*4*np.cos(.101*q)
    x=q+.136*v+4.11*np.sin(v*.076+.032*q)+1.18*np.cos(.143*v-.018*q)
    x+=top*(-6.6+.038*q)+base*1.3
    x-=base*11.*smooth((u-.69)/.38)
    x-=(1.-top)*(1.-base)*13.*bell((v+29.)/24.)*smooth((u-.76)/.26)
    x+=3.9*bell((v+34.)/17)*smooth((u-.78)/.2)
    # Short corner near the heel, long thin tongue on the downwind side.
    x+=13.*smooth((.20-u)/.20)*smooth((-v-36.)/25.)
    flap=smooth((u-.69)/.31)*smooth((v+13)/64)*top
    tip=smooth((v-29.)/22.)*smooth((u-.83)/.17)*top
    x+=2.8*flap-8.2*tip
    y+=6.9*flap-5.6*tip
    y+=1.41*top*bell((u-.88)/.04)*smooth((v-20.)/20.)
    x-=6.*smooth((u-.78)/.24)*smooth((-v-16)/41.)
    y+=12.*smooth((u-.66)/.34)*smooth((-v-14)/56.)
    y-=7.36*top*bell((x+32)/23.)*smooth((-v-31.)/40.)
    # Extrude the tucked seam where the crushed folds meet the outer edge.
    y+=3.9*smooth((.12-u)/.12)*smooth((-v-53)/17.)
    x+=2.5*top*smooth((.076-u)/.076)*smooth((-v-56)/15.)
    # Bias stretched by tucking the thumb-side hem under itself. Vary
    # the line of the turned edge more gently than a free cut edge.
    fall=smooth((u-.86)/.14)
    corner=smooth((k-25.8)/.2)
    x+=fall*(1.25*np.cos(.28*v+.69)+.61*np.sin(.517*v+.3)+.29*np.sin(1.55*v))
    y+=corner*(.86*np.sin(.39*q+.21)+.36*np.cos(.869*q+.43)+.24*np.cos(1.77*q))
    # Roll the buried selvedge under on a drifting bias. This is the edge
    # that shows in reflection on the near pane.
    under=bell((k-14.)/3.55)
    y+=under*(1.24*np.sin(.218*x+.63)+.37*np.cos(.51*x)+2.63*fall)
    x-=under*fall*(3.3+.635*np.sin(.51*x))
    x+=corner*fall*(.52*np.sin(.69*v)+1.17)
    y+=corner*fall*(2.23+.91*np.sin(.59*q))
    collapsed=fall*smooth((-v-23.)/43.)*smooth((k-11.)/4.)
    x-=collapsed*(2.02+2.83*smooth((-v-51.)/19.))
    y+=collapsed*(.59+.91*smooth((k-22.)/3.))
    # The exposed ends of the three folds were never squared up. The
    # bottom one is tucked in. An inch of the middle one has rolled out
    # and been rubbed against the glass, leaving a soft ridge and gap.
    exposed=smooth((u-.874)/.126)
    x-=exposed*base*(6.84*bell((v+36.)/23.)+.71*np.cos(v*.46))
    x+=exposed*bell((k-10.57)/.88)*(2.9*np.sin(.252*v+.87)+.73*np.cos(.46*v))
    x-=exposed*bell((k-17.57)/.73)*(3.25*bell((v+31.)/8.)-.85*np.cos(.41*v))
    y+=exposed*bell((k-10.24)/.84)*1.24*np.cos(.32*v)
    return len(T),u,x,y,h,k,flap,top,T

def pleat(d,width):
    """Round crest rolling a sharper, offset trough in front of it."""
    return bell(d/width)-.43*bell((d+width*1.07)/(width*.52))

def tension(x,y):
    """Fans tugged into the short ends of the cloth. Each damp pad traps
    part of the fabric as the load comes on. Slack accumulates in the
    hollows between the fans. The pressed sides of the folds face in."""
    ripples=np.zeros_like(x)
    for cx,cy,angles in ((-4.,-46.,(-2.13,-1.24,-.38,.14)),
                         (45.,-24.,(-2.19,-1.47,-.71,.084,.67)),
                         (59.,-5.,(-.81,.18,.787,1.55)),
                         (48.,15.,(.18,.93,1.82))):
        X=x-cx
        Y=y-cy
        d=np.hypot(.89*X,Y)
        # The cloth rises faster around the more pointed fingertips.
        p=2.27 if cx<0 else 2.97
        ripples+=p*bell((d-9.24)/4.49)-1.86*bell(d/5.78)
        for j,theta in enumerate(angles):
            amount=1.98+.72*cos(1.7*j+.25*cx)
            fwd=X*cos(theta)+Y*sin(theta)
            across=Y*cos(theta)-X*sin(theta)
            across+=.73*np.sin(.32*fwd+.17*cx)+.003*fwd*fwd*sin(31*theta)
            w=1.45+.036*np.abs(fwd)
            wave=pleat(across,w)*bell((fwd-14.)/(9.21+2.*cos(57*theta)))
            ripples+=amount*wave*smooth((fwd-1.)/8.)
    return ripples

def creasing(x,y):
    # Wrinkles run from points of restraint, widening away into the free edge.
    seam=y+38.3-.088*(x+14)+2.2*np.cos((x-3)*.112)
    pinch=(23.*bell((x+7)/26)+9.*bell((x-14)/14))*bell(seam/7.5)
    # Pressed into the web between first finger and thumb, a second,
    # narrower tuck runs along the high side of the grasp ridge.
    pinch+=13.86*bell((x+9.)/15.8)*bell((y+28.6+2.3*np.sin(.17*x))/5.61)
    pinch+=11.6*bell((x+29.)/14.)*bell((y+37.5-.26*(x+30))/5.29)
    gather=7.32*bell((x+30)/32)*bell((y+59)/9.1)
    gather+=3.78*pleat(y+69.-.19*(x+29),3.17)*bell((x+29)/16.)
    gather+=10.3*bell((x+49)/25)*bell((y+38)/22.)
    support=13.54+gather
    support-=5.6*bell((x-9)/20.)*bell((y+54.8+.31*(x-3))/14.5)
    # Dog's ear at the short end, and folds radiating from the heel.
    support+=4.9*pleat(x+38.+(y+56)*.47+.009*(y+62)**2,4.57)*bell((y+55)/29)
    support-=3.*bell((x+48)/13.)*bell((y+67.)/7.)
    # Broad compressed folds on the bias, finer tension lines close to the tip.
    dx=x+5
    dy=y+45
    creases=5.07*pleat(dy+.68*dx-.0087*dx*dx,3.24+.064*np.abs(dx))*bell((dx-20)/23)
    creases+=4.75*pleat(dy+.12*dx+1.25*np.cos(dx*.25),3.62)*bell((dx-16)/15.)
    creases+=3.62*pleat(dx-.47*dy+4.7+1.54*np.sin(.31*dy),4.22)*bell((dy+12)/15.)
    creases+=3.52*pleat(dx+.64*dy-5.+.013*dy**2,3.1)*bell((dy+18)/22)
    creases-=4.2*bell((x-35)/20)*bell((y+42.7)/12.)
    creases+=2.66*pleat(dy-.26*dx-.017*dx**2+2.,1.81+.031*np.abs(dx))*bell((dx-19.)/14.)
    creases+=4.63*pleat(y+65+.19*x-.0026*x*x,2.94)*bell((x-5)/26.)
    # Folds in the loose corner, near two fingertips.
    creases+=4.18*pleat(.46*(y+33.)+x-48.+2.6*np.sin(.128*y),6.)*bell((y+40)/23.)
    creases+=3.95*pleat(x-64.+.24*y+5.*np.cos(y*.092),4.48)*bell((y+18)/34.)
    creases-=3.1*bell((x-67)/9.)*bell((y-18)/15.)
    creases+=5.8*pleat(y-9.-.47*(x-59)+1.4*np.sin(.12*x),6.3)*bell((x-68)/22.)
    creases+=4.4*pleat(y-29.-.55*(x-54),3.5+.054*np.abs(x-29))*bell((x-51)/46.)
    # Roll of spare cloth squeezed up in front of the thumbnail.
    pinch+=4.1*pleat(x-5.-.2*(y+56.),4.9)*bell((y+48.)/14.3)
    pinch+=3.16*pleat(y+58.+.21*(x+11.),4.05)*bell((x+11.)/15.7)
    creases-=1.92*bell((x+.32*y-5.)/2.33)
    # Low amplitude across flat areas, pucker where the thread was pulled tight.
    crinkle=(.40*np.sin(.438*x+.23*y+1.6*np.sin(.19*y))
        +.365*np.sin(.147*x-.41*y+.55*np.sin(.33*x))
        +.219*np.cos(.57*x-.4*y+.8*np.sin(.34*y)))
    # Short secondary creases break up in the lee of the gathered fold.
    crinkle+=.37*np.sin(1.093*x+.621*y+1.28*np.sin(.413*y))
    crinkle+=.248*np.sin(1.436*y-.281*x+.75*np.cos(.267*x))
    crinkle*=.64+smooth((np.abs(y)-32.)/32.)
    return support,pinch,creases,crinkle,seam

def contact_field(hand):
    """Sample the actual underside of this hand each pose, in millimetres.
    A slope-limited envelope leaves room for cloth to turn at the edge of a pad.
    A small bleed covers the loss of height with two steps of skin smoothing.
    """
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    n,m=CONTACT_GRID
    rays=[Vector((i-90,j-80,-17)) for j in range(m) for i in range(n)]
    up=Vector((0.,0.,1.))
    rig=skin_rig(np.array(hand.p),np.asarray(hand.which))
    slope=1.29+.56*bell((np.arange(n)[1:-1]-78.)/19.)*bell((np.arange(m)[1:-1,None]-46.)/14.)
    def sample(f,x,y):
        tree=BVHTree.FromPolygons(rig(f),hand.f)
        ht=np.fromiter(((tree.ray_cast(pt,up)[3] or 88.) for pt in rays),float).reshape((m,n))-17.
        ht[:3]=ht[-3:]=72.
        ht[:,:3]=ht[:,-3:]=72.
        # An eight-way distance transform approximates the curvature of a
        # rolled fold when it meets a finger obliquely. Four-way sampling
        # leaves four pointed facets in the bright side of the trough.
        for _ in range(12):
            axis=np.minimum(np.minimum(ht[1:-1,:-2],ht[1:-1,2:]),np.minimum(ht[:-2,1:-1],ht[2:,1:-1]))
            diag=np.minimum(np.minimum(ht[:-2,:-2],ht[2:,2:]),np.minimum(ht[:-2,2:],ht[2:,:-2]))
            ht[1:-1,1:-1]=np.minimum(ht[1:-1,1:-1],np.minimum(axis+slope,diag+1.414214*slope))
        for _ in range(4):
            ht[1:-1,1:-1]=.32*ht[1:-1,1:-1]+.17*(ht[1:-1,:-2]+ht[1:-1,2:]+ht[:-2,1:-1]+ht[2:,1:-1])
        x=np.clip(x+90,0.,n-1.01)
        y=np.clip(y+80,0.,m-1.01)
        i=x.astype(int)
        j=y.astype(int)
        u=x-i
        v=y-j
        return (1.-v)*((1.-u)*ht[j,i]+u*ht[j,i+1])+v*((1.-u)*ht[j+1,i]+u*ht[j+1,i+1])
    return sample

def folds(pat,hand):
    rows,u,x,y,h,k,flap,top,T=pat
    basis,bunch,pleats,micro,seam=creasing(x,y)
    depth=sat((h-.46)/12.54)
    puckers=tension(x,y)*top
    roll_under=bell((k-14.)/3.68)
    roping=smooth((k-11.)/2.)*smooth((17.-k)/2.)*(.69+.19*np.cos(x*.161))
    lip=smooth((k-25.89)/.11)*smooth((u-.854)/.146)
    index_grip=bell((x-43.)/21.)*bell((y+24.)/14.7)*depth
    thumb_grip=bell((x+8.)/19.)*bell((y+48.)/14.1)*depth
    # A darn gathers each side of the split a little differently.
    st=u*(WEFT-1)-53.85
    line=(rows-1-np.repeat(np.arange(rows),WEFT))-6.14+.392*st
    zone=bell(st/4.6)*top
    join=zone*(1.03*bell((line+1.4)/1.19)+.74*bell((line-1.46)/1.45)
               -.93*bell(line/.89)+.45*np.cos(2.42*st+.41*line)*bell(line/3.22))
    tuck=bell((x+5.)/37.)*bell(seam/13.7)
    hold=bell((x+10)/34)*bell((y+47)/22)
    windward=smooth((np.abs(y)-42.)/24.)
    slack=sat(.84*smooth((u-.68)/.32)+.57*windward+.47*smooth((.26-u)/.26))
    shadow=contact_field(hand)
    edge=smooth((k-TOP_FOLD-.93)/.059)
    turn=bell((k-TOP_FOLD-.978)/.017)
    end=smooth((u-.96)/.037)
    groove=bell((u-.968)/.012)
    # Rock the unsewn section into an irregular pocket at the near edge.
    spill=bell((x+31)/25)*smooth((-y-49.)/15.)*(1-top)
    lip_fall=smooth((u-.942)/.058)
    gather_lip=lip_fall*bell((k-17.43)/.79)*(1.14+2.43*bell((y+35.)/5.3)+.68*np.sin(.45*y))
    tease_lip=lip_fall*bell((k-10.49)/.81)*(.88+1.13*np.cos(.34*y))
    def at(f):
        p=pose(f)
        d=p['off']
        pinch=p['pinch']
        lift=p['lift']*1000.
        wind=(.52*np.sin(.72*f-.082*x-.064*y)+.36*np.cos(.525*f+.070*y)
             +.31*np.sin(1.09*f-.14*x+.17*y))
        gust=.72+1.38*g((f-72)/5)+.51*g((f-31)/7)+.87*g((f-108)/5)
        c,s=cos(p['yaw']),sin(p['yaw'])
        tx=base.WIND[0]*c+base.WIND[1]*s
        ty=base.WIND[1]*c-base.WIND[0]*s
        # Friction pulls the underside behind the hand before it peels off.
        vel=pose(f+1)['pad']-pose(f-1)['pad']
        drag=(1-depth)*.138*(1-pinch*.7)+slack*.094
        X=x-drag*1000.*(vel.x*c+vel.y*s)
        Y=y-drag*1000.*(vel.y*c-vel.x*s)
        curl=pinch*float(smooth((p['lift']-.003)/.034))
        X+=flap*tx*(4.+4.1*wind*gust)+slack*pinch*3.-pinch*5.1*smooth((x-23)/29)
        X-=(4.88+5.25*bell((y+26)/18.))*curl*smooth((x-5)/39)
        Y-=4.88*curl*bell((y+17.)/21.)*smooth((x-6)/35)
        Y+=flap*ty*(4.+4.*wind*gust)+hold*(d*1.7+pinch*4.)
        # The return trapped against the pane is in the lee of the hand.
        # Let it ride low during the turn. The free corner stays exposed.
        flutter=wind*(1.-.69*roll_under*(1.-pinch))
        Y+=windward*.79*flutter+spill*.77*flutter
        X+=depth*d*1.49*np.sin(.127*y+.05*x)-1.5*d*hold
        # Pull over the scoop of the thumb on the short return.
        Y+=depth*tuck*(.7+pinch*.61)*np.sin(.32*seam)
        Y+=depth*hold*(.73*d+pinch*1.4)
        # Main crease starts to draw up before the hem.
        Y+=top*tuck*pinch*1.8
        X+=top*hold*(.6+.84*d)*np.cos(.26*y+.37*x)
        # In a trough the free hem collapses on the sheet underneath it.
        air=2.6+7.9*wind*gust+2.7*np.sin(.53*f-.29*x-.14*y)
        free=flap*(air+np.sqrt(air*air+12.))*.5+slack**2*(1.25+1.14*flutter*gust)
        # Rolled corner, the top of the return bends back slightly.
        dogear=smooth((u-.793)/.207)*smooth((y-44.)/19.)
        X-=dogear*(5.1+2.*np.cos(.53*f))
        Y-=dogear*3.74
        free+=dogear*(2.81+2.65*np.sin(.53*f+.12*x))
        free+=spill*(1.29+.88*np.sin(.15*x+.19*f))
        high=basis+pleats*(.43+.63*top)*(1.-.21*d)+bunch*top
        # Compression piles a narrow rim up against all four pads and
        # drives the loose return into a curl beneath the hem.
        load=1.-d
        check=.78*g((f-28.8)/4.5)+g((f-98.)/4.9)
        high+=micro*(1.-.42*edge-.13*turn)+.79*hold*load
        high+=puckers*(.564+.67*load+.155*check-.18*curl)+join
        high+=top*bell((x+6.)/18.)*bell((y+60.)/8.)*(.92+1.19*check)
        high+=roll_under*(.71+1.56*np.sin(.213*x+.6)+.71*np.sin(.494*x-.74))
        Y+=roll_under*(.88+.6*load)*np.sin(.149*x+.41)*smooth((h-3.)/4.)
        high+=hold*depth*(d*.7+pinch*1.1)
        high+=pinch*tuck*5.2
        high+=d*(9.3+hold*3.1)-pinch*4.5
        high+=top*hold*np.sin(.34*x-.195*y)*1.42*d
        high+=1.15*edge+1.64*end-.75*turn-.58*groove+.45*(edge+end)*np.sin(.77*x+.89*y)
        high+=.39*end*np.sin(1.31*y)
        # Stop the buried sheet pressing through the return on an updraft.
        high+=top*smooth((x-50.)/15.)*bell((y-37.)/9.)*1.9
        # Let the far hem lag by three to five frames, held in a small gust.
        heel=pinch*slack**1.38
        free-=heel*(16.5+4.*np.cos(.051*x))
        free-=pinch*(1.-depth)*6.6
        free-=pinch*3.2*bell((y+52)/11.)*bell((x-9)/36.)
        rx,ry=sticking(f)
        grip=(.96-.26*smooth((Y+23.)/58.))*(1.-.43*slack)
        # Friction goes into the bias, so a little of the finger
        # excursion reaches the rag. There is a delay at the selvedge.
        take,slip=gathering(f-.68)
        X-=thumb_grip*(1.12*take-.38*slip)
        Y+=thumb_grip*1.94*take
        high+=thumb_grip*take*(.68+1.11*bell((y+56.)/3.4))
        take,slip=gathering(f-1.88)
        X+=index_grip*(1.11*slip-.76*take)
        Y-=index_grip*1.32*take
        high+=index_grip*(.85*slip+.99*take)*np.sin(.52*y+.164*x)
        X+=rx*grip
        Y+=ry*grip
        ground=floor_at(p,X,Y)
        floor=ground-lift+.26
        follow=1-smooth((lift-1.)/32.)
        foot=ground*follow+.3
        high+=2.*(g((f-29.)/4.3)+g((f-99.)/5.))*top*hold*bell((y+63)/7.)
        H=high+ground*follow*.36
        # Visible lips rise around the pressure footprint.
        cap=shadow(f,X,Y)+.56
        H=H-.5*(H+free-cap+np.sqrt((H+free-cap)**2+4.36))
        Z=foot*(1-depth)+depth*H+free
        # The returning flap and the unsewn bottom side of the hem have
        # no hard backing. Round the turn under rather than leave a blade.
        Z-=roll_under*end*(1.07+smooth((k-13.8)/2.))
        Z+=tease_lip*(.75+.25*d)-gather_lip*(1.-.34*d)
        Z+=roll_under*.58*np.cos(.64*X+.23*Y)
        Z-=edge*top*(.89+.55*np.sin(.36*x+.72))
        # The rounded return touches in patches. It is held down near
        # the finger and lifts back up in the lee of a wrinkle. At the
        # edge the stitches pucker the band and turn the corner under.
        cushion=bell((k-13.29)/2.95)
        weight=follow*(.57+.43*load)
        Z-=weight*cushion*(2.72+.91*np.cos(.159*X+.34))
        Z-=weight*lip*(5.65+.26*np.cos(.42*X))
        Y+=roping*(.48*np.sin(.58*X)+.94*np.sin(.17*X+.63))
        Z+=roping*(.37*np.sin(.51*X)+.21*np.sin(1.12*X+.586))
        bottom=ground-lift+.34+np.maximum(0,h-.46)*.188
        Z+=cushion*.5*(bottom-Z+np.sqrt((Z-bottom)**2+.59))
        Z=np.maximum(floor+np.maximum(0,h-.46)*.34,Z)
        # A short edge doubles underneath the fingertips as the load comes off.
        # The portion lifted off the glass turns through an arc, with the corner last.
        lift_weight=smooth((lift-11.5)/66.)
        reach=X-38
        selector=smooth((reach+6)/35.)*(1.-.68*smooth((y-16)/43.))
        angle=lift_weight*1.157*selector
        cx,sx=np.cos(angle),np.sin(angle)
        X,Z=38.+reach*cx+(Z-3.)*sx,3.+(Z-3)*cx-reach*sx
        # When the fingers pull up the sheltered near hem sags. The back
        # corner catches more wind, streaming and flipping behind it.
        drape=lift_weight*smooth((-Y-44.)/24.)*(.61+.28*bell((X+52.)/26.))
        S,C=np.sin(drape),np.cos(drape)
        Y,Z=-45.+(Y+45.)*C-(Z-4.)*S,4.+(Z-4.)*C+(Y+45.)*S
        # A turned edge has more body than the single ply. Lift its
        # corner against the draft and let the cloth hang between holds.
        tail=lift_weight*smooth((-Y-34.)/17.)
        roll=tail*smooth((u-.789)/.211)
        Z+=roll*(9.5+1.26*np.sin(.41*f+.079*X))
        Z-=tail*4.9*bell((u-.785)/.152)
        X+=roll*.98
        Y+=roll*2.45
        free_lip=smooth((Y-30.)/26.)*lift_weight
        Z-=free_lip*12.*smooth((66.-X)/66.)
        # Curl the hanging return beneath the fingers as the wrist comes up.
        # Leave air between the blurred edge and the last metal seat.
        curl_under=lift_weight*smooth((7.-Z)/18.)*smooth((X-18.)/26.)
        X-=curl_under*(6.56+1.08*np.sin(.265*f-.038*Y))
        if 0.<lift<80.:
            Z=np.maximum(Z,floor_at(p,X,Y)-lift+.265+np.maximum(0.,h-.46)*.32)
        return np.column_stack([X,Y,Z])
    return at

def cotton_coordinates(rows,u,T,at):
    """Relax the texture on the broad face of the fold.

    A projected grid on the pleats stretches the knit at the pressure ridge.
    Use average edge lengths in two poses, with a soft constraint across
    the grain. The map stays in the same yarns throughout the sweep.
    """
    width=166.
    L=np.cumsum(np.r_[0.,np.linalg.norm(np.diff(T[:,:2],axis=0),axis=-1)])
    U=u.reshape(rows,WEFT)*width
    V=1.28*np.broadcast_to(L[:,None],(rows,WEFT))
    strips=[at(f).reshape(rows,WEFT,3) for f in (29,72)]
    def metric(axis):
        return .5*sum(np.linalg.norm(np.diff(strip,axis=axis),axis=-1) for strip in strips)
    def relaxed(ref,axis):
        dref=np.diff(ref,axis=axis)
        delta=np.clip(metric(axis)-dref,-dref*.38,dref*1.28)
        # Start the measurement from the visible lip, then damp the
        # correction over wider patches to take out excess bias.
        if axis==1:
            acc=np.cumsum(np.column_stack([np.zeros(rows),delta]),axis=1)
        else:
            acc=-np.cumsum(np.row_stack([delta,np.zeros(WEFT)])[::-1],axis=0)[::-1]
        short=acc.copy()
        broad=acc.copy()
        for j in range(51):
            for a in ((short,broad) if j<4 else (broad,)):
                a[1:-1,1:-1]=(.38*a[1:-1,1:-1]+.155*(a[:-2,1:-1]+a[2:,1:-1]+
                                                     a[1:-1,:-2]+a[1:-1,2:]))
                a[0],a[-1]=a[1],a[-2]
                a[:,0],a[:,-1]=a[:,1],a[:,-2]
        return ref+.34*(short-broad)+.58*broad.mean(axis=1-axis,keepdims=True)
    s=relaxed(U,1)
    t=relaxed(V,0)
    # Preserve the weft around the turn. The return's vertical side
    # stretches more during unloading than the centre of the rag.
    edge=bell((T[:,2:3]-14.)/3.56)
    t+=edge*(T[:,2:3]-14.)*.985
    s+=edge*(.38*np.sin(.31*s)+.17*np.cos(.78*t))
    return np.column_stack([s.ravel(),t.ravel(),0*u])

def contact_cloth(hand):
    pat=pattern()
    rows,u,x,y,h,k,flap,top,T=pat
    at=folds(pat,hand)
    faces=[(i,i+WEFT,i+1+WEFT,i+1) for i in range((rows-1)*WEFT) if i%WEFT!=WEFT-1]
    o=surface('Double return',at(0),faces,[cotton()],sub=1)
    cloth_wear(o,x,y,u,k,h)
    attr(o.data,'rest',cotton_coordinates(rows,u,T,at))
    m=o.modifiers.new('TOUCH_Ply thickness','SOLIDIFY')
    m.thickness=.00104
    m.offset=0
    bake(o,at,FABRIC_FRAMES)
    sewing(o,rows,T)

def unit(v):
    return v/np.maximum(1.e-10,np.linalg.norm(v,axis=1,keepdims=True))

class Threads:
    """Attach threads to the limit surface of the moving Catmull-Clark grid.
    Positions are fractional column and row, then height from the centre ply.
    """
    SIDES=4
    def __init__(self):
        self.points=[]
        self.i=[]
        self.j=[]
        self.faces=[]
        self.m=[]
    def add(self,path,slot):
        n=self.SIDES
        a=len(self.points)
        self.points.extend(path)
        b=len(self.points)-1
        for i in range(a,b+1):
            self.i.append(max(a,i-1))
            self.j.append(min(b,i+1))
            if i==b: break
            for k in range(n):
                h=(k+1)%n
                self.faces.append((n*i+k,n*i+h,n*(i+1)+h,n*(i+1)+k))
                self.m.append(slot)

    def bind(self,ob,rows):
        x,y,h,r=np.array(self.points).T
        # The final few millimetres of a broken thread are free beyond
        # the hem. Keep a tangent at the attachment, then let the tip
        # catch the gust independently, falling a little under gravity.
        ex=np.maximum(0.,x-WEFT+1.)
        ey=np.maximum(0.,y-rows+1.)
        x=x-ex
        y=y-ey
        loose=np.where(ex+ey>0.)[0]
        length=ex[loose]+ey[loose]
        left=np.asarray(self.i)
        right=np.asarray(self.j)
        wisps=np.where((r<=.155)&(ex+ey>.008))[0]
        prev=left[wisps]
        nxt=right[wisps]
        # A uniform cubic B-spline on each interior patch, extrapolate the
        # outside control row to preserve the turn along the selvedges.
        def knots(v):
            n=np.floor(v).astype(int)
            q=v-n
            b=np.stack(((1-q)**3,4-6*q*q+3*q**3,1+3*q+3*q*q-3*q**3,q**3),axis=1)/6.
            d=np.stack((-3*(1-q)**2,-12*q+9*q*q,3+6*q-9*q*q,3*q*q),axis=1)/6.
            return n,b,d
        i,b,bi=knots(x)
        j,a,aj=knots(y)
        kin=np.arange(-1,3)
        indices=((j[:,None,None]+kin[None,:,None]+2)*(WEFT+4)+
                 (i[:,None,None]+kin[None,None,:]+2)).reshape((len(i),16))
        weights=np.array([(A[:,:,None]*B[:,None,:]).reshape(len(i),16)
                          for A,B in ((a,b),(a,bi),(aj,b))])
        material=np.empty((rows+4,WEFT+4,3))
        c=np.cos(np.arange(self.SIDES)*TAU/self.SIDES)[None,:,None]*r[:,None,None]
        s=np.sin(np.arange(self.SIDES)*TAU/self.SIDES)[None,:,None]*r[:,None,None]
        p=np.empty(rows*WEFT*3,'f')
        def at(f):
            ob.data.shape_keys.key_blocks['TOUCH_%03d'%f].data.foreach_get('co',p)
            material[2:-2,2:-2]=p.reshape((rows,WEFT,3))*1000.
            for k in (1,0):
                material[k]=2*material[k+1]-material[k+2]
                material[-k-1]=2*material[-k-2]-material[-k-3]
            for k in (1,0):
                material[:,k]=2*material[:,k+1]-material[:,k+2]
                material[:,-k-1]=2*material[:,-k-2]-material[:,-k-3]
            pts=material.reshape((-1,3))[indices]
            ctr,dx,dy=np.einsum('aij,ijk->aik',weights,pts)
            N=unit(np.cross(dy,dx))
            ctr+=h[:,None]*N
            blow=.42*np.sin(.71*f+.129*y[loose]-.142*x[loose])+.29*np.sin(1.18*f-2.57)
            flick=length**1.36*(.132+.12*g((f-71)/5.))
            ctr[loose]+=1.22*(ex[loose,None]*unit(dx[loose])+ey[loose,None]*unit(dy[loose]))
            ctr[loose,0]+=flick*(.716+.87*blow)
            ctr[loose,2]+=flick*(-.763+.92*blow)
            for _ in range(3):
                ctr[wisps]+=.275*(ctr[prev]+ctr[nxt]-2*ctr[wisps])
            tangent=unit(ctr[right]-ctr[left])
            U=unit(np.cross(tangent,N))
            V=np.cross(tangent,U)
            return (ctr[:,None,:]+c*U[:,None,:]+s*V[:,None,:]).reshape((-1,3))
        return at

def stitched_hem(th,rng,rows):
    last=rows-1
    # Rolled cotton at the edge and the line of running stitches.
    for axis,n,origin in ((0,WEFT-1,0.),(1,WARP-4.,rows-WARP)):
        def setting(t,c):
            if axis==0: return t,last-c
            return WEFT-1-c,t+origin
        th.add([(*setting(t,.29+.046*cos(.21*t)+.027*sin(t*4.34)),
                  -.201+.15*sin(t*.36)+.052*cos(3.87*t),
                  .78+.105*sin(.54*t+.3)+.059*cos(t*3.3))
                for t in np.linspace(0.,n,int(n*2.5))],0)
        t=.23
        while t<n-1.84:
            gap=rng.uniform(1.55,2.08)
            at=2.76+.21*sin(t*.27)+rng.uniform(-.112,.112)
            path=[]
            for k,h in enumerate((.22,.546,.694,.756,.707,.59,.17)):
                v=k/6
                path.append((*setting(t+v*gap*.923,at+.072*sin(pi*v*1.62+.7*t)),h,.188))
            # One missing, one bridging a wash-shrunken length.
            if 31.<t<33. and axis==1:
                t+=gap
                continue
            if 67.<t<69.: path=[(x,y,h+.69*sin(pi*i/6),r) for i,(x,y,h,r) in enumerate(path)]
            th.add(path,1 if int(t*3)%5 else 0)
            t+=gap

def violet(th,rng,rows):
    # One fraying repair in the deep band at the corner, alternating
    # stitch lengths, with the last cross stitch no longer pulled tight.
    a=rows-8.81
    for j in range(REPAIR_STITCHES):
        x=49.6+.84*j+rng.uniform(-.14,.14)
        y=a+.325*j
        span=rng.uniform(1.62,2.79)
        angle=rng.uniform(.37,1.22)
        if j==3: angle=-.13
        path=[]
        for t in np.linspace(0.,1.,11):
            ss=sin(pi*t)
            h=.29+.455*ss**.39+(.735 if j==6 else .04)*ss
            path.append((x+.47+angle*(t-.5)-.18*ss,y+span*(t-.5),
                         h+.056*cos(j+13*t),.164+.034*ss))
        th.add(path,2)
        # Retain the tiny frayed sections where the needle dragged
        # lint up through the split, between successive violet stitches.
        if j in (0,2,3,7,8):
            th.add([(x+.21+angle*(t-.5)+.106*sin(7*t),y+span*(t-.5),
                     .47+.54*sin(pi*t),.041+.021*cos(t*2.1)) for t in np.linspace(0.,1.,10)],2)
    th.add([(49.65+t*7.7,a-.21+t*2.85+.27*sin(t*19),
             .29+.488*sin(t*pi)**.3+.10*cos(t*22.),.134) for t in np.linspace(0.,1.,32)],2)
    # Stronger raised loop and short end.
    th.add([(57.4+2.32*t+1.22*sin(TAU*t),a+3.16-2.11*t+.19*sin(pi*t),
             .48+2.11*sin(pi*t),.172) for t in np.linspace(0.,1.,17)],2)
    th.add([(58.7+2.41*t,a+1.44-.59*sin(6*t),.64+.98*t,.157-.104*t)
            for t in np.linspace(0.,1.,13)],2)

def unravelling(th,rng,rows):
    for j,(u,length) in enumerate(LOOSE_LOOPS):
        th.add([(u+length*t-.42*sin(TAU*t),rows-1.32+(2.13+.38*j)*sin(pi*t),
                 .38+sin(pi*t)*(.84+.47*j),.138) for t in np.linspace(0.,1.,16)],1)
    for j in range(CAUGHT):
        x=rng.uniform(13,108)
        y=rows-rng.uniform(1.45,6.4)
        dx,dy=rng.uniform(-.7,2.5),rng.uniform(-.9,1.2)
        th.add([(x+dx*t,y+dy*t+.31*sin(6*t),
                 .34+.86*sin(t*2.5),.07-.036*t) for t in np.linspace(0.,1.,9)],0)
    # Raised nap, with a little extra at the break in the hem.
    for j in range(NAP):
        x=rng.uniform(2.,WEFT-3.)
        y=rows-1-rng.random()**3*16.
        if j%4==0:
            x,y=WEFT-1-rng.random()*3.,rng.uniform(rows-WARP+1,rows-3)
        h=rng.uniform(.22,.92)
        dx,dy=rng.uniform(-.3,.52),rng.uniform(-.26,.43)
        th.add([(x+dx*t,y+dy*t,.33+h*sin(t*1.88),.069-.039*t)
               for t in (0.,.45,.82,1.)],0)

    # Tangled short strands gather in the worn tuft beneath the thumb
    # and along the outside lip. Sparse enough to see the yarn below.
    for j in range(FLUFF):
        if j%3:
            x=rng.triangular(12.,93.,52.)
            y=rows-rng.uniform(1.22,9.8)
            height=rng.uniform(.50,1.43)
        else:
            x=rng.uniform(7.,WEFT-3.)
            y=rows-rng.uniform(1.06,1.74)
            height=rng.uniform(.71,1.68)
        dx,dy=rng.uniform(-.69,.74),rng.uniform(-.49,.36)
        th.add([(x+dx*t+.18*sin(4.*t),y+dy*t,.27+height*sin(2.54*t),
                 .069*(1-.61*t)) for t in (0.,.23,.57,.81,1.)],0)

def loose_ends(th,rng,rows):
    # Two groups of loose yarn, on the side facing the polished recess
    # and on the lip visible just below the thumb.
    for i,(x,y,dx,dy) in enumerate((
              (35.,rows-2.1,4.2,2.6),(68.,rows-1.5,5.8,1.9),
              (70.,rows-1.6,3.6,2.5),(111.4,rows-30.,4.1,2.5),
              (111.9,rows-33.,5.2,4.57),(112.2,rows-54.,3.2,-3.2),
              (111.8,rows-17.,4.81,4.36),(101.,rows-1.77,-3.8,4.66))):
        path=[]
        for t in np.linspace(0.,1.,15):
            a=.47*t*sin(9.8*t+i)
            u=x+dx*t+a+.48*sin(6*t)
            v=y+dy*t-.74*sin(4.85*t+i)*t
            h=.36+1.82*sin(2.73*t)+a
            path.append((u,v,h,.119*(1.-.77*t**3)))
        th.add(path,i%2)
    # A short split at the bottom of the overcast. A few of the ends
    # have twisted together in the wash. The rest curl away.
    for j in range(27):
        x=WEFT-rng.uniform(1.3,2.3)
        y=rows-rng.uniform(4.,10.2)
        length=rng.triangular(1.61,4.63,2.26)
        dx,dy=length,rng.uniform(-.34,2.16)
        h=rng.uniform(.38,1.57)
        phase=rng.uniform(1.,6.)
        th.add([(x+dx*t+.35*sin(6.12*t+phase)*t,
                 y+dy*t+.39*t*cos(7.23*t+phase),
                 .29+h*sin(t*2.67)+.16*cos(15*t+phase),.091-.053*t)
                for t in np.linspace(0,1,8)],int(j%3==0))
    for j in range(39):
        if j<22:
            x=rng.triangular(14.,96.,53.)
            y=rows-rng.uniform(1.17,3.5)
        else:
            x=rng.uniform(109.7,112.9)
            y=rows-rng.uniform(8.,68.)
        dx,dy=rng.uniform(-1.1,1.5),rng.uniform(-1.1,1.64)
        h=rng.uniform(1.08,2.91)
        th.add([(x+dx*t+.16*sin(5*t),y+dy*t-.22*sin(t*5.21),.39+h*sin(t*2.11),
                 .086*(1.-.72*t)) for t in np.linspace(0.,1.,6)],j%2)

def sewing(strip,rows,pattern_rows):
    rng=random.Random(SEED)
    th=Threads()
    stitched_hem(th,rng,rows)
    violet(th,rng,rows)
    unravelling(th,rng,rows)
    loose_ends(th,rng,rows)
    # Nap and broken fibres on the lower roll, bunched where they
    # are rubbed along the pane rim. The intervening spans are flat.
    lower=next(i for i,v in enumerate(pattern_rows) if v[2]==14.)
    for j in range(121):
        y=lower+rng.uniform(-1.48,1.49)
        x=rng.triangular(8.,112.,(22.,66.,97.)[j%3])
        h=rng.uniform(.59,1.84)
        dx=rng.uniform(-.65,1.25)
        dy=rng.uniform(-.51,.47)
        th.add([(x+t*dx,y+t*dy+.12*sin(4.8*t),.32+h*sin(2.52*t),
               .071*(1.-.72*t)) for t in (0.,.27,.52,.75,1.)],j%2)
    # The overcast has given way below the right index crease.
    for j in range(11):
        u=WEFT-rng.uniform(1.07,1.79)
        v=rows-rng.uniform(21.,25.)
        amp=rng.uniform(1.6,4.4)
        side=rng.uniform(.82,2.6)
        rise=rng.uniform(.38,1.82)
        th.add([(u+amp*t+.39*sin(4.*t),v+side*t-.62*t*sin(7*t+.25*j),
                 .29+rise*sin(3.7*t),.107-.083*t**2) for t in np.linspace(0,1,11)],1-j%2)
    # Entangled broken ends at the place where the side thread
    # has come out. Several very short strands catch the grazing light.
    for j in range(26):
        u=WEFT-rng.uniform(1.03,1.33)
        v=rows-rng.triangular(39.,66.,54.)
        h=rng.uniform(.45,1.47)
        length=rng.uniform(.7,2.4)
        dy=rng.uniform(-1.2,.2)
        th.add([(u+length*t,v+t*dy+.12*sin(9.*t+j),.41+h*sin(3.26*t),
                 .071-.05*t) for t in np.linspace(0.,1.,7)],j%2)
    # In the gap left by the short fold, the wicking ends of yarn
    # darken the cross-grain edge. A few broken ones come away.
    for j,(anchor,width) in enumerate(((lower-35,4.8),(lower-9,7.2),(lower+1,8.4))):
        path=[]
        for t in np.linspace(.0,1.,31):
            y=anchor+t*width
            x=WEFT-1.19+.112*cos(3.56*y)
            r=(.58+.139*sin(2.2*y+.42)+.061*cos(7*y))*min(1.,.26+9.*min(t,1.-t))
            path.append((x,y,.082*cos(.9*y),r))
        th.add(path,(1,1,0)[j])
        for strand in range(12):
            y=anchor+width*rng.uniform(.04,.96)
            rise=rng.uniform(.27,1.13)
            dx=rng.uniform(.82,2.43)
            dy=rng.uniform(-.33,.27)
            th.add([(WEFT-1.3+t*dx+.22*sin(4.3*t),y+t*dy+.06*sin(7.61*t),
                     .11+rise*sin(2.52*t),.085-.051*t) for t in np.linspace(0.,1.,6)],strand%2)
    at=th.bind(strip,rows)
    mats=[]
    for name,c in (('Scoured thread',(.64,.562,.428)),('Undyed twist',(.326,.257,.191)),
                   ('Iris mending thread',(.206,.088,.321))):
        a=Paint(name,c,.68)
        a.set('Sheen Weight',.32)
        v=a.var('rest')
        fibre=a.noise(v,3.86,2,.62)
        light=a.add(.19,a.add(a.mul(.89,fibre),a.mul(.64,a.noise(v,.83,3))))
        a.set('Base Color',a.mix(.82,(*c,1.),light,'MULTIPLY'))
        a.bump(fibre,.00012,.59)
        mats.append(a.done())
    rest=at(0)
    o=surface('Turned seams, loops and darn',rest,th.faces,mats,indices=th.m)
    attr(o.data,'rest',rest)
    bake(o,at,FABRIC_FRAMES)

def build():
    gathering.cache_clear()
    pose.cache_clear()
    sticking.cache_clear()
    make_pad()
    skin=left_hand()
    contact_cloth(skin)
    digit_row.cache_clear()
    gathering.cache_clear()
    pose.cache_clear()
    sticking.cache_clear()
