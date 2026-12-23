"""Woven jumpers. Solid hose section, arc-length UVs, packed procedural
over/under relief. Ordinary relative keys from a driven torsional spring.
"""
import math, random, numpy as np, bpy
from math import sin, cos, pi, tau
from mathutils import Vector
import base as b, shared as s

SEED=617
OXIDE_ATTR="STEEL_Tarnish"
RINGS=158
SIDES=24
SOLVER_HZ=140
DARK_SEGMENTS=21
PIN_XY=(.082,.064)
STOP=-.392
LIMIT=.46
# distance to keeper computed at the lowest point of the loose bend
Z_BOW=.004
RADIUS=.0066
KEEPERS=((.041,.061,.119),(.046,.061,.037),(.041,.061,-.081))
DARK_PATH=((-.016,.061,.180),(-.016,.117,.179),(.043,.061,.151),KEEPERS[0],
           (.039,.061,.088),(.043,.061,.066),KEEPERS[1],
           (.050,.061,-.002),(.045,.061,-.048),KEEPERS[2],
           (.038,.061,-.106),(.030,.065,-.118),(.014,.072,-.120),
           (-.016,.087,-.126),(-.015,.096,-.163),(-.015,.063,-.163))


def weave_tile():
    """An original tile with four bundles in each direction, three wire
    strands in a bundle. Channels: height, ambient occlusion, wire tone."""
    n=256
    u,v=np.meshgrid((np.arange(n)+.5)*4/n,(np.arange(n)+.5)*4/n)
    h1,h2=u+v,u-v
    # Two over, two under. A little unequal draw between adjacent
    # bundles and the fine striations of the parallel tinned wires.
    def cord(x,y,hand):
        row=np.floor(x+.5)
        arch=np.tanh(2.6*np.cos(.5*pi*(y+row+.5)))*hand
        edge=np.abs(np.cos(pi*x))**.28
        grain=np.sin(6*pi*x+.31*np.sin(pi*y))
        height=.08+.50*edge+.268*arch+.091*grain
        return height,.44+hand*.18+.14*grain+.11*np.cos(row*pi)
    a,ga=cord(h1,h2,1)
    b1,gb=cord(h2,h1,-1)
    z=np.maximum(a,b1)
    occ=np.clip((z-.296)*1.81,0,1)
    shade=np.where(a>b1,ga,gb)
    data=np.stack((z,occ,shade,np.ones_like(z)),axis=-1).astype('f')
    im=bpy.data.images.new('STEEL_Woven sleeve',width=n,height=n,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im


def woven(k,name,tile,core,ridge,metal,rough,depth):
    mat=k.mat(name,ridge,metal,rough,noise=415.,bump=.000056)
    nt=mat.node_tree
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    def new(t,x,y):
        q=nt.nodes.new('ShaderNode'+t)
        q.location=(x,y)
        return q
    tc=next(e for e in nt.nodes if e.type=='TEX_COORD')
    tex=new('TexImage',-1110,552)
    tex.image=tile
    link(tc.outputs['UV'],tex.inputs[0])
    sep=new('SeparateColor',-757,579)
    link(tex.outputs[0],sep.inputs[0])
    bs=new('Bump',-191,409)
    bs.inputs['Strength'].default_value=.85
    bs.inputs['Distance'].default_value=depth
    link(sep.outputs[0],bs.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,bs.inputs['Normal'])
    link(bs.outputs[0],p.inputs['Normal'])
    mul=new('Math',-558,587)
    mul.operation='MULTIPLY_ADD'
    mul.inputs[1].default_value=.78
    mul.inputs[2].default_value=.22
    link(sep.outputs[2],mul.inputs[0])
    factor=new('Math',-370,659)
    factor.operation='MULTIPLY'
    link(mul.outputs[0],factor.inputs[0])
    link(sep.outputs[1],factor.inputs[1])
    tint=new('MixRGB',-110,644)
    tint.inputs[1].default_value=s._rgba(core)
    tint.inputs[2].default_value=s._rgba(ridge)
    link(factor.outputs[0],tint.inputs[0])
    # A separate lengthwise variation belongs to the mesh itself and travels
    # with the cable. Heat and water darken the copper under the two swages.
    grime=new('Attribute',-468,1072)
    grime.attribute_name=OXIDE_ATTR
    stain=new('MixRGB',138,871)
    stain.blend_type='MULTIPLY'
    link(grime.outputs['Fac'],stain.inputs[0])
    link(tint.outputs[0],stain.inputs[1])
    stain.inputs[2].default_value=(.39,.215,.14,1)
    link(stain.outputs[0],p.inputs['Base Color'])
    polish=new('Math',-172,1124)
    polish.operation='MULTIPLY_ADD'
    link(grime.outputs['Fac'],polish.inputs[0])
    polish.inputs[1].default_value=.187
    link(p.inputs['Roughness'].links[0].from_socket,polish.inputs[2])
    link(polish.outputs[0],p.inputs['Roughness'])
    # Prevent micro relief sliding on the braid under deformation.
    n=next(t for t in nt.nodes if t.type=='TEX_NOISE')
    uv=new('VectorMath',-1101,25)
    uv.operation='SCALE'
    uv.inputs['Scale'].default_value=.0138
    link(tc.outputs['UV'],uv.inputs[0])
    link(uv.outputs[0],n.inputs[0])
    return mat


def span(controls,n=18):
    """Chain of smooth cubic segments including both fixed ends."""
    pts=[]
    for a in range(0,len(controls)-1,3):
        w,x,y,z=map(Vector,controls[a:a+4])
        for i in range(n):
            t=i/n
            u=1-t
            pts.append(w*(u**3)+x*(3*u*u*t)+y*(3*t*t*u)+z*t**3)
    return pts+[z]


def sweep(k,par,name,pts,rad,mat,facets,periods):
    """Rotation-minimising frame. Both ends disappear into glands."""
    rings=[]
    lengths=[0]
    x=Vector((1,0,0))
    # Tiny changes of set along pressed cable. Keep the two swages round
    # and let gravity show a slightly flatter section on the unsupported bow.
    rng=random.Random(SEED+facets)
    upset=0.
    for i,p in enumerate(pts):
        t=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        if abs(x.dot(t))>.998:
            x=Vector((0,1,0))
        x=(x-t*x.dot(t)).normalized()
        y=t.cross(x)
        if i:
            lengths.append(lengths[-1]+(p-pts[i-1]).length)
        pos=i/(len(pts)-1)
        upset=.68*upset+rng.gauss(0,.000044)
        crimp=min(1.,min(pos,1-pos)*28)
        # A strand assembly crushed slightly oval at the guide, under
        # tension from the terminals. The rubber flex stays round at clips.
        flatten=(.069 if name=='Loose braid' else .014)*crimp
        # The point of contact has set into the weave.
        drag=math.exp(-((pos-.493)/.058)**2) if name=='Loose braid' else 0
        for j in range(facets):
            theta=tau*j/facets
            d=rad+crimp*(upset+rng.uniform(-.000039,.000039))
            d+=drag*.000365*abs(cos(theta))
            rings.append(p+x*(d*(1-flatten)*cos(theta))+y*(d*(1+flatten)*sin(theta)))
    f=[]
    uv=[]
    for i in range(len(pts)-1):
        v1,v2=(v*periods/(tau*rad) for v in lengths[i:i+2])
        for j in range(facets):
            a,c=i*facets+j,i*facets+(j+1)%facets
            f.append((a,c,c+facets,a+facets))
            u1,u2=(j*periods/facets,(j+1)*periods/facets)
            uv.extend((u1,v1,u2,v1,u2,v2,u1,v2))
    # Seal the cable under each compression fitting.
    f.append(tuple(reversed(range(facets))))
    f.append(tuple(range(len(rings)-facets,len(rings))))
    uv.extend([0.]*(4*facets))
    ob=k.mesh(name,rings,f,mat,par,smooth=True)
    ob.data.polygons[-1].use_smooth=False
    ob.data.polygons[-2].use_smooth=False
    uv_data=ob.data.uv_layers.new(name='STEEL_Lay')
    uv_data.data.foreach_set('uv',uv)
    # Soot held in the weave. Low-pass twice along the wire and round the
    # circumference to get irregular clumps of deposit under the ferrules.
    field=np.random.default_rng(SEED+facets).standard_normal((len(pts),facets))
    for j in range(4):
        for axis in (0,1):
            field=.5*field+.25*(np.roll(field,1,axis)+np.roll(field,-1,axis))
    travel=np.array(lengths)[:,None]
    age=.172+.454*field+.644*np.exp(-travel/.013)+.753*np.exp(-(lengths[-1]-travel)/.018)
    if name=='Loose braid':
        u=np.linspace(0,1,len(pts))[:,None]
        age+=.32*field+.19*np.exp(-((u-.735)/.064)**2)
        age-=.22*np.exp(-((u-.49)/.063)**2)
    soil=ob.data.attributes.new(OXIDE_ATTR,'FLOAT','POINT')
    soil.data.foreach_set('value',np.clip(age,0,1).astype('f').ravel())
    ob.data.update()
    return ob


def ground(t):
    # Weighted lower loop. Ends fair into straight ferrules.
    fall=16*t*t*(1-t)**2
    w=(1.0+.34*(t-.5))*fall
    return Vector((PIN_XY[0]+w*.032,PIN_XY[1]-w*.034,
                   .157-.258*t-.024*fall))


def bake(ob,pts,facets):
    # Two keys span a rigid rotation of each centreline point round the
    # vertical chord. They preserve cable length and both gland tangents.
    ob.shape_key_add(name='Basis')
    keys=ob.data.shape_keys
    keys.name='STEEL_Captive braid'
    sideways=ob.shape_key_add(name='Shudder')
    inward=ob.shape_key_add(name='Shortening')
    rebound=ob.shape_key_add(name='Recoil')
    sideways.slider_min=-1.
    rebound.slider_min=-1.
    for i,p in enumerate(pts):
        u,v=p.x-PIN_XY[0],p.y-PIN_XY[1]
        for j in range(i*facets,(i+1)*facets):
            sideways.data[j].co+=Vector((-v,u,0))
            inward.data[j].co+=Vector((-u,-v,0))
            # The first antisymmetric mode has a node at the stop.
            rebound.data[j].co+=Vector((-v,u,0))*(.32*(i/(len(pts)-1)-.5))
    # Damped torsion with impulsive excitation and a unilateral stop.
    # Burn in at the real capture rate. Shutter handles allow fractional sampling.
    # Use one absolute range-time solution in every view. Align the sample
    # lattice with the 35 fps witness camera for the closest cut.
    rng=random.Random(SEED+9)
    pos,vel,pulse=0.,0.,0.
    twitch,speed=0.,0.
    dt=1/SOLVER_HZ
    origin=b.time_at(0,'S3')
    for tick in range(-int((origin+1.)*SOLVER_HZ),math.ceil((b.END_T+.09-origin)*SOLVER_HZ)+1):
        if tick==-230:
            rng=random.Random(SEED)
        pulse*=.828
        if rng.random()<.044:
            pulse+=rng.uniform(-240,210)
        t=origin+tick*dt
        blast=math.exp(-((t-6.35)/.57)**2)
        # Bias toward the hard stop as the rising engines approach the port.
        force=1.10*(.91+1.09*blast)*(pulse+rng.gauss(0,145))
        vel+=dt*(force-14.2*vel-597*(pos+.055+.10*blast))
        pos+=vel*dt
        speed+=dt*(force*4.25-35*speed-3030*twitch)
        twitch+=speed*dt
        if pos<STOP:
            pos=STOP
            speed+=vel*2.8
            vel*=-.33
        elif pos>LIMIT:
            pos=LIMIT
            vel*=-.42
        frame=b.frame_at(t)
        if frame>=-1:
            sideways.value=sin(pos)
            inward.value=1-cos(pos)
            rebound.value=min(1.,max(-1.,twitch))
            for key in (sideways,inward,rebound):
                key.keyframe_insert('value',frame=frame)
    keys.animation_data.action.name='STEEL_Cable against stop'


def build(k,m,par):
    tile=weave_tile()
    tinned=woven(k,'Tinned copper',tile,'201B16','A09E90',.83,.40,.00047)
    tarred=woven(k,'Rubberized cord',tile,'161519','363435',.09,.57,.00023)
    pts=[ground(i/RINGS) for i in range(RINGS+1)]
    ground_strap=sweep(k,par,'Loose braid',pts,RADIUS,tinned,SIDES,3)
    bake(ground_strap,pts,SIDES)
    fixed=span(DARK_PATH,DARK_SEGMENTS)
    # Keep all three clamps seated. Let a small unrestrained belly stand
    # away from the steel on the longest unsupported part of the run.
    for i in range(2*DARK_SEGMENTS,3*DARK_SEGMENTS):
        t=i/DARK_SEGMENTS-2.
        fixed[i]+=Vector((-.0044,.0102,0))*16*t*t*(1-t)**2
    sweep(k,par,'Bond strap',fixed,.0057,tarred,20,3)
    binding(k,m,par,fixed)
    boots(k,m,par,fixed)


def binding(k,m,par,centres):
    """Three laps of friction tape. Pressed flat over the splice with a
    ridge only at the overlap. The torn end was put down at an angle."""
    d=DARK_SEGMENTS
    v,f=[],[]
    n=126
    rng=random.Random(3139)
    # Fold onto the previous lap and then tighten onto the cord. Full
    # profile in mm, including the dark selvage and the feathered edge.
    prof=((.00,5.48),(.00,6.25),(.09,6.36),(.27,6.26),
          (.43,6.09),(.77,6.04),(1.,6.03),(1.,5.48))
    count=len(prof)
    for i in range(n+1):
        u=i/n
        seam=(max(0.,u-.89)/.11)**2
        draw=.389+.278*u+.0073*sin(7.2*u)-.0033*sin(15.6*u)
        wrinkle=rng.uniform(-.059,.059)
        for a1,(w,r) in enumerate(prof):
            j=2*d+(draw+.104*w+.0017*sin(34*u+2*w)+.00072*wrinkle)*d
            a=int(j)
            p,q=centres[a:a+2]
            t=(q-p).normalized()
            x=t.cross(Vector((0,1,0))).normalized()
            y=t.cross(x)
            theta=tau*(.24+3.43*u+seam*(.14*w-.032*sin(8*w)))
            if a1 not in (0,count-1):
                r+=.038*sin(4.1*theta+.024*i+1.6*w)+.073*u+wrinkle
                r+=seam*(.132+.109*cos(w*5.5))
            v.append(p.lerp(q,j-a)+(x*cos(theta)+y*sin(theta))*(r*.001))
        if i:
            for j in range(count):
                a,c=count*(i-1)+j,count*(i-1)+(j+1)%count
                f.append((a,a+count,c+count,c))
    f.extend((tuple(range(count)),tuple(reversed(range(len(v)-count,len(v))))))
    mat=k.mat('Rubber friction tape','252321',.015,.66,noise=963,bump=.00031)
    ob=k.mesh('Bound splice',v,f,mat,par)
    ob.data.materials.append(m['seal'])
    for face in ob.data.polygons:
        if face.index<len(f)-2:
            face.use_smooth=1<=face.index%count<=5
            if face.index%count in (0,6):face.material_index=1


def boots(k,m,par,fixed):
    """Compliant insulators over the cord behind both terminal nuts.
    The moulded ribs taper into the cloth. Sweep around the actual flex."""
    for j,run in enumerate((fixed,fixed[::-1])):
        path=np.asarray(run)
        lengths=np.cumsum([0.]+[(q-p).length for p,q in zip(run,run[1:])])
        def pos(d):
            return Vector(tuple(np.interp(d,lengths,path[:,i]) for i in range(3)))
        v,f=[],[]
        n=18
        profile=((.0007,.00806),(.0032,.0085),(.0055,.00844),(.0063,.0077),
                 (.0084,.00751),(.0089,.00816),(.0103,.00816),(.0108,.0073),
                 (.0129,.0071),(.0134,.0078),(.0152,.0078),(.0158,.00685),
                 (.0182,.00674),(.0207,.00611),(.0214,.00542))
        x=Vector((1,0,0))
        for i,(d,r) in enumerate(profile):
            d*=.84 if j else 1.
            p=pos(d)
            t=(pos(d+.00062)-pos(d-.00062)).normalized()
            x=(x-t*t.dot(x)).normalized()
            y=t.cross(x)
            for a in range(n):
                u=tau*a/n
                v.append(p+(x*cos(u)+y*sin(u))*r)
                if i:
                    c=(i-1)*n+a
                    e=(i-1)*n+(a+1)%n
                    f.append((c,e,e+n,c+n))
        f.append(tuple(reversed(range(n))))
        f.append(tuple(range(len(v)-n,len(v))))
        ob=k.mesh('Flex strain relief',v,f,m['seal'],par,smooth=True)
        ob.data.materials.append(m['iron'])
        for p in ob.data.polygons:
            if p.index//n in (0,1):p.material_index=1
