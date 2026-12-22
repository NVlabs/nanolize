"""Pressurised remote watch and debris shutters for the GEO station.

Root Z follows CUP_AXIS. The rear land is OFFSET metres up the tilted
axis from CUP_BASE. At each side window local X runs along the hinge,
Y along the pane towards the end port, Z out of the glass.

Bays 0, 1, 2 are the S1 window, moving shutter and S2 window respectively.
Bays 3-5 and the end port are latched. OPEN contains the initial angles
in degrees, positive outwards. The action lives on WATCH_Closing shutter
and uses global frames. The falling light is physical occlusion.

For lighting changes, PANE_POWER adjusts the warm lining behind the real
laminated glass. Preserve at least eight transparent bounces in Cycles.
The short work strip is the only powered lamp in the package.
"""
from math import cos, sin, radians, pi, tau, sqrt, atan2, exp
from random import Random
import bpy
from mathutils import Vector as V, Matrix
import shared
import base
import craft

PIVOT_Y = .067
PIVOT_Z = .103
SEED = 200390
FACETS = 6
HANDRAILS = (0, 2, 1, 5)
N_PORTS = 3
GORE_ANGLES = (-10,18,39,62,78,111,137,158,190,237,292,326,350)
GATHERS = ((0,2),(1,3),(2,1))
N_RADIAL_STUDS = 48
N_CROSS_STUDS = 5   # per leg, one shared centre
PANE_POWER = dict(Amber=1.97, Bridge=1.96, Upper=1.54)
CLOCKING = -24
OPEN = (97, 140, 132, 0, 0, 0)
MOVING = 1
START_G, FINISH_G = 24, 173
ACCEL, BRAKE = 22, 36
PREFIX = 'WATCH_'
WARM = (1., .401, .113, 1.)
LIGHT_W = 18.
# 1.50 m from rear land of angled neck to cap. 2.95 m closed envelope.
OFFSET = .49
FRONT = base.CUP_H
RAD = base.CUP_D * .5
AFT, FORE = .390, FRONT-.2
R0, R1 = 1.08, .553
SLOPE = atan2(R0-R1, FORE-AFT)
L = ((R0-R1)**2+(FORE-AFT)**2)**.5
H = 1/sqrt(3)
AXIS = V(base.CUP_AXIS)
WEST = V((-AXIS.y,AXIS.x,0)).normalized()
UP = AXIS.cross(WEST)
ORIGIN = V(base.CUP_BASE) + AXIS*OFFSET
BASIS = Matrix((WEST, UP, AXIS)).transposed()

def radial(i):
    phi = radians(CLOCKING)+tau*i/FACETS
    return V((cos(phi),sin(phi),0)), V((-sin(phi),cos(phi),0))

class Watch(shared._Build):
    def __init__(self):
        self.p, self.root, self.m = PREFIX, None, {}
        self.collection = bpy.data.collections.new('WATCH')
        bpy.context.scene.collection.children.link(self.collection)
        self.root = self.empty('Angled port',ORIGIN)
        self.root.rotation_euler = BASIS.to_euler()
        self.rng = Random(SEED)
        finishes(self)

    def plane(self, name, origin, x, y, z, ref=None):
        p = self.empty(name,origin,parent=ref)
        p.rotation_euler = Matrix((x,y,z)).transposed().to_euler()
        return p

    def slab(self, name, p, loop, a, b, key, bev=0.):
        n = len(loop)
        v = [(x,y,z) for z in (a,b) for x,y in loop]
        f = [tuple(reversed(range(n))),tuple(range(n,n*2))]
        f.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        return self.mesh(name,v,f,self.m[key],bev,p)

    def band(self,name,p,outer,inner,a,b,key,bev=0.):
        """Extruded annulus, with matching profiles in the same winding."""
        n = len(outer)
        assert n==len(inner)
        v = [(x,y,z) for path,z in [(outer,a),(outer,b),(inner,b),(inner,a)] for x,y in path]
        f = []
        for i in range(4):
            u,w=i*n,((i+1)%4)*n
            f.extend((u+j,u+(j+1)%n,w+(j+1)%n,w+j) for j in range(n))
        return self.mesh(name,v,f,self.m[key],bev,p)

class Bits(shared._Fittings):
    """One mesh per related group per joint, with named material slots."""
    def done_at(self,p,tag):
        v,f,s,ids=[],[],[],[]
        materials=list(self.groups)
        if not materials:
            return
        for index,(vs,fs,smooth) in enumerate(self.groups.values()):
            offset=len(v)
            v.extend(vs)
            f.extend(tuple(k+offset for k in poly) for poly in fs)
            s.extend(smooth)
            ids.extend([index]*len(fs))
        o=self.b.mesh(tag,v,f,materials[0],parent=p)
        for mat in materials[1:]:
            o.data.materials.append(mat)
        o.data.polygons.foreach_set('material_index',ids)
        o.data.polygons.foreach_set('use_smooth',s)
        self.groups.clear()
        return o

def rounded(points, radius, steps=5):
    out = []
    for i,c in enumerate(points):
        c=V(c)
        a = c + (V(points[i-1])-c).normalized()*radius
        b = c + (V(points[(i+1)%len(points)])-c).normalized()*radius
        for j in range(steps+1):
            t=j/steps
            out.append(tuple(a*(1-t)**2+c*(2*t*(1-t))+b*t*t))
    return out

def trap(bottom,top,y0,y1,r=.065):
    return rounded([(-bottom,y0),(bottom,y0),(top,y1),(-top,y1)],r)

def arc(r,n=72,start=0.):
    return [(r*cos(start+tau*k/n),r*sin(start+tau*k/n)) for k in range(n)]

def glow(b, key, power, colour=WARM):
    m=b.mat('EMIT_'+key,'#281c14',.03,.48)
    p=craft.principled(m)
    p.inputs['Emission Color'].default_value=colour
    p.inputs['Emission Strength'].default_value=power
    m.cycles.emission_sampling='NONE'
    b.m[key]=m
    return m

def window_light(b,key,focus,extent):
    """Work light reflected off the padded lining, fading at the edges."""
    m=glow(b,key,PANE_POWER[key])
    p=craft.principled(m)
    n=m.node_tree.nodes.new
    link=m.node_tree.links.new
    uv=n('ShaderNodeTexCoord').outputs['Generated']
    sub=n('ShaderNodeVectorMath')
    sub.operation='SUBTRACT'
    sub.inputs[1].default_value=(*focus,0)
    link(uv,sub.inputs[0])
    sq=n('ShaderNodeVectorMath')
    sq.operation='MULTIPLY'
    sq.inputs[1].default_value=(*extent,0)
    link(sub.outputs[0],sq.inputs[0])
    d=n('ShaderNodeVectorMath')
    d.operation='LENGTH'
    link(sq.outputs[0],d.inputs[0])
    ramp=n('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation='B_SPLINE'
    cr=ramp.color_ramp.elements
    cr[0].color=(1.12,.527,.174,1.)
    cr[1].color=(.014,.004,.003,1.)
    cr.new(.31).color=(.86,.333,.076,1.)
    cr.new(.63).color=(.24,.071,.018,1.)
    link(d.outputs['Value'],ramp.inputs[0])
    # Low relief in the cloth lining, softened by four layers of glazing.
    noise=craft._noise(m.node_tree,5.4,3.8,seed=1.91)
    c=noise.outputs['Fac']
    var=craft._math(m.node_tree,'ADD',.565,craft._math(m.node_tree,'MULTIPLY',c,.83))
    sc=n('ShaderNodeVectorMath')
    sc.operation='SCALE'
    link(ramp.outputs[0],sc.inputs[0])
    link(var,sc.inputs['Scale'])
    link(sc.outputs[0],p.inputs['Emission Color'])
    return m

def glazing(b):
    # Parallel plates. The clear areas pass light straight through, only
    # the coated faces contribute a second, faintly blue reflection.
    for key,colour,rough,amount,tint in [
            ('Outer glass','#97BCDF',.077,.125,(1,1,1,1)),
            ('Pressure pane','#8FADBD',.115,.018,(.996,.998,1,1)),
            ('Old scratch pane','#C0AC8B',.155,.02,(1,.942,.79,1))]:
        m=b.mat(key,colour,.94,rough)
        nt=m.node_tree
        p=craft.principled(m)
        trans=nt.nodes.new('ShaderNodeBsdfTransparent')
        trans.inputs[0].default_value=tint
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=amount
        if key=='Outer glass':
            fr=nt.nodes.new('ShaderNodeFresnel')
            fr.inputs['IOR'].default_value=1.46
            front=craft._math(nt,'SUBTRACT',1,nt.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing'])
            reflect=craft._math(nt,'MULTIPLY',front,fr.outputs[0])
            nt.links.new(craft._math(nt,'ADD',reflect,.069,clamp=True),mix.inputs[0])
            # A small change in polish around the spring clips
            polish=craft._noise(nt,15,2)
            nt.links.new(craft._math(nt,'MULTIPLY',polish.outputs[0],.136),p.inputs['Roughness'])
        nt.links.new(trans.outputs[0],mix.inputs[1])
        nt.links.new(p.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
        b.m[key]=m
    window_light(b,'Amber',(.62,.765),(1.19,1.04))
    window_light(b,'Upper',(.69,.43),(1.34,1.12))
    window_light(b,'Bridge',(.36,.43),(.91,1.55))
    glow(b,'Remote',.077)
    glow(b,'Strip',2.45,(1,.501,.157,1))
    glow(b,'Backlight',.58,(1,.312,.07,1.))

def microtexture(mat,stretch,scale,amount,depth):
    """Use metres at object scale. Broad rolled striations catch the
    grazing key while the diffuse cover remains quiet."""
    p=craft.principled(mat)
    nt=mat.node_tree
    n=nt.nodes.new('ShaderNodeVectorMath')
    n.operation='MULTIPLY'
    n.inputs[1].default_value=stretch
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],n.inputs[0])
    swell=craft._noise(nt,scale,2.6,coords=n.outputs[0])
    normal=nt.nodes.new('ShaderNodeBump')
    normal.inputs['Strength'].default_value=amount
    normal.inputs['Distance'].default_value=depth
    nt.links.new(swell.outputs['Fac'],normal.inputs['Height'])
    nt.links.new(normal.outputs['Normal'],p.inputs['Normal'])

def finishes(b):
    m=b.m
    for key in ('graphite','ink','rubber','alloy','ivory','yellow','copper'):
        m[key]=shared.material(key,PREFIX)
    for key,c,met,r in [
            ('Foil','#ADA79B',.89,.29),('Carbon','#171F2A',.26,.44),
            ('Blanket','#DAD4C7',.03,.75),('Web','#B8AF99',.04,.63),
            ('Ti','#76726C',.69,.36), ('New','#F0EFE7',.064,.32),
            ('Handle','#C69346',.53,.38),('Polish','#DDC99F',.85,.19),
            ('Rim','#8D7F70',.63,.39),('Casting','#8A959A',.6,.46),
            ('Dark','#353139',.14,.37),('Label','#D2C6A8',.09,.59),
            ('Case','#C49C74',.02,.59),('Shadow','#B7B0A3',.14,.45)]:
        m[key]=b.mat(key,c,met,r)
    for j,key in enumerate(('Blanket','ivory','Case','alloy','Casting','Foil','Rim','Handle','Ti')):
        craft.vary(m[key],.009,.135,.16,4.4,seed=j+.53)
    # Roll direction on the pale replacement shows mainly in reflection.
    shared._finish(m['New'],(.95,2.6,1.),.36,'#B6AA94',.692)
    for key,axes,scale,amount,depth in [
        ('alloy',(1,1,4),18,.25,.0012),('Foil',(3,1,2),8,.38,.008),
        ('Blanket',(1.65,1.,1.),13,.27,.006),('Web',(1,2,1),15,.21,.005),
        ('New',(.79,2.4,.5),6.5,.29,.0031),('ivory',(1,1,1),9,.24,.0024)]:
        microtexture(m[key],axes,scale,amount,depth)
    shared._finish(m['Carbon'],(1.1,1.,.5),.3,'#4A4C51',.71)
    glazing(b)

def transition(b):
    """The flat 2.6 m port is at CUP_BASE. Join it to a tilted land."""
    m=b.m
    def floor(x,y,z):
        return BASIS.transposed() @ (V(base.CUP_BASE)-ORIGIN+V((x,y,z)))
    p=b.plane('Barrel flange',floor(0,0,0),*(BASIS.transposed() @ V(v)
              for v in [(-1,0,0),(0,0,1),(0,1,0)]))
    b.cyl('Landing', (0,0,.016),1.295,.032,m['graphite'],bevel=.005,n=96,parent=p)
    b.cyl('Pressure seal',(0,0,.046),1.203,.036,m['Ti'],bevel=.007,n=96,parent=p)
    b.band('Lock plate',p,arc(1.279,96),arc(1.144,96),.03,.071,'alloy',.005)
    n=96
    v=[floor(-x,.056,z) for x,z in arc(.845,n)]
    v.extend((x,y,.037) for x,y in arc(.874,n))
    f=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    b.mesh('Eccentric transition',v,f,m['Casting'],parent=b.root)
    # Rolled base, bleed groove, skirt support and compression band
    for key,r,a,d in [('Casting',.888,0,.13),('alloy',1.005,.073,.125),
                      ('ink',1.104,.121,.169),('Blanket',1.17,.16,.243),
                      ('Casting',1.232,.212,.374),('Ti',1.211,.35,AFT)]:
        b.cyl('Rear collar',(0,0,(a+d)/2),r,d-a,m[key],bevel=.006,n=72)
    f=Bits(b)
    for x,y in arc(1.232,N_RADIAL_STUDS):
        f.rod(m['graphite'],(x,y,.065),(x,y,.074),.022,10)
        f.rod(m['Ti'],(x,y,.072),(x,y,.085),.016,6)
    f.done_at(p,'Port fasteners')
    neck_wear(b,floor)

# Tracing angles clockwise around the pressure adapter from local west.
# Narrow blanket sectors flank the bypass in the visible upper quadrant.

def neck_wear(b,from_plane):
    """The tilt adapter is exposed for most of a metre on its upper side.
    A visible run of service wraps leaves the opposite side quite bare."""
    m=b.m
    f=Bits(b)
    def along(phi,t,h=0.):
        a=radians(phi)
        r0=.845+h
        r1=.874+h
        start=from_plane(-r0*cos(a),.056,r0*sin(a))
        stop=V((r1*cos(a),r1*sin(a),.037))
        return start.lerp(stop,t)
    for j,(start,stop) in enumerate(zip(GORE_ANGLES,GORE_ANGLES[1:])):
        if start>190 and stop<350: continue
        rows=(.01,.023,.067,.087,.127,.198,.27,.36,.52,.62,.735,.792,.847,.884,.918,.955,.976)
        cols=(.004,.018,.039,.073,.15,.24,.32,.406,.534,.625,.722,.82,.89,.938,.983,.994)
        v=[]
        faces=[]
        mats=[]
        for k,t in enumerate(rows):
            for l,u in enumerate(cols):
                a=start+(stop-start)*u+.41*sin(t*9+j*.7)*sin(pi*t)
                plait=.013*sin(t*22-u*6+j)+.008*sin(u*25+t*19-j)
                # Radial creases pulled into each corner by the binding.
                plait+=.013*cos(40*u+16*t+j)*exp(-16*(t-.24)**2)
                sleeve=.022*sin(t*pi)+.024
                if l in (1,len(cols)-2): sleeve+=.0095
                if k in (2,13): sleeve-=.013
                if k in (0,len(rows)-1) or l in (0,len(cols)-1): sleeve=-.003
                v.append(along(a,t,sleeve+plait*max(0.,sin(t*pi))))
                if k*l:
                    n=len(cols)
                    idx=len(v)-1
                    faces.append((idx-n-1,idx-n,idx,idx-1))
                    mats.append(2 if k in (2,14) else 1 if l in (2,n-2) else 0)
        key='Blanket' if j in (0,3,4,7) else 'Web' if j in (1,5,6) else 'Casting'
        o=b.mesh('Neck thermal cover',v,faces,m[key])
        o.data.materials.append(m['Foil'])
        o.data.materials.append(m['Ti'])
        o.data.polygons.foreach_set('material_index',mats)
        o.data.polygons.foreach_set('use_smooth',[True]*len(faces))
        if j in (2,4,5,7):
            # Folded binding, laid on top of the return at the collar.
            a=start+(stop-start)*(.69 if j%2 else .23)
            for k in (-1,1):
                ang=a+k*1.4
                v=[along(ang+side,t,h) for t,h in ((.654,.023),(.684,.056),
                    (.758,.063),(.822,.051),(.875,.023)) for side in (-1.42,1.42)]
                f.add(m['New' if j==4 else 'Web'],v,[(l,l+1,l+3,l+2) for l in range(0,8,2)])
        if j in (3,4,5,6):
            # Short retaining tabs along the exposed edge
            for u in (.14,.67):
                a=start+(stop-start)*u
                f.rod(m['Ti'],along(a,.186,.026),along(a,.186,.063),.022,12)
                f.rod(m['Foil'],along(a,.186,.057),along(a,.186,.072),.014,6)
    f.done_at(b.root,'Blanket snaps')
    # Crimped shielded leads. Their bent paths do not imply a down direction.
    for j in range(3):
        def route(t,lift=0.):
            phi=67+3.8*j+13.5*(t*t*(3-2*t)) + 1.8*sin(t*pi*2)
            return along(phi,t,.119+.03*sin(t*pi*2+j*.62)+lift)
        path=[route(0,.035)]
        path.extend(route(k/20) for k in range(1,20))
        path.append(route(1,.02))
        f.tube(m[('Foil','Carbon','Blanket')[j]],path,(.024,.021,.017)[j],10)
        for t in (0,1):
            d=1 if t==0 else -1
            f.rod(m['Casting'],route(t,.034),route(t+.091*d),.038,10)
            f.rod(m['ink'],route(t+.062*d),route(t+.085*d),.039,10)
            f.rod(m['Foil'],route(t+.004*d,.033),route(t+.028*d,.024),.041,6)
            # Seats buried in the port ring and in the forward lip.
            f.rod(m['Ti'],route(t,.034),route(t,-.113),.037,8)
        for t in (.274,.776):
            f.rod(m['Web'],route(t-.021),route(t+.021),.029,10)
            f.rod(m['Ti'],route(t),route(t,-.102),.015,8)
    f.done_at(b.root,'Adapter bypass')

def skirt(b,i):
    """Overlapping shield sectors on the shoulder."""
    t=radians(CLOCKING+60*i-30.75)
    n=20
    v=[]
    for z,r in ((.21,1.195),(.255,1.296),(.329,1.295),(.388,1.210)):
        for k in range(n+1):
            phi=t+radians(61.)*k/n
            r0=r+(i%2)*.012
            v.append((r0*cos(phi),r0*sin(phi),z))
    f=[]
    for j in range(3):
        for k in range(n):
            a=j*(n+1)+k
            f.append((a,a+1,a+n+2,a+n+1))
    b.mesh('Shoulder shield %d'%i,v,f,b.m['alloy'])
    p=face_plane(b,i,'Pressure bay %d'%i)
    b.band('Insulation skirt',p,trap(R0*H+.005,R1*H+.005,-.004,L,.022),
           pane(.055),-.094,.0,'Blanket',.006)
    return p

def sample_seam(loop, count):
    """A round corner, followed by equally spaced points on a straight."""
    out=[]
    for j in range(4):
        out.extend(loop[j*6:j*6+6])
        a=V(out[-1])
        c=V(loop[((j+1)%4)*6])
        out.extend(tuple(a.lerp(c,k/count)) for k in range(1,count))
    return out

def blanket(b,p,i):
    """Stitched gores. Held flat at the seal, crowned between the seams,
    with a few places where the material was drawn tight under a tab."""
    m=b.m
    f=Bits(b)
    # The warp between the two seams is kept local. Corner gathers have
    # different phases, and only three corners pull into deep pleats.
    segments=19
    inside=sample_seam(pane(.047),segments)
    outside=sample_seam(trap(R0*H+.004,R1*H+.004,-.002,L,.033),segments)
    count=len(inside)
    across=(0,.05,.115,.15,.225,.32,.46,.59,.71,.82,.875,.925,.967,1)
    phases=[b.rng.uniform(0,pi*2) for _ in range(4)]
    v=[]
    fs=[]
    mats=[]
    for row,t in enumerate(across):
        for index,(a,c) in enumerate(zip(inside,outside)):
            x,y=V(a).lerp(V(c),t)
            corner=((index+9)//(segments+5))%4
            phase=phases[corner]
            f0=(index-2.5+12)%(segments+5)-12
            d=sin(t*pi)
            pleat=.012 if (i,corner) in GATHERS else .004
            bulge=d*(.015+pleat*sin(f0*1.53+phase+1.64*t)*exp(-f0*f0*.026))
            bulge+=d*(.0031*sin(47*x+15*y+phase)+.003*sin(58*y-11*x+.8*i))
            strain=exp(-abs(f0)*.33)
            crown=.007+bulge+.006*exp(-((t-.101)/.048)**2)
            crown+=.005*exp(-((t-.918)/.043)**2)
            crown+=d*.003*strain*cos(120*x-40*y+phase)
            if row==0 or row==len(across)-1: crown=-.002
            v.append((x,y,crown))
            if row:
                c=row*count+index
                e=row*count+(index+1)%count
                fs.append((c-count,c,e,e-count))
                mats.append(1 if row in (3,12) else 0)
    ob=b.mesh('Fitted thermal blanket %d'%i,v,fs,m['Blanket'],parent=p)
    ob.data.materials.append(m['Web'])
    ob.data.polygons.foreach_set('material_index',mats)
    ob.data.polygons.foreach_set('use_smooth',[True]*len(fs))
    for side in (-1,1):
        for j in range(3):
            y=.236+j*.265+b.rng.uniform(-.023,.023)
            x=side*(R0*H-y*sin(SLOPE)*H-.048)
            z=.018+b.rng.uniform(-.002,.003)
            angle=side*.283+b.rng.uniform(-.04,.04)
            f.block(m['Web'],(x,y,z),(.082,.059,.011),(0,.086*side,angle))
            f.block(m['Blanket'],(x,y,z+.006),(.074,.045,.01),(0,.086*side,angle))
        # Press-stud and latch receiver by the forward corners
        f.rod(m['Ti'],(.197*side,.956,.004),(.197*side,.956,.028),.024,12)
        f.rod(m['graphite'],(.197*side,.956,.027),(.197*side,.956,.032),.013,8)
        # The broken silk edge exposes foil at the forward seam.
        if i==2 and side<0:
            f.tube(m['Foil'],[(-.56,.219,.009),(-.534,.305,.018),
                     (-.492,.409,.011),(-.488,.448,.017),(-.465,.509,.009)],.014,7)
    if i in (0,2):
        side=1 if i==2 else -1
        x=side*(.416-(.51-.177)*.228+.035)
        f.block(m['New'],(x,.51,.013),(.022,.224,.012),(0,0,side*.225))
    if i<3:
        data_plate(b,p,'W  ·  %02d'%(i+1),.02,.985,.028,.14,.041,angle=.012*i)
    f.done_at(p,'Blanket closures')

def face_plane(b,i,name):
    r,t=radial(i)
    n=V((0,0,1))
    return b.plane(name,r*R0+n*AFT,t,n*cos(SLOPE)-r*sin(SLOPE),
                   n*sin(SLOPE)+r*cos(SLOPE))

def pane(delta=0.):
    return trap(.418+delta,.259+delta,.177-delta,.873+delta,.066+delta*.55)

def portlight(b,p,i):
    circular=i==FACETS
    shape=(lambda d:arc(.40+d)) if circular else pane
    # Dark nested reveals, the second seal stepped inside the first.
    for j,(a,d,lo,hi,key) in enumerate([
            (.064,.030,-.14,.006,'Casting'),(.049,.02,-.093,.013,'rubber'),
            (.024,.008,-.102,-.004,'Ti'),(.011,.0,-.104,-.012,'ink')]):
        b.band('Seal %d.%d'%(i,j),p,shape(a),shape(d),lo,hi,key,.0025)
    if not circular:
        # Labyrinth baffle. The last six millimetres of standoff are
        # behind the shield, without the liner touching the glass.
        b.band('Light trap',p,pane(.042),pane(.025),.004,.042,'rubber',.003)
        b.band('Clip band',p,pane(.046),pane(.04),.011,.024,'Rim',.002)
    b.slab('Debris glass %d'%i,p,shape(.001),-.036,-.024,'Outer glass')
    for z in (-.07,-.101):
        b.slab('Pressure glass %d'%i,p,shape(.002),z,z+.025,'Pressure pane')
    b.slab('Scratch pane %d'%i,p,shape(.003),-.109,-.104,'Old scratch pane' if i==0 else 'Pressure pane')
    key={0:'Amber',1:'Bridge',2:'Upper'}.get(i,'Remote')
    b.slab('Inner light %d'%i,p,shape(.001),-.215,-.211,key)
    b.band('Inner lining %d'%i,p,shape(.002),shape(-.006),-.216,-.095,'Dark')

def cross_fasteners(b,p,round_lid=False):
    f=Bits(b)
    m=b.m
    cy=0 if round_lid else .532
    pts=[]
    for j in range(-N_CROSS_STUDS,N_CROSS_STUDS+1):
        pts.append((0,cy+j*.064))
        if j: pts.append((j*.065,cy))
    if round_lid:
        pts+=arc(.422,40)
    else:
        for k in range(10):
            t=k/9
            pts.extend([(s*(.44-t*.14),.239+t*.62) for s in (-1,1)])
        for k in range(9):
            pts.extend([((k-4)*.09,.201),((k-4)*.066,.889)])
    for idx,(x,y) in enumerate(pts):
        key='New' if idx<=4*N_CROSS_STUDS else 'alloy'
        # Flush bright centres and a raised alloy washer around the cross.
        if idx<=4*N_CROSS_STUDS:
            f.rod(m['alloy'],(x,y,-.044),(x,y,-.048),.016,10)
        f.rod(m[key],(x,y,-.044),(x,y,-.051),.011,9)
    f.done_at(p,'Cross fasteners')

def reducer(b,p,i):
    """A small coaxial drive behind the cheek. The long side retains the
    cable gland. The other side is the pin-access end."""
    m=b.m
    f=Bits(b)
    u=PIVOT_Y
    v=PIVOT_Z
    for x1,x2,r,key,n in [
        (-.268,-.196,.053,'Ti',12),(-.376,-.252,.047,'Casting',20),
        (-.277,-.259,.052,'Rim',16),(-.365,-.351,.049,'graphite',16),
        (-.395,-.373,.041,'Web',8),(-.418,-.39,.03,'Ti',8)]:
        f.rod(m[key],(x1,u,v),(x2,u,v),r,n)
    # The index on the pin end and the clocked retaining clip.
    for k in range(5):
        x=-.286-k*.014
        f.rod(m['alloy'],(x,u,v),(x-.006,u,v),.049,14)
    f.rod(m['graphite'],(-.365,u,.025),(-.365,u,.087),.044,8)
    f.rod(m['alloy'],(-.365,u,.003),(-.365,u,.032),.054,8)
    f.rod(m['Ti'],(.202,u,v),(.208,u,v),.028,16)
    f.rod(m['ink'],(.212,u,v),(.214,u,v),.01,6)
    f.block(m['Handle'],(.174,u,v+.041),(.052,.012,.005))
    if i in (0,1,2):
        # Thick power jacket, gently splayed at the two ends.
        run=[(-.413,u,v),(-.437,u,v),(-.466,.054,.103),
             (-.487,.029,.09),(-.496,.009,.074),(-.5,-.002,.046),
             (-.498,-.012,.019),(-.491,-.012,-.015),(-.478,-.001,-.056)]
        f.tube(m['ink'],run,.016,9)
        f.rod(m['Foil'],run[0],run[1],.021)
        f.rod(m['Casting'],run[-3],run[-1],.03,8)
        f.rod(m['Web'],run[3],run[4],.018,9)
    f.done_at(p,'Shutter reducer')

def clevis_marks(b,p):
    """The indicator is part of the rotating sleeve, not the fixed pin."""
    f=Bits(b)
    m=b.m
    for x in (-.064,.064):
        b.band('Circlip',p,arc(.053,16),arc(.048,16),x-.006,x+.006,'Ti').rotation_euler.y=pi/2
    f.block(m['yellow'],(0,0,.051),(.024,.018,.003))
    f.block(m['ink'],(.026,0,.051),(.013,.026,.003))
    f.done_at(p,'Rotation witness')

def angle_at(g):
    """Integral of a smooth velocity ramp with a longer braking ramp.
    Full speed is 28 degrees per second. No kick at the stops."""
    duration=FINISH_G-START_G
    span=duration-.5*(ACCEL+BRAKE)
    t=min(duration,max(0,g-START_G))
    def ramp(x):
        return x*x*x*(1-.5*x)
    if t<ACCEL:
        distance=ACCEL*ramp(t/ACCEL)
    elif t<=duration-BRAKE:
        distance=t-.5*ACCEL
    else:
        distance=span-BRAKE*ramp((duration-t)/BRAKE)
    return radians(OPEN[MOVING])*(1-distance/span)

def hinge(b,p,i):
    m=b.m
    f=Bits(b)
    for s in (-1,1):
        x=.122*s
        b.box('Hinge foot',(x,PIVOT_Y,.045),(.071,.078,.124),m['Casting'],.011,parent=p)
        b.cyl('Hinge shaft',(s*.138,PIVOT_Y,PIVOT_Z),.041,.112,m['Ti'],'X',.004,24,p)
        f.rod(m['graphite'],(s*.193,PIVOT_Y,PIVOT_Z),(s*.204,PIVOT_Y,PIVOT_Z),.036,10)
        f.rod(m['alloy'],(s*.176,PIVOT_Y,PIVOT_Z),(s*.181,PIVOT_Y,PIVOT_Z),.042,16)
    f.done_at(p,'Retaining collars')
    b.cyl('New pin' if i==MOVING else 'Pin',(0,PIVOT_Y,PIVOT_Z),.021,.425,
          m['Polish' if i==MOVING else 'graphite'],'X',.002,16,p)
    pivot=b.empty('Closing shutter' if i==MOVING else 'Parked %d'%i,(0,PIVOT_Y,PIVOT_Z),p)
    pivot.rotation_euler.x=radians(OPEN[i])
    if i==MOVING:
        with base.timeline():
            for g in range(START_G,FINISH_G+1):
                pivot.rotation_euler.x=angle_at(g)
                pivot.keyframe_insert('rotation_euler',index=0,frame=g)
        pivot.rotation_euler.x=radians(OPEN[i])
    b.band('Hinge bush',pivot,arc(.051,24),arc(.022,24),-.079,.079,'alloy',.004).rotation_euler.y=pi/2
    for x in (-.037,.037):
        b.box('Hinge arm',(x,.078,.027),(.041,.094,.043),m['alloy'],.006,parent=pivot)
    clevis_marks(b,pivot)
    return b.empty("Shield attachment",(0,-.01-PIVOT_Y,0),pivot)

def data_plate(b,p,text,x,y,z,w=.168,h=.045,angle=0.,pale=False):
    key,ink=('Label','ink') if pale else ('ink','Label')
    b.box('Stamped plate',(x,y,z),(w,h,.004),b.m[key],.001,(0,0,angle),p)
    o=shared._type(b,text,(x,y,z+.0023),(0,0,1),(-sin(angle),cos(angle),0),h*.68,b.m[ink])
    o.parent=p

def lid(d=0.):
    return trap(.518+d,.325+d,.146-d,.966+d,.104+.81*d)

def cover(b,q,i):
    """A thin formed pan over the debris absorber. The clipped seam and
    latch pads project slightly from the weathering side of the cover."""
    m=b.m
    f=Bits(b)
    finish='New' if i==MOVING else 'ivory'
    # Rolled edges, spaced-return rim and shallow raised centre of the pan.
    # Profiles run outside to inside, in increasing height.
    rings=[(.001,.034),(.002,.041),(.000,.045),(-.014,.053),(-.026,.053),
           (-.031,.048),(-.040,.048),(-.042,.054),(-.073,.054),
           (-.087,.066),(-.093,.068)]
    v=[(x,y,z) for d,z in rings for x,y in lid(d)]
    n=len(lid())
    faces=[]
    for j in range(len(rings)-1):
        k=n*j
        faces.extend((k+t,k+(t+1)%n,k+(t+1)%n+n,k+t+n) for t in range(n))
    faces.append(tuple(range(k+n,k+2*n)))
    skin=b.mesh('Pale cover %d'%i,v,faces,m[finish],parent=q)
    for mat in ['Foil','Ti','Web']:
        skin.data.materials.append(m[mat])
    skin.data.polygons.foreach_set('material_index',[ix for ix in (1,1,3,3,2,2,2,0,0,0) for t in range(n)]+[0])
    # Screws in the return flange. A couple of tabs interrupt the wrap.
    for s in (-1,1):
        for j in range(7):
            t=j/6
            y=.252+t*.61
            x=s*(.52-(y-.146)*.235-.065)
            f.rod(m['Ti'],(x,y,.053),(x,y,.057),.011,8)
            f.rod(m['Foil'],(x,y,.056),(x,y,.059),.007,6)
        for j in range(4):
            y=.208 if s<0 else .908
            x=(j-1.5)*(.200 if s<0 else .137)
            f.rod(m['Ti'],(x,y,.052),(x,y,.057),.011,8)
        for y in (.307,.751 if i!=0 else .663):
            x=s*(.518-(y-.146)*.235)
            f.block(m['Rim'],(x,y,-.017),(.016,.074,.057),(0,0,s*.231))
            f.block(m['Ti'],(x*1.009,y,-.004),(.017,.044,.061),(0,0,s*.231))
        # Pair of catches. Two nested plates and a pin on each corner.
        x=s*.197
        f.block(m['Foil'],(x,.937,.052),(.058,.058,.019))
        f.block(m['Casting'],(x,.96,.003),(.048,.026,.103))
        f.rod(m['Ti'],(x-.043,.966,-.018),(x+.043,.966,-.018),.015)
        f.rod(m['ink'],(x,.936,.06),(x,.936,.065),.009,6)
    # A short sector of repair tape. The scar from the old instruction
    # is larger than the new rating plate.
    if i==MOVING:
        f.block(m['Shadow'],(-.125,.722,.0685),(.199,.073,.0015),(0,0,.034))
        f.block(m['Web'],(-.184,.683,.069),(.068,.009,.002),(0,0,.034))
        data_plate(b,q,'S    2   B',-.105,.739,.071,.151,.044,.013)
        for k in range(5):
            f.block(m['Ti'],(.108+.023*k,.293,.069),(.009,.04,.003),(0,0,-.15))
    elif i in (0,3,5):
        data_plate(b,q,'S   %d'%(i+1),.165,.314,.07,.123,.041,.001,True)
    # A scored shoe and two recessed bolts near each torque input.
    f.block(m['Casting'],(0,.194,.056),(.157,.09,.019))
    f.block(m['Ti'],(0,.21,.063),(.143,.035,.016))
    for x in (-.053,.053):
        f.rod(m['graphite'],(x,.211,.069),(x,.211,.074),.012,6)
    f.done_at(q,'Cover hardware')

def rub_marks(b,q,i):
    """Two imperfect burnished arcs next to the locking dogs.
    Discrete chips over the swept edge instead of a global dirt shader."""
    f,m=Bits(b),b.m
    rng=Random(SEED+113*i)
    hand=-1 if i in (0,2,3) else 1
    s=.197*hand
    a0=rng.uniform(.1,.65)
    # A scuff through the lacquer near the end stop.
    for k in range(4 if i in (0,1,5) else 2):
        a=a0+.036*k
        r=.121+k*.005
        v=[]
        for j in range(8):
            t=j/7
            phi=a+.57*t
            thick=.0028*sin(pi*t)+rng.uniform(.0004,.0015)
            for w in (r-thick,r+thick):
                v.append((s-hand*w*sin(phi),.937-w*cos(phi),.0686+k*.00008))
        f.add(m['Foil' if k==2 else 'Shadow'],v,[(j,j+1,j+3,j+2) for j in range(0,14,2)])
    # One or two little radiused impacts outside the laminated seal.
    if i in (1,5):
        for x,y,r in ([(-.219,.49,.013),(-.186,.507,.007)] if i==1 else [(.141,.615,.011)]):
            v=[]
            for w,z in [(1,.0682),(.61,.071),(.38,.069)]:
                v.extend((x+dx,y+dy,z) for dx,dy in arc(w*r,12))
            f.add(m['alloy'],v,[(k+j,k+(j+1)%12,k+(j+1)%12+12,k+j+12)
                                  for k in (0,12) for j in range(12)])
            f.rod(m['Ti'],(x,y,.068),(x,y,.0693),.42*r,10)
    # Two pieces of silver return tape bridging the wound glass wrap.
    if i in (0,1,2):
        y=.408+rng.random()*.179
        x=hand*(.518-(y-.146)*.235)
        for k in (0,1):
            v=[(x+hand*.004,y,-.024),(x-hand*.016,y+.081,-.024),
               (x-hand*.019,y+.081,.044),(x+.001*hand,y,.044),
               (x-hand*.015,y,.054),(x-hand*.035,y+.081,.054)]
            f.add(m['Foil' if k==0 else 'Web'],v,[(0,1,2,3)] if k==0 else [(3,2,5,4)])
    f.done_at(q,'Edge wear')

def grip_wear(b,p,center,half,radius):
    """A gloved grasp has swept one side of the finish to the alloy."""
    m=b.m
    f=Bits(b)
    v=[]
    n=16
    for j in range(n):
        t=j/(n-1)
        a0=.84+b.rng.uniform(-.25,.24)
        sweep=.13+2.48*sin(pi*t)**.6
        for k in range(8):
            a=a0+sweep*k/7
            v.append(tuple(V(center)+V(((2*t-1)*half,radius*cos(a),radius*sin(a)))))
    f.add(m['Polish'],v,[(j*8+k,j*8+k+8,j*8+k+9,j*8+k+1) for j in range(n-1) for k in range(7)])
    f.done_at(p,'Burnished grip')

def shutter(b,p,i):
    reducer(b,p,i)
    q=hinge(b,p,i)
    b.slab('Shield core %d'%i,q,lid(),-.032,.046,'Rim',.008)
    b.band('Wrapped lip %d'%i,q,lid(.003),lid(-.024),-.055,.018,'Blanket',.004)
    b.slab('Debris liner %d'%i,q,lid(-.024),-.046,-.028,'Carbon',.003)
    if i in (0,1,2):
        b.band('Inner return',q,lid(-.008),lid(-.027),-.057,-.052,'New' if i==MOVING else 'alloy',.002)
    cover(b,q,i)
    rub_marks(b,q,i)
    cross_fasteners(b,q)

def end_window(b):
    """Round forward port. The end panel stays latched against glare."""
    m=b.m
    p=b.empty('Front cap',(0,0,FORE))
    t=radians(CLOCKING-30)
    hexagon=[]
    for j in range(FACETS):
        r,u=radial(j)
        for k in range(12):
            a=(r+u*H*(k/6-1))*R1
            hexagon.append(tuple(a[:2]))
    b.band('Hexagonal seat',p,hexagon,arc(.45,72,t),-.087,.004,'Blanket',.005)
    portlight(b,p,FACETS)
    q=b.empty('End shield',(0,0,.089),p)
    b.cyl('End shell',(0,0,.015),.49,.093,m['Rim'],bevel=.009,n=72,parent=q)
    b.band('End rim',q,arc(.49),arc(.457),-.054,.012,'Blanket',.004)
    b.cyl('End liner',(0,0,-.035),.459,.022,m['Carbon'],bevel=.004,n=72,parent=q)
    # Shallow concentric steps in the round end shutter.
    b.cyl('End cap',(0,0,.067),.474,.026,m['ivory'],bevel=.007,n=72,parent=q)
    b.band('End ferrule',q,arc(.48),arc(.452),.059,.082,'alloy',.003)
    b.band('Cap relief',q,arc(.411),arc(.398),.076,.081,'Web',.002)
    b.cyl('Diffuse cover',(0,0,.080),.399,.01,m['Blanket'],bevel=.004,n=72,parent=q)
    cross_fasteners(b,q,True)
    f=Bits(b)
    for x,y in arc(.434,28,.07):
        f.rod(m['Rim'],(x,y,.077),(x,y,.082),.011,9)
    for j,(x,y) in enumerate(arc(.485,6,.47)):
        a=.47+tau*j/6
        f.block(m['Ti'],(x,y,-.019),(.026,.055,.139),(0,0,a))
        f.block(m['Casting'],(.958*x,.958*y,.062),(.064,.053,.019),(0,0,a))
        f.rod(m['graphite'],(x,y,.045),(x,y,.082),.013,6)
    f.done_at(q,'Cap channels')
    # Folded linkage. Both arms land on the torque shoe. Keep all of
    # this under the 1.50 m station depth envelope.
    for sign in (-1,1):
        b.box('Linkage cheek',(.536,sign*.074,.05),(.08,.034,.11),m['Ti'],.008,parent=p)
        b.cyl('Linkage collar',(.54,sign*.082,.105),.044,.031,m['Casting'],'Y',.004,20,p)
    b.cyl('Link pin',(.54,0,.105),.024,.217,m['Polish'],'Y',.004,20,p)
    for y in (-.027,.027):
        f.tube(m['Ti'],[(.544,y,.104),(.482,y,.17),(.433,y,.184),(.17,y,.184),(.109,y,.18)],.016,10)
    f.block(m['Casting'],(.146,0,.178),(.145,.119,.026))
    for x in (.104,.183):
        for y in (-.038,.038):
            f.rod(m['graphite'],(x,y,.187),(x,y,.198),.011,6)
    f.block(m['ink'],(.38,0,.187),(.045,.048,.018))
    f.done_at(p,'Long linkage')
    data_plate(b,q,'F   07   /   M',-.155,-.146,.087,.184,.048,radians(5),True)
    return p

def forward_grip(b,cap,i,j):
    """Two hand rails serve the end port, between successive lid stops."""
    r,t=radial(i)
    q=b.plane('Forward grab %d'%j,.537*r,t,-r,(0,0,1),cap)
    m=b.m
    f=Bits(b)
    for x in (-.173,.173):
        b.box('Clipped rail mount',(x,0,.04),(.067,.057,.094),m['Casting'],.006,parent=q)
        f.rod(m['Handle'],(x,0,.081),(x,0,.169),.023)
        f.rod(m['Ti'],(x,0,.073),(x,0,.096),.032)
        f.block(m['Handle'],(x,0,.163),(.057,.049,.038))
        f.rod(m['graphite'],(x,0,.174),(x,0,.187),.01,6)
    f.rod(m['Handle'],(-.195,0,.165),(.195,0,.165),.02)
    if j==2:
        grip_wear(b,q,(.028,0,.165),.068,.0206)
    f.done_at(q,'Fore rail')
    data_plate(b,q,'W  %02d'%(14+j),0,.001,.009,.132,.042)

def grapple(b):
    """The grapple sits between two shutters, over the shoulder gap."""
    r,t=radial(1.5)
    p=b.plane('Grapple',r*1.244+V((0,0,.187)),t,(0,0,1),r)
    m=b.m
    for z0,z1,radius,key in [(-.1,.07,.14,'Casting'),(.064,.104,.21,'Rim'),(.098,.115,.20,'Ti'),
                              (.111,.127,.144,'graphite'),(.121,RAD-1.245,.022,'alloy')]:
        b.cyl('Grapple disc',(0,0,(z0+z1)/2),radius,z1-z0,m[key],bevel=.003,n=48,parent=p)
    f=Bits(b)
    for x,y in arc(.112,3,.151):
        f.rod(m['Ti'],(x,y,.121),(x,y,.145),.034,14)
        f.rod(m['ink'],(x,y,.138),(x,y,.149),.029,14)
        # Three tapered guide horns lean inwards.
        start=V((x,y,.144))
        end=V((.32*x,.32*y,.204))
        rot=(end-start).to_track_quat('Z','Y').to_matrix()
        v=[tuple(c+rot@V((a,d,0))) for r,c in [(.03,start),(.013,end)] for a,d in arc(r,12)]
        f.add(m['Polish'],v,[(i,(i+1)%12,(i+1)%12+12,i+12) for i in range(12)]
             +[tuple(range(12,24))],[True]*12+[False])
    for x,y in arc(.113,6,pi/6+.151):
        f.rod(m['alloy'],(x,y,.125),(x,y,.137),.014,10)
        f.rod(m['Ti'],(x,y,.136),(x,y,.139),.008,6)
    # Clocked keyway and index. Keep these subordinate to the window.
    f.block(m['ink'],(.157,0,.117),(.019,.085,.006))
    f.block(m['Blanket'],(.157,.009,.121),(.016,.031,.006))
    f.block(m['Ti'],(0,-.177,.121),(.151,.038,.014))
    f.block(m['Web'],(.008,-.177,.129),(.122,.014,.004))
    f.done_at(p,'Capture vanes')

def handhold(b,i,j):
    r,t=radial(i+.5)
    p=b.plane('Rail %02d'%j,r*1.22+V((0,0,.261)),t,(0,0,1),r)
    m=b.m
    f=Bits(b)
    for x in (-.186,.186):
        b.box('Rail foot',(x,0,.045),(.083,.096,.097),m['Ti'],.008,parent=p)
        f.rod(m['Handle'],(x,0,.075),(x,0,.206),.022)
    f.rod(m['Handle'],(-.21,0,.199),(.21,0,.199),.023)
    grip_wear(b,p,(-.014+.018*j,0,.199),.075,.0236)
    f.block(m['ink'],(0,0,.093),(.143,.053,.026))
    f.done_at(p,'Handrail')
    o=shared._type(b,'W  %02d'%(14+j),(0,0,.107),(0,0,1),(0,1,0),.038,m['ivory'])
    o.parent=p

def service(b):
    r,t=radial(3.5)
    p=b.plane('Service bay',r*1.217+V((0,0,.299)),t,(0,0,1),r)
    b.box('Gang face',(0,0,.065),(.448,.18,.111),b.m['graphite'],.012,parent=p)
    for j in range(N_PORTS):
        for radius,z,key in [(.056,.124,'alloy'),(.039,.146,'rubber'),(.027,.157,'Ti')]:
            b.cyl('Socket',((j-1)*.142,0,z),radius,.03,b.m[key],bevel=.004,n=12,parent=p)

def instrument(b,p,i,x,y,tilt):
    m=b.m
    q=b.empty('Optics station %d'%i,(x,y,-.163),p)
    q.rotation_euler.z=tilt
    f=Bits(b)
    # Short stalk locates the screen against the liner. A light-tight
    # sloped hood breaks its reflection into a narrow band.
    f.rod(m['Ti'],(0,-.173,0),(0,.016,0),.023,12)
    if i==1:
        f.rod(m['Ti'],(0,-.145,-.053),(0,-.145,.017),.032,12)
        f.rod(m['graphite'],(0,-.145,.012),(0,-.145,.029),.019,8)
    f.rod(m['ink'],(0,-.162,0),(0,-.114,0),.033,12)
    b.box('Relay chassis',(0,0,0),(.243,.149,.055),m['graphite'],.015,parent=q)
    b.box('Instrument visor',(0,.049,.028),(.227,.077,.031),m['Carbon'],.009,parent=q)
    f.block(m['Dark'],(-.029,.008,.029),(.126,.066,.01))
    for k in range(2):
        for j in range(4):
            f.block(m['Backlight' if j==2 and k==0 else 'Ti'],
                    (.061+.025*k,.022-j*.018,.03),(.015,.007,.007))
    f.block(m['alloy'],(-.055,-.038,.03),(.092,.012,.012))
    f.tube(m['rubber'],[(.103,0,.002),(.141,-.015,.001),(.162,-.034,-.009),
                         (.186,-.092,-.021),(.193,-.14,-.029),(.178,-.193,-.053)],.009,8)
    f.done_at(q,'Annunciators')

def pouch(b,p):
    """Flattened case checked by a cinch strap below the clip."""
    m=b.m
    f=Bits(b)
    q=b.empty('Checklist case',(-.060,.39,-.161),p)
    q.rotation_euler.z=-.292
    # Rounded square cross sections with a drawn-in waist.
    n=24
    v=[]
    faces=[]
    for j in range(21):
        t=j/20
        h=1-.21*exp(-((t-.53)/.076)**2)-.37*abs(2*t-1)**9
        for k in range(n):
            a=cos(tau*k/n)
            d=sin(tau*k/n)
            u=a*abs(a+1e-10)**(-.55)
            w=d*abs(d+1e-10)**(-.55)
            v.append((.101*u*h+.005*sin(t*12),.239*(t-.5)+.006*sin(k*3),
                      .043*w*h+.0025*sin(t*34+u*4)))
            if j:
                a=j*n+k
                c=j*n+(k+1)%n
                faces.append((a-n,a,c,c-n))
    faces.extend([tuple(range(n)),tuple(reversed(range(20*n,21*n)))])
    ob=b.mesh('Soft case',v,faces,m['Case'],parent=q)
    ob.data.polygons.foreach_set('use_smooth',[True]*len(faces))
    f.block(m['ink'],(0,.007,.036),(.197,.027,.008))
    f.block(m['alloy'],(.022,.008,.042),(.047,.039,.009))
    f.block(m['Label'],(-.019,-.065,.041),(.105,.041,.003))
    f.tube(m['Web'],[(.034,.09,0),(.041,.133,0),(.065,.155,0),(.067,.19,-.008),
                     (.041,.218,-.017),(-.004,.211,-.021),(-.025,.17,-.023),(-.032,.105,0)],.01)
    f.rod(m['alloy'],(.025,.202,-.054),(.025,.202,.016),.014)
    f.block(m['Ti'],(.025,.202,.016),(.064,.029,.016))
    f.done_at(q,'Spring clip')

def sunblind(b,p,i):
    """Fabric glare blind, kept in a roll against a window post.
    The cable is a static curved run supported between two clips."""
    m=b.m
    f=Bits(b)
    tip=.256 if i==2 else .278
    c=V((tip,.409,-.157))
    d=V((.142 if i==2 else .17,.844,-.157))
    f.rod(m['ink'],c+V((.03,-.131,0)),d+V((-.015,.046,0)),.016)
    # Uneven folds of the stowed blind, two tension bands.
    v=[]
    faces=[]
    ns=18
    for j in range(21):
        t=j/20
        loc=c.lerp(d,t)
        r=.041-.011*exp(-((t-.2)/.065)**2)-.013*exp(-((t-.85)/.056)**2)
        for k in range(ns):
            a=tau*k/ns
            dr=.004*sin(5*a+t)+.003*sin(19*t+a)+.002*sin(71*t+3*a)
            v.append(tuple(loc+(r+dr)*V((.96*cos(a),.243*cos(a),sin(a)))))
            if j:
                a=j*ns+k
                h=j*ns+(k+1)%ns
                faces.append((a-ns,h-ns,h,a))
    faces.extend([tuple(reversed(range(ns))),tuple(range(20*ns,21*ns))])
    o=b.mesh('Folded glare blind',v,faces,m['Web'],parent=p)
    o.data.polygons.foreach_set('use_smooth',[True]*len(faces))
    for t in (.2,.85):
        f.rod(m['Dark'],c.lerp(d,t-.025),c.lerp(d,t+.025),.041,16)
        loc=c.lerp(d,t)
        f.rod(m['Casting'],loc,loc+V((.096,.015,0)),.021)
    # The offside pull peeks out in silhouette.
    f.tube(m['Web'],[(.242,.416,-.144),(.2,.425,-.131),(.154,.472,-.132),
              (.149,.515,-.137),(.169,.548,-.145),(.219,.561,-.145)],.008,7)
    f.done_at(p,'Blind lacing')

def cabin_sidelight(b,faces):
    """Light baffles along the edge of the illuminated lining. A checked
    pouch on one side, with the opposite edge lost in shade."""
    m=b.m
    f=Bits(b)
    glow(b,'Dull amber',.31,(1,.282,.065,1))
    glow(b,'Hot return',1.33,(1,.51,.204,1))
    for j in (0,2):
        # Rib on the rear of the recess, a few light breaks along it.
        p=faces[j]
        y=.711 if j==2 else .536
        x=.234 if j==0 else -.073
        f.block(m['Dull amber'],(x,y,-.208),(.018,.24,.005))
        for t in (-1,1):
            f.block(m['Dull amber'],(x+.011,y+t*.13,-.208),(.04,.02,.005))
        # Narrow recessed vent for window heat.
        f.block(m['Web'],(-.165,.837,-.177),(.192,.079,.051))
        for k in range(6):
            f.block(m['ink'],(-.23+.026*k,.832,-.15),(.013,.047,.006))
        f.done_at(p,'Liner joints')
    # The return lip of a lamp at the far side and a small loop round its bracket.
    f.block(m['graphite'],(.033,.835,-.173),(.22,.056,.054))
    f.block(m['Hot return'],(.033,.806,-.171),(.199,.013,.039))
    f.block(m['Ti'],(.033,.837,-.138),(.191,.046,.018))
    f.tube(m['Ti'],[(-.21,.814,-.169),(-.213,.77,-.158),(-.195,.706,-.146),
                        (-.171,.662,-.142),(-.142,.65,-.144),(-.127,.616,-.153),
                        (-.156,.565,-.17),(-.212,.538,-.179),(-.301,.508,-.17),
                        (-.356,.48,-.168)],.009,9)
    f.done_at(faces[2],'Defogger return')
    sunblind(b,faces[2],2)
    # Window heater return slot at the far side of the west pane.
    f.tube(m['Dark'],[(.177,.659,-.182),(.209,.62,-.181),(.24,.54,-.169),
                      (.242,.487,-.16),(.266,.418,-.156),(.354,.359,-.171)],.009)
    f.block(m['Casting'],(.172,.688,-.175),(.131,.092,.059))
    f.block(m['Web'],(.189,.661,-.128),(.103,.101,.031))
    f.done_at(faces[0],'Heater return')

def interior(b,faces):
    m=b.m
    instrument(b,faces[0],0,-.171,.317,.12)
    instrument(b,faces[1],1,.125,.652,-.29)
    pouch(b,faces[2])
    cabin_sidelight(b,faces)
    # Task tube and rear racks in silhouette in S1.
    f=Bits(b)
    f.block(m['Ti'],(0,.808,-.163),(.451,.098,.059))
    for x in (-.199,.199):
        f.block(m['Dark'],(x,.783,-.14),(.039,.082,.041))
    f.done_at(faces[0],'Task shade')
    b.box('Practical',(0,.777,-.131),(.372,.038,.023),m['Strip'],.007,parent=faces[0])
    d=bpy.data.lights.new(PREFIX+'LAMP_Work','AREA')
    d.shape='RECTANGLE'
    d.size=.34
    d.size_y=.045
    d.energy=LIGHT_W
    d.color=WARM[:3]
    d.cycles.max_bounces=1
    lamp=b._obj('LAMP_Work',d,(0,.749,-.155),faces[0])
    lamp.rotation_euler=V((0,-1,.22)).to_track_quat('-Z','Y').to_euler()

def build():
    b=Watch()
    transition(b)
    faces=[]
    for i in range(FACETS):
        p=skirt(b,i)
        faces.append(p)
        blanket(b,p,i)
        portlight(b,p,i)
        shutter(b,p,i)
    cap=end_window(b)
    interior(b,faces)
    grapple(b)
    for j,i in enumerate(HANDRAILS):
        if j<2: handhold(b,i,j)
        else: forward_grip(b,cap,i,j)
    service(b)
