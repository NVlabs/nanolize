"""PLANT | Shift change on the arcs. Blender 4.5.
Each part uses metres above RING_DECK, X along the rim, Y out to sea.
The world transform is applied once per assembly. No render-time scripts.
S1 sees stored gear and two walkers on 260, fire gear under the 226 pad,
FARMS[0] and FARMS[20] in the west half of frame, ROOMS[0] far right. Coordinates
below are offsets in the local hull frame except the absolute radial station.
Look for mesh names PLANT_<bearing>_<part>. Wheels inherit tractor travel.
"""
from math import pi, tau, sin, cos, sqrt, radians, ceil
import random
import bpy
from mathutils import Vector, Matrix
import base, shared, craft

SEED = 20900312
PREFIX = 'PLANT_'
# azimuth: fluid, colour of pipe band, (tangent, radius, tank radius, shell height)
FARMS = {
    340: ('Diesel', 'ochre', ((-24,441,14,19),(10,441,14,19),(-24,479,12,15),(9,479,12,15))),
    0: ('Water', 'blue', ((-29,438,11,15),(0,438,12,17),(29,438,11,15),(-19,476,15,23),(18,476,15,23))),
    20: ('Aviation', 'oxide', ((-25,440,11,14),(5.2,438,10.15,11.55),(-20,476,14,23.68),(15,476,14,19.35))),
}
OLD_LIDS = (1,3,5,8,9,12)
# az, tangent, radius, floors, bays per floor, bays awake (counting from zero)
ROOMS = (
    (100,-12,467,4,6,(3,4,7,12,13,15)),
    (120,-11,469,3,8,(7,11,12,19,21)),
    (160,18,446,4,6,(4,5,6,7,8,11,19)),
    (200,-15,454,3,8,(1,2,13,14)),
    (320,10,457,6,4,(4,5,9,10,14,15)),
)
MESSES = ((40,-28,435,1,11,(0,1,2,4,5,6,7,8,9)),
          (100,-15,431,1,11,(1,2,3,4,5,6,7,9,10)))
# bearing, x, r, slew, pivot and boom elevations above deck, reach, second red
CRANES = ((20,37,435,166,15,41,24,False),(100,22,477,-17,19,45,25,True),
          (120,-37,436,12,15,31,26.5,False),(200,28,484,202,20,47,32,True))
HOOK_DROPS = (15.21,20.6,9.95,16.8)
OPTICAL = (40,11,469)
GENSETS = ((80,13,449),(80,13,456),(80,13,466))
RACKS = ((140,-4,438),(300,-15,462))
PIPES = ((340,0,416,72,5.4),(0,2,417,73,6),(20,-6,417,59,5.7),
         (80,12,440,35,4.4),(100,12,449,53,5.7),(120,-10,493,53,8),
         (140,2,455,58,6),(300,-14,443,54,5.4))
BOATS = ((100,-30,417),(120,-31,417),(160,27,418),(200,-30,417),(320,16,417))
HATCHES = ((226,29,435),(226,20,435),(226,-28,472),(226,-30,481),
           (260,-40,423),(260,12,472),(180,26,470),(180,32,470))
BRANCHES = ((40,467,90),(-40,477,-90))
MONITORS = ((260,-46,425),(226,41,498),(226,-15.65,493.4))
REELS = ((226,28.6,488.8,18),(226,-31,492,-8),(260,-42,416,17))
COMBS = (0,2,4)
PUMP_HOUSES = ((226,24,466,21,8,5.85),(226,-34,451,13,15,3.65,-19),
               (260,-35,444,18,10,5.05),(180,15,437,18,8,4.6),(300,-27,482,18,10,6.82))
RAILS = ((226,21,477,18),(226,-28,486,11),(260,-34,428,18),(260,19,476,22))
SCAFFOLD = (0,4)
FAN_RPM = ((33,0),(41,37))
N_OXIDE, N_ALGAE, N_PAINT, N_HOSES, N_OPEN = 5,4,3,2,2
CLOSED_BLINDS = ((0,0),(0,1),(0,10),(0,11),(0,17),(0,20),(1,3),(1,8),(1,14),(1,15),(1,18),(1,22))
STAIR_BLOCKS = (0,1,2,3,4,5)
FADED_PANELS = ((0,1),(1,-1),(2,-1))
CABIN_POWER, BLIND_POWER, OBSTRUCTION_POWER = 1.42, 1.02, 6.
RADAR_PERIOD = 3.14
# Assembly counts are derived from the physical layout, including each occupied bay.
N_FARMS = len(FARMS)
N_TANKS = sum(len(spec[-1]) for spec in FARMS.values())
N_GEN, N_DESAL, N_PIPES = len(GENSETS),len(RACKS),len(PIPES)
N_ROOMS, N_MESSES, N_BOATS = len(ROOMS),len(MESSES),len(BOATS)
N_CRANES, N_REDS = len(CRANES), sum(1+int(c[-1]) for c in CRANES)
N_STAIRS, N_AERIALS = len(STAIR_BLOCKS),len(COMBS)
N_REELS, N_HATCHES = len(REELS),len(HATCHES)
N_LIT = sum(len(row[-1]) for row in ROOMS+MESSES)
N_DARK = sum(row[3]*row[4] for row in ROOMS+MESSES) - N_LIT

def weather(material,amount,flake):
    """Metre-scale runoff. Let the splash band and the upper wash affect lateral light differently."""
    nt=material.node_tree
    p=craft.principled(material)
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    z=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Position'],z.inputs[0])
    # The heel remains dirty after rain, water rinses the rest in streaks.
    mul=lambda a,b:craft._math(nt,'MULTIPLY',a,b)
    add=lambda a,b:craft._math(nt,'ADD',a,b)
    h=add(z.outputs['Z'],-base.RING_DECK)
    heel=craft._math(nt,'SUBTRACT',1,mul(h,.82),clamp=True)
    mp=nt.nodes.new('ShaderNodeVectorMath')
    mp.operation='MULTIPLY'
    mp.inputs[1].default_value=(2.36,2.36,.22)
    nt.links.new(geo.outputs['Position'],mp.inputs[0])
    stain=craft._noise(nt,1,3.2,coords=mp.outputs[0]).outputs['Fac']
    paint=craft._noise(nt,.54,3.6,coords=geo.outputs['Position']).outputs['Fac']
    chips=craft._math(nt,'SUBTRACT',mul(add(mul(stain,.54),mul(paint,.46)),8.9),4.88,clamp=True)
    leak=craft._math(nt,'ADD',mul(heel,.62),mul(chips,amount),clamp=True)
    col=craft._source(nt,p.inputs['Base Color'])
    dirt=craft._mix_color(nt,leak,col,shared.linear('#3E3932'))
    # Sparse oxide on previously exposed steel.
    edge=craft._math(nt,'SUBTRACT',mul(quick_noise(nt,geo),7.4),4.62,clamp=True)
    finish=craft._mix_color(nt,mul(edge,flake),dirt,shared.linear('#8D5132'))
    nt.links.new(finish,p.inputs['Base Color'])
    rough=craft._source(nt,p.inputs['Roughness'],'VALUE')
    rough=add(rough,mul(leak,.21))
    rinsed=craft._math(nt,'SUBTRACT',mul(paint,4),1.71,clamp=True)
    nt.links.new(craft._math(nt,'SUBTRACT',rough,mul(rinsed,.138),clamp=True),p.inputs['Roughness'])

def quick_noise(nt,geo):
    return craft._noise(nt,3.05,2.6,coords=geo.outputs['Position']).outputs['Fac']

def palette():
    global mats
    mats = {}
    for name in ('ivory','ink','graphite','alloy','rubber'):
        mats[name] = shared.material(name, PREFIX)
    for name, color, metal, rough in (
        ('cargo','8E5844',.23,.55),('scuff','35404A',.2,.47),('leach','998774',.21,.61),('salt','A8ACA4',.21,.49),
        ('old_clad','858683',.27,.43),('plating','919794',.37,.4),('cool','77888D',.33,.41),
        ('bleached','C1BFAF',.22,.41), ('spall','A48B72',.35,.49),
        ('blue','405C6B',.21,.4),('ochre','BD8941',.25,.44),
        ('oxide','A75034',.18,.5),('rust','723A25',.24,.6),
        ('touchup','718389',.25,.48),('ghost','A7A898',.23,.53),
        ('algae','4F5740',.12,.58),('float','CD6134',.12,.38),
        ('steel','52626B',.53,.32),('hose','363533',.02,.42),('shade','212830',.21,.48),
        ('glass_green','314347',.31,.17),('glass_pale','58616B',.47,.19),
        ('window','192B3C',.42,.16),('silver','8F9EA9',.93,.088),
        ('EMIT_dayroom','F8C589',0,.27), ('EMIT_recess','E6BA88',0,.3),
        ('EMIT_crane','AE1911',.04,.21)):
        m = bpy.data.materials.new(PREFIX+name)
        m.use_nodes = True
        m.diffuse_color = shared.linear(color)
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=m.diffuse_color
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=rough
        if name.startswith('EMIT'):
            if name=='EMIT_crane':
                b=m.node_tree.nodes.new('ShaderNodeBlackbody')
                b.inputs[0].default_value=shared.LAMP_K['filtered']
                glass=m.node_tree.nodes.new('ShaderNodeVectorMath')
                glass.operation='MULTIPLY'
                glass.inputs[1].default_value=(.865,.012,.004)
                m.node_tree.links.new(b.outputs[0],glass.inputs[0])
                m.node_tree.links.new(glass.outputs[0],p.inputs['Emission Color'])
                strength=OBSTRUCTION_POWER
            else:
                b=m.node_tree.nodes.new('ShaderNodeBlackbody')
                b.inputs[0].default_value=shared.LAMP_K['window']
                m.node_tree.links.new(b.outputs[0],p.inputs['Emission Color'])
                strength=CABIN_POWER if name=='EMIT_dayroom' else BLIND_POWER
            p.inputs['Emission Strength'].default_value=strength
            m.cycles.emission_sampling='NONE'
        mats[name]=m
    for i,name in enumerate(('plating','cool','bleached','steel','blue','oxide','ochre','graphite','ivory','alloy')):
        craft.vary(mats[name],hue=.012,value=.26,rough=.19,scale=.55,seed=i+8)

    for key, amount, chips in (
            ('cargo',.55,.36), ('salt',.71,.38), ('old_clad',.85,.51), ('leach',.44,.16), ('cool',.71,.44), ('bleached',.63,.31), ('plating',.68,.29),
            ('steel',.41,.33), ('ochre',.61,.72), ('oxide',.45,.53),
            ('graphite',.21,.33),('blue',.53,.21), ('touchup',.49,.14),
            ('ghost',.66,.37),('spall',.73,.33)):
        weather(mats[key],amount,chips)

class Part:
    """One mesh per assembly. Faces refer to local material slots.
    box takes full dimensions, tube takes end centres and a radius.
    A post is an upright tube, beam uses a rectangular section.
    """
    def __init__(self,name,a,x,r,z=0,yaw=0):
        assert a in base.RING_AZ
        self.name=PREFIX+('%03d_' % a)+name
        self.pos=base.polar(a,r,base.RING_DECK+z,x)
        self.rot=radians(yaw-a)
        self.verts=[]; self.faces=[]; self.slots={}; self.idx=[]; self.smooth=[]
    def add(self,verts,faces,mat,smooth=0):
        off=len(self.verts)
        self.verts.extend(verts)
        self.faces.extend(tuple(off+i for i in f) for f in faces)
        self.idx.extend([self.slots.setdefault(mat,len(self.slots))]*len(faces))
        self.smooth.extend(i<smooth for i in range(len(faces)))
    def box(self,xyz,dims,mat='steel',rot=None):
        x,y,z=xyz
        u,v,w=(e*.5 for e in dims)
        vs=[(i*u,j*v,k*w) for i,j,k in shared._SIGNS]
        if rot is not None:
            vs=[rot@Vector(p) for p in vs]
        self.add([(x+i,y+j,z+k) for i,j,k in vs],shared._BOX_FACES,mat)
    def beam(self,p,q,w,mat='steel',d=None):
        p,q=Vector(p),Vector(q)
        self.box((p+q)*.5,(w,d or w,(q-p).length),mat,(q-p).to_track_quat('Z','Y').to_matrix())
    def tube(self,p,q,r,mat='steel',n=8,r2=None):
        p,q=Vector(p),Vector(q)
        ax=(q-p).normalized()
        u=ax.orthogonal().normalized()
        v=ax.cross(u)
        ring=[cos(tau*i/n)*u+sin(tau*i/n)*v for i in range(n)]
        vs=[p+r*d for d in ring]+[q+(r if r2 is None else r2)*d for d in ring]
        fs=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        self.add(vs,fs+[tuple(reversed(range(n))),tuple(range(n,n*2))],mat,n)
    def post(self,x,y,z0,z1,r,mat='steel',n=10,r2=None):
        self.tube((x,y,z0),(x,y,z1),r,mat,n,r2)
    def finish(self):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts,[],self.faces)
        for m in self.slots: mesh.materials.append(mats[m])
        mesh.polygons.foreach_set('material_index',self.idx)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        coll.objects.link(obj)
        obj.location=self.pos
        obj.rotation_euler.z=self.rot
        return obj

def sweep(g,points,r,mat='graphite',n=7,closed=False):
    """Smooth sweep with a transported frame, for pipes and coiled hoses."""
    points=list(map(Vector,points))
    vs=[]; fs=[]; count=len(points)
    for j,p in enumerate(points):
        a=points[j-1] if j or closed else p
        b=points[(j+1)%count] if j<count-1 or closed else p
        w=((p-a).normalized()+(b-p).normalized()).normalized()
        if not j:
            u=w.orthogonal().normalized()
        v=w.cross(u).normalized()
        u=v.cross(w)
        vs.extend(p+r*(cos(tau*i/n)*u+sin(tau*i/n)*v) for i in range(n))
        if j or closed:
            for k in range(n):
                lo=(j-1)%count*n
                hi=j*n
                fs.append((lo+k,lo+(k+1)%n,hi+(k+1)%n,hi+k))
    if not closed:
        fs.extend((tuple(reversed(range(n))),tuple(range((count-1)*n,count*n))))
    g.add(vs,fs,mat,len(fs) if closed else len(fs)-2)

def ring(g,centre,R,r,mat='alloy',axis='Z',n=20,m=6):
    x,y,z=centre
    points=[]
    for j in range(n):
        a,b=R*cos(tau*j/n),R*sin(tau*j/n)
        if axis=='Z': points.append((x+a,y+b,z))
        if axis=='X': points.append((x,y+a,z+b))
        if axis=='Y': points.append((x+a,y,z+b))
    sweep(g,points,r,mat,m,True)

def drip(g,x,y,z,w,h,mat):
    """A tapering stain broken into several uneven rivulets on a Y face."""
    for i in range(7):
        stem=w*rng.uniform(.045,.26)
        dx=x+w*rng.uniform(-.42,.42)
        deep=h*rng.uniform(.24,1)
        q=y+(.002+i*.001)*(-1 if y<0 else 1)
        vs=[]
        for t in (0,.17,.48,.68,1):
            dx+=w*rng.uniform(-.05,.05)
            wide=stem*(1.02-t)*rng.uniform(.63,1.3)
            vs.extend([(dx+side*wide,q,z-t*deep) for side in (-1,1)])
        g.add(vs,[(j,j+1,j+3,j+2) for j in range(0,8,2)],mat)

def old_number(g,x,y,z,number):
    """Thin patch of faded paint. Part of a previous stencil still ghosts through."""
    g.box((x,y+.014,z),(2.86,.033,2.02),'touchup')
    pattern=['abcedf','bc','abged','abgcd','fgbc','afgcd','afgecd','abc','abcdefg','abfgcd']
    for t,num in enumerate(str(number)):
        cx=x-1.09*(t-.5)
        for letter,dx,dz,sx,sz in (
                ('a',0,.77,.81,.17),('b',.37,.38,.17,.69),('c',.37,-.38,.17,.69),
                ('d',0,-.77,.81,.17),('e',-.37,-.38,.17,.69),('f',-.37,.38,.17,.69),
                ('g',0,0,.78,.17)):
            if letter in pattern[int(num)]:
                g.box((cx-dx,y+.04,z+dz),(sx,.018,sz),'ghost')
    for j in range(5):
        g.box((x+rng.uniform(-.6,.6),y+.054,z+rng.uniform(-.85,.85)),
              (rng.uniform(.5,1.35),.015,rng.uniform(.056,.27)),'touchup')

def scaffold(g,x,y,levels):
    for j in range(levels):
        z=j*2.55
        for u in range(4):
            t=x+3.3*(u-1.5)
            for side in (-1,1):
                g.box((t,y+.81*side,z+1.275),(.083,.082,2.55),'alloy')
            if u==3: continue
            g.beam((t,y-.81,z+.05),(t+3.3,y-.81,z+2.55),.083,'plating')
            g.beam((t+3.3,y-.81,z+.05),(t,y-.81,z+2.55),.083,'plating')
        for h in (.56,1.13,2.5):
            g.box((x,y-.81,z+h),(10.11,.09,.107),'plating')
        g.box((x,y,z+2.46),(10.26,1.69,.17),'spall' if j%2 else 'cool')
        if j%3==0:
            g.box((x+3.25,y-.86,z+1.83),(3.24,.092,1.04),'blue')


def pump_roof(g,i,w,d,h):
    # Louvered extraction plenum, separated housings and stepped weather caps.
    if i in (1,3):
        for jj in range(3):
            x=.42*w
            y=-d*.25+jj*1.57
            g.post(x,y,h+.11,h+1.04,.34,'plating')
            g.post(x,y,h+.98,h+1.36,.59,'ink',12)
            g.post(x,y,h+1.36,h+1.53,.68,'steel',12,.55)
        g.box((-.13*w,-.13*d,h+.76),(.4*w,.29*d,1.32),'steel')
        g.box((-.13*w,-.13*d,h+1.47),(.4*w+.42,.29*d+.42,.13),'alloy')
        return
    g.box((-w*.21,-1,h+.71),(w*.36,3.55,1.22),'steel')
    g.box((-w*.21,-1,h+1.31),(w*.36+.28,3.76,.22),'spall')
    for j in range(5):
        g.box((-w*.21,.81,h+.28+.22*j),(.3*w,.25,.11),'plating')
    for j in range(2):
        xx=-.32*w+j*2.54
        g.post(xx,-1,h+1.4,h+1.93,.95,'plating',16)
        g.post(xx,-1,h+1.9,h+2.13,1.03,'shade',16)
        g.post(xx,-1,h+2.13,h+2.25,1.12,'cool',16,.92)
    for j in range(3):
        xx=.1*w+(0,1.15,3.02)[j]
        rise=(1.47,1.92,1.19)[j]
        g.post(xx,-1.53,h,h+rise,.29,'steel')
        g.post(xx,-1.53,h+rise,h+rise+.16,.42,'plating')
    rail(g,-.21*w,2.03,h+.09,w*.54,'steel')
    for j in (-1,1):
        g.box((.45*w,j*.46,h+.54),(.08,.08,.98),'ochre')
        g.box((.5*w+.34,j*.46,h*.5+.48),(.092,.092,h+.84),'plating')
        g.box((.475*w+.17,j*.46,h+.93),(.025*w+.42,.08,.08),'ochre')
    for j in range(int((h+.5)/.36)):
        g.box((.5*w+.34,0,.4+j*.36),(.083,.98,.08),'plating')

def extractor(g,i,j,a,x,r,yaw,xx,y,z,diam):
    """Low-speed direct drive behind the open louvers. Park one rotor for work."""
    R=diam*.5
    g.tube((xx,y-.28,z),(xx,y-.18,z),R*1.072,'rubber',24)
    ring(g,(xx,y-.16,z),R*1.03,.071,'steel','Y',24)
    angle=radians(yaw)
    f=Part('Fans_%d_%d'%(i,j),a,x+xx*cos(angle)-y*sin(angle),
           r+xx*sin(angle)+y*cos(angle),z,yaw)
    f.tube((0,-.21,0),(0,.164,0),.28*R,'steel',16)
    f.tube((0,.155,0),(0,.205,0),.206*R,'cool',12)
    f.tube((0,.192,0),(0,.222,0),.093*R,'steel',8)
    for k in range(5):
        t=k*tau/5
        # Scimitar blades lofted with a changing incidence.
        vs=[]
        for u,theta,beta,twist in ((.19,.1,.33,.11),(.47,.17,.33,.087),(.79,.26,.21,.067),(.977,.41,.132,.026)):
            for b,d in ((-1,0),(1,0),(1,.039),(-1,.039)):
                phi=t+theta+beta*b
                vs.append((u*R*cos(phi),b*twist+d,u*R*sin(phi)))
        fs=[(j*4+c,j*4+(c+1)%4,(j+1)*4+(c+1)%4,(j+1)*4+c) for j in range(3) for c in range(4)]
        f.add(vs,fs+[(3,2,1,0),(12,13,14,15)],'plating' if k!=3 else 'spall')
    obj=f.finish()
    obj.rotation_euler.y=.29*(j+i)
    rpm=FAN_RPM[i][j]
    if rpm:
        for frame in (-10,230):
            obj.rotation_euler.y=.29*(j+i)+frame*tau*rpm/(60*base.FPS)
            obj.keyframe_insert('rotation_euler',index=1,frame=frame)
        ac=obj.animation_data.action
        ac.name=PREFIX+'Air_change_%d_%d'%(i,j)
        for key in ac.fcurves[0].keyframe_points: key.interpolation='LINEAR'

def intake(g,i,a,x,r,yaw,w,d,h):
    edge=d/2
    xx=-.235*w
    g.box((xx,edge+.09,h*.51),(.35*w,.29,.61*h),'shade')
    extra=.61 if i<N_OPEN else 0
    if extra:
        for j in range(2):
            extractor(g,i,j,a,x,r,yaw,xx+(j-.5)*.175*w,edge+.53,h*.51,.528*h)
        for t in (-1,1):
            g.box((xx,edge+.54,h*(.51+.31*t)),(.35*w+.24,1.13,.159),'cool')
            g.box((xx+.175*w*t,edge+.54,h*.51),(.16,1.13,.625*h),'steel')
        g.box((xx,edge+.55,.51*h),(.13,1.12,.62*h),'steel')
    for j in range(11):
        z=h*.51+(j-5)*.055*h
        g.box((xx,edge+.32+extra,z),(.35*w,.26,.078),'old_clad' if i==2 and j in (2,3,4) else ('cool' if j!=3 else 'plating'),
              Matrix.Rotation(radians(8 if i<N_OPEN else 52),3,'X'))
    for t in (-1,0,1):
        g.box((xx+t*.175*w,edge+.45+extra,h*.51),(.137,.34,.65*h),'steel')

def wall_equipment(g,i,w,d,h):
    """Keep scale on the windward faces nearest the camera."""
    H=h-.39; yy=d*.5; cx=w*.35
    g.box((0,yy+.24,H+.18),(w+.48,.36,.23),'cool')
    g.box((0,yy+.439,H+.29),(w+.65,.085,.14),'steel')
    g.box((0,yy+.28,h+.11),(w+.82,.41,.12),'alloy')
    for s in (-1,1):
        xx=cx+.73*s
        g.box((xx,yy+.36,1.68),(.091,.106,2.61),'steel')
        for z in (.67,1.5,2.5):
            g.box((xx,yy+.43,z),(.22,.121,.131),'alloy' if s<0 else 'steel')
        g.beam((cx+1.03*s,yy+.2,2.48),(cx+1.03*s,yy+.93,3.21),.108,'steel')
        g.box((cx+.94*s,yy+.59,.19),(.13,1.16,.384),'steel')
    g.post(cx-.38,yy+.43,1.14,1.63,.058,'ink')
    g.box((cx-.38,yy+.43,1.41),(.29,.15,.108),'plating')
    g.box((cx,yy+.38,2.96),(.9,.37,.21),'graphite')
    g.box((cx,yy+.57,2.96),(.59,.14,.11),'plating')
    # Standing seams end at a flashing. Patch one lower sheet with a different metal.
    for j in range(round(w/.64)-1):
        t=.5*w-(j+1)*.64
        if -.42*w<t<-.04*w or abs(t-.12*w)<1.59 or abs(t-cx)<1.: continue
        g.box((t,yy+.016,H*.5+.33),(.058,.094,H-.66),'steel')
    if i==0:
        g.box((.128*w,yy+.044,1.05),(3.68,.071,1.026),'blue')
        g.box((.128*w,yy+.089,.72),(3.73,.083,.15),'plating')
        # Raised bent service conduit offsets the long ridge of the shed.
        for j in range(2):
            z=h-.58-.28*j
            corner_pipe(g,[(w*.39,yy+.16,3.34),(w*.39,yy+.16,z),
                           (-.04*w-.37*j,yy+.16,z),(-.04*w-.37*j,yy+.16,h+.77),
                           (-.04*w-.37*j,.55,h+.77)],.091,'steel' if j else 'spall',.35,n=7)
        for j in range(7):
            g.box((w*.39-1.43*j,yy+.148,H-.35),(.102,.29,.67),'plating')
        # Mesh cable tray with a slight sag in each lead.
        for j in range(3):
            pts=[(-w*.415+w*.373*k/22,yy+.61+.125*j,.98-.35*sin(2*pi*k/22)**2+.083*j) for k in range(23)]
            sweep(g,pts,.078,'rubber' if j!=1 else 'steel',6)
        for k in range(3):
            g.box((-.415*w+w*.1865*k,yy+.48,.87),(.13,1.13,.37),'steel')
    else:
        g.box((.12*w,yy+.25,h-.4),(3.41,.81,.15),'steel')
        for k in range(8):
            g.box((.5*w+.127,-5.39+.58*k,h*.56),(.23,.31,2.04),'blue')
        # One scabbed side panel.
        g.box((.5*w+.11,.76,h*.55),(.34,1.94,1.87),'cool')
        g.box((.5*w+.32,.76,h*.55),(.13,1.65,1.64),'plating')
        for j in range(5):
            g.box((.5*w+.392,.76,h*.55+.47-.21*j),(.113,1.38,.089),'graphite')
    # Horizontal services around the end face.
    for k in (-1,1):
        xx=.5*w+.446
        y=yy-.71+.42*k
        corner_pipe(g,[(xx,y,-.002),(xx,y,1.15+.27*k),(xx,-yy+.95,1.15+.27*k),
                       (xx,-yy+.95,1.9+.32*k),(.5*w,-yy+.95,1.9+.32*k)],.103,'steel',.31,7)
        g.post(xx,y,-.002,.26,.18,'graphite')
    for j in range(4):
        y=(j-1.5)*d*.199
        g.box((.5*w+.29,y,1.12),(.63,.087,.96),'cool')
    for t in (-.45,.466):
        corner_pipe(g,[(w*t,yy+.22,.67),(w*t,yy+.22,.44),(w*t,yy+.76,.44),(w*t,yy+.76,.23)],
                    .119,'steel',.184)
        g.post(w*t,yy+.76,-.002,.103,.38,'graphite',9)
    # Long panels fastened over each capped end of the exhaust hood.
    for j in range(7):
        x=-.13*w+(j-3)*.51
        if i==1: g.box((x,.015*d+.074,h+.76),(.32,.14,1.18),'graphite')

def end_scaffold(g,w,d,h):
    """A two-lift maintenance stage around a replaced transom. Local -X end."""
    wall=-w*.5
    g.box((wall-.05,1.1,3.17),(.12,3.81,2.12),'touchup')
    g.box((wall-.18,1.1,3.17),(.19,2.91,1.71),'shade')
    for j in range(6):
        g.box((wall-.319,1.1,2.48+.275*j),(.31,2.81,.112),'cool',
              Matrix.Rotation(-.69,3,'Y'))
    # A cable drops from the brow, following the scaffold down to a welder.
    ys=(-3.71,-1.55,1.04,3.56)
    for k,y in enumerate(ys):
        for x in (wall-.46,wall-2.):
            g.box((x,y,.067),(.54,.43,.138),'leach')
            g.post(x,y,.096,5.99+.141*sin(y),.063,'plating',6)
            g.post(x,y,.09,.56,.099,'steel',6)
            for z in (1.96,4.26):
                g.post(x,y,z-.11,z+.14,.094,'spall',6)
        for z in (.44,1.92,4.21):
            g.box((wall-1.21,y,z),(1.93,.106,.122),'steel')
        if k==0: continue
        q=ys[k-1]
        for j,(a,b) in enumerate(((.46,1.96),(1.96,4.26))):
            x=wall-(2.08 if k!=1 else .44)
            g.beam((x,y,a),(x,q,b),.083,'plating')
            if k!=2: g.beam((x-.09,q,a),(x-.09,y,b),.074,'plating')
    for z in (1.97,4.26):
        for j in range(4):
            g.box((wall-.67-.38*j,.01*j,z+.073),(.357,7.65+.15*sin(j*2+z),.13),
                  'leach' if j!=2 else 'cool')
        for high in (.21,.72,1.23):
            g.box((wall-2,-.12,z+high),(.108,7.96,.107),'ochre' if high==.21 else 'steel')
            g.box((wall-1.22,ys[-1],z+high),(1.6,.086,.087),'plating')
    for x in (wall-.84,wall-1.49):
        g.beam((x,-4.96,.012),(x,-3.84,h+.21),.098,'alloy')
    for j in range(14):
        g.box((wall-1.167,-4.94+.075*j,.21+.356*j),(.764,.097,.069),'steel')
    g.box((wall-2.48,-1.01,.51),(.76,1.21,1.02),'cargo')
    g.box((wall-2.48,-1.01,1.067),(.891,1.33,.134),'steel')
    sweep(g,[(wall-.09,.12,h-.21),(wall-1.,.28,4.84),(wall-1.51,.58,4.56),
             (wall-1.81,.91,4.79),(wall-2.,1.03,5.41),(wall-2.14,1.03,5.5),
             (wall-2.29,.95,5.26),(wall-2.48,.71,3.08),(wall-2.38,.25,1.12),
             (wall-2.35,-.03,.88),(wall-2.38,-.41,.84)],.058,'rubber',6)
    # One tied-on kick board has been replaced; one lift is left bare.
    g.box((wall-2.073,2.31,2.49),(.06,2.43,.68),'blue')
    for y in (1.25,3.36):
        g.box((wall-2.106,y,2.49),(.035,.077,.79),'cool')

def face_service(g,i,w,d,h):
    """Hooped eaves, washed corners, kicked doors and the jacking point."""
    x=w*.35
    y=d*.5
    # Half-round lip and its brackets project further than the fascia.
    g.tube((-w*.5-.328,y+.493,h-.023),(w*.5+.328,y+.493,h-.023),
           .089,'old_clad' if i==1 else 'alloy',8)
    for j in range(1,round(w/1.885)+1):
        t=-.5*w+(j-.39)*w/round(w/1.885)
        g.box((t,y+.45,h-.16),(.106,.211,.303),'steel')
    for t in (-.45,.466):
        corner_pipe(g,[(w*t,y+.22,h-.73),(w*t,y+.22,h-.38),
                       (w*t,y+.472,h-.38),(w*t,y+.472,h+.04)],.129,'steel',.169,8)
        g.post(w*t,y+.43,h-.256,h-.054,.196,'leach',8,.274)
        for z in (.69,h*.53,h-.71):
            g.post(w*t,y+.22,z,z+.11,.172,'plating',8)
    # Flashed wall repair, a replacement strike and a service tag at the latch.
    g.box((x,y+.32,.714),(1.24,.068,.41),'plating' if i!=1 else 'steel')
    g.box((x+.652,y+.431,1.55),(.189,.081,.29),'steel')
    g.box((x+.533,y+.491,1.49),(.302,.067,.077),'alloy')
    g.box((x-.16,y+.329,1.69),(.58,.069,.259),'cargo' if i==1 else 'touchup')
    for t in (-1,1):
        g.box((x+.36*t,y+.37,2.21),(.084,.165,.663),'old_clad')
        g.box((x,y+.37,2.21+t*.29),(.771,.123,.087),'old_clad')
    for t in (-1,1):
        g.beam((x+t*.83,y+.37,.41),(x+t*.83,y+1.05,.131),.14,'steel')
    for j in range(3):
        g.box((x,y+.467+j*.3,.47-j*.16),(1.79,.048,.046),
              'ochre' if j==0 else 'plating')
    g.box((x-1.45,y+.152,1.76),(.66,.29,.89),'steel')
    g.box((x-1.45,y+.331,1.78),(.549,.116,.828),'oxide' if i==2 else 'plating')
    g.box((x-1.45,y+.413,1.93),(.361,.061,.18),'bleached')
    g.post(x-1.47,y+.125,.11,1.46,.061,'graphite',7)
    for k in (0,1):
        t=x+1.03*k-1.2
        drip(g,t,y+.005,3.16,.75,2.73,'leach')
    if i==2:
        for sign in (-1,1):
            g.beam((x+sign*.98,y+.093,2.67),(x+sign*.98,y+.98,3.18),.118,'steel')
            g.box((x+sign*.716,y+.281,1.656),(.095,.102,2.528),'plating')
        g.box((0,y+.183,h-.254),(w,.358,.219),'steel')
        for k in range(4):
            t=-.025*w+k*.357
            g.box((t,y+.035,1.366),(.068,.118,1.63),'steel')
        for k in range(8):
            t=-w*.38+k*1.52
            g.box((t,y+.159,h-.715),(.082,.328,.554),'plating')
        # Sweep the electrical feed around the back of the gutter.
        corner_pipe(g,[(-w*.42,y+.31,.44),(-w*.42,y+.31,h-.62),
                       (x-1.81,y+.31,h-.62),(x-1.81,y+.31,2.21)],.084,'steel',.37)
        g.box((.12*w,y+.18,h*.52-1.018),(3.16,.349,.167),'blue')
        end_scaffold(g,w,d,h)
        # Compression strainer tap behind the door, near the pipe store.
        for j in (0,1):
            t=.5*w+1.46+j*1.22
            corner_pipe(g,[(w*.5-.13,1.97,.81+j*.94),(t,1.97,.81+j*.94),
                           (t,4.11,.81+j*.94),(t,4.11,-.002)],.209,
                        'blue' if not j else 'cool',.49)
            g.post(t,4.11,-.002,.249,.34,'graphite')
            g.post(t,4.11,.41,.56,.313,'spall')
        for j in (-1,1):
            g.box((.5*w+2.14,2.715+j*.36,.351),(.83,.079,.702),'steel')
    elif i==0:
        # Downpipe repairs in the gap between intake and standing seams.
        p=-w*.024
        for k in (0,1):
            g.post(p+.34*k,y+.22,.095,h*.743,.114,'steel' if k else 'spall')
            g.post(p+.34*k,y+.22,.124,.381,.178,'steel')
        g.box((p+.17,y+.23,h*.753),(.88,.541,.476),'blue')
        drip(g,p+.18,y+.018,4.39,1.02,3.91,'algae')
        # Offset, slightly skewed duct access doors; a replaced section of grille.
        for j in range(4):
            g.box((w*.35,.571*j-1.59,h+.198),(2.84,.511,.187),'cool' if j%2 else 'old_clad')
        g.box((w*.35,-.711,h+.329),(1.87,1.63,.106),'steel',Matrix.Rotation(.065,3,'Z'))
    else:
        # Two small hooded breakers on the lower, later shed.
        g.box((x-2.74,y+.147,1.064),(2.29,.324,.643),'steel')
        for j in range(2):
            g.box((x-3.34+1.07*j,y+.351,1.08),(.949,.138,.518),'old_clad' if j else 'blue')
    if i in (0,2):
        # Narrow pipes finish at a split discharge beside the fan plenum.
        for k in (0,1):
            t=.1*w+1.15*k
            corner_pipe(g,[(t,-1.51,h+.592),(t,.64+.37*k,h+.592),
                           (-.298*w,.64+.37*k,h+.592),(-.298*w,-.19,h+.592)],
                        .114,'plating' if k else 'steel',.311,7)
        for j in range(3):
            g.box((-w*.2+2.47*j,.824,h+.298),(.186,.849,.42),'steel')

def pump_house(i,a,x,r,w,d,h,yaw=0):
    """Windward pump sheds. Keep every roof fitting below the pad approach."""
    g=Part('Pump_switchroom',a,x,r,0,yaw)
    g.box((0,0,.28),(w+.19,d+.19,.564),'graphite')
    g.box((0,0,h/2+.26),(w,d,h-.52),'cool' if i!=1 else 'plating')
    g.box((0,0,h-.19),(w+.35,d+.68,.37),'shade')
    g.box((0,0,h+.04),(w+.75,d+.88,.14),'old_clad' if i==2 else 'plating')
    for s in (-1,1):
        for t in (-1,1):
            g.box((s*(w/2-.06),t*d/2,h*.5),(.31,.35,h),'steel')
        g.box((w/2*s,0,.88),(.13,d,.34),'blue')
    edge=d/2
    intake(g,i,a,x,r,yaw,w,d,h)
    if i in (0,1): wall_equipment(g,i,w,d,h)
    for j in range(4):
        g.box((w/2+.05,d*(j-1.5)*.235,.51*h),(.17,.096,h*.92),'steel')
    g.box((w*.35,edge+.08,1.68),(1.62,.21,2.65),'graphite')
    g.box((w*.35,edge+.22,1.66),(1.39,.14,2.51),'bleached')
    g.box((w*.35,edge+.33,2.21),(.62,.1,.5),'window')
    g.box((w*.35,edge+.52,3.24),(2.54,1.21,.16),'steel')
    for j in range(3):
        g.box((w*.35,edge+.29+j*.3,.41-j*.16),(1.81,.33,.17),'plating')
    for t in (-.45,.466):
        g.post(t*w,edge+.22,.29,h,.122,'steel',9)
        for z in (.88,h*.61,h-.81):
            g.box((t*w,edge+.14,z),(.36,.45,.109),'graphite')
    if i<N_PAINT: old_number(g,.12*w,edge,h*.52,[36,53,12][i])
    if i<N_ALGAE: drip(g,.466*w,edge,h*.76,.94,h*.63,'algae')
    if i<N_OXIDE: drip(g,-.45*w,edge,h-.6,1.3,h-.9,'rust')
    pump_roof(g,i,w,d,h)
    if i<3: face_service(g,i,w,d,h)
    g.finish()

def hose_loop(g,x,y,z,length,sag):
    coords=[]
    for j in range(31):
        t=pi*j/30
        coords.append((x-length/2*cos(t),y+.21*sin(t*2+.41),z-sag*sin(t)))
    sweep(g,coords,.155,'graphite',10)
    for k in (1,2,13,25,28):
        p,q=map(Vector,coords[k:k+2])
        g.tube(p,p.lerp(q,.89),.174,'spall' if k in (13,25) else 'salt',8)
    for sign in (-1,1):
        xx=x+sign*length/2; yy=y+.21*sin(.41)
        g.post(xx,yy,z-.23,z+.08,.23,'alloy')
        g.post(xx,yy,z,z+.27,.18,'steel')
        g.tube((xx,yy,z+.13),(xx,yy-.74,z+.13),.19,'steel')

def rail(g,x,y,z,length,colour='ochre'):
    n=ceil(length/2.25)
    for i in range(n+1):
        g.box((x+length*(i/n-.5),y,z+.56),(.075,.075,1.12),colour)
    for h in (.54,1.1):
        g.box((x,y,z+h),(length,.063,.064),colour)
    g.box((x,y,z+.085),(length,.085,.17),'steel')

def tank_access(g,R,h,left,full):
    # Caged ladder spanning the knuckle plus an unguarded gap onto the landing.
    y=-R-.38
    for s in (-1,1):
        g.post(.49*s,y,.24,h+1.32,.072,'steel',6)
        g.post(.63*s,y-.68,2.25,h+1.19,.049,'cool',5)
    for j in range(ceil(h/.44)):
        g.box((0,y,.36+j*.44),(1.06,.092,.085),'plating')
    for j in range(3,int(h),3):
        g.box((0,y-.64,j),(1.31,.11,.095),'cool')
        for s in (-1,1):
            g.box((.62*s,y-.18,j),(.102,1.15,.11),'cool')
    g.box((0,-R+.21,h+.18),(2.8,2.55,.22),'steel')
    for s in (-1,1):
        g.beam((s*1.2,-R-.92,h+.13),(s*1.2,-R+.12,h-1.48),.129,'steel')
    # Insulated riser clear of the ladder, drainage and support saddles.
    sx=2.26*left
    corner_pipe(g,[(sx,-R+.69,2.05),(sx,-R-.83,2.05),(sx,-R-.83,h+.81),(sx,-R+1.84,h+.81),
                   (sx,-R+1.84,h)],.235,'steel' if left<0 else 'spall',.58,n=7)
    for j in range(3,int(h),4):
        g.box((sx,-R-.26,j),(.71,1.46,.23),'cool')
    if full:
        # A curved roof walk, no bars across the whole silhouette.
        turns=11
        def arc(t,z):
            return (R*.975*sin(t),-R*.975*cos(t),h+.14+z)
        for i in range(turns):
            u,v=left*(.105+i*.158),left*(.105+(i+1)*.158)
            for ht in (.072,1.13):
                g.beam(arc(u,ht),arc(v,ht),.095 if ht>1 else .21,'steel')
            g.beam(arc(u,0),arc(u,1.15),.093,'steel')
        g.beam(arc(v,0),arc(v,1.15),.093,'steel')

def shell_stair(g,R,h,direction,offset=0.):
    """Bracketed stairs following the shell. Rest platforms interrupt the run."""
    steps=round((h+.28)/.183)
    flights=ceil(steps/40)
    stride=.271
    pitch=(h+.28-.18)/steps
    turn=lambda u: direction*(.074+u/(R+.91))
    def at(u,z,rad=1.55):
        t=turn(u)
        return ((R+rad)*sin(t),-(R+rad)*cos(t),z)
    # The last aviation tank carries the head landing farther round the
    # rim. Keep the stairs away from its inspection nozzles.
    u=offset
    if offset:
        z=h+.28
        for j in range(4):
            a,b=offset*j/4,offset*(j+1)/4
            g.box(at((a+b)*.5,z-.094,.74),(b-a+.11,1.79,.188),'steel',
                  Matrix.Rotation(turn(.5*(a+b)),3,'Z'))
            g.beam(at(a,z-.17),at(a,z+1.13),.089,'steel')
            g.beam(at(a,z-.79,-.13),at(a,z-.18),.134,'steel')
            for dz in (.55,1.12):
                g.beam(at(a,z+dz),at(b,z+dz),.09,'plating' if dz<1 else 'ochre')
    for f in range(flights):
        n=round(steps*(f+1)/flights)-round(steps*f/flights)
        z=h+.28-pitch*round(steps*f/flights)
        # One end of each landing sits against the tank, the other end carries the stringer.
        length=1.68 if f else 1.38
        g.box(at(u+.5*length,z-.091,.74),(length+.06,1.86,.182),'steel',
              Matrix.Rotation(turn(u+.5*length),3,'Z'))
        for j in range(n):
            s=u+length+(j+.5)*stride
            g.box(at(s,z-(j+1)*pitch-.047,.935),(.318,1.34,.091),
                  'plating' if (j+13*f)%19==0 else 'cool',Matrix.Rotation(turn(s),3,'Z'))
        count=ceil(n/7)
        stations=[(u,z)]+[(u+length+n*stride*j/count,z-j*n*pitch/count) for j in range(count+1)]
        for j,(s,t) in enumerate(stations):
            g.beam(at(s,t-.14),at(s,t+1.14),.087,'steel')
            if t>.93:
                g.beam(at(s,t-.86,-.05),at(s,t-.13,1.53),.146,'steel')
                g.beam(at(s,t-.15,-.05),at(s,t-.15,1.54),.12,'steel')
            if not j: continue
            a,b=stations[j-1]
            for offset,w,col in ((-.076,.226,'steel'),(.55,.067,'plating'),(1.12,.095,'ochre')):
                g.beam(at(a,b+offset),at(s,t+offset),w,col)
            if j>1:
                g.beam(at(a,b-.08,.27),at(s,t-.08,.27),.20,'steel')
        u+=length+n*stride
    g.box(at(u,.089,.94),(1.15,1.76,.182),'graphite',Matrix.Rotation(turn(u),3,'Z'))

def gauge(g,R,h,t,idx):
    """Float gauge, index and return leg, clamped below the roof knuckle."""
    rot=Matrix.Rotation(t,3,'Z')
    def p(dx,d,z):
        return rot@Vector((dx,-R-d,z))
    top=h-.83
    g.box(p(0,.42,(top+1.)*.5),(.67,.19,top-1),'blue' if idx==4 else 'steel',rot)
    for j in range(2,int(top)):
        g.box(p(-.085,.53,j),(.47 if j%5==0 else .26,.05,.131),'bleached',rot)
    for j in range(2,int(h),4):
        g.box(p(.15,.25,j), (1.48,.69,.17),'steel',rot)
    g.box(p(.03,.61,h*.68),(.88,.128,.38),'ochre',rot)
    g.box(p(.03,.67,h*.68),(.92,.033,.11),'oxide',rot)
    corner_pipe(g,[p(.64,-.19,1.45),p(.64,.47,1.45),p(.64,.47,h+.97),
                   p(.64,-1.67,h+.97),p(.64,-1.67,h)],.147,'plating',.36,7)
    g.box(p(.28,.49,h+.9),(1.24,.87,.72),'cool',rot)
    g.box(p(.28,.49,h+1.28),(1.41,.94,.12),'steel',rot)

def shell_wash(g,idx,R,h):
    # Bands of worn paint follow individual courses. Runoff starts at a weld or a clip.
    rand=random.Random(SEED+idx*79)
    def point(t,z,extra):
        return ((R+extra)*sin(t),-(R+extra)*cos(t),z)
    for t in (-1.96,-1.21,-.59,-.24,.61,1.25):
        t+=rand.uniform(-.16,.16)
        z=h-3.12 if h>20 and rand.random()<.52 else h-.18
        if rand.random()<.17: continue
        g.beam(point(t,z-.39,-.03),point(t,z-.03,.24),.25,'steel')
        for k in range(rand.randint(3,6)):
            offset=t+rand.uniform(-.45,.45)/R
            width=rand.uniform(.044,.19)/R
            length=min(z-.77,9.7)*rand.uniform(.14,.71)
            vs=[]
            for v in (0,.09,.29,.52,.6,.84,1.):
                w=width*rand.uniform(.68,1.26)*(1.06-v)**.71
                offset+=rand.uniform(-.065,.065)/R
                vs.extend(point(offset+w*s,z-length*v,.011+.003*k) for s in (-1,1))
            g.add(vs,[(j,j+1,j+3,j+2) for j in range(0,12,2)],
                  'leach' if k else ('rust' if idx%3 else 'algae'))
    if idx in (4,8,11,12):
        # Rectangular brush-outs under the shell joint.
        t,z,width,height={4:(-.68,h*.57,3.82,1.4),8:(-.91,h-3.16,5.6,2.76),
                          11:(-.71,h*.57,4,2.02),12:(.53,h-.31,5.1,2.33)}[idx]
        for j in range(7):
            a=t+j/7*width/R
            b=a+width/(7*R)
            g.add([point(v,z-u,.044) for u in (height,0) for v in (a,b)],
                  [(0,1,3,2)],'touchup' if idx in (4,11) else 'plating')

def courses(g,idx,R,h,n):
    # Rolled and welded courses. Low contrast edge at the join. Each
    # tank has a few metres of open access either side of the ladder.
    count=6 if h>20 else 5 if h>14 else 4
    for j in range(1,count):
        z=h*j/count
        if abs(z-.57*h)<1.1 or (h>=20 and abs(z-h+3.2)<1.): continue
        g.post(0,0,z,z+.073,R+.033,'old_clad' if idx not in (6,8,10,12) else 'cool',n)
    # Perimeter walkway on the other side of the landing, ending at a vent.
    # The inner toe falls on the sloping cone and the outer clips take the rail.
    sign=-1 if idx%3 else 1
    run={4:1.79,5:1.5,6:1.07,7:2.27,8:2.18,9:1.88,10:1.16,11:2.39,12:2.92}[idx]
    segments=ceil(R*run/2.61)
    def arc(j,z):
        t=sign*(.10+run*j/segments)
        return (.987*R*sin(t),-.987*R*cos(t),h+z)
    for j in range(segments):
        g.beam(arc(j,.035),arc(j,1.26),.085,'plating')
        g.beam(arc(j,1.22),arc(j+1,1.22),.097,'ochre' if idx in (5,7,9) else 'steel')
        g.beam(arc(j,.13),arc(j+1,.13),.18,'steel')
        if idx in (7,8,11):
            g.beam(arc(j,.66),arc(j+1,.66),.067,'steel')
    g.beam(arc(segments,-.03),arc(segments,1.27),.084,'plating')
    if idx in (4,7,10,12):
        # Radial service gallery, stepping up onto the cover.
        crown=R*(.072 if idx in OLD_LIDS else .128)
        x=(.86 if idx in (7,4) else -.78)
        def tip(k,s,z):
            v=k/6
            return (s*.56+x*v,-R*(.93-.89*v),h+.29+v*crown+z)
        for j in range(6):
            g.beam(tip(j,0,0),tip(j+1,0,0),1.23,'steel',.154)
            for side in (-1,1):
                g.beam(tip(j,side,-.36),tip(j,side,1.04),.095,'steel')
                g.beam(tip(j,side,1.03),tip(j+1,side,1.03),.091,'steel')
        for side in (-1,1):
            g.beam(tip(6,side,-.48),tip(6,side,1.04),.089,'steel')

def sampling_stage(g,idx,R,h):
    # Short bracketed inspection balcony, firewater line and its overhanging vent.
    t={6:-1.59,8:-.69,11:-1.74}[idx]
    rot=Matrix.Rotation(t,3,'Z')
    p=lambda x,y,z: rot@Vector((x,-R-y,z))
    for x in (-2.31,0,2.31):
        g.beam(p(x,-.37,h-1.92),p(x,1.67,h-.31),.19,'steel')
        g.beam(p(x,-.37,h-.3),p(x,1.67,h-.31),.19,'steel')
        g.beam(p(x,1.56,h-.31),p(x,1.56,h+1.08),.086,'steel')
    g.box(p(0,.61,h-.16),(4.97,2.03,.239),'steel',rot)
    for z in (.5,1.04):
        g.box(p(0,1.57,h+z),(4.73,.104,.103),'ochre',rot)
        for x in (-2.31,2.31):
            g.box(p(x,.66,h+z),(.092,1.87,.096),'plating',rot)
            g.box(p(x,-.24,h+.45),(.091,.097,1.17),'steel',rot)
    corner_pipe(g,[p(-1.2,-.32,.92),p(-1.2,.61,.92),p(-1.2,.61,h+1.51),
                   p(-1.2,-2.29,h+1.51),p(-1.2,-2.29,h)],.23,
                'plating' if idx==11 else 'spall',.45,8)
    for z in range(2,int(h),4):
        g.box(p(-1.2,.29,z),(.71,1.28,.182),'steel',rot)
        g.tube(p(-1.2,.61,z+.11),p(-1.2,.61,z+.36),.367,'steel',8)
    g.tube(p(.58,-1.,h),p(.58,-1.,h+2.41),.318,'steel',9)
    g.tube(p(.58,-1.,h+2.28),p(.58,-1.,h+2.63),.49,'spall',9,.34)

def tank(a,x,r,R,h,idx,fluid,band):
    far=a!=20
    rot=(-24,-37,-5,17,13,-46,8,13,-4,-39,29,19,-32)[idx]
    g=Part('%s_%02d'%(fluid,idx),a,x,r,0,rot)
    n=36 if idx<4 else 64
    g.post(0,0,-.002,.52,R+.37,'graphite',n)
    enamel='bleached' if idx%4 else 'plating'
    # The forward group was recoated between surveys.
    enamel={5:'salt',6:'old_clad',8:'cool',9:'salt',10:'cool',
            11:'bleached',12:'old_clad'}.get(idx,enamel)
    g.post(0,0,.50,h,R,enamel,n)
    lid='spall' if idx in OLD_LIDS else 'alloy'
    if idx==8: lid='old_clad'
    if idx in (4,10): lid='salt'
    high=R*(.072 if idx in OLD_LIDS else .128)
    g.post(0,0,h-.04,h+high,R+.12,lid,n,.65)
    # Chime, fluid stripe, compression course and wind girders.
    for z,d,m in ((.53,.48,'cool'),(1.04,.28,band),(h*.57,.115,'plating'),(h-.21,.22,'steel')):
        g.post(0,0,z,z+d,R+.095,m,n)
    if h>=20:
        g.post(0,0,h-3.2,h-2.94,R+.19,'cool',n)
    g.post(0,0,h+high-.12,h+high+.66,.61,'steel')
    g.post(0,0,h+high+.62,h+high+.84,.83,'ivory')
    # Rim breather, relief vents and lightning conductors on the two tallest tanks.
    side=1 if idx%3 else -1
    for j in range(1+int(idx%2==1)):
        X=R*side*.48+1.52*side*j; Y=-R*.59
        g.post(X,Y,h,h+1.69,.38,'cool',8)
        g.post(X,Y,h+1.59,h+1.82,.57,'shade',8)
        g.post(X,Y,h+1.82,h+2.11,.64,lid,8,.32)
    if idx in (8,11,12):
        g.post(.56*R,.75*R,h,h+3.1,.09,'steel',6)
    tank_access(g,R,h,side,(idx%3!=0 or not far))
    if idx>=4:
        shell_wash(g,idx,R,h)
        courses(g,idx,R,h,n)
        if idx in (6,7,9,12): shell_stair(g,R,h,-1 if idx==7 else 1,8.4 if idx==12 else 0.)
        if idx in (4,11): gauge(g,R,h,-1.44 if idx==4 else -1.09,idx)
        if idx in (6,8,11): sampling_stage(g,idx,R,h)
        if idx in (5,8,9,10,11):
            # A second patch of protective paint around the shell foot.
            g.post(0,0,1.31,h*(.18 if idx!=10 else .35),R+.025,
                   'plating' if idx in (9,11) else 'blue',n)
    if not far:
        for phi in (1.02,2.29,4.09):
            g.beam((.62*sin(phi),.62*cos(phi),h+high),(R*sin(phi),R*cos(phi),h),.079,'plating')
        for t in [-.78,1.12]:
            p=Vector((sin(t),-cos(t),0))
            g.tube(p*(R-.15)+Vector((0,0,2.31)),p*(R+.48)+Vector((0,0,2.31)),.83,'steel',14)
            g.tube(p*(R+.48)+Vector((0,0,2.31)),p*(R+.61)+Vector((0,0,2.31)),.69,'spall',14)
    g.finish()

def farms():
    idx=0
    for a,(fluid,band,placements) in FARMS.items():
        for item in placements:
            tank(a,*item,idx,fluid,band)
            idx+=1
        g=Part('Catchment',a,0,461)
        # Set the crane in a recess OUTSIDE the containment wall.
        contour=[(-44,-38),(44,-38),(44,38),(-44,38)]
        if a==20: contour=[(-44,-38),(23,-38),(23,-5),(38,-5),(38,38),(-44,38)]
        for j,(x,y) in enumerate(contour):
            u,v=contour[j-1]
            g.beam((x,y,.819),(u,v,.819),.42,'cool',1.642)
            g.beam((x,y,1.67),(u,v,1.67),.56,'steel',.14)
        for i,(x,r,R,h) in enumerate(placements):
            y=r-461-R
            # Local block valves and short cross main to a deck penetration.
            corner_pipe(g,[(x,y+.3,2.35),(x,y-1.64,2.35),(x-4.3,y-1.64,2.35),
                           (x-4.3,y-1.64,-.002)],.285,band,.74,8)
            valve(g,x-2.04,y-1.64,2.35,band,False)
            g.post(x-4.3,y-1.64,-.002,.27,.54,'steel',8)
        for x in (-27,-18,3,6,12):
            g.post(x,-40,0,2.4,.45,band)
            g.post(x,-40,2.4,2.6,.65,'oxide')
            g.post(x,-40,.1,.55,.64,'steel')
        g.finish()

def stairs(g,x,y,n,near=False):
    """Two opposing flights per storey. The short side of each return opens into the house."""
    for s in (-1,1):
        for d in (-1,1):
            g.box((x+3*s,y+1.55*d,1.8*n),(.21,.21,3.6*n),'steel')
            g.box((x+3*s,y+1.55*d,.22),(.6,.6,.444),'graphite')
        for j in range(n):
            z=j*3.6
            g.beam((x+3*s,y-1.55,z+.12),(x+3*s,y+1.55,z+3.6),.114,'plating')
    g.box((x,y,n*3.6+.08),(6.42,3.49,.21),'steel')
    for j in range(n):
        z=3.6*j
        for s in (-1,1):
            level=z+2.7+s*.9
            g.box((x-2.38*s,y,level),(1.46,3.25,.22),'plating')
            # s=-1 ascends towards the outside, s=1 back to the door.
            for side in (-1,1):
                v=y+.74*s+.62*side
                g.beam((x+1.7*s,v,level-1.66),(x-1.7*s,v,level),.121,'steel',.21)
            v=y+1.39*s
            g.beam((x+1.7*s,v,level-.68),(x-1.7*s,v,level+1.11),.084,'ochre')
            g.box((x-2.39*s,v,level+1.09),(1.41,.092,.092),'ochre')
            g.box((x-1.71*s,v,level+.53),(.094,.09,1.11),'steel')
            g.box((x,v,level-.31),(.09,.09,1.11),'steel')
            if near:
                for t in range(10):
                    g.box((x+1.7*s*(.9-t*.2),y+.74*s,level-1.67+.18*t),(.35,1.34,.076),'cool')
            else:
                g.beam((x+1.7*s,y+.74*s,level-1.68),(x-1.7*s,y+.74*s,level),1.31,'steel',.17)

def comb(g,x,z):
    g.post(x,2,z,z+11,.23,'steel',8,.075)
    for j in range(4):
        g.box((x,2,z+6+j*1.34),(5-j*.78,.105,.12),'alloy')
    for side in (-1,1):
        g.beam((x,2,z+7),(x-4*side,2,z),.055,'graphite')
    for j in range(3):
        g.box((x,2,z+1+j*1.25),(1.21,1.31,.098),'cool')

def scanner(a,x,r,z):
    # A small X-band sweep on an isolated mast over the north end of the cabins.
    g=Part('Harbour_radar',a,x,r,z)
    g.post(0,0,0,3.5,.63,'steel',12,.39)
    g.post(0,0,3.4,4.13,.75,'bleached')
    g.post(0,0,4.12,4.39,.39,'graphite')
    for j in (-1,1): g.beam((0,0,2.52),(j*1.6,0,0),.26,'plating')
    g.finish()
    g=Part('Slotted_array',a,x,r,z+4.38)
    g.box((0,0,.31),(7.11,.53,.59),'plating')
    g.box((0,-.269,.33),(6.82,.063,.33),'shade')
    for j in (-1,1):
        g.box((3.47*j,0,.36),(.18,.56,.85),'bleached')
        g.box((3.07*j,0,.35),(.32,.55,.6),'oxide')
    g.box((0,.14,.38),(1.6,.56,.8),'bleached')
    obj=g.finish()
    for f in (-10,242):
        obj.rotation_euler.z=radians(18-a)+f*(tau/(base.FPS*RADAR_PERIOD))
        obj.keyframe_insert('rotation_euler',index=2,frame=f)
    ac=obj.animation_data.action
    ac.name=PREFIX+'Harbour_radar'
    for key in ac.fcurves[0].keyframe_points: key.interpolation='LINEAR'

def cabin_window(g,i,t,z,lit,mess,j):
    # Opaque reflective glazing or lit blind behind a shadow box and rain hood.
    # The cabin numbers high above the sea are only about six pixels wide.
    width=2.18 if mess else (1.15 if i==1 else 1.47)
    h=1.35 if mess else (1.44 if i==0 else 1.12)
    glass='EMIT_dayroom' if lit and (rng.random()>.58 or mess and j%3) else 'EMIT_recess'
    if not lit: glass=rng.choice(('window','window','ink','glass_green','glass_pale'))
    if mess and j in ((0,4,5,9) if i==5 else (1,2,6,9)):
        glass='EMIT_recess' if lit else glass
        h*=.72 if j%2 else .58
    g.box((t,-6.55,z),(width+.27,.22,h+.27),'shade')
    # Uncover only the lower part of the glass under half-drawn blinds.
    # A narrow opening still shows the lamp without forming a white square.
    cover={(5,2):.41,(5,6):.57,(6,6):.49,(6,7):.24}.get((i,j),0.) if mess else 0.
    g.box((t,-6.673,z-.5*h*cover),(width,.071,h*(1.-cover)),glass)
    g.box((t,-6.77,z+h*.5+.17),(width+.43,.56,.113),'cool')
    if mess or j%4==1:
        g.box((t+width*.11,-6.77,z),(.084,.113,h),'graphite')
    if rng.random() < (.66 if mess else .42):
        stop=rng.uniform(.17,.73)
        g.box((t,-6.745,z+h*(.5-stop/2)),(width,.061,h*stop),'spall' if lit else 'cool')
    if mess and lit:
        # A few louvers are drawn for the last of the sleeping watch.
        # The sources behind the diffusers stay on.
        stop={(5,1):.36,(5,5):.79,(5,9):.48,(6,2):.54,
              (6,4):.83,(6,7):.25,(6,10):.43}.get((i,j))
        if stop:
            shift=-1 if j%2 else 1
            g.box((t+shift*width*(1-stop)*.5,-6.875,z),(width*stop,.076,h+.028),'cool')
            g.box((t+shift*width*(.5-stop),-6.929,z),(.13,.137,h+.086),'steel')
    if not lit and (i,j) in CLOSED_BLINDS:
        g.box((t,-6.833,z),(width+.07,.094,h+.064),'cool' if i else 'plating')
        g.box((t,-6.91,z-.32),(width,.096,.06),'steel')
    if lit and j%3==1:
        g.box((t-width*.39,-6.77,z),(.22*width,.09,h),'steel')
    if not lit and j%5==3:
        g.box((t,-6.78,z-.177),(width,.19,.56),'plating',Matrix.Rotation(.4,3,'X'))

def undercroft(g,w,i):
    # Deep, braced maintenance floor. Infill plant vault stops short of the columns.
    for j in range(5):
        xx=(w-2)*(j/4-.5)
        for y in (-5,5):
            g.box((xx,y,1.8),(.71,.69,3.604),'graphite')
            g.box((xx,y,.24),(1.08,1.16,.484),'steel')
            g.beam((xx,y,1.86),(xx,y*1.33,3.48),.29,'steel')
        g.box((xx,0,3.13),(.41,13.45,.62),'steel')
        if j in (1,3):
            g.beam((xx,-5,.36),(xx+(w-2)/4,-5,3.45),.265,'cool')
            g.beam((xx,-5,3.45),(xx+(w-2)/4,-5,.36),.265,'cool')
    g.box((w*(-.1 if i%2 else .17),.91,1.67),(w*.52,8.26,3.344),'blue' if i%2 else 'steel')
    for j in range(3):
        g.tube((-w*.49,-5.16,2.26+j*.33),(w*.5,-5.16,2.26+j*.33),.148,
               ('steel','plating','spall')[j],7)
    for j in range(4):
        g.box((-w*.31+1.13*j,-3.37,1.4),(.83,.48,2.41),'graphite')
    # Bracketed rail along the low service run.
    g.box((0,-5.94,.51),(w-.76,2.17,.35),'steel')
    rail(g,0,-6.88,.674,w-1.1,'cool')

def galley(g,i,w,top):
    """A kitchen fan room, insulated supply riser and valanced sun hood."""
    for j in range(3):
        x=.133*w+1.41*j
        h=top+2.13+.33*(j==0)
        g.post(x,2.1,top+.19,h,.46,'plating',12)
        g.post(x,2.1,h-.22,h+.064,.54,'graphite',12)
        if j!=2: g.post(x,2.1,h+.052,h+.26,.61,'cool',12,.41)
    for z in (.49,.92,1.35):
        g.box((-.18*w,-2.89,top+z),(.33*w,.24,.21),'steel')
    for xx in (-.21*w,-.13*w):
        corner_pipe(g,[(xx,-2.64,top+.63),(xx,-4.72,top+.63),(xx,-4.72,top+2.18),
                       (xx,-1,top+2.18),(xx,-1,top+1.55)],.27,'cool',.51,9)
    g.box((-.18*w,.26,top+1.79),(.4*w,6.55,.21),'steel')
    if i==5:
        # Drop the hood over the closed end, support it from the windward mullions.
        g.box((-9.3,-7.66,6.89),(16.71,2.47,.14),'cool',Matrix.Rotation(.125,3,'X'))
        g.box((-9.3,-8.83,6.69),(16.89,.21,.33),'blue')
        for j in range(6):
            u=-15.666+2.846*j
            g.beam((u,-6.59,5.91),(u,-8.64,6.77),.113,'steel')
            g.box((u,-7.95,5.22),(.096,.106,2.89),'cool')
        # A bank of bottle gas cages under a recessed end.
        for j in range(4):
            xx=10.83+j*.86
            g.post(xx,-6.12,.67,2.55,.276,'oxide' if j==1 else 'cool')
            g.post(xx,-6.12,2.55,2.77,.276,'steel',10,.12)
        g.box((12.01,-6.41,1.96),(4.27,.13,.16),'steel')
    else:
        g.box((10.2,-7.36,6.76),(11,1.76,.21),'spall')
        for j in range(4):
            g.box((5.71+j*2.85,-7.91,5.29),(.12,.12,2.96),'steel')
    for z in (.52,1.29):
        g.box((.39*w,1.31,top+z),(4.36,3.38,.28),'plating')
    for j in range(7):
        g.box((.39*w-1.68+j*.57,1.31,top+.88),(.28,3.31,1.24),'steel')

def roofworks(g,i,w,top,mess):
    if i==0:
        # The replacement annex has been craned straight onto the roof bearers.
        g.box((3.68,1.2,top+1.98),(12,7.38,3.66),'blue')
        g.box((3.68,1.2,top+3.89),(12.56,8,.23),'plating')
        g.box((1.45,-2.58,top+2),(5.5,.22,2.1),'shade')
        for j in range(8):
            g.box((1.45,-2.77,top+1.12+.255*j),(5.44,.4,.116),'steel')
        for j in range(3):
            g.box((5.66+1.66*j,-2.65,top+1.99),(.15,.41,3.67),'cool')
        g.box((7.6,2.1,top+4.47),(2.92,2.1,1.03),'cool')
        for j in (0,1):
            g.box((6.92+j*1.4,2.1,top+5.26),(1.11,1.57,.67),'plating')
        rail(g,3.68,-2.63,top+4,12.2,'cool')
    elif i==1:
        g.box((5.3,0,top+1.55),(12,8,2.68),'plating')
        for j in range(3):
            g.box((2+j*3,-3.16,top+3.51),(2.43,1.65,1.36),'blue')
        for s in (-1,1):
            g.post(w*.33,-1.73*s,top+.23,top+5.12,.83,'steel',10)
            g.post(w*.33,-1.73*s,top+4.8,top+5.57,.92,'graphite',10)
    else:
        g.box((-w*.18,.26,top+.94),(w*.39,6.23,1.47),'plating' if i%2 else 'steel')
    for j in range(2 if mess or i==0 else 4):
        u=-(w*.43-j*1.96)
        h=top+(.91 if mess else 1.78)+rng.uniform(.08,.61)
        g.post(u,-3,top+.19,h,.51,'cool')
        g.post(u,-3,h-.18,h+.16,.68,'ink')
        g.post(u,-3,h+.16,h+.33,.8,'bleached',10,.59)
    if i in COMBS: comb(g,-w*.23,top+.2)

def block(i,a,x,r,n,k,awake,mess=False):
    g=Part('Mess' if mess else 'Quarters',a,x,r)
    w=k*(2.85 if mess else 4.1)+3.2
    top=n*3.6+3.6
    undercroft(g,w,i)
    g.box((0,0,top-n*1.8),(w,13,n*3.6),'cool' if mess or i==1 else 'bleached')
    for row in range(n+1):
        z=3.6*(row+1)
        g.box((0,0,z),(w+.74,14.25,.43),'steel' if row in (n,0) or i!=1 else 'plating')
        if row==n: continue
        for j in range(k):
            t=(j-(k-1)*.5)*(w-3.2)/k
            cabin_window(g,i,t,z+1.93,j+k*row in awake,mess,j+k*row)
        # A grille balcony on alternate levels.
        if row%2==i%2 or mess:
            g.box((0,-7.27,z),(w+.51,1.51,.234),'steel')
            rail(g,0,-7.96,z+.11,w,'ochre' if i%2 else 'plating')
        # End elevation. Insulated stacks with a duct chase and inspection doors.
        for s in (-1,1):
            xx=(.5*w+.15)*s
            g.box((xx,2,z+1.8),(.42,4.43,2.76),'graphite')
            for j in range(5):
                g.box((xx+.22*s,2,z+.62+j*.53),(.19,4.33,.21),'cool')
            g.box((xx,-3,z+1.31),(.51,1.52,2.27),'ink')
            g.box((xx+.08*s,-3,z+1.29),(.49,1.32,2.09),'ivory')
    for j in range(k+1):
        t=(j-k*.5)*(w-3.2)/k
        g.box((t,-6.53,top*.5+1.79),(.137,.19,top-3.6),'plating' if i!=1 else 'steel')
    for s in (-1,1):
        xx=(w*.5-.62)*s
        g.post(xx,-6.79,.25,top+.31,.234,'steel' if i!=1 else 'plating')
        for j in range(n):
            g.box((xx,-6.79,3.6*j+4.1),(.58,.58,.16),'cool')
        g.post(xx,-6.79,-.002,.5,.41,'steel')
        drip(g,xx,-6.502,top-.34,1.55,min(6.,top-4.2),'algae')
    if i in STAIR_BLOCKS: stairs(g,w*.5+3.58,-3,n+1,i in (0,1,5))
    else:
        # Mess on 100 faces onto the quay. A single long companionway reaches it.
        for s in (-1,1):
            y=-3.3+s*.75
            g.beam((w*.5,y,3.6),(w*.5+6.4,y,.16),.24,'steel')
            g.beam((w*.5,y,4.7),(w*.5+6.4,y,1.26),.089,'ochre')
        for j in range(19):
            g.box((w*.5+j*.348,-3.3,3.6-.189*j),(.38,1.57,.14),'cool')
    if i in SCAFFOLD: scaffold(g,-w*.25,-9.11,n+1)
    rail(g,0,-6.94,top+.22,w)
    roofworks(g,i,w,top,mess)
    if mess: galley(g,i,w,top)
    g.finish()
    if i==0: scanner(a,x+1.4,r+.43,top+3.996)

def generator(i,a,x,r):
    """Three 14.25 MW gas packages, each envelope 15.5 x 3 x 3 plus outside services."""
    g=Part('Turbine',a,x,r)
    body='cool' if i!=2 else 'bleached'
    g.box((0,0,1.499),(15.5,3,3),body)
    for side in (-1,1):
        g.box((0,1.52*side,.13),(15.64,.26,.264),'steel')
        g.box((0,1.52*side,2.93),(15.72,.15,.21),'graphite')
        for j in range(6):
            k=7.62-1.82*j
            g.box((k,1.54*side,1.6),(.115,.17,2.66),'plating')
        g.box((-4.39,1.53*side,1.55),(5,.1,2.22),'shade')
        for j in range(9):
            g.box((-4.39,side*1.62,.55+j*.255),(5,.24,.087),'plating')
        for j in (0,3):
            g.box((.35+j*1.82,1.55*side,1.48),(1.32,.151,2.36),'steel')
            g.box((.35+j*1.82,1.64*side,1.48),(1.19,.097,2.21),body)
            g.box((.35+j*1.82,1.71*side,2.04),(.72,.09,.37),'spall')
        corner_pipe(g,[(-7.29,side*2.1,.002),(-7.29,side*2.1,.75),(7.25,side*2.1,.75),
                       (7.25,side*2.1,.002)],.163,'steel',.57,7)
    g.box((-5.61,0,3.76),(3.8,2.92,1.58),'steel')
    for j in range(6):
        g.box((-5.51,0,3.13+.27*j),(3.64,3.11,.11),'plating')
    g.box((-5.61,0,4.59),(4.29,3.38,.23),'cool')
    g.box((4,0,3.51),(4.06,3.14,1.11),'cool')
    tip=7.63 if i!=2 else 6.86
    g.post(4.69,0,3.96,tip,.73,'steel',12)
    for z,col in ((4.24,'spall'),(5.99,'plating'),(tip-.17,'graphite')):
        g.post(4.69,0,z,z+.21,.89,col,12)
    g.post(4.69,0,tip,tip+.49,.72,'shade',12)
    if i==2: g.post(4.69,0,tip+.54,tip+.73,.83,'plating',12,.59)
    g.finish()

def desal(a,x,r):
    """Twin banks of pressure vessels. The western one is glimpsed through the loading bay."""
    g=Part('Osmosis',a,x,r)
    for j in range(3):
        y=3.3*j
        for k in range(6):
            z=1.01+k*1.33
            g.tube((-14,y,z),(14,y,z),.479,'alloy' if (k+j)%4==0 else 'plating',10)
            for s in (-1,1):
                g.tube((s*13.58,y,z),(s*14.29,y,z),.53,'steel',10)
                g.tube((s*14.23,y,z),(s*14.49,y,z),.39,'cool',10)
                g.tube((s*14.36,y,z),(s*15,y,z),.17,'steel',7)
        for s in (-1,1):
            g.post(15*s,y,.11,8.09,.27,'steel' if j else 'blue')
            g.post(15*s,y,-.002,.24,.46,'graphite')
            g.post(15*s,y,8,8.21,.37,'plating')
            for b in (1.32,4.72,7.85):
                g.post(15*s,y,b,b+.19,.37,'spall')
    for u in range(-12,13,6):
        for v in (-1,1.65,5.0,7.61):
            g.box((u,v,4.247),(.36,.39,8.498),'steel')
            g.box((u,v,.19),(.76,.71,.384),'graphite')
        for k in range(7): g.box((u,3.3,.41+k*1.33),(.36,9.22,.22),'steel')
        if -12<u<=12:
            diag=-1 if u%12 else 1
            g.beam((u,-1,4.2+3.9*diag),(u-6,-1,4.2-3.9*diag),.19,'cool')
    # Fabricated header. Offset downcomers leave open light between the bends.
    for s in (-1,1):
        for k in range(3):
            u=s*(16.6+k*1.39)
            h=10.24+k*.96
            y=k*3.3
            corner_pipe(g,[(u,y,-.002),(u,y,h),(15*s,y,h),(15*s,y,7.71)],.24,
                        ('spall','plating','cool')[k],.64,9)
            for z in (.36,2.91,h-1.62):
                g.post(u,y,z,z+.19,.33,'steel',8)
            g.post(u,y,-.002,.33,.47,'graphite')
            g.box(((u+15*s)*.5,y,6.24),(abs(u-15*s),.29,.24),'steel')
    g.box((0,-1.23,8.51),(28.64,2.05,.31),'graphite')
    rail(g,0,-2.19,8.66,28.44,'ochre')
    for j in (-1,1):
        g.box((12.91+j*.58,-2.46,4.88),(.09,.11,9.76),'plating')
    for k in range(22): g.box((12.91,-2.46,.45+.41*k),(1.27,.11,.09),'plating')
    g.box((1.7,1.41,9.09),(12.66,3.62,1.28),'cool')
    for j in range(3):
        g.box((-3.2+j*3.66,1.41,9.89),(2.56,2.91,.43),'blue')
    g.finish()

def pipeway(a,x,r,w,h):
    g=Part('Transfer',a,x,r)
    k=ceil(w/8)
    # Chevrons only over the fixed piers. Keep the middle of the rack open.
    for j in range(k+1):
        t=(j/k-.5)*w
        for side in (-1,1):
            g.box((t,side*1.8,h*.5),(.33,.33,h+.004))
            g.box((t,side*1.8,.22),(.79,.79,.444),'graphite')
            g.beam((t,side*1.8,h-1.33),(t,side*.66,h),.198,'cool')
            if j in (0,k-1):
                g.beam((t,side*1.8,0.39),(t+w/k,side*1.8,h),.208,'steel')
                g.beam((t,side*1.8,h),(t+w/k,side*1.8,.39),.208,'steel')
        g.box((t,0,h),(.44,4.2,.34))
        if j<k: g.box((t+w/k*.5,0,h-.57),(w/k,3.93,.113),'steel')
    for sy in (-1,1):
        g.box((0,sy*1.79,h-.18),(w,.28,.49),'steel')
        g.box((0,sy*1.79,h-.96),(w,.16,.18),'plating')
    for j in range(4):
        y=-1.32+j*.84
        radius=(.36,.32,.35,.27)[j]
        col=('spall' if a in (20,100,300) else 'cool','alloy','blue','oxide')[j]
        height=h+.17+radius
        # Pipe ends turn through the deck, no unsupported open ends.
        points=[(-w*.5-1.26,y,-.002),(-w*.5-1.26,y,height)]
        if a in (20,100,120,300) and j in (0,1):
            m=w*.17+.42*j
            points.extend([(m-2.5,y,height),(m-2.5,y,height+1.55),
                           (m+1.88,y,height+1.55),(m+1.88,y,height)])
        points.extend([(w*.5+1.31,y,height),(w*.5+1.31,y,-.002)])
        corner_pipe(g,points,radius,col,.96,7)
        for sign in (-1,1):
            g.post((w*.5+1.29)*sign,y,-.002,.36,radius+.122,'steel',7)
        if j==0:
            for u in range(k):
                t=w*(u/k-.5)+1.26
                g.tube((t,y,height),(t+.22,y,height),radius+.11,'graphite',8)
            if a!=80: valve(g,-w*.27,y,height,'steel',False)
    g.finish()

def tracking_services(g):
    # Off-axis elevation drives, fixed servicing platform and cooling hoses.
    for sign in (-1,1):
        g.tube((7.97*sign,0,15.1),(8.44*sign,0,15.1),1.18,'cool',14)
        for k in range(6):
            t=tau*k/6
            g.tube((8.35*sign,.87*sin(t),15.1+.87*cos(t)),
                    (8.62*sign,.87*sin(t),15.1+.87*cos(t)),.11,'graphite',6)
        g.beam((6.15*sign,-1.04,8.67),(7.43*sign,-1.22,14.73),.23,'spall')
        g.beam((6.06*sign,-1.06,8.42),(7.12*sign,-1.18,11.51),.51,'steel')
        for j in range(2):
            start=Vector((sign*(5.75+j*.44),-.63,8.32))
            end=Vector((sign*(3.06+j*.28),-1.43,4.32))
            points=[start.lerp(end,t/20)+Vector((sign*(1.6+j*.35),-.5,-1.41))*sin(t*pi/20)
                    for t in range(21)]
            sweep(g,points,.109,'graphite',6)
    g.box((-2.32,-4.45,5.37),(3.26,1.32,1.39),'blue')
    g.box((-2.32,-4.45,6.14),(3.56,1.41,.15),'cool')
    for j in range(4):
        g.box((-2.32,-5.15,5.16+.21*j),(2.65,.13,.089),'plating')
    # Cooling skid sits clear of the nearby stair and remains well below the bowl.
    g.box((-8.17,-3,.39),(5.84,6.88,.784),'graphite')
    g.box((-8.17,-3,2.36),(5.45,6.49,3.15),'cool')
    g.box((-8.17,-3,4.01),(5.72,6.82,.24),'plating')
    for k in range(8):
        g.box((-8.17,-6.38,1.22+.324*k),(4.56,.32,.171),'steel')
    for j in range(2):
        g.post(-8.24,-4.31+2.62*j,4.11,4.52,1.12,'shade',14)
        g.post(-8.24,-4.31+2.62*j,4.48,4.64,1.18,'plating',14)
        corner_pipe(g,[(-6.41,.14,3-j*.7),(-6.41,1.88+j*.91,3-j*.7),
                       (-4.3,1.88+j*.91,3-j*.7),(-2,1.3,3-j*.7)],
                    .24,'blue' if j else 'steel',.59,8)

def dish():
    """Zenith tracker. Segmented optical surface, passive baffle and open triangulated back."""
    a,x,r=OPTICAL
    g=Part('Adaptive_optics',a,x,r,0,21)
    g.post(0,0,-.002,.67,5.12,'steel',24)
    g.post(0,0,.67,4.65,4.53,'cool',24,3.87)
    g.post(0,0,4.62,5.42,4.25,'graphite',24)
    g.post(0,0,5.4,6.19,4.49,'plating',24)
    for s in (-1,1):
        g.beam((s*2.67,0,5.9),(s*7.4,0,8.71),1.65,'plating',3.15)
        g.beam((s*5.62,0,7.95),(s*7.6,0,15.22),1.83,'steel',1.38)
        g.beam((s*7.33,0,8.47),(s*7.96,0,15.16),1.27,'plating',1.07)
        g.tube((s*6.32,0,15.1),(s*8.79,0,15.1),.92,'steel',16)
        g.tube((s*8.75,0,15.1),(s*9.12,0,15.1),.72,'spall',16)
        g.box((s*6.9,-1.67,9.23),(1.54,.88,1.93),'cool')
    g.post(0,0,10.68,13.1,1.86,'graphite',16)
    # Back cone and rolled lip have no cap across the aperture.
    vs=[]
    for R,z in ((1.7,12.35),(2.82,13.11),(4.42,13.89),(6.47,14.94),(6.49,15.55),(6.41,15.55)):
        vs.extend((R*cos(tau*j/48),R*sin(tau*j/48),z) for j in range(48))
    fs=[(a*48+j,a*48+(j+1)%48,(a+1)*48+(j+1)%48,(a+1)*48+j) for a in range(5) for j in range(48)]
    g.add(vs,fs,'steel',144)
    ring(g,(0,0,15.44),6.45,.092,'plating','Z',48)
    # Individual gores across four concentric rings. Breaks at the segment boundaries.
    g.post(0,0,13.04,13.22,.67,'ink',16)
    for j in range(4):
        for k in range(24):
            phi=tau*k/24
            vs=[]
            for R in (.68+j*1.448,2.106+j*1.448):
                for t in (phi+.002,phi+tau/48,phi+tau/24-.002):
                    vs.append((R*cos(t),R*sin(t),13.22+.056*R**2))
            g.add(vs,[(0,3,4,1),(1,4,5,2)],'silver' if (j+k)%7 else 'alloy')
    for k in range(16):
        t=tau*k/16
        def radial(R,z,angle=t): return (R*cos(angle),R*sin(angle),z)
        g.beam(radial(1.68,10.94),radial(6.47,15.03),.105,'steel')
        g.beam(radial(1.68,10.94),radial(4.32,13.87,t+tau/16),.091,'plating')
    # Vertical beam expander, fine focus struts and an access stage low on the driven bearing.
    for k in range(3):
        t=tau*k/3+.65
        for shift in (-.21,.21):
            g.beam((5.95*cos(t+shift),5.95*sin(t+shift),15.18),(0,0,19.43),.099,'steel')
    g.post(0,0,19.05,19.95,.73,'graphite',12,.56)
    g.post(0,0,19.92,20.28,.57,'plating',12)
    g.box((0,-4.48,4.55),(8.62,1.84,.27),'steel')
    rail(g,0,-5.34,4.68,8.62,'plating')
    for j in (-1,1):
        g.beam((3.44*j,-5.06,4.47),(2.41*j,-2.2,1.18),.21,'steel')
        g.box((3.32+.49*j,-5.32,2.34),(.13,.13,4.68),'plating')
    for j in range(12):
        g.box((3.32,-5.32,.36+j*.37),(1.11,.108,.11),'plating')
    tracking_services(g)
    g.finish()

def lamp(g,x,y,z):
    g.post(x,y,z,z+.39,.24,'graphite')
    g.post(x,y,z+.39,z+.87,.244,'EMIT_crane')
    g.post(x,y,z+.87,z+.97,.267,'graphite')

def hoist(i,a,x,r,yaw,w,h,length):
    # The rope set is a pendulum about the nose sheave. Sample through both handles.
    g=Part('Unloaded_block',a,x+w*cos(radians(yaw)),r+w*sin(radians(yaw)),h,yaw)
    for side in (-1,1):
        g.beam((0,side*.43,0),(0,side*.29,-length),.081,'graphite')
        g.box((0,side*.26,-length),(.82,.22,1.19),'ochre')
        g.tube((0,.28*side,-length),(0,.42*side,-length),.235,'steel',10)
    g.box((0,0,-length-.46),(.71,.66,.59),'ink')
    g.box((0,0,-length-.89),(.29,.27,.44),'steel')
    pts=[(-.29*cos(t*pi*1.38/12)+.29,0,-length-1.11-.34*sin(t*pi*1.38/12)) for t in range(12)]
    sweep(g,pts,.103,'graphite',6)
    obj=g.finish()
    # Small bias to leeward. A longer fall takes longer to turn round.
    theta=radians(base.WIND_AZ-a+yaw)
    for f in range(-18,246,5):
        t=f/base.FPS
        phase=t*sqrt(9.81/length)+i*1.87
        obj.rotation_euler.x=.013*cos(theta)+.027*sin(phase)+.004*sin(2.13*phase+.8)
        obj.rotation_euler.y=-.013*sin(theta)+.024*cos(phase*.99+1.24)+.006*sin(1.63*phase)
        for ax in range(2): obj.keyframe_insert('rotation_euler',index=ax,frame=f)
    obj.animation_data.action.name=PREFIX+'Pendulum_%03d'%a

def crane_walk(g,start,end):
    """Hinged service walk between the stair return and the fixed ring of a crane."""
    A=Vector(start); B=Vector(end)
    v=(B-A).normalized()
    u=Vector((v.y,-v.x,0)).normalized()
    up=Vector((0,0,1))
    n=ceil((B-A).length/2.13)
    g.beam(A-up*.09,B-up*.09,1.98,'steel',.215)
    for s in (-1,1):
        a=A+u*(.94*s)
        b=B+u*(.94*s)
        for z,w,m in ((-.93,.14,'steel'),(-.22,.22,'cool'),(.14,.18,'cool'),(.61,.071,'plating'),(1.18,.083,'ochre')):
            g.beam(a+up*z,b+up*z,.122,m,w)
        for j in range(n+1):
            p=a.lerp(b,j/n)
            g.beam(p-up*.91,p+up*1.19,.112,'steel')
            if j<n:
                g.beam(p-up*.94,a.lerp(b,(j+.5)/n)-up*.22,.112,'plating')
                g.beam(a.lerp(b,(j+.5)/n)-up*.22,a.lerp(b,(j+1)/n)-up*.94,.112,'plating')
    for k in (-1,1):
        a=A+u*.33*k-.54*up
        b=B+u*.33*k-.54*up
        sweep(g,[a.lerp(b,t/24)-up*(.36+.08*k)*abs(sin(2*pi*t/24)) for t in range(25)],.12,'graphite',6)

def machinery(g,x,y,w,d,h,style):
    # Open power and pump skids, boxed only where switchgear needs shelter.
    for s in (-1,1):
        for t in (-1,0,1):
            xx=x+t*(w-.34)*.5; yy=y+s*(d-.34)*.5
            g.box((xx,yy,h*.5),(.34,.39,h),'steel')
            g.box((xx,yy,.26),(.73,.79,.524),'graphite')
            g.beam((xx,yy,h-2.1),(xx,yy+.31*d*(-s),h),.23,'cool')
        g.box((x,y+d*.49*s,h-1.03),(w,.244,.25),'graphite')
        for j in range(6):
            g.beam((x-w*.49+j*w*.163,y+.49*d*s,h-1.04),
                   (x-w*.49+(j+.49)*w*.163,y+.49*d*s,h-.22),.131,'cool')
            g.beam((x-w*.49+(j+.49)*w*.163,y+.49*d*s,h-.22),
                   (x-w*.49+(j+1)*w*.163,y+.49*d*s,h-1.04),.131,'cool')
    g.box((x,y,h),(w+.82,d+.69,.36),'plating')
    g.box((x+w*.23,y,h*.35),(w*.39,d*.72,h*.7),style)
    for j in range(7):
        g.box((x+.23*w,y-.37*d,1+.51*j),(w*.36,.41,.22),'steel')
    # Air bottles and the service tray below the mezzanine.
    for j in range(3):
        xx=x-w*.37+j*w*.107
        g.post(xx,y,-.002,.31,.91,'graphite',10)
        g.post(xx,y,.3,h*.71,.671,'cool' if j!=1 else 'spall',12)
        g.post(xx,y,h*.71,h*.76,.671,'steel',12,.34)
        g.post(xx,y,h*.76,h*.79,.37,'plating',12)
        corner_pipe(g,[(xx,y,h*.76),(xx,y,h*.863),(xx,y-2.01,h*.863),(xx,y-2.01,-.002)],.17,'blue',.46,7)
    for j in range(3):
        q=y-.45*d
        z=1.55+j*.521
        g.tube((x-w*.47,q,z),(x+w*.47,q,z),.19,'oxide' if j==0 else 'cool')
    rail(g,x,y-d*.49,h+.18,w,'plating')
    for s in (-1,1):
        g.box((x+.5*w+.27,y+.57*s,h*.5+.63),(.109,.094,h+1.26),'steel')
    for j in range(ceil(h/.41)):
        g.box((x+.5*w+.27,y,.33+j*.405),(.093,1.26,.113),'plating')

def service():
    g=Part('Crane_access',100,0,base.RING_R)
    # At 100 the workshop sits behind the walk and preserves the open view under it.
    crane_walk(g,(8.4,4.83,14.45),(19.74,15.38,14.94))
    machinery(g,21,1,17.44,9.74,7.14,'blue')
    # Service bench and freestanding separators clear the column.
    g.box((23.6,1.2,8.69),(7.6,5.9,2.81),'cool')
    g.box((23.6,1.2,10.16),(8.21,6.12,.17),'steel')
    for j in range(3):
        g.box((21.11+2.38*j,-1.81,8.77),(2.16,.42,1.69),'graphite')
        g.post(15.42+j*1.79,.9,7.26,10.15,.72,'spall' if j!=1 else 'steel',10)
        g.post(15.42+j*1.79,.9,10.15,10.62,.74,'cool',10,.33)
    g.finish()
    g=Part('Crane_access',120,0,base.RING_R)
    crane_walk(g,(-36.23,-21.43,10.96),(-28.7,.93,10.8))
    # The end returns onto a service landing carried by the corner columns.
    g.box((-27.58,1.22,10.68),(4.88,2.28,.29),'steel')
    g.box((-27.38,2.36,12.1),(1.4,.31,2.29),'shade')
    g.box((-27.38,2.19,12.1),(1.18,.13,2.16),'cool')
    g.beam((-26.12,2.44,8.48),(-26.12,.36,10.61),.139,'plating')
    machinery(g,-22.2,-10.83,15.6,11.2,7.11,'plating')
    # Port side workshop, corrugated weather hood. Keep the pump-room walkway clear.
    g.box((-21.24,-10.87,9.62),(9.71,8.44,4.88),'blue')
    g.box((-21.24,-10.87,12.11),(10.29,9.38,.36),'cool')
    for j in range(11):
        g.box((-25.49+j*.86,-15.12,9.62),(.17,.29,4.88),'steel')
    for j in range(2):
        xx=-19.1+j*1.84
        g.post(xx,-11,12.28,14.17,.69,'cool',12)
        g.post(xx,-11,14.17,14.76,.68,'ink',12)
        g.post(xx,-11,14.76,14.98,.91,'plating',12,.71)
    g.finish()

def pedestal(g,p,i,col):
    g.post(0,0,-.002,.53,3.3,'graphite',20)
    g.post(0,0,.5,2.92,2.77,'steel',18,2.25)
    g.post(0,0,2.9,p-.43,2.26,col,18,1.88)
    for j in range(9):
        t=tau*j/9
        g.beam((3.1*cos(t),3.1*sin(t),.48),(2.08*cos(t),2.08*sin(t),3.58),.27,'steel',.49)
    # Service balcony with knee struts, slew race and cat ladder.
    g.post(0,0,p-4.41,p-4.04,3.31,'steel',16)
    for j in range(10):
        t=tau*j/10
        xx,yy=3.16*cos(t),3.16*sin(t)
        g.beam((xx,yy,p-4.21),(xx*.57,yy*.57,p-5.86),.158,'cool')
        g.box((xx,yy,p-3.51),(.09,.09,1.14),'plating')
        g.beam((xx,yy,p-2.99),(3.16*cos(t+tau/10),3.16*sin(t+tau/10),p-2.99),.101,'ochre')
    for j in (-1,1):
        g.box((j*.47,-2.47,(p-2.96)*.5),(.09,.13,p-2.96),'cool')
    for j in range(int((p-4.5)/.49)):
        g.box((0,-2.47,.57+j*.49),(1.1,.12,.085),'plating')
    for z,r,m in ((p-2.63,2.28,'steel'),(p-2.11,2.74,'graphite'),(p-1.59,2.63,'plating')):
        g.post(0,0,z,z+.53,r,m,16)
    for side in (-1,1):
        g.box((-.93,1.75*side,p-.69),(10.3,.57,.98),col)
        g.beam((-4.8,1.75*side,p-.81),(-1,1.48*side,p-1.94),.32,'steel')
    g.box((-.94,0,p-.19),(10.62,6.68,.49),'steel')
    g.box((-3.65,0,p+1.68),(4.64,5.42,3.27),col)
    g.box((-3.65,0,p+3.37),(4.97,5.68,.23),'cool')
    g.box((-5.65,0,p+1.06),(1.56,5.72,2.15),'graphite')
    for s in (-1,1):
        z=p+1.89
        # One replaced louver, the rest are chalked on the sun side.
        g.box((-3.16,2.75*s,z),(3.39,.13,1.96),'shade')
        for j in range(6): g.box((-3.21,2.85*s,z-.74+j*.3),(3.22,.17,.12),'cool' if j==5 else col)
        patch='bleached' if i==2 else 'spall'
        g.box((-4.83,2.86*s,z),(.41,.17,2.82),patch if (i,s) in FADED_PANELS else col)
    # Cab hung on the port side, away from the heel pin.
    y=-2.69 if i in (1,2) else 2.69
    g.box((1.69,y,p+.71),(3.31,2.08,1.53),col)
    g.box((1.92,y,p+2.18),(3.53,2.11,1.54),'window')
    g.box((1.97,y,p+3.02),(4.03,2.51,.23),'bleached')
    for x in (.21,2.28,3.57):
        g.box((x,y,p+2.21),(.129,2.21,1.52),col)
    for j in range(2):
        g.tube((-.48, -1.4,p+1.23+j*1.38),(-.48,1.4,p+1.23+j*1.38),.63,'graphite',12)
    rail(g,-3.54,-3.25,p+.05,4.8,'ochre')
    g.box((2.4,0,p+.68),(2.21,3.13,1.29),col)
    g.tube((2.7,-1.77,p+1.13),(2.7,1.77,p+1.13),.51,'steel',12)

def crane(i,a,x,r,yaw,p,h,w,twin):
    g=Part('Service',a,x,r,0,yaw)
    col=('ochre','oxide','spall','ochre')[i]
    pedestal(g,p,i,col)
    A=Vector((2.7,0,p+1.13))
    B=Vector((w,0,h))
    v=(B-A).normalized()
    up=Vector((-v.z,0,v.x))
    lateral=Vector((0,1,0))
    truss='steel' if i in (0,2) else 'oxide'
    # Folded heel, nearly parallel chords, narrowed head. All four faces braced.
    count=round((B-A).length/2.44)
    def node(j,k):
        s,t=((-1,-1),(1,-1),(1,1),(-1,1))[k%4]
        u=j/count
        f=min(.44+j*.39,1.08-.28*u,.34+(count-j)*.32)
        return A.lerp(B,u)+(1.26*lateral*s+1.41*up*t)*f
    for j in range(count):
        bay=col if j<2 or j>=count-2 else truss
        for k in range(4):
            g.beam(node(j,k),node(j+1,k),.175,bay)
            g.beam(node(j,k),node(j+1,k+(-1)**j),.104,bay)
            if not j%3: g.beam(node(j,k),node(j,k+1),.13,bay)
    for side in (-1,1):
        top=(-2.67,.81*side,p+11.35)
        g.beam((-5.61,2.26*side,p+3),top,.26,'graphite')
        g.beam((1.03,1.67*side,p+.45),top,.39,col)
        g.beam((-2.67,.81*side,p+11.35),(1.03,-1.67*side,p+.45),.145,'steel')
        g.beam(top,(w,.44*side,h+.26),.084,'graphite')
        g.beam(top,(-.63,.9*side,p+2.44),.083,'steel')
        g.beam((-1.18,.75*side,p+2.19),node(2,2 if side==1 else 3),.079,'ink')
        g.beam(node(2,2 if side==1 else 3),(w,.57*side,h),.068,'steel')
    g.box((-2.67,0,p+11.35),(1.26,2.47,.89),col)
    g.tube((w,-1.03,h),(w,1.03,h),.78,'graphite',12)
    for s in (-1,1):
        g.box((w,s*.87,h),(1.45,.31,1.75),col)
        g.tube((w,s*.99,h),(w,s*1.14,h),.38,'spall',8)
    g.box((w,0,h+.81),(1.28,1.91,.24),'steel')
    lamp(g,w,0,h+.93)
    if twin: lamp(g,-2.67,0,p+11.77)
    g.finish()
    hoist(i,a,x,r,yaw,w,h,HOOK_DROPS[i])

def capsule_shell(g,sections,z,style):
    # Longitudinal stations, each a chine and a domed deckhouse crown.
    shape=((0,-1),(.61,-.85),(.93,-.4),(1,0),(.89,.58),(.58,.91),(0,1),
           (-.58,.91),(-.89,.58),(-1,0),(-.93,-.4),(-.61,-.85))
    vs=[]; fs=[]
    for x,b,d,h,sheer in sections:
        vs.extend((x,y*b,z+sheer+v*(h if v>0 else d)) for y,v in shape)
    n=len(shape)
    for j in range(len(sections)-1):
        for k in range(n):
            a=j*n+k
            b=j*n+(k+1)%n
            fs.append((a,b,b+n,a+n))
    fs+=[tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))]
    g.add(vs,fs,style,len(fs)-2)

def lifeboat(i,a,x,r):
    g=Part('Capsule',a,x,r)
    z=3.42
    cabin='float' if i!=1 else 'oxide'
    # Stowed against rubber chocks and held on quick-release falls.
    g.box((0,2.83,.28),(10.6,1.84,.564),'steel')
    for s in (-1,1):
        k=3.22*s
        g.box((k,2.57,1.17),(.86,2.2,1.54),'cool')
        g.box((k,2.73,2.46),(.57,1.04,3.47),'plating')
        g.beam((k,2.84,1.81),(k,3.48,6.53),.46,'plating',.51)
        g.beam((k,3.48,6.53),(k,.2,7.8),.51,'plating',.41)
        g.beam((k,.2,7.8),(k,0,7.41),.37,'spall')
        g.beam((k,2.71,3.26),(k,1.07,7.31),.24,'steel')
        g.tube((k-.36,0,7.48),(k+.36,0,7.48),.32,'graphite',9)
        g.box((k,0,5.56),(.27,.32,.51),'steel')
        for b in (-1,1):
            g.beam((k+.2*b,0,7.4),(k+.08*b,0,5.65),.071,'shade')
            g.beam((k+.08*b,0,5.52),(k,.83*b,4.16),.089,'graphite')
        g.beam((k,2.56,1.41),(k,-.57,1.93),.39,'steel')
        g.box((k,0,1.91),(.63,1.47,.53),'graphite')
    sections=[(-5.27,.35,.38,.38,.32),(-4.5,1.12,.88,.88,.19),
              (-3.49,1.49,1.32,1.26,0),(-2.11,1.64,1.38,1.36,0),
              (2.27,1.64,1.38,1.36,0),(3.69,1.47,1.24,1.21,0),
              (4.52,1.12,.92,.91,.14),(5.24,.72,.65,.66,.18)]
    capsule_shell(g,sections,z,cabin)
    for s in (-1,1):
        sweep(g,[(xx,s*b,z+delta) for xx,b,_,_,delta in sections],.113,'graphite',6)
        for j in (-2,-1,0,1,2):
            g.box((1.19*j,s*1.43,z+.58),(.61,.156,.27),'ink' if j else 'spall')
            g.box((1.19*j,s*1.43,z+.77),(.62,.12,.063),'bleached')
        g.box((-3.7,s*1.24,z-.37),(.54,.41,.22),'bleached')
    g.box((1.26,0,z+1.47),(2.03,2.05,.87),'float')
    g.box((1.26,0,z+1.65),(2.08,2.11,.42),'window')
    g.box((1.26,0,z+1.96),(2.27,2.21,.18),'oxide')
    g.post(-1.29,0,z+1.23,z+1.52,.73,'spall')
    g.post(-1.29,0,z+1.5,z+1.68,.66,'float')
    rail(g,0,3.46,.56,9.52,'cool')
    g.finish()

def hatch(i,a,x,r):
    g=Part('Hatch',a,x,r)
    # Watertight coaming with drainage gap and dogged steel cover.
    h=[.82,1.02,1.41,1.41,.88,1,.77,.79][i]
    g.box((0,0,.105),(5.54,3.93,.214),'steel')
    g.box((0,0,h*.5),(5,3.3,h),'blue' if i in (0,2,3,7) else 'graphite')
    g.box((0,0,h-.08),(5.19,3.52,.14),'ink')
    g.box((0,0,h+.114),(5.32,3.63,.216),'plating' if i in (0,1,3,4) else 'cool')
    for j in range(5):
        xx=j-2
        g.box((xx,0,h+.29),(.156,3.33,.17),'cool')
        for side in (-1,1):
            g.beam((xx,1.66*side,h-.13),(xx,1.84*side,.2),.13,'steel')
            if j%2: continue
            g.tube((xx-.28,side*1.83,h-.013),(xx+.28,side*1.83,h-.013),.098,'alloy')
            g.box((xx,side*1.81,h-.18),(.25,.123,.31),'spall')
    for s in (-1,1):
        g.box((s*2.51,0,h*.53),(.19,.87,.244),'cool')
        g.box((s*2.32,0,h+.31),(.132,.89,.16),'ochre')
    if i in (0,2,4):
        for s in (-1,1):
            g.post(2.95,s,.001,h+.74,.079,'plating')
            g.post(2.95,s,-.002,.13,.21,'steel')
        for ht in (h+.33,h+.74):
            g.tube((2.95,-1,ht),(2.95,1,ht),.061,'ochre')
    g.finish()

def corner_pipe(g,points,R,mat='steel',bend=.51,n=10):
    """Round the corners of a welded pipe run with circular elbows."""
    pts=list(map(Vector,points)); out=[pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        ba,bc=a-b,c-b
        rad=min(bend,.49*ba.length,.49*bc.length)
        ba.normalize(); bc.normalize()
        for j in range(5):
            t=pi*j/8
            out.append(b+(ba*(1-sin(t))+bc*(1-cos(t)))*rad)
    sweep(g,out+[pts[-1]],R,mat,n)

def valve(g,x,y,z,m='oxide',detail=True):
    # Rising stem valve on a horizontal main.
    g.tube((x-.44,y,z),(x+.44,y,z),.369,'steel',10)
    g.post(x,y,z,z+.48,.29,'cool')
    g.post(x,y,z+.46,z+.59,.42,'rust' if m=='oxide' else 'plating')
    g.post(x,y,z+.59,z+1.1,.11,'alloy')
    if detail:
        for j in (-1,1):
            g.beam((x+j*.27,y,z+.55),(x+j*.12,y,z+.93),.091,'steel')
            g.tube((x+.55*j,y,z),(x+.67*j,y,z),.393,'spall',10)
        ring(g,(x,y,z+1.11),.44,.063,m,n=14,m=5)
        for t in range(3):
            phi=t*tau/3
            g.beam((x,y,z+1.09),(x+.44*cos(phi),y+.44*sin(phi),z+1.1),.078,m)
    else:
        g.post(x,y,z+1.07,z+1.19,.48,m,10)

def monitor(g,x,y,i):
    # Water cannon stowed, turret and geared elevation drive.
    g.post(x,y,-.002,.27,.83,'steel',12)
    g.post(x,y,.27,1.33,.52,'oxide',12,.37)
    g.post(x,y,1.26,1.48,.57,'graphite',12)
    g.post(x,y,1.47,2.07,.333,'oxide')
    g.tube((x-.43,y,2),(x+.43,y,2),.352,'plating')
    g.tube((x-.52,y,2),(x-.61,y,2),.44,'oxide')
    heading=Vector((-.39 if i else .64,1.,.41)).normalized()
    p=Vector((x,y,2))
    g.tube(p,p+heading*1.91,.31,'oxide',12,.164)
    g.tube(p+heading*1.73,p+heading*2.09,.23,'graphite',12,.27)
    g.tube(p+heading*2.07,p+heading*2.12,.22,'ink',12)
    g.tube(p+heading*1.36,p+heading*1.51,.29,'spall',12)
    g.tube((x+.32,y,2),(x+.79,y,2),.086,'alloy')
    ring(g,(x+.78,y,2),.41,.06,'ochre','X',16)
    for phi in (0,pi*.5):
        g.beam((x+.78,y-.4*cos(phi),2-.4*sin(phi)),(x+.78,y+.4*cos(phi),2+.4*sin(phi)),.076,'ochre')
    for j in range(6):
        phi=tau*j/6
        g.post(x+.65*cos(phi),y+.65*sin(phi),.21,.36,.083,'alloy',6)

def fire_branch(i,a,x,r,yaw):
    """Separate risers for wet and dry branches behind the pad."""
    g=Part('Deluge',a,x,r,0,yaw)
    for j in range(3):
        u=(j-1)*1.65
        m=('bleached','cool','oxide')[j]
        height=1.12+j*.33
        corner_pipe(g,[(-9,u,-.002),(-9,u,height),(6,u,height),(6,u,-.002)],.265,m,.78,10)
        for xx in (-9,6):
            g.post(xx,u,-.002,.25,.44,'graphite')
            g.post(xx,u,.25,.4,.36,'spall')
        for t in range(4):
            k=-6.88+t*3.96
            g.tube((k,u,height),(k+.13,u,height),.366,'steel' if t else 'rust',10)
            g.box((k+.59,u,.58),(.2,.48,1.164),'steel')
            g.box((k+.59,u,height-.31),(.49,.61,.19),'steel')
            g.box((k+.59,u,.11),(.66,.63,.224),'graphite')
            if height>1.43: g.box((k+.59,u,1.14),(.23,.47,.75),'steel')
        for t in (-5.36,2.55): valve(g,t,u,height,'oxide' if j else 'ochre')
    # Outboard expansion bottles and linked bypasses with clamps.
    for j in range(2 if not i else 3):
        k=-5.1+2.42*j
        h=4.25 if j==0 else 3.8
        g.post(k,-4,-.002,.22,1.03,'graphite',12)
        g.post(k,-4,.2,.72,.59,'steel',12)
        g.post(k,-4,.6,1.04,.54,'plating',16,.84)
        g.post(k,-4,1.04,h,.84,'plating' if j!=1 else 'blue',16)
        g.post(k,-4,h,h+.39,.84,'cool',16,.36)
        g.post(k,-4,h+.39,h+.56,.41,'steel',12)
        for z in (1.19,h-.44):
            g.post(k,-4,z,z+.11,.905,'steel',16)
        corner_pipe(g,[(k,-4,h+.47),(k,-4,h+1.21),(k,-1.65,h+1.21),(k,-1.65,1.12)],
                    .156,'cool' if j else 'oxide',.52)
        for z in (2.14,3.19): g.post(k,-1.65,z,z+.13,.23,'graphite',8)
    if not i:
        rail(g,-2,-5.57,0,11.97,'ochre')
        g.box((4,-4,1.61),(2.35,1.38,3.224),'blue')
        g.box((4,-4,3.32),(2.65,1.61,.24),'plating')
        g.box((4,-3.24,2.45),(1.77,.15,.67),'ink')
        for j in range(4): g.box((3.4+j*.37,-3.15,2.45),(.18,.08,.3),'bleached')
    else:
        for j in (-7.5,3.9): monitor(g,j,4.2,i)
    g.finish()

def service_pipe(g,x,y0,y1,z,col):
    corner_pipe(g,[(x,y0,-.002),(x,y0,z),(x,y1,z),(x,y1,-.002)],.204,col,.59,n=9)
    n=ceil((y1-y0)/4)
    for j in range(n):
        y=y0+(j+.5)*(y1-y0)/n
        g.box((x,y,z*.5-.098),(.35,.24,z-.192),'steel')
        g.box((x,y,.09),(.61,.54,.184),'graphite')
        g.tube((x,y-.07,z),(x,y+.07,z),.257,'steel' if j%3 else 'spall')
    for y in (y0,y1): g.post(x,y,-.002,.19,.369,'graphite')

def gutter(a,x,r,length):
    """Lift-out strainers on the service chases, behind the short barrier runs."""
    g=Part('Protection',a,x,r)
    rail(g,0,0,0,length,'ochre' if a==226 and x>0 else 'cool')
    g.box((0,-.72,.089),(length+.25,1.64,.182),'graphite')
    n=ceil(length/2.1)
    for j in range(n):
        xx=length*((j+.5)/n-.5)
        width=length/n
        g.box((xx,-.71,.213),(width-.044,1.46,.094),'cool' if j in (1,2) else 'steel')
        for k in range(7):
            g.box((xx+width*(k-3)*.137,-.71,.271),(.082,1.22,.028),'graphite')
        g.box((xx,-1.49,.22),(width-.019,.14,.13),'plating')
    for j in (-1,1):
        t=length*.5*j
        g.box((t,0,.48),(.151,.19,.96),'steel')
        g.box((t,0,.15),(.37,.37,.304),'spall')
        g.box((t,-.73,1.11),(.077,1.49,.079),'ochre')
        g.box((t,-.73,.54),(.077,1.49,.079),'steel')
        g.box((t,-1.45,.56),(.08,.08,1.12),'steel')
    g.finish()

def hydrant_feed():
    g=Part('Dock_strainer',260,-45.77,430)
    for j in range(2):
        y=j*1.77
        corner_pipe(g,[(.1,y+3,-.002),(.1,y+3,1.32+1.66*j),(.1,y,1.32+1.66*j),
                       (2.6,y,1.32+1.66*j),(2.6,y,.01)],.213,'steel' if j==0 else 'spall',.54)
        for t in (.11,2.6):
            g.post(t,y+(3 if t<1 else 0),-.002,.28,.47,'graphite')
            g.post(t,y+(3 if t<1 else 0),.55,.74,.31,'plating')
        valve(g,1.41,y,1.32+1.66*j,'steel')
    g.box((-.61,.95,1.51),(.29,3.83,3.024),'blue')
    g.box((-.64,.95,3.15),(.53,4.05,.37),'cool')
    for z in (.64,1.71,2.85):
        g.box((-.42,.95,z),(.24,3.84,.16),'steel')
    g.finish()

def pickup(g,i):
    # Flexible pressure line from the hydraulic motor to the coupling rail.
    route=[(-2.45,-.97,1.65),(-2.74,-1.15,1.7),(-2.85,-1.67,1.31),
           (-2.57,-2.34,.62),(-1.97,-2.57,.27),(-.89,-2.83,.18),
           (.51,-3.08,.17),(1.83,-3.02,.21),(2.6,-2.73,.37),(3.05,-1.85,.53),
           (3.1,-.72,.66),(3.1,0,.81)]
    for k in range(2):
        pts=[(x,y-.17*k,z+.12*k) for x,y,z in route]
        sweep(g,pts,.087,'hose' if k else 'rubber',7)
    g.box((3.12,0,.93),(.73,.68,1.86),'blue')
    g.tube((3.12,-.31,.87),(3.12,-.58,.87),.29,'spall')
    g.post(3.12,0,1.86,3.38,.11,'alloy')
    g.box((3.12,0,1.87),(.77,.74,.139),'steel')
    for t in range(3): g.box((3.12,.37,.71+t*.36),(.47,.13,.14),'plating')
    # Retainer, small warning chevrons and a clean replacement plate.
    for t in range(4):
        g.box((3.38-.18*t,.38,1.55),(.051,.06,.39),'ochre')
    g.box((-2.88,.21,1.48),(.14,1.21,.49),'plating')

def fire_water():
    for i,(x,r,yaw) in enumerate(BRANCHES): fire_branch(i,226,x,r,yaw)
    # Low pipe bridges connect the services through the deck, outside the walkway.
    g=Part('Skirt_returns',226,0,460)
    for j in range(3):
        service_pipe(g,38.57+j*.83,-22+j*1.2,-5,.88+.21*j,('steel','plating','cool')[j])
        service_pipe(g,-21.61+j*.82,-16,18-j*.8,.78+.21*j,('blue','oxide','steel')[j])
    for j in (-1,1):
        xx=-20.8+j*.84
        g.post(xx,-2,.81,3.35,.168,'plating')
        g.post(xx,-2,3.14,3.26,.283,'graphite')
        g.post(xx,-2,3.31,3.6,.39,'steel',9)
        g.post(xx,-2,3.59,3.72,.43,'ochre')
    g.finish()
    # Pair of hydrants tucked against the inner opening and a single one at the landing.
    for mi,(a,x,r) in enumerate(MONITORS):
        g=Part('Deluge_monitor',a,x,r,0,-16 if a==226 and x<0 else 0)
        monitor(g,0,0,1)
        g.box((1.75,-.05,.38),(.37,.41,.764),'steel')
        g.box((1.75,-.05,1.53),(1.37,.84,1.68),'oxide')
        g.box((1.75,-.05,2.42),(1.55,.95,.134),'cool')
        g.box((1.75,.38,1.53),(1.13,.084,1.44),'rust')
        g.box((1.75,.45,1.53),(1.07,.07,1.39),'oxide')
        g.box((1.75,.5,1.92),(.69,.08,.29),'bleached')
        g.box((1.37,.56,1.43),(.091,.15,.23),'steel')
        if mi:
            # A coiled soft line hangs on the cabinet cheek, clear of the swivel.
            g.tube((2.35,.09,1.79),(2.97,.09,1.79),.091,'steel')
            for k in range(3 if mi==1 else 2):
                points=[(2.543+.107*k+.047*sin(2*t),.09+.402*cos(t)+.093*sin(t*2),
                         1.26+.541*sin(t)+.046*cos(3*t)) for t in (j*tau/18 for j in range(18))]
                sweep(g,points,.065,'hose' if k!=1 else 'rust',6,True)
            if mi==1:
                g.box((1.73,.558,1.073),(.59,.101,.261),'cargo')
                g.box((1.998,.602,1.41),(.252,.091,.307),'steel')
            else:
                g.box((1.735,.56,1.282),(.81,.093,.18),'spall')
        g.finish()

def discharge(g,i,he,core):
    """Hose over the polished guide. Foreground reel feeds the monitor across
    a slack S laid on the wet apron. Other leads remain capped in their shoes."""
    points=[(1.52,core+.04,he),(1.497,core+.13,he-.29),
            (1.43,core+.25,he-.57),(1.28,2.062,1.55),
            (1.16,2.34,1.427),(1.08,2.54,1.398),(.993,2.79,1.38)]
    if not i:
        points.extend([(.917,3.11,1.25),(.86,3.63,.82),(.95,4.21,.389),
                       (1.19,4.76,.178),(1.61,5.14,.119),(2.34,5.38,.118),
                       (3.41,5.57,.118),(4.86,5.56,.118),(5.84,5.25,.118),
                       (6.86,4.58,.118),(7.84,4.26,.118),(8.71,4.23,.118),
                       (9.64,4.44,.118),(11.17,5.12,.118),(11.87,5.3,.119),
                       (12.55,5.289,.187),(13.08,5.121,.463),(13.46,5,.73),
                       (13.81,4.945,.862),(14.28,4.919,.864)])
        g.tube((13.769,4.948,.864),(14.472,4.92,.864),.214,'steel',10)
        g.tube((13.71,4.948,.864),(13.875,4.94,.864),.237,'alloy',10)
        g.tube((14.026,4.932,.864),(14.23,4.925,.864),.268,'oxide',10)
        # Worn canvas chafe sleeve and three identification wraps.
        points=[(x,y,max(z,.148 if j in (15,16) else .134 if j>=19 else .119))
                for j,(x,y,z) in enumerate(points)]
        sweep(g,points[19:24],.135,'leach',7)
        for k in (8,15,23):
            p,q=map(Vector,points[k:k+2])
            g.tube(p.lerp(q,.06),p.lerp(q,.76),.149,'ochre' if k==8 else 'bleached',8)
    else:
        g.tube((1.08,2.56,1.417),(.903,3.041,1.38),.196,'alloy',10)
        g.tube((.91,3.,1.38),(.867,3.153,1.38),.226,'oxide',10)
        g.box((1.04,2.61,1.505),(.173,.281,.415),'steel')
    sweep(g,points,.121,'cargo' if not i else 'hose',9)
    # Safety cage around the nip, a spring-loaded pair of guide rollers.
    for x in (-1.91,1.91):
        g.box((x,2.51,1.484),(.18,.326,.717),'steel')
        g.tube((x,2.51,1.18),(x,2.51,1.88),.113,'plating',8)
        g.tube((x,2.51,1.85),(x,2.51,2.05),.139,'ochre',8)
    g.tube((-1.9,2.51,1.63),(1.9,2.51,1.63),.106,'alloy',11)
    for x in (.55,1.525):
        g.tube((x,2.53,1.17),(x,2.53,1.678),.088,'plating',8)
    if i==0:
        # Ballast-side emergency release left on the operator's column.
        g.post(-2.43,.91,1.99,2.65,.112,'steel')
        g.box((-2.43,.92,2.668),(.73,.61,.479),'cargo')
        g.box((-2.43,1.238,2.715),(.431,.062,.203),'salt')
        sweep(g,[(-2.66,1.13,2.529),(-2.98,1.39,2.31),(-3.12,1.46,1.98),
                 (-3.17,1.55,1.11),(-3.08,1.46,.86),(-2.83,1.16,.73)],.079,'rubber',6)

def reel(i,a,x,r,yaw):
    """Large deck hose. Showing the lead coming off the barrel to the guide shoes."""
    g=Part('Fire_main',a,x,r,0,yaw)
    size=(1.,.82,.92)[i]
    he=2.68*size
    clr=('oxide','cool','ochre')[i]
    # Open skid. Dog bolts at corners, roller guides outboard.
    for s in (-1,1):
        g.box((s*1.97,0,.16),(.62,5.17,.324),'steel')
        g.box((0,s*2.41,.17),(4.8,.26,.23),'graphite')
        g.box((0,s*2.41,.31),(4.8,.39,.083),'cool')
        for t in (-1,1):
            g.box((s*1.97,t*2.11,.082),(.91,1.02,.168),'graphite')
            g.post(s*2.2,t*2.21,.30,.49,.102,'alloy',6)
    # Ribbed flanges and several turns of the black layflat
    core=1.59*size if i!=1 else .91
    g.tube((-1.59,0,he),(1.59,0,he),core,'rubber',32)
    turns=14-i
    lead=[]
    for j in range(turns*24+1):
        p=j/24
        rr=core+.057-.08*max(0,p-turns+1.3)
        lead.append((-1.52+3.04*p/turns,rr*cos(tau*p),he-rr*sin(tau*p)))
    sweep(g,lead,.111,'hose' if i!=1 else 'rubber',6)
    discharge(g,i,he,core)
    R=2.14*size
    for s in (-1,1):
        def across(u,v,radius,mat,steps=18):
            g.tube((u*s,0,he),(v*s,0,he),radius,mat,steps)
        across(1.62,1.75,R,clr,36)
        across(1.75,1.83,.74,'steel')
        across(1.82,2.36,.45,'plating')
        across(2.36,2.48,.32,'graphite',10)
        across(2.47,2.56,.186,'ochre',6)
        ring(g,(1.77*s,0,he),R,.082,'spall' if i==0 else 'steel','X',36)
        ring(g,(1.77*s,0,he),R*.72,.057,clr,'X',28)
        for j in range(10):
            t=tau*j/10
            g.beam((s*1.798,.76*cos(t),he+.76*sin(t)),
                   (s*1.798,(R-.04)*cos(t),he+(R-.04)*sin(t)),.104,clr)
            g.tube((s*1.8,.6*cos(t),he+.6*sin(t)),(s*1.91,.6*cos(t),he+.6*sin(t)),.084,'alloy',6)
        for t in (-1,1):
            foot=(2.1*s,1.87*t,.46)
            hub=(2.1*s,0,he)
            g.beam(foot,hub,.33,'ochre' if not i else 'steel',.27)
            g.beam((2.3*s,1.87*t,.46),(2.3*s,0,he),.092,'plating',.33)
            g.box((2.1*s,1.87*t,.39),(.65,.83,.18),clr)
            g.box((s*1.92,t*2.43,.78),(.27,.34,.98),'steel')
        g.box((s*2,0,he*.56),(.21,1.91,.21),'graphite')
        g.tube((-1.97,s*2.51,1.18),(1.97,s*2.51,1.18),.11,'alloy',10)
    g.box((-2.4,0,1.13),(.88,2.35,1.58),'blue')
    g.box((-2.4,0,1.96),(.98,2.47,.13),'cool')
    for j in range(6):
        g.box((-2.45,1.19,.7+j*.16),(.65,.1,.06),'plating')
    if i<N_HOSES:
        pickup(g,i)
        g.box((4.9,0,3.53),(4.92,.46,.51),'steel')
        for k in (2.71,7.03):
            g.box((k,0,1.78),(.37,.36,3.56),'steel')
            g.box((k,0,.105),(.93,.94,.214),'graphite')
            g.box((k,0,.39),(.5,.51,.46),'oxide')
            g.beam((k,0,2.32),(k+(.96 if k<3 else -.96),0,3.37),.17,'steel')
            g.post(k,0,3.72,3.94,.17,'alloy')
        # Hang from two unions, inset at the collars. A second, smaller drain line with clamps.
        sag=2.92 if not i else 2.42
        hose_loop(g,4.9,.76,3.42,3.7,sag)
        sweep(g,[(4.9-1.89*cos(t*pi/20),.22-.26*sin(t*pi/20),
                  3.39-(sag-.43)*sin(t*pi/20)) for t in range(21)],.096,'hose')
        g.box((4.89,0,3.56),(1.2,.55,.64),'bleached')
        g.box((4.89,.29,3.56),(.81,.05,.33),'oxide')
        g.box((4.89,.335,3.56),(.63,.04,.095),'bleached')
        for xx in (3.05,6.75):
            g.post(xx,0,3.41,4.15,.198,'blue')
            ring(g,(xx,0,4.19),.371,.06,'oxide')
            g.box((xx,0,4.17),(.77,.095,.08),'oxide')
    g.finish()

# The stores route crosses the lee end of the 260° hull. The tug has a single
# drawbar and a four-wheel flat. Frame 44 is the survey point on this route.
STORES_ROUTE=(-30.,477.6,215.)
def yard_tractor():
    g=Part('Stores_tractor',260,STORES_ROUTE[0],STORES_ROUTE[1],0,STORES_ROUTE[2])
    # Electric counterweight and open-sided canopy. The greenish windscreen
    # stops at the front posts. A single operator is tucked under the visor.
    g.box((0,0,.57),(3.44,1.36,.44),'ink')
    g.box((.06,0,.87),(3.18,1.79,.23),'ochre')
    g.box((-.95,0,1.17),(1.31,1.63,.53),'ochre')
    g.box((-.98,0,1.45),(1.36,1.68,.087),'plating')
    g.box((-1.641,0,1.19),(.103,1.24,.33),'shade')
    for s in (-1,1):
        g.box((s*1.72,0,.61),(.206,1.92,.22),'graphite')
        g.box((-1.76,.67*s,.91),(.12,.28,.16),'oxide')
        g.box((1.67,.64*s,1.04),(.14,.32,.183),'alloy')
        g.box((-.01,s*.88,.66),(.98,.12,.41),'steel')
        g.box((-.02,s*.92,.49),(.83,.3,.1),'cool')
        g.box((-.98,s*.829,1.19),(.78,.082,.29),'ink')
        for j in range(4):
            g.box((-.99+j*.16-.24,s*.88,1.19),(.045,.036,.276),'steel')
        g.beam((-.42,s*.79,1.19),(-.33,s*.79,2.47),.106,'steel')
        g.beam((1.44,s*.79,1.2),(1.14,s*.79,2.47),.105,'ink')
        g.box((.41,s*.89,2.39),(1.96,.09,.15),'steel')
        g.beam((.98,s*.8,2.12),(.97,s*1.14,2.14),.049,'steel')
        g.box((.97,s*1.14,2.06),(.096,.14,.25),'graphite')
    g.box((1.3,0,1.12),(.64,1.68,.46),'ochre')
    g.box((1.25,0,1.37),(.72,1.73,.134),'graphite')
    g.box((1.281,0,1.912),(.064,1.5,1.096),'glass_green',Matrix.Rotation(-.236,3,'Y'))
    g.box((.42,0,2.47),(2.16,1.89,.148),'salt')
    g.box((.98,0,2.574),(.37,1.42,.094),'steel')
    g.box((-.29,.18,1.43),(.18,.8,.87),'ink')
    g.box((.04,.18,1.15),(.81,.68,.24),'rubber')
    g.tube((.07,.18,1.21),(-.016,.18,1.79),.239,'oxide',8,.278)
    g.post(-.02,.18,1.62,1.73,.274,'spall',9)
    g.post(.029,.18,1.74,2.04,.162,'shade',8)
    g.post(.016,.18,2.,2.12,.213,'bleached',9,.154)
    g.box((.135,.18,2.017),(.32,.39,.052),'bleached')
    g.tube((.8,.18,1.17),(.613,.18,1.57),.072,'graphite')
    ring(g,(.613,.18,1.57),.192,.034,'ink','Z',10,4)
    for s in (-1,1):
        g.tube((.02,.22*s+.18,1.7),(.24,.31*s+.18,1.42),.107,'oxide',6)
        g.tube((.24,.31*s+.18,1.42),(.605,.19*s+.18,1.57),.08,'oxide',6)
    # Reel of armoured cable chained across the trailer with two wood chocks.
    for s in (-1,1):
        g.beam((-1.79,0,.47),(-3.2,.86*s,.52),.148,'steel')
        g.box((-4.9,1.01*s,.846),(3.84,.114,.24),'ochre' if s<0 else 'cool')
        for j in range(3):
            g.box((-3.66-j*1.28,1.08*s,.851),(.39,.05,.096),'bleached')
    g.post(-1.8,0,.34,.64,.111,'steel',8)
    g.box((-4.9,0,.611),(3.63,1.19,.38),'steel')
    g.box((-4.9,0,.803),(3.93,2.11,.165),'cool')
    g.tube((-4.9,-.64,1.954),(-4.9,.64,1.954),.857,'hose',24)
    for j in range(9):
        ring(g,(-4.9,-.532+j*.133,1.954),.857,.068,'rubber','Y',16,4)
    for s in (-1,1):
        g.box((-4.9+.88*s,0,1.018),(.29,1.78,.271),'leach')
        for u,v,r,m in ((.61,.747,1.072,'leach'),(.746,.782,.9,'spall'),
                        (.775,.86,.318,'steel'),(.85,.89,.17,'graphite')):
            g.tube((-4.9,s*u,1.954),(-4.9,s*v,1.954),r,m,20)
        for j in range(4):
            phi=j*.25*pi+.285
            g.beam((-4.9-.99*cos(phi),.795*s,1.954-.99*sin(phi)),
                   (-4.9+.99*cos(phi),.795*s,1.954+.99*sin(phi)),.075,'leach')
        for t in (-1,1):
            g.beam((-4.9+t*1.42,1.06*s,.94),(-4.9,s*.858,1.954),.064,'graphite')
    body=g.finish()
    start=Vector(g.pos)
    forward=Vector((cos(g.rot),sin(g.rot),0))
    keys=[(f,1.43*(f-44)/base.FPS) for f in (-8,226)]
    for f,travel in keys:
        body.location=start+forward*travel
        body.keyframe_insert('location',frame=f)
    def linear(o):
        action=o.animation_data.action
        action.name=o.name+'_drive'
        for fc in action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation='LINEAR'
    linear(body)
    for j,x in enumerate((-1.104,1.131,-3.72,-6.08)):
        a=Part('Stores_axle_%d'%j,260,0,460)
        radius=.427 if j<2 else .366
        a.tube((0,-.84,0),(0,.84,0),.112,'steel',8)
        for s in (-1,1):
            for u,v,r,m in ((.68,1.,1.,'rubber'),(.99,1.06,.57,'plating'),
                            (1.04,1.091,.35,'steel')):
                a.tube((0,s*u,0),(0,s*v,0),radius*r,m,14)
            for k in range(5):
                t=k*tau/5
                a.box((.18*cos(t),s*1.069,.18*sin(t)),(.069,.042,.071),'graphite')
        wheel=a.finish()
        wheel.parent=body
        wheel.location=(x,0,radius-.002)
        wheel.rotation_euler=(0,0,0)
        for f,travel in keys:
            wheel.rotation_euler.y=travel/radius+.593*j
            wheel.keyframe_insert('rotation_euler',index=1,frame=f)
        linear(wheel)

def tool_container(i,x,r,length,heading,paint):
    """Small transportable steel boxes stored on sleepers above the wash."""
    g=Part('Stores_box_%02d'%i,260,x,r,0,heading)
    a=length/2
    b=1.19
    height=2.55 if i<2 else 2.17
    for s in (-1,1):
        g.box((s*(a-.47),0,.084),(.36,2.62,.172),'leach')
        for z in (.248,height-.09):
            g.box((0,s*b,z),(length,.18,.176),'steel')
            g.box((s*a,0,z),(.183,2*b,.172),'steel')
        for t in (-1,1):
            g.box((a*s,b*t,height*.5+.11),(.161,.153,height-.165),'plating' if i==1 else 'steel')
            g.box((a*s,b*t,height-.093),(.205,.2,.21),'cool')
            g.box((a*s,(b+.104)*t,height-.092),(.089,.023,.089),'ink')
    g.box((0,0,.5*height+.101),(length-.08,2*b-.13,height-.19),paint)
    # Deep corrugations on the weather side, newer patch sheet on the short one.
    count=round(length/.296)
    for j in range(count):
        u=length*((j+.5)/count-.5)
        g.box((u,b-.049,.5*height+.082),(.163,.133,height-.496),
              'cool' if i==1 and j in (3,4,5) else paint)
    if i!=2:
        drip(g,a*.71,b+.017,height-.24,.61,1.83,'rust')
        g.box((.46*a,b+.048,1.77),(.68,.089,.39),'touchup')
        g.box((.46*a,b+.103,1.77),(.44,.032,.068),'steel')
    for s in (-1,1):
        g.box((-a-.007,.53*s,height*.5+.08),(.122,.988,height-.51),paint)
        g.box((-a-.08,.086*s,height*.5+.09),(.033,.059,height-.55),'graphite')
        for z in (.54,height-.42):
            g.box((-a-.079,.93*s,z),(.103,.38,.127),'plating')
        for y in (.26,.69):
            g.post(-a-.129,y*s,.36,height-.21,.048,'steel' if i else 'plating',6)
            g.box((-a-.183,y*s,.82),(.098,.29,.087),'leach')
    g.finish()

def stores():
    tool_container(0,26.3,443.3,6.08,9,'blue')
    tool_container(1,17.9,444.3,6.08,-5,'cargo')
    tool_container(2,23.1,437.3,3.05,79,'old_clad')
    # Basket of gas bottles. Two bays were emptied on the previous shift.
    g=Part('Cylinder_cage',260,26.1,451.9,0,8.6)
    for s in (-1,1):
        g.box((1.28*s,0,.094),(.158,1.65,.192),'graphite')
        for j in (-1,1):
            g.box((1.45*s,.73*j,1.285),(.1,.1,2.31),'ochre')
        for z in (.88,1.65,2.42):
            g.box((1.45*s,0,z),(.102,1.48,.1),'ochre')
            g.box((0,.73*s,z),(2.87,.102,.1),'steel')
    g.box((0,0,.279),(3.,1.56,.232),'steel')
    g.box((0,0,2.53),(3.09,1.68,.117),'cool')
    for j in range(10):
        if j in (1,7): continue
        x,y=(j%5-2)*.511,(j//5-.5)*.61
        h=1.93-.15*(j in (3,5,8))
        g.post(x,y,.39,h,.209,('cool','oxide','blue','bleached')[j%4],8)
        g.post(x,y,h,h+.19,.209,'spall' if j%3 else 'ochre',8,.073)
        g.post(x,y,h+.18,h+.34,.073,'graphite',6)
    g.box((1.01,.79,1.58),(.68,.049,.451),'spall')
    g.finish()
    # Tubes on two trestles with rigging around each pack, open capped ends.
    g=Part('Return_stock',260,9.1,451.8,0,13)
    rd=random.Random(SEED+260)
    for s in (-1,1):
        for j in (-1,1):
            g.box((s*2.11,j*.85,.87),(.19,.19,1.741),'steel')
        g.box((s*2.11,0,.28),(.487,2.02,.22),'blue')
        g.box((s*2.11,0,.91),(.329,1.78,.175),'leach')
    for j in range(12):
        y=(j%6-2.5)*.249
        z=.506+.62*(j//6)
        u,v=rd.uniform(-3.71,-2.69),rd.uniform(2.64,3.69)
        g.tube((u,y,z),(v,y,z),.118,rd.choice(('plating','steel','spall','blue')),7)
        g.tube((u-.018,y,z),(u-.002,y,z),.088,'ink',7)
    for x in (-1.58,1.34):
        g.box((x,0,1.244),(.098,1.59,.037),'ochre')
        for s in (-1,1):
            g.box((x,.76*s,.761),(.098,.037,1.),'ochre')
    g.finish()
    # A skip for cut-offs, mismatched drums and a pair of barriers being collected.
    g=Part('Cutoffs',260,17.7,449.4,0,-3)
    g.box((0,0,.177),(3.1,1.63,.356),'steel')
    for s in (-1,1):
        g.box((s*1.43,0,.91),(.144,1.63,1.41),'cargo')
        g.box((0,s*.79,.91),(2.82,.131,1.41),'cargo')
        g.box((s*1.43,0,1.61),(.21,1.78,.14),'spall')
        g.box((0,s*.79,1.61),(3.01,.193,.14),'leach')
    for i in range(7):
        g.box((i*.366-1.1,.842,.92),(.083,.153,1.26),'leach')
        g.beam((rd.uniform(-1.3,1.21),rd.uniform(-.69,.69),.42),
               (rd.uniform(-1.36,1.4),rd.uniform(-.67,.66),rd.uniform(1.53,2.04)),rd.uniform(.09,.24),
               'steel' if i%2 else 'old_clad')
    g.finish()
    g=Part('Dunnage',260,-19.2,449,0,13.8)
    for j in range(3):
        x=-1.18+j*.84
        y=rd.uniform(-.22,.1)
        g.post(x,y,0,1.28,.392,('blue','old_clad','cargo')[j],12)
        for z in (.12,.43,.92,1.27): g.post(x,y,z,z+.055,.416,'steel',12)
    for x in (-1,1.01):
        g.box((x,1.36,.068),(.33,1.36,.14),'graphite')
        g.post(x,1.36,.1,1.42,.064,'ochre',6)
    for z in (.56,1.35):
        g.box((.003,1.36,z),(2.68,.096,.168),'ochre')
        for i in range(4):
            g.box((i*.66-1.13,1.418,z),(.296,.016,.165),'bleached')
    for x,y,h in ((2.13,-.58,.88),(2.75,-.53,.88),(2.06,1.74,1.08)):
        g.box((x,y,.053),(.58,.59,.11),'rubber')
        g.post(x,y,.11,h,.224,'oxide',8,.047)
        g.post(x,y,.47,.6,.161,'salt',8,.132)
    g.finish()

def tyre_scuffs():
    # A previous pass on the wet surface. Rub marks break up on the crossfall.
    # Only the treads and traces of the old route stripe sit above the steel.
    g=Part('Turnout',260,STORES_ROUTE[0],STORES_ROUTE[1],0,STORES_ROUTE[2])
    rd=random.Random(633)
    def point(t,k):
        return (t,k+.006*t*t+.13*sin(t*.4),.006)
    for track in (-.86,.86):
        for j in range(29):
            a=-16+j*.85
            b=a+rd.uniform(.17,.826)
            d=rd.uniform(.083,.151)
            if rd.random()<.19: continue
            g.add([point(a,track-d),point(b,track-.83*d),point(b,track+.72*d),point(a,track+d)],
                  [(0,1,2,3)],'scuff')
    for k in (-2.51,2.52):
        for j in range(8):
            a=j*3.22-15
            for dx in (0,.36,.68,1.04):
                if rd.random()<.2: continue
                u=a+dx
                d=rd.uniform(.066,.104)
                g.add([point(u,k-d),point(u+.318,k-d),point(u+.318,k+d),point(u,k+d)],
                      [(0,1,2,3)],'leach')
    g.finish()

def watch_pair(i,x,r,yaw,scale,speed,period,offset):
    """Two riggers on the way to the bridge. Pin the sole during stance;
    solve the knee from the two leg lengths. Bake one stride in mesh keys."""
    def pose(frame):
        g=Part('Watch_%02d'%i,260,x,r,0,yaw)
        phase=(frame/period+offset)%1
        u=tau*phase
        coat=('oxide','blue')[i]
        life=('float','ochre')[i]
        pants=('blue','graphite')[i]
        helmet=('bleached','ochre')[i]
        stride=speed*period/(scale*base.FPS)
        hip=.902-.029*cos(2*u)
        sway=.037*sin(u)
        def section(a,b,rx,ry,sx,sy,mat):
            # Loft cross-sections of the jacket, with room for the life vest.
            vs=[]
            for pt,ra,rb in ((a,rx,ry),(b,sx,sy)):
                vs.extend([(pt[0]+ra*cos(j*pi/4),pt[1]+rb*sin(j*pi/4),pt[2]) for j in range(8)])
            g.add(vs,[(j,(j+1)%8,(j+1)%8+8,j+8) for j in range(8)]
                  +[tuple(reversed(range(8))),tuple(range(8,16))],mat,8)
        section((0,sway,hip-.068),(.016,sway,hip+.15),.137,.176,.166,.202,pants)
        section((0,sway,hip+.036),(.051,sway,hip+.398),.162,.224,.175,.24,coat)
        section((.015,sway,hip+.178),(.069,sway,hip+.49),.18,.236,.203,.239,life)
        section((.064,sway,hip+.487),(.091,sway,hip+.583),.198,.238,.12,.16,life)
        section((.033,sway,hip+.242),(.042,sway,hip+.29),.191,.246,.201,.25,'bleached')
        # Weather collar, shadow down the neck and helmet brim above the face.
        g.post(.098,sway,hip+.527,hip+.648,.112,'shade',8,.094)
        section((.141,sway,hip+.588),(.127,sway,hip+.782),.093,.085,.128,.112,'leach' if i else 'hose')
        g.post(.128,sway,hip+.75,hip+.797,.163,helmet,10,.15)
        g.post(.123,sway,hip+.792,hip+.864,.14,helmet,10,.087)
        g.box((.234,sway,hip+.749),(.19,.202,.027),helmet)
        for s in (-1,1):
            t=(phase+(.5 if s<0 else 0))%1
            swing=max(0,(t-.56)/.44)
            slide=swing*swing*(3-2*swing)
            xx=stride*(.28-t+slide)
            rise=sin(swing*pi)**1.35
            foot=Vector((xx,.115*s,.096+.171*rise))
            pelvis=Vector((.048*s*cos(u),sway+.105*s,hip))
            link=foot-pelvis
            normal=Vector((-link.z,0,link.x)).normalized()
            knee=(foot+pelvis)*.5+normal*sqrt(max(.001,.449**2-.25*link.length_squared))
            # The coverall widens at the knee. The toe trails the ankle then rises at contact.
            g.tube(pelvis,knee,.112,pants,7,.096)
            g.tube(knee+(0.064*(pelvis-knee)),foot,.102,pants,7,.081)
            g.tube(foot.lerp(knee,.21),foot.lerp(knee,.34),.098,'old_clad',7)
            tilt=rise*(.156+.52*cos(pi*swing))
            g.box((xx+.059,.115*s,foot.z-.031),(.328,.164,.138),'rubber',Matrix.Rotation(tilt,3,'Y'))
            # Shoulder rotation leads elbow, cuff and hand. The near worker carries a radio bag.
            loaded=(i==0 and s<0)
            a=cos(tau*(t-.08))
            arm=Vector((.048-.047*a,s*.249+sway,hip+.464))
            elbow=arm+Vector((-.065-(.021 if loaded else .154)*a,.06*s,-.293+.041*a*a))
            hand=elbow+Vector((.123-(.045 if loaded else .107)*a,.018*s,-.235-.053*a))
            g.tube(arm+Vector((0,0,.047)),elbow,.10,coat,7,.092)
            g.tube(elbow,hand,.087,coat,7,.062)
            g.tube(hand.lerp(elbow,.25),hand.lerp(elbow,.4),.083,'salt',6)
            g.post(hand.x,hand.y,hand.z-.071,hand.z+.054,.068,'rubber',6)
            if loaded:
                for v in (-1,1):
                    g.beam(hand,hand+Vector((.135*v,0,-.109)),.039,'ink')
                g.box(hand+Vector((0,0,-.235)),(.41,.213,.271),'blue')
                g.box(hand+Vector((0,0,-.137)),(.437,.232,.069),'old_clad')
        return g
    g=pose(0)
    obj=g.finish()
    obj.scale=(scale,)*3
    forward=Vector((cos(g.rot),sin(g.rot),0))
    for f in (-6,226):
        obj.location=Vector(g.pos)+forward*((f-44)*speed/base.FPS)
        obj.keyframe_insert('location',frame=f)
    obj.shape_key_add(name=PREFIX+'Step')
    keys=obj.data.shape_keys
    keys.name=obj.name+'_stride'
    keys.use_relative=False
    for frame in range(1,period+1):
        key=obj.shape_key_add(name=PREFIX+'Step_%02d'%frame,from_mix=False)
        verts=g.verts if frame==period else pose(frame).verts
        key.data.foreach_set('co',[value for v in verts for value in v])
        key.interpolation='KEY_LINEAR'
    for f in (0,period):
        keys.eval_time=10*f
        keys.keyframe_insert('eval_time',frame=f)
    # In 4.5 the shape keys may share the action with object translation.
    # Only the stride repeats. Leave the world track moving through both cuts.
    for owner in (keys,obj):
        data=owner.animation_data
        ac=data.action
        ac.name=obj.name+'_walk'
        for layer in ac.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    if bag.slot!=data.action_slot: continue
                    for fc in bag.fcurves:
                        for k in fc.keyframe_points: k.interpolation='LINEAR'
                        if fc.data_path=='eval_time': fc.modifiers.new('CYCLES')

def build():
    global coll,rng
    coll=bpy.data.collections.new('PLANT')
    bpy.context.scene.collection.children.link(coll)
    rng=random.Random(SEED)
    palette()
    farms()
    for i,item in enumerate(ROOMS+MESSES): block(i,*item,mess=i>=N_ROOMS)
    for i,item in enumerate(GENSETS): generator(i,*item)
    for item in RACKS: desal(*item)
    for item in PIPES: pipeway(*item)
    dish()
    service()
    for i,item in enumerate(CRANES): crane(i,*item)
    for i,item in enumerate(BOATS): lifeboat(i,*item)
    for i,item in enumerate(HATCHES): hatch(i,*item)
    fire_water()
    for i,item in enumerate(REELS): reel(i,*item)
    for i,item in enumerate(PUMP_HOUSES): pump_house(i,*item)
    for a,x,r,length in RAILS: gutter(a,x,r,length)
    hydrant_feed()
    yard_tractor()
    watch_pair(0,-15.74,480.3,203,1.048,1.31,26,.125)
    watch_pair(1,-13.22,480.44,200,.989,1.24,27,.46)
    tyre_scuffs()
    stores()
