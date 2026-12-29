"""Starboard intercom drop for Four seconds.

Aircraft coordinates in metres. The little turned profiles use millimetres,
+z out from the socket or along the flex, measured down from the ceiling
coupler. The pose solver runs only at build. No lookup of CREW or SHELL.

FERRULE, SLEEVE, NICK and REPAIR are stations along the hanging axis.
The six-turn service curl in COIL adds about .25 m to the cut length.
SWING and RELEASE set travel in _free(). Arm clearance also depends
on the shallow set at 962 mm in _fair(). All moving finishes travel in
rest coordinates. The ear, lead and ferrule use local shot time.
"""
import math
from math import sin, cos, tau, pi, exp
import bpy
import numpy as np
from mathutils import Vector, Matrix
import base
import shared
import craft
import sim

ID = 'LIFE_'
SEED = 376
STUDS = (-18.45,18.45)
SCREWS = len(STUDS)
CRIMPS = BOOTS = 2
RIBS = (7, 5)
KNURL = 26
TAIL_LENGTH, TAIL_STEPS = 36., 46
LACE_PHI = .825
THREADS = 7
TAPE_TURNS = 2.46
JACKET_R = 3.56
FERRULE = 531.0                        # along cable in mm
SLEEVE = FERRULE-38.
NICK = FERRULE+68.
REPAIR = 684.0
# Tight turns need more rings along the cable than around it.
SIDES = 22
COIL = (144., 298.)       # axial location in mm below the overhead
COIL_TURNS = 6.37
RINGS = 295
PROFILE = 32
N_POSE = 400
M = .001
AXIS_X = np.array((1.,0.,0.))
AXIS_Y = np.array((0.,1.,0.))
DOWN = np.array((0.,0.,-1.))
INBOARD = -AXIS_Y
JACK_END = np.array(base.JACK) + DOWN*.025
# The grip is cranked a little down and toward the windscreen. The
# metal seating flange stays parallel to the ear cup.
HINGE = 9.65
EAR_AXIS = np.array((-.592,-.567,-.574))
EAR_AXIS /= np.linalg.norm(EAR_AXIS)
EAR_END = np.array(base.EAR) + M*(HINGE*INBOARD+(25.-HINGE)*EAR_AXIS)
# Cast into the jacket, curving onto the shoulder side of the free U.
BEND = np.array(base.EAR) + (-.020,-.087,-.069)
# First half swing, return, then a very small afterturn. Guide travels
# in mm (athwartships, fore/aft lag) and ferrule rotation in degrees.
SWING = [
    (1,0.,0.,-7.5), (7,.63,.43,-7.6), (14,5.60,3.5,-6.8),
    (22,18.07,8.7,-2.), (28,26.1,9.,9.1), (33,28.7,5.8,17.6),
    (38,22.36,2.2,19.8), (43,9.45,-1.1,11.), (48,3.26,-2.1,1.3),
    (52,6.91,-1.1,-4.8), (57,11.58,.3,-3.5), (62,11.04,.1,1.1),
    (70,10.48,-.1,.42), (77,10.63,0.,-.1), (85,10.61,0.,.07), (93,10.61,0.,.06)]
# The return keeps some of its outward bow after the head settles.
# With the shallow set above it this leaves a gap at both setting knobs.
RELEASE = [(1,0.),(28,0.),(35,2.2),(43,11.6),(51,18.65),
           (57,22.24),(66,25.9),(70,26.16),(93,26.05)]
FRAMES = sorted(set(range(1,76)) | {f for f,d in base.EAR_KEYS} |
                {f for f,*_ in SWING} | {f for f,d in RELEASE})


def _unit(a):
    return a/np.linalg.norm(a,axis=-1,keepdims=True)


def _arc(p):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]


def _interp(x,s,p):
    return np.stack([np.interp(x,s,c) for c in p.T],axis=-1)


def _ease(u, knots):
    """Shape preserving C1 interpolation with stationary ends."""
    t,y = np.array(knots,dtype=float).T
    u = np.clip(u,t[0],t[-1])
    slopes = np.diff(y)/np.diff(t)
    g = np.zeros_like(y)
    for i,(a,b) in enumerate(zip(slopes,slopes[1:]),1):
        if a*b>0: g[i]=2*a*b/(a+b)
    i = np.clip(np.searchsorted(t,u)-1,0,len(t)-2)
    h = t[i+1]-t[i]
    v = (u-t[i])/h
    return (y[i] + (y[i+1]-y[i])*v*v*(3-2*v)
            + h*v*(1-v)*((1-v)*g[i]-v*g[i+1]))


def _travel(f,axis):
    # Distribute reversals over the time it takes to load the rubber.
    v = _ease(f+np.arange(-3,4),[(p[0],p[axis]) for p in SWING])
    return np.dot(v,[1.,5.,12.,16.,12.,5.,1.])/52.


def _free(offset, sway, lag, lxz, follow=0., release=0.):
    """Sag of the long span. Lateral set threads the flex between arm and board."""
    a,b = JACK_END,BEND+offset
    # Gravity in the aircraft XZ plane, then allow for the permanent lateral
    # set of the vulcanised cord and the bend over the ear boot.
    xz = np.array(sim._catenary(b[0]-a[0],b[2]-a[2],lxz,N_POSE)) + a[[0,2]]
    t = _arc(xz)
    t /= t[-1]
    x,z = xz.T
    s = base.LEAD_LOW.y
    y = _ease(t,[(0,a[1]),(.10,a[1]+.006),(.278,s+.031),
                 (.435,s+.009),(.575,s-.016),(.65,s+.002),
                 (.746,s+.059),(.831,s+.084),(.899,s+.0775),
                 (.962,s+.0825),(1.,BEND[1])])
    y += offset[1]*t**3
    # The earpiece pulls inboard. The belly follows the acceleration
    # with inertia. The outward set by the upper arm draws in first.
    y -= M*sway*_ease(t,[(0,0),(.2,.22),(.45,.84),(.656,1.015),
                         (.709,.84),(.795,.315),(.847,.09),(.925,.076),(1,0)])
    # A slight outward bow below the jack straightens with the lean.
    # The heavy connector follows the lower loop by another tenth of a second.
    y += offset[0]*_ease(t,[(0.,0.),(.32,.52),(.424,.445),(.559,-.16),(.65,0.),(1.,0.)])
    y += M*(sway-follow)*_ease(t,[(0.,0.),(.23,.32),(.434,.8),(.65,0.),(1.,0.)])
    y += .54*offset[0]*_ease(t,[(0.,0.),(.655,0.),(.745,.56),
                          (.829,.89),(.889,.976),(.94,.48),(1.,0.)])
    # The smaller return eases inboard last as the ear comes to rest.
    y -= release*_ease(t,[(0.,0.),(.658,0.),(.741,.45),(.806,.862),(.876,1.),
                         (.917,.88),(.969,.54),(1.,0.)])
    x += M*lag*np.sin(pi*t)**2*t*2
    x += _ease(t,[(0.,0.),(.46,.015),(.621,.038),(.677,.025),(.78,-.011),
                  (.887,-.033),(1.0,-.044)])
    # A lopsided set near the crimp, where the drop holds a little more weight.
    v = t*lxz
    env = np.sin(t*pi)**2
    x += env*(.0017*np.sin(16*t)+.0054*np.exp(-((v-FERRULE*M-.036)/.062)**2))
    y += env*(.00135*np.sin(19*t+1.)-.0048*np.exp(-((v-FERRULE*M-.046)/.046)**2))
    # Ease a short length out of the axial socket.
    x -= (x[1]-x[0])/(t[1]-t[0])*t*np.exp(-t/.022)
    p = np.stack((x,y,z),axis=1)
    # Carry the last turn down past the shoulder instead of letting
    # the boot put a hard corner in the jacket. Both ends stay tangent.
    prev,b = _interp(np.array([.934,.94]),t,p)
    p = np.vstack((p[t<.94],b))
    c = EAR_END+offset
    k = _unit(b-prev)
    r = np.linspace(0,1,57)[1:,None]
    reach = np.linalg.norm(c-b)
    tip = ((1-r)**3*b+3*r*(1-r)**2*(b+.451*reach*k)+
           3*r**2*(1-r)*(c+.318*reach*EAR_AXIS)+r**3*c)
    return _fair(np.vstack((p,tip)), sway, lag)


def _fair(p, sway, lag):
    # Elastic stiffness rounds off changes of curvature. The two plugs set
    # the end tangents and the centre of the little ferrule stays straight.
    arc = _arc(p)
    s = np.linspace(0,arc[-1],N_POSE*2)
    ds = s[1]
    v = _interp(s,arc,p)
    r = round(.064/ds)
    weights = np.exp(-.5*(np.arange(-r,r+1)*ds/.021)**2)
    smooth = np.stack([np.convolve(c,weights/weights.sum(),'valid') for c in v.T],axis=1)
    # Blend out before reaching the rigid end connections.
    inside = s[r:-r]
    w = _ease(inside,[(0.,0.),(.07,0.),(.135,1.),(arc[-1]-.14,1.),(arc[-1]-.072,0.)])
    v[r:-r] += (smooth-v[r:-r])*w[:,None]
    s = _arc(v)
    # Shallow bends where the lead was wound up for stowage, and a
    # shorter dog-leg just below the joiner. Give slightly under tension.
    def bend(center,spread):
        return np.exp(-((s/M-center)/spread)**2)
    pull = sway*.027 + .021*lag
    v[:,1] += M*((2.44-.62*pull)*bend(346,41) - 2.42*bend(433,26)
                 - (4.13-.85*pull)*bend(581,24) + 2.23*bend(644,33)
                 - 3.21*bend(750,37) + (2.12+.64*pull)*bend(853,32)
                 - (7.45+.75*pull)*bend(962,62) - 5.65*bend(1056,47)
                 + 1.98*bend(1132,30))
    # Cast in the loop below the old wrap. The outside flattens on the
    # way up, just inside the shoulder. Keep the plug tangent untouched.
    v[:,0] += M*(2.86*bend(410,56) - 1.95*bend(650,25)
                 + (3.77-.5*pull)*bend(762,36) - 1.56*bend(902,38))
    v[:,2] += M*(2.35*bend(795,26)-2.97*bend(849,39))
    s = _arc(v)
    z = s-FERRULE*M
    a,b = _interp(np.array([-.019,.019]),z,v)
    line = (a+b)*.5 + _unit(b-a)*z[:,None]
    w = _ease(abs(z),[(0,1.),(.023,1.),(.056,0.)])
    return v + w[:,None]*(line-v)


def _cut_length():
    # Cut once at rest. Solve for the specified low point.
    l = 1.16
    for _ in range(5):
        p = _free(np.zeros(3),0.,0.,l)
        l += 1.83*(p[:,2].min()-base.LEAD_LOW.z)
    return _arc(p)[-1],l


class Pose:
    """A cord with a fixed cut length. Sections are indexed by material distance."""
    def __init__(self,f,offset,length,lxz):
        self.f = f
        self.roll = math.radians(_travel(f,3))
        sway,lag = _travel(f,1),_travel(f,2)
        follow = _travel(f-2.4,1)
        release = M*_ease(float(f),RELEASE)
        for _ in range(4):
            p = _free(offset,sway,lag,lxz,follow,release)
            s = _arc(p)
            lxz += length-s[-1]
        self.s = s/M
        self.p = p
        self.t = _unit(np.gradient(p,axis=0))
        self.t[0] = DOWN
        self.t[-1] = -EAR_AXIS
        self.x = _unit(np.cross(self.t,AXIS_Y))

    def basis(self,z):
        center = _interp(z,self.s,self.p)
        t = _unit(_interp(z,self.s,self.t))
        x = _unit(_interp(z,self.s,self.x))
        # At the ear boot, +z follows the angled plug back to the cup.
        return center,x,np.cross(t,x),t

    def sweep(self,local):
        u,v,z = local.T
        c,x,y,t = self.basis(z)
        # The crimp can't slide on the rubber. Carry its rotation into the
        # adjacent jacket, with the twist lost gradually before each boot.
        w = np.clip((np.abs(z-FERRULE)-25.)/335.,0.,1.)
        twist = self.roll*(1.-w*w*(3.-2.*w))
        u,v = u*np.cos(twist)-v*np.sin(twist),u*np.sin(twist)+v*np.cos(twist)
        return c + M*(u[:,None]*x + v[:,None]*y)

    def carrier(self,z,roll=0.):
        c,x,y,t = self.basis(z)
        q = Matrix((x,y,t)).transposed() @ Matrix.Rotation(roll,3,'Z')
        return c,q.to_quaternion()


class Parts:
    def __init__(self):
        self.col = bpy.data.collections.new('LIFE')
        bpy.context.scene.collection.children.link(self.col)
        self.mats = _materials()

    def add(self,name,data=None,parent=None,loc=(0,0,0),axis=None):
        ob = bpy.data.objects.new(ID+name,data)
        self.col.objects.link(ob)
        ob.parent = parent
        ob.location = loc
        if axis is not None:
            ob.rotation_mode = 'QUATERNION'
            ob.rotation_quaternion = Vector((0,0,1)).rotation_difference(Vector(axis))
        if data is None: ob.empty_display_size=.014
        return ob

    def mesh(self,name,verts,faces,finish,parent=None,smooth=True):
        me = bpy.data.meshes.new(ID+name)
        me.from_pydata(verts,[],faces)
        me.update()
        me.materials.append(self.mats[finish])
        if finish == 'lace' and parent is not None:
            _coordinate(me,'rest_xyz',np.array(verts))
        if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
        return self.add(name,me,parent)

    def turned(self,name,parent,finish,profile,n=PROFILE,shape=None,ring=False):
        v,f = _lathe(profile,n,shape,ring)
        return self.mesh(name,v*M,f,finish,parent)

    def flex(self,name,finish,v,f,warp=None):
        """Bake tube, reliefs or sleeves as absolute mesh samples."""
        # Small local coordinates for the cloth, metal and ink on the flex.
        anchor = self.poses[0].basis(np.mean(v[:,2]))[0]
        def deformed(pose):
            points=pose.sweep(v)
            if warp is not None:
                warp(pose,points)
            return points-anchor
        ob = self.mesh(name,deformed(self.poses[0]),f,finish)
        ob.location = anchor
        _coordinate(ob.data,'rest_xyz',v*M)
        _bake(ob,self.poses,deformed)
        return ob


def _bake(ob,poses,position):
    basis = ob.shape_key_add(name=ID+'rest',from_mix=False)
    keys = ob.data.shape_keys
    keys.name = ob.name+'.bend'
    keys.use_relative = False
    for i,pose in enumerate(poses):
        k = basis if i==0 else ob.shape_key_add(name=ID+str(pose.f),from_mix=False)
        if i:
            k.data.foreach_set('co',np.asarray(position(pose),dtype=np.float32).ravel())
        k.interpolation = 'KEY_LINEAR'
        keys.eval_time=k.frame
        keys.keyframe_insert('eval_time',frame=pose.f)
    for fc in keys.animation_data.action.fcurves:
        for pt in fc.keyframe_points: pt.interpolation='LINEAR'


def _lathe(profile,n=PROFILE,shape=None,ring=False):
    v,f = [],[]
    for i,(z,radius) in enumerate(profile):
        for j in range(n):
            a = j*tau/n
            r = radius if shape is None else shape(z,radius,a)
            v.append((r*cos(a),r*sin(a),z))
            if i:
                k,l = i*n+j,i*n+(j+1)%n
                f.append((k-n,l-n,l,k))
    if ring:
        end = len(v)-n
        f.extend((j+end,(j+1)%n+end,(j+1)%n,j) for j in range(n))
    else:
        f.append(tuple(reversed(range(n))))
        f.append(tuple(range(len(v)-n,len(v))))
    return np.array(v),f


def _coordinate(mesh, name, data):
    # Point data travels with the rubber through the entire animation.
    attr = mesh.attributes.new(ID+name,'FLOAT_VECTOR' if data.ndim==2 else 'FLOAT','POINT')
    attr.data.foreach_set('vector' if data.ndim==2 else 'value',np.asarray(data,dtype='f').ravel())


def _finish(tag, rgb, rough, metallic=0., coat=0., size=6., relief=0., flex=False):
    """Two scales of wear. Sizes are in mm and relief is in microns."""
    mat = bpy.data.materials.new(ID+tag)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb,1.)
    bs = craft.principled(mat)
    t = mat.node_tree
    def node(typ,x,y):
        n = t.nodes.new('ShaderNode'+typ)
        n.location = (x,y)
        return n
    def connect(to,source):
        if isinstance(source,bpy.types.NodeSocket): t.links.new(source,to)
        else: to.default_value=source
    def data(name,y,index=2):
        n = node('Attribute',-1450,y)
        n.attribute_name = ID+name
        return n.outputs[index]
    def mix(f,a,b,x,y):
        n = node('MixRGB',x,y)
        for socket,input_ in zip(n.inputs,(f,a,b)): connect(socket,input_)
        return n.outputs[0]
    def gray(v): return (v,v,v,1.)
    def shade(v): return tuple(i*v for i in rgb)+(1.,)
    def variation(size,y):
        n = node('TexNoise',-1070,y)
        n.inputs['Scale'].default_value = 1000./size
        n.inputs['Detail'].default_value = 2.1
        n.inputs['Roughness'].default_value = .585
        connect(n.inputs[0],coords)
        return n.outputs[0]
    if flex: coords = data('rest_xyz',60,1)
    else: coords = node('TexCoord',-1480,110).outputs['Object']
    body = variation(size,180)
    basecol = mix(body,shade(.58),shade(1.42),-803,310)
    gloss = mix(body,gray(rough-.267),gray(rough+.267),-803,60)
    if tag=='jacket':
        powder = data('bloom',930)
        soft = data('burnish',410)
        cut = data('gouge',710)
        # A little dusty bloom on the unhandled side of the rubber,
        # interrupted by the polished areas.
        basecol = mix(powder,basecol,(.074,.066,.059,1),-811,604)
        gloss = mix(powder,gloss,gray(.848),-810,-87)
        # Powdered patches suppress the reflection. Smooth scuffs catch
        # light along the opposite side of the jacket.
        connect(bs.inputs['Sheen Weight'],mix(powder,gray(.023),gray(.088),-509,854))
        spec = mix(powder,gray(.285),gray(.065),-793,1178)
        spec = mix(soft,spec,gray(.59),-572,1038)
        bs.inputs['Sheen Roughness'].default_value = .55
        bs.inputs['Sheen Tint'].default_value = (.25,.30,.35,1.)
        basecol = mix(soft,basecol,(.064,.071,.082,1),-562,480)
        gloss = mix(soft,gloss,gray(.323),-562,80)
        # Grey drag marks interrupt the blue grazing reflection. A thin
        # film abraded by the pedestal, not evenly powdered rubber.
        scrape = data('chafe',1430)
        exposed = mix(variation(5.9,1305),(.032,.029,.028,1),(.388,.349,.301,1),-781,1454)
        basecol = mix(scrape,basecol,exposed,-346,620)
        gloss = mix(scrape,gloss,gray(.815),-344,108)
        # The cable rubbed against the pedestal while stowed. Its skin
        # is dark and compressed between the two grey friction marks.
        pressed = data('compressed',1740)
        basecol = mix(pressed,basecol,(.017,.016,.015,1),-197,833)
        gloss = mix(pressed,gloss,gray(.401),-199,292)
        connect(bs.inputs['Specular IOR Level'],mix(pressed,spec,gray(.162),-268,1057))
        basecol = mix(cut,basecol,(.365,.310,.229,1),-105,512)
        gloss = mix(cut,gloss,gray(.71),-100,98)
    if tag=='wiped resin':
        bs.inputs['Specular IOR Level'].default_value=.33
    if tag=='gum':
        # Varnished cloth goes translucent brown at the turn, while
        # old adhesive collects carbon and fibres at the edges.
        edge = data('friction',560)
        basecol = mix(edge,basecol,(.069,.041,.017,1),-484,459)
        gloss = mix(edge,gloss,gray(.81),-480,126)
        bs.inputs['Specular IOR Level'].default_value=.296
    if tag=='flex guard':
        weather=data('checking',563)
        basecol = mix(weather,basecol,(.126,.105,.082,1),-505,503)
        gloss = mix(weather,gloss,gray(.82),-508,95)
        bs.inputs['Specular IOR Level'].default_value=.32
    if tag=='tape':
        lint = data('nap',610)
        basecol = mix(lint,basecol,(.479,.382,.229,1),-511,502)
        bs.inputs['Specular IOR Level'].default_value = .236
        connect(bs.inputs['Sheen Weight'],mix(lint,gray(.158),gray(.52),-510,763))
        bs.inputs['Sheen Roughness'].default_value = .60
        bs.inputs['Sheen Tint'].default_value = (.59,.43,.29,1.)
    if tag=='lace':
        bs.inputs['Sheen Weight'].default_value = .39
        bs.inputs['Sheen Roughness'].default_value = .593
        bs.inputs['Sheen Tint'].default_value = (.81,.61,.37,1.)
    if relief:
        grain = variation(.69,-222)
        n = node('Bump',-437,-246)
        n.inputs['Distance'].default_value = relief*1e-6
        n.inputs['Strength'].default_value = .46
        connect(n.inputs['Height'],grain)
        connect(bs.inputs['Normal'],n.outputs[0])
    connect(bs.inputs['Base Color'],basecol)
    connect(bs.inputs['Roughness'],gloss)
    bs.inputs['Metallic'].default_value = metallic
    bs.inputs['Coat Weight'].default_value = coat
    bs.inputs['Coat Roughness'].default_value = .265
    return mat


def _materials():
    m = {'mount':shared.finish('rack',prefix=ID+'intercom'),
         'well':shared.finish('well',prefix=ID+'recess')}
    for spec in [
        ('jacket',(.024,.023,.023),.627,0,.0,18.,116,True),
        ('boot',(.048,.048,.046),.457,0,.078,3.7,68,True),
        ('gum',(.330,.198,.068),.636,0,.022,4.1,83,True),
        ('flex guard',(.036,.032,.030),.495,0,.017,5.6,104,True),
        ('phenolic',(.054,.036,.029),.398,0,.15,6.,25),
        ('nickel',(.387,.348,.295),.347,.85,0,4.7,13),
        ('brass',(.425,.239,.091),.373,.73,0,3.4,29),
        ('wiped resin',(.121,.078,.049),.348,0,.068,2.7,42),
        ('gunmetal',(.096,.083,.066),.428,.79,0,5.1,21),
        ('screw',(.233,.237,.235),.53,.68,0,5.),
        ('tape',(.096,.070,.051),.577,0,.019,6.3,164,True),
        ('marker',(.378,.258,.106),.713,0,.008,3.6,98,True),
        ('faded ink',(.053,.046,.034),.67,0,0,4.,0,True),
        ('lace',(.443,.310,.159),.696,0,0,3.7,146,True),
        ('wax',(.225,.134,.063),.588,0,.056,3.2,129,True),
        ('bushing',(.027,.026,.023),.502,0,0.,4.5,32),
        ('burnt silver',(.218,.137,.071),.501,.71,0.,4.6,35),
        ('brown oxide',(.111,.081,.048),.506,.69,0.,8.4,50),
        ('hard rubber',(.024,.022,.019),.612,0,.005,5.3,67),
    ]:
        m[spec[0]] = _finish(*spec)
    return m


def _plate(p,seat):
    # Pierced enamel plate, with two real countersinks.
    from mathutils.geometry import tessellate_polygon
    v,f = [],[]
    underside,face = [],[]
    def wall(x,stretch,n,rings,hole=False):
        first = len(v)
        theta = (-1 if hole else 1)*tau/n
        for i,(z,r) in enumerate(rings):
            k = len(v)
            v.extend((x+stretch*r*cos(j*theta),r*sin(j*theta),z) for j in range(n))
            if i:
                for j in range(n):
                    a,b=k+j,k+(j+1)%n
                    f.append((a-n,b-n,b,a))
        underside.append(list(range(first,first+n)))
        face.append(list(range(k,k+n)))
    wall(0,1.55,72,[(-.23,16.22),(.035,16.53),(.28,16.60),(1.33,16.60),
                      (1.69,16.43),(1.946,16.17),(2.,15.98)])
    wall(0,1.,48,[(-.23,8.72),(1.84,8.72),(2.,8.91)],True)
    for x in STUDS:
        wall(x,1.,32,[(-.23,1.92),(.33,1.92),(1.89,3.48),(2.,3.68)],True)
    def lid(paths,sign):
        ids = sum(paths,[])
        tri = tessellate_polygon([[v[i][:2] for i in loop] for loop in paths])
        for i,j,k in tri:
            a,b,c = ids[i],ids[j],ids[k]
            x,y,_ = v[a]
            positive = (v[b][0]-x)*(v[c][1]-y)>(v[c][0]-x)*(v[b][1]-y)
            f.append((a,b,c) if positive==sign else (a,c,b))
    lid(underside,False)
    lid(face,True)
    ob = p.mesh('Socket plate',np.array(v)*M,f,'mount',seat)
    for poly in ob.data.polygons:
        if len(poly.vertices)==3: poly.use_smooth=False
    return ob


def _screw(p,plate,i):
    """Two slotted halves above a blackened slot bed. One screw changed."""
    ref = p.turned('Seat %d'%i,plate,'well',
                   [(-1.2,1.77),(.32,1.86),(1.25,2.82),(1.36,2.81)])
    ref.location.x=STUDS[i]*M
    ref.rotation_euler.z = (.41,2.12)[i]
    v,f = [],[]
    # Each semicircle shrinks slightly at its two bevels.
    n = 21
    for side in (1,-1):
        for row,(z,radius,gap) in enumerate([(1.34,2.80,.42),(1.73,3.21,.42),
                         (1.905,3.24,.42),(2.04,3.12,.45),(2.095,2.93,.54)]):
            k = len(v)
            r = radius*(1.-.027*i)
            a = math.asin((gap+.062*i)/r)
            for phi in np.linspace(a,pi-a,n):
                v.append((side*r*cos(phi),side*r*sin(phi),z-.035*i))
            if row:
                for j in range(n):
                    b,c = k+j,k+(j+1)%n
                    f.append((b-n,c-n,c,b))
            else: f.append(tuple(reversed(range(k,k+n))))
        f.append(tuple(range(k,k+n)))
    o=p.mesh('Flush screw %d'%i,np.array(v)*M,f,('nickel','screw')[i],ref)
    for poly in o.data.polygons:
        if len(poly.vertices)>4 or poly.index%(4*n+2) in (n,2*n,3*n,4*n):
            poly.use_smooth=False


def _escutcheon(p,seat):
    plate = _plate(p,seat)
    plate.rotation_euler.z = math.radians(-1.1)
    for i in range(SCREWS): _screw(p,plate,i)
    washer=p.turned('Lock washer',plate,'gunmetal',
                    [(1.92,11.49),(2.15,11.73),(2.89,11.72),(3.13,11.43),
                     (3.13,9.16),(2.96,8.96),(1.92,8.96)],52,ring=True)
    washer.location=(.00042,-.00033,0.)
    p.turned('Recessed barrel',seat,'well',
             [(-8,8.5),(1.59,8.51),(2.9,9.93),(3.33,10.23),(6.7,10.23),
              (7.22,10.16),(7.22,8.8),(6.63,8.35),(2.32,8.35),(1.2,7.5),
              (-2.2,7.5),(-2.48,6.9)],48)
    # Blackened nut with two shallow wrench seats.
    def spanner(z,r,a):
        flat = .77*exp(-((z-5.4)/1.9)**4)*min(1.,exp(21*(cos(2*a+.83)-.81)))
        return r-flat
    p.turned('Socket nut',seat,'gunmetal',
             [(3.29,10.12),(3.43,11.11),(3.85,11.34),(5.83,11.34),
              (6.18,11.13),(6.41,10.25),(6.32,9.85),(3.23,9.82)],64,spanner,True)
    p.turned('Socket lip',seat,'nickel',
             [(6.29,10.55),(6.35,10.87),(6.95,10.87),(7.29,10.54),
              (7.29,9.12),(7.02,8.81),(6.17,8.81)],56,ring=True)


def _plug(p,parent,tag):
    ear = tag=='Ear'
    def molded(z,r,a):
        grip=max(0,min(1.,(z-12.71)/1.4,(19.89-z)/1.51))
        flute=.39*grip*max(0.,cos(10*a-.24))**2
        # Softer edge on the inboard plug where a thumb finds it each time.
        polish=.71*exp((cos(a-.6)-1)*6.7 - ((z-19.64)/2.)**2) if ear else 0.
        return r - flute - polish
    p.turned(tag+' insert',parent,'gunmetal',
             [(-.85 if ear else -3.4,5),(.9,5.8),(3.7,6.98),(9.,7.31),(10,6.9)])
    grip = parent
    if ear:
        hinge = p.add('Plug elbow',parent=parent,loc=(0.,0.,HINGE*M),
                      axis=(EAR_AXIS[0],EAR_AXIS[2],-EAR_AXIS[1]))
        grip = p.add('Grip axis',parent=hinge,loc=(0.,0.,-HINGE*M))
        p.turned('Elbow shoulder',parent,'phenolic',
                 [(7.28,7.05),(7.51,7.55),(8.27,7.83),(9.62,7.87),
                  (11.31,7.55),(12.69,6.96),(13.86,5.84),(14.8,4.21),(15.47,2.19)])
    handle=p.turned(tag+' grip',grip,'phenolic',
             [(7.8,6.6),(8.25,7.22),(8.84,7.84),(9.7,8.05),
              (11.,8.05),(11.4,7.76),(12.,7.72),(12.7,7.98),
              (13.38,8.13),(14.2,8.21),(17.4,8.22),(18.9,8.15),
              (19.86,7.94),(20.73,7.59),(21.4,7.22),(22,6.43),
              (22.7,6.06),(25.47,6.06),(25.87,5.63),(25.87,4.71)],70,molded)
    if ear:
        # Thumb pressure has drawn a polished flat across the flutes.
        handle.data.materials.append(p.mats['wiped resin'])
        for face in handle.data.polygons:
            row,j=divmod(face.index,70)
            if (8<=row<=13 and -2.<j-row*.51<5.+sin(row)):
                face.material_index=1
    p.turned(tag+' neck',grip,'nickel',
             [(22.55,5.85),(22.73,6.38),(23.04,6.56),(24.46,6.52),(24.81,6.4),(25.,5.86)])
    p.turned(tag+' collar',parent,'gunmetal',
             [(5.39,6.81),(5.48,7.43),(5.72,7.61),(7.21,7.61),
              (7.43,7.38),(7.49,7.1)])
    if ear:
        p.turned('Plug seat ring',parent,'nickel',
                 [(3.69,7.51),(3.89,8.72),(4.21,8.98),(4.72,8.92),(5.07,7.98),(5.21,6.8)],42)
        pin = p.turned('Cord anchor rivet',grip,'brass',
                       [(-.67,1.5),(.25,1.68),(.42,1.59),(.66,1.31),(.72,.74)],24)
        pin.location=(.008,0.,.0169)
        pin.rotation_euler.y=pi/2


def _attachments(p):
    plate = p.add('Ceiling jack',loc=base.JACK)
    plate.rotation_euler.x=pi
    _escutcheon(p,plate)
    _plug(p,plate,'Ceiling')
    cup = p.add('Cup displacements',loc=base.EAR)
    for frame,d in base.EAR_KEYS:
        cup.delta_location=d
        cup.keyframe_insert('delta_location',frame=frame)
    plug = p.add('Inboard gland',parent=cup,axis=INBOARD)
    p.turned('Hearing cup gasket',plug,'well',
             [(-.74,8.6),(-.2,10.5),(.62,10.6),(1.83,9.95),(2.19,9.3),(2.36,7.3)])
    p.turned('Hearing cup flange',plug,'gunmetal',
             [(1.86,8.7),(2.64,8.88),(3.78,8.87),(4.12,8.22),(4.12,6.)])
    _plug(p,plug,'Ear')
    return cup


def _boots(p):
    for i in range(BOOTS):
        prof=[(0.,5.12),(.64,5.6),(1.6,5.84),(2.4,5.85)]
        for j in range(RIBS[i]):
            r = 5.76 - 1.43*j/(RIBS[i]-1)
            z = 2.4+j*3.36
            prof.extend([(z+.2,r-.49),(z+.71,r-.65),(z+1.07,r-.65),
                         (z+1.49,r-.19),(z+1.86,r),(z+2.98,r-.02),(z+3.36,r-.14)])
        prof.extend([(z+4.2,4.08),(z+4.6,3.85),(z+4.6,3.50)])
        if i: prof=[(p.length-z,r) for z,r in reversed(prof)]
        p.flex('Cable relief %d'%i,'boot',*_lathe(prof,28))


def _coil(v, arc):
    """Wind in the untwisted flex frame. Fittings below the winding
    stay at their original stations on the hanging axis.
    """
    a,b=COIL
    take=(arc>=a)&(arc<=b)
    z=arc[take]
    t=(z-a)/(b-a)
    # The two outer turns are almost pulled out. The pitch opens into
    # the straight cord at either end without a corner or cut.
    # Two close turns retain their factory set. The lower ones have
    # stretched unevenly, trailing into a longer, nearly straight end.
    r=_ease(t,[(0.,0.),(.132,9.2),(.30,10.05),(.412,10.15),(.614,7.95),
               (.738,9.16),(.849,8.85),(1.,0.)])
    speed=_ease(t,[(0.,0.),(.102,.92),(.238,1.09),(.386,1.401),
                   (.478,1.24),(.612,.705),(.763,1.04),(.849,.92),
                   (.922,.32),(1.,0.)])
    phase=np.r_[0.,np.cumsum((speed[1:]+speed[:-1])*.5)]
    aturn=1.31+tau*COIL_TURNS*phase/phase[-1]
    r*=1.+.031*np.sin(1.67*aturn)+.022*np.sin(.88*aturn)
    wave=np.sin(t*pi)**2
    u=r*np.cos(aturn)+wave*(2.3*np.sin(t*13.42)-.7)
    w=r*np.sin(aturn)+wave*(3.94*np.sin(t*9.87)-1.24)
    # A few turns are canted where the flex was packed against the
    # curved rim of the cup. Ease the cant out before the exit.
    tilt=wave*(.138*np.cos(t*7.52)-.082)
    spine=np.column_stack((u,w,z+tilt*u))
    # Unwind into an axial run over the last 26 mm. Carry the exit
    # tangent into an open bend, without a tight reverse curl at the toe.
    j=np.searchsorted(t,.831)
    h=(t[j:]-t[j])[:,None]/(1.-t[j])
    a0,a3=spine[j],spine[-1]
    a1=a0+(spine[j+1]-spine[j-1])*2.75
    a2=a3+(0.,0.,-7.25)
    spine[j:]=(1-h)**3*a0+3*h*(1.-h)**2*a1+3*h*h*(1.-h)*a2+h**3*a3
    tangent=_unit(np.gradient(spine,axis=0))
    tangent[0]=tangent[-1]=(0.,0.,1.)
    # Minimal rotation +Z to tangent, without a Frenet frame flip at
    # the transition from coil to straight.
    rings=v.reshape((-1,SIDES,3))
    pts=rings[take].copy()
    ax=tangent[:,:2]
    proj=(pts[:,:,:2]*ax[:,None]).sum(axis=-1)
    pts[:,:,:2]-=ax[:,None]*(proj/(1.+tangent[:,2:3]))[:,:,None]
    pts[:,:,2]=-proj
    rings[take]=spine[:,None]+pts
    return take


def _constant_wire(poses,v,arc,coiled):
    # The joiner puts a fraction of a turn into the lower end of the
    # curl. Compensate by a few hundredths of a mm of change in winding
    # radius. Keep the section, the two exit tangents and the entire
    # lower drop unchanged. Solve on the actual rendered centreline.
    central=poses[0].sweep(v).reshape((-1,SIDES,3)).mean(axis=1)
    target=_arc(central)[-1]
    inds=np.flatnonzero(coiled)[1:-1]
    def tighten(pose,points):
        xyz=points.reshape((-1,SIDES,3))
        centres=xyz.mean(axis=1)
        tangent=np.diff(centres,axis=0)
        move=np.zeros_like(centres)
        move[inds]=centres[inds]-pose.basis(arc[inds])[0]
        derivative=np.sum(_unit(tangent)*np.diff(move,axis=0))
        correction=(target-np.linalg.norm(tangent,axis=1).sum())/derivative
        xyz+=correction*move[:,None]
    return tighten,target/M+1.


def _lead(p):
    """Extruded rubber, constrained at the crimps. One shallow cut across the rub."""
    extra = np.linspace(NICK-8,NICK+8,25)
    arc = np.linspace(.5,p.length-.5,RINGS)
    arc = np.sort(np.r_[arc[abs(arc-NICK)>8.7],extra])
    lo,hi=COIL
    arc = np.r_[arc[arc<lo-2.],np.linspace(lo,hi,181),arc[arc>hi+2.]]
    v,f = _lathe([(s,JACKET_R) for s in arc],SIDES)
    a,s = np.arctan2(v[:,1],v[:,0]),v[:,2]
    def mark(x,z,theta,width):
        return np.exp(-((s-x)/z)**2 + (np.cos(a-theta)-1)*2/width**2)
    # A faint extrusion seam with the slow twist of a stored cable. Finger
    # polish at the connector and the lap where the cable used to lie.
    seam = mark(610.,760.,1.29+.54*np.sin(s*.017),.15)
    flats = np.cos(2*a-.014*s+.48*np.cos(s*.03))
    rub = mark(NICK,22.,.49+.13*np.sin(.12*s),.73)
    touch = (mark(FERRULE-26.,37.,-1.03,.87) + mark(FERRULE+32.,44.,-.74,.98)
             + mark(743.,28.,1.04,.84) + mark(987.,58.,2.13,.87) +
             mark(1132.,37.,2.44,.81)+mark(p.length-44.,53.,1.73,1.05))
    polish = (mark(315.,34.,-1.04,.64) + .39*mark(628.,9.,1.05,.74)
              + .85*mark(819.,24.,1.53,1.09)+.97*mark(1038.,46.,2.33,.7))
    wear = np.clip(.25*seam+1.12*rub+.87*touch+.86*polish,0.,1.)
    dull = (mark(295.,190.,.75+.39*np.cos(s*.034),1.38) +
            .82*mark(627.,47.,-.87,1.28) + mark(872.,82.,2.94,1.22) +
            mark(1052.,77.,2.52,1.65) + .63*mark(p.length-59.,82.,2.89,1.25))
    dull += (.87*mark(343.,68.,.96,.97)+mark(576.,32.,-.98,.68)+mark(789.,32.,2.85,1.42)
             + .71*mark(637.,26.,.85,1.04) + mark(774.,21.,.54,.74) + mark(384.,30.,-1.02,.91))
    dull += .46*mark(783.,29.,.88,1.31) + .75*mark(805.,6.,1.6,1.0)
    dull = np.clip(dull*(.87+.24*np.sin(.108*s-.46*np.sin(a))),0.,1.)
    # Abrasion follows the old bends rather than the whole circumference.
    # The return skims a cuff, the back of the low curve a seat runner.
    drag = (.36*mark(189.,3.6,.14,1.22)+.46*mark(237.,4.2,.54,1.04)
            +.48*mark(343.,27.,.33+.19*np.sin(.22*s),.73)
            +.64*mark(405.,12.,-.80+.023*(s-402.),.95)
            +.74*mark(459.,17.,.56,.61)+.53*mark(474.,8.,-.23,.86)
            +.61*mark(584.,14.,.024*(s-586.),1.07)
            +.57*mark(631.,19.,-.63,.63)
            +.82*mark(759.,27.,.28+.01*(s-759.),1.05)
            +.91*mark(785.,8.,1.31,.97)
            +.56*mark(840.,21.,2.52,1.13)
            +.58*mark(900.,33.,2.15,.87)+.69*mark(928.,9.,2.59,1.02)
            +.87*mark(970.,12.,-2.41,.77)
            +.89*mark(993.,25.,-2.92+.017*(s-993.),.6)
            +.59*mark(1073.,18.,2.34,1.15)
            +.62*mark(1171.,23.,2.34,.82))
    drag += (.76*mark(813.,8.,1.42,1.21)+.54*mark(875.,11.,2.19,.69)
             +.89*mark(1016.,12.,-2.99,.91)+.59*mark(661.,13.,.08,.91))
    drag *= 1.16+.47*np.sin(.321*s+1.47*a)+.23*np.cos(.81*s-2.7*a)
    # Fine scratches disappear in defocus. Preserve the longer wedge
    # of drag, feathered down one side of the bend instead of wrapping it.
    flat = np.clip(1.33*mark(787.,22.,.83+.009*(s-784.),1.75)
                   + .79*mark(848.,16.,1.74,1.16)
                   + .47*mark(911.,25.,2.70,1.09),0.,1.)
    drag *= 1.-.76*mark(804.,61.,1.12+.021*(s-804.),1.72)
    drag += (.93*mark(763.,11.,.43+.041*(s-763.),.57)
             +.82*mark(822.,7.9,1.41-.032*(s-822.),.68))
    drag = np.clip(drag,0.,1.)
    cut = mark(NICK,5.42,.208-(s-NICK)*.161+.066*np.cos(1.7*s),.359)
    lip = mark(NICK+.07,5.7,.635-(s-NICK)*.161+.056*np.cos(1.7*s),.233)
    # A flattened rub where the low loop has brushed the pedestal.
    seat = mark(766.,29.,.64+.15*np.sin(s*.106),.79)
    r = (JACKET_R+.028*np.sin(.053*s)+.019*np.sin(.0187*s)+.048*seam+
         flats*(.119+.14*touch)-.20*rub-.62*cut+.27*lip-.34*seat-.18*drag-.14*flat)
    v[:,0] = r*np.cos(a)
    v[:,1] = r*np.sin(a)
    coiled = _coil(v,arc)
    tighten,cut_mm = _constant_wire(p.poses,v,arc,coiled)
    ob = p.flex('Drop','jacket',v,f,tighten)
    _coordinate(ob.data,'burnish',wear)
    _coordinate(ob.data,'bloom',dull)
    _coordinate(ob.data,'gouge',cut)
    _coordinate(ob.data,'chafe',drag)
    _coordinate(ob.data,'compressed',flat)
    ob['cut_mm']=cut_mm
    ob['axial_mm']=p.length


def _crimps(p,barrel):
    for i in range(CRIMPS):
        def press(z,r,a):
            # Opposite plier jaws, then the shallower second bite.
            b = a-(.854-1.94*i)
            dent = (.79*exp(8.5*(cos(b)-1))+.40*exp(13*(cos(b+3.08)-1)))
            return r-dent*exp(-((z-.2)/1.54)**2)+.098*cos(2*b+1.2)
        ring = p.turned('Crimp %d'%i,barrel,('burnt silver','brown oxide')[i],
                        [(-2.34,4.83),(-2.16,5.41),(-1.74,5.59),(-1.5,5.60),
                         (-1.19,5.46),(-.53,5.48),(0.,5.46),(.87,5.47),
                         (1.63,5.54),(1.97,5.28),(2.12,4.7)],48,press)
        ring.location.z=(18.61,-18.46)[i]*M
        ring.rotation_euler.x = (.014,-.03)[i]
        ring.rotation_euler.z = (-.16,-.07)[i]
        # The folded seam is just proud of one die's edge.
        a = (-1.28,.91)[i]
        ear = p.turned('Swage ear %d'%i,ring,'gunmetal',
                       [(-1.37,.53),(-1.12,.79),(.93,.84),(1.27,.58)],16)
        ear.location = (5.21*M*cos(a),5.21*M*sin(a),0.)
        ear.scale=(1.13,.86,1.)


def _ferrule(p):
    barrel = p.add('Joining ferrule')
    barrel.rotation_mode = 'QUATERNION'
    for pose in p.poses:
        barrel.location,barrel.rotation_quaternion = pose.carrier(FERRULE,pose.roll)
        barrel.keyframe_insert('location',frame=pose.f)
        barrel.keyframe_insert('rotation_quaternion',frame=pose.f)
    # Rubber grommet and an enlarged thumb shoulder at the plug end.
    p.turned('Joiner core',barrel,'bushing',
             [(-24.,3.40),(-23.81,3.97),(-23.05,4.21),(-20.27,4.75),
              (-16.,4.75),(16.,4.74),(20.,4.7),(21.37,4.42),(21.84,4.11),
              (22.16,4.02),(22.6,4.18),(23.5,4.22),(23.93,3.98),(24.17,3.45)])
    # The upper shell has been rubbed flat on two sides by a grip.
    def flats(z,r,a):
        w = max(0.,min(1.,(z+16.)/1.5,(-7.-z)/.83))
        return r - w*1.56*max(0.,abs(cos(a-.3))-.53)
    p.turned('Moulded sleeve',barrel,'hard rubber',
             [(-16.47,4.52),(-16.23,5.27),(-15.7,5.73),(-14.35,6.77),
              (-13.47,7.07),(-12.89,7.14),(-9.71,7.16),(-8.25,7.16),
              (-7.64,7.02),(-7.16,6.41),(-6.62,6.22),(-5.80,6.16),
              (6.43,6.20),(8.34,6.33),(9.1,6.68),(9.82,6.78),
              (12.84,6.52),(13.54,6.29),(15.53,5.22),(16.34,4.92)],48,flats)
    _clasp(p,barrel)
    _crimps(p,barrel)
    _lacing(p,barrel)
    _tail(p,barrel)


def _clasp(p,barrel):
    # Short straight knurl on a dark sliding band. The turned ends are smooth.
    def knurl(z,r,a):
        fade = max(0.,min(1.,(z+5.63)/.95,(2.34-z)/.95))
        return r+.146*fade*cos(KNURL*a)-.32*fade*exp(7.*(cos(a+.87)-1.))
    retainer=p.turned('Retainer',barrel,'gunmetal',
             [(-6.4,6.13),(-6.21,6.75),(-5.91,7.08),(-5.62,7.17),
              (-4.84,7.14),(-4.13,7.14),(.87,7.14),(1.61,7.14),
              (2.46,7.14),(2.83,7.06),(3.33,6.62),(3.41,6.09)],KNURL*4,knurl)
    # Oxide has gone on a few of the raised ribs, mostly under the
    # index finger. A darker sector opposite it breaks up the twin edges.
    retainer.data.materials.append(p.mats['burnt silver'])
    retainer.data.materials.append(p.mats['brown oxide'])
    for face in retainer.data.polygons:
        row,j=divmod(face.index,KNURL*4)
        angle=tau*j/(4*KNURL)
        if 2<=row<=8:
            if .34<angle<1.31 and j%4!=2 and sin(2*j+.24*row)>-.79: face.material_index=1
            if 4.68<angle<5.79: face.material_index=2
    # Worn through the plating on one side. The little lip takes a
    # narrow, interrupted light when the cord unwinds.
    ring=p.turned('Retainer lip',barrel,'burnt silver',
             [(-7.21,6.17),(-7.04,7.13),(-6.77,7.37),(-5.89,7.26),(-5.64,7.04),(-5.57,6.87)],46)
    ring.data.materials.append(p.mats['nickel'])
    for face in ring.data.polygons:
        row,j=divmod(face.index,46)
        if (row==2 and (j<=4 or j>35 or 9<=j<=13)) or (row==3 and (j<8 or j>39)):
            face.material_index=1
    # Stamped steel spring tucked up under the lip. A small rolled pin on
    # the clasp breaks rotational symmetry as the ferrule turns.
    angle = -.067
    root = p.add('Clasp flat',parent=barrel)
    root.rotation_euler.z = angle
    v,f = [],[]
    for i,(z,rad,width) in enumerate([(-6.11,6.8,1.8),(-5.29,7.39,2.49),
        (-4.54,7.52,2.77),(-2.,7.61,2.82),(.2,7.89,2.82),(1.24,8.24,2.82),
        (1.84,8.27,2.67),(2.38,8.13,2.48),(2.62,7.67,2.39),(2.82,6.62,2.14)]):
        for k,j in [(.07,0.),(.07,.88),(0.,1.),(-.4,1.),(-.5,.88),(-.5,-.88),
                    (-.4,-1.),(0.,-1.),(.07,-.88)]:
            v.append((rad+k-.35*j*j,j*width,z))
        if i:
            for j in range(9):
                a,b = i*9+j,i*9+(j+1)%9
                f.append((a-9,b-9,b,a))
    f.extend([tuple(reversed(range(9))),tuple(range(len(v)-9,len(v)))])
    p.mesh('Spring catch',np.array(v)*M,f,'brown oxide',root)
    pin = p.turned('Peened pin',root,'brass',
                   [(-.21,1.51),(.10,1.85),(.37,1.94),(.68,1.87),
                    (.97,1.36),(1.,.93),(.83,.61),(.54,.53)],24)
    pin.location=(.00748,0.,-.00289)
    pin.rotation_euler.y = pi/2


def _ribbon(path,normal,profile,twist=0.,width=1.):
    """Closed bevelled length of flat waxed lace, from a path in millimetres."""
    t = _unit(np.gradient(path,axis=0))
    y = _unit(np.cross(t,normal))
    x = _unit(np.cross(y,t))
    a = np.broadcast_to(twist,len(path))[:,None]
    x,y = x*np.cos(a)+y*np.sin(a),y*np.cos(a)-x*np.sin(a)
    u,v = np.array(profile).T
    x *= np.broadcast_to(width,len(path))[:,None]
    pts = path[:,None]+x[:,None]*u[None,:,None]+y[:,None]*v[None,:,None]
    q = len(u)
    v,f = pts.reshape((-1,3)),[]
    for i in range(q,len(v)):
        b = i+1 if (i+1)%q else i-q+1
        f.append((i-q,b-q,b,i))
    f.extend([tuple(reversed(range(q))),tuple(range(len(v)-q,len(v)))])
    return v*M,f


def _lacing(p,barrel):
    """Two turns pinched in the recess. Both ends cross the standing
    part to form a knot above the case. One trimmed, the other paid out.
    """
    phi = LACE_PHI
    a = np.linspace(phi+.55,phi+tau*2-.55,87)
    radial = np.stack((np.cos(a),np.sin(a),np.zeros_like(a)),axis=1)
    path = radial*(6.64+.19*((a-phi-pi)/(pi*2-.55))**4)[:,None]
    path[:,2] = 4.56+.27*(a-a[0])+.074*np.sin(2.0*a)
    def end(points,k):
        # Radial, distance around the connector, axial. Cubic through
        # the knot, inheriting the tangent from the winding.
        r,b,z = np.array(points).T
        u = phi+b/6.64
        outer = np.stack((r*np.cos(u),r*np.sin(u),z),axis=1)
        neighbor = 1 if k==0 else -2
        pts = np.vstack((path[neighbor],path[k],outer,outer[-1]*2-outer[-2]))
        t = np.linspace(0.,1.,6)[1:,None]
        samples = []
        for i in range(1,len(pts)-2):
            q0,q1,q2,q3=pts[i-1:i+3]
            d = .5*(q2-q0)
            e = .5*(q3-q1)
            samples.extend(q1+t*t*(3.-2.*t)*(q2-q1)+t*(1.-t)*((1.-t)*d-t*e))
        return np.array(samples)
    cut = end([(6.95,2.48,4.39),(7.57,1.47,4.48),(7.88,.32,4.95),
               (7.96,-.91,5.82),(8.22,-1.17,6.85),(9.10,-.97,7.71),
               (10.17,-1.37,8.24),(11.82,-1.19,9.13),(13.48,-.72,10.48),
               (14.95,-.42,12.36),(15.53,-.96,14.79),(15.31,-1.75,16.57),
               (14.57,-2.05,18.21)],0)
    out = end([(6.95,-2.48,7.82),(7.19,-1.16,8.02),(7.86,.16,7.94),
               (8.0,.93,7.09),(8.28,1.10,6.01),(9.17,.78,5.54),
               (9.89,.27,6.45)],-1)
    pts = np.vstack((cut[::-1],path,out))
    # Parallel transport a flattened cross section through the tight bends.
    axis = _unit(np.gradient(pts,axis=0))
    normal = np.zeros_like(pts)
    m = len(cut)
    normal[m:m+len(path)] = radial
    def bend(i0, step, count):
        for i in range(i0,i0+step*count,step):
            prev=normal[i-step]
            normal[i]=_unit(prev-np.dot(prev,axis[i])*axis[i])
    bend(m-1,-1,len(cut))
    bend(m+len(path),1,len(out))
    section = [(.635*cos(tau*i/10),.889*sin(tau*i/10)) for i in range(10)]
    # The other end was cut short and has sprung open beyond the knot.
    loose = np.clip(1.-np.arange(len(pts))/28.,0.,1.)
    v,f=_ribbon(pts,normal,section,twist=1.21*loose,width=1.+1.95*loose**.76)
    ob=p.mesh('Cotton seizing and hitch',v,f,'lace',barrel)
    ob.data.materials.append(p.mats['wax'])
    for face in ob.data.polygons:
        i,j=divmod(face.index,10)
        if (3<i<17) or (i>=m and i<m+39 and j<=6): face.material_index=1


def _tail(p,barrel):
    # Orient in connector space. The first millimetres stay pinched in
    # the knot. The tip trails the rotation and bows towards true down.
    u = np.linspace(0.,1.,TAIL_STEPS)
    section = [(1.63,0.),(1.42,.38),(.81,.48),(-1.05,.46),(-1.54,.31),
               (-1.68,0.),(-1.42,-.35),(-.87,-.49),(1.13,-.43),(1.51,-.33)]
    def strip(pose):
        _,rot = pose.carrier(FERRULE,pose.roll)
        gravity = np.array(rot.inverted()@Vector(DOWN))
        # The free end takes three frames to turn with the stiff root.
        memory = math.radians(_travel(pose.f-3,3))
        knot = LACE_PHI+.27/6.64
        lag = memory-pose.roll
        curl = np.clip((u-.635)/.365,0.,1.)
        # Two bends remembered from pulling the tail snug by hand.
        bend = _ease(u,[(0,.0),(.16,.14),(.37,.45),(.55,.31),(.747,-.34),(1.,.33)])
        # A short extra half-swing as the turn comes out of the knot.
        # The tip bends and twists, without sliding through the hitch.
        flutter = math.radians(_ease(pose.f,[(1,0.),(8,-.6),(16,1.3),
                           (27,-7.8),(34,-5.),(43,9.7),(49,3.1),
                           (55,-4.8),(62,1.7),(69,-.77),(79,.24),(93,0.)]))
        angle = knot+bend+lag*u*1.79 + (flutter-.35)*u**.76
        aim = np.stack((np.cos(angle),np.sin(angle),.06+.69*u-1.36*curl**1.7),axis=1)
        slope = _unit(aim + gravity*(u**1.09*2.28)[:,None])
        path = np.zeros_like(slope)+[9.34*cos(knot),9.34*sin(knot),6.04]
        path[1:] += np.cumsum(.5*(slope[1:]+slope[:-1])*(TAIL_LENGTH/(len(u)-1)),axis=0)
        twist = -1.53+3.87*u+.28*np.sin(7.24*u)+memory*u*1.52+lag*u-.29*curl+flutter*u
        broader = [(j*1.135,k*1.03) for j,k in section]
        width = (.364+.636*np.minimum(1.,u/.257)**.83)*(1.-.08*curl+.048*np.sin(23.4*u))
        v,f = _ribbon(path,AXIS_Y,broader,twist,width)
        # Angled cut, pinched at the knot and feathered out at the end.
        q=len(section)
        for i,(j,k) in enumerate(section):
            for edge in range(5):
                v[-q*(1+edge)+i]+=M*slope[-1]*(.84*j+.37*sin(i*3.32))*(1.-.2*edge)
        return v,f
    samples = {pose.f:strip(pose) for pose in p.poses}
    ob = p.mesh('Waxed tail',*samples[1],'lace',barrel)
    # Underside is still greasy amber. One narrow edge has bleached.
    ob.data.materials.append(p.mats['wax'])
    for face in ob.data.polygons:
        i,j=divmod(face.index,len(section))
        if (i<4 and j>5) or (j in (6,7,8) and 10<i<41): face.material_index=1
    _bake(ob,p.poses,lambda pose:samples[pose.f][0])
    _fibres(p,barrel,samples,section)


def _fibres(p,barrel,samples,section):
    # Follow the actual torn edge so each ply is buried in the angled cut.
    rng = np.random.default_rng(SEED+1)
    ends = [(x,l,k) for x,l,k in zip(
        np.linspace(-1.31,1.38,THREADS)+rng.uniform(-.06,.06,THREADS),
        rng.uniform(1.35,4.62,THREADS),rng.normal(0.,.43,THREADS))]
    ply = [(.168*cos(i*tau/6),.116*sin(i*tau/6)) for i in range(6)]
    across_profile=np.array(section)[:,0]
    def fray(pose):
        strip=samples[pose.f][0].reshape((-1,10,3))/M
        along = _unit(strip[-1].mean(0)-strip[-2].mean(0))
        across = strip[-1,0]-strip[-1,5]
        across = _unit(across-np.dot(along,across)*along)
        out = np.cross(along,across)
        def core(x,t):
            return np.mean([_interp(x,across_profile[indices],strip[t,indices])
                           for indices in [[5,4,3,2,1,0],[5,6,7,8,9,0]]],axis=0)
        v,f=[],[]
        for i,(x,l,k) in enumerate(ends):
            t = np.linspace(0.,1.,6)[:,None]
            path = core(x,-1)+along*(t*l)
            path += t*t*(across*(.48*x+.57*k)+out*(k+.32*np.sin(t*6+i)))
            path = np.vstack((core(x,-2),path))
            points,faces = _ribbon(path,out,ply,width=np.r_[1.,1.-t[:,0]**2*.43])
            f.extend(tuple(j+len(v) for j in face) for face in faces)
            v.extend(points)
        return np.array(v),f
    ob = p.mesh('Cotton ends',*fray(p.poses[0]),'lace',barrel)
    _bake(ob,p.poses,lambda pose:fray(pose)[0])


def _marker(p):
    # The ID cuff has shrunk slightly crooked. The remaining grease-pencil
    # stroke has been rubbed through at two spots.
    rows = [(-7.2,3.41),(-7.1,4.03),(-6.81,4.42),(-5.84,4.55),
            (-3.,4.36),(0.,4.33),(2.6,4.37),(5.71,4.47),
            (6.48,4.57),(6.99,4.41),(7.02,3.51)]
    v,f = _lathe(rows)
    a = np.arctan2(v[:,1],v[:,0])
    v[:,0] *= 1.035
    v[:,2] += SLEEVE+1.21*np.cos(a-.27)+.23*np.sin(3*a)+.08*np.sin(7*a+.45*v[:,2])
    p.flex('ID cuff','marker',v,f)
    rng = np.random.default_rng(SEED)
    v,f = [],[]
    for start,end in [(-1.05,-.58),(-.47,.46),(.79,1.25)]:
        steps = max(3,round((end-start)*19))
        for i,b in enumerate(np.linspace(start,end,steps)):
            z = SLEEVE+2.94*np.sin(b+.2)-.31*np.cos(2*b)+rng.normal(0,.16)
            w = 1.64+rng.normal(0.,.295)
            if i in (0,steps-1): w*=.58
            for sign in (-1,1):
                h=z+sign*w
                d=h-SLEEVE-1.21*cos(b-.27)-.23*sin(3*b)
                r=np.interp(d,*np.array(rows).T)+.022
                v.append((r*cos(b)*1.035,r*sin(b),h))
            k = len(v)
            if i: f.append((k-4,k-2,k-1,k-3))
    # Sink the back of the ink just into the cuff.
    n=len(v)
    edges={}
    for face in f:
        for a,b in zip(face,face[1:]+face[:1]):
            if (b,a) in edges: del edges[b,a]
            else: edges[a,b]=True
    f += [tuple(n+i for i in reversed(face)) for face in f]
    f += [(b,a,n+a,n+b) for a,b in edges]
    v = np.array(v)
    v = np.concatenate((v,v*(.978,.978,1.)))
    p.flex('Remainder of ink mark','faded ink',v,f)


def _guard(p):
    # A little cracked rubber strain relief below the heavier of the two
    # swages. Its last ring is compressed on the inside of the old bend.
    rings=[(0,4.13),(.64,4.9),(1.2,5.37),(1.86,5.55),(2.67,5.52),
           (3.36,5.07),(4.18,5.08),(6.27,5.20),(7.3,5.24),(7.86,5.14),
           (8.1,4.74),(8.56,4.37),(9.11,4.87),(9.59,5.07),(11.1,5.03),
           (12.7,4.85),(13.33,4.64),(13.67,4.17),(14.02,4.12),
           (14.6,4.6),(15.52,4.65),(17.71,4.22),(18.19,4.4),
           (19.43,4.45),(20.33,4.34),(20.75,4.19),(20.93,3.36)]
    v,f = _lathe(rings,28)
    a=np.arctan2(v[:,1],v[:,0])
    z=v[:,2].copy()
    # Slant the two split lips. Keep the ends buried in the rubber.
    pressed = np.exp((np.cos(a-.73)-1.)*2.71)
    fracture = np.exp((np.cos(a+.34)-1.)*1.47)
    gap = np.exp(-((z-8.51)/.88)**2)*pressed+np.exp(-((z-13.86)/.56)**2)*fracture
    chalk = (.55*np.exp(-((z-7.45)/1.64)**2)*pressed+
             .61*np.exp(-((z-14.87)/1.6)**2)*fracture+.18*(.5+.5*np.cos(3*a+z)))
    r=np.hypot(v[:,0],v[:,1])-.348*gap+.074*np.cos(3*a+.21*z)
    v[:,0]=r*np.cos(a)
    v[:,1]=r*np.sin(a)
    v[:,2]+=FERRULE+20.12+.047*z*np.sin(a+.27)+.41*np.sin(a*2+.3*z)
    ob=p.flex('Split relief','flex guard',v,f)
    _coordinate(ob.data,'checking',chalk)


def _bindings(p):
    # Two turns of old yellowed cloth tape. One under the later repair,
    # and a smaller overlap that holds the cracked end by the earpiece.
    for i,(z0,phi,skew) in enumerate(((REPAIR-12.7,.29,-1.67),(p.length-28.6,2.29,1.66))):
        v,f=[],[]
        dirt=[]
        # Raised dog-eared seam on the overlap. The rolled edges have depth.
        sec=[(-7.6,3.36),(-7.48,3.80),(-7.29,4.06),(-6.31,4.13),(-4.35,4.02),
             (-.79,4.09),(1.26,4.13),(4.67,4.08),(6.9,4.22),(7.36,4.05),
             (7.45,3.44),(4.,3.41),(-3.91,3.41)]
        q=len(sec)
        for j,t in enumerate(np.linspace(0.,1.,45)):
            overlap=_ease(t,[(0.,0.),(.74,0.),(.87,.57),(1.,.67)])
            for k,(z,r) in enumerate(sec):
                a=phi+tau*1.125*(t-1)+.024*z+(.16*sin(1.82*z+.12)+.092*z)*t**20
                lift=overlap+.045*sin(4*a+z*.5)+.117*cos(2*a+.24*i)
                if t>.75:
                    lift+=t**21*(.62+.91*max(0,z*.133)**2)
                zt=z0+z+.39*sin(3*a+z*.46)+skew*cos(a-.56)+1.59*t
                v.append(((r+lift)*cos(a),(r+lift)*sin(a),zt))
                dirt.append(min(1.,.68*(abs(z)/7.6)**5+.68*t**18+
                                    .21*(1+sin(2*a+.76*z))+.42*exp(-((t-.854)/.063)**2)))
                if j:
                    a1,b1=j*q+k,j*q+(k+1)%q
                    f.append((a1-q,a1,b1,b1-q))
        f.extend((tuple(range(q)),tuple(reversed(range(len(v)-q,len(v))))))
        ob=p.flex('Aged binding %d'%i,'gum',np.array(v),f)
        _coordinate(ob.data,'friction',np.array(dirt))


def _tape(p):
    # Overlapping turns of narrow black repair tape. Cross-section runs
    # from the raised (lap) edge down to the buried edge, then back inside.
    n = round(TAPE_TURNS*50)
    profile = [(-7.58,4.02),(-7.47,4.28),(-7.14,4.36),(-6.23,4.32),
               (-4.03,4.30),(-2.84,4.28),(-2.21,4.24),(-1.46,4.13),
               (-.63,4.02),(.53,3.96),(1.78,3.92),(3.17,3.96),
               (4.41,3.90),(5.62,3.91),(6.68,3.87),(7.03,3.78),
               (7.22,3.52),(7.03,3.43),(6.68,3.43),(5.62,3.44),
               (4.41,3.45),(3.17,3.44),(1.78,3.44),(.53,3.46),
               (-.63,3.53),(-1.46,3.69),(-2.21,3.81),(-2.84,3.83),
               (-4.03,3.87),(-6.23,3.87),(-7.14,3.88),(-7.47,3.92)]
    q = len(profile)
    v,f = [],[]
    nap = []
    for i,u in enumerate(np.linspace(0,1,n+1)):
        # Stretched on the first turn. A short wrinkled flap at the torn end.
        turn = TAPE_TURNS*u
        first = min(1.,max(0.,(1.11-turn)/.26))
        free = max(0.,(u-.921)/.079)**1.72
        for j,(offset,r) in enumerate(profile):
            t = (.75+tau*(turn-TAPE_TURNS)-.031*offset
                 +free*(-.039*offset+.094*sin(offset*2.558)+.105*cos(offset*5.8)))
            # Pull the first turn narrow. Release the last one at a
            # slant, with a pinched ridge and one dog-eared corner.
            z = (REPAIR+7.68*(turn-TAPE_TURNS*.5)+1.67*(turn-1.)**2
                 +offset*(1.-.083*first)+2.23*sin(t+.32*turn)+.19*cos(2.*t))
            r += .083*cos(2*t+.46)+.041*cos(3*t+.4)+.027*sin(4*t+offset*.84)
            r -= first*.46*min(1.,max(0.,(.26-offset)/2.73))
            r += .37*exp(-((offset-3.4*sin(t-.72))/.97)**2)*u
            r += .41*exp(-((z-REPAIR+9.77)/4.81)**2)
            r += .28*exp(-((offset+6.1)/1.53)**2)*(.58+.42*cos(2*t))
            r += free*(.24+3.54*max(0.,(.85-offset)/8.43)**1.42+.146*sin(3.*offset))
            v.append((r*cos(t),r*sin(t),z))
            # Raised cotton at the laps and dust picked up by exposed adhesive.
            edge = (.67+.17*cos(4*t)+.14*cos(11*t))*exp(-((offset+6.95)/1.63)**2)
            # Over the last lay the backing has worn to a diagonal
            # streak of unsealed linen. Leave one gap at the old fold.
            if .93<turn<2.42:
                edge += .76*exp(-((offset+5.05+.61*cos(5*t))/1.65)**2)*(.74+.26*sin(3*t))
            nap.append(min(1.,edge+free*(.80+.17*cos(3*offset))))
            if i:
                a,b = i*q+j,i*q+(j+1)%q
                f.append((a-q,a,b,b-q))
    # Scalloped cut edges follow both faces of the tape. Close them in
    # small facets so the underside turns up with the peeled corner.
    mid = q//2
    caps = [(0,1,q-1),(mid-1,mid,mid+1)]
    caps += [(j,j+1,q-1-j,q-j) for j in range(1,q//2-1)]
    f.extend(caps)
    f.extend(tuple(n*q+k for k in reversed(face)) for face in caps)
    # One peeling corner barely lifts as the swing changes direction.
    # Use the same hinge for the exposed adhesive and the torn warp ends.
    def hinge(weights):
        def flap(pose,points):
            theta=np.radians(_ease(pose.f,[(1,0.),(10,-.8),(20,-4.5),(30,-3.3),
                                    (39,8.1),(46,4.6),(53,-2.9),(60,1.),(70,-.2),(83,0.)]))
            pivot=pose.sweep(np.array([[4.28,-.35,REPAIR+8.]]))[0]
            axis=pose.basis(REPAIR+8.)[-1]
            u=points-pivot
            t=theta*weights[:,None]
            plane=u-(u@axis)[:,None]*axis
            points+=(np.cos(t)-1)*plane+np.sin(t)*np.cross(axis,plane)
        return flap
    v=np.array(v)
    w=np.repeat(_ease(np.linspace(0.,1.,n+1),[(0.,0.),(.927,0.),(.985,1.),(1.,1.)]),q)
    wrap=p.flex('Friction wrap','tape',v,f,hinge(w))
    _coordinate(wrap.data,'nap',np.array(nap))
    strands,faces=[],[]
    for i,(j,length) in enumerate(((1,3.28),(3,2.68),(4,1.86),(6,2.17))):
        start=(v[-q+j]+v[-j])*.5
        angle=math.atan2(start[1],start[0])
        normal=np.array([cos(angle),sin(angle),0.])
        along=np.array([-sin(angle),cos(angle),.27+.13*i])
        t=np.linspace(0.,1.,6)[:,None]
        pts=start+length*(t-.16)*along+normal*t*(.75+.33*sin(i)+.45*np.cos(t*5.+i))
        pts[:,2]+=(.38*i-.62)*t[:,0]**2
        sec=[(.26*cos(k*tau/6),.34*sin(k*tau/6)) for k in range(6)]
        verts,polys=_ribbon(pts,normal,sec,width=1.-.69*t[:,0])
        faces.extend(tuple(a+len(strands) for a in face) for face in polys)
        strands.extend(verts/M)
    p.flex('Torn selvage','lace',np.array(strands),faces,hinge(np.ones(len(strands))))


def build():
    p = Parts()
    head = _attachments(p)
    curves = sorted(head.animation_data.action.fcurves,key=lambda fc: fc.array_index)
    length,lxz = _cut_length()
    p.length = length/M
    p.poses = [Pose(f,np.array([c.evaluate(f) for c in curves]),length,lxz) for f in FRAMES]
    _lead(p)
    _boots(p)
    _ferrule(p)
    _marker(p)
    _guard(p)
    _bindings(p)
    _tape(p)
