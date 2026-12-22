"""The draught, last tea, and a bicycle passing. Metres except moth geometry in mm.
All motion baked in datablocks. No external sources, caches or handlers.

For a second pass, change STEAM_DENSITY to respond to the background,
PEEL for the lean, WATTS for the sweep, FLIGHT for the wandering moth.
The spot energy can also be set after assembly. Only its exposure is keyed.
Particle paths are selected against the motion of the insect at build time.
"""
from math import sin, cos, pi, tau, exp, sqrt, atan2, radians, log2
import random
import bpy
from mathutils import Vector
import base

DUST_SEED, MOTH_SEED, STEAM_SEED = 31871, 4245, 697
MOTES, FIBRES, POLLEN, LINT, HAIRS, TUFTS = 270, 43, 24, 6, 15, 12
# Cloud centres and standard deviations (m).
POCKETS = (((base.DOME[0]+.023,base.DOME[1]-.231,base.TOP+.206),(.055,.039,.034)),
           ((base.SHADE[0]+.086,base.SHADE[1]-.071,base.SHADE[2]-.214),(.067,.054,.072)),
           ((base.TEA[0]-.153,base.TEA[1]-.291,base.TOP+.232),(.058,.045,.048)))
FRINGE, WOOL, SCALE_FANS = 92, 822, 42
# Wing side, hind, span, chord, half widths
WEAR = [(-1,False,.88,.27,.104,.12),(1,False,.32,.71,.077,.14),
        (1,False,.82,.93,.15,.12),(-1,True,.78,.68,.13,.1),(1,True,.51,.38,.084,.11)]
EDDIES, TEARS = 6, 4
STEAM_DENSITY = 22.       # scale of scattering coefficient, inverse metres
RISE, PEEL = .273, .097  # overall height and leftward bend, m
LIFT = .084              # mean rise speed in m/s
FOOT = base.CUP_RADIUS - .009
WATTS, JOLTS = 44., (46,76)
WING_HZ = 18.432         # mean tempo (the two slower modulations change it)
P = 'LIFE_'
V = Vector

def put(col, name, data=None, parent=None):
    ob=bpy.data.objects.new(P+name,data)
    col.objects.link(ob)
    if parent is not None:
        ob.parent=parent
    return ob

def mesh(name, verts, faces, mats, indices=None, smooth=True):
    me=bpy.data.meshes.new(P+name)
    me.from_pydata(verts,[],faces)
    for m in mats:
        me.materials.append(m)
    if indices is not None:
        me.polygons.foreach_set('material_index',indices)
    if smooth:
        me.polygons.foreach_set('use_smooth',[True]*len(faces))
    me.update()
    return me

def finish_keys(item,linear=False):
    act=item.animation_data.action
    if not act.name.startswith(P):
        act.name=P+act.name
    if linear:
        for fc in act.fcurves:
            for k in fc.keyframe_points:
                k.interpolation='LINEAR'

def surface(name, color, rough, through=0):
    mat=bpy.data.materials.new(P+name)
    mat.use_nodes=True
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1.)
    p.inputs['Roughness'].default_value=rough
    if through:
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        tr.inputs[0].default_value=(*color,1)
        tr.location=(-80,-360)
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.location=(260,50)
        mix.inputs[0].default_value=through
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(tr.outputs[0],mix.inputs[2])
        out=nt.nodes.get('Material Output')
        out.location=(490,50)
        nt.links.new(mix.outputs[0],out.inputs[0])
    return mat

class Batch:
    def __init__(self):
        self.v,self.f,self.mi=[],[],[]
    def face(self,vs,m=0):
        self.f.append(vs)
        self.mi.append(m)
    def tube(self,pts,radii,m=0,n=6):
        pts=list(map(V,pts))
        first=len(self.v)
        d=None
        for i,(c,r) in enumerate(zip(pts,radii)):
            z=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            if d is None:
                d=z.orthogonal()
            e=z.cross(d).normalized()
            d=e.cross(z)
            a=len(self.v)
            for k in range(n):
                t=tau*k/n
                self.v.append(c+r*(d*cos(t)+e*sin(t)))
                if i:
                    self.face((a+k-n,a+(k+1)%n-n,a+(k+1)%n,a+k),m)
        self.face(tuple(range(first+n-1,first-1,-1)),m)
        self.face(tuple(range(a,a+n)),m)
    def bulb(self,c,r,m,n=16,k=9):
        a=len(self.v)
        for j in range(k+1):
            u=pi*(.5-.99*j/k)-.005*pi
            for i in range(n):
                t=tau*i/n
                self.v.append((c[0]+r[0]*cos(u)*cos(t),c[1]+r[1]*cos(u)*sin(t),c[2]+r[2]*sin(u)))
                b=a+j*n+i
                h=a+j*n+(i+1)%n
                if j:
                    self.face((b-n,b,h,h-n),m)
        self.face(tuple(range(a,a+n)),m)
        self.face(tuple(range(b,b-n,-1)),m)
    def obj(self,col,name,mats,parent=None):
        return put(col,name,mesh(name,self.v,self.f,mats,self.mi),parent)

def bicycle(col):
    """Two impacts of a tyre on setts at frames 46 & 76.
    Let the mullion cut the patch in two just after the midpoint.
    """
    name='LAMP_Bicycle'
    light=bpy.data.lights.new(P+name,'SPOT')
    ob=put(col,name,light)
    light.color=(1.,.80,.6)
    light.spot_size=radians(28.)
    light.spot_blend=.58
    light.shadow_soft_size=.033
    start,end=map(V,base.BICYCLE_PATH)
    for f in (1, *range(2,base.FRAMES+1,2)):
        # A slow start, then out of the saddle into a brief acceleration.
        push=max(0.,min(1.,(f-53)/36.))
        t=.655*(f-1)/(base.FRAMES-1)+.345*push*push*(3-2*push)
        jolt=sum(exp(-((f-p)/3.3)**2)-.53*exp(-((f-p-4)/3.)**2) for p in JOLTS)
        ob.location=start.lerp(end,t)+V((0,0,.012*jolt))
        a,b,front,back=base.PAPERS_XY
        # Clear the book stack on approach, briefly pick out the crown
        # of the pile then glance along the varnish at the far edge.
        x=(f-42)/42
        # The plant on the sill shadows a low beam. Pick up the spine
        # above the parcels first, then the gap by the far parcel.
        glide=max(0.,min(1.,(f-33.)/51.))
        dx=.14+.61*glide+.38*t+.046*sin(2*pi*glide-.48)
        y=front+(back-front)*(.818-.245*glide)
        z=base.TOP+.102+.092*sin(x*3.17+.38)+.067*jolt
        aim=V((a+(b-a)*dx,y,z))
        ob.rotation_euler=(aim-ob.location).to_track_quat('-Z','Y').to_euler()
        for channel in ('location','rotation_euler'):
            ob.keyframe_insert(channel,frame=f)
    # The look session can balance the light by its unkeyed energy.
    light.energy=WATTS
    for f,power in [(1,0),(22,.002),(34,.29),(41,.92),(54,1),(75,.95),(84,.82),(98,.08),(107,.001),(120,0)]:
        light.exposure=log2(power) if power else -24.
        light.keyframe_insert('exposure',frame=f)
    finish_keys(light)
    finish_keys(ob)


# Measured in millimetres relative to MOTH. A wide arc, an upset under the
# rim, two beats almost in place, a dive then a dash out into the dark.
FLIGHT = [
    (-19,-181,38,-90), (-10,-214,119,-62), (1,-128,182,-22), (9,-18,135,-9),
    (18,21,26,-64), (26,-56,-64,-97), (37,-208,-24,-74),
    (46,-219,117,-24), (54,-101,161,-4), (60,5,116,-59),
    (68,4,-17,-97), (74,-52,-89,-78), (79,-54,-122,-87),
    (85,21,-128,-127), (94,116,-71,-85), (101,139,20,-64),
    (111,32,103,-32), (120,-89,68,-18), (131,-179,-53,-46), (141,-137,-120,-73)
]

def track(f):
    j=next(i for i,row in enumerate(FLIGHT) if row[0]>=f)
    A,B,C,D=FLIGHT[j-2:j+2]
    p,a,b,q=[V(r[1:]) for r in (A,B,C,D)]
    span=C[0]-B[0]
    u=(f-B[0])/span
    ma=(b-p)*(span/(C[0]-A[0]))
    mb=(q-a)*(span/(D[0]-B[0]))
    path=a.lerp(b,u*u*(3-2*u))+ma*(u*(u-1)**2)+mb*(u*u*(u-1))
    twitch=V((3.6*sin(.68*f)+1.7*sin(1.48*f),2.1*sin(.76*f),5.4*cos(.58*f)+2.4*sin(.93*f)))
    return V(base.MOTH)+(path+twitch)*.001

def flight(ob):
    yaw=None
    for f in range(-2,base.FRAMES+4):
        ob.location=track(f)
        aim=track(f+3.9)-track(f-1.2)
        heading=atan2(-aim.x,aim.y)
        if yaw is not None:
            heading=yaw+(heading-yaw+pi)%tau-pi
        yaw=heading
        # Nose up as she brakes. Bank into changes in yaw.
        accel=track(f-3)+track(f+3)-2*ob.location
        bank=(accel.x*cos(yaw)+accel.y*sin(yaw))*22
        brake=exp(-((f-75.)/5.7)**2)
        tilt=.516+aim.z*2.55+.158*cos(.75*f)-.091*sin(.33*f)+.225*brake
        # Pitch up to check the descent as she turns out of the light.
        flare=exp(-((f-61.)/4.6)**2)
        tilt+=.327*flare
        roll=max(-.745,min(.745,bank))*(1-.41*flare)
        ob.rotation_euler=(tilt,roll+.088*sin(.79*f),yaw)
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)
    finish_keys(ob)


def bez(a,b,c,d,t):
    s=1-t
    return tuple(s**3*A+3*t*s*s*B+3*t*t*s*C+t**3*D for A,B,C,D in zip(a,b,c,d))

def wing_point(u,v,s,hind):
    """Surface fitted to costa, tornus and termen. v runs between veins."""
    if hind:
        tip,corner=(10.91,-1.35),(3.13,-7.66)
        lead=bez((0,-.6),(2.1,-.83),(8,-.87),tip,u)
        trail=bez((0,-2.3),(1,-4),(1.79,-6.99),corner,u)
        edge=bez(tip,(12.34,-5.48),(8.41,-9.63),corner,v)
        h=-.426
    else:
        tip,corner=(15.06,4.65),(7.97,-3.63)
        lead=bez((0,1.73),(5,4.37),(12.8,5.35),tip,u)
        trail=bez((0,-1.51),(2.9,-2.59),(6.68,-3.13),corner,u)
        edge=bez(tip,(16.56,2.25),(10.4,-3.42),corner,v)
        h=.36
    def coons(k):
        return lead[k]*(1-v)+trail[k]*v+u*(edge[k]-tip[k]*(1-v)-corner[k]*v)
    nick=1.87*max(0,1-abs(v-.132)/.109) if s<0 and not hind else 0
    tooth=u**4*(.072*sin(tau*8*v+.7)+.04*cos(13*tau*v)+nick)
    x,y=coons(0)-tooth,coons(1)+.3*tooth
    z=h+u*(.306*sin(pi*v)-.317*v*v)+.041*cos(8*tau*v)*u*u-.182*u**4
    return V((s*x,y*(1.+.129*u),z))

def dusted_scale(u,v,s,hind,rng):
    """Noctuid pattern. Ash-coloured ground, wavy bars, ring marks
    and pale scuffed islands where scales have been rubbed away."""
    p=u+.038*cos(9*v)+.013*sin(48*v)+.012*sin(77*v-6*u)
    pale=(.789,.71,.533)
    deep=(.033,.026,.023)
    mid=(.243,.186,.137)
    def fade(c,d,a):
        f=max(0,min(1,a))
        return tuple(i*(1-f)+j*f for i,j in zip(c,d))
    if hind:
        color=fade((.657,.245,.056),deep,min(1,(p-.547)*17,(.927-p)*20))
        color=fade(color,mid,max(0,.56-u))
    else:
        color=fade(mid,deep,min((p-.29)*20,(.65-p)*18))
        for i,w in ((.26,.059),(.711,.063),(.879,.051)):
            color=fade(color,pale,.937-abs(p-i)/w)
        color=fade(color,deep,min(1.,(p-.743)*22,(.873-p)*21))
        for a,b,dx,dy in ((.411,.29,.074,.096),(.582,.39,.065,.19)):
            r=sqrt(((u-a+.041*cos(9*v))/dx)**2+((v-b)/dy)**2)
            color=fade(color,pale,1.46-abs(r-1.)*2.19)
            color=fade(color,mid,.8-r)
    for side,rear,ox,oy,w,h in WEAR:
        if s==side and hind==rear:
            m=((u-ox)/w)**2+((v-oy)/h)**2
            color=fade(color,(.687,.576,.404),1.33-m+rng.uniform(-.35,.23))
    k=rng.uniform(.68,1.19)*(.91+.09*cos(50*v))
    return tuple(x*k for x in color)+(1.,)

def scale_material():
    m=surface('Moon dust',(.23,.177,.128),.66,.49)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Sheen Weight'].default_value=.161
    p.inputs['Specular IOR Level'].default_value=.24
    tr=next(n for n in nt.nodes if n.type=='BSDF_TRANSLUCENT')
    a=nt.nodes.new('ShaderNodeVertexColor')
    a.layer_name=P+'Scales'
    a.location=(-720,148)
    nt.links.new(a.outputs[0],p.inputs['Base Color'])
    nt.links.new(a.outputs[0],tr.inputs[0])
    # Scales and membrane let part of the light reach the other side.
    out=nt.nodes.get('Material Output')
    old=out.inputs['Surface'].links[0].from_socket
    lp=nt.nodes.new('ShaderNodeLightPath')
    lp.location=(228,516)
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value=(.59,.51,.48,1)
    clear.location=(200,-196)
    m2=nt.nodes.new('ShaderNodeMixShader')
    m2.location=(530,65)
    nt.links.new(lp.outputs['Is Shadow Ray'],m2.inputs[0])
    nt.links.new(old,m2.inputs[1])
    nt.links.new(clear.outputs[0],m2.inputs[2])
    nt.links.new(m2.outputs[0],out.inputs[0])
    out.location=(780,40)
    return m

def loose_scales(g,s,hind):
    """Tipped scales in small overlapping fans at the colour breaks.
    Keep the rubs bald. The ventral side catches the pendant by transmission.
    """
    rnd=random.Random(MOTH_SEED+114+7*s+int(hind))
    for i in range(SCALE_FANS):
        u0=rnd.choice((.23,.66,.83,.92))+rnd.uniform(-.05,.046)
        v0=rnd.uniform(.078,.936)
        side=rnd.choice((1,-1))
        for j in range(5):
            u=u0+rnd.uniform(-.032,.032)
            v=v0+.017*(j-2)+rnd.uniform(-.01,.01)
            if any(ss==s and h==hind and ((u-a)/w)**2+((v-b)/d)**2<1
                   for ss,h,a,b,w,d in WEAR):
                continue
            p=wing_point(u,v,s,hind)
            p.z+=-.042 if side<0 else -.008
            t=(wing_point(u+.032,v,s,hind)-p).normalized()
            t.z=rnd.uniform(.086,.264)*side
            d=V((-t.y,t.x,0))*rnd.uniform(.038,.086)
            end=p+t*rnd.uniform(.223,.404)
            edge=V((0,0,side*.013))
            k=len(g.v)
            pts=(p,p.lerp(end,.7)+d,end+.85*d,end-.81*d,p.lerp(end,.7)-d)
            g.v.extend(pts)
            g.v.extend([pt-edge for pt in pts])
            m=rnd.choice((0,0,2,2,1))
            # Clockwise outline on top, reverse for the dorsal face.
            ring=[k+a for a in (range(4,-1,-1) if side>0 else range(5))]
            g.face(tuple(ring),m)
            g.face(tuple(x+5 for x in reversed(ring)),m)
            for x,y in zip(ring,ring[1:]+ring[:1]):
                g.face((y,x,x+5,y+5),m)


def wing(col,parent,mats,s,hind,rng):
    g=Batch()
    nu,nv=(31,24) if hind else (42,32)
    layer=(nu+1)*(nv+1)
    colors=[]
    def pos(u,v): return wing_point(u,v,s,hind)
    # Build the membrane with a second side and thin rim.
    for i in range(nu+1):
        for j in range(nv+1):
            u,v=i/nu,j/nv
            g.v.append(pos(u,v))
            colors.append(dusted_scale(u,v,s,hind,rng))
    g.v.extend([p-V((0,0,.048)) for p in g.v])
    colors.extend([tuple(t*.86+.011 for t in c[:3])+(1.,) for c in colors])
    edges=[]
    for i in range(nu):
        for j in range(nv):
            a=i*(nv+1)+j
            b=a+nv+1
            face=(a,a+1,b+1,b)
            if s<0: face=face[::-1]
            g.face(face,4)
            g.face(tuple(k+layer for k in reversed(face)),4)
            if i==0: edges.append((a,a+1))
            if i==nu-1: edges.append((b+1,b))
            if j==0: edges.append((b,a))
            if j==nv-1: edges.append((a+1,b+1))
    for a,b in edges:
        ring=(a,b,b+layer,a+layer)
        g.face(ring[::-1] if s>0 else ring,4)
    # Radial and median veins diverge into the scallops.
    for j in range(9):
        pts,r=[],[]
        for k in range(17):
            u=k/16
            v=.013+.971*j/8
            v+=v*(1-v)*(.43*sin(pi*u)*(v-.5)+.075*sin(pi*u*2))
            pts.append(pos(u,v)+V((0,0,.003)))
            r.append(.057*(1-u)+.015)
        g.tube(pts,r,2 if j in (0,8) else 1,5)
    # Ragged silky fringe and bristles. Each is rooted into the edge.
    for j in range(FRINGE):
        u,v=1.,(j+rng.uniform(.05,.95))/FRINGE
        a=pos(u,v)
        axis=(a-pos(.915,v)).normalized()
        length=rng.uniform(.11,.49)*(.8+.36*sin(v*34))
        tip=a+length*axis+V((0,-.07,rng.uniform(-.06,.06)))
        g.tube([a,tip],[rng.uniform(.025,.069),.01],0 if sin(40*v)>-.28 else 2,4)
    loose_scales(g,s,hind)
    name=('Hind' if hind else 'Fore')+('L' if s<0 else 'R')
    ob=g.obj(col,name,mats,parent)
    ob.location=(s*.89,0,.33)
    attr=ob.data.color_attributes.new(name=P+'Scales',type='FLOAT_COLOR',domain='POINT')
    for i,c in enumerate(colors):
        attr.data[i].color=c
    wingbeat(ob,s,hind)

def wingbeat(ob,s,hind):
    basis=ob.shape_key_add(name='At rest')
    flex=ob.shape_key_add(name='Bend under load')
    ob.data.shape_keys.name=P+'Flex '+ob.name[len(P):]
    flex.slider_min=-1.
    for d,ref in zip(flex.data,basis.data):
        x,y,z=ref.co
        d.co.z=z-1.92*(x/15.)**2+.29*(y/6.)
        d.co.y=y-.28*(x/15.)**2
    # Keys at eighth frames preserve the full motion for the shutter
    # even as the wings change tempo. The hindwing follows the forewing.
    for i in range(-8,base.FRAMES*8+9):
        f=i*.125
        a=tau*(f*WING_HZ/base.FPS+.41*sin(f*.155)+.27*cos(f*.193))-.016*hind+.075*s*sin(f*.26)-2.414-.616*exp(-((f-60.)/6.3)**2)
        amp=.866+.115*sin(.256*f)+.068*s*cos(.367*f)
        # Downstroke is broader and a little faster. Delay the tips
        # during the recovery stroke, especially in the braking turn.
        reach=sin(a)+.073*sin(2*a)-.079*exp(-((f-74.)/6.1)**2)
        ob.rotation_euler=(.27*cos(a),-s*(.153+amp*reach),s*.107*cos(a))
        ob.keyframe_insert('rotation_euler',frame=f)
        flex.value=.91*cos(a-.175)
        flex.keyframe_insert('value',frame=f)
    finish_keys(ob,True)
    finish_keys(ob.data.shape_keys,True)

def leg(b,s,i,rng):
    """Three unequal folded pairs. Knees, shin spurs, tarsal segments."""
    y=1.4-i*1.5
    x=(1.77+.231*i)*s
    root=V((s*.74,y,-1.17))
    elbow=V((x,1.78*y-.22,-1.82+rng.uniform(-.15,.15)))
    ankle=V((x+.83*s,y-1.46-.64*i,-2.75+.32*i))
    tip=V((x+.37*s,ankle.y-1.46,-3.66+.55*i))
    b.tube([root,elbow,elbow.lerp(ankle,.8),ankle],[.26,.17,.124,.102],1)
    b.bulb(elbow,(.189,.16,.16),0,8,5)
    b.tube([ankle,ankle+V((s*.189,-.25,-.48))],[.067,.012],0,5)
    for k in range(4):
        a,d=(ankle.lerp(tip,(j+k)/4) for j in (0,1))
        b.tube([a,d],[.099-k*.013,.068-k*.01],2 if k%2 else 1,5)
    b.tube([tip,tip+V((.07*s,.024,-.212))],[.058,.008],1,5)

def antenna(b,s):
    pts=[]
    for k in range(23):
        u=k/22
        pts.append(V(bez((.59*s,3.34,.93),(1.86*s,6.13,2.52),(3.44*s,7.88,2.08),
                         (4.17*s,9.1+.54*s,1.46+.36*s),u)))
    b.tube(pts,[.11-.066*k/22 for k in range(23)],1)
    b.bulb(pts[-1],(.073,.114,.087),2,8,5)
    for i,p in enumerate(pts[2:-1]):
        if i%2:
            b.tube([p,p+V((s*.23,-.04,.15))],[.042,.009],2,4)

def trim_body(body):
    # Independent feelers lag a turn. The abdomen tucks and the feet
    # draw in on the fast traverses, extending as she briefly stalls.
    rest=body.shape_key_add(name='Cruise')
    keys=body.data.shape_keys
    keys.name=P+'Body trim'
    for side in (-1,1,0):
        name=('Left feeler' if side<0 else 'Right feeler') if side else 'Brake'
        pose=body.shape_key_add(name=name)
        pose.slider_min=-1
        for p,basevert in zip(pose.data,rest.data):
            x,y,z=basevert.co
            if side and side*x>0 and y>4.66:
                d=((y-4.66)/5.)**1.61
                p.co.x=x+side*.86*d
                p.co.z=z-1.1*d
            elif not side:
                tail=min(1.,max(0.,(-y-2.15)/6.32))**1.6
                toe=min(1.,max(0.,(-z-1.87)/1.55)) if abs(x)>1.5 else 0
                p.co.z=z-.98*tail-.57*toe
                p.co.y=y+.2*tail+.34*toe
        for f in range(-2,base.FRAMES+4):
            if side:
                pose.value=.48*sin(f*.41+.84*side)+.22*cos(f*.82*side)+.18*sin(f*1.99)
            else:
                velocity=(track(f+1)-track(f-2)).length/3.
                pose.value=min(1.,max(-1.,1.12-91*velocity+.13*cos(.87*f)))
            pose.keyframe_insert('value',frame=f)
    finish_keys(keys)


def moth(co):
    rng=random.Random(MOTH_SEED)
    parent=put(co,'Noctua')
    parent.scale=(.001,)*3
    flight(parent)
    mats=[surface('Pearl grey',(.64,.533,.37),.71,.29),
          surface('Sepia',(.066,.043,.034),.68,.09),
          surface('Fawn',(.19,.136,.099),.68,.18),
          surface('Eye',(.024,.021,.018),.15),scale_material()]
    b=Batch()
    # Segmented, tapering abdomen with alternating silk tufts.
    for j in range(8):
        k=j/7
        r=1.43-.59*k*k
        y=-1.68-.912*j
        z=-.29-.56*k-.61*k*k
        b.bulb((0,y,z),(r,.871-.16*k,r*.89),1 if j%2 else 2,15,8)
        for i in range(7):
            a=(i+rng.random())*tau/7
            p=V((.96*r*cos(a),y,.86*r*sin(a)+z))
            b.tube([p,p+V((.16*cos(a),-.68,.18*sin(a)))],[.093,.011],0 if i%3 else 1,4)
    b.bulb((0,0,0),(1.95,2.74,1.87),2,24,14)
    b.bulb((0,2.7,.15),(1.4,1.54,1.36),1,20,12)
    # Dense swept guard hairs. Round the neck they form a pale ruff.
    for i in range(WOOL):
        n=V((rng.gauss(0,1),rng.gauss(0,1),rng.gauss(0,1))).normalized()
        p=V((n.x*1.87,n.y*2.61,n.z*1.81))
        t=p+n*rng.uniform(.26,.64)+V((0,rng.uniform(-.84,-.45),0))
        color=0 if .33<n.y<.67 else rng.choice((0,1,1,2,2,2))
        b.tube([p,p.lerp(t,.58)+n*.106,t],[.091,.065,.007],color,4)
    # Two soft arcs on the head between the eyes.
    for j in range(137):
        a=rng.uniform(-1.2,1.2)
        k=rng.uniform(.16,1.52)
        d=V((sin(a)*cos(k),sin(k),cos(a)*cos(k)))
        p=V((1.34*d.x,2.7+1.48*d.y,.15+1.34*d.z))
        tip=p+d*rng.uniform(.13,.35)+V((0,-.26,.11))
        b.tube([p,tip],[.072,.008],0 if j%4==0 else 2,4)
    # Spiral proboscis, seen under the palps.
    pts=[]
    for i in range(46):
        a=i*.3
        r=.657-.011*i
        pts.append((0,3.95+r*sin(a),-.76+r*cos(a)))
    b.tube(pts,[.077]*46,2)
    for s in (-1,1):
        b.bulb((1.07*s,3.1,.28),(.71,.89,.827),3,23,14)
        b.tube([(.43*s,3.56,-.5),(.61*s,4.32,-.61),(.59*s,4.59,.17)],[.28,.26,.092],0,9)
        antenna(b,s)
        for i in range(3):
            leg(b,s,i,rng)
        for hind in (True,False):
            wing(co,parent,mats,s,hind,rng)
    trim_body(b.obj(co,'Night velvet',mats[:4],parent))

def mote_mesh(rng,j,mats):
    """Unravelling lint and flakes of ash. Unit sizes before scaling."""
    b=Batch()
    r=(1.,rng.uniform(.47,.92),rng.uniform(.23,.71))
    m=(0,1,3,0,3,4,0,1,0,1,5,0)[j]
    b.bulb((0,0,0),r,m,7,4)
    # Unequal radii of individual flakes and tufts at one or both ends
    b.v=[tuple(a*rng.uniform(.84,1.17) for a in v) for v in b.v]
    if j in (1,4,5,7,10,11):
        for i in range(1+j%3):
            d=1 if i%2 else -1
            tip=V((d*rng.uniform(.97,1.63),rng.uniform(-.63,.8),rng.uniform(-.3,.3)))
            b.tube([(.37*d,0,0),(.8*d,.24,.056),tip],[.21,.097,.022],m,4)
    if j in (3,6,8):
        b.bulb((.72,-.28,0),(.41,.343,.29),0,6,3)
    return mesh('Fleck geometry',b.v,b.f,mats,b.mi)

def yarn_mesh(i,mats):
    """Six near flecks unravelled enough to reveal separate strands in S2."""
    r=random.Random(DUST_SEED+100+i)
    b=Batch()
    a=r.uniform(.14,.61)
    length=r.uniform(1.13,1.72)
    def spine(t):
        return V((length*t,a*t*t,.166*sin(4*t+i)))
    n=16
    for j in range(8):
        phi=tau*j/8
        pitch=r.uniform(4.6,11.3)
        span=r.uniform(1.,1.53)
        strand=[]
        for k in range(n+1):
            t=(k/n*2-1)*span
            p=phi+t*pitch
            spread=(.12+.21*t*t)*(.9+.19*sin(j+t))
            strand.append(spine(t)+V((0,sin(p),cos(p)))*spread)
        b.tube(strand,[.093*max(.085,sin(pi*k/n)**.56) for k in range(n+1)],5 if j%3==0 else 1,4)
    b.tube([spine(1.38*(k/n-.5)) for k in range(n+1)],
           [.237-.21*(2*k/n-1)**2 for k in range(n+1)],1,7)
    return mesh('Carded silk',b.v,b.f,mats,b.mi)


def fibre_mesh(rng,j,mats):
    # Long wisps of hair, cotton tufts, and a few half-unwound twists.
    b=Batch()
    is_hair=j<8
    thick=rng.uniform(.024,.048) if is_hair else rng.uniform(.058,.109)
    m=(1,4,3,0,5,1,5,0,1,0,3,0,1,5,4,1)[j]
    sweep=rng.uniform(-.62,.73)
    bend=rng.uniform(-.42,.42)
    kink=rng.uniform(.024,.168)
    pts=[]
    n=10
    for i in range(n+1):
        u=i/n
        x=u*2-1
        pts.append(V((x,sweep*x*x+kink*sin(u*tau),bend*sin(pi*u)+.053*cos(j+u*9.))))
    b.tube(pts,[thick*(.235+.88*sin(pi*i/n)**.52) for i in range(n+1)],m,6)
    if not is_hair and j%3:
        for i in (3,5,7):
            d=V((.13,rng.uniform(-.23,.26),.21*cos(i*5.4)))
            b.tube([pts[i],pts[i+1]+d*.51,pts[i+2]+d],[.034,.024,.008],m,4)
    return mesh('Loose ends',b.v,b.f,mats,b.mi)

def pollen_mesh(rng,j,mats):
    b=Batch()
    r=(1,.77+.16*sin(3*j),.24+.32*rng.random())
    b.bulb((0,0,0),r,2,8,5)
    b.v=[tuple(a*rng.uniform(.81,1.12) for a in v) for v in b.v]
    for k in range(5+j):
        t=tau*(k+rng.random())/(5+j)
        b.bulb((.9*cos(t),r[1]*.91*sin(t),0),(.184,.116,.123),1 if k%4 else 2,5,3)
    return mesh('Catkin scales',b.v,b.f,mats,b.mi)

def free_air(p):
    """Restrict the entire path, including tumbles, to clear air.
    Extra margin around the macro path for focus pulls and the camera slide.
    """
    x,y,z=p
    low,high=base.DUST_BOX
    if any(q<l+.005 or q>h-.005 for q,l,h in zip(p,low,high)):return False
    if z<1.46 and (x<base.LATHE_XY[1]+.014 or y>base.RACK_XY[2]-.014):return False
    if z<1.22 and x<base.DOME_XY[1]+.032 and y>base.DOME_XY[2]-.032:return False
    if z<1.33 and x>base.PAPERS_XY[0]-.021:return False
    if z<base.TOP+.146:return False
    cam=base.CAM_PATHS['S3'][1]
    if cam[0]-.096<x<base.HEART[0]+.082 and cam[1]-.096<y<base.HEART[1]+.083 and z<cam[2]+.059:
        return False
    # Leave the liquid convection to the steam volume.
    if y>.015 and x>base.TEA[0]-.126 and z<base.TEA_LEVEL[2]+RISE:return False
    return True

def wake(path,flightline):
    """Integrate a brief downwash under the wings at build time.
    The tuft first spins, follows the air down and recovers more slowly.
    Only paths in the wake need extra samples. Reject direct contacts.
    """
    if max(p[2] for _,p,_ in path)<1.26:
        return path
    dv=V((0.,0.,0.))
    displacement=V((0.,0.,0.))
    roll=0.
    strongest=0.
    out=[]
    for (a,p,r),(b,q,s) in zip(path,path[1:]):
        for f in range(a,b):
            u=(f-a)/(b-a)
            point=V(p).lerp(V(q),u)
            delta=point+displacement-flightline[f]
            if delta.length<.026:
                return None
            force=max(0.,1-delta.length/.092)**2
            strongest=max(strongest,force)
            if force>0:
                normal=delta.normalized()
                dv+=V((normal.x,normal.y,-1.18+.38*normal.z))*(.00119*force)
                roll+=normal.x*.5*force
            dv*=.8
            roll*=.928
            displacement=displacement*.965+dv
            if f%2==0:
                pos=point+displacement
                if not free_air(pos):return None
                angle=V(r).lerp(V(s),u)+V((roll,0,.54*roll))
                out.append((f,pos,angle))
    return out if strongest>.002 else path


def particle_path(rng,idx,settling,flightline,upper=False):
    # Positions in three clusters or in interstitial air. The lower
    # end of this cone crosses the view in front of the two domes.
    pocket=(idx//4)%len(POCKETS) if idx%4==0 else None
    for attempt in range(150):
        if upper:
            x,y,z=base.SHADE
            x+=rng.uniform(-.073,.199)
            y+=rng.uniform(-.153,.076)
            z-=rng.uniform(.108,.226)
        elif pocket is not None:
            p0,sigma=POCKETS[pocket]
            x,y,z=[rng.gauss(pos,w) for pos,w in zip(p0,sigma)]
        elif idx%2 or (idx<MOTES and idx%10==2):
            x=rng.uniform(base.DOME_XY[0]+.076,base.TEA_XY[1]-.118)
            y=rng.uniform(base.DUST_BOX[0][1]+.054,base.TOOLS_XY[3]-.043)
            z=base.TOP+rng.uniform(.173,.328)
        else:
            x=rng.gauss(base.SHADE[0]+.108,.157)
            y=rng.gauss(base.SHADE[1]-.087,.128)
            z=rng.uniform(1.245,1.498)
        if not free_air((x,y,z)):continue
        # Shared flow in nearby filaments, varied drag and gravity per grain.
        a=14*x-9*y+13*z+rng.uniform(-.66,.66)
        b=19*y+7.44*z+rng.uniform(-.8,.8)
        speed=rng.uniform(.008,.018)
        fall=rng.uniform(-.004,.01)*settling
        tilt=rng.random()*tau
        yaw=rng.uniform(-pi,pi)
        spin=rng.uniform(.2,2.1)*(-1 if idx%2 else 1)
        path=[]
        for f in range(-6,base.FRAMES+9,6):
            t=(f-60)/base.FPS
            pos=(x-speed*t+.011*cos(1.43*t+a)+.0036*sin(b+t*2.12),
                 y+.014*sin(1.23*t+b)+.005*t*cos(a*.73),
                 z-t*fall+.0126*sin(1.34*t+a)+.0031*cos(2.25*t+b))
            if not free_air(pos):break
            if pos[2]>1.32 and (V(pos)-flightline[f]).length<.032:break
            rot=(tilt+t*spin+.44*sin(t*1.54+a),yaw+.78*cos(t*1.53+b),b-t*(.7+sin(yaw)))
            path.append((f,pos,rot))
        else:
            blown=wake(path,flightline)
            if blown is not None:
                return blown
            # Replacing a path should not reseed any of its neighbours.
            rng=random.Random(DUST_SEED+119*idx+attempt)
    raise ValueError('Could not place mote in free air')

def cotton_fly(col,mats,flightline):
    """Loose lint lifted from a polishing rag, suspended under the rim.
    Each tuft has one twisted core and fans of fine broken fibres.
    """
    rng=random.Random(DUST_SEED+91)
    flow=random.Random(DUST_SEED+92)
    for i in range(TUFTS):
        g=Batch()
        n=rng.randint(6,13)
        length=rng.uniform(1.25,2.17)
        k=rng.uniform(.216,.39)
        wave=rng.uniform(-.24,.33)
        def centre(u):
            return V((u*length,wave*u*u,.069*cos(u*4.6)))
        for j in range(n):
            a=rng.uniform(0,tau)
            t=rng.uniform(-.56,.61)
            skew=V((0,cos(a),sin(a)))
            slope=1 if j%2 else -1
            pts=[]
            for f in range(7):
                u=f/6.
                x=t+u*slope*rng.uniform(.59,.73)
                spiral=V((0,cos(a+4*u),sin(a+4*u)))
                pts.append(centre(x)+skew*k*(u**2*2.1)+k*spiral*.45)
            r=rng.uniform(.041,.082)
            g.tube(pts,[r*(1-.86*(f/6.)**2) for f in range(7)],5 if j%4==0 else 1,4)
        g.tube([centre((j-4)/6) for j in range(9)],[k*(1-.056*(j-4)**2) for j in range(9)],1,7)
        ob=g.obj(col,'Polishing lint %02d'%i,mats)
        ob.scale=(.001,)*3
        for f,pos,rot in particle_path(flow,i,.56,flightline,upper=True):
            ob.location=pos
            ob.rotation_euler=rot
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
        finish_keys(ob)


# Draught through the strip of free air between the bells and the open
# movement. Sparse threads dislodged from the cloth cross a band of fine
# paper chaff from the drawers. Distances here are metres.
DRIFTS = (
    ((-.118,-.045,1.151),(.046,.006,.024), 43),
    (( .073,-.148,1.179),(.035,.033,.051), 32),
    ((-.292,-.165,1.176),(.033,.058,.023), 25),
)
def paper_chaff(j,mats):
    """Folded flake with a rough perimeter, one fraying split and a turn
    in the grain. The two faces catch the window and pendant in succession.
    """
    rng=random.Random(DUST_SEED+800+j)
    g=Batch()
    w=rng.uniform(.32,.84)
    fold=rng.uniform(.13,.71)
    curl=rng.uniform(-.55,.38)
    m=(0,2,1,3,1,1,0,3,2,0,1,1)[j]
    for i in range(6):
        x=i*.4-1
        for k in range(3):
            y=(k-1)*w*(1-.49*x*x)*rng.uniform(.76,1.11)
            if i==1+j%4 and k==2: y*=.31
            g.v.append(V((x+rng.uniform(-.107,.102),y+.17*x*x,
                          curl*x*x+fold*abs(y)+.22*x*y+.035*rng.random())))
            if k and i:
                a=i*3+k
                g.face((a-4,a-1,a,a-3),m)
    faces=g.f.copy()
    g.v.extend([v-V((0,0,.091)) for v in g.v])
    for face in faces:
        g.face(tuple(a+18 for a in reversed(face)),m)
    edge=[0,3,6,9,12,15,16,17,14,11,8,5,2,1,0]
    for a,b in zip(edge,edge[1:]):
        g.face((b,a,a+18,b+18),1 if j%3 else m)
    p=g.v[17]
    g.tube([p,p+V((.24,.11,.05)),p+V((.58,.056,.16))],[.081,.054,.009],1,4)
    return mesh('Deckle',g.v,g.f,mats,g.mi)

def teased_end(j,mats):
    # Several loose turns in a broken strand of cotton. Stray filaments
    # cling near the root and fan out at the end.
    rng=random.Random(DUST_SEED+941+j)
    g=Batch()
    length=rng.uniform(1.03,1.86)
    bend=rng.uniform(-.76,.64)
    twist=rng.uniform(3.4,7.2)
    def spine(t):
        return V((length*t,bend*t*t+.087*sin(4*t),.23*sin(t*twist*.64)))
    n=13
    m=0 if j%3==2 else 1
    g.tube([spine(2*k/n-1) for k in range(n+1)],
           [.022+.103*max(0.,sin(pi*k/n))**.71 for k in range(n+1)],m,6)
    for i in range(3+j%3):
        phi=i*2.12
        pts=[]
        for k in range(n+1):
            u=k/n
            p=phi+twist*u
            r=.089+(.08+.2*sin(i+2.5)**2)*u**3
            t=-.77+u*(1.65+.35*cos(phi*5.4))
            pts.append(spine(t)+V((0,r*sin(p),r*cos(p))))
        g.tube(pts,[.062*(1-.93*(k/n)**2) for k in range(n+1)],1 if i%2 else m,4)
    return mesh('Frayed twist',g.v,g.f,mats,g.mi)

def cotton_breath(ob,phase):
    """A few loose ends open and close as the fibre tumbles. The fibres
    share the motion of the clump at the root and lag it at the tips."""
    rest=ob.shape_key_add(name='Coiled')
    key=ob.shape_key_add(name='Tease apart')
    key.slider_min=-1.
    ob.data.shape_keys.name=ob.name+' flex'
    for a,b in zip(rest.data,key.data):
        x,y,z=a.co
        weight=min(1.,abs(x)*.88)**2
        b.co.y=y+(x*.18+.16*y)*weight
        b.co.z=z+(.237+.21*z)*weight
    for f in range(-2,126,3):
        t=f/base.FPS
        key.value=.52*sin(4.57*t+phase)+.27*cos(t*6.5-.46*phase)+.18*sin(10*t+2.5*phase)
        key.keyframe_insert('value',frame=f)
    finish_keys(ob.data.shape_keys)

def loose_down(col,mats):
    """Fluff in warm air in front of the bells. Irregular wisps of wadding
    from the polishing rag. Soft, spidery edges around a dense bent knot."""
    rng=random.Random(DUST_SEED+2482)
    for i in range(12):
        g=Batch()
        turns=rng.uniform(3.,6.)
        bend=rng.uniform(.1,.55)
        length=rng.uniform(.68,1.26)
        def along(x):
            return V((length*x,.18*sin(turns*x),bend*x*x))
        for j in range(9+i%6):
            phi=j*2.4
            reach=rng.uniform(.69,1.55)
            angle=rng.uniform(-1.,1.)
            start=rng.uniform(-.41,.44)
            drift=rng.uniform(.24,.58)
            pts=[]
            for k in range(10):
                u=k/9.
                x=start+reach*u*(1 if j%2 else -1)
                a=phi+angle*u*1.75
                r=(.097+.025*sin(8*x+phi))*(1+2.7*u*u)
                v=V((0,r*cos(a),r*sin(a)))
                pts.append(along(x)+v+V((0,u**3*drift*cos(phi),0)))
            thick=rng.uniform(.031,.067)
            g.tube(pts,[thick*(1-.89*(k/9)**2) for k in range(10)],0 if j%5==0 else 1,4)
        g.tube([along((j-6)/8) for j in range(13)],
               [.154-.14*((j-6)/6)**2 for j in range(13)],1 if i%3 else 0,7)
        ob=g.obj(col,'Airborne wadding %02d'%i,mats)
        size=rng.uniform(.00076,.00112)
        ob.scale=(size,)*3
        ob.visible_shadow=False
        phase=rng.random()*tau
        cotton_breath(ob,phase)
        # Distinct little groups over the lathe side and between the
        # bells, at different depths in the same gently lifting current.
        for attempt in range(120):
            if i<6:
                x,y=rng.uniform(-.346,-.264),rng.uniform(-.197,-.093)
                depth=.017
            else:
                x,y=rng.uniform(-.253,-.036),rng.uniform(-.05,-.04)
                depth=.006
            z=rng.uniform(1.099,1.207)
            path=[]
            drag=rng.uniform(.007,.019)
            fall=rng.uniform(.002,.009)
            for f in range(-4,129,4):
                t=(f-60)/base.FPS
                a=phase+t*1.74
                p=(x-drag*t+.012*sin(a),
                   y+depth*cos(t*.86+phase),
                   z+.026*sin(1.14*t+12*x)+.009*cos(a)-fall*t)
                if not free_air(p):break
                path.append((f,p,(phase+1.27*t+.32*sin(a),.86*cos(a*.7),.47*sin(a)+.54*t)))
            else:break
        else:raise ValueError('No clear path for wadding')
        for f,p,angles in path:
            ob.location=p
            ob.rotation_euler=angles
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
        finish_keys(ob)


def cone_drift(col):
    mats=[surface('Flax tow',(.61,.423,.244),.47,.37),
          surface('Polishing gauze',(.819,.746,.592),.62,.45),
          surface('Ochre paper',(.55,.333,.109),.55,.36),
          surface('Faded blue rag',(.32,.375,.407),.68,.4)]
    for i,mat in enumerate(mats):
        p=mat.node_tree.nodes.get('Principled BSDF')
        p.inputs['Sheen Weight'].default_value=(.34,.42,.064,.31)[i]
        p.inputs['Sheen Roughness'].default_value=.48
    loose_down(col,mats)
    chips=[paper_chaff(j,mats) for j in range(12)]
    ends=[teased_end(j,mats) for j in range(9)]
    rng=random.Random(DUST_SEED+449)
    for pocket,(centre,width,count) in enumerate(DRIFTS):
        for j in range(count):
            loose=j%6==1
            seed=rng.uniform(0,tau)
            rate=rng.uniform(.49,1.74)
            handed=1 if j%2 else -1
            # The whole stream eddies up and to the left. Coarser
            # fragments drop faster. Longer filaments lag the turn.
            for attempt in range(120):
                x,y,z=[rng.gauss(p,w) for p,w in zip(centre,width)]
                radius=rng.uniform(.002,.014)
                slip=rng.uniform(.007,.018)
                fall=rng.uniform(.0006,.007)*( .42 if loose else 1.)
                path=[]
                for f in range(-5,130,5):
                    t=(f-60)/base.FPS
                    a=1.64*t+seed+pocket
                    v=.024*sin(1.01*t+.83*pocket+6*x)
                    flutter=.15*sin(3.2*t+seed)
                    p=(x-slip*t+radius*cos(a)+.004*sin(3*seed+2.75*t),
                       y+(.0036 if pocket==0 else .014)*sin(a*.79+2*y),
                       z+v*.48+radius*sin(a)-fall*t+.002*cos(3.15*t+seed))
                    if not free_air(p) or p[2]>1.29:break
                    path.append((f,p,(seed+handed*t*rate+flutter,
                                     .52*cos(a)+.14*sin(2.6*t)+.3*sin(seed*4),
                                     seed+rate*t*.78+.56*cos(a+1.1))))
                else:break
            else:raise ValueError('No clear path for paper chaff')
            if loose:
                ob=put(col,'Broken cotton',rng.choice(ends))
                r=rng.uniform(.00076,.00127)
            else:
                ob=put(col,'Chaff',rng.choice(chips))
                r=.000196+.000407*rng.random()**1.26
            ob.scale=(r,r*rng.uniform(.72,1.27),r*rng.uniform(.71,1.24))
            ob.visible_shadow=False
            for f,p,rot in path:
                ob.location=p
                ob.rotation_euler=rot
                ob.keyframe_insert('location',frame=f)
                ob.keyframe_insert('rotation_euler',frame=f)
            finish_keys(ob)


def dust(col):
    rng=random.Random(DUST_SEED)
    mats=[surface('Ash',(.39,.353,.308),.67,.47),
          surface('Cotton',(.818,.775,.648),.49,.53),
          surface('Pollen',(.847,.599,.24),.29,.24),
          surface('Slate',(.25,.26,.24),.72,.36),
          surface('Sisal',(.51,.312,.201),.51,.19),
          surface('Linen',(.65,.56,.432),.57,.4)]
    flightline={f:track(f) for f in range(-6,base.FRAMES+7)}
    cotton_fly(col,mats,flightline)
    flecks=[mote_mesh(rng,j,mats) for j in range(12)]
    loose=[fibre_mesh(rng,j,mats) for j in range(16)]
    gold=[pollen_mesh(rng,j,mats) for j in range(8)]
    # Independent streams keep the trajectories intact through mesh edits.
    rng=random.Random(DUST_SEED+1)
    flow=random.Random(DUST_SEED+2)
    for i in range(MOTES+FIBRES+POLLEN):
        if i<MOTES:
            name,me,drag='Dust',rng.choice(flecks),.92
            r=.000096+.000178*rng.random()**1.34
            if i<LINT:
                r=rng.uniform(.000407,.000561)
                me=yarn_mesh(i,mats)
                drag=1.42
        elif i<MOTES+FIBRES:
            long=i<MOTES+HAIRS
            name,me,drag='Fibre',rng.choice(loose[:8] if long else loose[8:]),.76
            r=rng.uniform(.00111,.00198) if long else rng.uniform(.000446,.00096)
        else:
            name,me,drag='Catkin',rng.choice(gold),1.23
            r=rng.uniform(.000212,.00039)
        ob=put(col,name+' %03d'%(i+1),me)
        # The separate sub-millimetre strands are porous. Keep the
        # backlit side luminous with just transmitted practical light.
        ob.visible_shadow=False
        if i>=MOTES and i<MOTES+FIBRES:
            r*=1.18 if long else 1.29
        elif i<LINT:
            r*=1.36
        elif i>=MOTES+FIBRES:
            r*=1.21
        elif i%7 in (0,3):
            r*=1.34
        ob.scale=(r,r*rng.uniform(.82,1.14),r*rng.uniform(.77,1.06))
        for f,pos,rot in particle_path(flow,i,drag,flightline):
            ob.location=pos
            ob.rotation_euler=rot
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
        finish_keys(ob)

# Steam field. Distances below are in cm in local cup space. This is a continuous
# heterogeneous scattering medium. The mesh is only an integration boundary.
class Field:
    def __init__(self,nt):
        self.nt=nt
        self.depth={}
        self.rows={}
    def node(self,suffix,*values,op=None,label=''):
        n=self.nt.nodes.new('ShaderNode'+suffix)
        if op: n.operation=op
        if label: n.label=label
        depth=0
        for i,v in enumerate(values):
            if v is None: continue
            if isinstance(v,(float,int,tuple)):
                n.inputs[i].default_value=v
            else:
                self.nt.links.new(v,n.inputs[i])
                depth=max(depth,self.depth[v.node]+1)
        self.depth[n]=depth
        row=self.rows.get(depth,0)
        n.location=(depth*206-3700,-row*325)
        self.rows[depth]=row+1
        return n
    def calc(self,op,a,b=None,c=None,clamp=False):
        n=self.node('Math',a,b,c,op=op)
        n.use_clamp=clamp
        return n.outputs[0]
    def add(self,a,b): return self.calc('ADD',a,b)
    def sub(self,a,b): return self.calc('SUBTRACT',a,b)
    def mul(self,a,b): return self.calc('MULTIPLY',a,b)
    def mad(self,a,b,c,clamp=False): return self.calc('MULTIPLY_ADD',a,b,c,clamp=clamp)
    def sq(self,a): return self.mul(a,a)
    def sin(self,a): return self.calc('SINE',a)
    def cos(self,a): return self.calc('COSINE',a)
    def tex(self,x,y,z,scale,detail,rough):
        xyz=self.node('CombineXYZ',x,y,z)
        n=self.node('TexNoise',xyz.outputs[0])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]
    def sheet(self,d,k):
        return self.sq(self.mad(self.calc('ABSOLUTE',d),-k,1,True))

def peeled_steam(g,h,u,v,z,q,gust,shred):
    # Six small, slower eddies peel away on alternate sides. A rolled
    # sheet in each cell, not solid puffs. The weighting is zero well
    # before the field wraps so an eddy can't pop in mid-air.
    add,sub,mul,mad,sq,sine,cosine=g.add,g.sub,g.mul,g.mad,g.sq,g.sin,g.cos
    period=RISE*100/EDDIES
    phase=mad(q,.778,mad(z,.222,add(mul(gust,.35),mul(v,.148))))
    dz=sub(g.calc('FLOORED_MODULO',add(phase,period*.5),period),period*.5)
    cell=mul(sub(phase,dz),1/period)
    side=cosine(mul(pi,cell))
    wobble=sine(mad(cell,2.88,mul(gust,1.3)))
    offset=mad(wobble,.47,mad(h,2.23,2.16))
    dx=add(sub(u,mul(offset,side)),mad(shred,.64,mul(gust,-.5)))
    # Elliptic rolls of different sizes, thin on the outer flank.
    radius=mad(sq(dx),1.16,sq(mad(shred,.36,dz)))
    weight=mad(radius,mad(wobble,.061,-.373),1,True)
    spin=mul(side,mul(weight,mad(wobble,1.21,3.78)))
    sheet=add(mul(dx,cosine(spin)),mad(dz,sine(spin),mul(side,.38)))
    wisp=g.sheet(sheet,1.86)
    fade=mul(mad(h,9,-.43,True),mad(sq(dz),-.192,1,True))
    return mul(fade,mul(weight,wisp))


def steam_material():
    m=bpy.data.materials.new(P+'Tea vapour')
    m.use_nodes=True
    m.cycles.volume_step_rate=.83
    nt=m.node_tree
    nt.nodes.clear()
    g=Field(nt)
    add,sub,mul,mad,sq,sine,cosine=g.add,g.sub,g.mul,g.mad,g.sq,g.sin,g.cos
    tc=g.node('TexCoord')
    pos=g.node('VectorMath',tc.outputs['Object'],(100,100,100),op='MULTIPLY')
    x,y,z=g.node('SeparateXYZ',pos.outputs[0]).outputs
    clock=g.node('Value',label='Seconds in draught').outputs[0]
    for f in (0,base.FRAMES+2):
        clock.default_value=f/base.FPS
        clock.keyframe_insert(data_path='default_value',frame=f)
    finish_keys(nt,True)
    h=mul(z,1/(100*RISE))
    u=mad(sq(h),100*PEEL,x)
    v=mad(h,-.65,y)
    # Fade to zero well inside the swept mesh and before the china.
    foot_cm=FOOT*100-.35
    du=g.calc('DIVIDE',u,mad(h,3.9,foot_cm))
    dv=g.calc('DIVIDE',v,mad(h,1.35,foot_cm))
    taper=mad(add(sq(du),sq(dv)),-1,1,True)
    fade=mul(mad(z,1.05,0,True),mad(h,-1.18,1.18,True))
    # A wavering column in a cross-current. The retarded coordinate q
    # advects each of the rolls slightly faster as it warms and billows.
    buoyancy=mad(sine(mul(clock,2*tau/5)),.39,mad(clock,-100*LIFT,z))
    # Hot air nearer the cold window turns over sooner. A small shear
    # across the cup lets us see the edges of the folded surfaces.
    q=add(mad(v,.24,buoyancy),mul(sine(mad(h,pi,-.13)),.82))
    drift=mad(q,.251,mul(clock,-.42))
    gust=sine(mad(q,.46,mad(sine(drift),1.65,mul(clock,-.38))))
    noise=g.tex(u,mul(v,.22),mul(q,.58),.246,2.1,.51)
    a=mad(sub(noise,.5),mad(h,4.4,1.8),sub(u,mul(gust,mad(h,2.66,.23))))
    b=mad(cosine(drift),.59,v)
    # Roll alternating edges inwards. The spin vanishes before a slot
    # changes side. Erosion is shared by the sheets so fine strands cohere.
    lace=g.tex(add(mul(u,1.3),STEAM_SEED*.037),mul(b,.17),mul(q,.73),.58,2.8,.5)
    torn=mul(sub(lace,.5),mad(h,2.13,.47))
    # The high part of the plume leans further across when the
    # draught freshens. Ripples are finer at the interface with dry air.
    lean_air=mul(sine(mad(clock,1.26,mad(h,-1.47,1.02))),mul(sq(h),1.84))
    a=add(add(a,lean_air),torn)
    stream=add(q,mad(sine(mad(q,.29,mul(clock,.31))),1.1,mad(v,.099,torn)))
    dz=sub(g.calc('FLOORED_MODULO',add(stream,3.5),7),3.5)
    side=cosine(mul(sub(stream,dz),pi/7))
    core=mul(side,mad(sine(drift),.66,1.64))
    dx=sub(a,core)
    r2=add(sq(dx),sq(dz))
    power=mul(mad(h,1.9,3.37),mad(sine(mad(q,.245,mul(clock,.88))),.37,1.))
    # No large rolled vortices until the rising sheets have cleared
    # the lip. Stagger their onset with the cooler air above the tea.
    develop=mad(z,.217,mad(noise,.39,-.139),True)
    spin=mul(mul(side,mul(power,develop)),sq(mad(r2,-.093,1,True)))
    xi=add(core,sub(mul(dx,cosine(spin)),mul(dz,sine(spin))))
    qi=add(sub(q,dz),add(mul(dx,sine(spin)),mul(dz,cosine(spin))))
    # The low veil sheds thinner sheets of condensation along the
    # boundary where dry air is drawn in. They are intermittent, travelling
    # at different rates before coiling into the main stem of the plume.
    # Shape in 3D so the wisps still split when seen from the doorway.
    convection=mad(clock,-1.62,mad(z,.83,mad(v,.21,mul(noise,4.8))))
    gap=mad(sine(mad(q,.67,mul(clock,1.3))),.38,2.29)
    ox=mad(sine(convection),.54,mad(sq(b),.047,mad(z,.112,u)))
    skirt=add(g.sheet(add(ox,gap),2.43),
              g.sheet(sub(mad(sine(mad(q,.5,1.3)),.94,ox),gap),2.09))
    skirt=mul(mul(skirt,mad(z,-.131,1.,True)),mad(lace,2.8,-.48,True))
    # Three translucent folds, different wavelengths and depth slopes.
    axis=add(xi,mad(sq(b),.041,mul(sine(mad(qi,.44,mul(clock,.67))),.97)))
    lead=g.sheet(axis,2.41)
    near=g.sheet(add(xi,mad(b,.104,mad(sine(mad(qi,.63,1.63)),.87,1.49))),1.96)
    far=g.sheet(add(xi,mad(b,-.128,mad(sine(mad(qi,.34,-1.11)),1.15,-1.41))),1.64)
    # Fine bright edge with the occasional unravelling strand at the
    # lip of a roll. Bend and shear it into a wisp higher up.
    lean=mad(sine(mad(qi,1.24,xi)),.21,mad(lace,1.,.085))
    thread=g.sheet(sub(mad(b,-.059,axis),lean),3.91)
    lead=mad(thread,mad(sine(mad(qi,.89,drift)),.37,.58),mul(lead,1.32))
    # Thin the outer folds in four irregular places at any one time.
    rag=mad(sine(mad(qi,tau*TEARS/(100*RISE),mad(xi,1.21,mul(lace,7.3)))),.44,.93,True)
    ribs=mad(mad(far,.69,mul(near,.81)),rag,lead)
    plumes=peeled_steam(g,h,u,v,z,q,gust,torn)
    veil=mad(sq(xi),-.067,1,True)
    # A low, hazy layer rolls across the tea. Tiny shreds at higher
    # altitude stretch away from the denser, brighter centre.
    hair=g.tex(xi,mul(b,.36),mul(qi,.38),1.12,2.2,.48)
    fleck=mad(hair,4.,-.93,True)
    drip=mad(sine(mad(qi,.9,xi)),.21,1)
    haze=mad(sq(mad(z,-.325,1,True)),.212,.058)
    fine=mad(ribs,.99,mad(skirt,1.51,mul(veil,haze)))
    body=mul(fine,mul(mad(fleck,.84,.25),drip))
    # Cooler fresh air tears the top threads across their width.
    disperse=mad(sq(h),mad(lace,2.64,-1.245),1.,True)
    body=mul(body,disperse)
    gain=g.node('Value',label='Plume strength').outputs[0]
    gain.node.name=P+'Steam density'
    gain.default_value=STEAM_DENSITY
    d=mul(mul(taper,fade),mul(mad(plumes,.82,body),gain))
    gain.node.location=(d.node.location.x-426,d.node.location.y+265)
    vol=g.node('VolumeScatter',(1.,.939,.855,1.),d,.21,label='Suspended droplets')
    g.node('OutputMaterial',None,vol.outputs[0])
    return m

def steam(col):
    x,y,z=base.TEA_LEVEL
    b=Batch()
    n,steps=24,18
    for j in range(steps+1):
        h=j/steps
        # Keep the integration cap 60 microns off the liquid to avoid
        # coplanar rays. The density origin is the surveyed tea level.
        height=max(.000060,RISE*h)
        for k in range(n):
            t=tau*k/n
            b.v.append((-PEEL*h*h+(FOOT+.041*h)*cos(t),
                        .0065*h+(FOOT+.014*h)*sin(t),height))
            i=j*n+k
            l=j*n+(k+1)%n
            if j: b.face((i-n,l-n,l,i))
    b.face(tuple(range(n-1,-1,-1)))
    b.face(tuple(range(n*steps,n*(steps+1))))
    ob=b.obj(col,'Curls above the tea',[steam_material()])
    ob.location=(x,y,z)
    ob.display_type='WIRE'

def build():
    col=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(col)
    bicycle(col)
    moth(col)
    dust(col)
    cone_drift(col)
    steam(col)
