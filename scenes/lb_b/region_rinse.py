"""One more portion | Last rinse.
Local coordinates are millimetres relative to BOWL or DISH. Mesh origins and
the arguments to shared factories are in metres. SLIP_PROFILE drives the
exterior water. PICKUPS and slip_angle() register the two captured beads.
The bowl surface is sampled directly from shared.bowl for the water and glaze work.
"""
import bpy, base, shared, craft
import math, random
from math import pi, tau, sin, cos, sqrt, exp, hypot
from mathutils import Vector
from mathutils.bvhtree import BVHTree

P = 'RINSE_'
BOWL, DISH = base.RINSED_POS, base.DISH_POS
# Offset toward the tangent of CAM_S3 for rim light and a shallower focus error.
SLIP_ANGLE = base.RINSE_ANGLE - .206
SATELLITES, TOP_BITS, FLOUR_FALL = 37, 33, 282
DUST = [(-27,114,131,6.8,4.11),(-6,105,134,5.8,4.1),(6,113,247,8.6,3.9),
        (25,116,81,12,5),(43,111,252,4.1,3.01),(56,113,113,8.5,4.8),(81,109,139,6.7,4.2)]
WATER_SEED, GLAZE_SEED, FOOD_SEED, DOUGH_SEED, RAG_SEED = 628, 1986, 2311, 359, 88
BEADS, RUNS, SCATTER, WEAR = 46, 13, 18, 12
PORK, FAT, STRANDS, FLECKS, AIR, JUICES = 28, 17, 31, 23, 12, 9
MARGIN_PORK, MARGIN_FAT = 46, 13
SHEETS, OFFCUTS, TOPS, DRAGS, SPECKS = 6, 2, 3, 7, 36

SMEARS, FRAYS, STITCHES, SOUTH_BEADS, FLOUR_STREAKS = 4, 22, 47, 13, 17
KILN_SPOTS, INNER_SPOTS, SAUCER_SPOTS, SAUCER_SCORES = 96, 48, 64, 11
# Height on the outside wall, lateral offset, radius, first contact, coalesced.
PICKUPS = [(52.6,.95,1.29,16,21),(43.78,-1.38,1.43,36,40)]
# Height at the thickest point of the meniscus, radius, axial stretch.
SLIP_PROFILE = [(1,59.42,2.37,1.02),(6,59.22,2.38,1.03),(11,58.5,2.42,1.09),
          (14,57.47,2.47,1.16),(17,55.55,2.48,1.22),(19,53.91,2.61,1.23),
          (21,52.52,2.68,1.19),(23,51.44,2.63,1.13),(26,50.54,2.57,1.10),
          (29,50.22,2.55,1.08),(32,49.75,2.54,1.17),(35,48.25,2.55,1.23),
          (37,46.32,2.58,1.26),(39,43.97,2.85,1.28),(41,41.5,2.84,1.3),
          (43,39.18,2.75,1.29),(45,37.2,2.69,1.24),(47,35.65,2.64,1.16),
          (50,34.6,2.62,1.11),(54,34.15,2.66,1.07),(61,33.88,2.68,1.05),
          (73,33.55,2.64,1.08),(81,33.31,2.64,1.08),(85,32.47,2.6,1.16),
          (89,30.35,2.59,1.15),(94,29.18,2.55,1.09),(102,28.63,2.52,1.03),
          (120,28.33,2.52,1.03)]


# Small mesh and animation helpers


def mat(name, color, rough=.4, grain=0, depth=.04, coat=0, var=.35, stretch=(1,1,1), sss=0):
    m=shared._mat(P+name,color,rough,grain=grain,depth=.001*depth,coat=coat,var=var,stretch=stretch)
    if sss:
        b=craft.principled(m)
        b.inputs['Subsurface Weight'].default_value=.44
        b.inputs['Subsurface Scale'].default_value=sss*.001
    return m

def mesh(name,v,f,m,at=BOWL,smooth=True):
    return shared._mesh(P+name,[(x*.001,y*.001,z*.001) for x,y,z in v],f,m,pos=at,col=COL,smooth=smooth)

def grid(f, start, rows, cols, reverse=False, wrap=False):
    for i in range(rows-1):
        for j in range(cols if wrap else cols-1):
            k=start+i*cols
            a,b=k+j,k+(j+1)%cols
            f.append((a,a+cols,b+cols,b) if reverse else (a,b,b+cols,a+cols))

def clamp(t):
    return min(1,max(0,t))

def lerp_table(x,points):
    for (a,b),(c,d) in zip(points,points[1:]):
        if x<=c: return b+clamp((x-a)/(c-a))*(d-b)
    return points[-1][1]

class Batch:
    """A handful of related scraps packed together, with a choice of finishes."""
    def __init__(self):
        self.v,self.f,self.m,self.slots=[],[],[],[]
    def commit(self,material):
        if material not in self.m: self.m.append(material)
        self.slots.extend([self.m.index(material)]*(len(self.f)-len(self.slots)))
    def make(self,name,at=DISH):
        vertices=[(x,y,max(-.14,z)) for x,y,z in self.v] if at[2]==base.BENCH_TOP else self.v
        o=mesh(name,vertices,self.f,self.m[0],at)
        for m in self.m[1:]: o.data.materials.append(m)
        o.data.polygons.foreach_set('material_index',self.slots)
        return o
    def lump(self,m,c,s,a=0,jag=.1,n=12,rows=8,tilt=0,power=1):
        x,y,z=c
        w,l,h=s
        start=len(self.v)
        phase=2*x+.87*y
        def sp(t):return math.copysign(abs(t)**power,t)
        for j in range(rows):
            b=pi*(j/(rows-1)-.5)
            for i in range(n):
                t=i*tau/n
                factor=1+jag*(.61*sin(3*t+phase+b*3)+.48*cos(5*t+b*4)+.66*sin(6*b+phase+2*t))*cos(b)
                X=w*sp(cos(t)*cos(b))*factor
                Y=l*sp(sin(t)*cos(b))*factor
                Z=h*sp(sin(b))*factor+tilt*X
                self.v.append((x+X*cos(a)-Y*sin(a),y+Y*cos(a)+X*sin(a),z+Z))
        grid(self.f,start,rows,n,wrap=True)
        self.commit(m)
    def cord(self,m,points,radii,n=7,flatten=1):
        start=len(self.v)
        for i,p in enumerate(points):
            length=len(points)
            T=(Vector(points[min(i+1,length-1)])-Vector(points[max(0,i-1)])).normalized()
            if i==0:
                last=Vector((0,0,1)) if abs(T.z)<.9 else Vector((1,0,0))
            B=last.cross(T).normalized()
            last=T.cross(B).normalized()
            for k in range(n):
                a=tau*k/n
                self.v.append(tuple(Vector(p)+radii[i]*(cos(a)*B+sin(a)*last*flatten)))
        grid(self.f,start,len(points),n,wrap=True)
        self.f.extend((tuple(range(start,start+n))[::-1],tuple(range(len(self.v)-n,len(self.v)))))
        self.commit(m)

def key_shapes(ob, poses):
    """Absolute samples at specified times, stored as local shape keys."""
    ob.shape_key_add(name=P+'rest',from_mix=False)
    track=ob.data.shape_keys
    track.name=ob.name+' motion'
    track.use_relative=False
    for frame,verts in poses:
        key=ob.shape_key_add(name=P+str(frame),from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',[c*.001 for v in verts for c in v])
        track.eval_time=key.frame
        track.keyframe_insert(data_path='eval_time',frame=frame)
    track.animation_data.action.name=ob.name+' timing'
    for curve in track.animation_data.action.fcurves:
        for point in curve.keyframe_points: point.interpolation='LINEAR'


# Shared porcelain and glaze wear


def underglaze_variation(m,blue):
    """Two scales of pigment in the same brush stroke. Soft firing halos in
    the white, bristle drag and local cobalt puddling in the blue."""
    nt=m.node_tree
    p=craft.principled(m)
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    link=nt.links.new
    pos=node('TexCoord',-1720,1350)
    warp=node('VectorMath',-1500,1350)
    warp.operation='MULTIPLY'
    warp.inputs[1].default_value=(.79,.79,3.3 if blue else 1.27)
    link(pos.outputs['Object'],warp.inputs[0])
    wash=node('TexNoise',-1280,1350)
    wash.inputs['Scale'].default_value=73 if blue else 118
    wash.inputs['Detail'].default_value=4.8
    wash.inputs['Roughness'].default_value=.63
    link(warp.outputs[0],wash.inputs[0])
    val=node('ValToRGB',-1030,1350)
    link(wash.outputs[0],val.inputs[0])
    ramp=val.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].position=.28
    ramp.elements[0].color=(.206,.297,.537,1) if blue else (.81,.73,.58,1)
    ramp.elements[1].position=.71
    ramp.elements[1].color=(5.82,2.35,1.27,1) if blue else (1.05,1.03,1.02,1)
    ramp.elements.new(.513).color=(.91,.91,.89,1) if blue else (1.,1.,1.,1)
    mul=node('MixRGB',-212,1276)
    mul.blend_type='MULTIPLY'
    mul.inputs[0].default_value=.88 if blue else .46
    link(p.inputs['Base Color'].links[0].from_socket,mul.inputs[1])
    link(val.outputs[0],mul.inputs[2])
    link(mul.outputs[0],p.inputs['Base Color'])
    # Small topographic changes distort the long reflected highlight.
    bump=node('Bump',-414,-630)
    bump.inputs['Distance'].default_value=.000068 if blue else .000048
    bump.inputs['Strength'].default_value=.56
    link(wash.outputs[0],bump.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Coat Normal'])


def handfinish(ob):
    """Slightly vary the load of the two outside brush lines and the inside ink.
    Stay on the shared profile, then measure the actual rings for contact."""
    verts=ob.data.vertices
    for ring in (21,22,23,24,34,35):
        for i in range(256):
            a=i*tau/256
            v=verts[1+256*(ring-1)+i]
            dz=.069*sin(12*a+ring)+.054*sin(29*a+2*ring)+.027*sin(76*a+ring)
            upper=ring in (22,24,34)
            swing=.26 if ring in (23,24) else .111 if ring in (21,22) else .21
            dz+=swing*(.69*sin(19*a+1.32)+.45*sin(8*a-.25)+.21*sin(42*a))*(1 if upper else -1)
            dz+=.132*sin(6*a+.86)
            slope=.28
            v.co+=Vector((slope*cos(a),slope*sin(a),1))*(dz*.001)
    # A few small depressions from the kiln along the rolled lip.
    for i in range(256):
        a=i*tau/256
        wear=sum(depth*exp(-((a-place)/sigma)**2) for place,sigma,depth in (
             (1.138,.017,.69),(1.398,.021,.38),(1.421,.017,.27),(1.861,.023,.58),
             (2.512,.027,.34),(2.186,.018,.25),(3.68,.034,.25),(5.748,.025,.24)))
        for ring in range(26,35):
            verts[1+256*(ring-1)+i].co.z-=wear*.001*exp(-((ring-30)/2.6)**2)
    ob.data.update()
    # Pooled pigment and reduced glaze sheen where the brush ran dry.
    for m,blue in zip(list(ob.data.materials)[:2],(False,True)):
        nt=m.node_tree
        bs=craft.principled(m)
        pos=nt.nodes.new('ShaderNodeTexCoord')
        pos.location=(-1280,800)
        cloud=nt.nodes.new('ShaderNodeTexNoise')
        cloud.location=(-1000,820)
        cloud.inputs['Scale'].default_value=209 if blue else 67
        cloud.inputs['Detail'].default_value=5.8
        cloud.inputs['Roughness'].default_value=.71
        nt.links.new(pos.outputs['Object'],cloud.inputs[0])
        edge=nt.nodes.new('ShaderNodeValToRGB')
        edge.location=(-726,806)
        nt.links.new(cloud.outputs['Fac'],edge.inputs[0])
        r=edge.color_ramp.elements
        r[0].position=.287 if blue else .266
        r[0].color=(.59,.59,.59,1) if blue else (.19,.19,.19,1)
        r[1].position=.493 if blue else .446
        r[1].color=(0,0,0,1)
        wash=nt.nodes.new('ShaderNodeMixRGB')
        wash.location=(-260,708)
        nt.links.new(edge.outputs[0],wash.inputs[0])
        nt.links.new(bs.inputs['Base Color'].links[0].from_socket,wash.inputs[1])
        wash.inputs[2].default_value=(*shared.linear('#A3B6BA' if blue else '#995B33'),1)
        nt.links.new(wash.outputs[0],bs.inputs['Base Color'])
        nt.links.new(cloud.outputs['Fac'],bs.inputs['Coat Weight'])
        rr=nt.nodes.new('ShaderNodeMapRange')
        rr.location=(-497,991)
        rr.inputs['From Min'].default_value=.32
        rr.inputs['From Max'].default_value=.64
        rr.inputs['To Min'].default_value=.27
        rr.inputs['To Max'].default_value=.062
        nt.links.new(cloud.outputs['Fac'],rr.inputs[0])
        nt.links.new(rr.outputs[0],bs.inputs['Coat Roughness'])
        underglaze_variation(m,blue)

def glaze_map(ob):
    """Bilinear surface through the turned rings, including their actual throwing wobble.
    Use height as coordinate, continuing along the rolled edge above 59.65 mm."""
    data=ob.data.vertices
    rings=[[(hypot(v.co.x,v.co.y)*1000,v.co.z*1000) for v in data[1+j*256:257+j*256]]
           for j in range((len(data)-2)//256)]
    def avg(row): return sum(q[1] for q in row)/256
    outer=rings[7:30]
    inner=rings[30:47][::-1]
    ys=[avg(r) for r in outer]
    ys[-4:]=[60.52,61.43,62.32,63.16]
    ins=[avg(r) for r in inner]
    from bisect import bisect_right
    def contact(a,z,d=0,inside=False):
        heights,rows=(ins,inner) if inside else (ys,outer)
        k=max(0,min(len(rows)-2,bisect_right(heights,z)-1))
        u=(z-heights[k])/(heights[k+1]-heights[k])
        n=(a*256/tau)%256
        i=int(n)
        t=n-i
        r0,z0=rows[k][i]
        r1,z1=rows[k+1][i]
        r2,z2=rows[k][(i+1)%256]
        r3,z3=rows[k+1][(i+1)%256]
        r0+=(r2-r0)*t
        r1+=(r3-r1)*t
        z0+=(z2-z0)*t
        z1+=(z3-z1)*t
        dr,dz=r1-r0,z1-z0
        # Avoid a kink in the large drop as it passes a profile sample.
        prev=rows[max(0,k-1)][i]
        nxt=rows[min(len(rows)-1,k+2)][i]
        slope0=math.atan2(r1-prev[0],z1-prev[1])
        slope1=math.atan2(nxt[0]-r0,nxt[1]-z0)
        if inside: d=-d
        q=slope0+(slope1-slope0)*u
        radius=r0+u*dr+d*cos(q)-.006*sin(pi*t)
        return (radius*cos(a),radius*sin(a),z0+u*dz-d*sin(q))
    return contact

def traces_of_use(surface):
    rng=random.Random(GLAZE_SEED)
    U=rng.uniform
    craze=mat('crazing','#B09A80',.46,592,.018,.1,.31)
    scuff=mat('old scuff','#D7BE95',.58,433,.041,.09,.43)
    flash=mat('kiln spot','#935B39',.48,779,.016,.28,.55)
    pore=mat('pinhole','#5A4437',.68,408,.023,.07,.49)
    mist=mat('washed cobalt','#476A97',.265,411,.018,.48,.42)
    chalk=mat('thin ink','#919EAD',.27,497,.013,.45,.43)
    chip=mat('edge biscuit','#BD905F',.67,604,.051,.05,.32)
    b=Batch()
    def dot(m,a,h,xr,yr,inside,depth=.026,steps=12):
        j=len(b.v)
        b.v.append(surface(a,h,depth,inside))
        for k in range(steps):
            t=tau*k/steps
            w=U(.63,1.23)
            b.v.append(surface(a+xr*cos(t)*w/76,h+yr*sin(t)*w,depth*.55,inside))
            p=(j,j+k+1,j+(k+1)%steps+1)
            b.f.append(p[::-1] if inside else p)
        b.commit(m)
    def streak(m,pts,width,inside,d=.025):
        k=len(b.v)
        for i,(a,h) in enumerate(pts):
            a0,z0=pts[max(i-1,0)]
            a1,z1=pts[min(i+1,len(pts)-1)]
            dx,dy=(a1-a0)*76,z1-z0
            w=width*(.26+.74*sin(pi*i/(len(pts)-1))**.46)*U(.59,1.39)/max(.0001,hypot(dx,dy))
            for s in (-1,1):
                b.v.append(surface(a-dy*s*w/76,h+dx*s*w,d,inside))
        grid(b.f,k,len(pts),2,not inside)
        b.commit(m)
    for i,(a,h) in enumerate(((1.147,62.55),(1.4,62.7),(1.426,62.32),(1.865,62.25),
                (2.514,62.53),(2.178,61.98),(3.68,62.33),(5.748,62.65),
                (2.65,58.25),(2.08,56.91),(2.24,48.16),(2.446,50.61))[:WEAR]):
        w=U(.41,1.52)
        dot(scuff,a,h,w,.51,False,.046,19)
        dot(chip if i%3 else flash,a+.0009,h-.08,w*.58,.33,False,.068)
        for _ in range(3):dot(scuff,a+U(-.029,.027),h+U(-.61,.03),U(.08,.27),U(.06,.29),False)
    # Incomplete edge strokes, short tails of cobalt and scattered iron inclusions.
    for a,h,inside in [(1.07,56.28,True),(1.615,57.93,True),(2.36,55.4,False),
                       (2.42,49.1,False),(2.18,52.56,False),(4.46,49.94,False)]:
        for offset in (.0,.14,.37):
            stroke=[]
            for j in range(39):
                t=j/38
                stroke.append((a+t*.146+.006*offset,h+.13*sin(t*5+17*a)+offset*.57+.05*sin(t*21)))
            streak(rng.choice([chalk,mist]),stroke,.081 if offset else .16,inside,.041)
        for j in range(14):
            dot(rng.choice([chalk,scuff if j%4==0 else mist]),a+U(0,.16),h+U(-.65,.59),U(.064,.33),U(.04,.23),inside,.053,9)
    # Bleeding underneath the glaze is strongest where the brush paused.
    state=rng.getstate()
    ink_rng=random.Random(GLAZE_SEED+115)
    for a,h,side in [(.448,56.25,-1),(.694,58,1),(.73,56.25,-1),(.942,58,1),(1.267,58,1)]:
        for j in range(3):
            sweep=[]
            for t in range(55):
                x=t/54
                sweep.append((a+.153*x+j*.008,h+side*(.079*j+.046*sin(11*x+16*a)+.036*sin(24*x))))
            streak(mist if j==0 else chalk,sweep,.076-j*.018,True,.018+.012*j)
        for j in range(23):
            dot(ink_rng.choice([mist,chalk]),a+ink_rng.gauss(.058,.031),
                h+side*abs(ink_rng.gauss(.08,.235)),U(.036,.157),U(.024,.091),True,.038,8)
    rng.setstate(state)
    for i in range(KILN_SPOTS):
        inside=i%4!=0
        a,h=(U(.78,2.044),U(27,60)) if inside else (U(2.126,2.89),U(29,59))
        w=U(.043,.165)*(1.86 if i%12==0 else 1)
        dot(rng.choice([flash,scuff,pore]),a,h,w,w*U(.63,1.38),inside,.019,8)
    for i in range(INNER_SPOTS):
        a,h=U(.39,.81),U(28,60)
        w=U(.039,.121)
        dot(rng.choice([flash,scuff,craze]),a,h,w,w*U(.78,1.14),True,.019,8)
    # Local thermal cracks in the clear layer. End every branch at a different length.
    for seed,h,inside,rot in [(1.258,60.47,True,-1.47),(1.73,48.31,True,-.93),(2.416,58.08,False,-1.72),(.521,36.13,True,-2.08)]:
        branches=[(seed,h,rot,14,0)]
        while branches:
            a,z,theta,n,k=branches.pop()
            pts=[(a,z)]
            for j in range(n):
                theta+=U(-.49,.49)
                ds=U(.32,.64)
                a+=ds*cos(theta)/76
                z+=ds*sin(theta)
                if z>61.27: break
                pts.append((a,z))
                if k<2 and j in (4,11,17):
                    branches.append((a,z,theta+rng.choice([-1,1])*U(.78,1.53),rng.randrange(5,13),k+1))
            if len(pts)>1:
                streak(craze if k<2 else scuff,pts,.057-k*.014,inside,.052)
    for a,h,slope in [(.664,33.5,.038),(.686,34.5,.14),(1.38,44,.21),(1.481,41.93,.39),(2.307,47,-.17),(2.514,59,-.26)]:
        pts=[(a+t*.00231,h+t*slope*.19+.17*sin(t*.04+a*4)+.04*sin(t*.213+a*34)) for t in range(79)]
        streak(scuff,pts[:31],.049,a<2)
        streak(scuff,pts[34:52],.032,a<2)
        streak(scuff,pts[53:],.024,a<2)
        streak(craze,[(u,z-.052) for u,z in pts[11:26]],.016,a<2)
    # A few irregular islands of old crackle. Clip bisectors of neighboring
    # glaze cells rather than drawing independent hairs through the ceramic.
    rng=random.Random(GLAZE_SEED+213)
    U=rng.uniform
    fissure=mat('tea in crackle','#B8A088',.29,410,.021,.36,.27)
    pale=mat('white crackle','#CEBB9F',.33,416,.021,.29,.14)
    for a,h,rx,ry,inside in [(.776,49.82,10.2,6.7,True),
               (1.26,50.71,8.33,10.1,True),(.563,34.48,10.12,7.69,True),
               (1.081,29.2,8.7,5.7,True),(2.301,49.29,10.17,8.41,False)]:
        sites=[]
        for i in range(300):
            x,y=U(-rx-4,rx+4),U(-ry-4,ry+4)
            if ((x/(rx+3.9))**2+(y/(ry+3.9))**2)<1 and all(
                    (x-q)**2+(y-r)**2>6.31 for q,r in sites):
                sites.append((x,y))
        for k,(x,y) in enumerate(sites):
            for X,Y in sites[k+1:]:
                if (X-x)**2+(Y-y)**2>58.4:continue
                u,v=(X+x)*.5,(Y+y)*.5
                if (u/rx)**2+(v/ry)**2>U(.70,1.29):continue
                dx,dy=Y-y,x-X
                lo,hi=-1.,1.
                for q,r in sites:
                    if (q,r) in ((x,y),(X,Y)):continue
                    denom=2*((q-x)*dx+(r-y)*dy)
                    if abs(denom)<1e-6:continue
                    t=((q-u)**2+(r-v)**2-(u-x)**2-(v-y)**2)/denom
                    if denom>0:hi=min(hi,t)
                    else:lo=max(lo,t)
                    if hi<lo:break
                if hi-lo<.04:continue
                line=[]
                for j in range(8):
                    t=lo+(hi-lo)*j/7
                    xx,yy=u+t*dx,v+t*dy
                    xx+=.33*sin(.63*yy+.39*xx)+.143*sin(1.71*yy+.94*xx)+U(-.048,.048)
                    yy+=.28*sin(.87*xx-.43*yy)+.086*sin(1.51*xx-1.07*yy)+U(-.042,.042)
                    if h+yy>61.18:break
                    line.append((a+xx/76,h+yy))
                if len(line)>1:
                    streak(fissure if U(0,1)<.36 else pale,line,U(.026,.058),inside,.032)
    # Three exposed stoneware flecks on the rim, with a powdery grey centre.
    body=mat('unglazed nick','#857365',.68,978,.067,.03,.42)
    ash=mat('fired edge','#B8A48B',.71,811,.031,.04,.34)
    for a,h,w,l in [(1.138,62.77,1.48,.66),(1.405,62.69,.78,.63),
                    (1.863,62.39,1.27,.97),(2.52,62.45,1.04,.81)]:
        dot(ash,a,h,w,l,False,.06,29)
        dot(body,a+.002,h+.12,w*.71,l*.61,False,.092,25)
        dot(pore,a+.005,h-.06,w*.31,.16,False,.129,13)
        for _ in range(5):
            dot(rng.choice([ash,body]),a+U(-.016,.016),h+U(-.81,.22),U(.08,.34),U(.07,.22),False,.072,10)
    # Dry bristles where the ends of the band were joined on the wheel.
    pool=mat('fired cobalt pool','#182F5A',.205,509,.015,.51,.58)
    skip=mat('bristle skips','#B6B5A8',.235,461,.016,.42,.26)
    for a,h,inside in [(1.13,56.71,True),(.665,57.52,True),
                       (2.23,53.21,False),(2.52,49.22,False)]:
        for j in range(6):
            length=U(.042,.159)
            start=a+U(-.049,.06)
            z=h+U(-.58,.49)
            pts=[]
            for k in range(32):
                t=k/31
                pts.append((start+t*length,z+.21*sin(3.4*t+a*3)+.033*cos(t*11)+U(-.021,.021)))
            streak([pool,pool,skip,mist,chalk,skip][j],pts,U(.058,.177),inside,.038+j*.005)
    b.make('potters marks',BOWL)


# Water against the glaze


def water_material():
    m=mat('clear rinse','#F8FDFF',.028)
    b=craft.principled(m)
    b.inputs['IOR'].default_value=1.333
    b.inputs['Transmission Weight'].default_value=1
    b.inputs['Specular IOR Level'].default_value=.66
    b.inputs['Coat Weight'].default_value=.29
    b.inputs['Coat IOR'].default_value=1.45
    b.inputs['Coat Roughness'].default_value=.112
    nt=m.node_tree
    shadow=nt.nodes.new('ShaderNodeLightPath')
    shadow.location=(-550,420)
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.location=(-230,340)
    clear.inputs[0].default_value=(.81,.84,.86,1)
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.location=(315,250)
    nt.links.new(shadow.outputs['Is Shadow Ray'],mix.inputs[0])
    sheen=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    sheen.name=P+'soft reflection'
    sheen.location=(-240,580)
    sheen.inputs['Color'].default_value=(.105,.12,.137,1)
    sheen.inputs['Roughness'].default_value=.143
    combine=nt.nodes.new('ShaderNodeAddShader')
    combine.location=(140,180)
    nt.links.new(b.outputs[0],combine.inputs[0])
    nt.links.new(sheen.outputs[0],combine.inputs[1])
    nt.links.new(combine.outputs[0],mix.inputs[1])
    nt.links.new(clear.outputs[0],mix.inputs[2])
    # The tight curved underside of each lens returns a bright line of
    # the porcelain. Approximate this light concentration without tracing
    # indirect caustics. The wall remains visible through the clear middle.
    geom=nt.nodes.new('ShaderNodeNewGeometry')
    geom.location=(-1100,25)
    z=nt.nodes.new('ShaderNodeSeparateXYZ')
    z.location=(-884,25)
    nt.links.new(geom.outputs['Normal'],z.inputs[0])
    gain=nt.nodes.new('ShaderNodeMapRange')
    gain.location=(-670,-112)
    nt.links.new(z.outputs['Z'],gain.inputs[0])
    gain.inputs['From Min'].default_value=-1
    gain.inputs['From Max'].default_value=1
    gain.inputs['To Min'].default_value=0
    gain.inputs['To Max'].default_value=1
    value=nt.nodes.new('ShaderNodeValToRGB')
    value.location=(-474,-104)
    nt.links.new(gain.outputs[0],value.inputs[0])
    e=value.color_ramp.elements
    e[0].color=(.7,.74,.77,1)
    e[1].color=(.62,.67,.69,1)
    for u,c in [(.066,1.05),(.14,1.46),(.27,1.10),(.426,.99),(.682,.974),(.823,.77),(.94,.54)]:
        e.new(u).color=(c*.983,c*.998,c,1)
    nt.links.new(value.outputs[0],b.inputs['Base Color'])
    out=nt.nodes.get('Material Output')
    out.location=(530,210)
    nt.links.new(mix.outputs[0],out.inputs[0])
    return m

def slip_angle(z):
    return SLIP_ANGLE+(.52*sin(z*.48)+.24*sin(z*.84+.56)+.7*sin(z*.17))/77

def slip_samples():
    """Monotone Hermite interpolation, sampled more tightly over the two
    pickups, so the trailing film stays against the rounded lip at speed."""
    keys=SLIP_PROFILE
    def slope(i,col):
        a,b=keys[i:i+2]
        return (b[col]-a[col])/(b[0]-a[0])
    def tangent(i,col):
        if i==0 or i==len(keys)-1:
            return 0
        a,b=slope(i-1,col),slope(i,col)
        return 2*a*b/(a+b) if a*b>0 else 0.
    for i,(a,b) in enumerate(zip(keys,keys[1:])):
        yield a
        if b[0]<=54 or (a[0]>=81 and b[0]<=94):
            dt=b[0]-a[0]
            for frame in range(a[0]+1,b[0]):
                t=(frame-a[0])/dt
                mix=t*t*(3-2*t)
                values=[]
                for col in (1,2,3):
                    curve=(1-t)*tangent(i,col)-t*tangent(i+1,col)
                    values.append(a[col]*(1-mix)+b[col]*mix+dt*t*(1-t)*curve)
                yield (frame,*values)
    yield keys[-1]


def running_drop(surface,water):
    cols=41
    def form(h,r,stretch):
        rows=[]
        for j in range(25):
            lat=-1.565*(1-j/24)
            rows.append((h+sin(lat)*r*stretch*.88,cos(lat)*r*.92,cos(lat)*r*1.33,2.076))
        for j in range(1,78):
            t=(j/77)**1.44
            z=h+t*(63.07-h)
            width=.69+.132*sin(z*1.22)+.09*sin(z*2.41)+.057*cos(z*4.12)
            depth=.143+.04*sin(z*1.73)+.046*sin(z*.79)
            blend=exp(-((z-h)/(r*stretch*1.17))**2)
            taper=min(1,sqrt(max(.000001,(63.07-z)*1.8)))
            rows.append((z,(width+(.92*r-width)*blend)*taper,(depth+(r*1.33-depth)*blend**1.25)*taper,.62+1.456*blend))
        verts=[]
        for z,w,d,span in rows:
            # lateral contact line bends at the joins and wanders up the thin film
            ang=slip_angle(z)+(.85*(slip_angle(h)-slip_angle(z))*min(1,d/1.8))
            for k in range(cols):
                u=(2*k/(cols-1)-1)*span
                x=sin(u)/sin(span)*w
                height=(cos(u)-cos(span))/(1-cos(span))*d
                # Surface tension holds a convex shoulder below the narrow neck.
                shoulder=clamp((58.9-h)/4)*clamp((z-h)/1.8)
                shoulder*=.62*exp(-((z-h-r*1.02)/1.71)**2)*(1-(u/span)**2)**1.65
                verts.append(surface(ang+x/76,z+sin(u)*.05*d+shoulder-.28*height,height-.022))
        return verts
    poses=[(frame,form(h,r,stretch)) for frame,h,r,stretch in slip_samples()]
    f=[]
    grid(f,0,len(poses[0][1])//cols,cols)
    drop=mesh('slip',poses[0][1],f,water)
    key_shapes(drop,poses)

def lens(surface,v,f,a,h,width,length,rise,inside=False,cols=12,rows=9,lean=0):
    start=len(v)
    for i in range(rows):
        t=-1.557+3.114*i/(rows-1)
        y=sin(t)
        for j in range(cols):
            u=(2*j/(cols-1)-1)*1.39
            phase=a*83+h*4
            pin=.048*sin(phase+5*y)+.044*sin(7*y+u+phase)*sin(u)
            x=width*cos(t)*sin(u)*(1-.14*y+pin)+y*lean+.108*width*y*y*sin(phase)
            d=rise*cos(t)*(cos(u)-cos(1.39))/.82-.012
            v.append(surface(a+x/76,h+length*(y+.037*sin(u+phase)*cos(t)),d*(1-.117*y+pin*.37),inside))
    grid(f,start,rows,cols,inside)

def rinse_traces(surface,water):
    rng=random.Random(WATER_SEED)
    U=rng.uniform
    v,f=[],[]
    # Cluster droplets on the visible return lip and break up the inner reflection.
    for i in range(BEADS):
        inside=i%3==1
        if inside:
            a,h=U(.52,1.925),U(31,58)
        else:
            a=U(2.02,2.77) if i<34 else U(0,tau)
            h=U(31,59)
            if abs(a-SLIP_ANGLE)<.073: a+=.15
        r=.25+U(0,1)**2*1.08
        lens(surface,v,f,a,h,r,r*U(.98,1.48),r*U(.57,.91),inside,16 if r>.67 else 11,12 if r>.67 else 8,U(-.19,.19)*r)
    mesh('clinging beads',v,f,water)
    for i,(z,offset,r,start,end) in enumerate(PICKUPS):
        v,f=[],[]
        lens(surface,v,f,slip_angle(z)+offset/76,z,r,r*1.20,r*.94,False,28,19)
        ob=mesh('gathered bead '+str(i),v,f,water)
        # Sink a tiny residual lens into the porcelain, keeping the faces
        # well defined for deformation blur on later frames.
        center=Vector(surface(slip_angle(z),z,-.22))
        hidden=[tuple(center.lerp(Vector(p),.035)) for p in v]
        key_shapes(ob,[(1,v),(start,v),(end,hidden)])
    v,f=[],[]
    for i in range(RUNS):
        inside=i<8
        a=U(.72,2.33) if inside else [2.00,2.44,2.77,3.5,4.2][i-8]
        h=U(33,51)
        length=U(4,55-h)
        w=U(.28,.72)
        k=len(v)
        for j in range(28):
            t=j/27
            width=w*(.84+.2*sin(12*t)+.15*cos(31*t)+1.31*exp(-120*(t-.12)**2))*min(1,sqrt(18*t+.001),sqrt(10*(1-t)+.001))
            for q in range(11):
                x=sin(1.2*(q/5-1))
                d=(sqrt(1-x*x)-.363)*width*(.47+exp(-128*(t-.12)**2))
                v.append(surface(a+(width*x+.43*sin(5*t+a*11)+.22*sin(17*t+a*4))/76,h+t*length,d-.018,inside))
        grid(f,k,28,11,inside)
    mesh('narrow rinse channels',v,f,water)

def inside_lip(surface,water):
    """Return of the rim. The far side passes through focus at about f76.
    A thin broken film hanging from the inside line catches the tube there."""
    rng=random.Random(GLAZE_SEED+5)
    U=rng.uniform
    v,f=[],[]
    # Asymmetric pinned meniscus at the end of a thin place in the glaze.
    for a,h,rx,ry,d,slant in ((.633,55.18,.54,.62,.35,0),
        (.643,56.96,.35,.43,.28,.05),(.525,53.26,.51,.65,.37,.04),(.795,39.21,1.21,1.62,.92,.28),
        (.747,36.52,.44,.51,.34,.06),(.807,41.7,.24,.32,.23,0),(.844,41.81,.4,.47,.34,.08),
        (.793,46.7,.51,.52,.39,.02),(.955,51.45,.36,.47,.21,.03),(.438,46.29,.79,1.18,.78,.15),
        (.451,46.92,.32,.41,.29,.03),(.429,43.29,.61,.9,.41,.04),(.472,42.58,.18,.18,.13,0)):
        lens(surface,v,f,a,h,rx,ry,d,True,22 if rx>.55 else 14,15 if rx>.55 else 10,slant)
    # Small trailing satellites near both larger clusters.
    for i in range(SATELLITES):
        a,h=rng.choice([(.575,55.6),(.737,41),(.447,45),(.612,52.2),(.877,47)])
        a+=U(-.043,.04)
        h+=U(-3.9,3.2)
        r=U(.065,.246)
        lens(surface,v,f,a,h,r,r*U(.8,1.46),r*U(.55,.94),True,9,6)
    mesh('condensed beads under lip',v,f,water)
    v,f=[],[]
    # Flattened water caught on the slightly proud ridge of slip.
    for a,h,length,r in ((.926,57.15,8.1,.49),(.475,57.94,4.1,.29),(1.12,55.86,6.2,.37)):
        start=len(v)
        for j in range(39):
            t=j/38
            scale=.55+.256*sin(9*t+.3)+.28*sin(21*t+1)
            scale*=max(.01,sin(pi*t))**.51
            for k in range(11):
                u=k/5-1
                z=h+r*(u*scale+.2*sin(4*t)-1.21*exp(-76*(t-.31)**2))
                d=r*scale*(1-u*u)*.73-.016
                v.append(surface(a+t*length/76,z,d,True))
        grid(f,start,39,11)
    mesh('thread of water along ink',v,f,water)

def draining_wall(surface,water):
    """Pin, then release. Two streaks grow from different heights and at
    different speeds as focus moves from the exterior to the back wall."""
    def cling(name,a,top,size,phase,samples):
        poses=[]
        n=21
        for frame,h,stretch,volume in samples:
            r=size*volume
            v=[];f=[]
            half=r*stretch
            def bend(z):return .44*sin(z*.44+phase)+.22*sin(z*.89-phase)
            for i in range(58):
                if i<15:
                    phi=(i/14-1)*1.565
                    z=h+half*sin(phi)
                    width=r*cos(phi)
                    d=width*.89
                else:
                    t=(i-14)/43
                    z=h+(top-h)*t**1.38
                    fringe=r*(.361+.089*sin(z*1.31+phase)+.066*cos(z*2.37)+.049*sin(z*4.1))
                    cap=exp(-((z-h)/(half*1.27))**2)
                    fade=sqrt(clamp((top-z)*1.92+.0001))
                    width=((r-fringe)*cap+fringe)*fade
                    d=(r*.89*cap**1.51+fringe*.32*(1-cap))*fade
                # The liquid is convex at the front, spreading and shallower
                # at the trailing contact line. Let the trailing edges recede.
                x=bend(z)+(bend(h)-bend(z))*clamp(d/r*1.12)
                for j in range(n):
                    u=j*2/(n-1)-1
                    dx=width*sin(u*1.44)
                    rise=d*(cos(u*1.44)-.1304)*1.15
                    v.append(surface(a+(x+dx)/76,z-rise*.2+dx*.103*sin(phase),rise-.013,True))
            poses.append((frame,v))
        grid(f,0,58,n,True)
        ob=mesh(name,poses[0][1],f,water)
        key_shapes(ob,poses)
    cling('pinned meniscus',.579,60.54,1.58,1.08,[
        (1,57.06,1.13,.78),(53,56.89,1.23,.85),(67,56.63,1.28,.97),
        (71,56.35,1.39,1),(74,55.64,1.49,.99),(76,54.45,1.62,.97),
        (78,52.81,1.69,.96),(80,50.93,1.66,.96),(83,48.71,1.46,.95),
        (86,47.43,1.27,.98),(90,46.9,1.2,.99),(96,46.61,1.16,.99),
        (102,46.53,1.14,1),(107,46.07,1.34,.98),(110,44.73,1.43,.97),
        (113,43.22,1.33,.97),(116,42.42,1.26,.97),(120,42.09,1.14,.99)])
    cling('inside tear',1.123,54.66,1.36,5.62,[
        (1,49.06,1.05,.86),(37,48.9,1.19,.92),(43,48.6,1.29,1),
        (49,47.02,1.61,.99),(52,44.76,1.53,.98),(55,42.35,1.34,.95),
        (58,41.05,1.32,.97),(62,40.47,1.26,.98),(70,40.28,1.14,.99),
        (78,40.05,1.29,.97),(84,39.31,1.43,.96),(88,37.73,1.37,.95),
        (93,36.97,1.22,.99),(120,36.78,1.19,.99)])
    # Capillary seams favour the vertical slope, wander at the glaze pits,
    # and become vanishingly thin at the top of the wet trace.
    v,f=[],[]
    for a,h,L,w,drift in [(.966,35.49,12.31,.77,.58),(.795,40.25,10.68,.54,-1.07),
                           (.700,28.44,12.41,.88,-1.26),(1.162,33.53,7.92,.54,-1.13),
                           (.777,24.36,10.12,.41,.61),(.526,53.49,6.21,.63,.62),
                           (.436,46.73,12.73,.57,.68),(.736,36.8,2.03,.19,-.34),
                           (1.044,50.47,9.64,.66,.72)]:
        start=len(v)
        for i in range(34):
            t=i/33
            x=drift*t+.28*sin(8*t+4*a)+.129*sin(19*t+a*51)+.053*cos(t*32+a*83)
            s=max(.005,(1-t))**.41*(.86+.23*cos(14*t+a*39)+.15*sin(33*t+a*11))
            for j in range(11):
                u=j/5-1
                d=w*s*(.231+.081*sin(18*t+38*a))*(1-u*u)-.012
                v.append(surface(a+(x+w*u*s)/76,h+t*L,d,True))
        grid(f,start,34,11,True)
    film=water.copy()
    film.name=P+'thin film'
    film.node_tree.nodes[P+'soft reflection'].inputs['Color'].default_value=(.045,.053,.059,1)
    mesh('capillary seams',v,f,film)

def last_sheets(surface,water):
    """Interrupted line of a receding rinse on the uphill wall.
    A few isolated, flatter patches are still pinned in the worn glaze.
    Coordinates are measured along the profile of the empty bowl."""
    rng=random.Random(3208)
    U=rng.uniform
    v,f=[],[]
    def scrap(a,h,L,W,H,slant,dip,phase,n=33,m=9,inside=True):
        # Arc of liquid has its own receding and advancing contact lines.
        # The thickest lobe extends downslope between two dry bays.
        start=len(v)
        for i in range(n):
            s=.5-.5*cos(pi*i/(n-1))
            center=.49+.24*sin(phase)
            swell=exp(-((s-center)/(.183+.048*cos(phase)))**2)
            drift=.21*sin(phase*3)
            y=slant*(s-.5)+W*(.137*sin(phase+10*s)+.093*sin(13*s+phase*4))-dip*swell
            taper=max(.001,sin(pi*s))**.531
            b=W*taper*(.87+.131*cos(13*s+phase)+.044*sin(23*s+phase*3)+.54*swell)
            for j in range(m):
                q=j/(m-1)*2-1
                w=sqrt(max(0,1-.89*q*q))-.3317
                d=H*w*taper*(.65+1.28*swell+.14*sin(17*s+phase)-.21*q)
                v.append(surface(a+((s-.5)*L+q*b*drift)/76,h+y+b*q,d-.015,inside))
        grid(f,start,n,m,not inside)

    # Caught on the return and threading through a partly dry lower edge.
    for a,z,r,L,h,k in [(.998,24.74,2.33,1.29,.91,.54),(.859,22.42,.97,.73,.42,.09),
            (1.163,33.25,1.33,1.49,.81,.05),(.697,27.9,1.39,1.94,1.22,-.24),
            (.544,19.1,1.15,1.14,.74,.08),(.972,25.01,.82,.97,.53,.2)]:
        lens(surface,v,f,a,z,r,L,h,True,20,13,k)
    for args in [
                 (1.374,55.84,5.54,.64,.34,-.7,.91,6.7),
                 (.684,60.79,7.54,.64,.41,-.86,.36,4.34)]:
        scrap(*args)
    # The rolled top and two slicks that stop above the outside line.
    for args in [(1.315,62.76,8.12,.56,.38,-.11,.23,1.12),
                 (1.798,62.1,3.36,.65,.39,.36,.16,3.9),
                 (2.387,61.63,10.3,.85,.47,-.45,.57,2.23),
                 (2.612,58.59,6.83,.71,.42,.06,.39,4.11)]:
        scrap(*args,inside=False)
    mesh('broken rinse edges',v,f,water)
    v,f=[],[]
    # Asymmetric constellations where the last sheet broke its edges.
    for a,h,r,k,inside in [
            (.948,22.21,.52,4,True),(1.089,26.81,.34,3,True),
            (1.139,29.08,.86,4,True),(.783,24.3,.67,4,True),
            (.631,23.24,.37,4,True),(.699,28.42,.29,2,True),
            (.966,35.12,1.12,6,True),(.982,37.52,.34,2,True),
            (1.213,39.82,.48,4,True),(1.26,40.62,.25,2,True),
            (1.357,53.13,.36,3,True),(1.057,59.56,.37,3,True),
            (1.429,62.5,.47,3,False),(1.242,62.24,.4,2,False),
            (2.447,58.96,1.08,5,False),(2.542,56.73,.58,3,False),
            (2.297,60.28,.55,3,False),(2.25,52.42,.49,3,False),
            (2.305,54.35,.36,2,False),(2.676,47.33,.94,4,False),
            (2.192,56.79,.46,3,False)]:
        for i in range(k):
            size=r if i==0 else U(.091,.39)*(.7+.36*r)
            dx,dz=(0,0) if i==0 else (rng.gauss(0,1.51),rng.gauss(0,1.36))
            cols,rows=(14,10) if size>.44 else (8,6)
            lens(surface,v,f,a+dx/76,min(62.72 if not inside else 61.1,h+dz),
                 size,size*U(.85,1.54),size*U(.4,.88),inside,cols,rows,U(-.32,.32)*size)
    mesh('satellites at waterline',v,f,water)


def reverse_rinse(surface,water):
    """A sparser row of beads along the outer wall facing the hatch (S2)."""
    rng=random.Random(WATER_SEED+77)
    U=rng.uniform
    v,f=[],[]
    for a,h,w in [(3.86,57,1.32),(4.041,52.8,1.89),(4.68,45.15,1.42),
                  (4.736,41.51,.91),(4.623,55.74,1.17),(5.38,34.2,1.47)]:
        lens(surface,v,f,a,h,w,w*U(1.3,1.86),w*U(.74,.97),False,14,10,.19)
        for i in range(3):
            d=U(.29,.72)
            lens(surface,v,f,a+U(-.116,.129),h-U(3.7,10.3),d,d*1.14,d*.71,False,9,7)
    mesh('rinse towards hatch',v,f,water)
    # Water spread out by a hand that has just put down the bowl. Keep
    # counter space towards the aisle open.
    b=Batch()
    for x,y,l,w,a in ((18,-77,9,2.41,.24),(-4,-87,3.8,2.8,.64),(-32,-68,2.1,1.86,.11),(13,-48,5.78,3.21,-.21)):
        b.lump(water,(x,y,-.03),(l,w,U(.62,.96)),a,.13,22,9)
    for i in range(SOUTH_BEADS):
        a=U(3.93,4.96)
        r=U(61,94)
        w=U(.65,1.54)
        b.lump(water,(r*cos(a),r*sin(a),.02),(w*1.3,w,w*.64),a,.063,12,7)
    b.make('southern scatter',BOWL)


# Filling dish and bamboo paddle


def dish():
    r=base.DISH_D*500
    section=[(0,3),(37,3),(39,2.5),(39.6,.45),(40,0,1),(44,0,1),(45,.7),(45.4,3),(47,4),
             (53,5),(61,7.2),(68,10.2),(75,14),(81,18.3),(85,21,2),(r-.4,23,2),(r,24.5,2),
             (r-.3,25.5,2),(r-1.3,26,2),(r-2.3,25.9,2),(r-4.6,24.7),(81,22.4),(76,18.9,2),
             (75,18.2),(70,15.4),(65,12.8),(60,10.8),(54,9.1),(48,8.1),(40,7.4),(32,7),(0,7)]
    clay=mat('thrown buff','#AE9178',.76,430,.18)
    cel=mat('celadon saucer','#A3B5A4',.275,132,.04,.55,.22)
    line=mat('iron oxide','#644033',.3,330,.07,.38)
    def warp(rad,z,a,j):
        chip=max(0,1-abs(a-2.46)/.099)**.7*max(0,min(1,(z-.017)/.006))
        return rad-.0035*chip+.00038*sin(3*a+1)*rad/(r*.001),z-.0048*chip+.00035*sin(5*a)*min(1,z*55)
    ob=shared._turn(P+'saucer',[(x*.001,z*.001,*s) for x,z,*s in section],[cel,clay,line],DISH,col=COL,N=192,warp=warp)
    for q in ob.data.polygons:
        x,y,z=q.center*1000
        if abs(math.atan2(y,x)-2.46)<.079 and hypot(x,y)>80 and z>17:
            q.material_index=1
            q.use_smooth=False
    return ob

def dish_z(x,y):
    r=hypot(x,y)
    return lerp_table(r,[(0,7),(32,7),(40,7.4),(48,8.1),(54,9.1),(60,10.8),(65,12.8),
                         (70,15.4),(75,18.2),(81,22.4),(86,25.9)])+.35*sin(5*math.atan2(y,x))*min(1,r/32)

def ageing_dish():
    """Firing freckles, a halo of unglazed stone at the bite in the rim,
    and faint circular traces left by the paddle."""
    rng=random.Random(GLAZE_SEED+31)
    U=rng.uniform
    speck=mat('iron bleeds','#83553D',.53,631,.037,.16,.42)
    under=mat('saucer bloom','#768675',.39,212,.041,.3,.32)
    milk=mat('burnish','#DCCFB1',.27,327,.026,.54,.34)
    b=Batch()
    for i in range(SAUCER_SPOTS):
        a=U(0,tau)
        r=U(33,82)
        if abs(a-2.46)<.11: r-=8
        x,y=cos(a)*r,sin(a)*r
        rad=U(.15,.64)
        slope=(dish_z(x+.23*cos(a),y+.23*sin(a))-dish_z(x,y))/.23
        b.lump(rng.choice([under,milk,speck]),(x,y,dish_z(x,y)+.03),(rad,rad*U(.67,1.48),.105),a,.21,7,4,slope)
    for i in range(SAUCER_SCORES):
        a0=U(-1.9,1.02)
        r0=U(27,66)
        pts=[]
        for j in range(16):
            a=a0+j*.041
            r=r0+.44*cos(a*4)+.082*j
            x,y=r*cos(a),r*sin(a)
            pts.append((x,y,dish_z(x,y)+.047))
        b.cord(under if i%3==0 else milk,pts,[U(.061,.24) for _ in pts],5,.48)
    b.make('saucer wear')

def filling(water):
    """A short crescent pushed up the side of the dish, with a clear paddle scrape."""
    rng=random.Random(FOOD_SEED)
    U=rng.uniform
    meat=[mat('ground loin'+str(i),h,.264+i*.019,441,.46,.36,.55,sss=1.36) for i,h in enumerate(
          ('#BB7265','#BB7362','#E09783','#A35F56','#C27166','#D78D7E'))]
    fat=mat('cut fat','#F5DDC8',.33,414,.24,.23,.3,sss=2.24)
    ivory=mat('white bulb','#D7D891',.51,298,.12,.11,.42,sss=.56)
    green=mat('chive base','#91A44E',.37,330,.15,.22,.49,sss=.5)
    tips=mat('chive blade','#5C7743',.38,210,.12,.27,sss=.54)
    skin=mat('darkened edge','#9B604D',.52,380,.21,.1,.41)
    wet=mat('soy and juices','#BA7360',.16,360,.03,.62,.45)
    craft.principled(wet).inputs['Transmission Weight'].default_value=.70
    b=Batch()
    # u along meat crescent (0..1), v from the scraped edge (-1) to the rim.
    def bank(u,v):
        a=1.03+2.69*u+.036*sin(v*4+u*23)
        p=max(0,sin(u*pi))**.45
        r=45+6*sin(u*6.7+1)+(19+6*sin(u*9+1)+4*sin(u*31))*v*p
        r+=1.6*sin(u*54+v*3)+2.1*sin(9.8*u-4*v)
        x,y=r*cos(a),r*sin(a)
        lump=2*sin(24*u+v*3)+2.1*sin(12*u+v*1.15)+1.8*cos(v*8+53*u)
        h=p*max(0,1-v*v)**.58*(17.6+lump+3.75*sin(5*u+.17)+3.36*sin(18*u))
        return x,y,dish_z(x,y)+h
    for j in range(28):
        for i in range(82):
            u,v=i/81,2*j/27-1
            x,y,z=bank(u,v)
            b.v.append((x,y,z+U(-1.21,1.23)-.72))
    grid(b.f,0,28,82,True)
    b.commit(meat[0])
    for i in range(PORK):
        u,v=U(.053,.957),U(-.91,.84)
        x,y,z=bank(u,v)
        b.lump(rng.choice(meat),(x,y,z-1.35),(U(3.3,7.35),U(2.9,5.66),U(3.2,5.83)),
               U(-pi,pi),.41,14,9,U(-.34,.41),.99)
    for i in range(FAT):
        x,y,z=bank(U(.029,.97),U(-.93,.77))
        b.lump(fat,(x,y,z+.58),(U(1.68,3.67),U(.98,2.79),U(1.2,2.43)),U(0,tau),.32,11,7,.12,.69)
    for i in range(STRANDS):
        u,v=U(.057,.927),U(-.85,.79)
        x,y,z=bank(u,v)
        a=U(0,tau)
        rad=U(.69,1.85)
        half=U(3,8.5)
        pts,rr=[],[]
        for j in range(12):
            t=(2*j/11-1)
            w=sin(4*t+i)*1.5+t*t*1.8
            pts.append((x+half*t*cos(a)-w*sin(a),y+half*t*sin(a)+w*cos(a),z+1.87-4.2*t*t+.64*sin(5*t)))
            rr.append(rad*(1-.42*t*t)*U(.78,1.2))
        b.cord(rng.choice([fat,meat[5],meat[4],meat[0],meat[1],meat[3]]),pts,rr)
    for i in range(FLECKS):
        x,y,z=bank(U(.06,.98),U(-.98,.56))
        b.lump(rng.choice([tips,green,ivory,tips]),(x,y,z+1.02),(U(1.36,3.37),U(.7,1.81),U(.84,1.61)),U(0,tau),.23,10,6,.17,.61)
    pts=[bank(.15+j*.006,-.97) for j in range(69)]
    b.cord(skin,pts,[U(.51,1.48) for _ in pts],7,.58)
    # The face pushed against the rim resolves at the very end of S3.
    edge_rng=random.Random(FOOD_SEED+313)
    draw=edge_rng.uniform
    for index in range(MARGIN_PORK+MARGIN_FAT):
        u=draw(.165,.549)
        v=draw(.71,.994)
        x,y,z=bank(u,v)
        is_fat=index>=MARGIN_PORK
        material=fat if is_fat else edge_rng.choice(meat[:5])
        size=draw(.88,1.58) if is_fat else draw(1.48,3.28)
        b.lump(material,(x,y,z-.24),(size*draw(1.09,1.72),size*.84,size*draw(.81,1.28)),
               draw(-2,1),.36,11,7,draw(-.46,.44),.71)
    b.make('seasoned mince')
    paste(b,(meat,fat,green,tips,ivory),wet)
    puddle=Batch()
    for i in range(JUICES):
        a=U(.35,4)
        r=U(13,30)
        x,y=r*cos(a),r*sin(a)
        puddle.lump(wet,(x,y,dish_z(x,y)-.14),(U(3.2,11.4),U(2,4.13),U(.4,1.1)),a+pi/2,.28,16,7)
    for i in range(AIR):
        x,y=U(-23,-7),U(-12,14)
        r=U(.34,1.21)
        puddle.lump(water,(x,y,dish_z(x,y)+.08),(r,r,r*.77),0,.033)
    for i in range(SMEARS):
        a=.74+i*.54
        pts=[]
        for j in range(24):
            t=j/23
            r=19+t*(25+3*i)
            x,y=r*cos(a-t*.8),r*sin(a-t*.8)
            pts.append((x,y,dish_z(x,y)+.1))
        puddle.cord(meat[5-i],pts,[U(.55,1.5)*(j/11+.08) for j in range(24)],8,.32)
    puddle.make('pork smears and brine')
    scrape_margin((meat,fat,green,tips,ivory),wet,bank)
    return meat,fat,green,tips,ivory

def paste(ground,ingredients,wet):
    """Follow the face of the mince and the curve of the dish. Irregular
    cut fat, ribbed streaks of ginger, short scallion slivers, juice dragged
    onto the celadon where the paddle caught on the rim."""
    meat,fat,green,tips,ivory=ingredients
    ginger=mat('shaved ginger','#DDAC67',.38,680,.11,.16,.32,sss=.65)
    dark=mat('scallion curls','#496635',.32,236,.063,.32,.44,sss=.32)
    shine=mat('ground paste','#CE8571',.237,592,.23,.45,.53,sss=1.29)
    stain=mat('dried streak','#9A5540',.38,276,.07,.14,.36)
    rng=random.Random(45106)
    U=rng.uniform
    b=Batch()
    # Sample the upper and near-facing surfaces. Some pieces get embedded,
    # others sit proud in the film of juice.
    tree=BVHTree.FromPolygons(ground.v,ground.f,all_triangles=False)
    for j in range(107):
        a=U(1.12,2.45)
        r=U(33,62)
        direction=Vector((.59,-.41,-1)).normalized()
        pt=Vector((r*cos(a),r*sin(a),25))
        q,normal,_,_=tree.ray_cast(pt-direction*46,direction,70)
        if q is None:continue
        if normal.dot(direction)>0:normal=-normal
        q=q-.18*normal
        m=[fat,fat,ginger,ivory,tips,dark][j%6] if j<71 else rng.choice([shine,shine,meat[2],meat[5],meat[4]])
        s=U(.8,1.74) if j<71 else U(1.5,2.57)
        b.lump(m,q,(s*U(1.24,1.78),s*U(.43,.92),s*U(.71,1.17)),
               a+U(.2,2.33),.32,8,6,U(-.52,.52),.88)
    b.make('cut fat ginger and green')
    # Wipe marks taper toward the rim. Individual strands split off
    # at the edges, with a few pieces scraped almost clear of the pile.
    b=Batch()
    coat=mat('translucent pork wipe','#CE9180',.21,356,.061,.43,.43)
    craft.principled(coat).inputs['Transmission Weight'].default_value=.51
    for i,(a0,arc,r0,r1,width) in enumerate([
        (1.62,-.723,54,80.7,3.54),(1.679,-.535,57,83,1.06),
        (1.87,-.622,54,75,1.76),(1.87,.511,55,78,2.43),(1.298,-.53,58,75,1.08)]):
        for h in range(3):
            pts=[];rr=[]
            start=len(b.v)
            for j in range(29):
                t=j/28
                a=a0+t*arc
                r=r0+(r1-r0)*t+(4.2+h*.66)*sin(pi*t)+h*1.34+.21*sin(t*19+i)
                r=min(84.1,r)
                x,y=r*cos(a),r*sin(a)
                w=width*(.08+sin(pi*t)**.63)*U(.29,1.38)
                w*=.74+.33*cos(t*17+i+h)
                # Follow the slope across the width of the swipe as well.
                for k in range(4):
                    q=k/1.5-1.
                    rho=min(84.46,r+q*w*[1.24,.61,.28][h])
                    X,Y=rho*cos(a),rho*sin(a)
                    b.v.append((X,Y,dish_z(X,Y)+.071+.038*h+(.096*w+.043)*(1-q*q)))
            grid(b.f,start,29,4,arc<0)
            b.commit([coat if i!=1 else wet,wet if i%2 else shine,stain][h])
        for j in range([8,3,6,5,3][i]):
            t=U(.33,.97)
            a=a0+t*arc
            r=min(83.1,r0+(r1-r0)*t+4.2*sin(pi*t)+U(-2.87,3.45))
            x,y=r*cos(a),r*sin(a)
            rad=U(.48,1.8)
            b.lump(rng.choice([shine,meat[1],fat,meat[3],stain]),(x,y,dish_z(x,y)+.14),
                  (rad*.77,rad*1.41,rad*.58),a,.31,8,5,.54)
    b.make('paddle wipes on celadon')


def scrape_margin(ingredients,wet,bank):
    """Small loose bits pushed ahead of the main ridge, then the near-dry
    residue left by the last two sweeps of the paddle through the centre."""
    rng=random.Random(FOOD_SEED+12)
    U=rng.uniform
    meat,fat,green,tips,ivory=ingredients
    b=Batch()
    rind=mat('dried savoury edge','#AA6650',.5,397,.09,.1,.62)
    for x,y,count,radius in [(-24,-28,9,7),(-49,17,15,9),(21,33,8,6),(-16,36,13,9),(-4,46,6,3)]:
        for i in range(count):
            q=U(-pi,pi)
            r=U(1,radius)
            X=x+cos(q)*r
            Y=y+sin(q)*r
            b.lump(rng.choice([meat[1],meat[2],meat[0],fat,green,rind]),(X,Y,dish_z(X,Y)+.27),
                (U(1.6,4.71),U(1.08,2.52),U(1.17,2.65)),U(0,pi),.31,10,7,.14,.71)
    # Flecks in the glistening face actually seen above the rim.
    for j in range(TOP_BITS):
        u=U(.16,.86)
        x,y,z=bank(u,U(-.365,.58))
        b.lump(rng.choice([fat,tips,ivory,green,meat[1],meat[3]]),(x,y,z+1),
               (U(1.3,3.47),U(.76,1.98),U(1.34,2.88)),U(0,pi),.37,11,7,U(-.37,.54),.98)
    # Broad near-transparent arcs with a broken, darker leading lip.
    for i in range(14):
        pts=[]
        off=U(-1.5,1.5)
        a0=U(-.37,.36)+(-1 if i<4 else .041)
        for j in range(23):
            t=j/22
            a=a0+t*(.57+.034*i)
            r=32+off+1.28*i-9*sin(pi*t)
            x,y=r*cos(a),r*sin(a)
            pts.append((x,y,dish_z(x,y)+.076))
        b.cord(wet if i%4 else meat[5],pts,[U(.31,1.51)*(.33+.94*sin(j*pi/22)) for j in range(23)],6,.21)
    b.make('scraped streaks and fragments')

def paddle(ingredients):
    meat,fat,green,tips,ivory=ingredients
    cane=mat('split bamboo','#B57F47',.43,188,.073,.1,.53,(.094,1,1))
    knot=mat('bamboo nodes','#82532F',.48,368,.07,.15,.33,(.23,1,1))
    light=mat('scraped bamboo','#D9AE7B',.55,404,.05,.1,.4,(.13,1,1))
    # Slopes up from dish floor to rim. Local positive X follows grain.
    pos=DISH[0]+.008,DISH[1]-.014,DISH[2]+.00757
    yaw=-.49
    def shape(x):
        width=lerp_table(x,[(0,7.5),(.54,10),(2,11.3),(8,12.8),(25,12.5),(45,10.83),(61,7.25),
                             (79,6.84),(119,7.55),(145,8.38),(150,8.06),(154,6.74),(157,4.25),(158,1.5)])
        h=lerp_table(x,[(0,.56),(2,1.03),(36,2.28),(73,2.22),(130,1.67),(155,1.66),(158,.96)])
        return width,h, .292*x+.62*sin(x*.061)
    v,f=[],[]
    for x in range(159):
        w,h,z=shape(x)
        for i in range(32):
            a=tau*i/32
            y=math.copysign(abs(cos(a))**.47,cos(a))
            dx=max(0,1-abs(x-19)/4)**1.6*max(0,y-.78)*11
            Z=h*math.copysign(abs(sin(a))**.44,sin(a))
            v.append((x,y*w-dx,z+Z+.65*y*y))
    grid(f,0,159,32,wrap=True)
    f.extend((tuple(range(32))[::-1],tuple(range(len(v)-32,len(v)))))
    ob=mesh('nicked spatula',v,f,cane,pos)
    ob.rotation_euler.z=yaw
    ob.data.materials.append(light)
    ob.data.materials.append(knot)
    for poly in ob.data.polygons:
        x,y,z=poly.center*1000
        if abs(x-19)<3 and y>8: poly.material_index=1
        elif (abs(x-103)<.8 or abs(x-105)<.7): poly.material_index=2
    paddle_patina(ob,ingredients,shape)
    balance_grip(ob)
    b=Batch()
    rng=random.Random(FOOD_SEED+1)
    U=rng.uniform
    for i in range(33):
        x,y=U(1,131),U(-5.85,5.85)
        l=U(6,26)
        pts=[]
        for j in range(7):
            X=x+j*l/6
            w,h,z=shape(X)
            Y=y+.16*sin(X*.1+i)
            top=h*max(0,1-abs(Y/w)**(2/.47))**.22
            pts.append((X,Y,z+top+.65*(Y/w)**2-.04))
        b.cord(rng.choice([light,knot]),pts,[.018,.08,.113,.13,.12,.065,.014],5,.89)
    for i in range(12):
        x,y=U(2,43),U(-8,7)
        w,h,z=shape(x)
        b.lump(rng.choice([fat,meat[2],meat[1],meat[4],green]),(x,y,z+h+.26),
               (U(1.33,4.71),U(.62,2.06),U(.44,1.56)),.08,.22,10,7,.24)
    ob=b.make('paddle score and remnants',pos)
    ob.rotation_euler.z=yaw
    balance_grip(ob)

def paddle_patina(ob,ingredients,shape):
    """Blade has absorbed oil. Cut side of the split cane is streaked and paler."""
    meat,fat,green,tips,ivory=ingredients
    m=ob.data
    blade=mat('bamboo oiled end','#925833',.42,237,.081,.23,.55,(.21,1,1))
    worn=mat('bamboo palm','#A16C41',.39,168,.044,.18,.32,(.14,1,1))
    black=mat('carbonized band','#6A412C',.49,214,.061,.13,.4,(.14,1,1))
    m.materials.append(blade)
    m.materials.append(worn)
    m.materials.append(black)
    for face in m.polygons:
        x,y,z=face.center*1000
        if face.material_index!=0: continue
        if x<=19.6+3.12*sin(y*1.7)+1.67*sin(3.77*y): face.material_index=3
        if (x>115+5.95*cos(3*y) and x<151 and abs(y)<6.9): face.material_index=4
        if abs(x-96)<1.23 or abs(x-93)<.9: face.material_index=5
    b=Batch()
    rng=random.Random(FOOD_SEED+4)
    U=rng.uniform
    for i in range(17):
        x,y=U(1.11,15.7),U(-8.2,8.2)
        w,h,z=shape(x)
        b.lump(rng.choice(meat+[fat,green]),(x,y,z+h+.32+.5*(y/w)**2),(U(1.12,3.81),U(.67,1.66),U(.54,1.69)),
               U(-.71,.8),.24,11,6,.28)
    for i in range(8):
        pts=[]
        for j in range(9):
            x=130+.19*i+j*3.01
            w,h,z=shape(x)
            y=-4.11+i*1.23+.16*sin(i*.51+j*1.4)
            pts.append((x,y,z+h+.65*(y/w)**2-.08))
        b.cord(black if i==6 else m.materials[1],pts,[U(.09,.185) for j in range(9)],5,.79)
    pat=b.make('filling on blade',ob.location)
    pat.rotation_euler=ob.rotation_euler
    balance_grip(pat)

def balance_grip(ob):
    # Shorten the narrow grip beyond the fulcrum so the paddle actually leans
    # into the dish. Preserve the inclination along the split.
    for v in ob.data.vertices:
        cut=max(0,v.co.x-.076)*.228
        v.co.x-=cut
        v.co.z-=cut*.292
    ob.data.update()


# Sheets, trimmings and the corner of the cloth


def wrapper_stack():
    raw=craft.dough(P+'raw skins',color=shared.linear(shared.RICE),wet_coat=.022,see_through=.16,
                    wrinkles=.46,seed=DOUGH_SEED,thickness_mm=shared.THICKNESS*1000)
    # Hand cut sheets. The old stack leans, one corner of the new sheet has torn away.
    states=[(162,14,-.08),(165,15,-.16),(163,14,-.12),(164,12,-.23),(171,17,-.014),(168,14,.23)]
    below=None
    for k in range(SHEETS):
        X,Y,angle=states[k]
        n=28
        v,f=[],[]
        for j in range(n):
            for i in range(n):
                a,b=i/(n-1)*2-1,j/(n-1)*2-1
                rip=clamp((a+b-1.52)/.48) if k==SHEETS-1 else 0
                x=a*shared.SHEET*500+.26*sin(b*8+k)+.105*sin(b*33+k)-rip*(9+1.55*cos(87*b))
                y=b*shared.SHEET*500+.42*sin(a*4-k)+.17*sin(a*17+k)-rip*(9+.9*sin(a*115))
                x,y=X+x*cos(angle)-y*sin(angle),Y+y*cos(angle)+x*sin(angle)
                swale=.31+.19*sin(x*.22+y*.11)+.135*sin(y*.4)*sin(x*.16)
                edge=(abs(a*b)**4)*(.56+.39*sin(a+b+k))
                peel=clamp((-a+b-1.29)/.71)
                free=clamp((a-b-1.42)/.58)
                curl=(k/5)**5*(7.6*peel**1.6+3.5*free*free)
                # Settle each newly cut skin against the actual one below.
                th=shared.THICKNESS*1000
                z=th*(k+.42)+edge*.31+swale*.21+curl
                if below:
                    prev=below.ray_cast((x,y,25),(0,0,-1),30)[0]
                    if prev is not None:
                        z=max(z,prev.z+th+.009)
                v.append((x+curl*.17,y-.26*curl,z))
        grid(f,0,n,n)
        below=BVHTree.FromPolygons(v,f)
        ob=mesh('square %02d'%k,v,f,raw,DISH)
        mod=ob.modifiers.new(P+'skin thickness','SOLIDIFY')
        mod.thickness=shared.THICKNESS
        mod.offset=0
        if k==SHEETS-1:
            poses=[]
            for fr,lift in ((1,0),(16,.38),(29,0),(54,-.13),(63,.12),(77,0),(92,.47),(111,0),(120,.09)):
                verts=[]
                for index,(x,y,z) in enumerate(v):
                    u=(index//n-index%n)/(n-1)
                    d=clamp((u-.5)*2)**2*lift*10
                    verts.append((x+d*.29,y-d*.48,z+d))
                poses.append((fr,verts))
            key_shapes(ob,poses)
    return raw

def cutoffs(raw):
    # Both ends touch or turn on edge. Slight waviness across the width.
    for k,(X,Y,a) in enumerate(((109,53,1.09),(241,-66,2.39))[:OFFCUTS]):
        v,f=[],[]
        for i in range(59):
            t=i/58
            phi=2*pi*(t-.25)
            hump=(.5+.5*sin(phi))**1.8
            x=t*43+3.1*sin(phi+1)
            y=6.7*sin(5.7*t)+2*k
            z=.30+hump*(11+4*k)+.44*(.58+.4*sin(phi*3))
            for j in range(8):
                u=j/7*2-1
                w=(3.6+.54*sin(t*12)+.21*sin(t*41))*(1-t*.53)*u
                shift=hump*.91+w*.033
                s=y+w*cos(shift)
                v.append((X+x*cos(a)-s*sin(a),Y+s*cos(a)+x*sin(a),z+w*sin(shift)))
        grid(f,0,59,8,True)
        floor=min(p[2] for p in v)
        ob=mesh('rolled trimming',[(x,y,z-floor+.245) for x,y,z in v],f,raw,DISH)
        mod=ob.modifiers.new(P+'cut edge','SOLIDIFY')
        mod.thickness=shared.THICKNESS
        mod.offset=0

def scallions(ingredients):
    _,_,green,dark,pith=ingredients
    b=Batch()
    # mm from the saucer. Split hollow stems have a sloping cut and distinct inner wall.
    specs=[(-118,-29,1.27,63,4.66),(-99,26,1.89,36,3.96),(73,66,.41,40,3.37)]
    for k,(x,y,a,L,r) in enumerate(specs[:TOPS]):
        start=len(b.v)
        for layer in range(2):
            for i in range(18):
                t=i/17
                for j in range(17):
                    theta=tau*j/16
                    theta+=.55*t*t*sin(theta/2+.4*k)**2
                    R=r*(1-.3*layer)*(.96-.27*t+.07*sin(theta*3+k))
                    dx=t*L+R*.46*sin(theta)
                    dy=R*1.27*cos(theta)+sin(pi*t)*5
                    Z=r*(.77-.21*t)+R*.77*sin(theta)+t**6*(6+4*k)
                    b.v.append((x+dx*cos(a)-dy*sin(a),y+dy*cos(a)+dx*sin(a),Z))
            grid(b.f,start+layer*18*17,18,17,layer==1)
            b.commit((green if k==1 else dark) if layer==0 else green)
        for i in [0,17]:
            for j in range(16):
                m=start+i*17+j
                b.f.append((m,m+306,m+307,m+1))
        for j in [0,16]:
            for i in range(17):
                m=start+i*17+j
                b.f.append((m,m+17,m+323,m+306))
        b.commit(pith)
        shift=min(z for x,y,z in b.v[start:])+.064
        b.v[start:]=[(x,y,z-shift) for x,y,z in b.v[start:]]
    b.make('split onion tops')
    bits=Batch()
    rng=random.Random(FOOD_SEED+64)
    for x,y,r in [(-127,46,3.8),(-98,-37,3.1),(41,94,3.76),(-148,55,2.74),(-44,-95,3.8)]:
        q=rng.uniform(.32,2.73)
        pts=[(x+r*1.29*cos(q+t*.3),y+r*.88*sin(q+t*.3),1.07+.4*sin(q+t*.9)) for t in range(21)]
        bits.cord(rng.choice([green,dark,pith]),pts,[1.02]*21,7)
    bits.make('cut rings')

def damp_cloth():
    rng=random.Random(RAG_SEED)
    cotton=mat('greyed cotton','#A9A18C',.91,117,.39,0,.5,(1.91,.7,1))
    stripe=mat('indigo thread','#47565D',.8,153,.24,0,.5,(.72,1.88,1))
    seam=mat('pale selvage','#D4C2A5',.82,332,.21)
    rust=mat('match thread','#8B5143',.65,373,.2)
    # Folded rag on the far side of the board. Three connected plies,
    # a ragged lip and one turned up corner.
    def folded(u,v,k):
        a=.101
        x=(u-.5)*112+3*sin(7*v)+k*.45
        y=v*155+sin(6*u+4*v)*2.1-k*2.69
        edge=max(0,1-hypot(u,1-v)*3.2)
        folds=2.52*sin(u*21+2.9*v+sin(11*v))+1.73*sin(14*v+7*u)+.66*sin(41*u+26*v)
        z=1.105+k*2.94+(.21+.19*k)*max(0,2.52+folds)+edge**2*6*k
        return 193+x*cos(a)-y*sin(a),113+y*cos(a)+x*sin(a),z
    v,f,idx=[],[],[]
    nx,ny=53,62
    for k in range(3):
        start=len(v)
        for j in range(ny):
            for i in range(nx):
                v.append(folded(i/(nx-1),j/(ny-1),k))
        grid(f,start,ny,nx,k==1)
        for j in range(ny-1):
            for i in range(nx-1):
                idx.append(1 if i in (3,5,6,7,46,49) or j in (2,3,55,57) else 2 if i in (1,50) else 0)
    # Connect the alternating edges with rolled cloth instead of open layers.
    for k in range(2):
        endpoint=(ny-1 if k==0 else 0)
        old=k*nx*ny+endpoint*nx
        for step in range(1,9):
            phi=step*pi/8
            t=.5-.5*cos(phi)
            new=len(v) if step<8 else (k+1)*nx*ny+endpoint*nx
            for i in range(nx):
                if step<8:
                    p=Vector(folded(i/(nx-1),1-k,k))
                    q=Vector(folded(i/(nx-1),1-k,k+1))
                    mid=p.lerp(q,t)
                    mid.y+=(1-2*k)*sin(phi)*max(2.08,(q.z-p.z)*.62)
                    v.append(tuple(mid))
                if i:
                    f.append((old+i-1,old+i,new+i,new+i-1))
                    idx.append(1 if i in (4,6,7,8,47,50) else 2 if i in (2,51) else 0)
            old=new
    ob=mesh('folded wiping rag',v,f,cotton,DISH)
    ob.data.materials.append(stripe)
    ob.data.materials.append(rust)
    ob.data.polygons.foreach_set('material_index',idx)
    mod=ob.modifiers.new(P+'cotton thickness','SOLIDIFY')
    mod.thickness=.00230
    mod.offset=0
    b=Batch()
    for i in range(STITCHES):
        u=i/STITCHES+.003
        b.cord(seam,[(x,y,z+1.06) for x,y,z in (folded(u+t*.015,.021,2) for t in (0,.5,1))],[.12,.38,.19],5)
    for i in range(FRAYS):
        x,y,z=folded(rng.choice([.0,1.0]),rng.random(),rng.randrange(3))
        direction=1 if x>193 else -1
        l=rng.uniform(2,9) if i>1 else 18
        pts=[(x+direction*(j*l/14+sin(j*.6+i)),y+sin(j*.46)*2.9,max(.04,z*(1-.052*j)+sin(.5*j))) for j in range(15)]
        b.cord(rng.choice([stripe,seam,cotton]),pts,[.31-.016*j for j in range(15)],5)
    b.make('selvage stitches and fraying')


# Traces on the bench


def bench_traces(water):
    rng=random.Random(DOUGH_SEED+77)
    U=rng.uniform
    flour=mat('clinging starch','#E5D5B3',.86,620,.23,0,.31)
    clump=mat('wetted flour','#BD9B68',.71,485,.13)
    flour_at_stack(flour,clump)
    b=Batch()
    for i in range(SPECKS):
        a=U(0,tau)
        r=U(40,72)
        x,y=168+r*cos(a),13+r*sin(a)
        if 123<x<210 and -36<y<59: y=61 if y>14 else -39
        b.lump(flour,(x,y,.16),(U(.47,2.33),U(.53,1.68),U(.18,.91)),a,.23,7,5)
    for i in range(DRAGS):
        x,y=U(93,183),U(-75,-52)
        l=U(12,58)
        pts=[(x+l*j/23,y+.52*sin(.33*j)+j*.43,.025) for j in range(24)]
        b.cord(flour if i!=2 else clump,pts,[U(.32,1.92)*(.98-j/24) for j in range(24)],7,.22)
    b.make('scraper drags and flour')
    b=Batch()
    for i in range(SCATTER):
        x=U(-94,-33) if i<8 else U(-47,84)
        y=U(26,98) if i<8 else U(72,111)
        rad=.47+U(0,1)**2*1.96
        b.lump(water,(x,y,-.19*rad),(rad,U(.86,1.73)*rad,.68*rad),U(0,pi),.055,14,9)
    for i in range(4):
        x,y=[(-64,66),(-59,77),(39,57),(-23,-63)][i]
        b.lump(water,(x,y,-.117),(U(3.61,8.33),U(1.87,4.86),.41),U(0,tau),.22,29,8)
    b.make('small splashes',BOWL)
    b=Batch()
    b.lump(clump,(-26,22,.52),(2.16,.98,.71),.54,.22)
    b.make('grain caught under foot',BOWL)
    return flour,clump

def flour_at_stack(flour,clump):
    """Pale patches worked into the bench and short trails pulled by the cutter.
    Leave breaks between drags so some of the wood grain shows through."""
    rng=random.Random(DOUGH_SEED+13)
    U=rng.uniform
    b=Batch()
    for i in range(FLOUR_FALL):
        x,y=rng.choice([(185,-45),(132,-51),(103,27),(213,16),(198,60),(130,67),(97,-26),(205,-19)])
        X=x+rng.gauss(0,10.06)
        Y=y+rng.gauss(0,6)
        # Open between dish and stack, skirting the covered part of the pile.
        if X<92: X=92+abs(92-X)*.69
        if 124<X<210 and -36<Y<59:
            Y=59+abs(Y-59)*.21 if Y>14 else -36-(Y+36)*.22
        r=.126+.83*U(0,1)**3
        b.lump(flour if i%14 else clump,(X,Y,.014),(r*U(1,2.6),r,r*U(.22,.67)),.24+U(-.36,.44),.32,6,4)
    for i in range(FLOUR_STREAKS):
        x=U(94,192)
        y=U(-62,-45)
        l=U(5,28)
        pts=[(x+t*l/9,y+.22*sin(.69*t)+.4*t,.052) for t in range(10)]
        b.cord(flour,pts,[U(.065,.58) for _ in pts],5,.25)
    b.make('scattered starch by stack')

def last_drip(surface,water):
    """A smaller accumulation just round the shoulder. Pendant stretches,
    releases, drops under gravity and spreads onto the wood at 24 fps.
    Sample the brief flight at subframes for the 180 degree shutter."""
    angle=1.744
    x,y,z=surface(angle,44.8,1.44)
    n=28
    f=[]
    grid(f,0,23,n,wrap=True)
    f.extend((tuple(range(n))[::-1],tuple(range(22*n,23*n))))
    def pendant(width,depth,dz,neck=0,fall=0,radius=0,rim=0,stain=0):
        v=[]
        for i in range(23):
            phi=(i/22-.5)*3.139
            u=sin(phi)
            w=cos(phi)
            base=z-dz-fall+u*depth
            for k in range(n):
                a=k*tau/n
                # Large contact angle while pinned. The neck draws back to
                # the glaze, then the falling bead oscillates toward round.
                flare=clamp((u-.36)/.63)
                r=width*w*(1-.081*u)*(1-neck*.42*flare)
                Z=base+neck*flare**2*3.43
                dx=-neck*flare*.71*cos(angle)
                dy=-neck*flare*.71*sin(angle)
                if radius:
                    wave=.067*sin(3*a+.38)+.039*sin(5*a)+.04*sin(8*a+1)
                    r=radius*w*(1+stain*wave)
                    Z=max(-.14,-.101+u*depth+rim*w**7*(.83+.26*sin(6*a)))
                v.append((x+r*cos(a)+dx,y+r*sin(a)+dy,Z))
        return v
    poses=[]
    for frame,r,h,d,k in [(1,.89,1.35,-.43,0),(31,1.16,1.61,-.11,0),
             (48,1.51,1.88,.04,.06),(56,1.83,2.12,.22,.12),
             (61,2.07,2.2,.62,.19),(64,2.15,2.28,1.25,.51),
             (65,2.12,2.43,2.05,.64),(65.5,2.04,2.51,3.14,.84),
             (66,1.93,2.5,4.57,1)]:
        # Hide behind the contour early, while the first lens is on the lip.
        # The contact advances outwards as more water gathers.
        pin=lerp_table(frame,[(1,1.95),(31,1.04),(48,.43),(56,.13),(61,0)])
        poses.append((frame,[(px-pin*cos(angle),py-pin*sin(angle),pz)
                             for px,py,pz in pendant(r,h,d,k)]))
    # 3.4 mm/frame at detachment. Land when the lower pole just hits the plank.
    vel=3.4
    acc=9810/(24**2)
    t0=(sqrt(vel*vel+2*acc*(z-4.57-2.16))-vel)/acc
    for j in range(1,17):
        t=t0*j/16
        h=2.16+.38*cos(8*t)*exp(-t*1.46)
        poses.append((66+t,pendant(2.16*sqrt(2.16/h),h,4.57,exp(-t*8.36),vel*t+.5*acc*t*t)))
    hit=66+t0
    for dt,r,h,rim,k in [(.073,2.87,2.88,.31,.21),(.16,3.42,1.54,1.09,.61),
                    (.31,4.74,.81,1.68,1),(.52,4.4,.93,.46,.93),
                    (.8,3.74,1.74,.09,.68),(1.26,4.17,1.11,.27,.9),
                    (2.1,4.31,1.17,.09,.93),(4.,4.39,1.03,0,1),
                    (16.,4.51,.96,0,1),(52.,4.72,.84,0,1)]:
        poses.append((hit+dt,pendant(0,h,0,radius=r,rim=rim,stain=k)))
    ob=mesh('late drip',poses[0][1],f,water)
    key_shapes(ob,poses)
    # Pinched-off residue retracts into a lens. A wet hem remains visible.
    poses=[]
    for frame,h,r,d in [(1,45.97,.49,.29),(26,45.98,.77,.57),(43,46.1,1.56,1.72),
            (63,45.15,1.84,2.48),(65.75,44.66,1.39,2.15),
            (66.32,45.1,.92,1.03),(69,45.34,.88,.72),(120,45.18,.9,.68)]:
        v=[];f=[]
        lens(surface,v,f,angle,h,r,r*1.63,d,False,18,16,.18)
        poses.append((frame,v))
    ob=mesh('drip heel',poses[0][1],f,water)
    key_shapes(ob,poses)
    # Three thrown beads. Short secondary arcs with the same gravity.
    for i,(a,r,peak,dist) in enumerate([(1.47,.43,3.57,4.44),(.36,.55,4.67,5.21),(2.13,.39,2.55,4.9)]):
        t_air=2*sqrt(2*peak/acc)
        poses=[]
        for t in (0,.17,.4,.58,.77,1,1.24,1.65,3):
            b=Batch()
            dr=3.28+dist*min(1.07,t)
            c=(x+dr*cos(a),y+dr*sin(a),r*.38+peak*max(0,4*t*(1-t)))
            w=r*clamp(.024+5*t)*(1+.63*clamp((t-1)*1.82))
            b.lump(water,c,(w,w,r*(1.36-.71*clamp((t-1)*2))*clamp(.021+6*t)),a,.053,10,7)
            poses.append((hit+.21+t*t_air,b.v))
        ob=mesh('splash '+str(i),poses[0][1],b.f,water)
        key_shapes(ob,poses)

def flat_water(water):
    """Much shallower than the beads. Allow reflected grain and wood colour
    to read through the skim at this angle, even on the shadowed plank."""
    m=water.copy()
    m.name=P+'flat water'
    nt=m.node_tree
    b=craft.principled(m)
    inp=b.inputs['Base Color']
    nt.links.remove(inp.links[0])
    inp.default_value=(.997,.998,1,1)
    b.inputs['Specular IOR Level'].default_value=.51
    b.inputs['Coat Weight'].default_value=.09
    nt.nodes[P+'soft reflection'].inputs['Color'].default_value=(.045,.049,.054,1)
    out=nt.nodes.get('Material Output')
    trans=nt.nodes.new('ShaderNodeBsdfTransparent')
    trans.location=(330,10)
    trans.inputs[0].default_value=(.98,.98,.98,1)
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.location=(544,247)
    mix.inputs[0].default_value=.352
    nt.links.new(out.inputs[0].links[0].from_socket,mix.inputs[1])
    nt.links.new(trans.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs[0])
    out.location=(794,252)
    return m

def seepage(wet,chalk,wetcrumb,water):
    """Thin rakes of wet grain run parallel to the timber. Flour softens
    where the stain reaches it. Do not cover the board edge or plank joint."""
    rng=random.Random(8986)
    U=rng.uniform
    shade=wet.copy()
    shade.name=P+'wet end grain'
    nt=shade.node_tree
    bs=craft.principled(shade)
    bs.inputs['Roughness'].default_value=.36
    bs.inputs['Coat Weight'].default_value=.17
    for node in nt.nodes:
        if node.type=='BSDF_TRANSPARENT':node.inputs[0].default_value=(.856,.80,.73,1)
        if node.type=='MIX_SHADER':node.inputs[0].default_value=.966
    v=[];f=[]
    for x,y,w,l,phase in [(14.7,84.7,6.1,9.4,4.6),(22.8,90.3,4.9,5.73,1.2),
            (-6.71,71.63,4.16,5.48,3.56),(57,96.3,2.87,4.78,1.72)]:
        start=len(v)
        for i in range(67):
            u=i/33-1
            shift=w*u
            g=1+.16*sin(4*u+phase)+.13*sin(9*u-phase)
            b=l*sqrt(max(.001,1-u*u))*g
            mid=y+2.73*u-.89*sin(u*7+phase)
            v.extend([(x+shift,mid-b*U(.81,1.29),.011),
                      (x+shift,mid+b*U(.78,1.29),.011)])
        grid(f,start,67,2,True)
    mesh('climbing stain',v,f,shade)
    # Mineral residue, compressed flour and a dough flake on the lip of the stain.
    b=Batch()
    for x,y in [(9.2,91.2),(22.9,95.87),(31.,96.),(-9,80.24),(44,105.9)]:
        for j in range(14):
            X=x+rng.gauss(0,1.56)
            Y=y+rng.gauss(0,1.27)
            r=U(.07,.31) if j else U(.31,.81)
            b.lump(rng.choice([chalk,wetcrumb,wetcrumb]),(X,Y,r*.23),
                   (r*U(.64,1.41),r*U(.88,1.57),r*U(.43,.86)),U(0,pi),.28,6,4)
    b.cord(chalk,[(34.83+.34*i,105+sin(.45*i)*1.38,.17+.13*sin(.53*i))
              for i in range(13)],[.02,.24,.29,.5,.44,.47,.57,.68,.47,.32,.31,.29,.05],6,.55)
    b.make('damp crumbs',BOWL)
    b=Batch()
    for x,y in [(12.4,92.6),(21.1,82.2),(-4.75,75.32)]:
        for j in range(6):
            X=x+rng.gauss(0,1.86)
            Y=y+rng.gauss(0,1.42)
            r=.15+.61*U(0,1)**2
            b.lump(water,(X,Y,-.03),(r,r*U(.74,1.53),r*U(.55,.82)),U(0,pi),.089,9,5)
    b.make('rim of splash',BOWL)


def splash_skirt(water,ingredients,chalk,wetcrumb):
    """The strip between the wet bowl and the board. Darken the actual elm
    through a translucent damp fringe, without supplying any timber here."""
    rng=random.Random(WATER_SEED+149)
    U=rng.uniform
    # Shallow penetrating stain, preserves underlying elm pattern.
    wet=mat('absorbed rinse','#D8BC92',.228)
    nt=wet.node_tree
    b=craft.principled(wet)
    b.inputs['Base Color'].default_value=(.074,.033,.012,1)
    b.inputs['Coat Weight'].default_value=.4
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.location=(-110,416)
    clear.inputs[0].default_value=(.915,.892,.845,1)
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.location=(306,333)
    mix.inputs[0].default_value=.93
    nt.links.new(b.outputs[0],mix.inputs[1])
    nt.links.new(clear.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    nt.nodes.get('Material Output').location=(553,230)
    stains,drops=Batch(),Batch()
    def spread(x,y,w,l,d,a):
        # Lobed outline and bright contact line where liquid is still standing.
        n=43 if w>3 else 21
        phase=U(.1,5)
        for b,m in ((stains,wet),(drops,water)):
            stain=b==stains
            start=len(b.v)
            rings=[(.003,.025),(.67,.036),(.98,.026),(1,-.04)] if stain else [
                    (.001,.92),(.35,.908),(.68,.83),(.83,.72),(.95,.38),(1,-.14)]
            for rad,height in rings:
                for j in range(n):
                    t=tau*j/n
                    shape=1+rad*(.103*sin(3*t+phase)+.074*cos(5*t+phase*2)+.03*sin(8*t+phase)+.014*sin(17*t+phase))
                    if stain: shape+=.18+.079*sin(t*15)
                    X=w*rad*shape*cos(t)
                    Y=l*rad*shape*sin(t)
                    if stain: Z=height
                    else: Z=height*d+.053+rad*.029*sin(6*t)
                    b.v.append((x+X*cos(a)-Y*sin(a),y+X*sin(a)+Y*cos(a),Z))
            grid(b.f,start,len(rings),n,True,True)
            b.commit(m)
    spread(15,83.1,6.85,4.07,.49,.82)
    spread(21.3,90.2,3.66,1.99,.51,.62)
    spread(27,89.3,2.01,1.52,.67,-.65)
    spread(-7,71.2,3.65,2.22,.71,.32)
    spread(57,97,2.11,3.26,.87,.22)
    spread(48,101.1,2.24,1.06,.67,2.07)
    spread(97,77,4.75,2.83,.51,-.82)
    for x,y in ((16,94),(30,92),(53,105),(-3,78)):
        for i in range(4):
            w=U(.36,1.04)
            spread(x+U(-2,2.7),y+U(-1.51,2.83),w,w*U(.65,1.35),w*U(.44,.73),U(0,tau))
    seepage(wet,chalk,wetcrumb,water)
    stains.make('water in grain',BOWL)
    drops.make('shallow films',BOWL)
    # Flour dislodged from the edge has balled up where it met water.
    b=Batch()
    for centerX,centerY,count in [(-30,112,13),(-6,106,14),(4,115,34),(42,111,37),(74,114,12),(22,94,8)]:
        for i in range(count):
            x=centerX+rng.gauss(0,4.53)
            y=min(118.32,centerY+rng.gauss(0,3.01))
            r=.092+U(0,1)**3*(.69 if count>25 else .36)
            b.lump(chalk if y>98 else wetcrumb,(x,y,r*.36),(r,r*U(.89,1.31),r*U(.58,1.12)),U(0,tau),.32,8,5,power=.79)
    for x,y,a in [(41,114,-.43),(-18,108,.71),(-1,106,-1.31),(69,107,.19)]:
        b.cord(chalk,[(x+j*.45*cos(a),y+j*.45*sin(a)+.16*cos(j),.12+.24*sin(j*.57)) for j in range(7)],
               [.12,.2,.27,.36,.33,.17,.06],5)
    b.make('fallen flour',BOWL)
    dust_settled(chalk)
    b=Batch()
    # The outside sliver of a single hollow onion slice, translucent at the cut.
    pts=[(94.5+4.2*cos(.26*j),101.6+2.14*sin(.26*j),.73+.39*sin(.47*j)) for j in range(19)]
    b.cord(ingredients[3],pts,[.71+.17*sin(j*1.83) for j in range(19)],9)
    b.make('sliver of green',BOWL)

def dust_settled(chalk):
    """Powder caught in the wood along the foot of the chopping board."""
    rng=random.Random(DOUGH_SEED+38)
    U=rng.uniform
    b=Batch()
    for x,y,count,sx,sy in DUST:
        for i in range(count):
            px=x+rng.gauss(0,sx)
            py=min(119.24,y+rng.gauss(0,sy))
            w=.037+(.11 if i%7 else .213)*U(0,1)**2
            # low uneven grains with a flattened footprint, half buried
            j=len(b.v)
            for k in range(5):
                a=tau*k/5
                b.v.append((px+w*cos(a)*U(.76,1.35),py+w*sin(a)*U(.78,1.11),U(-.038,.014)))
            b.v.append((px+w*.16,py-w*.11,w*U(.41,1.21)))
            b.f.extend((j+k,j+(k+1)%5,j+5) for k in range(5))
    b.commit(chalk)
    b.make('settled powder',BOWL)


# Assembly


def build():
    global COL
    COL=bpy.data.collections.new('RINSE')
    bpy.context.scene.collection.children.link(COL)
    ob=shared.bowl(BOWL,prefix=P,collection=COL)
    handfinish(ob)
    surface=glaze_map(ob)
    traces_of_use(surface)
    water=water_material()
    running_drop(surface,water)
    rinse_traces(surface,water)
    inside_lip(surface,water)
    draining_wall(surface,water)
    last_sheets(surface,water)
    reverse_rinse(surface,water)
    dish()
    ageing_dish()
    ingredients=filling(water)
    paddle(ingredients)
    raw=wrapper_stack()
    cutoffs(raw)
    scallions(ingredients)
    damp_cloth()
    last_drip(surface,water)
    water=flat_water(water)
    flour,clump=bench_traces(water)
    splash_skirt(water,ingredients,flour,clump)
