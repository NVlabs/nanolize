"""Gando, before dawn. The two scientists working astride the crown.
Apron coordinates under CREW_Apron. No runtime dependencies.

Pose is in metres, +s toward the tail. Anatomical left is starboard.
Articulation is baked as object transforms and absolute mesh keys.
The forearm has a common basis with TOUCH, see working_sleeve().
"""
from math import pi, tau, sin, cos, sqrt
import math
from functools import lru_cache
import numpy as np
import bpy
from mathutils import Matrix
import base, shared

WEAVE = {'Rolled','Chalk','Celery','Rag'}
SEED = 19730630
PEOPLE = (base.WORKER, base.OTHER)
SIDES = (-1, 1)
FLYAWAYS = 4
HAIR_GROUPS = (72,45,38)
TEMPLE_TUFTS = 56
NAPE_STRANDS, PART_STRANDS = 102, 34
DARN_WARP, DARN_WEFT = 41, 11
CUFF_NAP = 102
DARN_TACKS = 7
DARN_ENDS = 2
CLOTH_WEAVE_M = .197
ROLL_STITCH_PITCH = .047
KEEPERS = (.021,.85,1.62,2.39,3.09,3.89,5.56)
ACTION_END = 216
CUFF_DIV = 128
SLEEVE_ROWS, SLEEVE_AROUND = 148, 110
FELL_COL = SLEEVE_AROUND//5
FIRST_FRAME, LAST_FRAME = -2, ACTION_END+2
P = 'CREW_'
X,Y,Z = np.eye(3)
C,S = np.cos,np.sin
arr = lambda v: np.array(v,dtype=float)
L = np.linspace
H = base.CROWN_H
wind = arr(base.WIND)
materials = {}


def unit(v):
    v=arr(v)
    return v / np.maximum(1.e-9,np.linalg.norm(v,axis=-1,keepdims=True))


def basis(v, up=Z):
    """Columns are the local x,y,z vectors. Long axis x."""
    x=unit(v)
    y=unit(np.cross(up,x))
    return np.stack([x,y,np.cross(x,y)],axis=-1)


def axial(v, guide=Z):
    """Long axis z. First radial sample points toward guide."""
    d=unit(v)
    q=unit(np.cross(d,guide))
    return np.stack([np.cross(q,d),q,d],axis=-1)


def gauss(d,w):
    return np.exp(-(d/w)**2)


def smooth(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)


def xyz(x,y,z):
    return np.stack(np.broadcast_arrays(x,y,z),axis=-1)


def val(q):
    return np.asarray(q)[...,None]


def grid(length,sides):
    return L(0.,1.,length)[:,None],L(0.,tau,sides,endpoint=False)[None,:]


def interp(t,rows):
    """Cubic through measured cross sections (knot values, then channels)."""
    m=arr(rows)
    h=m[:,0]
    x=m[:,1:]
    v=np.gradient(x,axis=0)/np.gradient(h)[:,None]
    t=np.clip(t,h[0],h[-1])
    a=np.clip(np.searchsorted(h,t)-1,0,len(h)-2)
    b=a+1
    step=val(h[b]-h[a])
    r=val(t-h[a])/step
    out=x[a]+(x[b]-x[a])*smooth(r)+step*r*(1.-r)*((1.-r)*v[a]-r*v[b])
    return np.moveaxis(out,-1,0)


def textile(nt,shade,bump,bsdf):
    # Linen height provides the drifts and slubs of plain weave. Pattern
    # coordinates follow cloth on the arm even when the elbow bends.
    import assets
    key=P+'Plainweave'
    img=bpy.data.images.get(key)
    if img is None:
        path=assets.path('rough_linen','disp')
        # Do not change another department's existing image or its colour space.
        found=next((i for i in bpy.data.images if i.filepath==path),None)
        if found:
            img=found.copy()
            img.colorspace_settings.name='Non-Color'
        else:
            img=assets.image(path,'Non-Color')
        img.name=key
    def add(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    tc=add('Attribute',-1100,-520)
    tc.attribute_name=P+'Pattern'
    tex=add('TexImage',-850,-540)
    tex.image=img
    nt.links.new(tc.outputs['Vector'],tex.inputs[0])
    mix=add('MixRGB',-420,-600)
    mix.inputs[0].default_value=.74
    mix.blend_type='MULTIPLY'
    nt.links.new(shade,mix.inputs[1])
    remap=add('MapRange',-600,-560)
    remap.inputs['To Min'].default_value=.49
    remap.inputs['To Max'].default_value=1.61
    nt.links.new(tex.outputs[0],remap.inputs[0])
    nt.links.new(remap.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],bsdf.inputs['Base Color'])
    ridge=add('Bump',-255,-555)
    ridge.inputs['Distance'].default_value=.00031
    ridge.inputs['Strength'].default_value=.47
    nt.links.new(tex.outputs[0],ridge.inputs['Height'])
    nt.links.new(bump,ridge.inputs['Normal'])
    nt.links.new(ridge.outputs['Normal'],bsdf.inputs['Normal'])


def pattern(me,v,loop):
    # Flatten strips in the rest pose. Close the back of tubes on a whole
    # number of repeats to avoid a moving discontinuity.
    n,m=v.shape[:2]
    horizontal=np.median(np.linalg.norm(np.diff(v,axis=1),axis=2).sum(axis=1))
    vertical=np.r_[0.,np.median(np.linalg.norm(np.diff(v,axis=0),axis=2),axis=1).cumsum()]
    width=horizontal/CLOTH_WEAVE_M
    U=np.arange(m)*(max(round(width),1)/m if loop else width/(m-1))
    if me.name==P+'Turnback':
        ring=v[n//2]
        U=np.unwrap(np.arctan2(ring[:,1],ring[:,0]))*max(round(width),1)/tau
    # Corner coordinates allow the same vertex to use 0 and 1 at the join
    co=xyz(U[None,:],vertical[:,None]/CLOTH_WEAVE_M,0.).reshape(-1,3)
    corners=np.zeros(len(me.loops),dtype=np.int32)
    me.loops.foreach_get('vertex_index',corners)
    attr=me.attributes.new(P+'Pattern','FLOAT_VECTOR','CORNER')
    data=co[corners]
    if loop:
        for corner in (1,2):
            ids=np.arange((m-1)*4+corner,(n-1)*m*4,4*m)
            last=ids[corners[ids]%m==0]
            data[last,0]=max(round(width),1)
    attr.data.foreach_set('vector',data.astype('f').ravel())


def material(name,rgb,rough=.65,sheen=0,metal=0,surface=None):
    m=bpy.data.materials.new(P+name)
    materials[name]=m
    m.diffuse_color=shared._linear('#'+rgb)
    m.use_nodes=True
    nt=m.node_tree
    b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value=m.diffuse_color
    b.inputs['Roughness'].default_value=rough
    b.inputs['Metallic'].default_value=metal
    b.inputs['Sheen Weight'].default_value=sheen
    b.inputs['Sheen Roughness'].default_value=.66
    if surface=='skin':
        b.inputs['Subsurface Weight'].default_value=.12
        b.inputs['Subsurface Scale'].default_value=.0035
    if surface:
        def node(kind,x,y):
            n=nt.nodes.new('ShaderNode'+kind)
            n.location=(x,y)
            return n
        tc=node('Attribute',-1100,120)
        tc.attribute_name=P+'Rest'
        n=node('TexNoise',-870,280)
        n.inputs['Scale'].default_value=75 if surface=='hair' else 36
        n.inputs['Detail'].default_value=3
        nt.links.new(tc.outputs['Vector'],n.inputs['Vector'])
        mix=node('MixRGB',-625,300)
        c=arr(m.diffuse_color)[:3]
        mix.inputs[1].default_value=(*(.67*c),1)
        mix.inputs[2].default_value=(*(c*1.28),1)
        if name=='Celery':
            mix.inputs[1].default_value=(*(.782*c),1.)
            mix.inputs[2].default_value=(*(1.161*c),1.)
        nt.links.new(n.outputs['Fac'],mix.inputs[0])
        mask=node('Attribute',-640,70)
        mask.attribute_name=P+'Wear'
        stain=node('MixRGB',-415,280)
        stain.inputs[2].default_value=(*(.46*c if surface!='twill' else (c*1.1+arr([.052,.037,.022]))),1.)
        nt.links.new(mask.outputs['Fac'],stain.inputs[0])
        nt.links.new(mix.outputs[0],stain.inputs[1])
        nt.links.new(stain.outputs[0],b.inputs['Base Color'])
        r=node('MapRange',-430,-50)
        r.inputs['To Min'].default_value=rough-.16
        r.inputs['To Max'].default_value=rough+.13
        nt.links.new(n.outputs['Fac'],r.inputs[0])
        nt.links.new(r.outputs[0],b.inputs['Roughness'])
        grain=node('TexNoise',-860,-90)
        grain.inputs['Scale'].default_value=1200 if surface!='hair' else 89
        grain.inputs['Detail'].default_value=2.
        nt.links.new(tc.outputs['Vector'],grain.inputs['Vector'])
        bump=node('Bump',-290,-320)
        bump.inputs['Strength'].default_value=.10 if surface=='hair' else .27
        bump.inputs['Distance'].default_value=.00018
        nt.links.new(grain.outputs['Fac'],bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'],b.inputs['Normal'])
        if surface=='skin':
            # Pigment at two scales. Speckling on the sun-browned arm
            # follows the same skin patch through movement.
            sun=node('TexNoise',-837,-496)
            sun.inputs['Scale'].default_value=168.
            sun.inputs['Detail'].default_value=2.4
            nt.links.new(tc.outputs['Vector'],sun.inputs['Vector'])
            spot=node('MapRange',-574,-490)
            spot.inputs['From Min'].default_value=.557
            spot.inputs['From Max'].default_value=.714
            spot.inputs['To Max'].default_value=.405
            nt.links.new(sun.outputs[0],spot.inputs[0])
            warmth=node('MixRGB',-232,301)
            warmth.inputs[2].default_value=(*(.58*c*arr([1.03,.79,.7])),1.)
            nt.links.new(spot.outputs[0],warmth.inputs[0])
            nt.links.new(stain.outputs[0],warmth.inputs[1])
            nt.links.new(warmth.outputs[0],b.inputs['Base Color'])
            grain.inputs['Scale'].default_value=279.
            bump.inputs['Strength'].default_value=.4
            bump.inputs['Distance'].default_value=.00033
            b.inputs['Subsurface Weight'].default_value=.16
            b.inputs['Subsurface Scale'].default_value=.0031
            stain.inputs[2].default_value=(*(c*arr([.47,.34,.29])),1.)
            mix.inputs[1].default_value=(*(c*arr([.54,.48,.51])),1.)
            mix.inputs[2].default_value=(*(c*arr([1.38,1.404,1.44])),1.)
        if name in {'Ink','Smoke','Socks','Leather','Oxblood','Sole','Burnt'}:
            # Break dried dust into streaks and small specks of exposed
            # twill or leather, all anchored in the undeformed pattern.
            is_pants=name in {'Ink','Smoke','Socks'}
            grain.inputs['Scale'].default_value=318. if is_pants else 219.
            bump.inputs['Distance'].default_value=.00052 if is_pants else .00083
            bump.inputs['Strength'].default_value=.51
            fine=node('MapRange',-587,-650)
            fine.inputs['From Min'].default_value=.29
            fine.inputs['From Max'].default_value=.714
            fine.inputs['To Min'].default_value=.052
            fine.inputs['To Max'].default_value=1.865
            nt.links.new(grain.outputs[0],fine.inputs[0])
            patch=node('Math',-390,-645)
            patch.operation='MULTIPLY'
            patch.use_clamp=True
            nt.links.new(mask.outputs[0],patch.inputs[0])
            nt.links.new(fine.outputs[0],patch.inputs[1])
            nt.links.new(patch.outputs[0],stain.inputs[0])
            dust={'Ink':(.103,.09,.085),'Smoke':(.239,.199,.133),'Socks':(.298,.245,.16),
                  'Leather':(.18,.111,.067),'Oxblood':(.217,.141,.089),
                  'Sole':(.136,.114,.083),'Burnt':(.172,.107,.061)}
            stain.inputs[2].default_value=(*dust[name],1.)
            mix.inputs[1].default_value=(*(.389*c),1.)
            mix.inputs[2].default_value=(*(1.474*c),1.)
        if name in ('Chalk','Celery','Rag'):
            # Mottled half-dry cotton. The darker areas in the pattern
            # absorb the raking light and lose some of their fuzzy nap.
            stain.inputs[2].default_value=(*(c*arr([.29,.311,.347])),1.)
            grain.inputs['Scale'].default_value=295
            bump.inputs['Strength'].default_value=.48
            bump.inputs['Distance'].default_value=.00046
            dry=node('MapRange',-621,-835)
            dry.inputs['To Min'].default_value=.23
            dry.inputs['To Max'].default_value=.056
            nt.links.new(mask.outputs[0],dry.inputs[0])
            nt.links.new(dry.outputs[0],b.inputs['Sheen Weight'])
            freckles=node('MapRange',-828,-841)
            freckles.inputs['From Min'].default_value=.29
            freckles.inputs['From Max'].default_value=.707
            freckles.inputs['To Min'].default_value=.68
            freckles.inputs['To Max'].default_value=1.29
            nt.links.new(grain.outputs[0],freckles.inputs[0])
            bleed=node('Math',-362,-882)
            bleed.operation='MULTIPLY'
            bleed.use_clamp=True
            nt.links.new(mask.outputs[0],bleed.inputs[0])
            nt.links.new(freckles.outputs[0],bleed.inputs[1])
            nt.links.new(bleed.outputs[0],stain.inputs[0])
        if name in WEAVE:
            textile(nt,stain.outputs[0],bump.outputs[0],b)
    return m


def costumes():
    materials.clear()
    for name,c in [('Chalk','DBCFB9'),('Celery','98AC89'),('Rag','DFD6C1'),
                   ('Repair','F0EBD7'),('Rolled','D2C6AE'),('Selvedge','B5A992')]:
        material(name,c,.74,.24,surface='cotton')
    for name,c in [('Ink','333440'),('Smoke','79705B'),('Socks','71624C')]:
        material(name,c,.74,.17,surface='twill')
    material('Burnish','AE806B',.581,surface='skin')
    material('Sun','AF836B',.582,surface='skin')
    material('Pearl','C49682',.48)
    material('Oxide','817261',.42,metal=.61)
    material('Wrist','342722',.53,surface='twill')
    material('Dial','282729',.32,metal=.17)
    material('Hair','31221C',.614,.147,surface='hair')
    material('Ash','58473E',.63,.16,surface='hair')
    material('Silver','74563E',.61,.14)
    material('Grey','9D9385',.63,.16)
    material('Flax','8D806E',.47,.12)
    material('Horn','3B322C',.32)
    material('Leather','352923',.54,surface='twill')
    material('Oxblood','604435',.58,surface='twill')
    material('Burnt','594032',.56,surface='twill')
    material('Sole','282323',.71,surface='twill')
    material('HeelPlug','826C4D',.57,metal=.28)
    material('Cut','211C1B',.82)
    material('Rib','554E43',.72,.19,surface='twill')
    material('Check','A9A291',.77,.21,surface='cotton')
    material('Braid','6A5050',.76,.18,surface='cotton')
    material('Shadow','4B3A34',.81)
    material('Nickel','AD9F8E',.35,metal=.77)


def link(label,data,parent):
    ob=bpy.data.objects.new(P+label,data)
    coll.objects.link(ob)
    ob.parent=parent if parent else root
    return ob


def linear(owner):
    ac=owner.animation_data.action
    if not ac.name.startswith(P):
        ac.name=P+ac.name
    for fc in ac.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'


def rig(label,fn,step=2,parent=None):
    """Keyframed orthonormal frames. Quaternion hemisphere kept continuous."""
    ob=link(label,None,parent)
    ob.empty_display_size=.04
    ob.rotation_mode='QUATERNION'
    last=None
    for f in range(FIRST_FRAME,LAST_FRAME+1,step):
        pos,matrix,*scale=fn(f)
        q=Matrix(matrix.tolist()).to_quaternion()
        if last and last.dot(q)<0:
            q.negate()
        last=q
        ob.location=pos
        ob.rotation_quaternion=q
        ob.keyframe_insert(data_path='rotation_quaternion',frame=f)
        ob.keyframe_insert(data_path='location',frame=f)
        if scale:
            ob.scale=scale[0]
            ob.keyframe_insert(data_path='scale',frame=f)
    linear(ob)
    return ob


def quads(n,m,loop=True,caps=False,flip=False):
    j=np.arange(m if loop else m-1)
    i=m*np.arange(n-1)[:,None]
    q=np.stack([i+j,i+(j+1)%m,i+(j+1)%m+m,i+j+m],axis=-1).reshape(-1,4)
    faces=q.tolist()
    if caps:
        faces.extend([list(range(m-1,-1,-1)),list(range((n-1)*m,n*m))])
    if flip:
        faces=[q[::-1] for q in faces]
    return faces


def mesh(label,mat,vs,faces,parent=None,wear=0):
    name=P+label
    me=bpy.data.meshes.new(name)
    co=vs.reshape(-1,3).astype(np.float32)
    me.from_pydata(co.tolist(),[],faces)
    me.update()
    me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    me.materials.append(materials[mat])
    attr=me.attributes.new(P+'Rest','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',co.ravel())
    if not np.isscalar(wear) or wear:
        attr=me.attributes.new(P+'Wear','FLOAT','POINT')
        attr.data.foreach_set('value',np.clip(np.broadcast_to(wear,vs.shape[:-1]),0,1).astype('f').ravel())
    return link(label,me,parent)


def keys(ob,fn,step):
    """Absolute key blocks are spaced by ten time units in Blender 4.5."""
    b=ob.shape_key_add(name='Rest',from_mix=False)
    sk=ob.data.shape_keys
    sk.name=ob.name+'_Motion'
    sk.use_relative=False
    b.interpolation='KEY_CATMULL_ROM'
    for f in range(FIRST_FRAME+step,LAST_FRAME+step,step):
        k=ob.shape_key_add(name='f%03d'%f,from_mix=False)
        k.interpolation='KEY_CATMULL_ROM'
        k.data.foreach_set('co',np.asarray(fn(f),dtype='f').ravel())
    for t,u in [(FIRST_FRAME,0),(f,k.frame)]:
        sk.eval_time=u
        sk.keyframe_insert(data_path='eval_time',frame=t)
    linear(sk)


def surface(label,mat,fn,parent=None,step=4,loop=True,caps=False,flip=False,wear=0,thick=0):
    v=fn(FIRST_FRAME) if callable(fn) else fn
    ob=mesh(label,mat,v,quads(*v.shape[:2],loop,caps,flip),parent,wear)
    if mat in WEAVE:
        pattern(ob.data,v,loop)
    if callable(fn):
        keys(ob,fn,step)
    if thick:
        m=ob.modifiers.new('Turned edge','SOLIDIFY')
        m.thickness=thick
        m.offset=0
    return ob


def tube(path,r,n=8,guide=None):
    d=unit(np.gradient(path,axis=0))
    if guide is None:
        guide=np.eye(3)[np.argmin(np.abs(d).max(axis=0))]
    b=axial(d,guide)
    _,a=grid(len(path),n)
    return path[:,None,:]+np.asarray(r).reshape(-1,1,1)*(val(C(a))*b[:,None,:,0]+val(S(a))*b[:,None,:,1])


def ellipsoid(label,mat,c,r,parent=None,M=None,n=24,m=16):
    u,a=grid(m,n)
    q=(u-.5)*(pi-.002)
    v=xyz(C(q)*C(a),C(q)*S(a),S(q))*arr(r)
    return surface(label,mat,arr(c)+(v if M is None else v@M.T),parent,caps=True)


def two_link(a,b,pole,l=.318,r=.27):
    diff=b-a
    length=np.linalg.norm(diff)
    d=diff/length
    e=unit(pole-np.dot(pole,d)*d)
    along=.5*(length+(l*l-r*r)/length)
    return a+along*d+sqrt(max(0.,l*l-along*along))*e


NOD = ((-13,.052),(1,.037),(17,.002),(30,-.009),(43,.009),(58,.026),(71,.053),
       (84,.038),(101,-.007),(112,.014),(126,.031),(149,.04),(179,.044),(203,.026),(222,.012))


def rise(f):
    """Knee takes load ahead of the head, coming to rest just after bar 4."""
    return base._spline(((-12,.09),(5,.17),(17,.11),(39,.015),(46,-.025),(52,.071),
                         (60,.58),(68,.961),(72,1.),(81,.865),(96,.69),(114,.61),
                         (139,.28),(165,.12),(189,.29),(228,.11)),f)[0]


def palm(j):
    s,t=PEOPLE[j]
    x,y=(s+.367,t-.394) if j else base.BRACE
    yaw=-.254 if not j else -.474
    return arr((x,y,base.roof(y)+.018)),np.array([[cos(yaw),-sin(yaw),0],[sin(yaw),cos(yaw),0],[0,0,1]])


@lru_cache(maxsize=None)
def pose(j,f):
    s,t=PEOPLE[j]
    q=base.polish(f)
    hand,hr=palm(j)
    wrist=hand+hr@arr((-.058,0,.023))
    if j:
        a=rise(f)
        load=rise(f+4)
        hip=arr((s-.211-.031*load,t-.059*load+.009*cos(.142*f),H+.307+.004*load))
        right=arr((s+.208-.059*a,t-.188-.049*a,H+.393+.160*a))
        left=arr((s+.32-.193*a,t+.192-.053*a,H+.388+.304*a))
        # He lifts the fold out to port of the access plate, takes his
        # weight on the right knee and pulls the loose end off the lid.
        sweep=base._spline(((-10,.02),(3,.004),(20,-.048),(39,-.015),
                            (47,-.06),(56,-.012),(69,.019),(77,-.004),
                            (97,.006),(129,-.017),(222,.026)),f)[0]
        wl=arr((s+.641-.211*a+.017*cos(.161*f),t-.067-.04*a+sweep,
                H+.123+.261*rise(f-1)+.013*sin(.185*f)))
        el=two_link(left,wl,arr((-.5,1,-.8)))
        cl=el+.33*(wl-el)
        action=a
    else:
        u=base.polish(f-3)['pressure']
        left,el,wl,cl=(arr(q[k]) for k in ('shoulder','elbow','wrist','cuff'))
        hip=arr((s-.205+.017*(u-.4),t-.012*sin(.084*f),H+.299+.011*u))
        right=arr((s+.152+.035*u+.009*sin(.111*f),left[1]-.376,H+.474-.06*u+.18*q['lift']))
        action=u
    # Keep the ulnae off the knees. The bracing elbow tucks closer as
    # the near hand takes pressure, while the other one gradually locks.
    pole=(-1.,-.872+.086*action,-.115) if not j else (-1.,-.791-.061*a,-.133)
    er=two_link(right,wrist,arr(pole))
    center=.5*(left+right)
    x=unit(center-hip)
    z=unit(np.cross(x,left-right))
    y=np.cross(z,x)
    frame=np.stack([x,y,z],axis=1)
    # Head inclined into the job. Never let either gaze reach the horizon.
    if j:
        glance=base._spline(((-12,-.04),(3,.092),(18,.119),(36,-.043),
                             (53,-.078),(64,.091),(73,.178),(87,.107),
                             (100,-.015),(128,.119),(169,.04),(222,.05)),f)[0]
        pitch=.08+.119*rise(f-3)+.051*sin(.173*f)
        yaw=.042+.077*a+glance
        head=center+arr((.174-.043*a,.013+.027*a+.114*glance,
                         .054+.057*a-.014*cos(.145*f)))
    else:
        nod=base._spline(NOD,f)[0]
        pitch=.06-.126*action+.027*sin(.1*f)+nod*3.17
        yaw=.051-.143*action+.175*sin(.079*f)
        head=center+arr((.181-.305*nod,.013+.032*sin(.104*f),.079-.03*action+.007*sin(.082*f)+1.11*nod))
    hframe=basis((cos(yaw)*cos(pitch),sin(yaw)*cos(pitch),sin(pitch)))
    return dict(hip=hip,center=center,torso=frame,head=head,hframe=hframe,
                right=(right,er,wrist),left=(left,el,wl),cuff=cl,action=action)


def arm(j,side,f):
    return pose(j,f)['right' if side<0 else 'left']


def wardrobe(j):
    return ('Celery','Smoke','Sun','Ash') if j else ('Chalk','Ink','Burnish','Hair')


def gust(f,j=1):
    """Front travels aft. A momentary lull, then a hard tug at bar 6."""
    t=f+10*(1-j)
    return (.57+.13*sin(.146*t+2.1)+.087*sin(.356*t)
            +.14*math.exp(-((t-19)/5.2)**2)-.25*math.exp(-((t-50)/6.2)**2)
            +.39*math.exp(-((t-69)/6.3)**2)+.14*math.exp(-((t-94)/4.2)**2))


def dress_shirt(j,body):
    """Waist, ribs and joined shoulder yoke in spine space.
    Around a section, cos(a) is anatomical left, sin(a) the back.
    Darts pull from the shoulder seams. Loose cloth lives near the belt.
    """
    shirt=wardrobe(j)[0]
    u,a=grid(111,112)
    y,z=C(a),S(a)
    back=smooth((z+.1)*2)
    free=j*gauss(a-1.942,.785)**.58
    # The shirt tapers round an arched spine. Extra ease in the green one.
    ry,rz,h=interp(u,[(0,.156,.11,.017),(.049,.169,.129,.016),(.118,.173,.135,.019),
        (.195,.163,.126,.025),(.347,.17,.127,.031),(.501,.183,.136,.036),
        (.658,.198,.137,.035),(.764,.210,.129,.029),(.855,.211,.112,.023),
        (.917,.193,.096,.019),(.963,.146,.084,.017),(1,.071,.068,.015)])
    ease=smooth((.94-u)*2)*smooth(u*8)
    ry=ry+(.010*j)*ease
    rz=rz+(.009*j)*ease
    # Scapular surfaces, line of the spine, and a shallow shoulder seam
    d=-.012*gauss(y,.194)*gauss(u-.655,.29)*back
    d+=.0092*gauss(abs(y)-.509,.24)*gauss(u-.70,.169)*back
    d+=.007*gauss(y-.33,.17)*gauss(u-.812,.09)*back
    # Two long competing biases over the shoulder blades
    wing=u-.415-.348*y-.08*(1.-z)+.018*j
    diag=u-.478+.292*y-.19*(1.-z)+.047*j
    d+=.0117*wrinkle(wing,.038)*gauss(y-.63,.60)*back
    d+=.0085*wrinkle(wing+.115+.105*y,.032)*gauss(y-.379,.55)*back
    d+=.0145*wrinkle(diag,.051)*gauss(y+.579,.47)*back
    d+=.0068*wrinkle(diag+.132-.061*y-.027*j,.027)*gauss(y+.66,.49)*back
    d-=.005*wrinkle(diag-.11,.031)*gauss(y+.86,.32)*back
    # Ease from a pair of tucks below the yoke
    for k in SIDES:
        t=gauss(u-.541,.242)*smooth((.737-u)*18)*back
        b=y-k*(.491-.44*(u-.57)+.071*j)
        d+=t*.009*wrinkle(k*b,.079)
        d-=t*.005*gauss(k*b+.08,.036)
    d+=.0047*wrinkle(u-.595+.16*z,.022)*gauss(z,.40)
    d+=.0050*wrinkle(u-.731-.11*z,.047)*gauss(z,.32)
    # Compression at the belt, with two irregular sweeps from the side
    fold=u-.131-.038*C(2*a-.6*j)-.011*S(6*a+.8)
    d+=.0081*wrinkle(fold,.041)+.0057*wrinkle(fold+.052,.023)
    d+=.0092*wrinkle(u-.27+.128*(1+z)*y-.015*j,.039)*gauss(y+.29,.51)*back
    d+=.0062*wrinkle(u-.273+.13*y-.041*j,.029)*gauss(y-.38,.45)*back
    d+=.0069*wrinkle(u-.351+.081*S(a*2.6+.72),.055)*gauss(z,.45)
    d+=gauss(u-.19,.212)*(.0052*C(9*a+4*u+1.12*j)+.0033*S(16*a-11*u+.7*C(a*7)))
    d+=.0033*gauss(u-.067,.14)*C(24*a+8*u+S(a*2+1.25*j))
    # Flatter stitched yoke, parallel to the sloping shoulders
    line=u-.738+.041*(1-z)
    d-=.0036*gauss(line,.009)*back
    d+=.0019*gauss(line-.014,.009)*back
    d+=.0036*gauss(y+.19,.06)*gauss(u-.78,.101)*back
    d+=.0047*wrinkle(u-.671+.189*y-.064*j,.025)*gauss(y+.39,.23)*back
    d+=.0057*wrinkle(u-.491+.378*y-.01*j,.024)*gauss(y-.403,.187)*back
    d+=.0037*wrinkle(u-.415+.339*y+.019*j,.022)*gauss(y+.09,.26)*back
    d+=.0034*wrinkle(u-.327-.214*y+.05*j,.021)*gauss(y+.36,.35)*back
    # Smaller draw lines next to the spread collar and both armholes
    d+=.0035*wrinkle(u-.85+.188*y,.023)*gauss(y-.63,.18)*back
    d+=.0036*wrinkle(u-.80-.238*y,.028)*gauss(y+.65,.16)*back
    d-=.0038*gauss(u-.87+.15*abs(y),.019)*gauss(abs(y)-.71,.11)*back
    d+=.0016*S(13*a+8*u+.63*C(3*a))*ease+.0012*C(8*a-15*u+1.13*S(17*u+2*a))
    d+=.00068*S(40*u+9*a+S(13*a-11*u))+.00073*C(16*a-3*S(6*u+4*a))
    # The nearer shirt is a finer pressed poplin. Let the small folds
    # die out in the stretched shoulder, keeping one long dry crease.
    if not j:
        flank=gauss(y+.619,.622)*back
        # A few long pleats under the right blade. Keep a stretch of
        # cloth quiet so tension at the armhole reads at a distance.
        zone=smooth((a-1.18)/.79)*smooth((3.69-a)/.79)*smooth((.726-u)/.28)
        d*=1.-.88*zone
        drawline=u-.342+.428*(y+.23)+.014*C(6*a)
        d+=.0114*wrinkle(drawline,.043)*flank
        d+=.0065*wrinkle(drawline+.118-.061*y,.026)*flank*gauss(u-.289,.221)
        d+=.0054*wrinkle(drawline+.215-.091*y,.034)*flank*gauss(u-.28,.24)
        d+=.0039*wrinkle(u-.492-.087*(a-2.4),.026)*gauss(y+.892,.183)*back
        # Folds springing free of the waistband. A pinch at either
        # side of the belt loop dies away a hand's breadth up the back.
        pleat=gauss(u-.132,.161)*zone
        fold0=a-2.394+.68*u+.067*C(11*u)
        d+=pleat*(.0121*wrinkle(fold0,.149)+.007*wrinkle(fold0+.31,.112))
        d+=.0113*wrinkle(a-2.856+.98*u,.144)*gauss(u-.12,.169)
        d+=.0033*wrinkle(a-3.14+1.14*u,.082)*gauss(u-.157,.139)
        d-=.0056*wrinkle(u-.063+.027*S(3*a),.031)*zone
        d+=.0041*wrinkle(u-.149+.31*(a-2.37),.041)*zone*gauss(u-.141,.111)
        d+=.0013*gauss(u-.091,.281)*zone*S(14*a+3*u+1.28*C(a*6-11*u))
        # Long bias between the planted arm and the opposite keeper.
        # A couple of sharp return folds die in the shadow of the yoke.
        d*=1.-.59*gauss(a-2.59,.69)*gauss(u-.21,.19)
        tuck=u-.529+.318*y+.023*S(4*a-.51)
        d+=.0083*wrinkle(tuck,.026)*gauss(a-1.93,.61)*back
        d+=.0041*wrinkle(tuck+.063-.081*y,.017)*gauss(a-1.82,.58)
        d+=.0071*wrinkle(u-.397-.346*y-.046*S(4*a),.031)*gauss(a-1.334,.564)
        d+=.0036*wrinkle(u-.269-.39*y-.021*S(7*a),.021)*gauss(a-1.19,.39)
        d-=.0054*gauss(a-1.543-.039*C(13*u),.104)*gauss(u-.604,.18)
        d+=.0027*wrinkle(a-1.721-.36*(u-.33),.089)*gauss(u-.457,.204)
        d+=.0046*wrinkle(u-.16+.13*C(2*a-.71),.022)*gauss(a-2.17,.812)
        d+=.0035*wrinkle(a-2.792+.713*u,.076)*gauss(u-.264,.181)
        d+=.0069*wrinkle(a-2.953-.571*u,.109)*gauss(u-.245,.176)
        # Keep a flat face on each pleat where the waistband holds it.
        d-=.0027*gauss(a-2.281+.713*u,.069)*gauss(u-.238,.182)
        d+=.0046*wrinkle(u-.335-.11*z,.022)*gauss(a-2.817,.38)
    else:
        # The aft shirt is a loose, heavier cut. The wind raises two
        # long troughs in the panel that has worked free of the belt.
        apron=smooth((.77-u)/.36)*back
        d*=1.-.668*apron
        d+=.00977*wrinkle(a-2.392+.53*u+.081*C(7*u),.167)*apron
        d+=.00662*wrinkle(a-2.751+.58*u+.055*S(12*u),.136)*apron
        d+=.0089*wrinkle(a-1.677-.81*u-.054*S(9*u),.162)*apron
        d+=.0054*wrinkle(a-1.461-.641*u,.138)*apron
        d+=.0051*wrinkle(u-.288+.341*(y+.197),.038)*gauss(y+.484,.481)*back
        d+=.0052*wrinkle(u-.467+.281*y+.057*C(4*a),.025)*gauss(a-1.694,.721)
        d+=.0046*wrinkle(u-.664-.241*y-.023*S(4*a),.022)*gauss(a-1.828,.66)
        d+=.0058*wrinkle(a-2.807+.343*u+.24*C(6*u-.3),.122)*gauss(u-.409,.28)
        d-=.0036*gauss(a-2.437+.496*u,.098)*gauss(u-.521,.199)
        d+=.0057*wrinkle(u-.193+.04*C(5*a),.021)*gauss(a-2.43,.564)
        d+=.0037*wrinkle(u-.197-.31*y,.022)*gauss(a-1.063,.481)
    if not j:
        # The lamp is close to tangent. Keep these pressed rolls broad
        # between the arm and the waist for a single uninterrupted catch.
        ctrl=gauss(a-2.519,.706)*gauss(u-.261,.205)
        d*=1.-.68*ctrl
        d+=.0039*wrinkle(a-2.728+.61*u+.031*C(15*u),.137)*gauss(u-.259,.239)
        d+=.0042*wrinkle(a-2.934+.556*u,.127)*gauss(u-.211,.149)
        d+=.0023*wrinkle(a-2.223+.93*u-.027*C(6*u),.103)*gauss(u-.21,.164)
        # A long plane of cotton catches the light beyond the keeper.
        trace=a-2.693+1.091*u-.22*u*u
        d=d*(1.-.79*ctrl)+.00641*wrinkle(trace,.163)*gauss(u-.242,.218)
        d+=.0052*wrinkle(trace-.287+.14*u,.139)*gauss(u-.201,.154)
        d-=.0035*gauss(trace+.179,.098)*gauss(u-.313,.203)
        d+=.0041*wrinkle(u-.182+.248*(a-2.766),.032)*gauss(a-2.84,.18)
    d*=smooth((1.05-u)*9)*smooth((u+.035)*16)
    # One damp panel. Cool edge mostly held in shade.
    dark=.18*gauss(line,.007)*back+.072*gauss(fold-.046,.019)
    edge=.049*S(11*a+7*u)+.047*C(26*u+3*a)+.037*S(15*a-16*u)
    if not j:
        # A wet spine from a long wait in the heat. It wicks outward
        # along the seam of the yoke and runs down one valley of the cloth.
        radius=.136+.21*gauss(u-.719,.119)+.106*gauss(u-.602,.205)
        shore=(y-.03+edge+.022*S(19*a+32*u))/radius
        pool=shore**2+((u-.592-.022*C(13*a))/.337)**2
        dark+=back*(.522*smooth((1.46-pool)*1.324)+.205*np.exp(-pool))
        dark+=.21*gauss(y+.07+edge,.104)*gauss(u-.302,.202)*back
        dark+=.14*gauss(diag-.048,.021)*gauss(y+.47,.49)*back
        dark+=.126*gauss(a-2.496,.26)*gauss(u-.143+.029*S(4*a),.102)
    else:
        dark+=.286*gauss(a-1.61+edge,.387)*gauss(u-.745,.246)
        dark+=.159*gauss(a-2.93+.08*C(10*u),.32)*gauss(u-.75,.138)
        dark+=.195*gauss(a-2.72,.362)*gauss(u-.09+.031*C(5*a),.134)
    dark+=.098*gauss(u-.924+.15*abs(y),.019)*back
    dark+=.156*gauss(u-.031-.011*C(4*a),.044)*back
    dark+=.113*gauss(a-2.62,.42)*gauss(u-.273,.19)
    # Small gathers roll sideways under load, ripples travel to the neck.
    @lru_cache(maxsize=224)
    def shirt_mesh(f):
        p=pose(j,f)
        force=gust(f,j)
        flap=.0031*S(20*u+6*a-.414*f+j)+.0021*C(25*u-6*a-.77*f)
        flap+=.0043*S(14*u-.314*f+2*a)
        draw=gauss(u-.261,.207)*back*(.19+.94*j)
        pull=force*draw
        rad=d+pull*(flap*(1.62-.77*j)+.024+.009*C(7*a-u*4))
        # Lift an untucked stretch of the rear shirt hem clear of
        # the belt under the gust, then re-seat it in two long folds.
        loose=free*(1-smooth(u*3.62))
        wave=.011*C(9*a-9*u+1.42*sin(.354*f))+.007*S(8*a+4*u-.47*f)
        rad+=loose*(.039+.052*force+1.23*wave)
        rad+=free*.0081*gauss(u-.142,.183)*S(18*u+3*a-.53*f)*force
        rad+=.0014*ease*S(22*u+3*a-.331*f+j)*gauss(a-2.1,.61)*force
        tension=p['action']
        rad+=.0057*(1-tension)*back*gauss(wing,.053)
        if not j:
            rad+=.0032*gauss(y+.544,.36)*back*wrinkle(drawline-.098*tension,.033)
        length=np.linalg.norm(p['center']-p['hip'])
        slip=(p['left'][0]-p['center'])@p['torso'][:,0]
        x=.102+u*(length-.024)+slip*y*smooth((u-.334)*1.595)
        x+=.012*(.6*C(5*a)+.24*S(3*a+3*j))*gauss(u-.07,.18)
        x-=loose*(.122+.018*C(3*a+8*u)+.006*S(9*a)-.079*force)
        x+=.006*free*S(5*a+.37*f)*gauss(u,.25)
        x+=draw*force*.014
        return xyz(x,(ry+rad)*y,h+(rz+rad)*z)
    surface('Shirt',shirt,shirt_mesh,body,step=3,wear=dark)
    shirt_seams(j,body,shirt_mesh,dark)
    shirt_mesh.cache_clear()
    collar(j)


def shirt_seams(j,body,pattern_fn,dark):
    shirt=wardrobe(j)[0]
    # Cut the pocket and yoke from the same moving pattern as the back.
    def pocket(f):
        v=pattern_fn(f)[40:69,88:101].copy()
        v[...,1]+=.0019
        v[...,2]-=.0025
        v[-3:,:,2]-=.002
        v[:3,:2,0]+=.01
        v[:3,-2:,0]+=.01
        return v
    surface('BreastPocket',shirt,pocket,body,step=5,loop=False,thick=.0011)
    def piping(f):
        v=pattern_fn(f)
        ids=np.arange(5,52)
        n,m=v.shape[:2]
        a=ids*tau/m
        u=(.74-.041*(1-S(a)))*(n-1)
        step=np.floor(u).astype(int)
        d=u-step
        yoke=val(1-d)*v[step,ids]+val(d)*v[step+1,ids]
        return tube(yoke+.00047*xyz(0,C(a),S(a)),.00129,6,guide=X)
    surface('YokeSeam',shirt,piping,body,step=3,wear=dark[81,5:52,None]*.88+.054)
    # Small centre-back box pleat under the stitched yoke, flattening
    # out toward the small of the back. Hold its top to the shirt.
    def pleat(f):
        v=pattern_fn(f)
        subset=v[48:82,26:31]
        alpha=L(0,1,len(subset))[:,None]
        height=.0032*arr([-.22,1.3,.62,1.08,-.24])[None,:]*S(alpha*1.77)**1.7
        return subset+val(height-.00068)*Z
    surface('BoxPleat',shirt,pleat,body,loop=False,step=3,wear=dark[48:82,26:31])
    # Turn the lower edge back into the shirt. Most of this is tucked.
    def tail(f):
        v=pattern_fn(f)[:5]
        l=v[::-1].copy()
        l[...,1:]*=.982
        edge=v[0:1].copy()
        edge[...,1:]*=.994
        edge[...,0]-=.00084
        return np.concatenate([l,edge,v[:1]],axis=0)
    surface('Shirttail',shirt,tail,body,step=3)
    if j:
        def tailhem(f):
            p=pattern_fn(f)[1,10:61]
            return tube(p,.0022,6,guide=X)
        surface('ShirttailHem',shirt,tailhem,body,step=3)


def collar(j):
    shirt=wardrobe(j)[0]
    def place(f):
        p=pose(j,f)
        return p['center']+.027*p['torso'][:,2],p['torso']
    pin=rig('Collar_base',place)
    # Collar stand and return as a continuous roll round the neck.
    u,a=np.meshgrid(L(0,1,20),L(-.95,pi+1.02,62),indexing='ij')
    rx,ry,h=interp(u,[(0,-.003,.09,.077),(.20,.058,.081,.081),
                       (.37,.085,.087,.082),(.44,.088,.090,.086),(.52,.084,.099,.090),
                       (.68,.057,.114,.099),(.92,.018,.131,.11),(1,.009,.132,.112)])
    end=smooth((-S(a)+.135)*1.34)
    tip=smooth((u-.47)*2.)
    def edge(f):
        turn=(1 if j else .54)*smooth((-C(a)+.37)*1.4)*end*tip
        move=.0042*S(a*4+u*.9-.46*f)+.0034*C(1.1*a-.23*f)
        x=rx+.017*C(a)-.093*tip*end+.019*turn+move*tip
        y=(ry+.002*S(6*a)-.024*turn)*C(a)
        z=(h+.005*tip*S(5*a+.39*j))*S(a)-.022*tip*end+.009*S(turn*4.93)
        return xyz(x,y,z)
    wear=.28*gauss(u-.54,.21)*gauss(a-1.72,.761)+.153*gauss(a-2.63,.31)*gauss(u-.63,.41)
    wear+=.17*gauss(u-.919,.037)+.148*gauss(u-.212,.131)
    surface('OpenCollar',shirt,edge,pin,step=4,loop=False,thick=.0019,wear=wear)
    surface('CollarPiping',shirt,lambda f:tube(edge(f)[-1],.00148,6,guide=X),pin,step=4)
    def collar_seam(f):
        path=edge(f)[-3]
        return tube(path+.00029*xyz(0,C(a[0]),S(a[0])),.00083,5,guide=X)
    surface('CollarSeam',shirt,collar_seam,pin,step=4,wear=.14)


def head(j):
    _,_,skin,hair=wardrobe(j)
    def neckpose(f):
        p=pose(j,f)
        a=p['center']+.024*p['torso'][:,2]
        end=p['head']-p['hframe'][:,0]*.022
        d=end-a
        return a,basis(d),(np.linalg.norm(d)/.16,1,1)
    pin=rig('Nape',neckpose)
    u,a=grid(20,36)
    r=.063+.019*S(pi*(u-.56))**2-.003*C(3*a+2*u)
    r+=.0023*gauss(u-.53,.04)*S(a)**4+.002*gauss(u-.47,.025)*S(a)**4
    surface('Neck',skin,xyz(.009+u*.165,r*C(a),.006+r*.94*S(a)),pin,caps=True,wear=.31*gauss(u-.63,.14))
    p=rig('Crown',lambda f:(pose(j,f)['head'],pose(j,f)['hframe']))
    # Only a temple, hairline and ear show past the collar. Keep the
    # underside in deep shade and hide its specular return in the glass.
    u,a=grid(20,32)
    rx,ry,x=interp(u,[(0,.041,.037,-.044),(.14,.081,.056,-.023),(.42,.102,.079,-.005),
                       (.68,.104,.081,.001),(.87,.085,.073,.007),(1,.05,.04,.001)])
    skull=surface('Temples',skin,xyz(x+rx*C(a),ry*S(a),u*.188-.118),p,caps=True,
                  wear=.43*gauss(u-.24,.38))
    skull.visible_glossy=False
    for k in SIDES:
        # Helix and little lobe. No front facial features.
        u,a=grid(18,29)
        # Head down. +x goes toward the top of the pinna. The outside
        # return curls towards the ear canal and softens around the lobe.
        r,y=interp(u,[(0,.12,.069),(.28,.84,.083),(.47,1,.091),
                    (.59,.92,.095),(.8,.58,.094),(1,.025,.084)])
        r=r*(1.-.12*S(2*a)+.07*C(3*a+.73))
        x=-.014+.0303*r*C(a)
        y=y-.0036*r*S(a)+.00181*r*C(a)-.0016
        z=-.011+.0186*S(a)*r+.0043*C(a)*r
        pad=xyz(x,k*y,z)
        surface('Ear',skin,pad,p,flip=k==1,caps=True,wear=.69*gauss(u-.98,.183))
        a=L(-1.16,3.69,22)
        r=.89*(1.-.12*S(2*a)+.07*C(3*a+.73))
        rim=xyz(-.014+.0301*r*C(a),k*(.0943-.0036*r*S(a)+.00193*r*C(a)),
                -.011+.0183*S(a)*r+.0043*C(a)*r)
        surface('Helix',skin,tube(rim,.00389+.00046*C(a),7,guide=Y),p,caps=True)
        a=L(-.51,2.92,16)
        fold=xyz(-.012+.019*C(a),k*(.0934+.003*C(a)),.0098*S(a)+.003*C(a)-.012)
        surface('Antihelix',skin,tube(fold,.00265,6,guide=Y),p,caps=True,wear=.134)
    coiffure(j,p,hair)


def coiffure(j,p,hair):
    # Spiral section lines from a displaced crown. Temples cropped back,
    # longer disordered tips left over the ears, broken parting down one side.
    def cut(u,a):
        curl=.875 if not j else -.89
        theta=a+curl*((1-u)**2+.3*S(u*pi))+.069*S(3*a+4*u+j)+.039*C(7*a-5*u)
        theta+=.089*S(3*a-5*u+.82*j)*smooth(u*3.1)
        fall=1.94-.51*C(theta)+.1*S(3*theta+.12)
        fall+=.14*S(5*a-1.1)+.051*C(9*a+1.7)+.049*C(21*a)+.023*S(16*a+3)
        # The aft cleaner has shorter greying waves, a higher hairline
        # over the ears and a little silver in the temples.
        fall+=.23*gauss(C(theta)+.24,.28)-.082*j
        if j:
            fall-=.114*gauss(C(theta)+.18,.23)+.132*gauss(C(theta)-.66,.36)
        # Shorten the growth above each ear, retaining broken locks in
        # front of it. The older man has a shorter, unevenly greying cut.
        side=gauss(C(theta)+.18,.271)*gauss(abs(S(theta))-.96,.126)
        fall-=side*(.503 if not j else .567)
        # Cover the edge above the temple with a swept fringe. Leave
        # part of the helix under a shadow from the sideburn.
        fall+=.185*gauss(C(theta)-.497,.494)+.068*gauss(C(theta)+.569,.122)
        fall+=.025*C(17*a+1.58*j)
        q=fall*u
        normal=xyz(S(q)*C(theta),S(q)*S(theta),C(q))
        part=.5*np.arctan2(S(2*(a-.529+.724*j)),C(2*(a-.529+.724*j)))
        volume=gauss(part,.09)*.0062
        d=.00356*S(7*a+4*u+1.66*j)+.00233*S(13*a-6*u+.82*C(a*8))
        d+=.00124*C(23*a+9*u+.31*S(a*3))+.00104*S(35*a-5*u)
        d=(d-volume)*smooth(u*5.1)
        d+=.013*gauss(u-.63,.32)*smooth(.6+.69*C(theta))-.004*j
        d-=.0028*smooth((u-.93)*14)
        if j:
            d+=.0016*C(17*a+1.3*C(25*u+5*a))+ .00155*S(20*a+18*u)
            d-=.0031*gauss(u-.29,.22)
            d+=.00084*S(29*a+2.12*u+S(13*a-6*u))*smooth(9*u)
        else:
            d+=.00093*S(36*a+.87*S(4*a-18*u))*smooth(7*u)
            d+=.00071*C(29*a-3*u+.83*S(3*a+5*u))*smooth(7*u)
            d+=.00066*S(41*a+7*u+.91*C(4*a+9*u))*smooth(8*u)
            # Offset one side of the part from its other side, breaking
            # the radial pattern at the occipital whorl.
            d+=.00253*C(6*a+7*u)*gauss(u-.42,.219)
        d-=.002*side*smooth((u-.62)*2.9)
        d-=.0031*gauss(u-.79,.225)*gauss(C(theta)+.76,.37)
        if j:
            d+=.00222*S(9*a+19*u+.54*C(5*a-9*u))*smooth(u*6)
            d-=.0035*gauss(u-.232,.214)
        else:
            d+=.00142*C(11*a+8*u+1.73*S(2*a+6*u))*smooth(9*u)
        pos=normal*arr([.118-.006*j,.092-.003*j,.102-.009*j])+val(d)*normal
        pos+=xyz(-.021*(1-u)**2+.005*j,.018*(1-u)**2*(1-2*j),.011+.005*C(theta*2+1)*S(q))
        if not j:
            pos+=xyz(.005*gauss(u-.27,.218)*S(a),.003*gauss(u-.26,.24)*C(a),0)*val(smooth(7*u))
        return pos,normal,d
    u,a=grid(38,96)
    cap,vec,d=cut(u,a)
    cap[-1]*=.961
    wiggle=val(.0024*smooth(u*1.8-.77))
    def windblown(f):
        ripple=val(S(.44*f+5*u+4*a+j)+.36*C(7*a-.68*f))
        return cap+wiggle*((.55+gust(f,j))*X+ripple*vec)
    mask=(.21 if j else .39)-d*31
    ob=surface('Hair',hair,windblown,p,step=3,flip=True,caps=False,wear=mask)
    # Tangent-aligned fine streaks. Store the direction of growth at
    # the root of each lock using periodic coordinates, no pasted-on grain.
    rootfield=xyz(C(a),S(a),.053*u)
    ob.data.attributes[P+'Rest'].data.foreach_set('vector',rootfield.astype('f').ravel())
    rng=np.random.default_rng(SEED+82*j)
    # Build the silhouette from tapering groups. A few catch the work lamp.
    for group,count in enumerate(HAIR_GROUPS):
        paths=[]
        radii=[]
        for i in range(count):
            off=rng.uniform(0,tau)
            s=L(0,1,12)
            u=rng.uniform(.09,.443)+s*rng.uniform(.52,.83)
            if j:
                u=.164+.76*u
            a=off+rng.uniform(-.26,.26)*s+.029*S(7*s+off)+.043*j*S(13*s+off*4)
            v,n,d=cut(u,a)
            fly=group==2
            kick=.0038+rng.uniform(0,.004)
            lift=kick*S(s*pi)**.62-.002+(s**2)*(.014 if fly else .0025)
            path=v+val(lift)*n+val(s**4)*X*(.026 if fly else .004)
            paths.append(path)
            radii.append((.00052 if group else .00119)*rng.uniform(.72,1.21)*(.075+S(s*pi)**.64))
        pigment=(('Ash','Silver','Hair'),('Hair','Grey','Flax'))[j][group]
        sweep=bundle('Sweep',pigment,paths,radii,p,n=4)
        # Individual locks lift free at different times. Keep the roots
        # attached and let velocity increase only near each taper.
        pathset=arr(paths)
        tip=L(0,1,pathset.shape[1])[None,:]**2.39
        phase=rng.uniform(0,tau,(len(paths),1))
        gain=rng.uniform(.5,1.,phase.shape)
        normal=unit(pathset-arr((0,0,.01)))
        taper=val(tip*gain)
        extent=(.004,.006,.017)[group]
        rest=np.asarray([v.co[:] for v in sweep.data.vertices]).reshape(len(paths),-1,4,3)
        def blow(f):
            wave=.71*S(phase+.411*f-2*tip)+.29*C(1.311*phase-.69*f+tip)
            g=gust(f,j)
            drift=extent*taper*(val(wave)*normal+(.86*g-.29)*X+val(.413*C(.369*f+phase))*Y)
            return rest+drift[:,:,None,:]
        keys(sweep,blow,3)
    if j:
        # Short silver eddies around the warm edge of the ear
        shoots,widths=[],[]
        for i in range(TEMPLE_TUFTS):
            s=L(0,1,8)
            a=rng.uniform(-2.63,-1.15)+rng.uniform(-.16,.16)*s
            v,n,d=cut(.489+.434*s,a)
            shoots.append(v+val(.0061*S(pi*s)+.0036*s)*n+val(.011*s)*X)
            widths.append(.00104*(1-.83*s))
        bundle('TemplesGrey','Grey',shoots,widths,p,n=4)
    else:
        # At the nape there is no clean cut. The lower layers die into
        # the hair mass and a few lighter ends blow just clear of the ear.
        for g,shader in enumerate(('Hair','Ash')):
            shoots,widths=[],[]
            for i in range(g,NAPE_STRANDS,2):
                s=L(0,1,10)
                a=rng.uniform(3.09,4.48)
                offset=rng.uniform(-.25,.18)
                slip=rng.uniform(-.032,.032)
                root=rng.uniform(.073,.46)
                v,n,d=cut(root+(rng.uniform(.642,1.021)-root)*s,a+s*offset+slip*S(8*s))
                lift=(.0026+.0037*rng.random())*S(s*pi)**.67-.0017+.0028*s
                drift=(.005+rng.random()*.016)*s**3
                shoots.append(v+val(lift)*n+val(drift)*X)
                widths.append(rng.uniform(.00058,.00103)*(.093+S(pi*s)**.83))
            bundle('NapeEnds',shader,shoots,widths,p,n=3)
        # Finer strands break the broad reflection above the right ear,
        # each lifted slightly differently along the comb direction.
        for g,shader in enumerate(('Hair','Ash')):
            paths,widths=[],[]
            for i in range(25 if not g else 12):
                s=L(0,1,11)
                a0=rng.uniform(4.163,5.46)
                slope=rng.uniform(-.36,.18)
                a=a0+s*slope+.047*S(7*s+2.3*a0)
                u0=rng.uniform(.181,.51)
                v,n,_=cut(u0+(rng.uniform(.85,1.03)-u0)*s,a)
                height=.0038*S(s*pi)**.62-.00059+.0037*s
                paths.append(v+val(height)*n+val(.011*s**3)*X)
                widths.append(rng.uniform(.00032,.00084)*(.121+S(s*pi)**.73))
            bundle('Fringe',shader,paths,widths,p,n=3)
        # Cross the part with short, slightly wayward strands. Control
        # the roots in head space so they stay attached through the nod.
        paths,widths=[],[]
        for i in range(PART_STRANDS):
            s=L(0,1,11)
            br=rng.uniform(-.19,.199)
            alpha=3.21+.44*C(2.51*s)+br
            v0,n0,_=cut(rng.uniform(.118,.237),2.08+br*2.3)
            u=.321*s
            v1,n1,_=cut(u,alpha+s*1.05)
            b=s**1.36
            v=(1-val(b))*v0+val(b)*v1
            crown=.013+.006*rng.random()
            v+=val(crown*S(pi*s)**.83)*Z-val(.009*S(pi*s))*Y
            paths.append(v+val(-.004+.008*s)*n1)
            widths.append(rng.uniform(.00053,.00143)*(.11+S(pi*s)**.59))
        bundle('Whorl','Hair',paths,widths,p,n=3)
    for i in range(FLYAWAYS):
        s=L(0,1,15)
        az=(-1.33,-2.29,.84,-.12)[i]+.171*j
        u=.427+.42*s
        path,n,d=cut(u,az-.31*s)
        def strands(f):
            g=gust(f-i,j)
            lift=.008*S(pi*s)+s**2*(.016+.008*sin(.56*f+i))-.004
            delta=val(s**2)*(X*(.036*g)+Y*.006*cos(.338*f+i))
            pts=path+val(lift)*n+delta
            return tube(pts,.0031*(1-s)**.8+.0002,6)
        surface('Cowlick',hair,strands,p,step=2)


def seat(j,body):
    """High back waistband tucked under the shirt, with narrow leather belt."""
    pants=wardrobe(j)[1]
    def band(a,x,d=0.):
        rise=.006*C(3*a+.43*j)+.002*S(5*a)
        return xyz(x+rise,(.165+d)*C(a),.017+(.129+d)*S(a))
    u,a=grid(8,78)
    surface('Waistband',pants,band(a,.059+.068*u,.0018*S(7*a+u)),body,caps=True)
    u,a=grid(11,80)
    # A turned edge catches one thin line of light
    layer,=interp(u,[(0,-.0006),(.09,.0035),(.25,.0044),(.8,.0042),(.93,.003),(1,.0006)])
    leather='Oxblood' if j else 'Leather'
    patina=.46*gauss(a-2.071,.346)*gauss(u-.31,.267)
    patina+=.22*(gauss(u-.13,.071)+gauss(u-.87,.061))*(.69+.31*S(6*a+.73*j))
    patina+=.14*gauss(u-.576+.028*C(5*a),.113)*gauss(a-2.642,.191)
    surface('Belt',leather,band(a,.073+.032*u,layer+.0014*S(6*a)),body,wear=patina)
    for xi in (.077,.101):
        angle=L(.947,3.37,53)
        v=band(angle,xi+.00044*C(19*angle+.61*j),.00437+.00136*S(6*angle))
        surface('BeltEdge','Burnt',tube(v,.00107,5,guide=X),body,wear=.21)
    # A compressed cross crease just by the keeper, showing biscuit
    # leather below the darkened surface through to one worn edge.
    a=L(0,1,12)
    crease=band(2.491+.042*a+.005*S(11*a),.082+.022*a,.0043+.0014*S(6*(2.491+.042*a)))
    surface('KeeperWear','Burnt',tube(crease,.00128,5,guide=X),body,wear=.332)
    # Seven loops, skewed and compressed independently
    u,v=np.meshgrid(L(0,1,12),L(-1,1,7),indexing='ij')
    for i,ang in enumerate(KEEPERS):
        a=ang+.052*v+.022*S(3*u+2.1*i)
        x=.055+.063*u
        d=-.003+.013*S(pi*u)**.61+.0009*S(6*v+u)
        vloop=band(a,x,d)
        surface('Loop',pants,vloop,body,loop=False,thick=.0015,wear=.214*gauss(u-.2,.14))
        if i in {2,3,4}:
            surface('BarTack',pants,tube(vloop[2],.0014,5,guide=X),body,wear=.46)
    a=L(0,tau,29)
    buckle=band(1.5*pi+.16*S(a)**5+.079*S(a),.09+.021*C(a),.011)
    surface('Buckle','Nickel',tube(buckle,.0036,8,guide=Z),body,caps=True)
    for i,a in enumerate((4.27,4.398,4.522,4.64)):
        loc=band(a,.09,.004)
        ellipsoid('Eyelet','Shadow',loc,(.0034,.0034,.0024),body,n=10,m=7)
        if i==1 and j==0:
            b=L(0,tau,15)
            path=band(a+.025*S(b),.09+.0038*C(b),.005)
            surface('MarkedEdge','Nickel',tube(path,.00082,5,guide=Z),body)


def leg(j,k):
    """A single pattern from the back belt, around the flexed knee and on
    to the cuff. Dorsal & ventral curves run along opposite grain lines.
    The split between legs is eased in at the fork. Lift from pose() affects
    the upper leg only, so neither shin can slide along the roof.
    """
    s,t=PEOPLE[j]
    pants=wardrobe(j)[1]
    x=s+(.09+.027*k if not j else .071-.036*k)
    y=t+k*(.218 if k<0 else .185)+j*(.033*k-.026)
    # Flexion of the port knee. Leave the shoe planted and make room
    # under the load-bearing elbow as the hips swing to that side.
    kx,ky=x,y
    if k<0:
        kx-=.044 if j else .009
        ky+=.025 if j else .008
    knee=arr((kx,ky,base.roof(ky)+.074))
    foot_t=y+(k*(.092 if k<0 else .039) if not j else .036+.063*k)
    foot_x=x-sqrt(.411**2-(y-foot_t)**2)
    ankle=arr((foot_x,foot_t,base.roof(foot_t)+.164))
    toe_yaw=({-1:.375,1:-.14} if not j else {-1:-.136,1:-.39})[k]
    footdir=arr([cos(toe_yaw),sin(toe_yaw),0])
    calf=ankle-knee
    shinline=unit(np.cross(Z,-calf))*k
    sock_length=.071+(.014 if k<0 else -.015)*(1-2*j)
    hem=ankle-sock_length*unit(calf)
    top=hem+.066*Z-.013*X
    bottom=hem-.066*Z+.013*X
    u,a=grid(140,60)
    ca,sa=C(a),S(a)
    # U: 0-.10 belt / .17 jet pocket / .34 seat / .56 thigh /
    # .65 knee / .8 shin / 1 hem
    breadth,=interp(u,[(0,.157),(.082,.163),(.169,.186),(.26,.192),(.31,.163),(.37,.134),
               (.43,.117),(.52,.102),(.576,.091),(.65,.087),(.7,.087),(.765,.082),
               (.82,.079),(.92,.071),(.98,.069),(1,.069)])
    # Two panels joined at the centre back. A depressed line sits
    # between the two, extending up into the central keeper.
    open_seam=smooth((u-.244)/.172)
    shape=(1-open_seam)*np.maximum(sa,0)+open_seam*sa
    # Heavy twill bridges the two sides over the seat. Only a pressed
    # line at centre back at first, dividing below the fold of the seat.
    dart=(.0038*gauss(u-.231,.137)+.0049*gauss(u-.327,.076))*gauss(sa,.174)*ca
    dart+=.0018*gauss(sa,.061)*gauss(u-.183,.135)*ca
    dart-=.0026*gauss(sa-.106,.05)*gauss(u-.221,.136)*ca
    # Worn diagonal seat creases and broad, relatively taut thighs
    seed=k*1.1+j*2.14
    ease=smooth((u-.082)*18)
    seat=.0022*S(8*a+9*u+seed)*gauss(u-.234,.174)
    seat+=.003*wrinkle(u-.168-.083*ca,.024)*gauss(a-.86,.66)
    seat-=.0027*gauss(sa-.414-.22*u,.018)*gauss(u-.139,.089)*(ca>0)
    seat+=.0065*wrinkle(u-.35+.037*sa+.048*ca+.025*k,.026)*gauss(a-1.33,.86)
    seat+=.005*wrinkle(u-.362-.061*sa-.058*ca,.019)*gauss(a-1.46,.57)
    seat+=.0038*S(13*u+5*a+seed)*gauss(u-.445,.115)
    # Bias at the folded knee, crushed ridges on the back of the shin
    crease=.0032*wrinkle(u-.493-.078*ca+.024*j,.025)
    crease-=.0042*gauss(u-.448-.029*ca,.013)*gauss(a-1.6,.73)
    crease+=.0055*wrinkle(u-.568+.043*ca-.016*sa,.019)*gauss(a-1.751,.88)
    crease+=.0092*wrinkle(u-.589+.086*ca+.009*k,.021)*gauss(a-1.659,.88)
    crease+=.0053*wrinkle(u-.685-.034*ca+.019*sa,.017)*gauss(a-1.5,.74)
    crease+=.006*wrinkle(u-.769+.023*ca+.013*sa,.019)*gauss(a-1,.91)
    crease+=.0048*wrinkle(u-.873+.031*C(a+seed),.026)
    crease+=.0056*wrinkle(u-.929+.018*ca-.029*sa,.022)
    crease+=.0045*wrinkle(u-.941-.023*C(2*a+seed),.014)
    crease+=(.0026*S(6*a+10*u+seed)+.0015*S(9*a-.62*C(29*u)+seed))*smooth((u-.31)*7)
    crease+=.0015*gauss(u-.975,.009)-.0013*gauss(u-.968,.007)
    # Short broken shadows from the pocket bag and the dart underneath.
    hipfold=u-.283-.041*C(2.3*a+seed)-.018*ca
    seat+=.0047*wrinkle(hipfold,.017)*gauss(a-.87,.472)
    seat+=.0034*wrinkle(u-.264-.091*ca+.021*j,.02)*gauss(a-.444,.385)
    seat+=.0034*wrinkle(u-.20+.038*sa-.009*k,.014)*gauss(a-1.08,.297)
    seat+=.0027*wrinkle(u-.236+.041*sa,.013)*gauss(a-1.03,.41)
    seat-=.0031*gauss(a-.61+.56*(u-.154),.057)*gauss(u-.12,.051)
    seat+=.0028*wrinkle(a-.867-.092*S(17*u)+.121*j,.098)*gauss(u-.133,.051)
    # At the outside of a bent leg, folds fan back from the knee.
    side_panel=gauss(a-1.38,1.21)
    tuck=u-.505+.057*ca-.013*S(4*a+.42+seed)-.018*j
    crease+=.0081*wrinkle(tuck,.017)*side_panel*gauss(a-1.9,1.1)
    crease+=.0054*wrinkle(tuck-.051+.03*ca,.011)*gauss(a-2.,.766)
    crease+=.0049*wrinkle(u-.531-.065*ca+.012*S(3*a+j),.013)*gauss(a-1.67,.816)
    crease+=.0046*wrinkle(u-.606+.05*ca+.017*sa,.012)*gauss(a-1.761,.641)
    crease+=.0057*wrinkle(u-.807-.047*ca+.026*sa,.015)*gauss(a-.949,.951)
    crease+=.0039*wrinkle(u-.867+.037*ca-.019*sa,.013)*gauss(a-1.512,.71)
    crease+=.0036*wrinkle(u-.948+.057*C(a+seed),.012)*gauss(a-1.619,.86)
    crease+=.0018*S(a*14+.58*S(3*a+24*u)+seed)*gauss(u-.78,.235)
    d=crease+seat*ease
    sideline=np.pi*.50+.085*C(8*u+seed)
    seam=gauss(a-sideline,.064)
    d-=.00225*seam*ease
    # Small soft breaks cross the thigh where one leg carries more load.
    d+=.0039*wrinkle(u-.412+.052*ca,.021)*gauss(a-1.435,.413)
    d+=.0046*wrinkle(u-.356+.048*sa-.043*ca-.011*j,.016)*gauss(a-.89,.54)
    d+=.0031*wrinkle(u-.387+.051*sa-.027*ca-.009*j,.013)*gauss(a-.69,.52)
    d+=.0029*wrinkle(u-.362-.11*ca+.013*S(3*a),.012)*gauss(a-1.36,.34)
    d+=.0048*wrinkle(u-.339+.014*C(4*a+seed),.016)*gauss(a-.21,.47)
    d+=.0061*wrinkle(u-.517+.088*sa+.061*ca,.016)*gauss(a-2.16,.44)
    d+=.0027*wrinkle(u-.469+.022*ca,.019)*gauss(a-1.676,.436)
    d+=.00115*S(11*a-9*u+.55*S(19*u))*gauss(u-.591,.223)
    d+=.0026*gauss(u-.089,.025)*S(16*a+7*u)
    # Contact dirt at one lower kneecap on each pair, catching along the fold.
    d=.71*d+.145*(np.roll(d,1,axis=0)+np.roll(d,-1,axis=0))
    d*=1.-.9*gauss(sa,.235)*gauss(u-.192,.216)
    # Compression on the outside panel of the thigh bends the side seam.
    d+=.00582*wrinkle(u-.409+.061*ca-.026*C(3*a+.7*j),.012)*gauss(a-1.834,.596)
    d-=.0044*gauss(u-.441+.061*ca,.016)*gauss(a-2.046,.527)
    d+=.0056*wrinkle(u-.516-.049*S(2*a+.44*j),.014)*gauss(a-2.513,.61)
    d+=.0047*wrinkle(u-.829+.038*S(4*a+seed),.012)*gauss(a-1.49,.612)
    d+=.0032*wrinkle(u-.222-.036*ca-.009*S(4*a),.012)*gauss(a-.917,.412)
    # A pocket bag caught under tension on one side of the seat.
    draw=u-.238-.085*(a-.521)+.017*S(2*a+seed)
    d+=.0046*wrinkle(draw,.016)*gauss(a-.61,.387)
    d+=.0035*wrinkle(draw+.041+.018*ca,.011)*gauss(a-.433,.237)
    d-=.0022*gauss(u-.248+.053*C(3*a),.0094)*gauss(a-.427,.433)
    d+=.0038*wrinkle(u-.341+.085*(a-.849),.012)*gauss(a-.68,.421)
    d+=.0037*wrinkle(u-.297+.054*ca,.012)*gauss(a-.97,.377)
    d+=.0056*wrinkle(u-.82+.069*C(a+.41),.015)*gauss(a-1.307,.919)
    d+=.0052*wrinkle(u-.852+.069*C(a+.871),.011)*gauss(a-1.216,.681)
    relief=np.clip(d*114.,0.,1.)*smooth((sa+.1)*2.4)
    # Dust picked up at the kneecap, lower seat and the turned hem.
    # Gaps leave the untouched material visible between the dusty ridges.
    patch=u-.687+.018*C(5*a+seed)+.011*C(11*a+28*u)
    mud=(.94 if k<0 else .24)*gauss(patch,.081)*gauss(a-1.88,1.159)
    mud+=.39*gauss(u-.731+.011*S(a*5),.024)*gauss(a-1.37,.63)
    mud+=.28*gauss(u-.92-.026*sa,.037)*gauss(a-.9,.46)
    mud+=.26*gauss(u-.316+.01*S(11*a+seed),.087)*gauss(a-.52,.76)
    mud+=.127*gauss(u-.222-.082*ca,.11)*gauss(a-.69,.691)
    mud+=.136*gauss(a-.223-.064*S(u*16),.058)*gauss(u-.3,.148)
    mud+=.271*gauss(u-.98,.012)*(.66+.33*C(a*7+seed))
    mud+=.176*gauss(a-.896,.55)*gauss(u-.276+.014*S(8*a),.077)*(.5+.5*S(34*a+179*u))
    mud+=.227*gauss(a-1.238,.332)*gauss(u-.293+.064*sa,.076)
    wear=mud+.116*seam*ease+.09*gauss(u-.957,.027)+.16*relief
    wear+=.197*gauss(u-.184-.009*sa,.012)*gauss(a-.647,.54)
    wear+=.078*gauss(u-.768,.077)*gauss(a-1.342,.751)
    wear+=.081*gauss(a-1.611,.061)*gauss(u-.383,.28)
    wear+=.292*gauss(draw,.0085)*gauss(a-.47,.262)
    wear+=.245*gauss(a-1.297+.1*C(21*u),.19)*gauss(u-.246,.057)
    wear+=.219*gauss(u-.808+.021*S(4*a)+.008*C(9*a),.019)*gauss(a-1.66,.474)
    @lru_cache(maxsize=224)
    def tailoring(f):
        p=pose(j,f)
        h=p['hip']
        T=p['torso']
        def pelvis(x,z):
            return h+T@arr((x,0,z))
        lumbar=k*T[:,1]
        thigh=unit(knee-h-.101*lumbar)
        outer=k*unit(np.cross(Z,knee-h-.101*lumbar))
        front=unit(np.cross(thigh,k*outer))
        # s and h for points measured from the compressed knee
        def legpoint(x,z):
            return knee+X*x+Z*z
        # Interpolate the rounded back of the pelvis in angle as well
        # as distance. The waist is with the torso at the top and the
        # weight-bearing thigh takes over below the pockets.
        axis=T[:,2]
        high=h+.162*unit(.633*axis-.465*X)
        low=h+.163*unit(.342*axis-.834*X)
        lines=[
            (0,pelvis(.12,.137),pelvis(.12,-.095),lumbar),
            (.08,pelvis(.066,.15),pelvis(.066,-.106),lumbar),
            (.166,pelvis(-.006,.164),pelvis(.049,-.096),lumbar),
            (.238,high,pelvis(.054,-.072),lumbar),
            (.28,low,h+.065*X-.047*Z,lumbar),
            (.329,h-.162*X+.002*Z,h+.077*X-.024*Z,lumbar),
            (.389,h-.124*X-.087*Z,h+.11*X+.008*Z,unit(.82*lumbar+.18*outer)),
            (.434,h-.055*X-.119*Z,h+.119*X+.020*Z,unit(.54*outer+.46*lumbar)),
            (.505,knee-.208*thigh-.099*front,knee-.208*thigh+.099*front,outer),
            (.563,knee-.128*thigh-.079*front,knee-.128*thigh+.094*front,outer),
            (.6,legpoint(-.096,.038),legpoint(.032,.107),unit(outer+shinline)),
            (.641,legpoint(-.084,.04),legpoint(.093,.041),shinline),
            (.679,legpoint(-.094,.059),legpoint(.085,-.049),shinline),
            (.719,legpoint(-.117,.081),legpoint(.014,-.084),shinline),
            (.773,knee+.395*calf+.08*Z,knee+.309*calf-.091*Z,shinline),
            (.844,knee+.586*calf+.075*Z,knee+.534*calf-.078*Z,shinline),
            (.906,.43*(knee+.586*calf+.075*Z)+.57*top,.43*(knee+.534*calf-.078*Z)+.57*bottom,shinline),
            (1,top,bottom,shinline)]
        knots=[]
        for v,back,forward,out in lines:
            if v<=.434:
                offset=.104*lumbar*smooth((v-.206)/.25)
                back=back+offset
                forward=forward+offset
            knots.append((v,*back,*forward,*out))
        data=np.moveaxis(interp(u,knots),0,-1)
        back,forward,out=data[...,:3],data[...,3:6],unit(data[...,6:])
        axis=(back-forward)*.5
        rad=unit(axis)
        center=(back+forward)*.5
        v=center+val(ca)*axis+val(breadth*shape)*out
        v+=val(d)*(val(ca)*rad+val(shape)*out)
        v-=val(dart)*rad
        # Tuck hidden internal surfaces inside both centre-back edges
        v-=val(.0024*(1-open_seam))*out
        # Take in the centre seam without making two independent tight
        # shells. The spread through the shin starts below the fork.
        bridge=smooth((.409-u)/.094)*smooth((ca-.18)*1.20)
        offset=.104*smooth((u-.206)/.25)
        v-=val(offset*bridge)*lumbar
        v+=val(.009*gauss(u-.394,.103)*gauss(a-.955,.636))*out
        v+=val(.0078*gauss(u-.804,.116)*gauss(a-.853,.785))*out
        v+=val(.0066*gauss(u-.474,.13)*gauss(a-1.908,.65))*rad
        # Bring both panels to a common line at the centre back. The
        # bias in the shirt follows the shoulders whereas the trouser fork
        # must carry through one uninterrupted length of cloth.
        seamlock=val(smooth((.418-u)/.082)*gauss(sa,.107)*smooth(ca))
        keep=back-val(offset+.0013)*lumbar-val(dart)*rad
        v+=seamlock*(keep-v)
        v+=val(.007*S(3*a+seed)*smooth((u-.88)*9))*unit(calf)
        roof=base.AXIS_H+np.sqrt(base.RADIUS**2-v[...,1]**2)
        v[...,2]=np.maximum(v[...,2],roof-.00095)
        return v
    surface('Trousers',pants,tailoring,step=5,caps=False,flip=k<0,wear=wear)
    def seamline(f):
        v=tailoring(f)
        ids=np.arange(11,len(u)-2)
        ti=sideline[ids,0]*v.shape[1]/tau
        idx=ti.astype(int)
        return tube(v[ids,idx]+val(ti-idx)*(v[ids,idx+1]-v[ids,idx]),.0025,6,guide=Y)
    surface('Outseam',pants,seamline,step=5,wear=.141)
    if k<0:
        def seat_seam(f):
            fab=tailoring(f)
            point=.84*fab[10:48,0]+.16*fab[10:48,1]
            return tube(point,.00208,5,guide=Y)
        surface('SeatSeam',pants,seat_seam,step=5,wear=.21)
    pocket(pants,tailoring,k,j)
    cuff=tailoring(0)[-4:]
    trim=np.vstack([(cuff-hem)*1.015+hem,cuff[-1:]+unit(calf)*.002,(cuff[::-1]-hem)*.94+hem])
    surface('TurnedHem',pants,trim+.0004*unit(calf),flip=k<0,wear=.134+.117*C(a*6+seed))
    sock(j,k,ankle,calf,sock_length)
    tailoring.cache_clear()
    shoe(j,k,ankle,footdir)


def pocket(pants,tailoring,k,j):
    def welt(f):
        v=tailoring(f)
        a=np.arange(2,12)
        rows=np.array([.143,.151,.158,.164,.167])
        z=(a-6.5)/4.5
        bias=.009*z**2+.003*z*k+(.002 if j else -.003)*S(3.11*z+k)
        idx=(rows[:,None]+bias[None,:])*(len(v)-1)
        i=idx.astype(int)
        pos=v[i,a]+val(idx-i)*(v[i+1,a]-v[i,a])
        normal=k*unit(np.cross(v[i,a+1]-v[i,a-1],v[i+1,a]-v[i-1,a]))
        # Press the bar-tacked ends into the cloth. A slightly open
        # lower lip casts a soft broken shadow above the horn button.
        rise=arr([-.0003,.00183,.00364,.0041,.0014])[:,None]
        return pos+val(rise*(1.-.82*z**4)-.00053*z**4)*normal
    surface('JettedPocket',pants,welt,step=6,loop=False,thick=.002,flip=k<0)
    def opening(f):
        q=welt(f)
        return tube(q[-1],.00149,6,guide=X)
    surface('WeltShadow','Sole',opening,step=6)
    if not j and k>0:
        # A corner of a faded cotton handkerchief. The buried edge rides
        # the pocket bag. The two free folds breathe against the belt.
        u,w=np.meshgrid(L(0,1,16),L(-1.,1.,20),indexing='ij')
        @lru_cache(maxsize=120)
        def linen(f):
            bag=welt(f)
            idx=2.84+2.33*w-.33*u-.133*S(u*pi)
            lo=idx.astype(int)
            v=bag[-1,lo]*(1-val(idx-lo))+bag[-1,lo+1]*val(idx-lo)
            T=pose(j,f)['torso']
            n=unit(.55*T[:,1]+T[:,2])
            lift=(.009+.0057*S(5*w+.83*u)+.0037*C(10*w-.93*u))
            lift+=.0056*S(2.8*u+3*w+.3)*S(u*pi)
            lift+=.0056*gauss(w-.42,.13)
            lift+=gust(f,0)*u*(.0047*S(6*u-.469*f+.84*w)+.0025*S(8*w-.62*f))
            dz=lift*smooth(u*3.61)-.0095*gauss(u,.154)
            height=.042-.016*w*w+.007*S(6*w+.86)-.009*w+.004*C(w*3)
            dx=u*(height+.009*gust(f-2,0)*S(3*w-.39*f))-.0068*S(3*u)
            return v+val(dx)*T[:,0]+val(dz+.0042*u*S(10*w+6*u-.47*f))*n
        checked=.48*gauss(u-.793,.039)+.61*gauss(w-.67,.071)+.28*gauss(w+.71,.126)
        surface('Kerchief','Check',linen,step=3,loop=False,thick=.00118,wear=checked)
        surface('CheckHem','Braid',lambda f:tube(linen(f)[-2],.00172,5,guide=X),step=3)
        linen.cache_clear()
    # One small horn button below the welt. Project through the deforming
    # pattern normal to keep it seated when the waist turns.
    if j:
        # Longer khaki work trousers with pointed pocket flaps. Follow
        # the taut cloth surface. The left corner has curled slightly.
        def flap(f):
            v=tailoring(f)
            a=np.arange(2,12)
            z=(a-6.5)/4.5
            u=L(0.,1.,14)[:,None]
            edge=.231-.041*np.sqrt(z*z+.031)+.012*k*z
            idx=((.136+.007*z*z)*(1-u)+edge*u)*(len(v)-1)
            i=idx.astype(int)
            pos=v[i,a]+val(idx-i)*(v[i+1,a]-v[i,a])
            normal=k*unit(np.cross(v[i,a+1]-v[i,a-1],v[i+1,a]-v[i-1,a]))
            curl=.0065*u**3*gauss(z+.867,.38)*(k>0)
            rise=.00058+.00276*u+.0041*S(pi*u)**.59+.0018*S(z*3+u*4)+curl
            return pos+val(rise)*normal
        surface('PocketFlap',pants,flap,step=5,loop=False,thick=.0023,flip=k<0,wear=.11)
        def flap_line(f):
            return tube(flap(f)[-2],.00143,5,guide=X)
        surface('FlapSeam',pants,flap_line,step=5,wear=.378)
    if k<0:
        def button(f):
            v=tailoring(f)
            center=v[29,7]
            side=v[29,8]-v[29,6]
            up=v[30,7]-v[28,7]
            normal=unit(np.cross(up,side))
            return center+(.00871 if j else .00194)*normal,axial(normal,unit(side))
        loc=rig('SeatFastening',button,step=5)
        u,a=grid(9,19)
        r=.0076*(.82+.18*S(pi*u))
        surface('Button','Horn',xyz(r*C(a),r*S(a),.0037*u-.0016),loc,caps=True)
        path=xyz(L(-.0022,.0022,7),0,.0012+.0018*S(L(0,pi,7)))
        surface('ButtonThread','Flax',tube(path,.00084,5,guide=Y),loc)


def sock(j,k,ankle,calf,length):
    u,a=grid(16,36)
    r=.048+.00173*C(14*a+u)+.002*gauss(u-.63,.054)+.0027*S(14*u+3*C(a*2+.3*j))
    loc=ankle+val((u-1)*(length+.043)+.02)*unit(calf)
    v=loc+xyz(r*C(a),r*S(a),0)@axial(calf,Y).T
    surface('Sock','Socks' if not j else 'Rib',v,caps=True,wear=.52*gauss(u-.48,.06))
    # At the low trouser break the welt of the sock is bunched up.
    # Let one of the four bands be almost completely covered.
    u,a=grid(7,40)
    shift=-.039+.009*k-.005*j+.0042*S(3*a-2*u+.9*j)
    r=.049+.0035*S(u*pi)**.58+.0023*C(13*a-.4*u)+.0027*C(6*a+u)
    v=ankle+val(shift+.014*u)*unit(calf)+xyz(r*C(a),r*S(a),0)@axial(calf,Y).T
    surface('SockBand','Rib' if not j else 'Socks',v,wear=.31*gauss(u-.52,.21))


def shoe(j,k,ankle,footdir):
    """Worn, soft-soled leather shoes on flexed toes. Sole is traced from
    heel to instep to ball to toe. Each leans a little differently on
    the curved shell, and the whole width of the toe carries some load.
    """
    side=np.cross(Z,footdir)
    pitch=.093+.046*j+.039*k
    roll=k*(.112-.061*j)
    origin=ankle-.164*Z
    def point(x,y,h):
        # Lean the heel back, turn out one foot, compress at the toe
        x=x-pitch*(h-.16)
        y=y+roll*(h-.16)
        v=origin+val(x)*footdir+val(y)*side+val(h)*Z
        bare=base.AXIS_H+np.sqrt(base.RADIUS**2-v[...,1]**2)
        toe=smooth((.105-h)*12)
        v[...,2]=(1-toe)*v[...,2]+toe*(bare+h)
        v[...,2]=np.maximum(v[...,2],bare-.00086)
        return v
    def outline(h):
        back,w,bias=interp(h,[(-.002,-.083,.002,-.004),(.006,-.081,.028,-.004),
             (.024,-.078,.044,-.002),(.061,-.081,.051,-.001),(.084,-.082,.051,.001),
             (.126,-.076,.046,.004),(.172,-.072,.038,.004),(.208,-.079,.039,.001),
             (.241,-.08,.042,-.001),(.265,-.081,.035,-.002),(.277,-.081,.02,-.001),
             (.28,-.081,.001,0.)])
        return back,w,bias*k
    # Toe and heel curve away from the welt, with a less regular instep.
    u,a=grid(42,32)
    h=.276*(.5-.499*C(u*pi))
    back,w,bias=outline(h)
    depth,=interp(h,[(0,.004),(.009,.039),(.042,.066),(.078,.07),(.125,.091),
             (.16,.124),(.186,.118),(.224,.092),(.252,.074),(.269,.06),(.28,.016)])
    flats=(.5+.5*C(a))**.78
    x=back+flats*depth
    y=bias+.946*w*S(a)
    vamp=gauss(h-.098,.031)*flats
    x+=vamp*(.0034*C(251*h+1.7*S(a))+.003*C(126*h-3*C(a)))
    # Shallow dimple around the opening, small break over the counter
    x-=.009*gauss(h-.22,.019)*flats
    y+=.0024*gauss(h-.237,.022)*S(3*a-.4)
    wear=(.44+.13*j-.13*k)*gauss(h-.024-.007*C(4*a),.024)*(.7+.25*k*S(a))+.18*vamp
    wear+=.46*gauss(h-.261+.004*S(a*6),.017)*gauss(a-pi,1.397)
    wear+=.19*gauss(h-.232+.005*S(a*4),.013)*(1-.62*C(2*a+1.14*j))
    wear+=.33*gauss(h-.016+.006*C(a*7),.013)*gauss(a-1.977,1.173)
    leather='Leather' if not j else 'Oxblood'
    shoe_v=point(x,y,h)
    surface('Oxfords',leather,shoe_v,caps=True,wear=wear)
    # Soles and soft stacked heel block. Trace the sole clockwise on
    # both sides to capture the arch, including a thin worn welt.
    def layer(label,mat,start,end,x0,x1,extra):
        t=np.r_[L(.004,1,31),L(.996,0.,31)][None,:]
        h=start+(end-start)*(.5-.5*C(pi*t))
        back,w,bias=outline(h)
        u=L(0,1,8)[:,None]
        width=w+extra-.00165*C(u*tau)
        width*=smooth((.503-abs(t-.5))*21)**.48
        side_sign=np.r_[np.ones(31),-np.ones(31)][None,:]
        y=width*side_sign+bias
        x=back+x0+(x1-x0)*u
        x+=.00136*C(68*h+2*C(9*h))*(1-u)
        surface(label,mat,point(x,y,h),caps=True)
    layer('Welt','Burnt',-.001,.279,-.004,.002,.004)
    # The bottom of an Oxford is a thin pressed outsole with a separate
    # lift, not a planar cap across the instep. Worn down at the outer
    # heel, picked up pale dust on the ball and the bent toe.
    def sole_point(h,v,heel,depth=0):
        back,w,bias=outline(h)
        size=w+(.0005 if heel else .0016)+.0013*j
        tip=smooth((.204-h)*126) if heel else 0.
        y=(1.-.083*tip)*size*v+bias
        gouge=.00078*S(148*h+v+2.21*j)+.00047*C(3*v+77*h+k)
        skin=back+(-.025-.0037*j if heel else -.012-.003*j)
        skin=skin+gouge+.0016*v*v
        skin+=.0028*gauss(h-.27,.021)*(.5+k*.484*v)**2
        skin+=.0025*gauss(h-.005,.018)
        return point(skin+depth,y,h)
    for heel in (False,True):
        count=17 if heel else 35
        u=L(0.,1.,count)[:,None]
        h=.194+.085*u if heel else -.0013+.2811*(.5-.5*C(u*pi))
        # A chamfered edge and a leather return against the welt.
        v=arr([1,.982,.899,.73,.48,.23,0,-.23,-.48,-.73,-.899,-.982,-1,
                -1.02,-1.018,-.965,-.1,.965,1.018,1.02])[None,:]
        bevel=arr([.0022,.00072,.00021,0,0,0,0,0,0,0,.00018,.00075,.0025,
                   .0039,.011,.015,.015,.015,.011,.0039])[None,:]
        if heel:
            bevel=bevel+.005*j*smooth(bevel/.014)
        else:
            bevel=bevel+.003*j*smooth(bevel/.014)
        pos=sole_point(h,v,heel,bevel)
        stain=gauss(h-.068+.019*C(3*v+j),.058)*gauss(v-.19*k,.841)
        stain+=.88*gauss(h-.24+.009*C(4*v+k),.049)*gauss(v+.4*k,.811)
        stain+=.61*gauss(h-.012,.017)*gauss(v+.14,.791)
        edge=(.67+.34*S(92*h+.68*k))*gauss(abs(v)-.97,.085)
        shaded=(.057+(.56+.085*j)*stain+.26*edge)*(.87+.18*C(h*67+v*5.7+.96*k))
        shaded*=1.-.51*smooth(bevel/.007)
        surface('Heel' if heel else 'Sole','Sole',pos,caps=True,wear=shaded)
        # A shallow pressed bead, worn to nothing towards the inside of
        # the arch. The run of transverse grooves stops before this edge.
        a=L(0,1,25)
        h=.198+.076*a if heel else .008+.154*a
        for sidek in SIDES:
            border=sidek*(.831-.063*C(a*tau+.53))
            pts=sole_point(h,border,heel,-.00055)
            surface('SoleMargin','Burnt' if j else 'Cut',tube(pts,.00143,5,guide=Y))
        hs=([.211,.225,.239,.253] if heel else [.022,.034,.046,.061,.076,.091,.107,.121])
        if j:
            hs=[.212,.231,.25] if heel else [.026,.044,.064,.084,.103,.122]
        paths=[]
        for z0 in hs:
            v=L(-.73,.73,11)
            h=z0-.0048*C(v*3.53)+.0026*k*v if j else z0+.004*v*k+.0021*C(3*v+z0*19)
            depth=-.00021+.00091*S(v*4+z0*171+k)
            depth+=.00121*gauss(z0-.054,.028)*gauss(v+.25*k,.59)
            path=sole_point(h,v,heel,depth)
            paths.append(path)
        bundle('Traction','Cut',paths,[.0016 if j else .00131]*len(paths),None,4,guide=Z)
        if heel:
            # Faint plug heads, almost obscured by the dust.
            for z0,across in [(.203,-.667),(.204,.69),(.253,-.618),(.266,.13),(.251,.641)]:
                pt=sole_point(z0,across,True,-.0004)
                ellipsoid('LiftPlug','HeelPlug',pt,(.0012,.0025,.0025),M=basis(footdir),n=7,m=5)
        else:
            a=L(-.86,.89,23)
            path=sole_point(.139+.010*C(a*2.7),a,False,-.0011)
            surface('HalfSole','Burnt',tube(path,.00139,5,guide=Z))
    if j:
        # The rear pair are sturdier brown lace-ups with a high tongue.
        xx,aa=grid(14,30)
        ry=.045+.009*smooth(xx*2)+.002*S(5*aa+1.1*xx)
        rz=.059+.007*S(xx*pi)-.0041*S(3*aa+.74)
        xx=-.025+.073*xx-.011*C(aa)
        rim=point(xx,ry*S(aa),.164+rz*C(aa))
        surface('HighCollar',leather,rim,flip=True,wear=.32*gauss(aa-2.12,.87))
        path=rim[-1,np.arange(31)%30]
        surface('BootPiping','Burnt',tube(path,.00413,6,guide=X))
    # Leather above the quarters wraps around the sock, with the opening
    # skew to the centre of the foot. Top seam is seated on that opening.
    u,a=grid(18,40)
    xx=-.045+.074*u-.008*C(a+.42)
    ry=.041+.011*smooth(u*1.99)+.0023*S(4*a-.8*u)*u
    rz=.068-.018*smooth(u*1.5)
    x=xx-.009*C(a)
    y=ry*S(a)
    h=.159+rz*C(a)
    upper=point(x,y,h)
    surface('Quarters',leather,upper,flip=True,caps=False)
    path=upper[-1,np.arange(42)%40]
    surface('Topline',leather,tube(path,.0033,7,guide=X))
    # Edge below the heel counter, polished smooth by the other shoe.
    a=L(.15,2.96,19)
    h=.251+.015*C(1.1*a-.89)+.002*S(4*a)
    back,w,bias=outline(h)
    d,=interp(h,[(.226,.093),(.252,.074),(.269,.06),(.28,.016)])
    p=point(back+(.5+.5*C(a))**.78*d,bias+.951*w*S(a),h)
    surface('CounterSeam','Burnt',tube(p,.00154,5,guide=Z))
    # Pinched seam up the back, followed by a rubbed heel edge.
    for sign in (-1,1):
        t=L(0,1,19)
        h=.264-.011*t**2+.005*S(t*pi)
        dx=-.073+.052*t
        q=point(dx,sign*(.007+.003*S(t*pi)),h)
        surface('Backstay',leather,tube(q,.0019,6,guide=Y))
    # Ivory wax on the worn end of the sole darkens with use
    t=L(.022,.974,17)
    h=.254+.019*S(pi*t)**.65
    back,w,bias=outline(h)
    path=point(back+.0006+.0011*S(4*pi*t),bias-.911*w*C(pi*t),h)
    surface('HeelRub','Burnt',tube(path,.0014,6,guide=X))
    # A pair of welt seams follows the side of the softer vamp
    for sign in (-1,1):
        h=L(.041,.241,23)
        back,w,bias=outline(h)
        p=point(back+.001,bias+sign*(w+.001),h)
        surface('WeltBead','Burnt',tube(p,.00134,6,guide=X))


def sleeve(j,k):
    shirt,_,skin,_=wardrobe(j)
    def deltoid(f):
        a,b,_=arm(j,k,f)
        return a,axial(b-a,X)
    bone=rig('Humerus',deltoid)
    # Short square-cut sleeves. Armhole pulled over the deltoid, still
    # full at the hem. These are deliberately different lengths.
    u,a=grid(72,66)
    r,=interp(u,[(0,.00013),(.051,.055),(.123,.081),(.233,.095),(.41,.092),
                 (.537,.087),(.724,.078),(.83,.077),(.944,.075),(1,.076)])
    ca,sa=C(a),S(a)
    seam=gauss(u-.243-.04*sa,.015)
    cuff=gauss(u-.927,.011)
    d=.0051*S(4*a+3.2*u+.83*j)+.0032*S(7*a+3*u+.63*k)+.0017*C(13*a-5*u+j)
    d+=.0075*wrinkle(u-.536+.071*ca-.068*S(2*a-j),.051)*(.61-.34*sa)
    d+=.0044*wrinkle(u-.379-.16*C(2*a-.1*j),.044)
    d+=.005*wrinkle(u-.666-.054*S(3*a)+.142*ca,.051)
    d+=.0035*wrinkle(u-.814-.051*ca+.04*sa,.045)
    d+=.0022*wrinkle(u-.909+.084*ca,.033)*(.6+.39*ca)
    d+=.0015*C(9*a+4*S(5*u+a))*smooth(u*2)
    d-=.0032*seam+.0024*cuff
    d+=.001*S(19*a-4.5*u+2*S(18*u+4*a))
    d+=.0091*wrinkle(u-.51+.175*ca+.083*C(a-.35*k),.042)*gauss(sa+.15,.82)
    d+=.0056*wrinkle(u-.648+.19*ca+.035*C(a*2)-.03*j,.039)*gauss(sa+.42,.68)
    if not j:
        # At the short cuff a little weight flattens the open side,
        # while the facing side is drawn taut by the braced elbow.
        d*=.57
        # Soft sleeve drapes into a long fold above the elbow.
        weight=gauss(a-1.694,1.36)
        d*=1.-.5*weight
        d+=.0075*wrinkle(a-2.28+.59*u+.174*S(4.81*u+.8),.186)*smooth(u*3.62)
        d+=.0044*wrinkle(a-2.89+.557*u+.07*S(5.73*u),.151)*gauss(u-.72,.216)
        d+=.0043*wrinkle(a-1.31-.41*u+.03*S(14*u),.172)*gauss(u-.399,.321)
        d-=.0023*gauss(u-.231-.049*C(a+.61),.027)
        bias=u-.636-.237*C(a+.48)
        d+=.0053*wrinkle(bias,.058)*gauss(S(a-.66),.77)
        d+=.0049*wrinkle(bias-.102+.018*S(4*a),.031)*(.51+.49*ca)
        d+=.0036*wrinkle(u-.617+.201*C(a-.97),.026)*gauss(sa+.94,.46)
        d+=.0024*wrinkle(u-.394-.034*ca,.019)*gauss(sa+.64,.36)
        d+=.0031*gauss(u-.197,.158)*C(4*a-u)
        d-=.0023*gauss(u-.934,.012)
        # Pressure from the bent elbow breaks up the longitudinal fall of
        # the sleeve. The upper stretch is quieter than the bunched hem.
        d*=1.-.61*gauss(a-1.998,.92)*gauss(u-.658,.48)
        drag=u-.674-.228*C(a-.205)-.041*S(3*a+1.31)
        d+=.0068*wrinkle(drag,.037)*gauss(a-1.973,.719)
        d+=.0041*wrinkle(drag-.071+.058*sa,.031)*gauss(a-1.43,.597)
        d+=.0031*wrinkle(u-.449+.204*ca-.054*S(a*2),.033)*gauss(a-2.4,.591)
        d+=.0049*wrinkle(u-.758+.107*ca-.046*S(3*a),.027)*gauss(a-1.939,.723)
        d+=.0034*wrinkle(u-.884-.073*ca-.037*C(2*a),.021)*gauss(a-1.69,.827)
        d+=.0041*wrinkle(a-1.489-.515*u+.061*S(8*u),.167)*gauss(u-.396,.214)
        d+=.0037*wrinkle(u-.439-.134*C(a-.42),.029)*gauss(a-1.58,.56)
        d-=.0026*gauss(u-.298-.051*C(a-.741)-.027*S(2*a),.014)
        d*=1.-.31*gauss(a-1.884,.645)*gauss(u-.761,.177)
        d+=.0025*wrinkle(u-.642-.165*C(a-.31),.017)*gauss(a-1.719,.439)
        d+=.00189*gauss(u-.321-.051*C(a-.741)-.027*S(2*a),.02)
    else:
        d*=.67
        d+=.0092*wrinkle(a-1.996-.461*u+.197*S(5*u),.21)*smooth(u*4)
        d+=.0054*wrinkle(a-1.294+.42*u,.172)*gauss(u-.63,.25)
        d+=.0038*wrinkle(u-.754+.137*ca,.038)*gauss(a-1.67,.818)
        d-=.00186*gauss(u-.929,.016)
        d+=.0045*wrinkle(u-.386+.139*C(a-.742),.037)*gauss(a-2.16,.747)
        d+=.0039*wrinkle(u-.649-.206*C(a+.423),.027)*gauss(a-1.58,.714)
    d*=smooth(u*6)
    @lru_cache(maxsize=224)
    def cotton(f):
        pulse=gust(f,j)
        slack=.0041*S(a*6+2*u-.51*f+j)+.003*C(8*a+u-.85*f)
        radial=r+d+u**3*slack*pulse
        if j and k<0:
            radial+=.006*wrinkle(u-.81+.031*C(a+.64),.038)
            radial+=.0035*wrinkle(u-.69-.058*C(a-.8),.04)
            radial-=.0044*smooth((u-.73)*4.1)
        if not j:
            radial+=.0038*gauss(u-.65,.26)*S(3*a+1.67*u)
            radial+=.0024*wrinkle(drag-.061*pose(j,f)['action'],.032)*gauss(a-2.016,.57)
            radial-=.0051*gauss(u-.688,.198)
        z=-.083+(.304+.012*j-.009*k-(.066 if j and k<0 else 0.))*u+(.0052*S(2*a)+.0019*S(a*7+1.3*j)+.00073*C(12*a+u))*u**1.5
        z+=slack*pulse*u*.91
        # Bring the cap round and up onto the shoulder in the direction
        # of the back. The folds don't orbit when the arm straightens.
        v=xyz(radial*ca,1.033*radial*sa,z)
        sh,frame=deltoid(f)
        p=pose(j,f)
        offset=(p['torso']@arr((-.018,-k*.028,.049)))@frame
        v+=val(gauss(u-.241,.253))*offset
        return v
    # Smudges in the return of the cuff and at the armhole.
    shade=.228*seam+.196*cuff+.13*gauss(u-.874,.066)*gauss(a-2.1,.39)
    shade+=.279*gauss(u-.82+.036*C(7*a+.48*j),.059)*gauss(a-2.35+.129*j,.132)
    shade+=.184*gauss(u-.799+.018*S(7*a),.031)*gauss(a-1.998,.176)
    shade+=.171*gauss(a-1.611-.061*S(10*u),.217)*gauss(u-.378,.079)
    shade+=.351*gauss(a-3.767,.662)*gauss(u-.409,.236)
    shade+=.11*gauss(a-1.644,.804)*gauss(u-.486,.288)
    surface('ShortSleeve',shirt,cotton,bone,step=4,caps=False,wear=shade)
    def hem(f):
        end=cotton(f)[-6:]
        a=end*arr((1.012,1.012,1.))
        if j and k<0:
            a[1:-1,:,:2]*=1.056
            a[0,:,:2]*=1.034
            a[0,:,2]-=.0036
        b=end[-1:]*arr((.995,.995,1.013))
        c=end[::-1]*arr((.973,.973,1.))
        return np.vstack([a,b,c])
    bruise=.42*gauss(a-2.41+.39*j,.24)+.122*gauss(a-1.292,.47)+.076*C(3*a+.18)
    surface('SleeveEdge',shirt,hem,bone,step=4,wear=.121+bruise)
    if not j:
        # An old patch bridging the frayed edge of the short cuff,
        # slightly darker than the bone-coloured stitches at its edge.
        def mend(f):
            v=hem(f)[:7,21:28].copy()
            v[:,:,:2]*=1.014
            v[0,:,2]-=.004
            v[0,:2,2]+=.003
            v[0,-1,2]+=.003
            return v
        surface('HemPatch','Rolled',mend,bone,step=4,loop=False,thick=.00118,wear=.193)
        def darning(f):
            v=mend(f)
            ii=np.arange(7)
            path=v[1+ii%2,ii].copy()
            path[:,:2]*=1.014
            return tube(path,.00112,5,guide=Z)
        surface('MendingThread','Repair',darning,bone,step=4)
    def line(f):
        # Two pressed seams along the sleeve. Offset the underarm run
        # a little so it breaks on one side of the silhouette.
        outer=cotton(f)
        ids=np.arange(12,67)
        a=29 if k<0 else 37
        v=outer[ids,a-1:a+2].copy()
        normal=unit(np.cross(v[:,2]-v[:,0],np.gradient(v[:,1],axis=0)))
        return v+val(arr([-.00065,.00255,-.00042])[None,:])*normal[:,None,:]
    surface('SleeveSeam',shirt,line,bone,step=4,loop=False,wear=.108)
    def bound(f):
        row=hem(f)[0]
        return tube(np.vstack([row,row[:1]]),.00141,5,guide=Z)
    surface('HemCord',shirt,bound,bone,step=4)
    def shoulder_seam(f):
        panel=cotton(f)
        ids=np.arange(panel.shape[1]+1)%panel.shape[1]
        angles=tau*ids/panel.shape[1]
        h=(.285+.047*C(angles-.761)+.033*S(2*angles))*(len(u)-1)
        base_row=h.astype(int)
        weight=val(h-base_row)
        pts=panel[base_row,ids]*(1-weight)+panel[base_row+1,ids]*weight
        return tube(pts,.00183,6,guide=Z)
    surface('Armscye',shirt,shoulder_seam,bone,step=4,wear=.123)
    cotton.cache_clear()
    forearm(j,k)


def grip_frame(f):
    return basis((.79,-.533+.084*sin(.141*f),-.263+.131*rise(f)))


def forearm(j,k):
    """Continuous, with the olecranon, two forearm masses, styloids
    and the loaded flat of the hand. Offsets along the ulna in metres."""
    _,_,skin,_=wardrobe(j)
    planted=(k<0)
    if planted:
        plant,hr=palm(j)
    u,a=grid(86 if planted else 79,56 if planted else 42)
    cover=.185 if j and planted else .156
    t=u*((.357 if planted else .371)+cover)-cover
    # radius in dorsal and lateral views
    rx,ry=interp(t,[(-.185,.05,.048),(-.156,.049,.046),(-.129,.055,.054),(-.083,.049,.052),
              (-.047,.045,.045),(-.021,.043,.044),(0,.042,.045),(.023,.042,.043),
              (.052,.046,.049),(.103,.043,.05),(.141,.041,.045),(.187,.033,.039),
              (.216,.027,.034),(.239,.0233,.032),(.254,.023,.032),(.266,.023,.034),
              (.278,.023,.032),(.298,.024,.035),(.315,.021,.039),(.34,.017,.043),
              (.35,.015,.042),(.36,.011,.041),(.373,.008,.032),(.393,.002,.014)])
    ca,sa=C(a),S(a)
    # extensor tendons, radial edge and wrist creases
    tendon=.0017*gauss(t-.224,.068)*S(7*a+7*t)*smooth(ca+.1)
    tendon+=.0026*gauss(t-.202,.097)*C(3*a+8*t)
    tendon+=.0018*gauss(t-.26+.007*sa,.008)-.0012*gauss(t-.266-.002*sa,.0035)
    radius=rx+tendon
    if planted:
        blend=val(smooth((t-.289)/.052))
        hand=metacarpals(j,t,a)
    @lru_cache(maxsize=224)
    def arm_surface(f):
        top,joint,end=arm(j,k,f)
        ds=unit(joint-top)
        de=unit(end-joint)
        handmat=hr if planted else grip_frame(f)
        dh=handmat[:,0]
        dv=handmat[:,1]
        def bend(d,v):
            return np.where(d<-v,0.,np.where(d>v,d,(d+v)**2/(4*v)))
        # Rounded bends keep both the silhouette and the skin continuous
        # through the transfer onto one hand.
        h=t-.27
        mid=joint+val(t)*ds+val(bend(t,.081))*(de-ds)+val(bend(h,.040))*(dh-de)
        D=unit(ds+val(np.clip(.5+t/.162,0.,1.))*(de-ds)+val(np.clip(.5+h/.080,0.,1.))*(dh-de))
        if planted:
            # Lower the heel and knuckles onto the crown. Match the slope.
            w=smooth((h+.031)/.091)
            ph=base.AXIS_H+np.sqrt(base.RADIUS**2-mid[...,1]**2)+.016
            mid[...,2]=mid[...,2]*(1.-w)+w*ph
        U=unit(np.cross(D,dv))
        V=np.cross(D,U)
        outward=unit(ds-de)
        ray=val(ca)*U+val(sa)*V
        ridge=np.sum(ray*outward,axis=-1)
        # The outside elbow runs further than the inside, sharpen
        # the point and let the pad narrow along the outside of the wrist.
        skin_d=gauss(t,.047)*(.021*ridge+.008*smooth(ridge))
        skin_d-=.003*gauss(t-.02+.012*sa,.008)*smooth(-ridge)
        skin_d+=.0035*gauss(t-.06,.047)*C(2*a+.39*k)
        skin_d+=.0012*gauss(t-.238,.047)*C(5*a+6*t)
        # Olecranon and the curve from the lateral epicondyle down
        # to the wrist. Two light creases turn at the flexor side.
        skin_d+=.0076*gauss(t+.004,.026)*gauss(ridge-1.,.168)
        skin_d+=.0043*gauss(t-.018,.033)*gauss(sa-.89,.271)
        skin_d-=.0013*gauss(t-.003+.008*sa,.008)*smooth(-ridge)
        skin_d+=.0036*gauss(t-.089,.059)*gauss(sa+.179-.83*t,.378)*smooth(ca)
        skin_d-=.0023*gauss(t-.127,.071)*gauss(sa-.39+.97*t,.23)*smooth(ca)
        skin_d+=.0017*gauss(t-.25-.004*ca,.011)*gauss(sa-.83,.26)
        skin_d-=.0011*gauss(t-.277-.005*sa,.0067)*smooth(ca)
        # The ulna stays nearly straight at this edge. Muscle gathers
        # against the elbow, with two shorter flexor creases above it.
        skin_d+=.0038*gauss(t-.091,.056)*gauss(a-1.919+.944*t,.411)
        skin_d-=.0028*gauss(t-.129,.081)*gauss(a-1.58-.414*t,.261)
        skin_d+=.0021*gauss(t-.219,.069)*gauss(a-1.913-.31*t,.171)
        skin_d+=.0017*gauss(t-.134,.077)*gauss(a-2.22-2.51*t,.196)
        skin_d+=.00088*gauss(a-1.341-.78*t-.131*S(61*t),.089)*gauss(t-.143,.097)
        skin_d+=.00077*gauss(a-2.46-.155*S(37*t-.51),.103)*gauss(t-.099,.077)
        skin_d-=.00145*gauss(t-.04+.009*S(3*a),.006)*gauss(a-1.72,.73)
        skin_d-=.0011*gauss(t-.021+.011*S(3*a),.0045)*gauss(a-1.52,.68)
        if planted and not j:
            skin_d-=.00143*gauss(t-.193,.012)
        pos=mid+val(radius*ca)*U+val(ry*sa)*V+val(skin_d)*ray
        if planted:
            lateral=pos[...,1]-mid[...,1]
            pos[...,2]-=w*mid[...,1]*lateral/base.RADIUS
            pos[...,2]+=.0018*gauss(t-.349,.022)*C(13*a+.5)*smooth(ca)
            pos[...,2]=np.maximum(pos[...,2],base.AXIS_H+np.sqrt(base.RADIUS**2-pos[...,1]**2)-.0011)
            pos=pos*(1.-blend)+hand*blend
            p=pose(j,f)['action']
            pos[...,2]+=.0016*p*gauss(t-.31,.031)*smooth(ca)*C(10*a+.4)
        return pos
    wear=.289*gauss(t-.005,.037)+.121*gauss(t-.247,.009)+.1*gauss(t-.363,.018)
    wear=wear+.124*gauss(t+.02-.024*ca,.013)+.107*gauss(t-.115,.125)*smooth(sa+.32)
    # Dust caught above the wrist, a darker patch on the bony elbow.
    mark=a-1.76-.327*j+.129*S(63*t-.3)
    wear+=.37*gauss(mark,.185)*gauss(t-.123-.037*j,.038)
    wear+=.29*gauss(mark+.247,.112)*gauss(t-.149,.023)
    wear+=.207*gauss(a-2.38+.127*C(39*t),.3)*gauss(t-.017,.029)
    wear+=.224*gauss(t-.188+.004*sa,.012)*gauss(a-2.12,.315)
    wear+=.095*gauss(t-.349,.021)*gauss(ca-.579,.171)
    wear+=.229*gauss(t-.031-.011*C(a*2+.74),.014)*gauss(a-1.917,.373)
    wear+=.205*gauss(t-.326+.006*C(5*a),.015)*gauss(a-1.361,.33)
    if planted:
        right_hand(j,arm_surface,wear)
        if not j:
            wristwatch(arm_surface,t[:,0])
    else:
        surface('SpareArm',skin,arm_surface,step=3,caps=True,wear=wear)
    arm_surface.cache_clear()


def wristwatch(skin,rows):
    # A well-used hand-wound watch. The strap follows actual sections of
    # the forearm, the case stays rigid in their changing tangent frame.
    t0=.193
    def at(f,t):
        v=skin(f)
        i=np.searchsorted(rows,t)-1
        m=val(((t-rows[i])/(rows[i+1]-rows[i]))[:,None])
        return v[i]+m*(v[i+1]-v[i])
    def strap(f):
        dz=arr([-.0108,-.0106,-.0104,-.0095,-.0084,0,.0084,.0095,.0104,.0106,.0108])
        depth=arr([-.002,.0015,.00275,.0037,.00362,.00396,.00362,.0037,.00275,.0015,-.002])
        w=at(f,t0+dz)
        s=unit(w-w.mean(axis=1,keepdims=True))
        return w+val(depth[:,None])*s
    def position(f):
        ring=at(f,np.array([t0]))[0]
        axis=unit(arm(0,-1,f)[2]-arm(0,-1,f)[1])
        n=unit(ring[8]-ring.mean(axis=0))
        y=unit(np.cross(n,axis))
        x=np.cross(y,n)
        return ring[8]+.0025*n,np.stack([x,y,n],axis=1)
    surface('Strap','Wrist',strap,step=3,wear=.186)
    for j in (2,8):
        def stitch(f):
            w=strap(f)[j]
            return tube(np.vstack([w,w[:1]]),.00068,4,guide=X)
        surface('StrapEdge','Burnt',stitch,step=3)
    pin=rig('Time',position,step=3)
    u,a=grid(10,32)
    r,h=interp(u,[(0,.013,-.0021),(.16,.0162,-.001),(.32,.0176,.00073),
                 (.54,.0179,.00531),(.68,.0173,.00616),(.81,.016,.0071),(1,.014,.00693)])
    surface('Case','Oxide',xyz(r*C(a),r*S(a),h),pin)
    ellipsoid('Dial','Dial',(0,0,.00622),(.0158,.0158,.0015),pin,n=28,m=8)
    for m,r in ((35/60.,.012),((5+35/60.)/12.,.008)):
        u=L(0,r,4)
        v=xyz(u*S(m*tau),u*C(m*tau),.00776-.0002*u/r)
        surface('Hand','Flax',tube(v,.00077,5,guide=Z),pin)
    ellipsoid('Winder','Oxide',(.0177,0,.002),(.0029,.0031,.0031),pin,n=10,m=6)
    for k in SIDES:
        for side in SIDES:
            u=L(0.,1.,6)
            v=xyz(k*.0088,side*(.014+.006*u),.002-.005*u**1.81)
            surface('Lug','Oxide',tube(v,.00193,5,guide=X),pin)


def wrinkle(x,w):
    """A dart with a narrower sunken side, specified in section space."""
    return gauss(x,w)-.72*gauss(x-w*1.07,.58*w)


def working_sleeve():
    """Sleeve follows both bones. The last roll is coaxial with TOUCH.
    Transport a side guide along the bend to keep creases from spiralling
    round vertical, including at full extension of the reach.
    """
    u,a=grid(SLEEVE_ROWS,SLEEVE_AROUND)
    # Distance on pattern, zero at elbow, cuff centre 87.78 mm past it
    t=-.416+u*.499
    r,=interp(t,[(-.416,.002),(-.41,.029),(-.388,.066),(-.354,.082),(-.314,.088),
                 (-.268,.088),(-.237,.084),(-.189,.077),(-.112,.074),(-.072,.071),
                 (-.025,.073),(.011,.07),(.045,.069),(.060,.064),(.071,.060),(.083,.054)])
    # Long draw from the armhole, then compression where the roll catches it
    d=.0039*S(5*a+t*10)+.0017*C(8*a-4.3*t+.83*S(a*2))
    d+=.0064*wrinkle(t+.163+.073*C(a-.34),.017)*(.55+.40*C(2*a))
    d+=.0036*wrinkle(t+.186+.081*C(a-.95),.011)
    d+=.0058*wrinkle(t+.101+.045*S(a+.91),.022)*(.65+.32*C(2*a-1.3))
    bunch=gauss(t-.015,.092)
    d+=bunch*(.0043*S(8*a-11*t+.76*C(3*a))+.0028*C(13*a+32*t))
    d+=.0087*wrinkle(t-.043+.00628*C(3*a+.6)+.009*C(a-.28),.0106)
    d+=.0076*wrinkle(t-.008+.035*S(2*a+.94)+.009*S(4*a),.018)*(.62+.38*C(3*a+.11))
    d+=.0048*wrinkle(t+.041-.061*C(a-1.12),.012)*(.6+.4*S(2*a+4))
    d+=.002*wrinkle(t-.065+.005*S(a*4+.74),.008)
    d+=.0012*gauss(t+.225,.157)*C(14*a+.87*S(30*t+4*a))
    d+=.001*C(23*a-13*t+2*S(4*a-6*t))*gauss(t,.187)
    d*=smooth((t+.415)*13)*smooth((.068-t)/.027)
    # A little fullness at the elbow, but no angular teeth along
    # the folded edge. Press the fell down one side before turning it.
    d*=1.-.39*gauss(t-.042,.029)
    # Press the underside where the outer sleeve tucks into the roll.
    # Round the elbow gather through the turn, leaving the long draw
    # and small lines of tension where the cloth has been caught.
    below=gauss(a-1.662,.675)
    d*=1.-.58*below*gauss(t-.032,.046)
    d-=.00184*wrinkle(t-.029-.032*C(a-.65),.014)*below
    d+=.0015*wrinkle(t-.022-.03*C(a-.74),.0086)*below
    d+=.0017*wrinkle(t+.004-.027*C(a+.759),.0095)*below
    d+=.00093*wrinkle(t-.021+.032*C(a+.617),.0083)*gauss(a-1.221,.321)
    d+=.00081*wrinkle(t-.019+.092*C(a+.27),.0096)*gauss(a-1.612,.354)
    for _ in range(2):
        d=.62*d+.095*(np.roll(d,-1,axis=0)+np.roll(d,1,axis=0)+np.roll(d,-1,axis=1)+np.roll(d,1,axis=1))
    seam=gauss(S((a-1.257)*.5),.049)*smooth((t+.395)*18)*smooth((.073-t)*42)
    d+=.0013*seam
    # A few smaller radial puckers pull away from the fell.
    d+=.00066*S(198*t-6*a+S(18*a))*gauss(a-1.261,.221)*gauss(t+.029,.093)
    d-=.00069*gauss(a-1.34+.025*S(55*t),.030)*gauss(t,.073)
    @lru_cache(maxsize=114)
    def cloth(f):
        sh,el,wl=arm(0,1,f)
        g=unit(el-sh)
        h=unit(wl-el)
        # A broad rounded outside to the point of the elbow. Take in
        # the short side as the wrist comes round, retaining sleeve volume.
        off=.085
        arc=np.clip((t+off)/(off*1.89),0.,1.)
        ratio=smooth(arc)
        loc=el+val(t)*g+val(np.where(t<-off,0.,np.where(t>off,t,(t+off)**2/(4*off))))*(h-g)
        D=unit(g+val(ratio)*(h-g))
        # As the arm folds, spread rotation evenly through the bend.
        # Too much turn near its centre pinches the inside of the cloth
        # back through itself when the palm lifts from the glass.
        dot=np.clip(np.dot(g,h),-1.,1.)
        if dot<.609:
            theta=np.arccos(dot)
            easearc=.056
            extend=.023*smooth((.26-dot)/.26)
            arc=np.clip((t+off+extend)/(off*1.89+extend),0.,1.)
            v=np.minimum(arc,1.-arc)
            ramp=(np.where(v<easearc,v*v/(2*easearc),v-easearc*.5))/(1.-easearc)
            angle=theta*np.where(arc>.5,1.-ramp,ramp)
            tangent=unit(h-dot*g)
            D=unit(D+val(smooth((.609-dot)/.281))*(val(C(angle))*g+val(S(angle))*tangent-D))
        V=unit(np.cross(h,Z))
        A=unit(np.cross(V,D))
        B=np.cross(D,A)
        radial=val(C(a))*A+val(S(a))*B
        inside=np.maximum(np.sum(radial*unit(h-g),axis=-1),0.)
        ease=inside**2*gauss(t,.051)*(.005+.019*(1.-np.dot(g,h)))*smooth((.064-t)/.034)
        ease+=.0042*inside**2*gauss(t+.013,.059)*smooth((.14-dot)/.209)
        stir=.00185*S(16*t+7*a-.33*f)*gauss(t+.14,.129)
        gather=.0023*inside*gauss(t+.01,.058)*C(87*t+2*S(4*a+f*.046))
        # Ease the bunched underside across the arc into the return.
        under=gauss(a-1.569,.432)*gauss(t-.043,.029)
        radius=r+d-ease+gather+stir
        held=.0744-.0009*S(4*a+.234)-.0116*smooth((t-.044)/.027)
        radius+=.669*under*(held-radius)
        v=loc+val(radius)*radial
        # Cotton bridges the compressed distance on the inner elbow.
        w=val(smooth((t+.027)/.058)*smooth((.083-t)/.017)*
              (.31+.39*below))
        for _ in range(5):
            v=v*(1-w)+.25*w*(np.roll(v,-1,axis=0)+np.roll(v,1,axis=0)+np.roll(v,-1,axis=1)+np.roll(v,1,axis=1))
        return v
    surface('WorkingSleeve','Chalk',cloth,step=2,caps=True,wear=.1*seam+.08*gauss(t-.04,.064))
    # Double fold seam, sewn down with a single line of thread. Sample
    # the deforming panel itself so that the thread cannot drift.
    @lru_cache(maxsize=114)
    def fell(f):
        panel=cloth(f)[int(.15*SLEEVE_ROWS):-4]
        b=FELL_COL
        tape=panel[:,b-1:b+2]
        n=unit(np.cross(panel[:,b:b+3]-panel[:,b-2:b+1],np.gradient(tape,axis=0)))
        w=L(0,1,9)[None,:]
        i=np.minimum((w*2).astype(int)[0],1)
        k=val(w*2-i)
        p=tape[:,i]*(1-k)+tape[:,i+1]*k
        normal=n[:,i]*(1-k)+n[:,i+1]*k
        return p+val(-.00043+.00159*smooth(w*9)*smooth((1-w)*6)-.00038*gauss(w-.746,.094))*normal
    surface('FelledSeam','Chalk',fell,step=2,loop=False,wear=.12)
    def running(f):
        return tube(fell(f)[:,6],.000255,5,guide=X)
    surface('FellingThread','Repair',running,step=2)
    cloth.cache_clear()
    fell.cache_clear()
    def join(f):
        p=pose(0,f)
        _,el,wl=p['left']
        return p['cuff'],axial(wl-el,Z)
    pin=rig('LeftCuff',join,1)
    roll(pin)


def bundle(label,mat,paths,radii,parent,n=5,guide=None):
    """Join small details of a single kind into one mesh."""
    vs=[]
    qs=[]
    offset=0
    for path,r in zip(paths,radii):
        v=tube(path,r,n,guide)
        vs.append(v.reshape(-1,3))
        qs.extend((offset+np.array(quads(*v.shape[:2]))).tolist())
        offset+=len(path)*n
    return mesh(label,mat,np.vstack(vs),qs,parent)


def roll(pin):
    inside,outside=base.CUFF_RADII
    half=.5*base.CUFF_WIDTH
    def crimp(a,h):
        # Subtle longitudinal puckering stays matched across layers
        return ( .00086*S(6*a+.4)+.00051*C(9*a-47*h)
                +.00043*S(14*a+13*h)+.00028*C(24*a+43*h)
                +.00019*S(39*a-46*h)+.00010*C(66*a+22*h))
    def lip(a):
        return .0013*S(4*a+1.7)+.00079*C(8*a+.5)+.00054*S(3*a)+.00025*S(22*a)
    def outer(a,h):
        return (outside+crimp(a,h)+.00065*S(h*213+.74*S(a*6))
              -.00061*gauss(h+.008,.00096)-.00046*gauss(h-.008,.0012)
              -.00045*gauss(h+.013,.0016)+.00065*gauss(S((a-1.64)*.5),.056))
    def pos(a,h,dr=0):
        r=outer(a,h)+dr
        return xyz(r*C(a),r*S(a),h+lip(a))
    # Fold over the cut edge. Coaxial 49 mm lining, 63 mm gathered face,
    # soft front rolls inward to the hidden layer.
    # The near arc of the roll passes through the top left corner of
    # S4. Concentrate the samples along the actual silhouette there.
    near=np.r_[L(0.,3.093,144,endpoint=False),
               L(3.093,tau-.306,43,endpoint=False),L(tau-.306,tau,13,endpoint=False)]
    u,a=L(0,1,15)[:,None],near[None,:]
    r,z=interp(u,[(0,inside,-half+.005),(.11,.054,-half-.001),(.39,.0603,-half-.0017),
                  (.75,.0627,-half-.0009),(1,outside,-.013)])
    start=pos(a,z,(r-outside)-(1.-smooth(u*2))*(outer(a,z)-outside))
    u2=L(0,1,40)[:,None]
    main=pos(a,-.013+.024*u2)
    r,z=interp(u,[(0,outside,.011),(.2,.0626,.0135),(.33,.0613,half),(.61,.055,half-.0001),
                      (.79,.0507,half-.0006),(1,inside,.011)])
    end=pos(a,z,(r-outside)-smooth((u-.58)/.42)*(outer(a,z)-outside))
    v=np.concatenate([start[:-1],main,end[1:]],axis=0)
    # Discolouration follows the two stitched channels, with a dark
    # tide mark on the lower fold and a faint rubbed oval below the darn.
    h=v[:,:,2]-lip(a)
    wear=.074+.23*gauss(h+.008,.0014)+.213*gauss(h-.008,.00119)
    wear+=.24*gauss(h+.014,.00192)
    wear+=.17*gauss(a-.732+.04*S(673*h),.168)*gauss(h-.018*(a-.706),.0053)
    wear+=.27*gauss(h-.0112+.00064*C(18*a),.0028)*gauss(a-1.173,.191)
    wear+=.212*gauss(h-.0027+.0021*C(32*a),.0053)*gauss(a-1.731,.138)
    wear+=.16*gauss(h-.0122+.0007*C(14*a),.0014)*gauss(a-.43,.304)
    wear+=.037*S(82*a+239*h+.72*S(21*a))*gauss(h,.012)
    surface('Turnback','Rolled',v,pin,wear=wear)
    # Self-facing lining with a true 49 mm inner radius. An unlit
    # closure behind the overlap keeps all grazing rays inside the roll.
    u,a=grid(5,105)
    liner=xyz(inside*C(a),inside*S(a),-.01+.021*u+lip(a))
    surface('InsideBias','Selvedge',liner,pin,flip=True,wear=.64)
    ellipsoid('Lining','Shadow',(0,0,-.012),(.052,.052,.003),pin)
    u,a=grid(10,104)
    radius,h=interp(u,[(0,.052,-.040),(.24,.059,-.032),(.49,.060,-.020),
                       (.78,.0596,-.013),(1,.054,-.008)])
    surface('UnderTurn','Rolled',pos(a,h,radius-outside),pin,wear=.14)
    # A tucked return above the main turn. It only peeks out where the
    # rolled layers change width.
    u,a=grid(21,CUFF_DIV)
    r,z=interp(u,[(0,.055,-.034),(.2,.062,-.029),(.46,.0657,-.023),(.7,.064,-.018),
                  (.89,.062,-.017),(1,.058,-.015)])
    r=r+.00121*C(3*a+.2)+.00051*S(9*a+u)+.00038*S(17*a+5*u)
    z=z+.00201*S(5*a+1.28)+.0016*C(2*a)+.00041*C(15*a)
    surface('FirstTurn','Chalk',pos(a,z,r-outside),pin,wear=.12*gauss(u-.83,.2))
    # Fine run of inset lock stitches on both sides
    rng=np.random.default_rng(SEED)
    stitches,diameters=[],[]
    for h in (-.008,.008):
        for a0 in np.arange(-.369,3.04,ROLL_STITCH_PITCH):
            t=L(0,1,5)
            a=a0+(.037+.0036*cos(43.23*a0))*t+.0017*sin(a0*28.67)
            z=h+rng.normal(0,.000146)+.000104*S(64*a)+.000161*C(84*a+18*h)
            stitches.append(pos(a,z,.00013-.00025*C(2*pi*t)))
            diameters.append(.000227+.000024*sin(38*a0+h*151))
    bundle('RollStitches','Repair',stitches,diameters,pin,5)
    # A pale old darn with several shorter turns. Settle its middle
    # into the abrasion while the outside weft pulls up at a few ends.
    paths=[]
    radius=[]
    for idx in range(DARN_WARP):
        a0=.524+.352*idx/(DARN_WARP-1)+.00241*rng.normal()
        a0+=.0057*sin(idx*1.12)+.0037*cos(idx*.382)
        t=L(0,1,9)
        length=.00165+.0086*sin(pi*idx/(DARN_WARP-1))**.67+.0031*rng.random()+.0017*sin(.45*idx)
        h=(t-.5)*length+.0001+.018*(a0-.69)+.00045*rng.normal()+.00065*sin(.43*idx)
        a=a0+.018*S(2*pi*t+idx)*.24-h*4.5
        paths.append(pos(a,h,.000245+.00014*S(22*t+idx)-.00045*C(pi*t)**10))
        radius.append(rng.uniform(.00020,.000365))
    for i in range(DARN_WEFT):
        a=L(.55+.054*abs(i-5)/5,.86-.072*abs(i-5)/5,23)+.023*rng.normal()
        h=.00074*(i-5)+.019*(a-.69)+.000129*S(a*120+i*.493)+.00047*C(a*36)
        h+=.00023*C(a*94+i*.81)+.00016*S(a*157+i*2.13)
        paths.append(pos(a,h,.00035+.000242*S(a*230+i)-.000093*C(68*a+i)))
        radius.append(.00026+.000049*sin(i*1.82))
    bundle('Darn','Repair',paths,radius,pin,5)
    # An older row of diagonal hand stitches across a pulled corner.
    bars=[]
    weights=[]
    for k in range(DARN_TACKS):
        t=L(0,1,11)
        a=.716+.0198*k+.041*t+.003*C(7*t+k)+.0041*sin(2.47*k)
        h=(.00021+.00053*k)+(.0045+.0016*cos(1.9*k))*t+.00042*S(4*t+.47*k)
        bars.append(pos(a,h,-.00021+.00118*S(t*pi)**.64))
        weights.append(.000363+.000084*sin(1.83*k))
    bundle('CornerStitch','Repair',bars,weights,pin,5)
    # Two broken ends of the repair, lifting out of the stitch bed
    t=L(0,1,13)
    for i in range(DARN_ENDS):
        a=.558+.221*i+(2*i-1)*(.065*t-.019*S(6*t))
        v=pos(a,-.0032+.0054*i+.0029*S(3*t-i)-.00166*t,.00049+.00168*S(2.3*t))
        surface('Purl','Repair',tube(v,.000284*(1-t*.69),6),pin)
    # Tiny pulled ends lift off the cuff in grazing light
    paths,radii=[],[]
    for i in range(CUFF_NAP):
        a=rng.uniform(-.12,2.16)
        t=L(0,1,6)
        h=rng.uniform(-.011,.012)
        paths.append(pos(a+.03*t*rng.normal(),h+rng.uniform(-.004,.004)*t,.00023+t*rng.uniform(.00043,.00187)))
        radii.append(.000122*(1-.85*t))
    bundle('Nap','Chalk',paths,radii,pin,3)
    # Short fluffs at the leading edge. Two threads from the repair lift
    # and lie back against it without pulling the thick, fastened roll.
    for j in range(2):
        t=L(0.,1.,14)
        def lint(f):
            a=.586+.162*j+t*(.082-.156*j)+.017*S(5*t+.72*j)
            x=.0059-.009*j+(.0043+.0016*sin(.37*f+.87*j))*t+.00088*S(6*t)
            h=-.00046+.0011*S(pi*t)**.73+.0009*t
            h+=t*t*(.00083+.00093*sin(.49*f-2*j)+.00087*gust(f,0))
            return tube(pos(a,x,h),.000168*(1.15-.94*t),4,guide=Z)
        surface('DrawnYarn','Repair',lint,pin,step=2)


def contact(j,x,y,z):
    pt,rot=palm(j)
    v=pt+xyz(x,y,z)@rot.T
    v[...,2]=base.AXIS_H+np.sqrt(base.RADIUS**2-v[...,1]**2)+np.maximum(z,-.001)
    return v


def metacarpals(j,t,a):
    """Dorsal tendons into four small knuckles. Inner boundaries between
    the heads of the metacarpals are also the webs of the finger mesh."""
    s=-np.arcsin(S(a))/(.5*pi)
    w=smooth((t-.286)/.071)
    taper=1-.45*gauss(t-.308,.012)
    arch=gauss(s-.124,.959)
    hump=.004*(arch-.70*gauss(s+.77,.39))
    x=t-.328+w*hump
    y=s*(.037+.0037*w)
    ridge=.5-.5*C(4*pi*s+.61*(1-w))
    # Flatten the heel at the plate. Preserve a vaulted section through
    # the middle of the palm, and a thinner web between adjacent digits.
    outer=smooth((1.-abs(s))*6.1)
    depth=.01342+.0057*(1-w)-.00137*w**4*(1-ridge)
    top=.0146+.0016*arch+.0025*gauss(t-.349,.012)*ridge
    z=top+np.sign(C(a))*depth*outer
    z+=.00089*ridge*smooth(C(a)*9)*taper
    # The skin at the root of the thumb reaches across to the
    # metacarpal head. Let it flatten as the ball of the thumb presses.
    thenar=gauss(t-.331,.029)*smooth((s-.38)*1.9)
    y+=.0082*thenar
    z+=.0021*thenar*smooth(C(a)*4.)
    return contact(j,x,y,z)


def right_hand(j,arm_fn,wear):
    """Fork the last ring of the arm into four closed loops. The three
    shared pairs of vertices form the webs between the fingers."""
    skin=wardrobe(j)[2]
    start=arm_fn(FIRST_FRAME)
    nr,nc=start.shape[:2]
    n=nc//8
    faces=quads(nr,nc)
    faces.append(list(range(nc-1,-1,-1)))
    color=[np.broadcast_to(wear,(nr,nc)).ravel()]
    vertices=[]
    weights=[]
    offset=nr*nc
    def load(f):
        # Little and ring fingers splay a little under load. The heel
        # stays fixed. Roll off the small finger as the back rocks up.
        q=pose(j,f)['action']
        if j:
            return .25-.72*q+.316*gauss(f-53.,5.2)+.12*gauss(f-105.,12.6)
        return .81*q+.27*gauss(f-111.,9.1)-.47+.093*cos(.227*f)
    def sheared(v,w,f):
        # Small slip in the local tangent, preserving height above skin
        d=load(f)*w
        p=v+d
        p[...,2]+=np.sqrt(base.RADIUS**2-p[...,1]**2)-np.sqrt(base.RADIUS**2-v[...,1]**2)
        return p
    def weight(t,i):
        dy=(-.012,-.005,.0005,.0041)[i]*smooth(t)
        dx=(.0034 if i==0 else .0012)*smooth(t)
        dz=(-.0068,-.0042,-.001,-.0037)[i]*S(pi*t)**2
        return xyz(dx,dy,dz)@palm(j)[1].T
    for index in range(4):
        i=3-index # index through little finger
        # Start on the +Y side of the palm. Ascending angle goes over
        # the back of the knuckle then back under it to the other side.
        top=np.arange(n+1)-2*n+n*index
        bottom=(nc//2-top[::-1])%nc
        top=top%nc
        if bottom[0]==top[-1]:
            bottom=bottom[1:]
        if bottom[-1]==top[0]:
            bottom=bottom[:-1]
        ring=(nr-1)*nc+np.r_[top,bottom]
        m=len(ring)
        left=-pi/2 if index==0 else -1.228
        right=pi/2 if index==3 else 1.228
        aa=L(left,right,n+1)
        a=np.r_[aa,pi-aa[::-1][int(index==3):n+1-int(index==0)]][None,:]
        r=(.0086,.00964,.01008,.0103)[i]
        l=(.0525,.077,.088,.0785)[i]
        lat=(i-1.5)*.02025
        x0=.029+.004*(gauss(lat/.041-.124,.959)-.70*gauss(lat/.041+.77,.39))
        def axis(u):
            x=x0+l*u
            s=((-.0145,-.003,.001,.0131) if not j else (-.022,-.009,.001,.021))[i]
            y=lat+s*(.53*u+.47*u**1.6)+.00132*S(4*u+.53*i)*(-1 if i<2 else 1)
            y-=.0019*(i==0)*S(pi*u)**1.72
            zscale,z0=interp(u,[(0,1.24,.016),(.12,1.16,.0151),(.24,1.,.0144),
                        (.436,1.04,.01425),(.568,.903,.0123),(.683,.863,.0104),(.758,.843,.0093),
                        (.836,.846,.00748),(.924,.827,.00651),(.973,.571,.00655),(.992,.303,.00657),(1,.069,.00658)])
            z0+=.0027*(i==0)*S(pi*u)**1.54+.0022*(i==3)*gauss(u-.313,.229)
            z0+=.0023*gauss(u-.468,.138)*(1.1-.3*i)
            return x,y,z0,r*zscale
        u=np.r_[L(.037,.903,25),.924,.946,.965,.981,.994,1.][:,None]
        x,y,z,th=axis(u)
        w,=interp(u,[(0,.982),(.13,1.01),(.29,.95),(.406,1.),(.63,.935),(.77,.906),(.88,.867),(.946,.805),(.971,.665),(.991,.358),(1,.073)])
        rz=th-.00071*gauss(u-.415,.024)*smooth(C(a))-.00034*gauss(u-.693,.021)
        v=contact(j,x,y-r*w*S(a),z+rz*C(a))
        # The palm rim is shared by neighbouring fingers. Smooth out
        # the corners of this first quad strip before the finger bends.
        rim=start[-1,ring-(nr-1)*nc]
        for rc,blend in enumerate((.62,.37,.162,.053)):
            # Let the web recede gradually between knuckles
            v[rc,:,2]=(1-blend)*v[rc,:,2]+blend*rim[:,2]
            v[rc,:,1]=(1-blend*.4)*v[rc,:,1]+blend*.4*rim[:,1]
        v[0,:,0]=.19*rim[:,0]+.81*v[0,:,0]
        faces.extend([[ring[k],ring[(k+1)%m],offset+(k+1)%m,offset+k] for k in range(m)])
        faces.extend((np.array(quads(len(v),m))+offset).tolist())
        vertices.append(v.reshape(-1,3))
        weights.append(np.broadcast_to(weight(u,i),v.shape).reshape(-1,3))
        color.append(np.broadcast_to(.311*gauss(u-.43,.076)+.22*gauss(u-.76,.038),v.shape[:2]).ravel())
        offset+=len(v)*m
        faces.append(list(range(offset-m,offset)))
        # Short distal nail plate embedded along its rim
        u1,g=np.meshgrid(L(.783,.946,11),L(-1,1,10),indexing='ij')
        v1=(u1-.783)/.163
        x,y,z,th=axis(u1)
        y+=g*r*.61*(.75+.25*S(v1*pi)**.58)
        z+=th*(1.-.28*g**2)-.00032+.00116*S(v1*pi)
        nail=contact(j,x,y,z)
        nailw=weight(u1,i)
        surface('Nail','Pearl',lambda f:sheared(nail,nailw,f),step=3,loop=False,
                flip=True,thick=.0005)
    lower=np.vstack(vertices)
    offset=np.vstack(weights)
    def hand(f):
        return np.vstack([arm_fn(f).reshape(-1,3),sheared(lower,offset,f)])
    ob=mesh('BracingArm',skin,hand(FIRST_FRAME),faces,wear=np.concatenate(color))
    keys(ob,hand,3)
    thumb(j)


def thumb(j):
    skin=wardrobe(j)[2]
    t=L(0,1,30)
    x,y,z,r=interp(t,[(0,-.059,.009,.028,.012),(.14,-.037,.020,.021,.017),
                      (.35,-.016,.034,.018,.018),(.49,.004,.044,.016,.015),
                      (.656,.019,.057,.013,.0128),(.81,.037,.062,.0103,.012),
                      (.942,.052,.064,.0084,.0099),(1,.059,.064,.008,.001)])
    path=contact(j,x,y,z)
    v=tube(path,r,18,guide=Z)
    v[...,2]=np.maximum(v[...,2],base.AXIS_H+np.sqrt(base.RADIUS**2-v[...,1]**2)-.001)
    surface('Opposed',skin,v,caps=True,wear=.13*gauss(t[:,None]-.6,.09))
    # A shallow triangular web in the crook between thumb and index
    # sticks to the stationary palm, above the aluminium.
    u,v=np.meshgrid(L(0,1,16),L(0,1,15),indexing='ij')
    x=-.034+.074*u-.012*v+.007*S(v*pi)*u
    y=.017+.014*u+(.011+.022*u)*v+.002*S(4*u)
    z=.029-.0066*v-.0035*u+.003*S(u*pi)-.007*(v-.3)**2
    z-=.0042*gauss(u-.92,.094)*S(pi*v)
    z-=.0042*gauss(v-.789,.276)+.0022*gauss(v,.19)
    surface('ThumbWeb',skin,contact(j,x,y,z),loop=False,thick=.004,flip=True,wear=.088)
    u,g=np.meshgrid(L(0,1,8),L(-1,1,9),indexing='ij')
    surface('Thumbnail','Pearl',contact(j,.036+.014*u,.062+.002*u+.0058*g,
                .0216-.00299*g*g-.0027*u),loop=False,flip=True,thick=.00048)


def rag_hand():
    """Palm faces down. The little and ring fingers curl under. Thumb and
    index retain a fold just off centre, leaving the rest to the wind."""
    def grasp(f):
        return arm(1,1,f)[2],grip_frame(f)
    pin=rig('Hold',grasp)
    t=L(0,1,24)
    for i in range(4):
        y=(i-1.5)*.0199
        curl=(0.,.47,.86,.96)[i]
        reach=(-.005,.004,-.001,-.013)[i]
        x,z,r=interp(t,[(0,.056,-.004,.009),(.14,.078,.0005,.0108),
                        (.31,.095+reach*.6,-.003,.0101),
                        (.50,.106+reach*.8,-.011-.009*curl,.0096),
                        (.64,.112+reach-.007*curl,-.018-.017*curl,.0093),
                        (.8,.119+reach-.024*curl,-.021-.024*curl,.0084),
                        (.929,.127+reach-.046*curl,-.02-.022*curl,.0076),
                        (1,.13+reach-.06*curl,-.02-.019*curl,.001)])
        y=y+.0063*curl*t**2+.0015*S(5*t+i)
        path=xyz(x,y,z-.008*curl*S(t*pi))
        surface('Curled','Sun',tube(path,r*(1.-.039*i),14,guide=Y),pin,caps=True,
                wear=(.12*gauss(t-.6,.05))[:,None])
        d=unit(path[-3]-path[-6])
        n=unit(np.cross(d,Y))
        ellipsoid('Nail','Pearl',path[-5]+n*.007,(.0059,.005,.0019),pin,
                  np.stack([d,Y,n],axis=-1),14,9)
    x,y,z,r=interp(t,[(0,.004,-.012,0,.015),(.15,.025,-.025,-.009,.022),
               (.36,.043,-.039,-.021,.019),(.55,.059,-.044,-.032,.0167),
               (.77,.081,-.037,-.042,.0128),(.91,.098,-.032,-.043,.0107),(1,.108,-.029,-.043,.001)])
    surface('Thumb','Sun',tube(xyz(x,y,z),r,17,guide=Y),pin,caps=True)
    ellipsoid('Thenar','Sun',(.041,-.019,-.011),(.036,.023,.020),pin)
    rag(grasp)


def rag(grasp):
    """A second, already folded, piece of muslin. Integrate unit tangents
    outward from the pinch so that the tip changes direction without
    appreciably changing length. Contact is against the apron cylinder.
    """
    u,v=np.meshgrid(L(0,1,46),L(-1,1,42),indexing='ij')
    g0=val(1-smooth((u-.082)/.236))
    span=.259-.043*v-.045*v*v+.017*S(3*v+1.71)
    arc=u*span
    @lru_cache(maxsize=224)
    def muslin(f):
        hand,orientation=grasp(f)
        grip=hand+orientation@arr((.084,-.032,-.032))
        g=gust(f)
        tug=rise(f)
        yaw=-.046+.155*S(.238*f-5*u)+.16*(1-u)*S(.112*f)-.111*tug
        flick=.69*gauss(f-68-4*u,3.69)-.36*gauss(f-61-4*u,4.36)
        # Lead the gust at the thumb, let the tip catch up a few frames later
        theta=(-.779+.822*g+.175*u+.26*S(.172*f-5*u+1.1)
               +.401*C(9*u-.66*f+.81)+.204*S(11*u-.37*f+.7*v)
               +flick+.16*S(.099*f-3*u))
        # Stay short of vertical even as the tip kicks over. Across the
        # cloth the same fold must never jump from port to starboard.
        theta=.968*np.tanh(theta*1.09)
        lead=wind*val(C(yaw))+val(S(yaw))*Y
        axis=unit(lead*val(C(theta))+Z*val(S(theta)))
        axis=unit(g0*orientation[:,0]+(1-g0)*axis)
        ds=(arc[1:]-arc[:-1])
        line=grip+np.concatenate([np.zeros_like(axis[:1]),np.cumsum(unit(axis[:-1]+axis[1:])*val(ds),axis=0)])
        e=unit(np.cross(Z,axis))
        n=unit(np.cross(axis,e))
        twist=(.37+.43*S(5*u-.34*f)+.53*C(5*u-.173*f)
               +.89*gauss(f-67-5*u,6.4))*smooth(u*1.47)
        transverse=val(C(twist))*e+val(S(twist))*n
        normal=val(C(twist))*n-val(S(twist))*e
        # Soft cross-grain buckles, a flat grip, one hem curled under
        width=.013+.074*smooth((u-.035)*1.61)
        rolled=gauss(v+.927,.115)
        edge=.012*gauss(v+1.,.103)*smooth(u*2)
        y=(v*width+edge)
        z=(.013*S(6*v+1.34*u+.63*S(4*u-.2*f))+.005*C(11*v-3*u)
           +.007*C(v*2.3+u*2.3)-.011*rolled-.005*v*v)
        z*=.177+.823*smooth(u*2.34)
        top=line+val(y)*transverse+val(z)*normal
        fold=smooth(u*2.6)
        under=line-val(.0037+fold*(.007+.0025*S(6*u+v*6-.33*f)))*normal
        under+=val(y-.007*(v+1)*fold)*transverse+val(z)*normal
        under-=val(.017*(.5+.5*v)*u)*axis
        both=np.concatenate([under[:,::-1],top],axis=1)
        # Ease into near contact on the two lids. Thickness is added below.
        floor=base.AXIS_H+np.sqrt(base.RADIUS**2-both[...,1]**2)+.0042
        h=both[...,2]-floor
        both[...,2]=floor+.5*(h+np.sqrt(h*h+.00008))
        return both
    v0=np.concatenate([v[:,::-1],v],axis=1)
    # Washed muslin, one tea-stained corner and twin woven selvedge
    # threads. Keep it duller than the polishing cloth on station two.
    wear=.34*gauss(v0-.91,.14)+.16*gauss(v0+.62,.37)
    wear=wear+.69*gauss(u[:,:1]-.902,.019)+.44*gauss(u[:,:1]-.85,.012)
    wear+=.61*gauss(v0+.27,.51)*gauss(u[:,:1]-.49,.19)
    surface('Spare','Rag',muslin,step=1,loop=False,thick=.00086,wear=wear)
    def edge(f):
        return tube(muslin(f)[:,-1],.00182,6,guide=Y)
    surface('SpareHem','Rag',edge,step=1)
    def seam(f):
        return tube(muslin(f)[-1],.00147,6,guide=X)
    surface('SpareLip','Rolled',seam,step=1)
    muslin.cache_clear()


def worker(j):
    spine=rig('Spine',lambda f:(pose(j,f)['hip'],pose(j,f)['torso']))
    seat(j,spine)
    dress_shirt(j,spine)
    head(j)
    for side in SIDES:
        leg(j,side)
        if j or side<0:
            sleeve(j,side)
        else:
            working_sleeve()
    if j:
        rag_hand()


def build():
    global coll,root
    pose.cache_clear()
    coll,root=base.package('CREW')
    costumes()
    for j in range(len(PEOPLE)):
        previous=set(coll.objects)
        worker(j)
        for piece in set(coll.objects)-previous:
            piece['CREW_member']=wardrobe(j)[0]
    helper=bpy.data.objects[P+'LeftCuff']
    helper['CREW_width']=base.CUFF_WIDTH
    helper['CREW_inner_radius'],helper['CREW_outer_radius']=base.CUFF_RADII
    pose.cache_clear()
