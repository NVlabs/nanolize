"""LIFE · Columbia. A short length of webbing caught under the hatch clamp.

The motion is in the bend of a nearly inextensible strip. All the small parts
live in material coordinates (distance along tape, across, towards crew), mm.
The three coasting attitudes have separate shape keys, baked at build time.
"""
from math import sin, cos, pi, exp
import random

import bpy
import numpy as np

import base
import shared

# Controls. The spine starts at the bolt face in base.LINE_PIN. Dimensions
# below are millimetres. Width comes from the set, tape gauge is reconstructed.
SEED = 40716
WIDTH = base.LINE_WIDTH * 1000
HALF = WIDTH * .5
GAUGE = .70
RETURN = 12.2                     # length turned back over the visible face
ROLL_RADIUS = .64
JOIN = 15.6                        # distance from tip to Tape / End boundary

# Weave, lock stitch and local edge damage. Both visible and underside rows
# use the same holes. The seed fixes the press marks and yarn changes.
MAP_W, MAP_L = 6., 224.
WEAVE_RES = (192, 7168)
WARPS = 21
PICK = .414
STITCHES = 6                       # per row
THREAD_RADIUS = .128
ABRASION = ((1,4.58,12),(-1,43.7,11))  # side, distance from fold, exposed turns
# End, run, spread and lift at the nick in the hot cut. Four exposed
# filaments in the same pulled warp, two shorter ones on the other edge.
FIBRE_TIPS = ((-.93,1.24,-.84,-.31),(.91,2.59,.65,.67),(.85,1.77,.81,.53),
              (.95,1.18,1.07,-.06),(.81,.8,.18,.24),(-.77,.87,-.53,.16))
PULLED_EDGES = ((7.1,1),(45.2,-1))

# Mesh sampling and integration. Keep poses on both sides of the shot range
# for deformation blur. The first row of vertices in End coincides with
# the last row of Tape and uses the same moving coordinates.
N_PATH = 801
SMOOTH_PASSES = 7
STATIONS = 269
UNDER_FOLD, BEND_STATIONS, OVER_FOLD = 68, 19, 66
STITCH_POINTS, BIND_POINTS = 12, 11
BAKE_STEP = 6
BAKE_LAST = 216

# Each row gives local frame, lateral bend, out-of-plane bend, second
# flexure, residual twist (degrees). The first three controls are amplitudes.
# Out is shared by S1 and S4, Home by all of S2, Dark by both halves of S3.
# The optional last column is the bend left in the pressed fold, degrees.
# Earth and the Moon cut in time while the eye stays on the hatch.
TAKES = (
    ('Out', ('E23','E8','M45','M98'), (
        (-38,-.6,.4,-.6,-24),(-8,.54,.64,-.75,-13),(14,.93,.08,-.34,17),
        (41,-.48,-.68,.68,8),(58,-.92,-.4,.08,-14),(88,.12,.71,.25,3),
        (122,.78,-.22,.56,15),(174,-.6,.42,-.71,-9),(232,.48,.3,.3,4))),
    ('Home', ('E24',), (
        (-31,.82,.42,.68,-6),(-2,-.32,.69,-.58,11),(18,-.94,.25,-.08,20),
        (45,-.41,-.72,.86,3),(71,.64,-.61,.14,-13),(86,.94,-.18,-.64,-18),
        (121,.24,.82,-.48,9),(146,-.48,.38,.81,16),(183,.12,-.45,-.1,-6),
        (237,.88,.03,.7,-17))),
    ('Dark', ('M88','M13'), (
        (-36,.28,-.61,.61,9,4),(-14,-.94,.32,-.16,-18,7),(11,-.48,.89,.79,-11,-7),
        (42,.91,-.13,.035,20,3),(66,.42,-.75,-.76,10,21),(98,-.84,.32,-.02,-9,-4),
        (155,.65,.07,.65,15,8),(235,.13,-.39,-.36,-12,1))),
)


def unit(a):
    return a / np.linalg.norm(a,axis=-1,keepdims=True)


def smooth(a):
    t = np.clip(a, 0, 1)
    return t*t*(3-2*t)


def hermite(table, x, col=1):
    """Cubic with nonuniform spacing of gesture keys."""
    tab = np.asarray(table, dtype=float)
    time, val = tab[:,0],tab[:,col]
    dt = np.diff(time)
    d = np.gradient(val,time)
    i = np.clip(np.searchsorted(time,x)-1,0,len(dt)-1)
    t = np.clip((x-time[i])/dt[i],0,1)
    return (val[i] + (val[i+1]-val[i])*smooth(t)
            + dt[i]*t*(1-t)*((1-t)*d[i]-t*d[i+1]))


class Spine:
    """Arc-length coordinates on the smoothed LINE_PATH and a strip frame."""
    def __init__(self):
        # Preserve the endpoints and first tangent with corner cutting.
        p = (np.array(base.LINE_PATH)-np.array(base.LINE_PIN))*1000
        for _ in range(SMOOTH_PASSES):
            m = p[1:]-p[:-1]
            inner = p[:-1,None,:]+m[:,None,:]*np.array([.25,.75])[None,:,None]
            p = np.vstack((p[:1],inner.reshape(-1,3),p[-1:]))
        a = np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
        self.length = L = a[-1]
        s = np.linspace(0,L,N_PATH)
        p = np.stack([np.interp(s,a,c) for c in p.T],axis=1)
        # Residual set where the end had been creased flat for stowage.
        memory=hermite([(0,0),(L-54,0),(L-42,0),(L-30,.59),
                        (L-21,-.7),(L-15,-1.65),(L-9,-1.20),(L,.36)],s)
        p[:,0] += memory*.90
        p[:,1] += -.72*memory+.68*np.exp(-((s-L+18)/4.8)**2)
        self.dt = np.diff(p,axis=0)
        self.t = s/L
        # The belly near the seal flexes first. The light free end keeps
        # going for a moment, counter-bending lower down. Weight by the
        # initial projected link lengths to separate the two motions.
        front=smooth((self.t-.145)/.22)*np.exp(-((self.t-.51)/.158)**2)
        tip=np.exp(-((self.t-.884)/.136)**2)*smooth((self.t-.25)/.4)
        projection=self.dt[:,2]
        ratio=(projection@front[1:])/(projection@tip[1:])
        self.wave=front-tip*ratio
        self.crease_idx = int(np.argmin(abs(s-L+19)))
        self.crease_weight = smooth((s-L+25)/12)
        # In this frame the width initially lies across the eye.
        self.roll = hermite([(0,0),(20,0),(38,-17),(67,19),(95,54),(118,34),
                             (141,0),(L-32,-48),(L-26,-53),(L-15,-38),(L,-18)],s)

    def pose(self, keys, frame):
        t = self.t
        f = frame-11*t**1.35
        flex = smooth((t-.13)/.54)
        secondary = hermite(keys, f-8*t,3)
        beta = (.061*hermite(keys, f)*flex + .089*hermite(keys, frame-5-4*t,3)*self.wave)[1:]
        phi = (.042*hermite(keys, f-2,2)*flex - .025*secondary*flex)[1:]
        # Rotate each link in 3-space before integrating. No animated scale
        # or root swing. The first 25 mm, including the seating, are pinned.
        x,y,z = self.dt.T
        x,z = x*np.cos(beta)-z*np.sin(beta), z*np.cos(beta)+x*np.sin(beta)
        y,z = y*np.cos(phi)-z*np.sin(phi), z*np.cos(phi)+y*np.sin(phi)
        p = np.vstack((np.zeros(3),np.cumsum(np.stack((x,y,z),axis=1),axis=0)))
        tangent = unit(np.gradient(p,axis=0))
        w = unit(np.cross(tangent,(0,1,0)))
        n = np.cross(tangent,w)
        twist = np.radians(self.roll + hermite(keys, f-4*t,4)*smooth((t-.17)/.85)+5*secondary*flex)[:,None]
        w,n = w*np.cos(twist)+n*np.sin(twist), n*np.cos(twist)-w*np.sin(twist)

        # The doubled section is stiffer than the single layer. The set
        # just above the stitches takes the bend. Rotate the links and
        # their cross sections together, about the local weft direction.
        axis=w[self.crease_idx]
        give=.085-.142*hermite(keys,frame-17,3)+.027*hermite(keys,frame-17,2)
        if len(keys[0])>5:
            give+=np.radians(hermite(keys,frame-14,5))
        angle=-give*self.crease_weight[:,None]
        def turn(a,r):
            return (a*np.cos(r)+np.cross(axis,a)*np.sin(r)
                    +np.sum(a*axis,axis=1,keepdims=True)*axis*(1-np.cos(r)))
        links=turn(np.diff(p,axis=0),.5*(angle[1:]+angle[:-1]))
        p[1:]=np.cumsum(links,axis=0)
        w,n=turn(w,angle),turn(n,angle)
        # The free weave unwinds after the shoulders. Use the twist that
        # has come through the bend in the last twenty frames as the drive,
        # reversing sign on the other side of the pressed crease. In Home
        # the lower ply opens to the light again after the screw glints.
        d=self.length*(1-t)
        drive=hermite(keys,f-11*t,4)-hermite(keys,f-31*t,4)
        recoil=.245*smooth((51-d)/38)-.115*np.exp(-((d-67)/21)**2)
        r=np.radians(drive*recoil*flex)[:,None]
        return p,w*np.cos(r)+n*np.sin(r),n*np.cos(r)-w*np.sin(r)


def coords(samples, length, rest):
    """Embed each little part in the same moving frame as the centreline."""
    s,u,v = rest.T
    g = s*((N_PATH-1)/length)
    i = np.clip(g,0,N_PATH-2).astype(np.int32)
    r = (g-i)[:,None]
    p,w,n = [a[i]*(1-r)+a[i+1]*r for a in samples]
    return (p+w*u[:,None]+n*v[:,None])*.001


class Part:
    """Connected sections or groups of threads in one material frame."""
    def __init__(self, name):
        self.name = name
        self.draft = None
        self.points, self.faces, self.mats = [], [], []
        self.free = []

    def profile(self, rings, material, caps=True):
        """Rings wound counterclockwise in the width/normal plane."""
        k = len(self.points)
        count = len(rings[0])
        M = len(rings)
        self.points.extend(pt for ring in rings for pt in ring)
        for a in range(M-1):
            for b in range(count):
                i = k+count*a+b
                j = k+count*a+(b+1)%count
                self.faces.append((i,j,j+count,i+count))
                self.mats.append(material(a,b) if callable(material) else material)
        if caps:
            m = self.mats[-1]
            self.faces += [tuple(reversed(range(k,k+count))),tuple(range(k+(M-1)*count,k+M*count))]
            self.mats.extend((m,m))

    def thread(self, path, radius, material, sides=8, spring=0.):
        p = np.array(path)
        t = unit(np.gradient(p,axis=0))
        w = unit(np.cross(t, np.eye(3)[np.argmin(np.max(abs(t),axis=0))]))
        n = np.cross(t,w)
        angles = np.arange(sides)*2*pi/sides
        r = np.broadcast_to(radius,(len(path),))
        ring = np.cos(angles)[None,:,None]*w[:,None,:]+np.sin(angles)[None,:,None]*n[:,None,:]
        start=len(self.points)
        if self.draft is not None:
            # Sewn cord. The two plies twist along its own length in the
            # unused margin of the weave image. A little compression where
            # it lies flat on the doubled web, released at the needle holes.
            walk=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
            side=np.cross(t,[0.,0.,1.])
            side/=np.maximum(.001,np.linalg.norm(side,axis=1,keepdims=True))
            across=(ring*side[:,None,:]).sum(axis=2)*r[:,None]
            run=walk+(.65+.41*sin(start*1.24))
            row=218.+3.06*cos(.78*start)
            self.draft.extend(np.stack((np.broadcast_to(run[:,None],across.shape)/MAP_W,
                                         (row+across)/MAP_L),axis=-1).reshape(-1,2))
            ring[:,:,2]*=1-.155*(1-t[:,2]**2)[:,None]
        self.profile(p[:,None,:]+r[:,None,None]*ring,material)
        if spring:
            self.free.append((start,len(self.points),sides,spring))

    def trail(self,rest,length,pose,previous):
        """Flex exposed yarns against the velocity of their attachment.

        All lengths are in mm. Reintegrate the rotated links, pinning
        each first ring. The short pull stitched back in at both ends
        follows the web exactly.
        """
        if not self.free:
            return rest
        bent=rest.copy()
        for a,b,n,spring in self.free:
            rings=bent[a:b].reshape((-1,n,3))
            spine=rings.mean(axis=1)
            s,u,v=spine[0]
            i=round(s*(N_PATH-1)/length)
            w,h=pose[1][i],pose[2][i]
            dp,dw,dh=[x[i]-y[i] for x,y in zip(previous,pose)]
            air=np.array([np.cross(w,h),w,h])@(dp+u*dw+v*dh)
            air*=spring/(1+.36*np.linalg.norm(air))
            delta=np.diff(spine,axis=0)
            weights=np.linspace(.12,1.,len(delta))[:,None]
            tilt=unit(unit(delta)+air*weights)
            moved=tilt*np.linalg.norm(delta,axis=1,keepdims=True)
            rings[1:]+=np.cumsum(moved-delta,axis=0)[:,None,:]
        return bent

    def mesh(self, col, poses, length, suffix=''):
        name = 'LIFE_'+self.name+suffix
        me = bpy.data.meshes.new(name)
        ob = bpy.data.objects.new(name,me)
        col.objects.link(ob)
        ob.location = base.LINE_PIN
        rest = np.array(self.points)
        me.from_pydata(coords(poses[0],length,rest).tolist(), [], self.faces)
        me.update()
        uv=me.uv_layers.new(name='LIFE_Draft')
        # Physical material coordinates rather than a projection, so the
        # same warp threads stay under the lock stitches throughout.
        if self.draft is None:
            st=np.array([rest[:,1]/MAP_W+.5,rest[:,0]/MAP_L],dtype=np.float32).T
        else:
            st=np.array(self.draft,dtype=np.float32)
        loop_index=np.empty(len(me.loops),dtype=np.int32)
        me.loops.foreach_get('vertex_index',loop_index)
        uv.data.foreach_set('uv',st[loop_index].ravel())
        slots = list(dict.fromkeys(self.mats))
        for m in slots:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',np.array([slots.index(m) for m in self.mats],np.int32))
        me.polygons.foreach_set('use_smooth',np.full(len(self.faces),True))
        if len(poses)>1:
            self.bake(ob,poses,length,rest)
        return ob

    def bake(self,ob,poses,length,rest):
        """Absolute mesh samples on one linear clock, with cubic interpolation."""
        ob.shape_key_add(name='LIFE_Basis',from_mix=False)
        key = ob.data.shape_keys
        key.name = ob.name+' flex'
        key.use_relative = False
        for j,pose in enumerate(poses[1:],1):
            block = ob.shape_key_add(name='LIFE_Pose%02d'%j,from_mix=False)
            local=self.trail(rest,length,pose,poses[j-1])
            block.data.foreach_set('co',coords(pose,length,local).astype(np.float32).ravel())
            block.interpolation = 'KEY_CATMULL_ROM'
        key.key_blocks[0].interpolation='KEY_CATMULL_ROM'
        for j in (0,len(poses)-1):
            key.eval_time = key.key_blocks[j].frame
            key.keyframe_insert(data_path='eval_time',frame=1+(j-1)*BAKE_STEP)
        base.interp(key,('eval_time',))


def weave_data(L):
    """One run of narrow woven tape in material coordinates, generated here.

    Each crossing interlaces two rounded yarns. Red is the reflectance, green
    the pile height, blue the roughness. Bound in the blend as non-colour data.
    Uneven pick spacing and slubs run with each yarn as the webbing flexes.
    """
    rng=np.random.default_rng(SEED)
    nx,ny=WEAVE_RES
    x=((np.arange(nx,dtype='f')+.5)/nx-.5)*MAP_W
    y=(np.arange(ny,dtype='f')[:,None]+.5)*(MAP_L/ny)
    def drift(v,pitch):
        count=int(np.ceil((MAP_L+MAP_W)/pitch))+10
        return np.interp(v/pitch+4,np.arange(count),rng.normal(0,1,count)).astype('f')
    # The edge bindings have a closer set.
    X = (x+.034*drift(y,2.86)+.013*drift(y,.9)+.022*np.sin(2.18*y+3*x)) / (WIDTH/WARPS)
    Y = (y+.041*drift(y,6.)*x+.031*np.cos(3*x+.83*y)+.024*drift(y,.67))/PICK
    X += np.sign(x)*np.maximum(0,abs(x)-2.03)*2
    # Draw weft towards the rows of lock stitches. A puncture
    # interrupts the local yarn crossings on both outer faces.
    b=L+(pi-1)*ROLL_RADIUS
    D=np.minimum(abs(y-(L-ROLL_RADIUS)),abs(y-b))+ROLL_RADIUS
    tension=np.zeros_like(X)
    for row in needle_holes(seam_lines()):
        for d,u in row:
            mask=np.nonzero((D[:,0]>d-1.45)&(D[:,0]<d+1.45))[0]
            du,dv=x-u*HALF,D[mask]-d
            weight=np.exp(-((du/.48)**2+(dv/.51)**2))
            X[mask]+=.87*du*weight
            Y[mask]+=.74*dv*weight*np.sign(y[mask]-L)
            # Keep the darker, pierced centre small inside the pucker.
            tension[mask]+=.17*weight+.31*weight**5
    i,j=np.floor(X+.5).astype(np.int32),np.floor(Y+.5).astype(np.int32)
    ax,ay=X-i,Y-j
    xcrest=np.sqrt(np.clip(1-4*ax**2,0,1))
    ycrest=np.sqrt(np.clip(1-4*ay**2,0,1))
    # Reversing twill, paired picks. The central warp is the reversal.
    # Smaller loops outboard of the herringbone lock every pick.
    hand=np.sign(i)
    phase=(abs(i)-j+.5)*(pi/2)
    up=np.sin(phase-ay*(pi/2))
    down=-np.sin(phase+hand*ax*(pi/2))
    bind=abs(x)>2.05
    plain=np.where((i+j)%2==0,1,-1)
    warp=.47*xcrest+.39*np.where(bind,plain*np.cos(pi*ay),up)
    fill=.49*ycrest+.35*np.where(bind,-plain*np.cos(pi*ax),down)
    visible=warp>fill
    crown=np.maximum(warp,fill)
    tint=np.where(visible,
        rng.normal(.072,.067,60)[i+25]+.04*drift(y,3),
        rng.normal(-.032,.074,max(620,int(MAP_L/PICK)+10))[j]+.04*np.sin(x*4.22+y))
    fuzz=rng.normal(0,.046,(ny,nx)).astype('f')
    fleck=np.where(visible,np.sin(21.5*ax+1.7*y),np.sin(26*ay-2.3*x))
    binding=np.clip((np.abs(x)-1.85)/.45,0,1)
    # Pale slubs along individual yarns. A pulled-up yarn shines only
    # where it clears its neighbours and catches the cabin lamp.
    slub=.096*np.sin(9*x+drift(y,.72))*np.cos(.86*y+x)
    slub+=.05*drift(y,2.3)*np.cos(4*x+.26*y)
    # The outer warps are carried tighter. The adjacent course sits
    # down between the binding and the looser middle of the tape.
    cross=X*(WIDTH/WARPS)
    groove=np.exp(-((abs(cross)-1.76)/.30)**2)
    band=.117*drift(y,8.7)*np.cos(3.8*cross)+.098*drift(y,14.)*np.sin(5.2*cross)
    # One darker end carried along each edge, alternate pairs of floats
    # stand a little higher. The bright strands disappear on the two flats
    # where fingers have repeatedly closed around the tape.
    edge=.142*binding-.37*groove+.105*binding*drift(y,3.4)
    floats=np.cos((abs(X)-Y+.7)*(pi/3))*(1-binding)
    d=L-y
    touch=np.exp(-((d-31+2.3*x)/16)**2)*(.74+.22*np.cos(x*1.7))
    touch+=.62*np.exp(-((d-108-1.7*x)/11)**2)
    pressed=np.exp(-((d-19-1.35*x/HALF)/1.13)**2)
    a=.508+.74*(crown-.60)+tint+fuzz+.068*fleck+edge+band+slub-1.3*tension
    a+=.16*floats-.131*touch-.155*pressed
    h=.095+.79*crown+fuzz*.64+.04*fleck+.30*slub-tension+.32*edge+.086*floats
    rough=.777-.27*crown-.45*tint+fuzz+.087*binding+.16*tension-.36*band-.1*touch-.09*pressed
    # Furrow left where one end has pulled up near the old crease. The
    # loose filament itself is geometry and casts its own moving shadow.
    snag=np.exp(-((d-26.3)/2.25)**4-((cross+.69)/.263)**2)
    a-=.36*snag
    h-=.27*snag
    pixels=np.stack([a,h,rough,np.ones((ny,nx),dtype='f')],axis=-1).astype('f')
    # Two-ply sewing thread. Keep it in this packed data block above the
    # 209.5 mm draft. Coarser slubs interrupt the turns along each length.
    margin=y[:,0]>213
    z=y[margin]
    lay=np.cos(2*pi*((x+.042*np.sin(3.2*x+z))/.403+2.37*z))
    crest=np.sqrt(.5+.5*lay)
    fly=fuzz[margin]
    pixels[margin,:,0]=.336+.279*crest+.86*fly+.038*np.sin(27*z+2*x)
    pixels[margin,:,1]=.27+.343*crest+.48*fly
    pixels[margin,:,2]=.76-.138*crest-.82*fly
    im=bpy.data.images.new('LIFE_Warp and fill',width=nx,height=ny,alpha=False,
                           float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(pixels,0.,1.).ravel())
    im.update()
    im.pack()
    return im


def woven(m,im):
    tree=m.node_tree
    n=tree.nodes
    link=tree.links.new
    p=n.get('Principled BSDF')
    tex=n.new('ShaderNodeTexImage')
    tex.location=(-1060,320)
    tex.image=im
    tex.extension='EXTEND'
    separate=n.new('ShaderNodeSeparateColor')
    separate.location=(-755,250)
    link(tex.outputs['Color'],separate.inputs[0])
    gain=n.new('ShaderNodeMath')
    gain.operation='MULTIPLY_ADD'
    gain.inputs[1].default_value=1.51
    gain.inputs[2].default_value=.14
    gain.location=(-564,320)
    link(separate.outputs['Red'],gain.inputs[0])
    color=n.new('ShaderNodeVectorMath')
    color.operation='SCALE'
    color.inputs[0].default_value=m.diffuse_color[:3]
    color.location=(-355,300)
    link(gain.outputs[0],color.inputs['Scale'])
    link(color.outputs[0],p.inputs['Base Color'])
    bump=n.new('ShaderNodeBump')
    bump.location=(-345,-34)
    bump.inputs['Strength'].default_value=.76
    bump.inputs['Distance'].default_value=.000084
    link(separate.outputs['Green'],bump.inputs['Height'])
    link(bump.outputs['Normal'],p.inputs['Normal'])
    link(separate.outputs['Blue'],p.inputs['Roughness'])


def materials(L):
    kit=shared._Kit('LIFE_Finish')
    out={}
    im=weave_data(L)
    for key,code in [('warp','68757A'),('edge','A1A7A3'),('hem','475052'),
                     ('cut','4B4035'),('thread','B2AC97'),('rub','C9C7B7'),
                     ('seal','423E37'),('crease','484E4C'),('flax','CDC5B4')]:
        m=kit.mat(key,code,rough=.73)
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Sheen Weight'].default_value=.18
        p.inputs['Specular IOR Level'].default_value=.29
        if key in ('warp','edge','hem','rub','crease','flax','thread'):
            woven(m,im)
        elif key in ('cut','seal'):
            p.inputs['Sheen Weight'].default_value=.025
            p.inputs['Roughness'].default_value=.44
        out[key]=m
    out['alloy']=kit.mat('Eye','8C908E',.84,.4,noise=1769,bump=.000007)
    out['wear']=kit.mat('Eye polish',shared.DURAL,.9,.25,noise=1154,bump=.000007)
    out['swage']=kit.mat('Ferrule','747976',.74,.46,noise=1520,bump=.000013)
    out['nickel']=kit.mat('Rolled edge','BEC0BC',.69,.35,noise=968,bump=.000008)
    return out


def eye(col,m,pose,L):
    """Swaged feet seated directly against the outside of the clamp head."""
    kit=shared._Kit('LIFE_Eye')
    kit.collection=col
    root=kit.empty('Seat',base.LINE_PIN)
    root.empty_display_size=.005
    angle=-np.arctan2(pose[1][0,2],pose[1][0,0])
    kit.cyl('Foot',(0,-.00052,0),.0046,.00125,m['alloy'],root,
            (pi/2,angle,0),n=56,bevel=.00023)
    kit.cyl('Lip',(0,-.00108,0),.00256,.00022,m['swage'],root,
            (pi/2,angle,0),n=48,bevel=.000065)
    kit.cyl('Button',(0,-.00137,0),.00226,.00062,m['alloy'],root,
            (pi/2,angle,0),n=48,bevel=.00017,r2=.00198)
    # Wire goes into two rolled sockets. A polished crescent on the far
    # shoulder is where the loop tends to bear against the eye.
    bail=Part('Eye bail')
    def arm(side):
        p=[(.54,side*3.37,.33),(1.26,side*3.48,.56),(1.76,side*3.65,.55),
           (2.25,side*3.87,.47),(2.64,side*4.00,.35),(3.1,side*4.076,.19),
           (3.65,side*4.1,.08),(4.20,side*4.1,0),(5.02,side*4.1,0),(6.9,side*4.1,0)]
        p.extend((6.9+1.3*sin(a),side*(2.8+1.3*cos(a)),0)
                 for a in np.linspace(0,pi/2,17)[1:])
        return p
    left,right=arm(-1),arm(1)
    def burnish(i,j):
        if 7<i<24 and (j<9 or j>17) and (i+j)%19!=1:
            return m['wear']
        return m['alloy']
    bail.thread(right+left[::-1],.76,burnish,20)
    for k in (left,right):
        v=np.array(k[:3])
        line=hermite([[0,*v[0]],[1,*v[1]],[2,*v[2]]],np.linspace(0,2,8),1)
        t=np.linspace(0,1,8)
        leg=v[0]*(1-t[:,None])+v[2]*t[:,None]
        leg[:,0]=line
        bail.thread(leg,(.97,1.064,1.076,1.012,.93,.91,.862,.786),m['swage'],16)
    bail.mesh(col,[pose],L)


def eye_loop(col,m,pose,L):
    """A continuous turn through the wire, compressed under the ferrule."""
    loop=Part('Loop')
    r=1.036
    ext=list(np.linspace(0,5.2,17))+[6.65,8.38,9.83]
    leg=[(8.2+x,.278+(r-.278)*exp(-((x/2.8)**2))) for x in ext]
    path=[(s,-v) for s,v in reversed(leg)]
    path.extend((8.2-r*sin(a),-r*cos(a)) for a in np.linspace(0,pi,25)[1:-1])
    path.extend(leg)
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    rings=[]
    for (s,h),(ds,dv) in zip(path,unit(np.gradient(path,axis=0))):
        ring=[]
        for u,v in SECTION:
            b=(.329-.057*ease((s-11.6)/3))*v+.045*(u*u-.36)
            ring.append((s-dv*b,HALF*u*(1-.063*ease((s-13.2)/2.7)),h+ds*b))
        rings.append(ring)
    loop.draft=[(.5+HALF*u/MAP_W,(dist[i]+4)/MAP_L)
                for i in range(len(path)) for u,v in SECTION]
    loop.profile(rings,lambda i,j:m['edge' if abs(SECTION[j][0])>.84 else 'warp'])
    loop.mesh(col,[pose],L)


def ferrule(col,m,pose,L):
    """Hollow sleeve with turned lips, bearing two bites of the crimp die."""
    sleeve=Part('Ferrule')
    rings=[]
    # Axial stations across the crimp and back along the bore. The sleeve
    # narrows to one tape thickness just beyond the folded-back leg.
    profile=[(13.65,2.77,.757),(13.66,2.89,.880),(13.73,2.99,.938),
             (13.84,3.05,.983),(14.08,3.07,.983),(14.48,3.07,.97),
             (14.62,3.078,.97),(14.81,3.081,.915),(14.97,3.092,.821),
             (15.11,3.098,.81),(15.29,3.09,.90),(15.46,3.081,.961),
             (15.71,3.073,.969),(16.36,3.059,.959),(16.57,3.055,.937),
             (16.74,3.066,.857),(16.86,3.079,.80),(17.,3.073,.81),
             (17.16,3.04,.855),(17.37,3.006,.913),(17.59,2.97,.918),
             (18.02,2.934,.86),(18.37,2.862,.762),(18.67,2.807,.667),
             (18.77,2.75,.605),(18.81,2.72,.54),(18.82,2.58,.435),
             (18.79,2.42,.341),(18.67,2.34,.308),(18.11,2.36,.363),
             (17.96,2.37,.507),(17.56,2.40,.546),(15.25,2.47,.557),
             (14.33,2.53,.59),(13.93,2.57,.622),(13.76,2.61,.65)]
    for i,(s,w,h) in enumerate(profile+profile[:1]):
        ring=[]
        def roll(u,v):
            # Two slightly off-square impressions from a crimping tool.
            # The softened ends of the troughs leave the radii intact.
            die=falloff((s-15.04)/.37)+falloff((s-16.96)/.36)
            flat=falloff((u+.62)/1.52)
            lip=.046*falloff((s-14.05)/.36)+.06*falloff((s-18.02)/.26)
            if i%len(profile)<26 and v>0:
                v+=(-.179*die+.078*flat+lip)*(1-(u/w)**4)*(v/h)
            return (s+.021*u+.062*u*die,u,v+.026*u)
        for quadrant in range(4):
            du,dv=((-1 if quadrant in (1,2) else 1),(-1 if quadrant in (2,3) else 1))
            radius=.79*h
            for a in np.linspace(quadrant*pi/2,(quadrant+1)*pi/2,7):
                u=du*(w-radius)+radius*cos(a)
                v=dv*(h-radius)+radius*sin(a)
                ring.append(roll(u,v))
            if quadrant in (0,2):
                for k in range(1,9):
                    ring.append(roll(du*(w-radius)*(1-2*k/9),dv*h))
        rings.append(ring)
    def finish(i,j):
        # Worn plating on one shoulder. On the inner wall it stays dull.
        if 3<j<19 and (i in (2,3,4,23,24) or (i==5 and 11<j<18)):
            return m['nickel']
        if (i in (6,10,14,18,21) and 6<j<16) or (4<i<18 and 17<=j<20):
            return m['alloy']
        return m['swage']
    sleeve.profile(rings,finish,caps=False)
    sleeve.mesh(col,[pose],L)


# The profile comes up over the rolled selvedge, through a pressure
# channel, then over the low soft crown. The denser stations either side
# of the crown are under the needle rows.
SECTION=[(1,0),(.99,.56),(.954,.94),(.905,1.06),(.848,.94),
         (.79,.70),(.716,.82),(.666,.87),(.606,.89),(.544,.915),
         (.462,.93),(.35,.96),(.20,.98),(0,1)]
SECTION += [(-u,v) for u,v in reversed(SECTION[:-1])]
SECTION += [(u,-v) for u,v in reversed(SECTION[1:-1])]


def seam_lines():
    """Needle marks measured from the end. One row wanders inwards."""
    rng=random.Random(SEED)
    rows=[]
    for side in (-1,1):
        row=[]
        for i in range(STITCHES+1):
            d=2.04+1.46*i+rng.uniform(-.13,.13)+.088*side
            u=.61*side+rng.uniform(-.045,.045)
            if side>0:
                u+=.069-.114*(i/STITCHES)
            row.append((d,u))
        rows.append(row)
    # The perimeter and diagonals reuse the four corner holes. A short
    # last stride kicks the crossing off centre, leaving the cord intact.
    def run(a,b,n):
        row=[a]
        for k in range(1,n):
            t=(k+rng.uniform(-.065,.065))/n
            row.append((a[0]+(b[0]-a[0])*t+rng.uniform(-.05,.05),
                        a[1]+(b[1]-a[1])*t+rng.uniform(-.027,.027)))
        rows.append([*row,b])
    lo,hi=rows
    run(lo[0],hi[0],2)
    run(lo[-1],hi[-1],2)
    run(lo[0],hi[-1],5)
    run(hi[0],lo[-1],5)
    return rows


def needle_holes(rows):
    return rows[:2]+[row[1:-1] for row in rows[2:]]


def falloff(x):
    return exp(-x*x)


def ease(x):
    k=max(0.,min(x,1.))
    return k*k*(3-2*k)


class Cloth:
    """One tape, rolled back toward the cabin and stitched down.

    a is actual run of the fabric in mm, u spans -1 to +1 across it,
    v measures thickness in half-gauges. A and B are the tangencies of
    the half turn. The cut is on the outer return, facing the cabin.
    """
    def __init__(self,L,m):
        self.L=L
        self.m=m
        self.A=L-ROLL_RADIUS
        self.B=self.A+pi*ROLL_RADIUS
        self.end=self.B+RETURN-ROLL_RADIUS
        self.seam=seam_lines()
        rng=random.Random(SEED+3)
        self.press=[(d,u,rng.uniform(.64,1.17)) for row in needle_holes(self.seam) for d,u in row]

    def pressure(self,d,u):
        if d>14:
            return 0.
        return sum(tension*falloff((d-h)/.39)*falloff((u-w)/.15)
                   for h,w,tension in self.press if abs(h-d)<1.2)

    def point(self,a,u,v):
        h=GAUGE*.5
        # Fold out around a radius, then press the two plies together.
        alpha=max(0.,min(pi,(a-self.A)/ROLL_RADIUS))
        s=min(a,self.A)+ROLL_RADIUS*sin(alpha)-max(0.,a-self.B)
        d=self.L-s
        cut=ease(1-(self.end-a)/1.83)
        line=d-19-1.35*u
        crease=falloff(line/1.73)
        pinch=falloff((s-18.9)/2.26)
        side=1 if u>0 else -1
        # Flattened then slightly plucked-up edge beside the eye and
        # at two distinct places on the web.
        rub=falloff((d-46)/2.86) if side<0 else falloff((d-7.4)/1.65)
        crown=(.15+.056*sin(.27*s)+.105*crease)*(u*u-.30)
        crown+=.082*sin(1.46*s+.8*u)*rub
        # Pressure set, across the yarns on the diagonal. Its two shoulders
        # face different parts of the cabin as the web rolls through the light.
        crown+=.31*falloff((line-1.25)/1.93)-.17*falloff((line+1.14)/1.36)
        crown+=.14*falloff((d-91+.81*u)/2.46)*(.64-u)
        # Two shallow bows out of the plane where the old fold opened.
        # The firm bound edges peel back on different sides of the bend.
        cup=.38*falloff((d-32)/9)-.31*falloff((d-54)/15)
        cup+=.282*falloff((d-85)/13)-.256*falloff((d-120)/16)
        crown+=cup*(u*u-.30)+.154*falloff((d-58)/25)*u**3
        tide=.012*sin(s*1.4)+.014*sin(s*.272+.9*u)+.006*sin(s*2.69+1.8*u)
        width=HALF*(1-.144*pinch+tide+.043*rub*sin(.7*s)-.037*crease)
        compression=self.pressure(d,u)
        pinch_fold=falloff((d-6.2)/4.85)*falloff((abs(u)-.611)/.175)
        if d<15:
            crown+=.072*sin(d*3.8+u)*pinch_fold
            crown+=.142*(u*u-.45)*falloff((d-3.4)/3.2)
            width-=.055*compression+.198*falloff((d-.39)/1.01)*(.9+.76*u)
            width+=.058*falloff((d-2.12)/1.2)
        h*=1-.31*compression-.108*pinch_fold-.31*crease-.23*pinch
        h*=1+.08*rub*abs(u)**4+.042*sin(1.9*a+.9*u)
        # A rounded pressed edge on the cut face. A little of the last
        # transverse yarns still stands up there.
        h*=1-.24*ease((a-self.end+.115)/.115)
        z=v*h
        step=ease((16-d)/13)
        # One corner of the turned end has been rolled down tighter.
        bias=(-.75*u-.44*u*u+.115*sin(4*u))*step
        bias+=cut*(.387*u+.12*u*u+.075*sin(16*u)+.048*sin(34*u))
        forward=ROLL_RADIUS*(1-cos(alpha))
        shift=0
        if a>self.B:
            lift=.679+.60*falloff((d-ROLL_RADIUS)/1.79)
            lift+=cut*(.37-.09*u+.16*sin(4*u)+.062*sin(17*u))
            forward=lift-.046*compression
            shift=.061*ease((d-.7)/7)+.053*cut
        y=width*u+shift
        if d<18:
            y+=.016*sin(14.6*a+.7*u)*u**5
        height=forward+crown+z*cos(alpha)
        if v>0 and 1.45<d<14.75:
            # Flatten the inward crests against a common contact surface
            # in the pressed stack. The folded edge stays round.
            seat=.334+.128*((y/HALF)**2-.3)-.015*compression
            face=1 if a<self.A else -1
            depth=face*(height-seat)+.013
            if depth>-.012:
                pad=ease((d-1.45)/1.1)*ease((14.75-d)/2)
                height-=pad*face*(depth if depth>.012 else (depth+.012)**2/.048)
        return (s+bias-z*sin(alpha),y,height)

    def surface(self,a,u):
        m=self.m
        d=max(0,self.A-a)+max(0,a-self.B)+ROLL_RADIUS
        if a>self.end-.5+.11*sin(5.5*u):
            return m['seal']
        if abs(d-19-1.35*u)<.94:
            return m['crease']
        if abs(u)>.813:
            if (43<d<49 and u<-.88) or (5.7<d<8.5 and u>.88):
                return m['rub']
            return m['edge']
        if abs(u)>.75 or a>self.A:
            return m['hem']
        return m['warp']

    def webbing(self):
        body=Part('Tape')
        end=Part('End')
        start=self.L-JOIN
        front=np.linspace(17.78,start,STATIONS)
        turn=np.r_[np.linspace(start,self.A,UNDER_FOLD),
                   np.linspace(self.A,self.B,BEND_STATIONS)[1:],
                   np.linspace(self.B,self.end-.15,OVER_FOLD)[1:],
                   self.end-.077,self.end-.023,self.end]
        for part,distances in ((body,front),(end,turn)):
            rings=[[self.point(a,u,v) for u,v in SECTION] for a in distances]
            part.profile(rings,lambda i,j:self.surface(distances[i],SECTION[j][0]),caps=False)
            part.draft=[(.5+u*HALF/MAP_W,a/MAP_L) for a in distances for u,v in SECTION]
        # Close the cut across the bias using little quads. No broad flat
        # cap over the ripples of the fabric. The other cut is in the swage.
        n=len(SECTION)
        base_index=len(end.points)-n
        for j in range(n//2):
            ids=[base_index+(k%n) for k in (j,j+1,-j-1,-j)]
            end.faces.append(tuple(dict.fromkeys(ids)))
            end.mats.append(self.m['cut'])
        return body,end

    def sewing(self):
        """Lock stitches drawn into the needle holes on both sides."""
        part=Part('Lock stitches')
        part.draft=[]
        rng=random.Random(SEED+1)
        for row_index,row in enumerate(self.seam):
            perimeter=row_index<2
            material=self.m['thread' if row_index<4 else 'flax']
            for (d1,u1),(d2,u2) in zip(row,row[1:]):
                stride=((d2-d1)**2+(HALF*(u2-u1))**2)**.5
                for face in (-1,1):
                    strand=[]
                    offset=rng.uniform(-.013,.011)
                    slack=rng.uniform(-.019,.015)
                    bite=rng.uniform(.085,.142)
                    for f in np.linspace(0,1,STITCH_POINTS if perimeter else 10):
                        t=f-.064*sin(2*pi*f)
                        d=d1+t*(d2-d1)
                        # Opposite sides of the puncture receive the
                        # outgoing and incoming lengths of twisted cord.
                        u=u1+t*(u2-u1)+offset*sin(pi*t)+.007*face*sin(2*pi*t)
                        a=self.L-d if face<0 else self.B+d-ROLL_RADIUS
                        s,x,y=self.point(a,u,-.89)
                        # Thread legs bite in. Small flattened span between
                        # them under tension, following the local surface.
                        leg=min(t,1-t)*stride
                        lift=.025+(.011+slack)*sin(pi*t)-.205*falloff(leg/bite)
                        if row_index==5:
                            lift+=.158*falloff((d-6.44)/.47)
                        strand.append((s,x,y+face*lift))
                    # The top thread is drawn taut by the bobbin. Pressure
                    # dimples remain in the cloth, mostly below the cord.
                    path=np.array(strand)
                    q=np.linspace(0,1,len(path))
                    q-=.064*np.sin(2*pi*q)
                    path[:,:2]=.24*path[:,:2]+.76*((1-q[:,None])*path[0,:2]+q[:,None]*path[-1,:2])
                    part.thread(path,THREAD_RADIUS*rng.uniform(.92,1.07),material,
                                sides=(8 if perimeter else 7) if face>0 else 6)
        for row in needle_holes(self.seam):
            for d,u in row:
                # Needles pass through both plies. Keep the lock inside.
                lower=self.point(self.L-d,u,-.38)
                upper=self.point(self.B+d-ROLL_RADIUS,u,-.38)
                part.thread((lower,upper),.088,self.m['thread'])
        return part

    def bindings(self):
        """Uncompressed turns of the edge binding, raised by local abrasion."""
        out=Part('Selvedge wear')
        rng=random.Random(SEED+2)
        for side,offset,turns in ABRASION:
            path=[]
            radii=[]
            for t in np.linspace(0,turns,turns*BIND_POINTS+1):
                d=offset+PICK*t
                # The raised turns are on the face, next to the needle
                # track on the doubled end, with one shorter rub above it.
                a=self.B+d-ROLL_RADIUS if side>0 else self.L-d
                phase=t*2*pi+pi+rng.uniform(-.09,.09)
                wear=falloff((d-(7.4 if side>0 else 46))/1.7)
                flat=.89+(.080+wear*.03)*cos(phase)
                v=(.87+.13*wear-.058*cos(t*1.8))*sin(phase)
                path.append(self.point(a,side*flat,v))
                radii.append(.053+.027*wear+.012*sin(3.8*t)+rng.uniform(-.008,.008))
            out.thread(path,radii,self.m['edge'],sides=6)
            # Only at the two chafed spots. Loosen a few flattened picks
            # individually, with both ends of each still taken in by the web.
            for j in range(4 if side<0 else 3):
                start=offset+(j+.75)*PICK+rng.uniform(-.16,.21)
                reach=rng.uniform(.48,1.36)
                lift=rng.uniform(.22,.56)
                path=[]
                for q in np.linspace(0,1,12):
                    d=start+q*reach
                    a=self.B+d-ROLL_RADIUS if side>0 else self.L-d
                    face=-side
                    p=np.array(self.point(a,.924*side,face*.39))
                    p[1]+=side*lift*sin(pi*q)*(1+.18*sin(7*q+j))
                    p[2]+=face*.36*sin(pi*q)*sin(4*q+j)
                    path.append(p)
                out.thread(path,rng.uniform(.033,.059),self.m['rub'],sides=6)
        return out

    def fibres(self):
        """Every loose end begins under a seam or inside the woven edge."""
        part=Part('Caught fibres')
        for i,(u,length,dx,dz) in enumerate(FIBRE_TIPS):
            p=np.array(self.point(self.end-.14,u,-.22))
            # The exposed warp doubles back as the last pick loses tension.
            path=[p+np.array((-length*a+.15*a*sin(6*a+i),
                             dx*a+(.24-.067*i)*sin(5.8*a)+.26*sin(3.6*a+i)*a,
                             dz*a+.105*sin(5.4*a)*cos(i)))
                  for a in np.linspace(0,1,15)]
            part.thread(path,np.linspace(.074,.014,len(path)),self.m['thread'],sides=6,
                        spring=.091*length)
        for d,u in PULLED_EDGES:
            path=[]
            for a in np.linspace(0,1,18):
                # Carry one little fibre out of the worn binding as the
                # adjacent loops stretch. Its base lies inside the edge.
                point=self.point(self.L-d-3.12*a,u*.94,.22*a)
                point=np.array(point)
                point[1]+=u*(1.18*sin(pi*.85*a)+.142*sin(8.04*a))
                point[2]+=.46*sin(4.3*a)
                path.append(point)
            part.thread(path,np.linspace(.10,.025,len(path)),self.m['rub'],spring=.24)
        # A snag on the face of the web, returning into the same warp.
        pull=[self.point(self.L-28.1+3.66*t,-.266+.117*sin(pi*t)*(.75-.29*cos(6*t)),
                         .42+1.95*sin(pi*t)*(.83-.23*sin(5.6*t)))
              for t in np.linspace(0,1,24)]
        part.thread(pull,.103,self.m['rub'])
        return part


def build():
    col=base.group('LIFE')
    spine=Spine()
    L=spine.length
    m=materials(L)
    pin=spine.pose(TAKES[0][2],1)
    eye(col,m,pin,L)
    eye_loop(col,m,pin,L)
    ferrule(col,m,pin,L)
    tape=Cloth(L,m)
    parts=(*tape.webbing(),tape.sewing(),tape.fibres(),tape.bindings())
    # Only one copy renders at a time. All three share the fixed fittings.
    for suffix,epochs,keys in TAKES:
        poses=[spine.pose(keys,f) for f in range(1-BAKE_STEP,BAKE_LAST+1+BAKE_STEP,BAKE_STEP)]
        for part in parts:
            ob=part.mesh(col,poses,L,'.'+suffix)
            base.epochs(ob,*epochs)
            # These versions each span a whole camera take. There is no
            # temporal cut in the deformation at a change of worlds.
            ob.cycles.use_motion_blur=True
            ob.cycles.use_deform_motion=True
