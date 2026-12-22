"""Rewind table and R5. Dimensions below in millimetres, +Y toward the operator.
All assemblies use X relative to the booth centre, Y from BACK and Z from the tabletop.
The G helper batches static parts by assembly. Its optional frame rotates about local Z.

S1 sees the +X edges first. STOPS controls the silhouettes of the handles.
The spindles are aligned by base.WINDERS. Do not toe the reels in.
Set and tool wear is generated once in build(), with no frame/evaluation code.
The top is shared with BREAK. Relief there is strictly shader-only.
"""
import math, random
from math import sin, cos, sqrt, pi, tau, radians, atan2
import bpy
from mathutils import Vector,geometry
import base as b
import assets

SEED = 19781047
# Counts for repeated hardware and wear
LOCKERS = 6
FRONT_SCREWS = 12
RIM_SECTIONS = 224
FOOT_CHIPS = 36
GRIP_SCUFFS = (32,19)
FORE_EDGE_CHIPS = 72
SCORES = 95
STRIP_TESTS = 2
OFFCUTS = 3
CHADS = 9
NICKS = 4
# Width, thickness and all anchors are dictated by the shared set.
R = b.REEL_R * 1000
HUB = b.HUB_R * 1000
W = b.FILM_W * 1000
PITCH = b.PITCH * 1000
LEFT = b.BENCH_MIN*1000
RIGHT = b.BENCH_MAX*1000
FRONT = (b.BENCH_FRONT-b.BACK)*1000
SPLIT = b.BREAK_X*1000
FLOOR = (b.FLOOR-b.BENCH_Z)*1000
WINDERS = tuple((x*1000,(y-b.BACK)*1000,(z-b.BENCH_Z)*1000) for x,y,z in b.WINDERS)
# footage split, 562 metres plus the open span
PACKS = tuple(sqrt(HUB**2 + length*1e6*b.FILM_T/pi) for length in (342,220))
STOPS = (radians(-110),radians(32))
SLACK = 42
# Operator stands at +Y. Press has its own slightly crooked frame on the cutting pad.
PAD_Z = 1.75
PRESS = (-742,429,PAD_Z)
PRESS_YAW = -.064
RAISED = radians(105)
PIVOT = (PRESS[0]+44*sin(PRESS_YAW), PRESS[1]-44*cos(PRESS_YAW), PAD_Z+48)
MARKER = (SPLIT-236,338,5.1)
MARKER_TURN = -.24
GAUGE = (66,147,0)
GAUGE_TURN = -.377
TAG = (SPLIT-212,245,.45)
COBALT = (SPLIT-377,267,.01)
PREFIX = "BENCH_"
M = {}
rng = random.Random(SEED)

def paint(name,color,rough,metal=0,grain=0):
    m = M[name] = bpy.data.materials.new(PREFIX+name)
    m.use_nodes = True
    m.diffuse_color = (*color,1)
    tree=m.node_tree
    p=tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if grain:
        src=tree.nodes.new("ShaderNodeTexCoord")
        src.location=(-940,90)
        n=tree.nodes.new("ShaderNodeTexNoise")
        n.location=(-690,100)
        tree.links.new(src.outputs['Object'],n.inputs['Vector'])
        n.inputs['Scale'].default_value=grain
        n.inputs['Detail'].default_value=5.0
        if name in ('iron','sage','gunblue','leather','aluminium','steel','cork'):
            bump=tree.nodes.new("ShaderNodeBump")
            bump.location=(-155,-325)
            bump.inputs['Strength'].default_value=.34
            bump.inputs['Distance'].default_value=.00015 if name in ('iron','sage') else .000053
            fine=tree.nodes.new('ShaderNodeTexNoise')
            fine.location=(-437,-345)
            fine.inputs['Scale'].default_value=580 if name in ('iron','sage','cork') else 271
            fine.inputs['Detail'].default_value=2.4
            tree.links.new(src.outputs['Object'],fine.inputs['Vector'])
            tree.links.new(fine.outputs['Fac'],bump.inputs['Height'])
            tree.links.new(bump.outputs[0],p.inputs['Normal'])
        for key, y, a, c in [('Base Color',210,[s*.80 for s in color],[s*1.10 for s in color]),('Roughness',-55,[rough-.085]*3,[rough+.11]*3)]:
            ramp=tree.nodes.new('ShaderNodeValToRGB')
            ramp.location=(-430,y)
            for el,t,v in zip(ramp.color_ramp.elements,(.29,.71),(a,c)):
                el.position=t
                el.color=(*v,1)
            tree.links.new(n.outputs[0],ramp.inputs[0])
            tree.links.new(ramp.outputs[0],p.inputs[key])
    return m

def finishes():
    M.clear()
    before=set(bpy.data.images)
    M['top']=assets.pbr(PREFIX+'maple_table','wood_table_worn',mapping='object',
                       rotation_deg=0,scale_m=.93,per_object=False,variation=.17,seed=17,
                       tint=(1,.90,.80),value=.76,saturation=.76,relief_mm=.17,rough_scale=.926)
    # Long grain follows the 8 ft 6 in benchtop. Keep the millimetre wear mask independent.
    mapping=next(node for node in M['top'].node_tree.nodes if node.type=='MAPPING')
    mapping.inputs['Scale'].default_value[0]*=.59
    for im in set(bpy.data.images)-before:
        im.name=PREFIX+"table_"+im.name
    paint('old brass',(.39,.29,.143),.44,.46,76)
    paint('rolled silver',(.56,.558,.515),.354,.42,43)
    paint('steel',(.269,.265,.241),.363,.82,71)
    paint('nickel',(.53,.53,.50),.24,.88,88)
    paint('iron',(.043,.052,.052),.385,.32,93)
    paint('under',(.022,.020,.016),.66)
    paint('green',(.045,.111,.084),.44,.24,22)
    paint('bronze',(.32,.152,.042),.32,.70,79)
    paint('leather',(.087,.034,.017),.39,.02,60)
    paint('cherry',(.23,.037,.022),.4,.27,65)
    paint('cream',(.58,.48,.31),.63,0,48)
    paint('cork',(.044,.038,.030),.56,.05,64)
    paint('knob',(.33,.194,.047),.36,.045,55)
    paint('blue',(.031,.089,.232),.347,.03,58)
    paint('tape',(.69,.65,.5),.31,.05,96)
    paint('aluminium',(.41,.416,.387),.43,.61,22)
    paint('gunblue',(.085,.098,.105),.31,.52,49)
    paint('sage',(.215,.247,.191),.47,.34,193)
    paint('film',(.045,.022,.018),.218,.15)
    paint('pack',(.072,.048,.042),.31,.21)
    paint('clear base',(.312,.244,.156),.235,.14,74)
    paint('track',(.31,.295,.26),.218,.22)
    paint('fogged',(.078,.049,.035),.238,.16)
    paint('faded',(.096,.076,.061),.22,.16)
    paint('print brown',(.033,.02,.019),.24,.088)
    paint('silvertrack',(.227,.203,.162),.27,.36)
    paint('printA',(.038,.023,.024),.244,.13)
    paint('printB',(.032,.030,.029),.231,.13)
    paint('printC',(.066,.042,.036),.243,.15)
    paint('frame',(.018,.014,.011),.31,.05)
    paint('edge',(.155,.087,.048),.30,.24)
    paint('bruise',(.073,.055,.045),.52,.21,46)
    paint('string',(.37,.301,.19),.65)
    paint('bone',(.28,.252,.173),.65)
    paint('deep blue',(.022,.041,.089),.4)
    paint('oxide',(.145,.034,.018),.41,.24,56)
    paint('tag',(.445,.352,.209),.59,0,44)
    paint('graphite',(.084,.078,.064),.45,.22)
    paint('card',(.196,.113,.054),.58)
    paint('opal',(.37,.355,.255),.29,.07,38)
    paint('tape edge',(.136,.211,.27),.57,.04,78)
    paint('tape back',(.064,.132,.20),.355,.01,95)
    paint('buff',(.341,.298,.216),.61,0,72)
    paint('faint',(.076,.103,.13),.49,.04,120)
    paint('rust pencil',(.179,.036,.018),.68)
    paint('mask',(.465,.347,.182),.59,0,71)
    paint('stain',(.243,.196,.12),.47,.06,73)
    paint('repaint',(.057,.129,.109),.37,.26,24)
    paint('patch',(.126,.131,.126),.44,.54,54)
    paint('grain',(.15,.063,.025),.43,.03)
    paint('shade',(.31,.16,.029),.41,.03)
    paint('rubbed',(.23,.112,.056),.41,.05)
    amber=paint('amber',(.063,.023,.013),.20,.05,111)
    amber.node_tree.nodes.get('Principled BSDF').inputs['Coat Weight'].default_value=.34
    paint('tar',(.034,.022,.015),.26,.24)
    paint('scrape',(.111,.085,.065),.51)
    edge_finish()
    paint('patina',(.119,.125,.12),.41,.58,33)
    paint('ink',(.034,.031,.031),.59)
    clear=paint('cellophane',(.57,.53,.41),.19,.06)
    clear.node_tree.nodes.get('Principled BSDF').inputs['Alpha'].default_value=.14

def plane(u,v,z,axis):
    if axis=='Y': return u,z,-v
    if axis=='X': return z,u,v
    if axis=='F': return u,-z,v # XZ section, normal faces BACK
    return u,v,z

def rot(x,y,a):
    return (x*cos(a)-y*sin(a),x*sin(a)+y*cos(a))

def shift(c,d):
    return (c[0]+d[0],c[1]+d[1],c[2]+d[2])

class G:
    """A mesh with an assembly origin and per-part materials. Angles in radians."""
    def __init__(self,name,c=(0,0,0),az=0):
        self.name=PREFIX+name
        self.c,self.az=c,az
        self.v,self.f,self.mi,self.materials,self.smooth=[],[],[],[],[]
    def face(self,indices,mat,smooth=False):
        if mat not in self.materials: self.materials.append(mat)
        self.mi.append(self.materials.index(mat))
        self.f.append(indices)
        self.smooth.append(smooth)
    def slab(self,c,xy,h,m,axis='Z',a=0):
        # Extrude a single closed contour.
        if sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(xy,xy[1:]+xy[:1]))<0: xy=xy[::-1]
        n=len(xy)
        i=len(self.v)
        for z in (-h*.5,h*.5):
            for x,y in xy:
                self.v.append(shift(c,plane(*rot(x,y,a),z,axis)))
        self.face(tuple(reversed(range(i,i+n))),m)
        self.face(tuple(range(i+n,i+2*n)),m)
        for j in range(n):
            k=i+(j+1)%n
            self.face((i+j,k,k+n,i+j+n),m)
    def box(self,c,d,m,a=0,axis='Z'):
        if axis in ('F','Y'): d=(d[0],d[2],d[1])
        if axis=='X': d=(d[1],d[2],d[0])
        x,y,h=d[0]*.5,d[1]*.5,d[2]
        self.slab(c,[(-x,-y),(x,-y),(x,y),(-x,y)],h,m,axis,a)
    def turn(self,c,rz,m,axis='Z',n=32,phase=0):
        """Profile (radius, axial position), optionally closed through a bore."""
        caps=rz[0][0]==0
        if caps: rz=rz[1:-1]
        i=len(self.v)
        for r,z in rz:
            for j in range(n):
                a=phase+tau*j/n
                self.v.append(shift(c,plane(r*cos(a),r*sin(a),z,axis)))
        if caps:
            self.face(tuple(reversed(range(i,i+n))),m)
            self.face(tuple(range(len(self.v)-n,len(self.v))),m)
        for k in range(len(rz)-int(caps)):
            l=(k+1)%len(rz)
            smooth=abs(rz[k][1]-rz[l][1])>.01 and n>10
            for j in range(n):
                a=i+k*n+j
                d=i+k*n+(j+1)%n
                self.face((a,d,d+(l-k)*n,a+(l-k)*n),m,smooth)
    def cyl(self,c,r,h,m,axis='Z',n=32,ri=0,phase=0):
        self.turn(c,[(ri,-h*.5),(r,-h*.5),(r,h*.5),(ri,h*.5)],m,axis,n,phase)
    def done(self,bev=0,segs=2,chip=False):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata([(x*.001,y*.001,z*.001) for x,y,z in self.v],[],self.f)
        for m in self.materials: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        col.objects.link(ob)
        x,y,z=self.c
        ob.location=(x*.001,b.BACK+y*.001,b.BENCH_Z+z*.001)
        ob.rotation_euler.z=self.az
        if bev:
            mod=ob.modifiers.new('Radius','BEVEL')
            mod.limit_method='ANGLE'
            mod.angle_limit=.54
            mod.width=bev*.001
            mod.segments=segs
            mod.harden_normals=True
            mod.use_clamp_overlap=False
            if chip:
                me.materials.append(M['enamel lip'])
                mod.material=len(me.materials)-1
        return ob

def use_marks():
    """A one-off packed wear mask in millimetres over the photographed wood.
    R is pale bare grain, G ground-in grease, B hand polish. No extra geometry
    in the next department's space. Regenerates in the build, never at render time.
    """
    import numpy as np
    rs=np.random.default_rng(SEED+702)
    x0=int(LEFT+10)
    nx,ny=round(RIGHT-LEFT-20),round(FRONT-10)
    mask=np.zeros((ny,nx,4),dtype=np.float32)
    mask[:,:,3]=1
    def oval(ch,cx,cy,l,w,amount,angle=0,hardness=1):
        cx-=x0
        ca,sa=cos(angle),sin(angle)
        hx=abs(ca*l)+abs(sa*w)+1
        hy=abs(sa*l)+abs(ca*w)+1
        ix,iy=max(0,int(cx-hx)),max(0,int(cy-hy))
        ex,ey=min(nx,int(cx+hx)+1),min(ny,int(cy+hy)+1)
        if ix>=ex or iy>=ey: return
        y,x=np.ogrid[iy:ey,ix:ex]
        x,y=(x-cx).astype(np.float32),(y-cy).astype(np.float32)
        rr=((x*ca+y*sa)/l)**2+((y*ca-x*sa)/w)**2
        mask[iy:ey,ix:ex,ch]+=amount*np.clip((1-rr)*hardness,0,1)**1.4
    def drips(x,y,count,spread,scale):
        for _ in range(count):
            dx,dy=rs.normal(0,spread,2)
            size=rs.uniform(.5,scale)
            oval(1,x+dx,y+dy,size,size*.77,rs.uniform(.18,.72),rs.uniform(-.4,.4),3)
    def rub(x,y,length,width,angle,count):
        for i in range(count):
            p=rs.normal(0,length*.47)
            q=rs.normal(0,width*.54)
            oval(int(rs.random()<.34),x+p*cos(angle)-q*sin(angle),y+p*sin(angle)+q*cos(angle),
                 rs.uniform(4,29),rs.uniform(.5,1.2),rs.uniform(.08,.365),angle+rs.normal(0,.24),2.6)
    def ring(cx,cy,r,a,d,amp):
        for theta in np.arange(a,d,.74/r):
            if rs.random()<.14: continue
            s=r+rs.uniform(-.56,.56)
            oval(1,cx+s*cos(theta),cy+s*sin(theta),1.38,rs.uniform(.9,2.5),
                 amp*(1+.45*sin(9*theta)),theta+pi/2)
    # The hand path follows the leading edge. Drop stale oil around shaft bearings.
    for x in [-1017,-381,-87,240,497,860]:
        oval(2,x,557,275,152,.54,-.13)
        oval(0,x,592,236,42,.14,-.01)
    for x in [-919,-476,-118,155,577,820]:
        oval(1,x,610,432,21,.33)
    for x,y,z in WINDERS:
        oval(1,x,y+77,162,97,.58)
        oval(1,x+12,y,69,52,.46)
        drips(x+85,y+34,25,25,4.5)
        drips(x-61,y+129,12,19,3.2)
    # Rubber feet once stood a few inches further over.
    ring(-159,102,43,.45,3.2,.54)
    ring(-159,102,43,3.9,5.2,.44)
    drips(-123,129,18,13,4.8)
    oval(1,-97,113,34,9,.43,-.12)
    # Hairline cuts at the two work stations, with a few longer strokes.
    rub(-390,497,129,44,-.38,85)
    rub(-141,471,115,76,.12,47)
    rub(70,302,141,46,.13,54)
    rub(37,329,116,30,.87,28)
    rub(869,413,100,34,-.2,24)
    rub(914,504,85,48,.61,18)
    oval(1,927,500,86,7,.31,.47)
    oval(1,784,570,107,13,.15,-.026)
    # Old shadows of reel can rims, well away from the supper cup ring.
    ring(91,255,171,.56,1.54,.33)
    ring(91,255,171,-1.4,-.42,.39)
    ring(-1158,311,192,.96,2.9,.4)
    # The diagonal patch replaced a bruised corner. Dark at the split, pale at the abrasion.
    oval(1,1056,548,92,11,.77,-.87)
    oval(0,1046,542,72,14,.32,-.87)
    rub(1022,539,49,33,-.85,20)
    drips(1032,566,13,11,3.15)
    for x in (-1361,-874,-165,60,404,981,1074):
        drips(x,591,12,11,3.7)
    for _ in range(FORE_EDGE_CHIPS):
        xx=rs.uniform(x0,x0+nx)
        oval(1,xx,600,rs.uniform(5,21),rs.uniform(4,11),rs.uniform(.08,.55),rs.normal(0,.1))
    # Use the same UV registration for spills, gouges, old can drag and the
    # polished area. This avoids floating decals, including under the crockery.
    oval(1,-232,486,262,94,.55,-.034)
    oval(2,-242,504,238,86,.76,-.053)
    oval(1,-303,340,151,84,.34,.054)
    oval(1,86,338,128,37,.32,-.19)
    oval(1,-15,316,123,20,.33,-.23)
    # Shellac was rubbed off first on the operator's side. Some varnish
    # remains close against the steel rail. The middle of the strip is bare.
    for cx,dy,rx,w in [(-717,0,234,13),(-428,1,261,31),(-110,3,139,16),
                       (124,5,266,18),(728,2,218,21),(1027,1,61,34)]:
        oval(0,cx,599-dy,rx,w,.231,-.011,1.24)
        oval(2,cx,585-dy,rx,w*2,.54,-.006)
        oval(1,cx,602,rx*1.3,9,.79,-.002)
    for x in (-937,-462,-335,-176,-90,93,309,534,576,846,959,1081):
        for _ in range(17):
            dx=rs.normal(0,24)
            y=rs.uniform(586,604)
            angle=rs.normal(.07,.19)
            oval(0 if rs.random()>.38 else 1,x+dx,y,rs.uniform(3,18),rs.uniform(.7,3.7),
                 rs.uniform(.27,.92),angle,3)
    # Eighteen distinct blade strokes grouped at the two natural hand rests.
    for cx,cy,theta,count in [(-396,509,.18,6),(-333,532,-.79,3),(-44,439,-.83,4),
                              (113,341,.56,3),(147,359,-.67,2)]:
        for _ in range(count):
            a=theta+rs.normal(0,.264)
            l=rs.uniform(18,78)
            x=cx+rs.normal(0,26)
            y=cy+rs.normal(0,23)
            w=rs.uniform(.69,1.33)
            oval(1,x,y,l,w*1.26,.84,a,4)
            oval(0,x,y+1.47,l*.94,w,.37,a,4)
            oval(2,x,y,l,w*3,.62,a,2)
    # Older cement has eaten through the varnish in uneven bleached patches.
    # Droplets join by capillarity. Localized pale crust and a darker meniscus.
    for cx,cy,rx,ry,a in [(-316,539,21,12,.34),(-342,524,10,7,.73),
                          (-61,462,14,8,.43),(16,315,12,8,-.36),(174,377,17,10,-.31)]:
        oval(1,cx+1,cy,rx+2,ry+1.6,.55,a,4)
        oval(0,cx,cy,rx,ry,.60,a,6)
        oval(2,cx+1,cy+1,rx,ry,.9,a,5)
        for k in range(24):
            t=rs.uniform(0,tau)
            d=rs.uniform(.72,1.28)
            x,y=rot(d*rx*cos(t),d*ry*sin(t),a)
            r=rs.uniform(.8,3.7)
            oval(0,cx+x,cy+y,r*1.45,r,rs.uniform(.25,.78),a,4)
        for k in range(11):
            x,y=rs.normal(0,rx*1.25,2)
            r=rs.uniform(.8,3.3)
            oval(0,cx+x,cy+y,r,r*.92,rs.uniform(.34,.91),a,4)
    # Old can moved across the varnish behind the marker. Uneven arcs at the rim.
    ring(47,280,195,.025,1.19,.87)
    ring(46,282,199,.063,.54,.45)
    # A dark oil print where the spring oiler often rested.
    ring(-171,133,44,-.38,3.82,.91)
    drips(-178,162,20,26,4.4)
    oval(1,-192,148,32,12,.48,-.25)
    oval(2,-175,141,68,59,1)

    # Variation in the amount of exposed wood follows the grain.
    mod=rs.uniform(.59,1.26,(ny,nx)).astype(np.float32)
    mask[:,:,:3]*=mod[:,:,None]
    np.clip(mask,0,1,out=mask)
    im=bpy.data.images.new(PREFIX+'worktop_wear',width=nx,height=ny,alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(mask.ravel())
    im.update()
    im.pack()
    nt=M['top'].node_tree
    p=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    tc=nt.nodes.new('ShaderNodeTexCoord')
    tc.location=(-1100,-1220)
    texture=nt.nodes.new("ShaderNodeTexImage")
    texture.image=im
    texture.extension='EXTEND'
    texture.location=(-860,-1220)
    nt.links.new(tc.outputs['Generated'],texture.inputs[0])
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    sep.location=(-490,-1210)
    nt.links.new(texture.outputs[0],sep.inputs[0])
    def feed(key): return p.inputs[key].links[0].from_socket
    src=feed('Base Color')
    for j,(mode,mult) in enumerate([('SCREEN',(.27,.16,.078)),('MULTIPLY',(.15,.11,.08))]):
        node=nt.nodes.new('ShaderNodeMixRGB')
        node.location=(-200+240*j,-1120)
        node.blend_type=mode
        nt.links.new(sep.outputs[j],node.inputs[0])
        nt.links.new(src,node.inputs[1])
        node.inputs[2].default_value=(*mult,1)
        src=node.outputs[0]
    nt.links.new(src,p.inputs['Base Color'])
    matte=nt.nodes.new('ShaderNodeMath')
    matte.location=(50,-1410)
    matte.operation='MULTIPLY_ADD'
    nt.links.new(sep.outputs[2],matte.inputs[0])
    matte.inputs[1].default_value=-.217
    nt.links.new(feed('Roughness'),matte.inputs[2])
    nt.links.new(matte.outputs[0],p.inputs['Roughness'])

def tabletop():
    # Keep the finished plane at BENCH_Z. Inset a replacement corner where the edge split.
    x,y=(LEFT+RIGHT)*.5,(FRONT-10)*.5
    w=(RIGHT-LEFT)/2-10
    g=G('Worn varnish',(x,y,-19))
    g.slab((0,0,0),[(-w,-y),(w,-y),(w,y-103),(w-86,y),(-w,y)],38,'top')
    g.done(2.8,4)
    g=G('Steel trim')
    for xx in (LEFT+5,RIGHT-5.95):
        g.box((xx,y,-19),(10 if xx<0 else 8.1,FRONT-10,38),'steel')
    g.box((x-.92,FRONT-5.7,-19),(RIGHT-LEFT-1.84,8.6,38),'steel')
    g.done(2.65,4)
    g=G('Clipped repair',(RIGHT-10,FRONT-10,0))
    g.slab((0,0,-20),[(0,-103.4),(0,0),(-86,0)],36,'iron')
    g.slab((0,0,-1.83),[(-.12,-102),(-.12,-1.1),(-.7,-.2),(-85.1,-.2)],2.8,'patch')
    # Wraps below the worn metal sill on both adjacent faces.
    g.slab((8.93,0,0),[(-104,-8),(-100,-6),(7,-6),(10,-9),(7,-40),
              (4,-43),(-81,-43),(-104,-32)],2.1,'gunblue','X')
    g.slab((0,8.94,0),[(-90,-8),(-86,-6),(7,-6),(10,-9),(7,-40),
              (4,-43),(-75,-43),(-90,-31)],2.1,'gunblue','F')
    g.done(.15,1)
    g=G('Slotted repair fasteners',(RIGHT-10,FRONT-10,0))
    for i,(dx,dy) in enumerate([(-13,-13),(-55,-12),(-12,-67)]):
        # Local recess and slotted screw rise to just below the varnish line.
        g.cyl((dx,dy,-.37),5.75,.19,'tar','Z',28)
        g.turn((dx,dy,0),[(0,-.42),(5.2,-.42),(5.2,-.19),(4.21,-.093),(0,-.093)],
               'steel' if i else 'bronze','Z',24)
        g.box((dx,dy,-.082),(9.45,1.34,.072),'under',rng.uniform(0,pi))
    g.done()
    edge_bruises()
    rail_wear()
    g=G("Apron and bead")
    for dz,m in [(-9,'steel'),(-12,'gunblue'),(-32,'iron')]:
        g.box((x,FRONT-1.14,dz),(RIGHT-LEFT-4,1.85,1.75),m)
        g.box((RIGHT-1.14,y,dz),(1.85,FRONT-13,1.75),m)
    g.done(.46,1)
    g=G("Rivet slots")
    for j in range(FRONT_SCREWS):
        screw(g,(LEFT+91+j*217,FRONT-1.22,-21+rng.uniform(-1.5,1.5)),4.5,'Y','steel' if j!=9 else 'bronze')
    # Keep the heads inside the package envelope.
    for yy in (43,209,390,519,582):
        screw(g,(RIGHT-1.36,yy,-23+rng.uniform(-1,1)),4.8,'X')
    g.done()
    g=G('Cutting pad')
    g.slab((-735,374,.85),rounded(550,385,6),1.8,'cork','Z',-.012)
    g.done(.53)
    undercarriage()

def rail_wear():
    """The thin top return has countersunk tacks, occasional splits and
    scuffing. No change to the height at which the worktop supports props."""
    g=G('Tack heads and rail splits')
    rs=random.Random(SEED+503)
    for i in range(FRONT_SCREWS+1):
        x=LEFT+46+i*207+rs.uniform(-7,6)
        y=FRONT-5.71+rs.uniform(-.18,.18)
        if i!=7:
            g.cyl((x,y,.035),2.39,.093,'tar','Z',14)
            g.cyl((x,y,.098),1.74,.064,'gunblue' if i!=3 else 'bronze','Z',14)
            g.box((x,y,.147),(3.12,.87,.065),'under',rs.uniform(-.91,.82))
        else:
            g.cyl((x,y,.028),1.86,.08,'under','Z',12)
        for k in range(rs.randrange(4,11)):
            t=rs.uniform(-21,18)
            u=rs.uniform(1,6)
            z=rs.uniform(-1.1,1.1)
            g.slab((x+t,y+z,.045+.004*k),[(-u*.92,-.66),(u*.37,-.8),(u,.27),(-.26*u,.74)],
                   .064,rs.choice(['nickel','patina','iron','bruise','steel']),'Z',rs.uniform(-.2,.22))
    for x in (-574,286,1041):
        g.box((x,FRONT-5.72,.039),(1.5,5,.09),'under',.117)
        g.box((x+1,FRONT-5.72,.058),(.66,5,.055),'nickel',.08)
    g.done()
    # Brittle tape remnant where a program was once posted on the rail.
    g=G('Old running list adhesive',(-206,FRONT-16,0),.071)
    g.slab((0,0,.09),[(-11,-14),(-8,-13),(-5,-17),(-1,-14),(3,-13),(4,-10),(9,-13),
                      (15,-15),(15,10),(3,10),(2,8),(-2,12),(-11,11)],.16,'stain')
    for k in range(18):
        x=rs.uniform(-8,12)
        y=rs.uniform(-13,10)
        g.slab((x,y,.205+.003*k),[(0,-2),(1.4,-.5),(.9,3),(-1,5)],.057,
               rs.choice(['card','bruise','mask','scrape']),'Z',rs.uniform(.03,.48))
    g.done()


def edge_bruises():
    # Hot-rolled top edge with a few short scratches where the repair was filed flush.
    g=G('File marks',(RIGHT-10,FRONT-10,-.38))
    r=random.Random(SEED+811)
    for x,y in [(-12,-67),(-55,-12),(-13,-13)]:
        for _ in range(16):
            a=r.uniform(0,tau)
            dx,dy=rot(r.uniform(5.3,8),0,a)
            u=r.uniform(.23,.77)
            g.slab((x+dx,y+dy,.013),[(0,0),(.54*u,-u),(u*.84,u*1.7),(-u*.1,u*2.2)],
                   .071,r.choice(('bruise','iron','tar','steel')),'Z',a)
    for i in range(45):
        d=r.uniform(7,77)
        y=-99+d*1.18
        x=-d
        j=r.uniform(2.5,10)
        theta=r.uniform(.05,1.17)
        ribbon(g,[[(x+t*j*cos(theta),y+t*j*sin(theta)+s*w,.024) for s in (-1,1)]
                  for t,w in [(0,.02),(.21,.25),(.69,.18),(1,.04)]],
               r.choice(('steel','gunblue','bruise')))
    g.done()

def undercarriage():
    x,y=(LEFT+RIGHT)*.5,FRONT*.5
    width=RIGHT-LEFT
    g=G('Angles')
    bolts=G('Frame bolts')
    for xx,s in [(LEFT+55,1),(RIGHT-55,-1)]:
        for yy,t in [(55,1),(FRONT-55,-1)]:
            g.box((xx+s*23,yy,(FLOOR-38)*.5),(50,5,-FLOOR-38),'iron')
            g.box((xx,yy+t*25,(FLOOR-38)*.5),(5,45,-FLOOR-38),'iron')
            g.box((xx+s*19,yy+t*19,FLOOR+4),(61,61,8),'iron')
            g.box((xx+s*19,yy+t*19,FLOOR+11),(56,56,7),'gunblue')
            for zz in (-68,FLOOR+165):
                bolts.cyl((xx-3.1*s,yy+20*t,zz),11,2,'gunblue','X',18)
                bolts.cyl((xx-7*s,yy+20*t,zz),9,7,'steel','X',6,0,rng.random())
        for zz in (-66,FLOOR+165):
            g.box((xx+5*s,y,zz),(5,FRONT-115,54),'iron')
            g.box((xx+22*s,y,zz-24),(30,FRONT-115,6),'iron')
        # small triangular gussets spot-welded to the apron
        g.slab((xx+4*s,FRONT-61,-70),[(0,27),(0,-149),(154*s,27)],6,'iron','F')
        bolts.cyl((xx+21*s,FRONT-53,-69),9,7,'steel','Y',6,0,rng.random())
    g.box((x,65,-74),(width-130,8,71),'iron')
    g.box((x,FRONT-65,-59),(width-130,8,42),'iron')
    g.box((x,75,FLOOR+164),(width-135,7,60),'iron')
    g.box((x,87,FLOOR+136),(width-135,24,4),'iron')
    for xx in (-1276,-806,-754,-285):
        g.box((xx,300,-82),(8,476,88),'iron')
    g.done(1)
    bolts.done(.45,1)

def cabinets():
    c=(-1040,FRONT-64,-355)
    g=G("Rolling stock locker case",c)
    g.box((0,-222,0),(484,435,490),'iron')
    for s in (-1,1):
        g.box((s*239,-214,0),(9,453,494),'green')
        g.box((0,-214,244*s),(480,455,8),'green')
    g.done(1.36)
    for i in range(LOCKERS):
        xx=(i-2.5)*78
        inset=(.4,1.65,-.5,1.3,5,.72)[i]
        origin=shift(c,(xx,inset,(-1,.2,0,-.2,1,0)[i]))
        g=G('Locker %02d'%(i+1),origin)
        g.box((0,2,0),(75,16,470),'green' if i!=3 else 'repaint')
        for s in (-1,1): g.box((s*34,10,0),(2.4,2.25,464),'green')
        g.box((0,11,-192),(55,3.5,60),'bronze')
        g.box((0,13,-192),(46,2,51),'bone' if i!=3 else 'tag',.012*i-.02,'F')
        g.cyl((0,11,187),14,4,'steel','Y',20)
        g.turn((0,12,187),[(0,0),(11,0),(7.5,9),(10.4,11),(15,15),(17,21),(16,25),
                       (13,29),(10,31),(5,32),(0,32)],'leather' if i!=2 else 'iron','Y',20)
        g.done(.81,1)
        g=G("Hinges and number %d"%(i+1),origin)
        write(g,str(i+1),(0,0,0),32,'ink',.14,True,lambda a,t:(-a,14.55,-192+t))
        for z in (-226,-221):
            g.cyl((-1,11,z),3.5,55,'gunblue','X',12)
        for t in (-216,-168):
            for x in (-24,24):
                g.cyl((x,13,t),1.65,1.04,'steel','Y',8)
        # Old chips at the keeper and where hands reach behind the pull.
        for j in range(19):
            x,z=rot(rng.uniform(11,26),0,rng.random()*tau)
            g.slab((x,10.08,z+187),[(0,-.5),(2,-1.35),(4,0),(-1,1.2)],.1,
                   rng.choice(['steel','iron','bronze']),'F',rng.random()*pi)
        g.done()
    drawer()

def drawer():
    c=(-520,FRONT-51,-154)
    g=G('Jammed drawer',c)
    for x in (-237,237): g.box((x,-216,0),(15,431,132),'iron')
    g.box((0,60,0),(455,19,127),'repaint')
    g.box((0,-132,-50),(451,378,12),'iron')
    g.box((0,-318,0),(444,10,107),'iron')
    for x in (-219,219):
        g.box((x,-130,0),(10,370,107),'green')
        g.box((x,-130,53),(12,370,6),'steel')
    g.box((0,91,5),(120,15,17),'steel')
    for x in (-53,53): g.box((x,80,5),(14,23,17),'steel')
    g.done(2)
    g=G('Drawer escutcheon',c)
    for x in (-53,53):
        g.cyl((x,70,5),14,4,'gunblue','Y',20)
        screw(g,(x,98.8,5),4,'Y')
    g.box((0,69.78,5),(115,1.05,22),'iron')
    g.cyl((166,72,7),14,6,'bronze','Y',28)
    g.cyl((166,75,7),10,2.4,'steel','Y',24)
    g.slab((166,76.5,5),[(-2,4),(2,4),(2,-4),(-2,-4)],1.4,'under','F')
    g.done()

def rounded(w,h,r,n=5):
    return [(i*(w/2-r)+r*cos(t),j*(h/2-r)+r*sin(t))
            for k,(i,j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for t in [(k+z/n)*pi/2 for z in range(n+1)]]

def pill(x1,y1,x2,y2,r1,r2,n=10):
    angle=atan2(y2-y1,x2-x1)
    return [(x+r*cos(t),y+r*sin(t))
            for x,y,r,start in [(x1,y1,r1,angle+pi*.5),(x2,y2,r2,angle-pi*.5)]
            for t in [start+k*pi/n for k in range(n+1)]]

def disc(x,y,r,n=36):
    return [(x+r*cos(tau*j/n),y+r*sin(tau*j/n)) for j in range(n)]

def punch(g,c,outline,holes,h,m,axis='Z'):
    """Thin webs pierced all the way through, with rolled edge by bevel."""
    loops=[outline]+[hole[::-1] for hole in holes]
    tris=geometry.tessellate_polygon([[Vector((x,y,0)) for x,y in loop] for loop in loops])
    flat=[pt for loop in loops for pt in loop]
    n=len(flat)
    i=len(g.v)
    for z in [-h/2,h/2]:
        g.v.extend([shift(c,plane(x,y,z,axis)) for x,y in flat])
    for tri in tris:
        a,b,d=[flat[k] for k in tri]
        if (b[0]-a[0])*(d[1]-a[1])<(b[1]-a[1])*(d[0]-a[0]): tri=tri[::-1]
        g.face(tuple(i+j for j in reversed(tri)),m)
        g.face(tuple(i+n+j for j in tri),m)
    for loop in loops:
        for k in range(len(loop)):
            j=i+(k+1)%len(loop)
            g.face((i+k,j,j+n,i+k+n),m)
        i+=len(loop)

def screw(g,c,r,axis='Z',mat='steel'):
    d=r*.36
    g.turn(c,[(0,-d),(r,-d),(r,0),(r*.8,d*.65),(0,d*.65)],mat,axis,14)
    g.box(shift(c,plane(0,0,d*.65,axis)),
          {'Z':(r*1.63,.30*r,d*.13),'Y':(r*1.63,d*.13,.30*r),'X':(d*.13,r*1.63,.30*r),'F':(r*1.63,d*.13,.30*r)}[axis],
          'under',rng.uniform(-1.3,1.3),axis)

def knurl(g,c,axis,r,w,n=36,m='bronze'):
    outline=[rot(r-(j%2)*min(r*.065,.65),0,tau*j/(n*2)) for j in range(n*2)]
    g.slab(c,outline,w,m,axis)

def reel_lips(i):
    # Folded flange lip, with an old press line in the crown. The flanges
    # are not quite true, but the innermost surface must clear the stock.
    g=G('Rolled rims %s'%i,WINDERS[i])
    m='aluminium' if i else 'gunblue'
    for s in (-1,1):
        for radius,width,depth,offset in [(R-8.8,1.55,1.1,21.35),(HUB-8,4,5,21),(26,6,5,21)]:
            g.cyl((0,s*offset,0),radius,depth,m,'Y',112 if radius>100 else 56,radius-width)
    g.done(.35,1)
    g=G('Swaged lip %d'%i,WINDERS[i])
    profile=[(-4.6,18.11),(-1.34,18.11),(-.38,18.43),(0,19.1),(0,20.35),
             (-.20,20.61),(-.20,21.07),(0,21.33),(0,22.84),(-.53,23.9),
             (-1.35,24.25),(-3.45,24.25),(-4.6,23.12)]
    n=RIM_SECTIONS
    for s in (-1,1):
        start=len(g.v)
        dents=[(16,5),(-31,2),(104,6)] if s>0 else [(61,3),(108,5),(-48,4)]
        for j in range(n):
            t=tau*j/n
            k=math.degrees(t) if t<pi else math.degrees(t)-360
            dent=sum(max(0,1-abs(k-a)/w)**2 for a,w in dents)
            runout=.12*sin(t*3+i)+.071*sin(t*7+4*i+s)+.05*cos(t*11+s)
            for dr,y in profile:
                r=R+dr-.84*dent
                g.v.append((r*cos(t),s*(y+runout+dent*.76),r*sin(t)))
        f=len(profile)
        for j in range(n):
            for k in range(f):
                a=start+j*f
                b=start+(j+1)%n*f
                l=(k+1)%f
                face=(a+k,b+k,b+l,a+l)
                if k in (4,5,6): mat='patina'
                elif i and k in (1,7,9): mat='nickel' if (j+13*s)%31 in range(12) else 'aluminium'
                elif i and k in (2,3,8): mat='rolled silver' if (j+22*s)%41<31 else 'aluminium'
                elif k in (1,8,9): mat='steel'
                elif k in (3,7) and (j*13+i*11+s)%41 in (1,21): mat='gunblue' if i else 'steel'
                else: mat=m
                g.face(face if s<0 else face[::-1],mat,k not in (0,5,10,12))
    g.done()

def spool(i):
    """The distant house reel is cast with eight ribs. Punched shipping reel nearest camera."""
    m='aluminium' if i else 'gunblue'
    g=G('Flange pair %d'%i,WINDERS[i])
    detail=G('Raised spokes and burrs %d'%i,WINDERS[i])
    g.cyl((0,0,0),HUB,36.3,m,'Y',72)
    g.cyl((0,0,0),19,49,'steel','Y',40)
    for s in (-1,1):
        y=s*19.5
        if i:
            holes=[]
            for j in range(4):
                a=tau*j/4+.264
                holes.append(disc(*rot(115,0,a),54,56))
                holes.append(disc(*rot(148,0,a+pi/4),19,26))
            punch(g,(0,y,0),disc(0,0,R-3,128),holes,2.9,m,'F')
        else:
            g.cyl((0,y,0),R-3,3,m,'Y',112,R-24)
            g.cyl((0,y,0),65,3,m,'Y',64)
            for j in range(8):
                a=tau*j/8-.2
                section=[(56,-25),(73,-16),(148,-14),(161,-19),(170,-25),(170,25),
                         (161,19),(148,14),(73,16),(56,25)]
                g.slab((0,y,0),section,2.8,m,'F',a)
                detail.slab((0,22*s,0),pill(64,0,166,0,4.5,3.0,5),3,m,'F',a)
        for j in range(6):
            x,z=rot(41,0,.36+tau*j/6)
            detail.cyl((x,21*s,z),4,1.9,'steel','Y',14)
        # Unprinted repurposed tape tabs mark the flange balance / tail.
        a=[.58,2.25][i]
        detail.slab((0,21.23*s,0),[(164,-9),(179,-12),(180,10),(164,10),(165,6),(164,5)],
                    .3,'bone' if i else 'leather','F',a)
    g.done(.56,2)
    detail.done()
    reel_lips(i)
    stock(i)

def stock(i):
    r=PACKS[i]
    g=G('Rewind pack %s'%i,WINDERS[i])
    g.cyl((0,0,0),r-.27,W-.1,'pack','Y',144,HUB-.3)
    # Slight stepping at the winding edges, grouped by tension change.
    for s in (-1,1):
        p=HUB+1
        while p<r-3:
            w=rng.uniform(.55,2.5)
            z=s*(W*.5+rng.uniform(.02,.23))
            n=76
            start=len(g.v)
            for k in range(n):
                t=tau*k/n
                for rr in (p,p+w):
                    g.v.append((rr*cos(t),z,rr*sin(t)))
            m=rng.choice(['edge','pack','film','pack'])
            for k in range(n):
                a=start+2*k
                d=start+2*((k+1)%n)
                face=(a,a+1,d+1,d)
                g.face(face if s<0 else face[::-1],m)
            p+=w+rng.uniform(2.4,4.4)
    g.done()
    # The last wrap is a strip, including the two exposed rows of holes.
    # A dark base under it stands for the preceding turn.
    g=G('Final wrap %s'%i,WINDERS[i])
    strip(g,lambda d,v:(r*cos(d/r),v,r*sin(d/r)),tau*r)
    # Share optical curvature across both image frames and stock margins.
    g.f=[f[::-1] for f in g.f]
    g.smooth=[True]*len(g.f)
    me=g.done().data
    me.normals_split_custom_set_from_vertices([(u/r,0.,v/r) for u,w,v in g.v])

def strip(g,point,length,stock='film',phase=0):
    """Real gaps, 35 mm safety print with mono variable-area stripe.
    point(distance along strip, signed distance from centre) -> local millimetres.
    """
    hw=W*.5
    outer=hw-1000*b.PERF_EDGE
    inside=outer-1000*b.PERF_W
    cut=1000*b.PERF_H*.5
    radius=1000*b.PERF_R
    def band(a,d,x,y,m):
        j=len(g.v)
        if x>y: x,y=y,x
        g.v.extend((point(a,x),point(d,x),point(d,y),point(a,y)))
        g.face((j,j+1,j+2,j+3),m)
    def track(l):
        v=(.47+.24*sin(1.33*l)+.071*cos(2.1*l)+.055*sin(7.92*l))
        return -11.02+.92*v
    n=round(length/PITCH)
    for j in range(n):
        a=j*length/n
        z=(j+1)*length/n
        mid=.5*(a+z)
        for s in (-1,1):
            if s>0: band(a,z,9.85,inside,'film')
            band(a,z,s*hw,s*outer,'edge')
            for f,l in ((a,mid-cut),(mid+cut,z)):
                band(f,l,s*outer,s*inside,'edge')
            # KS corner radii, small crescents intrude into the four corners of each hole.
            for u in (-1,1):
                for w in (-1,1):
                    x=mid+u*cut
                    y=s*((inside+outer)/2+(outer-inside)*w/2)
                    loop=[(x,y),(x-u*radius,y),(x-u*radius*.293,y-s*w*radius*.293),(x,y-s*w*radius)]
                    k=len(g.v)
                    g.v.extend(point(*p) for p in loop)
                    face=(k,k+1,k+2,k+3)
                    g.face(face if u*w*s>0 else face[::-1],'edge')
        band(a,z,-inside,-11.94,'film')
        for q,l in ((a,mid),(mid,z)):
            k=len(g.v)
            for v in (q,l):
                g.v.extend((point(v,-11.94),point(v,track(v)),point(v,-9.85)))
            g.face((k,k+3,k+4,k+1),'silvertrack')
            g.face((k+1,k+4,k+5,k+2),'film')
        frame=(j+phase)//4
        end=z-.54 if (j+phase)%4==3 else z
        if stock=='film':
            # Low-contrast marks on the emulsion hint at dark water and moving posts.
            x=.43*sin(frame*.28)
            p=3.7*cos(frame*.19)+1.5+x
            band(a,end,-9.85,x-4.86,'printA')
            band(a,end,x-4.86,p,'printB' if (j+phase)%4==2 else 'film')
            band(a,end,p,p+1.53,'frame')
            band(a,end,p+1.53,9.85,'printC' if (j+phase)%4==1 else 'printA')
        else:
            band(a,end,-9.85,9.85,stock)
        if end!=z: band(end,z,-9.85,9.85,'frame')

def span():
    # Find tangency to both packs for a parabolic 42 mm sag.
    # For slope m, the pack contact offset from centre is r*(-m,1)/hypot(m,1).
    x,y,z=WINDERS[0]
    xb,yy,zz=WINDERS[1]
    ra,rb=PACKS
    sag=SLACK
    u,v=x,xb
    a,d=z+ra,zz+rb
    for _ in range(6):
        ml=(d-a-4*sag)/(v-u)
        mr=(d-a+4*sag)/(v-u)
        u=x-ra*ml/sqrt(1+ml*ml)
        v=xb-rb*mr/sqrt(1+mr*mr)
        a=z+ra/sqrt(1+ml*ml)
        d=zz+rb/sqrt(1+mr*mr)
    def path(l,w):
        t=l/(v-u)
        return u+l,y+w,a+t*(d-a)-4*sag*t*(1-t)+w*.023*sin(t*pi)**2
    g=G("R5 loose span")
    strip(g,path,v-u)
    g.done()

def foot(i):
    x,y,z=WINDERS[i]
    g=G('Splayed foot %d'%i,(x,y,0))
    g.slab((0,88,6),rounded(156,113,14),12,'iron')
    g.slab((0,88,14),rounded(104,73,13),10,'iron')
    g.done(2.6,3,chip=True)
    g=G('Through bolts %d'%i,(x,y,0))
    for xx in (-61,61):
        for yy in (49,127):
            g.cyl((xx,yy,13.1),10.8,2.3,'gunblue','Z',18)
            mat='bronze' if xx==61 and yy==49 and i==1 else 'steel'
            g.cyl((xx,yy,17.3),8.1,7,mat,'Z',6,0,rng.random())
            g.cyl((xx,yy,21),4.55,2.1,'iron','Z',12)
    g.done(.43,1)
    g=G('Iron standard %d'%i,WINDERS[i])
    p=[(-48,-z+16),(-46,-z+21),(-39,-z+28),(-35,-z+40),(-27,-112),
       (-28,-89),(-32,-76),(-32,-14)]
    p+=[rot(32,0,pi-j*pi/34) for j in range(35)]
    p+=[(32,-14),(32,-76),(28,-89),(27,-112),(35,-z+40),(39,-z+28),(46,-z+21),(48,-z+16)]
    g.slab((0,87,0),p,42,'iron','F')
    # The two cheeks stiffen the open side of the casting
    for side in (-1,1):
        g.slab((side*24,87,0),[(-32,-z+16),(33,-z+16),(31,-z+24),(27,-195),
           (25,-150),(26,-100),(28,-76),(28,-10),(24,3),(-23,3),
           (-26,-10),(-23,-76),(-22,-115),(-26,-194),(-29,-z+24)],8,'iron','X')
    g.cyl((0,82,0),25,54,'iron','Y',36)
    g.cyl((0,86,-68),26,55,'iron','Y',36)
    g.done(2.6,3,chip=True)
    g=G('Raised casting darts %d'%i,WINDERS[i])
    # Seen edge-on the side webs catch a broken silver line.
    for s in (-1,1):
        coords=[(60,-224),(61,-214),(76,-191),(80,-169),(83,-121),
                (82,-93),(70,-66),(69,-28),(73,-18),(77,-15),(91,-13),(99,-17),
                (104,-23),(104,-57),(94,-83),(90,-123),(93,-176),(97,-198),(114,-224)]
        g.slab((s*29,0,0),coords,9,'iron','X')
    g.done(1.7,2,chip=True)

def spindle(i):
    g=G("Shouldered spindle %d"%i,WINDERS[i])
    g.cyl((0,49,0),6.35,174,'nickel','Y',24)
    g.cyl((0,28,0),17,7,'steel','Y',32)
    g.cyl((0,43,0),13,24,'nickel','Y',28)
    g.cyl((0,58,0),19,10,'bronze','Y',32)
    g.cyl((0,110,0),15,5,'bronze','Y',28)
    g.cyl((0,133,0),10,7,'steel','Y',6)
    # Cross-pin behind the spool. Short end flips flush for loading.
    a=(.67,1.22)[i]
    g.slab((0,-30,0),pill(-14,0,28,0,6,4,7),6,'steel','F',a)
    g.cyl((0,-26,0),12,3,'gunblue','Y',20)
    g.cyl((0,-38,0),4,3,'bronze','Y',14)
    g.done(.6)
    g=G('Oiling point %d'%i,WINDERS[i])
    g.turn((0,87,27),[(0,0),(7,0),(7,7),(4,9),(5,12),(9,13),(9,17),(6,19),(0,19)],'bronze','Z',20)
    g.cyl((0,87,44.3),8.6,1,'steel','Z',16)
    g.done()
    if i==0:
        g=G("Felt brake and adjuster",WINDERS[i])
        g.cyl((0,41,0),23,13,'leather','Y')
        g.cyl((0,50,0),24,5,'gunblue','Y')
        g.slab((0,46,0),[(-51,-9),(-40,-12),(-16,12),(8,13),(17,21),(12,29),
                 (-19,29),(-25,23)],11,'iron','F')
        g.cyl((-40,46,8),4,37,'nickel','Z',16)
        g.cyl((-40,46,27),10,7,'bronze','Z',20)
        g.box((-28,56,-5),(34,22,12),'iron')
        g.done(.7)
        g=G('Brake wheel',WINDERS[i])
        knurl(g,(-40,46,27),'Z',11,5,28)
        g.done()

def gearing(i):
    # Meshing 3:1 train on 68 mm centres. Tooth pitch circle radii 17 and 51.
    g=G('Cut gear pair %d'%i,WINDERS[i])
    for center,r,teeth,angle in [(0,17,14,-pi/2),(-68,51,42,pi/2+pi/42)]:
        points=[rot(rr,0,angle+tau*(j+u)/teeth) for j in range(teeth)
                for rr,u in [(r-2.85,-.40),(r+2.1,-.16),(r+2.1,.16),(r-2.85,.4)]]
        g.slab((0,121,center),points,14,'steel','F')
    g.done(.32,1)
    g=G('Gear webs %d'%i,WINDERS[i])
    g.cyl((0,121,-68),43,16,'iron','Y',48)
    g.cyl((0,129,-68),42,3.5,'gunblue','Y',44,38.5)
    for j in range(5):
        a=tau*j/5-.24
        g.slab((0,130,-68),pill(14,0,39,0,4,2,5),2.5,'gunblue','F',a)
    g.cyl((0,134,-68),18,17,'iron','Y',32)
    g.cyl((0,142,-68),13,5,'bronze','Y',24)
    g.done(.58,1)

def crank(i):
    a=STOPS[i]
    dx,dz=rot(0,-109,a)
    z=-68+dz
    g=G('Curved crank %d'%i,WINDERS[i])
    g.slab((0,151,-68),[(0,17),(-9,15),(-15,9),(-17,0),(-15,-9),(-10,-18),
                        (-8,-30),(-7,-87),(-9,-99),(-12,-106),(-11,-114),(-7,-119),
                        (0,-122),(7,-119),(11,-114),(12,-106),(9,-99),(7,-87),
                        (8,-30),(10,-18),(15,-9),(17,0),(15,9),(9,15)],14,'iron','F',a)
    g.cyl((dx,151,z),12.8,19,'iron','Y',24)
    g.cyl((0,153,-68),17,21,'iron','Y',26)
    g.done(2,chip=True)
    g=G('Crank nut %d'%i,WINDERS[i])
    g.cyl((0,164,-68),12,3,'steel','Y',22)
    g.cyl((0,169,-68),9,8,'bronze' if i else 'steel','Y',6,0,a)
    g.cyl((0,173,-68),5,3,'nickel','Y',14)
    g.slab((0,158,-68),pill(24,0,94,0,3.5,2.4,5),2,'gunblue','F',a-pi/2)
    g.cyl((dx,161,z),9.4,9,'steel','Y',20)
    g.cyl((dx,169,z),11.7,7,'bronze','Y',24)
    g.done(.48,1)
    g=G('Replaced grip' if i else 'Rubbed rosewood grip',WINDERS[i])
    # A new honey-coloured grip was substituted on the near winder.
    profile=[(0,171),(10,171),(13,173),(14,175),(14,179),(12.5,182),(11.4,188),
             (11.9,197),(13.1,213),(15.2,233),(16,241),(15.6,246),(13.8,250),(11,252),
             (8,252.6),(0,252.6)]
    mat='knob' if i else 'leather'
    g.turn((dx,0,z),profile,mat,'Y',32)
    grip_wear(i,g,profile,dx,z)
    for y,r in ((176,14.25),(245,15.95),(248,15.1)):
        g.cyl((dx,y,z),r,1,'bone' if i else 'bronze','Y',32)
    g.cyl((dx,252.5,z),8.2,1.0,'gunblue','Y',20)
    screw(g,(dx,253.3,z),5.8,'Y','nickel')
    g.done()

def edge_finish():
    """Chips expose a second, smoother substrate along the corners of the black casting."""
    m=paint('enamel lip',(.051,.049,.045),.40,.35)
    tree=m.node_tree
    p=tree.nodes.get('Principled BSDF')
    src=tree.nodes.new("ShaderNodeTexCoord")
    src.location=(-990,100)
    coarse=tree.nodes.new('ShaderNodeTexNoise')
    coarse.location=(-790,90)
    coarse.inputs['Scale'].default_value=58
    coarse.inputs['Roughness'].default_value=.64
    coarse.inputs['Detail'].default_value=4.5
    tree.links.new(src.outputs['Object'],coarse.inputs['Vector'])
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-540,150)
    cr=ramp.color_ramp
    cr.interpolation='EASE'
    cr.elements[0].color=(.028,.029,.028,1)
    cr.elements[0].position=.32
    cr.elements[1].color=(.058,.056,.053,1)
    cr.elements[1].position=.548
    cr.elements.new(.561).color=(.171,.123,.092,1)
    cr.elements.new(.586).color=(.26,.258,.23,1)
    cr.elements.new(.657).color=(.345,.331,.3,1)
    tree.links.new(coarse.outputs[0],ramp.inputs[0])
    tree.links.new(ramp.outputs[0],p.inputs['Base Color'])
    mr=tree.nodes.new('ShaderNodeMapRange')
    mr.location=(-301,-108)
    for key,level in [('From Min',.52),('From Max',.69),('To Min',.46),('To Max',.25)]:
        mr.inputs[key].default_value=level
    tree.links.new(coarse.outputs[0],mr.inputs[0])
    tree.links.new(mr.outputs[0],p.inputs['Roughness'])
    bump=tree.nodes.new('ShaderNodeBump')
    bump.location=(-120,-400)
    bump.inputs['Strength'].default_value=.42
    bump.inputs['Distance'].default_value=.00032
    bump.invert=True
    tree.links.new(ramp.outputs[0],bump.inputs['Height'])
    tree.links.new(bump.outputs[0],p.inputs['Normal'])

def grip_wear(i,g,profile,dx,z):
    def r(y):
        for (r1,y1),(r2,y2) in zip(profile,profile[1:]):
            if y1<=y<=y2 and y2>y1:
                f=(y-y1)/(y2-y1)
                return r1+f*(r2-r1)+.04
        return 10
    def pt(y,a): return dx+r(y)*cos(a),y,z+r(y)*sin(a)
    # Scuffed through the dark finish at the thumb and just before the end stop.
    for j in range(GRIP_SCUFFS[i]):
        a=rng.uniform(-.44,1.06)
        if i==0:
            y=rng.choice((rng.uniform(232,241),rng.uniform(179,188)))
            w=rng.uniform(.063,.178)
            m=rng.choice(['grain','grain','leather','card'])
        else:
            y=rng.uniform(210,241)
            w=rng.uniform(.045,.117)
            m=rng.choice(['shade','rubbed','bone','grain'])
        length=rng.uniform(1.2,7.9)
        ribbon(g,[(pt(y+length*t,a-w*sin(pi*t)),pt(y+length*t,a+w*sin(pi*t))) for t in (0,.27,.65,1)],m)

def cast_detail(i):
    c=WINDERS[i]
    if i:
        g=G('Bearing cover %d'%i,c)
        for s in (-1,1):
            g.slab((33.5*s,86,-42),pill(0,-18,0,18,13,13,9),1.5,'gunblue','X')
            g.slab((34.36*s,86,-42),pill(0,-17,0,17,11.8,11.8,9),.52,'iron','X')
        g.done(.24,1)
        g=G('Raised stock gauge %d'%i,c)
        for z in (-21,-62):
            screw(g,(34.89,86,z),3.65,'X','steel')
        write(g,'35',(0,0,0),11.3,'steel',.16,False,lambda a,t:(34.87,86+a,-42+t))
        g.box((34.84,86,-34.4),(.4,14,.87),'gunblue')
        g.box((34.84,86,-49.65),(.4,14,.87),'gunblue')
    else:
        g=G('Missing escutcheon',c)
        g.slab((33.56,86,-42),pill(0,-17,0,17,12,12,12),.13,'tar','X')
        for z in (-21,-62):
            g.cyl((33.75,86,z),3.16,.31,'steel','X',17)
            g.cyl((34,86,z),2.5,.33,'under','X',12)
        screw(g,(34.03,86,-21),3.75,'X','bronze')
    # Oil left on the ring against the bearing.
    for y in (39,40.6,47.2):
        g.cyl((0,y,0),13.11,.71,'gunblue','Y',28,12.4)
    g.cyl((0,53,0),14.7,1.45,'bronze','Y',30)
    for y in (63.2,65.3):
        g.cyl((0,y,0),25.16,1.34,'gunblue','Y',34,23)
    # Accumulated oil at the gear root.
    for s in (-1,1):
        g.cyl((0,121+7*s,-68),47,.48,'tar','Y',54,43)
        for j in range(19):
            t=rng.uniform(.1,1.24)
            rr=rng.uniform(43,48)
            r=rng.uniform(.5,1.7)
            g.cyl((rr*cos(t),121+7.32*s,-68+rr*sin(t)),r,.27,'tar','Y',8)
    g.done()
    g=G("Chips at mounting %d"%i,c)
    for j in range(FOOT_CHIPS):
        y=rng.uniform(50,134)
        z=-c[2]+rng.uniform(4.5,10.4)
        r=rng.uniform(.34,2.37)
        g.slab((78.04,y,z),[(-r,.2*r),(-.4*r,r),(.87*r,.4*r),(1.6*r,.6*r),(1.3*r,-.2*r),(-.41*r,-.35*r)],
               .14,rng.choice(('tar','gunblue','steel','bronze')),'X',rng.uniform(-.5,.5))
    g.done()

def knife_marks():
    g=G('Knife crossings')
    # Four deep cuts and secondary feathering by the die and the end of the ruler.
    for j,(x,y,a,l) in enumerate([(-516,425,.49,82),(-526,448,-.184,91),(-569,441,.21,99),(-534,431,.655,53)][:NICKS]):
        for k,(color,w) in enumerate([(('stain','bone','stain','card')[j],1.18-j*.074),('under',.71)]):
            q=[(x+u*cos(a),y+u*sin(a)+k*.33) for u in (-l/2,-l/4,l/3,l/2)]
            line(g,q,w,color,lambda x,y:(x,y,PAD_Z+.025+.035*k),1)
    for i in range(SCORES):
        x,y=rng.choice(((-541,441),(-864,507),(-824,366),(-930,318)))
        x+=rng.uniform(-39,39)
        y+=rng.uniform(-34,34)
        l=rng.uniform(6,32)
        a=rng.uniform(-1,1)
        line(g,[(x,y),(x+l*cos(a),y+l*sin(a))],rng.uniform(.15,.44),rng.choice(['scrape','under']),
             lambda x,y:(x,y,PAD_Z+.05),1)
    g.done()

def winder(i):
    foot(i)
    spindle(i)
    gearing(i)
    crank(i)
    cast_detail(i)

def ribbon(g,path,m):
    """Pair of points across each section of a thin strip."""
    j=len(g.v)
    for pair in path:
        k=len(g.v)
        g.v.extend(pair)
        if k>j: g.face((k-2,k,k+1,k-1),m)

def bed():
    g=G('T casting',PRESS,PRESS_YAW)
    # Tongue is open underneath the roll.
    shape=[(-80,-57),(80,-57),(80,29),(51,29),(43,30),(35,34),(31,38),(27,45),(25,58),
           (-25,58),(-27,45),(-31,38),(-35,34),(-43,30),(-51,29),(-80,29)]
    g.slab((0,0,17),shape,34,'sage')
    for s in (-1,1):
        g.slab((s*21,0,0),[(31,.5),(114,.5),(114,10),(108,17),(99,23),
                   (95,33),(91,37),(83,38),(77,36),(71,32),(58,29),(34,32)],6,'sage','X')
        for j in (30,67):
            g.slab((s*j,0,0),pill(-44,31,-44,48,10,9,6),10,'sage','X')
        g.box((s*57,0,35),(42,46,3),'sage')
    g.box((0,112,4),(43,5,8),'sage')
    g.done(1.6,2)
    g=G('Sliding film guides',PRESS,PRESS_YAW)
    g.box((0,-1,36),(159,39,4),'steel')
    for s in (-1,1):
        g.box((0,18.9*s,38.5),(163,2.2,2.8),'nickel')
        for j in (-1,1):
            g.box((j*54,s*22,36.4),(50,5,4),'steel')
    g.box((0,28,36),(34,3,4),'nickel')
    g.box((-80,-2,33),(3,58,12),'gunblue')
    g.cyl((-83,20,32),5,8,'steel','X',22)
    g.done(.56,1)
    g=G('Registration and hinge',PRESS,PRESS_YAW)
    g.cyl((0,-44,48),4,165,'nickel','X',24)
    for s in (-1,1):
        g.cyl((s*82,-44,48),6.1,5,'steel','X',18)
        screw(g,(s*84.6,-44,48),3.25,'X','gunblue')
        for j in (-1,1):
            screw(g,(j*63,22*s,38.5),2.2)
        for i in (-13,-8,-5,4,8,12):
            g.cyl((PITCH*(i+.5),s*14.08,39.04),.91,2.65,'nickel','Z',10)
    g.done()

def opened_head():
    # In the working position these plates rotate down to meet the guide bed.
    def finish(g,bv=0,steps=2):
        ob=g.done(bv,steps)
        ob.rotation_euler.x=RAISED
    g=G('Raised punch casting',PIVOT,PRESS_YAW)
    g.slab((0,0,6),[(-77,10),(-63,10),(-62,1),(-37,1),(-35,10),(35,10),
                    (37,1),(62,1),(63,10),(77,10),(77,60),(71,69),(-71,69),(-77,61)],20,'sage')
    for s in (-1,1):
        g.cyl((s*49,0,5),11.6,25,'sage','X',24)
        g.slab((s*26,0,16),[(12,-4),(65,-4),(57,7),(22,8)],8,'sage','X')
    finish(g,2.2)
    g=G('Drilled die',PIVOT,PRESS_YAW)
    g.box((0,44,-5.8),(157,40,4.5),'steel')
    g.box((0,44,-8.42),(156,36,1.68),'aluminium')
    g.box((0,44,-9.62),(36,35,1.1),'nickel')
    finish(g,.48,1)
    g=G('Die sockets and countersinks',PIVOT,PRESS_YAW)
    for s in (-1,1):
        for j in range(-4,4):
            g.slab(((j+.5)*PITCH,44+s*14.08,-10.22),rounded(2.6,3.2,.7,2),.44,'under')
        g.cyl((s*36,44,-9.66),6,.8,'gunblue','Z',16)
        g.cyl((s*36,44,-10.13),3.6,.47,'under','Z',8)
        g.cyl((s*36,44,-10.55),1.8,.43,'steel','Z',6)
        for j in (-1,1):
            g.cyl((s*72,44+13*j,-9.8),1.75,1.2,'iron','Z',9)
    finish(g)
    g=G('Lever',PIVOT,PRESS_YAW)
    g.slab((0,0,0),[(25,15),(27,24),(37,30),(59,33),(77,34),(87,32),(146,32),
                     (151,27),(151,21),(145,17),(101,17),(83,19),(60,18),(52,11)],32,'iron','X')
    g.cyl((0,45,24),8,39,'steel','X',24)
    finish(g,2.4,3)
    g=G('Worn end and paper on lever',PIVOT,PRESS_YAW)
    for s in (-1,1):
        g.box((s*13,116,17),(2,55,1.8),'gunblue')
        g.cyl((s*20,45,24),4.7,1.6,'bronze','X',16)
    for y in [99,102,105,108]:
        g.box((0,y,17),(12,1.45,1.8),'iron')
    g.box((0,75,17.25),(30,16,.55),'bone',-.045)
    g.slab((0,0,17),[(-13,143),(-7,145),(-5,144),(0,145),(9,144),(12,143),(10,146),(-12,146)],.68,'steel')
    finish(g)

def clear_tape():
    g=G('Milky splicing tape',PRESS,PRESS_YAW)
    c=(0,86,29)
    g.cyl(c,23,25,'tape','X',56,11)
    g.cyl(c,11.1,26.4,'bone','X',32,7)
    g.cyl(c,7.2,58,'steel','X',22)
    g.cyl((26,86,29),9.2,5,'nickel','X',22)
    g.cyl((-29,86,29),7.2,7,'nickel','X',22)
    for s in (-1,1): g.cyl((s*15.6,86,29),10,5,'steel','X',20)
    g.done(.4,1)
    g=G('Tape thumbwheel',PRESS,PRESS_YAW)
    knurl(g,(-29,86,29),'X',8.9,6.5,32,'steel')
    screw(g,(29,86,29),4,'X')
    # tape over cutter and repair sample, slightly lifted after the joint
    path=[(81.3,51.5),(63,47.92),(41,43.6),(26,40.8),(17.5,39.99),(15,38.63),
          (-15,38.63),(-19,40.2),(-22,41.25),(-25,43.2),(-26.8,46.4),(-26.4,49),(-24.8,50)]
    ribbon(g,[((-12.5,y,z),(12.5,y,z)) for y,z in path],'cellophane')
    g.done()
    g=G('Two ends on the pins',PRESS,PRESS_YAW)
    # Two loose ends brought to a butt joint, pitch aligned with pins at n+1/2.
    for s,n in [(-1,28),(1,24)]:
        def end(l,w):
            over=max(l-82,0)
            return s*(l+.08),w,38.23-.012*over**2+(.037*w*sin(over*.056))
        strip(g,end,n*PITCH)
    g.done()

def punchings():
    g=G('Spent tape chads',PRESS,PRESS_YAW)
    for i in range(CHADS):
        x,y,z=[(31,55,.26),(32.8,56,.54),(33,51,.25),(31,56,.78),(30,58,.25),
                (35.2,56.2,.29),(-15,60,.31),(-12.5,63,.31),(-14,62,.6)][i]
        g.slab((x,y,z-.1),rounded(1.95,2.81,.41,2),.28,'tape' if i in (2,4,6) else 'cellophane','Z',rng.uniform(-1,1))
    g.done()

def splicer():
    bed()
    opened_head()
    clear_tape()
    punchings()

# Stroke letters in a six-by-ten cell, used at just a few millimetres high.
GLYPHS={
'0':('19495852501001060819',),
'1':('1829292100','0050'),
'2':('071939585643201050',),
'3':('09194957553424435241502001',),
'4':('4940','390454',),
'5':('59090605254553522001',),
'6':('4929070310405254351503',),
'7':('095920',),
'8':('253519092949575635031040525425',),
'9':('54241406193957533010',),
'R':('000929495856452505154050',),
'I':('0949','2920','0040'),
'D':('00093958524000',),
'Y':('092559','2520'),
'E':('59090050','0545'),
'S':('582908162544523001',),
"'":('3927',),
'.':('2120',),
'/':('5900',)
}
def line(g,pts,width,mat,project=lambda x,y:(x,y,0),jitter=0):
    """Ink or a tapered surface mark."""
    path=[]
    for j,(x,y) in enumerate(pts):
        v=pts[max(0,j-1)]
        u=pts[min(len(pts)-1,j+1)]
        a=atan2(u[1]-v[1],u[0]-v[0])+pi/2
        w=width*(rng.uniform(.37,.64) if jitter else .5)
        path.append([project(x+w*s*cos(a),y+w*s*sin(a)) for s in (-1,1)])
    ribbon(g,path,mat)
def write(g,txt,centre,h,mat='ink',weight=.115,hand=False,project=None):
    x,y,z=centre
    size=h/9
    if project is None:
        def project(a,c): return x-a,y-c,z
    for j,ch in enumerate(txt):
        dx=(j-.5*(len(txt)-1))*7-2.5
        dy=-4.5+(rng.uniform(-.52,.52) if hand else 0)
        skew=rng.uniform(.05,.24) if hand else 0
        for stroke in GLYPHS.get(ch,()):
            pts=[]
            for a,b0 in zip(stroke[0::2],stroke[1::2]):
                f=float(a)+dx+skew*float(b0)
                c=float(b0)+dy
                if hand:
                    f+=rng.uniform(-.14,.14)
                    c+=rng.uniform(-.14,.14)
                pts.append((size*f,size*c))
            line(g,pts,h*weight,mat,project,int(hand))

def paper_on_rule(g):
    """A very slight lift where the sheets lie across the 2 mm metal rule.
    Slice all layers, including the handwriting, along the same bend lines."""
    import bmesh
    ob=g.done()
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    a=g.az-GAUGE_TURN
    dx,dy=rot(g.c[0]-GAUGE[0],g.c[1]-GAUGE[1],-GAUGE_TURN)
    normal=Vector((sin(a),cos(a),0))
    # Local normal points away from the rule. Smooth return to the wood.
    for offset in (-4,0,4,9,14,20,27):
        p=normal*((28-dy+offset)*.001)
        bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                               plane_co=p,plane_no=normal,dist=.0000008)
    for v in bm.verts:
        d=dy+normal.dot(v.co)*1000-28
        t=max(0,min(1,(d+2)/29))
        v.co.z+=.00232*(1-t*t*(3-2*t))
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

def docket():
    # A discard from the gummed duplicate pad under the tie-on label.
    c=(35,234,.025)
    g=G('Carbon copy',c,-.048)
    edge=[(-76,-36),(75,-36),(76,-29),(76,34),(73,36),(-76,36)]
    g.slab((0,0,.15),edge,.31,'buff')
    for i in range(15):
        x=-72+10.2*i
        g.cyl((x,-32,.319),1.47,.021,'card','Z',10)
    for y,l in [(-26,1.2),(-24,.43),(-11,.66),(3,.54),(17,.61),(31,1.1)]:
        g.box((0,y,.337),(142,l,.028),'faint')
    for x in (-71,-47,23,71):
        g.box((x,2.5,.35),(.71,57,.032),'faint')
    write(g,'35',(48,-17,.37),6.25,'faint',.19)
    write(g,'II',(-60,24,.38),6.9,'faint',.19)
    # Creases left by the clip at the short edge.
    for x in (-73,-69,-64,-52):
        g.box((x,-.5,.4),(.36,69,.04),'stain')
    paper_on_rule(g)

def ticket_wear(g):
    rs=random.Random(SEED+193)
    # A grease thumbprint over the eyelet, clipped rule lines and old pencil checks.
    for i in range(21):
        a=rs.uniform(-1,1.1)
        r=rs.uniform(8.9,13.3)
        x,y=rot(r,0,a)
        w=rs.uniform(.21,1.12)
        g.slab((52+x,y,.479+i*.0009),[(0,-1.67*w),(w,-.17*w),(.57*w,1.51*w),(-.32*w,.7*w)],
               .022,'stain','Z',a)
    for z,m,x in [(.553,'stain',0),(.559,'mask',.85)]:
        line(g,[(-46+x,12),(-34+x,21),(-23+x,26),(-12+x,33.77)],.84,m,
             lambda x,y:(x,y,z),1)
    for i in range(2):
        line(g,[(-25,-15.+i),(-8,-14.6+i),(12,-13+i*1.3)],.79 if i else 1.12,
             'rust pencil',lambda x,y:(x,y,.648+i*.006),1)
    # Frayed area where an earlier knot cut the paper.
    g.cyl((52,0,.737),5.1,.112,'oxide','Z',25,4.1)
    g.cyl((52,0,.832),4.37,.105,'bronze','Z',25,3.04)

def rule_wear(c,a):
    # Broken varnish along the gauge's two bearing edges, worn into the printing.
    g=G("Scale edge abrasions",c,a)
    rs=random.Random(387)
    for centre,side,n in [(125,1,29),(-123,1,27),(12,-1,12),(-55,-1,9),(76,-1,16)]:
        for i in range(n):
            u=centre+rs.uniform(-19,24)
            height=rs.uniform(.33,2.82)
            w=rs.uniform(1.3,8.25)
            y=side*rs.uniform(23.8,26.05)
            if side<0 and u>67: y+=4
            pts=[(0,0),(.35*w,-.35*height),(.96*w,-height),(.69*w,.21*height),
                 (w,.35*height),(.41*w,.62*height)]
            g.slab((u,y,2.215+i*.0014),pts,.023,rs.choice(['patina','stain','steel','card']),'Z',rs.uniform(-.15,.19))
    for y in (-20,-17,6):
        line(g,[(-147,y),(-145,y+.25),(-128,y-1),(-99,y-1.6)],.57,'stain',lambda x,y:(x,y,2.292),1)
    # Oiled finger marks at the hanging end and discoloured hole.
    g.cyl((157,20,2.046),4.94,.11,'bruise','Z',24,3.14)
    g.cyl((157,20,2.114),3.77,.08,'nickel','Z',24,2.91)
    g.done()


def ruler():
    # 40 frames of 16 opposite 16 frames of 35. Silver left bare under black enamel.
    c=GAUGE
    ang=GAUGE_TURN
    rule_wear(c,ang)
    g=G('Double gauge',c,ang)
    outline=[(-163,-25),(-160,-28),(79,-28),(81,-25),(85,-22),(87,-25),(89,-24),(92,-28),
             (161,-28),(163,-26),(163,25),(160,28),(-158,28),(-163,24)]
    punch(g,(0,0,1),outline,[disc(157,20,2.8,20)],2,'aluminium')
    g.done(.47,1)
    g=G('Foot in frames',c,ang)
    g.slab((0,0,2.02),[(-154,-27),(78,-27),(85,-21.3),(94,-27),(154,-27),
                      (154,27),(-154,27)],.13,'ink')
    # Alternate ends measure from opposite directions.
    for count,pitch,y,span,w in [(16,4*PITCH,8.7,24,5.1),(40,7.62,-16.8,11.6,3.2)]:
        for j in range(count):
            x=(count/2-.5-j)*pitch
            damaged=count==40 and j in (8,9)
            g.slab((x,y+(1.51 if damaged else 0),2.117),
                   rounded(pitch-1.3,span-(3.02 if damaged else 0),1.5 if count==16 else .6,2),
                   .07,'stain' if damaged else 'bone')
            if count==16:
                g.cyl((x,y-6.4,2.18),4.82,.04,'ink','Z',16)
                write(g,str(j+1),(x,y-6.4,2.22),w,'aluminium',.145)
                write(g,str(count-j),(x,y+6,2.20),4.4,'ink',.14)
            else:
                write(g,str(j+1),(x,y,2.22),w,'ink',.16)
            if count==40 and j in (8,9): continue
            for s in (-1,1):
                for sub in range(4 if count==16 else 1):
                    t=2.25 if count==16 else 1.15
                    xc=x+(1.5-sub)*PITCH if count==16 else x
                    g.box((xc,y+s*(span/2+2.8),2.114),(t*.78,t,.07),'cream')
    g.slab((0,0,2.15),[(77,-26),(85,-21.8),(93,-26),(85,-19.5)],.10,'nickel')
    g.done()

def tape_roll():
    c=COBALT
    a=.89
    g=G('Cobalt roll',c,a)
    g.cyl((0,0,11.85),46,23.8,'blue','Z',80,30.6)
    g.cyl((0,0,12),30.8,24.1,'bone','Z',64,28.3)
    g.done(.66,2)
    g=G('Core and loose tail',c,a)
    for j,w,m in [(31.4,.54,'tape edge'),(33.3,.41,'deep blue'),(34.1,.38,'tape edge'),
                  (38.4,.55,'deep blue'),(39.3,.28,'deep blue'),(43.5,1.21,'tape edge'),(45,.43,'deep blue')]:
        g.cyl((0,0,23.79),j,.065,m,'Z',82,j-w)
    # Dust on the end grain concentrates near the outside of the roll.
    rs=random.Random(18204)
    for i in range(66):
        t=rs.uniform(-1.7,1.4)
        r=rs.uniform(33,44.4)
        u=rs.uniform(.31,1.04)
        g.slab((*rot(r,0,t),23.88+i*.001),[(0,0),(u*.2,-u),(u,.3*u),(0,2.1*u)],
               .08,rs.choice(['tape edge','tape edge','bruise','deep blue']),'Z',t)
    ribbon(g,[[(*rot(28.25,0,-1.1+k*.081),z) for z in (.45,23.6)] for k in range(8)],'cream')
    ribbon(g,[[(*rot(28.17,0,-2.1+k*.085),z) for z in (6.2,7.9)] for k in range(20)],'card')
    g.done()
    # Adhesive folded back against itself, diagonal tear and doubled-over pull tab.
    g=G('Dog eared tape',c,a)
    end=[0,-2,1.4,0,-1.2,.8,-1,.7,-1,-.7,.4,1,2.2,3.5,1.1,.7]
    # Peel away tangentially. Follow the sheet normal through the last curl
    # so that the adhesive stays on the inside as the torn edge doubles back.
    path=catmull([(-1,45.90,0),(9,45.05,0),(19,42.27,0),(30,37.16,.18),
                  (41,31.6,.20),(53,26.7,.18),(64,26.6,.61),(70,31.8,1.8),
                  (71.3,40.5,3.74),(68,47,5.4)],6)
    def edge(t,j,w):
        h=j/(len(end)-1)
        k=round((len(path)-1)*t)
        pos=Vector(path[k])
        tangent=Vector(path[min(k+1,len(path)-1)])-Vector(path[max(0,k-1)])
        axis=tangent.normalized()
        side=Vector((-axis.y,axis.x,0)).normalized()
        up=axis.cross(side)
        torn=max(0,(t-.82)/.18)**3*end[j]
        roll=.17*t*t
        p=pos+side*(w+23.48*h*sin(roll))+up*(.13+23.48*h*cos(roll))+axis*torn
        return tuple(p)
    segments=len(path)-1
    for j in range(len(end)-1):
        for w,m in ((-.08,'tape back'),(.14,'blue')):
            ribbon(g,[(edge(k/segments,j,w),edge(k/segments,j+1,w)) for k in range(segments+1)],m)
        ribbon(g,[(edge(1,i,-.08),edge(1,i,.14)) for i in (j,j+1)],'tape edge')
    for j in (0,len(end)-1):
        ribbon(g,[(edge(k/segments,j,-.08),edge(k/segments,j,.14)) for k in range(segments+1)],'tape edge')
    g.done()


def grease_pencil():
    g=G('China marker',MARKER,MARKER_TURN)
    g.turn((0,0,0),[(0,-80),(1,-80),(2.6,-75),(4.9,-66),(5.15,-64),
                        (5.15,62),(4.9,63),(0,63)],'cream','X',20)
    g.turn((0,0,0),[(0,-69),(4.32,-69),(5.2,-64),(5.2,59),(0,59)],'cherry','X',24)
    for x in (45,46.4,54,58):
        g.cyl((x,0,0),5.31,.65,'bone','X',22)
    g.cyl((63.15,0,0),2.1,.45,'knob','X',20)
    g.cyl((-78,0,0),2.2,4,'cream','X',18)
    g.done()
    g=G('Pull thread',MARKER,MARKER_TURN)
    # Narrow pull string for exposing the soft wax core.
    ribbon(g,[[(x,y+a,z) for a in (-.5,.5)] for x,y,z in [
           (-64,2.4,4.3),(-59,2.5,5.0),(-54,3.1,5.7),(-48,4.5,4.7),
           (-42,6.3,1),(-37,9,-2),(-31,9.8,-4.95),(-26,8,-4.92)]],'cream')
    g.done()

def catmull(points,res=5):
    """Smooth a short hand measured stroke without cutting corners off the ends."""
    v=[Vector(p) for p in points]
    ext=[v[0]]+v+[v[-1]]
    out=[]
    for a,b,c,d in zip(ext,ext[1:],ext[2:],ext[3:]):
        for i in range(res):
            t=i/res
            p=.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3)
            out.append(tuple(p))
    return out+[tuple(points[-1])]

def cord(g,points,r,m,n=8):
    p=[Vector(v) for v in catmull(points)]
    start=len(g.v)
    up=Vector((0,0,1))
    for i,q in enumerate(p):
        tangent=(p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
        u=tangent.cross(up).normalized()
        up=u.cross(tangent).normalized()
        for j in range(n):
            a=tau*j/n
            g.v.append(tuple(q+r*(up*cos(a)+u*sin(a))))
    for i in range(len(p)-1):
        for j in range(n):
            a=start+n*i+j
            b=start+n*i+(j+1)%n
            g.face((a,b,b+n,a+n),m,True)
    g.face(tuple(reversed(range(start,start+n))),m)
    g.face(tuple(range(len(g.v)-n,len(g.v))),m)

def hand_five(g):
    # Repeated pencil passes, quick backswept top stroke on the 5.
    strokes=[
       [(-17,-12),(-16.2,-9),(-15,-3),(-13.9,2),(-13,8),(-12.7,10.3)],
       [(-16.3,9.5),(-11.8,11.5),(-5,12.9),(.2,11.1),(.9,8.4),(-1.8,4.4),(-8,1),(-13,.6),
        (-11.2,-.45),(-6,-5),(0,-12.1),(3,-13.6)],
       [(11.2,12.6),(9.6,7.7),(7.2,.9),(8.1,1.2),(13.5,3.2),(18.4,2.7),(20.4,-.47),
        (19.3,-6),(16.1,-9.3),(11.5,-11.8),(7.6,-11.6),(5.2,-9.7)],
       [(10,10.7),(14,11.2),(20,12.8),(24,14)]]
    def point(x,y): return -x-5,-y,.609
    for j,stroke in enumerate(strokes):
        q=catmull(stroke,4)
        line(g,q,1.75 if j!=1 else 1.45,'ink',point,1)
        line(g,q[3:-1],.52,'graphite',lambda x,y:(-x-4.2,-y+.09,.633),1)

def ties(c,a):
    # Short, previously cut cotton strings on the return tag.
    g=G('Cotton tie',c,a)
    cord(g,[(51,1,.38),(51,1,2.8),(52,-2,3.5),(54,-1,1.8),(53,1,1.3),
            (55,2,1.52),(57,0,1.9),(63,-3,2.1),(75,-6,1.22),
            (87,-7,.52),(99,-5,.27),(105,-8,.23),(114,-18,.23),(120,-21,.24)],.66,'bone')
    cord(g,[(53,0,.3),(53,0,2.4),(52,2,2.6),(56,3,2.1),(63,1,1.8),(77,1,.66),
            (85,4,.27),(95,13,.16),(103,14,.18)],.6,'string')
    g.done()

def ticket():
    c=TAG
    a=.365
    g=G('Reel five tag',c,a)
    # Flat central stock, clipped ends. Keep the curl out of the big flat triangulated face.
    outline=[(-48,-33),(19,-34),(52,-34),(68,-18),(68,18),(52,34),(-48,34)]
    punch(g,(0,0,.22),outline,[disc(52,0,3,20)],.49,'tag')
    g.cyl((52,0,.51),8.8,.18,'card','Z',24,3.1)
    g.cyl((52,0,.625),4.65,.2,'bone','Z',24,3.1)
    g.box((-9,16,.512),(87,.43,.04),'bone')
    g.box((-9,-17,.512),(87,.44,.04),'bone')
    write(g,"DYER'S",(-7,-24,.61),7.6,'graphite',.104,True)
    hand_five(g)
    write(g,"II 10.06",(-8,24,.62),7.4,'graphite',.117,True)
    torn=[(-67,-33),(-66,-27),(-65,-21),(-67,-6),(-68,7),(-66,8),(-67,11),(-66,13),(-67,16),(-65,28),(-67,34)]
    def point(j,k,side):
        x,y=torn[j]
        u=k/6
        return -48+u*(x+48),y,.22+.241*side+u*u*(6.2+4.5*sin(y*.046))
    for s in (-1,1):
        for j in range(len(torn)-1):
            ribbon(g,[(point(j,k,s),point(j+1,k,s)) for k in range(7)],'tag')
    ribbon(g,[(point(j,6,-1),point(j,6,1)) for j in range(len(torn))],'tag')
    for j in (0,-1): ribbon(g,[(point(j,k,-1),point(j,k,1)) for k in range(7)],'tag')
    ticket_wear(g)
    paper_on_rule(g)
    ties(c,a)

def oil_can():
    c=(-140,84,0)
    g=G("Spout oiler",c,.37)
    g.turn((0,0,0),[(0,1),(39,1),(44,5),(44,9),(43,15),(40,24),(35,33),
                    (27,41),(16,47),(13,52),(0,52)],'oxide','Z',52)
    g.turn((0,0,0),[(0,0),(43,0),(45,1),(45,4),(44,5),(0,5)],'steel','Z',52)
    g.cyl((0,0,52),14,4,'bronze','Z',32)
    g.cyl((0,0,59),10,8,'steel','Z',24)
    knurl(g,(0,0,56),'Z',13.5,5)
    g.turn((0,0,0),[(0,59),(8,59),(6,68),(5,71),(2,177),(0,177)],'bronze','Z',22)
    g.cyl((0,0,176),2.72,8,'steel','Z',18,1.43)
    g.done()

def broken_ring(g,c,r,width,m,runs):
    x,y,z=c
    for a,d in runs:
        points=[]
        for i in range(int(22*(d-a))+1):
            t=a+i/22
            q=r+rng.uniform(-.32,.32)
            w=width*(.7+.14*sin(5*t)+rng.uniform(-.27,.27))
            points.append([(x+(q+s*w)*cos(t),y+(q+s*w)*sin(t),z) for s in (-1,1)])
        ribbon(g,points,m)

def inspection_plate():
    # Unlit milk glass inset in a paint-worn shallow tray.
    c=(-751,260,PAD_Z)
    a=.022
    g=G("Inspection tray",c,a)
    g.slab((0,0,7),rounded(282,122,7),14,'gunblue')
    g.slab((0,0,14),rounded(276,116,6),2.3,'steel')
    g.slab((0,0,15.2),rounded(262,102,3),3,'opal')
    for x in (-137,137): g.cyl((x,1,14.1),2.5,1.5,'gunblue','Z',12)
    g.box((141.3,-28,7),(5,19,7),'iron')
    g.done(.72,2)
    g=G("Set rings and old glue",c,a)
    broken_ring(g,(-81,-11,16.77),33,1.22,'stain',[(.1,1.4),(1.52,2.1),(3.5,5.9)])
    broken_ring(g,(-81,-11,16.78),31,.47,'stain',[(.32,1.42),(3.61,4.19)])
    for _ in range(21):
        x,y=(rng.uniform(-114,-80),rng.uniform(-44,-31))
        r=rng.uniform(.3,1.7)
        g.cyl((x,y,16.815),r,.075,'stain','Z',9)
    g.slab((0,0,16.79),[(43,-47),(72,-43),(69,-38),(64,-37),(53,-39),(49,-36),(42,-38)],
           .12,'stain')
    g.done()

def cue_punch():
    c=(-928,371,PAD_Z)
    a=.117
    g=G("Four-bore cue punch",c,a)
    g.slab((0,0,4),rounded(103,68,8),8,'gunblue')
    g.box((0,-27,12.5),(99,12,14),'iron')
    g.slab((0,-13,17),rounded(100,39,5),7,'iron')
    g.slab((0,19,8.5),rounded(61,21,3),1.5,'iron')
    for x in (-39,39): g.cyl((x,18,8.31),5,.8,'steel','Z',16)
    g.done(.38,1)
    g=G("Cue sockets",c,a)
    for x in (-39,39): screw(g,(x,18,9.1),3.9)
    for x in (-38,-13,13,38):
        g.turn((x,-6,20),[(3.6,-1),(7.9,-1),(6.8,6),(5.6,7),(3.6,7)],'gunblue','Z',20)
        g.cyl((x,-6,27.2),5.4,.58,'steel','Z',20,3.7)
        g.cyl((x,-6,20.63),3.77,.24,'under','Z',20)
    g.turn((0,-21,20),[(0,-1),(7,-1),(7,5),(5,7),(5,29),(5.6,30),
                         (6,33),(5,36),(0,36)],'bronze','Z',20)
    g.cyl((0,-21,44),5.2,1,'steel','Z',20)
    knurl(g,(0,-21,52),'Z',6.8,6)
    g.box((0,19,9.3),(42,11,.45),'gunblue')
    write(g,'35',(0,19,9.65),6,'steel',.19)
    g.done()

def shears():
    # Open just a few degrees, overlapping at the pivot.
    c=(-546,509,PAD_Z)
    a=.306
    shear_finish(c,a)
    g=G('Shears',c,a)
    for s in (-1,1):
        d=2.6+s*.92
        x,y=54,s*21
        outline=[(x+22.5*cos(i*tau/38),y+17*sin(i*tau/38)) for i in range(38)]
        hole=[(x+17.2*cos(i*tau/38),y+12.2*sin(i*tau/38)) for i in range(38)]
        punch(g,(0,0,2.74),outline,[hole],5.42,'iron')
        g.slab((0,0,d),[(s0,t*s) for s0,t in [(-88,-15),(-87,-12),(-14,2),(2,6),(22,11),
                   (31,17),(34,24),(37.1,18),(33,10),(9,-2),(3,-4),(-12,-6),(-83,-16)]],1.84,'steel')
    g.cyl((0,0,4.55),6,.7,'nickel','Z',22)
    g.done(.49,1)
    g=G("Sheared edges",c,a)
    screw(g,(0,0,5.05),4)
    for s in (-1,1):
        g.slab((0,0,3.55+s*.92),[(-85,-14*s),(-15,1.5*s),(-10,.42*s),(-71,-13*s)],.11,'nickel')
    g.done()

def wall_tests():
    """Outtakes held at both ends. Bow follows slack between the strips of masking tape."""
    for i in range(STRIP_TESTS):
        h=(12,15)[i]*4*PITCH
        x,z=(-699+87*i,604-20*i)
        a=(-.009,.047)[i]
        g=G('Density test %d'%i,(x,0,z))
        def path(t,w):
            u,v=rot(w,t-h/2,a)
            return u,1.9+(6+3*i)*sin(pi*t/h)**2,v
        strip(g,path,h,stock='film' if i else 'frame')
        for s in (-1,1):
            d,l=rot(0,h*.5*s,a)
            # overlapped, torn masking tape
            poly=[(-35,-9),(33,-9),(32,-7),(34,-3),(32,-1),(33,5),(31,8),
                  (-36,8),(-34,6),(-35,2),(-33,-1),(-36,-5)]
            ang=(-.143,.062,.171,-.063)[2*i+int(s>0)]
            g.slab((d,1.06,l),poly,2.12,'mask','F',ang)
        g.done()

def offcuts():
    # Three short, discarded tests next to the jaws. Curl toward the emulsion.
    for i,(x,y,h,a) in enumerate([(-949,451,95,-.153),(-915,524,148,.25),(-537,368,76,-.44)][:OFFCUTS]):
        c=(x,y,PAD_Z+.19)
        g=G("Cuttings %d"%i,c,a)
        def path(l,w):
            u=l-h/2
            d=max(0,abs(u)-h*(.087 if i==0 and u>0 else .24))
            r=23+i*16+(14 if u<0 else 0)
            x=u+math.copysign(r*sin(d/r)-d,u)
            y=w
            z=r*(1-cos(d/r))*(1+.004*w)
            return (x,y,z)
        strip(g,path,h,phase=(0,1,1)[i])
        if i==0:
            g.materials=[{'edge':'clear base','printA':'faded','silvertrack':'track'}.get(m,m) for m in g.materials]
            # Grease-pencil slash on the dark emulsion before the damaged frame.
            ribbon(g,[[shift(path(51+t*9+u,-13+t*26),(0,0,.09)) for u in (-1,1)]
                      for t in (0,.17,.38,.5,.71,.9,1)],'stain')
        g.done()

def coiled_trim():
    """A rejected section cut away at the press. Edge down with residual curl,
    one free end springing away toward the front of the bench."""
    g=G('Loose workprint',(-146,427,0),-.16)
    length=17*4*PITCH
    # A spiral opening out into a length with much less set. Parameter by
    # arc length so the holes keep their pitch even at the tight inner turn.
    n=round(length*2)
    step=length/n
    def bend(draft):
        ang=1.36
        x,y=rot(37,0,ang)
        pts=[]
        for j in range(n+1):
            d=j*step
            r=37+.095*d+.034*max(0,d-239)**2
            # The portion standing on the bench stays put. Only the outer
            # arc unbends in the gust. Integrate its tangent to retain length.
            phi=ang-draft*.241*(max(0,d-181)/(length-181))**1.25
            pts.append((x,y,phi))
            x-=sin(phi+.5*step/r)*step
            y+=cos(phi+.5*step/r)*step
            ang+=step/r
        def point(d,w):
            j=min(int(d/step),n-1)
            t=d/step-j
            x,y,a=(v*(1-t)+u*t for v,u in zip(pts[j],pts[j+1]))
            u=max(0,(d-236)/(length-236))
            h=w+W/2
            lean=.047*cos(a*2-.9)-(.627-.179*draft)*math.exp(-((d-233)/55)**2)+.19*u*u
            rise=.19*(1-cos(3*a))**2+(2.4+6.1*draft)*u**3
            return (x+h*sin(lean)*cos(a),y+h*sin(lean)*sin(a),h*cos(lean)+rise+.03)
        def normal(d,w):
            tangent=Vector(point(d+.025,w))-Vector(point(d-.025,w))
            across=Vector(point(d,w+1))-Vector(point(d,w-1))
            return tangent.cross(across).normalized()
        return point,normal
    point,normal=bend(0)
    uv=[]
    def record(d,w):
        uv.append((d,w))
        return point(d,w)
    strip(g,record,length)
    g.materials=[{'edge':'clear base','printB':'fogged','printC':'faded',
        'silvertrack':'track','printA':'print brown'}.get(k,k) for k in g.materials]
    g.smooth=[True]*len(g.f)
    ob=g.done()
    ob.data.normals_split_custom_set_from_vertices([normal(*v) for v in uv])
    # Thin glints along a cut edge, including the blunt unspliced end.
    g=G('Workprint cut edges',g.c,g.az)
    edges=[]
    def cut(d,w,s):
        edges.append((d,w,s))
        return tuple(Vector(point(d,w))+normal(d,w)*s*.087)
    for w in (-W/2,W/2):
        ribbon(g,[[cut(d,w,s) for s in (-1,1)]
                  for d in (j*step*2 for j in range(n//2+1))],'clear base')
    for d in (0,length):
        ribbon(g,[[cut(d,w,s) for s in (-1,1)]
                  for w in (-W/2,W/2)],'clear base')
    edge_obj=g.done()
    # Slight delayed response to the extractor draught at the stair door.
    # Both the print and its cut edge share this deformation, baked as keys.
    gust,dirn=bend(1)
    for obj,params in [(ob,uv),(edge_obj,edges)]:
        obj.shape_key_add(name='BENCH_Still',from_mix=False)
        key=obj.shape_key_add(name='BENCH_Draught',from_mix=False)
        keys=obj.data.shape_keys
        keys.name=obj.name+' motion'
        for vertex,(d,w,*rim) in zip(key.data,params):
            v=Vector(gust(d,w))
            if rim: v+=dirn(d,w)*rim[0]*.087
            vertex.co=.001*v
        for frame,amount in [(-13,.14),(12,.04),(31,.26),(38,.19),(51,.59),(60,.48),
                             (69,.92),(76,.73),(84,1),(97,.34),(105,.48),(119,.08),
                             (129,.25),(139,.12),(158,.19),(181,.13),(220,.15)]:
            key.value=amount
            key.keyframe_insert('value',frame=frame)
        keys.animation_data.action.name=obj.name+' in draught'
        b.story(keys)


def rubbed_casting():
    """Cap screws and scuffed paint on the exposed narrow side of the near iron."""
    g=G('Foot of number two',WINDERS[1])
    rand=random.Random(1906)
    for y in (49,127):
        # Tarnish around the bolt, a little of the original washer still bright.
        g.cyl((61,y,-230.85),10.55,.34,'steel','Z',24,8.05)
        g.cyl((61,y,-222.97),4.35,.17,'patina','Z',16)
        g.box((61,y,-222.84),(7.7,1.8,.2),'under',rand.uniform(0,3))
    # Isolated primer breaks, most on the side where the gear handle is grasped.
    for j in range(34):
        y=rand.uniform(77,94)
        z=rand.uniform(-217,-182) if j<18 else rand.uniform(-209,-189)
        if -197<z and abs(y-86)>6:continue
        u=rand.uniform(.4,2.5)
        g.slab((33.51,y,z),[(-.72*u,.5*u),(-.39*u,1.55*u),(.63*u,.6*u),
               (.37*u,-.2*u),(-.51*u,-1.44*u)],.08,
               rand.choice(['tar','rubbed','patina','steel','gunblue']),'X',rand.uniform(-.7,.7))
    g.done()
    g=G('Folded adhesive on rim',WINDERS[1])
    # Small folded piece of the old balance marker remaining on one flange.
    for side,t,h in [(1,-.44,29),(-1,-.57,13)]:
        def p(t,y,r): return r*cos(t),side*y,r*sin(t)
        path=[]
        for y,rr in [(24.74,R-13),(24.65,R-3.2),(24.51,R-1.35),
                     (23.96,R-.28),(22.95,R+.24),(18.9,R+.31)]:
            path.append([p(t+u*h*.5/R+rand.uniform(-.005,.006),y,rr) for u in (-1,1)])
        ribbon(g,path,'cream' if side==1 else 'mask')
    g.done()


def salvage_plate():
    # A used rewind stand still has its narrow brass inventory plate on the
    # casting rib. Only the edge and two pin heads are clean where hands reach.
    g=G('Inventory plate',WINDERS[1])
    g.slab((34.1,86,-155),pill(0,-17,0,17,10.6,10.6,7),1.43,'patina','X')
    g.slab((34.92,86,-155),pill(0,-17,0,17,9.52,9.52,7),.29,'old brass','X')
    g.slab((35.1,86,-155),rounded(15.5,31,1.61,3),.21,'gunblue','X')
    for z in (-176,-134):
        g.turn((35,86,z),[(0,-.22),(3.6,-.22),(3.5,.57),(2.7,1.52),
               (1.53,1.94),(0,1.94)],'bronze','X',14)
    for z in (-167,-164,-145):
        g.box((35.24,86,z),(.13,12,.83),'old brass')
    write(g,'II',(0,0,0),10,'stain',.21,False,lambda x,y:(35.29,86-x,-154+y))
    g.done()
    # Chipped enamel exposes the thin shoe on the thumb side of the foot.
    g=G('Footplate rub',WINDERS[1])
    rs=random.Random(SEED+395)
    for j in range(28):
        y=rs.uniform(49,117)
        w=rs.uniform(1,7.6)
        x=rs.uniform(73.6,76.5)
        g.slab((x,y,-232.98+j*.001),[(-1,-w),(.6,-.24*w),(.83,.91*w),
               (-.32,.5*w),(-.99,.38*w)],.058,rs.choice(['steel','patina','bruise','aluminium']))
    g.done()

def shear_finish(c,a):
    g=G('Worn enamel on the shears',c,a)
    rs=random.Random(145)
    for s in (-1,1):
        for k in range(19):
            t=rs.choice((rs.uniform(-.6,.4),rs.uniform(1.6,2.7),rs.uniform(4.2,5.5)))
            length=rs.uniform(.061,.41)
            r=rs.uniform(-1.15,1.39)
            path=[]
            for j in range(4):
                angle=t+length*j/3
                w=rs.uniform(.44,1.04)
                path.append([(54+(19.9+r+i*w)*cos(angle),
                    21*s+(14.47+r+i*w)*sin(angle),5.487+k*.003) for i in (-1,1)])
            ribbon(g,path,rs.choice(['steel','gunblue','iron','patina']))
    g.cyl((0,0,5.06),5.81,.52,'old brass','Z',24,3.84)
    g.done()


def jar_cap():
    """A lid, upside down. The washers are felts and shims from old rewinds.
    Dimensions of individual pieces measured from the inside of the lid."""
    c=(-29,90,.01)
    g=G('Spares in a lid',c,-.51)
    g.turn((0,0,0),[(0,.9),(31,.9),(33,0),(35.5,0),(36.7,.36),(37.1,1.4),
                    (37.1,10),(37.55,10.6),(37.55,11.6),(37.1,12.1),
                    (36.4,12.1),(35.9,11.55),(35.9,1.6),(33,1.6),(32,2),(0,2)],'patina','Z',60)
    g.cyl((0,0,2.13),32.3,.32,'card','Z',52)
    g.cyl((0,0,11.87),37.47,.49,'steel','Z',56,36.12)
    g.cyl((0,0,5.6),37.23,6.65,'green','Z',56,36.7)
    for j in range(50):
        a=tau*j/50
        g.box((*rot(37.16,0,a),5.61),(.53,1.33,5),'patina' if j%13 else 'steel',a)
    g.done()
    g=G('Loose shims and spacers',c,-.51)
    for x,y,ri,r,h,z,m in [(-12,-13,6.9,14,2.3,2.3,'leather'),(-12,-13,7.7,12,.81,4.59,'steel'),
                           (-7,-11,6.3,11.9,1.4,5.39,'bronze'),(17,1,5.1,11.2,1.4,2.28,'gunblue'),
                           (17.5,3,5.6,10.6,1.31,3.65,'nickel')]:
        g.turn((x,y,z),[(ri,0),(r-.4,0),(r,.36),(r,h-.27),(r-.35,h),
                        (ri+.27,h),(ri,h-.32)],m,'Z',21)
    for x,y,r,m,z in [(12,-18,7,'patina',2.3),(-23.4,5.5,8.48,'bronze',2.3),(19,18,7.23,'steel',2.3)]:
        punch(g,(x,y,z+3.5),disc(0,0,r,6),[disc(0,0,r*.5,13)],7,m)
        g.cyl((x,y,z+7),r*.68,.24,'gunblue','Z',13,r*.5)
    g.done()
    def machine_screw(x,y,a,length,z,mat):
        # The screw leans from the wider head to the end of the thread.
        g=G('Slotted spare',c,-.51)
        g.cyl((0,0,0),2.67,length,mat,'X',12)
        for j in range(int(length*.6)):
            g.cyl((length/2-.6-j,0,0),3.16,.56,'steel','X',11)
        g.turn((0,0,0),[(0,-length/2-3.3),(3,-length/2-3.3),(5.1,-length/2-2.45),
              (5.62,-length/2-1.34),(5.62,-length/2),(0,-length/2)],mat,'X',19)
        g.box((-length/2-3.27,0,0),(.19,8.49,1.41),'under',.741,'X')
        for j,(u,v,w) in enumerate(g.v):
            p,q=rot(u,w,-atan2(2.4,length))
            g.v[j]=shift((x,y,z+4.39),(*rot(p,v,a),q))
        g.done()
    machine_screw(-.5,11.7,.19,14,2.3,'steel')
    machine_screw(-3,23,-.165,16,2.3,'bronze')
    machine_screw(41,-28,1.4,21,0,'gunblue')
    g=G('Spare retaining clip',c,-.51)
    cord(g,[(27,-34,.89),(20,-38,.81),(8,-42,.85),(4,-44,1),(5,-49,1),
            (10,-49,.92),(10,-45,.89),(8,-42,.81),(17,-38,.79),(21,-35,.87)],.82,'bronze',6)
    g.done()

def cement_pot():
    c=(-254,115,.012)
    g=G('Old cement',c,.19)
    # Deep amber glass. Old contents and dried cement seen only as colour.
    g.turn((0,0,0),[(0,1.1),(17,1.1),(18.5,0),(21,0),(23,.77),(24,3),
          (24,52),(23.7,56),(23,58),(20.8,61),(15,63.5),(13.5,65.2),(13,74),
          (11,76),(0,76)],'amber','Z',40)
    g.cyl((0,0,70.5),14.7,3,'bruise','Z',42)
    g.turn((0,0,0),[(0,71),(16,71),(16.9,72),(16.9,86),(16.3,87.9),(14,88.71),
              (13,87.7),(0,87.7)],'iron','Z',42)
    knurl(g,(0,0,80),'Z',17.53,12,52,'gunblue')
    g.cyl((0,0,87.9),9.6,.4,'tar','Z',36)
    for low,high,r,m in [(12,48,24.22,'buff'),(16.5,19,24.32,'oxide'),(41,42.3,24.32,'oxide')]:
        path=[]
        for j in range(41):
            t=-1.35+j*.088
            path.append([(*rot(r,0,t),v+.71*sin(t*3)+max(0,j-37)*.92) for v in (low,high)])
        ribbon(g,path,m)
    for i in range(6):
        ribbon(g,[[(*rot(24.33,0,-.68+j*.073),27-i*1.43+w) for w in (0,.63)]
                  for j in range(17-i%3)],'faint')
    # Small hand-cut line and dark faded type under an old streak on the label.
    for j in range(12):
        if j in (3,4,6,9): continue
        ribbon(g,[[(*rot(24.37,0,-.74+j*.118+t),w) for w in (33,37.2)] for t in (0,.094)],'ink')
    for j in range(3):
        t0=-.2+.16*j
        ribbon(g,[[(*rot(r,0,t0+u*.046+.038*sin(z)),z) for u in (-1,1)] for r,z in
                     [(14.1,68),(15.4,63.74),(21.33,61.24),(24.2,56),(24.6,47),
                      (24.7,39-3*j),(24.71,37-3*j)]],'stain')
    g.done()

def repair_scraps():
    # Card sleeve behind the trim with a backed single-edge blade slipped inside.
    c=(-316,512,.07)
    g=G('Blade and sleeve',c,.466)
    g.slab((0,0,.23),[(-34,-16),(22,-16),(27,-12),(27,17),(-34,17)],.44,'buff')
    g.slab((7,0,.67),[(-21,-10),(21,-10),(21,7),(18,10),(-18,10),(-21,7)],.32,'steel')
    g.box((8,9.31,1.15),(38,3.34,1.49),'gunblue')
    g.box((10,-9.33,.84),(36,1.29,.16),'nickel')
    g.cyl((18,0,.85),1.85,.08,'tar','Z',12)
    g.slab((-18,0,1.98),[(-16,-16),(17,-16),(22,-11),(21,16),(-16,17)],.39,'stain')
    g.box((-18,12,2.24),(32,1.7,.16),'oxide')
    g.box((-18,9.41,2.24),(32,.65,.16),'oxide')
    g.box((-30,.06,1.1),(7,32,1.8),'card')
    g.done()
    # Short, loose rejects from the cut. One at the tear, the second a
    # one-frame test. Angle the nipped corners of the adhesive patches.
    for i,(x,y,z,a,length) in enumerate([(-36,463,.108,1.17,76),(-58,388,.12,-.40,19),
                                         (-386,463,.1,-.75,19)]):
        g=G('Clipped test %d'%i,(x,y,z),a)
        def path(l,w):
            d=max(0,l-length*.43)
            if i: d=max(0,l-length*.1)
            r=52+13*i
            return l-d+r*sin(d/r)-length*.5,w,r*(1-cos(d/r))*(1+.0042*w)
        strip(g,path,length)
        if not i:
            ribbon(g,[[path(32+u,w) for w in (-13,13)] for u in (-2,2)],'cellophane')
        g.done()
    # Backing paper and bits of punched tape collect in catches, not in rows.
    g=G('Trimmings by scissors')
    rs=random.Random(SEED+977)
    for i,(x,y,span,a) in enumerate([(-439,475,34,.77),(-435,512,21,.58),
                                   (-210,349,23,-.22),(-24,407,20,-.62)]):
        w=rs.uniform(7,12)
        r=rs.uniform(7,15)
        path=[]
        for k in range(16):
            d=k*span/15
            u=max(0,d-.42*span)
            px=d-u+r*sin(u/r)-span*.5
            pz=r*(1-cos(u/r))
            path.append([(x+q,y+t,.148+pz*(1+s*.096)) for s in (-1,1)
                       for q,t in [rot(px,w*s/2,a)]])
        ribbon(g,path,'tape back' if i==2 else 'stain' if i else 'bone')
    for cx,cy,n in [(-468,527,4),(-457,490,3),(-66,421,6),(-205,354,2)]:
        for i in range(n):
            dx,dy=rs.uniform(-8,8),rs.uniform(-7,7)
            x,y=cx+dx,cy+dy
            h=PAD_Z if x< -461 else 0
            g.slab((x,y,h+.179+i*.005),rounded(2.08,3.02,.51,1),.32,
                   rs.choice(['buff','bone','card']),'Z',rs.uniform(-2,2))
    g.done()


def tools():
    ruler()
    tape_roll()
    grease_pencil()
    docket()
    ticket()
    oil_can()
    inspection_plate()
    cue_punch()
    shears()
    wall_tests()
    offcuts()
    knife_marks()
    jar_cap()
    cement_pot()
    repair_scraps()
    coiled_trim()
    rubbed_casting()
    salvage_plate()

def build():
    global col
    rng.seed(SEED)
    col=bpy.data.collections.new("BENCH")
    bpy.context.scene.collection.children.link(col)
    finishes()
    use_marks()
    tabletop()
    cabinets()
    for i in range(len(WINDERS)):
        spool(i)
        winder(i)
    span()
    splicer()
    tools()
