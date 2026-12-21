"""North Spur 17 | DC distribution and diversity receiver.
Dimensions below are shop millimetres, x across, z above the 1 m line,
h forward from the rack face. h=75 is the limit. Profiles run from
the rear outside edge toward the viewer then in toward the centre.

meter(), pilots() and patchfield() are the close-up. upper() is the rest
of the stack. panel_masks() projects the packed soil map over the lower
three panels. Geometry accumulates in B until flush() emits one object.
Use text() before batch_type(), which bakes the lettering at build time.
Nothing needs dependencies or callbacks at playback.
"""
import bpy, base, random
from mathutils import Vector
from math import pi, sin, cos, radians, sqrt, exp
from collections import defaultdict

SEED=171948
LO,HI=[1000*x for x in base.RACK_X]
CX=(LO+HI)/2
F=base.RACK_Y
Z0,Z1=[1000*z-1000 for z in base.RACK_Z]
MX,MZ,MH=base.METER[0]*1000,base.METER[2]*1000-1000,(F-base.METER[1])*1000
EX,EZ,EH=base.LED_FIELD[0]*1000,base.LED_FIELD[2]*1000-1000,(F-base.LED_FIELD[1])*1000
R=base.DIAL_D*500
UNITS=(Z0,134,351,433,562,671,784,883,1008,1130,1232,Z1)
PANEL_MATS=('slate','sage','graphite','tin','sage','slate','iron','tin','smoke','sage','graphite')
JEWELS=(4,6)
YELLOWED=((0,4),(2,4),(1,5),(3,5))
LADDER_N=18
DEAD_SEGMENTS=((0,6),(1,9))
KNOBS=((387,183,'RF GAIN',-42),(458,183,'SQUELCH',53),(779,389,'BIAS',129),(843,389,'TRIM',-86))
SWITCHES=('RX  1','RX  2','DIV','LINE','BATT','RESET')
SWX=(367,407,447,495,535,575)
FUSES=(370,412)
PORTS=(631,661,691,721,767,797,827,857)
DUST_N=225
SCALE_N=61
U_COUNT=34
TAU=pi*2

TRAFFIC_GROUPS=12
ALARM_GROUPS=6
METER_WATTS=.88
# Nominal input and damped pointer response. The coil trails the light.
DIP,CATCH,SECOND,RECOVERY=base.SAG
VOLTAGE_KEYS=((1,50),(11,50.38),(23,49.86),(28,49.37),(36,50.18),(53,49.65),
              (60,50.4),(DIP-3,50.1),(DIP,44),(CATCH,39.1),(SECOND-1,45.2),
              (SECOND+2,40.1),(RECOVERY-1,41.4),(RECOVERY+3,51.2),
              (RECOVERY+5,53.16),(RECOVERY+10,48.84),(RECOVERY+15,50.56),
              (97,49.86),(99,50.17),(101,49.74),(104,50.15),(107,49.76),
              (110,50.06),(113,50.3),(116,49.82),(118,50.19),(120,49.87))

# Fitted electronics above the DC bank. Port row centres are station coordinates.
RX_ROWS=(497,616,727,833,946,1069,1181,1296)
# Wire routing. Half these jumpers cross chassis seams.
PORT_ROW=(777,801,825,849)
LINKS=(
    (0,0,1,0,'plastic'),(0,1,1,3,'teal'),(0,3,1,2,'cobalt'),
    (1,1,2,0,'rubber'),(2,1,2,3,'oxblood'),(2,2,0,2,'plastic'),
    (3,0,5,0,'rubber'),(3,1,4,1,'amber'),(3,2,4,0,'plastic'),
    (3,3,4,3,'cobalt'),(4,2,5,1,'teal'),(5,2,6,2,'plastic'),
    (5,3,6,3,'rubber'),(6,0,6,1,'bone'))
# Horizontal kicks and maximum proud heights keep runs apart at crossovers.
LOOPS=((-32,53),(-35,64),(-25,48),(-31,54),(-22,51),(31,63),(-24,49),
       (29,65),(-15,50),(28,61),(17,49),(17,54),(20,57),(34,51))
BOOT_COLORS=('graphite','cobalt','red','gun','bone','teal','black')

# Use marks. Chips have an oxidized margin and an inset metal burnish.
SCARS=(
 (342,339,0,1.87,20.5),(342,146,0,1.01,17.6),
 (526,152,6,1.33,16.7),(706,332,6,-1.59,12.6),
 (387,183,0,2.49,17.5),(458,183,0,.78,18.7),
 (779,389,0,-1.39,12),(843,389,0,2.96,9.2),
 (767,98,0,-1.08,17.1),(691,98,0,.39,14.8),
 (535,87,2.2,-2.9,9.1),(367,87,2.2,.24,13))
CHIPS=(
 (344,334,0,2.1,.95),(356,137.9,0,5.5,.67),(382,346.28,0,4.6,.79),
 (369,175,0,1.17,.6),(392,157,0,2,.6),(440,201,0,1.5,.55),
 (430,137.9,0,4,.51),(481,171,0,2.2,1.24),(503,344.4,0,1,.83),
 (525,334,6,2.5,1.2),(553,142,6,3.3,1.1),(518.6,248,6,1.43,.71),
 (695,340.7,6,3,.8),(714,186,6,1,.6),(730,132-2,0,3.3,.51),
 (748,146,4,2.64,.59),(861,255,4,2.22,1.33),(874,172,4,.95,2.67),
 (766,383,0,2.36,.87),(809,361,0,5.21,.85),(379,125,0,2,.51),
 (501,130,0,4.61,.77),(483,103,2.2,1.08,.81),(568,91,2.2,1.56,.79),
 (644,108,0,1.94,.81),(673,117,0,2.58,1.03),(810,130,0,6.28,.79))
CRESCENTS=(
 (387,183,0,22.09,-2.94,1.42),(458,183,0,21.97,-1.23,1.34),
 (779,389,0,22.3,-2.3,1.5),(843,389,0,22.16,1.44,1.3),
 (342,339,0,5.77,-2.2,1.3),(526,332,6,7.39,-1.24,1.5),
 (706,152,6,7.33,1.6,1.6),(370,389,0,15.76,-.5,1.96),
 (412,389,0,15.64,-1.1,1.72),(MX,MZ,6,100.41,2.68,.7))

WEAR_DENSITY=4
WEAR_TOP=438

def world(x,z,h):
    return (x*.001,F-h*.001,1+z*.001)

def obj(name,data):
    ob=bpy.data.objects.new('RACK_'+name,data)
    C.objects.link(ob)
    return ob

def keys(block,attr,seq,scale=1.):
    for f,k in seq:
        setattr(block,attr,k*scale)
        block.keyframe_insert(data_path=attr,frame=f)

def material(name,c,r=.42,met=0,texture='',emit=None,live=None):
    mat=bpy.data.materials.new('RACK_'+('EMIT_' if emit else '')+name)
    M[name]=mat
    mat.diffuse_color=(*c,1)
    mat.use_nodes=True
    nt=mat.node_tree
    n=nt.nodes.new
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value=(*c,1)
    p['Metallic'].default_value=met
    p['Roughness'].default_value=r
    if texture:
        tc=n('ShaderNodeTexCoord').outputs['Object']
        steel=texture=='metal'
        if steel:
            vec=n('ShaderNodeVectorMath')
            vec.operation='MULTIPLY'
            vec.inputs[1].default_value=(.201,1,1)
            link(tc,vec.inputs[0])
            tc=vec.outputs[0]
            p['Anisotropic'].default_value=.36
            p['Tangent'].default_value=(1,0,0)
        grain=n('ShaderNodeTexNoise')
        link(tc,grain.inputs['Vector'])
        grain.inputs['Scale'].default_value=1850 if steel else 1120
        grain.inputs['Detail'].default_value=2.2
        grain.inputs['Roughness'].default_value=.61
        bump=n('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.35
        bump.inputs['Distance'].default_value=.000055 if texture=='paint' else .000024
        link(grain.outputs[0],bump.inputs['Height'])
        link(bump.outputs[0],p['Normal'])
        mott=n('ShaderNodeTexNoise')
        link(tc,mott.inputs['Vector'])
        mott.inputs['Scale'].default_value=68 if steel else 32
        mott.inputs['Detail'].default_value=5
        mix=n('ShaderNodeMixRGB')
        mix.inputs[1].default_value=(*(a*.54 for a in c),1)
        mix.inputs[2].default_value=(*(a*1.41 for a in c),1)
        link(mott.outputs[0],mix.inputs[0])
        link(mix.outputs[0],p['Base Color'])
        rough=n('ShaderNodeMapRange')
        rough.inputs[1].default_value=.18
        rough.inputs[2].default_value=.82
        rough.inputs[3].default_value=max(.08,r-.21)
        rough.inputs[4].default_value=r+.2
        link(grain.outputs[0],rough.inputs[0])
        link(rough.outputs[0],p['Roughness'])
    if emit:
        p['Emission Color'].default_value=(*emit[0],1)
        p['Emission Strength'].default_value=emit[1]
        mat.cycles.emission_sampling='NONE'
        if live: keys(p['Emission Strength'],'default_value',live,emit[1])
    return mat

def palette():
    material('biro',(.033,.044,.109),.57,.08,'paper')
    material('fibres',(.412,.302,.149),.7,.09,'paper')
    material('adhesive',(.186,.178,.121),.72,.16,'paper')
    material('umber',(.114,.092,.058),.64,.15,'paper')
    for name,rgb in [('sage',(.211,.246,.212)),('slate',(.085,.125,.153)),('graphite',(.053,.065,.071)),('smoke',(.286,.294,.27)),('iron',(.045,.052,.049)),('blue',(.042,.086,.124)),('lacquer',(.023,.028,.033))]:
        material(name,rgb,.44,.28,'paint')
    for name,rgb,rough,metal in [
       ('tin',(.43,.46,.43),.36,.73),('steel',(.53,.54,.51),.27,.88),
       ('nickel',(.32,.31,.265),.32,.84),('gun',(.105,.107,.112),.3,.8),
       ('bronze',(.37,.212,.081),.33,.78),('brass',(.65,.41,.15),.24,.81),
       ('ebony',(.038,.039,.042),.24,.64)]:
        material(name,rgb,rough,metal,'metal')
    for name,rgb,r in [
        ('ink',(.012,.014,.016),.6),('black',(.012,.016,.017),.77),
        ('plastic',(.024,.028,.035),.32),('rubber',(.028,.026,.024),.62),
        ('bone',(.73,.691,.532),.48),('paper',(.62,.514,.302),.68),
        ('red',(.52,.044,.017),.32),('oxblood',(.234,.024,.018),.42),
        ('teal',(.026,.161,.142),.34),('cobalt',(.024,.072,.174),.45),
        ('amber',(.68,.28,.038),.36),('berry',(.665,.019,.155),.36),
        ('dust',(.24,.176,.108),.81)]:
        material(name,rgb,r,0,'rubber' if name in ('berry','oxblood','plastic','rubber') else '')
    material('dial',(.68,.61,.458),.49,.09,'enamel',((1,.61,.236),.47),
             [(f,.2+.8*a) for f,a in base.POWER_KEYS])
    material('filament',(.88,.391,.083),.32,0,'',((1,.38,.087),1.65),base.POWER_KEYS)
    for j in range(4):
        state=[(f,(.94 if (f+j*6)%19<6 or DIP<=f<RECOVERY else .009)) for f in range(1,121)]
        material('fault_bridge_'+str(j),(.22,.029,.008),.25,.09,'',((1,.047,.012),4.31-.29*j),state)
    for i in range(TRAFFIC_GROUPS):
        indicator('link'+str(i),i,'link')
    for i in range(ALARM_GROUPS):
        indicator('fault'+str(i),i,'fault')
    for j in range(2):
        for i in range(LADDER_N):
            if (j,i) not in DEAD_SEGMENTS:indicator('bar%d_%d'%(j,i),i,'bar',j)

def indicator(name,i,kind,j=0,idx=None):
    alarm=kind in ('fault','aged')
    gold=alarm or (kind=='bar' and i>14)
    a,b,c,d=base.SAG
    seq=[]
    pr=random.Random(54399+(idx or 0)*457)
    left=0;signal=.008
    for f in range(base.FRAMES[0],base.FRAMES[1]+1):
        if alarm:
            active=(f+6*i)%34 < 5+i%3 or a<=f<d+9 and (f-a+i)%8<6
            v=1 if active else .006
        elif kind=='lock':
            v=.006 if a+i//2<=f<d+2+i*2 else .81+.037*i
            if i==2 and (21<=f<25 or 99<=f<102):v=.05
        elif kind=='bar':
            level=10.33+3.84*j+2.1*sin(f*.32+j*3)+1.33*sin(f*.72-j)+.97*cos(f*1.11)
            level+=.79*sin(f*2.595+j*.77)+.54*sin(f*1.29+j*1.89)
            if i>=14:level+=.36*sin(f*2.4+j+.27*i)
            if a-2+j<=f<d+2+j*3:
                level=max(0,12-3.7*(f-a+2-j))+max(0,5-2*j-2.6*abs(f-b-1-.5*j))
            if f>=d+2+j*3:
                level=min(level,(f-d-1-3*j)*1.65)
            v=max(.006,min(1,level-i))
        else:
            v=1 if ((f-i*2)%23<12 or (f+i*3)%35<9) else .009
            if i in (0,7): v=.91
            if a+(i%2)<=f<d+i: v=.006
        if idx in (1,3,4,7,10) and not a<=f<d+i:
            if not left:
                left=pr.randint(3,13)
                signal=.008 if signal>.25 else pr.uniform(.78,1)
            left-=1
            v=signal
        if idx is not None and v>.21:v*=pr.uniform(.935,1)
        if idx in (16,22) and f>=RECOVERY+3:v=.82+.15*cos(f*.71)
        if kind=='bar':v*=.92+.078*sin(i*2.47+f*1.54)
        seq.append((f,v))
    rgb=(1,.343 if i%2 else .228,.014) if gold else ((.028,.94,.156) if i%3 else (.131,1,.044))
    basecol=(.187,.054,.007) if gold else (.011,.093,.036)
    if kind=='aged':rgb=(1,.406+.024*(i%3),.027);basecol=(.247,.104,.009)
    if kind=='lock':rgb=(.044,.98,.35)
    level=4.9 if alarm else 2.45 if kind=='bar' else 3.68
    if kind=='aged':level=3.55
    if idx is not None:
        level*=1+.339*sin(3.871*idx+.33)
        rgb=tuple(v*pr.uniform(.78,1.13) for v in rgb)
        if idx==5:rgb=(.61,1,.049);basecol=(.237,.334,.022)
        if idx==11:rgb=(.73,.926,1.0);basecol=(.32,.42,.459)
        if idx==9:rgb=(.128,.89,.42);basecol=(.095,.15,.128)
    if kind=='bar':
        level=(2.27+.39*cos(.99*i+3*j))
        if not gold:
            rgb=(.211,1,.049) if not j else (.03,.868,.273)
            basecol=(.051,.145,.022) if not j else (.009,.106,.068)
    if idx in (16,22):rgb=(1,.074,.014);basecol=(.217,.046,.007)
    mat=material(name,basecol,.29 if kind=='aged' else .208,.06,'',(rgb,level+.19*(i%4)),seq)

    if kind=='bar':bar_shader(mat,rgb)
    elif idx is None: optics(mat,rgb)
    else: fresnel_cap(mat,idx,rgb)

class Batch:
    def __init__(self):
        self.v=[];self.f=[];self.mi=[];self.s=[];self.ms={}
    def vertices(self,vs):
        i=len(self.v)
        self.v.extend(world(*p) for p in vs)
        return i
    def face(self,f,m,s=False):
        self.f.append(f)
        self.mi.append(self.ms.setdefault(m,len(self.ms)))
        self.s.append(s)
    def finish(self,name,pivot=None):
        if not self.f: return
        me=bpy.data.meshes.new('RACK_'+name)
        for m in self.ms: me.materials.append(M[m])
        if pivot:
            origin=Vector(world(*pivot))
            self.v=[Vector(v)-origin for v in self.v]
        me.from_pydata(self.v,[],self.f)
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        o=obj(name,me)
        if pivot: o.location=origin
        return o

def flush(name,pivot=None):
    global B
    ob=B.finish(name,pivot)
    B=Batch()
    return ob

def bridge(k,l,n,m,s=True):
    for j in range(n):
        i=(j+1)%n
        B.face((k+j,k+i,l+i,l+j),m,s)

def turn(x,z,profile,m,n=48,closed=False,s=True,a=0):
    uv=[(cos(a+TAU*j/n),sin(a+TAU*j/n)) for j in range(n)]
    for i,(r,h) in enumerate(profile):
        k=B.vertices((x+u*r,z+v*r,h) for u,v in uv)
        if i: bridge(k-n,k,n,m,s)
        else:
            first=k
            if not closed: B.face(tuple(reversed(range(k,k+n))),m)
    if closed: bridge(k,first,n,m,s)
    else: B.face(tuple(range(k,k+n)),m)

def disk(x,z,h,r,t,m,n=32,b=0,a=0):
    p=[(r,h-t),(r,h-b)]
    if b: p.extend(((r-.28*b,h-.28*b),(r-b,h)))
    turn(x,z,p,m,n,False,n>8,a)

def ring(x,z,h,outer,inner,t,m,n=48,b=0,a=0):
    p=[(outer,h-t),(outer,h-b)]
    if b: p.append((outer-b,h))
    p.append((inner,h))
    p.append((inner,h-t))
    turn(x,z,p,m,n,True,n>8,a)

def poly(points,h,m):
    k=B.vertices((x,z,h) for x,z in points)
    B.face(tuple(range(k,k+len(points))),m)

def box(x,z,h,w,d,t,m,r=0,b=0,a=0):
    # Crown and rear are flat. Small radii formed in the outline.
    co,si=cos(a),sin(a)
    r=min(w*.495,d*.495,r)
    b=min(t*.82,w*.44,d*.44,b)
    loop=[]
    for j,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for i in range(4 if r else 1):
            q=pi*.5*(j+i/3)
            loop.append((u,v,cos(q),sin(q)))
    count=len(loop)
    for idx,(off,depth) in enumerate([(0,h-t),(0,h-b)]+([(b,h)] if b else [])):
        vs=[]
        rad=max(.015,r-off) if r else 0
        for u,v,ca,sa in loop:
            dx=u*(w*.5-off-rad)+ca*rad
            dz=v*(d*.5-off-rad)+sa*rad
            vs.append((x+dx*co+dz*si,z+dz*co-dx*si,depth))
        k=B.vertices(vs)
        if idx==0: B.face(tuple(reversed(range(k,k+count))),m)
        else: bridge(k-count,k,count,m,False)
    B.face(tuple(range(k,k+count)),m)

def tick(x,z,h,a,r1,r2,w,m):
    r=(r1+r2)/2
    box(x+r*sin(a),z+r*cos(a),h,w,r2-r1,.072,m,a=a)

def arc(x,z,h,r1,r2,start,end,m,n=48):
    for i in range(n+1):
        a=start+(end-start)*i/n
        k=B.vertices((x+r*sin(a),z+r*cos(a),h) for r in (r1,r2))
        if i: B.face((k-2,k,k+1,k-1),m)

def text(x,z,h,body,size,m='bone',a=0,wide=.84,sp=1.09,shear=0):
    # Font geometry baked and batched in the final pass.
    cu=bpy.data.curves.new('RACK_'+body,'FONT')
    cu.body=body
    cu.align_x='CENTER';cu.align_y='CENTER'
    cu.space_character=sp;cu.shear=shear
    cu.resolution_u=4
    cu.size=size*.001
    cu.materials.append(M[m])
    ob=obj('legend_'+body,cu)
    ob.location=world(x,z,h)
    ob.rotation_euler=(pi/2,a,0)
    ob.scale.x=wide
    LETTERS.append(ob)

def lamp():
    ld=bpy.data.lights.new('RACK_LAMP_meter','AREA')
    o=obj('LAMP_meter',ld)
    o.location=base.METER_LIGHT
    o.rotation_euler=(Vector(base.METER)-o.location).to_track_quat('-Z','Y').to_euler()
    ld.shape='RECTANGLE'
    ld.size=.237;ld.size_y=.044
    ld.color=(1,.711,.391)
    ld.cycles.max_bounces=1
    keys(ld,'energy',base.POWER_KEYS,METER_WATTS)

def chassis():
    back=(F-base.RACK_BACK)*1000
    box(CX,(Z1+Z0)/2,-17,HI-LO-1,Z1-Z0, -17-back,'iron',3,2)
    for x in (LO+14,HI-14):
        box(x,(Z1+Z0)/2,3,27,Z1-Z0-1,36,'graphite',3,1.5)
        box(x-9,(Z1+Z0)/2,5,3.4,Z1-Z0-4,5,'gun',1,.7)
    for j,(z0,z1) in enumerate(zip(UNITS,UNITS[1:])):
        z=(z0+z1)*.5
        box(CX,z,0,HI-LO-60,z1-z0-3.8,23,PANEL_MATS[j],4,1.32,.005 if j==6 else 0)
    flush('Channel_and_faces')

# Pilot bank. The light pipe, rear stamped diffuser and threaded shell have
# different axes. Bake the caustic pattern in panel coordinates once so it
# stays with the actual parts and doesn't swim as the camera comes across.
def pilot_centre(idx):
    i,j=idx%4,idx//4
    dx,dz={3:(.94,-.51),9:(-.77,.63),17:(-.86,-.89)}.get(idx,(.0,.0))
    return EX+(i-1.5)*31+.37*sin(3.9*i+1.35*j)+dx,EZ+(2.5-j)*25+.29*cos(i+j*4.3)+dz

def packed_raster(name,arr):
    import numpy as np
    ht,w=arr.shape[:2]
    im=bpy.data.images.new('RACK_'+name,width=w,height=ht,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(arr,0,1).astype('f').reshape(-1))
    im.update()
    im.pack()
    return im

def raster_node(nt,image,x,z,w,d):
    n=nt.nodes.new;link=nt.links.new
    xyz=n('ShaderNodeSeparateXYZ')
    link(n('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
    xy=n('ShaderNodeCombineXYZ')
    for j in (0,1):link(xyz.outputs[2*j],xy.inputs[j])
    uv=n('ShaderNodeVectorMath')
    uv.operation='MULTIPLY_ADD'
    link(xy.outputs[0],uv.inputs[0])
    uv.inputs[1].default_value=(1000/w,1000/d,1)
    uv.inputs[2].default_value=(.5-x/w,.5-(z+1000)/d,0)
    tex=n('ShaderNodeTexImage')
    tex.image=image;tex.extension='EXTEND'
    link(uv.outputs[0],tex.inputs[0])
    return tex.outputs[0]

def lens_maps():
    import numpy as np
    pr=random.Random(5749)
    nr=np.random.default_rng(234)
    scale=8
    w=31*scale;d=25*scale
    arr=np.ones((6*d,4*w,4),'f')
    for idx in range(24):
        x,z=pilot_centre(idx)
        i,j=idx%4,5-idx//4
        dst=arr[j*d:(j+1)*d,i*w:(i+1)*w]
        u=(np.arange(w)[None,:]+.5)/scale-15.5+(i-1.5)*31+EX-x
        v=(np.arange(d)[:,None]+.5)/scale-12.5+(j-2.5)*25+EZ-z
        a=pr.uniform(-.73,.71)
        r=np.sqrt(u*u+v*v)
        q=np.arctan2(u,v)
        # Diamond moulded prisms on the back face. The funnel flares at
        # the perimeter so that the last row of prisms is compressed.
        k=(1+.009*r*r)*pr.uniform(2.8,4.6)
        s=(u*cos(a)-v*sin(a))*k;t=(v*cos(a)+u*sin(a))*k
        grid=np.cos(s)*np.sin(t)
        rings=np.cos(r*6.7+.33*np.cos(q*11))
        grain=nr.normal(0,1,(d,w))
        if idx in (5,11,9):grid=rings*.24
        off=pr.uniform(-1.35,.62)
        core=((u-off)**2+(v-pr.uniform(-.79,.43))**2)**.5
        bloom=np.exp(-(core/pr.uniform(2.1,4.1))**2)
        rim=np.exp(-((r-5.63)/.53)**2)*(.47+.38*np.cos(q*2+a))
        # channel R light from die, G whitened centre, B surface roughness
        dst[:,:,0]=(.155+.7*bloom+.31*rim+.075*np.cos(q*2-.2))*(1+.61*grid+.083*rings+.076*grain)
        dst[:,:,1]=bloom**1.91*(.54+.21*grid)
        dst[:,:,2]=.23+.056*grain+.06*np.sin(s*.17)*np.cos(t*.283)+np.maximum(0,r-5)*.09
        if idx in (5,11,9):
            dst[:,:,0]=.11+.74*np.exp(-((core*.27)**4))+.23*rim+.028*grain
        if idx in (16,18,21,23):dst[:,:,2]+=.14
    return packed_raster('Pilot_lens_prisms',arr)

def fresnel_cap(mat,idx,rgb):
    nt=mat.node_tree
    n=nt.nodes.new;ls=nt.links.new
    p=nt.nodes['Principled BSDF'].inputs
    p['Coat Weight'].default_value=.54 if idx not in (16,18,21,23) else .29
    p['Coat Roughness'].default_value=.12+.045*sin(idx*2.31)
    p['IOR'].default_value=1.52
    sep=n('ShaderNodeSeparateXYZ')
    ls(raster_node(nt,PILOT_RASTER,EX,EZ,124,150),sep.inputs[0])
    ls(sep.outputs[2],p['Roughness'])
    col=n('ShaderNodeMixRGB');col.blend_type='MULTIPLY'
    col.inputs[0].default_value=1
    col.inputs[1].default_value=(*rgb,1)
    ls(sep.outputs[0],col.inputs[2])
    die=n('ShaderNodeMixRGB');die.blend_type='ADD'
    ls(col.outputs[0],die.inputs[1])
    ls(sep.outputs[1],die.inputs[0])
    die.inputs[2].default_value=(.74,.79,.63,1) if idx<16 else (.82,.57,.17,1)
    ls(die.outputs[0],p['Emission Color'])
    shell=n('ShaderNodeMixRGB');shell.blend_type='MULTIPLY'
    shell.inputs[0].default_value=.89
    shell.inputs[1].default_value=tuple(1.85*v for v in p['Base Color'].default_value[:3])+(1,)
    ls(sep.outputs[0],shell.inputs[2]);ls(shell.outputs[0],p['Base Color'])

def lamp_notes():
    # pencil ticks and the repeater tech's crossed out channel
    for idx,ch,a in [(0,'1',-.16),(1,'2',.09),(2,'3',-.22),(3,'4',.17)]:
        x,z=pilot_centre(idx)
        if idx in (0,2):
            box(x+9,z+10.17,4.41,8.3,5.45,.59,'paper',.34,.11,a)
            penned(x+9,z+10.17,4.55,ch,a,3.87)
    for i in (6,11,17,21):
        x,z=pilot_centre(i)
        uv=local(x+11.68,z+7.57,rng.uniform(-.4,.29))
        for k in range(2):
            path=([(-2,-1),(-.2,-2.4),(2.19,1.91)] if i!=17 else [(-2,1.72),(2,-1.71)])
            if i==17 and k:path=[(-1.67,-1.86),(2.06,1.91)]
            ribbon([uv(u+.16*k,v) for u,v in path],.37,4.31+.018*k,'paper' if i!=17 else 'red',.3)
    for i in (0,3,5,8,12,16,22):
        x,z=pilot_centre(i)
        scuffs(x,z,4,10.14,12.53,11,True)
        crescent(x,z,4,10.46,-.86,.77)
    flush('Hand_check_marks')

def optics(mat,rgb,bar=False):
    """Model the bright core and dimmer wall of old pilot lenses.
    Small lens flutes interrupt the glint. No extra transmissive shell."""
    nt=mat.node_tree
    n=nt.nodes.new;link=nt.links.new
    p=nt.nodes.get('Principled BSDF').inputs
    p['Coat Weight'].default_value=.42
    p['Coat Roughness'].default_value=.13
    p['IOR'].default_value=1.54
    geo=n('ShaderNodeNewGeometry')
    dot=n('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
    link(geo.outputs['Normal'],dot.inputs[0])
    dot.inputs[1].default_value=(0,-1,0)
    r=n('ShaderNodeValToRGB')
    link(dot.outputs[1],r.inputs[0])
    pal=r.color_ramp
    pal.interpolation='EASE'
    tint=lambda k,w=0: tuple(k*v+w for v in rgb)+(1,)
    pal.elements[0].color=tint(.035)
    pal.elements[1].color=tint(1.0,.28 if not bar else .02)
    for pos,col in ((.41,tint(.1)),(.62,tint(.6)),(.746,tint(.24)),(.925,tint(.66)),(.981,tint(.92,.07))):
        pal.elements.new(pos).color=col
    noise=n('ShaderNodeTexNoise')
    link(geo.outputs['Position'],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value=720 if not bar else 1230
    noise.inputs['Detail'].default_value=2
    mix=n('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.46
    link(r.outputs[0],mix.inputs[1]);link(noise.outputs[0],mix.inputs[2])
    link(mix.outputs[0],p['Emission Color'])

def jewel(x,z,h,m,aged,idx):
    pr=random.Random(SEED+idx*7)
    adjust=pr.uniform(-.27,.3)
    turn(x,z,[(10.35,h-14.55),(10.43,h-11.27),(10.14,h-10.52),(9.67,h-10.31)],'rubber',32)
    turn(x,z,[(9.68,h-11.2),(9.67,h-9.7),(9.25,h-9.2),(9.16,h-6.8),
              (8.62,h-5.99),(7.51,h-6.05),(7.23,h-6.58),(7.22,h-11.6)],
         'bronze' if aged else 'steel' if idx in (5,11) else 'nickel',44,True)
    ring(x,z,h-5.98,7.67,6.67,4.55,'ebony',40,.26)
    # Convex tip with two rolled ridges and a Fresnel step.
    profile=[(6.86,h-8),(6.84,h-4.71),(6.73,h-4.45),(6.91,h-4.14),
              (6.6,h-3.44),(6.34,h-3.49),(6.24,h-2.93),(5.51,h-1.92),
              (4.77,h-1.32),(4.6,h-1.46),(4.46,h-1.12),(3.32,h-.53),
              (2,h-.15),(.73,h)]
    if idx in (5,11): # New shallower replacement caps
        profile=[(6.77,h-8),(6.81,h-5.24),(6.6,h-4),(5.67,h-2.92),
                 (4.76,h-2.44),(3.41,h-2.21),(3.1,h-2.34),(2.99,h-2),(1.58,h-1.65)]
    if idx==9:
        # Lost cap. Dark hollow phenolic socket with a small bare diode,
        # an aluminum reflector and two exposed spring contacts.
        ring(x,z,h-4.94,6.84,5.71,3.6,'rubber',40,.32)
        turn(x,z,[(5.92,h-5.51),(5.61,h-5.22),(3.82,h-8.1),(3.31,h-8.34)],'tin',32,True)
        disk(x,z,h-7.9,3.96,1,'ink',28)
        turn(x,z,[(3.28,h-8.4),(3.28,h-6.75),(2.87,h-6.66),(2.87,h-3.1),(2.42,h-1.8),(1.41,h-1.14),(.48,h-.9)],m,28)
        for side in (-1,1):
            box(x+4.6*side,z+.11,h-5.83,1.28,2.59,2.67,'brass',.26,.21,.05)
    else:
        tilt=pr.uniform(0,.69)
        turn(x,z,[(r,z0+adjust) for r,z0 in profile],m,40,a=tilt)
        if idx in (2,14,19):
            for j in range(3):
                path=[]
                theta=tilt*9
                for r,hh in profile[5:13-j]:
                    theta+=pr.uniform(-.18,.18)
                    path.append((x+r*sin(theta),z+r*cos(theta),hh+adjust+.089))
                tube(path,.117 if not j else .081,'gun' if not j else 'paper',5)
    slot=pr.uniform(-1.47,1.39)
    for d in (-1,1):
        tick(x,z,h-5.92,slot+d*pi*.5,7.83,8.74,1,'ebony')
    # Old stamped knurl is worn through unevenly along the upper rim.
    if idx%3!=0:
        for k in range(24):
            q=TAU*k/24+slot
            r=9.21
            tube([(x+r*sin(q),z+r*cos(q),h-9.1),
                  (x+r*sin(q+.067),z+r*cos(q+.067),h-6.97)],.247,
                 'bronze' if aged else 'gun',5)
    for k in range(12):
        q=pr.gauss(0,1.14)
        px,pz=x+8.27*sin(q),z+8.27*cos(q)
        flake(px,pz,h-5.91+k*.002,pr.uniform(.091,.49),pr.uniform(.05,.17),
              pr.choice(('gun','umber','bronze','steel')),q,6)
    if aged:
        # Crazing at the injection gate. The crack hugs the moulded radius.
        q=pr.uniform(0,TAU)
        for j in range(3):
            theta=q
            path=[]
            for r,height in profile[7:-j-1]:
                theta+=pr.uniform(-.17,.17)
                path.append((x+r*sin(theta),z+r*cos(theta),height+adjust+.06))
            tube(path,.072,'umber' if j!=1 else 'brass',4)
    # Dust trapped between cap base and switchboard.
    for i in range(13):
        q=pr.uniform(-.79,.79)
        r=10.29+pr.uniform(-.11,.68)
        flake(x+r*sin(q),z+r*cos(q),4.067+i*.0031,pr.uniform(.077,.52),pr.uniform(.071,.23),
              pr.choice(('umber','adhesive','dust','gun')),q,6)

def annunciator():
    # White silkscreen, thermoplastic face and a fine engraved line.
    for i in range(4):
        x=EX+(i-1.5)*31
        text(x,EZ+81.7,4.25,'CH  0%d'%(i+1),6.4,'bone',wide=.88)
        box(x,EZ+76.7,4.15,26,.52,.21,'bone')
    for j,label in enumerate(('RX','TX','AF','PLL','VS','DC')):
        text(EX-62.2,EZ+(2.5-j)*25,4.25,label,5.2,'bone',wide=.91)
    for x in (EX-47,EX-16,EX+15,EX+46):
        box(x,EZ-25,4.2,29.86,.49,.23,'amber')
    box(EX,EZ-81.5,4.18,105,.52,.22,'bone')
    text(EX,EZ-86.8,4.25,'CARRIER    /    FAULT       •       4 CH       460 U',5.75,'bone')
    box(EX+65,EZ-50,4.25,1.38,43,.32,'amber')
    box(EX+65,EZ+25,4.25,1.38,94,.32,'teal')

def level_scales():
    for j in range(2):
        x=397+j*51
        for s in (-1,1):
            box(x+s*12.04,268,7.28,.57,92,.6,'gun')
            for i in range(LADDER_N):
                box(x+s*15.64,226+i*4.98,7.21,4 if i%3==0 else 1.76,.4,.44,'paper' if i<15 else 'amber')
        for i in (0,3,6,9,12,15):
            text(x+(-28.8 if j==0 else 28.8),226+i*4.98,.21,str(i*3-45),5.92,'ink',wide=.84)
        text(x,218.55,7.29,'d B m',4.6,'paper')
        text(x,317.2,7.28,'PEAK',4.6,'amber')
        for s in (-1,1):
            for z in (218.5,317.5):
                fastener(x+s*13.51,z,7,1.57,'gun',True,True)
        box(x,327.3,.19,32,.53,.21,'ink')
    # Range threshold markers.
    for j in range(2):
        x=397+51*j
        for i in (3,12):
            z=226+4.98*i
            side=1 if j==0 else -1
            poly([(x+side*19.94,z),(x+side*24.1,z-1.94),(x+side*24.1,z+1.94)],.23,'oxblood')
    box(422.5,268,.17,.44,103,.28,'ink')

def dial_print(x,z,h):
    # Decal layers relative to the enamel, in mm.
    for i in range(60):
        a=radians((i-29.5)*118/30)
        tick(x,z,h+.126,a,60.46,62.7,.277,'gun')
    # DC notation, moving coil and class pictograms.
    box(x,z+36.8,h+.2,14,.8,.28,'ink')
    for u in (-5,0,5): box(x+u,z+34.2,h+.2,3.71,.8,.28,'ink')
    for s in (-1,1):
        box(x+27*s,z-29,h+.22,18,.43,.32,'ink')
        fastener(x+36*s,z-42,h,2.98,'bronze',True,True)
    # Limit marker set by operations at 48 V
    def radial(v,r,q):
        a=radians((v-30)*118/30)
        return (x+sin(a)*r+cos(a)*q,z+cos(a)*r-sin(a)*q)
    index_flag(x,z,h,radial)
    text(x-31.9,z-19,h+.34,'0 – 60',5,'ink')
    text(x+31.9,z-19,h+.34,'TYPE   6',5,'ink')
    arc(x,z-52,h+.28,10.36,10.91,-1.2,1.2,'ink',32)
    for i in range(-3,4):
        tick(x,z-52,h+.34,i*.38,10.3,11.89 if i==0 else 11.15,.3,'ink')
    for s,t in ((1,'+'),(-1,'–')):
        text(x+13.44*s,z-50,h+.38,t,6.3,'ink')
    # Two tiny set screws and the test voltage star.
    sx,sz=x-21.5,z-53
    points=[]
    for j in range(10):
        q=pi*.2*j
        r=4.1 if j%2==0 else 2.5
        points.append((sx-r*sin(q),sz+r*cos(q)))
    poly(points,h+.3,'ink')
    text(sx,sz,h+.37,'2',4.56,'bone',sp=1)
    sx=x+22
    arc(sx,sz,h+.3,2.71,3.46,-pi/2,pi/2,'ink',18)
    for u in (-3.1,3.1):box(sx+u,sz-1.65,h+.3,.71,3.38,.15,'ink')
    box(sx,sz-1,h+.3,3,2.43,.17,'ink')
    # Little art-deco alignment marks and a double ruling at the inner flange.
    for i in (-1,1):
        box(x+25*i,z-67,h+.24,9,.38,.28,'ink')
    arc(x,z,h+.18,79.61,79.97,0,TAU,'gun',200)


def pointer_detail(x,z,h):
    # Brass collet, hardened centre and two wire balance clips.
    ring(x,z,h+7.12,7.51,6.72,.82,'gun',72,.27)
    ring(x,z,h+7.85,4.58,3.94,.51,'brass',48,.24)
    ring(x,z,h+8.32,2.44,1.37,.56,'gun',48,.18)
    turn(x,z,[(1.35,h+7.84),(1.33,h+8.48),(.83,h+8.79),(.31,h+8.92)],'steel',32)
    for u in (-1,1):
        disk(x+3.53*u,z,h+7.82,.466,.33,'gun',12)
        # Chamfer of stamped and folded needle.
        pts=[(x+u*1.84,z+7,h+3.84),(x+u*1.56,z+17,h+3.91),
             (x+u*.78,z+48,h+3.91),(x+u*.56,z+60,h+3.88)]
        tube(pts,[.16,.14,.133,.072],'gun',5)
    for j in range(5):
        box(x,z-19.5+j*1.3,h+5.39,6.48,.48,.69,'ebony',.2,.13)
    disk(x,z-20.97,h+5.45,1.3,.73,'nickel',20,.22)
    box(x,z-20.97,h+5.52,2.03,.48,.28,'ink',a=-.21)
    box(x,z+48,h+4.61,1.94,.88,.69,'ink',.12,.1)

def spun_lip(x,z,h):
    # Retaining spring and a stepped glass seat around the open optical area.
    turn(x,z,[(83.18,h+5.6),(83.05,h+7.33),(82.6,h+8.17),(82.23,h+8.42),
              (81.98,h+8.35),(81.74,h+7.82),(81.87,h+6.65),(82.55,h+5.71)],'bronze',192,True)
    ring(x,z,h+9.11,83.06,82.41,1.13,'ebony',192,.17)
    # Tiny staking punches in the rolled edge.
    for j in range(3):
        q=.53+TAU*j/3
        px,pz=x+88.8*sin(q),z+88.8*cos(q)
        disk(px,pz,48.36,1.08,.38,'gun',24,.12)
        disk(px,pz,48.41,.72,.25,'black',24)
        arc(px,pz,48.45,.78,1.01,.38,3.17,'nickel',12)
    # Reflective lower return around hub. The scale stays clear.
    ring(x,z,h+2.25,11.18,10.38,.74,'gun',96,.27)
    ring(x,z,h+2.78,9.65,8.22,1.24,'nickel',96,.21)

def safety_seal():
    # Drawn wire in a tab behind the left bezel screw. A lead seal rides low
    # on one side of the lip. All parts move about the fixing as one unit.
    x,z=MX-90,MZ+90
    box(x-5.68,z-1.45,6.93,13.1,7.09,1.11,'gun',1.67,.44,-.16)
    disk(x-10.1,z-2.1,7.52,2.57,2,'bronze',24,.42)
    disk(x-10.1,z-2.1,7.73,1.38,1,'black',24)
    flush('Lockwire_tab')
    hook=x-10.1,z-2.1,7.65
    paths=[[hook,(x-10.87,z-2.84,10.44),(x-14.11,z-7.42,13.27),(x-15.64,z-16.06,13.94),(x-13.96,z-22.3,14.75),(x-11.3,z-31.99,15.97)],
           [(x+.41,z-4.77,8.06),(x+.31,z-7.16,10.62),(x-.33,z-13.1,14.78),(x-5.3,z-20.15,16.49),(x-7.67,z-23.6,16.54),(x-9.60,z-30.5,16.97)]]
    for path in paths:
        pts=spline(path,12)
        tube(pts,.423,'steel',7)
        helix=[(p.x+.411*cos(i*.69*pi),p.y,p.z+.411*sin(i*.69*pi)) for i,p in enumerate(pts)]
        tube(helix,.135,'bronze',5)
    x-=10.51;z-=32.02
    # Dented, squeezed disc with flattened die faces.
    turn(x,z,[(5.65,12.4),(6.41,13.1),(6.57,14.64),(6.44,18.77),(6.14,19.66),(5.3,20.12)],'nickel',40)
    ring(x,z,20.42,5.3,4.16,1.29,'gun',40,.14)
    disk(x,z,20.31,4.11,1,'oxblood',36,.36)
    # Impression of two numerals cast into seal. Keep them on the moving mesh.
    for pts in [[(-2.72,1),(-1.53,1.96),(-1.41,-1.81)],[(-.11,1.9),(2.45,1.91),(.53,-1.93)]]:
        uv=local(x,z,.18)
        ribbon([uv(*p) for p in pts],.513,20.4,'paper')
    for i in range(8):
        q=TAU*i/8+.21
        tick(x,z,20.46,q,4.33,5,.28,'steel')
    tube([(x+1.3,z-5.13,16),(x+.9,z-7.4,16.55),(x+2.3,z-10.43,16.74)],.31,'bronze',7)
    tube([(x-1.84,z-5,15.61),(x-1.99,z-9,16.85),(x-3.82,z-13,16.64),(x-2.91,z-13.5,16.72)],.34,'steel',7)
    ob=flush('Seal_17',hook)
    # Small damped tremor as the contactor releases and re-engages.
    beat=base.SAG[0]
    for f in range(1,121,2):
        theta=.004*sin(.71*f)+.002*sin(1.12*f)
        for t,b in ((beat,.045),(beat+11,-.051)):
            if f>=t:theta+=b*sin((f-t)*.68)*exp(-(f-t)/8)
        ob.rotation_euler.y=theta
        ob.keyframe_insert(data_path='rotation_euler',index=1,frame=f)

def witness_daub():
    # Torque witness stripes across the untouched diagonal fasteners.
    for x,z,a in [(706,152,.71),(526,332,-.96)]:
        line=[(x+sin(a)*r,z+cos(a)*r,h) for r,h in
                [(2.69,10.71),(4.38,10.72),(5.37,9.1),(5.62,8.03),(6.78,7.87),(7.05,6.23),(9.01,6.17)]]
        tube(line,[.73,1.01,.91,.87,1.13,.96,.62],'oxblood',10)
        for j in range(5):
            q=a+rng.uniform(-.17,.17)
            r=rng.uniform(7.6,9.76)
            flake(x+sin(q)*r,z+cos(q)*r,6.21+.004*j,.66,.89,'oxblood',q,9)
    flush('Witness_lacquer')

# Ageing stencil for the cream dial. Warm light discolours the shellac next
# to the bulbs. Light leaks around the reflector, but the flange and fixing
# holes leave a dark rim. Mask the small pits in the fired lettering too.
def dial_map():
    import numpy as np
    pr=random.Random(8160)
    nr=np.random.default_rng(176)
    size=1200;D=200;density=size/D
    u=(np.arange(size,dtype='f')+.5)/density-D/2
    x,z=u[None,:],u[:,None]
    r=np.sqrt(x*x+z*z);a=np.arctan2(x,z)
    def grain(block):
        uu=np.arange(size,dtype='f')/block
        ix=uu.astype('i');frac=uu-ix.astype('f')
        t=nr.standard_normal((ix[-1]+2,ix[-1]+2),dtype='f')
        t=t[:,ix]*(1-frac)+t[:,ix+1]*frac
        return t[ix,:]*(1-frac[:,None])+t[ix+1,:]*frac[:,None]
    def bell(x,s=1.):
        return np.exp(-(x/s)**2)
    fine=grain(1)
    salt=grain(2)*.39+grain(4)*.22+fine*.29+grain(11)*.24+grain(37)*.19
    stain=np.maximum(0,salt+.25)
    # field falloff, three tungsten pools and darkening at the lip
    edge=np.clip((r-59)*.049,0,1)
    lower=np.clip((12-z)/82,0,1)
    bulbs=.5+.5*np.cos(3*a-.88)
    field=.968-.203*lower-.113*edge+.019*grain(103)+.022*salt
    field-=.42*bell(r-82.8,3.78)+edge*.17*(1-bulbs)
    field-=.24*bell(r-10.5,4.61)
    field-=.24*bell(np.sqrt(x*x+(z+52)**2)-6.9,3.71)
    stain*=.033+.19*lower*edge+.112*edge**5
    for s in (-1,1):
        rr=np.hypot(x+s*36,z+42)
        stain+=np.maximum(0,1+salt)*(.385*bell(rr,5.42)+.071*bell(rr,11.85))
        field-=.14*bell(rr,5.58)
    # Varnish freckles, collected debris and feathered oxidation halos.
    for i in range(615):
        q=pr.uniform(-pi,pi)
        rr=pr.uniform(70,81) if i<301 else pr.uniform(9,81)
        xx=rr*sin(q);zz=rr*cos(q)
        k=pr.uniform(.11,.48) if i>=35 else pr.uniform(.52,1.16)
        ix=int((xx+100)*density);iz=int((zz+100)*density)
        sub=stain[iz-20:iz+20,ix-20:ix+20]
        t=np.hypot(x[:,ix-20:ix+20]-xx,z[iz-20:iz+20]-zz)/k
        sub+=(bell(t)*.41+bell(t,2.57)*.131)*pr.uniform(.38,1.16)
    wipe=bell(r-60.63,.36)*bell(a-1.345,.24)+.38*bell(r-61.33,.21)*bell(a-1.44,.27)
    stain+=.27*wipe*np.maximum(.05,1+salt)
    stain=np.minimum(stain,.71)
    data=np.empty((size,size,4),'f')
    # Back silvering. Cool sky and narrow highlights off the return,
    # minor edge losses where the crimp has been opened.
    foil=.31+.157*np.sin(4*a-.3)+.49*bell(a+.855,.163)+.54*bell(a-1.36,.139)
    foil+=.127*np.cos(8*a+.9)+.43*bell(a-.141,.039)+.029*salt
    foil+=.26*bell(a+.19,.019)+.33*bell(a-1.23,.028)
    foil*=1-.43*bell(abs(r-44.14)-2.19,.44)
    foil*=1-np.clip(salt-.29,0,.57)*bell(abs(r-44.14)-2.04,.57)
    data[:,:,0]=foil*.58
    data[:,:,1]=foil*.83
    data[:,:,2]=foil*1.08
    data[:,:,3]=1
    mirror=packed_raster('Scale_silver',data[300:900,300:900])
    data[:,:,0]=field-.46*stain
    data[:,:,1]=field-.55*stain-.047*lower-.022*edge
    data[:,:,2]=field-.69*stain-.09*lower-.061*edge
    enamel=packed_raster('Varnish_foxing',data)
    for key,im in [('dial',enamel),('scaleMirror',mirror)]:
        nt=M[key].node_tree
        n=nt.nodes.new;ln=nt.links.new
        p=nt.nodes['Principled BSDF'].inputs
        d=100 if key=='scaleMirror' else 200
        tex=raster_node(nt,im,MX,MZ,d,d)
        if key=='scaleMirror':
            ln(tex,p['Base Color'])
        else:
            for label in ('Base Color','Emission Color'):
                old=p[label].links[0].from_socket
                m=n('ShaderNodeMixRGB');m.blend_type='MULTIPLY'
                m.inputs[0].default_value=1
                ln(old,m.inputs[1]);ln(tex,m.inputs[2]);ln(m.outputs[0],p[label])
    # Tiny concentric lathe marks, smooth and burnished where the bezel
    # has repeatedly been gripped, hand grease breaking up the reflection.
    oil=.62+.28*np.cos(5*a)+.21*np.sin(11*a+.91)+.17*grain(24)
    grooves=np.sin(r*12.83+.18*salt)+.26*np.sin(r*6)
    data[:,:,0]=.43+.19*grooves+.117*salt+.15*oil
    data[:,:,1]=.24+.073*salt+.105*oil-.05*grooves
    data[:,:,2]=.49+.31*grooves+.14*salt
    nt=M['rolledBlack'].node_tree
    n=nt.nodes.new;ln=nt.links.new
    p=nt.nodes['Principled BSDF'].inputs
    tex=raster_node(nt,packed_raster('Spun_aluminium',data),MX,MZ,200,200)
    sep=n('ShaderNodeSeparateXYZ');ln(tex,sep.inputs[0])
    mul=n('ShaderNodeMixRGB');mul.blend_type='MULTIPLY'
    mul.inputs[0].default_value=.73;mul.inputs[1].default_value=(.079,.076,.072,1)
    ln(sep.outputs[0],mul.inputs[2]);ln(mul.outputs[0],p['Base Color'])
    ln(sep.outputs[1],p['Roughness'])
    bump=n('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000028
    bump.inputs['Strength'].default_value=.48
    ln(sep.outputs[2],bump.inputs['Height']);ln(bump.outputs[0],p['Normal'])

def scale_plate(x,z,h):
    # Raised rolled edges of a parallax strip with a return. The hand
    # clears the lips and stop pegs over the full travel of the coil.
    left,right=radians(-108),radians(108)
    profile=[(41.3,-.08),(41.39,.27),(41.58,.42),(41.94,.14),(46.37,.14),
             (46.71,.48),(46.89,.41),(47.04,-.16)]
    mats=['gun','tin','ebony','scaleMirror','gun','nickel','ebony']
    for j in range(169):
        a=left+(right-left)*j/168
        k=B.vertices((x+r*sin(a),z+r*cos(a),h+v) for r,v in profile)
        if j:
            for t,m in enumerate(mats):
                B.face((k+t-8,k+t,k+t+1,k+t-7),m)
        else:B.face(tuple(range(k,k+8)),'gun')
    B.face(tuple(reversed(range(k,k+8))),'gun')
    # calibrated flags under the aluminium index, and stops with rubber sleeves
    for s in (-1,1):
        q=radians(s*123.3)
        xx=x+54.83*sin(q);zz=z+54.83*cos(q)
        disk(xx,zz,h+.43,2.26,.57,'gun',28,.13)
        turn(xx,zz,[(1.63,h+.2),(1.62,h+1.29),(1.34,h+1.54),(1.33,h+6.75),
                    (1.21,h+6.93)],'bronze',24)
        ring(xx,zz,h+6.05,1.71,1.26,4.24,'rubber',24,.24)
        disk(xx,zz,h+7.17,1.15,.5,'steel',24,.22)
        disk(xx,zz,h+7.19,.49,.14,'gun',12)
        tick(x,z,h+.46,s*radians(107.6),41.49,46.94,.44,'ebony')
        # zero and span controls have short, diamond-shaped register lines
        tick(x,z,h+.19,s*radians(118),75.92,79.8,.29,'oxblood')
    # Two small alignment rivets in rolled white scale and a bridge around
    # the inner movement; the hairspring shows in the reveal.
    for side in (-1,1):
        q=radians(side*143)
        xx=x+75.5*sin(q);zz=z+75.5*cos(q)
        disk(xx,zz,h+.57,1.79,.74,'bronze',24,.2)
        disk(xx,zz,h+.76,1.33,.41,'nickel',24,.28)
        disk(xx,zz,h+.81,.59,.17,'gun',16)
    # Polished inner annulus with visible phosphor bronze spring return
    ring(x,z,h+.67,14.32,11.8,1,'ebony',112,.27)
    ring(x,z,h+1.15,14.43,13.94,.69,'nickel',112,.19)
    spring=[]
    for i in range(230):
        a=i*.104
        r=13.63-.0119*i
        spring.append((x+r*sin(a),z+r*cos(a),h+2.03+.05*cos(a)))
    tube(spring,.153,'bronze',5)
    for q in (.38,3.52):
        tick(x,z,h+2.41,q,11.16,14.44,1.1,'gun')
        disk(x+13.04*sin(q),z+13.04*cos(q),h+2.61,.61,.42,'brass',12,.12)
    # Graduations punched on the zero adjuster, screw cuts and lock paint
    for i in range(15):
        q=(i-7)*.192
        tick(x,z-52,h+2.06,q,7.07,7.83,.19,'nickel')
    for q in (2.36,):
        tick(x,z-52,h+2.16,q,6.26,7.96,.84,'red')
        tick(x,z-52,h+.21,q,8.15,9.44,.9,'oxblood')

def moving_parts(x,z,h):
    # A raised ridge on one side of the tapered folded blade picks up a
    # narrow specular as the pointer crosses the return light.
    for side in (-1,1):
        u=side
        k=B.vertices([(x+u*1.71,z+9,h+4.32),(x+u*.52,z+48,h+4.32),
                      (x+u*.19,z+48,h+4.69),(x+u*.72,z+9,h+4.98)])
        B.face(tuple(range(k,k+4)),'ebony' if side>0 else 'gun')
    box(x,z+27,h+4.97,.55,38,.54,'ink',.17,.11)
    box(x,z+59.45,h+4.42,.69,3.08,.71,'red',.17,.11)
    # Bifilar coil balance wound around the tail. Open grooves show black
    # between wires. The polished locknut has a slot through its centre.
    for i in range(6):
        t=z-13.43-i*1.034
        tube([(x-3.09,t-.18,h+4.72),(x-2.91,t-.18,h+5.52),
              (x-.38,t+.04,h+5.67),(x+2.86,t+.17,h+5.59),
              (x+3.16,t+.16,h+4.57)],.366,'bronze' if i!=4 else 'brass',7)
    ring(x,z-20.94,h+5.72,1.63,1.12,.79,'steel',24,.16)
    drive(x,z-20.94,h+5.99,1.14,'bronze',True,.33)
    for q in (.64,.64+pi):
        tick(x,z,h+7.21,q,6.65,7.64,.43,'nickel')
    # Synthetic ruby in the bearing
    ring(x,z,h+8.74,1.71,1.06,.96,'brass',32,.23)
    turn(x,z,[(1.06,h+8.48),(1.02,h+9),(.79,h+9.27),(.23,h+9.37)],'ruby',28)
    disk(x,z,h+9.45,.39,.42,'steel',20,.16)

def bezel_deposits():
    x,z,h=MX,MZ,MH
    # Irregular flakes of japanning lifting at the rim seam
    for q in (-2.73,-1.985,-.76,1.27):
        for j in range(3):
            a=q+.023*j
            xx=x+88.77*sin(a);zz=z+88.77*cos(a)
            flake(xx,zz,48.38+.008*j,2.39,1.17,'gun',a)
            flake(xx,zz,48.43+.008*j,2.22,.86,'bronze',a)
            flake(xx,zz,48.48+.008*j,1.39,.49,'brass',a)
        for j in range(18):
            a=q+rng.gauss(0,.043)
            r=rng.uniform(87.76,89.81)
            flake(x+r*sin(a),z+r*cos(a),48.418+j*.006,.44,.21,'steel' if j%3 else 'brass',a,6)
    # Discontinuous dust gasket and grains at the front of the glass
    for j in range(371):
        a=rng.gauss(pi,.916) if j%3 else rng.uniform(0,TAU)
        r=81.7-rng.expovariate(1.63)
        flake(x+r*sin(a),z+r*cos(a),42.27+.0008*j,rng.uniform(.23,.91),
              rng.uniform(.11,.47),rng.choice(('fibres','dust','adhesive','umber','paper')),a,7)
    for j in range(36):
        a=rng.uniform(0,TAU);r=rng.uniform(24,80)
        xx=x+r*sin(a);zz=z+r*cos(a)
        flake(xx,zz,43.31+.002*j,rng.uniform(.17,.49),rng.uniform(.09,.33),
              rng.choice(('dust','umber','fibres','adhesive')),a,8)
    # Two shallow scratches on the replaceable instrument window.
    for xx,zz,theta,length in [(-65,19,-.57,20),(26,-54,.16,14)]:
        uv=local(x+xx,z+zz,theta)
        pts=[uv(i*length/23,.26*sin(.14*i)+.025*cos(4*i)) for i in range(24)]
        ribbon(pts,[.16*sin(pi*j/23)**.46 for j in range(24)],43.64,'adhesive',.49)
        ribbon([(u,v+.18) for u,v in pts],.092,43.68,'bone',.49)
    flush('Instrument_glass_and_rolled_edge')

def local_dial_light():
    # The meter face is also its own diffuser. Tint the opal as the
    # filament cools. The raking light that enters from the inner lip gets
    # interrupted by the blade. Attenuate just this portion of the diffuser
    # and its scatter, since Cycles already shadows the direct light.
    nt=M['dial'].node_tree
    n=nt.nodes.new;ls=nt.links.new
    p=nt.nodes['Principled BSDF'].inputs
    g=n('ShaderNodeNewGeometry')
    d=n('ShaderNodeVectorMath');d.operation='SUBTRACT'
    ls(g.outputs['Position'],d.inputs[0])
    d.inputs[1].default_value=(MX*.001+.0018,base.METER[1],1+MZ*.001-.00252)
    co=n('ShaderNodeVectorRotate');co.rotation_type='Y_AXIS';co.invert=True
    ls(d.outputs[0],co.inputs['Vector'])
    ang=co.inputs['Angle']
    for f,v in VOLTAGE_KEYS:
        ang.default_value=radians((v-30)*118/30)
        ang.keyframe_insert(data_path='default_value',frame=f)
    fc=nt.animation_data.action.fcurves.find(ang.path_from_id('default_value'))
    noise=fc.modifiers.new('NOISE')
    noise.strength=.021;noise.scale=1.16
    proj=n('ShaderNodeSeparateXYZ');ls(co.outputs[0],proj.inputs[0])
    def calc(op,a,b):
        m=n('ShaderNodeMath');m.operation=op
        for i,t in enumerate((a,b)):
            if isinstance(t,(float,int)):m.inputs[i].default_value=t
            else:ls(t,m.inputs[i])
        return m.outputs[0]
    def ramp(src,lo,hi,v,w):
        m=n('ShaderNodeMapRange');m.interpolation_type='SMOOTHERSTEP'
        for j,t in enumerate((lo,hi,v,w)):m.inputs[j+1].default_value=t
        ls(src,m.inputs[0])
        return m.outputs[0]
    x=calc('ABSOLUTE',proj.outputs[0],0)
    u=proj.outputs[2]
    c=ramp(x,.00002,.0037,.32,0.)
    a=calc('MULTIPLY',c,ramp(u,.012,.065,1.,.43))
    a=calc('MULTIPLY',a,ramp(u,-.025,-.019,0.,1.))
    a=calc('MULTIPLY',a,ramp(u,.057,.066,1.,0.))
    for label in ('Emission Color','Base Color'):
        b=n('ShaderNodeMixRGB');b.blend_type='MULTIPLY'
        b.inputs[2].default_value=(.18,.17,.23,1.) if label=='Emission Color' else (.53,.54,.6,1)
        ls(p[label].links[0].from_socket,b.inputs[1])
        ls(a,b.inputs[0])
        result=b.outputs[0]
        if label=='Emission Color':
            cool=n('ShaderNodeMixRGB');cool.blend_type='MULTIPLY'
            cool.inputs[2].default_value=(1.,.59,.26,1.)
            ls(result,cool.inputs[1])
            keys(cool.inputs[0],'default_value',[(f,max(0.,1-k)) for f,k in base.POWER_KEYS])
            result=cool.outputs[0]
        ls(result,p[label])

def index_flag(x,z,h,radial):
    # Red enameled sheet clipped over the mirror, folded at the tip
    pts=[radial(48,52.29,-.09),radial(48,45.14,2.87),radial(48,45.14,-2.85)]
    for i,depth in enumerate((.26,.85)):
        k=B.vertices((u,v,h+depth) for u,v in pts)
        if i:bridge(k-3,k,3,'oxblood',False)
        B.face((k,k+1,k+2),'red' if i else 'oxblood')
    t,w=radial(48,46.63,0)
    disk(t,w,h+1.11,.61,.34,'bronze',16,.11)
    disk(t,w,h+1.14,.29,.08,'ebony',12)
    ribbon([radial(48,45.38,2.6),radial(48,49.12,1.18),radial(48,51.81,.08)],
           [.21,.14,.05],h+.91,'amber')

def clamp_detail(x,z):
    # Two spring tangs lock the rolled outer bezel in place. Folded edges
    # return into the circumferential seam. The screw goes through the tang.
    for t,a in enumerate((-1.08,2.89)):
        uv=local(x,z,a)
        points=[(-3.1,85.19),(-4,86.12),(-4,91.74),(-2.94,92.3),
                (2.9,92.3),(4,91.68),(4,86.12),(3.17,85.19)]
        for j,h in enumerate((46.32,48.71)):
            k=B.vertices((*uv(*pt),h) for pt in points)
            if j:bridge(k-8,k,8,'nickel',False)
            B.face(tuple(range(k,k+8)),'ebony')
        xx,zz=uv(.1,88.88)
        disk(xx,zz,49.14,2.57,.63,'gun',32,.18)
        drive(xx,zz,49.91,1.97,'bronze' if t else 'steel',True,a-.77+t*1.8,damage=True)
        for y in (-1,1):
            tube([(*uv(y*3.72,86.14),48.66),(*uv(y*3.72,91.43),48.67),
                  (*uv(y*3.52,92.81),46.51)],.23,'gun',6)
        for i in range(17):
            q=rng.uniform(-3.31,3.31);r=rng.uniform(86.21,91.67)
            flake(*uv(q,r),48.73+i*.005,.39,.14,rng.choice(('gun','steel','umber')),a,5)
    flush('Bezel_spring_catches')

def meter_materials():
    material('scaleMirror',(.58,.59,.58),.148,.616)
    material('rolledBlack',(.058,.052,.043),.35,.71)
    ruby=material('ruby',(.47,.014,.028),.132,.29)
    ruby.node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value=.87
    dial_map()
    local_dial_light()

def meter():
    x,z,h=MX,MZ,MH
    box(x,z,6,206,208,8,'lacquer',13,1.9)
    disk(x,z,11,100,6,'rubber',144,1.6)
    turn(x,z,[(97.6,8),(98,13),(96,14),(95,23),(94,32),(93,44),(92,47),(89,48.2),(86,48),(84,46),(83,43),(83,34),(84,31),(84,8)],'rolledBlack',192,True)
    ring(x,z,46,93,91.2,1.45,'gun',192,.58)
    ring(x,z,37.2,83.1,82.3,3,'filament',192,.22)
    disk(x,z,h,R,7,'dial',192,.3)
    dial_print(x,z,h)
    arc(x,z,h+.108,51.7,52.25,radians(-118),radians(118),'ink',160)
    arc(x,z,h+.145,48,51,radians(98.333),radians(118),'red')
    arc(x,z,h+.14,49,51,radians(62.93),radians(90.47),'teal')
    for i in range(SCALE_N):
        a=radians((i-30)*118/30)
        major=i%10==0
        tick(x,z,h+.21,a,51.5 if major else 53.9 if i%5==0 else 56.8,62.7,1.4 if major else .91 if i%5==0 else .51,'ink')
        if major: text(x+70.93*sin(a),z+70.93*cos(a),h+.29,str(i),14.6,'oxblood' if i==60 else 'ink',wide=.94,sp=1)
    text(x,z+25,h+.33,'DC  V',13.35,'ink',sp=1.085)
    text(x,z-29,h+.33,'48 V   BUS',7.4,'ink',sp=1.18)
    text(x,z-37,h+.33,'CLASS  1.5     /     20 kΩ/V',4.4,'ink')
    text(x,z-67,h+.33,'Nº  154 – 8073',4.6,'ink')
    disk(x,z-52,h+2,8.2,2.5,'gun',64,.6)
    drive(x,z-52,h+3.71,6.3,'nickel',True,-.41,True)
    disk(x,z,h+2,12.3,3,'ebony',72,.9)
    spun_lip(x,z,h)
    scale_plate(x,z,h)
    flush('Moving_coil_instrument')
    poly([(x-2,z-21),(x+2,z-21),(x+1.57,z+17),(x+.5,z+61),(x-.5,z+61),(x-1.57,z+17)],h+4.3,'ink')
    box(x,z-17,h+5.1,6.5,11,2,'gun',1,.43)
    box(x,z+30,h+4.22,1.15,60,1.48,'ink')
    box(x,z+54,h+4.5,1.15,13,.37,'red')
    disk(x,z,h+6.8,8.9,3.5,'lacquer',72,1.3)
    disk(x,z,h+7.7,5.3,1.4,'bronze',64,.55)
    disk(x,z,h+7.91,2.64,1.1,'ebony',40,.31)
    pointer_detail(x,z,h)
    moving_parts(x,z,h)
    needle=flush('Voltmeter_pointer',(x,z,h+4))
    needle.location.y-=.00062
    for f,v in VOLTAGE_KEYS:
        needle.rotation_euler.y=radians((v-30)*118/30)
        needle.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    fc=needle.animation_data.action.fcurves[0]
    noise=fc.modifiers.new('NOISE')
    noise.strength=.021;noise.scale=1.16
    lamp()

def pilots():
    box(EX,EZ,4,146,189,6,'graphite',5,1.2)
    annunciator()
    for j in range(JEWELS[1]):
        for i in range(JEWELS[0]):
            x,z=EX+(i-1.5)*31,EZ+(2.5-j)*25
            idx=i+4*j
            kind='aged' if (i,j) in YELLOWED else 'fault' if j>=4 else 'lock' if j==3 else 'link'
            k=(i+j)%6 if j>=4 else idx%12
            m=kind+'_prism_'+str(idx)
            indicator(m,k,kind,idx=idx)
            jewel(*pilot_centre(idx),EH,m,(i,j) in YELLOWED,idx)
    for j in range(2):
        x=397+j*51
        box(x,268,7,39,111,8,'ebony',4,1)
        for i in range(LADDER_N):
            z=226+i*4.98
            box(x,z,8.2,22-j*.34,3.81-j*.33,2.1,'plastic' if (j,i) in DEAD_SEGMENTS else 'bar%d_%d'%(j,i),.51,.43)
        text(x,333,.18,('RX   A','RX   B')[j],9.2,'ink')
    level_scales()
    flush('Pilot_lamps')

def tube(points,r,m,n=10):
    """Sweep an indexed profile along a path with parallel-transport frames."""
    p=[Vector(q) for q in points]
    for j,v in enumerate(p):
        t=(p[min(j+1,len(p)-1)]-p[max(0,j-1)]).normalized()
        if j==0:
            u=Vector((1,0,0)) if abs(t.x)<.9 else Vector((0,1,0))
        u=(u-t*u.dot(t)).normalized()
        w=t.cross(u)
        rad=r[j] if isinstance(r,(tuple,list)) else r
        k=B.vertices(v+(u*cos(i*TAU/n)+w*sin(i*TAU/n))*rad for i in range(n))
        if j: bridge(k-n,k,n,m)
        else: B.face(tuple(reversed(range(k,k+n))),m)
    B.face(tuple(range(k,k+n)),m)

def spline(points,res=5):
    p=[Vector(q) for q in points]
    out=[]
    for i in range(len(p)-1):
        a,b,c,d=p[max(0,i-1)],p[i],p[i+1],p[min(len(p)-1,i+2)]
        for j in range(res):
            t=j/res
            out.append(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*b-3*c+d-a))))
    return out+[p[-1]]

def drive(x,z,h,r,m,slot,a,damage=False):
    # A stamped recess has a flared lip, facets, a tapered well and a floor.
    # Parameterize along rays to guarantee equal vertex counts for the rings.
    n=40
    rays=[]
    for j in range(n):
        q=TAU*j/n
        u,v=cos(q),sin(q)
        ca,sa=cos(q-a),sin(q-a)
        if slot: rr=min(.826/(abs(u)+.0001),.137/(abs(v)+.0001))
        else: rr=min(.669/max(abs(u),abs(v)),.146/(min(abs(u),abs(v))+.0001))
        if damage and (j<13 or 19<j<25):rr*=1.061+.12*sin(3.67*j)
        rays.append((ca,sa,rr))
    for j,(rad,zz,mat,soft) in enumerate([
            (1,-.58,m,True),(1,-.244,m,True),(.957,-.123,m,True),
            (.881,-.052,m,True),(-1.068,0,m,False),(-1,-.056,'steel' if damage else m,False),
            (-.729,-.328,'gun' if not damage else 'ebony',False)]):
        k=B.vertices((x+ca*r*(rad if rad>0 else -rad*rr),
                      z+sa*r*(rad if rad>0 else -rad*rr),h+zz*r) for ca,sa,rr in rays)
        if j:bridge(k-n,k,n,mat,soft)
    B.face(tuple(range(k,k+n)),'ink')
    if damage:
        for j in range(7):
            q=a+pi*.5+.13*j
            tick(x,z,h+.016+j*.004,q,.292*r,(.69+.033*j)*r,r*.066,('gun','nickel','steel')[j%3])
        for j in range(10):
            q=a+pi*.5+rng.uniform(-.31,.41)
            rr=r*rng.uniform(.58,.778)
            disk(x+rr*sin(q),z+rr*cos(q),h+.081*r,.041*r,.18*r,'steel',5)

def fastener(x,z,h=0,r=4.2,m='nickel',detail=1,slot=False,damage=False):
    a=rng.uniform(-1.54,1.54)
    n=32 if detail else 12
    disk(x,z,h+r*.27,r*1.34,r*.31,'gun',n)
    disk(x,z,h+r*.41,r*1.28,r*.22,m,n,.09*r if detail else 0)
    if detail and r>=2.4:
        drive(x,z,h+.94*r,r,m,slot,a,damage)
    else:
        disk(x,z,h+.91*r,r,.58*r,m,n)
        box(x,z,h+.94*r,r*(1.86 if slot else 1.41),r*.27,r*.16,'ink',a=a)
        if not slot:box(x,z,h+.94*r+.022,r*.26,r*1.41,r*.14,'ink',a=a)

def rails():
    for side,x in enumerate((LO+14,HI-14)):
        for j in range(U_COUNT):
            z=Z0+21+j*40.66
            box(x+.7,z,3.23,9.4,10.5,1.5,'black',1)
            for dz in (-12.1,12.1):
                box(x+.7,z+dz,3.21,9.2,7.46,1.5,'black',.7)
            if j%2==side:
                text(x+7,z+5,3.37,'%02d'%(j+1),5.6,'bone',wide=.7)
            if j%2==0: fastener(x+.6,z,3.33,4.9,'gun' if j%3 else 'steel',j<11,slot=j%5==0)
    for j,(z0,z1) in enumerate(zip(UNITS,UNITS[1:])):
        for x in (342,872):
            for z in (z0+12,z1-12):
                if x==872 and j==1 and z<220: continue
                fastener(x,z,.02,4.2,rng.choice(('steel','nickel','gun')),j<3,damage=(j in (1,2) and x==342))
            if j not in (1,):
                box(x,(z1+z0)*.5,2,17,z1-z0-45,3,'gun',2,.65)
                box(x,(z1+z0)*.5,3,6.3,z1-z0-49,3,'steel',2,1)
    for i,(dx,dz) in enumerate(((-90,90),(90,90),(-90,-90),(90,-90))):
        fastener(MX+dx,MZ+dz,6,5.34,('gun','bronze','steel','gun')[i],True,i==1,i==2)
    for x in (EX-66,EX+66):
        for z in (EZ-87,EZ+87):
            fastener(x,z,4,2.57,'nickel',True,True)
    flush('Mounts_and_ears')

def rotary(x,z,label,a):
    # Machined skirt, witness notch and fluted grip.
    disk(x,z,1.6,21.9,2.4,'gun',56,.73)
    ring(x,z,3.4,21.13,15.3,2.3,'nickel',64,.74)
    disk(x,z,6.2,18.8,5,'ebony',64,.7)
    turn(x,z,[(18.3,5),(18.6,8),(17,10),(15.45,10.9),(14.27,26),(13.7,27.3),(12.4,28.1)],'plastic',72)
    for j in range(30):
        q=radians(a)+TAU*j/30
        tube([(x+15.34*sin(q),z+15.34*cos(q),10),(x+14.13*sin(q),z+14.13*cos(q),25.9),
              (x+13.7*sin(q),z+13.7*cos(q),26.85)],(.8,1,.6),'rubber',7)
    disk(x,z,28.34,11.44,1,'gun',56,.64)
    disk(x,z,28.59,10,1,'ebony',48,.59)
    for i in range(31):
        q=radians((i-15)*9)
        tick(x,z,.15,q,22.82,26.85 if i%5==0 else 24.76,.91 if i%5==0 else .42,'ink' if z<200 else 'bone')
    tick(x,z,28.71,radians(a),3,13.5,2.33,'bone')
    tube([(x+u*sin(radians(a)),z+u*cos(radians(a)),h) for u,h in ((13.4,28.3),(15.4,26.5),(16.4,12),(18.9,9))],1,'bone',10)
    knob_trim(x,z,a)
    text(x,z-25,.18,label,6.6,'ink' if z<200 else 'bone')
    for side in (-1,1):
        text(x+side*21,z-20,.18,'+' if side>0 else '–',6.4,'ink' if z<200 else 'bone')

def fuse(x,z,idx):
    disk(x,z,2,15.45,3,'rubber',48,.43)
    ring(x,z,6,14.55,10,5.1,'gun',6,.49,.22)
    disk(x,z,12,11.7,8,'plastic',40,1)
    for j in range(32):
        q=TAU*j/32
        tube([(x+r*sin(q),z+r*cos(q),t) for r,t in ((11.56,7.7),(11.84,14.4),(11,16))],(.53,.66,.47),'ebony',6)
    ring(x,z,16.45,11.25,8.27,7,'plastic',48,.64)
    drive(x,z,17.15,9.71,'rubber',True,.51-idx,idx==1)
    scuffs(x,z,17,8.42,9.11,9,True)
    text(x,z+21,.23,'F%d'%(1+idx),8)
    text(x,z-22,.24,('T 3.15 A','T 6.3 A')[idx],6.5)

def toggles():
    for i,(x,label) in enumerate(zip(SWX,SWITCHES)):
        z=87
        a=1 if i in (0,2,4) else -1
        box(x,z,2.2,31,54,3,'graphite' if i!=3 else 'iron',4,.72,.023*sin(i*2.7))
        disk(x,z,3.6,12,2,'rubber',52,.46)
        ring(x,z,6,11.24,7.6,3.4,'nickel',48,.45)
        ring(x,z,10.5,10.57,6.33,5.8,'steel',6,.78,rng.random())
        boot='oxblood' if i==3 else 'rubber'
        turn(x,z,[(7.46,8),(7.63,11),(6,12),(7,13),(7,14.1),(5.11,15.4),(6.1,16.5),(5.77,17.45),(4.75,18.3)],boot,40)
        tube([(x,z+a*v,h) for v,h in [(0,14),(2,19),(8,30),(12.8,40),(13.6,41),(13.91,41.63)]],(3.5,3.07,3.65,4.53,4.47,3.69),'steel' if i!=5 else 'red',24)
        for k,t in [(-1,'0'),(1,'I')]:
            text(x,z+21*k,2.38,t,6.7)
        text(x,122,.21,label,8.2)
        text(x,50,.22,('MAIN','AUX','AUTO','LOCAL','FLOAT','ALARM')[i],5.7)
    for i,x in enumerate((348,387,427,470,515,555,595)):
        for z in (65,109):
            disk(x,z,3.3,5,4,'gun',28,.85)
            disk(x,z,6,4.1,4,'nickel',24,.4)
            ferrule(z,x,1 if z==109 else -1)
        tube(spline([(x,65,5),(x,65,41),(x,69,48),(x,78,50),(x,98,50),(x,106,48),(x,109,41),(x,109,5)],4),2.63,'nickel',12)
    flush('Lever_bank')

# Insulation extruded around a path. Construct frames biased to the face
# so painted lettering and ferrules follow the curved sections correctly.
def resample(path,n):
    lengths=[0]
    for u,v in zip(path,path[1:]):lengths.append(lengths[-1]+(v-u).length)
    j=0
    result=[]
    for i in range(n+1):
        d=lengths[-1]*i/n
        while j<len(lengths)-2 and lengths[j+1]<d:j+=1
        result.append(path[j].lerp(path[j+1],(d-lengths[j])/(lengths[j+1]-lengths[j])))
    return result

def splice(path):
    points=resample(path,116)
    n=len(points)
    frames=[]
    for j,p in enumerate(points):
        f=(points[min(j+1,n-1)]-points[max(j-1,0)]).normalized()
        z=Vector((0,0,1));w=(z-f*z.dot(f)).normalized()
        v=w.cross(f)
        frames.append((v,w))
    def radius(i,a):
        t=min(i,n-1-i)
        wav=.086*sin(.673*i+sin(2*a))+.14*cos(.13*i+1.53*sin(a))+.068*sin(7*a)
        return 4.17+min(t/4,1)*1.04+.27*exp(-.56*(t-4)**2)+.22*exp(-.21*(t-10)**2)+wav
    def surface(i,a,off=0):
        u,w=frames[i]
        return points[i]+(u*sin(a)+w*cos(a))*(radius(i,a)+off)
    for i in range(n):
        k=B.vertices(surface(i,s*TAU/28) for s in range(28))
        if i:bridge(k-28,k,28,'berry')
        else:B.face(tuple(reversed(range(k,k+28))),'oxblood')
    B.face(tuple(range(k,k+28)),'oxblood')
    for j in (5,8,n-9,n-6):
        tube([surface(j,s*TAU/24,.021) for s in range(25)],.136,'mulberry',5)
    # Faded sizing code printed before shrinking, distorted with the tube.
    glyphs={
        '2':('111','001','111','100','111'),
        '1':('010','110','010','010','111'),
        '0':('111','101','101','101','111'),
        '8':('111','101','111','101','111'),
        '/':('001','001','010','100','100'),
        ':':('000','010','000','010','000')}
    for j,c in enumerate('08/21:1'):
        for v,row in enumerate(glyphs[c]):
            for u,b in enumerate(row):
                if b=='0' or rng.random()<.054:continue
                i=66+5*j+u
                a=(2.4-v)*.109
                k=B.vertices([surface(l,q,.073) for l,q in ((i,a-.098),(i+1,a-.098),(i+1,a),(i,a))])
                B.face((k,k+1,k+2,k+3),'blush')

def collars(x,z,j):
    # Knurl on the crimp sleeve and the two opposed bayonet pins.
    for s in range(26):
        a=TAU*s/26+j*.17
        tube([(x+8.31*sin(a),z+8.31*cos(a),11.66),
              (x+8.41*sin(a+.146),z+8.41*cos(a+.146),15.88)],.389,'nickel',5)
    for a in (.55+.68*j,.55+.68*j+pi):
        tube([(x+r*sin(a),z+r*cos(a),13.4) for r in (7.6,9.53,9.78)],(1.36,1.38,.92),'steel',10)
    ring(x,z,19.01,7.74,6.74,1.1,'bronze',32,.17)

def testjack(x,z):
    disk(x,z,8.92,4.54,.67,'plastic',32,.26)
    ring(x,z,9.73,3.39,2.24,1.74,'brass',32,.21)
    disk(x,z,9.05,2.21,1.2,'rubber',24)
    for i in range(6):
        a=TAU*i/6+.37
        tick(x,z,9.82,a,2.23,3.43,.28,'gun')
    ring(x,z,10.64,4.98,4.54,.87,'nickel',32,.16)

def heat_label(coords,j):
    pts=resample(coords[10:16],24)
    tube(pts,[4.07,4.23]+[4.39]*21+[4.29,4.09],'paper' if j==2 else 'rubber',18)
    for s in (3,6,19):
        tube(pts[s:s+2],4.47,'oxblood' if j==2 else 'cobalt',18)

def patchfield():
    material('blush',(.814,.492,.467),.53)
    material('mulberry',(.384,.009,.091),.36,.1,'rubber')
    z=98
    for j,x in enumerate(PORTS):
        tone=('oxblood','black','cobalt','black','red','black','amber','black')[j]
        disk(x,z,2,11,3,'rubber',40,.45)
        disk(x,z,6,10.45,4.7,'nickel',6,.6,rng.random())
        disk(x,z,8,8.6,3.2,tone,36,.75)
        ring(x,z,11.2,7.29,4.93,4,'steel',36,.51)
        disk(x,z,8.54,4.99,1.4,'black',32)
        if j in (5,7):
            testjack(x,z)
        else:
            disk(x,z,17,8.46,6.7,'gun',32,.78)
            ring(x,z,18.45,8.56,5.3,2,'steel',36,.27)
            disk(x,z,23,6.74,6.3,tone,36,1.1)
            for k in range(4):
                disk(x,z,25.55+2.42*k,6.49-.41*k,2.98,'rubber',24,.49)
            collars(x,z,j)
    coords=[
        [(631,98,31),(630.4,95,43),(628,83,54),(635,72,61),(674,65,65),(705,74,61),(718,85,55),(721,95,42),(721,98,31)],
        [(661,98,31),(660,93,41),(658,81,44),(663,70,45),(678,67,46),(689,72,45),(693,84,44),(691,95,41),(691,98,31)],
        [(767,98,31),(766,95,43),(762,84,51),(768,56,57),(804,44,54),(826,58,52),(829,83,47),(827,96,41),(827,98,31)]]
    for j,points in enumerate(coords):
        cable=spline(points,8)
        tube(cable,3.99,('rubber','blue','oxblood')[j],18)
        if j==0:
            splice(cable[25:43])
        else:heat_label(cable,j)
    flush('Test_patch')

def ferrule(z,x,side):
    # Retaining springs and screws at the guard ends.
    ring(x,z,6.61,4.38,2.7,1.3,'steel',24,.29)
    for i in range(10):
        tick(x,z,6.74,TAU*i/10+.06*side,3.1,4.1,.31,'gun')
    if side<0:
        ring(x,z,8.3,3.13,2.32,1.8,'ebony',24,.24)

def knob_trim(x,z,degrees):
    a=radians(degrees)
    for j in range(40):
        q=j*TAU/40
        tick(x,z,3.52,q,19.91,20.54,.21,'gun')
    # Recessed stem nut, grubscrew and witness dot.
    q=a+pi
    u,v=x+7.69*sin(q),z+7.69*cos(q)
    disk(u,v,28.74,1.44,.39,'gun',20,.11)
    disk(u,v,28.76,.82,.11,'ink',6)
    disk(x,z,28.78,.61,.26,'nickel',20,.07)
    ring(x,z,28.86,4.7,4.48,.39,'gun',48,.05)
    for j in (1,2):
        q=a+pi*j*.5+.13
        tube([(x+k*sin(q),z+k*cos(q),15.3) for k in (14,15.72,16.12)],(1.46,1.41,.98),'gun',10)

def bank(x,z,i,n,lightback=False):
    # Two data channels, squelch and temperature alarms.
    w=138
    face='smoke' if lightback else 'lacquer'
    paint='ink' if lightback else 'bone'
    box(x,z,3,w,75,5,face,4,1)
    label=('RX  1    /    460','MATRIX    08','AGC   II','DC   DISTR.','LINE   1–6','RELAY   A','PROGRAM   2','48 V   RECT.')[i]
    for s in (-1,1):
        fastener(x+s*60,z+28,3,2.8,'gun',False,True)
    text(x,z+24,3.23,label,10.5,paint)
    box(x,z+14,3.19,112,1,.5,'amber' if i in (0,5) else paint)
    if i in (0,2,4,6):
        box(x,z-10,5.2,119,37,3,'black',3,1)
    for j in range(n):
        xp=x-48+(j%7)*16
        zp=z-20*(j//7)
        disk(xp,zp,7.2,6.9,4.9,'gun' if i%3 else 'nickel',12)
        key='fault%d'%(j%6) if (i+j)%5==1 else 'link%d'%((j+i*2)%12)
        if i in (0,2,4,7) and j==5:key='fault_bridge_'+str((0,2,4,7).index(i))
        if (j*2+i*5)%13 in (3,6) and j!=5:key='plastic'
        if i%3==1:
            box(xp,zp,9,8.42,7,3.7,key,0,.8)
        else: disk(xp,zp,9.9,4.93,4.1,key,12,1.5)
    if n<12:
        text(x+29,z-19,5.6 if i%2==0 else 3.7,'RUN',7.2,paint if i%2 else 'bone')

def breaker_row(x,z,n,i):
    for j in range(n):
        xp=x+(j-(n-1)*.5)*30
        box(xp,z,5,28,46,7,'rubber',2,.66)
        q=(j+i*3)%7
        box(xp,z+(2.1 if q in (3,5) else -2.1),11,22,35,8,('oxblood' if q<2 else 'bone' if i in (2,6) else 'gun'),2,1.38)
        box(xp,z+9,11.7,10,2,1,'ink' if i in (2,6) and q>=2 else 'bone')
        if not j: text(x,z+31,.21,'BREAKER     •     %d A'%(10 if i%2 else 5),7.3,'bone' if i%3 else 'ink')
        disk(xp,z-8,11.3,3,.6,'plastic',10)
        if q==3:
            box(xp,z-7,12.1,19,7,1.5,'red',0,.29)

def fanmodule(x,z,r):
    # Fan behind a rolled steel guard. Small uneven blades, black motor boss.
    box(x,z,2,r*2+11,r*2+11,3,'graphite',4,1)
    disk(x,z,2.8,r+.4,1.5,'black',48)
    for side in (-1,1):
        for row in (-1,1):fastener(x+side*r*.933,z+row*r*.933,2,2.97,'steel',False)
    flush('Fan_cartridge')
    for j in range(7):
        a=j*TAU/7
        pts=[]
        for rr,q in ((.23,.22),(.48,.49),(.91,.68),(.957,.238),(.861,-.137),(.59,-.19),(.2,-.02)):
            pts.append((x+r*rr*sin(a+q),z+r*rr*cos(a+q)))
        poly(pts,4.54,'gun')
        for k in range(len(pts)):
            p0,p1=pts[k],pts[(k+1)%len(pts)]
            base_k=B.vertices([(*p0,2.7),(*p1,2.7),(*p1,4.54),(*p0,4.54)])
            B.face(tuple(range(base_k,base_k+4)),'ebony')
    disk(x,z,6,r*.376,3.5,'plastic',28,.8)
    disk(x,z,6.42,r*.297,.97,'gun',24)
    rotor=flush('Fan_impeller',(x,z,4))
    # Low-speed fan coasts briefly after the supply dips.
    for f,q in ((1,0),(64,6.6),(70,7.22),(79,7.69),(89,8.33),(120,11.51)):
        rotor.rotation_euler.y=q
        rotor.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    for fc in rotor.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    for rr in (.43,.641,.823,1.03):
        tube([(x+r*rr*sin(j*TAU/36),z+r*rr*cos(j*TAU/36),9.5) for j in range(37)],1.02,'nickel',6)
    for k in range(4):
        a=(k+.5)*pi/2
        tube([(x+rr*r*sin(a),z+rr*r*cos(a),h) for rr,h in ((.42,10.1),(.75,10.2),(1.03,10.16),(1.26,4))],1.22,'steel',6)

def grille(x,z,w,rows,cols,slats=False):
    # A raised face around a soot dark backing forms true inset apertures.
    box(x,z,1.49,w,64,3,'gun',4,.77)
    box(x,z,2.11,w-9,55,1,'black',2)
    if slats:
        for j in range(10):
            box(x,z-24.75+j*5.5,7.6,w-9,2.69,5.6,'graphite',0,.82)
    else:
        dx,dz=(w-10)/cols,55/rows
        for i in range(cols+1):
            px=x+dx*(i-cols*.5)
            box(px,z,5.75,dx*.289,56,3.81,'graphite',0,.321)
        for j in range(rows+1):
            zz=z+dz*(j-rows*.5)
            box(x,zz,5.61,w-8,dz*.214,3.51,'graphite',0,.44)
    for side in (-1,1):
        fastener(x+side*(w*.5-5),z-27,1.7,2.1,'steel',False)

def numeric(x,z):
    # 3 1/2 digit supervisory display, single service bus. Decimal stays on.
    # Keys select segments from the same voltage sampled by the moving coil.
    box(x,z,3,148,72,6,'graphite',4,1.2)
    box(x-14,z-4,6,103,46,5,'plastic',3,.8)
    box(x-14,z-4,6.72,98,40,1.5,'black',2,.51)
    text(x-13,z+26,3.21,'DC    OUTPUT     /     V',9.33)
    text(x+41,z+17,3.22,'HOLD',6.6)
    for u in (-1,1):fastener(x+u*65,z+28,3,2.2,'nickel',False)
    for i in range(2):
        box(x+44,z+1-i*18,7,27,14,5,'rubber',1)
        box(x+44,z+1-i*18,10,23,11,4,'blue' if i else 'smoke',1,.72)
        text(x+44,z+1-i*18,10.21,('SET','MODE')[i],6,'bone' if i else 'ink')
    map7=('abcdef','bc','abged','abgcd','fgbc','afgcd','afegcd','abc','abcdefg','afbgcd')
    sample=[(1,500),(13,503),(25,496),(38,501),(50,497),(62,503),(68,440),(70,391),(74,428),(77,404),(80,471),(84,531),(90,490),(96,504),(111,500)]
    states={}
    for i in range(3):
        for j,(u,v) in enumerate(((0,14),(8,7),(8,-7),(0,-14),(-8,-7),(-8,7),(0,0))):
            seq=tuple((f,1 if 'abcdefg'[j] in map7[int(str(volts)[i])] else .013) for f,volts in sample)
            if seq not in states:
                key='monitor_%02d'%len(states)
                states[seq]=key
                mat=material(key,(.119,.037,.007),.29,0,'',((1,.286,.04),2.28),seq)
                for fc in mat.node_tree.animation_data.action.fcurves:
                    for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
            box(x-43+26*i+u,z-4+v,7.05,3 if u else 14,11.4 if u else 3,.6,states[seq],.74,.26)
    disk(x-4,z-18,7.05,1.74,.6,'filament',12)
    flush('DC_controller')

def network_row(x,z,n,active):
    box(x,z,2.8,n*21+13,55,5,'iron',4,1.4)
    text(x,z+19,3.01,'FIBRE     /     SERVICE',7.6)
    for j in range(n):
        xx=x+21*(j-(n-1)*.5)
        box(xx,z,6,19,18,4,'nickel',1.3,.61)
        box(xx,z,6.51,16,13,1,'black',.92)
        if j in active:
            tone=active[j]
            box(xx,z,14.44,14.91,11.37,8.89,'gun',.62,.4)
            box(xx,z,21.31,14.2,11.42,8.41,tone,1.44,.82)
            box(xx,z+6.2,23,6.21,2.47,12,'gun',0,.26)
            for i in range(3):
                box(xx,z,23.3+i*2.53,13.9-1.3*i,10.83-.52*i,2.1,tone,2.04,.43)
        else:
            for i in range(6):
                box(xx-5.1+i*2.1,z+1,6.91,1,6,.76,'brass')
        for k in (-1,1):
            box(xx+4*k,z-16,4,6.3,4.61,2,'link%d'%((j*2+k+7)%12) if j in active else 'plastic',.9,.39)
    return [x+21*(j-(n-1)*.5) for j in range(n)]

def network_pairs():
    a=network_row(583,833,6,{0:'cobalt',1:'blue',3:'amber',4:'paper',5:'cobalt'})
    b=network_row(565,946,4,{0:'cobalt',1:'blue',2:'amber',3:'paper'})
    for j,(l,k,tone,bend,deep) in enumerate(((0,0,'cobalt',-47,59),(1,1,'blue',-40,48),(3,2,'amber',19,48),(4,3,'bone',22,60))):
        x,y=a[l],b[k]
        path=spline([(x,833,27),(x,831,37),(x+bend*.31,839,deep-3),
                   (x+bend,870+j*3,deep),(y+bend*.74,907,deep-3),(y+bend*.4,932,deep),(y,946,39),(y,946,27)],5)
        tube(path,3.12,tone,10)
        tube(path[13:15],3.33,'paper' if j<3 else 'graphite',10)
    x=a[5]
    path=spline([(x,833,26),(x+2,826,43),(x+35,801,54),(x+95,812,62),
                 (x+111,878,62),(x+93,1035,60),(x+27,1105,54),(x+5,1114,34),(x,1114,5)],4)
    disk(x,1114,7,7.12,8,'gun',16,.62)
    tube(path,3.23,'cobalt',10)
    tube(path[6:8],3.64,'paper',12)
    for k in (-1,1):
        xx=614+k*7
        disk(xx,948,6,6.17,7,'nickel',6,.51)
        tube([(xx,948,5),(xx,948,12),(xx,955 if k==1 else 941,25)],(3,2.6,3.1),'steel',10)
    flush('Network_diagnostics')

def handles_and_keys():
    for i in (0,2,3,5,7):
        z=RX_ROWS[i]
        for x in (343,872):
            if i==3 and x>600:continue
            for k in (-1,1):
                disk(x,z+25*k,7,7.1,8,'rubber',14,.62)
                disk(x,z+25*k,11,5.94,5,'gun',16,.71)
            tube(spline([(x,z-25,8),(x,z-25,34),(x,z-18,41),(x,z+17,41),(x,z+25,34),(x,z+25,8)],4),4.1,'nickel',10)
            tube([(x,z-13,41),(x,z+13,41)],4.96,'rubber',10)
    for j in range(5):
        x=388+j*30
        box(x,1181,5,28,65,7,'paper' if j==3 else 'smoke',2,.71)
        box(x,1181,6,21,28,1.69,'black',1)
        box(x,1186 if j!=2 else 1176,15,18,11,12,'blue' if j<3 else 'oxblood',1.4,.77)
        for dz in (-24,24):fastener(x,1181+dz,5,3.3,'nickel',False,True)
        text(x,1163,5.5,str(11+j),5.77,'ink')
    for i in (0,3,6,7):
        z=RX_ROWS[i]
        box(814,z-23,.64,68,9,1,'paper',.39)
        text(814,z-23,.78,('MX 2   /   461.750','24 V     FUSED','LIMIT  –  8 A','BATTERY IN')[int(i*.5) if i<6 else i-4],6.2,'ink')
    flush('Bail_handles_and_breakers')

def blank(x,z,w,h,mat):
    box(x,z,2,w,h,4,'black',3,.51)
    box(x,z,5,w-4,h-4,4,mat,3,1.27,rng.uniform(-.011,.011))
    for j in (-1,1):fastener(x+j*(w/2-9),z,5,3.58,'gun' if j>0 else 'steel',False,True)

def port(x,z,j):
    disk(x,z,3.3,11.22,4,'rubber',16)
    disk(x,z,7,10,4.7,'nickel',6,.45,.34*j)
    disk(x,z,15,8.31,8.6,'steel',16,.88)
    disk(x,z,19,9.17,6,'gun',20,.55)
    disk(x,z,23,7.34,5,'nickel',16,.4)
    disk(x,z,29.6,6.56,7,BOOT_COLORS[j%7],16,1)
    for k in range(2):
        disk(x,z,31.8+k*2.5,6.05-.3*k,2.74,'rubber',14)

def tie(c):
    x,z,h=c
    tube([(x+5*cos(i*TAU/13),z,h+5*sin(i*TAU/13)) for i in range(14)],1,'paper',5)
    box(x+5,z,h+3,4,4,5,'bone',0,.7)
    tube([(x+5,z,h+1),(x+9,z+3,h+4),(x+11,z+8,h+4),(x+12,z+14,h+3)],.95,'paper',5)

def jumpers():
    for k,(i,j,t,u,wire) in enumerate(LINKS):
        x,z=PORT_ROW[j],RX_ROWS[i]
        xt,zt=PORT_ROW[u],RX_ROWS[t]
        port(x,z,k);port(xt,zt,k+1)
        bend,deep=LOOPS[k]
        if i==t:
            path=[(x,z,32),(x,z-6,47),(x-6,z-32,deep),((x+xt)/2,z-45,deep+3),(xt+3,z-31,deep),(xt,z-5,47),(xt,z,32)]
        else:
            side=1 if zt>z else -1
            path=[(x,z,32),(x,z,43),(x+bend*.35,z+9*side,deep),
                  (x+bend,z+(zt-z)*.47,deep+1),(xt+bend*.43,zt-20*side,deep+1),
                  (xt,zt-4*side,46),(xt,zt,32)]
        pts=spline(path,7)
        tube(pts,3.43 if k%4==3 else 4.14,wire,10)
        tube(pts[8:12],4.39,'bone' if k%3 else 'amber',10)
        if k in (0,3,6,11):tie(pts[24])
    for j in range(7):
        text(813,RX_ROWS[j]+26,.3,'IF     1      2      3      4',7.6,'ink' if j in (0,1,4,6) else 'bone')
    flush('Coax_and_strain_reliefs')

def upper():
    for i,z in enumerate(RX_ROWS):
        if i==0:
            bank(442,z,i,14);breaker_row(579,z,4,i);grille(701,z,105,4,7)
        elif i==1:
            breaker_row(420,z,3,i);blank(536,z,120,56,'blue');bank(679,z,i,12)
        elif i==2:
            fanmodule(434,z,36);numeric(577,z);breaker_row(705,z,3,i)
        elif i==3:
            bank(441,z,i,13);breaker_row(705,z,3,i)
        elif i==4:
            grille(441,z,131,4,8);bank(693,z,i,14)
        elif i==5:
            bank(443,z,i,9,True);bank(597,z,2,13);blank(717,z,77,58,'smoke')
        elif i==6:
            bank(602,z,i,11);grille(720,z,72,3,4,True)
        else:
            grille(413,z,74,4,5);grille(502,z,94,4,7);bank(634,z,i,12);breaker_row(791,z,4,i)
        for x in (362,854):
            for v in (-1,1):
                fastener(x,z+v*36,.18,3.18,'nickel',False)
    flush('Transceivers')
    jumpers()
    network_pairs()
    handles_and_keys()


# Applied nameplates, log tags and paint pen work.
def ribbon(points,width,h,m,ragged=0):
    """Varying-width silk, pencil, mineral cracks and scratches on flat areas."""
    for j,(x,z) in enumerate(points):
        a,b=points[max(0,j-1)],points[min(len(points)-1,j+1)]
        dx=b[0]-a[0];dz=b[1]-a[1]
        w=(width[j] if isinstance(width,(tuple,list)) else width)*.5
        if ragged: w*=1+rng.uniform(-ragged,ragged)
        t=w/max(.0001,sqrt(dx*dx+dz*dz))
        k=B.vertices([(x-dz*t,z+dx*t,h),(x+dz*t,z-dx*t,h)])
        if j:B.face((k-2,k-1,k+1,k),m)

def local(x,z,a):
    return lambda u,v: (x+u*cos(a)+v*sin(a),z+v*cos(a)-u*sin(a))

def nameplate(x,z,h,w,d,label,num):
    # Screened black plate with a clear field left to stamp the serial.
    box(x,z,h+1.45,w,d,1.95,'nickel',2.1,.38)
    box(x,z,h+1.56,w-2,d-1.9,.24,'lacquer',1.4,.08)
    for s in (-1,1):
        fastener(x+s*(w*.5-6.4),z,h+1.61,2.18,'steel',True,True)
        box(x,z+s*(d*.5-3),h+1.71,w-10,.36,.2,'paper')
    # Header with an incised ruleset and a stamped serial field.
    text(x,z+d*.209,h+1.82,label,d*.296,'bone',wide=.984,sp=1.13)
    box(x,z+d*.017,h+1.69,w-25,.43,.21,'bone')
    box(x+w*.17,z-d*.191,h+1.74,w*.413,d*.258,.27,'tin',.41)
    text(x+w*.17,z-d*.19,h+1.89,num,d*.19,'ink',wide=.92,sp=1.1)
    text(x-w*.251,z-d*.191,h+1.77,'TYPE   4 D    /    S.N.',d*.154,'bone',wide=.78)
    return h+1.85

def checkseal(x,z,h,code,a,r=10.4,color='paper'):
    uv=local(x,z,a)
    disk(x,z,h+.29,r,.46,color,40,.1)
    ring(x,z,h+.32,r*.86,r*.824,.085,'oxblood',40)
    for i in range(12):
        q=TAU*i/12+a
        tick(x,z,h+.36,q,r*.714,r*.816,.33,'oxblood')
    text(*uv(0,2.41),h+.37,'CAL',r*.41,'oxblood',a)
    text(*uv(0,-2.49),h+.37,code,r*.433,'ink',a,wide=.97,sp=1.015)
    box(*uv(0,.12),h+.38,r*1.29,.27,.15,'oxblood',a=a)
    q=a+rng.uniform(-pi,pi)
    disk(x+.75*r*sin(q),z+.75*r*cos(q),h+.41,r*.108,.22,'graphite',12)

def lagtag(x,z,h,w,text1,text2,a,color='paper'):
    uv=local(x,z,a)
    box(x,z,h+.36,w,16,.58,color,.62,.13,a)
    box(*uv(-w/2+3,0),h+.45,3.1,15,.18,'oxblood',a=a)
    text(*uv(1.5,3.2),h+.48,text1,5.4,'ink',a,wide=.88,sp=1.01)
    text(*uv(1.3,-3.09),h+.48,text2,4.81,'ink',a,wide=.89,sp=1)

def label_ghost(x,z,w,d,a,h):
    uv=local(x,z,a)
    box(x,z,h+.049,w,d,.23,'adhesive',1,.04,a)
    for j in range(69):
        sx,sz=rng.uniform(-.5,.5),rng.uniform(-.5,.5)
        if j%4:
            if j%2: sz=.5*(1 if j%5 else -1)
            else:sx=.5*(1 if j%5 else -1)
        u,v=uv(sx*w,sz*d)
        box(u,v,h+.06+.00042*j,rng.uniform(.41,2.4),rng.uniform(.18,.64),.054,rng.choice(('adhesive','umber','fibres')),a=a+rng.uniform(-.17,.17))

GLYPH={
 'B': [[(.06,-.05),(.1,.6),(.07,1)], [(-.06,.88),(.4,1),(.67,.94),(.72,.8),(.54,.61),(.1,.46),(.6,.53),(.85,.37),(.7,.14),(.38,0),(-.03,.06)]],
 'A': [[(-.05,.04),(.37,1.05),(.49,1.03),(.7,-.06)],[(-.06,.42),(.82,.48)]],
 'T': [[(0,.82),(.46,.95),(.95,.95)],[(.5,.92),(.42,.31),(.46,-.02)]],
 '1': [[(0,.7),(.35,1),(.34,.38),(.45,-.03)]],
 '2': [[(0,.76),(.19,.96),(.47,1.02),(.67,.91),(.67,.73),(.29,.34),(.01,.03),(.75,.1)]],
 '3': [[(.08,.87),(.6,1),(.61,.82),(.19,.53),(.6,.58),(.77,.44),(.54,.13),(.18,-.01),(-.05,.1)]],
 '4': [[(.32,1),(.04,.59),(.04,.43),(.89,.5)],[(.61,.85),(.54,.01)]],
 '/': [[(.65,1.23),(.21,.33),(.11,-.19)]],
 'R': [[(.04,-.02),(.08,1.02)],[(0,.83),(.4,1),(.78,.87),(.65,.62),(.16,.5),(.85,.02)]],
 'X': [[(0,.98),(.72,.01)],[(-.02,.03),(.81,.92)]],
 ' ': []}

def penned(x,z,h,s,a,size):
    uv=local(x,z,a)
    u=-size*len(s)*.474
    for ch in s:
        f=rng.uniform(.91,1.1)
        dz=rng.uniform(-.13,.074)
        for stroke in GLYPH[ch]:
            pts=[uv(u+size*(i+.14*j+rng.uniform(-.029,.028)),size*(f*j-.49+dz)) for i,j in stroke]
            # Vary pressure and soften the ballpoint's changes of direction.
            line=spline([(u,v,0) for u,v in pts],4)
            ribbon([(p.x,p.y) for p in line],[size*(.069+.042*sin(pi*j/(len(line)-1))) for j in range(len(line))],h,'biro',.22)
            h+=.003
        u+=size*(.66 if ch in (' ','1','/') else rng.uniform(.91,1.11))

def field_tape(x,z,h,w,d,a,content):
    # Two layers of aged paper tape, torn by hand, with a dog-ear.
    uv=local(x,z,a)
    box(x,z,h,w-1,d,.43,'paper',.28,.063,a)
    for s in (-1,1):
        for i in range(25):
            v=((i+.5)/25-.5)*d
            box(*uv(s*(w*.5-.89),v),h+.015+.0011*i,rng.uniform(1.01,4.14),d/24,.21,'paper',a=a)
    for j in range(22):
        v=rng.uniform(-d*.46,d*.46)
        u=rng.uniform(-w*.434,w*.33)
        ribbon([uv(u,v),uv(u+rng.uniform(.6,8),v+.23)],.127,h+.054,'fibres')
    # Fold the corner back.
    poly([uv(w*.5-6,d*.5-.12),uv(w*.5,d*.5-5.4),uv(w*.5,d*.5)],h+.072,'fibres')
    poly([uv(w*.5-7,d*.5),uv(w*.5-6,d*.5-5),uv(w*.5,d*.5-5)],h+.084,'bone')
    penned(x+1,z,h+.132,content,a,d*.54)

def labels():
    nameplate(576,391,0,161,46,'NORTH  SPUR   17','NS  48 – 206')
    nameplate(539,616,5,102,32,'IF  MATRIX','M  469')
    nameplate(495,14,0,157,32,'DC   DISTRIBUTION','86 – 15A')
    label_ghost(697,390,54,26,.054,0)
    lagtag(701,391,.15,49,'48 V  STANDBY','INSPECT   04 / 21',.054)
    field_tape(702,385,.89,76,15,-.103,'BATT  2/24')
    checkseal(482,374,0,'2/24',-.24,8.2,'bone')
    checkseal(493,294,0,'11/23',.14,12.3)
    checkseal(349,203,0,'7/19',-.17,10.77)
    checkseal(734,583,0,'1/24',.24,8.6,'bone')
    checkseal(701,1067,5,'4/22',.37,8.8)
    checkseal(398,671+16,0,'12/21',-.41,7.3)
    label_ghost(352,300,20,51,-.032,0)
    label_ghost(493,219,19,46,.067,0)
    lagtag(355,292,.131,54,'DIVERSITY   RX','17  /  461.750',-1.59,'bone')
    lagtag(493,223,.151,44,'SQUELCH','– 36  dB',-1.47)
    lagtag(466,557-8,0,57,'RECEIVER   01','R  461.750 MHz',.013)
    lagtag(721,1087,5.2,44,'K 3   SPARE','INHIBIT',-.08)
    # Raised Dymo labels and alignment rules.
    for x,t in ((450,'AUX'),(470,'BUS')):
        box(x,391,1,17,10,1.4,'ebony',1.1,.3)
        text(x,391,1.27,t,5.9)
        disk(x,405,3.7,5.44,4,'gun',28,.68)
        disk(x,405,6.04,3.63,2.7,'link0' if t=='BUS' else 'fault3',24,1.6)
    text(506,35,.23,'CONTROL     •     48 V     DC',7.6)
    text(735,16,.27,'TEST   POINTS      /      600 Ω',8.3)
    for x in (609,743):box(x,90,.16,.61,70,.3,'bone')
    flush('Inspection_history')


# Wear map in the XZ plane of the cabinet. R = accumulated dirt,
# G = burnish from hands, B = chalk / dust. Generated from the actual
# control positions once at build time, stored packed, no files required.
def panel_masks():
    import numpy as np
    pr=random.Random(SEED+57)
    nr=np.random.default_rng(SEED+77)
    d=WEAR_DENSITY
    w=int((HI-LO)*d);ht=int(WEAR_TOP*d)
    data=np.zeros((ht,w,4),dtype='f')
    def at(x,z,wx,wz):
        x0=max(0,int((x-wx-LO)*d));x1=min(w,int((x+wx-LO)*d)+1)
        z0=max(0,int((z-wz)*d));z1=min(ht,int((z+wz)*d)+1)
        u=(np.arange(x0,x1,dtype='f')+.5)/d+LO-x
        v=(np.arange(z0,z1,dtype='f')+.5)/d-z
        return data[z0:z1,x0:x1],u[None,:],v[:,None]
    def layer(x,z,rx,rz,i,power,a=0,inner=0):
        wx=abs(rx*cos(a))+abs(rz*sin(a))
        wz=abs(rx*sin(a))+abs(rz*cos(a))
        sub,xx,zz=at(x,z,wx,wz)
        rr=((xx*cos(a)+zz*sin(a))/rx)**2+((zz*cos(a)-xx*sin(a))/rz)**2
        val=(np.maximum(0,1-rr)**2 if not inner else np.maximum(0,1-abs(np.sqrt(rr)-inner)/(1-inner))**1.6)
        sub[:,:,i]+=val*power
    def fouling(x,z,r):
        layer(x,z-1,r*1.85,r*1.61,0,.83)
        layer(x,z+r*.68,r*1.42,r*.68,2,.62)
        for j in range(4):
            a=pr.uniform(0,6.283)
            layer(x+r*sin(a),z+r*cos(a),.35*r,.88*r,0,.31,a)
    for x in (342,872):
        for z in (122,146,339,363,421):fouling(x,z,6)
    for x,z,label,a in KNOBS:
        fouling(x,z,22)
        layer(x,z,42,39,1,.71)
        layer(x,z,31,31,1,.96,inner=.82)
        layer(x+2,z,29,28,2,.28,inner=.81)
        for j in range(4):
            q=pr.uniform(-2.8,2.8)
            layer(x+24*sin(q),z+24*cos(q),18,14,1,.55,q)
            layer(x+27*sin(q),z+27*cos(q),12,6,0,.51,q)
    for x in SWX:
        layer(x,87,32,54,1,.85)
        layer(x,87,20,20,1,.86,inner=.74)
        layer(x-2,86,21,24,0,.55,inner=.78)
        layer(x+4,82,19,42,0,.41,.07)
        layer(x,109,22,11,2,.67)
        layer(x-2,118,21,8,1,.51,-.25)
    for x in PORTS:
        fouling(x,98,11)
        layer(x,80,23,37,1,.71)
    for x in FUSES:
        fouling(x,389,16)
    for x in (397,448):
        layer(x-2,266,34,89,0,.55)
        layer(x,324,29,7,2,.73)
    for x in (MX-90,MX+90):
        for z in (MZ-90,MZ+90):fouling(x,z,7.1)
    for i in range(4):
        for j in range(6):
            fouling(EX+(i-1.5)*31,EZ+(2.5-j)*25,10.2)
    # Settling along inner seams and under the round flange.
    layer(MX,MZ,113,113,0,.72,inner=.852)
    layer(MX,MZ+1,106,106,2,.58,inner=.935)
    for z in (2,131,137,346,354,429):
        layer(CX,z,715,8,0,.48)
        layer(CX-13,z+3,712,3,2,.3)
    for x in (333,880):
        layer(x,209,14,372,0,.49)
    # Broken thumb swirls in polishing oil at the left trim pot, reset,
    # and the crew's battery note. This changes gloss more than colour.
    for x,z,angle in ((479,159,-.49),(360,180,.53),(569,122,.76),(670,374,-.82),(507,276,.32)):
        sub,xx,zz=at(x,z,13,18)
        u=xx*cos(angle)+zz*sin(angle);v=-xx*sin(angle)+zz*cos(angle)
        rr=((u-.038*v*v)**2+(v*.74)**2)**.5
        stripes=np.sin(rr*11.98+np.sin(1.86*v)+.77*np.cos(.45*u))
        mask=np.maximum(0,1-(u/9.6)**2-(v/13.4)**2)
        sub[:,:,1]+=np.maximum(stripes,.083)*mask*.79
        sub[:,:,0]+=mask*.12
    for j in range(68):
        x=pr.uniform(333,878);z=pr.uniform(100,425)
        layer(x,z,pr.uniform(3,21),pr.uniform(2,16),pr.choice((0,1,2)),pr.uniform(.09,.4),pr.random()*6)
    for j in range(315):
        x=pr.uniform(338,876);z=pr.uniform(57,425)
        layer(x,z,pr.uniform(.32,2.13),pr.uniform(.46,2.13),pr.choice((0,0,2)),pr.uniform(.14,1))
    def noise(size):
        # Bilinear value noise returns one float per texel.
        xx=np.arange(w,dtype='f')/size
        zz=np.arange(ht,dtype='f')/size
        ix=xx.astype('i');iz=zz.astype('i')
        xw=xx-ix.astype('f');zw=(zz-iz.astype('f'))[:,None]
        grid=nr.random((iz[-1]+2,ix[-1]+2),dtype='f')
        row=grid[:,ix]*(1-xw)+grid[:,ix+1]*xw
        return row[iz,:]*(1-zw)+row[iz+1,:]*zw
    grain=nr.random((ht,w),dtype='f')
    worn=noise(43)*.71+noise(13)*.57+noise(5)*.52+grain*.41
    data[:,:,0]*=np.maximum(.05,worn*1.84-1)
    data[:,:,1]*=np.maximum(.11,2.27-worn*1.24)
    data[:,:,2]*=np.maximum(0,worn*1.71-.87)
    data[:,:,2]+=np.maximum(0,grain-.986)*28
    data[:,:,3]=1
    np.clip(data,0,1,out=data)
    im=bpy.data.images.new('RACK_oil_and_dust',width=w,height=ht,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.reshape(-1))
    im.update();im.pack()
    return im

def patina():
    image=panel_masks()
    for key in ('sage','slate','graphite','lacquer'):
        mat=M[key]
        nt=mat.node_tree
        n=nt.nodes.new;ls=nt.links.new
        p=nt.nodes.get('Principled BSDF').inputs
        pos=n('ShaderNodeNewGeometry').outputs['Position']
        sep=n('ShaderNodeSeparateXYZ');ls(pos,sep.inputs[0])
        vec=n('ShaderNodeCombineXYZ');ls(sep.outputs[0],vec.inputs[0]);ls(sep.outputs[2],vec.inputs[1])
        uv=n('ShaderNodeVectorMath');uv.operation='MULTIPLY_ADD'
        ls(vec.outputs[0],uv.inputs[0])
        uv.inputs[1].default_value=(1000/(HI-LO),1000/WEAR_TOP,1)
        uv.inputs[2].default_value=(-LO/(HI-LO),-1000/WEAR_TOP,0)
        tex=n('ShaderNodeTexImage');tex.image=image;tex.extension='CLIP'
        ls(uv.outputs[0],tex.inputs[0])
        xyz=n('ShaderNodeSeparateXYZ')
        ls(tex.outputs[0],xyz.inputs[0])
        c=p['Base Color'].links[0].from_socket
        rough=p['Roughness'].links[0].from_socket
        for j,(shade,k) in enumerate([((.39,.33,.264,1),.12),((.78,.78,.76,1),-.28),((1.72,1.5,1.24,1),.23)]):
            mix=n('ShaderNodeMixRGB');mix.blend_type='MULTIPLY'
            ls(xyz.outputs[j],mix.inputs[0]);ls(c,mix.inputs[1]);mix.inputs[2].default_value=shade
            c=mix.outputs[0]
            add=n('ShaderNodeMath');add.operation='MULTIPLY_ADD'
            add.inputs[1].default_value=k
            ls(xyz.outputs[j],add.inputs[0]);ls(rough,add.inputs[2]);rough=add.outputs[0]
        ls(c,p['Base Color'])
        clamp=n('ShaderNodeClamp');clamp.inputs[1].default_value=.147;clamp.inputs[2].default_value=.89
        ls(rough,clamp.inputs[0]);ls(clamp.outputs[0],p['Roughness'])

def aged_ivory():
    # Warming at the edge of the glass, old speckled enamel, vignetting.
    nt=M['dial'].node_tree
    n=nt.nodes.new;ls=nt.links.new
    p=nt.nodes.get('Principled BSDF').inputs
    pos=n('ShaderNodeNewGeometry').outputs['Position']
    radial=n('ShaderNodeVectorMath')
    radial.operation='DISTANCE'
    ls(pos,radial.inputs[0]);radial.inputs[1].default_value=base.METER
    rr=n('ShaderNodeValToRGB')
    ls(radial.outputs[1],rr.inputs[0])
    ramp=rr.color_ramp
    ramp.elements[0].color=(.61,.373,.163,1)
    ramp.elements[1].position=.0845;ramp.elements[1].color=(2.07,.689,.117,1)
    ramp.elements.new(.064).color=(.83,.498,.214,1)
    ramp.elements.new(.077).color=(1.23,.583,.124,1)
    grain=n('ShaderNodeTexNoise')
    ls(pos,grain.inputs['Vector'])
    grain.inputs['Scale'].default_value=1830
    grain.inputs['Roughness'].default_value=.71
    grain.inputs['Detail'].default_value=2
    age=n('ShaderNodeValToRGB')
    ls(grain.outputs[0],age.inputs[0])
    age.color_ramp.elements[0].position=.219;age.color_ramp.elements[0].color=(.36,.261,.151,1)
    age.color_ramp.elements[1].position=.67;age.color_ramp.elements[1].color=(1.12,1.1,1.12,1)
    age.color_ramp.elements.new(.366).color=(.94,.93,.88,1)
    for target,c in [('Base Color',p['Base Color'].links[0].from_socket),('Emission Color',rr.outputs[0])]:
        fac=n('ShaderNodeMixRGB')
        fac.blend_type='MULTIPLY';fac.inputs[0].default_value=.83
        ls(c,fac.inputs[1]);ls(age.outputs[0],fac.inputs[2]);ls(fac.outputs[0],p[target])


def flake(x,z,h,w,d,m,a=0,n=12,rough=.38):
    u=local(x,z,a)
    poly([u(w*r*sin(-q*TAU/n),d*r*cos(-q*TAU/n))
          for q,r in enumerate(rng.uniform(1-rough,1+rough) for j in range(n))],h,m)

def chip(x,z,h,w,d):
    a=rng.uniform(-.37,.37)
    flake(x,z,h+.109,w,d,'umber',a)
    flake(x,z+.086,h+.141,w*.81,d*.8,'gun',a)
    flake(x+w*.12,z-.056,h+.176,w*.57,d*.45,'tin',a)
    for j in range(14):
        u=x+rng.gauss(0,w*1.11);v=z+rng.gauss(0,d*.91)
        flake(u,v,h+.101+.0033*j,rng.uniform(.11,.61),rng.uniform(.089,.37),
              rng.choice(('steel','dust','umber','gun')),a,6)

def slip(x,z,h,a,length):
    start=22 if (x,z) in [k[:2] for k in KNOBS] else 11 if z in (87,98) else 5.6
    phase=rng.uniform(0,6)
    for j in range(3):
        u=rng.gauss(0,.23)+.31*j
        line=[];width=[]
        for k in range(15):
            t=k/14
            r=start+length*t*(1-j*.187)
            v=u+.08*sin(phase+3.1*k)+t*t*1.3
            line.append((x+r*sin(a)+v*cos(a),z+r*cos(a)-v*sin(a)))
            width.append((.32 if j==0 else .165)*(1-.748*t))
        ribbon(line,width,h+.119+j*.0091,'tin' if j!=1 else 'umber',.34)
        if not j:
            ribbon([(u,v-.139) for u,v in line],[w*.6 for w in width],h+.132,'gun',.32)
    for i in range(3):
        r=start+rng.uniform(1,length*.58)
        flake(x+r*sin(a),z+r*cos(a),h+.153+i*.002,.16,.31,'steel',a,5)

def scuffs(x,z,h,r1,r2,n,bright=False):
    # Scratches follow the arc of travel, then break where pressure comes off.
    for j in range(n):
        r=rng.uniform(r1,r2)
        a=rng.uniform(0,TAU)
        span=rng.uniform(.026,min(.75,16/r))
        skew=rng.uniform(-.5,.5)
        k=rng.randint(3,11)
        pts=[]
        for i in range(k+1):
            q=a+span*i/k
            rr=r+skew*i/k+rng.uniform(-.08,.08)
            pts.append((x+rr*sin(q),z+rr*cos(q)))
        ribbon(pts,[rng.uniform(.071,.21)*sin((j+.31)*pi/(k+.68))**.5 for j in range(k+1)],
               h+.082+.00029*j,rng.choice(('tin','gun','nickel','steel') if bright else ('nickel','adhesive','gun','umber')),.33)

def enamel(x,z,h,a):
    # Hairline splits where the fixing has strained the vitreous finish.
    for i in range(5):
        q=a+rng.uniform(-.61,.61)
        r=rng.uniform(3.9,4.6)
        s=1 if i%2 else -1
        pts=[(x+r*sin(q),z+r*cos(q))]
        for j in range(rng.randint(4,9)):
            q+=rng.uniform(-.68,.68)-s*.044
            dx=rng.uniform(.57,1.56)
            pts.append((pts[-1][0]+dx*sin(q),pts[-1][1]+dx*cos(q)))
            if j%3==0:
                u,v=pts[-1]
                ribbon([(u,v),(u+.82*sin(q+1.3),v+.82*cos(q+1.3)),(u+1.5*sin(q+.89),v+1.08*cos(q+.89))],[.14,.11,.031],h+.13+i*.005,'umber')
        ribbon(pts,[.195-.14*j/len(pts) for j in range(len(pts))],h+.172+i*.004,'umber',.4)
        flake(*pts[0],h+.145+i*.004,.49,.37,'umber',q,7)
        flake(*pts[0],h+.158+i*.004,.277,.21,'gun',q,7)
    for i in range(32):
        q=a+rng.uniform(-1.33,1.33)
        r=3+rng.random()**3*9
        flake(x+r*sin(q),z+r*cos(q),h+.063+i*.0017,.22,.14,rng.choice(('dust','umber','adhesive')),q,5)

def crescent(x,z,h,r,a,s):
    pts=[]
    for j in range(29):
        q=a+s*j/28
        r1=r+rng.uniform(.16,.52)
        pts.append((x+r1*sin(q),z+r1*cos(q)))
    ribbon(pts,[.86*sin(pi*j/28)**.5 for j in range(29)],h+.074,'umber',.63)
    for j in range(int(r*1.3+14)):
        q=a+s*rng.random()
        r1=r+.19+rng.expovariate(1.16)
        flake(x+r1*sin(q),z+r1*cos(q),h+.086+j*.0005,rng.uniform(.08,.31),rng.uniform(.09,.41),
               rng.choice(('dust','fibres','umber','gun','adhesive')),q,6)

def weathered_rim():
    x,z=MX,MZ
    # Rolled edge of anodized aluminium, repeatedly removed to change lamps.
    for j in range(39):
        q=rng.uniform(0,TAU)
        r=rng.choice((88.95,89.04,89.12))
        flake(x+r*sin(q),z+r*cos(q),48.30+.0015*j,rng.uniform(.64,2.67),rng.uniform(.16,.47),
              rng.choice(('nickel','steel','gun','bronze')),q)
        for i in range(9):
            a=q+rng.gauss(0,.021)
            rr=r+rng.uniform(-.39,.71)
            flake(x+rr*sin(a),z+rr*cos(a),48.225+.0023*i,rng.uniform(.12,.81),rng.uniform(.082,.22),
                  rng.choice(('tin','gun','nickel')),a,7)
    scuffs(x,z,48.148,87.4,89.33,69,True)
    # Lower rim serves as a dust trap.
    for j in range(104):
        q=rng.gauss(pi,.66);r=rng.uniform(80.2,83.03)
        flake(x+r*sin(q),z+r*cos(q),MH+.157+j*.001,rng.uniform(.079,.38),rng.uniform(.09,.21),
              rng.choice(('umber','fibres','adhesive')),q,5)
    for j in range(48):
        q=rng.uniform(0,TAU);r=rng.uniform(17,79)
        flake(x+r*sin(q),z+r*cos(q),MH+.091+j*.001,rng.uniform(.071,.27),rng.uniform(.08,.25),
              rng.choice(('fibres','adhesive','dust')),q,6)
    enamel(x-36,z-42,MH,-1.78)
    enamel(x+36,z-42,MH,2.45)
    scuffs(x,z-52,MH+2,6.6,7.43,17,True)
    flush('Replaced_dial_lamp_wear')

def ledge_dust(z,h,x0,x1,num):
    # Dust sitting on a horizontal ledge, with a few lint fibres.
    for j in range(num):
        x=rng.uniform(x0,x1)
        t=rng.uniform(.25,h-.17)
        r=rng.uniform(.081,.387)*(1.36 if j%4 else .7)
        pts=[(x+r*sin(q*TAU/5),z+r*.07,t+r*cos(q*TAU/5)) for q in range(5)]
        pts.append((x,z+r*1.49,t+.13*r))
        k=B.vertices(pts)
        m=rng.choice(('dust','paper','umber','fibres','tin','rubber'))
        for i in range(5):B.face((k+i,k+(i+1)%5,k+5),m)
        if j%10==0:
            tube([(x-1.7,z+.06,t),(x-.7,z+.32,t+.44),(x+.56,z+.6,t),(x+2.46,z+.21,t-.32)],
                 [.033,.087,.069,.044],'fibres' if j%3 else 'bone',4)

def wear():
    for args in CHIPS:chip(*args)
    for args in CRESCENTS:crescent(*args)
    for args in SCARS:slip(*args)
    for x,z,tag,angle in KNOBS:
        scuffs(x,z,0,21,31,49)
        scuffs(x,z,28.54,5.6,9.4,8)
        scuffs(x,z,28.29,10.18,11.33,7,True)
    for x in (342,872):
        for z in (122,146,339,363):
            scuffs(x,z,0,4.7,8.9,12,True)
    for z in (152,332):
        for x in (526,706):
            scuffs(x,z,6,6.39,10.95,28,True)
    # Loss of printing where gloved fingers brush the face.
    for x,z,w,h,m in [(367,122,14,.22,'slate'),(495,122,13,.22,'slate'),(575,122,16,.22,'slate'),
                      (387,158,15,.19,'sage'),(458,158,15,.19,'sage'),(EX-16,EZ+81.7,12,4.29,'graphite')]:
        for j in range(16):
            flake(x+rng.uniform(-w*.69,w*.48),z+rng.uniform(-2.44,1.63),h+j*.00091,rng.uniform(.22,.88),rng.uniform(.12,.54),m,.19,7)
    flush('Chipping_and_abrasion')
    # Folded return on the bottom drawer.
    box(CX,129.2,8.3,499,4.2,10,'graphite',1.1,.76)
    box(CX,130.4,8.42,493,.53,.39,'gun')
    ledge_dust(131.25,7.5,359,855,DUST_N)
    ledge_dust(323.47,6.1,381,412,37)
    ledge_dust(323.47,6.1,431,463,28)
    ledge_dust(332.46,2.59,740,872,57)
    for i in range(243):
        x=rng.uniform(361,852);z=rng.gauss(130.6,.23)
        flake(x,z,8.45+i*.00021,rng.uniform(.063,.72),rng.uniform(.073,.23),
              rng.choice(('umber','dust','fibres','nickel','paper')),rng.uniform(-.35,.35),6)
    flush('Drawer_lip_and_fibres')
    weathered_rim()


def batch_type():
    """Bake the built-in vector font into the same mm system as the hardware.
    Keep a separate mesh per assembly. Ink on enamel is thin, the pressed
    legends on the lower bank have a few hundredths of a mm of relief.
    """
    groups=defaultdict(list)
    for ob in LETTERS:
        x=ob.location.x*1000;z=(ob.location.z-1)*1000
        if z<134:key='Breaker_and_patch_engraving'
        elif z>433:key='Receiver_inscriptions'
        elif z>350:key='Service_plates'
        elif x<510:key='Diversity_scale'
        elif x<720:key='Dial_lettering'
        else:key='Annunciator_labels'
        groups[key].append(ob)
    bymat={v:k for k,v in M.items()}
    for key,obs in groups.items():
        for ob in obs:
            # to_mesh() works without updating another package's depsgraph.
            cu=ob.data
            ink=bymat[cu.materials[0]]
            if key not in ('Receiver_inscriptions','Dial_lettering'):
                cu.extrude=.000084 if key!='Service_plates' else .000052
            me=ob.to_mesh()
            k=len(B.v)
            loc=ob.location.copy()
            loc.y+=cu.extrude
            tr=ob.rotation_euler.to_matrix()
            for vert in me.vertices:
                q=vert.co.copy()
                q.x*=ob.scale.x
                B.v.append(loc+tr@q)
            for face in me.polygons:
                # Tessellated font curves sometimes emit collinear triangles.
                if face.area>1e-14:
                    B.face(tuple(k+j for j in face.vertices),ink)
            ob.to_mesh_clear()
            bpy.data.objects.remove(ob,do_unlink=True)
            bpy.data.curves.remove(cu)
        flush(key)
    LETTERS.clear()


def battery_interlock():
    # Folding retainer between both sides of the BATT handle. When raised,
    # the lever clears the yoke. A torsion spring seats it against the stops.
    x,z=535,87
    for side in (-1,1):
        xx=x+side*19.82
        box(xx,z-6,54.1,8.4,13.2,8.42,'gun',2.13,.83)
        disk(xx,z-6,55.34,3.66,2.4,'nickel',32,.38)
        drive(xx,z-6,56.6,2.62,'steel',True,-.42+side*.15)
        tube([(xx,z-9,45.5),(xx,z-6,42.1),(xx,z-6,33)],
             [2.5,2.5,2.26],'nickel',12)
    # Two stop lugs, a spring and a recessed roll pin.
    tube([(x-22,z-6,34.7),(x+22,z-6,34.7)],2,'steel',18)
    for dx in (-13,13):
        tube([(x+dx-2,z-6,34.7),(x+dx+2,z-6,34.7)],3.3,'bronze',14)
    coil=[]
    for i in range(113):
        q=TAU*i/13
        coil.append((x-6.72+i*.12,z-6+3.1*cos(q),34.7+3.1*sin(q)))
    tube([(x-13,z-10,36)]+coil+[(x+10,z-3,30.2)],.63,'steel',7)
    # Insulated catch on its head and flattened thumb tab.
    pts=spline([(x-13,z-6,34.7),(x-12,z-2,34.7),(x-10,z+1.9,38.8),
                (x-7,z+3.1,40),(x+8,z+3.1,40),(x+11,z+1.9,39),
                (x+12,z-2,34.7),(x+13,z-6,34.7)],4)
    tube(pts,1.91,'nickel',12)
    tube(pts[11:18],2.31,'oxblood',16)
    box(x,z+1.2,44.1,12,4.51,3.68,'oxblood',1.21,.46)
    for i in range(5):
        box(x+2*i-4,z+1.2,44.6,1.21,3.54,1.03,'red',.28,.14)
    flush('Battery_retainer')

def switch_detail():
    # Retain the factory metal caps on 1 and 4. Insulating end caps are a
    # mix of loose ribbed rubber, worn amber phenolic and one red spare.
    for j,x in enumerate(SWX):
        z=87
        k=1 if j in (0,2,4) else -1
        for side in (-1,1):
            for row in (-1,1):
                fastener(x+11.38*side,z+21.81*row,2.24,1.61,'gun',False,True)
        def axis(u):
            return x,z+k*(2+.521*(u-19)),u
        if j in (1,2,5):
            color={1:'ebony',2:'plastic',5:'red'}[j]
            heights=[29.76,30.1,32,39.76,41.89,42.5,42.96]
            tube([axis(u) for u in heights],(4.2,4.72,5.28,5.74,5.41,4.83,4.11),color,24)
            for i in range(4):
                u=32.3+i*2.24
                tube([axis(u-.34),axis(u),axis(u+.38)],(5.31+.13*i,5.74+.13*i,5.38+.13*i),color,24)
            if j==5:
                tube([axis(40),axis(41.44)],5.87,'bone',24)
        else:
            tube([axis(37.82),axis(38.7)],4.52,'gun',20)
            tube([axis(41.47),axis(41.76)],2.31,'nickel',20)
        # Texture the nut and stud, leave the red replacement boot clean.
        if j!=3:
            for i in range(12):
                q=TAU*i/12+.17*j
                tick(x,z,6.09,q,10.32,11.16,.39,'gun')
        for i in range(13):
            a=rng.uniform(-1.31,1.31)
            r=rng.uniform(12.1,12.86)
            flake(x+r*sin(a),z+r*cos(a),2.39+.0021*i,rng.uniform(.14,.42),rng.uniform(.11,.28),
                  rng.choice(('dust','umber','tin')),a,7)
    flush('Lever_caps')

def bar_mask():
    # Front diffusers over three dies in each element, an older mould
    # and a finer replacement, plus print-through of the contact lands.
    import numpy as np
    nr=np.random.default_rng(8153)
    pr=random.Random(418)
    ww=408;dd=40
    arr=np.ones((18*dd,2*ww,4),'f')
    for col in range(2):
        for j in range(18):
            piece=arr[dd*j:dd*(j+1),ww*col:ww*(col+1)]
            x=(np.arange(ww)[None,:]+.5)/ww*51-25.5
            z=((np.arange(dd)[:,None]+.5)/dd-.5)*4.98
            mat=nr.normal(0,1,(dd,ww))
            d=np.maximum(abs(x)/11,abs(z)/(1.88 if col==0 else 1.71))
            glow=np.zeros_like(d)
            for i in range(3):
                u=x+(i-1)*6.21+pr.uniform(-.24,.24)
                v=z+pr.uniform(-.18,.18)
                glow+=np.exp(-(u/3.16)**2-(v/1.31)**2)*pr.uniform(.41,.78)
            fac=.38+glow+.037*mat+.035*np.cos(x*9.51)
            fac*=np.clip(1.-d**5,.13,1)
            fac+=.09*np.exp(-((z+.98)/.28)**2)
            piece[:,:,0]=fac
            piece[:,:,1]=glow
            piece[:,:,2]=.247+.046*mat+.074*np.cos(x*9.51)
    return packed_raster('Diffusion_louvers',arr)

def bar_shader(mat,rgb):
    nt=mat.node_tree
    p=nt.nodes['Principled BSDF'].inputs
    n=nt.nodes.new;ls=nt.links.new
    tc=raster_node(nt,BAR_RASTER,422.5,226+8.5*4.98,102,18*4.98)
    ch=n('ShaderNodeSeparateXYZ');ls(tc,ch.inputs[0])
    ls(ch.outputs[2],p['Roughness'])
    p['Coat Weight'].default_value=.29
    p['Coat Roughness'].default_value=.13
    mix=n('ShaderNodeMixRGB')
    mix.inputs[1].default_value=(.023*rgb[0],.024*rgb[1],.024*rgb[2],1.)
    mix.inputs[2].default_value=(*rgb,1)
    ls(ch.outputs[0],mix.inputs[0])
    core=n('ShaderNodeMixRGB');core.blend_type='ADD'
    core.inputs[2].default_value=(.106,.17,.093,1.)
    ls(ch.outputs[1],core.inputs[0]);ls(mix.outputs[0],core.inputs[1])
    ls(core.outputs[0],p['Emission Color'])
    off=n('ShaderNodeMixRGB');off.blend_type='MULTIPLY'
    off.inputs[0].default_value=.82
    off.inputs[1].default_value=tuple(1.51*v for v in p['Base Color'].default_value[:3])+(1,)
    ls(ch.outputs[0],off.inputs[2]);ls(off.outputs[0],p['Base Color'])

def selector_inserts():
    material('walnut',(.19,.064,.029),.277,.16,'rubber')
    material('oldIvory',(.534,.448,.291),.278,.19,'rubber')
    # Replacement moulded skirt and turned insert on squelch. Nut retains
    # a slotted D shaft. The line is part of this cap, aligned to the pot.
    x,z,a=458,183,radians(53)
    turn(x,z,[(11.81,27.16),(11.83,28.64),(11,29.18),(10.75,29.31),
              (10.21,29.36),(9.96,29.14),(9.64,29.47),(8.99,29.64)],'oldIvory',64)
    ring(x,z,29.88,8.64,5.56,.61,'bronze',64,.21)
    disk(x,z,30.02,7.44,.81,'nickel',64,.43)
    disk(x,z,30.24,5.78,.54,'gun',60,.32)
    disk(x,z,30.72,5.46,.73,'walnut',56,.35)
    drive(x,z,31.09,3.39,'bronze',True,a+.51,True)
    tick(x,z,30.17,a,5.84,11.22,1.91,'oxblood')
    for j in range(27):
        q=TAU*j/27+.23
        if abs(q-a)<.18: continue
        tick(x,z,29.76,q,9.05,9.34,.37,'umber')
    for j in range(49):
        q=rng.uniform(0,TAU)
        rr=rng.uniform(7.67,9.62)
        flake(x+rr*sin(q),z+rr*cos(q),29.89+.0011*j,rng.uniform(.11,.53),.13,
              rng.choice(('umber','bronze','gun','nickel')),q,7)
    # Silver strip flush in the Bakelite of a second, differently built cap
    x,z=843,389
    ring(x,z,29.08,11.1,9.63,1.62,'nickel',56,.39)
    ring(x,z,29.15,9.88,9.34,1,'gun',56,.14)
    tick(x,z,29.23,radians(-86),8.71,11.3,2.31,'bone')
    for x,z,label,angle in KNOBS:
        # Chipped index paint, dust rim and little deposits inside grooves
        q=radians(angle)
        h=28.74 if x!=458 else 30.21
        for j in range(8):
            t=rng.uniform(6.1,11.06);b=q+rng.choice((-.87,.81))/t
            flake(x+t*sin(b),z+t*cos(b),h+.002*j,.24,.37,'umber' if j%2 else 'gun',b,6)
        for j in range(23):
            t=rng.uniform(19.52,20.24);q=rng.uniform(-1.62,1.36)
            flake(x+t*sin(q),z+t*cos(q),3.57+.0021*j,rng.uniform(.17,.59),.21,
                   rng.choice(('umber','gun','bronze','fibres')),q,7)
    flush('Retrofitted_caps')

def maintenance_tag():
    # Crimped linen tag, laced to the lower telltale panel. The lower
    # eyelet and stock are in front of the cabinet, behind the patch cords.
    px,pz=EX-66,EZ-87
    top=(px,pz,6.47)
    x,z=px+4.1,pz-34.81
    a=-.119
    uv=local(x,z,a)
    eye=uv(.05,9.41)
    for j,path in enumerate([
        [(px-1.8,pz+1.18,6.1),(px-3.1,pz+.31,7.6),(px-3,pz-2.89,9.38),(px-.8,pz-9.6,11.41),(*uv(-1.49,12.5),12.4),(*eye,11.67)],
        [(px+1.8,pz+1,6.1),(px+3.16,pz-.04,7.37),(px+3.31,pz-4.19,9.29),(px+5.21,pz-12,10.63),(*uv(1.36,12.7),12.37),(*eye,11.57)]]):
        pts=spline(path,6)
        tube(pts,.381,'fibres',6)
        tube([(p.x+.34*cos(k*2.7),p.y,p.z+.34*sin(k*2.7)) for k,p in enumerate(pts)],.141,'paper',5)
    outline=[(-8.31,9.91),(-4.45,14.38),(4.03,14.2),(8.27,10.4),(8.4,-10.8),
             (7.7,-10.94),(8.37,-11.47),(8.19,-13.99),(1.14,-13.8),(-1.36,-13.5),
             (-2.71,-13.96),(-7.87,-14.24),(-8.31,-13.11)]
    for j,h in enumerate((10.61,11.28)):
        k=B.vertices((*uv(u,v),h) for u,v in outline)
        if j:bridge(k-len(outline),k,len(outline),'fibres',False)
        B.face(tuple(reversed(range(k,k+len(outline)))),'paper')
    disk(*eye,11.48,2.41,1.1,'fibres',28,.18)
    disk(*eye,11.56,2.03,.92,'bronze',28,.24)
    disk(*eye,11.68,1.16,.27,'ink',20)
    ring(*eye,11.91,1.79,1.26,.53,'brass',24,.17)
    for i in range(3):
        tube([(*uv(-1.53+i*1.51,14.3),12.31),(*uv(-1.2+i*.86,11.55),12.67),
              (*uv(-.66+i*.51,9.57),11.84)],.34,'fibres',6)
    for v,w in ((5.4,.4),(-9.18,1.57),(-11.09,.59)):
        box(*uv(0,v),11.41,16.24,w,.23,'cobalt',a=a)
    penned(*uv(.6,-1.79),11.54,'B2',a,6.62)
    for i in range(47):
        v=rng.uniform(-13.1,11.41)
        u=rng.choice((-1,1))*rng.uniform(6.59,7.89)
        flake(*uv(u,v),11.32+i*.0014,.21,.38,rng.choice(('adhesive','fibres','dust')),a,7)
    ob=flush('Patch_record_B2',top)
    for f in range(1,121,2):
        t=max(0,f-DIP)
        theta=.031*sin(.297*f+.93)+.012*sin(.73*f)+.081*sin(.62*t)*exp(-t/14)
        ob.rotation_euler.y=theta
        ob.rotation_euler.z=-.086*sin(.29*f)
        ob.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
        ob.keyframe_insert(data_path='rotation_euler',index=2,frame=f)

def pilot_rework():
    # Inspection lacquer dabs and a paint pencil arrow to the replacement.
    for i,(x,z,h,q) in enumerate([(872,339,3.97,.94),(706,332,11.04,-.6),(739,325,6.49,.94),
                         (871,151,6.44,.1),(397+13.51,218.5,8.51,.84),(872,363,4.07,.38)]):
        m=('amber','oxblood','teal','amber','red','teal')[i]
        r=1.83 if i!=4 else .79
        for j in range(6):
            t=q+rng.uniform(-.21,.16)
            flake(x+r*sin(t),z+r*cos(t),h+.011*j,.52,.7,m,t,8)
    # Longitudinal tool scoring and a protected patch of original green.
    for x,z in ((447,171),(478,240),(787,331),(505,154),(701,144)):
        for j in range(3):
            uv=local(x,z,.27+j*.18)
            ribbon([uv(-4,-.04),uv(0,.11),uv(5.71,.29)],(.07,.24,.08),.13+.01*j,
                   'tin' if j==1 else 'gun')
    for i in (2,5,11,12,18,19):
        x,z=pilot_centre(i)
        a=rng.uniform(-1.41,1.31)
        for j in range(2):
            t=a+j*.091
            tick(x,z,12.14,t,7.45,8.57,.42,'red' if i in (5,18) else 'teal')
    flush('QC_marks')

def ladder_trim():
    for n in range(2):
        x=397+51*n
        # Edge guides and a tiny recessed divider between every pair of LEDs.
        for s in (-1,1):
            box(x+11.67*s,268.4,8.56,.64,90.57,1.74,'gun',.29,.21)
            box(x+s*18.42,267.8,7.31,.38,100.8,.62,'nickel')
            for z in (223.51,313.23):
                box(x+12*s,z,8.37,1.79,1.82,1.65,'gun',.5,.17)
        for j in range(19):
            z=223.51+j*4.98
            box(x,z,7.83,22.79,1.07,1.23,'plastic',.29,.21)
        for j in range(56):
            # Scrapes and flecks on the phenolic frame.
            side=rng.choice((-1,1))
            x1=x+side*rng.uniform(13.04,18.44)
            z1=rng.uniform(215,321)
            flake(x1,z1,7.16+.002*j,rng.uniform(.09,.37),rng.uniform(.13,.48),
                  rng.choice(('gun','adhesive','dust','umber')),rng.uniform(-.64,.56),7)
    flush('Bargraph_mask')


# The drawer-to-frame bonding jumpers are woven flat tinned copper, one
# with an older faded sleeve. Centres go to actual mounting screws.
def bond(points,old=False):
    path=resample(spline(points,7),164)
    count=len(path)
    frames=[]
    for j,p in enumerate(path):
        t=(path[min(j+1,count-1)]-path[max(j-1,0)]).normalized()
        n=Vector((0,0,1))
        w=t.cross(n).normalized()
        f=w.cross(t)
        frames.append((w,f))
    def uv(i,u,v):
        return path[i]+frames[i][0]*u+frames[i][1]*v
    # Oblong textile core, then alternating diagonal strands.
    for i in range(count):
        k=B.vertices([uv(i,-3.1,-.53),uv(i,-3.1,.53),uv(i,3.1,.53),uv(i,3.1,-.53)])
        if i:bridge(k-4,k,4,'gun',False)
    for j in range(9):
        row=[]
        for i in range(count):
            p=i*.041+j/9
            u=3.57*(1-4*abs(p%1-.5))
            side=1 if p%1<.5 else -1
            row.append(uv(i,u,.894+.333*cos(TAU*p*9)*side))
        tone=('bronze' if old and j%3 else 'nickel') if j%2 else 'steel'
        tube(row,.384,tone,5)
    for j in [0,count-1]:
        k=1 if j==0 else -1
        x,z,h=path[j]
        ring(x,z,h+1.16,6.7,4.67,2.31,'bronze' if old else 'nickel',36,.39)
        for i in range(2,17):
            s=j+i*k
            ix=B.vertices([uv(s,-3.86,-1.25),uv(s,-3.86,1.23),uv(s,3.86,1.23),uv(s,3.86,-1.25)])
            if i!=2:bridge(ix-4,ix,4,'bronze' if old else 'steel',False)
        for i in range(14,34):
            s=j+i*k
            ix=B.vertices(uv(s,4.91*cos(q*TAU/12),1.91*sin(q*TAU/12)) for q in range(12))
            if i!=14:
                shade=('amber' if i in (20,21,26,27) else 'teal') if not old else ('rubber' if i not in (20,24) else 'gun')
                bridge(ix-12,ix,12,shade)
    flush('Earth_shunts')

def bonds():
    x=LO+14.6
    bond([(x,Z0+21+8*40.66,4.4),(x-3,312,11),(x,284,17),
          (323,275,21),(335,277,20),(341,298,13),(342,326,7),(342,339,.8)],True)
    x=HI-13.4
    bond([(872,122,.78),(876,113,6),(879,100,15),(888,94,23),
          (900,102,21),(x+1.5,128,13),(x,Z0+21+4*40.66,4.4)])


def dial_crystal():
    # Shallow optical return from just the curved upper edge of the meter's
    # own crystal. Keep the central ray path and the entire working range of
    # the hand perfectly clear. Surface wipe and the print are in the return.
    import numpy as np
    n=550
    u=(np.arange(n,dtype='f')+.5)*170/n-85
    x=u[None,:];z=u[:,None]
    r=np.hypot(x,z);q=np.arctan2(x,z)
    nr=np.random.default_rng(184061)
    salt=nr.standard_normal((n,n),dtype='f')
    mask=np.clip((r-56)/19,0,1)**1.53
    mask*=np.clip(np.minimum(q+1.6,1.08-q)*3.65,0,1)
    # A partial greasy print where the lamp fitter held the instrument.
    u=.71*(x+53.1)+.704*(z-48)
    v=.71*(z-48)-.704*(x+53.1)
    d=np.hypot((u+.025*v*v)*1.46,v)
    print_ring=np.clip(.58+.47*np.cos(d*9.3+.65*np.sin(.49*v)+.21*salt),0,1)
    grease=print_ring*np.exp(-(d/13)**4)
    arr=np.ones((n,n,4),'f')
    arr[:,:,0]=mask*(.067+.015*salt+.27*grease)
    arr[:,:,1]=.115+.018*salt+.29*grease+.048*np.sin(r*3)
    arr[:,:,2]=mask*grease
    mat=material('Crystal_return',(.47,.554,.658),.18)
    nt=mat.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    node=nt.nodes.new;ls=nt.links.new
    src=raster_node(nt,packed_raster('Thumb_on_crystal',arr),MX,MZ,170,170)
    sep=node('ShaderNodeSeparateXYZ');ls(src,sep.inputs[0])
    refl=node('ShaderNodeBsdfAnisotropic')
    refl.inputs['Color'].default_value=(.68,.815,.954,1.)
    ls(sep.outputs[1],refl.inputs['Roughness'])
    clear=node('ShaderNodeBsdfTransparent')
    mix=node('ShaderNodeMixShader')
    ls(sep.outputs[0],mix.inputs[0])
    ls(clear.outputs[0],mix.inputs[1]);ls(refl.outputs[0],mix.inputs[2])
    ls(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    for i in range(111):
        a=-1.6+2.68*i/110
        k=B.vertices((MX+r*sin(a),MZ+r*cos(a),44.17-.0135*(r-56)-.0046*(r-56)**2)
                     for r in (56,59,62.5,66,69.5,73,76,79,82.55))
        if i:
            for u in range(8):B.face((k-9+u,k+u,k+1+u,k-8+u),'Crystal_return',True)
    ob=flush('Crown_of_instrument_crystal')
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.visible_glossy=False
    ob.visible_volume_scatter=False

def fired_legend():
    # Fine pits where the transfer has worn through, in clusters on ink
    # strokes. Bare spots pick up the same warm light as the dial.
    x,z,h=MX,MZ,MH
    for i in range(61):
        q=radians((i-30)*118/30)
        for j in range(rng.randrange(0,5)):
            r=rng.uniform(57.41,62.7)
            dx=rng.gauss(0,.42 if i%10==0 else .212)
            flake(x+sin(q)*r+cos(q)*dx,z+cos(q)*r-sin(q)*dx,h+.251+.005*j,
                  rng.uniform(.067,.238),rng.uniform(.07,.17),'dial',q,6)
        if i%10==0:
            for j in range(41):
                xx=x+70.93*sin(q)+rng.uniform(-6,6)
                zz=z+70.93*cos(q)+rng.uniform(-5.13,5.13)
                flake(xx,zz,h+.353+.001*j,rng.uniform(.081,.267),rng.uniform(.067,.173),
                      'dial',rng.uniform(-.53,.61),6)
    for i in range(47):
        flake(x+rng.uniform(-15,15),z+rng.uniform(20,29),h+.41+i*.002,.13,.22,'dial',.31,6)
    for j in range(4):
        # More wear just outside the zeroing screw
        q=rng.uniform(.9,2.6)
        r=8.54+1.8*rng.random()
        pts=[]
        for k in range(12):
            theta=q+.062*k
            pts.append((x+r*sin(theta),z-52+r*cos(theta)))
        ribbon(pts,.127,h+.29+.003*j,'fibres',.48)
    # Faint, incomplete incoming inspection stamp on the old ceramic
    # plate. Little offset where the rubber stamp hit the nut.
    material('carmine',(.413,.135,.089),.71,.03,'paper')
    uv=local(x-51.52,z-45.51,-.34)
    for i in range(6):
        q=TAU*i/6
        pts=[uv(6.34*sin(t-.34),6.34*cos(t-.34)) for t in (q,q+TAU/6)]
        ribbon(pts,.33,h+.24,'carmine',.32)
    text(*uv(0,.12),h+.25,'07',5.5,'carmine',-.34,wide=.95)
    for i in range(122):
        flake(*uv(rng.uniform(-6.8,6.8),rng.uniform(-5.9,5.9)),h+.31+i*.0011,
              rng.uniform(.12,.57),rng.uniform(.14,.35),'dial',.43,7)
    flush('Scale_letterpress')

def paper_grain():
    # Stock yellows at its exposed edge. Fibre lines, scuffed adhesive and
    # soft graphite are most obvious on the handwritten service date.
    for m in ('paper','bone','biro'):
        nt=M[m].node_tree
        n=nt.nodes.new;ls=nt.links.new
        p=nt.nodes['Principled BSDF'].inputs
        coord=n('ShaderNodeNewGeometry').outputs['Position']
        vec=n('ShaderNodeVectorMath');vec.operation='MULTIPLY'
        vec.inputs[1].default_value=(.41,1,1);ls(coord,vec.inputs[0])
        grain=n('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value=1980
        grain.inputs['Detail'].default_value=2.7
        ls(vec.outputs[0],grain.inputs[0])
        crease=n('ShaderNodeTexNoise')
        crease.inputs['Scale'].default_value=139
        crease.inputs['Detail'].default_value=5.8
        ls(coord,crease.inputs[0])
        col=n('ShaderNodeMixRGB');col.blend_type='MULTIPLY';col.inputs[0].default_value=1
        ls(crease.outputs[0],col.inputs[1]);ls(grain.outputs[0],col.inputs[2])
        ramp=n('ShaderNodeValToRGB');ls(col.outputs[0],ramp.inputs[0])
        base=p['Base Color'].default_value
        a,b=ramp.color_ramp.elements
        a.position=.083;b.position=.46
        a.color=tuple(base[j]*v for j,v in enumerate((.685,.619,.483)))+(1,)
        b.color=tuple(base[j]*v for j,v in enumerate((1.27,1.31,1.46)))+(1,)
        ls(ramp.outputs[0],p['Base Color'])
        bump=n('ShaderNodeBump');bump.inputs['Distance'].default_value=.000091
        bump.inputs['Strength'].default_value=.43
        ls(grain.outputs[0],bump.inputs['Height']);ls(bump.outputs[0],p['Normal'])

def tape_repair():
    # Adhesive transferred when removing the old strip; thin lifting curl
    # along the date label where it crosses the overlapped stock.
    uv=local(702,385,-.103)
    for i in range(143):
        u=rng.uniform(-37.43,37.43)
        v=rng.choice((-7.25,7.25))+rng.gauss(0,.329)
        flake(*uv(u,v),.971+i*.0009,rng.uniform(.12,.83),rng.uniform(.067,.27),
              rng.choice(('paper','fibres','adhesive','dust')),rng.uniform(-.41,.24),6)
    for i in range(53):
        u=rng.uniform(-36.2,36.6);v=rng.uniform(-7.37,7.37)
        flake(*uv(u,v),1.12+i*.002,.29,.17,'paper',.279,5)
    for s in (-1,1):
        for i in range(28):
            v=rng.uniform(-6.86,6.96)
            a=[uv(s*36.93,v),uv(s*37.78,v-.12),uv(s*rng.uniform(37.88,39.42),v+rng.uniform(-.73,.42))]
            ribbon(a,[.19,.12,.054],1.01+.0028*i,'fibres' if i%3==0 else 'paper')
    # Narrow folded ridges in the tape, terminating in small lifted edges.
    for u,side in ((-24.17,-1),(-9.7,1),(7.56,-1),(29.7,1)):
        run=rng.uniform(2.7,5.29)
        for i in range(7):
            hh=.932+.79*(i/6)**2
            xx=u+i*.33;vv=side*(7.57-run*(1-i/6))
            k=B.vertices([(*uv(xx+w,vv),h) for w,h in ((-1,.905),(0,hh),(.81,.922))])
            if i:
                B.face((k-3,k,k+1,k-2),'paper',True)
                B.face((k-2,k+1,k+2,k-1),'paper',True)
    # An exposed patch of the underlabel and a folded-over corner
    uv=local(493,223,-1.47)
    for j in range(9):
        v=-7.95+j*.99
        d=(1-j/9)**1.72
        k=B.vertices([(*uv(u,v),h) for u,h in [(12,.534),(18,.55+d*.41),(21.87,.55+d*3.06)]])
        if j:
            B.face((k-3,k-2,k+1,k),'paper',True);B.face((k-2,k-1,k+2,k+1),'paper',True)
    for j in range(65):
        t=rng.uniform(-21.73,21.73)
        v=rng.choice((7.83,-7.83))+rng.gauss(0,.32)
        flake(*uv(t,v),.55+.002*j,.41,.15,rng.choice(('fibres','paper','adhesive')),-1.46,7)
    # Broken flakes and rub marks across the old nameplate, and graphite
    # witness lines retaining the earlier bezel settings.
    for j in range(107):
        x=rng.uniform(497,655)
        z=rng.choice((369.6,412.2))+rng.gauss(0,.72)
        flake(x,z,1.71+j*.00024,rng.uniform(.13,1.32),rng.uniform(.08,.37),
              rng.choice(('gun','tin','bronze','nickel')),rng.uniform(-.16,.21),7)
    for x,z,a in [(779,389,114),(843,389,-101),(458,183,41)]:
        q=radians(a)
        for i in range(4):
            pts=[(x+u*sin(q+.007*i),z+u*cos(q+.007*i)) for u in (20.26,23,25.1,27.12)]
            ribbon(pts,.311,.34+.013*i,'amber' if x==779 else 'red',.41)
    flush('Service_tape_and_witness')

def patch_legends():
    # Relabelled at different times, two of the originals remain. The
    # letters sit proud on vinyl with polished edges and delaminating tips.
    for j,(x,label) in enumerate(zip(PORTS,('A  IN','A  OUT','B  IN','B  OUT','DC IN','GND','+ 48','–'))):
        if j in (2,5,7):
            text(x,118,.2,label,6.5)
            continue
        a=(.069,-.041,.015,-.083,.05,0,-.037)[j]
        shade=('blue','blue','blue','ebony','oxblood','ebony','amber')[j]
        z=118.67+.68*sin(j*5)
        x+=.74*cos(1.083*j)
        uv=local(x,z,a)
        w=25.31 if j in (1,3,4) else 21.7
        box(x,z,.29,w+1.04,9.74,.5,'adhesive',.31,.16,a-.011)
        box(x,z,1.15,w,9.36,1.03,shade,.49,.31,a)
        box(*uv(0,3.89),1.22,w-2,.19,.14,'tin',a=a)
        text(x,z+.18,1.41,label,6.71,'bone' if j!=6 else 'ink',a,wide=.94,sp=1.12)
        for i in range(22):
            u=rng.uniform(-w*.47,w*.47)
            v=rng.choice((-4.17,4.06))+rng.gauss(0,.19)
            flake(*uv(u,v),1.253+i*.0019,.52,.18,
                  rng.choice(('plastic','fibres','umber','dust')),a,7)
    for j,x in enumerate((495,535,575)):
        # colour bars beside the toggle lock, old paint worn off on LINE
        tone=('paper','amber','red')[j]
        for s in (-1,1):
            box(x+14.49*s,121.24,.247,1.91,5.96,.41,tone,.12,.09)
            for i in range(11):
                flake(x+14.41*s+rng.uniform(-.87,.81),rng.uniform(118.4,124.21),
                      .285+.001*i,rng.uniform(.14,.57),.22,'slate',-.2,5)
    # Short scriber marks, gasket shadows and worn gilt beneath each port
    for j,x in enumerate(PORTS):
        scuffs(x,98,0,10.83,15.61,17,True)
        if j in (1,3,5):
            crescent(x,98,0,11.14,-1.1,2.18)
        for i in range(11):
            a=rng.uniform(-1.49,1.27)
            r=rng.uniform(8.67,9.13)
            flake(x+r*sin(a),98+r*cos(a),6.12+i*.001,.46,.18,
                   rng.choice(('gun','steel','bronze','umber')),a,6)
    flush('Vinyl_and_patch_engraving')

def sleeve_bands():
    # Coloured identification sleeves overlap the moulded crimp boots.
    for j,x in enumerate((631,661,691,721,767,827)):
        m=('teal','paper','amber','cobalt','bone','red')[j]
        off=(.04,.61,-.34,.74,-.14,.31)[j]
        ring(x,98,28.17+off,6.46,5.84,1.51,m,36,.24)
        if j in (2,3,5):
            ring(x,98,30.69+off,6.17,5.41,1.2,m,32,.16)
        for s in (-1,1):
            q=1.39*j+pi*(s+1)*.5
            tube([(x+r*sin(q),98+r*cos(q),h) for h,r in ((17.5,8.19),(18.27,8.22),
                 (19.01,7.8),(21.8,6.76),(22.44,6.69))],
                 (.39,.61,.71,.66,.33),'steel',7)
    for x,z,h in ((629,84,54),(716.83,83,55)):
        # One trimmed tie and an uncut curling tail on the other side.
        line=[(x+4.64*sin(j*TAU/20),z+3.37*cos(j*TAU/20),h+3.49*cos(j*TAU/20)) for j in range(21)]
        tube(line,.81,'plastic' if x<680 else 'paper',6)
        box(x+2.43,z+2.76,h+5.23,4.31,2.89,3.9,'plastic' if x<680 else 'paper',.51,.34,-.17)
        if x<680:
            path=spline([(x+3,z+3,h+4),(x+7,z+3.33,h+5.19),(x+11,z+6.34,h+6),
                         (x+17,z+9,h+6.4),(x+21,z+9.23,h+5.76)],4)
            for j,p in enumerate(path):
                k=B.vertices([(p.x,p.y-.67,p.z-.49),(p.x,p.y+.67,p.z+.49)])
                if j:B.face((k-2,k-1,k+1,k),'graphite')
    flush('Repaired_leads')

def upper_cords():
    # Service jacks installed in unused space between the original radio
    # units. One unterminated spare with the blue vinyl cap still fitted.
    for j,(start,end,tone,bend,height) in enumerate([
        ((466,1163),(460,881),'teal',-37,57),
        ((487,1166),(494,875),'oxblood',-36,64),
        ((385,785),None,'amber',-15,51)]):
        x,z=start
        for px,pz in ([start,end] if end else [start]):
            disk(px,pz,5.4,8.2,6,'gun',18,.39)
            disk(px,pz,11,7.24,7,'nickel',6,.59,.14+j)
            disk(px,pz,19,5.96,9,'steel',16,.46)
            disk(px,pz,26,5,8,tone,14,.33)
        if end:
            tx,tz=end
            line=[(x,z,24),(x,z-2,41),(x+bend*.21,z-21,height-4),
                  (x+bend,z-113-j*19,height),(tx+bend*.77,tz+11,height),
                  (tx-11,tz-21,height-3),(tx,tz-7,40),(tx,tz,24)]
        else:
            line=[(x,z,24),(x-3,z-6,42),(x-11,z-22,height),
                  (x-18,z-85,height+5),(x-19,z-158,height+9),(x-13,z-215,height+8)]
        path=spline(line,8)
        tube(path,3.29,tone,10)
        tube(path[11:14],3.61,'paper',10)
        tube(path[15:17],3.57,'ink',10)
        if not end:
            x,z,h=line[-1]
            tube([(x,z+1,h),(x,z-11,h),(x,z-13,h)],(4.51,5.2,6.22),'rubber',14)
            tube([(x,z-12,h),(x,z-26,h)],5.71,'nickel',12)
            tube([(x,z-22,h),(x,z-33,h),(x,z-34,h)],(6.81,6.81,5.97),'cobalt',12)
        ob=flush('Spare_coax_'+str(j),(*start,24))
        if not end:
            for f in range(1,122,4):
                ob.rotation_euler.y=.019*sin(.152*f)+.014*sin(.211*f)
                ob.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    # Creased handwritten inspection strip, caught under a metal spring.
    x,z=701,568
    a=.107;uv=local(x,z,a)
    box(x,z,16.4,61.3,36.28,1.31,'fibres',1,.21,a)
    box(x+1,z+.9,17.4,59.3,36.44,1.26,'paper',.61,.18,a+.021)
    for j in range(4):
        box(*uv(1,5-5*j),17.66,53,.44,.31,'biro',a=a)
    text(*uv(0,11),17.68,'RX   2     /    460',6.1,'ink',a)
    penned(*uv(-6,-3),17.71,'2/24',a,8)
    box(x-8,z+17,18.64,21,7.16,5.42,'gun',1.2,.47,-.13)
    box(x-8,z+18,14.87,23.1,8.13,16,'nickel',1.41,.63,-.13)
    disk(x-8,z+18,19.83,2.77,1.5,'bronze',20,.33)
    flush('Log_sheet')

def locknuts():
    # Replacements have a front-mounted hex collar instead of the thin
    # round bezel. A spanner has cut through the plating on two flats.
    for i,q,metal in ((5,.31,'nickel'),(11,-.19,'steel'),(9,.088,'bronze')):
        x,z=pilot_centre(i)
        n=6
        for j,(h,r) in enumerate(((5.17,10.84),(5.86,11.23),(9.47,11.27),(10.23,10.66))):
            k=B.vertices((x+r*sin(q-a*TAU/n),z+r*cos(q-a*TAU/n),h) for a in range(n))
            if j:bridge(k-n,k,n,metal,False)
        # Land between six flats and the circular threaded nose
        for j in range(6):
            angle=q-j*TAU/n
            t0=k+j;t1=k+(j+1)%n
            l=B.vertices((x+8.93*sin(angle-u*TAU/48),
                          z+8.93*cos(angle-u*TAU/48),10.23) for u in range(9))
            B.face((t0,t1,*reversed(range(l,l+9))),metal)
            if j in (1,3,5):
                a=angle-pi/6
                uv=local(x,z,a)
                for t in range(13):
                    u=rng.uniform(-4.29,4.09)
                    flake(*uv(u,9.17+.19*rng.random()),10.26+.004*t,
                          rng.uniform(.17,.68),.17,rng.choice(('bronze','gun','tin','steel')),a,6)
        ring(x,z,10.46,9.16,8.29,1.23,'gun',48,.16)
        # toothed spring washer peeks out behind the flange
        ring(x,z,5.39,10.86,9.29,1.88,'gun',40,.15)
        for j in range(12):
            a=q+(j+.4)*pi/6
            tick(x,z,5.49,a,10.53,11.21,.76,'steel' if i==11 else 'nickel')
    for i in (0,6,14,16,19,22):
        x,z=pilot_centre(i)
        # Tarnish runs only below a few older pilots.
        a=pi+rng.uniform(-.61,.43)
        for j in range(27):
            q=a+.18*rng.gauss(0,1)
            r=10.33+rng.expovariate(.98)
            flake(x+r*sin(q),z+r*cos(q),4.154+j*.0021,.29,rng.uniform(.12,.73),
                 rng.choice(('gun','adhesive','umber','graphite')),q,7)
    flush('Service_locknuts')

def rack_grit():
    # Compressed dust on top of the lamp tray. The pile has been swept
    # aside at the retaining screws. Individual soft strands overhang.
    for x0,x1,z,h in [(744,865,332.38,2.14),(552,677,131.31,6.14),
                         (697,850,131.31,6.25),(433,459,323.28,5.69)]:
        for j in range(6):
            x=rng.uniform(x0+3.1,x1-3.1)
            pts=[]
            for t in range(9):
                u=x+t*.89
                pts.append((u,z+.15+abs(.36*sin(.73*t)),h-.19+rng.uniform(-.45,.46)))
            tube(pts,[rng.uniform(.067,.284) for _ in pts],rng.choice(('umber','adhesive','dust','fibres')),5)
            for s in range(8):
                line=[(x+rng.uniform(-2,2),z+.16,h-.4),(x+rng.uniform(-1,1),z+.39,h+.18),
                      (x+rng.uniform(.5,1.74),z+.48,h+.42)]
                tube(line,(.083,.162,.039),rng.choice(('umber','paper','adhesive','dust')),3)
    flush('Deposits_at_tray_edge')

def arrange_shaders():
    """Keep procedural material controls accessible in the saved file."""
    for mat in M.values():
        nt=mat.node_tree
        depth={}
        def visit(node,col):
            if node in depth and depth[node]>=col:return
            depth[node]=col
            for socket in node.inputs:
                for edge in socket.links:
                    visit(edge.from_node,col+1)
        for node in nt.nodes:
            if node.type=='OUTPUT_MATERIAL':visit(node,0)
        stack=defaultdict(int)
        for node,col in depth.items():
            if node.type=='BSDF_PRINCIPLED':
                node.location=(-370,340)
                node.width=272
            elif node.type=='OUTPUT_MATERIAL':
                node.location=(0,340)
            else:
                node.location=(-400-302*(col-1),330-stack[col])
                stack[col]+=514 if node.type.startswith('TEX_') else 374
                if node.type=='VALTORGB':node.width=260
                if node.type=='TEX_IMAGE' and node.image:node.label=node.image.name


def build():
    global C,B,M,LETTERS,rng,BAR_RASTER,PILOT_RASTER
    C=bpy.data.collections.new('RACK')
    bpy.context.scene.collection.children.link(C)
    M={};B=Batch();LETTERS=[];rng=random.Random(SEED)
    BAR_RASTER=bar_mask()
    palette()
    patina()
    aged_ivory()
    meter_materials()
    chassis()
    meter()
    PILOT_RASTER=lens_maps()
    pilots()
    rails()
    for spec in KNOBS: rotary(*spec)
    for i,x in enumerate(FUSES): fuse(x,389,i)
    flush('Selector_knobs')
    toggles()
    patchfield()
    upper()
    labels()
    wear()
    safety_seal()
    witness_daub()
    battery_interlock()
    switch_detail()
    ladder_trim()
    bonds()
    lamp_notes()
    bezel_deposits()
    clamp_detail(MX,MZ)
    selector_inserts()
    maintenance_tag()
    pilot_rework()
    dial_crystal()
    fired_legend()
    tape_repair()
    paper_grain()
    patch_legends()
    sleeve_bands()
    upper_cords()
    locknuts()
    rack_grit()
    batch_type()
    arrange_shaders()
